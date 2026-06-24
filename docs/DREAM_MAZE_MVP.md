# Three.js 幻境迷宫 MVP

大厅流程：`幻境之门 → 幻境准备房 → 进入单人幻境`。

直接调试地址：`http://127.0.0.1:5000/dream-maze?character=aria&mode=single`。角色参数支持 `aria` 和 `orin`，非法或未就绪角色自动回退到 Aria。

这是独立于现有 2D 房间的 Phase 6 演示入口，不替换大厅或多人游戏页面。场景使用本地 Three.js 依赖，因此运行时不需要 CDN。

## 已实现

- 正交等距镜头、柔和雾效、阴影和纪念碑谷式悬浮路径。
- Aria 与 Orin 均由角色 Manifest 选择正式八方向图集；支持 8 方向朝向和 idle/walk 切帧。
- WASD、方向键和触屏按钮移动；Q/E 或右下角按钮旋转视角。
- 格子路径碰撞、高度差约束、终点检测、完成弹窗和重新开始。
- 从已下载素材中非破坏性提取 7 个 GLB 运行时模型及其最小贴图依赖；源 ZIP 不修改。
- 模型加载失败时退回基础几何体，避免页面完全不可用。

## 资源与重建

- 运行时清单：`lobby/static/assets/dream_maze/manifest.json`
- 构建脚本：`python tools/build_dream_maze_assets.py`
- 完整性检查：`python tools/validate_runtime_assets.py`
- Kenney Platformer Kit 与 Quaternius Ultimate Platformer Pack 均按项目归档信息以 CC0 1.0 使用；明细见运行时目录的 `LICENSES.md`。

## 前端/服务端后续接口

当前地图和移动逻辑是前端单机 MVP。接入正式房间时，建议服务端仅下发逻辑格子：

```json
{
  "map_id": "dream_maze_01",
  "cells": [{"x": -5, "z": 4, "height": 0.0, "walkable": true}],
  "start": {"x": -5, "z": 4},
  "goal": {"x": -2, "z": -4},
  "player": {"character_id": "aria", "x": -5, "z": 4, "direction": "S"}
}
```

服务端负责校验目标格、步长和高度差；客户端按 Manifest 选择 Aria 或其他角色视觉资源。机关仍沿用统一 `mechanisms` 状态协议，Three.js 层只根据 `type/state/animation` 选择模型与发光效果。

幻境单人原型现已用同一结构驱动 Patrol Gate、Timer Wall 和 Goal Gate：

```json
{
  "id": "timer_wall:dream",
  "type": "timer_wall",
  "position": [5, -2],
  "state": "closed",
  "direction": null,
  "collision": true,
  "timing": {"cycle_ms": 5600, "open_ms": 2800},
  "animation": "close",
  "version": 1
}
```

单人演示暂由本地状态机驱动；多人版本仍以服务端为权威，只同步状态而不同步视觉资源。调试状态暴露在 `window.__dreamMazeDebug.mechanisms`。

## 尚未纳入本 MVP

- 幻境准备房的多人创建/加入、服务端权威位置同步与断线重连。
- 三个机关目前使用低模素材与程序化发光组合，后续可替换为正式独立 GLB。
- 真正的骨骼动画角色 GLB；当前使用清晰且稳定的 Aria billboard 图集。
- 可旋转桥梁、视错觉连通和动态 AI 在 3D 地图上的寻路。
