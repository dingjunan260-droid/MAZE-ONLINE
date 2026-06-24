# lobby/database.py — SQLite 数据库操作
# 管理用户账号和全局战绩，数据库文件为 lobby/lobby.db
from __future__ import annotations

import os
import sys
import json
import sqlite3
import hashlib
import datetime

_DB_PATH = os.path.join(os.path.dirname(__file__), "lobby.db")
_SHARED_IDS_PATH = os.path.join(os.path.dirname(__file__), "shared_ids.json")

# ── 共享 ID 白名单缓存 ──
_shared_ids_cache: dict | None = None

def _load_shared_ids() -> dict:
    global _shared_ids_cache
    if _shared_ids_cache is not None:
        return _shared_ids_cache
    try:
        with open(_SHARED_IDS_PATH, "r", encoding="utf-8") as f:
            _shared_ids_cache = json.load(f)
    except Exception:
        _shared_ids_cache = {"skins": {}, "items": {}, "achievements": {}}
    return _shared_ids_cache

def _valid_skin(skin_id: str) -> bool:
    ids = _load_shared_ids()
    return skin_id in ids.get("skins", {})

def _valid_item(item_id: str) -> bool:
    ids = _load_shared_ids()
    return item_id in ids.get("items", {})

def _valid_achievement(ach_id: str) -> bool:
    ids = _load_shared_ids()
    return ach_id in ids.get("achievements", {})

# Coin limits
MAX_COINS = 999999
MIN_COINS = 0


class _ClosingConnection(sqlite3.Connection):
    """Commit or roll back a context-managed transaction, then close its file."""

    def __exit__(self, exc_type, exc_value, traceback):
        try:
            return super().__exit__(exc_type, exc_value, traceback)
        finally:
            self.close()


def _conn() -> sqlite3.Connection:
    """获取数据库连接（每次调用新建，适合短事务）"""
    con = sqlite3.connect(_DB_PATH, factory=_ClosingConnection)
    con.row_factory = sqlite3.Row   # 允许以列名访问字段
    return con


def init_db() -> None:
    """建表 + 迁移（首次运行时调用）"""
    with _conn() as con:
        con.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                username      TEXT    UNIQUE NOT NULL,
                password_hash TEXT    NOT NULL,
                created_at    TEXT    DEFAULT (datetime('now','localtime')),
                total_wins    INTEGER DEFAULT 0,
                best_time     REAL    DEFAULT NULL,
                coins         INTEGER DEFAULT 0,
                active_skin   TEXT    DEFAULT 'default',
                total_steps   INTEGER DEFAULT 0,
                games_played  INTEGER DEFAULT 0,
                migrated_from_localstorage INTEGER DEFAULT 0,
                revision      INTEGER DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS scores (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                username   TEXT NOT NULL,
                maze_size  TEXT NOT NULL,
                algorithm  TEXT NOT NULL,
                mode       TEXT NOT NULL,
                time_sec   REAL NOT NULL,
                steps      INTEGER NOT NULL,
                date       TEXT DEFAULT (datetime('now','localtime'))
            );

            CREATE TABLE IF NOT EXISTS user_inventory (
                username TEXT NOT NULL,
                item_id  TEXT NOT NULL,
                obtained_at TEXT DEFAULT (datetime('now','localtime')),
                PRIMARY KEY (username, item_id)
            );

            CREATE TABLE IF NOT EXISTS user_achievements (
                username      TEXT NOT NULL,
                achievement_id TEXT NOT NULL,
                unlocked_at   TEXT DEFAULT (datetime('now','localtime')),
                PRIMARY KEY (username, achievement_id)
            );
        """)

        # Migration: add columns if they don't exist (for existing DBs)
        migrations = [
            "ALTER TABLE users ADD COLUMN coins INTEGER DEFAULT 0",
            "ALTER TABLE users ADD COLUMN active_skin TEXT DEFAULT 'default'",
            "ALTER TABLE users ADD COLUMN total_steps INTEGER DEFAULT 0",
            "ALTER TABLE users ADD COLUMN games_played INTEGER DEFAULT 0",
            "ALTER TABLE users ADD COLUMN migrated_from_localstorage INTEGER DEFAULT 0",
            "ALTER TABLE users ADD COLUMN revision INTEGER DEFAULT 0",
        ]
        for sql in migrations:
            try:
                con.execute(sql)
            except sqlite3.OperationalError:
                pass  # Column already exists


# ════════════════════════════════════════════════════════════════════
# 安全的玩家进度保存（带版本号防并发覆盖 + 白名单验证）
# ════════════════════════════════════════════════════════════════════

def save_player_progress(username: str, coins: int, active_skin: str,
                         total_steps: int, games_played: int,
                         expected_revision: int | None = None) -> dict:
    """安全更新玩家进度。使用乐观锁：expected_revision 必须匹配当前 revision。
    
    返回 dict: {"ok": bool, "revision": int, "msg": str}
    """
    # 值合法性验证
    coins = max(MIN_COINS, min(MAX_COINS, int(coins or 0)))
    active_skin = str(active_skin or "default")
    if not _valid_skin(active_skin):
        active_skin = "default"  # 回退到默认皮肤
    total_steps = max(0, int(total_steps or 0))
    games_played = max(0, int(games_played or 0))

    with _conn() as con:
        if expected_revision is not None:
            # 乐观锁：只在 revision 匹配时更新
            cur = con.execute(
                "UPDATE users SET coins=?, active_skin=?, total_steps=?, games_played=?, revision=revision+1 "
                "WHERE username=? AND revision=?",
                (coins, active_skin, total_steps, games_played, username, expected_revision),
            )
            if cur.rowcount == 0:
                # 冲突：版本号不匹配，获取当前版本返回
                row = con.execute("SELECT revision, coins FROM users WHERE username=?", (username,)).fetchone()
                if row:
                    return {"ok": False, "revision": row["revision"],
                            "coins": row["coins"],
                            "msg": "concurrent modification detected, please reload"}
                return {"ok": False, "revision": 0, "coins": 0, "msg": "user not found"}
        else:
            # 无版本检查（仅用于服务器端直接调用如 add_player_win）
            con.execute(
                "UPDATE users SET coins=?, active_skin=?, total_steps=?, games_played=?, revision=revision+1 "
                "WHERE username=?",
                (coins, active_skin, total_steps, games_played, username),
            )

        row = con.execute("SELECT revision FROM users WHERE username=?", (username,)).fetchone()
        return {"ok": True, "revision": row["revision"] if row else 0, "msg": "saved"}


def add_player_win(username: str, time_sec: float):
    """记录一局胜利（服务器端调用，不受并发锁限制）。"""
    with _conn() as con:
        con.execute(
            "UPDATE users SET total_wins = total_wins + 1, games_played = games_played + 1, "
            "best_time = CASE WHEN best_time IS NULL OR ? < best_time THEN ? ELSE best_time END "
            "WHERE username=?",
            (time_sec, time_sec, username),
        )


def add_player_steps(username: str, steps: int):
    """累加玩家步数（服务器端调用）。"""
    with _conn() as con:
        con.execute("UPDATE users SET total_steps = total_steps + ? WHERE username=?", (steps, username))


def save_inventory_item(username: str, item_id: str) -> bool:
    """保存获得的道具。白名单验证，未知 ID 拒绝写入。返回是否成功。"""
    if not _valid_item(item_id):
        return False  # 拒绝非法 ID
    with _conn() as con:
        try:
            con.execute(
                "INSERT OR IGNORE INTO user_inventory (username, item_id) VALUES (?, ?)",
                (username, item_id),
            )
            return True
        except Exception:
            return False


def save_achievement(username: str, achievement_id: str) -> bool:
    """保存解锁的成就。白名单验证，未知 ID 拒绝写入。返回是否成功。"""
    if not _valid_achievement(achievement_id):
        return False  # 拒绝非法 ID
    with _conn() as con:
        try:
            con.execute(
                "INSERT OR IGNORE INTO user_achievements (username, achievement_id) VALUES (?, ?)",
                (username, achievement_id),
            )
            return True
        except Exception:
            return False


def get_player_data(username: str) -> dict | None:
    """获取玩家完整数据（包含 revision）。"""
    with _conn() as con:
        user = con.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
        if not user:
            return None
        user = dict(user)
        inv = con.execute("SELECT item_id FROM user_inventory WHERE username=?", (username,)).fetchall()
        ach = con.execute("SELECT achievement_id FROM user_achievements WHERE username=?", (username,)).fetchall()
        user["inventory"] = [row["item_id"] for row in inv]
        user["achievements"] = [row["achievement_id"] for row in ach]
        return user


def _hash(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()


# ── 用户管理 ──────────────────────────────────────────────────

def register(username: str, password: str) -> dict:
    """注册新用户。返回 {'ok': bool, 'msg': str}"""
    if not username or len(username) < 2:
        return {"ok": False, "msg": "用户名至少 2 个字符"}
    if not password or len(password) < 4:
        return {"ok": False, "msg": "密码至少 4 个字符"}
    try:
        with _conn() as con:
            con.execute(
                "INSERT INTO users (username, password_hash) VALUES (?, ?)",
                (username, _hash(password)),
            )
        return {"ok": True, "msg": "注册成功"}
    except sqlite3.IntegrityError:
        return {"ok": False, "msg": "用户名已存在"}


def login(username: str, password: str) -> dict:
    """验证登录。返回 {'ok': bool, 'msg': str, 'user': dict|None}"""
    with _conn() as con:
        row = con.execute(
            "SELECT * FROM users WHERE username=? AND password_hash=?",
            (username, _hash(password)),
        ).fetchone()
    if row:
        return {"ok": True, "msg": "登录成功", "user": dict(row)}
    return {"ok": False, "msg": "用户名或密码错误", "user": None}


def get_user(username: str) -> dict | None:
    with _conn() as con:
        row = con.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
    return dict(row) if row else None


# ── 战绩管理 ──────────────────────────────────────────────────

def add_score(
    username: str,
    maze_size: str,
    algorithm: str,
    mode: str,
    time_sec: float,
    steps: int,
) -> None:
    """插入一条战绩记录，并更新用户的 total_wins 和 best_time"""
    with _conn() as con:
        con.execute(
            "INSERT INTO scores (username,maze_size,algorithm,mode,time_sec,steps) "
            "VALUES (?,?,?,?,?,?)",
            (username, maze_size, algorithm, mode, round(time_sec, 3), steps),
        )
        # 更新用户统计
        con.execute("UPDATE users SET total_wins = total_wins + 1 WHERE username=?", (username,))
        con.execute(
            "UPDATE users SET best_time=? WHERE username=? AND (best_time IS NULL OR best_time>?)",
            (time_sec, username, time_sec),
        )


def get_leaderboard(limit: int = 20, mode: str | None = None) -> list[dict]:
    """全局排行榜：按最佳时间升序，可按模式过滤"""
    conditions, params = [], []
    if mode:
        conditions.append("mode = ?")
        params.append(mode)
    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
    params.append(limit)
    with _conn() as con:
        rows = con.execute(
            f"SELECT username, MIN(time_sec) AS best_time, COUNT(*) AS wins "
            f"FROM scores {where} GROUP BY username ORDER BY best_time ASC LIMIT ?",
            params,
        ).fetchall()
    return [dict(r) for r in rows]


def get_recent_scores(limit: int = 30) -> list[dict]:
    """最近战绩"""
    with _conn() as con:
        rows = con.execute(
            "SELECT username,maze_size,algorithm,mode,time_sec,steps,date "
            "FROM scores ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]
