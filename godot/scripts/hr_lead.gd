extends CharacterBody3D
class_name HRLead

## The collision body stays level; only the imported +Z-facing rig bobs and turns.
const WALK_SPEED := 1.75
const STRIDE_LENGTH := 1.42 # meters per complete left/right cycle

var _model: Node3D
var _player: AnimationPlayer
var _face: MeshInstance3D
var _blink: int
var _smile: int
var _blink_at := randf_range(1.6, 3.8)
var _torso: Node3D
var _head: Node3D
var _arm_l: Node3D
var _arm_r: Node3D
var _leg_l: Node3D
var _leg_r: Node3D
var _shin_l: Node3D
var _shin_r: Node3D
var _torso_rest_y := 0.0
var _time := 0.0
var _phase := 0.0
var _blend := 0.0


func bind_model(model: Node3D) -> void:
	if not model:
		return
	add_child(model)
	model.rotation.y = -0.18
	_torso = model.find_child("Torso", true, false)
	_head = model.find_child("Head", true, false)
	_arm_l = model.find_child("Arm_L", true, false)
	_arm_r = model.find_child("Arm_R", true, false)
	_leg_l = model.find_child("Leg_L", true, false)
	_leg_r = model.find_child("Leg_R", true, false)
	_shin_l = model.find_child("Shin_L", true, false)
	_shin_r = model.find_child("Shin_R", true, false)
	if not (_torso and _head and _arm_l and _arm_r and _leg_l and _leg_r and _shin_l and _shin_r):
		push_warning("[HRLead] Missing walk pivots; using static model.")
		return
	_torso_rest_y = _torso.position.y
	_model = model
	_player = model.find_child("AnimationPlayer", true, false) as AnimationPlayer
	_face = model.find_child("Face", true, false) as MeshInstance3D
	if _face:
		_blink = _face.find_blend_shape_by_name(&"Blink")
		_smile = _face.find_blend_shape_by_name(&"Smile")
		if _blink < 0 or _smile < 0:
			_face = null


func play_action(clip: StringName) -> void:
	if not _player or not _player.has_animation(clip):
		push_warning("[HRLead] Missing animation: " + clip)
		return
	stop_action()
	# The importer drops constant tracks. Reset the gait first so even joints
	# not keyed by this clip (e.g. the knees) start at rest.
	_blend = 0.0
	_model.position.y = 0.0
	_torso.position.y = _torso_rest_y
	for pivot in [_torso, _head, _arm_l, _arm_r, _leg_l, _leg_r, _shin_l, _shin_r]:
		pivot.rotation = Vector3.ZERO
	# Don't resume a half-finished procedural blink after a long action.
	_blink_at = _time + randf_range(1.6, 3.8)
	if _face:
		_face.set_blend_shape_value(_blink, 0.0)
		_face.set_blend_shape_value(_smile, 0.0)
	_player.play(clip)
	_player.seek(0.0, true)


func stop_action() -> void:
	if _player and _player.is_playing():
		# Both ends of each clip are neutral. A stop alone would freeze the
		# elbows and leave the coffee mug visible after an interruption.
		_player.seek(0.0, true)
		_player.stop()


func walk(direction: Vector3, delta: float) -> void:
	velocity = direction * WALK_SPEED
	if _player and _player.is_playing():
		if velocity.is_zero_approx():
			return
		stop_action()
	var travel := Vector3.ZERO
	if not velocity.is_zero_approx():
		move_and_slide()
		travel = get_position_delta()
	if not _model:
		return
	if travel.length_squared() > 0.000001:
		var yaw := atan2(travel.x, travel.z)
		_model.rotation.y = lerp_angle(_model.rotation.y, yaw, 1.0 - exp(-14.0 * delta))

	# Advance by *actual* distance so the lead slows when sliding and idles at walls.
	var distance := travel.length()
	_time += delta
	_phase = fmod(_phase + distance * TAU / STRIDE_LENGTH, TAU)
	var speed := clampf(distance / (WALK_SPEED * delta), 0.0, 1.0)
	_blend = lerpf(_blend, speed, 1.0 - exp(-16.0 * delta))
	_animate()
	if _face:
		_animate_face(delta)


func _animate_face(delta: float) -> void:
	# Fast close, brief pause, slower reopening; vary the gap between blinks.
	var t := _time - _blink_at
	var blink := smoothstep(0.0, 0.06, t) * (1.0 - smoothstep(0.09, 0.21, t))
	_face.set_blend_shape_value(_blink, blink)
	if t >= 0.21:
		_blink_at = _time + randf_range(2.2, 5.2)

	# Ease out of the clip's last expression, independently of foot cadence.
	var target := 0.14 + 0.06 * sin(_time * 0.88) + 0.03 * sin(_time * 1.65) - 0.03 * _blend
	var current := _face.get_blend_shape_value(_smile)
	_face.set_blend_shape_value(_smile, lerpf(current, target, 1.0 - exp(-4.5 * delta)))


func _animate() -> void:
	var breath := sin(_time * 1.85)
	var swing := sin(_phase) * _blend
	var transfer := cos(_phase) * _blend
	# Knees fold only on the forward (unweighted) half of each step.
	var left_lift := maxf(transfer, 0.0) ** 2
	var right_lift := minf(transfer, 0.0) ** 2
	_leg_l.rotation.x = -0.41 * swing - 0.30 * left_lift
	_leg_r.rotation.x = 0.41 * swing - 0.30 * right_lift
	_shin_l.rotation.x = 0.60 * left_lift
	_shin_r.rotation.x = 0.60 * right_lift
	_model.position.y = -0.03 * swing * swing
	_arm_l.rotation.x = 0.34 * swing + 0.018 * breath
	_arm_r.rotation.x = -0.34 * swing + 0.018 * breath
	_torso.position.y = _torso_rest_y + 0.006 * breath
	_torso.rotation = Vector3(0.055 * _blend + 0.012 * breath, 0.075 * swing, 0.032 * transfer)
	_head.rotation = Vector3(-0.035 * _blend - 0.018 * breath, sin(_time * 0.78) * 0.055 - 0.05 * swing, -0.02 * transfer)
