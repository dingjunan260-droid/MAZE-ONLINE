# MazeOnline Obstacle Design Document

> 障碍物概念设计与运行时规范。
> 概念图仅作为设计说明书和美术母板使用，不作为可运行精灵或 Three.js 贴图。

---

## 总览

| # | ID | 显示名称 | 类别 | 状态数 | Art | Runtime | 技能关联 |
|---|----|---------|------|--------|-----|---------|---------|
| 01 | `patrol_gate` | 巡航石门 | moving_obstacle | 5 | concept_ready | pending | — |
| 02 | `timer_wall` | 计时光墙 | timed_barrier | 4 | concept_ready | active | — |
| 03 | `goal_gate` | 终点入口门 | goal | 4 | concept_ready | active | — |
| 04 | `dynamic_gate` | 联动机关门 | switch_gate | 4 | concept_pending | pending | azure_vault |
| 05 | `dream_veil` | 梦境薄幕 | dream_barrier | 4 | concept_pending | pending | shadow_slip |
| 06 | `one_way_hidden_wall` | 单向隐藏墙 | hidden_wall | 4 | concept_pending | pending | constellation_scan |
| 07 | `trap_mechanism` | 机关陷阱 | trap | 4 | concept_pending | pending | steady_step |

---

## Obstacle #01 — Patrol Gate（巡航石门）

| 属性 | 值 |
|---|---|
| **ID** | `patrol_gate` |
| **类别** | `moving_obstacle` |
| **主题** | classic, maze_garden |
| **Art Status** | `concept_ready` |
| **Runtime Status** | `pending` |
| **概念图** | `design/patrol_gate_concept.svg`, `design/patrol_gate_concept_gemini.jpg` |
| **用途** | 沿预设巡逻路径往返移动的石门障碍，碰撞玩家造成步数惩罚 |

### 状态机

| State | 名称 | 视觉 | 行为 |
|---|---|---|---|
| `idle` | 静止 | 石质门体 + 青铜框架，青色核心呼吸发光 | 停在巡逻路径上，等待下次移动 |
| `warning` | 警告 | 核心切换为金色快速闪烁，门体微震 | 持续 800ms，预示即将移动 |
| `move_h` | 水平移动 | 核心变红，身后3层水平透明残影 | 沿水平巡逻路径按 1 cell/s 平移 |
| `move_v` | 垂直移动 | 核心变红，身后3层垂直透明残影 | 沿垂直巡逻路径按 1 cell/s 平移 |
| `blocked_hit` | 阻塞·撞击 | 核心熄灭，石柱裂纹、撞击闪光环消散 | 路径被实体遮挡，撞击瞬间闪光 |

### 视觉语言

- **Ancient Stone（古老石材）**：砂岩色系 `#9e8c7a → #7a6b5d`，粗粝质感
- **Bronze Frame（青铜框架）**：青铜色系 `#c49a4a → #7a5a20`，风化金属
- **Cyan Energy Core（青蓝能量核心）**：`#00f0ff → #008899`，辉光可编程变色

### 五态色板

| 状态 | 核心颜色 | 辉光颜色 |
|---|---|---|
| Idle | `#00f0ff` | `#4ecdc4` |
| Warning | `#f5c842` | `#f5a742` |
| Move H | `#f06060` | `#e04040` |
| Move V | `#f06060` | `#e04040` |
| Blocked Hit | `#8b7355` | `#6b5b45` |

### 原型候选

`assets_source/obstacles/patrol_gate/prototype/` 已有 5 态 SVG + SPEC.md。

### 接入优先级：第一批（最高）

---

## Obstacle #02 — Timer Wall（计时光墙）

| 属性 | 值 |
|---|---|
| **ID** | `timer_wall` |
| **类别** | `timed_barrier` |
| **主题** | classic, starlight |
| **Art Status** | `concept_ready` |
| **Runtime Status** | `active`（使用简易矩形渲染） |
| **用途** | 周期性显隐的半透明能量墙，制造节奏感和路径变化 |

### 状态机

| State | 名称 | 视觉 | 行为 |
|---|---|---|---|
| `visible` | 可见 | 半透明能量墙，发光边框符文 | 阻挡通行 |
| `fading_out` | 消隐中 | opacity 1.0→0.0，符文先熄灭，粒子消散 | 400ms |
| `hidden` | 隐藏 | 完全透明，地面残留微弱符文投影 | 不阻挡 |
| `fading_in` | 显现中 | opacity 0.0→1.0，符文渐亮，粒子凝聚 | 400ms |

### 视觉语言

- **能量壁**：半透明光墙 + 发光边框符文
- **脉冲节拍**：呼吸式亮度变化
- **显隐过渡**：渐隐/渐现粒子效果

### 接入优先级：第一批（最高）

---

## Obstacle #03 — Goal Gate（终点入口门）

| 属性 | 值 |
|---|---|
| **ID** | `goal_gate` |
| **类别** | `goal` |
| **主题** | classic, starlight, dream_labyrinth |
| **Art Status** | `concept_ready` |
| **Runtime Status** | `active`（使用现有终点标记） |
| **用途** | 迷宫出口与胜利触发点，强烈仪式感和辨识度 |

### 状态机

| State | 名称 | 视觉 | 行为 |
|---|---|---|---|
| `locked` | 锁定 | 石灰色门框，十字锁链，金银锁头 | 迷宫未完成 |
| `ready` | 就绪 | 锁链消失，门框金边，环形星光粒子旋转 | 等待玩家到达 |
| `activated` | 激活 | 金边扩散光环，白光溢出，粒子加速 | 玩家踩中终点 |
| `victory` | 胜利 | 全屏光柱，星光碎片散开 | 结算动画 |

### 接入优先级：第一批（最高）

---

## Obstacle #04 — Dynamic Gate（联动机关门）

| 属性 | 值 |
|---|---|
| **ID** | `dynamic_gate` |
| **类别** | `switch_gate` |
| **主题** | forest_ruins, classic |
| **技能关联** | `azure_vault` |
| **Art Status** | `concept_pending` |
| **Runtime Status** | `pending` |
| **用途** | 条件触发门，需按钮/机关/技能解锁 |

### 状态机

| State | 名称 | 视觉 | 行为 |
|---|---|---|---|
| `locked` | 锁定 | 石门闭合，中央锁芯暗 | 不可通行 |
| `activating` | 解锁中 | 锁芯发光旋转，符文槽亮起 | 600ms 过渡 |
| `open` | 开启 | 门体分段向两侧滑开，中心能量场 | 400ms 过渡 |
| `closing` | 关闭中 | 门体逆向合拢，能量场收缩 | 500ms 过渡 |

### 接入优先级：第二批

---

## Obstacle #05 — Dream Veil（梦境薄幕）

| 属性 | 值 |
|---|---|
| **ID** | `dream_veil` |
| **类别** | `dream_barrier` |
| **主题** | dream_labyrinth |
| **技能关联** | `shadow_slip` |
| **Art Status** | `concept_pending` |
| **Runtime Status** | `pending` |
| **用途** | 梦境迷宫专属半透明障碍，可穿越/可封闭 |

### 状态机

| State | 名称 | 视觉 | 行为 |
|---|---|---|---|
| `idle` | 静止 | 柔和半透明薄幕，星尘缓慢飘浮 | 梦境背景装饰 |
| `pulse` | 脉动 | 周期性亮度增强，边界粒扩散 | 预示状态变化 |
| `passable` | 可穿越 | 幕墙出现裂缝/洞口，星尘加速流向边缘 | `shadow_slip` 可穿越 |
| `sealed` | 封闭 | 密度增强至不透明，裂纹愈合 | 需等待重新脉动 |

### 接入优先级：第三批（梦境迷宫专属）

---

## Obstacle #06 — One-Way Hidden Wall（单向隐藏墙）

| 属性 | 值 |
|---|---|
| **ID** | `one_way_hidden_wall` |
| **类别** | `hidden_wall` |
| **主题** | dream_labyrinth, forest_ruins |
| **技能关联** | `constellation_scan` |
| **Art Status** | `concept_pending` |
| **Runtime Status** | `pending` |
| **用途** | 看似普通背景墙，探测后显露可通行结构 |

### 状态机

| State | 名称 | 视觉 | 行为 |
|---|---|---|---|
| `concealed` | 伪装 | 与周围墙体一致，无视觉破绽 | 不可通行 |
| `hinted` | 提示 | 若隐若现的拱门轮廓微光 | `constellation_scan` 范围 |
| `revealed` | 显形 | 完整拱门结构，星光粒子流动 | 可识别可通行 |
| `passable` | 可通行 | 门框发光，中心柔光区域 | 可穿行 |

### 接入优先级：第三批（梦境迷宫专属）

---

## Obstacle #07 — Trap Mechanism（机关陷阱）

| 属性 | 值 |
|---|---|
| **ID** | `trap_mechanism` |
| **类别** | `trap` |
| **主题** | classic, forest_ruins, dream_labyrinth |
| **技能关联** | `steady_step` |
| **Art Status** | `concept_pending` |
| **Runtime Status** | `pending` |
| **用途** | 地面机关，会造成伤害/减速/阻挡 |

### 状态机

| State | 名称 | 视觉 | 行为 |
|---|---|---|---|
| `idle` | 休眠 | 地面符文微光，环境装饰 | 无危险 |
| `armed` | 待发 | 符文急剧闪烁，地面震动 | 玩家进入范围 |
| `triggered` | 触发 | 能量爆发/地刺弹出/减速区 | 罚时 300ms |
| `cooldown` | 冷却 | 符文变暗，缓慢恢复 | 3000ms 后回 idle |

### 接入优先级：第二批

---

## 技能联动表

| 障碍物 | 可联动技能 | 联动效果 |
|--------|-----------|---------|
| 巡航石门 | 无 | 主要靠躲避 |
| 计时光墙 | 无 | 主要靠时机 |
| 联动机关门 | `azure_vault` | 可触发某类机关门 |
| 梦境薄幕 | `shadow_slip` | 可穿过特定薄幕 |
| 单向隐藏墙 | `constellation_scan` | 可短暂显形 |
| 机关陷阱 | `steady_step` | 降低减速/伤害/失误惩罚 |
| 终点入口门 | 无 | 胜利点 |

---

## 障碍物 Manifest 约定

所有障碍物遵循统一 Manifest 结构（见 `assets_source/obstacles/<id>/manifest.json`）：

```json
{
  "id": "<obstacle_id>",
  "display_name": "<中文名称>",
  "display_name_en": "<English Name>",
  "category": "moving_obstacle | timed_barrier | goal | switch_gate | dream_barrier | hidden_wall | trap",
  "theme": ["classic", "starlight", ...],
  "states": [{ "id": "...", "name": "...", ... }],
  "skill_interaction": ["skill_id"],
  "art_status": "concept_pending | concept_ready | production_ready",
  "runtime_status": "pending | active | planned",
  "design_reference": "design/<concept_file>",
  "design_prompt_zh": "<ChatGPT/Gemini 提示词>",
  "design_prompt_en": "<English prompt>"
}
```

- **category**：7 类之一，驱动渲染映射
- **theme**：适用主题数组，驱动主题式皮肤选择
- **skill_interaction**：可联动的角色技能 ID 数组
- **art_status**：`concept_pending` → 无概念图；`concept_ready` → 概念设计板已完成；`production_ready` → 运行时精灵已切割验收
- **runtime_status**：`pending` → 未接入游戏；`active` → 已在渲染器和服务器中使用；`planned` → 仅设计规划阶段
- 概念设计板统一放置在 `assets_source/obstacles/<id>/design/` 下
- runtime_status 为 `pending` 的资产禁止写入 `lobby/static/assets/obstacles/`
