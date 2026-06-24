# Character Source Assets

## 角色体系（8 人）

| ID | 显示名称 | 原型 | 性别 | 技能 | Art Status |
|---|---|---|---|---|---|
| `aria` | 艾莉亚 | `default_female` | 女性 | `steady_step` | concept_pending |
| `orin` | 奥瑞恩 | `default_male` | 男性 | `steady_step` | concept_pending |
| `kael` | 凯尔 | — | 男性 | — | concept_pending |
| `nyra` | 奈拉 | — | 女性 | — | concept_pending |
| `cyrus` | 赛勒斯 | — | 男性 | — | concept_pending |
| `selene` | 塞琳 | — | 女性 | — | concept_pending |
| `riven` | 瑞文 | — | 男性 | — | concept_pending |
| `aeris` | 艾瑞丝 | — | 女性 | — | concept_pending |

## 目录结构

每个角色拥有统一的子目录：

```
characters/<id>/
├── maze2d/          # 8方向迷宫走帧（N/NE/E/SE/S/SW/W/NW）
├── lobby/           # 大厅动作帧（idle/walk/sit/collect等）
├── portrait/        # 肖像（neutral/happy/focused）
├── effects/         # 技能特效（steady_step等）
│   └── steady_step/
├── references/      # 参考素材
├── design/          # 概念设计板
└── README.md
```

## Source / Runtime 分离

- `assets_source/characters/<id>/` — 概念参考、原始素材、设计板 → **浏览器绝不加载**
- `lobby/static/assets/characters/` — 仅已验收的 WebP 精灵 + JSON 配置

初始化工具：`python tools/init_character_asset_dirs.py`

## 状态门

- `concept_pending` → 无概念图
- `concept_ready` → 概念设计板已确认
- `production_ready` → 运行时精灵已切割并验收完毕，可写入 runtime/

详见 `docs/CHARACTER_ASSET_PIPELINE.md`
