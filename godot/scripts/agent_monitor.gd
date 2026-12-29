extends Node
class_name AgentMonitor

## Binds live SubViewport IDE/terminal UI textures onto an agent's PC monitor meshes
## (Screen_<Agent>_Main and Screen_<Agent>_Side), with graceful fallback to
## res://assets/screens/<agent>_{main,side}.png (or ../assets/screens/...).

@export var agent_id: String = "antigravity"
@export var screen_role: String = "main" # "main" (1024x576) or "side" (576x1024)
@export var use_png_fallback: bool = false
@export var emission_energy: float = 1.06

const MONITOR_SCENE := preload("res://scenes/monitor_screen.tscn")

var _target_mesh: MeshInstance3D
var _viewport: SubViewport
var _screen_ui: Control
var _material: StandardMaterial3D
var _using_fallback: bool = false

var _accent: Color = Color("#00D2FF")
var _secondary: Color = Color("#6366F1")
var _status: String = "working"
var _time: float = 0.0
var _cursor_on: bool = true
var _spark_timer: float = 0.0
var _last_cpu: float = 52.0
var _last_lines: Array = []

# Cached UI nodes inside monitor_screen.tscn
var _bg_panel: Panel
var _header_bar: Panel
var _accent_strip: ColorRect
var _title_label: Label
var _file_label: Label
var _model_label: Label
var _status_badge: Label
var _status_style: StyleBoxFlat
var _task_label: Label
var _progress_bar: ProgressBar
var _progress_fill: StyleBoxFlat
var _progress_val: Label
var _cpu_bar: ProgressBar
var _cpu_fill: StyleBoxFlat
var _cpu_val: Label
var _code_label: RichTextLabel
var _terminal_label: RichTextLabel
var _sparkline: SparklineControl
var _pipeline_label: RichTextLabel
var _footer_label: Label
var _main_split: BoxContainer
var _code_panel: Control
var _side_panel: Control


var _is_portrait: bool = false


func setup(mesh: MeshInstance3D, p_agent_id: String, p_role: String, accent: Color, secondary: Color) -> void:
	_target_mesh = mesh
	agent_id = p_agent_id
	screen_role = p_role
	_accent = accent
	_secondary = secondary

	if use_png_fallback:
		_apply_png_fallback()
		return

	# Match SubViewport aspect to the actual 3D monitor mesh so text is never stretched.
	_is_portrait = (screen_role == "side")
	if _target_mesh and _target_mesh.mesh:
		var aabb := _target_mesh.mesh.get_aabb()
		var horiz := maxf(aabb.size.x, aabb.size.z)
		var vert := aabb.size.y
		if vert > 0.01 and horiz > 0.01:
			_is_portrait = vert > horiz * 1.1

	_viewport = SubViewport.new()
	_viewport.name = "VP_%s_%s" % [agent_id.capitalize(), screen_role.capitalize()]
	_viewport.size = Vector2i(576, 1024) if _is_portrait else Vector2i(1024, 576)
	_viewport.disable_3d = true
	_viewport.transparent_bg = false
	_viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	_viewport.render_target_clear_mode = SubViewport.CLEAR_MODE_ONCE
	add_child(_viewport)

	_screen_ui = MONITOR_SCENE.instantiate() as Control
	if _screen_ui == null:
		_apply_png_fallback()
		return

	_screen_ui.size = Vector2(_viewport.size)
	_screen_ui.custom_minimum_size = Vector2(_viewport.size)
	_viewport.add_child(_screen_ui)
	_bind_ui_refs()
	_configure_theme_and_layout()
	_apply_texture_to_mesh(_viewport.get_texture())


func set_fallback_mode(use_fallback: bool) -> void:
	use_png_fallback = use_fallback
	if use_fallback:
		_cleanup_viewport()
		_apply_png_fallback()
	else:
		_using_fallback = false
		_cleanup_viewport()
		setup(_target_mesh, agent_id, screen_role, _accent, _secondary)


func _cleanup_viewport() -> void:
	if _viewport and is_instance_valid(_viewport):
		_viewport.queue_free()
	_viewport = null
	_screen_ui = null


func is_using_fallback() -> bool:
	return _using_fallback


func update_state(data: Dictionary) -> void:
	if _using_fallback or _screen_ui == null:
		return

	var accent_hex := str(data.get("accent_hex", ""))
	if not accent_hex.is_empty() and Color.html_is_valid(accent_hex):
		_accent = Color.html(accent_hex)
	var secondary_hex := str(data.get("secondary_hex", ""))
	if not secondary_hex.is_empty() and Color.html_is_valid(secondary_hex):
		_secondary = Color.html(secondary_hex)

	_status = str(data.get("status", "working")).to_lower().strip_edges()
	var display_name := str(data.get("display_name", agent_id.capitalize()))
	var provider := str(data.get("provider", ""))
	var model_name := str(data.get("model_name", ""))
	var task := str(data.get("current_task", "Monitoring workspace..."))
	var active_file := str(data.get("active_file", "main.gd"))
	var progress := clampf(float(data.get("progress_pct", 50.0)), 0.0, 100.0)
	var cpu := clampf(float(data.get("cpu_pct", 45.0)), 0.0, 100.0)
	var tps := int(data.get("tokens_per_sec", 0))
	_last_cpu = cpu

	var snippet := str(data.get("code_snippet", ""))
	var lines: Array = []
	if data.has("terminal_lines") and data["terminal_lines"] is Array:
		lines = data["terminal_lines"]
	_last_lines = lines

	_refresh_accent_styles()

	if _title_label:
		_title_label.text = "%s  //  %s" % [display_name.to_upper(), provider.to_upper()]
	if _file_label:
		_file_label.text = "●  " + active_file
	if _model_label:
		_model_label.text = model_name
	if _status_badge:
		_status_badge.text = "  %s  " % _status.to_upper()
	if _task_label:
		_task_label.text = task
	if _progress_bar:
		_progress_bar.value = progress
	if _progress_val:
		_progress_val.text = "%d%%" % int(round(progress))
	if _cpu_bar:
		_cpu_bar.value = cpu
	if _cpu_val:
		_cpu_val.text = "%d%% CPU" % int(round(cpu))
	if _code_label:
		_code_label.text = _format_code_bbcode(snippet)
	if _pipeline_label:
		_pipeline_label.text = _format_pipeline_bbcode(data, display_name, _status, progress, active_file)
	if _sparkline:
		_sparkline.set_accent(_accent)
		if data.has("throughput_history") and data["throughput_history"] is Array:
			var hist: Array = data["throughput_history"]
			if hist.size() > 2:
				_sparkline.values.clear()
				for v in hist:
					_sparkline.values.append(clampf(float(v), 0.0, 100.0))
				_sparkline.queue_redraw()
	if _terminal_label:
		_terminal_label.text = _format_terminal_bbcode(lines, _cursor_on)
	if _footer_label:
		var role_tag := "TELEMETRY / PIPELINE" if screen_role == "side" else "PRIMARY IDE"
		var tps_tag := ("  |  %d tok/s" % tps) if tps > 0 else ""
		_footer_label.text = "%s%s   |   LIVE BRIDGE   |   %s" % [role_tag, tps_tag, Time.get_time_string_from_system()]


func _process(delta: float) -> void:
	if _using_fallback or _screen_ui == null:
		return
	_time += delta
	var prev_cursor := _cursor_on
	_cursor_on = fmod(_time, 1.0) < 0.55
	if _cursor_on != prev_cursor and _terminal_label:
		_terminal_label.text = _format_terminal_bbcode(_last_lines, _cursor_on)

	_spark_timer += delta
	if _spark_timer >= 0.45:
		_spark_timer = 0.0
		var jitter := 12.0 if _status == "working" else (6.0 if _status == "thinking" else 2.5)
		if _sparkline:
			_sparkline.push_sample(_last_cpu + randf_range(-jitter, jitter))
		if _footer_label:
			var role_tag := "PRIMARY IDE" if screen_role == "main" else "TELEMETRY / PIPELINE"
			_footer_label.text = "%s   |   LIVE BRIDGE   |   %s" % [role_tag, Time.get_time_string_from_system()]


func _bind_ui_refs() -> void:
	_bg_panel = _screen_ui.get_node_or_null("RootBG") as Panel
	_header_bar = _screen_ui.get_node_or_null("Margin/VBox/HeaderBar") as Panel
	_accent_strip = _screen_ui.get_node_or_null("AccentTopStrip") as ColorRect
	_title_label = _screen_ui.get_node_or_null("Margin/VBox/HeaderBar/HBox/TitleLabel") as Label
	_file_label = _screen_ui.get_node_or_null("Margin/VBox/HeaderBar/HBox/FileLabel") as Label
	_model_label = _screen_ui.get_node_or_null("Margin/VBox/HeaderBar/HBox/ModelLabel") as Label
	_status_badge = _screen_ui.get_node_or_null("Margin/VBox/HeaderBar/HBox/StatusBadge") as Label
	_task_label = _screen_ui.get_node_or_null("Margin/VBox/TaskCard/VBox/TaskLabel") as Label
	_progress_bar = _screen_ui.get_node_or_null("Margin/VBox/TaskCard/VBox/Meters/ProgBox/ProgressBar") as ProgressBar
	_progress_val = _screen_ui.get_node_or_null("Margin/VBox/TaskCard/VBox/Meters/ProgBox/ProgressVal") as Label
	_cpu_bar = _screen_ui.get_node_or_null("Margin/VBox/TaskCard/VBox/Meters/CpuBox/CpuBar") as ProgressBar
	_cpu_val = _screen_ui.get_node_or_null("Margin/VBox/TaskCard/VBox/Meters/CpuBox/CpuVal") as Label
	_main_split = _screen_ui.get_node_or_null("Margin/VBox/ContentSplit") as BoxContainer
	_code_panel = _screen_ui.get_node_or_null("Margin/VBox/ContentSplit/CodePanel") as Control
	_side_panel = _screen_ui.get_node_or_null("Margin/VBox/ContentSplit/SidePanel") as Control
	_code_label = _screen_ui.get_node_or_null("Margin/VBox/ContentSplit/CodePanel/VBox/CodeText") as RichTextLabel
	_pipeline_label = _screen_ui.get_node_or_null("Margin/VBox/ContentSplit/SidePanel/VBox/PipelineText") as RichTextLabel
	_sparkline = _screen_ui.get_node_or_null("Margin/VBox/ContentSplit/SidePanel/VBox/Sparkline") as SparklineControl
	_terminal_label = _screen_ui.get_node_or_null("Margin/VBox/TerminalPanel/VBox/TerminalText") as RichTextLabel
	_footer_label = _screen_ui.get_node_or_null("Margin/VBox/FooterLabel") as Label


func _configure_theme_and_layout() -> void:
	var bg_col := Color("#0B101B")
	var panel_col := Color("#121A2B")
	if agent_id == "codex":
		bg_col = Color("#080E0C")
		panel_col = Color("#0F1A16")
	elif agent_id == "claude":
		bg_col = Color("#1A130F")
		panel_col = Color("#261B15")

	if _bg_panel:
		var sb := StyleBoxFlat.new()
		sb.bg_color = bg_col
		sb.border_color = Color(_accent.r, _accent.g, _accent.b, 0.35)
		sb.set_border_width_all(3)
		_bg_panel.add_theme_stylebox_override("panel", sb)

	if _header_bar:
		var hsb := StyleBoxFlat.new()
		hsb.bg_color = panel_col.lightened(0.06)
		hsb.set_corner_radius_all(8)
		hsb.content_margin_left = 14
		hsb.content_margin_right = 14
		hsb.content_margin_top = 8
		hsb.content_margin_bottom = 8
		_header_bar.add_theme_stylebox_override("panel", hsb)

	_status_style = StyleBoxFlat.new()
	_status_style.set_corner_radius_all(12)
	_status_style.content_margin_left = 10
	_status_style.content_margin_right = 10
	_status_style.content_margin_top = 4
	_status_style.content_margin_bottom = 4
	if _status_badge:
		_status_badge.add_theme_stylebox_override("normal", _status_style)

	_progress_fill = StyleBoxFlat.new()
	_progress_fill.set_corner_radius_all(5)
	_cpu_fill = StyleBoxFlat.new()
	_cpu_fill.set_corner_radius_all(5)
	if _progress_bar:
		_progress_bar.add_theme_stylebox_override("fill", _progress_fill)
	if _cpu_bar:
		_cpu_bar.add_theme_stylebox_override("fill", _cpu_fill)

	# Adapt layout to actual mesh aspect (_is_portrait) and screen_role
	var term_panel := _screen_ui.get_node_or_null("Margin/VBox/TerminalPanel") as Control
	if screen_role == "side":
		if _main_split:
			_main_split.vertical = _is_portrait
		if _code_panel:
			_code_panel.visible = false
		if _side_panel:
			_side_panel.visible = true
			_side_panel.size_flags_vertical = Control.SIZE_EXPAND_FILL
		if _file_label:
			_file_label.visible = not _is_portrait
		if _model_label:
			_model_label.visible = not _is_portrait
		if not _is_portrait:
			if _sparkline:
				_sparkline.custom_minimum_size = Vector2(0, 52)
			if _pipeline_label:
				_pipeline_label.add_theme_font_size_override("normal_font_size", 16)
				_pipeline_label.add_theme_font_size_override("bold_font_size", 16)
			if term_panel:
				term_panel.custom_minimum_size = Vector2(0, 108)
	else:
		if _main_split:
			_main_split.vertical = false
		if _code_panel:
			_code_panel.visible = true
		if _side_panel:
			_side_panel.visible = false

	_refresh_accent_styles()


func _refresh_accent_styles() -> void:
	if _accent_strip:
		_accent_strip.color = _accent
	if _title_label:
		_title_label.add_theme_color_override("font_color", _accent.lightened(0.25))
	if _progress_fill:
		_progress_fill.bg_color = _accent
	if _cpu_fill:
		_cpu_fill.bg_color = _secondary
	if _status_style and _status_badge:
		var badge_col := _accent
		if _status == "thinking":
			badge_col = Color("#FFB969")
		elif _status == "idle":
			badge_col = Color("#64748B")
		_status_style.bg_color = Color(badge_col.r, badge_col.g, badge_col.b, 0.24)
		_status_style.border_color = badge_col
		_status_style.set_border_width_all(2)
		_status_badge.add_theme_color_override("font_color", badge_col.lightened(0.35))


func _format_code_bbcode(snippet: String) -> String:
	var lines := snippet.split("\n")
	var out := PackedStringArray()
	var accent_hex := _accent.to_html(false)
	for i in range(lines.size()):
		var ln := lines[i].replace("[", "(").replace("]", ")")
		var num := "[color=#5A657A]%02d[/color]  " % (i + 1)
		if ln.strip_edges().begins_with("+"):
			out.append(num + "[color=#4ADE80]%s[/color]" % ln)
		elif ln.strip_edges().begins_with("-"):
			out.append(num + "[color=#FB7185]%s[/color]" % ln)
		elif ln.strip_edges().begins_with("#") or ln.strip_edges().begins_with("//"):
			out.append(num + "[color=#8B9BB4]%s[/color]" % ln)
		elif ln.contains("func ") or ln.contains("def ") or ln.contains("class ") or ln.contains("function "):
			out.append(num + "[color=#%s]%s[/color]" % [accent_hex, ln])
		else:
			out.append(num + "[color=#E5ECF6]%s[/color]" % ln)
	return "\n".join(out)


func _format_pipeline_bbcode(data: Dictionary, display_name: String, status: String, progress: float, active_file: String) -> String:
	var accent_hex := _accent.to_html(false)
	var rows := PackedStringArray()

	if data.has("task_graph") and data["task_graph"] is Array and (data["task_graph"] as Array).size() > 0:
		rows.append("[b][color=#%s]TASK GRAPH — %s[/color][/b]" % [accent_hex, display_name.to_upper()])
		rows.append("")
		for item in data["task_graph"]:
			if item is Dictionary:
				var st := str(item.get("state", "queued")).to_upper()
				if st == "ACTIVE":
					st = "RUN"
				elif st == "QUEUED":
					st = "WAIT"
				rows.append(_pipe_line(str(item.get("label", "")), st))
	elif data.has("test_suite") and data["test_suite"] is Array and (data["test_suite"] as Array).size() > 0:
		rows.append("[b][color=#%s]TEST SUITE — %s[/color][/b]" % [accent_hex, display_name.to_upper()])
		rows.append("")
		for item in data["test_suite"]:
			if item is Dictionary:
				var st := str(item.get("status", "RUN")).to_upper()
				var label := "%s (%dms)" % [str(item.get("name", "")), int(item.get("ms", 0))]
				rows.append(_pipe_line(label, "DONE" if st == "PASS" else st))
	elif data.has("reasoning_trace") and data["reasoning_trace"] is Array and (data["reasoning_trace"] as Array).size() > 0:
		rows.append("[b][color=#%s]REASONING TRACE — %s[/color][/b]" % [accent_hex, display_name.to_upper()])
		rows.append("")
		for step in data["reasoning_trace"]:
			rows.append("[color=#EFE7DA]•  %s[/color]" % str(step).replace("[", "(").replace("]", ")"))
	else:
		var s1 := "DONE" if progress >= 20.0 else "RUN"
		var s2 := "DONE" if progress >= 50.0 else ("RUN" if progress >= 20.0 else "WAIT")
		var s3 := "DONE" if progress >= 80.0 else ("RUN" if progress >= 50.0 else "WAIT")
		var s4 := "DONE" if progress >= 98.0 else ("RUN" if progress >= 80.0 else "WAIT")
		rows.append("[b][color=#%s]TASK PIPELINE — %s[/color][/b]" % [accent_hex, display_name.to_upper()])
		rows.append("")
		rows.append(_pipe_line("01  Context & Spec Ingestion", s1))
		rows.append(_pipe_line("02  Synthesis / Implementation", s2))
		rows.append(_pipe_line("03  Verification & Checks", s3))
		rows.append(_pipe_line("04  Artifact Sync & Report", s4))

	rows.append("")
	rows.append("[color=#94A3B8]Active:[/color]  [color=#F1F5F9]%s[/color]" % active_file.replace("[", "(").replace("]", ")"))
	rows.append("[color=#94A3B8]State:[/color]   [color=#%s]%s[/color]  (%d%%)" % [accent_hex, status.to_upper(), int(round(progress))])
	return "\n".join(rows)


func _pipe_line(label: String, state: String) -> String:
	var col := "#4ADE80" if state == "DONE" else ("#38BDF8" if state == "RUN" else "#64748B")
	var dot := "●" if state != "WAIT" else "○"
	return "[color=%s]%s  %-5s[/color]  [color=#E2E8F0]%s[/color]" % [col, dot, state, label]


func _format_terminal_bbcode(lines: Array, cursor_on: bool) -> String:
	var out := PackedStringArray()
	var accent_hex := _accent.to_html(false)
	var max_lines := 11 if _is_portrait else 4
	var start_idx := maxi(0, lines.size() - max_lines)
	for i in range(start_idx, lines.size()):
		var raw := str(lines[i]).replace("[", "(").replace("]", ")")
		if raw.contains("PASS") or raw.contains("ok ") or raw.contains("All "):
			out.append("[color=#4ADE80]%s[/color]" % raw)
		elif raw.contains("ERR") or raw.contains("FAIL"):
			out.append("[color=#FB7185]%s[/color]" % raw)
		elif raw.begins_with("$") or raw.begins_with(">"):
			out.append("[color=#%s]%s[/color]" % [accent_hex, raw])
		else:
			out.append("[color=#CBD5E1]%s[/color]" % raw)
	var cursor := "█" if cursor_on else " "
	out.append("[color=#%s]%s@studio$[/color] %s" % [accent_hex, agent_id, cursor])
	return "\n".join(out)


func _apply_png_fallback() -> void:
	_using_fallback = true
	var filename := "%s_%s.png" % [agent_id, screen_role]
	var tex: Texture2D = null
	var res_path := "res://assets/screens/" + filename
	if ResourceLoader.exists(res_path):
		tex = load(res_path) as Texture2D
	if tex == null:
		var abs_path := ProjectSettings.globalize_path("res://../assets/screens/" + filename)
		if FileAccess.file_exists(abs_path):
			var img := Image.load_from_file(abs_path)
			if img != null and not img.is_empty():
				tex = ImageTexture.create_from_image(img)
	if tex:
		_apply_texture_to_mesh(tex)


func _apply_texture_to_mesh(tex: Texture2D) -> void:
	if _target_mesh == null:
		return
	_material = StandardMaterial3D.new()
	_material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_material.albedo_texture = tex
	_material.emission_enabled = true
	_material.emission = Color.WHITE
	_material.emission_texture = tex
	_material.emission_energy_multiplier = emission_energy
	_material.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	_target_mesh.set_surface_override_material(0, _material)
