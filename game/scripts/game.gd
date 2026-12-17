extends Node
# 게임 진행 상태: 깃발, 퀘스트, 가방, 레벨, 저장.

signal toast(text: String)
signal state_changed

const SAVE_PATH := "user://save.json"

var flags := {}
var quests := {}        # id -> {"state":"active"|"ready"|"done", "n":int}
var inventory := {}     # item id -> count
var credits := 0
var level := 1
var xp := 0
var weapon := "wrench"
var gun := ""
var armor := ""
var map_id := ""
var map_pos := Vector2i.ZERO
var opened := {}        # chest id -> true
var players := 1        # 1 = 혼자, 2 = 둘
var online := false
var play_time := 0.0

var _music_player: AudioStreamPlayer
var _sfx_players: Array[AudioStreamPlayer] = []
var _song := ""

func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_music_player = AudioStreamPlayer.new()
	_music_player.volume_db = -8.0
	add_child(_music_player)
	for i in 8:
		var p := AudioStreamPlayer.new()
		p.volume_db = -4.0
		add_child(p)
		_sfx_players.append(p)
	_setup_input()

func _process(delta: float) -> void:
	play_time += delta

# ---------- 입력 ----------
func _key(action: String, keys: Array) -> void:
	if not InputMap.has_action(action):
		InputMap.add_action(action, 0.3)
	for k in keys:
		var ev := InputEventKey.new()
		ev.physical_keycode = k
		InputMap.action_add_event(action, ev)

func _pad(action: String, device: int, button: int) -> void:
	var ev := InputEventJoypadButton.new()
	ev.device = device
	ev.button_index = button
	InputMap.action_add_event(action, ev)

func _axis(action: String, device: int, axis: int, v: float) -> void:
	var ev := InputEventJoypadMotion.new()
	ev.device = device
	ev.axis = axis
	ev.axis_value = v
	InputMap.action_add_event(action, ev)

func _setup_input() -> void:
	_key("p1_up", [KEY_W]); _key("p1_down", [KEY_S]); _key("p1_left", [KEY_A]); _key("p1_right", [KEY_D])
	_key("p1_attack", [KEY_J]); _key("p1_shoot", [KEY_K]); _key("p1_dash", [KEY_L]); _key("p1_interact", [KEY_E, KEY_SPACE])
	_key("p2_up", [KEY_UP]); _key("p2_down", [KEY_DOWN]); _key("p2_left", [KEY_LEFT]); _key("p2_right", [KEY_RIGHT])
	_key("p2_attack", [KEY_KP_1]); _key("p2_shoot", [KEY_KP_2]); _key("p2_dash", [KEY_KP_3]); _key("p2_interact", [KEY_KP_0, KEY_KP_ENTER])
	_key("inventory", [KEY_I]); _key("quests", [KEY_Q]); _key("menu", [KEY_ESCAPE])
	for d in 2:
		var p := "p%d_" % (d + 1)
		_axis(p + "up", d, JOY_AXIS_LEFT_Y, -1.0); _axis(p + "down", d, JOY_AXIS_LEFT_Y, 1.0)
		_axis(p + "left", d, JOY_AXIS_LEFT_X, -1.0); _axis(p + "right", d, JOY_AXIS_LEFT_X, 1.0)
		_pad(p + "up", d, JOY_BUTTON_DPAD_UP); _pad(p + "down", d, JOY_BUTTON_DPAD_DOWN)
		_pad(p + "left", d, JOY_BUTTON_DPAD_LEFT); _pad(p + "right", d, JOY_BUTTON_DPAD_RIGHT)
		_pad(p + "attack", d, JOY_BUTTON_X); _pad(p + "shoot", d, JOY_BUTTON_Y)
		_pad(p + "dash", d, JOY_BUTTON_B); _pad(p + "interact", d, JOY_BUTTON_A)
	_pad("inventory", 0, JOY_BUTTON_BACK); _pad("menu", 0, JOY_BUTTON_START)

# ---------- 소리 ----------
func sfx(name: String) -> void:
	var s := DB.sound(name)
	if s == null:
		return
	for p in _sfx_players:
		if not p.playing:
			p.stream = s
			p.play()
			return

func play_music(name: String) -> void:
	if name == _song:
		return
	_song = name
	_music_player.stream = DB.song(name)
	if _music_player.stream:
		_music_player.play()

# ---------- 능력치 ----------
func max_hp() -> int: return 40 + 8 * (level - 1) + int(DB.items.get(armor, {}).get("hp", 0))
func max_energy() -> int: return 20 + 2 * (level - 1)
func atk() -> int: return int(5 + 1.5 * (level - 1)) + int(DB.items.get(weapon, {}).get("atk", 0))
func gun_atk() -> int: return int(5 + 1.5 * (level - 1)) + int(DB.items.get(gun, {}).get("atk", 0))
func gun_cost() -> int: return max(1, int(DB.items.get(gun, {}).get("energy", 2)))
func defense() -> int: return int(1 + 0.7 * (level - 1)) + int(DB.items.get(armor, {}).get("def", 0))
func xp_next() -> int: return 20 + 15 * level

func add_xp(n: int) -> bool:
	xp += n
	var up := false
	while xp >= xp_next():
		xp -= xp_next()
		level += 1
		up = true
	if up:
		sfx("levelup")
		toast.emit("레벨 %d. 몸이 조금 가벼워졌다." % level)
	state_changed.emit()
	return up

# ---------- 가방 ----------
func give(id: String, n: int = 1, quiet := false) -> void:
	if not DB.items.has(id):
		return
	inventory[id] = int(inventory.get(id, 0)) + n
	if not quiet:
		toast.emit("%s 얻음%s" % [DB.item_name(id), (" x%d" % n) if n > 1 else ""])
	var t := str(DB.items[id].get("type", ""))
	if t == "gun" and gun == "":
		gun = id
	_update_collect()
	state_changed.emit()

func take(id: String, n: int = 1) -> void:
	inventory[id] = int(inventory.get(id, 0)) - n
	if inventory[id] <= 0:
		inventory.erase(id)
	_update_collect()
	state_changed.emit()

func count(id: String) -> int: return int(inventory.get(id, 0))

# ---------- 퀘스트 ----------
func start_quest(id: String) -> void:
	if quests.has(id) or not DB.quests.has(id):
		return
	quests[id] = {"state": "active", "n": 0}
	toast.emit("새 일: " + str(DB.quests[id]["title"]))
	_update_collect()
	state_changed.emit()

func complete_quest(id: String) -> void:
	if not DB.quests.has(id):
		return
	if quests.get(id, {}).get("state", "") == "done":
		return
	quests[id] = {"state": "done", "n": 0}
	var r: Dictionary = DB.quests[id].get("reward", {})
	credits += int(r.get("credits", 0))
	for pair in r.get("items", []):
		give(str(pair[0]), int(pair[1]))
	sfx("coin")
	toast.emit("완료: " + str(DB.quests[id]["title"]))
	add_xp(int(r.get("xp", 0)))
	state_changed.emit()

func on_kill(enemy_id: String) -> void:
	for id in quests:
		var q: Dictionary = quests[id]
		var d: Dictionary = DB.quests[id]
		if q["state"] == "active" and d["type"] == "kill" and d["target"] == enemy_id:
			q["n"] += 1
			if q["n"] >= int(d["count"]):
				q["state"] = "ready"
				toast.emit("보고하러 가자: " + str(d["title"]))
	state_changed.emit()

func on_talk(npc_id: String) -> void:
	for id in quests:
		var d: Dictionary = DB.quests[id]
		if quests[id]["state"] == "active" and d["type"] == "talk" and d["target"] == npc_id:
			quests[id]["state"] = "ready"

func _update_collect() -> void:
	for id in quests:
		var q: Dictionary = quests[id]
		var d: Dictionary = DB.quests[id]
		if d["type"] == "collect" and q["state"] != "done":
			q["n"] = count(str(d["target"]))
			q["state"] = "ready" if q["n"] >= int(d["count"]) else "active"

func quest_progress(id: String) -> String:
	var d: Dictionary = DB.quests[id]
	var q: Dictionary = quests[id]
	if q["state"] == "ready":
		return "보고 가능"
	if d["type"] in ["kill", "collect"]:
		return "%d / %d" % [min(q["n"], int(d["count"])), int(d["count"])]
	return ""

# ---------- 조건과 행동 ----------
func check(cond: Variant) -> bool:
	if cond == null or not (cond is Dictionary):
		return true
	for k in cond:
		var v = cond[k]
		match k:
			"flag": if not flags.get(v, false): return false
			"not_flag": if flags.get(v, false): return false
			"quest_active": if quests.get(v, {}).get("state", "") != "active": return false
			"quest_ready": if quests.get(v, {}).get("state", "") != "ready": return false
			"quest_done": if quests.get(v, {}).get("state", "") != "done": return false
			"has_item": if count(v) <= 0: return false
			"level": if level < int(v): return false
	return true

func set_flag(f: String) -> void:
	if f != "":
		flags[f] = true
		state_changed.emit()

# ---------- 저장 ----------
func new_game(n_players: int) -> void:
	flags = {}; quests = {}; inventory = {}; opened = {}
	credits = 20; level = 1; xp = 0
	weapon = "wrench"; gun = ""; armor = ""
	inventory["wrench"] = 1
	inventory["medkit"] = 2
	players = n_players
	play_time = 0.0
	map_id = str(DB.story.get("start_map", "mulbit"))
	var m := DB.map(map_id)
	map_pos = Vector2i(int(m["player_start"][0]), int(m["player_start"][1]))

func to_dict() -> Dictionary:
	return {"flags": flags, "quests": quests, "inventory": inventory, "credits": credits, "level": level,
		"xp": xp, "weapon": weapon, "gun": gun, "armor": armor, "map_id": map_id,
		"map_pos": [map_pos.x, map_pos.y], "opened": opened, "play_time": play_time}

func from_dict(d: Dictionary) -> void:
	flags = d.get("flags", {}); quests = d.get("quests", {}); inventory = d.get("inventory", {})
	opened = d.get("opened", {})
	for k in inventory: inventory[k] = int(inventory[k])
	for k in quests: quests[k]["n"] = int(quests[k]["n"])
	credits = int(d.get("credits", 0)); level = int(d.get("level", 1)); xp = int(d.get("xp", 0))
	weapon = str(d.get("weapon", "wrench")); gun = str(d.get("gun", "")); armor = str(d.get("armor", ""))
	map_id = str(d.get("map_id", "mulbit"))
	var p: Array = d.get("map_pos", [1, 1])
	map_pos = Vector2i(int(p[0]), int(p[1]))
	play_time = float(d.get("play_time", 0.0))
	state_changed.emit()

func save_game() -> void:
	var f := FileAccess.open(SAVE_PATH, FileAccess.WRITE)
	if f:
		f.store_string(JSON.stringify(to_dict()))

func has_save() -> bool: return FileAccess.file_exists(SAVE_PATH)

func load_game() -> bool:
	if not has_save():
		return false
	var f := FileAccess.open(SAVE_PATH, FileAccess.READ)
	var d = JSON.parse_string(f.get_as_text())
	if d is Dictionary:
		from_dict(d)
		return true
	return false
