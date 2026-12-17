extends Node2D
## One live game session. Builds the current map on every peer, runs enemies
## and projectiles on the server, and relays combat requests from players.
##
## Static map content (tiles, NPCs, doors, terminals, exits) is rebuilt from
## map data on each peer. Dynamic content (players, enemies, bullets, pickups)
## goes through the two MultiplayerSpawners so late joiners get it too.

signal quit_requested

const Player := preload("res://scripts/actors/player.gd")
const Enemy := preload("res://scripts/actors/enemy.gd")
const Projectile := preload("res://scripts/actors/projectile.gd")
const Pickup := preload("res://scripts/actors/pickup.gd")
const Interactable := preload("res://scripts/actors/interactable.gd")
const Fx := preload("res://scripts/actors/fx.gd")
const Hud := preload("res://scripts/ui/hud.gd")

const TILES_TEX := preload("res://assets/sprites/tiles.png")

var map: Dictionary = {}
var tiles: TileMapLayer
var solids: StaticBody2D
var statics: Node2D
var players: Node2D
var entities: Node2D
var fx_layer: Node2D
var hud: CanvasLayer
var _uid := 0
var _exit_cooldown := 0.0
var _all_down_timer := 0.0

func _ready() -> void:
	tiles = TileMapLayer.new()
	tiles.tile_set = _make_tileset()
	add_child(tiles)
	solids = StaticBody2D.new()
	solids.collision_layer = 1
	add_child(solids)
	statics = _layer("Statics")
	entities = _layer("Entities")
	players = _layer("Players")
	fx_layer = _layer("Fx")
	for pair in [[players, "PlayerSpawner"], [entities, "EntitySpawner"]]:
		var sp := MultiplayerSpawner.new()
		sp.name = pair[1]
		sp.spawn_function = _spawn
		add_child(sp)
		sp.spawn_path = sp.get_path_to(pair[0])
	hud = Hud.new()
	hud.world = self
	add_child(hud)
	Net.peer_left.connect(_on_peer_left)
	GameState.flag_set.connect(func(_k): _refresh_statics())
	if multiplayer.is_server():
		_load_map(GameState.s.map, GameState.s.spawn)
		_spawn_player_for(1)
	else:
		rpc_id(1, "_request_join", Net.player_name)

func _layer(n: String) -> Node2D:
	var l := Node2D.new()
	l.name = n
	l.y_sort_enabled = true
	add_child(l)
	return l

func _make_tileset() -> TileSet:
	var ts := TileSet.new()
	ts.tile_size = Vector2i(Db.TILE, Db.TILE)
	var src := TileSetAtlasSource.new()
	src.texture = TILES_TEX
	src.texture_region_size = Vector2i(Db.TILE, Db.TILE)
	var cols := TILES_TEX.get_width() / Db.TILE
	for i in cols * (TILES_TEX.get_height() / Db.TILE):
		src.create_tile(Vector2i(i % cols, i / cols))
	ts.add_source(src, 0)
	return ts

# ---------------- session ----------------

@rpc("any_peer", "reliable")
func _request_join(_pname: String) -> void:
	var id := multiplayer.get_remote_sender_id()
	GameState._broadcast()
	rpc_id(id, "_load_map", GameState.s.map, GameState.s.spawn)
	_spawn_player_for(id)

func _spawn_player_for(id: int) -> void:
	if players.has_node("P%d" % id):
		return
	var pos := spawn_point(GameState.s.spawn, Net.slot_of(id))
	players.get_node("../PlayerSpawner").spawn({"kind": "player", "peer": id, "slot": Net.slot_of(id), "pos": pos})

func _on_peer_left(id: int) -> void:
	if multiplayer.is_server() and players.has_node("P%d" % id):
		players.get_node("P%d" % id).queue_free()

func local_player() -> Node:
	return players.get_node_or_null("P%d" % multiplayer.get_unique_id())

func all_players() -> Array:
	return players.get_children().filter(func(p): return not p.is_queued_for_deletion())

func ui_busy() -> bool:
	return hud.is_busy()

# ---------------- spawning ----------------

func _spawn(data: Dictionary) -> Node:
	var n: Node
	match data.kind:
		"player":
			n = Player.new()
			n.name = "P%d" % data.peer
			n.setup(data, self)
			n.set_multiplayer_authority(data.peer)
			return n
		"enemy":
			n = Enemy.new()
		"bullet":
			n = Projectile.new()
		"pickup":
			n = Pickup.new()
	n.name = data.name
	n.setup(data, self)
	return n

func spawn_entity(data: Dictionary) -> Node:
	_uid += 1
	data["name"] = "%s_%d" % [data.kind, _uid]
	return get_node("EntitySpawner").spawn(data)

# ---------------- maps ----------------

func change_map(id: String, spawn := "") -> void:
	if not multiplayer.is_server():
		return
	GameState.s.map = id
	GameState.s.spawn = spawn
	var ch := Db.chapter_of_map(id)
	if not ch.is_empty():
		GameState.s.chapter = int(ch.id)
	GameState.event("reach", id)
	GameState.save()
	rpc("_load_map", id, spawn)

@rpc("authority", "reliable", "call_local")
func _load_map(id: String, spawn: String) -> void:
	map = Db.get_map(id)
	if map.is_empty():
		return
	tiles.clear()
	for c in solids.get_children():
		c.queue_free()
	for c in statics.get_children():
		c.queue_free()
	if multiplayer.is_server():
		for c in entities.get_children():
			c.queue_free()
	var floor_tile: int = Db.LEGEND.get(map.floor, 0)
	var grid: Array = map.grid
	for y in grid.size():
		var row: String = grid[y]
		var run_start := -1
		for x in row.length() + 1:
			var ch := row[x] if x < row.length() else " "
			var t: int = Db.LEGEND.get(ch, floor_tile)
			if x < row.length():
				tiles.set_cell(Vector2i(x, y), 0, Vector2i(t % 8, t / 8))
				_place_glyph(ch, x, y)
			var solid := t in Db.SOLID_TILES and x < row.length()
			if solid and run_start < 0:
				run_start = x
			elif not solid and run_start >= 0:
				_add_wall(run_start, x, y)
				run_start = -1
	_exit_cooldown = 1.0
	_refresh_statics()
	var me := local_player()
	if me:
		me.teleport(spawn_point(spawn, Net.slot_of(multiplayer.get_unique_id())))
	hud.on_map_loaded(map)

func _add_wall(x0: int, x1: int, y: int) -> void:
	var cs := CollisionShape2D.new()
	var r := RectangleShape2D.new()
	r.size = Vector2((x1 - x0) * Db.TILE, Db.TILE)
	cs.shape = r
	cs.position = Vector2((x0 + x1) * Db.TILE / 2.0, y * Db.TILE + Db.TILE / 2.0)
	solids.add_child(cs)

func _place_glyph(ch: String, x: int, y: int) -> void:
	var pos := Vector2(x, y) * Db.TILE + Vector2(8, 8)
	if map.markers.has(ch):
		var mk: Dictionary = map.markers[ch].duplicate()
		if mk.type == "boss" or mk.type == "spawn":
			if mk.type == "boss" and multiplayer.is_server() and not GameState.flag("boss_" + mk.args[0]):
				_spawn_enemy(mk.args[0], pos, mk)
			return
		var it := Interactable.new()
		it.setup(mk, ch, pos, self)
		statics.add_child(it)
	elif Db.ENEMY_GLYPHS.has(ch) and multiplayer.is_server():
		_spawn_enemy(Db.ENEMY_GLYPHS[ch], pos, {})

func _spawn_enemy(type: String, pos: Vector2, mk: Dictionary) -> void:
	var req: String = mk.get("req", "")
	if not GameState.check(req):
		return
	spawn_entity({"kind": "enemy", "type": type, "pos": pos, "scale": party_scale()})

func party_scale() -> float:
	return 1.0 + 0.55 * max(0, all_players().size() - 1)

## Marker char for spawns; default is the first "P" in the grid.
func spawn_point(marker: String, slot: int) -> Vector2:
	var want := marker if not marker.is_empty() else "P"
	for y in map.get("grid", []).size():
		var x: int = map.grid[y].find(want)
		if x >= 0:
			return Vector2(x, y) * Db.TILE + Vector2(8, 8) + Vector2((slot % 2) * 14 - 7, (slot / 2) * 14)
	return Vector2(40, 40)

func _refresh_statics() -> void:
	for s in statics.get_children():
		s.refresh()

# ---------------- server loop ----------------

func _physics_process(delta: float) -> void:
	if not multiplayer.is_server() or map.is_empty():
		return
	_exit_cooldown -= delta
	var ps := all_players()
	if ps.is_empty():
		return
	if ps.all(func(p): return p.downed):
		_all_down_timer += delta
		if _all_down_timer > 2.5:
			_all_down_timer = 0.0
			GameState.add_credits(-int(GameState.s.credits * 0.1))
			GameState._say("모두 쓰러졌다. 마지막 체크포인트로 돌아간다.")
			for p in ps:
				p.rpc_id(p.get_multiplayer_authority(), "revive", 1.0)
			rpc("_load_map", GameState.s.map, GameState.s.spawn)
	else:
		_all_down_timer = 0.0

func try_exit(it: Node) -> void:
	# Called on the server when any player stands on an exit.
	if _exit_cooldown > 0.0:
		return
	_exit_cooldown = 1.0
	change_map(it.marker.args[0], it.marker.args[1] if it.marker.args.size() > 1 else "")

# ---------------- combat requests ----------------

func weapon_def(id: String) -> Dictionary:
	return Db.items.get(id, {})

@rpc("any_peer", "call_local", "reliable")
func request_shoot(pos: Vector2, dir: Vector2, weapon: String) -> void:
	if not multiplayer.is_server():
		return
	var w := weapon_def(weapon)
	var pellets := int(w.get("pellets", 1))
	for i in pellets:
		var spread: float = w.get("spread", 0.0)
		var a: float = dir.angle() + (randf_range(-spread, spread) if pellets == 1 else lerp(-spread, spread, i / max(1.0, pellets - 1.0)))
		spawn_entity({"kind": "bullet", "team": "player", "pos": pos, "vel": Vector2.from_angle(a) * float(w.get("speed", 260)),
			"dmg": float(w.get("damage", 8)) * GameState.damage_mult(), "pierce": w.get("pierce", false), "frame": 0})

@rpc("any_peer", "call_local", "reliable")
func request_melee(pos: Vector2, dir: Vector2, weapon: String) -> void:
	if not multiplayer.is_server():
		return
	var w := weapon_def(weapon)
	var reach: float = w.get("range", 20.0)
	var dmg: float = float(w.get("damage", 14)) * GameState.damage_mult()
	for e in entities.get_children():
		if e is Enemy and not e.dead:
			var to: Vector2 = e.global_position - pos
			if to.length() < reach + e.radius and (to.length() < 6 or to.normalized().dot(dir) > 0.25):
				e.hurt(dmg, dir * float(w.get("knockback", 90)))
	rpc("fx", "slash", pos + dir * 10, dir.angle())

@rpc("any_peer", "call_local", "reliable")
func request_emp(pos: Vector2) -> void:
	if not multiplayer.is_server() or GameState.count("emp_grenade") <= 0:
		return
	GameState.add_item("emp_grenade", -1)
	for e in entities.get_children():
		if e is Enemy and not e.dead and e.global_position.distance_to(pos) < 64:
			e.hurt(30.0 * GameState.damage_mult(), Vector2.ZERO)
			e.stun(e.def.get("emp_stun", 2.0))
		elif e is Projectile and e.team == "enemy" and e.global_position.distance_to(pos) < 64:
			e.queue_free()
	rpc("fx", "emp", pos, 0.0)

@rpc("any_peer", "call_local", "reliable")
func request_use(item: String) -> void:
	if not multiplayer.is_server() or GameState.count(item) <= 0:
		return
	var heal: int = int(Db.items.get(item, {}).get("heal", 0))
	if heal <= 0:
		return
	GameState.add_item(item, -1)
	var p := players.get_node_or_null("P%d" % multiplayer.get_remote_sender_id())
	if p:
		p.rpc_id(p.get_multiplayer_authority(), "heal", heal)

func hit_player(p: Node, dmg: float, from: Vector2) -> void:
	p.rpc_id(p.get_multiplayer_authority(), "take_damage", dmg, from)

@rpc("authority", "call_local", "unreliable")
func fx(kind: String, pos: Vector2, rot: float) -> void:
	var f := Fx.new()
	f.setup(kind, pos, rot)
	fx_layer.add_child(f)

@rpc("authority", "call_local", "reliable")
func shake(amount: float) -> void:
	var me := local_player()
	if me:
		me.shake(amount)

## Server: enemy died. Rewards are party-wide.
func on_enemy_killed(e: Node) -> void:
	var d: Dictionary = e.def
	GameState.add_xp(int(d.get("xp", 5)))
	GameState.event("kill", e.type)
	var cr := int(d.get("credits", 0))
	if cr > 0:
		spawn_entity({"kind": "pickup", "item": "credits", "amount": cr, "pos": e.global_position})
	for drop in d.get("drops", []):
		if randf() < float(drop.chance):
			spawn_entity({"kind": "pickup", "item": drop.item, "amount": 1, "pos": e.global_position + Vector2(randf_range(-6, 6), randf_range(-6, 6))})
	if d.get("boss", false):
		GameState.set_flag("boss_" + e.type)
		shake(6.0)
		if d.has("on_defeat"):
			GameState.set_flag(d.on_defeat)
		GameState.save()

@rpc("authority", "call_local", "reliable")
func remote_dialogue(id: String) -> void:
	open_dialogue(id)

@rpc("authority", "call_local", "reliable")
func remote_ending() -> void:
	GameState.save()
	show_ending()

func open_dialogue(id: String, npc_id := "") -> void:
	hud.open_dialogue(id, npc_id)

func show_ending() -> void:
	hud.show_ending()
