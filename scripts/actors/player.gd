extends CharacterBody2D
## A courier. Each peer simulates its own player (client-authoritative movement
## keeps co-op responsive); the server resolves every hit and tells the owner.

const TEX := preload("res://assets/sprites/player.png")
const SPEED := 92.0
const DASH_SPEED := 270.0
const DASH_TIME := 0.14
const DASH_CD := 0.55
const MAX_ENERGY := 100.0

var world: Node
var slot := 0
var facing := 0  # sprite row: 0 down, 1 left, 2 right, 3 up
var frame_i := 0
var hp := 60.0
var energy := MAX_ENERGY
var downed := false
var flash := 0.0

var sprite: Sprite2D
var cam: Camera2D
var _aim := Vector2.DOWN
var _anim_t := 0.0
var _dash_t := 0.0
var _dash_cd := 0.0
var _melee_cd := 0.0
var _shot_cd := 0.0
var _invuln := 0.0
var _revive_t := 0.0
var _shake := 0.0

func setup(data: Dictionary, w: Node) -> void:
	world = w
	slot = data.slot
	position = data.pos

func _ready() -> void:
	collision_layer = 2
	collision_mask = 1
	motion_mode = CharacterBody2D.MOTION_MODE_FLOATING
	var cs := CollisionShape2D.new()
	var c := CircleShape2D.new()
	c.radius = 5
	cs.shape = c
	cs.position = Vector2(0, 3)
	add_child(cs)
	sprite = Sprite2D.new()
	sprite.texture = TEX
	sprite.hframes = 4
	sprite.vframes = 4
	sprite.modulate = Net.PLAYER_COLORS[slot % Net.PLAYER_COLORS.size()]
	add_child(sprite)
	var sync := MultiplayerSynchronizer.new()
	var cfg := SceneReplicationConfig.new()
	for prop in [":position", ":facing", ":frame_i", ":downed", ":flash", ":hp"]:
		var path := NodePath("." + prop)
		cfg.add_property(path)
		cfg.property_set_replication_mode(path,
			SceneReplicationConfig.REPLICATION_MODE_ALWAYS if prop in [":position", ":frame_i"] else SceneReplicationConfig.REPLICATION_MODE_ON_CHANGE)
	sync.replication_config = cfg
	add_child(sync)
	if is_multiplayer_authority():
		hp = GameState.max_hp()
		cam = Camera2D.new()
		cam.position_smoothing_enabled = true
		cam.position_smoothing_speed = 9.0
		add_child(cam)
		cam.make_current()
		_apply_cam_limits()

func _apply_cam_limits() -> void:
	if cam == null or world.map.is_empty():
		return
	cam.limit_left = 0
	cam.limit_top = 0
	cam.limit_right = int(world.map.grid[0].length()) * Db.TILE
	cam.limit_bottom = world.map.grid.size() * Db.TILE

func teleport(p: Vector2) -> void:
	position = p
	if cam:
		_apply_cam_limits()
		cam.reset_smoothing()

func shake(amount: float) -> void:
	_shake = max(_shake, amount)

func _process(delta: float) -> void:
	sprite.frame = facing * 4 + frame_i
	sprite.rotation = PI / 2 if downed else 0.0
	sprite.self_modulate = Color(3, 3, 3) if flash > 0.0 else Color.WHITE
	sprite.self_modulate.a = 0.5 if (_invuln > 0.0 and _dash_t <= 0.0 and int(_invuln * 20) % 2 == 0) else 1.0
	if cam:
		_shake = move_toward(_shake, 0.0, delta * 12.0)
		cam.offset = Vector2(randf_range(-_shake, _shake), randf_range(-_shake, _shake))

func _physics_process(delta: float) -> void:
	if not is_multiplayer_authority():
		return
	flash = max(0.0, flash - delta)
	_invuln = max(0.0, _invuln - delta)
	_dash_cd -= delta
	_melee_cd -= delta
	_shot_cd -= delta
	energy = min(MAX_ENERGY, energy + delta * (22.0 if GameState.has_implant("cell_regulator") else 14.0))
	if downed:
		velocity = Vector2.ZERO
		_check_revive(delta)
		return
	var busy: bool = world.ui_busy()
	var input := Vector2.ZERO if busy else Input.get_vector("move_left", "move_right", "move_up", "move_down")
	if _dash_t > 0.0:
		_dash_t -= delta
	else:
		velocity = input * SPEED * (1.12 if GameState.has_implant("kinetic_legs") else 1.0)
	if input != Vector2.ZERO:
		_aim = input.normalized()
		facing = _dir_row(_aim)
		_anim_t += delta * 9.0
		frame_i = int(_anim_t) % 4
	else:
		frame_i = 0
	move_and_slide()
	if busy:
		return
	if Input.is_action_just_pressed("dash") and _dash_cd <= 0.0:
		_dash_t = DASH_TIME
		_dash_cd = DASH_CD
		_invuln = max(_invuln, DASH_TIME + 0.05)
		velocity = _aim * DASH_SPEED
	if Input.is_action_pressed("attack") and _melee_cd <= 0.0:
		var w: Dictionary = Db.items.get(GameState.s.melee, {})
		_melee_cd = float(w.get("cooldown", 0.35))
		world.rpc_id(1, "request_melee", global_position, _aim, GameState.s.melee)
	if Input.is_action_pressed("shoot") and _shot_cd <= 0.0:
		var g: Dictionary = Db.items.get(GameState.s.weapon, {})
		var cost: float = float(g.get("energy", 6))
		if energy >= cost:
			energy -= cost
			_shot_cd = float(g.get("cooldown", 0.22))
			world.rpc_id(1, "request_shoot", global_position + _aim * 6, _aim, GameState.s.weapon)
	if Input.is_action_just_pressed("emp") and GameState.count("emp_grenade") > 0:
		world.rpc_id(1, "request_emp", global_position + _aim * 24)
	if Input.is_action_just_pressed("heal") and hp < GameState.max_hp():
		for it in ["noodle_bowl", "medkit"]:
			if GameState.count(it) > 0:
				world.rpc_id(1, "request_use", it)
				break
	if Input.is_action_just_pressed("interact"):
		var best: Node = null
		var best_d := 22.0
		for s in world.statics.get_children():
			if s.can_interact():
				var d: float = s.global_position.distance_to(global_position)
				if d < best_d:
					best_d = d
					best = s
		if best:
			best.interact(self)

static func _dir_row(v: Vector2) -> int:
	if abs(v.x) > abs(v.y):
		return 2 if v.x > 0 else 1
	return 0 if v.y > 0 else 3

func _check_revive(delta: float) -> void:
	var helped := false
	for p in world.all_players():
		if p != self and not p.downed and p.global_position.distance_to(global_position) < 20:
			helped = true
	_revive_t = _revive_t + delta if helped else 0.0
	if _revive_t > 1.8:
		revive(0.5)

@rpc("any_peer", "call_local", "reliable")
func take_damage(amount: float, from: Vector2) -> void:
	if not is_multiplayer_authority() or downed or _invuln > 0.0:
		return
	var sender := multiplayer.get_remote_sender_id()
	if sender != 1 and sender != 0:
		return
	if GameState.has_implant("dermal_plating"):
		amount *= 0.85
	hp -= amount
	flash = 0.12
	_invuln = 0.45
	shake(2.5)
	velocity = (global_position - from).normalized() * 120.0
	_dash_t = 0.08
	if hp <= 0.0:
		hp = 0.0
		downed = true
		_revive_t = 0.0
		if not Net.is_online():
			get_tree().create_timer(1.6).timeout.connect(_solo_respawn)

func _solo_respawn() -> void:
	if not downed:
		return
	GameState.add_credits(-int(GameState.s.credits * 0.1))
	GameState.toast.emit("쓰러졌다… 체크포인트에서 다시 일어난다.")
	revive(1.0)
	world._load_map(GameState.s.map, GameState.s.spawn)

@rpc("any_peer", "call_local", "reliable")
func revive(frac: float) -> void:
	if not is_multiplayer_authority():
		return
	downed = false
	hp = GameState.max_hp() * frac
	_invuln = 1.5

@rpc("any_peer", "call_local", "reliable")
func heal(amount: int) -> void:
	if is_multiplayer_authority() and not downed:
		hp = min(float(GameState.max_hp()), hp + amount)
