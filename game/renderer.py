# game/renderer.py — Pygame 迷宫渲染器（含主题、障碍物、成就弹窗）
from __future__ import annotations

import os
import time
import pygame

from . import themes   # 主题系统，动态读取颜色

# ── 固定 UI 布局常量 ──────────────────────────────────────────
HEADER_HEIGHT: int = 60
FOOTER_HEIGHT: int = 40

# ── 黑暗模式可见半径（单位：格子数）─────────────────────────
VISION_RADIUS: float = 3.0

# ── 成就弹窗显示时长（秒）───────────────────────────────────
NOTIF_DURATION: float = 3.5


def _load_font(size: int, bold: bool = False) -> pygame.font.Font:
    """加载支持中文的字体（按平台优先级依次尝试）"""
    for path in [
        "C:/Windows/Fonts/msyh.ttc",
        "C:/Windows/Fonts/simhei.ttf",
        "C:/Windows/Fonts/simsun.ttc",
        "/usr/share/fonts/wqy-microhei/wqy-microhei.ttc",
        "/System/Library/Fonts/PingFang.ttc",
    ]:
        if os.path.exists(path):
            return pygame.font.Font(path, size)
    return pygame.font.SysFont("arial", size, bold=bold)


# ══════════════════════════════════════════════════
# 成就弹窗队列（轻量通知系统）
# ══════════════════════════════════════════════════

class _NotifQueue:
    """管理游戏内成就弹窗：FIFO 队列，每条显示 NOTIF_DURATION 秒"""

    def __init__(self):
        self._queue: list[str] = []
        self._current: str | None = None
        self._show_at: float = 0.0

    def push(self, text: str) -> None:
        self._queue.append(text)

    def draw(self, screen: pygame.Surface, font: pygame.font.Font) -> None:
        now = time.perf_counter()
        if self._current is None or now - self._show_at > NOTIF_DURATION:
            if self._queue:
                self._current = self._queue.pop(0)
                self._show_at = now
            else:
                self._current = None
                return

        if self._current is None:
            return

        elapsed = now - self._show_at
        # 淡入（头 0.25s）/ 保持 / 淡出（尾 0.5s）
        if elapsed < 0.25:
            alpha = int(255 * elapsed / 0.25)
        elif elapsed > NOTIF_DURATION - 0.5:
            alpha = int(255 * (NOTIF_DURATION - elapsed) / 0.5)
        else:
            alpha = 255

        text_surf = font.render(self._current, True, (255, 240, 100))
        w = text_surf.get_width() + 24
        h = text_surf.get_height() + 12

        box = pygame.Surface((w, h), pygame.SRCALPHA)
        box.fill((40, 30, 10, min(210, alpha)))
        pygame.draw.rect(box, (200, 160, 30, alpha), box.get_rect(), 2)

        sx = screen.get_width() - w - 10
        sy = HEADER_HEIGHT + 10
        screen.blit(box, (sx, sy))

        text_surf.set_alpha(alpha)
        screen.blit(text_surf, (sx + 12, sy + 6))


# 全局弹窗队列（单例，由 game.py 调用 push）
notif_queue = _NotifQueue()


# ══════════════════════════════════════════════════
# Renderer 类
# ══════════════════════════════════════════════════

class Renderer:
    """
    迷宫游戏的 Pygame 渲染器。
    颜色全部通过 themes.current() 动态读取，支持运行时主题切换。

    坐标系：
      格子坐标 (r, c)  → 扩展网格 (2r+1, 2c+1)
      网格坐标 (gr,gc) → 像素 (offset_x + gc*cs, offset_y + gr*cs)
    """

    def __init__(self, screen: pygame.Surface, maze, cell_size: int):
        self.screen    = screen
        self.maze      = maze
        self.cell_size = cell_size
        self.offset_x  = 0
        self.offset_y  = HEADER_HEIGHT

        pygame.font.init()
        self.font_sm = _load_font(16)
        self.font_md = _load_font(22)
        self.font_lg = _load_font(38, bold=True)
        self.font_xl = _load_font(54, bold=True)

    # ── 内部工具 ──────────────────────────────────

    def _rect(self, gr: int, gc: int) -> pygame.Rect:
        cs = self.cell_size
        return pygame.Rect(self.offset_x + gc * cs, self.offset_y + gr * cs, cs, cs)

    def _is_visible(self, gr: int, gc: int, pr: int, pc: int) -> bool:
        """
        黑暗模式可见性：欧氏距离法。
        玩家网格中心 = (2pr+1, 2pc+1)；格子空间距离 = 网格距离 / 2。
        d ≤ VISION_RADIUS 则可见。
        """
        pgr, pgc = 2 * pr + 1, 2 * pc + 1
        dr = (gr - pgr) / 2.0
        dc = (gc - pgc) / 2.0
        return dr * dr + dc * dc <= VISION_RADIUS ** 2

    # ── 迷宫主体绘制 ──────────────────────────────

    def draw_maze(
        self,
        player,
        dark_mode: bool = False,
        visited_cells: set | None = None,
        obstacles: list | None = None,
        timer_walls: list | None = None,
    ) -> None:
        """
        绘制迷宫网格、玩家、障碍物和计时墙。

        参数：
          obstacles   — MovingObstacle 列表
          timer_walls — TimerWall 列表
        """
        th = themes.current()
        maze = self.maze
        gr_total, gc_total = maze.grid_size()
        pr, pc = player.row, player.col

        # 收集计时墙网格位置（用于特殊着色）
        timer_wall_map: dict[tuple[int, int], object] = {}
        if timer_walls:
            for tw in timer_walls:
                timer_wall_map[tw.wall_grid] = tw

        for gr in range(gr_total):
            for gc in range(gc_total):
                rect = self._rect(gr, gc)

                # 黑暗模式：视野外填充雾色
                if dark_mode and not self._is_visible(gr, gc, pr, pc):
                    pygame.draw.rect(self.screen, th["fog"], rect)
                    continue

                tw = timer_wall_map.get((gr, gc))

                if maze.grid[gr][gc] == 1:
                    # 计时墙（关闭中）用橙色标记
                    if tw is not None:
                        color = th["timer_close"]
                    else:
                        color = th["wall"]
                    pygame.draw.rect(self.screen, color, rect)
                else:
                    # 通道
                    if gr % 2 == 1 and gc % 2 == 1:
                        cell_r, cell_c = gr // 2, gc // 2
                        if (cell_r, cell_c) == maze.start:
                            color = th["start"]
                        elif (cell_r, cell_c) == maze.end:
                            color = th["end"]
                        elif (not dark_mode and visited_cells
                              and (cell_r, cell_c) in visited_cells):
                            color = th["visited"]
                        else:
                            color = th["path"]
                    else:
                        color = th["path"]
                    pygame.draw.rect(self.screen, color, rect)

                    # 计时墙（开放中）在通道上叠加黄色细边
                    if tw is not None:
                        sec = tw.seconds_until_toggle()
                        # 即将关闭时（<1s）叠加橙色警告
                        warn_color = th["timer_open"] if sec > 1.0 else th["timer_close"]
                        pygame.draw.rect(self.screen, warn_color, rect, 2)

        # 绘制移动障碍物（红/橙色圆形）
        if obstacles:
            self._draw_obstacles(obstacles, dark_mode, pr, pc)

        # 绘制玩家
        self._draw_player(pr, pc)

        # 成就弹窗
        notif_queue.draw(self.screen, self.font_sm)

    def _draw_player(self, pr: int, pc: int) -> None:
        th = themes.current()
        cs = self.cell_size
        rect = self._rect(2 * pr + 1, 2 * pc + 1)
        cx, cy = rect.center
        r = max(2, cs // 2 - max(2, cs // 8))
        pygame.draw.circle(self.screen, th["player_rim"], (cx, cy), r + 2)
        pygame.draw.circle(self.screen, th["player"],     (cx, cy), r)
        if cs >= 12:
            pygame.draw.circle(
                self.screen, th["player_hi"],
                (cx - r // 3, cy - r // 3), max(1, r // 4),
            )

    def _draw_obstacles(
        self,
        obstacles: list,
        dark_mode: bool,
        pr: int, pc: int,
    ) -> None:
        th = themes.current()
        cs = self.cell_size
        for obs in obstacles:
            or_, oc = obs.row, obs.col
            if dark_mode and not self._is_visible(2 * or_ + 1, 2 * oc + 1, pr, pc):
                continue  # 黑暗模式下视野外的障碍物不可见
            rect = self._rect(2 * or_ + 1, 2 * oc + 1)
            cx, cy = rect.center
            r = max(2, cs // 2 - max(3, cs // 6))
            pygame.draw.circle(self.screen, (120, 30, 30), (cx, cy), r + 2)
            pygame.draw.circle(self.screen, th["obstacle"],  (cx, cy), r)
            # 中心白点
            if cs >= 12:
                pygame.draw.circle(self.screen, (255, 220, 220), (cx, cy), max(1, r // 3))

    # ── 顶部信息栏 ────────────────────────────────

    def draw_header(
        self,
        elapsed: float,
        time_limit: float | None,
        mode_name: str,
        paused: bool = False,
        theme_name: str = "",
    ) -> None:
        th = themes.current()
        w  = self.screen.get_width()
        pygame.draw.rect(self.screen, th["header_bg"], pygame.Rect(0, 0, w, HEADER_HEIGHT))
        pygame.draw.line(self.screen, th["divider"], (0, HEADER_HEIGHT - 1), (w, HEADER_HEIGHT - 1), 1)

        mid_y = HEADER_HEIGHT // 2
        TEXT_WHITE = (240, 240, 240)
        TEXT_WARN  = (255, 150, 30)
        TEXT_DIM   = (155, 155, 178)
        TEXT_PAUSE = (255, 210, 60)

        # 左：计时器
        if time_limit is not None:
            remaining  = max(0.0, time_limit - elapsed)
            timer_str  = f"剩余  {remaining:6.1f} s"
            t_color    = TEXT_WARN if remaining < 10 else TEXT_WHITE
        else:
            timer_str = f"用时  {elapsed:6.1f} s"
            t_color   = TEXT_WHITE
        t_s = self.font_md.render(timer_str, True, t_color)
        self.screen.blit(t_s, (14, mid_y - t_s.get_height() // 2))

        # 中：模式 + 主题名
        center_str = f"{mode_name}  [{theme_name}]" if theme_name else mode_name
        m_s = self.font_md.render(center_str, True, TEXT_DIM)
        self.screen.blit(m_s, (w // 2 - m_s.get_width() // 2, mid_y - m_s.get_height() // 2))

        # 右：暂停
        if paused:
            p_s = self.font_md.render("[ 已  暂  停 ]", True, TEXT_PAUSE)
            self.screen.blit(p_s, (w - p_s.get_width() - 14, mid_y - p_s.get_height() // 2))

    # ── 底部提示栏 ────────────────────────────────

    def draw_footer(self, steps: int, extra: str = "") -> None:
        th = themes.current()
        w, h = self.screen.get_width(), self.screen.get_height()
        fy = h - FOOTER_HEIGHT
        pygame.draw.rect(self.screen, th["footer_bg"], pygame.Rect(0, fy, w, FOOTER_HEIGHT))
        pygame.draw.line(self.screen, th["divider"], (0, fy), (w, fy), 1)

        hint = (
            f"WASD/方向键 移动    P 暂停    R 重置    T 切换主题    ESC 退出"
            f"    步数:{steps}"
        )
        if extra:
            hint += f"    {extra}"
        s = self.font_sm.render(hint, True, (155, 155, 178))
        self.screen.blit(s, (w // 2 - s.get_width() // 2, fy + FOOTER_HEIGHT // 2 - s.get_height() // 2))

    # ── 半透明遮罩层（胜利/失败/暂停）───────────────

    def draw_overlay(
        self,
        title: str,
        subtitle: str,
        rgba: tuple,
        hint: str = "按  R  重试          按  ESC  返回主菜单",
    ) -> None:
        overlay = pygame.Surface(self.screen.get_size(), pygame.SRCALPHA)
        overlay.fill(rgba)
        self.screen.blit(overlay, (0, 0))

        cx = self.screen.get_width()  // 2
        cy = self.screen.get_height() // 2

        title_s = self.font_xl.render(title, True, (255, 255, 255))
        self.screen.blit(title_s, (cx - title_s.get_width() // 2, cy - 85))

        sub_s = self.font_lg.render(subtitle, True, (220, 220, 220))
        self.screen.blit(sub_s, (cx - sub_s.get_width() // 2, cy + 5))

        hint_s = self.font_md.render(hint, True, (175, 175, 200))
        self.screen.blit(hint_s, (cx - hint_s.get_width() // 2, cy + 68))
