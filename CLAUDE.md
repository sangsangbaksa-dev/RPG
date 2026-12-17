# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

AFTERGLOW 2100 — top-down pixel action RPG (Neo-Seoul, 2100), Godot 4.8, GDScript. Solo or online co-op up to 4 (ENet, port 7777). Target playtime 3–4 h over 6 chapters. UI text and dialogue are Korean.

## Commands

Godot binary is expected on PATH as `godot` (4.8). In a fresh container: download `Godot_v4.8-stable_linux.x86_64.zip` from the godotengine/godot GitHub release and symlink it.

```bash
godot --headless --path . --import                 # first run: import assets (creates .godot/)
godot --path .                                     # play
godot --headless --path . --quit                   # compile check: any "Parse Error" fails
godot --headless --path . -s tests/run_tests.gd    # data validation (maps, refs, reachability)
godot --headless --path . -- --smoke=solo          # loads every map, fires weapons, kills enemies
# co-op smoke: two processes
godot --headless --path . -- --smoke=host & sleep 3; godot --headless --path . -- --smoke=join
python3 tools/pad_maps.py                          # pad map rows to equal width after editing
python3 tools/gen_assets.py                        # regenerate all pixel art (deterministic)
```

Run the validator and solo smoke test after any content or gameplay change; both print PASS/OK and exit non-zero on failure.

## Architecture

- **No hand-built scenes.** `scenes/main.tscn` is a single node; everything else is constructed in code (`scripts/main.gd` → `world/world.gd` → actors/UI). Keep it that way so diffs stay reviewable.
- **Autoloads:** `Db` (read-only data from `data/`, input map registration), `GameState` (shared party state), `Net` (solo/host/join).
- **One code path for solo and co-op.** Solo uses the default `OfflineMultiplayerPeer`, so the local game is always "the server". Never branch gameplay on `Net.mode` unless it is UX-only (e.g. solo pausing, solo respawn).
- **Authority split:**
  - Players are client-authoritative for movement/hp (`MultiplayerSynchronizer` built in `player.gd`). Combat input becomes RPCs to the server (`world.request_shoot/melee/emp/use`).
  - Server owns enemies, bullets, pickups, hit detection, rewards. It tells a player it was hit via `take_damage` RPC to that player's owner.
  - Dynamic nodes go through the two `MultiplayerSpawner`s in `world.gd` (`spawn_entity({...})`, custom `spawn_function`); node names must be unique (`kind_N`).
  - Static map objects (`actors/interactable.gd`: npc, terminal, door, exit, chest, checkpoint, trigger, sign, ending) are rebuilt locally on each peer from map data; their state derives only from `GameState` flags.
- **GameState** mutations (`set_flag`, `add_item`, `event`, `start_quest`, `buy`…) route to the server via `_remote` (whitelisted in `_ALLOWED`) and the full snapshot `s` is rebroadcast. Add new mutations to `_ALLOWED`. Party inventory, credits, xp and quests are shared.
- **Quests** advance only through `GameState.event(kind, target)` with kinds `kill`, `talk` (fired when an NPC dialogue closes, target = marker `id=`), `reach` (map id), `collect` (item id), `hack` (terminal id).
- **Map changes** happen only on the server (`world.change_map`), which saves and RPCs `_load_map` to everyone; late joiners call `_request_join`.

## Content (data-driven, no code needed)

- `data/maps/*.map` — format and marker syntax in `data/maps/README.md`. Every map must be listed in `data/chapters.json`.
- `data/quests/*.json`, `data/dialogue/*.json` — merged per directory, one file per chapter. Dialogue entries are line arrays or `{"variants":[{"req","id"}]}`; `_names`/`_portraits` live in `common.json`.
- `data/enemies.json` — `ai` is one of `melee|swarm|shooter|turret|brute|boss`; bosses take `phases` (hp fractions), `patterns` per phase (`aimed|ring|spiral|charge|summon`), `on_defeat` flag. Defeating any boss sets `boss_<id>`.
- Requirement strings (`flag`, `!flag`, `item:x`, `quest:x`, `quest:x:done`, comma = AND) are evaluated by `GameState.check`.
- Sprite sheet layouts (frame sizes, row order, tile indices) are fixed contracts: code indexes frames directly (enemy `row`, npc marker sprite row, item `icon`, `fx.gd` frames). Change a sheet in `tools/gen_assets.py` only together with those references. `Db.LEGEND`/`SOLID_TILES` map glyphs to tile indices.

## Conventions

- Base resolution 480×270, `canvas_items` stretch, nearest filtering, 16 px tiles.
- GDScript: typed where inference fails (Godot 4.8 rejects `:=` on untyped Dictionary values — use `var x: float = ...`).
- Player-facing copy: natural, terse Korean; no generic AI phrasing.
- `docs/index.html` is the GitHub Pages landing page.
