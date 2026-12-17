extends PanelContainer
## Terminal breach: repeat a direction sequence before the trace timer runs
## out. A wrong key scrambles the sequence and costs time. Harder terminals
## have longer sequences and hide each arrow after a short preview.

const Hud := preload("res://scripts/ui/hud.gd")
const ARROWS := ["move_up", "move_down", "move_left", "move_right"]
const GLYPH := {"move_up": "↑", "move_down": "↓", "move_left": "←", "move_right": "→"}

var _len := 4
var _seq: Array = []
var _pos := 0
var _time := 8.0
var _preview := 0.0
var _done: Callable
var _label: Label
var _timer: Label

func setup(difficulty: int, done: Callable) -> void:
	_len = clamp(difficulty, 3, 9)
	_time = 5.0 + _len * 1.1
	_done = done

func _ready() -> void:
	add_theme_stylebox_override("panel", Hud.panel_style(Hud.CYAN))
	position = Vector2(140, 80)
	custom_minimum_size = Vector2(200, 90)
	var v := VBoxContainer.new()
	add_child(v)
	var t := Label.new()
	t.text = "// BREACH  — 방향키 순서를 그대로 입력"
	t.add_theme_font_size_override("font_size", 8)
	t.add_theme_color_override("font_color", Hud.CYAN)
	v.add_child(t)
	_label = Label.new()
	_label.add_theme_font_size_override("font_size", 16)
	_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	v.add_child(_label)
	_timer = Label.new()
	_timer.add_theme_font_size_override("font_size", 8)
	_timer.add_theme_color_override("font_color", Hud.PINK)
	v.add_child(_timer)
	_scramble()

func _scramble() -> void:
	_seq.clear()
	for i in _len:
		_seq.append(ARROWS.pick_random())
	_pos = 0
	_preview = 0.8 + _len * 0.25 if _len >= 6 else 999.0

func _process(delta: float) -> void:
	_time -= delta
	_preview -= delta
	var parts: Array = []
	for i in _seq.size():
		if i < _pos:
			parts.append("■")
		elif _preview > 0.0 or i == _pos:
			parts.append(GLYPH[_seq[i]])
		else:
			parts.append("?")
	_label.text = " ".join(parts)
	_timer.text = "추적까지 %.1f초   [ESC] 포기" % max(_time, 0.0)
	if _time <= 0.0:
		_finish(false)

func _unhandled_input(e: InputEvent) -> void:
	if e.is_echo() or not e.is_pressed():
		return
	if e.is_action_pressed("pause"):
		get_viewport().set_input_as_handled()
		_finish(false)
		return
	for a in ARROWS:
		if e.is_action_pressed(a):
			get_viewport().set_input_as_handled()
			if a == _seq[_pos]:
				_pos += 1
				if _pos >= _seq.size():
					_finish(true)
			else:
				_time -= 1.5
				_scramble()
			return

func _finish(ok: bool) -> void:
	GameState.toast.emit("접속 성공." if ok else "추적 감지 — 접속 실패.")
	_done.call(ok)
	queue_free()
