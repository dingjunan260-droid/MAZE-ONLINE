from __future__ import annotations

import os
import tempfile
import unittest

from lobby import database as db
from lobby.server import _online_users, _rooms, app, socketio


class Phase5AuthorizationTests(unittest.TestCase):
    def setUp(self) -> None:
        self._original_db_path = db._DB_PATH
        self._temp_dir = tempfile.TemporaryDirectory()
        db._DB_PATH = os.path.join(self._temp_dir.name, "test_lobby.db")
        db.init_db()
        db.register("auth_alice", "pass1234")
        db.register("auth_bobby", "pass1234")
        _online_users.clear()
        _rooms.clear()
        app.config.update(TESTING=True)
        self.client = app.test_client()

    def tearDown(self) -> None:
        _online_users.clear()
        _rooms.clear()
        db._DB_PATH = self._original_db_path
        self._temp_dir.cleanup()

    def login(self, username: str = "auth_alice") -> None:
        response = self.client.post(
            "/api/login",
            json={"username": username, "password": "pass1234"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.get_json()["ok"])

    def test_player_routes_require_login(self) -> None:
        for path in ("/api/player/save", "/api/player/migrate", "/api/score"):
            response = self.client.post(path, json={})
            self.assertEqual(response.status_code, 401, path)

    def test_alice_cannot_save_bobbys_account(self) -> None:
        self.login()
        response = self.client.post(
            "/api/player/save",
            json={
                "token": "auth_bobby",
                "coins": 500,
                "active_skin": "default",
                "revision": 0,
            },
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(db.get_player_data("auth_bobby")["coins"], 0)

    def test_alice_cannot_migrate_or_submit_score_for_bobby(self) -> None:
        self.login()
        migration = self.client.post(
            "/api/player/migrate",
            json={"username": "auth_bobby", "coins": 500},
        )
        score = self.client.post(
            "/api/score",
            json={"token": "auth_bobby", "time_sec": 1, "steps": 1},
        )
        self.assertEqual(migration.status_code, 403)
        self.assertEqual(score.status_code, 403)
        self.assertEqual(db.get_player_data("auth_bobby")["coins"], 0)
        self.assertEqual(db.get_leaderboard(), [])

    def test_web_socket_uses_flask_session_identity(self) -> None:
        self.login()
        socket_client = socketio.test_client(app, flask_test_client=self.client)
        socket_client.emit(
            "join_lobby",
            {"client_type": "web", "token": "auth_bobby"},
        )
        packets = socket_client.get_received()
        self.assertTrue(any(packet["name"] == "error" for packet in packets))
        self.assertFalse(_online_users)
        socket_client.disconnect()

    def test_client_type_cannot_bypass_socket_authentication(self) -> None:
        socket_client = socketio.test_client(app)
        socket_client.emit(
            "join_lobby",
            {"client_type": "pygame", "token": "auth_alice"},
        )
        packets = socket_client.get_received()
        self.assertTrue(any(packet["name"] == "error" for packet in packets))
        self.assertFalse(_online_users)
        socket_client.disconnect()

    def test_logout_clears_server_session(self) -> None:
        self.login()
        self.assertTrue(self.client.post("/api/logout").get_json()["ok"])
        response = self.client.post("/api/player/save", json={})
        self.assertEqual(response.status_code, 401)


if __name__ == "__main__":
    unittest.main()
