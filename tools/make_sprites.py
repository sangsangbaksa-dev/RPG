#!/usr/bin/env python3
"""잔광 2100 도트 그림 생성기.

모든 타일, 캐릭터, 적, 아이콘, 효과, 타이틀 배경을 손으로 짠 픽셀 루틴으로 그린다.
고정 팔레트와 고정 시드를 쓰므로 다시 돌려도 같은 그림이 나온다.
실행: python3 tools/make_sprites.py
"""
import json
import math
import os
import random

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "game", "assets", "sprites")

# ---------------------------------------------------------------- 팔레트 (24색)
PAL_HEX = {
    "K": "#0b0d14",   # 거의 검정 (외곽선)
    "N1": "#141a2b",  # 짙은 남색
    "N2": "#1f2a40",  # 남색
    "N3": "#34405a",  # 슬레이트
    "G1": "#5b6678",  # 회색
    "G2": "#8e97a6",  # 밝은 회색
    "W": "#e6e1d3",   # 누런 흰색
    "O1": "#8f3b1c",  # 녹슨 주황
    "O2": "#e0782a",  # 나트륨등 주황
    "O3": "#f5b04a",  # 밝은 주황
    "Y": "#f7dc6f",   # 노랑
    "T1": "#0f4a4f",  # 짙은 청록
    "T2": "#1f8a86",  # 청록
    "T3": "#5fd3c8",  # 밝은 청록
    "P1": "#a8335e",  # 진분홍
    "P2": "#f07aa0",  # 분홍 네온
    "R": "#b02a2a",   # 빨강
    "E1": "#25402a",  # 짙은 녹색
    "E2": "#4d7f34",  # 녹색
    "E3": "#9bc44a",  # 독성 연두
    "B1": "#3e281c",  # 짙은 갈색
    "B2": "#7a5332",  # 갈색
    "S": "#c9a46a",   # 모래
    "SK": "#e0a985",  # 피부
    "I": "#b4e0f0",   # 얼음
    "V": "#3b2a55",   # 폭풍 보라
}
PAL = {k: tuple(int(v[i:i + 2], 16) for i in (1, 3, 5)) + (255,) for k, v in PAL_HEX.items()}
CLEAR = (0, 0, 0, 0)


class Cv:
    """작은 픽셀 캔버스."""

    def __init__(self, w, h, bg=None):
        self.w, self.h = w, h
        self.im = Image.new("RGBA", (w, h), PAL[bg] if bg else CLEAR)
        self.px = self.im.load()

    def col(self, c):
        return PAL[c] if isinstance(c, str) else c

    def p(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            self.px[x, y] = self.col(c)

    def g(self, x, y):
        if 0 <= x < self.w and 0 <= y < self.h:
            return self.px[x, y]
        return CLEAR

    def r(self, x, y, w, h, c):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                self.p(xx, yy, c)

    def hl(self, x, y, w, c):
        self.r(x, y, w, 1, c)

    def vl(self, x, y, h, c):
        self.r(x, y, 1, h, c)

    def ell(self, cx, cy, rx, ry, c):
        for yy in range(int(cy - ry - 1), int(cy + ry + 2)):
            for xx in range(int(cx - rx - 1), int(cx + rx + 2)):
                if ((xx + .5 - cx) / rx) ** 2 + ((yy + .5 - cy) / ry) ** 2 <= 1.0:
                    self.p(xx, yy, c)

    def ring(self, cx, cy, rx, ry, c, t=1.0):
        for yy in range(int(cy - ry - 2), int(cy + ry + 3)):
            for xx in range(int(cx - rx - 2), int(cx + rx + 3)):
                d = math.hypot((xx + .5 - cx) / rx, (yy + .5 - cy) / ry)
                if abs(d - 1.0) * min(rx, ry) <= t * .5:
                    self.p(xx, yy, c)

    def dith(self, x, y, w, h, c, par=0):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                if (xx + yy) % 2 == par:
                    self.p(xx, yy, c)

    def specks(self, rng, x, y, w, h, cols, n):
        for _ in range(n):
            self.p(x + rng.randrange(w), y + rng.randrange(h), rng.choice(cols))

    def line(self, x0, y0, x1, y1, c):
        dx, dy = abs(x1 - x0), -abs(y1 - y0)
        sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
        err = dx + dy
        while True:
            self.p(x0, y0, c)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    def outline(self, c="K"):
        src = [[self.px[x, y][3] > 0 for x in range(self.w)] for y in range(self.h)]
        for y in range(self.h):
            for x in range(self.w):
                if src[y][x]:
                    continue
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    xx, yy = x + dx, y + dy
                    if 0 <= xx < self.w and 0 <= yy < self.h and src[yy][xx]:
                        self.px[x, y] = self.col(c)
                        break

    def flip(self):
        self.im = self.im.transpose(Image.FLIP_LEFT_RIGHT)
        self.px = self.im.load()
        return self

    def pattern(self, x, y, rows, cmap):
        """문자 격자로 그리기. '.'은 건너뜀."""
        for j, row in enumerate(rows):
            for i, ch in enumerate(row):
                if ch != "." and ch != " ":
                    self.p(x + i, y + j, cmap.get(ch, ch))


def save(im, *path):
    full = os.path.join(OUT, *path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    im.save(full)
    return full


# ================================================================ 타일
def t_void(t, rng):
    t.r(0, 0, 16, 16, "K")


def t_floor_metal(t, rng):
    t.r(0, 0, 16, 16, "N3")
    t.hl(0, 0, 16, "G1"); t.vl(0, 0, 16, "G1")
    t.hl(0, 15, 16, "N2"); t.vl(15, 0, 16, "N2")
    t.hl(1, 8, 14, "N2"); t.hl(1, 9, 14, "G1")
    for x, y in ((2, 2), (13, 2), (2, 12), (13, 12)):
        t.p(x, y, "G2"); t.p(x + 1, y + 1, "N2")
    t.specks(rng, 1, 1, 14, 14, ["N2", "G1"], 6)


def t_floor_grate(t, rng):
    t.r(0, 0, 16, 16, "N2")
    for y in range(1, 16, 3):
        t.hl(1, y, 14, "K"); t.hl(1, y + 1, 14, "N3")
    for x in (0, 8, 15):
        t.vl(x, 0, 16, "N3")
    t.hl(0, 0, 16, "G1")
    t.specks(rng, 1, 1, 14, 14, ["T1"], 3)


def t_wall_metal(t, rng):
    t.r(0, 0, 16, 16, "G1")
    t.r(0, 0, 16, 4, "N3"); t.hl(0, 0, 16, "G2"); t.hl(0, 3, 16, "K")
    t.vl(7, 4, 11, "N3"); t.vl(8, 4, 11, "G2")
    for x in (2, 12):
        t.p(x, 6, "G2"); t.p(x, 12, "G2"); t.p(x + 1, 7, "N3"); t.p(x + 1, 13, "N3")
    t.hl(0, 15, 16, "N2")
    t.dith(0, 13, 16, 2, "N3")
    if rng.random() < .7:
        x = rng.randrange(2, 13); t.vl(x, 4, rng.randrange(3, 8), "O1")


def _sign_wall(t, rng, glow, bright, dark):
    t.r(0, 0, 16, 16, "N2")
    for y in range(0, 16, 4):
        t.hl(0, y, 16, "N1")
        off = 0 if (y // 4) % 2 == 0 else 4
        for x in range(off, 16, 8):
            t.p(x, y + 1, "N1"); t.p(x, y + 2, "N1")
    t.r(2, 2, 12, 11, dark)
    t.r(3, 3, 10, 9, "K")
    t.hl(2, 2, 12, glow); t.hl(2, 12, 12, glow); t.vl(2, 2, 11, glow); t.vl(13, 2, 11, glow)
    # 한글 비슷한 획
    g = rng.choice([
        ["#.##.", "#..#.", "###.#", "....#", ".####"],
        ["###.#", "..#.#", ".#..#", "#...#", "..###"],
        [".##.#", "#..##", ".##.#", "....#", "####."],
    ])
    t.pattern(5, 5, g, {"#": bright})
    t.p(3, 3, "W"); t.vl(1, 4, 6, dark); t.vl(14, 4, 6, dark)
    t.dith(0, 13, 16, 3, glow, 1) if False else None
    t.hl(3, 13, 10, dark); t.dith(3, 14, 10, 1, dark)


def t_neon_pink(t, rng):
    _sign_wall(t, rng, "P1", "P2", "P1")


def t_neon_cyan(t, rng):
    _sign_wall(t, rng, "T2", "T3", "T1")


def t_toxic_water(t, rng):
    t.r(0, 0, 16, 16, "E1")
    t.dith(0, 0, 16, 16, "T1")
    for y in (3, 9, 14):
        x = rng.randrange(0, 8)
        t.hl(x, y, 4, "E2"); t.hl(x + 1, y - 1, 2, "E3")
        x2 = (x + 8) % 16
        t.hl(x2, y + 2 if y < 14 else 1, 3, "E2")
    t.specks(rng, 0, 0, 16, 16, ["E3"], 2)


def t_asphalt(t, rng):
    t.r(0, 0, 16, 16, "N2")
    t.specks(rng, 0, 0, 16, 16, ["N3", "N1", "G1"], 22)
    if rng.random() < .6:
        x, y = rng.randrange(2, 10), rng.randrange(2, 10)
        for i in range(5):
            t.p(x + i, y + (i // 2), "K")


def t_road_line(t, rng):
    t_asphalt(t, rng)
    t.r(1, 7, 6, 2, "O3"); t.r(9, 7, 6, 2, "O3")
    t.hl(1, 8, 6, "O2"); t.hl(9, 8, 6, "O2")
    t.p(3, 7, "N3"); t.p(12, 8, "N3")


def t_sidewalk(t, rng):
    t.r(0, 0, 16, 16, "G1")
    for i in (0, 8):
        t.hl(0, i, 16, "N3"); t.vl(i, 0, 16, "N3")
        t.hl(0, i + 1, 16, "G2") if False else None
    for bx in (0, 8):
        for by in (0, 8):
            t.hl(bx + 1, by + 1, 6, "G2")
            t.vl(bx + 1, by + 1, 6, "G2")
    t.specks(rng, 0, 0, 16, 16, ["N3"], 5)


def _concrete(t, rng):
    t.r(0, 0, 16, 16, "N3")
    t.specks(rng, 0, 0, 16, 16, ["N2", "G1"], 14)
    t.hl(0, 0, 16, "G1"); t.hl(0, 15, 16, "N2")


def t_building(t, rng):
    _concrete(t, rng)
    for x in (2, 9):
        t.r(x, 3, 5, 8, "K"); t.r(x + 1, 4, 3, 6, "N1")
        t.p(x + 1, 4, "T1"); t.p(x + 2, 5, "T1")
        t.hl(x, 11, 5, "G1")


def t_window_lit(t, rng):
    _concrete(t, rng)
    for x in (2, 9):
        t.r(x, 3, 5, 8, "K"); t.r(x + 1, 4, 3, 6, "O3")
        t.hl(x + 1, 4, 3, "Y"); t.vl(x + 2, 4, 6, "O2")
        if rng.random() < .5:
            t.r(x + 1, 7, 3, 3, "O2")
        t.hl(x, 11, 5, "G1")
    t.dith(1, 12, 14, 1, "O1")


def t_door(t, rng):
    _concrete(t, rng)
    t.r(3, 2, 10, 14, "K")
    t.r(4, 3, 8, 13, "B2")
    t.vl(7, 3, 13, "B1"); t.vl(8, 3, 13, "B1")
    t.hl(4, 3, 8, "O1")
    for y in (6, 10):
        t.hl(5, y, 2, "B1"); t.hl(9, y, 2, "B1")
    t.p(6, 9, "Y"); t.p(9, 9, "Y")
    t.r(5, 1, 6, 1, "O2"); t.p(4, 1, "O1"); t.p(11, 1, "O1")


def t_terminal(t, rng):
    t.r(0, 0, 16, 16, "N2")
    t.r(1, 1, 14, 14, "K")
    t.r(2, 2, 12, 12, "G1")
    t.hl(2, 2, 12, "G2")
    t.r(3, 3, 10, 7, "K")
    t.r(4, 4, 8, 5, "T1")
    for y in (4, 6, 8):
        t.hl(4, y, rng.randrange(3, 8), "T3")
    t.p(11, 8, "W")
    t.r(3, 11, 10, 2, "N3")
    for x in range(3, 13, 2):
        t.p(x, 11, "G2")
    t.p(12, 12, "O2")


def t_crate(t, rng):
    t.r(0, 0, 16, 16, "N2")
    t.r(1, 1, 14, 14, "B1")
    t.r(2, 2, 12, 12, "B2")
    for y in (5, 10):
        t.hl(2, y, 12, "B1")
    t.line(2, 2, 13, 13, "B1"); t.line(3, 2, 13, 12, "O1")
    t.hl(2, 2, 12, "S")
    for x, y in ((2, 2), (13, 2), (2, 13), (13, 13)):
        t.p(x, y, "G2")
    t.hl(1, 15, 14, "K")


def t_dead_plant(t, rng):
    t.r(0, 0, 16, 16, "N2")
    t.specks(rng, 0, 0, 16, 16, ["N3"], 8)
    t.r(4, 10, 8, 5, "O1"); t.hl(3, 10, 10, "B2"); t.hl(4, 14, 8, "B1")
    t.hl(5, 11, 6, "B1")
    t.vl(8, 3, 7, "B2")
    t.line(8, 7, 4, 3, "B2"); t.line(8, 6, 12, 2, "B2"); t.line(8, 8, 11, 6, "G1")
    t.p(4, 2, "S"); t.p(12, 1, "S"); t.p(3, 4, "G1")


def t_sand(t, rng):
    t.r(0, 0, 16, 16, "S")
    for _ in range(3):
        x, y = rng.randrange(16), rng.randrange(16)
        t.hl(x, y, 4, "B2") if rng.random() < .4 else t.hl(x, y, 3, "O3")
    t.specks(rng, 0, 0, 16, 16, ["B2", "O3", "W"], 14)


def t_rock(t, rng):
    t_sand(t, rng)
    t.ell(8, 9, 6.5, 5.5, "G1")
    t.ell(7, 8, 4.5, 3.5, "G2")
    t.p(5, 6, "W"); t.p(6, 6, "W")
    t.line(9, 8, 11, 12, "N3")
    t.hl(3, 14, 10, "B2")
    # 외곽선
    for y in range(16):
        for x in range(16):
            if t.g(x, y) == PAL["G1"] or t.g(x, y) == PAL["G2"]:
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    c = t.g(x + dx, y + dy)
                    if c not in (PAL["G1"], PAL["G2"], PAL["W"], PAL["N3"], PAL["K"]) and 0 <= x + dx < 16 and 0 <= y + dy < 16:
                        t.p(x + dx, y + dy, "N2")


def t_ruin_wall(t, rng):
    t.r(0, 0, 16, 16, "N2")
    tops = [rng.randrange(1, 6) for _ in range(16)]
    for x in range(16):
        t.vl(x, tops[x], 16 - tops[x], "G1")
        t.p(x, tops[x], "G2")
    for y in range(6, 16, 4):
        t.hl(0, y, 16, "N3")
    t.vl(4, 0, 6, "O1"); t.vl(11, 1, 4, "O1"); t.p(4, 0, "O2")
    t.specks(rng, 0, 6, 16, 10, ["N3", "G2"], 10)
    t.r(6, 9, 4, 3, "N2"); t.p(7, 10, "K")


def t_mutant_grass(t, rng):
    t.r(0, 0, 16, 16, "E1")
    for _ in range(14):
        x, y = rng.randrange(16), rng.randrange(2, 16)
        h = rng.randrange(2, 4)
        t.vl(x, y - h, h, "E2"); t.p(x, y - h, "E3")
    t.specks(rng, 0, 0, 16, 16, ["E2"], 8)
    if rng.random() < .7:
        x, y = rng.randrange(2, 14), rng.randrange(2, 14)
        t.p(x, y, "P2"); t.p(x + 1, y, "P1")


def t_bio_tree(t, rng):
    t_mutant_grass(t, rng)
    t.r(7, 10, 2, 5, "B1"); t.p(6, 14, "B1"); t.p(9, 14, "B1")
    t.ell(8, 6, 7, 5.5, "E1")
    t.ell(8, 5.5, 6, 4.5, "E2")
    t.dith(4, 2, 8, 3, "E3")
    t.ell(8, 5.5, 3, 2, "E2")
    for x, y in ((4, 6), (11, 4), (9, 8)):
        t.p(x, y, "T3"); t.p(x, y + 1, "T2")
    t.p(6, 3, "Y")


def t_lab_floor(t, rng):
    t.r(0, 0, 16, 16, "G2")
    for i in (0, 8):
        t.hl(0, i, 16, "G1"); t.vl(i, 0, 16, "G1")
    t.r(1, 1, 3, 1, "W"); t.r(9, 9, 3, 1, "W"); t.p(1, 2, "W"); t.p(9, 10, "W")
    t.specks(rng, 0, 0, 16, 16, ["G1"], 3)


def t_lab_wall(t, rng):
    t.r(0, 0, 16, 16, "G2")
    t.r(0, 0, 16, 4, "W"); t.hl(0, 3, 16, "G1")
    t.hl(0, 8, 16, "T2"); t.hl(0, 9, 16, "T1")
    t.vl(5, 4, 12, "G1"); t.vl(10, 4, 12, "G1")
    t.hl(0, 15, 16, "N3"); t.dith(0, 14, 16, 1, "G1")


def t_server_rack(t, rng):
    t.r(0, 0, 16, 16, "K")
    t.r(1, 0, 14, 16, "N2")
    for y in range(1, 15, 3):
        t.hl(2, y, 12, "N1"); t.hl(2, y + 1, 12, "N3")
        for x in range(3, 12, 2):
            if rng.random() < .55:
                t.p(x, y + 1, rng.choice(["T3", "E3", "T3", "O2"]))
        t.p(13, y + 1, "G1")
    t.vl(1, 0, 16, "G1"); t.vl(14, 0, 16, "K")


def t_holo_floor(t, rng):
    t.r(0, 0, 16, 16, "N1")
    t.hl(0, 0, 16, "T1"); t.vl(0, 0, 16, "T1")
    t.hl(0, 8, 16, "T1"); t.vl(8, 0, 16, "T1")
    t.dith(1, 1, 3, 3, "T1")
    for x, y in ((0, 0), (8, 8), (8, 0), (0, 8)):
        t.p(x, y, "T3")
    t.p(4, 12, "T2"); t.p(12, 4, "T2")


def t_bridge(t, rng):
    t.r(0, 0, 16, 16, "E1"); t.dith(0, 0, 16, 16, "T1")
    t.r(2, 0, 12, 16, "B2")
    for y in range(0, 16, 4):
        t.hl(2, y, 12, "B1"); t.hl(2, y + 1, 12, "S") if y % 8 == 0 else None
    t.vl(2, 0, 16, "B1"); t.vl(13, 0, 16, "B1")
    t.vl(1, 0, 16, "G1"); t.vl(14, 0, 16, "G1")
    t.p(1, 3, "O2"); t.p(14, 11, "O2")
    t.specks(rng, 3, 0, 10, 16, ["O1"], 4)


def t_pipe(t, rng):
    t.r(0, 0, 16, 16, "N2")
    t.specks(rng, 0, 0, 16, 16, ["N1"], 6)
    t.r(0, 4, 16, 8, "G1")
    t.hl(0, 4, 16, "K"); t.hl(0, 11, 16, "K")
    t.hl(0, 5, 16, "G2"); t.hl(0, 6, 16, "W") if False else t.hl(0, 6, 16, "G2")
    t.hl(0, 10, 16, "N3")
    t.r(6, 3, 3, 10, "O1"); t.vl(6, 3, 10, "O2"); t.hl(6, 3, 3, "O2")
    t.p(7, 5, "Y")
    t.p(12, 12, "T1"); t.p(12, 13, "T1")


def t_portal(t, rng):
    t.r(0, 0, 16, 16, "N1")
    t.dith(0, 0, 16, 16, "K")
    t.ell(8, 8, 7, 6, "T1")
    t.ell(8, 8, 5, 4, "K")
    t.ring(8, 8, 6, 5, "T3")
    t.ring(8, 8, 4.5, 3.5, "T2")
    t.p(8, 2, "W"); t.p(3, 8, "P2"); t.p(13, 8, "P2"); t.p(8, 14, "W")
    t.p(7, 7, "T3"); t.p(9, 9, "W")


def t_bed(t, rng):
    t.r(0, 0, 16, 16, "B1")
    t.specks(rng, 0, 0, 16, 16, ["B2"], 10)
    t.r(1, 1, 14, 14, "K")
    t.r(2, 2, 12, 12, "B2")
    t.r(3, 2, 10, 4, "W"); t.hl(3, 5, 10, "G2")
    t.r(3, 6, 10, 8, "T2")
    t.hl(3, 6, 10, "T3")
    for y in (8, 11):
        t.hl(3, y, 10, "T1")
    t.p(5, 9, "O2"); t.p(10, 12, "O2")


def t_counter(t, rng):
    t.r(0, 0, 16, 16, "N3")
    t.r(0, 2, 16, 5, "B2")
    t.hl(0, 2, 16, "S"); t.hl(0, 6, 16, "B1")
    t.r(0, 7, 16, 9, "B1")
    t.hl(0, 10, 16, "O2"); t.hl(0, 11, 16, "O1")
    for x in (3, 11):
        t.vl(x, 12, 4, "K")
    t.p(5, 3, "W"); t.p(6, 3, "G2")


def t_vending(t, rng):
    t.r(0, 0, 16, 16, "N2")
    t.r(2, 0, 12, 16, "K")
    t.r(3, 1, 10, 14, "R")
    t.vl(3, 1, 14, "P2")
    t.r(4, 2, 6, 9, "K")
    for y in (3, 6, 9):
        for x in (5, 7):
            t.p(x, y, rng.choice(["T3", "O3", "E3", "P2", "W"]))
        t.hl(4, y + 1, 6, "N3")
    t.r(11, 3, 1, 4, "G2"); t.p(11, 8, "Y")
    t.r(5, 12, 6, 2, "K")
    t.hl(3, 15, 10, "K")


def t_car_wreck(t, rng):
    t_asphalt(t, rng)
    t.r(1, 3, 14, 11, "K")
    t.r(2, 4, 12, 9, "O1")
    t.r(4, 5, 8, 7, "B2")
    t.r(5, 6, 6, 2, "T1"); t.p(6, 6, "I"); t.p(9, 7, "G1")
    t.r(5, 9, 6, 2, "N2")
    t.hl(2, 4, 12, "O2")
    t.p(1, 5, "K"); t.p(14, 11, "K")
    t.specks(rng, 2, 4, 12, 9, ["B1", "O2"], 6)
    t.p(2, 4, "Y"); t.p(13, 4, "Y")


def t_lamp_post(t, rng):
    t_sidewalk(t, rng)
    t.dith(3, 8, 10, 7, "O1")
    t.vl(7, 4, 11, "N2"); t.vl(8, 4, 11, "G1")
    t.r(6, 14, 4, 2, "N2")
    t.r(5, 1, 6, 3, "K")
    t.hl(6, 2, 4, "O3"); t.hl(6, 3, 4, "Y")
    t.hl(5, 0, 6, "N3")


def t_cryo_floor(t, rng):
    t.r(0, 0, 16, 16, "G2")
    t.dith(0, 0, 16, 16, "I")
    t.hl(0, 0, 16, "W"); t.vl(0, 0, 16, "W")
    t.hl(0, 15, 16, "G1"); t.vl(15, 0, 16, "G1")
    for _ in range(3):
        x, y = rng.randrange(2, 13), rng.randrange(2, 13)
        t.p(x, y, "W"); t.p(x + 1, y, "W"); t.p(x, y + 1, "W") if rng.random() < .5 else None
    t.p(5, 9, "T3")


def t_cryo_pod(t, rng):
    t.r(0, 0, 16, 16, "G2")
    t.dith(0, 0, 16, 16, "I")
    t.ell(8, 8, 6.5, 7.8, "K")
    t.ell(8, 8, 5.5, 6.8, "G1")
    t.ell(8, 8, 4, 5.5, "T1")
    t.ell(8, 9, 2, 3.5, "T2")
    t.ell(8, 5, 1.5, 1.5, "T2")
    t.vl(5, 4, 6, "I"); t.p(6, 3, "W")
    t.p(3, 8, "T3"); t.p(12, 8, "O2")


def t_core_floor(t, rng):
    t.r(0, 0, 16, 16, "V")
    t.dith(0, 0, 16, 16, "N1")
    t.hl(0, 7, 16, "O1"); t.hl(0, 8, 16, "O2")
    t.vl(7, 0, 16, "O1"); t.vl(8, 0, 16, "O2")
    t.r(7, 7, 2, 2, "Y")
    t.hl(0, 0, 16, "N3"); t.vl(0, 0, 16, "N3")
    t.specks(rng, 0, 0, 16, 16, ["N3"], 4)


def t_core_wall(t, rng):
    t.r(0, 0, 16, 16, "V")
    t.r(0, 0, 16, 4, "N3"); t.hl(0, 0, 16, "G1"); t.hl(0, 3, 16, "K")
    t.r(2, 6, 12, 7, "K")
    for y in (7, 9, 11):
        t.hl(3, y, 10, "O2")
    t.hl(3, 9, 10, "Y")
    t.vl(1, 4, 12, "N1"); t.vl(14, 4, 12, "N1")
    t.hl(0, 15, 16, "K")


def t_rubble(t, rng):
    t_asphalt(t, rng)
    for _ in range(5):
        x, y = rng.randrange(1, 13), rng.randrange(1, 13)
        w, h = rng.randrange(2, 4), rng.randrange(2, 3)
        t.r(x, y, w, h, "G1"); t.hl(x, y, w, "G2"); t.hl(x, y + h, w, "K")
    t.p(rng.randrange(16), rng.randrange(16), "O1")


def t_carpet(t, rng):
    t.r(0, 0, 16, 16, "P1")
    t.dith(1, 1, 14, 14, "R")
    t.hl(0, 1, 16, "O3"); t.hl(0, 14, 16, "O3")
    for x in range(2, 16, 4):
        t.p(x, 7, "O3"); t.p(x + 1, 8, "O2")


def t_glass_wall(t, rng):
    t.r(0, 0, 16, 16, "G2")
    t.r(1, 1, 14, 14, "T1")
    t.dith(1, 1, 14, 14, "T2")
    t.vl(8, 1, 14, "G2")
    t.line(2, 6, 6, 2, "I"); t.line(3, 7, 7, 3, "W")
    t.line(10, 12, 13, 9, "I")
    t.hl(0, 15, 16, "G1")


TILE_FUNCS = {
    "void": t_void, "floor_metal": t_floor_metal, "floor_grate": t_floor_grate,
    "wall_metal": t_wall_metal, "neon_pink": t_neon_pink, "neon_cyan": t_neon_cyan,
    "toxic_water": t_toxic_water, "asphalt": t_asphalt, "road_line": t_road_line,
    "sidewalk": t_sidewalk, "building": t_building, "window_lit": t_window_lit,
    "door": t_door, "terminal": t_terminal, "crate": t_crate, "dead_plant": t_dead_plant,
    "sand": t_sand, "rock": t_rock, "ruin_wall": t_ruin_wall, "mutant_grass": t_mutant_grass,
    "bio_tree": t_bio_tree, "lab_floor": t_lab_floor, "lab_wall": t_lab_wall,
    "server_rack": t_server_rack, "holo_floor": t_holo_floor, "bridge": t_bridge,
    "pipe": t_pipe, "portal": t_portal, "bed": t_bed, "counter": t_counter,
    "vending": t_vending, "car_wreck": t_car_wreck, "lamp_post": t_lamp_post,
    "cryo_floor": t_cryo_floor, "cryo_pod": t_cryo_pod, "core_floor": t_core_floor,
    "core_wall": t_core_wall, "rubble": t_rubble, "carpet": t_carpet, "glass_wall": t_glass_wall,
}


def make_tiles():
    with open(os.path.join(ROOT, "game", "data", "tiles.json"), encoding="utf-8") as f:
        tiles = json.load(f)["tiles"]
    n = max(t["id"] for t in tiles) + 1
    rows = (n + 7) // 8
    sheet = Image.new("RGBA", (8 * 16, rows * 16), CLEAR)
    for tile in tiles:
        c = Cv(16, 16)
        TILE_FUNCS.get(tile["name"], t_floor_metal)(c, random.Random(1000 + tile["id"]))
        sheet.paste(c.im, ((tile["id"] % 8) * 16, (tile["id"] // 8) * 16))
    save(sheet, "tiles.png")


# ================================================================ 캐릭터
CHARS = {
    "player1": dict(hair="B1", style="short", top="O2", top2="O1", pants="N3", acc="goggles"),
    "player2": dict(hair="N2", style="hood", top="T2", top2="T1", pants="N2", hood="T2", acc=None),
    "npc_old_woman": dict(hair="G2", style="bun", top="P1", top2="V", pants="B1", acc=None),
    "npc_old_man": dict(hair="W", style="bald", top="B2", top2="B1", pants="N3", acc="beard"),
    "npc_woman": dict(hair="B1", style="long", top="P2", top2="P1", pants="N2", acc=None),
    "npc_man": dict(hair="K", style="short", top="N3", top2="N2", pants="B1", acc=None),
    "npc_kid": dict(hair="B2", style="short", top="Y", top2="O2", pants="T1", acc=None, kid=True),
    "npc_merchant": dict(hair="B1", style="widehat", top="B2", top2="B1", pants="N2", acc="apron", hat="S"),
    "npc_robot": dict(hair="G1", style="robot", top="G1", top2="N3", pants="N3", acc=None, skin="G2"),
    "npc_guard": dict(hair="N3", style="helmet", top="N2", top2="N1", pants="N1", acc="stripe", hat="G1"),
    "npc_scientist": dict(hair="O1", style="short", top="W", top2="G2", pants="N3", acc="glasses", coat=True),
    "npc_doctor": dict(hair="K", style="long", top="W", top2="G2", pants="T1", acc="cross", coat=True),
    "npc_hacker": dict(hair="K", style="hood", top="N2", top2="N1", pants="K", hood="N1", acc="visor"),
    "npc_monk": dict(hair="SK", style="bald", top="O2", top2="O1", pants="O1", acc=None, coat=True),
    "npc_fisher": dict(hair="B1", style="widehat", top="Y", top2="O3", pants="N3", acc=None, hat="Y"),
    "npc_captain": dict(hair="G2", style="cap", top="N2", top2="N1", pants="N1", acc="gold", hat="N1"),
}


def draw_char(spec, d, f):
    """d: 0 아래 1 왼 2 오른 3 위, f: 0 서기 1 왼발 2 오른발."""
    c = Cv(16, 16)
    skin = spec.get("skin", "SK")
    hair, top, top2, pants = spec["hair"], spec["top"], spec["top2"], spec["pants"]
    style = spec["style"]
    oy = 2 if spec.get("kid") else 0
    bob = -1 if f != 0 else 0
    side = d in (1, 2)
    coat = spec.get("coat")
    # 다리
    ly = 12
    if not side:
        lh = [3, 3]
        if f == 1:
            lh = [3, 2]
        elif f == 2:
            lh = [2, 3]
        if spec.get("kid"):
            lh = [max(1, h - 1) for h in lh]
        c.r(5, ly, 2, lh[0], pants); c.p(5, ly + lh[0] - 1, "K")
        c.r(9, ly, 2, lh[1], pants); c.p(9, ly + lh[1] - 1, "K")
        c.p(6, ly + lh[0] - 1, "N1"); c.p(10, ly + lh[1] - 1, "N1")
    else:
        if f == 0:
            c.r(7, ly, 3, 3, pants); c.hl(7, ly + 2, 3, "N1")
        else:
            a, b = (5, 9) if f == 1 else (9, 5)
            c.r(a, ly, 2, 3, pants); c.hl(a, ly + 2, 2, "N1")
            c.r(b, ly, 2, 2, pants); c.hl(b, ly + 1, 2, "N1")
    # 몸통
    by = 7 + oy // 2 + bob
    bh = 5 - oy // 2
    if not side:
        c.r(4, by, 8, bh, top)
        c.vl(4, by, bh, top2); c.vl(11, by, bh, top2)
        c.hl(5, by + bh - 1, 6, top2)
        c.p(4, by + bh, skin); c.p(11, by + bh, skin)
        if coat:
            c.r(5, by + bh, 6, 2, top); c.hl(5, by + bh + 1, 6, top2)
        if d == 0:
            c.vl(7, by, bh - 1, top2) if spec["style"] != "robot" else None
            acc = spec.get("acc")
            if acc == "apron":
                c.r(6, by + 1, 4, bh, "W"); c.hl(6, by + 1, 4, "G2")
            elif acc == "stripe":
                c.hl(4, by + 1, 8, "O2")
            elif acc == "cross":
                c.vl(9, by + 1, 3, "R"); c.hl(8, by + 2, 3, "R")
            elif acc == "gold":
                c.p(6, by + 1, "Y"); c.p(9, by + 1, "Y"); c.p(6, by + 3, "Y"); c.p(9, by + 3, "Y")
            elif style == "robot":
                c.r(6, by + 1, 4, 2, "T1"); c.p(7, by + 1, "T3")
        elif d == 3:
            c.hl(5, by, 6, top2)
            if style == "hood":
                c.r(5, by, 6, 2, spec["hood"])
    else:
        c.r(5, by, 6, bh, top)
        c.vl(5, by, bh, top2)
        if coat:
            c.r(6, by + bh, 5, 2, top); c.hl(6, by + bh + 1, 5, top2)
        sw = {0: 0, 1: -1, 2: 1}[f]
        c.r(8 + sw, by + 1, 2, bh - 1, top2)
        c.p(8 + sw, by + bh, skin)
        if spec.get("acc") == "stripe":
            c.hl(5, by + 1, 6, "O2")
    # 머리
    hy = 1 + oy + bob
    hx = 5
    if style == "robot":
        c.r(hx, hy, 6, 6, "G1"); c.hl(hx, hy, 6, "G2")
        c.p(8, hy - 1, "G2"); c.p(8, hy - 2, "R")
        if d == 0:
            c.hl(hx + 1, hy + 2, 4, "K"); c.p(hx + 1, hy + 2, "T3"); c.p(hx + 4, hy + 2, "T3")
            c.hl(hx + 2, hy + 4, 2, "N3")
        elif side:
            c.r(hx + 3, hy + 2, 3, 1, "K"); c.p(hx + 5, hy + 2, "T3")
        else:
            c.r(hx + 1, hy + 2, 4, 2, "N3")
    else:
        c.r(hx, hy, 6, 6, skin)
        c.p(hx, hy, CLEAR); c.p(hx + 5, hy, CLEAR)
        if d == 0:
            c.p(hx + 1, hy + 3, "K"); c.p(hx + 4, hy + 3, "K")
            c.hl(hx + 2, hy + 5, 2, "B2") if style != "bald" or spec.get("acc") != "beard" else None
            c.p(hx, hy + 4, "O3") if False else None
        elif side:
            c.p(hx + 4, hy + 3, "K"); c.p(hx + 6, hy + 4, skin)
        # 머리카락
        if style in ("short", "long", "bun", "cap"):
            c.hl(hx + 1, hy - 1, 4, hair)
            c.hl(hx, hy, 6, hair)
            if d == 0:
                c.hl(hx, hy + 1, 6, hair); c.p(hx + 2, hy + 1, skin); c.p(hx + 3, hy + 2, skin) if False else None
                c.p(hx, hy + 2, hair); c.p(hx + 5, hy + 2, hair)
            elif d == 3:
                c.r(hx, hy, 6, 5, hair)
            else:
                c.r(hx, hy, 3, 4, hair); c.hl(hx, hy + 1, 5, hair)
            if style == "long":
                if d == 0:
                    c.vl(hx - 1, hy + 1, 6, hair); c.vl(hx + 6, hy + 1, 6, hair)
                elif d == 3:
                    c.r(hx, hy, 6, 7, hair)
                else:
                    c.r(hx - 1, hy + 1, 3, 6, hair)
            if style == "bun":
                c.r(hx + 2, hy - 3, 2, 2, hair); c.p(hx + 2, hy - 3, "W")
            if style == "cap":
                hat = spec["hat"]
                c.hl(hx, hy - 1, 6, hat); c.hl(hx, hy, 6, hat); c.p(hx + 2, hy - 1, "Y")
                if d == 0:
                    c.hl(hx - 1, hy + 1, 8, hat)
                elif side:
                    c.hl(hx + 3, hy + 1, 4, hat)
        elif style == "bald":
            c.hl(hx + 1, hy - 1, 4, skin); c.p(hx + 1, hy, "W")
            if hair != "SK":
                if d != 3:
                    c.p(hx, hy + 2, hair); c.p(hx + 5, hy + 2, hair) if d == 0 else None
                else:
                    c.hl(hx, hy + 3, 6, hair)
            if spec.get("acc") == "beard" and d != 3:
                if d == 0:
                    c.r(hx + 1, hy + 4, 4, 2, "W")
                else:
                    c.r(hx + 3, hy + 4, 3, 2, "W")
        elif style == "hood":
            hc = spec["hood"]
            c.hl(hx, hy - 1, 6, hc); c.vl(hx - 1, hy, 6, hc); c.vl(hx + 6, hy, 6, hc)
            c.hl(hx, hy, 6, hc)
            if d == 3:
                c.r(hx - 1, hy - 1, 8, 7, hc); c.vl(hx + 2, hy, 5, "T1" if hc == "T2" else "N2")
            elif side:
                c.r(hx - 1, hy - 1, 4, 7, hc); c.vl(hx + 6, hy, 6, CLEAR)
            if spec.get("acc") == "visor" and d != 3:
                if d == 0:
                    c.hl(hx, hy + 3, 6, "T3")
                else:
                    c.hl(hx + 3, hy + 3, 3, "T3")
        elif style == "widehat":
            hat = spec["hat"]
            c.hl(hx - 2, hy + 1, 10, hat); c.r(hx, hy - 2, 6, 3, hat)
            c.hl(hx, hy - 2, 6, "W" if hat == "Y" else "O3")
            c.hl(hx - 2, hy + 1, 10, hat); c.hl(hx - 1, hy + 1, 8, "B2" if hat == "S" else "O3")
            if d == 3:
                c.r(hx, hy + 2, 6, 3, hair)
        elif style == "helmet":
            hat = spec["hat"]
            c.r(hx - 1, hy - 1, 8, 4, hat); c.hl(hx - 1, hy - 1, 8, "G2")
            if d == 0:
                c.hl(hx, hy + 2, 6, "T2")
            elif side:
                c.hl(hx + 3, hy + 2, 4, "T2")
            else:
                c.r(hx - 1, hy - 1, 8, 6, hat)
        acc = spec.get("acc")
        if acc == "goggles":
            if d == 0:
                c.hl(hx, hy + 1, 6, "T2"); c.p(hx + 1, hy + 1, "T3"); c.p(hx + 4, hy + 1, "T3")
            elif side:
                c.hl(hx + 2, hy + 1, 4, "T2"); c.p(hx + 4, hy + 1, "T3")
            else:
                c.hl(hx, hy + 1, 6, "T1")
        if acc == "glasses" and d != 3:
            if d == 0:
                c.p(hx + 1, hy + 3, "I"); c.p(hx + 4, hy + 3, "I"); c.hl(hx + 2, hy + 3, 2, "K")
            else:
                c.p(hx + 4, hy + 3, "I")
    if d == 1:
        c.flip()
    c.outline("K")
    return c.im


def make_chars():
    for name, spec in CHARS.items():
        sheet = Image.new("RGBA", (48, 64), CLEAR)
        for d in range(4):
            for f in range(3):
                # 왼쪽은 오른쪽을 뒤집어 그림
                im = draw_char(spec, 1 if d == 1 else d, f)
                sheet.paste(im, (f * 16, d * 16))
        save(sheet, "chars", name + ".png")


# ================================================================ 적
def e_rat_drone(c, f):
    c.ell(8, 9, 5, 3.5, "G1"); c.ell(8, 8.5, 3.5, 2, "G2")
    c.p(11, 8, "R"); c.p(12, 8, "O3")
    c.r(3, 4 - f, 3, 1, "N3"); c.r(10, 4 - f, 3, 1, "N3"); c.vl(5, 5 - f, 2, "N3"); c.vl(10, 5 - f, 2, "N3")
    c.line(3, 10, 1, 12 + f, "G1")
    c.p(6, 12, "N3"); c.p(10, 12, "N3")


def e_scrap_bot(c, f):
    c.r(4, 4, 8, 8, "O1"); c.r(5, 5, 6, 6, "B2"); c.hl(4, 4, 8, "O2")
    c.r(6, 6, 4, 2, "K"); c.p(6 + f, 6, "Y"); c.p(9 - f, 6, "Y")
    c.r(2, 6 + f, 2, 4, "G1"); c.r(12, 7 - f, 2, 4, "G1")
    c.r(5, 12, 2, 2 + f, "N3"); c.r(9, 12, 2, 3 - f, "N3")
    c.p(7, 9, "G2"); c.p(8, 10, "G1")


def e_mud_crab(c, f):
    c.ell(8, 10, 5.5, 3.5, "B2"); c.ell(8, 9.5, 4, 2, "O1")
    c.p(6, 7, "K"); c.p(10, 7, "K"); c.vl(6, 6, 1, "B1"); c.vl(10, 6, 1, "B1")
    c.ell(2.5, 7 - f, 2, 2, "O1"); c.ell(13.5, 7 - (1 - f), 2, 2, "O1")
    c.p(2, 6 - f, "B1"); c.p(13, 6 - (1 - f), "B1")
    for x in (4, 6, 10, 12):
        c.p(x, 13 + (f if x < 8 else 1 - f), "B1")
    c.p(7, 9, "E3")


def e_sentry_turret(c, f):
    c.r(3, 10, 10, 5, "N3"); c.hl(3, 10, 10, "G1")
    c.ell(8, 8, 4, 3.5, "G1"); c.ell(8, 7.5, 3, 2, "G2")
    c.r(8, 6, 6, 2, "N3"); c.p(13, 6, "O3" if f else "K")
    c.p(7, 8, "R" if f else "O1")


def e_raider(c, f):
    c.r(5, 2, 6, 5, "SK"); c.hl(5, 2, 6, "R"); c.hl(5, 3, 6, "R")
    c.hl(5, 4, 6, "K"); c.p(6, 4, "O3"); c.p(9, 4, "O3")
    c.r(4, 7, 8, 5, "B2"); c.vl(4, 7, 5, "B1"); c.hl(4, 9, 8, "N3")
    c.r(5, 12, 2, 3 - f, "N2"); c.r(9, 12, 2, 2 + f, "N2")
    c.line(12, 4 + f, 14, 10, "G2"); c.p(12, 8, "SK")


def e_raider_gunner(c, f):
    c.r(5, 2, 6, 5, "SK"); c.r(5, 1, 6, 2, "E1"); c.hl(5, 4, 6, "K"); c.p(6, 4, "T3"); c.p(9, 4, "T3")
    c.r(4, 7, 8, 5, "E1"); c.vl(4, 7, 5, "N2"); c.hl(4, 8, 8, "E2")
    c.r(5, 12, 2, 3, "N2"); c.r(9, 12, 2, 3, "N2")
    c.r(9, 8, 6, 2, "G1"); c.p(14, 8, "O3" if f else "G2")


def e_bio_slime(c, f):
    if f == 0:
        c.ell(8, 10, 6, 4.5, "E2"); c.ell(8, 9, 4, 2.5, "E3")
    else:
        c.ell(8, 9, 5, 5.5, "E2"); c.ell(8, 8, 3, 3, "E3")
    c.p(6, 9, "K"); c.p(10, 9, "K"); c.p(5, 7, "W")
    c.p(9, 12, "P2"); c.p(4, 12, "E1")


def e_vine_beast(c, f):
    c.ell(8, 9, 5.5, 5, "E1"); c.ell(8, 8, 4, 3.5, "E2")
    c.r(6, 8, 4, 2, "K"); c.p(6, 8, "P2"); c.p(9, 8, "P2")
    for x in (3, 13):
        c.line(x, 5, x + (-1 if x < 8 else 1) * (2 - f), 1 + f, "E2")
    c.vl(5, 13, 2, "B1"); c.vl(10, 13, 2, "B1"); c.p(4 + f, 14, "B1")
    c.p(8, 4, "P1"); c.p(8, 3, "P2")


def e_spore_bat(c, f):
    c.ell(8, 8, 3, 3, "V"); c.ell(8, 7.5, 2, 1.8, "P1")
    c.p(7, 8, "Y"); c.p(9, 8, "Y")
    if f == 0:
        c.r(1, 5, 5, 3, "V"); c.r(11, 5, 5, 3, "V"); c.p(1, 8, "V"); c.p(15, 8, "V")
    else:
        c.r(2, 9, 4, 3, "V"); c.r(11, 9, 4, 3, "V")
    c.p(5, 13, "E3"); c.p(10, 14, "E3")


def e_sand_worm(c, f):
    pts = [(3, 12), (5, 10 - f), (7, 9), (9, 8 + f), (11, 6)]
    for i, (x, y) in enumerate(pts):
        c.ell(x + .5, y + .5, 2.5, 2.5, "S" if i % 2 else "B2")
    c.ell(12, 5, 3, 3, "B2"); c.p(13, 3, "K"); c.p(14, 5, "R"); c.hl(12, 6, 3, "K")
    c.hl(1, 14, 6, "S"); c.p(2, 13, "O3")


def e_dune_scav(c, f):
    c.r(5, 1, 6, 6, "S"); c.hl(5, 1, 6, "B2"); c.hl(5, 4, 6, "K"); c.p(6, 4, "O2"); c.p(9, 4, "O2")
    c.r(3, 7, 10, 5, "B2"); c.dith(3, 7, 10, 5, "S")
    c.r(5, 12, 2, 3 - f, "B1"); c.r(9, 12, 2, 2 + f, "B1")
    c.line(2, 6 - f, 2, 12, "G2"); c.p(2, 5 - f, "W")


def e_cryo_ghoul(c, f):
    c.r(5, 2 + f, 6, 5, "I"); c.p(6, 4 + f, "T1"); c.p(9, 4 + f, "T1"); c.hl(6, 6 + f, 4, "G1")
    c.r(4, 7, 8, 6, "G2"); c.dith(4, 7, 8, 6, "I")
    c.vl(3, 8, 5 - f, "I"); c.vl(12, 8, 4 + f, "I")
    c.r(5, 13, 2, 2, "G1"); c.r(9, 13, 2, 2, "G1")
    c.p(7, 9, "T3")


def e_frost_drone(c, f):
    c.ell(8, 8, 4.5, 4.5, "G2"); c.ell(8, 8, 3, 3, "I")
    c.ell(8, 8, 1.5, 1.5, "T3"); c.p(8, 8, "W")
    for a in range(4):
        ang = a * math.pi / 2 + f * math.pi / 4
        c.p(int(8 + math.cos(ang) * 6.5), int(8 + math.sin(ang) * 6.5), "I")
        c.p(int(8 + math.cos(ang) * 5.5), int(8 + math.sin(ang) * 5.5), "G2")


def e_security_mech(c, f):
    c.r(3, 3, 10, 8, "N3"); c.hl(3, 3, 10, "G1"); c.r(5, 5, 6, 2, "K"); c.hl(6, 5, 4, "R")
    c.r(1, 5, 2, 5, "O2"); c.r(13, 5, 2, 5, "O2")
    c.r(4, 11, 3, 4 - f, "G1"); c.r(9, 11, 3, 3 + f, "G1")
    c.p(7, 9, "Y")


def e_storm_wisp(c, f):
    c.ell(8, 8, 5 - f, 5 - f, "V"); c.ell(8, 8, 3.5, 3.5, "T2"); c.ell(8, 8, 2, 2, "T3")
    c.p(8, 8, "W")
    c.line(8, 2 + f, 10, 0, "Y"); c.line(13, 10, 15, 13 - f, "Y"); c.line(3, 11, 1, 14, "T3")


def b_pump_king(c, f):
    c.ell(16, 20, 13, 10, "O1"); c.ell(16, 19, 11, 8, "B2")
    c.r(10, 4, 12, 10, "G1"); c.hl(10, 4, 12, "G2")
    c.r(12, 7, 8, 3, "K"); c.p(13, 8, "R"); c.p(18, 8, "R")
    c.r(11, 1, 2, 3, "Y"); c.r(15, 0, 2, 4, "Y"); c.r(19, 1, 2, 3, "Y")
    c.r(2, 14 + f, 5, 4, "G1"); c.r(25, 15 - f, 5, 4, "G1")
    c.ell(16, 21, 4, 3, "T1"); c.ell(16, 21, 2, 1.5, "E3" if f else "T3")
    c.r(8, 28, 5, 3, "N3"); c.r(19, 28, 5, 3, "N3")
    c.dith(6, 24, 20, 3, "O1")


def b_mother_vine(c, f):
    c.ell(16, 18, 12, 11, "E1"); c.ell(16, 17, 10, 9, "E2")
    c.ell(16, 14, 6, 6, "P1"); c.ell(16, 14, 4, 4, "P2"); c.ell(16, 14, 2, 2, "Y")
    for i, (x, y) in enumerate(((3, 4), (28, 4), (2, 26), (29, 26))):
        c.line(16, 16, x + (f if i % 2 else -f), y, "E2")
        c.p(x, y, "E3")
    c.dith(8, 22, 16, 6, "E3")
    c.p(10, 20, "T3"); c.p(22, 21, "T3")


def b_sand_titan(c, f):
    c.ell(16, 18, 13, 12, "B2"); c.dith(4, 8, 24, 20, "S")
    c.r(9, 8, 14, 6, "B1"); c.r(10, 10, 4, 2, "O3"); c.r(18, 10, 4, 2, "O3")
    c.hl(11, 16, 10, "K"); c.dith(11, 17, 10, 1, "K")
    c.r(1, 12 + f, 6, 8, "G1"); c.r(25, 13 - f, 6, 8, "G1")
    c.r(8, 27, 6, 4, "B1"); c.r(18, 27, 6, 4, "B1")
    c.p(16, 4, "O2"); c.p(15, 5, "O2")


def b_frost_warden(c, f):
    c.r(9, 3, 14, 9, "G2"); c.hl(9, 3, 14, "W"); c.r(11, 6, 10, 2, "T1"); c.hl(12 + f, 6, 3, "T3")
    c.r(6, 12, 20, 12, "I"); c.dith(6, 12, 20, 12, "G2"); c.ell(16, 17, 3, 3, "T3")
    c.r(2, 12, 4, 10, "G2"); c.r(26, 12, 4, 10, "G2")
    c.line(28, 4 + f, 28, 22, "I"); c.p(28, 3 + f, "W")
    c.r(9, 24, 5, 7, "G1"); c.r(18, 24, 5, 7, "G1")


def b_storm_core(c, f):
    c.ell(16, 16, 13 - f, 13 - f, "V")
    c.ring(16, 16, 11, 11, "T2", 1.5)
    c.ell(16, 16, 7, 7, "N1"); c.ell(16, 16, 5, 5, "O2"); c.ell(16, 16, 3, 3, "Y"); c.ell(16, 16, 1.5, 1.5, "W")
    for a in range(6):
        ang = a * math.pi / 3 + f * .4
        c.line(16 + int(math.cos(ang) * 8), 16 + int(math.sin(ang) * 8),
               16 + int(math.cos(ang) * 14), 16 + int(math.sin(ang) * 14), "T3" if a % 2 else "Y")


ENEMIES = {
    "rat_drone": e_rat_drone, "scrap_bot": e_scrap_bot, "mud_crab": e_mud_crab,
    "sentry_turret": e_sentry_turret, "raider": e_raider, "raider_gunner": e_raider_gunner,
    "bio_slime": e_bio_slime, "vine_beast": e_vine_beast, "spore_bat": e_spore_bat,
    "sand_worm": e_sand_worm, "dune_scav": e_dune_scav, "cryo_ghoul": e_cryo_ghoul,
    "frost_drone": e_frost_drone, "security_mech": e_security_mech, "storm_wisp": e_storm_wisp,
}
BOSSES = {
    "boss_pump_king": b_pump_king, "boss_mother_vine": b_mother_vine,
    "boss_sand_titan": b_sand_titan, "boss_frost_warden": b_frost_warden,
    "boss_storm_core": b_storm_core,
}


def make_enemies():
    for table, size in ((ENEMIES, 16), (BOSSES, 32)):
        for name, fn in table.items():
            sheet = Image.new("RGBA", (size * 2, size), CLEAR)
            for f in range(2):
                c = Cv(size, size)
                fn(c, f)
                # 가장자리 1px 비워 외곽선 자리 확보
                c.outline("K")
                sheet.paste(c.im, (f * size, 0))
            save(sheet, "enemies", name + ".png")


# ================================================================ 아이콘
def i_wrench(c):
    c.line(3, 12, 10, 5, "G2"); c.line(4, 12, 11, 5, "G1")
    c.r(10, 2, 3, 3, "G2"); c.p(12, 4, CLEAR); c.p(11, 3, CLEAR); c.r(2, 11, 3, 3, "G2"); c.p(3, 12, "K")


def i_pipe_club(c):
    c.line(3, 13, 12, 4, "G1"); c.line(4, 13, 13, 4, "G2")
    c.r(11, 2, 3, 3, "O1"); c.r(2, 12, 2, 2, "B1")


def i_blade(c):
    c.line(4, 11, 12, 3, "W"); c.line(5, 11, 13, 3, "G2"); c.line(3, 10, 6, 13, "O2")
    c.line(2, 13, 3, 12, "B1")


def i_plasma_katana(c):
    c.line(5, 10, 13, 2, "T3"); c.line(6, 10, 14, 2, "W"); c.line(4, 9, 7, 12, "Y")
    c.line(2, 13, 4, 11, "N3")


def i_pulse_pistol(c):
    c.r(3, 5, 10, 4, "G1"); c.hl(3, 5, 10, "G2"); c.r(4, 9, 3, 4, "N3"); c.p(12, 6, "T3"); c.p(9, 7, "T3")


def i_pulse_rifle(c):
    c.r(1, 6, 14, 3, "G1"); c.hl(1, 6, 14, "G2"); c.r(3, 9, 3, 3, "N3"); c.r(9, 9, 2, 2, "N3")
    c.p(14, 7, "T3"); c.hl(6, 7, 3, "T2")


def i_rail_gun(c):
    c.r(1, 5, 14, 5, "N3"); c.hl(1, 5, 14, "G1"); c.hl(3, 7, 11, "O2"); c.p(14, 7, "Y")
    c.r(3, 10, 3, 3, "N2")


def i_jacket(c):
    c.r(3, 3, 10, 10, "O2"); c.vl(8, 3, 10, "O1"); c.r(1, 4, 2, 7, "O1"); c.r(13, 4, 2, 7, "O1")
    c.hl(6, 3, 4, "B1"); c.p(7, 4, CLEAR); c.p(8, 4, "K")


def i_armor_light(c):
    c.r(3, 3, 10, 10, "G1"); c.hl(3, 3, 10, "G2"); c.r(5, 5, 6, 4, "T2"); c.hl(5, 5, 6, "T3")
    c.r(2, 3, 2, 3, "G2"); c.r(12, 3, 2, 3, "G2")


def i_armor_heavy(c):
    c.r(2, 2, 12, 12, "N3"); c.hl(2, 2, 12, "G1"); c.r(4, 4, 8, 6, "G1"); c.hl(4, 7, 8, "O2")
    c.r(1, 2, 2, 5, "G2"); c.r(13, 2, 2, 5, "G2")


def i_exo_suit(c):
    c.r(3, 2, 10, 12, "N2"); c.r(5, 3, 6, 4, "O2"); c.p(7, 4, "Y"); c.vl(3, 2, 12, "O1"); c.vl(12, 2, 12, "O1")
    c.r(4, 9, 3, 5, "G1"); c.r(9, 9, 3, 5, "G1")


def i_medkit(c):
    c.r(2, 4, 12, 9, "W"); c.hl(2, 4, 12, "W"); c.hl(2, 12, 12, "G2")
    c.r(7, 5, 2, 7, "R"); c.r(4, 7, 8, 2, "R"); c.r(6, 2, 4, 2, "G1")


def i_stim(c):
    c.line(3, 12, 10, 5, "I"); c.line(4, 12, 11, 5, "T3"); c.line(11, 4, 13, 2, "G2")
    c.r(2, 12, 2, 2, "O2")


def i_ration(c):
    c.r(3, 5, 10, 8, "B2"); c.hl(3, 5, 10, "S"); c.r(5, 7, 6, 3, "W"); c.hl(6, 8, 4, "R")


def i_battery(c):
    c.r(4, 3, 8, 11, "N3"); c.r(6, 2, 4, 1, "G2"); c.r(5, 5, 6, 8, "E2"); c.r(5, 9, 6, 4, "E3")
    c.p(7, 6, "Y"); c.p(8, 7, "Y")


def i_keycard(c):
    c.r(2, 4, 12, 8, "T2"); c.hl(2, 4, 12, "T3"); c.r(3, 7, 4, 3, "Y"); c.hl(8, 6, 5, "W"); c.hl(8, 9, 4, "T1")


def i_chip(c):
    c.r(4, 4, 8, 8, "E1"); c.r(6, 6, 4, 4, "N2")
    for i in range(5, 12, 2):
        c.p(i, 2, "Y"); c.p(i, 13, "Y"); c.p(2, i, "Y"); c.p(13, i, "Y")
        c.p(i, 3, "G2"); c.p(i, 12, "G2"); c.p(3, i, "G2"); c.p(12, i, "G2")


def i_scrap(c):
    c.r(3, 6, 6, 6, "G1"); c.r(7, 4, 6, 5, "O1"); c.hl(7, 4, 6, "O2"); c.p(4, 7, "G2"); c.r(5, 10, 6, 3, "N3")


def i_data_shard(c):
    c.line(8, 2, 12, 8, "T3"); c.line(12, 8, 8, 14, "T2"); c.line(8, 14, 4, 8, "T2"); c.line(4, 8, 8, 2, "T3")
    c.ell(8, 8, 2.5, 4.5, "T2"); c.vl(7, 5, 4, "W")


def i_flower(c):
    c.vl(8, 8, 6, "E2"); c.p(7, 11, "E3"); c.p(9, 10, "E3")
    for dx, dy in ((0, -2), (2, 0), (0, 2), (-2, 0)):
        c.ell(8 + dx, 6 + dy, 1.5, 1.5, "P2")
    c.p(8, 6, "Y")


def i_coin(c):
    c.ell(8, 8, 5.5, 5.5, "O2"); c.ell(8, 8, 4, 4, "Y"); c.vl(8, 5, 6, "O2"); c.p(6, 5, "W")


def i_lamp(c):
    c.r(6, 2, 4, 2, "G1"); c.r(5, 4, 6, 8, "O3"); c.r(6, 5, 4, 6, "Y"); c.r(5, 12, 6, 2, "G1"); c.vl(5, 4, 8, "G1")


def i_fuse(c):
    c.r(3, 6, 10, 4, "I"); c.r(2, 5, 2, 6, "G2"); c.r(12, 5, 2, 6, "G2"); c.hl(4, 8, 8, "O2")


def i_seed(c):
    c.ell(8, 9, 3.5, 4.5, "B2"); c.ell(7, 8, 1.5, 2.5, "S"); c.line(8, 4, 10, 2, "E3"); c.p(11, 2, "E2")


def i_crystal(c):
    c.line(8, 1, 12, 7, "I"); c.line(12, 7, 8, 14, "T2"); c.line(8, 14, 4, 7, "T2"); c.line(4, 7, 8, 1, "I")
    c.ell(8, 7.5, 2.5, 5, "T3"); c.vl(7, 4, 5, "W")


def i_map(c):
    c.r(2, 3, 12, 10, "S"); c.vl(6, 3, 10, "B2"); c.vl(10, 3, 10, "B2")
    c.line(3, 10, 12, 5, "R"); c.p(12, 5, "R"); c.p(11, 4, "R"); c.dith(2, 3, 4, 3, "O3")


def i_letter(c):
    c.r(2, 4, 12, 8, "W"); c.line(2, 4, 8, 9, "G2"); c.line(13, 4, 8, 9, "G2"); c.p(8, 9, "R"); c.hl(2, 11, 12, "G2")


def i_generic(c):
    c.r(4, 4, 8, 8, "G1"); c.hl(4, 4, 8, "G2"); c.p(7, 7, "Y"); c.p(8, 8, "Y")


ICON_FUNCS = [
    ("wrench", i_wrench), ("pipe_club", i_pipe_club), ("blade", i_blade), ("plasma_katana", i_plasma_katana),
    ("pulse_pistol", i_pulse_pistol), ("pulse_rifle", i_pulse_rifle), ("rail_gun", i_rail_gun),
    ("jacket", i_jacket), ("armor_light", i_armor_light), ("armor_heavy", i_armor_heavy), ("exo_suit", i_exo_suit),
    ("medkit", i_medkit), ("stim", i_stim), ("ration", i_ration), ("battery", i_battery), ("keycard", i_keycard),
    ("chip", i_chip), ("scrap", i_scrap), ("data_shard", i_data_shard), ("flower", i_flower), ("coin", i_coin),
    ("lamp", i_lamp), ("fuse", i_fuse), ("seed", i_seed), ("crystal", i_crystal), ("map", i_map),
    ("letter", i_letter), ("generic", i_generic),
]


def make_icons():
    rows = (len(ICON_FUNCS) + 7) // 8
    sheet = Image.new("RGBA", (128, rows * 16), CLEAR)
    names = {}
    for i, (name, fn) in enumerate(ICON_FUNCS):
        c = Cv(16, 16)
        fn(c)
        c.outline("K")
        sheet.paste(c.im, ((i % 8) * 16, (i // 8) * 16))
        names[name] = i
    save(sheet, "icons.png")
    with open(os.path.join(OUT, "icons.json"), "w", encoding="utf-8") as f:
        json.dump(names, f, ensure_ascii=False, indent=1)


# ================================================================ 효과
def fx_slash(c, k):
    a0 = -2.2 + k * .55
    for i in range(14):
        a = a0 + i * .12
        for rr, col in ((7, "W"), (6, "O3"), (5, "O2")):
            if i < 3 and col == "W":
                col = "O3"
            c.p(int(8 + math.cos(a) * rr), int(8 + math.sin(a) * rr), col)
    if k == 3:
        c.im.putalpha(c.im.getchannel("A").point(lambda v: 150 if v else 0))


def make_fx():
    frames = []
    for k in range(4):
        c = Cv(16, 16); fx_slash(c, k); frames.append(c)
    c = Cv(16, 16); c.ell(8, 8, 3, 2, "T2"); c.ell(8, 8, 2, 1.2, "T3"); c.p(8, 8, "W"); c.p(9, 8, "W"); c.hl(2, 8, 3, "T1"); frames.append(c)
    c = Cv(16, 16); c.ell(8, 8, 3, 3, "P1"); c.ell(8, 8, 2, 2, "P2"); c.p(8, 8, "W"); c.outline("K"); frames.append(c)
    for k in range(3):
        c = Cv(16, 16)
        r1 = 2 + k * 2
        col = ["W", "Y", "O2"][k]
        for ang in range(0, 360, 45):
            a = math.radians(ang + k * 20)
            c.line(8, 8, int(8 + math.cos(a) * r1), int(8 + math.sin(a) * r1), col if ang % 90 == 0 else "O3")
        if k < 2:
            c.r(7, 7, 2, 2, "W")
        frames.append(c)
    for k in range(3):
        c = Cv(16, 16)
        if k == 0:
            c.ell(8, 8, 4, 4, "O3"); c.ell(8, 8, 2.5, 2.5, "Y"); c.ell(8, 8, 1, 1, "W")
        elif k == 1:
            c.ell(8, 8, 7, 7, "O1"); c.ell(8, 8, 5.5, 5.5, "O2"); c.ell(8, 7, 3.5, 3.5, "O3"); c.dith(4, 4, 8, 8, "Y")
        else:
            c.ell(8, 8, 7, 6, "N3"); c.dith(1, 1, 14, 14, "G1"); c.ell(8, 9, 3, 2, "O1")
            for x, y in ((2, 3), (13, 4), (12, 13), (3, 12)):
                c.p(x, y, "O2")
            # 가장자리 듬성듬성
            for y in range(16):
                for x in range(16):
                    if (x * 7 + y * 3) % 5 == 0 and c.g(x, y)[3] and math.hypot(x - 8, y - 8) > 5:
                        c.p(x, y, CLEAR)
        frames.append(c)
    c = Cv(16, 16); c.ell(8, 12, 5.5, 2.2, (11, 13, 20, 110)); c.ell(8, 12, 3.5, 1.4, (11, 13, 20, 150)); frames.append(c)
    c = Cv(16, 16)
    c.r(2, 2, 12, 9, "W"); c.p(2, 2, CLEAR); c.p(13, 2, CLEAR); c.p(2, 10, CLEAR); c.p(13, 10, CLEAR)
    c.r(5, 11, 2, 2, "W"); c.p(4, 13, "W")
    for x in (4, 7, 10):
        c.r(x, 6, 2, 2, "N2")
    c.outline("K"); frames.append(c)
    c = Cv(16, 16); c.r(6, 1, 4, 9, "Y"); c.vl(6, 1, 9, "O3"); c.r(6, 12, 4, 3, "Y"); c.vl(9, 1, 9, "O2"); c.outline("K"); frames.append(c)
    for opened in (False, True):
        c = Cv(16, 16)
        c.r(1, 6, 14, 9, "B2"); c.hl(1, 6, 14, "S"); c.hl(1, 10, 14, "B1"); c.r(1, 14, 14, 1, "B1")
        c.vl(1, 6, 9, "G1"); c.vl(14, 6, 9, "G1")
        if opened:
            c.r(2, 7, 12, 3, "K"); c.dith(3, 7, 10, 2, "O1")
            c.r(1, 2, 14, 4, "B1"); c.hl(1, 2, 14, "B2"); c.p(7, 5, "O3"); c.p(5, 7, "Y"); c.p(10, 8, "Y")
        else:
            c.r(1, 3, 14, 4, "B2"); c.hl(1, 3, 14, "S"); c.hl(1, 6, 14, "B1")
            c.r(7, 6, 2, 3, "Y"); c.p(7, 8, "K")
        c.outline("K"); frames.append(c)
    c = Cv(16, 16)
    c.vl(8, 3, 11, "W"); c.hl(3, 8, 11, "W"); c.p(8, 8, "Y")
    c.p(6, 6, "O3"); c.p(10, 6, "O3"); c.p(6, 10, "O3"); c.p(10, 10, "O3")
    c.p(8, 3, "Y"); c.p(8, 13, "Y"); c.p(3, 8, "Y"); c.p(13, 8, "Y")
    frames.append(c)
    sheet = Image.new("RGBA", (16 * len(frames), 16), CLEAR)
    for i, fc in enumerate(frames):
        sheet.paste(fc.im, (i * 16, 0))
    save(sheet, "fx.png")
    assert len(frames) == 18, len(frames)


# ================================================================ 타이틀 배경
def make_title():
    rng = random.Random(2100)
    W, H = 320, 180
    c = Cv(W, H)
    horizon = 112
    # 하늘: 띠 + 디더 경계
    bands = [(0, "K"), (30, "N1"), (62, "N2"), (88, "V"), (104, "O1")]
    for i, (y0, col) in enumerate(bands):
        y1 = bands[i + 1][0] if i + 1 < len(bands) else horizon
        c.r(0, y0, W, y1 - y0, col)
        if i > 0:
            c.dith(0, y0 - 3, W, 3, col)
            c.dith(0, y0 - 6, W, 2, col, 1) if False else None
    c.r(0, horizon, W, 6, "O1")
    c.dith(0, horizon - 4, W, 4, "O2")
    c.hl(0, horizon + 1, W, "O2")
    for _ in range(70):
        x, y = rng.randrange(W), rng.randrange(0, 60)
        c.p(x, y, rng.choice(["G1", "G2", "W", "N3"]))
    # 구름 띠
    for _ in range(9):
        x, y = rng.randrange(-40, W), rng.randrange(40, 95)
        w = rng.randrange(40, 90)
        c.hl(x, y, w, "N3"); c.hl(x + 6, y + 1, w - 12, "N3"); c.dith(x + 3, y - 1, w - 6, 1, "N3")
    # 기상탑 (멀리)
    tx = 236
    c.r(tx - 3, 20, 6, horizon - 20, "N1")
    c.vl(tx - 4, 40, horizon - 40, "N2"); c.vl(tx + 3, 40, horizon - 40, "N2")
    for y in range(28, horizon, 9):
        c.hl(tx - 6, y, 12, "N2"); c.p(tx - 6, y, "N3")
    c.ell(tx, 20, 11, 4, "N2"); c.ring(tx, 20, 12, 4.5, "O2"); c.ring(tx, 20, 15, 6, "O1")
    c.vl(tx, 4, 14, "N3"); c.p(tx, 3, "R"); c.p(tx, 2, "O3")
    for k in range(10):
        a = k * .63
        c.p(int(tx + math.cos(a) * 20), int(20 + math.sin(a) * 7), "T3" if k % 3 else "O3")
    # 먼 빌딩
    x = 0
    while x < W:
        w = rng.randrange(10, 22); h = rng.randrange(20, 55)
        if abs(x + w / 2 - tx) > 14:
            c.r(x, horizon - h, w, h, "N2")
            for wy in range(horizon - h + 3, horizon - 4, 4):
                for wx in range(x + 2, x + w - 2, 3):
                    if rng.random() < .18:
                        c.p(wx, wy, rng.choice(["O2", "O1", "T2"]))
        x += w + rng.randrange(0, 4)
    # 가까운 빌딩 + 기둥
    x = -5
    near = []
    while x < W:
        w = rng.randrange(22, 40); h = rng.randrange(28, 62)
        top = horizon - h + 6
        if abs(x + w / 2 - tx) < 26 + w / 2:
            x += 6
            continue
        near.append((x, w, top))
        c.r(x, top, w, horizon + 4 - top, "N1")
        c.hl(x, top, w, "N3")
        for wy in range(top + 4, horizon - 2, 5):
            for wx in range(x + 2, x + w - 3, 4):
                r_ = rng.random()
                if r_ < .3:
                    c.r(wx, wy, 2, 2, rng.choice(["O3", "O2", "Y", "O2"]))
                elif r_ < .36:
                    c.r(wx, wy, 2, 2, "T3")
        # 물탱크/안테나
        if rng.random() < .5:
            c.r(x + 4, top - 5, 6, 5, "N2"); c.hl(x + 4, top - 5, 6, "N3")
        else:
            c.vl(x + w // 2, top - 9, 9, "N3"); c.p(x + w // 2, top - 10, "R")
        # 기둥
        for sx in range(x + 3, x + w - 1, 8):
            c.r(sx, horizon + 4, 2, 10, "N2")
        x += w + rng.randrange(4, 14)
    # 네온 간판
    def sign(sx, sy, col, glow, n):
        c.r(sx - 1, sy - 1, 9, n * 7 + 2, glow)
        c.r(sx, sy, 7, n * 7, "K")
        for k in range(n):
            g = rng.choice([["##.#", "#..#", "####", "...#", ".###"], [".##.", "#..#", ".##.", "....", "####"],
                            ["###.", "..#.", "..##", "....", "#..."], ["#.#.", "###.", "#.##", "....", "###."]])
            for j, row in enumerate(g):
                for i, ch in enumerate(row):
                    if ch == "#":
                        c.p(sx + 2 + i - 1 + (i > 2), sy + 1 + k * 7 + j, col)
    for (bx, bw, top), cols in zip(near[1::2], [("P2", "P1"), ("T3", "T1"), ("O3", "O1"), ("P2", "P1"), ("T3", "T1")]):
        if top + 8 < horizon - 22:
            sign(bx + 3, top + 6, cols[0], cols[1], rng.randrange(2, 4))
    # 물
    c.r(0, horizon + 4, W, H - horizon - 4, "N1")
    c.dith(0, horizon + 4, W, 3, "N2")
    for y in range(horizon + 14, H, 2):
        c.dith(0, y, W, 1, "K") if y > 150 else None
    for bx, bw, _top in near:  # 물 위 기둥
        for sx in range(bx + 3, bx + bw - 1, 8):
            c.r(sx, horizon + 4, 2, 14, "K"); c.vl(sx, horizon + 4, 14, "N2")
            c.hl(sx - 1, horizon + 17, 4, "N3")
    # 반사광
    src = c.im.copy()
    sp = src.load()
    for y in range(horizon + 6, H):
        d = y - (horizon + 4)
        sy = horizon + 2 - d
        if sy < 0:
            break
        for xx in range(0, W):
            col = sp[xx, sy]
            if col in (PAL["O3"], PAL["Y"], PAL["O2"], PAL["T3"], PAL["P2"]) and y % 2 == 0 and rng.random() > d / 45:
                off = int(math.sin(y * .5) * 1.5)
                c.p(xx + off, y, PAL["O1"] if col in (PAL["O3"], PAL["Y"], PAL["O2"]) else (PAL["T1"] if col == PAL["T3"] else PAL["P1"]))
    for k in range(12):  # 기상탑 불빛 반사
        c.hl(tx - 6 + int(math.sin(k) * 3), horizon + 8 + k * 3, 12 - k // 2, "O1" if k % 2 else "O2")
    for _ in range(40):
        x, y = rng.randrange(W), rng.randrange(horizon + 8, H)
        c.hl(x, y, rng.randrange(2, 6), "N3")
    # 근경: 판자 다리와 가로등
    c.r(0, 160, W, 3, "B1"); c.hl(0, 160, W, "B2")
    for px_ in range(6, W, 22):
        c.r(px_, 163, 3, 17, "K")
    for lx in (40, 150, 290):
        c.vl(lx, 138, 22, "N3"); c.r(lx - 2, 136, 5, 2, "K"); c.hl(lx - 1, 137, 3, "Y")
        c.dith(lx - 6, 150, 13, 10, "O1")
        c.hl(lx - 1, 160, 3, "O3")
    im = c.im
    save(im, "title_bg.png")
    save(im.resize((W * 4, H * 4), Image.NEAREST), "title_bg_2x.png")


def make_ui():
    c = Cv(24, 24)
    c.r(0, 0, 24, 24, "K")
    c.r(1, 1, 22, 22, "O2")
    c.r(2, 2, 20, 20, "N1")
    c.r(3, 3, 18, 18, "N1")
    c.dith(2, 2, 20, 20, "N2")
    c.r(4, 4, 16, 16, "N1")
    for x, y in ((1, 1), (22, 1), (1, 22), (22, 22)):
        c.p(x, y, "O3")
    c.hl(2, 2, 20, "O1"); c.vl(2, 2, 20, "O1")
    save(c.im, "ui_frame.png")


def main():
    make_tiles()
    make_chars()
    make_enemies()
    make_icons()
    make_fx()
    make_title()
    make_ui()
    print("sprites ->", OUT)


if __name__ == "__main__":
    main()
