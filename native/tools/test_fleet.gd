extends SceneTree
## Headless verification of all 10 helicopters: AircraftDB specs, GLB integrity,
## complete 3D cockpit switch coverage (beacon + every checklist step), full cold start, shutdown, and liftoff.

var fails := 0

func chk(cond: bool, msg: String) -> void:
	if cond:
		print("  OK  ", msg)
	else:
		printerr("  FAIL ", msg)
		fails += 1

func _step_sim(sim: Sim, secs: float, cb := Callable()) -> void:
	var dt := 1.0 / 120.0
	var n := int(secs * 120.0)
	for _i in n:
		if cb.is_valid():
			cb.call(dt)
		sim.step(dt)

func _verify_cold_start_and_shut(sim: Sim, ctrl: Dictionary, les: Dictionary, hit_set: Dictionary) -> void:
	# 1. Verify every Cold Start & Shutdown step target (and required companion switches) exists in 3D hits + Catalog
	var req_ids := {}
	for k in ["start", "shut"]:
		for st in les[k]:
			req_ids[str(st[0])] = true
	if not sim.IS_TURBINE:
		req_ids["strobe"] = true
		req_ids["carb"] = true
	else:
		req_ids["mbeacon"] = true
		if sim.N_ENG > 1:
			req_ids["mfcR"] = true
			req_ids["mgenR"] = true
			req_ids["mcondR"] = true
	var missing_hits: Array = []
	var missing_ctrl: Array = []
	for cid in req_ids:
		if not hit_set.has(cid):
			missing_hits.append(cid)
		if not ctrl.has(cid):
			missing_ctrl.append(cid)
	chk(missing_hits.is_empty(), "3D cockpit hitboxes cover all checklist controls" + ("" if missing_hits.is_empty() else " (MISSING: " + str(missing_hits) + ")"))
	chk(missing_ctrl.is_empty(), "Catalog covers all checklist controls" + ("" if missing_ctrl.is_empty() else " (MISSING: " + str(missing_ctrl) + ")"))

	# 2. Execute full Cold Start from Cold & Dark through every checklist step up to hover
	sim.reset()
	var S := sim.S
	var st_list: Array = les.start
	var completed := 0
	for i in st_list.size():
		var cid: String = str(st_list[i][0])
		var lab: String = str(st_list[i][1])
		var cond: Callable = st_list[i][2]
		if cid in ["coll", "cyc"]:
			completed += 1
			continue
		if not cond.call():
			match cid:
				"twist":
					if sim.MI8:
						_step_sim(sim, 40.0, func(dt):
							S.twist = clampf(S.twist + 0.35 * dt, 0, 1)
						)
					elif "crack" in lab:
						S.twist = 0.10
						_step_sim(sim, 0.2)
					elif "50–60" in lab:
						_step_sim(sim, 8.0, func(dt):
							S.twist = clampf(S.twist + (0.58 - sim.We / sim.Om0) * 0.6 * dt, 0, 1)
						)
					else:
						_step_sim(sim, 20.0, func(dt):
							S.twist = clampf(S.twist + 0.35 * dt, 0, 1)
						)
				"key":
					# Advance OFF -> R -> L -> BOTH -> hold START -> release BOTH
					S.key = 4
					_step_sim(sim, 4.0)
					S.key = 3
					_step_sim(sim, 1.0)
				"oilp":
					_step_sim(sim, 4.0)
				"ann":
					_step_sim(sim, 15.0, func(dt):
						S.twist = clampf(S.twist + (0.60 - sim.We / sim.Om0) * 0.5 * dt, 0, 1)
					)
				"cat":
					if not cond.call():
						ctrl["carb"].a.call(false)
						_step_sim(sim, 1.0)
				"clutch":
					ctrl["clutch"].a.call(false)
					_step_sim(sim, 4.0, func(dt):
						S.twist = clampf(S.twist + (0.60 - sim.We / sim.Om0) * 0.5 * dt, 0, 1)
					)
				"mfcL":
					if not S.fcock[0]: ctrl["mfcL"].a.call(false)
					if sim.N_ENG > 1 and not S.fcock[1]: ctrl["mfcR"].a.call(false)
					_step_sim(sim, 0.1)
				"mgenL":
					if not S.genL: ctrl["mgenL"].a.call(false)
					if sim.N_ENG > 1 and not S.genR: ctrl["mgenR"].a.call(false)
					_step_sim(sim, 0.1)
				"mcondL":
					if "AUTO" in lab or "FLIGHT" in lab:
						while S.cond[0] < 2: ctrl["mcondL"].a.call(false)
						if sim.N_ENG > 1:
							while S.cond[1] < 2: ctrl["mcondR"].a.call(false)
					else:
						ctrl["mcondL"].a.call(false)
					_step_sim(sim, 0.1)
				"mcondR":
					ctrl["mcondR"].a.call(false)
					_step_sim(sim, 0.1)
				"mapuS":
					ctrl["mapuS"].a.call(false)
					_step_sim(sim, 25.0)
				"mstart":
					ctrl["mstart"].a.call(false)
					_step_sim(sim, 55.0)
				"mhyd":
					ctrl["mhyd"].a.call(false)
					_step_sim(sim, 10.0)
				_:
					if ctrl.has(cid) and ctrl[cid].has("a"):
						ctrl[cid].a.call(false)
					_step_sim(sim, 0.2)
		if cond.call():
			completed += 1
		else:
			printerr("    stuck on cold-start step %d/%d [%s]: %s" % [i + 1, st_list.size(), cid, lab])
			break
	chk(completed == st_list.size(), "Cold start completed all %d/%d pre-hover steps (beacon=%s, rotor=%.0f%%)" % [
		completed, st_list.size(), str(S.beacon if sim.IS_TURBINE else S.strobe), sim.Om / sim.Om0 * 100.0
	])

	# 3. Execute Shutdown checklist through every step
	var sh_list: Array = les.shut
	var sh_done := 0
	for i in sh_list.size():
		var cid: String = str(sh_list[i][0])
		var lab: String = str(sh_list[i][1])
		var cond: Callable = sh_list[i][2]
		if not cond.call():
			match cid:
				"coll":
					sim.C.coll = 0.0
					_step_sim(sim, 0.5)
				"twist":
					S.twist = 0.0
					_step_sim(sim, 6.0)
				"key":
					S.key = 0
					_step_sim(sim, 0.2)
				"ann":
					_step_sim(sim, 12.0)
				"rbrake":
					var t_wait := 0.0
					while sim.Om / sim.Om0 >= (0.3 if sim.MI8 else 0.5) and t_wait < 120.0:
						_step_sim(sim, 1.0)
						t_wait += 1.0
					if not S.rbrake: ctrl["rbrake"].a.call(false)
					_step_sim(sim, 0.5)
				"mcondL":
					if "IDLE" in lab:
						while S.cond[0] > 1: ctrl["mcondL"].a.call(true)
						if sim.N_ENG > 1:
							while S.cond[1] > 1: ctrl["mcondR"].a.call(true)
					else:
						while S.cond[0] > 0: ctrl["mcondL"].a.call(true)
						if sim.N_ENG > 1:
							while S.cond[1] > 0: ctrl["mcondR"].a.call(true)
					_step_sim(sim, 0.5)
				"mfcL":
					if S.fcock[0]: ctrl["mfcL"].a.call(false)
					if sim.N_ENG > 1 and S.fcock[1]: ctrl["mfcR"].a.call(false)
					_step_sim(sim, 0.2)
				"msvc":
					if S.svc: ctrl["msvc"].a.call(false)
					if sim.N_ENG > 1 and (S.pL or S.pR): ctrl["mpL"].a.call(false)
					_step_sim(sim, 0.2)
				"mgenL":
					if S.genL: ctrl["mgenL"].a.call(false)
					if sim.N_ENG > 1 and S.genR: ctrl["mgenR"].a.call(false)
					_step_sim(sim, 0.2)
				_:
					if ctrl.has(cid) and ctrl[cid].has("a"):
						ctrl[cid].a.call(false)
					_step_sim(sim, 0.2)
		if cond.call():
			sh_done += 1
		else:
			printerr("    stuck on shutdown step %d/%d [%s]: %s" % [i + 1, sh_list.size(), cid, lab])
			break
	chk(sh_done == sh_list.size(), "Shutdown completed all %d/%d steps" % [sh_done, sh_list.size()])

func _xf(n: Node3D) -> Transform3D:
	var t := n.transform
	var p := n.get_parent()
	while p is Node3D:
		t = (p as Node3D).transform * t
		p = p.get_parent()
	return t

func _pick_xf(hits: Array, o: Vector3, d: Vector3, maxd: float) -> String:
	var best := ""; var bd := maxd
	for h in hits:
		var n: Node3D = h.node
		var xf := _xf(n)
		var inv := xf.affine_inverse()
		var lo := inv * o; var ld := inv.basis * d
		var half: Vector3 = h.size / 2; var t0 := -1e9; var t1 := 1e9; var ok := true
		for ax in 3:
			if absf(ld[ax]) < 1e-9:
				if absf(lo[ax]) > half[ax]: ok = false; break
			else:
				var a := (-half[ax] - lo[ax]) / ld[ax]; var b := (half[ax] - lo[ax]) / ld[ax]
				t0 = maxf(t0, minf(a, b)); t1 = minf(t1, maxf(a, b))
		if ok and t1 >= t0 and t0 > 0:
			var dist := (xf * (lo + ld * t0) - o).length()
			if dist < bd: bd = dist; best = h.id
	return best

func _verify_pick_and_tooltips(heli: HeliBase, sim: Sim, ctrl: Dictionary, les: Dictionary) -> void:
	var cam_p: Vector3 = heli.cam_seat()
	var req := {}
	for k in ["start", "shut"]:
		for st in les[k]: req[str(st[0])] = true
	if not sim.IS_TURBINE:
		req["strobe"] = true; req["carb"] = true
	else:
		req["mbeacon"] = true
		if sim.N_ENG > 1:
			req["mfcR"] = true; req["mgenR"] = true; req["mcondR"] = true
	var blocked: Array = []
	for h in heli.hits:
		var cid: String = str(h.id)
		if not req.has(cid) or cid in ["coll", "cyc", "twist", "ped", "ann", "mAnn", "oilp", "cat"]:
			continue
		var vec := _xf(h.node).origin - cam_p
		var picked := _pick_xf(heli.hits, cam_p, vec.normalized(), float(sim.PHY.pick))
		if picked != cid:
			blocked.append("%s(hit:%s)" % [cid, picked])
	chk(blocked.is_empty(), "All checklist switches unobstructed to click ray" + ("" if blocked.is_empty() else " (BLOCKED: " + str(blocked) + ")"))

	var bad_tips: Array = []
	for cid in req:
		if not ctrl.has(cid): continue
		var txt := str(ctrl[cid].n) + " " + str(ctrl[cid].d)
		if sim.AIR != "mi8" and "Mi-8" in txt:
			bad_tips.append(cid + ":Mi-8")
		if sim.AIR != "r44" and "R44" in txt:
			bad_tips.append(cid + ":R44")
	chk(bad_tips.is_empty(), "Tooltips match aircraft model" + ("" if bad_tips.is_empty() else " (WRONG: " + str(bad_tips) + ")"))

func _init() -> void:
	var ids: Array = AircraftDB.all_ids()
	chk(ids.size() == 10, "Fleet has 10 aircraft (got %d)" % ids.size())

	for id in ids:
		var sp: Dictionary = AircraftDB.get_spec(id)
		print("\n=== ", sp.name, " (", id, ") ===")
		chk(sp.model_path != "", "model_path configured: " + str(sp.model_path))
		if sp.model_path != "":
			chk(FileAccess.file_exists(sp.model_path), "GLB exists: " + sp.model_path)
			var bytes := FileAccess.get_file_as_bytes(sp.model_path)
			chk(bytes.size() > 50000, "GLB non-empty (%d KB)" % int(bytes.size() / 1024))
			var gltf := GLTFDocument.new()
			var st := GLTFState.new()
			var err := gltf.append_from_buffer(bytes, "", st)
			chk(err == OK, "GLB parses cleanly via GLTFDocument (err=%d)" % err)

		var sim := Sim.new(id)
		var heli: HeliBase
		if id == "r44":
			heli = R44.new(sim)
		elif id == "mi8":
			heli = Mi8.new(sim)
		else:
			heli = GlbHeli.new(sim)
		root.add_child(heli)
		var hit_set := {}
		for h in heli.hits:
			hit_set[str(h.id)] = true
		var ctrl := Catalog.build(sim)
		var les := Catalog.lessons(sim, func(): return 6.0)
		_verify_cold_start_and_shut(sim, ctrl, les, hit_set)
		_verify_pick_and_tooltips(heli, sim, ctrl, les)
		heli.animate(0.016, 1.0)
		root.remove_child(heli)
		heli.free()

		sim.reset()
		sim.quick()
		sim.S.sas = true

		# 2 seconds idle on apron — must remain upright, stable, high rotor RPM
		for _i in 240:
			sim.step(1.0 / 120.0)
		chk(not sim.is_crashed, "Idle on pad: no crash")
		chk(sim.Om / sim.Om0 > 0.90, "Idle rotor RPM healthy (%.1f%%)" % (sim.Om / sim.Om0 * 100.0))
		chk(absf(sim.agl) < 0.35, "Idle ground contact clean (agl=%.2fm)" % sim.agl)

		# 3 seconds collective pull — must lift off cleanly without NaN or crash
		var max_agl := 0.0
		for _i in 360:
			sim.C.coll = 0.78
			sim.step(1.0 / 120.0)
			max_agl = maxf(max_agl, sim.agl)
		chk(not sim.is_crashed, "Liftoff: no crash")
		chk(sim.p.is_finite() and sim.v.is_finite(), "Liftoff: finite position & velocity")
		chk(max_agl > 0.45, "Liftoff achieved (max agl=%.2fm)" % max_agl)

	print("\nFLEET TEST FAILS: ", fails)
	quit(1 if fails > 0 else 0)
