extends Node
# 데이터와 그림을 한 번만 읽어 두는 곳.

const TS := 16
var tiles := []          # id -> {name, char, solid}
var char_to_id := {}
var enemies := {}
var items := {}
var quests := {}
var dialogs := {}
var shops := {}
var story := {}
var icons := {}
var maps := {}
var tex := {}
var sfx := {}
var music := {}

func _ready() -> void:
	var t: Dictionary = _json("res://data/tiles.json")
	for row in t["tiles"]:
		tiles.append(row)
		char_to_id[row["char"]] = int(row["id"])
	enemies = _json("res://data/enemies.json")
	items = _json("res://data/items.json")
	quests = _json("res://data/quests.json")
	dialogs = _json("res://data/dialogs.json")
	shops = _json("res://data/shops.json")
	story = _json("res://data/story.json")
	icons = _json("res://assets/sprites/icons.json")

func _json(path: String) -> Variant:
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		push_error("못 읽음: " + path)
		return {}
	return JSON.parse_string(f.get_as_text())

func map(id: String) -> Dictionary:
	if not maps.has(id):
		maps[id] = _json("res://maps/%s.json" % id)
	return maps[id]

func texture(path: String) -> Texture2D:
	if not tex.has(path):
		tex[path] = load("res://assets/sprites/" + path) if ResourceLoader.exists("res://assets/sprites/" + path) else null
	return tex[path]

func tile_solid(id: int) -> bool:
	return id < 0 or id >= tiles.size() or bool(tiles[id]["solid"])

func item_name(id: String) -> String:
	return str(items.get(id, {}).get("name", id))

func sound(name: String) -> AudioStream:
	if not sfx.has(name):
		var p := "res://assets/audio/sfx/%s.wav" % name
		sfx[name] = load(p) if ResourceLoader.exists(p) else null
	return sfx[name]

func song(name: String) -> AudioStream:
	if not music.has(name):
		var p := "res://assets/audio/music/%s.wav" % name
		var s: AudioStream = load(p) if ResourceLoader.exists(p) else null
		if s is AudioStreamWAV:
			s.loop_mode = AudioStreamWAV.LOOP_FORWARD
			s.loop_begin = 0
			s.loop_end = int(s.get_length() * s.mix_rate)
		music[name] = s
	return music[name]
