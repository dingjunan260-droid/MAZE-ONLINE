import socketio
import sys

# 初始化Socket客户端（去掉所有版本敏感参数，适配老版本）
sio = socketio.Client()

# 连接成功回调
@sio.on('connect')
def on_connect():
    print("🔌 已连接到服务器！")
    # 发送登录请求（和服务端格式匹配）
    sio.emit('login', {
        'username': '玩家1',
        'room_id': 'test_room'
    })

# 登录响应回调（关键！和服务端格式完全匹配）
@sio.on('login_response')
def on_login_response(data):
    if data['success']:
        print(f"\n🎉 {data['message']}")
        print(f"🏠 房间ID：{data['room_id']}")
        print("✅ 登录成功！连接正常！")
    else:
        print(f"❌ 登录失败：{data.get('error', '未知错误')}")
        sio.disconnect()
        sys.exit(1)

# 断开连接回调
@sio.on('disconnect')
def on_disconnect():
    print("\n🔌 与服务器断开连接")
    sys.exit(0)

# 主程序
if __name__ == '__main__':
    try:
        # 直接连接，不指定传输方式，适配老版本
        sio.connect('http://127.0.0.1:5000')
        # 保持连接，等待事件
        sio.wait()
    except Exception as e:
        print(f"\n❌ 连接失败：{e}")
        print("⚠️  请确认服务端clean_server.py已启动！")
        sys.exit(1)