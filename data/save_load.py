# data/save_load.py — 迷宫存档的保存与加载
from __future__ import annotations   # 兼容 Python 3.9 的联合类型注解
#
# 存档格式：JSON 文件，保存于项目根目录下的 saves/ 文件夹。
# 文件内容示例：
#   {
#     "rows": 10, "cols": 10,
#     "grid": [[1,1,...], ...],
#     "start": [0,0], "end": [9,9],
#     "algorithm": "DFS 深度优先搜索",
#     "created_at": "2026-05-02 12:34:56"
#   }

import os
import json
import datetime
from maze.maze import Maze

# 存档目录：位于项目根目录的 saves/ 文件夹
_SAVES_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "saves")
os.makedirs(_SAVES_DIR, exist_ok=True)  # 首次运行时自动创建


def save_maze(maze: Maze, name: str, algorithm: str = "未知") -> str:
    """
    将迷宫保存为 JSON 文件。

    参数：
      maze      — 要保存的 Maze 对象
      name      — 存档文件名（不含 .json 后缀）
      algorithm — 生成该迷宫所用的算法名称

    返回：保存路径字符串
    """
    data = maze.to_dict()
    data["algorithm"] = algorithm
    data["created_at"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # 文件名：去除特殊字符，避免路径问题
    safe_name = "".join(c for c in name if c.isalnum() or c in "-_ ")
    safe_name = safe_name.strip() or "maze"
    filepath = os.path.join(_SAVES_DIR, safe_name + ".json")

    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    return filepath


def load_maze(filename: str) -> dict | None:
    """
    从 saves/ 目录加载指定存档。

    参数：
      filename — 文件名（不含路径，含或不含 .json 后缀均可）

    返回：
      {'maze': Maze对象, 'algorithm': str, 'created_at': str}
      加载失败时返回 None
    """
    if not filename.endswith(".json"):
        filename += ".json"

    filepath = os.path.join(_SAVES_DIR, filename)
    if not os.path.exists(filepath):
        print(f"  [错误] 找不到存档文件: {filepath}")
        return None

    try:
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
        return {
            "maze":       Maze.from_dict(data),
            "algorithm":  data.get("algorithm", "未知"),
            "created_at": data.get("created_at", ""),
        }
    except (json.JSONDecodeError, KeyError) as e:
        print(f"  [错误] 存档文件损坏: {e}")
        return None


def list_saves() -> list[tuple[str, str]]:
    """
    列出 saves/ 目录下所有存档。

    返回：
      [(filename_without_ext, description_str), ...]
      按修改时间降序排列（最新的在前）
    """
    files = [
        f for f in os.listdir(_SAVES_DIR)
        if f.endswith(".json")
    ]
    # 按修改时间降序排列
    files.sort(
        key=lambda f: os.path.getmtime(os.path.join(_SAVES_DIR, f)),
        reverse=True,
    )

    result = []
    for fname in files:
        stem = fname[:-5]  # 去掉 .json
        filepath = os.path.join(_SAVES_DIR, fname)
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                d = json.load(f)
            desc = (
                f"{d.get('rows','?')}×{d.get('cols','?')}  "
                f"算法:{d.get('algorithm','?')}  "
                f"时间:{d.get('created_at','?')}"
            )
        except Exception:
            desc = "(文件损坏)"
        result.append((stem, desc))

    return result
