class_name GlbHeli extends HeliBase
## Loads a Blender-exported .glb exterior model (res://models/<id>.glb), wires its named rotor/gear/glass nodes,
## and installs a bespoke R44/Mi-8-grade interactive 3D cockpit tailored to each real-life helicopter.

var spec: Dictionary
var rTilt: Node3D
var rSpin: Node3D
var trSpin: Node3D
var blur: MeshInstance3D
var gear_nodes: Array = []
var gear_state := 0.0   # 0 = down, 1 = retracted (Mi-24)

var cyc: Node3D; var col: Node3D; var grip: Node3D; var peds: Array = []
var sw_nodes: Array = []
var fan_spin: Node3D    # Mi-24 iconic Soviet cockpit fan
var panel_vp: SubViewport
var pdraw: CockpitPanels.MainPanel
var ped_vp: SubViewport
var ped_draw: CockpitPanels.CivilPedestal
var _ped_on := -1
var navL: Array = []; var strobeL: Array = []
var ldg: SpotLight3D; var ldg_flood: SpotLight3D; var taxi_omni: OmniLight3D; var dome_light: OmniLight3D
var ldg_lens: StandardMaterial3D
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

	for gn in ["GearNose", "GearLeft", "GearRight"]:
		var g := _find_node(scene_root, gn)
		if g != null:
			gear_nodes.append({node = g, base_pos = g.position, base_rot = g.rotation, name = gn})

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
		"ah64": span = 2.55; nose_z = -5.4
		"ah1": span = 1.62; nose_z = -5.0
	navL = [
		lt.call(Color(1, 0.12, 0.12), Vector3(-span, 1.35, -0.5), 0.035),
		lt.call(Color(0.12, 1, 0.24), Vector3(span, 1.35, -0.5), 0.035),
		lt.call(Color(0.96, 0.96, 1.0), Vector3(0.0, top_y * 0.72, tail_z), 0.035)
	]
	strobeL = [lt.call(Color(1, 0.08, 0.06), Vector3(0.0, top_y * 0.95, tail_z - 0.25), 0.045)]
	# Long-range forward searchlight + wide hover floodlight + close surround scatter (clearly lights 1 AM night!)
	ldg = SpotLight3D.new()
	ldg.light_color = Color("fff6e6"); ldg.light_energy = 0.0
	ldg.spot_range = 650.0; ldg.spot_angle = 34.0; ldg.spot_attenuation = 0.50; ldg.spot_angle_attenuation = 0.65
	ldg.position = Vector3(0.0, 0.85, nose_z)
	model.add_child(ldg)
	ldg.look_at_from_position(ldg.position, Vector3(0.0, -1.5, nose_z - 18.0))

	ldg_flood = SpotLight3D.new()
	ldg_flood.light_color = Color("fff1d8"); ldg_flood.light_energy = 0.0
	ldg_flood.spot_range = 175.0; ldg_flood.spot_angle = 68.0; ldg_flood.spot_attenuation = 0.62; ldg_flood.spot_angle_attenuation = 0.55
	ldg_flood.position = Vector3(0.0, 0.80, nose_z)
	model.add_child(ldg_flood)
	ldg_flood.look_at_from_position(ldg_flood.position, Vector3(0.0, -4.8, nose_z - 10.0))

	taxi_omni = OmniLight3D.new()
	taxi_omni.light_color = Color("ffeed4"); taxi_omni.light_energy = 0.0
	taxi_omni.omni_range = 32.0; taxi_omni.omni_attenuation = 1.05
	taxi_omni.position = Vector3(0.0, 0.85, nose_z - 0.5)
	model.add_child(taxi_omni)

	ldg_lens = Gfx.unshaded(Color("fff4dc"), 0.2)
	mk(Gfx.sphere(0.055, 12, 8), ldg_lens, 0.0, 0.82, nose_z + 0.04, null, false)

	# Cockpit interior dome/flood light (warm white on civil/Mi-24, NVG green on modern attack helis)
	var seat_l: Vector3 = spec.cam_seat - Vector3(0, float(spec.model_y), 0)
	var nvg: bool = str(spec.id) in ["mi35", "ah64", "ah1"]
	dome_light = OmniLight3D.new()
	dome_light.light_color = Color("70ffa8") if nvg else Color("ffe8c8")
	dome_light.light_energy = 0.0; dome_light.omni_range = 3.2; dome_light.omni_attenuation = 1.0
	dome_light.position = seat_l + Vector3(0.0, 0.26, -0.32)
	model.add_child(dome_light)

# ==============================================================================
# BESPOKE R44/Mi-8-GRADE 3D COCKPIT BUILDER
# ==============================================================================

func _build_cockpit() -> void:
	var id: String = spec.id
	var seat: Vector3 = spec.cam_seat - Vector3(0, float(spec.model_y), 0)
	var is_mil := id in ["mi24", "mi35", "ah64", "ah1"]
	var is_rob := id in ["r22", "r66"]
	var is_sov := id == "mi24"

	# Cockpit anchor centered laterally inside cabin tub (X=0), grounded below pilot eye
	var ck := grp(model, 0.0, seat.y - 0.52, seat.z)

	# Panel dimensions, distance & tilt tailored to each real-life cockpit
	var pw := 0.62; var ph := 0.34; var pz := -0.68; var py := 0.27; var tilt := -0.24
	var panel_col := Color("20242a")
	match id:
		"r22":     pw = 0.56; ph = 0.32; pz = -0.64; py = 0.25; tilt = -0.25; panel_col = Color("22252a")
		"r66":     pw = 0.64; ph = 0.34; pz = -0.70; py = 0.26; tilt = -0.25; panel_col = Color("1e2228")
		"bell407": pw = 0.72; ph = 0.34; pz = -0.72; py = 0.26; tilt = -0.24; panel_col = Color("181b20")
		"h135":    pw = 0.76; ph = 0.33; pz = -0.72; py = 0.26; tilt = -0.23; panel_col = Color("1a1e24")
		"mi24":    pw = 0.62; ph = 0.36; pz = -0.64; py = 0.27; tilt = -0.22; panel_col = Color("35696e")
		"mi35":    pw = 0.64; ph = 0.36; pz = -0.64; py = 0.27; tilt = -0.22; panel_col = Color("16191e")
		"ah64":    pw = 0.64; ph = 0.38; pz = -0.64; py = 0.27; tilt = -0.22; panel_col = Color("141618")
		"ah1":     pw = 0.54; ph = 0.36; pz = -0.62; py = 0.27; tilt = -0.22; panel_col = Color("181a1e")

	var panel_mat := M.crinkle.duplicate() as StandardMaterial3D
	panel_mat.albedo_color = panel_col
	var coam_mat := M.crinkle.duplicate() as StandardMaterial3D
	coam_mat.albedo_color = Color("141619") if not is_sov else Color("233436")

	# 1. Main Instrument Panel Housing + Sculpted Glare Shield + Corner Screws
	var panel := grp(ck, 0.0, py, pz)
	panel.rotation.x = tilt
	pdraw = CockpitPanels.MainPanel.new()
	pdraw.heli = self
	pdraw.PS = 1400.0
	pdraw.gauges_def = _make_gauges_def(id)
	pdraw.sw_defs = _make_switch_defs(id, pw)
	panel_vp = panel_quad(pw, ph, 1400.0, panel, pdraw)

	# Heavy sculpted panel housing & angled anti-glare coaming hood (matching R44 quality)
	mk(rbox(pw + 0.045, ph + 0.045, 0.16, 0.020), panel_mat, 0, 0, -0.082, panel, false)
	var hood := mk(rbox(pw + 0.085, 0.028, 0.22, 0.014), coam_mat, 0, ph * 0.5 + 0.024, 0.03, panel, false)
	hood.rotation.x = 0.10
	for sx in [-pw * 0.48, pw * 0.48]:
		for sy in [-ph * 0.46, ph * 0.46]:
			screw(sx, sy, 0.002, panel, 0.004)

	# 2. Real 3D Anodized Torus Bezels + Reflective Glass Discs over EVERY round dial!
	for g in pdraw.gauges_def:
		var r: float = float(g.r)
		var rim := mk(Gfx.torus(r + 0.002, 0.004, 36, 8), M.anod if not is_sov else M.black, float(g.x), float(g.y), 0.0035, panel, false)
		rim.rotation.x = PI / 2
		gauge_glass(r, float(g.x), float(g.y), panel)
		hit(g.id, Vector3(r * 1.8, r * 1.8, 0.012), float(g.x), float(g.y), 0.008, panel)

	# 3. 3D Physical MFD Bezel Frames, Perimeter OSB/Softkey Buttons & Rotary Knobs
	_add_mfd_hardware(id, pw, ph, panel)

	# 4. Glare-Shield Upper Hardware (Compass / ASP-17V Gunsight / Collimator HUD / EUFD + Fire T-Handles)
	_add_glareshield_hardware(id, pw, ph, panel, coam_mat)

	# 5. Clickable Lower Switch Row (3D chrome toggles + red safety guards on critical switches)
	var sw_y := -ph * 0.40
	for sd in pdraw.sw_defs:
		var cid: String = sd[0]
		var sx: float = float(sd[1])
		var sp := grp(panel, sx, sw_y, 0.003)
		mk(Gfx.cyl(0.007, 0.007, 0.007, 12), M.chrome, 0, 0, 0.0035, sp, false).rotation.x = PI / 2
		var lev := grp(sp, 0, 0, 0.007)
		mk(Gfx.cyl(0.0026, 0.0030, 0.022, 8), M.chrome, 0, 0, 0.011, lev, false).rotation.x = PI / 2
		mk(Gfx.sphere(0.0042, 8, 4), M.red if cid in ["rbrake", "mfcL", "clutch"] else M.chrome, 0, 0, 0.022, lev, false)
		if cid in ["clutch", "mfcL"]:
			mk(Gfx.box(0.0035, 0.026, 0.026), M.red, -0.012, 0, 0.013, sp, false)
			mk(Gfx.box(0.0035, 0.026, 0.026), M.red, 0.012, 0, 0.013, sp, false)
		sw_nodes.append([lev, sd[2]])
		hit(cid, Vector3(0.044, 0.044, 0.036), 0, 0, 0.018, sp)

	# 6. Physical Cabin Enclosure: Pedestal + CBs (Civil) OR Armored Side Consoles + Power Levers (Military)!
	if not is_mil:
		_build_civil_pedestal_and_cabin(id, ck, pz, panel_mat, is_rob)
	else:
		_build_military_consoles_and_tub(id, ck, pw, pz, panel_mat, coam_mat, is_sov)

	# 7. Flight Controls: Robinson T-Bar Cyclic vs Individual Cyclic, Collective + Twist Grip, Rudder Pedals
	var px_off := seat.x
	if is_rob:
		# Authentic Robinson Center T-Bar Cyclic pivoting from console boot!
		cyc = grp(ck, 0.0, -0.22, -0.24)
		mk(Gfx.cyl(0.048, 0.028, 0.08, 14), M.rubber, 0, 0.02, 0, cyc, false)
		mk(Gfx.cyl(0.018, 0.022, 0.36, 12), M.black, 0, 0.20, 0, cyc, false)
		var bar_w := 0.44 if id == "r22" else 0.54
		mk(Gfx.cyl(0.014, 0.014, bar_w, 10), M.black, 0.02, 0.38, 0, cyc, false).rotation.z = PI / 2
		for gx in [-bar_w * 0.44, bar_w * 0.48]:
			mk(Gfx.cyl(0.020, 0.018, 0.11, 14), M.rubber, gx, 0.43, 0, cyc, false)
			mk(Gfx.sphere(0.020, 10, 6), M.rubber, gx, 0.485, 0, cyc, false)
			mk(Gfx.cyl(0.006, 0.006, 0.010, 8), M.red, gx + 0.010, 0.475, -0.016, cyc, false).rotation.x = PI / 2
		hit("cyc", Vector3(0.14, 0.18, 0.12), px_off, 0.42, 0, cyc)
	else:
		cyc = grp(ck, px_off, -0.22, -0.28)
		mk(Gfx.cyl(0.052, 0.030, 0.08, 14), M.rubber, 0, 0.02, 0, cyc, false)
		mk(Gfx.cyl(0.015, 0.019, 0.38, 12), M.black, 0, 0.20, 0, cyc, false)
		mk(rbox(0.040, 0.11, 0.048, 0.014), M.rubber, 0, 0.41, 0, cyc, false)
		# Hat switch + weapon/trim buttons on cyclic grip
		mk(Gfx.cyl(0.010, 0.012, 0.016, 10), M.dark, 0, 0.455, 0.018, cyc, false).rotation.x = PI / 2
		mk(Gfx.sphere(0.007, 8, 6), M.red, 0.014, 0.445, 0.016, cyc, false)
		hit("cyc", Vector3(0.12, 0.20, 0.12), 0, 0.38, 0, cyc)

	col = grp(ck, px_off - (0.24 if not is_mil else 0.27), -0.10, 0.04)
	mk(Gfx.cyl(0.014, 0.018, 0.48, 12), M.black, 0, 0, -0.24, col, false).rotation.x = PI / 2
	grip = grp(col, 0, 0, -0.49)
	mk(Gfx.cyl(0.023, 0.023, 0.12, 16), M.rubber, 0, 0, 0, grip, false).rotation.x = PI / 2
	for k in 4:
		mk(Gfx.torus(0.023, 0.0025, 16, 4), M.dark, 0, 0, -0.045 + k * 0.028, grip, false)
	mk(rbox(0.054, 0.044, 0.062, 0.010), M.anod, 0, 0.022, -0.08, grip, false)
	hit("coll", Vector3(0.08, 0.08, 0.36), 0, 0, -0.26, col)
	hit("twist", Vector3(0.08, 0.08, 0.15), 0, 0, -0.49, col)

	for px in [px_off - 0.12, px_off + 0.12]:
		var p := mk(rbox(0.078, 0.115, 0.022, 0.006), M.rubber, px, -0.14, pz + 0.05, ck, false)
		p.rotation.x = -0.48
		mk(Gfx.cyl(0.010, 0.010, 0.12, 8), M.steel, px, -0.20, pz + 0.08, ck, false)
		peds.append(p)
	hit("ped", Vector3(0.30, 0.14, 0.08), px_off, -0.14, pz + 0.05, ck)

# ------------------------------------------------------------------ Per-aircraft round gauge definitions (exact positions for 3D bezels!)
func _make_gauges_def(id: String) -> Array:
	match id:
		"r22":
			# Classic compact Robinson R22 6-pack + Dual Tach + MAP + micro engine gauges (CAT, OIL P/T, CHT, FUEL, AMM)
			return [
				{id = "tach", x = -0.195, y = 0.068, r = 0.043, o = {min = 0, max = 110, a0 = 0.72 * PI, a1 = 2.28 * PI, maj = 20, mn = 5, lab = [0, 40, 80, 100], arcs = [[97, 104, "#2bb24c", 0.84], [104, 110, "#dd2222", 0.84]], t = "ENG/ROTOR"}},
				{id = "asi",  x = -0.098, y = 0.068, r = 0.043, o = {min = 0, max = 120, a0 = -0.5 * PI + 0.22, a1 = 1.5 * PI - 0.22, maj = 20, mn = 5, lab = [0, 20, 40, 60, 80, 100, 120], arcs = [[102, 120, "#dd2222", 0.86]], t = "KNOTS"}},
				{id = "ai",   x =  0.000, y = 0.068, r = 0.046},
				{id = "alt",  x =  0.098, y = 0.068, r = 0.043, o = {min = 0, max = 10, a0 = -0.5 * PI, a1 = 1.5 * PI, maj = 1, mn = 0.2, lab = [0, 2, 4, 6, 8], t = "ALT 100ft"}},
				{id = "map",  x = -0.195, y = -0.024, r = 0.041, o = {min = 10, max = 30, a0 = 0.72 * PI, a1 = 2.28 * PI, maj = 5, mn = 1, lab = [10, 15, 20, 25, 30], arcs = [[15, 23, "#2bb24c", 0.84], [24, 30, "#dd2222", 0.84]], t = "MAN PRESS"}},
				{id = "vsi",  x = -0.098, y = -0.024, r = 0.041, o = {min = -2, max = 2, a0 = 0.1 * PI, a1 = 1.9 * PI, maj = 1, mn = 0.2, lab = [-2, -1, 0, 1, 2], t = "VSI x1000"}},
				{id = "dg",   x =  0.000, y = -0.024, r = 0.043},
				{id = "cat",  x =  0.098, y = -0.024, r = 0.036, o = {min = -30, max = 30, a0 = 0.75 * PI, a1 = 2.25 * PI, maj = 15, mn = 5, lab = [-30, 0, 30], arcs = [[-15, 5, "#ffb000", 0.84]], t = "CARB °C"}},
				{id = "oilp", x =  0.198, y = 0.074, r = 0.028, o = {min = 0, max = 100, a0 = 0.75 * PI, a1 = 2.25 * PI, maj = 25, mn = 10, lab = [0, 50, 100], arcs = [[55, 95, "#2bb24c", 0.84]], t = "OIL P"}},
				{id = "oilt", x =  0.198, y = 0.012, r = 0.028, o = {min = 50, max = 250, a0 = 0.75 * PI, a1 = 2.25 * PI, maj = 50, mn = 25, lab = [50, 150, 250], arcs = [[100, 210, "#2bb24c", 0.84]], t = "OIL T"}},
				{id = "fuel", x =  0.198, y = -0.048, r = 0.028, o = {min = 0, max = 100, a0 = 0.75 * PI, a1 = 2.25 * PI, maj = 25, mn = 10, lab = [0, 50, 100], arcs = [[0, 15, "#dd2222", 0.84]], t = "FUEL"}},
			]
		"r66":
			# Right side analog turbine dials alongside left Garmin G500H glass PFD
			return [
				{id = "tach", x = 0.065, y = 0.068, r = 0.044, o = {min = 0, max = 110, a0 = 0.72 * PI, a1 = 2.28 * PI, maj = 20, mn = 5, lab = [0, 40, 80, 100], arcs = [[95, 104, "#2bb24c", 0.84], [104, 110, "#dd2222", 0.84]], t = "N2 / NR %"}},
				{id = "trq",  x = 0.168, y = 0.068, r = 0.044, o = {min = 0, max = 110, a0 = 0.72 * PI, a1 = 2.28 * PI, maj = 20, mn = 5, lab = [0, 40, 80, 100], arcs = [[0, 85, "#2bb24c", 0.84], [85, 100, "#ffb000", 0.84], [100, 110, "#dd2222", 0.84]], t = "TORQUE %"}},
				{id = "eng",  x = 0.258, y = 0.068, r = 0.034, o = {min = 0, max = 110, a0 = 0.75 * PI, a1 = 2.25 * PI, maj = 25, mn = 5, lab = [0, 50, 100], arcs = [[60, 100, "#2bb24c", 0.84]], t = "N1 %"}},
				{id = "egt",  x = 0.065, y = -0.026, r = 0.040, o = {min = 100, max = 1000, a0 = 0.75 * PI, a1 = 2.25 * PI, maj = 200, mn = 50, lab = [200, 600, 900], arcs = [[400, 780, "#2bb24c", 0.84], [780, 950, "#dd2222", 0.84]], t = "MGT °C"}},
				{id = "fuel", x = 0.168, y = -0.026, r = 0.036, o = {min = 0, max = 100, a0 = 0.75 * PI, a1 = 2.25 * PI, maj = 25, mn = 10, lab = [0, 50, 100], arcs = [[0, 15, "#dd2222", 0.84]], t = "FUEL %"}},
				{id = "oilp", x = 0.258, y = -0.026, r = 0.034, o = {min = 0, max = 100, a0 = 0.75 * PI, a1 = 2.25 * PI, maj = 25, mn = 10, lab = [0, 50, 100], arcs = [[45, 90, "#2bb24c", 0.84]], t = "OIL PSI"}},
			]
		"bell407":
			# Center standby ESI-500 attitude + standby heading between the two 10.4" G1000H NXi screens
			return [
				{id = "ai",  x = 0.0, y = 0.068, r = 0.038},
				{id = "alt", x = 0.0, y = -0.024, r = 0.036, o = {min = 0, max = 10, a0 = -0.5 * PI, a1 = 1.5 * PI, maj = 1, mn = 0.2, lab = [0, 2, 4, 6, 8], t = "STBY ALT"}},
			]
		"h135":
			# 3-screen Helionix is full digital (compact backup IESI rendered on top brow)
			return []
		"mi24":
			# Iconic Soviet Mi-24V Hind packed round metric flight & twin-turbine dials
			return [
				{id = "asi",  x = -0.225, y = 0.072, r = 0.048, o = {min = 0, max = 350, a0 = -0.5 * PI + 0.22, a1 = 1.5 * PI - 0.22, maj = 50, mn = 10, lab = [0, 100, 200, 300], t = "км/ч"}},
				{id = "ai",   x = -0.105, y = 0.072, r = 0.056},
				{id = "alt",  x =  0.015, y = 0.072, r = 0.048, o = {min = 0, max = 10, a0 = -0.5 * PI, a1 = 1.5 * PI, maj = 1, mn = 0.2, lab = [0, 2, 4, 6, 8], t = "H x100м"}},
				{id = "nr",   x =  0.125, y = 0.072, r = 0.046, o = {min = 0, max = 110, a0 = 0.72 * PI, a1 = 2.28 * PI, maj = 20, mn = 5, lab = [0, 40, 80, 100], arcs = [[90, 102, "#2bb24c", 0.84], [102, 110, "#dd2222", 0.84]], t = "НВ %"}},
				{id = "egt",  x =  0.232, y = 0.072, r = 0.042, o = {min = 100, max = 1000, a0 = 0.75 * PI, a1 = 2.25 * PI, maj = 200, mn = 50, lab = [200, 600, 900], arcs = [[450, 850, "#2bb24c", 0.84], [850, 990, "#dd2222", 0.84]], t = "t° ГАЗ"}},
				{id = "vsi",  x = -0.225, y = -0.032, r = 0.044, o = {min = -20, max = 20, a0 = 0.1 * PI, a1 = 1.9 * PI, maj = 10, mn = 2, lab = [-20, 0, 20], t = "м/с"}},
				{id = "dg",   x = -0.105, y = -0.032, r = 0.048},
				{id = "eng",  x =  0.015, y = -0.032, r = 0.044, o = {min = 0, max = 110, a0 = 0.75 * PI, a1 = 2.25 * PI, maj = 20, mn = 5, lab = [0, 50, 100], arcs = [[65, 100, "#2bb24c", 0.84]], t = "ТК 1/2 %"}},
				{id = "hyd",  x =  0.125, y = -0.032, r = 0.040, o = {min = 0, max = 100, a0 = 0.75 * PI, a1 = 2.25 * PI, maj = 25, mn = 10, lab = [0, 50, 100], arcs = [[45, 75, "#2bb24c", 0.84]], t = "ГИДРО"}},
				{id = "fuel", x =  0.232, y = -0.032, r = 0.040, o = {min = 0, max = 100, a0 = 0.75 * PI, a1 = 2.25 * PI, maj = 25, mn = 10, lab = [0, 50, 100], arcs = [[0, 15, "#dd2222", 0.84]], t = "ТОПЛ %"}},
			]
		"mi35":
			# Center column of 3 real Soviet standby round instruments between the two MFI-10-6M MFDs
			return [
				{id = "ai",  x = 0.0, y = 0.092, r = 0.034},
				{id = "asi", x = 0.0, y = 0.016, r = 0.032, o = {min = 0, max = 350, a0 = -0.5 * PI + 0.22, a1 = 1.5 * PI - 0.22, maj = 100, mn = 25, lab = [0, 100, 200, 300], t = "км/ч"}},
				{id = "alt", x = 0.0, y = -0.056, r = 0.032, o = {min = 0, max = 10, a0 = -0.5 * PI, a1 = 1.5 * PI, maj = 2, mn = 0.5, lab = [0, 2, 4, 6, 8], t = "H м"}},
			]
		"ah64":
			# Center standby analog cluster (Attitude, Airspeed kt, Altimeter ft) between dual 6x6" MPDs!
			return [
				{id = "ai",  x = 0.0, y = 0.072, r = 0.033},
				{id = "asi", x = 0.0, y = 0.002, r = 0.030, o = {min = 0, max = 200, a0 = -0.5 * PI + 0.22, a1 = 1.5 * PI - 0.22, maj = 40, mn = 10, lab = [0, 80, 160], t = "KTS"}},
				{id = "alt", x = 0.0, y = -0.064, r = 0.030, o = {min = 0, max = 10, a0 = -0.5 * PI, a1 = 1.5 * PI, maj = 2, mn = 0.5, lab = [0, 2, 4, 6, 8], t = "ALT"}},
			]
		"ah1":
			# Authentic USMC AH-1W SuperCobra analog 6-pack + dual T700 gauges (+ lower-right NTS FLIR CRT!)
			return [
				{id = "asi",  x = -0.195, y = 0.074, r = 0.044, o = {min = 0, max = 200, a0 = -0.5 * PI + 0.22, a1 = 1.5 * PI - 0.22, maj = 40, mn = 10, lab = [0, 40, 80, 120, 160, 200], t = "KNOTS"}},
				{id = "ai",   x = -0.085, y = 0.074, r = 0.050},
				{id = "alt",  x =  0.025, y = 0.074, r = 0.044, o = {min = 0, max = 10, a0 = -0.5 * PI, a1 = 1.5 * PI, maj = 1, mn = 0.2, lab = [0, 2, 4, 6, 8], t = "ALT 100ft"}},
				{id = "trq",  x =  0.125, y = 0.074, r = 0.040, o = {min = 0, max = 110, a0 = 0.72 * PI, a1 = 2.28 * PI, maj = 20, mn = 5, lab = [0, 40, 80, 100], arcs = [[0, 85, "#2bb24c", 0.84], [85, 100, "#ffb000", 0.84], [100, 110, "#dd2222", 0.84]], t = "TRQ %"}},
				{id = "tach", x =  0.212, y = 0.074, r = 0.038, o = {min = 0, max = 110, a0 = 0.72 * PI, a1 = 2.28 * PI, maj = 20, mn = 5, lab = [0, 40, 80, 100], arcs = [[95, 104, "#2bb24c", 0.84]], t = "NR / NP"}},
				{id = "vsi",  x = -0.205, y = -0.026, r = 0.038, o = {min = -3, max = 3, a0 = 0.1 * PI, a1 = 1.9 * PI, maj = 1, mn = 0.2, lab = [-3, 0, 3], t = "FPM x1000"}},
				{id = "dg",   x = -0.105, y = -0.026, r = 0.043},
				{id = "eng",  x = -0.008, y = -0.026, r = 0.036, o = {min = 0, max = 110, a0 = 0.75 * PI, a1 = 2.25 * PI, maj = 25, mn = 5, lab = [0, 50, 100], arcs = [[65, 100, "#2bb24c", 0.84]], t = "NG 1/2"}},
				{id = "egt",  x =  0.072, y = -0.026, r = 0.033, o = {min = 100, max = 1000, a0 = 0.75 * PI, a1 = 2.25 * PI, maj = 200, mn = 50, lab = [200, 600, 900], arcs = [[450, 820, "#2bb24c", 0.84]], t = "TGT °C"}},
			]
	return []

func _make_switch_defs(_id: String, pw: float) -> Array:
	var raw: Array
	if sim.IS_TURBINE:
		raw = [
			["rbrake", -0.435, func(): return sim.S.rbrake, "R-BRK"],
			["batt",   -0.338, func(): return sim.S.batt, "BATT"],
			["msvc",   -0.242, func(): return sim.S.svc, "PUMP"],
			["mfcL",   -0.145, func(): return sim.S.fcock[0], "FUEL"],
			["mapuS",  -0.048, func(): return sim.S.apu.on or sim.S.apu.start, "APU"],
			["mstart",  0.048, func(): return sim.S.eng[sim.S.sel].running or sim.S.eng[sim.S.sel].start, "START"],
			["mcondL",  0.145, func(): return sim.S.cond[0] >= 2, "COND"],
			["mhyd",    0.242, func(): return sim.S.hyd, "HYD"],
			["ldg",     0.338, func(): return sim.S.ldg, "LDG"],
			["dome",    0.435, func(): return sim.S.dome, "DOME"],
		]
	else:
		raw = [
			["rbrake", -0.435, func(): return sim.S.rbrake, "R-BRK"],
			["fuelV",  -0.338, func(): return sim.S.fuelV, "FUEL"],
			["batt",   -0.242, func(): return sim.S.batt, "BATT"],
			["mix",    -0.145, func(): return sim.S.mix, "MIX"],
			["key",    -0.048, func(): return sim.S.key >= 3, "IGN"],
			["clutch",  0.048, func(): return sim.S.clutch, "CLTCH"],
			["gov",     0.145, func(): return sim.S.gov, "GOV"],
			["nav",     0.242, func(): return sim.S.nav, "NAV"],
			["ldg",     0.338, func(): return sim.S.ldg, "LDG"],
			["dome",    0.435, func(): return sim.S.dome, "DOME"],
		]
	var out: Array = []
	for r in raw:
		out.append([r[0], float(r[1]) * pw, r[2], r[3]])
	return out

# ------------------------------------------------------------------ 3D Physical MFD Frames, OSB Buttons & Knobs
func _add_mfd_hardware(id: String, pw: float, ph: float, panel: Node3D) -> void:
	var frame_rect := func(cx: float, cy: float, w: float, h: float, osb_per_side: int, bottom_softkeys: int, knobs: bool):
		var t := 0.008; var d := 0.010
		mk(Gfx.box(w + t * 2, t, d), M.anod, cx, cy + h * 0.5 + t * 0.5, d * 0.5, panel, false)
		mk(Gfx.box(w + t * 2, t, d), M.anod, cx, cy - h * 0.5 - t * 0.5, d * 0.5, panel, false)
		mk(Gfx.box(t, h, d), M.anod, cx - w * 0.5 - t * 0.5, cy, d * 0.5, panel, false)
		mk(Gfx.box(t, h, d), M.anod, cx + w * 0.5 + t * 0.5, cy, d * 0.5, panel, false)
		if osb_per_side > 0:
			for k in osb_per_side:
				var f := -0.38 + (float(k) / maxf(1.0, float(osb_per_side - 1))) * 0.76
				mk(Gfx.box(0.012, 0.007, 0.009), M.dark, cx + f * w, cy + h * 0.5 + t * 0.6, d, panel, false)
				mk(Gfx.box(0.012, 0.007, 0.009), M.dark, cx + f * w, cy - h * 0.5 - t * 0.6, d, panel, false)
				mk(Gfx.box(0.007, 0.012, 0.009), M.dark, cx - w * 0.5 - t * 0.6, cy + f * h, d, panel, false)
				mk(Gfx.box(0.007, 0.012, 0.009), M.dark, cx + w * 0.5 + t * 0.6, cy + f * h, d, panel, false)
		if bottom_softkeys > 0:
			for k in bottom_softkeys:
				var f := -0.42 + (float(k) / maxf(1.0, float(bottom_softkeys - 1))) * 0.84
				mk(Gfx.box(0.011, 0.006, 0.008), M.dark, cx + f * w, cy - h * 0.5 - t * 0.5, d, panel, false)
		if knobs:
			for kx in [-w * 0.44, w * 0.44]:
				mk(Gfx.cyl(0.008, 0.009, 0.016, 12), M.rubber, cx + kx, cy - h * 0.36, d + 0.004, panel, false).rotation.x = PI / 2

	match id:
		"r66":
			frame_rect.call(-pw * 0.24, ph * 0.06, pw * 0.44, ph * 0.56, 0, 6, true)
		"bell407":
			frame_rect.call(-pw * 0.27, ph * 0.08, pw * 0.39, ph * 0.56, 0, 10, true)
			frame_rect.call( pw * 0.27, ph * 0.08, pw * 0.39, ph * 0.56, 0, 10, true)
		"h135":
			for cx in [-pw * 0.322, 0.0, pw * 0.322]:
				frame_rect.call(cx, ph * 0.075, pw * 0.285, ph * 0.55, 0, 7, false)
		"mi35":
			frame_rect.call(-pw * 0.285, ph * 0.08, pw * 0.36, ph * 0.56, 5, 0, false)
			frame_rect.call( pw * 0.285, ph * 0.08, pw * 0.36, ph * 0.56, 5, 0, false)
		"ah64":
			# Iconic Apache 24-OSB square MPDs (6 per side!) + upper EUFD bezel!
			frame_rect.call(-pw * 0.285, ph * 0.045, pw * 0.35, ph * 0.51, 6, 0, false)
			frame_rect.call( pw * 0.285, ph * 0.045, pw * 0.35, ph * 0.51, 6, 0, false)
			frame_rect.call(0.0, ph * 0.405, pw * 0.52, ph * 0.13, 0, 4, false)
		"ah1":
			# Lower-right NTS FLIR monitor bezel
			frame_rect.call(pw * 0.34, -ph * 0.08, pw * 0.23, ph * 0.26, 0, 4, true)

# ------------------------------------------------------------------ Glare-Shield Upper Hardware (Compass / Gunsight / HUD / Fire Handles)
func _add_glareshield_hardware(id: String, pw: float, ph: float, panel: Node3D, coam_mat: Material) -> void:
	var top_y := ph * 0.5 + 0.042
	if id in ["r22", "r66", "bell407", "h135"]:
		# Authentic 3D magnetic standby compass perched on top of glare shield (matching R44!)
		var cmp := grp(panel, 0.0 if id in ["r22", "r66"] else 0.04, top_y + 0.022, 0.03)
		mk(rbox(0.068, 0.048, 0.048, 0.010), M.black, 0, 0, 0, cmp, false)
		mk(Gfx.box(0.038, 0.020, 0.002), Gfx.mat(Color("d8d2c0"), 0.5), 0, 0, 0.025, cmp, false)
		mk(Gfx.box(0.002, 0.020, 0.003), M.red, 0, 0, 0.026, cmp, false)
		if id in ["bell407", "h135"]:
			# Glowing Master Warning (red) & Master Caution (amber) pushbuttons on glare shield brow
			mk(rbox(0.032, 0.018, 0.016, 0.003), Gfx.unshaded(Color("cc241d"), 1.6), -0.18, top_y - 0.004, 0.12, panel, false)
			mk(rbox(0.032, 0.018, 0.016, 0.003), Gfx.unshaded(Color("d79921"), 1.4), -0.13, top_y - 0.004, 0.12, panel, false)
	elif id == "mi24":
		# Iconic Soviet ASP-17V computing reflector gunsight mounted on coaming + overhead cockpit fan!
		var sight := grp(panel, 0.0, top_y + 0.012, 0.02)
		mk(rbox(0.11, 0.048, 0.12, 0.008), M.dark, 0, 0.01, -0.01, sight, false)
		mk(Gfx.cyl(0.024, 0.024, 0.042, 16), M.anod, -0.065, 0.02, 0.0, sight, false).rotation.z = PI / 2
		mk(Gfx.cyl(0.030, 0.034, 0.028, 18), M.black, 0, 0.042, 0.0, sight, false)
		var hud_g := StandardMaterial3D.new()
		hud_g.albedo_color = Color(1.0, 0.68, 0.16, 0.14)
		hud_g.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		hud_g.roughness = 0.02; hud_g.cull_mode = BaseMaterial3D.CULL_DISABLED
		var hg := grp(sight, 0, 0.095, 0.01)
		hg.rotation.x = 0.42
		mk(Gfx.box(0.12, 0.10, 0.003), hud_g, 0, 0, 0, hg, false)
		mk(Gfx.box(0.006, 0.105, 0.008), M.black, -0.062, 0, 0, hg, false)
		mk(Gfx.box(0.006, 0.105, 0.008), M.black,  0.062, 0, 0, hg, false)
		# Glowing amber ASP-17V optical aiming reticle pipper!
		mk(Gfx.torus(0.022, 0.0014, 24, 6), Gfx.unshaded(Color("ffae24"), 3.2), 0, 0.005, 0.002, hg, false).rotation.x = PI / 2
		mk(Gfx.sphere(0.0025, 8, 6), Gfx.unshaded(Color("ffae24"), 4.0), 0, 0.005, 0.002, hg, false)
		# Iconic Soviet rubber-bladed cockpit ventilation fan on upper-left canopy bow!
		var fgrp := grp(panel, -pw * 0.38, top_y + 0.19, 0.16)
		mk(Gfx.cyl(0.024, 0.028, 0.055, 14), M.black, 0, 0, -0.03, fgrp, false).rotation.x = PI / 2
		mk(Gfx.torus(0.065, 0.004, 20, 6), M.dark, 0, 0, 0.01, fgrp, false).rotation.x = PI / 2
		fan_spin = grp(fgrp, 0, 0, 0.008)
		for k in 4:
			var b := mk(Gfx.box(0.052, 0.016, 0.003), M.rubber, 0, 0, 0, fan_spin, false)
			b.rotation.z = k * PI * 0.5
			b.position = Vector3(cos(k * PI * 0.5) * 0.03, sin(k * PI * 0.5) * 0.03, 0)
	elif id in ["mi35", "ah64", "ah1"]:
		# Modern green collimator HUD combiner (Mi-35M ILS / AH-1W sight) + AH-64/AH-1 Fire T-handles & Master Warn/Caut!
		var hud_g := StandardMaterial3D.new()
		hud_g.albedo_color = Color(0.22, 0.96, 0.48, 0.10)
		hud_g.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		hud_g.roughness = 0.02; hud_g.metallic = 0.15; hud_g.cull_mode = BaseMaterial3D.CULL_DISABLED
		if id != "ah64":
			var hg := grp(panel, 0.0, top_y + 0.068, 0.02)
			hg.rotation.x = 0.36
			mk(rbox(0.14, 0.024, 0.08, 0.006), coam_mat, 0, -0.065, -0.01, hg, false)
			mk(Gfx.box(0.14, 0.105, 0.003), hud_g, 0, 0, 0, hg, false)
			mk(Gfx.box(0.006, 0.11, 0.008), M.black, -0.072, 0, 0, hg, false)
			mk(Gfx.box(0.006, 0.11, 0.008), M.black,  0.072, 0, 0, hg, false)
			mk(Gfx.box(0.038, 0.002, 0.002), Gfx.unshaded(Color("48ff78"), 3.0), 0, 0, 0.002, hg, false)
		if id == "ah64":
			# Authentic Apache Fire Detect/Extinguish handles (ENG 1, APU, ENG 2) + Master Warn/Caution corner lamps!
			for fx in [-0.14, 0.0, 0.14]:
				mk(rbox(0.064, 0.024, 0.022, 0.004), M.anod, fx, top_y - 0.002, 0.105, panel, false)
				mk(Gfx.box(0.052, 0.014, 0.004), Gfx.unshaded(Color("882020"), 0.9), fx, top_y - 0.002, 0.117, panel, false)
			mk(rbox(0.040, 0.022, 0.018, 0.004), Gfx.unshaded(Color("d82820"), 1.6), -pw * 0.42, top_y - 0.002, 0.105, panel, false)
			mk(rbox(0.040, 0.022, 0.018, 0.004), Gfx.unshaded(Color("e6a020"), 1.5),  pw * 0.42, top_y - 0.002, 0.105, panel, false)
		elif id == "ah1":
			for fx in [-0.12, 0.12]:
				mk(rbox(0.056, 0.022, 0.020, 0.004), M.red, fx, top_y - 0.004, 0.095, panel, false)

# ------------------------------------------------------------------ Civil Avionics Pedestal, Circuit Breakers & Cabin Floor/Trim
func _build_civil_pedestal_and_cabin(id: String, ck: Node3D, pz: float, panel_mat: Material, is_rob: bool) -> void:
	# Carpeted cabin floor + center console tunnel connecting panel to floor (zero floating!)
	mk(Gfx.box(1.10 if not is_rob else 0.94, 0.04, 1.55), M.carpet, 0, -0.32, pz + 0.45, ck, false)
	var ped_w := 0.26 if id == "r22" else (0.30 if id == "r66" else 0.34)
	var ped_h := 0.36
	var ped := grp(ck, 0.0, -0.05, pz + 0.08)
	ped.rotation.x = -0.48
	ped_draw = CockpitPanels.CivilPedestal.new()
	ped_draw.heli = self
	ped_draw.PS = 1400.0
	ped_draw.variant = "h135" if id == "h135" else ("bell407" if id == "bell407" else "robinson")
	ped_vp = panel_quad(ped_w, ped_h, 1400.0, ped, ped_draw)
	mk(rbox(ped_w + 0.032, ped_h + 0.032, 0.24, 0.018), panel_mat, 0, 0, -0.122, ped, false)
	# Center console box between the pilot & co-pilot seats with real 3D circuit breaker matrix!
	mk(rbox(ped_w + 0.02, 0.24, 0.56, 0.022), panel_mat, 0, -0.18, pz + 0.46, ck, false)
	for i in 6:
		for j in 2:
			mk(Gfx.cyl(0.006, 0.006, 0.012, 8), M.black, -0.08 + i * 0.032, -0.055, pz + 0.32 + j * 0.045, ck, false)
	var cbl := Label3D.new()
	cbl.text = "CIRCUIT BREAKERS"
	cbl.font_size = 20; cbl.pixel_size = 0.00065
	cbl.position = Vector3(0, -0.056, pz + 0.27)
	cbl.rotation.x = -PI / 2
	cbl.modulate = Color("cccccc"); cbl.outline_size = 0
	ck.add_child(cbl)
	# Lower pull-knobs / fuel valve on Robinson pedestal
	if is_rob:
		mk(Gfx.cyl(0.012, 0.012, 0.022, 12), M.red, -0.06, -0.10, 0.012, ped, false).rotation.x = PI / 2
		mk(Gfx.cyl(0.012, 0.012, 0.022, 12), M.black, 0.06, -0.10, 0.012, ped, false).rotation.x = PI / 2

# ------------------------------------------------------------------ Military Armored Side Consoles, Power Levers & Cockpit Tub
func _build_military_consoles_and_tub(id: String, ck: Node3D, pw: float, pz: float, panel_mat: Material, coam_mat: Material, is_sov: bool) -> void:
	var tub_w := 0.78 if id == "ah1" else 0.94
	var side_x := tub_w * 0.42
	# Armored cockpit floor + inner tub side-wall liners + sloped side sills + left & right angled switch consoles hugging the pilot!
	mk(Gfx.box(tub_w, 0.04, 1.35), coam_mat, 0, -0.32, pz + 0.46, ck, false)
	for sd in [-1.0, 1.0]:
		# Inner cockpit tub side-wall liner (matches interior enamel/NVG finish, seals open hull rim cleanly!)
		mk(Gfx.box(0.03, 0.42, 1.32), coam_mat, sd * (tub_w * 0.50), -0.11, pz + 0.45, ck, false)
		var cons := grp(ck, sd * side_x, -0.10, pz + 0.44)
		cons.rotation.z = sd * 0.16
		mk(rbox(0.20, 0.24, 0.92, 0.016), panel_mat, 0, -0.06, 0, cons, false)
		mk(rbox(0.21, 0.016, 0.90, 0.006), coam_mat, 0, 0.062, 0, cons, false)
		# Rows of 3D chrome toggle switches, rotary knobs & circuit breakers along both side consoles!
		for row in 6:
			var zz := -0.34 + row * 0.125
			for col_i in 3:
				var xx := -0.055 + col_i * 0.055
				mk(Gfx.cyl(0.0045, 0.0045, 0.016, 8), M.chrome if (row + col_i) % 2 == 0 else M.black, xx, 0.078, zz, cons, false)
			if row == 1:
				# Red safety switch guard
				mk(Gfx.box(0.022, 0.024, 0.036), M.red, 0.0, 0.082, zz, cons, false)
		# Rotary dimming/radio knobs
		for kz in [-0.26, 0.04, 0.28]:
			mk(Gfx.cyl(0.014, 0.016, 0.018, 12), M.rubber, -sd * 0.045, 0.078, kz, cons, false)
		# Backlit NVG green console sub-panel strip on Mi-35M / AH-64D / AH-1W
		if not is_sov:
			mk(Gfx.box(0.14, 0.004, 0.24), Gfx.unshaded(Color("163d24"), 0.8), 0, 0.072, -0.12, cons, false)

	# AH-64D Dual T700 Power Levers on left side console + Keyboard Display Unit (KDU) on right!
	if id == "ah64":
		var pwr := grp(ck, -side_x + 0.04, 0.02, pz + 0.22)
		mk(rbox(0.07, 0.06, 0.22, 0.008), M.black, 0, -0.02, 0, pwr, false)
		for lx in [-0.016, 0.016]:
			var l := grp(pwr, lx, 0, 0.02); l.rotation.x = 0.35
			mk(Gfx.cyl(0.005, 0.005, 0.11, 8), M.chrome, 0, 0.055, 0, l, false)
			mk(rbox(0.016, 0.022, 0.036, 0.004), M.rubber, 0, 0.11, 0, l, false)
	# Center lower console stub connecting panel down to cockpit floor
	mk(rbox(pw * 0.44, 0.34, 0.22, 0.016), panel_mat, 0, -0.10, pz + 0.02, ck, false)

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
	if fan_spin and S.elec:
		fan_spin.rotation.z += dt * 18.0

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
		var base_z := -0.62
		peds[0].position.z = base_z + C.ped * 0.06
		peds[1].position.z = base_z - C.ped * 0.06
	for sw in sw_nodes:
		sw[0].rotation.x = -0.55 if sw[1].call() else 0.55

	# Exterior & Cockpit lights
	var el: bool = S.elec
	var ldg_on: bool = el and S.ldg
	for l in navL: l.visible = el and S.nav
	var b_on: bool = S.get("beacon", false) or S.get("strobe", false)
	for l in strobeL: l.visible = el and b_on and fmod(t * 1.15, 1.0) < 0.10
	if ldg: ldg.light_energy = 32.0 if ldg_on else 0.0
	if ldg_flood: ldg_flood.light_energy = 16.0 if ldg_on else 0.0
	if taxi_omni: taxi_omni.light_energy = 3.6 if ldg_on else 0.0
	if ldg_lens: ldg_lens.emission_energy_multiplier = 9.0 if ldg_on else 0.15
	if dome_light:
		var dome_on: bool = (el or S.batt) and S.get("dome", false)
		dome_light.light_energy = 1.15 if dome_on else (0.18 if el else 0.0)

func redraw_panels() -> void:
	if panel_vp and pdraw:
		panel_vp.render_target_update_mode = SubViewport.UPDATE_ONCE
		pdraw.queue_redraw()
	if ped_vp and ped_draw:
		var on := 1 if sim.S.elec else 0
		if on != _ped_on:
			_ped_on = on
			ped_vp.render_target_update_mode = SubViewport.UPDATE_ONCE
			ped_draw.queue_redraw()

func cam_seat() -> Vector3:
	return spec.cam_seat
