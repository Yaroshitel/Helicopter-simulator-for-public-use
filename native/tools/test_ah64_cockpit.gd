extends SceneTree
## Black-box acceptance, render-budget, sightlines, MPD/EUFD avionics, ray-picking,
## cold-and-dark, NVG emerald-green night lighting & Forward+ screenshot suite for
## the Boeing AH-64D Apache Longbow overhaul (SPEC.md §1, §3, §5.6).
##
## Headless check (from native/):
##   Godot_v4.4.1-stable_win64.exe --headless -s tools/test_ah64_cockpit.gd
##
## Forward+ GPU screenshot capture (non-headless, from native/):
##   Godot_v4.4.1-stable_win64.exe --path . -s tools/test_ah64_cockpit.gd -- --shot-dir="<dir>"

const AH64CockpitCls := preload("res://scripts/ah64_cockpit.gd")
const AH64PanelsCls := preload("res://scripts/ah64_panels.gd")

const GLB_PATH := "res://models/ah64.glb"

# Forward+ Playable Budgets (SPEC.md §1.1)
const MAX_TRIS := 120000
const MIN_REWORK_TRIS := 25000
const MAX_MESH_OBJECTS := 220
const MAX_MATERIALS := 22
const MAX_RAW_TEXELS := 32000000
const MAX_VRAM_MB := 180.0
const MAX_GLB_BYTES := 35 * 1024 * 1024

const REQ_EXT_NODES := [
	"Fuselage", "AH64_MainHull", "AH64_InteriorHull", "AH64_FrameJambs", "AH64_CanopyGlass",
	"AH64_TailBoom", "AH64_VertFin", "AH64_Stabilator_L", "AH64_Stabilator_R",
	"MainRotorHub", "TailRotorHub",
	"NavLeft", "NavRight", "NavTail", "StrobeTop", "StrobeBot", "LandingLight",
]

const REQ_CK_NODES := [
	"AH64_PilotCockpit", "AH64_CPG_Station",
	"AH64_Chair_Pilot", "AH64_Chair_CPG", "AH64_Partition_Mid", "AH64_Partition_Aft",
	"AH64_PanelAnchor_Front", "AH64_PanelAnchor_Left", "AH64_PanelAnchor_Right", "AH64_PanelAnchor_Overhead",
	"AH64_CyclicPivot", "AH64_CollectivePivot", "AH64_TwistGripPivot",
	"AH64_Pedal_L", "AH64_Pedal_R",
	"AH64_CondLever_L", "AH64_CondLever_R",
	"AH64_RotorBrakeLever", "AH64_ParkBrakeLever", "AH64_StartSelKnob",
	"AH64_Guard_mfcL", "AH64_Guard_mfcR", "AH64_Guard_mhyd",
]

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
	_test_nodes_sightlines_and_glass()
	await _test_avionics_cold_dark_and_night()
	await _test_catalog_picking_mfd_and_sim()

	if shot_dir != "":
		await _capture_screenshots(shot_dir)

	print("\nAH64 COCKPIT TEST FAILS: ", fails)
	quit(1 if fails > 0 else 0)


func _resolve_shot_dir() -> String:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--shot-dir="):
			return a.trim_prefix("--shot-dir=")
		if a.begins_with("--shot="):
			return a.trim_prefix("--shot=").get_base_dir()
	return OS.get_environment("AH64_SHOT_DIR")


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


func _collect_all_nodes(n: Node, out: Array) -> void:
	out.append(n)
	for c in n.get_children():
		_collect_all_nodes(c, out)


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


func _is_turquoise_color(c: Color) -> bool:
	return c.g >= 0.28 and c.b >= 0.26 and c.g > c.r * 1.45 and c.b > c.r * 1.40 and c.b <= c.g * 1.15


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


func _ray_hits_opaque_model(heli: HeliBase, orig_h: Vector3, dir_h: Vector3, max_d: float) -> String:
	var meshes: Array = []
	_collect_meshes(heli.model, meshes)
	var best_t := max_d
	var best_name := ""
	for m in meshes:
		var mi := m as MeshInstance3D
		if not mi.visible or mi.mesh == null:
			continue
		var ln := mi.name.to_lower()
		if "glass" in ln or "visor" in ln or "lamp" in ln or "combiner" in ln or "reticle" in ln:
			continue
		var xf := _xf_rel(heli, mi)
		var inv := xf.affine_inverse()
		var ro := inv * orig_h
		var rd := (inv.basis * dir_h).normalized()
		var ab := mi.mesh.get_aabb()
		if ab.grow(0.08).intersects_ray(ro, rd) == null:
			continue
		var faces := mi.mesh.get_faces()
		for fi in range(0, faces.size() - 2, 3):
			var res = Geometry3D.ray_intersects_triangle(ro, rd, faces[fi], faces[fi + 1], faces[fi + 2])
			if res != null:
				var hit_h := xf * (res as Vector3)
				var dist := orig_h.distance_to(hit_h)
				if dist > 0.04 and dist < best_t:
					best_t = dist
					best_name = mi.name
	return best_name


# ------------------------------------------------------------------------------
# 1. GLB Integrity & Forward+ Budgets
# ------------------------------------------------------------------------------

func _test_glb_and_forward_budgets() -> void:
	print("\n=== 1. Boeing AH-64D Apache GLB & Forward+ Budgets ===")
	chk(FileAccess.file_exists(GLB_PATH), "ah64.glb exists at %s" % GLB_PATH)
	var bytes := FileAccess.get_file_as_bytes(GLB_PATH)
	print("  TELEMETRY ah64.glb size = %.2f MiB" % (float(bytes.size()) / 1048576.0))
	chk(bytes.size() > 100000 and bytes.size() <= MAX_GLB_BYTES,
		"ah64.glb size <= 35 MiB (got %.2f MiB)" % (float(bytes.size()) / 1048576.0))

	var gltf := GLTFDocument.new()
	var state := GLTFState.new()
	var err := gltf.append_from_buffer(bytes, "", state)
	chk(err == OK, "GLTFDocument.append_from_buffer() succeeds on ah64.glb")
	if err != OK:
		return

	var tex_images := state.get_images()
	var total_texels := 0
	var max_dim := 0
	var tex_summaries: Array = []
	for tex in tex_images:
		if tex == null:
			continue
		var img := tex.get_image()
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

	chk(tex_images.size() >= 6, "ah64.glb embeds consolidated PBR textures (count=%d >= 6)" % tex_images.size())
	chk(max_dim >= 1024, "ah64.glb embeds high-res >= 1024px maps (max_dim=%d)" % max_dim)
	chk(total_texels <= MAX_RAW_TEXELS, "Total raw texels <= 32.0M (got %.2fM)" % (float(total_texels) / 1e6))
	chk(est_vram_mb <= MAX_VRAM_MB, "Estimated RGBA8+mip VRAM <= %.0f MB (got %.2f MB)" % [MAX_VRAM_MB, est_vram_mb])

	var sc := gltf.generate_scene(state) as Node3D
	chk(sc != null, "GLTFDocument.generate_scene() succeeds")
	if sc == null:
		return

	var glb_meshes: Array = []
	_collect_meshes(sc, glb_meshes)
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

	print("  TELEMETRY glb_meshes=%d (max %d), total_tris=%d, unique_materials=%d (max %d)" % [
		glb_meshes.size(), MAX_MESH_OBJECTS, total_tris, unique_mats.size(), MAX_MATERIALS
	])
	chk(total_tris >= MIN_REWORK_TRIS and total_tris <= MAX_TRIS,
		"Total GLB tris in [%d, %d] (got %d)" % [MIN_REWORK_TRIS, MAX_TRIS, total_tris])
	chk(glb_meshes.size() <= MAX_MESH_OBJECTS,
		"GLB mesh object count <= %d (got %d)" % [MAX_MESH_OBJECTS, glb_meshes.size()])
	chk(unique_mats.size() > 0 and unique_mats.size() <= MAX_MATERIALS,
		"Unique material count in [1, %d] (got %d)" % [MAX_MATERIALS, unique_mats.size()])

	var missing_ext: Array = []
	for nm in REQ_EXT_NODES:
		if _find_exact_or_gltf(sc, nm) == null:
			missing_ext.append(nm)
	chk(missing_ext.is_empty(), "All %d exterior nodes present%s" % [
		REQ_EXT_NODES.size(), "" if missing_ext.is_empty() else " (MISSING: %s)" % str(missing_ext)
	])

	var missing_ck: Array = []
	for nm in REQ_CK_NODES:
		if _find_exact_or_gltf(sc, nm) == null:
			missing_ck.append(nm)
	chk(missing_ck.is_empty(), "All %d cockpit/tandem nodes present%s" % [
		REQ_CK_NODES.size(), "" if missing_ck.is_empty() else " (MISSING: %s)" % str(missing_ck)
	])

	sc.free()


# ------------------------------------------------------------------------------
# 2. Nodes, Zero Primitive Fallbacks, Glass Overrides, SubViewports & Sightlines
# ------------------------------------------------------------------------------

func _test_nodes_sightlines_and_glass() -> void:
	print("\n=== 2. Nodes, Zero Primitive Fallbacks, Glass Overrides & Sightlines ===")
	var sim := Sim.new("ah64")
	var heli := GlbHeli.new(sim)
	root.add_child(heli)
	heli.animate(0.016, 1.0)
	heli.redraw_panels()

	chk(heli.ext_ck != null and heli.ext_ck is AH64CockpitCls, "GlbHeli instantiated AH64Cockpit (heli.ext_ck)")

	# Never use 'seat' or 'bulkhead' in node names (HeliBase._tune_materials hides them!)
	var all_nodes: Array = []
	_collect_all_nodes(heli.model, all_nodes)
	var bad_hidden_names: Array = []
	for nd in all_nodes:
		var ln := (nd as Node).name.to_lower()
		if "seat" in ln or "bulkhead" in ln:
			bad_hidden_names.append((nd as Node).name)
	chk(bad_hidden_names.is_empty(), "Zero 'seat'/'bulkhead' names under model%s" % [
		"" if bad_hidden_names.is_empty() else " (FOUND: %s)" % str(bad_hidden_names)
	])

	# InteriorHull, FrameJambs, Chairs & Partitions visible
	var vis_ok := true
	for nm in ["AH64_InteriorHull", "AH64_FrameJambs", "AH64_Chair_Pilot", "AH64_Chair_CPG", "AH64_Partition_Mid", "AH64_Partition_Aft", "AH64_CPG_Station"]:
		var n := _find_exact_or_gltf(heli.model, nm)
		if n == null or not n.visible:
			vis_ok = false
	chk(vis_ok, "AH64_InteriorHull, FrameJambs, Partitions, CPG station & Armored Chairs exist & remain visible")

	# InteriorHull is opaque, CULL_BACK, and non-empty
	var ih_mi := _find_exact_or_gltf(heli.model, "AH64_InteriorHull") as MeshInstance3D
	chk(ih_mi != null and _count_mesh_tris(ih_mi.mesh) > 60,
		"AH64_InteriorHull has valid hollowed mesh (tris=%d)" % (_count_mesh_tris(ih_mi.mesh) if ih_mi != null else 0))
	if ih_mi != null and ih_mi.mesh != null and ih_mi.mesh.get_surface_count() > 0:
		var ih_mat := ih_mi.get_surface_override_material(0)
		if ih_mat == null:
			ih_mat = ih_mi.mesh.surface_get_material(0)
		var ih_std := ih_mat as StandardMaterial3D
		chk(ih_std != null and ih_std.cull_mode == BaseMaterial3D.CULL_BACK and ih_std.transparency == BaseMaterial3D.TRANSPARENCY_DISABLED,
			"AH64_InteriorHull is opaque with CULL_BACK")

	# Zero legacy PrimitiveMesh fallbacks (SPEC.md §3.4)
	var allowed_nodes := {}
	for h in heli.hits:
		if h.get("node", null) != null:
			allowed_nodes[(h.node as Object).get_instance_id()] = true
	if heli.blur != null:
		allowed_nodes[heli.blur.get_instance_id()] = true
	for nl in heli.navL:
		if nl != null:
			allowed_nodes[(nl as Object).get_instance_id()] = true
	for sl in heli.strobeL:
		if sl != null:
			allowed_nodes[(sl as Object).get_instance_id()] = true

	var legacy_prims: Array = []
	var mdl_meshes: Array = []
	_collect_meshes(heli.model, mdl_meshes)
	for m in mdl_meshes:
		var mi := m as MeshInstance3D
		if allowed_nodes.has(mi.get_instance_id()):
			continue
		if mi.mesh is QuadMesh and mi.material_override in heli.panel_mats:
			continue
		if mi.mesh is SphereMesh and heli.ldg_lens != null and mi.material_override == heli.ldg_lens:
			continue
		if mi.mesh is PrimitiveMesh:
			legacy_prims.append(mi.name)
	chk(legacy_prims.is_empty(), "Zero legacy PrimitiveMesh fallbacks under heli.model%s" % [
		"" if legacy_prims.is_empty() else " (FOUND: %s)" % str(legacy_prims)
	])

	# Glass material overrides (alpha <= 0.16, roughness <= 0.05, clearcoat = 1.0, shadow off)
	var glass_ok := true
	var glass_checked := 0
	for m in mdl_meshes:
		var mi := m as MeshInstance3D
		var ln := mi.name.to_lower()
		if "glass" in ln or "combiner" in ln:
			glass_checked += 1
			if mi.cast_shadow != GeometryInstance3D.SHADOW_CASTING_SETTING_OFF:
				glass_ok = false
			if mi.mesh != null:
				for si in mi.mesh.get_surface_count():
					var mat: Material = mi.material_override
					if mat == null:
						mat = mi.get_surface_override_material(si)
					if mat == null:
						mat = mi.mesh.surface_get_material(si)
					if mat is StandardMaterial3D:
						var std := mat as StandardMaterial3D
						if std.albedo_color.a > 0.16 or std.roughness > 0.05 or std.clearcoat < 0.99:
							glass_ok = false
	chk(glass_checked >= 2 and glass_ok,
		"Canopy, gauge & combiner glass overrides clean (checked=%d, alpha<=0.16, rough<=0.05, clearcoat=1, shadow_off)" % glass_checked)

	# SubViewport budget: 4 UPDATE_ONCE MSAA_2X SubViewports (front, left, right, oh)
	var vps: Array = []
	_collect_subviewports(heli, vps)
	var vp_ok := (vps.size() == 4)
	for v in vps:
		var sv := v as SubViewport
		if sv.render_target_update_mode != SubViewport.UPDATE_ONCE or sv.msaa_2d != Viewport.MSAA_2X:
			vp_ok = false
	chk(vp_ok, "Exactly 4 UPDATE_ONCE MSAA_2X SubViewports (front, left, right, oh)")

	# Shadowless OmniLight3D budget (<= 3, excluding taxi_omni per SPEC.md §1.1)
	var all_lights: Array = []
	_collect_omnilights(heli, all_lights)
	var lights: Array = []
	for l in all_lights:
		if l != heli.taxi_omni:
			lights.append(l)
	var l_ok := lights.size() <= 3 and lights.size() >= 1
	for l in lights:
		if (l as OmniLight3D).shadow_enabled:
			l_ok = false
	chk(l_ok, "Cockpit OmniLight3D count <= 3 (excl. taxi_omni) and all shadowless (count=%d)" % lights.size())

	# Sightline verification from Pilot cam_seat() through carved flat-pane tandem canopy
	var eye := heli.cam_seat()
	var fwd_dirs: Array = []
	for yaw_deg in [-18.0, -9.0, 0.0, 9.0, 18.0]:
		for pitch_deg in [-4.0, 2.0, 8.0]:
			var yr := deg_to_rad(yaw_deg)
			var pr := deg_to_rad(pitch_deg)
			fwd_dirs.append(Vector3(-sin(yr) * cos(pr), sin(pr), -cos(yr) * cos(pr)))
	var fwd_clear := 0
	var fwd_hits: Array = []
	for d in fwd_dirs:
		var hname := _ray_hits_opaque_model(heli, eye, d, 2.8)
		if hname == "":
			fwd_clear += 1
		else:
			fwd_hits.append(hname)
	chk(fwd_clear >= fwd_dirs.size() - 2,
		"Forward windscreen sightlines clear from cam_seat() (%d/%d clear; hits=%s)" % [
			fwd_clear, fwd_dirs.size(), str(fwd_hits)
		])

	var side_r_hit := _ray_hits_opaque_model(heli, eye, Vector3(0.99, 0.02, -0.10).normalized(), 2.2)
	var side_l_hit := _ray_hits_opaque_model(heli, eye, Vector3(-0.99, 0.02, -0.10).normalized(), 2.2)
	chk(side_r_hit == "" and side_l_hit == "",
		"Lateral canopy window sightlines clear (R='%s', L='%s')" % [side_r_hit, side_l_hit])

	# Geometry/bounds check: AH64_Partition_Aft upper vertices stay strictly inside outer hull width (|x| < 0.44m above z_bl = 2.60m)
	var part_aft := _find_exact_or_gltf(heli.model, "AH64_Partition_Aft") as MeshInstance3D
	var aft_bounds_ok := part_aft != null and part_aft.mesh != null
	var max_upper_x := 0.0
	var upper_verts := 0
	if aft_bounds_ok:
		var rel_xf := heli.model.global_transform.affine_inverse() * part_aft.global_transform
		for si in part_aft.mesh.get_surface_count():
			var arr := part_aft.mesh.surface_get_arrays(si)
			if arr.size() > Mesh.ARRAY_VERTEX and arr[Mesh.ARRAY_VERTEX] is PackedVector3Array:
				var verts: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]
				for v in verts:
					var vm := rel_xf * v
					if vm.y > 2.60:
						upper_verts += 1
						max_upper_x = maxf(max_upper_x, absf(vm.x))
						if absf(vm.x) >= 0.44:
							aft_bounds_ok = false
	chk(aft_bounds_ok and upper_verts > 0,
		"AH64_Partition_Aft upper vertices (z_bl > 2.60m) stay strictly inside hull (upper_verts=%d, max_|x|=%.3fm < 0.44m)" % [
			upper_verts, max_upper_x
		])

	root.remove_child(heli)
	heli.free()


# ------------------------------------------------------------------------------
# 3. MPD/EUFD Panels, Cold-and-Dark Invariant & NVG Emerald-Green Night Bounds
# ------------------------------------------------------------------------------

func _test_avionics_cold_dark_and_night() -> void:
	print("\n=== 3. MPD/EUFD Panels, Cold-and-Dark Invariant & NVG Green Night Bounds ===")
	var front := AH64PanelsCls.AH64FrontPanel.new()
	front.size = Vector2(1056, 544)

	var sim := Sim.new("ah64")
	sim.S.elec = true
	sim.S.batt = true
	sim.S["mfd_l_page"] = 0
	sim.S["mfd_r_page"] = 2
	front.sim_ref = sim

	var vp_f := SubViewport.new()
	vp_f.size = Vector2i(1056, 544)
	vp_f.render_target_update_mode = SubViewport.UPDATE_ONCE
	vp_f.add_child(front)
	root.add_child(vp_f)
	front.queue_redraw()
	if DisplayServer.get_name() != "headless":
		await RenderingServer.frame_post_draw
		var img_f := vp_f.get_texture().get_image()
		chk(img_f != null and not img_f.is_empty(), "AH64FrontPanel renders non-empty texture")
		var fl := AH64PanelsCls.front_layout()
		var lcd_rects := [
			front._rect_px(float(fl.mfd_l.cx), float(fl.mfd_l.cy), float(fl.mfd_l.w), float(fl.mfd_l.h)).grow(4.0),
			front._rect_px(float(fl.mfd_r.cx), float(fl.mfd_r.cy), float(fl.mfd_r.w), float(fl.mfd_r.h)).grow(4.0),
			front._rect_px(float(fl.eufd.cx),  float(fl.eufd.cy),  float(fl.eufd.w),  float(fl.eufd.h)).grow(4.0),
			front._rect_px(float(fl.ann.cx),   float(fl.ann.cy),   float(fl.ann.w),   float(fl.ann.h)).grow(4.0),
		]
		var teal_cnt := 0
		var lit_cnt := 0
		if img_f != null:
			for sy in range(0, img_f.get_height(), 8):
				for sx in range(0, img_f.get_width(), 8):
					var c := img_f.get_pixel(sx, sy)
					var pt := Vector2(float(sx), float(sy))
					var in_lcd := false
					for lr in lcd_rects:
						if (lr as Rect2).has_point(pt):
							in_lcd = true
							break
					if not in_lcd and _is_turquoise_color(c):
						teal_cnt += 1
					if maxf(c.r, maxf(c.g, c.b)) > 0.20:
						lit_cnt += 1
		chk(teal_cnt == 0, "Zero Soviet teal-turquoise pixels on AH64FrontPanel (got %d)" % teal_cnt)
		chk(lit_cnt > 120, "Apache MPDs & EUFD emit crisp green-phosphor symbology (samples=%d)" % lit_cnt)

	root.remove_child(vp_f)
	vp_f.free()

	# Test AH64Cockpit cold-and-dark (including dome=true unpowered!) + NVG night lighting bounds
	var heli := GlbHeli.new(sim)
	root.add_child(heli)
	var ck: AH64CockpitCls = heli.ext_ck as AH64CockpitCls

	# 3a. Cold-and-dark unpowered invariant (batt=false, elec=false, even with dome=true!)
	for dome_try in [false, true]:
		sim.S.batt = false
		sim.S.elec = false
		sim.S.dome = dome_try
		sim.S.nav = false
		sim.S.ldg = false
		_step_heli(heli, 6, 0.05, 1.0)
		heli.redraw_panels()

		var max_dark_light := 0.0
		for l in [ck._dome_light, ck._panel_light, ck._fill_light]:
			if l != null:
				max_dark_light = maxf(max_dark_light, (l as OmniLight3D).light_energy)
		var max_dark_sh := 0.0
		for k in ck._panel_vps:
			var shm: ShaderMaterial = ck._panel_vps[k].mat
			max_dark_sh = maxf(max_dark_sh, float(shm.get_shader_parameter("night_energy")))
			max_dark_sh = maxf(max_dark_sh, float(shm.get_shader_parameter("backlight_energy")))
			max_dark_sh = maxf(max_dark_sh, float(shm.get_shader_parameter("mfd_brightness")))
		var max_dark_bm := 0.0
		for bm in ck._blender_panel_mats:
			max_dark_bm = maxf(max_dark_bm, (bm as StandardMaterial3D).emission_energy_multiplier)
		var ret_e := ck.reticle_mat.emission_energy_multiplier if ck.reticle_mat != null else 0.0
		chk(max_dark_light <= 0.001 and max_dark_sh <= 0.001 and max_dark_bm <= 0.001 and ret_e <= 0.001,
			"Cold-and-dark unpowered invariant strict <= 0.001 (dome=%s, light=%.4f, shader=%.4f, bezel=%.4f, ret=%.4f)" % [
				str(dome_try), max_dark_light, max_dark_sh, max_dark_bm, ret_e
			])

	# 3b. Battery ON / avionics unpowered -> mfd_brightness strictly 0.0
	sim.S.batt = true
	sim.S.elec = false
	sim.S.dome = false
	_step_heli(heli, 4, 0.05, 1.5)
	var mfd_when_off := 0.0
	for k in ck._panel_vps:
		var shm: ShaderMaterial = ck._panel_vps[k].mat
		mfd_when_off = maxf(mfd_when_off, float(shm.get_shader_parameter("mfd_brightness")))
	chk(mfd_when_off == 0.0, "MPD mfd_brightness == 0.0 when S.elec is false (got %.4f)" % mfd_when_off)

	# 3c. Day MFD brightness + NVG Emerald-Green Night lighting bounds
	sim.S.elec = true
	sim.S.dome = false
	_step_heli(heli, 4, 0.05, 13.5)
	var mfd_day := 1.0
	for k in ck._panel_vps:
		var shm: ShaderMaterial = ck._panel_vps[k].mat
		mfd_day = minf(mfd_day, float(shm.get_shader_parameter("mfd_brightness")))
	chk(mfd_day >= 0.85, "Daytime MPD mfd_brightness >= 0.85 (got %.2f)" % mfd_day)

	sim.S.elec = true
	sim.S.dome = true
	_step_heli(heli, 6, 0.05, 22.5)
	var night_ok := true
	var max_night_e := 0.0
	for k in ck._panel_vps:
		var shm: ShaderMaterial = ck._panel_vps[k].mat
		var ne := float(shm.get_shader_parameter("night_energy"))
		var mb := float(shm.get_shader_parameter("mfd_brightness"))
		var nt: Color = shm.get_shader_parameter("night_tint")
		max_night_e = maxf(max_night_e, ne)
		if ne <= 0.25 or ne >= 0.85 or mb < 0.35 or mb > 0.65 or nt.g <= nt.r or nt.g <= nt.b:
			night_ok = false
	var omni_ok := (
		ck._dome_light.light_energy >= 0.25 and ck._dome_light.light_energy <= 0.80 and
		ck._panel_light.light_energy >= 0.25 and ck._panel_light.light_energy <= 0.80 and
		ck._fill_light.light_energy <= 0.06 and
		ck._dome_light.light_color.g > ck._dome_light.light_color.r and
		ck._dome_light.light_color.g > ck._dome_light.light_color.b
	)
	var bmat_ok := not ck._blender_panel_mats.is_empty()
	for bm in ck._blender_panel_mats:
		var std := bm as StandardMaterial3D
		if std.emission_operator != BaseMaterial3D.EMISSION_OP_MULTIPLY or std.emission_energy_multiplier >= 0.85 or std.emission.g <= std.emission.r:
			bmat_ok = false
	chk(night_ok and omni_ok and bmat_ok,
		"NVG emerald-green night lighting calibrated (night_e=%.2f < 0.85, dome=%.2f, fill=%.3f <= 0.06, mult=%s)" % [
			max_night_e, ck._dome_light.light_energy, ck._fill_light.light_energy, str(bmat_ok)
		])

	root.remove_child(heli)
	heli.free()


# ------------------------------------------------------------------------------
# 4. Catalog Picking, MPD Page Cycling, 3D Control Motion & Flight Stability
# ------------------------------------------------------------------------------

func _test_catalog_picking_mfd_and_sim() -> void:
	print("\n=== 4. Catalog Picking, MPD Cycling, 3D Motion & Flight Stability ===")
	var sim := Sim.new("ah64")
	var heli := GlbHeli.new(sim)
	root.add_child(heli)
	var ctrl := Catalog.build(sim)

	var hmap := _hit_map(heli)
	var req_cids := [
		"rbrake", "batt", "mbeacon", "msvc", "mpL", "mfcL", "mfcR",
		"mapuS", "mapuX", "msel", "mstart", "mabort", "mcondL", "mcondR",
		"mgenL", "mgenR", "mhyd", "nav", "ldg", "dome", "mpbrake",
		"mMfdL", "mMfdR", "mAnn", "ai", "asi", "alt",
		"cyc", "coll", "twist", "ped",
	]

	var missing: Array = []
	for cid in req_cids:
		if not hmap.has(cid):
			missing.append(cid)
	chk(missing.is_empty(), "All %d AH-64D twin-turbine Catalog controls registered in heli.hits%s" % [
		req_cids.size(), "" if missing.is_empty() else " (MISSING: %s)" % str(missing)
	])

	var cam_p := heli.cam_seat()
	var maxd := float(sim.PHY.pick)
	var blocked: Array = []
	for cid in req_cids:
		if not hmap.has(cid):
			continue
		var any_ok := false
		var last_hit := ""
		for h in hmap[cid]:
			var n: Node3D = h.node
			var target: Vector3 = n.global_transform.origin
			var picked := heli.pick(cam_p, (target - cam_p).normalized(), maxd)
			if picked == cid:
				any_ok = true
				break
			last_hit = picked
			if cid == "ped" and float(h.size.x) > 0.20:
				var p_l: Vector3 = n.global_transform * Vector3(-float(h.size.x) * 0.40, float(h.size.y) * 0.35, 0.0)
				var p_r: Vector3 = n.global_transform * Vector3( float(h.size.x) * 0.40, float(h.size.y) * 0.35, 0.0)
				if heli.pick(cam_p, (p_l - cam_p).normalized(), maxd) == "ped" and heli.pick(cam_p, (p_r - cam_p).normalized(), maxd) == "ped":
					any_ok = true
					break
		if not any_ok:
			blocked.append("%s(hit:%s)" % [cid, last_hit])
	chk(blocked.is_empty(), "All %d Catalog controls unobstructed to cam_seat() ray-picking%s" % [
		req_cids.size(), "" if blocked.is_empty() else " (BLOCKED: %s)" % str(blocked)
	])

	# Reverse check: every hitbox in heli.hits has non-empty Catalog entry + String getter, zero Mi-8/R44 leaks
	var missing_cat: Array = []
	var bad_getters: Array = []
	var leak_tips: Array = []
	for h in heli.hits:
		var cid := str(h.id)
		if not ctrl.has(cid) or str(ctrl[cid].get("n", "")).strip_edges() == "" or str(ctrl[cid].get("d", "")).strip_edges() == "":
			if not (cid in missing_cat):
				missing_cat.append(cid)
		else:
			var full := str(ctrl[cid].n) + " " + str(ctrl[cid].d)
			if "Mi-8" in full or "R44" in full:
				leak_tips.append(cid)
	for k in ctrl:
		if ctrl[k].has("g") and ctrl[k].g is Callable:
			var v = (ctrl[k].g as Callable).call()
			if typeof(v) != TYPE_STRING:
				bad_getters.append(str(k))
	chk(missing_cat.is_empty() and bad_getters.is_empty() and leak_tips.is_empty(),
		"Every hitbox has non-empty Catalog tooltip, String getter & zero cross-aircraft leaks (missing=%s, bad_g=%s, leaks=%s)" % [
			str(missing_cat), str(bad_getters), str(leak_tips)
		])

	# MPD page cycling + front SubViewport hash update
	sim.S.elec = true
	sim.S.batt = true
	sim.S["mfd_l_page"] = 0
	sim.S["mfd_r_page"] = 1
	_step_heli(heli, 4, 0.05, 1.0)
	heli.redraw_panels()
	if DisplayServer.get_name() != "headless":
		await process_frame
		await process_frame

	var ck: AH64CockpitCls = heli.ext_ck as AH64CockpitCls
	var vp_front: SubViewport = ck._panel_vps["front"].vp
	var h0 := ""
	if DisplayServer.get_name() != "headless":
		h0 = _vp_image_hash(vp_front)
	var k0 := str(ck._panel_vps["front"].last_hash)
	ctrl["mMfdL"].a.call(false)
	ctrl["mMfdR"].a.call(false)
	chk(int(sim.S["mfd_l_page"]) == 1 and int(sim.S["mfd_r_page"]) == 2,
		"mMfdL & mMfdR cycle Apache MPD pages cleanly (l=%d, r=%d)" % [int(sim.S["mfd_l_page"]), int(sim.S["mfd_r_page"])])
	_step_heli(heli, 4, 0.05, 1.2)
	heli.redraw_panels()
	var k1 := str(ck._panel_vps["front"].last_hash)
	chk(k1 != k0, "front_vp dirty hash invalidates on MPD page cycling")
	if DisplayServer.get_name() != "headless":
		await process_frame
		await process_frame
		var h1 := _vp_image_hash(vp_front)
		chk(h1 != "" and h1 != h0, "front_vp pixels visibly update after MPD cycling")

	# Live 3D cockpit lever/guard/knob/flight-control motion
	var guard_l: Node3D = ck.sw_nodes.get("mfcL", {}).get("guard", null)
	var guard_h: Node3D = ck.sw_nodes.get("mhyd", {}).get("guard", null)
	var g0_l: Vector3 = guard_l.rotation if guard_l != null else Vector3.ZERO
	var g0_h: Vector3 = guard_h.rotation if guard_h != null else Vector3.ZERO
	var cl0_l: Vector3 = ck.cond_levers[0].node.rotation if ck.cond_levers.size() > 0 else Vector3.ZERO
	var cl0_r: Vector3 = ck.cond_levers[1].node.rotation if ck.cond_levers.size() > 1 else Vector3.ZERO
	var sel0: Vector3 = ck.knob_sel.rotation if ck.knob_sel != null else Vector3.ZERO
	var rb0: Vector3 = ck.rbrake_node.rotation if ck.rbrake_node != null else Vector3.ZERO
	var pb0: Vector3 = ck.pbrake_node.rotation if ck.pbrake_node != null else Vector3.ZERO
	var cyc0: Vector3 = ck.cyc_pivot.rotation if ck.cyc_pivot != null else Vector3.ZERO
	var coll0: Vector3 = ck.col_pivot.rotation if ck.col_pivot != null else Vector3.ZERO
	var tw0: Vector3 = ck.twist_pivot.rotation if ck.twist_pivot != null else Vector3.ZERO
	var ped_l0: Vector3 = ck.ped_l.position if ck.ped_l != null else Vector3.ZERO
	var ped_r0: Vector3 = ck.ped_r.position if ck.ped_r != null else Vector3.ZERO

	sim.S.fcock = [true, true]
	sim.S.hyd = true
	sim.S.cond = [2, 2]
	sim.S.sel = 1
	sim.S.rbrake = false
	sim.S.pbrake = false
	sim.S.twist = 1.0
	sim.C.cx = 0.8
	sim.C.cy = -0.7
	sim.C.coll = 0.85
	sim.C.ped = 0.8
	_step_heli(heli, 16, 0.05, 2.0)

	var moved_ok: bool = (
		guard_l != null and guard_l.rotation.distance_to(g0_l) > 0.20 and
		guard_h != null and guard_h.rotation.distance_to(g0_h) > 0.20 and
		ck.cond_levers.size() == 2 and
		ck.cond_levers[0].node.rotation.distance_to(cl0_l) > 0.15 and
		ck.cond_levers[1].node.rotation.distance_to(cl0_r) > 0.15 and
		ck.knob_sel != null and ck.knob_sel.rotation.distance_to(sel0) > 0.15 and
		ck.rbrake_node != null and ck.rbrake_node.rotation.distance_to(rb0) > 0.15 and
		ck.pbrake_node != null and ck.pbrake_node.rotation.distance_to(pb0) > 0.15 and
		ck.cyc_pivot != null and (ck.cyc_pivot.rotation.x - cyc0.x) > 0.05 and absf(ck.cyc_pivot.rotation.z - cyc0.z) > 0.05 and
		ck.col_pivot != null and ck.col_pivot.rotation.distance_to(coll0) > 0.05 and
		ck.twist_pivot != null and ck.twist_pivot.rotation.distance_to(tw0) > 0.10 and
		ck.ped_l != null and ck.ped_r != null and
		ck.ped_l.position.distance_to(ped_l0) > 0.02 and
		ck.ped_r.position.distance_to(ped_r0) > 0.02 and
		(ck.ped_l.position.z - ped_l0.z) * (ck.ped_r.position.z - ped_r0.z) < 0.0
	)
	chk(moved_ok, "3D guards, dual T700 power levers, start selector, brakes, cyclic, collective, twist grip & differential pedals animate smoothly")

	# Quick flight liftoff stability check
	sim.quick()
	sim.C.coll = 0.78
	sim.C.cx = 0.0
	sim.C.cy = 0.0
	sim.C.ped = 0.0
	for _i in 180:
		sim.step(1.0 / 60.0)
	chk(is_finite(sim.p.y) and is_finite(sim.v.length()) and sim.agl > 0.4,
		"AH-64D Apache quick liftoff stable & NaN-free (agl=%.2fm, v=%.1f m/s)" % [sim.agl, sim.v.length()])

	root.remove_child(heli)
	heli.free()


# ------------------------------------------------------------------------------
# 5. Forward+ GPU Screenshot Capture (-- --shot-dir="<dir>")
# ------------------------------------------------------------------------------

func _capture_screenshots(out_dir: String) -> void:
	if DisplayServer.get_name() == "headless":
		print("\nSkipping GPU screenshot capture in headless mode (out_dir=%s)" % out_dir)
		return
	print("\n=== 5. Capturing AH-64D Apache Forward+ Screenshots to %s ===" % out_dir)
	DirAccess.make_dir_recursive_absolute(out_dir)

	var main_script := load("res://scripts/main.gd")
	main_script.aircraft = ""
	var main_scene := load("res://main.tscn") as PackedScene
	chk(main_scene != null, "main.tscn loads for AH-64D Forward+ capture")
	if main_scene == null:
		return
	var m := main_scene.instantiate()
	root.add_child(m)
	await process_frame
	m.AUTO.clear()
	main_script.aircraft = "ah64"
	m._build_scene("ah64", false)
	await process_frame

	m.ui.visible = false
	m.paused = true
	m.apply_quality(2)
	m.quick()
	m.TOD.speed = 0.0
	m.sim.S.elec = true
	m.sim.S.batt = true
	m.sim.S.sas = true
	m.sim.S["mfd_l_page"] = 0
	m.sim.S["mfd_r_page"] = 2
	var base_sim_p: Vector3 = m.sim.p
	m.heli.position = base_sim_p
	m.heli.quaternion = m.sim.q
	await process_frame
	await process_frame

	var shots := [
		{name = "01_pilot_eye_day.png",         tod = 13.5, dome = false, cam = 0, fov = 72.0, look = {y = 0.00, p = -0.14}},
		{name = "02_pilot_eye_nvg_night.png",   tod = 22.5, dome = true,  cam = 0, fov = 72.0, look = {y = 0.00, p = -0.14}},
		{name = "03_mpd_front_closeup.png",     tod = 13.5, dome = false, fov = 44.0, h_pos = Vector3(0.00, 0.92, -1.96), h_at = Vector3(0.00, 0.72, -2.43)},
		{name = "04_mpd_cycled_closeup.png",    tod = 13.5, dome = false, fov = 44.0, h_pos = Vector3(0.00, 0.92, -1.96), h_at = Vector3(0.00, 0.72, -2.43), cycle_mfd = true},
		{name = "05_left_console_closeup.png",  tod = 13.5, dome = false, fov = 52.0, h_pos = Vector3(-0.08, 0.92, -1.78), h_at = Vector3(-0.40, 0.42, -2.02)},
		{name = "06_right_console_closeup.png", tod = 13.5, dome = false, fov = 52.0, h_pos = Vector3( 0.08, 0.92, -1.78), h_at = Vector3( 0.40, 0.42, -2.02)},
		{name = "07_cpg_tandem_view.png",       tod = 13.5, dome = false, fov = 68.0, h_pos = Vector3(0.00, 0.74, -3.55), h_at = Vector3(0.00, 0.20, -4.25)},
		{name = "08_ext_front_port.png",        tod = 13.5, dome = false, fov = 46.0, h_pos = Vector3(-7.4, 1.8, -7.8), h_at = Vector3(0.0, 0.2, -1.0)},
		{name = "09_ext_rear_starboard.png",    tod = 10.0, dome = false, fov = 46.0, h_pos = Vector3( 9.6, 3.0,  8.6), h_at = Vector3(0.0, 0.4,  0.2)},
	]

	for s in shots:
		if s.get("cycle_mfd", false):
			m.sim.S["mfd_l_page"] = 1
			m.sim.S["mfd_r_page"] = 3
		m.sim.p = base_sim_p
		m.heli.position = base_sim_p
		m.heli.quaternion = m.sim.q
		m.TOD.h = float(s.tod)
		m._last_tod = -1.0
		m.sim.S.dome = bool(s.dome)
		m.heli.animate(0.02, 2.0)
		m.heli.redraw_panels()
		if s.has("cam"):
			m.cam_override = null
			m.cam_mode = int(s.cam)
			m.look = Dictionary(s.look)
			m.fov = float(s.fov)
			m.cam.fov = float(s.fov)
		else:
			m.fov = float(s.fov)
			m.cam.fov = float(s.fov)
			var w_pos: Vector3 = m.heli.global_transform * (s.h_pos as Vector3)
			var w_at: Vector3 = m.heli.global_transform * (s.h_at as Vector3)
			m.cam_override = [w_pos, w_at]
			m.cam.look_at_from_position(w_pos, w_at, Vector3.UP)
		for _f in 6:
			await process_frame
		var img := root.get_texture().get_image()
		var path := out_dir.path_join(str(s.name))
		var err := img.save_png(path)
		chk(err == OK, "shot saved: " + path)
		print("  SHOT saved ", path)

	m.cam_override = null
	root.remove_child(m)
	m.queue_free()
