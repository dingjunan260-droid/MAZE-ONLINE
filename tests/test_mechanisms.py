from __future__ import annotations

import unittest

from lobby.mechanisms import REQUIRED_FIELDS, normalize_room_mechanisms, validate_mechanism


class MechanismStateTests(unittest.TestCase):
    def test_all_three_mechanisms_share_wire_shape(self):
        room = {
            "obstacles": [[1, 2]], "obstacle_directions": {0: [0, 1]},
            "timer_walls": [[[2, 2], [2, 3]]], "timer_walls_visible": True,
            "maze": {"end": [4, 4]}, "game_state": "playing", "mechanism_version": 7,
        }
        states = normalize_room_mechanisms(room)
        self.assertEqual({state["type"] for state in states}, {"patrol_gate", "timer_wall", "goal_gate"})
        for state in states:
            self.assertEqual(set(state), REQUIRED_FIELDS)
            self.assertEqual(state["version"], 7)
            validate_mechanism(state)

    def test_timer_wall_collision_tracks_server_state(self):
        room = {"timer_walls": [[[1, 1], [1, 2]]], "timer_walls_visible": False}
        state = normalize_room_mechanisms(room)[0]
        self.assertEqual(state["state"], "open")
        self.assertFalse(state["collision"])


if __name__ == "__main__":
    unittest.main()

