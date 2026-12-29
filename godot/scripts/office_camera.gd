extends Camera3D
class_name OfficeCamera

## Smooth orbit / pan / zoom camera with numbered focus presets [0]-[4].
##
## Controls:
##   Left-drag / Right-drag  : Orbit around pivot
##   Middle-drag / Shift+drag: Pan pivot in camera XZ plane
##   Mouse wheel             : Zoom in/out
##   0..4                    : Focus presets (Overview, Antigravity, Codex, Claude, Hub)
##   WASD / Arrow keys       : Gentle pivot pan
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

## Camera presets defined in Godot Y-up world coordinates.
## Desk positions match docs/art_bible.md:
##   Antigravity: (-3.2, 0, -0.7), yaw +0.35 rad
##   Codex:       ( 0.0, 0, -1.6), yaw  0.00 rad
##   Claude:      ( 3.2, 0, -0.7), yaw -0.35 rad
##   Wall Hub:    ( 0.0, 1.85, -4.3)
var _presets: Dictionary = {
	"overview": {
		"target": Vector3(0.0, 1.05, -1.55),
		"yaw": 0.0,
		"pitch": 0.34,
		"distance": 8.2,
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
	var p: Dictionary = _presets[preset_id]
	_active_preset = preset_id
	_goal_target = p["target"]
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
					_goal_distance = clampf(_goal_distance - zoom_sensitivity * maxf(0.45, _goal_distance * 0.22), min_distance, max_distance)
					_mark_custom_if_needed()
			MOUSE_BUTTON_WHEEL_DOWN:
				if mb.pressed:
					_goal_distance = clampf(_goal_distance + zoom_sensitivity * maxf(0.45, _goal_distance * 0.22), min_distance, max_distance)
					_mark_custom_if_needed()
	elif event is InputEventMouseMotion:
		var mm := event as InputEventMouseMotion
		if _orbiting:
			_goal_yaw -= mm.relative.x * orbit_sensitivity
			_goal_pitch = clampf(_goal_pitch + mm.relative.y * orbit_sensitivity, min_pitch, max_pitch)
			_mark_custom_if_needed()
		elif _panning:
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
	_handle_keyboard_pan(delta)

	var weight := 1.0 - exp(-move_smooth * delta)
	_curr_target = _curr_target.lerp(_goal_target, weight)
	_curr_yaw = lerp_angle(_curr_yaw, _goal_yaw, weight)
	_curr_pitch = lerpf(_curr_pitch, _goal_pitch, weight)
	_curr_distance = lerpf(_curr_distance, _goal_distance, weight)
	_update_camera_transform()


func _handle_keyboard_pan(delta: float) -> void:
	var move_dir := Vector2.ZERO
	if Input.is_key_pressed(KEY_W) or Input.is_key_pressed(KEY_UP):
		move_dir.y -= 1.0
	if Input.is_key_pressed(KEY_S) or Input.is_key_pressed(KEY_DOWN):
		move_dir.y += 1.0
	if Input.is_key_pressed(KEY_A) or Input.is_key_pressed(KEY_LEFT):
		move_dir.x -= 1.0
	if Input.is_key_pressed(KEY_D) or Input.is_key_pressed(KEY_RIGHT):
		move_dir.x += 1.0

	if move_dir == Vector2.ZERO:
		return

	# Don't steal WASD while typing in a LineEdit / TextEdit.
	var focused := get_viewport().gui_get_focus_owner()
	if focused is LineEdit or focused is TextEdit:
		return

	move_dir = move_dir.normalized()
	var forward := Vector3(-sin(_curr_yaw), 0.0, -cos(_curr_yaw))
	var right := Vector3(cos(_curr_yaw), 0.0, -sin(_curr_yaw))
	var delta_world := (right * move_dir.x - forward * move_dir.y) * keyboard_pan_speed * delta
	_goal_target = (_goal_target + delta_world).clamp(ROOM_MIN, ROOM_MAX)
	_mark_custom_if_needed()


func _pan_by_screen_delta(relative: Vector2) -> void:
	var scale := pan_sensitivity * maxf(0.4, _goal_distance * 0.25)
	var right := global_transform.basis.x
	var up := global_transform.basis.y
	var offset := (-right * relative.x + up * relative.y) * scale
	_goal_target = (_goal_target + offset).clamp(ROOM_MIN, ROOM_MAX)


func _mark_custom_if_needed() -> void:
	if _active_preset != "custom":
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
