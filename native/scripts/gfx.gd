class_name Gfx
## Small mesh / material / texture helpers shared by the world and helicopter builders.

static func mat(c: Color, rough := .8, metal := 0.0) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = c; m.roughness = rough; m.metallic = metal
	return m

static func hexc(h: int) -> Color:
	return Color8((h >> 16) & 255, (h >> 8) & 255, h & 255)

static func unshaded(c: Color, energy := 1.0) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.albedo_color = c
	m.emission_enabled = true; m.emission = c; m.emission_energy_multiplier = energy
	return m

static func mi(parent: Node, mesh: Mesh, m: Material, pos := Vector3.ZERO, rot := Vector3.ZERO, shadow := true) -> MeshInstance3D:
	var o := MeshInstance3D.new(); o.mesh = mesh
	if m: o.material_override = m
	o.position = pos; o.rotation = rot
	o.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if shadow else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(o)
	return o

static func box(w: float, h: float, d: float) -> BoxMesh:
	var b := BoxMesh.new(); b.size = Vector3(w, h, d); return b

static func cyl(rt: float, rb: float, h: float, seg := 16, open := false) -> CylinderMesh:
	var c := CylinderMesh.new(); c.top_radius = rt; c.bottom_radius = rb; c.height = h; c.radial_segments = seg; c.rings = 1
	if open: c.cap_top = false; c.cap_bottom = false
	return c

static func sphere(r: float, seg := 16, rings := 8, hemi := false) -> SphereMesh:
	var s := SphereMesh.new(); s.radius = r; s.height = r * 2; s.radial_segments = seg; s.rings = rings; s.is_hemisphere = hemi
	return s

static func cone(r: float, h: float, seg := 12) -> CylinderMesh:
	return cyl(0.0, r, h, seg)

static func torus(r: float, tube: float, seg := 32, rings := 8) -> TorusMesh:
	var t := TorusMesh.new(); t.inner_radius = r - tube; t.outer_radius = r + tube; t.rings = seg; t.ring_segments = rings
	return t

static func capsule(r: float, len: float) -> CapsuleMesh:
	var c := CapsuleMesh.new(); c.radius = r; c.height = len + 2 * r; return c

## box with UVs in world units (tu × tv metres per tile), base at y = 0. surface 0 = walls, surface 1 = top/bottom
static func ubox(w: float, h: float, d: float, tu: float, tv: float) -> ArrayMesh:
	var am := ArrayMesh.new()
	var walls := SurfaceTool.new(); walls.begin(Mesh.PRIMITIVE_TRIANGLES)
	var caps := SurfaceTool.new(); caps.begin(Mesh.PRIMITIVE_TRIANGLES)
	var hw := w / 2; var hd := d / 2
	# faces: normal, origin corner, u axis, v axis, size u, size v
	var F := [[Vector3(1, 0, 0), Vector3(hw, 0, hd), Vector3(0, 0, -1), d], [Vector3(-1, 0, 0), Vector3(-hw, 0, -hd), Vector3(0, 0, 1), d],
		[Vector3(0, 0, 1), Vector3(-hw, 0, hd), Vector3(1, 0, 0), w], [Vector3(0, 0, -1), Vector3(hw, 0, -hd), Vector3(-1, 0, 0), w]]
	for f in F:
		var n: Vector3 = f[0]; var o: Vector3 = f[1]; var ua: Vector3 = f[2]; var L: float = f[3]
		var P := [o, o + ua * L, o + ua * L + Vector3(0, h, 0), o + Vector3(0, h, 0)]
		var UV := [Vector2(0, h / tv), Vector2(L / tu, h / tv), Vector2(L / tu, 0), Vector2(0, 0)]
		for k in [0, 2, 1, 0, 3, 2]:
			walls.set_normal(n); walls.set_uv(UV[k]); walls.add_vertex(P[k])
	for s in [1, -1]:
		var y := h if s > 0 else 0.0
		var P := [Vector3(-hw, y, -hd), Vector3(hw, y, -hd), Vector3(hw, y, hd), Vector3(-hw, y, hd)]
		var idx := [0, 1, 2, 0, 2, 3] if s > 0 else [0, 2, 1, 0, 3, 2]
		for k in idx:
			caps.set_normal(Vector3(0, s, 0)); caps.set_uv(Vector2(P[k].x / 6.0, P[k].z / 6.0)); caps.add_vertex(P[k])
	walls.generate_tangents(); caps.generate_tangents()
	walls.commit(am); caps.commit(am)
	return am

## building with raised rooftop parapet rim & recessed roof deck: surface 0 = walls, surface 1 = roof/parapet
static func ubox_building(w: float, h: float, d: float, tu: float, tv: float, parapet := 0.55) -> ArrayMesh:
	var am := ubox(w, h, d, tu, tv)
	if parapet <= 0.05: return am
	var pt := 0.36
	var rim := merge([
		[box(w + 0.08, parapet, pt), xf(Vector3(0, h + parapet * 0.5 - 0.05, d * 0.5 - pt * 0.5))],
		[box(w + 0.08, parapet, pt), xf(Vector3(0, h + parapet * 0.5 - 0.05, -d * 0.5 + pt * 0.5))],
		[box(pt, parapet, d - pt * 2.0 + 0.08), xf(Vector3(w * 0.5 - pt * 0.5, h + parapet * 0.5 - 0.05, 0))],
		[box(pt, parapet, d - pt * 2.0 + 0.08), xf(Vector3(-w * 0.5 + pt * 0.5, h + parapet * 0.5 - 0.05, 0))]
	])
	# append parapet into surface 1 (roof/trim)
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	st.append_from(am, 1, Transform3D())
	st.append_from(rim, 0, Transform3D())
	st.generate_tangents()
	var out := ArrayMesh.new()
	out.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, am.surface_get_arrays(0))
	st.commit(out)
	return out

## half-cylinder arch roof along X axis (span = 2*r along Z, length = len along X), base at y = 0
static func arch_roof(r: float, length: float, seg := 24) -> ArrayMesh:
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var hl := length * 0.5
	for i in seg:
		var a0 := float(i) / seg * PI; var a1 := float(i + 1) / seg * PI
		var c0 := cos(a0); var s0 := sin(a0); var c1 := cos(a1); var s1 := sin(a1)
		var p00 := Vector3(-hl, s0 * r, c0 * r); var p10 := Vector3(hl, s0 * r, c0 * r)
		var p11 := Vector3(hl, s1 * r, c1 * r); var p01 := Vector3(-hl, s1 * r, c1 * r)
		var n0 := Vector3(0, s0, c0); var n1 := Vector3(0, s1, c1)
		var u0 := float(i) / seg; var u1 := float(i + 1) / seg
		for v in [[p00, n0, Vector2(0, u0)], [p01, n1, Vector2(0, u1)], [p11, n1, Vector2(1, u1)],
				  [p00, n0, Vector2(0, u0)], [p11, n1, Vector2(1, u1)], [p10, n0, Vector2(1, u0)]]:
			st.set_normal(v[1]); st.set_uv(v[2]); st.add_vertex(v[0])
		# front and back semicircular gable end caps
		for sx in [-1.0, 1.0]:
			var cen := Vector3(sx * hl, 0, 0)
			var qa := Vector3(sx * hl, s0 * r, c0 * r); var qb := Vector3(sx * hl, s1 * r, c1 * r)
			var en := Vector3(sx, 0, 0)
			var tri := [cen, qa, qb] if sx > 0 else [cen, qb, qa]
			for vv in tri:
				st.set_normal(en); st.set_uv(Vector2(vv.z / r, vv.y / r)); st.add_vertex(vv)
	st.generate_tangents()
	return st.commit()

## horizontal plane (y up) of w × d centred at origin with uv repeat
static func plane(w: float, d: float, rep := Vector2.ONE) -> ArrayMesh:
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var P := [Vector3(-w / 2, 0, -d / 2), Vector3(w / 2, 0, -d / 2), Vector3(w / 2, 0, d / 2), Vector3(-w / 2, 0, d / 2)]
	var UV := [Vector2(0, 0), Vector2(rep.x, 0), Vector2(rep.x, rep.y), Vector2(0, rep.y)]
	for k in [0, 1, 2, 0, 2, 3]:
		st.set_normal(Vector3.UP); st.set_uv(UV[k]); st.add_vertex(P[k])
	st.generate_tangents()
	return st.commit()

## seamless grey noise image (C++ side, fast)
static func noise_img(sz: int, freq: float, seed_ := 1, oct := 5, lo := 0.0, hi := 1.0) -> Image:
	var n := FastNoiseLite.new(); n.seed = seed_; n.frequency = freq; n.fractal_octaves = oct
	n.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	var img := n.get_seamless_image(sz, sz, false, false, 0.1, true)
	img.convert(Image.FORMAT_RGBA8)
	if lo != 0.0 or hi != 1.0:
		img.adjust_bcs(1.0, hi - lo, 1.0)
	return img

static func tex(img: Image, mip := true) -> ImageTexture:
	if mip and not img.has_mipmaps(): img.generate_mipmaps()
	return ImageTexture.create_from_image(img)

static func nmap(img: Image, strength := 4.0) -> ImageTexture:
	var b := img.duplicate() as Image
	if b.has_mipmaps(): b.clear_mipmaps()
	b.convert(Image.FORMAT_RGBA8)
	b.bump_map_to_normal_map(strength)
	b.generate_mipmaps()
	return ImageTexture.create_from_image(b)

static func textured(img: Image, rough := .85, nstr := 0.0, tint := Color.WHITE) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_texture = tex(img); m.albedo_color = tint; m.roughness = rough
	m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	if nstr > 0:
		m.normal_enabled = true; m.normal_texture = nmap(img, nstr)
	return m

## a MultiMesh of `mesh` placed at L = [{x,y,z,ry,sx,sy,sz,c}]
static func multi(parent: Node, mesh: Mesh, m: Material, L: Array, shadow := true) -> MultiMeshInstance3D:
	if L.is_empty(): return null
	var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D
	var has_c: bool = L[0].has("c")
	mm.use_colors = has_c; mm.mesh = mesh; mm.instance_count = L.size()
	for i in L.size():
		var q: Dictionary = L[i]
		var b := Basis(Vector3.UP, q.get("ry", 0.0)).scaled(Vector3(q.get("sx", 1.0), q.get("sy", 1.0), q.get("sz", 1.0)))
		mm.set_instance_transform(i, Transform3D(b, Vector3(q.x, q.y, q.z)))
		if has_c: mm.set_instance_color(i, q.c)
	var o := MultiMeshInstance3D.new(); o.multimesh = mm
	if m:
		if has_c and m is StandardMaterial3D: (m as StandardMaterial3D).vertex_color_use_as_albedo = true
		o.material_override = m
	o.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if shadow else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(o)
	return o

## merge primitive/array meshes (each with its own transform) into one clean non-indexed ArrayMesh surface
static func merge(parts: Array) -> ArrayMesh:
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for p in parts:
		var mesh: Mesh = p[0]; var xf: Transform3D = p[1]
		for s in mesh.get_surface_count():
			var tmp := SurfaceTool.new()
			tmp.create_from(mesh, s)
			tmp.deindex()
			var arr := tmp.commit_to_arrays()
			var V: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]
			var UV = arr[Mesh.ARRAY_TEX_UV]
			var has_uv: bool = UV != null and UV.size() == V.size()
			for i in V.size():
				if has_uv: st.set_uv(UV[i])
				else: st.set_uv(Vector2.ZERO)
				st.add_vertex(xf * V[i])
	st.generate_normals()
	return st.commit()

static func xf(pos: Vector3, rot := Vector3.ZERO, scl := Vector3.ONE) -> Transform3D:
	return Transform3D(Basis.from_euler(rot).scaled(scl), pos)

## tube along a Catmull-Rom curve through pts
static func tube(pts: PackedVector3Array, r: float, seg := 8, closed := false, n := 0) -> ArrayMesh:
	var c := Curve3D.new()
	var N := pts.size()
	for i in N: c.add_point(pts[i])
	if closed: c.add_point(pts[0])
	# catmull-rom handles
	var M := c.point_count
	for i in M:
		var a := c.get_point_position(maxi(i - 1, 0) if not closed else (i - 1 + M - 1) % (M - 1))
		var b := c.get_point_position(mini(i + 1, M - 1) if not closed else (i + 1) % (M - 1))
		var tng := (b - a) / 6.0
		c.set_point_in(i, -tng); c.set_point_out(i, tng)
	var L := c.get_baked_length()
	var steps := n if n > 0 else maxi(4, int(L / maxf(r * 2, .05)))
	steps = mini(steps, 400)
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var prev := Vector3.UP
	var rings: Array = []
	for i in steps + 1:
		var t := L * i / steps
		var p := c.sample_baked(t, true)
		var p2 := c.sample_baked(minf(L, t + L * .002), true); var p0 := c.sample_baked(maxf(0, t - L * .002), true)
		var tg := (p2 - p0).normalized()
		if tg == Vector3.ZERO: tg = Vector3.FORWARD
		var nn := prev - tg * prev.dot(tg)
		if nn.length() < 1e-3:
			nn = Vector3.RIGHT - tg * Vector3.RIGHT.dot(tg)
		nn = nn.normalized(); prev = nn
		var bn := tg.cross(nn)
		var ring := []
		for k in seg + 1:
			var a := TAU * k / seg
			var d := nn * cos(a) + bn * sin(a)
			ring.append([p + d * r, d])
		rings.append(ring)
	for i in steps:
		for k in seg:
			var A = rings[i][k]; var B = rings[i + 1][k]; var Cc = rings[i + 1][k + 1]; var D = rings[i][k + 1]
			for vv in [A, B, Cc, A, Cc, D]:
				st.set_normal(vv[1]); st.add_vertex(vv[0])
	return st.commit()

static func line_tube(a: Vector3, b: Vector3, r: float, seg := 8) -> ArrayMesh:
	var c := cyl(r, r, a.distance_to(b), seg)
	var mid := (a + b) / 2; var dir := (b - a).normalized()
	var basis := Basis()
	if absf(dir.dot(Vector3.UP)) < .999:
		var ax := Vector3.UP.cross(dir).normalized(); basis = Basis(ax, Vector3.UP.angle_to(dir))
	elif dir.y < 0:
		basis = Basis(Vector3.RIGHT, PI)
	return merge([[c, Transform3D(basis, mid)]])

## extruded 2D outline: pts are [z, y] pairs, thickness d along x (centred), guaranteed outward winding
static func extrude(pts: Array, d: float, x0 := 0.0) -> ArrayMesh:
	var poly := PackedVector2Array()
	for p in pts: poly.append(Vector2(p[0], p[1]))
	var area2 := 0.0
	for i in poly.size():
		var a := poly[i]; var b := poly[(i + 1) % poly.size()]
		area2 += a.x * b.y - b.x * a.y
	if area2 < 0.0:
		poly.reverse()   # enforce CCW in 2D (z, y)
	var tri := Geometry2D.triangulate_polygon(poly)
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for s in [-1.0, 1.0]:
		for k in range(0, tri.size(), 3):
			# 3D mapping (x0 + s*d/2, y2d, z2d): test normal via (c-a).cross(b-a) aligns with (s, 0, 0)
			var p0 := Vector3(x0 + s * d * 0.5, poly[tri[k]].y, poly[tri[k]].x)
			var p1 := Vector3(x0 + s * d * 0.5, poly[tri[k + 1]].y, poly[tri[k + 1]].x)
			var p2 := Vector3(x0 + s * d * 0.5, poly[tri[k + 2]].y, poly[tri[k + 2]].x)
			var wn := (p2 - p0).cross(p1 - p0)
			var order := [tri[k], tri[k + 1], tri[k + 2]] if wn.x * s > 0.0 else [tri[k], tri[k + 2], tri[k + 1]]
			for ii in order:
				st.set_uv(poly[ii] / 2.0); st.add_vertex(Vector3(x0 + s * d * 0.5, poly[ii].y, poly[ii].x))
	for i in poly.size():
		var a := poly[i]; var b := poly[(i + 1) % poly.size()]
		var q: Array[Vector3] = [Vector3(x0 - d * 0.5, a.y, a.x), Vector3(x0 + d * 0.5, a.y, a.x), Vector3(x0 + d * 0.5, b.y, b.x), Vector3(x0 - d * 0.5, b.y, b.x)]
		# outward 2D normal for CCW edge a->b is (b.y - a.y, -(b.x - a.x)) in (z, y), i.e., 3D (0, -(b.x - a.x), b.y - a.y)
		var out3 := Vector3(0.0, -(b.x - a.x), b.y - a.y)
		var wn: Vector3 = (q[2] - q[0]).cross(q[1] - q[0])
		var ids := [0, 1, 2, 0, 2, 3] if wn.dot(out3) > 0.0 else [0, 2, 1, 0, 3, 2]
		for ii in ids:
			st.set_uv(Vector2(q[ii].x, q[ii].z)); st.add_vertex(q[ii])
	st.generate_normals()
	return st.commit()

## Fallback procedural passenger car (only if car_sedan.glb is absent)
static func _procedural_car_meshes_fallback() -> Array:
	# Lower sculpted body + wheel arch cutouts + tapered greenhouse roof + A/B/C pillars + side mirrors
	var lower_prof := [
		[-2.24, 0.30], [-2.28, 0.58], [-2.16, 0.94], [-1.52, 1.00], [0.96, 1.00],
		[1.92, 0.88], [2.26, 0.66], [2.22, 0.30], [1.72, 0.28], [1.62, 0.52],
		[1.38, 0.62], [1.14, 0.52], [1.04, 0.28], [-1.04, 0.28], [-1.14, 0.52],
		[-1.38, 0.62], [-1.62, 0.52], [-1.72, 0.28]
	]
	var roof_prof := [[-1.36, 1.02], [-1.04, 1.44], [0.28, 1.46], [0.84, 1.02]]
	var body_parts := [
		[extrude(lower_prof, 1.76), Transform3D()],
		[extrude(roof_prof, 1.44), Transform3D()],
		# hood power-bulge & side mirrors
		[box(1.36, 0.08, 1.12), xf(Vector3(0, 0.97, 1.42), Vector3(0.08, 0, 0))],
		[box(0.18, 0.09, 0.12), xf(Vector3(0.92, 1.05, 0.45))],
		[box(0.18, 0.09, 0.12), xf(Vector3(-0.92, 1.05, 0.45))]
	]
	var body := merge(body_parts)
	# Tinted cabin glass slightly wider/longer than roof shell so windows read cleanly around pillars
	var glass_prof := [[-1.44, 0.99], [-1.08, 1.39], [0.30, 1.41], [0.90, 0.99]]
	var glass := merge([
		[extrude(glass_prof, 1.52), Transform3D()],
		# subtle windshield/rear-glass overhang
		[box(1.38, 0.03, 0.72), xf(Vector3(0, 1.21, 0.60), Vector3(0.56, 0, 0))],
		[box(1.36, 0.03, 0.58), xf(Vector3(0, 1.21, -1.25), Vector3(-0.78, 0, 0))]
	])
	var trim := []
	for z in [-1.38, 1.38]:
		for x in [-0.82, 0.82]:
			trim.append([cyl(0.32, 0.32, 0.23, 14), xf(Vector3(x, 0.32, z), Vector3(0, 0, PI / 2))])
	# front/rear bumpers, lower rocker sills, front grille
	trim.append([box(1.80, 0.17, 0.14), xf(Vector3(0, 0.39, 2.24))])
	trim.append([box(1.80, 0.18, 0.14), xf(Vector3(0, 0.40, -2.24))])
	trim.append([box(1.78, 0.09, 2.15), xf(Vector3(0, 0.28, 0.0))])
	trim.append([box(0.92, 0.16, 0.06), xf(Vector3(0, 0.66, 2.25))])
	# alloy rims + chrome hubcaps
	var rims := []
	for z in [-1.38, 1.38]:
		for x in [-0.82, 0.82]:
			rims.append([cyl(0.19, 0.19, 0.25, 12), xf(Vector3(x, 0.32, z), Vector3(0, 0, PI / 2))])
	# headlights & taillights
	var lights_f := merge([
		[box(0.34, 0.11, 0.05), xf(Vector3(-0.63, 0.72, 2.24))],
		[box(0.34, 0.11, 0.05), xf(Vector3(0.63, 0.72, 2.24))]
	])
	var lights_r := merge([
		[box(0.38, 0.11, 0.05), xf(Vector3(-0.62, 0.78, -2.24))],
		[box(0.38, 0.11, 0.05), xf(Vector3(0.62, 0.78, -2.24))]
	])
	return [body, glass, merge(trim), merge(rims), lights_f, lights_r]

# ---------------- GLB & PNG runtime loaders (world overhaul) ----------------
static var _png_img_cache := {}
static var _png_tex_cache := {}
static var _glb_named_cache := {}
static var _glb_mesh_cache := {}

static func load_png_img(path: String) -> Image:
	if _png_img_cache.has(path):
		return _png_img_cache[path]
	var bytes := FileAccess.get_file_as_bytes(path)
	if not bytes.is_empty():
		var img := Image.new()
		var err := img.load_png_from_buffer(bytes)
		if err == OK:
			if img.get_format() != Image.FORMAT_RGBA8:
				img.convert(Image.FORMAT_RGBA8)
			_png_img_cache[path] = img
			return img
		push_error("Gfx.load_png_img: failed to decode " + path + " (err=" + str(err) + ")")
		return null
	if ResourceLoader.exists(path):
		var res = ResourceLoader.load(path)
		if res is Texture2D:
			var img := (res as Texture2D).get_image()
			if img != null:
				img = img.duplicate() as Image
				if img.is_compressed():
					img.decompress()
				if img.get_format() != Image.FORMAT_RGBA8:
					img.convert(Image.FORMAT_RGBA8)
				_png_img_cache[path] = img
				return img
	push_error("Gfx.load_png_img: missing file " + path)
	return null

static func load_png_tex(path: String, mip := true) -> Texture2D:
	var k := path + ("|m" if mip else "|0")
	if _png_tex_cache.has(k):
		return _png_tex_cache[k]
	var bytes := FileAccess.get_file_as_bytes(path)
	if not bytes.is_empty():
		var img := Image.new()
		var err := img.load_png_from_buffer(bytes)
		if err == OK:
			if img.get_format() != Image.FORMAT_RGBA8:
				img.convert(Image.FORMAT_RGBA8)
			if mip and not img.has_mipmaps():
				img.generate_mipmaps()
			var t := ImageTexture.create_from_image(img)
			_png_tex_cache[k] = t
			return t
	if ResourceLoader.exists(path):
		var res = ResourceLoader.load(path)
		if res is Texture2D:
			_png_tex_cache[k] = res
			return res as Texture2D
	push_error("Gfx.load_png_tex: missing texture " + path)
	return null

static func load_glb_scene(path: String) -> Node3D:
	var bytes := FileAccess.get_file_as_bytes(path)
	if not bytes.is_empty():
		var gltf := GLTFDocument.new()
		var state := GLTFState.new()
		var err := gltf.append_from_buffer(bytes, "", state)
		if err == OK:
			var gen := gltf.generate_scene(state)
			if gen is Node3D:
				return gen as Node3D
			if gen:
				gen.free()
		push_error("Gfx.load_glb_scene: GLTF parse error " + str(err) + " for " + path)
		return null
	if ResourceLoader.exists(path):
		var packed = ResourceLoader.load(path)
		if packed is PackedScene:
			var inst = (packed as PackedScene).instantiate()
			if inst is Node3D:
				return inst as Node3D
			if inst:
				inst.free()
	push_error("Gfx.load_glb_scene: missing file " + path)
	return null

static func _collect_glb_meshes(n: Node, parent_xf: Transform3D, out: Array) -> void:
	var cur_xf := parent_xf * (n as Node3D).transform if n is Node3D else parent_xf
	if n is MeshInstance3D:
		var mi_n := n as MeshInstance3D
		if mi_n.mesh != null:
			out.append({name = mi_n.name, mesh = mi_n.mesh, xf = cur_xf})
	for c in n.get_children():
		_collect_glb_meshes(c, cur_xf, out)

static func _transform_surface_arrays(mesh: Mesh, surf_idx: int, xform: Transform3D) -> Array:
	var arr := mesh.surface_get_arrays(surf_idx)
	if xform == Transform3D.IDENTITY:
		return arr
	var V: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]
	var out_V := PackedVector3Array()
	out_V.resize(V.size())
	for i in V.size():
		out_V[i] = xform * V[i]
	arr[Mesh.ARRAY_VERTEX] = out_V
	var nrm_b := xform.basis.inverse().transposed()
	if arr[Mesh.ARRAY_NORMAL] != null:
		var N: PackedVector3Array = arr[Mesh.ARRAY_NORMAL]
		var out_N := PackedVector3Array()
		out_N.resize(N.size())
		for i in N.size():
			out_N[i] = (nrm_b * N[i]).normalized()
		arr[Mesh.ARRAY_NORMAL] = out_N
	if arr[Mesh.ARRAY_TANGENT] != null:
		var T: PackedFloat32Array = arr[Mesh.ARRAY_TANGENT]
		var out_T := PackedFloat32Array()
		out_T.resize(T.size())
		var tb := xform.basis.orthonormalized()
		for i in range(0, T.size(), 4):
			var tv := (tb * Vector3(T[i], T[i + 1], T[i + 2])).normalized()
			out_T[i] = tv.x; out_T[i + 1] = tv.y; out_T[i + 2] = tv.z; out_T[i + 3] = T[i + 3]
		arr[Mesh.ARRAY_TANGENT] = out_T
	return arr

static func glb_mesh(path: String, tint_surface := -1) -> ArrayMesh:
	var key := path + "|t" + str(tint_surface)
	if _glb_mesh_cache.has(key):
		return _glb_mesh_cache[key]
	var scene := load_glb_scene(path)
	if scene == null:
		return ArrayMesh.new()
	var items := []
	_collect_glb_meshes(scene, Transform3D.IDENTITY, items)
	var am := ArrayMesh.new()
	var out_s := 0
	for item in items:
		var src_mesh: Mesh = item.mesh
		var xf_m: Transform3D = item.xf
		for s in src_mesh.get_surface_count():
			var arr := _transform_surface_arrays(src_mesh, s, xf_m)
			am.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
			var m: Material = src_mesh.surface_get_material(s)
			if m != null:
				var m_dup := m.duplicate()
				if m_dup is StandardMaterial3D:
					var std := m_dup as StandardMaterial3D
					std.vertex_color_use_as_albedo = (out_s == tint_surface)
				am.surface_set_material(out_s, m_dup)
			out_s += 1
	scene.free()
	_glb_mesh_cache[key] = am
	return am

static func glb_named_meshes(path: String) -> Dictionary:
	if _glb_named_cache.has(path):
		return _glb_named_cache[path]
	var scene := load_glb_scene(path)
	var out := {}
	if scene == null:
		return out
	var items := []
	_collect_glb_meshes(scene, Transform3D.IDENTITY, items)
	for item in items:
		var src_mesh: Mesh = item.mesh
		var xf_m: Transform3D = item.xf
		var am := ArrayMesh.new()
		for s in src_mesh.get_surface_count():
			var arr := _transform_surface_arrays(src_mesh, s, xf_m)
			am.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
			var m: Material = src_mesh.surface_get_material(s)
			if m != null:
				var m_dup := m.duplicate()
				if m_dup is StandardMaterial3D:
					(m_dup as StandardMaterial3D).vertex_color_use_as_albedo = false
				am.surface_set_material(s, m_dup)
		out[str(item.name)] = am
	scene.free()
	_glb_named_cache[path] = out
	return out

static var _car_meshes_cache: Array = []

## Passenger sedan loaded from res://models/world/car_sedan.glb: [Body, Glass, Trim, Rim, Headlight, Taillight]
static func car_meshes() -> Array:
	if not _car_meshes_cache.is_empty():
		return _car_meshes_cache
	var parts := glb_named_meshes("res://models/world/car_sedan.glb")
	var pick_part := func(target: String) -> ArrayMesh:
		if parts.has(target):
			return parts[target]
		for k in parts:
			if str(k).begins_with(target):
				return parts[k]
		return null
	var body := pick_part.call("Body") as ArrayMesh
	var glass := pick_part.call("Glass") as ArrayMesh
	var trim := pick_part.call("Trim") as ArrayMesh
	var rim := pick_part.call("Rim") as ArrayMesh
	var hl := pick_part.call("Headlight") as ArrayMesh
	var tl := pick_part.call("Taillight") as ArrayMesh
	if body != null and glass != null and trim != null and rim != null and hl != null and tl != null:
		if body.get_surface_count() > 0:
			var bm := body.surface_get_material(0)
			if bm is StandardMaterial3D:
				(bm as StandardMaterial3D).vertex_color_use_as_albedo = true
		_car_meshes_cache = [body, glass, trim, rim, hl, tl]
		return _car_meshes_cache
	push_warning("Gfx.car_meshes: car_sedan.glb missing expected surfaces, falling back to procedural")
	_car_meshes_cache = _procedural_car_meshes_fallback()
	return _car_meshes_cache
