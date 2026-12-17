extends Node2D
# 플레이어 한 명. 입력은 world 가 넣어 준다(로컬 키보드나 네트워크).

var idx := 0              # 0 = 1P, 1 = 2P
var hp := 40
var energy := 20.0
var facing := Vector2.DOWN
var anim_t := 0.0
var moving := false
var attack_cd := 0.0
var shoot_cd := 0.0
var dash_cd := 0.0
var dash_t := 0.0
var dash_dir := Vector2.ZERO
var hurt_t := 0.0
var down_t := 0.0         # 쓰러져 있는 시간
var input := {"move": Vector2.ZERO, "attack": false, "shoot": false, "dash": false, "interact": false}
var sprite: Sprite2D
var shadow: Sprite2D

func setup(i: int) -> void:
	idx = i
	shadow = Sprite2D.new()
	shadow.texture = DB.texture("fx.png")
	shadow.hframes = 18
	shadow.frame = 12
	shadow.position = Vector2(0, -2)
	add_child(shadow)
	sprite = Sprite2D.new()
	sprite.texture = DB.texture("chars/player%d.png" % (i + 1))
	sprite.hframes = 3
	sprite.vframes = 4
	sprite.position = Vector2(0, -8)
	add_child(sprite)
	hp = G.max_hp()
	energy = G.max_energy()

func is_down() -> bool: return hp <= 0

func update_anim(delta: float) -> void:
	var row := 0
	if abs(facing.x) > abs(facing.y):
		row = 1 if facing.x < 0 else 2
	else:
		row = 3 if facing.y < 0 else 0
	if moving:
		anim_t += delta * 8.0
	else:
		anim_t = 0.0
	var col := 0 if not moving else (1 + int(anim_t) % 2)
	sprite.frame = row * 3 + col
	sprite.modulate = Color(1, 1, 1, 0.4 if is_down() else (0.5 if (hurt_t > 0 and int(hurt_t * 20) % 2 == 0) else 1.0))
	sprite.rotation = PI / 2 if is_down() else 0.0
