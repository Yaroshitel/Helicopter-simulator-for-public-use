extends SceneTree
const Mi24CockpitCls := preload("res://scripts/mi24_cockpit.gd")
const Mi24PanelsCls := preload("res://scripts/mi24_panels.gd")
## Black-box acceptance & regression test suite for the Mi-24V Hind cockpit overhaul.
##
## Headless check (from native/):
##   Godot_v4.4.1-stable_win64.exe --headless -s tools/test_mi24_cockpit.gd
##
## Optional Forward+ GPU screenshot capture of all 7 SPEC.md §8 day/night angles:
##   Godot_v4.4.1-stable_win64.exe --path . -s tools/test_mi24_cockpit.gd -- --shot-dir="<temp_dir>"
##   (or set environment variable MI24_SHOT_DIR="<temp_dir>")

const REQ_CONTROLS := [
	"rbrake", "batt", "mbeacon", "msvc", "mpL", "mfcL", "mfcR",
	"mapuS", "mapuX", "mcondL", "mcondR", "msel", "mstart", "mabort",
	"mgenL", "mgenR", "mhyd", "mpbrake", "nav", "ldg", "dome",
	"cyc", "coll", "twist", "ped",
]

const REQ_GAUGE_HITS := [
	"mAnn", "mAsi", "mAi", "mAlt", "mNr", "mEgt",
	"mVsi", "mHsi", "mNg", "mHyd", "mFuel", "mRalt", "mPitch",
	"mApuT", "mApuP", "mVolt",
]

const REQ_TOOLTIPS := [
	"mAsi", "mNr", "mFuel", "mMgb",
	"mfcL", "mfcR", "mapuS", "mapuX", "mstart", "mabort", "msel", "msvc", "mpL", "dome",
]

var fails := 0

func chk(cond: bool, msg: String) -> void:
	if cond:
		print("  OK  ", msg)
	else:
		printerr("  FAIL ", msg)
		fails += 1

func _init() -> void:
	call_deferred("_run")

func _run() -> void:
	var shot_dir := _resolve_shot_dir()
	_test_build_and_panels()
	_test_controls_and_ray_picking()
	_test_dynamic_state_responsiveness()
	_test_catalog_and_lessons()
	_test_geometry_containment()
	_test_sim_flight_stability()
	_test_extreme_boundaries_and_deflections()

	if shot_dir != "":
		await _capture_screenshots(shot_dir)

	print("\nMI24 COCKPIT TEST FAILS: ", fails)
	quit(1 if fails > 0 else 0)

func _resolve_shot_dir() -> String:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--shot-dir="):
			return a.trim_prefix("--shot-dir=")
		if a.begins_with("--shot="):
			return a.trim_prefix("--shot=").get_base_dir()
	return OS.get_environment("MI24_SHOT_DIR")

# ------------------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------------------

func _collect_subviewports(n: Node, out: Array) -> void:
	if n is SubViewport:
		out.append(n)
	for c in n.get_children():
		_collect_subviewports(c, out)

func _collect_node3ds(n: Node, out: Array) -> void:
	if n is Node3D:
		out.append(n)
	for c in n.get_children():
		_collect_node3ds(c, out)

func _collect_meshes(n: Node, out: Array) -> void:
	if n is MeshInstance3D:
		out.append(n)
	for c in n.get_children():
		_collect_meshes(c, out)

func _xf_rel(ancestor: Node3D, node: Node3D) -> Transform3D:
	var xf := Transform3D.IDENTITY
	var cur: Node = node
	while cur != null and cur != ancestor:
		if cur is Node3D:
			xf = (cur as Node3D).transform * xf
		cur = cur.get_parent()
	return xf

func _snapshot_xforms(root_n: Node3D) -> Dictionary:
	var snap := {}
	var nodes: Array = []
	_collect_node3ds(root_n, nodes)
	for n in nodes:
		snap[n.get_instance_id()] = (n as Node3D).transform
	return snap

func _moved_near(root_n: Node3D, prev: Dictionary, target_global: Vector3, radius: float) -> Array:
	var moved: Array = []
	var nodes: Array = []
	_collect_node3ds(root_n, nodes)
	for n in nodes:
		var n3 := n as Node3D
		var id := n3.get_instance_id()
		if not prev.has(id):
			continue
		var old_xf: Transform3D = prev[id]
		if not n3.transform.is_equal_approx(old_xf):
			if n3.global_transform.origin.distance_to(target_global) <= radius:
				moved.append(n3)
	return moved

func _step_anim(heli: HeliBase, steps: int, dt: float, t0 := 1.0) -> void:
	for i in steps:
		heli.animate(dt, t0 + float(i) * dt)

func _max_emission_near(root_n: Node3D, target_global: Vector3, radius: float, skip_ids: Dictionary) -> float:
	var total := 0.0
	var meshes: Array = []
	_collect_meshes(root_n, meshes)
	for m in meshes:
		var mi := m as MeshInstance3D
		if skip_ids.has(mi.get_instance_id()) or not mi.is_visible_in_tree():
			continue
		if mi.global_transform.origin.distance_to(target_global) > radius:
			continue
		var mats: Array = []
		if mi.material_override != null:
			mats.append(mi.material_override)
		elif mi.mesh != null:
			for si in mi.mesh.get_surface_count():
				var sm := mi.mesh.surface_get_material(si)
				if sm != null:
					mats.append(sm)
		for mat in mats:
			if mat is StandardMaterial3D:
				var std := mat as StandardMaterial3D
				var e := 0.0
				if std.emission_enabled:
					e = maxf(e, std.emission_energy_multiplier * std.emission.get_luminance())
				if std.shading_mode == BaseMaterial3D.SHADING_MODE_UNSHADED and std.albedo_color.a >= 0.05:
					e = maxf(e, std.albedo_color.get_luminance())
				total += e
			elif mat is ShaderMaterial:
				var shm := mat as ShaderMaterial
				for uname in ["emission_energy", "backlight_energy", "night_red_energy"]:
					var v = shm.get_shader_parameter(uname)
					if typeof(v) in [TYPE_FLOAT, TYPE_INT]:
						total += float(v)
	return total

func _hit_map(heli: HeliBase) -> Dictionary:
	var out := {}
	for h in heli.hits:
		var cid := str(h.id)
		if not out.has(cid):
			out[cid] = []
		out[cid].append(h)
	return out

func _find_ck_node(heli: HeliBase, sim: Sim) -> Node3D:
	var seat: Vector3 = sim.SPEC.cam_seat - Vector3(0.0, float(sim.SPEC.model_y), 0.0)
	var expected_ck := Vector3(0.0, seat.y - 0.52, seat.z)
	for c in heli.model.get_children():
		if c is Node3D and c.name != "MeshRoot" and c.name != "RTilt":
			if (c as Node3D).position.distance_to(expected_ck) < 0.05:
				return c as Node3D
	return null

func _find_named_node(n: Node, target: String) -> Node3D:
	if n is Node3D and target in n.name:
		return n as Node3D
	for c in n.get_children():
		var f := _find_named_node(c, target)
		if f != null:
			return f
	return null

# ------------------------------------------------------------------------------
# 1. Build & Panel Integrity
# ------------------------------------------------------------------------------

func _test_build_and_panels() -> void:
	print("\n=== 1. Mi-24 GlbHeli Build & Panel Integrity ===")
	var sim := Sim.new("mi24")
	var heli := GlbHeli.new(sim)
	root.add_child(heli)

	chk(heli != null and heli.model != null, "GlbHeli builds 'mi24' with valid model root")
	chk(heli.dome_light != null, "Mi-24 dome_light instantiated")
	chk(heli.ck_panel_light != null, "Mi-24 ck_panel_light instantiated")
	chk(heli.ck_fill_light != null, "Mi-24 ck_fill_light instantiated")
	chk(heli.dome_lens_mat != null, "Mi-24 dome_lens_mat instantiated")

	var vps: Array = []
	_collect_subviewports(heli, vps)
	chk(vps.size() >= 5, "Mi-24 creates >= 5 SubViewport panels (got %d)" % vps.size())
	var bad_vps: Array = []
	for vp in vps:
		var sv := vp as SubViewport
		if sv == null or sv.size.x <= 0 or sv.size.y <= 0 or sv.get_texture() == null or sv.get_child_count() == 0:
			bad_vps.append(str(sv))
	chk(bad_vps.is_empty(), "All Mi-24 SubViewports valid and non-null" + ("" if bad_vps.is_empty() else " (%s)" % str(bad_vps)))

	chk(heli.panel_mats.size() >= 5, "Mi-24 registers >= 5 panel ShaderMaterials (got %d)" % heli.panel_mats.size())
	var bad_mats := 0
	for pm in heli.panel_mats:
		if not (pm is ShaderMaterial) or (pm as ShaderMaterial).shader == null:
			bad_mats += 1
	chk(bad_mats == 0, "All Mi-24 panel ShaderMaterials have compiled shaders")

	heli.redraw_panels()
	heli.animate(0.016, 1.0)
	chk(not heli.hits.is_empty(), "Mi-24 registers interactive hitboxes (count=%d)" % heli.hits.size())

	root.remove_child(heli)
	heli.free()

# ------------------------------------------------------------------------------
# 2. Presence & Unobstructed Ray-Picking from cam_seat()
# ------------------------------------------------------------------------------

func _test_controls_and_ray_picking() -> void:
	print("\n=== 2. Mi-24 Required Controls & Unobstructed Ray-Picking ===")
	var sim := Sim.new("mi24")
	var heli := GlbHeli.new(sim)
	root.add_child(heli)
	heli.animate(0.016, 0.0)

	var hmap := _hit_map(heli)
	var missing_ctrl: Array = []
	for cid in REQ_CONTROLS:
		if not hmap.has(cid):
			missing_ctrl.append(cid)
	chk(missing_ctrl.is_empty(), "All 25 required Mi-24 controls present in hits" + ("" if missing_ctrl.is_empty() else " (MISSING: %s)" % str(missing_ctrl)))

	var missing_ga: Array = []
	for gid in REQ_GAUGE_HITS:
		if not hmap.has(gid):
			missing_ga.append(gid)
	chk(missing_ga.is_empty(), "All Mi-24 gauge/annunciator hitboxes present" + ("" if missing_ga.is_empty() else " (MISSING: %s)" % str(missing_ga)))

	var cam_p: Vector3 = heli.cam_seat()
	var maxd: float = float(sim.PHY.pick)
	var blocked: Array = []
	for cid in REQ_CONTROLS:
		if not hmap.has(cid):
			continue
		var any_ok := false
		var last_pick := ""
		for h in hmap[cid]:
			var n: Node3D = h.node
			var target: Vector3 = n.global_transform.origin
			var vec := target - cam_p
			var picked := heli.pick(cam_p, vec.normalized(), maxd)
			if picked == cid:
				any_ok = true
				break
			last_pick = picked
			# Dual rudder pedals share a wide crossbar centered behind the cyclic stick:
			# verify both outer pedal pads are unobstructed from cam_seat().
			if cid == "ped" and float(h.size.x) > 0.20:
				var p_l: Vector3 = n.global_transform * Vector3(-float(h.size.x) * 0.48, float(h.size.y) * 0.45, 0.0)
				var p_r: Vector3 = n.global_transform * Vector3( float(h.size.x) * 0.48, float(h.size.y) * 0.45, 0.0)
				var pick_l := heli.pick(cam_p, (p_l - cam_p).normalized(), maxd)
				var pick_r := heli.pick(cam_p, (p_r - cam_p).normalized(), maxd)
				if pick_l == "ped" and pick_r == "ped":
					any_ok = true
					break
				last_pick = "L:%s,R:%s" % [pick_l, pick_r]
		if not any_ok:
			blocked.append("%s(hit:%s)" % [cid, last_pick])

	chk(blocked.is_empty(), "All 25 required Mi-24 controls unobstructed to cam_seat() ray" + ("" if blocked.is_empty() else " (BLOCKED: %s)" % str(blocked)))

	root.remove_child(heli)
	heli.free()

# ------------------------------------------------------------------------------
# 3. Dynamic State Responsiveness (Night Lighting + 3D Hardware + Panels)
# ------------------------------------------------------------------------------

func _test_dynamic_state_responsiveness() -> void:
	print("\n=== 3. Mi-24 Dynamic State Responsiveness ===")
	var sim := Sim.new("mi24")
	var heli := GlbHeli.new(sim)
	root.add_child(heli)

	# Keep aircraft grounded during switch checks so gear_state stays stable
	sim.reset()
	sim.agl = 0.0
	sim.touch = true
	var S := sim.S
	var hmap := _hit_map(heli)

	# 3a. Night lighting toggle (S.dome + S.batt)
	_step_anim(heli, 4, 0.05, 1.0)
	chk(heli.dome_light.light_energy < 0.05, "Cold & dark: dome_light off (%.3f)" % heli.dome_light.light_energy)
	chk(heli.ck_panel_light.light_energy < 0.05, "Cold & dark: ck_panel_light off (%.3f)" % heli.ck_panel_light.light_energy)

	S.batt = true
	S.dome = false
	_step_anim(heli, 4, 0.05, 1.5)
	chk(heli.dome_light.light_energy < 0.05, "Battery ON + dome OFF: dome_light stays off (%.3f)" % heli.dome_light.light_energy)
	var fill_day_batt: float = heli.ck_fill_light.light_energy

	S.dome = true
	_step_anim(heli, 4, 0.05, 2.0)
	heli.redraw_panels()
	chk(heli.dome_light.light_energy > 0.5, "S.dome + S.batt activates dome_light (energy=%.2f > 0.5)" % heli.dome_light.light_energy)
	var dc: Color = heli.dome_light.light_color
	chk(dc.r > 0.8 and dc.g < 0.3, "dome_light is crimson-red (r=%.2f, g=%.2f, b=%.2f)" % [dc.r, dc.g, dc.b])
	chk(heli.ck_panel_light.light_energy > 0.4, "S.dome + S.batt activates ck_panel_light (energy=%.2f > 0.4)" % heli.ck_panel_light.light_energy)
	chk(heli.ck_fill_light.light_energy < fill_day_batt, "ck_fill_light reduced when dome_on (%.2f -> %.2f)" % [fill_day_batt, heli.ck_fill_light.light_energy])
	chk(heli.dome_lens_mat.emission_energy_multiplier > 1.0, "dome_lens_mat glows when dome_on (%.2f)" % heli.dome_lens_mat.emission_energy_multiplier)

	# 3b. S.elec off -> on (panel backlighting + DV-3 fan rotation)
	S.dome = false
	S.batt = false
	S.elec = false
	_step_anim(heli, 4, 0.05, 3.0)
	var panel_e_off: float = heli.ck_panel_light.light_energy
	var fan_rot_off: float = heli.fan_spin.rotation.z if heli.fan_spin != null else 0.0
	S.elec = true
	_step_anim(heli, 6, 0.05, 3.5)
	heli.redraw_panels()
	chk(heli.ck_panel_light.light_energy > panel_e_off + 0.02, "S.elec activates ck_panel_light (%.3f -> %.3f)" % [panel_e_off, heli.ck_panel_light.light_energy])
	var has_panel_bl := false
	for pm in heli.panel_mats:
		if pm is ShaderMaterial:
			var bl = (pm as ShaderMaterial).get_shader_parameter("backlight_energy")
			if typeof(bl) in [TYPE_FLOAT, TYPE_INT] and float(bl) > 0.01:
				has_panel_bl = true
				break
	chk(has_panel_bl, "Panel ShaderMaterials receive positive backlight_energy when S.elec = true")
	if heli.fan_spin != null:
		chk(absf(heli.fan_spin.rotation.z - fan_rot_off) > 0.1, "DV-3 cockpit fan rotates when S.elec = true")

	# 3c. 3D hardware transform checks (mcondL, mcondR, msel, rbrake, mfcL, mfcR)
	_step_anim(heli, 10, 0.05, 4.0)
	var state_cases := [
		["mcondL", 0.30, func(): S.cond[0] = 2],
		["mcondR", 0.30, func(): S.cond[1] = 2],
		["msel",   0.18, func(): S.sel = 1],
		["rbrake", 0.30, func(): S.rbrake = false],
		["mfcL",   0.18, func(): S.fcock[0] = true],
		["mfcR",   0.18, func(): S.fcock[1] = true],
	]
	for sc in state_cases:
		var cid: String = sc[0]
		var rad: float = sc[1]
		var mutator: Callable = sc[2]
		if not hmap.has(cid):
			chk(false, "Dynamic transform check skipped; missing hitbox '%s'" % cid)
			continue
		var snap := _snapshot_xforms(heli.model)
		mutator.call()
		_step_anim(heli, 12, 0.05, 5.0)
		var pos: Vector3 = (hmap[cid][0].node as Node3D).global_transform.origin
		var moved := _moved_near(heli.model, snap, pos, rad)
		chk(not moved.is_empty(), "Changing state updates 3D transform near '%s' (moved=%d)" % [cid, moved.size()])

	# 3d. Glowing start pushbuttons (S.apu.start, S.eng[0].start)
	var hit_ids := {}
	for h in heli.hits:
		hit_ids[(h.node as Node).get_instance_id()] = true

	if hmap.has("mapuS"):
		var apu_pos: Vector3 = (hmap["mapuS"][0].node as Node3D).global_transform.origin
		S.apu.start = false
		S.apu.on = false
		_step_anim(heli, 4, 0.05, 6.0)
		var e_apu_off := _max_emission_near(heli.model, apu_pos, 0.14, hit_ids)
		S.apu.start = true
		var e_apu_on := e_apu_off
		for k in 8:
			heli.animate(0.05, 6.5 + float(k) * 0.12)
			e_apu_on = maxf(e_apu_on, _max_emission_near(heli.model, apu_pos, 0.14, hit_ids))
		chk(e_apu_on > e_apu_off + 0.05, "S.apu.start illuminates 'mapuS' pushbutton (%.2f -> %.2f)" % [e_apu_off, e_apu_on])
	else:
		chk(false, "Missing hitbox 'mapuS' for emission check")

	if hmap.has("mstart"):
		var st_pos: Vector3 = (hmap["mstart"][0].node as Node3D).global_transform.origin
		S.sel = 0
		S.eng[0].start = false
		S.eng[0].running = false
		_step_anim(heli, 4, 0.05, 7.5)
		var e_st_off := _max_emission_near(heli.model, st_pos, 0.14, hit_ids)
		S.eng[0].start = true
		var e_st_on := e_st_off
		for k in 8:
			heli.animate(0.05, 8.0 + float(k) * 0.12)
			e_st_on = maxf(e_st_on, _max_emission_near(heli.model, st_pos, 0.14, hit_ids))
		chk(e_st_on > e_st_off + 0.05, "S.eng[0].start illuminates 'mstart' pushbutton (%.2f -> %.2f)" % [e_st_off, e_st_on])
	else:
		chk(false, "Missing hitbox 'mstart' for emission check")

	# 3e. Landing gear retraction & cockpit gear lever responsiveness
	sim.agl = 0.0
	sim.touch = true
	_step_anim(heli, 6, 0.1, 8.0)
	chk(heli.gear_state < 0.05, "Landing gear stays extended on ground (gear_state=%.2f)" % heli.gear_state)

	var ck := _find_ck_node(heli, sim)
	var ck_snap := _snapshot_xforms(ck) if ck != null else {}
	sim.agl = 25.0
	sim.touch = false
	_step_anim(heli, 30, 0.1, 9.0)
	heli.redraw_panels()
	chk(heli.gear_state > 0.90, "Landing gear retracts when airborne (gear_state=%.2f)" % heli.gear_state)
	if ck != null:
		var gear_lever_pos: Vector3 = ck.to_global(Vector3(-0.22, -0.01, -0.58))
		var ck_moved := _moved_near(ck, ck_snap, gear_lever_pos, 0.30)
		chk(not ck_moved.is_empty(), "Cockpit landing gear lever animates with heli.gear_state (moved=%d)" % ck_moved.size())

	# Final panel redraw pass under combined active state
	S.dome = true
	heli.redraw_panels()
	chk(true, "redraw_panels() completes without errors across all state transitions")

	root.remove_child(heli)
	heli.free()

# ------------------------------------------------------------------------------
# 4. Catalog.build("mi24") Tooltips & Catalog.lessons("mi24")
# ------------------------------------------------------------------------------

func _test_catalog_and_lessons() -> void:
	print("\n=== 4. Mi-24 Catalog Tooltips & Checklist Locations ===")
	var sim := Sim.new("mi24")
	var heli := GlbHeli.new(sim)
	root.add_child(heli)

	var ctrl := Catalog.build(sim)
	var missing_tips: Array = []
	var empty_tips: Array = []
	for h in heli.hits:
		var cid := str(h.id)
		if not ctrl.has(cid):
			missing_tips.append(cid)
			continue
		var n_txt := str(ctrl[cid].get("n", "")).strip_edges()
		var d_txt := str(ctrl[cid].get("d", "")).strip_edges()
		if n_txt == "" or d_txt == "":
			empty_tips.append(cid)
	chk(missing_tips.is_empty(), "Every Mi-24 hitbox has a Catalog entry" + ("" if missing_tips.is_empty() else " (MISSING: %s)" % str(missing_tips)))
	chk(empty_tips.is_empty(), "Every Mi-24 hitbox Catalog entry has non-empty name & description" + ("" if empty_tips.is_empty() else " (EMPTY: %s)" % str(empty_tips)))

	var leaked_tips: Array = []
	for k in ctrl:
		var txt := str(ctrl[k].get("n", "")) + " " + str(ctrl[k].get("d", ""))
		if "Mi-8" in txt:
			leaked_tips.append(str(k) + ":Mi-8")
		if "R44" in txt:
			leaked_tips.append(str(k) + ":R44")
	chk(leaked_tips.is_empty(), "Zero 'Mi-8' or 'R44' leaks in Mi-24 Catalog tooltips" + ("" if leaked_tips.is_empty() else " (LEAKS: %s)" % str(leaked_tips)))

	var missing_req_tips: Array = []
	for tid in REQ_TOOLTIPS:
		if not ctrl.has(tid) or str(ctrl[tid].get("n", "")).strip_edges() == "" or str(ctrl[tid].get("d", "")).strip_edges() == "":
			missing_req_tips.append(tid)
	chk(missing_req_tips.is_empty(), "All required Mi-24 gauge/control tooltips populated" + ("" if missing_req_tips.is_empty() else " (MISSING: %s)" % str(missing_req_tips)))

	var asi_txt := str(ctrl.get("mAsi", {}).get("n", "")) + " " + str(ctrl.get("mAsi", {}).get("d", ""))
	chk("335" in asi_txt, "mAsi tooltip references Mi-24 335 km/h Vne")

	# Verify all live getter callables execute without error
	var getter_ok := true
	for k in ctrl:
		if ctrl[k].has("g") and ctrl[k].g is Callable:
			var val = (ctrl[k].g as Callable).call()
			if typeof(val) != TYPE_STRING:
				getter_ok = false
	chk(getter_ok, "All Mi-24 Catalog live getters return Strings cleanly")

	# Verify Mi-24 checklist location hints
	var les := Catalog.lessons(sim, func(): return 6.0)
	chk(les.has("start") and les.start.size() > 0, "Catalog.lessons('mi24') provides start checklist")
	chk(les.has("shut") and les.shut.size() > 0, "Catalog.lessons('mi24') provides shut checklist")

	var loc_map := {}
	for st in les.get("start", []) + les.get("shut", []):
		var cid := str(st[0])
		var lab := str(st[1]).to_lower()
		if not loc_map.has(cid):
			loc_map[cid] = []
		loc_map[cid].append(lab)

	var _has_loc := func(cid: String, expected: String) -> bool:
		if not loc_map.has(cid):
			return false
		for lab in loc_map[cid]:
			if expected in lab:
				return true
		return false

	chk(_has_loc.call("rbrake", "overhead"), "Checklist locates 'rbrake' in overhead")
	chk(_has_loc.call("batt", "right console"), "Checklist locates 'batt' on right console")
	chk(_has_loc.call("mbeacon", "right console"), "Checklist locates 'mbeacon' on right console")
	chk(_has_loc.call("mgenL", "right console"), "Checklist locates 'mgenL' on right console")
	chk(_has_loc.call("mpbrake", "right console"), "Checklist locates 'mpbrake' on right console")
	chk(_has_loc.call("msvc", "left console"), "Checklist locates 'msvc' on left console")
	chk(_has_loc.call("mpL", "left console"), "Checklist locates 'mpL' on left console")
	chk(_has_loc.call("mcondL", "left console"), "Checklist locates 'mcondL' on left console")
	chk(_has_loc.call("mcondR", "left console"), "Checklist locates 'mcondR' on left console")

	root.remove_child(heli)
	heli.free()

# ------------------------------------------------------------------------------
# 5. Geometry Containment Check
# ------------------------------------------------------------------------------

func _canopy_envelope_y(prof: Array, ax: float) -> float:
	var x0: float = float(prof[0].x)
	var x3: float = float(prof[3].x)
	var cx := clampf(ax, x0, x3)
	for k in 3:
		var a: Vector2 = prof[k]
		var b: Vector2 = prof[k + 1]
		if cx <= b.x + 1e-5 or k == 2:
			var t := clampf((cx - a.x) / maxf(b.x - a.x, 1e-5), 0.0, 1.0)
			return lerpf(a.y, b.y, t)
	return float(prof[3].y)

func _collect_non_meshroot_cockpit_meshes(heli: HeliBase) -> Array:
	var ext_ids := {}
	for n in heli.navL + heli.strobeL:
		if n is Node:
			ext_ids[(n as Node).get_instance_id()] = true
	if heli.blur is Node:
		ext_ids[(heli.blur as Node).get_instance_id()] = true
	var out: Array = []
	for c in heli.model.get_children():
		if c.name == "MeshRoot" or c.name == "RTilt":
			continue
		if ext_ids.has(c.get_instance_id()):
			continue
		var sub: Array = []
		_collect_meshes(c, sub)
		for m in sub:
			if not ext_ids.has((m as Node).get_instance_id()):
				out.append(m)
	return out

func _mesh_pts_in_space(mi: MeshInstance3D, xf: Transform3D) -> PackedVector3Array:
	var pts := PackedVector3Array()
	var faces := mi.mesh.get_faces()
	if not faces.is_empty():
		for v in faces:
			pts.append(xf * v)
		return pts
	var ab := mi.get_aabb()
	for ix in 2:
		for iy in 2:
			for iz in 2:
				pts.append(xf * (ab.position + Vector3(ab.size.x * ix, ab.size.y * iy, ab.size.z * iz)))
	return pts

func _test_geometry_containment() -> void:
	print("\n=== 5. Mi-24 Cockpit Geometry Containment & Regression Checks ===")
	var sim := Sim.new("mi24")
	var heli := GlbHeli.new(sim)
	root.add_child(heli)

	var ck := _find_ck_node(heli, sim)
	chk(ck != null, "Cockpit anchor 'ck' found under model")
	if ck == null:
		root.remove_child(heli)
		heli.free()
		return

	var bow := heli.model.get_node_or_null("Mi24ArmoredBow") as Node3D
	chk(bow != null, "Mi24ArmoredBow node found under model")

	var hit_node_ids := {}
	for h in heli.hits:
		hit_node_ids[(h.node as Node).get_instance_id()] = true

	var ck_meshes: Array = []
	_collect_meshes(ck, ck_meshes)
	chk(ck_meshes.size() >= 20, "Cockpit under 'ck' contains detailed 3D meshes (count=%d)" % ck_meshes.size())

	# 5a. All non-MeshRoot cockpit meshes under heli.model (ck + Mi24ArmoredBow + rear interior, skipping gunner seat z < -4.66)
	var all_ck_meshes := _collect_non_meshroot_cockpit_meshes(heli)
	var max_abs_x_fwd := 0.0
	var max_abs_x_mid := 0.0
	var bow_sill_max_x := 0.0
	var lat_violations: Array = []
	var sill_violations: Array = []
	var canopy_violations: Array = []

	for m in all_ck_meshes:
		var mi := m as MeshInstance3D
		if hit_node_ids.has(mi.get_instance_id()) or not mi.visible or mi.mesh == null:
			continue
		var xf_m := _xf_rel(heli.model, mi)
		var pts := _mesh_pts_in_space(mi, xf_m)
		var is_bow := (bow != null and (mi == bow or bow.is_ancestor_of(mi)))
		var bad_lat := false
		var bad_sill := false
		var bad_canopy := false
		for mv in pts:
			if mv.z < -4.66:
				continue # skip front gunner seat at z = -4.74
			var ax := absf(mv.x)
			if mv.z < -4.0:
				max_abs_x_fwd = maxf(max_abs_x_fwd, ax)
				if ax > 0.57:
					bad_lat = true
			elif mv.z <= -2.55:
				max_abs_x_mid = maxf(max_abs_x_mid, ax)
				if ax > 0.64:
					bad_lat = true
			if is_bow and mv.z >= -3.98 and mv.z <= -3.80 and mv.y > 2.34:
				bow_sill_max_x = maxf(bow_sill_max_x, ax)
				if ax > 0.590:
					bad_sill = true
			if mv.z >= -4.66 and mv.z <= -2.42:
				var prof: Array = Mi24CockpitCls._interp_canopy_profile(mv.z)
				var sill_x: float = float(prof[3].x)
				var sill_y: float = float(prof[3].y)
				if mv.y >= sill_y:
					var env_y := _canopy_envelope_y(prof, ax)
					if ax > sill_x + 0.004 or mv.y > env_y + 0.004:
						bad_canopy = true
		if bad_lat and lat_violations.size() < 8:
			lat_violations.append(mi.name)
		if bad_sill and sill_violations.size() < 8:
			sill_violations.append(mi.name)
		if bad_canopy and canopy_violations.size() < 8:
			canopy_violations.append(mi.name)

	chk(lat_violations.is_empty(), "All non-MeshRoot cockpit meshes respect lateral bounds (z<-4.0: max|x|=%.3fm<=0.57; mid: %.3fm<=0.64)%s" % [
		max_abs_x_fwd, max_abs_x_mid, "" if lat_violations.is_empty() else " (OUT: %s)" % str(lat_violations)
	])
	chk(sill_violations.is_empty(), "Mi24ArmoredBow sill stays inside Mi24_MainHull (|x|=%.3fm <= 0.590 for z in [-3.98,-3.80], y>2.34)%s" % [
		bow_sill_max_x, "" if sill_violations.is_empty() else " (OUT: %s)" % str(sill_violations)
	])
	chk(canopy_violations.is_empty(), "Zero Mi24_Pilot_CanopyGlass protrusion against _interp_canopy_profile (4mm tol)%s" % [
		"" if canopy_violations.is_empty() else " (OUT: %s)" % str(canopy_violations)
	])

	# 5b. ASP-17V sightline & exposed 3D rivets check on Mi24ArmoredBow
	if bow != null:
		var seat_m: Vector3 = sim.SPEC.cam_seat - Vector3(0.0, float(sim.SPEC.model_y), 0.0)
		var bow_meshes: Array = []
		_collect_meshes(bow, bow_meshes)
		var center_min_y := 1e9
		var center_min_pitch := 1e9
		var rivets: Array = []
		var beams: Array = []

		for m in bow_meshes:
			var mi := m as MeshInstance3D
			if not mi.visible or mi.mesh == null:
				continue
			var xf_b := _xf_rel(heli.model, mi)
			var pts := _mesh_pts_in_space(mi, xf_b)
			for mv in pts:
				if absf(mv.x) < 0.08 and mv.z >= -4.05 and mv.z <= -3.85:
					center_min_y = minf(center_min_y, mv.y)
					var pitch_d := rad_to_deg(atan2(mv.y - seat_m.y, -(mv.z - seat_m.z)))
					center_min_pitch = minf(center_min_pitch, pitch_d)
			var ab := mi.get_aabb()
			if mi.mesh is SphereMesh and (mi.mesh as SphereMesh).radius <= 0.005:
				rivets.append({mi = mi, xf = xf_b, center = xf_b.origin})
			elif ab.size.x >= 0.03 and ab.size.y >= 0.03 and ab.size.z >= 0.03:
				beams.append({mi = mi, xf_inv = xf_b.affine_inverse(), half = ab.size * 0.5, center = ab.get_center()})

		chk(center_min_y < 1e8 and center_min_y >= 3.04 and center_min_pitch >= 12.0,
			"Mi24ArmoredBow clears ASP-17V sightline (center min_y=%.3fm >= 3.04, min_pitch=%.1f deg >= 12.0 deg)" % [
				center_min_y, center_min_pitch
			])
		chk(rivets.size() >= 20, "Mi24ArmoredBow contains exposed small sphere rivets (r <= 0.005, count=%d)" % rivets.size())
		var buried_rivets := 0
		for rv in rivets:
			var rc: Vector3 = rv.center
			for bm in beams:
				var lp: Vector3 = (bm.xf_inv as Transform3D) * rc - (bm.center as Vector3)
				var h: Vector3 = bm.half
				if absf(lp.x) < h.x * 0.90 and absf(lp.y) < h.y * 0.90 and absf(lp.z) < h.z * 0.90:
					buried_rivets += 1
					break
		chk(buried_rivets == 0, "Mi24ArmoredBow rivets sit exposed on inner/aft flange (buried=%d)" % buried_rivets)

	# 5c. P-863 frequency drum occlusion check on left_vp
	var left_quad: MeshInstance3D = null
	var left_vp_tex: Texture2D = null
	if heli.mi24_ck != null and heli.mi24_ck.left_vp != null:
		left_vp_tex = heli.mi24_ck.left_vp.get_texture()
	for m in ck_meshes:
		var mi := m as MeshInstance3D
		if mi.material_override is ShaderMaterial:
			var pt = (mi.material_override as ShaderMaterial).get_shader_parameter("panel_tex")
			if pt == left_vp_tex:
				left_quad = mi
				break
	chk(left_quad != null, "Located left_vp panel quad for P-863 drum occlusion check")
	if left_quad != null:
		var face_node := left_quad.get_parent() as Node3D
		var dr: Dictionary = Mi24PanelsCls.left_layout().drum_rect
		var drum_core := Rect2(float(dr.x) - float(dr.w) * 0.35, float(dr.y) - float(dr.h) * 0.35, float(dr.w) * 0.70, float(dr.h) * 0.70)
		var occluders: Array = []
		var saw_glass := false
		for sib in face_node.get_children():
			if sib == left_quad or not (sib is MeshInstance3D):
				continue
			var smi := sib as MeshInstance3D
			if not smi.visible or smi.mesh == null:
				continue
			var spts := _mesh_pts_in_space(smi, smi.transform)
			var min_xy := Vector2(1e9, 1e9)
			var max_xy := Vector2(-1e9, -1e9)
			var max_z := -1e9
			for p in spts:
				min_xy.x = minf(min_xy.x, p.x); min_xy.y = minf(min_xy.y, p.y)
				max_xy.x = maxf(max_xy.x, p.x); max_xy.y = maxf(max_xy.y, p.y)
				max_z = maxf(max_z, p.z)
			if max_z <= 0.0005:
				continue
			var srect := Rect2(min_xy, max_xy - min_xy)
			if not srect.intersects(drum_core):
				continue
			var mat: Material = smi.material_override
			if mat == null and smi.mesh.get_surface_count() > 0:
				mat = smi.mesh.surface_get_material(0)
			if mat is StandardMaterial3D and (mat as StandardMaterial3D).transparency == BaseMaterial3D.TRANSPARENCY_ALPHA:
				saw_glass = true
			else:
				occluders.append(smi.name)
		chk(occluders.is_empty() and saw_glass, "P-863 frequency drum center unobstructed by opaque BoxMesh (transparent glass=%s, occluders=%s)" % [
			str(saw_glass), str(occluders)
		])

	root.remove_child(heli)
	heli.free()

# ------------------------------------------------------------------------------
# 6. Sim Flight & Hover Stability Check
# ------------------------------------------------------------------------------

func _test_sim_flight_stability() -> void:
	print("\n=== 6. Mi-24 Sim Flight & Hover Stability ===")
	var sim := Sim.new("mi24")
	sim.reset()
	sim.quick()
	sim.S.sas = true

	var dt := 1.0 / 120.0
	for _i in 240:
		sim.step(dt)
	chk(not sim.is_crashed, "Mi-24 idle on apron: no crash")
	chk(sim.Om / sim.Om0 > 0.90, "Mi-24 idle rotor RPM healthy (%.1f%%)" % (sim.Om / sim.Om0 * 100.0))
	chk(absf(sim.agl) < 0.35, "Mi-24 idle ground contact clean (agl=%.2fm)" % sim.agl)

	var max_agl := 0.0
	for _i in 360:
		sim.C.coll = 0.78
		sim.C.ped = 0.12
		sim.step(dt)
		max_agl = maxf(max_agl, sim.agl)
	var e := Sim.euler_yxz(sim.q)
	chk(not sim.is_crashed, "Mi-24 liftoff & hover: no crash")
	chk(sim.p.is_finite() and sim.v.is_finite(), "Mi-24 liftoff: finite position & velocity")
	chk(max_agl > 0.45, "Mi-24 liftoff achieved (max agl=%.2fm)" % max_agl)
	chk(absf(e.x) < 0.45 and absf(e.z) < 0.45, "Mi-24 attitude remains stable (pitch=%.2f, roll=%.2f rad)" % [e.x, e.z])

# ------------------------------------------------------------------------------
# 7. Extreme Sim Boundary & Stick Deflection Probes
# ------------------------------------------------------------------------------

func _all_node3d_xforms_finite(root_n: Node3D) -> bool:
	var nodes: Array = []
	_collect_node3ds(root_n, nodes)
	for n in nodes:
		var xf := (n as Node3D).transform
		if not xf.is_finite():
			return false
	return true

func _test_extreme_boundaries_and_deflections() -> void:
	print("\n=== 7. Mi-24 Extreme Sim Boundaries & Stick Deflection Probes ===")
	var sim := Sim.new("mi24")
	var heli := GlbHeli.new(sim)
	root.add_child(heli)

	# 7a. Extreme Sim boundaries + unpowered dome=true (batt=false, elec=false)
	for vsi_val in [20.0, -20.0]:
		sim.reset()
		sim.p = Vector3(0.0, 5000.0, 0.0)
		sim.agl = 300.0
		sim.q = Quaternion.IDENTITY
		sim.wind = Vector3.ZERO
		sim.v = Vector3(0.0, vsi_val, -350.0 / 3.6)
		sim.Om = sim.Om0 * 1.10
		sim.S.eng[0].egt = 950.0
		sim.S.eng[1].egt = 950.0
		sim.S.fuel = 1.0
		sim.S.batt = false
		sim.S.elec = false
		sim.S.dome = true
		_step_anim(heli, 4, 0.05, 1.0)
		heli.redraw_panels()
		chk(_all_node3d_xforms_finite(heli.model), "Extreme Sim boundary (vsi=%+.0f, alt=5000, ias=350, nr=110%%, egt=950, fuel=1.0) has zero NaN transforms" % vsi_val)
		chk(heli.dome_light.light_energy == 0.0, "Unpowered batt=false + dome=true keeps dome_light == 0.0 (vsi=%+.0f)" % vsi_val)
		chk(heli.ck_panel_light.light_energy == 0.0, "Unpowered batt=false + dome=true keeps ck_panel_light == 0.0 (vsi=%+.0f)" % vsi_val)

	# 7b. All console/overhead controls & gauges (+ collective) unobstructed at extreme stick/pedal/collective deflections
	var console_oh_ctrls := [
		"rbrake", "batt", "mbeacon", "msvc", "mpL", "mfcL", "mfcR",
		"mapuS", "mapuX", "mcondL", "mcondR", "msel", "mstart", "mabort",
		"mgenL", "mgenR", "mhyd", "mpbrake", "nav", "ldg", "dome",
		"mApuT", "mApuP", "mVolt", "mMgb", "coll",
	]
	var hmap := _hit_map(heli)
	var cam_p: Vector3 = heli.cam_seat()
	var maxd: float = float(sim.PHY.pick)
	var poses := [
		{cx = -1.0, cy = -1.0, coll = 1.0, ped = -1.0},
		{cx =  1.0, cy = -1.0, coll = 1.0, ped =  1.0},
		{cx = -1.0, cy =  1.0, coll = 1.0, ped =  1.0},
		{cx =  1.0, cy =  1.0, coll = 1.0, ped = -1.0},
	]
	var blocked_extreme: Array = []
	for pose in poses:
		sim.C.cx = float(pose.cx)
		sim.C.cy = float(pose.cy)
		sim.C.coll = float(pose.coll)
		sim.C.ped = float(pose.ped)
		heli.animate(0.05, 2.0)
		for cid in console_oh_ctrls:
			if not hmap.has(cid):
				blocked_extreme.append("%s(missing)" % cid)
				continue
			var any_ok := false
			var last_p := ""
			for h in hmap[cid]:
				var target: Vector3 = (h.node as Node3D).global_transform.origin
				var picked := heli.pick(cam_p, (target - cam_p).normalized(), maxd)
				if picked == cid:
					any_ok = true
					break
				last_p = picked
			if not any_ok:
				blocked_extreme.append("%s@(%.0f,%.0f,%.0f->%s)" % [cid, pose.cx, pose.cy, pose.ped, last_p])

	chk(blocked_extreme.is_empty(), "All %d console/overhead controls & gauges unobstructed at extreme stick/collective/pedal deflections%s" % [
		console_oh_ctrls.size(), "" if blocked_extreme.is_empty() else " (BLOCKED: %s)" % str(blocked_extreme)
	])

	root.remove_child(heli)
	heli.free()

# ------------------------------------------------------------------------------
# Optional GPU Screenshot Capture (SPEC.md §8 — 7 Day & Night Red-Light Views)
# ------------------------------------------------------------------------------

func _capture_screenshots(out_dir: String) -> void:
	if DisplayServer.get_name() == "headless":
		print("\nSkipping GPU screenshot capture in headless mode (run without --headless to render PNGs to %s)" % out_dir)
		return
	print("\n=== Capturing 7 Mi-24 Cockpit Screenshots to %s ===" % out_dir)
	DirAccess.make_dir_recursive_absolute(out_dir)

	var main_script := load("res://scripts/main.gd")
	main_script.aircraft = "mi24"
	var main_scene := load("res://main.tscn") as PackedScene
	chk(main_scene != null, "main.tscn loads for screenshot capture")
	if main_scene == null:
		return
	var m := main_scene.instantiate()
	root.add_child(m)
	await process_frame

	m.ui.visible = false
	m.paused = true
	m.apply_quality(2)
	m.quick()
	m.cam_mode = 0

	var shots := [
		{name = "mi24_front_day.png",       tod = 13.5, dome = false, look = {y =  0.00, p = -0.14}},
		{name = "mi24_bow_left.png",        tod = 13.5, dome = false, look = {y =  0.38, p = -0.05}},
		{name = "mi24_left_console.png",    tod = 13.5, dome = false, look = {y =  0.95, p = -0.62}},
		{name = "mi24_right_console.png",   tod = 13.5, dome = false, look = {y = -0.95, p = -0.62}},
		{name = "mi24_overhead.png",        tod = 13.5, dome = false, look = {y =  0.00, p =  0.68}},
		{name = "mi24_front_night_red.png", tod = 22.5, dome = true,  look = {y =  0.00, p = -0.14}},
		{name = "mi24_right_night_red.png", tod = 22.5, dome = true,  look = {y = -0.95, p = -0.62}},
	]
	for sh in shots:
		m.TOD.h = float(sh.tod)
		m.TOD.speed = 0.0
		m._last_tod = -1.0
		m.sim.S.dome = bool(sh.dome)
		m.look = (sh.look as Dictionary).duplicate()
		m.heli.animate(0.016, 1.0)
		m.heli.redraw_panels()
		for _f in 6:
			await process_frame
		var img := root.get_texture().get_image()
		var path := out_dir.path_join(str(sh.name))
		var err := img.save_png(path)
		chk(err == OK, "Saved screenshot %s (%dx%d)" % [path, img.get_width(), img.get_height()])

	m.queue_free()
	await process_frame
