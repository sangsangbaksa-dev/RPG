"""게임 데이터 검사. 문제가 없으면 OK 를 찍고 0으로 끝난다.

    python3 tools/validate_data.py
"""
import json
import os
import sys
from collections import deque

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "game", "data")
MAPS = os.path.join(ROOT, "game", "maps")

CHAR_SPRITES = {"player1", "player2", "npc_old_woman", "npc_old_man", "npc_woman", "npc_man", "npc_kid",
                "npc_merchant", "npc_robot", "npc_guard", "npc_scientist", "npc_doctor", "npc_hacker",
                "npc_monk", "npc_fisher", "npc_captain"}
ENEMY_SPRITES = {"rat_drone", "scrap_bot", "mud_crab", "sentry_turret", "raider", "raider_gunner", "bio_slime",
                 "vine_beast", "spore_bat", "sand_worm", "dune_scav", "cryo_ghoul", "frost_drone",
                 "security_mech", "storm_wisp", "boss_pump_king", "boss_mother_vine", "boss_sand_titan",
                 "boss_frost_warden", "boss_storm_core"}
ICONS = {"wrench", "pipe_club", "blade", "plasma_katana", "pulse_pistol", "pulse_rifle", "rail_gun", "jacket",
         "armor_light", "armor_heavy", "exo_suit", "medkit", "stim", "ration", "battery", "keycard", "chip",
         "scrap", "data_shard", "flower", "coin", "lamp", "fuse", "seed", "crystal", "map", "letter", "generic"}
MUSIC = {"title", "town", "dungeon", "wild", "boss", "final", "ending"}
ITEM_TYPES = {"weapon", "gun", "armor", "consumable", "key", "material"}
AI = {"melee", "ranged", "charger", "turret", "boss"}
COND_KEYS = {"flag", "not_flag", "quest_active", "quest_ready", "quest_done", "has_item", "level"}
ACTION_KEYS = {"set_flag", "give_item", "take_item", "start_quest", "complete_quest", "heal", "shop",
               "give_credits", "teleport", "end_game", "n"}

errors = []


def err(msg):
    errors.append(msg)


def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:  # noqa: BLE001
        err("%s: JSON 오류 %s" % (os.path.relpath(path, ROOT), e))
        return None


tiles = load(os.path.join(DATA, "tiles.json"))
TILE_CHARS = {t["char"] for t in tiles["tiles"]}
SOLID = {t["char"] for t in tiles["tiles"] if t["solid"]}

dialogs = load(os.path.join(DATA, "dialogs.json")) or {}
quests = load(os.path.join(DATA, "quests.json")) or {}
enemies = load(os.path.join(DATA, "enemies.json")) or {}
items = load(os.path.join(DATA, "items.json")) or {}
shops = load(os.path.join(DATA, "shops.json")) or {}
story = load(os.path.join(DATA, "story.json")) or {}

maps = {}
for fn in sorted(os.listdir(MAPS)):
    if fn.endswith(".json"):
        m = load(os.path.join(MAPS, fn))
        if m is not None:
            if m.get("id") != fn[:-5]:
                err("%s: id 가 파일 이름과 다름" % fn)
            maps[m.get("id", fn[:-5])] = m

flags_set = {"prologue_done"}   # 엔진(world.gd 도입 전투)이 세운다
flags_needed = []  # (where, flag)
npc_ids = set()


def check_cond(where, cond):
    if not isinstance(cond, dict):
        err("%s: 조건이 객체가 아님" % where)
        return
    for k, v in cond.items():
        if k not in COND_KEYS:
            err("%s: 모르는 조건 %s" % (where, k))
        elif k in ("quest_active", "quest_ready", "quest_done") and v not in quests:
            err("%s: 없는 퀘스트 %s" % (where, v))
        elif k == "has_item" and v not in items:
            err("%s: 없는 아이템 %s" % (where, v))
        elif k == "flag":
            flags_needed.append((where, v))


def walk(m, x, y):
    rows = m["rows"]
    return 0 <= y < len(rows) and 0 <= x < len(rows[y]) and rows[y][x] not in SOLID


def reach(m, sx, sy):
    seen = {(sx, sy)}
    q = deque([(sx, sy)])
    while q:
        x, y = q.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            n = (x + dx, y + dy)
            if n not in seen and walk(m, *n):
                seen.add(n)
                q.append(n)
    return seen


# ---------------------------------------------------------------- 적, 아이템, 상점, 퀘스트
for eid, e in enemies.items():
    for k in ("name", "sprite", "hp", "atk", "def", "speed", "xp", "credits", "ai", "range", "cooldown", "size",
              "drops", "on_death_flag", "boss"):
        if k not in e:
            err("enemy %s: %s 없음" % (eid, k))
    if e.get("sprite") not in ENEMY_SPRITES:
        err("enemy %s: 없는 그림 %s" % (eid, e.get("sprite")))
    if e.get("ai") not in AI:
        err("enemy %s: 모르는 ai %s" % (eid, e.get("ai")))
    for d in e.get("drops", []):
        if d[0] not in items:
            err("enemy %s: 없는 드롭 %s" % (eid, d[0]))
        if not 0 < d[1] <= 1:
            err("enemy %s: 드롭 확률 이상 %s" % (eid, d))
    if e.get("on_death_flag"):
        flags_set.add(e["on_death_flag"])

for iid, it in items.items():
    if it.get("type") not in ITEM_TYPES:
        err("item %s: 모르는 종류 %s" % (iid, it.get("type")))
    if it.get("icon") not in ICONS:
        err("item %s: 없는 아이콘 %s" % (iid, it.get("icon")))
    for k in ("name", "atk", "def", "heal", "energy", "price", "desc"):
        if k not in it:
            err("item %s: %s 없음" % (iid, k))

for sid, s in shops.items():
    for i in s.get("sells", []):
        if i not in items:
            err("shop %s: 없는 아이템 %s" % (sid, i))

for qid, q in quests.items():
    t = q.get("type")
    if t not in ("kill", "collect", "talk"):
        err("quest %s: 모르는 종류 %s" % (qid, t))
    if t == "kill" and q.get("target") not in enemies:
        err("quest %s: 없는 적 %s" % (qid, q.get("target")))
    if t == "collect" and q.get("target") not in items:
        err("quest %s: 없는 아이템 %s" % (qid, q.get("target")))
    for it in q.get("reward", {}).get("items", []):
        if it[0] not in items:
            err("quest %s: 없는 보상 %s" % (qid, it[0]))

# ---------------------------------------------------------------- 대화
started = set()
completed = set()
for did, d in dialogs.items():
    if not d.get("lines"):
        err("dialog %s: 대사 없음" % did)
    for c in d.get("choices", []):
        if c.get("goto") not in dialogs:
            err("dialog %s: 없는 goto %s" % (did, c.get("goto")))
    for a in d.get("actions", []):
        for k, v in a.items():
            if k not in ACTION_KEYS:
                err("dialog %s: 모르는 행동 %s" % (did, k))
        if "set_flag" in a:
            flags_set.add(a["set_flag"])
        for k in ("give_item", "take_item"):
            if k in a and a[k] not in items:
                err("dialog %s: 없는 아이템 %s" % (did, a[k]))
        for k in ("start_quest", "complete_quest"):
            if k in a:
                if a[k] not in quests:
                    err("dialog %s: 없는 퀘스트 %s" % (did, a[k]))
                (started if k == "start_quest" else completed).add(a[k])
        if "shop" in a and a["shop"] not in shops:
            err("dialog %s: 없는 상점 %s" % (did, a["shop"]))
        if "teleport" in a:
            t = a["teleport"]
            if t.get("map") not in maps:
                err("dialog %s: 없는 맵 %s" % (did, t.get("map")))
            elif not walk(maps[t["map"]], t["x"], t["y"]):
                err("dialog %s: 순간이동 자리가 막힘" % did)

for qid in quests:
    if qid not in started:
        err("quest %s: 시작하는 대화가 없음" % qid)
    if qid not in completed:
        err("quest %s: 끝내는 대화가 없음" % qid)

# ---------------------------------------------------------------- 맵
referenced_dialogs = set()
for mid, m in maps.items():
    rows = m.get("rows", [])
    if not rows:
        err("map %s: rows 없음" % mid)
        continue
    w, h = len(rows[0]), len(rows)
    if not (30 <= w <= 56 and 20 <= h <= 36):
        err("map %s: 크기 %dx%d 범위 밖" % (mid, w, h))
    for y, r in enumerate(rows):
        if len(r) != w:
            err("map %s: %d행 길이 %d (기대 %d)" % (mid, y, len(r), w))
        bad = set(r) - TILE_CHARS
        if bad:
            err("map %s: %d행 모르는 타일 %s" % (mid, y, "".join(sorted(bad))))
    if any(len(r) != w for r in rows):
        continue  # 행 길이가 어긋나면 좌표 검사가 의미 없다
    if m.get("music") not in MUSIC:
        err("map %s: 없는 음악 %s" % (mid, m.get("music")))
    exit_pts = {(e["x"], e["y"]) for e in m.get("exits", [])}
    for y in range(h):
        for x in range(w):
            if (x in (0, w - 1) or y in (0, h - 1)) and rows[y][x] not in SOLID and (x, y) not in exit_pts:
                err("map %s: 테두리 %d,%d 이 뚫려 있음(출구 아님)" % (mid, x, y))

    def on_floor(kind, o):
        x, y = o.get("x"), o.get("y")
        if not walk(m, x, y):
            err("map %s: %s %s 자리 %s,%s 가 막혔거나 밖" % (mid, kind, o.get("id", o.get("type", "")), x, y))

    ps = m.get("player_start")
    if not ps or not walk(m, *ps):
        err("map %s: player_start 가 막힘" % mid)
    for n in m.get("npcs", []):
        on_floor("npc", n)
        if n["id"] in npc_ids:
            err("map %s: npc id 중복 %s" % (mid, n["id"]))
        npc_ids.add(n["id"])
        if n.get("sprite") not in CHAR_SPRITES:
            err("map %s: npc %s 없는 그림 %s" % (mid, n["id"], n.get("sprite")))
        for i, entry in enumerate(n.get("dialog", [])):
            referenced_dialogs.add(entry.get("id"))
            if entry.get("id") not in dialogs:
                err("map %s: npc %s 없는 대화 %s" % (mid, n["id"], entry.get("id")))
            if "if" in entry:
                check_cond("map %s npc %s" % (mid, n["id"]), entry["if"])
            elif i != len(n["dialog"]) - 1:
                err("map %s: npc %s 조건 없는 대화가 마지막이 아님" % (mid, n["id"]))
    for e in m.get("enemies", []):
        on_floor("enemy", e)
        if e.get("type") not in enemies:
            err("map %s: 없는 적 %s" % (mid, e.get("type")))
    for c in m.get("chests", []):
        on_floor("chest", c)
        if c.get("item") not in items:
            err("map %s: 상자 %s 없는 아이템 %s" % (mid, c.get("id"), c.get("item")))
    for s in m.get("signs", []):
        on_floor("sign", s)
    for t in m.get("triggers", []):
        referenced_dialogs.add(t.get("dialog"))
        if t.get("dialog") not in dialogs:
            err("map %s: 트리거 없는 대화 %s" % (mid, t.get("dialog")))
        if "if" in t:
            check_cond("map %s trigger" % mid, t["if"])
        if not any(walk(m, x, y) for x in range(t["x"], t["x"] + t["w"]) for y in range(t["y"], t["y"] + t["h"])):
            err("map %s: 트리거 영역에 걸을 땅이 없음" % mid)
    for e in m.get("exits", []):
        on_floor("exit", e)
        x, y = e["x"], e["y"]
        if not (x in (0, w - 1) or y in (0, h - 1) or rows[y][x] in "DO"):
            err("map %s: 출구 %d,%d 가 가장자리나 문 위가 아님" % (mid, x, y))
        if e.get("to") not in maps:
            err("map %s: 출구가 없는 맵 %s 로 감" % (mid, e.get("to")))
            continue
        t = maps[e["to"]]
        if not walk(t, e.get("tx", -1), e.get("ty", -1)):
            err("map %s: 출구 도착점 %s %s,%s 이 막힘" % (mid, e["to"], e.get("tx"), e.get("ty")))
        back = [b for b in t.get("exits", []) if b.get("to") == mid]
        if not back:
            err("map %s: %s 에서 돌아오는 출구가 없음" % (mid, e["to"]))
        elif not any(abs(b["x"] - e["tx"]) + abs(b["y"] - e["ty"]) == 1 for b in back):
            err("map %s: 도착점 %s,%s 이 %s 의 돌아오는 출구 옆이 아님" % (mid, e["tx"], e["ty"], e["to"]))
        if e.get("requires_flag"):
            flags_needed.append(("map %s exit" % mid, e["requires_flag"]))

# 걸어서 닿는지: 맵에 들어오는 모든 자리에서 출구와 npc 까지
arrivals = {mid: [] for mid in maps}
if story.get("start_map") in maps:
    arrivals[story["start_map"]].append(tuple(maps[story["start_map"]]["player_start"]))
for mid, m in maps.items():
    for e in m.get("exits", []):
        if e.get("to") in arrivals:
            arrivals[e["to"]].append((e["tx"], e["ty"]))
for mid, pts in arrivals.items():
    m = maps[mid]
    for p in pts:
        if not walk(m, *p):
            continue
        r = reach(m, *p)
        for e in m.get("exits", []):
            if (e["x"], e["y"]) not in r:
                err("map %s: %s 에서 출구 %d,%d 에 걸어서 못 감" % (mid, p, e["x"], e["y"]))
        for n in m.get("npcs", []):
            if (n["x"], n["y"]) not in r:
                err("map %s: %s 에서 npc %s 에 걸어서 못 감" % (mid, p, n["id"]))
        for c in m.get("chests", []):
            # 상자는 옆 칸까지만 가면 열 수 있다
            if not any((c["x"] + dx, c["y"] + dy) in r for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1))):
                err("map %s: 상자 %s 에 못 감" % (mid, c["id"]))

# talk 퀘스트 대상 npc
for qid, q in quests.items():
    if q.get("type") == "talk" and q.get("target") not in npc_ids:
        err("quest %s: 없는 npc %s" % (qid, q.get("target")))

# 플래그
for where, f in flags_needed:
    if f not in flags_set:
        err("%s: 플래그 %s 를 세우는 곳이 없음" % (where, f))

# 스토리
if story.get("start_map") not in maps:
    err("story: start_map %s 없음" % story.get("start_map"))
for k in ("title", "chapters", "ending", "intro"):
    if not story.get(k):
        err("story: %s 없음" % k)
for ch in story.get("chapters", []):
    if ch.get("flag_done") not in flags_set:
        err("story: 장 %s 의 flag_done %s 를 세우는 곳이 없음" % (ch.get("id"), ch.get("flag_done")))
if not any(any("end_game" in a for a in d.get("actions", [])) for d in dialogs.values()):
    err("dialogs: end_game 이 없음")

# 시작 맵에서 출구로 모든 맵에 닿는지
if story.get("start_map") in maps:
    seen = {story["start_map"]}
    q = deque(seen)
    while q:
        cur = q.popleft()
        for e in maps[cur].get("exits", []):
            if e.get("to") in maps and e["to"] not in seen:
                seen.add(e["to"])
                q.append(e["to"])
    for mid in maps:
        if mid not in seen:
            err("map %s: 시작 맵에서 닿지 않음" % mid)

# 쓰이지 않는 대화(경고만)
reachable = set()
stack = [d for d in referenced_dialogs if d in dialogs]
while stack:
    d = stack.pop()
    if d in reachable:
        continue
    reachable.add(d)
    stack.extend(c["goto"] for c in dialogs[d].get("choices", []) if c.get("goto") in dialogs)
unused = sorted(set(dialogs) - reachable)

if errors:
    for e in errors:
        print("ERROR", e)
    print("%d errors" % len(errors))
    sys.exit(1)
if unused:
    print("note: npc나 트리거에서 닿지 않는 대화 %d개: %s" % (len(unused), ", ".join(unused)))
print("OK  maps %d, dialogs %d, quests %d, enemies %d, items %d, shops %d" % (
    len(maps), len(dialogs), len(quests), len(enemies), len(items), len(shops)))
