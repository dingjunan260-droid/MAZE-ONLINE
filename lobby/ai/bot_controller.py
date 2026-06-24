"""Bot controller — server-side AI actor with A* pathfinding."""
import random
import time
import threading

from lobby.ai.astar import astar_path

DIRECTIONS = [(-1, 0), (1, 0), (0, -1), (0, 1)]


class BotController:
    """A bot actor with A* pathfinding (falls back to random walk if no path)."""

    def __init__(self, bot_id: str, difficulty, room: dict, move_fn=None):
        self.bot_id = bot_id
        self.difficulty = difficulty
        self._room_ref = room
        self._move_fn = move_fn
        self._current_path = None   # List of (r, c) positions from A*
        self._planned_edit_version = None
        self._planned_dynamic_signature = None
        self._debug = room.setdefault("ai_debug", {}).setdefault(bot_id, {
            "level": int(getattr(difficulty, "level", 2)),
            "strategy": "random" if getattr(difficulty, "level", 2) == 1 else "astar",
            "target": None,
            "target_state": "selecting",
            "replan_count": 0,
            "pathfind_count": 0,
            "pathfind_time_ms_total": 0.0,
            "pathfind_time_ms_last": 0.0,
            "last_replan_reason": None,
            "map_edit_version": int(room.get("edit_version", 0)),
        })

    def _dynamic_signature(self):
        room = self._room_ref
        obstacles = tuple(tuple(value) for value in room.get("obstacles", []))
        timers = tuple(tuple(tuple(cell) for cell in wall) for wall in room.get("timer_walls", []))
        return obstacles, timers, bool(room.get("timer_walls_visible", True))

    def _select_goal(self) -> tuple[tuple[int, int], str] | None:
        """Strategy hook: collect the nearest available star, otherwise exit."""
        room = self._room_ref
        pos = room.get("player_positions", {}).get(self.bot_id)
        if not pos:
            return None
        candidates = []
        for item in room.get("items", []):
            if not item.get("collected") and item.get("type") in {"star", "starlight"}:
                target = tuple(item.get("pos", ()))
                if len(target) == 2:
                    candidates.append((abs(pos[0] - target[0]) + abs(pos[1] - target[1]), target))
        if candidates:
            return min(candidates)[1], "collect_star"
        end = (room.get("maze") or {}).get("end")
        return (tuple(end), "reach_exit") if end else None

    def _compute_path(self, reason: str = "initial") -> list[tuple] | None:
        """Compute A* path from current position to maze exit."""
        room = self._room_ref
        if not room or room["game_state"] != "playing":
            return None

        pos = room["player_positions"].get(self.bot_id)
        if not pos:
            return None

        maze = room.get("maze")
        if not maze:
            return None

        selected = self._select_goal()
        if not selected:
            return None

        start = (pos[0], pos[1])
        goal, target_state = selected

        started = time.perf_counter()
        path = astar_path(room, start, goal)
        elapsed_ms = (time.perf_counter() - started) * 1000
        self._planned_edit_version = int(room.get("edit_version", 0))
        self._planned_dynamic_signature = self._dynamic_signature()
        self._debug.update({
            "target": list(goal), "target_state": target_state,
            "pathfind_count": self._debug["pathfind_count"] + 1,
            "pathfind_time_ms_last": round(elapsed_ms, 3),
            "pathfind_time_ms_total": round(self._debug["pathfind_time_ms_total"] + elapsed_ms, 3),
            "last_replan_reason": reason,
            "map_edit_version": self._planned_edit_version,
            "path_length": len(path) if path is not None else None,
        })
        if reason != "initial":
            self._debug["replan_count"] += 1
        return path

    def _path_invalid_reason(self) -> str | None:
        room = self._room_ref
        if int(room.get("edit_version", 0)) != self._planned_edit_version:
            return "map_edit_version_changed"
        if self._dynamic_signature() != self._planned_dynamic_signature:
            return "dynamic_state_changed"
        if self._current_path:
            next_pos = self._current_path[0]
            if self._is_cell_blocked(room, next_pos[0], next_pos[1]):
                return "next_step_blocked"
        return None

    def _next_direction_from_path(self, path: list[tuple]) -> tuple[int, int] | None:
        """Get direction delta for the next step on the path."""
        if not path:
            return None
        room = self._room_ref
        pos = room["player_positions"].get(self.bot_id)
        if not pos:
            return None
        r, c = pos[0], pos[1]
        nr, nc = path[0]
        return (nr - r, nc - c)

    def tick(self) -> dict | None:
        """Run one decision tick. Returns attempt_actor_move result or None."""
        room = self._room_ref
        if not room or room["game_state"] != "playing":
            return None
        pos = room["player_positions"].get(self.bot_id)
        if not pos:
            return None
        if room["player_scores"].get(self.bot_id, {}).get("finished"):
            return None

        move_fn = getattr(self, "_move_fn", None)
        if not move_fn:
            return None

        level = int(getattr(self.difficulty, "level", 2))
        if level == 1:
            self._debug["target_state"] = "random_walk"
            self._current_path = None
        elif self._current_path is None:
            self._current_path = self._compute_path("initial")
        elif level >= 3:
            reason = self._path_invalid_reason()
            if reason:
                self._current_path = self._compute_path(reason)

        # Try to follow A* path
        if self._current_path:
            direction = self._next_direction_from_path(self._current_path)
            if direction:
                dr, dc = direction
                if abs(dr) + abs(dc) == 1:
                    result = move_fn(room, self.bot_id, dr, dc)
                    if result["success"]:
                        # Advance path (remove the step just taken)
                        self._current_path.pop(0) if self._current_path else None
                        return result
            # Path direction invalid or blocked, try replan
            if level >= 3:
                self._current_path = self._compute_path("move_rejected")
            else:
                self._current_path = None

        # Fallback: random move (for difficulty or pathless scenarios)
        dirs = list(DIRECTIONS)
        random.shuffle(dirs)
        for dr, dc in dirs:
            if random.random() < self.difficulty.reaction_delay * 0.1:
                continue
            result = move_fn(room, self.bot_id, dr, dc)
            if result["success"]:
                self._current_path = None  # Reset path for next tick
                return result

        return None

    def _is_cell_blocked(self, room: dict, r: int, c: int) -> bool:
        """Quick check if a cell appears blocked (for path invalidation)."""
        # Check player positions
        for name, pos in room.get("player_positions", {}).items():
            if name != self.bot_id and pos == [r, c]:
                return True
        # Check obstacles
        for obs in room.get("obstacles", []):
            if obs[0] == r and obs[1] == c:
                return True
        if room.get("timer_walls_visible", True):
            for wall in room.get("timer_walls", []):
                if [r, c] in wall:
                    return True
        return False


def run_bot_loop(
    room: dict,
    bot_id: str,
    difficulty,
    move_fn,
    stop_event: threading.Event,
    on_move=None,
):
    """Background thread loop for a single bot."""
    controller = BotController(bot_id, difficulty, room, move_fn=move_fn)

    while not stop_event.is_set():
        tick_start = time.monotonic()

        if room.get("game_state") != "playing":
            break

        result = controller.tick()
        if result is not None and on_move:
            on_move(result)
        if result is None:
            if room.get("game_state") != "playing":
                break
        elif result.get("reached_end"):
            break

        elapsed = time.monotonic() - tick_start
        sleep_time = max(0.05, difficulty.tick_interval - elapsed)
        stop_event.wait(sleep_time)
