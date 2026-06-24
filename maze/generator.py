# maze/generator.py — 三种迷宫生成算法
# 本模块实现三种经典迷宫生成算法，均基于"扩展网格"迷宫表示法。
# 每种算法的注释均包含：算法思路、伪代码、数据结构说明、时空复杂度，
# 可直接用于实训报告的算法分析章节。
from __future__ import annotations   # 兼容 Python 3.9

import random
from .maze import Maze


# ══════════════════════════════════════════════════════════════
# 算法一：DFS 深度优先搜索（随机回溯法）
# ══════════════════════════════════════════════════════════════
#
# 【算法思路】
#   该算法本质上是对迷宫格子集合的深度优先遍历。
#   以起点为根，随机地向未访问的邻格延伸，当无法继续时回溯，
#   直到所有格子都被访问，生成一棵深度优先生成树（即迷宫通路）。
#
# 【伪代码】
#   初始化：visited[0][0] = True；栈 S ← [(0, 0)]
#   WHILE S 非空:
#       (r, c) ← S.top()                        // 查看栈顶，不弹出
#       将方向列表 D = [上,下,左,右] 随机打乱
#       found ← False
#       FOR (dr, dc) IN D:
#           (nr, nc) ← (r+dr, c+dc)
#           IF (nr,nc) 在范围内 AND NOT visited[nr][nc]:
#               打通 (r,c) 与 (nr,nc) 之间的墙壁
#               visited[nr][nc] ← True
#               S.push((nr, nc))                 // 深入
#               found ← True；BREAK
#       IF NOT found:
#           S.pop()                              // 回溯
#
# 【核心数据结构】
#   - 显式栈（list 模拟）：存储当前路径上的格子，支持回溯
#     · 使用显式栈而非 Python 递归，可避免大迷宫（如 50×50）
#       超出 Python 默认递归深度限制（sys.getrecursionlimit() = 1000）
#   - visited 二维数组：O(rows×cols) 空间，标记已访问状态
#
# 【时间复杂度】O(rows × cols)
#   每个格子最多入栈/出栈一次，每次操作 O(1)，共 rows×cols 个格子。
#
# 【空间复杂度】O(rows × cols)
#   visited 数组 + 栈的最大深度（最坏情况等于格子总数）。
#
# 【迷宫特点】
#   通道较长，分支少，主干明显，死胡同多；
#   生成的迷宫具有较高的"曲折性"，适合作为难度较高的关卡。

def generate_dfs(rows: int, cols: int) -> Maze:
    """DFS 随机回溯算法：生成深度优先遍历风格的迷宫"""
    maze = Maze(rows, cols)
    visited = [[False] * cols for _ in range(rows)]

    # 初始化：从左上角 (0,0) 出发
    stack = [(0, 0)]
    visited[0][0] = True
    maze.open_cell(0, 0)

    while stack:
        r, c = stack[-1]  # 查看栈顶（不弹出，保留回溯路径）

        # 随机打乱四个方向，保证每次生成的迷宫结构不同
        directions = [(-1, 0), (1, 0), (0, -1), (0, 1)]
        random.shuffle(directions)

        moved = False
        for dr, dc in directions:
            nr, nc = r + dr, c + dc
            # 找到一个未访问的合法邻格
            if maze.in_bounds(nr, nc) and not visited[nr][nc]:
                visited[nr][nc] = True
                maze.open_wall_between(r, c, nr, nc)  # 打通两格之间的墙
                stack.append((nr, nc))                 # 压栈：深入探索
                moved = True
                break  # 每步只走一格，下一轮继续从新栈顶出发

        if not moved:
            stack.pop()  # 当前格无未访问邻居，回溯到上一格

    return maze


# ══════════════════════════════════════════════════════════════
# 算法二：随机 Prim 算法
# ══════════════════════════════════════════════════════════════
#
# 【算法思路】
#   Prim 算法原本用于求图的最小生成树。
#   迷宫生成中，将其改造为"随机"版：
#     · 把每个格子看作图的节点，相邻格子之间存在一条边（对应可打通的墙）。
#     · 不断从"边界边集合"中随机选一条边，将其对应的新格子加入迷宫集合。
#     · 结果同样是一棵生成树（即保证迷宫全连通、无环）。
#
# 【伪代码】
#   初始化：in_maze[0][0] ← True；frontier ← 与 (0,0) 相邻的所有格子的边
#   WHILE frontier 非空:
#       随机选取边 e = (r1,c1) → (r2,c2)，并将其从 frontier 移除
#       IF in_maze[r2][c2]:
#           CONTINUE                              // 目标格已在迷宫中，该边无效
#       in_maze[r2][c2] ← True
#       打通 (r1,c1) 与 (r2,c2) 之间的墙壁
#       将 (r2,c2) 的所有通向迷宫外格子的边加入 frontier
#
# 【核心数据结构】
#   - frontier 列表（候选边集合）：存储所有"一端在迷宫内，一端在迷宫外"的边
#     · 使用 swap-and-pop 技巧实现 O(1) 随机删除：
#       将被选中的边与末尾元素交换，再 pop() 末尾 → 避免 O(n) 移位
#   - in_maze 二维布尔数组：标记每个格子是否已加入迷宫
#
# 【时间复杂度】O(rows × cols)
#   每个格子最多被加入 frontier 4 次（四个方向各一次）；
#   随机选取操作 O(1)（swap-and-pop），总体线性。
#
# 【空间复杂度】O(rows × cols)
#   in_maze 数组 + frontier 最大长度约为 O(rows + cols) ~ O(rows×cols)。
#
# 【迷宫特点】
#   分支多且均匀分布，整体呈"树枝状"，无明显主干；
#   死胡同数量适中，难度均衡；适合作为标准关卡使用。

def generate_prim(rows: int, cols: int) -> Maze:
    """随机 Prim 算法：生成最小生成树风格的迷宫"""
    maze = Maze(rows, cols)
    in_maze = [[False] * cols for _ in range(rows)]

    # 初始化：将起点加入迷宫
    in_maze[0][0] = True
    maze.open_cell(0, 0)

    # frontier：候选边列表，元素为 (来源格子r1,c1, 目标格子r2,c2)
    frontier: list[tuple[int, int, int, int]] = []

    def _add_frontiers(r: int, c: int) -> None:
        """将格子 (r,c) 的所有通向迷宫外格子的边加入候选列表"""
        for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            nr, nc = r + dr, c + dc
            if maze.in_bounds(nr, nc) and not in_maze[nr][nc]:
                frontier.append((r, c, nr, nc))

    _add_frontiers(0, 0)

    while frontier:
        # swap-and-pop：O(1) 随机移除一条边（等价于 random.choice + remove，但更快）
        idx = random.randrange(len(frontier))
        r1, c1, r2, c2 = frontier[idx]
        frontier[idx] = frontier[-1]  # 用末尾元素覆盖被选中的元素
        frontier.pop()                # 弹出末尾（原被选中的位置）

        if in_maze[r2][c2]:
            continue  # 目标格已被其他路径加入，此边已失效，跳过

        # 将目标格加入迷宫并打通墙壁
        in_maze[r2][c2] = True
        maze.open_wall_between(r1, c1, r2, c2)
        _add_frontiers(r2, c2)  # 继续扩展边界

    return maze


# ══════════════════════════════════════════════════════════════
# 算法三：递归分割算法
# ══════════════════════════════════════════════════════════════
#
# 【算法思路】
#   与前两种算法"从无到有打通墙壁"的思路相反，
#   递归分割算法从"全部连通"的空间出发，逐步"加墙"来划分区域：
#     1. 初始：所有格子和内部通道全部打开（完全连通图）
#     2. 用一道随机横墙或纵墙将当前区域一分为二，墙上留一个随机缺口保持连通
#     3. 对两个子区域分别重复步骤 2，直到区域小于 2×2 无法再分
#
# 【伪代码】
#   初始化：打开所有格子和内部通道
#   栈 S ← [(0, 0, rows, cols)]               // 初始区域：完整迷宫
#   WHILE S 非空:
#       (r, c, h, w) ← S.pop()
#       IF h < 2 OR w < 2: CONTINUE           // 太小，不再分割
#       根据长宽比选方向：h > w → 横向，w > h → 纵向，相等 → 随机
#       IF 横向分割:
#           wall_row ← random(0, h-2)         // 选定墙的行位置
#           passage_col ← random(0, w-1)      // 选定缺口的列位置
#           在该行封闭所有列（缺口列除外）
#           S.push((r, c, wall_row+1, w))     // 上半区域
#           S.push((r+wall_row+1, c, h-wall_row-1, w))  // 下半区域
#       ELSE 纵向分割:
#           wall_col ← random(0, w-2)
#           passage_row ← random(0, h-1)
#           在该列封闭所有行（缺口行除外）
#           S.push 左右两个子区域
#
# 【核心数据结构】
#   - 显式栈（list 模拟）：存储待分割的子区域 (r, c, h, w)
#     · 将递归调用转化为迭代，避免深分割时的栈溢出
#     · 最大深度 O(log(rows) + log(cols))（每次分割面积减半）
#
# 【时间复杂度】O(rows × cols)
#   每个格子最多被"封墙"操作访问一次，总操作量 O(rows×cols)。
#
# 【空间复杂度】O(log(rows × cols))
#   显式栈的深度为分割层数，最大 O(log N)，远优于 DFS/Prim 的 O(N)。
#
# 【迷宫特点】
#   具有明显的直线段墙壁，视觉上结构规整；
#   长通道较多，转弯处集中，适合演示"分治"算法思想。

def generate_recursive_division(rows: int, cols: int) -> Maze:
    """递归分割算法：生成分治风格的迷宫"""
    maze = Maze(rows, cols)

    # ── 步骤 1：打开所有格子和所有内部通道（构成完全连通的空间）────────
    for r in range(rows):
        for c in range(cols):
            maze.grid[2 * r + 1][2 * c + 1] = 0          # 打开格子本身

    for r in range(rows - 1):                              # 打开行间通道
        for c in range(cols):
            maze.grid[2 * r + 2][2 * c + 1] = 0

    for r in range(rows):                                  # 打开列间通道
        for c in range(cols - 1):
            maze.grid[2 * r + 1][2 * c + 2] = 0

    # ── 步骤 2-4：迭代分割（显式栈模拟递归）────────────────────────────
    # 栈元素：(区域左上角格子行 r, 列 c, 高度 h, 宽度 w)
    stack = [(0, 0, rows, cols)]

    while stack:
        r, c, h, w = stack.pop()

        if h < 2 or w < 2:
            continue  # 区域过小，无法再分割

        # 根据长宽比决定分割方向（长边优先，减少过细的分割）
        if h > w:
            horizontal = True
        elif w > h:
            horizontal = False
        else:
            horizontal = random.choice([True, False])

        if horizontal:
            # 横向分割：在 r+wall_row 与 r+wall_row+1 行之间画一条横墙
            wall_row     = random.randint(0, h - 2)       # 墙的位置（格子行号）
            passage_col  = random.randint(0, w - 1)       # 缺口的列位置

            # 网格中，该横墙对应的行号为 2*(r+wall_row)+2
            grid_wall_row = 2 * (r + wall_row) + 2

            for dc in range(w):                            # 封闭整行，保留缺口
                if dc != passage_col:
                    maze.grid[grid_wall_row][2 * (c + dc) + 1] = 1

            stack.append((r,              c, wall_row + 1,         w))  # 上半区域
            stack.append((r + wall_row + 1, c, h - wall_row - 1,   w))  # 下半区域

        else:
            # 纵向分割：在 c+wall_col 与 c+wall_col+1 列之间画一条纵墙
            wall_col     = random.randint(0, w - 2)
            passage_row  = random.randint(0, h - 1)

            grid_wall_col = 2 * (c + wall_col) + 2

            for dr in range(h):
                if dr != passage_row:
                    maze.grid[2 * (r + dr) + 1][grid_wall_col] = 1

            stack.append((r, c,              h, wall_col + 1))          # 左半区域
            stack.append((r, c + wall_col + 1, h, w - wall_col - 1))   # 右半区域

    return maze


# ══════════════════════════════════════════════════════════════
# 三种算法对比（可直接引用到实训报告）
# ══════════════════════════════════════════════════════════════
#
# ┌──────────────┬────────────┬────────────┬────────────────────────┐
# │   算法       │ 时间复杂度 │ 空间复杂度 │ 迷宫风格               │
# ├──────────────┼────────────┼────────────┼────────────────────────┤
# │ DFS 回溯     │ O(N)       │ O(N)       │ 长通道、少分支、难度高 │
# │ 随机 Prim    │ O(N)       │ O(N)       │ 短通道、多分支、均衡   │
# │ 递归分割     │ O(N)       │ O(log N)   │ 直线墙、结构感、易读   │
# └──────────────┴────────────┴────────────┴────────────────────────┘
#   N = rows × cols（迷宫格子总数）
#
# 注：三种算法均保证生成的迷宫全连通（任意两点间有且仅有一条路径），
#     即生成结果是以格子为节点的随机生成树（Spanning Tree）。

# ══════════════════════════════════════════════════════════════
# 复杂度调节：额外通道（增加环路，减少死胡同）
# ══════════════════════════════════════════════════════════════

def _add_extra_passages(maze: Maze, rows: int, cols: int, count: int) -> None:
    """随机打通 count 条额外内墙，在完美迷宫基础上增加环路。

    count 越大，死胡同越少、路径分支越多、迷宫越容易。
    count=0 时迷宫保持完美树形结构（只有唯一通路）。
    """
    if count <= 0:
        return
    candidates: list[tuple[int, int]] = []
    for r in range(rows):
        for c in range(cols):
            for dr, dc in ((0, 1), (1, 0)):   # 只看右/下，避免重复
                nr, nc = r + dr, c + dc
                if 0 <= nr < rows and 0 <= nc < cols:
                    wr = 2 * r + 1 + dr   # 两格间的墙的网格坐标
                    wc = 2 * c + 1 + dc
                    if maze.grid[wr][wc] == 1:
                        candidates.append((wr, wc))
    random.shuffle(candidates)
    for wr, wc in candidates[:min(count, len(candidates))]:
        maze.grid[wr][wc] = 0


# 算法注册表：供主菜单选择使用
ALGORITHMS: dict[str, tuple[str, object]] = {
    "1": ("DFS 深度优先搜索", generate_dfs),
    "2": ("随机 Prim 算法",   generate_prim),
    "3": ("递归分割算法",     generate_recursive_division),
}
