# lobby/server.py — 游戏大厅 Flask + Flask-SocketIO 服务器
#
# REST 接口：
#   POST /api/register   {username, password}
#   POST /api/login      {username, password}
#   POST /api/score      {token, maze_size, algorithm, mode, time_sec, steps}
#   GET /api/leaderboard
#   GET /api/recent
#
# SocketIO 事件（客户端 → 服务器）：
#   join_lobby       {token}           加入大厅
#   leave_lobby      {}                离开大厅
#   create_room      {name, config}    创建房间
#   join_room_req    {room_id}         加入房间
#   leave_room_req   {room_id}         离开房间
#   chat             {room_id, msg}    发送聊天
#   start_game       {}                房主开始游戏
#   player_move      {dr, dc}          玩家移动
#   submit_room_score {time_sec, steps} 提交房间成绩
#   maze_edit_lock   {}                请求编辑锁
#   maze_edit_unlock {}                释放编辑锁
#   maze_edit        {r1,c1,r2,c2}    打通墙壁
#   maze_sync        {}                同步完整迷宫
#
# SocketIO 事件（服务器 → 客户端）：
#   user_list        [{username,...}]  在线用户列表
#   room_list        [{...}]           房间列表
#   room_update      {room}            单个房间变更
#   chat_msg         {user, msg, time} 聊天消息
#   error            {msg}             错误提示
#   game_start       {maze, players}   游戏开始
#   game_update      {players, obstacles, timer_walls}  游戏状态更新
#   game_end         {scores}          游戏结束
#   game_state       {maze, players}   当前游戏状态（late-join）
#   maze_edit_locked  {username, locked, message}  编辑锁状态
#   maze_edit_applied  {maze, version, r1,c1,r2,c2, editor}  修改已应用
#   maze_edit_conflict {maze, version, message}  冲突拒绝
#   maze_sync_response {maze, version, edit_history, edit_lock, players}  同步响应
from __future__ import annotations

import uuid
import datetime
import sys
import random

# -- AI Bot module --
from lobby.ai.difficulty import DIFFICULTY_PRESETS, BotDifficulty
from lobby.ai.bot_controller import run_bot_loop
_BOT_THREADS = {}
_BOT_STOPS = {}
_BOT_ID_COUNTER = 0
import threading
import time
sys.path.append('..')

from flask import Flask, request, jsonify, render_template, session
from flask.json.provider import DefaultJSONProvider
from flask_socketio import SocketIO, emit, join_room, leave_room

try:
    from . import database as db
except ImportError:
    import database as db
from maze.generator import ALGORITHMS, _add_extra_passages as _maze_add_extra_passages
from lobby.config import DEFAULT_CHARACTER_ID, MAX_BOTS, MAX_ROOM_PLAYERS
from lobby.characters import resolve_character_id
from lobby.mechanisms import bump_mechanism_version, normalize_room_mechanisms
from lobby.wearables import equip as equip_wearable, load_manifest as load_wearable_manifest, unequip as unequip_wearable

class CustomJSONProvider(DefaultJSONProvider):
    def default(self, o):
        if isinstance(o, datetime.datetime):
            return o.isoformat()
        return super().default(o)

app = Flask(__name__, template_folder="templates", static_folder="static")
app.secret_key = "maze_lobby_secret_2026"
app.json = CustomJSONProvider(app)

socketio = SocketIO(
    app,
    cors_allowed_origins="*",
    allowEIO3=True,
    async_mode="threading",
    ping_interval=25,
    ping_timeout=60,
    logger=False,
    engineio_logger=False,
)


@app.after_request
def _add_cors(response):
    response.headers["Access-Control-Allow-Origin"]  = "*"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    if request.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    return response


def _authenticated_username(data: dict | None = None) -> tuple[str | None, tuple | None]:
    """Return the logged-in web user and reject attempts to name another account."""
    username = session.get("username")
    if not username or not db.get_user(username):
        return None, (jsonify({"ok": False, "msg": "not logged in"}), 401)

    claimed_username = (data or {}).get("token") or (data or {}).get("username")
    if claimed_username and str(claimed_username).strip() != username:
        return None, (jsonify({"ok": False, "msg": "account mismatch"}), 403)
    return username, None


# ── 内存状态（运行时，重启清零）────────────────────────────────
_online_users: dict[str, dict] = {}   # sid → {username, room_id}
# 花园星光收集防刷：内存金币追踪 + 冷却
_player_coins: dict[str, int] = {}       # username → coins
_last_garden_collect: dict[str, float] = {}  # username → last collect timestamp
GARDEN_COLLECT_COOLDOWN = 8.0   # 两次收集最短间隔（秒）
GARDEN_COLLECT_MAX_REWARD = 3

_rooms: dict[str, dict] = {}          # room_id → room dict
_dynamic_maze_threads: dict[str, threading.Thread] = {}  # room_id → thread
_thread_stop_events: dict[str, threading.Event] = {}     # room_id → stop event

MAZE_ALGOS  = ["DFS 深度优先搜索", "随机 Prim 算法", "递归分割算法"]
MAZE_MODES  = ["普通模式", "黑暗模式", "限时挑战", "黑暗+限时", "动态迷宫"]


def _make_room(name: str, host: str, config: dict) -> dict:
    return {
        "id":       str(uuid.uuid4())[:8],
        "name":     name[:30],
        "host":     host,
        "config":   config,
        "players":  [host],
        "scores":   [],
        "status":   "等待中",
        "created":  datetime.datetime.now().strftime("%H:%M:%S"),
        "game_state": "waiting",
        "maze":      None,
        "player_positions": {},
        "scene_positions": {},   # waiting-room free-roam positions
        "player_scores": {},
        "player_skins": {},    # username -> skin_id
        "player_characters": {host: DEFAULT_CHARACTER_ID},
        "player_wearables": {host: {}},
        "obstacles": [],
        "timer_walls": [],
        "obstacle_directions": {},
        "paused": False,
        "mechanism_version": 1,
        "ai_debug": {},
        "settled_players": [],
        "end_version": 0,
        # 迷宫修改功能相关字段
        "maze_edits": [],
        "edit_lock": None,
        "edit_lock_time": None,
        "edit_version": 0,
        "last_editor": None
    }


def _init_maze_edit_fields(room: dict):
    """初始化迷宫编辑相关字段"""
    room["maze_edits"] = []
    room["edit_lock"] = None
    room["edit_lock_time"] = None
    room["edit_version"] = 0
    room["last_editor"] = None


def _sanitize_data(data):
    """递归清理数据，移除不可序列化的对象"""
    if isinstance(data, dict):
        result = {}
        for k, v in data.items():
            result[k] = _sanitize_data(v)
        return result
    elif isinstance(data, list):
        return [_sanitize_data(item) for item in data]
    elif isinstance(data, datetime.datetime):
        return data.isoformat()
    else:
        return data


def _broadcast_users():
    emit("user_list", [v["username"] for v in _online_users.values()], broadcast=True)


def _broadcast_rooms():
    # 单人游戏房间不出现在公共列表
    public = [
        r for r in _rooms.values()
        if not r["config"].get("solo") and not r["config"].get("private")
    ]
    emit("room_list", _sanitize_data(public), broadcast=True)


def _room_payload(room: dict) -> dict:
    return _sanitize_data(room)


def _remove_player_from_room(room_id: str, username: str, sid: str | None = None, notify_self: bool = True) -> None:
    """统一处理离房/断线，避免房间残留和游戏中状态不同步。"""
    room = _rooms.get(room_id)
    if not room:
        return

    was_host = username == room.get("host")
    if username in room["players"]:
        room["players"].remove(username)
    room.get("player_positions", {}).pop(username, None)
    room.get("scene_positions", {}).pop(username, None)
    room.get("player_scores", {}).pop(username, None)
    room.get("player_shields", {}).pop(username, None)
    room.get("player_skins", {}).pop(username, None)  # 清理玩家皮肤
    room.get("player_characters", {}).pop(username, None)
    room.get("player_wearables", {}).pop(username, None)

    if sid:
        leave_room(room_id, sid=sid)
    else:
        leave_room(room_id)

    human_players = [
        player for player in room["players"]
        if not str(player).startswith("bot_")
    ]
    if not human_players:
        _cleanup_dynamic_maze(room_id)
        _stop_all_bots(room_id)
        _rooms.pop(room_id, None)
    else:
        if was_host:
            room["host"] = human_players[0]
        socketio.emit("room_update", _room_payload(room), room=room_id)
        if room.get("game_state") == "playing":
            socketio.emit("game_update", _sanitize_data({
                "player_positions": room.get("player_positions", {}),
                "player_scores": room.get("player_scores", {}),
                "obstacles": room.get("obstacles", []),
                "timer_walls": room.get("timer_walls", []),
                "timer_walls_visible": room.get("timer_walls_visible", True),
                "mechanisms": normalize_room_mechanisms(room),
                "mechanism_version": room.get("mechanism_version", 1),
                "ai_debug": room.get("ai_debug", {}),
            }), room=room_id)

    if notify_self:
        emit("left_room", {"room_id": room_id})
    _broadcast_rooms()


# ══════════════════════════════════════════════════
# REST API
# ══════════════════════════════════════════════════

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/dream-maze")
def dream_maze():
    """Standalone Phase 6 Three.js MVP; does not replace the 2D game route."""
    return app.send_static_file("dream_maze/index.html")


@app.route("/api/register", methods=["POST"])
def api_register():
    data = request.get_json() or {}
    res  = db.register(data.get("username", ""), data.get("password", ""))
    return jsonify(res)


@app.route("/api/login", methods=["POST"])
def api_login():
    data = request.get_json() or {}
    res  = db.login(data.get("username", ""), data.get("password", ""))
    if res["ok"]:
        username = res["user"]["username"]
        session["username"] = username
        res["token"] = username
        # Load full player data from DB
        player = db.get_player_data(username)
        if player:
            res["player_data"] = {
                "coins": player.get("coins", 0),
                "active_skin": player.get("active_skin", "default"),
                "inventory": player.get("inventory", []),
                "achievements": player.get("achievements", []),
                "total_wins": player.get("total_wins", 0),
                "total_steps": player.get("total_steps", 0),
                "games_played": player.get("games_played", 0),
                "best_time": player.get("best_time"),
                "migrated": bool(player.get("migrated_from_localstorage")),
                "revision": player.get("revision", 0),
            }
    return jsonify(res)


@app.route("/api/logout", methods=["POST"])
def api_logout():
    session.pop("username", None)
    return jsonify({"ok": True})


@app.route("/api/player/save", methods=["POST"])
def api_save_player():
    data = request.get_json() or {}
    username, error = _authenticated_username(data)
    if error:
        return error
    coins = int(data.get("coins", 0))
    skin = data.get("active_skin", "default")
    total_steps = int(data.get("total_steps", 0))
    games_played = int(data.get("games_played", 0))
    revision = data.get("revision")
    if revision is not None:
        revision = int(revision)
    result = db.save_player_progress(username, coins, skin, total_steps, games_played, expected_revision=revision)
    if not result["ok"]:
        return jsonify({"ok": False, "msg": result.get("msg","conflict"), "revision": result.get("revision", 0), "coins": result.get("coins", 0)})
    for item_id in (data.get("inventory") or []):
        db.save_inventory_item(username, str(item_id))
    for ach_id in (data.get("achievements") or []):
        db.save_achievement(username, str(ach_id))
    return jsonify({"ok": True, "revision": result.get("revision", 0)})

@app.route("/api/player/migrate", methods=["POST"])
def api_migrate_player():
    """Migrate localStorage data to DB (one-time)."""
    data = request.get_json() or {}
    username, error = _authenticated_username(data)
    if error:
        return error
    player = db.get_player_data(username)
    if player and player.get("migrated_from_localstorage"):
        return jsonify({"ok": False, "msg": "already migrated"})
    coins = int(data.get("coins", 0))
    skin = data.get("active_skin", "default")
    total_steps = int(data.get("total_steps", 0))
    games_played = int(data.get("games_played", 0))
    result = db.save_player_progress(username, coins, skin, total_steps, games_played, expected_revision=None)
    validated_items = 0
    for item_id in (data.get("inventory") or []):
        if db.save_inventory_item(username, str(item_id)):
            validated_items += 1
    validated_achs = 0
    for ach_id in (data.get("achievements") or []):
        if db.save_achievement(username, str(ach_id)):
            validated_achs += 1
    import sqlite3
    from lobby.database import _conn
    with _conn() as con:
        con.execute("UPDATE users SET migrated_from_localstorage=1 WHERE username=?", (username,))
    return jsonify({"ok": True, "msg": "migration complete",
                    "validated_items": validated_items, "validated_achievements": validated_achs})

@app.route("/api/score", methods=["POST"])
def api_score():
    data = request.get_json() or {}
    username, error = _authenticated_username(data)
    if error:
        return error
    db.add_score(
        username,
        data.get("maze_size", "?"),
        data.get("algorithm", "?"),
        data.get("mode", "?"),
        float(data.get("time_sec", 0)),
        int(data.get("steps", 0)),
    )
    socketio.emit("leaderboard_update", _sanitize_data(db.get_leaderboard()))
    return jsonify({"ok": True, "msg": "成绩已记录"})


@app.route("/api/leaderboard")
def api_leaderboard():
    mode = request.args.get("mode", "").strip() or None
    return jsonify(db.get_leaderboard(mode=mode))


@app.route("/api/recent")
def api_recent():
    return jsonify(db.get_recent_scores())


@app.route("/api/launch-script")
def api_launch_script():
    username = request.args.get("username", "").strip()
    room_id  = request.args.get("room_id", "").strip()
    server   = request.args.get("server", "http://127.0.0.1:5000")
    
    if not username or not room_id:
        return jsonify({"ok": False, "msg": "参数缺失"}), 400
    
    room = _rooms.get(room_id)
    if not room:
        return jsonify({"ok": False, "msg": "房间不存在"}), 404
    
    config = room.get("config", {})
    time_limit_str = f' --time-limit {config["time_limit"]}' if config.get("time_limit") else ''
    
    script_content = (
        f'@echo off\n'
        f'cd /d "d:\\数据结构综合实训报告\\代码"\n'
        f'python "lobby/multiplayer_client.py" --server "{server}" --username "{username}" --room "{room_id}" --rows {config.get("rows", 15)} --cols {config.get("cols", 15)} --algorithm "{config.get("algorithm", "DFS 深度优先搜索")}" --mode "{config.get("mode", "普通模式")}"{time_limit_str}\n'
        f'pause\n'
    )
    
    response = app.response_class(
        response=script_content.encode('utf-8'),
        status=200,
        mimetype='application/octet-stream'
    )
    response.headers["Content-Disposition"] = f"attachment; filename=\"maze_{room_id}.bat\""
    response.headers["Content-Length"] = len(script_content.encode('utf-8'))
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response


# ══════════════════════════════════════════════════
# SocketIO 事件
# ══════════════════════════════════════════════════

@socketio.on("connect")
def on_connect():
    sid = request.sid
    print(f"[DEBUG] 客户端连接: {sid}")


@socketio.on("disconnect")
def on_disconnect():
    sid = request.sid
    info = _online_users.pop(sid, None)
    if info:
        username = info["username"]
        client_type = info.get("client_type", "web")
        
        if client_type != "pygame":
            for rid, room in list(_rooms.items()):
                if username in room["players"]:
                    _remove_player_from_room(rid, username, sid=sid, notify_self=False)
        
        _broadcast_users()


@socketio.on("login")
def handle_pygame_login(data: dict):
    """Pygame 多人客户端登录。

    用 emit("login_response") 回传结果而非 return ack，
    避免 python-socketio + flask-socketio threading 模式下 ack 不稳定的问题。
    同时将 sid 注册进 _online_users，确保后续 player_move 能识别玩家。
    """
    print("[DEBUG] ========== login 事件开始 ==========")
    print("[DEBUG] 收到数据:", data)
    print("[DEBUG] 服务器当前所有房间ID：", list(_rooms.keys()))
    print("[DEBUG] 在线用户数：", len(_online_users))
    username = data.get("username", "").strip()
    room_id  = data.get("room_id",  "").strip()
    print(f"[DEBUG] 解析用户名: '{username}', 房间ID: '{room_id}'")

    # 检查用户名
    if not username:
        emit("login_response", {"success": False, "error": "用户名不能为空"})
        return

    # 检查房间是否存在
    room = _rooms.get(room_id)
    if not room:
        emit("login_response", {
            "success": False,
            "error": f"房间 {room_id!r} 不存在，请确认房间 ID 正确"
        })
        return


    if room.get("game_state") != "waiting" and username not in room.get("players", []):
        emit("login_response", {"success": False, "error": "game already started"})
        return

    # 注册用户信息
    sid = request.sid
    _online_users[sid] = {"username": username, "room_id": room_id}
    join_room(room_id)

    # 更新房间玩家列表
    if username not in room["players"]:
        room["players"].append(username)
    room.setdefault("player_skins", {})[username] = data.get(
        "skin",
        room.get("player_skins", {}).get(username, "default")
    )
    if username not in room["player_scores"]:
        room["player_scores"][username] = {"time_sec": 0, "steps": 0, "finished": False}

    # 广播更新
    _broadcast_users()
    _broadcast_rooms()

    # 发送登录成功响应
    emit("login_response", {
        "success": True,
        "message": f"欢迎，{username}！已加入房间「{room['name']}」",
        "room_id": room_id,
    })

    # Late-join：若游戏已在进行中，立刻推送当前迷宫状态
    if room["game_state"] == "playing" and room["maze"]:
        emit("game_state", {
            "maze":             room["maze"],
            "players":          room["players"],
            "player_positions": room["player_positions"],
            "player_scores":    room["player_scores"],
            "config":           room["config"],
            "obstacles":        room.get("obstacles", []),
            "timer_walls":      room.get("timer_walls", []),
            "timer_walls_visible": room.get("timer_walls_visible", True),
            "items":            room.get("items", []),
            "player_characters": room.get("player_characters", {}),
            "player_wearables": room.get("player_wearables", {}),
            "mechanisms": normalize_room_mechanisms(room),
            "mechanism_version": room.get("mechanism_version", 1),
            "ai_debug": room.get("ai_debug", {}),
        })


@socketio.on("join_lobby")
def on_join_lobby(data: dict):
    client_type = data.get("client_type", "web")
    room_id = data.get("room_id", "")

    if client_type == "web":
        username = (session.get("username") or "").strip()
        claimed_username = str(data.get("token") or "").strip()
        if not username or (claimed_username and claimed_username != username):
            emit("error", {"msg": "登录会话无效或账号不匹配"})
            return
    else:
        authenticated_client = _online_users.get(request.sid)
        if not authenticated_client or authenticated_client.get("client_type") != "pygame":
            emit("error", {"msg": "Pygame 客户端尚未完成登录"})
            return
        username = authenticated_client["username"]

    if not username:
        emit("error", {"msg": "请提供用户名"})
        return
    
    user_exists = db.get_user(username)
    
    if not user_exists and client_type == "pygame":
        for room in _rooms.values():
            if username in room["players"]:
                user_exists = True
                break
    
    if not user_exists:
        emit("error", {"msg": "用户不存在，请先在网页注册或加入房间"})
        return
    
    _online_users[request.sid] = {"username": username, "room_id": None, "client_type": client_type}
    emit("lobby_ready", {"username": username})
    emit("user_list",  [v["username"] for v in _online_users.values()], broadcast=True)
    emit("room_list",  _sanitize_data(list(_rooms.values())))
    emit("leaderboard_update", _sanitize_data(db.get_leaderboard()))
    
    if client_type == "pygame" and room_id:
        room = _rooms.get(room_id)
        if room:
            if username not in room["players"]:
                room["players"].append(username)
            _online_users[request.sid]["room_id"] = room_id
            join_room(room_id)
            _broadcast_rooms()
            # 发送房间数据时带上玩家皮肤信息
            room_data = _sanitize_data(room)
            room_data["player_skins"] = room.get("player_skins", {})
            emit("joined_room", room_data)
            if room["game_state"] == "playing" and room["maze"]:
                emit("game_state", _sanitize_data({
                    "maze":             room["maze"],
                    "players":          room["players"],
                    "player_positions": room["player_positions"],
                    "player_scores":    room["player_scores"],
                    "player_skins":    room.get("player_skins", {}),
                    "config":           room["config"],
                    "obstacles":        room.get("obstacles", []),
                    "timer_walls":      room.get("timer_walls", []),
                    "timer_walls_visible": room.get("timer_walls_visible", True),
                    "items":            room.get("items", []),
                    "player_characters": room.get("player_characters", {}),
                    "player_wearables": room.get("player_wearables", {}),
                    "mechanisms": normalize_room_mechanisms(room),
                    "mechanism_version": room.get("mechanism_version", 1),
                    "ai_debug": room.get("ai_debug", {}),
                }))


@socketio.on("create_room")
def on_create_room(data: dict):
    sid  = request.sid
    info = _online_users.get(sid)
    if not info:
        emit("error", {"msg": "请先登录"}); return
    username = info["username"]
    try:
        character_id = resolve_character_id(data.get("character_id", DEFAULT_CHARACTER_ID))
    except ValueError as exc:
        emit("error", {"msg": str(exc)}); return
    
    # 检查用户是否已经在房间中，先离开
    if info.get("room_id"):
        old_room_id = info["room_id"]
        _remove_player_from_room(old_room_id, username)

    # 检查是否传入了已保存的迷宫
    saved_maze = data.get("maze") if isinstance(data.get("maze"), dict) else None
    base_rows = saved_maze.get("rows") if saved_maze else data.get("rows", 15)
    base_cols = saved_maze.get("cols") if saved_maze else data.get("cols", 15)

    config = {
        "rows":           max(1, min(60, int(base_rows))),
        "cols":           max(1, min(60, int(base_cols))),
        "algorithm":      data.get("algorithm", MAZE_ALGOS[0]),
        "mode":           data.get("mode", MAZE_MODES[0]),
        "time_limit":     data.get("time_limit"),
        "dynamic":        data.get("dynamic", "none"),
        "extra_passages": max(0, min(50, int(data.get("extra_passages", 0)))),
        "max_players":    max(1, min(MAX_ROOM_PLAYERS, int(data.get("max_players", 4)))),
        "bot_count":     max(0, min(MAX_BOTS, int(data.get("bot_count", 0)))),
        "bot_difficulty": data.get("bot_difficulty", "normal"),
    }
    room = _make_room(data.get("name", f"{username} 的房间"), username, config)
    _rooms[room["id"]] = room
    info["room_id"] = room["id"]
    join_room(room["id"])
    # 初始化房主皮肤
    room["player_skins"] = {username: data.get("skin", "default")}
    room["player_characters"] = {username: character_id}
    room["player_wearables"] = {username: {}}
    
    # 如果传入了已保存的迷宫，直接使用
    if saved_maze:
        room["maze"] = saved_maze
        room["items"] = data.get("items", [])
        room["obstacles"] = data.get("obstacles", [])
        room["timer_walls"] = data.get("timer_walls", [])
        room["timer_walls_visible"] = data.get("timer_walls_visible", True)
        room["loaded_from_save"] = True
    
    # 发送房间数据时带上玩家皮肤信息
    room_data = _sanitize_data(room)
    room_data["player_skins"] = room.get("player_skins", {})
    room_data["player_characters"] = room.get("player_characters", {})
    emit("joined_room", room_data)
    _broadcast_rooms()


@socketio.on("join_room_req")
def on_join_room(data: dict):
    sid  = request.sid
    info = _online_users.get(sid)
    if not info:
        emit("error", {"msg": "请先登录"}); return
    try:
        character_id = resolve_character_id(data.get("character_id", DEFAULT_CHARACTER_ID))
    except ValueError as exc:
        emit("error", {"msg": str(exc)}); return

    room_id  = data.get("room_id")
    room     = _rooms.get(room_id)
    if not room:
        emit("error", {"msg": "房间不存在"}); return

    game_state = room.get("game_state", "waiting")
    if game_state != "waiting":
        emit("error", {"msg": "房间已开始或已结束，无法加入"}); return

    max_players = room.get("config", {}).get("max_players", 4)
    if len(room.get("players", [])) >= max_players:
        emit("error", {"msg": "房间已满"}); return

    username = info["username"]

    if info.get("room_id") and info["room_id"] != room_id:
        old_room_id = info["room_id"]
        _remove_player_from_room(old_room_id, username)

    if username not in room["players"]:
        room["players"].append(username)
    room.setdefault("player_skins", {})[username] = data.get(
        "skin",
        room.get("player_skins", {}).get(username, "default")
    )
    room.setdefault("player_characters", {})[username] = character_id
    room.setdefault("player_wearables", {})[username] = {}

    info["room_id"] = room_id
    join_room(room_id)
    # 发送房间数据时带上玩家皮肤信息
    room_data = _sanitize_data(room)
    room_data["player_skins"] = room.get("player_skins", {})
    room_data["player_characters"] = room.get("player_characters", {})
    emit("joined_room", room_data)
    _broadcast_rooms()
    emit("room_update", _sanitize_data(room), room=room_id)


@socketio.on("leave_room_req")
def on_leave_room(data: dict = None):
    data = data or {}
    sid  = request.sid
    info = _online_users.get(sid)
    if not info: return

    room_id  = info.get("room_id")
    room     = _rooms.get(room_id)
    if room:
        username = info["username"]
        _remove_player_from_room(room_id, username)
        info["room_id"] = None
    else:
        info["room_id"] = None
        emit("left_room", {"room_id": room_id})


@socketio.on("update_skin")
def on_update_skin(data: dict):
    """更新玩家皮肤并广播给房间内其他玩家"""
    sid  = request.sid
    info = _online_users.get(sid)
    if not info: return

    username = info["username"]
    room_id  = info.get("room_id")
    skin_id  = str(data.get("skin", "default"))[:50]

    if room_id:
        room = _rooms.get(room_id)
        if room:
            room.setdefault("player_skins", {})[username] = skin_id
            # 广播给房间内其他玩家
            socketio.emit("player_skin_update", {
                "username": username,
                "skin": skin_id
            }, room=room_id, include_self=False)

    # 如果在 solo 模式，也通知自己
    if not room_id:
        emit("player_skin_update", {
            "username": username,
            "skin": skin_id
        })


@socketio.on("select_character")
def on_select_character(data: dict = None):
    info = _online_users.get(request.sid)
    room = _rooms.get(info.get("room_id")) if info else None
    if not info or not room or room.get("game_state") != "waiting":
        emit("character_rejected", {"reason": "character can only change in a waiting room"})
        return
    try:
        character_id = resolve_character_id((data or {}).get("character_id"))
    except ValueError as exc:
        emit("character_rejected", {"reason": str(exc)})
        return
    username = info["username"]
    room.setdefault("player_characters", {})[username] = character_id
    socketio.emit("character_updated", {
        "username": username, "character_id": character_id,
    }, room=room["id"])


@socketio.on("equip_wearable")
def on_equip_wearable(data: dict = None):
    info = _online_users.get(request.sid)
    room = _rooms.get(info.get("room_id")) if info else None
    if not info or not room:
        emit("wearable_rejected", {"reason": "not in room"})
        return
    username = info["username"]
    player = db.get_player_data(username) or {}
    owned = player.get("inventory", [])
    character_id = room.get("player_characters", {}).get(username, DEFAULT_CHARACTER_ID)
    current = room.setdefault("player_wearables", {}).setdefault(username, {})
    try:
        updated = equip_wearable(
            owned, current, str((data or {}).get("item_id", "")),
            character_id, load_wearable_manifest(),
        )
    except (ValueError, PermissionError) as exc:
        emit("wearable_rejected", {"reason": str(exc)})
        return
    room["player_wearables"][username] = updated
    socketio.emit("wearable_updated", {
        "username": username, "equipped": updated,
    }, room=room["id"])


@socketio.on("unequip_wearable")
def on_unequip_wearable(data: dict = None):
    info = _online_users.get(request.sid)
    room = _rooms.get(info.get("room_id")) if info else None
    if not info or not room:
        emit("wearable_rejected", {"reason": "not in room"})
        return
    username = info["username"]
    current = room.setdefault("player_wearables", {}).setdefault(username, {})
    try:
        updated = unequip_wearable(current, str((data or {}).get("slot", "")))
    except ValueError as exc:
        emit("wearable_rejected", {"reason": str(exc)})
        return
    room["player_wearables"][username] = updated
    socketio.emit("wearable_updated", {
        "username": username, "equipped": updated,
    }, room=room["id"])


@socketio.on("chat")
def on_chat(data: dict):
    sid  = request.sid
    info = _online_users.get(sid)
    if not info: return

    room_id  = info.get("room_id")
    username = info["username"]
    msg      = str(data.get("msg", "")).strip()[:200]
    if not msg: return

    payload = {
        "user": username,
        "msg":  msg,
        "time": datetime.datetime.now().strftime("%H:%M:%S"),
    }
    if room_id:
        socketio.emit("chat_msg", payload, room=room_id)
    else:
        socketio.emit("chat_msg", payload, broadcast=True)


@socketio.on("room_scene_move")
def on_room_scene_move(data: dict):
    """同步等待房间里的自由移动，服务端只接受有限范围内的坐标。"""
    info = _online_users.get(request.sid)
    if not info or not info.get("room_id"):
        return
    room_id = info["room_id"]
    room = _rooms.get(room_id)
    username = info["username"]
    if not room or username not in room.get("players", []) or room.get("game_state") == "playing":
        return
    data = data or {}
    try:
        x = max(5.0, min(95.0, float(data.get("x", 50))))
        y = max(48.0, min(90.0, float(data.get("y", 70))))
    except (TypeError, ValueError):
        return
    direction = str(data.get("direction", "S")).upper()
    direction = {"NORTH": "N", "SOUTH": "S", "EAST": "E", "WEST": "W"}.get(direction, direction)
    if direction not in {"N", "NE", "E", "SE", "S", "SW", "W", "NW"}:
        direction = "S"
    position = {"x": round(x, 2), "y": round(y, 2), "direction": direction}
    room.setdefault("scene_positions", {})[username] = position
    socketio.emit(
        "room_scene_position",
        {"username": username, "position": position},
        room=room_id,
    )


@socketio.on("room_scene_action")
def on_room_scene_action(data: dict):
    """广播等待房间动作；动作只影响表现，不修改游戏结算状态。"""
    info = _online_users.get(request.sid)
    if not info or not info.get("room_id"):
        return
    room_id = info["room_id"]
    room = _rooms.get(room_id)
    if not room or room.get("game_state") == "playing":
        return
    action = str((data or {}).get("action", "")).lower()
    if action not in {"wave", "sit", "cheer", "gather", "ready"}:
        return
    socketio.emit(
        "room_scene_action",
        {"username": info["username"], "action": action, "active": bool((data or {}).get("active", True))},
        room=room_id,
    )


# ══════════════════════════════════════════════════
# 多人游戏事件
# ══════════════════════════════════════════════════

def _apply_extra_passages(room: dict) -> None:
    """对已序列化的迷宫字典打通额外通道（降低死胡同比例）"""
    count = room["config"].get("extra_passages", 0)
    if not count or count <= 0:
        return
    maze_d = room["maze"]
    grid   = maze_d["grid"]
    rows   = maze_d["rows"]
    cols   = maze_d["cols"]
    candidates = []
    for r in range(rows):
        for c in range(cols):
            for dr, dc in ((0, 1), (1, 0)):
                nr, nc = r + dr, c + dc
                if 0 <= nr < rows and 0 <= nc < cols:
                    wr, wc = 2 * r + 1 + dr, 2 * c + 1 + dc
                    if wr < len(grid) and wc < len(grid[0]) and grid[wr][wc] == 1:
                        candidates.append((wr, wc))
    random.shuffle(candidates)
    for wr, wc in candidates[:min(count, len(candidates))]:
        grid[wr][wc] = 0


ITEM_TYPES = [
    {"type": "compass",      "icon": "🧭", "effect": "reveal",  "desc": "指南针：短暂显示全图"},
    {"type": "shield",       "icon": "🛡️", "effect": "protect", "desc": "护盾：抵挡一次障碍物碰撞"},
    {"type": "time_capsule", "icon": "⏳", "effect": "time+30", "desc": "时间胶囊：限时模式+30秒"},
    {"type": "star",         "icon": "⭐", "effect": "score",   "desc": "星星：成就加成"},
]


def _init_items(room: dict, rows: int, cols: int) -> None:
    """在迷宫中随机放置 4 种道具，与起点 / 终点保持距离"""
    start = room["maze"]["start"]
    end   = room["maze"]["end"]
    grid  = room["maze"]["grid"]
    items = []
    for info in ITEM_TYPES:
        for _ in range(100):
            r = random.randint(0, rows - 1)
            c = random.randint(0, cols - 1)
            if [r, c] == start or [r, c] == end:
                continue
            if grid[2 * r + 1][2 * c + 1] != 0:
                continue
            dist = abs(r - start[0]) + abs(c - start[1])
            if dist < 3:
                continue
            if any(it["pos"] == [r, c] for it in items):
                continue
            items.append({**info, "pos": [r, c], "collected": False})
            break
    room["items"] = items
    room["player_shields"] = {p: False for p in room["players"]}


def _init_obstacles(room: dict, rows: int, cols: int):
    """初始化移动障碍物"""
    obstacle_count = min(5, (rows * cols) // 50)
    obstacles = []
    directions = {}
    maze_grid = room["maze"]["grid"]
    
    for i in range(obstacle_count):
        attempts = 0
        while attempts < 100:
            r = random.randint(0, rows - 1)
            c = random.randint(0, cols - 1)
            # 确保不在起点和终点
            if (r == 0 and c == 0) or (r == rows-1 and c == cols-1):
                attempts += 1
                continue
            # 确保在通道上
            gr = 2 * r + 1
            gc = 2 * c + 1
            if gr < len(maze_grid) and gc < len(maze_grid[0]) and maze_grid[gr][gc] == 0:
                obstacles.append([r, c])
                # 随机初始方向
                directions[i] = random.choice([(-1,0), (1,0), (0,-1), (0,1)])
                break
            attempts += 1
    
    room["obstacles"] = obstacles
    room["obstacle_directions"] = directions

def _init_timer_walls(room: dict, rows: int, cols: int):
    """初始化计时墙（动态变化的墙壁）"""
    timer_walls = []
    # 添加一些可以动态切换的墙壁
    wall_count = min(3, rows)
    for i in range(wall_count):
        r = random.randint(1, rows-2)
        c = random.randint(1, cols-2)
        # 选择垂直或水平方向的墙
        if random.choice([True, False]):
            # 垂直墙
            if r+1 < rows:
                timer_walls.append([[r, c], [r+1, c]])
        else:
            # 水平墙
            if c+1 < cols:
                timer_walls.append([[r, c], [r, c+1]])
    room["timer_walls"] = timer_walls
    room["timer_walls_visible"] = True


def _timer_wall_cells(room: dict) -> set[tuple[int, int]]:
    if not room.get("timer_walls_visible", True):
        return set()
    return {
        (r, c)
        for wall in room.get("timer_walls", [])
        for r, c in wall
    }


def _is_dynamic_blocked(room: dict, r: int, c: int, ignore_player: str | None = None) -> bool:
    if any(obs[0] == r and obs[1] == c for obs in room.get("obstacles", [])):
        return True
    if (r, c) in _timer_wall_cells(room):
        return True
    for name, pos in room.get("player_positions", {}).items():
        if name != ignore_player and pos == [r, c]:
            return True
    return False



# ════════════════════════════════════════════════════════════════════
# 统一 Actor 移动规则（真人/Bot 共用）
# ════════════════════════════════════════════════════════════════════

def attempt_actor_move(
    room: dict,
    actor_id: str,
    dr: int,
    dc: int,
    *,
    is_blink: bool = False,
    blink_r: int | None = None,
    blink_c: int | None = None,
) -> dict:
    """统一移动判定：边界、墙壁、计时墙、动态障碍、护盾、道具、终点。

    返回 dict:
        success:      bool
        reason:       str | None      失败原因
        new_pos:      list[int, int]  新位置（成功时）
        reached_end:  bool            是否到达终点
        hit_obstacle: bool            是否碰撞障碍物
        used_shield:  bool            是否消耗了护盾
        items_collected: list[dict]   拾取的道具列表
    """
    maze_data = room["maze"]
    grid = maze_data["grid"]
    rows = maze_data["rows"]
    cols = maze_data["cols"]

    pos = room["player_positions"].get(actor_id)
    if not pos:
        return {"success": False, "reason": "玩家位置未登记"}

    r, c = pos[0], pos[1]

    if is_blink and blink_r is not None and blink_c is not None:
        nr, nc = blink_r, blink_c
    elif not is_blink and abs(dr) + abs(dc) == 1:
        nr, nc = r + dr, c + dc
    else:
        return {"success": False, "reason": "移动方向无效"}

    # 边界检查
    if nr < 0 or nr >= rows or nc < 0 or nc >= cols:
        return {"success": False, "reason": "已到迷宫边界"}

    # 闪烁距离检查
    if is_blink:
        row_dist = abs(nr - r)
        col_dist = abs(nc - c)
        same_line = (nr == r and col_dist <= 3) or (nc == c and row_dist <= 3)
        if not same_line:
            return {"success": False, "reason": "闪烁距离无效"}

    # 墙壁检查
    wall_r = r + nr + 1
    wall_c = c + nc + 1
    if not is_blink and grid[wall_r][wall_c] == 1:
        return {"success": False, "reason": "前方是墙"}

    # 玩家/计时墙占用检查
    if _is_player_blocked(room, nr, nc, ignore_player=actor_id):
        return {"success": False, "reason": "前方被玩家或计时墙占用"}

    # 障碍物检查
    obstacles = room.get("obstacles", [])
    hit_obstacle = any(obs[0] == nr and obs[1] == nc for obs in obstacles)

    if hit_obstacle and not is_blink:
        shields = room.get("player_shields", {})
        if shields.get(actor_id, False):
            shields[actor_id] = False
            return {"success": True, "new_pos": [nr, nc],
                    "hit_obstacle": True, "used_shield": True,
                    "reached_end": False, "items_collected": []}
        else:
            # 返回起点
            start = maze_data["start"]
            room["player_positions"][actor_id] = list(start)
            return {"success": True, "new_pos": list(start),
                    "hit_obstacle": True, "used_shield": False,
                    "reached_end": False, "items_collected": []}

    # 应用移动
    room["player_positions"][actor_id] = [nr, nc]
    room["player_scores"][actor_id]["steps"] += 1

    # 道具拾取
    items_collected = []
    for item in room.get("items", []):
        if not item.get("collected") and item["pos"] == [nr, nc]:
            item["collected"] = True
            items_collected.append(item)
            if item.get("effect") == "protect":
                room.setdefault("player_shields", {})[actor_id] = True
            break

    # 更新时间
    elapsed = datetime.datetime.now() - room["game_start_time"]
    for player in room["player_scores"]:
        if not room["player_scores"][player]["finished"]:
            room["player_scores"][player]["time_sec"] = round(elapsed.total_seconds(), 2)

    # 终点检查
    end = maze_data["end"]
    reached_end = (nr == end[0] and nc == end[1])
    if reached_end and not room["player_scores"][actor_id]["finished"]:
        room["player_scores"][actor_id]["finished"] = True

    return {
        "success": True,
        "new_pos": [nr, nc],
        "reached_end": reached_end,
        "hit_obstacle": False,
        "used_shield": False,
        "items_collected": items_collected,
    }


def _broadcast_game_update(room: dict, room_id: str):
    """发送游戏状态更新广播"""
    socketio.emit("game_update", _sanitize_data({
        "player_positions": room["player_positions"],
        "player_scores":    room["player_scores"],
        "obstacles":        room.get("obstacles", []),
        "timer_walls":      room.get("timer_walls", []),
        "timer_walls_visible": room.get("timer_walls_visible", True),
        "items":            room.get("items", []),
    }), room=room_id)


def _room_elapsed_seconds(room: dict, now: datetime.datetime | None = None) -> float:
    """Return active play time, excluding an in-progress pause."""
    now = now or datetime.datetime.now()
    start = room.get("game_start_time")
    if not isinstance(start, datetime.datetime):
        return 0.0
    effective_now = room.get("pause_started_at") if room.get("paused") else now
    if not isinstance(effective_now, datetime.datetime):
        effective_now = now
    return max(0.0, (effective_now - start).total_seconds())


def _set_room_paused(
    room: dict,
    paused: bool,
    now: datetime.datetime | None = None,
) -> None:
    """Change pause state without charging paused time to the game clock."""
    now = now or datetime.datetime.now()
    paused = bool(paused)
    if paused == bool(room.get("paused")):
        return
    if paused:
        room["paused"] = True
        room["pause_started_at"] = now
        return

    pause_started = room.pop("pause_started_at", None)
    if isinstance(pause_started, datetime.datetime) and isinstance(
        room.get("game_start_time"), datetime.datetime
    ):
        paused_for = max(datetime.timedelta(0), now - pause_started)
        room["game_start_time"] += paused_for
    room["paused"] = False


# ============================================================
# Unified Actor Movement Rules (shared by humans & bots)
# ============================================================

def attempt_actor_move(room, actor_id, dr, dc, *, is_blink=False, blink_r=None, blink_c=None):
    maze_data = room["maze"]
    grid = maze_data["grid"]
    rows = maze_data["rows"]
    cols = maze_data["cols"]
    pos = room["player_positions"].get(actor_id)
    if not pos:
        return {"success": False, "reason": "player position not registered"}
    r, c = pos[0], pos[1]
    if is_blink and blink_r is not None and blink_c is not None:
        nr, nc = blink_r, blink_c
    elif not is_blink and abs(dr) + abs(dc) == 1:
        nr, nc = r + dr, c + dc
    else:
        return {"success": False, "reason": "invalid direction"}
    if nr < 0 or nr >= rows or nc < 0 or nc >= cols:
        return {"success": False, "reason": "out of bounds"}
    if is_blink:
        row_dist = min(abs(nr - r), rows - abs(nr - r))
        col_dist = min(abs(nc - c), cols - abs(nc - c))
        same_line = (nr == r and col_dist <= 3) or (nc == c and row_dist <= 3)
        if not same_line:
            return {"success": False, "reason": "blink range invalid"}
    wall_r = r + nr + 1
    wall_c = c + nc + 1
    if not is_blink and grid[wall_r][wall_c] == 1:
        return {"success": False, "reason": "wall ahead"}
    if _is_player_blocked(room, nr, nc, ignore_player=actor_id):
        return {"success": False, "reason": "blocked by player or timer wall"}
    obstacles = room.get("obstacles", [])
    hit_obstacle = any(obs[0] == nr and obs[1] == nc for obs in obstacles)
    if hit_obstacle and not is_blink:
        shields = room.get("player_shields", {})
        if shields.get(actor_id, False):
            shields[actor_id] = False
            room["player_positions"][actor_id] = [nr, nc]
            room["player_scores"][actor_id]["steps"] += 1
            return {"success": True, "new_pos": [nr, nc], "hit_obstacle": True, "used_shield": True, "reached_end": False, "items_collected": []}
        else:
            start = maze_data["start"]
            room["player_positions"][actor_id] = list(start)
            return {"success": True, "new_pos": list(start), "hit_obstacle": True, "used_shield": False, "reached_end": False, "items_collected": []}
    room["player_positions"][actor_id] = [nr, nc]
    room["player_scores"][actor_id]["steps"] += 1
    items_collected = []
    for item in room.get("items", []):
        if not item.get("collected") and item["pos"] == [nr, nc]:
            item["collected"] = True
            items_collected.append(item)
            if item.get("effect") == "protect":
                room.setdefault("player_shields", {})[actor_id] = True
            break
    elapsed = datetime.datetime.now() - room["game_start_time"]
    for player in room["player_scores"]:
        if not room["player_scores"][player]["finished"]:
            room["player_scores"][player]["time_sec"] = round(elapsed.total_seconds(), 2)
    end = maze_data["end"]
    reached_end = (nr == end[0] and nc == end[1])
    if reached_end and not room["player_scores"][actor_id]["finished"]:
        room["player_scores"][actor_id]["finished"] = True
    return {"success": True, "new_pos": [nr, nc], "reached_end": reached_end, "hit_obstacle": False, "used_shield": False, "items_collected": items_collected}


def _broadcast_game_update(room, room_id):
    socketio.emit("game_update", _sanitize_data({
        "player_positions": room["player_positions"],
        "player_scores": room["player_scores"],
        "obstacles": room.get("obstacles", []),
        "timer_walls": room.get("timer_walls", []),
        "timer_walls_visible": room.get("timer_walls_visible", True),
        "items": room.get("items", []),
        "player_characters": room.get("player_characters", {}),
        "player_wearables": room.get("player_wearables", {}),
        "mechanisms": normalize_room_mechanisms(room),
        "mechanism_version": room.get("mechanism_version", 1),
        "ai_debug": room.get("ai_debug", {}),
    }), room=room_id)


# -- Bot management --

def _spawn_bots(room, room_id, count, difficulty_key="normal"):
    global _BOT_ID_COUNTER
    difficulty = DIFFICULTY_PRESETS.get(difficulty_key, DIFFICULTY_PRESETS["normal"])
    _BOT_THREADS.setdefault(room_id, [])
    _BOT_STOPS.setdefault(room_id, [])
    for _ in range(count):
        _BOT_ID_COUNTER += 1
        bot_id = f"bot_{_BOT_ID_COUNTER}"
        start = list(room["maze"]["start"])
        room["players"].append(bot_id)
        room["player_positions"][bot_id] = start
        room["player_scores"][bot_id] = {"steps": 0, "time_sec": 0.0, "finished": False}
        room.setdefault("player_characters", {})[bot_id] = DEFAULT_CHARACTER_ID
        room.setdefault("player_wearables", {})[bot_id] = {}
        stop_evt = threading.Event()
        on_move = lambda result, actor_id=bot_id: _handle_bot_move(room_id, actor_id, result)
        thread = threading.Thread(
            target=run_bot_loop,
            args=(room, bot_id, difficulty, attempt_actor_move, stop_evt, on_move),
            daemon=True,
        )
        _BOT_THREADS[room_id].append(thread)
        _BOT_STOPS[room_id].append(stop_evt)
        thread.start()
    print(f"[BOT] Spawned {count} bot(s) in room {room_id}")


def _stop_all_bots(room_id):
    current_thread = threading.current_thread()
    for stop_evt in _BOT_STOPS.pop(room_id, []):
        stop_evt.set()
    for thread in _BOT_THREADS.pop(room_id, []):
        if thread is not current_thread and thread.is_alive():
            thread.join(timeout=2.0)
    room = _rooms.get(room_id)
    if room:
        bot_names = [p for p in room.get("players", []) if str(p).startswith("bot_")]
        for name in bot_names:
            room["players"].remove(name)
            room["player_positions"].pop(name, None)
            room["player_scores"].pop(name, None)


def _finish_room(room_id: str, winner: str) -> bool:
    """Atomically settle a room once. Returns False for duplicate finish attempts."""
    room = _rooms.get(room_id)
    if not room or room.get("game_state") != "playing" or room.get("end_version", 0):
        return False
    score = room.get("player_scores", {}).get(winner)
    if not score or not score.get("finished"):
        return False
    room["end_version"] = int(room.get("end_version", 0)) + 1
    room["game_state"] = "finished"
    room["status"] = "finished"
    entry = {
        "username": winner,
        "time_sec": round(float(score.get("time_sec", 0)), 2),
        "steps": int(score.get("steps", 0)),
        "date": datetime.datetime.now().strftime("%H:%M:%S"),
    }
    if winner not in {value.get("username") for value in room.get("scores", [])}:
        room.setdefault("scores", []).append(entry)
        room["scores"].sort(key=lambda value: value["time_sec"])
        room.setdefault("settled_players", []).append(winner)
        if not winner.startswith("bot_"):
            config = room["config"]
            db.add_score(
                winner, f"{config['rows']}x{config['cols']}",
                config.get("algorithm", "?"), config.get("mode", "?"),
                entry["time_sec"], entry["steps"],
            )
    socketio.emit("game_end", _sanitize_data({
        "winner": winner, "scores": room["scores"],
        "player_scores": room["player_scores"],
        "player_positions": room["player_positions"],
        "items": room.get("items", []), "end_version": room["end_version"],
    }), room=room_id)
    if not winner.startswith("bot_"):
        socketio.emit("leaderboard_update", _sanitize_data(db.get_leaderboard()))
    _stop_all_bots(room_id)
    _cleanup_dynamic_maze(room_id)
    _broadcast_rooms()
    return True


def _handle_bot_move(room_id: str, bot_id: str, result: dict) -> None:
    room = _rooms.get(room_id)
    if not room or room.get("game_state") != "playing":
        return

    for item in result.get("items_collected", []):
        effect_extra = {"shield_active": True} if item.get("effect") == "protect" else {}
        socketio.emit("item_collected", _sanitize_data({
            "username": bot_id,
            "item": item,
            "items": room.get("items", []),
            "extra": effect_extra,
        }), room=room_id)

    if result.get("reached_end"):
        _finish_room(room_id, bot_id)
        return

    _broadcast_game_update(room, room_id)


def _is_player_blocked(room: dict, r: int, c: int, ignore_player: str | None = None) -> bool:
    if (r, c) in _timer_wall_cells(room):
        return True
    for name, pos in room.get("player_positions", {}).items():
        if name != ignore_player and pos == [r, c]:
            return True
    return False


def _is_obstacle_blocked(room: dict, r: int, c: int, current_index: int, planned: list[list[int]]) -> bool:
    if (r, c) in _timer_wall_cells(room):
        return True
    for i, obs in enumerate(room.get("obstacles", [])):
        if i != current_index and obs[0] == r and obs[1] == c:
            return True
    return any(obs[0] == r and obs[1] == c for obs in planned)

def _dynamic_maze_thread(room_id: str, stop_event: threading.Event):
    """动态迷宫的后台线程：定期更新障碍物和计时墙"""
    last_toggle = time.monotonic()
    while not stop_event.is_set():
        try:
            room = _rooms.get(room_id)
            if not room or room["game_state"] != "playing":
                break
            if room.get("paused"):
                last_toggle = time.monotonic()
                time.sleep(0.2)
                continue

            # 更新移动障碍物
            hit_players = _update_obstacles(room)

            # 更新计时墙（每5秒变化一次）
            now = time.monotonic()
            if now - last_toggle >= 5.0:
                _toggle_timer_walls(room)
                last_toggle = now
            
            # 发送更新
            socketio.emit("game_update", _sanitize_data({
                "player_positions": room["player_positions"],
                "player_scores": room["player_scores"],
                "obstacles": room["obstacles"],
            "timer_walls": room["timer_walls"],
            "timer_walls_visible": room.get("timer_walls_visible", True),
            "hit_players": hit_players,
            "mechanisms": normalize_room_mechanisms(room),
            "mechanism_version": room.get("mechanism_version", 1),
            "ai_debug": room.get("ai_debug", {}),
        }), room=room_id)
            
            time.sleep(0.5)
            
        except Exception as e:
            print(f"动态迷宫线程错误: {e}")
            break

def _update_obstacles(room: dict):
    """更新移动障碍物的位置"""
    maze_grid = room["maze"]["grid"]
    if not room["obstacles"]:
        return []
    
    new_obstacles = []
    new_directions = {}
    
    for i, (r, c) in enumerate(room["obstacles"]):
        dr, dc = room["obstacle_directions"].get(i, (0, 1))
        nr, nc = r + dr, c + dc
        
        # 检查是否可以移动
        gr = 2 * r + 1
        gc = 2 * c + 1
        ngr = 2 * nr + 1
        ngc = 2 * nc + 1
        
        can_move = False
        if 0 <= nr < room["config"]["rows"] and 0 <= nc < room["config"]["cols"]:
            # 检查墙壁
            wall_gr, wall_gc = None, None
            if dr != 0:  # 垂直移动
                wall_gr = gr + dr
                wall_gc = gc
            else:  # 水平移动
                wall_gr = gr
                wall_gc = gc + dc
            
            if (0 <= wall_gr < len(maze_grid) and 
                0 <= wall_gc < len(maze_grid[0]) and 
                maze_grid[wall_gr][wall_gc] == 0):
                can_move = True
        
        if can_move and not _is_obstacle_blocked(room, nr, nc, i, new_obstacles):
            new_obstacles.append([nr, nc])
            new_directions[i] = (dr, dc)
        else:
            # 撞墙了，随机换方向
            new_obstacles.append([r, c])
            new_directions[i] = random.choice([(-1,0), (1,0), (0,-1), (0,1)])
    
    room["obstacles"] = new_obstacles
    room["obstacle_directions"] = new_directions
    bump_mechanism_version(room)

    hit_players = []
    for username, pos in list(room.get("player_positions", {}).items()):
        if any(obs[0] == pos[0] and obs[1] == pos[1] for obs in room["obstacles"]):
            shields = room.get("player_shields", {})
            if shields.get(username, False):
                shields[username] = False
            else:
                room["player_positions"][username] = list(room["maze"]["start"])
                hit_players.append(username)
    return hit_players

def _toggle_timer_walls(room: dict):
    """切换计时墙的可见性（视觉效果）"""
    if "timer_walls_visible" not in room:
        room["timer_walls_visible"] = True
    else:
        room["timer_walls_visible"] = not room["timer_walls_visible"]
    bump_mechanism_version(room)
    
    if "id" not in room:
        return
    socketio.emit("timer_walls_state", {
        "visible": room["timer_walls_visible"],
        "mechanisms": normalize_room_mechanisms(room),
        "version": room.get("mechanism_version", 1),
    }, room=room["id"])

@socketio.on("start_game")
def on_start_game(data: dict = None):
    data = data or {}
    sid  = request.sid
    info = _online_users.get(sid)
    if not info:
        emit("error", {"msg": "请先登录"}); return

    room_id = info.get("room_id")
    room    = _rooms.get(room_id)
    if not room:
        emit("error", {"msg": "房间不存在"}); return

    username = info["username"]
    if username != room["host"]:
        emit("error", {"msg": "只有房主可以开始游戏"}); return

    if room["game_state"] != "waiting":
        emit("error", {"msg": "游戏已经开始"}); return

    room["game_state"] = "starting"
    config = room["config"]
    rows   = config["rows"]
    cols   = config["cols"]
    algo_name = config["algorithm"]
    mode = config.get("mode", "普通模式")
    bot_count = max(0, min(MAX_BOTS, int(data.get("bot_count", config.get("bot_count", 0)))))
    bot_difficulty = data.get("bot_difficulty", config.get("bot_difficulty", "normal"))
    if bot_difficulty not in DIFFICULTY_PRESETS:
        bot_difficulty = "normal"

    print(f"[DEBUG] 开始游戏 - 算法: {algo_name}, 模式: {mode}, 动态: {config.get('dynamic')}")

    saved_maze = room.get("maze") if room.get("loaded_from_save") and isinstance(room.get("maze"), dict) else None

    algo_fn = None
    for key, (name, fn) in ALGORITHMS.items():
        if name == algo_name:
            algo_fn = fn
            break
    if algo_fn is None:
        algo_fn = ALGORITHMS["1"][1]
        print(f"[DEBUG] 使用默认算法 DFS")

    maze = algo_fn(rows, cols)
    print(f"[DEBUG] 迷宫生成成功，尺寸: {len(maze.grid)}x{len(maze.grid[0]) if maze.grid else 0}")

    room["maze"]               = maze.to_dict()
    if saved_maze:
        room["maze"] = saved_maze
        rows = int(saved_maze.get("rows", rows))
        cols = int(saved_maze.get("cols", cols))
    room["player_positions"]   = {}
    room["player_scores"]      = {}
    room["game_start_time"]    = datetime.datetime.now()
    room["paused"]             = False
    room["pause_started_at"]   = None
    room["obstacles"]          = room.get("obstacles", []) if saved_maze else []
    room["timer_walls"]        = room.get("timer_walls", []) if saved_maze else []
    room["timer_walls_visible"] = room.get("timer_walls_visible", True) if saved_maze else True
    room["obstacle_directions"] = {}
    room["maze_edits"]         = []
    room["edit_lock"]          = None
    room["edit_lock_time"]     = None
    room["edit_version"]       = 0
    room["last_editor"]        = None
    room["mechanism_version"]  = 1
    room["ai_debug"]           = {}
    room["settled_players"]    = []
    room["end_version"]        = 0

    # 应用额外通道（复杂度调节）
    if not saved_maze:
        _apply_extra_passages(room)

    # 初始化玩家
    for player in room["players"]:
        room["player_positions"][player] = list(room["maze"].get("start", [0, 0]))
        room["player_scores"][player]    = {"time_sec": 0, "steps": 0, "finished": False}

    # 初始化道具
    if saved_maze:
        room["items"] = room.get("items", [])
    else:
        _init_items(room, rows, cols)
    
    # 如果选择动态迷宫模式或手动启用了动态元素，初始化并启动
    dynamic_mode = config.get("dynamic", "none")
    should_start_dynamic = False
    if saved_maze:
        mode = "__saved_maze__"
        dynamic_mode = "none"
        should_start_dynamic = bool(room.get("obstacles") or room.get("timer_walls"))
    
    if mode == "动态迷宫":
        # 动态迷宫模式默认同时启用障碍物和计时墙
        print(f"[DEBUG] 动态迷宫模式：初始化所有动态元素")
        _init_obstacles(room, rows, cols)
        _init_timer_walls(room, rows, cols)
        should_start_dynamic = True
    else:
        # 根据dynamic选择初始化
        if dynamic_mode in ["obstacle", "both"]:
            print(f"[DEBUG] 初始化移动障碍物")
            _init_obstacles(room, rows, cols)
            should_start_dynamic = True
        if dynamic_mode in ["timer", "both"]:
            print(f"[DEBUG] 初始化计时墙")
            _init_timer_walls(room, rows, cols)
            should_start_dynamic = True
    
    print(f"[DEBUG] 障碍物数量: {len(room['obstacles'])}, 计时墙数量: {len(room['timer_walls'])}")

    # Only expose the room as playing after all synchronous setup succeeds.
    room["game_state"] = "playing"
    room["status"] = "游戏中"

    if should_start_dynamic:
        # 启动动态迷宫线程
        stop_event = threading.Event()
        _thread_stop_events[room_id] = stop_event
        thread = threading.Thread(target=_dynamic_maze_thread, args=(room_id, stop_event))
        thread.daemon = True
        thread.start()
        _dynamic_maze_threads[room_id] = thread
        print(f"[DEBUG] 动态迷宫线程已启动")

    if bot_count > 0:
        _spawn_bots(room, room_id, bot_count, bot_difficulty)
    socketio.emit("game_start", _sanitize_data({
        "maze":             room["maze"],
        "players":          room["players"],
        "config":           config,
        "start_time":       room["game_start_time"].timestamp(),
        "obstacles":        room["obstacles"],
        "timer_walls":      room["timer_walls"],
        "timer_walls_visible": room.get("timer_walls_visible", True),
        "player_positions": room["player_positions"],
        "player_scores":    room["player_scores"],
        "player_skins":     room.get("player_skins", {}),
        "items":            room.get("items", []),
        "player_characters": room.get("player_characters", {}),
        "player_wearables": room.get("player_wearables", {}),
        "mechanisms":       normalize_room_mechanisms(room),
        "mechanism_version": room.get("mechanism_version", 1),
        "ai_debug":         room.get("ai_debug", {}),
    }), room=room_id)

    _broadcast_rooms()
    emit("room_update", _sanitize_data(room))


@socketio.on("player_move")
def on_player_move(data: dict):
    sid = request.sid
    info = _online_users.get(sid)
    if not info:
        emit("move_rejected", {"reason": "not logged in"}); return
    room_id = info.get("room_id")
    room = _rooms.get(room_id)
    if not room or room["game_state"] != "playing":
        emit("move_rejected", {"reason": "room not started"}); return
    if room.get("paused"):
        emit("move_rejected", {"reason": "game paused"}); return
    username = info["username"]
    if username not in room.get("players", []) or username not in room.get("player_positions", {}):
        emit("move_rejected", {"reason": "player not active in room"}); return
    try:
        dr = int(data.get("dr", 0))
        dc = int(data.get("dc", 0))
    except (TypeError, ValueError):
        emit("move_rejected", {"reason": "invalid direction"}); return
    if isinstance(data.get("dr"), bool) or isinstance(data.get("dc"), bool) or abs(dr) + abs(dc) != 1:
        emit("move_rejected", {"reason": "invalid direction"}); return
    is_blink = bool(data.get("is_blink"))
    blink_r = blink_c = None
    if is_blink:
        try:
            blink_r = int(data.get("r"))
            blink_c = int(data.get("c"))
        except (TypeError, ValueError):
            emit("move_rejected", {"reason": "invalid blink target"}); return
    if is_blink:
        emit("move_rejected", {"reason": "blink must use the server equipment event"}); return
    result = attempt_actor_move(room, username, dr=dr, dc=dc, is_blink=False, blink_r=blink_r, blink_c=blink_c)
    if not result["success"]:
        emit("move_rejected", {"reason": result.get("reason", "move failed")}); return
    if result["used_shield"]:
        socketio.emit("shield_used", {"username": username}, room=room_id)
        _broadcast_game_update(room, room_id)
        return
    if result["hit_obstacle"] and not result["used_shield"]:
        socketio.emit("game_update", _sanitize_data({"player_positions": room["player_positions"], "player_scores": room["player_scores"], "obstacles": room.get("obstacles", []), "timer_walls": room.get("timer_walls", []), "timer_walls_visible": room.get("timer_walls_visible", True), "items": room.get("items", []), "hit_obstacle": username}), room=room_id)
        return
    for item in result.get("items_collected", []):
        effect_extra = {}
        if item.get("effect") == "protect": effect_extra["shield_active"] = True
        socketio.emit("item_collected", _sanitize_data({"username": username, "item": item, "items": room["items"], "extra": effect_extra}), room=room_id)
    if result["reached_end"]:
        finished = _finish_room(room_id, username)
        if finished and room["config"].get("solo"):
            info["room_id"] = None
            leave_room(room_id)
            _rooms.pop(room_id, None)
        return
    _broadcast_game_update(room, room_id)

@socketio.on("equipment_use")
def on_equipment_use(data: dict = None):
    data = data or {}
    sid = request.sid
    info = _online_users.get(sid)
    if not info:
        emit("error", {"msg": "请先登录"})
        return

    room_id = info.get("room_id")
    room = _rooms.get(room_id)
    if not room or room.get("game_state") != "playing":
        emit("error", {"msg": "当前不在游戏中"})
        return

    username = info["username"]
    item = str(data.get("item", ""))
    owned_items = set((db.get_player_data(username) or {}).get("inventory", []))
    if item not in owned_items:
        emit("error", {"msg": "equipment not owned"})
        return
    pos = room.get("player_positions", {}).get(username)
    if not pos:
        emit("error", {"msg": "玩家位置未登记"})
        return

    if item == "sprint_shoes":
        try:
            target_r, target_c = int(data.get("r")), int(data.get("c"))
        except (TypeError, ValueError):
            emit("error", {"msg": "invalid blink target"})
            return
        result = attempt_actor_move(
            room, username, 0, 0, is_blink=True,
            blink_r=target_r, blink_c=target_c,
        )
        if not result.get("success"):
            emit("error", {"msg": result.get("reason", "blink rejected")})
            return
        _broadcast_game_update(room, room_id)
        if result.get("reached_end"):
            _finish_room(room_id, username)
        return
    try:
        dr = int(data.get("dr", 0))
        dc = int(data.get("dc", 0))
    except (TypeError, ValueError):
        emit("error", {"msg": "invalid equipment direction"})
        return
    if abs(dr) + abs(dc) != 1:
        emit("error", {"msg": "装备方向无效"})
        return

    action = data.get("action")
    maze = room.get("maze") or {}
    grid = maze.get("grid")
    if not grid:
        emit("error", {"msg": "迷宫数据异常"})
        return

    r, c = pos
    nr, nc = r + dr, c + dc
    rows = maze.get("rows", room["config"].get("rows", 0))
    cols = maze.get("cols", room["config"].get("cols", 0))
    if not (0 <= nr < rows and 0 <= nc < cols):
        emit("error", {"msg": "前方超出迷宫边界"})
        return

    wr = 2 * r + 1 + dr
    wc = 2 * c + 1 + dc
    changed = False

    if item == "hammer":
        for idx, obs in enumerate(list(room.get("obstacles", []))):
            if obs[0] == nr and obs[1] == nc:
                room["obstacles"].pop(idx)
                changed = True
                break
        if not changed and 0 <= wr < len(grid) and 0 <= wc < len(grid[0]) and grid[wr][wc] == 1:
            grid[wr][wc] = 0
            changed = True
    elif item == "power_arm" and action == "pickup":
        if 0 <= wr < len(grid) and 0 <= wc < len(grid[0]) and grid[wr][wc] == 1:
            grid[wr][wc] = 0
            changed = True
    elif item == "power_arm" and action == "place":
        if 0 <= wr < len(grid) and 0 <= wc < len(grid[0]) and grid[wr][wc] == 0:
            grid[wr][wc] = 1
            changed = True
    elif item == "power_arm" and action == "discard":
        changed = True

    if not changed:
        emit("error", {"msg": "装备没有可作用的目标"})
        return
    room["edit_version"] = int(room.get("edit_version", 0)) + 1
    bump_mechanism_version(room)

    socketio.emit("game_update", _sanitize_data({
        "maze": room["maze"],
        "player_positions": room["player_positions"],
        "player_scores": room["player_scores"],
        "obstacles": room.get("obstacles", []),
        "timer_walls": room.get("timer_walls", []),
        "timer_walls_visible": room.get("timer_walls_visible", True),
        "items": room.get("items", []),
        "mechanisms": normalize_room_mechanisms(room),
        "mechanism_version": room.get("mechanism_version", 1),
        "version": room.get("edit_version", 0),
    }), room=room_id)


@socketio.on("pause_game")
def on_pause_game(data: dict = None):
    sid = request.sid
    info = _online_users.get(sid)
    if not info:
        return
    room = _rooms.get(info.get("room_id"))
    if not room or room.get("game_state") != "playing":
        return
    _set_room_paused(room, bool((data or {}).get("paused")))
    socketio.emit("game_paused", {
        "paused": room["paused"],
        "username": info["username"],
        "elapsed_time": round(_room_elapsed_seconds(room), 3),
    }, room=room["id"])


@socketio.on("game_emote")
def on_game_emote(data: dict = None):
    sid = request.sid
    info = _online_users.get(sid)
    if not info:
        return
    room = _rooms.get(info.get("room_id"))
    if not room:
        return
    emote = str((data or {}).get("emote", ""))[:4]
    if emote:
        socketio.emit("game_emote", {
            "username": info["username"],
            "emote": emote,
            "time": time.time(),
        }, room=room["id"])


@socketio.on("reset_position")
def on_reset_position(data: dict = None):
    sid = request.sid
    info = _online_users.get(sid)
    if not info:
        return
    room_id = info.get("room_id")
    room = _rooms.get(room_id)
    if not room or room.get("game_state") != "playing" or not room.get("maze"):
        return
    username = info["username"]
    if username not in room.get("player_positions", {}):
        return
    room["player_positions"][username] = list(room["maze"]["start"])
    if username in room.get("player_scores", {}):
        room["player_scores"][username]["steps"] = 0
    socketio.emit("game_update", _sanitize_data({
        "player_positions": room["player_positions"],
        "player_scores": room["player_scores"],
        "obstacles": room.get("obstacles", []),
        "timer_walls": room.get("timer_walls", []),
        "timer_walls_visible": room.get("timer_walls_visible", True),
        "reset_player": username,
    }), room=room_id)

# 清理动态迷宫线程的辅助函数
def _cleanup_dynamic_maze(room_id: str):
    """清理动态迷宫线程"""
    if room_id in _thread_stop_events:
        _thread_stop_events[room_id].set()
        del _thread_stop_events[room_id]
    if room_id in _dynamic_maze_threads:
        del _dynamic_maze_threads[room_id]


@socketio.on("submit_room_score")
def on_room_score(data: dict):
    sid  = request.sid
    info = _online_users.get(sid)
    if not info: return

    room_id = info.get("room_id")
    room    = _rooms.get(room_id)
    if not room: return

    username = info["username"]
    if username in room.get("settled_players", []):
        emit("score_rejected", {"reason": "score already settled"})
        return
    authoritative = room.get("player_scores", {}).get(username)
    if not authoritative or not authoritative.get("finished"):
        emit("score_rejected", {"reason": "player has not reached the goal"})
        return
    entry    = {
        "username": username,
        "time_sec": round(float(authoritative.get("time_sec", 0)), 2),
        "steps":    int(authoritative.get("steps", 0)),
        "date":     datetime.datetime.now().strftime("%H:%M:%S"),
    }
    room["scores"].append(entry)
    room.setdefault("settled_players", []).append(username)
    room["scores"].sort(key=lambda x: x["time_sec"])

    config = room["config"]
    db.add_score(
        username,
        f"{config['rows']}×{config['cols']}",
        config.get("algorithm", "?"),
        config.get("mode", "?"),
        entry["time_sec"],
        entry["steps"],
    )

    socketio.emit("room_update", _sanitize_data(room), room=room_id)
    socketio.emit("leaderboard_update", _sanitize_data(db.get_leaderboard()))


# ═══ 花园星光收集（防刷新刷取） ═══
@socketio.on("collect_garden_star")
def on_collect_garden_star(_data: dict = None):
    """服务器验证星光收集，防止客户端重复刷金币"""
    sid = request.sid
    info = _online_users.get(sid)
    if not info:
        emit("error", {"msg": "请先登录"}); return

    username = info["username"]
    room_id = info.get("room_id")

    # 检查是否在等待房间中
    if not room_id:
        emit("error", {"msg": "请先加入房间"}); return

    room = _rooms.get(room_id)
    if not room:
        emit("error", {"msg": "房间不存在"}); return

    if room.get("game_state") == "playing":
        emit("error", {"msg": "游戏已开始"}); return

    # 防刷冷却
    now = time.monotonic()
    last = _last_garden_collect.get(username, 0)
    if now - last < GARDEN_COLLECT_COOLDOWN:
        remaining = GARDEN_COLLECT_COOLDOWN - (now - last)
        emit("garden_star_result", {
            "success": False,
            "coins": _player_coins.get(username, 0),
            "reason": f"冷却中，{remaining:.0f}秒后可收集"
        })
        return

    # 首次收集以客户端已登录进度为基数，避免服务器内存从 0 覆盖已有钱包。
    if username not in _player_coins:
        try:
            initial_coins = int((_data or {}).get("current_coins", 0))
        except (TypeError, ValueError):
            initial_coins = 0
        _player_coins[username] = max(0, min(initial_coins, 999_999))

    # 随机奖励
    reward = random.randint(1, GARDEN_COLLECT_MAX_REWARD)
    current = _player_coins.get(username, 0)
    _player_coins[username] = current + reward
    _last_garden_collect[username] = now

    emit("garden_star_result", {
        "success": True,
        "coins": _player_coins[username],
        "reward": reward,
    })
    print(f"[GARDEN] {username} collected +{reward} coins (total: {_player_coins[username]})")

@socketio.on("reset_game")
def on_reset_game(data: dict = None):
    data = data or {}
    sid  = request.sid
    info = _online_users.get(sid)
    if not info:
        emit("error", {"msg": "请先登录"}); return

    room_id = info.get("room_id")
    room    = _rooms.get(room_id)
    if not room:
        emit("error", {"msg": "房间不存在"}); return

    username = info["username"]
    if username != room["host"]:
        emit("error", {"msg": "只有房主可以重置游戏"}); return

    # 清理动态迷宫线程
    _cleanup_dynamic_maze(room_id)
    _stop_all_bots(room_id)

    room["game_state"]        = "waiting"
    room["mechanism_version"] = 1
    room["ai_debug"] = {}
    room["settled_players"] = []
    room["end_version"] = 0
    room["status"]            = "等待中"
    room["maze"]              = None
    room["player_positions"]  = {}
    room["player_scores"]     = {}
    room["obstacles"]         = []
    room["timer_walls"]       = []
    room["obstacle_directions"] = {}
    room["maze_edits"] = []
    room["edit_lock"] = None
    room["edit_lock_time"] = None
    room["edit_version"] = 0
    room["last_editor"] = None

    # 允许房主更新房间配置（修改配置模式）
    new_config = data.get("config") if isinstance(data, dict) else None
    if new_config and isinstance(new_config, dict):
        if "name" in new_config and isinstance(new_config["name"], str) and new_config["name"].strip():
            room["name"] = new_config["name"].strip()
        cfg = room.get("config", {})
        if "mode" in new_config and new_config["mode"] in MAZE_MODES:
            cfg["mode"] = new_config["mode"]
        if "time_limit" in new_config:
            cfg["time_limit"] = new_config["time_limit"] if new_config["time_limit"] else None
        if "dynamic" in new_config and new_config["dynamic"] in ("none", "obstacle", "timer", "both"):
            cfg["dynamic"] = new_config["dynamic"]
        if "max_players" in new_config:
            cfg["max_players"] = max(1, min(10, int(new_config["max_players"])))
        room["config"] = cfg

    socketio.emit("game_reset", _sanitize_data(room), room=room_id)
    _broadcast_rooms()
    emit("room_update", _sanitize_data(room), room=room_id)


# ════════════════════════════════════════════════════════════════════
# 多人联机迷宫修改功能
# ════════════════════════════════════════════════════════════════════
#
# Socket 事件（客户端 → 服务器）：
#   maze_edit_lock   { }              请求编辑锁
#   maze_edit_unlock { }              释放编辑锁
#   maze_edit        {r1,c1,r2,c2}  打通墙壁
#   maze_sync        { }              同步完整迷宫
#
# Socket 事件（服务器 → 客户端）：
#   maze_edit_locked   {username, locked}
#   maze_edit_applied  {maze, version, r1,c1,r2,c2, editor}
#   maze_edit_conflict {maze, version, message}
#   maze_sync_response {maze, version, edit_history, edit_lock, players}
#   error             {msg}
# ════════════════════════════════════════════════════════════════════

EDIT_LOCK_TIMEOUT = 30


def _check_edit_permission(room: dict, username: str) -> tuple:
    """检查用户是否有编辑权限"""
    if room["game_state"] != "waiting":
        return False, "游戏已开始，无法修改迷宫"

    if room["edit_lock"] is not None:
        if room["edit_lock"] != username:
            if room.get("edit_lock_time"):
                elapsed = time.time() - room["edit_lock_time"]
                if elapsed > EDIT_LOCK_TIMEOUT:
                    room["edit_lock"] = None
                    room["edit_lock_time"] = None
                    return True, ""
                return False, f"编辑锁被 {room['edit_lock']} 占用，请等待"

    return True, ""


def _apply_maze_edit(room: dict, r1: int, c1: int, r2: int, c2: int, username: str) -> bool:
    """应用迷宫修改（打通墙壁）"""
    maze = room.get("maze")
    if not maze or "grid" not in maze:
        return False

    grid = maze["grid"]
    rows = maze.get("rows", len(grid) // 2)
    cols = maze.get("cols", len(grid[0]) // 2)

    if not (0 <= r1 < rows and 0 <= c1 < cols and 0 <= r2 < rows and 0 <= c2 < cols):
        return False

    if not ((abs(r1 - r2) == 1 and c1 == c2) or (abs(c1 - c2) == 1 and r1 == r2)):
        return False

    wall_r = r1 + r2 + 1
    wall_c = c1 + c2 + 1

    if not (0 <= wall_r < len(grid) and 0 <= wall_c < len(grid[0])):
        return False

    if grid[wall_r][wall_c] != 1:
        return False

    grid[wall_r][wall_c] = 0

    room["edit_version"] += 1
    room["last_editor"] = username
    room["maze_edits"].append({
        "username": username,
        "r1": r1, "c1": c1, "r2": r2, "c2": c2,
        "version": room["edit_version"],
        "time": datetime.datetime.now().isoformat()
    })

    if len(room["maze_edits"]) > 50:
        room["maze_edits"] = room["maze_edits"][-50:]

    return True


@socketio.on("maze_edit_lock")
def on_maze_edit_lock(data: dict = None):
    """请求编辑锁"""
    data = data or {}
    sid  = request.sid
    info = _online_users.get(sid)
    if not info:
        emit("error", {"msg": "请先登录"}); return

    room_id = info.get("room_id")
    room    = _rooms.get(room_id)
    if not room:
        emit("error", {"msg": "房间不存在"}); return

    username = info["username"]

    if "maze_edits" not in room:
        _init_maze_edit_fields(room)

    if room["edit_lock"] is not None:
        if room["edit_lock"] == username:
            room["edit_lock_time"] = time.time()
            emit("maze_edit_locked", {"username": username, "locked": True, "message": "编辑锁已续期"})
            return

        if room.get("edit_lock_time"):
            elapsed = time.time() - room["edit_lock_time"]
            if elapsed > EDIT_LOCK_TIMEOUT:
                room["edit_lock"] = username
                room["edit_lock_time"] = time.time()
            else:
                emit("maze_edit_locked", {"username": room["edit_lock"], "locked": True, "message": f"编辑锁被 {room['edit_lock']} 占用"})
                return
        else:
            room["edit_lock"] = username
            room["edit_lock_time"] = time.time()
    else:
        room["edit_lock"] = username
        room["edit_lock_time"] = time.time()

    print(f"[MAZE_EDIT] 用户 {username} 获取编辑锁, 房间 {room_id}")
    emit("maze_edit_locked", {"username": username, "locked": True, "message": "已获取编辑锁"})


@socketio.on("maze_edit_unlock")
def on_maze_edit_unlock(data: dict = None):
    """释放编辑锁"""
    data = data or {}
    sid  = request.sid
    info = _online_users.get(sid)
    if not info:
        emit("error", {"msg": "请先登录"}); return

    room_id = info.get("room_id")
    room    = _rooms.get(room_id)
    if not room:
        emit("error", {"msg": "房间不存在"}); return

    username = info["username"]

    if room.get("edit_lock") == username:
        room["edit_lock"] = None
        room["edit_lock_time"] = None
        print(f"[MAZE_EDIT] 用户 {username} 释放编辑锁, 房间 {room_id}")
        emit("maze_edit_locked", {"username": None, "locked": False, "message": "编辑锁已释放"})
        socketio.emit("maze_edit_locked", {"username": None, "locked": False, "message": f"{username} 释放了编辑锁"}, room=room_id)


@socketio.on("maze_edit")
def on_maze_edit(data: dict):
    """修改迷宫（打通墙壁）"""
    sid  = request.sid
    info = _online_users.get(sid)
    if not info:
        emit("error", {"msg": "请先登录"}); return

    room_id = info.get("room_id")
    room    = _rooms.get(room_id)
    if not room:
        emit("error", {"msg": "房间不存在"}); return

    username = info["username"]

    has_perm, err_msg = _check_edit_permission(room, username)
    if not has_perm:
        emit("error", {"msg": err_msg}); return

    r1 = int(data.get("r1", -1))
    c1 = int(data.get("c1", -1))
    r2 = int(data.get("r2", -1))
    c2 = int(data.get("c2", -1))
    client_version = int(data.get("version", 0))

    if r1 < 0 or c1 < 0 or r2 < 0 or c2 < 0:
        emit("error", {"msg": "无效的坐标参数"}); return

    if client_version != 0 and client_version != room["edit_version"]:
        print(f"[MAZE_EDIT] 版本冲突! 客户端版本: {client_version}, 服务器版本: {room['edit_version']}")
        emit("maze_edit_conflict", {
            "maze": room["maze"],
            "version": room["edit_version"],
            "message": "迷宫已被其他玩家修改，请刷新后重试"
        })
        return

    success = _apply_maze_edit(room, r1, c1, r2, c2, username)

    if success:
        print(f"[MAZE_EDIT] 用户 {username} 打通墙壁 ({r1},{c1})-({r2},{c2}), 版本: {room['edit_version']}")
        socketio.emit("maze_edit_applied", {
            "maze": room["maze"],
            "version": room["edit_version"],
            "r1": r1, "c1": c1, "r2": r2, "c2": c2,
            "editor": username
        }, room=room_id)

        if room.get("edit_lock") == username:
            room["edit_lock_time"] = time.time()
    else:
        emit("error", {"msg": "无法打通墙壁，请检查坐标是否正确"})


@socketio.on("maze_sync")
def on_maze_sync(data: dict = None):
    """同步完整迷宫数据"""
    data = data or {}
    sid  = request.sid
    info = _online_users.get(sid)
    if not info:
        emit("error", {"msg": "请先登录"}); return

    room_id = info.get("room_id")
    room    = _rooms.get(room_id)
    if not room:
        emit("error", {"msg": "房间不存在"}); return

    if not room.get("maze"):
        emit("error", {"msg": "迷宫尚未生成"}); return

    print(f"[MAZE_EDIT] 用户 {info['username']} 同步迷宫, 版本: {room.get('edit_version', 0)}")

    emit("maze_sync_response", {
        "maze": room["maze"],
        "version": room.get("edit_version", 0),
        "edit_history": room.get("maze_edits", [])[-10:],
        "edit_lock": room.get("edit_lock"),
        "players": room["players"]
    })



@socketio.on("solo_start")
def on_solo_start(data: dict):
    """单人快速开始：自动创建私人房间并立即开始游戏，无需等待其他玩家。"""
    sid  = request.sid
    info = _online_users.get(sid)
    if not info:
        emit("error", {"msg": "请先登录"}); return

    username = info["username"]

    # 先离开旧房间
    old_rid = info.get("room_id")
    if old_rid:
        _remove_player_from_room(old_rid, username)
        info["room_id"] = None

    bot_count = max(0, min(5, int(data.get("bot_count", 0))))
    bot_difficulty = data.get("bot_difficulty", "normal")
    if bot_difficulty not in DIFFICULTY_PRESETS:
        bot_difficulty = "normal"

    config = {
        "rows":           max(5, min(60, int(data.get("rows", 15)))),
        "cols":           max(5, min(60, int(data.get("cols", 15)))),
        "algorithm":      data.get("algorithm", MAZE_ALGOS[0]),
        "mode":           data.get("mode", MAZE_MODES[0]),
        "time_limit":     data.get("time_limit"),
        "dynamic":        data.get("dynamic", "none"),
        "extra_passages": max(0, min(50, int(data.get("extra_passages", 0)))),
        "solo":           bot_count == 0,
        "private":        True,
        "bot_count":      bot_count,
        "bot_difficulty": bot_difficulty,
    }

    room = _make_room(f"{username} 的单人游戏", username, config)
    _rooms[room["id"]] = room
    info["room_id"] = room["id"]
    join_room(room["id"])

    # 初始化玩家皮肤/角色 - 从前端传入或使用默认
    character_id = resolve_character_id(data.get("character_id", DEFAULT_CHARACTER_ID))
    room["player_skins"] = {username: data.get("skin", "default")}
    room["player_characters"] = {username: character_id}
    room["player_wearables"] = {username: {}}

    rows, cols = config["rows"], config["cols"]
    # 从前端传入的存档迷宫数据
    saved_maze = data.get("maze") if isinstance(data.get("maze"), dict) else None
    if saved_maze:
        maze_dict = saved_maze
        start_pos = list(saved_maze.get("start", [0, 0]))
    else:
        # 选择算法
        algo_fn = None
        for key, (name, fn) in ALGORITHMS.items():
            if name == config["algorithm"]:
                algo_fn = fn
                break
        if algo_fn is None:
            algo_fn = ALGORITHMS["1"][1]
        maze = algo_fn(rows, cols)
        maze_dict = maze.to_dict()
        start_pos = list(maze.start)

    room["maze"]             = maze_dict
    room["game_state"]       = "playing"
    room["status"]           = "游戏中"
    room["player_positions"] = {username: start_pos}
    room["player_scores"]    = {username: {"time_sec": 0, "steps": 0, "finished": False}}
    room["game_start_time"]  = datetime.datetime.now()
    room["paused"]           = False
    room["pause_started_at"] = None
    room["obstacles"]        = []
    room["timer_walls"]      = []
    room["timer_walls_visible"] = True
    room["obstacle_directions"] = {}
    room["maze_edits"]       = []
    room["edit_lock"]        = None
    room["edit_lock_time"]   = None
    room["edit_version"]     = 0
    room["last_editor"]      = None
    room["mechanism_version"] = 1
    room["ai_debug"]          = {}
    room["settled_players"]   = []
    room["end_version"]       = 0

    if saved_maze:
        room["items"] = data.get("items", [])
        room["player_shields"] = {username: False}
    else:
        # 额外通道
        _apply_extra_passages(room)
        # 道具
        _init_items(room, rows, cols)

    # 动态元素
    mode         = config["mode"]
    dynamic_mode = config.get("dynamic", "none")
    should_dyn   = False

    if saved_maze:
        room["obstacles"] = data.get("obstacles", [])
        room["timer_walls"] = data.get("timer_walls", [])
        room["timer_walls_visible"] = data.get("timer_walls_visible", True)
        should_dyn = bool(room["obstacles"] or room["timer_walls"])
    elif mode == "动态迷宫":
        _init_obstacles(room, rows, cols)
        _init_timer_walls(room, rows, cols)
        should_dyn = True
    else:
        if dynamic_mode in ["obstacle", "both"]:
            _init_obstacles(room, rows, cols)
            should_dyn = True
        if dynamic_mode in ["timer", "both"]:
            _init_timer_walls(room, rows, cols)
            should_dyn = True

    if should_dyn:
        stop_event = threading.Event()
        _thread_stop_events[room["id"]] = stop_event
        t = threading.Thread(target=_dynamic_maze_thread, args=(room["id"], stop_event))
        t.daemon = True
        t.start()
        _dynamic_maze_threads[room["id"]] = t

    if bot_count > 0:
        _spawn_bots(room, room["id"], bot_count, bot_difficulty)

    emit("joined_room", _sanitize_data(room))
    emit("game_start", _sanitize_data({
        "maze":             room["maze"],
        "players":          room["players"],
        "config":           config,
        "start_time":       room["game_start_time"].timestamp(),
        "obstacles":        room["obstacles"],
        "timer_walls":      room["timer_walls"],
        "timer_walls_visible": room.get("timer_walls_visible", True),
        "player_positions": room["player_positions"],
        "player_scores":    room["player_scores"],
        "player_skins":     room.get("player_skins", {}),
        "items":            room.get("items", []),
        "player_characters": room.get("player_characters", {}),
        "player_wearables": room.get("player_wearables", {}),
        "mechanisms": normalize_room_mechanisms(room),
        "mechanism_version": room.get("mechanism_version", 1),
        "ai_debug": room.get("ai_debug", {}),
    }))
    _broadcast_rooms()


@app.route("/api/save-maze", methods=["POST"])
def api_save_maze():
    """保存迷宫到服务器（JSON），返回文件名"""
    import json, os, re
    data = request.get_json() or {}
    maze_data = data.get("maze")
    if not maze_data:
        return jsonify({"ok": False, "msg": "迷宫数据缺失"}), 400

    saves_dir = os.path.join(os.path.dirname(__file__), "..", "saves")
    os.makedirs(saves_dir, exist_ok=True)

    raw_name = str(data.get("name", "")).strip()
    if raw_name:
        safe = re.sub(r"[^\w\u4e00-\u9fff.-]+", "_", raw_name, flags=re.UNICODE).strip("._")
        filename = (safe[:40] or "maze") + ".json"
        counter = 1
        while os.path.exists(os.path.join(saves_dir, filename)):
            filename = f"{(safe[:34] or 'maze')}_{counter}.json"
            counter += 1
    else:
        filename = datetime.datetime.now().strftime("%Y%m%d_%H%M%S") + ".json"
    save_doc = {
        "format": "maze-save-v2",
        "maze": maze_data,
        "meta": data.get("meta", {}),
        "items": data.get("items", []),
        "obstacles": data.get("obstacles", []),
        "timer_walls": data.get("timer_walls", []),
        "timer_walls_visible": data.get("timer_walls_visible", True),
        "saved_at": datetime.datetime.now().isoformat(timespec="seconds"),
    }

    filepath = os.path.join(saves_dir, filename)
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(save_doc, f, ensure_ascii=False, indent=2)

    return jsonify({"ok": True, "filename": filename, "msg": f"已保存：{filename}"})


@app.route("/api/list-saves", methods=["GET"])
def api_list_saves():
    """列出已保存的迷宫文件"""
    import os, json
    saves_dir = os.path.join(os.path.dirname(__file__), "..", "saves")
    if not os.path.isdir(saves_dir):
        return jsonify([])
    entries = []
    for filename in os.listdir(saves_dir):
        if not filename.endswith(".json"):
            continue
        filepath = os.path.join(saves_dir, filename)
        meta = {}
        rows = cols = None
        saved_at = datetime.datetime.fromtimestamp(os.path.getmtime(filepath)).isoformat(timespec="seconds")
        try:
            with open(filepath, encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict) and loaded.get("format") == "maze-save-v2":
                meta = loaded.get("meta", {}) or {}
                maze = loaded.get("maze", {}) or {}
                saved_at = loaded.get("saved_at", saved_at)
            else:
                maze = loaded if isinstance(loaded, dict) else {}
            rows = maze.get("rows")
            cols = maze.get("cols")
        except Exception:
            pass
        entries.append({
            "filename": filename,
            "note": meta.get("note", ""),
            "mode": meta.get("mode", ""),
            "rows": rows,
            "cols": cols,
            "saved_at": saved_at,
        })
    entries.sort(key=lambda x: x.get("saved_at", ""), reverse=True)
    return jsonify(entries[:20])


@app.route("/api/load-maze/<filename>", methods=["GET"])
def api_load_maze(filename: str):
    """加载已保存的迷宫文件"""
    import os, json
    saves_dir = os.path.join(os.path.dirname(__file__), "..", "saves")
    # 安全检查
    safe_name = os.path.basename(filename)
    filepath  = os.path.join(saves_dir, safe_name)
    if not os.path.isfile(filepath):
        return jsonify({"ok": False, "msg": "文件不存在"}), 404
    with open(filepath, encoding="utf-8") as f:
        loaded = json.load(f)
    if isinstance(loaded, dict) and loaded.get("format") == "maze-save-v2":
        maze_data = loaded.get("maze")
        meta = loaded.get("meta", {})
        items = loaded.get("items", [])
        obstacles = loaded.get("obstacles", [])
        timer_walls = loaded.get("timer_walls", [])
        timer_walls_visible = loaded.get("timer_walls_visible", True)
    else:
        maze_data = loaded
        meta = {}
        items = []
        obstacles = []
        timer_walls = []
        timer_walls_visible = True
    return jsonify({
        "ok": True,
        "maze": maze_data,
        "meta": meta,
        "items": items,
        "obstacles": obstacles,
        "timer_walls": timer_walls,
        "timer_walls_visible": timer_walls_visible,
    })


def run(host: str = "0.0.0.0", port: int = 5000, debug: bool = False) -> None:
    db.init_db()
    print(f"\n  游戏大厅已启动 → http://localhost:{port}")
    print("  在浏览器打开上方地址即可登录大厅\n")
    socketio.run(app, host=host, port=port, debug=debug, allow_unsafe_werkzeug=True)
