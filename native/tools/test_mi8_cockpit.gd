extends SceneTree
## Black-box acceptance, render-budget, 7a93b5f preservation, geometric sightline,
## dirty SubViewport, ray-picking, crimson night lighting & visual-capture suite
## for the Mil Mi-8MTV-5 Hip overhaul (SPEC.md §5.4 & §7).
##
## Headless check (from native/):
##   Godot_v4.4.1-stable_win64.exe --headless -s tools/test_mi8_cockpit.gd
##
## Forward+ GPU screenshot capture (non-headless, from native/):
##   Godot_v4.4.1-stable_win64.exe --path . -s tools/test_mi8_cockpit.gd -- --shot-dir="<temp_dir>"
##   (or set environment variable MI8_SHOT_DIR="<temp_dir>")

const GLB_PATH := "res://models/mi8.glb"

# Forward+ Playable Budgets (SPEC.md §5.3 & §7)
const MAX_TRIS := 120000
const MIN_REWORK_TRIS := 20000
const MAX_MESH_OBJECTS := 220
const MAX_MATERIALS := 22
const MAX_RAW_TEXELS := 32000000
const MAX_VRAM_MB := 180.0
const MAX_GLB_BYTES := 35 * 1024 * 1024

const REQ_GLB_NODES := [
	"Fuselage", "Mi8_MainHull", "Mi8_InteriorHull", "Mi8_FrameJambs",
	"Mi8_CanopyGlass", "Mi8_PortholeGlass", "Mi8_TailBoom",
	"MainRotorHub", "TailRotorHub",
	"NavLeft", "NavRight", "NavTail", "StrobeTop", "StrobeBot", "LandingLight",
]

const PORTHOLE_ZS := [-3.95, -2.75, -1.55, -0.35, 0.85, 2.05]
const PORTHOLE_Y := 2.06

var fails := 0


func chk(cond: bool, msg: String) -> void:
	if cond:
		print("  OK  ", msg)
	else:
		printerr("  FAIL ", msg)
		fails += 1


func _init() -> void:
	call_deferred("_run")


func _run() -> void:
	var shot_dir := _resolve_shot_dir()
	_test_glb_and_forward_budgets()
	_test_7a93b5f_preservation_and_sightlines()
	await _test_stepped_cockpit_dirty_vps_picking_and_lighting()

	if shot_dir != "":
		await _capture_screenshots(shot_dir)

	print("\nMI8 COCKPIT TEST FAILS: ", fails)
	quit(1 if fails > 0 else 0)


func _resolve_shot_dir() -> String:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--shot-dir="):
			return a.trim_prefix("--shot-dir=")
		if a.begins_with("--shot="):
			return a.trim_prefix("--shot=").get_base_dir()
	return OS.get_environment("MI8_SHOT_DIR")


# ------------------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------------------

func _find_exact_or_gltf(n: Node, target: String) -> Node3D:
	if n == null:
		return null
	if n.name == target or n.name.begins_with(target + "."):
		if n is Node3D:
			return n as Node3D
	for c in n.get_children():
		var f := _find_exact_or_gltf(c, target)
		if f != null:
			return f
	return null


func _collect_meshes(n: Node, out: Array) -> void:
	if n is MeshInstance3D:
		out.append(n)
	for c in n.get_children():
		_collect_meshes(c, out)


func _collect_subviewports(n: Node, out: Array) -> void:
	if n is SubViewport:
		out.append(n)
	for c in n.get_children():
		_collect_subviewports(c, out)


func _collect_omnilights(n: Node, out: Array) -> void:
	if n is OmniLight3D:
		out.append(n)
	for c in n.get_children():
		_collect_omnilights(c, out)


func _count_mesh_tris(mesh: Mesh) -> int:
	if mesh == null:
		return 0
	var tris := 0
	for s in mesh.get_surface_count():
		var arr := mesh.surface_get_arrays(s)
		if arr.size() <= Mesh.ARRAY_VERTEX:
			continue
		var idx = arr[Mesh.ARRAY_INDEX]
		if idx != null and idx.size() > 0:
			tris += idx.size() / 3
		elif arr[Mesh.ARRAY_VERTEX] != null:
			tris += arr[Mesh.ARRAY_VERTEX].size() / 3
	return tris


func _xf_rel(ancestor: Node3D, node: Node3D) -> Transform3D:
	var xf := Transform3D.IDENTITY
	var cur: Node = node
	while cur != null and cur != ancestor:
		if cur is Node3D:
			xf = (cur as Node3D).transform * xf
		cur = cur.get_parent()
	return xf


func _step_heli(heli: HeliBase, steps: int, dt: float, t0 := 1.0) -> void:
	for i in steps:
		heli.animate(dt, t0 + float(i) * dt)


func _hit_map(heli: HeliBase) -> Dictionary:
	var out := {}
	for h in heli.hits:
		var cid := str(h.id)
		if not out.has(cid):
			out[cid] = []
		out[cid].append(h)
	return out


func _vp_image_hash(vp: SubViewport) -> String:
	if vp == null or vp.get_texture() == null:
		return ""
	var img := vp.get_texture().get_image()
	if img == null or img.is_empty():
		return ""
	var ctx := HashingContext.new()
	ctx.start(HashingContext.HASH_SHA256)
	ctx.update(img.get_data())
	return ctx.finish().hex_encode()


func _mesh_tris_in_space(mi: MeshInstance3D, xf: Transform3D) -> PackedVector3Array:
	var out := PackedVector3Array()
	if mi == null or mi.mesh == null:
		return out
	var faces := mi.mesh.get_faces()
	out.resize(faces.size())
	for i in faces.size():
		out[i] = xf * faces[i]
	return out


func _ray_hits_tris(origin: Vector3, dir: Vector3, max_dist: float, tris: PackedVector3Array) -> float:
	var best := 1e9
	var n := tris.size()
	var i := 0
	while i + 2 < n:
		var hit = Geometry3D.ray_intersects_triangle(origin, dir, tris[i], tris[i + 1], tris[i + 2])
		if hit != null:
			var d: float = origin.distance_to(hit as Vector3)
			if d > 0.01 and d <= max_dist and d < best:
				best = d
		i += 3
	return best if best < 1e8 else -1.0


func _extract_boundary_loops_info(tris: PackedVector3Array) -> Array:
	# Quantize vertices at 0.5 mm so edge-split duplicate vertices merge back to topological edges
	var edge_counts := {}
	var edge_pts := {}
	var qkey := func(v: Vector3) -> String:
		return "%d,%d,%d" % [roundi(v.x * 2000.0), roundi(v.y * 2000.0), roundi(v.z * 2000.0)]

	var i := 0
	var n := tris.size()
	while i + 2 < n:
		var pts := [tris[i], tris[i + 1], tris[i + 2]]
		var keys := [qkey.call(pts[0]), qkey.call(pts[1]), qkey.call(pts[2])]
		for k in 3:
			var a: String = keys[k]
			var b: String = keys[(k + 1) % 3]
			if a == b:
				continue
			var ek: String = (a + "|" + b) if a < b else (b + "|" + a)
			edge_counts[ek] = int(edge_counts.get(ek, 0)) + 1
			if not edge_pts.has(ek):
				edge_pts[ek] = [a, b, pts[k], pts[(k + 1) % 3]]
		i += 3

	var adj := {}
	var vpos := {}
	for ek in edge_counts:
		if int(edge_counts[ek]) == 1:
			var ep: Array = edge_pts[ek]
			var ka: String = ep[0]
			var kb: String = ep[1]
			vpos[ka] = ep[2]
			vpos[kb] = ep[3]
			if not adj.has(ka):
				adj[ka] = []
			if not adj.has(kb):
				adj[kb] = []
			adj[ka].append(kb)
			adj[kb].append(ka)

	var visited := {}
	var loops: Array = []
	for start_k in adj:
		if visited.has(start_k):
			continue
		var stack: Array = [start_k]
		var comp_verts: Array = []
		visited[start_k] = true
		while not stack.is_empty():
			var cur: String = stack.pop_back()
			comp_verts.append(vpos[cur])
			for nbr in adj[cur]:
				if not visited.has(nbr):
					visited[nbr] = true
					stack.append(nbr)
		if comp_verts.size() >= 3:
			var cen := Vector3.ZERO
			for p in comp_verts:
				cen += (p as Vector3)
			cen /= float(comp_verts.size())
			loops.append({center = cen, count = comp_verts.size()})
	return loops


# ------------------------------------------------------------------------------
# 1. GLB & Forward+ Budgets
# ------------------------------------------------------------------------------

func _test_glb_and_forward_budgets() -> void:
	print("\n=== 1. Mi-8MTV-5 GLB Integrity & Forward+ Budgets ===")
	chk(FileAccess.file_exists(GLB_PATH), "mi8.glb exists at %s" % GLB_PATH)
	var bytes := FileAccess.get_file_as_bytes(GLB_PATH)
	chk(bytes.size() > 0 and bytes.size() <= MAX_GLB_BYTES,
		"mi8.glb size <= 35 MiB (%.2f MiB)" % (float(bytes.size()) / 1048576.0))

	var gltf := GLTFDocument.new()
	var state := GLTFState.new()
	var err := gltf.append_from_buffer(bytes, "", state)
	chk(err == OK, "mi8.glb parses cleanly via GLTFDocument (err=%d)" % err)
	if err != OK:
		return

	var tex_images := state.get_images()
	var total_texels := 0
	var max_dim := 0
	var tex_summaries: Array = []
	for tex in tex_images:
		if tex == null:
			continue
		var img := (tex as Texture2D).get_image()
		if img == null or img.is_empty():
			continue
		var w := img.get_width()
		var h := img.get_height()
		max_dim = maxi(max_dim, maxi(w, h))
		total_texels += w * h
		tex_summaries.append("%dx%d" % [w, h])

	var est_vram_mb := float(total_texels) * 4.0 * (4.0 / 3.0) / 1048576.0
	print("  TELEMETRY embedded images (%d): %s" % [tex_images.size(), ", ".join(tex_summaries)])
	print("  TELEMETRY total_texels=%d (%.2fM), est_RGBA8_mip_VRAM=%.2f MB" % [total_texels, float(total_texels) / 1e6, est_vram_mb])

	chk(tex_images.size() >= 3, "mi8.glb embeds PBR textures (count=%d >= 3)" % tex_images.size())
	chk(max_dim >= 1024, "mi8.glb includes high-res >= 1024px textures (max_dim=%d)" % max_dim)
	chk(total_texels <= MAX_RAW_TEXELS, "Total raw texels <= 32.0M (got %.2fM)" % (float(total_texels) / 1e6))
	chk(est_vram_mb <= MAX_VRAM_MB, "Estimated RGBA8+mip VRAM <= %.0f MB (got %.2f MB)" % [MAX_VRAM_MB, est_vram_mb])

	var glb_scene := gltf.generate_scene(state) as Node3D
	chk(glb_scene != null, "GLTFDocument.generate_scene() returns Node3D")
	if glb_scene != null:
		var glb_meshes: Array = []
		_collect_meshes(glb_scene, glb_meshes)
		var total_tris := 0
		var unique_mats := {}
		for m in glb_meshes:
			var mi := m as MeshInstance3D
			total_tris += _count_mesh_tris(mi.mesh)
			if mi.material_override != null:
				unique_mats[mi.material_override.get_instance_id()] = mi.material_override
			elif mi.mesh != null:
				for si in mi.mesh.get_surface_count():
					var sm := mi.mesh.surface_get_material(si)
					if sm != null:
						unique_mats[sm.get_instance_id()] = sm

		print("  TELEMETRY glb_meshes=%d (<=%d), total_tris=%d (<=%d), unique_materials=%d (<=%d)" % [
			glb_meshes.size(), MAX_MESH_OBJECTS, total_tris, MAX_TRIS, unique_mats.size(), MAX_MATERIALS
		])
		chk(total_tris >= MIN_REWORK_TRIS and total_tris <= MAX_TRIS,
			"Total GLB tris in [%d, %d] (got %d)" % [MIN_REWORK_TRIS, MAX_TRIS, total_tris])
		chk(glb_meshes.size() <= MAX_MESH_OBJECTS,
			"GLB mesh object count <= %d (got %d)" % [MAX_MESH_OBJECTS, glb_meshes.size()])
		chk(unique_mats.size() > 0 and unique_mats.size() <= MAX_MATERIALS,
			"Unique GLB material count in [1, %d] (got %d)" % [MAX_MATERIALS, unique_mats.size()])

		var missing: Array = []
		for gn in REQ_GLB_NODES:
			if _find_exact_or_gltf(glb_scene, gn) == null:
				missing.append(gn)
		chk(missing.is_empty(), "All required Mi-8MTV-5 GLB nodes present%s" % [
			"" if missing.is_empty() else " (MISSING: %s)" % str(missing)
		])
		glb_scene.free()


# ------------------------------------------------------------------------------
# 2. Commit 7a93b5f Preservation, Boundary Loops & Geometric Sightlines
# ------------------------------------------------------------------------------

func _test_7a93b5f_preservation_and_sightlines() -> void:
	print("\n=== 2. Mi-8 7a93b5f Preservation, Boundary Loops & Geometric Sightlines ===")
	var sim := Sim.new("mi8")
	var heli := Mi8.new(sim)
	root.add_child(heli)
	heli.animate(0.016, 1.0)
	heli.redraw_panels()

	var main_hull := _find_exact_or_gltf(heli.model, "Mi8_MainHull") as MeshInstance3D
	var int_hull := _find_exact_or_gltf(heli.model, "Mi8_InteriorHull") as MeshInstance3D
	var jambs := _find_exact_or_gltf(heli.model, "Mi8_FrameJambs") as MeshInstance3D
	chk(main_hull != null and int_hull != null and jambs != null,
		"Mi8_MainHull, Mi8_InteriorHull, and Mi8_FrameJambs exist on loaded Mi8 model")
	if main_hull == null or int_hull == null or jambs == null:
		root.remove_child(heli)
		heli.free()
		return

	# Verify Mi8_InteriorHull opaque material (TRANSPARENCY_DISABLED) and z span (~ -7.45..+3.55 Godot Z = Blender Y -3.55..+7.45)
	var int_mat := int_hull.get_active_material(0) as StandardMaterial3D
	chk(int_mat != null and int_mat.transparency == BaseMaterial3D.TRANSPARENCY_DISABLED and int_mat.cull_mode == BaseMaterial3D.CULL_BACK,
		"Mi8_InteriorHull uses opaque material (TRANSPARENCY_DISABLED, CULL_BACK)")

	var int_tris := _mesh_tris_in_space(int_hull, _xf_rel(heli.model, int_hull))
	var z_min := 1e9
	var z_max := -1e9
	for v in int_tris:
		z_min = minf(z_min, v.z)
		z_max = maxf(z_max, v.z)
	chk(z_min <= -7.35 and z_max >= 3.45 and (z_max - z_min) >= 10.8,
		"Mi8_InteriorHull covers full cabin/cockpit z span [%.2f, %.2f] m (span=%.2f >= 10.8m; Blender Y=-3.55..+7.45)" % [
			z_min, z_max, z_max - z_min
		])

	# Verify cutout boundary loops / open window apertures on Mi8_MainHull
	var main_tris := _mesh_tris_in_space(main_hull, _xf_rel(heli.model, main_hull))
	var loops := _extract_boundary_loops_info(main_tris)
	chk(loops.size() >= 18, "Mi8_MainHull preserves >= 18 cutout boundary loops (got %d)" % loops.size())

	var has_ws_l := false
	var has_ws_r := false
	var missing_ports: Array = []
	for lp in loops:
		var c: Vector3 = lp.center
		if c.z < -5.8 and c.y > 1.8:
			if c.x < -0.1:
				has_ws_l = true
			elif c.x > 0.1:
				has_ws_r = true
	for pz in PORTHOLE_ZS:
		for sd in [-1.0, 1.0]:
			var found := false
			for lp in loops:
				var c: Vector3 = lp.center
				if absf(c.z - pz) < 0.25 and absf(c.y - PORTHOLE_Y) < 0.25 and c.x * sd > 0.7:
					found = true
					break
			if not found:
				missing_ports.append("%s@z=%.2f" % ["L" if sd < 0 else "R", pz])
	chk(has_ws_l and has_ws_r, "Mi8_MainHull has open left & right windshield boundary loops")
	chk(missing_ports.is_empty(), "Mi8_MainHull has all 12 circular porthole boundary loops%s" % [
		"" if missing_ports.is_empty() else " (MISSING: %s)" % str(missing_ports)
	])

	# Collect opaque triangles from Mi8_MainHull, Mi8_InteriorHull, Mi8_FrameJambs & opaque interior meshes
	var jamb_tris := _mesh_tris_in_space(jambs, _xf_rel(heli.model, jambs))
	var opaque_hull_tris := PackedVector3Array()
	opaque_hull_tris.append_array(main_tris)
	opaque_hull_tris.append_array(int_tris)
	opaque_hull_tris.append_array(jamb_tris)

	var hit_ids := {}
	for h in heli.hits:
		hit_ids[(h.node as Node).get_instance_id()] = true
	var opaque_cockpit_tris := PackedVector3Array()
	var all_meshes: Array = []
	_collect_meshes(heli.model, all_meshes)
	for m in all_meshes:
		var mi := m as MeshInstance3D
		if not mi.visible or mi.mesh == null or hit_ids.has(mi.get_instance_id()):
			continue
		if mi == main_hull or mi == int_hull or mi == jambs:
			continue
		var ln := mi.name.to_lower()
		if "glass" in ln or "blade" in ln or "rotor" in ln:
			continue
		var mat: Material = mi.material_override
		if mat == null and mi.mesh.get_surface_count() > 0:
			mat = mi.mesh.surface_get_material(0)
		if mat is StandardMaterial3D and (mat as StandardMaterial3D).transparency != BaseMaterial3D.TRANSPARENCY_DISABLED:
			continue
		# Include opaque cockpit/cabin interior meshes (exclude exterior pods/gear/exhaust outside skin)
		var ab := mi.mesh.get_aabb()
		var cen := _xf_rel(heli.model, mi) * ab.get_center()
		if absf(cen.x) <= 1.25 and cen.z >= -7.6 and cen.z <= 3.6:
			opaque_cockpit_tris.append_array(_mesh_tris_in_space(mi, _xf_rel(heli.model, mi)))

	# Pilot eye forward through left & right windshields
	var pilot_eye_m: Vector3 = heli.cam_seat() - Vector3(0.0, heli.model.position.y, 0.0)
	var copilot_eye_m := Vector3(-pilot_eye_m.x, pilot_eye_m.y, pilot_eye_m.z)
	var ws_rays := [
		["Pilot-L-center", pilot_eye_m, (Vector3(-0.42, 2.25, -6.75) - pilot_eye_m).normalized()],
		["Pilot-L-outer",  pilot_eye_m, (Vector3(-0.56, 2.20, -6.75) - pilot_eye_m).normalized()],
		["Copilot-R-center", copilot_eye_m, (Vector3(0.42, 2.25, -6.75) - copilot_eye_m).normalized()],
		["Copilot-R-outer",  copilot_eye_m, (Vector3(0.56, 2.20, -6.75) - copilot_eye_m).normalized()],
	]
	var blocked_ws: Array = []
	for wr in ws_rays:
		var orig: Vector3 = wr[1]
		var dir: Vector3 = wr[2]
		var d_hull := _ray_hits_tris(orig, dir, 6.0, opaque_hull_tris)
		var d_ck := _ray_hits_tris(orig, dir, 3.0, opaque_cockpit_tris)
		if d_hull > 0.0 or d_ck > 0.0:
			blocked_ws.append("%s(hull=%.2f,ck=%.2f)" % [str(wr[0]), d_hull, d_ck])
	chk(blocked_ws.is_empty(), "Pilot & co-pilot windshield sightlines unobstructed to exterior space%s" % [
		"" if blocked_ws.is_empty() else " (BLOCKED: %s)" % str(blocked_ws)
	])

	# Cabin eye laterally through all 12 circular portholes
	var blocked_ports: Array = []
	for pz in PORTHOLE_ZS:
		var eye := Vector3(0.0, PORTHOLE_Y, pz)
		for sd in [-1.0, 1.0]:
			var dir := Vector3(sd, 0.0, 0.0)
			var d_hull := _ray_hits_tris(eye, dir, 5.0, opaque_hull_tris)
			var d_cab := _ray_hits_tris(eye, dir, 1.35, opaque_cockpit_tris)
			if d_hull > 0.0 or d_cab > 0.0:
				blocked_ports.append("%s@z=%.2f(hull=%.2f,cab=%.2f)" % ["L" if sd < 0 else "R", pz, d_hull, d_cab])
	chk(blocked_ports.is_empty(), "All 12 cabin circular porthole sightlines unobstructed laterally to exterior%s" % [
		"" if blocked_ports.is_empty() else " (BLOCKED: %s)" % str(blocked_ports)
	])

	root.remove_child(heli)
	heli.free()


# ------------------------------------------------------------------------------
# 3. Interactive Stepped Cockpit, Dirty SubViewports, Picking & Crimson Night Lighting
# ------------------------------------------------------------------------------

func _test_stepped_cockpit_dirty_vps_picking_and_lighting() -> void:
	print("\n=== 3. Mi-8 Stepped Cockpit, Dirty SubViewports, Picking & Crimson Night ===")
	var sim := Sim.new("mi8")
	var heli := Mi8.new(sim)
	root.add_child(heli)
	sim.reset()
	_step_heli(heli, 4, 0.05, 1.0)
	heli.redraw_panels()

	# SubViewports: <= 5, all UPDATE_ONCE (never UPDATE_ALWAYS)
	var vps: Array = []
	_collect_subviewports(heli, vps)
	chk(vps.size() == 3 and vps.size() <= 5, "Mi-8 SubViewport count == 3 <= 5 (got %d)" % vps.size())
	chk(heli.pn8_vp != null and heli.cn8_vp != null and heli.oh8_vp != null,
		"pn8_vp, cn8_vp, and oh8_vp SubViewports instantiated")
	var bad_modes := 0
	for v in vps:
		if (v as SubViewport).render_target_update_mode != SubViewport.UPDATE_ONCE:
			bad_modes += 1
	chk(bad_modes == 0, "All Mi-8 SubViewports use SubViewport.UPDATE_ONCE (never UPDATE_ALWAYS)")

	# Stepped matte-black open-windowed bezel frames exist without occluding pn8_vp/cn8_vp/oh8_vp
	var bezel_bars: Array = []
	var all_meshes: Array = []
	_collect_meshes(heli.model, all_meshes)
	for m in all_meshes:
		var mi := m as MeshInstance3D
		if mi.material_override == heli.M.subpanel_bezel:
			bezel_bars.append(mi)
	chk(bezel_bars.size() >= 16, "Open-windowed stepped matte-black bezel frame bars present (count=%d >= 16)" % bezel_bars.size())

	# Check that no bezel bar overlaps any main-panel dial center in panel-local XY
	var occluding_bars := 0
	if not bezel_bars.is_empty():
		var pn_root := bezel_bars[0].get_parent() as Node3D
		for g in heli.G8:
			var gx: float = float(g.x)
			var gy: float = float(g.y)
			for bm in bezel_bars:
				var bmi := bm as MeshInstance3D
				if bmi.get_parent() != pn_root:
					continue
				var ab := bmi.mesh.get_aabb()
				var pos := bmi.position
				var rx0 := pos.x + ab.position.x
				var rx1 := rx0 + ab.size.x
				var ry0 := pos.y + ab.position.y
				var ry1 := ry0 + ab.size.y
				if gx > rx0 and gx < rx1 and gy > ry0 and gy < ry1:
					occluding_bars += 1
	chk(occluding_bars == 0, "Stepped bezel frames leave all Mi-8 dials cleanly unobstructed (occluding=%d)" % occluding_bars)

	# Dirty-state SubViewport re-render checks across ALL 3 SubViewports (pn8_vp, cn8_vp, oh8_vp)
	if DisplayServer.get_name() != "headless":
		await process_frame
		await process_frame
	var cn_k0 := str(heli._last_cn_key)
	var oh_k0 := str(heli._last_oh_key)
	var px_pn0 := _vp_image_hash(heli.pn8_vp) if DisplayServer.get_name() != "headless" else ""
	var px_cn0 := _vp_image_hash(heli.cn8_vp) if DisplayServer.get_name() != "headless" else ""
	var px_oh0 := _vp_image_hash(heli.oh8_vp) if DisplayServer.get_name() != "headless" else ""

	# Mutate sim.S (battery, APU, starters, fuel pumps, rotor brake, lights)
	var S := sim.S
	S.batt = true
	S.elec = true
	S.svc = true
	S.pL = true
	S.pR = true
	S.fcock = [true, true]
	S.apu.start = true
	S.apu.on = true
	S.apu.air = 2.0
	S.eng[0].start = true
	S.rbrake = false
	S.hyd = true
	S.hydP = 58.0
	S.genL = true
	S.genR = true
	S.nav = true
	S.beacon = true
	S.ldg = true
	S.cond = [2, 2]
	S.volts = 28.2

	heli.redraw_panels()
	chk(heli._last_cn_key != cn_k0 and heli._last_oh_key != oh_k0,
		"Mutating sim.S updates dirty keys for both cn8_vp and oh8_vp")
	chk(heli.pn8_vp.render_target_update_mode == SubViewport.UPDATE_ONCE and
		heli.cn8_vp.render_target_update_mode == SubViewport.UPDATE_ONCE and
		heli.oh8_vp.render_target_update_mode == SubViewport.UPDATE_ONCE,
		"redraw_panels() triggers UPDATE_ONCE across pn8_vp, cn8_vp, and oh8_vp")

	if DisplayServer.get_name() != "headless":
		await process_frame
		await process_frame
		var px_pn1 := _vp_image_hash(heli.pn8_vp)
		var px_cn1 := _vp_image_hash(heli.cn8_vp)
		var px_oh1 := _vp_image_hash(heli.oh8_vp)
		chk(px_pn1 != "" and px_pn1 != px_pn0, "pn8_vp rendered pixels changed on state mutation")
		chk(px_cn1 != "" and px_cn1 != px_cn0, "cn8_vp rendered pixels changed on state mutation")
		chk(px_oh1 != "" and px_oh1 != px_oh0, "oh8_vp rendered pixels changed on state mutation")

	# All Catalog.build(sim) cockpit controls pickable via ray-picking
	var ctrl := Catalog.build(sim)
	var hmap := _hit_map(heli)
	var req_pick_cids: Array = ["cyc", "coll", "twist", "ped"]
	for k in ctrl:
		if ctrl[k].has("a") and not (str(k) in req_pick_cids):
			req_pick_cids.append(str(k))
	var missing_hits: Array = []
	for cid in req_pick_cids:
		if not hmap.has(cid):
			missing_hits.append(cid)
	chk(missing_hits.is_empty(), "All %d Catalog cockpit controls present in Mi-8 hits%s" % [
		req_pick_cids.size(), "" if missing_hits.is_empty() else " (MISSING: %s)" % str(missing_hits)
	])

	var cam_p: Vector3 = heli.cam_seat()
	var maxd: float = float(sim.PHY.pick)
	var blocked: Array = []
	for cid in req_pick_cids:
		if not hmap.has(cid):
			continue
		var any_ok := false
		var last_pick := ""
		for h in hmap[cid]:
			var n: Node3D = h.node
			var target: Vector3 = n.global_transform.origin
			var picked := heli.pick(cam_p, (target - cam_p).normalized(), maxd)
			if picked == cid:
				any_ok = true
				break
			last_pick = picked
			if cid == "ped" and float(h.size.x) > 0.20:
				var p_l: Vector3 = n.global_transform * Vector3(-float(h.size.x) * 0.45, 0.0, 0.0)
				var p_r: Vector3 = n.global_transform * Vector3( float(h.size.x) * 0.45, 0.0, 0.0)
				var pick_l := heli.pick(cam_p, (p_l - cam_p).normalized(), maxd)
				var pick_r := heli.pick(cam_p, (p_r - cam_p).normalized(), maxd)
				if pick_l == "ped" or pick_r == "ped":
					any_ok = true
					break
				last_pick = "L:%s,R:%s" % [pick_l, pick_r]
		if not any_ok:
			blocked.append("%s(hit:%s)" % [cid, last_pick])
	chk(blocked.is_empty(), "All %d Catalog cockpit controls unobstructed to Mi-8 cam_seat() ray-picking%s" % [
		req_pick_cids.size(), "" if blocked.is_empty() else " (BLOCKED: %s)" % str(blocked)
	])

	# Lights budget: <= 3 shadowless cockpit OmniLight3Ds + <= 1 shadowless cabin OmniLight3D (<= 4 interior)
	var omnis: Array = []
	_collect_omnilights(heli.model, omnis)
	var interior_omnis: Array = []
	var shadowed := 0
	for ol in omnis:
		var o := ol as OmniLight3D
		if o == heli.taxi_omni:
			continue
		interior_omnis.append(o)
		if o.shadow_enabled:
			shadowed += 1
	chk(interior_omnis.size() <= 4 and heli.cabin_light != null and heli.cabin_light in interior_omnis,
		"Mi-8 interior OmniLight3Ds <= 4 (got %d: 3 cockpit + 1 cabin)" % interior_omnis.size())
	chk(shadowed == 0 and heli.cabin_light.light_specular == 0.0,
		"All Mi-8 interior OmniLight3Ds shadowless & cabin_light light_specular == 0.0")

	# Calibrated crimson night-light overrides (no salmon-orange ff8c5a/ff9870)
	S.dome = false
	_step_heli(heli, 4, 0.05, 2.0)
	var day_nr_e := 0.0
	var day_bl_b := 0.0
	for pm in heli.panel_mats:
		if pm is ShaderMaterial:
			var shm := pm as ShaderMaterial
			day_nr_e = maxf(day_nr_e, float(shm.get_shader_parameter("night_red_energy")))
			var bt = shm.get_shader_parameter("backlight_tint")
			if bt is Color:
				day_bl_b = (bt as Color).b
	chk(day_nr_e <= 0.01 and day_bl_b > 0.85,
		"Daytime: mi8_panel night_red_energy=0 and backlight_tint neutral white (b=%.2f)" % day_bl_b)

	S.dome = true
	_step_heli(heli, 4, 0.05, 3.0)
	var dc := heli.dome_light.light_color
	var pc := heli.ck_panel_light.light_color
	chk(dc.r > 0.8 and dc.g < 0.2 and heli.dome_light.light_energy > 0.40 and heli.dome_light.light_energy < 0.80,
		"Mi-8 dome_light calibrated crimson (r=%.2f, g=%.2f, energy=%.2f < 0.80)" % [dc.r, dc.g, heli.dome_light.light_energy])
	chk(pc.r > 0.8 and pc.g < 0.2 and heli.ck_panel_light.light_energy > 0.30 and heli.ck_panel_light.light_energy < 0.80,
		"Mi-8 ck_panel_light calibrated crimson (r=%.2f, g=%.2f, energy=%.2f < 0.80)" % [pc.r, pc.g, heli.ck_panel_light.light_energy])
	chk(heli.ck_fill_light.light_energy < 0.08,
		"Mi-8 ck_fill_light reduced at night (%.3f < 0.08)" % heli.ck_fill_light.light_energy)

	var max_nr := 0.0
	var red_tint_ok := true
	for pm in heli.panel_mats:
		if pm is ShaderMaterial:
			var shm := pm as ShaderMaterial
			max_nr = maxf(max_nr, float(shm.get_shader_parameter("night_red_energy")))
			var nt = shm.get_shader_parameter("night_red_tint")
			if not (nt is Color and (nt as Color).r > 0.8 and (nt as Color).g < 0.2):
				red_tint_ok = false
	chk(max_nr > 0.40 and max_nr < 0.85 and red_tint_ok,
		"mi8_panel.gdshader night_red_energy < 0.85 with crimson tint (energy=%.2f)" % max_nr)

	root.remove_child(heli)
	heli.free()


# ------------------------------------------------------------------------------
# 4. Forward+ GPU Screenshot Capture (-- --shot-dir="<dir>")
# ------------------------------------------------------------------------------

func _capture_screenshots(out_dir: String) -> void:
	if DisplayServer.get_name() == "headless":
		print("\nSkipping GPU screenshot capture in headless mode (out_dir=%s)" % out_dir)
		return
	print("\n=== 4. Capturing Mi-8MTV-5 Forward+ Screenshots to %s ===" % out_dir)
	DirAccess.make_dir_recursive_absolute(out_dir)

	var main_script := load("res://scripts/main.gd")
	main_script.aircraft = "mi8"
	var main_scene := load("res://main.tscn") as PackedScene
	chk(main_scene != null, "main.tscn loads for Mi-8 Forward+ capture")
	if main_scene == null:
		return
	var m := main_scene.instantiate()
	root.add_child(m)
	await process_frame

	m.ui.visible = false
	m.paused = true
	m.apply_quality(2)
	m.quick()
	m.sim.S.elec = true
	m.sim.S.sas = true
	m.heli.position = m.sim.p
	m.heli.quaternion = m.sim.q
	await process_frame
	await process_frame

	var shots := [
		{name = "01_pilot_eye_day.png",         tod = 13.5, dome = false, cam = 0, fov = 68.0, look = {y = -0.06, p = -0.12}},
		{name = "02_pilot_eye_night_red.png",   tod = 22.5, dome = true,  cam = 0, fov = 68.0, look = {y = -0.06, p = -0.12}},
		{name = "03_main_panel_closeup.png",    tod = 13.5, dome = false, fov = 54.0, m_pos = Vector3(-0.35, 2.02, -5.35), m_at = Vector3(-0.15, 1.78, -6.25)},
		{name = "04_console_closeup.png",       tod = 13.5, dome = false, fov = 52.0, m_pos = Vector3(-0.22, 1.98, -5.38), m_at = Vector3( 0.00, 1.28, -5.82)},
		{name = "05_overhead_closeup.png",      tod = 13.5, dome = false, fov = 56.0, m_pos = Vector3(-0.25, 2.18, -5.25), m_at = Vector3( 0.00, 2.66, -5.78)},
		{name = "06_cabin_aft_sightline.png",   tod = 13.5, dome = false, fov = 72.0, m_pos = Vector3(-0.20, 2.06, -4.10), m_at = Vector3( 0.60, 2.00,  0.85)},
		{name = "07_cabin_forward_sightline.png", tod = 13.5, dome = false, fov = 70.0, m_pos = Vector3(0.25, 2.06,  1.80), m_at = Vector3(-0.35, 2.06, -6.40)},
		{name = "08_ext_front_port.png",        tod = 13.5, dome = false, fov = 52.0, h_pos = Vector3(-13.5, 3.0, -13.5), h_at = Vector3(0.0, 0.8, -0.8)},
		{name = "09_ext_rear_starboard.png",    tod = 13.5, dome = false, fov = 52.0, h_pos = Vector3( 13.5, 3.4,  11.5), h_at = Vector3(0.0, 0.8,  1.0)},
	]

	for sh in shots:
		m.TOD.h = float(sh.tod)
		m.TOD.speed = 0.0
		m._last_tod = -1.0
		m.sim.S.dome = bool(sh.dome)
		m.fov = float(sh.get("fov", 68.0))
		m.cam.fov = m.fov
		m.heli.position = m.sim.p
		m.heli.quaternion = m.sim.q
		var heli_xf: Transform3D = m.heli.global_transform
		var mdl_xf: Transform3D = m.heli.model.global_transform
		if sh.has("m_pos"):
			m.cam_override = [mdl_xf * (sh.m_pos as Vector3), mdl_xf * (sh.m_at as Vector3)]
		elif sh.has("h_pos"):
			m.cam_override = [heli_xf * (sh.h_pos as Vector3), heli_xf * (sh.h_at as Vector3)]
		else:
			m.cam_override = null
			m.cam_mode = int(sh.get("cam", 0))
			m.look = (sh.look as Dictionary).duplicate()
		m.heli.animate(0.016, 1.0)
		m.heli.redraw_panels()
		for _f in 6:
			await process_frame
		var img := root.get_texture().get_image()
		var path := out_dir.path_join(str(sh.name))
		var err := img.save_png(path)
		chk(err == OK, "Saved Forward+ screenshot %s (%dx%d)" % [path, img.get_width(), img.get_height()])

	m.cam_override = null
	m.queue_free()
	main_script.aircraft = ""
	await process_frame
