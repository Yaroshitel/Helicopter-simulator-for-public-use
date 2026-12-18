extends SceneTree
## Headless verification of real-world sampled helicopter audio across all 10 aircraft sound packs.
## Works on both main (2-aircraft Sim) and overhaul-realism-fleet (10-aircraft Sim).

const ALL_IDS := ["r22", "r44", "r66", "bell407", "h135", "mi8", "mi24", "mi35", "ah64", "ah1"]
var fails := 0
var _ran := false

func chk(cond: bool, msg: String) -> void:
	if cond:
		print("  OK  ", msg)
	else:
		printerr("  FAIL ", msg)
		fails += 1

func _process(_delta: float) -> bool:
	if _ran:
		return true
	_ran = true
	_run_tests()
	return true

func _run_tests() -> void:
	print("\n=== Shared Cockpit SFX ===")
	for sf: String in ["click.ogg", "wind.ogg", "horn.ogg", "starter.ogg", "apu.ogg"]:
		var p: String = "res://sounds/shared/" + sf
		chk(FileAccess.file_exists(p), "Shared SFX exists: " + p)
		var st := SimAudio.load_ogg(p, sf != "click.ogg")
		chk(st != null and st.get_length() > 0.05, "Shared SFX decodes cleanly: %s (%.2fs)" % [sf, st.get_length() if st else 0.0])

	var seen_rotor_hashes := {}
	var seen_engine_hashes := {}

	for id: String in ALL_IDS:
		print("\n=== Sound Pack: ", id, " ===")
		var rp := "res://sounds/%s/rotor.ogg" % id
		var ep := "res://sounds/%s/engine.ogg" % id
		chk(FileAccess.file_exists(rp), "Rotor recording exists: " + rp)
		chk(FileAccess.file_exists(ep), "Engine recording exists: " + ep)

		var rb := FileAccess.get_file_as_bytes(rp)
		var eb := FileAccess.get_file_as_bytes(ep)
		var rh := Marshalls.raw_to_base64(rb.slice(0, mini(4096, rb.size()))).md5_text()
		var eh := Marshalls.raw_to_base64(eb.slice(0, mini(4096, eb.size()))).md5_text()
		chk(not seen_rotor_hashes.has(rh), "Rotor recording is UNIQUE to %s" % id)
		chk(not seen_engine_hashes.has(eh), "Engine recording is UNIQUE to %s" % id)
		seen_rotor_hashes[rh] = id
		seen_engine_hashes[eh] = id

		var r_stream := SimAudio.load_ogg(rp, true)
		var e_stream := SimAudio.load_ogg(ep, true)
		chk(r_stream != null and r_stream.get_length() > 2.0, "Rotor OGG decodes (%.2fs)" % (r_stream.get_length() if r_stream else 0.0))
		chk(e_stream != null and e_stream.get_length() > 2.0, "Engine OGG decodes (%.2fs)" % (e_stream.get_length() if e_stream else 0.0))

	# Verify live SimAudio lifecycle on R44 (piston) and Mi-8 (twin turbine)
	for mi8_flag in [false, true]:
		var label := "Mi-8 (turbine)" if mi8_flag else "R44 (piston)"
		print("\n=== Live SimAudio: ", label, " ===")
		var sim := Sim.new(mi8_flag)
		var au := SimAudio.new()
		au.sim = sim
		root.add_child(au)

		chk(au.V.has("rot") and au.V["rot"].loaded, "Voice 'rot' loaded")
		chk(au.has_interior and au.V.has("rot_in") and au.V["rot_in"].loaded, "Interior recording 'rot_in' loaded")
		if mi8_flag:
			chk(au.V.has("eng_0") and au.V["eng_0"].loaded, "Turbine 'eng_0' loaded")
			chk(au.V.has("eng_1") and au.V["eng_1"].loaded, "Turbine 'eng_1' loaded")
			chk(au.V.has("apu") and au.V["apu"].loaded, "Voice 'apu' loaded")
		else:
			chk(au.V.has("eng") and au.V["eng"].loaded, "Piston 'eng' loaded")
			chk(au.V.has("st") and au.V["st"].loaded, "Starter 'st' loaded")
		chk(au.V.has("wind") and au.V["wind"].loaded, "Voice 'wind' loaded")
		chk(au.V.has("horn") and au.V["horn"].loaded, "Voice 'horn' loaded")
		chk(au.click_stream != null, "click_stream loaded")

		au.update(true, 0.0)
		au.click()
		sim.quick()
		sim.C.coll = 0.7
		for _i in 60:
			sim.step(1.0 / 120.0)
		for _j in 10:
			au.update(true, 0.0)
			au.update(false, 18.0)
		chk(au.V["rot"].g > 0.05, "Rotor voice active in flight (gain=%.3f)" % au.V["rot"].g)

		root.remove_child(au)
		au.free()
		chk(AudioServer.get_bus_index("HeliOut") == -1, "HeliOut bus cleaned up")

	print("\nAUDIO TEST FAILS: ", fails)
	quit(1 if fails > 0 else 0)
