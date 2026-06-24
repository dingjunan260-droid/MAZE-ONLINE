import socketio
import sys
import argparse

# 解析命令行参数
parser = argparse.ArgumentParser()
parser.add_argument('--server', default='http://127.0.0.1:5000')
parser.add_argument('--username', default='玩家1')
parser.add_argument('--room', default='test_room')
args = parser.parse_args()

# 强制用轮询传输，避开所有依赖问题
sio = socketio.Client(transports=['polling'], logger=False, engineio_logger=False)

# 连接成功回调
@sio.on('connect')
def on_connect():
    print(f"🔌 已连接到服务器：{args.server}")
    # 发送登录请求
    sio.emit('login', {
        'username': args.username,
        'room_id': args.room
    })

# 登录响应回调（关键！和新服务端格式匹配）
@sio.on('login_response')
def on_login_response(data):
    if data['success']:
        print(f"\n🎉 {data['message']}")
        print(f"🏠 房间ID：{data['room_id']}")
        print(f"👤 当前用户：{args.username}")
        print("\n📢 登录成功！现在可以开始游戏了！")
    else:
        print(f"❌ 登录失败：{data.get('error', '未知错误')}")
        sio.disconnect()
        sys.exit(1)

# 其他用户加入回调
@sio.on('user_join')
def on_user_join(data):
    print(f"\n👥 {data['username']} 加入了房间 {data['room_id']}")

# 断开连接回调
@sio.on('disconnect')
def on_disconnect():
    print("\n🔌 与服务器断开连接")
    sys.exit(0)

# 主程序
if __name__ == '__main__':
    try:
        # 连接服务器
        sio.connect(args.server, wait_timeout=30)
        # 保持连接，等待事件
        sio.wait()
    except Exception as e:
        print(f"\n❌ 连接失败：{e}")
        print("⚠️  请确认：1.服务端已启动 2.地址正确 3.网络正常")
        sys.exit(1)