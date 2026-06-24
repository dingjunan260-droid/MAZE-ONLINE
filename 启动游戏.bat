@echo off
chcp 65001 > nul
:: 1. 切换到D盘根目录
d:
:: 2. 进入你的项目代码目录（必须加引号，路径里有空格）
cd /d "d:\数据结构综合实训报告\代码"
:: 3. 运行pygame客户端（此时当前目录已经是项目根目录，路径正确）
python "lobby/multiplayer_client.py" --server "http://127.0.0.1:5000" --username "你的用户名" --room "你的房间ID" --rows 15 --cols 15 --algorithm "DFS 深度优先搜索" --mode "普通模式"
pause