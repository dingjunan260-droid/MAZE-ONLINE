# 迷宫编辑功能模块
# 为 server.py 添加迷宫修改功能

# ════════════════════════════════════════════════════════════════
# 多人联机迷宫修改功能
# ════════════════════════════════════════════════════════════════
#
# 新增 Socket 事件：
#   maze_edit_lock      { }              请求编辑锁
#   maze_edit_unlock    { }              释放编辑锁
#   maze_edit           {r1, c1, r2, c2} 打通墙壁
#   maze_sync           { }              同步完整迷宫
#
# 服务器 → 客户端：
#   maze_edit_locked    {username, locked} 编辑锁状态
#   maze_edit_applied    {maze, version}   修改已应用
#   maze_edit_conflict  {maze, version}   冲突拒绝
#   error               {msg}              错误提示
# ════════════════════════════════════════════════════════════════

# 编辑锁超时时间（秒）
EDIT_LOCK_TIMEOUT = 30


def _init_maze_edit_fields(room: dict):
    """初始化迷宫编辑相关字段"""
    room["maze_edits"] = []           # 迷宫修改历史
    room["edit_lock"] = None          # 当前编辑锁
    room["edit_lock_time"] = None     # 编辑锁获取时间
    room["edit_version"] = 0          # 迷宫版本号
    room["last_editor"] = None        # 最后修改者


def _check_edit_permission(room: dict, username: str) -> tuple[bool, str]:
    """检查用户是否有编辑权限

    Returns:
        (has_permission, error_message)
    """
    # 游戏必须处于等待状态才能编辑
    if room["game_state"] != "waiting":
        return False, "游戏已开始，无法修改迷宫"

    # 检查编辑锁
    if room["edit_lock"] is not None:
        if room["edit_lock"] != username:
            # 检查锁是否超时
            if room.get("edit_lock_time"):
                elapsed = time.time() - room["edit_lock_time"]
                if elapsed > EDIT_LOCK_TIMEOUT:
                    # 锁超时，自动释放
                    room["edit_lock"] = None
                    room["edit_lock_time"] = None
                    return True, ""
                return False, f"编辑锁被 {room['edit_lock']} 占用，请等待"

    return True, ""


def _apply_maze_edit(room: dict, r1: int, c1: int, r2: int, c2: int, username: str) -> bool:
    """应用迷宫修改（打通墙壁）

    Args:
        room: 房间数据
        r1, c1: 第一个单元格坐标
        r2, c2: 第二个单元格坐标
        username: 修改者用户名

    Returns:
        修改是否成功
    """
    maze = room.get("maze")
    if not maze or "grid" not in maze:
        return False

    grid = maze["grid"]
    rows = maze.get("rows", len(grid) // 2)
    cols = maze.get("cols", len(grid[0]) // 2)

    # 坐标验证
    if not (0 <= r1 < rows and 0 <= c1 < cols and 0 <= r2 < rows and 0 <= c2 < cols):
        return False

    # 检查是否是相邻的单元格
    if not ((abs(r1 - r2) == 1 and c1 == c2) or (abs(c1 - c2) == 1 and r1 == r2)):
        return False

    # 计算墙壁坐标
    wall_r = r1 + r2 + 1
    wall_c = c1 + c2 + 1

    # 验证墙壁存在
    if not (0 <= wall_r < len(grid) and 0 <= wall_c < len(grid[0])):
        return False

    if grid[wall_r][wall_c] != 1:
        # 墙壁不存在或已经是通路
        return False

    # 打通墙壁
    grid[wall_r][wall_c] = 0

    # 更新版本和历史
    room["edit_version"] += 1
    room["last_editor"] = username
    room["maze_edits"].append({
        "username": username,
        "r1": r1, "c1": c1,
        "r2": r2, "c2": c2,
        "version": room["edit_version"],
        "time": datetime.datetime.now().isoformat()
    })

    # 保持最多50条历史记录
    if len(room["maze_edits"]) > 50:
        room["maze_edits"] = room["maze_edits"][-50:]

    return True


@socketio.on("maze_edit_lock")
def on_maze_edit_lock(data: dict):
    """请求编辑锁"""
    sid  = request.sid
    info = _online_users.get(sid)
    if not info:
        emit("error", {"msg": "请先登录"}); return

    room_id = info.get("room_id")
    room    = _rooms.get(room_id)
    if not room:
        emit("error", {"msg": "房间不存在"}); return

    username = info["username"]

    # 初始化编辑字段（如果需要）
    if "maze_edits" not in room:
        _init_maze_edit_fields(room)

    # 检查是否已经有锁
    if room["edit_lock"] is not None:
        if room["edit_lock"] == username:
            # 已经是锁持有者，续期
            room["edit_lock_time"] = time.time()
            emit("maze_edit_locked", {
                "username": username,
                "locked": True,
                "message": "编辑锁已续期"
            })
            return

        # 检查锁是否超时
        if room.get("edit_lock_time"):
            elapsed = time.time() - room["edit_lock_time"]
            if elapsed > EDIT_LOCK_TIMEOUT:
                # 锁超时，强制获取
                room["edit_lock"] = username
                room["edit_lock_time"] = time.time()
            else:
                emit("maze_edit_locked", {
                    "username": room["edit_lock"],
                    "locked": True,
                    "message": f"编辑锁被 {room['edit_lock']} 占用"
                })
                return
        else:
            # 没有记录时间，当作超时处理
            room["edit_lock"] = username
            room["edit_lock_time"] = time.time()
    else:
        # 没有锁，直接获取
        room["edit_lock"] = username
        room["edit_lock_time"] = time.time()

    print(f"[MAZE_EDIT] 用户 {username} 获取编辑锁, 房间 {room_id}")
    emit("maze_edit_locked", {
        "username": username,
        "locked": True,
        "message": "已获取编辑锁"
    })


@socketio.on("maze_edit_unlock")
def on_maze_edit_unlock(data: dict):
    """释放编辑锁"""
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
        emit("maze_edit_locked", {
            "username": None,
            "locked": False,
            "message": "编辑锁已释放"
        })
        socketio.emit("maze_edit_locked", {
            "username": None,
            "locked": False,
            "message": f"{username} 释放了编辑锁"
        }, room=room_id)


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

    # 检查权限
    has_perm, err_msg = _check_edit_permission(room, username)
    if not has_perm:
        emit("error", {"msg": err_msg})
        return

    # 获取修改参数
    r1 = int(data.get("r1", -1))
    c1 = int(data.get("c1", -1))
    r2 = int(data.get("r2", -1))
    c2 = int(data.get("c2", -1))
    client_version = int(data.get("version", 0))

    # 验证参数
    if r1 < 0 or c1 < 0 or r2 < 0 or c2 < 0:
        emit("error", {"msg": "无效的坐标参数"})
        return

    # 检查版本冲突
    if client_version != 0 and client_version != room["edit_version"]:
        # 版本冲突，返回最新状态
        print(f"[MAZE_EDIT] 版本冲突! 客户端版本: {client_version}, 服务器版本: {room['edit_version']}")
        emit("maze_edit_conflict", {
            "maze": room["maze"],
            "version": room["edit_version"],
            "message": "迷宫已被其他玩家修改，请刷新后重试"
        })
        return

    # 应用修改
    success = _apply_maze_edit(room, r1, c1, r2, c2, username)

    if success:
        print(f"[MAZE_EDIT] 用户 {username} 打通墙壁 ({r1},{c1})-({r2},{c2}), 版本: {room['edit_version']}")

        # 广播修改给房间内所有玩家
        socketio.emit("maze_edit_applied", {
            "maze": room["maze"],
            "version": room["edit_version"],
            "r1": r1, "c1": c1,
            "r2": r2, "c2": c2,
            "editor": username
        }, room=room_id)

        # 同时更新编辑锁续期
        if room.get("edit_lock") == username:
            room["edit_lock_time"] = time.time()
    else:
        emit("error", {"msg": "无法打通墙壁，请检查坐标是否正确"})


@socketio.on("maze_sync")
def on_maze_sync(data: dict):
    """同步完整迷宫数据"""
    sid  = request.sid
    info = _online_users.get(sid)
    if not info:
        emit("error", {"msg": "请先登录"}); return

    room_id = info.get("room_id")
    room    = _rooms.get(room_id)
    if not room:
        emit("error", {"msg": "房间不存在"}); return

    if not room.get("maze"):
        emit("error", {"msg": "迷宫尚未生成"})
        return

    print(f"[MAZE_EDIT] 用户 {info['username']} 同步迷宫, 版本: {room.get('edit_version', 0)}")

    emit("maze_sync_response", {
        "maze": room["maze"],
        "version": room.get("edit_version", 0),
        "edit_history": room.get("maze_edits", [])[-10:],  # 最近10条记录
        "edit_lock": room.get("edit_lock"),
        "players": room["players"]
    })
