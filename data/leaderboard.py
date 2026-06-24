# data/leaderboard.py — 排行榜管理
#
# 存储格式：项目根目录下的 leaderboard.json
# 每条记录包含：maze_size, algorithm, mode, time_sec, steps, date
# 所有记录按通关用时升序排列，最多保留 50 条。

import os
import json
import datetime

_LB_FILE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "leaderboard.json")
_MAX_ENTRIES = 50


def _load_all() -> list[dict]:
    """读取全部排行榜数据，文件不存在时返回空列表"""
    if not os.path.exists(_LB_FILE):
        return []
    try:
        with open(_LB_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError):
        return []


def _save_all(entries: list[dict]) -> None:
    """将排行榜数据写回文件"""
    with open(_LB_FILE, "w", encoding="utf-8") as f:
        json.dump(entries, f, ensure_ascii=False, indent=2)


def add_entry(
    maze_size: str,
    algorithm: str,
    mode: str,
    time_sec: float,
    steps: int,
) -> None:
    """
    添加一条通关记录。
    插入后按用时升序重新排序，超过上限时删除末尾记录。

    参数：
      maze_size — 如 "10×10"
      algorithm — 生成算法名
      mode      — 游戏模式名（如 "普通模式"、"限时60s"）
      time_sec  — 通关用时（秒）
      steps     — 通关步数
    """
    entries = _load_all()
    entries.append({
        "maze_size": maze_size,
        "algorithm": algorithm,
        "mode":      mode,
        "time_sec":  round(time_sec, 3),
        "steps":     steps,
        "date":      datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
    })
    # 按用时升序排列
    entries.sort(key=lambda e: e["time_sec"])
    # 截断到最大条数
    entries = entries[:_MAX_ENTRIES]
    _save_all(entries)


def get_leaderboard() -> list[dict]:
    """返回当前排行榜（已按用时排序）"""
    return _load_all()


def print_leaderboard() -> None:
    """在终端格式化打印排行榜"""
    entries = _load_all()
    if not entries:
        print("\n  排行榜暂无记录。通关后会自动记录成绩。")
        return

    print("\n" + "=" * 72)
    print("                        排 行 榜  TOP " + str(min(len(entries), _MAX_ENTRIES)))
    print("=" * 72)
    header = f"  {'排名':^4}  {'迷宫':^6}  {'算法':^12}  {'模式':^10}  {'用时(s)':>8}  {'步数':>5}  {'日期'}"
    print(header)
    print("-" * 72)

    for i, e in enumerate(entries, 1):
        # 算法名可能较长，截断显示
        algo = e.get("algorithm", "?")
        if len(algo) > 10:
            algo = algo[:9] + "…"
        print(
            f"  {i:^4}  "
            f"{e.get('maze_size','?'):^6}  "
            f"{algo:^12}  "
            f"{e.get('mode','?'):^10}  "
            f"{e.get('time_sec', 0):>8.2f}  "
            f"{e.get('steps', 0):>5}  "
            f"{e.get('date','?')}"
        )

    print("=" * 72)
