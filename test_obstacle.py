"""诊断脚本：测试 MovingObstacle 是否能正常移动"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '代码'))

from maze.maze import Maze
from maze.generator import generate_dfs
from game.obstacle import MovingObstacle, create_obstacles
import time

print("=== 迷宫生成 ===")
maze = generate_dfs(10, 10)
print(f"迷宫尺寸: {maze.rows}×{maze.cols}")
print(f"起点: {maze.start}, 终点: {maze.end}")

print("\n=== 测试 create_obstacles ===")
obstacles = create_obstacles(maze, count=2, speed=2.0)
print(f"创建了 {len(obstacles)} 个障碍物")
for i, obs in enumerate(obstacles):
    print(f"  障碍物 {i}: 位置={obs.pos}, speed=2.0 (interval={obs._interval}s)")

print("\n=== 测试移动（模拟10帧）===")
for frame in range(10):
    t0 = time.perf_counter()
    moved = obstacles[0].update()
    elapsed = time.perf_counter() - t0
    pos_after = obstacles[0].pos
    print(f"  帧{frame}: moved={moved}, pos={pos_after}, elapsed={elapsed*1000:.2f}ms")
    time.sleep(0.1)  # 模拟帧间隔

print("\n=== 验证 can_move 方法签名 ===")
import inspect
sig = inspect.signature(Maze.can_move)
print(f"Maze.can_move 签名: {sig}")
print(f"参数数量: {len(sig.parameters)} (self不算)")

# 手动测试 can_move 调用
r, c = obstacles[0].row, obstacles[0].col
print(f"\n当前障碍物位置: ({r}, {c})")
print(f"测试 can_move({r}, {c}, {r+1}, {c}): {maze.can_move(r, c, r+1, c)}")
print(f"测试 can_move({r}, {c}, {r}, {c+1}): {maze.can_move(r, c, r, c+1)}")

# 检查障碍物合法移动方向
print("\n=== 收集合法移动方向 ===")
valid_moves = []
for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
    nr, nc = r + dr, c + dc
    if maze.in_bounds(nr, nc):
        try:
            result = maze.can_move(r, c, nr, nc)
            print(f"  ({dr:+d},{dc:+d}): in_bounds=OK, can_move={result}")
            if result:
                valid_moves.append((nr, nc))
        except TypeError as e:
            print(f"  ({dr:+d},{dc:+d}): TypeError! {e}")
print(f"\n合法移动方向: {valid_moves}")
