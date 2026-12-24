class_name WorldBuilder
## Builds the static valley world (terrain, airfield, river, town, plant, railway, forests, church, power line).
## Uses Blender 4.2 PBR .glb models (via GLTFDocument) and reference-derived flat PNG textures.
## Night-light materials and window materials are collected in metadata so main.gd animates them at night.

var root: Node3D
var rng := RandomNumberGenerator.new()
var night_lights: Array = []     # [material, base colour]
var night_windows: Array = []    # [material, k]
var traffic: Array = []          # lanes for moving cars
var smoke_src: Array = []        # chimney tops
var _reg_mats := {}              # avoid duplicate night_windows entries

func R(a: float, b: float) -> float: return rng.randf_range(a, b)
func rnd() -> float: return rng.randf()
func pick(a: Array): return a[rng.randi() % a.size()]
func G(x: float, z: float) -> float: return U.ground_h(x, z)

func build() -> Node3D:
	rng.seed = 7
	root = Node3D.new(); root.name = "World"
	excl = Image.create(EXN, EXN, false, Image.FORMAT_L8); excl.fill(Color.WHITE)
	_terrain(); _airfield(); _water(); _town(); _grass()
	root.set_meta("night_lights", night_lights); root.set_meta("night_windows", night_windows)
	root.set_meta("traffic", traffic); root.set_meta("smoke", smoke_src)
	_own(root, root)
	return root

func _own(n: Node, owner_: Node) -> void:
	for c in n.get_children():
		c.owner = owner_; _own(c, owner_)

func _register_night_windows_mesh(mesh: Mesh, k := 1.0) -> void:
	if mesh == null: return
	for s in mesh.get_surface_count():
		var m := mesh.surface_get_material(s)
		if m is StandardMaterial3D:
			var std := m as StandardMaterial3D
			if std.emission_texture != null:
				std.emission_enabled = true
				std.emission = Color.BLACK
				std.emission_energy_multiplier = 0.0
				var id := std.get_instance_id()
				if not _reg_mats.has(id):
					_reg_mats[id] = true
					night_windows.append([std, k])

func _tune_glb_node(n: Node, night_k := 0.0) -> void:
	if n is MeshInstance3D:
		var mi_n := n as MeshInstance3D
		if mi_n.mesh != null:
			for s in mi_n.mesh.get_surface_count():
				var m := mi_n.mesh.surface_get_material(s)
				if m is StandardMaterial3D:
					var std := m as StandardMaterial3D
					if std.transparency == BaseMaterial3D.TRANSPARENCY_DISABLED and std.cull_mode == BaseMaterial3D.CULL_DISABLED:
						pass
					if night_k > 0.0 and std.emission_texture != null:
						std.emission_enabled = true
						std.emission = Color.BLACK
						std.emission_energy_multiplier = 0.0
						var id := std.get_instance_id()
						if not _reg_mats.has(id):
							_reg_mats[id] = true
							night_windows.append([std, night_k])
	for c in n.get_children():
		_tune_glb_node(c, night_k)

func _place_glb(path: String, pos: Vector3, rot := Vector3.ZERO, scl := Vector3.ONE, night_k := 0.0, parent: Node = null, node_name := "") -> Node3D:
	var sc := Gfx.load_glb_scene(path)
	if sc == null:
		sc = Node3D.new()
	if node_name != "":
		sc.name = node_name
	sc.position = pos
	sc.rotation = rot
	sc.scale = scl
	_tune_glb_node(sc, night_k)
	(parent if parent != null else root).add_child(sc)
	return sc

# ---------------- textures ----------------
var _T := {}
func conc_img() -> Image:
	if not _T.has("conc"):
		var img := Gfx.load_png_img("res://textures/world/apron_concrete_alb.png")
		if img == null:
			img = Gfx.noise_img(512, .09, 5, 4, .5, .7)
		_T.conc = img
	return _T.conc

func conc_nrm() -> Texture2D:
	if not _T.has("conc_n"):
		_T.conc_n = Gfx.load_png_tex("res://textures/world/apron_concrete_nrm.png")
	return _T.conc_n

func asph_img() -> Image:
	if not _T.has("asph_img"):
		var img := Gfx.load_png_img("res://textures/world/asphalt_alb.png")
		if img == null:
			img = Gfx.noise_img(512, .12, 9, 4, .18, .3)
		_T.asph_img = img
	return _T.asph_img

func asph_nrm() -> Texture2D:
	if not _T.has("asph_n"):
		_T.asph_n = Gfx.load_png_tex("res://textures/world/asphalt_nrm.png")
	return _T.asph_n

func night_light(col: Color, pts: Array, r := .11) -> void:
	var m := Gfx.unshaded(col, 1.0)
	night_lights.append([m, col])
	Gfx.multi(root, Gfx.sphere(r, 10, 6), m, pts.map(func(p): return {x = p.x, y = p.y, z = p.z}), false)
	Gfx.multi(root, Gfx.cyl(.06, .08, .25, 8), Gfx.mat(Gfx.hexc(0x3a3d40), .5, .6), pts.map(func(p): return {x = p.x, y = p.y - .17, z = p.z}), false)

# ---------------- terrain ----------------
func noise_tex(k: String) -> Texture2D:
	if not _T.has("nt_" + k):
		match k:
			"a": _T["nt_a"] = Gfx.tex(Gfx.noise_img(512, .016, 41, 5))
			"b": _T["nt_b"] = Gfx.tex(Gfx.noise_img(512, .011, 43, 4))
			"n": _T["nt_n"] = Gfx.nmap(Gfx.noise_img(512, .035, 47, 5), 5.0)
	return _T["nt_" + k]

func decal(img: Image, rough := .85, nstr := 1.0, tint := Color.WHITE, layer := 1.0, uvs := Vector2.ONE, grime := .3, nrm_tex: Texture2D = null) -> ShaderMaterial:
	var m := ShaderMaterial.new(); m.shader = load("res://shaders/world/ground_decal.gdshader")
	m.set_shader_parameter("albedo_tex", Gfx.tex(img))
	m.set_shader_parameter("normal_tex", nrm_tex if nrm_tex != null else Gfx.nmap(img, maxf(nstr, .01) * 2.0))
	m.set_shader_parameter("noise_tex", noise_tex("b")); m.set_shader_parameter("tint", tint); m.set_shader_parameter("rough", rough)
	m.set_shader_parameter("normal_depth", 1.0 if nstr > 0 else 0.0); m.set_shader_parameter("layer", layer); m.set_shader_parameter("uv_scale", uvs)
	m.set_shader_parameter("grime", grime)
	return m

func _terrain() -> void:
	var n := U.TN + 1; var step := U.TS / U.TN
	U.load_height()
	var H := U._h
	var P := PackedVector3Array(); P.resize(n * n)
	var N := PackedVector3Array(); N.resize(n * n)
	for j in n:
		for i in n:
			var k := j * n + i
			var x := -U.TS / 2 + i * step; var z := -U.TS / 2 + j * step
			P[k] = Vector3(x, H[k], z)
			var hx := H[j * n + mini(i + 1, n - 1)] - H[j * n + maxi(i - 1, 0)]
			var hz := H[mini(j + 1, n - 1) * n + i] - H[maxi(j - 1, 0) * n + i]
			N[k] = Vector3(-hx, 2 * step, -hz).normalized()
	var I := PackedInt32Array(); I.resize(U.TN * U.TN * 6)
	var c := 0
	for j in U.TN:
		for i in U.TN:
			var a := j * n + i; var b := a + 1; var d := a + n; var e := d + 1
			I[c] = a; I[c + 1] = e; I[c + 2] = d; I[c + 3] = a; I[c + 4] = b; I[c + 5] = e; c += 6
	var arr := []; arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = P; arr[Mesh.ARRAY_NORMAL] = N; arr[Mesh.ARRAY_INDEX] = I
	var am := ArrayMesh.new(); am.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	var m := ShaderMaterial.new(); m.shader = load("res://shaders/world/terrain.gdshader")
	var cimg := Image.create_from_data(n, n, false, Image.FORMAT_RGB8, FileAccess.get_file_as_bytes("res://baked/color.bin"))
	var mb := FileAccess.get_file_as_bytes("res://baked/mask.bin")
	if mb.size() != n * n * 4:
		mb = PackedByteArray(); mb.resize(n * n * 4)
	var mimg := Image.create_from_data(n, n, false, Image.FORMAT_RGBA8, mb)
	height_tex = ImageTexture.create_from_image(Image.create_from_data(n, n, false, Image.FORMAT_RF, H.to_byte_array()))
	m.set_shader_parameter("color_map", ImageTexture.create_from_image(cimg)); m.set_shader_parameter("mask_map", ImageTexture.create_from_image(mimg))
	m.set_shader_parameter("height_map", height_tex)
	m.set_shader_parameter("noise_a", noise_tex("a")); m.set_shader_parameter("noise_b", noise_tex("b")); m.set_shader_parameter("detail_n", noise_tex("n"))
	for bname in ["meadow", "forest", "gravel", "rock"]:
		m.set_shader_parameter(bname + "_alb", Gfx.load_png_tex("res://textures/world/terrain_" + bname + "_alb.png"))
		m.set_shader_parameter(bname + "_nrm", Gfx.load_png_tex("res://textures/world/terrain_" + bname + "_nrm.png"))
	var t := Gfx.mi(root, am, m, Vector3.ZERO, Vector3.ZERO, false); t.name = "Terrain"
	root.set_meta("terrain_mat", m); root.set_meta("height_tex", height_tex)
var height_tex: ImageTexture

func flat(w: float, d: float, img: Image, x: float, y: float, z: float, rep := Vector2.ONE, ry := 0.0, nstr := 2.0, tint := Color.WHITE, layer := 1.0, rough := .88, nrm_tex: Texture2D = null, grime := .3) -> MeshInstance3D:
	var m := decal(img, rough, nstr, tint, layer, Vector2.ONE, grime, nrm_tex)
	return Gfx.mi(root, Gfx.plane(w, d, rep), m, Vector3(x, y, z), Vector3(0, ry, 0), false)

# ---------------- airfield ----------------
func _airfield() -> void:
	ex_rect(-46, -46, 46, 46); ex_rect(-311, -186, 311, -154); ex_rect(-64, 28, -32, 52); ex_rect(34, 40, 46, 50); ex_rect(58, 18, 66, 26); ex_rect(-25, 48, -15, 52)
	flat(90, 90, conc_img(), 0, .01, 0, Vector2(90 / 18.0, 90 / 18.0), 0, 2.0, Color(.84, .83, .8), 1.0, .88, conc_nrm())
	# helipad: PBR concrete apron with painted white ring + H + yellow outer ring
	var pad := conc_img().duplicate() as Image
	pad.resize(1024, 1024)
	var ring := func(r0: float, r1: float, col: Color):
		for yy in 1024:
			var dy := yy - 512.0
			if absf(dy) > r1: continue
			var xo := sqrt(maxf(0, r1 * r1 - dy * dy)); var xi := sqrt(maxf(0, r0 * r0 - dy * dy)) if absf(dy) < r0 else 0.0
			if absf(dy) < r0:
				pad.fill_rect(Rect2i(int(512 - xo), yy, int(xo - xi), 1), col); pad.fill_rect(Rect2i(int(512 + xi), yy, int(xo - xi), 1), col)
			else:
				pad.fill_rect(Rect2i(int(512 - xo), yy, int(2 * xo), 1), col)
	var wh := Color(.94, .94, .92)
	ring.call(427.0, 453.0, wh); ring.call(463.0, 477.0, Color(.9, .76, .1))
	pad.fill_rect(Rect2i(330, 280, 70, 464), wh); pad.fill_rect(Rect2i(624, 280, 70, 464), wh); pad.fill_rect(Rect2i(400, 476, 224, 70), wh)
	flat(26, 26, pad, 0, .02, 0, Vector2.ONE, 0, 2.0, Color(.88, .87, .85), 2.0, .88, conc_nrm())
	# taxiway from apron to runway + yellow lead-in lines
	flat(14, 112, conc_img(), 0, .01, -100, Vector2(14 / 18.0, 112 / 18.0), 0, 2.0, Color(.84, .83, .8), 1.0, .88, conc_nrm())
	ex_rect(-8, -156, 8, -44)
	var ylw := Image.create(8, 8, false, Image.FORMAT_RGBA8); ylw.fill(Color(.92, .74, .12))
	var ym := decal(ylw, .6, 0.0, Color.WHITE, 3.0, Vector2.ONE, .45)
	for L in [[Vector2(0, -14.5), Vector2(0, -150)], [Vector2(-12, 0), Vector2(-30, 0), Vector2(-48, 12), Vector2(-48, 28)]]:
		strip(L, .3, .0, ym, 2.0)
	# asphalt runway with PBR asphalt base + painted threshold/centerline markings
	var rw := asph_img().duplicate() as Image
	rw.resize(128, 256)
	var rwy := Image.create(128, 1024, false, Image.FORMAT_RGBA8)
	rwy.blit_rect(rw, Rect2i(0, 0, 128, 256), Vector2i(0, 0)); rwy.blit_rect(rw, Rect2i(0, 0, 128, 256), Vector2i(0, 256))
	rwy.blit_rect(rw, Rect2i(0, 0, 128, 256), Vector2i(0, 512)); rwy.blit_rect(rw, Rect2i(0, 0, 128, 256), Vector2i(0, 768))
	var mk := Color(.9, .9, .9)
	var yy := 95
	while yy < 1024 - 95:
		rwy.fill_rect(Rect2i(62, yy, 4, 45), mk); yy += 80
	rwy.fill_rect(Rect2i(4, 0, 3, 1024), mk); rwy.fill_rect(Rect2i(121, 0, 3, 1024), mk)
	for kk in 8:
		rwy.fill_rect(Rect2i(12 + kk * 13, 8, 8, 65), mk); rwy.fill_rect(Rect2i(12 + kk * 13, 1024 - 73, 8, 65), mk)
	flat(30, 620, rwy, 0, .015, -170, Vector2.ONE, PI / 2, 1.5, Color.WHITE, 1.0, .8, asph_nrm())

	# Blender PBR airfield structures
	_place_glb("res://models/world/airfield_hangar.glb", Vector3(-48, 0, 40), Vector3.ZERO, Vector3.ONE, 0.0)
	_place_glb("res://models/world/airfield_office.glb", Vector3(40, 0, 45), Vector3(0, PI, 0), Vector3.ONE, 0.9)
	_place_glb("res://models/world/airfield_tower.glb", Vector3(62, 0, 22), Vector3.ZERO, Vector3.ONE, 0.9)
	_place_glb("res://models/world/airfield_fueltank.glb", Vector3(-20, 0, 50), Vector3.ZERO, Vector3.ONE, 0.0)

	# Windsock preserving Sock/Arm extending along +Z
	var sock := _place_glb("res://models/world/windsock.glb", Vector3(24, 0, -16), Vector3.ZERO, Vector3.ONE, 0.0, root, "Sock")
	if sock.get_node_or_null("Arm") == null:
		var found_arm := sock.find_child("Arm*", true, false)
		if found_arm != null:
			found_arm.name = "Arm"
			if found_arm.get_parent() != sock:
				found_arm.reparent(sock)

	# Airfield lights: green heliport perimeter, white runway edges, green/red thresholds, apron flood light
	var ring_pts := []
	for i in 20: ring_pts.append(Vector3(cos(i / 20.0 * TAU) * 12.4, .3, sin(i / 20.0 * TAU) * 12.4))
	night_light(Color(.19, 1, .38), ring_pts)
	var ed := []
	for x in range(-300, 301, 30):
		for z in [-185.5, -154.5]: ed.append(Vector3(x, .3, z))
	night_light(Color(1, .95, .82), ed)
	var th := []; var te := []
	var z := -184.0
	while z <= -156: th.append(Vector3(-309, .3, z)); te.append(Vector3(309, .3, z)); z += 3.5
	night_light(Color(.19, 1, .38), th); night_light(Color(1, .13, .13), te)
	night_light(Color(1, .9, .69), [Vector3(-33, 6.6, 28.6), Vector3(-63, 6.6, 28.6), Vector3(35, 3.6, 40.7)], .18)

	# Floodlight mast + SpotLight3D named "Flood"
	_place_glb("res://models/world/floodlight_mast.glb", Vector3(-30.6, 0, 26.6), Vector3(0, atan2(30.6, -26.6), 0), Vector3.ONE, 0.0)
	var flood := SpotLight3D.new(); flood.name = "Flood"; flood.light_color = Color(1, .89, .69); flood.light_energy = 0; flood.spot_range = 90; flood.spot_angle = 36
	flood.position = Vector3(-30, 11, 26); root.add_child(flood); flood.look_at_from_position(flood.position, Vector3.ZERO)
	night_light(Color(.72, .66, .56), [Vector3(-30.15, 10.95, 26.15)], .2)
	night_light(Color(1, .13, .06), [Vector3(62, 15.7, 22)], .2)

	var cars := []
	for q in [[52, 30, .1], [56, 30, .05], [60, 31, -.05], [48, 52, 1.6]]: cars.append({x = q[0], y = 0.0, z = q[1], ry = q[2], c = pick(CARC)})
	park(cars)

# ---------------- water ----------------
func _water() -> void:
	var rp := []
	var zz := -4450.0
	while zz <= 4450: rp.append(Vector2(U.river_x(zz), zz)); zz += 10
	ex_line(rp, 116)
	for a in 64: ex_rect(U.LAKE.x + cos(a / 64.0 * TAU) * 95 - 95, U.LAKE.z + sin(a / 64.0 * TAU) * 95 - 95, U.LAKE.x + cos(a / 64.0 * TAU) * 95 + 95, U.LAKE.z + sin(a / 64.0 * TAU) * 95 + 95)
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var prev := []
	var z := -4450.0
	while z <= 4450:
		var xc := U.river_x(z); var cur := [Vector3(xc - 56, 0, z), Vector3(xc + 56, 0, z)]
		if prev.size():
			for vv in [prev[0], cur[1], cur[0], prev[0], prev[1], cur[1]]:
				st.set_normal(Vector3.UP); st.set_uv(Vector2(vv.x, vv.z) / 50.0); st.add_vertex(vv)
		prev = cur; z += 15
	var seg := 96
	for i in seg:
		var a0 := TAU * i / seg; var a1 := TAU * (i + 1) / seg
		for vv in [Vector3(U.LAKE.x, 0, U.LAKE.z), Vector3(U.LAKE.x + cos(a1) * U.LAKE_R, 0, U.LAKE.z + sin(a1) * U.LAKE_R), Vector3(U.LAKE.x + cos(a0) * U.LAKE_R, 0, U.LAKE.z + sin(a0) * U.LAKE_R)]:
			st.set_normal(Vector3.UP); st.set_uv(Vector2(vv.x, vv.z) / 50.0); st.add_vertex(vv)
	var sh := ShaderMaterial.new(); sh.shader = load("res://shaders/world/water.gdshader")
	var nimg := Gfx.noise_img(512, .03, 11, 4)
	sh.set_shader_parameter("normal_tex", Gfx.nmap(nimg, 6))
	sh.set_shader_parameter("foam_tex", noise_tex("a"))
	var w := Gfx.mi(root, st.commit(), sh, Vector3(0, U.WATER_Y, 0), Vector3.ZERO, false); w.name = "Water"

# ---------------- town ----------------
const CARC := [Color("e8e8e8"), Color("b8bcc0"), Color("202428"), Color("9a1c1c"), Color("1d3d7a"), Color("d8cfa8"), Color("4c5a3c"), Color("6b6f74"), Color("f2f2f0")]

func road_y(x: float, z: float) -> float:
	return maxf(G(x, z), 1.4 if absf(x - U.river_x(z)) < 78 else -1e9)

func asph(dash: bool) -> ShaderMaterial:
	var src := asph_img().duplicate() as Image
	src.resize(64, 128)
	var c := Color(.85, .85, .83)
	src.fill_rect(Rect2i(2, 0, 2, 128), c); src.fill_rect(Rect2i(60, 0, 2, 128), c)
	if dash: src.fill_rect(Rect2i(31, 0, 2, 60), c)
	return decal(src, .82, 1.5, Color.WHITE, 3.0, Vector2.ONE, .35, asph_nrm())

## ribbon draped on the ground along pts (x,z pairs)
func strip(pts: Array, width: float, y_off: float, m: Material, step := 4.0, off := 0.0, vlen := 8.0, rail := false) -> Array:
	var P := []
	for i in pts.size() - 1:
		var a: Vector2 = pts[i]; var b: Vector2 = pts[i + 1]; var n := maxi(1, ceili(a.distance_to(b) / step))
		for k in n: P.append(a.lerp(b, float(k) / n))
	P.append(pts[-1])
	ex_line(P, width + 1.5)
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var acc := 0.0; var rows := []
	for i in P.size():
		var p: Vector2 = P[i]; var q: Vector2 = P[mini(i + 1, P.size() - 1)]; var r: Vector2 = P[maxi(i - 1, 0)]
		var t := (q - r).normalized(); var nn := Vector2(-t.y, t.x)
		if i: acc += p.distance_to(P[i - 1])
		var row := []
		for s in [-1, 1]:
			var xz: Vector2 = p + nn * (off + s * width / 2)
			var y := (G(xz.x, xz.y) if rail else road_y(xz.x, xz.y)) + y_off
			row.append([Vector3(xz.x, y, xz.y), Vector2(0 if s < 0 else 1, acc / vlen)])
		rows.append(row)
	for i in rows.size() - 1:
		var A = rows[i][0]; var B = rows[i][1]; var Cc = rows[i + 1][0]; var D = rows[i + 1][1]
		for vv in [A, Cc, B, B, Cc, D]:
			st.set_uv(vv[1]); st.add_vertex(vv[0])
	st.generate_normals(); st.generate_tangents()
	Gfx.mi(root, st.commit(), m, Vector3.ZERO, Vector3.ZERO, false)
	return P

func park(L: Array) -> void:
	if not _T.has("car"):
		_T.car = Gfx.car_meshes()
	var cm: Array = _T.car
	var plain := L.map(func(q): return {x = q.x, y = q.y, z = q.z, ry = q.ry})
	Gfx.multi(root, cm[0], null, L).visibility_range_end = 1500
	Gfx.multi(root, cm[1], null, plain, false).visibility_range_end = 1500
	Gfx.multi(root, cm[2], null, plain, false).visibility_range_end = 900
	Gfx.multi(root, cm[3], null, plain, false).visibility_range_end = 600
	Gfx.multi(root, cm[4], null, plain, false).visibility_range_end = 450
	Gfx.multi(root, cm[5], null, plain, false).visibility_range_end = 450

func _town() -> void:
	var A1 := 1000.0; var A2 := 1260.0; var CS := [-820.0, -580.0, -340.0, -100.0, 140.0, 380.0]; var ZN := -1000.0; var ZS := 1000.0
	var riv := []
	var z := -3600.0
	while z <= 3600: riv.append(Vector2(U.river_x(z) + 82, z)); z += 40
	var acc_r := [Vector2(52, 38), Vector2(160, 52), Vector2(300, 72), Vector2(440, 112), Vector2(560, 140), Vector2(780, 140)]
	var roadM := asph(true); var streetM := asph(false)
	var ROADS := [{p = [Vector2(A1, -1150), Vector2(A1, ZS)], w = 12.0, m = roadM}, {p = [Vector2(A2, ZN), Vector2(A2, ZS)], w = 12.0, m = roadM},
		{p = riv, w = 10.0, m = roadM}, {p = acc_r, w = 10.0, m = roadM}]
	for cz in CS: ROADS.append({p = [Vector2(790, cz), Vector2(1470, cz)], w = 9.0, m = streetM, y = .03})
	for r in ROADS: r.P = strip(r.p, r.w, .1 + r.get("y", 0.0), r.m)

	# Modular concrete girder river bridge (assembled cleanly along span L ~ 156 m without stretching piers/textures)
	var B: Array = ROADS[3].P.filter(func(pp): return absf(pp.x - U.river_x(pp.y)) < 80)
	var a: Vector2 = B[0]; var b: Vector2 = B[-1]; var L := a.distance_to(b); var ang := atan2(b.x - a.x, b.y - a.y); var c := (a + b) / 2
	var g := Node3D.new(); g.name = "RiverBridge"; g.position = Vector3(c.x, 0, c.y); g.rotation.y = ang; root.add_child(g)
	var span_len := 26.0
	var n_spans := maxi(1, roundi((L + 2.0) / span_len))
	var total_span := n_spans * span_len
	var span_mesh := Gfx.glb_mesh("res://models/world/bridge_span.glb")
	var pier_mesh := Gfx.glb_mesh("res://models/world/bridge_pier.glb")
	var abut_mesh := Gfx.glb_mesh("res://models/world/bridge_abutment.glb")
	for si in n_spans:
		var sz := -total_span * 0.5 + (si + 0.5) * span_len
		Gfx.mi(g, span_mesh, null, Vector3(0, 0, sz))
		if si > 0:
			Gfx.mi(g, pier_mesh, null, Vector3(0, 0, -total_span * 0.5 + si * span_len))
	Gfx.mi(g, abut_mesh, null, Vector3(0, 0, -total_span * 0.5), Vector3(0, PI, 0))
	Gfx.mi(g, abut_mesh, null, Vector3(0, 0, total_span * 0.5))

	# Railway: PBR crushed-stone ballast + rails + Blender freight train (2TE10 loco + boxcars + tankers)
	var bal_img := Gfx.load_png_img("res://textures/world/ballast_alb.png")
	var bal_nrm := Gfx.load_png_tex("res://textures/world/ballast_nrm.png")
	var balm := decal(bal_img if bal_img != null else Gfx.noise_img(128, .2, 31, 3, .4, .55), .95, 2.0, Color.WHITE, 2.0, Vector2.ONE, .2, bal_nrm)
	var rP := []
	z = -3600.0
	while z <= 3600: rP.append(Vector2(U.rail_x(z), z)); z += 20
	strip(rP, 4.4, .12, balm, 6.0, 0.0, 4.0, true)
	var railM := Gfx.mat(Gfx.hexc(0x8a8580), .35, .9)
	for off in [-.72, .72]: strip(rP, .09, .32, railM, 6.0, off, 8.0, true)

	var wag := []; var tank := []
	z = 280.0
	for i in 16:
		var rx0 := U.rail_x(z + 7.0)
		var ry_dir := atan2(U.rail_x(z + 12.0) - U.rail_x(z + 2.0), 10.0)
		var qd := {x = rx0, y = G(rx0, z + 7.0) + .32, z = z + 7.0, ry = ry_dir, c = pick([Color("8c5640"), Color("9e684c"), Color("78523e"), Color("82786e")])}
		(tank if i % 5 == 4 else wag).append(qd); z += 15.5
	var wag_mesh := Gfx.glb_mesh("res://models/world/train_wagon.glb", 0)
	var tank_mesh := Gfx.glb_mesh("res://models/world/train_tanker.glb", 0)
	Gfx.multi(root, wag_mesh, null, wag)
	Gfx.multi(root, tank_mesh, null, tank)
	var loco_ang := atan2(U.rail_x(278.0) - U.rail_x(262.0), 16.0) + PI
	_place_glb("res://models/world/train_loco.glb", Vector3(U.rail_x(270), G(U.rail_x(270), 270) + .32, 270), Vector3(0, loco_ang, 0))

	# ---- town panel blocks (K5, K5s, P9, T12) and private houses (2 variants)
	var BT := {K5 = {w = 60.0, h = 15.0, d = 12.0}, K5s = {w = 36.0, h = 15.0, d = 12.0}, P9 = {w = 42.0, h = 27.0, d = 13.0}, T12 = {w = 18.0, h = 36.0, d = 18.0}}
	var blocks := {K5 = [], K5s = [], P9 = [], T12 = []}; var houses_a := []; var houses_b := []; var tr := []; var parked := []; var sl := []; var lamps := []
	var clear := func(x: float, zz: float, r: float) -> bool:
		return absf(x - U.river_x(zz)) > 70 + r and absf(x - (U.river_x(zz) + 82)) > 12 + r and absf(x - U.rail_x(zz)) > 14 + r
	var OCC := []
	var free := func(x: float, zz: float, hw: float, hd: float) -> bool:
		for o in OCC:
			if absf(o[0] - x) < o[2] + hw + 9 and absf(o[1] - zz) < o[3] + hd + 9: return false
		return true
	var XS := [[790.0, A1], [A1, A2], [A2, 1470.0]]; var ZB := [[ZN, -820.0]]
	for i in CS.size() - 1: ZB.append([CS[i], CS[i + 1]])
	for xr in XS:
		for zr in ZB:
			var x0: float = xr[0]; var x1: float = xr[1]; var z0: float = zr[0]; var z1: float = zr[1]
			var pri: bool = x0 == 790 or z1 <= -580 or (x0 == A2 and z0 < -300)
			if pri:
				var x := x0 + 16
				while x < x1 - 12:
					var zz := z0 + 16
					while zz < z1 - 12:
						var hx := x + R(-3, 3); var hz := zz + R(-3, 3)
						if clear.call(hx, hz, 8.0) and rnd() >= .12:
							var ry: float = pick([0.0, PI / 2]) + R(-.08, .08); var s := R(.88, 1.16); var y := G(hx, hz) - .2
							var hc: Color = pick([Color("ffffff"), Color("f6ebd2"), Color("ecdcbe"), Color("f4d8c8"), Color("dde6ec"), Color("ece6d8")])
							var hd := {x = hx, y = y, z = hz, ry = ry, sx = s, sy = s, sz = s, c = hc}
							if rnd() < 0.62:
								houses_a.append(hd)
							else:
								houses_b.append(hd)
							for k in 2:
								var tx := hx + R(-11, 11); var tz := hz + R(-11, 11)
								if absf(tx - hx) > 6 or absf(tz - hz) > 6: tr.append({x = tx, z = tz, s = R(.45, .8)})
						zz += 24
					x += 24
			else:
				var zz := z0 + 22
				while zz < z1 - 16:
					var x := x0 + 18
					while x < x1 - 16:
						var t: String = "T12" if (rnd() < .12 and zz > -500) else ("P9" if rnd() < .35 else ("K5" if rnd() < .5 else "K5s"))
						var bt: Dictionary = BT[t]; var rot := 0.0 if t == "T12" else (PI / 2 if rnd() < .3 else 0.0)
						var lw: float = bt.d if rot else bt.w; var ld: float = bt.w if rot else bt.d
						if x + lw > x1 - 16 or zz + ld > z1 - 14:
							x += 12; continue
						var cx := x + lw / 2; var cz := zz + ld / 2
						if clear.call(cx, cz, lw / 2) and free.call(cx, cz, lw / 2, ld / 2):
							OCC.append([cx, cz, lw / 2, ld / 2])
							var pc: Color = pick([Color("ffffff"), Color("f2efe8"), Color("e8ecee"), Color("f5e6d2"), Color("e6ddd0")])
							blocks[t].append({x = cx, y = G(cx, cz) - .3, z = cz, ry = rot, c = pc})
							for k in 3: tr.append({x = cx + R(-lw / 2, lw / 2), z = cz + ld / 2 + R(5, 10), s = R(.8, 1.3)})
						x += lw + R(14, 26)
					zz += R(38, 52)

	var block_glbs := {
		K5 = "res://models/world/panel_block_k5.glb",
		K5s = "res://models/world/panel_block_k5s.glb",
		P9 = "res://models/world/panel_block_p9.glb",
		T12 = "res://models/world/panel_block_t12.glb",
	}
	var tower_beacons := []
	for k in blocks:
		var Lb: Array = blocks[k]
		if Lb.is_empty(): continue
		var bt: Dictionary = BT[k]
		var bm := Gfx.glb_mesh(block_glbs[k], 0)
		_register_night_windows_mesh(bm, 0.85)
		Gfx.multi(root, bm, null, Lb)
		if k == "T12":
			for q in Lb:
				tower_beacons.append(Vector3(q.x + bt.w * 0.42, q.y + bt.h + 1.2, q.z + bt.d * 0.42))
				tower_beacons.append(Vector3(q.x - bt.w * 0.42, q.y + bt.h + 1.2, q.z - bt.d * 0.42))
	if not tower_beacons.is_empty():
		night_light(Color(1.0, 0.12, 0.08), tower_beacons, 0.22)

	for hspec in [[houses_a, "res://models/world/house_private_a.glb"], [houses_b, "res://models/world/house_private_b.glb"]]:
		var hlist: Array = hspec[0]
		if hlist.is_empty(): continue
		var hm := Gfx.glb_mesh(hspec[1], 0)
		_register_night_windows_mesh(hm, 1.35)
		Gfx.multi(root, hm, null, hlist)

	# Streetlights and parked cars; moving traffic lanes
	for r in ROADS:
		var P: Array = r.P
		if r.p == riv: P = P.filter(func(pp): return absf(pp.y) < 1100)
		var acc := 0.0; var nxt := 0.0; var nextC := R(4, 10)
		for i in range(1, P.size()):
			var pa: Vector2 = P[i - 1]; var pb: Vector2 = P[i]; var d := pb - pa; var Ld := d.length()
			if Ld < 1e-3: continue
			acc += Ld
			var nrm := Vector2(-d.y, d.x) / Ld; var ry := atan2(d.x, d.y)
			if acc > nxt and r.w >= 9:
				nxt = acc + (34.0 if r.m == roadM else 40.0)
				var xz: Vector2 = pb + nrm * (r.w / 2 + 1.2); var y := road_y(xz.x, xz.y)
				var lp := Vector3(xz.x - nrm.x * 1.6, y + 8.6, xz.y - nrm.y * 1.6)
				sl.append({x = xz.x, y = y, z = xz.y, ry = atan2(lp.z - xz.y, -(lp.x - xz.x))}); lamps.append(lp)
			if acc > nextC and r.m == streetM and U.town_e(pb.x, pb.y) < 1.2:
				nextC = acc + R(6, 16)
				for s in [-1, 1]:
					if rnd() < .45:
						var xz: Vector2 = pb + s * nrm * (r.w / 2 + 1.4)
						if clear.call(xz.x, xz.y, 1.0): parked.append({x = xz.x, y = G(xz.x, xz.y) + .05, z = xz.y, ry = ry + R(-.04, .04), c = pick(CARC)})
	var sl_mesh := Gfx.glb_mesh("res://models/world/streetlight.glb")
	Gfx.multi(root, sl_mesh, null, sl)
	night_light(Color(1, .66, .31), lamps, .24)
	park(parked)
	traffic = [ROADS[0].P, ROADS[1].P, ROADS[2].P.filter(func(pp): return absf(pp.y) < 2500), ROADS[3].P]
	_plant()

	# ---- trees: alpha-cutout leaf-card deciduous trees + Norway spruce conifers + vineyards
	var at := 0
	while at < 50000 and tr.size() < 11000:
		at += 1
		var x := R(-2800, 3000); var zz := R(-3200, 3200); var hk := U.hill_k(x, zz); var dr := absf(x - U.river_x(zz)); var ok := false
		if hk > .3 and U.fbm(x * .0035 + 5, zz * .0035, 3) > .45:
			var y := G(x, zz); ok = y < 260 and absf(G(x + 4, zz) - y) < 3.2
		elif dr > 48 and dr < 120 and absf(dr - 82) > 9 and rnd() < .5: ok = true
		if ok and Vector2(x, zz).length() > 440 and clear.call(x, zz, -60.0) and not (x > -1000 and x < -600 and zz > 200 and zz < 700) and not (x > 850 and x < 1470 and zz > 420 and zz < 1000):
			tr.append({x = x, z = zz, s = R(.7, 1.4)})
	var TL := []
	for t in tr:
		if absf(t.x - U.river_x(t.z)) > 44:
			TL.append({x = t.x, y = G(t.x, t.z) - .2, z = t.z, ry = rnd() * 6, sx = t.s, sy = t.s * R(.88, 1.15), sz = t.s, c = Color.from_hsv(R(.18, .27), R(.10, .24), R(.86, 1.08))})
	var dec := [deciduous(1), deciduous(2)]
	var dfar := far_tree(false)
	for v in 2:
		var LL := []
		for i in range(v, TL.size(), 2): LL.append(TL[i])
		multi_lod(dec[v], dfar, LL)

	# Conifer forests on the hills
	var CF := []; at = 0
	while at < 120000 and CF.size() < 12000:
		at += 1
		var r := 430 + pow(rnd(), .9) * 2800; var thh := rnd() * TAU; var x := cos(thh) * r; var zz := sin(thh) * r
		if U.fbm(x * .004, zz * .004, 3) < .47 or U.hill_k(x, zz) < .35: continue
		var y := G(x, zz)
		if y > 230 or absf(G(x + 4, zz) - y) > 2.6: continue
		var s := .75 + rnd() * .85
		CF.append({x = x, y = y - .2, z = zz, ry = rnd() * 6, sx = s * R(.92, 1.08), sy = s * R(.92, 1.20), sz = s * R(.92, 1.08), c = Color.from_hsv(R(.24, .34), R(.08, .22), R(.85, 1.06))})
	var con := [conifer(1), conifer(2)]
	var cfar := far_tree(true)
	for v in 2:
		var LL := []
		for i in range(v, CF.size(), 2): LL.append(CF[i])
		multi_lod(con[v], cfar, LL)

	# Vineyard rows west of the airfield (using vineyard_row.glb)
	var V2 := []
	z = 210.0
	while z < 690:
		var x := -990.0
		while x < -610:
			if rnd() >= .06:
				var y := G(x, z)
				if absf(G(x + 3, z) - y) <= 2:
					V2.append({x = x, y = y, z = z, ry = 0.0, sx = R(.88, 1.08), sy = R(.85, 1.12), sz = 1.0, c = Color.from_hsv(R(.20, .27), R(.10, .22), R(.86, 1.05))})
			x += 5.1
		z += 3.0
	var vmesh := _tree_mesh("res://models/world/vineyard_row.glb", false, true)
	var vmi := Gfx.multi(root, vmesh, null, V2, false)
	if vmi: vmi.visibility_range_end = 1400
	_church(); _powerline()


# ---------------- vegetation ----------------
func foliage_mat(clump := .9, needle := 0.0, sway := 1.0, sway_h := 3.0) -> ShaderMaterial:
	var m := ShaderMaterial.new(); m.shader = load("res://shaders/world/foliage.gdshader")
	var kind := "needle" if needle > 0.5 else "leaf"
	m.set_shader_parameter("albedo_tex", Gfx.load_png_tex("res://textures/world/foliage_" + kind + "_alb.png"))
	m.set_shader_parameter("normal_tex", Gfx.load_png_tex("res://textures/world/foliage_" + kind + "_nrm.png"))
	m.set_shader_parameter("noise_t", noise_tex("a")); m.set_shader_parameter("noise_n", noise_tex("n"))
	m.set_shader_parameter("clump", clump); m.set_shader_parameter("needle", needle); m.set_shader_parameter("sway", sway); m.set_shader_parameter("sway_h", sway_h)
	return m

func _leaf_far_mat(needle: bool) -> ShaderMaterial:
	var k := "leafNF" if needle else "leafDF"
	if not _T.has(k):
		var m := ShaderMaterial.new(); m.shader = load("res://shaders/world/foliage_far.gdshader")
		var kind := "needle" if needle else "leaf"
		m.set_shader_parameter("albedo_tex", Gfx.load_png_tex("res://textures/world/foliage_" + kind + "_alb.png"))
		m.set_shader_parameter("noise_t", noise_tex("a")); m.set_shader_parameter("clump", 2.0); m.set_shader_parameter("needle", 1.0 if needle else 0.0)
		_T[k] = m
	return _T[k]

func _leaf_mat(needle: bool) -> ShaderMaterial:
	var k := "leafN" if needle else "leafD"
	if not _T.has(k): _T[k] = foliage_mat(.9, 1.0 if needle else 0.0, .6 if needle else 1.0, 2.0 if needle else 3.5)
	return _T[k]

func _tree_mesh(path: String, needle: bool, far := false) -> ArrayMesh:
	var am := Gfx.glb_mesh(path, -1).duplicate() as ArrayMesh
	if am.get_surface_count() >= 1:
		var m0 := am.surface_get_material(0)
		if m0 is StandardMaterial3D:
			(m0 as StandardMaterial3D).vertex_color_use_as_albedo = false
	if am.get_surface_count() >= 2:
		am.surface_set_material(1, _leaf_far_mat(needle) if far else _leaf_mat(needle))
	return am

func deciduous(v: int) -> ArrayMesh:
	var p := "res://models/world/tree_deciduous_a.glb" if (v % 2 == 1) else "res://models/world/tree_deciduous_b.glb"
	return _tree_mesh(p, false, false)

func conifer(v: int) -> ArrayMesh:
	var p := "res://models/world/tree_conifer_a.glb" if (v % 2 == 1) else "res://models/world/tree_conifer_b.glb"
	return _tree_mesh(p, true, false)

func far_tree(con: bool) -> ArrayMesh:
	var p := "res://models/world/tree_conifer_far.glb" if con else "res://models/world/tree_deciduous_far.glb"
	return _tree_mesh(p, con, true)

## splits instances into square cells: detailed trees near the camera, simple ones further out
func multi_lod(near: Mesh, far: Mesh, L: Array, cell := 450.0, near_end := 450.0) -> void:
	var C := {}
	for q in L:
		var k := Vector2i(floori(q.x / cell), floori(q.z / cell))
		if not C.has(k): C[k] = []
		C[k].append(q)
	for k in C:
		var a := Gfx.multi(root, near, null, C[k], true)
		a.visibility_range_end = near_end; a.add_to_group("lod_near", true)
		var b := Gfx.multi(root, far, null, C[k], false)
		b.visibility_range_begin = near_end - 10.0; b.visibility_range_end = 7000; b.add_to_group("lod_far", true)

# ---------------- grass ----------------
var excl: Image
const EXN := 2048
func ex_rect(x0: float, z0: float, x1: float, z1: float) -> void:
	if excl == null: return
	var k := EXN / U.TS
	var a := Vector2i(int((minf(x0, x1) + U.TS / 2) * k), int((minf(z0, z1) + U.TS / 2) * k)); var b := Vector2i(ceili((maxf(x0, x1) + U.TS / 2) * k), ceili((maxf(z0, z1) + U.TS / 2) * k))
	excl.fill_rect(Rect2i(a, b - a), Color.BLACK)
func ex_line(P: Array, w: float) -> void:
	for i in P.size() - 1:
		var a: Vector2 = P[i]; var b: Vector2 = P[i + 1]; var n := maxi(1, ceili(a.distance_to(b) / 2.0))
		for k in n + 1:
			var p := a.lerp(b, float(k) / n); ex_rect(p.x - w / 2, p.y - w / 2, p.x + w / 2, p.y + w / 2)

func _grass() -> void:
	var mesh := Gfx.glb_mesh("res://models/world/grass_clump.glb")
	var sp := .68; var RM := 30.0
	var pts := []
	var nn := int(RM / sp)
	for j in range(-nn, nn + 1):
		for i in range(-nn, nn + 1):
			var p := Vector2(i, j) * sp
			if p.length() <= RM: pts.append(p)
	pts.sort_custom(func(a, b): return a.length_squared() < b.length_squared())
	var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.mesh = mesh; mm.instance_count = pts.size()
	for i in pts.size(): mm.set_instance_transform(i, Transform3D(Basis(), Vector3(pts[i].x, 0, pts[i].y)))
	var o := MultiMeshInstance3D.new(); o.name = "Grass"; o.multimesh = mm
	o.custom_aabb = AABB(Vector3(-RM - 2, -50, -RM - 2), Vector3(2 * RM + 4, 700, 2 * RM + 4))
	o.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var m := ShaderMaterial.new(); m.shader = load("res://shaders/world/grass.gdshader")
	m.set_shader_parameter("albedo_tex", Gfx.load_png_tex("res://textures/world/grass_clump.png"))
	var tm: ShaderMaterial = root.get_meta("terrain_mat")
	for k in ["color_map", "mask_map", "height_map"]: m.set_shader_parameter(k, tm.get_shader_parameter(k))
	m.set_shader_parameter("excl_map", ImageTexture.create_from_image(excl)); m.set_shader_parameter("spacing", sp); m.set_shader_parameter("radius", RM)
	o.material_override = m
	o.set_meta("max_r", RM); o.set_meta("counts", [pts.size()])
	root.add_child(o); root.set_meta("grass", o)

func _plant() -> void:
	ex_rect(850, 400, 1470, 1000)
	flat(620, 600, conc_img(), 1160, .18, 700, Vector2(6.5, 6.5), 0, 1.0, Color("7f7b74"), 1.0, .90, conc_nrm(), 0.72)

	# Smelter halls (plant_hall.glb authored at 60 x 20 x 28; split huge halls into bays to avoid texture stretching)
	var hall_m := Gfx.glb_mesh("res://models/world/plant_hall.glb")
	_register_night_windows_mesh(hall_m, 1.2)
	var place_hall := func(x: float, z: float, w: float, h: float, d: float, ry := 0.0):
		Gfx.mi(root, hall_m, null, Vector3(x, 0, z), Vector3(0, ry, 0)).scale = Vector3(w / 60.0, h / 20.0, d / 28.0)
	place_hall.call(1110.0, 560.0, 80.0, 28.0, 34.0)
	place_hall.call(1190.0, 560.0, 80.0, 28.0, 34.0)
	place_hall.call(1100.0, 690.0, 60.0, 20.0, 26.0)
	place_hall.call(1160.0, 690.0, 60.0, 20.0, 26.0)
	place_hall.call(1350.0, 780.0, 90.0, 18.0, 40.0, PI / 2)
	place_hall.call(1120.0, 860.0, 80.0, 14.0, 30.0)
	place_hall.call(1330.0, 480.0, 50.0, 34.0, 24.0)

	# Steel furnace/duct bridges connecting directly between smelter halls, chimney bases, and gas scrubber tanks
	var hr := Gfx.mat(Gfx.hexc(0x4c4844), .68, .55)
	for t in [
		[[1150, 24, 577], [1150, 24, 625], [1135, 20, 677], 1.3],
		[[1195, 22, 560], [1222, 16, 580], [1238, 10, 600], 1.1],
		[[1210, 22, 548], [1228, 16, 535], [1238, 10, 520], 1.1],
		[[1110, 14, 703], [1040, 12, 770], [955, 10, 888], 0.7],
	]:
		var pts := PackedVector3Array([Vector3(t[0][0], t[0][1], t[0][2]), Vector3(t[1][0], t[1][1], t[1][2]), Vector3(t[2][0], t[2][1], t[2][2])])
		Gfx.mi(root, Gfx.tube(pts, t[3], 12, false, 24), hr)
		var mid_p := Vector3(t[1][0], t[1][1], t[1][2])
		Gfx.mi(root, Gfx.box(0.6, mid_p.y, 0.6), hr, Vector3(mid_p.x, mid_p.y * 0.5, mid_p.z), Vector3.ZERO, false)

	# Red/white striped tapered chimneys preserving exact smoke_src top coordinates
	var chim_m := Gfx.glb_mesh("res://models/world/plant_chimney.glb")
	for s in [[1240, 520, 118, 4.2], [1240, 600, 100, 3.6], [1060, 515, 82, 3]]:
		var x: float = s[0]; var z: float = s[1]; var h: float = s[2]; var r: float = s[3]
		var ch := Gfx.mi(root, chim_m, null, Vector3(x, 0, z))
		ch.scale = Vector3(r / 4.0, h / 100.0, r / 4.0)
		night_light(Color(1, .13, .06), [Vector3(x + r * .8, h - 1, z), Vector3(x - r * .8, h - 1, z), Vector3(x, h * .55 + .6, z + r)], .45)
		smoke_src.append(Vector3(x, h, z))

	# Domed cylindrical gas scrubber tanks
	var gas_m := Gfx.glb_mesh("res://models/world/plant_gastank.glb")
	for gq in [[920, 860, 11, 14], [950, 890, 9, 12], [915, 925, 9, 12], [948, 950, 7, 10]]:
		var gm := Gfx.mi(root, gas_m, null, Vector3(gq[0], 0, gq[1]))
		gm.scale = Vector3(gq[2] / 9.0, gq[3] / 13.5, gq[2] / 9.0)

	# Textured ore & slag stockpiles
	var grav_img := Gfx.load_png_img("res://textures/world/terrain_gravel_alb.png")
	var grav_nrm := Gfx.load_png_tex("res://textures/world/terrain_gravel_nrm.png")
	for hp in [[1400, 905, 24, 12, "3a3634"], [1425, 950, 18, 9, "5e3a2a"], [1380, 960, 14, 7, "2d2b2a"], [890, 960, 16, 8, "6b6a66"]]:
		var pm := Gfx.textured(grav_img, 0.96, 0.0, Color(hp[4])) if grav_img != null else Gfx.mat(Color(hp[4]), 1)
		if grav_nrm != null:
			pm.normal_enabled = true; pm.normal_texture = grav_nrm
		pm.uv1_scale = Vector3(4, 4, 1)
		Gfx.mi(root, Gfx.cone(hp[2], hp[3], 24), pm, Vector3(hp[0], hp[3] / 2.0, hp[1]))

	# Elevated inclined ore conveyor truss galleries connecting slag/ore piles cleanly into smelter hall sides
	var conv_m := Gfx.glb_mesh("res://models/world/plant_conveyor.glb")
	for ab in [[Vector3(1400, 6, 905), Vector3(1355, 16, 815)], [Vector3(1425, 5, 950), Vector3(1350, 15, 820)]]:
		var A: Vector3 = ab[0]; var Bv: Vector3 = ab[1]
		var cm := Gfx.mi(root, conv_m, null, (A + Bv) / 2)
		cm.look_at_from_position(cm.position, Bv)
		cm.scale = Vector3(1.0, 1.0, A.distance_to(Bv) / 40.0)
		var t := .15
		while t < 1:
			var pp := A.lerp(Bv, t); Gfx.mi(root, Gfx.box(.5, pp.y, .5), hr, Vector3(pp.x, pp.y / 2, pp.z), Vector3.ZERO, false); t += .17

	night_light(Color(1, .85, .63), [Vector3(1150, 29, 541), Vector3(1150, 29, 579), Vector3(1080, 29, 541), Vector3(1220, 29, 541), Vector3(1130, 21, 676), Vector3(1350, 19, 758), Vector3(1330, 35, 467)], .5)

func _church() -> void:
	var best := Vector3(0, -1e9, 0)
	for i in 400:
		var x := R(-1400, -650); var z := R(-1100, -450); var y := G(x, z)
		if y > best.y: best = Vector3(x, y, z)
	_place_glb("res://models/world/church.glb", best - Vector3(0, 1.0, 0), Vector3(0, 0.3, 0))
	var cyp_m := _tree_mesh("res://models/world/tree_cypress.glb", true, false)
	var cyp_list := []
	for i in 14:
		var a := i / 14.0 * TAU; var x := best.x + cos(a) * 30; var z := best.z + sin(a) * 30
		cyp_list.append({x = x, y = G(x, z) - .3, z = z, ry = a, sx = R(.9, 1.15), sy = R(.9, 1.15), sz = R(.9, 1.15), c = Color.from_hsv(R(.26, .34), R(.08, .18), R(.85, 1.02))})
	Gfx.multi(root, cyp_m, null, cyp_list)

func _powerline() -> void:
	var A := Vector2(1160, 990); var B := Vector2(-1900, 2350); var N := 15; var pg := []
	for i in N + 1:
		var p := A.lerp(B, float(i) / N)
		if absf(p.x - U.river_x(p.y)) < 70: continue
		pg.append({x = p.x, y = G(p.x, p.y) - 0.3, z = p.y, ry = atan2(B.x - A.x, B.y - A.y) + PI / 2})
	var pylon_m := Gfx.glb_mesh("res://models/world/pylon.glb")
	Gfx.multi(root, pylon_m, null, pg)
	var im := ImmediateMesh.new(); im.surface_begin(Mesh.PRIMITIVE_LINES)
	for i in range(1, pg.size()):
		var a: Dictionary = pg[i - 1]; var b: Dictionary = pg[i]; var ux := cos(a.ry); var uz := -sin(a.ry)
		for oh in [[-6.6, 26], [6.6, 26], [0, 31]]:
			for k in 20:
				var P := func(t: float) -> Vector3:
					return Vector3(a.x + (b.x - a.x) * t + ux * oh[0], a.y + (b.y - a.y) * t + oh[1] - 1.1 - 8 * sin(PI * t), a.z + (b.z - a.z) * t + uz * oh[0])
				im.surface_add_vertex(P.call(k / 20.0)); im.surface_add_vertex(P.call((k + 1) / 20.0))
	im.surface_end()
	var am := ArrayMesh.new(); am.add_surface_from_arrays(Mesh.PRIMITIVE_LINES, im.surface_get_arrays(0))
	Gfx.mi(root, am, Gfx.unshaded(Color(.13, .13, .13), 0), Vector3.ZERO, Vector3.ZERO, false)
