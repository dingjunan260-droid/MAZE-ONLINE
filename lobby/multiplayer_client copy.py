# lobby/multiplayer_client.py — Pygame 联机迷宫客户端
#
# 架构：
#   - 从网页大厅唤起 Pygame 窗口运行迷宫游戏
#   - 通过 Socket.IO 与服务器通信
#   - 复用单机版的渲染器、主题系统和音效
#   - 通关后自动上传成绩并关闭窗口返回大厅
import sys
import os
import time
import threading
import json

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame
from game.player import Player
from game.renderer import Renderer, HEADER_HEIGHT, FOOTER_HEIGHT, notif_queue
from game import sound, themes, achievements
from maze.generator import ALGORITHMS

try:
    import socketio
    SOCKETIO_AVAILABLE = True
except ImportError:
    SOCKETIO_AVAILABLE = False
    print("[警告] python-socketio 未安装，联机功能不可用")
    print("请运行: pip install python-socketio")

MAX_W, MAX_H = 1280, 820
PLAYING = "playing"
PAUSED  = "paused"
WIN     = "win"
LOSE    = "lose"
QUIT    = "quit"

MOVE_KEYS = {
    pygame.K_w: (-1, 0),  pygame.K_s: (1, 0),
    pygame.K_a: (0, -1),  pygame.K_d: (0, 1),
    pygame.K_UP: (-1, 0), pygame.K_DOWN: (1, 0),
    pygame.K_LEFT: (0, -1), pygame.K_RIGHT: (0, 1),
}


def calc_cell_size(rows: int, cols: int) -> int:
    area_h = MAX_H - HEADER_HEIGHT - FOOTER_HEIGHT
    cs = min(area_h // (2 * rows + 1), MAX_W // (2 * cols + 1), 36)
    return max(cs, 6)


class MazeProxy:
    def __init__(self, data: dict):
        self.data   = data
        self.rows   = data["rows"]
        self.cols   = data["cols"]
        self.grid   = data["grid"]
        self.start  = tuple(data["start"])
        self.end    = tuple(data["end"])

    def in_bounds(self, r: int, c: int) -> bool:
        return 0 <= r < self.rows and 0 <= c < self.cols

    def can_move(self, r: int, c: int, nr: int, nc: int) -> bool:
        wall_r = r + nr + 1
        wall_c = c + nc + 1
        return self.grid[wall_r][wall_c] == 0

    def grid_size(self):
        return len(self.grid), len(self.grid[0])


class MultiplayerClient:
    def __init__(self, server_url: str, username: str, room_id: str, room_config: dict):
        self.server_url       = server_url
        self.username         = username
        self.room_id          = room_id
        self.config           = room_config
        self.socket           = None
        self.running          = False
        self.game_state       = PLAYING
        self.result           = {"result": QUIT, "time": 0.0, "steps": 0}
        self.maze_data        = None
        self.players          = []
        self.player_positions = {}
        self.start_time       = 0.0
        self.paused_total     = 0.0
        self.pause_ts         = 0.0
        self.screen           = None
        self.renderer         = None
        self.player           = None
        self.clock            = None
        self.dark_mode        = "黑暗" in room_config.get("mode", "")
        self.time_limit       = room_config.get("time_limit")
        self.visited_cells    = set()
        self.maze_proxy       = None
        self._lobby_ready     = threading.Event()
        self._game_ready      = threading.Event()
        self._game_ended      = threading.Event()
        self._join_success    = False
        self._error_msg       = None

    def connect(self) -> bool:
        if not SOCKETIO_AVAILABLE:
            print("[错误] python-socketio 未安装，请运行: pip install python-socketio")
            return False
        try:
            self.socket = socketio.Client(logger=False, engineio_logger=False)
            self._setup_socket_events()
            print(f"[连接] 正在连接到 {self.server_url}")
            self.socket.connect(
                self.server_url,
                transports=["polling", "websocket"],
                wait_timeout=30,
                headers={"user-agent": "maze-client"},
            )

            print("[登录] 发送登录请求...")
            self.socket.emit("login", {
                "username": self.username,
                "room_id":  self.room_id,
            })

            # 等待服务端通过 login_response 事件回传结果（最多 30 秒）
            if not self._lobby_ready.wait(timeout=30):
                print("[错误] 登录超时 — 服务器 30 秒内无响应，请确认：")
                print("       1. start_lobby.py 正在运行")
                print("       2. 房间 ID 是否正确")
                print("       3. 用户名已在网页端注册")
                return False

            if not self._join_success:
                print(f"[错误] 登录失败: {self._error_msg or '未知错误'}")
                return False

            print("[连接成功] 已加入房间，等待房主开始游戏…")
            return True

        except ConnectionRefusedError:
            print("[错误] 无法连接到服务器 — 请确保 start_lobby.py 已启动")
            return False
        except Exception as e:
            print(f"[连接失败] {e}")
            return False

    def _setup_socket_events(self):
        @self.socket.on("connect")
        def on_connect():
            print("[Socket] 已连接")

        @self.socket.on("disconnect")
        def on_disconnect():
            print("[Socket] 已断开")
            self._lobby_ready.set()
            self._game_ready.set()
            self.running = False

        @self.socket.on("error")
        def on_error(data):
            self._error_msg = data.get("msg", "未知错误")
            print(f"[服务器错误] {self._error_msg}")
            self._lobby_ready.set()
            self._game_ready.set()

        @self.socket.on("login_response")
        def on_login_response(data):
            """服务端回传登录结果（替代不可靠的 ack 机制）"""
            if data.get("success"):
                print(f"[登录成功] {data.get('message')}")
                self._join_success = True
            else:
                self._error_msg = data.get("error", "登录失败")
                print(f"[登录失败] {self._error_msg}")
            self._lobby_ready.set()

        @self.socket.on("game_start")
        def on_game_start(data):
            print("[游戏开始] 收到游戏开始信号")
            self.maze_data = data["maze"]
            self.players   = data.get("players", [])
            self._init_game()
            self._game_ready.set()

        @self.socket.on("game_state")
        def on_game_state(data):
            print("[恢复游戏状态] Late-join 玩家加入进行中的游戏")
            self.maze_data = data["maze"]
            self.players   = data.get("players", [])
            self.player_positions = data.get("player_positions", {})
            self._init_game()
            self._game_ready.set()

        @self.socket.on("joined_room")
        def on_joined_room(data):
            print(f"[已加入房间] {data.get('name', self.room_id)}")
            self._join_success = True

        @self.socket.on("game_update")
        def on_game_update(data):
            self.player_positions = data.get("player_positions", {})

        @self.socket.on("game_end")
        def on_game_end(data):
            print(f"[游戏结束] 获胜者: {data.get('winner')}")
            self.game_state = WIN
            self._game_ended.set()

        @self.socket.on("game_reset")
        def on_game_reset(data):
            print("[游戏重置]")
            self.maze_data  = None
            self.game_state = QUIT
            self.running   = False
            self._game_ready.set()

    def _init_game(self):
        pygame.init()
        sound.load_all()
        pygame.display.set_caption(
            f"联机迷宫 — {self.config.get('mode', '普通模式')}  "
            f"[{self.config.get('rows', 15)}×{self.config.get('cols', 15)}]"
        )

        rows = self.maze_data["rows"]
        cols = self.maze_data["cols"]
        cs   = calc_cell_size(rows, cols)
        sw   = (2 * cols + 1) * cs
        sh   = (2 * rows + 1) * cs + HEADER_HEIGHT + FOOTER_HEIGHT
        self.screen = pygame.display.set_mode((sw, sh))
        self.clock  = pygame.time.Clock()

        self.maze_proxy  = MazeProxy(self.maze_data)
        self.player      = Player(self.maze_proxy.start)
        self.renderer    = Renderer(self.screen, self.maze_proxy, cs)

        self.visited_cells = {self.maze_proxy.start}
        if self.username not in self.player_positions:
            self.player_positions[self.username] = list(self.maze_proxy.start)
        for p in self.players:
            if p != self.username and p not in self.player_positions:
                self.player_positions[p] = list(self.maze_proxy.start)

        self.game_state   = PLAYING
        self.start_time   = time.perf_counter()
        self.paused_total = 0.0
        self.pause_ts      = 0.0
        sound.play("start")

    def send_move(self, dr: int, dc: int):
        if self.socket and self.socket.connected:
            self.socket.emit("player_move", {"dr": dr, "dc": dc})

    def submit_score(self, time_sec: float, steps: int):
        if self.socket and self.socket.connected:
            self.socket.emit("submit_room_score", {
                "time_sec": time_sec,
                "steps":    steps,
            })
            self.socket.disconnect()

    def run(self) -> dict:
        print(f"[等待] 等待游戏开始（60秒超时）...")
        if not self._game_ready.wait(timeout=60):
            print("[错误] 等待游戏开始超时 - 请确保房主已点击开始游戏")
            return self.result

        if not self.maze_data:
            print("[错误] 未收到迷宫数据")
            return self.result

        self.running = True

        while self.running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False

                elif event.type == pygame.KEYDOWN:
                    key = event.key

                    if key == pygame.K_ESCAPE:
                        self.running = False

                    elif key == pygame.K_p:
                        if self.game_state == PLAYING:
                            self.game_state = PAUSED
                            self.pause_ts   = time.perf_counter()
                        elif self.game_state == PAUSED:
                            self.paused_total += time.perf_counter() - self.pause_ts
                            self.game_state   = PLAYING

                    elif key == pygame.K_t and self.game_state == PLAYING:
                        new_name = themes.next_theme()
                        notif_queue.push(f"主题切换: {new_name}")

                    elif key == pygame.K_r:
                        self.player.reset()
                        self.visited_cells = {self.maze_proxy.start}
                        self.game_state    = PLAYING
                        self.start_time    = time.perf_counter()
                        self.paused_total  = 0.0
                        self.pause_ts      = 0.0

                    elif self.game_state == PLAYING and key in MOVE_KEYS:
                        dr, dc = MOVE_KEYS[key]
                        if self.player.try_move(self.maze_proxy, dr, dc):
                            self.visited_cells.add(self.player.pos)
                            self.player_positions[self.username] = list(self.player.pos)
                            self.send_move(dr, dc)
                            sound.play("move")

                            if self.player.pos == self.maze_proxy.end:
                                elapsed = time.perf_counter() - self.start_time - self.paused_total
                                self.result = {
                                    "result":      "win",
                                    "time":        elapsed,
                                    "steps":       self.player.steps,
                                    "reset_used":  False,
                                    "rows":        self.maze_proxy.rows,
                                    "cols":        self.maze_proxy.cols,
                                    "dark_mode":   self.dark_mode,
                                    "time_limit":  self.time_limit,
                                    "algorithm":   self.config.get("algorithm", ""),
                                }
                                self.game_state = WIN
                                sound.play("win")
                                self.submit_score(elapsed, self.player.steps)
                                self.running = False
                        else:
                            sound.play("wall")

            if self.game_state == PLAYING:
                elapsed = time.perf_counter() - self.start_time - self.paused_total
                if self.time_limit and elapsed >= self.time_limit:
                    elapsed = self.time_limit
                    self.result = {
                        "result": "lose",
                        "time":   self.time_limit,
                        "steps":  self.player.steps,
                    }
                    self.game_state = LOSE
                    sound.play("lose")
            elif self.game_state == PAUSED:
                elapsed = self.pause_ts - self.start_time - self.paused_total
            else:
                elapsed = time.perf_counter() - self.start_time - self.paused_total

            self.screen.fill((10, 10, 10))
            self.renderer.draw_maze(
                self.player,
                dark_mode=self.dark_mode,
                visited_cells=self.visited_cells,
            )
            self.renderer.draw_header(
                elapsed,
                self.time_limit,
                self.config.get("mode", "普通模式"),
                paused=(self.game_state == PAUSED),
                theme_name=themes.get_name(),
            )
            self.renderer.draw_footer(self.player.steps)

            if self.game_state == WIN:
                self.renderer.draw_overlay(
                    "胜  利！",
                    f"用时 {self.result['time']:.2f} s    共 {self.result['steps']} 步",
                    (25, 150, 80, 190),
                    hint="按  ESC  返回大厅",
                )
            elif self.game_state == LOSE:
                self.renderer.draw_overlay(
                    "时  间  到！",
                    "超出时间限制，游戏结束",
                    (150, 25, 25, 190),
                    hint="按  ESC  返回大厅",
                )
            elif self.game_state == PAUSED:
                self.renderer.draw_overlay(
                    "已  暂  停",
                    "游戏已暂停",
                    (35, 35, 70, 175),
                    hint="按  P  继续          按  ESC  退出",
                )

            pygame.display.flip()
            self.clock.tick(60)

        if self.result["result"] == "win":
            newly = achievements.check_and_unlock(self.result)
            for key in newly:
                d = achievements.DEFS.get(key, {})
                notif_queue.push(f"成就解锁: {d.get('icon','')} {d.get('name','')}")
                sound.play("achievement")
            pygame.time.wait(2000)

        pygame.display.quit()
        pygame.quit()
        return self.result


def launch_multiplayer_game(server_url: str, username: str, room_id: str, room_config: dict):
    client = MultiplayerClient(server_url, username, room_id, room_config)
    if not client.connect():
        print("[错误] 无法连接到服务器")
        return None
    return client.run()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="联机迷宫客户端")
    parser.add_argument("--server",    default="http://127.0.0.1:5000", help="服务器地址")
    parser.add_argument("--username",  required=True, help="用户名")
    parser.add_argument("--room",      required=True, help="房间ID")
    parser.add_argument("--rows",      type=int, default=15, help="迷宫行数")
    parser.add_argument("--cols",      type=int, default=15, help="迷宫列数")
    parser.add_argument("--algorithm", default="DFS 深度优先搜索", help="生成算法")
    parser.add_argument("--mode",      default="普通模式", help="游戏模式")
    parser.add_argument("--time-limit", type=float, help="时间限制")
    args = parser.parse_args()

    config = {
        "rows":       args.rows,
        "cols":       args.cols,
        "algorithm":  args.algorithm,
        "mode":       args.mode,
        "time_limit": args.time_limit,
    }
    launch_multiplayer_game(args.server, args.username, args.room, config)