extends Node2D
# 적 하나. 판단은 world 의 시뮬레이션에서 돌린다.

var uid := 0
var kind := ""
var data := {}
var hp := 10
var max_hp := 10
var cd := 0.0
var state_t := 0.0
var charge_dir := Vector2.ZERO
var home := Vector2.ZERO
var hurt_t := 0.0
var anim_t := 0.0
var aggro := false
var sprite: Sprite2D

func setup(id: String, scale_hp: float) -> void:
	kind = id
	data = DB.enemies[id]
	max_hp = int(round(float(data["hp"]) * scale_hp))
	hp = max_hp
	var size := int(data.get("size", 16))
	var sh := Sprite2D.new()
	sh.texture = DB.texture("fx.png")
	sh.hframes = 18
	sh.frame = 12
	sh.position = Vector2(0, -2)
	if size > 16:
		sh.scale = Vector2(2, 2)
	add_child(sh)
	sprite = Sprite2D.new()
	sprite.texture = DB.texture("enemies/%s.png" % str(data.get("sprite", id)))
	sprite.hframes = 2
	sprite.position = Vector2(0, -size / 2.0)
	add_child(sprite)
	home = position
	cd = randf_range(0.3, float(data.get("cooldown", 1.0)))

func radius() -> float: return 5.0 if int(data.get("size", 16)) <= 16 else 11.0

func tick_anim(delta: float) -> void:
	anim_t += delta * (6.0 if aggro else 3.0)
	sprite.frame = int(anim_t) % 2
	hurt_t = max(0.0, hurt_t - delta)
	sprite.modulate = Color(2.5, 2.5, 2.5) if hurt_t > 0.05 else Color(1, 1, 1)
