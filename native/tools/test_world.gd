extends SceneTree
## Headless verification of all M4 world assets, textures, shaders, and WorldBuilder contracts.
## Run from native/: godot --headless -s tools/test_world.gd

var fails := 0

func chk(cond: bool, msg: String) -> void:
	if cond:
		print("  OK  ", msg)
	else:
		printerr("  FAIL ", msg)
		fails += 1

func _count_tris_in_scene(n: Node) -> int:
	var t := 0
	if n is MeshInstance3D:
		var mi := n as MeshInstance3D
		if mi.mesh != null:
			for s in mi.mesh.get_surface_count():
				var arr := mi.mesh.surface_get_arrays(s)
				var idx = arr[Mesh.ARRAY_INDEX]
				if idx != null and idx.size() > 0:
					t += idx.size() / 3
				elif arr[Mesh.ARRAY_VERTEX] != null:
					t += arr[Mesh.ARRAY_VERTEX].size() / 3
	for c in n.get_children():
		t += _count_tris_in_scene(c)
	return t

func _tri_budget(fname: String) -> int:
	if fname in ["tree_deciduous_far.glb", "tree_conifer_far.glb", "grass_clump.glb"]:
		return 250
	if fname.begins_with("tree_") or fname == "vineyard_row.glb":
		return 1800
	if fname.begins_with("house_") or fname.begins_with("panel_block_") or fname == "car_sedan.glb":
		return 2500
	if fname in ["church.glb", "airfield_hangar.glb", "airfield_tower.glb", "train_loco.glb"] or fname.begins_with("plant_"):
		return 12000
	return 2500

func _check_world_glbs() -> void:
	print("\n=== Checking native/models/world/*.glb ===")
	var req_glbs := [
		"house_private_a.glb", "house_private_b.glb",
		"panel_block_k5.glb", "panel_block_k5s.glb", "panel_block_p9.glb", "panel_block_t12.glb",
		"plant_hall.glb", "plant_chimney.glb", "plant_gastank.glb", "plant_conveyor.glb",
		"church.glb",
		"airfield_hangar.glb", "airfield_tower.glb", "airfield_office.glb", "airfield_fueltank.glb", "windsock.glb", "floodlight_mast.glb",
		"tree_deciduous_a.glb", "tree_deciduous_b.glb", "tree_deciduous_far.glb",
		"tree_conifer_a.glb", "tree_conifer_b.glb", "tree_conifer_far.glb",
		"tree_cypress.glb", "vineyard_row.glb", "grass_clump.glb",
		"car_sedan.glb", "train_loco.glb", "train_wagon.glb", "train_tanker.glb",
		"bridge_abutment.glb", "bridge_span.glb", "bridge_pier.glb",
		"pylon.glb", "streetlight.glb",
	]
	var da := DirAccess.open("res://models/world")
	chk(da != null, "res://models/world directory opens")
	if da == null:
		return
	var found_glbs := {}
	da.list_dir_begin()
	var fn := da.get_next()
	while fn != "":
		if da.current_is_dir() and not fn.begins_with("."):
			chk(false, "Flat directory check: unexpected subdir in models/world: " + fn)
		elif fn.ends_with(".glb"):
			found_glbs[fn] = true
		fn = da.get_next()
	da.list_dir_end()

	for req in req_glbs:
		chk(found_glbs.has(req), "Required GLB present: " + req)

	var gltf := GLTFDocument.new()
	for gname in found_glbs:
		var path := "res://models/world/" + str(gname)
		var bytes := FileAccess.get_file_as_bytes(path)
		chk(bytes.size() > 0 and bytes.size() <= 12 * 1024 * 1024, "%s size valid (%d KB)" % [gname, int(bytes.size() / 1024)])
		var st := GLTFState.new()
		var err := gltf.append_from_buffer(bytes, "", st)
		chk(err == OK, "%s parses via GLTFDocument (err=%d)" % [gname, err])
		if err == OK:
			var sc := gltf.generate_scene(st)
			var tris := _count_tris_in_scene(sc)
			var budget := _tri_budget(str(gname))
			chk(tris > 0 and tris <= budget, "%s tris=%d <= %d" % [gname, tris, budget])
			sc.free()

func _check_world_pngs() -> void:
	print("\n=== Checking native/textures/world/*.png ===")
	var req_pngs := [
		"foliage_leaf_alb.png", "foliage_leaf_nrm.png",
		"foliage_needle_alb.png", "foliage_needle_nrm.png",
		"bark_alb.png", "bark_nrm.png", "grass_clump.png",
		"terrain_meadow_alb.png", "terrain_meadow_nrm.png",
		"terrain_forest_alb.png", "terrain_forest_nrm.png",
		"terrain_gravel_alb.png", "terrain_gravel_nrm.png",
		"terrain_rock_alb.png", "terrain_rock_nrm.png",
		"apron_concrete_alb.png", "apron_concrete_nrm.png",
		"asphalt_alb.png", "asphalt_nrm.png",
		"ballast_alb.png", "ballast_nrm.png",
	]
	var da := DirAccess.open("res://textures/world")
	chk(da != null, "res://textures/world directory opens")
	if da == null:
		return
	var found_pngs := {}
	da.list_dir_begin()
	var fn := da.get_next()
	while fn != "":
		if da.current_is_dir() and not fn.begins_with("."):
			chk(false, "Flat directory check: unexpected subdir in textures/world: " + fn)
		elif fn.ends_with(".png"):
			found_pngs[fn] = true
		fn = da.get_next()
	da.list_dir_end()

	for req in req_pngs:
		chk(found_pngs.has(req), "Required PNG present: " + req)

	for pname in found_pngs:
		var path := "res://textures/world/" + str(pname)
		var bytes := FileAccess.get_file_as_bytes(path)
		var img := Image.new()
		var err := img.load_png_from_buffer(bytes)
		chk(err == OK and not img.is_empty(), "%s decodes cleanly (%dx%d)" % [pname, img.get_width(), img.get_height()])
		chk(img.get_width() <= 1024 and img.get_height() <= 1024, "%s within 1024px budget" % pname)

func _check_car_meshes() -> void:
	print("\n=== Checking Gfx.car_meshes() ===")
	var cms := Gfx.car_meshes()
	chk(cms.size() == 6, "car_meshes returns 6 meshes (got %d)" % cms.size())
	if cms.size() == 6:
		for i in 6:
			var m := cms[i] as ArrayMesh
			chk(m != null and m.get_surface_count() > 0, "car_meshes[%d] valid ArrayMesh" % i)
		var body_mat := (cms[0] as ArrayMesh).surface_get_material(0) as StandardMaterial3D
		chk(body_mat != null and body_mat.vertex_color_use_as_albedo, "car_meshes[0] Body uses vertex_color_use_as_albedo")
		for i in range(1, 6):
			var sm := (cms[i] as ArrayMesh).surface_get_material(0) as StandardMaterial3D
			chk(sm != null and not sm.vertex_color_use_as_albedo, "car_meshes[%d] does NOT tint via vertex_color" % i)

func _check_world_build() -> void:
	print("\n=== Checking WorldBuilder.new().build() ===")
	var wb_script = load("res://scripts/world_builder.gd")
	chk(wb_script != null and wb_script.can_instantiate(), "world_builder.gd loads and compiles cleanly")
	if wb_script == null or not wb_script.can_instantiate():
		return
	var wb = wb_script.new()
	var world: Node3D = wb.build()
	chk(world != null and world.name == "World", "WorldBuilder.build() returns Node3D named World")
	if world == null:
		return
	root.add_child(world)

	for mk in ["night_lights", "night_windows", "traffic", "smoke", "terrain_mat", "height_tex", "grass"]:
		chk(world.has_meta(mk), "World metadata has '%s'" % mk)

	var nl: Array = world.get_meta("night_lights")
	var nw: Array = world.get_meta("night_windows")
	var trf: Array = world.get_meta("traffic")
	var smk: Array = world.get_meta("smoke")
	chk(nl.size() > 0, "night_lights non-empty (%d)" % nl.size())
	chk(nw.size() > 0, "night_windows non-empty (%d)" % nw.size())
	var bad_nw := 0
	for item in nw:
		var m = item[0]
		if not (m is StandardMaterial3D) or not (m as StandardMaterial3D).emission_enabled or (m as StandardMaterial3D).emission != Color.BLACK:
			bad_nw += 1
	chk(bad_nw == 0, "All night_windows materials have emission_enabled=true & emission=Color.BLACK (bad=%d)" % bad_nw)
	chk(trf.size() == 4, "traffic has 4 lanes (got %d)" % trf.size())
	chk(smk.size() == 3, "smoke has 3 chimney sources (got %d)" % smk.size())

	for np in ["Terrain", "Water", "Flood", "Sock", "Sock/Arm", "Grass", "RiverBridge"]:
		chk(world.get_node_or_null(np) != null, "World node exists: " + np)

	chk(world.get_node_or_null("Flood") is SpotLight3D, "Flood is SpotLight3D")
	var arm := world.get_node_or_null("Sock/Arm") as Node3D
	if arm != null:
		var max_z := -1e9
		for c in arm.get_children():
			if c is MeshInstance3D and (c as MeshInstance3D).mesh != null:
				max_z = maxf(max_z, (c as MeshInstance3D).mesh.get_aabb().end.z)
		chk(max_z > 1.5, "Sock/Arm windsock extends along +Z (max_z=%.2f)" % max_z)

	var lod_near := get_nodes_in_group("lod_near")
	var lod_far := get_nodes_in_group("lod_far")
	if lod_near.is_empty():
		# Check direct node groups as well in case tree notification hasn't flushed yet
		var q := [world]
		while not q.is_empty():
			var cur: Node = q.pop_back()
			if cur.is_in_group("lod_near"): lod_near.append(cur)
			if cur.is_in_group("lod_far"): lod_far.append(cur)
			for ch in cur.get_children(): q.push_back(ch)
	chk(lod_near.size() > 0, "lod_near group non-empty (%d)" % lod_near.size())
	chk(lod_far.size() > 0, "lod_far group non-empty (%d)" % lod_far.size())

	var mm_nodes := 0
	var mm_instances := 0
	var stack := [world]
	while not stack.is_empty():
		var cur: Node = stack.pop_back()
		if cur is MultiMeshInstance3D:
			var mmi := cur as MultiMeshInstance3D
			if mmi.multimesh != null and mmi.multimesh.instance_count > 0:
				mm_nodes += 1
				mm_instances += mmi.multimesh.instance_count
		for ch in cur.get_children():
			stack.push_back(ch)
	chk(mm_nodes > 10 and mm_instances > 10000, "MultiMesh pools populated (%d nodes, %d instances)" % [mm_nodes, mm_instances])

	root.remove_child(world)
	world.free()

func _init() -> void:
	_check_world_glbs()
	_check_world_pngs()
	_check_car_meshes()
	_check_world_build()
	print("\nWORLD TEST FAILS: ", fails)
	quit(1 if fails > 0 else 0)
