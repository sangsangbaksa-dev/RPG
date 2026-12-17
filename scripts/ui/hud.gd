extends CanvasLayer
## In-game UI: status bars, quest tracker, toasts, dialogue, and modal panels
## (hacking, shop, pause). Dialogue is local to the player who started it;
## its side effects go through GameState so the whole party gets them.

const PORTRAITS := preload("res://assets/ui/portraits.png")
const PINK := Color("ff3d7f")
const CYAN := Color("2de2e6")
const AMBER := Color("ffb000")
const INK := Color(0.03, 0.04, 0.09, 0.88)

var world: Node
var _status: Label
var _quest: Label
var _area: Label
var _hint: Label
var _toasts: VBoxContainer
var _bars: Control
var _dlg: PanelContainer
var _dlg_portrait: TextureRect
var _dlg_name: Label
var _dlg_text: Label
var _dlg_choices: VBoxContainer
var _lines: Array = []
var _line_i := 0
var _npc := ""
var _reveal := 0.0
var _panel: Control
var _area_t := 0.0

func _ready() -> void:
	layer = 10
	process_mode = Node.PROCESS_MODE_ALWAYS
	var root := Control.new()
	root.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(root)
	_bars = Control.new()
	_bars.position = Vector2(6, 6)
	_bars.draw.connect(_draw_bars)
	root.add_child(_bars)
	_status = _label(root, Vector2(6, 24), 8, Color(0.85, 0.9, 1.0))
	_quest = _label(root, Vector2(300, 6), 8, AMBER)
	_quest.size = Vector2(174, 60)
	_quest.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_quest.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_area = _label(root, Vector2(0, 100), 16, CYAN)
	_area.size = Vector2(480, 30)
	_area.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_hint = _label(root, Vector2(0, 248), 8, Color.WHITE)
	_hint.size = Vector2(480, 12)
	_hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_toasts = VBoxContainer.new()
	_toasts.position = Vector2(6, 60)
	_toasts.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(_toasts)
	_build_dialogue(root)
	GameState.toast.connect(toast)
	GameState.changed.connect(_refresh_quest)
	_refresh_quest()

func _label(parent: Node, pos: Vector2, size: int, col: Color) -> Label:
	var l := Label.new()
	l.position = pos
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", col)
	l.add_theme_color_override("font_outline_color", Color.BLACK)
	l.add_theme_constant_override("outline_size", 3)
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	parent.add_child(l)
	return l

static func panel_style(border: Color) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = INK
	sb.border_color = border
	sb.set_border_width_all(1)
	sb.set_content_margin_all(6)
	return sb

func _build_dialogue(root: Control) -> void:
	_dlg = PanelContainer.new()
	_dlg.add_theme_stylebox_override("panel", panel_style(CYAN))
	_dlg.position = Vector2(20, 186)
	_dlg.size = Vector2(440, 78)
	_dlg.visible = false
	root.add_child(_dlg)
	var h := HBoxContainer.new()
	h.add_theme_constant_override("separation", 8)
	_dlg.add_child(h)
	_dlg_portrait = TextureRect.new()
	_dlg_portrait.custom_minimum_size = Vector2(48, 48)
	_dlg_portrait.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	_dlg_portrait.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	h.add_child(_dlg_portrait)
	var v := VBoxContainer.new()
	v.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	h.add_child(v)
	_dlg_name = Label.new()
	_dlg_name.add_theme_font_size_override("font_size", 8)
	_dlg_name.add_theme_color_override("font_color", PINK)
	v.add_child(_dlg_name)
	_dlg_text = Label.new()
	_dlg_text.add_theme_font_size_override("font_size", 9)
	_dlg_text.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_dlg_text.custom_minimum_size = Vector2(370, 30)
	v.add_child(_dlg_text)
	_dlg_choices = VBoxContainer.new()
	v.add_child(_dlg_choices)

# ---------------- status ----------------

func _draw_bars() -> void:
	var me: Node = world.local_player() if world else null
	if me == null:
		return
	var mhp := float(GameState.max_hp())
	_bars.draw_rect(Rect2(0, 0, 102, 7), Color(0, 0, 0, 0.7))
	_bars.draw_rect(Rect2(1, 1, 100 * me.hp / mhp, 5), PINK)
	_bars.draw_rect(Rect2(0, 9, 102, 5), Color(0, 0, 0, 0.7))
	_bars.draw_rect(Rect2(1, 10, 100 * me.energy / me.MAX_ENERGY, 3), CYAN)
	# party
	var i := 0
	for p in world.all_players():
		if p == me:
			continue
		var y := 40 + i * 6
		_bars.draw_rect(Rect2(0, y, 40, 4), Color(0, 0, 0, 0.7))
		_bars.draw_rect(Rect2(0, y, 40 * p.hp / mhp, 4), Net.PLAYER_COLORS[p.slot] if not p.downed else Color.DIM_GRAY)
		i += 1

func _process(delta: float) -> void:
	_bars.queue_redraw()
	var s := GameState.s
	var gun: String = Db.items.get(s.weapon, {}).get("name", "")
	_status.text = "Lv.%d  ₵%d  치료 %d  EMP %d  %s" % [s.level, s.credits,
		GameState.count("medkit") + GameState.count("noodle_bowl"), GameState.count("emp_grenade"), gun]
	_area_t -= delta
	_area.modulate.a = clamp(_area_t, 0.0, 1.0)
	_update_hint()
	if _dlg.visible:
		_reveal += delta * 45.0
		_dlg_text.visible_characters = int(_reveal)
	var me: Node = world.local_player() if world else null
	if me and me.downed and Net.is_online():
		_hint.text = "쓰러짐 — 동료가 곁에 서면 일어난다"

func _update_hint() -> void:
	_hint.text = ""
	var me: Node = world.local_player() if world else null
	if me == null or is_busy():
		return
	for st in world.statics.get_children():
		if st.can_interact() and st.global_position.distance_to(me.global_position) < 22:
			_hint.text = "[E] " + st.hint()
			return

func on_map_loaded(m: Dictionary) -> void:
	_area.text = m.get("name", "")
	_area_t = 2.5
	_refresh_quest()

func _refresh_quest() -> void:
	var lines: Array = []
	for id in GameState.s.quests:
		var q: Dictionary = GameState.s.quests[id]
		if q.done or not Db.quests.has(id):
			continue
		var def: Dictionary = Db.quests[id]
		var step: Dictionary = def.steps[q.step]
		var cnt := int(step.get("count", 1))
		var prog := " (%d/%d)" % [q.progress, cnt] if cnt > 1 else ""
		lines.append(("◆ " if def.get("main", false) else "◇ ") + def.title + "\n  " + step.text + prog)
	_quest.text = "\n".join(lines.slice(0, 3))

func toast(text: String) -> void:
	if text.is_empty():
		return
	var l := _label(_toasts, Vector2.ZERO, 8, Color.WHITE)
	l.text = text
	var tw := create_tween()
	tw.tween_interval(2.6)
	tw.tween_property(l, "modulate:a", 0.0, 0.6)
	tw.tween_callback(l.queue_free)
	while _toasts.get_child_count() > 5:
		_toasts.get_child(0).free()

# ---------------- modal state ----------------

func is_busy() -> bool:
	return _dlg.visible or _panel != null

func open_panel(c: Control) -> void:
	if _panel:
		_panel.queue_free()
	_panel = c
	c.tree_exited.connect(func(): if _panel == c: _panel = null)
	get_child(0).add_child(c)

func _unhandled_input(e: InputEvent) -> void:
	if _dlg.visible:
		if e.is_action_pressed("interact") or e.is_action_pressed("attack"):
			get_viewport().set_input_as_handled()
			if _dlg_text.visible_characters < _dlg_text.text.length():
				_reveal = 9999
			elif _dlg_choices.get_child_count() == 0:
				_next_line()
		return
	if e.is_action_pressed("pause") and _panel == null:
		get_viewport().set_input_as_handled()
		open_panel(preload("res://scripts/ui/pause_menu.gd").new(world))

# ---------------- dialogue ----------------

## Resolves {"variants": [{"req": "...", "id": "..."}]} entries to lines.
func _resolve(id: String) -> Array:
	var d: Variant = Db.dialogue.get(id, [])
	if typeof(d) == TYPE_DICTIONARY:
		for v in d.get("variants", []):
			if GameState.check(v.get("req", "")):
				return _resolve(v.id)
		return []
	return d

func open_dialogue(id: String, npc_id := "") -> void:
	_lines = _resolve(id)
	if _lines.is_empty():
		return
	_npc = npc_id
	_line_i = -1
	_dlg.visible = true
	_next_line()

func _next_line() -> void:
	_line_i += 1
	while _line_i < _lines.size() and not GameState.check(_lines[_line_i].get("req", "")):
		_line_i += 1
	if _line_i >= _lines.size():
		_dlg.visible = false
		if not _npc.is_empty():
			GameState.event("talk", _npc)
		return
	var ln: Dictionary = _lines[_line_i]
	var who: String = ln.get("who", "")
	_dlg_name.text = Db.dialogue.get("_names", {}).get(who, who)
	var pi := int(Db.dialogue.get("_portraits", {}).get(who, -1))
	if pi >= 0:
		var at := AtlasTexture.new()
		at.atlas = PORTRAITS
		at.region = Rect2(pi * 32, 0, 32, 32)
		_dlg_portrait.texture = at
	else:
		_dlg_portrait.texture = null
	_dlg_text.text = ln.text
	_reveal = 0.0
	_dlg_text.visible_characters = 0
	for c in _dlg_choices.get_children():
		c.queue_free()
	_run_actions(ln.get("do", []))
	var first: Button = null
	for ch in ln.get("choices", []):
		if not GameState.check(ch.get("req", "")):
			continue
		var b := Button.new()
		b.text = "▸ " + ch.text
		b.add_theme_font_size_override("font_size", 8)
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		b.flat = true
		b.pressed.connect(_choose.bind(ch))
		_dlg_choices.add_child(b)
		if first == null:
			first = b
	if first:
		first.call_deferred("grab_focus")

func _choose(ch: Dictionary) -> void:
	for c in _dlg_choices.get_children():
		c.queue_free()
	_run_actions(ch.get("do", []))
	if ch.has("goto"):
		_lines = _resolve(ch.goto)
		_line_i = -1
	if _dlg.visible:
		_next_line()

func _run_actions(actions: Array) -> void:
	for a in actions:
		var p: PackedStringArray = String(a).split(":")
		match p[0]:
			"flag": GameState.set_flag(p[1])
			"quest": GameState.start_quest(p[1])
			"give": GameState.add_item(p[1], int(p[2]) if p.size() > 2 else 1)
			"take": GameState.add_item(p[1], -(int(p[2]) if p.size() > 2 else 1))
			"credits": GameState.add_credits(int(p[1]))
			"event": GameState.event(p[1], p[2])
			"heal":
				var me: Node = world.local_player()
				if me:
					me.heal(9999)
			"shop":
				_dlg.visible = false
				open_panel(preload("res://scripts/ui/shop.gd").new())
			"map":
				_dlg.visible = false
				if multiplayer.is_server():
					world.change_map(p[1], p[2] if p.size() > 2 else "")
			"end":
				_dlg.visible = false

# ---------------- ending ----------------

func show_ending() -> void:
	var c := ColorRect.new()
	c.color = Color(0, 0, 0, 0)
	c.set_anchors_preset(Control.PRESET_FULL_RECT)
	var l := Label.new()
	l.set_anchors_preset(Control.PRESET_FULL_RECT)
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	l.add_theme_font_size_override("font_size", 10)
	var t := int(GameState.s.playtime)
	var epilogue := "비가 그쳤다. 기억은 주인에게 돌아갔고, 도시는 한동안 시끄러웠다."
	if GameState.flag("end_erase"):
		epilogue = "클라우드는 꺼졌다. 아무도 팔 기억이 없는 도시에서, 사람들은 다시 기억하기 시작했다."
	l.text = "AFTERGLOW 2100\n\n" + epilogue + "\n\n플레이 시간 %d:%02d  ·  Lv.%d\n\n고마워, 운반자.\n\n[ESC] 메뉴로" % [t / 3600, (t / 60) % 60, GameState.s.level]
	c.add_child(l)
	open_panel(c)
	create_tween().tween_property(c, "color:a", 0.92, 2.0)
	c.focus_mode = Control.FOCUS_ALL
	c.grab_focus()
	c.gui_input.connect(func(e):
		if e.is_action_pressed("pause") or e.is_action_pressed("interact"):
			world.quit_requested.emit())
