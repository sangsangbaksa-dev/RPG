# 잔광 2100 (Afterglow 2100)

바다에 잠긴 2100년 서울을 걷는 2D 도트 액션 RPG입니다. Godot 4.3으로 만들었습니다.

바닷물이 한강을 타고 올라와 도시의 아래층은 물에 잠겼고, 물빛동 사람들은 기둥과 판자 길 위에서 거리별로 나눠 들어오는 전기를 기다리며 삽니다. 폭풍을 막아 주던 기상탑이 고장 나기 시작하고, 물에 잠긴 물건을 건져 먹고사는 젊은 수거꾼이 길을 나섭니다.

- 실시간 전투: 근접 공격, 에너지를 쓰는 총, 대시
- 혼자 하기, 같은 화면 2인 협동, LAN 온라인 2인 협동
- 여섯 장, 3~4시간 분량
- 320x180 해상도를 정수배로 키워 그리는 도트 화면

## 실행

1. [Godot 4.3](https://godotengine.org/download/archive/4.3-stable/)을 설치합니다. 일반판이면 되고 .NET판은 필요 없습니다.
2. 이 저장소를 내려받습니다.
3. 저장소 폴더에서 실행합니다.

```sh
godot --path game
```

`godot` 명령이 없으면 Godot 프로젝트 관리자에서 `game/project.godot`를 가져와 실행해도 됩니다.
묶어 낸 실행 파일(내보내기 빌드)은 아직 올리지 않았습니다.

## 조작

| 동작 | 1P | 2P (같은 키보드) |
|---|---|---|
| 이동 | W A S D | 방향키 |
| 근접 공격 | J | 숫자패드 1 |
| 총 쏘기 (에너지 소모) | K | 숫자패드 2 |
| 대시 | L | 숫자패드 3 |
| 조사, 말 걸기 | E 또는 Space | 숫자패드 0 또는 Enter |
| 가방 | I | 1P와 같이 씀 |
| 퀘스트 기록 | Q | 1P와 같이 씀 |
| 메뉴 | Esc | 1P와 같이 씀 |

게임패드도 그대로 쓸 수 있습니다.

## 둘이서 하기

**같은 화면.** 시작 화면에서 2인 협동을 고르면 키보드 하나를 나눠 씁니다. 1P는 왼손 쪽 키, 2P는 방향키와 숫자패드를 씁니다. 게임패드를 두 개 꽂으면 각자 하나씩 쓰면 됩니다.

**LAN 온라인.** 같은 공유기(같은 네트워크)에 있는 컴퓨터 두 대로 합니다.

1. 한 사람이 호스트로 방을 엽니다.
2. 다른 사람은 호스트 컴퓨터의 IP 주소(예: `192.168.0.12`)를 넣고 들어갑니다.
3. 포트는 `24100`(UDP, ENet)입니다. 연결이 안 되면 호스트 쪽 방화벽에서 이 포트를 열어 주세요.

게임 진행은 호스트 컴퓨터가 결정하고, 들어온 쪽은 그 결과를 받아 그립니다.

## 폴더

```
game/            Godot 프로젝트 (project.godot). godot --path game 으로 실행
  scripts/       엔진 코드. main.gd 가 진입점이고, 씬 파일 대신 코드로 노드를 만든다
  data/          게임 데이터(JSON). 코드 수정 없이 콘텐츠를 늘릴 수 있다
  maps/          맵 JSON. 한 파일이 한 지역
  assets/        도트 그림, 소리, 폰트. 대부분 tools/ 의 스크립트로 만든다
tools/           에셋 생성 스크립트(Python + Pillow). 다시 돌리면 같은 결과가 나온다
site/            소개 페이지(정적 HTML)
```

## 에셋 다시 만들기

그림과 소리는 `tools/`의 스크립트가 만듭니다. Python 3와 Pillow가 필요합니다.

```sh
pip install pillow
python3 tools/make_sprites.py && python3 tools/make_audio.py
```

같은 스크립트를 다시 돌리면 같은 결과가 나옵니다.

## 맵과 퀘스트 늘리기

콘텐츠는 모두 JSON이라 코드를 건드리지 않고 늘릴 수 있습니다. 형식은 [CLAUDE.md](CLAUDE.md)의 "데이터 규칙"에 정리되어 있습니다.

- 새 지역: `game/maps/<id>.json`을 만들고, 이어질 맵의 `exits`에 그 id를 적습니다.
- 새 퀘스트: `game/data/quests.json`에 퀘스트를 넣고, `game/data/dialogs.json`의 대화 `actions`에서 `start_quest`, `complete_quest`로 시작과 끝을 잇습니다.
- 적, 아이템, 상점은 각각 `enemies.json`, `items.json`, `shops.json`에 있습니다.

고친 뒤에는 검사를 돌립니다.

```sh
python3 tools/validate_data.py
godot --headless --path game --quit-after 300
```

## 소개 페이지

`site/index.html`은 외부 파일 없이 열리는 정적 페이지입니다. 게임 그림을 가져오고 글꼴을 페이지에 쓰는 글자만 남겨 줄이려면 아래를 실행합니다. 페이지 문구를 고친 뒤에도 다시 실행해야 새 글자가 글꼴에 들어갑니다.

```sh
pip install fonttools brotli   # 글꼴 줄이기에 필요. 없으면 원본 글꼴을 그대로 복사한다
sh site/build.sh
```

## 만든 방법

도트 그림과 음악, 효과음은 외부에서 가져오지 않고 `tools/`의 Python 스크립트가 직접 그리고 합성합니다. 글꼴은 갈무리(Galmuri, SIL 오픈 폰트 라이선스 1.1)를 씁니다. 출처와 라이선스는 [CREDITS.md](CREDITS.md)에 있습니다.
