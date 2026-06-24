# MazeOnline 长期开发路线图

> 基于代码库现状 v2026-06-22 更新。Phase 1 已完成，后续阶段按顺序逐个规划与实施。

---

## 当前总览

| 阶段 | 主题 | 状态 |
|---|---|---|
| Phase 1 | 修复 Bug 与回归基线 | **已完成** |
| Phase 2 | 大厅颜色与主题系统 | **已完成（代码层面，视觉待人工确认）** |
| Phase 3 | 大厅视觉重构与互动庭院原型 | **已完成** |
| Phase 4 | AI 对战模式 | **已完成** |
| Phase 5 | 统一玩家、皮肤、道具、成就和存档数据 | **加固与验收中（P5-A～F 已实现）** |
| Phase 6 | Three.js 幻境迷宫 | 待 Phase 5 加固验收后启动 |
| Phase 7 | GitHub 发布与部署 | 待规划 |
| Phase 8（可选） | 智能 AI 扩展 | 待规划 |

---

## Phase 1：修复现有 Bug 与建立回归基线

**目标：** 在不引入新功能的前提下，修复已知的运行时问题，确保基础流程稳定可测试。

### P1-A：动态迷宫、Timer Wall、房间生命周期稳定性

**文件：** `lobby/server.py`

> **计时方案修正：** Timer Wall 周期使用 `time.monotonic()`，不依赖固定帧数。
> `time.monotonic()` 测量自某个未指定起点的单调时钟，不受系统时间调整影响，比 `time.time()` 更可靠。

**改动 1 — Timer Wall 切换计时器不稳定（line 793-795）**

现有代码使用 `int(time.time()) % 5 == 0` 判定，仅在秒数为 5 的倍数时触发一次脉冲，两次命中间隔不严格等于 5 秒。

修复：使用 `time.monotonic()` 记录上次切换时间，每 5 秒触发一次 `_toggle_timer_walls(room)`：

```python
_last_toggle = time.monotonic()  # 在动态线程开头初始化
while not stop_event.is_set():
    # ...
    now = time.monotonic()
    if now - _last_toggle >= 5.0:
        _toggle_timer_walls(room)
        _last_toggle = now
```

**改动 2 — `on_reset_game` 重复字段赋值（line 1377-1387）**

以下 4 行被写了两次（完全重复）：`maze_edits`、`edit_lock`、`edit_lock_time`、`edit_version`、`last_editor`。

修复：删除重复行，只保留一组赋值。

**改动 3 — `_toggle_timer_walls` 三元表达式写法异常（line 878-880）**

```python
socketio.emit("timer_walls_state", {...}) if "id" in room else None
```

`else None` 没有意义。修复为显式 `if` 判断。

**改动 4 — `on_solo_start` 缺少 `timer_walls_visible` 初始化（line 1688 附近）**

`solo_start` 路径没有初始化 `timer_walls_visible`，而 `on_start_game` 路径有。补充一行初始化。

**改动 5 — Timer Wall 不会永久修改 maze.grid（已确认无需修改）**

经逐行核对 `_init_timer_walls`（line 721）和 `_timer_wall_cells`（line 742），Timer Wall 仅读写 `timer_walls_visible` 布尔值，不触碰 `maze["grid"]`。此 bug 不存在，无需修复。

**提交信息：** `fix(server): stabilize timer wall toggle with monotonic clock and clean up duplicate field assignments`

---

### P1-B：重复 DOM ID、无效按钮和明确前端错误

**文件：** `lobby/templates/index.html`、`lobby/static/app.js`

**改动 — 重复 ID `#lobby-sidebar-toggle`**

- 大厅 header 内有 `id="lobby-sidebar-toggle"`（line ~58）
- 大厅侧栏内也有同名 ID（line ~167）
- `app.js:1241` 用 `getElementById` 只能取到第一个，第二个按钮的 JS 无法正确切换文字

修复：保留 header 中的 ID，将侧栏中的改为 `id="lobby-sidebar-toggle-panel"`，同步更新 `app.js` 中的引用。

**不涉及：** 页面布局、视觉样式、其他按钮功能。

**提交信息：** `fix(html): resolve duplicate id="lobby-sidebar-toggle" in lobby panel`

---

### P1-C：最小回归测试

**不写代码。** 按顺序执行以下 9 个测试用例，全部通过后 Phase 1 完成：

| # | 测试项 | 验证内容 |
|---|---|---|
| T1 | Timer Wall 切换频率 | dynamic=timer 房间，观察切换间隔约 5 秒且稳定 |
| T2 | `on_reset_game` 正常重置 | 房主开始后重置，无 Python 异常 |
| T3 | `on_disconnect` 线程清理 | 最后一人离房后动态线程停止，房间从列表消失 |
| T4 | `on_solo_start` 计时墙 | 单人快玩选 timer 模式，计时墙正常显示和切换 |
| T5 | 侧栏切换按钮 | header 和侧栏内的两个按钮文字正确切换 |
| T6 | 单人快玩完整流程 | 登录→单人快玩→跑迷宫→到达终点→成绩，无报错 |
| T7 | 多人房间完整流程 | 创建→加入→开始→移动→到达终点，状态同步正常 |
| T8 | JS 语法检查 | `node --check lobby/static/app.js` 输出 OK |
| T9 | Python 语法检查 | `python -m py_compile lobby/server.py` 无输出（成功） |

### Phase 1 完成记录（2026-06-22）

- **P1-D1：** 为键盘事件统一增加 `e.key` 防御性处理。
- **P1-D2：** 多人结算区分真实胜利者与未通关玩家；奖励、成就与成绩仅授予胜利者，并增加重复结算保护。
- **P1-D3：** 闪烁靴采用服务器权威移动协议；联机位置、拾取、步数和终点由服务端确认并同步，拒绝时客户端回滚使用状态。
- **P1-D4：** 目标房间验证通过后才离开旧房间，支持普通房间与存档房间双向切换，并修复房主转移和空房清理。
- **尺寸与缩放：** 明确房间配置使用逻辑格尺寸；游戏标题显示实际行列，Canvas 支持 35%–250% 连续缩放。

最终回归结果：Timer Wall 真实周期、暂停恢复、重置、动态线程清理、单人完整通关、多人位置与结算、房间切换、普通/闪烁终点、道具拾取、JavaScript/Python 语法检查均通过。动态房间最后一名玩家离开后持续观察 10 秒，房间与后台线程均未恢复。

---

## Phase 2：大厅颜色与主题系统

**当前状态：** P2-A～P2-C 已实现并通过静态、语法、主题契约与对比度检查；等待六套主题的人工视觉确认后再标记完成并创建 `phase2-complete`。

**目标：** 将大厅 Web 前端从硬编码颜色值迁移到 CSS 变量设计系统，提供多套预设主题并支持切换与本地保存。

### 核心原则

- **不改动现有 DOM 结构和功能逻辑**
- **不引入任何新页面或新交互**
- **不修改 `app.js` 中的游戏渲染逻辑**（游戏内 Canvas 颜色由 JS 控制，不受 CSS 变量影响）
- CSS 变量仅作用于 HTML 面板（大厅、房间、设置等）

### 设计系统（CSS Variables）

在 `style.css` 顶部建立变量集：

```css
:root {
  /* 颜色通道 */
  --bg-primary: #...;
  --bg-secondary: #...;
  --bg-surface: #...;
  --border: #...;
  --text-primary: #...;
  --text-secondary: #...;
  --text-muted: #...;
  --accent: #...;
  --accent-hover: #...;
  --success: #...;
  --danger: #...;
  --warning: #...;

  /* 圆角 / 间距 / 阴影 */
  --radius-sm: ...;
  --radius-md: ...;
  --shadow: ...;

  /* 过渡 */
  --transition: all 0.2s ease;
}
```

所有 `.panel`、`.btn`、`.modal`、`.input` 等均改用变量引用，不再写死颜色值。

### 预设主题

| 主题名 | 定位 | 色系方向 |
|---|---|---|
| **经典** | 默认深空科幻 | 蓝黑，亮蓝点缀 |
| **黎明花园** dawn-garden | 清新暖色 | 淡粉/米白/翠绿 |
| **黄昏小镇** sunset-town | 温馨橙色系 | 橙/棕/深紫 |
| **森林遗迹** forest-ruins | 自然探险 | 深绿/土棕/苔藓绿 |
| **星光** starlight | 夜游浪漫 | 深蓝/银白/淡紫 |
| **雪境** snow-minimal | 极简冷淡 | 纯白/浅灰/冰蓝 |

每个主题定义为一个 CSS 类（如 `.theme-dawn-garden`），覆盖根变量集。

### 主题切换与持久化

- 在现有设置面板中增加主题选择 UI（网格或下拉）
- `app.js` 已有 `THEMES` 数组和 `cycleTheme()` 函数——Phase 2 复用这套 UI，仅扩展主题数量
- 选中的主题名存入 `localStorage`（键：`mazeTheme`）
- 页面加载时从 `localStorage` 读取并应用对应类名到 `<body>`

### 限制

- 不做暗色/亮色模式切换（与现有 Canvas 渲染逻辑分离）
- 不做自定义颜色编辑器（Phase 3 如有需要再扩展）
- 不修改房间游戏面板内的 Canvas 颜色（由 `game/renderer.py` 和 `app.js` 的 Canvas 渲染逻辑控制）

### 主要修改文件

- `lobby/static/style.css` — 建立变量系统，应用到所有选择器
- `lobby/templates/index.html` — 设置面板内增加主题选择 UI
- `lobby/static/app.js` — 扩展 `THEMES` 数组，添加主题持久化读取

### 风险与回滚

- **风险：** 修改 CSS 变量可能意外影响未测试过的角落元素（如聊天气泡、成就通知）
- **回滚：** CSS 修改量大但结构清晰，提交时保留完整 CSS 快照，单次提交可整体回滚
- **测试：** 逐主题截图，对比与经典主题的差异是否在预期内

---

## Phase 3：大厅视觉重构与互动庭院原型

**目标：** 优化大厅信息层级与视觉细节，同时将等待房间升级为轻量互动空间（不照搬 QQ 农场）。

### 大厅视觉重构

**不新增页面。** 优化现有元素的视觉层次和间距：

- 房间列表卡片：增加模式图标、动态元素标识、人数徽章
- 在线用户列表：优化头像和状态显示
- 排行榜：改进筛选交互（按模式筛选）
- 整体布局：对齐、间距、字体大小优化

### 等待房间升级：Maze Garden Lobby（第一版）

**核心原则：** 等待时不无聊，但不能喧宾夺主。

**第一版仅包含以下轻量互动：**

1. **场景显示** — Room View 已重构为分层的“开放式小屋 + 中央花园广场 + 篱笆迷宫入口”，不再使用旧版 60/40 室内外色块切割
2. **玩家头像** — 房间内玩家使用稳定语义站位，同一房间刷新时不随机跳位；房主、当前玩家与表情气泡保持清晰关联
3. **星光收集** — 场景中央提供实体可领取星光，空白区域点击只播放装饰爆裂；奖励继续由现有服务端事件验证
4. **表情气泡** — 玩家在等待房间内选择表情，其他玩家头像上方显示气泡（已有功能，完善 UI）
5. **等待小游戏入口** — 场景内放置一个可点击的简单装置（如转盘），点击播放动画并记录积分

**暂不涉及：**
- 种植/收获/农场经济系统
- 玩家交易/礼物
- 庄园装修/装饰购买
- 复杂倒计时任务

### 主要修改文件

- `lobby/static/style.css` — 大厅视觉优化、场景扩展动画
- `lobby/static/app.js` — 场景动画逻辑、表情气泡完善
- `lobby/templates/index.html` — 场景 HTML 结构调整

### 风险

- 场景动画不应干扰聊天和房间信息阅读
- 金币收集逻辑需在 `localStorage` 中持久化，不能每次刷新丢失
- 不影响现有房间状态同步逻辑

---


### Phase 3 完成记录（2026-06-22）

- **P3-A：** 大厅信息层级优化。房间卡片重设计为纵向布局，新增模式徽章（5种颜色）、动态元素标识、玩家数/最大人数显示、图标化信息行；清理了CSS中未使用的`.room-card-left`、`.room-card-meta`、`.tag`和重复的`.room-card-name`；创建/加入房间后自动折叠创建面板。
- **P3-B：** 再来一局流程。游戏结算弹窗增加"再来一局"、"修改配置"（仅房主）、"返回大厅"三个按钮；服务器`reset_game`支持接收新配置参数（名称、模式、动态、限时、最大玩家）；配置修改面板预填当前房间配置并支持即时切换。
- **P3-C：** Maze Garden 互动庭院原型。新增云朵漂移动画（`cloudDrift`）、头像闲逛动画（`avatarIdle`）、星星闪烁动画（`starTwinkle`）；星光收集改为服务器端验证（`collect_garden_star`事件），防刷新刷取（8秒冷却+服务器端金币追踪）；保留视觉星光爆发效果与表情气泡。
- **P3-D：** Room View 结构级重设计。HTML 拆分为后景、小屋、中央广场、迷宫入口、角色、特效和前景层；六套主题增加场景材质变量；头像改为稳定语义站位；新增场景实体星光与移动端公告卡片，并补齐 390px 布局和 `prefers-reduced-motion`。
## Phase 4：AI 对战模式

**目标：** AI 由服务器端控制，前端只负责展示。AI 与真人必须复用完全统一的移动和碰撞规则。

### 核心原则

- **AI 由服务器端驱动**：`lobby/ai/` 包持有 AI 状态和决策逻辑，通过 Socket.IO 向前端推送 bot 移动事件；前端只渲染收到的移动，不自行计算路径
- **真人和 Bot 共用一套移动验证规则**：`attempt_actor_move()` 函数（Phase 4-A 抽取）是唯一合法的移动尝试入口
- 不引入神经网络、强化学习或外部 AI 服务
- 不在浏览器端实现任何路径计算

### P4-A：抽取 `attempt_actor_move` 统一移动规则

**目标：** 将 `server.py` 中散落在 `on_player_move` 里的移动验证逻辑抽取为独立函数，让 Bot 和真人均调用同一入口。

**抽取内容：**

```python
# lobby/move_validator.py — 新建
def attempt_actor_move(room, actor_name, dr, dc, is_bot=False) -> dict:
    """
    统一移动尝试入口。返回 {"ok": bool, "new_pos": [r, c], "item_collected": dict|None, "blocked": str|None, ...}

    检查项（按优先级）：
    1. 边界检查
    2. 墙壁检查（maze.grid）
    3. 计时墙检查（timer_walls_visible + timer_walls_cells）
    4. 障碍物检查（obstacles + obstacle_directions）
    5. 其他玩家检查（player_positions）
    6. 道具拾取（items）
    7. 终点到达判定（finished）
    8. 护盾状态更新
    """
```

**此函数是唯一入口。** `on_player_move` 和后续的 Bot 移动逻辑均调用此函数，不允许绕过。

**现有 `on_player_move` 中需要抽取的部分（参考 server.py line ~1015-1149）：**
- 边界验证 → `maze.in_bounds()`
- 墙壁验证 → `maze.can_move()` 或直接查 `grid[gr][gc]`
- 计时墙验证 → `_timer_wall_cells()` 的结果
- 障碍物碰撞 → `_is_dynamic_blocked()` / `_is_obstacle_blocked()`
- 道具拾取 → 遍历 `room["items"]` 检查位置和 `collected` 标志
- 终点判定 → 比较 `new_pos` 和 `room["maze"]["end"]`
- 护盾扣减 → 更新 `room["player_shields"]`

**回滚点：** `server.py` 中新增对 `move_validator.attempt_actor_move` 的调用，原有验证代码保留注释，测试通过后删除。

### Level 1：Random Bot

**逻辑：** 服务器每 0.8 秒驱动一次 Bot 移动，从当前可通行方向中随机选一个。

**实现位置：** `lobby/ai/bot_controller.py`

### Level 2：A* Bot

**逻辑：** 服务器端运行 A* 寻路（`lobby/ai/astar.py`），按 difficulty 决定的间隔推送 bot 移动事件。

- easy：1 秒一步
- normal：0.6 秒一步
- hard：0.35 秒一步

**A\* 实现位置：** `lobby/ai/astar.py`

**difficulty 配置：** `lobby/ai/difficulty.py`

### Level 3（可选）：策略 Bot

- 优先拾取道具（STAR > SHIELD > COMPASS > TIMECAP）
- 动态障碍触发重规划
- 与玩家比较时间/步数/金币

### 积分系统

| 项目 | 计分规则 |
|---|---|
| 基础分 | 通关奖励（距离终点远近） |
| 时间奖励 | max(0, 标准时间 - 实际时间) |
| 步数奖励 | max(0, 标准步数 - 实际步数) |
| 道具加分 | STAR × 10，SHIELD × 15，COMPASS × 5 |
| 撞障碍扣分 | 每次 -5 |
| 重置扣分 | 每次 -20 |

### 前端职责（仅展示）

- `app.js` 接收 `bot_move` 事件并渲染 Bot 头像移动
- `app.js` 在房间创建表单内增加 AI 难度选择下拉框
- 不在 `app.js` 中实现任何寻路算法

### 主要修改文件

- `lobby/move_validator.py` — 新建，`attempt_actor_move` 统一移动验证
- `lobby/ai/astar.py` — 新建，A* 寻路算法
- `lobby/ai/bot_controller.py` — 新建，Bot 状态管理与驱动
- `lobby/ai/difficulty.py` — 新建，难度参数配置
- `lobby/server.py` — 调用 `move_validator`，Bot 事件推送
- `lobby/static/app.js` — 接收 bot 移动事件，UI 增加难度选择

### 测试

- Bot 在同一迷宫中的路径应与真人玩家一致（不走穿墙捷径）
- 动态障碍激活时，Bot 应正确绕路或等待
- 切换难度后，Bot 移动速度应明显变化

---

## Phase 5：统一玩家、皮肤、道具、成就和存档数据

**目标：** 数据库为玩家数据的权威来源；登录时 DB → 客户端；客户端操作经服务器验证后写 DB；localStorage 仅作缓存。

### 核心原则

- **DB 是权威来源**：玩家拥有的皮肤、道具、成就解锁状态以 DB 为准
- **登录流程**：DB → 客户端（服务器推送当前拥有的皮肤/道具/成就列表，客户端写入 localStorage）
- **客户端操作**：由服务器验证后写 DB，localStorage 作为离线缓存不得反向覆盖 DB
- **不强行统一各渲染端的视觉资源**：Pygame、Web Canvas、Three.js 各自独立渲染层，只共用逻辑规则

### 登录数据同步协议

```
客户端登录
    ↓
服务器验证后，从 DB 查询 skins_owned / items_owned / achievements
    ↓
socket.emit("player_data_sync", {skins: [...], items: [...], achievements: [...]})
    ↓
客户端写入 localStorage（键：playerData）
```

- 登录时 localStorage **不参与验证**，只作页面刷新后的临时展示缓存
- 任何皮肤购买/道具使用/成就解锁均通过 `POST /api/...` 提交服务器，由服务器写 DB，再推送更新到客户端

### 建立 ID 体系

```text
player_id       : str — 用户名（登录后唯一）
skin_id         : str — 皮肤唯一标识，如 "default", "shadow_knight", "forest_druid"
item_id         : str — 道具唯一标识，如 "shield", "compass", "time_capsule", "star"
achievement_id  : str — 成就唯一标识，如 "first_win", "speed_run", "dark_win"
level_id        : str — 幻境关卡唯一标识，如 "wonderland_01"
```

### 数据统一问题清单

| 问题 | 当前状态 | 目标 |
|---|---|---|
| localStorage 与 DB 不同步 | 皮肤/成就存 localStorage，DB 只有积分 | 登录时 DB → localStorage；购买/解锁由服务器写 DB |
| Pygame 端完全独立 | Pygame 用本地 JSON，不走 Web API | Phase 5 暂不强制 Pygame 接入 Web DB（可选单向读取排行榜） |
| 成就触发逻辑分散 | `game/achievements.py`（Pygame）+ `app.js`（Web）分别检查 | 抽取共同规则到 `data/achievements_core.py`，各端调用同一逻辑 |
| 皮肤/道具常量不一致 | `app.js` 的 `SHOP_ITEMS` 和 `game/items.py` 的常量重复定义 | 统一常量定义，两端各读一份（Phase 5 先建立规范，Phase 2 主题系统完成后实施） |

### 主要修改文件

- `lobby/move_validator.py` — 从 Phase 4 继承，统一移动规则
- `lobby/database.py` — 新增 `user_inventory` 表（skins_owned, items_owned, achievements 等 JSON 字段）
- `lobby/server.py` — 新增 `on_player_data_sync` 事件（登录后推送），新增 `on_purchase_skin`、`on_use_item` 等验证写库
- `data/achievements_core.py` — 新建，抽离跨端成就检查逻辑
- `game/achievements.py` — 重构为调用 `data/achievements_core.py`
- `lobby/static/app.js` — 接收 player_data_sync，写入 localStorage；移除登录时的 localStorage 直接覆盖逻辑

### 暂不涉及

- Pygame 端强制接入 Web DB（单向读取排行榜即可）
- 跨平台账号绑定（手机号、第三方登录）
- 服务端道具使用后的分布式一致性验证（Phase 4 AI 完成后按需补充）

---

### Phase 5 已实现记录（2026-06-22，尚未完成最终验收）

- **P5-A：** 共享ID定义 — lobby/shared_ids.json（4皮肤、4道具、10成就）
- **P5-B：** 数据库迁移 — users 表新增 coins/active_skin/total_steps/games_played/migrated_from_localstorage/revision；新建 user_inventory/user_achievements 表；迁移幂等（自动 ALTER TABLE + try/except）
- **P5-C：** 登录同步 — /api/login 返回完整 DB 玩家数据（coins/skin/inventory/achievements/revision）
- **P5-D：** localStorage 迁移 — 一次性 /api/player/migrate，白名单过滤非法 ID，幂等标记 migrated_from_localstorage=1
- **安全加固：** save_inventory_item/save_achievement 拒绝非白名单 ID；save_player_progress 乐观锁（revision列）；硬币钳位 [0, 999999]；非法皮肤回退到 default
- **P5-E：** 延后为可选 — Pygame 离线客户端不受影响

### Phase 5 加固与验收计划

重新审计确认，P5-A～D 建立了数据结构和基础同步，但“接口存在”不等于“数据库已经成为所有玩家资产的权威来源”。现有 `phase5-complete` 标签保留为历史里程碑，不移动、不删除；完成以下加固后创建新标签 `phase5-hardened`。

#### P5-F：身份与授权边界（已实现，自动测试通过）

- REST 玩家接口只使用 Flask 登录会话确定账号，不接受客户端通过 `token` 或 `username` 选择目标账号。
- Web Socket 身份绑定到同源登录会话；Pygame Socket 必须先通过既有 `login` 事件登记，不能仅伪造 `client_type` 绕过鉴权。
- 退出登录同时销毁服务端会话。
- 使用临时数据库验证：未登录拒绝；用户 A 不能保存、迁移或提交用户 B 的成绩；伪造 Socket 身份被拒绝。

建议提交：`security(data): bind player APIs and sockets to authenticated session`

#### P5-G：让服务器真正掌管玩家经济

- 登录时始终以 DB 数据覆盖客户端缓存，包括空背包、空成就列表和默认皮肤，避免旧 localStorage 残留。
- 商店购买、装备切换、金币奖励和成就解锁改为“客户端请求 → 服务器校验 → DB 事务 → 返回最新数据”。
- 客户端不得直接决定金币余额；revision 冲突时拉取服务器状态，再根据用户原操作决定是否重试。
- Maze Garden 奖励写入 DB，并验证刷新页面、重连或重复请求不能刷取金币。

建议提交：`feat(data): make server authoritative for player economy`

#### P5-H：原子化旧数据迁移

- 基础资料、背包、成就和迁移标记必须处于同一事务；任一步失败则整体回滚。
- 迁移成功返回完整玩家数据和最新 revision，客户端立即以返回值覆盖缓存。
- 同一账号只能成功迁移一次；并发或重放请求不得重复增加资产。

建议提交：`refactor(data): make legacy migration atomic`

#### P5-I：隔离验收与跨浏览器验证

- 自动测试统一使用临时数据库，不读写正式 `lobby.db`，不使用硬编码绝对路径。
- 覆盖新账号、空列表清除旧缓存、多客户端 revision 冲突、非法 ID、重复请求、越权访问和迁移回滚。
- 完成“购买 → 退出 → 另一浏览器登录 → 资产仍存在”的真实交互测试。
- P5-F～I 全部通过后，将 Phase 5 标记为完成并创建本地标签 `phase5-hardened`。

建议提交：`test(data): add isolated phase 5 acceptance suite`

### Phase 2～4 补充验收

- Phase 2：六套主题完成桌面、窄屏、刷新持久化和主要弹窗的视觉检查。
- Phase 3：Maze Garden 金币接入 DB，并验证刷新与重连防刷。
- Phase 4：验证房间删除后 Bot 线程停止；A* 在 Timer Wall、动态障碍和玩家阻挡下能够重新规划。

### 角色资产生产管线（独立脚手架，2026-06-22）

- 已在现有 `lobby/shared_ids.json` 中登记 `default_female`（Aria）、`default_male`（Orin）、`explorer` 与唯一技能 `steady_step`。
- 已建立 source/runtime 目录约定、角色 Manifest、V2 大厅 13 帧模板、V2 迷宫 48 帧模板、幂等初始化器与静态验证器。
- 两名角色当前均为 `assets_pending`，未接入 `app.js`、Canvas 或 Pygame 渲染；游戏继续使用现有兼容角色。
- 正式图片须完成透明背景、切帧、脚底锚点、缩放和动画验收后，才能写入 runtime 目录并改为 `ready`。

## Phase 6：Three.js 幻境迷宫

**目标：** 实现独立的手工关卡 3D 迷宫，不与现有 2D 随机迷宫房间混合，但复用登录身份、skin_id、item_id、achievement_id 和关卡进度。

**启动门槛：** P5-I 与 Phase 2～4 补充验收全部通过前，不进入 Phase 6 业务实现。

### 核心原则

- **严格独立**：独立页面、独立路由、独立控制器，不复用现有房间系统
- **不加入普通房间的尺寸和算法选择**
- **不把 Three.js 代码混入 `app.js`**
- **复用身份体系**：skin_id、item_id、achievement_id、level_id 与 Phase 5 统一
- **Three.js 依赖固定版本**：正式发布时使用本地 npm 构建或打包后的静态资源，不将 CDN 作为唯一运行来源

### 关卡数据格式（nodes / connections / mechanisms）

> **格式设计修正：** 不使用二维 `cells` 网格，改用节点-连接-机制格式，更适合手工关卡的手工设计和 Three.js 渲染。

```json
{
  "id": "wonderland_01",
  "name": "幻境之门",
  "description": "穿过旋转桥，收集星光，抵达彼岸",
  "start": "node_0",
  "end": "node_7",
  "nodes": {
    "node_0": {"x": 0,  "y": 0,  "z": 0},
    "node_1": {"x": 2,  "y": 0,  "z": 0},
    "node_2": {"x": 4,  "y": 0,  "z": 0},
    "node_3": {"x": 0,  "y": 0,  "z": 2},
    "node_4": {"x": 2,  "y": 0,  "z": 2},
    "node_5": {"x": 4,  "y": 0,  "z": 2},
    "node_6": {"x": 0,  "y": 0,  "z": 4},
    "node_7": {"x": 4,  "y": 0,  "z": 4}
  },
  "connections": [
    {"from": "node_0", "to": "node_1"},
    {"from": "node_1", "to": "node_2"},
    {"from": "node_0", "to": "node_3"},
    {"from": "node_3", "to": "node_4"},
    {"from": "node_4", "to": "node_5"},
    {"from": "node_3", "to": "node_6"},
    {"from": "node_5", "to": "node_7"}
  ],
  "mechanisms": {
    "rotating_bridge": {
      "node": "node_4",
      "connects_from": ["node_3"],
      "connects_to": ["node_5"],
      "state": "closed",
      "trigger": "interact"
    }
  },
  "items": [
    {"id": "w1_star", "type": "star", "node": "node_6"}
  ],
  "camera": {
    "type": "orthographic",
    "angle": 45,
    "distance": 15
  }
}
```

关卡 JSON 存于 `lobby/static/maze3d/levels/` 目录。

### 第一关（最小可行关卡）

| 元素 | 实现方案 |
|---|---|
| 相机 | OrthographicCamera 等距视角，固定角度 |
| 迷宫路径 | 按 `connections` 绘制 Three.js LineSegments，地面 PlaneGeometry 填底 |
| 迷宫墙体 | BoxGeometry 向上拉伸，深色材质（仅作视觉装饰，不做碰撞体） |
| 移动方式 | 节点式移动：站在节点上时，按 WASD 移动到相邻可达节点 |
| 旋转桥 | 一个可交互的桥，点击旋转 90°，改变 `connections` 连通性 |
| 道具 | 一个 STAR 道具（站立拾取），id 复用 Phase 5 统一 item_id |
| 出口 | node_7 处发光区域，站立触发胜利 |

### Three.js 依赖策略

- **原型阶段**：可从 CDN 加载（如 `unpkg.com/three@0.160.0`），快速验证
- **正式发布前**：改用 npm 包本地构建（`npm install three`），打包为 `lobby/static/lib/three.min.js`，删除 CDN 依赖
- **版本固定**：所有正式发布的依赖版本写入 `package.json` 和 `requirements.txt`

### 主要修改文件

- `lobby/templates/maze3d.html` — 新建，独立页面
- `lobby/static/js/maze3d/` — 新建目录
  - `maze3d.js` — 主控制器（ES Module）
  - `level_loader.js` — 关卡 JSON 解析
  - `renderer.js` — Three.js 渲染逻辑
  - `input.js` — WASD 节点移动输入
- `lobby/static/maze3d/levels/wonderland_01.json` — 新建，关卡数据
- `lobby/static/style.css` — 补充 `.maze3d-page` 相关样式
- `package.json` — 新建，固定 Three.js 版本（原型完成后）
- 大厅顶栏增加"幻境迷宫"入口按钮

### 测试

- 独立页面加载无报错
- WASD 移动只在相邻可达节点之间跳转
- 旋转桥旋转后路径确实改变
- 到达出口触发胜利提示
- 道具拾取触发 `item_id: "star"` 事件上报服务器

---

## Phase 7：GitHub 发布与部署

**目标：** 整理项目为可发布状态，降低他人上手门槛。

### .gitignore 审核与完善

> **注意：** `.gitignore` 已存在，应审核和完善，不应删除重建。

**审核项：**
- 是否遗漏 `__pycache__/`、`*.pyc`、`.db`、`saves/`、`*.log`、`代码/` 目录
- 是否有误忽略关键文件（如 `requirements.txt`）
- 是否有临时调试脚本需要加入（如 `test_*.py` — 需区分有效测试和临时脚本，见下节）
- Node 产物（`node_modules/`、`lobby/static/lib/`）是否正确忽略

### 测试文件整理

> **注意：** 不忽略或删除有效的 `test_*.py`。有效测试文件整理进 `tests/` 目录；仅删除临时调试脚本。

**判断标准：**
- 有效测试：有断言、有 fixture、能独立运行、无副作用（不改源码、不改 DB）
- 临时脚本：打印调试、无断言、依赖手动操作、产生副作用

**操作：**
- 在项目根目录新建 `tests/` 目录
- 将有效测试文件移入 `tests/test_maze_generator.py`、`tests/test_player.py` 等
- 删除临时脚本：`diagnose_maze.py`、`multiplayer_client copy.py` 等
- 在 `tests/` 内建立 `conftest.py`（如需要共享 fixture）

### 清理

- 确认 `.gitignore` 覆盖所有临时目录
- 清理 `saves/` 下的测试存档（保留一个 `example_save.json` 作为演示）
- 确认 `lobby/lobby.db` 不会被误提交

### 文档

- 精简 `README.md`：项目简介、功能列表、安装命令、启动命令、截图说明
- 新增 `CONTRIBUTING.md`：开发指南、代码规范
- 新增 `LICENSE`：MIT 或 Apache 2.0

### 启动入口

- 新建 `run.py`：统一启动入口，支持 `--mode web/pygame` 参数
- 整理 `requirements.txt`：明确版本范围（pygame>=2.0.0, flask>=2.3.0, flask-socketio>=5.3.0）
- 新建 `package.json`：Three.js 及前端构建依赖（Phase 6 完成后）

### 部署

- 新增 `Dockerfile` + `docker-compose.yml`（可选）
- 补充 GitHub Actions CI（语法检查 + 简单测试）

### 主要修改文件

- `.gitignore` — 审核完善（不是重建）
- `tests/` — 新建，有效测试文件整理入内
- `run.py` — 新建
- `README.md` — 重写
- `CONTRIBUTING.md` — 新建（可选）
- `Dockerfile` — 新建（可选）
- `docker-compose.yml` — 新建（可选）

---

## Phase 8（可选）：智能 AI 扩展

**前提：** 核心游戏（Phase 1-7）完成并发布后，按需启用。

### 原则

- 所有功能**均为可选**，不要求普通部署者必须提供 API Key
- 不影响离线核心游戏运行
- 不引入强制联网依赖

### 可选功能方向

| 功能 | 技术方案 | 对部署者的要求 |
|---|---|---|
| LLM NPC 对话 | LangChain / 直接调用 OpenAI API | 用户自备 API Key |
| 智能提示 | 生成式 AI 根据当前局面给出文字提示 | 用户自备 API Key |
| 剧情生成 | 每次新迷宫生成时生成简短背景故事 | 用户自备 API Key |
| 本地强化学习实验 | Stable-Baselines3，本地训练 MazeRat | 无外部依赖 |

### 暂不涉及

- 云端排行榜
- 强制账号系统
- 游戏内购
- 强制社交功能

---

## 通用约束

1. **每次只执行一个小阶段**
2. **每个阶段必须先规划**，再实施
3. **每个阶段必须有独立 Git 提交和可回滚的修改范围**
4. **单一职责原则**：每次修改聚焦一个问题域，避免跨领域混改；核心要求是可测试和可回滚
5. **不删除现有 Pygame 和 Web 2D 功能**
6. **不在未测试的情况下大范围重构**
7. **每完成一个阶段，先运行测试并输出修改摘要**
8. 如当前代码结构与本路线图冲突，应先提出调整建议，不要直接自行扩大改动范围
