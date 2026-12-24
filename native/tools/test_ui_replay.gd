extends SceneTree
## Headless verification for Milestone M3 UI, Mission Menus, Coaching Banner, Replay Bar & Debrief Card:
##   godot --headless -s tools/test_ui_replay.gd

const UIC := preload("res://scripts/ui.gd")
const SimC := preload("res://scripts/sim.gd")
const RecC := preload("res://scripts/flight_recorder.gd")
const CatC := preload("res://scripts/catalog.gd")

class MockMain extends Node3D:
	var sim: Sim
	var pending_mission_id := ""
	var settings := {sens = 1.0, tod = 13.5, cyc = 1.0, wind = 0.0, sas = false, quality = 1, fps_cap = 60, lesson = "start"}
	var TOD := {h = 13.5, speed = 1.0}
	var _last_tod := -1.0
	var wind_spd := 0.0
	var cam_mode := 0
	var paused := false
	var hover := ""
	var CTRL := {}
	var replay_active := false
	var replay_playing := false
	var replay_speed := 1.0
	var replay_cam_mode := 0
	var recorder: FlightRecorder

	var switched_air := ""
	var switched_run := false
	var started_mission := ""
	var aborted_count := 0
	var released_cargo := 0
	var entered_replay := 0
	var exited_replay := 0
	var scrub_calls := 0
	var last_scrub := -1.0
	var speed_set := -1.0
	var cam_set := -1
	var ribbon_toggles := 0
	var lesson_set := ""
	var reset_count := 0

	func switch_aircraft(a: String, run := false) -> void:
		switched_air = a
		switched_run = run

	func apply_quality(q: int) -> void:
		settings.quality = q

	func apply_fps_cap(c: int) -> void:
		settings.fps_cap = c

	func preview_aircraft(_a: String) -> void:
		pass

	func start_mission(mid: String) -> void:
		started_mission = mid

	func abort_mission() -> void:
		aborted_count += 1

	func release_cargo() -> void:
		released_cargo += 1

	func enter_replay(_start_at := -1.0) -> void:
		entered_replay += 1

	func exit_replay() -> void:
		exited_replay += 1

	func set_replay_playing(p: bool) -> void:
		replay_playing = p

	func set_replay_speed(s: float) -> void:
		speed_set = s
		replay_speed = s

	func scrub_replay(t: float) -> void:
		scrub_calls += 1
		last_scrub = t

	func set_replay_cam(m: int) -> void:
		cam_set = m
		replay_cam_mode = m

	func toggle_ribbon() -> void:
		ribbon_toggles += 1

	func set_lesson(k: String) -> void:
		lesson_set = k

	func reset() -> void:
		reset_count += 1

	func quick() -> void:
		if sim:
			sim.quick()

var fails := 0

func _check(cond: bool, msg: String) -> void:
	if not cond:
		print("  FAIL: ", msg)
		fails += 1

func _find_button(node: Node, label_text: String) -> Button:
	if node is Button and (node as Button).text == label_text:
		return node as Button
	for ch in node.get_children():
		var found := _find_button(ch, label_text)
		if found != null:
			return found
	return null

func _init() -> void:
	call_deferred("_run_tests")

func _run_tests() -> void:
	# 1. text.json missions schema
	var txt := CatC.text()
	_check(txt is Dictionary and txt.has("missions"), "data/text.json has 'missions' key")
	var mdict: Dictionary = txt.get("missions", {})
	for k in ["free", "pad_hop", "hems_cargo", "drill_engine", "drill_tail", "drill_vrs"]:
		_check(mdict.has(k) and mdict[k] is Dictionary and str(mdict[k].get("brief", "")) != "", "text.json missions.%s has brief" % k)

	# 2. Hangar screen mission selector & launch preservation
	var mock := MockMain.new()
	mock.sim = SimC.new("r44")
	mock.recorder = RecC.new()
	get_root().add_child(mock)

	var ui := UIC.new()
	ui.main = mock
	get_root().add_child(ui)
	ui.show_start("r44")

	_check(ui.start_mission_opt != null, "start_mission_opt created")
	_check(ui.start_mission_opt.item_count == 6, "hangar mission menu exposes 6 options")
	_check(ui.start_mission_opt.get_item_text(0) == "Free Flight / Checklists", "option 0 is Free Flight / Checklists")
	_check(ui.start_mission_opt.get_item_text(1) == "Precision Pad Hopping", "option 1 is Precision Pad Hopping")
	_check(ui.start_mission_opt.get_item_text(2) == "HEMS / Cargo Transport", "option 2 is HEMS / Cargo Transport")
	_check(ui.start_mission_opt.get_item_text(3) == "Drill: Engine Failure / Autorotation", "option 3 is Drill: Engine Failure / Autorotation")
	_check(ui.start_mission_opt.get_item_text(4) == "Drill: Tail-Rotor Failure", "option 4 is Drill: Tail-Rotor Failure")
	_check(ui.start_mission_opt.get_item_text(5) == "Drill: VRS Recovery", "option 5 is Drill: VRS Recovery")

	# Set Cold & Dark, then choose Free Flight -> preserves Cold & Dark
	ui.start_state_opt.selected = 1
	ui.start_state_opt.item_selected.emit(1)
	_check(ui.start_running == false, "Cold & Dark sets start_running=false")
	ui.start_mission_opt.selected = 0
	ui.start_mission_opt.item_selected.emit(0)
	_check(mock.pending_mission_id == "", "Free Flight clears pending_mission_id")
	_check(ui.start_running == false and ui.start_state_opt.selected == 1, "Free Flight preserves Cold & Dark choice")

	# Choose Precision Pad Hopping -> sets pending_mission_id and defaults Start state to Running
	ui.start_mission_opt.selected = 1
	ui.start_mission_opt.item_selected.emit(1)
	_check(mock.pending_mission_id == "pad_hop", "Selecting pad_hop sets main.pending_mission_id")
	_check(ui.start_running == true and ui.start_state_opt.selected == 0, "Selecting mission defaults Start state to Running")
	_check(ui.start_mission_brief != null and "Airfield" in ui.start_mission_brief.text, "Hangar brief updates for pad_hop")

	# Choose Drill: VRS Recovery & Launch
	ui.start_mission_opt.selected = 5
	ui.start_mission_opt.item_selected.emit(5)
	var launch_btn := _find_button(ui.start_box, "LAUNCH FLIGHT")
	_check(launch_btn != null, "LAUNCH FLIGHT button present")
	if launch_btn != null:
		launch_btn.pressed.emit()
	_check(mock.switched_air == "r44" and mock.switched_run == true, "Launch invokes switch_aircraft('r44', true)")
	_check(mock.pending_mission_id == "drill_vrs", "pending_mission_id preserved on Launch")

	# 3. In-game HUD, drawer, mission banner & coaching
	ui.queue_free()
	ui = UIC.new()
	ui.main = mock
	get_root().add_child(ui)
	mock.sim.quick()
	ui.build_game("r44")

	_check(ui.mission_opt != null and ui.mission_opt.item_count == 6, "drawer mission_opt has 6 options")
	_check(ui.mission_box != null, "drawer mission_box created")
	_check(ui.mission_banner != null and not ui.mission_banner.visible, "mission_banner hidden initially")
	_check(ui.replay_bar != null and not ui.replay_bar.visible, "replay_bar hidden initially")
	_check(ui.debrief_card != null and not ui.debrief_card.visible, "debrief_card hidden initially")
	_check(ui.tbar != null, "throttle bar tbar created")

	ui.sync_mission_ui("hems_cargo")
	_check(ui.mission_opt.selected == 2, "sync_mission_ui selects hems_cargo")
	ui.mission_start_btn.pressed.emit()
	_check(mock.started_mission == "hems_cargo", "Start / Restart button calls start_mission('hems_cargo')")
	ui.mission_abort_btn.pressed.emit()
	_check(mock.aborted_count == 1, "Abort button calls abort_mission()")

	ui.update_mission_hud({
		active = true, id = "drill_vrs", title = "Drill: VRS Recovery", category = "EMERGENCY",
		phase_text = "RECOVERING", coaching = "FORWARD CYCLIC — FLY OUT OF DOWNWASH",
		severity = "RED", dist_m = 420.0, brg_deg = 85.0, leg_idx = 0, leg_count = 0, cargo_state = ""
	})
	_check(ui.mission_banner.visible, "mission_banner visible when active")
	_check("Drill: VRS Recovery" in ui.mission_banner_l.text, "banner shows mission title")
	_check("420 m" in ui.mission_banner_l.text and "085" in ui.mission_banner_l.text, "banner shows distance & bearing")
	_check("#ff3b30" in ui.mission_banner_l.text, "banner colors RED coaching cue")

	ui.update_mission_hud({
		active = true, id = "hems_cargo", title = "HEMS / Cargo Transport", category = "TRANSPORT",
		phase_text = "APPROACH PICKUP", coaching = "Hover over Airfield staging",
		severity = "INFO", dist_m = 42.0, brg_deg = 55.0, leg_idx = 0, leg_count = 0, cargo_state = "WAITING_PICKUP"
	})
	_check(ui.release_cargo_btn.disabled, "Release Cargo disabled during WAITING_PICKUP even when id == hems_cargo")

	ui.update_mission_hud({
		active = true, id = "hems_cargo", title = "HEMS / Cargo Transport", category = "TRANSPORT",
		phase_text = "EN ROUTE TO TOWN", coaching = "Slung load stable",
		severity = "GREEN", dist_m = 1250.0, brg_deg = 112.0, leg_idx = 0, leg_count = 0, cargo_state = "CARRYING"
	})
	_check("1.25 km" in ui.mission_banner_l.text and "#4cd97b" in ui.mission_banner_l.text, "banner shows km dist & GREEN cue")
	_check(not ui.release_cargo_btn.disabled, "Release Cargo enabled while CARRYING")
	ui.release_cargo_btn.pressed.emit()
	_check(mock.released_cargo == 1, "Release Cargo button triggers release_cargo()")

	ui.update_mission_hud({
		active = true, id = "hems_cargo", title = "HEMS / Cargo Transport", category = "TRANSPORT",
		phase_text = "DELIVERED", coaching = "Cargo delivered",
		severity = "GREEN", dist_m = 5.0, brg_deg = 0.0, leg_idx = 0, leg_count = 0, cargo_state = "DELIVERED"
	})
	_check(ui.release_cargo_btn.disabled, "Release Cargo disabled when DELIVERED even when id == hems_cargo")

	ui.update_mission_hud({active = false})
	_check(not ui.mission_banner.visible, "mission_banner hides when mission inactive")

	# 4. HUD camera branching (live vs replay)
	mock.replay_active = false
	for cm in [0, 1, 2]:
		mock.cam_mode = cm
		ui.hud(mock)
		var exp_live: String = ["CAM COCKPIT", "CAM CHASE", "CAM ORBIT"][cm]
		_check(exp_live in ui.hud_l.text, "live hud displays %s" % exp_live)

	mock.replay_active = true
	for rcm in [0, 1, 2, 3]:
		mock.replay_cam_mode = rcm
		ui.hud(mock)
		var exp_rep: String = ["CAM COCKPIT", "CAM CHASE", "CAM TOWER", "CAM FLY-BY"][rcm]
		_check(exp_rep in ui.hud_l.text, "replay hud displays %s" % exp_rep)

	# 5. Replay bar, scrub recursion guard, speed/cam buttons & control bars animation
	mock.sim.C.cx = 0.5
	mock.sim.C.cy = -0.5
	mock.sim.C.coll = 0.8
	mock.sim.C.ped = -0.5
	mock.sim.S.twist = 0.75
	mock.sim.S.thr = 0.75
	mock.recorder.record_immediate(mock.sim)
	mock.sim.C.cx = 0.5; mock.sim.C.cy = -0.5; mock.sim.C.coll = 0.8; mock.sim.C.ped = -0.5; mock.sim.S.thr = 0.75
	mock.recorder.record_step(0.1, mock.sim)
	var fr := mock.recorder.sample_at_time(mock.recorder.end_time())
	mock.sim.apply_replay_frame(fr)

	ui.set_replay_mode(true)
	_check(ui.replay_bar.visible, "set_replay_mode(true) shows replay_bar")
	ui.update_replay_ui(12.5, 0.0, 45.0, true, 0.5, 2)
	_check(mock.scrub_calls == 0, "update_replay_ui programmatic slider set does NOT trigger scrub_replay")
	_check(ui.replay_play_btn.text == "Pause", "replay play button shows Pause when playing")
	_check(ui.replay_time_l.text == "00:12.5 / 00:45.0", "replay timestamp formatted mm:ss.d / mm:ss.d (got '%s')" % ui.replay_time_l.text)

	# Verify 4 control bars (cyclic dot, collective, pedals, throttle) reflect replayed inputs
	_check(absf(ui.sdot.position.x - 64.0) < 1.0 and absf(ui.sdot.position.y - 55.0) < 1.0, "sdot reflects replayed cyclic X/Y")
	_check(absf(ui.cbar.size.y - 56.0) < 1.0, "cbar reflects replayed collective")
	_check(absf(ui.pmark.position.x - 33.0) < 1.0, "pmark reflects replayed pedals")
	_check(absf(ui.tbar.size.y - 52.5) < 1.0, "tbar reflects replayed throttle")

	# User scrub & replay buttons
	ui.replay_slider.value = 20.0
	_check(mock.scrub_calls == 1 and absf(mock.last_scrub - 20.0) < 0.2, "user slider change invokes scrub_replay")
	var b025 := _find_button(ui.replay_bar, "0.25x")
	_check(b025 != null, "0.25x button present")
	if b025 != null: b025.pressed.emit()
	_check(absf(mock.speed_set - 0.25) < 0.01, "0.25x button sets replay speed 0.25")
	var btower := _find_button(ui.replay_bar, "Tower")
	_check(btower != null, "Tower button present")
	if btower != null: btower.pressed.emit()
	_check(mock.cam_set == 2, "Tower button sets replay cam 2")
	var bfly := _find_button(ui.replay_bar, "Fly-By")
	_check(bfly != null, "Fly-By button present")
	if bfly != null: bfly.pressed.emit()
	_check(mock.cam_set == 3, "Fly-By button sets replay cam 3")
	ui.replay_ribbon_btn.pressed.emit()
	_check(mock.ribbon_toggles == 1, "3D Path button invokes toggle_ribbon")
	ui.replay_exit_btn.pressed.emit()
	_check(mock.exited_replay == 1, "Exit Replay button invokes exit_replay")

	ui.set_replay_mode(false)
	_check(not ui.replay_bar.visible, "set_replay_mode(false) hides replay_bar")

	# 6. Landing Debrief Card
	ui.show_debrief_card({
		touchdown_vs_mps = 1.25,
		pad_offset_m = 3.4,
		pad_name = "Town Clearing",
		rpm_min_pct = 96.2,
		rpm_max_pct = 102.4,
		bank_deg = 1.8,
		pitch_deg = -2.3,
		mission_summary = {
			id = "pad_hop",
			title = "Precision Pad Hopping",
			score = 91.0,
			grade = "S",
			legs = [
				{pad_name = "Airfield Helipad", pad_offset_m = 2.1, touchdown_vs_mps = 0.85, score = 94.0},
				{pad_name = "Town Clearing", pad_offset_m = 3.4, touchdown_vs_mps = 1.25, score = 88.0},
			]
		}
	})
	_check(ui.debrief_card.visible, "show_debrief_card displays debrief_card")
	var dt := ui.debrief_body.text
	_check("1.25 m/s" in dt and "246 ft/min" in dt, "debrief shows touchdown VS in m/s and ft/min")
	_check("3.4 m" in dt and "Town Clearing" in dt, "debrief shows pad offset and pad name")
	_check("96.2%" in dt and "102.4%" in dt, "debrief shows rotor RPM min/max")
	_check("+1.8 deg" in dt and "-2.3 deg" in dt, "debrief shows contact bank/pitch")
	_check("91" in dt and "Precision Pad Hopping" in dt and "Airfield Helipad" in dt, "debrief shows mission score, grade, and per-leg breakdown")

	# Entering replay hides debrief card
	ui.set_replay_mode(true)
	_check(not ui.debrief_card.visible, "entering replay hides debrief_card")
	ui.set_replay_mode(false)
	ui.show_debrief_card({touchdown_vs_mps = 0.5, pad_offset_m = 1.0, pad_name = "Airfield", rpm_min_pct = 100.0, rpm_max_pct = 102.0, bank_deg = 0.0, pitch_deg = 0.0, mission_summary = {}})
	ui.hide_debrief_card()
	_check(not ui.debrief_card.visible, "hide_debrief_card hides debrief_card")

	# Drawer Watch Last Replay & 3D Path Ribbon buttons
	ui.watch_replay_btn.pressed.emit()
	_check(mock.entered_replay == 1, "drawer Watch Last Replay invokes enter_replay")
	ui.ribbon_btn.pressed.emit()
	_check(mock.ribbon_toggles == 2, "drawer 3D Path Ribbon invokes toggle_ribbon")

	# 7. Integrated boot-to-hangar-to-mission-to-debrief-to-replay check using Main
	ui.queue_free()
	mock.queue_free()
	await process_frame
	if ResourceLoader.exists("res://scripts/mission_manager.gd") and ResourceLoader.exists("res://main.tscn"):
		var main_scene := load("res://main.tscn") as PackedScene
		_check(main_scene != null, "main.tscn loads cleanly")
		if main_scene != null:
			var main_node := main_scene.instantiate()
			get_root().add_child(main_node)
			await process_frame
			_check(main_node.ui != null and main_node.ui.start_mission_opt != null, "Main boots to Hangar with start_mission_opt")
			# Select Drill: Engine Failure (index 3) and click LAUNCH FLIGHT
			main_node.ui.start_mission_opt.selected = 3
			main_node.ui.start_mission_opt.item_selected.emit(3)
			_check(main_node.pending_mission_id == "drill_engine", "Main.pending_mission_id set from Hangar menu")
			var lbtn := _find_button(main_node.ui.start_box, "LAUNCH FLIGHT")
			_check(lbtn != null, "Main Hangar LAUNCH FLIGHT button found")
			if lbtn != null:
				lbtn.pressed.emit()
			await process_frame
			_check(main_node.started and main_node.mission_mgr != null and main_node.mission_mgr.active, "Launch starts mission_mgr active")
			_check(main_node.mission_mgr.current_id == "drill_engine", "Launch starts selected mission drill_engine")
			_check(main_node.ui.mission_banner != null and main_node.ui.mission_banner.visible, "Main mission_banner visible after launch")
			# Step several frames so recorder captures > 2 samples
			for _i in 6:
				main_node._process(1.0 / 30.0)
			_check(main_node.recorder != null and main_node.recorder.size() >= 2, "Main recorder captures samples during flight")
			# Trigger debrief and enter replay
			main_node._trigger_touchdown_debrief({}, true)
			_check(main_node.ui.debrief_card.visible, "Main touchdown triggers debrief_card")
			var wr_btn := _find_button(main_node.ui.debrief_card, "Watch Replay")
			_check(wr_btn != null, "Debrief Watch Replay button present")
			if wr_btn != null:
				wr_btn.pressed.emit()
			_check(main_node.replay_active and main_node.ui.replay_bar.visible, "Watch Replay enters replay mode & shows replay_bar")
			_check(not main_node.ui.debrief_card.visible, "Watch Replay hides debrief_card")
			for rcm in [0, 1, 2, 3]:
				main_node.set_replay_cam(rcm)
				main_node._process(1.0 / 60.0)
			_check("CAM FLY-BY" in main_node.ui.hud_l.text, "Main replay updates HUD to CAM FLY-BY")
			main_node.toggle_ribbon()
			main_node.exit_replay()
			_check(not main_node.replay_active and not main_node.ui.replay_bar.visible, "exit_replay restores live state & hides replay_bar")
			main_node.switch_aircraft("")
			await process_frame
			_check(not main_node.started and main_node.ui.start_mission_opt != null, "switch_aircraft('') returns cleanly to Hangar")
			main_node.queue_free()
			await process_frame

	print("test_ui_replay.gd complete. FAILS: ", fails)
	quit(fails)
