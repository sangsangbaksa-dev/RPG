extends Node
# 처음 화면과 게임 시작. 혼자 / 같은 화면 둘이 / LAN 열기 / LAN 참가.

const WorldScript := preload("res://scripts/world.gd")
const UIScript := preload("res://scripts/ui.gd")

var world: Node2D
var ui: CanvasLayer
var title: Control
var title_items: Array = []
var title_i := 0
var title_list: VBoxContainer
var ip_edit: LineEdit
var status: Label
var font9: Font = preload("res://assets/fonts/Galmuri9.ttf")
var font11: Font = preload("res://assets/fonts/Galmuri11.ttf")
var _intro_lines: Array = []

func _ready() -> void:
	Net.joined.connect(_on_joined)
	Net.failed.connect(func(t): status.text = t)
	Net.peer_left.connect(_on_peer_left)
	var args := OS.get_cmdline_user_args()
	if args.has("--net-host") or args.has("--net-join"):
		_net_test(args.has("--net-host"))
		return
	if args.has("--prologue-test"):
		_prologue_test()
		return
	if args.has("--autoplay"):
		_autoplay()
		return
	if args.has("--smoke"):
		_smoke_test()
		return
	_show_title()
	if args.has("--shot"):
		_shots(args[args.find("--shot") + 1])

func _label(f: Font, size: int, text: String) -> Label:
	var l := Label.new()
	l.add_theme_font_override("font", f)
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.9))
	l.add_theme_constant_override("shadow_offset_x", 1)
	l.add_theme_constant_override("shadow_offset_y", 1)
	l.text = text
	return l

func _show_title() -> void:
	_clear_game()
	G.play_music("title")
	title = Control.new()
	title.set_anchors_preset(Control.PRESET_FULL_RECT)
	var bg := TextureRect.new()
	bg.texture = load("res://assets/sprites/title_bg.png")
	title.add_child(bg)
	var name_l := _label(font11, 24, "잔광 2100")
	name_l.position = Vector2(16, 14)
	name_l.add_theme_color_override("font_color", Color("f29d38"))
	title.add_child(name_l)
	var sub := _label(font9, 10, "물에 잠긴 서울, 기상탑이 꺼져 간다")
	sub.position = Vector2(18, 42)
	sub.add_theme_color_override("font_color", Color("4fbfb0"))
	title.add_child(sub)
	title_list = VBoxContainer.new()
	title_list.position = Vector2(18, 70)
	title_list.add_theme_constant_override("separation", 1)
	title.add_child(title_list)
	ip_edit = LineEdit.new()
	ip_edit.placeholder_text = "호스트 IP (예: 192.168.0.12)"
	ip_edit.position = Vector2(150, 150); ip_edit.size = Vector2(160, 16)
	ip_edit.add_theme_font_override("font", font9); ip_edit.add_theme_font_size_override("font_size", 10)
	ip_edit.visible = false
	ip_edit.text_submitted.connect(func(t): _join(t))
	title.add_child(ip_edit)
	status = _label(font9, 10, "")
	status.position = Vector2(18, 166)
	title.add_child(status)
	add_child(title)
	title_items = []
	if G.has_save():
		title_items.append(["이어 하기", _continue.bind(1)])
		title_items.append(["이어 하기 (둘이)", _continue.bind(2)])
	title_items.append(["혼자 하기", _start.bind(1)])
	title_items.append(["같은 화면에서 둘이 하기", _start.bind(2)])
	if not OS.has_feature("web"):   # 브라우저에선 ENet 소켓을 못 연다
		title_items.append(["LAN 방 열기 (호스트)", _host])
		title_items.append(["LAN 방 들어가기", _ask_ip])
		title_items.append(["끝내기", func(): get_tree().quit()])
	title_i = 0
	_draw_title()

func _draw_title() -> void:
	for c in title_list.get_children():
		title_list.remove_child(c); c.queue_free()
	for i in title_items.size():
		var l := _label(font9, 10, ("▶ " if i == title_i else "   ") + str(title_items[i][0]))
		l.add_theme_color_override("font_color", Color("f29d38") if i == title_i else Color("ece4d2"))
		title_list.add_child(l)

func _unhandled_input(ev: InputEvent) -> void:
	if title == null or not is_instance_valid(title) or ip_edit.has_focus():
		return
	if ev.is_action_pressed("p1_up") or ev.is_action_pressed("ui_up") or ev.is_action_pressed("p2_up"):
		title_i = (title_i - 1 + title_items.size()) % title_items.size(); G.sfx("select"); _draw_title()
	elif ev.is_action_pressed("p1_down") or ev.is_action_pressed("ui_down") or ev.is_action_pressed("p2_down"):
		title_i = (title_i + 1) % title_items.size(); G.sfx("select"); _draw_title()
	elif ev.is_action_pressed("p1_interact") or ev.is_action_pressed("ui_accept") or ev.is_action_pressed("p1_attack"):
		G.sfx("select")
		title_items[title_i][1].call()

func _clear_game() -> void:
	if world: world.queue_free(); world = null
	if ui: ui.queue_free(); ui = null
	if title: title.queue_free(); title = null
	Net.world = null

func _make_world(remote: bool) -> void:
	_clear_game()
	world = WorldScript.new()
	world.remote = remote
	ui = UIScript.new()
	add_child(world)
	add_child(ui)
	world.ui = ui
	ui.world = world
	ui.game_ended.connect(_on_game_ended)
	Net.world = world

func _start(n: int) -> void:
	G.new_game(n)
	_make_world(false)
	G.gun = "pulse_pistol"   # 첫 전투부터 쏘는 맛이 있어야 한다
	world.load_map(G.map_id, G.map_pos)
	ui.flash("2100년 서울 물빛동. 기상탑 불이 꺼진 밤.")
	world.start_prologue()

func _intro() -> Array:
	var out := []
	for l in DB.story.get("intro", []):
		out.append({"who": "", "text": str(l)})
	return out

func _continue(n: int) -> void:
	if not G.load_game():
		status.text = "저장 파일을 못 읽었다."
		return
	G.players = n
	_make_world(false)
	world.load_map(G.map_id, G.map_pos)

func _host() -> void:
	if not Net.host():
		return
	if G.has_save():
		G.load_game()
	else:
		G.new_game(2)
	G.players = 2
	_make_world(false)
	world.load_map(G.map_id, G.map_pos)
	ui.flash("포트 %d 에서 2P를 기다리는 중" % Net.PORT)

func _ask_ip() -> void:
	ip_edit.visible = true
	ip_edit.grab_focus()
	status.text = "IP를 적고 Enter"

func _join(ip: String) -> void:
	status.text = "연결하는 중…"
	ip_edit.release_focus()
	Net.join(ip.strip_edges() if ip.strip_edges() != "" else "127.0.0.1")

func _on_joined() -> void:
	G.players = 2
	_make_world(true)
	status = Label.new()

func _on_peer_left() -> void:
	if world and world.remote:
		Net.close()
		_show_title()
		status.text = "호스트와 연결이 끊겼다."
	elif ui:
		ui.flash("2P가 나갔다. 혼자 계속한다.")

func _on_game_ended() -> void:
	if G.online:
		Net.close()
	_show_title()

# 헤드리스 점검: 모든 지도를 불러 보고, 대화를 돌려 보고, 몇 초 시뮬레이션한다.
func _smoke_test() -> void:
	G.new_game(2)
	_make_world(false)
	var problems := 0
	for f in DirAccess.get_files_at("res://maps"):
		if not f.ends_with(".json"):
			continue
		var id := f.get_basename()
		var m := DB.map(id)
		world.load_map(id, Vector2i(int(m.get("player_start", [1, 1])[0]), int(m.get("player_start", [1, 1])[1])))
		for i in 30:
			world.players[0].input["move"] = Vector2(1, 0.3)
			world.players[0].input["attack"] = i % 5 == 0
			world.players[1].input["shoot"] = true
			G.gun = "pulse_pistol"
			world._physics_process(1.0 / 60.0)
		print("map ok: ", id, " enemies=", world.enemies.size(), " npcs=", world.npcs.size())
	for id in DB.dialogs:
		ui.run_dialog(id, "")
		ui.dlg.visible = false
	print("SMOKE DONE problems=", problems)
	get_tree().quit()

# 화면 찍기: --shot <저장 폴더>
func _shots(dir: String) -> void:
	await get_tree().create_timer(0.5).timeout
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(dir + "/0_title.png")
	G.new_game(2)
	_make_world(false)
	G.gun = "pulse_pistol"
	var i := 1
	for id in ["mulbit", "subway1", "greenhouse", "landfill", "cryo_vault", "tower_top"]:
		var m := DB.map(id)
		world.load_map(id, Vector2i(int(m["player_start"][0]), int(m["player_start"][1])))
		if id != "mulbit" and not m.get("exits", []).is_empty():
			var ex: Dictionary = m["exits"][0]
			world.load_map(id, Vector2i(int(ex["tx"]), int(ex["ty"])))
		await get_tree().create_timer(1.6).timeout
		if id == "mulbit":
			ui.run_dialog("intro_cut", "")
			await get_tree().create_timer(1.5).timeout
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png("%s/%d_%s.png" % [dir, i, id])
		ui.dlg.visible = false
		i += 1
	get_tree().quit()

# 온라인 점검: 한 프로세스는 호스트, 다른 하나는 손님.
func _net_test(is_host: bool) -> void:
	status = Label.new()
	if is_host:
		G.new_game(2)
		Net.host()
		G.players = 2
		_make_world(false)
		world.load_map("subway1", Vector2i(2, 5))
		await get_tree().create_timer(10.0).timeout
		print("HOST peers=", multiplayer.get_peers(), " p2pos=", world.players[1].position)
	else:
		Net.join("127.0.0.1")
		await get_tree().create_timer(2.0).timeout
		var t := 0.0
		while t < 2.5:
			Input.action_press("p1_right")
			await get_tree().process_frame
			t += get_process_delta_time()
		Input.action_release("p1_right")
		await get_tree().create_timer(1.0).timeout
		print("CLIENT map=", G.map_id, " enemies=", world.enemies.size() if world else -1, " p2pos=", world.players[1].position if world else Vector2.ZERO)
	get_tree().quit()

# 자동 플레이: 장 순서대로 지도를 돌며 적을 모두 쓰러뜨려 본다. 난이도 점검용.
const AUTO_ROUTE := [
	[1, ["mulbit", "subway1", "subway2"], ["mulbit_shop"]],
	[2, ["mapo_market", "canal_road", "greenhouse"], ["mulbit_shop", "mapo_shop"]],
	[3, ["landfill_camp", "landfill", "landfill_pit"], ["mapo_shop", "camp_shop"]],
	[4, ["cryo_gate", "cryo_vault", "cryo_core"], ["camp_shop"]],
	[5, ["tower_base", "tower_lower"], ["camp_shop", "tower_shop"]],
	[6, ["tower_upper", "tower_top"], ["tower_shop"]],
]

func _autoplay() -> void:
	G.new_game(1)
	G.gun = "pulse_pistol"
	G.add_xp(30)   # 도입 전투 몫
	_make_world(false)
	world.bot = true
	var bonus := float(OS.get_environment("AUTO_QUEST_CREDITS")) if OS.get_environment("AUTO_QUEST_CREDITS") != "" else 0.0
	for ch in AUTO_ROUTE:
		G.credits += int(bonus)
		_auto_shop(ch[2])
		for id in ch[1]:
			var m := DB.map(id)
			var st: Array = m.get("player_start", [1, 1])
			world.load_map(id, Vector2i(int(st[0]), int(st[1])))
			var r := _auto_clear()
			print("CH%d %-14s Lv%2d atk%3d def%3d hp%3d | %s" % [ch[0], id, G.level, G.atk(), G.defense(), G.max_hp(), r])
	print("AUTOPLAY DONE credits=", G.credits, " level=", G.level)
	get_tree().quit()

func _auto_shop(shops: Array) -> void:
	for kind in ["weapon", "armor", "gun"]:
		var best := ""
		var best_v := -1
		for sid in shops:
			for it in DB.shops[sid]["sells"]:
				var d: Dictionary = DB.items[it]
				if d["type"] != kind or int(d["price"]) > G.credits:
					continue
				var v := int(d["atk"]) + int(d["def"])
				if v > best_v:
					best_v = v; best = it
		var cur: String = {"weapon": G.weapon, "armor": G.armor, "gun": G.gun}[kind]
		var cur_v := 0
		if cur != "":
			cur_v = int(DB.items[cur]["atk"]) + int(DB.items[cur]["def"])
		if best != "" and best_v > cur_v:
			G.credits -= int(DB.items[best]["price"])
			if kind == "weapon": G.weapon = best
			elif kind == "armor": G.armor = best
			else: G.gun = best

func _auto_clear() -> String:
	var p = world.players[0]
	var t := 0.0
	var wipes := 0
	var dmg_taken := 0
	var last_hp: int = p.hp
	var stuck := 0.0
	var last_pos: Vector2 = p.position
	var start_n: int = world.enemies.size()
	var dt := 1.0 / 60.0
	var lowest := 1.0
	var boss_time := 0.0
	while t < 150.0:
		if ui.dlg.visible: ui.dlg.visible = false
		if ui.menu_panel.visible: ui.close_menu()
		var alive := []
		for e in world.enemies:
			if e.hp > 0: alive.append(e)
		if alive.is_empty():
			break
		var target = alive[0]
		for e in alive:
			if e.position.distance_to(p.position) < target.position.distance_to(p.position):
				target = e
		if target.data.get("boss", false): boss_time += dt
		var to: Vector2 = target.position - p.position
		var dist := to.length()
		var mv := _auto_step(p, target)
		if dist < 18 + target.radius():
			mv = to.normalized() * 0.01 if dist > 0 else Vector2.ZERO
			p.facing = to.normalized()
		p.input["move"] = mv
		p.input["attack"] = dist < 22 + target.radius()
		p.input["shoot"] = G.gun != "" and dist < 110 and dist > 30 and p.energy > G.max_energy() * 0.4
		if p.input["shoot"]:
			p.facing = to.normalized()
		p.input["dash"] = p.hp < G.max_hp() * 0.3 and dist < 30
		p.input["interact"] = false
		world._physics_process(dt)
		if p.hp < last_hp: dmg_taken += last_hp - p.hp
		if p.hp > last_hp and last_hp <= 0: wipes += 1
		lowest = min(lowest, float(p.hp) / G.max_hp())
		if p.hp <= 0 and world.players.size() == 1:
			pass
		last_hp = p.hp
		stuck = stuck + dt if p.position.distance_to(last_pos) < 0.2 and dist > 30 else 0.0
		last_pos = p.position
		if stuck > 6.0:
			return "STUCK t=%.0fs left=%d/%d near %s" % [t, alive.size(), start_n, str(world.to_tile(p.position))]
		t += dt
	var left := 0
	for e in world.enemies:
		if e.hp > 0: left += 1
	return "t=%3.0fs kills=%d/%d wipes=%d dmg=%d lowest=%d%% boss=%.0fs" % [t, start_n - left, start_n, wipes, dmg_taken, int(lowest * 100), boss_time]

var _auto_path := []
var _auto_goal := Vector2i(-99, -99)

func _auto_step(p, target) -> Vector2:
	var goal: Vector2i = world.to_tile(target.position)
	var here: Vector2i = world.to_tile(p.position)
	if goal != _auto_goal or _auto_path.is_empty() or Engine.get_physics_frames() % 30 == 0:
		_auto_goal = goal
		_auto_path = _auto_bfs(here, goal)
	while not _auto_path.is_empty() and world.tile_center(_auto_path[0]).distance_to(p.position) < 4:
		_auto_path.pop_front()
	if _auto_path.is_empty():
		return (target.position - p.position).normalized()
	return (world.tile_center(_auto_path[0]) - p.position).normalized()

func _auto_bfs(a: Vector2i, b: Vector2i) -> Array:
	var exits := {}
	for ex in world.map.get("exits", []):
		exits[Vector2i(int(ex["x"]), int(ex["y"]))] = true
	var prev := {a: a}
	var q := [a]
	var dirs := [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1)]
	while not q.is_empty():
		var c: Vector2i = q.pop_front()
		if c == b:
			break
		for d in dirs:
			var n: Vector2i = c + d
			if prev.has(n) or exits.has(n) or prev.size() > 4000:
				continue
			if n != b and world.solid_px(world.tile_center(n)):
				continue
			prev[n] = c
			q.append(n)
	if not prev.has(b):
		return []
	var path := []
	var c2: Vector2i = b
	while c2 != a:
		path.push_front(c2)
		c2 = prev[c2]
	return path

# 도입 전투 점검: 새 게임을 켜고 봇이 세 파도를 다 치우는지 본다.
func _prologue_test() -> void:
	_start(1)
	world.bot = true
	var p = world.players[0]
	var t := 0.0
	var dt := 1.0 / 60.0
	var lowest := 1.0
	var seen := 0
	while t < 90.0 and not G.flags.has("prologue_done"):
		seen = max(seen, world.enemies.size())
		var mv := Vector2.ZERO
		var near = null
		for e in world.enemies:
			if near == null or e.position.distance_to(p.position) < near.position.distance_to(p.position):
				near = e
		if near != null:
			var to: Vector2 = near.position - p.position
			p.facing = to.normalized()
			mv = to.normalized() if to.length() > 16 + near.radius() else Vector2.ZERO
			p.input["attack"] = to.length() < 22 + near.radius()
			p.input["shoot"] = to.length() > 30 and p.energy > 6
		p.input["move"] = mv
		world._physics_process(dt)
		lowest = min(lowest, float(p.hp) / G.max_hp())
		t += dt
	for e in world.enemies: print("left ", e.kind, " hp", e.hp, " pos", e.position, " p", p.position)
	print("PROLOGUE done=%s t=%.0fs wave=%d max_on_screen=%d lowest=%d%% lv=%d dialog=%s" % [G.flags.has("prologue_done"), t, world.prologue_wave, seen, int(lowest * 100), G.level, ui.dlg.visible])
	get_tree().quit()
