extends Node
## Headless end-to-end smoke test, launched by main.gd with a user arg:
##   godot --headless --path . -- --smoke=solo
##   godot --headless --path . -- --smoke=host   (then, in a 2nd process)
##   godot --headless --path . -- --smoke=join
## solo: visits every map in chapters.json, fires weapons, kills what it can,
## and checks the world stays alive. host/join: checks both peers see 2 players.
## Prints SMOKE PASS / SMOKE FAIL and exits with 0 / 1.

var mode := "solo"
var main: Node
var _t := 0.0
var _maps: Array = []
var _fail := ""

func _ready() -> void:
	main = get_parent()
	GameState.reset()
	for c in Db.chapters:
		for m in c.maps:
			if FileAccess.file_exists("res://data/maps/%s.map" % m):
				_maps.append(m)
	match mode:
		"solo": main._on_start("solo", false, "")
		"host": main._on_start("host", false, "")
		"join": main._on_start("join", false, "127.0.0.1")
	_run()

func _wait(sec: float) -> void:
	await get_tree().create_timer(sec).timeout

func _run() -> void:
	await _wait(1.0)
	if mode == "solo":
		await _solo()
	else:
		await _coop()
	if _fail.is_empty():
		print("SMOKE PASS (%s)" % mode)
		get_tree().quit(0)
	else:
		printerr("SMOKE FAIL (%s): %s" % [mode, _fail])
		get_tree().quit(1)

func _solo() -> void:
	var w: Node = main.world
	if w == null or w.local_player() == null:
		_fail = "no world/player after start"
		return
	for m in _maps:
		w.change_map(m, "")
		await _wait(0.3)
		var p: Node = w.local_player()
		if w.map.get("id") != m:
			_fail = "map did not load: " + m
			return
		for i in 6:
			w.request_shoot(p.global_position, Vector2.from_angle(i), "pulse_pistol")
			w.request_melee(p.global_position, Vector2.RIGHT, "shock_baton")
		await _wait(0.4)
		for e in w.entities.get_children():
			if e.has_method("hurt"):
				e.hurt(99999.0, Vector2.ZERO)
		await _wait(0.2)
		print("  map ok: %s (%d statics)" % [m, w.statics.get_child_count()])
	if GameState.s.xp <= 0:
		_fail = "killing enemies gave no xp"

func _coop() -> void:
	var deadline := 8.0
	while deadline > 0.0:
		if main.world and main.world.players.get_child_count() >= 2:
			await _wait(1.0)
			if mode == "join" and GameState.s.map.is_empty():
				_fail = "client got no state"
			return
		await _wait(0.25)
		deadline -= 0.25
	_fail = "never saw 2 players"
