import socketio

# 连接服务器
sio = socketio.Client(logger=True, engineio_logger=True)

# 连接成功回调
@sio.on('connect')
def on_connect():
    print("🔌 已连接到服务器！")
    # 发送登录请求
    result = sio.call('login', {'username': 'test', 'room_id': 'room1'}, timeout=30)
    print(f"📢 登录结果：{result}")

# 启动客户端
if __name__ == '__main__':
    try:
        sio.connect('http://127.0.0.1:5000', wait_timeout=30)
        sio.wait()
    except Exception as e:
        print(f"❌ 连接失败：{e}")