# 迷宫游戏大厅 - 数据结构综合实训项目

这是一个基于 Flask + Flask-SocketIO + HTML5 Canvas/Three.js 的网页迷宫游戏项目。玩家可以在浏览器中进入大厅、单人快玩、创建或加入多人房间，并体验动态机关、AI 对手、角色选择和资源系统。

当前版本重点保证普通 2D 迷宫闭环稳定运行；Three.js 幻境迷宫和更多角色素材仍在迭代中。

## 当前可玩内容

- 普通 2D 迷宫：大厅 -> 单人快玩/多人房间 -> 游戏 -> 结算 -> 返回大厅
- 多种迷宫生成算法：DFS、随机 Prim、递归分割
- 多人房间：创建、加入、房主开始、退出、房间销毁
- 动态机制：巡逻门、计时墙、终点门状态协议
- AI 难度：随机移动、基础 A*、动态重规划
- 角色系统：Aria 默认女玩家、Orin 默认男玩家
- 仓库与可穿戴系统骨架
- 运行时资源完整性校验
- 自动化测试覆盖核心流程

## 重要说明

目前只有 Aria 和 Orin 是正式可用角色。其他角色素材仍在整理中，会显示为“资源准备中”，不能带入普通单人或多人游戏。这样可以避免半成品图集导致角色比例不一致、头顶出现残片或移动帧偏移。

## 环境要求

- Python 3.10 或更高版本
- Chrome / Edge / Firefox 等现代浏览器
- Windows、macOS、Linux 均可运行

## 快速开始

```bash
git clone https://github.com/<你的GitHub用户名>/MAZE-ONLINE.git
cd 迷宫游戏项目

python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS / Linux
# source .venv/bin/activate

pip install -r requirements.txt
python start_lobby.py
```

启动后打开浏览器访问：

```text
http://127.0.0.1:5000
```

如果需要指定端口：

```bash
python start_lobby.py --port 8080
```

## 运行测试

```bash
python -m unittest discover -s tests -p "test_*.py" -q
python tools/validate_runtime_assets.py
```

当前交付前回归结果：

```text
Ran 40 tests
OK
```

## 项目结构

```text
lobby/
  server.py                 Flask + SocketIO 主服务
  characters.py             角色 Manifest 解析与回退
  mechanisms.py             机关状态协议
  wearables.py              可穿戴系统后端骨架
  ai/                       AI 寻路与动态重规划
  static/
    app.js                  大厅与游戏前端逻辑
    assets/                 前端运行时资源
    dream_maze/             Three.js 幻境迷宫原型
  templates/
    index.html              大厅页面

maze/
  generator.py              迷宫生成算法

tools/
  validate_runtime_assets.py
  build_aria_mvp_atlas.py
  build_orin_mvp_atlas.py
  process_sprite_candidate.py

tests/
  test_*.py                 自动化测试

docs/
  ENGINEERING_HANDOFF.md
  DREAM_MAZE_MVP.md
  OBSTACLE_DESIGN.md
```

## 部署建议

开发或课程演示可以直接使用：

```bash
python start_lobby.py
```

如果部署到公网，建议：

- 使用独立虚拟环境安装依赖
- 配置反向代理和 HTTPS
- 不上传本地数据库、日志、`.env`、ngrok 或临时文件
- 根据实际部署环境设置 Flask `secret_key`

## 素材与许可

项目包含自制角色素材、房间素材、机关概念素材，以及部分第三方 CC0 素材候选。第三方素材主要用于原型和后续幻境迷宫扩展，请在正式发布前再次核对每个素材包的 LICENSE / SOURCE 信息。

已归档的原始下载压缩包默认不会上传 GitHub；运行时需要的整理后资源会保留在 `lobby/static/assets/` 中。

## 开发状态

已完成：

- Aria / Orin 角色接入
- 未完成角色冻结
- 普通迷宫核心闭环
- 多人核心流程稳定性修复
- AI 动态重规划统计
- 机关状态统一接口
- 可穿戴系统后端骨架
- 资源验证器与自动化测试

待完善：

- 更多角色统一切图和脚底锚点
- Three.js 幻境迷宫正式关卡
- 多人幻境房间
- 更多机关动画与美术绑定
- 前端和后端模块继续拆分

## 课程设计报告

报告生成脚本位于：

```text
tools/rewrite_training_report.py
```

生成的个人报告文件位于本机 D 盘报告目录，默认不作为仓库发布内容。
