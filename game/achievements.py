# game/achievements.py — 成就系统
# 10 个成就，按游戏结果自动检测并解锁，持久化存储到 achievements.json。
from __future__ import annotations

import json
import os

_FILE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "achievements.json")

# ──────────────────────────────────────────────────────────────
# 成就定义
# ──────────────────────────────────────────────────────────────
DEFS: dict[str, dict[str, str]] = {
    "first_win":    {"name": "初出茅庐",   "icon": "[*]", "desc": "成功通关第一局"},
    "speed_run":    {"name": "速通大师",   "icon": "[!]", "desc": "60 秒内通关 10×10 以上迷宫"},
    "dark_win":     {"name": "黑暗探险家", "icon": "[D]", "desc": "在黑暗模式下成功通关"},
    "timed_win":    {"name": "时间战士",   "icon": "[T]", "desc": "在限时模式下成功通关"},
    "dark_timed":   {"name": "极限挑战者", "icon": "[X]", "desc": "同时开启黑暗+限时模式并通关"},
    "big_maze":     {"name": "迷宫征服者", "icon": "[M]", "desc": "通关 30×30 以上的迷宫"},
    "steps_1000":   {"name": "长征路上",   "icon": "[S]", "desc": "累计移动步数达到 1000"},
    "wins_10":      {"name": "百折不挠",   "icon": "[W]", "desc": "累计通关 10 次"},
    "all_algos":    {"name": "算法全能",   "icon": "[A]", "desc": "用三种算法各通关一次"},
    "no_reset":     {"name": "一气呵成",   "icon": "[P]", "desc": "不重置直接通关（步数 ≤ 格子数×2）"},
    "item_5":       {"name": "寻宝达人",   "icon": "[I]", "desc": "单局收集 5 个道具"},
    "item_compass": {"name": "探路先锋",   "icon": "[C]", "desc": "使用指南针道具（黑暗模式揭示迷宫）"},
    "item_shield":  {"name": "铁壁铜墙",   "icon": "[G]", "desc": "护盾道具成功抵挡一次障碍物碰撞"},
}


# ──────────────────────────────────────────────────────────────
# 数据读写
# ──────────────────────────────────────────────────────────────

def _load() -> dict:
    if os.path.exists(_FILE):
        try:
            with open(_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {
        "unlocked": [],
        "stats": {
            "total_wins":    0,
            "total_steps":   0,
            "algos_used":    [],
            "dark_wins":     0,
            "timed_wins":    0,
            "dark_timed_wins": 0,
            "total_items":   0,
        },
    }


def _save(data: dict) -> None:
    with open(_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


# ──────────────────────────────────────────────────────────────
# 核心接口
# ──────────────────────────────────────────────────────────────

def check_and_unlock(game_result: dict) -> list[str]:
    """
    根据一局游戏的结果更新统计数据并检测新成就。

    参数 game_result 字典字段：
      result      — 'win' | 'lose' | 'quit'
      time        — 通关用时（秒）
      steps       — 通关步数
      rows, cols  — 迷宫尺寸
      dark_mode   — 是否黑暗模式
      time_limit  — 时间限制（None=无限制）
      algorithm   — 生成算法名称
      reset_used  — 本局是否按过 R 键重置

    返回：本次新解锁的成就 key 列表
    """
    if game_result.get("result") != "win":
        return []

    data    = _load()
    unlocked = set(data["unlocked"])
    stats   = data["stats"]
    newly   : list[str] = []

    def unlock(key: str):
        if key not in unlocked:
            unlocked.add(key)
            newly.append(key)

    # ── 更新统计 ──────────────────────────────────────
    steps  = game_result.get("steps", 0)
    rows   = game_result.get("rows", 0)
    cols   = game_result.get("cols", 0)
    t      = game_result.get("time", 9999.0)
    dark   = game_result.get("dark_mode", False)
    timed  = game_result.get("time_limit") is not None
    algo   = game_result.get("algorithm", "")

    stats["total_wins"]  += 1
    stats["total_steps"] += steps
    if dark:   stats["dark_wins"]       += 1
    if timed:  stats["timed_wins"]      += 1
    if dark and timed: stats["dark_timed_wins"] += 1
    if algo and algo not in stats["algos_used"]:
        stats["algos_used"].append(algo)

    # ── 检测成就 ──────────────────────────────────────
    if stats["total_wins"] >= 1:                                unlock("first_win")
    if t <= 60 and rows >= 10 and cols >= 10:                   unlock("speed_run")
    if dark:                                                    unlock("dark_win")
    if timed:                                                   unlock("timed_win")
    if dark and timed:                                          unlock("dark_timed")
    if rows >= 30 and cols >= 30:                               unlock("big_maze")
    if stats["total_steps"] >= 1000:                            unlock("steps_1000")
    if stats["total_wins"] >= 10:                               unlock("wins_10")
    if len(stats["algos_used"]) >= 3:                           unlock("all_algos")
    if (not game_result.get("reset_used", True)
            and steps <= rows * cols * 2):                      unlock("no_reset")
    # 道具相关成就
    if game_result.get("items_collected", 0) >= 5:             unlock("item_5")
    if game_result.get("used_compass"):                        unlock("item_compass")
    if game_result.get("shield_blocked"):                      unlock("item_shield")

    data["unlocked"] = list(unlocked)
    data["stats"]    = stats
    _save(data)
    return newly


def get_all() -> list[dict]:
    """返回所有成就及其解锁状态，供 UI 展示"""
    data     = _load()
    unlocked = set(data["unlocked"])
    return [
        {
            "key":      key,
            "name":     d["name"],
            "icon":     d["icon"],
            "desc":     d["desc"],
            "unlocked": key in unlocked,
        }
        for key, d in DEFS.items()
    ]


def get_stats() -> dict:
    """返回当前统计数据"""
    return _load()["stats"]


def print_achievements() -> None:
    """在终端格式化输出成就列表"""
    data     = _load()
    stats    = data["stats"]
    unlocked = set(data["unlocked"])

    print("\n" + "=" * 52)
    print("                  成 就 系 统")
    print("=" * 52)
    print(f"  总通关: {stats.get('total_wins',0)} 次  "
          f"总步数: {stats.get('total_steps',0)}  "
          f"黑暗通关: {stats.get('dark_wins',0)}  "
          f"限时通关: {stats.get('timed_wins',0)}")
    print("-" * 52)
    done = sum(1 for k in DEFS if k in unlocked)
    print(f"  已解锁 {done}/{len(DEFS)}")
    print("-" * 52)
    for key, d in DEFS.items():
        mark = "[已解锁]" if key in unlocked else "[      ]"
        print(f"  {mark} {d['icon']} {d['name']:8s}  {d['desc']}")
    print("=" * 52)
