extends CharacterBody2D
## Enemies and bosses. AI runs on the server only; clients see synced position,
## frame and hp. Behaviour is chosen by the "ai" field in data/enemies.json.

const SHEETS := {
	"enemies": preload("res://assets/sprites/enemies.png"),
	"bosses": preload("res://assets/sprites/bosses.png"),
}

var world: Node
var type := ""
var def: Dictionary = {}
var hp := 10.0
var max_hp := 10.0
var dead := false
var frame_i := 0
var flash := 0.0
var tele := 0.0  # >0 while winding up an attack (drawn as a red tint)
var radius := 6.0
var phase := 0

var sprite: Sprite2D
var _t := 0.0
var _cd := 1.0
var _stun := 0.0
var _state := "idle"
var _state_t := 0.0
var _home := Vector2.ZERO
var _target: Node = null
var _knock := Vector2.ZERO
var _charge_dir := Vector2.ZERO
var _pattern_i := 0

func setup(data: Dictionary, w: Node) -> void:
	world = w
	type = data.type
	def = Db.enemies.get(type, {})
	position = data.pos
	_home = data.pos
	max_hp = float(def.get("hp", 10)) * float(data.get("scale", 1.0))
	hp = max_hp
	radius = float(def.get("radius", 6))

func _ready() -> void:
	collision_layer = 4
	collision_mask = 1
	motion_mode = CharacterBody2D.MOTION_MODE_FLOATING
	var cs := CollisionShape2D.new()
	var c := CircleShape2D.new()
	c.radius = radius
	cs.shape = c
	add_child(cs)
	sprite = Sprite2D.new()
	var sheet: String = def.get("sheet", "enemies")
	sprite.texture = SHEETS[sheet]
	sprite.hframes = 4
	sprite.vframes = sprite.texture.get_height() / (32 if sheet == "bosses" else 16)
	sprite.frame = int(def.get("row", 0)) * 4
	sprite.scale = Vector2.ONE * float(def.get("sprite_scale", 1.0))
	add_child(sprite)
	var sync := MultiplayerSynchronizer.new()
	var cfg := SceneReplicationConfig.new()
	for prop in [":position", ":frame_i", ":hp", ":flash", ":tele", ":dead"]:
		var path := NodePath("." + prop)
		cfg.add_property(path)
		cfg.property_set_replication_mode(path,
			SceneReplicationConfig.REPLICATION_MODE_ALWAYS if prop == ":position" else SceneReplicationConfig.REPLICATION_MODE_ON_CHANGE)
	sync.replication_config = cfg
	add_child(sync)
	_cd = randf_range(0.6, 1.4)

func _process(delta: float) -> void:
	_t += delta
	if multiplayer.is_server():
		frame_i = int(_t * float(def.get("anim_fps", 6))) % 4
	sprite.frame = int(def.get("row", 0)) * 4 + frame_i
	if flash > 0.0:
		sprite.self_modulate = Color(4, 4, 4)
	elif tele > 0.0:
		sprite.self_modulate = Color(1.8, 0.5, 0.6)
	else:
		sprite.self_modulate = Color.WHITE
	sprite.flip_h = _target != null and _target.global_position.x < global_position.x and def.get("flip", true)
	visible = not dead
	if def.get("boss", false):
		queue_redraw()

func _draw() -> void:
	if def.get("boss", false) and not dead:
		draw_rect(Rect2(-20, -26, 40, 3), Color(0, 0, 0, 0.7))
		draw_rect(Rect2(-20, -26, 40 * hp / max_hp, 3), Color("ff3d7f"))

func _physics_process(delta: float) -> void:
	if not multiplayer.is_server() or dead:
		return
	flash = max(0.0, flash - delta)
	tele = max(0.0, tele - delta)
	_cd -= delta
	_state_t += delta
	if _stun > 0.0:
		_stun -= delta
		velocity = _knock
		_knock = _knock.move_toward(Vector2.ZERO, delta * 400)
		move_and_slide()
		return
	_target = _nearest_player()
	var v := Vector2.ZERO
	match def.get("ai", "melee"):
		"melee": v = _ai_melee(delta, false)
		"swarm": v = _ai_melee(delta, true)
		"shooter": v = _ai_shooter(delta)
		"turret": v = _ai_turret(delta)
		"brute": v = _ai_brute(delta)
		"boss": v = _ai_boss(delta)
	velocity = v + _knock
	_knock = _knock.move_toward(Vector2.ZERO, delta * 500)
	move_and_slide()

func _nearest_player() -> Node:
	var best: Node = null
	var best_d: float = def.get("aggro", 130.0)
	if _state != "idle":
		best_d *= 1.8
	for p in world.all_players():
		if p.downed:
			continue
		var d: float = p.global_position.distance_to(global_position)
		if d < best_d and (d < 40 or _can_see(p.global_position)):
			best_d = d
			best = p
	if best and _state == "idle":
		_state = "hunt"
	return best

func _can_see(to: Vector2) -> bool:
	var q := PhysicsRayQueryParameters2D.create(global_position, to, 1)
	return get_world_2d().direct_space_state.intersect_ray(q).is_empty()

func _to_target() -> Vector2:
	return (_target.global_position - global_position) if _target else Vector2.ZERO

# ---------------- behaviours ----------------

func _ai_melee(_delta: float, zigzag: bool) -> Vector2:
	if _target == null:
		return (_home - global_position).limit_length(1.0) * 30.0 if global_position.distance_to(_home) > 8 else Vector2.ZERO
	var to := _to_target()
	var speed: float = def.get("speed", 50)
	if _state == "windup":
		if _state_t > float(def.get("windup", 0.35)):
			if to.length() < radius + 12:
				world.hit_player(_target, def.get("damage", 8), global_position)
			_state = "hunt"
			_cd = def.get("attack_cd", 0.9)
		return Vector2.ZERO
	if to.length() < radius + 10 and _cd <= 0.0:
		_state = "windup"
		_state_t = 0.0
		tele = def.get("windup", 0.35)
		return Vector2.ZERO
	var dir := to.normalized()
	if zigzag:
		dir = dir.rotated(sin(_t * 9.0) * 0.8)
	return dir * speed

func _ai_shooter(_delta: float) -> Vector2:
	if _target == null:
		return Vector2.ZERO
	var to := _to_target()
	var want: float = def.get("range", 80.0)
	var speed: float = def.get("speed", 40)
	var v := Vector2.ZERO
	if to.length() > want + 15:
		v = to.normalized() * speed
	elif to.length() < want - 20:
		v = -to.normalized() * speed
	else:
		v = to.normalized().orthogonal() * speed * (1.0 if int(_t / 2.0) % 2 == 0 else -1.0)
	if _cd <= 0.0 and _can_see(_target.global_position):
		_fire_spread(to.angle(), int(def.get("shots", 1)), def.get("spread", 0.15))
		_cd = def.get("fire_cd", 1.4)
	return v

func _ai_turret(_delta: float) -> Vector2:
	if _target and _cd <= 0.0 and _can_see(_target.global_position):
		var burst: int = def.get("burst", 3)
		for i in burst:
			get_tree().create_timer(i * 0.12).timeout.connect(func():
				if is_instance_valid(self) and not dead and _target and is_instance_valid(_target):
					_fire(_to_target().angle()))
		_cd = def.get("fire_cd", 2.0)
	return Vector2.ZERO

func _ai_brute(_delta: float) -> Vector2:
	if _target == null:
		return Vector2.ZERO
	var to := _to_target()
	match _state:
		"windup":
			if _state_t > 0.6:
				_state = "charge"
				_state_t = 0.0
			return Vector2.ZERO
		"charge":
			if _state_t > 0.5 or get_slide_collision_count() > 0:
				_state = "hunt"
				_cd = def.get("attack_cd", 2.2)
				_ring(10, 0.0)
				world.shake(3.0)
				return Vector2.ZERO
			for p in world.all_players():
				if p.global_position.distance_to(global_position) < radius + 8:
					world.hit_player(p, def.get("damage", 14), global_position)
			return _charge_dir * 190.0
	if _cd <= 0.0 and to.length() < 110:
		_state = "windup"
		_state_t = 0.0
		tele = 0.6
		_charge_dir = to.normalized()
		return Vector2.ZERO
	return to.normalized() * float(def.get("speed", 28))

## Bosses cycle through the patterns listed for their current phase.
## Phases start at the hp fractions in def.phases (e.g. [1.0, 0.6, 0.3]).
func _ai_boss(_delta: float) -> Vector2:
	var phases: Array = def.get("phases", [1.0])
	var new_phase := 0
	for i in phases.size():
		if hp / max_hp <= float(phases[i]):
			new_phase = i
	if new_phase != phase:
		phase = new_phase
		_pattern_i = 0
		_cd = 1.2
		tele = 1.0
		world.shake(5.0)
		GameState._say(def.get("phase_lines", ["", "", "", ""])[min(phase, 3)])
		if def.has("summon") and phase > 0:
			for i in 2 + phase:
				world.spawn_entity({"kind": "enemy", "type": def.summon, "pos": global_position + Vector2.from_angle(i * TAU / (2 + phase)) * 30, "scale": 1.0})
	if _target == null:
		return Vector2.ZERO
	var to := _to_target()
	var patterns: Array = def.patterns[min(phase, def.patterns.size() - 1)]
	var pat: String = patterns[_pattern_i % patterns.size()]
	if _state == "charge":
		if _state_t > 0.55 or get_slide_collision_count() > 0:
			_state = "hunt"
			_ring(12, _t)
		for p in world.all_players():
			if p.global_position.distance_to(global_position) < radius + 8:
				world.hit_player(p, def.get("damage", 16), global_position)
		return _charge_dir * 210.0
	if _cd <= 0.0:
		_pattern_i += 1
		_cd = float(def.get("fire_cd", 1.6)) * (1.0 - 0.15 * phase)
		match pat:
			"aimed": _fire_spread(to.angle(), 3 + phase * 2, 0.35)
			"ring": _ring(14 + phase * 4, _t)
			"spiral":
				for i in 10 + phase * 4:
					get_tree().create_timer(i * 0.07).timeout.connect(func():
						if is_instance_valid(self) and not dead:
							_fire(_t * 4.0 + i * 0.55))
			"charge":
				_state = "charge"
				_state_t = 0.0
				_charge_dir = to.normalized()
				tele = 0.3
			"summon":
				if def.has("summon") and world.entities.get_child_count() < 40:
					for i in 2:
						world.spawn_entity({"kind": "enemy", "type": def.summon, "pos": global_position + Vector2(randf_range(-30, 30), randf_range(-30, 30)), "scale": 1.0})
	var speed: float = def.get("speed", 30)
	return to.normalized().orthogonal() * speed * (1.0 if int(_t / 3.0) % 2 == 0 else -1.0) + to.normalized() * speed * (0.6 if to.length() > 70 else -0.3)

# ---------------- shooting ----------------

func _fire(angle: float) -> void:
	world.spawn_entity({"kind": "bullet", "team": "enemy", "pos": global_position,
		"vel": Vector2.from_angle(angle) * float(def.get("bullet_speed", 110)),
		"dmg": float(def.get("bullet_damage", def.get("damage", 6))), "pierce": false, "frame": 1})

func _fire_spread(angle: float, n: int, spread: float) -> void:
	for i in n:
		_fire(angle + (0.0 if n == 1 else lerp(-spread, spread, float(i) / (n - 1))))

func _ring(n: int, offset: float) -> void:
	for i in n:
		_fire(offset + i * TAU / n)

# ---------------- damage ----------------

func hurt(amount: float, knock: Vector2) -> void:
	if dead:
		return
	hp -= amount
	flash = 0.08
	_knock = knock * float(def.get("knock_mult", 1.0))
	if _state == "idle":
		_state = "hunt"
	world.rpc("fx", "hit", global_position, 0.0)
	if hp <= 0.0:
		dead = true
		world.rpc("fx", "boom", global_position, 0.0)
		world.on_enemy_killed(self)
		get_tree().create_timer(0.1).timeout.connect(queue_free)

func stun(t: float) -> void:
	_stun = max(_stun, t * float(def.get("emp_mult", 1.0)))
