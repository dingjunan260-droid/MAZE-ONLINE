#!/usr/bin/env python3
"""
联机迷宫功能测试脚本
用于验证多人联机迷宫系统的核心功能
"""

import socketio
import time
import sys

# 创建Socket.IO客户端
sio = socketio.Client(logger=True, engineio_logger=True)

@sio.event
def connect():
    print("✅ 成功连接到服务器")

@sio.event
def connect_error(data):
    print(f"❌ 连接失败: {data}")

@sio.event
def disconnect():
    print("❌ 与服务器断开连接")

@sio.event
def user_list(data):
    print(f"👥 在线用户列表: {data}")

@sio.event
def room_list(data):
    print(f"🏠 房间列表: {data}")

@sio.event
def leaderboard_update(data):
    print(f"🏆 排行榜更新: {data[:3] if len(data) > 3 else data}")

@sio.event
def joined_room(data):
    print(f"✅ 已加入房间: {data['name']}")
    print(f"   房间ID: {data['id']}")
    print(f"   房主: {data['host']}")
    print(f"   配置: {data['config']}")

@sio.event
def room_update(data):
    print(f"🔄 房间更新: {data['name']}, 状态: {data['status']}, 玩家: {data['players']}")

@sio.event
def game_start(data):
    print(f"🎮 游戏开始!")
    print(f"   迷宫尺寸: {len(data['maze']['grid'])}x{len(data['maze']['grid'][0])}")
    print(f"   模式: {data['config']['mode']}")
    print(f"   算法: {data['config']['algorithm']}")
    print(f"   动态元素: {data['config'].get('dynamic', 'none')}")
    print(f"   障碍物: {len(data.get('obstacles', []))}")
    print(f"   计时墙: {len(data.get('timer_walls', []))}")

@sio.event
def game_update(data):
    if data.get('player_positions'):
        print(f"📍 玩家位置更新: {len(data['player_positions'])} 名玩家")
    if data.get('obstacles'):
        print(f"🚧 障碍物更新: {len(data['obstacles'])} 个")
    if data.get('timer_walls'):
        print(f"⏱️ 计时墙更新: {len(data['timer_walls'])} 面")

@sio.event
def game_end(data):
    print(f"🏁 游戏结束!")
    print(f"   获胜者: {data.get('winner', '未知')}")
    if data.get('scores'):
        print(f"   成绩: {data['scores'][:3]}")

@sio.event
def error(data):
    print(f"❌ 错误: {data['msg']}")

@sio.event
def chat_msg(data):
    print(f"💬 聊天: {data['user']}: {data['msg']}")


def test_connection():
    """测试基本连接"""
    print("\n=== 测试1: 基本连接 ===")
    try:
        sio.connect('http://127.0.0.1:5000', transports=['polling'], wait_timeout=10)
        print("✅ 连接成功")
        return True
    except Exception as e:
        print(f"❌ 连接失败: {e}")
        return False


def test_lobby_join():
    """测试加入大厅"""
    print("\n=== 测试2: 加入大厅 ===")
    try:
        sio.emit('join_lobby', {'token': 'test_user_1'})
        time.sleep(1)
        print("✅ 已发送加入大厅请求")
    except Exception as e:
        print(f"❌ 加入大厅失败: {e}")


def test_create_room():
    """测试创建房间"""
    print("\n=== 测试3: 创建房间 ===")
    try:
        # 测试不同配置的房间
        configs = [
            {"name": "测试房间1-普通模式", "rows": 15, "cols": 15, "algorithm": "DFS 深度优先搜索", "mode": "普通模式", "dynamic": "none"},
            {"name": "测试房间2-黑暗模式", "rows": 15, "cols": 15, "algorithm": "随机 Prim 算法", "mode": "黑暗模式", "dynamic": "none"},
            {"name": "测试房间3-动态迷宫", "rows": 15, "cols": 15, "algorithm": "递归分割算法", "mode": "动态迷宫", "dynamic": "obstacle"},
        ]

        config = configs[0]  # 先测试第一个
        print(f"创建房间: {config['name']}")
        sio.emit('create_room', config)
        time.sleep(2)
        print("✅ 已发送创建房间请求")
    except Exception as e:
        print(f"❌ 创建房间失败: {e}")


def test_start_game():
    """测试开始游戏"""
    print("\n=== 测试4: 开始游戏 ===")
    try:
        sio.emit('start_game', {})
        time.sleep(2)
        print("✅ 已发送开始游戏请求")
    except Exception as e:
        print(f"❌ 开始游戏失败: {e}")


def main():
    print("=" * 60)
    print("联机迷宫功能测试")
    print("=" * 60)

    # 测试连接
    if not test_connection():
        print("\n❌ 无法连接到服务器，测试终止")
        return

    time.sleep(1)

    # 测试加入大厅
    test_lobby_join()
    time.sleep(1)

    # 测试创建房间
    test_create_room()
    time.sleep(2)

    # 测试开始游戏
    test_start_game()
    time.sleep(2)

    # 保持连接一段时间观察结果
    print("\n⏳ 等待服务器响应...")
    time.sleep(5)

    # 断开连接
    print("\n测试完成，断开连接")
    sio.disconnect()


if __name__ == "__main__":
    main()
