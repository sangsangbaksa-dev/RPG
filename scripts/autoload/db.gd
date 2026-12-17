extends Node
## Read-only game data. Everything content-related lives in res://data so
## chapters can be added without touching code.

const TILE := 16

var items: Dictionary = {}
var enemies: Dictionary = {}
var quests: Dictionary = {}
var chapters: Array = []
var shop: Array = []
var dialogue: Dictionary = {}
var _maps: Dictionary = {}

# Glyph -> tile index in tiles.png. Solid tiles block movement and bullets.
const LEGEND := {
	"#": 3, "M": 4, ".": 0, ",": 1, ":": 2, "~": 5, "\"": 6, "=": 7,
	"c": 10, "p": 11, "b": 12, "|": 13, "L": 14, "%": 15, "_": 16,
	"S": 17, "W": 18, "s": 19, "E": 20, "H": 21, "+": 22, " ": 23,
}
const SOLID_TILES := [3, 4, 5, 10, 11, 12, 13, 14, 15, 17, 18, 21, 23]
const ENEMY_GLYPHS := {
	"d": "drone", "t": "thug", "u": "turret", "a": "android", "r": "rat", "m": "mech",
}

func _ready() -> void:
	_register_inputs()
	items = _json("res://data/items.json")
	enemies = _json("res://data/enemies.json")
	chapters = _json("res://data/chapters.json").get("chapters", [])
	shop = _json("res://data/shop.json").get("stock", [])
	# Per-chapter files are merged so content can be authored in parallel.
	for f in DirAccess.get_files_at("res://data/dialogue"):
		if f.ends_with(".json"):
			dialogue.merge(_json("res://data/dialogue/" + f))
	for f in DirAccess.get_files_at("res://data/quests"):
		if f.ends_with(".json"):
			quests.merge(_json("res://data/quests/" + f))

func _json(path: String) -> Dictionary:
	var txt := FileAccess.get_file_as_string(path)
	if txt.is_empty():
		push_error("Db: missing " + path)
		return {}
	var parsed: Variant = JSON.parse_string(txt)
	if parsed == null:
		push_error("Db: bad JSON in " + path)
		return {}
	return parsed

## Parses res://data/maps/<id>.map. Format documented in data/maps/README.md.
func get_map(id: String) -> Dictionary:
	if _maps.has(id):
		return _maps[id]
	var path := "res://data/maps/%s.map" % id
	if not FileAccess.file_exists(path):
		push_error("Db: no map " + id)
		return {}
	var m := {"id": id, "name": id, "floor": ".", "markers": {}, "grid": [], "music": "", "dark": false}
	var section := "header"
	for raw in FileAccess.get_file_as_string(path).split("\n"):
		var line: String = raw.trim_suffix("\r")
		if line.begins_with("[") and line.ends_with("]"):
			section = line.substr(1, line.length() - 2)
			continue
		match section:
			"header":
				var kv := line.split(":", true, 1)
				if kv.size() == 2:
					var k := kv[0].strip_edges()
					var v := kv[1].strip_edges()
					m[k] = (v == "true") if k == "dark" else v
			"markers":
				if line.strip_edges().is_empty() or line.begins_with(";"):
					continue
				var parts := line.strip_edges().split(" ", false)
				var mk := {"type": parts[1]}
				var args: Array = []
				for p in parts.slice(2):
					if "=" in p:
						var a := p.split("=", true, 1)
						mk[a[0]] = a[1]
					else:
						args.append(p)
				mk["args"] = args
				m.markers[parts[0]] = mk
			"grid":
				if not line.is_empty():
					m.grid.append(line)
	_maps[id] = m
	return m

func chapter_of_map(map_id: String) -> Dictionary:
	for c in chapters:
		if map_id in c.get("maps", []):
			return c
	return {}

func line(id: String) -> Array:
	return dialogue.get(id, [])

func _register_inputs() -> void:
	var binds := {
		"move_up": [KEY_W, KEY_UP], "move_down": [KEY_S, KEY_DOWN],
		"move_left": [KEY_A, KEY_LEFT], "move_right": [KEY_D, KEY_RIGHT],
		"attack": [KEY_J], "shoot": [KEY_K], "dash": [KEY_SPACE],
		"interact": [KEY_E, KEY_ENTER], "emp": [KEY_Q], "swap": [KEY_TAB],
		"pause": [KEY_ESCAPE], "heal": [KEY_R],
	}
	var pad := {
		"attack": JOY_BUTTON_X, "shoot": JOY_BUTTON_RIGHT_SHOULDER, "dash": JOY_BUTTON_B,
		"interact": JOY_BUTTON_A, "emp": JOY_BUTTON_Y, "swap": JOY_BUTTON_LEFT_SHOULDER,
		"pause": JOY_BUTTON_START, "heal": JOY_BUTTON_BACK,
	}
	for action in binds:
		if not InputMap.has_action(action):
			InputMap.add_action(action, 0.25)
		for k in binds[action]:
			var e := InputEventKey.new()
			e.physical_keycode = k
			InputMap.action_add_event(action, e)
		if pad.has(action):
			var j := InputEventJoypadButton.new()
			j.button_index = pad[action]
			InputMap.action_add_event(action, j)
	var mouse := {"attack": MOUSE_BUTTON_LEFT, "shoot": MOUSE_BUTTON_RIGHT}
	for action in mouse:
		var mb := InputEventMouseButton.new()
		mb.button_index = mouse[action]
		InputMap.action_add_event(action, mb)
	var axes := {"move_left": [JOY_AXIS_LEFT_X, -1.0], "move_right": [JOY_AXIS_LEFT_X, 1.0],
		"move_up": [JOY_AXIS_LEFT_Y, -1.0], "move_down": [JOY_AXIS_LEFT_Y, 1.0]}
	for action in axes:
		var ja := InputEventJoypadMotion.new()
		ja.axis = axes[action][0]
		ja.axis_value = axes[action][1]
		InputMap.action_add_event(action, ja)
