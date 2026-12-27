class_name AH64Cockpit extends RefCounted
## Dedicated Boeing AH-64D Apache Longbow 3D interactive cockpit driver.
## Binds Blender-built AH64_PilotCockpit, installs 4 UPDATE_ONCE SubViewports
## (front + left + right + oh) with west_glass_panel.gdshader, overrides canopy/gauge glass,
## animates 3D switches/guards/pushbuttons/levers/flight controls, and drives NVG emerald-green lighting.

const PANEL_SHADER := preload("res://shaders/cockpit/west_glass_panel.gdshader")
const AH64PanelsCls := preload("res://scripts/ah64_panels.gd")
const PS := AH64PanelsCls.DEFAULT_PS

var ck_root: Node3D = null

var sw_nodes: Dictionary = {}       # cid -> {node: Node3D, base_rot: Vector3, guard: Node3D?, guard_base: Vector3}
var btn_nodes: Dictionary = {}      # cid -> {node: Node3D, base_pos: Vector3}
var knob_sel: Node3D = null
var knob_sel_base := Vector3.ZERO
var cond_levers: Array = []         # [{node, base_rot}]
var rbrake_node: Node3D = null
var rbrake_base := Vector3.ZERO
var pbrake_node: Node3D = null
var pbrake_base := Vector3.ZERO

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
var reticle_mat: StandardMaterial3D = null
var _blender_panel_mats: Array = []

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


static func _rect_uv(cx: float, cy: float, rw: float, rh: float, w: float, h: float) -> Vector4:
	return Vector4(
		(cx - rw * 0.5) / w + 0.5,
		0.5 - (cy + rh * 0.5) / h,
		(cx + rw * 0.5) / w + 0.5,
		0.5 - (cy - rh * 0.5) / h
	)


static func build(heli: HeliBase) -> RefCounted:
	var ck = new()
	ck._init_from_glb(heli)
	return ck


func _init_from_glb(heli: HeliBase) -> void:
	var root := heli.model
	ck_root = _find_node(root, "AH64_PilotCockpit")
	if ck_root == null:
		push_warning("[AH64Cockpit] AH64_PilotCockpit missing in ah64.glb")
		return

	HeliBase._ensure_cockpit_assets()
	_override_blender_glass_and_collect_panels(root)
	_bind_controls()

	var anc_f := _find_node(ck_root, "AH64_PanelAnchor_Front")
	var anc_l := _find_node(ck_root, "AH64_PanelAnchor_Left")
	var anc_r := _find_node(ck_root, "AH64_PanelAnchor_Right")
	var anc_o := _find_node(ck_root, "AH64_PanelAnchor_Overhead")

	var sim_ref = heli.sim
	var fw := AH64PanelsCls.FRONT_W
	var fh := AH64PanelsCls.FRONT_H
	_build_panel_vp(
		heli, "front", anc_f, fw, fh,
		AH64PanelsCls.AH64FrontPanel.new(sim_ref, PS),
		[
			_rect_uv(-0.200, -0.030, 0.146, 0.146, fw, fh), # mMfdL
			_rect_uv( 0.200, -0.030, 0.146, 0.146, fw, fh), # mMfdR
			_rect_uv( 0.000,  0.114, 0.220, 0.052, fw, fh), # EUFD
			_rect_uv(-0.205,  0.114, 0.128, 0.038, fw, fh), # mAnn
		],
	)
	_build_panel_vp(
		heli, "left", anc_l, AH64PanelsCls.LEFT_W, AH64PanelsCls.LEFT_H,
		AH64PanelsCls.AH64LeftConsole.new(sim_ref, PS),
		[Vector4.ZERO, Vector4.ZERO, Vector4.ZERO, Vector4.ZERO],
	)
	var rw := AH64PanelsCls.RIGHT_W
	var rh := AH64PanelsCls.RIGHT_H
	_build_panel_vp(
		heli, "right", anc_r, rw, rh,
		AH64PanelsCls.AH64RightConsole.new(sim_ref, PS),
		[_rect_uv(0.0, -0.145, 0.145, 0.044, rw, rh), Vector4.ZERO, Vector4.ZERO, Vector4.ZERO],
	)
	_build_panel_vp(
		heli, "oh", anc_o, AH64PanelsCls.OH_W, AH64PanelsCls.OH_H,
		AH64PanelsCls.AH64OverheadPanel.new(sim_ref, PS),
		[Vector4.ZERO, Vector4.ZERO, Vector4.ZERO, Vector4.ZERO],
	)

	_register_hitboxes(heli, anc_f, anc_l, anc_r, anc_o)
	_setup_lighting(heli)


func _override_blender_glass_and_collect_panels(root: Node) -> void:
	if root == null:
		return
	var ext_glass_mat := StandardMaterial3D.new()
	ext_glass_mat.albedo_color = Color(0.08, 0.13, 0.15, 0.13)
	ext_glass_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	ext_glass_mat.roughness = 0.04
	ext_glass_mat.metallic = 0.14
	ext_glass_mat.clearcoat_enabled = true
	ext_glass_mat.clearcoat = 1.0
	ext_glass_mat.clearcoat_roughness = 0.03
	ext_glass_mat.cull_mode = BaseMaterial3D.CULL_BACK

	var gauge_glass_mat := StandardMaterial3D.new()
	gauge_glass_mat.albedo_color = Color(0.06, 0.10, 0.10, 0.08)
	gauge_glass_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	gauge_glass_mat.roughness = 0.04
	gauge_glass_mat.metallic = 0.03
	gauge_glass_mat.clearcoat_enabled = true
	gauge_glass_mat.clearcoat = 1.0
	gauge_glass_mat.clearcoat_roughness = 0.05
	gauge_glass_mat.cull_mode = BaseMaterial3D.CULL_DISABLED

	var comb_mat := StandardMaterial3D.new()
	comb_mat.albedo_color = Color(0.10, 0.32, 0.18, 0.09)
	comb_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	comb_mat.roughness = 0.03
	comb_mat.clearcoat_enabled = true
	comb_mat.clearcoat = 1.0
	comb_mat.clearcoat_roughness = 0.02
	comb_mat.cull_mode = BaseMaterial3D.CULL_DISABLED

	var ret_tex := _make_reticle_texture()
	reticle_mat = StandardMaterial3D.new()
	reticle_mat.albedo_color = Color(0.24, 0.88, 0.48, 0.88)
	reticle_mat.albedo_texture = ret_tex
	reticle_mat.emission_enabled = true
	reticle_mat.emission = Color("3ee07a")
	reticle_mat.emission_texture = ret_tex
	reticle_mat.emission_energy_multiplier = 0.0
	reticle_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	reticle_mat.cull_mode = BaseMaterial3D.CULL_DISABLED

	var seen_mats := {}
	_walk_materials(root, ext_glass_mat, gauge_glass_mat, comb_mat, seen_mats)


func _walk_materials(n: Node, ext_glass_mat: Material, gauge_glass_mat: Material, comb_mat: Material, seen: Dictionary) -> void:
	if n is MeshInstance3D:
		var mi := n as MeshInstance3D
		var nm := mi.name
		if nm.begins_with("AH64_CanopyGlass") or nm.begins_with("AH64_WindowGlass"):
			mi.material_override = ext_glass_mat
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		elif nm.begins_with("AH64_GaugeGlass"):
			mi.material_override = gauge_glass_mat
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		elif nm == "AH64_SightCombiner":
			mi.material_override = comb_mat
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		elif nm == "AH64_SightReticle":
			mi.material_override = reticle_mat
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		elif nm in ["AH64_Lamp_Nvg_L", "AH64_Lamp_Nvg_R", "AH64_DomeLens"]:
			var lm := StandardMaterial3D.new()
			lm.albedo_color = Color("163020")
			lm.roughness = 0.22
			lm.emission_enabled = true
			lm.emission = Color("3ee07a")
			lm.emission_energy_multiplier = 0.0
			mi.material_override = lm
			lamp_mats[nm] = lm
		elif mi.mesh != null:
			for s in range(mi.mesh.get_surface_count()):
				var mat := mi.get_active_material(s)
				if mat is StandardMaterial3D and not seen.has(mat):
					seen[mat] = true
					var std := mat as StandardMaterial3D
					if "AH64_Interior" in std.resource_name:
						std.transparency = BaseMaterial3D.TRANSPARENCY_DISABLED
						std.cull_mode = BaseMaterial3D.CULL_BACK
					elif "AH64_Panels" in std.resource_name:
						std.emission_enabled = true
						std.emission_operator = BaseMaterial3D.EMISSION_OP_MULTIPLY
						std.emission = Color("3ee07a")
						std.emission_energy_multiplier = 0.0
						_blender_panel_mats.append(std)
	for ch in n.get_children():
		_walk_materials(ch, ext_glass_mat, gauge_glass_mat, comb_mat, seen)


func _bind_controls() -> void:
	var sw_cids := ["msvc", "mpL", "mfcL", "mfcR", "batt", "mgenL", "mgenR", "mbeacon", "nav", "ldg", "dome", "mhyd"]
	for cid in sw_cids:
		var nd := _find_node(ck_root, "AH64_Sw_%s" % cid)
		if nd != null:
			var g := _find_node(ck_root, "AH64_Guard_%s" % cid)
			sw_nodes[cid] = {
				node = nd,
				base_rot = nd.rotation,
				guard = g,
				guard_base = g.rotation if g != null else Vector3.ZERO,
			}

	for bid in ["mapuS", "mapuX", "mstart", "mabort"]:
		var bn := _find_node(ck_root, "AH64_Btn_%s" % bid)
		if bn != null:
			btn_nodes[bid] = {node = bn, base_pos = bn.position}

	knob_sel = _find_node(ck_root, "AH64_StartSelKnob")
	if knob_sel != null:
		knob_sel_base = knob_sel.rotation

	for tag in ["L", "R"]:
		var cl := _find_node(ck_root, "AH64_CondLever_%s" % tag)
		if cl != null:
			cond_levers.append({node = cl, base_rot = cl.rotation})

	rbrake_node = _find_node(ck_root, "AH64_RotorBrakeLever")
	if rbrake_node != null:
		rbrake_base = rbrake_node.rotation
	pbrake_node = _find_node(ck_root, "AH64_ParkBrakeLever")
	if pbrake_node != null:
		pbrake_base = pbrake_node.rotation

	cyc_pivot = _find_node(ck_root, "AH64_CyclicPivot")
	if cyc_pivot != null:
		cyc_base = cyc_pivot.rotation
	col_pivot = _find_node(ck_root, "AH64_CollectivePivot")
	if col_pivot != null:
		col_base = col_pivot.rotation
	twist_pivot = _find_node(ck_root, "AH64_TwistGripPivot")
	if twist_pivot != null:
		twist_base = twist_pivot.rotation
	ped_l = _find_node(ck_root, "AH64_Pedal_L")
	if ped_l != null:
		ped_l_base = ped_l.position
	ped_r = _find_node(ck_root, "AH64_Pedal_R")
	if ped_r != null:
		ped_r_base = ped_r.position


func _build_panel_vp(heli: HeliBase, key: String, anchor: Node3D, w_m: float, h_m: float, drawer: Control, mfd_rects: Array) -> void:
	if anchor == null:
		return
	var vp := SubViewport.new()
	vp.name = "AH64_VP_%s" % key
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
	mi.name = "AH64_PanelQuad_%s" % key
	mi.mesh = qm
	mi.material_override = sm
	mi.position = Vector3(0.0, 0.0, -0.0020)
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	anchor.add_child(mi)

	_panel_vps[key] = {vp = vp, drawer = drawer, mat = sm, last_hash = "", last_t = -10.0}


func _register_hitboxes(heli: HeliBase, anc_f: Node3D, anc_l: Node3D, anc_r: Node3D, anc_o: Node3D) -> void:
	if anc_f != null:
		heli.hit("mMfdL", Vector3(0.168, 0.168, 0.040), -0.200, -0.030, 0.012, anc_f)
		heli.hit("mMfdR", Vector3(0.168, 0.168, 0.040),  0.200, -0.030, 0.012, anc_f)
		heli.hit("mAnn",  Vector3(0.140, 0.048, 0.032), -0.205,  0.114, 0.012, anc_f)
		heli.hit("ai",    Vector3(0.078, 0.078, 0.036),  0.000,  0.020, 0.012, anc_f)
		heli.hit("asi",   Vector3(0.068, 0.068, 0.036), -0.050, -0.068, 0.012, anc_f)
		heli.hit("alt",   Vector3(0.068, 0.068, 0.036),  0.050, -0.068, 0.012, anc_f)

	if anc_l != null:
		var ll := AH64PanelsCls.left_layout()
		for sw in ll.switches:
			heli.hit(str(sw.id), Vector3(0.042, 0.050, 0.048), float(sw.x), float(sw.y), 0.018, anc_l)
		for b in ll.buttons:
			heli.hit(str(b.id), Vector3(0.040, 0.040, 0.036), float(b.x), float(b.y), 0.014, anc_l)
		heli.hit("msel", Vector3(0.044, 0.044, 0.038), float(ll.sel.x), float(ll.sel.y), 0.016, anc_l)
		for cd in ll.conds:
			heli.hit(str(cd.id), Vector3(0.044, 0.120, 0.076), float(cd.x), float(cd.y), 0.048, anc_l)

	if anc_r != null:
		var rl := AH64PanelsCls.right_layout()
		heli.hit("mpbrake", Vector3(0.056, 0.046, 0.052), float(rl.pbrake.x), float(rl.pbrake.y), 0.036, anc_r)
		for sw in rl.switches:
			heli.hit(str(sw.id), Vector3(0.042, 0.046, 0.046), float(sw.x), float(sw.y), 0.018, anc_r)

	if anc_o != null:
		var ol := AH64PanelsCls.oh_layout()
		heli.hit("mhyd",   Vector3(0.048, 0.056, 0.050), float(ol.mhyd.x),   float(ol.mhyd.y),   0.020, anc_o)
		heli.hit("rbrake", Vector3(0.050, 0.072, 0.076), float(ol.rbrake.x), float(ol.rbrake.y), 0.042, anc_o)

	if ck_root != null:
		heli.hit("cyc",   Vector3(0.110, 0.340, 0.110),  0.000, -0.200, -0.280, ck_root)
		heli.hit("coll",  Vector3(0.060, 0.080, 0.240), -0.225, -0.320, -0.170, ck_root)
		heli.hit("twist", Vector3(0.068, 0.068, 0.120), -0.225, -0.190, -0.400, ck_root)
		heli.hit("ped",   Vector3(0.380, 0.140, 0.100),  0.000, -0.400, -0.640, ck_root)


func _setup_lighting(heli: HeliBase) -> void:
	if ck_root == null:
		return
	for old_l in [heli.dome_light, heli.ck_panel_light, heli.ck_fill_light]:
		if old_l != null and is_instance_valid(old_l):
			if old_l.get_parent() != null:
				old_l.get_parent().remove_child(old_l)
			old_l.free()

	_dome_light = OmniLight3D.new()
	_dome_light.name = "AH64_DomeLight"
	_dome_light.position = Vector3(0.0, 0.68, -0.10)
	_dome_light.omni_range = 2.6
	_dome_light.omni_attenuation = 1.25
	_dome_light.shadow_enabled = false
	_dome_light.light_energy = 0.0
	_dome_light.light_color = Color("3ee07a")
	ck_root.add_child(_dome_light)

	_panel_light = OmniLight3D.new()
	_panel_light.name = "AH64_PanelNvgLight"
	_panel_light.position = Vector3(0.0, 0.34, -0.44)
	_panel_light.omni_range = 1.8
	_panel_light.omni_attenuation = 1.35
	_panel_light.shadow_enabled = false
	_panel_light.light_energy = 0.0
	_panel_light.light_color = Color("3ee07a")
	ck_root.add_child(_panel_light)

	_fill_light = OmniLight3D.new()
	_fill_light.name = "AH64_ConsoleFillLight"
	_fill_light.position = Vector3(0.0, 0.10, -0.18)
	_fill_light.omni_range = 2.2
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
		"mpL":     bool(S.get("pL", false)) and bool(S.get("pR", false)),
		"mfcL":    bool(fcock[0]) if fcock.size() > 0 else false,
		"mfcR":    bool(fcock[1]) if fcock.size() > 1 else false,
		"batt":    bool(S.get("batt", false)),
		"mgenL":   bool(S.get("genL", false)),
		"mgenR":   bool(S.get("genR", false)),
		"mbeacon": bool(S.get("beacon", false)),
		"nav":     bool(S.get("nav", false)),
		"ldg":     bool(S.get("ldg", false)),
		"dome":    bool(S.get("dome", false)),
		"mhyd":    bool(S.get("hyd", false)),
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
		knob_sel.rotation.z = lerpf(knob_sel.rotation.z, knob_sel_base.z + (-0.52 if sel_idx == 0 else 0.52), k)

	# 3. Dual T700 Power Levers (0=OFF, 1=IDLE, 2=FLY), Rotor Brake & Park Brake
	var cond: Array = S.get("cond", [0, 0])
	for i in range(mini(2, cond_levers.size())):
		var cd: Dictionary = cond_levers[i]
		var cl: Node3D = cd.node
		var b_rot: Vector3 = cd.base_rot
		var pos_i := int(cond[i]) if i < cond.size() else 0
		var targ := 0.42 if pos_i == 0 else (0.02 if pos_i == 1 else -0.44)
		cl.rotation.x = lerpf(cl.rotation.x, b_rot.x + targ, k)

	if rbrake_node != null:
		rbrake_node.rotation.x = lerpf(rbrake_node.rotation.x, rbrake_base.x + (-0.52 if bool(S.get("rbrake", false)) else 0.12), k)
	if pbrake_node != null:
		pbrake_node.rotation.x = lerpf(pbrake_node.rotation.x, pbrake_base.x + (-0.45 if bool(S.get("pbrake", false)) else 0.10), k)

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

	# 5. NVG Emerald-Green Night Lighting & Strict Cold-and-Dark Invariant
	var batt := bool(S.get("batt", false))
	var pwr := el or batt
	var night := bool(S.get("dome", false)) and pwr
	var nvg_col := Color("3ee07a")
	var day_col := Color(0.95, 0.97, 1.0)

	if _dome_light != null:
		_dome_light.light_color = nvg_col if night else day_col
		_dome_light.light_energy = 0.62 if night else 0.0
	if _panel_light != null:
		_panel_light.light_color = nvg_col if night else day_col
		_panel_light.light_energy = 0.44 if night else (0.14 if pwr else 0.0)
	if _fill_light != null:
		_fill_light.light_color = nvg_col if night else day_col
		_fill_light.light_energy = (0.035 if night else 0.22) if pwr else 0.0

	var night_e := 0.64 if night else 0.0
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

	var leg_e := 0.36 if night else 0.0
	for bm in _blender_panel_mats:
		(bm as StandardMaterial3D).emission = nvg_col
		(bm as StandardMaterial3D).emission_energy_multiplier = leg_e

	if reticle_mat != null:
		reticle_mat.emission_energy_multiplier = (0.55 if night else 0.90) if el else 0.0
		var ret_col := Color(0.24, 0.88, 0.48, 0.86 if el else 0.0)
		reticle_mat.albedo_color = ret_col
	_set_lamp("AH64_Lamp_Nvg_L", night, nvg_col, 0.14)
	_set_lamp("AH64_Lamp_Nvg_R", night, nvg_col, 0.14)
	_set_lamp("AH64_DomeLens", night, nvg_col, 0.65)

	# 6. Dirty-key SubViewport updates (UPDATE_ONCE)
	_update_panel_if_dirty("front", _hash_front(sim), 0.042)
	_update_panel_if_dirty("left", _hash_left(sim), 0.10)
	_update_panel_if_dirty("right", _hash_right(sim), 0.10)
	_update_panel_if_dirty("oh", _hash_oh(sim), 0.15)


static func _make_reticle_texture() -> ImageTexture:
	var sz := 128
	var img := Image.create(sz, sz, false, Image.FORMAT_RGBA8)
	img.fill(Color(0.0, 0.0, 0.0, 0.0))
	var col := Color(0.24, 0.92, 0.50, 0.92)
	var cx := sz * 0.5
	var cy := sz * 0.5
	for y in range(sz):
		for x in range(sz):
			var dx := float(x) + 0.5 - cx
			var dy := float(y) + 0.5 - cy
			var r := sqrt(dx * dx + dy * dy)
			var adx := absf(dx)
			var ady := absf(dy)
			var draw_px := false
			# Outer dashed circle + center boresight cross + waterline wings
			if absf(r - 36.0) < 1.3 and (adx > 8.0 and ady > 8.0):
				draw_px = true
			if (ady < 1.2 and adx >= 6.0 and adx <= 24.0) or (adx < 1.2 and dy >= 6.0 and dy <= 22.0) or (adx < 1.2 and dy <= -6.0 and dy >= -18.0):
				draw_px = true
			if r < 2.2:
				draw_px = true
			# Heading tape tick box at top
			if dy >= -50.0 and dy <= -48.0 and adx <= 26.0:
				draw_px = true
			if adx >= 25.0 and adx <= 27.0 and dy >= -50.0 and dy <= -44.0:
				draw_px = true
			if draw_px:
				img.set_pixel(x, y, col)
	return ImageTexture.create_from_image(img)


func _set_lamp(nm: String, on: bool, col: Color, energy: float) -> void:
	if not lamp_mats.has(nm):
		return
	var lm: StandardMaterial3D = lamp_mats[nm]
	lm.emission = col
	lm.emission_energy_multiplier = energy if on else 0.0
	lm.albedo_color = col.darkened(0.25) if on else Color("142419")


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
		"left":  _hash_left(sim),
		"right": _hash_right(sim),
		"oh":    _hash_oh(sim),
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
	var ng_sum := (float(eng[0].get("ng", 0.0)) if eng.size() > 0 else 0.0) + (float(eng[1].get("ng", 0.0)) if eng.size() > 1 else 0.0)
	var egt_sum := (float(eng[0].get("egt", 0.0)) if eng.size() > 0 else 0.0) + (float(eng[1].get("egt", 0.0)) if eng.size() > 1 else 0.0)
	var apu: Dictionary = S.get("apu", {})
	var fcock: Array = S.get("fcock", [false, false])
	var disc := "%d:%d:%d%d%d%d%d%d%d%d%d%d" % [
		int(S.get("mfd_l_page", 0)),
		int(S.get("mfd_r_page", 1)),
		1 if bool(S.get("elec", false)) else 0,
		1 if bool(S.get("batt", false)) else 0,
		1 if bool(S.get("dome", false)) else 0,
		1 if bool(S.get("hyd", false)) else 0,
		1 if bool(S.get("rbrake", false)) else 0,
		1 if bool(S.get("pbrake", false)) else 0,
		1 if bool(S.get("low", false)) else 0,
		1 if bool(apu.get("on", false)) else 0,
		1 if bool(fcock[0]) else 0,
		1 if bool(fcock[1]) else 0,
	]
	return "%s|%d|%d|%d|%d|%d|%d|%d|%d|%d|%d|%d" % [
		disc,
		roundi(sim.v.length() * 10.0),
		roundi(sim.p.y * 2.0),
		roundi(sim.agl * 3.0),
		roundi(eu.z * 50.0),
		roundi(eu.x * 50.0),
		roundi(eu.y * 40.0),
		roundi(sim.Om * 2.0),
		roundi(ng_sum * 10.0),
		roundi(egt_sum * 0.5),
		roundi(float(S.get("hydP", 0.0))),
		roundi(float(sim.C.coll) * 50.0),
	]


func _hash_left(sim: Sim) -> String:
	var S: Dictionary = sim.S
	var apu: Dictionary = S.get("apu", {})
	var fcock: Array = S.get("fcock", [false, false])
	var cond: Array = S.get("cond", [0, 0])
	return "%d|%d|%d|%d|%d|%d|%d|%d" % [
		1 if bool(S.get("elec", false)) else 0,
		roundi(float(apu.get("n", 0.0)) * 2.0),
		roundi(float(S.get("fuel", 0.0))),
		1 if bool(S.get("svc", false)) else 0,
		1 if bool(S.get("pL", false)) else 0,
		(1 if bool(fcock[0]) else 0) + (2 if bool(fcock[1]) else 0),
		int(S.get("sel", 0)),
		int(cond[0]) + 4 * (int(cond[1]) if cond.size() > 1 else 0),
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
		1 if bool(S.get("pbrake", false)) else 0,
	]


func _hash_oh(sim: Sim) -> String:
	var S: Dictionary = sim.S
	return "%d|%d|%d" % [
		1 if bool(S.get("hyd", false)) else 0,
		1 if bool(S.get("rbrake", false)) else 0,
		1 if bool(S.get("dome", false)) else 0,
	]
