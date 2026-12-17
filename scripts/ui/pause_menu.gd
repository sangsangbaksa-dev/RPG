extends PanelContainer
## Pause / loadout. The world keeps running in co-op, so this only pauses the
## tree in solo.

const Hud := preload("res://scripts/ui/hud.gd")

var world: Node

func _init(w: Node) -> void:
	world = w

func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	if not Net.is_online():
		get_tree().paused = true
	tree_exiting.connect(func(): get_tree().paused = false)
	add_theme_stylebox_override("panel", Hud.panel_style(Hud.PINK))
	position = Vector2(150, 50)
	custom_minimum_size = Vector2(180, 150)
	var v := VBoxContainer.new()
	add_child(v)
	var s := GameState.s
	var info := Label.new()
	info.add_theme_font_size_override("font_size", 8)
	var implants: Array = s.implants.map(func(i): return _shop_name(i))
	info.text = "Lv.%d  XP %d   ₵%d\n임플란트: %s\n챕터 %d" % [s.level, s.xp, s.credits,
		", ".join(implants) if implants.size() > 0 else "없음", s.chapter]
	v.add_child(info)
	_button(v, "계속하기", queue_free)
	for slot in ["weapon", "melee"]:
		var owned: Array = Db.items.keys().filter(func(k):
			var d: Dictionary = Db.items[k]
			return d.get("type") == ("gun" if slot == "weapon" else "melee") and (GameState.count(k) > 0 or d.get("starter", false)))
		if owned.size() > 1:
			var cur: int = max(0, owned.find(s[slot]))
			var next: String = owned[(cur + 1) % owned.size()]
			_button(v, "%s 교체 → %s" % ["총" if slot == "weapon" else "근접", Db.items[next].name], func():
				GameState.set_weapon(slot, next)
				queue_free())
	if multiplayer.is_server():
		_button(v, "저장", func():
			GameState.save()
			GameState.toast.emit("저장 완료."))
	_button(v, "메뉴로 나가기", func():
		queue_free()
		world.quit_requested.emit())
	v.get_child(1).call_deferred("grab_focus")

func _shop_name(id: String) -> String:
	for e in Db.shop:
		if e.id == id:
			return e.name
	return id

func _button(parent: Node, text: String, cb: Callable) -> void:
	var b := Button.new()
	b.text = text
	b.add_theme_font_size_override("font_size", 8)
	b.pressed.connect(cb)
	parent.add_child(b)

func _unhandled_input(e: InputEvent) -> void:
	if e.is_action_pressed("pause"):
		get_viewport().set_input_as_handled()
		queue_free()
