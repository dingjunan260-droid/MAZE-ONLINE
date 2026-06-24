import sys, os, json, sqlite3
sys.path.insert(0, r"C:/Users/lenovo/Documents/迷宫游戏项目")
import lobby.database as db

PROD = r"C:/Users/lenovo/Documents/迷宫游戏项目/lobby/lobby.db"

def cleanup(*names):
    con = sqlite3.connect(PROD)
    for u in names:
        for t in ["user_inventory","user_achievements","users"]:
            try: con.execute(f"DELETE FROM {t} WHERE username=?",(u,))
            except: pass
    con.commit(); con.close()

# Test fix 1: invalid item ID should return False
print("=== Fix 1: Whitelist validation ===")
cleanup("p5_fix_a")
r = db.register("p5_fix_a","pass123")
print("  OK: register" if r["ok"] else "  FAIL: register")
ok_item = db.save_inventory_item("p5_fix_a","flashlight")
print("  PASS: valid item saved" if ok_item else "  FAIL: valid item rejected")
bad_item = db.save_inventory_item("p5_fix_a","hacked_item_999")
print("  PASS: invalid item rejected" if not bad_item else "  FAIL: invalid item accepted")
ok_ach = db.save_achievement("p5_fix_a","first_win")
print("  PASS: valid ach saved" if ok_ach else "  FAIL: valid ach rejected")
bad_ach = db.save_achievement("p5_fix_a","fake_ach_666")
print("  PASS: invalid ach rejected" if not bad_ach else "  FAIL: invalid ach accepted")

# Test fix 2: optimistic concurrency
print()
print("=== Fix 2: Optimistic concurrency ===")
cleanup("p5_fix_b")
db.register("p5_fix_b","pass456")
r1 = db.save_player_progress("p5_fix_b", coins=300, active_skin="default", total_steps=0, games_played=0, expected_revision=None)
rev = r1["revision"]
print("  INFO: initial revision=" + str(rev))
r2 = db.save_player_progress("p5_fix_b", coins=300, active_skin="default", total_steps=0, games_played=0, expected_revision=rev)
print("  PASS: save with matching revision" if r2["ok"] else "  FAIL: " + str(r2))
r3 = db.save_player_progress("p5_fix_b", coins=100, active_skin="default", total_steps=0, games_played=0, expected_revision=rev)
print("  PASS: concurrent write rejected" if not r3["ok"] else "  FAIL: concurrent write accepted")
print("  INFO: conflict msg=" + r3.get("msg","?"))
d = db.get_player_data("p5_fix_b")
print("  PASS: coins still 300" if d["coins"]==300 else "  FAIL: coins=" + str(d["coins"]))

# Test fix 3: coin clamping
print()
print("=== Fix 3: Coin clamping ===")
cleanup("p5_fix_c")
db.register("p5_fix_c","pass789")
r4 = db.save_player_progress("p5_fix_c", coins=9999999, active_skin="default", total_steps=0, games_played=0, expected_revision=None)
d = db.get_player_data("p5_fix_c")
print("  PASS: coins capped at 999999" if d["coins"]==999999 else "  FAIL: coins=" + str(d["coins"]))
r5 = db.save_player_progress("p5_fix_c", coins=-500, active_skin="default", total_steps=0, games_played=0, expected_revision=d["revision"])
d = db.get_player_data("p5_fix_c")
print("  PASS: negative coins clamped to 0" if d["coins"]==0 else "  FAIL: coins=" + str(d["coins"]))

# Test fix 4: unknown skin falls back to default
r6 = db.save_player_progress("p5_fix_c", coins=100, active_skin="hacked_skin_evil", total_steps=0, games_played=0, expected_revision=d["revision"])
d = db.get_player_data("p5_fix_c")
print("  PASS: invalid skin fallback to default" if d["active_skin"]=="default" else "  FAIL: skin=" + str(d["active_skin"]))

cleanup("p5_fix_a","p5_fix_b","p5_fix_c")
print()
print("All fix tests complete")
