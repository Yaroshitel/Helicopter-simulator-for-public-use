extends SceneTree
## Black-box acceptance, render-budget, avionics, ray-picking, NVG lighting & visual-capture suite
## for the Mil Mi-35M Hind-E overhaul (SPEC.md §5.4 & §7).
##
## Headless check (from native/):
##   Godot_v4.4.1-stable_win64.exe --headless -s tools/test_mi35_cockpit.gd
##
## Forward+ GPU screenshot capture (non-headless, from native/):
##   Godot_v4.4.1-stable_win64.exe --path . -s tools/test_mi35_cockpit.gd -- --shot-dir="<temp_dir>"
##   (or set environment variable MI35_SHOT_DIR="<temp_dir>")

const Mi35CockpitCls := preload("res://scripts/mi35_cockpit.gd")
const Mi35PanelsCls := preload("res://scripts/mi35_panels.gd")

const GLB_PATH := "res://models/mi35.glb"

# Forward+ Playable Budgets (SPEC.md §5.3 & §7)
const MAX_TRIS := 120000
const MIN_REWORK_TRIS := 25000
const MAX_MESH_OBJECTS := 220
const MAX_MATERIALS := 22
const MAX_RAW_TEXELS := 32000000
const MAX_VRAM_MB := 180.0
const MAX_GLB_BYTES := 35 * 1024 * 1024

const REQ_EXT_NODES := [
	"Fuselage", "MainRotorHub", "TailRotorHub",
	"Mi35_TurretYaw", "Mi35_TurretPitch", "Mi35_TurretBarrels",
	"GearNose", "GearLeft", "GearRight",
	"Mi35_GearDoor_Nose", "Mi35_GearDoor_Left", "Mi35_GearDoor_Right",
	"Mi35_GunnerCockpit", "Mi35_ArmoredChair_Gunner", "Mi35_TroopCabin",
	"NavLeft", "NavRight", "NavTail", "StrobeTop", "StrobeBot", "LandingLight",
]

const REQ_CK_NODES := [
	"Mi35_PilotCockpit", "Mi35ArmoredBow",
	"Mi35_PanelAnchor_Front", "Mi35_PanelAnchor_Gear", "Mi35_PanelAnchor_Left", "Mi35_PanelAnchor_Right", "Mi35_PanelAnchor_Overhead",
	"Mi35_CyclicPivot", "Mi35_CollectivePivot", "Mi35_TwistGripPivot",
	"Mi35_Pedal_L", "Mi35_Pedal_R",
	"Mi35_CondLever_L", "Mi35_CondLever_R",
	"Mi35_RotorBrakeLever", "Mi35_ParkBrakeLever", "Mi35_StartSelKnob", "Mi35_GearLever",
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
	_test_cockpit_avionics_colors_and_rivets()
	await _test_catalog_picking_and_mfd_cycling()
	await _test_retractable_landing_gear()
	_test_nvg_night_lighting_bounds()

	if shot_dir != "":
		await _capture_screenshots(shot_dir)

	print("\nMI35 COCKPIT TEST FAILS: ", fails)
	quit(1 if fails > 0 else 0)


func _resolve_shot_dir() -> String:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--shot-dir="):
			return a.trim_prefix("--shot-dir=")
		if a.begins_with("--shot="):
			return a.trim_prefix("--shot=").get_base_dir()
	return OS.get_environment("MI35_SHOT_DIR")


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


func _is_turquoise_color(c: Color) -> bool:
	# Flags Soviet #2b7f7c / #3b676b / teal-cyan frame hues (high G & B relative to R)
	return c.g >= 0.28 and c.b >= 0.26 and c.g > c.r * 1.45 and c.b > c.r * 1.40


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


func _collect_mesh_points_in_space(mi: MeshInstance3D, xf: Transform3D, out: PackedVector3Array) -> void:
	if mi == null or mi.mesh == null:
		return
	var faces := mi.mesh.get_faces()
	if not faces.is_empty():
		for v in faces:
			out.append(xf * v)
		return
	var ab := mi.mesh.get_aabb()
	for ix in 2:
		for iy in 2:
			for iz in 2:
				out.append(xf * (ab.position + Vector3(ab.size.x * ix, ab.size.y * iy, ab.size.z * iz)))


func _node_aabb_in_model(model_root: Node3D, node: Node3D, prefer_wheel: bool = false) -> AABB:
	var meshes: Array = []
	_collect_meshes(node, meshes)
	var target_meshes: Array = []
	if prefer_wheel:
		for m in meshes:
			var nm := (m as Node).name.to_lower()
			if "wheel" in nm or "tire" in nm:
				target_meshes.append(m)
	if target_meshes.is_empty():
		target_meshes = meshes
	var pts := PackedVector3Array()
	for m in target_meshes:
		var mi := m as MeshInstance3D
		if mi.visible and mi.mesh != null:
			_collect_mesh_points_in_space(mi, _xf_rel(model_root, mi), pts)
	if pts.is_empty():
		return AABB(_xf_rel(model_root, node).origin, Vector3.ZERO)
	var mn := pts[0]
	var mx := pts[0]
	for p in pts:
		mn = mn.min(p)
		mx = mx.max(p)
	return AABB(mn, mx - mn)


func _get_panel_state(ck_obj: Object, key: String) -> Dictionary:
	if ck_obj == null:
		return {}
	if "_panel_vps" in ck_obj and ck_obj._panel_vps is Dictionary and ck_obj._panel_vps.has(key):
		var pd: Dictionary = ck_obj._panel_vps[key]
		return {vp = pd.get("vp"), key = str(pd.get("last_hash", ""))}
	if key == "gear" and "gear_vp" in ck_obj and ck_obj.gear_vp != null:
		var gk := str(ck_obj._last_gear_key) if "_last_gear_key" in ck_obj else ""
		return {vp = ck_obj.gear_vp, key = gk}
	return {}


# ------------------------------------------------------------------------------
# 1. GLB & Forward+ Budgets
# ------------------------------------------------------------------------------

func _test_glb_and_forward_budgets() -> void:
	print("\n=== 1. Mi-35M GLB Integrity & Forward+ Budgets ===")
	chk(FileAccess.file_exists(GLB_PATH), "mi35.glb exists at %s" % GLB_PATH)
	var bytes := FileAccess.get_file_as_bytes(GLB_PATH)
	chk(bytes.size() > 0 and bytes.size() <= MAX_GLB_BYTES,
		"mi35.glb size <= 35 MiB (%.2f MiB)" % (float(bytes.size()) / 1048576.0))

	var gltf := GLTFDocument.new()
	var state := GLTFState.new()
	var err := gltf.append_from_buffer(bytes, "", state)
	chk(err == OK, "mi35.glb parses cleanly via GLTFDocument (err=%d)" % err)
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

	chk(tex_images.size() >= 3, "mi35.glb embeds PBR textures (count=%d >= 3)" % tex_images.size())
	chk(max_dim >= 1024, "mi35.glb includes high-res >= 1024px textures (max_dim=%d)" % max_dim)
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

		var missing_ext: Array = []
		for en in REQ_EXT_NODES + REQ_CK_NODES:
			if _find_exact_or_gltf(glb_scene, en) == null:
				missing_ext.append(en)
		chk(missing_ext.is_empty(), "All required Mi-35M exterior & cockpit nodes present in GLB%s" % [
			"" if missing_ext.is_empty() else " (MISSING: %s)" % str(missing_ext)
		])
		glb_scene.free()


# ------------------------------------------------------------------------------
# 2. Cockpit, Avionics, Zero-Turquoise Colors & Bow Rivets
# ------------------------------------------------------------------------------

func _test_cockpit_avionics_colors_and_rivets() -> void:
	print("\n=== 2. Mi-35M Cockpit, Avionics, Zero-Turquoise & Bow Rivets ===")
	var sim := Sim.new("mi35")
	var heli := GlbHeli.new(sim)
	root.add_child(heli)
	heli.animate(0.016, 1.0)
	heli.redraw_panels()

	chk(heli.mi35_ck != null, "GlbHeli instantiates Mi35Cockpit on mi35")
	var ck_root := _find_exact_or_gltf(heli.model, "Mi35_PilotCockpit")
	var bow_root := _find_exact_or_gltf(heli.model, "Mi35ArmoredBow")
	chk(ck_root != null and bow_root != null, "Mi35_PilotCockpit and Mi35ArmoredBow present on live mi35")

	# SubViewports: == 5 (<= 5), all UPDATE_ONCE (never UPDATE_ALWAYS)
	var vps: Array = []
	_collect_subviewports(heli, vps)
	chk(vps.size() == 5, "Mi-35M SubViewport count == 5 (<= 5, got %d)" % vps.size())
	chk(not _get_panel_state(heli.mi35_ck, "gear").is_empty(), "Mi35Cockpit registers Mi35GearSubPanel ('gear') SubViewport")
	var bad_vp_modes := 0
	var bad_vp_tex := 0
	for v in vps:
		var sv := v as SubViewport
		if sv.render_target_update_mode != SubViewport.UPDATE_ONCE:
			bad_vp_modes += 1
		if sv.size.x <= 0 or sv.size.y <= 0 or sv.get_texture() == null or sv.get_child_count() == 0:
			bad_vp_tex += 1
	chk(bad_vp_modes == 0, "All Mi-35M SubViewports use SubViewport.UPDATE_ONCE (never UPDATE_ALWAYS)")
	chk(bad_vp_tex == 0, "All Mi-35M SubViewports have valid size, children, and texture")

	# Lights: inspect FULL heli tree (excluding only exterior taxi_omni) -> <= 3 shadowless cockpit OmniLight3Ds
	var all_omnis: Array = []
	_collect_omnilights(heli, all_omnis)
	var cockpit_omnis: Array = []
	var ck_shadow_lights := 0
	for ol in all_omnis:
		var o := ol as OmniLight3D
		if o == heli.taxi_omni:
			continue
		cockpit_omnis.append(o)
		if o.shadow_enabled:
			ck_shadow_lights += 1
	chk(cockpit_omnis.size() >= 1 and cockpit_omnis.size() <= 3,
		"Full heli tree cockpit OmniLight3D count <= 3 (got %d, excl. taxi_omni)" % cockpit_omnis.size())
	chk(ck_shadow_lights == 0, "All cockpit OmniLight3Ds across heli tree are shadowless (shadowed=%d)" % ck_shadow_lights)

	# Zero turquoise (#2b7f7c) panel/frame colors; dark matte grey/charcoal frames + matte-black subpanels
	var ch_lin := Mi35PanelsCls.COLOR_CHARCOAL.srgb_to_linear()
	var sp_lin := Mi35PanelsCls.COLOR_SUBPANEL.srgb_to_linear()
	chk(not _is_turquoise_color(Mi35PanelsCls.COLOR_CHARCOAL) and ch_lin.get_luminance() < 0.03 and absf(Mi35PanelsCls.COLOR_CHARCOAL.b - Mi35PanelsCls.COLOR_CHARCOAL.r) < 0.08,
		"Mi35Panels.COLOR_CHARCOAL is dark matte grey/charcoal (sRGB=%s, lin_lum=%.4f)" % [str(Mi35PanelsCls.COLOR_CHARCOAL), ch_lin.get_luminance()])
	chk(not _is_turquoise_color(Mi35PanelsCls.COLOR_SUBPANEL) and sp_lin.get_luminance() < 0.015 and Mi35PanelsCls.COLOR_SUBPANEL.v < 0.15,
		"Mi35Panels.COLOR_SUBPANEL is matte black (sRGB=%s, lin_lum=%.4f)" % [str(Mi35PanelsCls.COLOR_SUBPANEL), sp_lin.get_luminance()])

	var sh_src := FileAccess.get_file_as_string("res://shaders/cockpit/mi35_panel.gdshader")
	chk(not sh_src.is_empty() and "night_nvg_energy" in sh_src and not ("teal_mask" in sh_src),
		"mi35_panel.gdshader has NVG uniforms and zero Soviet teal_mask classification")

	var turq_hits: Array = []
	var seen_mats := {}
	var inspect_roots := [ck_root, bow_root, _find_exact_or_gltf(heli.model, "Mi35_GunnerCockpit"), _find_exact_or_gltf(heli.model, "Mi35_TroopCabin")]
	var saw_dark_struct := false
	for rnode in inspect_roots:
		if rnode == null:
			continue
		var meshes: Array = []
		_collect_meshes(rnode, meshes)
		for m in meshes:
			var mi := m as MeshInstance3D
			if "Glass" in mi.name or "Combiner" in mi.name or "Reticle" in mi.name or "Lamp" in mi.name or "Visor" in mi.name or "DomeLens" in mi.name:
				continue
			var mats: Array = []
			if mi.material_override != null:
				mats.append(mi.material_override)
			elif mi.mesh != null:
				for si in mi.mesh.get_surface_count():
					var sm := mi.mesh.surface_get_material(si)
					if sm != null:
						mats.append(sm)
			for mat in mats:
				if seen_mats.has(mat.get_instance_id()):
					continue
				seen_mats[mat.get_instance_id()] = true
				if mat is StandardMaterial3D:
					var std := mat as StandardMaterial3D
					if std.transparency != BaseMaterial3D.TRANSPARENCY_DISABLED:
						continue
					if _is_turquoise_color(std.albedo_color):
						turq_hits.append("%s:albedo=%s" % [mi.name, str(std.albedo_color)])
					if "Mi35_CockpitStruct" in std.resource_name or "Mi35_CockpitPanels" in std.resource_name:
						if std.albedo_texture != null:
							var img := std.albedo_texture.get_image()
							if img != null and not img.is_empty():
								var iw := img.get_width()
								var ih := img.get_height()
								var avg := Color(0, 0, 0, 0)
								var n_s := 0
								var turq_px := 0
								for sy in range(8, ih, maxi(1, ih / 16)):
									for sx in range(8, iw, maxi(1, iw / 16)):
										var px := img.get_pixel(sx, sy)
										avg += px
										n_s += 1
										if _is_turquoise_color(px):
											turq_px += 1
								if n_s > 0:
									avg /= float(n_s)
									if turq_px > n_s / 10 or _is_turquoise_color(avg):
										turq_hits.append("%s:tex_avg=%s(turq=%d/%d)" % [std.resource_name, str(avg), turq_px, n_s])
									if "Mi35_CockpitStruct" in std.resource_name and avg.get_luminance() < 0.12:
										saw_dark_struct = true
									if "Mi35_CockpitPanels" in std.resource_name and avg.get_luminance() < 0.12:
										saw_dark_struct = true
				elif mat is ShaderMaterial:
					var shm := mat as ShaderMaterial
					var ac = shm.get_shader_parameter("albedo_color")
					if ac is Color and _is_turquoise_color(ac):
						turq_hits.append("%s:shader_albedo=%s" % [mi.name, str(ac)])
	chk(turq_hits.is_empty(), "ZERO turquoise (#2b7f7c) frame/panel material colors in Mi-35M cockpit/cabin%s" % [
		"" if turq_hits.is_empty() else " (FOUND: %s)" % str(turq_hits)
	])
	chk(saw_dark_struct, "Mi35_CockpitStruct / Mi35_CockpitPanels verified dark matte grey/charcoal & black")

	# Mi35_BowRivets bounds & dark non-blowout material
	var rivets_mmi := _find_exact_or_gltf(heli.model, "Mi35_BowRivets") as MultiMeshInstance3D
	chk(rivets_mmi != null and rivets_mmi.multimesh != null, "Mi35_BowRivets MultiMeshInstance3D present")
	if rivets_mmi != null and rivets_mmi.multimesh != null:
		var mm := rivets_mmi.multimesh
		var sph := mm.mesh as SphereMesh
		chk(sph != null and sph.radius <= 0.0025 and sph.height <= 0.0035,
			"Mi35_BowRivets uses low-profile flush rivet proportions (r=%.4fm, h=%.4fm)" % [
				sph.radius if sph else -1.0, sph.height if sph else -1.0
			])
		chk(mm.instance_count >= 20, "Mi35_BowRivets instance count >= 20 (got %d)" % mm.instance_count)

		var rmat := rivets_mmi.material_override as ShaderMaterial
		var rcol: Variant = rmat.get_shader_parameter("albedo_color") if rmat != null else null
		var rbounce: Variant = rmat.get_shader_parameter("bounce_lift") if rmat != null else null
		var rlum := (rcol as Color).srgb_to_linear().get_luminance() if rcol is Color else 1.0
		chk(rmat != null and rcol is Color and rlum < 0.06 and float(rbounce) <= 0.01,
			"Mi35_BowRivets uses dark charcoal metal shader without white bounce blowout (lin_lum=%.4f, bounce=%.2f)" % [rlum, float(rbounce) if rbounce != null else -1.0])

		# Verify 0 rivets buried inside Mi35ArmoredBow beam inner AABBs
		var bow_beams: Array = []
		if bow_root != null:
			var bmeshes: Array = []
			_collect_meshes(bow_root, bmeshes)
			for bm in bmeshes:
				var bmi := bm as MeshInstance3D
				if not bmi.visible or bmi.mesh == null:
					continue
				var ab := bmi.mesh.get_aabb()
				if ab.size.x >= 0.03 and ab.size.y >= 0.03 and ab.size.z >= 0.03:
					var xf_b := _xf_rel(heli.model, bmi)
					bow_beams.append({xf_inv = xf_b.affine_inverse(), half = ab.size * 0.5, center = ab.get_center()})
		chk(bow_beams.size() >= 6, "Located Mi35ArmoredBow beam AABBs (count=%d >= 6)" % bow_beams.size())
		var xf_mmi := _xf_rel(heli.model, rivets_mmi)
		var buried := 0
		for i in mm.instance_count:
			var pt_m := xf_mmi * mm.get_instance_transform(i).origin
			for bb in bow_beams:
				var lp: Vector3 = (bb.xf_inv as Transform3D) * pt_m - (bb.center as Vector3)
				var h: Vector3 = bb.half
				if absf(lp.x) < h.x * 0.90 and absf(lp.y) < h.y * 0.90 and absf(lp.z) < h.z * 0.90:
					buried += 1
					break
		chk(buried == 0, "Mi35_BowRivets has 0 buried rivets inside Mi35ArmoredBow beams (buried=%d)" % buried)

	root.remove_child(heli)
	heli.free()


# ------------------------------------------------------------------------------
# 3. Catalog Integrity, Unobstructed Ray-Picking & MFD Cycling
# ------------------------------------------------------------------------------

func _test_catalog_picking_and_mfd_cycling() -> void:
	print("\n=== 3. Mi-35M Catalog, Ray-Picking & MFD SubViewport Cycling ===")
	var sim := Sim.new("mi35")
	var heli := GlbHeli.new(sim)
	root.add_child(heli)
	heli.animate(0.016, 0.0)
	heli.redraw_panels()

	var ctrl := Catalog.build(sim)
	chk(ctrl.has("mGear") and ctrl.mGear.has("a") and ctrl.mGear.a is Callable, "Catalog.build('mi35') includes actionable mGear")
	chk(ctrl.has("mMfdL") and ctrl.has("mMfdR"), "Catalog.build('mi35') includes mMfdL and mMfdR")

	var hmap := _hit_map(heli)
	chk(hmap.has("mGear"), "Mi35 hits include mGear")
	chk(hmap.has("mMfdL") and hmap.has("mMfdR"), "Mi35 hits include mMfdL and mMfdR")

	# Every interactive control in Catalog.build(sim) (has .a, plus cyc/coll/twist/ped) must exist & be pickable
	var req_pick_cids: Array = ["cyc", "coll", "twist", "ped"]
	for k in ctrl:
		if ctrl[k].has("a") and not (str(k) in req_pick_cids):
			req_pick_cids.append(str(k))

	var missing_hits: Array = []
	for cid in req_pick_cids:
		if not hmap.has(cid):
			missing_hits.append(cid)
	chk(missing_hits.is_empty(), "All %d Catalog cockpit controls present in heli.hits%s" % [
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
				var p_l: Vector3 = n.global_transform * Vector3(-float(h.size.x) * 0.48, float(h.size.y) * 0.45, 0.0)
				var p_r: Vector3 = n.global_transform * Vector3( float(h.size.x) * 0.48, float(h.size.y) * 0.45, 0.0)
				var pick_l := heli.pick(cam_p, (p_l - cam_p).normalized(), maxd)
				var pick_r := heli.pick(cam_p, (p_r - cam_p).normalized(), maxd)
				if pick_l == "ped" and pick_r == "ped":
					any_ok = true
					break
				last_pick = "L:%s,R:%s" % [pick_l, pick_r]
		if not any_ok:
			blocked.append("%s(hit:%s)" % [cid, last_pick])
	chk(blocked.is_empty(), "All %d Catalog cockpit controls unobstructed to cam_seat() ray-picking%s" % [
		req_pick_cids.size(), "" if blocked.is_empty() else " (BLOCKED: %s)" % str(blocked)
	])
	var mgear_unblocked := hmap.has("mGear")
	for b_entry in blocked:
		if str(b_entry).begins_with("mGear("):
			mgear_unblocked = false
	chk(mgear_unblocked, "mGear hitbox is unobstructed to cam_seat() ray-picking")

	# Reverse heli.hits -> Catalog completeness check (every hitbox ID must have non-empty Catalog entry)
	var missing_tips: Array = []
	var empty_tips: Array = []
	for h in heli.hits:
		var cid := str(h.id)
		if not ctrl.has(cid):
			if not (cid in missing_tips):
				missing_tips.append(cid)
			continue
		var n_txt := str(ctrl[cid].get("n", "")).strip_edges()
		var d_txt := str(ctrl[cid].get("d", "")).strip_edges()
		if n_txt == "" or d_txt == "":
			if not (cid in empty_tips):
				empty_tips.append(cid)
	chk(missing_tips.is_empty(), "Every Mi-35M hitbox in heli.hits has a Catalog entry%s" % [
		"" if missing_tips.is_empty() else " (MISSING: %s)" % str(missing_tips)
	])
	chk(empty_tips.is_empty(), "Every Mi-35M hitbox Catalog entry has non-empty name & description%s" % [
		"" if empty_tips.is_empty() else " (EMPTY: %s)" % str(empty_tips)
	])

	var getter_ok := true
	for k in ctrl:
		if ctrl[k].has("g") and ctrl[k].g is Callable:
			var val = (ctrl[k].g as Callable).call()
			if typeof(val) != TYPE_STRING:
				getter_ok = false
	chk(getter_ok, "All Mi-35M Catalog live getters return Strings cleanly")

	# Verify Mi35 Catalog tooltips mention VK-2500 / 310 km/h and zero Mi-8/R44 leaks
	var asi_txt := str(ctrl.get("mAsi", {}).get("n", "")) + " " + str(ctrl.get("mAsi", {}).get("d", ""))
	var mstart_txt := str(ctrl.get("mstart", {}).get("d", ""))
	chk("310" in str(sim.SPEC.vne_desc) and "VK-2500" in mstart_txt,
		"Mi-35M spec/tooltips reference 310 km/h Vne & VK-2500 engines")

	# MFD click cycling & SubViewport dirty/pixel update checks
	sim.S.elec = true
	_step_heli(heli, 4, 0.05, 1.0)
	heli.redraw_panels()
	if DisplayServer.get_name() != "headless":
		await process_frame
		await process_frame

	var front_vp := heli.mi35_ck._panel_vps["front"].vp as SubViewport
	var h0 := str(heli.mi35_ck._panel_vps["front"].last_hash)
	var px0 := _vp_image_hash(front_vp) if DisplayServer.get_name() != "headless" else ""
	var l0 := int(sim.S.get("mfd_l_page", 0))
	var r0 := int(sim.S.get("mfd_r_page", 2))

	ctrl["mMfdL"].a.call(false)
	var l1 := int(sim.S.get("mfd_l_page", 0))
	chk(l1 == posmod(l0 + 1, 4), "Clicking mMfdL cycles page (%d -> %d)" % [l0, l1])
	_step_heli(heli, 3, 0.05, 2.0)
	var h1 := str(heli.mi35_ck._panel_vps["front"].last_hash)
	chk(h1 != h0 and front_vp.render_target_update_mode == SubViewport.UPDATE_ONCE,
		"mMfdL click updates front SubViewport hash & schedules UPDATE_ONCE")
	if DisplayServer.get_name() != "headless":
		await process_frame
		await process_frame
		var px1 := _vp_image_hash(front_vp)
		chk(px1 != "" and px1 != px0, "mMfdL click changes rendered front SubViewport pixels")
		px0 = px1

	ctrl["mMfdR"].a.call(false)
	var r1 := int(sim.S.get("mfd_r_page", 2))
	chk(r1 == posmod(r0 + 1, 4), "Clicking mMfdR cycles page (%d -> %d)" % [r0, r1])
	_step_heli(heli, 3, 0.05, 3.0)
	var h2 := str(heli.mi35_ck._panel_vps["front"].last_hash)
	chk(h2 != h1 and front_vp.render_target_update_mode == SubViewport.UPDATE_ONCE,
		"mMfdR click updates front SubViewport hash & schedules UPDATE_ONCE")
	if DisplayServer.get_name() != "headless":
		await process_frame
		await process_frame
		var px2 := _vp_image_hash(front_vp)
		chk(px2 != "" and px2 != px0, "mMfdR click changes rendered front SubViewport pixels")

	root.remove_child(heli)
	heli.free()


# ------------------------------------------------------------------------------
# 3b. Retractable Landing Gear Kinematics, Containment, Doors & SubPanels
# ------------------------------------------------------------------------------

func _test_retractable_landing_gear() -> void:
	print("\n=== 3b. Mi-35M Retractable Landing Gear & Door Sequencing ===")
	var sim := Sim.new("mi35")
	sim.reset()
	sim.agl = 0.0
	sim.touch = true
	sim.S.elec = true
	chk(bool(sim.SPEC.get("retract_gear", false)), "AircraftDB('mi35').retract_gear == true")
	chk("Retractable" in str(sim.SPEC.get("gear_desc", "")), "AircraftDB('mi35').gear_desc indicates retractable gear")

	var heli := GlbHeli.new(sim)
	root.add_child(heli)
	_step_heli(heli, 4, 0.1, 0.5)
	heli.redraw_panels()
	if DisplayServer.get_name() != "headless":
		await process_frame
		await process_frame

	var g_nose := _find_exact_or_gltf(heli.model, "GearNose")
	var g_left := _find_exact_or_gltf(heli.model, "GearLeft")
	var g_right := _find_exact_or_gltf(heli.model, "GearRight")
	var d_nose := _find_exact_or_gltf(heli.model, "Mi35_GearDoor_Nose")
	var d_left := _find_exact_or_gltf(heli.model, "Mi35_GearDoor_Left")
	var d_right := _find_exact_or_gltf(heli.model, "Mi35_GearDoor_Right")
	var g_lever := _find_exact_or_gltf(heli.model, "Mi35_GearLever")
	chk(g_nose != null and g_left != null and g_right != null and d_nose != null and d_left != null and d_right != null and g_lever != null,
		"All 7 retractable gear, door & lever nodes bound in live mi35 model")
	if g_nose == null or g_left == null or g_right == null or d_nose == null or d_left == null or d_right == null or g_lever == null:
		root.remove_child(heli)
		heli.free()
		return

	var xf_nose_0 := g_nose.transform
	var xf_left_0 := g_left.transform
	var xf_right_0 := g_right.transform
	var rot_dn_0 := d_nose.rotation
	var rot_dl_0 := d_left.rotation
	var rot_dr_0 := d_right.rotation
	var xf_lev_0 := g_lever.transform

	var front_st_0 := _get_panel_state(heli.mi35_ck, "front")
	var gear_st_0 := _get_panel_state(heli.mi35_ck, "gear")
	var front_vp := front_st_0.get("vp") as SubViewport
	var gear_vp := gear_st_0.get("vp") as SubViewport
	var front_hash_0 := str(front_st_0.get("key", ""))
	var gear_key_0 := str(gear_st_0.get("key", ""))
	var front_px_0 := _vp_image_hash(front_vp) if DisplayServer.get_name() != "headless" else ""
	var gear_px_0 := _vp_image_hash(gear_vp) if DisplayServer.get_name() != "headless" else ""

	chk(not bool(sim.S.get("gear", true)) and heli.gear_state < 0.05 and float(sim.S.get("gear_pos", 1.0)) < 0.05,
		"Initial grounded gear extended (gear=%s, gear_state=%.2f, gear_pos=%.2f)" % [
			str(sim.S.get("gear")), heli.gear_state, float(sim.S.get("gear_pos", -1.0))
		])

	# 1. Click mGear -> retract gear, doors & lever
	var ctrl := Catalog.build(sim)
	ctrl["mGear"].a.call(false)
	chk(bool(sim.S.get("gear", false)) and bool(sim.S.get("gear_manual", false)),
		"Clicking mGear sets sim.S.gear=true and sim.S.gear_manual=true")
	_step_heli(heli, 30, 0.1, 1.0)
	chk(heli.gear_state > 0.98 and float(sim.S.get("gear_pos", 0.0)) > 0.98 and absf(float(sim.S.get("gear_pos", 0.0)) - heli.gear_state) < 0.02,
		"Gear retracts smoothly to gear_state > 0.98 and syncs sim.S.gear_pos (state=%.3f, pos=%.3f)" % [
			heli.gear_state, float(sim.S.get("gear_pos", -1.0))
		])
	chk("RETRACTED" in str(ctrl["mGear"].g.call()), "Catalog.mGear.g reports RETRACTED (%s)" % str(ctrl["mGear"].g.call()))
	chk(not g_nose.transform.is_equal_approx(xf_nose_0)
		and not g_left.transform.is_equal_approx(xf_left_0)
		and not g_right.transform.is_equal_approx(xf_right_0)
		and not d_nose.rotation.is_equal_approx(rot_dn_0)
		and not d_left.rotation.is_equal_approx(rot_dl_0)
		and not d_right.rotation.is_equal_approx(rot_dr_0)
		and not g_lever.transform.is_equal_approx(xf_lev_0),
		"GearNose, GearLeft, GearRight, all 3 doors & Mi35_GearLever animate into retracted pose")

	var front_st_1 := _get_panel_state(heli.mi35_ck, "front")
	var gear_st_1 := _get_panel_state(heli.mi35_ck, "gear")
	var front_hash_1 := str(front_st_1.get("key", ""))
	var gear_key_1 := str(gear_st_1.get("key", ""))
	chk(front_hash_1 != front_hash_0 and front_vp != null and front_vp.render_target_update_mode == SubViewport.UPDATE_ONCE,
		"Retracting gear updates front_vp dirty hash (ШАССИ УБР) with UPDATE_ONCE")
	chk(gear_key_1 != "" and gear_key_1 != gear_key_0 and gear_vp != null and gear_vp.render_target_update_mode == SubViewport.UPDATE_ONCE,
		"Retracting gear updates Mi35GearSubPanel dirty key with UPDATE_ONCE (%s -> %s)" % [gear_key_0, gear_key_1])
	if DisplayServer.get_name() != "headless":
		await process_frame
		await process_frame
		var front_px_1 := _vp_image_hash(front_vp)
		var gear_px_1 := _vp_image_hash(gear_vp)
		chk(front_px_1 != "" and front_px_1 != front_px_0, "Retracting gear updates rendered front_vp pixels (ШАССИ УБР)")
		chk(gear_px_1 != "" and gear_px_1 != gear_px_0, "Retracting gear updates rendered Mi35GearSubPanel pixels")

	# 2. Retracted containment check at gear_state > 0.98
	var nose_wc := _node_aabb_in_model(heli.model, g_nose, true).get_center()
	var left_wc := _node_aabb_in_model(heli.model, g_left, true).get_center()
	var right_wc := _node_aabb_in_model(heli.model, g_right, true).get_center()
	var dn_c := _node_aabb_in_model(heli.model, d_nose, false).get_center()
	var dl_c := _node_aabb_in_model(heli.model, d_left, false).get_center()
	var dr_c := _node_aabb_in_model(heli.model, d_right, false).get_center()
	chk(absf(left_wc.x) < 0.95 and absf(right_wc.x) < 0.95 and left_wc.y > 1.05 and right_wc.y > 1.05,
		"Retracted GearLeft/GearRight wheel centers sit inside hull half-width |x| < 0.95m (L=%s, R=%s)" % [str(left_wc), str(right_wc)])
	chk(absf(nose_wc.x) < 0.28 and nose_wc.y >= 0.95 and nose_wc.y <= 1.50 and nose_wc.z >= -4.70 and nose_wc.z <= -3.50,
		"Retracted GearNose wheel center sits inside nose wheel well (center=%s)" % str(nose_wc))
	chk(dn_c.y <= nose_wc.y and dl_c.y <= left_wc.y and dr_c.y <= right_wc.y and absf(dl_c.x) < 0.95 and absf(dr_c.x) < 0.95,
		"Closed Mi35_GearDoor_* seal beneath retracted wheels (dn=%s, dl=%s, dr=%s)" % [str(dn_c), str(dl_c), str(dr_c)])
	var liner := _find_exact_or_gltf(heli.model, "Mi35_MainWellLiner") as MeshInstance3D
	if liner == null:
		liner = _find_exact_or_gltf(heli.model, "Mi35_GearBayLiners") as MeshInstance3D
	chk(liner != null and liner.mesh != null, "Wheel-well liner mesh present in live mi35 model")
	if liner != null and liner.mesh != null:
		var liner_pts := PackedVector3Array()
		_collect_mesh_points_in_space(liner, _xf_rel(heli.model, liner), liner_pts)
		var dl_ab := _node_aabb_in_model(heli.model, d_left, false)
		var dr_ab := _node_aabb_in_model(heli.model, d_right, false)
		var closed_door_bot := minf(dl_ab.position.y, dr_ab.position.y)
		var main_min_y := 999.0
		var has_port_well := false
		var has_stbd_well := false
		var has_nose_well := false
		for lp in liner_pts:
			if lp.z > -1.0:
				main_min_y = minf(main_min_y, lp.y)
				if lp.x < -0.5:
					has_port_well = true
				elif lp.x > 0.5:
					has_stbd_well = true
			elif lp.z < -2.0:
				has_nose_well = true
		chk(has_port_well and has_stbd_well and has_nose_well,
			"Wheel-well liner covers port, starboard & nose bays (L=%s, R=%s, N=%s)" % [str(has_port_well), str(has_stbd_well), str(has_nose_well)])
		chk(main_min_y >= closed_door_bot,
			"Main wheel-well liner stays above closed main gear door bottom (liner_min_y=%.4f >= door_bot=%.4f)" % [main_min_y, closed_door_bot])

	# 3. Click mGear again -> extend gear & doors back down
	ctrl["mGear"].a.call(false)
	chk(not bool(sim.S.get("gear", true)), "Second mGear click toggles sim.S.gear back to false")
	_step_heli(heli, 30, 0.1, 5.0)
	chk(heli.gear_state < 0.05 and float(sim.S.get("gear_pos", 1.0)) < 0.05,
		"Second mGear click extends gear & doors back down (state=%.3f, pos=%.3f)" % [
			heli.gear_state, float(sim.S.get("gear_pos", -1.0))
		])
	chk(g_nose.transform.is_equal_approx(xf_nose_0)
		and g_left.transform.is_equal_approx(xf_left_0)
		and g_right.transform.is_equal_approx(xf_right_0)
		and d_nose.rotation.is_equal_approx(rot_dn_0)
		and d_left.rotation.is_equal_approx(rot_dl_0)
		and d_right.rotation.is_equal_approx(rot_dr_0)
		and g_lever.transform.basis.get_rotation_quaternion().angle_to(xf_lev_0.basis.get_rotation_quaternion()) < 0.02,
		"All gear, doors & lever return to extended rest transforms")
	var front_hash_2 := str(_get_panel_state(heli.mi35_ck, "front").get("key", ""))
	var gear_key_2 := str(_get_panel_state(heli.mi35_ck, "gear").get("key", ""))
	chk(front_hash_2 != front_hash_1 and gear_key_2 != gear_key_1,
		"Extending gear updates front_vp & Mi35GearSubPanel dirty keys back")

	# 4. Auto-retraction at agl = 25.0, touch = false when gear_manual == false with door smoothstep sequencing
	sim.reset()
	sim.agl = 0.0
	sim.touch = true
	sim.S.elec = true
	_step_heli(heli, 30, 0.1, 9.0)
	chk(not bool(sim.S.get("gear_manual", true)) and heli.gear_state < 0.05,
		"Reset clears gear_manual=false and holds gear down on ground")

	sim.agl = 25.0
	sim.touch = false
	_step_heli(heli, 8, 0.1, 13.0)
	chk(bool(sim.S.get("gear", false)) and heli.gear_state > 0.15 and heli.gear_state < 0.55,
		"Auto-retract at agl=25.0, touch=false advances gear_state into (0.15, 0.55) (state=%.3f)" % heli.gear_state)
	chk(d_nose.rotation.is_equal_approx(rot_dn_0)
		and d_left.rotation.is_equal_approx(rot_dl_0)
		and d_right.rotation.is_equal_approx(rot_dr_0),
		"Smoothstep sequencing keeps gear doors OPEN while gear_state < 0.55 (state=%.3f)" % heli.gear_state)

	_step_heli(heli, 20, 0.1, 14.0)
	chk(heli.gear_state > 0.99 and float(sim.S.get("gear_pos", 0.0)) > 0.99,
		"Auto-retract completes to gear_state == 1.0 (state=%.3f)" % heli.gear_state)
	chk(d_nose.rotation.distance_to(rot_dn_0) > 1.2
		and d_left.rotation.distance_to(rot_dl_0) > 1.2
		and d_right.rotation.distance_to(rot_dr_0) > 1.2,
		"Smoothstep sequencing closes all 3 gear doors at gear_state == 1.0")

	# Headless Sim.step()-only gear_pos sync check
	var sim_only := Sim.new("mi35")
	sim_only.reset()
	sim_only.p = Vector3(0.0, 120.0, 0.0)
	sim_only.agl = 118.0
	sim_only.touch = false
	for _i in 60:
		sim_only.step(0.05)
	chk(bool(sim_only.S.get("gear", false)) and float(sim_only.S.get("gear_pos", 0.0)) > 0.95,
		"Headless Sim.step() auto-retracts gear and syncs sim.S.gear_pos (pos=%.2f)" % float(sim_only.S.get("gear_pos", -1.0)))

	root.remove_child(heli)
	heli.free()


# ------------------------------------------------------------------------------
# 4. NVG Emerald-Green Night Lighting Bounds
# ------------------------------------------------------------------------------

func _test_nvg_night_lighting_bounds() -> void:
	print("\n=== 4. Mi-35M NVG Emerald-Green Night Lighting Bounds ===")
	var sim := Sim.new("mi35")
	var heli := GlbHeli.new(sim)
	root.add_child(heli)
	sim.reset()
	var S := sim.S

	# Cold-and-dark unpowered lighting invariant: S.batt=false, S.elec=false, S.dome=true must stay dark
	S.batt = false
	S.elec = false
	S.dome = true
	_step_heli(heli, 4, 0.05, 0.5)
	var all_omnis_cd: Array = []
	_collect_omnilights(heli, all_omnis_cd)
	var cd_leaked_lights: Array = []
	for ol in all_omnis_cd:
		var o := ol as OmniLight3D
		if o == heli.taxi_omni:
			continue
		if o.light_energy > 0.001:
			cd_leaked_lights.append("%s(%.3f)" % [o.name, o.light_energy])
	chk(cd_leaked_lights.is_empty(), "Cold & dark (batt=false, elec=false, dome=true): all cockpit OmniLight3Ds <= 0.001%s" % [
		"" if cd_leaked_lights.is_empty() else " (LEAKED: %s)" % str(cd_leaked_lights)
	])
	var cd_nvg_e := 0.0
	for pm in heli.panel_mats:
		if pm is ShaderMaterial:
			cd_nvg_e = maxf(cd_nvg_e, float((pm as ShaderMaterial).get_shader_parameter("night_nvg_energy")))
	var cd_bmat_e := 0.0
	for bm in heli.mi35_ck._blender_panel_mats:
		cd_bmat_e = maxf(cd_bmat_e, (bm as StandardMaterial3D).emission_energy_multiplier)
	chk(cd_nvg_e <= 0.001 and cd_bmat_e <= 0.001,
		"Cold & dark (batt=false, elec=false, dome=true): night_nvg_energy <= 0.001 (shader=%.4f, bmat=%.4f)" % [cd_nvg_e, cd_bmat_e])
	var cd_meshes: Array = []
	_collect_meshes(heli.model, cd_meshes)
	var cd_std_leaks: Array = []
	for m in cd_meshes:
		var mi := m as MeshInstance3D
		if (mi in heli.navL) or (mi in heli.strobeL) or mi.material_override == heli.ldg_lens:
			continue
		var mats_to_chk: Array = []
		if mi.mesh != null and mi.mesh.get_surface_count() > 0:
			for si in mi.mesh.get_surface_count():
				var sm := mi.get_active_material(si)
				if sm != null:
					mats_to_chk.append(sm)
		elif mi.material_override != null:
			mats_to_chk.append(mi.material_override)
		for mat in mats_to_chk:
			if mat is StandardMaterial3D:
				var std := mat as StandardMaterial3D
				if std.emission_enabled and std.emission_energy_multiplier > 0.001:
					cd_std_leaks.append("%s:%s(%.3f)" % [mi.name, std.resource_name, std.emission_energy_multiplier])
	chk(cd_std_leaks.is_empty(), "Cold & dark (batt=false, elec=false, dome=true): all StandardMaterial3D emissives under heli.model <= 0.001%s" % [
		"" if cd_std_leaks.is_empty() else " (LEAKED: %s)" % str(cd_std_leaks)
	])

	# Daytime powered
	S.batt = true
	S.elec = true
	S.dome = false
	_step_heli(heli, 4, 0.05, 1.0)
	var fill_day: float = heli.ck_fill_light.light_energy
	var day_nvg_e := 0.0
	for pm in heli.panel_mats:
		if pm is ShaderMaterial:
			day_nvg_e = maxf(day_nvg_e, float((pm as ShaderMaterial).get_shader_parameter("night_nvg_energy")))
	chk(day_nvg_e <= 0.01, "Daytime: mi35_panel night_nvg_energy off (%.3f)" % day_nvg_e)

	# NVG night mode
	S.dome = true
	_step_heli(heli, 4, 0.05, 2.0)
	var all_omnis_night: Array = []
	_collect_omnilights(heli, all_omnis_night)
	var night_ck_omnis: Array = []
	var white_fill_leaks: Array = []
	for ol in all_omnis_night:
		var o := ol as OmniLight3D
		if o == heli.taxi_omni:
			continue
		night_ck_omnis.append(o)
		# Any active (> 0.08) light at night must be green-dominant NVG, never an un-dimmed white fill light
		if o.light_energy > 0.08 and (o.light_color.r >= o.light_color.g or o.light_color.b >= o.light_color.g):
			white_fill_leaks.append("%s(e=%.2f,col=%s)" % [o.name, o.light_energy, str(o.light_color)])
	chk(night_ck_omnis.size() <= 3 and white_fill_leaks.is_empty(),
		"NVG night: <= 3 cockpit OmniLight3Ds and zero un-dimmed white fill lights%s" % [
			"" if white_fill_leaks.is_empty() else " (LEAKED: %s)" % str(white_fill_leaks)
		])
	var dome_l := heli.mi35_ck._dome_light as OmniLight3D
	var pan_l := heli.ck_panel_light as OmniLight3D
	var fill_l := heli.ck_fill_light as OmniLight3D
	chk(dome_l != null and pan_l != null and fill_l != null, "NVG cockpit OmniLight3Ds bound")
	if dome_l != null and pan_l != null and fill_l != null:
		var dc := dome_l.light_color
		var pc := pan_l.light_color
		chk(dc.g > dc.r and dc.g > 0.6 and dc.r < 0.45,
			"Mi35_DomeLight is emerald-green NVG (r=%.2f < g=%.2f, b=%.2f)" % [dc.r, dc.g, dc.b])
		chk(pc.g > pc.r and pc.g > 0.6 and pc.r < 0.45,
			"ck_panel_light is emerald-green NVG (r=%.2f < g=%.2f, b=%.2f)" % [pc.r, pc.g, pc.b])
		chk(dome_l.light_energy > 0.35 and dome_l.light_energy < 0.90 and pan_l.light_energy > 0.25 and pan_l.light_energy < 0.80,
			"NVG night light energies calibrated (dome=%.2f, panel=%.2f)" % [dome_l.light_energy, pan_l.light_energy])
		chk(fill_l.light_energy < fill_day,
			"ck_fill_light dims in NVG night mode (%.3f -> %.3f)" % [fill_day, fill_l.light_energy])

	var sh_src := FileAccess.get_file_as_string("res://shaders/cockpit/mi35_panel.gdshader")
	var sh_default_green := ("night_nvg_tint" in sh_src) and ("vec3(0.24, 0.88, 0.48)" in sh_src)
	var max_nvg_e := 0.0
	var min_nvg_e := 999.0
	var tint_ok := true
	for pm in heli.panel_mats:
		if pm is ShaderMaterial:
			var shm := pm as ShaderMaterial
			var ne := float(shm.get_shader_parameter("night_nvg_energy"))
			var nt = shm.get_shader_parameter("night_nvg_tint")
			max_nvg_e = maxf(max_nvg_e, ne)
			min_nvg_e = minf(min_nvg_e, ne)
			if nt == null:
				if not sh_default_green:
					tint_ok = false
			elif nt is Color:
				if (nt as Color).g <= (nt as Color).r:
					tint_ok = false
			elif nt is Vector3:
				if (nt as Vector3).y <= (nt as Vector3).x:
					tint_ok = false
			else:
				tint_ok = false
	chk(min_nvg_e > 0.30 and max_nvg_e < 0.85 and tint_ok,
		"mi35_panel.gdshader night_nvg_energy in (0.30, 0.85) with green tint (min=%.2f, max=%.2f)" % [min_nvg_e, max_nvg_e])

	var bmat_ok := true
	for bm in heli.mi35_ck._blender_panel_mats:
		var std := bm as StandardMaterial3D
		if std.emission_operator != BaseMaterial3D.EMISSION_OP_MULTIPLY or std.emission.g <= std.emission.r or std.emission_energy_multiplier >= 0.85:
			bmat_ok = false
	chk(not heli.mi35_ck._blender_panel_mats.is_empty() and bmat_ok,
		"Mi35_CockpitPanels uses EMISSION_OP_MULTIPLY + calibrated NVG green emission")

	root.remove_child(heli)
	heli.free()


# ------------------------------------------------------------------------------
# 5. Forward+ GPU Screenshot Capture (-- --shot-dir="<dir>")
# ------------------------------------------------------------------------------

func _capture_screenshots(out_dir: String) -> void:
	if DisplayServer.get_name() == "headless":
		print("\nSkipping GPU screenshot capture in headless mode (out_dir=%s)" % out_dir)
		return
	print("\n=== 5. Capturing Mi-35M Forward+ Screenshots to %s ===" % out_dir)
	DirAccess.make_dir_recursive_absolute(out_dir)

	var main_script := load("res://scripts/main.gd")
	main_script.aircraft = ""
	var main_scene := load("res://main.tscn") as PackedScene
	chk(main_scene != null, "main.tscn loads for Mi-35M Forward+ capture")
	if main_scene == null:
		return
	var m := main_scene.instantiate()
	root.add_child(m)
	await process_frame
	m.AUTO.clear()
	main_script.aircraft = "mi35"
	m._build_scene("mi35", false)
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
		{name = "01_pilot_eye_day.png",         tod = 13.5, dome = false, cam = 0, fov = 68.0, look = {y = 0.00, p = -0.14}},
		{name = "02_pilot_eye_nvg_night.png",   tod = 22.5, dome = true,  cam = 0, fov = 68.0, look = {y = 0.00, p = -0.14}},
		{name = "03_mfd_front_closeup.png",     tod = 13.5, dome = false, cam = 0, fov = 44.0, look = {y = 0.00, p = -0.20}},
		{name = "04_mfd_cycled_closeup.png",    tod = 13.5, dome = false, cam = 0, fov = 44.0, look = {y = 0.00, p = -0.20}, cycle_mfd = true},
		{name = "05_left_console_closeup.png",  tod = 13.5, dome = false, fov = 48.0, m_pos = Vector3(-0.05, 2.84, -3.48), m_at = Vector3(-0.42, 2.31, -3.67)},
		{name = "06_right_console_closeup.png", tod = 13.5, dome = false, fov = 48.0, m_pos = Vector3( 0.05, 2.84, -3.48), m_at = Vector3( 0.42, 2.31, -3.65)},
		{name = "07_overhead_closeup.png",      tod = 13.5, dome = false, cam = 0, fov = 58.0, look = {y = 0.00, p =  0.65}},
		{name = "08_gunner_cockpit.png",        tod = 13.5, dome = false, fov = 62.0, m_pos = Vector3( 0.18, 2.16, -4.98), m_at = Vector3( 0.00, 1.74, -5.85)},
		{name = "09_troop_cabin.png",           tod = 13.5, dome = false, fov = 68.0, m_pos = Vector3(-0.34, 2.02, -1.85), m_at = Vector3( 0.15, 1.56,  0.25)},
		{name = "10_ext_front_port.png",        tod = 13.5, dome = false, fov = 52.0, h_pos = Vector3(-11.5, 2.8, -11.5), h_at = Vector3(0.0, 0.8, -1.2)},
		{name = "11_ext_rear_starboard.png",    tod = 13.5, dome = false, fov = 52.0, h_pos = Vector3( 11.5, 3.2,   9.5), h_at = Vector3(0.0, 0.8,  1.0)},
		{name = "12_ext_gear_turret_flir.png",  tod = 13.5, dome = false, fov = 44.0, h_pos = Vector3(-3.8, -0.3, -8.5),  h_at = Vector3(0.0, -0.45, -5.2)},
		{name = "13_gear_subpanel_closeup.png", tod = 13.5, dome = false, fov = 44.0, m_pos = Vector3(0.00, 2.75, -3.55), m_at = Vector3(-0.215, 2.415, -4.035)},
		{name = "14_ext_gear_extended.png",     tod = 13.5, dome = false, fov = 46.0, h_pos = Vector3(-4.5, -0.35, -6.8), h_at = Vector3(0.0, -0.75, -1.2), gear_retracted = false},
		{name = "15_ext_gear_retracted.png",    tod = 13.5, dome = false, fov = 46.0, h_pos = Vector3(-4.5, -1.35, -6.2), h_at = Vector3(0.0, -0.40, -1.2), gear_retracted = true},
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
		if sh.has("gear_retracted"):
			var want_ret := bool(sh.gear_retracted)
			m.sim.S.gear_manual = true
			m.sim.S.gear = want_ret
			m.sim.agl = 25.0 if want_ret else 0.0
			m.sim.touch = not want_ret
			m.sim.p = base_sim_p + (Vector3(0.0, 3.0, 0.0) if want_ret else Vector3.ZERO)
			m.heli.position = m.sim.p
			m.heli.quaternion = m.sim.q
			for k in 30:
				m.heli.animate(0.1, 1.0 + float(k) * 0.1)
		else:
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
