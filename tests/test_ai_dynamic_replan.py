from __future__ import annotations

import unittest

from lobby.ai.bot_controller import BotController
from lobby.ai.difficulty import EASY, HARD, NORMAL


def room_fixture() -> dict:
    return {
        "game_state": "playing",
        "maze": {"rows": 3, "cols": 3, "grid": [[0] * 7 for _ in range(7)], "end": [0, 2]},
        "player_positions": {"bot_test": [0, 0]},
        "player_scores": {"bot_test": {"steps": 0, "time_sec": 0, "finished": False}},
        "obstacles": [], "timer_walls": [], "timer_walls_visible": True,
        "items": [], "edit_version": 0,
    }


def move(room, actor_id, dr, dc):
    current = room["player_positions"][actor_id]
    target = [current[0] + dr, current[1] + dc]
    if not (0 <= target[0] < 3 and 0 <= target[1] < 3):
        return {"success": False}
    room["player_positions"][actor_id] = target
    room["player_scores"][actor_id]["steps"] += 1
    return {"success": True, "reached_end": target == [0, 2]}


class DynamicAIReplanTests(unittest.TestCase):
    def test_level_one_is_random_without_pathfinding(self):
        room = room_fixture()
        controller = BotController("bot_test", EASY, room, move_fn=move)
        controller.tick()
        self.assertEqual(room["ai_debug"]["bot_test"]["level"], 1)
        self.assertEqual(room["ai_debug"]["bot_test"]["pathfind_count"], 0)

    def test_level_two_uses_basic_astar(self):
        room = room_fixture()
        controller = BotController("bot_test", NORMAL, room, move_fn=move)
        controller.tick()
        debug = room["ai_debug"]["bot_test"]
        self.assertEqual(debug["level"], 2)
        self.assertEqual(debug["target_state"], "reach_exit")
        self.assertGreaterEqual(debug["pathfind_count"], 1)
        self.assertGreaterEqual(debug["pathfind_time_ms_last"], 0)

    def test_level_three_replans_when_edit_version_changes(self):
        room = room_fixture()
        controller = BotController("bot_test", HARD, room, move_fn=move)
        controller.tick()
        room["edit_version"] = 1
        controller.tick()
        debug = room["ai_debug"]["bot_test"]
        self.assertEqual(debug["replan_count"], 1)
        self.assertEqual(debug["last_replan_reason"], "map_edit_version_changed")
        self.assertEqual(debug["map_edit_version"], 1)


if __name__ == "__main__":
    unittest.main()

