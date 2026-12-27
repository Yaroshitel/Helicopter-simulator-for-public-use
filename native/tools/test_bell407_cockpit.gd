extends SceneTree
## Black-box acceptance, render-budget, sightlines, G1000H avionics, ray-picking,
## cold-and-dark, warm-amber night lighting & Forward+ screenshot suite for
## the Bell 407GXi (D-HBEN) overhaul (SPEC.md §1, §3, §5.4).
##
## Headless check (from native/):
##   Godot_v4.4.1-stable_win64.exe --headless -s tools/test_bell407_cockpit.gd
##
## Forward+ GPU screenshot capture (non-headless, from native/):
##   Godot_v4.4.1-stable_win64.exe --path . -s tools/test_bell407_cockpit.gd -- --shot-dir="<dir>"

const Bell407CockpitCls := preload("res://scripts/bell407_cockpit.gd")
const Bell407PanelsCls := preload("res://scripts/bell407_panels.gd")

const GLB_PATH := "res://models/bell407.glb"

# Forward+ Playable Budgets (SPEC.md §1.1)
const MAX_TRIS := 120000
const MIN_REWORK_TRIS := 25000
const MAX_MESH_OBJECTS := 220
const MAX_MATERIALS := 22
const MAX_RAW_TEXELS := 32000000
const MAX_VRAM_MB := 180.0
const MAX_GLB_BYTES := 35 * 1024 * 1024

const REQ_EXT_NODES := [
	"Fuselage", "B407_MainHull", "B407_InteriorHull", "B407_FrameJambs", "B407_CanopyGlass",
	"B407_EngineCowl", "B407_TailBoom", "B407_HStab_L", "B407_HStab_R",
	"B407_Endplate_-1_0", "B407_Endplate_1_0", "SkidTube_L", "SkidTube_R", "CrossTube_F", "CrossTube_R",
	"MainRotorHub", "TailRotorHub",
	"NavLeft", "NavRight", "NavTail", "StrobeTop", "StrobeBot", "LandingLight",
]

const REQ_CK_NODES := [
	"B407_PilotCockpit", "B407_FrontDashboard", "B407_CenterPedestal",
	"B407_PanelAnchor_Front", "B407_PanelAnchor_Pedestal",
	"B407_CyclicPivot", "B407_CollectivePivot", "B407_TwistGripPivot",
	"B407_Pedal_L", "B407_Pedal_R",
	"B407_CondLever", "B407_RotorBrakeLever", "B407_Guard_mfcL",
	"B407_Chair_Pilot", "B407_Chair_Copilot",
	"B407_Chair_Club_L", "B407_Chair_Club_R",
	"B407_Chair_Rear_L", "B407_Chair_Rear_C", "B407_Chair_Rear_R",
	"B407_RefreshmentConsole", "B407_Partition",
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

	print("\nBELL407 COCKPIT TEST FAILS: ", fails)
	quit(1 if fails > 0 else 0)


func _resolve_shot_dir() -> String:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--shot-dir="):
			return a.trim_prefix("--shot-dir=")
		if a.begins_with("--shot="):
			return a.trim_prefix("--shot=").get_base_dir()
	return OS.get_environment("BELL407_SHOT_DIR")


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
		# Ignore transparent window / canopy / visor glass and tiny switches/levers on front ray sightlines
		if "glass" in ln or "visor" in ln or "lamp" in ln:
			continue
		# Skip exterior-only rotor/skid parts far outside cockpit if clearly outside cabin, keep fuselage/jambs/dash/pillars
		var xf := _xf_rel(heli, mi)
		var inv := xf.affine_inverse()
		var ro := inv * orig_h
		var rd := (inv.basis * dir_h).normalized()
		var scale_f := (xf.basis * rd).length()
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
	print("\n=== 1. Bell 407GXi GLB & Forward+ Budgets ===")
	chk(FileAccess.file_exists(GLB_PATH), "bell407.glb exists at %s" % GLB_PATH)
	var bytes := FileAccess.get_file_as_bytes(GLB_PATH)
	print("  TELEMETRY bell407.glb size = %.2f MiB" % (float(bytes.size()) / 1048576.0))
	chk(bytes.size() > 100000 and bytes.size() <= MAX_GLB_BYTES,
		"bell407.glb size <= 35 MiB (got %.2f MiB)" % (float(bytes.size()) / 1048576.0))

	var gltf := GLTFDocument.new()
	var state := GLTFState.new()
	var err := gltf.append_from_buffer(bytes, "", state)
	chk(err == OK, "GLTFDocument.append_from_buffer() succeeds on bell407.glb")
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

	chk(tex_images.size() >= 6, "bell407.glb embeds consolidated PBR textures (count=%d >= 6)" % tex_images.size())
	chk(max_dim >= 1024, "bell407.glb embeds high-res >= 1024px maps (max_dim=%d)" % max_dim)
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
		"GLB mesh count <= %d (got %d)" % [MAX_MESH_OBJECTS, glb_meshes.size()])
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
	chk(missing_ck.is_empty(), "All %d cockpit/VIP cabin nodes present%s" % [
		REQ_CK_NODES.size(), "" if missing_ck.is_empty() else " (MISSING: %s)" % str(missing_ck)
	])

	sc.free()


# ------------------------------------------------------------------------------
# 2. Nodes, Zero Primitive Fallbacks, Glass Overrides, SubViewports & Sightlines
# ------------------------------------------------------------------------------

func _test_nodes_sightlines_and_glass() -> void:
	print("\n=== 2. Nodes, Zero Primitive Fallbacks, Glass Overrides & Sightlines ===")
	var sim := Sim.new("bell407")
	var heli := GlbHeli.new(sim)
	root.add_child(heli)
	heli.animate(0.016, 1.0)
	heli.redraw_panels()

	chk(heli.ext_ck != null and heli.ext_ck is Bell407CockpitCls, "GlbHeli instantiated Bell407Cockpit (heli.ext_ck)")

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

	# All VIP chairs + InteriorHull + Partition visible
	var vis_ok := true
	for nm in ["B407_InteriorHull", "B407_Chair_Pilot", "B407_Chair_Copilot", "B407_Chair_Club_L", "B407_Chair_Club_R", "B407_Chair_Rear_L", "B407_Chair_Rear_C", "B407_Chair_Rear_R", "B407_Partition"]:
		var n := _find_exact_or_gltf(heli.model, nm)
		if n == null or not n.visible:
			vis_ok = false
	chk(vis_ok, "B407_InteriorHull, Partition & all 7 executive VIP chairs exist & remain visible")

	# InteriorHull is opaque, CULL_BACK, and non-empty
	var ih_mi := _find_exact_or_gltf(heli.model, "B407_InteriorHull") as MeshInstance3D
	chk(ih_mi != null and _count_mesh_tris(ih_mi.mesh) > 100,
		"B407_InteriorHull has valid hollowed mesh (tris=%d)" % (_count_mesh_tris(ih_mi.mesh) if ih_mi != null else 0))
	if ih_mi != null and ih_mi.mesh != null and ih_mi.mesh.get_surface_count() > 0:
		var ih_mat := ih_mi.get_surface_override_material(0)
		if ih_mat == null:
			ih_mat = ih_mi.mesh.surface_get_material(0)
		var ih_std := ih_mat as StandardMaterial3D
		chk(ih_std != null and ih_std.cull_mode == BaseMaterial3D.CULL_BACK and ih_std.transparency == BaseMaterial3D.TRANSPARENCY_DISABLED,
			"B407_InteriorHull is opaque with CULL_BACK")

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
		if "glass" in ln:
			glass_checked += 1
			if mi.cast_shadow != GeometryInstance3D.SHADOW_CASTING_SETTING_OFF:
				glass_ok = false
			if mi.mesh != null:
				for si in mi.mesh.get_surface_count():
					var mat := mi.get_surface_override_material(si)
					if mat == null:
						mat = mi.mesh.surface_get_material(si)
					if mat is StandardMaterial3D:
						var std := mat as StandardMaterial3D
						if std.albedo_color.a > 0.16 or std.roughness > 0.05 or std.clearcoat < 0.99:
							glass_ok = false
	chk(glass_checked >= 3 and glass_ok,
		"Canopy & gauge glass overrides clean (checked=%d, alpha<=0.16, rough<=0.05, clearcoat=1, shadow_off)" % glass_checked)

	# SubViewport budget: 2 UPDATE_ONCE MSAA_2X SubViewports
	var vps: Array = []
	_collect_subviewports(heli, vps)
	var vp_ok := (vps.size() == 2)
	for v in vps:
		var sv := v as SubViewport
		if sv.render_target_update_mode != SubViewport.UPDATE_ONCE or sv.msaa_2d != Viewport.MSAA_2X:
			vp_ok = false
	chk(vp_ok, "Exactly 2 UPDATE_ONCE MSAA_2X SubViewports (front & pedestal)")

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

	# Sightline verification from cam_seat() through carved windscreen, doors & chin windows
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

	# Starboard & port lateral window sightlines + right lower chin window
	var side_r_hit := _ray_hits_opaque_model(heli, eye, Vector3(0.99, 0.02, -0.10).normalized(), 2.2)
	var side_l_hit := _ray_hits_opaque_model(heli, eye, Vector3(-0.99, 0.02, -0.10).normalized(), 2.2)
	var chin_hit := _ray_hits_opaque_model(heli, eye, Vector3(0.08, -0.62, -0.78).normalized(), 2.2)
	chk(side_r_hit == "" and side_l_hit == "",
		"Lateral door window sightlines clear (R='%s', L='%s')" % [side_r_hit, side_l_hit])
	chk(chin_hit == "", "Starboard lower chin window sightline clear (hit='%s')" % chin_hit)

	root.remove_child(heli)
	heli.free()


# ------------------------------------------------------------------------------
# 3. G1000H Panels, Cold-and-Dark Invariant & Warm Amber Night Bounds
# ------------------------------------------------------------------------------

func _test_avionics_cold_dark_and_night() -> void:
	print("\n=== 3. G1000H Panels, Cold-and-Dark Invariant & Amber Night Bounds ===")
	var front := Bell407PanelsCls.Bell407FrontPanel.new()
	front.size = Vector2(2048, 1024)
	var ped := Bell407PanelsCls.Bell407PedestalPanel.new()
	ped.size = Vector2(1024, 1024)

	var sim := Sim.new("bell407")
	sim.S.elec = true
	sim.S.batt = true
	sim.S["mfd_l_page"] = 0
	sim.S["mfd_r_page"] = 2
	front.sim_ref = sim
	ped.sim_ref = sim

	var vp_f := SubViewport.new()
	vp_f.size = Vector2i(2048, 1024)
	vp_f.render_target_update_mode = SubViewport.UPDATE_ONCE
	vp_f.add_child(front)
	root.add_child(vp_f)
	front.queue_redraw()
	if DisplayServer.get_name() != "headless":
		await RenderingServer.frame_post_draw
		var img_f := vp_f.get_texture().get_image()
		chk(img_f != null and not img_f.is_empty(), "Bell407FrontPanel renders non-empty 2048x1024 texture")

		var fl := Bell407PanelsCls.front_layout()
		var lcd_rects := [
			front._rect_px(float(fl.mfd_l.cx), float(fl.mfd_l.cy), float(fl.mfd_l.w), float(fl.mfd_l.h)).grow(4.0),
			front._rect_px(float(fl.mfd_r.cx), float(fl.mfd_r.cy), float(fl.mfd_r.w), float(fl.mfd_r.h)).grow(4.0),
			front._rect_px(float(fl.esi.cx), float(fl.esi.cy), float(fl.esi.w), float(fl.esi.h)).grow(4.0),
			front._rect_px(float(fl.ann.cx), float(fl.ann.cy), float(fl.ann.w), float(fl.ann.h)).grow(4.0),
		]
		var teal_cnt := 0
		var lit_cnt := 0
		if img_f != null:
			for sy in range(0, img_f.get_height(), 16):
				for sx in range(0, img_f.get_width(), 16):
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
		chk(teal_cnt == 0, "Zero Soviet teal-turquoise pixels on Bell407FrontPanel (got %d)" % teal_cnt)
		chk(lit_cnt > 200, "G1000H NXi PFD/EIS displays emit crisp lit symbology (samples=%d)" % lit_cnt)

	root.remove_child(vp_f)
	vp_f.free()
	ped.free()

	# Now test Bell407Cockpit cold-and-dark + night lighting bounds
	var heli := GlbHeli.new(sim)
	root.add_child(heli)
	var ck: Bell407CockpitCls = heli.ext_ck as Bell407CockpitCls

	# 3a. Cold-and-dark unpowered invariant (batt=false, elec=false, dome=true, rlt=0)
	sim.S.batt = false
	sim.S.elec = false
	sim.S.dome = true
	sim.S.nav = false
	sim.S.ldg = false
	sim.S.rlt = 0.0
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
	if ck._btn_green_mat != null:
		max_dark_bm = maxf(max_dark_bm, ck._btn_green_mat.emission_energy_multiplier)
	for lnm in ck.lamp_mats:
		max_dark_bm = maxf(max_dark_bm, (ck.lamp_mats[lnm] as StandardMaterial3D).emission_energy_multiplier)

	# Full-tree scan of ALL MeshInstance3D StandardMaterial3Ds under heli.model (excl. exterior light bulbs)
	var ext_bulb_nodes := {}
	for nl in heli.navL:
		if nl != null:
			ext_bulb_nodes[(nl as Object).get_instance_id()] = true
	for sl in heli.strobeL:
		if sl != null:
			ext_bulb_nodes[(sl as Object).get_instance_id()] = true
	var mdl_meshes: Array = []
	_collect_meshes(heli.model, mdl_meshes)
	var emissive_offenders: Array = []
	for m in mdl_meshes:
		var mi := m as MeshInstance3D
		if ext_bulb_nodes.has(mi.get_instance_id()):
			continue
		if mi.material_override != null:
			if mi.material_override is StandardMaterial3D and mi.material_override != heli.ldg_lens:
				var mo := mi.material_override as StandardMaterial3D
				if mo.emission_enabled and mo.emission_energy_multiplier > 0.001:
					emissive_offenders.append("%s:%s(%.3f)" % [mi.name, mo.resource_name, mo.emission_energy_multiplier])
		elif mi.mesh != null:
			for s in range(mi.mesh.get_surface_count()):
				var mat := mi.get_active_material(s)
				if mat is StandardMaterial3D and mat != heli.ldg_lens:
					var std := mat as StandardMaterial3D
					if std.emission_enabled and std.emission_energy_multiplier > 0.001:
						emissive_offenders.append("%s:%s(%.3f)" % [mi.name, std.resource_name, std.emission_energy_multiplier])

	chk(max_dark_light <= 0.001 and max_dark_sh <= 0.001 and max_dark_bm <= 0.001 and emissive_offenders.is_empty(),
		"Cold-and-dark unpowered invariant strict <= 0.001 even with dome=true (light=%.4f, shader=%.4f, bezel=%.4f, scan=%s)" % [
			max_dark_light, max_dark_sh, max_dark_bm, str(emissive_offenders)
		])

	# 3b. Battery ON / avionics master OFF -> mfd_brightness strictly 0.0
	sim.S.batt = true
	sim.S.elec = false
	sim.S.dome = false
	_step_heli(heli, 4, 0.05, 1.5)
	var mfd_when_off := 0.0
	for k in ck._panel_vps:
		var shm: ShaderMaterial = ck._panel_vps[k].mat
		mfd_when_off = maxf(mfd_when_off, float(shm.get_shader_parameter("mfd_brightness")))
	chk(mfd_when_off == 0.0, "G1000H mfd_brightness == 0.0 when avionics master (S.elec) is OFF (got %.4f)" % mfd_when_off)

	# 3c. Day MFD brightness + Night amber lighting bounds
	sim.S.elec = true
	sim.S.dome = false
	sim.S.rlt = 0.0
	_step_heli(heli, 4, 0.05, 13.5)
	var mfd_day := 1.0
	for k in ck._panel_vps:
		var shm: ShaderMaterial = ck._panel_vps[k].mat
		mfd_day = minf(mfd_day, float(shm.get_shader_parameter("mfd_brightness")))
	var btn_day_ok := ck._btn_green_mat != null and ck._btn_green_mat.emission_energy_multiplier >= 0.40
	chk(mfd_day >= 0.85 and btn_day_ok,
		"Daytime G1000H mfd_brightness >= 0.85 (got %.2f) & B407_BtnGreen active (%.2f)" % [
			mfd_day, ck._btn_green_mat.emission_energy_multiplier if ck._btn_green_mat != null else -1.0
		])

	sim.S.elec = true
	sim.S.dome = true
	sim.S.rlt = 1.0
	_step_heli(heli, 6, 0.05, 22.5)
	var night_ok := true
	var max_night_e := 0.0
	for k in ck._panel_vps:
		var shm: ShaderMaterial = ck._panel_vps[k].mat
		var ne := float(shm.get_shader_parameter("night_energy"))
		var mb := float(shm.get_shader_parameter("mfd_brightness"))
		var nt: Color = shm.get_shader_parameter("night_tint")
		max_night_e = maxf(max_night_e, ne)
		if ne <= 0.25 or ne >= 0.85 or mb < 0.35 or mb > 0.65 or nt.r <= nt.b or nt.g <= nt.b:
			night_ok = false
	var omni_ok := (ck._dome_light.light_energy <= 0.60 and ck._dome_light.light_color.r > ck._dome_light.light_color.b)
	var bmat_ok := not ck._blender_panel_mats.is_empty()
	for bm in ck._blender_panel_mats:
		var std := bm as StandardMaterial3D
		if std.emission_operator != BaseMaterial3D.EMISSION_OP_MULTIPLY or std.emission_energy_multiplier >= 0.85 or std.emission.r <= std.emission.b:
			bmat_ok = false
	chk(night_ok and omni_ok and bmat_ok,
		"Warm amber incandescent night lighting calibrated (night_e=%.2f < 0.85, dome=%.2f <= 0.60, mult=%s)" % [
			max_night_e, ck._dome_light.light_energy, str(bmat_ok)
		])

	root.remove_child(heli)
	heli.free()


# ------------------------------------------------------------------------------
# 4. Catalog Picking, MFD Page Cycling, 3D Control Motion & Flight Stability
# ------------------------------------------------------------------------------

func _test_catalog_picking_mfd_and_sim() -> void:
	print("\n=== 4. Catalog Picking, G1000H Cycling, 3D Motion & Flight Stability ===")
	var sim := Sim.new("bell407")
	var heli := GlbHeli.new(sim)
	root.add_child(heli)
	var ctrl := Catalog.build(sim)

	var hmap := _hit_map(heli)
	var req_cids := [
		"rbrake", "batt", "mbeacon", "msvc", "mfcL", "mcondL", "mstart",
		"mgenL", "mhyd", "nav", "ldg", "dome",
		"mMfdL", "mMfdR", "mAnn", "ai", "asi", "alt",
		"cyc", "coll", "twist", "ped",
	]

	var missing: Array = []
	for cid in req_cids:
		if not hmap.has(cid):
			missing.append(cid)
	chk(missing.is_empty(), "All %d Bell 407GXi single-turbine Catalog controls registered in heli.hits%s" % [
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
				var p_l: Vector3 = n.global_transform * Vector3(-float(h.size.x) * 0.48, float(h.size.y) * 0.45, 0.0)
				var p_r: Vector3 = n.global_transform * Vector3( float(h.size.x) * 0.48, float(h.size.y) * 0.45, 0.0)
				if heli.pick(cam_p, (p_l - cam_p).normalized(), maxd) == "ped" and heli.pick(cam_p, (p_r - cam_p).normalized(), maxd) == "ped":
					any_ok = true
					break
		if not any_ok:
			blocked.append("%s(hit:%s)" % [cid, last_hit])
	chk(blocked.is_empty(), "All %d Catalog controls unobstructed to cam_seat() ray-picking%s" % [
		req_cids.size(), "" if blocked.is_empty() else " (BLOCKED: %s)" % str(blocked)
	])

	# Reverse check: every hitbox in heli.hits has non-empty Catalog entry + String getter
	var missing_cat: Array = []
	var bad_getters: Array = []
	for h in heli.hits:
		var cid := str(h.id)
		if not ctrl.has(cid) or str(ctrl[cid].get("n", "")).strip_edges() == "" or str(ctrl[cid].get("d", "")).strip_edges() == "":
			if not (cid in missing_cat):
				missing_cat.append(cid)
	for k in ctrl:
		if ctrl[k].has("g") and ctrl[k].g is Callable:
			var v = (ctrl[k].g as Callable).call()
			if typeof(v) != TYPE_STRING:
				bad_getters.append(str(k))
	chk(missing_cat.is_empty() and bad_getters.is_empty(),
		"Every hitbox has non-empty Catalog tooltip & String getter (missing=%s, bad_g=%s)" % [
			str(missing_cat), str(bad_getters)
		])
	chk("259" in str(sim.SPEC.vne_desc) and "250-C47" in str(ctrl.get("msvc", {}).get("d", "")),
		"Bell 407GXi spec & tooltips reference 259 km/h Vne & Rolls-Royce 250-C47E")

	# MFD page cycling + front SubViewport hash update
	sim.S.elec = true
	sim.S.batt = true
	sim.S["mfd_l_page"] = 0
	sim.S["mfd_r_page"] = 1
	_step_heli(heli, 4, 0.05, 1.0)
	heli.redraw_panels()
	if DisplayServer.get_name() != "headless":
		await process_frame
		await process_frame

	var ck: Bell407CockpitCls = heli.ext_ck as Bell407CockpitCls
	var vp_front: SubViewport = ck._panel_vps["front"].vp
	var h0 := ""
	if DisplayServer.get_name() != "headless":
		h0 = _vp_image_hash(vp_front)
	var k0 := str(ck._panel_vps["front"].last_hash)
	ctrl["mMfdL"].a.call(false)
	ctrl["mMfdR"].a.call(false)
	chk(int(sim.S["mfd_l_page"]) == 1 and int(sim.S["mfd_r_page"]) == 2,
		"mMfdL & mMfdR cycle PFD/MFD pages cleanly (l=%d, r=%d)" % [int(sim.S["mfd_l_page"]), int(sim.S["mfd_r_page"])])
	_step_heli(heli, 4, 0.05, 1.2)
	heli.redraw_panels()
	var k1 := str(ck._panel_vps["front"].last_hash)
	chk(k1 != k0, "front_vp dirty hash invalidates on G1000H page cycling")
	if DisplayServer.get_name() != "headless":
		await process_frame
		await process_frame
		var h1 := _vp_image_hash(vp_front)
		chk(h1 != "" and h1 != h0, "front_vp pixels visibly update after MFD cycling")

	# Live 3D cockpit lever/guard/flight-control motion
	var guard_node: Node3D = ck.sw_nodes.get("mfcL", {}).get("guard", null)
	var guard0: Vector3 = guard_node.rotation if guard_node != null else Vector3.ZERO
	var cond0: Vector3 = ck.cond_lever.rotation if ck.cond_lever != null else Vector3.ZERO
	var cyc0: Vector3 = ck.cyc_pivot.rotation if ck.cyc_pivot != null else Vector3.ZERO
	var coll0: Vector3 = ck.col_pivot.rotation if ck.col_pivot != null else Vector3.ZERO

	sim.S.fcock = [true]
	sim.S.cond = [2]
	sim.C.cx = 0.8
	sim.C.cy = -0.7
	sim.C.coll = 0.85
	_step_heli(heli, 16, 0.05, 2.0)

	var moved_ok: bool = (
		guard_node != null and guard_node.rotation.distance_to(guard0) > 0.20 and
		ck.cond_lever != null and ck.cond_lever.rotation.distance_to(cond0) > 0.15 and
		ck.cyc_pivot != null and ck.cyc_pivot.rotation.distance_to(cyc0) > 0.05 and
		ck.col_pivot != null and ck.col_pivot.rotation.distance_to(coll0) > 0.05
	)
	chk(moved_ok, "3D guard, FADEC condition lever, cyclic & collective pivots animate smoothly")

	# Quick flight liftoff stability check
	sim.quick()
	sim.C.coll = 0.78
	sim.C.cx = 0.0
	sim.C.cy = 0.0
	sim.C.ped = 0.0
	for _i in 180:
		sim.step(1.0 / 60.0)
	chk(is_finite(sim.p.y) and is_finite(sim.v.length()) and sim.agl > 0.4,
		"Bell 407GXi quick liftoff stable & NaN-free (agl=%.2fm, v=%.1f m/s)" % [sim.agl, sim.v.length()])

	root.remove_child(heli)
	heli.free()


# ------------------------------------------------------------------------------
# 5. Forward+ GPU Screenshot Capture (-- --shot-dir="<dir>")
# ------------------------------------------------------------------------------

func _capture_screenshots(out_dir: String) -> void:
	if DisplayServer.get_name() == "headless":
		print("\nSkipping GPU screenshot capture in headless mode (out_dir=%s)" % out_dir)
		return
	print("\n=== 5. Capturing Bell 407GXi Forward+ Screenshots to %s ===" % out_dir)
	DirAccess.make_dir_recursive_absolute(out_dir)

	var main_script := load("res://scripts/main.gd")
	main_script.aircraft = ""
	var main_scene := load("res://main.tscn") as PackedScene
	chk(main_scene != null, "main.tscn loads for Bell 407GXi Forward+ capture")
	if main_scene == null:
		return
	var m := main_scene.instantiate()
	root.add_child(m)
	await process_frame
	m.AUTO.clear()
	main_script.aircraft = "bell407"
	m._build_scene("bell407", false)
	await process_frame

	m.ui.visible = false
	m.paused = true
	m.apply_quality(2)
	m.quick()
	m.sim.S.elec = true
	m.sim.S.batt = true
	m.sim.S.sas = true
	m.sim.S["mfd_l_page"] = 0
	m.sim.S["mfd_r_page"] = 2
	m.heli.position = m.sim.p
	m.heli.quaternion = m.sim.q
	await process_frame
	await process_frame

	var shots := [
		{name = "01_pilot_eye_day.png",         tod = 13.5, dome = false, cam = 0, fov = 70.0, look = {y = 0.00, p = -0.14}},
		{name = "02_pilot_eye_amber_night.png", tod = 22.5, dome = true,  cam = 0, fov = 70.0, look = {y = 0.00, p = -0.14}},
		{name = "03_gdu_front_closeup.png",     tod = 13.5, dome = false, fov = 44.0, h_pos = Vector3(0.05, 0.44, -1.24), h_at = Vector3(0.00, 0.22, -1.99)},
		{name = "04_gdu_cycled_closeup.png",    tod = 13.5, dome = false, fov = 44.0, h_pos = Vector3(0.05, 0.44, -1.24), h_at = Vector3(0.00, 0.22, -1.99), cycle_mfd = true},
		{name = "05_pedestal_closeup.png",      tod = 13.5, dome = false, fov = 46.0, h_pos = Vector3(0.18, 0.34, -1.22), h_at = Vector3(0.00, -0.06, -1.70)},
		{name = "06_vip_club_cabin.png",        tod = 13.5, dome = false, fov = 68.0, h_pos = Vector3(0.00, 0.45, -1.05), h_at = Vector3(0.00, 0.16,  0.42)},
		{name = "07_ext_front_port.png",        tod = 13.5, dome = false, fov = 48.0, h_pos = Vector3(-5.2, 1.5, -5.8), h_at = Vector3(0.0, 0.0, -0.8)},
		{name = "08_ext_rear_starboard.png",    tod = 13.5, dome = false, fov = 48.0, h_pos = Vector3( 5.6, 1.8,  5.6), h_at = Vector3(0.0, 0.1,  0.8)},
		{name = "09_ext_doors_cutouts.png",     tod = 13.5, dome = false, fov = 44.0, h_pos = Vector3( 4.2, 0.8, -1.4), h_at = Vector3(0.0, 0.1, -0.6)},
		{name = "10_ext_tail_endplates.png",    tod = 13.5, dome = false, fov = 44.0, h_pos = Vector3(-3.4, 1.1,  7.2), h_at = Vector3(0.0, 0.4,  4.8)},
	]

	var base_sim_p: Vector3 = m.sim.p
	for sh in shots:
		if sh.get("cycle_mfd", false):
			m.CTRL["mMfdL"].a.call(false)
			m.CTRL["mMfdR"].a.call(false)
		m.TOD.h = float(sh.tod)
		m.TOD.speed = 0.0
		m._last_tod = -1.0
		m.sim.S.dome = bool(sh.dome)
		m.fov = float(sh.get("fov", 68.0))
		m.cam.fov = m.fov
		m.sim.p = base_sim_p
		m.heli.position = m.sim.p
		m.heli.quaternion = m.sim.q
		m.heli.animate(0.016, 1.0)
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
