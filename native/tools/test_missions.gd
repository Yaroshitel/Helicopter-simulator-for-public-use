extends SceneTree
## Headless verification of M2: MissionManager (all 5 missions/drills), MissionVisuals,
## FlightRibbon, and Main replay mode / 4 cameras / debrief / aircraft-switch cleanup.

var fails := 0
var _ran := false

func chk(cond: bool, msg: String) -> void:
	if cond:
		print("  OK  ", msg)
	else:
		printerr("  FAIL ", msg)
		fails += 1

func _step_sim_and_mission(sim: Sim, mm: MissionManager, secs: float, cb := Callable()) -> void:
	var dt := 1.0 / 60.0
	var n := int(round(secs / dt))
	for i in n:
		if cb.is_valid():
			cb.call(dt, float(i) * dt)
		for _s in 4:
			sim.step(dt / 4.0)
		mm.step(dt, sim)

func _test_catalog_and_hover_trim() -> void:
	print("\n=== Mission Catalog, Pads & 10-Aircraft Hover Trim ===")
	var list := MissionManager.get_missions()
	chk(list.size() == 5, "Exposes all 5 missions/drills (got %d)" % list.size())
	var ids := []
	for m in list:
		ids.append(m.id)
	for req in ["pad_hop", "hems_cargo", "drill_engine", "drill_tail", "drill_vrs"]:
		chk(req in ids, "Mission catalog contains '%s'" % req)

	chk((MissionManager.PADS["airfield"].pos as Vector3).is_equal_approx(Vector3(0.0, 0.0, 0.0)), "Airfield pad coordinate matches")
	chk((MissionManager.PADS["town"].pos as Vector3).is_equal_approx(Vector3(750.0, 0.0, -240.0)), "Town Clearing coordinate matches")
	chk((MissionManager.PADS["plant"].pos as Vector3).is_equal_approx(Vector3(990.0, 0.0, 620.0)), "Ferro-Alloy Plant coordinate matches")
	chk((MissionManager.PADS["church"].pos as Vector3).is_equal_approx(Vector3(-1340.0, 66.85, -485.0)), "Hilltop Church coordinate matches")
	chk((MissionManager.PADS["airfield_cargo"].pos as Vector3).is_equal_approx(Vector3(34.0, 0.0, -24.0)), "Airfield Cargo Staging coordinate matches")

	var np := MissionManager.nearest_pad(Vector3(760.0, 10.0, -230.0))
	chk(np.id == "town" and absf(float(np.dist_m) - sqrt(200.0)) < 0.05, "nearest_pad resolves Town Clearing accurately")

	var all_trim_ok := true
	for aid in AircraftDB.all_ids():
		var s := Sim.new(aid)
		s.quick()
		var hc := MissionManager._hover_coll(s)
		if not is_finite(hc) or hc < 0.15 or hc > 0.90:
			all_trim_ok = false
			printerr("    Bad hover trim for %s: %.3f" % [aid, hc])
	chk(all_trim_ok, "Analytical _hover_coll produces valid trim across all 10 aircraft")

	# Clean start on all 5 missions
	var mm := MissionManager.new()
	for mid in ["pad_hop", "hems_cargo", "drill_engine", "drill_tail", "drill_vrs"]:
		var s := Sim.new("r44")
		var ok := mm.start(mid, s)
		var st := mm.get_state()
		chk(ok and mm.active and st.id == mid, "Mission '%s' starts cleanly" % mid)
		mm.abort(s)
	mm.free()

func _test_pad_hop() -> void:
	print("\n=== Precision Pad Hopping (4 Legs + Grading) ===")
	var mm := MissionManager.new()
	var sim := Sim.new("r44")
	var legs_done: Array = []
	var completed_summary: Dictionary = {}
	mm.leg_completed.connect(func(idx, res): legs_done.append({idx = idx, res = res}))
	mm.mission_completed.connect(func(sum): completed_summary.merge(sum, true))

	chk(mm.start("pad_hop", sim), "pad_hop started")
	chk(sim.agl > 20.0 and sim.v.x > 10.0 and sim.v.y < 0.0, "pad_hop spawns on trimmed 3-deg approach to Airfield")

	var route := ["airfield", "town", "plant", "church"]
	for i in route.size():
		var pad: Dictionary = MissionManager.PADS[route[i]]
		var ppos: Vector3 = pad.pos
		var gh := U.ground_h(ppos.x, ppos.z)
		if i > 0:
			# Lift off for next leg (> 1.5 m AGL)
			sim.p = Vector3(sim.p.x, U.ground_h(sim.p.x, sim.p.z) + 15.0, sim.p.z)
			sim.v = Vector3.ZERO
			sim.touch = false
			sim.C.coll = MissionManager._hover_coll(sim)
			_step_sim_and_mission(sim, mm, 0.25)
		# Place on final short approach over target pad and descend smoothly to contact
		sim.p = Vector3(ppos.x + 2.0, gh + float(sim.PHY.agl0) + 1.0, ppos.z - 1.5)
		sim.q = Quaternion.IDENTITY
		sim.v = Vector3(0.0, -0.8, 0.0)
		sim.w = Vector3.ZERO
		var hov_c := MissionManager._hover_coll(sim)
		sim.C.coll = hov_c * 0.65
		sim.C.cx = 0.0; sim.C.cy = 0.0; sim.C.tx = 0.0; sim.C.ty = 0.0; sim.C.ped = 0.0
		_step_sim_and_mission(sim, mm, 2.5, func(_dt, _t):
			sim.C.coll = 0.08 if sim.touch else hov_c * 0.62
		)
		chk(legs_done.size() == i + 1, "Leg %d (%s) completed" % [i + 1, route[i]])

	chk(not mm.active and mm.finished and not mm.failed, "pad_hop finished cleanly after 4 legs")
	chk(not completed_summary.is_empty() and completed_summary.legs.size() == 4, "pad_hop summary contains all 4 leg results")
	chk(is_finite(float(completed_summary.score)) and float(completed_summary.score) > 50.0 and completed_summary.grade in ["S", "A", "B", "C", "D"],
		"pad_hop produced valid score (%.1f) and grade (%s)" % [float(completed_summary.get("score", 0.0)), str(completed_summary.get("grade", ""))])
	mm.free()

func _test_hems_cargo() -> void:
	print("\n=== HEMS / Cargo Transport (Weight + Slung Load + Delivery) ===")
	var mm := MissionManager.new()
	var mv := MissionVisuals.new()
	var sim := Sim.new("h135")
	var completed_summary: Dictionary = {}
	mm.mission_completed.connect(func(sum): completed_summary.merge(sum, true))

	chk(mm.start("hems_cargo", sim), "hems_cargo started")
	chk(mm.cargo_state == "WAITING_PICKUP", "Initial cargo_state is WAITING_PICKUP")
	mv.sync(sim, mm.get_state())

	# Hover over Airfield Cargo Staging (34, 0, -24) within 4.5 m XZ, AGL <= 5.5 m, h_spd < 2.2
	var pickup_pos: Vector3 = MissionManager.PADS["airfield_cargo"].pos
	var p_gh := U.ground_h(pickup_pos.x, pickup_pos.z)
	sim.p = Vector3(pickup_pos.x + 1.0, p_gh + float(sim.PHY.agl0) + 3.2, pickup_pos.z - 0.5)
	sim.q = Quaternion.IDENTITY
	sim.v = Vector3.ZERO
	sim.w = Vector3.ZERO
	sim.S.sas = true
	sim.C.coll = MissionManager._hover_coll(sim)
	_step_sim_and_mission(sim, mm, 1.1)

	chk(mm.cargo_state == "CARRYING", "Hookup transitioned to CARRYING")
	chk(sim.payload_mass > 0.0 and sim.slung_active and sim.slung_mass > 0.0,
		"Hookup applied payload_mass (%.0f kg) and slung_active (%.0f kg)" % [sim.payload_mass, sim.slung_mass])
	chk(sim.slung_tension < 0.5 * sim.slung_mass * 9.81, "No violent cable snap on hookup (tension=%.0f N)" % sim.slung_tension)

	# Climb above cable length and accelerate forward so slung load lifts & swings dynamically
	sim.C.coll = 0.78
	sim.C.cy = 0.30
	_step_sim_and_mission(sim, mm, 3.2)
	mv.sync(sim, mm.get_state())
	var cable_node := mv.get_node_or_null("SlungCable") as MeshInstance3D
	var expected_cable_len := (sim.q * sim.slung_hook + sim.p).distance_to(sim.slung_p + Vector3(0.0, 0.45, 0.0))
	chk(cable_node != null and cable_node.visible and expected_cable_len > 4.0 and absf(cable_node.scale.y - expected_cable_len) < 0.05,
		"SlungCable spans full hook-to-cargo distance (scale.y=%.2f m, expected=%.2f m)" % [cable_node.scale.y if cable_node else 0.0, expected_cable_len])
	chk(sim.slung_swing_deg > 1.0 and sim.slung_tension > 1000.0,
		"Slung load dynamically swings (%.1f deg) and tensions cable (%.0f N)" % [sim.slung_swing_deg, sim.slung_tension])

	# Move over Town Clearing drop-off zone and test manual release_cargo()
	var drop_pos: Vector3 = MissionManager.PADS["town"].pos
	var d_gh := U.ground_h(drop_pos.x, drop_pos.z)
	sim.p = Vector3(drop_pos.x + 2.0, d_gh + float(sim.PHY.agl0) + 5.5, drop_pos.z)
	sim.slung_p = Vector3(drop_pos.x + 2.0, d_gh + 0.5, drop_pos.z)
	sim.v = Vector3(0.0, -0.4, 0.0)
	sim.slung_v = Vector3(0.0, -0.4, 0.0)
	mm.step(1.0 / 60.0, sim)
	var released := mm.release_cargo(sim)
	mv.sync(sim, mm.get_state())

	chk(released and mm.cargo_state == "DELIVERED", "release_cargo inside Town zone completes delivery")
	chk(sim.payload_mass == 0.0 and not sim.slung_active, "Delivery clears payload_mass and detaches slung load")
	chk(not completed_summary.is_empty() and completed_summary.grade in ["S", "A", "B", "C", "D"],
		"hems_cargo emits summary with grade %s (%.1f)" % [str(completed_summary.get("grade", "")), float(completed_summary.get("score", 0.0))])
	mv.free()
	mm.free()

func _test_emergency_drills() -> void:
	print("\n=== Emergency Drills (Engine Out, Tail-Rotor Out, VRS) ===")
	# 1. Engine Failure / Autorotation
	var mm1 := MissionManager.new()
	var s1 := Sim.new("r44")
	var cues1: Array[String] = []
	var sum1: Dictionary = {}
	mm1.mission_updated.connect(func(st):
		var c := str(st.get("coaching", ""))
		if c != "" and (cues1.is_empty() or cues1[cues1.size() - 1] != c):
			cues1.append(c)
	)
	mm1.mission_completed.connect(func(sum): sum1.merge(sum, true))
	mm1.start("drill_engine", s1)
	s1.C.coll = 0.60 # initially high collective to verify coaching cue
	_step_sim_and_mission(s1, mm1, 1.6)
	chk(s1.fail.eng_out == true, "drill_engine induces fail.eng_out after countdown")
	chk(cues1.size() >= 2, "drill_engine emits live coaching cues (%d distinct)" % cues1.size())
	# Transition to safe autorotation flare and touchdown
	s1.C.coll = 0.12
	_step_sim_and_mission(s1, mm1, 1.5)
	var g1 := U.ground_h(s1.p.x, s1.p.z)
	s1.p.y = g1 + float(s1.PHY.agl0) + 1.0
	s1.v = Vector3(1.0, -1.2, 0.0)
	s1.q = Quaternion.IDENTITY
	s1.w = Vector3.ZERO
	_step_sim_and_mission(s1, mm1, 1.8, func(_dt, _t): s1.C.coll = 0.10 if s1.touch else 0.22)
	chk(not mm1.active and not mm1.failed and not sum1.is_empty(),
		"drill_engine completes on safe autorotation touchdown (grade %s)" % str(sum1.get("grade", "")))
	mm1.free()

	# 1b. Full non-teleported autorotation descent, flare, and cushion landing (R44 & Mi-8)
	var dt := 1.0 / 240.0
	for air_id in ["r44", "mi8"]:
		var sf := Sim.new(air_id)
		var mmf := MissionManager.new()
		var sumf: Dictionary = {}
		mmf.mission_completed.connect(func(sum): sumf.merge(sum, true))
		mmf.start("drill_engine", sf)
		var has_w: bool = sf.S.has("pbrake")
		var max_vrs_auto := 0.0
		var max_nr_auto := 0.0
		var saw_low_rpm_warn := false
		for _step_i in 240 * 40:
			var e := Sim.euler_yxz(sf.q)
			var h_spd := Vector2(sf.v.x, sf.v.z).length()
			var tgt_c: float = float(sf.C.coll)
			if not mmf.failure_triggered:
				sf.C.cy = clampf(e.x * 3.0, -0.8, 0.8)
				sf.C.cx = clampf(e.z * 3.0, -0.8, 0.8)
			elif sf.touch:
				tgt_c = 0.0
				sf.C.cy = clampf(e.x * 4.0, -0.8, 0.8)
				sf.C.cx = clampf(e.z * 4.0, -0.8, 0.8)
			elif sf.agl > 48.0:
				tgt_c = 0.0
				var tp := -clampf((27.0 - h_spd) * 0.03, -0.15, 0.22)
				sf.C.cy = clampf((e.x - tp) * 4.0, -1.0, 1.0)
				sf.C.cx = clampf(e.z * 3.0, -0.8, 0.8)
			elif sf.agl > 11.0:
				tgt_c = 0.0
				var tp := 0.36 if h_spd > (10.0 if has_w else 5.0) else 0.02
				sf.C.cy = clampf((e.x - tp) * 5.0, -1.0, 1.0)
				sf.C.cx = clampf(e.z * 3.0, -0.8, 0.8)
			else:
				sf.C.cy = clampf(e.x * 6.0, -1.0, 1.0)
				sf.C.cx = clampf(e.z * 4.0, -0.8, 0.8)
				tgt_c = clampf(0.42 + (-sf.v.y - 1.0) * 0.16, 0.25, 1.0)
			sf.C.coll = move_toward(sf.C.coll, tgt_c, 0.70 * dt)
			sf.step(dt)
			mmf.step(dt, sf)
			if mmf.failure_triggered:
				max_vrs_auto = maxf(max_vrs_auto, sf.vrs)
				max_nr_auto = maxf(max_nr_auto, sf.Om / sf.Om0 * 100.0)
			if mmf.finished or sf.is_crashed:
				break
		# Also verify turbine low-RPM warning fires when engine-out airborne and Nr < 88%
		if air_id == "mi8":
			var sl := Sim.new("mi8")
			sl.quick()
			sl.p.y += 80.0
			sl.fail.eng_out = true
			sl.Om = sl.Om0 * 0.80
			sl.step(dt)
			saw_low_rpm_warn = bool(sl.S.low)
			chk(saw_low_rpm_warn, "Mi-8 S.low low-RPM warning fires during airborne engine-out at 80% Nr")
		chk(max_vrs_auto == 0.0 and max_nr_auto >= 104.0,
			"%s full autorotation sustains Nr (max %.1f%%) with zero false VRS (%.2f)" % [air_id, max_nr_auto, max_vrs_auto])
		chk(mmf.finished and not mmf.failed and not sf.is_crashed and not sumf.is_empty(),
			"%s full non-teleported autorotation lands safely at 0.70/s keyboard rate (grade %s, %.1f%%)" % [air_id, str(sumf.get("grade", "")), float(sumf.get("score", 0.0))])
		mmf.free()

	# 2. Tail-Rotor Failure
	var mm2 := MissionManager.new()
	var s2 := Sim.new("r44")
	var cues2: Array[String] = []
	var sum2: Dictionary = {}
	mm2.mission_updated.connect(func(st):
		var c := str(st.get("coaching", ""))
		if c != "" and (cues2.is_empty() or cues2[cues2.size() - 1] != c):
			cues2.append(c)
	)
	mm2.mission_completed.connect(func(sum): sum2.merge(sum, true))
	mm2.start("drill_tail", s2)
	s2.S.sas = true
	_step_sim_and_mission(s2, mm2, 1.5)
	chk(s2.fail.tr_out == true, "drill_tail induces fail.tr_out after countdown")
	# Hold steady >= 35 kt forward flight for 3.2 s
	_step_sim_and_mission(s2, mm2, 3.2, func(_dt, _t):
		s2.v = Vector3(22.0, 0.0, 0.0)
		s2.q = Quaternion(Vector3.UP, -PI * 0.5)
		s2.w = Vector3.ZERO
		s2.C.coll = 0.45
	)
	# Bleed speed < 10 m/s and execute gentle run-on touchdown
	var g2 := U.ground_h(s2.p.x, s2.p.z)
	s2.p.y = g2 + float(s2.PHY.agl0) + 0.8
	s2.v = Vector3(1.8, -0.9, 0.0)
	s2.q = Quaternion(Vector3.UP, -PI * 0.5)
	s2.w = Vector3.ZERO
	_step_sim_and_mission(s2, mm2, 1.8, func(_dt, _t): s2.C.coll = 0.10 if s2.touch else 0.25)
	chk(cues2.size() >= 2, "drill_tail emits live coaching cues (%d distinct)" % cues2.size())
	chk(not mm2.active and not mm2.failed and not sum2.is_empty(),
		"drill_tail completes on stabilized flight + safe touchdown (grade %s)" % str(sum2.get("grade", "")))
	mm2.free()

	# 3. VRS Recovery
	var mm3 := MissionManager.new()
	var s3 := Sim.new("bell407")
	var cues3: Array[String] = []
	var sum3: Dictionary = {}
	mm3.mission_updated.connect(func(st):
		var c := str(st.get("coaching", ""))
		if c != "" and (cues3.is_empty() or cues3[cues3.size() - 1] != c):
			cues3.append(c)
	)
	mm3.mission_completed.connect(func(sum): sum3.merge(sum, true))
	mm3.start("drill_vrs", s3)
	s3.C.coll = 0.72 # over-pitching collective triggers red warning cue
	_step_sim_and_mission(s3, mm3, 0.2)
	chk(s3.fail.vrs_bias > 0.2 and s3.vrs > 0.2, "drill_vrs induces VRS state (vrs=%.2f)" % s3.vrs)
	# Pitch forward to >= 36 kt, reduce collective slightly, then arrest descent
	s3.S.sas = true
	_step_sim_and_mission(s3, mm3, 4.5, func(_dt, t):
		if t < 1.8:
			s3.C.coll = 0.45
			s3.C.cy = 0.40
		else:
			s3.C.cy = 0.0
			s3.C.coll = 0.42
			s3.v = Vector3(0.0, -0.5, -21.0)
			s3.q = Quaternion.IDENTITY
			s3.w = Vector3.ZERO
	)
	chk(cues3.size() >= 2, "drill_vrs emits live coaching cues (%d distinct)" % cues3.size())
	chk(not mm3.active and not mm3.failed and not sum3.is_empty(),
		"drill_vrs completes on clean forward-flight recovery (grade %s, alt_lost=%.1f m)" % [str(sum3.get("grade", "")), float(sum3.get("altitude_lost_m", 0.0))])
	mm3.free()

func _test_ribbon_and_visuals() -> void:
	print("\n=== FlightRibbon & MissionVisuals Geometry ===")
	var rec := FlightRecorder.new(300)
	var sim := Sim.new("r44")
	sim.quick()
	for i in 45:
		var frac := float(i) / 44.0
		sim.p = Vector3(-120.0 + frac * 120.0, lerpf(28.0, 1.2, frac), 0.0)
		var vy := -1.5 if i < 15 else (-3.5 if i < 30 else -5.2)
		sim.v = Vector3(12.0, vy, 0.0)
		rec.record_step(FlightRecorder.SAMPLE_DT, sim)

	var rib := FlightRibbon.new()
	var pts := rec.get_approach_points(60.0)
	rib.build_from_samples(pts, Vector3.ZERO, false)
	chk(rib.mesh != null and rib.mesh.get_surface_count() > 0 and rib.visible, "FlightRibbon builds valid mesh without target")
	var guide := rib.get_node_or_null("GlideSlopeGuide") as MeshInstance3D
	chk(guide != null and not guide.visible, "GlideSlopeGuide hidden when has_target=false")

	rib.build_from_samples(pts, Vector3.ZERO, true)
	chk(guide != null and guide.visible and guide.mesh != null and guide.mesh.get_surface_count() > 0,
		"GlideSlopeGuide builds valid mesh when has_target=true")
	var arr := rib.mesh.surface_get_arrays(0)
	var cols: PackedColorArray = arr[Mesh.ARRAY_COLOR]
	chk(cols.size() > 12, "FlightRibbon mesh has vertex colors (%d verts)" % cols.size())
	rib.clear_ribbon()
	chk(rib.mesh == null and not rib.visible, "clear_ribbon resets mesh cleanly")
	rib.free()

	var mv := MissionVisuals.new()
	root.add_child(mv)
	var mm := MissionManager.new()
	mm.start("hems_cargo", sim)
	mv.sync(sim, mm.get_state())
	var pad_node := mv.get_node_or_null("Pad_airfield_cargo") as Node3D
	chk(pad_node != null and pad_node.visible, "MissionVisuals shows pickup pad marker")
	var shadow_ok := true
	for c in pad_node.get_children():
		if c is GeometryInstance3D and (c as GeometryInstance3D).cast_shadow != GeometryInstance3D.SHADOW_CASTING_SETTING_OFF:
			shadow_ok = false
	chk(shadow_ok, "MissionVisuals rings/beacons/beam have cast_shadow=OFF")
	mv.clear_visuals()
	chk(not pad_node.visible, "clear_visuals hides pad markers")
	root.remove_child(mv)
	mv.free()
	mm.free()

func _test_main_replay_and_cleanup() -> void:
	print("\n=== Main Integration, Replay Mode (4 Cameras), Debrief & Cleanup ===")
	var main_script = load("res://scripts/main.gd")
	var main_node: Node3D = main_script.new()
	main_node.AUTO = {}
	# Boot directly into r44 so _ready builds world + scene cleanly
	main_script.aircraft = "r44"
	root.add_child(main_node)
	main_node.quick()

	chk(main_node.recorder != null and main_node.mission_mgr != null and main_node.mission_vis != null and main_node.ribbon != null,
		"Main initializes recorder, mission_mgr, mission_vis, and ribbon")

	# Start mission -> check checklist exclusivity
	main_node.set_lesson("start")
	chk(main_node.start_mission("pad_hop"), "Main.start_mission('pad_hop') succeeds")
	chk(main_node.L.k == "free" and main_node.mission_mgr.active, "Starting mission forces checklist to 'free'")

	# Step live _process for 1.5 s to record 30 Hz frames
	for _i in 45:
		main_node._process(1.0 / 30.0)
	chk(main_node.recorder.size() >= 40, "Main records 30 Hz frames during live flight (size=%d)" % main_node.recorder.size())

	# Switching back to checklist aborts active mission
	main_node.set_lesson("start")
	chk(not main_node.mission_mgr.active, "Selecting non-free checklist aborts active mission")

	# quick() cleanly aborts active mission and clears payload/slung state
	chk(main_node.start_mission("hems_cargo"), "Main.start_mission('hems_cargo') succeeds for quick() abort test")
	main_node.sim.payload_mass = 150.0
	main_node.sim.attach_slung_load(150.0, 6.0, Vector3(34.0, 0.45, -24.0))
	main_node.quick()
	chk(not main_node.mission_mgr.active and main_node.sim.payload_mass == 0.0 and not main_node.sim.slung_active,
		"quick() aborts active mission and clears payload/slung state")

	# Simulate airborne -> settled touchdown debrief trigger
	main_node.quick()
	for _i in 15:
		main_node._process(1.0 / 30.0)
	main_node._was_airborne = true
	main_node._debrief_shown = false
	main_node.sim.p = Vector3(4.0, U.ground_h(4.0, 0.0) + float(main_node.sim.PHY.agl0), 3.0)
	main_node.sim.v = Vector3(0.0, -1.2, 0.0)
	main_node.sim.agl = 0.0
	main_node.sim.touch = true
	for _i in 20:
		main_node.sim.touch = true
		main_node.sim.v = Vector3.ZERO
		main_node._process(1.0 / 30.0)
	chk(main_node._debrief_shown and not main_node._last_debrief.is_empty(), "Touchdown debrief triggers after settled contact")
	chk(main_node.ribbon.visible and main_node.ribbon.mesh != null, "Touchdown debrief builds and shows 3D FlightRibbon")

	# Replay Mode: enter, pause/play audio mute, scrub, speed, and all 4 cameras (0..3)
	var pre_replay_p: Vector3 = main_node.sim.p
	main_node.enter_replay(main_node.recorder.start_time())
	chk(main_node.replay_active and main_node.replay_playing, "enter_replay activates playback")
	main_node.set_replay_speed(0.25)
	chk(is_equal_approx(main_node.replay_speed, 0.25), "set_replay_speed sets slow-motion 0.25x")

	var heli_bus := AudioServer.get_bus_index("HeliOut")
	main_node.set_replay_playing(false)
	chk(heli_bus < 0 or AudioServer.is_bus_mute(heli_bus), "Pausing replay mutes HeliOut bus")
	main_node.set_replay_playing(true)
	chk(heli_bus < 0 or not AudioServer.is_bus_mute(heli_bus), "Resuming replay unmutes HeliOut bus")

	main_node.scrub_replay((main_node.recorder.start_time() + main_node.recorder.end_time()) * 0.5)
	var cam_ok := true
	for cm in [0, 1, 2, 3]:
		main_node.set_replay_cam(cm)
		main_node._process(1.0 / 30.0)
		if main_node.replay_cam_mode != cm or not main_node.cam.position.is_finite() or not is_finite(main_node.cam.fov):
			cam_ok = false
	chk(cam_ok, "All 4 replay cameras (Cockpit, Chase, Tower, Fly-By) update cleanly")

	# Tower camera colinear-UP guard when aircraft passes directly through tower position
	main_node.recorder.clear()
	main_node.sim.p = Vector3(62.0, 17.5, 22.0)
	main_node.recorder.record_immediate(main_node.sim)
	main_node.sim.p = Vector3(62.0, 17.5, 22.0)
	main_node.recorder.record_immediate(main_node.sim)
	main_node.set_replay_cam(2)
	main_node.scrub_replay(main_node.recorder.start_time())
	main_node._process(1.0 / 30.0)
	chk(main_node.cam.position.is_finite() and main_node.cam.basis.is_finite(),
		"Replay Tower camera handles aircraft passing directly through tower position without colinear error")

	main_node.exit_replay()
	chk(not main_node.replay_active and main_node.sim.p.is_equal_approx(pre_replay_p),
		"exit_replay restores live snapshot cleanly")

	# Aircraft switch & hangar return cleanup
	main_node.switch_aircraft("h135", true)
	chk(main_node.sim.AIR == "h135" and main_node.mission_mgr != null and not main_node.replay_active,
		"switch_aircraft('h135') rebuilds cleanly without replay/mission leaks")
	main_node.switch_aircraft("")
	chk(not main_node.started and main_node.mission_mgr == null and main_node.mission_vis == null and main_node.ribbon == null and main_node.recorder == null,
		"switch_aircraft('') cleans up mission_mgr, mission_vis, ribbon, and recorder")

	root.remove_child(main_node)
	main_node.free()
	main_script.aircraft = ""

func _process(_delta: float) -> bool:
	if _ran:
		return true
	_ran = true
	_test_catalog_and_hover_trim()
	_test_pad_hop()
	_test_hems_cargo()
	_test_emergency_drills()
	_test_ribbon_and_visuals()
	_test_main_replay_and_cleanup()
	print("\nMISSIONS & REPLAY M2 TEST FAILS: ", fails)
	quit(1 if fails > 0 else 0)
	return true
