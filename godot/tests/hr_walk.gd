extends SceneTree

## Run after importing: godot --headless --path godot --fixed-fps 60 --script res://tests/hr_walk.gd
var _failures := 0
var _ticks := 0


func _initialize() -> void:
	_run.call_deferred()


func _physics_process(_delta: float) -> bool:
	_ticks += 1
	if _ticks > 2400:
		push_error("HR walk test timed out")
		quit(1)
	return false


func _check(ok: bool, description: String) -> void:
	if not ok:
		_failures += 1
		push_error(description)


func _key(code: Key, pressed: bool, echo := false) -> void:
	var event := InputEventKey.new()
	event.keycode = code
	event.physical_keycode = code
	event.pressed = pressed
	event.echo = echo
	Input.parse_input_event(event)
	Input.flush_buffered_events()


func _tap(code: Key) -> void:
	_key(code, true)
	_key(code, false)


func _mouse(button: MouseButton, pressed: bool) -> void:
	var event := InputEventMouseButton.new()
	event.position = Vector2(720, 420)
	event.button_index = button
	event.pressed = pressed
	root.push_input(event, true)


func _wait(ticks: int) -> void:
	for i in ticks:
		await physics_frame


func _check_idle_face(lead: HRLead) -> void:
	var face := lead._face
	if not face:
		_check(false, "Expected a Face mesh with Blink and Smile")
		return
	var peak_blink := 0.0
	var closed_ticks := 0
	var reopened := false
	var min_smile := 1.0
	var max_smile := 0.0
	# Covers the longest initial blink delay plus reopening, independent of RNG.
	for i in 255:
		await physics_frame
		var blink := face.get_blend_shape_value(lead._blink)
		peak_blink = maxf(peak_blink, blink)
		if blink > 0.5:
			closed_ticks += 1
		elif peak_blink > 0.95 and blink < 0.01:
			reopened = true
			break
		var smile := face.get_blend_shape_value(lead._smile)
		min_smile = minf(min_smile, smile)
		max_smile = maxf(max_smile, smile)
	_check(reopened and closed_ticks < 15, "Idle blink should close briefly and reopen")
	_check(max_smile - min_smile > 0.05 and max_smile < 0.4, "Idle smile should vary subtly")


func _sample_expression(lead: HRLead, shape: int, ticks: int) -> Vector2:
	var peak := Vector2.ZERO
	for i in ticks:
		await physics_frame
		peak.x = maxf(peak.x, lead._face.get_blend_shape_value(lead._blink))
		peak.y = maxf(peak.y, lead._face.get_blend_shape_value(shape))
	return peak


func _check_actions(office: MainOffice) -> void:
	var lead := office._lead
	var player := lead._player
	var left := lead.find_child("Elbow_L", true, false) as Node3D
	var right := lead.find_child("Elbow_R", true, false) as Node3D
	var mug := lead.find_child("Mug", true, false) as Node3D
	if not (player and left and right and mug and player.has_animation("Wake") and player.has_animation("Coffee")):
		_check(false, "Expected Wake, Coffee, elbows and mug on HR lead")
		return
	var face := lead._face
	if not face:
		return
	var yawn := face.find_blend_shape_by_name(&"Yawn")
	var sip := face.find_blend_shape_by_name(&"Sip")
	if yawn < 0 or sip < 0:
		_check(false, "Missing Yawn or Sip shape")
		return

	_key(KEY_Z, true)
	var idle_time := lead._time
	var wake_peak := await _sample_expression(lead, yawn, 120)
	_check(wake_peak.x > 0.5 and wake_peak.y > 0.5, "Wake should close the eyes and yawn; got %s" % wake_peak)
	_check(office._camera.get_active_preset() == "walk" and player.current_animation == "Wake", "Z should wake up in follow view")
	_check(lead._time == idle_time and left.rotation.length() > 0.5 and right.rotation.length() > 0.5, "Wake should own the rig")
	_key(KEY_Z, true, true)
	_key(KEY_Z, false)
	_check(player.current_animation_position > 1.8, "Held key restarted the clip")
	_tap(KEY_C)
	_check(face.get_blend_shape_value(yawn) < 0.01, "Coffee should clear the yawn")
	var coffee_peak := await _sample_expression(lead, sip, 120)
	_check(coffee_peak.y > 0.4, "Coffee should purse the lips; got %f" % coffee_peak.y)
	_check(player.current_animation == "Coffee" and mug.scale.x > 0.95 and right.rotation.length() > 1.0, "C should raise the mug")
	_check(left.rotation.is_zero_approx() and lead._arm_l.rotation.is_zero_approx(), "Coffee retained the stretch")
	_tap(KEY_Z)
	_check(mug.scale.x < 0.002 and mug.rotation.is_zero_approx(), "Interrupting the sip should stow the mug")
	_check(face.get_blend_shape_value(sip) < 0.01, "Interrupting coffee should release the lips")
	await _wait(100)
	_key(KEY_W, true)
	await _wait(8)
	_key(KEY_W, false)
	_check(not player.is_playing() and left.rotation.is_zero_approx() and right.rotation.is_zero_approx(), "Walking should release both elbows")
	_check(lead._blend > 0.5 and absf(lead._arm_l.rotation.z) < 0.01, "Procedural walk should resume cleanly")
	_check(face.get_blend_shape_value(yawn) < 0.01 and face.get_blend_shape_value(lead._smile) > 0.01, "Walking should release the yawn and resume smiling")
	_tap(KEY_C)
	await _wait(65)
	_tap(KEY_4)
	_check(not player.is_playing() and mug.scale.x < 0.002 and right.rotation.is_zero_approx(), "Preset should interrupt coffee")
	_tap(KEY_C)
	await _wait(30)
	_check(office._camera.get_active_preset() == "walk" and player.is_playing(), "C should leave the hub for HR Walk")
	idle_time = lead._time
	var finish_peak := await _sample_expression(lead, sip, ceili(player.current_animation_length * 60))
	_check(maxf(coffee_peak.x, finish_peak.x) > 0.5 and face.get_blend_shape_value(sip) < 0.01, "Coffee should blink and release the sip")
	_check(not player.is_playing() and lead._time > idle_time, "Natural completion should resume idle")
	_check(mug.scale.x < 0.002 and right.rotation.is_zero_approx(), "Natural completion should leave a neutral rig")
	_tap(KEY_Z)
	var release_peak := await _sample_expression(lead, lead._smile, ceili(player.current_animation_length * 60) + 8)
	_check(release_peak.y > 0.5, "The stretch should finish with a smile stronger than idle")
	_check(not player.is_playing() and left.rotation.is_zero_approx() and right.rotation.is_zero_approx(), "Wake should finish with both elbows relaxed")
	_check(face.get_blend_shape_value(yawn) < 0.01 and face.get_blend_shape_value(lead._blink) < 0.01, "Wake should end with eyes open and mouth relaxed")


func _run() -> void:
	var office := preload("res://scenes/main_office.tscn").instantiate() as MainOffice
	var bridge := office.get_node("BridgeClient") as BridgeClient
	bridge.prefer_http = false
	root.add_child(office)
	bridge.set_process(false)
	var camera := office._camera
	var lead := office._lead
	var hud := office._hud
	await _wait(2)
	_check(office._loaded_glbs == 9 and office._mapped_screens == 7 and office._bound_avatars == 3, "Expected all models, screens and seated agents")
	_check(lead._model != null, "All HR lead pivots should be bound")
	_check(lead.visible and camera.get_active_preset() == "overview", "Start in overview")
	_check(lead.position.is_equal_approx(Vector3(1.35, 0, 1.35)), "Unexpected spawn")
	_check(camera.is_position_in_frustum(lead.position) and camera.is_position_in_frustum(lead.position + Vector3.UP * 1.76), "Overview should frame the full HR lead")
	_check(not hud._prompt.visible, "Prompt shown outside range")
	await _check_idle_face(lead)
	_tap(KEY_5)
	_check(camera.get_active_preset() == "walk", "5 must enter HR Walk")
	_tap(KEY_4)
	_check(not lead.visible and camera.get_active_preset() == "hub", "Hub should be unobstructed")
	_key(KEY_W, true)
	_key(KEY_A, true)
	await _wait(14)
	_check(camera.get_active_preset() == "walk" and lead.visible, "WASD must start following from hub")
	if lead._model:
		_check(lead._arm_l.rotation.x * lead._leg_l.rotation.x < 0, "Arm should counter-swing")
		_check(lead._shin_l.rotation.x + lead._shin_r.rotation.x > 0, "Swing knee should bend")
	await _wait(51)
	_key(KEY_A, false)
	await _wait(30)
	_key(KEY_W, false)
	_check(absf(lead.position.x) < 0.1 and absf(lead.position.z + 0.23) < 0.05, "Should stop at Codex chair")
	_check(hud._prompt.visible and hud._prompt_title.text.contains("Codex"), "Missing nearby agent prompt")
	bridge._apply_payload({"codex": {"current_task": "Check the build", "status": "thinking"}}, "file")
	_check(hud._prompt_task.text == "Check the build" and hud._prompt_status.text == "THINKING", "Prompt should update from bridge")
	var stopped := lead.position
	_tap(KEY_C)
	await _wait(60)
	_tap(KEY_E)
	_check(lead._player != null and not lead._player.is_playing(), "Inspecting should interrupt coffee")
	_check(camera.get_active_preset() == "codex" and not lead.visible, "Inspect Codex preset")
	_check(hud._inspector_panel.visible and hud._insp_task_input.text == "Check the build", "Inspect live task")
	hud._insp_task_input.grab_focus()
	_key(KEY_W, true)
	_tap(KEY_E)
	_tap(KEY_5)
	_tap(KEY_H)
	_tap(KEY_Z)
	_tap(KEY_C)
	await _wait(4)
	_key(KEY_W, false)
	_check(camera.get_active_preset() == "codex" and hud._hud_root.visible, "Shortcuts fired during task editing")
	hud._insp_task_input.release_focus()
	_tap(KEY_ESCAPE)
	await _wait(40)
	_check(camera.get_active_preset() == "walk" and not hud._inspector_panel.visible, "Escape must resume walking")
	_check(lead.position.is_equal_approx(stopped) and lead.visible, "Visit changed player position")
	_check(absf(camera.position.distance_to(stopped + OfficeCamera.FOLLOW_OFFSET) - 3.15) < 0.04, "Follow camera should settle at 3.15 m")

	for id in ["antigravity", "claude"]:
		var station := office._scene_root.get_node("Station_" + id.capitalize()) as Node3D
		lead.position = station.to_global(Vector3(0, 0, 1.8))
		await _wait(2)
		_tap(KEY_E)
		_check(camera.get_active_preset() == id and hud._selected_agent == id, "Wrong station: " + id)
		_check(hud._insp_task_input.text == bridge.get_agent(id).current_task, "Wrong task: " + id)
		_tap(KEY_E if id == "antigravity" else KEY_5)
		_check(camera.get_active_preset() == "walk" and not hud._inspector_panel.visible, "Return from " + id)

	# A straight approach to a slanted tabletop should slide along its back edge.
	var desk := office._scene_root.get_node("Station_Claude") as Node3D
	lead.position = desk.to_global(Vector3(0, 0, -1.0))
	_key(KEY_DOWN, true)
	await _wait(35)
	_key(KEY_DOWN, false)
	var local := desk.to_local(lead.position)
	_check(local.z < -0.71 and local.x > 0.2, "Rotated desk should block and slide")

	lead.position = Vector3(4, 0, 1.65)
	_key(KEY_D, true)
	await _wait(24)
	_key(KEY_D, false)
	_check(absf(lead.position.x - 4.36) < 0.03, "Walked through the side table")

	lead.position = Vector3(0, 0, 4.5)
	_key(KEY_S, true)
	await _wait(20)
	_key(KEY_S, false)
	_check(lead.position.z > 4.6 and lead.position.z < 4.7, "Walked off the floor")
	_tap(KEY_0)
	stopped = lead.position
	_key(KEY_LEFT, true)
	await _wait(8)
	_key(KEY_LEFT, false)
	_check(camera.get_active_preset() == "custom" and lead.position == stopped, "Arrows outside walk should only pan")
	hud._preset_buttons["walk"].pressed.emit()
	_check(camera.get_active_preset() == "walk", "Dock should start HR Walk")
	lead.position = Vector3(0, 0, 2)
	_mouse(MOUSE_BUTTON_RIGHT, true)
	var drag := InputEventMouseMotion.new()
	drag.relative = Vector2(-PI * 0.5 / camera.orbit_sensitivity, 0)
	drag.position = Vector2(720, 420)
	root.push_input(drag, true)
	_mouse(MOUSE_BUTTON_RIGHT, false)
	_mouse(MOUSE_BUTTON_WHEEL_UP, true)
	_mouse(MOUSE_BUTTON_WHEEL_UP, false)
	await _wait(60)
	_check(camera.get_active_preset() == "walk" and camera._curr_distance < 3.0, "Orbit and zoom must retain follow")
	_key(KEY_UP, true)
	await _wait(20)
	_key(KEY_UP, false)
	_check(lead.position.x < -0.5 and absf(lead.position.z - 2) < 0.01, "Forward should follow the camera's rotated heading: %s at yaw %f" % [lead.position, camera._curr_yaw])
	_tap(KEY_I)
	hud._insp_task_input.grab_focus()
	stopped = lead.position
	_key(KEY_D, true)
	await _wait(6)
	_key(KEY_D, false)
	_check(lead.position == stopped, "Editing while following should block movement")
	hud._insp_task_input.release_focus()
	lead.position = Vector3(4, 0, 3)
	await _wait(50)
	var wall := office._scene_root.find_child("GlassPane_Right", true, false) as MeshInstance3D
	_check(wall != null and (camera.cull_mask & wall.layers) == 0, "Side wall should cut away behind the player")
	_tap(KEY_0)
	await _wait(2)
	_check(wall != null and (camera.cull_mask & wall.layers) != 0, "Overview should restore the glass wall")
	await _check_actions(office)
	print("HR walk test: %d failure(s)" % _failures)
	quit(1 if _failures else 0)
