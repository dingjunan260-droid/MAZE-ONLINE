from flask import Flask
from flask_socketio import SocketIO, join_room, emit

app = Flask(__name__)
app.config['SECRET_KEY'] = 'maze_clean'

# 关键配置：解决所有协议/序列化问题
socketio = SocketIO(
    app,
    cors_allowed_origins="*",
    allowEIO3=True,
    async_mode="threading",
    ping_interval=10,
    ping_timeout=30
)

# 极简房间存储，无datetime，无复杂对象
rooms = {}  # 格式：{room_id: {"users": []}}

# 客户端登录处理（完全无校验，无序列化风险）
@socketio.on('login')
def handle_login(data):
    username = data.get('username', '游客')
    room_id = data.get('room_id', 'default_room')

    # 初始化房间
    if room_id not in rooms:
        rooms[room_id] = {"users": []}
    
    # 添加用户到房间
    if username not in rooms[room_id]["users"]:
        rooms[room_id]["users"].append(username)
    
    # 加入房间
    join_room(room_id)

    # 发送成功响应（直接emit，客户端作为发送者会自动收到）
    emit('login_response', {
        "success": True,
        "message": "登录成功！",
        "room_id": room_id,
        "username": username
    })

    # 广播房间内用户加入（其他客户端也会收到）
    emit('user_join', {
        "username": username,
        "room_id": room_id
    }, room=room_id, include_self=False)

    print(f"✅ 用户 {username} 成功加入房间 {room_id} | 当前用户：{rooms[room_id]['users']}")

# 启动服务器
if __name__ == '__main__':
    print("🚀 无坑版迷宫服务器启动！地址：http://127.0.0.1:5000")
    socketio.run(app, host='0.0.0.0', port=5000, debug=True)