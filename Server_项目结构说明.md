# 星界星座迷宫 - 项目结构

## 当前目录结构

```
d:\数据结构综合实训报告\
├─ Server/                    # Node.js + Socket.IO 联机服务端
│   ├── package.json
│   ├── config/default.json   # 配置文件 (端口: 3000)
│   ├── src/server.js         # 主服务端文件
│   └── public/index.html     # 测试页面
│
├─ lobby/                     # Python Flask 服务大厅
│   ├── server.py
│   ├── database.py
│   ├── static/
│   └── templates/
│
├─ maze/                      # 迷宫算法模块
│   ├── __init__.py
│   ├── generator.py
│   └── maze.py
│
├─ data/                      # 数据模块
│   ├── __init__.py
│   ├── leaderboard.py
│   └── save_load.py
│
├─ saves/                     # 存档目录
│
├─ 代码/                      # 遗留文件目录
│   ├── venv/                 # Python虚拟环境
│   └── 其他测试脚本...
│
├─ start_lobby.py             # 启动脚本（已移到根目录）
└─ main.py                    # 文本菜单主入口

D:\星界星座迷宫总项目\
└─ Game/
    └─ 星界星座迷宫项目/      # Godot 4.6 3D客户端（正牌本体）
        ├── project.godot
        ├── scenes/
        ├── scripts/
        ├── assets/
        └── shaders/
```

---

## 启动说明

### 1. 启动 Python Flask 服务大厅

```bash
cd d:\数据结构综合实训报告
python start_lobby.py
```

### 2. 启动 Node.js Socket.IO 服务

```bash
cd d:\数据结构综合实训报告\Server
npm install
npm start
```

### 3. 运行 Python 文本菜单游戏

```bash
cd d:\数据结构综合实训报告
python main.py
```

### 4. 打开 Godot 客户端
使用 Godot 4.6 打开 `D:\星界星座迷宫总项目\Game\星界星座迷宫项目`
