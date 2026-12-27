class_name R22Cockpit
## Godot 4.4.1 Forward+ integration for the Robinson R22 Beta II (CC-AOP) cockpit & glazing.
## Attached automatically by GlbHeli._build_cockpit() via class_name lookup.

const R22PanelsCls := preload("res://scripts/r22_panels.gd")
const PANEL_SHADER := preload("res://shaders/cockpit/robinson_panel.gdshader")
const AMBER_NIGHT := Color("ffb866")
const DAY_LIGHT := Color(0.95, 0.97, 1.0)
const PS := 1600.0

var ck_root: Node3D
var sw_nodes: Dictionary = {}
var key_barrel: Node3D
var key_base: Vector3
var mix_knob: Node3D
var mix_base: Vector3
var carb_knob: Node3D
var carb_base: Vector3
var fuel_valve: Node3D
var fuel_base: Vector3
var rbrake_t: Node3D
var rbrake_base: Vector3

var cyc_pivot: Node3D
var cyc_base: Vector3
var col_pivot: Node3D
var col_base: Vector3
var twist_pivot: Node3D
var twist_base: Vector3
var ped_l: Node3D
var ped_l_base: Vector3
var ped_r: Node3D
var ped_r_base: Vector3

var _panel_vps: Dictionary = {}
var _blender_panel_mats: Array = []
var _dome_lens_mats: Array = []
var _light_dome: OmniLight3D
var _light_panel: OmniLight3D
var _light_ped: OmniLight3D
var _anim_t: float = 0.0


static func build(heli: HeliBase) -> RefCounted:
	var ck = (load("res://scripts/r22_cockpit.gd") as GDScript).new()
	ck._setup(heli)
	return ck


func _setup(heli: HeliBase) -> void:
	if heli == null or heli.model == null:
		return

	# Remove legacy fallback lights before installing R22 lighting rig
	for old_l in [heli.dome_light, heli.ck_panel_light, heli.ck_fill_light]:
		if old_l != null and is_instance_valid(old_l):
			if old_l.get_parent() != null:
				old_l.get_parent().remove_child(old_l)
			old_l.queue_free()
	heli.dome_light = null
	heli.ck_panel_light = null
	heli.ck_fill_light = null

	ck_root = _find_node(heli.model, "R22_PilotCockpit")
	if ck_root == null:
		return

	_override_materials(heli.model)
	_bind_controls()

	var anc_f := _find_node(ck_root, "R22_PanelAnchor_Front")
	var anc_p := _find_node(ck_root, "R22_PanelAnchor_Pedestal")

	var f_draw := R22PanelsCls.R22FrontPanel.new()
	f_draw.heli = heli
	var p_draw := R22PanelsCls.R22PedestalPanel.new()
	p_draw.heli = heli

	_build_panel_vp(heli, "front", anc_f, R22PanelsCls.FRONT_W, R22PanelsCls.FRONT_H, f_draw)
	_build_panel_vp(heli, "pedestal", anc_p, R22PanelsCls.PED_W, R22PanelsCls.PED_H, p_draw)

	if _panel_vps.has("front"):
		heli.panel_vp = _panel_vps["front"].vp
		heli.GA = R22PanelsCls.gauge_specs()

	_register_hitboxes(heli, anc_f, anc_p)
	_setup_lighting(heli)

	if heli.sim != null:
		animate(heli, heli.sim, 0.0)
		redraw_panels(heli, heli.sim)


func _find_node(root: Node, target: String) -> Node3D:
	if root == null:
		return null
	if root.name == target and root is Node3D:
		return root as Node3D
	var gltf_nm := target.replace(".", "_")
	var st: Array[Node] = [root]
	while not st.is_empty():
		var cur: Node = st.pop_back()
		if cur is Node3D and (cur.name == target or cur.name == gltf_nm):
			return cur as Node3D
		for ch in cur.get_children():
			st.append(ch)
	return null


func _override_materials(root: Node) -> void:
	var seen_panel_mats := {}
	var seen_dome_mats := {}
	var st: Array[Node] = [root]
	while not st.is_empty():
		var cur: Node = st.pop_back()
		if cur is MeshInstance3D:
			var mi := cur as MeshInstance3D
			var nm := mi.name
			if nm.begins_with("R22_CanopyGlass") or nm.begins_with("R22_WindowGlass"):
				var gm := StandardMaterial3D.new()
				gm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
				gm.albedo_color = Color(0.08, 0.12, 0.15, 0.12)
				gm.roughness = 0.04
				gm.metallic = 0.14
				gm.clearcoat_enabled = true
				gm.clearcoat = 1.0
				gm.clearcoat_roughness = 0.03
				gm.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
				gm.cull_mode = BaseMaterial3D.CULL_BACK
				mi.material_override = gm
				mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			elif nm.begins_with("R22_GaugeGlass"):
				var gg := StandardMaterial3D.new()
				gg.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
				gg.albedo_color = Color(0.07, 0.10, 0.12, 0.08)
				gg.roughness = 0.03
				gg.metallic = 0.10
				gg.clearcoat_enabled = true
				gg.clearcoat = 1.0
				gg.clearcoat_roughness = 0.03
				gg.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
				gg.cull_mode = BaseMaterial3D.CULL_BACK
				mi.material_override = gg
				mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			elif nm.begins_with("R22_SunVisor"):
				var vm := StandardMaterial3D.new()
				vm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
				vm.albedo_color = Color(0.04, 0.14, 0.09, 0.44)
				vm.roughness = 0.06
				vm.metallic = 0.0
				vm.clearcoat_enabled = true
				vm.clearcoat = 1.0
				vm.cull_mode = BaseMaterial3D.CULL_DISABLED
				mi.material_override = vm
				mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			elif nm == "R22_DomeLens":
				var dm := StandardMaterial3D.new()
				dm.albedo_color = Color(0.86, 0.86, 0.82)
				dm.roughness = 0.25
				dm.emission_enabled = true
				dm.emission = AMBER_NIGHT
				dm.emission_energy_multiplier = 0.0
				mi.material_override = dm
				if not seen_dome_mats.has(dm.get_instance_id()):
					seen_dome_mats[dm.get_instance_id()] = true
					_dome_lens_mats.append(dm)
			else:
				if mi.mesh != null:
					for si in mi.mesh.get_surface_count():
						var m: Material = mi.get_active_material(si)
						if m is StandardMaterial3D:
							var sm := m as StandardMaterial3D
							if ("CockpitPanels" in sm.resource_name) or (si == 0 and mi.name in ["R22_FrontDashboard", "R22_Pedestal", "R22_Partition"]):
								if not seen_panel_mats.has(sm.get_instance_id()):
									seen_panel_mats[sm.get_instance_id()] = true
									sm.emission_enabled = true
									sm.emission_operator = BaseMaterial3D.EMISSION_OP_MULTIPLY
									sm.emission = AMBER_NIGHT
									sm.emission_energy_multiplier = 0.0
									_blender_panel_mats.append(sm)
		for ch in cur.get_children():
			st.append(ch)


func _bind_controls() -> void:
	for sw in R22PanelsCls.front_switch_specs():
		var cid: String = sw.id
		var nd := _find_node(ck_root, "R22_Sw_%s" % cid)
		if nd != null:
			var g := _find_node(ck_root, "R22_Guard_%s" % cid)
			sw_nodes[cid] = {
				node = nd,
				base_rot = nd.rotation,
				guard = g,
				guard_base = g.rotation if g != null else Vector3.ZERO,
			}

	key_barrel = _find_node(ck_root, "R22_KeyBarrel")
	if key_barrel != null:
		key_base = key_barrel.rotation
	mix_knob = _find_node(ck_root, "R22_MixKnob")
	if mix_knob != null:
		mix_base = mix_knob.position
	carb_knob = _find_node(ck_root, "R22_CarbKnob")
	if carb_knob != null:
		carb_base = carb_knob.position
	fuel_valve = _find_node(ck_root, "R22_FuelValve")
	if fuel_valve != null:
		fuel_base = fuel_valve.rotation
	rbrake_t = _find_node(ck_root, "R22_RotorBrakeT")
	if rbrake_t != null:
		rbrake_base = rbrake_t.position

	cyc_pivot = _find_node(ck_root, "R22_CyclicPivot")
	if cyc_pivot != null:
		cyc_base = cyc_pivot.rotation
	col_pivot = _find_node(ck_root, "R22_CollectivePivot")
	if col_pivot != null:
		col_base = col_pivot.rotation
	twist_pivot = _find_node(ck_root, "R22_TwistGripPivot")
	if twist_pivot != null:
		twist_base = twist_pivot.rotation
	ped_l = _find_node(ck_root, "R22_Pedal_L")
	if ped_l != null:
		ped_l_base = ped_l.position
	ped_r = _find_node(ck_root, "R22_Pedal_R")
	if ped_r != null:
		ped_r_base = ped_r.position


func _build_panel_vp(heli: HeliBase, key: String, anchor: Node3D, w_m: float, h_m: float, drawer: Control) -> void:
	if anchor == null:
		return
	var vp := SubViewport.new()
	vp.name = "R22_VP_%s" % key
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
	sm.set_shader_parameter("grain_scale", Vector2(maxf(12.0, w_m * 42.0), maxf(12.0, h_m * 42.0)))
	sm.set_shader_parameter("emission_base", 0.0)
	sm.set_shader_parameter("backlight_tint", AMBER_NIGHT)
	sm.set_shader_parameter("night_tint", AMBER_NIGHT)
	sm.set_shader_parameter("backlight_energy", 0.0)
	sm.set_shader_parameter("night_energy", 0.0)
	heli.panel_mats.append(sm)

	var qm := QuadMesh.new()
	qm.size = Vector2(w_m, h_m)
	var mi := MeshInstance3D.new()
	mi.name = "R22_PanelQuad_%s" % key
	mi.mesh = qm
	mi.material_override = sm
	mi.position = Vector3(0.0, 0.0, -0.0020)
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	anchor.add_child(mi)

	_panel_vps[key] = {vp = vp, drawer = drawer, mat = sm, last_hash = "", last_t = -10.0}


func _register_hitboxes(heli: HeliBase, anc_f: Node3D, anc_p: Node3D) -> void:
	if anc_f != null:
		for g in R22PanelsCls.gauge_specs():
			var d_sz := float(g.r) * 2.08
			heli.hit(str(g.id), Vector3(d_sz, d_sz, 0.026), float(g.x), float(g.y), 0.012, anc_f)
		heli.hit("ann", Vector3(0.436, 0.024, 0.026), 0.0, 0.146, 0.012, anc_f)
		for sw in R22PanelsCls.front_switch_specs():
			heli.hit(str(sw.id), Vector3(0.032, 0.044, 0.042), float(sw.x), float(sw.y), 0.020, anc_f)
		heli.hit("key", Vector3(0.042, 0.042, 0.042), 0.204, -0.114, 0.020, anc_f)

	if anc_p != null:
		heli.hit("mix", Vector3(0.054, 0.046, 0.048), -0.062, -0.102, 0.024, anc_p)
		heli.hit("carb", Vector3(0.054, 0.046, 0.048), 0.062, -0.102, 0.024, anc_p)
		heli.hit("fuelV", Vector3(0.054, 0.046, 0.044), -0.062, -0.146, 0.022, anc_p)
		heli.hit("rbrake", Vector3(0.054, 0.046, 0.052), 0.062, -0.146, 0.026, anc_p)

	if ck_root != null:
		heli.hit("cyc", Vector3(0.06, 0.09, 0.05), 0.20, 0.175, -0.20, ck_root)
		heli.hit("coll", Vector3(0.06, 0.06, 0.22), -0.02, -0.18, -0.14, ck_root)
		heli.hit("twist", Vector3(0.06, 0.06, 0.12), -0.02, -0.18, -0.35, ck_root)
		heli.hit("ped", Vector3(0.22, 0.12, 0.12), 0.29, -0.22, -0.58, ck_root)


func _setup_lighting(heli: HeliBase) -> void:
	if ck_root == null:
		return

	_light_dome = OmniLight3D.new()
	_light_dome.name = "R22_DomeLight"
	_light_dome.position = Vector3(0.0, 0.78, -0.08)
	_light_dome.omni_range = 2.4
	_light_dome.omni_attenuation = 1.5
	_light_dome.shadow_enabled = false
	_light_dome.light_color = AMBER_NIGHT
	_light_dome.light_energy = 0.0
	ck_root.add_child(_light_dome)

	_light_panel = OmniLight3D.new()
	_light_panel.name = "R22_PanelLight"
	_light_panel.position = Vector3(0.02, 0.34, -0.44)
	_light_panel.omni_range = 1.1
	_light_panel.omni_attenuation = 1.8
	_light_panel.shadow_enabled = false
	_light_panel.light_color = AMBER_NIGHT
	_light_panel.light_energy = 0.0
	ck_root.add_child(_light_panel)

	_light_ped = OmniLight3D.new()
	_light_ped.name = "R22_PedLight"
	_light_ped.position = Vector3(0.04, 0.08, -0.38)
	_light_ped.omni_range = 1.0
	_light_ped.omni_attenuation = 1.8
	_light_ped.shadow_enabled = false
	_light_ped.light_color = AMBER_NIGHT
	_light_ped.light_energy = 0.0
	ck_root.add_child(_light_ped)

	heli.dome_light = _light_dome
	heli.ck_panel_light = _light_panel
	heli.ck_fill_light = _light_ped


func animate(heli: HeliBase, sim: Sim, dt: float) -> void:
	if ck_root == null or sim == null:
		return
	var S: Dictionary = sim.S
	var C: Dictionary = sim.C
	var k := 1.0 if dt <= 0.0 else clampf(dt * 14.0, 0.0, 1.0)
	_anim_t += maxf(0.0, dt)

	# 1. 9 toggle switches + red guard on clutch (rotate in local panel frame)
	for cid in sw_nodes:
		var d: Dictionary = sw_nodes[cid]
		var on := bool(S.get(cid, false))
		var nd: Node3D = d.node
		var brot: Vector3 = d.base_rot
		var targ_b := Basis.from_euler(brot) * Basis(Vector3.RIGHT, -0.52 if on else 0.52)
		nd.transform.basis = nd.transform.basis.slerp(targ_b, k)
		if d.guard != null:
			var g: Node3D = d.guard
			var gbase: Vector3 = d.guard_base
			var g_b := Basis.from_euler(gbase) * Basis(Vector3.RIGHT, -1.05 if on else 0.0)
			g.transform.basis = g.transform.basis.slerp(g_b, k)

	# 2. Ignition key & pedestal controls (respecting Front/Pedestal tilt basis)
	if key_barrel != null:
		var kv := float(S.get("key", 0))
		var kb := Basis.from_euler(key_base) * Basis(Vector3.BACK, (kv - 2.0) * 0.52)
		key_barrel.transform.basis = key_barrel.transform.basis.slerp(kb, k)
	if mix_knob != null:
		var mx := bool(S.get("mix", false))
		var dir_m := Basis.from_euler(mix_knob.rotation).z.normalized()
		mix_knob.position = mix_knob.position.lerp(mix_base + dir_m * (0.0 if mx else 0.030), k)
	if carb_knob != null:
		var cb := float(S.get("carb", 0.0))
		var dir_c := Basis.from_euler(carb_knob.rotation).z.normalized()
		carb_knob.position = carb_knob.position.lerp(carb_base + dir_c * (cb * 0.030), k)
	if fuel_valve != null:
		var fv := bool(S.get("fuelV", false))
		var f_b := Basis.from_euler(fuel_base) * Basis(Vector3.BACK, 0.0 if fv else -PI * 0.5)
		fuel_valve.transform.basis = fuel_valve.transform.basis.slerp(f_b, k)
	if rbrake_t != null:
		var rb := bool(S.get("rbrake", false))
		var dir_r := Basis.from_euler(rbrake_t.rotation).z.normalized()
		rbrake_t.position = rbrake_t.position.lerp(rbrake_base + dir_r * (0.028 if rb else 0.0), k)

	# 3. Flight controls (T-bar cyclic, dual collective + throttle twist grip, dual pedals)
	if cyc_pivot != null:
		cyc_pivot.rotation.x = cyc_base.x + float(C.get("cy", 0.0)) * 0.22
		cyc_pivot.rotation.z = cyc_base.z - float(C.get("cx", 0.0)) * 0.22
	if col_pivot != null:
		col_pivot.rotation.x = col_base.x + (float(C.get("coll", 0.0)) - 0.35) * 0.32
	if twist_pivot != null:
		twist_pivot.rotation.z = twist_base.z - float(S.get("thr", S.get("twist", 0.0))) * 0.58
	if ped_l != null:
		ped_l.position.z = ped_l_base.z - float(C.get("ped", 0.0)) * 0.045
	if ped_r != null:
		ped_r.position.z = ped_r_base.z + float(C.get("ped", 0.0)) * 0.045

	# 4. Warm Amber (#ffb866) Night Lighting & Cold-and-Dark Invariant
	var batt := bool(S.get("batt", false))
	var elec := bool(S.get("elec", false))
	var pwr := batt or elec
	var dome := bool(S.get("dome", false))
	var night := pwr and dome

	if _light_dome != null:
		_light_dome.light_color = AMBER_NIGHT if night else DAY_LIGHT
		_light_dome.light_energy = 0.40 if night else 0.0
	if _light_panel != null:
		_light_panel.light_color = AMBER_NIGHT if night else DAY_LIGHT
		_light_panel.light_energy = 0.27 if night else (0.12 if pwr else 0.0)
	if _light_ped != null:
		_light_ped.light_color = AMBER_NIGHT if night else DAY_LIGHT
		_light_ped.light_energy = (0.032 if night else 0.10) if pwr else 0.0

	var night_em := 0.52 if night else 0.0
	var bl_e := 0.45 if night else (0.08 if pwr else 0.0)
	for pk in _panel_vps:
		var pd: Dictionary = _panel_vps[pk]
		var sm: ShaderMaterial = pd.mat
		sm.set_shader_parameter("emission_base", 0.0)
		sm.set_shader_parameter("backlight_energy", bl_e)
		sm.set_shader_parameter("night_energy", night_em)

	var bl_pan_em := 0.28 if night else 0.0
	for bm in _blender_panel_mats:
		(bm as StandardMaterial3D).emission = AMBER_NIGHT
		(bm as StandardMaterial3D).emission_energy_multiplier = bl_pan_em

	for dm in _dome_lens_mats:
		(dm as StandardMaterial3D).emission = AMBER_NIGHT
		(dm as StandardMaterial3D).emission_energy_multiplier = 0.90 if night else 0.0

	# 5. Dirty-state SubViewport updates (UPDATE_ONCE)
	_update_panel_if_dirty("front", sim, 0.045)
	_update_panel_if_dirty("pedestal", sim, 0.090)


func _update_panel_if_dirty(key: String, sim: Sim, min_dt: float) -> void:
	if not _panel_vps.has(key):
		return
	var pd: Dictionary = _panel_vps[key]
	var dr: Control = pd.drawer
	var h := ""
	if dr.has_method("compute_dirty_key"):
		h = str(dr.call("compute_dirty_key", sim))
	if h == str(pd.last_hash) and (_anim_t - float(pd.last_t)) < 0.8:
		return
	if (_anim_t - float(pd.last_t)) < min_dt and str(pd.last_hash) != "":
		return
	pd.last_hash = h
	pd.last_t = _anim_t
	dr.queue_redraw()
	(pd.vp as SubViewport).render_target_update_mode = SubViewport.UPDATE_ONCE


func redraw_panels(_heli: HeliBase, sim: Sim) -> void:
	for key in _panel_vps:
		var pd: Dictionary = _panel_vps[key]
		pd.last_hash = ""
		var dr: Control = pd.drawer
		if dr.has_method("compute_dirty_key") and sim != null:
			pd.last_hash = str(dr.call("compute_dirty_key", sim))
		dr.queue_redraw()
		(pd.vp as SubViewport).render_target_update_mode = SubViewport.UPDATE_ONCE
