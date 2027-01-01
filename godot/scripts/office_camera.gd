extends Camera3D
class_name OfficeCamera

## Smooth orbit / pan / zoom camera with numbered focus presets [0]-[5].
##
## Controls:
##   Left-drag / Right-drag  : Orbit around pivot
##   Middle-drag / Shift+drag: Pan pivot in camera XZ plane
##   Mouse wheel             : Zoom in/out
##   0..4                    : Focus presets (Overview, Antigravity, Codex, Claude, Hub)
##   5 / WASD                : Follow the HR lead
##   Arrow keys              : Walk while following, otherwise pan
##   R                       : Reset to Overview

signal preset_changed(preset_id: String)

@export var move_smooth: float = 7.5
@export var orbit_sensitivity: float = 0.0055
@export var pan_sensitivity: float = 0.006
@export var zoom_sensitivity: float = 0.55
@export var min_distance: float = 1.05
@export var max_distance: float = 13.5
@export var min_pitch: float = 0.06
@export var max_pitch: float = 1.38
@export var keyboard_pan_speed: float = 3.2

const ROOM_MIN := Vector3(-5.6, 0.45, -4.8)
const ROOM_MAX := Vector3(5.6, 3.0, 5.2)
const FOLLOW_OFFSET := Vector3(0, 0.94, 0)
const LEFT_WALL_LAYER := 2
const RIGHT_WALL_LAYER := 3
const BACK_WALL_LAYER := 4

var follow_target: Node3D

## Camera presets defined in Godot Y-up world coordinates.
## Desk positions match docs/art_bible.md:
##   Antigravity: (-3.2, 0, -0.7), yaw +0.35 rad
##   Codex:       ( 0.0, 0, -1.6), yaw  0.00 rad
##   Claude:      ( 3.2, 0, -0.7), yaw -0.35 rad
##   Wall Hub:    ( 0.0, 1.85, -4.3)
var _presets: Dictionary = {
	"overview": {
		"target": Vector3(0.0, 0.94, -1.2),
		"yaw": 0.0,
		"pitch": 0.32,
		"distance": 8.5,
	},
	"antigravity": {
		"target": Vector3(-3.18, 1.08, -0.82),
		"yaw": 0.62,
		"pitch": 0.25,
		"distance": 1.72,
	},
	"codex": {
		"target": Vector3(0.05, 1.12, -1.72),
		"yaw": 0.32,
		"pitch": 0.26,
		"distance": 1.68,
	},
	"claude": {
		"target": Vector3(3.16, 1.08, -0.82),
		"yaw": -0.62,
		"pitch": 0.24,
		"distance": 1.72,
	},
	"hub": {
		"target": Vector3(0.0, 1.85, -4.25),
		"yaw": 0.0,
		"pitch": 0.04,
		"distance": 3.25,
	},
	"walk": {
		"target": FOLLOW_OFFSET,
		"yaw": 0.0,
		"pitch": 0.30,
		"distance": 3.15,
	},
}

var _active_preset: String = "overview"

var _goal_target: Vector3 = Vector3(0.0, 1.08, -1.35)
var _goal_yaw: float = 0.0
var _goal_pitch: float = 0.40
var _goal_distance: float = 8.15

var _curr_target: Vector3 = Vector3(0.0, 1.08, -1.35)
var _curr_yaw: float = 0.0
var _curr_pitch: float = 0.40
var _curr_distance: float = 8.15

var _orbiting: bool = false
var _panning: bool = false
var _touch_points: Dictionary = {}


func _ready() -> void:
	fov = 48.0
	near = 0.05
	far = 120.0
	apply_preset("overview", true)


func register_cutaway_walls(room: Node3D) -> void:
	# Give each wall and its overhead lighting a separate camera culling layer.
	for mesh in room.find_children("*", "MeshInstance3D", true, false):
		var part := String(mesh.name)
		if part.begins_with("Floor_") or part.begins_with("Rug_"):
			continue
		var layer := BACK_WALL_LAYER
		if part.contains("_Left"):
			layer = LEFT_WALL_LAYER
		elif part.contains("_Right"):
			layer = RIGHT_WALL_LAYER
		mesh.layers = 1 << (layer - 1)


func register_preset(preset_id: String, target: Vector3, yaw: float, pitch: float, distance: float) -> void:
	_presets[preset_id] = {
		"target": target,
		"yaw": yaw,
		"pitch": pitch,
		"distance": distance,
	}


func get_active_preset() -> String:
	return _active_preset


func apply_preset(preset_id: String, instant: bool = false) -> void:
	if not _presets.has(preset_id):
		return
	if _active_preset == "walk":
		# Resume the same view after a visit to a desk.
		register_preset("walk", _goal_target, _goal_yaw, _goal_pitch, _goal_distance)
	var p: Dictionary = _presets[preset_id]
	_active_preset = preset_id
	_goal_target = p["target"]
	if preset_id == "walk" and follow_target:
		_goal_target = follow_target.global_position + FOLLOW_OFFSET
	_goal_yaw = p["yaw"]
	_goal_pitch = p["pitch"]
	_goal_distance = p["distance"]
	if instant:
		_curr_target = _goal_target
		_curr_yaw = _goal_yaw
		_curr_pitch = _goal_pitch
		_curr_distance = _goal_distance
		_update_camera_transform()
	preset_changed.emit(preset_id)


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey and is_editing():
		return
	if event.is_action_pressed("focus_walk"):
		apply_preset("walk")
		return
	if event is InputEventKey and event.pressed and not event.echo:
		if event.keycode in [KEY_W, KEY_A, KEY_S, KEY_D] and _active_preset != "walk":
			apply_preset("walk")
			return
	if event.is_action_pressed("focus_overview") or event.is_action_pressed("reset_camera"):
		apply_preset("overview")
		return
	if event.is_action_pressed("focus_antigravity"):
		apply_preset("antigravity")
		return
	if event.is_action_pressed("focus_codex"):
		apply_preset("codex")
		return
	if event.is_action_pressed("focus_claude"):
		apply_preset("claude")
		return
	if event.is_action_pressed("focus_hub"):
		apply_preset("hub")
		return

	if event is InputEventMouseButton:
		var mb := event as InputEventMouseButton
		match mb.button_index:
			MOUSE_BUTTON_LEFT:
				if mb.shift_pressed:
					_panning = mb.pressed
					_orbiting = false
				else:
					_orbiting = mb.pressed
					_panning = false
			MOUSE_BUTTON_RIGHT:
				_orbiting = mb.pressed
			MOUSE_BUTTON_MIDDLE:
				_panning = mb.pressed
			MOUSE_BUTTON_WHEEL_UP:
				if mb.pressed:
					_zoom(-1.0)
			MOUSE_BUTTON_WHEEL_DOWN:
				if mb.pressed:
					_zoom(1.0)
	elif event is InputEventMouseMotion:
		var mm := event as InputEventMouseMotion
		if _orbiting:
			_goal_yaw -= mm.relative.x * orbit_sensitivity
			_goal_pitch = clampf(_goal_pitch + mm.relative.y * orbit_sensitivity, min_pitch, max_pitch)
			_mark_custom_if_needed()
		elif _panning and _active_preset != "walk":
			_pan_by_screen_delta(mm.relative)
			_mark_custom_if_needed()
	elif event is InputEventScreenTouch:
		var st := event as InputEventScreenTouch
		if st.pressed:
			_touch_points[st.index] = st.position
		else:
			_touch_points.erase(st.index)
	elif event is InputEventScreenDrag:
		var sd := event as InputEventScreenDrag
		_touch_points[sd.index] = sd.position
		if _touch_points.size() == 1:
			_goal_yaw -= sd.relative.x * orbit_sensitivity
			_goal_pitch = clampf(_goal_pitch + sd.relative.y * orbit_sensitivity, min_pitch, max_pitch)
			_mark_custom_if_needed()


func _process(delta: float) -> void:
	if _active_preset == "walk" and follow_target:
		_goal_target = follow_target.global_position + FOLLOW_OFFSET
	elif not is_editing():
		var pan := _keyboard_direction(false)
		if not pan.is_zero_approx():
			_goal_target = (_goal_target + pan * keyboard_pan_speed * delta).clamp(ROOM_MIN, ROOM_MAX)
			_mark_custom_if_needed()

	var weight := 1.0 - exp(-move_smooth * delta)
	_curr_target = _curr_target.lerp(_goal_target, weight)
	_curr_yaw = lerp_angle(_curr_yaw, _goal_yaw, weight)
	_curr_pitch = lerpf(_curr_pitch, _goal_pitch, weight)
	_curr_distance = lerpf(_curr_distance, _goal_distance, weight)
	_update_camera_transform()


func is_editing() -> bool:
	var focused := get_viewport().gui_get_focus_owner()
	return focused is LineEdit or focused is TextEdit


func walk_direction() -> Vector3:
	if _active_preset != "walk" or is_editing():
		return Vector3.ZERO
	return _keyboard_direction(true)


func _keyboard_direction(walking: bool) -> Vector3:
	var move_dir := Vector2.ZERO
	if (walking and Input.is_key_pressed(KEY_W)) or Input.is_key_pressed(KEY_UP):
		move_dir.y -= 1.0
	if (walking and Input.is_key_pressed(KEY_S)) or Input.is_key_pressed(KEY_DOWN):
		move_dir.y += 1.0
	if (walking and Input.is_key_pressed(KEY_A)) or Input.is_key_pressed(KEY_LEFT):
		move_dir.x -= 1.0
	if (walking and Input.is_key_pressed(KEY_D)) or Input.is_key_pressed(KEY_RIGHT):
		move_dir.x += 1.0
	return Vector3(move_dir.x, 0, move_dir.y).normalized().rotated(Vector3.UP, _curr_yaw)


func _zoom(direction: float) -> void:
	var distance := _goal_distance + direction * zoom_sensitivity * maxf(0.45, _goal_distance * 0.22)
	if _active_preset == "walk":
		_goal_distance = clampf(distance, 2.7, 5.5)
	else:
		_goal_distance = clampf(distance, min_distance, max_distance)
		_mark_custom_if_needed()


func _pan_by_screen_delta(relative: Vector2) -> void:
	var scale := pan_sensitivity * maxf(0.4, _goal_distance * 0.25)
	var right := global_transform.basis.x
	var up := global_transform.basis.y
	var offset := (-right * relative.x + up * relative.y) * scale
	_goal_target = (_goal_target + offset).clamp(ROOM_MIN, ROOM_MAX)


func _mark_custom_if_needed() -> void:
	if _active_preset not in ["custom", "walk"]:
		_active_preset = "custom"
		preset_changed.emit("custom")


func _update_camera_transform() -> void:
	var cos_p := cos(_curr_pitch)
	var offset := Vector3(
		sin(_curr_yaw) * cos_p * _curr_distance,
		sin(_curr_pitch) * _curr_distance,
		cos(_curr_yaw) * cos_p * _curr_distance
	)
	var desired_pos := _curr_target + offset
	# Keep camera inside cozy floor/ceiling envelope
	desired_pos.y = clampf(desired_pos.y, 0.35, 6.5)
	global_position = desired_pos
	look_at(_curr_target, Vector3.UP)
	# Carry the studio's open-front cutaway around the room as the camera orbits.
	# The soffits overhang the glass and rear wall at high viewing angles.
	var walk := _active_preset == "walk"
	var side := 5.5 if desired_pos.y < 2.8 else 4.6
	var back := -4.15 if desired_pos.y < 2.8 else -3.65
	set_cull_mask_value(LEFT_WALL_LAYER, not walk or desired_pos.x > -side)
	set_cull_mask_value(RIGHT_WALL_LAYER, not walk or desired_pos.x < side)
	set_cull_mask_value(BACK_WALL_LAYER, not walk or desired_pos.z > back)
