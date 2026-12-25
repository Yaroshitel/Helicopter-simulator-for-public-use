class_name Mi8 extends HeliBase
## Mil Mi-8MTV model, cockpit (main panel, centre console, overhead) and animation.

const K8 := [[-7.76, .04, 1.42, 1.28], [-7.68, .28, 1.56, 1.14], [-7.44, .64, 1.76, .88], [-7.12, .90, 1.92, .68], [-6.88, 1.08, 2.48, .58], [-6.3, 1.21, 2.83, .52], [-5.6, 1.25, 2.94, .5], [-5.0, 1.26, 2.96, .5], [1.4, 1.26, 2.96, .5], [2.4, 1.22, 2.93, .6], [3.1, 1.05, 2.88, .95], [3.5, .75, 2.82, 1.6], [3.65, .5, 2.8, 2.0]]
const O8 := {nx = 3.4, nt = 2.4, nb = 4.0}
const PORTS := [-3.95, -2.75, -1.55, -.35, .85, 2.05]
const BLI := {cz = -5.8, cy = 2.18, hz = .41, hy = .45, e = 4.5, bul = .17}
const DOOR := {z0 = -4.5, z1 = -3.42, y0 = 1.0, y1 = 2.5}

## theta (left side) of the door's top and bottom edges on the fuselage section
func door_th() -> Array:
	var o := []
	for y in [DOOR.y1, DOOR.y0]:
		var a := PI / 2; var b := 1.5 * PI
		for i in 40:
			var m := (a + b) / 2
			if sec_pt(K8, (DOOR.z0 + DOOR.z1) / 2, m, O8).y > y: a = m
			else: b = m
		o.append((a + b) / 2)
	return o

var MM: Node3D; var rT: Node3D; var rS: Node3D; var bl: Array = []; var bz: MeshInstance3D; var sw: Node3D; var tS: Node3D
var sticks: Array = []; var col: Node3D; var grp_: Node3D; var pd: Array = []; var nav8: Array = []; var bcn: Array = []; var ldgs: Array = []; var ldg_flood: SpotLight3D; var taxi_omni: OmniLight3D; var dome_light: OmniLight3D
var cl: Array = []; var rbH: Node3D; var selK: Node3D; var apuS: StandardMaterial3D; var stB: StandardMaterial3D; var SW8: Array = []
var pn8_vp: SubViewport; var cn8_vp: SubViewport; var oh8_vp: SubViewport; var draws: Array = []
var _last_cn_key := ""; var _last_oh_key := ""
var fans8: Array = []; var dome_lens_mat: StandardMaterial3D; var arufosh_mats: Array = []
var cabin_light: OmniLight3D = null
var G8: Array = []; var WIN: Array = []
var ang := 0.0; var tra := 0.0
var P8: StandardMaterial3D; var OL: StandardMaterial3D

func _init(s: Sim) -> void:
	sim = s; _init_mats(); _init_mi8_mats(); name = "Mi8"
	model = Node3D.new(); model.position.y = -1.9; add_child(model); MM = model
	var path := str(sim.SPEC.get("model_path", ""))
	if path == "":
		path = "res://models/mi8.glb"
	var scene_root := _load_glb_scene(path)
	scene_root.name = "MeshRoot"
	model.add_child(scene_root)
	_bind_glb_nodes(scene_root)
	_tune_materials(scene_root)
	_setup_lights(scene_root)
	_cockpit()
	_cockpit_extras()

func _init_mi8_mats() -> void:
	M.inner8 = StandardMaterial3D.new(); M.inner8.albedo_color = Color("5a7673"); M.inner8.roughness = .86; M.inner8.cull_mode = BaseMaterial3D.CULL_FRONT
	M.inner8.normal_enabled = true; M.inner8.normal_texture = _TEX_NRM_CRK; M.inner8.uv1_scale = Vector3(50, 50, 1)
	M.pan8 = crinkle_mat(Color("2b7f7c"), 0.58, 0.14, 18.0)
	M.subpanel_bezel = surf_mat(Color("16181c"), Color("0e1013"), 0.72, 0.12, 20.0, 1.4, 0.0, 0.12, 0.045)
	M.wall = surf_mat(Color("466567"), Color("2c4244"), 0.80, 0.08, 7.0, 1.5, 2.0, 0.12, 0.045)
	M.tread = surf_mat(Color("666e76"), Color("343a40"), 0.48, 0.56, 7.5, 1.8, 1.0, 0.22, 0.06)
	M.panel = M.pan8

func _mi8_panel_quad(w: float, h: float, ps: float, p: Node3D, drawer: Control, top_shadow := 0.36, grain_str := 0.55) -> SubViewport:
	_ensure_cockpit_assets()
	var vp := SubViewport.new()
	vp.size = Vector2i(int(w * ps), int(h * ps))
	vp.transparent_bg = false
	vp.msaa_2d = Viewport.MSAA_2X
	vp.render_target_update_mode = SubViewport.UPDATE_ONCE
	vp.disable_3d = true
	drawer.size = Vector2(vp.size)
	vp.add_child(drawer)
	add_child(vp)

	var sh_mi8: Shader = load("res://shaders/cockpit/mi8_panel.gdshader")
	var m := ShaderMaterial.new()
	m.shader = sh_mi8
	m.set_shader_parameter("panel_tex", vp.get_texture())
	m.set_shader_parameter("grain_tex", _TEX_NOISE_CRK)
	m.set_shader_parameter("grain_scale", Vector2(maxf(12.0, w * 36.0), maxf(12.0, h * 36.0)))
	m.set_shader_parameter("grain_strength", grain_str)
	m.set_shader_parameter("base_roughness", 0.64)
	m.set_shader_parameter("base_metallic", 0.14)
	m.set_shader_parameter("top_shadow", top_shadow)
	m.set_shader_parameter("edge_ao", 0.18)
	m.set_shader_parameter("emission_base", 0.22)
	m.set_shader_parameter("backlight_energy", 0.0)
	m.set_shader_parameter("backlight_tint", Color(0.95, 0.96, 1.0))
	m.set_shader_parameter("night_red_energy", 0.0)
	m.set_shader_parameter("night_red_tint", Color(0.95, 0.05, 0.03))
	panel_mats.append(m)

	var q := QuadMesh.new()
	q.size = Vector2(w, h)
	mk(q, m, 0.0, 0.0, 0.0, p, false)
	return vp

func _add_stepped_bezel_frame(parent: Node3D, x0: float, y0: float, x1: float, y1: float, bar_w := 0.008, depth := 0.0045, inward := 0.002, screws := true) -> void:
	var in_x0 := x0 + inward
	var in_x1 := x1 - inward
	var in_y0 := y0 + inward
	var in_y1 := y1 - inward
	var out_x0 := in_x0 - bar_w
	var out_x1 := in_x1 + bar_w
	var out_y0 := in_y0 - bar_w
	var out_y1 := in_y1 + bar_w
	var zc := depth * 0.5 + 0.0005
	var bev := minf(0.0014, minf(bar_w, depth) * 0.32)
	var span_x := out_x1 - out_x0
	var span_y := in_y1 - in_y0
	var cx := (out_x0 + out_x1) * 0.5
	var cy := (in_y0 + in_y1) * 0.5
	mk(rbox(span_x, bar_w, depth, bev), M.subpanel_bezel, cx, in_y1 + bar_w * 0.5, zc, parent, false)
	mk(rbox(span_x, bar_w, depth, bev), M.subpanel_bezel, cx, in_y0 - bar_w * 0.5, zc, parent, false)
	mk(rbox(bar_w, span_y, depth, bev), M.subpanel_bezel, in_x0 - bar_w * 0.5, cy, zc, parent, false)
	mk(rbox(bar_w, span_y, depth, bev), M.subpanel_bezel, in_x1 + bar_w * 0.5, cy, zc, parent, false)
	if screws:
		for sx in [in_x0 - bar_w * 0.45, in_x1 + bar_w * 0.45]:
			for sy in [in_y0 - bar_w * 0.45, in_y1 + bar_w * 0.45]:
				screw(sx, sy, depth + 0.0004, parent, 0.0028)

func _add_switch_guard_rail(parent: Node3D, p0: Vector2, p1: Vector2, z_top := 0.018) -> void:
	var pts := PackedVector3Array([
		Vector3(p0.x, p0.y, 0.001),
		Vector3(p0.x, p0.y, z_top),
		Vector3(p1.x, p1.y, z_top),
		Vector3(p1.x, p1.y, 0.001),
	])
	mk(Gfx.tube(pts, 0.0030, 6), M.chrome, 0.0, 0.0, 0.0, parent, false)

func _bind_glb_nodes(scene_root: Node3D) -> void:
	var mr := _find_node(scene_root, "MainRotorHub")
	if mr != null:
		var mr_parent := mr.get_parent()
		var mr_pos := mr.position
		var mr_rot := mr.rotation
		rT = Node3D.new(); rT.name = "RTilt"; rT.position = mr_pos; rT.rotation = mr_rot
		mr_parent.add_child(rT)
		rS = Node3D.new(); rS.name = "RSpin"
		rT.add_child(rS)
		mr_parent.remove_child(mr)
		mr.owner = null
		mr.position = Vector3.ZERO; mr.rotation = Vector3.ZERO
		rS.add_child(mr)
		bz = blur_disk(sim.R * 0.99, rT)
		bz.position.y = 0.06
	else:
		rT = grp(MM, 0, sim.HUB.y - float(sim.SPEC.model_y), 0)
		rS = grp(rT)
		bz = blur_disk(sim.R * 0.99, rT)

	var tr := _find_node(scene_root, "TailRotorHub")
	if tr != null:
		tS = tr
	else:
		tS = grp(MM, sim.TRP.x, sim.TRP.y - float(sim.SPEC.model_y), sim.TRP.z)

func _setup_lights(scene_root: Node3D) -> void:
	var le := _find_light_empties(scene_root)
	var lt := func(c: Color, pos: Vector3, r := .05) -> MeshInstance3D:
		return mk(Gfx.sphere(r, 10, 6), Gfx.unshaded(c, 6), pos.x, pos.y, pos.z, null, false)
	var p_nav_l: Vector3 = le.get("NavLeft", Vector3(-1.62, 1.28, -2.75))
	var p_nav_r: Vector3 = le.get("NavRight", Vector3(1.62, 1.28, -2.75))
	var p_nav_t: Vector3 = le.get("NavTail", Vector3(0.0, 2.65, 10.88))
	var p_str_t: Vector3 = le.get("StrobeTop", Vector3(0.0, 3.14, 5.00))
	var p_str_b: Vector3 = le.get("StrobeBot", Vector3(0.0, 0.46, -0.60))
	var p_ldg: Vector3 = le.get("LandingLight", Vector3(0.0, 0.70, -6.38))
	nav8 = [
		lt.call(Color(1, .13, .13), p_nav_l),
		lt.call(Color(.13, 1, .25), p_nav_r),
		lt.call(Color.WHITE, p_nav_t),
	]
	bcn = [
		lt.call(Color(1, .06, .06), p_str_t, .09),
		lt.call(Color(1, .06, .06), p_str_b, .09),
	]
	for dx in [-.4, .4]:
		var s := SpotLight3D.new(); s.light_color = Color("fff6e6"); s.light_energy = 0
		s.spot_range = 650; s.spot_angle = 36; s.spot_attenuation = 0.50; s.spot_angle_attenuation = 0.65
		s.position = p_ldg + Vector3(dx, 0.0, 0.0)
		MM.add_child(s); s.look_at_from_position(s.position, Vector3(p_ldg.x + dx, -1.6, p_ldg.z - 18.0)); ldgs.append(s)
	ldg_flood = SpotLight3D.new(); ldg_flood.light_color = Color("fff1d8"); ldg_flood.light_energy = 0
	ldg_flood.spot_range = 190; ldg_flood.spot_angle = 68; ldg_flood.spot_attenuation = 0.62; ldg_flood.spot_angle_attenuation = 0.55
	ldg_flood.position = p_ldg + Vector3(0, 0.05, 0)
	MM.add_child(ldg_flood); ldg_flood.look_at_from_position(ldg_flood.position, Vector3(0, -5.0, p_ldg.z - 10.0))
	taxi_omni = OmniLight3D.new(); taxi_omni.light_color = Color("ffeed4"); taxi_omni.light_energy = 0
	taxi_omni.omni_range = 34; taxi_omni.omni_attenuation = 1.05; taxi_omni.position = p_ldg + Vector3(0, 0.15, -0.4)
	MM.add_child(taxi_omni)
	dome_light = OmniLight3D.new(); dome_light.light_color = Color("e0120c"); dome_light.light_energy = 0
	dome_light.light_specular = 0.08; dome_light.omni_range = 2.2; dome_light.omni_attenuation = 1.6
	dome_light.shadow_enabled = false
	dome_light.position = Vector3(0, 2.55, -5.60)
	MM.add_child(dome_light)

# ---------- glazing geometry helpers (ported) ----------
func sec8(z: float) -> Dictionary:
	var hw := maxf(cr(K8, z, 1), .002); var yt := cr(K8, z, 2); var yb := cr(K8, z, 3)
	return {hw = hw, yt = yt, yb = yb, yc = yb + .42 * (yt - yb)}
func nY8(s: Dictionary, y: float) -> Array:
	return [(y - s.yc) / (s.yt - s.yc), O8.nt] if y >= s.yc else [(s.yc - y) / (s.yc - s.yb), O8.nb]
func in_sec8(z: float, x: float, y: float) -> bool:
	var s := sec8(z); var ne := nY8(s, y)
	return pow(absf(x) / s.hw, O8.nx) + pow(maxf(ne[0], 0), ne[1]) < 1
func front_z(x: float, y: float) -> float:
	var a := -7.62; var b := -4.9
	for i in 30:
		var m := (a + b) / 2
		if in_sec8(m, x, y): b = m
		else: a = m
	return b
func side_x(z: float, y: float) -> float:
	var s := sec8(z); var ne := nY8(s, y)
	return s.hw * pow(maxf(0, 1 - pow(clampf(ne[0], 0, 1), ne[1])), 1 / O8.nx)
static func rpoly(pts: Array, r: float, n := 6) -> Array:
	var o := []
	for i in pts.size():
		var a: Array = pts[(i + pts.size() - 1) % pts.size()]; var p: Array = pts[i]; var b: Array = pts[(i + 1) % pts.size()]
		var u := Vector2(a[0] - p[0], a[1] - p[1]); var v := Vector2(b[0] - p[0], b[1] - p[1])
		var k := minf(r, minf(u.length() * .45, v.length() * .45))
		var A := Vector2(p[0], p[1]) + u.normalized() * k; var B := Vector2(p[0], p[1]) + v.normalized() * k; var P := Vector2(p[0], p[1])
		for j in n + 1:
			var t := float(j) / n; var q := (1 - t) * (1 - t) * A + 2 * t * (1 - t) * P + t * t * B; o.append([q.x, q.y])
	return o
static func sell(cx: float, cy: float, hx: float, hy: float, e := 4.0, n := 48, k := 1.0) -> Array:
	var o := []
	for i in n:
		var a := float(i) / n * TAU; var c := cos(a); var s := sin(a)
		o.append([cx + k * hx * signf(c) * pow(absf(c), 2 / e), cy + k * hy * signf(s) * pow(absf(s), 2 / e)])
	return o
static func in_p(P: Array, x: float, y: float) -> bool:
	var c := false; var j := P.size() - 1
	for i in P.size():
		var xi: float = P[i][0]; var yi: float = P[i][1]; var xj: float = P[j][0]; var yj: float = P[j][1]
		if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi: c = not c
		j = i
	return c
func w3(w: Dictionary, sd: int, a: float, b: float) -> Vector3:
	return Vector3(sd * a, b, front_z(a, b)) if w.f else Vector3(sd * side_x(a, b), b, a)

func _cockpit() -> void:
	setup_cockpit_lighting(cam_seat() - Vector3(0, -1.9, 0), false, true)
	# Tapered aluminum diamond-treadplate cockpit floor fitted cleanly inside Mi8_InteriorHull (no cheek boxes needed: Mi8_InteriorHull is opaque 360 deg)
	var fl_st := SurfaceTool.new(); fl_st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var fl_prof := [[-7.08, .85], [-6.85, .99], [-6.48, 1.08], [-6.12, 1.12], [-5.32, 1.14], [-4.55, 1.14]]
	var fl_v := func(p: Vector3):
		fl_st.set_uv(Vector2(p.x * .5 + .5, p.z * .5))
		fl_st.add_vertex(p)
	var fl_add_quad := func(a: Vector3, b: Vector3, c: Vector3, d: Vector3):
		fl_v.call(a); fl_v.call(b); fl_v.call(c)
		fl_v.call(a); fl_v.call(c); fl_v.call(d)
	for i in fl_prof.size() - 1:
		var z0: float = fl_prof[i][0]; var w0: float = fl_prof[i][1]
		var z1: float = fl_prof[i + 1][0]; var w1: float = fl_prof[i + 1][1]
		fl_add_quad.call(Vector3(-w0, .975, z0), Vector3(w0, .975, z0), Vector3(w1, .975, z1), Vector3(-w1, .975, z1))
		fl_add_quad.call(Vector3(-w1, .925, z1), Vector3(w1, .925, z1), Vector3(w0, .925, z0), Vector3(-w0, .925, z0))
		fl_add_quad.call(Vector3(-w0, .925, z0), Vector3(-w0, .975, z0), Vector3(-w1, .975, z1), Vector3(-w1, .925, z1))
		fl_add_quad.call(Vector3(w1, .925, z1), Vector3(w1, .975, z1), Vector3(w0, .975, z0), Vector3(w0, .925, z0))
	fl_add_quad.call(Vector3(-fl_prof[0][1], .925, fl_prof[0][0]), Vector3(fl_prof[0][1], .925, fl_prof[0][0]), Vector3(fl_prof[0][1], .975, fl_prof[0][0]), Vector3(-fl_prof[0][1], .975, fl_prof[0][0]))
	fl_add_quad.call(Vector3(-fl_prof[-1][1], .925, fl_prof[-1][0]), Vector3(fl_prof[-1][1], .925, fl_prof[-1][0]), Vector3(fl_prof[-1][1], .975, fl_prof[-1][0]), Vector3(-fl_prof[-1][1], .975, fl_prof[-1][0]))
	fl_add_quad.call(Vector3(-1.00, .76, fl_prof[-1][0]), Vector3(1.00, .76, fl_prof[-1][0]), Vector3(1.00, .925, fl_prof[-1][0]), Vector3(-1.00, .925, fl_prof[-1][0]))
	fl_st.generate_normals(); mk(fl_st.commit(), M.tread, 0, 0, 0, null, false)
	# Left & right Soviet turquoise side switch consoles densely populated with gleaming toggles, guards, knobs & breakers
	for sd in [-1, 1]:
		var cons := grp(MM, sd * .98, 1.26, -5.65)
		mk(rbox(.32, .34, 1.2, .03), M.pan8, 0, 0, 0, cons, false)
		CockpitDetail.populate_side_console(self, cons, .30, 1.12, .172, "soviet", float(sd))
	# Twin green sun visors tucked under upper windshield brow, ceiling-mounted dome fixture, windscreen grab handles & wire looms
	dome_lens_mat = CockpitDetail.dome_fixture(self, MM, Vector3(0, 2.91, -5.28), Vector3.ZERO, false)
	for sd in [-1.0, 1.0]:
		CockpitDetail.sun_visor(self, MM, Vector3(sd * .40, 2.68, -6.40), Vector3(1.25, -sd * .10, -sd * .08), .36, .095, true)
		CockpitDetail.cable_loom(self, MM, PackedVector3Array([Vector3(sd * 1.13, 1.46, -6.12), Vector3(sd * 1.16, 1.46, -5.65), Vector3(sd * 1.16, 1.46, -5.08)]), .010)
		# Overhead grab handle anchored cleanly to inner ceiling
		mk(Gfx.line_tube(Vector3(sd * .72, 2.68, -5.92), Vector3(sd * .72, 2.68, -5.58), .010, 8), M.gunmetal, 0, 0, 0, MM, false)
		for gz in [-5.92, -5.58]:
			mk(Gfx.line_tube(Vector3(sd * .72, 2.68, gz), Vector3(sd * .72, 2.76, gz), .008, 6), M.gunmetal, 0, 0, 0, MM, false)

	var armor := surf_mat(Color("4c5c52"), Color("344038"), 0.58, 0.44, 10.0, 1.4, 0.0, 0.18, 0.05)
	var belt := surf_mat(Color("3c4c3e"), Color("28342a"), 0.86, 0.0, 12.0, 1.2, 0.0, 0.08, 0.04)
	for x in [-.55, .55]:
		mk(rbox(.56, .1, .52, .04), M.gunmetal, x, 1.27, -5.25)
		mk(rbox(.52, .12, .48, .05), M.leather, x, 1.36, -5.25)
		var bk := grp(MM, x, 1.8, -4.97); bk.rotation.x = -.1
		mk(rbox(.52, .76, .1, .05), M.leather, 0, 0, 0, bk)
		for yy in [-.2, 0, .2]: mk(Gfx.box(.44, .008, .012), M.black, 0, yy, .05, bk)
		mk(rbox(.6, 1.0, .03, .012), armor, 0, .1, -.08, bk)
		mk(rbox(.3, .18, .09, .04), M.leather, x, 2.32, -4.94)
		for sd in [-1, 1]:
			var sb_a := Vector3(x + sd * .12, 2.2, -4.98)
			var sb_b := Vector3(x + sd * .06, 1.45, -5.45)
			var sb_mid := (sb_a + sb_b) * 0.5
			mk(Gfx.line_tube(sb_a - sb_mid, sb_b - sb_mid, .022, 4), belt, sb_mid.x, sb_mid.y, sb_mid.z).scale = Vector3(1, 1, .3)
		mk(Gfx.cyl(.048, .048, .015, 16), M.chrome, x, 1.46, -5.48).rotation.x = PI / 2
		mk(Gfx.cyl(.018, .018, .018, 12), M.red_anod, x, 1.46, -5.482).rotation.x = PI / 2
	# cockpit rear bulkhead: follows the fuselage section, with a doorway to the cabin
	var zb := -4.55; var outl := []
	for i in 64:
		var q := sec_pt(K8, zb, i / 64.0 * TAU, O8); outl.append(Vector2(q.x * .96, 1.0 + (q.y - 1.0) * .96))
	for sd in [1, -1]:
		var half := []
		for q in outl:
			if sd * q.x > 0 and q.y > .95: half.append(q)
		half.sort_custom(func(a, b): return atan2(a.y - 1.9, sd * a.x) > atan2(b.y - 1.9, sd * b.x))
		var poly := PackedVector2Array([Vector2(0, 2.55)])
		for q in half: poly.append(q)
		poly.append(Vector2(sd * .45, .95)); poly.append(Vector2(sd * .45, 2.55))
		var tri := Geometry2D.triangulate_polygon(poly)
		if tri.is_empty(): poly.reverse(); tri = Geometry2D.triangulate_polygon(poly)
		var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
		for f in [.025, -.025]:
			for k in range(0, tri.size(), 3):
				var ids := [tri[k], tri[k + 1], tri[k + 2]] if (f > 0) == (sd > 0) else [tri[k], tri[k + 2], tri[k + 1]]
				for ii in ids: st.add_vertex(Vector3(poly[ii].x, poly[ii].y, zb + f))
		st.generate_normals(); mk(st.commit(), M.wall, 0, 0, 0, null, false)
	# Detailed rear cockpit bulkhead: Halon fire bottle, CB panel, LRU radio/avionics rack, headset, First Aid kit & FE jump-seat
	CockpitDetail.fire_extinguisher(self, MM, Vector3(.76, 1.32, -4.64), Vector3(0, PI, 0), 1.12)
	CockpitDetail.circuit_breaker_bank(self, MM, Vector3(.76, 2.02, -4.59), Vector3(0, PI, 0), 6, 3, .052, .054, "АЗС / CIRCUIT BREAKERS")
	CockpitDetail.avionics_bay(self, MM, Vector3(-.78, 1.66, -4.70), Vector3(0, PI, 0), .44, .62, .22, "soviet")
	CockpitDetail.headset(self, MM, Vector3(-.76, 2.18, -4.61), Vector3(0, PI, 0), true)
	# Coiled intercom headset cord draping down to rear-bulkhead jack box (clear of all windows)
	var cord_pts := PackedVector3Array()
	for ci in 26:
		var ct := float(ci) / 25.0
		var ang_c := ct * TAU * 4.5
		cord_pts.append(Vector3(-0.77 - 0.06 * ct + cos(ang_c) * 0.011, lerpf(2.07, 1.58, ct), -4.615 - 0.015 * sin(ct * PI) + sin(ang_c) * 0.011))
	mk(Gfx.tube(cord_pts, 0.0032, 6), M.rubber, 0, 0, 0, MM, false)
	mk(rbox(.055, .075, .026, .005), M.gunmetal, -0.83, 1.56, -4.60, MM, false)
	mk(Gfx.cyl(.007, .007, .016, 10), M.chrome, -0.83, 1.58, -4.615, MM, false).rotation.x = PI / 2
	CockpitDetail.first_aid_kit(self, MM, Vector3(.76, 1.68, -4.62), Vector3(0, PI, 0), true)
	CockpitDetail.placard(self, MM, Vector3(0, 2.48, -4.585), Vector3(0, PI, 0), .34, .046, "МИ-8МТВ · ГРУЗОВАЯ КАБИНА", "ВЫХОД / CARGO BAY", "dark")
	# Scuffed dark rubber footwell wear mats in cockpit pedal bays (clear of pedal travel)
	for px_w in [-0.55, 0.55]:
		mk(rbox(.40, .006, .34, .003), M.rubber, px_w, 0.978, -5.92, MM, false)
	# Fold-down Flight Engineer jump-seat in center aisle behind console
	mk(rbox(.38, .06, .34, .016), M.leather, 0, 1.24, -4.92, MM, false)
	mk(Gfx.cyl(.014, .014, .32, 8), M.steel, 0, 1.08, -4.92, MM, false)
	# Full enclosed Mi-8MTV troop & cargo cabin: treadplate floor, wainscot quilted sidewalls (below portholes), structural ceiling ribs, troop benches & contoured rear clamshell ramp!
	mk(Gfx.box(2.04, .06, 5.55), M.tread, 0, .79, -1.775, null, false)
	var cf_st := SurfaceTool.new(); cf_st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var cf_w0 := 1.02; var cf_w1 := .78; var cf_z0 := 1.00; var cf_z1 := 2.52
	var cf_v := func(p: Vector3):
		cf_st.set_uv(Vector2(p.x * .5 + .5, p.z * .5))
		cf_st.add_vertex(p)
	cf_v.call(Vector3(-cf_w0, .82, cf_z0)); cf_v.call(Vector3(cf_w0, .82, cf_z0)); cf_v.call(Vector3(cf_w1, .82, cf_z1))
	cf_v.call(Vector3(-cf_w0, .82, cf_z0)); cf_v.call(Vector3(cf_w1, .82, cf_z1)); cf_v.call(Vector3(-cf_w1, .82, cf_z1))
	cf_v.call(Vector3(-cf_w1, .76, cf_z1)); cf_v.call(Vector3(cf_w1, .76, cf_z1)); cf_v.call(Vector3(cf_w0, .76, cf_z0))
	cf_v.call(Vector3(-cf_w1, .76, cf_z1)); cf_v.call(Vector3(cf_w0, .76, cf_z0)); cf_v.call(Vector3(-cf_w0, .76, cf_z0))
	cf_st.generate_normals(); mk(cf_st.commit(), M.tread, 0, 0, 0, null, false)
	var bench_m := surf_mat(Color("3c4944"), Color("26302c"), 0.88, 0.0, 10.0, 1.4, 0.0, 0.08, 0.04)
	var rib_m := surf_mat(Color("566862"), Color("3c4b46"), 0.64, 0.24, 14.0, 1.5, 0.0, 0.14, 0.05)
	for sd in [-1.0, 1.0]:
		# Wainscot quilted Soviet acoustic sidewall liners (y = 0.90..1.62, z <= 1.45, inside Mi8_InteriorHull and well below portholes at y = 1.875..2.245) + overhead grab rail
		mk(Gfx.box(.045, .72, 5.75), M.quilt, sd * 1.05, 1.26, -1.425, MM, false)
		mk(Gfx.line_tube(Vector3(sd * .88, 2.42, -4.25), Vector3(sd * .88, 2.42, 2.35), .014, 8), M.steel, 0, 0, 0, MM, false)
		# Lower-wall hydraulic/wiring conduit with P-clamps strictly below portholes (y = 1.72 < 1.875)
		CockpitDetail.cable_loom(self, MM, PackedVector3Array([Vector3(sd * 1.06, 1.72, -4.15), Vector3(sd * 1.06, 1.72, -2.15), Vector3(sd * 1.06, 1.72, -0.15), Vector3(sd * 1.06, 1.72, 1.85)]), .009)
		# Floor cargo tie-down rail along cabin edges
		mk(Gfx.box(.045, .008, 5.20), M.gunmetal, sd * 0.62, 0.822, -1.65, MM, false)
		# Continuous padded troop bench seat & padded backrest along both sides + tubular leg frames
		mk(rbox(.38, .055, 6.0, .018), bench_m, sd * .90, 1.24, -.85, MM, false)
		mk(rbox(.065, .36, 6.0, .018), bench_m, sd * 1.06, 1.54, -.85, MM, false)
		for k in 7:
			var lz := -3.65 + k * .93
			mk(Gfx.cyl(.014, .014, .44, 8), M.steel, sd * .74, 1.01, lz, MM, false)
			mk(Gfx.line_tube(Vector3(sd * .74, 1.22, lz), Vector3(sd * 1.06, 1.22, lz), .012, 8), M.steel, 0, 0, 0, MM, false)
	# 7 structural fuselage ceiling ribs fitted cleanly inside Mi8_InteriorHull between portholes + 3 overhead cargo dome lights
	var rib_zs := [-4.35, -3.35, -2.15, -0.95, 0.25, 1.45, 2.38]
	for rz in rib_zs:
		var rw := 1.76 if rz > 2.0 else 1.82
		var ry := 2.60 if rz > 2.0 else 2.65
		CockpitDetail.cabin_rib_arch(self, MM, rw, .82, ry, rz, rib_m)
	for lz in [-3.1, -.8, 1.4]:
		CockpitDetail.ceiling_light(self, MM, Vector3(0, 2.86, lz), .30, true)
	# Sealed contoured rear clamshell cargo ramp bulkhead at z = 2.52 (fitted inside Mi8_InteriorHull) with twin hydraulic cylinders & hazard stripe!
	var z_clam := 2.52; var c_pts := PackedVector2Array()
	for i in 48:
		var qc := sec_pt(K8, z_clam, i / 48.0 * TAU, O8)
		c_pts.append(Vector2(clampf(qc.x * .93, -.88, .88), maxf(.78, 1.75 + (qc.y - 1.75) * .93)))
	var c_tri := Geometry2D.triangulate_polygon(c_pts)
	if c_tri.is_empty(): c_pts.reverse(); c_tri = Geometry2D.triangulate_polygon(c_pts)
	var c_st := SurfaceTool.new(); c_st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for fv in [-.045, .045]:
		var f: float = float(fv)
		for k in range(0, c_tri.size(), 3):
			var p0: Vector2 = c_pts[c_tri[k]]; var p1: Vector2 = c_pts[c_tri[k + 1]]; var p2: Vector2 = c_pts[c_tri[k + 2]]
			var ccw: bool = (p1 - p0).cross(p2 - p0) > 0.0
			var flip_tri: bool = (f < 0.0) != ccw
			var ids := [c_tri[k], c_tri[k + 2], c_tri[k + 1]] if flip_tri else [c_tri[k], c_tri[k + 1], c_tri[k + 2]]
			for ii in ids:
				c_st.set_uv(Vector2(c_pts[ii].x * .5 + .5, c_pts[ii].y * .5))
				c_st.add_vertex(Vector3(c_pts[ii].x, c_pts[ii].y, z_clam + f))
	c_st.generate_normals(); mk(c_st.commit(), rib_m, 0, 0, 0, MM, false)
	mk(Gfx.box(.022, 1.72, .025), M.black, 0, 1.70, 2.47, MM, false)
	for sd in [-1.0, 1.0]:
		mk(Gfx.line_tube(Vector3(sd * .78, .92, 2.42), Vector3(sd * .78, 2.24, 2.42), .028, 10), M.chrome, 0, 0, 0, MM, false)
		mk(Gfx.box(.62, .065, .014), M.yellow_anod, sd * .42, 1.06, 2.46, MM, false)
	cabin_light = OmniLight3D.new(); cabin_light.light_color = Color("fff0d8"); cabin_light.light_energy = .55; cabin_light.light_specular = 0.0; cabin_light.shadow_enabled = false; cabin_light.omni_range = 6.5; cabin_light.position = Vector3(0, 2.55, -1.1); MM.add_child(cabin_light)
	# Controls: cyclic sticks with rubber boots, combat grips, chrome trim hat & red release button
	for x in [-.55, .55]:
		var g := grp(MM, x, .97, -5.85)
		mk(Gfx.cyl(.09, .05, .12, 16), M.leather_dark, 0, .06, 0, g)
		mk(Gfx.torus(.09, .005, 18, 6), M.chrome, 0, .006, 0, g)
		mk(Gfx.cyl(.022, .03, .64, 12), M.gunmetal, 0, .32, 0, g)
		mk(rbox(.065, .16, .075, .025), M.rubber, 0, .71, 0, g)
		mk(Gfx.cyl(.009, .009, .022, 10), M.red_anod, .0, .79, -.03, g).rotation.x = PI / 2
		mk(rbox(.024, .014, .022, .005), M.chrome, -.03, .76, -.02, g)
		mk(Gfx.cyl(.012, .010, .016, 8), M.knurl, .02, .79, .01, g)
		sticks.append(g)
	hit("cyc", Vector3(.14, .25, .14), 0, .62, 0, sticks[0])
	col = grp(MM, -.95, 1.2, -5.15)
	mk(Gfx.cyl(.025, .03, .72, 12), M.gunmetal, 0, 0, -.36, col).rotation.x = PI / 2
	mk(Gfx.cyl(.038, .038, .025, 16), M.chrome, 0, 0, -.64, col).rotation.x = PI / 2
	grp_ = grp(col, 0, 0, -.74)
	mk(Gfx.cyl(.036, .036, .16, 16), M.rubber, 0, 0, 0, grp_).rotation.x = PI / 2
	for k in 5: mk(Gfx.torus(.0365, .003, 18, 5), M.gunmetal, 0, 0, -.06 + k * .03, grp_)
	mk(Gfx.box(.014, .024, .16), M.red_anod, 0, .036, 0, grp_)
	mk(rbox(.072, .054, .078, .012), M.gunmetal, 0, .025, -.10, grp_)
	hit("coll", Vector3(.1, .1, .4), 0, 0, -.36, col); hit("twist", Vector3(.1, .1, .17), 0, 0, -.74, col)
	for x in [-.69, -.41]:
		var p := grp(MM, x, 1.06, -6.12); p.rotation.x = -.5
		mk(rbox(.10, .16, .028, .008), M.gunmetal, 0, 0, 0, p, false)
		for k in 4: mk(Gfx.box(.082, .014, .006), M.brushed, 0, -.05 + k * .033, .015, p, false)
		pd.append(p)
	for x in [.41, .69]:
		var p2 := grp(MM, x, 1.06, -6.12); p2.rotation.x = -.5
		mk(rbox(.10, .16, .028, .008), M.gunmetal, 0, 0, 0, p2, false)
		for k in 4: mk(Gfx.box(.082, .014, .006), M.brushed, 0, -.05 + k * .033, .015, p2, false)
	hit("ped", Vector3(.4, .2, .12), -.55, 1.06, -6.12, MM)
	# Panels (main, centre console, overhead) with dedicated mi8_panel.gdshader & open-windowed stepped matte-black bezel frames
	var mkpan := func(w: float, h: float, pos: Vector3, rx: float, d: Gauges, top_sh := 0.34, depth := 0.16) -> Array:
		var G := grp(MM, pos.x, pos.y, pos.z); G.rotation.x = rx
		d.heli = self; d.PS = 1000; draws.append(d)
		var vp := _mi8_panel_quad(w, h, 1000, G, d, top_sh, 0.54)
		mk(rbox(w + .05, h + .05, depth, minf(.02, depth * .4)), M.pan8, 0, 0, -depth * .5 - .001, G)
		for sx in [-w * .47, w * .47]:
			for sy in [-h * .46, h * .46]:
				screw(sx, sy, .003, G, .005)
		return [G, vp]
	_g8()
	var r := mkpan.call(1.6, .5, Vector3(0, 1.78, -6.25), -.25, Mi8Main.new(), 0.36); var pnG: Node3D = r[0]; pn8_vp = r[1]
	# Open-windowed stepped matte-black chamfered subpanel bezel frames on pnG (leaving all dials & annunciators 100% open)
	_add_stepped_bezel_frame(pnG, -0.780, -0.165, -0.285, 0.178, 0.008, 0.0045, 0.002, true)
	_add_stepped_bezel_frame(pnG, -0.270, -0.165,  0.298, 0.178, 0.008, 0.0045, 0.002, true)
	_add_stepped_bezel_frame(pnG,  0.315, -0.165,  0.780, 0.178, 0.008, 0.0045, 0.002, true)
	_add_stepped_bezel_frame(pnG, -0.758,  0.186,  0.750, 0.226, 0.006, 0.0038, 0.001, false)
	var gs_n := CockpitDetail.glareshield(self, pnG, 1.74, .30, .275, .08, "soviet")
	for gsc in gs_n.get_children():
		for gc in gsc.get_children():
			if gc is MeshInstance3D and gc.material_override is StandardMaterial3D:
				var gm := gc.material_override as StandardMaterial3D
				if gm.shading_mode == BaseMaterial3D.SHADING_MODE_UNSHADED:
					arufosh_mats.append(gm)
	CockpitDetail.placard(self, pnG, Vector3(-.52, .273, .235), Vector3(-.18, 0, 0), .24, .026, "МИ-8МТВ · ОГРАНИЧЕНИЯ", "VNE 250 КМ/Ч · НВ 92-97%", "dark")
	CockpitDetail.placard(self, pnG, Vector3(.52, .273, .235), Vector3(-.18, 0, 0), .22, .026, "ВНИМАНИЕ / CAUTION", "ТГ < 750°C ПРИ ЗАПУСКЕ", "yellow")
	r = mkpan.call(.6, .46, Vector3(0, 1.28, -5.82), -1.0, Mi8Console.new(), 0.18); var cnG: Node3D = r[0]; cn8_vp = r[1]
	mk(rbox(.63, .45, .6, .02), M.pan8, 0, -.04, -.32, cnG)
	# Stepped subpanel frames & protective switch-guard rails on center console
	_add_stepped_bezel_frame(cnG, -0.285,  0.035, -0.055, 0.212, 0.007, 0.0042, 0.0015, true)
	_add_stepped_bezel_frame(cnG, -0.035,  0.035,  0.285, 0.212, 0.007, 0.0042, 0.0015, true)
	_add_stepped_bezel_frame(cnG, -0.285, -0.195,  0.285, 0.015, 0.007, 0.0042, 0.0015, true)
	_add_switch_guard_rail(cnG, Vector2(-0.078, -0.118), Vector2(-0.078, -0.062), 0.018)
	_add_switch_guard_rail(cnG, Vector2( 0.112, -0.118), Vector2( 0.112, -0.062), 0.018)
	# Clipped laminated startup checklist card on port side of center console pedestal
	var clp := grp(MM, -0.325, 1.28, -5.78); clp.rotation = Vector3(-0.35, -1.25, 0.0)
	mk(rbox(.115, .155, .004, .002), M.anod, 0, 0, 0, clp, false)
	mk(rbox(.102, .140, .003, .001), M.white_ring, 0, -0.002, 0.0025, clp, false)
	mk(Gfx.box(.048, .016, .008), M.chrome, 0, 0.068, 0.004, clp, false)
	var clp_lbl := Label3D.new()
	clp_lbl.text = "МИ-8МТВ · ЗАПУСК\n1. АККУМ / НАСОСЫ\n2. ВСУ АИ-9В -> ДВ 1/2\nVNE 250 · НВ 95%"; clp_lbl.font_size = 16; clp_lbl.pixel_size = 0.00050
	clp_lbl.position = Vector3(0, -0.004, 0.0045); clp_lbl.modulate = Color("14181c"); clp_lbl.outline_size = 0
	clp.add_child(clp_lbl)
	# Braided wire looms & P-clamps from dashboard into center console & overhead aft spine
	for sd_l in [-1.0, 1.0]:
		CockpitDetail.cable_loom(self, MM, PackedVector3Array([Vector3(sd_l * 0.27, 1.50, -6.16), Vector3(sd_l * 0.30, 1.32, -5.96), Vector3(sd_l * 0.30, 1.18, -5.58)]), 0.0085)
		CockpitDetail.cable_loom(self, MM, PackedVector3Array([Vector3(sd_l * 0.34, 2.75, -5.54), Vector3(sd_l * 0.37, 2.76, -5.08), Vector3(sd_l * 0.38, 2.74, -4.64)]), 0.0090)
	r = mkpan.call(.9, .46, Vector3(0, 2.66, -5.78), PI / 2 - .45, Mi8Overhead.new(), 0.14, 0.05); var ohG: Node3D = r[0]; oh8_vp = r[1]
	# Stepped subpanel frames & protective switch-guard rail on overhead console
	_add_stepped_bezel_frame(ohG, -0.425,  0.036,  0.435, 0.206, 0.007, 0.0042, 0.0015, true)
	_add_stepped_bezel_frame(ohG, -0.340, -0.205, -0.010, 0.015, 0.007, 0.0042, 0.0015, true)
	_add_stepped_bezel_frame(ohG,  0.060, -0.205,  0.265, 0.015, 0.007, 0.0042, 0.0015, true)
	_add_stepped_bezel_frame(ohG,  0.285, -0.205,  0.435, 0.015, 0.007, 0.0042, 0.0015, true)
	_add_switch_guard_rail(ohG, Vector2(-0.405, 0.044), Vector2(0.415, 0.044), 0.016)
	for g in G8:
		CockpitDetail.gauge_bezel(self, pnG, g, true)
		hit(g.id, Vector3(g.r * 1.8, g.r * 1.8, .012), g.x, g.y, .009, pnG)
	hit("mAnn", Vector3(1.5, .034, .012), 0, .205, .006, pnG)
	# Gleaming chunky Soviet silver-bat toggles with phosphor-white tips, hinged red guards & jewel LEDs!
	var tog := func(pn: Node3D, id: String, x: float, y: float, get: Callable, guard := false):
		var tip := "red" if guard else ("yellow" if id in ["batt", "mhyd"] else "white")
		var res := CockpitDetail.toggle(self, pn, Vector3(x, y, .001), {
			guard = guard, tip = tip, led = true,
			led_col = Color("ff5030") if guard else Color("44f088"), scale = 1.08
		})
		SW8.append([res.pivot, get, res.led_mat])
		hit(id, Vector3(.055, .060, .050), 0, 0, .02, res.root)
	var btn := func(pn: Node3D, id: String, x: float, y: float, c: Color) -> StandardMaterial3D:
		var res := CockpitDetail.pushbutton(self, pn, Vector3(x, y, .001), c, false, 1.05)
		hit(id, Vector3(.055, .055, .045), 0, 0, .02, res.root)
		return res.mat
	var S := sim.S
	apuS = btn.call(cnG, "mapuS", -.21, .12, Color("2bd24c")); btn.call(cnG, "mapuX", -.12, .12, Color("d22222"))
	selK = CockpitDetail.rotary(self, cnG, Vector3(.03, .12, .002), .022, true)
	hit("msel", Vector3(.06, .06, .04), .03, .12, .015, cnG)
	stB = btn.call(cnG, "mstart", .13, .12, Color("f2f2f2")); btn.call(cnG, "mabort", .22, .12, Color("d22222"))
	for t in [["msvc", -.22, func(): return S.svc, false], ["mpL", -.13, func(): return S.pL and S.pR, false], ["mfcL", -.03, func(): return S.fcock[0], true], ["mfcR", .06, func(): return S.fcock[1], true], ["mpbrake", .18, func(): return S.pbrake, false]]:
		tog.call(cnG, t[0], t[1], -.09, t[2], t[3])
	for t in [["batt", -.36, func(): return S.batt], ["mgenL", -.26, func(): return S.genL], ["mgenR", -.16, func(): return S.genR], ["mhyd", -.04, func(): return S.hyd], ["nav", .08, func(): return S.nav], ["mbeacon", .18, func(): return S.beacon], ["ldg", .28, func(): return S.ldg], ["dome", .38, func(): return S.dome]]:
		tog.call(ohG, t[0], t[1], .1, t[2])
	# Detailed Engine 1 & 2 overhead condition levers with gated slots, brushed steel arms & knurled T-grips
	for i in 2:
		var x: float = [-.25, -.13][i]
		mk(Gfx.box(.030, .18, .008), M.gunmetal, x, -.1, .004, ohG, false)
		mk(Gfx.box(.012, .16, .010), M.black, x, -.1, .005, ohG, false)
		var h := grp(ohG, x, -.1, .004)
		mk(Gfx.cyl(.006, .006, .036, 10), M.chrome, 0, 0, .018, h, false).rotation.x = PI / 2
		mk(Gfx.cyl(.014, .014, .054, 14), M.red_anod if i else M.brushed, 0, 0, .038, h, false).rotation.z = PI / 2
		for sx in [-.027, .027]: mk(Gfx.cyl(.015, .015, .004, 14), M.chrome, sx, 0, .038, h, false).rotation.z = PI / 2
		hit("mcondR" if i else "mcondL", Vector3(.065, .065, .065), 0, 0, .035, h); cl.append(h)
	# Overhead Rotor Brake lever with gated quadrant & contoured red handle
	mk(Gfx.box(.044, .16, .010), M.gunmetal, .16, -.10, .004, ohG, false)
	rbH = grp(ohG, .16, -.05, .010)
	mk(Gfx.cyl(.008, .008, .10, 10), M.chrome, 0, -.042, .015, rbH, false)
	mk(rbox(.032, .076, .024, .008), M.red_anod, 0, -.072, .022, rbH, false)
	hit("rbrake", Vector3(.075, .19, .065), 0, -.05, .025, rbH)

func _g8() -> void:
	var P := PI
	var asiO := {min = 0, max = 350, a0 = -.5 * P + .3, a1 = 1.5 * P - .3, maj = 50, mn = 10, lab = [0, 50, 100, 150, 200, 250, 300, 350], arcs = [[250, 256, "#dd2222", .86]], t = "km/h", t2 = "AIRSPEED"}
	var altO := {min = 0, max = 10, a0 = -.5 * P, a1 = 1.5 * P, maj = 1, mn = .2, lab = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9], t = "H ×100 m", t2 = "ALTIMETER"}
	var nrO := {min = 0, max = 110, a0 = .75 * P, a1 = 2.25 * P, maj = 10, mn = 2, lab = [0, 20, 40, 60, 80, 100], arcs = [[88, 92, "#e0b000"], [92, 97, "#2bb24c"], [97, 103, "#e0b000"], [103, 110, "#dd2222"]], t = "Nr %", t2 = "ROTOR"}
	var vsO := {min = -30, max = 30, a0 = .1 * P, a1 = 1.9 * P, maj = 10, mn = 2, lab = [-30, -20, -10, 0, 10, 20, 30], fmt = func(v): return str(absi(int(v))), t = "Vy m/s", t2 = "VERT SPEED"}
	var g := func(id: String, x: float, y: float, r: float, o, nd: Array, draw := "", dup := false): G8.append({id = id, x = x, y = y, r = r, o = o, nd = nd, draw = draw, dup = dup})
	var S := sim.S
	g.call("mAsi", -.70, .10, .055, asiO, [["ias"]]); g.call("mAsi2", .40, .10, .055, asiO, [["ias"]], "", true)
	g.call("mAi", -.58, .10, .062, null, [], "ai"); g.call("mAi2", .53, .10, .062, null, [], "ai", true)
	g.call("mAlt", -.46, .10, .055, altO, [["alt100", .84, .04], ["alt1000", .52, .08]]); g.call("mAlt2", .66, .10, .055, altO, [["alt100", .84, .04], ["alt1000", .52, .08]], "", true)
	g.call("mPitch", -.345, .12, .04, {min = 0, max = 16, a0 = .75 * P, a1 = 2.25 * P, maj = 2, mn = 1, lab = [2, 6, 10, 14], arcs = [[14, 16, "#dd2222"]], t = "PITCH °"}, [["pitch"]])
	g.call("mNr", -.70, -.07, .055, nrO, [["nr", .82, .05, "#ffd166"]]); g.call("mNr2", .40, -.07, .055, nrO, [["nr", .82, .05, "#ffd166"]], "", true)
	g.call("mHsi", -.58, -.07, .062, null, [], "hsi"); g.call("mHsi2", .53, -.07, .062, null, [], "hsi", true)
	g.call("mVsi", -.46, -.07, .055, vsO, [["vs"]]); g.call("mVsi2", .66, -.07, .055, vsO, [["vs"]], "", true)
	g.call("mRalt", -.345, -.06, .04, {min = 0, max = 300, a0 = -.5 * P, a1 = 1.4 * P, maj = 50, mn = 10, lab = [0, 100, 200, 300], t = "RADIO m"}, [["ralt"]])
	g.call("mNg", -.205, .10, .05, {min = 0, max = 110, a0 = .75 * P, a1 = 2.25 * P, maj = 10, mn = 2, lab = [0, 20, 40, 60, 80, 100], arcs = [[66, 98, "#2bb24c"], [98, 101, "#e0b000"], [101, 110, "#dd2222"]], t = "Ng %", t2 = "1 white · 2 yellow"}, [["ng0"], ["ng1", .64, .06, "#ffd166"]])
	g.call("mEgt", -.085, .10, .05, {min = 0, max = 1200, a0 = .75 * P, a1 = 2.25 * P, maj = 200, mn = 50, lab = [0, 400, 800, 1200], arcs = [[400, 890, "#2bb24c"], [890, 990, "#e0b000"], [990, 1200, "#dd2222"]], t = "EGT °C", t2 = "1 white · 2 yellow"}, [["egt0"], ["egt1", .64, .06, "#ffd166"]])
	g.call("mFuel", .03, .11, .042, {min = 0, max = 2500, a0 = .75 * P, a1 = 2.25 * P, maj = 500, mn = 100, lab = [0, 1000, 2000], arcs = [[0, 270, "#dd2222"]], t = "FUEL kg"}, [["fuel"]])
	g.call("mHyd", .13, .11, .042, {min = 0, max = 100, a0 = .75 * P, a1 = 2.25 * P, maj = 25, mn = 5, lab = [0, 50, 100], arcs = [[45, 75, "#2bb24c"]], t = "HYD", t2 = "main · backup"}, [["hydP"], ["hydB", .64, .06, "#ffd166"]])
	g.call("mApuT", .23, .11, .042, {min = 0, max = 900, a0 = .75 * P, a1 = 2.25 * P, maj = 300, mn = 50, lab = [0, 300, 600, 900], arcs = [[720, 900, "#dd2222"]], t = "APU °C"}, [["apuT"]])
	var sm := func(id: String, x: float, o: Dictionary, f: String):
		o.merge({a0 = .75 * P, a1 = 2.25 * P}); g.call(id, x, -.075, .036, o, [[f]])
	sm.call("mOilL", -.205, {min = 0, max = 8, maj = 2, mn = .5, lab = [0, 4, 8], arcs = [[2, 4.5, "#2bb24c"]], t = "OIL 1"}, "oil0")
	sm.call("mOilR", -.12, {min = 0, max = 8, maj = 2, mn = .5, lab = [0, 4, 8], arcs = [[2, 4.5, "#2bb24c"]], t = "OIL 2"}, "oil1")
	sm.call("mMgb", -.035, {min = 0, max = 8, maj = 2, mn = .5, lab = [0, 4, 8], arcs = [[2.5, 5, "#2bb24c"]], t = "MGB P"}, "mgbP")
	sm.call("mMgbT", .05, {min = -50, max = 150, maj = 50, mn = 10, lab = [-50, 50, 150], arcs = [[30, 90, "#2bb24c"], [90, 150, "#dd2222"]], t = "MGB °C"}, "mgbT")
	sm.call("mVolt", .135, {min = 0, max = 30, maj = 10, mn = 2, lab = [0, 10, 20, 30], arcs = [[24, 29, "#2bb24c"]], t = "DC V"}, "volts")
	sm.call("mApuP", .23, {min = 0, max = 4, maj = 1, mn = .25, lab = [0, 2, 4], arcs = [[1.5, 2.6, "#2bb24c"]], t = "APU AIR"}, "apuP")

func _cockpit_extras() -> void:
	# Iconic Soviet DV-3 cockpit fans mounted cleanly on the side A-pillars (facing aft toward pilots, zero windshield blockage)
	for sd in [-1, 1]:
		var f := grp(MM, sd * .76, 2.38, -6.54); f.rotation = Vector3(.18, PI - sd * .50, 0)
		mk(Gfx.cyl(.032, .036, .064, 14), M.gunmetal, 0, 0, .04, f, false).rotation.x = PI / 2
		mk(Gfx.torus(.034, .003, 16, 6), M.chrome, 0, 0, .012, f, false).rotation.x = PI / 2
		var fsp := grp(f, 0, 0, -.01)
		mk(Gfx.cyl(.014, .014, .016, 12), M.brushed, 0, 0, 0, fsp, false).rotation.x = PI / 2
		for k in 4:
			var b := mk(Gfx.box(.072, .018, .003), M.rubber, 0, 0, 0, fsp, false); b.rotation = Vector3(0, 0, k * PI / 2 + .25); b.position = Vector3(cos(k * PI / 2) * .042, sin(k * PI / 2) * .042, 0)
		fans8.append(fsp)
		mk(Gfx.torus(.086, .0045, 28, 6), M.gunmetal, 0, 0, -.018, f, false).rotation.x = PI / 2
		for k in 3: mk(Gfx.box(.172, .0035, .0035), M.steel, 0, 0, -.022, f, false).rotation.z = k * PI / 3
		# Bracket arm bolted flush onto solid A-pillar inner face (~(sd * 0.82, 2.40, -6.66))
		var p_mount := Vector3(sd * .82, 2.40, -6.66)
		var p_motor := f.position + Basis.from_euler(f.rotation) * Vector3(0, 0, .055)
		mk(Gfx.line_tube(p_motor, p_mount, .009, 8), M.steel, 0, 0, 0, MM, false)
		var brk := mk(Gfx.box(.040, .034, .012), M.gunmetal, p_mount.x, p_mount.y, p_mount.z, MM, false)
		brk.rotation = Vector3(0, -sd * .65, 0)
	# Detailed KI-13 standby compass bolted to the windscreen centre post
	CockpitDetail.compass(self, MM, Vector3(0.0, 2.50, -6.77), true)
	mk(Gfx.box(.036, .014, .085), M.gunmetal, 0.0, 2.468, -6.81, MM, false)

func animate(dt: float, t: float) -> void:
	var F := sim; var S := sim.S; var C := sim.C; var rr := F.Om / F.Om0
	ang += F.Om * dt; tra += F.Om * 5.58 * dt
	if rS: rS.rotation.y = -ang
	if tS: tS.rotation.x = tra
	if rT: rT.rotation = Vector3(-F.a1, 0, -F.b1)
	if bz: (bz.material_override as StandardMaterial3D).albedo_color.a = U.sstep(.3, .9, rr) * .5
	if not bl.is_empty():
		var cone := -.075 + U.sstep(.25, .8, rr) * (.075 + clampf(F.T / (F.MASS * 9.81), 0, 1.5) * .05)
		for k in mini(5, bl.size()):
			var b: Dictionary = bl[k]; var ps := -ang + k * TAU / 5
			b.cone.rotation.z = cone; b.pit.rotation.x = -((F.th if F.th else .017) + C.cy * .08 * sin(ps) - C.cx * .06 * cos(ps))
	if sw != null:
		sw.rotation = Vector3(-C.cy * .1, 0, -C.cx * .08); sw.position.y = 4.0 + C.coll * .06
	for s in sticks: s.rotation = Vector3(-C.cy * .2, 0, -C.cx * .16)
	col.rotation.x = C.coll * .3 - .08; grp_.rotation.z = -S.twist * 1.2
	pd[0].position.z = -6.12 + C.ped * .07; pd[1].position.z = -6.12 - C.ped * .07
	var el: bool = S.elec
	if el:
		for fsp in fans8: fsp.rotation.z += dt * 16.0
	for s in SW8:
		var on: bool = bool(s[1].call())
		s[0].rotation.x = -.6 if on else .6
		if s.size() > 2 and s[2] != null:
			(s[2] as StandardMaterial3D).emission_energy_multiplier = 2.2 if (on and (el or S.batt)) else 0.08
	for i in 2: cl[i].position.y = -.17 + S.cond[i] * .07
	rbH.rotation.x = .9 if S.rbrake else 0.0; selK.rotation.z = -.6 if S.sel else .6
	apuS.emission_energy_multiplier = ((2.4 if fmod(t * 3, 1.0) < .5 else .3) if S.apu.start else (1.8 if S.apu.on else .22))
	stB.emission_energy_multiplier = 1.8 if (S.eng[0].start or S.eng[1].start) else .22
	for l in nav8: l.visible = el and S.nav
	for i in 2: bcn[i].visible = el and S.beacon and fmod(t * 1.1 + i * .5, 1.0) < .12
	var ldg_on: bool = el and S.ldg
	for l in ldgs: l.light_energy = 26.0 if ldg_on else 0.0
	if ldg_flood: ldg_flood.light_energy = 16.0 if ldg_on else 0.0
	if taxi_omni: taxi_omni.light_energy = 3.8 if ldg_on else 0.0
	var dome_on: bool = (el or S.batt) and S.get("dome", false)
	for lm in arufosh_mats:
		(lm as StandardMaterial3D).emission = Color("e81810")
		(lm as StandardMaterial3D).emission_energy_multiplier = 1.8 if dome_on else 0.12
	if dome_lens_mat:
		dome_lens_mat.emission = Color("e81810") if dome_on else Color("fff0d4")
		dome_lens_mat.emission_energy_multiplier = 1.8 if dome_on else 0.20

	# Calibrated crimson night-lighting overrides directly in mi8.gd (never HeliBase salmon-orange)
	if dome_light:
		dome_light.light_color = Color("e0120c") if dome_on else Color("ffe8c8")
		dome_light.light_energy = 0.66 if dome_on else (0.14 if el else 0.0)
		dome_light.omni_range = 2.2
		dome_light.omni_attenuation = 1.6
		dome_light.light_specular = 0.08
	if ck_panel_light:
		ck_panel_light.light_color = Color("e81810") if dome_on else Color("fff2df")
		ck_panel_light.light_energy = 0.46 if dome_on else (0.06 if el else 0.0)
		ck_panel_light.omni_range = 1.45
		ck_panel_light.omni_attenuation = 1.8
		ck_panel_light.light_specular = 0.0
	if ck_fill_light:
		ck_fill_light.light_color = Color("dde8f4")
		ck_fill_light.light_energy = 0.035 if dome_on else 0.28
	if cabin_light:
		cabin_light.light_energy = 0.18 if dome_on else 0.55

	var bl_e := 0.0 if dome_on else (0.06 if el else 0.0)
	var nr_e := 0.72 if dome_on else 0.0
	var day_tint := Color(0.95, 0.96, 1.0)
	var red_tint := Color(0.95, 0.05, 0.03)
	for pm in panel_mats:
		if pm is ShaderMaterial:
			pm.set_shader_parameter("backlight_tint", day_tint)
			pm.set_shader_parameter("backlight_energy", bl_e)
			pm.set_shader_parameter("night_red_tint", red_tint)
			pm.set_shader_parameter("night_red_energy", nr_e)

func redraw_panels() -> void:
	var S: Dictionary = sim.S
	var el: bool = bool(S.get("elec", false))
	var batt: bool = bool(S.get("batt", false))

	if pn8_vp and draws.size() > 0:
		pn8_vp.render_target_update_mode = SubViewport.UPDATE_ONCE
		draws[0].queue_redraw()

	var apu: Dictionary = S.get("apu", {})
	var eng_arr: Array = S.get("eng", [{}, {}])
	var fcock: Array = S.get("fcock", [false, false])
	var cn_key := "%s|%s|%s|%s|%s|%s|%s|%s|%d|%s|%s|%d|%d|%s|%s|%s" % [
		str(el), str(batt), str(S.get("svc", false)), str(S.get("pL", false)), str(S.get("pR", false)),
		str(fcock[0]), str(fcock[1]), str(S.get("pbrake", false)), int(S.get("sel", 0)),
		str(apu.get("on", false)), str(apu.get("start", false)),
		roundi(float(apu.get("egt", 15.0)) * 0.2), roundi(float(apu.get("air", 0.0)) * 10.0),
		str(eng_arr[0].get("start", false)), str(eng_arr[1].get("start", false)), str(S.get("dome", false))
	]
	if cn8_vp and draws.size() > 1 and cn_key != _last_cn_key:
		_last_cn_key = cn_key
		cn8_vp.render_target_update_mode = SubViewport.UPDATE_ONCE
		draws[1].queue_redraw()

	var cond: Array = S.get("cond", [0, 0])
	var oh_key := "%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%d|%d" % [
		str(el), str(batt), str(S.get("genL", false)), str(S.get("genR", false)),
		str(S.get("hyd", false)), str(S.get("nav", false)), str(S.get("beacon", false)),
		str(S.get("ldg", false)), str(S.get("dome", false)), str(S.get("rbrake", false)),
		str(cond[0]), str(cond[1]), roundi(float(S.get("volts", 0.0)) * 10.0), roundi(float(S.get("hydP", 0.0)))
	]
	if oh8_vp and draws.size() > 2 and oh_key != _last_oh_key:
		_last_oh_key = oh_key
		oh8_vp.render_target_update_mode = SubViewport.UPDATE_ONCE
		draws[2].queue_redraw()

func cam_seat() -> Vector3: return Vector3(-.55, .33, -5.32)

# ---------------------------------------------------------------- panels
static func _mi8_subplate_bg(ctrl: Gauges, base_col: Color, subplates: Array) -> void:
	ctrl.draw_rect(Rect2(Vector2.ZERO, ctrl.size), base_col)
	for i in 12:
		var f := float(i) / 12.0
		var y0 := f * ctrl.size.y * 0.22
		ctrl.draw_rect(Rect2(0, y0, ctrl.size.x, ctrl.size.y * 0.020), Color(0, 0, 0, (1.0 - f) * 0.26))
	ctrl.draw_rect(Rect2(2, 2, ctrl.size.x - 4, ctrl.size.y - 4), base_col.lightened(0.20), false, 2.0)
	ctrl.draw_rect(Rect2(5, 5, ctrl.size.x - 10, ctrl.size.y - 10), base_col.darkened(0.35), false, 1.5)
	for sp in subplates:
		var r: Rect2 = sp[0]
		var title: String = sp[1] if sp.size() > 1 else ""
		# Soft contact AO shadow onto #2b7f7c structural frame, then #1a1d21 matte anodized krinkle plate
		ctrl.draw_rect(r.grow(5.0), Color(0.03, 0.10, 0.10, 0.55))
		ctrl.draw_rect(r, Color("1a1d21"))
		ctrl.draw_rect(r, Color("383e46"), false, 1.5)
		ctrl.draw_rect(r.grow(-2.0), Color("0d0f12"), false, 1.2)
		for cx in [r.position.x + 9, r.end.x - 9]:
			for cy in [r.position.y + 9, r.end.y - 9]:
				ctrl.draw_circle(Vector2(cx, cy), 3.0, Color("0a0c0e"))
				ctrl.draw_circle(Vector2(cx, cy), 2.0, Color("666e78"))
		if title != "":
			var tw := ctrl.font.get_string_size(title, HORIZONTAL_ALIGNMENT_LEFT, -1, 10).x + 14.0
			var tx := r.get_center().x
			var ty := r.position.y + 13.0
			ctrl.draw_rect(Rect2(tx - tw * 0.5, ty - 7.0, tw, 14.0), Color("111417"))
			ctrl.draw_rect(Rect2(tx - tw * 0.5, ty - 7.0, tw, 14.0), Color("2b7f7c"), false, 1.0)
			ctrl.txt(title, Vector2(tx, ty), 10, Color("e6eef2"))

class Mi8Main extends Gauges:
	func _draw() -> void:
		var h: Mi8 = heli; var F: Sim = h.sim; var S: Dictionary = F.S; var el: bool = S.elec
		Mi8._mi8_subplate_bg(self, Color("2b7f7c"), [
			[Rect2(P2(-.780, .178), Vector2(.495 * PS, .343 * PS)), ""],
			[Rect2(P2(-.270, .178), Vector2(.568 * PS, .343 * PS)), ""],
			[Rect2(P2(.315, .178), Vector2(.465 * PS, .343 * PS)), ""],
		])
		var e := Sim.euler_yxz(F.q); var vb := F.q.inverse() * (F.v - F.wind)
		var V := {ias = maxf(0, -vb.z * 3.6), alt100 = fmod(maxf(0, F.p.y), 1000.0) / 100, alt1000 = fmod(maxf(0, F.p.y), 10000.0) / 1000, vs = clampf(F.v.y, -30, 30),
			ralt = clampf(maxf(0, F.agl), 0, 300) if el else 0.0, nr = F.Om / F.Om0 * 100, pitch = F.th * 57.3, ng0 = S.eng[0].ng, ng1 = S.eng[1].ng, egt0 = S.eng[0].egt, egt1 = S.eng[1].egt,
			fuel = S.fuel if el else 0.0, hydP = S.hydP if el else 0.0, hydB = S.hydB if el else 0.0, apuT = S.apu.egt, oil0 = S.eng[0].oil if el else 0.0, oil1 = S.eng[1].oil if el else 0.0,
			mgbP = S.mgbP if el else 0.0, mgbT = S.mgbT if el else -50.0, volts = S.volts, apuP = S.apu.air}
		var hdg := fposmod(-rad_to_deg(e.y), 360.0)
		for g in h.G8:
			dial(g)
			if g.draw == "ai": _ai(g, e.x if el else 0.0, -e.z if el else 0.0, el)
			elif g.draw == "hsi": compass(g, hdg, el, .2)
			else:
				for n in g.nd:
					needle(g, A(g, clampf(V[n[0]], g.o.min, g.o.max)), n[1] if n.size() > 1 else .82, n[2] if n.size() > 2 else .05, Color(n[3]) if n.size() > 3 else Color("f4f4f4"))
		for np in [[-0.52, "КОМАНДИР · COMMANDER", 0.30], [0.00, "ДВИГАТЕЛИ · ENGINES & SYSTEMS", 0.36], [0.53, "ПРАВ. ПИЛОТ · CO-PILOT", 0.28]]:
			var nr_rect := Rect2(P2(float(np[0]) - float(np[2]) * 0.5, -0.189), Vector2(float(np[2]) * PS, 0.032 * PS))
			draw_rect(nr_rect, Color("14171a"))
			draw_rect(nr_rect, Color("3c444c"), false, 1.2)
			txt(str(np[1]), nr_rect.get_center(), 13.5, Color("edf4f6"))
		var ANN := [["APU START", "#ffb000", S.apu.start], ["APU ON", "#33cc33", S.apu.on], ["STARTER 1", "#ffb000", S.eng[0].start], ["STARTER 2", "#ffb000", S.eng[1].start], ["ENG 1 OUT", "#ff3030", not S.eng[0].running],
			["ENG 2 OUT", "#ff3030", not S.eng[1].running], ["GEN 1 OFF", "#ffb000", not (S.genL and S.eng[0].ng > 60)], ["GEN 2 OFF", "#ffb000", not (S.genR and S.eng[1].ng > 60)], ["HYD MAIN", "#ff3030", S.hydP < 30], ["HYD BACKUP", "#ffb000", S.hydB > 30],
			["ROTOR BRAKE", "#ffb000", S.rbrake], ["PARK BRAKE", "#ffb000", S.pbrake], ["LOW FUEL", "#ff3030", S.fuel < 270], ["Nr LOW", "#ff3030", S.low]]
		for i in ANN.size(): ann(-.75 + i * .1071, .222, .1, .032, ANN[i][0], Color(ANN[i][1]), el and ANN[i][2], 12)

	## Soviet attitude indicator: the horizon moves with pitch, the aircraft symbol rolls with bank
	func _ai(g: Dictionary, pit: float, rol: float, el: bool) -> void:
		var c := P2(g.x, g.y); var Rr: float = g.r * PS * .94
		draw_circle(c, Rr, Color("6b4426"))
		_fill_half(c, Rr, Vector2(0, -1), pit * Rr * 2.2, Color("3a7fc4"))
		var hy := c.y + pit * Rr * 2.2
		if absf(hy - c.y) < Rr: draw_line(Vector2(c.x - sqrt(Rr * Rr - pow(hy - c.y, 2)), hy), Vector2(c.x + sqrt(Rr * Rr - pow(hy - c.y, 2)), hy), Color.WHITE, 2)
		for p in [-20, -10, 10, 20]:
			var y = hy - p * PI / 180 * Rr * 2.2
			if absf(y - c.y) < Rr * .9: draw_line(Vector2(c.x - Rr * .25, y), Vector2(c.x + Rr * .25, y), Color.WHITE, 2)
		draw_set_transform(c, rol if el else 0.0, Vector2.ONE)
		var y8 := Color("ffcf33")
		draw_line(Vector2(-Rr * .7, 0), Vector2(-Rr * .12, 0), y8, 5); draw_line(Vector2(Rr * .12, 0), Vector2(Rr * .7, 0), y8, 5); draw_line(Vector2(0, -Rr * .12), Vector2(0, -Rr * .3), y8, 5)
		draw_circle(Vector2.ZERO, Rr * .07, y8)
		draw_set_transform(Vector2.ZERO, 0, Vector2.ONE)
		for b in [-60, -30, -15, 0, 15, 30, 60]:
			var a := -PI / 2 + deg_to_rad(b); draw_line(c + Vector2(cos(a), sin(a)) * Rr * .86, c + Vector2(cos(a), sin(a)) * Rr * .98, Color.WHITE, 2)
		if not el: draw_rect(Rect2(c + Vector2(Rr * .1, Rr * .35), Vector2(Rr * .5, Rr * .22)), Color("dd2222"))

class Mi8Console extends Gauges:
	func _draw() -> void:
		var h: Mi8 = heli; var S: Dictionary = h.sim.S
		var el: bool = bool(S.get("elec", false))
		var batt: bool = bool(S.get("batt", false))
		var pwr := el or batt
		var apu: Dictionary = S.get("apu", {})
		var eng_arr: Array = S.get("eng", [{}, {}])
		Mi8._mi8_subplate_bg(self, Color("2b7f7c"), [
			[Rect2(P2(-.285, .212), Vector2(.230 * PS, .177 * PS)), "АИ-9В · APU"],
			[Rect2(P2(-.035, .212), Vector2(.320 * PS, .177 * PS)), "ЗАПУСК · ENGINE START"],
			[Rect2(P2(-.285, .015), Vector2(.570 * PS, .210 * PS)), "ТОПЛИВО · FUEL & BRAKES"],
		])
		var w := Color("f0f6fa")
		# Live APU status & compressed air pill
		var apu_st := "RUN  %3d°C  %.1f" % [roundi(float(apu.get("egt", 15.0))), float(apu.get("air", 0.0))] if bool(apu.get("on", false)) else ("STARTING %d%%" % roundi(float(apu.get("n", 0.0))) if bool(apu.get("start", false)) else ("RDY (BAT)" if batt else "APU OFF"))
		var apu_c := Color("3ee678") if bool(apu.get("on", false)) else (Color("ffb830") if bool(apu.get("start", false)) else Color("8ea0aa"))
		ann(-.265, .176, .190, .022, apu_st, apu_c, pwr and (bool(apu.get("on", false)) or bool(apu.get("start", false)) or batt), 10)
		txt("START", P2(-.21, .072), 13, Color("3ee678") if bool(apu.get("start", false)) else w)
		txt("STOP", P2(-.12, .072), 13, w)

		# Live Start Selector & Engine Crank indicator
		var sel := int(S.get("sel", 0))
		txt("1", P2(.006, .165), 14, Color("3ee678") if (pwr and sel == 0) else Color("7c8892"))
		txt("2", P2(.054, .165), 14, Color("3ee678") if (pwr and sel == 1) else Color("7c8892"))
		txt("SELECT", P2(.03, .072), 13, w)
		var cranking := bool(eng_arr[0].get("start", false)) or bool(eng_arr[1].get("start", false))
		txt("START", P2(.13, .072), 13, Color("ffb830") if (pwr and cranking) else w)
		txt("ABORT", P2(.22, .072), 13, w)
		ann(.105, .176, .145, .022, "CRANK ENG %d" % (sel + 1) if cranking else "AUTOSTART", Color("ffb830") if cranking else Color("3ee678"), pwr and (cranking or bool(apu.get("on", false))), 10)

		var fcock: Array = S.get("fcock", [false, false])
		var sw_items := [
			[-.22, "SVC PUMP", false, bool(S.get("svc", false))],
			[-.13, "TANK PMP", false, bool(S.get("pL", false)) and bool(S.get("pR", false))],
			[-.03, "FIRE 1", true, bool(fcock[0])],
			[.06, "FIRE 2", true, bool(fcock[1])],
			[.18, "PARK BRK", false, bool(S.get("pbrake", false))],
		]
		for l in sw_items:
			var is_g := bool(l[2])
			var is_on := bool(l[3])
			var lbl_c := Color("44f088") if (pwr and is_on and not (str(l[1]) == "PARK BRK")) else (Color("ffb830") if (pwr and is_on) else w)
			switch_legend(float(l[0]), -.09, str(l[1]), "OPEN" if is_g else "ON", "SHUT" if is_g else "OFF", lbl_c, 12.0, is_g)

class Mi8Overhead extends Gauges:
	func _draw() -> void:
		var h: Mi8 = heli; var S: Dictionary = h.sim.S
		var el: bool = bool(S.get("elec", false))
		var batt: bool = bool(S.get("batt", false))
		var pwr := el or batt
		Mi8._mi8_subplate_bg(self, Color("2b7f7c"), [
			[Rect2(P2(-.425, .206), Vector2(.860 * PS, .170 * PS)), "ЭЛЕКТРОСИСТЕМА · ELECTRICAL & LIGHTS"],
			[Rect2(P2(-.340, .015), Vector2(.330 * PS, .220 * PS)), "ОСТАНОВ · CONDITION"],
			[Rect2(P2(.060, .015), Vector2(.205 * PS, .220 * PS)), "ТОРМОЗ НВ · R.BRAKE"],
			[Rect2(P2(.285, .015), Vector2(.150 * PS, .220 * PS)), "ПЗУ · ПОС"],
		])
		var w := Color("f0f6fa")
		var sw_defs := [
			[-.36, "BATT", batt], [-.26, "GEN 1", bool(S.get("genL", false))],
			[-.16, "GEN 2", bool(S.get("genR", false))], [-.04, "HYD", bool(S.get("hyd", false))],
			[.08, "NAV", bool(S.get("nav", false))], [.18, "BCN", bool(S.get("beacon", false))],
			[.28, "LDG", bool(S.get("ldg", false))], [.38, "DOME", bool(S.get("dome", false))],
		]
		for l in sw_defs:
			var is_on := bool(l[2])
			var lc := Color("44f088") if (is_on and (pwr or str(l[1]) == "BATT")) else w
			switch_legend(float(l[0]), .10, str(l[1]), "ON", "OFF", lc, 12.5, false)

		var cond: Array = S.get("cond", [0, 0])
		for i in 2:
			var x: float = [-.25, -.13][i]
			var cv := int(cond[i])
			txt("ENG %d" % (i + 1), P2(x, -.018), 12.5, Color("ffd166"))
			txt("AUTO", P2(x + .055, -.045), 11, Color("44f088") if (pwr and cv == 2) else w)
			txt("IDLE", P2(x + .055, -.105), 11, Color("ffd166") if (pwr and cv == 1) else w)
			txt("STOP", P2(x + .055, -.165), 11, Color("ff5850") if cv == 0 else Color("a89090"))

		var rb := bool(S.get("rbrake", false))
		ann(.080, -.170, .165, .022, "APPLIED" if rb else "RELEASED", Color("ffb830") if rb else Color("3ee678"), pwr or rb, 10.0)

		# Live DC Bus / PZU / Wiper status subplate
		var volts := float(S.get("volts", 0.0))
		if volts < 1.0 and pwr:
			volts = 28.0 if (bool(S.get("genL", false)) or bool(S.get("genR", false))) else 24.0
		ann(.298, -.030, .124, .026, "%.1f V DC" % volts if pwr else "BUS OFF", Color("3ee678") if volts > 25.0 else Color("ffb830"), pwr, 11)
		ann(.298, -.076, .124, .024, "PZU NORM", Color("3ee678"), el, 10)
		ann(.298, -.120, .124, .024, "HYD %d" % roundi(float(S.get("hydP", 0.0))), Color("3ee678") if float(S.get("hydP", 0.0)) > 40.0 else Color("ff3030"), el, 10)
		ann(.298, -.164, .124, .024, "DV-3 FAN ON" if el else "FAN OFF", Color("3ee678"), el, 10)
