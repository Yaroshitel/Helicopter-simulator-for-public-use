extends SceneTree
## Acceptance, render-budget, sightline, SubViewport dirty-key, Catalog ray-picking,
## amber night-lighting, cold-and-dark, and Forward+ visual-capture suite for R22 Beta II.
##
## Headless check (from native/):
##   Godot_v4.4.1-stable_win64.exe --headless -s tools/test_r22_cockpit.gd
##
## Forward+ GPU screenshot capture (from native/):
##   Godot_v4.4.1-stable_win64.exe --path . -s tools/test_r22_cockpit.gd -- --shot-dir="<dir>"

const GLB_PATH := "res://models/r22.glb"

const MAX_TRIS := 120000
const MIN_REWORK_TRIS := 25000
const MAX_MESH_OBJECTS := 220
const MAX_MATERIALS := 22
const MAX_RAW_TEXELS := 32000000
const MAX_VRAM_MB := 180.0
const MAX_GLB_BYTES := 35 * 1024 * 1024

const REQ_NODES := [
	"R22_MainHull", "R22_InteriorHull", "R22_FrameJambs", "WindscreenCenterPost",
	"R22_CanopyGlass_Windscreen", "R22_WindowGlass_Doors", "R22_WindowGlass_Chin",
	"R22_MastFairing", "R22_Crankcase", "R22_FanScroll", "R22_Muffler",
	"MainRotorHub", "TailRotorHub", "SkidTube_L", "SkidTube_R",
	"NavLeft", "NavRight", "NavTail", "StrobeTop", "StrobeBot", "LandingLight",
	"R22_PilotCockpit", "R22_CockpitTub", "R22_Chair_Pilot", "R22_Chair_Student", "R22_Partition",
	"R22_PanelAnchor_Front", "R22_PanelAnchor_Pedestal",
	"R22_FrontDashboard", "R22_Pedestal",
	"R22_CyclicPivot", "R22_CollectivePivot", "R22_TwistGripPivot", "R22_Pedal_L", "R22_Pedal_R",
	"R22_KeyBarrel", "R22_MixKnob", "R22_CarbKnob", "R22_FuelValve", "R22_RotorBrakeT",
	"R22_Guard_clutch", "R22_Sw_clutch", "R22_Sw_batt", "R22_Sw_alt", "R22_Sw_avion",
	"R22_Sw_gov", "R22_Sw_strobe", "R22_Sw_nav", "R22_Sw_ldg", "R22_Sw_dome",
	"R22_GaugeGlass_Front", "R22_GaugeGlass_Ped", "R22_DomeLens",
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
	_test_glb_budgets_and_nodes()
	_test_sightlines_and_no_fallback()
	await _test_subviewports_dirty_key_and_picking()
	_test_animations_cold_dark_and_night_lighting()
	_test_piston_start_and_sim()

	if shot_dir != "":
		await _capture_screenshots(shot_dir)

	print("\nR22 COCKPIT TEST FAILS: ", fails)
	quit(1 if fails > 0 else 0)


func _resolve_shot_dir() -> String:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--shot-dir="):
			return a.trim_prefix("--shot-dir=")
		if a.begins_with("--shot="):
			return a.trim_prefix("--shot=").get_base_dir()
	return OS.get_environment("R22_SHOT_DIR")


func _find_node(n: Node, target: String) -> Node3D:
	if n == null:
		return null
	if n is Node3D and (n.name == target or n.name.begins_with(target + ".")):
		return n as Node3D
	for c in n.get_children():
		var f := _find_node(c, target)
		if f != null:
			return f
	return null


func _collect_meshes(n: Node, out: Array[MeshInstance3D]) -> void:
	if n is MeshInstance3D:
		out.append(n as MeshInstance3D)
	for c in n.get_children():
		_collect_meshes(c, out)


func _vp_image_hash(vp: SubViewport) -> String:
	if vp == null or vp.get_texture() == null:
		return ""
	var img := vp.get_texture().get_image()
	if img == null or img.is_empty():
		return ""
	var ctx := HashingContext.new()
	ctx.start(HashingContext.HASH_MD5)
	ctx.update(img.get_data())
	return ctx.finish().hex_encode()


# ------------------------------------------------------------------------------
# 1. GLB Budget, Node Completeness & Forbidden Name Audit
# ------------------------------------------------------------------------------

func _test_glb_budgets_and_nodes() -> void:
	print("\n=== 1. R22 GLB Budgets & Required Nodes ===")
	chk(FileAccess.file_exists(GLB_PATH), "r22.glb exists")
	var f := FileAccess.open(GLB_PATH, FileAccess.READ)
	var bytes := f.get_length() if f != null else 0
	chk(bytes > 0 and bytes <= MAX_GLB_BYTES, "GLB size %.2f MiB <= 35 MiB" % [bytes / 1048576.0])

	var doc := GLTFDocument.new()
	var st := GLTFState.new()
	var err := doc.append_from_file(ProjectSettings.globalize_path(GLB_PATH), st)
	chk(err == OK, "GLTFDocument loads r22.glb cleanly")
	if err != OK:
		return

	var tex_images := st.get_images()
	var total_texels := 0
	for tex in tex_images:
		if tex == null:
			continue
		var img := (tex as Texture2D).get_image()
		if img == null or img.is_empty():
			continue
		total_texels += img.get_width() * img.get_height()
	var est_vram_mb := float(total_texels) * 4.0 * (4.0 / 3.0) / 1048576.0
	chk(total_texels <= MAX_RAW_TEXELS, "Raw texture pixels %.2fM <= 32.0M" % [float(total_texels) / 1e6])
	chk(est_vram_mb <= MAX_VRAM_MB, "Estimated RGBA8+mip VRAM %.2f MB <= 180.0 MB" % est_vram_mb)

	var scn := doc.generate_scene(st)
	var meshes: Array[MeshInstance3D] = []
	_collect_meshes(scn, meshes)

	var total_tris := 0
	var mat_ids := {}
	var bad_names := []
	for mi in meshes:
		var nm_low := mi.name.to_lower()
		if "seat" in nm_low or "bulkhead" in nm_low:
			bad_names.append(mi.name)
		if mi.mesh != null:
			for si in mi.mesh.get_surface_count():
				var st_arr := mi.mesh.surface_get_arrays(si)
				if st_arr.size() > Mesh.ARRAY_INDEX and st_arr[Mesh.ARRAY_INDEX] is PackedInt32Array:
					total_tris += (st_arr[Mesh.ARRAY_INDEX] as PackedInt32Array).size() / 3
				elif st_arr.size() > Mesh.ARRAY_VERTEX and st_arr[Mesh.ARRAY_VERTEX] is PackedVector3Array:
					total_tris += (st_arr[Mesh.ARRAY_VERTEX] as PackedVector3Array).size() / 3
				var m := mi.get_active_material(si)
				if m != null:
					mat_ids[m.get_instance_id()] = m.resource_name

	chk(meshes.size() <= MAX_MESH_OBJECTS, "Mesh count %d <= %d" % [meshes.size(), MAX_MESH_OBJECTS])
	chk(total_tris >= MIN_REWORK_TRIS and total_tris <= MAX_TRIS, "Triangle count %d in [%d, %d]" % [total_tris, MIN_REWORK_TRIS, MAX_TRIS])
	chk(mat_ids.size() <= MAX_MATERIALS, "Unique material count %d <= %d" % [mat_ids.size(), MAX_MATERIALS])
	chk(bad_names.is_empty(), "No mesh contains 'seat' or 'bulkhead' (%s)" % str(bad_names))

	var missing := []
	for rn in REQ_NODES:
		if _find_node(scn, rn) == null:
			missing.append(rn)
	chk(missing.is_empty(), "All required R22 nodes present (missing=%s)" % str(missing))

	scn.free()


# ------------------------------------------------------------------------------
# 2. Sightlines, Glass Override & Zero Primitive Fallback Audit
# ------------------------------------------------------------------------------

func _test_sightlines_and_no_fallback() -> void:
	print("\n=== 2. Sightline Cutouts, Glass Overrides & Zero Fallback Audit ===")
	var sim := Sim.new("r22")
	var heli := GlbHeli.new(sim)
	root.add_child(heli)

	chk(heli.ext_ck != null, "GlbHeli automatically attaches R22Cockpit via ext_ck")

	# Audit zero PrimitiveMesh fallbacks inside model/cockpit
	var hit_nodes := {}
	for h in heli.hits:
		hit_nodes[h.node] = true
	var meshes: Array[MeshInstance3D] = []
	_collect_meshes(heli.model, meshes)
	var prim_leaks := []
	var glass_ok := true
	var canopy_antiglare_ok := true
	for mi in meshes:
		if mi.mesh is PrimitiveMesh:
			var v_blur: Variant = heli.blur
			var v_nav: Variant = heli.navL
			var v_str: Variant = heli.strobeL
			var in_blur: bool = (mi in (v_blur as Array)) if (v_blur is Array) else (mi == v_blur)
			var in_nav: bool = (mi in (v_nav as Array)) if (v_nav is Array) else (mi == v_nav)
			var in_str: bool = (mi in (v_str as Array)) if (v_str is Array) else (mi == v_str)
			var is_allowed: bool = (mi.mesh is QuadMesh and mi.material_override in heli.panel_mats) \
				or in_nav or in_str or in_blur \
				or hit_nodes.has(mi) \
				or mi.material_override == heli.ldg_lens
			if not is_allowed:
				prim_leaks.append(mi.name)
		if mi.name.begins_with("R22_CanopyGlass") or mi.name.begins_with("R22_WindowGlass") or mi.name.begins_with("R22_GaugeGlass"):
			var mat := mi.material_override as StandardMaterial3D
			if mat == null or mat.albedo_color.a > 0.16 or mat.roughness > 0.05 or mat.clearcoat < 0.99 or mi.cast_shadow != GeometryInstance3D.SHADOW_CASTING_SETTING_OFF:
				glass_ok = false
			if mi.name.begins_with("R22_CanopyGlass") or mi.name.begins_with("R22_WindowGlass"):
				if mat == null or mat.albedo_color.v > 0.25 or mat.cull_mode != BaseMaterial3D.CULL_BACK:
					canopy_antiglare_ok = false
	chk(prim_leaks.is_empty(), "Zero legacy PrimitiveMesh fallbacks in R22 cockpit (visible & hidden, leaks=%s)" % str(prim_leaks))
	chk(glass_ok, "All R22 glazing explicitly overridden (alpha<=0.16, rough<=0.05, clearcoat=1.0, shadow=OFF)")
	chk(canopy_antiglare_ok, "R22 CanopyGlass/WindowGlass uses dark anti-glare tint (v<=0.25) + CULL_BACK")

	# Raycast from cam_seat() through windscreen (port & stbd), doors (port & stbd), and chin toe-windows
	var eye_l := heli.cam_seat() - Vector3(0.0, float(heli.spec.model_y), 0.0)
	var inv_mdl := heli.model.global_transform.affine_inverse()
	var hull_mi := _find_node(heli.model, "R22_MainHull") as MeshInstance3D
	var int_mi := _find_node(heli.model, "R22_InteriorHull") as MeshInstance3D
	var jamb_mi := _find_node(heli.model, "R22_FrameJambs") as MeshInstance3D
	var block_faces := []
	for bm_pair in [
		["hull", hull_mi],
		["int", int_mi],
		["jamb", jamb_mi],
	]:
		var b_name: String = bm_pair[0]
		var b_mi: MeshInstance3D = bm_pair[1]
		if b_mi == null or b_mi.mesh == null:
			continue
		var xf_b := inv_mdl * b_mi.global_transform
		var faces := b_mi.mesh.get_faces()
		var sights := [
			["windscreen_stbd", Vector3( 0.24, -0.02, -0.95)],
			["windscreen_port", Vector3(-0.24, -0.02, -0.95)],
			["door_stbd",       Vector3( 0.96,  0.02, -0.10)],
			["door_port",       Vector3(-0.96,  0.02, -0.10)],
			["chin_stbd",       Vector3( 0.30, -0.56, -0.78)],
			["chin_port",       Vector3(-0.30, -0.56, -0.78)],
		]
		for sg in sights:
			var s_nm: String = sg[0]
			var s_dir: Vector3 = (sg[1] as Vector3).normalized()
			var max_d := 2.4
			for i in range(0, faces.size(), 3):
				var v0 := xf_b * faces[i]
				var v1 := xf_b * faces[i + 1]
				var v2 := xf_b * faces[i + 2]
				var hit_p = Geometry3D.ray_intersects_triangle(eye_l, s_dir, v0, v1, v2)
				if hit_p != null:
					var d := eye_l.distance_to(hit_p as Vector3)
					if d > 0.08 and d < max_d:
						block_faces.append("%s:%s(%.2fm)" % [s_nm, b_name, d])
						break

	chk(block_faces.is_empty(), "Window sightlines completely unobstructed from cam_seat() (hits=%s)" % str(block_faces))

	root.remove_child(heli)
	heli.free()


# ------------------------------------------------------------------------------
# 3. SubViewport UPDATE_ONCE, Dirty-Key & Bidirectional Catalog Picking
# ------------------------------------------------------------------------------

func _test_subviewports_dirty_key_and_picking() -> void:
	print("\n=== 3. SubViewport Dirty-Key & Catalog <-> Hitbox Picking ===")
	var sim := Sim.new("r22")
	sim.S.batt = true
	sim.S.avion = true
	var heli := GlbHeli.new(sim)
	root.add_child(heli)

	var ck = heli.ext_ck
	var vps: Dictionary = ck._panel_vps
	chk(vps.size() == 2 and vps.has("front") and vps.has("pedestal"), "Exactly 2 panel SubViewports (front, pedestal)")
	for pk in vps:
		var vp: SubViewport = vps[pk].vp
		chk(vp.render_target_update_mode == SubViewport.UPDATE_ONCE and vp.msaa_2d == Viewport.MSAA_2X,
			"VP %s configured UPDATE_ONCE + MSAA_2X" % pk)

	heli.animate(0.05, 0.2)
	heli.redraw_panels()
	if DisplayServer.get_name() != "headless":
		await process_frame
		await process_frame

	var f_vp: SubViewport = vps["front"].vp
	var p_vp: SubViewport = vps["pedestal"].vp
	var fh0 := str(vps["front"].last_hash)
	var ph0 := str(vps["pedestal"].last_hash)
	var fpx0 := _vp_image_hash(f_vp) if DisplayServer.get_name() != "headless" else ""
	var ppx0 := _vp_image_hash(p_vp) if DisplayServer.get_name() != "headless" else ""

	# Trigger state changes -> dirty keys & rendered pixels must change
	sim.S.avion = false
	sim.S.rbrake = false
	sim.S.carb = 0.8
	heli.animate(0.15, 0.5)
	chk(str(vps["front"].last_hash) != fh0, "front SubViewport dirty-key updates on avionics/rbrake change")
	chk(str(vps["pedestal"].last_hash) != ph0, "pedestal SubViewport dirty-key updates on avionics/carb change")
	if DisplayServer.get_name() != "headless":
		await process_frame
		await process_frame
		chk(_vp_image_hash(f_vp) != fpx0 and _vp_image_hash(f_vp) != "", "front SubViewport pixels actually changed")
		chk(_vp_image_hash(p_vp) != ppx0 and _vp_image_hash(p_vp) != "", "pedestal SubViewport pixels actually changed")

	# Bidirectional Catalog <-> heli.hits coverage + cam_seat() unobstructed ray-picking
	var ctrl := Catalog.build(sim)
	var hit_ids := {}
	for h in heli.hits:
		hit_ids[str(h.id)] = true

	var req_ctrls := [
		"clutch", "batt", "alt", "avion", "gov", "strobe", "nav", "ldg", "dome",
		"key", "mix", "carb", "fuelV", "rbrake", "cyc", "coll", "twist", "ped",
		"tach", "asi", "ai", "galt", "map", "vsi", "clk", "hobbs",
		"oilt", "oilp", "cht", "cat", "fuelm", "fuela", "amm", "ann",
	]
	var miss_hit := []
	var miss_cat := []
	for cid in req_ctrls:
		if not hit_ids.has(cid):
			miss_hit.append(cid)
		if not ctrl.has(cid):
			miss_cat.append(cid)
	chk(miss_hit.is_empty(), "All required R22 controls/gauges have hitboxes (missing=%s)" % str(miss_hit))
	chk(miss_cat.is_empty(), "All required R22 hitboxes exist in Catalog (missing=%s)" % str(miss_cat))

	# Every hit in heli.hits must exist in Catalog AND pick cleanly from cam_seat()
	var uncat := []
	for hid in hit_ids:
		if not ctrl.has(hid):
			uncat.append(hid)
	chk(uncat.is_empty(), "Every heli.hits entry maps to Catalog (uncovered=%s)" % str(uncat))

	var inv_h := heli.global_transform.affine_inverse()
	var eye_h := heli.cam_seat()
	var pick_fail := []
	for h in heli.hits:
		var world_c: Vector3 = (h.node as Node3D).global_position
		var local_c := inv_h * world_c
		var dir := (local_c - eye_h).normalized()
		var got := heli.pick(heli.to_global(eye_h), heli.global_transform.basis * dir, 3.0)
		if str(got) != str(h.id):
			pick_fail.append("%s(got=%s)" % [str(h.id), str(got)])
	chk(pick_fail.is_empty(), "All %d R22 hitboxes cleanly pickable from cam_seat() (failed=%s)" % [heli.hits.size(), str(pick_fail)])

	root.remove_child(heli)
	heli.free()


# ------------------------------------------------------------------------------
# 4. Animations, Cold-and-Dark Invariant & Warm Amber Night Lighting
# ------------------------------------------------------------------------------

func _test_animations_cold_dark_and_night_lighting() -> void:
	print("\n=== 4. Hardware Animations, Cold-and-Dark & Amber Night Lighting ===")
	var sim := Sim.new("r22")
	var heli := GlbHeli.new(sim)
	root.add_child(heli)
	var ck = heli.ext_ck

	# Hardware animations snapshot at resting vs active
	heli.animate(1.0, 1.0)
	var rot_sw_0: Vector3 = ck.sw_nodes["clutch"].node.rotation
	var rot_grd_0: Vector3 = ck.sw_nodes["clutch"].guard.rotation
	var rot_key_0: Vector3 = ck.key_barrel.rotation
	var pos_mix_0: Vector3 = ck.mix_knob.position
	var pos_carb_0: Vector3 = ck.carb_knob.position
	var rot_fv_0: Vector3 = ck.fuel_valve.rotation
	var pos_rb_0: Vector3 = ck.rbrake_t.position
	var rot_cyc_0: Vector3 = ck.cyc_pivot.rotation
	var rot_col_0: Vector3 = ck.col_pivot.rotation
	var rot_tw_0: Vector3 = ck.twist_pivot.rotation
	var pos_ped_0: Vector3 = ck.ped_l.position

	sim.S.clutch = true
	sim.S.key = 4
	sim.S.mix = true
	sim.S.carb = 1.0
	sim.S.fuelV = true
	sim.S.rbrake = false
	sim.S.thr = 0.85
	sim.C.cx = 0.65
	sim.C.cy = -0.55
	sim.C.coll = 0.82
	sim.C.ped = 0.70
	for _i in 20:
		heli.animate(0.1, 2.0)

	chk(rot_sw_0.distance_to(ck.sw_nodes["clutch"].node.rotation) > 0.3, "Clutch toggle animates")
	chk(rot_grd_0.distance_to(ck.sw_nodes["clutch"].guard.rotation) > 0.5, "Red clutch guard flips up cleanly")
	chk(rot_key_0.distance_to(ck.key_barrel.rotation) > 0.5, "Ignition key barrel rotates")
	chk(pos_mix_0.distance_to(ck.mix_knob.position) > 0.01, "Mixture knob translates along pedestal normal")
	chk(pos_carb_0.distance_to(ck.carb_knob.position) > 0.01, "Carb heat knob translates along pedestal normal")
	chk(rot_fv_0.distance_to(ck.fuel_valve.rotation) > 0.5, "Fuel valve lever rotates")
	chk(pos_rb_0.distance_to(ck.rbrake_t.position) > 0.01, "Rotor brake T-handle slides")
	chk(rot_cyc_0.distance_to(ck.cyc_pivot.rotation) > 0.08, "Robinson T-bar cyclic pitches/rolls")
	chk(rot_col_0.distance_to(ck.col_pivot.rotation) > 0.05, "Dual collective pivot raises")
	chk(rot_tw_0.distance_to(ck.twist_pivot.rotation) > 0.2, "Throttle twist grip twists")
	chk(pos_ped_0.distance_to(ck.ped_l.position) > 0.01, "Anti-torque pedals translate oppositely")

	# Cold-and-dark unpowered invariant EVEN IF dome == true!
	sim.S.batt = false
	sim.S.elec = false
	sim.S.dome = true
	heli.animate(0.1, 3.0)

	var omni_cnt := 0
	var max_cd_light := 0.0
	for l in [ck._light_dome, ck._light_panel, ck._light_ped]:
		if l != null:
			omni_cnt += 1
			chk(not l.shadow_enabled, "R22 OmniLight3D %s is shadowless" % l.name)
			max_cd_light = maxf(max_cd_light, l.light_energy)
	chk(omni_cnt <= 3 and omni_cnt == 3, "Cockpit uses <= 3 OmniLight3Ds (%d)" % omni_cnt)
	chk(max_cd_light <= 0.001, "Cold-and-dark (batt=false, elec=false, dome=true): all lights <= 0.001 (%.4f)" % max_cd_light)

	var cd_shader_ok := true
	for pm in heli.panel_mats:
		if pm is ShaderMaterial:
			var shm := pm as ShaderMaterial
			if float(shm.get_shader_parameter("emission_base")) > 0.001 \
				or float(shm.get_shader_parameter("backlight_energy")) > 0.001 \
				or float(shm.get_shader_parameter("night_energy")) > 0.001:
				cd_shader_ok = false
	chk(cd_shader_ok, "Cold-and-dark: robinson_panel.gdshader emissions/backlight/night <= 0.001")

	var cd_bmat_ok := true
	for bm in ck._blender_panel_mats:
		if (bm as StandardMaterial3D).emission_energy_multiplier > 0.001:
			cd_bmat_ok = false
	chk(cd_bmat_ok and not ck._blender_panel_mats.is_empty(), "Cold-and-dark: R22_CockpitPanels emission <= 0.001")

	# Powered Warm Amber Night Mode (#ffb866)
	sim.S.batt = true
	sim.S.dome = true
	heli.animate(0.1, 4.0)
	var dome_e: float = ck._light_dome.light_energy
	var panel_e: float = ck._light_panel.light_energy
	var ped_e: float = ck._light_ped.light_energy
	var fill_e: float = heli.ck_fill_light.light_energy if heli.ck_fill_light != null else 0.0
	var night_sum: float = dome_e + panel_e + ped_e
	chk(dome_e >= 0.25 and dome_e <= 0.80,
		"Warm amber dome light calibrated in [0.25, 0.80] (%.2f)" % dome_e)
	chk(panel_e >= 0.25 and panel_e <= 0.80,
		"Warm amber panel light calibrated in [0.25, 0.80] (%.2f)" % panel_e)
	chk(fill_e <= 0.035,
		"ck_fill_light <= 0.035 at night (%.3f)" % fill_e)
	chk(night_sum <= 0.90,
		"Total night cockpit OmniLight energy <= 0.90 without blowout (sum=%.3f)" % night_sum)
	chk(ck._light_dome.light_color.r > ck._light_dome.light_color.b and ck._light_dome.light_color.g > ck._light_dome.light_color.b,
		"Dome light tint is warm amber #ffb866")

	var night_sh_ok := true
	for pm in heli.panel_mats:
		if pm is ShaderMaterial:
			var shm := pm as ShaderMaterial
			var ne := float(shm.get_shader_parameter("night_energy"))
			var ble := float(shm.get_shader_parameter("backlight_energy"))
			if ne < 0.40 or ne > 0.65 or ble < 0.35 or ble > 0.60:
				night_sh_ok = false
	chk(night_sh_ok, "Warm amber night shader night_energy in [0.40, 0.65] and backlight_energy in [0.35, 0.60]")

	var night_bmat_ok := true
	for bm in ck._blender_panel_mats:
		var std := bm as StandardMaterial3D
		if std.emission_operator != BaseMaterial3D.EMISSION_OP_MULTIPLY or std.emission.r <= std.emission.b or std.emission_energy_multiplier > 0.85 or std.emission_energy_multiplier < 0.15:
			night_bmat_ok = false
	chk(night_bmat_ok, "R22_CockpitPanels uses EMISSION_OP_MULTIPLY + calibrated warm amber night glow")

	root.remove_child(heli)
	heli.free()


# ------------------------------------------------------------------------------
# 5. Piston Engine Start & Rotor Spin-up Stability
# ------------------------------------------------------------------------------

func _test_piston_start_and_sim() -> void:
	print("\n=== 5. R22 Piston Start & Hover Stability ===")
	var sim := Sim.new("r22")
	sim.S.batt = true
	sim.S.alt = true
	sim.S.gov = true
	sim.S.clutch = true
	sim.S.fuelV = true
	sim.S.mix = true
	sim.S.rbrake = false
	sim.S.key = 4
	sim.S.twist = 0.25
	for _i in 100:
		sim.step(0.02)
	sim.S.key = 3
	sim.S.twist = 1.0
	for _i in 800:
		sim.step(0.02)
	chk(bool(sim.S.running) and (sim.Om / maxf(sim.Om0, 0.001)) > 0.85 and not sim.is_crashed,
		"R22 starts cleanly with piston checklist (running=%s, rpm=%.2f)" % [str(sim.S.running), sim.Om / maxf(sim.Om0, 0.001)])


# ------------------------------------------------------------------------------
# 6. Forward+ GPU Screenshot Capture (-- --shot-dir="<dir>")
# ------------------------------------------------------------------------------

func _capture_screenshots(out_dir: String) -> void:
	if DisplayServer.get_name() == "headless":
		print("\nSkipping GPU screenshot capture in headless mode (out_dir=%s)" % out_dir)
		return
	print("\n=== 6. Capturing R22 Forward+ Screenshots to %s ===" % out_dir)
	DirAccess.make_dir_recursive_absolute(out_dir)

	var main_script := load("res://scripts/main.gd")
	main_script.aircraft = ""
	var main_scene := load("res://main.tscn") as PackedScene
	chk(main_scene != null, "main.tscn loads for R22 Forward+ capture")
	if main_scene == null:
		return
	var m := main_scene.instantiate()
	root.add_child(m)
	await process_frame
	m.AUTO.clear()
	main_script.aircraft = "r22"
	m._build_scene("r22", false)
	await process_frame

	m.ui.visible = false
	m.paused = true
	m.apply_quality(2)
	m.quick()
	m.sim.S.batt = true
	m.sim.S.elec = true
	m.sim.S.avion = true
	m.sim.S.alt = true
	m.sim.S.gov = true
	m.sim.S.clutch = true
	m.heli.position = m.sim.p
	m.heli.quaternion = m.sim.q
	await process_frame
	await process_frame

	var shots := [
		{name = "01_ext_quarter.png",         tod = 13.5, dome = false, batt = true,  fov = 48.0, h_pos = Vector3(-4.2, 1.3, -4.4), h_at = Vector3(0.0, 0.35, -0.4)},
		{name = "02_ext_engine_truss.png",    tod = 13.5, dome = false, batt = true,  fov = 44.0, h_pos = Vector3( 2.3, 0.55, 1.9), h_at = Vector3(0.0, 0.20, 0.25)},
		{name = "03_ck_front_day.png",        tod = 13.5, dome = false, batt = true,  cam = 0, fov = 56.0, look = {y = 0.06, p = -0.18}},
		{name = "04_ck_pedestal_day.png",     tod = 13.5, dome = false, batt = true,  fov = 46.0, m_pos = Vector3(0.18, 1.24, -0.58), m_at = Vector3(0.0, 0.72, -1.12)},
		{name = "05_ck_controls_day.png",     tod = 13.5, dome = false, batt = true,  fov = 62.0, m_pos = Vector3(0.28, 1.34, -0.42), m_at = Vector3(0.02, 0.65, -0.95)},
		{name = "06_ck_front_amber_night.png",tod = 22.5, dome = true,  batt = true,  cam = 0, fov = 62.0, look = {y = 0.05, p = -0.18}},
		{name = "07_ck_cold_and_dark.png",    tod = 22.5, dome = true,  batt = false, elec = false, avion = false, cam = 0, fov = 62.0, look = {y = 0.05, p = -0.18}},
	]

	for sh in shots:
		m.TOD.h = float(sh.tod)
		m.TOD.speed = 0.0
		m._last_tod = -1.0
		m.sim.S.batt = bool(sh.get("batt", true))
		m.sim.S.elec = bool(sh.get("elec", m.sim.S.batt))
		m.sim.S.avion = bool(sh.get("avion", m.sim.S.batt))
		m.sim.S.dome = bool(sh.get("dome", false))
		m.fov = float(sh.get("fov", 60.0))
		m.cam.fov = m.fov
		m.heli.position = m.sim.p
		m.heli.quaternion = m.sim.q
		for _k in 8:
			m.heli.animate(0.05, 1.0 + _k * 0.05)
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
