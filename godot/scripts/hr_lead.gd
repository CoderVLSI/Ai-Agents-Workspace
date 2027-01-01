extends CharacterBody3D
class_name HRLead

## The collision body stays level; only the imported +Z-facing rig bobs and turns.
const WALK_SPEED := 1.75
const STRIDE_LENGTH := 1.42 # meters per complete left/right cycle

var _model: Node3D
var _player: AnimationPlayer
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
