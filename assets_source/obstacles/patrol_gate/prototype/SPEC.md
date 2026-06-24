# Patrol Gate — Prototype Asset Spec

> **Source**: `assets_source/obstacles/patrol_gate/design/patrol_gate_concept.svg`  
> **Status**: prototype candidate (NOT in runtime)  
> **runtime_status**: pending  

---

## 1. 五状态候选精灵总览

| State ID | 文件名 | viewBox | 核心色 | 辉光色 | 特殊标记 |
|----------|--------|---------|--------|--------|----------|
| `idle` | `idle.svg` | `0 0 120 160` | `#00f0ff` | `#4ecdc4` | 底部方向箭头 |
| `warning` | `warning.svg` | `0 0 120 160` | `#f5c842` | `#f5a742` | `!` 标记 + `800ms` 倒计时 |
| `move_horizontal` | `move_horizontal.svg` | `0 0 140 160` | `#f06060` | `#e04040` | `→ 1 cell/s` + 水平残影 |
| `move_vertical` | `move_vertical.svg` | `0 0 120 180` | `#f06060` | `#e04040` | `↓ 1 cell/s` + 垂直残影 |
| `blocked_hit` | `blocked_hit.svg` | `0 0 120 160` | `#6b5b45` | `#8b7355` | 撞击闪光 + 裂纹 + X 标记 |

---

## 2. 颜色与发光规则

### 2.1 结构色（骨料，所有状态共用）

| 元素 | 色值范围 | 说明 |
|------|----------|------|
| 石柱（左/右） | `#9e8c7a → #7a6b5d` | linearGradient, 砂岩纹理 |
| 青铜横梁 | `#c49a4a → #7a5a20` | linearGradient, 风金金属 |
| 地面阴影 | `#4a3728` opacity: 0.08–0.14 | 椭圆, cy 接近底边缘 |

### 2.2 状态色（核心 + 辉光，按状态切换）

| State | 核心内圈 | 核心中圈 | 外环描边 | 辉光辐射 |
|-------|----------|----------|----------|----------|
| idle | `#00f0ff` | `#00c8e0 → #008899` | `#4ecdc4` 1.2px | `#4ecdc4` radial 22px |
| warning | `#fff` | `#f5c842` | `#f5c842` 1.5px | `#f5c842` radial 26px |
| move_horizontal | `#fff` | `#f06060` | `#f06060` 1.5px | `#f06060` radial 22px |
| move_vertical | `#fff` | `#f06060` | `#f06060` 1.5px | `#f06060` radial 22px |
| blocked_hit | `#5a4d3d` | `#6b5b45` | `#8b7355` 1px dashed | `#8b7355` radial 18px |

### 2.3 特效规则

| State | 特效 | 参数 |
|-------|------|------|
| idle | 核心 softglow 滤镜 | `feGaussianBlur stdDeviation=2.5` |
| warning | ! 标记 ×2 + 脉冲滤镜 | `feGaussianBlur stdDeviation=4` |
| move_horizontal | 3层透明残影（左→右） | opacity: 0.08 / 0.14 / 0.22 |
| move_vertical | 3层透明残影（上→下） | opacity: 0.07 / 0.13 / 0.20 |
| blocked_hit | 撞击闪光环 + 碳化粒子 + 裂纹线 | impactFlash radial 30px, sparks ×6, cracks ×4 |

---

## 3. 锚点与几何参数

```
┌─────────────────────────────────────────────┐
│           patrol_gate 结构布局               │
│                                             │
│  (10,20) ┌──────────┐ (110,20)             │
│          │ Bronze   │  lintel h=16          │
│   (16,28)│ Lintel   │(104,28)              │
│   ┌──────┤          ├──────┐                │
│   │ Left │  ◆core◆  │ Right│                │
│   │Pillar│  (60,88) │Pillar│                │
│   │w=20  │  r=9     │w=20  │                │
│   │      │          │      │                │
│   │      │          │      │                │
│   └──────┴──────────┴──────┘                │
│       (60,150) shadow ellipse               │
└─────────────────────────────────────────────┘
```

| 参数 | 值 | 单位 |
|------|----|------|
| **建议锚点** (用于Canvas定位) | `(60, 150)` — 底部阴影圆心 | px |
| **迷宫格子占用** | 2 cells 宽 × 1 cell 高 | maze cell |
| **运行时渲染尺寸** | 64×128 (对应 2×1 格) | px |
| **原型 viewBox** | idle/warning/blocked: 120×160, horizontal: 140×160, vertical: 120×180 | px |
| **安全边距** | 水平 ±8px, 垂直 ±12px (含残影/特效) | px |
| **碰撞矩形** (建议) | `x=16, y=28, w=88, h=120` | px |

---

## 4. 导出建议

### 4.1 PNG 导出

```bash
# 使用 Inkscape 或 rsvg-convert 导出 2x 分辨率
for f in idle warning move_horizontal move_vertical blocked_hit; do
  inkscape prototype/${f}.svg -w 240 -h 320 -o prototype/png/${f}@2x.png
done
```

| 分辨率 | 尺寸 | 用途 |
|--------|------|------|
| @1x | 120×160 | 参考用 |
| @2x | 240×320 | CSS background-image / Canvas drawImage |
| @3x | 360×480 | Retina 高清 |

### 4.2 WebP 导出

```bash
# 从 PNG 转换
for f in idle warning move_horizontal move_vertical blocked_hit; do
  cwebp prototype/png/${f}@2x.png -q 85 -o prototype/webp/${f}@2x.webp
done
```

### 4.3 Isometric 版本说明

当前精灵为 **top-down 正俯视视角**。如需 isometric 45° 版本：
- 对 SVG 做 `transform="rotate(-45) scale(1, 0.5)"` 或使用 CSS `transform`
- 建议单独制作，不作为当前原型任务
- 标注为 `isometric_pending`

---

## 5. 状态切换逻辑（供 Codex 后处理参考）

```
                 ┌─────────────┐
                 │    IDLE     │ 核心呼吸青光
                 └──┬──────┬──┘
                    │      │
          on_path_blocked  patrol_tick
                    │      │
                    ▼      ▼
              ┌─────────┐  ┌───────────┐
              │BLOCKED  │  │  WARNING  │ 800ms 金色闪烁
              │ _HIT    │  └─────┬─────┘
              │撞击闪光 │        │
              └────┬────┘   timer_expires
                   │            │
            path_cleared   ┌────┴────┐
                   │       │         │
                   ▼       ▼         ▼
              ┌─────────┐ ┌───────────────┐ ┌───────────────┐
              │  IDLE   │ │MOVE_HORIZONTAL│ │MOVE_VERTICAL  │
              └─────────┘ │  1 cell/s →   │ │  1 cell/s ↓   │
                          └───────┬───────┘ └───────┬───────┘
                                  │                 │
                          waypoint_reached   waypoint_reached
                                  │                 │
                                  └────────┬────────┘
                                           ▼
                                      ┌─────────┐
                                      │  IDLE   │
                                      └─────────┘
```

---

## 6. 不修改清单

- ❌ 不写入 `lobby/static/assets/obstacles/`（正式 runtime）
- ❌ 不修改碰撞检测逻辑
- ❌ 不修改移动/巡逻逻辑
- ❌ 不修改服务端状态机
- ❌ 不声称已接入游戏
- ✅ 候选资源仅在 `assets_source/obstacles/patrol_gate/prototype/`
- ✅ `runtime_status` 保持 `pending`
