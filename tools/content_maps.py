"""맵 배치. build_content.py 가 불러 쓴다.

맵은 손으로 그린 문자열 대신 방, 통로, 다리를 깎아 만든다.
장식은 연결성을 깨지 않는 자리에만 놓는다.
"""
import json
import os
import random
import zlib
from collections import deque

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TILES = json.load(open(os.path.join(ROOT, "game", "data", "tiles.json"), encoding="utf-8"))
SOLID = {t["char"] for t in TILES["tiles"] if t["solid"]}


class Map:
    def __init__(self, mid, name, w, h, music, fill="#", dark=False):
        self.id, self.name, self.w, self.h, self.music, self.dark = mid, name, w, h, music, dark
        self.g = [[fill] * w for _ in range(h)]
        self.npcs, self.enemies, self.exits, self.chests, self.signs, self.triggers = [], [], [], [], [], []
        self.start = None

    def rect(self, x0, y0, x1, y1, ch):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                self.g[y][x] = ch

    def at(self, x, y, ch):
        self.g[y][x] = ch

    def npc(self, nid, name, sprite, x, y, dialog, wander=False):
        self.npcs.append({"id": nid, "name": name, "sprite": sprite, "x": x, "y": y,
                          "dialog": dialog, "wander": wander})

    def foe(self, kind, *pts):
        for x, y in pts:
            self.enemies.append({"type": kind, "x": x, "y": y})

    def exit(self, x, y, to, req=None, locked=None):
        e = {"x": x, "y": y, "to": to}
        if req:
            e["requires_flag"] = req
            e["locked_text"] = locked or "아직은 지나갈 수 없다."
        self.exits.append(e)

    def chest(self, cid, x, y, item, n=1):
        self.chests.append({"id": cid, "x": x, "y": y, "item": item, "n": n})

    def sign(self, x, y, text):
        self.signs.append({"x": x, "y": y, "text": text})

    def walk(self, x, y):
        return 0 <= x < self.w and 0 <= y < self.h and self.g[y][x] not in SOLID

    def reach(self, sx, sy):
        seen = {(sx, sy)}
        q = deque([(sx, sy)])
        while q:
            x, y = q.popleft()
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                n = (x + dx, y + dy)
                if n not in seen and self.walk(*n):
                    seen.add(n)
                    q.append(n)
        return seen

    def keypoints(self):
        pts = [(e["x"], e["y"]) for e in self.exits]
        pts += [(n["x"], n["y"]) for n in self.npcs]
        pts += [(c["x"], c["y"]) for c in self.chests]
        pts += [(s["x"], s["y"]) for s in self.signs]
        pts += [(e["x"], e["y"]) for e in self.enemies]
        if self.start:
            pts.append(tuple(self.start))
        return pts

    def deco(self, ch, n, on, area=None, seed=0):
        """장식 n개. 키 지점과 그 이웃은 피하고, 연결이 끊기면 되돌린다."""
        rnd = random.Random(zlib.crc32(("%s|%s|%d" % (self.id, ch, seed)).encode()))
        x0, y0, x1, y1 = area or (1, 1, self.w - 2, self.h - 2)
        keys = self.keypoints()
        ban = set()
        for kx, ky in keys:
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    ban.add((kx + dx, ky + dy))
        cands = [(x, y) for y in range(y0, y1 + 1) for x in range(x0, x1 + 1)
                 if self.g[y][x] == on and (x, y) not in ban]
        rnd.shuffle(cands)
        anchor = keys[0]
        placed = 0
        for x, y in cands:
            if placed >= n:
                break
            old = self.g[y][x]
            self.g[y][x] = ch
            r = self.reach(*anchor)
            if all(k in r for k in keys):
                placed += 1
            else:
                self.g[y][x] = old

    def to_json(self):
        d = {"id": self.id, "name": self.name, "music": self.music, "dark": self.dark,
             "rows": ["".join(r) for r in self.g], "player_start": list(self.start or self._entry()),
             "npcs": self.npcs, "enemies": self.enemies, "exits": self.exits,
             "chests": self.chests, "signs": self.signs, "triggers": self.triggers}
        return d

    def _entry(self):
        e = self.exits[0]
        return inward(self, e["x"], e["y"])


def inward(m, x, y):
    if x == 0:
        return (1, y)
    if x == m.w - 1:
        return (m.w - 2, y)
    if y == 0:
        return (x, 1)
    if y == m.h - 1:
        return (x, m.h - 2)
    for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        if m.walk(x + dx, y + dy):
            return (x + dx, y + dy)
    raise ValueError("no inward tile for exit %s %d,%d" % (m.id, x, y))


def link(maps):
    """각 출구의 도착 좌표를 상대 맵의 되돌아오는 출구 바로 안쪽으로 맞춘다."""
    for m in maps.values():
        for e in m.exits:
            t = maps[e["to"]]
            back = [b for b in t.exits if b["to"] == m.id]
            if not back:
                raise ValueError("%s -> %s has no return exit" % (m.id, t.id))
            tx, ty = inward(t, back[0]["x"], back[0]["y"])
            e["tx"], e["ty"] = tx, ty


# ---------------------------------------------------------------- 1장
def mulbit():
    m = Map("mulbit", "물빛동", 46, 30, "town", fill="~")
    # 서쪽 데크: 집과 의원
    m.rect(2, 9, 14, 21, ":")
    m.rect(3, 9, 8, 12, "B"); m.at(5, 12, "D"); m.at(4, 10, "W"); m.at(7, 10, "W")
    m.rect(10, 9, 13, 11, "B"); m.at(11, 11, "D"); m.at(10, 9, "C")
    m.at(13, 13, "z")
    m.rect(15, 15, 17, 16, "b")
    # 가운데 시장
    m.rect(18, 8, 31, 22, ":")
    m.rect(18, 15, 31, 16, "_")
    m.rect(19, 8, 24, 10, "B"); m.at(24, 8, "P"); m.at(20, 9, "W"); m.at(23, 9, "W")
    m.rect(20, 11, 23, 11, "k")
    m.rect(28, 8, 31, 10, "B"); m.at(31, 8, "C"); m.at(29, 9, "W")
    m.at(30, 11, "v"); m.at(31, 11, "v")
    # 북쪽 반장 사무실
    m.rect(24, 6, 25, 7, "b")
    m.rect(19, 1, 33, 5, ":")
    m.rect(20, 1, 24, 3, "B"); m.at(22, 3, "D"); m.at(21, 2, "W")
    m.rect(29, 1, 32, 2, "p")
    m.at(27, 0, "b")
    # 동쪽 지하철 입구
    m.rect(32, 12, 34, 13, "b")
    m.rect(35, 9, 44, 21, ":")
    m.rect(39, 9, 44, 12, "R"); m.at(41, 12, "D"); m.at(44, 9, "P")
    m.rect(36, 16, 45, 16, "_")
    # 남쪽 선착장
    m.rect(24, 23, 25, 24, "b")
    m.rect(15, 25, 35, 28, ",")
    m.at(19, 28, "c"); m.at(33, 28, "c")

    m.start = (8, 18)
    m.triggers.append({"x": 6, "y": 17, "w": 5, "h": 3, "once": True, "dialog": "intro_cut",
                       "if": {"flag": "prologue_done", "not_flag": "seen_intro"}})
    m.exit(45, 16, "subway1", "got_lamp", "계단 아래가 새까맣다. 불빛 없이 내려갔다간 발목부터 젖는다.")
    m.exit(27, 0, "canal_road", "pump_down", "수로길 수문이 닫혀 있다. 지하철 배수 펌프가 돌아야 물이 빠진다.")

    m.npc("ma_banjang", "마 반장", "npc_man", 26, 4, [
        {"if": {"quest_done": "mq02"}, "id": "ma_after"},
        {"if": {"quest_ready": "mq02"}, "id": "ma_report"},
        {"if": {"quest_active": "mq02"}, "id": "ma_wait"},
        {"if": {"quest_active": "mq01"}, "id": "ma_first"},
        {"id": "ma_first_b"}])
    m.npc("grandma_ok", "옥 할머니", "npc_old_woman", 4, 16, side_entries("s01"))
    m.npc("danbi", "단비", "npc_kid", 27, 19, side_entries("s02"), wander=True)
    m.npc("fisher_gil", "길 씨", "npc_fisher", 30, 26, side_entries("s03"))
    m.npc("sundeok", "순덕 이모", "npc_merchant", 21, 12, [{"id": "sundeok_shop"}])
    m.npc("doctor_han", "한 선생", "npc_doctor", 12, 14, [{"id": "han_heal"}])
    m.npc("ttor", "또르", "npc_robot", 38, 19, [
        {"if": {"flag": "pump_down"}, "id": "ttor_after"}, {"id": "ttor_default"}], wander=True)
    m.chest("mulbit_c1", 3, 20, "ration", 3)
    m.chest("mulbit_c2", 16, 27, "battery", 2)
    m.sign(7, 14, "물빛동 3번 데크. 밤 열 시부터 전기 끊김. 냉장고 문 열지 마세요.")
    m.sign(28, 12, "물빛 시장. 외상은 반장님 허락 받고.")
    m.sign(41, 14, "구 6호선 망원역. 출입 금지(라고 써 있지만 다들 드나든다).")
    m.deco("x", 6, ":", seed=1)
    m.deco("i", 5, ":", seed=2)
    m.deco("y", 3, ":", seed=3)
    return m


def subway1():
    m = Map("subway1", "침수 지하철 1구간", 48, 28, "dungeon", dark=True)
    m.rect(1, 2, 11, 9, "."); m.at(0, 5, ".")
    m.rect(12, 5, 17, 6, ",")
    m.rect(18, 2, 30, 9, ",")
    for x, y in ((21, 4), (27, 4), (21, 7), (27, 7)):
        m.at(x, y, "p")
    m.rect(24, 10, 25, 15, "=")
    m.rect(5, 16, 41, 23, ".")
    m.rect(12, 18, 16, 21, "~"); m.rect(28, 17, 31, 20, "~")
    m.rect(2, 11, 8, 13, "."); m.rect(5, 14, 5, 15, ".")
    m.rect(31, 5, 33, 5, ","); m.rect(34, 2, 44, 9, ".")
    m.rect(42, 20, 47, 20, ".")
    m.exit(0, 5, "mulbit")
    m.exit(47, 20, "subway2")
    m.foe("rat_drone", (8, 4), (15, 6), (22, 8), (10, 20))
    m.foe("scrap_bot", (36, 5), (40, 8), (20, 19))
    m.foe("mud_crab", (11, 17), (18, 22), (33, 22), (38, 18))
    m.chest("sub1_c1", 43, 3, "flower", 1)
    m.chest("sub1_c2", 3, 12, "medkit", 2)
    m.chest("sub1_c3", 40, 23, "pipe_club", 1)
    m.sign(3, 3, "수위 표시: 2087 ▶ 2093 ▶ 2099. 더 표시할 벽이 없다.")
    m.deco("u", 10, ".", seed=1)
    m.deco("x", 5, ".", seed=2)
    return m


def subway2():
    m = Map("subway2", "배수 펌프실", 40, 24, "boss", dark=True)
    m.at(0, 12, "."); m.rect(1, 8, 12, 16, ".")
    m.rect(13, 11, 15, 13, ",")
    m.rect(16, 3, 37, 20, ".")
    for x, y in ((20, 6), (32, 6), (20, 16), (32, 16)):
        m.rect(x, y, x + 1, y + 1, "p")
    m.rect(35, 3, 37, 4, "~")
    m.exit(0, 12, "subway1")
    m.foe("rat_drone", (5, 10), (9, 14), (18, 5))
    m.foe("scrap_bot", (11, 9), (18, 18), (34, 19))
    m.foe("boss_pump_king", (30, 12))
    m.chest("sub2_c1", 36, 19, "stim", 1)
    m.sign(2, 9, "배수 펌프 3호기. 함부로 손대지 마시오. 서울교통 2091.")
    m.deco("u", 6, ".", area=(1, 8, 12, 16), seed=1)
    return m


# ---------------------------------------------------------------- 2장
def canal_road():
    m = Map("canal_road", "수로길", 50, 24, "wild", fill="~")
    m.rect(7, 18, 14, 22, ":"); m.at(10, 23, ":")
    m.rect(7, 14, 30, 17, "_")
    m.rect(2, 9, 8, 14, ":")
    m.rect(31, 15, 35, 16, "b")
    m.rect(36, 11, 46, 20, ":")
    m.rect(38, 21, 44, 22, ",")
    m.rect(40, 7, 41, 10, "b")
    m.rect(20, 3, 46, 6, "_")
    m.rect(3, 3, 19, 6, ",")
    m.rect(40, 1, 41, 2, "_"); m.at(40, 0, "_")
    for x, y in ((12, 15), (20, 16), (26, 14), (28, 5), (36, 3)):
        m.at(x, y, "c")
    m.exit(10, 23, "mulbit")
    m.exit(40, 0, "mapo_market")
    m.foe("raider", (25, 4), (33, 5), (12, 4))
    m.foe("scrap_bot", (18, 15), (28, 16))
    m.foe("mud_crab", (40, 14), (44, 18))
    m.foe("bio_slime", (38, 19), (5, 11))
    m.foe("rat_drone", (15, 16), (44, 12))
    m.chest("canal_c1", 43, 22, "fuse", 1)
    m.chest("canal_c2", 4, 4, "fuse", 1)
    m.chest("canal_c3", 3, 10, "seed", 1)
    m.chest("canal_c4", 17, 3, "stim", 1)
    m.sign(9, 19, "마포 방면 수로길. 수문 열린 날만 통행.")
    m.deco("i", 4, "_", seed=1)
    m.deco("x", 4, ":", seed=2)
    return m


def mapo_market():
    m = Map("mapo_market", "옛 마포 시장", 44, 30, "town")
    m.rect(2, 2, 41, 27, ":")
    m.rect(2, 13, 41, 15, "_")
    m.rect(2, 2, 41, 3, "B")
    for x in range(4, 40, 5):
        m.at(x, 2, "W")
    m.at(13, 3, "P"); m.at(30, 3, "C")
    for x0 in (6, 16, 26):
        m.rect(x0, 5, x0 + 6, 5, "k")
    m.rect(2, 24, 14, 27, "B"); m.rect(30, 24, 41, 27, "B")
    m.at(6, 24, "W"); m.at(35, 24, "W")
    m.rect(21, 28, 23, 28, ":"); m.at(22, 29, ":")
    m.at(42, 8, "."); m.at(43, 8, "D")
    m.at(1, 20, ":"); m.at(0, 20, ":")
    m.exit(22, 29, "canal_road")
    m.exit(43, 8, "greenhouse", "greenhouse_open", "온실 문에 녹슨 전자 자물쇠가 걸려 있다. 출입 카드가 있어야 한다.")
    m.exit(0, 20, "landfill_camp", "vine_down", "남쪽 매립지로 가는 길. 황 회장이 '아직 아니다' 하고 줄을 쳐 놨다.")
    m.npc("hwang", "황 회장", "npc_woman", 21, 9, [
        {"if": {"quest_done": "mq05"}, "id": "hw_after"},
        {"if": {"quest_ready": "mq05"}, "id": "hw_vine_report"},
        {"if": {"quest_active": "mq05"}, "id": "hw_vine_wait"},
        {"if": {"quest_ready": "mq04"}, "id": "hw_fuse_report"},
        {"if": {"quest_active": "mq04"}, "id": "hw_fuse_wait"},
        {"if": {"quest_active": "mq03"}, "id": "hw_meet"},
        {"id": "hw_default"}])
    m.npc("noodle_park", "박 사장", "npc_man", 9, 6, side_entries("s04"))
    m.npc("guard_kang", "강 씨", "npc_guard", 38, 10, side_entries("s05"))
    m.npc("minjae", "민재", "npc_hacker", 34, 20, side_entries("s06"), wander=True)
    m.npc("monk_haeun", "해운 스님", "npc_monk", 6, 19, side_entries("s07"))
    m.npc("mapo_merchant", "고 씨네 잡화", "npc_merchant", 19, 6, [{"id": "mapo_shop_talk"}])
    m.npc("mapo_doctor", "약방 할아버지", "npc_doctor", 29, 6, [{"id": "mapo_heal"}])
    m.chest("mapo_c1", 40, 22, "fuse", 1)
    m.chest("mapo_c2", 3, 22, "ration", 3)
    m.sign(22, 12, "옛 마포 농수산물시장. 지금은 물 위 시장.")
    m.deco("x", 8, ":", seed=1)
    m.deco("v", 3, ":", area=(2, 16, 41, 23), seed=2)
    m.deco("i", 4, "_", seed=3)
    return m


def greenhouse():
    m = Map("greenhouse", "바이오 온실 B동", 46, 30, "dungeon", fill="L")
    m.at(0, 15, "l"); m.rect(1, 12, 8, 18, "l")
    m.rect(9, 14, 20, 16, "l")
    m.rect(10, 2, 24, 12, "g"); m.rect(14, 13, 15, 13, "l")
    m.rect(10, 18, 24, 27, "g"); m.rect(14, 17, 15, 17, "l")
    m.rect(2, 2, 7, 8, "l"); m.rect(8, 5, 9, 5, "l")
    m.rect(21, 14, 30, 16, "l")
    m.rect(31, 2, 44, 27, "g")
    m.rect(31, 9, 37, 9, "G"); m.rect(31, 21, 37, 21, "G")
    m.exit(0, 15, "mapo_market")
    m.foe("bio_slime", (12, 5), (18, 24), (26, 15))
    m.foe("vine_beast", (20, 8), (12, 21), (34, 24))
    m.foe("spore_bat", (16, 10), (22, 25), (34, 6), (42, 25))
    m.foe("boss_mother_vine", (40, 15))
    m.chest("green_c1", 3, 3, "letter", 1)
    m.chest("green_c2", 23, 3, "seed", 1)
    m.chest("green_c3", 11, 26, "seed", 1)
    m.chest("green_c4", 6, 7, "medkit", 2)
    m.sign(2, 13, "서울 시민 식량 온실 B동. 2094년부터 자동 관리.")
    m.deco("t", 14, "g", area=(10, 2, 24, 12), seed=1)
    m.deco("t", 14, "g", area=(10, 18, 24, 27), seed=2)
    m.deco("t", 20, "g", area=(31, 2, 44, 27), seed=3)
    m.deco("y", 4, "l", seed=4)
    return m


# ---------------------------------------------------------------- 3장
def landfill_camp():
    m = Map("landfill_camp", "모래섬 캠프", 40, 26, "town", fill="R")
    m.rect(2, 2, 37, 23, "s")
    m.rect(0, 12, 1, 12, "_"); m.rect(2, 12, 37, 12, "_"); m.rect(38, 12, 39, 12, "_")
    m.rect(20, 24, 20, 25, "s")
    m.rect(4, 3, 11, 4, "R"); m.at(7, 4, "D")
    m.rect(27, 3, 34, 4, "B"); m.at(30, 4, "D"); m.at(28, 3, "W")
    m.rect(29, 17, 31, 17, "k")
    m.rect(3, 21, 9, 23, "u")
    m.exit(39, 12, "mapo_market")
    m.exit(20, 25, "landfill")
    m.exit(0, 12, "cryo_gate", "titan_down", "서쪽 냉동 보관소 길. 모래 거인이 길목을 파헤쳐 놨다.")
    m.npc("gwak", "곽 대장", "npc_guard", 20, 8, [
        {"if": {"quest_done": "mq08"}, "id": "gw_after"},
        {"if": {"quest_ready": "mq08"}, "id": "gw_titan_report"},
        {"if": {"quest_active": "mq08"}, "id": "gw_titan_wait"},
        {"if": {"quest_ready": "mq07"}, "id": "gw_scav_report"},
        {"if": {"quest_active": "mq07"}, "id": "gw_scav_wait"},
        {"if": {"quest_active": "mq06"}, "id": "gw_meet"},
        {"id": "gw_default"}])
    m.npc("tak", "탁 영감", "npc_old_man", 8, 6, side_entries("s08"))
    m.npc("doctor_moon", "문 선생", "npc_doctor", 31, 6, side_entries("s09", heal=True))
    m.npc("captain_yeo", "여 선장", "npc_captain", 8, 19, side_entries("s10"))
    m.npc("camp_merchant", "보급 담당 은지", "npc_merchant", 30, 18, [{"id": "camp_shop_talk"}])
    m.chest("camp_c1", 36, 22, "medkit", 2)
    m.sign(22, 13, "임시 캠프 '모래섬'. 물은 한 사람 하루 두 바가지.")
    m.deco("x", 8, "s", seed=1)
    m.deco("c", 3, "s", seed=2)
    m.deco("i", 3, "s", seed=3)
    return m


def landfill():
    m = Map("landfill", "남쪽 매립지", 54, 34, "wild", fill="r")
    m.rect(2, 2, 51, 31, "s"); m.rect(20, 0, 20, 1, "s")
    m.rect(10, 8, 24, 8, "R"); m.rect(30, 14, 30, 26, "R")
    m.rect(36, 6, 48, 6, "R"); m.rect(6, 20, 18, 20, "R")
    m.rect(40, 20, 46, 24, "u")
    m.rect(52, 26, 53, 26, "s")
    m.exit(20, 0, "landfill_camp")
    m.exit(53, 26, "landfill_pit", "pit_route", "구덩이로 내려가는 비탈. 곽 대장 말로는 아직 모래가 덜 굳었다.")
    m.foe("sand_worm", (12, 14), (28, 28), (44, 10), (40, 28))
    m.foe("dune_scav", (24, 4), (8, 26), (34, 20), (48, 16), (18, 12))
    m.foe("raider_gunner", (26, 22), (38, 8), (46, 30))
    m.foe("raider_chief", (48, 24))
    m.chest("land_c1", 4, 30, "stim", 2)
    m.chest("land_c2", 50, 3, "big_battery", 2)
    m.chest("land_c3", 14, 4, "scrap", 5)
    m.chest("land_c4", 3, 3, "armor_light", 1)
    m.sign(21, 3, "매립 3구역. 2070년대 서울 쓰레기, 여기서 잠듦.")
    m.deco("r", 45, "s", seed=1)
    m.deco("c", 8, "s", seed=2)
    m.deco("u", 25, "s", seed=3)
    return m


def landfill_pit():
    m = Map("landfill_pit", "모래 구덩이", 32, 22, "boss", fill="r")
    m.at(0, 11, "s"); m.rect(1, 9, 6, 13, "s")
    m.rect(7, 2, 29, 19, "s")
    m.rect(15, 8, 19, 13, "u")
    m.exit(0, 11, "landfill")
    m.foe("dune_scav", (10, 4), (10, 17))
    m.foe("boss_sand_titan", (23, 11))
    m.sign(2, 10, "여기서부터는 모래가 움직인다.")
    m.deco("r", 8, "s", area=(7, 2, 29, 19), seed=1)
    return m


# ---------------------------------------------------------------- 4장
def cryo_gate():
    m = Map("cryo_gate", "냉동 보관소 정문", 38, 24, "town", fill="L")
    m.rect(2, 2, 35, 21, "f")
    m.rect(4, 3, 8, 3, "Q"); m.rect(28, 3, 32, 3, "Q")
    m.rect(36, 12, 37, 12, "f"); m.rect(0, 12, 1, 12, "f")
    m.at(19, 1, "f"); m.at(19, 0, "D")
    m.at(14, 6, "T"); m.at(24, 6, "T")
    m.exit(37, 12, "landfill_camp")
    m.exit(19, 0, "cryo_vault", "cryo_talked", "두꺼운 철문. 문지기 도 씨가 손을 내젓는다.")
    m.exit(0, 12, "tower_base", "warden_down", "기상탑 가는 통로. 보관소 안 냉각이 멈추기 전엔 결빙으로 막혀 있다.")
    m.npc("gatekeeper_do", "도 씨", "npc_guard", 19, 4, [
        {"if": {"quest_done": "mq11"}, "id": "do_after"},
        {"if": {"quest_ready": "mq11"}, "id": "do_warden_report"},
        {"if": {"quest_active": "mq11"}, "id": "do_warden_wait"},
        {"if": {"quest_ready": "mq10"}, "id": "do_shard_report"},
        {"if": {"quest_active": "mq10"}, "id": "do_shard_wait"},
        {"if": {"quest_active": "mq09"}, "id": "do_meet"},
        {"id": "do_default"}])
    m.npc("seok", "석 영감", "npc_old_man", 8, 16, side_entries("s11"))
    m.npc("fridge", "냉장고", "npc_robot", 28, 16, side_entries("s12"), wander=True)
    m.npc("nurse_im", "임 간호사", "npc_woman", 12, 8, [{"id": "im_heal"}])
    m.npc("cryo_merchant", "얼음장수 백 씨", "npc_merchant", 26, 8, [{"id": "cryo_shop_talk"}])
    m.chest("gate_c1", 34, 20, "battery", 3)
    m.sign(20, 10, "국가 종자·유전자 냉동 보관소. 영하 18도 유지 중(이었음).")
    m.deco("x", 5, "f", seed=1)
    return m


def cryo_vault():
    m = Map("cryo_vault", "냉동 보관소 내부", 50, 32, "dungeon", fill="L", dark=True)
    m.rect(14, 24, 24, 30, "f"); m.at(19, 31, "f")
    m.rect(2, 18, 12, 29, "f"); m.rect(13, 26, 13, 27, "f")
    m.rect(18, 4, 20, 23, ",")
    m.rect(2, 2, 30, 8, "f")
    m.rect(26, 12, 46, 22, "f"); m.rect(21, 16, 25, 17, ",")
    m.rect(31, 6, 48, 8, ","); m.at(49, 8, ",")
    m.rect(40, 9, 41, 11, ",")
    m.rect(2, 11, 8, 15, "f"); m.rect(5, 9, 5, 10, "f")
    m.exit(19, 31, "cryo_gate")
    m.exit(49, 8, "cryo_core", "cryo_pass", "봉인 격벽. 코드 조각을 맞춰야 열린다.")
    m.foe("cryo_ghoul", (8, 22), (23, 29), (10, 4), (36, 17))
    m.foe("frost_drone", (24, 5), (44, 14), (30, 20), (6, 26))
    m.foe("sentry_turret", (19, 10), (44, 7), (33, 13))
    m.chest("vault_c1", 3, 12, "data_shard", 1)
    m.chest("vault_c2", 45, 21, "data_shard", 1)
    m.chest("vault_c3", 3, 28, "data_shard", 1)
    m.chest("vault_c4", 29, 3, "crystal", 1)
    m.chest("vault_c5", 27, 21, "armor_heavy", 1)
    m.sign(16, 25, "B3 보관실. 벼 품종 4,112종. 하나라도 녹으면 끝.")
    m.deco("Q", 10, "f", area=(2, 2, 30, 8), seed=1)
    m.deco("Q", 10, "f", area=(26, 12, 46, 22), seed=2)
    m.deco("S", 4, "f", area=(2, 18, 12, 29), seed=3)
    return m


def cryo_core():
    m = Map("cryo_core", "냉각 심장부", 34, 22, "boss", fill="L", dark=True)
    m.at(0, 11, ","); m.rect(1, 9, 5, 13, ",")
    m.rect(6, 2, 31, 19, "f")
    for x, y in ((10, 5), (26, 5), (10, 15), (26, 15)):
        m.rect(x, y, x + 1, y + 1, "Q")
    m.exit(0, 11, "cryo_vault")
    m.foe("sentry_turret", (30, 3), (30, 18))
    m.foe("boss_frost_warden", (24, 11))
    return m


# ---------------------------------------------------------------- 5장
def tower_base():
    m = Map("tower_base", "기상탑 앞 광장", 42, 28, "town", fill="R")
    m.rect(2, 2, 39, 25, ":")
    m.rect(14, 10, 27, 18, "h")
    m.rect(12, 1, 30, 3, "X"); m.rect(21, 1, 21, 3, "o"); m.at(21, 0, "D")
    m.at(13, 2, "C"); m.at(29, 2, "C")
    m.rect(40, 14, 41, 14, ":")
    m.exit(41, 14, "cryo_gate")
    m.exit(21, 0, "tower_lower", "tower_open", "탑 문이 닫혀 있다. 윤 박사가 열쇠를 갖고 있다.")
    m.npc("dr_yun", "윤 박사", "npc_scientist", 21, 6, [
        {"if": {"quest_active": "mq14"}, "id": "yun_final"},
        {"if": {"quest_active": "mq13"}, "id": "yun_chip_wait"},
        {"if": {"quest_active": "mq12"}, "id": "yun_meet"},
        {"id": "yun_default"}])
    m.npc("sgt_oh", "오 하사", "npc_guard", 34, 8, side_entries("s14"))
    m.npc("sora", "연구원 소라", "npc_woman", 8, 8, side_entries("s13"))
    m.npc("bori", "보리", "npc_kid", 10, 20, side_entries("s15"), wander=True)
    m.npc("monk_dowon", "도원 스님", "npc_monk", 32, 21, [
        {"if": {"quest_active": "s15"}, "id": "s15_complete"},
        {"if": {"quest_done": "s15"}, "id": "dowon_after"},
        {"id": "dowon_default"}])
    m.npc("tower_merchant", "보급병 최 상병", "npc_merchant", 6, 14, [{"id": "tower_shop_talk"}])
    m.npc("tower_medic", "의무병 나 일병", "npc_doctor", 36, 18, [{"id": "tower_heal"}])
    m.chest("base_c1", 3, 24, "stim", 2)
    m.sign(18, 9, "기상탑 1호. 태풍 진로 조정 시설. 2079년 준공.")
    m.deco("i", 6, ":", seed=1)
    m.deco("x", 6, ":", seed=2)
    m.deco("c", 3, ":", seed=3)
    return m


def tower_lower():
    m = Map("tower_lower", "기상탑 하층", 48, 30, "dungeon", fill="X", dark=True)
    m.rect(18, 22, 30, 28, "o"); m.at(24, 29, "o")
    m.rect(2, 14, 14, 27, "o"); m.rect(15, 24, 17, 25, ",")
    m.rect(4, 16, 10, 16, "S"); m.rect(6, 20, 12, 20, "S")
    m.rect(34, 14, 45, 27, "o"); m.rect(31, 24, 33, 25, ",")
    m.rect(36, 17, 43, 17, "S"); m.rect(36, 21, 41, 21, "S")
    m.rect(23, 8, 25, 21, ",")
    m.rect(10, 2, 38, 7, "o"); m.rect(24, 0, 24, 1, "o")
    m.rect(6, 8, 7, 13, ","); m.rect(40, 8, 41, 13, ",")
    m.rect(6, 8, 9, 8, ","); m.rect(38, 8, 41, 8, ",")
    m.exit(24, 29, "tower_base")
    m.exit(24, 0, "tower_upper", "lower_restored", "승강 통로가 멈춰 있다. 아래층 전력부터 살려야 한다.")
    m.npc("robot7", "관리 로봇 7호", "npc_robot", 30, 4, [
        {"if": {"quest_done": "mq13"}, "id": "r7_after"},
        {"if": {"quest_ready": "mq13"}, "id": "r7_report"},
        {"if": {"quest_active": "mq13"}, "id": "r7_wait"},
        {"id": "r7_default"}])
    m.foe("security_mech", (8, 18), (38, 24), (24, 10), (16, 4))
    m.foe("storm_wisp", (40, 15), (4, 24), (34, 5))
    m.foe("sentry_turret", (24, 16), (12, 26), (44, 19))
    m.foe("elite_mech", (38, 3), (5, 15))
    m.chest("lower_c1", 3, 26, "chip", 1)
    m.chest("lower_c2", 44, 26, "chip", 1)
    m.chest("lower_c3", 11, 3, "medkit", 3)
    m.sign(22, 23, "하층 배전실. 정격 출력 18%. 경보 무시 중.")
    return m


# ---------------------------------------------------------------- 6장
def tower_upper():
    m = Map("tower_upper", "기상탑 상층", 44, 28, "dungeon", fill="X", dark=True)
    m.rect(18, 22, 26, 26, "o"); m.at(22, 27, "o"); m.at(22, 21, "o")
    m.rect(3, 19, 40, 20, ","); m.rect(3, 3, 4, 20, ","); m.rect(3, 3, 40, 4, ",")
    m.rect(39, 3, 40, 18, ",")
    m.rect(10, 8, 33, 15, "h"); m.rect(20, 16, 21, 18, "h")
    m.rect(22, 1, 22, 2, "o"); m.at(22, 0, "o")
    m.rect(34, 6, 37, 10, "o"); m.at(38, 8, ",")
    m.rect(6, 6, 9, 10, "o"); m.at(5, 8, ",")
    m.rect(13, 10, 14, 11, "S"); m.rect(29, 10, 30, 11, "S")
    m.exit(22, 27, "tower_lower")
    m.exit(22, 0, "tower_top")
    m.foe("storm_wisp", (4, 12), (30, 4), (40, 12), (16, 13))
    m.foe("elite_mech", (22, 10), (10, 19))
    m.foe("frost_drone", (30, 19), (14, 4))
    m.foe("security_mech", (4, 5), (39, 17), (28, 13))
    m.chest("upper_c1", 35, 7, "big_battery", 2)
    m.chest("upper_c2", 7, 7, "stim", 3)
    m.chest("upper_c3", 32, 14, "exo_suit", 1)
    m.sign(23, 24, "상층. 바람 소리가 벽 안에서 난다.")
    return m


def tower_top():
    m = Map("tower_top", "기상탑 꼭대기", 36, 24, "final", fill="X")
    m.rect(14, 19, 22, 22, "o"); m.at(18, 23, "o")
    m.rect(3, 2, 32, 18, "o")
    m.rect(13, 7, 22, 12, "h")
    for x, y in ((7, 5), (27, 5), (7, 14), (27, 14)):
        m.rect(x, y, x + 1, y + 1, "X")
    m.exit(18, 23, "tower_upper")
    m.foe("boss_storm_core", (18, 8))
    m.npc("kkori", "꼬리", "npc_robot", 16, 20, [
        {"if": {"flag": "core_down"}, "id": "ending_1"},
        {"id": "kkori_warn"}])
    m.triggers.append({"x": 3, "y": 2, "w": 30, "h": 17, "once": True, "dialog": "ending_1",
                       "if": {"flag": "core_down"}})
    return m


def side_entries(q, heal=False):
    e = [{"if": {"quest_done": q}, "id": q + "_done"},
         {"if": {"quest_ready": q}, "id": q + "_ready"},
         {"if": {"quest_active": q}, "id": q + "_active"},
         {"id": q + "_offer"}]
    return e


ALL = [mulbit, subway1, subway2, canal_road, mapo_market, greenhouse, landfill_camp, landfill,
       landfill_pit, cryo_gate, cryo_vault, cryo_core, tower_base, tower_lower, tower_upper, tower_top]


def build():
    maps = {}
    for f in ALL:
        m = f()
        maps[m.id] = m
    link(maps)
    return maps
