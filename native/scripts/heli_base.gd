class_name HeliBase extends Node3D
## Shared helicopter-model helpers: superellipse lofts, NACA blades, clickable control hit boxes, live rods.

var model: Node3D          # all geometry, offset so the CG sits at the node origin
var hits: Array = []       # {id, node, size, off, hl}
var M := {}                # materials
var sim: Sim
var HL_MAT: StandardMaterial3D

var panel_mats: Array = [] # ShaderMaterials created by panel_quad (for dynamic backlighting)
var ck_fill_light: OmniLight3D = null
var ck_panel_light: OmniLight3D = null

static var _SH_PANEL: Shader = null
static var _SH_METAL: Shader = null
static var _SH_SURF: Shader = null
static var _TEX_NOISE_FINE: ImageTexture = null
static var _TEX_NOISE_CRK: ImageTexture = null
static var _TEX_NRM_FINE: ImageTexture = null
static var _TEX_NRM_CRK: ImageTexture = null

static func _ensure_cockpit_assets() -> void:
	if _SH_PANEL == null:
		_SH_PANEL = load("res://shaders/cockpit/cockpit_panel.gdshader")
		_SH_METAL = load("res://shaders/cockpit/cockpit_metal.gdshader")
		_SH_SURF = load("res://shaders/cockpit/cockpit_surface.gdshader")
		var fine := Gfx.noise_img(256, .24, 21, 3)
		var crk := Gfx.noise_img(256, .62, 23, 2)
		_TEX_NOISE_FINE = Gfx.tex(fine)
		_TEX_NOISE_CRK = Gfx.tex(crk)
		_TEX_NRM_FINE = Gfx.nmap(fine, 1.8)
		_TEX_NRM_CRK = Gfx.nmap(crk, 3.0)

static func metal_mat(col: Color, rough := 0.28, metal := 0.70, rim := 0.28, knurl := 0.0, bounce := 0.10, brush := 38.0) -> ShaderMaterial:
	_ensure_cockpit_assets()
	var sm := ShaderMaterial.new()
	sm.shader = _SH_METAL
	sm.set_shader_parameter("albedo_color", col)
	sm.set_shader_parameter("roughness_val", rough)
	sm.set_shader_parameter("metallic_val", metal)
	sm.set_shader_parameter("rim_glint", rim)
	sm.set_shader_parameter("knurl_scale", knurl)
	sm.set_shader_parameter("bounce_lift", bounce)
	sm.set_shader_parameter("brush_scale", brush)
	return sm

static func surf_mat(col1: Color, col2: Color, rough := 0.72, metal := 0.06, uv_sc := 10.0, nstr := 1.4, mode := 0.0, sheen := 0.14, bounce := 0.04) -> ShaderMaterial:
	_ensure_cockpit_assets()
	var sm := ShaderMaterial.new()
	sm.shader = _SH_SURF
	sm.set_shader_parameter("albedo_color", col1)
	sm.set_shader_parameter("secondary_color", col2)
	sm.set_shader_parameter("noise_tex", _TEX_NOISE_CRK if mode < 0.5 else _TEX_NOISE_FINE)
	sm.set_shader_parameter("uv_scale", uv_sc)
	sm.set_shader_parameter("normal_strength", nstr)
	sm.set_shader_parameter("roughness_val", rough)
	sm.set_shader_parameter("metallic_val", metal)
	sm.set_shader_parameter("pattern_mode", mode)
	sm.set_shader_parameter("sheen_val", sheen)
	sm.set_shader_parameter("bounce_lift", bounce)
	return sm

func _init_mats() -> void:
	_ensure_cockpit_assets()
	var paint := StandardMaterial3D.new(); paint.albedo_color = Color("f4f4f2"); paint.roughness = .2; paint.clearcoat_enabled = true; paint.clearcoat = 1; paint.clearcoat_roughness = .02
	M.paint = paint
	M.inner = StandardMaterial3D.new(); M.inner.albedo_color = Color("8c8880"); M.inner.roughness = .92; M.inner.cull_mode = BaseMaterial3D.CULL_FRONT
	M.inner.normal_enabled = true; M.inner.normal_texture = _TEX_NRM_CRK; M.inner.uv1_scale = Vector3(26, 48, 1)
	var glass := StandardMaterial3D.new(); glass.albedo_color = Color(.66, .75, .8, .14); glass.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	glass.roughness = .03; glass.cull_mode = BaseMaterial3D.CULL_DISABLED; glass.metallic_specular = 1.0
	M.glass = glass
	# Custom PBR brushed/machined cockpit metals (gleam cleanly even inside shadowed cockpits!)
	M.chrome = metal_mat(Color("e2e8f0"), 0.20, 0.72, 0.42, 0.0, 0.16, 44.0)
	M.brushed = metal_mat(Color("bcc5d0"), 0.30, 0.68, 0.34, 0.0, 0.12, 52.0)
	M.steel = metal_mat(Color("8e96a0"), 0.38, 0.72, 0.26, 0.0, 0.09, 36.0)
	M.gunmetal = metal_mat(Color("343a42"), 0.34, 0.56, 0.32, 0.0, 0.10, 42.0)
	M.anod = metal_mat(Color("2c3138"), 0.34, 0.54, 0.30, 0.0, 0.09, 40.0)
	M.knurl = metal_mat(Color("2c3036"), 0.42, 0.30, 0.28, 1.8, 0.09, 28.0)
	M.switch_tip = metal_mat(Color("eef2f6"), 0.26, 0.18, 0.24, 0.0, 0.20, 24.0)
	M.white_ring = metal_mat(Color("f0f3f6"), 0.38, 0.06, 0.16, 0.0, 0.18, 20.0)
	M.red_anod = metal_mat(Color("cf2420"), 0.32, 0.36, 0.34, 0.0, 0.11, 36.0)
	M.yellow_anod = metal_mat(Color("e6b41c"), 0.36, 0.24, 0.28, 0.0, 0.12, 32.0)
	M.brass = metal_mat(Color("cca44c"), 0.28, 0.70, 0.32, 0.0, 0.12, 42.0)
	M.dark = surf_mat(Color("24272c"), Color("17191d"), 0.62, 0.14, 14.0, 1.1, 0.0, 0.14, 0.05)
	M.black = surf_mat(Color("16181c"), Color("0e1013"), 0.50, 0.18, 16.0, 0.9, 0.0, 0.16, 0.045)
	M.eng = Gfx.mat(Color("50555c"), .6, .7); M.exh = Gfx.mat(Color("8a7563"), .45, .85)
	var blade := StandardMaterial3D.new(); blade.vertex_color_use_as_albedo = true; blade.roughness = .25; blade.metallic = .45; blade.cull_mode = BaseMaterial3D.CULL_DISABLED
	M.blade = blade
	M.seat = surf_mat(Color("624a38"), Color("463426"), 0.56, 0.02, 7.0, 1.3, 0.0, 0.20, 0.04)
	M.red = M.red_anod; M.gold = M.brass; M.white = paint
	# Richly shaded cockpit interior materials (leather, crinkle, vinyl, woven carpet, treadplate, quilted liner)
	M.leather = surf_mat(Color("5b4535"), Color("3d2c20"), 0.48, 0.02, 6.0, 1.5, 0.0, 0.26, 0.045)
	M.leather_dark = surf_mat(Color("31353b"), Color("1e2126"), 0.60, 0.03, 6.5, 1.5, 0.0, 0.14, 0.045)
	M.crinkle = surf_mat(Color("2c3036"), Color("1c1f24"), 0.70, 0.10, 18.0, 1.7, 0.0, 0.12, 0.05)
	M.vinyl = surf_mat(Color("24272c"), Color("16181c"), 0.74, 0.04, 14.0, 1.4, 0.0, 0.08, 0.04)
	M.placard_dark = metal_mat(Color("1c2026"), 0.74, 0.14, 0.06, 0.0, 0.04, 24.0)
	M.placard_yellow = metal_mat(Color("cda01a"), 0.70, 0.10, 0.06, 0.0, 0.04, 24.0)
	M.carpet = surf_mat(Color("25272b"), Color("16181b"), 0.94, 0.0, 9.0, 1.8, 3.0, 0.06, 0.04)
	M.tread = surf_mat(Color("828a92"), Color("4a5058"), 0.44, 0.62, 6.5, 1.6, 1.0, 0.24, 0.08)
	M.quilt = surf_mat(Color("5d6861"), Color("3e4741"), 0.86, 0.02, 4.5, 1.5, 2.0, 0.10, 0.045)
	M.rubber = surf_mat(Color("212328"), Color("131518"), 0.78, 0.04, 22.0, 1.5, 0.0, 0.18, 0.05)
	M.fabric = surf_mat(Color("7b7a75"), Color("5c5b56"), 0.92, 0.0, 10.0, 1.4, 0.0, 0.08, 0.04)
	var gg := StandardMaterial3D.new(); gg.albedo_color = Color(.78, .86, .92, .05); gg.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA; gg.roughness = .22; gg.metallic_specular = 0.30
	M.gglass = gg
	var vg := StandardMaterial3D.new(); vg.albedo_color = Color(.10, .36, .20, .42); vg.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA; vg.roughness = .06; vg.metallic_specular = 0.9; vg.cull_mode = BaseMaterial3D.CULL_DISABLED
	M.visor_green = vg
	var vs := StandardMaterial3D.new(); vs.albedo_color = Color(.10, .12, .16, .48); vs.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA; vs.roughness = .06; vs.metallic_specular = 0.9; vs.cull_mode = BaseMaterial3D.CULL_DISABLED
	M.visor_smoke = vs
	HL_MAT = StandardMaterial3D.new(); HL_MAT.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; HL_MAT.albedo_color = Color(1, .82, .4, 0)
	HL_MAT.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA; HL_MAT.no_depth_test = true; HL_MAT.render_priority = 10

## rounded box (Minkowski sum of a box and a sphere): size w × h × d, edge radius r, centred; box-projected UVs
static func rbox(w: float, h: float, d: float, r: float, seg := 24, rings := 12) -> ArrayMesh:
	var sp := SphereMesh.new(); sp.radius = 1; sp.height = 2; sp.radial_segments = seg; sp.rings = rings
	var arr := sp.get_mesh_arrays()
	var V: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]; var N: PackedVector3Array = arr[Mesh.ARRAY_NORMAL]; var UV: PackedVector2Array = arr[Mesh.ARRAY_TEX_UV]
	var inner := Vector3(maxf(w / 2 - r, 0), maxf(h / 2 - r, 0), maxf(d / 2 - r, 0))
	var sg := func(v: float) -> float: return 0.0 if absf(v) < 1e-4 else signf(v)
	for i in V.size():
		var n := V[i].normalized()
		var q := Vector3(sg.call(n.x) * inner.x, sg.call(n.y) * inner.y, sg.call(n.z) * inner.z)
		var p := q + n * r; V[i] = p; N[i] = n
		var a := n.abs()
		UV[i] = Vector2(p.z, p.y) if a.x >= a.y and a.x >= a.z else (Vector2(p.x, p.z) if a.y >= a.z else Vector2(p.x, p.y))
	arr[Mesh.ARRAY_VERTEX] = V; arr[Mesh.ARRAY_NORMAL] = N; arr[Mesh.ARRAY_TEX_UV] = UV; arr[Mesh.ARRAY_TANGENT] = null
	var am := ArrayMesh.new(); am.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	var st := SurfaceTool.new(); st.create_from(am, 0); st.generate_tangents()
	return st.commit()

## texture position of (z, theta) on a loft made by loft(K, …): u along the length (cosine-spaced stations), v around
static func uv_of(K: Array, z: float, th: float, W: int, H: int) -> Vector2:
	var z0: float = K[0][0]; var z1: float = K[-1][0]
	var t := acos(clampf(1.0 - 2.0 * (z - z0) / (z1 - z0), -1, 1)) / PI
	return Vector2(t * W, fposmod(th, TAU) / TAU * H)

## glass cover and 4-corner recessed aircraft mounting screws for a round instrument (panel faces +z)
func gauge_glass(r: float, x: float, y: float, p: Node3D, screws := 4) -> void:
	mk(Gfx.cyl(r, r, .002, 32), M.gglass, x, y, .007, p, false).rotation.x = PI / 2
	for i in screws:
		var a := PI / 4 + i * TAU / float(max(screws, 1))
		screw(x + cos(a) * r * 1.15, y + sin(a) * r * 1.15, .0032, p, clampf(r * .078, .0024, .0042))

func screw(x: float, y: float, z: float, p: Node3D, r := .004) -> void:
	var s := mk(Gfx.cyl(r, r, r * .7, 10), M.brushed, x, y, z, p, false); s.rotation.x = PI / 2
	mk(Gfx.box(r * 1.65, r * .28, r * .28), M.black, x, y, z + r * .36, p, false).rotation.z = fposmod(x * 73.1 + y * 41.7, PI)

func mk(mesh: Mesh, m: Material, x := 0.0, y := 0.0, z := 0.0, p: Node3D = null, shadow := true) -> MeshInstance3D:
	return Gfx.mi(p if p else model, mesh, m, Vector3(x, y, z), Vector3.ZERO, shadow)

func grp(p: Node3D, x := 0.0, y := 0.0, z := 0.0) -> Node3D:
	var g := Node3D.new(); g.position = Vector3(x, y, z); p.add_child(g); return g

## a clickable control: an invisible box (size) at local offset on node p; it glows when the lesson points at it
func hit(id: String, size: Vector3, x: float, y: float, z: float, p: Node3D) -> void:
	var hl := MeshInstance3D.new(); hl.mesh = Gfx.box(size.x, size.y, maxf(size.z, .004)); hl.position = Vector3(x, y, z)
	var m := HL_MAT.duplicate(); hl.material_override = m; hl.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	p.add_child(hl)
	hits.append({id = id, node = hl, size = size, mat = m})

## ray against the hit boxes; returns the nearest id within maxd or ""
func pick(o: Vector3, d: Vector3, maxd: float) -> String:
	var best := ""; var bd := maxd
	for h in hits:
		var n: Node3D = h.node
		if not n.is_visible_in_tree(): continue
		var inv := n.global_transform.affine_inverse()
		var lo := inv * o; var ld := inv.basis * d
		var half: Vector3 = h.size / 2; var t0 := -1e9; var t1 := 1e9; var ok := true
		for ax in 3:
			if absf(ld[ax]) < 1e-9:
				if absf(lo[ax]) > half[ax]: ok = false; break
			else:
				var a := (-half[ax] - lo[ax]) / ld[ax]; var b := (half[ax] - lo[ax]) / ld[ax]
				t0 = maxf(t0, minf(a, b)); t1 = minf(t1, maxf(a, b))
		if ok and t1 >= t0 and t0 > 0:
			var dist := (n.global_transform * (lo + ld * t0) - o).length()
			if dist < bd: bd = dist; best = h.id
	return best

func highlight(id: String, t: float) -> void:
	for h in hits:
		h.mat.albedo_color.a = (.16 + .14 * sin(t * 6)) if h.id == id else 0.0

# ---------- lofted fuselage ----------
## cubic Hermite interpolation of keyframe column k at station z (keys [z, halfwidth, ytop, ybottom])
static func cr(K: Array, z: float, k: int) -> float:
	var i := 0
	while i < K.size() - 2 and z > K[i + 1][0]: i += 1
	var pk := func(j: int) -> Array: return K[clampi(j, 0, K.size() - 1)]
	var z0: float = pk.call(i)[0]; var h: float = pk.call(i + 1)[0] - z0; var t := clampf((z - z0) / h, 0, 1)
	var m := func(j: int) -> float:
		var a: Array = pk.call(j - 1); var b: Array = pk.call(j + 1)
		var dz: float = b[0] - a[0]
		return (b[k] - a[k]) / (dz if dz != 0 else 1.0) * h
	var y0: float = pk.call(i)[k]; var y1: float = pk.call(i + 1)[k]; var m0: float = m.call(i); var m1: float = m.call(i + 1); var t2 := t * t; var t3 := t2 * t
	return (2 * t3 - 3 * t2 + 1) * y0 + (t3 - 2 * t2 + t) * m0 + (-2 * t3 + 3 * t2) * y1 + (t3 - t2) * m1

static func sec_pt(K: Array, z: float, th: float, o := {}) -> Vector3:
	var nx: float = o.get("nx", 2.6); var nt: float = o.get("nt", 2.2); var nb: float = o.get("nb", 3.2); var cf: float = o.get("cf", .42)
	var hw := maxf(cr(K, z, 1), .002); var yt := cr(K, z, 2); var yb := cr(K, z, 3); var yc := yb + cf * (yt - yb); var c := cos(th); var s := sin(th)
	return Vector3(hw * signf(c) * pow(absf(c), 2 / nx), yc + (yt - yc) * pow(s, 2 / nt) if s >= 0 else yc - (yc - yb) * pow(-s, 2 / nb), z)

## superellipse loft; mask(z, theta) → 0/1 splits faces into two surfaces (e.g. skin / glazing)
static func loft(K: Array, N: int, Mn: int, o := {}, mask := Callable()) -> ArrayMesh:
	var z0: float = K[0][0]; var z1: float = K[-1][0]
	var P := PackedVector3Array(); var UV := PackedVector2Array(); var zs := []
	for i in N + 1:
		var t := float(i) / N; var z := z0 + (z1 - z0) * (.5 - .5 * cos(PI * t)); zs.append(z)
		for j in Mn + 1:
			P.append(sec_pt(K, z, float(j) / Mn * TAU, o)); UV.append(Vector2(t, float(j) / Mn))
	# smooth normals from the grid (seam averaged)
	var Nn := PackedVector3Array(); Nn.resize(P.size())
	var W := Mn + 1
	for i in N + 1:
		for j in Mn + 1:
			var a := P[mini(i + 1, N) * W + j] - P[maxi(i - 1, 0) * W + j]
			var jj := j
			var b := P[i * W + ((jj + 1) % Mn)] - P[i * W + ((jj - 1 + Mn) % Mn)]
			var n := b.cross(a)
			if n.length() < 1e-9: n = Vector3(0, 0, -1 if i == 0 else 1)
			Nn[i * W + j] = n.normalized()
	var G := [PackedInt32Array(), PackedInt32Array()]
	for i in N:
		for j in Mn:
			var a := i * W + j; var b := a + W
			var g := 0
			if mask.is_valid(): g = mask.call((zs[i] + zs[i + 1]) / 2, (j + .5) / Mn * TAU)
			G[g].append_array([a, b, a + 1, b, b + 1, a + 1])
	var am := ArrayMesh.new()
	for g in 2:
		if G[g].is_empty():
			G[g] = PackedInt32Array([0, 0, 0])
		var arr := []; arr.resize(Mesh.ARRAY_MAX)
		arr[Mesh.ARRAY_VERTEX] = P; arr[Mesh.ARRAY_NORMAL] = Nn; arr[Mesh.ARRAY_TEX_UV] = UV; arr[Mesh.ARRAY_INDEX] = G[g]
		am.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	return am

## NACA-00xx blade from r0 to r1, chord c, thickness tk, twist tw; painted tip stripes
static func blade_geo(r0: float, r1: float, c: float, tk: float, ns: int, nc: int, tip: bool, tw: float, base := Color(.2, .21, .23)) -> ArrayMesh:
	var P := PackedVector3Array(); var Cl := PackedColorArray(); var I := PackedInt32Array()
	var naca := func(x: float) -> float: return 5 * tk * (.2969 * sqrt(x) - .126 * x - .3516 * x * x + .2843 * x * x * x - .1036 * x * x * x * x)
	for i in ns + 1:
		var s := float(i) / ns; var r := r0 + (r1 - r0) * s; var a := tw * (s - .7); var ca := cos(a); var sa := sin(a)
		var col := base
		if tip and s > .93: col = Color(.8, .08, .06) if int(floorf((s - .93) / .0234)) % 2 else Color(.92, .92, .92)
		for j in nc:
			var ph := float(j) / nc * TAU; var x := (1 + cos(ph)) / 2; var y = signf(sin(ph)) * naca.call(x) * c; var z := (x - .25) * c
			P.append(Vector3(r, y * ca - z * sa, y * sa + z * ca)); Cl.append(col)
	for i in ns:
		for j in nc:
			var a := i * nc + j; var b := a + nc; var a1 := i * nc + (j + 1) % nc; var b1 := a1 + nc
			I.append_array([a, a1, b, b, a1, b1])
	var c0 := P.size(); P.append(Vector3(r0, 0, 0)); P.append(Vector3(r1, 0, 0)); Cl.append(base); Cl.append(base)
	for j in nc:
		var j1 := (j + 1) % nc
		I.append_array([c0, j1, j, c0 + 1, ns * nc + j, ns * nc + j1])
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var arr := []; arr.resize(Mesh.ARRAY_MAX); arr[Mesh.ARRAY_VERTEX] = P; arr[Mesh.ARRAY_COLOR] = Cl; arr[Mesh.ARRAY_INDEX] = I
	var am := ArrayMesh.new(); am.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	st.create_from(am, 0); st.generate_normals()
	return st.commit()

## extruded 2D outline (in the y-z plane, thickness d along x) — fins and stabilisers
static func ext(pts: Array, d: float) -> ArrayMesh:
	var poly := PackedVector2Array()
	for p in pts: poly.append(Vector2(p[0], p[1]))
	var tri := Geometry2D.triangulate_polygon(poly)
	if tri.is_empty():
		poly.reverse(); tri = Geometry2D.triangulate_polygon(poly)
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for s in [-1, 1]:
		for k in range(0, tri.size(), 3):
			var idx := [tri[k], tri[k + 1], tri[k + 2]] if s > 0 else [tri[k], tri[k + 2], tri[k + 1]]
			for ii in idx: st.add_vertex(Vector3(s * d / 2, poly[ii].y, poly[ii].x))
	for i in poly.size():
		var a := poly[i]; var b := poly[(i + 1) % poly.size()]
		var q := [Vector3(-d / 2, a.y, a.x), Vector3(d / 2, a.y, a.x), Vector3(d / 2, b.y, b.x), Vector3(-d / 2, b.y, b.x)]
		for ii in [0, 1, 2, 0, 2, 3]: st.add_vertex(q[ii])
		for ii in [0, 2, 1, 0, 3, 2]: st.add_vertex(q[ii])
	st.generate_normals()
	return st.commit()

## live rods (pitch links / scissors) re-aimed every frame between two attachment points
var rods: Array = []
func rod(r: float, m: Material, A: Node3D, a: Vector3, B: Node3D, b: Vector3) -> void:
	var o := MeshInstance3D.new(); o.mesh = Gfx.merge([[Gfx.cyl(r, r, 1, 8), Gfx.xf(Vector3(0, .5, 0))]]); o.material_override = m
	model.add_child(o); rods.append({m = o, A = A, a = a, B = B, b = b})

func upd_rods() -> void:
	var inv := model.global_transform.affine_inverse()
	for r in rods:
		var pa: Vector3 = inv * (r.A.global_transform * r.a); var pb: Vector3 = inv * (r.B.global_transform * r.b)
		var d := pb - pa; var l := d.length()
		var o: MeshInstance3D = r.m
		o.position = pa
		if l > 1e-5:
			var y := d / l; var x := y.cross(Vector3.FORWARD)
			if x.length() < 1e-3: x = y.cross(Vector3.RIGHT)
			x = x.normalized(); var z := x.cross(y)
			o.basis = Basis(x, y * l, z)

func _blur_tex() -> ImageTexture:
	var img := Image.create(256, 256, false, Image.FORMAT_RGBA8)
	for y in 256:
		for x in 256:
			var dx := float(x - 128) / 128.0; var dy := float(y - 128) / 128.0
			var d := sqrt(dx * dx + dy * dy)
			var ang := atan2(dy, dx)
			var streak := 0.82 + 0.18 * cos(ang * 2.0)
			var a := 0.0; var c := Color(.16, .17, .19)
			if d < .12: a = lerpf(0.0, .28, d / .12)
			elif d < .90: a = lerpf(.28, .20, (d - .12) / .78) * streak
			elif d < .97: a = lerpf(.20, .30, (d - .90) / .07); c = c.lerp(Color(.42, .42, .44), (d - .90) / .07)
			elif d < 1.0: a = lerpf(.30, 0.0, (d - .97) / .03); c = Color(.42, .42, .44)
			c.a = a; img.set_pixel(x, y, c)
	return Gfx.tex(img)

func blur_disk(r: float, p: Node3D) -> MeshInstance3D:
	var m := StandardMaterial3D.new(); m.albedo_texture = _blur_tex(); m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.roughness = .75; m.metallic = .1; m.cull_mode = BaseMaterial3D.CULL_DISABLED; m.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
	m.albedo_color = Color(1, 1, 1, 0)
	var q := PlaneMesh.new(); q.size = Vector2(2 * r, 2 * r)
	return mk(q, m, 0, 0, 0, p, false)

## tinted crinkle/enamel cockpit housing material backed by cockpit_surface.gdshader
static func crinkle_mat(col: Color, rough := 0.64, metal := 0.14, uv_sc := 18.0) -> ShaderMaterial:
	return surf_mat(col, col.darkened(0.32), rough, metal, uv_sc, 1.7, 0.0, 0.18, 0.055)

## an instrument panel rendered by a 2D Control into a texture on a quad, shaded with cockpit_panel.gdshader
func panel_quad(w: float, h: float, ps: float, p: Node3D, drawer: Control, top_shadow := 0.36, grain_str := 0.55) -> SubViewport:
	_ensure_cockpit_assets()
	var vp := SubViewport.new(); vp.size = Vector2i(int(w * ps), int(h * ps)); vp.transparent_bg = false
	vp.msaa_2d = Viewport.MSAA_2X
	vp.render_target_update_mode = SubViewport.UPDATE_ONCE; vp.disable_3d = true
	drawer.size = Vector2(vp.size); vp.add_child(drawer); add_child(vp)
	var m := ShaderMaterial.new()
	m.shader = _SH_PANEL
	m.set_shader_parameter("panel_tex", vp.get_texture())
	m.set_shader_parameter("grain_tex", _TEX_NOISE_CRK)
	m.set_shader_parameter("grain_scale", Vector2(maxf(10.0, w * 34.0), maxf(10.0, h * 34.0)))
	m.set_shader_parameter("grain_strength", grain_str)
	m.set_shader_parameter("base_roughness", 0.70)
	m.set_shader_parameter("base_metallic", 0.12)
	m.set_shader_parameter("top_shadow", top_shadow)
	m.set_shader_parameter("edge_ao", 0.18)
	m.set_shader_parameter("emission_base", 0.30)
	m.set_shader_parameter("backlight_energy", 0.0)
	panel_mats.append(m)
	var q := QuadMesh.new(); q.size = Vector2(w, h)
	mk(q, m, 0, 0, 0, p, false)
	return vp

## interior key/fill cockpit lighting rig so switches, bezels, and consoles show rich 3D specular modeling
func setup_cockpit_lighting(seat_local: Vector3, nvg := false, soviet := false) -> void:
	# Soft sky-bounce fill aft of brow so metallic switches & dark bezels gleam without glaring off glass
	ck_fill_light = OmniLight3D.new()
	ck_fill_light.light_color = Color("dde8f4")
	ck_fill_light.light_energy = 0.28
	ck_fill_light.light_specular = 0.14
	ck_fill_light.omni_range = 2.8
	ck_fill_light.omni_attenuation = 1.50
	ck_fill_light.position = seat_local + Vector3(0.0, 0.28, -0.10)
	model.add_child(ck_fill_light)

	# Diffuse-only cockpit wash light (light_specular = 0 eliminates bright point-light blobs on dial glass in Forward+)
	ck_panel_light = OmniLight3D.new()
	ck_panel_light.light_color = Color("52ff98") if nvg else (Color("ff9870") if soviet else Color("ffe4be"))
	ck_panel_light.light_energy = 0.08
	ck_panel_light.light_specular = 0.0
	ck_panel_light.omni_range = 1.80
	ck_panel_light.omni_attenuation = 1.85
	ck_panel_light.position = seat_local + Vector3(0.0, -0.10, -0.18)
	model.add_child(ck_panel_light)

func update_cockpit_lighting(el: bool, dome_on: bool, nvg := false, soviet := false) -> void:
	var tint := Color("5cff9a") if nvg else (Color("ff8c5a") if soviet else Color("ffe2b8"))
	var bl := (0.36 if dome_on else 0.14) if el else 0.0
	for pm in panel_mats:
		if pm is ShaderMaterial:
			pm.set_shader_parameter("backlight_tint", tint)
			pm.set_shader_parameter("backlight_energy", bl)
	if ck_panel_light:
		ck_panel_light.light_energy = (0.28 if dome_on else 0.09) if el else 0.0
	if ck_fill_light:
		ck_fill_light.light_energy = 0.44 if dome_on else 0.28

# ---------- shared GLB loader, node finder, material tuner & light empties ----------

func _load_glb_scene(path: String) -> Node3D:
	var scene_root: Node3D = null
	if path != "" and FileAccess.file_exists(path):
		var bytes := FileAccess.get_file_as_bytes(path)
		if bytes.size() > 0:
			var gltf := GLTFDocument.new()
			var state := GLTFState.new()
			var err := gltf.append_from_buffer(bytes, "", state)
			if err == OK:
				var gen := gltf.generate_scene(state)
				if gen is Node3D:
					scene_root = gen
	if scene_root == null and path != "" and ResourceLoader.exists(path):
		var packed = ResourceLoader.load(path)
		if packed is PackedScene:
			var inst = packed.instantiate()
			if inst is Node3D:
				scene_root = inst
	if scene_root == null:
		push_warning("HeliBase: model not found at " + path)
		scene_root = Node3D.new()
	return scene_root

func _find_node(n: Node, target: String) -> Node3D:
	if n == null:
		return null
	if n.name == target or n.name.begins_with(target + ".") or n.name.begins_with(target + "_"):
		if n is Node3D:
			return n as Node3D
	for c in n.get_children():
		var f := _find_node(c, target)
		if f != null:
			return f
	return null

func _node_pos_relative_to(ancestor: Node3D, node: Node3D) -> Vector3:
	var xf := Transform3D.IDENTITY
	var cur: Node = node
	while cur != null and cur != ancestor:
		if cur is Node3D:
			xf = (cur as Node3D).transform * xf
		cur = cur.get_parent()
	return xf.origin

func _find_light_empties(n: Node) -> Dictionary:
	var out := {}
	if n == null:
		return out
	var root3d: Node3D = n as Node3D
	for key in ["NavLeft", "NavRight", "NavTail", "StrobeTop", "StrobeBot", "LandingLight"]:
		var found := _find_node(n, key)
		if found != null:
			out[key] = _node_pos_relative_to(root3d, found) if root3d != null else found.position
	return out

func _tune_materials(n: Node) -> void:
	if n is MeshInstance3D:
		var mi := n as MeshInstance3D
		var lname := mi.name.to_lower()
		var is_frame_part := ("frame" in lname) or ("mullion" in lname) or ("roof" in lname) or ("bow" in lname) or ("pillar" in lname) or ("post" in lname)
		var is_glass := (("glass" in lname) or ("canopy" in lname) or ("window" in lname)) and (not is_frame_part)
		if is_glass:
			var g := StandardMaterial3D.new()
			g.albedo_color = Color(0.14, 0.22, 0.27, 0.28)
			g.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
			g.roughness = 0.03
			g.metallic = 0.22
			g.metallic_specular = 1.0
			g.cull_mode = BaseMaterial3D.CULL_BACK
			mi.material_override = g
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		elif "seat" in lname or "bulkhead" in lname:
			mi.visible = false
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		else:
			var has_textured_surface := false
			if mi.mesh != null:
				for si in mi.mesh.get_surface_count():
					var sm = mi.mesh.surface_get_material(si)
					if sm is StandardMaterial3D:
						var std := sm as StandardMaterial3D
						std.cull_mode = BaseMaterial3D.CULL_BACK
						if std.albedo_texture != null:
							has_textured_surface = true
			if mi.material_override is StandardMaterial3D:
				var mo := mi.material_override as StandardMaterial3D
				mo.cull_mode = BaseMaterial3D.CULL_BACK
				if mo.albedo_texture != null:
					has_textured_surface = true
			if (("frame" in lname) or ("mullion" in lname) or ("pillar" in lname) or ("post" in lname)) and not has_textured_surface:
				var base_c := Color("24282e")
				if mi.mesh and mi.mesh.get_surface_count() > 0:
					var sm0 = mi.mesh.surface_get_material(0)
					if sm0 is StandardMaterial3D:
						base_c = (sm0 as StandardMaterial3D).albedo_color.darkened(0.22)
				mi.material_override = crinkle_mat(base_c, 0.56, 0.24, 16.0)
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	for c in n.get_children():
		_tune_materials(c)


