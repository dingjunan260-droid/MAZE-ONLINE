# lobby/launcher.py — 从网页唤起 Pygame 联机客户端的启动器
# 由 app.js 通过子进程调用
import sys
import os
import subprocess
import argparse

def main():
    parser = argparse.ArgumentParser(description="唤起 Pygame 联机迷宫客户端")
    parser.add_argument("--server", default="http://127.0.0.1:5000", help="服务器地址")
    parser.add_argument("--username", required=True, help="用户名")
    parser.add_argument("--room", required=True, help="房间ID")
    parser.add_argument("--rows", type=int, default=15, help="迷宫行数")
    parser.add_argument("--cols", type=int, default=15, help="迷宫列数")
    parser.add_argument("--algorithm", default="DFS 深度优先搜索", help="生成算法")
    parser.add_argument("--mode", default="普通模式", help="游戏模式")
    parser.add_argument("--time-limit", type=float, help="时间限制")
    args = parser.parse_args()

    script_dir = os.path.dirname(os.path.abspath(__file__))
    client_script = os.path.join(script_dir, "multiplayer_client.py")

    cmd = [
        sys.executable,
        client_script,
        "--server", args.server,
        "--username", args.username,
        "--room", args.room,
        "--rows", str(args.rows),
        "--cols", str(args.cols),
        "--algorithm", args.algorithm,
        "--mode", args.mode,
    ]

    if args.time_limit:
        cmd.extend(["--time-limit", str(args.time_limit)])

    try:
        subprocess.Popen(
            cmd,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        print("Pygame 客户端已启动")
    except Exception as e:
        print(f"启动失败: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()