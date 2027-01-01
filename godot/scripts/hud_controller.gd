extends CanvasLayer
class_name HUDController

## Sleek studio HUD overlay:
##   - Top-left brand badge + live telemetry source indicator
##   - Top-right Inspector toggle + Screen Mode toggle (Live SubViewport / PNG Fallback)
##   - Bottom-center quick-focus pill dock [0..5] with animated status dots
##   - Right-side collapsible Task Inspector Drawer (status switch + live task update POST)

signal focus_requested(preset_id: String)
signal inspector_opened
signal agent_patch_requested(agent_id: String, patch: Dictionary)
signal screen_fallback_toggled(use_fallback: bool)

const PRESETS := [
	{"id": "overview", "key": "0", "label": "Overview", "accent": "#ECEAE5"},
	{"id": "antigravity", "key": "1", "label": "Antigravity", "accent": "#00D4FF"},
	{"id": "codex", "key": "2", "label": "Codex", "accent": "#34E5A4"},
	{"id": "claude", "key": "3", "label": "Claude", "accent": "#C97A57"},
	{"id": "hub", "key": "4", "label": "Wall Hub", "accent": "#7C5CFF"},
	{"id": "walk", "key": "5", "label": "HR Walk", "accent": "#FFCA76"},
]

var _agents: Dictionary = {}
var _active_preset: String = "overview"
var _selected_agent: String = "antigravity"
var _inspector_open: bool = false
var _fallback_mode: bool = false
var _pulse_time: float = 0.0

var _hud_root: Control
var _source_dot: ColorRect
var _source_label: Label
var _preset_buttons: Dictionary = {}
var _status_dots: Dictionary = {}
var _hint: Label
var _nearby_agent := ""
var _prompt: PanelContainer
var _prompt_title: Label
var _prompt_status: Label
var _prompt_task: Label
var _inspector_panel: PanelContainer
var _inspector_toggle_btn: Button
var _insp_title: Label
var _insp_provider: Label
var _insp_status_pill: Label
var _insp_status_style: StyleBoxFlat
var _insp_file: Label
var _insp_progress: ProgressBar
var _insp_progress_fill: StyleBoxFlat
var _insp_metrics: Label
var _insp_task_input: LineEdit
var _insp_terminal: RichTextLabel
var _insp_code: RichTextLabel
var _fallback_btn: Button


func _ready() -> void:
	layer = 10
	_build_ui()
	set_active_preset("overview")


func _unhandled_input(event: InputEvent) -> void:
	var focused := get_viewport().gui_get_focus_owner()
	if focused is LineEdit or focused is TextEdit:
		return
	if event.is_action_pressed("toggle_hud"):
		if _hud_root:
			_hud_root.visible = not _hud_root.visible
	elif event is InputEventKey and event.pressed and not event.echo:
		if event.keycode == KEY_I:
			_toggle_inspector()


func _process(delta: float) -> void:
	_pulse_time += delta
	for id in ["antigravity", "codex", "claude"]:
		if not _status_dots.has(id):
			continue
		var dot: ColorRect = _status_dots[id]
		var st := "idle"
		if _agents.has(id):
			st = str((_agents[id] as Dictionary).get("status", "idle")).to_lower()
		if st == "working":
			dot.modulate.a = 0.72 + 0.28 * sin(_pulse_time * 5.0)
		elif st == "thinking":
			dot.modulate.a = 0.55 + 0.45 * sin(_pulse_time * 2.2)
		else:
			dot.modulate.a = 0.45


func set_active_preset(preset_id: String, visiting := false) -> void:
	_active_preset = preset_id
	if visiting:
		_hint.text = "E / Esc: Return to HR Walk  ·  I: Inspector  ·  H: HUD"
	elif preset_id == "walk":
		_hint.text = "WASD / Arrows: Walk  ·  E: Inspect  ·  Z: Wake up  ·  C: Coffee  ·  Drag: Orbit  ·  Scroll: Zoom  ·  0: Overview"
	else:
		_hint.text = "WASD: Walk  ·  Z: Wake up  ·  C: Coffee  ·  Drag: Orbit  ·  Shift+drag: Pan  ·  Scroll: Zoom  ·  I: Inspector  ·  H: HUD"
	for item in PRESETS:
		var pid: String = item["id"]
		if not _preset_buttons.has(pid):
			continue
		var btn: Button = _preset_buttons[pid]
		var accent := Color.html(item["accent"])
		var sb := StyleBoxFlat.new()
		sb.set_corner_radius_all(10)
		sb.content_margin_left = 12
		sb.content_margin_right = 14
		sb.content_margin_top = 8
		sb.content_margin_bottom = 8
		if pid == preset_id:
			sb.bg_color = Color(accent.r, accent.g, accent.b, 0.24)
			sb.border_color = accent
			sb.set_border_width_all(2)
			btn.add_theme_color_override("font_color", Color.WHITE)
		else:
			sb.bg_color = Color(0.08, 0.1, 0.14, 0.78)
			sb.border_color = Color(1, 1, 1, 0.12)
			sb.set_border_width_all(1)
			btn.add_theme_color_override("font_color", Color(0.84, 0.88, 0.94))
		btn.add_theme_stylebox_override("normal", sb)
		var hover := sb.duplicate() as StyleBoxFlat
		hover.bg_color = Color(accent.r, accent.g, accent.b, 0.30)
		btn.add_theme_stylebox_override("hover", hover)
		btn.add_theme_stylebox_override("pressed", hover)

	if preset_id in ["antigravity", "codex", "claude"]:
		_selected_agent = preset_id
		_refresh_inspector()


func update_connection(source: String, ok: bool) -> void:
	if _source_label == null or _source_dot == null:
		return
	match source:
		"http":
			_source_label.text = "LIVE HTTP"
			_source_dot.color = Color("#34E5A4")
		"file":
			_source_label.text = "FILE BRIDGE"
			_source_dot.color = Color("#00D4FF")
		_:
			_source_label.text = "DEMO DATA" if not ok else source.to_upper()
			_source_dot.color = Color("#FFB969")


func update_agents(agents: Dictionary) -> void:
	_agents = agents
	for id in ["antigravity", "codex", "claude"]:
		if not _status_dots.has(id) or not agents.has(id):
			continue
		var d: Dictionary = agents[id]
		var dot: ColorRect = _status_dots[id]
		var st := str(d.get("status", "idle")).to_lower()
		var hex := str(d.get("accent_hex", "#00D4FF"))
		var accent := Color.html(hex) if Color.html_is_valid(hex) else Color("#00D4FF")
		dot.color = accent if st == "working" else (Color("#FFB969") if st == "thinking" else Color("#64748B"))
	_refresh_inspector()
	_refresh_prompt()


func set_nearby_agent(id: String) -> void:
	if _nearby_agent == id:
		return
	_nearby_agent = id
	_refresh_prompt()


func _refresh_prompt() -> void:
	_prompt.visible = _agents.has(_nearby_agent)
	if not _prompt.visible:
		return
	var data: Dictionary = _agents[_nearby_agent]
	var accent := Color.from_string(str(data.get("accent_hex", "")), Color.WHITE)
	_prompt_title.text = "[E]  Inspect " + str(data.get("display_name", _nearby_agent.capitalize()))
	_prompt_title.add_theme_color_override("font_color", accent.lightened(0.35))
	_prompt_status.text = str(data.get("status", "idle")).to_upper()
	_prompt_status.add_theme_color_override("font_color", _status_dots[_nearby_agent].color.lightened(0.25))
	_prompt_task.text = str(data.get("current_task", ""))


func _build_ui() -> void:
	_hud_root = Control.new()
	_hud_root.name = "HUDRoot"
	_hud_root.set_anchors_preset(Control.PRESET_FULL_RECT)
	_hud_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_hud_root)

	# Top-left studio title + live source badge
	var top_left := PanelContainer.new()
	top_left.position = Vector2(18, 16)
	var tl_style := _glass_panel_style(Color(0.06, 0.08, 0.11, 0.82), 12)
	tl_style.content_margin_left = 14
	tl_style.content_margin_right = 14
	tl_style.content_margin_top = 8
	tl_style.content_margin_bottom = 8
	top_left.add_theme_stylebox_override("panel", tl_style)
	_hud_root.add_child(top_left)

	var tl_hbox := HBoxContainer.new()
	tl_hbox.add_theme_constant_override("separation", 12)
	top_left.add_child(tl_hbox)

	var title := Label.new()
	title.text = "AI AGENTS STUDIO"
	title.add_theme_font_size_override("font_size", 15)
	title.add_theme_color_override("font_color", Color("#F2F5F9"))
	tl_hbox.add_child(title)

	var sep := VSeparator.new()
	tl_hbox.add_child(sep)

	_source_dot = ColorRect.new()
	_source_dot.custom_minimum_size = Vector2(8, 8)
	_source_dot.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	_source_dot.color = Color("#FFB969")
	tl_hbox.add_child(_source_dot)

	_source_label = Label.new()
	_source_label.text = "CONNECTING"
	_source_label.add_theme_font_size_override("font_size", 12)
	_source_label.add_theme_color_override("font_color", Color("#CBD5E1"))
	tl_hbox.add_child(_source_label)

	# Top-right utility buttons
	var top_right := HBoxContainer.new()
	top_right.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	top_right.offset_left = -310
	top_right.offset_top = 16
	top_right.offset_right = -18
	top_right.offset_bottom = 54
	top_right.alignment = BoxContainer.ALIGNMENT_END
	top_right.add_theme_constant_override("separation", 8)
	_hud_root.add_child(top_right)

	var util_sb := _glass_panel_style(Color(0.06, 0.08, 0.11, 0.86), 10)
	util_sb.content_margin_left = 12
	util_sb.content_margin_right = 12
	util_sb.content_margin_top = 6
	util_sb.content_margin_bottom = 6
	var util_hover := util_sb.duplicate() as StyleBoxFlat
	util_hover.bg_color = Color(0.14, 0.18, 0.25, 0.94)

	_fallback_btn = Button.new()
	_fallback_btn.text = "Live UI"
	_fallback_btn.focus_mode = Control.FOCUS_NONE
	_fallback_btn.tooltip_text = "Toggle between live SubViewport UI and assets/screens/*.png"
	_fallback_btn.add_theme_font_size_override("font_size", 12)
	_fallback_btn.add_theme_stylebox_override("normal", util_sb)
	_fallback_btn.add_theme_stylebox_override("hover", util_hover)
	_fallback_btn.add_theme_stylebox_override("pressed", util_hover)
	_fallback_btn.pressed.connect(func():
		_fallback_mode = not _fallback_mode
		_fallback_btn.text = "PNG Fallback" if _fallback_mode else "Live UI"
		screen_fallback_toggled.emit(_fallback_mode)
	)
	top_right.add_child(_fallback_btn)

	_inspector_toggle_btn = Button.new()
	_inspector_toggle_btn.text = "Inspector [I]"
	_inspector_toggle_btn.focus_mode = Control.FOCUS_NONE
	_inspector_toggle_btn.add_theme_font_size_override("font_size", 12)
	_inspector_toggle_btn.add_theme_stylebox_override("normal", util_sb)
	_inspector_toggle_btn.add_theme_stylebox_override("hover", util_hover)
	_inspector_toggle_btn.add_theme_stylebox_override("pressed", util_hover)
	_inspector_toggle_btn.pressed.connect(_toggle_inspector)
	top_right.add_child(_inspector_toggle_btn)

	# Bottom-center quick-focus dock
	var dock_wrap := PanelContainer.new()
	dock_wrap.set_anchors_preset(Control.PRESET_CENTER_BOTTOM)
	dock_wrap.grow_horizontal = Control.GROW_DIRECTION_BOTH
	dock_wrap.grow_vertical = Control.GROW_DIRECTION_BEGIN
	dock_wrap.offset_bottom = -20
	var dock_sb := _glass_panel_style(Color(0.06, 0.08, 0.11, 0.88), 16)
	dock_sb.content_margin_left = 10
	dock_sb.content_margin_right = 10
	dock_sb.content_margin_top = 8
	dock_sb.content_margin_bottom = 8
	dock_wrap.add_theme_stylebox_override("panel", dock_sb)
	_hud_root.add_child(dock_wrap)

	var dock_hbox := HBoxContainer.new()
	dock_hbox.add_theme_constant_override("separation", 8)
	dock_wrap.add_child(dock_hbox)

	for item in PRESETS:
		var pid: String = item["id"]
		var btn := Button.new()
		btn.text = "[%s]  %s" % [item["key"], item["label"]]
		btn.focus_mode = Control.FOCUS_NONE
		btn.add_theme_font_size_override("font_size", 13)
		btn.pressed.connect(func(): focus_requested.emit(pid))
		dock_hbox.add_child(btn)
		_preset_buttons[pid] = btn

		if pid in ["antigravity", "codex", "claude"]:
			var dot := ColorRect.new()
			dot.custom_minimum_size = Vector2(7, 7)
			dot.color = Color.html(item["accent"])
			dot.position = Vector2(6, 6)
			dot.mouse_filter = Control.MOUSE_FILTER_IGNORE
			btn.add_child(dot)
			_status_dots[pid] = dot

	# Hint pill tucked cleanly under top-left badge (zero overlap with bottom dock)
	var hint_wrap := PanelContainer.new()
	hint_wrap.position = Vector2(18, 56)
	var hint_sb := _glass_panel_style(Color(0.06, 0.08, 0.11, 0.72), 9)
	hint_sb.content_margin_left = 11
	hint_sb.content_margin_right = 11
	hint_sb.content_margin_top = 4
	hint_sb.content_margin_bottom = 4
	hint_wrap.add_theme_stylebox_override("panel", hint_sb)
	_hud_root.add_child(hint_wrap)

	_hint = Label.new()
	_hint.add_theme_font_size_override("font_size", 11)
	_hint.add_theme_color_override("font_color", Color(0.88, 0.91, 0.96, 0.88))
	hint_wrap.add_child(_hint)

	_build_walk_prompt()
	_build_inspector_drawer()


func _build_walk_prompt() -> void:
	# Stay clear of the full-height player at center and the dock below.
	_prompt = PanelContainer.new()
	_prompt.name = "WalkPrompt"
	_prompt.set_anchors_preset(Control.PRESET_BOTTOM_LEFT)
	_prompt.grow_vertical = Control.GROW_DIRECTION_BEGIN
	_prompt.offset_left = 18
	_prompt.offset_right = 406
	_prompt.offset_bottom = -98
	_prompt.visible = false
	var style := _glass_panel_style(Color(0.055, 0.075, 0.11, 0.93), 14)
	style.content_margin_left = 16
	style.content_margin_right = 16
	style.content_margin_top = 12
	style.content_margin_bottom = 12
	_prompt.add_theme_stylebox_override("panel", style)
	_hud_root.add_child(_prompt)

	var stack := VBoxContainer.new()
	stack.add_theme_constant_override("separation", 6)
	_prompt.add_child(stack)
	var header := HBoxContainer.new()
	stack.add_child(header)
	_prompt_title = Label.new()
	_prompt_title.add_theme_font_size_override("font_size", 17)
	_prompt_title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_prompt_title.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	header.add_child(_prompt_title)
	_prompt_status = Label.new()
	_prompt_status.add_theme_font_size_override("font_size", 11)
	header.add_child(_prompt_status)

	_prompt_task = Label.new()
	_prompt_task.add_theme_font_size_override("font_size", 14)
	_prompt_task.add_theme_color_override("font_color", Color("#DFE6F1"))
	_prompt_task.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_prompt_task.max_lines_visible = 2
	_prompt_task.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	stack.add_child(_prompt_task)


func _build_inspector_drawer() -> void:
	_inspector_panel = PanelContainer.new()
	_inspector_panel.set_anchors_preset(Control.PRESET_RIGHT_WIDE)
	_inspector_panel.offset_left = -356
	_inspector_panel.offset_top = 68
	_inspector_panel.offset_right = -18
	_inspector_panel.offset_bottom = -86
	_inspector_panel.visible = false
	var sb := _glass_panel_style(Color(0.06, 0.085, 0.12, 0.92), 14)
	sb.content_margin_left = 16
	sb.content_margin_right = 16
	sb.content_margin_top = 14
	sb.content_margin_bottom = 14
	_inspector_panel.add_theme_stylebox_override("panel", sb)
	_hud_root.add_child(_inspector_panel)

	var vbox := VBoxContainer.new()
	vbox.add_theme_constant_override("separation", 10)
	_inspector_panel.add_child(vbox)

	# Agent selector tabs
	var tab_row := HBoxContainer.new()
	tab_row.add_theme_constant_override("separation", 6)
	vbox.add_child(tab_row)
	for id in ["antigravity", "codex", "claude"]:
		var b := Button.new()
		b.text = id.capitalize()
		b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		b.focus_mode = Control.FOCUS_NONE
		b.add_theme_font_size_override("font_size", 12)
		b.pressed.connect(func():
			_selected_agent = id
			_refresh_inspector()
			focus_requested.emit(id)
		)
		tab_row.add_child(b)

	var header := HBoxContainer.new()
	vbox.add_child(header)
	_insp_title = Label.new()
	_insp_title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_insp_title.add_theme_font_size_override("font_size", 19)
	header.add_child(_insp_title)

	_insp_status_pill = Label.new()
	_insp_status_style = StyleBoxFlat.new()
	_insp_status_style.set_corner_radius_all(8)
	_insp_status_style.content_margin_left = 8
	_insp_status_style.content_margin_right = 8
	_insp_status_style.content_margin_top = 3
	_insp_status_style.content_margin_bottom = 3
	_insp_status_pill.add_theme_stylebox_override("normal", _insp_status_style)
	_insp_status_pill.add_theme_font_size_override("font_size", 11)
	header.add_child(_insp_status_pill)

	_insp_provider = Label.new()
	_insp_provider.add_theme_font_size_override("font_size", 12)
	_insp_provider.add_theme_color_override("font_color", Color("#94A3B8"))
	vbox.add_child(_insp_provider)

	_insp_file = Label.new()
	_insp_file.add_theme_font_size_override("font_size", 12)
	_insp_file.add_theme_color_override("font_color", Color("#E2E8F0"))
	_insp_file.clip_text = true
	vbox.add_child(_insp_file)

	_insp_progress = ProgressBar.new()
	_insp_progress.custom_minimum_size = Vector2(0, 10)
	_insp_progress.show_percentage = false
	_insp_progress_fill = StyleBoxFlat.new()
	_insp_progress_fill.set_corner_radius_all(5)
	_insp_progress.add_theme_stylebox_override("fill", _insp_progress_fill)
	vbox.add_child(_insp_progress)

	_insp_metrics = Label.new()
	_insp_metrics.add_theme_font_size_override("font_size", 12)
	_insp_metrics.add_theme_color_override("font_color", Color("#CBD5E1"))
	vbox.add_child(_insp_metrics)

	# Task editor
	var edit_lbl := Label.new()
	edit_lbl.text = "CURRENT TASK (LIVE UPDATE)"
	edit_lbl.add_theme_font_size_override("font_size", 10)
	edit_lbl.add_theme_color_override("font_color", Color("#94A3B8"))
	vbox.add_child(edit_lbl)

	_insp_task_input = LineEdit.new()
	_insp_task_input.placeholder_text = "Enter new task..."
	_insp_task_input.add_theme_font_size_override("font_size", 12)
	_insp_task_input.text_submitted.connect(func(txt: String):
		if not txt.strip_edges().is_empty():
			agent_patch_requested.emit(_selected_agent, {"current_task": txt.strip_edges()})
			_insp_task_input.release_focus()
	)
	vbox.add_child(_insp_task_input)

	var st_row := HBoxContainer.new()
	st_row.add_theme_constant_override("separation", 6)
	vbox.add_child(st_row)
	for st in ["working", "thinking", "idle"]:
		var sb_btn := Button.new()
		sb_btn.text = st.to_upper()
		sb_btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		sb_btn.focus_mode = Control.FOCUS_NONE
		sb_btn.add_theme_font_size_override("font_size", 11)
		sb_btn.pressed.connect(func():
			var patch := {"status": st}
			if not _insp_task_input.text.strip_edges().is_empty():
				patch["current_task"] = _insp_task_input.text.strip_edges()
			agent_patch_requested.emit(_selected_agent, patch)
		)
		st_row.add_child(sb_btn)

	var term_hdr := Label.new()
	term_hdr.text = "TERMINAL STREAM"
	term_hdr.add_theme_font_size_override("font_size", 10)
	term_hdr.add_theme_color_override("font_color", Color("#94A3B8"))
	vbox.add_child(term_hdr)

	_insp_terminal = RichTextLabel.new()
	_insp_terminal.custom_minimum_size = Vector2(0, 120)
	_insp_terminal.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_insp_terminal.add_theme_font_size_override("normal_font_size", 11)
	_insp_terminal.scroll_following = true
	vbox.add_child(_insp_terminal)

	var code_hdr := Label.new()
	code_hdr.text = "ACTIVE SNIPPET"
	code_hdr.add_theme_font_size_override("font_size", 10)
	code_hdr.add_theme_color_override("font_color", Color("#94A3B8"))
	vbox.add_child(code_hdr)

	_insp_code = RichTextLabel.new()
	_insp_code.custom_minimum_size = Vector2(0, 110)
	_insp_code.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_insp_code.add_theme_font_size_override("normal_font_size", 11)
	vbox.add_child(_insp_code)


func _toggle_inspector() -> void:
	if not _inspector_open and not _nearby_agent.is_empty():
		_selected_agent = _nearby_agent
	set_inspector_open(not _inspector_open)


func set_inspector_open(open: bool) -> void:
	_inspector_open = open
	_inspector_panel.visible = open
	if open:
		inspector_opened.emit()
		_hud_root.show()
		_refresh_inspector()


func _refresh_inspector() -> void:
	if _inspector_panel == null or not _agents.has(_selected_agent):
		return
	var d: Dictionary = _agents[_selected_agent]
	var hex := str(d.get("accent_hex", "#00D4FF"))
	var accent := Color.html(hex) if Color.html_is_valid(hex) else Color("#00D4FF")
	var st := str(d.get("status", "idle")).to_upper()

	_insp_title.text = str(d.get("display_name", _selected_agent.capitalize()))
	_insp_title.add_theme_color_override("font_color", accent.lightened(0.25))
	_insp_provider.text = "%s  ·  %s" % [str(d.get("provider", "")), str(d.get("model_name", ""))]
	_insp_file.text = "Active: " + str(d.get("active_file", ""))

	var st_col := accent if st == "WORKING" else (Color("#FFB969") if st == "THINKING" else Color("#94A3B8"))
	_insp_status_pill.text = st
	_insp_status_pill.add_theme_color_override("font_color", st_col.lightened(0.3))
	_insp_status_style.bg_color = Color(st_col.r, st_col.g, st_col.b, 0.22)
	_insp_status_style.border_color = st_col
	_insp_status_style.set_border_width_all(1)

	var prog := float(d.get("progress_pct", 0.0))
	var cpu := float(d.get("cpu_pct", 0.0))
	var tps := int(d.get("tokens_per_sec", 0))
	_insp_progress.value = prog
	_insp_progress_fill.bg_color = accent
	_insp_metrics.text = "Progress %d%%  ·  CPU %.1f%%  ·  %d tok/s" % [int(round(prog)), cpu, tps]

	if not _insp_task_input.has_focus():
		_insp_task_input.text = str(d.get("current_task", ""))

	var lines: Array = d.get("terminal_lines", [])
	var term_out := PackedStringArray()
	for l in lines:
		term_out.append(str(l))
	_insp_terminal.text = "\n".join(term_out)
	_insp_code.text = str(d.get("code_snippet", ""))


func _glass_panel_style(bg: Color, radius: int) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = bg
	sb.border_color = Color(1, 1, 1, 0.14)
	sb.set_border_width_all(1)
	sb.set_corner_radius_all(radius)
	return sb
