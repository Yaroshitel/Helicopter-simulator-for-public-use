extends SceneTree
## Headless verification of all 10 helicopters: AircraftDB specs, GLB integrity, physics stability, and liftoff.

var fails := 0

func chk(cond: bool, msg: String) -> void:
	if cond:
		print("  OK  ", msg)
	else:
		printerr("  FAIL ", msg)
		fails += 1

func _init() -> void:
	var ids: Array = AircraftDB.all_ids()
	chk(ids.size() == 10, "Fleet has 10 aircraft (got %d)" % ids.size())

	for id in ids:
		var sp: Dictionary = AircraftDB.get_spec(id)
		print("\n=== ", sp.name, " (", id, ") ===")
		if sp.model_path != "":
			chk(FileAccess.file_exists(sp.model_path), "GLB exists: " + sp.model_path)
			var bytes := FileAccess.get_file_as_bytes(sp.model_path)
			chk(bytes.size() > 50000, "GLB non-empty (%d KB)" % int(bytes.size() / 1024))
			var gltf := GLTFDocument.new()
			var st := GLTFState.new()
			var err := gltf.append_from_buffer(bytes, "", st)
			chk(err == OK, "GLB parses cleanly via GLTFDocument (err=%d)" % err)

		var sim := Sim.new(id)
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
