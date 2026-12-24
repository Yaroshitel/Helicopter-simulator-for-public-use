class_name MissionVisuals extends Node3D
## Dynamic 3D mission pad rings, beacons, translucent guidance beam, cargo crate & slung cable.

const COL_CYAN := Color("6cc4e8")
const COL_AMBER := Color("e6a93c")
const COL_GREEN := Color("4cd97b")

var _pad_nodes: Dictionary = {}   # id -> {root, ring_mat, bull_mat, beacon_mat, beam, radius}
var _crate_root: Node3D = null
var _cable_mi: MeshInstance3D = null
var _beam_mat: StandardMaterial3D = null

func _ready() -> void:
	_build_visuals()

func _make_unlit_mat(col: Color, alpha := 1.0, energy := 1.3) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.albedo_color = Color(col.r, col.g, col.b, alpha)
	m.emission_enabled = true
	m.emission = col
	m.emission_energy_multiplier = energy
	if alpha < 0.999:
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		m.cull_mode = BaseMaterial3D.CULL_DISABLED
		m.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
	return m

func _build_visuals() -> void:
	if not _pad_nodes.is_empty():
		return

	_beam_mat = _make_unlit_mat(COL_CYAN, 0.14, 1.1)

	for pid in MissionManager.PADS:
		var pd: Dictionary = MissionManager.PADS[pid]
		var r: float = float(pd.radius)
		var pos: Vector3 = pd.pos
		var gh := U.ground_h(pos.x, pos.z)

		var root_n := Node3D.new()
		root_n.name = "Pad_" + pid
		root_n.position = Vector3(pos.x, gh + 0.06, pos.z)
		root_n.visible = false
		add_child(root_n)

		var ring_mat := _make_unlit_mat(COL_CYAN, 0.85, 1.4)
		var ring_mesh := TorusMesh.new()
		ring_mesh.inner_radius = r - 0.32
		ring_mesh.outer_radius = r + 0.32
		ring_mesh.rings = 48
		ring_mesh.ring_segments = 8
		var ring_mi := MeshInstance3D.new()
		ring_mi.mesh = ring_mesh
		ring_mi.material_override = ring_mat
		ring_mi.scale = Vector3(1.0, 0.18, 1.0)
		ring_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		root_n.add_child(ring_mi)

		var bull_mat := _make_unlit_mat(COL_CYAN, 0.80, 1.4)
		var bull_mesh := TorusMesh.new()
		bull_mesh.inner_radius = 2.75
		bull_mesh.outer_radius = 3.05
		bull_mesh.rings = 32
		bull_mesh.ring_segments = 8
		var bull_mi := MeshInstance3D.new()
		bull_mi.mesh = bull_mesh
		bull_mi.material_override = bull_mat
		bull_mi.scale = Vector3(1.0, 0.18, 1.0)
		bull_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		root_n.add_child(bull_mi)

		var beacon_mat := _make_unlit_mat(COL_CYAN, 1.0, 2.0)
		var sph := SphereMesh.new()
		sph.radius = 0.42
		sph.height = 0.84
		sph.radial_segments = 12
		sph.rings = 6
		for k in 4:
			var ang := float(k) * PI * 0.5 + PI * 0.25
			var b_mi := MeshInstance3D.new()
			b_mi.mesh = sph
			b_mi.material_override = beacon_mat
			b_mi.position = Vector3(cos(ang) * r, 0.38, sin(ang) * r)
			b_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			root_n.add_child(b_mi)

		var beam_mesh := CylinderMesh.new()
		beam_mesh.top_radius = r * 0.28
		beam_mesh.bottom_radius = r * 0.65
		beam_mesh.height = 140.0
		beam_mesh.radial_segments = 24
		beam_mesh.rings = 1
		beam_mesh.cap_top = false
		beam_mesh.cap_bottom = false
		var beam_mi := MeshInstance3D.new()
		beam_mi.mesh = beam_mesh
		beam_mi.material_override = _beam_mat
		beam_mi.position = Vector3(0.0, 70.0, 0.0)
		beam_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		beam_mi.visible = false
		root_n.add_child(beam_mi)

		_pad_nodes[pid] = {
			root = root_n,
			ring_mat = ring_mat,
			bull_mat = bull_mat,
			beacon_mat = beacon_mat,
			beam = beam_mi,
			radius = r,
		}

	# Cargo crate (BoxMesh 1.4 x 0.9 x 1.4 with orange/white hazard accent)
	_crate_root = Node3D.new()
	_crate_root.name = "CargoCrate"
	_crate_root.visible = false
	add_child(_crate_root)

	var body_mesh := BoxMesh.new()
	body_mesh.size = Vector3(1.4, 0.9, 1.4)
	var body_mat := StandardMaterial3D.new()
	body_mat.albedo_color = Color("d96528")
	body_mat.roughness = 0.55
	var body_mi := MeshInstance3D.new()
	body_mi.mesh = body_mesh
	body_mi.material_override = body_mat
	_crate_root.add_child(body_mi)

	var stripe_mesh := BoxMesh.new()
	stripe_mesh.size = Vector3(1.43, 0.20, 1.43)
	var stripe_mat := StandardMaterial3D.new()
	stripe_mat.albedo_color = Color("f2f4f7")
	stripe_mat.roughness = 0.45
	var stripe_mi := MeshInstance3D.new()
	stripe_mi.mesh = stripe_mesh
	stripe_mi.material_override = stripe_mat
	_crate_root.add_child(stripe_mi)

	var top_ring := BoxMesh.new()
	top_ring.size = Vector3(0.28, 0.14, 0.28)
	var steel_mat := StandardMaterial3D.new()
	steel_mat.albedo_color = Color("55606e")
	steel_mat.metallic = 0.7
	steel_mat.roughness = 0.35
	var hook_eye := MeshInstance3D.new()
	hook_eye.mesh = top_ring
	hook_eye.material_override = steel_mat
	hook_eye.position = Vector3(0.0, 0.50, 0.0)
	_crate_root.add_child(hook_eye)

	# Dynamic cable mesh between belly hook and cargo
	var cable_mesh := CylinderMesh.new()
	cable_mesh.top_radius = 0.032
	cable_mesh.bottom_radius = 0.032
	cable_mesh.height = 1.0
	cable_mesh.radial_segments = 8
	var cable_mat := StandardMaterial3D.new()
	cable_mat.albedo_color = Color("2a2f36")
	cable_mat.metallic = 0.6
	cable_mat.roughness = 0.45
	_cable_mi = MeshInstance3D.new()
	_cable_mi.name = "SlungCable"
	_cable_mi.mesh = cable_mesh
	_cable_mi.material_override = cable_mat
	_cable_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_cable_mi.visible = false
	add_child(_cable_mi)

func _set_pad_color(entry: Dictionary, col: Color, show_beam: bool) -> void:
	for k in ["ring_mat", "bull_mat", "beacon_mat"]:
		var mat: StandardMaterial3D = entry[k]
		mat.albedo_color = Color(col.r, col.g, col.b, mat.albedo_color.a)
		mat.emission = col
	var beam: MeshInstance3D = entry.beam
	beam.visible = show_beam
	if show_beam and _beam_mat != null:
		_beam_mat.albedo_color = Color(col.r, col.g, col.b, 0.14)
		_beam_mat.emission = col

func clear_visuals() -> void:
	for pid in _pad_nodes:
		var entry: Dictionary = _pad_nodes[pid]
		(entry.root as Node3D).visible = false
		(entry.beam as MeshInstance3D).visible = false
	if _crate_root:
		_crate_root.visible = false
	if _cable_mi:
		_cable_mi.visible = false

func sync(sim: Sim, state: Dictionary) -> void:
	if _pad_nodes.is_empty():
		_build_visuals()

	if state.is_empty():
		clear_visuals()
		return

	var id := str(state.get("id", ""))
	var is_active := bool(state.get("active", false))
	var is_finished := bool(state.get("finished", false))

	for pid in _pad_nodes:
		var entry: Dictionary = _pad_nodes[pid]
		(entry.root as Node3D).visible = false
		(entry.beam as MeshInstance3D).visible = false

	if _crate_root:
		_crate_root.visible = false
	if _cable_mi:
		_cable_mi.visible = false

	if not is_active and not is_finished:
		return

	if id == "pad_hop":
		var leg_ids: Array = state.get("leg_ids", MissionManager.LANDING_PAD_IDS)
		var l_idx := int(state.get("leg_idx", 0))
		for i in leg_ids.size():
			var pid := str(leg_ids[i])
			if not _pad_nodes.has(pid):
				continue
			var entry: Dictionary = _pad_nodes[pid]
			(entry.root as Node3D).visible = true
			if is_finished and not bool(state.get("failed", false)):
				_set_pad_color(entry, COL_GREEN, false)
			elif i < l_idx:
				_set_pad_color(entry, COL_GREEN, false)
			elif i == l_idx and is_active:
				_set_pad_color(entry, COL_CYAN, true)
			else:
				_set_pad_color(entry, Color(0.45, 0.55, 0.65), false)
	elif id == "hems_cargo":
		var cstate := str(state.get("cargo_state", "IDLE"))
		var pickup_e: Dictionary = _pad_nodes["airfield_cargo"]
		var drop_e: Dictionary = _pad_nodes["town"]
		(pickup_e.root as Node3D).visible = true
		(drop_e.root as Node3D).visible = true

		var pickup_pos: Vector3 = (MissionManager.PADS["airfield_cargo"] as Dictionary).pos
		var drop_pos: Vector3 = (MissionManager.PADS["town"] as Dictionary).pos
		var pickup_world := Vector3(pickup_pos.x, U.ground_h(pickup_pos.x, pickup_pos.z) + 0.45, pickup_pos.z)
		var drop_world := Vector3(drop_pos.x, U.ground_h(drop_pos.x, drop_pos.z) + 0.45, drop_pos.z)

		if cstate == "WAITING_PICKUP":
			_set_pad_color(pickup_e, COL_AMBER, is_active)
			_set_pad_color(drop_e, COL_GREEN, false)
			if _crate_root:
				_crate_root.visible = true
				_crate_root.position = pickup_world
				_crate_root.quaternion = Quaternion.IDENTITY
		elif cstate == "CARRYING":
			_set_pad_color(pickup_e, COL_GREEN, false)
			_set_pad_color(drop_e, COL_GREEN, is_active)
			if _crate_root and sim != null:
				_crate_root.visible = true
				_crate_root.position = sim.slung_p
				var hook_w := sim.q * sim.slung_hook + sim.p
				var cargo_top := sim.slung_p + Vector3(0.0, 0.45, 0.0)
				var span := cargo_top - hook_w
				var dist := span.length()
				if _cable_mi and dist > 0.05:
					_cable_mi.visible = true
					_cable_mi.position = (hook_w + cargo_top) * 0.5
					var up_dir := span / dist
					var ref_axis := Vector3.RIGHT if absf(up_dir.dot(Vector3.FORWARD)) > 0.98 else Vector3.FORWARD
					var x_axis := up_dir.cross(ref_axis).normalized()
					var z_axis := x_axis.cross(up_dir).normalized()
					_cable_mi.basis = Basis(x_axis, up_dir * dist, z_axis)
		elif cstate == "DELIVERED":
			_set_pad_color(pickup_e, COL_GREEN, false)
			_set_pad_color(drop_e, COL_GREEN, false)
			if _crate_root:
				_crate_root.visible = true
				_crate_root.position = drop_world
				_crate_root.quaternion = Quaternion.IDENTITY
