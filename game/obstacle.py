# game/obstacle.py — 动态迷宫模块
#
# 提供两种动态元素：
#   1. MovingObstacle（移动障碍物）
#      — 在迷宫通道中随机游走的"敌人"，碰到玩家则重置。
#      — 移动速度可配置，以 perf_counter 计时，与帧率无关。
#
#   2. TimerWall（计时墙）
#      — 在"额外通道"上周期性开关的门墙。
#      — 实现步骤：先在迷宫中添加额外连接（打破纯树结构 → 有环图），
#        再对这些额外通道加装计时开关，保证原有通路始终可用。
from __future__ import annotations

import random
import time
from maze.maze import Maze


# ══════════════════════════════════════════════════
# 移动障碍物
# ══════════════════════════════════════════════════

class MovingObstacle:
    """
    在迷宫中随机游走的障碍物。

    数据结构：无额外结构，每帧在 maze.can_move() 的基础上随机选邻格移动。
    碰撞检测：在 game.py 的主循环中比较障碍物位置与玩家位置。
    """

    def __init__(self, maze: Maze, start_r: int, start_c: int, speed: float = 0.9):
        """
        参数：
          speed — 每秒移动格子数（0.5=慢, 1.0=正常, 2.0=快）
        """
        self.maze     = maze
        self.row      = start_r
        self.col      = start_c
        self._interval = 1.0 / max(0.1, speed)
        self._last_t   = time.perf_counter()

    @property
    def pos(self) -> tuple[int, int]:
        return (self.row, self.col)

    def update(self) -> bool:
        """
        更新障碍物位置（若到达移动间隔则移动一格）。
        返回 True 表示本次发生了移动。
        """
        now = time.perf_counter()
        if now - self._last_t < self._interval:
            return False
        self._last_t = now

        # 收集所有合法方向
        moves = [
            (self.row + dr, self.col + dc)
            for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]
            if self.maze.in_bounds(self.row + dr, self.col + dc)
            and self.maze.can_move(self.row, self.col, self.row + dr, self.col + dc)
        ]
        if moves:
            self.row, self.col = random.choice(moves)
            return True
        return False


def create_obstacles(
    maze: Maze,
    count: int = 2,
    speed: float = 0.9,
) -> list[MovingObstacle]:
    """
    在迷宫中生成若干移动障碍物，放置于远离起终点的区域。

    放置策略：曼哈顿距离大于 rows//2 的格子中随机选择，
    避免与起终点重叠。
    """
    obstacles: list[MovingObstacle] = []
    used = {maze.start, maze.end}
    min_dist = (maze.rows + maze.cols) // 3

    candidates = [
        (r, c)
        for r in range(maze.rows)
        for c in range(maze.cols)
        if (r, c) not in used
        and abs(r - maze.start[0]) + abs(c - maze.start[1]) >= min_dist
    ]
    random.shuffle(candidates)

    for pos in candidates[:count]:
        used.add(pos)
        obstacles.append(MovingObstacle(maze, pos[0], pos[1], speed))

    return obstacles


# ══════════════════════════════════════════════════
# 计时墙（TimerWall）
# ══════════════════════════════════════════════════

class TimerWall:
    """
    在一条"额外通道"上周期性开关的门墙。

    与原始迷宫树结构共存：原有的生成树通路不受影响，
    只有通过 _add_extra_passages() 额外打通的通道会被周期性封闭。

    状态：True = 开放（通道），False = 关闭（墙壁）
    """

    COLOR_OPEN  = None   # 由 themes 决定，在 renderer 中读取
    COLOR_CLOSE = None

    def __init__(
        self,
        maze: Maze,
        r1: int, c1: int,
        r2: int, c2: int,
        open_sec:  float = 3.0,
        close_sec: float = 2.0,
    ):
        self.maze       = maze
        self.r1, self.c1 = r1, c1
        self.r2, self.c2 = r2, c2
        self.open_sec   = open_sec
        self.close_sec  = close_sec
        self.is_open    = True
        self._last_t    = time.perf_counter()

        # 确保初始状态已打开通道
        self._set_wall(False)

    # 网格中该墙的位置
    @property
    def wall_grid(self) -> tuple[int, int]:
        gr1, gc1 = self.maze.cell_to_grid(self.r1, self.c1)
        gr2, gc2 = self.maze.cell_to_grid(self.r2, self.c2)
        return ((gr1 + gr2) // 2, (gc1 + gc2) // 2)

    def _set_wall(self, closed: bool) -> None:
        """修改迷宫网格：closed=True 封墙，closed=False 打开"""
        wr, wc = self.wall_grid
        self.maze.grid[wr][wc] = 1 if closed else 0

    def update(self) -> None:
        """根据计时器切换开/关状态"""
        now = time.perf_counter()
        duration = self.open_sec if self.is_open else self.close_sec
        if now - self._last_t >= duration:
            self.is_open = not self.is_open
            self._set_wall(not self.is_open)  # closed = not open
            self._last_t = now

    def seconds_until_toggle(self) -> float:
        """返回距离下次切换的剩余秒数（用于绘制警告动画）"""
        duration = self.open_sec if self.is_open else self.close_sec
        return max(0.0, duration - (time.perf_counter() - self._last_t))


def create_timer_walls(maze: Maze, count: int = 3) -> list[TimerWall]:
    """
    在迷宫中添加额外通道并为其安装计时墙。

    实现步骤：
      1. 在相邻格子之间寻找当前不相通的配对（即有墙的地方）
      2. 随机选取 count 对，打通并安装 TimerWall
      3. 这些通道形成"循环"，原生成树路径不受影响

    选取策略：优先选择迷宫中部区域的墙，避免在起终点附近添加。
    """
    timer_walls: list[TimerWall] = []
    candidates: list[tuple[int, int, int, int]] = []

    border_r = max(1, maze.rows // 5)
    border_c = max(1, maze.cols // 5)

    for r in range(border_r, maze.rows - border_r):
        for c in range(border_c, maze.cols - border_c - 1):
            # 检查向右是否有墙
            if not maze.can_move(r, c, r, c + 1):
                candidates.append((r, c, r, c + 1))

    for r in range(border_r, maze.rows - border_r - 1):
        for c in range(border_c, maze.cols - border_c):
            # 检查向下是否有墙
            if not maze.can_move(r, c, r + 1, c):
                candidates.append((r, c, r + 1, c))

    random.shuffle(candidates)
    for r1, c1, r2, c2 in candidates[:count]:
        open_t  = random.uniform(2.5, 4.5)
        close_t = random.uniform(1.5, 3.0)
        timer_walls.append(TimerWall(maze, r1, c1, r2, c2, open_t, close_t))

    return timer_walls
