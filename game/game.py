# game/game.py — Pygame 游戏主循环（整合音效/主题/成就/障碍物）
# 状态机：PLAYING ↔ PAUSED → WIN / LOSE，任意状态 ESC 退出
from __future__ import annotations

import time
import pygame

import time as _time_mod

from .player   import Player
from .renderer import Renderer, HEADER_HEIGHT, FOOTER_HEIGHT, notif_queue
from . import sound, themes, achievements
from .obstacle import create_obstacles, create_timer_walls
from .items    import create_items, COMPASS, SHIELD, TIMECAP, STAR

_MAX_W, _MAX_H = 1280, 820

_PLAYING = "playing"
_PAUSED  = "paused"
_WIN     = "win"
_LOSE    = "lose"

_MOVE_KEYS: dict[int, tuple[int, int]] = {
    pygame.K_w: (-1, 0), pygame.K_s: (1, 0),
    pygame.K_a: (0, -1), pygame.K_d: (0, 1),
    pygame.K_UP: (-1, 0), pygame.K_DOWN: (1, 0),
    pygame.K_LEFT: (0, -1), pygame.K_RIGHT: (0, 1),
}


def _calc_cell_size(rows: int, cols: int) -> int:
    area_h = _MAX_H - HEADER_HEIGHT - FOOTER_HEIGHT
    cs = min(area_h // (2 * rows + 1), _MAX_W // (2 * cols + 1), 36)
    return max(cs, 6)


def run_game(
    maze,
    dark_mode:   bool  = False,
    time_limit:  float | None = None,
    mode_name:   str   = "普通模式",
    with_obstacles: bool = False,
    with_timer_walls: bool = False,
    algorithm:   str   = "",
) -> dict:
    """
    启动 Pygame 窗口并运行迷宫游戏。

    返回：
      {'result':'win'|'lose'|'quit', 'time':float, 'steps':int,
       'reset_used':bool, 'rows':int, 'cols':int,
       'dark_mode':bool, 'time_limit':float|None, 'algorithm':str}
    """
    pygame.init()
    sound.load_all()   # 初始化音效（pygame.init 后调用）

    cs = _calc_cell_size(maze.rows, maze.cols)
    screen_w = (2 * maze.cols + 1) * cs
    screen_h = (2 * maze.rows + 1) * cs + HEADER_HEIGHT + FOOTER_HEIGHT
    screen   = pygame.display.set_mode((screen_w, screen_h))
    pygame.display.set_caption(f"迷宫游戏 — {mode_name}  [{maze.rows}×{maze.cols}]")
    clock = pygame.time.Clock()

    player   = Player(maze.start)
    renderer = Renderer(screen, maze, cs)

    # 可选动态元素
    obstacles   = create_obstacles(maze, count=2) if with_obstacles  else []
    timer_walls = create_timer_walls(maze, count=3) if with_timer_walls else []

    state          = _PLAYING
    visited_cells: set[tuple[int, int]] = {maze.start}
    start_time     = time.perf_counter()
    paused_total   = 0.0
    pause_ts       = 0.0
    elapsed        = 0.0
    reset_used     = False
    result         = {"result": "quit", "time": 0.0, "steps": 0}

    sound.play("start")

    running = True
    while running:

        # ── 事件 ──────────────────────────────────
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            elif event.type == pygame.KEYDOWN:
                key = event.key

                if key == pygame.K_ESCAPE:
                    running = False

                elif key == pygame.K_p:
                    if state == _PLAYING:
                        state    = _PAUSED
                        pause_ts = time.perf_counter()
                    elif state == _PAUSED:
                        paused_total += time.perf_counter() - pause_ts
                        state = _PLAYING

                elif key == pygame.K_t and state == _PLAYING:
                    # T 键：切换主题
                    new_name = themes.next_theme()
                    notif_queue.push(f"主题切换: {new_name}")

                elif key == pygame.K_r:
                    player.reset()
                    visited_cells = {maze.start}
                    state         = _PLAYING
                    start_time    = time.perf_counter()
                    paused_total  = 0.0
                    pause_ts      = 0.0
                    reset_used    = True
                    result        = {"result": "quit", "time": 0.0, "steps": 0}

                elif state == _PLAYING and key in _MOVE_KEYS:
                    dr, dc = _MOVE_KEYS[key]
                    if player.try_move(maze, dr, dc):
                        visited_cells.add(player.pos)
                        sound.play("move")
                        # 检查障碍物碰撞（移动后）
                        if any(obs.pos == player.pos for obs in obstacles):
                            notif_queue.push("被障碍物碰到！重置到起点")
                            player.reset()
                            visited_cells = {maze.start}
                            start_time    = time.perf_counter()
                            paused_total  = 0.0
                            reset_used    = True
                        elif player.pos == maze.end:
                            elapsed = time.perf_counter() - start_time - paused_total
                            result  = {
                                "result": "win", "time": elapsed,
                                "steps": player.steps,
                                "reset_used": reset_used,
                                "rows": maze.rows, "cols": maze.cols,
                                "dark_mode": dark_mode,
                                "time_limit": time_limit,
                                "algorithm": algorithm,
                            }
                            state = _WIN
                            sound.play("win")
                    else:
                        sound.play("wall")  # 撞墙音效

        # ── 更新动态元素 ──────────────────────────
        if state == _PLAYING:
            for obs in obstacles:
                obs.update()
                if obs.pos == player.pos:
                    notif_queue.push("被障碍物碰到！重置到起点")
                    player.reset()
                    visited_cells = {maze.start}
                    start_time    = time.perf_counter()
                    paused_total  = 0.0
                    reset_used    = True
            for tw in timer_walls:
                tw.update()

        # ── 计时 ──────────────────────────────────
        if state == _PLAYING:
            elapsed = time.perf_counter() - start_time - paused_total
            if time_limit is not None and elapsed >= time_limit:
                elapsed = time_limit
                result  = {
                    "result": "lose", "time": time_limit,
                    "steps": player.steps,
                }
                state = _LOSE
                sound.play("lose")
        elif state == _PAUSED:
            elapsed = pause_ts - start_time - paused_total

        # ── 绘制 ──────────────────────────────────
        screen.fill((10, 10, 10))
        renderer.draw_maze(
            player, dark_mode=dark_mode,
            visited_cells=visited_cells,
            obstacles=obstacles,
            timer_walls=timer_walls,
        )
        renderer.draw_header(
            elapsed, time_limit, mode_name,
            paused=(state == _PAUSED),
            theme_name=themes.get_name(),
        )
        footer_extra = ""
        if with_obstacles:   footer_extra += f"障碍:{len(obstacles)}  "
        if with_timer_walls: footer_extra += f"门墙:{len(timer_walls)}"
        renderer.draw_footer(player.steps, footer_extra)

        if state == _WIN:
            renderer.draw_overlay(
                "胜  利！",
                f"用时 {result['time']:.2f} s    共 {result['steps']} 步",
                (25, 150, 80, 190),
                hint="按  R  再玩一次          按  ESC  返回主菜单",
            )
        elif state == _LOSE:
            renderer.draw_overlay(
                "时  间  到！",
                "超出时间限制，游戏结束",
                (150, 25, 25, 190),
                hint="按  R  重试          按  ESC  返回主菜单",
            )
        elif state == _PAUSED:
            renderer.draw_overlay(
                "已  暂  停",
                "游戏已暂停，进度已保留",
                (35, 35, 70, 175),
                hint="按  P  继续          按  R  重置          按  ESC  退出",
            )

        pygame.display.flip()
        clock.tick(60)

    # ── 检测成就（胜利时）────────────────────────
    if result.get("result") == "win":
        newly = achievements.check_and_unlock(result)
        for key in newly:
            d = achievements.DEFS.get(key, {})
            notif_queue.push(f"成就解锁: {d.get('icon','')} {d.get('name','')}")
            sound.play("achievement")

    pygame.display.quit()
    pygame.quit()

    if result["result"] == "quit":
        result["steps"] = player.steps
    return result
