from flask import Flask
from flask_socketio import SocketIO, join_room

app = Flask(__name__)
socketio = SocketIO(app, cors_allowed_origins="*", allowEIO3=True, async_mode="threading")

# 只处理登录事件
@socketio.on("login")
def handle_login(data):
    username = data.get('username')
    room_id = data.get('room_id')
    print(f"✅ 收到登录：{username} 加入房间 {room_id}")
    join_room(room_id)
    return {'success': True, 'msg': '登录成功！'}

# 启动服务器
if __name__ == '__main__':
    print("🚀 极简服务器启动：http://127.0.0.1:5000")
    socketio.run(app, host='127.0.0.1', port=5000, debug=True)