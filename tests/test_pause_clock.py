from __future__ import annotations

import datetime
import unittest

from lobby.server import _room_elapsed_seconds, _set_room_paused


class PauseClockTests(unittest.TestCase):
    def test_resume_excludes_paused_duration(self) -> None:
        start = datetime.datetime(2026, 6, 22, 12, 0, 0)
        room = {"game_start_time": start, "paused": False}

        _set_room_paused(room, True, start + datetime.timedelta(seconds=10))
        self.assertEqual(
            _room_elapsed_seconds(room, start + datetime.timedelta(seconds=40)),
            10.0,
        )

        _set_room_paused(room, False, start + datetime.timedelta(seconds=40))
        self.assertFalse(room["paused"])
        self.assertNotIn("pause_started_at", room)
        self.assertEqual(
            _room_elapsed_seconds(room, start + datetime.timedelta(seconds=45)),
            15.0,
        )

    def test_repeated_pause_state_is_idempotent(self) -> None:
        start = datetime.datetime(2026, 6, 22, 12, 0, 0)
        room = {"game_start_time": start, "paused": False}
        paused_at = start + datetime.timedelta(seconds=8)

        _set_room_paused(room, True, paused_at)
        _set_room_paused(room, True, start + datetime.timedelta(seconds=20))

        self.assertEqual(room["pause_started_at"], paused_at)
        self.assertEqual(_room_elapsed_seconds(room), 8.0)


if __name__ == "__main__":
    unittest.main()
