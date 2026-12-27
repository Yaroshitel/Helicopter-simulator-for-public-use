class_name GlbHeli extends HeliBase
## Loads a Blender-exported .glb exterior model (res://models/<id>.glb), wires its named rotor/gear/glass nodes,
## and attaches the dedicated Blender-authored interactive 3D cockpit driver for each aircraft.

const R22CockpitCls := preload("res://scripts/r22_cockpit.gd")
const R44CockpitCls := preload("res://scripts/r44_cockpit.gd")
const R66CockpitCls := preload("res://scripts/r66_cockpit.gd")
const Bell407CockpitCls := preload("res://scripts/bell407_cockpit.gd")
const H135CockpitCls := preload("res://scripts/h135_cockpit.gd")
const Mi24CockpitCls := preload("res://scripts/mi24_cockpit.gd")
const Mi35CockpitCls := preload("res://scripts/mi35_cockpit.gd")
const AH64CockpitCls := preload("res://scripts/ah64_cockpit.gd")
const AH1CockpitCls := preload("res://scripts/ah1_cockpit.gd")

var spec: Dictionary
var rTilt: Node3D
var rSpin: Node3D
var trSpin: Node3D
var blur: MeshInstance3D
var gear_nodes: Array = []
var gear_state := 0.0   # 0 = down, 1 = retracted (Mi-24 / Mi-35M)

var cyc: Node3D; var col: Node3D; var grip: Node3D; var peds: Array = []
var sw_nodes: Array = [] # [pivot, getter, led_mat, cid]
var fan_spin: Node3D     # Mi-24 iconic Soviet cockpit fan
var panel_vp: SubViewport
var pdraw: CockpitPanels.MainPanel = null
var GA: Array = []
var ped_vp: SubViewport
var mi24_ck: RefCounted = null
var mi35_ck: RefCounted = null
var ext_ck: RefCounted = null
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
		for gd_spec in [["Mi35_GearDoor_Nose", "Mi24_GearDoor_Nose", "nose"], ["Mi35_GearDoor_Left", "Mi24_GearDoor_Left", "left"], ["Mi35_GearDoor_Right", "Mi24_GearDoor_Right", "right"]]:
			var gd_n := _find_node(scene_root, gd_spec[0])
			if gd_n == null:
				gd_n = _find_node(scene_root, gd_spec[1])
			if gd_n != null:
				mi24_gear_doors.append({node = gd_n, base_rot = gd_n.rotation, kind = gd_spec[2]})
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
# BLENDER-AUTHORED 3D COCKPIT DISPATCH (ALL 9 GLB HELICOPTERS)
# ==============================================================================

func _build_cockpit() -> void:
	match str(spec.id):
		"r22":
			ext_ck = R22CockpitCls.build(self)
		"r44":
			ext_ck = R44CockpitCls.build(self)
		"r66":
			ext_ck = R66CockpitCls.build(self)
		"bell407":
			ext_ck = Bell407CockpitCls.build(self)
		"h135":
			ext_ck = H135CockpitCls.build(self)
		"mi24":
			mi24_ck = Mi24CockpitCls.build(self)
		"mi35":
			mi35_ck = Mi35CockpitCls.build(self)
		"ah64":
			ext_ck = AH64CockpitCls.build(self)
		"ah1":
			ext_ck = AH1CockpitCls.build(self)
		_:
			push_warning("[GlbHeli] No cockpit driver registered for aircraft id '%s'" % str(spec.id))

func animate(dt: float, t: float) -> void:
	var F := sim; var S := sim.S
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

	# Retractable landing gear animation (Mi-24 & Mi-35M)
	if spec.retract_gear and not gear_nodes.is_empty():
		var want := (1.0 if bool(S.get("gear", false)) else 0.0) if bool(S.get("gear_manual", false)) else (1.0 if (F.agl > 6.0 and not F.touch) else 0.0)
		if not bool(S.get("gear_manual", false)):
			S["gear"] = (want > 0.5)
		gear_state = move_toward(gear_state, want, dt * 0.45)
		S["gear_pos"] = gear_state
		var is_mi35 := str(spec.id) == "mi35"
		for g in gear_nodes:
			var n: Node3D = g.node
			var bp: Vector3 = g.base_pos
			var br: Vector3 = g.base_rot
			if is_mi35:
				if g.name == "GearNose":
					n.rotation = br + Vector3(-1.48 * gear_state, 0.0, 0.0)
					n.position = bp + Vector3(0.0, 0.30 * gear_state, -0.15 * gear_state)
				else:
					var sd := 1.0 if bp.x > 0 else -1.0
					n.rotation = br + Vector3(0.0, 0.0, -sd * 1.52 * gear_state)
					n.position = bp + Vector3(sd * 0.04 * gear_state, 0.72 * gear_state, 0.0)
			else:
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
				if is_mi35:
					match str(gd.kind):
						"nose":
							dn.rotation = dbr + Vector3(-1.52 * door_k, 0.0, 0.0)
						"left":
							dn.rotation = dbr + Vector3(0.0, 0.0, 1.57 * door_k)
						"right":
							dn.rotation = dbr + Vector3(0.0, 0.0, -1.57 * door_k)
				else:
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
	elif ext_ck != null:
		ext_ck.animate(self, sim, dt)

func redraw_panels() -> void:
	if mi24_ck != null:
		mi24_ck.redraw_panels(self, sim)
	elif mi35_ck != null:
		mi35_ck.redraw_panels(self, sim)
	elif ext_ck != null:
		ext_ck.redraw_panels(self, sim)

func cam_seat() -> Vector3:
	return spec.cam_seat
