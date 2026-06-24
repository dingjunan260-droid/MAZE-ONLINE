"""Bot difficulty configuration."""

from dataclasses import dataclass


@dataclass
class BotDifficulty:
    """Difficulty controls only decision pacing, not rule bypassing."""
    name: str               # Display name
    tick_interval: float    # Seconds between move decisions (lower = faster)
    replan_chance: float    # 0.0-1.0: chance to replan path each tick
    reaction_delay: float   # Extra delay factor (multiplied with tick_interval)
    level: int = 2          # 1=random, 2=basic A*, 3=dynamic A*


# ── Presets ──
EASY = BotDifficulty(
    name="简单",
    tick_interval=0.8,
    replan_chance=0.1,
    reaction_delay=1.0,
    level=1,
)

NORMAL = BotDifficulty(
    name="普通",
    tick_interval=0.5,
    replan_chance=0.3,
    reaction_delay=0.8,
    level=2,
)

HARD = BotDifficulty(
    name="困难",
    tick_interval=0.3,
    replan_chance=0.6,
    reaction_delay=0.5,
    level=3,
)

EXTREME = BotDifficulty(
    name="极难",
    tick_interval=0.15,
    replan_chance=0.9,
    reaction_delay=0.3,
    level=3,
)


DIFFICULTY_PRESETS = {
    "easy": EASY,
    "normal": NORMAL,
    "hard": HARD,
    "extreme": EXTREME,
}
