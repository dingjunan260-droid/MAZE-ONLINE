import sys, os, json, sqlite3
sys.path.insert(0, r"C:/Users/lenovo/Documents/迷宫游戏项目")

import lobby.database as db

BACKUP = r"C:/Users/lenovo/Documents/迷宫游戏项目/lobby/lobby_backup_20260622.db"
PROD = r"C:/Users/lenovo/Documents/迷宫游戏项目/lobby/lobby.db"
GITIGNORE = r"C:/Users/lenovo/Documents/迷宫游戏项目/.gitignore"
SHARED = r"C:/Users/lenovo/Documents/迷宫游戏项目/lobby/shared_ids.json"

PASS = 0
FAIL = 0

def chk(name, cond):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  PASS: {name}")
    else:
        FAIL += 1
        print(f"  FAIL: {name}")
    return cond

def cleanup_users(names):
    con = sqlite3.connect(PROD)
    for u in names:
        for t in ["user_inventory","user_achievements","users"]:
            try: con.execute(f"DELETE FROM {t} WHERE username=?",(u,))
            except: pass
    con.commit(); con.close()

# === 1. Migration idempotence ===
print("=== 1. Migration idempotence ===")
for i in range(3): db.init_db()
chk("init_db x3 no error", True)
con = sqlite3.connect(PROD)
cols = [r[1] for r in con.execute("PRAGMA table_info(users)").fetchall()]
for c in ["id","username","coins","active_skin","migrated_from_localstorage","revision"]:
    chk(f"column {c}", c in cols)
tables = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
for t in ["user_inventory","user_achievements"]:
    chk(f"table {t}", t in tables)
uc = con.execute("SELECT COUNT(*) FROM users").fetchone()[0]
chk("existing users preserved", uc > 0)
try:
    con.execute("BEGIN")
    con.execute("INSERT INTO users (username,password_hash) VALUES ('tx_rollback_test','h')")
    con.execute("ROLLBACK")
    r = con.execute("SELECT id FROM users WHERE username='tx_rollback_test'").fetchone()
    chk("transaction rollback works", r is None)
except Exception as e:
    chk("transaction rollback works", False)
con.close()

# === 2. Backup check ===
print("=== 2. Backup check ===")
chk("backup file exists", os.path.exists(BACKUP))
chk(".gitignore exists", os.path.exists(GITIGNORE))
if os.path.exists(GITIGNORE):
    with open(GITIGNORE,"r",encoding="utf-8") as f:
        gi = f.read()
    chk("gitignore covers db/backup", "backup" in gi.lower() or "*.db" in gi or "lobby.db" in gi)

# === 3. Login sync ===
print("=== 3. Login sync ===")
cleanup_users(["p5_sync","p5_new","p5_mig","p5_conc","tx_rollback_test"])

r = db.register("p5_sync","pass123")
chk("register", r["ok"])
r = db.login("p5_sync","pass123")
chk("login", r["ok"])

db.save_player_progress("p5_sync", coins=150, active_skin="skin_starlight", total_steps=80, games_played=5)
db.save_inventory_item("p5_sync","flashlight")
db.save_inventory_item("p5_sync","hammer")
db.save_achievement("p5_sync","first_win")
db.save_achievement("p5_sync","speed_demon")
d = db.get_player_data("p5_sync")
chk("coins=150", d["coins"]==150)
chk("skin=skin_starlight", d["active_skin"]=="skin_starlight")
chk("total_steps=80", d["total_steps"]==80)
chk("games_played=5", d["games_played"]==5)
chk("flashlight owned", "flashlight" in d["inventory"])
chk("hammer owned", "hammer" in d["inventory"])
chk("first_win unlocked", "first_win" in d["achievements"])
chk("speed_demon unlocked", "speed_demon" in d["achievements"])
chk("revision > 0", d["revision"] > 0)

db.register("p5_new","newpass")
d = db.get_player_data("p5_new")
chk("new user coins=0", d["coins"]==0)
chk("new user skin=default", d["active_skin"]=="default")
chk("new user not migrated", d["migrated_from_localstorage"]==0)
chk("new user empty inventory", len(d.get("inventory",[]))==0)
chk("new user revision=0", d["revision"]==0)

d = db.get_player_data("no_such_user_xyz")
chk("non-existent returns None", d is None)

# === 4. One-time migration ===
print("=== 4. One-time migration ===")
db.register("p5_mig","pass456")
d = db.get_player_data("p5_mig")
chk("pre-migrate coins=0", d["coins"]==0)

db.save_player_progress("p5_mig", coins=500, active_skin="skin_ranger", total_steps=200, games_played=10)
db.save_inventory_item("p5_mig","flashlight")
db.save_inventory_item("p5_mig","power_arm")
db.save_achievement("p5_mig","first_win")
con = db._conn()
con.execute("UPDATE users SET migrated_from_localstorage=1 WHERE username=?",("p5_mig",))
con.commit(); con.close()
d = db.get_player_data("p5_mig")
chk("post-migrate coins=500", d["coins"]==500)
chk("post-migrate migrated=1", d["migrated_from_localstorage"]==1)

db.save_inventory_item("p5_mig","flashlight")
db.save_achievement("p5_mig","first_win")
d = db.get_player_data("p5_mig")
chk("idempotent: flashlight still 1", d["inventory"].count("flashlight")==1)
chk("idempotent: first_win still 1", d["achievements"].count("first_win")==1)

# === 5. Save API security (shared IDs + whitelist enforcement) ===
print("=== 5. Save API security ===")
with open(SHARED,"r",encoding="utf-8") as f:
    shared = json.load(f)
VSKINS = set(shared.get("skins",{}).keys())
VITEMS = set(shared.get("items",{}).keys())
VACH   = set(shared.get("achievements",{}).keys())

chk("version field exists", "version" in shared)
chk("default skin in whitelist", "default" in VSKINS)

# Whitelist enforcement: save_inventory_item returns False for invalid IDs
chk("valid item saved (returns True)", db.save_inventory_item("p5_sync","flashlight"))
chk("invalid item rejected (returns False)", not db.save_inventory_item("p5_sync","hacked_item_999"))
chk("valid ach saved (returns True)", db.save_achievement("p5_sync","first_win"))
chk("invalid ach rejected (returns False)", not db.save_achievement("p5_sync","fake_ach_666"))

# Coin clamping: negative -> 0, huge -> MAX_COINS
db.save_player_progress("p5_sync", coins=-999, active_skin="default", total_steps=0, games_played=0)
d = db.get_player_data("p5_sync")
chk("negative coins clamped to 0", d["coins"]==0)
db.save_player_progress("p5_sync", coins=99999999, active_skin="default", total_steps=0, games_played=0)
d = db.get_player_data("p5_sync")
chk("huge coins capped at 999999", d["coins"]==999999)
# Restore
db.save_player_progress("p5_sync", coins=150, active_skin="skin_starlight", total_steps=80, games_played=5)

# Invalid skin falls back to default
db.save_player_progress("p5_sync", coins=150, active_skin="evil_hack_skin", total_steps=80, games_played=5)
d = db.get_player_data("p5_sync")
chk("invalid skin fallback to default", d["active_skin"]=="default")
db.save_player_progress("p5_sync", coins=150, active_skin="skin_starlight", total_steps=80, games_played=5)

# === 6. Concurrent overwrite (optimistic locking) ===
print("=== 6. Concurrent overwrite ===")
db.register("p5_conc","pass789")
r1 = db.save_player_progress("p5_conc", coins=300, active_skin="default", total_steps=0, games_played=0, expected_revision=None)
rev_after = r1["revision"]
chk("initial save returns revision>0", rev_after > 0)

# Browser B tries to save with stale revision=0 (or wrong revision)
r2 = db.save_player_progress("p5_conc", coins=100, active_skin="default", total_steps=0, games_played=0, expected_revision=rev_after - 1)
chk("stale revision rejected", not r2["ok"])

# Browser A saves with correct revision
r3 = db.save_player_progress("p5_conc", coins=300, active_skin="default", total_steps=0, games_played=0, expected_revision=rev_after)
chk("correct revision accepted", r3["ok"])

d = db.get_player_data("p5_conc")
chk("coins preserved at 300 (not overwritten to 100)", d["coins"]==300)

# cleanup
cleanup_users(["p5_sync","p5_new","p5_mig","p5_conc","tx_rollback_test"])

print()
print("=" * 50)
print(f"Results: {PASS} passed, {FAIL} failed")
print("=" * 50)
