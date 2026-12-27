extends SceneTree
## Acceptance, render-budget, avionics, ray-picking, amber night lighting & Forward+ visual suite
## for the Robinson R44 Raven II overhaul (SPEC.md §3 & §5.2).
##
## Headless check (from native/):
##   Godot_v4.4.1-stable_win64.exe --headless -s tools/test_r44_cockpit.gd
##
## Forward+ GPU screenshot capture (from native/):
##   Godot_v4.4.1-stable_win64.exe --path . -s tools/test_r44_cockpit.gd -- --shot-dir="<dir>"

const R44CockpitCls := preload("res://scripts/r44_cockpit.gd")
const R44PanelsCls := preload("res://scripts/r44_panels.gd")

const GLB_PATH := "res://models/r44.glb"

const MAX_TRIS := 120000
const MIN_REWORK_TRIS := 25000
const MAX_MESH_OBJECTS := 220
const MAX_MATERIALS := 22
const MAX_RAW_TEXELS := 32000000
const MAX_VRAM_MB := 180.0
const MAX_GLB_BYTES := 35 * 1024 * 1024

const REQ_EXT_NODES := [
	"Fuselage", "R44_MainHull", "R44_InteriorHull", "R44_FrameJambs",
	"R44_WindowGlass_Windscreen", "R44_WindowGlass_Doors", "WindscreenCenterPost",
	"MainRotorHub", "TailRotorHub",
	"NavLeft", "NavRight", "NavTail", "StrobeTop", "StrobeBot", "LandingLight",
]

const REQ_CK_NODES := [
	"R44_PilotCockpit", "R44_PanelAnchor_Front", "R44_PanelAnchor_Pedestal",
	"R44_FrontDashboard", "R44_Pedestal", "R44_CockpitTub", "R44_DomeLens",
	"R44_GaugeGlass_Front", "R44_GaugeGlass_Ped", "R44_SunVisor_L", "R44_SunVisor_R",
	"R44_Chair_Pilot", "R44_Chair_Copilot", "R44_Chair_RearL", "R44_Chair_RearR",
	"R44_Partition",
	"R44_CyclicPivot", "R44_CollectivePivot", "R44_TwistGripPivot",
	"R44_Pedal_L", "R44_Pedal_R",
	"R44_KeyBarrel", "R44_MixKnob", "R44_CarbKnob", "R44_FuelValve", "R44_RotorBrakeT",
	"R44_Guard_clutch",
	"R44_Sw_clutch", "R44_Sw_batt", "R44_Sw_alt", "R44_Sw_avion", "R44_Sw_gov",
	"R44_Sw_strobe", "R44_Sw_nav", "R44_Sw_ldg", "R44_Sw_dome",
]

const REQ_HIT_IDS := [
	"clutch", "batt", "alt", "avion", "gov", "strobe", "nav", "ldg", "dome",
	"key", "mix", "carb", "fuelV", "rbrake", "cyc", "coll", "twist", "ped", "ann",
	"tach", "asi", "ai", "galt", "map", "vsi", "dg", "clk",
	"oilt", "oilp", "cht", "cat", "fuelm", "fuela", "amm", "hobbs",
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
	_test_r44_and_glb_heli_build()
	await _test_catalog_hitboxes_and_sightlines()
	await _test_controls_animation_and_cold_dark()
	_test_amber_night_lighting_bounds()
	await _test_manual_gauge_guide_and_hover()

	if shot_dir != "":
		await _capture_screenshots(shot_dir)

	print("\nR44 COCKPIT TEST FAILS: ", fails)
	quit(1 if fails > 0 else 0)


func _resolve_shot_dir() -> String:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--shot-dir="):
			return a.trim_prefix("--shot-dir=")
		if a.begins_with("--shot="):
			return a.trim_prefix("--shot=").get_base_dir()
	return OS.get_environment("R44_SHOT_DIR")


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
	if n == null:
		return
	if n is MeshInstance3D:
		out.append(n)
	for c in n.get_children():
		_collect_meshes(c, out)


func _collect_subviewports(n: Node, out: Array) -> void:
	if n == null:
		return
	if n is SubViewport:
		out.append(n)
	for c in n.get_children():
		_collect_subviewports(c, out)


func _collect_omnis(n: Node, out: Array) -> void:
	if n == null:
		return
	if n is OmniLight3D:
		out.append(n)
	for c in n.get_children():
		_collect_omnis(c, out)


func _count_mesh_tris(mesh: Mesh) -> int:
	if mesh == null:
		return 0
	var total := 0
	for s in mesh.get_surface_count():
		var arr := mesh.surface_get_arrays(s)
		if arr.size() <= Mesh.ARRAY_INDEX:
			continue
		var idx: PackedInt32Array = arr[Mesh.ARRAY_INDEX]
		if idx.size() > 0:
			total += idx.size() / 3
		elif arr[Mesh.ARRAY_VERTEX] != null:
			total += (arr[Mesh.ARRAY_VERTEX] as PackedVector3Array).size() / 3
	return total


func _hit_map(heli: HeliBase) -> Dictionary:
	var out := {}
	for h in heli.hits:
		var cid := str(h.id)
		if not out.has(cid):
			out[cid] = []
		out[cid].append(h)
	return out


func _vp_image_hash(vp: SubViewport) -> String:
	if vp == null:
		return ""
	var tex := vp.get_texture()
	if tex == null:
		return ""
	var img := tex.get_image()
	if img == null or img.is_empty():
		return ""
	var ctx := HashingContext.new()
	ctx.start(HashingContext.HASH_SHA256)
	ctx.update(img.get_data())
	return ctx.finish().hex_encode()


# ------------------------------------------------------------------------------
# 1. GLB & Forward+ Budgets + Required Node Names (Zero "seat" / "bulkhead")
# ------------------------------------------------------------------------------

func _test_glb_and_forward_budgets() -> void:
	print("\n=== 1. R44 GLB Integrity & Forward+ Budgets ===")
	chk(FileAccess.file_exists(GLB_PATH), "r44.glb exists at %s" % GLB_PATH)
	var bytes := FileAccess.get_file_as_bytes(GLB_PATH)
	chk(bytes.size() > 0 and bytes.size() <= MAX_GLB_BYTES,
		"r44.glb size <= 35 MiB (%.2f MiB)" % (float(bytes.size()) / 1048576.0))

	var gltf := GLTFDocument.new()
	var state := GLTFState.new()
	var err := gltf.append_from_buffer(bytes, "", state)
	chk(err == OK, "r44.glb parses cleanly via GLTFDocument (err=%d)" % err)
	if err != OK:
		return

	var tex_images := state.get_images()
	var total_texels := 0
	var max_dim := 0
	for tex in tex_images:
		if tex == null:
			continue
		var img := (tex as Texture2D).get_image()
		if img == null or img.is_empty():
			continue
		max_dim = maxi(max_dim, maxi(img.get_width(), img.get_height()))
		total_texels += img.get_width() * img.get_height()

	var est_vram_mb := float(total_texels) * 4.0 * (4.0 / 3.0) / 1048576.0
	print("  TELEMETRY images=%d, total_texels=%d (%.2fM), est_RGBA8_mip_VRAM=%.2f MB" % [
		tex_images.size(), total_texels, float(total_texels) / 1e6, est_vram_mb
	])

	chk(tex_images.size() >= 6, "r44.glb embeds PBR textures (count=%d >= 6)" % tex_images.size())
	chk(max_dim >= 1024, "r44.glb includes >= 1024px textures (max_dim=%d)" % max_dim)
	chk(total_texels <= MAX_RAW_TEXELS, "Total raw texels <= 32.0M (got %.2fM)" % (float(total_texels) / 1e6))
	chk(est_vram_mb <= MAX_VRAM_MB, "Estimated RGBA8+mip VRAM <= %.0f MB (got %.2f MB)" % [MAX_VRAM_MB, est_vram_mb])

	var glb_scene := gltf.generate_scene(state) as Node3D
	chk(glb_scene != null, "GLTFDocument.generate_scene() returns Node3D")
	if glb_scene != null:
		var glb_meshes: Array = []
		_collect_meshes(glb_scene, glb_meshes)
		var total_tris := 0
		var unique_mats := {}
		var banned_names: Array = []
		for m in glb_meshes:
			var mi := m as MeshInstance3D
			var low := mi.name.to_lower()
			if "seat" in low or "bulkhead" in low:
				banned_names.append(mi.name)
			total_tris += _count_mesh_tris(mi.mesh)
			if mi.material_override != null:
				unique_mats[mi.material_override.get_instance_id()] = mi.material_override
			elif mi.mesh != null:
				for si in mi.mesh.get_surface_count():
					var sm := mi.mesh.surface_get_material(si)
					if sm != null:
						unique_mats[sm.get_instance_id()] = sm

		print("  TELEMETRY glb_meshes=%d (<=%d), total_tris=%d ([%d,%d]), unique_materials=%d (<=%d)" % [
			glb_meshes.size(), MAX_MESH_OBJECTS, total_tris, MIN_REWORK_TRIS, MAX_TRIS, unique_mats.size(), MAX_MATERIALS
		])
		chk(total_tris >= MIN_REWORK_TRIS and total_tris <= MAX_TRIS,
			"Total GLB tris in [%d, %d] (got %d)" % [MIN_REWORK_TRIS, MAX_TRIS, total_tris])
		chk(glb_meshes.size() <= MAX_MESH_OBJECTS,
			"GLB mesh object count <= %d (got %d)" % [MAX_MESH_OBJECTS, glb_meshes.size()])
		chk(unique_mats.size() > 0 and unique_mats.size() <= MAX_MATERIALS,
			"Unique GLB material count in [1, %d] (got %d)" % [MAX_MATERIALS, unique_mats.size()])
		chk(banned_names.is_empty(),
			"Zero GLB nodes named 'seat' or 'bulkhead' (banned=%s)" % str(banned_names))

		var missing: Array = []
		for en in REQ_EXT_NODES + REQ_CK_NODES:
			if _find_exact_or_gltf(glb_scene, en) == null:
				missing.append(en)
		chk(missing.is_empty(), "All required R44 exterior & cockpit nodes present%s" % [
			"" if missing.is_empty() else " (MISSING: %s)" % str(missing)
		])
		glb_scene.free()


# ------------------------------------------------------------------------------
# 2. Both R44 and GlbHeli Build, Glass Overrides, Zero PrimitiveMesh Fallbacks
# ------------------------------------------------------------------------------

func _test_r44_and_glb_heli_build() -> void:
	print("\n=== 2. R44 & GlbHeli Dual Contract, SubViewports, Glass & Zero PrimitiveMesh ===")
	for cls_tag in ["R44", "GlbHeli"]:
		var sim := Sim.new("r44")
		var heli: HeliBase = R44.new(sim) if cls_tag == "R44" else GlbHeli.new(sim)
		root.add_child(heli)
		heli.animate(0.016, 0.5)
		heli.redraw_panels()

		var ext_ck = heli.get("ext_ck")
		chk(ext_ck != null, "%s instantiates R44Cockpit in ext_ck" % cls_tag)
		chk(heli.get("panel_vp") is SubViewport, "%s sets heli.panel_vp SubViewport" % cls_tag)
		if "ped_vp" in heli:
			chk(heli.get("ped_vp") is SubViewport, "%s sets heli.ped_vp SubViewport" % cls_tag)
		var ga: Variant = heli.get("GA")
		chk(ga is Array and (ga as Array).size() == 16, "%s sets heli.GA (16 dials)" % cls_tag)
		if ga is Array:
			var ids := (ga as Array).map(func(g): return str(g.id))
			chk("galt" in ids and not ("alt" in ids), "%s GA uses 'galt' for altimeter (never 'alt')" % cls_tag)

		var vps: Array = []
		_collect_subviewports(heli, vps)
		chk(vps.size() == 2, "%s has exactly 2 SubViewports (got %d)" % [cls_tag, vps.size()])
		var vp_ok := true
		for vp in vps:
			var svp := vp as SubViewport
			if svp.render_target_update_mode != SubViewport.UPDATE_ONCE or svp.msaa_2d != Viewport.MSAA_2X:
				vp_ok = false
		chk(vp_ok, "%s SubViewports both use UPDATE_ONCE + MSAA_2X" % cls_tag)

		# Zero legacy PrimitiveMesh fallbacks inside heli.model (only PanelQuad, Hitbox highlight boxes, Blur, Nav/Strobe/Ldg spheres)
		var hit_nodes := {}
		for h in heli.hits:
			if h.get("node") != null:
				hit_nodes[(h.node as Object).get_instance_id()] = true
		var light_nodes := {}
		if "navL" in heli:
			for ln in heli.get("navL"):
				if ln != null:
					light_nodes[(ln as Object).get_instance_id()] = true
		if "strobeL" in heli and heli.get("strobeL") != null:
			var v_str: Variant = heli.get("strobeL")
			if v_str is Array:
				for sn in (v_str as Array):
					if sn != null:
						light_nodes[(sn as Object).get_instance_id()] = true
			elif v_str is Object:
				light_nodes[(v_str as Object).get_instance_id()] = true
		if "blur" in heli and heli.get("blur") != null:
			light_nodes[(heli.get("blur") as Object).get_instance_id()] = true

		var meshes: Array = []
		_collect_meshes(heli.model, meshes)
		var legacy_prim: Array = []
		var glass_bad: Array = []
		for m in meshes:
			var mi := m as MeshInstance3D
			var nm := mi.name
			var iid := mi.get_instance_id()
			if mi.mesh is PrimitiveMesh:
				var is_ldg_lens: bool = ("ldg_lens" in heli and heli.get("ldg_lens") != null and mi.material_override == heli.get("ldg_lens"))
				if not (nm.begins_with("R44_PanelQuad_") or nm == "blur" or hit_nodes.has(iid) or light_nodes.has(iid) or is_ldg_lens):
					# Allow small nose landing lens spheres (SphereMesh radius <= 0.05)
					var is_small_lens := (mi.mesh is SphereMesh and (mi.mesh as SphereMesh).radius <= 0.05)
					if not is_small_lens:
						legacy_prim.append(nm)
			if nm.begins_with("R44_WindowGlass") or nm.begins_with("R44_GaugeGlass"):
				var mat := mi.get_active_material(0) as StandardMaterial3D
				if mat == null or mat.albedo_color.a > 0.16 or mat.roughness > 0.05 or mat.clearcoat < 0.95 or mi.cast_shadow != GeometryInstance3D.SHADOW_CASTING_SETTING_OFF:
					glass_bad.append("%s(a=%.2f,r=%.2f,cc=%.2f,sh=%d)" % [
						nm,
						mat.albedo_color.a if mat != null else -1.0,
						mat.roughness if mat != null else -1.0,
						mat.clearcoat if mat != null else -1.0,
						mi.cast_shadow,
					])
		chk(legacy_prim.is_empty(), "%s has zero legacy PrimitiveMesh fallbacks (found=%s)" % [cls_tag, str(legacy_prim)])
		chk(glass_bad.is_empty(), "%s window & gauge glass overrides verified (bad=%s)" % [cls_tag, str(glass_bad)])

		var all_omnis: Array = []
		_collect_omnis(heli, all_omnis)
		var omnis: Array = []
		for l in all_omnis:
			if l != heli.taxi_omni:
				omnis.append(l)
		chk(omnis.size() >= 2 and omnis.size() <= 3, "%s has <= 3 cockpit OmniLight3Ds across full heli tree (excl. taxi_omni, got %d)" % [cls_tag, omnis.size()])

		root.remove_child(heli)
		heli.free()


# ------------------------------------------------------------------------------
# 3. Sightlines, Catalog Integrity & Unobstructed Ray-Picking of All 35 Hitboxes
# ------------------------------------------------------------------------------

func _test_catalog_hitboxes_and_sightlines() -> void:
	print("\n=== 3. R44 Sightlines, Catalog & 35 Unobstructed Ray-Picked Hitboxes ===")
	var sim := Sim.new("r44")
	var heli := R44.new(sim)
	root.add_child(heli)
	heli.animate(0.016, 0.0)
	heli.redraw_panels()

	var ctrl := Catalog.build(sim)
	var hmap := _hit_map(heli)

	# All 35 hitboxes must exist
	var missing_35: Array = []
	for cid in REQ_HIT_IDS:
		if not hmap.has(cid):
			missing_35.append(cid)
	chk(missing_35.is_empty(), "All %d R44 hitboxes registered (missing=%s)" % [REQ_HIT_IDS.size(), str(missing_35)])

	# Every actionable Catalog control must have a hitbox
	var missing_cat: Array = []
	for k in ctrl:
		if ctrl[k].has("a") and not hmap.has(str(k)):
			missing_cat.append(str(k))
	chk(missing_cat.is_empty(), "All Catalog actionable controls present in heli.hits (missing=%s)" % str(missing_cat))

	# Test ray-picking from pilot eye cam_seat() for ALL 35 hitboxes
	var cam_p: Vector3 = heli.cam_seat()
	var maxd: float = float(sim.PHY.pick)
	var blocked: Array = []
	for cid in REQ_HIT_IDS:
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
		if not any_ok:
			blocked.append("%s(hit:%s)" % [cid, last_pick])
	chk(blocked.is_empty(), "All %d R44 hitboxes unobstructed from cam_seat() (blocked=%s)" % [REQ_HIT_IDS.size(), str(blocked)])

	# Verify sightline through windscreen (left & right of 2.4cm WindscreenCenterPost) doesn't hit opaque MainHull/InteriorHull
	if DisplayServer.get_name() != "headless":
		await process_frame
	var space := heli.get_world_3d().direct_space_state
	var eye_w: Vector3 = heli.to_global(cam_p)
	var stbd_dir := (heli.to_global(cam_p + Vector3(0.18, -0.02, -3.5)) - eye_w).normalized()
	var port_dir := (heli.to_global(cam_p + Vector3(-0.35, -0.02, -3.5)) - eye_w).normalized()
	var door_dir := (heli.to_global(cam_p + Vector3(1.5, -0.02, -0.35)) - eye_w).normalized()
	for tag in ["stbd_windscreen", "port_windscreen", "stbd_door"]:
		var dvec := stbd_dir if tag == "stbd_windscreen" else (port_dir if tag == "port_windscreen" else door_dir)
		var q := PhysicsRayQueryParameters3D.create(eye_w, eye_w + dvec * 5.0)
		var res := space.intersect_ray(q)
		chk(res.is_empty(), "Clear sightline from cam_seat() through %s (no opaque collider)" % tag)

	root.remove_child(heli)
	heli.free()


# ------------------------------------------------------------------------------
# 4. Control Animation, Dirty-Key SubViewports & Cold-and-Dark Unpowered Gate
# ------------------------------------------------------------------------------

func _test_controls_animation_and_cold_dark() -> void:
	print("\n=== 4. R44 Control Animations, SubViewport Dirty Updates & Cold-and-Dark Gate ===")
	var sim := Sim.new("r44")
	sim.reset()
	# Force strict cold-and-dark unpowered state (and set mechanical controls opposite to test deflection)
	sim.S.batt = false
	sim.S.elec = false
	sim.S.dome = true
	sim.S.nav = false
	sim.S.strobe = false
	sim.S.ldg = false
	sim.S.avion = false
	sim.S.clutch = false
	sim.S.mix = true
	sim.S.carb = 0.0
	sim.S.fuelV = true
	sim.S.rbrake = false
	var heli := R44.new(sim)
	root.add_child(heli)
	heli.animate(0.016, 0.0)
	heli.redraw_panels()

	var cold_all_omnis: Array = []
	_collect_omnis(heli, cold_all_omnis)
	var cold_omnis: Array = []
	for l in cold_all_omnis:
		if l != heli.taxi_omni:
			cold_omnis.append(l)
	chk(cold_omnis.size() <= 3 and cold_omnis.size() >= 1,
		"Frame-0 OmniLight3D count across full heli tree (excl. taxi_omni) <= 3 (got %d)" % cold_omnis.size())
	var omni_cold_ok := true
	for l in cold_omnis:
		if (l as OmniLight3D).light_energy > 0.001 or (l as OmniLight3D).shadow_enabled:
			omni_cold_ok = false
	chk(omni_cold_ok, "All frame-0 OmniLight3Ds (excl. taxi_omni) have light_energy <= 0.001 & shadowless even with dome=true")

	var ck := heli.ext_ck
	var cold_ok := true
	if ck._dome_light.light_energy > 0.001 or ck._panel_light.light_energy > 0.001 or ck._fill_light.light_energy > 0.001:
		cold_ok = false
	for pk in ck._panel_vps:
		var sm: ShaderMaterial = ck._panel_vps[pk].mat
		if float(sm.get_shader_parameter("emission_base")) > 0.001 or float(sm.get_shader_parameter("backlight_energy")) > 0.001 or float(sm.get_shader_parameter("night_energy")) > 0.001:
			cold_ok = false
	for bm in ck._blender_panel_mats:
		if (bm as StandardMaterial3D).emission_energy_multiplier > 0.001:
			cold_ok = false
	if ck._dome_lens_mat != null and ck._dome_lens_mat.emission_energy_multiplier > 0.001:
		cold_ok = false
	for sid in ck.sw_nodes:
		var lm: StandardMaterial3D = ck.sw_nodes[sid].led_mat
		if lm != null and lm.emission_energy_multiplier > 0.001:
			cold_ok = false
	chk(cold_ok, "Strict cold-and-dark unpowered invariant: all lights, shaders, panels, DomeLens & LEDs <= 0.001")

	# Record initial transforms & SubViewport hashes
	var f_vp := heli.panel_vp
	var p_vp := heli.ped_vp
	if DisplayServer.get_name() != "headless":
		await process_frame
		await process_frame
	var f_hash_0: String = str(ck._panel_vps["front"].last_hash)
	var p_hash_0: String = str(ck._panel_vps["ped"].last_hash)
	var f_px_0 := _vp_image_hash(f_vp) if DisplayServer.get_name() != "headless" else ""
	var p_px_0 := _vp_image_hash(p_vp) if DisplayServer.get_name() != "headless" else ""

	var cyc0: Vector3 = ck.cyc_pivot.rotation
	var col0: Vector3 = ck.col_pivot.rotation
	var tw0: Vector3 = ck.twist_pivot.rotation
	var pl0: float = ck.ped_l.position.z
	var pr0: float = ck.ped_r.position.z
	var key0: float = ck.key_barrel.rotation.z
	var mix0: float = ck.mix_knob.position.z
	var carb0: float = ck.carb_knob.position.z
	var fuel0: float = ck.fuel_valve.rotation.z
	var rb0: float = ck.rbrake_node.position.z
	var grd0: float = ck.guard_clutch.rotation.x

	# Power up & deflect all controls
	sim.S.batt = true
	sim.S.elec = true
	sim.S.avion = true
	sim.S.clutch = true
	sim.S.key = 3
	sim.S.mix = false
	sim.S.carb = 1.0
	sim.S.fuelV = false
	sim.S.rbrake = true
	sim.S.thr = 0.85
	sim.C.cx = 0.75
	sim.C.cy = -0.75
	sim.C.coll = 0.82
	sim.C.ped = 0.80
	for _i in 18:
		heli.animate(0.05, float(_i) * 0.05)

	chk(not ck.cyc_pivot.rotation.is_equal_approx(cyc0), "R44_CyclicPivot animates with C.cx/cy")
	chk(not ck.col_pivot.rotation.is_equal_approx(col0), "R44_CollectivePivot animates with C.coll")
	chk(not ck.twist_pivot.rotation.is_equal_approx(tw0), "R44_TwistGripPivot animates with throttle")
	chk(absf(ck.ped_l.position.z - pl0) > 0.02 and absf(ck.ped_r.position.z - pr0) > 0.02, "R44_Pedal_L/R animate differentially with C.ped")
	chk(absf(ck.key_barrel.rotation.z - key0) > 0.1, "R44_KeyBarrel rotates with S.key")
	chk(absf(ck.mix_knob.position.z - mix0) > 0.015, "R44_MixKnob pulls out when cut")
	chk(absf(ck.carb_knob.position.z - carb0) > 0.015, "R44_CarbKnob pulls out with S.carb")
	chk(absf(ck.fuel_valve.rotation.z - fuel0) > 0.5, "R44_FuelValve rotates when closed")
	chk(absf(ck.rbrake_node.position.z - rb0) > 0.015, "R44_RotorBrakeT pulls out with S.rbrake")
	chk(absf(ck.guard_clutch.rotation.x - grd0) > 0.3, "R44_Guard_clutch flips open when clutch engaged")

	var f_hash_1: String = str(ck._panel_vps["front"].last_hash)
	var p_hash_1: String = str(ck._panel_vps["ped"].last_hash)
	chk(f_hash_1 != f_hash_0 and p_hash_1 != p_hash_0, "Dirty-key hashes update for both front_vp and ped_vp")
	if DisplayServer.get_name() != "headless":
		await process_frame
		await process_frame
		var f_px_1 := _vp_image_hash(f_vp)
		var p_px_1 := _vp_image_hash(p_vp)
		chk(f_px_1 != "" and f_px_1 != f_px_0, "front_vp SubViewport rendered pixels change when powered")
		chk(p_px_1 != "" and p_px_1 != p_px_0, "ped_vp SubViewport rendered pixels change when Garmin avionics powered")

	root.remove_child(heli)
	heli.free()


# ------------------------------------------------------------------------------
# 5. Warm Amber Night Lighting Calibration (#ffb866, zero blowout)
# ------------------------------------------------------------------------------

func _test_amber_night_lighting_bounds() -> void:
	print("\n=== 5. R44 Warm Amber Night Lighting Calibration (#ffb866) ===")
	var sim := Sim.new("r44")
	var heli := R44.new(sim)
	root.add_child(heli)

	sim.S.batt = true
	sim.S.elec = true
	sim.S.dome = false
	heli.animate(0.05, 0.5)
	var fill_day: float = heli.ck_fill_light.light_energy

	sim.S.dome = true
	for _i in 10:
		heli.animate(0.05, 1.0 + float(_i) * 0.05)

	var ck := heli.ext_ck
	var dl: OmniLight3D = ck._dome_light
	var pl: OmniLight3D = ck._panel_light
	var fl: OmniLight3D = ck._fill_light
	chk(dl.light_color.r > dl.light_color.g and dl.light_color.g > dl.light_color.b,
		"R44_DomeLight is warm amber (r=%.2f > g=%.2f > b=%.2f)" % [dl.light_color.r, dl.light_color.g, dl.light_color.b])
	chk(dl.light_energy >= 0.25 and dl.light_energy <= 0.80 and pl.light_energy >= 0.25 and pl.light_energy <= 0.80,
		"Night dome & panel light energies in [0.25, 0.80] (dome=%.2f, panel=%.2f)" % [dl.light_energy, pl.light_energy])
	chk(fl.light_energy <= 0.06 and fl.light_energy < fill_day,
		"ck_fill_light <= 0.06 at night and dims from day (%.3f -> %.3f)" % [fill_day, fl.light_energy])
	chk(not dl.shadow_enabled and not pl.shadow_enabled and not fl.shadow_enabled,
		"All 3 cockpit OmniLight3Ds are shadowless")

	var n_e := float((ck._panel_vps["front"].mat as ShaderMaterial).get_shader_parameter("night_energy"))
	chk(n_e > 0.35 and n_e < 0.85, "robinson_panel.gdshader night_energy in (0.35, 0.85) (got %.2f)" % n_e)

	root.remove_child(heli)
	heli.free()


# ------------------------------------------------------------------------------
# 6. Flight Manual ('M') _gauge_guide() Compatibility & Hover Check
# ------------------------------------------------------------------------------

func _test_manual_gauge_guide_and_hover() -> void:
	print("\n=== 6. R44 Flight Manual (_gauge_guide) & Hover Stability ===")
	var main_script := load("res://scripts/main.gd")
	main_script.aircraft = ""
	var main_scene := load("res://main.tscn") as PackedScene
	chk(main_scene != null, "main.tscn loads for R44 manual & hover test")
	if main_scene == null:
		return
	var m := main_scene.instantiate()
	root.add_child(m)
	await process_frame
	m.AUTO.clear()
	main_script.aircraft = "r44"
	m._build_scene("r44", false)
	await process_frame

	m.ui.toggle_manual()
	await process_frame
	var man_ok: bool = (m.ui.man != null and m.ui.man.visible)
	var man_txt: String = m.ui.man_t.get_parsed_text() if m.ui.man_t != null else ""
	chk(man_ok, "R44 Flight Manual opens cleanly via main.ui.toggle_manual()")
	chk("ALTIMETER" in man_txt and man_txt.length() > 200,
		"R44 Flight Manual _gauge_guide() renders 16-dial guide including ALTIMETER ('galt')")
	m.ui.toggle_manual()

	# Step sim hover for 3s to confirm liftoff stability
	m.quick()
	m.sim.C.coll = 0.72
	for _i in 60:
		m.sim.step(0.05)
	chk(m.sim.agl > 0.4 and is_finite(m.sim.p.y) and Sim.euler_yxz(m.sim.q).length() < 0.6,
		"R44 lifts off and hovers cleanly (agl=%.2fm)" % m.sim.agl)

	m.queue_free()
	main_script.aircraft = ""
	await process_frame


# ------------------------------------------------------------------------------
# 7. Forward+ GPU Screenshot Capture (-- --shot-dir="<dir>")
# ------------------------------------------------------------------------------

func _capture_screenshots(out_dir: String) -> void:
	if DisplayServer.get_name() == "headless":
		print("\nSkipping GPU screenshot capture in headless mode (out_dir=%s)" % out_dir)
		return
	print("\n=== 7. Capturing R44 Forward+ Screenshots to %s ===" % out_dir)
	DirAccess.make_dir_recursive_absolute(out_dir)

	var main_script := load("res://scripts/main.gd")
	main_script.aircraft = ""
	var main_scene := load("res://main.tscn") as PackedScene
	chk(main_scene != null, "main.tscn loads for R44 Forward+ capture")
	if main_scene == null:
		return
	var m := main_scene.instantiate()
	root.add_child(m)
	await process_frame
	m.AUTO.clear()
	main_script.aircraft = "r44"
	m._build_scene("r44", false)
	await process_frame

	m.ui.visible = false
	m.paused = true
	m.apply_quality(2)
	m.quick()
	m.sim.S.elec = true
	m.sim.S.avion = true
	m.heli.position = m.sim.p
	m.heli.quaternion = m.sim.q
	await process_frame
	await process_frame

	var shots := [
		{name = "01_pilot_eye_day.png",         tod = 13.5, dome = false, cam = 0, fov = 68.0, look = {y = -0.18, p = -0.18}},
		{name = "02_pilot_eye_amber_night.png", tod = 22.5, dome = true,  cam = 0, fov = 68.0, look = {y = -0.18, p = -0.18}},
		{name = "03_front_gauges_closeup.png",  tod = 13.5, dome = false, fov = 42.0, m_pos = Vector3(0.06, 1.38, -0.78), m_at = Vector3(-0.04, 1.21, -1.42)},
		{name = "04_garmin_pedestal_closeup.png", tod = 13.5, dome = false, fov = 44.0, m_pos = Vector3(0.18, 1.18, -0.78), m_at = Vector3(0.00, 0.78, -1.36)},
		{name = "05_rear_cabin_4seats.png",     tod = 13.5, dome = false, fov = 68.0, m_pos = Vector3(0.00, 1.56, -0.92), m_at = Vector3(0.00, 1.05, 0.85)},
		{name = "06_ext_front_port.png",        tod = 13.5, dome = false, fov = 48.0, h_pos = Vector3(-5.2, 1.6, -5.8), h_at = Vector3(0.0, 0.25, -0.2)},
		{name = "07_ext_side_starboard.png",    tod = 13.5, dome = false, fov = 45.0, h_pos = Vector3(8.5, 1.2, 1.8), h_at = Vector3(0.0, 0.25, 1.8)},
		{name = "08_ext_rear_port.png",         tod = 13.5, dome = false, fov = 48.0, h_pos = Vector3(-6.2, 1.8, 6.2), h_at = Vector3(0.0, 0.30, 1.4)},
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
