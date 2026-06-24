# game/sound.py — 程序化音效系统
# 无需外部音频文件：使用数学函数生成正弦波音效，通过 pygame.mixer 播放。
#
# 音效列表：
#   move        — 移动成功（短促高频点击）
#   wall        — 撞墙失败（低频碰撞）
#   win         — 通关胜利（上行旋律）
#   lose        — 超时失败（下行音调）
#   achievement — 成就解锁（三音和弦）
#   start       — 游戏开始（双音提示）
from __future__ import annotations

import math
import struct
import pygame

_SAMPLE_RATE = 22050   # 采样率（Hz）
_BIT_DEPTH   = -16    # 16-bit 有符号
_CHANNELS    = 2      # 立体声

# 已加载的音效字典，key 为名称，value 为 pygame.mixer.Sound 或 None
_sounds: dict[str, pygame.mixer.Sound | None] = {}


def _init_mixer() -> bool:
    """初始化 pygame.mixer，若已初始化则跳过。失败时静默返回 False。"""
    if pygame.mixer.get_init():
        return True
    try:
        pygame.mixer.init(
            frequency=_SAMPLE_RATE, size=_BIT_DEPTH,
            channels=_CHANNELS, buffer=512,
        )
        return True
    except Exception:
        return False


def _generate(notes: list[tuple[float, int]], volume: float = 0.4) -> pygame.mixer.Sound | None:
    """
    根据音符序列生成 pygame.mixer.Sound 对象。

    参数：
      notes  — [(频率Hz, 持续时间ms), ...] 列表，频率=0 表示静音
      volume — 峰值音量 (0.0 ~ 1.0)

    实现原理：
      逐帧生成正弦波采样值：y(t) = volume × env(t) × sin(2π × freq × t)
      env(t) 是包络函数：头 5% 淡入，尾 15% 淡出，避免爆音（audible click）
      以 struct.pack('<hh', L, R) 写入立体声 16-bit 缓冲区
    """
    if not _init_mixer():
        return None

    buf = bytearray()
    for freq, ms in notes:
        n_frames = int(_SAMPLE_RATE * ms / 1000)
        attack  = max(1, int(n_frames * 0.05))
        release = max(1, int(n_frames * 0.15))

        for i in range(n_frames):
            # 包络：淡入 / 保持 / 淡出
            if i < attack:
                env = i / attack
            elif i > n_frames - release:
                env = (n_frames - i) / release
            else:
                env = 1.0

            if freq == 0:
                val = 0
            else:
                t   = i / _SAMPLE_RATE
                val = int(volume * env * 32767 * math.sin(2 * math.pi * freq * t))
                val = max(-32767, min(32767, val))

            buf += struct.pack('<hh', val, val)  # 左右声道相同（单声道内容）

    try:
        return pygame.mixer.Sound(buffer=bytes(buf))
    except Exception:
        return None


def load_all() -> None:
    """
    预生成所有游戏音效。
    必须在 pygame.init() 之后调用；若音频初始化失败，将静默禁用音效。
    """
    _sounds['move']        = _generate([(880, 22)],                             volume=0.18)
    _sounds['wall']        = _generate([(140, 55), (110, 40)],                  volume=0.28)
    _sounds['win']         = _generate([(523, 110), (659, 110),
                                        (784, 110), (1047, 280)],               volume=0.50)
    _sounds['lose']        = _generate([(400, 170), (300, 170), (200, 340)],    volume=0.42)
    _sounds['achievement'] = _generate([(880, 75), (1108, 75), (1318, 160)],    volume=0.40)
    _sounds['start']       = _generate([(440, 70), (550, 70)],                  volume=0.32)
    # 道具收集：轻快的上行三连音
    _sounds['item']        = _generate([(660, 55), (880, 55), (1100, 90)],      volume=0.35)


def play(name: str) -> None:
    """播放指定音效。若音效不可用则静默忽略，不会抛出异常。"""
    s = _sounds.get(name)
    if s is not None:
        try:
            s.play()
        except Exception:
            pass
