"""最小诊断：直接测试 can_move 参数数量"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

# 直接测迷宫
from maze.maze import Maze
from maze.generator import generate_dfs

print("=== can_move 参数测试 ===")
maze = generate_dfs(5, 5)

# 测试正确的调用方式
r, c = 0, 0
print(f"当前位置: ({r},{c})")

# 正确的调用
result1 = maze.can_move(r, c, r+1, c)
print(f"正确调用 maze.can_move({r},{c},{r+1},{c}) = {result1}")

# 错误的调用（多传一个参数）
try:
    result2 = maze.can_move(maze, r, c, r+1, c)
    print(f"错误调用 maze.can_move(maze,{r},{c},{r+1},{c}) = {result2}")
except TypeError as e:
    print(f"错误调用导致 TypeError: {e}")
