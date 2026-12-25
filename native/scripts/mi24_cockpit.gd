class_name Mi24Cockpit extends RefCounted
## Complete 3D wrap-around Mil Mi-24V Hind cockpit builder, frame animator, and SubViewport panel driver.
## Matches contact_sheet.png keyframes #1..#9 and SPEC.md §§4-6 with 1-to-1 alignment to Mi24Panels.

const Mi24Panels := preload("res://scripts/mi24_panels.gd")

# Interpolated Mi24_Pilot_CanopyGlass profile stations (model-space [z, [[x, y], ...]])
# From tools/blender/build_mi24.py pilot_st (Blender X, Y, Z -> Godot X, Z, -Y)
const CANOPY_STATIONS := [
	[-4.66, [0.0, 2.52], [0.28, 2.52], [0.44, 2.46], [0.50, 2.32]],
	[-4.36, [0.0, 2.92], [0.34, 2.90], [0.54, 2.70], [0.60, 2.34]],
	[-3.85, [0.0, 3.24], [0.38, 3.22], [0.62, 2.92], [0.68, 2.40]],
	[-2.42, [0.0, 3.28], [0.40, 3.26], [0.66, 2.96], [0.72, 2.44]],
]

# Materials
var teal_mat: ShaderMaterial
var bow_mat: ShaderMaterial
var armor_mat: ShaderMaterial
var krinkle_mat: ShaderMaterial
var glass_mat: StandardMaterial3D
var _painted_mats: Array = []
var _panel_mats: Array = []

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

# Animated 3D hardware handles
var cond_pivots: Array = []       # [Node3D (mcondL), Node3D (mcondR)]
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

	var spec: Dictionary = heli.get("spec") if "spec" in heli else heli.sim.SPEC
	var seat: Vector3 = spec.cam_seat - Vector3(0.0, float(spec.model_y), 0.0)
	var ck := heli.grp(heli.model, 0.0, seat.y - 0.52, seat.z)
	var floor_y := ck.position.y - 0.32

	# 1. Zone E Foundation: Cockpit Tub, Floor, Side Walls, Looms & Emergency Jettison
	_build_tub_and_walls(heli, ck)

	# 2. Zone A: Front Turquoise Instrument Dashboard, Cheek Sub-Panel, Gear Sub-Panel, Slim Pedestal & Glare Hardware
	_build_front_dashboard(heli, ck)
	_build_cheek_panel(heli, ck)
	_build_gear_panel(heli, ck)
	_build_slim_pedestal(heli, ck)

	# 3. Zone B: Left Console (ЛЕВЫЙ ПУЛЬТ) + Twin Red-Tipped Condition Levers (ЛЕВ / ПРАВ)
	_build_left_console(heli, ck)

	# 4. Zone C: Right Console (ПРАВЫЙ ПУЛЬТ) + Parking Brake Lip
	_build_right_console(heli, ck)

	# 5. Zone D: Overhead Switch Bank (ВЕРХНИЙ ПУЛЬТ), Dome Fixture, Visor & Thick Riveted Armored Canopy Bow
	_build_overhead_and_canopy(heli, ck)

	# 6. Zone E Controls & Tandem Armored Interior: Cyclic, Inboard Collective + Twist Grip, Pedals, Seats & Rear Bulkhead
	_build_flight_controls(heli, ck)
	_build_rear_interior(heli, floor_y)

	# Initial light rig override & initial panel/pose sync
	animate(heli, heli.sim, 0.0)
	redraw_panels(heli, heli.sim)


func _init_mi24_materials() -> void:
	var sh_metal: Shader = load("res://shaders/cockpit/mi24_painted_metal.gdshader")

	teal_mat = ShaderMaterial.new()
	teal_mat.shader = sh_metal
	teal_mat.set_shader_parameter("base_color", Color("2b7f7c"))
	teal_mat.set_shader_parameter("worn_color", Color("1d5755"))
	teal_mat.set_shader_parameter("chip_color", Color("9ea6ab"))
	teal_mat.set_shader_parameter("noise_tex", HeliBase._TEX_NOISE_CRK)
	teal_mat.set_shader_parameter("uv_scale", 12.0)
	teal_mat.set_shader_parameter("normal_strength", 1.15)
	teal_mat.set_shader_parameter("roughness_val", 0.58)
	teal_mat.set_shader_parameter("metallic_val", 0.20)
	teal_mat.set_shader_parameter("wear_amount", 0.35)
	teal_mat.set_shader_parameter("bounce_lift", 0.03)
	teal_mat.set_shader_parameter("night_red_energy", 0.0)

	# Weathered olive-turquoise armored canopy bow paint matching keyframe #8
	bow_mat = ShaderMaterial.new()
	bow_mat.shader = sh_metal
	bow_mat.set_shader_parameter("base_color", Color("4c5c4a"))
	bow_mat.set_shader_parameter("worn_color", Color("2f3b2e"))
	bow_mat.set_shader_parameter("chip_color", Color("9aa2a6"))
	bow_mat.set_shader_parameter("noise_tex", HeliBase._TEX_NOISE_CRK)
	bow_mat.set_shader_parameter("uv_scale", 10.5)
	bow_mat.set_shader_parameter("normal_strength", 1.25)
	bow_mat.set_shader_parameter("roughness_val", 0.62)
	bow_mat.set_shader_parameter("metallic_val", 0.24)
	bow_mat.set_shader_parameter("wear_amount", 0.48)
	bow_mat.set_shader_parameter("bounce_lift", 0.03)
	bow_mat.set_shader_parameter("night_red_energy", 0.0)

	armor_mat = ShaderMaterial.new()
	armor_mat.shader = sh_metal
	armor_mat.set_shader_parameter("base_color", Color("3c4940"))
	armor_mat.set_shader_parameter("worn_color", Color("263029"))
	armor_mat.set_shader_parameter("chip_color", Color("8e969c"))
	armor_mat.set_shader_parameter("noise_tex", HeliBase._TEX_NOISE_CRK)
	armor_mat.set_shader_parameter("uv_scale", 11.0)
	armor_mat.set_shader_parameter("normal_strength", 1.15)
	armor_mat.set_shader_parameter("roughness_val", 0.60)
	armor_mat.set_shader_parameter("metallic_val", 0.28)
	armor_mat.set_shader_parameter("wear_amount", 0.38)
	armor_mat.set_shader_parameter("bounce_lift", 0.03)
	armor_mat.set_shader_parameter("night_red_energy", 0.0)

	_painted_mats = [teal_mat, bow_mat, armor_mat]

	krinkle_mat = HeliBase.crinkle_mat(Color("1a1d21"), 0.72, 0.08, 22.0)

	glass_mat = StandardMaterial3D.new()
	glass_mat.albedo_color = Color(0.76, 0.86, 0.88, 0.10)
	glass_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	glass_mat.roughness = 0.04
	glass_mat.metallic = 0.12
	glass_mat.metallic_specular = 1.0
	glass_mat.clearcoat_enabled = true
	glass_mat.clearcoat = 1.0
	glass_mat.clearcoat_roughness = 0.03


func _mi24_panel_quad(heli: HeliBase, w: float, h: float, ps: float, parent: Node3D, drawer: Control, top_shadow := 0.36, grain_str := 0.55) -> SubViewport:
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
	heli.mk(q, m, 0.0, 0.0, 0.0, parent, false)
	return vp


## Deeply recessed 3D Soviet beveled gauge bezel (0.011m deep) + inner shadow collar + glossy clearcoat glass disc
func _mi24_gauge_bezel(heli: HeliBase, parent: Node3D, g: Dictionary) -> void:
	var r: float = float(g.r)
	var x: float = float(g.x)
	var y: float = float(g.y)
	var gid: String = str(g.get("id", ""))

	# Outer stepped anodized case ring (0.011 m deep proud of face)
	var outer := heli.mk(Gfx.torus(r + 0.0023, 0.0048, 36, 8), heli.M.anod, x, y, 0.0062, parent, false)
	outer.rotation.x = PI / 2.0
	# Dark inner shadow collar ring creating deep dial recess
	var shadow_ring := heli.mk(Gfx.torus(r - 0.0018, 0.0022, 32, 6), heli.M.black, x, y, 0.0032, parent, false)
	shadow_ring.rotation.x = PI / 2.0
	# Crisp machined steel inner accent chamfer
	var inner := heli.mk(Gfx.torus(r - 0.0004, 0.0012, 36, 6), heli.M.steel, x, y, 0.0094, parent, false)
	inner.rotation.x = PI / 2.0

	# Recessed glossy reflective clearcoat glass cover at z = 0.0055 inside the 0.011m bezel
	var gl := heli.mk(Gfx.cyl(r * 0.985, r * 0.985, 0.0016, 32), glass_mat, x, y, 0.0055, parent, false)
	gl.rotation.x = PI / 2.0

	# 4 corner slotted mounting screws
	for i in 4:
		var a := PI * 0.25 + float(i) * TAU * 0.25
		heli.screw(x + cos(a) * r * 1.13, y + sin(a) * r * 1.13, 0.0030, parent, clampf(r * 0.075, 0.0022, 0.0038))

	# Authentic corner adjustment knobs on flight instruments (Kollsman, AGB cage, HSI course)
	var k_off := Vector2.ZERO
	if gid == "mAlt":
		k_off = Vector2(-r * 0.88, -r * 0.88)
	elif gid == "mAi":
		k_off = Vector2(r * 0.88, -r * 0.88)
	elif gid == "mHsi":
		k_off = Vector2(-r * 0.88, -r * 0.88)
	if k_off != Vector2.ZERO:
		var kr := clampf(r * 0.16, 0.0052, 0.0080)
		var kp := heli.grp(parent, x + k_off.x, y + k_off.y, 0.003)
		heli.mk(Gfx.cyl(kr * 1.1, kr * 1.15, 0.003, 12), heli.M.brushed, 0, 0, 0.0015, kp, false).rotation.x = PI / 2.0
		heli.mk(Gfx.cyl(kr, kr * 1.04, 0.010, 14), heli.M.knurl, 0, 0, 0.0068, kp, false).rotation.x = PI / 2.0
		heli.mk(Gfx.cyl(kr * 0.55, kr * 0.55, 0.002, 12), heli.M.chrome, 0, 0, 0.0122, kp, false).rotation.x = PI / 2.0


## Mounts a 3D chrome bat-handle toggle with hex nut, optional animated red safety cover, and optional hitbox
func _mount_toggle(heli: HeliBase, parent: Node3D, cid: String, pos: Vector3, getter: Callable, opts := {}, register_interactive := true) -> void:
	var sc: float = float(opts.get("scale", 0.84))
	var guarded: bool = bool(opts.get("guard", false))
	var tip_kind: String = str(opts.get("tip", "white"))

	var sp := heli.grp(parent, pos.x, pos.y, pos.z)
	# Recessed escutcheon plate + tiny fasteners
	var pw := (0.026 if guarded else 0.020) * sc
	var ph := (0.034 if guarded else 0.024) * sc
	heli.mk(Gfx.box(pw, ph, 0.0020 * sc), heli.M.gunmetal, 0, 0, 0.0010 * sc, sp, false)
	for sy in [-ph * 0.38, ph * 0.38]:
		heli.mk(Gfx.cyl(0.0013 * sc, 0.0013 * sc, 0.0014 * sc, 6), heli.M.brushed, 0, sy, 0.0022 * sc, sp, false).rotation.x = PI / 2.0

	# Serrated washer + chrome 6-sided hex lock-nut + threaded bushing sleeve
	heli.mk(Gfx.cyl(0.0092 * sc, 0.0094 * sc, 0.0020 * sc, 16), heli.M.brushed, 0, 0, 0.0026 * sc, sp, false).rotation.x = PI / 2.0
	heli.mk(Gfx.cyl(0.0078 * sc, 0.0078 * sc, 0.0042 * sc, 6), heli.M.chrome, 0, 0, 0.0052 * sc, sp, false).rotation.x = PI / 2.0
	heli.mk(Gfx.cyl(0.0046 * sc, 0.0050 * sc, 0.0038 * sc, 12), heli.M.steel, 0, 0, 0.0076 * sc, sp, false).rotation.x = PI / 2.0

	# Articulated tapered chrome bat-handle + flared tip cap
	var lev := heli.grp(sp, 0, 0, 0.0084 * sc)
	heli.mk(Gfx.cyl(0.0036 * sc, 0.0024 * sc, 0.023 * sc, 10), heli.M.chrome, 0, 0, 0.0115 * sc, lev, false).rotation.x = PI / 2.0
	heli.mk(Gfx.torus(0.0037 * sc, 0.0008 * sc, 12, 6), heli.M.brushed, 0, 0, 0.0185 * sc, lev, false).rotation.x = PI / 2.0
	var tip_mat: Material = heli.M.switch_tip
	if tip_kind == "red":
		tip_mat = heli.M.red_anod
	elif tip_kind == "yellow":
		tip_mat = heli.M.yellow_anod
	elif tip_kind == "chrome":
		tip_mat = heli.M.chrome
	heli.mk(Gfx.cyl(0.0046 * sc, 0.0037 * sc, 0.0062 * sc, 12), tip_mat, 0, 0, 0.0245 * sc, lev, false).rotation.x = PI / 2.0
	heli.mk(Gfx.sphere(0.0046 * sc, 10, 6), tip_mat, 0, 0, 0.0274 * sc, lev, false)

	# Hinged red flip-up safety cover (animates open smoothly when switch is active!)
	if guarded:
		for sx in [-0.0128 * sc, 0.0128 * sc]:
			heli.mk(Gfx.box(0.0024 * sc, 0.034 * sc, 0.0024 * sc), heli.M.yellow_anod, sx, 0, 0.0020 * sc, sp, false)
		for sx in [-0.0114 * sc, 0.0114 * sc]:
			heli.mk(Gfx.box(0.0028 * sc, 0.030 * sc, 0.024 * sc), heli.M.red_anod, sx, 0.001 * sc, 0.0135 * sc, sp, false)
		heli.mk(Gfx.cyl(0.0030 * sc, 0.0030 * sc, 0.028 * sc, 10), heli.M.chrome, 0, 0.0165 * sc, 0.007 * sc, sp, false).rotation.z = PI / 2.0
		var gpiv := heli.grp(sp, 0, 0.0165 * sc, 0.007 * sc)
		gpiv.rotation.x = -0.35
		heli.mk(HeliBase.rbox(0.0255 * sc, 0.034 * sc, 0.018 * sc, 0.0025 * sc), heli.M.red_anod, 0, -0.013 * sc, 0.012 * sc, gpiv, false)
		if getter.is_valid():
			guard_pivots.append({piv = gpiv, getter = getter, rest_x = -0.36, open_x = -1.28})

	if register_interactive and cid != "":
		heli.sw_nodes.append([lev, getter, null, cid])
		var hs: Vector3 = opts.get("hit_size", Vector3(0.038, 0.044, 0.042))
		heli.hit(cid, hs, 0, 0, 0.018, sp)
	else:
		lev.rotation.x = float(opts.get("pose", 0.52))


func _mount_pushbutton(heli: HeliBase, parent: Node3D, cid: String, pos: Vector3, col: Color, sc := 0.85, register_hit := true) -> StandardMaterial3D:
	var res := CockpitDetail.pushbutton(heli, parent, pos, col, false, sc)
	var m: StandardMaterial3D = res.mat
	if cid != "":
		btn_mats[cid] = {mat = m, base = col}
		if register_hit:
			heli.hit(cid, Vector3(0.040, 0.040, 0.038), 0, 0, 0.016, res.root)
	return m


func _mount_rotary(heli: HeliBase, parent: Node3D, cid: String, pos: Vector3, r: float, pointer := true, pose := 0.0, register_hit := false) -> Node3D:
	var k := CockpitDetail.rotary(heli, parent, pos, r, pointer)
	k.rotation.z = pose
	if register_hit and cid != "":
		heli.hit(cid, Vector3(r * 2.5, r * 2.5, 0.038), pos.x, pos.y, pos.z + 0.014, parent)
	return k


func _mount_azs_grid(heli: HeliBase, parent: Node3D, ag: Dictionary) -> void:
	var cx: float = float(ag.x)
	var cy: float = float(ag.y)
	var cols: int = int(ag.cols)
	var rows: int = int(ag.rows)
	var dx: float = float(ag.dx)
	var dy: float = float(ag.dy)
	var x0 := cx - float(cols - 1) * dx * 0.5
	var y0 := cy + float(rows - 1) * dy * 0.5
	for r in rows:
		for c in cols:
			var bx := x0 + float(c) * dx
			var by := y0 - float(r) * dy
			heli.mk(Gfx.cyl(0.0056, 0.0056, 0.0030, 6), heli.M.chrome, bx, by, 0.0020, parent, false).rotation.x = PI / 2.0
			heli.mk(Gfx.cyl(0.0042, 0.0042, 0.0038, 10), heli.M.white_ring, bx, by, 0.0052, parent, false).rotation.x = PI / 2.0
			heli.mk(Gfx.cyl(0.0048, 0.0044, 0.0055, 12), heli.M.rubber, bx, by, 0.0086, parent, false).rotation.x = PI / 2.0


# ==============================================================================
# ZONE E FOUNDATION: TUB, FLOOR, QUILTED WALLS & SILL LOOMS
# ==============================================================================
func _build_tub_and_walls(heli: HeliBase, ck: Node3D) -> void:
	var pz := -0.64
	# Lateral containment: |x| <= 0.57 for model z < -4.0 (ck z < -0.55), |x| <= 0.64 for model z in [-4.0, -2.55]
	var tub_w := 0.94  # half-width 0.47 <= 0.57
	# Diamond treadplate floor + forward footwell bulkhead
	heli.mk(Gfx.box(tub_w, 0.04, 1.38), heli.M.tread, 0.0, -0.32, pz + 0.46, ck, true)
	heli.mk(HeliBase.rbox(tub_w, 0.38, 0.05, 0.012), armor_mat, 0.0, -0.13, pz - 0.12, ck, true)

	for sd in [-1.0, 1.0]:
		# Quilted acoustic liner walls + turquoise armored sill rails + braided looms with P-clamps
		heli.mk(Gfx.box(0.032, 0.44, 1.34), heli.M.quilt, sd * (tub_w * 0.50), -0.11, pz + 0.45, ck, true)
		heli.mk(HeliBase.rbox(0.052, 0.034, 1.32, 0.009), teal_mat, sd * (tub_w * 0.49), 0.12, pz + 0.45, ck, true)
		for bk in 5:
			heli.screw(sd * (tub_w * 0.46), 0.125, pz + 0.02 + float(bk) * 0.24, ck, 0.0034)
		CockpitDetail.cable_loom(heli, ck, PackedVector3Array([
			Vector3(sd * (tub_w * 0.465), 0.088, pz + 0.04),
			Vector3(sd * (tub_w * 0.465), 0.088, pz + 0.44),
			Vector3(sd * (tub_w * 0.465), 0.088, pz + 0.86),
		]), 0.0072)

	# Yellow/black emergency canopy jettison handle on starboard sill (model z = -3.87, x = +0.43 <= 0.64)
	CockpitDetail.emergency_handle(heli, ck, Vector3(tub_w * 0.455, 0.15, pz + 0.22), Vector3(0, -PI * 0.5, 0))


# ==============================================================================
# ZONE A: FRONT INSTRUMENT DASHBOARD, CHEEK PANEL, GEAR PANEL, PEDESTAL & GLARE
# ==============================================================================
func _build_front_dashboard(heli: HeliBase, ck: Node3D) -> void:
	var lay := Mi24Panels.front_layout()
	var pw: float = float(lay.w)
	var ph: float = float(lay.h)
	var panel := heli.grp(ck, 0.0, 0.27, -0.64)
	panel.rotation.x = -0.20

	front_draw = Mi24Panels.Mi24FrontPanel.new()
	front_draw.heli = heli
	front_draw.PS = float(lay.ps)
	front_vp = _mi24_panel_quad(heli, pw, ph, float(lay.ps), panel, front_draw, 0.36, 0.56)

	# Weathered #2b7f7c instrument housing backing box (casts crisp structural shadow)
	heli.mk(HeliBase.rbox(pw + 0.046, ph + 0.046, 0.16, 0.018), teal_mat, 0.0, 0.0, -0.082, panel, true)
	for sx in [-pw * 0.475, pw * 0.475]:
		for sy in [-ph * 0.465, ph * 0.465]:
			heli.screw(sx, sy, 0.0028, panel, 0.0042)

	# Recessed 3D beveled bezels + clearcoat glass discs + hitboxes on all 12 gauges
	for g in lay.gauges:
		_mi24_gauge_bezel(heli, panel, g)
		var r: float = float(g.r)
		heli.hit(str(g.id), Vector3(r * 1.75, r * 1.75, 0.014), float(g.x), float(g.y), 0.008, panel)

	# Vertical ШКАЛА trim/pitch tape bezel + glass strip
	var sh: Dictionary = lay.shkala
	var sw: float = float(sh.w)
	var shh: float = float(sh.h)
	var sh_x: float = float(sh.x)
	var sh_y: float = float(sh.y)
	heli.mk(Gfx.box(sw + 0.006, 0.003, 0.008), heli.M.anod, sh_x, sh_y + shh * 0.5 + 0.0015, 0.004, panel, false)
	heli.mk(Gfx.box(sw + 0.006, 0.003, 0.008), heli.M.anod, sh_x, sh_y - shh * 0.5 - 0.0015, 0.004, panel, false)
	heli.mk(Gfx.box(0.003, shh, 0.008), heli.M.anod, sh_x - sw * 0.5 - 0.0015, sh_y, 0.004, panel, false)
	heli.mk(Gfx.box(0.003, shh, 0.008), heli.M.anod, sh_x + sw * 0.5 + 0.0015, sh_y, 0.004, panel, false)
	heli.mk(Gfx.box(sw, shh, 0.0015), glass_mat, sh_x, sh_y, 0.0055, panel, false)

	# Top Annunciator Strip (mAnn) recessed bezel + hitbox
	var ab: Dictionary = lay.ann_box
	var ab_w: float = float(ab.w)
	var ab_h: float = float(ab.h)
	var ab_y: float = float(ab.y)
	heli.mk(Gfx.box(ab_w + 0.010, 0.003, 0.006), heli.M.gunmetal, 0.0, ab_y + ab_h * 0.5 + 0.002, 0.003, panel, false)
	heli.mk(Gfx.box(ab_w + 0.010, 0.003, 0.006), heli.M.gunmetal, 0.0, ab_y - ab_h * 0.5 - 0.002, 0.003, panel, false)
	heli.hit("mAnn", Vector3(ab_w, ab_h + 0.006, 0.012), 0.0, ab_y, 0.006, panel)

	# Sculpted Glare Shield + Stitched Lip + Twin АРУФОШ Red Floodlamps + ASP-17V Sight + DV-3 Fan + KI-13 Compass
	_build_glare_shield_and_top_gear(heli, panel, pw, ph)


func _build_glare_shield_and_top_gear(heli: HeliBase, panel: Node3D, pw: float, ph: float) -> void:
	var gs_w := 0.78
	var gs_d := 0.24
	var gs_y := ph * 0.5 + 0.023
	var gs := heli.grp(panel, 0.0, gs_y, 0.022)

	# Dark vinyl bridge closing the top seam between dashboard bezel and glare-shield underside
	heli.mk(Gfx.box(pw + 0.036, 0.020, 0.065), heli.M.vinyl, 0.0, ph * 0.5 + 0.011, -0.015, panel, false)

	# Major opaque glare shield shell casts structural contact shadow onto dashboard!
	var shell := heli.mk(HeliBase.rbox(gs_w, 0.032, gs_d, 0.014), heli.M.vinyl, 0.0, 0.0, 0.0, gs, true)
	shell.rotation.x = 0.08
	# Rolled leather stitched front edge bead
	heli.mk(Gfx.cyl(0.012, 0.012, gs_w - 0.03, 14), heli.M.leather_dark, 0.0, -0.004, gs_d * 0.47, gs, true).rotation.z = PI / 2.0

	# Defroster louver vents
	for i in 3:
		var vx := lerpf(-gs_w * 0.28, gs_w * 0.28, float(i) * 0.5)
		heli.mk(Gfx.box(0.11, 0.004, 0.026), heli.M.gunmetal, vx, 0.016, -gs_d * 0.14, gs, false)
		for s in 4:
			heli.mk(Gfx.box(0.095, 0.005, 0.003), heli.M.black, vx, 0.017, -gs_d * 0.14 - 0.0075 + float(s) * 0.005, gs, false)

	# Twin under-lip Soviet АРУФОШ red floodlamp cans
	arufosh_mats.clear()
	for sx in [-gs_w * 0.30, gs_w * 0.30]:
		var lg := heli.grp(gs, sx, -0.022, gs_d * 0.38)
		heli.mk(Gfx.cyl(0.009, 0.011, 0.026, 12), heli.M.gunmetal, 0.0, 0.0, 0.0, lg, false).rotation.x = 0.55
		heli.mk(Gfx.torus(0.0095, 0.0014, 12, 6), heli.M.chrome, 0.0, -0.006, -0.008, lg, false).rotation.x = 0.55
		var lm := StandardMaterial3D.new()
		lm.albedo_color = Color("52100c")
		lm.roughness = 0.18
		lm.emission_enabled = true
		lm.emission = Color("ff2814")
		lm.emission_energy_multiplier = 0.15
		heli.mk(Gfx.sphere(0.0065, 8, 6), lm, 0.0, -0.006, -0.009, lg, false)
		arufosh_mats.append(lm)

	var top_y := ph * 0.5 + 0.036
	# Authentic Soviet ASP-17V computing reflector gunsight + amber combiner & reticle
	var sight := heli.grp(panel, 0.0, top_y + 0.002, 0.024)
	heli.mk(HeliBase.rbox(0.112, 0.044, 0.118, 0.008), heli.M.gunmetal, 0.0, 0.010, -0.008, sight, true)
	CockpitDetail.rotary(heli, sight, Vector3(-0.062, 0.018, 0.0), 0.015, true)
	heli.mk(Gfx.cyl(0.028, 0.032, 0.024, 18), heli.M.gunmetal, 0.0, 0.036, 0.0, sight, false)
	heli.mk(Gfx.torus(0.027, 0.0026, 18, 6), heli.M.brushed, 0.0, 0.048, 0.0, sight, false)

	var hud_g := StandardMaterial3D.new()
	hud_g.albedo_color = Color(1.0, 0.68, 0.16, 0.14)
	hud_g.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	hud_g.roughness = 0.02
	hud_g.cull_mode = BaseMaterial3D.CULL_DISABLED

	var hg := heli.grp(sight, 0.0, 0.076, 0.012)
	hg.rotation.x = 0.42
	heli.mk(Gfx.box(0.114, 0.084, 0.003), hud_g, 0.0, 0.0, 0.0, hg, false)
	heli.mk(Gfx.box(0.007, 0.088, 0.009), heli.M.gunmetal, -0.059, 0.0, 0.0, hg, false)
	heli.mk(Gfx.box(0.007, 0.088, 0.009), heli.M.gunmetal, 0.059, 0.0, 0.0, hg, false)

	reticle_ring_mat = Gfx.unshaded(Color("ffae24"), 3.2)
	reticle_pip_mat = Gfx.unshaded(Color("ffae24"), 4.0)
	heli.mk(Gfx.torus(0.019, 0.0014, 24, 6), reticle_ring_mat, 0.0, 0.004, 0.002, hg, false).rotation.x = PI / 2.0
	heli.mk(Gfx.sphere(0.0023, 8, 6), reticle_pip_mat, 0.0, 0.004, 0.002, hg, false)

	# Bolted DV-3 Soviet rubber-bladed cockpit ventilation fan (cleanly forward & inside canopy glass!)
	var fgrp := heli.grp(panel, -0.275, top_y + 0.088, 0.085)
	heli.mk(Gfx.cyl(0.024, 0.028, 0.052, 14), heli.M.gunmetal, 0.0, 0.0, -0.026, fgrp, false).rotation.x = PI / 2.0
	heli.mk(Gfx.torus(0.026, 0.0028, 14, 6), heli.M.chrome, 0.0, 0.0, -0.002, fgrp, false).rotation.x = PI / 2.0
	heli.mk(Gfx.torus(0.060, 0.0040, 22, 6), heli.M.gunmetal, 0.0, 0.0, 0.012, fgrp, false).rotation.x = PI / 2.0
	for ck_i in 3:
		heli.mk(Gfx.box(0.120, 0.0028, 0.0028), heli.M.steel, 0.0, 0.0, 0.015, fgrp, false).rotation.z = float(ck_i) * PI / 3.0
	heli.mk(Gfx.line_tube(Vector3(0, -0.016, -0.040), Vector3(-0.024, -0.098, -0.020), 0.0082, 8), heli.M.steel, 0, 0, 0, fgrp, false)
	heli.mk(Gfx.box(0.040, 0.010, 0.034), heli.M.gunmetal, -0.024, -0.098, -0.020, fgrp, false)
	heli.fan_spin = heli.grp(fgrp, 0.0, 0.0, 0.008)
	heli.mk(Gfx.cyl(0.011, 0.011, 0.013, 12), heli.M.brushed, 0.0, 0.0, 0.0, heli.fan_spin, false).rotation.x = PI / 2.0
	for k in 4:
		var b := heli.mk(Gfx.box(0.050, 0.016, 0.003), heli.M.rubber, 0.0, 0.0, 0.0, heli.fan_spin, false)
		b.rotation.z = float(k) * PI * 0.5 + 0.22
		b.position = Vector3(cos(float(k) * PI * 0.5) * 0.030, sin(float(k) * PI * 0.5) * 0.030, 0.0)

	# KI-13 spherical standby magnetic compass on right glare shield + Limitations placard on left
	CockpitDetail.compass(heli, panel, Vector3(pw * 0.34, top_y + 0.024, 0.04), true)
	CockpitDetail.placard(heli, panel, Vector3(-pw * 0.25, top_y + 0.002, 0.105), Vector3(-0.55, 0, 0), 0.16, 0.026, "МИ-24В · ОГРАНИЧЕНИЯ", "VNE 335 КМ/Ч · НВ 95%", "dark")


func _build_cheek_panel(heli: HeliBase, ck: Node3D) -> void:
	# Left Coaming / Cheek Sub-Panel (#5 top-left & #8 3-arrow callout)
	var ch := heli.grp(ck, -0.415, 0.345, -0.575)
	ch.rotation = Vector3(-0.18, 0.42, 0.0)
	heli.mk(HeliBase.rbox(0.115, 0.140, 0.036, 0.008), teal_mat, 0.0, 0.0, -0.019, ch, true)
	heli.mk(Gfx.box(0.098, 0.122, 0.004), krinkle_mat, 0.0, 0.0, 0.0, ch, false)
	for sx in [-0.042, 0.042]:
		for sy in [-0.054, 0.054]:
			heli.screw(sx, sy, 0.0028, ch, 0.0026)

	# 3 illuminated rectangular pushbutton lamps (АРРЕТИРОВАНИЕ ГИРОВЕРТИКАЛИ ПКП, СИГН СБРОС, КОНТРОЛЬ ЛАМП)
	var lamps := [
		[-0.028, 0.032, Color("ff9e24"), "АРРЕТ"],
		[0.002, 0.032, Color("38e06c"), "ПКП"],
		[0.032, 0.032, Color("ffaa2c"), "КОНТР"],
	]
	for lp in lamps:
		var lx: float = float(lp[0])
		var ly: float = float(lp[1])
		var lcol: Color = lp[2]
		heli.mk(Gfx.box(0.024, 0.022, 0.008), heli.M.gunmetal, lx, ly, 0.005, ch, false)
		var lm := StandardMaterial3D.new()
		lm.albedo_color = lcol.darkened(0.35)
		lm.roughness = 0.20
		lm.emission_enabled = true
		lm.emission = lcol
		lm.emission_energy_multiplier = 0.55
		heli.mk(Gfx.box(0.018, 0.016, 0.004), lm, lx, ly, 0.009, ch, false)
		var lb := Label3D.new()
		lb.text = str(lp[3])
		lb.font_size = 12
		lb.pixel_size = 0.00042
		lb.position = Vector3(lx, ly - 0.017, 0.004)
		lb.modulate = Color("eef2f6")
		lb.outline_size = 0
		ch.add_child(lb)

	# Red-capped cage pushbutton + 2 small cheek toggles
	CockpitDetail.pushbutton(heli, ch, Vector3(-0.025, -0.028, 0.002), Color("d82420"), false, 0.68)
	_mount_toggle(heli, ch, "", Vector3(0.022, -0.028, 0.002), Callable(), {scale = 0.72, tip = "white", pose = 0.48}, false)


func _build_gear_panel(heli: HeliBase, ck: Node3D) -> void:
	# Lower-Left Landing Gear Panel (clear of front_panel above, peds[0] right, left_cons left)
	var lay := Mi24Panels.gear_layout()
	var gw: float = float(lay.w)
	var gh: float = float(lay.h)
	var gnode := heli.grp(ck, -0.215, 0.005, -0.585)
	gnode.rotation = Vector3(-0.28, 0.05, 0.0)

	gear_draw = Mi24Panels.Mi24GearSubPanel.new()
	gear_draw.heli = heli
	gear_draw.PS = float(lay.ps)
	gear_vp = _mi24_panel_quad(heli, gw, gh, float(lay.ps), gnode, gear_draw, 0.20, 0.55)
	heli.mk(HeliBase.rbox(gw + 0.018, gh + 0.018, 0.065, 0.010), teal_mat, 0.0, 0.0, -0.034, gnode, true)
	for sx in [-gw * 0.44, gw * 0.44]:
		for sy in [-gh * 0.42, gh * 0.42]:
			heli.screw(sx, sy, 0.0025, gnode, 0.0028)

	# 3D Landing Gear Selector Lever (chrome rod + white/grey spherical knob)
	var lpos: Vector2 = lay.lever
	gear_lever_piv = heli.grp(gnode, lpos.x, lpos.y, 0.003)
	heli.mk(Gfx.cyl(0.0042, 0.0042, 0.052, 10), heli.M.chrome, 0.0, 0.0, 0.026, gear_lever_piv, false).rotation.x = PI / 2.0
	heli.mk(Gfx.sphere(0.0105, 12, 8), heli.M.white_ring, 0.0, 0.0, 0.054, gear_lever_piv, false)
	heli.hit("mGear", Vector3(0.052, 0.082, 0.048), lpos.x, lpos.y, 0.024, gnode)

	# Guarded ОСНОВН/ДУБЛИР backup switch
	var sb: Dictionary = lay.sw_backup
	_mount_toggle(heli, gnode, "", Vector3(float(sb.x), float(sb.y), 0.002), Callable(), {guard = true, tip = "red", scale = 0.70, pose = 0.50}, false)


func _build_slim_pedestal(heli: HeliBase, ck: Node3D) -> void:
	# Slim center pedestal (width <= 0.14m, x in [-0.07, +0.07]) clear of rudder pedals (x = +-0.12)
	var ped := heli.grp(ck, 0.0, -0.10, -0.59)
	heli.mk(HeliBase.rbox(0.132, 0.36, 0.14, 0.012), teal_mat, 0.0, 0.0, -0.02, ped, true)
	var face := heli.grp(ped, 0.0, 0.02, 0.052)
	face.rotation.x = -0.22
	heli.mk(Gfx.box(0.114, 0.29, 0.004), krinkle_mat, 0.0, 0.0, 0.0, face, false)
	for sx in [-0.048, 0.048]:
		for sy in [-0.132, 0.132]:
			heli.screw(sx, sy, 0.0025, face, 0.0026)

	# АВТОПИЛОТ status lamp + decorative switch
	heli.mk(Gfx.cyl(0.010, 0.010, 0.006, 14), heli.M.gunmetal, -0.028, 0.095, 0.003, face, false).rotation.x = PI / 2.0
	sas_lamp_mat = StandardMaterial3D.new()
	sas_lamp_mat.albedo_color = Color("14341e")
	sas_lamp_mat.roughness = 0.20
	sas_lamp_mat.emission_enabled = true
	sas_lamp_mat.emission = Color("34e66e")
	sas_lamp_mat.emission_energy_multiplier = 0.05
	heli.mk(Gfx.sphere(0.0075, 10, 6), sas_lamp_mat, -0.028, 0.095, 0.006, face, false)
	_mount_toggle(heli, face, "", Vector3(0.026, 0.095, 0.002), Callable(), {scale = 0.72, tip = "white", pose = -0.45}, false)

	CockpitDetail.placard(heli, face, Vector3(0.0, 0.032, 0.004), Vector3.ZERO, 0.096, 0.024, "АВТОПИЛОТ", "ГИДРО ОСН / ДУБЛ", "dark")

	# ТРИММЕР mini dial + twin knurled knobs
	_mi24_gauge_bezel(heli, face, {id = "decor_trim", x = 0.0, y = -0.022, r = 0.018})
	CockpitDetail.rotary(heli, face, Vector3(-0.028, -0.068, 0.002), 0.011, true)
	CockpitDetail.rotary(heli, face, Vector3(0.028, -0.068, 0.002), 0.011, true)
	_mount_azs_grid(heli, face, {x = 0.0, y = -0.112, cols = 3, rows = 1, dx = 0.026, dy = 0.026})


# ==============================================================================
# ZONE B: LEFT CONSOLE (ЛЕВЫЙ ПУЛЬТ) + CONDITION LEVERS (ЛЕВ / ПРАВ)
# ==============================================================================
func _build_left_console(heli: HeliBase, ck: Node3D) -> void:
	var lay := Mi24Panels.left_layout()
	var lw: float = float(lay.w)
	var lh: float = float(lay.h)
	var cons := heli.grp(ck, -0.420, -0.095, -0.22)
	cons.rotation.z = -0.15

	# Console main housing (major structural geometry casts contact shadows, strictly inside |x| <= 0.57)
	heli.mk(HeliBase.rbox(lw + 0.012, 0.16, lh + 0.016, 0.012), teal_mat, 0.0, -0.082, 0.0, cons, true)
	var face := heli.grp(cons, 0.0, 0.0, 0.0)
	face.rotation.x = -PI / 2.0

	left_draw = Mi24Panels.Mi24LeftConsole.new()
	left_draw.heli = heli
	left_draw.PS = float(lay.ps)
	left_vp = _mi24_panel_quad(heli, lw, lh, float(lay.ps), face, left_draw, 0.14, 0.56)

	# #2b7f7c physical divider ribs separating sub-panels (matching #1..#4)
	for ry in [0.196, 0.014, -0.184]:
		heli.mk(Gfx.box(lw - 0.012, 0.009, 0.007), teal_mat, 0.0, ry, 0.0035, face, false)

	# Recessed 3D bezels + glossy glass discs for mApuT, mApuP, and decorative КД КП dials
	for g in lay.gauges:
		_mi24_gauge_bezel(heli, face, g)
		heli.hit(str(g.id), Vector3(float(g.r) * 2.1, float(g.r) * 2.1, 0.020), float(g.x), float(g.y), 0.010, face)
	for dx in [-0.088, -0.052]:
		_mi24_gauge_bezel(heli, face, {id = "decor_kdkp", x = dx, y = 0.145, r = 0.015})

	# Р-863 / АРК mechanical frequency drum hollow perimeter bezel + glass
	var dr: Dictionary = lay.drum_rect
	var dr_w: float = float(dr.w)
	var dr_h: float = float(dr.h)
	var dr_x: float = float(dr.x)
	var dr_y: float = float(dr.y)
	heli.mk(Gfx.box(dr_w + 0.008, 0.004, 0.007), heli.M.gunmetal, dr_x, dr_y + dr_h * 0.5 + 0.002, 0.0035, face, false)
	heli.mk(Gfx.box(dr_w + 0.008, 0.004, 0.007), heli.M.gunmetal, dr_x, dr_y - dr_h * 0.5 - 0.002, 0.0035, face, false)
	heli.mk(Gfx.box(0.004, dr_h, 0.007), heli.M.gunmetal, dr_x - dr_w * 0.5 - 0.002, dr_y, 0.0035, face, false)
	heli.mk(Gfx.box(0.004, dr_h, 0.007), heli.M.gunmetal, dr_x + dr_w * 0.5 + 0.002, dr_y, 0.0035, face, false)
	heli.mk(Gfx.box(dr_w, dr_h, 0.002), glass_mat, dr_x, dr_y, 0.0055, face, false)

	# Aft AZS 3x4 circuit breaker matrix
	_mount_azs_grid(heli, face, {x = -0.050, y = -0.295, cols = 3, rows = 4, dx = 0.032, dy = 0.042})

	# Controls placed 1-to-1 with Mi24Panels.left_layout().controls
	var getters := {
		"msvc": func(): return heli.sim.S.svc,
		"mpL": func(): return heli.sim.S.pL and heli.sim.S.pR,
		"mfcL": func(): return heli.sim.S.fcock[0],
		"mfcR": func(): return heli.sim.S.fcock[1],
	}
	for c in lay.controls:
		var cid: String = str(c.id)
		var kind: String = str(c.kind)
		var pos := Vector3(float(c.x), float(c.y), 0.001)
		var is_decor := cid.begins_with("decor_")
		match kind:
			"toggle":
				var gfn: Callable = getters.get(cid, Callable())
				_mount_toggle(heli, face, "" if is_decor else cid, pos, gfn, {
					guard = bool(c.get("guard", false)),
					tip = str(c.get("tip", "white")),
					scale = float(c.get("scale", 0.84)),
					hit_size = Vector3(0.036, 0.044, 0.044),
				}, not is_decor)
			"pushbutton":
				_mount_pushbutton(heli, face, cid, pos, Color(c.get("color", Color.GREEN)), 0.82, true)
			"rotary":
				var k := _mount_rotary(heli, face, cid, pos, float(c.get("r", 0.015)), true, 0.0, cid == "msel")
				if cid == "msel":
					msel_knob = k

	# Twin Red-Tipped Condition Levers (ЛЕВ / ПРАВ) on dedicated inner aft-mid ledge (#1)
	# Positioned at ck (-0.345, 0.00, -0.03) and (-0.305, 0.00, -0.03), completely clear of col (-0.22) and mfcR (-0.35, -0.11, -0.135)!
	var quad_node := heli.grp(ck, -0.325, -0.048, -0.03)
	heli.mk(HeliBase.rbox(0.088, 0.070, 0.145, 0.008), heli.M.gunmetal, 0.0, -0.024, 0.0, quad_node, true)
	heli.mk(Gfx.box(0.080, 0.006, 0.130), krinkle_mat, 0.0, 0.012, 0.0, quad_node, false)
	heli.mk(Gfx.cyl(0.018, 0.018, 0.014, 14), heli.M.knurl, -0.048, -0.010, 0.015, quad_node, false).rotation.z = PI / 2.0

	var lb_quad := Label3D.new()
	lb_quad.text = "ЛЕВ   ПРАВ"
	lb_quad.font_size = 13
	lb_quad.pixel_size = 0.00048
	lb_quad.rotation.x = -PI / 2.0
	lb_quad.position = Vector3(0.0, 0.017, -0.056)
	lb_quad.modulate = Color("ffd166")
	lb_quad.outline_size = 0
	quad_node.add_child(lb_quad)

	cond_pivots.clear()
	var cond_specs := [
		["mcondL", -0.020],
		["mcondR", 0.020],
	]
	for cs in cond_specs:
		var cid_c: String = str(cs[0])
		var lx: float = float(cs[1])
		# Dark recessed gate slot
		heli.mk(Gfx.box(0.008, 0.005, 0.105), heli.M.black, lx, 0.014, 0.0, quad_node, false)
		var piv := heli.grp(quad_node, lx, 0.006, 0.0)
		# Curved chrome arm + bright red contoured T-grip
		heli.mk(Gfx.cyl(0.0048, 0.0052, 0.046, 10), heli.M.chrome, 0.0, 0.024, 0.0, piv, false)
		heli.mk(HeliBase.rbox(0.022, 0.016, 0.032, 0.005), heli.M.red_anod, 0.0, 0.052, 0.0, piv, false)
		heli.mk(Gfx.box(0.016, 0.004, 0.008), heli.M.white_ring, 0.0, 0.061, -0.008, piv, false)
		cond_pivots.append(piv)
		# Compact hitbox (0.028 x 0.050 x 0.085) centered at y = 0.00 in ck so rays to mcondL and mfcR stay >1.4 cm clear!
		heli.hit(cid_c, Vector3(0.028, 0.050, 0.085), lx, 0.048, 0.0, quad_node)


# ==============================================================================
# ZONE C: RIGHT CONSOLE (ПРАВЫЙ ПУЛЬТ) + PARKING BRAKE LIP
# ==============================================================================
func _build_right_console(heli: HeliBase, ck: Node3D) -> void:
	var lay := Mi24Panels.right_layout()
	var rw: float = float(lay.w)
	var rh: float = float(lay.h)
	var cons := heli.grp(ck, 0.415, -0.095, -0.20)
	cons.rotation.z = 0.15

	heli.mk(HeliBase.rbox(rw + 0.012, 0.16, rh + 0.016, 0.012), teal_mat, 0.0, -0.082, 0.0, cons, true)
	var face := heli.grp(cons, 0.0, 0.0, 0.0)
	face.rotation.x = -PI / 2.0

	right_draw = Mi24Panels.Mi24RightConsole.new()
	right_draw.heli = heli
	right_draw.PS = float(lay.ps)
	right_vp = _mi24_panel_quad(heli, rw, rh, float(lay.ps), face, right_draw, 0.14, 0.56)

	# Physical #2b7f7c ribs dividing ПОСТОЯННЫЙ ТОК / ПЕРЕМЕННЫЙ ТОК / РАДИОНАВИГАЦИЯ / РАКЕТЫ
	for ry in [0.240, 0.014, -0.306]:
		heli.mk(Gfx.box(rw - 0.010, 0.008, 0.007), teal_mat, 0.0, ry, 0.0035, face, false)
	heli.mk(Gfx.box(0.008, 0.44, 0.007), teal_mat, 0.002, 0.24, 0.0035, face, false)

	# Recessed 3D bezels + clearcoat glass discs for mVolt, mAmp, mAcVolt, mMgb
	for g in lay.gauges:
		_mi24_gauge_bezel(heli, face, g)
		var gid: String = str(g.id)
		if gid in ["mVolt", "mMgb"]:
			heli.hit(gid, Vector3(float(g.r) * 2.1, float(g.r) * 2.1, 0.020), float(g.x), float(g.y), 0.010, face)

	# 4x3 Klixon АЗС matrix on upper-right + 2x2 АЗС on aft-right
	_mount_azs_grid(heli, face, lay.azs_grid)
	_mount_azs_grid(heli, face, {x = 0.076, y = -0.380, cols = 2, rows = 2, dx = 0.028, dy = 0.038})

	# Glowing green АВТОПУСК lamp (#7 red arrow)
	var ap_pos: Vector2 = lay.autopusk_pos
	heli.mk(Gfx.cyl(0.0115, 0.0125, 0.006, 16), heli.M.chrome, ap_pos.x, ap_pos.y, 0.003, face, false).rotation.x = PI / 2.0
	autopusk_mat = StandardMaterial3D.new()
	autopusk_mat.albedo_color = Color("163820")
	autopusk_mat.roughness = 0.16
	autopusk_mat.emission_enabled = true
	autopusk_mat.emission = Color("2ee866")
	autopusk_mat.emission_energy_multiplier = 0.05
	heli.mk(Gfx.sphere(0.0085, 12, 8), autopusk_mat, ap_pos.x, ap_pos.y, 0.0055, face, false)

	# СИГНАЛЬНЫЕ РАКЕТЫ 1-4 buttons
	for k in 4:
		var fx := -0.078 + float(k) * 0.034
		CockpitDetail.pushbutton(heli, face, Vector3(fx, -0.355, 0.001), Color("3c444d"), false, 0.62)

	# Interactive & decorative toggles + knurled rotary knobs
	var getters := {
		"batt": func(): return heli.sim.S.batt,
		"mgenL": func(): return heli.sim.S.genL,
		"mgenR": func(): return heli.sim.S.genR,
		"dome": func(): return heli.sim.S.dome,
		"nav": func(): return heli.sim.S.nav,
		"mbeacon": func(): return heli.sim.S.beacon,
		"ldg": func(): return heli.sim.S.ldg,
	}
	for c in lay.controls:
		var cid: String = str(c.id)
		var kind: String = str(c.kind)
		if kind == "lever_lip":
			continue
		var pos := Vector3(float(c.x), float(c.y), 0.001)
		var is_decor := cid.begins_with("decor_")
		if kind == "toggle":
			var gfn: Callable = getters.get(cid, Callable())
			_mount_toggle(heli, face, "" if is_decor else cid, pos, gfn, {
				guard = bool(c.get("guard", false)),
				tip = str(c.get("tip", "white")),
				scale = float(c.get("scale", 0.80)),
				hit_size = Vector3(0.036, 0.044, 0.044),
			}, not is_decor)
		elif kind == "rotary":
			var rk := _mount_rotary(heli, face, cid, pos, float(c.get("r", 0.014)), true, -0.35 if "dim" in cid else 0.25, false)
			if cid in ["decor_nav_k1", "decor_nav_k2"]:
				# Iconic twin light-grey/white knurled caps in #7!
				heli.mk(Gfx.cyl(0.011, 0.012, 0.014, 16), heli.M.white_ring, 0.0, 0.0, 0.011, rk, false).rotation.x = PI / 2.0

	# Parking Brake (mpbrake — СТОЯН ТОРМОЗ) mounted cleanly on front-inner lip of right console (forward of batt!)
	var pb := heli.grp(ck, 0.275, -0.020, -0.575)
	heli.mk(HeliBase.rbox(0.052, 0.050, 0.068, 0.008), teal_mat, 0.008, -0.018, 0.0, pb, true)
	heli.mk(Gfx.box(0.010, 0.005, 0.054), heli.M.black, 0.0, 0.008, 0.0, pb, false)
	pbrake_piv = heli.grp(pb, 0.0, 0.006, 0.0)
	heli.mk(Gfx.cyl(0.0046, 0.0048, 0.046, 10), heli.M.chrome, 0.0, 0.023, 0.0, pbrake_piv, false)
	heli.mk(Gfx.sphere(0.0105, 12, 8), heli.M.red_anod, 0.0, 0.048, 0.0, pbrake_piv, false)
	heli.hit("mpbrake", Vector3(0.050, 0.070, 0.054), 0.0, 0.024, 0.0, pb)


# ==============================================================================
# ZONE D: OVERHEAD SWITCH BANK, DOME FIXTURE & THICK RIVETED ARMORED CANOPY BOW
# ==============================================================================
func _build_overhead_and_canopy(heli: HeliBase, ck: Node3D) -> void:
	# 1. Overhead Switch Bank (ВЕРХНИЙ ПУЛЬТ) at model (0, 3.12, -3.72) -> ck (0, 0.71, -0.27)
	# Pitched down +0.85 rad toward pilot eye, backing depth <= 0.032m, strictly below y=3.24 canopy roof!
	var lay := Mi24Panels.overhead_layout()
	var ow: float = float(lay.w)
	var ohh: float = float(lay.h)
	var oh := heli.grp(ck, 0.0, 0.71, -0.27)
	oh.rotation.x = 0.85

	overhead_draw = Mi24Panels.Mi24OverheadPanel.new()
	overhead_draw.heli = heli
	overhead_draw.PS = float(lay.ps)
	overhead_vp = _mi24_panel_quad(heli, ow, ohh, float(lay.ps), oh, overhead_draw, 0.14, 0.55)
	heli.mk(HeliBase.rbox(ow + 0.022, ohh + 0.022, 0.028, 0.008), teal_mat, 0.0, 0.0, -0.016, oh, true)
	for sx in [-ow * 0.47, ow * 0.47]:
		for sy in [-ohh * 0.42, ohh * 0.42]:
			heli.screw(sx, sy, 0.0024, oh, 0.0026)

	_mount_azs_grid(heli, oh, lay.azs_grid)

	for c in lay.controls:
		var cid: String = str(c.id)
		var pos := Vector3(float(c.x), float(c.y), 0.002)
		if str(c.kind) == "toggle":
			var is_decor := cid.begins_with("decor_")
			var gfn: Callable = (func(): return heli.sim.S.hyd) if cid == "mhyd" else Callable()
			_mount_toggle(heli, oh, "" if is_decor else cid, pos, gfn, {
				tip = str(c.get("tip", "white")),
				scale = float(c.get("scale", 0.84)),
				hit_size = Vector3(0.044, 0.056, 0.050),
			}, not is_decor)
		elif cid == "rbrake":
			rbrake_piv = heli.grp(oh, pos.x, pos.y, 0.004)
			heli.mk(Gfx.cyl(0.0048, 0.0052, 0.058, 10), heli.M.chrome, 0.0, 0.0, 0.028, rbrake_piv, false).rotation.x = PI / 2.0
			heli.mk(HeliBase.rbox(0.022, 0.036, 0.018, 0.005), heli.M.red_anod, 0.0, 0.0, 0.060, rbrake_piv, false)
			heli.hit("rbrake", Vector3(0.058, 0.095, 0.072), pos.x, pos.y, 0.032, oh)

	# Overhead red dome fixture (model (0, 3.17, -3.53) -> ck (0, 0.76, -0.08)) + translucent green sun visor
	heli.dome_lens_mat = CockpitDetail.dome_fixture(heli, ck, Vector3(0.0, 0.76, -0.08), Vector3.ZERO, false)
	if heli.dome_lens_mat:
		heli.dome_lens_mat.albedo_color = Color("5c120d")
		heli.dome_lens_mat.emission = Color("ff2814")
	CockpitDetail.sun_visor(heli, ck, Vector3(0.0, 0.72, -0.36), Vector3(0.75, 0.0, 0.0), 0.32, 0.082, true)

	# 2. Thick Riveted Armored Canopy Bow & Interior Windscreen Framing (#8)
	_build_armored_canopy_bow(heli)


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


func _add_beam_segment(heli: HeliBase, parent: Node3D, p0: Vector3, p1: Vector3, thick_w: float, thick_d: float, mat: Material, shadow := true) -> void:
	var mid := (p0 + p1) * 0.5
	var dir := p1 - p0
	var length := dir.length()
	if length < 1e-4:
		return
	var u := dir / length
	var ref_z := Vector3(0.0, 0.0, 1.0)
	var norm_in := ref_z.cross(u)
	if norm_in.length() < 1e-4:
		norm_in = Vector3.UP.cross(u)
	norm_in = norm_in.normalized()
	var side_z := u.cross(norm_in).normalized()
	var b := Basis(u, norm_in, side_z)
	var m := heli.mk(HeliBase.rbox(length + 0.012, thick_w, thick_d, minf(thick_w, thick_d) * 0.22), mat, mid.x, mid.y, mid.z, parent, shadow)
	m.basis = b


func _build_armored_canopy_bow(heli: HeliBase) -> void:
	# Built directly in model space so every point satisfies inward normal inset >= half_thickness + 0.012m inside Mi24_Pilot_CanopyGlass!
	var bow := Node3D.new()
	bow.name = "Mi24ArmoredBow"
	heli.model.add_child(bow)

	# Main thick riveted armored canopy bow at z = -3.96:
	# Placed aft/up along the canopy roof slope (y_center=3.095, y_bot=3.069 -> +16.1 deg pitch from eye, completely clear of ASP-17V!)
	# Strictly inside Mi24_Pilot_CanopyGlass (at z=-3.99: top 3.152, crown (0.369,3.132), shoulder (0.598,2.859), sill (0.658,2.383))
	# and Mi24_MainHull (sill width ~0.595m).
	var z_main := -3.96
	var half_pts := [
		Vector3(0.000, 3.095, z_main),   # top centerline: y_top = 3.121 <= 3.152, y_bot = 3.069 (+16.1 deg pitch!)
		Vector3(0.325, 3.058, z_main),   # crown corner: outer ~ (0.343, 3.080) << (0.369, 3.132)
		Vector3(0.495, 2.815, z_main),   # shoulder knee: outer |x| = 0.521 << 0.598
		Vector3(0.525, 2.385, z_main),   # base sill: outer |x| = 0.551 << 0.595 (hull)
	]
	var arch_pts: Array[Vector3] = []
	for k in range(half_pts.size() - 1, 0, -1):
		var p: Vector3 = half_pts[k]
		arch_pts.append(Vector3(-p.x, p.y, p.z))
	for p in half_pts:
		arch_pts.append(p)

	var thick_rad := 0.052
	var thick_z := 0.064
	for i in arch_pts.size() - 1:
		var a: Vector3 = arch_pts[i]
		var b: Vector3 = arch_pts[i + 1]
		_add_beam_segment(heli, bow, a, b, thick_rad, thick_z, bow_mat, true)
		# Dark rubber seal strip tucked slightly inward along the forward-outer edge
		var mid := (a + b) * 0.5
		var inset_a := a.lerp(Vector3(0.0, 2.385, z_main), 0.05) + Vector3(0.0, 0.0, -0.026)
		var inset_b := b.lerp(Vector3(0.0, 2.385, z_main), 0.05) + Vector3(0.0, 0.0, -0.026)
		_add_beam_segment(heli, bow, inset_a, inset_b, 0.016, 0.014, heli.M.rubber, false)
		# Crisp rows of 3D domed rivets proud on the exposed inner radial & aft flange surfaces
		var seg_len := a.distance_to(b)
		var n_riv := maxi(4, int(seg_len / 0.038))
		var n_in := (Vector3(0.0, 2.385, z_main) - mid)
		n_in.z = 0.0
		n_in = n_in.normalized()
		for r_i in range(1, n_riv):
			var pt_c := a.lerp(b, float(r_i) / float(n_riv))
			# Inner radial flange rivets (proud at thick_rad * 0.50)
			var rp_in := pt_c + n_in * (thick_rad * 0.50)
			for rz in [-0.018, 0.018]:
				heli.mk(Gfx.sphere(0.0042, 8, 5), heli.M.brushed, rp_in.x, rp_in.y, rp_in.z + rz, bow, false)
			# Aft face rivets facing the pilot (proud at thick_z * 0.50)
			var rp_aft := pt_c + n_in * (thick_rad * 0.24) + Vector3(0.0, 0.0, thick_z * 0.50)
			heli.mk(Gfx.sphere(0.0042, 8, 5), heli.M.brushed, rp_aft.x, rp_aft.y, rp_aft.z, bow, false)

	# Tubular steel pilot grab handles on upper-left & upper-right inner sides of the armored bow
	for sd in [-1.0, 1.0]:
		var g0 := Vector3(sd * 0.34, 3.00, z_main + 0.036)
		var g1 := Vector3(sd * 0.45, 2.86, z_main + 0.036)
		heli.mk(Gfx.line_tube(g0, g1, 0.0085, 8), heli.M.gunmetal, 0.0, 0.0, 0.0, bow, false)
		for gp in [g0, g1]:
			heli.mk(Gfx.line_tube(gp, gp + Vector3(0, 0, -0.030), 0.0065, 8), heli.M.steel, 0.0, 0.0, 0.0, bow, false)

	# Aft interior canopy frame arch at z = -3.52 (behind overhead switch bank, strictly inside glass & hull)
	var z_aft := -3.52
	var paft := _interp_canopy_profile(z_aft)
	var aft_half := [
		Vector3(0.0, paft[0].y - 0.055, z_aft),
		Vector3(paft[1].x - 0.045, paft[1].y - 0.045, z_aft),
		Vector3(minf(paft[2].x - 0.075, 0.525), paft[2].y - 0.025, z_aft),
		Vector3(minf(paft[3].x - 0.140, 0.545), paft[3].y, z_aft),
	]
	var aft_pts: Array[Vector3] = []
	for k in range(aft_half.size() - 1, 0, -1):
		aft_pts.append(Vector3(-aft_half[k].x, aft_half[k].y, aft_half[k].z))
	for p in aft_half:
		aft_pts.append(p)
	for i in aft_pts.size() - 1:
		_add_beam_segment(heli, bow, aft_pts[i], aft_pts[i + 1], 0.036, 0.042, bow_mat, true)

	# Lower armored windshield frame crossbar at z = -4.28, y = 2.75 (strictly below ASP-17V sightline & inside |x| <= 0.48)
	var lower_bar := heli.mk(HeliBase.rbox(0.94, 0.044, 0.058, 0.010), bow_mat, 0.0, 2.75, -4.28, bow, true)
	lower_bar.rotation.x = 0.25
	for rx in range(-8, 9):
		heli.mk(Gfx.sphere(0.0040, 8, 5), heli.M.brushed, float(rx) * 0.052, 2.770, -4.250, bow, false)

	# Angled Side A-Pillars & Canopy Sill Longerons connecting lower frame -> main bow -> aft arch -> bulkhead
	for sd in [-1.0, 1.0]:
		# Front angled A-pillar (lower windshield corner to main bow shoulder)
		_add_beam_segment(heli, bow, Vector3(sd * 0.46, 2.75, -4.28), Vector3(sd * 0.495, 2.815, z_main), 0.038, 0.044, bow_mat, true)
		_add_beam_segment(heli, bow, Vector3(sd * 0.48, 2.36, -4.28), Vector3(sd * 0.525, 2.385, z_main), 0.036, 0.040, bow_mat, true)
		# Upper crown & shoulder longitudinal rails (main bow -> aft arch -> bulkhead)
		_add_beam_segment(heli, bow, Vector3(sd * 0.325, 3.058, z_main), Vector3(sd * aft_half[1].x, aft_half[1].y, z_aft), 0.034, 0.038, bow_mat, true)
		_add_beam_segment(heli, bow, Vector3(sd * 0.495, 2.815, z_main), Vector3(sd * aft_half[2].x, aft_half[2].y, z_aft), 0.034, 0.038, bow_mat, true)
		_add_beam_segment(heli, bow, Vector3(sd * aft_half[2].x, aft_half[2].y, z_aft), Vector3(sd * 0.525, 2.86, -2.84), 0.034, 0.038, bow_mat, true)
		_add_beam_segment(heli, bow, Vector3(sd * 0.525, 2.385, z_main), Vector3(sd * 0.545, 2.40, -2.84), 0.036, 0.042, bow_mat, true)


# ==============================================================================
# ZONE E FLIGHT CONTROLS & TANDEM ARMORED REAR INTERIOR
# ==============================================================================
func _build_flight_controls(heli: HeliBase, ck: Node3D) -> void:
	# Combat cyclic stick
	heli.cyc = heli.grp(ck, 0.0, -0.22, -0.28)
	heli.mk(Gfx.cyl(0.056, 0.032, 0.09, 14), heli.M.leather_dark, 0.0, 0.025, 0.0, heli.cyc, false)
	heli.mk(Gfx.torus(0.056, 0.004, 16, 6), heli.M.chrome, 0.0, 0.002, 0.0, heli.cyc, false)
	heli.mk(Gfx.cyl(0.015, 0.019, 0.38, 12), heli.M.gunmetal, 0.0, 0.20, 0.0, heli.cyc, false)
	heli.mk(HeliBase.rbox(0.044, 0.12, 0.052, 0.015), heli.M.rubber, 0.0, 0.41, 0.0, heli.cyc, false)
	heli.mk(Gfx.cyl(0.011, 0.013, 0.018, 10), heli.M.knurl, 0.0, 0.460, 0.018, heli.cyc, false).rotation.x = PI / 2.0
	heli.mk(Gfx.cyl(0.007, 0.007, 0.004, 10), heli.M.chrome, 0.0, 0.460, 0.027, heli.cyc, false).rotation.x = PI / 2.0
	heli.mk(Gfx.sphere(0.0075, 8, 6), heli.M.red_anod, 0.016, 0.448, 0.018, heli.cyc, false)
	heli.mk(Gfx.sphere(0.006, 8, 6), heli.M.yellow_anod, -0.015, 0.445, 0.016, heli.cyc, false)
	heli.hit("cyc", Vector3(0.12, 0.20, 0.12), 0.0, 0.38, 0.0, heli.cyc)

	# Inboard collective pitch-gas lever at x = -0.22, y = -0.12, z = +0.02 in ck (clear of mcondL/R at -0.345 / -0.305)
	heli.col = heli.grp(ck, -0.22, -0.12, 0.02)
	heli.mk(Gfx.cyl(0.030, 0.036, 0.045, 12), heli.M.leather_dark, 0.0, -0.012, 0.0, heli.col, false)
	heli.mk(Gfx.cyl(0.013, 0.017, 0.44, 12), heli.M.gunmetal, 0.0, 0.0, -0.22, heli.col, false).rotation.x = PI / 2.0
	heli.mk(Gfx.cyl(0.022, 0.022, 0.018, 14), heli.M.chrome, 0.0, 0.0, -0.39, heli.col, false).rotation.x = PI / 2.0
	heli.grip = heli.grp(heli.col, 0.0, 0.0, -0.45)
	heli.mk(Gfx.cyl(0.022, 0.022, 0.11, 16), heli.M.rubber, 0.0, 0.0, 0.0, heli.grip, false).rotation.x = PI / 2.0
	for k in 4:
		heli.mk(Gfx.torus(0.0225, 0.0024, 16, 4), heli.M.gunmetal, 0.0, 0.0, -0.042 + float(k) * 0.026, heli.grip, false)
	heli.mk(HeliBase.rbox(0.054, 0.044, 0.062, 0.010), heli.M.gunmetal, 0.0, 0.020, -0.076, heli.grip, false)
	heli.mk(Gfx.cyl(0.005, 0.005, 0.014, 8), heli.M.chrome, 0.015, 0.043, -0.074, heli.grip, false)
	heli.mk(Gfx.sphere(0.006, 8, 6), heli.M.red_anod, -0.014, 0.043, -0.076, heli.grip, false)
	heli.hit("coll", Vector3(0.075, 0.075, 0.34), 0.0, 0.0, -0.24, heli.col)
	heli.hit("twist", Vector3(0.075, 0.075, 0.14), 0.0, 0.0, -0.46, heli.col)

	# Twin brushed rudder pedals at x = +-0.12, y = -0.14, z = -0.59 in ck (actual rest z stored in _ped_rest_z!)
	_ped_rest_z = -0.59
	heli.peds.clear()
	for px in [-0.12, 0.12]:
		var p := heli.grp(ck, px, -0.14, _ped_rest_z)
		p.rotation.x = -0.48
		heli.mk(HeliBase.rbox(0.080, 0.118, 0.020, 0.006), heli.M.gunmetal, 0.0, 0.0, 0.0, p, false)
		for tk in 4:
			heli.mk(Gfx.box(0.064, 0.011, 0.005), heli.M.brushed, 0.0, -0.036 + float(tk) * 0.024, 0.011, p, false)
		heli.mk(Gfx.cyl(0.010, 0.010, 0.13, 8), heli.M.steel, px, -0.20, _ped_rest_z + 0.03, ck, false)
		heli.peds.append(p)
	heli.hit("ped", Vector3(0.30, 0.14, 0.08), 0.0, -0.14, _ped_rest_z, ck)


func _build_rear_interior(heli: HeliBase, floor_y: float) -> void:
	var bh_z := -2.84
	var bh_w := 1.06
	var bh_bot := 1.88
	var bh_top := 3.14
	var pilot_seat_z := -3.22
	var gunner_pos := Vector3(0.0, 1.56, -4.74)
	var cheek_x := 0.50
	var cheek_z0 := -3.65

	# Pilot & Front WSO/Gunner armored Kevlar/steel bucket seats
	CockpitDetail.seat_armored(heli, heli.model, Vector3(0.0, floor_y + 0.01, pilot_seat_z), armor_mat, heli.M.leather, 0.45)
	CockpitDetail.seat_armored(heli, heli.model, gunner_pos, armor_mat, heli.M.leather, 0.42)

	# Sealed rear cockpit bulkhead + upper armored dome + cabin rib arch
	var h_low := (bh_top - bh_bot) * 0.72
	var h_top := (bh_top - bh_bot) * 0.30
	heli.mk(HeliBase.rbox(bh_w, h_low, 0.07, 0.018), heli.M.quilt, 0.0, bh_bot + h_low * 0.5, bh_z, heli.model, true)
	heli.mk(HeliBase.rbox(bh_w * 0.84, h_top, 0.07, 0.018), armor_mat, 0.0, bh_top - h_top * 0.5, bh_z, heli.model, true)
	CockpitDetail.cabin_rib_arch(heli, heli.model, bh_w * 0.90, bh_bot + 0.04, bh_top, bh_z - 0.036, heli.M.gunmetal)

	var roof_len := absf(bh_z - pilot_seat_z) + 0.25
	heli.mk(HeliBase.rbox(bh_w * 0.76, 0.042, roof_len, 0.012), armor_mat, 0.0, bh_top - 0.01, bh_z - roof_len * 0.45, heli.model, true)
	for sd in [-1.0, 1.0]:
		var clen := absf(bh_z - cheek_z0)
		heli.mk(Gfx.box(0.07, 0.58, clen), armor_mat, sd * cheek_x, floor_y + 0.16, (bh_z + cheek_z0) * 0.5, heli.model, true)
		heli.mk(Gfx.box(bh_w * 0.92, 0.04, 0.55), heli.M.tread, 0.0, floor_y, bh_z - 0.25, heli.model, true)
		heli.mk(Gfx.line_tube(Vector3(sd * (bh_w * 0.38), floor_y + 0.42, bh_z - 0.05), Vector3(sd * (bh_w * 0.32), bh_top - 0.08, bh_z - 0.20), 0.011, 8), heli.M.steel, 0, 0, 0, heli.model, false)
		CockpitDetail.cable_loom(heli, heli.model, PackedVector3Array([
			Vector3(sd * (bh_w * 0.41), floor_y + 0.14, bh_z - 0.05),
			Vector3(sd * (bh_w * 0.41), floor_y + 0.58, bh_z - 0.05),
			Vector3(sd * (bh_w * 0.35), bh_top - 0.14, bh_z - 0.05),
		]), 0.008)

	# Rear bulkhead equipment: LRU avionics bay, АЗС CB matrix, Halon fire extinguisher, first-aid kit, МИ-24В placard
	var bay_x := bh_w * 0.31
	var face_z := bh_z - 0.045
	CockpitDetail.avionics_bay(heli, heli.model, Vector3(-bay_x, floor_y + 0.56, face_z - 0.045), Vector3(0, PI, 0), 0.26, 0.38, 0.10, "soviet")
	CockpitDetail.circuit_breaker_bank(heli, heli.model, Vector3(bay_x, floor_y + 0.68, face_z - 0.008), Vector3(0, PI, 0), 4, 3, 0.036, 0.038, "АЗС")
	CockpitDetail.fire_extinguisher(heli, heli.model, Vector3(bay_x + 0.03, floor_y + 0.34, face_z - 0.038), Vector3(0, PI, 0), 0.85)
	CockpitDetail.first_aid_kit(heli, heli.model, Vector3(-bay_x, floor_y + 0.22, face_z - 0.028), Vector3(0, PI, 0), true)
	CockpitDetail.placard(heli, heli.model, Vector3(0.0, bh_top - 0.14, face_z - 0.008), Vector3(0, PI, 0), 0.26, 0.038, "МИ-24В · ЗАДНЯЯ ПЕРЕБОРКА", "АЗС · ОГНЕТУШИТЕЛЬ · БРЭО", "dark")

	var rear_l := OmniLight3D.new()
	rear_l.light_color = Color("ffe8cc")
	rear_l.light_energy = 0.20
	rear_l.light_specular = 0.0
	rear_l.omni_range = 1.8
	rear_l.omni_attenuation = 1.6
	rear_l.position = Vector3(0.0, floor_y + 0.78, bh_z - 0.26)
	heli.model.add_child(rear_l)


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

	# 7. Red Cockpit Night Lighting Rig (КРАСНЫЙ ПОДСВЕТ / Shift+F)
	for lm in arufosh_mats:
		(lm as StandardMaterial3D).emission_energy_multiplier = 3.5 if dome_on else 0.12
	if heli.dome_lens_mat:
		heli.dome_lens_mat.emission_energy_multiplier = 3.5 if dome_on else 0.18

	if "dome_light" in heli and heli.dome_light:
		heli.dome_light.light_color = Color("ff2814")
		heli.dome_light.light_energy = 1.65 if dome_on else 0.0
		heli.dome_light.omni_range = 3.5
		heli.dome_light.light_specular = 0.18
	if heli.ck_panel_light:
		heli.ck_panel_light.light_color = Color("ff3218")
		heli.ck_panel_light.light_energy = 0.95 if dome_on else (0.12 if el else 0.0)
		heli.ck_panel_light.light_specular = 0.0
	if heli.ck_fill_light:
		heli.ck_fill_light.light_energy = 0.10 if dome_on else 0.28

	var bl_e := 0.92 if dome_on else (0.12 if el else 0.0)
	var nr_e := 0.85 if dome_on else 0.0
	var red_tint := Color(1.0, 0.20, 0.10)
	for pm in _panel_mats:
		if pm is ShaderMaterial:
			pm.set_shader_parameter("backlight_tint", red_tint)
			pm.set_shader_parameter("backlight_energy", bl_e)
			pm.set_shader_parameter("night_red_tint", red_tint)
			pm.set_shader_parameter("night_red_energy", nr_e)

	var metal_red := 0.035 if dome_on else 0.0
	for pmat in _painted_mats:
		if pmat is ShaderMaterial:
			pmat.set_shader_parameter("night_red_energy", metal_red)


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
