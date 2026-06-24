# game/items.py — 隐藏收集道具系统
#
# 道具类型（收集后立即触发效果）：
#   COMPASS  指南针 — 黑暗模式下临时揭示完整迷宫（5 秒）
#   SHIELD   护盾   — 抵消一次障碍物碰撞，不重置到起点
#   TIMECAP  时间胶囊 — 限时模式额外增加 30 秒
#   STAR     宝藏   — 仅计分，触发「寻宝达人」成就进度
#
# 数据结构：CollectibleItem 列表 + 已收集集合
#   放置策略：选取与起终点的曼哈顿距离均超过阈值的通道格子，随机分配类型
from __future__ import annotations

import random
from maze.maze import Maze


COMPASS = "compass"
SHIELD  = "shield"
TIMECAP = "timecap"
STAR    = "star"

_ALL_TYPES = [COMPASS, SHIELD, TIMECAP, STAR]

# 各类型权重（越高越常见）
_WEIGHTS = {COMPASS: 3, SHIELD: 3, TIMECAP: 2, STAR: 4}


class CollectibleItem:
    """
    放置在迷宫通道格子 (row, col) 上的可收集道具。

    属性：
      collected — True 表示已被玩家拾取，绘制时跳过
      reveal_end_time — COMPASS 道具激活后的截止时间（perf_counter）
    """

    def __init__(self, row: int, col: int, item_type: str):
        self.row      = row
        self.col      = col
        self.type     = item_type
        self.collected = False

    @property
    def pos(self) -> tuple[int, int]:
        return (self.row, self.col)

    # 显示名称（用于通知弹窗）
    def display_name(self) -> str:
        return {
            COMPASS: "指南针（临时揭示迷宫）",
            SHIELD:  "护盾（抵消一次碰撞）",
            TIMECAP: "时间胶囊（+30 秒）",
            STAR:    "宝藏★",
        }.get(self.type, self.type)


def create_items(maze: Maze, count: int = 5) -> list[CollectibleItem]:
    """
    在迷宫中生成 count 个道具，放置在远离起终点的通道格子。

    放置策略：
      - 格子必须是通道（open_cell 已打开）
      - 与起点和终点的曼哈顿距离均 ≥ min_dist
      - 不重叠放置
    """
    items: list[CollectibleItem] = []
    min_dist = max(2, (maze.rows + maze.cols) // 4)
    used = {maze.start, maze.end}

    candidates = [
        (r, c)
        for r in range(maze.rows)
        for c in range(maze.cols)
        if (r, c) not in used
        and maze.grid[2 * r + 1][2 * c + 1] == 0  # 通道格子
        and abs(r - maze.start[0]) + abs(c - maze.start[1]) >= min_dist
        and abs(r - maze.end[0])   + abs(c - maze.end[1])   >= min_dist
    ]
    random.shuffle(candidates)

    # 按权重分配道具类型
    types  = list(_WEIGHTS.keys())
    weights = [_WEIGHTS[t] for t in types]

    for pos in candidates[:count]:
        used.add(pos)
        chosen = random.choices(types, weights=weights, k=1)[0]
        items.append(CollectibleItem(pos[0], pos[1], chosen))

    return items
