extends Sprite2D
## Short one-shot visual effects. Purely cosmetic, never replicated as nodes.

const TEX := preload("res://assets/sprites/fx.png")
const ANIMS := {
	"hit": [2, 3, 4, 5], "slash": [8, 9, 10, 11], "boom": [12, 13, 14, 15],
	"emp": [6, 6, 6, 6], "sparkle": [7, 7, 7, 7],
}

var _frames: Array = []
var _t := 0.0
var _kind := ""

func setup(kind: String, pos: Vector2, rot: float) -> void:
	_kind = kind
	_frames = ANIMS.get(kind, [2])
	texture = TEX
	hframes = 8
	vframes = 2
	frame = _frames[0]
	position = pos
	rotation = rot
	if kind == "boom":
		scale = Vector2(2, 2)

func _process(delta: float) -> void:
	_t += delta
	if _kind == "emp":
		scale = Vector2.ONE * (1.0 + _t * 30.0)
		modulate.a = 1.0 - _t * 3.0
		if _t > 0.33:
			queue_free()
		return
	var i := int(_t * 18.0)
	if i >= _frames.size():
		queue_free()
	else:
		frame = _frames[i]
