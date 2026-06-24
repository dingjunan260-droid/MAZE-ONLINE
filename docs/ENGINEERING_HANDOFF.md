# 迷宫游戏工程交接（2026-06-23）

## 运行时资产

- 角色清单：`/static/assets/characters/manifest.json`，默认角色 ID 为 `aria`；旧 ID `default_female`、`default_male` 通过 `aliases` 兼容。
- Aria 图集：`/static/assets/characters/aria/maze2d/maze_8dir.webp`。
- Aria 动画：同目录 `maze_8dir.json`；行顺序为 `N, NE, E, SE, S, SW, W, NW`，每行 2 帧 idle + 4 帧 walk，帧尺寸 96×96，锚点 `(0.5, 1.0)`。
- 构建命令：`python tools/build_aria_mvp_atlas.py`。该命令只读取候选素材并写运行时目录，不覆盖候选或原始文件。
- 完整性检查：`python tools/validate_runtime_assets.py`。Manifest 中非空的运行时路径缺失、越界或图集格式错误时返回非零退出码。
- 房间视觉资源：`/static/assets/room/manifest.json`。草地、土路、石材、树木和指示牌从已下载的 Ishtar Pixels cozy assets pack 1.0 非破坏性提取，许可为 CC0 1.0；重建命令为 `python tools/build_room_tiles.py`。

## Cursor 前端接入协议

渲染层先加载角色清单，按 `player_characters[username]` 选角色。资源不存在时按对应区段的 `fallback` 处理，不再拼接 Aria 固定路径。

客户端事件：

- `select_character {character_id}` → `character_updated {username, character_id}` 或 `character_rejected {reason}`；只允许等待房间修改。
- `equip_wearable {item_id}` → `wearable_updated {username, equipped}` 或 `wearable_rejected {reason}`。
- `unequip_wearable {slot}`，槽位为 `head | face | back | badge | body_fx | foot_fx`。

`game_start`、`game_state` 与 `game_update` 新增：

```json
{
  "player_characters": {"alice": "aria"},
  "player_wearables": {"alice": {"badge": "founder_badge"}},
  "mechanisms": [],
  "mechanism_version": 1,
  "ai_debug": {}
}
```

机关对象统一为：

```json
{
  "id": "timer_wall:0",
  "type": "timer_wall",
  "position": [[2, 2], [2, 3]],
  "state": "closed",
  "direction": null,
  "collision": true,
  "timing": {"phase": "closed"},
  "animation": "close",
  "version": 3
}
```

服务器只同步这些状态字段；前端按 `type/state/animation` 自行选择视觉资产。

AI 调试对象按 bot ID 索引，包含 `level`、`strategy`、`target`、`target_state`、`replan_count`、`pathfind_count`、`pathfind_time_ms_last`、`pathfind_time_ms_total`、`last_replan_reason`、`map_edit_version` 和 `path_length`。Level 1 为随机，Level 2 为基础 A*，Level 3 会在地图版本、动态机关或下一步失效时重规划。

## 服务端权威规则

- 房间开始先进入 `starting`，重复开始不会重复生成 bot 或动态线程。
- 普通移动只接受整数单位四方向；直接提交 `is_blink` 被拒绝，闪现必须走已拥有的 `sprint_shoes` 装备事件。
- 装备和穿戴均从数据库拥有列表校验，客户端不能自行声明所有权。
- 结束以 `end_version` 抢占，只结算一次；客户端 `submit_room_score` 不能覆盖服务端步数与时间。
- 房主离开会转移给剩余真人；最后一名真人离开会停止线程、bot 并销毁房间。

## 渐进拆分状态与长期任务

当前迷宫生成已在 `maze/generator.py`，A* 与 AI 控制在 `lobby/ai/`，持久化在 `lobby/database.py`，新增稳定配置在 `lobby/config.py`，机关与穿戴规则分别在 `lobby/mechanisms.py`、`lobby/wearables.py`。本轮没有搬动高风险 Socket 事件域。

后续建议：

1. 将房间生命周期 helper（创建、成员退出、结算）提到 `lobby/rooms.py`，先保持函数签名并跑全套测试。
2. 给断线重连增加短期 grace token；当前策略是立即移除，状态一致但刷新后不保留竞赛席位。
3. 将 SQLite 穿戴装备状态持久化；当前拥有列表持久化，当前槽位只保存在房间内存。
4. Orin 正式素材、Aria lobby/avatar/roomview 仍走 Manifest 回退，不阻塞 maze2d MVP。
5. 前端完成 Manifest loader 后再移除旧 `player_skins` 兼容协议。
