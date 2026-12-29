extends Node
class_name BridgeClient

## Polls live AI agent telemetry every ~1.0s from:
##   1) HTTP endpoint: http://127.0.0.1:8765/api/status (preferred when telemetry_server.py runs)
##   2) Local JSON file: ../bridge/agent_status.json (zero-server fallback)
##   3) Built-in default snapshot (ensures screens are never blank)
##
## Also supports pushing updates via POST http://127.0.0.1:8765/api/status.

signal status_updated(agents: Dictionary, meta: Dictionary)
signal connection_changed(source: String, ok: bool)

@export var api_url: String = "http://127.0.0.1:8765/api/status"
@export var poll_interval: float = 1.0
@export var prefer_http: bool = true

var _timer: float = 0.0
var _http_get: HTTPRequest
var _http_post: HTTPRequest
var _get_in_flight: bool = false
var _last_source: String = "none"
var _last_ok: bool = false
var _current_agents: Dictionary = {}
var _current_meta: Dictionary = {}
var _local_json_path: String = ""
var _last_file_mtime: int = -1


func _ready() -> void:
	_local_json_path = _resolve_local_json_path()

	_http_get = HTTPRequest.new()
	_http_get.timeout = 0.85
	_http_get.request_completed.connect(_on_get_completed)
	add_child(_http_get)

	_http_post = HTTPRequest.new()
	_http_post.timeout = 1.5
	_http_post.request_completed.connect(_on_post_completed)
	add_child(_http_post)

	# Immediately populate with defaults, then try local file, then kick off HTTP poll.
	_current_agents = get_default_agents()
	_current_meta = {"source": "default", "updated_at": ""}
	_try_read_local_file(true)
	status_updated.emit(_current_agents, _current_meta)
	if prefer_http:
		poll_now()


func _process(delta: float) -> void:
	_timer += delta
	if _timer >= poll_interval:
		_timer = 0.0
		poll_now()


func get_agents() -> Dictionary:
	return _current_agents


func get_agent(agent_id: String) -> Dictionary:
	return _current_agents.get(agent_id, {})


func get_source() -> String:
	return _last_source


func poll_now() -> void:
	if prefer_http and not _get_in_flight:
		_get_in_flight = true
		var err := _http_get.request(api_url)
		if err != OK:
			_get_in_flight = false
			_try_read_local_file(false)
	else:
		_try_read_local_file(false)


func push_agent_update(agent_id: String, patch: Dictionary) -> void:
	# Optimistically apply locally so the UI feels instant.
	if not _current_agents.has(agent_id):
		_current_agents[agent_id] = {}
	var entry: Dictionary = _current_agents[agent_id].duplicate(true)
	for k in patch.keys():
		entry[k] = patch[k]
	_current_agents[agent_id] = entry
	status_updated.emit(_current_agents, _current_meta)

	var body_dict := {"agent": agent_id}
	for k in patch.keys():
		body_dict[k] = patch[k]
	var headers := PackedStringArray(["Content-Type: application/json"])
	var err := _http_post.request(api_url, headers, HTTPClient.METHOD_POST, JSON.stringify(body_dict))
	if err != OK:
		push_warning("[BridgeClient] POST failed to start (code %d); kept local preview state." % err)


func _on_get_completed(result: int, response_code: int, _headers: PackedStringArray, body: PackedByteArray) -> void:
	_get_in_flight = false
	if result == HTTPRequest.RESULT_SUCCESS and response_code >= 200 and response_code < 300:
		var text := body.get_string_from_utf8()
		var parsed: Variant = JSON.parse_string(text)
		if parsed is Dictionary:
			_apply_payload(parsed as Dictionary, "http")
			return
	# HTTP unavailable -> seamlessly fall back to local JSON file
	_try_read_local_file(false)


func _on_post_completed(result: int, response_code: int, _headers: PackedStringArray, body: PackedByteArray) -> void:
	if result == HTTPRequest.RESULT_SUCCESS and response_code >= 200 and response_code < 300:
		var parsed: Variant = JSON.parse_string(body.get_string_from_utf8())
		if parsed is Dictionary and (parsed as Dictionary).has("agents"):
			_apply_payload(parsed as Dictionary, "http")


func _try_read_local_file(force: bool) -> void:
	if _local_json_path.is_empty() or not FileAccess.file_exists(_local_json_path):
		_set_connection("demo", false)
		return
	var mtime := FileAccess.get_modified_time(_local_json_path)
	if not force and mtime == _last_file_mtime and _last_source == "file":
		return
	var f := FileAccess.open(_local_json_path, FileAccess.READ)
	if f == null:
		_set_connection("demo", false)
		return
	var text := f.get_as_text()
	f.close()
	var parsed: Variant = JSON.parse_string(text)
	if parsed is Dictionary:
		_last_file_mtime = mtime
		_apply_payload(parsed as Dictionary, "file")
	else:
		_set_connection("demo", false)


func _apply_payload(payload: Dictionary, source: String) -> void:
	var agents_raw: Dictionary = {}
	if payload.has("agents") and payload["agents"] is Dictionary:
		agents_raw = payload["agents"]
	else:
		# Support flat dict keyed by agent id
		for id in ["antigravity", "codex", "claude"]:
			if payload.has(id) and payload[id] is Dictionary:
				agents_raw[id] = payload[id]

	if agents_raw.is_empty():
		return

	var defaults := get_default_agents()
	var merged: Dictionary = {}
	for id in ["antigravity", "codex", "claude"]:
		var base: Dictionary = (defaults[id] as Dictionary).duplicate(true)
		if agents_raw.has(id) and agents_raw[id] is Dictionary:
			var incoming: Dictionary = agents_raw[id]
			for k in incoming.keys():
				base[k] = incoming[k]
		merged[id] = base

	_current_agents = merged
	_current_meta = {
		"source": source,
		"updated_at": str(payload.get("updated_at", payload.get("timestamp", ""))),
		"workspace": str(payload.get("workspace", "Ai-Agents-Workspace")),
	}
	_set_connection(source, true)
	status_updated.emit(_current_agents, _current_meta)


func _set_connection(source: String, ok: bool) -> void:
	if source != _last_source or ok != _last_ok:
		_last_source = source
		_last_ok = ok
		connection_changed.emit(source, ok)


func _resolve_local_json_path() -> String:
	var exe_dir := OS.get_executable_path().get_base_dir()
	var res_dir := ProjectSettings.globalize_path("res://")
	var candidates := PackedStringArray([
		exe_dir.path_join("bridge/agent_status.json"),
		exe_dir.path_join("../bridge/agent_status.json"),
		res_dir.path_join("../bridge/agent_status.json"),
		"res://assets/agent_status.json",
	])
	for p in candidates:
		if not p.is_empty() and FileAccess.file_exists(p):
			return p
	return ""


static func get_default_agents() -> Dictionary:
	return {
		"antigravity": {
			"display_name": "Antigravity",
			"provider": "Google",
			"accent_hex": "#00D4FF",
			"secondary_hex": "#4285F4",
			"tertiary_hex": "#7C5CFF",
			"bg_hex": "#101B2D",
			"surface_hex": "#15233A",
			"status": "working",
			"model_name": "Gemini 2.5 Pro",
			"current_task": "Synthesizing 3D studio scene graph & multi-agent telemetry bridge",
			"active_file": "godot/scenes/main_office.tscn",
			"progress_pct": 74,
			"cpu_pct": 68.4,
			"tokens_per_sec": 142,
			"throughput_history": [42, 49, 55, 51, 63, 72, 68, 79, 85, 76, 88, 92, 84, 91, 95, 89],
			"task_graph": [
				{"id": "env", "label": "Tooling & Skeleton", "state": "done"},
				{"id": "art", "label": "Concept & Art Bible", "state": "done"},
				{"id": "glb", "label": "Blender GLB Assets", "state": "done"},
				{"id": "hud", "label": "Telemetry Bridge", "state": "active"},
				{"id": "qa", "label": "Visual QA Pass", "state": "queued"},
			],
			"terminal_lines": [
				"[07:14:02] sync  Checking GLB assets in res://assets/models/",
				"[07:14:08] build Wiring Screen_Antigravity_Main ViewportTexture",
				"[07:14:15] anim  Bound Head, Torso, Arm_L, Arm_R, Visor",
				"[07:14:21] bridge Polling 127.0.0.1:8765/api/status (1.0s)",
				"[07:14:29] ok    Studio lighting & ACES tonemap calibrated",
			],
			"code_snippet": "func apply_live_screen(mesh: MeshInstance3D, tex: Texture2D):\n\tvar mat := StandardMaterial3D.new()\n\tmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED\n\tmat.albedo_texture = tex\n\tmat.emission_enabled = true\n\tmesh.set_surface_override_material(0, mat)",
			"updated_at": "",
		},
		"codex": {
			"display_name": "Codex",
			"provider": "OpenAI",
			"accent_hex": "#34E5A4",
			"secondary_hex": "#10A37F",
			"tertiary_hex": "#86F2C9",
			"bg_hex": "#0F1616",
			"surface_hex": "#151F1F",
			"status": "working",
			"model_name": "o3-codex",
			"current_task": "Validating GLB chunks, mesh names & MIME headers",
			"active_file": "bridge/telemetry_server.py",
			"progress_pct": 86,
			"cpu_pct": 74.2,
			"tokens_per_sec": 118,
			"throughput_history": [58, 62, 60, 74, 71, 69, 80, 77, 83, 86, 79, 84, 88, 82, 85, 90],
			"test_suite": [
				{"name": "test_glb_header_magic", "status": "PASS", "ms": 4},
				{"name": "test_screen_mesh_names", "status": "PASS", "ms": 9},
				{"name": "test_api_get_status_json", "status": "PASS", "ms": 12},
				{"name": "test_api_post_partial_merge", "status": "PASS", "ms": 18},
				{"name": "test_glb_mime_gltf_binary", "status": "PASS", "ms": 6},
				{"name": "test_screen_png_dimensions", "status": "RUN", "ms": 23},
			],
			"terminal_lines": [
				"$ pytest tests/test_bridge.py -q",
				"  PASS test_status_schema_valid (12ms)",
				"  PASS test_glb_mime_header (4ms)",
				"  PASS test_post_patch_roundtrip (19ms)",
				"All 18 checks passed in 0.42s",
			],
			"code_snippet": "+ if path.endswith('.glb'):\n+     return 'model/gltf-binary'\n  def handle_status(self):\n      payload = load_agent_status()\n      self._send_json(200, payload)",
			"updated_at": "",
		},
		"claude": {
			"display_name": "Claude",
			"provider": "Anthropic",
			"accent_hex": "#C97A57",
			"secondary_hex": "#FFB969",
			"tertiary_hex": "#EFE7DA",
			"bg_hex": "#231A15",
			"surface_hex": "#2E221B",
			"status": "thinking",
			"model_name": "Claude Opus 4",
			"current_task": "Calibrating walnut lighting & warm amber UI contrast",
			"active_file": "docs/art_bible.md",
			"progress_pct": 62,
			"cpu_pct": 41.7,
			"tokens_per_sec": 96,
			"throughput_history": [36, 44, 52, 48, 57, 61, 58, 65, 62, 69, 64, 71, 67, 70, 68, 73],
			"reasoning_trace": [
				"1. Balance key/fill ratio at 3:1 so warm walnut grain stays readable.",
				"2. Keep monitor emissive slightly under 1.0 to avoid bloom clipping text.",
				"3. Separate bezel meshes from Screen_* display planes for live swaps.",
				"4. Match terracotta desk accents with ceramic lamp highlights.",
			],
			"terminal_lines": [
				"> Comparing warmth ratio: walnut desk vs cyan bounce light",
				"> Checking contrast on Screen_Claude_Main amber editor",
				"> Drafted acoustic wood slat pitch: 65mm center-to-center",
				"> Validating camera sightlines for [0]-[4] presets",
			],
			"code_snippet": "## Material Balance\n- Walnut Desk: #6F4B32  rough=0.42  metal=0.0\n- Ceramic Dome: #EFE7DA rough=0.34  emit=0.8\n- Accent Glow:  #C97A57 emit_energy=1.4",
			"updated_at": "",
		},
	}
