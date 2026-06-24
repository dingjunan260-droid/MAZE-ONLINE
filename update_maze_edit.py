#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Update server.py and app.js to add maze editing functionality
"""

import os

def update_server_py():
    """Update server.py file"""
    server_path = r"d:\数据结构综合实训报告\代码\lobby\server.py"

    with open(server_path, 'r', encoding='utf-8') as f:
        content = f.read()

    # 1. Update _make_room function
    old_make_room = '''def _make_room(name: str, host: str, config: dict) -> dict:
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
        "player_scores": {},
        "obstacles": [],
        "timer_walls": [],
        "obstacle_directions": {}
    }'''

    new_make_room = '''def _make_room(name: str, host: str, config: dict) -> dict:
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
        "player_scores": {},
        "obstacles": [],
        "timer_walls": [],
        "obstacle_directions": {},
        "maze_edits": [],
        "edit_lock": None,
        "edit_lock_time": None,
        "edit_version": 0,
        "last_editor": None
    }'''

    content = content.replace(old_make_room, new_make_room)

    # 2. Add _init_maze_edit_fields after _sanitize_data
    old_sanitize = '''def _sanitize_data(data):
    """递归清理数据，移除不可序列化的对象"""'''

    new_sanitize = '''def _init_maze_edit_fields(room: dict):
    room["maze_edits"] = []
    room["edit_lock"] = None
    room["edit_lock_time"] = None
    room["edit_version"] = 0
    room["last_editor"] = None


def _sanitize_data(data):
    """递归清理数据，移除不可序列化的对象"""'''

    content = content.replace(old_sanitize, new_sanitize)

    # 3. Add maze edit handlers before run function
    old_run_section = '''# ══════════════════════════════════════════════════
# 启动入口（供 start_lobby.py 调用）
# ══════════════════════════════════════════════════

def run(host: str = "0.0.0.0", port: int = 5000, debug: bool = False) -> None:'''

    new_run_section = '''EDIT_LOCK_TIMEOUT = 30


def _check_edit_permission(room: dict, username: str) -> tuple:
    if room["game_state"] != "waiting":
        return False, "Game already started, cannot edit maze"

    if room["edit_lock"] is not None:
        if room["edit_lock"] != username:
            if room.get("edit_lock_time"):
                elapsed = time.time() - room["edit_lock_time"]
                if elapsed > EDIT_LOCK_TIMEOUT:
                    room["edit_lock"] = None
                    room["edit_lock_time"] = None
                    return True, ""
                return False, f"Edit lock held by {room['edit_lock']}"

    return True, ""


def _apply_maze_edit(room: dict, r1: int, c1: int, r2: int, c2: int, username: str) -> bool:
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
def on_maze_edit_lock(data: dict):
    sid  = request.sid
    info = _online_users.get(sid)
    if not info:
        emit("error", {"msg": "Please login first"}); return

    room_id = info.get("room_id")
    room    = _rooms.get(room_id)
    if not room:
        emit("error", {"msg": "Room not found"}); return

    username = info["username"]

    if "maze_edits" not in room:
        _init_maze_edit_fields(room)

    if room["edit_lock"] is not None:
        if room["edit_lock"] == username:
            room["edit_lock_time"] = time.time()
            emit("maze_edit_locked", {"username": username, "locked": True, "message": "Edit lock renewed"})
            return

        if room.get("edit_lock_time"):
            elapsed = time.time() - room["edit_lock_time"]
            if elapsed > EDIT_LOCK_TIMEOUT:
                room["edit_lock"] = username
                room["edit_lock_time"] = time.time()
            else:
                emit("maze_edit_locked", {"username": room["edit_lock"], "locked": True, "message": f"Edit lock held by {room['edit_lock']}"})
                return
        else:
            room["edit_lock"] = username
            room["edit_lock_time"] = time.time()
    else:
        room["edit_lock"] = username
        room["edit_lock_time"] = time.time()

    print(f"[MAZE_EDIT] User {username} acquired edit lock, room {room_id}")
    emit("maze_edit_locked", {"username": username, "locked": True, "message": "Edit lock acquired"})


@socketio.on("maze_edit_unlock")
def on_maze_edit_unlock(data: dict):
    sid  = request.sid
    info = _online_users.get(sid)
    if not info:
        emit("error", {"msg": "Please login first"}); return

    room_id = info.get("room_id")
    room    = _rooms.get(room_id)
    if not room:
        emit("error", {"msg": "Room not found"}); return

    username = info["username"]

    if room.get("edit_lock") == username:
        room["edit_lock"] = None
        room["edit_lock_time"] = None
        print(f"[MAZE_EDIT] User {username} released edit lock, room {room_id}")
        emit("maze_edit_locked", {"username": None, "locked": False, "message": "Edit lock released"})
        socketio.emit("maze_edit_locked", {"username": None, "locked": False, "message": f"{username} released edit lock"}, room=room_id)


@socketio.on("maze_edit")
def on_maze_edit(data: dict):
    sid  = request.sid
    info = _online_users.get(sid)
    if not info:
        emit("error", {"msg": "Please login first"}); return

    room_id = info.get("room_id")
    room    = _rooms.get(room_id)
    if not room:
        emit("error", {"msg": "Room not found"}); return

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
        emit("error", {"msg": "Invalid coordinates"}); return

    if client_version != 0 and client_version != room["edit_version"]:
        print(f"[MAZE_EDIT] Version conflict! Client: {client_version}, Server: {room['edit_version']}")
        emit("maze_edit_conflict", {
            "maze": room["maze"],
            "version": room["edit_version"],
            "message": "Maze modified by another player"
        })
        return

    success = _apply_maze_edit(room, r1, c1, r2, c2, username)

    if success:
        print(f"[MAZE_EDIT] User {username} broke wall ({r1},{c1})-({r2},{c2}), version: {room['edit_version']}")
        socketio.emit("maze_edit_applied", {
            "maze": room["maze"],
            "version": room["edit_version"],
            "r1": r1, "c1": c1, "r2": r2, "c2": c2,
            "editor": username
        }, room=room_id)

        if room.get("edit_lock") == username:
            room["edit_lock_time"] = time.time()
    else:
        emit("error", {"msg": "Cannot break wall, check coordinates"})


@socketio.on("maze_sync")
def on_maze_sync(data: dict):
    sid  = request.sid
    info = _online_users.get(sid)
    if not info:
        emit("error", {"msg": "Please login first"}); return

    room_id = info.get("room_id")
    room    = _rooms.get(room_id)
    if not room:
        emit("error", {"msg": "Room not found"}); return

    if not room.get("maze"):
        emit("error", {"msg": "Maze not generated yet"}); return

    print(f"[MAZE_EDIT] User {info['username']} synced maze, version: {room.get('edit_version', 0)}")

    emit("maze_sync_response", {
        "maze": room["maze"],
        "version": room.get("edit_version", 0),
        "edit_history": room.get("maze_edits", [])[-10:],
        "edit_lock": room.get("edit_lock"),
        "players": room["players"]
    })


# ══════════════════════════════════════════════════
# 启动入口（供 start_lobby.py 调用）
# ══════════════════════════════════════════════════

def run(host: str = "0.0.0.0", port: int = 5000, debug: bool = False) -> None:'''

    content = content.replace(old_run_section, new_run_section)

    # 4. Update on_start_game to initialize maze edit fields
    old_start_game = '''    room["maze"]               = maze.to_dict()
    room["game_state"]         = "playing"
    room["status"]             = "游戏中"
    room["player_positions"]   = {}
    room["player_scores"]      = {}
    room["game_start_time"]    = datetime.datetime.now()
    room["obstacles"]          = []
    room["timer_walls"]        = []
    room["obstacle_directions"] = {}'''

    new_start_game = '''    room["maze"]               = maze.to_dict()
    room["game_state"]         = "playing"
    room["status"]             = "游戏中"
    room["player_positions"]   = {}
    room["player_scores"]      = {}
    room["game_start_time"]    = datetime.datetime.now()
    room["obstacles"]          = []
    room["timer_walls"]        = []
    room["obstacle_directions"] = {}
    room["maze_edits"] = []
    room["edit_lock"] = None
    room["edit_lock_time"] = None
    room["edit_version"] = 0
    room["last_editor"] = None'''

    content = content.replace(old_start_game, new_start_game)

    # 5. Update on_reset_game to reset maze edit fields
    old_reset_game = '''    room["game_state"]        = "waiting"
    room["status"]            = "等待中"
    room["maze"]              = None
    room["player_positions"]  = {}
    room["player_scores"]     = {}
    room["obstacles"]         = []
    room["timer_walls"]       = []
    room["obstacle_directions"] = {}'''

    new_reset_game = '''    room["game_state"]        = "waiting"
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
    room["last_editor"] = None'''

    content = content.replace(old_reset_game, new_reset_game)

    with open(server_path, 'w', encoding='utf-8') as f:
        f.write(content)

    print("[OK] server.py updated successfully")


def update_app_js():
    """Update app.js with maze editing UI"""
    app_js_path = r"d:\数据结构综合实训报告\代码\lobby\static\app.js"

    with open(app_js_path, 'r', encoding='utf-8') as f:
        content = f.read()

    # 1. Add maze edit state to gameState
    old_game_state = '''let gameState = {
    maze: null,
    players: {},'''

    new_game_state = '''let gameState = {
    maze: null,
    players: {},
    editMode: false,
    editLock: null,
    editVersion: 0,
    selectedCell: null,'''

    content = content.replace(old_game_state, new_game_state)

    # 2. Add maze edit lock variables
    old_theme_init = '''let currentTheme = 0;'''

    new_theme_init = '''let currentTheme = 0;
let mazeEditLock = null;
let isEditLocked = false;'''

    content = content.replace(old_theme_init, new_theme_init)

    # 3. Add socket event listeners for maze edit
    old_game_end = '''socket.on("game_end", handleGameEnd);'''

    new_game_end = '''socket.on("game_end", handleGameEnd);
socket.on("maze_edit_locked", handleMazeEditLocked);
socket.on("maze_edit_applied", handleMazeEditApplied);
socket.on("maze_edit_conflict", handleMazeEditConflict);
socket.on("maze_sync_response", handleMazeSyncResponse);'''

    content = content.replace(old_game_end, new_game_end)

    # 4. Add maze edit handler functions
    old_timer_walls = '''function handleTimerWallsState(data) {
    gameState.timerWallsVisible = data.visible;
    render();
}

function initGame(data) {'''

    new_timer_walls = '''function handleTimerWallsState(data) {
    gameState.timerWallsVisible = data.visible;
    render();
}

function handleMazeEditLocked(data) {
    isEditLocked = data.locked;
    mazeEditLock = data.username;

    if (data.username === currentUser) {
        gameState.editMode = data.locked;
        showToast(data.message, "info");
    } else if (data.locked) {
        gameState.editMode = false;
        showToast("Player " + data.username + " is editing maze", "warning");
    } else {
        showToast(data.message, "info");
    }

    updateEditModeUI();
}

function handleMazeEditApplied(data) {
    gameState.maze = data.maze;
    gameState.editVersion = data.version;
    console.log("[MAZE_EDIT] Wall broken (" + data.r1 + "," + data.c1 + ")-(" + data.r2 + "," + data.c2 + "), version: " + data.version);
    render();
}

function handleMazeEditConflict(data) {
    gameState.maze = data.maze;
    gameState.editVersion = data.version;
    showToast(data.message, "error");
    showToast("Refreshing maze data...", "warning");
    render();
}

function handleMazeSyncResponse(data) {
    gameState.maze = data.maze;
    gameState.editVersion = data.version;
    console.log("[MAZE_SYNC] Maze synced, version: " + data.version);

    if (data.edit_lock === currentUser) {
        gameState.editMode = true;
        isEditLocked = true;
        mazeEditLock = currentUser;
    }

    render();
}

function requestEditLock() {
    socket.emit("maze_edit_lock", {});
    showToast("Requesting edit lock...", "info");
}

function releaseEditLock() {
    socket.emit("maze_edit_unlock", {});
    gameState.editMode = false;
    isEditLocked = false;
    updateEditModeUI();
}

function submitMazeEdit(r1, c1, r2, c2) {
    socket.emit("maze_edit", {
        r1: r1, c1: c1, r2: r2, c2: c2,
        version: gameState.editVersion
    });
}

function syncMaze() {
    socket.emit("maze_sync", {});
    showToast("Syncing maze data...", "info");
}

function updateEditModeUI() {
    const editBtn = document.getElementById("edit-maze-btn");
    if (editBtn) {
        if (isEditLocked && mazeEditLock === currentUser) {
            editBtn.textContent = "Release Edit Lock";
            editBtn.classList.remove("btn-secondary");
            editBtn.classList.add("btn-danger");
        } else if (isEditLocked) {
            editBtn.textContent = "Held by " + mazeEditLock;
            editBtn.disabled = true;
        } else {
            editBtn.textContent = "Get Edit Lock";
            editBtn.disabled = false;
            editBtn.classList.remove("btn-danger");
            editBtn.classList.add("btn-secondary");
        }
    }
}

function handleMazeCellClick(r, c) {
    if (!gameState.editMode || !gameState.maze) return;

    if (gameState.selectedCell === null) {
        gameState.selectedCell = {r: r, c: c};
        showToast("Cell (" + r + ", " + c + ") selected, choose adjacent cell", "info");
    } else {
        const first = gameState.selectedCell;
        gameState.selectedCell = null;

        const dr = Math.abs(first.r - r);
        const dc = Math.abs(first.c - c);

        if ((dr === 1 && dc === 0) || (dr === 0 && dc === 1)) {
            submitMazeEdit(first.r, first.c, r, c);
        } else {
            showToast("Please select adjacent cell", "error");
        }
    }
}

function initGame(data) {'''

    content = content.replace(old_timer_walls, new_timer_walls)

    # 5. Update initGame to initialize maze edit state
    old_init_game = '''    gameState.obstacles   = data.obstacles   || [];
    gameState.timerWalls  = data.timer_walls || [];
    gameState.currentTheme = settings.currentTheme || 0;
    gameState.viewRange    = settings.viewRange    || 3;

    resizeCanvas();'''

    new_init_game = '''    gameState.obstacles   = data.obstacles   || [];
    gameState.timerWalls  = data.timer_walls || [];
    gameState.currentTheme = settings.currentTheme || 0;
    gameState.viewRange    = settings.viewRange    || 3;
    gameState.editMode = false;
    gameState.editVersion = 0;
    gameState.selectedCell = null;

    resizeCanvas();'''

    content = content.replace(old_init_game, new_init_game)

    # 6. Add Canvas click handler
    old_resize = '''function resizeCanvas() {'''

    new_resize = '''canvas.addEventListener('click', handleCanvasClick);

function handleCanvasClick(e) {
    if (!gameState.maze || !gameState.isPlaying) return;

    const rect = canvas.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;

    const cellSize = Math.min(canvas.width / (2 * gameState.maze.cols + 1),
                             canvas.height / (2 * gameState.maze.rows + 1));

    const gc = Math.floor(x / cellSize);
    const gr = Math.floor(y / cellSize);

    const r = Math.floor(gr / 2);
    const c = Math.floor(gc / 2);

    if (r >= 0 && r < gameState.maze.rows && c >= 0 && c < gameState.maze.cols) {
        if (gameState.editMode) {
            handleMazeCellClick(r, c);
        }
    }
}

function resizeCanvas() {'''

    content = content.replace(old_resize, new_resize)

    # 7. Add edit maze button to game panel
    old_game_panel = '''    <div id="game-panel" class="panel" style="display:none">
        <div class="game-header">
            <div>
                <span id="game-mode">Mode: Normal</span>'''

    new_game_panel = '''    <div id="game-panel" class="panel" style="display:none">
        <div class="game-header">
            <div>
                <span id="game-mode">Mode: Normal</span>'''

    # This replacement is just a marker, let's use a different approach
    # Add button to game controls
    old_controls = '''<button class="btn btn-sm" onclick="togglePause()">Pause</button>'''

    new_controls = '''<button id="edit-maze-btn" class="btn btn-sm btn-secondary" onclick="handleEditMazeBtn()">Get Edit Lock</button>
                <button class="btn btn-sm" onclick="togglePause()">Pause</button>'''

    content = content.replace(old_controls, new_controls)

    # 8. Add handleEditMazeBtn function
    old_exit_game = '''function exitGame() {
    if (confirm("Exit game?")) {'''

    new_exit_game = '''function handleEditMazeBtn() {
    if (isEditLocked && mazeEditLock === currentUser) {
        releaseEditLock();
    } else if (!isEditLocked) {
        requestEditLock();
    }
}

function exitGame() {
    if (gameState.editMode) {
        releaseEditLock();
    }
    if (confirm("Exit game?")) {'''

    content = content.replace(old_exit_game, new_exit_game)

    with open(app_js_path, 'w', encoding='utf-8') as f:
        f.write(content)

    print("[OK] app.js updated successfully")


if __name__ == "__main__":
    print("=" * 60)
    print("Maze Edit Functionality Update Tool")
    print("=" * 60)

    try:
        update_server_py()
        update_app_js()

        print("\n" + "=" * 60)
        print("Update completed!")
        print("=" * 60)
        print("\nNew features:")
        print("1. maze_edit_lock - Request edit lock")
        print("2. maze_edit_unlock - Release edit lock")
        print("3. maze_edit - Break wall between cells")
        print("4. maze_sync - Sync complete maze")
        print("\nUsage:")
        print("1. In waiting room, click 'Get Edit Lock'")
        print("2. Click two adjacent cells in maze to break wall")
        print("3. Click 'Release Edit Lock' to release")
        print("4. All changes sync to all players in real-time")
    except Exception as e:
        print("\nUpdate failed: " + str(e))
        import traceback
        traceback.print_exc()
