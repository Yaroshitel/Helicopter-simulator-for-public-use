class_name Mi24Cockpit extends RefCounted
## Live Godot 4.4.1 Forward+ integration & binding driver for the Blender-reworked Mil Mi-24V Hind cockpit.
## Binds directly to Blender-authored nodes in native/models/mi24.glb (zero GDScript primitive fallbacks).

const Mi24Panels := preload("res://scripts/mi24_panels.gd")

# Interpolated Mi24_Pilot_CanopyGlass profile stations (model-space [z, [[x, y], ...]])
# From tools/blender/mi24_exterior.py pilot_st (Blender X, Y, Z -> Godot X, Z, -Y)
const CANOPY_STATIONS := [
	[-4.66, [0.0, 2.52], [0.28, 2.52], [0.44, 2.46], [0.50, 2.32]],
	[-4.36, [0.0, 2.92], [0.34, 2.90], [0.54, 2.70], [0.60, 2.34]],
	[-3.85, [0.0, 3.24], [0.38, 3.22], [0.62, 2.92], [0.68, 2.40]],
	[-2.42, [0.0, 3.28], [0.40, 3.26], [0.66, 2.96], [0.72, 2.44]],
]

# Materials & Overrides
var glass_mat: StandardMaterial3D
var hud_g: StandardMaterial3D
var _panel_mats: Array = []
var _blender_panel_mats: Array = []

# SubViewports & 2D panel drawers
var front_vp: SubViewport
var front_draw: Control
var gear_vp: SubViewport
var gear_draw: Control
var left_vp: SubViewport
var left_draw: Control
var right_vp: SubViewport
var right_draw: Control
var overhead_vp: SubViewport
var overhead_draw: Control

# Dirty-state keys for state-driven SubViewports
var _last_gear_key := ""
var _last_left_key := ""
var _last_right_key := ""
var _last_oh_key := ""

# Animated 3D hardware handles (bound to Blender pivots)
var cond_pivots: Array = []       # [Node3D (Mi24_CondLever_L), Node3D (Mi24_CondLever_R)]
var rbrake_piv: Node3D
var gear_lever_piv: Node3D
var pbrake_piv: Node3D
var msel_knob: Node3D
var guard_pivots: Array = []      # [{piv: Node3D, getter: Callable, rest_x: float, open_x: float}]
var btn_mats: Dictionary = {}     # cid -> {mat: StandardMaterial3D, base: Color}
var autopusk_mat: StandardMaterial3D
var sas_lamp_mat: StandardMaterial3D
var reticle_ring_mat: StandardMaterial3D
var reticle_pip_mat: StandardMaterial3D
var arufosh_mats: Array = []
var _ped_rest_z := -0.59
var _t := 0.0


static func build(heli: HeliBase) -> RefCounted:
	var ck_mgr = new()
	ck_mgr.build_cockpit(heli)
	return ck_mgr


func build_cockpit(heli: HeliBase) -> void:
	HeliBase._ensure_cockpit_assets()
	_init_mi24_materials()

	var mesh_root := heli.model.get_node_or_null("MeshRoot") as Node3D
	var spec: Dictionary = heli.get("spec") if "spec" in heli else heli.sim.SPEC
	var seat: Vector3 = spec.cam_seat - Vector3(0.0, float(spec.model_y), 0.0)
	var ck := heli.grp(heli.model, 0.0, seat.y - 0.52, seat.z)

	if mesh_root != null:
		_override_blender_glass_and_collect_panels(mesh_root)
		_bind_armored_bow(heli, mesh_root)
		_bind_cockpit_nodes_and_panels(heli, ck, mesh_root)

	animate(heli, heli.sim, 0.0)
	redraw_panels(heli, heli.sim)


func _init_mi24_materials() -> void:
	glass_mat = StandardMaterial3D.new()
	glass_mat.albedo_color = Color(0.76, 0.86, 0.88, 0.10)
	glass_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	glass_mat.roughness = 0.04
	glass_mat.metallic = 0.12
	glass_mat.metallic_specular = 1.0
	glass_mat.clearcoat_enabled = true
	glass_mat.clearcoat = 1.0
	glass_mat.clearcoat_roughness = 0.03

	hud_g = StandardMaterial3D.new()
	hud_g.albedo_color = Color(1.0, 0.68, 0.16, 0.14)
	hud_g.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	hud_g.roughness = 0.02
	hud_g.cull_mode = BaseMaterial3D.CULL_DISABLED

	reticle_ring_mat = Gfx.unshaded(Color("ffae24"), 3.2)
	reticle_pip_mat = Gfx.unshaded(Color("ffae24"), 4.0)


func _find_exact(n: Node, target: String) -> Node3D:
	if n == null:
		return null
	if n.name == target or n.name.begins_with(target + "."):
		if n is Node3D:
			return n as Node3D
	for c in n.get_children():
		var f := _find_exact(c, target)
		if f != null:
			return f
	return null


func _xf_rel(ancestor: Node3D, node: Node3D) -> Transform3D:
	var xf := Transform3D.IDENTITY
	var cur: Node = node
	while cur != null and cur != ancestor:
		if cur is Node3D:
			xf = (cur as Node3D).transform * xf
		cur = cur.get_parent()
	return xf


func _reparent_preserving_model(node: Node3D, new_parent: Node3D, model_root: Node3D) -> void:
	if node == null or new_parent == null:
		return
	var xf_m := _xf_rel(model_root, node)
	var xf_p := _xf_rel(model_root, new_parent)
	var old_p := node.get_parent()
	if old_p != null:
		old_p.remove_child(node)
	node.owner = null
	new_parent.add_child(node)
	node.transform = xf_p.affine_inverse() * xf_m


func _override_blender_glass_and_collect_panels(n: Node) -> void:
	if n is MeshInstance3D:
		var mi := n as MeshInstance3D
		var mname := mi.name
		if mname.begins_with("Mi24_GaugeGlass") or mname.begins_with("Mi24_DrumGlass"):
			mi.material_override = glass_mat
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		elif mname == "Mi24_SightCombiner" or mname.begins_with("Mi24_SightCombiner."):
			mi.material_override = hud_g
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		elif mname == "Mi24_SunVisor" or mname.begins_with("Mi24_SunVisor."):
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF

		if mi.mesh != null:
			for si in mi.mesh.get_surface_count():
				var sm := mi.mesh.surface_get_material(si)
				if sm is StandardMaterial3D:
					var std := sm as StandardMaterial3D
					if std.emission_texture != null or std.resource_name.begins_with("Mi24_CockpitPanels"):
						if not (std in _blender_panel_mats):
							std.emission_enabled = true
							std.emission_operator = BaseMaterial3D.EMISSION_OP_MULTIPLY
							std.emission = Color("fff2df")
							std.emission_energy_multiplier = 0.0
							_blender_panel_mats.append(std)
	for c in n.get_children():
		_override_blender_glass_and_collect_panels(c)


func _bind_armored_bow(heli: HeliBase, mesh_root: Node3D) -> void:
	var bow := _find_exact(mesh_root, "Mi24ArmoredBow")
	if bow == null:
		return
	bow.name = "Mi24ArmoredBow"
	_reparent_preserving_model(bow, heli.model, heli.model)

	# Mount >= 20 exposed low-profile dark pan-head SphereMesh rivets flush on the inner/aft flange surfaces of Mi24_BowSeg_0..5
	var rivet_mesh := SphereMesh.new()
	rivet_mesh.radius = 0.0019
	rivet_mesh.height = 0.0022
	rivet_mesh.radial_segments = 8
	rivet_mesh.rings = 5
	var rivet_mat := HeliBase.metal_mat(Color("343a38"), 0.56, 0.42, 0.08, 0.0, 0.0, 32.0)

	var z_main := -3.96
	var half_pts := [
		Vector3(0.000, 3.095, z_main),
		Vector3(0.325, 3.058, z_main),
		Vector3(0.495, 2.815, z_main),
		Vector3(0.525, 2.385, z_main),
	]
	var arch_pts: Array[Vector3] = []
	for k in range(half_pts.size() - 1, 0, -1):
		var p: Vector3 = half_pts[k]
		arch_pts.append(Vector3(-p.x, p.y, p.z))
	for p in half_pts:
		arch_pts.append(p)

	var thick_rad := 0.052
	var thick_z := 0.064
	var bow_beams: Array = []
	var bow_stack: Array = [bow]
	while not bow_stack.is_empty():
		var cur: Node = bow_stack.pop_back()
		if cur is MeshInstance3D:
			var bmi := cur as MeshInstance3D
			if bmi.visible and bmi.mesh != null:
				var ab := bmi.get_aabb()
				if ab.size.x >= 0.03 and ab.size.y >= 0.03 and ab.size.z >= 0.03:
					var xf_b := _xf_rel(heli.model, bmi)
					bow_beams.append({xf_inv = xf_b.affine_inverse(), half = ab.size * 0.5, center = ab.get_center()})
		for ch in cur.get_children():
			bow_stack.append(ch)

	var _is_exposed := func(pt_m: Vector3) -> bool:
		for bm in bow_beams:
			var lp: Vector3 = (bm.xf_inv as Transform3D) * pt_m - (bm.center as Vector3)
			var h: Vector3 = bm.half
			if absf(lp.x) < h.x * 0.90 and absf(lp.y) < h.y * 0.90 and absf(lp.z) < h.z * 0.90:
				return false
		return true

	var bow_inv := _xf_rel(heli.model, bow).affine_inverse()
	for i in arch_pts.size() - 1:
		var a: Vector3 = arch_pts[i]
		var b: Vector3 = arch_pts[i + 1]
		var mid := (a + b) * 0.5
		var seg_len := a.distance_to(b)
		var n_riv := maxi(4, int(seg_len / 0.042))
		var n_in := Vector3(0.0, 2.385, z_main) - mid
		n_in.z = 0.0
		n_in = n_in.normalized()
		for r_i in range(1, n_riv):
			var pt_c := a.lerp(b, float(r_i) / float(n_riv))
			var rp_in := pt_c + n_in * (thick_rad * 0.50 + 0.0002)
			for rz in [-0.018, 0.018]:
				var pt_m := Vector3(rp_in.x, rp_in.y, rp_in.z + rz)
				if _is_exposed.call(pt_m):
					var p_loc := bow_inv * pt_m
					heli.mk(rivet_mesh, rivet_mat, p_loc.x, p_loc.y, p_loc.z, bow, false)
			var rp_aft := pt_c + n_in * (thick_rad * 0.24) + Vector3(0.0, 0.0, thick_z * 0.50 + 0.0002)
			if _is_exposed.call(rp_aft):
				var p_aft := bow_inv * rp_aft
				heli.mk(rivet_mesh, rivet_mat, p_aft.x, p_aft.y, p_aft.z, bow, false)


func _mi24_panel_quad(heli: HeliBase, w: float, h: float, ps: float, parent: Node3D, z_off: float, drawer: Control, top_shadow := 0.36, grain_str := 0.55) -> SubViewport:
	var vp := SubViewport.new()
	vp.size = Vector2i(int(w * ps), int(h * ps))
	vp.transparent_bg = false
	vp.msaa_2d = Viewport.MSAA_2X
	vp.render_target_update_mode = SubViewport.UPDATE_ONCE
	vp.disable_3d = true
	drawer.size = Vector2(vp.size)
	vp.add_child(drawer)
	heli.add_child(vp)

	var sh_panel: Shader = load("res://shaders/cockpit/mi24_panel.gdshader")
	var m := ShaderMaterial.new()
	m.shader = sh_panel
	m.set_shader_parameter("panel_tex", vp.get_texture())
	m.set_shader_parameter("grain_tex", HeliBase._TEX_NOISE_CRK)
	m.set_shader_parameter("grain_scale", Vector2(maxf(12.0, w * 38.0), maxf(12.0, h * 38.0)))
	m.set_shader_parameter("grain_strength", grain_str)
	m.set_shader_parameter("base_roughness", 0.64)
	m.set_shader_parameter("base_metallic", 0.14)
	m.set_shader_parameter("top_shadow", top_shadow)
	m.set_shader_parameter("edge_ao", 0.18)
	m.set_shader_parameter("emission_base", 0.22)
	m.set_shader_parameter("backlight_energy", 0.0)
	m.set_shader_parameter("backlight_tint", Color(1.0, 0.20, 0.10))
	m.set_shader_parameter("night_red_energy", 0.0)
	m.set_shader_parameter("night_red_tint", Color(1.0, 0.20, 0.10))

	heli.panel_mats.append(m)
	_panel_mats.append(m)

	var q := QuadMesh.new()
	q.size = Vector2(w, h)
	heli.mk(q, m, 0.0, 0.0, z_off, parent, false)
	return vp


func _make_emissive_mat(albedo_col: Color, em_col: Color, em_energy: float, roughness := 0.20) -> StandardMaterial3D:
	var lm := StandardMaterial3D.new()
	lm.albedo_color = albedo_col
	lm.roughness = roughness
	lm.emission_enabled = true
	lm.emission = em_col
	lm.emission_energy_multiplier = em_energy
	return lm


func _bind_cockpit_nodes_and_panels(heli: HeliBase, ck: Node3D, mesh_root: Node3D) -> void:
	# 1. Reparent all 5 Mi24_PanelAnchor_* under ck and mount opaque SubViewport panel quads at z = -0.002 m
	var anchor_front := _find_exact(mesh_root, "Mi24_PanelAnchor_Front")
	var anchor_gear := _find_exact(mesh_root, "Mi24_PanelAnchor_Gear")
	var anchor_left := _find_exact(mesh_root, "Mi24_PanelAnchor_Left")
	var anchor_right := _find_exact(mesh_root, "Mi24_PanelAnchor_Right")
	var anchor_oh := _find_exact(mesh_root, "Mi24_PanelAnchor_Overhead")

	for anc in [anchor_front, anchor_gear, anchor_left, anchor_right, anchor_oh]:
		if anc != null:
			_reparent_preserving_model(anc, ck, heli.model)

	# Front Instrument Dashboard (0.72 x 0.41)
	var f_lay := Mi24Panels.front_layout()
	var front_host := anchor_front if anchor_front != null else ck
	front_draw = Mi24Panels.Mi24FrontPanel.new()
	front_draw.heli = heli
	front_draw.PS = float(f_lay.ps)
	front_vp = _mi24_panel_quad(heli, float(f_lay.w), float(f_lay.h), float(f_lay.ps), front_host, -0.002, front_draw, 0.36, 0.56)
	for g in f_lay.gauges:
		var r: float = float(g.r)
		heli.hit(str(g.id), Vector3(r * 1.75, r * 1.75, 0.016), float(g.x), float(g.y), 0.013, front_host)
	var ab: Dictionary = f_lay.ann_box
	heli.hit("mAnn", Vector3(float(ab.w), float(ab.h) + 0.006, 0.014), 0.0, float(ab.y), 0.010, front_host)

	# Gear Sub-Panel (0.16 x 0.15)
	var g_lay := Mi24Panels.gear_layout()
	var gear_host := anchor_gear if anchor_gear != null else ck
	gear_draw = Mi24Panels.Mi24GearSubPanel.new()
	gear_draw.heli = heli
	gear_draw.PS = float(g_lay.ps)
	gear_vp = _mi24_panel_quad(heli, float(g_lay.w), float(g_lay.h), float(g_lay.ps), gear_host, -0.002, gear_draw, 0.20, 0.55)
	var gear_ctrl := Node3D.new()
	gear_ctrl.name = "Mi24_GearControls"
	gear_ctrl.transform = gear_host.transform
	ck.add_child(gear_ctrl)
	gear_lever_piv = _find_exact(mesh_root, "Mi24_GearLever")
	_reparent_preserving_model(gear_lever_piv, gear_ctrl, heli.model)
	var lpos: Vector2 = g_lay.lever
	heli.hit("mGear", Vector3(0.052, 0.082, 0.052), lpos.x, lpos.y, 0.028, gear_ctrl)

	# Left Console (0.24 x 0.90) — STRICT §5c: Mi24_PanelAnchor_Left contains ONLY left_quad + Mi24_DrumGlass
	var l_lay := Mi24Panels.left_layout()
	var left_host := anchor_left if anchor_left != null else ck
	left_draw = Mi24Panels.Mi24LeftConsole.new()
	left_draw.heli = heli
	left_draw.PS = float(l_lay.ps)
	left_vp = _mi24_panel_quad(heli, float(l_lay.w), float(l_lay.h), float(l_lay.ps), left_host, -0.002, left_draw, 0.14, 0.56)

	var left_ctrl := Node3D.new()
	left_ctrl.name = "Mi24_LeftControls"
	left_ctrl.transform = left_host.transform
	ck.add_child(left_ctrl)

	for g in l_lay.gauges:
		heli.hit(str(g.id), Vector3(float(g.r) * 2.1, float(g.r) * 2.1, 0.022), float(g.x), float(g.y), 0.014, left_ctrl)

	var left_getters := {
		"msvc": func(): return heli.sim.S.svc,
		"mpL": func(): return heli.sim.S.pL and heli.sim.S.pR,
		"mfcL": func(): return heli.sim.S.fcock[0],
		"mfcR": func(): return heli.sim.S.fcock[1],
	}
	for c in l_lay.controls:
		var cid: String = str(c.id)
		var kind: String = str(c.kind)
		if cid.begins_with("decor_") or kind == "lever_slot":
			continue
		var cx := float(c.x)
		var cy := float(c.y)
		match kind:
			"toggle":
				var gfn: Callable = left_getters.get(cid, Callable())
				var sw_n := _find_exact(mesh_root, "Mi24_Sw_" + cid)
				if sw_n != null:
					_reparent_preserving_model(sw_n, left_ctrl, heli.model)
					heli.sw_nodes.append([sw_n, gfn, null, cid])
				if bool(c.get("guard", false)):
					var gd_n := _find_exact(mesh_root, "Mi24_Guard_" + cid)
					if gd_n != null:
						_reparent_preserving_model(gd_n, left_ctrl, heli.model)
						guard_pivots.append({piv = gd_n, getter = gfn, rest_x = -0.36, open_x = -1.28})
				heli.hit(cid, Vector3(0.036, 0.044, 0.046), cx, cy, 0.023, left_ctrl)
			"pushbutton":
				var col := Color(c.get("color", Color.GREEN))
				var btn_n := _find_exact(mesh_root, "Mi24_Btn_" + cid)
				if btn_n != null:
					_reparent_preserving_model(btn_n, left_ctrl, heli.model)
					var bm := _make_emissive_mat(col.darkened(0.35), col, 0.15, 0.22)
					_apply_material_recursive(btn_n, bm)
					btn_mats[cid] = {mat = bm, base = col}
				heli.hit(cid, Vector3(0.040, 0.040, 0.042), cx, cy, 0.021, left_ctrl)
			"rotary":
				if cid == "msel":
					msel_knob = _find_exact(mesh_root, "Mi24_StartSelKnob")
					_reparent_preserving_model(msel_knob, left_ctrl, heli.model)
					var rr := float(c.get("r", 0.016))
					heli.hit(cid, Vector3(rr * 2.5, rr * 2.5, 0.042), cx, cy, 0.019, left_ctrl)

	# Condition Levers (mcondL, mcondR) on ck
	cond_pivots.clear()
	for cs in [["Mi24_CondLever_L", "mcondL", -0.020], ["Mi24_CondLever_R", "mcondR", 0.020]]:
		var cn := _find_exact(mesh_root, str(cs[0]))
		_reparent_preserving_model(cn, ck, heli.model)
		if cn != null:
			cond_pivots.append(cn)
		heli.hit(str(cs[1]), Vector3(0.028, 0.050, 0.085), -0.325 + float(cs[2]), 0.0, -0.03, ck)

	# Right Console (0.24 x 0.96)
	var r_lay := Mi24Panels.right_layout()
	var right_host := anchor_right if anchor_right != null else ck
	right_draw = Mi24Panels.Mi24RightConsole.new()
	right_draw.heli = heli
	right_draw.PS = float(r_lay.ps)
	right_vp = _mi24_panel_quad(heli, float(r_lay.w), float(r_lay.h), float(r_lay.ps), right_host, -0.002, right_draw, 0.14, 0.56)

	var right_ctrl := Node3D.new()
	right_ctrl.name = "Mi24_RightControls"
	right_ctrl.transform = right_host.transform
	ck.add_child(right_ctrl)

	for g in r_lay.gauges:
		var gid := str(g.id)
		if gid in ["mVolt", "mMgb"]:
			heli.hit(gid, Vector3(float(g.r) * 2.1, float(g.r) * 2.1, 0.022), float(g.x), float(g.y), 0.014, right_ctrl)

	var right_getters := {
		"batt": func(): return heli.sim.S.batt,
		"mgenL": func(): return heli.sim.S.genL,
		"mgenR": func(): return heli.sim.S.genR,
		"dome": func(): return heli.sim.S.dome,
		"nav": func(): return heli.sim.S.nav,
		"mbeacon": func(): return heli.sim.S.beacon,
		"ldg": func(): return heli.sim.S.ldg,
	}
	for c in r_lay.controls:
		var cid: String = str(c.id)
		var kind: String = str(c.kind)
		if cid.begins_with("decor_") or kind != "toggle":
			continue
		var gfn: Callable = right_getters.get(cid, Callable())
		var sw_n := _find_exact(mesh_root, "Mi24_Sw_" + cid)
		if sw_n != null:
			_reparent_preserving_model(sw_n, right_ctrl, heli.model)
			heli.sw_nodes.append([sw_n, gfn, null, cid])
		heli.hit(cid, Vector3(0.036, 0.044, 0.046), float(c.x), float(c.y), 0.023, right_ctrl)

	var ap_lamp := _find_exact(mesh_root, "Mi24_Lamp_Autopusk")
	if ap_lamp != null:
		_reparent_preserving_model(ap_lamp, right_ctrl, heli.model)
		autopusk_mat = _make_emissive_mat(Color("163820"), Color("2ee866"), 0.05, 0.16)
		_apply_material_recursive(ap_lamp, autopusk_mat)

	# Parking Brake (mpbrake) on ck
	pbrake_piv = _find_exact(mesh_root, "Mi24_ParkBrakeLever")
	_reparent_preserving_model(pbrake_piv, ck, heli.model)
	heli.hit("mpbrake", Vector3(0.050, 0.070, 0.054), 0.275, 0.004, -0.575, ck)

	# Overhead Console (0.46 x 0.15)
	var oh_lay := Mi24Panels.overhead_layout()
	var oh_host := anchor_oh if anchor_oh != null else ck
	overhead_draw = Mi24Panels.Mi24OverheadPanel.new()
	overhead_draw.heli = heli
	overhead_draw.PS = float(oh_lay.ps)
	overhead_vp = _mi24_panel_quad(heli, float(oh_lay.w), float(oh_lay.h), float(oh_lay.ps), oh_host, -0.0016, overhead_draw, 0.14, 0.55)

	var oh_ctrl := Node3D.new()
	oh_ctrl.name = "Mi24_OverheadControls"
	oh_ctrl.transform = oh_host.transform
	ck.add_child(oh_ctrl)

	for c in oh_lay.controls:
		var cid: String = str(c.id)
		if cid.begins_with("decor_"):
			continue
		if cid == "mhyd":
			var sw_hyd := _find_exact(mesh_root, "Mi24_Sw_mhyd")
			var gfn_hyd := func(): return heli.sim.S.hyd
			if sw_hyd != null:
				_reparent_preserving_model(sw_hyd, oh_ctrl, heli.model)
				heli.sw_nodes.append([sw_hyd, gfn_hyd, null, "mhyd"])
			heli.hit("mhyd", Vector3(0.044, 0.056, 0.052), float(c.x), float(c.y), 0.024, oh_ctrl)
		elif cid == "rbrake":
			rbrake_piv = _find_exact(mesh_root, "Mi24_RotorBrakeLever")
			_reparent_preserving_model(rbrake_piv, oh_ctrl, heli.model)
			heli.hit("rbrake", Vector3(0.058, 0.095, 0.074), float(c.x), float(c.y), 0.035, oh_ctrl)

	# Dome Lens, SAS Lamp, ARUFOSH Floodlamps, ASP-17V Combiner & Reticle, DV-3 Fan
	var dome_lens := _find_exact(mesh_root, "Mi24_DomeLens")
	heli.dome_lens_mat = _make_emissive_mat(Color("5c120d"), Color("ff2814"), 0.18, 0.18)
	if dome_lens != null:
		_reparent_preserving_model(dome_lens, ck, heli.model)
		_apply_material_recursive(dome_lens, heli.dome_lens_mat)

	var sas_lamp := _find_exact(mesh_root, "Mi24_Lamp_SAS")
	sas_lamp_mat = _make_emissive_mat(Color("14341e"), Color("34e66e"), 0.05, 0.20)
	if sas_lamp != null:
		_reparent_preserving_model(sas_lamp, ck, heli.model)
		_apply_material_recursive(sas_lamp, sas_lamp_mat)

	arufosh_mats.clear()
	for tag in ["L", "R"]:
		var al := _find_exact(mesh_root, "Mi24_Lamp_Arufosh_" + tag)
		var lm := _make_emissive_mat(Color("52100c"), Color("ff2814"), 0.15, 0.18)
		arufosh_mats.append(lm)
		if al != null:
			_reparent_preserving_model(al, ck, heli.model)
			_apply_material_recursive(al, lm)

	var sight_comb := _find_exact(mesh_root, "Mi24_SightCombiner")
	if sight_comb != null:
		_reparent_preserving_model(sight_comb, ck, heli.model)
		_apply_material_recursive(sight_comb, hud_g)

	var sight_ret := _find_exact(mesh_root, "Mi24_SightReticle")
	if sight_ret != null:
		_reparent_preserving_model(sight_ret, ck, heli.model)
		_apply_material_recursive(sight_ret, reticle_ring_mat)

	heli.fan_spin = _find_exact(mesh_root, "Mi24_DV3_FanBlades")
	_reparent_preserving_model(heli.fan_spin, ck, heli.model)

	# Flight Controls: Cyclic, Collective + Twist Grip, Rudder Pedals
	heli.cyc = _find_exact(mesh_root, "Mi24_CyclicPivot")
	_reparent_preserving_model(heli.cyc, ck, heli.model)
	if heli.cyc != null:
		heli.hit("cyc", Vector3(0.12, 0.20, 0.12), 0.0, 0.38, 0.0, heli.cyc)

	heli.col = _find_exact(mesh_root, "Mi24_CollectivePivot")
	_reparent_preserving_model(heli.col, ck, heli.model)
	if heli.col != null:
		heli.grip = _find_exact(heli.col, "Mi24_TwistGripPivot")
		heli.hit("coll", Vector3(0.075, 0.075, 0.34), 0.0, 0.0, -0.24, heli.col)
		heli.hit("twist", Vector3(0.075, 0.075, 0.14), 0.0, 0.0, -0.46, heli.col)

	heli.peds.clear()
	var ped_l := _find_exact(mesh_root, "Mi24_Pedal_L")
	var ped_r := _find_exact(mesh_root, "Mi24_Pedal_R")
	_reparent_preserving_model(ped_l, ck, heli.model)
	_reparent_preserving_model(ped_r, ck, heli.model)
	if ped_l != null and ped_r != null:
		heli.peds = [ped_l, ped_r]
		_ped_rest_z = ped_l.position.z
	else:
		_ped_rest_z = -0.59
	heli.hit("ped", Vector3(0.30, 0.14, 0.08), 0.0, -0.14, _ped_rest_z, ck)


func _apply_material_recursive(n: Node, mat: Material) -> void:
	if n is MeshInstance3D:
		(n as MeshInstance3D).material_override = mat
	for c in n.get_children():
		_apply_material_recursive(c, mat)


static func _interp_canopy_profile(z_m: float) -> Array:
	var S := CANOPY_STATIONS
	var zc := clampf(z_m, float(S[0][0]), float(S[S.size() - 1][0]))
	var i := 0
	while i < S.size() - 2 and zc > float(S[i + 1][0]):
		i += 1
	var z0: float = float(S[i][0])
	var z1: float = float(S[i + 1][0])
	var t := clampf((zc - z0) / maxf(z1 - z0, 1e-4), 0.0, 1.0)
	var out: Array = []
	for k in range(1, 5):
		var a: Array = S[i][k]
		var b: Array = S[i + 1][k]
		out.append(Vector2(lerpf(float(a[0]), float(b[0]), t), lerpf(float(a[1]), float(b[1]), t)))
	return out


# ==============================================================================
# FRAME ANIMATION & RED NIGHT LIGHTING RIG
# ==============================================================================
func animate(heli: HeliBase, sim: Sim, dt: float) -> void:
	if sim == null:
		sim = heli.sim
	_t += dt
	var S: Dictionary = sim.S
	var C: Dictionary = sim.C
	var el: bool = bool(S.get("elec", false))
	var batt: bool = bool(S.get("batt", false))
	var dome_on: bool = (el or batt) and bool(S.get("dome", false))
	var k_anim := 1.0 if dt <= 0.0 else clampf(dt * 14.0, 0.0, 1.0)

	# 1. Flight controls
	if heli.cyc:
		heli.cyc.rotation = Vector3(-float(C.cy) * 0.20, 0.0, -float(C.cx) * 0.18)
	if heli.col:
		heli.col.rotation.x = float(C.coll) * 0.30 - 0.08
	if heli.grip:
		heli.grip.rotation.z = float(S.get("twist", 0.0)) * 1.1
	if heli.peds.size() == 2:
		heli.peds[0].position.z = _ped_rest_z + float(C.ped) * 0.06
		heli.peds[1].position.z = _ped_rest_z - float(C.ped) * 0.06

	# 2. Twin condition levers (mcondL / mcondR: 0=STOP, 1=IDLE, 2=AUTO)
	var cond: Array = S.get("cond", [0, 0])
	for i in mini(cond_pivots.size(), cond.size()):
		var piv: Node3D = cond_pivots[i]
		var tgt_x := 0.42 - float(int(cond[i])) * 0.42
		piv.rotation.x = lerpf(piv.rotation.x, tgt_x, k_anim)

	# 3. Rotor brake, landing gear lever, parking brake, msel rotary knob
	if rbrake_piv:
		var tgt_rb := 0.46 if bool(S.get("rbrake", false)) else -0.46
		rbrake_piv.rotation.x = lerpf(rbrake_piv.rotation.x, tgt_rb, k_anim)
	if gear_lever_piv:
		var gs := float(heli.get("gear_state")) if "gear_state" in heli else 0.0
		var tgt_gs := lerpf(0.42, -0.42, clampf(gs, 0.0, 1.0))
		gear_lever_piv.rotation.x = lerpf(gear_lever_piv.rotation.x, tgt_gs, k_anim)
	if pbrake_piv:
		var tgt_pb := -0.48 if bool(S.get("pbrake", false)) else 0.48
		pbrake_piv.rotation.x = lerpf(pbrake_piv.rotation.x, tgt_pb, k_anim)
	if msel_knob:
		var tgt_sel := 0.55 if int(S.get("sel", 0)) == 0 else -0.55
		msel_knob.rotation.z = lerpf(msel_knob.rotation.z, tgt_sel, k_anim)

	# 4. Chrome switches & hinged red safety covers
	for sw in heli.sw_nodes:
		var piv: Node3D = sw[0]
		var fn: Callable = sw[1]
		if not fn.is_valid():
			continue
		var val = fn.call()
		var on := bool(val)
		var tgt_sw := -0.58 if on else 0.58
		piv.rotation.x = lerpf(piv.rotation.x, tgt_sw, k_anim)

	for gp in guard_pivots:
		var gfn: Callable = gp.getter
		var active := bool(gfn.call()) if gfn.is_valid() else false
		var tgt_g := float(gp.open_x) if active else float(gp.rest_x)
		(gp.piv as Node3D).rotation.x = lerpf((gp.piv as Node3D).rotation.x, tgt_g, k_anim)

	# 5. Glowing pushbuttons & indicator lamps (ЗАПУСК АИ-9В, ЗАПУСК ДВИГ., АВТОПУСК, АВТОПИЛОТ)
	var apu: Dictionary = S.get("apu", {})
	var eng_arr: Array = S.get("eng", [{}, {}])
	var sel_idx := clampi(int(S.get("sel", 0)), 0, 1)
	var sel_eng: Dictionary = eng_arr[sel_idx] if sel_idx < eng_arr.size() else {}

	if btn_mats.has("mapuS"):
		var m_ap: StandardMaterial3D = btn_mats["mapuS"].mat
		if bool(apu.get("start", false)):
			m_ap.emission_energy_multiplier = 2.6 + 1.4 * sin(_t * 8.0)
		elif bool(apu.get("on", false)):
			m_ap.emission_energy_multiplier = 2.4
		else:
			m_ap.emission_energy_multiplier = 0.28 if el else 0.05

	if btn_mats.has("mstart"):
		var m_st: StandardMaterial3D = btn_mats["mstart"].mat
		if bool(sel_eng.get("start", false)):
			m_st.emission_energy_multiplier = 2.8 + 1.2 * sin(_t * 8.0)
		elif el:
			m_st.emission_energy_multiplier = 0.65
		else:
			m_st.emission_energy_multiplier = 0.05

	for rcid in ["mapuX", "mabort"]:
		if btn_mats.has(rcid):
			(btn_mats[rcid].mat as StandardMaterial3D).emission_energy_multiplier = 0.35 if el else 0.05

	if autopusk_mat:
		var ap_lit := el and (bool(apu.get("on", false)) or bool(eng_arr[0].get("running", false)) or bool(eng_arr[1].get("running", false)))
		autopusk_mat.emission_energy_multiplier = 3.2 if ap_lit else 0.06
	if sas_lamp_mat:
		sas_lamp_mat.emission_energy_multiplier = 2.4 if (el and bool(S.get("sas", false))) else 0.05

	# 6. DV-3 Cockpit Fan & ASP-17V Amber Reticle
	if heli.fan_spin and el:
		heli.fan_spin.rotation.z += dt * 18.0
	if reticle_ring_mat:
		reticle_ring_mat.emission_energy_multiplier = 3.4 if el else 0.0
		reticle_ring_mat.albedo_color.a = 1.0 if el else 0.08
	if reticle_pip_mat:
		reticle_pip_mat.emission_energy_multiplier = 4.2 if el else 0.0
		reticle_pip_mat.albedo_color.a = 1.0 if el else 0.08

	# 7. Red Cockpit Night Lighting Rig (КРАСНЫЙ ПОДСВЕТ / Shift+F) & Blender Cyrillic Emission
	for lm in arufosh_mats:
		(lm as StandardMaterial3D).emission = Color("e81810")
		(lm as StandardMaterial3D).emission_energy_multiplier = 1.8 if dome_on else 0.12
	if heli.dome_lens_mat:
		heli.dome_lens_mat.emission = Color("e81810")
		heli.dome_lens_mat.emission_energy_multiplier = 1.8 if dome_on else 0.15

	if "dome_light" in heli and heli.dome_light:
		heli.dome_light.light_color = Color("e0120c")
		heli.dome_light.light_energy = 0.66 if dome_on else 0.0
		heli.dome_light.omni_range = 2.1
		heli.dome_light.omni_attenuation = 1.6
		heli.dome_light.light_specular = 0.08
	if heli.ck_panel_light:
		heli.ck_panel_light.light_color = Color("e81810") if dome_on else Color("fff2df")
		heli.ck_panel_light.light_energy = 0.46 if dome_on else (0.06 if el else 0.0)
		heli.ck_panel_light.omni_range = 1.20
		heli.ck_panel_light.omni_attenuation = 1.8
		heli.ck_panel_light.light_specular = 0.0
	if heli.ck_fill_light:
		heli.ck_fill_light.light_energy = 0.035 if dome_on else 0.28

	var bl_e := 0.0 if dome_on else (0.06 if el else 0.0)
	var nr_e := 0.72 if dome_on else 0.0
	var day_tint := Color(0.95, 0.96, 1.0)
	var red_tint := Color(0.95, 0.05, 0.03)
	for pm in _panel_mats:
		if pm is ShaderMaterial:
			pm.set_shader_parameter("backlight_tint", day_tint)
			pm.set_shader_parameter("backlight_energy", bl_e)
			pm.set_shader_parameter("night_red_tint", red_tint)
			pm.set_shader_parameter("night_red_energy", nr_e)

	var cyr_e := 0.70 if dome_on else 0.0
	for bm in _blender_panel_mats:
		if bm is StandardMaterial3D:
			var std := bm as StandardMaterial3D
			std.emission_enabled = true
			std.emission_operator = BaseMaterial3D.EMISSION_OP_MULTIPLY
			std.emission = Color("e6160e") if dome_on else Color("fff2df")
			std.emission_energy_multiplier = cyr_e


func redraw_panels(heli: HeliBase, sim: Sim = null) -> void:
	if sim == null:
		sim = heli.sim
	var S: Dictionary = sim.S
	var el: bool = bool(S.get("elec", false))
	var gs := float(heli.get("gear_state")) if "gear_state" in heli else 0.0

	if front_vp and front_draw:
		front_vp.render_target_update_mode = SubViewport.UPDATE_ONCE
		front_draw.queue_redraw()

	var gear_key := "%s|%d" % [str(el), roundi(gs * 20.0)]
	if gear_vp and gear_draw and gear_key != _last_gear_key:
		_last_gear_key = gear_key
		gear_vp.render_target_update_mode = SubViewport.UPDATE_ONCE
		gear_draw.queue_redraw()

	var apu: Dictionary = S.get("apu", {})
	var fcock: Array = S.get("fcock", [false, false])
	var left_key := "%s|%s|%s|%s|%s|%s|%s|%s|%d|%d" % [
		str(el), str(S.get("svc", false)), str(S.get("pL", false)), str(S.get("pR", false)),
		str(fcock[0]), str(fcock[1]), str(apu.get("on", false)), str(apu.get("start", false)),
		roundi(float(apu.get("egt", 15.0)) * 0.2), roundi(float(apu.get("air", 0.0)) * 10.0)
	]
	if left_vp and left_draw and left_key != _last_left_key:
		_last_left_key = left_key
		left_vp.render_target_update_mode = SubViewport.UPDATE_ONCE
		left_draw.queue_redraw()

	var eng_arr: Array = S.get("eng", [{}, {}])
	var right_key := "%s|%s|%s|%s|%s|%s|%s|%s|%s|%d|%d" % [
		str(el), str(S.get("batt", false)), str(S.get("genL", false)), str(S.get("genR", false)),
		str(S.get("dome", false)), str(S.get("low", false)), str(apu.get("on", false)),
		str(eng_arr[0].get("running", false)), str(eng_arr[1].get("running", false)),
		roundi(float(S.get("volts", 0.0)) * 10.0), roundi(float(S.get("mgbP", 0.0)) * 10.0)
	]
	if right_vp and right_draw and right_key != _last_right_key:
		_last_right_key = right_key
		right_vp.render_target_update_mode = SubViewport.UPDATE_ONCE
		right_draw.queue_redraw()

	var oh_key := "%s|%s|%s" % [str(el), str(S.get("hyd", false)), str(S.get("rbrake", false))]
	if overhead_vp and overhead_draw and oh_key != _last_oh_key:
		_last_oh_key = oh_key
		overhead_vp.render_target_update_mode = SubViewport.UPDATE_ONCE
		overhead_draw.queue_redraw()
