# game/player.py — 玩家类
from __future__ import annotations   # 兼容 Python 3.9


class Player:
    """玩家：记录当前位置、起始位置和移动步数"""

    def __init__(self, start: tuple[int, int]):
        self.start = start
        self.row, self.col = start
        self.steps: int = 0  # 累计移动步数

    @property
    def pos(self) -> tuple[int, int]:
        """当前格子坐标 (row, col)"""
        return (self.row, self.col)

    def reset(self) -> None:
        """重置到起点"""
        self.row, self.col = self.start
        self.steps = 0

    def try_move(self, maze, dr: int, dc: int) -> bool:
        """
        尝试向 (dr, dc) 方向移动一格。
        若目标格在范围内且无墙阻隔，则移动并返回 True；否则返回 False。
        """
        nr, nc = self.row + dr, self.col + dc
        if maze.in_bounds(nr, nc) and maze.can_move(self.row, self.col, nr, nc):
            self.row, self.col = nr, nc
            self.steps += 1
            return True
        return False
