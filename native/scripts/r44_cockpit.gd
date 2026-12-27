## R44 Raven II Cockpit Controller — binds r44.glb PBR cockpit geometry, 2 UPDATE_ONCE MSAA_2X
## SubViewports (16-dial analog panel + Garmin avionics pedestal) via robinson_panel.gdshader,
## glass/visor clearcoat overrides, warm amber night lighting, animated flight controls & hitboxes.
class_name R44Cockpit
extends RefCounted

const PanelsCls := preload("res://scripts/r44_panels.gd")
const PS := PanelsCls.DEFAULT_PS
const PANEL_SHADER := preload("res://shaders/cockpit/robinson_panel.gdshader")
const AMBER_TINT := Color("ffb866")
const DAY_COL := Color(0.95, 0.97, 1.0)
const SW_IDS := ["clutch", "batt", "alt", "avion", "gov", "strobe", "nav", "ldg", "dome"]

var ck_root: Node3D
var anc_f: Node3D
var anc_p: Node3D

var sw_nodes: Dictionary = {}       # id -> {node: Node3D, led_mat: StandardMaterial3D}
var guard_clutch: Node3D
var key_barrel: Node3D
var mix_knob: Node3D
var mix_base_z := 0.014
var carb_knob: Node3D
var carb_base_z := 0.014
var fuel_valve: Node3D
var rbrake_node: Node3D
var rbrake_base_z := 0.014

var cyc_pivot: Node3D
var cyc_base := Vector3.ZERO
var col_pivot: Node3D
var col_base := Vector3.ZERO
var twist_pivot: Node3D
var twist_base := Vector3.ZERO
var ped_l: Node3D
var ped_l_base := Vector3.ZERO
var ped_r: Node3D
var ped_r_base := Vector3.ZERO

var _panel_vps: Dictionary = {}     # "front" | "ped" -> {vp, drawer, mat, last_hash, last_t}
var _blender_panel_mats: Array = []
var _dome_lens_mat: StandardMaterial3D
var _dome_light: OmniLight3D
var _panel_light: OmniLight3D
var _fill_light: OmniLight3D

var _sw_ang: Dictionary = {}
var _guard_ang := -0.06
var _key_ang := 0.0
var _mix_z := 0.014
var _carb_z := 0.014
var _fuel_ang := 0.0
var _rbrake_z := 0.014
var _first_frame := true
var _anim_t := 0.0


static func build(heli: HeliBase) -> RefCounted:
	var c := new()
	if c._setup(heli):
		return c
	return null


func _find_node(root: Node, target: String) -> Node3D:
	if root == null:
		return null
	if root.name == target and root is Node3D:
		return root as Node3D
	for ch in root.get_children():
		var f := _find_node(ch, target)
		if f != null:
			return f
	return null


func _collect_meshes(root: Node, out: Array[MeshInstance3D]) -> void:
	if root == null:
		return
	if root is MeshInstance3D:
		out.append(root as MeshInstance3D)
	for ch in root.get_children():
		_collect_meshes(ch, out)


func _setup(heli: HeliBase) -> bool:
	if heli == null or heli.model == null:
		return false
	ck_root = _find_node(heli.model, "R44_PilotCockpit")
	if ck_root == null:
		return false

	HeliBase._ensure_cockpit_assets()
	anc_f = _find_node(ck_root, "R44_PanelAnchor_Front")
	anc_p = _find_node(ck_root, "R44_PanelAnchor_Pedestal")

	# Clear any pre-existing hits from earlier placeholder init before registering exact GLB hitboxes
	if not heli.hits.is_empty():
		for h in heli.hits:
			var hn: Variant = h.get("node", h.get("n"))
			if hn != null and is_instance_valid(hn):
				(hn as Node).queue_free()
		heli.hits.clear()

	_override_glass_and_materials(heli)
	_bind_controls()

	# 2 UPDATE_ONCE MSAA_2X SubViewports + robinson_panel.gdshader
	var gauges_arr := PanelsCls.front_gauges()
	var f_drawer := PanelsCls.R44FrontPanel.new(heli.sim, PS, gauges_arr)
	var f_vp := _build_panel_vp(heli, "front", anc_f, PanelsCls.FRONT_W, PanelsCls.FRONT_H, f_drawer)
	var p_drawer := PanelsCls.R44PedestalPanel.new(heli.sim, PS)
	var p_vp := _build_panel_vp(heli, "ped", anc_p, PanelsCls.PED_W, PanelsCls.PED_H, p_drawer)

	# Wire public R44 / HeliBase panel & gauge metadata for ui.gd:_gauge_guide() ('M' Flight Manual)
	if "panel_vp" in heli:
		heli.set("panel_vp", f_vp)
	if "ped_vp" in heli:
		heli.set("ped_vp", p_vp)
	if "GA" in heli:
		heli.set("GA", gauges_arr)
	if "pdraw" in heli:
		heli.set("pdraw", null)

	_setup_lights(heli)
	_register_hitboxes(heli)

	# Guarantee cold-and-dark unpowered invariant from frame 0
	animate(heli, heli.sim, 0.0)
	redraw_panels(heli, heli.sim)
	return true


func _override_glass_and_materials(heli: HeliBase) -> void:
	var all_meshes: Array[MeshInstance3D] = []
	_collect_meshes(heli.model, all_meshes)

	var seen_panel_mats := {}
	for mi in all_meshes:
		var mname := mi.name
		if mname.begins_with("R44_WindowGlass"):
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			var mat := _ensure_unique_std_mat(mi)
			if mat != null:
				mat.albedo_color = Color(0.14, 0.22, 0.28, 0.12)
				mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
				mat.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
				mat.roughness = 0.035
				mat.metallic = 0.18
				mat.clearcoat_enabled = true
				mat.clearcoat = 1.0
				mat.clearcoat_roughness = 0.03
				mat.cull_mode = BaseMaterial3D.CULL_BACK
			continue

		if mname.begins_with("R44_GaugeGlass"):
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			var mat := _ensure_unique_std_mat(mi)
			if mat != null:
				mat.albedo_color = Color(0.76, 0.86, 0.88, 0.08)
				mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
				mat.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
				mat.roughness = 0.04
				mat.metallic = 0.10
				mat.clearcoat_enabled = true
				mat.clearcoat = 1.0
				mat.clearcoat_roughness = 0.03
				mat.cull_mode = BaseMaterial3D.CULL_BACK
			continue

		if mname.begins_with("R44_SunVisor"):
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			var mat := _ensure_unique_std_mat(mi)
			if mat != null:
				mat.albedo_color = Color(0.08, 0.10, 0.13, 0.44)
				mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
				mat.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
				mat.roughness = 0.05
				mat.clearcoat_enabled = true
				mat.clearcoat = 1.0
				mat.cull_mode = BaseMaterial3D.CULL_BACK
			continue

		if mname == "R44_DomeLens":
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			_dome_lens_mat = _ensure_unique_std_mat(mi)
			if _dome_lens_mat != null:
				_dome_lens_mat.emission_enabled = true
				_dome_lens_mat.emission = AMBER_TINT
				_dome_lens_mat.emission_energy_multiplier = 0.0
			continue

		if mname.begins_with("R44_SwLed_"):
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			var lmat := _ensure_unique_std_mat(mi)
			if lmat != null:
				lmat.emission_enabled = true
				lmat.emission_energy_multiplier = 0.0
			continue

		if mi.mesh != null:
			for s in range(mi.mesh.get_surface_count()):
				var mat := mi.get_active_material(s)
				if mat is StandardMaterial3D:
					var sm := mat as StandardMaterial3D
					var rn := sm.resource_name
					if "CockpitPanels" in rn:
						sm.emission_enabled = true
						sm.emission = AMBER_TINT
						sm.emission_operator = BaseMaterial3D.EMISSION_OP_MULTIPLY
						sm.emission_energy_multiplier = 0.0
						if not seen_panel_mats.has(sm):
							seen_panel_mats[sm] = true
							_blender_panel_mats.append(sm)
							heli.panel_mats.append(sm)
					elif "R44_Glass" in rn:
						mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
						sm.albedo_color = Color(0.14, 0.22, 0.28, 0.12)
						sm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
						sm.roughness = 0.035
						sm.clearcoat_enabled = true
						sm.clearcoat = 1.0
						sm.clearcoat_roughness = 0.03
					elif "R44_GaugeGlass" in rn:
						mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
						sm.albedo_color = Color(0.76, 0.86, 0.88, 0.08)
						sm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
						sm.roughness = 0.04
						sm.clearcoat_enabled = true
						sm.clearcoat = 1.0
						sm.clearcoat_roughness = 0.03


func _ensure_unique_std_mat(mi: MeshInstance3D) -> StandardMaterial3D:
	if mi == null or mi.mesh == null or mi.mesh.get_surface_count() == 0:
		return null
	var src := mi.get_active_material(0)
	if not (src is StandardMaterial3D):
		return null
	var dup := (src as StandardMaterial3D).duplicate() as StandardMaterial3D
	mi.material_override = dup
	return dup


func _bind_controls() -> void:
	for sid in SW_IDS:
		var sw := _find_node(ck_root, "R44_Sw_%s" % sid)
		var led := _find_node(ck_root, "R44_SwLed_%s" % sid)
		var lmat: StandardMaterial3D = null
		if led is MeshInstance3D:
			var lmi := led as MeshInstance3D
			var m := lmi.get_active_material(0)
			if m is StandardMaterial3D:
				lmat = m as StandardMaterial3D
				lmat.emission_enabled = true
				lmat.emission_energy_multiplier = 0.0
		if sw != null:
			sw_nodes[sid] = {node = sw, led_mat = lmat}
			_sw_ang[sid] = sw.rotation.x

	guard_clutch = _find_node(ck_root, "R44_Guard_clutch")
	if guard_clutch != null:
		_guard_ang = guard_clutch.rotation.x
	key_barrel = _find_node(ck_root, "R44_KeyBarrel")
	if key_barrel != null:
		_key_ang = key_barrel.rotation.z
	mix_knob = _find_node(ck_root, "R44_MixKnob")
	if mix_knob != null:
		mix_base_z = mix_knob.position.z
		_mix_z = mix_base_z
	carb_knob = _find_node(ck_root, "R44_CarbKnob")
	if carb_knob != null:
		carb_base_z = carb_knob.position.z
		_carb_z = carb_base_z
	fuel_valve = _find_node(ck_root, "R44_FuelValve")
	if fuel_valve != null:
		_fuel_ang = fuel_valve.rotation.z
	rbrake_node = _find_node(ck_root, "R44_RotorBrakeT")
	if rbrake_node != null:
		rbrake_base_z = rbrake_node.position.z
		_rbrake_z = rbrake_base_z

	cyc_pivot = _find_node(ck_root, "R44_CyclicPivot")
	if cyc_pivot != null:
		cyc_base = cyc_pivot.rotation
	col_pivot = _find_node(ck_root, "R44_CollectivePivot")
	if col_pivot != null:
		col_base = col_pivot.rotation
	twist_pivot = _find_node(ck_root, "R44_TwistGripPivot")
	if twist_pivot != null:
		twist_base = twist_pivot.rotation
	ped_l = _find_node(ck_root, "R44_Pedal_L")
	if ped_l != null:
		ped_l_base = ped_l.position
	ped_r = _find_node(ck_root, "R44_Pedal_R")
	if ped_r != null:
		ped_r_base = ped_r.position


func _build_panel_vp(heli: HeliBase, key: String, anchor: Node3D, w_m: float, h_m: float, drawer: Control) -> SubViewport:
	var vp := SubViewport.new()
	vp.name = "R44_VP_%s" % key
	vp.size = Vector2i(maxi(64, roundi(w_m * PS)), maxi(64, roundi(h_m * PS)))
	vp.transparent_bg = false
	vp.msaa_2d = Viewport.MSAA_2X
	vp.render_target_update_mode = SubViewport.UPDATE_ONCE
	vp.disable_3d = true
	vp.gui_disable_input = true
	heli.add_child(vp)

	drawer.size = Vector2(vp.size)
	vp.add_child(drawer)

	if anchor != null:
		var sm := ShaderMaterial.new()
		sm.shader = PANEL_SHADER
		sm.set_shader_parameter("panel_tex", vp.get_texture())
		sm.set_shader_parameter("grain_tex", HeliBase._TEX_NOISE_CRK)
		sm.set_shader_parameter("grain_scale", Vector2(maxf(12.0, w_m * 36.0), maxf(12.0, h_m * 36.0)))
		sm.set_shader_parameter("emission_base", 0.0)
		sm.set_shader_parameter("backlight_energy", 0.0)
		sm.set_shader_parameter("backlight_tint", AMBER_TINT)
		sm.set_shader_parameter("night_energy", 0.0)
		sm.set_shader_parameter("night_tint", AMBER_TINT)
		heli.panel_mats.append(sm)

		var qm := QuadMesh.new()
		qm.size = Vector2(w_m, h_m)
		var mi := MeshInstance3D.new()
		mi.name = "R44_PanelQuad_%s" % key
		mi.mesh = qm
		mi.material_override = sm
		mi.position = Vector3(0.0, 0.0, -0.0010)
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		anchor.add_child(mi)

		_panel_vps[key] = {vp = vp, drawer = drawer, mat = sm, last_hash = "", last_t = -10.0}
	return vp


func _setup_lights(heli: HeliBase) -> void:
	# Clean up any prior placeholder cockpit lights from r44.gd / glb_heli.gd before creating <= 3
	for ch in ck_root.get_children():
		if ch is OmniLight3D:
			ck_root.remove_child(ch)
			ch.queue_free()
	if heli.ck_fill_light != null and is_instance_valid(heli.ck_fill_light):
		if heli.ck_fill_light.get_parent() != null:
			heli.ck_fill_light.get_parent().remove_child(heli.ck_fill_light)
		heli.ck_fill_light.queue_free()
	if heli.ck_panel_light != null and is_instance_valid(heli.ck_panel_light):
		if heli.ck_panel_light.get_parent() != null:
			heli.ck_panel_light.get_parent().remove_child(heli.ck_panel_light)
		heli.ck_panel_light.queue_free()
	if "dome_light" in heli:
		var old_dl = heli.get("dome_light")
		if old_dl is OmniLight3D and is_instance_valid(old_dl):
			var old_n := old_dl as Node
			if old_n.get_parent() != null:
				old_n.get_parent().remove_child(old_n)
			old_n.queue_free()

	_dome_light = OmniLight3D.new()
	_dome_light.name = "R44_DomeLight"
	_dome_light.position = Vector3(0.0, 0.65, -0.14)
	_dome_light.omni_range = 1.9
	_dome_light.omni_attenuation = 1.20
	_dome_light.light_color = AMBER_TINT
	_dome_light.light_energy = 0.0
	_dome_light.shadow_enabled = false
	ck_root.add_child(_dome_light)

	_panel_light = OmniLight3D.new()
	_panel_light.name = "R44_PanelLight"
	_panel_light.position = Vector3(0.0, 0.28, -0.62)
	_panel_light.omni_range = 1.6
	_panel_light.omni_attenuation = 1.30
	_panel_light.light_color = AMBER_TINT
	_panel_light.light_energy = 0.0
	_panel_light.shadow_enabled = false
	ck_root.add_child(_panel_light)

	_fill_light = OmniLight3D.new()
	_fill_light.name = "R44_FillLight"
	_fill_light.position = Vector3(0.0, 0.52, 0.05)
	_fill_light.omni_range = 2.6
	_fill_light.omni_attenuation = 1.05
	_fill_light.light_color = AMBER_TINT
	_fill_light.light_energy = 0.0
	_fill_light.shadow_enabled = false
	ck_root.add_child(_fill_light)

	heli.ck_panel_light = _panel_light
	heli.ck_fill_light = _fill_light
	if "dome_light" in heli:
		heli.set("dome_light", _dome_light)


func _register_hitboxes(heli: HeliBase) -> void:
	if anc_f != null:
		# 9 front lower switches
		for sw in PanelsCls.SWX:
			var sid := str(sw[0])
			var sx := float(sw[1])
			heli.hit(sid, Vector3(0.042, 0.054, 0.046), sx, -0.145, 0.018, anc_f)
		# Ignition key barrel
		heli.hit("key", Vector3(0.056, 0.056, 0.052), 0.270, -0.140, 0.022, anc_f)
		# 16 analog dials (NOTE: altimeter uses "galt" — "alt" is the alternator switch!)
		for g in PanelsCls.front_gauges():
			var gr := float(g.r)
			heli.hit(str(g.id), Vector3(gr * 1.85, gr * 1.85, 0.024), float(g.x), float(g.y), 0.012, anc_f)
		# Top annunciator warning strip
		heli.hit("ann", Vector3(0.760, 0.036, 0.024), 0.0, 0.180, 0.012, anc_f)

	if anc_p != null:
		# Mixture, Carb Heat, Fuel Valve, Rotor Brake T-handle (elevated slightly off bezel plane to avoid occlusion)
		heli.hit("mix",    Vector3(0.062, 0.062, 0.064), -0.08, -0.100, 0.028, anc_p)
		heli.hit("carb",   Vector3(0.062, 0.062, 0.064),  0.08, -0.100, 0.028, anc_p)
		heli.hit("fuelV",  Vector3(0.064, 0.064, 0.052), -0.08, -0.165, 0.026, anc_p)
		heli.hit("rbrake", Vector3(0.066, 0.062, 0.066),  0.08, -0.165, 0.028, anc_p)

	# Flight controls (cyc centered on pilot's right grip so center pedestal rays stay 100% unobstructed!)
	if cyc_pivot != null:
		heli.hit("cyc", Vector3(0.11, 0.16, 0.12), 0.33, 0.48, 0.0, cyc_pivot)
	if col_pivot != null:
		heli.hit("coll", Vector3(0.10, 0.14, 0.36), 0.0, 0.03, -0.34, col_pivot)
	if twist_pivot != null:
		heli.hit("twist", Vector3(0.11, 0.13, 0.22), 0.0, 0.0, 0.0, twist_pivot)
	if ped_l != null:
		heli.hit("ped", Vector3(0.18, 0.16, 0.16), 0.0, 0.05, 0.02, ped_l)
	if ped_r != null:
		heli.hit("ped", Vector3(0.18, 0.16, 0.16), 0.0, 0.05, 0.02, ped_r)


func _sim_bool(S: Dictionary, key: String, fallback: bool = false) -> bool:
	return bool(S.get(key, fallback))


func _sim_num(S: Dictionary, key: String, fallback: float = 0.0) -> float:
	return float(S.get(key, fallback))


func animate(heli: HeliBase, sim, dt: float) -> void:
	if sim == null or ck_root == null:
		return
	var S: Dictionary = sim.S
	var C: Dictionary = sim.C
	var k := 1.0 if (_first_frame or dt <= 0.0) else clampf(dt * 16.0, 0.0, 1.0)
	_first_frame = false
	if dt > 0.0:
		_anim_t += dt

	# Keep VSI (x1000 FPM) and MAP live in sim.S so front_vp analog needles and dirty-hash update smoothly
	if dt > 0.0:
		var target_vsi := clampf(float(sim.v.y) * 0.19685, -2.0, 2.0)
		S["vsi"] = move_toward(_sim_num(S, "vsi", 0.0), target_vsi, dt * 5.5)
		var coll_f := clampf(float(C.get("coll", 0.0)), 0.0, 1.0)
		var rpm_f := clampf(float(sim.We) / maxf(float(sim.Om0), 0.1), 0.0, 1.1)
		if rpm_f > 0.25:
			S["map"] = lerpf(13.0, 26.5, coll_f) * clampf(rpm_f, 0.5, 1.05)

	var batt := _sim_bool(S, "batt")
	var elec := _sim_bool(S, "elec")
	var pwr := elec or batt

	# 1. 9 toggle switches + jewel LEDs + red clutch guard
	for sid in sw_nodes:
		var sd: Dictionary = sw_nodes[sid]
		var sw: Node3D = sd.node
		var on := _sim_bool(S, sid)
		var targ := -0.58 if on else 0.58
		_sw_ang[sid] = lerpf(float(_sw_ang.get(sid, targ)), targ, k)
		sw.rotation.x = float(_sw_ang[sid])

		var lmat: StandardMaterial3D = sd.led_mat
		if lmat != null:
			var lit := pwr and on
			if sid == "clutch":
				lit = pwr and (on or _sim_bool(S, "cm") or _sim_bool(S, "cl_mov"))
			lmat.emission_energy_multiplier = (1.6 if _sim_bool(S, "dome") else 2.2) if lit else 0.0

	if guard_clutch != null:
		var cl_open := _sim_bool(S, "clutch") or _sim_bool(S, "cm") or _sim_bool(S, "cl_mov")
		var gtarg := -1.18 if cl_open else -0.06
		_guard_ang = lerpf(_guard_ang, gtarg, k)
		guard_clutch.rotation.x = _guard_ang

	# 2. Ignition key, Mixture, Carb Heat, Fuel Valve, Rotor Brake
	if key_barrel != null:
		var ktarg := -(_sim_num(S, "key", 0.0) - 2.0) * 0.50
		_key_ang = lerpf(_key_ang, ktarg, k)
		key_barrel.rotation.z = _key_ang

	if mix_knob != null:
		var mix_on := _sim_bool(S, "mix", true)
		var mtarg := mix_base_z + (0.0 if mix_on else 0.034)
		_mix_z = lerpf(_mix_z, mtarg, k)
		mix_knob.position.z = _mix_z

	if carb_knob != null:
		var carb_val := clampf(_sim_num(S, "carb", 0.0), 0.0, 1.0)
		var ctarg := carb_base_z + carb_val * 0.035
		_carb_z = lerpf(_carb_z, ctarg, k)
		carb_knob.position.z = _carb_z

	if fuel_valve != null:
		var ftarg := 0.0 if _sim_bool(S, "fuelV", true) else -PI * 0.5
		_fuel_ang = lerpf(_fuel_ang, ftarg, k)
		fuel_valve.rotation.z = _fuel_ang

	if rbrake_node != null:
		var rbtarg := rbrake_base_z + (0.036 if _sim_bool(S, "rbrake") else 0.0)
		_rbrake_z = lerpf(_rbrake_z, rbtarg, k)
		rbrake_node.position.z = _rbrake_z

	# 3. Primary flight controls (Robinson T-bar cyclic, collective, twist throttle, pedals)
	var cx := float(C.get("cx", 0.0))
	var cy := float(C.get("cy", 0.0))
	var coll := float(C.get("coll", 0.0))
	var ped := float(C.get("ped", 0.0))
	var thr := float(S.get("thr", S.get("twist", 0.0)))

	if cyc_pivot != null:
		cyc_pivot.rotation.x = cyc_base.x - cy * 0.22
		cyc_pivot.rotation.z = cyc_base.z - cx * 0.18
	if col_pivot != null:
		col_pivot.rotation.x = col_base.x + (coll - 0.18) * 0.34
	if twist_pivot != null:
		twist_pivot.rotation.z = twist_base.z + thr * 1.15
	if ped_l != null:
		ped_l.position.z = ped_l_base.z + ped * 0.065
	if ped_r != null:
		ped_r.position.z = ped_r_base.z - ped * 0.065

	# 4. Warm Amber Night Lighting & Cold-and-Dark Unpowered Gate
	var night_mode := pwr and _sim_bool(S, "dome")
	if _dome_light != null:
		_dome_light.light_color = AMBER_TINT if night_mode else DAY_COL
		_dome_light.light_energy = 0.62 if night_mode else 0.0
	if _panel_light != null:
		_panel_light.light_color = AMBER_TINT if night_mode else DAY_COL
		_panel_light.light_energy = 0.46 if night_mode else (0.12 if pwr else 0.0)
	if _fill_light != null:
		_fill_light.light_color = AMBER_TINT if night_mode else DAY_COL
		_fill_light.light_energy = (0.045 if night_mode else 0.18) if pwr else 0.0

	var em_base := (0.10 if night_mode else 0.16) if pwr else 0.0
	var bl_e := 0.08 if (pwr and not night_mode) else 0.0
	var n_e := 0.68 if night_mode else 0.0
	for pk in _panel_vps:
		var pd: Dictionary = _panel_vps[pk]
		var sm: ShaderMaterial = pd.mat
		sm.set_shader_parameter("emission_base", em_base)
		sm.set_shader_parameter("backlight_energy", bl_e)
		sm.set_shader_parameter("night_energy", n_e)
		var dr: Control = pd.drawer
		if "sim_ref" in dr:
			dr.sim_ref = sim

	var pl_em := 0.36 if night_mode else 0.0
	for bm in _blender_panel_mats:
		var std := bm as StandardMaterial3D
		std.emission = AMBER_TINT
		std.emission_energy_multiplier = pl_em

	if _dome_lens_mat != null:
		_dome_lens_mat.emission = AMBER_TINT
		_dome_lens_mat.emission_energy_multiplier = 1.4 if night_mode else 0.0

	# 5. Dirty-key UPDATE_ONCE SubViewport draws
	_update_panel_if_dirty("front", _hash_front(heli, sim), 0.036)
	_update_panel_if_dirty("ped", _hash_ped(sim), 0.10)


func redraw_panels(heli: HeliBase, sim) -> void:
	if sim == null:
		return
	for pk in _panel_vps:
		var pd: Dictionary = _panel_vps[pk]
		var dr: Control = pd.drawer
		if "sim_ref" in dr:
			dr.sim_ref = sim
		if "heli_ref" in dr:
			dr.heli_ref = heli
		pd.last_hash = ""
	_update_panel_if_dirty("front", _hash_front(heli, sim), 0.0)
	_update_panel_if_dirty("ped", _hash_ped(sim), 0.0)


func _update_panel_if_dirty(key: String, h: String, min_dt: float) -> void:
	if not _panel_vps.has(key):
		return
	var pd: Dictionary = _panel_vps[key]
	if h == str(pd.last_hash) and (_anim_t - float(pd.last_t)) < maxf(min_dt * 12.0, 0.75):
		return
	if pd.last_hash != "" and (_anim_t - float(pd.last_t)) < min_dt:
		return
	pd.last_hash = h
	pd.last_t = _anim_t
	var vp: SubViewport = pd.vp
	var dr: Control = pd.drawer
	vp.render_target_update_mode = SubViewport.UPDATE_ONCE
	dr.queue_redraw()


func _hash_front(_heli: HeliBase, sim) -> String:
	var S: Dictionary = sim.S
	var e := Sim.euler_yxz(sim.q)
	return "%d|%d|%d|%d|%d|%.2f|%.2f|%.1f|%.0f|%.1f|%.2f|%.2f|%.2f|%.1f|%.1f|%.1f|%.0f|%.0f|%d|%d|%d|%d|%d" % [
		int(_sim_bool(S, "elec")),
		int(_sim_bool(S, "batt")),
		int(_sim_bool(S, "dome")),
		int(_sim_bool(S, "clutch")),
		int(_sim_bool(S, "alt")),
		float(sim.Om),
		float(sim.We),
		float(sim.v.length()) * 1.94384,
		float(sim.p.y) * 3.28084,
		_sim_num(S, "map"),
		_sim_num(S, "vsi"),
		float(e.x),
		float(e.z),
		float(e.y) * 10.0,
		_sim_num(S, "fuelM") * 10.0,
		_sim_num(S, "fuelA") * 10.0,
		_sim_num(S, "oilT"),
		_sim_num(S, "oilP"),
		int(_sim_bool(S, "low")),
		int(_sim_bool(S, "gov")),
		int(_sim_bool(S, "rbrake")),
		int(_sim_bool(S, "cm")),
		int(_sim_bool(S, "starter")),
	]


func _hash_ped(sim) -> String:
	var S: Dictionary = sim.S
	return "%d|%d|%d|%d" % [
		int(_sim_bool(S, "elec")),
		int(_sim_bool(S, "batt")),
		int(_sim_bool(S, "avion")),
		int(_sim_bool(S, "dome")),
	]
