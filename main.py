# main.py — 迷宫游戏主入口（文本交互菜单）
from __future__ import annotations   # 兼容 Python 3.9 的联合类型注解
#
# 运行方式：  python main.py
# 依赖：      pip install pygame
#
# 菜单流程：
#   主菜单
#   ├─ 1. 生成新迷宫 → 选尺寸 → 选算法 → 选模式 → 选附加选项 → 启动游戏
#   ├─ 2. 加载存档   → 选存档 → 选模式 → 启动游戏
#   ├─ 3. 保存迷宫   → 输入文件名
#   ├─ 4. 查看排行榜
#   ├─ 5. 查看成就
#   └─ 6. 退出

import sys
import datetime

from maze.generator import ALGORITHMS
from data.save_load import save_maze, load_maze, list_saves
from data.leaderboard import add_entry, print_leaderboard


# ══════════════════════════════════════════════════
# 输入工具
# ══════════════════════════════════════════════════

def _get_int(prompt: str, lo: int, hi: int) -> int:
    """循环读取一个在 [lo, hi] 范围内的整数，带输入验证"""
    while True:
        raw = input(prompt).strip()
        if raw.isdigit() or (raw.startswith("-") and raw[1:].isdigit()):
            val = int(raw)
            if lo <= val <= hi:
                return val
        print(f"    ✗ 请输入 {lo}～{hi} 之间的整数，重试：")


def _choose_algorithm() -> tuple[str, str, object]:
    """
    显示算法菜单，返回 (选项key, 算法名称, 算法函数)
    数据结构：ALGORITHMS 是有序字典，键为选项编号，值为 (名称, 函数) 元组
    """
    print("\n  ┌─ 选择迷宫生成算法 ─────────────────────────────┐")
    for key, (name, _) in ALGORITHMS.items():
        desc = {
            "1": "通道长而弯曲，迷宫主干明显",
            "2": "分支均匀丰富，结构较复杂",
            "3": "直线墙壁为主，结构感强",
        }.get(key, "")
        print(f"  │  {key}. {name:<14}  {desc}")
    print("  └────────────────────────────────────────────────┘")
    keys = list(ALGORITHMS.keys())
    while True:
        ch = input(f"  请选择 [{'/'.join(keys)}]: ").strip()
        if ch in ALGORITHMS:
            name, fn = ALGORITHMS[ch]
            return ch, name, fn
        print("    ✗ 无效选项，请重试")


def _choose_mode() -> tuple[bool, float | None, str]:
    """
    显示游戏模式菜单。
    返回 (dark_mode: bool, time_limit: float|None, mode_name: str)
    """
    print("\n  ┌─ 选择游戏模式 ─────────────────────────────────┐")
    print("  │  1. 普通模式           正常视野，无时间限制    │")
    print("  │  2. 黑暗模式           视野仅 3 格，无时间限制 │")
    print("  │  3. 限时挑战           正常视野，限定通关时间  │")
    print("  │  4. 黑暗 + 限时        难度最高                │")
    print("  └────────────────────────────────────────────────┘")

    while True:
        ch = input("  请选择 [1/2/3/4]: ").strip()
        if ch == "1":
            return False, None, "普通模式"
        if ch == "2":
            return True, None, "黑暗模式"
        if ch == "3":
            t = _get_int("  设置时间限制（秒）[10-3600]: ", 10, 3600)
            return False, float(t), f"限时 {t}s"
        if ch == "4":
            t = _get_int("  设置时间限制（秒）[10-3600]: ", 10, 3600)
            return True, float(t), f"黑暗限时 {t}s"
        print("    ✗ 无效选项，请重试")


def _choose_extras() -> tuple[bool, bool]:
    """
    显示附加选项菜单，返回 (with_obstacles, with_timer_walls)。
    附加选项为可选的动态迷宫元素：
      - 移动障碍物：在迷宫内随机游走，碰到玩家则重置到起点
      - 计时墙：额外通道周期性开关，增加路线变化
    """
    print("\n  ┌─ 附加选项（动态迷宫元素）──────────────────────┐")
    print("  │  1. 无附加           标准迷宫，推荐新手        │")
    print("  │  2. 移动障碍物       随机游走敌人，碰到重置    │")
    print("  │  3. 计时墙           通道定时开闭，路径变化    │")
    print("  │  4. 障碍物 + 计时墙  最高难度组合              │")
    print("  └────────────────────────────────────────────────┘")

    while True:
        ch = input("  请选择 [1/2/3/4]: ").strip()
        if ch == "1": return False, False
        if ch == "2": return True,  False
        if ch == "3": return False, True
        if ch == "4": return True,  True
        print("    ✗ 无效选项，请重试")


# ══════════════════════════════════════════════════
# 游戏启动
# ══════════════════════════════════════════════════

def _start_game(maze, algo_name: str) -> None:
    """
    选择游戏模式和附加选项后启动 Pygame 游戏窗口。
    结果返回后记录到本地排行榜（data/leaderboard.json）。
    """
    dark, time_limit, mode_name = _choose_mode()
    with_obstacles, with_timer_walls = _choose_extras()

    extras_desc = []
    if with_obstacles:   extras_desc.append("移动障碍物")
    if with_timer_walls: extras_desc.append("计时墙")
    extra_str = f"  附加：{'+'.join(extras_desc)}" if extras_desc else ""

    print(f"\n  → 正在启动：{mode_name}  迷宫 {maze.rows}×{maze.cols}{extra_str}...")
    print("     （关闭 Pygame 窗口或按 ESC 可返回菜单）\n")

    from game.game import run_game
    result = run_game(
        maze,
        dark_mode        = dark,
        time_limit       = time_limit,
        mode_name        = mode_name,
        with_obstacles   = with_obstacles,
        with_timer_walls = with_timer_walls,
        algorithm        = algo_name,
    )

    # 显示结果并记录本地排行榜
    print()
    if result["result"] == "win":
        t = result["time"]
        s = result["steps"]
        print(f"  ★ 恭喜通关！用时 {t:.2f} 秒，共 {s} 步")
        add_entry(
            maze_size=f"{maze.rows}×{maze.cols}",
            algorithm=algo_name,
            mode=mode_name,
            time_sec=t,
            steps=s,
        )
        print("  ✔ 成绩已记录到本地排行榜")
        if result.get("reset_used"):
            print("  ℹ  本局使用了重置键（R），不计「一气呵成」成就")
    elif result["result"] == "lose":
        print("  ✗ 超时失败！下次加油～")
    else:
        print("  ← 已退出游戏")


# ══════════════════════════════════════════════════
# 主菜单
# ══════════════════════════════════════════════════

def main() -> None:
    current_maze = None
    current_algo = "未知"

    while True:
        print("\n" + "═" * 50)
        print("       迷 宫 游 戏  ·  数据结构综合实训")
        print("═" * 50)
        print("  1. 生成新迷宫")
        print("  2. 加载已有迷宫")
        print("  3. 保存当前迷宫")
        print("  4. 查看本地排行榜")
        print("  5. 查看成就系统")
        print("  6. 退出程序")
        print()
        print("  ── 多人游戏 ─────────────────────────────────")
        print("  运行 [python start_lobby.py] 启动游戏大厅")
        print("  在局域网任意设备用浏览器访问 http://<本机IP>:5000")
        if current_maze:
            print(f"\n  [ 当前迷宫：{current_maze.rows}×{current_maze.cols}  算法：{current_algo} ]")
        print()

        ch = input("  请选择操作 [1-6]: ").strip()

        # ── 1. 生成新迷宫 ──────────────────────────
        if ch == "1":
            print()
            rows = _get_int("  行数 [5-60]: ", 5, 60)
            cols = _get_int("  列数 [5-60]: ", 5, 60)
            _, algo_name, algo_fn = _choose_algorithm()

            print(f"\n  正在生成 {rows}×{cols} 迷宫（{algo_name}）...", end="", flush=True)
            current_maze = algo_fn(rows, cols)
            current_algo = algo_name
            print("  完成！")

            _start_game(current_maze, current_algo)

        # ── 2. 加载存档 ────────────────────────────
        elif ch == "2":
            saves = list_saves()
            if not saves:
                print("\n  暂无存档。请先生成并保存一个迷宫。")
                continue

            print("\n  ┌─ 可用存档 ──────────────────────────────────┐")
            for i, (fname, desc) in enumerate(saves, 1):
                print(f"  │  {i:>2}. {fname:<16}  {desc}")
            print("  └────────────────────────────────────────────┘")

            idx = _get_int(f"  请选择 [1-{len(saves)}]: ", 1, len(saves))
            fname, _ = saves[idx - 1]

            loaded = load_maze(fname)
            if loaded:
                current_maze = loaded["maze"]
                current_algo = loaded["algorithm"]
                print(f"  ✔ 已加载：{fname}  ({current_maze.rows}×{current_maze.cols})")
                _start_game(current_maze, current_algo)
            else:
                print("  ✗ 加载失败，请检查文件")

        # ── 3. 保存迷宫 ────────────────────────────
        elif ch == "3":
            if not current_maze:
                print("\n  尚无迷宫可保存，请先生成或加载迷宫。")
                continue

            name = input("  存档名称（直接回车使用时间戳）: ").strip()
            if not name:
                name = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")

            path = save_maze(current_maze, name, current_algo)
            print(f"  ✔ 已保存至：{path}")

        # ── 4. 本地排行榜 ──────────────────────────
        elif ch == "4":
            print_leaderboard()

        # ── 5. 成就系统 ────────────────────────────
        elif ch == "5":
            from game.achievements import print_achievements
            print_achievements()

        # ── 6. 退出 ────────────────────────────────
        elif ch == "6":
            print("\n  感谢游玩，再见！\n")
            sys.exit(0)

        else:
            print("  ✗ 无效选项，请输入 1-6")


if __name__ == "__main__":
    main()
