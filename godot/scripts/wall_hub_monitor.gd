extends Node
class_name WallHubMonitor

## Drives the central 1280x512 widescreen office dashboard SubViewport
## mapped onto Screen_Wall_Hub at (0, 1.85, -4.3).
## Falls back cleanly to assets/screens/wall_hub.png if disabled/unavailable.

@export var use_png_fallback: bool = false
@export var emission_energy: float = 1.22

const HUB_SCENE := preload("res://scenes/wall_hub_screen.tscn")

var _target_mesh: MeshInstance3D
var _viewport: SubViewport
var _hub_ui: Control
var _using_fallback: bool = false
var _spark_timer: float = 0.0
var _latest_agents: Dictionary = {}
var _cards: Dictionary = {}
var _feed_label: Label
var _clock_label: Label
var _source_label: Label


func setup(mesh: MeshInstance3D) -> void:
	_target_mesh = mesh
	if use_png_fallback:
		_apply_png_fallback()
		return

	_viewport = SubViewport.new()
	_viewport.name = "VP_Wall_Hub"
	_viewport.size = Vector2i(1280, 512)
	_viewport.disable_3d = true
	_viewport.transparent_bg = false
	_viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	add_child(_viewport)

	_hub_ui = HUB_SCENE.instantiate() as Control
	if _hub_ui == null:
		_apply_png_fallback()
		return
	_hub_ui.size = Vector2(1280, 512)
	_hub_ui.custom_minimum_size = Vector2(1280, 512)
	_viewport.add_child(_hub_ui)

	_clock_label = _hub_ui.get_node_or_null("Margin/VBox/Header/ClockLabel") as Label
	_source_label = _hub_ui.get_node_or_null("Margin/VBox/Header/SourceLabel") as Label
	_feed_label = _hub_ui.get_node_or_null("Margin/VBox/FeedBar/FeedLabel") as Label

	var accents := {
		"antigravity": Color("#00D4FF"),
		"codex": Color("#34E5A4"),
		"claude": Color("#C97A57"),
	}
	for id in ["antigravity", "codex", "claude"]:
		var card := _hub_ui.get_node_or_null("Margin/VBox/Cards/Card_" + id.capitalize()) as Panel
		if card:
			var accent: Color = accents[id]
			var sb := StyleBoxFlat.new()
			sb.bg_color = Color(0.08, 0.11, 0.16, 0.96)
			sb.border_color = Color(accent.r, accent.g, accent.b, 0.65)
			sb.set_border_width_all(2)
			sb.set_corner_radius_all(12)
			card.add_theme_stylebox_override("panel", sb)

			var pfill := StyleBoxFlat.new()
			pfill.bg_color = accent
			pfill.set_corner_radius_all(5)
			var pbar := card.get_node_or_null("VBox/ProgressBar") as ProgressBar
			if pbar:
				pbar.add_theme_stylebox_override("fill", pfill)

			var spark := card.get_node_or_null("VBox/Sparkline") as SparklineControl
			if spark:
				spark.set_accent(accent)

			_cards[id] = {
				"panel": card,
				"name": card.get_node_or_null("VBox/TopRow/NameLabel") as Label,
				"status": card.get_node_or_null("VBox/TopRow/StatusLabel") as Label,
				"model": card.get_node_or_null("VBox/ModelLabel") as Label,
				"task": card.get_node_or_null("VBox/TaskLabel") as Label,
				"file": card.get_node_or_null("VBox/FileLabel") as Label,
				"progress": pbar,
				"metrics": card.get_node_or_null("VBox/MetricsLabel") as Label,
				"spark": spark,
				"accent": accent,
			}

	_apply_texture(_viewport.get_texture())


func set_fallback_mode(use_fallback: bool) -> void:
	use_png_fallback = use_fallback
	if _viewport and is_instance_valid(_viewport):
		_viewport.queue_free()
	_viewport = null
	_hub_ui = null
	_cards.clear()
	if use_fallback:
		_apply_png_fallback()
	else:
		_using_fallback = false
		setup(_target_mesh)


func update_all(agents: Dictionary, meta: Dictionary) -> void:
	_latest_agents = agents
	if _using_fallback or _hub_ui == null:
		return

	var source := str(meta.get("source", "demo")).to_upper()
	if _source_label:
		_source_label.text = "● %s" % source
	if _clock_label:
		_clock_label.text = Time.get_time_string_from_system()

	var working_count := 0
	var feed_parts := PackedStringArray()
	for id in ["antigravity", "codex", "claude"]:
		if not agents.has(id) or not _cards.has(id):
			continue
		var d: Dictionary = agents[id]
		var c: Dictionary = _cards[id]
		var status := str(d.get("status", "idle")).to_upper()
		if status == "WORKING":
			working_count += 1
		var accent_hex := str(d.get("accent_hex", ""))
		var accent: Color = Color.html(accent_hex) if (not accent_hex.is_empty() and Color.html_is_valid(accent_hex)) else c["accent"]
		var prog := clampf(float(d.get("progress_pct", 0.0)), 0.0, 100.0)
		var cpu := clampf(float(d.get("cpu_pct", 0.0)), 0.0, 100.0)

		if c["name"]:
			(c["name"] as Label).text = "%s  (%s)" % [str(d.get("display_name", id.capitalize())).to_upper(), str(d.get("provider", ""))]
			(c["name"] as Label).add_theme_color_override("font_color", accent.lightened(0.25))
		if c["status"]:
			var sl := c["status"] as Label
			sl.text = status
			var scol := accent if status == "WORKING" else (Color("#F59E0B") if status == "THINKING" else Color("#94A3B8"))
			sl.add_theme_color_override("font_color", scol.lightened(0.2))
		if c["model"]:
			(c["model"] as Label).text = str(d.get("model_name", ""))
		if c["task"]:
			(c["task"] as Label).text = str(d.get("current_task", ""))
		if c["file"]:
			(c["file"] as Label).text = "File: " + str(d.get("active_file", ""))
		if c["progress"]:
			(c["progress"] as ProgressBar).value = prog
		if c["metrics"]:
			(c["metrics"] as Label).text = "PROGRESS %d%%   •   CPU %d%%" % [int(round(prog)), int(round(cpu))]
		if c["spark"]:
			(c["spark"] as SparklineControl).set_accent(accent)

		var lines: Array = d.get("terminal_lines", [])
		if lines.size() > 0:
			feed_parts.append("%s: %s" % [id.to_upper(), str(lines[lines.size() - 1]).substr(0, 56)])

	if _feed_label:
		_feed_label.text = "%d/3 ACTIVE   |   %s" % [working_count, "   •   ".join(feed_parts)]


func _process(delta: float) -> void:
	if _using_fallback or _hub_ui == null:
		return
	_spark_timer += delta
	if _spark_timer >= 0.55:
		_spark_timer = 0.0
		if _clock_label:
			_clock_label.text = Time.get_time_string_from_system()
		for id in ["antigravity", "codex", "claude"]:
			if _cards.has(id) and _latest_agents.has(id):
				var cpu := float((_latest_agents[id] as Dictionary).get("cpu_pct", 45.0))
				var spark: SparklineControl = _cards[id]["spark"]
				if spark:
					spark.push_sample(cpu + randf_range(-10.0, 10.0))


func _apply_png_fallback() -> void:
	_using_fallback = true
	var tex: Texture2D = null
	var res_path := "res://assets/screens/wall_hub.png"
	if ResourceLoader.exists(res_path):
		tex = load(res_path) as Texture2D
	if tex == null:
		var abs_path := ProjectSettings.globalize_path("res://../assets/screens/wall_hub.png")
		if FileAccess.file_exists(abs_path):
			var img := Image.load_from_file(abs_path)
			if img != null and not img.is_empty():
				tex = ImageTexture.create_from_image(img)
	if tex:
		_apply_texture(tex)


func _apply_texture(tex: Texture2D) -> void:
	if _target_mesh == null:
		return
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.albedo_texture = tex
	mat.emission_enabled = true
	mat.emission = Color.WHITE
	mat.emission_texture = tex
	mat.emission_energy_multiplier = emission_energy
	mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	_target_mesh.set_surface_override_material(0, mat)
