"""Server-authoritative mechanism state; clients choose their own visuals."""

from __future__ import annotations

from copy import deepcopy

MECHANISM_TYPES = {"patrol_gate", "timer_wall", "goal_gate"}
REQUIRED_FIELDS = {
    "id", "type", "position", "state", "direction", "collision",
    "timing", "animation", "version",
}


def mechanism_state(
    mechanism_id: str,
    mechanism_type: str,
    position,
    *,
    state: str = "idle",
    direction: str | None = None,
    collision: bool = True,
    timing: dict | None = None,
    animation: str = "idle",
    version: int = 1,
) -> dict:
    if mechanism_type not in MECHANISM_TYPES:
        raise ValueError(f"unsupported mechanism type: {mechanism_type}")
    if not mechanism_id:
        raise ValueError("mechanism id is required")
    return {
        "id": str(mechanism_id),
        "type": mechanism_type,
        "position": deepcopy(position),
        "state": str(state),
        "direction": direction,
        "collision": bool(collision),
        "timing": deepcopy(timing or {}),
        "animation": str(animation),
        "version": max(1, int(version)),
    }


def validate_mechanism(value: dict) -> None:
    missing = REQUIRED_FIELDS - set(value)
    if missing:
        raise ValueError(f"mechanism missing fields: {sorted(missing)}")
    if value["type"] not in MECHANISM_TYPES:
        raise ValueError(f"unsupported mechanism type: {value['type']}")
    if not isinstance(value["position"], (list, tuple)):
        raise ValueError("mechanism position must be a list or tuple")


def normalize_room_mechanisms(room: dict) -> list[dict]:
    """Create the unified wire state from legacy room fields."""
    result = []
    directions = room.get("obstacle_directions", {})
    for index, position in enumerate(room.get("obstacles", [])):
        delta = directions.get(index, directions.get(str(index)))
        direction = None if delta is None else f"{delta[0]},{delta[1]}"
        result.append(mechanism_state(
            f"patrol_gate:{index}", "patrol_gate", position,
            state="moving", direction=direction, animation="move",
            version=room.get("mechanism_version", 1),
        ))
    visible = bool(room.get("timer_walls_visible", True))
    for index, position in enumerate(room.get("timer_walls", [])):
        result.append(mechanism_state(
            f"timer_wall:{index}", "timer_wall", position,
            state="closed" if visible else "open", collision=visible,
            timing={"phase": "closed" if visible else "open"},
            animation="close" if visible else "open",
            version=room.get("mechanism_version", 1),
        ))
    maze = room.get("maze") or {}
    if maze.get("end") is not None:
        finished = room.get("game_state") == "finished"
        result.append(mechanism_state(
            "goal_gate:main", "goal_gate", maze["end"],
            state="open" if finished else "locked", collision=False,
            animation="open" if finished else "idle",
            version=room.get("mechanism_version", 1),
        ))
    return result


def bump_mechanism_version(room: dict) -> int:
    room["mechanism_version"] = int(room.get("mechanism_version", 1)) + 1
    return room["mechanism_version"]

