#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
联机迷宫生成诊断工具
"""

import sys

def check_server_fix():
    print("=" * 70)
    print("Diagnosis 1: Checking server.py fixes")
    print("=" * 70)

    server_file = r"d:\数据结构综合实训报告\代码\lobby\server.py"

    try:
        with open(server_file, 'r', encoding='utf-8') as f:
            content = f.read()

        checks = [
            ("dynamic parameter in on_create_room", '"dynamic":' in content and 'data.get("dynamic"' in content),
            ("Debug logs in on_start_game", '"[DEBUG] 开始游戏' in content),
            ("_toggle_timer_walls implementation", 'timer_walls_visible' in content),
            ("Dynamic maze thread logic", '_dynamic_maze_threads[room_id] = thread' in content),
            ("ALGORITHMS import", 'from maze.generator import ALGORITHMS' in content),
        ]

        for check_name, result in checks:
            status = "[PASS]" if result else "[FAIL]"
            print(f"{status}: {check_name}")

        return all(result for _, result in checks)
    except Exception as e:
        print(f"[ERROR]: {e}")
        return False


def check_appjs_fix():
    print("\n" + "=" * 70)
    print("Diagnosis 2: Checking app.js fixes")
    print("=" * 70)

    app_file = r"d:\数据结构综合实训报告\代码\lobby\static\app.js"

    try:
        with open(app_file, 'r', encoding='utf-8') as f:
            content = f.read()

        checks = [
            ("timerWalls state variable", 'timerWalls:' in content),
            ("Timer walls rendering logic", 'gameState.timerWalls.forEach' in content),
            ("handleTimerWallsState function", 'handleTimerWallsState' in content),
            ("timer_walls_state event listener", 'timer_walls_state' in content),
            ("timerWalls in initGame", 'timerWalls = data.timerWalls' in content),
            ("dynamic in createRoom", 'dynamic' in content and 'socket.emit("create_room"' in content),
        ]

        for check_name, result in checks:
            status = "[PASS]" if result else "[FAIL]"
            print(f"{status}: {check_name}")

        return all(result for _, result in checks)
    except Exception as e:
        print(f"[ERROR]: {e}")
        return False


def check_html_fix():
    print("\n" + "=" * 70)
    print("Diagnosis 3: Checking index.html fixes")
    print("=" * 70)

    html_file = r"d:\数据结构综合实训报告\代码\lobby\templates\index.html"

    try:
        with open(html_file, 'r', encoding='utf-8') as f:
            content = f.read()

        checks = [
            ("Dynamic maze mode option", '动态迷宫' in content),
            ("Dynamic element select box", 'r-dynamic' in content),
            ("Obstacle option", 'obstacle' in content),
            ("Timer wall option", 'timer' in content),
            ("Both option", 'both' in content),
        ]

        for check_name, result in checks:
            status = "[PASS]" if result else "[FAIL]"
            print(f"{status}: {check_name}")

        return all(result for _, result in checks)
    except Exception as e:
        print(f"[ERROR]: {e}")
        return False


def main():
    print("\n" + "=" * 70)
    print(" Online Maze System Diagnostic Tool")
    print("=" * 70)
    print()

    results = []

    results.append(("server.py", check_server_fix()))
    results.append(("app.js", check_appjs_fix()))
    results.append(("index.html", check_html_fix()))

    print("\n" + "=" * 70)
    print("Summary")
    print("=" * 70)

    for name, result in results:
        status = "[PASS]" if result else "[FAIL]"
        print(f"{status}: {name}")

    all_passed = all(r[1] for r in results)

    print("\n" + "=" * 70)
    if all_passed:
        print("[OK] All checks passed! System should work correctly.")
        print("Please test at http://localhost:5000")
    else:
        print("[ERROR] Some checks failed. Please review the output above.")
    print("=" * 70)

    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())
