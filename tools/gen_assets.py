#!/usr/bin/env python3
"""Deterministic pixel-art asset generator for the Neo-Seoul 2100 RPG.

All art is original and drawn here in code with a shared limited palette.
Run from anywhere:  python3 tools/gen_assets.py
Output is byte-identical on every run (all randomness is seeded).
"""
import os
import random
import zlib

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPR_DIR = os.path.join(ROOT, "assets", "sprites")
UI_DIR = os.path.join(ROOT, "assets", "ui")

# --------------------------------------------------------------------------
# Palette (shared by every sheet)
# --------------------------------------------------------------------------


def _hex(h):
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), 255)


K0 = _hex("0b0e1a")  # outline / deepest navy
N1 = _hex("161c36")  # navy shadow
N2 = _hex("26305a")  # navy
N3 = _hex("3d4a78")  # slate blue
G1 = _hex("4a5263")  # concrete dark
G2 = _hex("6e7584")  # concrete mid
G3 = _hex("9aa0ad")  # concrete light
G4 = _hex("cdd1da")  # light grey
W = _hex("f4f6fa")  # white
P1 = _hex("8c1d4f")  # pink dark
P2 = _hex("ff3d7f")  # neon pink
P3 = _hex("ffa3c6")  # pink light
C1 = _hex("137a8c")  # cyan dark
C2 = _hex("2de2e6")  # neon cyan
C3 = _hex("c2fcfd")  # cyan light
A1 = _hex("9a5800")  # amber dark
A2 = _hex("ffb000")  # amber
A3 = _hex("ffe08a")  # amber light
R1 = _hex("4f2418")  # rust dark
R2 = _hex("94452a")  # rust
R3 = _hex("cf7a3c")  # rust light
V1 = _hex("1d4330")  # moss dark
V2 = _hex("3c7a3e")  # moss
V3 = _hex("86b84c")  # moss light / toxic glint
T1 = _hex("12303e")  # flood water dark
T2 = _hex("1e5866")  # flood water
S1 = _hex("8f5a44")  # skin shade
S2 = _hex("e0a982")  # skin
D1 = _hex("6a5a44")  # mud dark
D2 = _hex("9c8662")  # mud / sand
CLEAR = (0, 0, 0, 0)

PALETTE = [K0, N1, N2, N3, G1, G2, G3, G4, W, P1, P2, P3, C1, C2, C3,
           A1, A2, A3, R1, R2, R3, V1, V2, V3, T1, T2, S1, S2, D1, D2]

RAMPS = [
    [K0, N1, N2, N3],
    [N3, G1, G2, G3, G4, W],
    [P1, P2, P3],
    [C1, C2, C3],
    [R1, R2, R3],
    [A1, A2, A3],
    [V1, V2, V3],
    [T1, T2],
    [S1, S2],
    [D1, D2],
]


def dark(c):
    for r in RAMPS:
        if c in r:
            i = r.index(c)
            return r[max(0, i - 1)] if i > 0 else (N1 if r[0] != K0 else K0)
    return c


def light(c):
    for r in RAMPS:
        if c in r:
            i = r.index(c)
            return r[min(len(r) - 1, i + 1)]
    return c


# --------------------------------------------------------------------------
# Tiny canvas helper
# --------------------------------------------------------------------------


class Spr:
    def __init__(self, w, h, bg=None):
        self.w, self.h = w, h
        self.img = Image.new("RGBA", (w, h), bg if bg else CLEAR)
        self.px = self.img.load()

    def p(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            self.px[x, y] = c if c is not None else CLEAR

    def g(self, x, y):
        if 0 <= x < self.w and 0 <= y < self.h:
            return self.px[x, y]
        return CLEAR

    def rect(self, x0, y0, x1, y1, c):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                self.p(x, y, c)

    def hl(self, x0, x1, y, c):
        self.rect(x0, y, x1, y, c)

    def vl(self, x, y0, y1, c):
        self.rect(x, y0, x, y1, c)

    def line(self, x0, y0, x1, y1, c):
        dx, dy = abs(x1 - x0), -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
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

    def ellipse(self, cx, cy, rx, ry, c):
        """Filled ellipse centred on (cx, cy) which may be .5 values."""
        for y in range(self.h):
            for x in range(self.w):
                dx = (x + 0.5 - cx) / (rx + 0.01)
                dy = (y + 0.5 - cy) / (ry + 0.01)
                if dx * dx + dy * dy <= 1.0:
                    self.p(x, y, c)

    def ring(self, cx, cy, r_out, r_in, c, ry_scale=1.0):
        for y in range(self.h):
            for x in range(self.w):
                dx = x + 0.5 - cx
                dy = (y + 0.5 - cy) / ry_scale
                d = (dx * dx + dy * dy) ** 0.5
                if r_in <= d <= r_out:
                    self.p(x, y, c)

    def opaque(self, x, y):
        return self.g(x, y)[3] > 0

    def outline(self, c=K0, diag=False):
        add = []
        for y in range(self.h):
            for x in range(self.w):
                if self.opaque(x, y):
                    continue
                nb = [(1, 0), (-1, 0), (0, 1), (0, -1)]
                if diag:
                    nb += [(1, 1), (-1, -1), (1, -1), (-1, 1)]
                for dx, dy in nb:
                    if self.opaque(x + dx, y + dy):
                        add.append((x, y))
                        break
        for x, y in add:
            self.p(x, y, c)
        return self

    def edge_shade(self, skip=(K0,)):
        """Top-left light: lighten pixels exposed up/left, darken exposed down/right."""
        src = self.img.copy().load()
        for y in range(self.h):
            for x in range(self.w):
                c = src[x, y]
                if c[3] == 0 or c in skip:
                    continue

                def ex(dx, dy):
                    xx, yy = x + dx, y + dy
                    if not (0 <= xx < self.w and 0 <= yy < self.h):
                        return True
                    return src[xx, yy][3] == 0 or src[xx, yy] == K0

                if ex(1, 0) or ex(0, 1):
                    self.px[x, y] = dark(c)
                elif ex(-1, 0) or ex(0, -1):
                    self.px[x, y] = light(c)
        return self

    def blit(self, other, ox, oy):
        for y in range(other.h):
            for x in range(other.w):
                c = other.px[x, y]
                if c[3]:
                    self.p(ox + x, oy + y, c)

    def mirrored(self):
        s = Spr(self.w, self.h)
        for y in range(self.h):
            for x in range(self.w):
                s.px[self.w - 1 - x, y] = self.px[x, y]
        return s

    def shifted(self, dx, dy):
        s = Spr(self.w, self.h)
        s.blit(self, dx, dy)
        return s


def rng(name):
    return random.Random(zlib.crc32(name.encode()))


def sheet(cols, rows, cw, ch, cells, bg=None):
    """cells: dict (col,row)->Spr"""
    out = Spr(cols * cw, rows * ch, bg)
    for (c, r), s in cells.items():
        out.blit(s, c * cw, r * ch)
    return out


def save(s, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    # strip any metadata so output is byte-identical
    s.img.save(path, format="PNG", optimize=False, compress_level=9)


# --------------------------------------------------------------------------
# TILES (16x16, 8x3)
# --------------------------------------------------------------------------


def t_concrete(seed="concrete", base=G1):
    s = Spr(16, 16, base)
    r = rng(seed)
    # slab seams: shadow bottom/right, highlight top/left
    s.hl(0, 15, 15, N3)
    s.vl(15, 0, 15, N3)
    s.hl(0, 14, 0, G2)
    s.vl(0, 0, 14, G2)
    # sparse wear specks
    for _ in range(7):
        x, y = r.randint(2, 13), r.randint(2, 13)
        s.p(x, y, r.choice([N3, G2]))
    # crack
    s.line(3, 9, 6, 11, N3)
    s.p(7, 11, N3)
    s.p(6, 10, N3)
    # damp puddle with cyan reflection
    s.hl(9, 12, 4, N3)
    s.hl(10, 13, 5, N3)
    s.p(10, 4, C1)
    return s


def t_metal_plate():
    s = Spr(16, 16, G2)
    s.hl(0, 15, 0, G3)
    s.vl(0, 0, 15, G3)
    s.hl(0, 15, 15, G1)
    s.vl(15, 0, 15, G1)
    s.hl(1, 14, 14, N3)
    # tread pattern
    for y in range(3, 13, 3):
        for x in range(3 + (y // 3) % 2 * 2, 13, 4):
            s.p(x, y, G3)
            s.p(x + 1, y + 1, G1)
    # rivets
    for x, y in ((2, 2), (13, 2), (2, 13), (13, 13)):
        s.p(x, y, G4)
        s.p(x + 1, y + 1 if y < 14 else y, G1)
    return s


def t_neon_grate():
    s = Spr(16, 16, N1)
    # glowing pit under grate
    s.rect(2, 2, 13, 13, C1)
    s.rect(5, 5, 10, 10, C2)
    s.rect(7, 7, 8, 8, C3)
    # bars
    for i in range(0, 16, 3):
        s.vl(i, 0, 15, G1)
        s.hl(0, 15, i, G1)
    for i in range(0, 16, 3):
        for j in range(0, 16, 3):
            s.p(i, j, G2)
    s.hl(0, 15, 15, K0)
    s.vl(15, 0, 15, K0)
    return s


def wall_base(face=G2, top=G3, top_h=5):
    s = Spr(16, 16, face)
    s.rect(0, 0, 15, top_h - 1, top)
    s.hl(0, 15, 0, G4)
    s.hl(0, 15, top_h - 1, dark(top))
    s.hl(0, 15, top_h, K0)
    s.hl(0, 15, 15, N2)
    return s


def t_concrete_wall():
    s = wall_base(G2, G3)
    # panel seams
    s.hl(0, 15, 10, G1)
    s.vl(7, 6, 9, G1)
    s.vl(3, 11, 14, G1)
    s.vl(11, 11, 14, G1)
    s.hl(0, 15, 6, G3)
    # rust drip from top
    s.vl(12, 6, 9, R2)
    s.vl(13, 6, 7, R1)
    s.p(12, 10, R1)
    # moss at foot
    for x in (0, 1, 2, 5, 9, 10, 14):
        s.p(x, 14, V2)
    for x in (1, 9):
        s.p(x, 13, V3)
    s.hl(0, 15, 15, V1)
    return s


def t_metal_wall():
    s = wall_base(G2, N3)
    s.hl(1, 14, 2, G1)
    for x in range(0, 16, 3):
        s.vl(x, 6, 14, G3)
        s.vl(x + 1, 6, 14, G2)
        s.vl(x + 2, 6, 14, G1)
    s.hl(0, 15, 6, G4)
    # rust patches
    s.rect(9, 11, 10, 13, R2)
    s.p(11, 12, R1)
    s.p(9, 14, R3)
    s.p(3, 8, R2)
    return s


def t_water(phase=0):
    s = Spr(16, 16, T1)
    waves = [(1, 2, 4), (9, 3, 5), (4, 7, 4), (12, 9, 3), (0, 12, 4), (7, 13, 5)]
    for x, y, ln in waves:
        x = (x + phase) % 16
        for i in range(ln):
            s.p((x + i) % 16, y, T2)
        s.p((x + 1) % 16, y - 1 if y > 0 else 15, C1)
    # toxic glints
    s.p(6, 4, V3)
    s.p(14, 14, V3)
    s.p(2, 9, C2)
    return s


def t_grass():
    s = Spr(16, 16, V1)
    r = rng("grass")
    # a bit of concrete showing through
    s.rect(10, 11, 14, 14, G1)
    s.hl(10, 14, 11, G2)
    for _ in range(26):
        x, y = r.randint(0, 15), r.randint(1, 15)
        s.p(x, y, V2)
        s.p(x, y - 1, V3 if r.random() < 0.5 else V2)
    s.p(4, 5, P2)
    s.p(5, 4, P3)
    s.p(12, 3, A2)
    return s


def t_asphalt():
    s = Spr(16, 16, N2)
    r = rng("asphalt")
    for _ in range(14):
        s.p(r.randint(0, 15), r.randint(0, 15), r.choice([N1, N3, G1]))
    # faded dashed centre marking
    s.rect(2, 7, 11, 8, A1)
    s.rect(3, 7, 10, 7, A2)
    for x in (5, 8, 9):
        s.p(x, 8, N3)
    s.p(6, 7, A1)
    s.line(12, 2, 14, 4, N1)
    return s


def t_door():
    s = wall_base(G1, N3)
    s.rect(2, 6, 13, 15, G3)
    s.vl(7, 6, 15, G1)
    s.vl(8, 6, 15, G4)
    s.vl(2, 6, 15, G4)
    s.vl(13, 6, 15, G2)
    s.hl(2, 13, 6, G4)
    # hazard stripe base
    for x in range(2, 14):
        s.p(x, 14, A2 if (x // 2) % 2 == 0 else K0)
    s.hl(2, 13, 15, N1)
    # status light and handle slots
    s.rect(10, 2, 11, 3, P2)
    s.p(10, 2, P3)
    s.hl(4, 6, 10, G2)
    s.hl(9, 11, 10, G2)
    return s


def t_terminal():
    s = t_concrete("term_floor")
    # console body
    s.rect(2, 1, 13, 12, G1)
    s.rect(3, 2, 12, 9, K0)
    s.rect(4, 3, 11, 8, C1)
    for y, ln in ((4, 5), (5, 3), (6, 6), (7, 2)):
        s.hl(5, 5 + ln - 1, y, C2)
    s.p(10, 4, C3)
    s.hl(2, 13, 1, G3)
    s.vl(2, 1, 12, G2)
    # keyboard slab
    s.rect(1, 10, 14, 13, G2)
    s.hl(1, 14, 10, G3)
    for x in range(3, 13, 2):
        s.p(x, 11, G4)
        s.p(x, 12, G1)
    s.hl(1, 14, 14, K0)
    s.p(12, 12, A2)
    # glow spill on floor
    s.hl(3, 12, 15, C1)
    return s


def t_crate():
    s = t_concrete("crate_floor")
    s.rect(1, 2, 14, 14, R2)
    s.rect(1, 2, 14, 4, R3)  # top face
    s.hl(1, 14, 5, R1)
    s.rect(2, 6, 13, 13, R2)
    s.line(2, 6, 13, 13, R3)
    s.line(2, 13, 13, 6, R3)
    s.vl(1, 2, 14, R3)
    s.vl(14, 2, 14, R1)
    s.hl(1, 14, 14, R1)
    s.rect(1, 2, 14, 2, A3)
    s.p(1, 2, A3)
    # outline
    s.hl(1, 14, 1, K0)
    s.hl(1, 14, 15, K0)
    s.vl(0, 2, 14, K0)
    s.vl(15, 2, 14, K0)
    # stencil
    s.rect(6, 8, 9, 11, R1)
    s.rect(7, 9, 8, 10, R2)
    return s


def neon_sign(main, dim, hi, glyph):
    s = wall_base(G1, N3)
    s.rect(2, 1, 13, 14, K0)
    s.rect(1, 2, 14, 13, K0)
    # glow halo
    s.rect(2, 2, 13, 13, dim)
    s.rect(3, 3, 12, 12, K0)
    for (x, y) in glyph:
        s.p(x, y, main)
    # hot spot
    if glyph:
        s.p(glyph[0][0], glyph[0][1], hi)
    return s


def t_sign_pink():
    # stylised abstract glyph (not text): a cup with steam
    g = [(5, 6), (5, 7), (5, 8), (6, 9), (7, 9), (8, 9), (9, 9), (10, 8),
         (10, 7), (10, 6), (6, 6), (7, 6), (8, 6), (9, 6), (11, 7), (6, 4),
         (8, 4), (7, 5), (9, 5), (5, 11), (6, 11), (7, 11), (8, 11), (9, 11),
         (10, 11)]
    return neon_sign(P2, P1, P3, g)


def t_sign_cyan():
    # arrow + bars glyph
    g = [(4, 5), (5, 5), (6, 5), (7, 5), (8, 5), (9, 5), (10, 5), (9, 4),
         (8, 3), (9, 6), (8, 7), (4, 8), (4, 9), (4, 10), (6, 8), (6, 9),
         (6, 10), (8, 9), (8, 10), (10, 10), (11, 10), (10, 8), (11, 8),
         (11, 9)]
    return neon_sign(C2, C1, C3, g)


def t_pipe_wall():
    s = wall_base(G1, N3)
    # horizontal pipes
    for y, col in ((7, G3), (11, R3)):
        s.hl(0, 15, y - 1, K0)
        s.hl(0, 15, y, light(col))
        s.hl(0, 15, y + 1, col)
        s.hl(0, 15, y + 2, dark(col))
        s.hl(0, 15, y + 3, K0)
    # vertical pipe
    s.rect(3, 5, 5, 15, G2)
    s.vl(3, 5, 15, G4)
    s.vl(5, 5, 15, G1)
    s.vl(2, 5, 15, K0)
    s.vl(6, 5, 15, K0)
    # joint bands
    s.hl(2, 6, 9, G3)
    s.hl(2, 6, 13, R2)
    # valve wheel
    s.rect(9, 4, 14, 9, K0)
    s.hl(11, 12, 4, P2)
    s.hl(11, 12, 9, P1)
    s.vl(9, 6, 7, P2)
    s.vl(14, 6, 7, P1)
    s.p(10, 5, P3)
    s.p(13, 5, P2)
    s.p(10, 8, P2)
    s.p(13, 8, P1)
    s.rect(11, 6, 12, 7, G3)
    # drip
    s.p(9, 14, C1)
    s.p(9, 15, C2)
    return s


def t_lamp():
    s = t_concrete("lamp_floor")
    # warm light pool, ordered-dithered so it stays crisp
    for y in range(16):
        for x in range(16):
            dx, dy = (x + 0.5 - 8) / 7.0, (y + 0.5 - 11) / 4.5
            d = dx * dx + dy * dy
            if d <= 0.35:
                s.p(x, y, A1)
            elif d <= 1.0 and (x + y) % 2 == 0:
                s.p(x, y, A1)
    # base plate + pole
    s.rect(6, 12, 9, 13, G2)
    s.hl(6, 9, 12, G3)
    s.hl(6, 9, 14, K0)
    s.vl(5, 12, 13, K0)
    s.vl(10, 12, 13, K0)
    s.vl(7, 2, 11, G3)
    s.vl(8, 2, 11, G1)
    s.vl(6, 2, 11, K0)
    s.vl(9, 3, 11, K0)
    # head, hanging out to the right
    s.hl(7, 13, 1, K0)
    s.hl(8, 12, 2, G2)
    s.rect(10, 2, 13, 3, G1)
    s.hl(10, 13, 2, G3)
    s.hl(9, 14, 4, K0)
    s.hl(10, 13, 4, A3)
    s.hl(14, 14, 2, K0)
    s.vl(14, 2, 3, K0)
    s.p(11, 5, A2)
    s.p(12, 5, A2)
    return s


def t_rubble():
    s = t_concrete("rubble_floor")
    chunks = [(2, 9, 6, 13), (8, 4, 12, 8), (9, 11, 13, 14), (3, 3, 5, 5)]
    for x0, y0, x1, y1 in chunks:
        s.rect(x0, y0, x1, y1, G2)
        s.hl(x0, x1, y0, G3)
        s.vl(x0, y0, y1, G3)
        s.hl(x0, x1, y1, N3)
        s.vl(x1, y0, y1, N3)
        s.hl(x0, x1 + 1, y1 + 1, K0)
    # rebar
    s.line(5, 7, 10, 10, R2)
    s.line(6, 7, 11, 10, R3)
    s.p(4, 7, R1)
    return s


def t_carpet():
    s = Spr(16, 16, N2)
    for y in range(16):
        for x in range(16):
            if (x + y) % 4 == 0:
                s.p(x, y, N3)
            if (x * 3 + y * 5) % 16 == 0:
                s.p(x, y, P1)
    s.hl(0, 15, 15, N1)
    s.vl(15, 0, 15, N1)
    # stain
    s.p(4, 10, N1)
    s.p(5, 10, N1)
    s.p(5, 11, N1)
    return s


def t_server_rack():
    s = wall_base(N1, N3)
    s.rect(1, 6, 14, 15, K0)
    lights = [C2, P2, A2, C2, V3, P2]
    for i, y in enumerate(range(7, 15, 2)):
        s.hl(2, 13, y, N2)
        s.hl(2, 13, y + 1, N1)
        s.p(3, y, lights[i % 6])
        s.p(5, y, lights[(i + 2) % 6])
        for x in range(8, 13, 2):
            s.p(x, y, G1)
    s.vl(1, 6, 15, G1)
    s.vl(14, 6, 15, N2)
    return s


def t_glass_wall():
    s = wall_base(N2, G2)
    s.rect(1, 6, 14, 15, N3)
    s.rect(1, 6, 14, 15, N2)
    for x in (1, 8):
        s.rect(x, 6, x + 5, 14, C1)
        s.rect(x, 10, x + 5, 14, N3)
    # reflections
    s.line(2, 13, 5, 7, C2)
    s.line(3, 13, 6, 8, C3)
    s.line(9, 14, 12, 8, C2)
    s.vl(7, 6, 15, G3)
    s.vl(0, 6, 15, G3)
    s.vl(14, 6, 15, G1)
    s.vl(15, 6, 15, G1)
    s.hl(0, 15, 15, G1)
    # rain droplets
    for x, y in ((4, 11), (11, 12), (13, 7)):
        s.p(x, y, W)
    return s


def t_mud():
    s = Spr(16, 16, D2)
    r = rng("mud")
    # crack network
    s.line(0, 4, 5, 6, D1)
    s.line(5, 6, 9, 3, D1)
    s.line(9, 3, 15, 5, D1)
    s.line(5, 6, 6, 11, D1)
    s.line(6, 11, 15, 12, D1)
    s.line(6, 11, 2, 15, D1)
    s.line(11, 12, 12, 15, D1)
    for _ in range(10):
        s.p(r.randint(0, 15), r.randint(0, 15), r.choice([A1, R3]))
    s.p(8, 8, G2)
    s.p(13, 9, G2)
    return s


def t_elevator():
    s = t_metal_plate()
    s.ring(8, 8, 7, 5.6, C1)
    s.ring(8, 8, 6.2, 5.0, C2)
    s.ellipse(8, 8, 4, 4, N2)
    s.ellipse(8, 8, 2.5, 2.5, N1)
    s.p(5, 4, C3)
    s.p(4, 5, C3)
    # chevrons
    s.p(7, 6, A2)
    s.p(8, 6, A2)
    s.p(6, 7, A2)
    s.p(9, 7, A2)
    return s


def t_holo_ad():
    s = wall_base(G1, N3)
    s.rect(1, 6, 14, 15, N1)
    # projector at base
    s.hl(5, 10, 15, G3)
    s.hl(6, 9, 14, C1)
    # hologram: a stylised face with scanlines
    s.ellipse(8, 9, 4, 4.5, C1)
    s.ellipse(8, 8.5, 3, 3.5, C2)
    s.p(6, 8, P2)
    s.p(9, 8, P2)
    s.hl(6, 9, 11, P2)
    s.rect(3, 2, 12, 3, P1)  # floating banner over top face
    s.hl(4, 11, 2, P2)
    for y in range(4, 14, 2):
        for x in range(2, 14):
            if s.g(x, y) in (C2, C1, P2):
                s.p(x, y, dark(s.g(x, y)))
    s.p(12, 5, C3)
    s.p(3, 12, C3)
    return s


def t_catwalk():
    s = Spr(16, 16, T1)
    # water visible on both sides
    for x in range(16):
        if x % 5 == 1:
            s.p(x, 0, T2)
            s.p(x + 1, 15, T2)
    s.p(9, 0, C1)
    s.p(4, 15, C1)
    # deck: horizontal grating planks
    s.rect(0, 3, 15, 12, G1)
    for y in range(4, 12, 2):
        s.hl(0, 15, y, G2)
    for x in range(1, 16, 4):
        s.vl(x, 4, 11, N3)
    # rails (top & bottom) with posts
    s.hl(0, 15, 1, G4)
    s.hl(0, 15, 2, K0)
    s.hl(0, 15, 12, N3)
    s.hl(0, 15, 13, G3)
    s.hl(0, 15, 14, K0)
    for x in (3, 11):
        s.p(x, 1, A2)
        s.p(x, 13, A1)
    return s


def t_void():
    return Spr(16, 16, K0)


def make_tiles():
    funcs = [t_concrete, t_metal_plate, t_neon_grate, t_concrete_wall,
             t_metal_wall, t_water, t_grass, t_asphalt,
             t_door, t_terminal, t_crate, t_sign_pink, t_sign_cyan,
             t_pipe_wall, t_lamp, t_rubble,
             t_carpet, t_server_rack, t_glass_wall, t_mud, t_elevator,
             t_holo_ad, t_catwalk, t_void]
    cells = {}
    for i, f in enumerate(funcs):
        cells[(i % 8, i // 8)] = f()
    return sheet(8, 3, 16, 16, cells)


# --------------------------------------------------------------------------
# HUMANOIDS (16x16) - parametric so every direction/frame is consistent
# --------------------------------------------------------------------------

DOWN, LEFT, RIGHT, UP = 0, 1, 2, 3


def humanoid(spec, d, f):
    """Draw a 16x16 humanoid. d: direction, f: frame 0-3 (walk)."""
    s = Spr(16, 16)
    ht = spec.get("head_top", 2)
    tt = ht + 6
    th = spec.get("torso_h", 4)
    lt = tt + th
    top = spec["top"]
    legs = spec["legs"]
    boots = spec.get("boots", N2)
    skin = spec.get("skin", S2)
    hair = spec.get("hair")
    step = {0: 0, 1: 1, 2: 0, 3: -1}[f]
    idle = spec.get("idle", False)
    bob = 0
    if idle:
        step = 0
        bob = 1 if f % 2 == 1 else 0
    else:
        bob = 1 if f in (1, 3) else 0

    # ---- legs
    if d in (DOWN, UP):
        for lx, st in ((5, step), (9, -step)):
            bottom = 14 if st >= 0 else 13
            s.rect(lx, lt, lx + 1, bottom - 1, legs)
            s.vl(lx + 1, lt, bottom - 1, dark(legs))
            s.hl(lx, lx + 1, bottom, boots)
    else:
        if step == 0:
            s.rect(6, lt, 9, 13, legs)
            s.vl(9, lt, 13, dark(legs))
            s.hl(6, 9, 14, boots)
        else:
            s.rect(5, lt, 6, 13, legs)
            s.hl(4, 6, 14, boots)
            s.rect(9, lt, 10, 13, dark(legs))
            s.hl(9, 11, 14, dark(boots) if boots != K0 else N1)
            s.rect(7, lt, 8, lt, legs)

    # ---- torso (bobbing)
    ty = tt + bob
    if d in (DOWN, UP):
        s.rect(4, ty, 11, lt - 1 + (1 if bob else 0) - (1 if bob else 0), top)
        s.rect(4, ty, 11, lt - 1, top)
        s.vl(4, ty, lt - 1, light(top))
        s.vl(11, ty, lt - 1, dark(top))
        s.hl(4, 11, lt - 1, dark(top))
        belt = spec.get("belt")
        if belt:
            s.hl(5, 10, lt - 1, belt)
        if d == DOWN and spec.get("zip", True):
            s.vl(7, ty + 1, lt - 2, dark(top))
        # arms
        swing = step if not idle else 0
        arm = spec.get("arm", top)
        for ax, sw in ((3, swing), (12, -swing)):
            s.rect(ax, ty, ax, ty + th - 2 + sw, arm)
            s.p(ax, ty + th - 1 + sw, skin if not spec.get("gloves") else spec["gloves"])
        s.vl(3, ty, ty + 1, light(arm))
    else:
        s.rect(5, ty, 10, lt - 1, top)
        s.vl(5, ty, lt - 1, light(top))
        s.vl(10, ty, lt - 1, dark(top))
        s.hl(5, 10, lt - 1, dark(top))
        belt = spec.get("belt")
        if belt:
            s.hl(5, 10, lt - 1, belt)
        swing = step if not idle else 0
        arm = spec.get("arm", top)
        ax = 7 - swing
        s.rect(ax, ty + 1, ax + 1, ty + th - 1, dark(arm))
        s.vl(ax, ty + 1, ty + th - 1, arm)
        s.p(ax, ty + th, skin if not spec.get("gloves") else spec["gloves"])

    # ---- head
    hy = ht + bob
    head_fn = spec.get("head_fn")
    if head_fn:
        head_fn(s, d, f, hy)
    else:
        default_head(s, spec, d, f, hy)

    extra = spec.get("extra")
    if extra:
        extra(s, d, f, hy, ty, lt)

    s.outline(K0)
    return s


def default_head(s, spec, d, f, hy):
    skin = spec.get("skin", S2)
    hair = spec.get("hair")
    style = spec.get("hair_style", "short")
    eyes = spec.get("eyes", K0)
    s.rect(5, hy, 10, hy + 5, skin)
    s.vl(10, hy + 1, hy + 5, S1 if skin == S2 else dark(skin))
    s.hl(5, 10, hy + 5, S1 if skin == S2 else dark(skin))
    if d == DOWN:
        s.p(6, hy + 3, eyes)
        s.p(9, hy + 3, eyes)
    elif d == LEFT:
        s.p(6, hy + 3, eyes)
        s.p(4, hy + 3, skin)  # nose
    elif d == RIGHT:
        s.p(9, hy + 3, eyes)
        s.p(11, hy + 3, skin)

    if hair is None:
        if style == "bald":
            s.p(6, hy, light(skin) if skin != S2 else W)
        return
    hl_ = light(hair)
    if style in ("short", "long", "cap", "bun"):
        s.rect(5, hy, 10, hy + 1, hair)
        s.hl(5, 8, hy - 1, hair)
        s.hl(6, 9, hy - 1, hair)
        s.p(6, hy, hl_)
        s.p(7, hy - 1, hl_)
        if d == DOWN:
            s.p(5, hy + 2, hair)
            s.p(10, hy + 2, hair)
        elif d == LEFT:
            s.rect(8, hy + 1, 10, hy + 3, hair)
            s.p(10, hy + 4, hair)
        elif d == RIGHT:
            s.rect(5, hy + 1, 7, hy + 3, hair)
            s.p(5, hy + 4, hair)
        else:
            s.rect(5, hy, 10, hy + 4, hair)
            s.hl(6, 9, hy + 1, hl_)
            s.vl(10, hy + 1, hy + 4, dark(hair))
    if style == "long":
        if d == DOWN:
            s.vl(4, hy + 1, hy + 7, hair)
            s.vl(11, hy + 1, hy + 7, dark(hair))
            s.vl(5, hy + 2, hy + 6, hair)
            s.vl(10, hy + 2, hy + 6, dark(hair))
        elif d == UP:
            s.rect(4, hy + 1, 11, hy + 7, hair)
            s.vl(11, hy + 1, hy + 7, dark(hair))
            s.hl(6, 9, hy + 2, hl_)
        elif d == LEFT:
            s.rect(8, hy + 1, 11, hy + 7, hair)
            s.vl(11, hy + 2, hy + 7, dark(hair))
        else:
            s.rect(4, hy + 1, 7, hy + 7, hair)
            s.vl(4, hy + 2, hy + 7, dark(hair))
    if style == "mohawk":
        s.hl(5, 10, hy, S1)  # shaved scalp
        crest_end = hy + (4 if d == UP else 1)
        s.vl(7, hy - 2, crest_end, hair)
        s.vl(8, hy - 2, crest_end, dark(hair))
        s.p(7, hy - 2, hl_)
        s.p(7, hy - 1, hl_)
    if style == "bun":
        s.rect(7, hy - 3, 8, hy - 2, hair)
        s.p(7, hy - 3, hl_)
    if style == "cap":
        cc = spec.get("cap", P2)
        s.rect(5, hy - 1, 10, hy, cc)
        s.hl(6, 9, hy - 2, cc)
        s.p(6, hy - 1, light(cc))
        if d == DOWN:
            s.hl(4, 11, hy + 1, dark(cc))
        elif d == LEFT:
            s.hl(3, 6, hy + 1, dark(cc))
        elif d == RIGHT:
            s.hl(9, 12, hy + 1, dark(cc))


# ---- Player courier --------------------------------------------------------


def player_extra(s, d, f, hy, ty, lt):
    # visor across the eyes (cyan glow)
    if d == DOWN:
        s.hl(5, 10, hy + 3, C2)
        s.p(6, hy + 3, C3)
        s.p(4, hy + 3, G4)
        s.p(11, hy + 3, G4)
    elif d == LEFT:
        s.hl(4, 7, hy + 3, C2)
        s.p(4, hy + 3, C3)
        s.p(9, hy + 3, G4)
    elif d == RIGHT:
        s.hl(8, 11, hy + 3, C2)
        s.p(11, hy + 3, C3)
        s.p(6, hy + 3, G4)
    # courier bag strap / backpack
    if d == DOWN:
        s.line(5, ty, 10, ty + 3, G2)
        s.p(10, ty + 3, C2)
    elif d == UP:
        s.rect(5, ty, 10, ty + 3, G4)
        s.hl(5, 10, ty, W)
        s.vl(10, ty, ty + 3, G3)
        s.hl(6, 9, ty + 2, G3)
        s.p(7, ty + 1, C2)
    elif d == LEFT:
        s.rect(9, ty, 11, ty + 3, G4)
        s.vl(11, ty, ty + 3, G3)
        s.p(10, ty + 1, C2)
    else:
        s.rect(4, ty, 6, ty + 3, G4)
        s.vl(4, ty, ty + 3, W)
        s.p(5, ty + 1, C2)
    # collar
    if d in (DOWN, LEFT, RIGHT):
        s.hl(6 if d != RIGHT else 6, 9, ty, W)


PLAYER = dict(top=G4, legs=G3, boots=N2, hair=N2, hair_style="short",
              skin=S2, extra=player_extra, gloves=N3, belt=None, zip=True,
              arm=G3)


def make_player():
    cells = {}
    for d in range(4):
        for f in range(4):
            if d == RIGHT:
                spr = humanoid(PLAYER, LEFT, f).mirrored()
            else:
                spr = humanoid(PLAYER, d, f)
            cells[(f, d)] = spr
    return sheet(4, 4, 16, 16, cells)


# --------------------------------------------------------------------------
# ENEMIES (16x16, 4 frames x 6 rows)
# --------------------------------------------------------------------------


def enemy_drone(f):
    s = Spr(16, 16)
    bob = [0, -1, 0, 1][f]
    # ground shadow
    sh = Spr(16, 16)
    sh.ellipse(8, 14.5, 3 - (1 if bob < 0 else 0), 0.8, N1)
    s.blit(sh, 0, 0)
    body = Spr(16, 16)
    cy = 6 + bob
    # rotor arms
    body.hl(1, 14, cy - 3, G1)
    # rotors (blur alternates)
    if f % 2 == 0:
        body.hl(0, 4, cy - 4, G4)
        body.hl(11, 15, cy - 4, G4)
    else:
        body.hl(1, 3, cy - 4, G3)
        body.hl(12, 14, cy - 4, G3)
        body.p(0, cy - 5, G3)
        body.p(15, cy - 5, G3)
    body.vl(2, cy - 4, cy - 2, G2)
    body.vl(13, cy - 4, cy - 2, G2)
    # hull
    body.ellipse(8, cy + 0.5, 5, 4, G2)
    body.ellipse(7.5, cy - 0.5, 3.5, 2.5, G3)
    body.p(6, cy - 2, G4)
    body.hl(4, 11, cy + 3, G1)
    # eye
    body.rect(6, cy, 9, cy + 1, K0)
    body.rect(7, cy, 8, cy + 1, P2)
    body.p(7, cy, P3)
    # antenna + light
    body.vl(8, cy - 6, cy - 4, G1)
    body.p(8, cy - 6, P2 if f < 2 else P1)
    body.outline()
    s.blit(body, 0, 0)
    return s


def enemy_thug(f):
    def extra(s, d, ff, hy, ty, lt):
        # pipe weapon swinging overhead over the 4 frames
        ang = [(12, ty + 3, 14, ty - 3), (12, ty + 1, 15, ty - 2),
               (12, ty + 2, 15, ty + 3), (12, ty + 3, 14, ty + 6)][ff]
        x0, y0, x1, y1 = ang
        s.line(x0, y0, x1, y1, G3)
        s.p(x1, y1, R2)
        # vest studs / tattoo
        s.p(5, ty + 1, A2)
        s.p(10, ty + 1, A2)
        # scowl + scar
        s.hl(7, 8, hy + 4, R1)
        s.p(9, hy + 2, P1)
        s.hl(5, 10, hy + 3, K0)
        s.p(6, hy + 3, P2)
        s.p(9, hy + 3, P2)
    spec = dict(top=R2, legs=N2, boots=K0, hair=P2, hair_style="mohawk",
                skin=S1, extra=extra, arm=S1, belt=K0, zip=False)
    spr = Spr(16, 16)
    base = humanoid(dict(spec, idle=False), DOWN, f)
    spr.blit(base, 0, 0)
    return spr


def enemy_turret(f):
    s = Spr(16, 16)
    # tripod base
    s.line(2, 14, 5, 10, G1)
    s.line(13, 14, 10, 10, G1)
    s.rect(5, 10, 10, 13, G1)
    s.hl(5, 10, 10, G2)
    s.p(2, 14, A2)
    s.p(13, 14, A2)
    s.hl(6, 9, 12, A2)
    s.p(7, 12, K0)
    # rotating head: sways one pixel left / right
    aim = [0, 1, 0, -1][f]
    hx = 3 + aim
    s.rect(hx, 2, hx + 9, 8, G2)
    s.hl(hx + 1, hx + 8, 1, G3)
    s.rect(hx + 1, 2, hx + 8, 3, G3)
    s.hl(hx + 2, hx + 7, 2, G4)
    s.vl(hx + 9, 2, 8, G1)
    s.hl(hx, hx + 9, 8, G1)
    # sensor eye
    s.rect(hx + 3, 4, hx + 6, 5, K0)
    s.hl(hx + 4, hx + 5, 4, P2 if f != 2 else P3)
    s.hl(hx + 4, hx + 5, 5, P1)
    # side armour plates
    s.vl(hx, 3, 7, G3)
    # twin barrels pointing at the viewer
    for bx in (hx + 2, hx + 7):
        s.vl(bx, 8, 11 if f != 2 else 10, N2)
        s.p(bx, 8, G1)
    s.outline()
    if f == 2:
        for bx in (hx + 2, hx + 7):
            s.p(bx, 11, W)
            s.p(bx, 12, A3)
            s.p(bx - 1, 12, A2)
            s.p(bx + 1, 12, A2)
            s.p(bx, 13, A2)
    return s


def enemy_android(f):
    def head(s, d, ff, hy):
        s.rect(5, hy, 10, hy + 5, G4)
        s.vl(10, hy + 1, hy + 5, G3)
        s.hl(5, 10, hy + 5, G3)
        s.hl(5, 10, hy, W)
        # cracked half: exposed circuitry
        s.rect(8, hy + 1, 10, hy + 3, N2)
        s.p(9, hy + 2, C2)
        s.p(6, hy + 3, P2)  # red/pink eye
        s.p(9, hy + 3, P2 if ff % 2 else P3)
        s.hl(6, 9, hy + 5, G2)

    def extra(s, d, ff, hy, ty, lt):
        # exposed ribs
        s.hl(5, 9, ty + 1, G2)
        s.p(8, ty + 2, P2)
        s.p(6, ty + 2, C1)
        # trailing torn cable
        s.vl(12, ty + 3, ty + 5, C2 if ff % 2 else P2)

    spec = dict(top=G3, legs=G2, boots=N2, skin=G4, head_fn=head,
                extra=extra, arm=G4, zip=False)
    base = humanoid(spec, DOWN, f)
    # glitch: displace a band of rows each frame
    out = Spr(16, 16)
    out.blit(base, 0, 0)
    band = [(4, 1), (9, -1), (6, 2), (11, -1)][f]
    y0, dx = band
    for y in range(y0, y0 + 2):
        row = [base.g(x, y) for x in range(16)]
        for x in range(16):
            out.p(x, y, CLEAR)
        for x in range(16):
            if row[x][3]:
                out.p(x + dx, y, row[x])
        # chromatic fringe
        xs = [x for x in range(16) if row[x][3]]
        if xs:
            out.p(min(xs) + dx - 1, y, C2)
            out.p(max(xs) + dx + 1, y, P2)
    return out


RAT = [".hhhe.",
       "bbbbbn",
       "t.f.f."]


def rat(s, x, y, flip, f):
    cmap = {"b": G2, "h": G3, "e": P3, "n": P2, "t": P3, "f": G1}
    for ry, row in enumerate(RAT):
        for rx, ch in enumerate(row):
            if ch == ".":
                continue
            xx = x + (5 - rx if flip else rx)
            s.p(xx, y + ry, cmap[ch])
    # tail curl
    tx = x + (6 if flip else -1)
    s.p(tx, y + 2 + f % 2, P3)


def enemy_ratswarm(f):
    s = Spr(16, 16)
    # central mutant mass
    cx = 8 + [0, 1, 0, -1][f]
    s.ellipse(cx, 8, 4.5, 3.5, R2)
    s.ellipse(cx - 1, 7, 2.5, 2, R3)
    # toxic pustules
    s.p(cx + 2, 8, V3)
    s.p(cx - 2, 9, V3)
    s.p(cx + 1, 10, V2)
    # multiple eyes
    s.p(cx - 2, 7, P2)
    s.p(cx, 6, P2)
    s.p(cx + 2, 6, P2)
    # teeth
    s.hl(cx - 1, cx + 1, 10, W)
    s.p(cx, 10, R1)
    pos = [((1, 1), (9, 12), (9, 2)), ((2, 1), (8, 12), (8, 2)),
           ((1, 2), (9, 11), (9, 1)), ((1, 1), (9, 12), (8, 1))][f]
    rat(s, pos[0][0], pos[0][1], False, f)
    rat(s, pos[1][0], pos[1][1], False, f + 1)
    rat(s, pos[2][0], pos[2][1], True, f)
    # mutant ears + tail on the big mass
    s.p(cx - 3, 4, P3)
    s.p(cx + 3, 4, P3)
    s.line(cx - 4, 11, cx - 6, 13, S1)
    s.p(cx - 7, 13 - f % 2, S1)
    s.outline()
    # toxic drip
    s.p(cx - 3, 13 + f % 2, V3)
    return s


def enemy_riot_mech(f):
    s = Spr(16, 16)
    stomp = [0, 1, 0, 1][f]
    lstep = [0, -1, 0, 0][f]
    rstep = [0, 0, 0, -1][f]
    # thick legs with knee pads and wide feet
    for x0, st in ((4, lstep), (9, rstep)):
        s.rect(x0, 9 + st, x0 + 2, 13 + st, G1)
        s.vl(x0, 9 + st, 13 + st, G2)
        s.p(x0 + 1, 11 + st, A2)
        s.hl(x0 - 1, x0 + 3, 14 + st, N3)
    y = 1 + stomp
    # hull
    s.rect(3, y + 1, 12, y + 8, G2)
    s.hl(4, 11, y, G3)
    s.hl(3, 12, y + 1, G3)
    s.vl(3, y + 1, y + 8, G3)
    s.vl(12, y + 1, y + 8, G1)
    s.hl(3, 12, y + 8, G1)
    # domed cockpit with amber visor
    s.rect(5, y + 2, 10, y + 4, K0)
    s.hl(6, 9, y + 3, A2)
    s.p(6, y + 3, A3)
    # hazard chest band
    for x in range(4, 12):
        s.p(x, y + 6, A2 if (x // 2) % 2 == 0 else K0)
    s.p(13, y + 1, P2 if f % 2 else P1)
    # riot shield (left)
    s.rect(0, y + 3, 2, y + 11, G3)
    s.vl(0, y + 3, y + 11, G4)
    s.vl(2, y + 3, y + 11, G2)
    s.vl(1, y + 5, y + 8, C1)
    s.p(1, y + 5, C2)
    # gun arm (right)
    s.rect(13, y + 3, 14, y + 8, G1)
    s.vl(13, y + 3, y + 8, G2)
    s.vl(14, y + 9, y + 10, N2)
    s.outline()
    if f == 3:
        s.p(14, y + 11, A3)
        s.p(14, y + 12, A2)
    return s


def make_enemies():
    rows = [enemy_drone, enemy_thug, enemy_turret, enemy_android,
            enemy_ratswarm, enemy_riot_mech]
    cells = {}
    for r, fn in enumerate(rows):
        for f in range(4):
            cells[(f, r)] = fn(f)
    return sheet(4, 6, 16, 16, cells)


# --------------------------------------------------------------------------
# BOSSES (32x32, 4 frames x 3 rows)
# --------------------------------------------------------------------------


def boss_warden(f):
    s = Spr(32, 32)
    bob = [0, 1, 0, 1][f]
    ls = [0, -1, 0, 0][f]
    rs = [0, 0, 0, -1][f]
    # legs (reverse-joint pistons)
    for x0, st in ((7, ls), (19, rs)):
        s.rect(x0, 21 + st, x0 + 5, 28 + st, G1)
        s.vl(x0, 21 + st, 28 + st, G2)
        s.rect(x0 - 1, 28 + st, x0 + 6, 30 + st, N3)
        s.hl(x0 - 1, x0 + 6, 28 + st, G2)
        s.rect(x0 + 2, 23 + st, x0 + 3, 26 + st, A1)
    y = 4 + bob
    # torso
    s.rect(6, y + 4, 25, y + 17, G2)
    s.rect(8, y + 2, 23, y + 4, G3)
    s.hl(8, 23, y + 2, G4)
    s.vl(6, y + 4, y + 17, G3)
    s.vl(25, y + 4, y + 17, G1)
    s.hl(6, 25, y + 17, G1)
    # armour plates seams
    s.hl(7, 24, y + 12, G1)
    s.vl(15, y + 12, y + 16, G1)
    s.vl(16, y + 12, y + 16, G3)
    # hazard chevrons
    for x in range(8, 24):
        s.p(x, y + 14, A2 if (x // 2) % 2 == 0 else K0)
    # head / sensor slit
    s.rect(11, y, 20, y + 6, G1)
    s.hl(11, 20, y, G3)
    s.rect(12, y + 2, 19, y + 4, K0)
    sweep = [13, 15, 17, 15][f]
    s.hl(12, 19, y + 3, A1)
    s.hl(sweep, sweep + 2, y + 3, A2)
    s.p(sweep + 1, y + 3, A3)
    # reactor core
    s.ellipse(16, y + 9.5, 2.5, 2.5, K0)
    s.ellipse(16, y + 9.5, 1.6, 1.6, P2 if f % 2 == 0 else P1)
    s.p(15, y + 8, P3)
    # shoulders
    for x0 in (1, 24):
        s.rect(x0, y + 3, x0 + 6, y + 9, G3)
        s.hl(x0, x0 + 6, y + 3, G4)
        s.hl(x0, x0 + 6, y + 9, G1)
        s.vl(x0 + 6 if x0 == 24 else x0, y + 3, y + 9, G1 if x0 == 24 else G4)
        s.p(x0 + 3, y + 5, A2)
    # left arm: shield claw; right arm: cannon
    s.rect(1, y + 10, 5, y + 19, G2)
    s.vl(1, y + 10, y + 19, G3)
    s.hl(0, 5, y + 20, G1)
    s.rect(26, y + 10, 30, y + 19, N3)
    s.rect(27, y + 10, 29, y + 21, G1)
    s.hl(27, 29, y + 10, G2)
    s.rect(27, y + 20, 29, y + 21, K0)
    s.outline()
    if f == 2:
        s.ellipse(28.5, y + 24, 2.5, 2.5, A2)
        s.ellipse(28.5, y + 23.5, 1.2, 1.2, A3)
    return s


def boss_hydra(f):
    s = Spr(32, 32)
    # water surface ripples
    sway = [0, 1, 2, 1][f]
    # neck: segmented curve rising from water
    segs = []
    for i in range(8):
        t = i / 7.0
        x = 10 + sway * t + 8 * t * (1 - t) * 1.6 - 0 * t
        x = 9 + (sway + 4) * t - 6 * (t ** 2) * (1 if f % 2 else 0.6) + 6 * t
        yy = 27 - 18 * t
        segs.append((x, yy, 3.6 - 1.0 * t))
    for i, (x, yy, r) in enumerate(segs):
        s.ellipse(x, yy, r, r * 0.9, G1)
        s.ellipse(x - 0.6, yy - 0.6, r - 1.2, r * 0.9 - 1.2, G2)
        if i % 2 == 0:
            s.p(int(x), int(yy), R2)
    for i, (x, yy, r) in enumerate(segs[1:-1]):
        s.p(int(x + r - 1), int(yy), C2 if i % 2 == f % 2 else C1)
    # head
    hx, hy = segs[-1][0], segs[-1][1]
    hx = int(hx)
    hy = int(hy) - 3
    s.rect(hx - 5, hy, hx + 6, hy + 5, G2)
    s.rect(hx - 4, hy - 1, hx + 4, hy, G3)
    s.hl(hx - 4, hx + 4, hy - 1, G4)
    s.rect(hx + 2, hy + 3, hx + 8, hy + 6, G1)  # jaw
    s.hl(hx + 3, hx + 8, hy + 3, K0)
    for x in range(hx + 3, hx + 9, 2):
        s.p(x, hy + 4, W)
    jaw_open = f in (1, 2)
    if jaw_open:
        s.hl(hx + 2, hx + 8, hy + 4, P1)
        s.hl(hx + 3, hx + 8, hy + 5, G1)
        s.p(hx + 4, hy + 4, P2)
    # eyes
    s.p(hx - 1, hy + 1, P2)
    s.p(hx + 1, hy + 1, P2)
    s.p(hx, hy + 1, P3)
    # fins / spines
    for i in range(3):
        s.p(hx - 4 + i * 2, hy - 2, R3)
        s.p(hx - 4 + i * 2, hy - 3, R2)
    # side cable tentacles
    s.line(4, 26, 2, 20 + f % 2, R2)
    s.line(26, 27, 29, 22 - f % 2, R2)
    s.p(2, 19 + f % 2, P2)
    s.p(29, 21 - f % 2, P2)
    s.outline()
    # water band (in front of neck base)
    for x in range(1, 31):
        s.p(x, 28, T2)
        s.p(x, 29, T1)
    for x in range(3 + f, 30, 5):
        s.p(x, 28, C2)
        s.p(x + 1, 28, C1)
    s.hl(5, 14, 30, T1)
    s.hl(18, 27, 30, T1)
    for x in range(1, 31):
        s.p(x, 27, s.g(x, 27) if s.g(x, 27)[3] else CLEAR)
    return s


def boss_mother(f):
    s = Spr(32, 32)
    pulse = [0, 1, 2, 1][f]
    bob = [0, -1, 0, 1][f]
    cy = 14 + bob
    # hanging cables
    for x, ln, c in ((8, 6, R2), (12, 9, G1), (20, 8, G1), (24, 5, R2)):
        s.line(x, cy + 6, x - 1 + (f % 2), cy + 6 + ln, c)
        s.p(x - 1 + (f % 2), cy + 6 + ln, C2 if c == G1 else P2)
    # outer ring segments
    s.ring(16, cy, 13.5, 11.5, G1, 0.9)
    s.ring(16, cy, 13.5, 12.8, G2, 0.9)
    # gaps in ring (rotating)
    for k in range(4):
        gx = [(16, cy - 13), (29, cy), (16, cy + 12), (3, cy)][(k + f) % 4]
        if k % 2 == 0:
            s.rect(gx[0] - 1, gx[1] - 1, gx[0] + 1, gx[1] + 1, CLEAR)
    # glowing nodes on ring
    for i, (nx, ny) in enumerate(((7, cy - 9), (25, cy - 9), (7, cy + 9), (25, cy + 9))):
        s.rect(nx - 1, ny - 1, nx, ny, P2 if (i + f) % 2 else C2)
    # sclera / housing
    s.ellipse(16, cy, 9.5, 8.5, G3)
    s.ellipse(15.5, cy - 0.5, 8.5, 7.5, G4)
    s.ellipse(16, cy, 9.5, 8.5, None) if False else None
    # iris
    s.ellipse(16, cy, 6 + pulse * 0.3, 6 + pulse * 0.3, C1)
    s.ellipse(16, cy, 4.8, 4.8, C2)
    s.ring(16, cy, 3.8, 3.0, C1)
    # pupil
    s.ellipse(16, cy, 2.2 + (1 if f == 2 else 0), 2.2 + (1 if f == 2 else 0), K0)
    s.ellipse(16, cy, 1.1, 1.1, P2)
    s.p(13, cy - 3, W)
    s.p(14, cy - 3, C3)
    s.p(13, cy - 2, C3)
    # lid shading
    for x in range(8, 25):
        for y in range(cy - 9, cy - 5):
            if s.g(x, y) == G4:
                s.p(x, y, G3)
    s.outline()
    return s


def make_bosses():
    cells = {}
    for r, fn in enumerate((boss_warden, boss_hydra, boss_mother)):
        for f in range(4):
            cells[(f, r)] = fn(f)
    return sheet(4, 3, 32, 32, cells)


# --------------------------------------------------------------------------
# NPCS (16x16, 2 idle frames x 8 rows)
# --------------------------------------------------------------------------


def npc_mechanic(f):
    def extra(s, d, ff, hy, ty, lt):
        # beard + goggles on forehead
        s.rect(6, hy + 4, 9, hy + 6, G4)
        s.hl(6, 9, hy + 4, G3)
        s.p(7, hy + 5, S1)
        s.hl(5, 10, hy + 1, A2)
        s.p(6, hy + 1, A3)
        s.p(9, hy + 1, A3)
        # overall straps
        s.vl(5, ty, ty + 2, R3)
        s.vl(10, ty, ty + 2, R2)
        s.p(7, ty + 2, R2)  # grease stain
        # wrench
        s.vl(13, ty + 1, ty + 4, G3)
        s.hl(12, 14, ty + 1, G3)
        s.p(13, ty, G3 if ff else G4)
    spec = dict(top=N3, legs=N2, boots=K0, hair=G4, hair_style="short",
                skin=S2, extra=extra, idle=True, arm=N3, zip=False, belt=A1)
    return humanoid(spec, DOWN, f)


def npc_kid(f):
    def extra(s, d, ff, hy, ty, lt):
        # hoodie pocket and big sneakers
        s.hl(6, 9, ty + 2, C1)
        s.hl(4, 6, 14, W)
        s.hl(9, 11, 14, W)
        # bubblegum
        if ff:
            s.rect(8, hy + 4, 9, hy + 5, P3)
    spec = dict(top=C2, legs=N2, boots=W, hair=K0, hair_style="cap",
                cap=P2, skin=S2, extra=extra, idle=True, head_top=4,
                torso_h=3, arm=C2, zip=False)
    return humanoid(spec, DOWN, f)


def npc_hacker(f):
    def extra(s, d, ff, hy, ty, lt):
        # goggles
        s.hl(5, 10, hy + 3, K0)
        s.p(6, hy + 3, C2)
        s.p(9, hy + 3, C2)
        # side-shaved: one side pink long hair
        s.vl(10, hy + 2, hy + 5, S2)
        # laptop glow in hands
        s.rect(5, ty + 2, 10, ty + 3, G1)
        s.hl(5, 10, ty + 2, C2 if ff else C1)
        s.p(7, ty + 2, C3)
    spec = dict(top=N3, legs=K0, boots=P1, hair=P2, hair_style="long",
                skin=S2, extra=extra, idle=True, arm=N3, zip=False)
    return humanoid(spec, DOWN, f)


def npc_officer(f):
    def extra(s, d, ff, hy, ty, lt):
        # peaked cap & visor shades
        s.rect(5, hy - 1, 10, hy + 1, N1)
        s.hl(4, 11, hy + 2, K0)
        s.p(7, hy, A2)
        s.p(8, hy, A2)
        s.hl(6, 9, hy + 3, K0)
        s.p(6, hy + 3, P2 if ff else P1)
        # gold trim & badge
        s.vl(7, ty, lt - 1, A2)
        s.p(5, ty + 1, A3)
        s.hl(4, 11, ty, A1)
    spec = dict(top=N2, legs=N1, boots=K0, hair=None, hair_style="bald",
                skin=S2, extra=extra, idle=True, arm=N2, zip=False, belt=K0)
    return humanoid(spec, DOWN, f)


def npc_vendor_bot(f):
    s = Spr(16, 16)
    bob = f
    # wheel base
    s.rect(4, 12, 11, 14, G1)
    s.hl(4, 11, 12, G2)
    s.p(5, 14, K0)
    s.p(10, 14, K0)
    # body w/ apron
    s.rect(3, 7 + bob, 12, 12, A2)
    s.vl(3, 7 + bob, 12, A3)
    s.vl(12, 7 + bob, 12, A1)
    s.rect(5, 9 + bob, 10, 12, W)
    s.vl(10, 9 + bob, 12, G4)
    s.p(7, 10 + bob, P2)
    # screen head
    s.rect(4, 1 + bob, 11, 6 + bob, G2)
    s.hl(4, 11, 1 + bob, G3)
    s.rect(5, 2 + bob, 10, 5 + bob, K0)
    # smiling face on screen
    s.p(6, 3 + bob, C2)
    s.p(9, 3 + bob, C2)
    s.hl(6, 9, 5 + bob, C2) if f == 0 else s.hl(7, 8, 5 + bob, C2)
    s.p(6, 4 + bob, C1) if f == 0 else None
    # antenna
    s.vl(11, bob - 1, 1 + bob, G1)
    s.p(11, bob - 1 if bob > 0 else 0, P2)
    # arms holding bowl
    s.rect(1, 8 + bob, 2, 10 + bob, G2)
    s.rect(13, 8 + bob, 14, 10 + bob, G2)
    s.outline()
    # steam
    s.p(1, 6 + bob - f, G4)
    s.p(2, 5 - f, W)
    return s


def npc_monk(f):
    def head(s, d, ff, hy):
        s.rect(5, hy, 10, hy + 5, S2)
        s.vl(10, hy + 1, hy + 5, S1)
        s.hl(5, 10, hy + 5, S1)
        s.p(6, hy, W)
        # closed eyes
        s.hl(6, 6, hy + 3, S1)
        s.hl(9, 9, hy + 3, S1)
        # VR band
        s.hl(5, 10, hy + 2, N2)
        s.hl(6, 9, hy + 2, C1 if ff else C2)

    def extra(s, d, ff, hy, ty, lt):
        # robe sash
        s.line(4, ty, 10, lt - 1, R2)
        s.line(5, ty, 11, lt - 1, R2)
        # robe flows over legs
        s.rect(4, lt, 11, 14, A2)
        s.vl(11, lt, 14, A1)
        s.vl(4, lt, 14, A3)
        s.hl(4, 11, 14, R2)
        # halo
        hy2 = hy - 3 - (1 if ff else 0)
        s.hl(5, 10, hy2, C2)
        s.p(4, hy2 + 1, C2)
        s.p(11, hy2 + 1, C2)
        s.hl(5, 10, hy2 + 2, C1)
        s.p(6, hy2, C3)

    spec = dict(top=A2, legs=A1, boots=R1, skin=S2, head_fn=head,
                extra=extra, idle=True, arm=A1, zip=False, head_top=3,
                torso_h=3)
    return humanoid(spec, DOWN, f)


def npc_medic(f):
    def extra(s, d, ff, hy, ty, lt):
        # mask & cross
        s.hl(6, 9, hy + 4, W)
        s.rect(6, ty + 1, 8, ty + 3, W)
        s.vl(7, ty + 1, ty + 3, P2)
        s.hl(6, 8, ty + 2, P2)
        # coat tails
        s.rect(4, lt, 5, lt + 1, W)
        s.rect(10, lt, 11, lt + 1, G3)
        # med scanner light
        s.p(12, ty + 3, C2 if ff else C3)
    spec = dict(top=W, legs=C1, boots=N2, hair=A2, hair_style="bun",
                skin=S1, extra=extra, idle=True, arm=G4, zip=False,
                head_top=3, torso_h=3)
    return humanoid(spec, DOWN, f)


def npc_informant(f):
    def head(s, d, ff, hy):
        # hood with shadowed face
        s.rect(4, hy - 1, 11, hy + 6, V1)
        s.hl(5, 10, hy - 2, V1)
        s.vl(4, hy, hy + 6, V2)
        s.hl(5, 9, hy - 1, V2)
        s.rect(6, hy + 1, 9, hy + 5, K0)
        s.p(6, hy + 3, A2)
        s.p(9, hy + 3, A2 if ff == 0 else A1)
        # cigarette
        s.hl(9, 11, hy + 5, W)
        s.p(12, hy + 5, P2 if ff else A2)

    def extra(s, d, ff, hy, ty, lt):
        # long coat over legs
        s.rect(4, lt, 11, 13, V1)
        s.vl(4, lt, 13, V2)
        s.vl(7, lt, 13, K0)
        s.p(12, hy + 4 - ff, G3)  # smoke

    spec = dict(top=V1, legs=N1, boots=K0, skin=S1, head_fn=head,
                extra=extra, idle=True, arm=V1, zip=False)
    return humanoid(spec, DOWN, f)


NPC_FUNCS = [npc_mechanic, npc_kid, npc_hacker, npc_officer, npc_vendor_bot,
             npc_monk, npc_medic, npc_informant]


def make_npcs():
    cells = {}
    for r, fn in enumerate(NPC_FUNCS):
        for f in range(2):
            cells[(f, r)] = fn(f)
    return sheet(2, 8, 16, 16, cells)


# --------------------------------------------------------------------------
# ITEMS (16x16 icons)
# --------------------------------------------------------------------------


def item_medkit():
    s = Spr(16, 16)
    s.rect(2, 5, 13, 13, W)
    s.rect(6, 3, 9, 4, G3)
    s.hl(2, 13, 13, G3)
    s.vl(13, 5, 13, G3)
    s.rect(7, 6, 8, 11, P2)
    s.rect(5, 8, 10, 9, P2)
    s.p(7, 6, P3)
    s.hl(2, 13, 5, G4)
    return s


def item_cell():
    s = Spr(16, 16)
    s.rect(5, 3, 10, 14, G1)
    s.rect(6, 4, 9, 13, C1)
    s.rect(6, 7, 9, 13, C2)
    s.vl(6, 7, 13, C3)
    s.rect(6, 1, 9, 2, G3)
    s.hl(5, 10, 5, G2)
    s.hl(5, 10, 10, G2)
    return s


def item_credit():
    s = Spr(16, 16)
    s.rect(2, 4, 13, 11, A2)
    s.hl(2, 13, 4, A3)
    s.vl(2, 4, 11, A3)
    s.hl(2, 13, 11, A1)
    s.vl(13, 4, 11, A1)
    s.rect(4, 6, 6, 8, A1)  # chip contact
    s.p(5, 7, A3)
    s.hl(8, 12, 6, A1)
    s.hl(8, 11, 8, A1)
    s.hl(4, 7, 10, A1)
    return s


def item_shard():
    s = Spr(16, 16)
    pts = [(8, 1), (12, 6), (9, 14), (4, 8)]
    for y in range(16):
        for x in range(16):
            # inside quad via half-planes (convex)
            ins = True
            for i in range(4):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % 4]
                if (x1 - x0) * (y - y0) - (y1 - y0) * (x - x0) < 0:
                    ins = False
            if ins:
                s.p(x, y, C2)
    s.line(8, 2, 6, 8, C3)
    s.line(9, 13, 11, 7, C1)
    s.line(5, 8, 9, 13, C1)
    s.p(8, 6, W)
    s.p(9, 9, P2)
    return s


def item_keycard():
    s = Spr(16, 16)
    s.rect(2, 3, 13, 12, P2)
    s.hl(2, 13, 3, P3)
    s.vl(2, 3, 12, P3)
    s.hl(2, 13, 12, P1)
    s.vl(13, 3, 12, P1)
    s.hl(2, 13, 6, K0)
    s.rect(4, 8, 6, 10, W)
    s.hl(8, 11, 8, P1)
    s.hl(8, 10, 10, P1)
    s.rect(10, 4, 11, 4, W)  # hole
    return s


def item_baton():
    s = Spr(16, 16)
    s.line(3, 13, 11, 5, G1)
    s.line(4, 13, 12, 5, G2)
    s.line(3, 12, 11, 4, G3)
    s.rect(2, 12, 4, 14, N2)
    s.line(10, 4, 13, 1, C2)
    s.line(11, 5, 14, 2, C1)
    s.p(14, 1, C3)
    s.p(12, 0, C2)
    s.p(15, 3, C2)
    return s


def item_pistol():
    s = Spr(16, 16)
    s.rect(2, 5, 13, 8, G2)
    s.hl(2, 13, 5, G3)
    s.hl(2, 13, 8, G1)
    s.rect(3, 6, 10, 6, C1)
    s.hl(4, 9, 6, C2)
    s.rect(4, 9, 7, 13, N3)
    s.vl(4, 9, 13, G1)
    s.hl(8, 9, 10, G1)
    s.p(14, 6, C2)
    s.p(13, 7, K0)
    return s


def item_rail():
    s = Spr(16, 16)
    s.line(1, 13, 14, 2, G1)
    s.line(1, 12, 14, 1, G3)
    s.line(2, 13, 15, 2, G2)
    s.line(4, 11, 11, 5, P2)
    s.rect(1, 11, 4, 14, N2)
    s.rect(6, 9, 7, 12, N3)
    s.p(14, 1, P3)
    s.p(9, 6, P3)
    return s


def item_vest():
    s = Spr(16, 16)
    s.rect(3, 3, 12, 14, N3)
    s.rect(6, 1, 9, 3, CLEAR)
    s.rect(3, 1, 5, 3, N3)
    s.rect(10, 1, 12, 3, N3)
    s.rect(6, 4, 9, 6, CLEAR)
    s.vl(3, 1, 14, G3)
    s.vl(12, 1, 14, N2)
    s.hl(3, 12, 14, N2)
    s.rect(4, 8, 11, 12, G2)
    s.hl(4, 11, 8, G3)
    s.hl(4, 11, 10, A2)
    s.p(7, 11, C2)
    return s


def item_emp():
    s = Spr(16, 16)
    s.ellipse(8, 9, 5, 5, G1)
    s.ellipse(7.5, 8.5, 3.5, 3.5, G2)
    s.p(6, 6, G4)
    s.hl(3, 12, 9, C2)
    s.p(8, 9, C3)
    s.rect(6, 2, 9, 3, G3)
    s.p(10, 1, A2)
    s.line(10, 2, 12, 1, G3)
    return s


def item_implant():
    s = Spr(16, 16)
    s.rect(4, 4, 11, 11, V1)
    s.rect(5, 5, 10, 10, N2)
    s.rect(6, 6, 9, 9, P2)
    s.p(6, 6, P3)
    for i in range(5, 11, 2):
        s.vl(i, 1, 3, A2)
        s.vl(i, 12, 14, A2)
        s.hl(1, 3, i, A2)
        s.hl(12, 14, i, A2)
    return s


def item_noodles():
    s = Spr(16, 16)
    s.ellipse(8, 9, 6.5, 2.5, A3)
    s.ellipse(8, 9, 5.5, 1.5, A2)
    s.rect(2, 9, 13, 11, P2)
    s.ellipse(8, 11, 6, 3, P2)
    s.hl(3, 12, 10, P3)
    s.p(4, 8, V3)
    s.p(10, 9, W)
    s.line(9, 7, 14, 1, R3)
    s.line(11, 8, 15, 3, R3)
    s.p(5, 5, G4)
    s.p(6, 4, G4)
    s.p(5, 3, W)
    return s


def item_scrap():
    s = Spr(16, 16)
    s.rect(2, 8, 9, 12, G2)
    s.hl(2, 9, 8, G3)
    s.rect(7, 4, 13, 9, R2)
    s.hl(7, 13, 4, R3)
    s.vl(13, 4, 9, R1)
    s.line(3, 13, 12, 13, G1)
    s.p(4, 10, K0)
    s.p(10, 6, K0)
    s.line(11, 10, 14, 13, G3)
    return s


def item_drive():
    s = Spr(16, 16)
    s.rect(3, 2, 12, 13, N2)
    s.hl(3, 12, 2, N3)
    s.vl(3, 2, 13, N3)
    s.hl(3, 12, 13, N1)
    # lock symbol
    s.rect(6, 7, 9, 10, A2)
    s.hl(6, 9, 7, A3)
    s.rect(6, 4, 9, 6, A1)
    s.rect(7, 5, 8, 6, N2)
    s.p(7, 9, K0)
    s.hl(5, 10, 12, P2)
    return s


def item_drone_part():
    s = Spr(16, 16)
    s.ellipse(8, 8, 5.5, 5.5, G2)
    s.ellipse(8, 8, 3, 3, N2)
    s.ellipse(7.5, 7.5, 1.5, 1.5, P2)
    s.ring(8, 8, 5.5, 4.6, G3)
    s.line(2, 2, 5, 5, G3)
    s.line(13, 13, 11, 11, G1)
    s.hl(0, 4, 1, G4)
    s.p(7, 7, P3)
    return s


def item_memcore():
    s = Spr(16, 16)
    s.rect(5, 1, 10, 14, G2)
    s.vl(5, 1, 14, G3)
    s.vl(10, 1, 14, G1)
    s.rect(6, 3, 9, 12, K0)
    s.rect(6, 4, 9, 11, P1)
    s.rect(7, 5, 8, 10, P2)
    s.p(7, 5, P3)
    s.p(7, 8, C2)
    s.hl(4, 11, 1, G4)
    s.hl(4, 11, 14, G1)
    return s


ITEM_FUNCS = [item_medkit, item_cell, item_credit, item_shard, item_keycard,
              item_baton, item_pistol, item_rail, item_vest, item_emp,
              item_implant, item_noodles, item_scrap, item_drive,
              item_drone_part, item_memcore]


def make_items():
    cells = {}
    for i, fn in enumerate(ITEM_FUNCS):
        spr = fn()
        spr.outline()
        cells[(i % 8, i // 8)] = spr
    return sheet(8, 2, 16, 16, cells)


# --------------------------------------------------------------------------
# FX (8x8)
# --------------------------------------------------------------------------


def fx_bullet(c1, c2, c3):
    s = Spr(8, 8)
    s.rect(2, 3, 5, 4, c1)
    s.rect(3, 2, 4, 5, c1)
    s.rect(3, 3, 4, 4, c2)
    s.p(3, 3, c3)
    return s


def fx_spark(i):
    s = Spr(8, 8)
    if i == 0:
        s.rect(3, 3, 4, 4, W)
        s.p(2, 3, A3)
        s.p(5, 4, A3)
    elif i == 1:
        s.rect(3, 3, 4, 4, A3)
        for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            s.p(3 + dx * 2 if dx < 0 else 4 + dx * 2 - 1 if dx else 3, 3 + dy * 2 if dy < 0 else (5 if dy > 0 else 3), A2)
        s.p(1, 3, A2)
        s.p(6, 4, A2)
        s.p(4, 1, A2)
        s.p(3, 6, A2)
    elif i == 2:
        for p in ((1, 1), (6, 1), (1, 6), (6, 6), (0, 3), (7, 4), (3, 0), (4, 7)):
            s.p(p[0], p[1], A2)
        s.p(2, 2, A3)
        s.p(5, 5, A3)
        s.p(5, 2, A1)
    else:
        for p in ((0, 0), (7, 0), (0, 7), (7, 7)):
            s.p(p[0], p[1], A1)
        s.p(1, 4, A1)
        s.p(6, 3, A1)
    return s


def fx_emp():
    s = Spr(8, 8)
    s.ring(4, 4, 3.9, 3.0, C2)
    s.ring(4, 4, 2.2, 1.4, C1)
    s.p(1, 2, C3)
    return s


def fx_sparkle():
    s = Spr(8, 8)
    s.vl(4, 1, 7, A2)
    s.hl(1, 7, 4, A2)
    s.vl(4, 3, 5, W)
    s.hl(3, 5, 4, W)
    s.p(1, 1, A3)
    s.p(6, 6, A3)
    return s


def fx_slash(i):
    s = Spr(8, 8)
    arcs = [
        [(5, 0), (6, 1), (7, 2)],
        [(3, 0), (5, 1), (6, 2), (7, 3), (7, 4), (4, 0)],
        [(1, 1), (2, 0), (5, 1), (6, 2), (7, 4), (7, 5), (6, 6), (3, 0), (4, 0)],
        [(6, 6), (5, 7), (7, 5)],
    ][i]
    for x, y in arcs:
        s.p(x, y, W)
        s.p(x - 1, y + 1, C3 if i < 3 else C1)
        if i == 2:
            s.p(x - 2, y + 2, C1)
    return s


def fx_explosion(i):
    s = Spr(8, 8)
    if i == 0:
        s.ellipse(4, 4, 2, 2, A3)
        s.p(3, 3, W)
    elif i == 1:
        s.ellipse(4, 4, 3.5, 3.5, A2)
        s.ellipse(4, 4, 2, 2, A3)
        s.p(4, 4, W)
    elif i == 2:
        s.ellipse(4, 4, 4, 4, R3)
        s.ellipse(4, 3.5, 2.8, 2.8, A2)
        s.ellipse(3.5, 3.5, 1.2, 1.2, A3)
        s.p(0, 0, A2)
        s.p(7, 1, A2)
    else:
        s.ellipse(4, 4, 4, 4, G1)
        s.ellipse(4, 4, 2.6, 2.6, CLEAR)
        s.p(1, 2, R2)
        s.p(6, 5, R2)
        s.p(4, 0, G2)
        s.p(2, 6, G2)
        s.p(6, 1, N3)
    return s


def make_fx():
    cells = {}
    row0 = [fx_bullet(C1, C2, C3), fx_bullet(P1, P2, P3), fx_spark(0),
            fx_spark(1), fx_spark(2), fx_spark(3), fx_emp(), fx_sparkle()]
    row1 = [fx_slash(i) for i in range(4)] + [fx_explosion(i) for i in range(4)]
    for i, s in enumerate(row0):
        cells[(i, 0)] = s
    for i, s in enumerate(row1):
        cells[(i, 1)] = s
    return sheet(8, 2, 8, 8, cells)


# --------------------------------------------------------------------------
# PORTRAITS (32x32)
# --------------------------------------------------------------------------


def bust(skin=S2, top=G4, hair=None, style="short", eyes=K0, skin_sh=S1):
    s = Spr(32, 32)
    # shoulders
    s.ellipse(16, 33, 14, 8, top)
    s.ellipse(14, 31, 10, 5, light(top))
    s.ellipse(16, 33, 14, 8, top) if False else None
    # neck
    s.rect(13, 21, 18, 26, skin_sh)
    # head
    s.ellipse(16, 14, 7.5, 9, skin)
    s.ellipse(17.5, 15, 6.5, 8, skin)
    for y in range(32):
        for x in range(32):
            if s.g(x, y) == skin and (x >= 22 or y >= 21):
                s.p(x, y, skin_sh)
    # ears
    s.rect(8, 13, 9, 16, skin_sh)
    s.rect(23, 13, 24, 16, skin_sh)
    # eyes
    if eyes is not None:
        s.rect(12, 14, 13, 15, W)
        s.rect(19, 14, 20, 15, W)
        s.p(13, 15, eyes)
        s.p(20, 15, eyes)
        s.p(13, 14, eyes)
        s.p(20, 14, eyes)
        s.hl(11, 14, 12, dark(hair) if hair else skin_sh)
        s.hl(18, 21, 12, dark(hair) if hair else skin_sh)
    # nose / mouth
    s.vl(16, 15, 17, skin_sh)
    s.p(17, 18, skin_sh)
    s.hl(14, 18, 20, R2 if skin == S2 else dark(skin))
    if hair:
        if style in ("short", "long", "bun"):
            s.ellipse(16, 8, 8.5, 5, hair)
            s.rect(8, 8, 10, 13, hair)
            s.rect(22, 8, 24, 12, dark(hair))
            s.ellipse(13, 6, 3.5, 2, light(hair))
        if style == "long":
            s.rect(6, 9, 9, 26, hair)
            s.rect(23, 9, 26, 26, dark(hair))
        if style == "bun":
            s.ellipse(16, 3, 3.5, 2.5, hair)
            s.p(15, 2, light(hair))
        if style == "mohawk":
            s.rect(14, 1, 18, 8, hair)
            s.vl(14, 1, 8, light(hair))
    return s


def portrait_player():
    s = bust(top=G4, hair=N2)
    # visor
    s.rect(9, 13, 23, 16, K0)
    s.rect(10, 14, 22, 15, C2)
    s.hl(10, 14, 14, C3)
    s.rect(22, 12, 24, 17, G3)
    # collar
    s.rect(10, 24, 21, 26, W)
    s.line(9, 27, 22, 31, G2)
    s.p(20, 30, C2)
    s.outline()
    return s


def portrait_mechanic():
    s = bust(top=R2, hair=G4)
    s.rect(11, 18, 21, 24, G4)  # beard
    s.hl(11, 21, 18, G3)
    s.hl(14, 18, 20, S1)
    s.rect(9, 9, 23, 11, A2)  # goggles on forehead
    s.rect(11, 9, 13, 11, A3)
    s.rect(19, 9, 21, 11, A3)
    s.vl(8, 27, 31, A1)
    s.vl(23, 27, 31, A1)
    s.hl(12, 13, 17, S1)  # wrinkles
    s.outline()
    return s


def portrait_kid():
    s = bust(top=C2, hair=K0)
    s.ellipse(16, 7, 8.5, 4.5, P2)
    s.rect(14, 9, 26, 10, P1)
    s.p(12, 5, P3)
    s.hl(14, 18, 20, R2)
    s.p(13, 17, S1)
    s.p(19, 17, S1)  # freckles
    s.p(21, 18, S1)
    s.rect(12, 27, 19, 31, C1)  # hoodie pocket/drawstrings
    s.vl(13, 25, 29, W)
    s.vl(18, 25, 29, W)
    s.outline()
    return s


def portrait_hacker():
    s = bust(top=N3, hair=P2, style="long")
    # shaved side
    s.rect(22, 8, 24, 12, S1)
    s.p(23, 10, C2)  # implant port
    # goggles
    s.rect(10, 13, 22, 16, K0)
    s.rect(11, 14, 14, 15, C2)
    s.rect(18, 14, 21, 15, C2)
    s.p(11, 14, C3)
    s.hl(13, 18, 20, P1)
    s.p(9, 18, A2)  # earring
    s.outline()
    return s


def portrait_officer():
    s = bust(top=N2, hair=None)
    # cap
    s.ellipse(16, 7, 9, 4, N1)
    s.rect(7, 8, 25, 10, N2)
    s.hl(6, 26, 11, K0)
    s.rect(15, 6, 17, 8, A2)
    s.p(15, 6, A3)
    # shades
    s.rect(10, 13, 22, 15, K0)
    s.hl(11, 13, 13, P1)
    s.hl(18, 20, 13, P1)
    s.hl(14, 18, 20, S1)
    # epaulettes & collar trim
    s.rect(4, 26, 9, 27, A2)
    s.rect(23, 26, 28, 27, A2)
    s.rect(14, 25, 17, 31, A1)
    s.p(15, 27, A3)
    s.outline()
    return s


def portrait_vendor_bot():
    s = Spr(32, 32)
    s.ellipse(16, 33, 14, 8, A2)
    s.rect(10, 26, 21, 31, W)
    s.p(15, 28, P2)
    s.rect(14, 22, 17, 25, G1)
    s.rect(6, 4, 25, 21, G2)
    s.hl(6, 25, 4, G3)
    s.vl(6, 4, 21, G3)
    s.vl(25, 4, 21, G1)
    s.hl(6, 25, 21, G1)
    s.rect(8, 6, 23, 19, K0)
    # happy face on screen
    s.rect(11, 10, 12, 12, C2)
    s.rect(19, 10, 20, 12, C2)
    s.hl(12, 19, 16, C2)
    s.p(11, 15, C2)
    s.p(20, 15, C2)
    for y in range(7, 19, 2):
        for x in range(9, 23):
            if s.g(x, y) == K0:
                s.p(x, y, N1)
    s.vl(23, 0, 3, G1)
    s.rect(22, 0, 24, 1, P2)
    s.outline()
    return s


def portrait_monk():
    s = bust(top=A1, hair=None)
    s.p(13, 7, W)
    s.p(12, 8, W)
    # halo
    s.ring(16, 3, 9, 7.8, C2, 0.35)
    s.ring(16, 3, 7.8, 7, C1, 0.35)
    # VR band
    s.rect(9, 13, 23, 15, N2)
    s.hl(11, 21, 14, C2)
    s.p(12, 14, C3)
    s.line(6, 25, 20, 31, R2)
    s.line(7, 25, 21, 31, R2)
    s.hl(14, 18, 20, S1)
    s.outline()
    return s


def portrait_medic():
    s = bust(top=W, hair=A2, style="bun", skin=S1, skin_sh=R1)
    s.rect(11, 17, 21, 21, W)  # mask
    s.hl(11, 21, 17, G4)
    s.hl(9, 11, 16, G3)
    s.hl(21, 23, 16, G3)
    s.rect(14, 26, 17, 31, P2)
    s.rect(12, 28, 19, 29, P2)
    s.p(14, 26, P3)
    s.outline()
    return s


def portrait_informant():
    s = Spr(32, 32)
    s.ellipse(16, 33, 14, 8, V1)
    s.ellipse(16, 15, 11, 13, V1)
    s.ellipse(14, 13, 8, 10, V2)
    s.ellipse(16, 17, 7, 8, K0)
    s.rect(11, 15, 13, 16, A2)
    s.rect(19, 15, 21, 16, A2)
    s.p(11, 15, A3)
    s.hl(17, 23, 21, W)
    s.p(24, 21, P2)
    s.p(25, 18, G3)
    s.p(26, 16, G2)
    s.p(25, 14, G2)
    s.line(16, 25, 16, 31, K0)
    s.outline()
    return s


def portrait_mother():
    s = Spr(32, 32)
    s.ring(16, 16, 15.5, 13, G1)
    s.ring(16, 16, 15.5, 14.6, G2)
    for nx, ny in ((5, 5), (26, 5), (5, 26), (26, 26)):
        s.rect(nx, ny, nx + 1, ny + 1, P2)
    s.ellipse(16, 16, 11, 10, G4)
    s.ellipse(16, 16, 8, 8, C1)
    s.ellipse(16, 16, 6.5, 6.5, C2)
    s.ring(16, 16, 5, 4, C1)
    s.ellipse(16, 16, 3, 3, K0)
    s.ellipse(16, 16, 1.5, 1.5, P2)
    s.rect(11, 10, 12, 11, W)
    s.p(13, 10, C3)
    for y in range(6, 11):
        for x in range(5, 28):
            if s.g(x, y) == G4:
                s.p(x, y, G3)
    s.outline()
    return s


def make_portraits():
    fns = [portrait_player, portrait_mechanic, portrait_kid, portrait_hacker,
           portrait_officer, portrait_vendor_bot, portrait_monk,
           portrait_medic, portrait_informant, portrait_mother]
    cells = {(i, 0): fn() for i, fn in enumerate(fns)}
    return sheet(10, 1, 32, 32, cells)


# --------------------------------------------------------------------------
# TITLE BACKDROP 320x180
# --------------------------------------------------------------------------

BAYER4 = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]


def make_title():
    W_, H_ = 320, 180
    s = Spr(W_, H_, K0)
    r = rng("title")
    horizon = 120
    sky = [K0, N1, N1, N2, N3, P1]
    # dithered gradient sky (top dark -> pink haze near horizon)
    for y in range(horizon):
        t = y / horizon * (len(sky) - 1)
        i = int(t)
        frac = t - i
        for x in range(W_):
            c = sky[i]
            if i + 1 < len(sky) and frac * 16 > BAYER4[y % 4][x % 4]:
                c = sky[i + 1]
            s.p(x, y, c)
    # moon behind smog
    s.ellipse(250, 28, 11, 11, G3)
    s.ellipse(247, 26, 9, 9, G4)
    s.ellipse(254, 32, 3, 2, G2)
    for y in range(26, 32, 2):
        s.hl(236, 266, y, N2)

    # far skyline layer
    def skyline(base, c_body, c_win, hmin, hmax, wmin, wmax, seed, wdens):
        rr = rng(seed)
        x = -rr.randint(0, 10)
        bldgs = []
        while x < W_:
            w = rr.randint(wmin, wmax)
            h = rr.randint(hmin, hmax)
            top = base - h
            s.rect(x, top, x + w - 1, base, c_body)
            # roof detail
            if rr.random() < 0.4:
                s.vl(x + w // 2, top - rr.randint(3, 9), top, c_body)
            if rr.random() < 0.3:
                s.rect(x + 1, top - 2, x + w - 2, top - 1, c_body)
            for wy in range(top + 3, base - 2, 3):
                for wx in range(x + 2, x + w - 2, 3):
                    if rr.random() < wdens:
                        s.p(wx, wy, c_win if rr.random() < 0.8 else A2)
            bldgs.append((x, top, w))
            x += w + rr.randint(0, 3)
        return bldgs

    skyline(horizon, N2, N3, 40, 85, 10, 22, "far", 0.22)
    near = skyline(horizon, N1, A1, 15, 80, 12, 28, "near", 0.16)

    # neon signage on near buildings
    signs = 0
    for i, (bx, top, w) in enumerate(near):
        if i % 2 == 0 and top < horizon - 30 and 0 < bx < W_ - 10:
            col = [P2, C2, P2, A2, C2][signs % 5]
            dim = dark(col)
            sx = bx + w // 2 - 2
            sy = top + 8
            sh = min(24, horizon - sy - 6)
            s.rect(sx - 1, sy - 1, sx + 4, sy + sh, dim)
            s.rect(sx, sy, sx + 3, sy + sh - 1, K0)
            # abstract glyph strokes (not text)
            for gy in range(sy + 1, sy + sh - 1, 4):
                s.hl(sx + 1, sx + 2, gy, col)
                s.p(sx + (1 if (gy // 4) % 2 else 2), gy + 1, col)
                s.p(sx + 1 + (gy % 2), gy + 2, light(col))
            signs += 1
    # big hologram billboard (abstract face)
    hx, hy = 60, 22
    s.rect(hx, hy, hx + 34, hy + 26, C1)
    s.rect(hx + 1, hy + 1, hx + 33, hy + 25, N2)
    sub = Spr(33, 25)
    sub.ellipse(16, 13, 8, 10, C2)
    sub.ellipse(16, 12, 6, 8, C3)
    sub.rect(11, 11, 13, 12, P2)
    sub.rect(19, 11, 21, 12, P2)
    sub.hl(13, 19, 18, P2)
    for y in range(0, 25, 2):
        for x in range(33):
            if sub.g(x, y)[3]:
                sub.p(x, y, dark(sub.g(x, y)))
    s.blit(sub, hx + 1, hy + 1)
    s.vl(hx + 17, hy + 27, horizon, N3)
    # pink banner hologram right
    s.rect(180, 50, 214, 58, P1)
    s.rect(181, 51, 213, 57, K0)
    for x in range(183, 212, 4):
        s.rect(x, 53, x + 1, 55, P2)
    s.hl(182, 212, 51, P2)

    # sky bridge / monorail
    s.hl(0, W_ - 1, 74, N1)
    s.hl(0, W_ - 1, 75, N2)
    for x in range(0, W_, 40):
        s.vl(x + 12, 76, horizon, N1)
    s.rect(120, 70, 160, 73, G1)
    s.hl(120, 160, 70, G2)
    for x in range(122, 159, 4):
        s.p(x, 72, A3)
    s.hl(156, 160, 73, P2)

    # water: reflection of everything above horizon, darkened & rippled
    src = s.img.copy().load()
    wmap = {K0: K0, N1: K0, N2: N1, N3: N2, P1: N2, P2: P1, P3: P2,
            C1: T1, C2: C1, C3: C2, A1: R1, A2: A1, A3: A2, G1: N2, G2: N3,
            G3: G1, G4: G2, W: G3, R3: R2, R2: R1}
    for y in range(horizon, H_):
        dy = y - horizon
        sy = horizon - 1 - dy
        off = int(round(2 * ((dy * 7 + 3) % 5 - 2) * (dy / 60.0)))
        for x in range(W_):
            sx = min(W_ - 1, max(0, x + off))
            c = src[sx, max(0, sy)]
            c = wmap.get(c, T1)
            s.p(x, y, c)
    s.hl(0, W_ - 1, horizon, T2)
    for _ in range(45):
        x, y = r.randint(0, W_ - 6), r.randint(horizon + 2, H_ - 1)
        s.hl(x, x + r.randint(2, 5), y, T2 if r.random() < 0.8 else C1)

    # rooftop / pier silhouette foreground
    s.rect(0, 160, 70, 179, K0)
    s.hl(0, 70, 160, G1)
    s.vl(40, 130, 160, K0)
    s.vl(41, 130, 160, N1)
    s.rect(36, 128, 47, 131, N1)
    s.hl(36, 47, 132, A2)
    s.ellipse(41, 150, 10, 4, A1) if False else None
    cx0 = 22
    s.rect(cx0, 148, cx0 + 3, 159, K0)      # body
    s.rect(cx0 - 1, 150, cx0 + 4, 155, K0)  # jacket
    s.rect(cx0, 144, cx0 + 3, 147, K0)      # head
    s.hl(cx0 + 2, cx0 + 4, 146, C2)         # visor glow
    s.p(cx0 + 5, 146, C1)
    s.vl(cx0 - 1, 156, 159, K0)
    s.vl(cx0 - 1, 150, 155, P1)  # neon rim light
    s.vl(cx0, 144, 147, P1)
    s.hl(0, 70, 160, P1)
    s.rect(280, 150, 319, 179, K0)
    s.hl(280, 319, 150, G1)
    s.rect(292, 138, 300, 150, K0)
    s.hl(293, 299, 141, C2)

    # rain: diagonal streaks
    rr = rng("rain")
    for _ in range(260):
        x, y = rr.randint(0, W_ + 30), rr.randint(-10, H_)
        ln = rr.randint(3, 6)
        c = N3 if rr.random() < 0.7 else G2
        for i in range(ln):
            px, py = x - i // 2, y + i
            if 0 <= px < W_ and 0 <= py < H_:
                s.p(px, py, c)
    return s


# --------------------------------------------------------------------------
# ICON 64x64
# --------------------------------------------------------------------------


def make_icon():
    s = Spr(64, 64)
    # rounded dark plate with neon frame
    s.rect(2, 0, 61, 63, N1)
    s.rect(0, 2, 63, 61, N1)
    s.rect(1, 1, 62, 62, N1)
    for y in range(4, 60):
        for x in range(4, 60):
            if (y > 36) and ((x + y) % 3 == 0):
                s.p(x, y, N2)
    # skyline strip
    for bx, h in ((5, 18), (12, 26), (20, 14), (44, 22), (52, 30)):
        s.rect(bx, 44 - h, bx + 6, 44, N2)
        for wy in range(44 - h + 2, 43, 3):
            s.p(bx + 2, wy, A1 if (wy + bx) % 2 else N3)
    s.hl(4, 59, 45, C1)
    s.hl(4, 59, 46, T1)
    for x in range(6, 58, 5):
        s.p(x, 48, C1)
    # player portrait 2x
    pp = portrait_player()
    big = Spr(64, 64)
    for y in range(32):
        for x in range(32):
            c = pp.g(x, y)
            if c[3]:
                big.rect(x * 2, y * 2, x * 2 + 1, y * 2 + 1, c)
    s.blit(big.shifted(0, 2), 0, 0)
    # neon frame
    for i in range(64):
        for (x, y) in ((i, 0), (i, 63), (0, i), (63, i)):
            s.p(x, y, P2)
        for (x, y) in ((i, 1), (i, 62), (1, i), (62, i)):
            if 2 <= i <= 61:
                s.p(x, y, P1)
    for (x, y) in ((0, 0), (63, 0), (0, 63), (63, 63)):
        s.p(x, y, None)
    s.p(1, 1, P2)
    s.p(62, 1, P2)
    s.p(1, 62, P2)
    s.p(62, 62, P2)
    s.p(2, 0, P3)
    s.p(0, 2, P3)
    return s


# --------------------------------------------------------------------------


def main():
    outputs = [
        (make_tiles, os.path.join(SPR_DIR, "tiles.png")),
        (make_player, os.path.join(SPR_DIR, "player.png")),
        (make_enemies, os.path.join(SPR_DIR, "enemies.png")),
        (make_bosses, os.path.join(SPR_DIR, "bosses.png")),
        (make_npcs, os.path.join(SPR_DIR, "npcs.png")),
        (make_items, os.path.join(SPR_DIR, "items.png")),
        (make_fx, os.path.join(SPR_DIR, "fx.png")),
        (make_portraits, os.path.join(UI_DIR, "portraits.png")),
        (make_title, os.path.join(UI_DIR, "title_bg.png")),
        (make_icon, os.path.join(UI_DIR, "icon.png")),
    ]
    for fn, path in outputs:
        spr = fn()
        save(spr, path)
        print("wrote %s (%dx%d)" % (os.path.relpath(path, ROOT), spr.w, spr.h))


if __name__ == "__main__":
    main()
