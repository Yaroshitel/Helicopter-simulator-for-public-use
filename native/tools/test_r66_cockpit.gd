extends SceneTree
## Acceptance, render-budget, Boolean window/interior-hull, sightline,
## UPDATE_ONCE SubViewport, ray-picking, amber night lighting, sim flight &
## Forward+ GPU visual capture suite for the Robinson R66 Turbine (Milestone 4).
##
## Headless check (from native/):
##   Godot_v4.4.1-stable_win64.exe --headless -s tools/test_r66_cockpit.gd
##
## Forward+ GPU screenshot capture (from native/):
##   Godot_v4.4.1-stable_win64.exe --path . -s tools/test_r66_cockpit.gd -- --shot-dir="<dir>"

const GLB_PATH := "res://models/r66.glb"

const MAX_TRIS := 120000
const MIN_REWORK_TRIS := 25000
const MAX_MESH_OBJECTS := 220
const MAX_MATERIALS := 22
const MAX_RAW_TEXELS := 32000000
const MAX_VRAM_MB := 180.0
const MAX_GLB_BYTES := 35 * 1024 * 1024

const REQ_GLB_NODES := [
	"Fuselage", "R66_MainHull", "R66_InteriorHull", "R66_FrameJambs",
	"R66_CanopyGlass_L", "R66_CanopyGlass_R",
	"R66_WindowGlass_FL_Up", "R66_WindowGlass_FL_Lo",
	"R66_WindowGlass_FR_Up", "R66_WindowGlass_FR_Lo",
	"R66_WindowGlass_RL_Up", "R66_WindowGlass_RL_Lo",
	"R66_WindowGlass_RR_Up", "R66_WindowGlass_RR_Lo",
	"R66_TailMast", "R66_ExtHardware", "R66_LandingGear",
	"MainRotorHub", "TailRotorHub",
	"R66_PilotCockpit", "R66_Chair_Assembly", "R66_Partition",
	"R66_FrontDashboard", "R66_Pedestal",
	"R66_CyclicPivot", "R66_CollectivePivot", "R66_TwistGripPivot",
	"R66_Pedal_L", "R66_Pedal_R", "R66_CondLever_L", "R66_RotorBrakeT",
	"NavLeft", "NavRight", "NavTail", "StrobeTop", "StrobeBot", "LandingLight",
]

const REQ_HITS := [
	"rbrake", "batt", "mbeacon", "msvc", "mfcL", "mcondL", "mstart", "mgenL", "mhyd",
	"nav", "ldg", "dome", "mMfdL", "cyc", "coll", "twist", "ped", "mAnn",
	"asi", "ai", "alt", "vsi", "tach", "trq", "egt", "eng", "fuel", "oilp", "hyd",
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
	_test_hull_glass_and_sightlines()
	await _test_cockpit_vps_picking_anim_and_lighting()
	_test_sim_idle_and_liftoff()

	if shot_dir != "":
		await _capture_screenshots(shot_dir)

	print("\nR66 COCKPIT TEST FAILS: ", fails)
	quit(1 if fails > 0 else 0)


func _resolve_shot_dir() -> String:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--shot-dir="):
			return a.trim_prefix("--shot-dir=")
		if a.begins_with("--shot="):
			return a.trim_prefix("--shot=").get_base_dir()
	return OS.get_environment("R66_SHOT_DIR")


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
			if d > 0.015 and d <= max_dist and d < best:
				best = d
		i += 3
	return best if best < 1e8 else -1.0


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


func _step_heli(heli: HeliBase, steps: int, dt: float, t0 := 1.0) -> void:
	for i in steps:
		heli.animate(dt, t0 + float(i) * dt)


# ------------------------------------------------------------------------------
# 1. GLB & Forward+ Playable Budgets
# ------------------------------------------------------------------------------

func _test_glb_and_forward_budgets() -> void:
	print("\n=== 1. Robinson R66 GLB Integrity & Forward+ Budgets ===")
	chk(FileAccess.file_exists(GLB_PATH), "r66.glb exists at %s" % GLB_PATH)
	var bytes := FileAccess.get_file_as_bytes(GLB_PATH)
	chk(bytes.size() > 0 and bytes.size() <= MAX_GLB_BYTES,
		"r66.glb size <= 35 MiB (%.2f MiB)" % (float(bytes.size()) / 1048576.0))

	var gltf := GLTFDocument.new()
	var state := GLTFState.new()
	var err := gltf.append_from_buffer(bytes, "", state)
	chk(err == OK, "r66.glb parses cleanly via GLTFDocument (err=%d)" % err)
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

	chk(tex_images.size() >= 6, "r66.glb embeds consolidated PBR textures (count=%d >= 6)" % tex_images.size())
	chk(max_dim >= 1024, "r66.glb includes high-res >= 1024px textures (max_dim=%d)" % max_dim)
	chk(total_texels <= MAX_RAW_TEXELS, "Total raw texels <= 32.0M (got %.2fM)" % (float(total_texels) / 1e6))
	chk(est_vram_mb <= MAX_VRAM_MB, "Estimated RGBA8+mip VRAM <= %.0f MB (got %.2f MB)" % [MAX_VRAM_MB, est_vram_mb])

	var glb_scene := gltf.generate_scene(state) as Node3D
	chk(glb_scene != null, "GLTFDocument.generate_scene() returns Node3D")
	if glb_scene != null:
		var glb_meshes: Array = []
		_collect_meshes(glb_scene, glb_meshes)
		var total_tris := 0
		var unique_mats := {}
		var bad_names := []
		for m in glb_meshes:
			var mi := m as MeshInstance3D
			var ln := mi.name.to_lower()
			if ln.contains("seat") or ln.contains("bulkhead"):
				bad_names.append(mi.name)
			total_tris += _count_mesh_tris(mi.mesh)
			if mi.mesh != null:
				for s in mi.mesh.get_surface_count():
					var mat := mi.mesh.surface_get_material(s)
					if mat != null:
						unique_mats[mat.get_rid()] = mat.resource_name

		print("  TELEMETRY glb_tris=%d, mesh_objs=%d, unique_mats=%d" % [total_tris, glb_meshes.size(), unique_mats.size()])
		chk(total_tris >= MIN_REWORK_TRIS and total_tris <= MAX_TRIS,
			"Triangle count in [%d, %d] (got %d)" % [MIN_REWORK_TRIS, MAX_TRIS, total_tris])
		chk(glb_meshes.size() <= MAX_MESH_OBJECTS,
			"GLB mesh objects <= %d (got %d)" % [MAX_MESH_OBJECTS, glb_meshes.size()])
		chk(unique_mats.size() <= MAX_MATERIALS,
			"GLB unique materials <= %d (got %d)" % [MAX_MATERIALS, unique_mats.size()])
		chk(bad_names.is_empty(), "No mesh names contain 'seat' or 'bulkhead' (%s)" % str(bad_names))

		var missing := []
		for req in REQ_GLB_NODES:
			if _find_exact_or_gltf(glb_scene, req) == null:
				missing.append(req)
		chk(missing.is_empty(), "All required GLB nodes present" + ("" if missing.is_empty() else " (missing: %s)" % str(missing)))

		var gear := _find_exact_or_gltf(glb_scene, "R66_LandingGear") as MeshInstance3D
		if gear != null and gear.mesh != null:
			var min_y := 1e9
			for v in gear.mesh.get_faces():
				min_y = minf(min_y, v.y)
			chk(absf(min_y) < 0.04, "Fixed skids bottom touches ground Z=0 in Blender / Y=0 in GLB (got min_y=%.3f)" % min_y)

		glb_scene.free()


# ------------------------------------------------------------------------------
# 2. Hull, InteriorHull, Glass Re-Overrides, Zero Fallbacks & Sightlines
# ------------------------------------------------------------------------------

func _test_hull_glass_and_sightlines() -> void:
	print("\n=== 2. R66 Glass Overrides, InteriorHull & Sightlines ===")
	var sim := Sim.new("r66")
	var heli := GlbHeli.new(sim)
	root.add_child(heli)
	sim.reset()
	_step_heli(heli, 2, 0.05, 1.0)
	heli.redraw_panels()

	var int_hull := _find_exact_or_gltf(heli.model, "R66_InteriorHull") as MeshInstance3D
	chk(int_hull != null and int_hull.is_visible_in_tree(), "R66_InteriorHull present and visible")
	if int_hull != null:
		var imat := int_hull.get_active_material(0)
		if imat is StandardMaterial3D:
			var std := imat as StandardMaterial3D
			chk(std.cull_mode == BaseMaterial3D.CULL_BACK and std.transparency == BaseMaterial3D.TRANSPARENCY_DISABLED,
				"R66_InteriorHull is opaque CULL_BACK")
		chk(int_hull.cast_shadow != GeometryInstance3D.SHADOW_CASTING_SETTING_OFF,
			"R66_InteriorHull casts shadows")

	var chairs := _find_exact_or_gltf(heli.model, "R66_Chair_Assembly") as MeshInstance3D
	var part := _find_exact_or_gltf(heli.model, "R66_Partition") as MeshInstance3D
	chk(chairs != null and chairs.is_visible_in_tree(), "5-seat R66_Chair_Assembly visible (not hidden)")
	chk(part != null and part.is_visible_in_tree(), "Aft R66_Partition firewall visible (not hidden)")

	var hit_nodes := {}
	for h in heli.hits:
		hit_nodes[h.node] = true
	var v_blur: Variant = heli.blur
	var v_nav: Variant = heli.navL
	var v_str: Variant = heli.strobeL

	var all_meshes: Array = []
	_collect_meshes(heli, all_meshes)
	var bad_glass := []
	var prim_fallbacks := []
	for m in all_meshes:
		var mi := m as MeshInstance3D
		var ln := mi.name.to_lower()
		if ln.contains("canopyglass") or ln.contains("windowglass") or ln.contains("gaugeglass"):
			var gm := mi.get_active_material(0)
			if gm is StandardMaterial3D:
				var gstd := gm as StandardMaterial3D
				if gstd.albedo_color.a > 0.16 or gstd.roughness > 0.05 or gstd.clearcoat < 0.95 or mi.cast_shadow != GeometryInstance3D.SHADOW_CASTING_SETTING_OFF:
					bad_glass.append("%s(a=%.2f,r=%.2f,cc=%.2f,sh=%d)" % [mi.name, gstd.albedo_color.a, gstd.roughness, gstd.clearcoat, mi.cast_shadow])
		elif mi.mesh is PrimitiveMesh:
			var in_blur: bool = (mi in (v_blur as Array)) if (v_blur is Array) else (mi == v_blur)
			var in_nav: bool = (mi in (v_nav as Array)) if (v_nav is Array) else (mi == v_nav)
			var in_str: bool = (mi in (v_str as Array)) if (v_str is Array) else (mi == v_str)
			var is_panel_quad: bool = (mi.mesh is QuadMesh and mi.material_override in heli.panel_mats)
			var is_small_lens: bool = (mi.material_override == heli.ldg_lens) or (mi.mesh is SphereMesh and (mi.mesh as SphereMesh).radius <= 0.05)
			var is_allowed: bool = is_panel_quad or hit_nodes.has(mi) or in_blur or in_nav or in_str or is_small_lens
			if not is_allowed:
				prim_fallbacks.append("%s(%s)" % [mi.name, mi.mesh.get_class()])

	chk(bad_glass.is_empty(), "All R66 window/canopy/gauge glass re-overridden (alpha<=0.16, rough<=0.05, clearcoat=1.0, shadow=OFF)" + ("" if bad_glass.is_empty() else " (%s)" % str(bad_glass)))
	chk(prim_fallbacks.is_empty(), "Zero legacy PrimitiveMesh fallbacks in R66" + ("" if prim_fallbacks.is_empty() else " (found: %s)" % str(prim_fallbacks)))

	# Unobstructed sightlines from cam_seat() through panoramic bubble windscreen & 4 doors
	var main_hull := _find_exact_or_gltf(heli.model, "R66_MainHull") as MeshInstance3D
	var tub_mesh := _find_exact_or_gltf(heli.model, "R66_CockpitTub") as MeshInstance3D
	var opaque_tris := PackedVector3Array()
	if main_hull != null:
		opaque_tris.append_array(_mesh_tris_in_space(main_hull, _xf_rel(heli.model, main_hull)))
	if int_hull != null:
		opaque_tris.append_array(_mesh_tris_in_space(int_hull, _xf_rel(heli.model, int_hull)))

	var hull_and_tub_tris := PackedVector3Array(opaque_tris)
	if tub_mesh != null:
		hull_and_tub_tris.append_array(_mesh_tris_in_space(tub_mesh, _xf_rel(heli.model, tub_mesh)))

	var eye_m := heli.cam_seat() - Vector3(0.0, heli.model.position.y, 0.0)
	var copilot_eye_m := Vector3(-eye_m.x, eye_m.y, eye_m.z)
	var rays := [
		["Pilot-R-windscreen", eye_m, (Vector3(0.32, 1.50, -3.5) - eye_m).normalized()],
		["Pilot-R-upper-center-150", eye_m, (Vector3(0.12, 1.84, -1.50) - eye_m).normalized()],
		["Pilot-R-upper-outer-150", eye_m, (Vector3(0.28, 1.82, -1.50) - eye_m).normalized()],
		["Pilot-R-upper-center-185", eye_m, (Vector3(0.16, 1.71, -1.85) - eye_m).normalized()],
		["Pilot-R-upper-center-195", eye_m, (Vector3(0.14, 1.62, -1.95) - eye_m).normalized()],
		["Pilot-R-chin-fwd",   eye_m, (Vector3(0.28, 1.32, -3.5) - eye_m).normalized()],
		["Copilot-L-windscreen", copilot_eye_m, (Vector3(-0.32, 1.50, -3.5) - copilot_eye_m).normalized()],
		["Copilot-L-upper-center-150", copilot_eye_m, (Vector3(-0.12, 1.84, -1.50) - copilot_eye_m).normalized()],
		["Copilot-L-upper-center-195", copilot_eye_m, (Vector3(-0.14, 1.62, -1.95) - copilot_eye_m).normalized()],
		["Door-FR", Vector3(0.30, 1.52, -0.82), Vector3(1.0, 0.0, 0.0)],
		["Door-FL", Vector3(-0.30, 1.52, -0.82), Vector3(-1.0, 0.0, 0.0)],
		["Door-RR", Vector3(0.30, 1.52, -0.12), Vector3(1.0, 0.0, 0.0)],
		["Door-RL", Vector3(-0.30, 1.52, -0.12), Vector3(-1.0, 0.0, 0.0)],
	]
	var blocked := []
	for r in rays:
		var tri_set := hull_and_tub_tris if str(r[0]).contains("windscreen") else opaque_tris
		var hit_d := _ray_hits_tris(r[1], r[2], 4.5, tri_set)
		if hit_d > 0.0:
			blocked.append("%s(d=%.2f)" % [str(r[0]), hit_d])
	chk(blocked.is_empty(), "Windscreen (incl. upper-center) & 4-door sightlines unobstructed through Boolean cutouts" + ("" if blocked.is_empty() else " (BLOCKED: %s)" % str(blocked)))

	# Verify ceiling soffit / sun visors / partition never protrude above cabin roof skin
	var main_tris := _mesh_tris_in_space(main_hull, _xf_rel(heli.model, main_hull)) if main_hull != null else PackedVector3Array()
	var int_roof_tris := PackedVector3Array()
	for rname in ["R66_CockpitTub", "R66_SunVisor_L", "R66_SunVisor_R", "R66_Partition"]:
		var rn := _find_exact_or_gltf(heli.model, rname) as MeshInstance3D
		if rn != null:
			int_roof_tris.append_array(_mesh_tris_in_space(rn, _xf_rel(heli.model, rn)))
	var roof_pokes := []
	for rx in [-0.36, -0.20, 0.0, 0.20, 0.36]:
		for rz in [-1.20, -1.00, -0.80, -0.50, -0.20, 0.10, 0.38]:
			var ro := Vector3(rx, 2.60, rz)
			var d_hull := _ray_hits_tris(ro, Vector3.DOWN, 1.5, main_tris)
			var d_int := _ray_hits_tris(ro, Vector3.DOWN, 1.5, int_roof_tris)
			if d_int > 0.0 and (d_hull < 0.0 or d_int <= d_hull + 0.002):
				roof_pokes.append("(x=%.2f,z=%.2f:hull=%.3f,int=%.3f)" % [rx, rz, d_hull, d_int])
	chk(roof_pokes.is_empty(), "No ceiling soffit/visor/partition protrudes above cabin roof" + ("" if roof_pokes.is_empty() else " (%s)" % str(roof_pokes)))

	root.remove_child(heli)
	heli.free()


# ------------------------------------------------------------------------------
# 3. SubViewports, Dirty-Key + MFD Cycling, Picking, Animation & Night Lighting
# ------------------------------------------------------------------------------

func _test_cockpit_vps_picking_anim_and_lighting() -> void:
	print("\n=== 3. R66 SubViewports, Picking, Hardware Animation & Amber Night ===")
	var sim := Sim.new("r66")
	var heli := GlbHeli.new(sim)
	root.add_child(heli)
	sim.reset()
	sim.S.elec = false
	sim.S.batt = false
	sim.S.dome = true
	_step_heli(heli, 3, 0.05, 1.0)
	heli.redraw_panels()

	var vps: Array = []
	_collect_subviewports(heli, vps)
	chk(vps.size() == 2, "R66 uses exactly 2 SubViewports (front_vp + ped_vp, got %d)" % vps.size())
	var bad_vp := 0
	for v in vps:
		var sv := v as SubViewport
		if sv.render_target_update_mode != SubViewport.UPDATE_ONCE or sv.msaa_2d != Viewport.MSAA_2X:
			bad_vp += 1
	chk(bad_vp == 0, "Both R66 SubViewports use UPDATE_ONCE and MSAA_2X")

	chk(heli.panel_mats.size() == 2, "Both panel quads use west_glass_panel.gdshader (%d)" % heli.panel_mats.size())

	# Cold-and-dark lighting & shader invariants across the FULL heli tree BEFORE rendering frames
	var all_omnis: Array = []
	_collect_omnilights(heli, all_omnis)
	var omnis: Array = []
	for l in all_omnis:
		if l != heli.taxi_omni:
			omnis.append(l)
	chk(omnis.size() <= 3 and omnis.size() >= 2, "Full heli tree OmniLight3D count (excl. taxi_omni) in [2, 3] (got %d)" % omnis.size())
	var bad_shadow := 0
	var max_cd_energy := 0.0
	for l in omnis:
		var ol := l as OmniLight3D
		if ol.shadow_enabled:
			bad_shadow += 1
		max_cd_energy = maxf(max_cd_energy, ol.light_energy)
	chk(bad_shadow == 0, "All cockpit OmniLight3Ds are shadowless")
	chk(max_cd_energy <= 0.001, "Cold-and-dark (S.dome=true) full-tree OmniLight3D energy <= 0.001 (got %.4f)" % max_cd_energy)

	var all_heli_meshes: Array = []
	_collect_meshes(heli.model, all_heli_meshes)
	var glass_quads := 0
	var bad_quad_z := []
	var panel_std_mats := {}
	for m in all_heli_meshes:
		var mi := m as MeshInstance3D
		if mi.name.ends_with("_GlassQuad"):
			glass_quads += 1
			if mi.position.z >= 0.0:
				bad_quad_z.append("%s(z=%.4f)" % [mi.name, mi.position.z])
		if mi.mesh != null:
			for s in mi.mesh.get_surface_count():
				var smat := mi.get_active_material(s)
				if smat is StandardMaterial3D and smat.resource_name.contains("CockpitPanels"):
					panel_std_mats[smat] = true
	chk(glass_quads == 2 and bad_quad_z.is_empty(), "Both GlassQuad meshes recessed at z < 0 (%s)" % (str(bad_quad_z) if not bad_quad_z.is_empty() else "ok"))
	chk(panel_std_mats.size() >= 1, "Collected R66_CockpitPanels StandardMaterial3Ds (%d)" % panel_std_mats.size())
	var bad_panel_std := []
	for sm_k in panel_std_mats.keys():
		var sm := sm_k as StandardMaterial3D
		if not sm.emission_enabled or sm.emission_operator != BaseMaterial3D.EMISSION_OP_MULTIPLY or sm.emission_energy_multiplier > 0.001:
			bad_panel_std.append("%s(en=%s,op=%d,e=%.4f)" % [sm.resource_name, str(sm.emission_enabled), sm.emission_operator, sm.emission_energy_multiplier])
	chk(bad_panel_std.is_empty(), "R66_CockpitPanels uses EMISSION_OP_MULTIPLY with <=0.001 energy at cold-and-dark" + ("" if bad_panel_std.is_empty() else " (%s)" % str(bad_panel_std)))

	for pm in heli.panel_mats:
		var shm := pm as ShaderMaterial
		var mb = shm.get_shader_parameter("mfd_brightness")
		var bl = shm.get_shader_parameter("backlight_energy")
		var nt = shm.get_shader_parameter("night_energy")
		chk(mb != null and float(mb) == 0.0, "Cold-and-dark mfd_brightness == 0.0")
		chk(bl != null and nt != null and float(bl) <= 0.001 and float(nt) <= 0.001,
			"Cold-and-dark shader backlight/night_energy <= 0.001")

	var ped_vp := vps[1] as SubViewport if vps[0] == heli.panel_vp else vps[0] as SubViewport
	var ck = heli.ext_ck
	var fk_off := str(ck._last_front_key)
	var pk_off := str(ck._last_ped_key)
	var h_front_off := ""
	var h_ped_off := ""
	if DisplayServer.get_name() != "headless":
		await process_frame
		await process_frame
		h_front_off = _vp_image_hash(heli.panel_vp)
		h_ped_off = _vp_image_hash(ped_vp)

	# Power on + cycle mMfdL across all 4 pages
	sim.S.elec = true
	sim.S.batt = true
	sim.S.svc = true
	sim.S.genL = true
	sim.S.hyd = true
	sim.S.fcock = [true]
	sim.S.cond = [2]
	sim.S.eng = [{"ng": 94.0, "egt": 595.0, "oilP": 58.0, "start": false, "running": true}]
	sim.Om = sim.Om0
	sim.S.mfd_l_page = 0
	_step_heli(heli, 2, 0.05, 1.2)
	heli.redraw_panels()

	var fk_p0 := str(ck._last_front_key)
	var pk_on := str(ck._last_ped_key)
	chk(fk_p0 != "" and fk_p0 != fk_off, "front_vp dirty-key hash updates cleanly when powered on")
	chk(pk_on != "" and pk_on != pk_off, "ped_vp dirty-key hash updates cleanly when avionics powered on")
	chk(heli.panel_vp.render_target_update_mode == SubViewport.UPDATE_ONCE and ped_vp.render_target_update_mode == SubViewport.UPDATE_ONCE,
		"Both SubViewports remain UPDATE_ONCE after dirty-key redraw")

	var page_keys := {fk_p0: true}
	var page_hashes := {}
	if DisplayServer.get_name() != "headless":
		await process_frame
		await process_frame
		var h_front_p0 := _vp_image_hash(heli.panel_vp)
		var h_ped_on := _vp_image_hash(ped_vp)
		chk(h_front_p0 != "" and h_front_p0 != h_front_off, "front_vp rendered pixels update cleanly when powered on")
		chk(h_ped_on != "" and h_ped_on != h_ped_off, "ped_vp rendered pixels update cleanly when avionics powered on")
		page_hashes[h_front_p0] = true

	# Verify dirty-key avoids redundant redraw when idle
	heli.redraw_panels()
	chk(heli.panel_vp.render_target_update_mode == SubViewport.UPDATE_ONCE, "front_vp remains UPDATE_ONCE")

	for pg in [1, 2, 3]:
		sim.S.mfd_l_page = pg
		heli.redraw_panels()
		page_keys[str(ck._last_front_key)] = true
		chk(heli.panel_vp.render_target_update_mode == SubViewport.UPDATE_ONCE, "front_vp scheduled UPDATE_ONCE for page %d" % pg)
		if DisplayServer.get_name() != "headless":
			await process_frame
			await process_frame
			page_hashes[_vp_image_hash(heli.panel_vp)] = true
	chk(page_keys.size() == 4, "mMfdL cycles through 4 distinct front dirty-key states (got %d)" % page_keys.size())
	if DisplayServer.get_name() != "headless":
		chk(page_hashes.size() == 4, "mMfdL cycles through 4 visually distinct G500H TXi pixel renders (got %d)" % page_hashes.size())

	# Catalog & unobstructed cam_seat() picking check
	var cat := Catalog.build(sim)
	var hit_ids := {}
	for h in heli.hits:
		hit_ids[str(h.id)] = true
	var miss_req := []
	for req in REQ_HITS:
		if not hit_ids.has(req) or not cat.has(req):
			miss_req.append(req)
	chk(miss_req.is_empty(), "All required R66 Catalog controls registered in heli.hits" + ("" if miss_req.is_empty() else " (missing: %s)" % str(miss_req)))

	var orphan_hits := []
	for hid in hit_ids.keys():
		if not cat.has(hid) or str(cat[hid].get("n", "")).is_empty() or str(cat[hid].get("d", "")).is_empty():
			orphan_hits.append(hid)
	chk(orphan_hits.is_empty(), "100%% of heli.hits have non-empty Catalog entries" + ("" if orphan_hits.is_empty() else " (%s)" % str(orphan_hits)))

	var eye := heli.cam_seat()
	var blocked_pick := []
	for h in heli.hits:
		var target_local: Vector3 = (h.node as Node3D).global_transform.origin
		var dir: Vector3 = (target_local - eye).normalized()
		var picked := heli.pick(eye, dir, 3.0)
		if picked != str(h.id):
			blocked_pick.append("%s(got=%s)" % [str(h.id), picked])
	chk(blocked_pick.is_empty(), "Every R66 hitbox unobstructedly pickable from cam_seat()" + ("" if blocked_pick.is_empty() else " (%s)" % str(blocked_pick)))

	# Live 3D hardware animation check
	var cyc_n := _find_exact_or_gltf(heli, "R66_CyclicPivot")
	var coll_n := _find_exact_or_gltf(heli, "R66_CollectivePivot")
	var twist_n := _find_exact_or_gltf(heli, "R66_TwistGripPivot")
	var ped_l := _find_exact_or_gltf(heli, "R66_Pedal_L")
	var cond_n := _find_exact_or_gltf(heli, "R66_CondLever_L")
	var rbrk_n := _find_exact_or_gltf(heli, "R66_RotorBrakeT")
	var sw_batt := _find_exact_or_gltf(heli, "R66_Sw_batt")
	var xf0 := [cyc_n.transform, coll_n.transform, twist_n.transform, ped_l.transform, cond_n.transform, rbrk_n.transform, sw_batt.transform]

	sim.C.cx = 0.8
	sim.C.cy = -0.7
	sim.C.coll = 0.9
	sim.S.twist = 0.85
	sim.C.ped = 0.9
	sim.S.cond[0] = 0
	sim.S.rbrake = false
	sim.S.batt = false
	_step_heli(heli, 2, 0.05, 1.5)
	var moved := (
		not cyc_n.transform.is_equal_approx(xf0[0])
		and not coll_n.transform.is_equal_approx(xf0[1])
		and not twist_n.transform.is_equal_approx(xf0[2])
		and not ped_l.transform.is_equal_approx(xf0[3])
		and not cond_n.transform.is_equal_approx(xf0[4])
		and not rbrk_n.transform.is_equal_approx(xf0[5])
		and not sw_batt.transform.is_equal_approx(xf0[6])
	)
	chk(moved, "Live 3D hardware (T-bar cyclic, collective, twist, pedals, cond lever, rotor brake, switches) animates")

	# Night powered warm amber lighting bounds
	sim.S.elec = true
	sim.S.batt = true
	sim.S.dome = true
	sim.S.night = true
	_step_heli(heli, 2, 0.05, 1.8)
	var pe := heli.ck_panel_light.light_energy
	var fe := heli.ck_fill_light.light_energy
	var de := heli.dome_light.light_energy
	var col_ok := heli.ck_panel_light.light_color.r > heli.ck_panel_light.light_color.g and heli.ck_panel_light.light_color.g > heli.ck_panel_light.light_color.b
	chk(col_ok and pe > 0.05 and pe < 0.45 and fe > 0.03 and fe <= 0.06 and de > 0.05 and de < 0.55,
		"Warm amber night lighting calibrated without blowout (panel=%.2f, fill=%.2f, dome=%.2f)" % [pe, fe, de])
	var fmat := heli.panel_mats[0] as ShaderMaterial
	chk(float(fmat.get_shader_parameter("night_energy")) > 0.25 and float(fmat.get_shader_parameter("mfd_brightness")) < 0.65,
		"Night shader dims MFD and drives warm amber markings")
	var night_std_ok := true
	for sm_k in panel_std_mats.keys():
		var sm := sm_k as StandardMaterial3D
		if sm.emission_energy_multiplier < 0.15 or sm.emission_energy_multiplier > 0.80:
			night_std_ok = false
	chk(night_std_ok, "R66_CockpitPanels warm amber night emission active without blowout")

	root.remove_child(heli)
	heli.free()


# ------------------------------------------------------------------------------
# 4. Sim Hover & Liftoff
# ------------------------------------------------------------------------------

func _test_sim_idle_and_liftoff() -> void:
	print("\n=== 4. R66 Sim Idle & Liftoff Stability ===")
	var sim := Sim.new("r66")
	sim.quick()
	sim.S.twist = 1.0
	var y0: float = sim.p.y
	var dt := 1.0 / 240.0
	for i in int(4.0 * 240):
		sim.C.coll = clampf(float(sim.C.coll) + 0.25 / 240.0, 0.0, 0.64)
		sim.C.ped = -0.25
		sim.step(dt)
	chk(not is_nan(sim.p.y) and sim.agl > 0.4,
		"R66 achieves stable powered liftoff (agl=%.2f m, vy=%.2f)" % [sim.agl, sim.v.y])


# ------------------------------------------------------------------------------
# 5. Forward+ 1600x900 Visual Screenshot Capture
# ------------------------------------------------------------------------------

func _capture_screenshots(shot_dir: String) -> void:
	if DisplayServer.get_name() == "headless":
		print("\nSkipping GPU screenshot capture in headless mode (shot_dir=%s)" % shot_dir)
		return
	print("\n=== 5. Forward+ Visual Screenshot Capture -> %s ===" % shot_dir)
	DirAccess.make_dir_recursive_absolute(shot_dir)

	var env := Environment.new()
	env.background_mode = Environment.BG_SKY
	var sky := Sky.new()
	var smat := ProceduralSkyMaterial.new()
	smat.sky_top_color = Color("2a5a92")
	smat.sky_horizon_color = Color("b8cce0")
	sky.sky_material = smat
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.ambient_light_energy = 0.55

	var we := WorldEnvironment.new()
	we.environment = env
	root.add_child(we)

	var sun := DirectionalLight3D.new()
	sun.name = "Sun"
	sun.light_energy = 2.2
	sun.rotation_degrees = Vector3(-42.0, 38.0, 0.0)
	root.add_child(sun)

	var sim := Sim.new("r66")
	var heli := GlbHeli.new(sim)
	root.add_child(heli)
	sim.quick()
	sim.S.elec = true
	sim.S.batt = true
	sim.S.svc = true
	sim.S.genL = true
	sim.S.hyd = true
	sim.S.fcock = [true]
	sim.S.cond = [2]
	sim.S.twist = 1.0
	sim.S.eng = [{"ng": 96.0, "egt": 612.0, "oilP": 58.0, "start": false, "running": true}]
	sim.Om = sim.Om0
	sim.p.y = 380.0
	sim.v = Vector3(0.0, 1.8, -40.0)
	sim.S.trq = 0.62
	sim.S.mfd_l_page = 0

	var cam := Camera3D.new()
	cam.fov = 62.0
	cam.near = 0.04
	cam.current = true
	root.add_child(cam)
	root.get_viewport().size = Vector2i(1600, 900)

	var front_a := _find_exact_or_gltf(heli, "R66_PanelAnchor_Front")
	var ped_a := _find_exact_or_gltf(heli, "R66_PanelAnchor_Pedestal")
	var eye_g := heli.global_transform * heli.cam_seat()

	var snap := func(fname: String, pos: Vector3, look_at_p: Vector3, fov_v: float) -> void:
		cam.fov = fov_v
		cam.global_position = pos
		cam.look_at(look_at_p, Vector3.UP)
		_step_heli(heli, 2, 0.03, 2.0)
		heli.redraw_panels()
		await process_frame
		await process_frame
		await process_frame
		var img := root.get_viewport().get_texture().get_image()
		var path := shot_dir.path_join(fname)
		img.save_png(path)
		print("  SHOT ", path)

	# 1. Pilot Day
	await snap.call("01_pilot_day.png", eye_g, front_a.global_position + Vector3(-0.04, -0.02, 0.0), 66.0)

	# 2. G500H TXi PFD + Standby Closeup
	await snap.call("02_g500h_pfd_closeup.png", front_a.global_transform * Vector3(0.02, 0.01, 0.44), front_a.global_position, 44.0)

	# 3. G500H TXi RR300 Engine Page 2 Closeup
	sim.S.mfd_l_page = 2
	await snap.call("03_g500h_eng_page2.png", front_a.global_transform * Vector3(-0.15, 0.02, 0.34), front_a.global_transform * Vector3(-0.155, 0.02, 0.0), 40.0)

	# 4. Pedestal Avionics Stack + Condition Lever + Rotor Brake Closeup
	await snap.call("04_pedestal_closeup.png", ped_a.global_transform * Vector3(0.08, 0.02, 0.40), ped_a.global_position, 46.0)

	# 5. Pilot Night (warm amber lighting, low sun)
	sim.S.mfd_l_page = 0
	sim.S.night = true
	sim.S.dome = true
	sun.light_energy = 0.05
	env.ambient_light_energy = 0.05
	smat.sky_top_color = Color("040812")
	smat.sky_horizon_color = Color("0c1424")
	await snap.call("05_pilot_night.png", eye_g, front_a.global_position + Vector3(-0.02, -0.04, 0.0), 66.0)

	# Restore Day for Cabin & Exterior views
	sim.S.night = false
	sim.S.dome = false
	sun.light_energy = 2.2
	env.ambient_light_energy = 0.55
	smat.sky_top_color = Color("2a5a92")
	smat.sky_horizon_color = Color("b8cce0")

	# 6. 5-Seat Tan Saddle-Leather Cabin & Aft Firewall
	await snap.call("06_cabin_5seat_tan.png", Vector3(0.32, 0.56, -1.25), Vector3(0.0, 0.18, -0.10), 68.0)

	# 7. Exterior Front 3/4
	await snap.call("07_exterior_front_34.png", Vector3(4.2, 1.5, -5.2), Vector3(0.0, 0.25, -0.2), 42.0)

	# 8. Exterior Rear 3/4
	await snap.call("08_exterior_rear_34.png", Vector3(-4.6, 1.8, 4.8), Vector3(0.0, 0.35, 1.4), 42.0)

	root.remove_child(cam)
	cam.free()
	root.remove_child(heli)
	heli.free()
	root.remove_child(sun)
	sun.free()
	root.remove_child(we)
	we.free()
