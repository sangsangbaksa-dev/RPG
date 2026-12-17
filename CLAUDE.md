# 잔광 2100 (Afterglow 2100)

2D 도트 액션 RPG. Godot 4.3 (GDScript), 320x180 내부 해상도를 정수배로 키워서 그린다.
1인 모드, 같은 화면 2인 협동, LAN 온라인 협동(ENet, 호스트 권한)을 지원한다.

## 폴더
- `game/` Godot 프로젝트 (`project.godot`). 여기서 `godot --path game` 로 실행.
  - `scripts/` 엔진 코드. `main.gd`가 진입점, 씬 파일 대신 코드로 노드를 만든다.
  - `data/` 게임 데이터(JSON). 코드 수정 없이 콘텐츠를 늘릴 수 있게 둔다.
  - `maps/` 맵 JSON. 한 파일이 한 지역.
  - `assets/` 도트 그림, 소리, 폰트. 대부분 `tools/`의 스크립트로 생성한다.
- `tools/` 에셋 생성 스크립트(Python + Pillow). 다시 돌리면 같은 결과가 나온다.
- `site/` 소개 페이지(정적 HTML).

## 명령
- 실행: `godot --path game`
- 처음 한 번: `godot --headless --path game --import`
- 헤드리스 점검(모든 지도·대화 불러 보기): `godot --headless --path game -- --smoke`
- 화면 찍기: `xvfb-run -a godot --path game --rendering-driver opengl3 -- --shot /tmp/shots`
- 온라인 점검: `godot --headless --path game -- --net-host` 를 띄우고 다른 창에서 `-- --net-join`
- 콘텐츠 원본은 `tools/build_content.py`, `tools/content_maps.py`. JSON 을 직접 고치면 다음 빌드 때 덮인다.
- 데이터 검사: `python3 tools/validate_data.py`
- 에셋 다시 만들기: `python3 tools/make_sprites.py && python3 tools/make_audio.py`

## 데이터 규칙 (엔진과 콘텐츠 사이의 약속)
타일: `data/tiles.json`. 맵 글자 하나 = 타일 하나. `solid`면 못 지나간다.

맵 `maps/<id>.json`:
```json
{"id":"mulbit","name":"물빛동","music":"town","dark":false,
 "rows":["#####", "#...#"],
 "player_start":[x,y],
 "npcs":[{"id":"grandma_ok","name":"옥 할머니","sprite":"npc_old_woman","x":5,"y":4,
          "dialog":[{"if":{"quest_done":"q_pump"},"id":"ok_after"},{"id":"ok_default"}], "wander":false}],
 "enemies":[{"type":"rat_drone","x":10,"y":8}],
 "exits":[{"x":0,"y":5,"to":"subway","tx":38,"ty":5,"requires_flag":"got_lamp","locked_text":"..."}],
 "chests":[{"id":"mulbit_c1","x":3,"y":3,"item":"medkit","n":2}],
 "signs":[{"x":4,"y":2,"text":"..."}],
 "triggers":[{"x":6,"y":6,"w":2,"h":1,"once":true,"dialog":"intro_cut","if":{"not_flag":"seen_intro"}}]}
```
좌표는 타일 단위. 모든 행 길이는 같아야 한다.

대화 `data/dialogs.json`: `{"<id>": {"lines":[{"who":"옥 할머니","text":"..."}], "choices":[{"text":"...","goto":"<id>"}], "actions":[...]}}`
- 행동(actions): `{"set_flag":"x"}`, `{"give_item":"id","n":1}`, `{"take_item":"id","n":1}`, `{"start_quest":"q"}`, `{"complete_quest":"q"}`, `{"heal":true}`, `{"shop":"shop_id"}`, `{"give_credits":100}`, `{"teleport":{"map":"m","x":1,"y":2}}`, `{"end_game":true}`
- 조건(if): `{"flag":"x"}`, `{"not_flag":"x"}`, `{"quest_active":"q"}`, `{"quest_ready":"q"}`, `{"quest_done":"q"}`, `{"has_item":"id"}`, `{"level":5}`. 여러 개를 같이 쓰면 모두 맞아야 한다.

퀘스트 `data/quests.json`: `{"<id>":{"title":"","desc":"","type":"kill|collect|talk","target":"enemy_or_item_id","count":3,"reward":{"xp":50,"credits":30,"items":[["medkit",1]]},"main":true}}`
- kill/collect 는 숫자를 채우면 "보고 가능"(quest_ready)이 되고, 대화의 `complete_quest`로 끝낸다. talk 는 바로 complete_quest.

적 `data/enemies.json`: `{"<id>":{"name":"","sprite":"<id>","hp":20,"atk":4,"def":0,"speed":40,"xp":5,"credits":3,"ai":"melee|ranged|charger|turret|boss","range":80,"cooldown":1.2,"size":16,"drops":[["scrap",0.5]],"on_death_flag":"","boss":false}}`

아이템 `data/items.json`: `{"<id>":{"name":"","type":"weapon|gun|armor|consumable|key|material","atk":0,"def":0,"heal":0,"energy":0,"price":10,"icon":"medkit","desc":""}}`
- weapon = 근접 무기, gun = 원거리 무기(에너지 소모).

상점 `data/shops.json`: `{"<id>":{"name":"","sells":["medkit","stim"]}}`

스토리 `data/story.json`: 시작 맵, 장(chapter) 이름, 엔딩 문구.

## 그림 규칙
- 타일 16x16, `assets/sprites/tiles.png` 8열, tiles.json 의 id 순서.
- 캐릭터 `assets/sprites/chars/<name>.png`: 16x16 칸, 3열(걷기) x 4행(아래, 왼쪽, 오른쪽, 위).
- 적 `assets/sprites/enemies/<id>.png`: 2프레임 가로(16x16, 보스는 32x32).
- 아이콘 `assets/sprites/icons.png` 16x16, 이름표는 `assets/sprites/icons.json` (`{"medkit":0,...}`).
- 효과 `assets/sprites/fx.png` 16x16 한 줄: 0-3 베기, 4 내 총알, 5 적 총알, 6-8 타격 불꽃, 9-11 폭발, 12 그림자, 13 대화 표시, 14 퀘스트 표시, 15 닫힌 상자, 16 열린 상자, 17 떨어진 아이템 빛.
- 소리 `assets/audio/sfx/<name>.wav`, 음악 `assets/audio/music/<name>.wav`(반복 재생).

## 지켜야 할 것
- 화면 문구는 한국어. 뻔한 사이버펑크 말투나 영어 섞인 유행어는 피한다.
- 외부 에셋을 들이면 출처와 라이선스를 `CREDITS.md`에 적는다.
- 데이터를 바꾼 뒤엔 `python3 tools/validate_data.py`, 코드를 바꾼 뒤엔 헤드리스 점검을 돌린다.
