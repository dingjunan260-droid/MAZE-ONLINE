from __future__ import annotations

import unittest

from lobby.server import app


class DreamMazeTests(unittest.TestCase):
    def test_lobby_exposes_dream_gate_and_preparation_room(self):
        client = app.test_client()
        response = client.get("/")
        html = response.get_data(as_text=True)
        self.assertIn("openDreamRoom()", html)
        self.assertIn('id="dream-room-modal"', html)
        self.assertIn("进入单人幻境", html)
        response.close()

    def test_dream_maze_route_uses_local_three_runtime_and_aria(self):
        client = app.test_client()
        response = client.get("/dream-maze")
        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("/static/vendor/three/three.module.min.js", html)
        self.assertIn("/static/dream_maze/dream_maze.js", html)

        script = client.get("/static/dream_maze/dream_maze.js")
        self.assertEqual(script.status_code, 200)
        source = script.get_data(as_text=True)
        self.assertIn("/static/assets/characters/manifest.json", source)
        self.assertIn("requestedCharacterId", source)
        self.assertIn("tryMove", source)
        for mechanism_type in ("patrol_gate", "timer_wall", "goal_gate"):
            self.assertIn(f'"{mechanism_type}"', source)
        for field in (
            "id", "type", "position", "state", "direction",
            "collision", "timing", "animation", "version",
        ):
            self.assertIn(field, source)
        self.assertIn("blockingMechanismAt", source)
        self.assertIn("window.__dreamMazeDebug", source)
        self.assertIn("app.dataset.mechanisms", source)
        response.close()
        script.close()


if __name__ == "__main__":
    unittest.main()
