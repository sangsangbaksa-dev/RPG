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
	world.load_map(G.map_id, G.map_pos)
	ui._open_dialog(_intro(), "", [], [])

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
