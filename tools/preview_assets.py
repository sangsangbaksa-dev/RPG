#!/usr/bin/env python3
"""Compose every generated sheet into one 4x-scaled contact sheet.

Output: /tmp/asset_preview.png
"""
import os

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHEETS = [
    "assets/sprites/tiles.png",
    "assets/sprites/player.png",
    "assets/sprites/enemies.png",
    "assets/sprites/bosses.png",
    "assets/sprites/npcs.png",
    "assets/sprites/items.png",
    "assets/sprites/fx.png",
    "assets/ui/portraits.png",
    "assets/ui/icon.png",
    "assets/ui/title_bg.png",
]
SCALE = 4
PAD = 12
BG = (40, 44, 60, 255)
CHECK = (52, 57, 76, 255)


def main(out="/tmp/asset_preview.png"):
    imgs = []
    for rel in SHEETS:
        im = Image.open(os.path.join(ROOT, rel)).convert("RGBA")
        im = im.resize((im.width * SCALE, im.height * SCALE), Image.NEAREST)
        imgs.append((rel, im))
    # simple shelf packing, max row width
    max_w = 1400
    rows, row, row_w = [], [], 0
    for rel, im in imgs:
        if row and row_w + im.width + PAD > max_w:
            rows.append(row)
            row, row_w = [], 0
        row.append((rel, im))
        row_w += im.width + PAD
    rows.append(row)
    total_h = sum(max(im.height for _, im in r) + PAD + 14 for r in rows) + PAD
    total_w = max(sum(im.width + PAD for _, im in r) for r in rows) + PAD
    canvas = Image.new("RGBA", (total_w, total_h), BG)
    d = ImageDraw.Draw(canvas)
    # checkerboard so transparency is visible
    for y in range(0, total_h, 8):
        for x in range(0, total_w, 8):
            if (x // 8 + y // 8) % 2:
                d.rectangle([x, y, x + 7, y + 7], fill=CHECK)
    y = PAD
    for r in rows:
        x = PAD
        h = max(im.height for _, im in r)
        for rel, im in r:
            d.text((x, y), os.path.basename(rel), fill=(255, 255, 255, 255))
            canvas.alpha_composite(im, (x, y + 14))
            x += im.width + PAD
        y += h + PAD + 14
    canvas.save(out)
    print("wrote", out, canvas.size)


if __name__ == "__main__":
    main()
