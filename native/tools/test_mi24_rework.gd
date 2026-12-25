extends SceneTree
## Black-box acceptance, render-budget, live-binding & visual-capture suite for the Mil Mi-24V Hind rework.
##
## Headless check (from native/):
##   Godot_v4.4.1-stable_win64.exe --headless -s tools/test_mi24_rework.gd
##
## Forward+ GPU screenshot capture (non-headless, from native/):
##   Godot_v4.4.1-stable_win64.exe --path . -s tools/test_mi24_rework.gd -- --shot-dir="<temp_dir>"
##   (or set environment variable MI24_REWORK_SHOT_DIR="<temp_dir>")

const Mi24CockpitCls := preload("res://scripts/mi24_cockpit.gd")
const Mi24PanelsCls := preload("res://scripts/mi24_panels.gd")

const GLB_PATH := "res://models/mi24.glb"

# Performance & VRAM budgets (SPEC.md §5.5)
const MAX_TRIS := 120000
const MIN_REWORK_TRIS := 25000
const MAX_MESH_OBJECTS := 220
const TARGET_MESH_OBJECTS := 180
const MAX_MATERIALS := 20
const MAX_RAW_TEXELS := 32000000
const MAX_VRAM_MB := 180.0
const MAX_GLB_BYTES := 35 * 1024 * 1024

# Required exterior animated / empty nodes in MeshRoot (SPEC.md §4.2)
const REQ_EXT_NODES := [
	"Fuselage", "MainRotorHub", "TailRotorHub",
	"GearNose", "GearLeft", "GearRight",
	"Mi24_GearDoor_Nose", "Mi24_GearDoor_Left", "Mi24_GearDoor_Right",
	"Mi24_TurretYaw", "Mi24_TurretPitch", "Mi24_TurretBarrels",
	"Mi24_Wiper_Pilot", "Mi24_Wiper_Gunner",
	"NavLeft", "NavRight", "NavTail", "StrobeTop", "StrobeBot", "LandingLight",
]

# Required pilot cockpit anchors, glazing, pivots, levers, switches, guards & lamps (SPEC.md §4.2)
const REQ_PANEL_ANCHORS := [
	"Mi24_PanelAnchor_Front", "Mi24_PanelAnchor_Gear",
	"Mi24_PanelAnchor_Left", "Mi24_PanelAnchor_Right", "Mi24_PanelAnchor_Overhead",
]

const REQ_CK_PIVOTS := [
	"Mi24_CyclicPivot", "Mi24_CollectivePivot", "Mi24_TwistGripPivot",
	"Mi24_Pedal_L", "Mi24_Pedal_R", "Mi24_DV3_FanBlades",
	"Mi24_CondLever_L", "Mi24_CondLever_R", "Mi24_RotorBrakeLever",
	"Mi24_GearLever", "Mi24_ParkBrakeLever", "Mi24_StartSelKnob",
]

const REQ_SW_IDS := [
	"msvc", "mpL", "mfcL", "mfcR", "batt", "mgenL", "mgenR", "dome", "nav", "mbeacon", "ldg", "mhyd",
]

const REQ_GUARD_IDS := [
	"mfcL", "mfcR",
]

const REQ_LAMPS_BTNS := [
	"Mi24_Btn_mapuS", "Mi24_Btn_mapuX", "Mi24_Btn_mstart", "Mi24_Btn_mabort",
	"Mi24_Lamp_Autopusk", "Mi24_Lamp_SAS", "Mi24_Lamp_Arufosh_L", "Mi24_Lamp_Arufosh_R",
	"Mi24_DomeLens", "Mi24_SightReticle",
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
	_test_repo_hygiene_and_glb()
	_test_render_mesh_vram_budgets()
	_test_nodes_bindings_and_zero_fallback()
	_test_live_animations_and_night_cyrillic()

	if shot_dir != "":
		await _capture_rework_screenshots(shot_dir)

	print("\nMI24 REWORK TEST FAILS: ", fails)
	quit(1 if fails > 0 else 0)


func _resolve_shot_dir() -> String:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--shot-dir="):
			return a.trim_prefix("--shot-dir=")
		if a.begins_with("--shot="):
			return a.trim_prefix("--shot=").get_base_dir()
	return OS.get_environment("MI24_REWORK_SHOT_DIR")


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


func _collect_by_prefix(n: Node, prefix: String, out: Array) -> void:
	if n.name.begins_with(prefix):
		out.append(n)
	for c in n.get_children():
		_collect_by_prefix(c, prefix, out)


func _collect_meshes(n: Node, out: Array) -> void:
	if n is MeshInstance3D:
		out.append(n)
	for c in n.get_children():
		_collect_meshes(c, out)


func _collect_node3ds(n: Node, out: Array) -> void:
	if n is Node3D:
		out.append(n)
	for c in n.get_children():
		_collect_node3ds(c, out)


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


func _find_ck_node(heli: HeliBase, sim: Sim) -> Node3D:
	var seat: Vector3 = sim.SPEC.cam_seat - Vector3(0.0, float(sim.SPEC.model_y), 0.0)
	var expected_ck := Vector3(0.0, seat.y - 0.52, seat.z)
	for c in heli.model.get_children():
		if c is Node3D and c.name != "MeshRoot" and c.name != "RTilt" and c.name != "Mi24ArmoredBow":
			if (c as Node3D).position.distance_to(expected_ck) < 0.05:
				return c as Node3D
	return null


func _is_descendant_of_any(node: Node, roots: Array) -> bool:
	for r in roots:
		if r != null and (node == r or (r as Node).is_ancestor_of(node)):
			return true
	return false


func _has_ancestor_prefix(node: Node, stop_at: Node, prefix: String) -> bool:
	var cur: Node = node
	while cur != null and cur != stop_at:
		if cur.name.begins_with(prefix):
			return true
		cur = cur.get_parent()
	return false


func _step_heli(heli: HeliBase, steps: int, dt: float, t0 := 1.0) -> void:
	for i in steps:
		heli.animate(dt, t0 + float(i) * dt)


func _max_angular_diff(a: Vector3, b: Vector3) -> float:
	return maxf(absf(angle_difference(a.x, b.x)), maxf(absf(angle_difference(a.y, b.y)), absf(angle_difference(a.z, b.z))))


func _count_mesh_islands(mi: MeshInstance3D) -> int:
	if mi == null or mi.mesh == null:
		return 0
	var faces := mi.mesh.get_faces()
	var n_tris := faces.size() / 3
	if n_tris == 0:
		return 0
	var parent := PackedInt32Array()
	parent.resize(n_tris)
	for i in n_tris:
		parent[i] = i
	var find_root := func(x: int) -> int:
		var r := x
		while parent[r] != r:
			r = parent[r]
		var cur := x
		while parent[cur] != r:
			var nxt := parent[cur]
			parent[cur] = r
			cur = nxt
		return r
	var vert_owner := {}
	for t in n_tris:
		var rt: int = find_root.call(t)
		for k in 3:
			var v: Vector3 = faces[t * 3 + k]
			var key := Vector3i(roundi(v.x * 2000.0), roundi(v.y * 2000.0), roundi(v.z * 2000.0))
			if vert_owner.has(key):
				var r2: int = find_root.call(int(vert_owner[key]))
				if r2 != rt:
					parent[r2] = rt
			else:
				vert_owner[key] = t
	var roots := {}
	for t in n_tris:
		roots[find_root.call(t)] = true
	return roots.size()


# ------------------------------------------------------------------------------
# 1. Repository Hygiene & GLB Integrity
# ------------------------------------------------------------------------------

func _test_repo_hygiene_and_glb() -> void:
	print("\n=== 1. Repository Hygiene & mi24.glb File Integrity ===")
	var native_dir := ProjectSettings.globalize_path("res://")
	var repo_root := native_dir.path_join("..").simplify_path()
	chk(not FileAccess.file_exists(repo_root.path_join("index.html")), "Repo root has no index.html on main")
	chk(not FileAccess.file_exists("res://index.html"), "native/ has no index.html")

	chk(FileAccess.file_exists(GLB_PATH), "mi24.glb exists at %s" % GLB_PATH)
	var bytes := FileAccess.get_file_as_bytes(GLB_PATH)
	chk(bytes.size() > 0 and bytes.size() <= MAX_GLB_BYTES,
		"mi24.glb size within 35 MB budget (%.2f MB)" % (float(bytes.size()) / 1048576.0))

	var gltf := GLTFDocument.new()
	var state := GLTFState.new()
	var err := gltf.append_from_buffer(bytes, "", state)
	chk(err == OK, "mi24.glb parses cleanly via GLTFDocument (err=%d)" % err)
	if err == OK:
		var sc := gltf.generate_scene(state)
		chk(sc != null, "GLTFDocument.generate_scene() succeeds")
		if sc != null:
			sc.free()


# ------------------------------------------------------------------------------
# 2. Real-Time Playable Render / Mesh / Texture Budget Telemetry
# ------------------------------------------------------------------------------

func _test_render_mesh_vram_budgets() -> void:
	print("\n=== 2. Real-Time Playable Render / Mesh / Texture Budget Audit ===")
	var bytes := FileAccess.get_file_as_bytes(GLB_PATH)
	var gltf := GLTFDocument.new()
	var state := GLTFState.new()
	var err := gltf.append_from_buffer(bytes, "", state)
	chk(err == OK, "GLTFDocument loads mi24.glb for telemetry")
	if err != OK:
		return

	var tex_images := state.get_images()
	var total_texels := 0
	var max_dim := 0
	var tex_summaries: Array = []
	for i in tex_images.size():
		var tex: Texture2D = tex_images[i]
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

	# GLTFDocument embedded PNGs decode to uncompressed RGBA8 + mipmaps (~5.333 bytes/texel)
	var est_vram_mb := float(total_texels) * 4.0 * (4.0 / 3.0) / 1048576.0
	print("  TELEMETRY embedded images (%d): %s" % [tex_images.size(), ", ".join(tex_summaries)])
	print("  TELEMETRY total_texels=%d (%.2fM), est_RGBA8_mip_VRAM=%.2f MB" % [total_texels, float(total_texels) / 1e6, est_vram_mb])

	chk(tex_images.size() >= 3, "mi24.glb embeds PBR textures (count=%d >= 3)" % tex_images.size())
	chk(max_dim >= 1024, "mi24.glb includes high-res >= 1024px textures (max_dim=%d)" % max_dim)
	chk(total_texels <= MAX_RAW_TEXELS, "Total raw texels <= 32.0M (got %.2fM)" % (float(total_texels) / 1e6))
	chk(est_vram_mb <= MAX_VRAM_MB, "Estimated GLTFDocument RGBA8 VRAM <= %.0f MB (got %.2f MB)" % [MAX_VRAM_MB, est_vram_mb])

	var glb_scene := gltf.generate_scene(state) as Node3D
	chk(glb_scene != null, "GLTFDocument.generate_scene() returns Node3D for telemetry")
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

		print("  TELEMETRY glb_meshes=%d (target<=%d, hard<=%d), total_tris=%d, unique_materials=%d" % [
			glb_meshes.size(), TARGET_MESH_OBJECTS, MAX_MESH_OBJECTS, total_tris, unique_mats.size()
		])
		chk(total_tris >= MIN_REWORK_TRIS and total_tris <= MAX_TRIS,
			"Total GLB triangle count in [%d, %d] (got %d)" % [MIN_REWORK_TRIS, MAX_TRIS, total_tris])
		chk(glb_meshes.size() <= MAX_MESH_OBJECTS,
			"GLB mesh object count <= %d (got %d, target <= %d)" % [MAX_MESH_OBJECTS, glb_meshes.size(), TARGET_MESH_OBJECTS])
		chk(unique_mats.size() > 0 and unique_mats.size() <= MAX_MATERIALS,
			"Unique GLB material count in [1, %d] (got %d)" % [MAX_MATERIALS, unique_mats.size()])
		glb_scene.free()


# ------------------------------------------------------------------------------
# 3. Exterior & Cockpit Nodes, Bindings & Zero Primitive Fallback Audit
# ------------------------------------------------------------------------------

func _test_nodes_bindings_and_zero_fallback() -> void:
	print("\n=== 3. Mi-24 Rework Nodes, Live Bindings & Zero Fallback Audit ===")
	var sim := Sim.new("mi24")
	var heli := GlbHeli.new(sim)
	root.add_child(heli)
	heli.animate(0.016, 1.0)
	heli.redraw_panels()

	var mesh_root := heli.model.get_node_or_null("MeshRoot") as Node3D
	chk(mesh_root != null, "MeshRoot exists under heli.model")
	if mesh_root == null:
		root.remove_child(heli)
		heli.free()
		return

	# 3a. Exterior required nodes (search heli.model because MainRotorHub moves to RTilt/RSpin)
	var missing_ext: Array = []
	for en in REQ_EXT_NODES:
		if _find_exact_or_gltf(heli.model, en) == null:
			missing_ext.append(en)
	chk(missing_ext.is_empty(), "All %d exterior/empty nodes present%s" % [
		REQ_EXT_NODES.size(), "" if missing_ext.is_empty() else " (MISSING: %s)" % str(missing_ext)
	])

	var mr := _find_exact_or_gltf(heli.model, "MainRotorHub")
	chk(heli.rTilt != null and heli.rSpin != null and mr != null and heli.rSpin.is_ancestor_of(mr),
		"MainRotorHub wrapped inside RTilt/RSpin")
	chk(heli.trSpin != null and (heli.trSpin.name == "TailRotorHub" or heli.trSpin.name.begins_with("TailRotorHub.")),
		"trSpin bound directly to Blender TailRotorHub")
	chk(heli.gear_nodes.size() == 3, "All 3 retractable gear_nodes bound (got %d)" % heli.gear_nodes.size())
	chk(heli.navL.size() == 3 and heli.strobeL.size() == 2 and heli.ldg != null,
		"Exterior nav (3), strobe (2), and landing light bound")

	# 3b. Pilot cockpit anchors, pivots, switches, guards, lamps & glass overrides
	var ck := _find_ck_node(heli, sim)
	chk(ck != null, "Cockpit anchor 'ck' located at SPEC cam_seat offset")

	var missing_anchors: Array = []
	for an in REQ_PANEL_ANCHORS:
		if _find_exact_or_gltf(heli.model, an) == null:
			missing_anchors.append(an)
	chk(missing_anchors.is_empty(), "All 5 Mi24_PanelAnchor_* nodes present%s" % [
		"" if missing_anchors.is_empty() else " (MISSING: %s)" % str(missing_anchors)
	])

	var missing_pivots: Array = []
	for pn in REQ_CK_PIVOTS:
		var node := _find_exact_or_gltf(heli.model, pn)
		if node == null or (ck != null and not ck.is_ancestor_of(node)):
			missing_pivots.append(pn)
	chk(missing_pivots.is_empty(), "All %d animated cockpit pivots present under ck%s" % [
		REQ_CK_PIVOTS.size(), "" if missing_pivots.is_empty() else " (MISSING/OUTSIDE_CK: %s)" % str(missing_pivots)
	])

	var missing_sw: Array = []
	for sid in REQ_SW_IDS:
		var sw_n := _find_exact_or_gltf(heli.model, "Mi24_Sw_" + sid)
		if sw_n == null or (ck != null and not ck.is_ancestor_of(sw_n)):
			missing_sw.append("Mi24_Sw_" + sid)
	chk(missing_sw.is_empty(), "All %d interactive Mi24_Sw_<cid> pivots present under ck%s" % [
		REQ_SW_IDS.size(), "" if missing_sw.is_empty() else " (MISSING: %s)" % str(missing_sw)
	])

	var missing_guards: Array = []
	for gid in REQ_GUARD_IDS:
		var gd_n := _find_exact_or_gltf(heli.model, "Mi24_Guard_" + gid)
		if gd_n == null or (ck != null and not ck.is_ancestor_of(gd_n)):
			missing_guards.append("Mi24_Guard_" + gid)
	chk(missing_guards.is_empty(), "Guarded red covers Mi24_Guard_<cid> present under ck%s" % [
		"" if missing_guards.is_empty() else " (MISSING: %s)" % str(missing_guards)
	])

	var missing_lamps: Array = []
	for ln in REQ_LAMPS_BTNS:
		if _find_exact_or_gltf(heli.model, ln) == null:
			missing_lamps.append(ln)
	chk(missing_lamps.is_empty(), "All %d illuminated pushbuttons/lamps/reticle present%s" % [
		REQ_LAMPS_BTNS.size(), "" if missing_lamps.is_empty() else " (MISSING: %s)" % str(missing_lamps)
	])

	# Glass & combiner material override checks (countering HeliBase._tune_materials)
	var combiner := _find_exact_or_gltf(heli.model, "Mi24_SightCombiner") as MeshInstance3D
	chk(combiner != null, "Mi24_SightCombiner mesh present")
	if combiner != null:
		var cmat := combiner.material_override as StandardMaterial3D
		chk(cmat != null and cmat.transparency == BaseMaterial3D.TRANSPARENCY_ALPHA and cmat.albedo_color.r > 0.7 and cmat.albedo_color.a <= 0.25,
			"Mi24_SightCombiner uses translucent amber HUD material")

	var req_gauge_glass_zones := [
		"Mi24_GaugeGlass_Front", "Mi24_GaugeGlass_Ped",
		"Mi24_GaugeGlass_Left", "Mi24_GaugeGlass_Right",
	]
	var missing_gg_zones: Array = []
	var gauge_glasses: Array = []
	var gauge_glass_islands := 0
	var gauge_glass_tris := 0
	for gzn in req_gauge_glass_zones:
		var gzm := _find_exact_or_gltf(heli.model, gzn) as MeshInstance3D
		if gzm == null:
			missing_gg_zones.append(gzn)
		else:
			gauge_glasses.append(gzm)
			gauge_glass_islands += _count_mesh_islands(gzm)
			gauge_glass_tris += _count_mesh_tris(gzm.mesh)
	var drum_glass := _find_exact_or_gltf(heli.model, "Mi24_DrumGlass")
	chk(missing_gg_zones.is_empty() and drum_glass != null,
		"All 4 Mi24_GaugeGlass_* zone meshes and Mi24_DrumGlass present%s" % [
			"" if missing_gg_zones.is_empty() else " (MISSING: %s)" % str(missing_gg_zones)
		])
	chk(gauge_glass_islands >= 12 and gauge_glass_tris >= 12 * 16,
		"Batched Mi24_GaugeGlass_* contains >= 12 recessed lenses (%d islands, %d tris >= 192)" % [gauge_glass_islands, gauge_glass_tris])
	var bad_glass := 0
	var glass_checks: Array = gauge_glasses.duplicate()
	if drum_glass != null:
		glass_checks.append(drum_glass)
	for gn in glass_checks:
		if gn is MeshInstance3D:
			var gmat := (gn as MeshInstance3D).material_override as StandardMaterial3D
			if gmat == null or not gmat.clearcoat_enabled or gmat.albedo_color.a > 0.18:
				bad_glass += 1
	chk(not glass_checks.is_empty() and bad_glass == 0,
		"All Mi24_GaugeGlass_* and Mi24_DrumGlass use light clearcoat glass_mat (count=%d, bad=%d)" % [glass_checks.size(), bad_glass])

	# Gunner cockpit & rear troop cabin visibility check (must NOT be hidden by _tune_materials)
	var vis_interior_names := ["Mi24_ArmoredChair_Pilot", "Mi24_ArmoredChair_Gunner", "Mi24_AftPartition"]
	var hidden_or_missing: Array = []
	for vn in vis_interior_names:
		var vnode := _find_exact_or_gltf(heli.model, vn)
		if vnode == null or not vnode.is_visible_in_tree():
			hidden_or_missing.append(vn)
	var benches: Array = []
	_collect_by_prefix(heli.model, "Mi24_CabinBench", benches)
	var win_l := _find_exact_or_gltf(heli.model, "Mi24_CabinWinGlass_L") as MeshInstance3D
	var win_r := _find_exact_or_gltf(heli.model, "Mi24_CabinWinGlass_R") as MeshInstance3D
	var win_vis := win_l != null and win_r != null and win_l.is_visible_in_tree() and win_r.is_visible_in_tree()
	var win_islands := _count_mesh_islands(win_l) + _count_mesh_islands(win_r)
	var win_tris := _count_mesh_tris(win_l.mesh if win_l else null) + _count_mesh_tris(win_r.mesh if win_r else null)
	var win_z_min := 1e9
	var win_z_max := -1e9
	for wm_raw in [win_l, win_r]:
		var wm := wm_raw as MeshInstance3D
		if wm != null and wm.mesh != null:
			for v in wm.mesh.get_faces():
				var wz: float = (wm.global_transform * v).z
				win_z_min = minf(win_z_min, wz)
				win_z_max = maxf(win_z_max, wz)
	var win_z_span := (win_z_max - win_z_min) if win_z_max > win_z_min else 0.0
	chk(hidden_or_missing.is_empty(), "Armored chairs & aft partition present and visible%s" % [
		"" if hidden_or_missing.is_empty() else " (BAD: %s)" % str(hidden_or_missing)
	])
	chk(benches.size() >= 2 and win_vis and win_islands >= 4 and win_tris >= 4 * 12 and win_z_span >= 1.5,
		"Rear troop cabin benches (%d >= 2) and porthole glass L/R visible (%d panes >= 4, %d tris, z_span=%.2fm >= 1.5m)" % [
			benches.size(), win_islands, win_tris, win_z_span
		])

	# 3c. Zero legacy Godot primitive cockpit fallback audit
	var hit_ids := {}
	for h in heli.hits:
		hit_ids[(h.node as Node).get_instance_id()] = true
	var panel_quad_ids := {}
	var all_meshes: Array = []
	_collect_meshes(heli.model, all_meshes)
	for m in all_meshes:
		var mi := m as MeshInstance3D
		if mi.mesh is QuadMesh and mi.material_override is ShaderMaterial:
			if (mi.material_override as ShaderMaterial) in heli.panel_mats:
				panel_quad_ids[mi.get_instance_id()] = true
	chk(panel_quad_ids.size() == 5, "Exactly 5 SubViewport QuadMesh panel quads registered (got %d)" % panel_quad_ids.size())

	var ck_primitive_fallbacks: Array = []
	if ck != null:
		var ck_meshes: Array = []
		_collect_meshes(ck, ck_meshes)
		for m in ck_meshes:
			var mi := m as MeshInstance3D
			var mid := mi.get_instance_id()
			if hit_ids.has(mid) or panel_quad_ids.has(mid):
				continue
			if mi.mesh is PrimitiveMesh or not _has_ancestor_prefix(mi, ck, "Mi24_"):
				ck_primitive_fallbacks.append("%s(%s)" % [mi.name, mi.mesh.get_class() if mi.mesh else "null"])
	chk(ck_primitive_fallbacks.is_empty(),
		"Zero legacy Godot primitive/non-Blender cockpit fallbacks under ck%s" % [
			"" if ck_primitive_fallbacks.is_empty() else " (FOUND: %s)" % str(ck_primitive_fallbacks.slice(0, 8))
		])

	var bow := heli.model.get_node_or_null("Mi24ArmoredBow") as Node3D
	var allowed_roots: Array = [mesh_root, heli.rTilt, ck, bow, heli.blur]
	for n in heli.navL + heli.strobeL:
		allowed_roots.append(n)
	var extra_model_meshes: Array = []
	for m in all_meshes:
		var mi := m as MeshInstance3D
		if _is_descendant_of_any(mi, allowed_roots):
			continue
		# Allow the single ldg_lens sphere attached directly to heli.model
		if mi.mesh is SphereMesh and mi.material_override == heli.ldg_lens:
			continue
		extra_model_meshes.append(mi.name)
	chk(extra_model_meshes.is_empty(),
		"Zero legacy Godot fallback meshes on heli.model outside MeshRoot/ck/Mi24ArmoredBow%s" % [
			"" if extra_model_meshes.is_empty() else " (FOUND: %s)" % str(extra_model_meshes.slice(0, 8))
		])

	root.remove_child(heli)
	heli.free()


# ------------------------------------------------------------------------------
# 4. Live Animations, Gear Doors, Chin Turret, Controls & Night Cyrillic Emission
# ------------------------------------------------------------------------------

func _test_live_animations_and_night_cyrillic() -> void:
	print("\n=== 4. Live Animations, Gear Doors, Turret & Night Cyrillic Emission ===")
	var sim := Sim.new("mi24")
	var heli := GlbHeli.new(sim)
	root.add_child(heli)
	sim.reset()
	sim.agl = 0.0
	sim.touch = true
	var S := sim.S
	var C := sim.C

	# 4a. Main & tail rotor spin + blur disk
	sim.Om = sim.Om0 * 0.95
	_step_heli(heli, 1, 0.016, 0.1)
	var ry0 := heli.rSpin.rotation.y
	var trx0 := heli.trSpin.rotation.x
	_step_heli(heli, 10, 0.05, 0.2)
	chk(absf(heli.rSpin.rotation.y - ry0) > 1.0, "MainRotorHub (RSpin) spins with sim.Om")
	chk(absf(heli.trSpin.rotation.x - trx0) > 1.0, "TailRotorHub (trSpin) spins with sim.Om")
	chk((heli.blur.material_override as StandardMaterial3D).albedo_color.a > 0.35, "Rotor blur disk visible at 95% Nr")

	# 4b. Retractable gear + gear door smoothstep sequencing
	var door_n := _find_exact_or_gltf(heli.model, "Mi24_GearDoor_Nose")
	var door_l := _find_exact_or_gltf(heli.model, "Mi24_GearDoor_Left")
	var door_r := _find_exact_or_gltf(heli.model, "Mi24_GearDoor_Right")
	_step_heli(heli, 10, 0.1, 1.0)
	chk(heli.gear_state < 0.01, "Grounded: gear_state == 0.0")
	var dn_open := door_n.rotation if door_n else Vector3.ZERO
	var dl_open := door_l.rotation if door_l else Vector3.ZERO
	var dr_open := door_r.rotation if door_r else Vector3.ZERO
	var gear_l_node := _find_exact_or_gltf(heli.model, "GearLeft")
	var gl_down := gear_l_node.rotation if gear_l_node else Vector3.ZERO
	var gear_lev_n := _find_exact_or_gltf(heli.model, "Mi24_GearLever")
	var glev_down := gear_lev_n.rotation if gear_lev_n else Vector3.ZERO

	# Airborne partial retraction (gear_state ~ 0.36 < 0.55): struts retract, doors still open
	sim.agl = 25.0
	sim.touch = false
	_step_heli(heli, 8, 0.1, 2.0)
	chk(heli.gear_state > 0.25 and heli.gear_state < 0.50,
		"Partial retraction phase reached (gear_state=%.2f)" % heli.gear_state)
	if gear_l_node != null:
		chk(_max_angular_diff(gear_l_node.rotation, gl_down) > 0.25,
			"GearLeft retracts prior to gear door closure")
	if door_n != null and door_l != null and door_r != null:
		var mid_diff := maxf(_max_angular_diff(door_n.rotation, dn_open),
			maxf(_max_angular_diff(door_l.rotation, dl_open), _max_angular_diff(door_r.rotation, dr_open)))
		chk(mid_diff < 0.03, "Gear doors remain open while gear_state < 0.55 (diff=%.4f rad)" % mid_diff)

	# Complete retraction (gear_state -> 1.0): doors close smoothly
	_step_heli(heli, 25, 0.1, 3.0)
	chk(heli.gear_state > 0.98, "Airborne: gear_state reaches 1.0 (%.2f)" % heli.gear_state)
	if gear_lev_n != null:
		chk(_max_angular_diff(gear_lev_n.rotation, glev_down) > 0.4,
			"Mi24_GearLever animates with heli.gear_state")
	if door_n != null and door_l != null and door_r != null:
		var dn_diff := _max_angular_diff(door_n.rotation, dn_open)
		var dl_diff := _max_angular_diff(door_l.rotation, dl_open)
		var dr_diff := _max_angular_diff(door_r.rotation, dr_open)
		chk(dn_diff > 1.0 and dl_diff > 1.0 and dr_diff > 1.0,
			"All 3 gear doors close after gear retraction (N=%.2f, L=%.2f, R=%.2f rad)" % [dn_diff, dl_diff, dr_diff])

	# Return to ground for switch/lever checks
	sim.agl = 0.0
	sim.touch = true
	_step_heli(heli, 30, 0.1, 5.0)

	# 4c. Chin turret slew & stow + clamp limits
	var tyaw := _find_exact_or_gltf(heli.model, "Mi24_TurretYaw")
	var tpit := _find_exact_or_gltf(heli.model, "Mi24_TurretPitch")
	if tyaw != null and tpit != null:
		S.elec = false
		_step_heli(heli, 20, 0.1, 6.0)
		var ty_off := tyaw.rotation.y
		var tp_off := tpit.rotation.x
		S.elec = true
		var max_yaw_delta := 0.0
		var min_pit_delta := 0.0
		var max_pit_delta := 0.0
		for k in 60:
			heli.animate(0.1, 8.0 + float(k) * 0.15)
			max_yaw_delta = maxf(max_yaw_delta, absf(tyaw.rotation.y - ty_off))
			var dp := tpit.rotation.x - tp_off
			min_pit_delta = minf(min_pit_delta, dp)
			max_pit_delta = maxf(max_pit_delta, dp)
		chk(max_yaw_delta > 0.02, "Chin turret slews when S.elec=true (max yaw delta=%.3f rad)" % max_yaw_delta)
		chk(max_yaw_delta <= 0.68 and min_pit_delta >= -0.58 and max_pit_delta <= 0.22,
			"Chin turret angles stay within physical clamps (yaw<=%.2f, pit=[%.2f, %.2f])" % [max_yaw_delta, min_pit_delta, max_pit_delta])
		S.elec = false
		_step_heli(heli, 25, 0.1, 18.0)
		chk(absf(tyaw.rotation.y - ty_off) < 0.03 and absf(tpit.rotation.x - tp_off) < 0.03,
			"Chin turret smoothly returns to stowed (0,0) when S.elec=false")

	# 4d. Cockpit cyclic, collective, twist grip, pedals, switches & red guards
	var cyc_n := _find_exact_or_gltf(heli.model, "Mi24_CyclicPivot")
	var col_n := _find_exact_or_gltf(heli.model, "Mi24_CollectivePivot")
	var grp_n := _find_exact_or_gltf(heli.model, "Mi24_TwistGripPivot")
	var ped_l := _find_exact_or_gltf(heli.model, "Mi24_Pedal_L")
	var ped_r := _find_exact_or_gltf(heli.model, "Mi24_Pedal_R")
	if cyc_n and col_n and grp_n and ped_l and ped_r:
		C.cx = -0.8; C.cy = 0.8; C.coll = 0.9; C.ped = 0.8; S.twist = 0.9
		_step_heli(heli, 4, 0.05, 20.0)
		var cyc_a := cyc_n.rotation
		var col_a := col_n.rotation
		var grp_a := grp_n.rotation
		var pl_a := ped_l.position
		var pr_a := ped_r.position
		C.cx = 0.8; C.cy = -0.8; C.coll = 0.1; C.ped = -0.8; S.twist = 0.1
		_step_heli(heli, 4, 0.05, 20.5)
		chk(_max_angular_diff(cyc_n.rotation, cyc_a) > 0.15, "Mi24_CyclicPivot responds to C.cx/C.cy")
		chk(_max_angular_diff(col_n.rotation, col_a) > 0.15, "Mi24_CollectivePivot responds to C.coll")
		chk(_max_angular_diff(grp_n.rotation, grp_a) > 0.50, "Mi24_TwistGripPivot responds to S.twist")
		chk(ped_l.position.distance_to(pl_a) > 0.05 and ped_r.position.distance_to(pr_a) > 0.05,
			"Mi24_Pedal_L & Mi24_Pedal_R respond to C.ped")

	# Guarded fuel-cock switch & safety guard animation (Mi24_Sw_mfcL + Mi24_Guard_mfcL)
	var sw_fcl := _find_exact_or_gltf(heli.model, "Mi24_Sw_mfcL")
	var gd_fcl := _find_exact_or_gltf(heli.model, "Mi24_Guard_mfcL")
	if sw_fcl != null and gd_fcl != null:
		S.fcock[0] = false
		_step_heli(heli, 12, 0.05, 21.0)
		var sw0 := sw_fcl.rotation
		var gd0 := gd_fcl.rotation
		S.fcock[0] = true
		_step_heli(heli, 12, 0.05, 22.0)
		chk(_max_angular_diff(sw_fcl.rotation, sw0) > 0.4, "Mi24_Sw_mfcL animates with S.fcock[0]")
		chk(_max_angular_diff(gd_fcl.rotation, gd0) > 0.4, "Mi24_Guard_mfcL safety cover opens when S.fcock[0]=true")

	# Condition levers, rotor brake, gear lever, parking brake, start selector & DV-3 fan
	var pivot_checks := [
		["Mi24_CondLever_L", func(): S.cond[0] = 0, func(): S.cond[0] = 2],
		["Mi24_CondLever_R", func(): S.cond[1] = 0, func(): S.cond[1] = 2],
		["Mi24_RotorBrakeLever", func(): S.rbrake = true, func(): S.rbrake = false],
		["Mi24_ParkBrakeLever", func(): S.pbrake = true, func(): S.pbrake = false],
		["Mi24_StartSelKnob", func(): S.sel = 0, func(): S.sel = 1],
	]
	for pc in pivot_checks:
		var pn: Node3D = _find_exact_or_gltf(heli.model, str(pc[0]))
		if pn != null:
			(pc[1] as Callable).call()
			_step_heli(heli, 12, 0.05, 22.2)
			var r0 := pn.rotation
			(pc[2] as Callable).call()
			_step_heli(heli, 12, 0.05, 22.4)
			chk(_max_angular_diff(pn.rotation, r0) > 0.3, "%s animates with simulator state" % str(pc[0]))

	var fan_n := _find_exact_or_gltf(heli.model, "Mi24_DV3_FanBlades")
	if fan_n != null:
		S.elec = true
		var fr0 := fan_n.rotation.z
		_step_heli(heli, 6, 0.05, 22.6)
		chk(absf(fan_n.rotation.z - fr0) > 0.2, "Mi24_DV3_FanBlades rotates when S.elec=true")

	var wp_p := _find_exact_or_gltf(heli.model, "Mi24_Wiper_Pilot")
	var wp_g := _find_exact_or_gltf(heli.model, "Mi24_Wiper_Gunner")
	if wp_p != null and wp_g != null:
		S.elec = false
		_step_heli(heli, 4, 0.05, 22.8)
		chk(wp_p.transform.is_finite() and wp_g.transform.is_finite(), "Windshield wipers finite & parked when S.elec=false")

	# 4e. Cyrillic font & night red Cyrillic stencil emission check
	var cyr_font := Mi24PanelsCls.get_cyrillic_font()
	chk(cyr_font != null and cyr_font.has_char(0x0410) and cyr_font.has_char(0x042F),
		"Mi24Panels Cyrillic font supports Russian alphabet (А..Я)")

	var mesh_root := heli.model.get_node_or_null("MeshRoot") as Node3D
	var emissive_mats: Array = []
	if mesh_root != null:
		var mlist: Array = []
		_collect_meshes(mesh_root, mlist)
		var seen_m := {}
		for m in mlist:
			var mi := m as MeshInstance3D
			if mi.mesh == null:
				continue
			for si in mi.mesh.get_surface_count():
				var sm := mi.mesh.surface_get_material(si)
				if sm is StandardMaterial3D and not seen_m.has(sm.get_instance_id()):
					var std := sm as StandardMaterial3D
					if std.emission_enabled and std.emission_texture != null:
						seen_m[sm.get_instance_id()] = std
						emissive_mats.append(std)
	chk(not emissive_mats.is_empty(),
		"Blender cockpit panel material(s) carry Cyrillic stencil emission_texture (count=%d)" % emissive_mats.size())

	if not emissive_mats.is_empty():
		S.elec = false; S.batt = false; S.dome = false
		_step_heli(heli, 4, 0.05, 23.0)
		var max_e_off := 0.0
		for em in emissive_mats:
			max_e_off = maxf(max_e_off, (em as StandardMaterial3D).emission_energy_multiplier)
		chk(max_e_off <= 0.05, "Cold & dark: Cyrillic stencil emission off (max=%.3f)" % max_e_off)

		S.batt = true; S.dome = true; S.elec = true
		_step_heli(heli, 4, 0.05, 23.5)
		var max_e_night := 0.0
		var red_ok := false
		for em in emissive_mats:
			var std := em as StandardMaterial3D
			max_e_night = maxf(max_e_night, std.emission_energy_multiplier)
			if std.emission.r > 0.75 and std.emission.g < 0.35:
				red_ok = true
		chk(max_e_night >= 0.40 and red_ok,
			"Night red lighting (S.dome=true): Cyrillic stencils glow crimson-red (energy=%.2f)" % max_e_night)

	# SubViewport texture check (Dummy renderer in --headless does not allocate GPU image data)
	if heli.mi24_ck != null and heli.mi24_ck.front_vp != null:
		heli.redraw_panels()
		var fvp := heli.mi24_ck.front_vp as SubViewport
		chk(fvp.size.x > 0 and fvp.size.y > 0 and fvp.get_texture() != null,
			"front_vp SubViewport configured cleanly (%dx%d)" % [fvp.size.x, fvp.size.y])
		if DisplayServer.get_name() != "headless":
			var fimg: Image = fvp.get_texture().get_image()
			chk(fimg != null and not fimg.is_empty(), "front_vp SubViewport renders valid non-empty image")

	root.remove_child(heli)
	heli.free()


# ------------------------------------------------------------------------------
# 5. Structured Forward+ GPU Screenshot Capture (-- --shot-dir="<dir>")
# ------------------------------------------------------------------------------

func _capture_rework_screenshots(out_dir: String) -> void:
	if DisplayServer.get_name() == "headless":
		print("\nSkipping GPU screenshot capture in headless mode (run without --headless to render PNGs to %s)" % out_dir)
		return
	print("\n=== 5. Capturing Mi-24 Rework Forward+ Screenshots to %s ===" % out_dir)
	DirAccess.make_dir_recursive_absolute(out_dir)

	var main_script := load("res://scripts/main.gd")
	main_script.aircraft = "mi24"
	var main_scene := load("res://main.tscn") as PackedScene
	chk(main_scene != null, "main.tscn loads for Forward+ screenshot capture")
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
		# Pilot cockpit views (cam_mode = 0)
		{name = "01_pilot_eye_day.png",        tod = 13.5, dome = false, cam = 0, fov = 68.0, look = {y =  0.00, p = -0.14}},
		{name = "02_pilot_eye_night_red.png",  tod = 22.5, dome = true,  cam = 0, fov = 68.0, look = {y =  0.00, p = -0.14}},
		{name = "03_front_panel_closeup.png",  tod = 13.5, dome = false, cam = 0, fov = 44.0, look = {y =  0.00, p = -0.20}},
		{name = "04_overhead_bow_closeup.png", tod = 13.5, dome = false, cam = 0, fov = 58.0, look = {y =  0.00, p =  0.65}},
		# Close-up left & right consoles (model-space camera looking down at consoles)
		{name = "05_left_console_closeup.png",  tod = 13.5, dome = false, fov = 48.0, m_pos = Vector3(-0.05, 2.84, -3.48), m_at = Vector3(-0.42, 2.31, -3.67)},
		{name = "06_right_console_closeup.png", tod = 13.5, dome = false, fov = 48.0, m_pos = Vector3( 0.05, 2.84, -3.48), m_at = Vector3( 0.42, 2.31, -3.65)},
		# Nose gunner/WSO cockpit & rear troop cabin
		{name = "07_gunner_cockpit.png",       tod = 13.5, dome = false, fov = 62.0, m_pos = Vector3(0.18, 2.16, -4.98), m_at = Vector3(0.0, 1.74, -5.85)},
		{name = "08_troop_cabin.png",          tod = 13.5, dome = false, fov = 68.0, m_pos = Vector3(-0.34, 2.02, -1.85), m_at = Vector3(0.15, 1.56, 0.25)},
		# Exterior 3/4 views + gear/turret close-up (heli-space camera)
		{name = "09_ext_front_port.png",       tod = 13.5, dome = false, fov = 52.0, h_pos = Vector3(-11.5, 2.8, -11.5), h_at = Vector3(0.0, 0.8, -1.2)},
		{name = "10_ext_rear_starboard.png",   tod = 13.5, dome = false, fov = 52.0, h_pos = Vector3( 11.5, 3.2,   9.5), h_at = Vector3(0.0, 0.8,  1.0)},
		{name = "11_ext_gear_turret.png",      tod = 13.5, dome = false, fov = 44.0, h_pos = Vector3(-3.8, -0.3, -8.5),  h_at = Vector3(0.0, -0.55, -5.3)},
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
