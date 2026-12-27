class_name Bell407Cockpit extends RefCounted
## Dedicated Bell 407GXi Garmin G1000H NXi 3D interactive cockpit driver.
## Binds Blender-built B407_PilotCockpit, installs 2 UPDATE_ONCE SubViewports
## (front_vp + ped_vp) with west_glass_panel.gdshader, overrides window/gauge glass,
## animates 3D switches/guard/levers/flight controls, and drives calibrated warm-amber night lighting.

const PANEL_SHADER := preload("res://shaders/cockpit/west_glass_panel.gdshader")
const Bell407PanelsCls := preload("res://scripts/bell407_panels.gd")
const PS := Bell407PanelsCls.DEFAULT_PS

var ck_root: Node3D = null

var sw_nodes: Dictionary = {}       # cid -> {node: Node3D, base_rot: Vector3, guard: Node3D?, guard_base: Vector3}
var cond_lever: Node3D = null
var cond_base := Vector3.ZERO
var rbrake_node: Node3D = null
var rbrake_base := Vector3.ZERO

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
var _other_emissive_mats: Array = [] # [{mat: StandardMaterial3D, base_energy: float}]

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
	ck_root = _find_node(root, "B407_PilotCockpit")
	if ck_root == null:
		push_warning("[Bell407Cockpit] B407_PilotCockpit missing in bell407.glb")
		return

	HeliBase._ensure_cockpit_assets()
	_override_blender_glass_and_collect_panels(heli, root)
	_bind_controls()

	var anc_f := _find_node(ck_root, "B407_PanelAnchor_Front")
	var anc_p := _find_node(ck_root, "B407_PanelAnchor_Pedestal")

	var sim_ref = heli.sim
	_build_panel_vp(
		heli, "front", anc_f, Bell407PanelsCls.FRONT_W, Bell407PanelsCls.FRONT_H,
		Bell407PanelsCls.Bell407FrontPanel.new(sim_ref, PS),
		[
			Vector4(0.05789, 0.20556, 0.37632, 0.71667), # Left GDU 1050H
			Vector4(0.62368, 0.20556, 0.94211, 0.71667), # Right GDU 1050H
			Vector4(0.45132, 0.19444, 0.54868, 0.37222), # Center ESI-500
			Vector4.ZERO,
		],
	)
	_build_panel_vp(
		heli, "ped", anc_p, Bell407PanelsCls.PED_W, Bell407PanelsCls.PED_H,
		Bell407PanelsCls.Bell407PedestalPanel.new(sim_ref, PS),
		[
			Vector4(0.15238, 0.09318, 0.84762, 0.30682), # GTC 570H
			Vector4(0.12857, 0.37500, 0.87143, 0.47955), # GMA 350H
			Vector4(0.12857, 0.52955, 0.87143, 0.63409), # GTX 345R
			Vector4.ZERO,
		],
	)

	_register_hitboxes(heli, anc_f, anc_p)
	_setup_lighting(heli)


func _override_blender_glass_and_collect_panels(heli: HeliBase, root: Node) -> void:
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
	visor_mat.albedo_color = Color(0.08, 0.10, 0.12, 0.48)
	visor_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	visor_mat.roughness = 0.06
	visor_mat.cull_mode = BaseMaterial3D.CULL_DISABLED

	var skip_nodes := {}
	if heli != null:
		for nl in heli.navL:
			if nl != null:
				skip_nodes[(nl as Object).get_instance_id()] = true
		for sl in heli.strobeL:
			if sl != null:
				skip_nodes[(sl as Object).get_instance_id()] = true
	var skip_mat: Material = heli.ldg_lens if heli != null else null

	var seen_mats := {}
	_walk_materials(root, ext_glass_mat, gauge_glass_mat, visor_mat, seen_mats, skip_nodes, skip_mat)


func _walk_materials(n: Node, ext_glass_mat: Material, gauge_glass_mat: Material, visor_mat: Material, seen: Dictionary, skip_nodes: Dictionary, skip_mat: Material) -> void:
	if n is MeshInstance3D:
		var mi := n as MeshInstance3D
		if skip_nodes.has(mi.get_instance_id()):
			return
		var nm := mi.name
		if nm.begins_with("B407_CanopyGlass") or nm.begins_with("B407_WindowGlass"):
			mi.material_override = ext_glass_mat
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		elif nm.begins_with("B407_GaugeGlass"):
			mi.material_override = gauge_glass_mat
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		elif nm.begins_with("B407_SunVisor"):
			mi.material_override = visor_mat
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		elif nm in ["B407_Lamp_Warn", "B407_Lamp_Caut", "B407_Lamp_Panel_L", "B407_Lamp_Panel_R", "B407_DomeLens"]:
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
				if mat is StandardMaterial3D and mat != skip_mat and not seen.has(mat):
					seen[mat] = true
					var std := mat as StandardMaterial3D
					if "B407_Interior" in std.resource_name:
						std.transparency = BaseMaterial3D.TRANSPARENCY_DISABLED
						std.cull_mode = BaseMaterial3D.CULL_BACK
					elif "B407_CockpitPanels" in std.resource_name:
						std.emission_enabled = true
						std.emission_operator = BaseMaterial3D.EMISSION_OP_MULTIPLY
						std.emission = Color("ffae60")
						std.emission_energy_multiplier = 0.0
						_blender_panel_mats.append(std)
					elif "B407_BtnGreen" in std.resource_name:
						std.emission_enabled = true
						std.emission = Color("3ee07a")
						std.emission_energy_multiplier = 0.0
						_btn_green_mat = std
					elif std.emission_enabled:
						var base_e := std.emission_energy_multiplier
						std.emission_energy_multiplier = 0.0
						_other_emissive_mats.append({mat = std, base_energy = base_e})
	for ch in n.get_children():
		_walk_materials(ch, ext_glass_mat, gauge_glass_mat, visor_mat, seen, skip_nodes, skip_mat)


func _bind_controls() -> void:
	var sw_cids := ["batt", "mgenL", "mhyd", "mbeacon", "nav", "ldg", "dome", "msvc", "mfcL", "mstart"]
	for cid in sw_cids:
		var nd := _find_node(ck_root, "B407_Sw_%s" % cid)
		if nd != null:
			var g := _find_node(ck_root, "B407_Guard_%s" % cid)
			sw_nodes[cid] = {
				node = nd,
				base_rot = nd.rotation,
				guard = g,
				guard_base = g.rotation if g != null else Vector3.ZERO,
			}

	cond_lever = _find_node(ck_root, "B407_CondLever")
	if cond_lever != null:
		cond_base = cond_lever.rotation
	rbrake_node = _find_node(ck_root, "B407_RotorBrakeLever")
	if rbrake_node != null:
		rbrake_base = rbrake_node.rotation

	cyc_pivot = _find_node(ck_root, "B407_CyclicPivot")
	if cyc_pivot != null:
		cyc_base = cyc_pivot.rotation
	col_pivot = _find_node(ck_root, "B407_CollectivePivot")
	if col_pivot != null:
		col_base = col_pivot.rotation
	twist_pivot = _find_node(ck_root, "B407_TwistGripPivot")
	if twist_pivot != null:
		twist_base = twist_pivot.rotation
	ped_l = _find_node(ck_root, "B407_Pedal_L")
	if ped_l != null:
		ped_l_base = ped_l.position
	ped_r = _find_node(ck_root, "B407_Pedal_R")
	if ped_r != null:
		ped_r_base = ped_r.position


func _build_panel_vp(heli: HeliBase, key: String, anchor: Node3D, w_m: float, h_m: float, drawer: Control, mfd_rects: Array) -> void:
	if anchor == null:
		return
	var vp := SubViewport.new()
	vp.name = "B407_VP_%s" % key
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
	mi.name = "B407_PanelQuad_%s" % key
	mi.mesh = qm
	mi.material_override = sm
	mi.position = Vector3(0.0, 0.0, -0.0020)
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	anchor.add_child(mi)

	_panel_vps[key] = {vp = vp, drawer = drawer, mat = sm, last_hash = "", last_t = -10.0}


func _register_hitboxes(heli: HeliBase, anc_f: Node3D, anc_p: Node3D) -> void:
	if anc_f != null:
		var fl := Bell407PanelsCls.front_layout()
		# Dual GDU 1050H + ESI-500 + Standby ASI/ALT + Annunciator Strip
		heli.hit("mMfdL", Vector3(0.242, 0.184, 0.044), -0.215, 0.014, 0.014, anc_f)
		heli.hit("mMfdR", Vector3(0.242, 0.184, 0.044),  0.215, 0.014, 0.014, anc_f)
		heli.hit("ai",    Vector3(0.076, 0.068, 0.040),  0.000, 0.078, 0.014, anc_f)
		heli.hit("asi",   Vector3(0.056, 0.056, 0.036), -0.038,-0.020, 0.012, anc_f)
		heli.hit("alt",   Vector3(0.056, 0.056, 0.036),  0.038,-0.020, 0.012, anc_f)
		heli.hit("mAnn",  Vector3(0.660, 0.030, 0.032),  0.000, 0.152, 0.012, anc_f)
		heli.hit("rbrake", Vector3(0.048, 0.056, 0.064), float(fl.rbrake.x), float(fl.rbrake.y), 0.026, anc_f)
		for sw in fl.switches:
			heli.hit(str(sw.id), Vector3(0.044, 0.052, 0.046), float(sw.x), float(sw.y), 0.018, anc_f)

	if anc_p != null:
		var pl := Bell407PanelsCls.ped_layout()
		for sw in pl.switches:
			heli.hit(str(sw.id), Vector3(0.038, 0.052, 0.052), float(sw.x), float(sw.y), 0.020, anc_p)
		heli.hit("mcondL", Vector3(0.042, 0.064, 0.068), float(pl.cond.x), float(pl.cond.y), 0.028, anc_p)

	if ck_root != null:
		heli.hit("cyc",   Vector3(0.110, 0.360, 0.110), 0.300, -0.320, -0.240, ck_root)
		heli.hit("coll",  Vector3(0.048, 0.048, 0.320), 0.135, -0.440, -0.180, ck_root)
		heli.hit("twist", Vector3(0.052, 0.052, 0.110), 0.135, -0.440, -0.420, ck_root)
		heli.hit("ped",   Vector3(0.280, 0.140, 0.090), 0.300, -0.440, -0.640, ck_root)


func _setup_lighting(heli: HeliBase) -> void:
	if ck_root == null:
		return
	for old_l in [heli.dome_light, heli.ck_panel_light, heli.ck_fill_light]:
		if old_l != null and is_instance_valid(old_l):
			if old_l.get_parent() != null:
				old_l.get_parent().remove_child(old_l)
			old_l.free()

	_dome_light = OmniLight3D.new()
	_dome_light.name = "B407_DomeLight"
	_dome_light.position = Vector3(0.0, 0.72, 0.08)
	_dome_light.omni_range = 2.8
	_dome_light.omni_attenuation = 1.25
	_dome_light.shadow_enabled = false
	_dome_light.light_energy = 0.0
	_dome_light.light_color = Color("ffae60")
	ck_root.add_child(_dome_light)

	_panel_light = OmniLight3D.new()
	_panel_light.name = "B407_PanelLight"
	_panel_light.position = Vector3(0.0, 0.38, -0.52)
	_panel_light.omni_range = 1.8
	_panel_light.omni_attenuation = 1.35
	_panel_light.shadow_enabled = false
	_panel_light.light_energy = 0.0
	_panel_light.light_color = Color("ffae60")
	ck_root.add_child(_panel_light)

	_fill_light = OmniLight3D.new()
	_fill_light.name = "B407_FillLight"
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

	# 1. Switch toggles & red guard
	var fcock: Array = S.get("fcock", [false])
	var eng: Array = S.get("eng", [{}])
	var eng0: Dictionary = eng[0] if eng.size() > 0 else {}
	var sw_states := {
		"batt":    bool(S.get("batt", false)),
		"mgenL":   bool(S.get("genL", false)),
		"mhyd":    bool(S.get("hyd", false)),
		"mbeacon": bool(S.get("beacon", false)),
		"nav":     bool(S.get("nav", false)),
		"ldg":     bool(S.get("ldg", false)),
		"dome":    bool(S.get("dome", false)),
		"msvc":    bool(S.get("svc", false)),
		"mfcL":    bool(fcock[0]),
		"mstart":  bool(eng0.get("start", false)) or bool(eng0.get("running", false)),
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

	# 2. Condition lever (0=STOP, 1=IDLE, 2=AUTO) & Rotor Brake lever
	if cond_lever != null:
		var cond: Array = S.get("cond", [0])
		var pos_i := int(cond[0]) if cond.size() > 0 else 0
		var targ := 0.44 if pos_i == 0 else (0.0 if pos_i == 1 else -0.44)
		cond_lever.rotation.x = lerpf(cond_lever.rotation.x, cond_base.x + targ, k)

	if rbrake_node != null:
		rbrake_node.rotation.x = lerpf(rbrake_node.rotation.x, rbrake_base.x + (-0.50 if bool(S.get("rbrake", false)) else 0.14), k)

	# 3. Flight Controls (Cyclic, Collective, Twist Grip, Pedals)
	if cyc_pivot != null:
		cyc_pivot.rotation.x = cyc_base.x + float(sim.C.cy) * 0.22
		cyc_pivot.rotation.z = cyc_base.z - float(sim.C.cx) * 0.22
	if col_pivot != null:
		col_pivot.rotation.x = col_base.x + (float(sim.C.coll) - 0.35) * 0.34
	if twist_pivot != null:
		twist_pivot.rotation.z = twist_base.z - float(S.get("twist", 0.0)) * 0.55
	if ped_l != null:
		ped_l.position.z = ped_l_base.z - float(sim.C.ped) * 0.045
	if ped_r != null:
		ped_r.position.z = ped_r_base.z + float(sim.C.ped) * 0.045

	# 4. Warm Amber Incandescent Night Lighting & Strict Cold-and-Dark Invariant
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

	for em_info in _other_emissive_mats:
		var em_mat: StandardMaterial3D = em_info.mat
		em_mat.emission_energy_multiplier = float(em_info.base_energy) if el else 0.0

	_set_lamp("B407_Lamp_Warn", el and bool(S.get("low", false)), Color("ff3b2f"), 1.3)
	_set_lamp("B407_Lamp_Caut", el and bool(S.get("rbrake", false)), amber_col, 1.1)
	_set_lamp("B407_Lamp_Panel_L", night, amber_col, 0.9)
	_set_lamp("B407_Lamp_Panel_R", night, amber_col, 0.9)
	_set_lamp("B407_DomeLens", night, amber_col, 1.1)

	# 5. Dirty-key SubViewport updates (UPDATE_ONCE)
	_update_panel_if_dirty("front", _hash_front(sim), 0.042)
	_update_panel_if_dirty("ped", _hash_ped(sim), 0.10)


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
	var eng: Array = S.get("eng", [{}])
	var ng := float(eng[0].get("ng", 0.0)) if eng.size() > 0 else 0.0
	var egt := float(eng[0].get("egt", 0.0)) if eng.size() > 0 else 0.0
	var fcock: Array = S.get("fcock", [false])
	var disc := "%d:%d:%d%d%d%d%d%d%d%d" % [
		int(S.get("mfd_l_page", 0)),
		int(S.get("mfd_r_page", 1)),
		1 if bool(S.get("elec", false)) else 0,
		1 if bool(S.get("batt", false)) else 0,
		1 if bool(S.get("dome", false)) else 0,
		1 if bool(S.get("sas", false)) else 0,
		1 if bool(S.get("hyd", false)) else 0,
		1 if bool(S.get("rbrake", false)) else 0,
		1 if bool(fcock[0]) else 0,
		1 if bool(S.get("low", false)) else 0,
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
		roundi(ng * 10.0),
		roundi(egt * 0.5),
		roundi(float(S.get("hydP", 0.0))),
		roundi(float(sim.C.coll) * 50.0),
	]


func _hash_ped(sim: Sim) -> String:
	var S: Dictionary = sim.S
	var fcock: Array = S.get("fcock", [false])
	var cond: Array = S.get("cond", [0])
	var eng: Array = S.get("eng", [{}])
	var eng0: Dictionary = eng[0] if eng.size() > 0 else {}
	return "%d|%d|%d|%d|%d|%d|%d|%d" % [
		1 if bool(S.get("elec", false)) else 0,
		1 if bool(S.get("batt", false)) else 0,
		1 if bool(S.get("svc", false)) else 0,
		1 if bool(fcock[0]) else 0,
		int(cond[0]) if cond.size() > 0 else 0,
		1 if bool(S.get("dome", false)) else 0,
		1 if bool(eng0.get("start", false)) else 0,
		1 if bool(eng0.get("running", false)) else 0,
	]
