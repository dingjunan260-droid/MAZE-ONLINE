from __future__ import annotations

import os
import tempfile
import time
import unittest

from lobby import database as db
from lobby.server import (
    _BOT_STOPS,
    _BOT_THREADS,
    _online_users,
    _rooms,
    _stop_all_bots,
    app,
    socketio,
)


class GameStartTests(unittest.TestCase):
    def setUp(self) -> None:
        self._original_db_path = db._DB_PATH
        self._temp_dir = tempfile.TemporaryDirectory()
        db._DB_PATH = os.path.join(self._temp_dir.name, "test_lobby.db")
        db.init_db()
        db.register("start_host", "pass1234")
        _online_users.clear()
        _rooms.clear()
        app.config.update(TESTING=True)

        self.http_client = app.test_client()
        login = self.http_client.post(
            "/api/login",
            json={"username": "start_host", "password": "pass1234"},
        )
        self.assertTrue(login.get_json()["ok"])
        self.socket_client = socketio.test_client(
            app,
            flask_test_client=self.http_client,
        )
        self.socket_client.emit("join_lobby", {"client_type": "web"})
        self.socket_client.get_received()

    def tearDown(self) -> None:
        for room_id in list(_rooms):
            _stop_all_bots(room_id)
        if self.socket_client.is_connected():
            self.socket_client.disconnect()
        _online_users.clear()
        _rooms.clear()
        db._DB_PATH = self._original_db_path
        self._temp_dir.cleanup()

    def test_non_dynamic_room_with_bot_broadcasts_game_start(self) -> None:
        self.socket_client.emit(
            "create_room",
            {
                "name": "AI start regression",
                "rows": 5,
                "cols": 6,
                "dynamic": "none",
                "bot_count": 1,
                "bot_difficulty": "normal",
            },
        )
        self.socket_client.get_received()
        self.assertEqual(len(_rooms), 1)
        room = next(iter(_rooms.values()))

        self.socket_client.emit("start_game", {})
        packets = self.socket_client.get_received()

        self.assertEqual(room["game_state"], "playing")
        self.assertEqual(room["status"], "游戏中")
        self.assertTrue(any(name.startswith("bot_") for name in room["players"]))
        self.assertTrue(any(packet["name"] == "game_start" for packet in packets))
        if not any(packet["name"] in {"game_update", "game_end"} for packet in packets):
            time.sleep(0.7)
            packets.extend(self.socket_client.get_received())
        self.assertTrue(
            any(packet["name"] in {"game_update", "game_end"} for packet in packets)
        )

    def test_room_creation_preserves_selected_character(self) -> None:
        self.socket_client.emit(
            "create_room",
            {"name": "Orin room", "rows": 5, "cols": 5, "character_id": "orin"},
        )
        packets = self.socket_client.get_received()
        room = next(iter(_rooms.values()))

        self.assertEqual(room["player_characters"]["start_host"], "orin")
        joined = next(packet for packet in packets if packet["name"] == "joined_room")
        self.assertEqual(joined["args"][0]["player_characters"]["start_host"], "orin")

    def test_last_human_leaving_deletes_bot_room(self) -> None:
        self.socket_client.emit(
            "create_room",
            {"name": "Bot cleanup", "rows": 5, "cols": 5, "bot_count": 1},
        )
        self.socket_client.get_received()
        room_id = next(iter(_rooms))
        self.socket_client.emit("start_game", {})
        self.socket_client.get_received()

        self.socket_client.emit("leave_room_req", {"room_id": room_id})

        self.assertNotIn(room_id, _rooms)
        self.assertNotIn(room_id, _BOT_THREADS)
        self.assertNotIn(room_id, _BOT_STOPS)

    def test_solo_ai_starts_private_server_authoritative_room(self) -> None:
        self.socket_client.emit(
            "solo_start",
            {
                "rows": 5,
                "cols": 5,
                "bot_count": 1,
                "bot_difficulty": "easy",
            },
        )
        packets = self.socket_client.get_received()
        room = next(iter(_rooms.values()))

        self.assertFalse(room["config"]["solo"])
        self.assertTrue(room["config"]["private"])
        self.assertTrue(any(name.startswith("bot_") for name in room["players"]))
        self.assertTrue(any(packet["name"] == "game_start" for packet in packets))

    def test_solo_start_freezes_unfinished_character(self) -> None:
        self.socket_client.emit(
            "solo_start",
            {
                "rows": 5,
                "cols": 5,
                "character_id": "starlight_male",
            },
        )
        packets = self.socket_client.get_received()
        room = next(iter(_rooms.values()))
        game_start = next(packet for packet in packets if packet["name"] == "game_start")

        self.assertEqual(room["player_characters"]["start_host"], "aria")
        self.assertEqual(game_start["args"][0]["player_characters"]["start_host"], "aria")

    def test_duplicate_start_does_not_spawn_duplicate_bots(self) -> None:
        self.socket_client.emit("create_room", {"name": "once", "rows": 5, "cols": 5, "bot_count": 1})
        self.socket_client.get_received()
        room_id = next(iter(_rooms))
        self.socket_client.emit("start_game", {})
        self.socket_client.get_received()
        first_bots = [name for name in _rooms[room_id]["players"] if name.startswith("bot_")]

        self.socket_client.emit("start_game", {})
        packets = self.socket_client.get_received()

        second_bots = [name for name in _rooms[room_id]["players"] if name.startswith("bot_")]
        self.assertEqual(first_bots, second_bots)
        self.assertEqual(len(_BOT_THREADS[room_id]), 1)
        self.assertTrue(any(packet["name"] == "error" for packet in packets))

    def test_illegal_move_and_forged_score_are_rejected(self) -> None:
        self.socket_client.emit("create_room", {"name": "authority", "rows": 5, "cols": 5})
        self.socket_client.get_received()
        self.socket_client.emit("start_game", {})
        self.socket_client.get_received()

        self.socket_client.emit("player_move", {"dr": 2, "dc": 0})
        self.socket_client.emit("submit_room_score", {"time_sec": 0.01, "steps": 1})
        packets = self.socket_client.get_received()

        self.assertTrue(any(packet["name"] == "move_rejected" for packet in packets))
        self.assertTrue(any(packet["name"] == "score_rejected" for packet in packets))
        self.assertEqual(db.get_leaderboard(), [])

    def test_host_exit_transfers_ownership_to_remaining_human(self) -> None:
        db.register("start_guest", "pass1234")
        guest_http = app.test_client()
        guest_http.post("/api/login", json={"username": "start_guest", "password": "pass1234"})
        guest_socket = socketio.test_client(app, flask_test_client=guest_http)
        guest_socket.emit("join_lobby", {"client_type": "web"})
        guest_socket.get_received()

        self.socket_client.emit("create_room", {"name": "handoff", "rows": 5, "cols": 5})
        self.socket_client.get_received()
        room_id = next(iter(_rooms))
        guest_socket.emit("join_room_req", {"room_id": room_id})
        guest_socket.get_received()
        self.socket_client.emit("leave_room_req", {"room_id": room_id})

        self.assertIn(room_id, _rooms)
        self.assertEqual(_rooms[room_id]["host"], "start_guest")
        guest_socket.disconnect()


if __name__ == "__main__":
    unittest.main()
