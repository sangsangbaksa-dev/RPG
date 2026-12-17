extends Node2D
# 지도 한 장과 그 위의 모든 것. 혼자/같은 화면/호스트는 직접 계산하고,
# 온라인 손님은 호스트가 보낸 상태를 그대로 그린다.

const TS := 16
const PlayerScript := preload("res://scripts/player.gd")
const EnemyScript := preload("res://scripts/enemy.gd")

var ui: Node
var map := {}
var grid: PackedInt32Array = PackedInt32Array()
var w := 0
var h := 0
var players: Array = []
var enemies: Array = []
var npcs: Array = []        # {data, node, pos}
var chests: Array = []      # {data, node}
var bullets: Array = []     # {pos, vel, dmg, mine, life}
var fx: Array = []          # {pos, f0, n, t, spd}
var fired_triggers := {}
var ents: Node2D
var cam: Camera2D
var next_uid := 1
var remote := false         # 온라인 손님이면 true
var entry_pos := Vector2.ZERO
var exit_lock := 0.0
var _last_dt := 1.0 / 60.0

# 도입 전투: 새 게임을 켜자마자 물빛동 데크에 쥐드론이 몰려온다. 조작은 싸우면서 익힌다.
const PROLOGUE_WAVES := [
	{"hint": "쥐드론이 데크로 올라온다! J로 렌치를 휘둘러라.", "foes": ["rat_drone", "rat_drone", "rat_drone"]},
	{"hint": "더 온다. K로 펄스 권총, L로 옆으로 빠져라.", "foes": ["rat_drone", "rat_drone", "scrap_bot", "scrap_bot"]},
	{"hint": "고철 로봇까지 끌고 왔다. 버텨!", "foes": ["scrap_bot", "rat_drone", "rat_drone", "scrap_bot", "rat_drone"]},
]
var prologue_wave := -1
var prologue_wait := 0.0

func start_prologue() -> void:
	prologue_wave = 0
	prologue_wait = 0.6

func _tick_prologue(delta: float) -> void:
	if prologue_wave < 0 or not enemies.is_empty():
		return
	prologue_wait -= delta
	if prologue_wait > 0:
		return
	if prologue_wave >= PROLOGUE_WAVES.size():
		prologue_wave = -1
		G.set_flag("prologue_done")
		heal_all()
		if ui: ui.prologue_done()
		return
	var w: Dictionary = PROLOGUE_WAVES[prologue_wave]
	if ui: ui.flash(str(w["hint"]))
	var center: Vector2 = players[0].position
	var n: int = w["foes"].size()
	for i in n:
		var ang := TAU * float(i) / n + randf() * 0.4
		var pos := center
		for r in [70.0, 56.0, 44.0, 32.0]:
			var cand: Vector2 = center + Vector2(cos(ang), sin(ang)) * r
			if not solid_px(cand) and not solid_px(cand + Vector2(0, -6)):
				pos = cand
				break
		var e := spawn_enemy(str(w["foes"][i]), pos, 1.0 if players.size() == 1 else 1.5, next_uid)
		next_uid += 1
		e.aggro = true
	prologue_wave += 1
	prologue_wait = 1.2
var snap_t := 0.0
var tiles_tex: Texture2D
var fx_tex: Texture2D

var bot := false   # 자동 플레이 점검용: 입력을 밖에서 넣는다

func _ready() -> void:
	tiles_tex = DB.texture("tiles.png")
	fx_tex = DB.texture("fx.png")
	ents = Node2D.new()
	ents.y_sort_enabled = true
	add_child(ents)
	cam = Camera2D.new()
	add_child(cam)
	cam.make_current()

# ---------- 지도 ----------
func load_map(id: String, tile_pos: Vector2i) -> void:
	for p in players:
		if p.get_parent() == ents:
			ents.remove_child(p)
	for c in ents.get_children():
		c.queue_free()
	enemies.clear(); npcs.clear(); chests.clear(); bullets.clear(); fx.clear()
	fired_triggers.clear()
	map = DB.map(id)
	G.map_id = id
	var rows: Array = map["rows"]
	h = rows.size()
	w = str(rows[0]).length()
	grid.resize(w * h)
	for y in h:
		var r: String = rows[y]
		for x in w:
			grid[y * w + x] = int(DB.char_to_id.get(r[x], 0))
	queue_redraw()
	cam.limit_left = 0; cam.limit_top = 0
	cam.limit_right = max(w * TS, 320); cam.limit_bottom = max(h * TS, 180)
	entry_pos = tile_center(tile_pos)
	G.map_pos = tile_pos
	# 플레이어
	var want := 1 if G.players == 1 else 2
	while players.size() < want:
		var p := PlayerScript.new()
		p.setup(players.size())
		players.append(p)
	for i in players.size():
		var p: Node2D = players[i]
		if p.get_parent():
			p.get_parent().remove_child(p)
		ents.add_child(p)
		p.position = entry_pos + Vector2(i * 10, 0)
	# NPC
	for n in map.get("npcs", []):
		var s := Sprite2D.new()
		s.texture = DB.texture("chars/%s.png" % n["sprite"])
		s.hframes = 3; s.vframes = 4
		s.offset = Vector2(0, -8)
		s.position = tile_center(Vector2i(int(n["x"]), int(n["y"])))
		ents.add_child(s)
		var mark := Sprite2D.new()
		mark.texture = fx_tex; mark.hframes = 18; mark.frame = 13
		mark.position = Vector2(0, -22)
		mark.visible = false
		s.add_child(mark)
		npcs.append({"data": n, "node": s, "mark": mark})
	# 상자
	for c in map.get("chests", []):
		var s := Sprite2D.new()
		s.texture = fx_tex; s.hframes = 18
		s.frame = 16 if G.opened.has(c["id"]) else 15
		s.offset = Vector2(0, -6)
		s.position = tile_center(Vector2i(int(c["x"]), int(c["y"])))
		ents.add_child(s)
		chests.append({"data": c, "node": s})
	# 적
	if not remote:
		var scale_hp := 1.5 if G.players > 1 else 1.0
		for e in map.get("enemies", []):
			if not DB.enemies.has(e["type"]):
				continue
			var d: Dictionary = DB.enemies[e["type"]]
			if d.get("boss", false) and str(d.get("on_death_flag", "")) != "" and G.flags.get(d["on_death_flag"], false):
				continue
			spawn_enemy(str(e["type"]), tile_center(Vector2i(int(e["x"]), int(e["y"]))), scale_hp, next_uid)
			next_uid += 1
	G.play_music(str(map.get("music", "town")))
	modulate = Color(0.7, 0.75, 0.9) if map.get("dark", false) else Color(1, 1, 1)
	exit_lock = 0.5
	if ui:
		ui.show_area(str(map.get("name", id)))
	if not remote:
		if not G.online or multiplayer.is_server():
			G.save_game()
	_update_camera(true)

func spawn_enemy(kind: String, pos: Vector2, scale_hp: float, uid: int) -> Node2D:
	var e := EnemyScript.new()
	e.position = pos
	e.uid = uid
	e.setup(kind, scale_hp)
	ents.add_child(e)
	enemies.append(e)
	return e

func tile_center(t: Vector2i) -> Vector2: return Vector2(t.x * TS + 8, t.y * TS + 12)
func to_tile(p: Vector2) -> Vector2i: return Vector2i(int(floor(p.x / TS)), int(floor(p.y / TS)))

func tile_at(t: Vector2i) -> int:
	if t.x < 0 or t.y < 0 or t.x >= w or t.y >= h:
		return 0
	return grid[t.y * w + t.x]

func solid_px(p: Vector2) -> bool:
	return DB.tile_solid(tile_at(to_tile(p)))

func blocked(p: Vector2, r: float, check_npcs: bool) -> bool:
	for o in [Vector2(-r, -r * 0.6), Vector2(r, -r * 0.6), Vector2(-r, r * 0.4), Vector2(r, r * 0.4)]:
		if solid_px(p + o):
			return true
	if check_npcs:
		for n in npcs:
			if p.distance_to(n["node"].position) < 9.0:
				return true
		for c in chests:
			if p.distance_to(c["node"].position) < 8.0:
				return true
	return false

func move(node: Node2D, v: Vector2, r: float, check_npcs: bool) -> void:
	var nx := node.position + Vector2(v.x, 0)
	if not blocked(nx, r, check_npcs):
		node.position = nx
	var ny := node.position + Vector2(0, v.y)
	if not blocked(ny, r, check_npcs):
		node.position = ny

func _draw() -> void:
	if tiles_tex == null:
		return
	for y in h:
		for x in w:
			var id := grid[y * w + x]
			var src := Rect2((id % 8) * TS, (id / 8) * TS, TS, TS)
			draw_texture_rect_region(tiles_tex, Rect2(x * TS, y * TS, TS, TS), src)

# ---------- 매 프레임 ----------
func _physics_process(delta: float) -> void:
	_last_dt = delta
	if map.is_empty():
		return
	var busy: bool = ui != null and ui.busy()
	if remote:
		_send_client_input()
		for p in players:
			p.update_anim(delta)
		for e in enemies:
			e.tick_anim(delta)
		_tick_fx(delta)
		_update_camera(false)
		return
	if not bot:
		_read_local_input()
	if not busy:
		_sim_players(delta)
		_sim_enemies(delta)
		_sim_bullets(delta)
		_check_exits_and_triggers()
		_tick_prologue(delta)
	for p in players:
		p.update_anim(delta)
	for e in enemies:
		e.tick_anim(delta)
	_tick_fx(delta)
	_update_npc_marks()
	_update_camera(false)
	if G.online and multiplayer.is_server():
		snap_t -= delta
		if snap_t <= 0:
			snap_t = 0.05
			Net.send_snapshot(_snapshot())

func _read_local_input() -> void:
	for i in players.size():
		if G.online and i == 1:
			continue   # 2P 입력은 네트워크에서 온다
		var pre := "p%d_" % (i + 1)
		if G.online:
			pre = "p1_"
		var p = players[i]
		p.input["move"] = Input.get_vector(pre + "left", pre + "right", pre + "up", pre + "down")
		p.input["attack"] = Input.is_action_just_pressed(pre + "attack")
		p.input["shoot"] = Input.is_action_pressed(pre + "shoot")
		p.input["dash"] = Input.is_action_just_pressed(pre + "dash")
		p.input["interact"] = Input.is_action_just_pressed(pre + "interact")

func _sim_players(delta: float) -> void:
	for p in players:
		p.attack_cd -= delta; p.shoot_cd -= delta; p.dash_cd -= delta
		p.hurt_t = max(0.0, p.hurt_t - delta)
		p.energy = min(G.max_energy(), p.energy + delta * 1.2)
		if p.is_down():
			p.down_t += delta
			p.moving = false
			var mate = _other(p)
			var near: bool = mate != null and not mate.is_down() and mate.position.distance_to(p.position) < 20
			if p.down_t > 10.0 or (near and p.down_t > 2.0):
				p.hp = G.max_hp() / 2
				p.down_t = 0.0
				G.toast.emit("%dP가 다시 일어났다." % (p.idx + 1))
			continue
		var mv: Vector2 = p.input["move"]
		p.moving = mv.length() > 0.2
		if p.moving:
			p.facing = mv.normalized()
		if p.dash_t > 0:
			p.dash_t -= delta
			move(p, p.dash_dir * 230.0 * delta, 5.0, true)
		elif p.moving:
			var v: Vector2 = mv.normalized() * 72.0 * delta
			var mate = _other(p)
			if mate != null and not G.online:
				var np: Vector2 = p.position + v
				if abs(np.x - mate.position.x) > 280 or abs(np.y - mate.position.y) > 150:
					v = Vector2.ZERO
			move(p, v, 5.0, true)
		if p.input["dash"] and p.dash_cd <= 0:
			p.dash_t = 0.14; p.dash_cd = 0.7
			p.dash_dir = p.facing if not p.moving else mv.normalized()
			p.hurt_t = max(p.hurt_t, 0.25)
			G.sfx("dash")
		if p.input["attack"] and p.attack_cd <= 0:
			_melee(p)
		if p.input["shoot"] and p.shoot_cd <= 0 and G.gun != "":
			if p.energy >= G.gun_cost():
				p.energy -= G.gun_cost()
				p.shoot_cd = 0.28
				var dir: Vector2 = p.facing.normalized()
				bullets.append({"pos": p.position + Vector2(0, -7) + dir * 6, "vel": dir * 190.0, "dmg": G.gun_atk(), "mine": true, "life": 1.2})
				G.sfx("shoot")
			else:
				p.shoot_cd = 0.4
				if ui: ui.flash("전지가 모자라다")
		if p.input["interact"]:
			_interact(p)
		p.input["attack"] = false; p.input["dash"] = false; p.input["interact"] = false

func _other(p) -> Variant:
	for q in players:
		if q != p:
			return q
	return null

func _melee(p) -> void:
	p.attack_cd = 0.32
	var dir: Vector2 = p.facing.normalized()
	var center: Vector2 = p.position + Vector2(0, -6) + dir * 12
	fx.append({"pos": center, "f0": 0, "n": 4, "t": 0.0, "spd": 18.0, "rot": dir.angle()})
	G.sfx("hit")
	for e in enemies.duplicate():
		if e.position.distance_to(center + Vector2(0, 4)) < 14 + e.radius():
			_hurt_enemy(e, G.atk(), dir)

func _hurt_enemy(e, raw: int, push: Vector2) -> void:
	var dmg: int = max(1, raw - int(e.data.get("def", 0)) / 2 + randi_range(-1, 1))
	e.hp -= dmg
	e.hurt_t = 0.15
	e.aggro = true
	if not e.data.get("boss", false):
		move(e, push * 6.0, e.radius(), false)
	fx.append({"pos": e.position + Vector2(0, -8), "f0": 6, "n": 3, "t": 0.0, "spd": 16.0, "rot": 0.0})
	if ui: ui.damage_number(e.position + Vector2(0, -18), dmg)
	if e.hp <= 0:
		_kill(e)

func _kill(e) -> void:
	enemies.erase(e)
	fx.append({"pos": e.position + Vector2(0, -8), "f0": 9, "n": 3, "t": 0.0, "spd": 10.0, "rot": 0.0})
	G.sfx("death")
	var d: Dictionary = e.data
	G.credits += int(d.get("credits", 0))
	for pair in d.get("drops", []):
		if randf() < float(pair[1]):
			G.give(str(pair[0]), 1)
	G.on_kill(e.kind)
	if str(d.get("on_death_flag", "")) != "":
		G.set_flag(str(d["on_death_flag"]))
		G.play_music(str(map.get("music", "town")))
		if ui: ui.flash("%s 쓰러짐" % d["name"])
	G.add_xp(int(d.get("xp", 1)))
	e.queue_free()

func _hurt_player(p, raw: int) -> void:
	if p.is_down() or p.hurt_t > 0:
		return
	var dmg: int = max(1, raw - G.defense() / 2 + randi_range(-1, 1))
	p.hp -= dmg
	p.hurt_t = 0.6
	G.sfx("hurt")
	if ui: ui.damage_number(p.position + Vector2(0, -18), dmg, true)
	if p.hp <= 0:
		p.hp = 0
		p.down_t = 0.0
		var all_down := true
		for q in players:
			if not q.is_down():
				all_down = false
		if all_down:
			_wipe()

func _wipe() -> void:
	var lost := G.credits / 10
	G.credits -= lost
	if ui: ui.flash("정신을 잃었다. 크레딧 %d 잃음" % lost)
	for q in players:
		q.hp = G.max_hp()
		q.energy = G.max_energy()
		q.position = entry_pos
	for e in enemies:
		e.hp = e.max_hp
		e.aggro = false

func _nearest_player(pos: Vector2) -> Variant:
	var best = null
	var bd := 1e9
	for p in players:
		if p.is_down():
			continue
		var d := pos.distance_to(p.position)
		if d < bd:
			bd = d; best = p
	return best

func _sim_enemies(delta: float) -> void:
	if exit_lock > -1.2:
		return   # 지도에 막 들어왔을 때 숨 돌릴 틈
	for e in enemies.duplicate():
		var d: Dictionary = e.data
		var target = _nearest_player(e.position)
		if target == null:
			continue
		var to: Vector2 = target.position - e.position
		var dist := to.length()
		var ai := str(d.get("ai", "melee"))
		var spd := float(d.get("speed", 40))
		var boss: bool = d.get("boss", false)
		if not e.aggro and dist < (150.0 if boss else 96.0):
			e.aggro = true
		if not e.aggro:
			continue
		e.cd -= delta
		var dir := to.normalized()
		var r: float = e.radius()
		match ai:
			"melee":
				if dist > 10:
					move(e, dir * spd * delta, r, false)
			"ranged":
				var want := float(d.get("range", 80)) * 0.8
				if dist > want + 10:
					move(e, dir * spd * delta, r, false)
				elif dist < want - 20:
					move(e, -dir * spd * 0.7 * delta, r, false)
				if e.cd <= 0 and dist < float(d.get("range", 80)) + 30:
					e.cd = float(d.get("cooldown", 1.5))
					_enemy_shot(e, dir, 110.0)
			"turret":
				if e.cd <= 0 and dist < float(d.get("range", 100)) + 20:
					e.cd = float(d.get("cooldown", 1.5))
					_enemy_shot(e, dir, 100.0)
			"charger":
				if e.state_t > 0:
					e.state_t -= delta
					move(e, e.charge_dir * spd * 3.0 * delta, r, false)
				elif e.cd <= 0 and dist < 90:
					e.cd = float(d.get("cooldown", 2.0))
					e.state_t = 0.45
					e.charge_dir = dir
				elif dist > 14:
					move(e, dir * spd * 0.6 * delta, r, false)
			_:
				_boss_ai(e, d, dir, dist, delta)
		if dist < r + 7 and ai != "turret":
			_hurt_player(target, int(d.get("atk", 3)))

func _boss_ai(e, d: Dictionary, dir: Vector2, dist: float, delta: float) -> void:
	var spd := float(d.get("speed", 30))
	var rage: bool = e.hp < e.max_hp / 2
	if e.state_t > 0:
		e.state_t -= delta
		move(e, e.charge_dir * spd * 3.2 * delta, e.radius(), false)
		return
	if dist > 24:
		move(e, dir * spd * (1.3 if rage else 1.0) * delta, e.radius(), false)
	if e.cd <= 0:
		e.cd = float(d.get("cooldown", 2.0)) * (0.7 if rage else 1.0)
		var pattern := randi() % 3
		if pattern == 0:
			var n := 12 if rage else 8
			for i in n:
				_enemy_shot(e, Vector2.RIGHT.rotated(TAU * i / n + e.anim_t), 80.0)
			G.sfx("boss_roar")
		elif pattern == 1:
			for a in [-0.3, 0.0, 0.3]:
				_enemy_shot(e, dir.rotated(a), 120.0)
		else:
			e.state_t = 0.5
			e.charge_dir = dir

func _enemy_shot(e, dir: Vector2, speed: float) -> void:
	bullets.append({"pos": e.position + Vector2(0, -8), "vel": dir * speed, "dmg": int(e.data.get("atk", 3)), "mine": false, "life": 2.5})

func _sim_bullets(delta: float) -> void:
	for b in bullets.duplicate():
		b["pos"] += b["vel"] * delta
		b["life"] -= delta
		var dead: bool = b["life"] <= 0 or solid_px(b["pos"] + Vector2(0, 6))
		if not dead:
			if b["mine"]:
				for e in enemies.duplicate():
					if (e.position + Vector2(0, -6)).distance_to(b["pos"]) < e.radius() + 4:
						_hurt_enemy(e, b["dmg"], b["vel"].normalized())
						dead = true
						break
			else:
				for p in players:
					if (p.position + Vector2(0, -6)).distance_to(b["pos"]) < 6:
						_hurt_player(p, b["dmg"])
						dead = true
						break
		if dead:
			bullets.erase(b)
	queue_redraw_fx()

func _tick_fx(delta: float) -> void:
	for f in fx.duplicate():
		f["t"] += delta * f["spd"]
		if f["t"] >= f["n"]:
			fx.erase(f)
	queue_redraw_fx()

var _fx_layer: Node2D
func queue_redraw_fx() -> void:
	if _fx_layer == null:
		_fx_layer = Node2D.new()
		_fx_layer.z_index = 10
		_fx_layer.draw.connect(_draw_fx)
		add_child(_fx_layer)
	_fx_layer.queue_redraw()

func _draw_fx() -> void:
	for b in bullets:
		var f := 4 if b["mine"] else 5
		_fx_layer.draw_texture_rect_region(fx_tex, Rect2(b["pos"] - Vector2(8, 8), Vector2(16, 16)), Rect2(f * 16, 0, 16, 16))
	for f in fx:
		var fr: int = f["f0"] + min(int(f["t"]), f["n"] - 1)
		_fx_layer.draw_set_transform(f["pos"], f.get("rot", 0.0), Vector2.ONE)
		_fx_layer.draw_texture_rect_region(fx_tex, Rect2(-8, -8, 16, 16), Rect2(fr * 16, 0, 16, 16))
	_fx_layer.draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE)

func _update_camera(snap: bool) -> void:
	var c := Vector2.ZERO
	var n := 0
	for i in players.size():
		if G.online and remote and i != 1:
			continue
		if G.online and not remote and i != 0:
			continue
		c += players[i].position; n += 1
	if n == 0:
		return
	c /= n
	cam.position = c if snap else cam.position.lerp(c, 0.2)
	if snap:
		cam.reset_smoothing()

func _update_npc_marks() -> void:
	for n in npcs:
		var near := false
		for p in players:
			if p.position.distance_to(n["node"].position) < 22:
				near = true
		n["mark"].visible = near
		n["mark"].frame = 14 if _npc_has_quest(n["data"]) else 13

func _npc_has_quest(nd: Dictionary) -> bool:
	for opt in nd.get("dialog", []):
		if G.check(opt.get("if", null)):
			var dl: Dictionary = DB.dialogs.get(opt["id"], {})
			for a in dl.get("actions", []):
				if a.has("start_quest") or a.has("complete_quest"):
					return true
			return false
	return false

# ---------- 상호작용 ----------
func _interact(p) -> void:
	var probe: Vector2 = p.position + p.facing.normalized() * 12
	for n in npcs:
		if n["node"].position.distance_to(probe) < 14:
			var nd: Dictionary = n["data"]
			var to: Vector2 = p.position - n["node"].position
			var row := 0
			if abs(to.x) > abs(to.y):
				row = 1 if to.x < 0 else 2
			elif to.y < 0:
				row = 3
			n["node"].frame = row * 3
			G.on_talk(str(nd["id"]))
			for opt in nd.get("dialog", []):
				if G.check(opt.get("if", null)):
					G.sfx("talk")
					ui.run_dialog(str(opt["id"]), str(nd.get("name", "")))
					return
			return
	for c in chests:
		var cd: Dictionary = c["data"]
		if c["node"].position.distance_to(probe) < 14:
			if G.opened.has(cd["id"]):
				ui.flash("빈 상자다.")
			else:
				G.opened[cd["id"]] = true
				c["node"].frame = 16
				G.sfx("chest")
				G.give(str(cd["item"]), int(cd.get("n", 1)))
			return
	var t := to_tile(probe)
	for s in map.get("signs", []):
		if Vector2i(int(s["x"]), int(s["y"])) == t or Vector2i(int(s["x"]), int(s["y"])) == to_tile(p.position):
			ui.show_text(str(s["text"]))
			return

func _check_exits_and_triggers() -> void:
	exit_lock -= _last_dt
	for p in players:
		if p.is_down():
			continue
		var t := to_tile(p.position)
		if exit_lock <= 0:
			for ex in map.get("exits", []):
				if Vector2i(int(ex["x"]), int(ex["y"])) == t:
					var rf := str(ex.get("requires_flag", ""))
					if rf != "" and not G.flags.get(rf, false):
						ui.show_text(str(ex.get("locked_text", "아직은 못 지나간다.")))
						p.position -= p.facing.normalized() * 8
						exit_lock = 0.6
						return
					G.sfx("door")
					change_map(str(ex["to"]), Vector2i(int(ex["tx"]), int(ex["ty"])))
					return
		for i in map.get("triggers", []).size():
			var tr: Dictionary = map["triggers"][i]
			var key := "%s_%d" % [map["id"], i]
			if fired_triggers.has(key):
				continue
			var r := Rect2i(int(tr["x"]), int(tr["y"]), int(tr.get("w", 1)), int(tr.get("h", 1)))
			if r.has_point(t) and G.check(tr.get("if", null)):
				fired_triggers[key] = true
				ui.run_dialog(str(tr["dialog"]), "")
				return

func change_map(id: String, pos: Vector2i) -> void:
	ui.fade(func(): load_map(id, pos))

# ---------- 온라인 ----------
func _snapshot() -> Dictionary:
	var ps := []
	for p in players:
		ps.append([p.position.x, p.position.y, p.facing.x, p.facing.y, p.moving, p.hp, p.energy, p.hurt_t])
	var es := []
	for e in enemies:
		es.append([e.uid, e.kind, e.position.x, e.position.y, e.hp, e.max_hp, e.hurt_t])
	var bs := []
	for b in bullets:
		bs.append([b["pos"].x, b["pos"].y, b["mine"]])
	var fs := []
	for f in fx:
		fs.append([f["pos"].x, f["pos"].y, f["f0"], f["n"], f["t"], f.get("rot", 0.0)])
	return {"map": G.map_id, "pos": [G.map_pos.x, G.map_pos.y], "p": ps, "e": es, "b": bs, "f": fs,
		"opened": G.opened.keys()}

func apply_snapshot(s: Dictionary) -> void:
	if str(s["map"]) != G.map_id or map.is_empty():
		load_map(str(s["map"]), Vector2i(int(s["pos"][0]), int(s["pos"][1])))
	for i in min(players.size(), s["p"].size()):
		var a: Array = s["p"][i]
		var p = players[i]
		p.position = Vector2(a[0], a[1]); p.facing = Vector2(a[2], a[3]); p.moving = a[4]
		p.hp = int(a[5]); p.energy = float(a[6]); p.hurt_t = float(a[7])
	var seen := {}
	for a in s["e"]:
		seen[int(a[0])] = a
	for e in enemies.duplicate():
		if not seen.has(e.uid):
			enemies.erase(e)
			e.queue_free()
	var have := {}
	for e in enemies:
		have[e.uid] = e
	for uid in seen:
		var a: Array = seen[uid]
		var e = have.get(uid)
		if e == null:
			e = spawn_enemy(str(a[1]), Vector2(a[2], a[3]), 1.0, uid)
		e.position = Vector2(a[2], a[3]); e.hp = int(a[4]); e.max_hp = int(a[5]); e.hurt_t = float(a[6])
	bullets.clear()
	for a in s["b"]:
		bullets.append({"pos": Vector2(a[0], a[1]), "mine": a[2]})
	fx.clear()
	for a in s["f"]:
		fx.append({"pos": Vector2(a[0], a[1]), "f0": int(a[2]), "n": int(a[3]), "t": float(a[4]), "spd": 0.0, "rot": float(a[5])})
	for c in chests:
		if c["data"]["id"] in s["opened"]:
			c["node"].frame = 16

func _send_client_input() -> void:
	var inp := {
		"move": Input.get_vector("p1_left", "p1_right", "p1_up", "p1_down"),
		"attack": Input.is_action_just_pressed("p1_attack"),
		"shoot": Input.is_action_pressed("p1_shoot"),
		"dash": Input.is_action_just_pressed("p1_dash"),
		"interact": Input.is_action_just_pressed("p1_interact"),
	}
	Net.send_input(inp)

func apply_remote_input(inp: Dictionary) -> void:
	if players.size() < 2:
		return
	var p = players[1]
	p.input["move"] = inp.get("move", Vector2.ZERO)
	p.input["shoot"] = inp.get("shoot", false)
	if inp.get("attack", false): p.input["attack"] = true
	if inp.get("dash", false): p.input["dash"] = true
	if inp.get("interact", false): p.input["interact"] = true

func heal_all() -> void:
	for p in players:
		p.hp = G.max_hp()
		p.energy = G.max_energy()
