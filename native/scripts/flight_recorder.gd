class_name FlightRecorder extends RefCounted
## Lightweight fixed-capacity 30 Hz ring-buffer flight recorder for replay & approach debrief.

const SAMPLE_HZ := 30.0
const SAMPLE_DT := 1.0 / 30.0
const DEFAULT_CAPACITY := 9000

var _cap := DEFAULT_CAPACITY
var _head := 0
var _count := 0
var _accum := 0.0
var _sim_time := 0.0

var _t := PackedFloat64Array()
var _p := PackedVector3Array()
var _q: Array[Quaternion] = []
var _v := PackedVector3Array()
var _rpm := PackedFloat32Array()
var _we := PackedFloat32Array()
var _cx := PackedFloat32Array()
var _cy := PackedFloat32Array()
var _coll := PackedFloat32Array()
var _ped := PackedFloat32Array()
var _thr := PackedFloat32Array()
var _agl := PackedFloat32Array()
var _touch := PackedByteArray()
var _thrust := PackedFloat32Array()

func _init(cap: int = DEFAULT_CAPACITY) -> void:
	_cap = maxi(2, cap)
	_t.resize(_cap)
	_p.resize(_cap)
	_q.resize(_cap)
	for i in _cap:
		_q[i] = Quaternion.IDENTITY
	_v.resize(_cap)
	_rpm.resize(_cap)
	_we.resize(_cap)
	_cx.resize(_cap)
	_cy.resize(_cap)
	_coll.resize(_cap)
	_ped.resize(_cap)
	_thr.resize(_cap)
	_agl.resize(_cap)
	_touch.resize(_cap)
	_thrust.resize(_cap)
	clear()

func clear() -> void:
	_head = 0
	_count = 0
	_accum = 0.0
	_sim_time = 0.0

func size() -> int:
	return _count

func capacity() -> int:
	return _cap

func start_time() -> float:
	if _count == 0:
		return 0.0
	return _t[_head]

func end_time() -> float:
	if _count == 0:
		return 0.0
	return _t[(_head + _count - 1) % _cap]

func duration() -> float:
	if _count < 2:
		return 0.0
	return maxf(0.0, end_time() - start_time())

func record_step(dt: float, sim: Sim) -> void:
	if sim == null or dt <= 0.0:
		return
	_accum += dt
	while _accum >= SAMPLE_DT:
		_accum -= SAMPLE_DT
		_sim_time += SAMPLE_DT
		_push_sample(_sim_time, sim)

func record_immediate(sim: Sim) -> void:
	if sim == null:
		return
	_sim_time = maxf(_sim_time + 1e-4, _sim_time + _accum)
	_accum = 0.0
	_push_sample(_sim_time, sim)

func _push_sample(ts: float, sim: Sim) -> void:
	var idx: int
	if _count < _cap:
		idx = (_head + _count) % _cap
		_count += 1
	else:
		idx = _head
		_head = (_head + 1) % _cap
	var om0 := maxf(sim.Om0, 1e-4)
	var thr_val: float
	if not sim.MI8 and float(sim.S.get("thr", 0.0)) > 0.0:
		thr_val = float(sim.S.get("thr", 0.0))
	else:
		thr_val = float(sim.S.get("twist", 0.0))
	_t[idx] = ts
	_p[idx] = sim.p
	_q[idx] = sim.q.normalized()
	_v[idx] = sim.v
	_rpm[idx] = sim.Om / om0
	_we[idx] = sim.We / om0
	_cx[idx] = float(sim.C.get("cx", 0.0))
	_cy[idx] = float(sim.C.get("cy", 0.0))
	_coll[idx] = float(sim.C.get("coll", 0.0))
	_ped[idx] = float(sim.C.get("ped", 0.0))
	_thr[idx] = thr_val
	_agl[idx] = sim.agl
	_touch[idx] = 1 if sim.touch else 0
	_thrust[idx] = sim.T

static func _neutral_frame() -> Dictionary:
	return {
		t = 0.0,
		p = Vector3.ZERO,
		q = Quaternion.IDENTITY,
		v = Vector3.ZERO,
		rpm = 0.0,
		we = 0.0,
		cx = 0.0,
		cy = 0.0,
		coll = 0.0,
		ped = 0.0,
		thr = 0.0,
		agl = 0.0,
		touch = false,
		thrust = 0.0,
	}

func _frame_at_phys(phys: int) -> Dictionary:
	return {
		t = _t[phys],
		p = _p[phys],
		q = _q[phys],
		v = _v[phys],
		rpm = _rpm[phys],
		we = _we[phys],
		cx = _cx[phys],
		cy = _cy[phys],
		coll = _coll[phys],
		ped = _ped[phys],
		thr = _thr[phys],
		agl = _agl[phys],
		touch = _touch[phys] != 0,
		thrust = _thrust[phys],
	}

func get_frame(logical_idx: int) -> Dictionary:
	if _count == 0:
		return _neutral_frame()
	var i := clampi(logical_idx, 0, _count - 1)
	return _frame_at_phys((_head + i) % _cap)

func sample_at_time(t: float) -> Dictionary:
	if _count == 0:
		return _neutral_frame()
	if _count == 1:
		return get_frame(0)
	var t0 := start_time()
	if t <= t0:
		return get_frame(0)
	var t1 := end_time()
	if t >= t1:
		return get_frame(_count - 1)

	var lo := 0
	var hi := _count - 1
	while lo + 1 < hi:
		var mid := (lo + hi) >> 1
		if _t[(_head + mid) % _cap] <= t:
			lo = mid
		else:
			hi = mid

	var f0 := get_frame(lo)
	var f1 := get_frame(hi)
	var span: float = float(f1.t) - float(f0.t)
	var alpha: float = clampf((t - float(f0.t)) / span, 0.0, 1.0) if span > 1e-6 else 0.0
	var q0: Quaternion = (f0.q as Quaternion).normalized()
	var q1: Quaternion = (f1.q as Quaternion).normalized()
	return {
		t = lerpf(float(f0.t), float(f1.t), alpha),
		p = (f0.p as Vector3).lerp(f1.p as Vector3, alpha),
		q = q0.slerp(q1, alpha),
		v = (f0.v as Vector3).lerp(f1.v as Vector3, alpha),
		rpm = lerpf(float(f0.rpm), float(f1.rpm), alpha),
		we = lerpf(float(f0.we), float(f1.we), alpha),
		cx = lerpf(float(f0.cx), float(f1.cx), alpha),
		cy = lerpf(float(f0.cy), float(f1.cy), alpha),
		coll = lerpf(float(f0.coll), float(f1.coll), alpha),
		ped = lerpf(float(f0.ped), float(f1.ped), alpha),
		thr = lerpf(float(f0.thr), float(f1.thr), alpha),
		agl = lerpf(float(f0.agl), float(f1.agl), alpha),
		touch = f0.touch if alpha < 0.5 else f1.touch,
		thrust = lerpf(float(f0.thrust), float(f1.thrust), alpha),
	}

func get_approach_points(max_seconds: float = 60.0) -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	if _count == 0:
		return out
	var t_cut := maxf(start_time(), end_time() - maxf(0.0, max_seconds))
	var lo := 0
	var hi := _count - 1
	while lo < hi:
		var mid := (lo + hi) >> 1
		if _t[(_head + mid) % _cap] < t_cut:
			lo = mid + 1
		else:
			hi = mid
	for i in range(lo, _count):
		out.append(get_frame(i))
	return out

func compute_approach_stats(pad_pos: Vector3, pad_name: String = "") -> Dictionary:
	if _count == 0:
		return {
			touchdown_vs_mps = 0.0,
			pad_offset_m = 0.0,
			pad_name = pad_name,
			rpm_min_pct = 0.0,
			rpm_max_pct = 0.0,
			bank_deg = 0.0,
			pitch_deg = 0.0,
			duration_s = 0.0,
		}
	var c_idx := _count - 1
	if _touch[(_head + _count - 1) % _cap] != 0:
		for i in range(_count - 1, 0, -1):
			var cur_touch := _touch[(_head + i) % _cap] != 0
			var prev_touch := _touch[(_head + i - 1) % _cap] != 0
			if not prev_touch and cur_touch:
				c_idx = i
				break

	var win_samples := maxi(1, int(0.35 * SAMPLE_HZ))
	var vs_start := maxi(0, c_idx - win_samples)
	var peak_vs := 0.0
	for i in range(vs_start, c_idx + 1):
		var vy := _v[(_head + i) % _cap].y
		peak_vs = maxf(peak_vs, absf(minf(0.0, vy)))

	var c_frame := get_frame(c_idx)
	var e := Sim.euler_yxz((c_frame.q as Quaternion).normalized())
	var pitch_deg := rad_to_deg(e.x)
	var bank_deg := rad_to_deg(e.z)
	var cp: Vector3 = c_frame.p
	var pad_offset_m := Vector2(cp.x - pad_pos.x, cp.z - pad_pos.z).length()

	var t_min := float(c_frame.t) - 60.0
	var rpm_min := 999.0
	var rpm_max := 0.0
	for i in range(c_idx, -1, -1):
		var phys := (_head + i) % _cap
		if _t[phys] < t_min and i < c_idx:
			break
		var pct := _rpm[phys] * 100.0
		rpm_min = minf(rpm_min, pct)
		rpm_max = maxf(rpm_max, pct)

	return {
		touchdown_vs_mps = peak_vs,
		pad_offset_m = pad_offset_m,
		pad_name = pad_name,
		rpm_min_pct = rpm_min,
		rpm_max_pct = rpm_max,
		bank_deg = bank_deg,
		pitch_deg = pitch_deg,
		duration_s = maxf(0.0, float(c_frame.t) - start_time()),
	}

func export_json(path: String, meta: Dictionary = {}, max_seconds: float = 120.0) -> bool:
	if _count == 0 or path == "":
		return false
	var abs_dir := ProjectSettings.globalize_path(path).get_base_dir()
	if abs_dir != "":
		DirAccess.make_dir_recursive_absolute(abs_dir)
	var pts := get_approach_points(max_seconds)
	var frames: Array = []
	frames.resize(pts.size())
	for i in pts.size():
		var f: Dictionary = pts[i]
		var p: Vector3 = f.p
		var v: Vector3 = f.v
		var e := Sim.euler_yxz((f.q as Quaternion).normalized())
		var h_spd := Vector2(v.x, v.z).length()
		frames[i] = {
			t = snappedf(float(f.t), 0.001),
			p = [snappedf(p.x, 0.01), snappedf(p.y, 0.01), snappedf(p.z, 0.01)],
			v = [snappedf(v.x, 0.01), snappedf(v.y, 0.01), snappedf(v.z, 0.01)],
			agl = snappedf(float(f.agl), 0.01),
			h_spd = snappedf(h_spd, 0.01),
			ias_kt = snappedf(v.length() * 1.94384, 0.1),
			pitch_deg = snappedf(rad_to_deg(e.x), 0.1),
			roll_deg = snappedf(rad_to_deg(e.z), 0.1),
			yaw_deg = snappedf(rad_to_deg(e.y), 0.1),
			nr_pct = snappedf(float(f.rpm) * 100.0, 0.1),
			we_pct = snappedf(float(f.we) * 100.0, 0.1),
			cx = snappedf(float(f.cx), 0.001),
			cy = snappedf(float(f.cy), 0.001),
			coll = snappedf(float(f.coll), 0.001),
			ped = snappedf(float(f.ped), 0.001),
			thr = snappedf(float(f.thr), 0.001),
			touch = bool(f.touch),
			thrust = snappedf(float(f.thrust), 1.0),
		}
	var payload := {
		meta = meta,
		sample_hz = SAMPLE_HZ,
		count = frames.size(),
		frames = frames,
	}
	var fa := FileAccess.open(path, FileAccess.WRITE)
	if fa == null:
		return false
	fa.store_string(JSON.stringify(payload))
	fa.close()
	return true
