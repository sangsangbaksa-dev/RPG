# Map format (`*.map`)

Plain text, three sections. Parsed by `Db.get_map()`.

```
name: 침수 시장          # shown on entry
floor: .                 # tile used under markers/enemies
dark: false              # reserved

[markers]
; <glyph> <type> <args...> [key=value...]
1 npc 0 deokbae id=deokbae      ; npc <sprite row> <dialogue id> [id=<talk event target>]
2 terminal pump 4 flag=ch1_power req=quest:ch1_power   ; terminal <hack id> <difficulty 3-9>
3 door flag=ch1_power hint=door_locked   ; solid until flag set; hint = dialogue on interact
4 exit ch1_alleys A req=... locked=<dialogue id>   ; exit <map> [spawn glyph]
5 chest medkit 2 [flag=...]                ; one-shot, flag defaults to chest:<map>:<glyph>
6 checkpoint                               ; heal + save, becomes respawn point
7 trigger ch1_intro req=...                ; one-shot dialogue for everyone on step
8 sign sign_market                         ; dialogue on interact
9 boss pipe_king req=...                   ; spawns unless flag boss_<type> is set
A spawn                                    ; arrival point referenced by exits
Z ending req=...                           ; ends the game when stepped on

[grid]
########
#P..1..#
########
```

Glyphs: see `Db.LEGEND` (tiles) and `Db.ENEMY_GLYPHS` (d drone, t thug, u turret,
a android, r rat, m mech). `P` is the default spawn. Any other character must be
declared in `[markers]`. All grid rows must be the same width; `tests/run_tests.gd`
checks this plus every reference (maps, dialogue, quests, items, enemies).

Requirement strings (`req=`, quest/dialogue `req`): comma-separated, all must
pass. `flag`, `!flag`, `item:<id>`, `quest:<id>` (started), `quest:<id>:done`.
