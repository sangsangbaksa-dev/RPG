extends PanelContainer
## Vendor panel. Stock and prices come from data/shop.json; entries with a
## "requires" check appear as the story unlocks them.

const Hud := preload("res://scripts/ui/hud.gd")

var _list: VBoxContainer
var _credits: Label

func _ready() -> void:
	add_theme_stylebox_override("panel", Hud.panel_style(Hud.AMBER))
	position = Vector2(110, 40)
	custom_minimum_size = Vector2(260, 180)
	var v := VBoxContainer.new()
	add_child(v)
	_credits = Label.new()
	_credits.add_theme_font_size_override("font_size", 8)
	_credits.add_theme_color_override("font_color", Hud.AMBER)
	v.add_child(_credits)
	_list = VBoxContainer.new()
	v.add_child(_list)
	var close := Button.new()
	close.text = "닫기"
	close.add_theme_font_size_override("font_size", 8)
	close.pressed.connect(queue_free)
	v.add_child(close)
	GameState.changed.connect(_rebuild)
	_rebuild()

func _rebuild() -> void:
	_credits.text = "보유 ₵%d" % GameState.s.credits
	for c in _list.get_children():
		c.queue_free()
	var first: Button = null
	for e in Db.shop:
		if not GameState.check(e.get("requires", "")):
			continue
		var owned: bool = e.get("kind") == "implant" and GameState.has_implant(e.id)
		var b := Button.new()
		b.add_theme_font_size_override("font_size", 8)
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		b.text = "%s  ₵%d — %s" % [e.name, e.price, "장착됨" if owned else e.desc]
		b.disabled = owned or GameState.s.credits < e.price
		b.pressed.connect(func(): GameState.buy(e.id))
		_list.add_child(b)
		if first == null and not b.disabled:
			first = b
	if first:
		first.call_deferred("grab_focus")

func _unhandled_input(e: InputEvent) -> void:
	if e.is_action_pressed("pause"):
		get_viewport().set_input_as_handled()
		queue_free()
