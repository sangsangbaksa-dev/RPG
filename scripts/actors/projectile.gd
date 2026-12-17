extends Node2D
## Bullets move identically on every peer from their spawn data; only the
## server checks hits and frees them (which despawns them everywhere).

const TEX := preload("res://assets/sprites/fx.png")

var world: Node
var team := "player"
var vel := Vector2.ZERO
var dmg := 8.0
var pierce := false
var _life := 2.2
var _hit: Array = []

func setup(data: Dictionary, w: Node) -> void:
	world = w
	team = data.team
	position = data.pos
	vel = data.vel
	dmg = data.dmg
	pierce = data.pierce
	var s := Sprite2D.new()
	s.texture = TEX
	s.hframes = 8
	s.vframes = 2
	s.frame = data.frame
	s.rotation = vel.angle()
	add_child(s)

func _physics_process(delta: float) -> void:
	position += vel * delta
	_life -= delta
	if not multiplayer.is_server():
		return
	if _life <= 0.0:
		queue_free()
		return
	var q := PhysicsPointQueryParameters2D.new()
	q.position = global_position
	q.collision_mask = 1
	if not get_world_2d().direct_space_state.intersect_point(q, 1).is_empty():
		world.rpc("fx", "hit", global_position, 0.0)
		queue_free()
		return
	if team == "player":
		for e in world.entities.get_children():
			if e.get("dead") == false and e not in _hit and e.global_position.distance_to(global_position) < e.radius + 3:
				e.hurt(dmg, vel.normalized() * 40)
				_hit.append(e)
				if not pierce:
					queue_free()
					return
	else:
		for p in world.all_players():
			if not p.downed and p.global_position.distance_to(global_position + Vector2(0, -2)) < 7:
				world.hit_player(p, dmg, global_position)
				queue_free()
				return
