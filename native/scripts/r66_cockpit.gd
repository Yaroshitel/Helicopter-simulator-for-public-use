class_name R66Cockpit
extends RefCounted

# Robinson R66 Turbine 3D Cockpit Driver
# Owns:
#   - 2 UPDATE_ONCE MSAA_2X SubViewports (front_vp + ped_vp) shaded via west_glass_panel.gdshader
#   - Window/canopy/gauge glass & InteriorHull culling/opacity re-overrides
#   - Warm amber/incandescent night lighting (<= 3 shadowless OmniLight3Ds) + strict cold-and-dark
#   - Live 3D hardware animation (T-bar cyclic, collective, twist grip, pedals, switches, guard, cond lever, rotor brake)
#   - Unobstructed Catalog hitboxes from cam_seat()

const Panels := preload("res://scripts/r66_panels.gd")

const AMBER_PANEL := Color("ffba6e")
const AMBER_TINT := Color("ffba6e")
const AMBER_FILL := Color("ffae60")
const AMBER_DOME := Color("ffbc72")

var front_vp: SubViewport
var ped_vp: SubViewport
var front_ctrl: Control
var ped_ctrl: Control
var front_mat: ShaderMaterial
var ped_mat: ShaderMaterial
var blender_panel_mat: StandardMaterial3D
var _blender_panel_mats: Array[StandardMaterial3D] = []
var dome_lens_mat: StandardMaterial3D

var _ck_root: Node3D
var _front_anchor: Node3D
var _ped_anchor: Node3D

var _cyc_piv: Node3D
var _coll_piv: Node3D
var _twist_piv: Node3D
var _ped_l: Node3D
var _ped_r: Node3D
var _cond_lever: Node3D
var _rbrake_t: Node3D
var _guard_mfc: Node3D
var _sw_nodes: Dictionary = {}

var _cyc_base_basis: Basis = Basis.IDENTITY
var _coll_base_basis: Basis = Basis.IDENTITY
var _twist_base_basis: Basis = Basis.IDENTITY
var _ped_l_base_pos: Vector3 = Vector3.ZERO
var _ped_r_base_pos: Vector3 = Vector3.ZERO
var _cond_base_basis: Basis = Basis.IDENTITY
var _rbrake_base_pos: Vector3 = Vector3.ZERO
var _guard_base_basis: Basis = Basis.IDENTITY
var _sw_base_pos: Dictionary = {}
var _sw_base_basis: Dictionary = {}

var _last_front_key: String = ""
var _last_ped_key: String = ""


static func build(heli: HeliBase) -> RefCounted:
	var ck = new()
	ck._init_cockpit(heli)
	return ck


func _find_node(root: Node, target_name: String) -> Node3D:
	if root == null:
		return null
	if root.name == target_name and root is Node3D:
		return root as Node3D
	for c in root.get_children():
		var found := _find_node(c, target_name)
		if found != null:
			return found
	return null


func _tune_r66_materials(root: Node) -> void:
	if root == null:
		return
	var glass_canopy_mat := StandardMaterial3D.new()
	glass_canopy_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	glass_canopy_mat.albedo_color = Color(0.18, 0.25, 0.30, 0.12)
	glass_canopy_mat.roughness = 0.03
	glass_canopy_mat.metallic = 0.12
	glass_canopy_mat.clearcoat_enabled = true
	glass_canopy_mat.clearcoat = 1.0
	glass_canopy_mat.clearcoat_roughness = 0.03
	glass_canopy_mat.cull_mode = BaseMaterial3D.CULL_BACK

	var glass_gauge_mat := StandardMaterial3D.new()
	glass_gauge_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	glass_gauge_mat.albedo_color = Color(0.80, 0.88, 0.90, 0.08)
	glass_gauge_mat.roughness = 0.02
	glass_gauge_mat.metallic = 0.10
	glass_gauge_mat.clearcoat_enabled = true
	glass_gauge_mat.clearcoat = 1.0
	glass_gauge_mat.clearcoat_roughness = 0.02
	glass_gauge_mat.cull_mode = BaseMaterial3D.CULL_BACK

	var seen_panel_mats := {}
	_walk_tune(root, glass_canopy_mat, glass_gauge_mat, seen_panel_mats)


func _walk_tune(n: Node, glass_canopy_mat: StandardMaterial3D, glass_gauge_mat: StandardMaterial3D, seen_panel_mats: Dictionary) -> void:
	if n is MeshInstance3D:
		var mi := n as MeshInstance3D
		var nm := mi.name.to_lower()
		if nm.contains("canopyglass") or nm.contains("windowglass"):
			mi.material_override = glass_canopy_mat
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		elif nm.contains("gaugeglass"):
			mi.material_override = glass_gauge_mat
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		elif nm.contains("interiorhull"):
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
			var m := _ensure_unique_mat(mi)
			if m != null:
				m.cull_mode = BaseMaterial3D.CULL_BACK
				m.transparency = BaseMaterial3D.TRANSPARENCY_DISABLED
				m.albedo_color.a = 1.0
		elif nm.contains("framejambs"):
			var m := _ensure_unique_mat(mi)
			if m != null:
				m.cull_mode = BaseMaterial3D.CULL_BACK
				m.transparency = BaseMaterial3D.TRANSPARENCY_DISABLED
		elif nm.contains("domelens"):
			var m := _ensure_unique_mat(mi)
			if m != null:
				dome_lens_mat = m
				dome_lens_mat.emission_enabled = true
				dome_lens_mat.emission = AMBER_DOME
				dome_lens_mat.emission_energy_multiplier = 0.0

		if mi.mesh != null:
			for s in range(mi.mesh.get_surface_count()):
				var mat := mi.get_active_material(s)
				if mat is StandardMaterial3D and mat.resource_name.contains("CockpitPanels") and not seen_panel_mats.has(mat):
					seen_panel_mats[mat] = true
					var sm := mat as StandardMaterial3D
					sm.emission_enabled = true
					sm.emission_operator = BaseMaterial3D.EMISSION_OP_MULTIPLY
					sm.emission = AMBER_TINT
					sm.emission_energy_multiplier = 0.0
					_blender_panel_mats.append(sm)
					if blender_panel_mat == null:
						blender_panel_mat = sm
	for c in n.get_children():
		_walk_tune(c, glass_canopy_mat, glass_gauge_mat, seen_panel_mats)


func _ensure_unique_mat(mi: MeshInstance3D) -> StandardMaterial3D:
	if mi.mesh == null or mi.mesh.get_surface_count() == 0:
		return null
	var src := mi.get_active_material(0)
	if src is StandardMaterial3D:
		var dup := (src as StandardMaterial3D).duplicate() as StandardMaterial3D
		mi.set_surface_override_material(0, dup)
		return dup
	return null


func _make_vp_panel(parent_anchor: Node3D, quad_size: Vector2, px_size: Vector2i, ctrl: Control, mfd_rects: Array[Vector4], shader: Shader, heli: HeliBase) -> Array:
	var vp := SubViewport.new()
	vp.size = px_size
	vp.transparent_bg = false
	vp.msaa_2d = Viewport.MSAA_2X
	vp.render_target_update_mode = SubViewport.UPDATE_ONCE
	vp.disable_3d = true
	ctrl.size = Vector2(px_size)
	ctrl.set_anchors_preset(Control.PRESET_FULL_RECT)
	vp.add_child(ctrl)
	parent_anchor.add_child(vp)

	var smat := ShaderMaterial.new()
	smat.shader = shader
	smat.set_shader_parameter("panel_tex", vp.get_texture())
	smat.set_shader_parameter("grain_tex", HeliBase._TEX_NOISE_CRK)
	smat.set_shader_parameter("grain_scale", Vector2(maxf(12.0, quad_size.x * 38.0), maxf(12.0, quad_size.y * 38.0)))
	smat.set_shader_parameter("emission_base", 0.0)
	smat.set_shader_parameter("backlight_energy", 0.0)
	smat.set_shader_parameter("backlight_tint", AMBER_PANEL)
	smat.set_shader_parameter("night_energy", 0.0)
	smat.set_shader_parameter("night_tint", AMBER_PANEL)
	smat.set_shader_parameter("mfd_rects", mfd_rects)
	smat.set_shader_parameter("mfd_brightness", 0.0)

	var qm := QuadMesh.new()
	qm.size = quad_size
	var mi := MeshInstance3D.new()
	mi.name = parent_anchor.name + "_GlassQuad"
	mi.mesh = qm
	mi.material_override = smat
	mi.position = Vector3(0.0, 0.0, -0.0020)
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent_anchor.add_child(mi)
	heli.panel_mats.append(smat)
	return [vp, smat]


func _init_cockpit(heli: HeliBase) -> void:
	HeliBase._ensure_cockpit_assets()
	var search_root: Node = heli.model if heli.model != null else heli
	_tune_r66_materials(search_root)
	if dome_lens_mat != null:
		heli.dome_lens_mat = dome_lens_mat

	_ck_root = _find_node(search_root, "R66_PilotCockpit")
	_front_anchor = _find_node(search_root, "R66_PanelAnchor_Front")
	_ped_anchor = _find_node(search_root, "R66_PanelAnchor_Pedestal")

	_cyc_piv = _find_node(search_root, "R66_CyclicPivot")
	_coll_piv = _find_node(search_root, "R66_CollectivePivot")
	_twist_piv = _find_node(search_root, "R66_TwistGripPivot")
	_ped_l = _find_node(search_root, "R66_Pedal_L")
	_ped_r = _find_node(search_root, "R66_Pedal_R")
	_cond_lever = _find_node(search_root, "R66_CondLever_L")
	_rbrake_t = _find_node(search_root, "R66_RotorBrakeT")
	_guard_mfc = _find_node(search_root, "R66_Guard_mfcL")

	if _cyc_piv != null:
		_cyc_base_basis = _cyc_piv.transform.basis
	if _coll_piv != null:
		_coll_base_basis = _coll_piv.transform.basis
	if _twist_piv != null:
		_twist_base_basis = _twist_piv.transform.basis
	if _ped_l != null:
		_ped_l_base_pos = _ped_l.position
	if _ped_r != null:
		_ped_r_base_pos = _ped_r.position
	if _cond_lever != null:
		_cond_base_basis = _cond_lever.transform.basis
	if _rbrake_t != null:
		_rbrake_base_pos = _rbrake_t.position
	if _guard_mfc != null:
		_guard_base_basis = _guard_mfc.transform.basis

	for sw in Panels.SWITCHES:
		var cid: String = sw[0]
		var snode := _find_node(search_root, "R66_Sw_" + cid)
		if snode != null:
			_sw_nodes[cid] = snode
			_sw_base_pos[cid] = snode.position
			_sw_base_basis[cid] = snode.transform.basis

	var shader := load("res://shaders/cockpit/west_glass_panel.gdshader") as Shader
	var front_size := Vector2(Panels.FRONT_W, Panels.FRONT_H)
	var ped_size := Vector2(Panels.PED_W, Panels.PED_H)
	if _front_anchor != null and shader != null:
		front_ctrl = Panels.R66FrontPanel.new()
		var f_px := Vector2i(int(round(front_size.x * Panels.PS)), int(round(front_size.y * Panels.PS)))
		var res := _make_vp_panel(_front_anchor, front_size, f_px, front_ctrl, Panels.mfd_rects_front(), shader, heli)
		front_vp = res[0]
		front_mat = res[1]
		heli.panel_vp = front_vp
		heli.GA = Panels.standby_gauges()

	if _ped_anchor != null and shader != null:
		ped_ctrl = Panels.R66PedestalPanel.new()
		var p_px := Vector2i(int(round(ped_size.x * Panels.PS)), int(round(ped_size.y * Panels.PS)))
		var res := _make_vp_panel(_ped_anchor, ped_size, p_px, ped_ctrl, Panels.mfd_rects_pedestal(), shader, heli)
		ped_vp = res[0]
		ped_mat = res[1]

	_setup_lighting(heli)
	_register_hitboxes(heli)


func _setup_lighting(heli: HeliBase) -> void:
	for old_l in [heli.dome_light, heli.ck_panel_light, heli.ck_fill_light]:
		var ol := old_l as OmniLight3D
		if ol != null and is_instance_valid(ol):
			var p: Node = ol.get_parent()
			if p != null:
				p.remove_child(ol)
			ol.free()
	heli.dome_light = null
	heli.ck_panel_light = null
	heli.ck_fill_light = null

	var host: Node3D = _ck_root if _ck_root != null else heli
	var lp := OmniLight3D.new()
	lp.name = "R66_PanelLight"
	lp.shadow_enabled = false
	lp.light_color = AMBER_PANEL
	lp.omni_range = 0.85
	lp.omni_attenuation = 1.5
	lp.light_energy = 0.0
	lp.visible = false
	lp.position = Vector3(0.0, 0.24, -0.44)
	host.add_child(lp)
	heli.ck_panel_light = lp

	var lf := OmniLight3D.new()
	lf.name = "R66_FillLight"
	lf.shadow_enabled = false
	lf.light_color = AMBER_FILL
	lf.omni_range = 1.45
	lf.omni_attenuation = 1.6
	lf.light_energy = 0.0
	lf.visible = false
	lf.position = Vector3(0.0, 0.14, -0.18)
	host.add_child(lf)
	heli.ck_fill_light = lf

	var ld := OmniLight3D.new()
	ld.name = "R66_DomeLight"
	ld.shadow_enabled = false
	ld.light_color = AMBER_DOME
	ld.omni_range = 2.40
	ld.omni_attenuation = 1.3
	ld.light_energy = 0.0
	ld.visible = false
	ld.position = Vector3(0.0, 0.72, -0.22)
	host.add_child(ld)
	heli.dome_light = ld


func _register_hitboxes(heli: HeliBase) -> void:
	if _front_anchor != null:
		heli.hit("mAnn", Vector3(Panels.ANN_SIZE.x, Panels.ANN_SIZE.y, 0.018), Panels.ANN_POS.x, Panels.ANN_POS.y, 0.008, _front_anchor)
		heli.hit("mMfdL", Vector3(Panels.MFD_SIZE.x, Panels.MFD_SIZE.y, 0.020), Panels.MFD_POS.x, Panels.MFD_POS.y, 0.008, _front_anchor)
		for d in Panels.DIALS:
			var r_hit: float = float(d[3]) * 1.92
			heli.hit(d[0], Vector3(r_hit, r_hit, 0.018), d[1], d[2], 0.008, _front_anchor)
		for sw in Panels.SWITCHES:
			var cid: String = sw[0]
			var hz: float = 0.028 if cid == "mfcL" else 0.024
			var h_sz := Vector3(0.044, 0.046, hz)
			heli.hit(cid, h_sz, sw[1], -0.132, 0.016, _front_anchor)

	if _ped_anchor != null:
		heli.hit("mcondL", Vector3(0.056, 0.068, 0.046), -0.048, -0.118, 0.022, _ped_anchor)
		heli.hit("rbrake", Vector3(0.058, 0.064, 0.056), 0.048, -0.118, 0.036, _ped_anchor)

	if _ck_root != null:
		heli.hit("cyc", Vector3(0.085, 0.220, 0.085), 0.00, 0.04, -0.26, _ck_root)
		if _coll_piv != null:
			heli.hit("coll", Vector3(0.056, 0.056, 0.240), 0.0, 0.0, -0.20, _coll_piv)
		else:
			heli.hit("coll", Vector3(0.056, 0.056, 0.240), 0.04, -0.10, -0.16, _ck_root)
		if _twist_piv != null:
			heli.hit("twist", Vector3(0.046, 0.046, 0.090), 0.0, 0.0, 0.02, _twist_piv)
		else:
			heli.hit("twist", Vector3(0.046, 0.046, 0.090), 0.04, -0.10, -0.38, _ck_root)
		heli.hit("ped", Vector3(0.320, 0.120, 0.085), 0.26, -0.18, -0.74, _ck_root)


func _is_night(heli: HeliBase, S: Dictionary) -> bool:
	if bool(S.get("night", false)):
		return true
	if heli.get("night_mode") != null and bool(heli.get("night_mode")):
		return true
	if heli.get("is_night") != null and bool(heli.get("is_night")):
		return true
	if heli.is_inside_tree():
		var tree := heli.get_tree()
		if tree != null and tree.root != null:
			var sun := tree.root.find_child("Sun", true, false)
			if sun is DirectionalLight3D and (sun as DirectionalLight3D).light_energy < 0.25:
				return true
	return false


func animate(heli: HeliBase, sim: Sim, _dt: float) -> void:
	if sim == null or sim.S == null:
		return
	var S: Dictionary = sim.S
	var C: Dictionary = sim.C
	var elec: bool = bool(S.get("elec", false)) or bool(S.get("batt", false))
	var night: bool = _is_night(heli, S)

	var cx_v: float = clampf(float(C.get("cx", 0.0)), -1.0, 1.0)
	var cy_v: float = clampf(float(C.get("cy", 0.0)), -1.0, 1.0)
	if _cyc_piv != null:
		_cyc_piv.transform.basis = _cyc_base_basis * Basis.from_euler(Vector3(cy_v * 0.22, 0.0, -cx_v * 0.22))

	var coll_v: float = clampf(float(C.get("coll", 0.0)), 0.0, 1.0)
	if _coll_piv != null:
		_coll_piv.transform.basis = _coll_base_basis * Basis.from_euler(Vector3(coll_v * 0.34, 0.0, 0.0))

	var thr: float = clampf(float(S.get("twist", 0.0)), 0.0, 1.0)
	if _twist_piv != null:
		_twist_piv.transform.basis = _twist_base_basis * Basis.from_euler(Vector3(0.0, 0.0, -thr * 0.65))

	var ped_v: float = clampf(float(C.get("ped", 0.0)), -1.0, 1.0)
	if _ped_l != null:
		_ped_l.position = _ped_l_base_pos + Vector3(0.0, 0.0, -ped_v * 0.045)
	if _ped_r != null:
		_ped_r.position = _ped_r_base_pos + Vector3(0.0, 0.0, ped_v * 0.045)

	var cond_arr: Array = S.get("cond", [0])
	var cond_pos: int = int(cond_arr[0]) if not cond_arr.is_empty() else 0
	if _cond_lever != null:
		var cond_ang: float = lerpf(-0.42, 0.42, clampf(float(cond_pos) / 2.0, 0.0, 1.0))
		_cond_lever.transform.basis = _cond_base_basis * Basis.from_euler(Vector3(cond_ang, 0.0, 0.0))

	if _rbrake_t != null:
		var rbrk_on: bool = bool(S.get("rbrake", false))
		_rbrake_t.position = _rbrake_base_pos + _rbrake_t.transform.basis.z * (0.042 if rbrk_on else 0.0)

	var fcock: Array = S.get("fcock", [false])
	var fc_on: bool = bool(fcock[0]) if not fcock.is_empty() else false
	if _guard_mfc != null:
		var guard_open: bool = not fc_on or bool(S.get("guard_mfcL", false))
		_guard_mfc.transform.basis = _guard_base_basis * Basis.from_euler(Vector3(-1.35 if guard_open else 0.0, 0.0, 0.0))

	var eng_arr: Array = S.get("eng", [{}])
	var eng0: Dictionary = eng_arr[0] if not eng_arr.is_empty() else {}
	var sw_states := {
		"batt": bool(S.get("batt", false)),
		"mgenL": bool(S.get("genL", false)),
		"mbeacon": bool(S.get("beacon", false)),
		"nav": bool(S.get("nav", false)),
		"ldg": bool(S.get("ldg", false)),
		"dome": bool(S.get("dome", false)),
		"mhyd": bool(S.get("hyd", false)),
		"msvc": bool(S.get("svc", false)),
		"mfcL": fc_on,
		"mstart": bool(eng0.get("start", false)),
	}
	for cid in _sw_nodes.keys():
		var snode: Node3D = _sw_nodes[cid]
		var on: bool = bool(sw_states.get(cid, false))
		if cid == "mstart":
			snode.position = _sw_base_pos[cid] + _sw_base_basis[cid].z * (-0.005 if on else 0.0)
		else:
			snode.transform.basis = _sw_base_basis[cid] * Basis.from_euler(Vector3(-0.36 if on else 0.36, 0.0, 0.0))

	_apply_lighting(heli, S, elec, night)


func _apply_lighting(heli: HeliBase, S: Dictionary, elec: bool, night: bool) -> void:
	var dome_on: bool = elec and bool(S.get("dome", false))
	var bk_e: float = 0.08 if (elec and not night) else 0.0
	var nt_e: float = 0.68 if (elec and night) else 0.0
	var mfd_b: float = (0.48 if night else 0.85) if elec else 0.0

	for smat in [front_mat, ped_mat]:
		if smat != null:
			smat.set_shader_parameter("emission_base", 0.0)
			smat.set_shader_parameter("backlight_energy", bk_e)
			smat.set_shader_parameter("night_energy", nt_e)
			smat.set_shader_parameter("mfd_brightness", mfd_b)

	for bm in _blender_panel_mats:
		bm.emission_enabled = true
		bm.emission_operator = BaseMaterial3D.EMISSION_OP_MULTIPLY
		bm.emission = AMBER_TINT
		bm.emission_energy_multiplier = 0.38 if (elec and night) else 0.0

	if dome_lens_mat != null:
		dome_lens_mat.emission_energy_multiplier = 1.6 if dome_on else 0.0

	if heli.ck_panel_light != null:
		var pe: float = 0.18 if (elec and night) else 0.0
		heli.ck_panel_light.light_energy = pe
		heli.ck_panel_light.visible = pe > 0.001

	if heli.ck_fill_light != null:
		var fe: float = 0.06 if (elec and night) else 0.0
		heli.ck_fill_light.light_energy = fe
		heli.ck_fill_light.visible = fe > 0.001

	if heli.dome_light != null:
		var de: float = (0.34 if night else 0.28) if dome_on else 0.0
		heli.dome_light.light_energy = de
		heli.dome_light.visible = de > 0.001


func _build_panel_snapshot(sim: Sim) -> Dictionary:
	var S: Dictionary = sim.S
	var eng_arr: Array = S.get("eng", [{}])
	var eng0: Dictionary = eng_arr[0] if not eng_arr.is_empty() else {}
	var ng_pct: float = float(eng0.get("ng", 0.0))
	var egt_c: float = float(eng0.get("egt", 0.0))
	var oil_psi: float = float(eng0.get("oilP", eng0.get("oil_p", 58.0 if bool(eng0.get("running", false)) else 0.0)))
	var fcock: Array = S.get("fcock", [false])
	var fc_b: bool = bool(fcock[0]) if not fcock.is_empty() else false
	var cond_arr: Array = S.get("cond", [0])
	var cond_pos: int = int(cond_arr[0]) if not cond_arr.is_empty() else 0

	var nr_norm: float = sim.Om / maxf(sim.Om0, 0.01)
	var ias_kt: float = sim.v.length() * 1.94384
	var alt_ft: float = maxf(0.0, sim.p.y * 3.28084)
	var vsi_fpm: float = sim.v.y * 196.8504
	var eu: Vector3 = Sim.euler_yxz(sim.q)
	var trq_frac: float = clampf(float(S.get("trq", float(sim.C.get("coll", 0.0)) * 0.78)), 0.0, 1.15)
	var raw_hyd: float = float(S.get("hydP", 65.0 if bool(S.get("hyd", false)) else 0.0))
	var hyd_psi: float = raw_hyd * 12.0 if raw_hyd <= 120.0 else raw_hyd
	var raw_fuel: float = float(S.get("fuel", 1800.0))
	var fuel_frac: float = clampf(raw_fuel / 1800.0 if raw_fuel > 1.5 else raw_fuel, 0.0, 1.0)

	return {
		"elec": bool(S.get("elec", false)),
		"svc": bool(S.get("svc", false)),
		"genL": bool(S.get("genL", false)),
		"hyd": bool(S.get("hyd", false)),
		"hydp": hyd_psi,
		"fc": fc_b,
		"cond0": cond_pos,
		"rbrake": bool(S.get("rbrake", false)),
		"start0": bool(eng0.get("start", false)),
		"mfd_l_page": int(S.get("mfd_l_page", 0)) % 4,
		"ias": ias_kt,
		"alt_ft": alt_ft,
		"vsi_fpm": vsi_fpm,
		"roll": eu.z,
		"pitch": eu.x,
		"hdg": eu.y,
		"nr": nr_norm,
		"trq": trq_frac,
		"ng_pct": ng_pct,
		"egt_c": egt_c,
		"oil_psi": oil_psi,
		"fuel": fuel_frac,
	}


func redraw_panels(_heli: HeliBase, sim: Sim) -> void:
	if sim == null or sim.S == null:
		return
	var snap := _build_panel_snapshot(sim)
	var elec: bool = bool(snap["elec"])

	var front_key := "%d|%d|%.1f|%.0f|%.2f|%.2f|%.3f|%.3f|%.3f|%.2f|%.2f|%.1f|%.0f|%.2f|%d|%d|%d|%d|%d|%.1f" % [
		1 if elec else 0,
		int(snap["mfd_l_page"]),
		float(snap["ias"]),
		float(snap["alt_ft"]) * 0.2,
		float(snap["vsi_fpm"]) * 0.01,
		float(snap["roll"]),
		float(snap["pitch"]),
		float(snap["hdg"]),
		float(snap["nr"]),
		float(snap["trq"]),
		float(snap["ng_pct"]),
		float(snap["egt_c"]),
		float(snap["fuel"]) * 100.0,
		1 if bool(snap["hyd"]) else 0,
		1 if bool(snap["genL"]) else 0,
		1 if bool(snap["fc"]) else 0,
		1 if bool(snap["rbrake"]) else 0,
		1 if bool(snap["start0"]) else 0,
		float(snap["oil_psi"]),
		float(snap["hydp"]) * 0.1,
	]

	if front_vp != null and front_ctrl != null and front_key != _last_front_key:
		_last_front_key = front_key
		front_ctrl.set("S", snap)
		front_ctrl.queue_redraw()
		front_vp.render_target_update_mode = SubViewport.UPDATE_ONCE

	var ped_key := "%d|%d|%.0f|%d|%d" % [
		1 if elec else 0,
		1 if bool(snap["svc"]) else 0,
		float(snap["alt_ft"]) * 0.01,
		int(snap["cond0"]),
		1 if bool(snap["rbrake"]) else 0,
	]
	if ped_vp != null and ped_ctrl != null and ped_key != _last_ped_key:
		_last_ped_key = ped_key
		ped_ctrl.set("S", snap)
		ped_ctrl.queue_redraw()
		ped_vp.render_target_update_mode = SubViewport.UPDATE_ONCE
