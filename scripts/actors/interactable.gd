extends Node2D
## Static map objects declared in a map's [markers] section. Built on every
## peer from map data; their state comes from GameState flags, so nothing here
## is replicated directly. See data/maps/README.md for marker syntax.

const TILES := preload("res://assets/sprites/tiles.png")
const NPCS := preload("res://assets/sprites/npcs.png")
const HackGame := preload("res://scripts/ui/hack_minigame.gd")

var marker: Dictionary
var glyph := ""
var world: Node
var kind := ""
var _sprite: Sprite2D
var _body: StaticBody2D
var _t := 0.0
var _armed := true

func setup(mk: Dictionary, ch: String, pos: Vector2, w: Node) -> void:
	marker = mk
	glyph = ch
	world = w
	kind = mk.type
	position = pos

func arg(i: int, fallback := "") -> String:
	var a: Array = marker.get("args", [])
	return a[i] if i < a.size() else fallback

func once_flag() -> String:
	return marker.get("flag", "%s:%s:%s" % [kind, world.map.id, glyph])

func _ready() -> void:
	_sprite = Sprite2D.new()
	match kind:
		"npc":
			_sprite.texture = NPCS
			_sprite.hframes = 2
			_sprite.vframes = 8
			_sprite.frame = int(arg(0, "0")) * 2
			_add_body(Vector2(10, 10))
		"terminal", "door", "chest", "checkpoint", "sign":
			_sprite.texture = TILES
			_sprite.hframes = 8
			_sprite.vframes = 3
			_sprite.frame = {"terminal": 9, "door": 8, "chest": 10, "checkpoint": 20, "sign": 21}[kind]
			if kind in ["terminal", "door", "chest", "sign"]:
				_add_body(Vector2(16, 16))
		_:
			_sprite = null
	if _sprite:
		add_child(_sprite)
	refresh()

func _add_body(size: Vector2) -> void:
	_body = StaticBody2D.new()
	_body.collision_layer = 1
	var cs := CollisionShape2D.new()
	var r := RectangleShape2D.new()
	r.size = size
	cs.shape = r
	_body.add_child(cs)
	add_child(_body)

func active() -> bool:
	return GameState.check(marker.get("req", ""))

func refresh() -> void:
	var on := active()
	match kind:
		"door":
			var open := GameState.check(marker.get("flag", "never"))
			visible = not open
			_set_solid(not open)
			return
		"chest":
			if _sprite:
				_sprite.modulate = Color(0.45, 0.45, 0.5) if GameState.flag(once_flag()) else Color.WHITE
		"terminal":
			if _sprite:
				_sprite.modulate = Color(0.5, 1.0, 0.7) if GameState.flag(marker.get("flag", "")) else Color.WHITE
	visible = on or kind in ["exit", "trigger"]
	_set_solid(on and _body != null)

func _set_solid(v: bool) -> void:
	if _body:
		_body.process_mode = Node.PROCESS_MODE_INHERIT if v else Node.PROCESS_MODE_DISABLED
		_body.collision_layer = 1 if v else 0

func can_interact() -> bool:
	if not active():
		return false
	match kind:
		"npc", "sign", "checkpoint": return true
		"terminal": return not GameState.flag(marker.get("flag", ""))
		"chest": return not GameState.flag(once_flag())
		"door": return visible and marker.has("hint")
	return false

func hint() -> String:
	match kind:
		"npc": return "대화"
		"terminal": return "해킹"
		"chest": return "열기"
		"checkpoint": return "저장·회복"
		"sign": return "살펴보기"
		"door": return "살펴보기"
	return ""

func interact(_player: Node) -> void:
	match kind:
		"npc":
			world.open_dialogue(arg(1), marker.get("id", arg(1)))
		"sign":
			world.open_dialogue(arg(0))
		"door":
			world.open_dialogue(marker.hint)
		"chest":
			GameState.set_flag(once_flag())
			GameState.add_item(arg(0), int(arg(1, "1")))
		"checkpoint":
			GameState.s.spawn = glyph
			_player.heal(9999)
			if multiplayer.is_server():
				GameState.save()
				GameState.toast.emit("저장했어. 체력이 회복됐다.")
			else:
				GameState.toast.emit("체력이 회복됐다. (저장은 호스트가 해)")
		"terminal":
			var g := HackGame.new()
			g.setup(int(arg(1, "4")), func(ok: bool):
				if ok:
					GameState.set_flag(marker.get("flag", "hack_" + arg(0)))
					GameState.event("hack", arg(0)))
			world.hud.open_panel(g)

func _physics_process(delta: float) -> void:
	_t += delta
	if _sprite and kind == "npc":
		_sprite.frame = int(arg(0, "0")) * 2 + (int(_t * 2.0) % 2)
	if not multiplayer.is_server() or kind not in ["exit", "trigger", "ending"]:
		return
	var on_me: bool = world.all_players().any(func(p): return not p.downed and p.global_position.distance_to(global_position) < 11)
	if not on_me:
		_armed = true
		return
	if not _armed:
		return
	_armed = false
	match kind:
		"exit":
			if active():
				world.try_exit(self)
			elif marker.has("locked"):
				world.rpc("remote_dialogue", marker.locked)
		"trigger":
			if active() and not GameState.flag(once_flag()):
				GameState.set_flag(once_flag())
				world.rpc("remote_dialogue", arg(0))
		"ending":
			if active():
				world.rpc("remote_ending")
