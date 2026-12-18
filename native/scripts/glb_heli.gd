class_name GlbHeli extends HeliBase
## Loads a Blender-exported .glb exterior model (res://models/<id>.glb), wires its named rotor/gear/glass nodes,
## and installs a tailored interactive 3D cockpit (gauges/MFDs, clickable switches, cyclic, collective, pedals).

var spec: Dictionary
var rTilt: Node3D
var rSpin: Node3D
var trSpin: Node3D
var blur: MeshInstance3D
var gear_nodes: Array = []
var gear_state := 0.0   # 0 = down, 1 = retracted (Mi-24)

var cyc: Node3D; var col: Node3D; var grip: Node3D; var peds: Array = []
var sw_nodes: Array = []
var panel_vp: SubViewport
var pdraw: Gauges
var navL: Array = []; var strobeL: Array = []; var ldg: SpotLight3D
var ang := 0.0; var tra := 0.0

func _init(s: Sim) -> void:
	sim = s
	spec = s.SPEC
	_init_mats()
	name = spec.short
	model = Node3D.new()
	model.position.y = float(spec.model_y)
	add_child(model)
	_load_glb()
	_setup_lights()
	_build_cockpit()

func _load_glb() -> void:
	var path: String = spec.model_path
	var scene_root: Node3D = null
	if FileAccess.file_exists(path):
		var bytes := FileAccess.get_file_as_bytes(path)
		if bytes.size() > 0:
			var gltf := GLTFDocument.new()
			var state := GLTFState.new()
			var err := gltf.append_from_buffer(bytes, "", state)
			if err == OK:
				var gen := gltf.generate_scene(state)
				if gen is Node3D:
					scene_root = gen
	if scene_root == null and ResourceLoader.exists(path):
		var packed = ResourceLoader.load(path)
		if packed is PackedScene:
			scene_root = packed.instantiate()
	if scene_root == null:
		push_warning("GlbHeli: model not found yet at " + path)
		scene_root = Node3D.new()
	scene_root.name = "MeshRoot"
	model.add_child(scene_root)

	# Wire named sub-trees exported from Blender
	var mr := _find_node(scene_root, "MainRotorHub")
	if mr != null:
		var mr_parent := mr.get_parent()
		var mr_pos := mr.position
		var mr_rot := mr.rotation
		rTilt = Node3D.new(); rTilt.name = "RTilt"; rTilt.position = mr_pos; rTilt.rotation = mr_rot
		mr_parent.add_child(rTilt)
		rSpin = Node3D.new(); rSpin.name = "RSpin"
		rTilt.add_child(rSpin)
		mr_parent.remove_child(mr)
		mr.owner = null
		mr.position = Vector3.ZERO; mr.rotation = Vector3.ZERO
		rSpin.add_child(mr)
		blur = blur_disk(sim.R * 0.99, rTilt)
		blur.position.y = 0.06
	else:
		rTilt = grp(model, 0, sim.HUB.y - float(spec.model_y), 0)
		rSpin = grp(rTilt)
		blur = blur_disk(sim.R * 0.99, rTilt)

	var tr := _find_node(scene_root, "TailRotorHub")
	if tr != null:
		trSpin = tr
	else:
		trSpin = grp(model, sim.TRP.x, sim.TRP.y - float(spec.model_y), sim.TRP.z)

	# Collect retractable gear nodes (Mi-24)
	for gn in ["GearNose", "GearLeft", "GearRight"]:
		var g := _find_node(scene_root, gn)
		if g != null:
			gear_nodes.append({node = g, base_pos = g.position, base_rot = g.rotation, name = gn})

	# Tune glass & exterior materials for crisp realistic PBR look in Godot
	_tune_materials(scene_root)

func _find_node(n: Node, target: String) -> Node3D:
	if n.name == target or n.name.begins_with(target + ".") or n.name.begins_with(target + "_"):
		if n is Node3D: return n
	for c in n.get_children():
		var f := _find_node(c, target)
		if f != null: return f
	return null

func _tune_materials(n: Node) -> void:
	if n is MeshInstance3D:
		var mi := n as MeshInstance3D
		var lname := mi.name.to_lower()
		var is_glass := ("glass" in lname) or ("canopy" in lname) or ("window" in lname)
		if is_glass:
			var g := StandardMaterial3D.new()
			g.albedo_color = Color(0.14, 0.22, 0.27, 0.34)
			g.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
			g.roughness = 0.04; g.metallic = 0.25; g.metallic_specular = 1.0
			g.cull_mode = BaseMaterial3D.CULL_BACK
			mi.material_override = g
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		else:
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	for c in n.get_children():
		_tune_materials(c)

func _setup_lights() -> void:
	var lt := func(c: Color, pos: Vector3, r := 0.04) -> MeshInstance3D:
		return mk(Gfx.sphere(r, 10, 6), Gfx.unshaded(c, 5.0), pos.x, pos.y, pos.z, null, false)
	var span := 1.0
	var nose_z := -2.4
	var tail_z := float(sim.TRP.z) + 0.15
	var top_y := float(sim.HUB.y - float(spec.model_y)) - 0.35
	match spec.id:
		"r22": span = 0.58; nose_z = -1.95
		"r66": span = 0.72; nose_z = -2.45
		"bell407": span = 0.85; nose_z = -2.95
		"h135": span = 0.92; nose_z = -3.15
		"mi24": span = 3.25; nose_z = -6.8
		"mi35": span = 2.65; nose_z = -6.8
		"ah64": span = 2.55; nose_z = -6.2
		"ah1": span = 1.62; nose_z = -5.6
	navL = [
		lt.call(Color(1, 0.12, 0.12), Vector3(-span, 1.35, -0.5), 0.035),
		lt.call(Color(0.12, 1, 0.24), Vector3(span, 1.35, -0.5), 0.035),
		lt.call(Color(0.96, 0.96, 1.0), Vector3(0.0, top_y * 0.72, tail_z), 0.035)
	]
	strobeL = [lt.call(Color(1, 0.08, 0.06), Vector3(0.0, top_y * 0.95, tail_z - 0.25), 0.045)]
	ldg = SpotLight3D.new()
	ldg.light_color = Color("fff3dc"); ldg.light_energy = 0.0; ldg.spot_range = 280.0; ldg.spot_angle = 20.0
	ldg.position = Vector3(0.0, 0.65, nose_z)
	model.add_child(ldg)
	ldg.look_at_from_position(ldg.position, Vector3(0.0, -2.5, nose_z - 14.0))

func _build_cockpit() -> void:
	# Position cockpit cluster relative to pilot eye seat so 1st-person view is always framed cleanly
	var seat: Vector3 = spec.cam_seat - Vector3(0, float(spec.model_y), 0)
	var style: String = spec.cockpit_style
	var is_sov := style == "soviet_attack"
	var is_sov_glass := style == "soviet_glass"
	var is_us_atk := style == "us_attack"
	var panel_mat: Material = M.crinkle
	if is_sov:
		var pc := M.crinkle.duplicate() as StandardMaterial3D
		pc.albedo_color = Color("3a5e62")
		panel_mat = pc
	elif is_us_atk or is_sov_glass:
		var pc := M.crinkle.duplicate() as StandardMaterial3D
		pc.albedo_color = Color("181a1d")
		panel_mat = pc

	# Center cockpit instrument console cleanly inside cabin so it never clips through curved side glazing
	var ck := grp(model, 0.0, seat.y - 0.46, seat.z)
	var pw := 0.50 if spec.id in ["r22", "r66", "ah1", "ah64", "mi24", "mi35"] else 0.62
	var ph := 0.30 if spec.id == "r22" else 0.34
	var panel := grp(ck, 0.0, 0.24, -0.58)
	panel.rotation.x = -0.24
	pdraw = FleetPanel.new()
	pdraw.heli = self
	pdraw.PS = 1100.0
	panel_vp = panel_quad(pw, ph, 1100.0, panel, pdraw)
	mk(rbox(pw + 0.04, ph + 0.04, 0.10, 0.016), panel_mat, 0, 0, -0.052, panel, false)
	mk(rbox(pw + 0.07, 0.022, 0.16, 0.010), M.crinkle, 0, ph * 0.5 + 0.018, 0.02, panel, false)

	# HUD combiner glass for attack helicopters (AH-64, AH-1, Mi-24, Mi-35)
	if is_us_atk or is_sov or is_sov_glass:
		var hud_g := StandardMaterial3D.new()
		hud_g.albedo_color = Color(0.22, 0.92, 0.46, 0.09)
		hud_g.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		hud_g.roughness = 0.02; hud_g.metallic = 0.15; hud_g.cull_mode = BaseMaterial3D.CULL_DISABLED
		var hg := grp(panel, 0, ph * 0.5 + 0.09, 0.03)
		hg.rotation.x = 0.36
		mk(Gfx.box(0.15, 0.11, 0.003), hud_g, 0, 0, 0, hg, false)
		mk(Gfx.box(0.006, 0.115, 0.008), M.black, -0.076, 0, 0, hg, false)
		mk(Gfx.box(0.006, 0.115, 0.008), M.black, 0.076, 0, 0, hg, false)

	# Clickable switch row on lower panel edge
	var sw_defs: Array
	if sim.IS_TURBINE:
		sw_defs = [
			["rbrake", -0.27, func(): return sim.S.rbrake],
			["batt", -0.20, func(): return sim.S.batt],
			["msvc", -0.13, func(): return sim.S.svc],
			["mfcL", -0.06, func(): return sim.S.fcock[0]],
			["mapuS", 0.01, func(): return sim.S.apu.on or sim.S.apu.start],
			["mstart", 0.08, func(): return sim.S.eng[sim.S.sel].running or sim.S.eng[sim.S.sel].start],
			["mcondL", 0.15, func(): return sim.S.cond[0] >= 2],
			["mhyd", 0.22, func(): return sim.S.hyd],
			["ldg", 0.28, func(): return sim.S.ldg]
		]
	else:
		sw_defs = [
			["rbrake", -0.27, func(): return sim.S.rbrake],
			["fuelV", -0.20, func(): return sim.S.fuelV],
			["batt", -0.13, func(): return sim.S.batt],
			["mix", -0.06, func(): return sim.S.mix],
			["key", 0.01, func(): return sim.S.key >= 3],
			["clutch", 0.08, func(): return sim.S.clutch],
			["gov", 0.15, func(): return sim.S.gov],
			["nav", 0.22, func(): return sim.S.nav],
			["ldg", 0.28, func(): return sim.S.ldg]
		]
	for sd in sw_defs:
		var sx: float = float(sd[1]) * (pw / 0.72)
		var sp := grp(panel, sx, -ph * 0.36, 0.004)
		mk(Gfx.cyl(0.007, 0.007, 0.007, 12), M.chrome, 0, 0, 0.004, sp, false).rotation.x = PI / 2
		var lev := grp(sp, 0, 0, 0.007)
		mk(Gfx.cyl(0.0028, 0.0032, 0.020, 8), M.chrome, 0, 0, 0.010, lev, false).rotation.x = PI / 2
		mk(Gfx.sphere(0.004, 8, 4), M.red if sd[0] in ["rbrake", "mfcL", "clutch"] else M.chrome, 0, 0, 0.020, lev, false)
		sw_nodes.append([lev, sd[2]])
		hit(sd[0], Vector3(0.045, 0.045, 0.035), 0, 0, 0.018, sp)

	# Cyclic stick, collective lever, and anti-torque pedals aligned to pilot seat X
	var px_off := seat.x
	cyc = grp(ck, px_off, -0.14, -0.28)
	mk(Gfx.cyl(0.015, 0.018, 0.34, 10), M.black, 0, 0.17, 0, cyc, false)
	mk(rbox(0.038, 0.10, 0.044, 0.014), M.rubber, 0, 0.37, 0, cyc, false)
	hit("cyc", Vector3(0.10, 0.18, 0.10), 0, 0.34, 0, cyc)

	col = grp(ck, px_off - 0.24, -0.06, 0.04)
	mk(Gfx.cyl(0.014, 0.017, 0.44, 10), M.black, 0, 0, -0.22, col, false).rotation.x = PI / 2
	grip = grp(col, 0, 0, -0.46)
	mk(Gfx.cyl(0.022, 0.022, 0.11, 14), M.rubber, 0, 0, 0, grip, false).rotation.x = PI / 2
	hit("coll", Vector3(0.08, 0.08, 0.32), 0, 0, -0.24, col)
	hit("twist", Vector3(0.08, 0.08, 0.14), 0, 0, -0.46, col)

	for px in [px_off - 0.12, px_off + 0.12]:
		var p := mk(rbox(0.075, 0.11, 0.020, 0.006), M.rubber, px, -0.10, -0.62, ck, false)
		p.rotation.x = -0.45
		peds.append(p)
	hit("ped", Vector3(0.30, 0.13, 0.08), px_off, -0.10, -0.62, ck)

func animate(dt: float, t: float) -> void:
	var F := sim; var S := sim.S; var C := sim.C
	var rr := F.Om / F.Om0
	ang += F.Om * dt
	tra += F.Om * float(spec.tr_ratio) * dt
	if rSpin:
		rSpin.rotation.y = ang * F.DIR
	if rTilt:
		rTilt.rotation = Vector3(-F.a1, 0, -F.b1)
	if trSpin:
		trSpin.rotation.x = tra
	if blur:
		(blur.material_override as StandardMaterial3D).albedo_color.a = U.sstep(0.25, 0.90, rr) * 0.45

	# Retractable landing gear animation (Mi-24)
	if spec.retract_gear and not gear_nodes.is_empty():
		var want := 1.0 if (F.agl > 6.0 and not F.touch) else 0.0
		gear_state = move_toward(gear_state, want, dt * 0.45)
		for g in gear_nodes:
			var n: Node3D = g.node
			var bp: Vector3 = g.base_pos
			var br: Vector3 = g.base_rot
			if g.name == "GearNose":
				n.rotation = br + Vector3(-1.35 * gear_state, 0, 0)
				n.position = bp + Vector3(0, 0.42 * gear_state, 0.35 * gear_state)
			else:
				var sd := 1.0 if bp.x > 0 else -1.0
				n.rotation = br + Vector3(0, 0, sd * 1.38 * gear_state)
				n.position = bp + Vector3(-sd * 0.48 * gear_state, 0.55 * gear_state, 0)

	# Cockpit controls
	if cyc: cyc.rotation = Vector3(-C.cy * 0.20, 0, -C.cx * 0.18)
	if col: col.rotation.x = C.coll * 0.30 - 0.08
	if grip: grip.rotation.z = (S.twist if F.IS_TURBINE else S.thr) * 1.1
	if peds.size() == 2:
		peds[0].position.z = -0.78 + C.ped * 0.06
		peds[1].position.z = -0.78 - C.ped * 0.06
	for sw in sw_nodes:
		sw[0].rotation.x = -0.55 if sw[1].call() else 0.55

	# Exterior lights
	var el: bool = S.elec
	for l in navL: l.visible = el and S.nav
	var b_on: bool = S.get("beacon", false) or S.get("strobe", false)
	for l in strobeL: l.visible = el and b_on and fmod(t * 1.15, 1.0) < 0.10
	if ldg: ldg.light_energy = 7.0 if (el and S.ldg) else 0.0

func redraw_panels() -> void:
	if panel_vp and pdraw:
		panel_vp.render_target_update_mode = SubViewport.UPDATE_ONCE
		pdraw.queue_redraw()

func cam_seat() -> Vector3:
	return spec.cam_seat

# ------------------------------------------------------------------ tailored glass / analog cockpit panel painter
class FleetPanel extends Gauges:
	func _draw() -> void:
		var h: GlbHeli = heli
		var F: Sim = h.sim
		var S: Dictionary = F.S
		var el: bool = S.elec
		var style: String = h.spec.cockpit_style
		var is_sov := style == "soviet_attack"
		var is_sov_glass := style == "soviet_glass"
		var is_atk := style == "us_attack" or is_sov_glass
		var is_glass := style == "west_glass" or is_atk
		var is_metric: bool = bool(h.spec.metric)
		var bgc := Color("34585c") if is_sov else (Color("15171a") if is_atk else Color("1f2328"))
		draw_rect(Rect2(Vector2.ZERO, size), bgc)

		var e := Sim.euler_yxz(F.q)
		var hdg := fposmod(-rad_to_deg(e.y), 360.0)
		var vb := F.q.inverse() * (F.v - F.wind)
		var ias_kt := maxf(0.0, -vb.z * 1.944)
		var ias_kmh := maxf(0.0, -vb.z * 3.6)
		var alt_ft := maxf(0.0, F.p.y * 3.281)
		var alt_m := maxf(0.0, F.p.y)
		var vs_fpm := F.v.y * 196.85
		var vs_ms := F.v.y
		var nr := F.Om / F.Om0 * 100.0

		if is_glass:
			# Dual modern MFD glass displays (PFD left + Engine/Systems MFD right)
			var mfd_col := Color("081412") if is_sov_glass else (Color("07150d") if is_atk else Color("09121c"))
			var acc := Color("4cf0a0") if is_sov_glass else (Color("46ff78") if is_atk else Color("58c8ff"))
			var warn := Color("ff4438")
			var r_l := Rect2(size.x * 0.05, size.y * 0.14, size.x * 0.42, size.y * 0.62)
			var r_r := Rect2(size.x * 0.53, size.y * 0.14, size.x * 0.42, size.y * 0.62)
			for r in [r_l, r_r]:
				draw_rect(r.grow(5), Color("2b3036"))
				draw_rect(r, mfd_col if el else Color("0a0b0d"))
				draw_rect(r, Color("4a525c"), false, 2.0)
			if el:
				# Left MFD: Artificial horizon + airspeed/altitude tapes + heading
				var hc := r_l.get_center()
				var hr := minf(r_l.size.x, r_l.size.y) * 0.34
				if is_atk:
					draw_circle(hc, hr, Color("0b1f12"))
					draw_arc(hc, hr, 0, TAU, 48, acc, 2.0, true)
					var roll := -e.z; var pit := e.x
					var up := Vector2(-sin(roll), -cos(roll))
					var rt := Vector2(up.y, -up.x)
					var hor := hc - up * (pit * hr * 1.8)
					draw_line(hor - rt * hr * 0.9, hor + rt * hr * 0.9, acc, 2.5)
					draw_line(hc - Vector2(hr * 0.35, 0), hc + Vector2(hr * 0.35, 0), Color("ffd166"), 3.0)
				else:
					var g_ai := {x = (hc.x - size.x * 0.5) / PS, y = (size.y * 0.5 - hc.y) / PS, r = hr / PS}
					attitude_w(g_ai, e.x, -e.z, true)
				var spd_str := "%3d KMH" % roundi(ias_kmh) if is_metric else "%3d KT" % roundi(ias_kt)
				var alt_str := "%4d M" % roundi(alt_m) if is_metric else "%4d FT" % roundi(alt_ft)
				var vs_str := "%+.1f" % vs_ms if is_metric else "%+4d" % roundi(vs_fpm)
				var agl_str := "AGL %d M" % roundi(maxf(0, F.agl)) if is_metric else "AGL %d FT" % roundi(maxf(0, F.agl * 3.281))
				txt(spd_str, Vector2(r_l.position.x + 50, hc.y), 18, acc)
				txt(alt_str, Vector2(r_l.end.x - 50, hc.y - 10), 18, acc)
				txt(vs_str, Vector2(r_l.end.x - 50, hc.y + 18), 14, Color("b8d0e0"))
				txt("HDG %03d" % (roundi(hdg) % 360), Vector2(hc.x, r_l.position.y + 22), 18, Color("eef4f8"))
				txt(agl_str, Vector2(hc.x, r_l.end.y - 18), 16, acc)

				# Right MFD: Rotor / Torque / Engine Ng / EGT / Fuel bars
				var rx := r_r.position.x + 22
				var ry := r_r.position.y + 28
				txt(h.spec.short + "  ENG / SYS", Vector2(r_r.get_center().x, ry), 18, acc)
				var bar := func(label: String, val: float, vmax: float, yoff: float, col: Color, val_txt: String):
					var yy := r_r.position.y + yoff
					txt(label, Vector2(rx + 28, yy), 14, Color("c4d0d8"))
					var bx := rx + 68; var bw := r_r.size.x - 165
					draw_rect(Rect2(bx, yy - 9, bw, 16), Color("162028"))
					draw_rect(Rect2(bx, yy - 9, bw * clampf(val / maxf(vmax, 1.0), 0, 1), 16), col)
					txt(val_txt, Vector2(bx + bw + 44, yy), 14, Color("f0f4f8"))
				bar.call("NR", nr, 110.0, 62.0, warn if S.low else acc, "%3d%%" % roundi(nr))
				bar.call("TRQ", F.C.coll * 100.0, 105.0, 94.0, Color("ffd166"), "%3d%%" % roundi(F.C.coll * 100.0))
				if F.IS_TURBINE:
					bar.call("NG1", S.eng[0].ng, 105.0, 126.0, acc, "%3d%%" % roundi(S.eng[0].ng))
					if F.N_ENG > 1:
						bar.call("NG2", S.eng[1].ng, 105.0, 158.0, acc, "%3d%%" % roundi(S.eng[1].ng))
					bar.call("EGT", S.eng[0].egt, 1000.0, 190.0, Color("ff9e44"), "%3dC" % roundi(S.eng[0].egt))
					bar.call("FUEL", S.fuel, 1800.0, 222.0, Color("7cc8ff"), "%4d" % roundi(S.fuel))
		else:
			# Classic round gauges (R22 Robinson / Mi-24V Soviet attack), scaled cleanly to panel width
			var pw_g := size.x / PS
			var gx0 := -0.355 * pw_g; var gx1 := -0.118 * pw_g; var gx2 := 0.118 * pw_g; var gx3 := 0.355 * pw_g
			var rt := minf(0.050, pw_g * 0.098)
			var rb := minf(0.043, pw_g * 0.085)
			var g_asi := {x = gx0, y = 0.052, r = rt, o = {min = 0, max = 350 if is_sov else 130, a0 = -0.5 * PI + 0.25, a1 = 1.5 * PI - 0.25, maj = 50 if is_sov else 20, mn = 10 if is_sov else 5, lab = [0, 100, 200, 300] if is_sov else [0, 20, 40, 60, 80, 100, 120], t = "km/h" if is_sov else "KNOTS"}}
			var g_ai := {x = gx1, y = 0.052, r = rt * 1.08}
			var g_alt := {x = gx2, y = 0.052, r = rt, o = {min = 0, max = 10, a0 = -0.5 * PI, a1 = 1.5 * PI, maj = 1, mn = 0.2, lab = [0, 2, 4, 6, 8], t = "H x100m" if is_sov else "ALT 100ft"}}
			var g_nr := {x = gx3, y = 0.052, r = rt, o = {min = 0, max = 110, a0 = 0.75 * PI, a1 = 2.25 * PI, maj = 20, mn = 5, lab = [0, 40, 80, 100], arcs = [[90, 104, "#2bb24c", 0.84], [104, 110, "#dd2222", 0.84]], t = "ROTOR %"}}
			var g_vsi := {x = gx0, y = -0.050, r = rb, o = {min = -20 if is_sov else -2, max = 20 if is_sov else 2, a0 = 0.1 * PI, a1 = 1.9 * PI, maj = 10 if is_sov else 1, mn = 2 if is_sov else 0.2, lab = [-20, 0, 20] if is_sov else [-2, 0, 2], t = "m/s" if is_sov else "FPM x1000"}}
			var g_hdg := {x = gx1, y = -0.050, r = rb * 1.04}
			var g_eng := {x = gx2, y = -0.050, r = rb, o = {min = 0, max = 110, a0 = 0.75 * PI, a1 = 2.25 * PI, maj = 20, mn = 5, lab = [0, 50, 100], arcs = [[65, 100, "#2bb24c", 0.84]], t = "Ng %" if F.IS_TURBINE else "ENG %"}}
			var g_fuel := {x = gx3, y = -0.050, r = rb, o = {min = 0, max = 100, a0 = 0.75 * PI, a1 = 2.25 * PI, maj = 25, mn = 10, lab = [0, 50, 100], arcs = [[0, 15, "#dd2222", 0.84]], t = "FUEL %"}}
			for g in [g_asi, g_ai, g_alt, g_nr, g_vsi, g_hdg, g_eng, g_fuel]:
				dial(g)
			attitude_w(g_ai, e.x if el else 0.0, -e.z if el else 0.0, el)
			compass(g_hdg, hdg, el, 0.20)
			needle(g_asi, A(g_asi, clampf(ias_kmh if is_sov else ias_kt, 0, g_asi.o.max)))
			var a_val := alt_m if is_sov else alt_ft
			needle(g_alt, A(g_alt, fmod(a_val, 1000.0) / 100.0), 0.82, 0.04)
			needle(g_alt, A(g_alt, fmod(a_val, 10000.0) / 1000.0), 0.52, 0.08)
			needle(g_nr, A(g_nr, clampf(nr, 0, 110) if el else 0.0), 0.78, 0.06, Color("ffd166"))
			needle(g_vsi, A(g_vsi, clampf(vs_ms if is_sov else vs_fpm / 1000.0, g_vsi.o.min, g_vsi.o.max)))
			var eng_pct: float = (float(S.eng[0].ng) if F.IS_TURBINE else F.We / F.Om0 * 100.0) if el else 0.0
			needle(g_eng, A(g_eng, clampf(eng_pct, 0, 110)))
			var fuel_pct: float = (float(S.fuel) / 18.0 if F.IS_TURBINE else float(S.fuelM) / 0.24) if el else 0.0
			needle(g_fuel, A(g_fuel, clampf(fuel_pct, 0, 100)))

		# Top annunciator strip (scaled to panel width so labels never clip bezel)
		var ann_list := [
			["LOW RPM", "#ff3030", S.low],
			["R-BRAKE", "#ffb000", S.rbrake],
			["SAS ON", "#33cc66", S.sas and el],
			["HYD", "#ff3030", F.IS_TURBINE and S.hydP < 30],
			["GEAR UP", "#55ccff", h.spec.retract_gear and h.gear_state > 0.5]
		]
		var pw_m := size.x / PS
		var ph_m := size.y / PS
		var aw := (pw_m * 0.90) / float(ann_list.size())
		for i in ann_list.size():
			ann(-pw_m * 0.45 + i * aw, ph_m * 0.47, aw * 0.92, 0.026, ann_list[i][0], Color(ann_list[i][1]), el and ann_list[i][2], 10)

		# Switch labels along bottom
		var labs := ["R-BRK", "BATT", "PUMP", "FUEL", "APU", "START", "COND", "HYD", "LDG"] if F.IS_TURBINE else ["R-BRK", "FUEL", "BATT", "MIX", "IGN", "CLTCH", "GOV", "NAV", "LDG"]
		var xs := [-0.27, -0.20, -0.13, -0.06, 0.01, 0.08, 0.15, 0.22, 0.28]
		var kscale := pw_m / 0.72
		for i in labs.size():
			txt(labs[i], P2(xs[i] * kscale, -ph_m * 0.29), 10, Color("d0d6dc"))
