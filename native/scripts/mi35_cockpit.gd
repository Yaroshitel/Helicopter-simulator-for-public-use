class_name Mi35Cockpit extends RefCounted
## Dedicated Mi-35M Hind-E 3D interactive cockpit driver.
## Binds Blender-built Mi35_PilotCockpit & Mi35ArmoredBow geometry, installs 5 UPDATE_ONCE SubViewports
## (front + gear + left + right + overhead) with mi35_panel.gdshader,
## animates 3D switches/guards/levers, and drives calibrated NVG emerald-green night lighting.

const PANEL_SHADER := preload("res://shaders/cockpit/mi35_panel.gdshader")
const PS := Mi35Panels.DEFAULT_PS

# Armored bow / canopy frame station loop in PilotCockpit-relative coords (X, Y, Z)
const BOW_RIVET_STATIONS := [
	Vector3(-0.525, -0.025, -0.510),
	Vector3(-0.495,  0.405, -0.510),
	Vector3(-0.325,  0.648, -0.510),
	Vector3( 0.000,  0.685, -0.510),
	Vector3( 0.325,  0.648, -0.510),
	Vector3( 0.495,  0.405, -0.510),
	Vector3( 0.525, -0.025, -0.510),
	Vector3( 0.545,  0.000, -0.070),
	Vector3( 0.525,  0.495, -0.070),
	Vector3( 0.340,  0.772, -0.070),
	Vector3( 0.000,  0.782, -0.070),
	Vector3(-0.340,  0.772, -0.070),
	Vector3(-0.525,  0.495, -0.070),
	Vector3(-0.545,  0.000, -0.070),
]

var ck_root: Node3D = null
var bow_root: Node3D = null

var sw_nodes: Dictionary = {}       # cid -> {node: Node3D, base_rot: Vector3, guard: Node3D?, guard_base: Vector3}
var btn_nodes: Dictionary = {}      # cid -> {node: Node3D, base_pos: Vector3}
var knob_sel: Node3D = null
var knob_sel_base := Vector3.ZERO
var cond_levers: Array = []         # [{node, base_rot}]
var rbrake_node: Node3D = null
var rbrake_base := Vector3.ZERO
var pbrake_node: Node3D = null
var pbrake_base := Vector3.ZERO
var gear_lever_piv: Node3D = null
var gear_lever_base := Vector3.ZERO
var _heli_ref: GlbHeli = null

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
var _btn_green_mats: Array = []
var _btn_red_mats: Array = []
var _emissive_std_mats: Array = []  # [{mat: StandardMaterial3D, base_energy: float}]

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


static func build(heli: GlbHeli) -> Mi35Cockpit:
	var ck := Mi35Cockpit.new()
	ck._init_from_glb(heli)
	return ck


func _init_from_glb(heli: GlbHeli) -> void:
	var root := heli.model
	ck_root = _find_node(root, "Mi35_PilotCockpit")
	bow_root = _find_node(root, "Mi35ArmoredBow")
	if ck_root == null:
		push_warning("[Mi35Cockpit] Mi35_PilotCockpit missing in mi35.glb")
		return

	_heli_ref = heli
	HeliBase._ensure_cockpit_assets()
	_override_blender_glass_and_collect_panels(root)
	_attach_bow_rivets(heli)
	_bind_controls()
	var anc_f := _find_node(ck_root, "Mi35_PanelAnchor_Front")
	var anc_g := _find_node(ck_root, "Mi35_PanelAnchor_Gear")
	var anc_l := _find_node(ck_root, "Mi35_PanelAnchor_Left")
	var anc_r := _find_node(ck_root, "Mi35_PanelAnchor_Right")
	var anc_o := _find_node(ck_root, "Mi35_PanelAnchor_Overhead")

	var sim_ref = heli.sim
	_build_panel_vp(heli, "front", anc_f, Mi35Panels.FRONT_W, Mi35Panels.FRONT_H,
		Mi35Panels.Mi35FrontPanel.new(sim_ref, PS),
		Vector4(0.07083, 0.25122, 0.36250, 0.72927),
		Vector4(0.63750, 0.25122, 0.92917, 0.72927))
	_build_panel_vp(heli, "gear", anc_g, Mi35Panels.GEAR_W, Mi35Panels.GEAR_H,
		Mi35Panels.Mi35GearSubPanel.new(sim_ref, PS, heli), Vector4.ZERO, Vector4.ZERO)
	_build_panel_vp(heli, "left", anc_l, Mi35Panels.LEFT_W, Mi35Panels.LEFT_H,
		Mi35Panels.Mi35LeftConsole.new(sim_ref, PS), Vector4.ZERO, Vector4.ZERO)
	_build_panel_vp(heli, "right", anc_r, Mi35Panels.RIGHT_W, Mi35Panels.RIGHT_H,
		Mi35Panels.Mi35RightConsole.new(sim_ref, PS), Vector4.ZERO, Vector4.ZERO)
	_build_panel_vp(heli, "overhead", anc_o, Mi35Panels.OVERHEAD_W, Mi35Panels.OVERHEAD_H,
		Mi35Panels.Mi35OverheadPanel.new(sim_ref, PS), Vector4.ZERO, Vector4.ZERO)

	_register_hitboxes(heli, anc_f, anc_g, anc_l, anc_r, anc_o)
	_setup_lighting(heli)


func _override_blender_glass_and_collect_panels(root: Node) -> void:
	if root == null:
		return
	var glass_mat := StandardMaterial3D.new()
	glass_mat.albedo_color = Color(0.06, 0.09, 0.11, 0.12)
	glass_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	glass_mat.roughness = 0.06
	glass_mat.metallic = 0.12
	glass_mat.cull_mode = BaseMaterial3D.CULL_DISABLED

	var comb_mat := StandardMaterial3D.new()
	comb_mat.albedo_color = Color(0.16, 0.38, 0.28, 0.22)
	comb_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	comb_mat.roughness = 0.05
	comb_mat.cull_mode = BaseMaterial3D.CULL_DISABLED

	var visor_mat := StandardMaterial3D.new()
	visor_mat.albedo_color = Color(0.08, 0.09, 0.10, 0.54)
	visor_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	visor_mat.roughness = 0.08
	visor_mat.cull_mode = BaseMaterial3D.CULL_DISABLED

	reticle_mat = StandardMaterial3D.new()
	reticle_mat.albedo_color = Color("3ee07a")
	reticle_mat.emission_enabled = true
	reticle_mat.emission = Color("3ee07a")
	reticle_mat.emission_energy_multiplier = 0.0
	reticle_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA

	var seen_mats := {}
	_walk_materials(root, glass_mat, comb_mat, visor_mat, seen_mats)


func _walk_materials(n: Node, glass_mat: Material, comb_mat: Material, visor_mat: Material, seen: Dictionary) -> void:
	if n is MeshInstance3D:
		var mi := n as MeshInstance3D
		if _heli_ref != null and ((mi in _heli_ref.navL) or (mi in _heli_ref.strobeL) or mi.material_override == _heli_ref.ldg_lens):
			for ch in n.get_children():
				_walk_materials(ch, glass_mat, comb_mat, visor_mat, seen)
			return
		var nm := mi.name
		if nm.begins_with("Mi35_GaugeGlass") or nm == "Mi35_DrumGlass":
			mi.material_override = glass_mat
		elif nm == "Mi35_SightCombiner":
			mi.material_override = comb_mat
		elif nm == "Mi35_SunVisor":
			mi.material_override = visor_mat
		elif nm == "Mi35_SightReticle":
			mi.material_override = reticle_mat
		elif nm in ["Mi35_Lamp_Autopusk", "Mi35_Lamp_SAS", "Mi35_Lamp_Nvg_L", "Mi35_Lamp_Nvg_R", "Mi35_DomeLens"]:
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
					var sm := mat as StandardMaterial3D
					if "Mi35_CockpitPanels" in sm.resource_name:
						sm.emission_enabled = true
						sm.emission_operator = BaseMaterial3D.EMISSION_OP_MULTIPLY
						sm.emission = Color("3ee07a")
						sm.emission_energy_multiplier = 0.0
						_blender_panel_mats.append(sm)
					elif "Mi35_BtnGreen" in sm.resource_name:
						sm.emission_enabled = true
						sm.emission_energy_multiplier = 0.0
						_btn_green_mats.append(sm)
					elif "Mi35_BtnRed" in sm.resource_name:
						sm.emission_enabled = true
						sm.emission_energy_multiplier = 0.0
						_btn_red_mats.append(sm)
					elif sm.emission_enabled:
						_emissive_std_mats.append({mat = sm, base_energy = sm.emission_energy_multiplier})
						sm.emission_energy_multiplier = 0.0
	for ch in n.get_children():
		_walk_materials(ch, glass_mat, comb_mat, visor_mat, seen)


static func _xf_rel(ancestor: Node3D, node: Node3D) -> Transform3D:
	var xf := Transform3D.IDENTITY
	var cur: Node = node
	while cur != null and cur != ancestor:
		if cur is Node3D:
			xf = (cur as Node3D).transform * xf
		cur = cur.get_parent()
	return xf


func _attach_bow_rivets(heli: GlbHeli) -> void:
	if ck_root == null:
		return
	var rivet_mat := HeliBase.metal_mat(Color("2e3338"), 0.56, 0.42, 0.08, 0.0, 0.0, 32.0)
	var sph := SphereMesh.new()
	sph.radius = 0.0019
	sph.height = 0.0022
	sph.radial_segments = 8
	sph.rings = 4

	var bow_beams: Array = []
	if bow_root != null:
		var bow_stack: Array = [bow_root]
		while not bow_stack.is_empty():
			var cur: Node = bow_stack.pop_back()
			if cur is MeshInstance3D:
				var bmi := cur as MeshInstance3D
				if bmi.visible and bmi.mesh != null:
					var ab := bmi.mesh.get_aabb()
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

	var ck_inv := _xf_rel(heli.model, ck_root).affine_inverse()
	var pts: Array[Transform3D] = []

	var arch_defs := [
		{
			z = -3.96, thick_rad = 0.052, thick_z = 0.064, rz_offs = [-0.018, 0.018],
			half = [Vector3(0.000, 3.095, -3.96), Vector3(0.325, 3.058, -3.96), Vector3(0.495, 2.815, -3.96), Vector3(0.525, 2.385, -3.96)],
		},
		{
			z = -3.52, thick_rad = 0.036, thick_z = 0.042, rz_offs = [0.0],
			half = [Vector3(0.000, 3.192, -3.52), Vector3(0.340, 3.182, -3.52), Vector3(0.525, 2.905, -3.52), Vector3(0.545, 2.409, -3.52)],
		},
	]
	for ad in arch_defs:
		var half: Array = ad.half
		var arch_pts: Array[Vector3] = []
		for i in range(half.size() - 1, 0, -1):
			var hp: Vector3 = half[i]
			arch_pts.append(Vector3(-hp.x, hp.y, hp.z))
		for hp in half:
			arch_pts.append(hp)
		var z_a := float(ad.z)
		var tr := float(ad.thick_rad)
		var tz := float(ad.thick_z)
		var rz_offs: Array = ad.rz_offs
		for i in range(arch_pts.size() - 1):
			var a: Vector3 = arch_pts[i]
			var b: Vector3 = arch_pts[i + 1]
			var mid := (a + b) * 0.5
			var n_riv := maxi(4, int(a.distance_to(b) / 0.045))
			var n_in := Vector3(0.0, 2.385, z_a) - mid
			n_in.z = 0.0
			n_in = n_in.normalized()
			for r_i in range(1, n_riv):
				var pt_c := a.lerp(b, float(r_i) / float(n_riv))
				var rp_in := pt_c + n_in * (tr * 0.50 + 0.0004)
				for rz in rz_offs:
					var pt_m := Vector3(rp_in.x, rp_in.y, rp_in.z + float(rz))
					if _is_exposed.call(pt_m):
						pts.append(Transform3D(Basis(), ck_inv * pt_m))
				var rp_aft := pt_c + n_in * (tr * 0.24) + Vector3(0.0, 0.0, tz * 0.50 + 0.0004)
				if _is_exposed.call(rp_aft):
					pts.append(Transform3D(Basis(), ck_inv * rp_aft))

	if pts.is_empty():
		return
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = sph
	mm.instance_count = pts.size()
	for i in range(pts.size()):
		mm.set_instance_transform(i, pts[i])
	var mmi := MultiMeshInstance3D.new()
	mmi.name = "Mi35_BowRivets"
	mmi.multimesh = mm
	mmi.material_override = rivet_mat
	mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	ck_root.add_child(mmi)


func _bind_controls() -> void:
	var sw_cids := ["msvc", "mpL", "mfcL", "mfcR", "batt", "mgenL", "mgenR", "dome", "nav", "mbeacon", "ldg", "mhyd"]
	for cid in sw_cids:
		var nd := _find_node(ck_root, "Mi35_Sw_%s" % cid)
		if nd != null:
			var g := _find_node(ck_root, "Mi35_Guard_%s" % cid)
			sw_nodes[cid] = {
				node = nd,
				base_rot = nd.rotation,
				guard = g,
				guard_base = g.rotation if g != null else Vector3.ZERO,
			}

	for bid in ["mapuS", "mapuX", "mstart", "mabort"]:
		var bn := _find_node(ck_root, "Mi35_Btn_%s" % bid)
		if bn != null:
			btn_nodes[bid] = {node = bn, base_pos = bn.position}

	knob_sel = _find_node(ck_root, "Mi35_StartSelKnob")
	if knob_sel != null:
		knob_sel_base = knob_sel.rotation

	for tag in ["L", "R"]:
		var cl := _find_node(ck_root, "Mi35_CondLever_%s" % tag)
		if cl != null:
			cond_levers.append({node = cl, base_rot = cl.rotation})

	rbrake_node = _find_node(ck_root, "Mi35_RotorBrakeLever")
	if rbrake_node != null:
		rbrake_base = rbrake_node.rotation
	pbrake_node = _find_node(ck_root, "Mi35_ParkBrakeLever")
	if pbrake_node != null:
		pbrake_base = pbrake_node.rotation
	gear_lever_piv = _find_node(ck_root, "Mi35_GearLever")
	if gear_lever_piv != null:
		gear_lever_base = gear_lever_piv.rotation

	cyc_pivot = _find_node(ck_root, "Mi35_CyclicPivot")
	if cyc_pivot != null:
		cyc_base = cyc_pivot.rotation
	col_pivot = _find_node(ck_root, "Mi35_CollectivePivot")
	if col_pivot != null:
		col_base = col_pivot.rotation
	twist_pivot = _find_node(ck_root, "Mi35_TwistGripPivot")
	if twist_pivot != null:
		twist_base = twist_pivot.rotation
	ped_l = _find_node(ck_root, "Mi35_Pedal_L")
	if ped_l != null:
		ped_l_base = ped_l.position
	ped_r = _find_node(ck_root, "Mi35_Pedal_R")
	if ped_r != null:
		ped_r_base = ped_r.position


func _build_panel_vp(heli: GlbHeli, key: String, anchor: Node3D, w_m: float, h_m: float, drawer: Control, mfd_l_uv: Vector4, mfd_r_uv: Vector4) -> void:
	if anchor == null:
		return
	var vp := SubViewport.new()
	vp.name = "Mi35_VP_%s" % key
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
	sm.set_shader_parameter("night_nvg_energy", 0.0)
	sm.set_shader_parameter("mfd_brightness", 1.12)
	sm.set_shader_parameter("mfd_l_uv", mfd_l_uv)
	sm.set_shader_parameter("mfd_r_uv", mfd_r_uv)
	heli.panel_mats.append(sm)

	var qm := QuadMesh.new()
	qm.size = Vector2(w_m, h_m)
	var mi := MeshInstance3D.new()
	mi.name = "Mi35_PanelQuad_%s" % key
	mi.mesh = qm
	mi.material_override = sm
	mi.position = Vector3(0.0, 0.0, -0.0020)
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	anchor.add_child(mi)

	_panel_vps[key] = {vp = vp, drawer = drawer, mat = sm, last_hash = "", last_t = -10.0}


func _register_hitboxes(heli: GlbHeli, anc_f: Node3D, anc_g: Node3D, anc_l: Node3D, anc_r: Node3D, anc_o: Node3D) -> void:
	if anc_f != null:
		# Dual MFI-10-6M Glass MFDs + 3 Standby Dials + Annunciator Strip
		heli.hit("mMfdL", Vector3(0.220, 0.210, 0.044), -0.204, 0.004, 0.012, anc_f)
		heli.hit("mMfdR", Vector3(0.220, 0.210, 0.044),  0.204, 0.004, 0.012, anc_f)
		heli.hit("mAi",   Vector3(0.072, 0.072, 0.036),  0.000, 0.088, 0.012, anc_f)
		heli.hit("mAsi",  Vector3(0.068, 0.068, 0.036),  0.000,-0.002, 0.012, anc_f)
		heli.hit("mAlt",  Vector3(0.068, 0.068, 0.036),  0.000,-0.088, 0.012, anc_f)
		heli.hit("mAnn",  Vector3(0.624, 0.032, 0.032),  0.000, 0.172, 0.012, anc_f)

	if anc_g != null:
		var gl := Mi35Panels.gear_layout()
		var lpos: Vector2 = gl.lever
		heli.hit("mGear", Vector3(0.052, 0.082, 0.052), lpos.x, lpos.y, 0.028, anc_g)

	if anc_l != null:
		var ll := Mi35Panels.left_layout()
		for b in ll.buttons:
			heli.hit(str(b.id), Vector3(0.040, 0.040, 0.034), float(b.x), float(b.y), 0.014, anc_l)
		heli.hit("msel", Vector3(0.046, 0.046, 0.038), 0.012, 0.276, 0.016, anc_l)
		for sw in ll.switches:
			if not str(sw.id).begins_with("decor"):
				heli.hit(str(sw.id), Vector3(0.040, 0.052, 0.046), float(sw.x), float(sw.y), 0.018, anc_l)
		heli.hit("mApuT", Vector3(0.050, 0.050, 0.034), -0.068, 0.372, 0.012, anc_l)
		heli.hit("mApuP", Vector3(0.050, 0.050, 0.034), -0.068, 0.298, 0.012, anc_l)

	if ck_root != null:
		heli.hit("mcondL",  Vector3(0.026, 0.048, 0.052), -0.345,  0.012, -0.030, ck_root)
		heli.hit("mcondR",  Vector3(0.026, 0.048, 0.052), -0.305,  0.012, -0.030, ck_root)
		heli.hit("mpbrake", Vector3(0.068, 0.110, 0.088),  0.275,  0.004, -0.575, ck_root)
		heli.hit("coll",    Vector3(0.048, 0.048, 0.320), -0.220, -0.120, -0.220, ck_root)
		heli.hit("twist",   Vector3(0.052, 0.052, 0.110), -0.220, -0.120, -0.450, ck_root)
		heli.hit("cyc",     Vector3(0.120, 0.400, 0.120),  0.000,  0.120, -0.220, ck_root)
		heli.hit("ped",     Vector3(0.420, 0.160, 0.120),  0.000, -0.140, -0.590, ck_root)

	if anc_r != null:
		var rl := Mi35Panels.right_layout()
		for sw in rl.switches:
			if not str(sw.id).begins_with("decor"):
				heli.hit(str(sw.id), Vector3(0.040, 0.052, 0.046), float(sw.x), float(sw.y), 0.018, anc_r)
		for g in rl.gauges:
			if str(g.id) in ["mVolt", "mMgb"]:
				heli.hit(str(g.id), Vector3(0.050, 0.050, 0.034), float(g.x), float(g.y), 0.012, anc_r)

	if anc_o != null:
		heli.hit("mhyd",   Vector3(0.048, 0.056, 0.046), -0.165, -0.008, 0.018, anc_o)
		heli.hit("rbrake", Vector3(0.056, 0.096, 0.084),  0.170, -0.008, 0.032, anc_o)


func _setup_lighting(heli: GlbHeli) -> void:
	if ck_root == null:
		return
	for old_l in [heli.dome_light, heli.ck_panel_light, heli.ck_fill_light]:
		if old_l != null and is_instance_valid(old_l):
			if old_l.get_parent() != null:
				old_l.get_parent().remove_child(old_l)
			old_l.queue_free()

	_dome_light = OmniLight3D.new()
	_dome_light.name = "Mi35_DomeLight"
	_dome_light.position = Vector3(0.0, 0.72, -0.10)
	_dome_light.omni_range = 2.6
	_dome_light.omni_attenuation = 1.25
	_dome_light.shadow_enabled = false
	_dome_light.light_energy = 0.0
	_dome_light.light_color = Color(0.95, 0.97, 1.0)
	ck_root.add_child(_dome_light)

	_panel_light = OmniLight3D.new()
	_panel_light.name = "Mi35_PanelNvgLight"
	_panel_light.position = Vector3(0.0, 0.36, -0.48)
	_panel_light.omni_range = 1.8
	_panel_light.omni_attenuation = 1.35
	_panel_light.shadow_enabled = false
	_panel_light.light_energy = 0.0
	_panel_light.light_color = Color(0.95, 0.97, 1.0)
	ck_root.add_child(_panel_light)

	_fill_light = OmniLight3D.new()
	_fill_light.name = "Mi35_ConsoleFillLight"
	_fill_light.position = Vector3(0.0, 0.12, -0.18)
	_fill_light.omni_range = 2.2
	_fill_light.omni_attenuation = 1.4
	_fill_light.shadow_enabled = false
	_fill_light.light_energy = 0.0
	_fill_light.light_color = Color(0.95, 0.97, 1.0)
	ck_root.add_child(_fill_light)

	heli.dome_light = _dome_light
	heli.ck_panel_light = _panel_light
	heli.ck_fill_light = _fill_light


func animate(heli: GlbHeli, sim: Sim, dt: float) -> void:
	if ck_root == null or sim == null:
		return
	var S: Dictionary = sim.S
	var el: bool = bool(S.get("elec", false))
	var k := 1.0 if dt <= 0.0 else clampf(dt * 14.0, 0.0, 1.0)
	_front_time += maxf(0.0, dt)

	# 1. Switch toggles & red guards
	var fcock: Array = S.get("fcock", [false, false])
	var sw_states := {
		"msvc": bool(S.get("svc", false)),
		"mpL": bool(S.get("pL", false)),
		"mfcL": bool(fcock[0]),
		"mfcR": bool(fcock[1]),
		"batt": bool(S.get("batt", false)),
		"mgenL": bool(S.get("genL", false)),
		"mgenR": bool(S.get("genR", false)),
		"dome": bool(S.get("dome", false)),
		"nav": bool(S.get("nav", false)),
		"mbeacon": bool(S.get("beacon", false)),
		"ldg": bool(S.get("ldg", false)),
		"mhyd": bool(S.get("hyd", false)),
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
		"mapuS": bool(apu.get("start", false)),
		"mapuX": false,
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

	# 3. Condition levers (0=STOP, 1=IDLE, 2=AUTO/FLIGHT), Rotor Brake & Parking Brake
	var cond: Array = S.get("cond", [0, 0])
	for i in range(mini(2, cond_levers.size())):
		var cd: Dictionary = cond_levers[i]
		var cl: Node3D = cd.node
		var b_rot: Vector3 = cd.base_rot
		var pos_i := int(cond[i])
		var targ := 0.42 if pos_i == 0 else (0.02 if pos_i == 1 else -0.44)
		cl.rotation.x = lerpf(cl.rotation.x, b_rot.x + targ, k)

	if rbrake_node != null:
		rbrake_node.rotation.x = lerpf(rbrake_node.rotation.x, rbrake_base.x + (-0.55 if bool(S.get("rbrake", false)) else 0.08), k)
	if pbrake_node != null:
		pbrake_node.rotation.x = lerpf(pbrake_node.rotation.x, pbrake_base.x + (-0.48 if bool(S.get("pbrake", false)) else 0.08), k)
	if gear_lever_piv != null:
		var gs := float(heli.gear_state)
		var targ := lerpf(0.48, -0.48, clampf(gs, 0.0, 1.0))
		var targ_b := Basis.from_euler(gear_lever_base) * Basis(Vector3.RIGHT, targ)
		gear_lever_piv.transform.basis = gear_lever_piv.transform.basis.slerp(targ_b, k)

	# 4. Flight Controls (Cyclic, Collective, Twist Grip, Pedals)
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

	# 5. Lamps, NVG Emerald-Green Night Lighting & Shader Uniforms (cold & dark gated)
	var batt := bool(S.get("batt", false))
	var pwr := el or batt
	var night := bool(S.get("dome", false)) and pwr
	var nvg_col := Color("3ee07a")
	var day_col := Color(0.95, 0.97, 1.0)

	if _dome_light != null:
		_dome_light.light_color = nvg_col if night else day_col
		_dome_light.light_energy = 0.64 if night else 0.0
	if _panel_light != null:
		_panel_light.light_color = nvg_col if night else day_col
		_panel_light.light_energy = 0.45 if night else (0.14 if pwr else 0.0)
	if _fill_light != null:
		_fill_light.light_color = nvg_col if night else day_col
		_fill_light.light_energy = (0.035 if night else 0.24) if pwr else 0.0

	var nvg_em := 0.72 if night else 0.0
	var bl_e := 0.06 if (pwr and not night) else 0.0
	var mfd_brt := 0.76 if night else (1.14 if el else (0.40 if batt else 0.0))
	for pk in _panel_vps:
		var pd: Dictionary = _panel_vps[pk]
		var sm: ShaderMaterial = pd.mat
		sm.set_shader_parameter("night_nvg_energy", nvg_em)
		sm.set_shader_parameter("backlight_energy", bl_e)
		sm.set_shader_parameter("mfd_brightness", mfd_brt)
		var dr: Control = pd.drawer
		if "sim_ref" in dr:
			dr.sim_ref = sim

	var cyr_e := 0.34 if night else 0.0
	for bm in _blender_panel_mats:
		(bm as StandardMaterial3D).emission = nvg_col
		(bm as StandardMaterial3D).emission_energy_multiplier = cyr_e

	var btn_active := el and (bool(apu.get("start", false)) or bool(sel_eng.get("start", false)))
	var btn_g_e := 0.90 if btn_active else (0.25 if pwr else 0.0)
	var btn_r_e := 0.25 if pwr else 0.0
	for bgm in _btn_green_mats:
		(bgm as StandardMaterial3D).emission_energy_multiplier = btn_g_e
	for brm in _btn_red_mats:
		(brm as StandardMaterial3D).emission_energy_multiplier = btn_r_e
	for emd in _emissive_std_mats:
		var sm: StandardMaterial3D = emd.mat
		sm.emission_energy_multiplier = float(emd.base_energy) if pwr else 0.0

	if reticle_mat != null:
		reticle_mat.emission_energy_multiplier = (1.1 if night else 1.8) if el else 0.0
	_set_lamp("Mi35_Lamp_Autopusk", el and bool(apu.get("on", false)), nvg_col, 1.4)
	_set_lamp("Mi35_Lamp_SAS", el and bool(S.get("sas", false)), nvg_col, 1.2)
	_set_lamp("Mi35_Lamp_Nvg_L", el and night, nvg_col, 0.9)
	_set_lamp("Mi35_Lamp_Nvg_R", el and night, nvg_col, 0.9)
	_set_lamp("Mi35_DomeLens", el and night, nvg_col, 1.2)

	# 6. Dirty-state SubViewport updates
	_update_panel_if_dirty("front", _hash_front(heli, sim), 0.042)
	_update_panel_if_dirty("gear", _hash_gear(heli, sim), 0.05)
	_update_panel_if_dirty("left", _hash_left(sim), 0.10)
	_update_panel_if_dirty("right", _hash_right(sim), 0.10)
	_update_panel_if_dirty("overhead", _hash_overhead(sim), 0.15)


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
	if h == str(pd.last_hash) and (_front_time - float(pd.last_t)) < 0.8:
		return
	if (_front_time - float(pd.last_t)) < min_dt and key == "front" and h.begins_with(str(pd.last_hash).left(14)):
		return
	pd.last_hash = h
	pd.last_t = _front_time
	var dr: Control = pd.drawer
	var vp: SubViewport = pd.vp
	dr.queue_redraw()
	vp.render_target_update_mode = SubViewport.UPDATE_ONCE


func redraw_panels(_heli: GlbHeli, sim: Sim) -> void:
	for key in _panel_vps:
		var pd: Dictionary = _panel_vps[key]
		pd.last_hash = ""
		var dr: Control = pd.drawer
		if "sim_ref" in dr:
			dr.sim_ref = sim
		if "heli_ref" in dr and _heli != null:
			dr.heli_ref = _heli
		dr.queue_redraw()
		(pd.vp as SubViewport).render_target_update_mode = SubViewport.UPDATE_ONCE


func _hash_front(heli: GlbHeli, sim: Sim) -> String:
	var S: Dictionary = sim.S
	var eu := Sim.euler_yxz(sim.q)
	var eng: Array = S.get("eng", [{}, {}])
	var ng_sum := (float(eng[0].get("ng", 0.0)) if eng.size() > 0 else 0.0) + (float(eng[1].get("ng", 0.0)) if eng.size() > 1 else 0.0)
	var gs := float(heli.gear_state) if heli != null else float(S.get("gear_pos", 1.0 if bool(S.get("gear", false)) else 0.0))
	return "%d|%d|%d|%d|%d|%d|%d|%d|%d|%d|%d|%d|%d|%d|%d|%d" % [
		int(S.get("mfd_l_page", 0)),
		int(S.get("mfd_r_page", 2)),
		1 if bool(S.get("elec", false)) else 0,
		1 if bool(S.get("dome", false)) else 0,
		1 if bool(S.get("sas", false)) else 0,
		1 if bool(S.get("hyd", false)) else 0,
		1 if bool(S.get("pbrake", false)) else 0,
		1 if bool(S.get("rbrake", false)) else 0,
		1 if gs > 0.5 else 0,
		roundi(sim.v.length() * 10.0),
		roundi(sim.p.y * 2.0),
		roundi(eu.z * 50.0),
		roundi(eu.x * 50.0),
		roundi(eu.y * 40.0),
		roundi(sim.Om * 2.0),
		roundi(ng_sum * 10.0),
	]


func _hash_gear(heli: GlbHeli, sim: Sim) -> String:
	var S: Dictionary = sim.S
	var el := bool(S.get("elec", false))
	var gs := float(heli.gear_state) if heli != null else float(S.get("gear_pos", 1.0 if bool(S.get("gear", false)) else 0.0))
	return "%s|%d" % [str(el), roundi(gs * 20.0)]


func _hash_left(sim: Sim) -> String:
	var S: Dictionary = sim.S
	var apu: Dictionary = S.get("apu", {})
	var fcock: Array = S.get("fcock", [false, false])
	return "%d|%d|%d|%d|%d|%d|%d" % [
		1 if bool(S.get("elec", false)) else 0,
		roundi(float(apu.get("n", 0.0)) * 2.0),
		roundi(float(S.get("fuel", 0.0))),
		1 if bool(S.get("svc", false)) else 0,
		1 if bool(S.get("pL", false)) else 0,
		(1 if bool(fcock[0]) else 0) + (2 if bool(fcock[1]) else 0),
		int(S.get("sel", 0)),
	]


func _hash_right(sim: Sim) -> String:
	var S: Dictionary = sim.S
	return "%d|%d|%d|%d|%d|%d|%d|%d" % [
		1 if bool(S.get("elec", false)) else 0,
		1 if bool(S.get("batt", false)) else 0,
		1 if bool(S.get("genL", false)) else 0,
		1 if bool(S.get("genR", false)) else 0,
		1 if bool(S.get("nav", false)) else 0,
		1 if bool(S.get("ldg", false)) else 0,
		1 if bool(S.get("dome", false)) else 0,
		roundi(float(S.get("volts", 0.0)) * 10.0),
	]


func _hash_overhead(sim: Sim) -> String:
	var S: Dictionary = sim.S
	return "%d|%d" % [
		1 if bool(S.get("hyd", false)) else 0,
		1 if bool(S.get("rbrake", false)) else 0,
	]
