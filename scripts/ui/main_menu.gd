extends CanvasLayer
## Title screen: solo (new/continue), host, join.

signal start_requested(kind: String, load_save: bool, address: String)

const Hud := preload("res://scripts/ui/hud.gd")
const BG := preload("res://assets/ui/title_bg.png")

var _msg: Label
var _addr: LineEdit
var _box: VBoxContainer

func _ready() -> void:
	var bg := TextureRect.new()
	bg.texture = BG
	bg.set_anchors_preset(Control.PRESET_FULL_RECT)
	bg.stretch_mode = TextureRect.STRETCH_SCALE
	add_child(bg)
	var title := Label.new()
	title.text = "AFTERGLOW 2100"
	title.position = Vector2(0, 34)
	title.size = Vector2(480, 30)
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	title.add_theme_font_size_override("font_size", 24)
	title.add_theme_color_override("font_color", Hud.PINK)
	title.add_theme_color_override("font_outline_color", Color("1a0820"))
	title.add_theme_constant_override("outline_size", 6)
	add_child(title)
	var sub := Label.new()
	sub.text = "잔광 · 신서울, 2100"
	sub.position = Vector2(0, 66)
	sub.size = Vector2(480, 14)
	sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	sub.add_theme_font_size_override("font_size", 9)
	sub.add_theme_color_override("font_color", Hud.CYAN)
	add_child(sub)
	var panel := PanelContainer.new()
	panel.add_theme_stylebox_override("panel", Hud.panel_style(Hud.CYAN))
	panel.position = Vector2(170, 100)
	panel.custom_minimum_size = Vector2(140, 0)
	add_child(panel)
	_box = VBoxContainer.new()
	panel.add_child(_box)
	if GameState.has_save():
		_button("이어하기", func(): start_requested.emit("solo", true, ""))
	_button("새 게임 (혼자)", func(): start_requested.emit("solo", false, ""))
	_button("코옵 호스트 (포트 %d)" % Net.PORT, func(): start_requested.emit("host", GameState.has_save(), ""))
	_addr = LineEdit.new()
	_addr.placeholder_text = "호스트 IP"
	_addr.text = "127.0.0.1"
	_addr.add_theme_font_size_override("font_size", 8)
	_box.add_child(_addr)
	_button("코옵 참가", func(): start_requested.emit("join", false, _addr.text))
	_button("종료", func(): get_tree().quit())
	_msg = Label.new()
	_msg.position = Vector2(0, 238)
	_msg.size = Vector2(480, 12)
	_msg.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_msg.add_theme_font_size_override("font_size", 8)
	_msg.add_theme_color_override("font_color", Hud.AMBER)
	add_child(_msg)
	var keys := Label.new()
	keys.text = "WASD 이동 · J 근접 · K 사격 · Space 대시 · Q EMP · R 치료 · E 상호작용 · ESC 메뉴"
	keys.position = Vector2(0, 254)
	keys.size = Vector2(480, 12)
	keys.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	keys.add_theme_font_size_override("font_size", 7)
	keys.modulate = Color(1, 1, 1, 0.7)
	add_child(keys)
	_box.get_child(0).call_deferred("grab_focus")

func _button(text: String, cb: Callable) -> void:
	var b := Button.new()
	b.text = text
	b.add_theme_font_size_override("font_size", 9)
	b.pressed.connect(func():
		_msg.text = "연결 중…" if text == "코옵 참가" else ""
		cb.call())
	_box.add_child(b)

func show_message(m: String) -> void:
	if _msg:
		_msg.text = m
	else:
		ready.connect(func(): _msg.text = m, CONNECT_ONE_SHOT)
