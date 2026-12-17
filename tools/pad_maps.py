"""Pad every grid row of data/maps/*.map to the widest row using the edge wall
glyph ('#'), so hand-authored maps stay rectangular. Run after editing a map."""
import pathlib, sys

for path in sorted(pathlib.Path(__file__).resolve().parent.parent.glob("data/maps/*.map")):
    text = path.read_text(encoding="utf-8")
    head, sep, grid = text.partition("[grid]\n")
    if not sep:
        print("no [grid]:", path.name); continue
    rows = [r for r in grid.split("\n") if r]
    w = max(len(r) for r in rows)
    fixed = [r + "#" * (w - len(r)) for r in rows]
    if fixed != rows:
        path.write_text(head + sep + "\n".join(fixed) + "\n", encoding="utf-8")
        print("padded", path.name, f"{w}x{len(rows)}")
