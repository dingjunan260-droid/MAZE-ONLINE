"""A* pathfinding for maze bots."""

import heapq


# Direction deltas: up, down, left, right
DIRS = [(-1, 0), (1, 0), (0, -1), (0, 1)]


def astar_path(room: dict, start: tuple, goal: tuple) -> list[tuple] | None:
    """A* shortest path from start to goal in the maze.

    Respects static walls, timer walls, obstacles, and other player positions.
    Returns list of (r, c) positions or None if no path found.
    """
    maze = room["maze"]
    grid = maze["grid"]
    rows = maze["rows"]
    cols = maze["cols"]

    # Build blocked set: walls + timer walls + obstacles + other players
    blocked = set()

    # Timer walls
    for cell in _timer_wall_positions(room):
        blocked.add(cell)

    # Dynamic obstacles
    for obs in room.get("obstacles", []):
        blocked.add((obs[0], obs[1]))

    # Other player positions (bots or humans already at a cell)
    positions = room.get("player_positions", {})
    for name, pos in positions.items():
        if isinstance(pos, (list, tuple)) and len(pos) >= 2:
            blocked.add((pos[0], pos[1]))

    # Don't block the start position itself (the bot is leaving it)
    blocked.discard(start)

    def is_blocked(r, c):
        if r < 0 or r >= rows or c < 0 or c >= cols:
            return True
        # Check wall: wall is at the grid position between cells
        # For direction (dr, dc) from (r, c), wall index is (r + nr + 1, c + nc + 1)
        # But for pathfinding we just need to check if the target cell is reachable
        # We check: from current to neighbor, the shared wall
        # Since we don't have current_r/current_c in is_blocked, we check walls differently
        # Just check if the cell itself is blocked
        return (r, c) in blocked

    def wall_between(r1, c1, r2, c2):
        """Check if there's a wall between two adjacent cells."""
        wall_r = r1 + r2 + 1
        wall_c = c1 + c2 + 1
        if wall_r < 0 or wall_r >= len(grid) or wall_c < 0 or wall_c >= len(grid[0]):
            return True
        return grid[wall_r][wall_c] == 1

    def heuristic(r, c):
        return abs(r - goal[0]) + abs(c - goal[1])

    # A* search
    open_set = []
    heapq.heappush(open_set, (heuristic(start[0], start[1]), 0, start[0], start[1]))
    came_from = {}
    g_score = {start: 0}

    while open_set:
        _, _, cr, cc = heapq.heappop(open_set)

        if (cr, cc) == goal:
            # Reconstruct path
            path = [(cr, cc)]
            while (cr, cc) in came_from:
                cr, cc = came_from[(cr, cc)]
                path.append((cr, cc))
            path.reverse()
            return path[1:] if len(path) > 1 else []  # Skip starting position

        for dr, dc in DIRS:
            nr, nc = cr + dr, cc + dc

            if is_blocked(nr, nc):
                continue
            if wall_between(cr, cc, nr, nc):
                continue

            tentative_g = g_score[(cr, cc)] + 1
            if (nr, nc) not in g_score or tentative_g < g_score[(nr, nc)]:
                came_from[(nr, nc)] = (cr, cc)
                g_score[(nr, nc)] = tentative_g
                f = tentative_g + heuristic(nr, nc)
                heapq.heappush(open_set, (f, tentative_g, nr, nc))

    return None  # No path found


def _timer_wall_positions(room: dict) -> set[tuple]:
    """Get currently blocked timer wall positions."""
    cells = set()
    if not room.get("timer_walls_visible", True):
        return cells
    tw = room.get("timer_walls", [])
    for wall in tw:
        if isinstance(wall, (list, tuple)):
            for cell in wall:
                if isinstance(cell, (list, tuple)) and len(cell) >= 2:
                    cells.add((cell[0], cell[1]))
    return cells
