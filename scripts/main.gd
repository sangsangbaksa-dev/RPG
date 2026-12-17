extends Node
## Root. Swaps between the title menu and the game world.

const World := preload("res://scripts/world/world.gd")
const MainMenu := preload("res://scripts/ui/main_menu.gd")

var menu: CanvasLayer
var world: Node2D

func _ready() -> void:
	Net.session_failed.connect(func(r): _to_menu(r))
	Net.disconnected.connect(func(): _to_menu("호스트와 연결이 끊겼어."))
	Net.session_started.connect(_on_session_started)
	_to_menu("")
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--smoke="):
			var t: Node = load("res://tests/smoke.gd").new()
			t.mode = a.get_slice("=", 1)
			add_child(t)

func _to_menu(message: String) -> void:
	if world:
		world.queue_free()
		world = null
	get_tree().paused = false
	if menu:
		menu.queue_free()
	menu = MainMenu.new()
	menu.name = "Menu"
	add_child(menu)
	menu.show_message(message)
	menu.start_requested.connect(_on_start)

func _on_start(kind: String, load_save: bool, address: String) -> void:
	if load_save and GameState.has_save():
		GameState.load_save()
	else:
		GameState.reset()
	match kind:
		"solo": Net.start_solo()
		"host": Net.host()
		"join": Net.join(address)

func _on_session_started() -> void:
	if menu:
		menu.queue_free()
		menu = null
	world = World.new()
	world.name = "World"
	world.quit_requested.connect(func():
		GameState.save()
		Net.close()
		Net.mode = "solo"
		_to_menu(""))
	add_child(world)
