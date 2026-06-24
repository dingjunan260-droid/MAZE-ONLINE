# maze/maze.py — 迷宫核心数据结构
from __future__ import annotations   # 兼容 Python 3.9 的联合类型注解
#
# 迷宫使用"扩展网格"表示法：
#   - 对于 rows × cols 的迷宫，内部网格大小为 (2*rows+1) × (2*cols+1)
#   - 网格值：1 = 墙壁，0 = 通道
#   - 格子 (r, c) 的网格坐标为 (2r+1, 2c+1)
#   - 相邻格子间的墙位于两格中点，如 (r,c)↔(r,c+1) 的墙在 (2r+1, 2c+2)
#
#   示例（3×3 迷宫的初始网格，全为墙壁）：
#   1 1 1 1 1 1 1
#   1 · 1 · 1 · 1   ← · 表示格子位置
#   1 1 1 1 1 1 1
#   1 · 1 · 1 · 1
#   1 1 1 1 1 1 1
#   1 · 1 · 1 · 1
#   1 1 1 1 1 1 1


class Maze:
    """迷宫类：封装网格数据及常用操作"""

    def __init__(self, rows: int, cols: int):
        self.rows = rows
        self.cols = cols
        # 初始化全墙网格
        self.grid: list[list[int]] = [
            [1] * (2 * cols + 1) for _ in range(2 * rows + 1)
        ]
        self.start: tuple[int, int] = (0, 0)           # 起点格子坐标（行,列）
        self.end: tuple[int, int] = (rows - 1, cols - 1)  # 终点格子坐标

    # ──────────────────────────────────────────────
    # 坐标转换
    # ──────────────────────────────────────────────

    def cell_to_grid(self, r: int, c: int) -> tuple[int, int]:
        """格子坐标 → 扩展网格坐标"""
        return (2 * r + 1, 2 * c + 1)

    # ──────────────────────────────────────────────
    # 网格修改
    # ──────────────────────────────────────────────

    def open_cell(self, r: int, c: int) -> None:
        """将格子 (r, c) 设为通道"""
        gr, gc = self.cell_to_grid(r, c)
        self.grid[gr][gc] = 0

    def open_wall_between(self, r1: int, c1: int, r2: int, c2: int) -> None:
        """打通两个相邻格子 (r1,c1) 与 (r2,c2) 之间的墙壁，同时打开两个格子"""
        gr1, gc1 = self.cell_to_grid(r1, c1)
        gr2, gc2 = self.cell_to_grid(r2, c2)
        # 墙壁位于两格中点
        self.grid[(gr1 + gr2) // 2][(gc1 + gc2) // 2] = 0
        self.grid[gr1][gc1] = 0
        self.grid[gr2][gc2] = 0

    # ──────────────────────────────────────────────
    # 查询
    # ──────────────────────────────────────────────

    def in_bounds(self, r: int, c: int) -> bool:
        """判断格子坐标是否在迷宫范围内"""
        return 0 <= r < self.rows and 0 <= c < self.cols

    def can_move(self, r1: int, c1: int, r2: int, c2: int) -> bool:
        """判断能否从格子 (r1,c1) 移动到相邻格子 (r2,c2)（中间无墙）"""
        gr1, gc1 = self.cell_to_grid(r1, c1)
        gr2, gc2 = self.cell_to_grid(r2, c2)
        # 检查中间墙壁
        return self.grid[(gr1 + gr2) // 2][(gc1 + gc2) // 2] == 0

    def grid_size(self) -> tuple[int, int]:
        """返回扩展网格的行数和列数"""
        return (2 * self.rows + 1, 2 * self.cols + 1)

    # ──────────────────────────────────────────────
    # 序列化 / 反序列化（用于存档）
    # ──────────────────────────────────────────────

    def to_dict(self) -> dict:
        """将迷宫转换为可 JSON 序列化的字典"""
        return {
            "rows": self.rows,
            "cols": self.cols,
            "grid": self.grid,
            "start": list(self.start),
            "end": list(self.end),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Maze":
        """从字典还原迷宫对象"""
        maze = cls(data["rows"], data["cols"])
        maze.grid = data["grid"]
        maze.start = tuple(data["start"])
        maze.end = tuple(data["end"])
        return maze
