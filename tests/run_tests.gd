extends SceneTree
## Data validation. Run: godot --headless --path . -s tests/run_tests.gd
## Checks every map, marker, dialogue, quest, item and enemy reference, and that
## every marker in a map is reachable on foot from its spawn points.
## Exit code 0 = pass, 1 = failures (printed).

var errors: Array = []
var Db: Node

func _initialize() -> void:
	Db = load("res://scripts/autoload/db.gd").new()
	Db._ready()
	var map_ids: Array = []
	for c in Db.chapters:
		map_ids.append_array(c.maps)
	for f in DirAccess.get_files_at("res://data/maps"):
		if f.ends_with(".map") and f.get_basename() not in map_ids:
			_err("map file %s not listed in chapters.json" % f)
	for id in map_ids:
		_check_map(id, map_ids)
	_check_quests()
	_check_dialogue()
	_check_enemies()
	if errors.is_empty():
		print("OK: %d maps, %d quests, %d dialogue ids, %d enemies" % [map_ids.size(), Db.quests.size(), Db.dialogue.size(), Db.enemies.size()])
		quit(0)
	else:
		for e in errors:
			printerr("FAIL: " + e)
		printerr("%d problem(s)" % errors.size())
		quit(1)

func _err(m: String) -> void:
	errors.append(m)

func _check_map(id: String, all: Array) -> void:
	if not FileAccess.file_exists("res://data/maps/%s.map" % id):
		_err("missing map file " + id)
		return
	var m: Dictionary = Db.get_map(id)
	var g: Array = m.grid
	if g.is_empty():
		_err(id + ": empty grid")
		return
	var w: int = g[0].length()
	for y in g.size():
		if g[y].length() != w:
			_err("%s: row %d is %d wide, expected %d (run tools/pad_maps.py)" % [id, y, g[y].length(), w])
	var used := {}
	for y in g.size():
		for x in g[y].length():
			var ch: String = g[y][x]
			if Db.LEGEND.has(ch) or Db.ENEMY_GLYPHS.has(ch):
				continue
			if ch == "P" or m.markers.has(ch):
				used[ch] = Vector2i(x, y)
			else:
				_err("%s: unknown glyph '%s' at %d,%d" % [id, ch, x, y])
	for k in m.markers:
		var mk: Dictionary = m.markers[k]
		if not used.has(k):
			_err("%s: marker %s declared but not placed" % [id, k])
		_check_req(id + " marker " + k, mk.get("req", ""))
		match mk.type:
			"npc":
				_need_dialogue(id + " npc " + k, mk.args[1] if mk.args.size() > 1 else "")
			"sign":
				_need_dialogue(id + " sign " + k, mk.args[0] if mk.args.size() > 0 else "")
			"trigger":
				_need_dialogue(id + " trigger " + k, mk.args[0] if mk.args.size() > 0 else "")
			"exit":
				var target: String = mk.args[0] if mk.args.size() > 0 else ""
				if target not in all:
					_err("%s: exit %s -> unknown map '%s'" % [id, k, target])
				elif mk.args.size() > 1 and FileAccess.file_exists("res://data/maps/%s.map" % target):
					var tm: Dictionary = Db.get_map(target)
					if not tm.markers.has(mk.args[1]) or tm.markers[mk.args[1]].type != "spawn":
						if not "".join(tm.grid).contains(mk.args[1]):
							_err("%s: exit %s -> %s has no spawn '%s'" % [id, k, target, mk.args[1]])
				if mk.has("locked"):
					_need_dialogue(id + " exit lock", mk.locked)
			"door":
				if mk.has("hint"):
					_need_dialogue(id + " door hint", mk.hint)
			"chest":
				if not Db.items.has(mk.args[0]):
					_err("%s: chest %s unknown item %s" % [id, k, mk.args[0]])
			"boss":
				if not Db.enemies.has(mk.args[0]):
					_err("%s: unknown boss %s" % [id, mk.args[0]])
			"terminal", "checkpoint", "spawn", "ending":
				pass
			_:
				_err("%s: marker %s has unknown type %s" % [id, k, mk.type])
	# Reachability: flood fill from P/spawns, doors count as passable.
	var starts: Array = []
	for k in used:
		if k == "P" or m.markers.get(k, {}).get("type", "") == "spawn":
			starts.append(used[k])
	if starts.is_empty():
		_err(id + ": no spawn point (P or spawn marker)")
		return
	var seen := {}
	var stack: Array = starts.duplicate()
	while not stack.is_empty():
		var p: Vector2i = stack.pop_back()
		if seen.has(p) or p.y < 0 or p.y >= g.size() or p.x < 0 or p.x >= w:
			continue
		var ch: String = g[p.y][p.x]
		var t: int = Db.LEGEND.get(ch, -1)
		if t in Db.SOLID_TILES:
			continue
		seen[p] = true
		var mk_t: String = m.markers.get(ch, {}).get("type", "")
		if mk_t in ["npc", "terminal", "chest", "sign"] and p not in starts:
			continue  # solid object: reachable to touch, not to walk through
		for d in [Vector2i.LEFT, Vector2i.RIGHT, Vector2i.UP, Vector2i.DOWN]:
			stack.append(p + d)
	for k in used:
		var p: Vector2i = used[k]
		var near := seen.has(p)
		for d in [Vector2i.LEFT, Vector2i.RIGHT, Vector2i.UP, Vector2i.DOWN]:
			near = near or seen.has(p + d)
		if not near:
			_err("%s: marker '%s' at %d,%d is unreachable" % [id, k, p.x, p.y])

func _need_dialogue(where: String, id: String) -> void:
	if not Db.dialogue.has(id):
		_err("%s: missing dialogue '%s'" % [where, id])

func _check_req(where: String, req: String) -> void:
	for part in req.split(",", false):
		var p := part.trim_prefix("!")
		if p.begins_with("item:") and not Db.items.has(p.substr(5)):
			_err("%s: req unknown item %s" % [where, p])
		if p.begins_with("quest:") and not Db.quests.has(p.split(":")[1]):
			_err("%s: req unknown quest %s" % [where, p])

func _check_quests() -> void:
	var kinds := ["kill", "talk", "reach", "collect", "hack"]
	for id in Db.quests:
		var q: Dictionary = Db.quests[id]
		if q.get("steps", []).is_empty():
			_err("quest %s has no steps" % id)
		for s in q.get("steps", []):
			if s.type not in kinds:
				_err("quest %s: bad step type %s" % [id, s.type])
			if s.type == "kill" and s.target != "*" and not Db.enemies.has(s.target):
				_err("quest %s: kill unknown enemy %s" % [id, s.target])
			if s.type == "collect" and not Db.items.has(s.target):
				_err("quest %s: collect unknown item %s" % [id, s.target])
			if s.type == "reach" and Db.chapter_of_map(s.target).is_empty():
				_err("quest %s: reach unknown map %s" % [id, s.target])
		if q.has("next") and not Db.quests.has(q.next):
			_err("quest %s: next quest %s missing" % [id, q.next])
		for it in q.get("reward", {}).get("items", {}):
			if not Db.items.has(it):
				_err("quest %s: reward unknown item %s" % [id, it])

func _check_dialogue() -> void:
	for id in Db.dialogue:
		if id.begins_with("_"):
			continue
		var d: Variant = Db.dialogue[id]
		if typeof(d) == TYPE_DICTIONARY:
			for v in d.get("variants", []):
				_need_dialogue("variant of " + id, v.id)
				_check_req("dialogue " + id, v.get("req", ""))
			continue
		for ln in d:
			if not ln.has("text"):
				_err("dialogue %s: line without text" % id)
			_check_req("dialogue " + id, ln.get("req", ""))
			var acts: Array = ln.get("do", []).duplicate()
			for ch in ln.get("choices", []):
				acts.append_array(ch.get("do", []))
				_check_req("dialogue %s choice" % id, ch.get("req", ""))
				if ch.has("goto"):
					_need_dialogue("dialogue %s goto" % id, ch.goto)
			for a in acts:
				var p: PackedStringArray = String(a).split(":")
				if p[0] in ["give", "take"] and not Db.items.has(p[1]):
					_err("dialogue %s: unknown item %s" % [id, p[1]])
				if p[0] == "quest" and not Db.quests.has(p[1]):
					_err("dialogue %s: unknown quest %s" % [id, p[1]])
				if p[0] == "map" and Db.chapter_of_map(p[1]).is_empty():
					_err("dialogue %s: unknown map %s" % [id, p[1]])

func _check_enemies() -> void:
	for id in Db.enemies:
		var e: Dictionary = Db.enemies[id]
		if e.get("ai") == "boss" and e.get("patterns", []).is_empty():
			_err("boss %s has no patterns" % id)
		if e.has("summon") and not Db.enemies.has(e.summon):
			_err("enemy %s summons unknown %s" % [id, e.summon])
