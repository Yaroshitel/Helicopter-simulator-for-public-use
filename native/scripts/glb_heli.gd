class_name GlbHeli extends HeliBase
## Loads a Blender-exported .glb exterior model (res://models/<id>.glb), wires its named rotor/gear/glass nodes,
## and installs a museum-grade, physically shaded interactive 3D cockpit tailored to each real-life helicopter.

const Mi24CockpitCls := preload("res://scripts/mi24_cockpit.gd")
const Mi35CockpitCls := preload("res://scripts/mi35_cockpit.gd")

var spec: Dictionary
var rTilt: Node3D
var rSpin: Node3D
var trSpin: Node3D
var blur: MeshInstance3D
var gear_nodes: Array = []
var gear_state := 0.0   # 0 = down, 1 = retracted (Mi-24)

var cyc: Node3D; var col: Node3D; var grip: Node3D; var peds: Array = []
var sw_nodes: Array = [] # [pivot, getter, led_mat, cid]
var keyB: Node3D; var mixK: Node3D; var carbK: Node3D; var fuelL: Node3D; var rbL: Node3D
var fan_spin: Node3D     # Mi-24 iconic Soviet cockpit fan
var panel_vp: SubViewport
var pdraw: CockpitPanels.MainPanel
var ped_vp: SubViewport
var ped_draw: CockpitPanels.CivilPedestal
var _ped_on := -1
var mi24_ck: RefCounted = null
var mi35_ck: RefCounted = null
var mi24_gear_doors: Array = [] # {node: Node3D, base_rot: Vector3, kind: String}
var mi24_turret_yaw: Node3D = null
var mi24_turret_pitch: Node3D = null
var mi24_turret_barrels: Node3D = null
var mi24_wiper_pilot: Node3D = null
var mi24_wiper_gunner: Node3D = null
var _mi24_tyaw_base_y := 0.0
var _mi24_tpitch_base_x := 0.0
var _mi24_wp_base_z := 0.0
var _mi24_wg_base_z := 0.0
var navL: Array = []; var strobeL: Array = []
var ldg: SpotLight3D; var ldg_flood: SpotLight3D; var taxi_omni: OmniLight3D; var dome_light: OmniLight3D
var ldg_lens: StandardMaterial3D
var dome_lens_mat: StandardMaterial3D
var ang := 0.0; var tra := 0.0

func _init(s: Sim) -> void:
	sim = s
	spec = s.SPEC
	_init_mats()
	name = spec.short
	model = Node3D.new()
	model.position.y = float(spec.model_y)
	add_child(model)
	var ext := _load_glb()
	_setup_lights(ext)
	_build_cockpit()

func _load_glb() -> Node3D:
	var path: String = str(spec.get("model_path", ""))
	var scene_root := _load_glb_scene(path)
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

	if str(spec.id) == "mi24":
		mi24_gear_doors.clear()
		for gd_spec in [["Mi24_GearDoor_Nose", "nose"], ["Mi24_GearDoor_Left", "left"], ["Mi24_GearDoor_Right", "right"]]:
			var gd_n := _find_node(scene_root, gd_spec[0])
			if gd_n != null:
				mi24_gear_doors.append({node = gd_n, base_rot = gd_n.rotation, kind = gd_spec[1]})
		mi24_turret_yaw = _find_node(scene_root, "Mi24_TurretYaw")
		if mi24_turret_yaw != null:
			_mi24_tyaw_base_y = mi24_turret_yaw.rotation.y
		mi24_turret_pitch = _find_node(scene_root, "Mi24_TurretPitch")
		if mi24_turret_pitch != null:
			_mi24_tpitch_base_x = mi24_turret_pitch.rotation.x
		mi24_turret_barrels = _find_node(scene_root, "Mi24_TurretBarrels")
		mi24_wiper_pilot = _find_node(scene_root, "Mi24_Wiper_Pilot")
		if mi24_wiper_pilot != null:
			_mi24_wp_base_z = mi24_wiper_pilot.rotation.z
		mi24_wiper_gunner = _find_node(scene_root, "Mi24_Wiper_Gunner")
		if mi24_wiper_gunner != null:
			_mi24_wg_base_z = mi24_wiper_gunner.rotation.z
	elif str(spec.id) == "mi35":
		mi24_gear_doors.clear()
		for gd_spec in [["Mi35_GearDoor_Nose", "nose"], ["Mi35_GearDoor_Left", "left"], ["Mi35_GearDoor_Right", "right"]]:
			var gd_n := _find_node(scene_root, gd_spec[0])
			if gd_n != null:
				mi24_gear_doors.append({node = gd_n, base_rot = gd_n.rotation, kind = gd_spec[1]})
		mi24_turret_yaw = _find_node(scene_root, "Mi35_TurretYaw")
		if mi24_turret_yaw != null:
			_mi24_tyaw_base_y = mi24_turret_yaw.rotation.y
		mi24_turret_pitch = _find_node(scene_root, "Mi35_TurretPitch")
		if mi24_turret_pitch != null:
			_mi24_tpitch_base_x = mi24_turret_pitch.rotation.x
		mi24_turret_barrels = _find_node(scene_root, "Mi35_TurretBarrels")
		mi24_wiper_pilot = _find_node(scene_root, "Mi35_Wiper_Pilot")
		if mi24_wiper_pilot != null:
			_mi24_wp_base_z = mi24_wiper_pilot.rotation.z
		mi24_wiper_gunner = _find_node(scene_root, "Mi35_Wiper_Gunner")
		if mi24_wiper_gunner != null:
			_mi24_wg_base_z = mi24_wiper_gunner.rotation.z

	_tune_materials(scene_root)
	return scene_root

func _setup_lights(ext: Node3D = null) -> void:
	var le := _find_light_empties(ext)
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
	var p_nav_l: Vector3 = le.get("NavLeft", Vector3(-span, 1.35, -0.5))
	var p_nav_r: Vector3 = le.get("NavRight", Vector3(span, 1.35, -0.5))
	var p_nav_t: Vector3 = le.get("NavTail", Vector3(0.0, top_y * 0.72, tail_z))
	navL = [
		lt.call(Color(1, 0.12, 0.12), p_nav_l, 0.035),
		lt.call(Color(0.12, 1, 0.24), p_nav_r, 0.035),
		lt.call(Color(0.96, 0.96, 1.0), p_nav_t, 0.035)
	]
	var p_str_t: Vector3 = le.get("StrobeTop", Vector3(0.0, top_y * 0.95, tail_z - 0.25))
	strobeL = [lt.call(Color(1, 0.08, 0.06), p_str_t, 0.045)]
	if sim.IS_TWIN or le.has("StrobeBot"):
		var p_str_b: Vector3 = le.get("StrobeBot", Vector3(0.0, 0.42, 0.8))
		strobeL.append(lt.call(Color(1, 0.08, 0.06), p_str_b, 0.045))
	var p_ldg: Vector3 = le.get("LandingLight", Vector3(0.0, 0.85, nose_z))
	ldg = SpotLight3D.new()
	ldg.light_color = Color("fff6e6"); ldg.light_energy = 0.0
	ldg.spot_range = 650.0; ldg.spot_angle = 34.0; ldg.spot_attenuation = 0.50; ldg.spot_angle_attenuation = 0.65
	ldg.position = p_ldg
	model.add_child(ldg)
	ldg.look_at_from_position(ldg.position, Vector3(p_ldg.x, -1.5, p_ldg.z - 18.0))

	ldg_flood = SpotLight3D.new()
	ldg_flood.light_color = Color("fff1d8"); ldg_flood.light_energy = 0.0
	ldg_flood.spot_range = 175.0; ldg_flood.spot_angle = 68.0; ldg_flood.spot_attenuation = 0.62; ldg_flood.spot_angle_attenuation = 0.55
	ldg_flood.position = p_ldg + Vector3(0.0, -0.05, 0.0)
	model.add_child(ldg_flood)
	ldg_flood.look_at_from_position(ldg_flood.position, Vector3(p_ldg.x, -4.8, p_ldg.z - 10.0))

	taxi_omni = OmniLight3D.new()
	taxi_omni.light_color = Color("ffeed4"); taxi_omni.light_energy = 0.0
	taxi_omni.omni_range = 32.0; taxi_omni.omni_attenuation = 1.05
	taxi_omni.position = p_ldg + Vector3(0.0, 0.0, -0.5)
	model.add_child(taxi_omni)

	ldg_lens = Gfx.unshaded(Color("fff4dc"), 0.2)
	mk(Gfx.sphere(0.055, 12, 8), ldg_lens, p_ldg.x, p_ldg.y - 0.03, p_ldg.z + 0.04, null, false)

	var seat_l: Vector3 = spec.cam_seat - Vector3(0, float(spec.model_y), 0)
	var nvg: bool = str(spec.id) in ["mi35", "ah64", "ah1"]
	var sov: bool = str(spec.id) == "mi24"
	dome_light = OmniLight3D.new()
	dome_light.light_color = Color("70ffa8") if nvg else Color("ffe8c8")
	dome_light.light_energy = 0.0; dome_light.light_specular = 0.08; dome_light.omni_range = 3.2; dome_light.omni_attenuation = 1.2
	dome_light.position = seat_l + Vector3(0.0, 0.34, -0.08)
	model.add_child(dome_light)
	setup_cockpit_lighting(seat_l, nvg, sov)

# ==============================================================================
# MUSEUM-GRADE 3D COCKPIT BUILDER (ALL 8 GLB HELICOPTERS)
# ==============================================================================

func _build_cockpit() -> void:
	var id: String = spec.id
	if id == "mi24":
		mi24_ck = Mi24CockpitCls.build(self)
		return
	if id == "mi35":
		mi35_ck = Mi35CockpitCls.build(self)
		return
	var seat: Vector3 = spec.cam_seat - Vector3(0, float(spec.model_y), 0)
	var is_mil := id in ["mi24", "mi35", "ah64", "ah1"]
	var is_rob := id in ["r22", "r66"]
	var is_sov := id == "mi24"
	var is_nvg := id in ["mi35", "ah64", "ah1"]

	# Cockpit anchor centered laterally inside cabin tub (X=0), grounded below pilot eye
	var ck := grp(model, 0.0, seat.y - 0.52, seat.z)

	# Panel dimensions, distance & tilt tailored to each real-life cockpit
	var pw := 0.62; var ph := 0.34; var pz := -0.68; var py := 0.27; var tilt := -0.24
	var panel_col := Color("242930")
	match id:
		"r22":     pw = 0.62; ph = 0.37; pz = -0.64; py = 0.26; tilt = -0.24; panel_col = Color("262a31")
		"r66":     pw = 0.64; ph = 0.34; pz = -0.70; py = 0.26; tilt = -0.25; panel_col = Color("232830")
		"bell407": pw = 0.72; ph = 0.34; pz = -0.72; py = 0.26; tilt = -0.24; panel_col = Color("21262d")
		"h135":    pw = 0.76; ph = 0.33; pz = -0.72; py = 0.26; tilt = -0.23; panel_col = Color("22272f")
		"mi24":    pw = 0.62; ph = 0.36; pz = -0.64; py = 0.27; tilt = -0.22; panel_col = Color("366a6f")
		"mi35":    pw = 0.64; ph = 0.36; pz = -0.64; py = 0.27; tilt = -0.22; panel_col = Color("1f242c")
		"ah64":    pw = 0.64; ph = 0.38; pz = -0.64; py = 0.27; tilt = -0.22; panel_col = Color("1e2228")
		"ah1":     pw = 0.54; ph = 0.36; pz = -0.62; py = 0.27; tilt = -0.22; panel_col = Color("22262d")

	var panel_mat := crinkle_mat(panel_col, 0.62, 0.14, 18.0)
	var coam_mat := crinkle_mat(Color("22262c") if not is_sov else Color("283e40"), 0.56, 0.12, 16.0)
	var gs_style := "soviet" if is_sov else ("nvg" if is_nvg else "civil")

	# 1. Main Instrument Panel Housing + Sculpted Stitched Vinyl Glare Shield + Corner Fasteners
	var panel := grp(ck, 0.0, py, pz)
	panel.rotation.x = tilt
	pdraw = CockpitPanels.MainPanel.new()
	pdraw.heli = self
	pdraw.PS = 1400.0
	pdraw.gauges_def = _make_gauges_def(id)
	pdraw.sw_defs = _make_switch_defs(id, pw)
	panel_vp = panel_quad(pw, ph, 1400.0, panel, pdraw, 0.34, 0.55)

	mk(rbox(pw + 0.048, ph + 0.048, 0.17, 0.020), panel_mat, 0, 0, -0.086, panel, false)
	CockpitDetail.glareshield(self, panel, pw + 0.09, 0.23, ph * 0.5 + 0.024, 0.032, gs_style)
	for sx in [-pw * 0.48, pw * 0.48]:
		for sy in [-ph * 0.46, ph * 0.46]:
			screw(sx, sy, 0.003, panel, 0.0044)

	# 2. Authentic 3D Stepped Instrument Bezels + Silver Chamfers + 4 Corner Screws + Setting Knobs!
	for g in pdraw.gauges_def:
		CockpitDetail.gauge_bezel(self, panel, g, is_sov)
		var hit_id: String = "galt" if (not sim.IS_TURBINE and str(g.id) == "alt") else str(g.id)
		hit(hit_id, Vector3(float(g.r) * 1.8, float(g.r) * 1.8, 0.014), float(g.x), float(g.y), 0.009, panel)
	hit("ann" if not sim.IS_TURBINE else "mAnn", Vector3(pw * 0.86, 0.028, 0.012), 0.0, ph * 0.45, 0.006, panel)

	# 3. 3D Chamfered MFD Bezel Frames, High-Contrast Tactile OSB/Softkeys & Dual-Concentric Knobs
	_add_mfd_hardware(id, pw, ph, panel, is_nvg)

	# 4. Glare-Shield Upper Hardware (Compass / Gunsight / HUD / Fire T-Handles / Placards / Visors)
	_add_glareshield_hardware(id, pw, ph, panel, coam_mat)

	# 5. Clickable Lower Switch Row — Gleaming Machined Toggles with Hex Nuts, Luminous Tips, Hinged Guards & LEDs!
	var sw_y := -0.088 if id == "r22" else (-ph * 0.40)
	var sw_sc := 0.86 if pdraw.sw_defs.size() >= 11 else 0.94
	for sd in pdraw.sw_defs:
		_mount_toggle(panel, str(sd[0]), Vector3(float(sd[1]), sw_y, 0.001), sd[2], is_nvg, sw_sc)
	if not sim.IS_TURBINE:
		# Detailed 3D rotating ignition key barrel (OFF / R / L / BOTH / START) on R22 panel
		var keyG := grp(panel, 0.425 * pw, sw_y, 0.004)
		mk(Gfx.cyl(0.016, 0.017, 0.004, 18), M.gunmetal, 0, 0, 0.002, keyG, false).rotation.x = PI / 2
		mk(Gfx.cyl(0.013, 0.014, 0.008, 6), M.chrome, 0, 0, 0.005, keyG, false).rotation.x = PI / 2
		mk(Gfx.cyl(0.0095, 0.0095, 0.010, 14), M.brushed, 0, 0, 0.007, keyG, false).rotation.x = PI / 2
		keyB = grp(keyG, 0, 0, 0.010)
		mk(rbox(0.010, 0.028, 0.005, 0.002), M.brass, 0, 0.003, 0.008, keyB, false)
		mk(Gfx.torus(0.007, 0.0012, 12, 6), M.chrome, 0, -0.014, 0.012, keyB, false)
		mk(rbox(0.013, 0.022, 0.0026, 0.0015), M.red_anod, 0, -0.028, 0.013, keyB, false)
		hit("key", Vector3(0.052, 0.052, 0.042), 0, 0, 0.012, keyG)
		# Dedicated unobstructed lower panel strip for Rotor Brake, Fuel Valve, Mixture & Carb Heat (above cyclic & console!)
		var cy2 := -0.148
		rbL = CockpitDetail.pull_knob(self, panel, Vector3(-0.21, cy2, 0.002), M.red_anod, true)
		hit("rbrake", Vector3(0.064, 0.048, 0.058), -0.21, cy2, 0.022, panel)
		var fv_base := grp(panel, -0.07, cy2, 0.004)
		mk(Gfx.cyl(0.012, 0.013, 0.008, 16), M.brushed, 0, 0, 0.004, fv_base, false).rotation.x = PI / 2
		fuelL = grp(fv_base, 0, 0, 0.008)
		mk(Gfx.cyl(0.006, 0.006, 0.012, 12), M.chrome, 0, 0, 0.004, fuelL, false).rotation.x = PI / 2
		mk(rbox(0.014, 0.042, 0.012, 0.004), M.red_anod, 0, 0.014, 0.008, fuelL, false)
		hit("fuelV", Vector3(0.058, 0.048, 0.048), 0, 0, 0.014, fv_base)
		mixK = CockpitDetail.pull_knob(self, panel, Vector3(0.07, cy2, 0.002), M.red_anod, false)
		hit("mix", Vector3(0.056, 0.048, 0.058), 0.07, cy2, 0.022, panel)
		carbK = CockpitDetail.pull_knob(self, panel, Vector3(0.21, cy2, 0.002), M.knurl, false)
		hit("carb", Vector3(0.056, 0.048, 0.058), 0.21, cy2, 0.022, panel)

	# 6. Physical Cabin Enclosure: Pedestal + CBs + Trim + Overhead (Civil) OR Armored Consoles + Tub + Looms (Military)
	if not is_mil:
		_build_civil_pedestal_and_cabin(id, ck, pw, pz, panel_mat, panel_col, is_rob, is_nvg)
	else:
		_build_military_consoles_and_tub(id, ck, pw, pz, panel_mat, panel_col, coam_mat, is_sov, is_nvg)

	# 7. Flight Controls: Robinson T-Bar Cyclic vs Combat Cyclic, Collective + Twist Grip, Brushed Rudder Pedals
	var px_off := seat.x
	if is_rob:
		cyc = grp(ck, 0.0, -0.22, -0.24)
		mk(Gfx.cyl(0.052, 0.030, 0.09, 14), M.leather_dark, 0, 0.025, 0, cyc, false)
		mk(Gfx.torus(0.052, 0.004, 16, 6), M.chrome, 0, 0.002, 0, cyc, false)
		mk(Gfx.cyl(0.018, 0.022, 0.36, 12), M.gunmetal, 0, 0.20, 0, cyc, false)
		var bar_w := 0.44 if id == "r22" else 0.54
		mk(Gfx.cyl(0.014, 0.014, bar_w, 10), M.gunmetal, 0.02, 0.38, 0, cyc, false).rotation.z = PI / 2
		mk(Gfx.cyl(0.022, 0.022, 0.042, 12), M.chrome, 0, 0.38, 0, cyc, false)
		for gx in [-bar_w * 0.44, bar_w * 0.48]:
			mk(Gfx.cyl(0.020, 0.018, 0.11, 14), M.rubber, gx, 0.43, 0, cyc, false)
			for rk in 4:
				mk(Gfx.torus(0.0195, 0.0018, 14, 5), M.gunmetal, gx, 0.395 + rk * 0.022, 0, cyc, false)
			mk(Gfx.sphere(0.020, 10, 6), M.rubber, gx, 0.485, 0, cyc, false)
			mk(Gfx.cyl(0.0065, 0.0065, 0.011, 10), M.red_anod, gx + 0.010, 0.475, -0.016, cyc, false).rotation.x = PI / 2
			mk(Gfx.cyl(0.007, 0.0055, 0.012, 8), M.knurl, gx - 0.005, 0.495, 0.006, cyc, false)
		hit("cyc", Vector3(0.14, 0.18, 0.12), px_off, 0.42, 0, cyc)
	else:
		cyc = grp(ck, px_off, -0.22, -0.28)
		mk(Gfx.cyl(0.056, 0.032, 0.09, 14), M.leather_dark, 0, 0.025, 0, cyc, false)
		mk(Gfx.torus(0.056, 0.004, 16, 6), M.chrome, 0, 0.002, 0, cyc, false)
		mk(Gfx.cyl(0.015, 0.019, 0.38, 12), M.gunmetal, 0, 0.20, 0, cyc, false)
		mk(rbox(0.044, 0.12, 0.052, 0.015), M.rubber, 0, 0.41, 0, cyc, false)
		# Multi-hat combat/autopilot cyclic head + red weapon/trim release button + chrome guard
		mk(Gfx.cyl(0.011, 0.013, 0.018, 10), M.knurl, 0, 0.460, 0.018, cyc, false).rotation.x = PI / 2
		mk(Gfx.cyl(0.007, 0.007, 0.004, 10), M.chrome, 0, 0.460, 0.027, cyc, false).rotation.x = PI / 2
		mk(Gfx.sphere(0.0075, 8, 6), M.red_anod, 0.016, 0.448, 0.018, cyc, false)
		mk(Gfx.sphere(0.006, 8, 6), M.yellow_anod, -0.015, 0.445, 0.016, cyc, false)
		hit("cyc", Vector3(0.12, 0.20, 0.12), 0, 0.38, 0, cyc)

	col = grp(ck, px_off - (0.24 if not is_mil else 0.27), -0.10, 0.04)
	mk(Gfx.cyl(0.014, 0.018, 0.48, 12), M.gunmetal, 0, 0, -0.24, col, false).rotation.x = PI / 2
	mk(Gfx.cyl(0.023, 0.023, 0.020, 14), M.chrome, 0, 0, -0.42, col, false).rotation.x = PI / 2
	grip = grp(col, 0, 0, -0.49)
	mk(Gfx.cyl(0.023, 0.023, 0.12, 16), M.rubber, 0, 0, 0, grip, false).rotation.x = PI / 2
	for k in 4:
		mk(Gfx.torus(0.0235, 0.0025, 16, 4), M.gunmetal, 0, 0, -0.045 + k * 0.028, grip, false)
	mk(rbox(0.058, 0.048, 0.066, 0.010), M.gunmetal, 0, 0.022, -0.082, grip, false)
	mk(Gfx.cyl(0.005, 0.005, 0.015, 8), M.chrome, 0.016, 0.046, -0.080, grip, false)
	mk(Gfx.sphere(0.006, 8, 6), M.red_anod, -0.015, 0.046, -0.082, grip, false)
	hit("coll", Vector3(0.08, 0.08, 0.36), 0, 0, -0.26, col)
	hit("twist", Vector3(0.08, 0.08, 0.15), 0, 0, -0.49, col)

	for px in [px_off - 0.12, px_off + 0.12]:
		var p := grp(ck, px, -0.14, pz + 0.05)
		p.rotation.x = -0.48
		mk(rbox(0.082, 0.120, 0.020, 0.006), M.gunmetal, 0, 0, 0, p, false)
		for tk in 4:
			mk(Gfx.box(0.066, 0.011, 0.005), M.brushed, 0, -0.038 + tk * 0.025, 0.011, p, false)
		mk(Gfx.cyl(0.010, 0.010, 0.13, 8), M.steel, px, -0.20, pz + 0.08, ck, false)
		peds.append(p)
	hit("ped", Vector3(0.30, 0.14, 0.08), px_off, -0.14, pz + 0.05, ck)

# ------------------------------------------------------------------ Per-aircraft round gauge definitions (exact positions for 3D bezels!)
func _make_gauges_def(id: String) -> Array:
	match id:
		"r22":
			return [
				{id = "tach", x = -0.195, y = 0.096, r = 0.043, o = {min = 0, max = 110, a0 = 0.72 * PI, a1 = 2.28 * PI, maj = 20, mn = 5, lab = [0, 40, 80, 100], arcs = [[97, 104, "#2bb24c", 0.84], [104, 110, "#dd2222", 0.84]], t = "ENG/ROTOR"}},
				{id = "asi",  x = -0.098, y = 0.096, r = 0.043, o = {min = 0, max = 120, a0 = -0.5 * PI + 0.22, a1 = 1.5 * PI - 0.22, maj = 20, mn = 5, lab = [0, 20, 40, 60, 80, 100, 120], arcs = [[102, 120, "#dd2222", 0.86]], t = "KNOTS"}},
				{id = "ai",   x =  0.000, y = 0.096, r = 0.046},
				{id = "alt",  x =  0.098, y = 0.096, r = 0.043, o = {min = 0, max = 10, a0 = -0.5 * PI, a1 = 1.5 * PI, maj = 1, mn = 0.2, lab = [0, 2, 4, 6, 8], t = "ALT 100ft"}},
				{id = "map",  x = -0.195, y = 0.004, r = 0.041, o = {min = 10, max = 30, a0 = 0.72 * PI, a1 = 2.28 * PI, maj = 5, mn = 1, lab = [10, 15, 20, 25, 30], arcs = [[15, 23, "#2bb24c", 0.84], [24, 30, "#dd2222", 0.84]], t = "MAN PRESS"}},
				{id = "vsi",  x = -0.098, y = 0.004, r = 0.041, o = {min = -2, max = 2, a0 = 0.1 * PI, a1 = 1.9 * PI, maj = 1, mn = 0.2, lab = [-2, -1, 0, 1, 2], t = "VSI x1000"}},
				{id = "dg",   x =  0.000, y = 0.004, r = 0.043},
				{id = "cat",  x =  0.098, y = 0.004, r = 0.036, o = {min = -30, max = 30, a0 = 0.75 * PI, a1 = 2.25 * PI, maj = 15, mn = 5, lab = [-30, 0, 30], arcs = [[-15, 5, "#ffb000", 0.84]], t = "CARB °C"}},
				{id = "oilp", x =  0.198, y = 0.102, r = 0.028, o = {min = 0, max = 100, a0 = 0.75 * PI, a1 = 2.25 * PI, maj = 25, mn = 10, lab = [0, 50, 100], arcs = [[55, 95, "#2bb24c", 0.84]], t = "OIL P"}},
				{id = "oilt", x =  0.198, y = 0.040, r = 0.028, o = {min = 50, max = 250, a0 = 0.75 * PI, a1 = 2.25 * PI, maj = 50, mn = 25, lab = [50, 150, 250], arcs = [[100, 210, "#2bb24c", 0.84]], t = "OIL T"}},
				{id = "fuel", x =  0.198, y = -0.020, r = 0.028, o = {min = 0, max = 100, a0 = 0.75 * PI, a1 = 2.25 * PI, maj = 25, mn = 10, lab = [0, 50, 100], arcs = [[0, 15, "#dd2222", 0.84]], t = "FUEL"}},
			]
		"r66":
			return [
				{id = "tach", x = 0.065, y = 0.068, r = 0.044, o = {min = 0, max = 110, a0 = 0.72 * PI, a1 = 2.28 * PI, maj = 20, mn = 5, lab = [0, 40, 80, 100], arcs = [[95, 104, "#2bb24c", 0.84], [104, 110, "#dd2222", 0.84]], t = "N2 / NR %"}},
				{id = "trq",  x = 0.168, y = 0.068, r = 0.044, o = {min = 0, max = 110, a0 = 0.72 * PI, a1 = 2.28 * PI, maj = 20, mn = 5, lab = [0, 40, 80, 100], arcs = [[0, 85, "#2bb24c", 0.84], [85, 100, "#ffb000", 0.84], [100, 110, "#dd2222", 0.84]], t = "TORQUE %"}},
				{id = "eng",  x = 0.258, y = 0.068, r = 0.034, o = {min = 0, max = 110, a0 = 0.75 * PI, a1 = 2.25 * PI, maj = 25, mn = 5, lab = [0, 50, 100], arcs = [[60, 100, "#2bb24c", 0.84]], t = "N1 %"}},
				{id = "egt",  x = 0.065, y = -0.026, r = 0.040, o = {min = 100, max = 1000, a0 = 0.75 * PI, a1 = 2.25 * PI, maj = 200, mn = 50, lab = [200, 600, 900], arcs = [[400, 780, "#2bb24c", 0.84], [780, 950, "#dd2222", 0.84]], t = "MGT °C"}},
				{id = "fuel", x = 0.168, y = -0.026, r = 0.036, o = {min = 0, max = 100, a0 = 0.75 * PI, a1 = 2.25 * PI, maj = 25, mn = 10, lab = [0, 50, 100], arcs = [[0, 15, "#dd2222", 0.84]], t = "FUEL %"}},
				{id = "oilp", x = 0.258, y = -0.026, r = 0.034, o = {min = 0, max = 100, a0 = 0.75 * PI, a1 = 2.25 * PI, maj = 25, mn = 10, lab = [0, 50, 100], arcs = [[45, 90, "#2bb24c", 0.84]], t = "OIL PSI"}},
			]
		"bell407":
			return [
				{id = "ai",  x = 0.0, y = 0.068, r = 0.038},
				{id = "alt", x = 0.0, y = -0.024, r = 0.036, o = {min = 0, max = 10, a0 = -0.5 * PI, a1 = 1.5 * PI, maj = 1, mn = 0.2, lab = [0, 2, 4, 6, 8], t = "STBY ALT"}},
			]
		"h135":
			return []
		"mi24":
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
			return [
				{id = "ai",  x = 0.0, y = 0.092, r = 0.034},
				{id = "asi", x = 0.0, y = 0.016, r = 0.032, o = {min = 0, max = 350, a0 = -0.5 * PI + 0.22, a1 = 1.5 * PI - 0.22, maj = 100, mn = 25, lab = [0, 100, 200, 300], t = "км/ч"}},
				{id = "alt", x = 0.0, y = -0.056, r = 0.032, o = {min = 0, max = 10, a0 = -0.5 * PI, a1 = 1.5 * PI, maj = 2, mn = 0.5, lab = [0, 2, 4, 6, 8], t = "H м"}},
			]
		"ah64":
			return [
				{id = "ai",  x = 0.0, y = 0.072, r = 0.033},
				{id = "asi", x = 0.0, y = 0.002, r = 0.030, o = {min = 0, max = 200, a0 = -0.5 * PI + 0.22, a1 = 1.5 * PI - 0.22, maj = 40, mn = 10, lab = [0, 80, 160], t = "KTS"}},
				{id = "alt", x = 0.0, y = -0.064, r = 0.030, o = {min = 0, max = 10, a0 = -0.5 * PI, a1 = 1.5 * PI, maj = 2, mn = 0.5, lab = [0, 2, 4, 6, 8], t = "ALT"}},
			]
		"ah1":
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

func _mount_toggle(parent: Node3D, cid: String, pos: Vector3, getter: Callable, is_nvg: bool, sc := 0.90) -> void:
	var is_guard := cid in ["clutch", "mfcL", "mfcR"]
	var is_red := cid in ["rbrake", "mpbrake", "mfcL", "mfcR", "clutch", "mapuX", "mabort", "mbeacon", "strobe"]
	var is_yel := cid in ["batt", "mhyd", "mapuS", "mgenL", "mgenR", "alt"]
	var tip := "red" if is_red else ("yellow" if is_yel else "white")
	var lcol := Color("ff5038") if is_red else (Color("48ff98") if is_nvg else Color("44ee88"))
	var res := CockpitDetail.toggle(self, parent, pos, {
		guard = is_guard, tip = tip, led = true, led_col = lcol, scale = sc
	})
	sw_nodes.append([res.pivot, getter, res.led_mat, cid])
	hit(cid, Vector3(0.044, 0.050, 0.042), 0, 0, 0.020, res.root)

func _build_sub_switch_panel(parent: Node3D, w: float, h: float, title: String, bg_col: Color, text_col: Color, defs: Array, is_nvg: bool, sc := 0.84) -> void:
	var sd := CockpitPanels.SubSwitchPanel.new()
	sd.heli = self
	sd.PS = 1400.0
	sd.bg_col = bg_col
	sd.text_col = text_col
	sd.title = title
	sd.sw_defs = defs
	panel_quad(w, h, 1400.0, parent, sd, 0.14, 0.45)
	for d in defs:
		_mount_toggle(parent, str(d[0]), Vector3(float(d[1]), float(d[2]), 0.001), d[3], is_nvg, sc)

func _make_switch_defs(_id: String, pw: float) -> Array:
	var items: Array
	var x0 := -0.452
	var x1 := 0.452
	if not sim.IS_TURBINE:
		# Piston (R22): 9 main-panel toggles + 3D rotating ignition key barrel on far right (+0.425 * pw)
		x0 = -0.445; x1 = 0.295
		items = [
			["clutch", func(): return sim.S.clutch, "CLTCH"],
			["batt",   func(): return sim.S.batt,   "BATT"],
			["alt",    func(): return sim.S.alt,    "ALT"],
			["avion",  func(): return sim.S.avion,  "AVION"],
			["gov",    func(): return sim.S.gov,    "GOV"],
			["strobe", func(): return sim.S.strobe, "STRB"],
			["nav",    func(): return sim.S.nav,    "NAV"],
			["ldg",    func(): return sim.S.ldg,    "LDG"],
			["dome",   func(): return sim.S.dome,   "DOME"],
		]
	elif sim.N_ENG == 1:
		# Single-turbine (R66, Bell 407): all 12 cockpit switches directly on main instrument panel
		x0 = -0.455; x1 = 0.455
		items = [
			["rbrake",  func(): return sim.S.rbrake, "R-BRK"],
			["batt",    func(): return sim.S.batt,   "BATT"],
			["mbeacon", func(): return sim.S.beacon, "BCN"],
			["msvc",    func(): return sim.S.svc,    "PUMP"],
			["mfcL",    func(): return sim.S.fcock[0], "FUEL"],
			["mcondL",  func(): return sim.S.cond[0], "COND"],
			["mstart",  func(): return sim.S.eng[0].running or sim.S.eng[0].start, "START"],
			["mgenL",   func(): return sim.S.genL,   "GEN"],
			["mhyd",    func(): return sim.S.hyd,    "HYD"],
			["nav",     func(): return sim.S.nav,    "NAV"],
			["ldg",     func(): return sim.S.ldg,    "LDG"],
			["dome",    func(): return sim.S.dome,   "DOME"],
		]
	else:
		# Twin-turbine (H135, Mi-24V, Mi-35M, AH-64D, AH-1W): Engine/Fuel/APU/Hydraulics row on main panel
		# (Electrical, Brakes & Lights live on H135 overhead panel or Military right side console)
		x0 = -0.452; x1 = 0.452
		items = [
			["msvc",   func(): return sim.S.svc, "PUMP"],
			["mpL",    func(): return sim.S.pL and sim.S.pR, "TANKS"],
			["mfcL",   func(): return sim.S.fcock[0], "FUEL1"],
			["mfcR",   func(): return sim.S.fcock[1], "FUEL2"],
			["mapuS",  func(): return sim.S.apu.on or sim.S.apu.start, "APU+"],
			["mapuX",  func(): return sim.S.apu.on, "APU-"],
			["msel",   func(): return sim.S.sel == 1, "SEL"],
			["mstart", func(): return sim.S.eng[sim.S.sel].start or sim.S.eng[sim.S.sel].running, "START"],
			["mcondL", func(): return sim.S.cond[0], "ENG1"],
			["mcondR", func(): return sim.S.cond[1], "ENG2"],
			["mhyd",   func(): return sim.S.hyd, "HYD"],
		]
	var out: Array = []
	var n := items.size()
	for i in n:
		var xf := lerpf(x0, x1, float(i) / maxf(1.0, float(n - 1)))
		out.append([items[i][0], xf * pw, items[i][1], items[i][2]])
	return out

# ------------------------------------------------------------------ 3D Chamfered MFD Frames, High-Contrast OSBs & Knobs
func _add_mfd_hardware(id: String, pw: float, ph: float, panel: Node3D, is_nvg: bool) -> void:
	var key_pip_mat: Material = Gfx.unshaded(Color("34c468"), 0.7) if is_nvg else M.white_ring
	var frame_rect := func(cx: float, cy: float, w: float, h: float, osb_per_side: int, bottom_softkeys: int, knobs: bool):
		var t := 0.011; var d := 0.012
		# Stepped gunmetal bezel frame + crisp brushed-aluminum inner accent bevel + 4 corner screws
		mk(Gfx.box(w + t * 2, t, d), M.gunmetal, cx, cy + h * 0.5 + t * 0.5, d * 0.5, panel, false)
		mk(Gfx.box(w + t * 2, t, d), M.gunmetal, cx, cy - h * 0.5 - t * 0.5, d * 0.5, panel, false)
		mk(Gfx.box(t, h, d), M.gunmetal, cx - w * 0.5 - t * 0.5, cy, d * 0.5, panel, false)
		mk(Gfx.box(t, h, d), M.gunmetal, cx + w * 0.5 + t * 0.5, cy, d * 0.5, panel, false)
		# Crisp inner metallic rim catching light around every glass screen!
		var it := 0.0020
		mk(Gfx.box(w + it * 2, it, 0.002), M.brushed, cx, cy + h * 0.5, d + 0.0005, panel, false)
		mk(Gfx.box(w + it * 2, it, 0.002), M.brushed, cx, cy - h * 0.5, d + 0.0005, panel, false)
		mk(Gfx.box(it, h, 0.002), M.brushed, cx - w * 0.5, cy, d + 0.0005, panel, false)
		mk(Gfx.box(it, h, 0.002), M.brushed, cx + w * 0.5, cy, d + 0.0005, panel, false)
		for sx in [-w * 0.5 - t * 0.55, w * 0.5 + t * 0.55]:
			for sy in [-h * 0.5 - t * 0.55, h * 0.5 + t * 0.55]:
				screw(cx + sx, cy + sy, d + 0.0005, panel, 0.0028)
		if osb_per_side > 0:
			for k in osb_per_side:
				var f := -0.38 + (float(k) / maxf(1.0, float(osb_per_side - 1))) * 0.76
				# Top / bottom OSB keys with crisp visible keycap + glowing/white indicator pip!
				for sy in [cy + h * 0.5 + t * 0.52, cy - h * 0.5 - t * 0.52]:
					mk(rbox(0.013, 0.008, 0.008, 0.0018), M.knurl, cx + f * w, sy, d + 0.0025, panel, false)
					mk(Gfx.box(0.008, 0.0024, 0.002), key_pip_mat, cx + f * w, sy, d + 0.0068, panel, false)
				for sx in [cx - w * 0.5 - t * 0.52, cx + w * 0.5 + t * 0.52]:
					mk(rbox(0.008, 0.013, 0.008, 0.0018), M.knurl, sx, cy + f * h, d + 0.0025, panel, false)
					mk(Gfx.box(0.0024, 0.008, 0.002), key_pip_mat, sx, cy + f * h, d + 0.0068, panel, false)
			# Corner BRT / VID rotary knobs on tactical MPDs
			for kx in [-w * 0.5 - t * 0.5, w * 0.5 + t * 0.5]:
				CockpitDetail.rotary(self, panel, Vector3(cx + kx, cy - h * 0.5 - t * 0.55, d * 0.6), 0.0068, false)
		if bottom_softkeys > 0:
			for k in bottom_softkeys:
				var f := -0.43 + (float(k) / maxf(1.0, float(bottom_softkeys - 1))) * 0.86
				mk(rbox(0.012, 0.007, 0.007, 0.0016), M.knurl, cx + f * w, cy - h * 0.5 - t * 0.52, d + 0.002, panel, false)
				mk(Gfx.box(0.0075, 0.0020, 0.002), key_pip_mat, cx + f * w, cy - h * 0.5 - t * 0.52, d + 0.0058, panel, false)
		if knobs:
			for kx in [-w * 0.45, w * 0.45]:
				CockpitDetail.dual_knob(self, panel, Vector3(cx + kx, cy - h * 0.36, d * 0.7), 0.0092)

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
			frame_rect.call(-pw * 0.285, ph * 0.045, pw * 0.35, ph * 0.51, 6, 0, false)
			frame_rect.call( pw * 0.285, ph * 0.045, pw * 0.35, ph * 0.51, 6, 0, false)
			frame_rect.call(0.0, ph * 0.405, pw * 0.52, ph * 0.13, 0, 4, false)
		"ah1":
			frame_rect.call(pw * 0.34, -ph * 0.08, pw * 0.23, ph * 0.26, 0, 4, true)

# ------------------------------------------------------------------ Glare-Shield Upper Hardware (Compass / Gunsight / HUD / Fire Handles / Placards)
func _add_glareshield_hardware(id: String, pw: float, ph: float, panel: Node3D, coam_mat: Material) -> void:
	var top_y := ph * 0.5 + 0.042
	if id in ["r22", "r66", "bell407", "h135"]:
		CockpitDetail.compass(self, panel, Vector3(0.0 if id in ["r22", "r66"] else 0.02, top_y + 0.024, 0.02), false)
		var p_hdr := "ROBINSON R22 BETA II" if id == "r22" else ("ROBINSON R66 TURBINE" if id == "r66" else ("BELL 407GXi · G1000H" if id == "bell407" else "AIRBUS H135 · HELIONIX"))
		var p_sub := "VNE 102 KT · RPM 101-104%" if id == "r22" else ("VNE 140 KT · RR300 300 SHP" if id == "r66" else ("VNE 140 KT · M250-C47E" if id == "bell407" else "VNE 140 KT · TWIN ARRIUS 2B2+"))
		var px_pl := pw * 0.27 if id in ["bell407", "h135"] else -pw * 0.27
		CockpitDetail.placard(self, panel, Vector3(px_pl, top_y + 0.003, 0.115), Vector3(-0.55, 0, 0), 0.17, 0.028, p_hdr, p_sub, "dark")
		if id in ["bell407", "h135"]:
			CockpitDetail.pushbutton(self, panel, Vector3(-0.22, top_y - 0.002, 0.125), Color("e02620"), true, 1.05)
			CockpitDetail.pushbutton(self, panel, Vector3(-0.165, top_y - 0.002, 0.125), Color("f0a818"), true, 1.05)
	elif id == "mi24":
		# Authentic Soviet ASP-17V computing reflector gunsight + properly strut-bolted DV-3 fan + KI-13 compass!
		var sight := grp(panel, 0.0, top_y + 0.012, 0.02)
		mk(rbox(0.12, 0.052, 0.13, 0.008), M.gunmetal, 0, 0.012, -0.01, sight, false)
		CockpitDetail.rotary(self, sight, Vector3(-0.068, 0.022, 0.0), 0.018, true)
		mk(Gfx.cyl(0.032, 0.036, 0.030, 18), M.gunmetal, 0, 0.044, 0.0, sight, false)
		mk(Gfx.torus(0.031, 0.003, 18, 6), M.brushed, 0, 0.058, 0.0, sight, false)
		var hud_g := StandardMaterial3D.new()
		hud_g.albedo_color = Color(1.0, 0.68, 0.16, 0.14)
		hud_g.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		hud_g.roughness = 0.02; hud_g.cull_mode = BaseMaterial3D.CULL_DISABLED
		var hg := grp(sight, 0, 0.098, 0.01)
		hg.rotation.x = 0.42
		mk(Gfx.box(0.125, 0.105, 0.003), hud_g, 0, 0, 0, hg, false)
		mk(Gfx.box(0.007, 0.11, 0.009), M.gunmetal, -0.065, 0, 0, hg, false)
		mk(Gfx.box(0.007, 0.11, 0.009), M.gunmetal,  0.065, 0, 0, hg, false)
		mk(Gfx.torus(0.022, 0.0014, 24, 6), Gfx.unshaded(Color("ffae24"), 3.2), 0, 0.005, 0.002, hg, false).rotation.x = PI / 2
		mk(Gfx.sphere(0.0025, 8, 6), Gfx.unshaded(Color("ffae24"), 4.0), 0, 0.005, 0.002, hg, false)
		# Bolted DV-3 Soviet rubber-bladed cockpit ventilation fan with sturdy mounting arm attached to glare-shield corner!
		var fgrp := grp(panel, -pw * 0.38, top_y + 0.15, 0.12)
		mk(Gfx.cyl(0.026, 0.030, 0.058, 14), M.gunmetal, 0, 0, -0.03, fgrp, false).rotation.x = PI / 2
		mk(Gfx.torus(0.028, 0.003, 14, 6), M.chrome, 0, 0, -0.002, fgrp, false).rotation.x = PI / 2
		mk(Gfx.torus(0.068, 0.0045, 22, 6), M.gunmetal, 0, 0, 0.012, fgrp, false).rotation.x = PI / 2
		for ck in 3:
			mk(Gfx.box(0.136, 0.003, 0.003), M.steel, 0, 0, 0.016, fgrp, false).rotation.z = ck * PI / 3
		# Heavy steel mounting stanchion bolted cleanly down into the left glare-shield deck!
		mk(Gfx.line_tube(Vector3(0, -0.020, -0.045), Vector3(-0.025, -0.155, -0.030), 0.009, 8), M.steel, 0, 0, 0, fgrp, false)
		mk(Gfx.box(0.042, 0.010, 0.036), M.gunmetal, -0.025, -0.155, -0.030, fgrp, false)
		fan_spin = grp(fgrp, 0, 0, 0.008)
		mk(Gfx.cyl(0.012, 0.012, 0.014, 12), M.brushed, 0, 0, 0, fan_spin, false).rotation.x = PI / 2
		for k in 4:
			var b := mk(Gfx.box(0.054, 0.017, 0.003), M.rubber, 0, 0, 0, fan_spin, false)
			b.rotation.z = k * PI * 0.5 + 0.22
			b.position = Vector3(cos(k * PI * 0.5) * 0.032, sin(k * PI * 0.5) * 0.032, 0)
		CockpitDetail.compass(self, panel, Vector3(pw * 0.34, top_y + 0.025, 0.04), true)
		CockpitDetail.placard(self, panel, Vector3(-pw * 0.24, top_y + 0.003, 0.115), Vector3(-0.55, 0, 0), 0.16, 0.028, "МИ-24В · ОГРАНИЧЕНИЯ", "VNE 335 КМ/Ч · НВ 95%", "dark")
	elif id in ["mi35", "ah64", "ah1"]:
		var hud_g := StandardMaterial3D.new()
		hud_g.albedo_color = Color(0.22, 0.96, 0.48, 0.11)
		hud_g.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		hud_g.roughness = 0.02; hud_g.metallic = 0.15; hud_g.cull_mode = BaseMaterial3D.CULL_DISABLED
		if id != "ah64":
			var hg := grp(panel, 0.0, top_y + 0.068, 0.02)
			hg.rotation.x = 0.36
			mk(rbox(0.15, 0.028, 0.085, 0.006), coam_mat, 0, -0.065, -0.01, hg, false)
			mk(Gfx.cyl(0.024, 0.026, 0.020, 16), M.gunmetal, 0, -0.048, 0.0, hg, false)
			mk(Gfx.box(0.145, 0.108, 0.003), hud_g, 0, 0, 0, hg, false)
			mk(Gfx.box(0.007, 0.114, 0.009), M.gunmetal, -0.075, 0, 0, hg, false)
			mk(Gfx.box(0.007, 0.114, 0.009), M.gunmetal,  0.075, 0, 0, hg, false)
			mk(Gfx.box(0.040, 0.0024, 0.002), Gfx.unshaded(Color("48ff78"), 3.2), 0, 0, 0.002, hg, false)
			mk(Gfx.torus(0.018, 0.0012, 20, 6), Gfx.unshaded(Color("48ff78"), 2.6), 0, 0, 0.002, hg, false).rotation.x = PI / 2
		if id == "ah64":
			# Authentic Boeing AH-64D Fire Detect/Extinguish pull-out T-handles (ENG 1, APU, ENG 2) + Master Warn/Caution Korry lamps!
			var fh_labs := [["ENG 1 FIRE", -0.145], ["APU FIRE", 0.0], ["ENG 2 FIRE", 0.145]]
			for fh in fh_labs:
				var fx: float = fh[1]
				var fg := grp(panel, fx, top_y - 0.002, 0.112)
				mk(rbox(0.076, 0.028, 0.024, 0.004), M.gunmetal, 0, 0, 0, fg, false)
				mk(Gfx.box(0.068, 0.020, 0.003), M.brushed, 0, 0, 0.012, fg, false)
				mk(Gfx.box(0.060, 0.014, 0.005), Gfx.unshaded(Color("c62620"), 1.35), 0, 0, 0.014, fg, false)
				var lb := Label3D.new()
				lb.text = fh[0]; lb.font_size = 14; lb.pixel_size = 0.00052
				lb.position = Vector3(0, 0, 0.0175); lb.modulate = Color("fff2e0"); lb.outline_size = 0
				fg.add_child(lb)
			CockpitDetail.pushbutton(self, panel, Vector3(-pw * 0.42, top_y - 0.002, 0.108), Color("e02620"), true, 1.15)
			CockpitDetail.pushbutton(self, panel, Vector3( pw * 0.42, top_y - 0.002, 0.108), Color("f0a818"), true, 1.15)
			CockpitDetail.compass(self, panel, Vector3(pw * 0.36, top_y + 0.026, 0.02), false)
		elif id == "ah1":
			for fx in [-0.125, 0.125]:
				CockpitDetail.pushbutton(self, panel, Vector3(fx, top_y - 0.002, 0.102), Color("d82420"), true, 1.25)
			CockpitDetail.compass(self, panel, Vector3(pw * 0.34, top_y + 0.026, 0.03), false)
			CockpitDetail.placard(self, panel, Vector3(-pw * 0.30, top_y + 0.003, 0.112), Vector3(-0.55, 0, 0), 0.15, 0.026, "AH-1W SUPERCOBRA", "VNE 152 KT · T700-401", "dark")
		else:
			CockpitDetail.compass(self, panel, Vector3(pw * 0.34, top_y + 0.026, 0.03), true)
			CockpitDetail.placard(self, panel, Vector3(-pw * 0.30, top_y + 0.003, 0.112), Vector3(-0.55, 0, 0), 0.16, 0.026, "МИ-35М · ВК-2500", "NVG · VNE 310 КМ/Ч", "dark")

# ------------------------------------------------------------------ Civil Avionics Pedestal, Circuit Breakers, Overhead & Cabin Enclosure
func _build_civil_pedestal_and_cabin(id: String, ck: Node3D, pw: float, pz: float, panel_mat: Material, panel_col: Color, is_rob: bool, is_nvg: bool) -> void:
	var cw := 0.96 if is_rob else 1.22
	# Dark woven aviation carpet floor + rubber heel mats with brushed tread strips
	mk(Gfx.box(cw, 0.04, 1.58), M.carpet, 0, -0.32, pz + 0.46, ck, false)
	for hx in [-cw * 0.28, cw * 0.28]:
		mk(rbox(0.30, 0.012, 0.42, 0.005), M.rubber, hx, -0.296, pz + 0.14, ck, false)
		for tk in 4:
			mk(Gfx.box(0.24, 0.004, 0.009), M.brushed, hx, -0.289, pz + 0.01 + tk * 0.08, ck, false)
	# Forward under-panel footwell bulkhead (eliminates floating-panel void!)
	mk(rbox(pw + 0.14, 0.36, 0.05, 0.012), M.vinyl, 0, -0.14, pz - 0.12, ck, false)
	# Side door sills, padded leather armrests, chrome door latches & anchored knee-bulkhead eyeball vents
	for sd in [-1.0, 1.0]:
		mk(rbox(0.065, 0.18, 1.15, 0.018), M.vinyl, sd * (cw * 0.50), -0.19, pz + 0.50, ck, false)
		mk(rbox(0.070, 0.044, 0.42, 0.016), M.leather if is_rob else M.leather_dark, sd * (cw * 0.49), 0.02, pz + 0.62, ck, false)
		mk(rbox(0.022, 0.024, 0.10, 0.005), M.chrome, sd * (cw * 0.48), 0.10, pz + 0.34, ck, false)
		CockpitDetail.eyeball_vent(self, ck, Vector3(sd * (pw * 0.40), -0.02, pz - 0.092), Vector3(0.20, -sd * 0.18, 0), 0.020)
	# Overhead sun visors, dome light fixture & overhead electrical console on Bell 407 / H135
	var ov_y := 0.72 if is_rob else 0.78
	dome_lens_mat = CockpitDetail.dome_fixture(self, ck, Vector3(0, ov_y, pz + 0.54), Vector3.ZERO, false)
	for sd in [-1.0, 1.0]:
		CockpitDetail.sun_visor(self, ck, Vector3(sd * (pw * 0.30), ov_y - 0.04, pz + 0.24), Vector3(0.62, -sd * 0.10, 0), 0.26, 0.085, false)
	if id == "h135":
		# Interactive Airbus H135 overhead electrical, lighting, generators & rotor-brake console
		var oh := grp(ck, 0, ov_y - 0.02, pz + 0.36)
		oh.rotation.x = PI * 0.5 - 0.35
		mk(rbox(0.50, 0.28, 0.06, 0.014), panel_mat, 0, 0, -0.03, oh, false)
		var oh_sw := grp(oh, 0, 0.058, 0.002)
		var oh_items := [
			["rbrake",  func(): return sim.S.rbrake, "R-BRK"],
			["batt",    func(): return sim.S.batt,   "BATT"],
			["mgenL",   func(): return sim.S.genL,   "GEN 1"],
			["mgenR",   func(): return sim.S.genR,   "GEN 2"],
			["mbeacon", func(): return sim.S.beacon, "BCN"],
			["nav",     func(): return sim.S.nav,    "NAV"],
			["ldg",     func(): return sim.S.ldg,    "LDG"],
			["dome",    func(): return sim.S.dome,   "DOME"],
		]
		var oh_defs: Array = []
		for k in oh_items.size():
			var ox := lerpf(-0.196, 0.196, float(k) / float(oh_items.size() - 1))
			oh_defs.append([oh_items[k][0], ox, -0.008, oh_items[k][1], oh_items[k][2]])
		_build_sub_switch_panel(oh_sw, 0.46, 0.12, "OVERHEAD ELECTRICAL · LIGHTS", panel_col, Color("eef2f6"), oh_defs, is_nvg, 0.84)
		CockpitDetail.circuit_breaker_bank(self, oh, Vector3(0, -0.072, 0.002), Vector3.ZERO, 6, 2, 0.054, 0.044, "OVERHEAD CB")
	elif id == "bell407":
		# Executive overhead circuit-breaker & cabin ECS console
		var oh := grp(ck, 0, ov_y - 0.02, pz + 0.36)
		oh.rotation.x = PI * 0.5 - 0.35
		mk(rbox(0.44, 0.26, 0.06, 0.014), panel_mat, 0, 0, -0.03, oh, false)
		for k in 6:
			var t_res := CockpitDetail.toggle(self, oh, Vector3(-0.15 + k * 0.06, 0.055, 0.001), {
				guard = (k == 0), tip = "red" if k == 0 else "white", scale = 0.80, led = true
			})
			t_res.pivot.rotation.x = -0.45 if k > 0 else 0.45
		CockpitDetail.circuit_breaker_bank(self, oh, Vector3(0, -0.055, 0.002), Vector3.ZERO, 6, 2, 0.054, 0.044, "OVERHEAD CB")

	# Lower avionics pedestal + full 3D machined bezels, dual-concentric knobs & backlit buttons!
	var ped_w := 0.28 if id == "r22" else (0.30 if id == "r66" else 0.34)
	var ped_h := 0.36
	var ped := grp(ck, 0.0, -0.05, pz + 0.08)
	ped.rotation.x = -0.48
	ped_draw = CockpitPanels.CivilPedestal.new()
	ped_draw.heli = self
	ped_draw.PS = 1400.0
	ped_draw.variant = id if id in ["h135", "bell407", "r66", "r22"] else "r22"
	ped_vp = panel_quad(ped_w, ped_h, 1400.0, ped, ped_draw, 0.22, 0.45)
	mk(rbox(ped_w + 0.036, ped_h + 0.036, 0.25, 0.018), panel_mat, 0, 0, -0.126, ped, false)
	CockpitDetail.avionics_stack_3d(self, ped, ped_w, ped_h, "robinson" if is_rob else ped_draw.variant)

	# Center console box between seats (set cleanly aft & lower than the angled avionics pedestal)
	mk(rbox(ped_w + 0.02, 0.18, 0.44, 0.020), panel_mat, 0, -0.21, pz + 0.56, ck, false)
	CockpitDetail.circuit_breaker_bank(self, ck, Vector3(0, -0.118, pz + 0.52), Vector3(-PI / 2, 0, 0), 6, 2, 0.036, 0.044, "CIRCUIT BREAKERS")

	_build_civil_rear_cabin(id, ck.position.y - 0.32)

# ------------------------------------------------------------------ Full Enclosed 360° Civil Rear Cabins (R22 / R66 / Bell 407 / H135)
func _build_civil_rear_cabin(id: String, floor_y: float) -> void:
	var liner_m := surf_mat(Color("c6c2b8"), Color("a4a096"), 0.90, 0.0, 10.0, 1.3, 0.0, 0.06, 0.05)
	var trim_m := surf_mat(Color("343840"), Color("22252b"), 0.72, 0.06, 14.0, 1.3, 0.0, 0.10, 0.045)
	var vip_leather := surf_mat(Color("9a7e60"), Color("725b42"), 0.48, 0.02, 6.5, 1.5, 0.0, 0.22, 0.05)
	var dark_leather: Material = M.leather_dark
	var tan_leather: Material = M.leather

	# Soft diffuse-only rear cabin interior fill light so rear seats, walls & gear read richly
	var rear_l := OmniLight3D.new()
	rear_l.light_color = Color("fff0dc"); rear_l.light_energy = 0.32; rear_l.light_specular = 0.0
	rear_l.omni_range = 3.2; rear_l.omni_attenuation = 1.4

	if id == "r22":
		# 2 sculpted saddle-leather pilot seats
		for sx in [-0.21, 0.21]:
			CockpitDetail.seat_civil(self, model, Vector3(sx, floor_y + 0.02, -0.40), 0.35, tan_leather, true)
		# Sealed full-height contoured rear firewall bulkhead at z = 0.00 (no hollow tailboom gap!)
		mk(rbox(0.88, 0.56, 0.06, 0.018), trim_m, 0, floor_y + 0.28, 0.02, model, false)
		mk(rbox(0.82, 0.56, 0.06, 0.020), liner_m, 0, floor_y + 0.80, 0.02, model, false)
		mk(rbox(0.66, 0.16, 0.06, 0.020), liner_m, 0, floor_y + 1.06, 0.01, model, false)
		# Central vertical rotor-mast structural fairing + padded overhead headliner
		mk(rbox(0.20, 1.04, 0.14, 0.024), M.crinkle, 0, floor_y + 0.56, -0.04, model, false)
		mk(rbox(0.72, 0.036, 0.72, 0.014), liner_m, 0, floor_y + 1.08, -0.34, model, false)
		# Bulkhead gear: Halon fire bottle, hanging David Clark headset, First Aid kit, aft CBs & placard
		CockpitDetail.fire_extinguisher(self, model, Vector3(-0.30, floor_y + 0.48, -0.05), Vector3(0, PI, 0), 0.88)
		CockpitDetail.headset(self, model, Vector3(0.28, floor_y + 0.84, -0.04), Vector3(0, PI, 0), true)
		CockpitDetail.first_aid_kit(self, model, Vector3(0.26, floor_y + 0.46, -0.045), Vector3(0, PI, 0), false)
		CockpitDetail.circuit_breaker_bank(self, model, Vector3(0, floor_y + 0.74, -0.112), Vector3(0, PI, 0), 3, 2, 0.036, 0.040, "ELT / AFT CB")
		CockpitDetail.placard(self, model, Vector3(0, floor_y + 0.94, -0.112), Vector3(0, PI, 0), 0.16, 0.032, "ROBINSON R22", "MAX BAGGAGE 50 LB", "dark")
		rear_l.position = Vector3(0, floor_y + 0.94, -0.26)

	elif id == "r66":
		# 2 sculpted saddle-leather front seats + 3-across rear passenger seats!
		for sx in [-0.28, 0.28]:
			CockpitDetail.seat_civil(self, model, Vector3(sx, floor_y + 0.02, -0.62), 0.41, tan_leather, true)
		# Extended woven carpet cabin floor + padded lower sidewalls + contoured overhead fabric headliner
		mk(Gfx.box(0.98, 0.04, 1.00), M.carpet, 0, floor_y, 0.06, model, false)
		for sd in [-1.0, 1.0]:
			mk(rbox(0.055, 0.42, 0.94, 0.016), trim_m, sd * 0.51, floor_y + 0.21, 0.05, model, false)
			mk(rbox(0.050, 0.040, 0.48, 0.014), tan_leather, sd * 0.49, floor_y + 0.43, 0.14, model, false)
		mk(rbox(0.88, 0.04, 1.54, 0.016), liner_m, 0, floor_y + 1.06, -0.24, model, false)
		# Contoured acoustic ceiling soffit smoothly enclosing the overhead mast-fairing bulge
		mk(rbox(0.68, 0.20, 0.78, 0.036), liner_m, 0, floor_y + 0.98, 0.16, model, false)
		CockpitDetail.cabin_rib_arch(self, model, 0.98, floor_y + 0.04, floor_y + 1.06, -0.22, trim_m)
		CockpitDetail.ceiling_light(self, model, Vector3(0, floor_y + 0.87, 0.08), 0.20, true)
		# 3-across rear passenger bench in matching stitched saddle leather
		for rx in [-0.33, 0.0, 0.33]:
			CockpitDetail.seat_civil(self, model, Vector3(rx, floor_y + 0.02, 0.16), 0.31, tan_leather, true)
		# Sealed full-height contoured rear turbine firewall bulkhead at z = 0.52 (tucked inside belly skin!)
		mk(rbox(0.94, 0.56, 0.07, 0.020), trim_m, 0, floor_y + 0.24, 0.52, model, false)
		mk(rbox(0.92, 0.56, 0.07, 0.022), liner_m, 0, floor_y + 0.72, 0.52, model, false)
		mk(rbox(0.74, 0.18, 0.07, 0.022), liner_m, 0, floor_y + 0.98, 0.51, model, false)
		mk(rbox(0.24, 1.02, 0.14, 0.026), M.crinkle, 0, floor_y + 0.52, 0.46, model, false)
		# Rear cabin equipment
		CockpitDetail.fire_extinguisher(self, model, Vector3(-0.36, floor_y + 0.70, 0.44), Vector3(0, PI, 0), 0.90)
		CockpitDetail.headset(self, model, Vector3(0.36, floor_y + 0.80, 0.46), Vector3(0, PI, 0), true)
		CockpitDetail.first_aid_kit(self, model, Vector3(0.34, floor_y + 0.52, 0.45), Vector3(0, PI, 0), false)
		CockpitDetail.placard(self, model, Vector3(0, floor_y + 0.82, 0.385), Vector3(0, PI, 0), 0.22, 0.036, "ROBINSON R66 TURBINE", "BAGGAGE MAX 300 LB", "dark")
		rear_l.position = Vector3(0, floor_y + 0.84, 0.04)

	elif id == "bell407":
		# 2 executive dark-leather front seats
		for sx in [-0.28, 0.28]:
			CockpitDetail.seat_civil(self, model, Vector3(sx, floor_y + 0.02, -1.00), 0.42, dark_leather, true)
		# Extended plush carpeted executive cabin floor + lower luxury sidewalls & cream headliner
		mk(Gfx.box(1.10, 0.04, 1.68), M.carpet, 0, floor_y, 0.12, model, false)
		for sd in [-1.0, 1.0]:
			mk(rbox(0.055, 0.44, 1.56, 0.016), trim_m, sd * 0.55, floor_y + 0.22, 0.12, model, false)
			mk(rbox(0.050, 0.042, 1.08, 0.014), vip_leather, sd * 0.53, floor_y + 0.45, 0.18, model, false)
		mk(rbox(0.94, 0.04, 2.34, 0.016), liner_m, 0, floor_y + 1.10, -0.22, model, false)
		for rz in [-0.66, 0.22]:
			CockpitDetail.cabin_rib_arch(self, model, 1.06, floor_y + 0.04, floor_y + 1.10, rz, trim_m)
		CockpitDetail.ceiling_light(self, model, Vector3(0, floor_y + 1.07, -0.22), 0.24, true)
		CockpitDetail.ceiling_light(self, model, Vector3(0, floor_y + 1.07, 0.52), 0.24, true)
		# Authentic Bell 407 VIP Club-Seating: 2 rear-facing club seats + center console + 3 forward-facing rear seats
		for rx in [-0.31, 0.31]:
			CockpitDetail.seat_civil(self, model, Vector3(rx, floor_y + 0.02, -0.34), 0.36, vip_leather, true, PI)
		mk(rbox(0.22, 0.34, 0.44, 0.020), M.leather_dark, 0, floor_y + 0.18, -0.34, model, false)
		mk(Gfx.box(0.18, 0.012, 0.36), M.brushed, 0, floor_y + 0.355, -0.34, model, false)
		for rx in [-0.34, 0.0, 0.34]:
			CockpitDetail.seat_civil(self, model, Vector3(rx, floor_y + 0.02, 0.62), 0.32, vip_leather, true, 0.0)
		# Full-height sealed rear transmission bulkhead at z = 0.96 (tucked cleanly inside fuselage!)
		mk(rbox(1.04, 0.68, 0.08, 0.020), trim_m, 0, floor_y + 0.24, 0.96, model, false)
		mk(rbox(1.00, 0.60, 0.08, 0.022), liner_m, 0, floor_y + 0.78, 0.96, model, false)
		mk(rbox(0.80, 0.18, 0.08, 0.022), liner_m, 0, floor_y + 1.04, 0.95, model, false)
		mk(rbox(0.28, 1.08, 0.14, 0.024), M.crinkle, 0, floor_y + 0.56, 0.90, model, false)
		CockpitDetail.fire_extinguisher(self, model, Vector3(-0.40, floor_y + 0.72, 0.88), Vector3(0, PI, 0), 0.95)
		CockpitDetail.headset(self, model, Vector3(0.40, floor_y + 0.86, 0.89), Vector3(0, PI, 0), false)
		CockpitDetail.first_aid_kit(self, model, Vector3(0.36, floor_y + 0.56, 0.88), Vector3(0, PI, 0), false)
		CockpitDetail.placard(self, model, Vector3(0, floor_y + 0.96, 0.825), Vector3(0, PI, 0), 0.24, 0.036, "BELL 407GXi EXECUTIVE", "EMERGENCY EXIT · DOORS", "red")
		rear_l.position = Vector3(0, floor_y + 0.96, 0.15)

	else:
		# Airbus H135: 2 modern dark-leather front seats + HEMS / multi-role rear cabin + clamshell bulkhead
		for sx in [-0.30, 0.30]:
			CockpitDetail.seat_civil(self, model, Vector3(sx, floor_y + 0.02, -1.30), 0.43, dark_leather, true)
		# Ribbed non-slip utility floor + light-grey composite cabin sidewalls + acoustic ceiling headliner
		mk(Gfx.box(1.20, 0.04, 2.02), M.rubber, 0, floor_y, 0.10, model, false)
		for sd in [-1.0, 1.0]:
			mk(rbox(0.055, 0.46, 1.92, 0.016), trim_m, sd * 0.60, floor_y + 0.23, 0.10, model, false)
			# Overhead cabin steel grab rail
			mk(Gfx.line_tube(Vector3(sd * 0.44, floor_y + 1.08, -0.82), Vector3(sd * 0.44, floor_y + 1.08, 0.96), 0.011, 8), M.steel, 0, 0, 0, model, false)
		mk(rbox(1.06, 0.04, 2.84, 0.016), liner_m, 0, floor_y + 1.15, -0.32, model, false)
		for rz in [-0.92, -0.06, 0.72]:
			CockpitDetail.cabin_rib_arch(self, model, 1.18, floor_y + 0.04, floor_y + 1.15, rz, trim_m)
		for lz in [-0.54, 0.18, 0.82]:
			CockpitDetail.ceiling_light(self, model, Vector3(0, floor_y + 1.12, lz), 0.28, false)
		# Left rear-facing HEMS/crew seat + 3 rear forward-facing crew/passenger seats
		CockpitDetail.seat_civil(self, model, Vector3(-0.34, floor_y + 0.02, -0.48), 0.38, dark_leather, true, PI)
		for rx in [-0.36, 0.0, 0.36]:
			CockpitDetail.seat_civil(self, model, Vector3(rx, floor_y + 0.02, 0.68), 0.34, dark_leather, true, 0.0)
		# Starboard HEMS medical/utility cabinet with twin green oxygen bottles & backlit vitals monitor
		var med := grp(model, 0.42, floor_y + 0.42, -0.36)
		mk(rbox(0.28, 0.80, 0.62, 0.018), trim_m, 0, 0, 0, med, false)
		var oxy_m := surf_mat(Color("246b42"), Color("16482b"), 0.38, 0.32, 14.0, 0.9, 0.0, 0.20, 0.05)
		for oz in [-0.14, 0.14]:
			mk(Gfx.cyl(0.055, 0.055, 0.56, 14), oxy_m, -0.10, -0.06, oz, med, false)
			mk(Gfx.cyl(0.018, 0.022, 0.06, 10), M.brass, -0.10, 0.25, oz, med, false)
		mk(Gfx.box(0.020, 0.20, 0.28), M.gunmetal, -0.145, 0.20, 0.0, med, false)
		mk(Gfx.box(0.010, 0.16, 0.24), Gfx.unshaded(Color("34d890"), 0.85), -0.155, 0.20, 0.0, med, false)
		CockpitDetail.first_aid_kit(self, model, Vector3(0.27, floor_y + 0.24, -0.36), Vector3(0, -PI * 0.5, 0), false)
		# Sealed full-height rear clamshell-door bulkhead at z = 1.10 (eliminates hollow tailboom!)
		mk(rbox(1.16, 0.72, 0.08, 0.020), trim_m, 0, floor_y + 0.24, 1.10, model, false)
		mk(rbox(1.10, 0.64, 0.08, 0.022), liner_m, 0, floor_y + 0.80, 1.10, model, false)
		mk(rbox(0.88, 0.18, 0.08, 0.022), liner_m, 0, floor_y + 1.08, 1.09, model, false)
		# Clamshell center door seam + red emergency egress handle + headsets + fire extinguisher
		mk(Gfx.box(0.014, 1.06, 0.016), M.black, 0, floor_y + 0.56, 1.055, model, false)
		mk(rbox(0.044, 0.14, 0.032, 0.008), M.red_anod, 0.06, floor_y + 0.62, 1.04, model, false)
		CockpitDetail.fire_extinguisher(self, model, Vector3(-0.44, floor_y + 0.72, 1.02), Vector3(0, PI, 0), 0.95)
		CockpitDetail.headset(self, model, Vector3(0.42, floor_y + 0.88, 1.03), Vector3(0, PI, 0), false)
		CockpitDetail.placard(self, model, Vector3(0, floor_y + 0.98, 1.05), Vector3(0, PI, 0), 0.26, 0.038, "AIRBUS H135 · CLAMSHELL", "PULL RED HANDLE TO OPEN", "red")
		rear_l.position = Vector3(0, floor_y + 0.98, 0.05)

	model.add_child(rear_l)

# ------------------------------------------------------------------ Military Armored Side Consoles, Power Levers, Jettison & Cockpit Tub
func _build_military_consoles_and_tub(id: String, ck: Node3D, pw: float, pz: float, panel_mat: Material, panel_col: Color, coam_mat: Material, is_sov: bool, is_nvg: bool) -> void:
	var tub_w := 0.78 if id == "ah1" else 0.94
	var side_x := tub_w * 0.42
	var cons_style := "soviet" if is_sov else ("nvg" if is_nvg else "civil")
	var has_wheels := false
	for cp in sim.CPTS:
		if cp.t == "w":
			has_wheels = true
			break

	# Diamond treadplate / armored cockpit floor + sealed front footwell bulkhead
	mk(Gfx.box(tub_w, 0.04, 1.38), M.tread if is_sov else coam_mat, 0, -0.32, pz + 0.46, ck, false)
	mk(rbox(tub_w, 0.38, 0.05, 0.012), coam_mat, 0, -0.13, pz - 0.12, ck, false)
	# Overhead dome/NVG fixture + armored inner tub side walls & sill-clamped braided wire looms
	dome_lens_mat = CockpitDetail.dome_fixture(self, ck, Vector3(0, 0.78, pz + 0.52), Vector3.ZERO, is_nvg)
	for sd in [-1.0, 1.0]:
		# Quilted/armored inner tub side-wall liner + top canopy sill rail with bolted chrome latches
		mk(Gfx.box(0.034, 0.44, 1.34), M.quilt if is_sov else coam_mat, sd * (tub_w * 0.50), -0.11, pz + 0.45, ck, false)
		mk(rbox(0.055, 0.036, 1.32, 0.010), M.gunmetal, sd * (tub_w * 0.49), 0.12, pz + 0.45, ck, false)
		for bk in 5:
			screw(sd * (tub_w * 0.46), 0.125, pz + 0.02 + bk * 0.24, ck, 0.0035)
		# Braided avionics conduit cleanly P-clamped along the solid inner armored sill rail
		CockpitDetail.cable_loom(self, ck, PackedVector3Array([
			Vector3(sd * (tub_w * 0.465), 0.088, pz + 0.04),
			Vector3(sd * (tub_w * 0.465), 0.088, pz + 0.44),
			Vector3(sd * (tub_w * 0.465), 0.088, pz + 0.86),
		]), 0.0075)
		# Left & right angled side switch consoles densely populated with gleaming toggles, red guards, rotary dials & breakers!
		var cons := grp(ck, sd * side_x, -0.10, pz + 0.44)
		cons.rotation.z = sd * 0.16
		mk(rbox(0.21, 0.24, 0.94, 0.016), panel_mat, 0, -0.06, 0, cons, false)
		mk(rbox(0.22, 0.016, 0.92, 0.006), coam_mat, 0, 0.062, 0, cons, false)
		var skip_bays := 2 if float(sd) > 0.0 else (1 if id == "ah64" else 0)
		CockpitDetail.populate_side_console(self, cons, 0.20, 0.88, 0.070, cons_style, float(sd), skip_bays)
		if float(sd) > 0.0:
			# Interactive Right Console Electrical, Beacon/Lights & Brakes switchboard (front half of starboard console)
			var rc := grp(cons, 0.0, 0.074, -0.20)
			rc.rotation.x = -PI / 2
			var rc_defs: Array = [
				["rbrake",  -0.045,  0.125, func(): return sim.S.rbrake, "R-BRK"],
				["batt",    -0.045,  0.058, func(): return sim.S.batt,   "BATT"],
				["mbeacon",  0.045,  0.058, func(): return sim.S.beacon, "BCN"],
				["mgenL",   -0.045, -0.010, func(): return sim.S.genL,   "GEN 1"],
				["mgenR",    0.045, -0.010, func(): return sim.S.genR,   "GEN 2"],
				["nav",     -0.045, -0.078, func(): return sim.S.nav,    "NAV"],
				["ldg",      0.045, -0.078, func(): return sim.S.ldg,    "LDG"],
			]
			if has_wheels:
				rc_defs.append(["mpbrake", 0.045, 0.125, func(): return sim.S.pbrake, "P-BRK"])
				rc_defs.append(["dome",   -0.045, -0.145, func(): return sim.S.dome,   "DOME"])
				rc_defs.append(["mabort",  0.045, -0.145, func(): return false,        "ABORT"])
			else:
				rc_defs.append(["mabort",  0.045,  0.125, func(): return false,        "ABORT"])
				rc_defs.append(["dome",    0.000, -0.145, func(): return sim.S.dome,   "DOME"])
			var rc_txt := Color("f0f6f6") if is_sov else (Color("ccf0d8") if is_nvg else Color("eef2f6"))
			_build_sub_switch_panel(rc, 0.185, 0.39, "ELEC · LTS · BRK", panel_col, rc_txt, rc_defs, is_nvg, 0.84)

	# Yellow/black striped Emergency Canopy Jettison handle on starboard sill!
	CockpitDetail.emergency_handle(self, ck, Vector3(tub_w * 0.44, 0.15, pz + 0.22), Vector3(0, -PI * 0.5, 0))
	if is_sov:
		CockpitDetail.sun_visor(self, ck, Vector3(0.0, 0.77, pz + 0.24), Vector3(0.75, 0, 0), 0.34, 0.088, true)

	# AH-64D Dual T700 Power Levers with gated quadrant & friction wheel on left console!
	if id == "ah64":
		var pwr := grp(ck, -side_x + 0.02, 0.02, pz + 0.14)
		mk(rbox(0.085, 0.064, 0.22, 0.008), M.gunmetal, 0, -0.02, 0, pwr, false)
		mk(Gfx.cyl(0.022, 0.022, 0.014, 14), M.knurl, -0.048, -0.01, 0.02, pwr, false).rotation.z = PI / 2
		for lx in [-0.018, 0.018]:
			mk(Gfx.box(0.008, 0.006, 0.17), M.black, lx, 0.013, 0, pwr, false)
			var l := grp(pwr, lx, 0, 0.02); l.rotation.x = 0.35
			mk(Gfx.cyl(0.0055, 0.0055, 0.115, 10), M.chrome, 0, 0.058, 0, l, false)
			mk(rbox(0.018, 0.024, 0.040, 0.005), M.rubber, 0, 0.115, 0, l, false)
			mk(Gfx.box(0.014, 0.005, 0.010), M.yellow_anod, 0, 0.128, -0.012, l, false)
	# Center lower pedestal stub connecting panel down to cockpit floor + standby switches/breaker plate
	mk(rbox(pw * 0.44, 0.34, 0.22, 0.016), panel_mat, 0, -0.10, pz + 0.02, ck, false)
	CockpitDetail.circuit_breaker_bank(self, ck, Vector3(0, -0.10, pz + 0.132), Vector3(-0.22, 0, 0), 4, 2, 0.032, 0.036, "ESSENTIAL BUS")

	_build_military_rear_interior(id, ck.position.y - 0.32, is_sov, is_nvg, coam_mat)

# ------------------------------------------------------------------ Sealed Armored Military Seats, Rear Bulkheads & Avionics Racks
func _build_military_rear_interior(id: String, floor_y: float, is_sov: bool, is_nvg: bool, coam_mat: Material) -> void:
	var armor_m := surf_mat(Color("3c4940") if is_sov else Color("282e2a"), Color("263029") if is_sov else Color("181c1a"), 0.58, 0.36, 12.0, 1.5, 0.0, 0.12, 0.05)
	var wall_m: Material = M.quilt if is_sov else surf_mat(Color("272c2a"), Color("181b1a"), 0.80, 0.06, 8.0, 1.6, 2.0, 0.10, 0.045)
	var pad_m: Material = M.leather if is_sov else M.leather_dark
	var style := "soviet" if is_sov else "nvg"

	# Positioned cleanly IN FRONT of the sloped GLB engine/intake shells so zero bare outer hull peeks into the cockpit!
	var bh_z: float; var bh_w: float; var bh_bot: float; var bh_top: float
	var pilot_seat_z: float; var gunner_pos: Vector3; var cheek_x: float; var cheek_z0: float
	var hdr_txt: String; var sub_txt: String
	if id in ["mi24", "mi35"]:
		bh_z = -2.84; bh_w = 1.06; bh_bot = 1.88; bh_top = 3.14
		pilot_seat_z = -3.22; gunner_pos = Vector3(0.0, 1.56, -4.74)
		cheek_x = 0.50; cheek_z0 = -3.65
		hdr_txt = "МИ-24В · ЗАДНЯЯ ПЕРЕБОРКА" if is_sov else "МИ-35М · АВАРИЙНЫЙ ВЫХОД"
		sub_txt = "АЗС · ОГНЕТУШИТЕЛЬ · БРЭО"
	elif id == "ah64":
		bh_z = -1.28; bh_w = 0.96; bh_bot = 1.60; bh_top = 2.92
		pilot_seat_z = -1.60; gunner_pos = Vector3(0.0, 1.30, -3.08)
		cheek_x = 0.47; cheek_z0 = -2.26
		hdr_txt = "AH-64D · AFT AVIONICS BULKHEAD"
		sub_txt = "HIGH VOLTAGE · CANOPY JETTISON"
	else:
		bh_z = -1.06; bh_w = 0.78; bh_bot = 1.44; bh_top = 2.74
		pilot_seat_z = -1.36; gunner_pos = Vector3(0.0, 1.12, -2.90)
		cheek_x = 0.39; cheek_z0 = -2.02
		hdr_txt = "AH-1W · AFT ARMOR BULKHEAD"
		sub_txt = "CANOPY EGRESS · IFF / COMMS"

	# 1. Sculpted Armored Kevlar/Steel Combat Seats (both Pilot and Front Gunner/CPG!)
	CockpitDetail.seat_armored(self, model, Vector3(0.0, floor_y + 0.01, pilot_seat_z), armor_m, pad_m, 0.42 if id == "ah1" else 0.45)
	CockpitDetail.seat_armored(self, model, gunner_pos, armor_m, pad_m, 0.42)

	# 2. Sealed Full-Width, Full-Height Armored Rear Cockpit Bulkhead + Tapered Upper Armor Dome
	var h_low := (bh_top - bh_bot) * 0.72
	var h_top := (bh_top - bh_bot) * 0.30
	mk(rbox(bh_w, h_low, 0.07, 0.018), wall_m, 0, bh_bot + h_low * 0.5, bh_z, model, false)
	mk(rbox(bh_w * 0.84, h_top, 0.07, 0.018), armor_m, 0, bh_top - h_top * 0.5, bh_z, model, false)
	# Heavy riveted armored perimeter frame & structural vertical ribs on bulkhead face
	CockpitDetail.cabin_rib_arch(self, model, bh_w * 0.90, bh_bot + 0.04, bh_top, bh_z - 0.036, M.gunmetal)
	# Overhead armored canopy roof header & twin canopy hydraulic hinge struts
	var roof_len := absf(bh_z - pilot_seat_z) + 0.25
	mk(rbox(bh_w * 0.76, 0.042, roof_len, 0.012), armor_m, 0, bh_top - 0.01, bh_z - roof_len * 0.45, model, false)
	for sd in [-1.0, 1.0]:
		# Side cheek closure walls sealing the gap between side consoles & outer hull (zero see-through void!)
		var clen := absf(bh_z - cheek_z0)
		mk(Gfx.box(0.07, 0.58, clen), coam_mat, sd * cheek_x, floor_y + 0.16, (bh_z + cheek_z0) * 0.5, model, false)
		# Lower floor extension cleanly meeting the rear bulkhead
		mk(Gfx.box(bh_w * 0.92, 0.04, 0.55), M.tread if is_sov else coam_mat, 0, floor_y, bh_z - 0.25, model, false)
		# Canopy hydraulic actuator strut + braided corner avionics wire loom
		mk(Gfx.line_tube(Vector3(sd * (bh_w * 0.38), floor_y + 0.42, bh_z - 0.05), Vector3(sd * (bh_w * 0.32), bh_top - 0.08, bh_z - 0.20), 0.011, 8), M.steel, 0, 0, 0, model, false)
		CockpitDetail.cable_loom(self, model, PackedVector3Array([
			Vector3(sd * (bh_w * 0.41), floor_y + 0.14, bh_z - 0.05),
			Vector3(sd * (bh_w * 0.41), floor_y + 0.58, bh_z - 0.05),
			Vector3(sd * (bh_w * 0.35), bh_top - 0.14, bh_z - 0.05),
		]), 0.008)

	# 3. Authentic Rear Bulkhead Combat Equipment: LRU Avionics Bays, Klixon CB Matrix, Halon Bottle, Survival Kit & Placard
	var bay_w := 0.22 if id == "ah1" else 0.26
	var bay_x := bh_w * 0.31
	var face_z := bh_z - 0.045
	CockpitDetail.avionics_bay(self, model, Vector3(-bay_x, floor_y + 0.56, face_z - 0.045), Vector3(0, PI, 0), bay_w, 0.38, 0.10, style)
	CockpitDetail.circuit_breaker_bank(self, model, Vector3(bay_x, floor_y + 0.68, face_z - 0.008), Vector3(0, PI, 0), 4, 3, 0.036, 0.038, "АЗС" if is_sov else "AFT CB")
	CockpitDetail.fire_extinguisher(self, model, Vector3(bay_x + 0.03, floor_y + 0.34, face_z - 0.038), Vector3(0, PI, 0), 0.85)
	CockpitDetail.first_aid_kit(self, model, Vector3(-bay_x, floor_y + 0.22, face_z - 0.028), Vector3(0, PI, 0), true)
	CockpitDetail.placard(self, model, Vector3(0.0, bh_top - 0.14, face_z - 0.008), Vector3(0, PI, 0), 0.26, 0.038, hdr_txt, sub_txt, "dark")

	# Soft diffuse-only rear cockpit fill light so the armored seat, avionics bays & bulkhead stay rich and readable
	var rear_l := OmniLight3D.new()
	rear_l.light_color = Color("52ff98") if is_nvg else Color("ffe8cc")
	rear_l.light_energy = 0.20; rear_l.light_specular = 0.0
	rear_l.omni_range = 1.8; rear_l.omni_attenuation = 1.6
	rear_l.position = Vector3(0.0, floor_y + 0.78, bh_z - 0.26)
	model.add_child(rear_l)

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
	if mi24_ck == null and fan_spin and S.elec:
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
		if not mi24_gear_doors.is_empty():
			var door_t := clampf((gear_state - 0.55) / 0.45, 0.0, 1.0)
			var door_k := door_t * door_t * (3.0 - 2.0 * door_t)
			for gd in mi24_gear_doors:
				var dn: Node3D = gd.node
				var dbr: Vector3 = gd.base_rot
				match str(gd.kind):
					"nose":
						dn.rotation = dbr + Vector3(1.45 * door_k, 0.0, 0.0)
					"left":
						dn.rotation = dbr + Vector3(0.0, 0.0, 1.48 * door_k)
					"right":
						dn.rotation = dbr + Vector3(0.0, 0.0, -1.48 * door_k)

	# Mi-24 / Mi-35M chin turret & windscreen wipers
	if str(spec.id) in ["mi24", "mi35"]:
		var el_pwr: bool = bool(S.get("elec", false))
		var k_tur := 1.0 if dt <= 0.0 else clampf(dt * 3.5, 0.0, 1.0)
		var want_yaw := clampf(sin(t * 0.55) * 0.48, -0.65, 0.65) if el_pwr else 0.0
		var want_pit := clampf(-0.18 + cos(t * 0.85) * 0.24, -0.55, 0.18) if el_pwr else 0.0
		if mi24_turret_yaw != null:
			mi24_turret_yaw.rotation.y = lerpf(mi24_turret_yaw.rotation.y, _mi24_tyaw_base_y + want_yaw, k_tur)
		if mi24_turret_pitch != null:
			mi24_turret_pitch.rotation.x = lerpf(mi24_turret_pitch.rotation.x, _mi24_tpitch_base_x + want_pit, k_tur)
		var wiper_on := el_pwr and bool(S.get("wiper", false))
		var k_wip := 1.0 if dt <= 0.0 else clampf(dt * 8.0, 0.0, 1.0)
		var want_wip := sin(t * 4.5) * 0.45 if wiper_on else 0.0
		if mi24_wiper_pilot != null:
			mi24_wiper_pilot.rotation.z = lerpf(mi24_wiper_pilot.rotation.z, _mi24_wp_base_z + want_wip, k_wip)
		if mi24_wiper_gunner != null:
			mi24_wiper_gunner.rotation.z = lerpf(mi24_wiper_gunner.rotation.z, _mi24_wg_base_z + want_wip, k_wip)

	# Exterior lights
	var el: bool = S.elec
	var ldg_on: bool = el and S.ldg
	for l in navL: l.visible = el and S.nav
	var b_on: bool = S.get("beacon", false) or S.get("strobe", false)
	for i in strobeL.size():
		strobeL[i].visible = el and b_on and fmod(t * 1.15 + float(i) * 0.5, 1.0) < 0.12
	if ldg: ldg.light_energy = 32.0 if ldg_on else 0.0
	if ldg_flood: ldg_flood.light_energy = 16.0 if ldg_on else 0.0
	if taxi_omni: taxi_omni.light_energy = 3.6 if ldg_on else 0.0
	if ldg_lens: ldg_lens.emission_energy_multiplier = 9.0 if ldg_on else 0.15

	# Cockpit controls, switch jewel LEDs & interior lighting
	if mi24_ck != null:
		mi24_ck.animate(self, sim, dt)
	elif mi35_ck != null:
		mi35_ck.animate(self, sim, dt)
	else:
		if cyc: cyc.rotation = Vector3(-C.cy * 0.20, 0, -C.cx * 0.18)
		if col: col.rotation.x = C.coll * 0.30 - 0.08
		if grip: grip.rotation.z = (S.twist if F.IS_TURBINE else S.thr) * 1.1
		if peds.size() == 2:
			var base_z := -0.62
			peds[0].position.z = base_z + C.ped * 0.06
			peds[1].position.z = base_z - C.ped * 0.06
		if keyB: keyB.rotation.z = -(S.key - 2) * 0.5
		if mixK: mixK.position.z = 0.014 if S.mix else 0.044
		if carbK: carbK.position.z = 0.014 + S.carb * 0.032
		if fuelL: fuelL.rotation.z = 0.0 if S.fuelV else -PI / 2
		if rbL: rbL.position.z = 0.034 if S.rbrake else 0.012
		for sw in sw_nodes:
			var val = sw[1].call()
			var cid: String = str(sw[3]) if sw.size() > 3 else ""
			if typeof(val) == TYPE_INT:
				var iv: int = int(val)
				sw[0].rotation.x = 0.58 - float(iv) * 0.58
				if sw.size() > 2 and sw[2] != null:
					var e_lv := 2.2 if iv >= 2 else (1.0 if iv == 1 else 0.08)
					(sw[2] as StandardMaterial3D).emission_energy_multiplier = e_lv if (el or S.batt) else 0.08
			else:
				var on: bool = bool(val)
				sw[0].rotation.x = -0.58 if on else 0.58
				if sw.size() > 2 and sw[2] != null:
					(sw[2] as StandardMaterial3D).emission_energy_multiplier = 2.2 if (on and (el or S.batt or cid == "batt")) else 0.08

		var dome_on: bool = (el or S.batt) and S.get("dome", false)
		if dome_light:
			dome_light.light_energy = 0.85 if dome_on else 0.0
		if dome_lens_mat:
			dome_lens_mat.emission_energy_multiplier = 3.5 if dome_on else 0.20
		var is_nvg := str(spec.id) in ["mi35", "ah64", "ah1"]
		var is_sov := str(spec.id) == "mi24"
		update_cockpit_lighting(el, dome_on, is_nvg, is_sov)

func redraw_panels() -> void:
	if mi24_ck != null:
		mi24_ck.redraw_panels(self, sim)
		return
	if mi35_ck != null:
		mi35_ck.redraw_panels(self, sim)
		return
	if panel_vp and pdraw:
		panel_vp.render_target_update_mode = SubViewport.UPDATE_ONCE
		pdraw.queue_redraw()
	if ped_vp and ped_draw:
		var on := 1 if ((sim.S.avion and sim.S.elec) if not sim.IS_TURBINE else sim.S.elec) else 0
		if on != _ped_on:
			_ped_on = on
			ped_vp.render_target_update_mode = SubViewport.UPDATE_ONCE
			ped_draw.queue_redraw()

func cam_seat() -> Vector3:
	return spec.cam_seat
