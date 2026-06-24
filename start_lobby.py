from __future__ import annotations

import argparse

from lobby.server import run


def main() -> None:
    parser = argparse.ArgumentParser(description="迷宫游戏大厅服务器")
    parser.add_argument(
        "--host",
        default="0.0.0.0",
        help="监听地址，默认 0.0.0.0，允许局域网访问",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=5000,
        help="监听端口，默认 5000",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="开启 Flask 调试模式",
    )
    args = parser.parse_args()

    print("\n依赖检查：Flask Flask-SocketIO")
    print("如缺少依赖，请先执行：pip install -r requirements.txt")
    print(f"启动地址：http://127.0.0.1:{args.port}\n")
    run(host=args.host, port=args.port, debug=args.debug)


if __name__ == "__main__":
    main()
