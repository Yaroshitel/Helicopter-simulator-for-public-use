extends SceneTree
## Headless verification of M1: FlightRecorder (30 Hz ring buffer + debrief stats)
## and Sim M1 extensions (payload, slung load, failures, snapshot & replay application).

var fails := 0

func chk(cond: bool, msg: String) -> void:
	if cond:
		print("  OK  ", msg)
	else:
		printerr("  FAIL ", msg)
		fails += 1

func _is_frame_finite(fr: Dictionary) -> bool:
	return (
		is_finite(float(fr.t))
		and (fr.p as Vector3).is_finite()
		and (fr.q as Quaternion).is_finite()
		and (fr.v as Vector3).is_finite()
		and is_finite(float(fr.rpm))
		and is_finite(float(fr.we))
		and is_finite(float(fr.cx))
		and is_finite(float(fr.cy))
		and is_finite(float(fr.coll))
		and is_finite(float(fr.ped))
		and is_finite(float(fr.thr))
		and is_finite(float(fr.agl))
		and is_finite(float(fr.thrust))
	)

func _test_recorder_core() -> void:
	print("\n=== FlightRecorder Core & Ring Buffer ===")
	var rec := FlightRecorder.new()
	chk(rec.capacity() == FlightRecorder.DEFAULT_CAPACITY, "Default capacity is 9000 (5 min @ 30 Hz)")
	chk(is_equal_approx(FlightRecorder.SAMPLE_HZ, 30.0), "Sample rate is 30 Hz")

	# Edge guards on empty recorder
	var empty_fr := rec.sample_at_time(1.5)
	chk(_is_frame_finite(empty_fr) and float(empty_fr.t) == 0.0, "Empty sample_at_time returns finite neutral frame")
	var empty_stats := rec.compute_approach_stats(Vector3.ZERO, "Airfield")
	chk(is_finite(float(empty_stats.touchdown_vs_mps)) and empty_stats.pad_name == "Airfield", "Empty compute_approach_stats returns finite defaults")

	# Edge guard on size == 1
	var sim := Sim.new("r44")
	sim.quick()
	sim.p = Vector3(12.0, 5.0, -8.0)
	sim.q = Quaternion(Vector3.UP, 0.4)
	rec.record_immediate(sim)
	chk(rec.size() == 1, "Single immediate sample recorded")
	var one_fr := rec.sample_at_time(99.0)
	chk(_is_frame_finite(one_fr) and (one_fr.p as Vector3).is_equal_approx(sim.p), "Size 1 sample_at_time returns frame cleanly without NaN")

	# Strict monotonicity on consecutive record_immediate calls
	var t_prev := rec.end_time()
	for _i in 5:
		rec.record_immediate(sim)
		var t_now := rec.end_time()
		chk(t_now > t_prev, "record_immediate enforces strictly monotonic timestamp (%.5f > %.5f)" % [t_now, t_prev])
		t_prev = t_now

	# 30 Hz sampling cadence over 2.0 s at 240 Hz
	rec.clear()
	sim.quick()
	var dt := 1.0 / 240.0
	for _i in 480:
		sim.step(dt)
		rec.record_step(dt, sim)
	chk(rec.size() == 60, "2.0 s at 240 Hz records exactly 60 samples at 30 Hz (got %d)" % rec.size())
	chk(absf(rec.duration() - 59.0 / 30.0) < 1e-4, "Duration across 60 samples is 59/30 s (got %.4f)" % rec.duration())

	# Bounded wrap-around ring buffer (capacity = 60, push > 150 samples)
	var small := FlightRecorder.new(60)
	sim.quick()
	for i in 160:
		sim.p = Vector3(float(i), 10.0, 0.0)
		sim.q = Quaternion(Vector3.UP, float(i) * 0.01).normalized()
		small.record_step(FlightRecorder.SAMPLE_DT, sim)
	chk(small.size() == 60, "Small ring buffer bounded at capacity 60 after 160 pushes (got %d)" % small.size())
	chk(small.start_time() > 3.0, "Oldest frames overwritten on wrap-around (start_time=%.2f)" % small.start_time())
	var f_first := small.get_frame(0)
	var f_last := small.get_frame(59)
	chk(absf((f_first.p as Vector3).x - 100.0) < 0.01 and absf((f_last.p as Vector3).x - 159.0) < 0.01,
		"Wrap-around keeps logical frames 100..159 in chronological order (got %.1f..%.1f)" % [(f_first.p as Vector3).x, (f_last.p as Vector3).x])

	# O(log N) sample_at_time interpolation (lerp + slerp) & out-of-range clamp
	var mid_t := (float(f_first.t) + float(f_last.t)) * 0.5
	var f_mid := small.sample_at_time(mid_t)
	chk(_is_frame_finite(f_mid) and absf((f_mid.p as Vector3).x - 129.5) < 0.1,
		"sample_at_time interpolates position accurately (x=%.2f expected ~129.5)" % (f_mid.p as Vector3).x)
	var q_exp := Quaternion(Vector3.UP, 1.295).normalized()
	chk((f_mid.q as Quaternion).angle_to(q_exp) < 0.02, "sample_at_time slerps orientation accurately")
	var f_before := small.sample_at_time(-10.0)
	var f_after := small.sample_at_time(9999.0)
	chk((f_before.p as Vector3).is_equal_approx(f_first.p) and (f_after.p as Vector3).is_equal_approx(f_last.p),
		"Out-of-range sample_at_time clamps cleanly to [start_time, end_time]")
	var f_near := small.sample_at_time(float(f_first.t) + 1e-9)
	chk(_is_frame_finite(f_near), "Near-zero time delta sample_at_time produces finite frame")

	# get_approach_points windowing
	var pts := small.get_approach_points(1.0)
	chk(pts.size() >= 30 and pts.size() <= 32, "get_approach_points(1.0) returns ~1 s window (got %d pts)" % pts.size())

func _test_approach_stats() -> void:
	print("\n=== FlightRecorder Approach Debrief Stats ===")
	var rec := FlightRecorder.new(600)
	var sim := Sim.new("r44")
	sim.quick()
	var pad := Vector3(750.0, 0.0, -240.0)

	# 1. Airborne descent phase (1.0 s) with sink -2.6 m/s and 10 deg bank, -5 deg pitch
	var att := Quaternion.from_euler(Vector3(deg_to_rad(-5.0), 0.0, deg_to_rad(10.0)))
	for i in 30:
		var frac := float(i) / 29.0
		sim.p = Vector3(pad.x + 3.0, lerpf(6.0, 1.3, frac), pad.z + 4.0)
		sim.v = Vector3(0.5, -2.6, 0.0)
		sim.q = att
		sim.Om = (1.02 - 0.06 * frac) * sim.Om0
		sim.agl = lerpf(4.8, 0.15, frac)
		sim.touch = false
		rec.record_step(FlightRecorder.SAMPLE_DT, sim)

	# 2. Contact transition instant
	sim.p = Vector3(pad.x + 3.0, 1.13, pad.z + 4.0)
	sim.v = Vector3(0.0, -2.4, 0.0)
	sim.q = att
	sim.Om = 0.95 * sim.Om0
	sim.agl = 0.0
	sim.touch = true
	rec.record_step(FlightRecorder.SAMPLE_DT, sim)

	# 3. Post-settle stationary phase on ground (1.0 s) with zero vertical speed and level attitude
	for _i in 30:
		sim.p = Vector3(pad.x + 3.0, 1.13, pad.z + 4.0)
		sim.v = Vector3.ZERO
		sim.q = Quaternion.IDENTITY
		sim.Om = 1.04 * sim.Om0
		sim.agl = 0.0
		sim.touch = true
		rec.record_step(FlightRecorder.SAMPLE_DT, sim)

	var stats := rec.compute_approach_stats(pad, "Town Clearing")
	chk(stats.pad_name == "Town Clearing", "Debrief reports pad_name")
	chk(absf(float(stats.touchdown_vs_mps) - 2.6) < 0.05,
		"Touchdown VS captures pre-contact sink (%.2f m/s), not post-settle 0.0" % float(stats.touchdown_vs_mps))
	chk(absf(float(stats.pad_offset_m) - 5.0) < 0.05,
		"Pad offset at contact matches 5.0 m (got %.2f m)" % float(stats.pad_offset_m))
	chk(absf(float(stats.bank_deg) - 10.0) < 0.5 and absf(float(stats.pitch_deg) - (-5.0)) < 0.5,
		"Bank/pitch captured at contact instant (bank=%.1f deg, pitch=%.1f deg)" % [float(stats.bank_deg), float(stats.pitch_deg)])
	chk(absf(float(stats.rpm_min_pct) - 95.0) < 0.6 and absf(float(stats.rpm_max_pct) - 102.0) < 0.6,
		"RPM min/max over approach window up to contact (%.1f%% / %.1f%%)" % [float(stats.rpm_min_pct), float(stats.rpm_max_pct)])

	# 4. Airborne hover-drop after an earlier touchdown must report final airborne position, not stale pickup touch
	var hrec := FlightRecorder.new(300)
	var hsim := Sim.new("r44")
	hsim.quick()
	hsim.p = Vector3(34.0, 1.13, -24.0)
	hsim.v = Vector3.ZERO
	hsim.touch = false
	hrec.record_step(FlightRecorder.SAMPLE_DT, hsim)
	hsim.touch = true
	hrec.record_step(FlightRecorder.SAMPLE_DT, hsim) # earlier pickup touchdown at (34, -24)
	for i in 10:
		hsim.p = Vector3(lerpf(34.0, 751.0, float(i + 1) / 10.0), 3.0, lerpf(-24.0, -238.0, float(i + 1) / 10.0))
		hsim.v = Vector3(0.0, -0.4, 0.0)
		hsim.touch = false
		hrec.record_step(FlightRecorder.SAMPLE_DT, hsim)
	var hstats := hrec.compute_approach_stats(pad, "Town Clearing")
	var exp_off := Vector2(751.0 - pad.x, -238.0 - pad.z).length()
	chk(absf(float(hstats.pad_offset_m) - exp_off) < 0.1,
		"Airborne hover-drop uses final frame instead of stale earlier touch (offset=%.2f m expected %.2f m)" % [float(hstats.pad_offset_m), exp_off])

func _step_sim(s: Sim, secs: float, cb := Callable()) -> void:
	var dt := 1.0 / 240.0
	var n := int(secs * 240.0)
	for _i in n:
		if cb.is_valid():
			cb.call(dt)
		s.step(dt)

func _test_sim_payload_and_slung() -> void:
	print("\n=== Sim Payload & Slung Load ===")
	# Baseline vs +25% payload climb test
	var s_base := Sim.new("h135")
	s_base.quick()
	s_base.S.sas = true
	s_base.C.coll = 0.72
	_step_sim(s_base, 3.5)

	var s_heavy := Sim.new("h135")
	s_heavy.quick()
	s_heavy.S.sas = true
	s_heavy.payload_mass = 0.25 * s_heavy.PHY.MASS
	s_heavy.C.coll = 0.72
	_step_sim(s_heavy, 3.5)

	chk(s_heavy.effective_mass() > s_heavy.MASS, "effective_mass includes payload_mass")
	chk(s_heavy.agl < s_base.agl - 0.5,
		"Payload mass reduces climb at fixed collective (base agl=%.2f m vs heavy agl=%.2f m)" % [s_base.agl, s_heavy.agl])

	# Slung load hookup without snap, dynamic tension & swing, and detach
	var s_slung := Sim.new("mi8")
	s_slung.quick()
	s_slung.S.sas = true
	s_slung.p = Vector3(0.0, 12.0, 0.0)
	s_slung.C.coll = 0.66
	var cargo_pos := Vector3(0.0, 0.45, 0.0)
	s_slung.attach_slung_load(1200.0, 6.0, cargo_pos)
	var hook_dist := (s_slung.q * s_slung.slung_hook + s_slung.p).distance_to(cargo_pos)
	chk(s_slung.slung_active and is_equal_approx(s_slung.slung_len, hook_dist),
		"attach_slung_load initializes slung_len == initial hook distance (%.2f m) so initial ext = 0.0" % s_slung.slung_len)
	s_slung.step(1.0 / 240.0)
	chk(s_slung.slung_tension < 0.35 * s_slung.slung_mass * 9.81,
		"No initial cable snap on first step after hookup (tension=%.2f N << %.0f N weight)" % [s_slung.slung_tension, s_slung.slung_mass * 9.81])

	# Pitch forward to accelerate horizontally and swing the load while reeling in
	s_slung.C.cy = 0.35
	_step_sim(s_slung, 3.5)
	chk(s_slung.slung_len < 10.0 and s_slung.slung_len >= 6.0,
		"Cable smoothly reels in toward target 6.0 m (len=%.2f m)" % s_slung.slung_len)
	chk(s_slung.slung_tension > 5000.0 and s_slung.slung_swing_deg > 1.0,
		"Slung load exerts dynamic tension (%.0f N) and swings (%.1f deg)" % [s_slung.slung_tension, s_slung.slung_swing_deg])
	chk(not s_slung.is_crashed and s_slung.p.is_finite() and s_slung.slung_p.is_finite(),
		"Slung load dynamics remain finite and stable")

	s_slung.detach_slung_load()
	chk(not s_slung.slung_active and s_slung.slung_tension == 0.0 and s_slung.slung_swing_deg == 0.0,
		"detach_slung_load resets slung state cleanly")

func _test_sim_failures() -> void:
	print("\n=== Sim Emergency Drill Failure Hooks ===")
	# 1. Engine out on R44 (piston sprag clutch freewheel)
	var r44 := Sim.new("r44")
	r44.quick()
	r44.p = Vector3(0.0, 250.0, 0.0)
	r44.v = Vector3(0.0, 0.0, -25.0) # ~49 kt forward flight
	r44.C.coll = 0.15 # autorotation collective
	r44.fail.eng_out = true
	_step_sim(r44, 3.0)
	chk(not r44.S.running and r44.Qd == 0.0, "R44 fail.eng_out kills engine & prevents auto-relight")
	chk(r44.Om > r44.We + 1.0 and r44.Om / r44.Om0 > 0.75,
		"R44 sprag clutch freewheels rotor during autorotation (Om=%.1f%%, We=%.1f%%)" % [r44.Om / r44.Om0 * 100.0, r44.We / r44.Om0 * 100.0])

	# 2. Engine out on Mi-8 (twin turbine)
	var mi8 := Sim.new("mi8")
	mi8.quick()
	mi8.p = Vector3(0.0, 260.0, 0.0)
	mi8.v = Vector3(0.0, 0.0, -26.0)
	mi8.C.coll = 0.18
	mi8.fail.eng_out = true
	_step_sim(mi8, 3.0)
	chk(not mi8.S.eng[0].running and not mi8.S.eng[1].running and mi8.Qd == 0.0,
		"Mi-8 fail.eng_out shuts down both engines & zeroes drive torque")
	chk(mi8.Om / mi8.Om0 > 0.75,
		"Mi-8 rotor freewheels in autorotation (Om=%.1f%%)" % (mi8.Om / mi8.Om0 * 100.0))

	# 3. Tail rotor failure: hover spin vs forward-flight weathervaning
	var tr_hov := Sim.new("r44")
	tr_hov.quick()
	tr_hov.p = Vector3(0.0, 120.0, 0.0)
	tr_hov.C.coll = 0.58
	tr_hov.C.ped = 1.0 # full opposite pedal should have zero effect
	tr_hov.fail.tr_out = true
	_step_sim(tr_hov, 2.5)
	chk(tr_hov.Ttr == 0.0 and absf(rad_to_deg(tr_hov.w.y)) > 20.0,
		"fail.tr_out removes tail-rotor/pedal authority and induces yaw spin in hover (|wy|=%.1f deg/s)" % absf(rad_to_deg(tr_hov.w.y)))

	var tr_fwd := Sim.new("r44")
	tr_fwd.quick()
	tr_fwd.p = Vector3(0.0, 150.0, 0.0)
	tr_fwd.v = Vector3(0.0, 0.0, -22.0) # ~43 kt forward speed (>= 35 kt)
	tr_fwd.C.coll = 0.48
	tr_fwd.fail.tr_out = true
	_step_sim(tr_fwd, 4.0)
	chk(absf(rad_to_deg(tr_fwd.w.y)) < 12.0,
		"FIN weathervaning stabilizes yaw at >=35 kt forward speed (|wy|=%.2f deg/s)" % absf(rad_to_deg(tr_fwd.w.y)))

	# 4. VRS bias amplification and clean forward-flight recovery across fleet
	var v_base := Sim.new("r44")
	v_base.quick()
	v_base.p = Vector3(0.0, 220.0, 0.0)
	v_base.v = Vector3(0.0, -6.5, 0.0)
	v_base.C.coll = 0.56
	v_base.step(1.0 / 240.0)

	var v_bias := Sim.new("r44")
	v_bias.quick()
	v_bias.p = Vector3(0.0, 220.0, 0.0)
	v_bias.v = Vector3(0.0, -6.5, 0.0)
	v_bias.C.coll = 0.56
	v_bias.fail.vrs_bias = 0.28
	v_bias.step(1.0 / 240.0)
	chk(v_bias.vrs > v_base.vrs + 0.20,
		"fail.vrs_bias amplifies VRS in vertical sink (base=%.2f, biased=%.2f)" % [v_base.vrs, v_bias.vrs])

	# Verify pulling high collective (0.85 and 0.95) at zero airspeed in drill_vrs stays trapped across all 10 aircraft,
	# while IAS >= 36 kt (~19.0 m/s) clears VRS to 0.0 on all 10 helicopters.
	var vrs_trap_ok := true
	var all_clear := true
	for id in AircraftDB.all_ids():
		for test_coll in [0.85, 0.95]:
			var vt := Sim.new(id)
			vt.quick()
			vt.S.sas = true
			vt.p = Vector3(0.0, 220.0, 0.0)
			vt.v = Vector3(0.0, -7.5, 0.0)
			vt.C.coll = test_coll
			vt.fail.vrs_bias = 0.28
			_step_sim(vt, 2.0)
			if vt.v.y >= -1.0 or vt.vrs <= 0.2:
				vrs_trap_ok = false
				printerr("    %s escaped VRS at coll=%.2f (vy=%.2f m/s, vrs=%.2f)" % [id, test_coll, vt.v.y, vt.vrs])

		var a := Sim.new(id)
		a.quick()
		a.p = Vector3(0.0, 220.0, 0.0)
		a.v = Vector3(0.0, -5.0, -19.0) # ~37 kt forward
		a.C.coll = 0.55
		a.fail.vrs_bias = 0.28
		a.step(1.0 / 240.0)
		if a.vrs > 0.0:
			all_clear = false
			printerr("    %s still had vrs=%.3f at 37 kt" % [id, a.vrs])
	chk(vrs_trap_ok, "Collective pull (0.85 & 0.95) at zero airspeed stays trapped in VRS (vy < -1.0, vrs > 0.2) across all 10 aircraft")
	chk(all_clear, "At >=36 kt forward speed, VRS clears to 0.0 across all 10 aircraft")

func _test_snapshot_and_replay() -> void:
	print("\n=== Sim Snapshot & Replay Frame Roundtrip ===")
	var s := Sim.new("bell407")
	s.quick()
	s.payload_mass = 200.0
	s.fail.vrs_bias = 0.15
	s.C.coll = 0.62
	_step_sim(s, 1.5)
	var snap := s.get_snapshot()

	# Diverge state and then restore
	s.payload_mass = 0.0
	s.fail.eng_out = true
	s.C.coll = 0.1
	_step_sim(s, 2.0)
	s.restore_snapshot(snap)
	chk(s.p.is_equal_approx(snap.p) and s.v.is_equal_approx(snap.v) and s.q.is_equal_approx(snap.q),
		"restore_snapshot restores exact position, velocity, orientation")
	chk(is_equal_approx(s.payload_mass, 200.0) and is_equal_approx(float(s.fail.vrs_bias), 0.15) and not s.fail.eng_out,
		"restore_snapshot restores payload_mass and fail flags")

	# apply_replay_frame applies visual/gauge state without stepping physics
	var fr := {
		t = 4.2,
		p = Vector3(100.0, 45.0, -200.0),
		q = Quaternion(Vector3.UP, 0.75).normalized(),
		v = Vector3(12.0, -1.5, -18.0),
		rpm = 0.98,
		we = 0.99,
		cx = 0.15,
		cy = -0.22,
		coll = 0.54,
		ped = -0.18,
		thr = 0.88,
		agl = 43.76,
		touch = false,
		thrust = 22500.0,
	}
	s.apply_replay_frame(fr)
	chk(s.p.is_equal_approx(fr.p) and s.v.is_equal_approx(fr.v) and absf(s.Om / s.Om0 - 0.98) < 1e-4,
		"apply_replay_frame sets p, v, Om cleanly without advancing physics")
	chk(absf(s.C.coll - 0.54) < 1e-4 and absf(float(s.S.twist) - 0.88) < 1e-4 and absf(s.T - 22500.0) < 1e-2,
		"apply_replay_frame sets controls, throttle, and thrust for cockpit/rotor animation")

func _init() -> void:
	_test_recorder_core()
	_test_approach_stats()
	_test_sim_payload_and_slung()
	_test_sim_failures()
	_test_snapshot_and_replay()
	print("\nRECORDER & SIM M1 TEST FAILS: ", fails)
	quit(1 if fails > 0 else 0)
