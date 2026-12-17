extends CanvasLayer
# 화면 위에 그리는 모든 것: 체력 막대, 대화, 메뉴, 알림.

signal game_ended

var world: Node
var font9: Font = preload("res://assets/fonts/Galmuri9.ttf")
var font11: Font = preload("res://assets/fonts/Galmuri11.ttf")
var hud: Control
var hud_label: Label
var quest_label: Label
var bars: Control
var banner: Label
var toast_box: VBoxContainer
var flash_label: Label
var dlg: PanelContainer
var dlg_who: Label
var dlg_text: Label
var dlg_choices: VBoxContainer
var menu_panel: PanelContainer
var menu_title: Label
var menu_list: VBoxContainer
var menu_help: Label
var fader: ColorRect

var _lines: Array = []
var _line_i := 0
var _typed := 0.0
var _dlg_id := ""
var _choices: Array = []
var _choice_i := 0
var _menu_items: Array = []
var _menu_i := 0
var _menu_on_close: Callable
var _menu_build: Callable
var _fading := false
var _flash_t := 0.0
var _ending := false

func _ready() -> void:
	layer = 5
	process_mode = Node.PROCESS_MODE_ALWAYS
	var frame := StyleBoxTexture.new()
	frame.texture = load("res://assets/sprites/ui_frame.png")
	frame.texture_margin_left = 8; frame.texture_margin_right = 8
	frame.texture_margin_top = 8; frame.texture_margin_bottom = 8
	frame.content_margin_left = 7; frame.content_margin_right = 7
	frame.content_margin_top = 5; frame.content_margin_bottom = 5
	hud = Control.new(); hud.set_anchors_preset(Control.PRESET_FULL_RECT)
	hud.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(hud)
	bars = Control.new(); bars.set_anchors_preset(Control.PRESET_FULL_RECT)
	bars.mouse_filter = Control.MOUSE_FILTER_IGNORE
	bars.draw.connect(_draw_bars)
	hud.add_child(bars)
	hud_label = _label(font9, 10, Vector2(4, 22)); hud.add_child(hud_label)
	quest_label = _label(font9, 10, Vector2(196, 3)); quest_label.size = Vector2(120, 40)
	quest_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	quest_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	hud.add_child(quest_label)
	banner = _label(font11, 12, Vector2(0, 40)); banner.size = Vector2(320, 16)
	banner.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER; banner.modulate.a = 0
	hud.add_child(banner)
	toast_box = VBoxContainer.new(); toast_box.position = Vector2(4, 120); toast_box.size = Vector2(200, 50)
	toast_box.alignment = BoxContainer.ALIGNMENT_END
	add_child(toast_box)
	flash_label = _label(font9, 10, Vector2(0, 100)); flash_label.size = Vector2(320, 12)
	flash_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	add_child(flash_label)
	# 대화 상자
	dlg = PanelContainer.new(); dlg.add_theme_stylebox_override("panel", frame)
	dlg.position = Vector2(8, 118); dlg.size = Vector2(304, 56); dlg.visible = false
	var v := VBoxContainer.new(); v.add_theme_constant_override("separation", 1); dlg.add_child(v)
	dlg_who = _label(font9, 10, Vector2.ZERO); dlg_who.modulate = Color("f29d38"); v.add_child(dlg_who)
	dlg_text = _label(font9, 10, Vector2.ZERO); dlg_text.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	dlg_text.custom_minimum_size = Vector2(288, 24); v.add_child(dlg_text)
	dlg_choices = VBoxContainer.new(); dlg_choices.add_theme_constant_override("separation", 0); v.add_child(dlg_choices)
	add_child(dlg)
	# 메뉴
	menu_panel = PanelContainer.new(); menu_panel.add_theme_stylebox_override("panel", frame)
	menu_panel.position = Vector2(30, 14); menu_panel.size = Vector2(260, 152); menu_panel.visible = false
	var mv := VBoxContainer.new(); mv.add_theme_constant_override("separation", 2); menu_panel.add_child(mv)
	menu_title = _label(font11, 12, Vector2.ZERO); menu_title.modulate = Color("f29d38"); mv.add_child(menu_title)
	menu_list = VBoxContainer.new(); menu_list.add_theme_constant_override("separation", 0)
	menu_list.custom_minimum_size = Vector2(244, 108); mv.add_child(menu_list)
	menu_help = _label(font9, 10, Vector2.ZERO); menu_help.modulate = Color("4fbfb0")
	menu_help.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART; menu_help.custom_minimum_size = Vector2(244, 12)
	mv.add_child(menu_help)
	add_child(menu_panel)
	fader = ColorRect.new(); fader.color = Color(0.03, 0.05, 0.09, 0); fader.set_anchors_preset(Control.PRESET_FULL_RECT)
	fader.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(fader)
	G.toast.connect(_toast)
	G.state_changed.connect(_refresh_hud)

func _label(f: Font, size: int, pos: Vector2) -> Label:
	var l := Label.new()
	l.add_theme_font_override("font", f)
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.8))
	l.add_theme_constant_override("shadow_offset_x", 1)
	l.add_theme_constant_override("shadow_offset_y", 1)
	l.position = pos
	return l

var intro_lines := []

# 도입 전투가 끝나면 그제야 이야기를 짧게 들려준다.
func prologue_done() -> void:
	if not G.flags.get("seen_intro", false):
		run_dialog("intro_cut", "")

func busy() -> bool:
	return dlg.visible or menu_panel.visible or _fading or _ending

# ---------- HUD ----------
func _refresh_hud() -> void:
	hud_label.text = "Lv %d  ₩%d" % [G.level, G.credits]
	var t := ""
	for id in G.quests:
		if G.quests[id]["state"] != "done" and DB.quests[id].get("main", false):
			t = str(DB.quests[id]["title"])
			var pr := G.quest_progress(id)
			if pr != "":
				t += "\n" + pr
			break
	quest_label.text = t

func _draw_bars() -> void:
	if world == null:
		return
	var y := 3.0
	for p in world.players:
		var mh := float(G.max_hp())
		bars.draw_rect(Rect2(4, y, 62, 6), Color("0e1a2b"))
		bars.draw_rect(Rect2(5, y + 1, 60.0 * clamp(p.hp / mh, 0, 1), 4), Color("e2574c") if p.idx == 0 else Color("e27b9a"))
		bars.draw_rect(Rect2(4, y + 7, 62, 4), Color("0e1a2b"))
		bars.draw_rect(Rect2(5, y + 8, 60.0 * clamp(p.energy / float(G.max_energy()), 0, 1), 2), Color("4fbfb0"))
		bars.draw_string(font9, Vector2(68, y + 8), "%dP" % (p.idx + 1), HORIZONTAL_ALIGNMENT_LEFT, -1, 10, Color("ece4d2"))
		y += 12
	hud_label.position.y = y + 1
	# 보스 체력
	for e in world.enemies:
		if e.data.get("boss", false) and e.aggro:
			bars.draw_rect(Rect2(60, 168, 200, 6), Color("0e1a2b"))
			bars.draw_rect(Rect2(61, 169, 198.0 * clamp(float(e.hp) / e.max_hp, 0, 1), 4), Color("f29d38"))
			bars.draw_string(font9, Vector2(60, 165), str(e.data["name"]), HORIZONTAL_ALIGNMENT_LEFT, -1, 10, Color("ece4d2"))
			break

func _process(delta: float) -> void:
	if world:
		bars.queue_redraw()
	_flash_t -= delta
	flash_label.modulate.a = clamp(_flash_t, 0, 1)
	if dlg.visible and _line_i < _lines.size():
		var full: String = str(_lines[_line_i].get("text", ""))
		if _typed < full.length():
			_typed += delta * 40.0
			dlg_text.text = full.substr(0, int(_typed))
	_handle_input()

func show_area(name: String) -> void:
	banner.text = "— %s —" % name
	var tw := create_tween()
	tw.tween_property(banner, "modulate:a", 1.0, 0.4)
	tw.tween_interval(1.4)
	tw.tween_property(banner, "modulate:a", 0.0, 0.6)
	_refresh_hud()

func _toast(text: String) -> void:
	Net.send_ui_text(text)
	var l := _label(font9, 10, Vector2.ZERO)
	l.text = text
	toast_box.add_child(l)
	while toast_box.get_child_count() > 4:
		toast_box.get_child(0).queue_free()
		toast_box.remove_child(toast_box.get_child(0))
	var tw := create_tween()
	tw.tween_interval(2.6)
	tw.tween_property(l, "modulate:a", 0.0, 0.5)
	tw.tween_callback(l.queue_free)

func flash(text: String) -> void:
	flash_label.text = text
	_flash_t = 2.0

func damage_number(world_pos: Vector2, n: int, mine := false) -> void:
	if world == null:
		return
	var l := _label(font9, 10, world_pos - Vector2(6, 0))
	l.text = str(n)
	l.modulate = Color("e2574c") if mine else Color("ece4d2")
	l.z_index = 20
	world.add_child(l)
	var tw := l.create_tween()
	tw.tween_property(l, "position:y", world_pos.y - 12, 0.5)
	tw.parallel().tween_property(l, "modulate:a", 0.0, 0.5)
	tw.tween_callback(l.queue_free)

func fade(cb: Callable) -> void:
	_fading = true
	var tw := create_tween()
	tw.tween_property(fader, "color:a", 1.0, 0.25)
	tw.tween_callback(cb)
	tw.tween_property(fader, "color:a", 0.0, 0.3)
	tw.tween_callback(func(): _fading = false)

# ---------- 대화 ----------
func show_text(text: String) -> void:
	_open_dialog([{"who": "", "text": text}], "", [], [])

func run_dialog(id: String, speaker: String) -> void:
	var d: Dictionary = DB.dialogs.get(id, {})
	if d.is_empty():
		return
	var lines: Array = []
	for l in d.get("lines", []):
		lines.append(l)
	_dlg_id = id
	_open_dialog(lines, speaker, d.get("choices", []), d.get("actions", []))

var _actions: Array = []
func _open_dialog(lines: Array, _speaker: String, choices: Array, actions: Array) -> void:
	if lines.is_empty():
		lines = [{"who": "", "text": "…"}]
	_lines = lines; _line_i = 0; _typed = 0.0
	_choices = choices; _actions = actions; _choice_i = 0
	for c in dlg_choices.get_children(): c.queue_free()
	dlg.visible = true
	_show_line()

func _show_line() -> void:
	var l: Dictionary = _lines[_line_i]
	dlg_who.text = str(l.get("who", ""))
	dlg_who.visible = dlg_who.text != ""
	dlg_text.text = ""
	_typed = 0.0

func _advance() -> void:
	var full: String = str(_lines[_line_i].get("text", ""))
	if _typed < full.length():
		_typed = full.length(); dlg_text.text = full
		return
	if _line_i < _lines.size() - 1:
		_line_i += 1
		G.sfx("talk")
		_show_line()
		return
	if not _choices.is_empty() and dlg_choices.get_child_count() == 0:
		_draw_choices()
		return
	if not _choices.is_empty():
		var go := str(_choices[_choice_i].get("goto", ""))
		dlg.visible = false
		_run_actions(_actions)
		if go != "":
			run_dialog(go, "")
		return
	dlg.visible = false
	_run_actions(_actions)

func _draw_choices() -> void:
	for c in dlg_choices.get_children(): c.queue_free()
	for i in _choices.size():
		var l := _label(font9, 10, Vector2.ZERO)
		l.text = ("▶ " if i == _choice_i else "   ") + str(_choices[i]["text"])
		l.modulate = Color("f29d38") if i == _choice_i else Color("ece4d2")
		dlg_choices.add_child(l)
	dlg.size.y = 56 + 12 * _choices.size()
	dlg.position.y = 174 - dlg.size.y

func _run_actions(acts: Array) -> void:
	for a in acts:
		if a.has("set_flag"): G.set_flag(str(a["set_flag"]))
		if a.has("give_item"): G.give(str(a["give_item"]), int(a.get("n", 1)))
		if a.has("take_item"): G.take(str(a["take_item"]), int(a.get("n", 1)))
		if a.has("start_quest"): G.start_quest(str(a["start_quest"]))
		if a.has("complete_quest"): G.complete_quest(str(a["complete_quest"]))
		if a.has("give_credits"):
			G.credits += int(a["give_credits"]); G.sfx("coin")
		if a.has("heal"):
			world.heal_all(); G.sfx("heal"); flash("몸이 개운해졌다.")
		if a.has("shop"): open_shop(str(a["shop"]))
		if a.has("teleport"):
			var t: Dictionary = a["teleport"]
			world.change_map(str(t["map"]), Vector2i(int(t["x"]), int(t["y"])))
		if a.has("end_game"): _play_ending()
	dlg.size.y = 56; dlg.position.y = 118
	G.state_changed.emit()

# ---------- 메뉴 ----------
func open_menu(title: String, build: Callable, help := "") -> void:
	_menu_build = build
	menu_title.text = title
	menu_help.text = help
	_menu_i = 0
	menu_panel.visible = true
	_rebuild_menu()

func _rebuild_menu() -> void:
	_menu_items = _menu_build.call()
	_menu_i = clamp(_menu_i, 0, max(0, _menu_items.size() - 1))
	for c in menu_list.get_children():
		menu_list.remove_child(c); c.queue_free()
	var start: int = max(0, _menu_i - 8)
	for i in range(start, min(_menu_items.size(), start + 9)):
		var it: Dictionary = _menu_items[i]
		var row := HBoxContainer.new()
		var a := _label(font9, 10, Vector2.ZERO)
		a.text = ("▶ " if i == _menu_i else "   ") + str(it["label"])
		a.custom_minimum_size.x = 170
		a.modulate = Color("f29d38") if i == _menu_i else (Color("8a8f99") if it.get("dim", false) else Color("ece4d2"))
		var b := _label(font9, 10, Vector2.ZERO)
		b.text = str(it.get("right", ""))
		b.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		b.custom_minimum_size.x = 72
		row.add_child(a); row.add_child(b)
		menu_list.add_child(row)
	if _menu_items.is_empty():
		var l := _label(font9, 10, Vector2.ZERO); l.text = "   (비어 있음)"; menu_list.add_child(l)
	elif _menu_items[_menu_i].has("desc"):
		menu_help.text = str(_menu_items[_menu_i]["desc"])

func close_menu() -> void:
	menu_panel.visible = false

func _handle_input() -> void:
	var ok := Input.is_action_just_pressed("p1_interact") or Input.is_action_just_pressed("p2_interact") or Input.is_action_just_pressed("ui_accept") or Input.is_action_just_pressed("p1_attack")
	var up := Input.is_action_just_pressed("p1_up") or Input.is_action_just_pressed("p2_up") or Input.is_action_just_pressed("ui_up")
	var down := Input.is_action_just_pressed("p1_down") or Input.is_action_just_pressed("p2_down") or Input.is_action_just_pressed("ui_down")
	var back := Input.is_action_just_pressed("menu") or Input.is_action_just_pressed("ui_cancel")
	if _ending:
		return
	if dlg.visible:
		if dlg_choices.get_child_count() > 0:
			if up: _choice_i = (_choice_i - 1 + _choices.size()) % _choices.size(); _draw_choices(); G.sfx("select")
			if down: _choice_i = (_choice_i + 1) % _choices.size(); _draw_choices(); G.sfx("select")
		if ok:
			_advance()
		return
	if menu_panel.visible:
		if up and _menu_items.size() > 0: _menu_i = (_menu_i - 1 + _menu_items.size()) % _menu_items.size(); _rebuild_menu(); G.sfx("select")
		if down and _menu_items.size() > 0: _menu_i = (_menu_i + 1) % _menu_items.size(); _rebuild_menu(); G.sfx("select")
		if ok and _menu_items.size() > 0:
			var it: Dictionary = _menu_items[_menu_i]
			if it.has("do"):
				it["do"].call()
				if menu_panel.visible:
					_rebuild_menu()
		elif back or Input.is_action_just_pressed("inventory") or Input.is_action_just_pressed("quests"):
			close_menu()
		return
	if world == null or _fading or world.remote:
		return
	if Input.is_action_just_pressed("inventory"):
		open_inventory()
	elif Input.is_action_just_pressed("quests"):
		open_quests()
	elif back:
		open_pause()

func open_inventory() -> void:
	open_menu("가방", _inv_items, "골라서 쓰거나 장착한다.")

func _inv_items() -> Array:
	var out := []
	var ids := G.inventory.keys()
	ids.sort()
	for id in ids:
		var d: Dictionary = DB.items.get(id, {})
		var t := str(d.get("type", ""))
		var eq: bool = id == G.weapon or id == G.gun or id == G.armor
		var stat := ""
		if t == "weapon": stat = "공격 %d" % int(d.get("atk", 0))
		elif t == "gun": stat = "사격 %d" % int(d.get("atk", 0))
		elif t == "armor": stat = "방어 %d" % int(d.get("def", 0))
		out.append({"label": ("[장착] " if eq else "") + DB.item_name(id), "right": "x%d" % G.count(id),
			"desc": "%s %s" % [stat, str(d.get("desc", ""))], "do": _use_item.bind(id)})
	return out

func _use_item(id: String) -> void:
	var d: Dictionary = DB.items.get(id, {})
	var t := str(d.get("type", ""))
	if t == "weapon":
		G.weapon = id; G.sfx("select"); flash("%s 쥠" % d["name"])
	elif t == "gun":
		G.gun = id; G.sfx("select"); flash("%s 챙김" % d["name"])
	elif t == "armor":
		G.armor = id; G.sfx("select"); flash("%s 입음" % d["name"])
	elif t == "consumable":
		var target = world.players[0]
		for p in world.players:
			if not p.is_down() and p.hp < target.hp:
				target = p
		target.hp = min(G.max_hp(), target.hp + int(d.get("heal", 0)))
		target.energy = min(G.max_energy(), target.energy + int(d.get("energy", 0)))
		G.take(id)
		G.sfx("heal")
		flash("%dP: %s 사용" % [target.idx + 1, d["name"]])
	else:
		flash(str(d.get("desc", "쓸 데가 따로 있다.")))
	G.state_changed.emit()

func open_quests() -> void:
	open_menu("할 일", _quest_items)

func _quest_items() -> Array:
	var out := []
	for done in [false, true]:
		for id in G.quests:
			var st: String = G.quests[id]["state"]
			if (st == "done") != done:
				continue
			var d: Dictionary = DB.quests[id]
			out.append({"label": ("★ " if d.get("main", false) else "") + str(d["title"]), "right": "끝" if done else G.quest_progress(id),
				"desc": str(d.get("desc", "")), "dim": done})
	return out

var _shop_id := ""
func open_shop(id: String) -> void:
	_shop_id = id
	open_menu(str(DB.shops.get(id, {}).get("name", "가게")), _shop_items)

func _shop_items() -> Array:
	var out := []
	for it in DB.shops.get(_shop_id, {}).get("sells", []):
		if not DB.items.has(it):
			continue
		var d: Dictionary = DB.items[it]
		var price := int(d.get("price", 10))
		out.append({"label": str(d["name"]) + ("  (%d개)" % G.count(it) if G.count(it) > 0 else ""), "right": "₩%d" % price,
			"desc": "₩%d 있음. %s" % [G.credits, str(d.get("desc", ""))], "dim": G.credits < price, "do": _buy.bind(it)})
	return out

func _buy(it: String) -> void:
	var d: Dictionary = DB.items[it]
	var price := int(d.get("price", 10))
	if G.credits >= price:
		G.credits -= price
		G.give(it, 1, true)
		G.sfx("coin")
		flash("%s 샀다. 남은 돈 ₩%d" % [d["name"], G.credits])
	else:
		flash("돈이 모자라다.")

func open_pause() -> void:
	open_menu("잠깐 멈춤", _pause_items)

func _pause_items() -> Array:
	var out := []
	out.append({"label": "계속하기", "do": close_menu})
	if not G.online or multiplayer.is_server():
		out.append({"label": "저장하기", "do": _do_save})
	out.append({"label": "가방 (I)", "do": open_inventory})
	out.append({"label": "할 일 (Q)", "do": open_quests})
	out.append({"label": "처음 화면으로", "do": _to_title})
	var mins := int(G.play_time / 60.0)
	out.append({"label": "플레이 시간", "right": "%d시간 %d분" % [mins / 60, mins % 60]})
	return out

func _do_save() -> void:
	G.save_game(); flash("저장했다.")

func _to_title() -> void:
	close_menu(); game_ended.emit()

func _play_ending() -> void:
	_ending = true
	G.play_music("ending")
	G.save_game()
	var lines: Array = DB.story.get("ending", [])
	var box := VBoxContainer.new()
	box.position = Vector2(20, 30); box.size = Vector2(280, 120)
	box.alignment = BoxContainer.ALIGNMENT_CENTER
	var bg := ColorRect.new(); bg.color = Color(0.03, 0.05, 0.09, 0); bg.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(bg); add_child(box)
	var tw := create_tween()
	tw.tween_property(bg, "color:a", 1.0, 2.0)
	for line in lines + ["", "잔광 2100", "끝까지 함께해 줘서 고맙다."]:
		var l := _label(font9, 10, Vector2.ZERO)
		l.text = str(line); l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART; l.custom_minimum_size.x = 280
		l.modulate.a = 0
		box.add_child(l)
		tw.tween_property(l, "modulate:a", 1.0, 1.2)
		tw.tween_interval(1.6)
	tw.tween_interval(4.0)
	tw.tween_callback(_end_done.bind(bg, box))

func _end_done(bg: Node, box: Node) -> void:
	_ending = false
	bg.queue_free(); box.queue_free()
	game_ended.emit()
