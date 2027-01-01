extends Node3D
class_name MainOffice

## Master scene controller for the AI Agents Studio.
## Loads the 9 Blender-exported GLBs from res://assets/models/ (with clean fallbacks
## if assets are missing), positions workstations at exact docs/art_bible.md coordinates,
## wires live SubViewport monitors onto Screen_* meshes, binds AgentAnimator rigs,
## and connects BridgeClient <-> monitors, avatars, and HUD.

const MODEL_DIR := "res://assets/models/"

## Exact coordinates from docs/art_bible.md §3.2 (Godot Y-up, meters)
const DESK_SPECS := {
	"antigravity": {
		"pos": Vector3(-3.2, 0.0, -0.7),
		"yaw": 0.35,
		"accent": "#00D4FF",
		"secondary": "#4285F4",
		"agent_offset": Vector3(0.0, 0.0, 0.66),
		"phase": 0.0,
		"screen_main": "Screen_Antigravity_Main",
		"screen_side": "Screen_Antigravity_Side",
	},
	"codex": {
		"pos": Vector3(0.0, 0.0, -1.6),
		"yaw": 0.0,
		"accent": "#34E5A4",
		"secondary": "#10A37F",
		"agent_offset": Vector3(0.0, 0.0, 0.66),
		"phase": 2.1,
		"screen_main": "Screen_Codex_Main",
		"screen_side": "Screen_Codex_Side",
	},
	"claude": {
		"pos": Vector3(3.2, 0.0, -0.7),
		"yaw": -0.35,
		"accent": "#C97A57",
		"secondary": "#FFB969",
		"agent_offset": Vector3(0.0, 0.0, 0.66),
		"phase": 4.2,
		"screen_main": "Screen_Claude_Main",
		"screen_side": "Screen_Claude_Side",
	},
}

const HUB_SCREEN_NAME := "Screen_Wall_Hub"

@onready var _scene_root: Node3D = $SceneRoot
@onready var _monitors_root: Node3D = $Monitors
@onready var _animators_root: Node3D = $Animators
@onready var _camera: OfficeCamera = $OfficeCamera
@onready var _lead: HRLead = $HRLead
@onready var _floor: OfficeFloor = $OfficeFloor
@onready var _bridge: BridgeClient = $BridgeClient
@onready var _hud: HUDController = $HUD
@onready var _env: WorldEnvironment = $WorldEnvironment

var _loaded_glbs: int = 0
var _mapped_screens: int = 0
var _bound_avatars: int = 0
var _agent_monitors: Dictionary = {} # agent_id -> Array[AgentMonitor]
var _agent_animators: Dictionary = {} # agent_id -> AgentAnimator
var _wall_hub_monitor: WallHubMonitor
var _screen_meshes: Dictionary = {} # exact mesh name -> MeshInstance3D
var _visiting := false


func _ready() -> void:
	_configure_environment_for_renderer()
	_load_environment_models()
	_load_workstations_and_agents()
	_lead.bind_model(_load_glb("hr_lead.glb", "HRLeadModel"))
	_camera.follow_target = _lead
	_bind_screens()
	_connect_signals()

	print("[MainOffice] Loaded %d/9 GLBs | Mapped %d/7 screens | Bound %d/3 avatars" % [
		_loaded_glbs, _mapped_screens, _bound_avatars
	])


func _physics_process(delta: float) -> void:
	_lead.walk(_camera.walk_direction(), delta)
	if _camera.get_active_preset() == "walk":
		_hud.set_nearby_agent(_floor.nearby_agent(_lead.global_position))


func _unhandled_input(event: InputEvent) -> void:
	if _camera.is_editing():
		return
	var wake := event.is_action_pressed("hr_wake", false, true)
	if wake or event.is_action_pressed("hr_coffee", false, true):
		if _camera.get_active_preset() != "walk":
			_camera.apply_preset("walk")
		_lead.play_action(&"Wake" if wake else &"Coffee")
		return
	var inspect := event.is_action_pressed("inspect_nearby")
	if _visiting and (inspect or event.is_action_pressed("ui_cancel")):
		_camera.apply_preset("walk")
	elif inspect and _camera.get_active_preset() == "walk":
		var agent := _floor.nearby_agent(_lead.global_position)
		if not agent.is_empty():
			_visiting = true
			_camera.apply_preset(agent)
			_hud.set_inspector_open(true)


func _on_preset_changed(id: String) -> void:
	_lead.stop_action()
	if id != "custom":
		# Never put the player between a desk/hub camera and its screens.
		_lead.visible = id in ["overview", "walk"]
	if id not in DESK_SPECS and id != "custom":
		if _visiting or id == "walk":
			_hud.set_inspector_open(false)
		_visiting = false
	_hud.set_active_preset(id, _visiting)
	_hud.set_nearby_agent(_floor.nearby_agent(_lead.global_position) if id == "walk" else "")


func _configure_environment_for_renderer() -> void:
	# Disable Forward+-only SSAO gracefully under GL Compatibility so no warnings clutter logs.
	if _env and _env.environment:
		var method := str(ProjectSettings.get_setting("rendering/rendering_method", "forward_plus"))
		var is_gl := RenderingServer.get_current_rendering_method() == "gl_compatibility" or method == "gl_compatibility"
		_env.environment.ssao_enabled = not is_gl
		_env.environment.glow_enabled = true


func _load_environment_models() -> void:
	var env_node := _load_glb("office_env.glb", "OfficeEnv")
	if env_node:
		_scene_root.add_child(env_node)
		_camera.register_cutaway_walls(env_node)
		_register_screens_in(env_node)
	else:
		_spawn_env_placeholder()

	var props_node := _load_glb("office_props.glb", "OfficeProps")
	if props_node:
		_scene_root.add_child(props_node)
		_register_screens_in(props_node)


func _load_workstations_and_agents() -> void:
	for id in ["antigravity", "codex", "claude"]:
		var spec: Dictionary = DESK_SPECS[id]
		var anchor := Node3D.new()
		anchor.name = "Station_" + id.capitalize()
		anchor.position = spec["pos"]
		anchor.rotation.y = spec["yaw"]
		_scene_root.add_child(anchor)
		_floor.add_station(id, anchor, spec["agent_offset"])

		var ws_file := "workstation_%s.glb" % id
		var ws_node := _load_glb(ws_file, "Workstation_" + id.capitalize())
		if ws_node:
			anchor.add_child(ws_node)
			_register_screens_in(ws_node)
		else:
			_spawn_workstation_placeholder(anchor, id, spec)

		var ag_file := "agent_%s.glb" % id
		var ag_node := _load_glb(ag_file, "Agent_" + id.capitalize())
		if ag_node:
			ag_node.position = spec["agent_offset"]
			anchor.add_child(ag_node)

			var animator := AgentAnimator.new()
			animator.name = "Animator_" + id.capitalize()
			_animators_root.add_child(animator)
			animator.setup(ag_node, id, Color.html(spec["accent"]), float(spec["phase"]))
			_agent_animators[id] = animator
			var summary := animator.get_bound_summary()
			if int(summary["count"]) > 0:
				_bound_avatars += 1
		else:
			_spawn_avatar_placeholder(anchor, id, spec)


func _bind_screens() -> void:
	_agent_monitors.clear()
	_mapped_screens = 0

	for id in ["antigravity", "codex", "claude"]:
		var spec: Dictionary = DESK_SPECS[id]
		var accent := Color.html(spec["accent"])
		var secondary := Color.html(spec["secondary"])
		var list: Array = []

		for pair in [
			{"role": "main", "name": spec["screen_main"]},
			{"role": "side", "name": spec["screen_side"]},
		]:
			var mname: String = pair["name"]
			var mesh: MeshInstance3D = _screen_meshes.get(mname, null)
			if mesh == null:
				push_warning("[MainOffice] Screen mesh not found: %s" % mname)
				continue
			var mon := AgentMonitor.new()
			mon.name = "Monitor_%s_%s" % [id.capitalize(), str(pair["role"]).capitalize()]
			_monitors_root.add_child(mon)
			mon.setup(mesh, id, pair["role"], accent, secondary)
			list.append(mon)
			_mapped_screens += 1
		_agent_monitors[id] = list

	var hub_mesh: MeshInstance3D = _screen_meshes.get(HUB_SCREEN_NAME, null)
	if hub_mesh:
		_wall_hub_monitor = WallHubMonitor.new()
		_wall_hub_monitor.name = "Monitor_Wall_Hub"
		_monitors_root.add_child(_wall_hub_monitor)
		_wall_hub_monitor.setup(hub_mesh)
		_mapped_screens += 1
	else:
		push_warning("[MainOffice] Screen mesh not found: %s" % HUB_SCREEN_NAME)


func _connect_signals() -> void:
	if _bridge:
		_bridge.status_updated.connect(_on_status_updated)
		_bridge.connection_changed.connect(_on_connection_changed)
		# Push initial state & connection source immediately (signals may have fired before _connect_signals)
		var init_src := _bridge.get_source()
		_on_connection_changed(init_src, init_src == "http" or init_src == "file")
		_on_status_updated(_bridge.get_agents(), {"source": init_src})
	if _hud:
		_hud.inspector_opened.connect(_lead.stop_action)
		_hud.focus_requested.connect(func(pid: String):
			if _camera:
				_camera.apply_preset(pid)
		)
		_hud.agent_patch_requested.connect(func(agent_id: String, patch: Dictionary):
			if _bridge:
				_bridge.push_agent_update(agent_id, patch)
		)
		_hud.screen_fallback_toggled.connect(_on_screen_fallback_toggled)
	if _camera:
		_camera.preset_changed.connect(_on_preset_changed)


func _on_status_updated(agents: Dictionary, meta: Dictionary) -> void:
	for id in ["antigravity", "codex", "claude"]:
		if not agents.has(id):
			continue
		var d: Dictionary = agents[id]
		if _agent_monitors.has(id):
			for mon in _agent_monitors[id]:
				(mon as AgentMonitor).update_state(d)
		if _agent_animators.has(id):
			var hex := str(d.get("accent_hex", DESK_SPECS[id]["accent"]))
			var accent := Color.html(hex) if Color.html_is_valid(hex) else Color.html(DESK_SPECS[id]["accent"])
			(_agent_animators[id] as AgentAnimator).set_agent_state(str(d.get("status", "idle")), accent)

	if _wall_hub_monitor:
		_wall_hub_monitor.update_all(agents, meta)
	if _hud:
		_hud.update_agents(agents)


func _on_connection_changed(source: String, ok: bool) -> void:
	if _hud:
		_hud.update_connection(source, ok)


func _on_screen_fallback_toggled(use_fallback: bool) -> void:
	for id in _agent_monitors.keys():
		for mon in _agent_monitors[id]:
			(mon as AgentMonitor).set_fallback_mode(use_fallback)
	if _wall_hub_monitor:
		_wall_hub_monitor.set_fallback_mode(use_fallback)
	if _bridge:
		_on_status_updated(_bridge.get_agents(), {"source": _bridge.get_source()})


func _load_glb(filename: String, node_name: String) -> Node3D:
	var res_path := MODEL_DIR + filename
	var loaded: Node3D = null

	if ResourceLoader.exists(res_path):
		var packed := load(res_path) as PackedScene
		if packed:
			loaded = packed.instantiate() as Node3D

	# Runtime fallback: load raw GLB from ../assets/models/ if not yet imported in editor
	if loaded == null:
		var abs_path := ProjectSettings.globalize_path("res://../assets/models/" + filename)
		if FileAccess.file_exists(abs_path):
			var doc := GLTFDocument.new()
			var state := GLTFState.new()
			var err := doc.append_from_file(abs_path, state)
			if err == OK:
				loaded = doc.generate_scene(state) as Node3D

	if loaded:
		loaded.name = node_name
		_loaded_glbs += 1
	else:
		push_warning("[MainOffice] Could not load GLB: %s" % filename)
	return loaded


func _register_screens_in(node: Node) -> void:
	if node is MeshInstance3D:
		var n := node.name
		if n.begins_with("Screen_"):
			_screen_meshes[n] = node as MeshInstance3D
	for child in node.get_children():
		_register_screens_in(child)


func _spawn_env_placeholder() -> void:
	var floor_mi := MeshInstance3D.new()
	var box := BoxMesh.new()
	box.size = Vector3(12.0, 0.2, 10.0)
	floor_mi.mesh = box
	floor_mi.position = Vector3(0.0, -0.1, 0.0)
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color("#D6D2CA")
	mat.roughness = 0.38
	floor_mi.material_override = mat
	_scene_root.add_child(floor_mi)

	var hub_mi := MeshInstance3D.new()
	hub_mi.name = HUB_SCREEN_NAME
	var hquad := QuadMesh.new()
	hquad.size = Vector2(2.8, 1.12)
	hub_mi.mesh = hquad
	hub_mi.position = Vector3(0.0, 1.85, -4.3)
	_scene_root.add_child(hub_mi)
	_screen_meshes[HUB_SCREEN_NAME] = hub_mi


func _spawn_workstation_placeholder(parent: Node3D, id: String, spec: Dictionary) -> void:
	var desk := MeshInstance3D.new()
	var dbox := BoxMesh.new()
	dbox.size = Vector3(1.65, 0.06, 0.78)
	desk.mesh = dbox
	desk.position = Vector3(0.0, 0.72, 0.0)
	var dmat := StandardMaterial3D.new()
	dmat.albedo_color = Color("#F2F5F9") if id == "antigravity" else (Color("#222629") if id == "codex" else Color("#6F4B32"))
	desk.material_override = dmat
	parent.add_child(desk)

	var m_main := MeshInstance3D.new()
	m_main.name = spec["screen_main"]
	var q1 := QuadMesh.new()
	q1.size = Vector2(0.72, 0.405)
	m_main.mesh = q1
	m_main.position = Vector3(-0.34, 1.12, -0.18)
	parent.add_child(m_main)
	_screen_meshes[m_main.name] = m_main

	var m_side := MeshInstance3D.new()
	m_side.name = spec["screen_side"]
	var q2 := QuadMesh.new()
	q2.size = Vector2(0.36, 0.64) if id == "codex" else Vector2(0.62, 0.35)
	m_side.mesh = q2
	m_side.position = Vector3(0.38, 1.12, -0.14)
	m_side.rotation.y = -0.22
	parent.add_child(m_side)
	_screen_meshes[m_side.name] = m_side


func _spawn_avatar_placeholder(parent: Node3D, id: String, spec: Dictionary) -> void:
	var root := Node3D.new()
	root.name = "PlaceholderAvatar_" + id
	root.position = spec["agent_offset"]
	parent.add_child(root)

	var torso := MeshInstance3D.new()
	torso.name = "Torso"
	var tmesh := CapsuleMesh.new()
	tmesh.radius = 0.16
	tmesh.height = 0.42
	torso.mesh = tmesh
	torso.position = Vector3(0.0, 0.72, 0.0)
	root.add_child(torso)

	var head := MeshInstance3D.new()
	head.name = "Head"
	var hmesh := SphereMesh.new()
	hmesh.radius = 0.17
	head.mesh = hmesh
	head.position = Vector3(0.0, 1.1, 0.0)
	root.add_child(head)

	var animator := AgentAnimator.new()
	_animators_root.add_child(animator)
	animator.setup(root, id, Color.html(spec["accent"]), float(spec["phase"]))
	_agent_animators[id] = animator
