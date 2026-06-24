# P0 批次 Codex 最小处理清单

生成时间：2026-06-22 | 修正版 22:29 | 此清单为第二轮交付物，不得直接执行 | P0=7包/44资源 | 已下载=0

---

## 阶段 0：下载（仅下载以下7个包，其余不要）

| # | 包名 | 下载链接 | 目标目录 |
|---|------|---------|---------|
| 1 | Particle Pack | https://kenney.nl/content/3-assets/45-particle-pack/particle-pack.zip | raw/kenney/particle-pack/ |
| 2 | Light Masks | https://kenney.nl/content/3-assets/60-light-masks/light-masks.zip | raw/kenney/light-masks/ |
| 3 | Furniture Kit | https://kenney.nl/content/3-assets/50-furniture-kit/furniture-kit.zip | raw/kenney/furniture-kit/ |
| 4 | Cartoon Smoke | https://craftpix.net/freebies/free-cartoon-smoke-effects-asset-pack/ | raw/craftpix/cartoon-smoke-effects/ |
| 5 | Modular Outfits | https://quaternius.com/ (点击"Modular Character Outfits - Fantasy") | raw/quaternius/modular-character-outfits-fantasy/ |
| 6 | Game-icons Selected | https://game-icons.net (逐个搜索下载12个图标SVG) | raw/game-icons/selected/ |
| 7 | Homely House | https://github.com/TinyTreats-Game-Assets/Tiny-Treats-Homely-House-1.0/archive/refs/heads/main.zip | raw/tinytreats/homely-house/ |

下载后更新每个 SOURCE.json 中的 sha256 字段。

---

## 阶段 1：粒子拆帧（仅 Kenney Particle Pack）

```
□ 解压 particle-pack.zip
□ 逐个裁剪80个512x512精灵为独立PNG
□ 按用途分类到 processed/effects/ 对应目录
□ 缩放至游戏尺寸（基础60x60，大效果120x120）
□ 调色至项目主色：
  - 粉尘 → 奶油白 #faf8f5
  - 足迹星 → 金黄色 #d4a843
  - 选择环 → 青蓝色 #40c4c8
  - 升级光 → 青蓝色 #40c4c8
  - 星尘 → 金黄色 #d4a843
  - 暗影拖尾 → 暗紫灰 #6b5a8a
  - 青焰 → 青蓝色 #40c4c8
  - 金币 → 金黄色 #d4a843
  - 星星 → 金黄色 #d4a843
  - 水晶 → 薄荷绿 #80c4a0
  - 奖励爆发 → 金黄色 #d4a843 + 柔粉 #e8a0b4
  - 胜利星光 → 星光蓝 #8090d0
```

---

## 阶段 2：光效遮罩筛选（仅 Kenney Light Masks）

```
□ 解压 light-masks.zip
□ 从150个光效中筛选P0所需9类（见审核表 #13-21）
□ 调色适配：
  - 金色/青色光效 → 保持或微调
  - 红色光效 → 转为青蓝 #40c4c8 或金黄 #d4a843
□ 输出为带透明通道的独立PNG
□ 不需要拆分（光效遮罩本身已是独立文件）
```

---

## 阶段 3：烟雾矢量转换（仅 CraftPix Cartoon Smoke）

```
□ 解压 free-cartoon-smoke-effects.zip
□ 将 AI/EPS 矢量文件转为 PNG 序列帧
□ 按6类分别导出：
  - classic_smoke → soft_dust
  - smoke_blow → shadow_trail / gate_move_trail
  - smoke_explosion → 备选 reward_burst
  - spell_smoke → dream_veil_mist（重着色为梦境紫 #9080c0）
  - chemical_smoke → azure_flame_small（重着色为青蓝）
□ 导出尺寸建议：128x128 或 256x256
```

---

## 阶段 4：Game-icons 下载和署名（12个图标）

```
□ 逐个打开以下URL并下载SVG（可在Studio调色后下载）：
  - cash → https://game-icons.net/1x1/delapouite/cash.html
  - star-swirl → https://game-icons.net/1x1/lorc/star-swirl.html
  - crystal-cluster → https://game-icons.net/1x1/lorc/crystal-cluster.html
  - key → https://game-icons.net/1x1/lorc/key.html
  - shield → https://game-icons.net/1x1/sbed/shield.html
  - treasure-map → https://game-icons.net/1x1/delapouite/treasure-map.html
  - portal → https://game-icons.net/1x1/lorc/portal.html
  - compass → https://game-icons.net/1x1/delapouite/compass.html
  - wizard-face → https://game-icons.net/1x1/delapouite/wizard-face.html
  - laurel-crown → https://game-icons.net/1x1/lorc/laurel-crown.html
  - backpack → https://game-icons.net/1x1/delapouite/backpack.html
  - hourglass → https://game-icons.net/1x1/lorc/hourglass.html
□ 输出为 64x64 和 128x128 PNG（带透明通道）
□ 导出为 SVG 原始文件留存
□ 在项目 credits 中添加署名：
  "Icons by Delapouite, Lorc, sbed. Available on https://game-icons.net"
```

---

## 阶段 5：3D 参考包（不做处理，仅归档）

```
□ Quaternius Modular Character Outfits → 仅解压，查看 Blender 文件结构
□ Tiny Treats Homely House → 仅解压，确认 GLTF 可用
□ Kenney Furniture Kit → 仅解压，标记可用于Three.js的元素
□ 这些包标记为 threejs_reference，不做2D转换
```

---

## 阶段 6：许可证署名汇总

```
□ 在项目中添加 credits/license.txt，包含：
  - "Particle effects: Kenney (CC0)"
  - "Light masks: Kenney (CC0)"
  - "Smoke effects: CraftPix.net (Freebie License)"
  - "3D character outfits: Quaternius (CC0)"
  - "3D furniture: Kenney (CC0)"
  - "3D house scene: TinyTreats (CC0)"
  - "UI icons: Delapouite, Lorc, sbed. Available on https://game-icons.net (CC BY 3.0)"
```

---

## 不要做的事

- ❌ 不要修改角色代码
- ❌ 不要修改服务器
- ❌ 不要接入商店
- ❌ 不要写入正式 runtime（lobby/static/assets/）
- ❌ 不要创建伪素材
- ❌ 不要自动提交 Git
- ❌ 不要批量下载所有候选
- ❌ 不要提取数百个图标（最多12个）
- ❌ 不要把3D Quaternius素材标记为 maze2d_runtime
