class_name H135Cockpit extends RefCounted
## Dedicated Airbus H135 (SP-HXX HEMS) Helionix 3-screen glass cockpit driver.
## Binds Blender-built H135_PilotCockpit, installs 3 UPDATE_ONCE MSAA_2X SubViewports
## (front + ped + oh) with west_glass_panel.gdshader, overrides window/gauge glass,
## animates 3D switches/guards/rotary/FADEC levers/rotor brake/flight controls,
## and drives calibrated warm-amber night lighting with strict cold-and-dark invariant.

const PANEL_SHADER := preload("res://shaders/cockpit/west_glass_panel.gdshader")
const H135PanelsCls := preload("res://scripts/h135_panels.gd")
const PS := H135PanelsCls.DEFAULT_PS

var ck_root: Node3D = null

var sw_nodes: Dictionary = {}       # cid -> {node: Node3D, base_basis: Basis, guard: Node3D?, guard_base: Basis}
var knob_sel: Node3D = null
var knob_sel_base := Basis.IDENTITY
var cond_levers: Array = []         # [{node: Node3D, base_basis: Basis}]
var rbrake_node: Node3D = null
var rbrake_base := Basis.IDENTITY

var cyc_pivot: Node3D = null
var cyc_base := Vector3.ZERO
var col_pivot: Node3D = null
var col_base := Vector3.ZERO
var twist_pivot: Node3D = null
var twist_base := Vector3.ZERO
var ped_l: Node3D = null
var ped_l_base := Vector3.ZERO
var ped_r: Node3D = null
var ped_r_base := Vector3.ZERO

var lamp_mats: Dictionary = {}      # name -> StandardMaterial3D
var _blender_panel_mats: Array = []
var _btn_green_mat: StandardMaterial3D = null

var _panel_vps: Dictionary = {}     # key -> {vp: SubViewport, drawer: Control, mat: ShaderMaterial, last_hash: String, last_t: float}
var _front_time := 0.0

var _dome_light: OmniLight3D = null
var _panel_light: OmniLight3D = null
var _fill_light: OmniLight3D = null


static func _find_node(root: Node, target: String) -> Node3D:
	if root == null:
		return null
	if root.name == target and root is Node3D:
		return root as Node3D
	for ch in root.get_children():
		var hit := _find_node(ch, target)
		if hit != null:
			return hit
	return null


static func build(heli: HeliBase) -> RefCounted:
	var ck = new()
	ck._init_from_glb(heli)
	return ck


func _init_from_glb(heli: HeliBase) -> void:
	var root := heli.model
	ck_root = _find_node(root, "H135_PilotCockpit")
	if ck_root == null:
		push_warning("[H135Cockpit] H135_PilotCockpit missing in h135.glb")
		return

	HeliBase._ensure_cockpit_assets()
	_override_blender_glass_and_collect_panels(root)
	_bind_controls()

	var anc_f := _find_node(ck_root, "H135_PanelAnchor_Front")
	var anc_p := _find_node(ck_root, "H135_PanelAnchor_Pedestal")
	var anc_o := _find_node(ck_root, "H135_PanelAnchor_Overhead")

	var sim_ref = heli.sim
	# Front: 3 wide Helionix FND/MFDs + Center Thales IESI
	_build_panel_vp(
		heli, "front", anc_f, H135PanelsCls.FRONT_W, H135PanelsCls.FRONT_H,
		H135PanelsCls.H135FrontPanel.new(sim_ref, PS),
		[
			Vector4(0.03625, 0.18529, 0.30375, 0.66176), # Left Helionix FND/MFD (mMfdL)
			Vector4(0.36625, 0.18529, 0.63375, 0.66176), # Center Helionix FND/MFD (mMfdC)
			Vector4(0.69625, 0.18529, 0.96375, 0.66176), # Right Helionix FND/MFD (mMfdR)
			Vector4(0.46000, 0.76471, 0.54000, 0.92941), # Center Thales IESI (ai)
		],
	)
	# Pedestal: APMS 4-Axis Autopilot LCD
	_build_panel_vp(
		heli, "ped", anc_p, H135PanelsCls.PED_W, H135PanelsCls.PED_H,
		H135PanelsCls.H135PedestalPanel.new(sim_ref, PS),
		[
			Vector4(0.12917, 0.07200, 0.87083, 0.21600), # APMS 4-axis autopilot
			Vector4.ZERO,
			Vector4.ZERO,
			Vector4.ZERO,
		],
	)
	# Overhead: Switchbank & Rotor Brake markings
	_build_panel_vp(
		heli, "oh", anc_o, H135PanelsCls.OH_W, H135PanelsCls.OH_H,
		H135PanelsCls.H135OverheadPanel.new(sim_ref, PS),
		[Vector4.ZERO, Vector4.ZERO, Vector4.ZERO, Vector4.ZERO],
	)

	_register_hitboxes(heli, anc_f, anc_p, anc_o)
	_setup_lighting(heli)

	if sim_ref != null:
		animate(heli, sim_ref, 0.0)
		redraw_panels(heli, sim_ref)


func _override_blender_glass_and_collect_panels(root: Node) -> void:
	if root == null:
		return
	var ext_glass_mat := StandardMaterial3D.new()
	ext_glass_mat.albedo_color = Color(0.08, 0.13, 0.16, 0.13)
	ext_glass_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	ext_glass_mat.roughness = 0.04
	ext_glass_mat.metallic = 0.14
	ext_glass_mat.clearcoat_enabled = true
	ext_glass_mat.clearcoat = 1.0
	ext_glass_mat.clearcoat_roughness = 0.03
	ext_glass_mat.cull_mode = BaseMaterial3D.CULL_BACK

	var gauge_glass_mat := StandardMaterial3D.new()
	gauge_glass_mat.albedo_color = Color(0.07, 0.10, 0.12, 0.10)
	gauge_glass_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	gauge_glass_mat.roughness = 0.04
	gauge_glass_mat.metallic = 0.12
	gauge_glass_mat.clearcoat_enabled = true
	gauge_glass_mat.clearcoat = 1.0
	gauge_glass_mat.clearcoat_roughness = 0.03
	gauge_glass_mat.cull_mode = BaseMaterial3D.CULL_DISABLED

	var visor_mat := StandardMaterial3D.new()
	visor_mat.albedo_color = Color(0.08, 0.10, 0.12, 0.46)
	visor_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	visor_mat.roughness = 0.06
	visor_mat.cull_mode = BaseMaterial3D.CULL_DISABLED

	var seen_mats := {}
	_walk_materials(root, ext_glass_mat, gauge_glass_mat, visor_mat, seen_mats)


func _walk_materials(n: Node, ext_glass_mat: Material, gauge_glass_mat: Material, visor_mat: Material, seen: Dictionary) -> void:
	if n is MeshInstance3D:
		var mi := n as MeshInstance3D
		var nm := mi.name
		if nm.begins_with("H135_CanopyGlass") or nm.begins_with("H135_WindowGlass"):
			mi.material_override = ext_glass_mat
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		elif nm.begins_with("H135_GaugeGlass"):
			mi.material_override = gauge_glass_mat
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		elif nm.begins_with("H135_SunVisor"):
			mi.material_override = visor_mat
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		elif nm in ["H135_Lamp_Warn", "H135_Lamp_Caut", "H135_Lamp_Panel_L", "H135_Lamp_Panel_R", "H135_DomeLens"]:
			var lm := StandardMaterial3D.new()
			lm.albedo_color = Color("2e1410") if "Warn" in nm else Color("2c2010")
			lm.roughness = 0.22
			lm.emission_enabled = true
			lm.emission = Color("ff3b2f") if "Warn" in nm else Color("ffae60")
			lm.emission_energy_multiplier = 0.0
			mi.material_override = lm
			lamp_mats[nm] = lm
		elif mi.mesh != null:
			for s in range(mi.mesh.get_surface_count()):
				var mat := mi.get_active_material(s)
				if mat is StandardMaterial3D and not seen.has(mat):
					seen[mat] = true
					var std := mat as StandardMaterial3D
					if "H135_Interior" in std.resource_name:
						std.transparency = BaseMaterial3D.TRANSPARENCY_DISABLED
						std.cull_mode = BaseMaterial3D.CULL_BACK
					elif "H135_CockpitPanels" in std.resource_name:
						std.emission_enabled = true
						std.emission_operator = BaseMaterial3D.EMISSION_OP_MULTIPLY
						std.emission = Color("ffae60")
						std.emission_energy_multiplier = 0.0
						_blender_panel_mats.append(std)
					elif "H135_BtnGreen" in std.resource_name:
						std.emission_enabled = true
						std.emission = Color("3ee07a")
						std.emission_energy_multiplier = 0.0
						_btn_green_mat = std
					elif "H135_BtnAmber" in std.resource_name:
						std.emission_enabled = true
						std.emission_energy_multiplier = 0.0
	for ch in n.get_children():
		_walk_materials(ch, ext_glass_mat, gauge_glass_mat, visor_mat, seen)


func _bind_controls() -> void:
	var sw_cids := [
		"msvc", "mpL", "mfcL", "mfcR", "mapuS", "mapuX", "mhyd", "mstart", "mabort",
		"batt", "mgenL", "mgenR", "mbeacon", "nav", "ldg", "dome",
	]
	for cid in sw_cids:
		var nd := _find_node(ck_root, "H135_Sw_%s" % cid)
		if nd != null:
			var g := _find_node(ck_root, "H135_Guard_%s" % cid)
			sw_nodes[cid] = {
				node = nd,
				base_basis = nd.transform.basis,
				guard = g,
				guard_base = g.transform.basis if g != null else Basis.IDENTITY,
			}

	knob_sel = _find_node(ck_root, "H135_Knob_msel")
	if knob_sel != null:
		knob_sel_base = knob_sel.transform.basis

	for tag in ["L", "R"]:
		var cl := _find_node(ck_root, "H135_CondLever_%s" % tag)
		if cl != null:
			cond_levers.append({node = cl, base_basis = cl.transform.basis})

	rbrake_node = _find_node(ck_root, "H135_RotorBrakeLever")
	if rbrake_node != null:
		rbrake_base = rbrake_node.transform.basis

	cyc_pivot = _find_node(ck_root, "H135_CyclicPivot")
	if cyc_pivot != null:
		cyc_base = cyc_pivot.rotation
	col_pivot = _find_node(ck_root, "H135_CollectivePivot")
	if col_pivot != null:
		col_base = col_pivot.rotation
	twist_pivot = _find_node(ck_root, "H135_TwistGripPivot")
	if twist_pivot != null:
		twist_base = twist_pivot.rotation
	ped_l = _find_node(ck_root, "H135_Pedal_L")
	if ped_l != null:
		ped_l_base = ped_l.position
	ped_r = _find_node(ck_root, "H135_Pedal_R")
	if ped_r != null:
		ped_r_base = ped_r.position


func _build_panel_vp(heli: HeliBase, key: String, anchor: Node3D, w_m: float, h_m: float, drawer: Control, mfd_rects: Array) -> void:
	if anchor == null:
		return
	var vp := SubViewport.new()
	vp.name = "H135_VP_%s" % key
	vp.size = Vector2i(maxi(64, roundi(w_m * PS)), maxi(64, roundi(h_m * PS)))
	vp.transparent_bg = false
	vp.msaa_2d = Viewport.MSAA_2X
	vp.render_target_update_mode = SubViewport.UPDATE_ONCE
	vp.disable_3d = true
	vp.gui_disable_input = true
	heli.add_child(vp)

	drawer.size = Vector2(vp.size)
	vp.add_child(drawer)

	var sm := ShaderMaterial.new()
	sm.shader = PANEL_SHADER
	sm.set_shader_parameter("panel_tex", vp.get_texture())
	sm.set_shader_parameter("grain_tex", HeliBase._TEX_NOISE_CRK)
	sm.set_shader_parameter("grain_scale", Vector2(maxf(12.0, w_m * 38.0), maxf(12.0, h_m * 38.0)))
	sm.set_shader_parameter("emission_base", 0.0)
	sm.set_shader_parameter("backlight_energy", 0.0)
	sm.set_shader_parameter("backlight_tint", Color("ffae60"))
	sm.set_shader_parameter("night_energy", 0.0)
	sm.set_shader_parameter("night_tint", Color("ffae60"))
	sm.set_shader_parameter("mfd_rects", mfd_rects)
	sm.set_shader_parameter("mfd_brightness", 0.0)
	heli.panel_mats.append(sm)

	var qm := QuadMesh.new()
	qm.size = Vector2(w_m, h_m)
	var mi := MeshInstance3D.new()
	mi.name = "H135_PanelQuad_%s" % key
	mi.mesh = qm
	mi.material_override = sm
	mi.position = Vector3(0.0, 0.0, -0.0020)
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	anchor.add_child(mi)

	_panel_vps[key] = {vp = vp, drawer = drawer, mat = sm, last_hash = "", last_t = -10.0}


func _register_hitboxes(heli: HeliBase, anc_f: Node3D, anc_p: Node3D, anc_o: Node3D) -> void:
	if anc_f != null:
		var fl := H135PanelsCls.front_layout()
		heli.hit("mMfdL", Vector3(float(fl.mfd_l.w), float(fl.mfd_l.h), 0.036), float(fl.mfd_l.cx), float(fl.mfd_l.cy), 0.014, anc_f)
		heli.hit("mMfdC", Vector3(float(fl.mfd_c.w), float(fl.mfd_c.h), 0.036), float(fl.mfd_c.cx), float(fl.mfd_c.cy), 0.014, anc_f)
		heli.hit("mMfdR", Vector3(float(fl.mfd_r.w), float(fl.mfd_r.h), 0.036), float(fl.mfd_r.cx), float(fl.mfd_r.cy), 0.014, anc_f)
		heli.hit("ai",    Vector3(float(fl.iesi.w), float(fl.iesi.h), 0.034),   float(fl.iesi.cx),  float(fl.iesi.cy),  0.014, anc_f)
		heli.hit("mAnn",  Vector3(float(fl.ann.w),  float(fl.ann.h) + 0.004, 0.030), float(fl.ann.cx), float(fl.ann.cy), 0.012, anc_f)
		for g in fl.standby:
			var r := float(g.r)
			heli.hit(str(g.id), Vector3(r * 2.1, r * 2.1, 0.032), float(g.x), float(g.y), 0.012, anc_f)

	if anc_p != null:
		var pl := H135PanelsCls.ped_layout()
		for sw in pl.switches:
			heli.hit(str(sw.id), Vector3(0.038, 0.050, 0.038), float(sw.x), float(sw.y), 0.018, anc_p)
		var sel_d: Dictionary = pl.sel
		heli.hit(str(sel_d.id), Vector3(0.038, 0.050, 0.036), float(sel_d.x), float(sel_d.y), 0.018, anc_p)
		for cd in pl.conds:
			heli.hit(str(cd.id), Vector3(0.036, 0.062, 0.054), float(cd.x), float(cd.y), 0.026, anc_p)

	if anc_o != null:
		var ol := H135PanelsCls.oh_layout()
		for sw in ol.switches:
			heli.hit(str(sw.id), Vector3(0.030, 0.044, 0.028), float(sw.x), float(sw.y), 0.014, anc_o)
		var rb: Dictionary = ol.rbrake
		heli.hit(str(rb.id), Vector3(0.048, 0.070, 0.052), float(rb.x), float(rb.y), 0.026, anc_o)

	if ck_root != null:
		heli.hit("cyc",   Vector3(0.100, 0.340, 0.100), 0.320, -0.280, -0.220, ck_root)
		heli.hit("coll",  Vector3(0.048, 0.048, 0.300), 0.155, -0.440, -0.180, ck_root)
		heli.hit("twist", Vector3(0.052, 0.052, 0.110), 0.155, -0.440, -0.430, ck_root)
		heli.hit("ped",   Vector3(0.280, 0.130, 0.090), 0.320, -0.450, -0.640, ck_root)


func _setup_lighting(heli: HeliBase) -> void:
	if ck_root == null:
		return
	for old_l in [heli.dome_light, heli.ck_panel_light, heli.ck_fill_light]:
		if old_l != null and is_instance_valid(old_l):
			if old_l.get_parent() != null:
				old_l.get_parent().remove_child(old_l)
			old_l.free()

	_dome_light = OmniLight3D.new()
	_dome_light.name = "H135_DomeLight"
	_dome_light.position = Vector3(0.0, 0.72, 0.04)
	_dome_light.omni_range = 2.8
	_dome_light.omni_attenuation = 1.25
	_dome_light.shadow_enabled = false
	_dome_light.light_energy = 0.0
	_dome_light.light_color = Color("ffae60")
	ck_root.add_child(_dome_light)

	_panel_light = OmniLight3D.new()
	_panel_light.name = "H135_PanelLight"
	_panel_light.position = Vector3(0.0, 0.36, -0.52)
	_panel_light.omni_range = 1.8
	_panel_light.omni_attenuation = 1.35
	_panel_light.shadow_enabled = false
	_panel_light.light_energy = 0.0
	_panel_light.light_color = Color("ffae60")
	ck_root.add_child(_panel_light)

	_fill_light = OmniLight3D.new()
	_fill_light.name = "H135_FillLight"
	_fill_light.position = Vector3(0.0, 0.16, -0.18)
	_fill_light.omni_range = 2.4
	_fill_light.omni_attenuation = 1.4
	_fill_light.shadow_enabled = false
	_fill_light.light_energy = 0.0
	_fill_light.light_color = Color(0.95, 0.97, 1.0)
	ck_root.add_child(_fill_light)

	heli.dome_light = _dome_light
	heli.ck_panel_light = _panel_light
	heli.ck_fill_light = _fill_light


func animate(heli: HeliBase, sim: Sim, dt: float) -> void:
	if ck_root == null or sim == null:
		return
	var S: Dictionary = sim.S
	var el: bool = bool(S.get("elec", false))
	var k := 1.0 if dt <= 0.0 else clampf(dt * 14.0, 0.0, 1.0)
	_front_time += maxf(0.0, dt)

	# 1. Switch toggles & red guards (mfcL, mfcR)
	var fcock: Array = S.get("fcock", [false, false])
	var apu: Dictionary = S.get("apu", {})
	var eng: Array = S.get("eng", [{}, {}])
	var sel_idx := clampi(int(S.get("sel", 0)), 0, 1)
	var sel_eng: Dictionary = eng[sel_idx] if sel_idx < eng.size() else {}
	var sw_states := {
		"msvc":    bool(S.get("svc", false)),
		"mpL":     bool(S.get("pL", false)) and bool(S.get("pR", false)),
		"mfcL":    bool(fcock[0]) if fcock.size() > 0 else false,
		"mfcR":    bool(fcock[1]) if fcock.size() > 1 else false,
		"mapuS":   bool(apu.get("on", false)) or bool(apu.get("start", false)),
		"mapuX":   false,
		"mhyd":    bool(S.get("hyd", false)),
		"mstart":  bool(sel_eng.get("start", false)) or bool(sel_eng.get("running", false)),
		"mabort":  false,
		"batt":    bool(S.get("batt", false)),
		"mgenL":   bool(S.get("genL", false)),
		"mgenR":   bool(S.get("genR", false)),
		"mbeacon": bool(S.get("beacon", false)),
		"nav":     bool(S.get("nav", false)),
		"ldg":     bool(S.get("ldg", false)),
		"dome":    bool(S.get("dome", false)),
	}
	for cid in sw_states:
		if not sw_nodes.has(cid):
			continue
		var d: Dictionary = sw_nodes[cid]
		var on := bool(sw_states[cid])
		var nd: Node3D = d.node
		var b_basis: Basis = d.base_basis
		var targ_b := b_basis * Basis(Vector3.RIGHT, -0.52 if on else 0.52)
		nd.transform.basis = nd.transform.basis.slerp(targ_b, k)
		if d.guard != null:
			var g: Node3D = d.guard
			var gb: Basis = d.guard_base
			var g_targ := gb * Basis(Vector3.RIGHT, -1.05 if on else 0.0)
			g.transform.basis = g.transform.basis.slerp(g_targ, k)

	# 2. Start selector rotary knob (msel: 0 = ENG 1 left, 1 = ENG 2 right)
	if knob_sel != null:
		var sel_b := knob_sel_base * Basis(Vector3.BACK, 0.52 if sel_idx == 0 else -0.52)
		knob_sel.transform.basis = knob_sel.transform.basis.slerp(sel_b, k)

	# 3. Dual FADEC Condition Levers (0=OFF, 1=IDLE, 2=FLIGHT) & Overhead Rotor Brake
	var cond: Array = S.get("cond", [0, 0])
	for i in range(mini(2, cond_levers.size())):
		var cd: Dictionary = cond_levers[i]
		var cl: Node3D = cd.node
		var b_basis: Basis = cd.base_basis
		var pos_i := int(cond[i])
		var targ := 0.44 if pos_i == 0 else (0.0 if pos_i == 1 else -0.44)
		var cl_b := b_basis * Basis(Vector3.RIGHT, targ)
		cl.transform.basis = cl.transform.basis.slerp(cl_b, k)

	if rbrake_node != null:
		var rb_ang := -0.48 if bool(S.get("rbrake", false)) else 0.36
		var rb_b := rbrake_base * Basis(Vector3.RIGHT, rb_ang)
		rbrake_node.transform.basis = rbrake_node.transform.basis.slerp(rb_b, k)

	# 4. Primary Flight Controls (Cyclic, Collective, Twist Grip, Pedals)
	if cyc_pivot != null:
		cyc_pivot.rotation.x = cyc_base.x - float(sim.C.cy) * 0.22
		cyc_pivot.rotation.z = cyc_base.z - float(sim.C.cx) * 0.22
	if col_pivot != null:
		col_pivot.rotation.x = col_base.x + (float(sim.C.coll) - 0.35) * 0.34
	if twist_pivot != null:
		twist_pivot.rotation.z = twist_base.z - float(S.get("twist", 0.0)) * 0.55
	if ped_l != null:
		ped_l.position.z = ped_l_base.z - float(sim.C.ped) * 0.045
	if ped_r != null:
		ped_r.position.z = ped_r_base.z + float(sim.C.ped) * 0.045

	# 5. Warm Amber Incandescent Night Lighting & Strict Cold-and-Dark Invariant
	var batt := bool(S.get("batt", false))
	var pwr := el or batt
	var night := bool(S.get("dome", false)) and pwr
	var amber_col := Color("ffae60")
	var day_col := Color(0.95, 0.97, 1.0)

	if _dome_light != null:
		_dome_light.light_color = amber_col if night else day_col
		_dome_light.light_energy = 0.55 if night else 0.0
	if _panel_light != null:
		_panel_light.light_color = amber_col if night else day_col
		_panel_light.light_energy = 0.42 if night else (0.14 if pwr else 0.0)
	if _fill_light != null:
		_fill_light.light_color = amber_col if night else day_col
		_fill_light.light_energy = (0.035 if night else 0.22) if pwr else 0.0

	var night_e := 0.58 if night else 0.0
	var bl_e := 0.06 if (pwr and not night) else 0.0
	var mfd_brt := (0.50 if night else 0.88) if el else 0.0
	for pk in _panel_vps:
		var pd: Dictionary = _panel_vps[pk]
		var sm: ShaderMaterial = pd.mat
		sm.set_shader_parameter("emission_base", 0.0)
		sm.set_shader_parameter("night_energy", night_e)
		sm.set_shader_parameter("night_tint", amber_col)
		sm.set_shader_parameter("backlight_energy", bl_e)
		sm.set_shader_parameter("backlight_tint", amber_col)
		sm.set_shader_parameter("mfd_brightness", mfd_brt)
		var dr: Control = pd.drawer
		if "sim_ref" in dr:
			dr.sim_ref = sim

	var leg_e := 0.34 if night else 0.0
	for bm in _blender_panel_mats:
		(bm as StandardMaterial3D).emission = amber_col
		(bm as StandardMaterial3D).emission_energy_multiplier = leg_e

	if _btn_green_mat != null:
		_btn_green_mat.emission_energy_multiplier = (0.32 if night else 0.50) if el else 0.0

	_set_lamp("H135_Lamp_Warn", el and bool(S.get("low", false)), Color("ff3b2f"), 1.3)
	_set_lamp("H135_Lamp_Caut", el and bool(S.get("rbrake", false)), amber_col, 1.1)
	_set_lamp("H135_Lamp_Panel_L", night, amber_col, 0.9)
	_set_lamp("H135_Lamp_Panel_R", night, amber_col, 0.9)
	_set_lamp("H135_DomeLens", night, amber_col, 1.1)

	# 6. Dirty-key SubViewport updates (UPDATE_ONCE)
	_update_panel_if_dirty("front", _hash_front(sim), 0.042)
	_update_panel_if_dirty("ped", _hash_ped(sim), 0.09)
	_update_panel_if_dirty("oh", _hash_oh(sim), 0.15)


func _set_lamp(nm: String, on: bool, col: Color, energy: float) -> void:
	if not lamp_mats.has(nm):
		return
	var lm: StandardMaterial3D = lamp_mats[nm]
	lm.emission = col
	lm.emission_energy_multiplier = energy if on else 0.0
	lm.albedo_color = col.darkened(0.25) if on else Color("1d1814")


func _update_panel_if_dirty(key: String, h: String, min_dt: float) -> void:
	if not _panel_vps.has(key):
		return
	var pd: Dictionary = _panel_vps[key]
	if h == str(pd.last_hash):
		return
	var last_s := str(pd.last_hash)
	var disc_new := h.get_slice("|", 0)
	var disc_old := last_s.get_slice("|", 0)
	if (_front_time - float(pd.last_t)) < min_dt and key == "front" and disc_new == disc_old:
		return
	pd.last_hash = h
	pd.last_t = _front_time
	var dr: Control = pd.drawer
	var vp: SubViewport = pd.vp
	dr.queue_redraw()
	vp.render_target_update_mode = SubViewport.UPDATE_ONCE


func redraw_panels(_heli: HeliBase, sim: Sim) -> void:
	if sim == null or sim.S == null:
		return
	var hashes := {
		"front": _hash_front(sim),
		"ped": _hash_ped(sim),
		"oh": _hash_oh(sim),
	}
	for key in _panel_vps:
		var pd: Dictionary = _panel_vps[key]
		var dr: Control = pd.drawer
		if "sim_ref" in dr:
			dr.sim_ref = sim
		var h := str(hashes.get(key, ""))
		if h != str(pd.last_hash):
			pd.last_hash = h
			pd.last_t = _front_time
			dr.queue_redraw()
			(pd.vp as SubViewport).render_target_update_mode = SubViewport.UPDATE_ONCE


func _hash_front(sim: Sim) -> String:
	var S: Dictionary = sim.S
	var eu := Sim.euler_yxz(sim.q)
	var eng: Array = S.get("eng", [{}, {}])
	var ng1 := float(eng[0].get("ng", 0.0)) if eng.size() > 0 else 0.0
	var ng2 := float(eng[1].get("ng", 0.0)) if eng.size() > 1 else 0.0
	var egt1 := float(eng[0].get("egt", 0.0)) if eng.size() > 0 else 0.0
	var egt2 := float(eng[1].get("egt", 0.0)) if eng.size() > 1 else 0.0
	var fcock: Array = S.get("fcock", [false, false])
	var apu: Dictionary = S.get("apu", {})
	var hyd_low := float(S.get("hydP", 0.0)) < 30.0
	var disc := "%d:%d:%d:%d%d%d%d%d%d%d%d%d%d%d%d" % [
		int(S.get("mfd_l_page", 0)),
		int(S.get("mfd_c_page", 1)),
		int(S.get("mfd_r_page", 2)),
		1 if bool(S.get("elec", false)) else 0,
		1 if bool(S.get("batt", false)) else 0,
		1 if bool(S.get("dome", false)) else 0,
		1 if bool(S.get("sas", false)) else 0,
		1 if hyd_low else 0,
		1 if bool(S.get("rbrake", false)) else 0,
		1 if (fcock.size() > 0 and bool(fcock[0])) else 0,
		1 if (fcock.size() > 1 and bool(fcock[1])) else 0,
		1 if bool(apu.get("on", false)) else 0,
		1 if bool(apu.get("start", false)) else 0,
		1 if bool(S.get("low", false)) else 0,
		int(S.get("sel", 0)),
	]
	return "%s|%d|%d|%d|%d|%d|%d|%d|%d|%d|%d|%d|%d|%d|%d" % [
		disc,
		roundi(sim.v.length() * 10.0),
		roundi(sim.p.y * 2.0),
		roundi(sim.agl * 3.0),
		roundi(eu.z * 50.0),
		roundi(eu.x * 50.0),
		roundi(eu.y * 40.0),
		roundi(sim.Om * 2.0),
		roundi(ng1 * 10.0),
		roundi(ng2 * 10.0),
		roundi(maxf(egt1, egt2) * 0.5),
		roundi(float(S.get("hydP", 0.0))),
		roundi(float(sim.C.coll) * 50.0),
		roundi(float(S.get("fuel", 0.0)) * 0.5),
		roundi(float(S.get("volts", 0.0)) * 10.0),
	]


func _hash_ped(sim: Sim) -> String:
	var S: Dictionary = sim.S
	var fcock: Array = S.get("fcock", [false, false])
	var cond: Array = S.get("cond", [0, 0])
	var apu: Dictionary = S.get("apu", {})
	var eng: Array = S.get("eng", [{}, {}])
	var e0: Dictionary = eng[0] if eng.size() > 0 else {}
	var e1: Dictionary = eng[1] if eng.size() > 1 else {}
	return "%d|%d|%d|%d|%d|%d|%d|%d|%d|%d|%d|%d|%d|%d|%d|%d" % [
		1 if bool(S.get("elec", false)) else 0,
		1 if bool(S.get("batt", false)) else 0,
		1 if bool(S.get("dome", false)) else 0,
		1 if bool(S.get("sas", false)) else 0,
		1 if bool(S.get("svc", false)) else 0,
		1 if (bool(S.get("pL", false)) and bool(S.get("pR", false))) else 0,
		1 if (fcock.size() > 0 and bool(fcock[0])) else 0,
		1 if (fcock.size() > 1 and bool(fcock[1])) else 0,
		1 if bool(apu.get("on", false)) else 0,
		1 if bool(apu.get("start", false)) else 0,
		int(S.get("sel", 0)),
		1 if bool(S.get("hyd", false)) else 0,
		int(cond[0]) if cond.size() > 0 else 0,
		int(cond[1]) if cond.size() > 1 else 0,
		1 if (bool(e0.get("start", false)) or bool(e0.get("running", false))) else 0,
		1 if (bool(e1.get("start", false)) or bool(e1.get("running", false))) else 0,
	]


func _hash_oh(sim: Sim) -> String:
	var S: Dictionary = sim.S
	return "%d|%d|%d|%d|%d|%d|%d|%d|%d" % [
		1 if bool(S.get("elec", false)) else 0,
		1 if bool(S.get("batt", false)) else 0,
		1 if bool(S.get("genL", false)) else 0,
		1 if bool(S.get("genR", false)) else 0,
		1 if bool(S.get("beacon", false)) else 0,
		1 if bool(S.get("nav", false)) else 0,
		1 if bool(S.get("ldg", false)) else 0,
		1 if bool(S.get("dome", false)) else 0,
		1 if bool(S.get("rbrake", false)) else 0,
	]
