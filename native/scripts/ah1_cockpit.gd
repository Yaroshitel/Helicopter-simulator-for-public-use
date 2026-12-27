class_name AH1Cockpit extends RefCounted
## Dedicated Bell AH-1W SuperCobra 3D interactive cockpit driver.
## Binds Blender-built AH1_PilotCockpit, installs 4 UPDATE_ONCE SubViewports
## (front + left + right + overhead) with west_glass_panel.gdshader, overrides canopy/gauge glass,
## animates 3D switches/guards/pushbuttons/condition levers/flight controls,
## and drives calibrated NVG emerald-green (#3ee07a) night lighting with strict cold-and-dark invariant.

const PANEL_SHADER := preload("res://shaders/cockpit/west_glass_panel.gdshader")
const AH1PanelsCls := preload("res://scripts/ah1_panels.gd")
const PS := AH1PanelsCls.DEFAULT_PS

var ck_root: Node3D = null

var sw_nodes: Dictionary = {}       # cid -> {node: Node3D, base_rot: Vector3, guard: Node3D?, guard_base: Vector3}
var btn_nodes: Dictionary = {}      # cid -> {node: Node3D, base_pos: Vector3}
var knob_sel: Node3D = null
var knob_sel_base := Vector3.ZERO
var cond_levers: Array = []         # [{node, base_rot}]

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

var reticle_mat: StandardMaterial3D = null
var _blender_panel_mats: Array = []
var _btn_mats: Array = []

var _panel_vps: Dictionary = {}     # key -> {vp: SubViewport, drawer: Control, mat: ShaderMaterial, last_hash: String, last_t: float}
var _front_time := 0.0

var _dome_light: OmniLight3D = null
var _panel_light: OmniLight3D = null
var _fill_light: OmniLight3D = null


static func _find_node(root: Node, target: String) -> Node3D:
	if root == null:
		return null
	if (root.name == target or root.name.begins_with(target + ".")) and root is Node3D:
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
	ck_root = _find_node(root, "AH1_PilotCockpit")
	if ck_root == null:
		push_warning("[AH1Cockpit] AH1_PilotCockpit missing in ah1.glb")
		return

	HeliBase._ensure_cockpit_assets()
	_override_blender_glass_and_collect_panels(root)
	_bind_controls()

	var anc_f := _find_node(ck_root, "AH1_PanelAnchor_Front")
	var anc_l := _find_node(ck_root, "AH1_PanelAnchor_Left")
	var anc_r := _find_node(ck_root, "AH1_PanelAnchor_Right")
	var anc_o := _find_node(ck_root, "AH1_PanelAnchor_Overhead")

	var sim_ref = heli.sim
	_build_panel_vp(
		heli, "front", anc_f, AH1PanelsCls.FRONT_W, AH1PanelsCls.FRONT_H,
		AH1PanelsCls.AH1FrontPanel.new(sim_ref, PS),
		[
			Vector4(0.65185, 0.34375, 0.94815, 0.80625), # Lower-right NTS/WPN CRT (mMfdR)
			Vector4(0.05556, 0.03750, 0.94444, 0.11250), # Top mAnn annunciator strip
			Vector4.ZERO,
			Vector4.ZERO,
		],
	)
	_build_panel_vp(
		heli, "left", anc_l, AH1PanelsCls.LEFT_W, AH1PanelsCls.LEFT_H,
		AH1PanelsCls.AH1LeftConsole.new(sim_ref, PS),
		[Vector4.ZERO, Vector4.ZERO, Vector4.ZERO, Vector4.ZERO],
	)
	_build_panel_vp(
		heli, "right", anc_r, AH1PanelsCls.RIGHT_W, AH1PanelsCls.RIGHT_H,
		AH1PanelsCls.AH1RightConsole.new(sim_ref, PS),
		[Vector4.ZERO, Vector4.ZERO, Vector4.ZERO, Vector4.ZERO],
	)
	_build_panel_vp(
		heli, "overhead", anc_o, AH1PanelsCls.OH_W, AH1PanelsCls.OH_H,
		AH1PanelsCls.AH1OverheadPanel.new(sim_ref, PS),
		[Vector4.ZERO, Vector4.ZERO, Vector4.ZERO, Vector4.ZERO],
	)

	_register_hitboxes(heli, anc_f, anc_l, anc_r, anc_o)
	_setup_lighting(heli)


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

	var comb_mat := StandardMaterial3D.new()
	comb_mat.albedo_color = Color(0.14, 0.36, 0.24, 0.12)
	comb_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	comb_mat.roughness = 0.04
	comb_mat.metallic = 0.10
	comb_mat.clearcoat_enabled = true
	comb_mat.clearcoat = 1.0
	comb_mat.clearcoat_roughness = 0.03
	comb_mat.cull_mode = BaseMaterial3D.CULL_DISABLED

	reticle_mat = StandardMaterial3D.new()
	reticle_mat.albedo_color = Color("3ee07a")
	reticle_mat.emission_enabled = true
	reticle_mat.emission = Color("3ee07a")
	reticle_mat.emission_energy_multiplier = 0.0
	reticle_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	reticle_mat.cull_mode = BaseMaterial3D.CULL_DISABLED

	var seen_mats := {}
	_walk_materials(root, ext_glass_mat, gauge_glass_mat, comb_mat, seen_mats)


func _walk_materials(n: Node, ext_glass_mat: Material, gauge_glass_mat: Material, comb_mat: Material, seen: Dictionary) -> void:
	if n is MeshInstance3D:
		var mi := n as MeshInstance3D
		var nm := mi.name
		if nm.begins_with("AH1_CanopyGlass") or nm.begins_with("AH1_WindowGlass"):
			mi.material_override = ext_glass_mat
			if mi.mesh != null:
				for s in mi.mesh.get_surface_count():
					mi.set_surface_override_material(s, ext_glass_mat)
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		elif nm.begins_with("AH1_GaugeGlass") or nm == "AH1_FrontGlass":
			mi.material_override = gauge_glass_mat
			if mi.mesh != null:
				for s in mi.mesh.get_surface_count():
					mi.set_surface_override_material(s, gauge_glass_mat)
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		elif nm == "AH1_HUDGlass":
			mi.material_override = comb_mat
			if mi.mesh != null:
				for s in mi.mesh.get_surface_count():
					mi.set_surface_override_material(s, comb_mat)
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		elif nm == "AH1_HUDReticle":
			mi.material_override = reticle_mat
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		elif mi.mesh != null:
			for s in range(mi.mesh.get_surface_count()):
				var mat := mi.get_active_material(s)
				if mat is StandardMaterial3D and not seen.has(mat):
					seen[mat] = true
					var std := mat as StandardMaterial3D
					if "AH1_Interior" in std.resource_name:
						std.transparency = BaseMaterial3D.TRANSPARENCY_DISABLED
						std.cull_mode = BaseMaterial3D.CULL_BACK
					elif "AH1_CockpitPanels" in std.resource_name:
						std.emission_enabled = true
						std.emission_operator = BaseMaterial3D.EMISSION_OP_MULTIPLY
						std.emission = Color("3ee07a")
						std.emission_energy_multiplier = 0.0
						_blender_panel_mats.append(std)
					elif "AH1_BtnGreen" in std.resource_name or "AH1_BtnRed" in std.resource_name:
						std.emission_enabled = true
						std.emission_energy_multiplier = 0.0
						_btn_mats.append(std)
	for ch in n.get_children():
		_walk_materials(ch, ext_glass_mat, gauge_glass_mat, comb_mat, seen)


func _bind_controls() -> void:
	var sw_cids := [
		"msvc", "mpL", "mfcL", "mfcR",
		"batt", "mgenL", "mgenR", "mbeacon", "nav", "ldg", "dome",
		"mhyd", "rbrake",
	]
	for cid in sw_cids:
		var nd := _find_node(ck_root, "AH1_Sw_%s" % cid)
		if nd != null:
			var g := _find_node(ck_root, "AH1_Guard_%s" % cid)
			sw_nodes[cid] = {
				node = nd,
				base_rot = nd.rotation,
				guard = g,
				guard_base = g.rotation if g != null else Vector3.ZERO,
			}

	for bid in ["mapuS", "mapuX", "mstart", "mabort"]:
		var bn := _find_node(ck_root, "AH1_Btn_%s" % bid)
		if bn != null:
			btn_nodes[bid] = {node = bn, base_pos = bn.position}

	knob_sel = _find_node(ck_root, "AH1_StartSelKnob")
	if knob_sel != null:
		knob_sel_base = knob_sel.rotation

	for tag in ["L", "R"]:
		var cl := _find_node(ck_root, "AH1_CondLever_%s" % tag)
		if cl != null:
			cond_levers.append({node = cl, base_rot = cl.rotation})

	cyc_pivot = _find_node(ck_root, "AH1_CyclicPivot")
	if cyc_pivot != null:
		cyc_base = cyc_pivot.rotation
	col_pivot = _find_node(ck_root, "AH1_CollectivePivot")
	if col_pivot != null:
		col_base = col_pivot.rotation
	twist_pivot = _find_node(ck_root, "AH1_TwistGripPivot")
	if twist_pivot != null:
		twist_base = twist_pivot.rotation
	ped_l = _find_node(ck_root, "AH1_Pedal_L")
	if ped_l != null:
		ped_l_base = ped_l.position
	ped_r = _find_node(ck_root, "AH1_Pedal_R")
	if ped_r != null:
		ped_r_base = ped_r.position


func _build_panel_vp(heli: HeliBase, key: String, anchor: Node3D, w_m: float, h_m: float, drawer: Control, mfd_rects: Array) -> void:
	if anchor == null:
		return
	var vp := SubViewport.new()
	vp.name = "AH1_VP_%s" % key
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
	sm.set_shader_parameter("backlight_tint", Color("3ee07a"))
	sm.set_shader_parameter("night_energy", 0.0)
	sm.set_shader_parameter("night_tint", Color("3ee07a"))
	sm.set_shader_parameter("mfd_rects", mfd_rects)
	sm.set_shader_parameter("mfd_brightness", 0.0)
	heli.panel_mats.append(sm)

	var qm := QuadMesh.new()
	qm.size = Vector2(w_m, h_m)
	var mi := MeshInstance3D.new()
	mi.name = "AH1_PanelQuad_%s" % key
	mi.mesh = qm
	mi.material_override = sm
	mi.position = Vector3(0.0, 0.0, -0.0020)
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	anchor.add_child(mi)

	_panel_vps[key] = {vp = vp, drawer = drawer, mat = sm, last_hash = "", last_t = -10.0}


func _register_hitboxes(heli: HeliBase, anc_f: Node3D, anc_l: Node3D, anc_r: Node3D, anc_o: Node3D) -> void:
	if anc_f != null:
		var fl := AH1PanelsCls.front_layout()
		var mr: Dictionary = fl.mfd_r
		heli.hit("mMfdR", Vector3(float(mr.w) + 0.012, float(mr.h) + 0.012, 0.044), float(mr.cx), float(mr.cy), 0.014, anc_f)
		var an: Dictionary = fl.ann
		heli.hit("mAnn", Vector3(float(an.w), float(an.h) + 0.006, 0.032), float(an.cx), float(an.cy), 0.012, anc_f)
		for g in fl.gauges:
			var rr := float(g.r) * 1.9
			heli.hit(str(g.id), Vector3(rr, rr, 0.036), float(g.x), float(g.y), 0.012, anc_f)

	if anc_l != null:
		var ll := AH1PanelsCls.left_layout()
		for sw in ll.switches:
			heli.hit(str(sw.id), Vector3(0.044, 0.048, 0.042), float(sw.x), float(sw.y), 0.018, anc_l)
		for b in ll.buttons:
			heli.hit(str(b.id), Vector3(0.042, 0.042, 0.036), float(b.x), float(b.y), 0.016, anc_l)
		var sel: Dictionary = ll.sel
		heli.hit("msel", Vector3(0.044, 0.044, 0.038), float(sel.x), float(sel.y), 0.016, anc_l)
		for cd in ll.conds:
			heli.hit(str(cd.id), Vector3(0.042, 0.088, 0.068), float(cd.x), float(cd.y), 0.036, anc_l)

	if anc_r != null:
		var rl := AH1PanelsCls.right_layout()
		for sw in rl.switches:
			heli.hit(str(sw.id), Vector3(0.046, 0.050, 0.042), float(sw.x), float(sw.y), 0.018, anc_r)

	if anc_o != null:
		var ol := AH1PanelsCls.oh_layout()
		for sw in ol.switches:
			heli.hit(str(sw.id), Vector3(0.054, 0.058, 0.048), float(sw.x), float(sw.y), 0.018, anc_o)

	if ck_root != null:
		heli.hit("cyc",   Vector3(0.100, 0.320, 0.100),  0.000, -0.130, -0.250, ck_root)
		heli.hit("coll",  Vector3(0.048, 0.048, 0.220), -0.185, -0.275, -0.050, ck_root)
		heli.hit("twist", Vector3(0.052, 0.052, 0.120), -0.185, -0.245, -0.220, ck_root)
		heli.hit("ped",   Vector3(0.320, 0.140, 0.100),  0.000, -0.375, -0.466, ck_root)


func _setup_lighting(heli: HeliBase) -> void:
	if ck_root == null:
		return
	for old_l in [heli.dome_light, heli.ck_panel_light, heli.ck_fill_light]:
		if old_l != null and is_instance_valid(old_l):
			if old_l.get_parent() != null:
				old_l.get_parent().remove_child(old_l)
			old_l.free()

	_dome_light = OmniLight3D.new()
	_dome_light.name = "AH1_DomeLight"
	_dome_light.position = Vector3(0.0, 0.72, -0.12)
	_dome_light.omni_range = 2.4
	_dome_light.omni_attenuation = 1.25
	_dome_light.shadow_enabled = false
	_dome_light.light_energy = 0.0
	_dome_light.light_color = Color("3ee07a")
	ck_root.add_child(_dome_light)

	_panel_light = OmniLight3D.new()
	_panel_light.name = "AH1_PanelNvgLight"
	_panel_light.position = Vector3(0.0, 0.36, -0.42)
	_panel_light.omni_range = 1.7
	_panel_light.omni_attenuation = 1.35
	_panel_light.shadow_enabled = false
	_panel_light.light_energy = 0.0
	_panel_light.light_color = Color("3ee07a")
	ck_root.add_child(_panel_light)

	_fill_light = OmniLight3D.new()
	_fill_light.name = "AH1_FillLight"
	_fill_light.position = Vector3(0.0, 0.14, -0.16)
	_fill_light.omni_range = 2.0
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

	# 1. Switch toggles & red guards
	var fcock: Array = S.get("fcock", [false, false])
	var sw_states := {
		"msvc":    bool(S.get("svc", false)),
		"mpL":     bool(S.get("pL", false)),
		"mfcL":    bool(fcock[0]),
		"mfcR":    bool(fcock[1]),
		"batt":    bool(S.get("batt", false)),
		"mgenL":   bool(S.get("genL", false)),
		"mgenR":   bool(S.get("genR", false)),
		"mbeacon": bool(S.get("beacon", false)),
		"nav":     bool(S.get("nav", false)),
		"ldg":     bool(S.get("ldg", false)),
		"dome":    bool(S.get("dome", false)),
		"mhyd":    bool(S.get("hyd", false)),
		"rbrake":  not bool(S.get("rbrake", false)), # REL up (true), BRK down (false)
	}
	for cid in sw_states:
		if not sw_nodes.has(cid):
			continue
		var d: Dictionary = sw_nodes[cid]
		var on := bool(sw_states[cid])
		var nd: Node3D = d.node
		var brot: Vector3 = d.base_rot
		nd.rotation.x = lerpf(nd.rotation.x, brot.x + (-0.52 if on else 0.52), k)
		if d.guard != null:
			var g: Node3D = d.guard
			var gbase: Vector3 = d.guard_base
			g.rotation.x = lerpf(g.rotation.x, gbase.x + (-1.05 if on else 0.0), k)

	# 2. Pushbuttons & start selector
	var apu: Dictionary = S.get("apu", {})
	var eng: Array = S.get("eng", [{}, {}])
	var sel_idx := clampi(int(S.get("sel", 0)), 0, 1)
	var sel_eng: Dictionary = eng[sel_idx] if sel_idx < eng.size() else {}
	var btn_pressed := {
		"mapuS":  bool(apu.get("start", false)),
		"mapuX":  false,
		"mstart": bool(sel_eng.get("start", false)),
		"mabort": false,
	}
	for bid in btn_pressed:
		if btn_nodes.has(bid):
			var bd: Dictionary = btn_nodes[bid]
			var bn: Node3D = bd.node
			var bpos: Vector3 = bd.base_pos
			bn.position.z = lerpf(bn.position.z, bpos.z - (0.004 if bool(btn_pressed[bid]) else 0.0), k)

	if knob_sel != null:
		knob_sel.rotation.z = lerpf(knob_sel.rotation.z, knob_sel_base.z + (-0.55 if sel_idx == 0 else 0.55), k)

	# 3. Twin T700 condition levers (0=STOP, 1=IDLE, 2=AUTO)
	var cond: Array = S.get("cond", [0, 0])
	for i in range(mini(2, cond_levers.size())):
		var cd: Dictionary = cond_levers[i]
		var cl: Node3D = cd.node
		var b_rot: Vector3 = cd.base_rot
		var pos_i := int(cond[i])
		var targ := 0.42 if pos_i == 0 else (0.02 if pos_i == 1 else -0.44)
		cl.rotation.x = lerpf(cl.rotation.x, b_rot.x + targ, k)

	# 4. Flight Controls (Cyclic, Collective, Twist Grip, Pedals)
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

	# 5. NVG Emerald-Green (#3ee07a) Night Lighting & Strict Cold-and-Dark Invariant
	var batt := bool(S.get("batt", false))
	var pwr := el or batt
	var night := bool(S.get("dome", false)) and pwr
	var nvg_col := Color("3ee07a")
	var day_col := Color(0.95, 0.97, 1.0)

	if _dome_light != null:
		_dome_light.light_color = nvg_col if night else day_col
		_dome_light.light_energy = 0.56 if night else 0.0
	if _panel_light != null:
		_panel_light.light_color = nvg_col if night else day_col
		_panel_light.light_energy = 0.42 if night else (0.12 if pwr else 0.0)
	if _fill_light != null:
		_fill_light.light_color = nvg_col if night else day_col
		_fill_light.light_energy = (0.035 if night else 0.22) if pwr else 0.0

	var night_e := 0.58 if night else 0.0
	var bl_e := 0.06 if (pwr and not night) else 0.0
	var mfd_brt := (0.50 if night else 0.88) if el else 0.0
	for pk in _panel_vps:
		var pd: Dictionary = _panel_vps[pk]
		var sm: ShaderMaterial = pd.mat
		sm.set_shader_parameter("emission_base", 0.0)
		sm.set_shader_parameter("night_energy", night_e)
		sm.set_shader_parameter("night_tint", nvg_col)
		sm.set_shader_parameter("backlight_energy", bl_e)
		sm.set_shader_parameter("backlight_tint", nvg_col)
		sm.set_shader_parameter("mfd_brightness", mfd_brt)
		var dr: Control = pd.drawer
		if "sim_ref" in dr:
			dr.sim_ref = sim

	var leg_e := 0.34 if night else 0.0
	for bm in _blender_panel_mats:
		(bm as StandardMaterial3D).emission = nvg_col
		(bm as StandardMaterial3D).emission_energy_multiplier = leg_e

	var btn_e := (0.55 if night else 0.35) if el else 0.0
	for bmat in _btn_mats:
		(bmat as StandardMaterial3D).emission_energy_multiplier = btn_e

	if reticle_mat != null:
		reticle_mat.emission_energy_multiplier = (1.1 if night else 1.6) if el else 0.0

	# 6. Dirty-key SubViewport updates (UPDATE_ONCE)
	_update_panel_if_dirty("front", _hash_front(sim), 0.042)
	_update_panel_if_dirty("left", _hash_left(sim), 0.08)
	_update_panel_if_dirty("right", _hash_right(sim), 0.08)
	_update_panel_if_dirty("overhead", _hash_overhead(sim), 0.10)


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
		"front":    _hash_front(sim),
		"left":     _hash_left(sim),
		"right":    _hash_right(sim),
		"overhead": _hash_overhead(sim),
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
	var e0: Dictionary = eng[0] if eng.size() > 0 else {}
	var e1: Dictionary = eng[1] if eng.size() > 1 else {}
	var apu: Dictionary = S.get("apu", {})
	var disc := "%d:%d%d%d%d%d%d%d%d%d%d" % [
		int(S.get("mfd_r_page", 0)),
		1 if bool(S.get("elec", false)) else 0,
		1 if bool(S.get("batt", false)) else 0,
		1 if bool(S.get("dome", false)) else 0,
		1 if bool(S.get("sas", false)) else 0,
		1 if bool(S.get("hyd", false)) else 0,
		1 if bool(S.get("rbrake", false)) else 0,
		1 if bool(S.get("low", false)) else 0,
		1 if bool(apu.get("on", false)) else 0,
		1 if bool(S.get("genL", false)) else 0,
		1 if bool(S.get("genR", false)) else 0,
	]
	return "%s|%d|%d|%d|%d|%d|%d|%d|%d|%d|%d|%d|%d" % [
		disc,
		roundi(sim.v.length() * 10.0),
		roundi(sim.p.y * 2.0),
		roundi(sim.agl * 3.0),
		roundi(eu.z * 50.0),
		roundi(eu.x * 50.0),
		roundi(eu.y * 40.0),
		roundi(sim.Om * 2.0),
		roundi(sim.We * 2.0),
		roundi((float(e0.get("ng", 0.0)) + float(e1.get("ng", 0.0))) * 10.0),
		roundi((float(e0.get("egt", 0.0)) + float(e1.get("egt", 0.0))) * 0.5),
		roundi(float(S.get("hydP", 0.0))),
		roundi(float(sim.C.coll) * 50.0),
	]


func _hash_left(sim: Sim) -> String:
	var S: Dictionary = sim.S
	var apu: Dictionary = S.get("apu", {})
	var fcock: Array = S.get("fcock", [false, false])
	var cond: Array = S.get("cond", [0, 0])
	return "%d|%d|%d|%d|%d|%d|%d|%d|%d" % [
		1 if bool(S.get("elec", false)) else 0,
		1 if bool(apu.get("on", false)) else 0,
		1 if bool(S.get("svc", false)) else 0,
		1 if bool(S.get("pL", false)) else 0,
		(1 if bool(fcock[0]) else 0) + (2 if bool(fcock[1]) else 0),
		int(S.get("sel", 0)),
		int(cond[0]) if cond.size() > 0 else 0,
		int(cond[1]) if cond.size() > 1 else 0,
		1 if bool(S.get("dome", false)) else 0,
	]


func _hash_right(sim: Sim) -> String:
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
		roundi(float(S.get("volts", 0.0)) * 10.0),
	]


func _hash_overhead(sim: Sim) -> String:
	var S: Dictionary = sim.S
	return "%d|%d|%d|%d" % [
		1 if bool(S.get("elec", false)) else 0,
		1 if bool(S.get("hyd", false)) else 0,
		1 if bool(S.get("rbrake", false)) else 0,
		roundi(float(S.get("hydP", 0.0))),
	]
