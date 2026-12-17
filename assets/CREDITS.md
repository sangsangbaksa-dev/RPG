# Art Credits

All art in `assets/sprites/` and `assets/ui/` is **original** work, procedurally
hand-drawn in code by `tools/gen_assets.py` (Python 3 + Pillow). No external
images, fonts, or third-party assets were downloaded or used.

Regenerate with:

    python3 tools/gen_assets.py

Output is deterministic (all randomness is seeded), so re-running produces
byte-identical PNGs. `tools/preview_assets.py` writes a 4x contact sheet to
`/tmp/asset_preview.png` for review.

## License

Released under **CC0 1.0 Universal** (public domain dedication) for this project
and anyone else who wants it: https://creativecommons.org/publicdomain/zero/1.0/
