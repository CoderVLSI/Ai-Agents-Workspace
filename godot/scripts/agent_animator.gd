extends Node
class_name AgentAnimator

## Procedural animation controller for an AI agent avatar GLB.
## Finds Head, Torso, Arm_L, Arm_R, and Visor (exact or fuzzy match)
## and animates breathing, typing, head gaze/tilt, and visor glow
## proportional to agent status ("working" | "thinking" | "idle").

@export var agent_id: String = "agent"

var _status: String = "idle"
var _accent: Color = Color("#00d2ff")
var _time: float = 0.0
var _phase_offset: float = 0.0

var _typing_blend: float = 0.0
var _thinking_blend: float = 0.0

var _head: Node3D
var _torso: Node3D
var _arm_l: Node3D
var _arm_r: Node3D
var _visor: Node3D
var _visor_mat: StandardMaterial3D

var _rest_head_pos: Vector3
var _rest_head_rot: Vector3
var _rest_torso_pos: Vector3
var _rest_torso_rot: Vector3
var _rest_torso_scale: Vector3 = Vector3.ONE
var _rest_arm_l_rot: Vector3
var _rest_arm_l_pos: Vector3
var _rest_arm_r_rot: Vector3
var _rest_arm_r_pos: Vector3
var _rest_visor_base_energy: float = 1.6

var _bound_count: int = 0


func setup(avatar_root: Node3D, p_agent_id: String, accent: Color, phase_offset: float = 0.0) -> void:
	agent_id = p_agent_id
	_accent = accent
	_phase_offset = phase_offset
	_time = phase_offset

	_head = _find_part(avatar_root, ["Head"])
	_torso = _find_part(avatar_root, ["Torso", "Body", "Chest"])
	_arm_l = _find_part(avatar_root, ["Arm_L", "LeftArm", "ArmL", "Arm.L"])
	_arm_r = _find_part(avatar_root, ["Arm_R", "RightArm", "ArmR", "Arm.R"])
	_visor = _find_part(avatar_root, ["Visor", "Eyes", "Screen", "Face"])

	_bound_count = 0
	if _head:
		_rest_head_pos = _head.position
		_rest_head_rot = _head.rotation
		_bound_count += 1
	if _torso:
		_rest_torso_pos = _torso.position
		_rest_torso_rot = _torso.rotation
		_rest_torso_scale = _torso.scale
		_bound_count += 1
	if _arm_l:
		_rest_arm_l_rot = _arm_l.rotation
		_rest_arm_l_pos = _arm_l.position
		_bound_count += 1
	if _arm_r:
		_rest_arm_r_rot = _arm_r.rotation
		_rest_arm_r_pos = _arm_r.position
		_bound_count += 1
	if _visor:
		_bound_count += 1
		_prepare_visor_material(_visor)


func get_bound_summary() -> Dictionary:
	return {
		"head": _head != null,
		"torso": _torso != null,
		"arm_l": _arm_l != null,
		"arm_r": _arm_r != null,
		"visor": _visor != null,
		"count": _bound_count,
	}


func set_agent_state(status: String, accent: Color = Color(0, 0, 0, 0)) -> void:
	_status = status.to_lower().strip_edges()
	if accent.a > 0.0:
		_accent = accent


func _process(delta: float) -> void:
	_time += delta

	var target_typing := 1.0 if _status == "working" else 0.0
	var target_thinking := 1.0 if _status == "thinking" else 0.0
	var blend_speed := 1.0 - exp(-4.0 * delta)
	_typing_blend = lerpf(_typing_blend, target_typing, blend_speed)
	_thinking_blend = lerpf(_thinking_blend, target_thinking, blend_speed)

	# Breathing
	var breath_freq := lerpf(1.35, 2.2, _typing_blend)
	var breath_amp := lerpf(0.012, 0.018, _thinking_blend)
	var breath := sin(_time * breath_freq)

	if _torso:
		_torso.position = _rest_torso_pos + Vector3(0.0, breath * breath_amp, 0.0)
		_torso.rotation = _rest_torso_rot + Vector3(
			0.03 * _typing_blend + sin(_time * 0.85) * 0.018 * _thinking_blend,
			sin(_time * 0.65) * 0.025,
			sin(_time * 0.52) * 0.012
		)
		var squash := 1.0 + breath * 0.014
		_torso.scale = Vector3(
			_rest_torso_scale.x * (1.0 - breath * 0.006),
			_rest_torso_scale.y * squash,
			_rest_torso_scale.z * (1.0 - breath * 0.006)
		)

	# Head gaze & tilt (glances subtly between main & side monitor when working)
	if _head:
		var look_yaw_work := sin(_time * 0.55) * 0.14 + sin(_time * 1.9) * 0.025
		var look_pitch_work := -0.05 + sin(_time * 3.4) * 0.025
		var tilt_work := sin(_time * 0.9) * 0.035

		var look_yaw_think := sin(_time * 0.38) * 0.20
		var look_pitch_think := 0.09 + sin(_time * 0.72) * 0.04
		var tilt_think := 0.11 * sin(_time * 0.45)

		var look_yaw_idle := sin(_time * 0.32) * 0.08
		var look_pitch_idle := sin(_time * 0.48) * 0.02
		var tilt_idle := sin(_time * 0.29) * 0.025

		var yaw := look_yaw_idle
		var pitch := look_pitch_idle
		var roll := tilt_idle
		yaw = lerpf(yaw, look_yaw_think, _thinking_blend)
		pitch = lerpf(pitch, look_pitch_think, _thinking_blend)
		roll = lerpf(roll, tilt_think, _thinking_blend)
		yaw = lerpf(yaw, look_yaw_work, _typing_blend)
		pitch = lerpf(pitch, look_pitch_work, _typing_blend)
		roll = lerpf(roll, tilt_work, _typing_blend)

		_head.position = _rest_head_pos + Vector3(0.0, breath * breath_amp * 0.85, 0.0)
		_head.rotation = _rest_head_rot + Vector3(pitch, yaw, roll)

	# Typing arms
	var tap_l := sin(_time * 10.5) * 0.5 + sin(_time * 17.3) * 0.3
	var tap_r := sin(_time * 10.5 + 2.3) * 0.5 + sin(_time * 15.9 + 1.1) * 0.3
	var idle_sway := sin(_time * 1.1) * 0.02
	var think_tap := sin(_time * 2.1) * 0.045

	if _arm_l:
		var rx_l := idle_sway
		rx_l = lerpf(rx_l, -0.08 + think_tap, _thinking_blend)
		rx_l = lerpf(rx_l, -0.14 + tap_l * 0.11, _typing_blend)
		_arm_l.rotation = _rest_arm_l_rot + Vector3(rx_l, 0.0, sin(_time * 3.1) * 0.02 * _typing_blend)
		_arm_l.position = _rest_arm_l_pos + Vector3(0.0, (tap_l * 0.012) * _typing_blend + breath * breath_amp * 0.35, 0.0)

	if _arm_r:
		var rx_r := -idle_sway
		rx_r = lerpf(rx_r, -0.12 - think_tap * 0.6, _thinking_blend)
		rx_r = lerpf(rx_r, -0.14 + tap_r * 0.11, _typing_blend)
		_arm_r.rotation = _rest_arm_r_rot + Vector3(rx_r, 0.0, -sin(_time * 3.3 + 0.8) * 0.02 * _typing_blend)
		_arm_r.position = _rest_arm_r_pos + Vector3(0.0, (tap_r * 0.012) * _typing_blend + breath * breath_amp * 0.35, 0.0)

	# Visor emission pulse
	if _visor_mat:
		var e_idle := 0.85 + 0.18 * sin(_time * 1.1)
		var e_think := 1.45 + 0.75 * sin(_time * 2.2)
		var e_work := 1.95 + 0.35 * sin(_time * 5.4)
		var energy := lerpf(e_idle, e_think, _thinking_blend)
		energy = lerpf(energy, e_work, _typing_blend)
		_visor_mat.emission_energy_multiplier = _rest_visor_base_energy * energy * 0.62


func _prepare_visor_material(node: Node3D) -> void:
	var mesh_node := _find_emissive_mesh(node)
	if not mesh_node or not mesh_node.mesh:
		return
	var src_mat := mesh_node.get_active_material(0)
	if src_mat is StandardMaterial3D:
		_visor_mat = src_mat.duplicate() as StandardMaterial3D
	else:
		_visor_mat = StandardMaterial3D.new()
		_visor_mat.albedo_color = _accent
	_visor_mat.emission_enabled = true
	if _visor_mat.emission.get_luminance() < 0.05:
		_visor_mat.emission = _accent
	_rest_visor_base_energy = maxf(1.0, _visor_mat.emission_energy_multiplier)
	mesh_node.set_surface_override_material(0, _visor_mat)


func _find_emissive_mesh(node: Node) -> MeshInstance3D:
	if node is MeshInstance3D:
		var mi := node as MeshInstance3D
		var nl := mi.name.to_lower()
		if nl.contains("eye") or nl.contains("bar") or nl.contains("glow") or nl.contains("smile"):
			return mi
		var mat := mi.get_active_material(0)
		if mat is StandardMaterial3D and (mat as StandardMaterial3D).emission_enabled:
			return mi
	for child in node.get_children():
		var found := _find_emissive_mesh(child)
		if found:
			return found
	return null


func _strip_blender_suffix(name_lower: String) -> String:
	var re := RegEx.new()
	re.compile("[._]\\d{3}$")
	return re.sub(name_lower, "", false)


func _find_part(root: Node, candidates: Array[String]) -> Node3D:
	# Pass 1: exact match (ignoring Blender .001 / _001 instance suffixes)
	for c in candidates:
		var exact := _search_node(root, c.to_lower(), true)
		if exact:
			return exact
	# Pass 2: prefix/contains match fallback
	for c in candidates:
		var fuzzy := _search_node(root, c.to_lower(), false)
		if fuzzy:
			return fuzzy
	return null


func _search_node(node: Node, target_lower: String, exact: bool) -> Node3D:
	var n_lower := node.name.to_lower()
	var n_clean := _strip_blender_suffix(n_lower)
	if node is Node3D:
		if exact and (n_lower == target_lower or n_clean == target_lower):
			return node as Node3D
		if not exact and (n_clean.ends_with("_" + target_lower) or n_clean.begins_with(target_lower + "_") or n_clean.contains(target_lower)):
			return node as Node3D
	for child in node.get_children():
		var hit := _search_node(child, target_lower, exact)
		if hit:
			return hit
	return null
