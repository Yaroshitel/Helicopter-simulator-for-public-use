extends SceneTree
## Headless verification of real-world sampled helicopter audio across all 10 aircraft.
## Checks:
##   1. Every aircraft has unique, non-empty, valid Ogg Vorbis rotor.ogg and engine.ogg files (unique hashes!).
##   2. SimAudio initializes cleanly for each aircraft, loads all voices, runs cold/idle/flight/interior/exterior updates,
##      fires switch click(), and tears down all audio buses cleanly on exit.

var fails := 0

func chk(cond: bool, msg: String) -> void:
	if cond:
		print("  OK  ", msg)
	else:
		printerr("  FAIL ", msg)
		fails += 1

var _ran := false

func _process(_delta: float) -> bool:
	if _ran:
		return true
	_ran = true
	_run_tests()
	return true

func _run_tests() -> void:
	var ids: Array = AircraftDB.all_ids()
	chk(ids.size() == 10, "Fleet has 10 aircraft (got %d)" % ids.size())

	# 1. Verify shared real-world SFX files load cleanly
	print("\n=== Shared Cockpit SFX ===")
	for sf: String in ["click.ogg", "wind.ogg", "horn.ogg", "starter.ogg", "apu.ogg"]:
		var p: String = "res://sounds/shared/" + sf
		chk(FileAccess.file_exists(p), "Shared SFX exists: " + p)
		var st := SimAudio.load_ogg(p, sf != "click.ogg")
		chk(st != null and st.get_length() > 0.05, "Shared SFX decodes cleanly: %s (%.2fs)" % [sf, st.get_length() if st else 0.0])

	# 2. Verify all 10 helicopters have UNIQUE real-world rotor & engine recordings and SimAudio works end-to-end
	var seen_rotor_hashes := {}
	var seen_engine_hashes := {}

	for id in ids:
		var sp: Dictionary = AircraftDB.get_spec(id)
		print("\n=== Audio: ", sp.name, " (", id, ") ===")
		var rp := "res://sounds/%s/rotor.ogg" % id
		var ep := "res://sounds/%s/engine.ogg" % id
		chk(FileAccess.file_exists(rp), "Rotor recording exists: " + rp)
		chk(FileAccess.file_exists(ep), "Engine recording exists: " + ep)

		var rb := FileAccess.get_file_as_bytes(rp)
		var eb := FileAccess.get_file_as_bytes(ep)
		var rh := Marshalls.raw_to_base64(rb.slice(0, mini(4096, rb.size()))).md5_text()
		var eh := Marshalls.raw_to_base64(eb.slice(0, mini(4096, eb.size()))).md5_text()
		chk(not seen_rotor_hashes.has(rh), "Rotor recording is UNIQUE to %s (not reused)" % id)
		chk(not seen_engine_hashes.has(eh), "Engine recording is UNIQUE to %s (not reused)" % id)
		seen_rotor_hashes[rh] = id
		seen_engine_hashes[eh] = id

		var r_stream := SimAudio.load_ogg(rp, true)
		var e_stream := SimAudio.load_ogg(ep, true)
		chk(r_stream != null and r_stream.get_length() > 2.0, "Rotor OGG decodes (%.2fs)" % (r_stream.get_length() if r_stream else 0.0))
		chk(e_stream != null and e_stream.get_length() > 2.0, "Engine OGG decodes (%.2fs)" % (e_stream.get_length() if e_stream else 0.0))

		# Instantiate SimAudio inside the scene tree and step cold -> running -> hover -> interior/exterior
		var sim := Sim.new(id)
		var au := SimAudio.new()
		au.sim = sim
		root.add_child(au)

		chk(au.V.has("rot") and au.V["rot"].loaded, "SimAudio voice 'rot' loaded")
		if sim.IS_TURBINE:
			for i in sim.N_ENG:
				var ek := "eng_%d" % i
				chk(au.V.has(ek) and au.V[ek].loaded, "SimAudio turbine voice '%s' loaded" % ek)
			chk(au.V.has("apu") and au.V["apu"].loaded, "SimAudio voice 'apu' loaded")
		else:
			chk(au.V.has("eng") and au.V["eng"].loaded, "SimAudio piston voice 'eng' loaded")
			chk(au.V.has("st") and au.V["st"].loaded, "SimAudio voice 'st' loaded")
		chk(au.V.has("wind") and au.V["wind"].loaded, "SimAudio voice 'wind' loaded")
		chk(au.V.has("horn") and au.V["horn"].loaded, "SimAudio voice 'horn' loaded")
		chk(au.click_stream != null, "SimAudio click_stream loaded")

		# Cold state update
		au.update(true, 0.0)
		au.click()

		# Running & hover updates (both inside cockpit and outside orbit)
		sim.quick()
		sim.C.coll = 0.7
		for _i in 60:
			sim.step(1.0 / 120.0)
		for _j in 10:
			au.update(true, 0.0)
			au.update(false, 18.0)

		chk(au.V.has("rot") and au.V["rot"].g > 0.05, "Rotor voice active during flight (gain=%.3f)" % (au.V["rot"].g if au.V.has("rot") else 0.0))

		# Clean teardown (verify no leaked AudioServer buses)
		root.remove_child(au)
		au.free()
		chk(AudioServer.get_bus_index("HeliOut") == -1, "HeliOut bus cleaned up on aircraft switch")

	print("\nAUDIO TEST FAILS: ", fails)
	quit(1 if fails > 0 else 0)
