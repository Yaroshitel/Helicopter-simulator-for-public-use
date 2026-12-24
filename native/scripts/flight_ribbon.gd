class_name FlightRibbon extends MeshInstance3D
## 3D approach flight-path ribbon colored by vertical sink rate, plus optional 4.5-deg glide-slope guide.

const COL_GREEN := Color("4cd97b")
const COL_AMBER := Color("e6a93c")
const COL_RED := Color("ff3b30")
const COL_GLIDE := Color(0.42, 0.77, 0.91, 0.42)

var _glide_guide: MeshInstance3D = null
var _ribbon_mat: StandardMaterial3D = null
var _guide_mat: StandardMaterial3D = null

func _init() -> void:
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_ribbon_mat = StandardMaterial3D.new()
	_ribbon_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_ribbon_mat.vertex_color_use_as_albedo = true
	_ribbon_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_ribbon_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	material_override = _ribbon_mat

	_glide_guide = MeshInstance3D.new()
	_glide_guide.name = "GlideSlopeGuide"
	_glide_guide.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_guide_mat = StandardMaterial3D.new()
	_guide_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_guide_mat.vertex_color_use_as_albedo = true
	_guide_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_guide_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	_glide_guide.material_override = _guide_mat
	add_child(_glide_guide)

func clear_ribbon() -> void:
	mesh = null
	if _glide_guide:
		_glide_guide.mesh = null
		_glide_guide.visible = false
	visible = false

static func _sink_color(vy: float) -> Color:
	if vy >= -2.5:
		return Color(COL_GREEN.r, COL_GREEN.g, COL_GREEN.b, 0.78)
	if vy >= -4.5:
		return Color(COL_AMBER.r, COL_AMBER.g, COL_AMBER.b, 0.82)
	return Color(COL_RED.r, COL_RED.g, COL_RED.b, 0.88)

static func _emit_quad(st: SurfaceTool, a: Vector3, b: Vector3, c: Vector3, d: Vector3, col_ab: Color, col_cd: Color) -> void:
	st.set_color(col_ab); st.add_vertex(a)
	st.set_color(col_cd); st.add_vertex(c)
	st.set_color(col_ab); st.add_vertex(b)
	st.set_color(col_ab); st.add_vertex(b)
	st.set_color(col_cd); st.add_vertex(c)
	st.set_color(col_cd); st.add_vertex(d)

func build_from_samples(samples: Array[Dictionary], target_pad: Vector3 = Vector3.ZERO, has_target: bool = false) -> void:
	if samples.size() < 2:
		clear_ribbon()
		return

	var pts: Array[Vector3] = []
	var gnds: Array[Vector3] = []
	var cols: Array[Color] = []

	for fr in samples:
		var p: Vector3 = fr.get("p", Vector3.ZERO)
		var v: Vector3 = fr.get("v", Vector3.ZERO)
		var gh := U.ground_h(p.x, p.z)
		var top_p := Vector3(p.x, maxf(p.y, gh + 0.15), p.z)
		if not pts.is_empty() and pts[pts.size() - 1].distance_to(top_p) < 0.35:
			continue
		pts.append(top_p)
		gnds.append(Vector3(p.x, gh + 0.05, p.z))
		cols.append(_sink_color(v.y))

	# Always include final sample so touchdown end is represented cleanly
	var last_fr := samples[samples.size() - 1]
	var lp: Vector3 = last_fr.get("p", Vector3.ZERO)
	var lv: Vector3 = last_fr.get("v", Vector3.ZERO)
	var lgh := U.ground_h(lp.x, lp.z)
	var ltop := Vector3(lp.x, maxf(lp.y, lgh + 0.15), lp.z)
	if pts.size() == 1 or (pts.size() >= 2 and pts[pts.size() - 1].distance_to(ltop) > 0.05):
		pts.append(ltop)
		gnds.append(Vector3(lp.x, lgh + 0.05, lp.z))
		cols.append(_sink_color(lv.y))

	if pts.size() < 2:
		clear_ribbon()
		return

	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	const HALF_W := 0.7

	for i in range(pts.size() - 1):
		var p0 := pts[i]
		var p1 := pts[i + 1]
		var fwd := Vector3(p1.x - p0.x, 0.0, p1.z - p0.z)
		if fwd.length_squared() < 1e-5:
			fwd = Vector3.FORWARD
		else:
			fwd = fwd.normalized()
		var right := Vector3(-fwd.z, 0.0, fwd.x) * HALF_W
		var c0 := cols[i]
		var c1 := cols[i + 1]

		# Horizontal 1.4 m-wide path ribbon
		_emit_quad(st, p0 - right, p0 + right, p1 - right, p1 + right, c0, c1)

		# Vertical centerline curtain down to terrain
		var cg0 := Color(c0.r, c0.g, c0.b, 0.22)
		var cg1 := Color(c1.r, c1.g, c1.b, 0.22)
		_emit_quad(st, gnds[i], p0, gnds[i + 1], p1, cg0, cg1)

	mesh = st.commit()
	visible = true

	if has_target and _glide_guide:
		_build_glide_guide(pts, target_pad)
	elif _glide_guide:
		_glide_guide.mesh = null
		_glide_guide.visible = false

func _build_glide_guide(pts: Array[Vector3], target_pad: Vector3) -> void:
	# Compute approach direction from earlier sample toward target pad (or fallback West->East)
	var ref_i := maxi(0, pts.size() - 1 - mini(pts.size() - 1, 15))
	var ref_p := pts[ref_i]
	var app_dir := Vector3(target_pad.x - ref_p.x, 0.0, target_pad.z - ref_p.z)
	if app_dir.length_squared() < 4.0:
		app_dir = Vector3(1.0, 0.0, 0.0)
	else:
		app_dir = app_dir.normalized()

	var back_dir := -app_dir
	var right := Vector3(-app_dir.z, 0.0, app_dir.x) * 0.175 # 0.35 m wide
	var base_y := U.ground_h(target_pad.x, target_pad.z) + 0.15
	var slope := tan(deg_to_rad(4.5))
	var p_end := Vector3(target_pad.x, base_y, target_pad.z)
	var p_start := Vector3(target_pad.x + back_dir.x * 250.0, base_y + 250.0 * slope, target_pad.z + back_dir.z * 250.0)

	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	_emit_quad(st, p_start - right, p_start + right, p_end - right, p_end + right, COL_GLIDE, COL_GLIDE)
	_glide_guide.mesh = st.commit()
	_glide_guide.visible = true
