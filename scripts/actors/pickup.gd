extends Node2D
## Dropped loot. Shared by the whole party; first player to touch it collects.

const ITEMS := preload("res://assets/sprites/items.png")

var world: Node
var item := "credits"
var amount := 1
var _t := 0.0
var _s: Sprite2D

func setup(data: Dictionary, w: Node) -> void:
	world = w
	item = data.item
	amount = int(data.amount)
	position = data.pos
	_s = Sprite2D.new()
	_s.texture = ITEMS
	_s.hframes = 8
	_s.vframes = 2
	_s.frame = 2 if item == "credits" else int(Db.items.get(item, {}).get("icon", 0))
	_s.scale = Vector2(0.75, 0.75)
	add_child(_s)

func _process(delta: float) -> void:
	_t += delta
	_s.position.y = sin(_t * 4.0) * 1.5
	if not multiplayer.is_server():
		return
	if _t > 0.4:
		for p in world.all_players():
			if not p.downed and p.global_position.distance_to(global_position) < 12:
				if item == "credits":
					GameState.add_credits(amount)
				else:
					GameState.add_item(item, amount)
				queue_free()
				return
	if _t > 40.0:
		queue_free()
