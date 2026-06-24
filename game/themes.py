# game/themes.py — 视觉主题系统
# 提供 5 套预定义配色方案，可在主菜单中切换，无需重启游戏。
# renderer.py 通过 themes.current() 动态获取颜色，实现运行时主题切换。
from __future__ import annotations

# ──────────────────────────────────────────────────────────────
# 主题定义
# 每个主题是 key→RGB 元组 的字典
# ──────────────────────────────────────────────────────────────
THEMES: dict[str, dict[str, tuple[int, int, int]]] = {
    "经典": {
        "wall":       (45,  45,  50),
        "path":       (245, 242, 235),
        "start":      (76,  200, 120),
        "end":        (220, 65,  65),
        "player":     (50,  130, 230),
        "player_rim": (20,  60,  140),
        "player_hi":  (150, 200, 255),
        "visited":    (215, 228, 250),
        "fog":        (10,  10,  10),
        "header_bg":  (28,  28,  45),
        "footer_bg":  (28,  28,  45),
        "divider":    (60,  60,  90),
        "obstacle":   (220, 60,  60),
        "timer_open": (200, 200, 50),
        "timer_close":(230, 100, 30),
        "item_compass":(80,  200, 240),
        "item_shield": (80,  220, 120),
        "item_timecap":(240, 180, 60),
        "item_star":   (255, 215, 0),
    },
    "暗夜": {
        "wall":       (15,  15,  25),
        "path":       (50,  50,  75),
        "start":      (0,   200, 120),
        "end":        (220, 40,  40),
        "player":     (100, 210, 255),
        "player_rim": (30,  80,  160),
        "player_hi":  (180, 230, 255),
        "visited":    (70,  70,  110),
        "fog":        (5,   5,   8),
        "header_bg":  (10,  10,  20),
        "footer_bg":  (10,  10,  20),
        "divider":    (40,  40,  70),
        "obstacle":   (255, 80,  80),
        "timer_open": (220, 220, 60),
        "timer_close":(255, 120, 40),
        "item_compass":(60,  180, 220),
        "item_shield": (60,  200, 100),
        "item_timecap":(220, 160, 40),
        "item_star":   (240, 200, 0),
    },
    "森林": {
        "wall":       (35,  65,  25),
        "path":       (205, 235, 185),
        "start":      (50,  185, 50),
        "end":        (220, 85,  40),
        "player":     (255, 200, 50),
        "player_rim": (180, 140, 20),
        "player_hi":  (255, 240, 180),
        "visited":    (185, 220, 165),
        "fog":        (5,   15,  5),
        "header_bg":  (25,  50,  18),
        "footer_bg":  (25,  50,  18),
        "divider":    (50,  90,  35),
        "obstacle":   (210, 50,  50),
        "timer_open": (255, 240, 60),
        "timer_close":(240, 120, 30),
        "item_compass":(60,  200, 230),
        "item_shield": (60,  220, 120),
        "item_timecap":(230, 180, 60),
        "item_star":   (255, 215, 0),
    },
    "海洋": {
        "wall":       (20,  50,  110),
        "path":       (205, 235, 255),
        "start":      (40,  200, 200),
        "end":        (255, 120, 50),
        "player":     (255, 255, 100),
        "player_rim": (180, 150, 20),
        "player_hi":  (255, 255, 200),
        "visited":    (180, 215, 245),
        "fog":        (5,   10,  30),
        "header_bg":  (10,  30,  75),
        "footer_bg":  (10,  30,  75),
        "divider":    (25,  60,  130),
        "obstacle":   (255, 80,  50),
        "timer_open": (255, 240, 60),
        "timer_close":(255, 140, 30),
        "item_compass":(80,  220, 255),
        "item_shield": (80,  240, 140),
        "item_timecap":(255, 200, 60),
        "item_star":   (255, 230, 0),
    },
    "沙漠": {
        "wall":       (110, 75,  20),
        "path":       (255, 243, 205),
        "start":      (45,  200, 100),
        "end":        (210, 55,  55),
        "player":     (50,  100, 210),
        "player_rim": (20,  60,  140),
        "player_hi":  (150, 200, 255),
        "visited":    (245, 230, 185),
        "fog":        (20,  10,  0),
        "header_bg":  (75,  50,  15),
        "footer_bg":  (75,  50,  15),
        "divider":    (120, 90,  30),
        "obstacle":   (200, 50,  50),
        "timer_open": (240, 230, 50),
        "timer_close":(230, 110, 30),
        "item_compass":(70,  190, 230),
        "item_shield": (70,  210, 110),
        "item_timecap":(230, 175, 50),
        "item_star":   (255, 210, 0),
    },
}

THEME_NAMES: list[str] = list(THEMES.keys())
_current_name: str = "经典"


def current() -> dict[str, tuple[int, int, int]]:
    """返回当前主题的颜色字典"""
    return THEMES[_current_name]


def set_theme(name: str) -> bool:
    """切换主题，返回是否成功"""
    global _current_name
    if name in THEMES:
        _current_name = name
        return True
    return False


def get_name() -> str:
    """返回当前主题名称"""
    return _current_name


def next_theme() -> str:
    """切换到下一个主题并返回新主题名"""
    idx = THEME_NAMES.index(_current_name)
    set_theme(THEME_NAMES[(idx + 1) % len(THEME_NAMES)])
    return _current_name
