class_name MissionManager extends Node3D
## Manages missions, precision landing challenges, HEMS/cargo transport, and emergency drills.

signal mission_started(mission_id: String, info: Dictionary)
signal mission_updated(state: Dictionary)
signal leg_completed(leg_index: int, leg_result: Dictionary)
signal mission_completed(summary: Dictionary)
signal mission_failed(reason: String, summary: Dictionary)

const LANDING_PAD_IDS := ["airfield", "town", "plant", "church"]

const PADS := {
	"airfield": {id = "airfield", name = "Airfield Helipad", pos = Vector3(0.0, 0.0, 0.0), radius = 12.0},
	"town": {id = "town", name = "Town Clearing", pos = Vector3(750.0, 0.0, -240.0), radius = 14.0},
	"plant": {id = "plant", name = "Ferro-Alloy Plant", pos = Vector3(990.0, 0.0, 620.0), radius = 12.0},
	"church": {id = "church", name = "Hilltop Church", pos = Vector3(-1340.0, 66.85, -485.0), radius = 12.0},
	"airfield_cargo": {id = "airfield_cargo", name = "Airfield Cargo Staging", pos = Vector3(34.0, 0.0, -24.0), radius = 12.0},
}

const MISSIONS: Array[Dictionary] = [
	{
		id = "pad_hop",
		category = "LANDING",
		title = "Precision Pad Hopping",
		description = "4-leg route: Airfield -> Town Clearing -> Ferro-Alloy Plant -> Hilltop Church.",
	},
	{
		id = "hems_cargo",
		category = "TRANSPORT",
		title = "HEMS / Cargo Transport",
		description = "Hover hookup at Airfield Staging (+24% payload & slung load) and deliver to Town Clearing.",
	},
	{
		id = "drill_engine",
		category = "EMERGENCY",
		title = "Drill: Engine Failure / Autorotation",
		description = "Sudden engine failure at 260 m AGL. Enter autorotation, manage Nr, flare and cushion.",
	},
	{
		id = "drill_tail",
		category = "EMERGENCY",
		title = "Drill: Tail-Rotor Failure",
		description = "Loss of tail-rotor thrust at 150 m AGL. Weathervane above 35 kt and execute a run-on landing.",
	},
	{
		id = "drill_vrs",
		category = "EMERGENCY",
		title = "Drill: VRS Recovery",
		description = "High vertical sink in zero airspeed. Escape downwash forward (>= 36 kt) without over-pitching.",
	},
]

var active := false
var finished := false
var failed := false
var current_id := ""
var current_info: Dictionary = {}
var elapsed_t := 0.0
var countdown_t := 0.0
var failure_triggered := false

# Route / Pad Hopping state
var leg_idx := 0
var leg_ids: Array[String] = []
var leg_results: Array[Dictionary] = []
var _was_airborne := false
var _had_contact := false
var _bounces := 0
var _settled_t := 0.0
var _vs_hist: Array[Dictionary] = []
var _w_hist: Array[Dictionary] = []
var _contact_vs := 0.0
var _contact_w_deg := 0.0
var _contact_tilt_deg := 0.0

# HEMS / Cargo state
var cargo_state := "IDLE" # WAITING_PICKUP, CARRYING, DELIVERED
var _pickup_hold_t := 0.0
var _dropoff_hold_t := 0.0
var _max_swing_deg := 0.0
var _cargo_vs_hist: Array[Dictionary] = []

# Emergency drill trackers
var _min_nr_pct := 999.0
var _peak_yaw_deg_s := 0.0
var _stabilized_t := 0.0
var _stabilized_done := false
var _start_agl := 0.0
var _min_agl := 9999.0
var _peak_sink_mps := 0.0
var _recovery_hold_t := 0.0

var _last_state: Dictionary = {}

static func get_missions() -> Array[Dictionary]:
	return MISSIONS.duplicate(true)

static func get_mission_info(id: String) -> Dictionary:
	for m in MISSIONS:
		if m.id == id:
			return m.duplicate(true)
	return {}

static func grade_from_score(score: float) -> String:
	if score >= 90.0:
		return "S"
	if score >= 80.0:
		return "A"
	if score >= 68.0:
		return "B"
	if score >= 55.0:
		return "C"
	return "D"

static func _hover_inflow(sim: Sim) -> float:
	var tip := maxf(sim.Om0 * sim.R, 1.0)
	var ct := (sim.effective_mass() * 9.81) / (1.225 * sim.AR * tip * tip)
	return 1.15 * sqrt(maxf(ct, 1e-5) * 0.5)

static func _hover_coll(sim: Sim) -> float:
	var tip := maxf(sim.Om0 * sim.R, 1.0)
	var ct := (sim.effective_mass() * 9.81) / (1.225 * sim.AR * tip * tip)
	var li := 1.15 * sqrt(maxf(ct, 1e-5) * 0.5)
	var th_hov := 3.0 * (2.0 * ct / (sim.SIG * Sim.CLA) + li * 0.5)
	return clampf((th_hov - float(sim.PHY.TH0)) / float(sim.PHY.THR), 0.15, 0.90)

static func nearest_pad(pos: Vector3) -> Dictionary:
	var best_id := "airfield"
	var best_dist := INF
	for pid in LANDING_PAD_IDS:
		var pd: Dictionary = PADS[pid]
		var ppos: Vector3 = pd.pos
		var d := Vector2(pos.x - ppos.x, pos.z - ppos.z).length()
		if d < best_dist:
			best_dist = d
			best_id = pid
	var best: Dictionary = PADS[best_id]
	return {id = best.id, name = best.name, pos = best.pos, dist_m = best_dist}

func get_active_pad_pos() -> Vector3:
	if not active:
		return Vector3.ZERO
	if current_id == "pad_hop" and leg_idx >= 0 and leg_idx < leg_ids.size():
		return (PADS[leg_ids[leg_idx]] as Dictionary).pos
	if current_id == "hems_cargo":
		if cargo_state == "WAITING_PICKUP":
			return (PADS["airfield_cargo"] as Dictionary).pos
		return (PADS["town"] as Dictionary).pos
	return Vector3.ZERO

func get_active_pad_name() -> String:
	if not active:
		return ""
	if current_id == "pad_hop" and leg_idx >= 0 and leg_idx < leg_ids.size():
		return (PADS[leg_ids[leg_idx]] as Dictionary).name
	if current_id == "hems_cargo":
		if cargo_state == "WAITING_PICKUP":
			return (PADS["airfield_cargo"] as Dictionary).name
		return (PADS["town"] as Dictionary).name
	return ""

func has_active_target_pad() -> bool:
	return active and current_id in ["pad_hop", "hems_cargo"]

func _reset_trackers() -> void:
	elapsed_t = 0.0
	countdown_t = 0.0
	failure_triggered = false
	leg_idx = 0
	leg_ids.clear()
	leg_results.clear()
	_was_airborne = false
	_had_contact = false
	_bounces = 0
	_settled_t = 0.0
	_vs_hist.clear()
	_w_hist.clear()
	_contact_vs = 0.0
	_contact_w_deg = 0.0
	_contact_tilt_deg = 0.0
	cargo_state = "IDLE"
	_pickup_hold_t = 0.0
	_dropoff_hold_t = 0.0
	_max_swing_deg = 0.0
	_cargo_vs_hist.clear()
	_min_nr_pct = 999.0
	_peak_yaw_deg_s = 0.0
	_stabilized_t = 0.0
	_stabilized_done = false
	_start_agl = 0.0
	_min_agl = 9999.0
	_peak_sink_mps = 0.0
	_recovery_hold_t = 0.0

func _sync_sim_agl(sim: Sim) -> void:
	sim.agl = sim.p.y - U.ground_h(sim.p.x, sim.p.z) - float(sim.PHY.agl0)
	var li0 := _hover_inflow(sim)
	sim.li = li0
	sim.lam = li0

func start(id: String, sim: Sim) -> bool:
	var info := get_mission_info(id)
	if info.is_empty() or sim == null:
		return false
	_reset_trackers()
	active = true
	finished = false
	failed = false
	current_id = id
	current_info = info

	sim.quick()
	match id:
		"pad_hop":
			leg_ids = ["airfield", "town", "plant", "church"]
			var sx := -200.0
			var sz := 0.0
			sim.p = Vector3(sx, U.ground_h(sx, sz) + 24.0, sz)
			sim.q = Quaternion(Vector3.UP, -PI * 0.5)
			sim.v = Vector3(13.0, -0.7, 0.0)
			sim.w = Vector3.ZERO
			sim.C.coll = _hover_coll(sim)
			_sync_sim_agl(sim)
			_was_airborne = true
		"hems_cargo":
			cargo_state = "WAITING_PICKUP"
			_sync_sim_agl(sim)
		"drill_engine":
			var sx := -450.0
			var sz := 0.0
			sim.p = Vector3(sx, U.ground_h(sx, sz) + 260.0, sz)
			sim.q = Quaternion(Vector3.UP, -PI * 0.5)
			sim.v = Vector3(26.0, 0.0, 0.0)
			sim.w = Vector3.ZERO
			sim.C.coll = clampf(_hover_coll(sim) * 0.92, 0.15, 0.90)
			_sync_sim_agl(sim)
			countdown_t = 1.2
		"drill_tail":
			var sx := -400.0
			var sz := 0.0
			sim.p = Vector3(sx, U.ground_h(sx, sz) + 150.0, sz)
			sim.q = Quaternion(Vector3.UP, -PI * 0.5)
			sim.v = Vector3(25.0, 0.0, 0.0)
			sim.w = Vector3.ZERO
			sim.C.coll = clampf(_hover_coll(sim) * 0.92, 0.15, 0.90)
			_sync_sim_agl(sim)
			countdown_t = 1.2
		"drill_vrs":
			sim.p = Vector3(0.0, U.ground_h(0.0, 0.0) + 220.0, 0.0)
			sim.q = Quaternion.IDENTITY
			sim.v = Vector3(0.0, -7.5, 0.0)
			sim.w = Vector3.ZERO
			sim.C.coll = clampf(_hover_coll(sim) + 0.04, 0.15, 0.90)
			sim.fail.vrs_bias = 0.28
			failure_triggered = true
			_sync_sim_agl(sim)
			_start_agl = sim.agl
			_min_agl = sim.agl
			_peak_sink_mps = 7.5
		_:
			active = false
			return false

	_last_state = _build_state(sim)
	mission_started.emit(id, info)
	mission_updated.emit(_last_state)
	return true

func abort(sim: Sim = null) -> void:
	if sim != null:
		sim.payload_mass = 0.0
		sim.detach_slung_load()
		sim.fail = {eng_out = false, tr_out = false, vrs_bias = 0.0}
	active = false
	finished = false
	failed = false
	current_id = ""
	current_info = {}
	_reset_trackers()
	_last_state = _build_state(sim)
	mission_updated.emit(_last_state)

func get_state() -> Dictionary:
	return _last_state.duplicate(true)

func release_cargo(sim: Sim) -> bool:
	if not active or sim == null or current_id != "hems_cargo" or cargo_state != "CARRYING":
		return false
	var drop_pad: Dictionary = PADS["town"]
	var drop_pos: Vector3 = drop_pad.pos
	var cargo_xz := Vector2(sim.slung_p.x - drop_pos.x, sim.slung_p.z - drop_pos.z).length()
	var heli_xz := Vector2(sim.p.x - drop_pos.x, sim.p.z - drop_pos.z).length()
	var drop_dist := minf(cargo_xz, heli_xz)
	if drop_dist > float(drop_pad.radius):
		_last_state = _build_state(sim, "Move within %.0f m of %s before releasing cargo (%.1f m away)" % [float(drop_pad.radius), drop_pad.name, drop_dist], "amber")
		mission_updated.emit(_last_state)
		return false
	_complete_hems_delivery(sim, cargo_xz)
	return true

func step(dt: float, sim: Sim) -> void:
	if not active or sim == null:
		return
	if dt <= 0.0:
		_last_state = _build_state(sim)
		return
	elapsed_t += dt

	if sim.is_crashed:
		_handle_crash(sim)
		return

	match current_id:
		"pad_hop":
			_step_pad_hop(dt, sim)
		"hems_cargo":
			_step_hems_cargo(dt, sim)
		"drill_engine":
			_step_drill_engine(dt, sim)
		"drill_tail":
			_step_drill_tail(dt, sim)
		"drill_vrs":
			_step_drill_vrs(dt, sim)

func _record_approach_window(sim: Sim, win_s: float = 0.55) -> void:
	_vs_hist.append({t = elapsed_t, vy = absf(minf(0.0, sim.v.y))})
	_w_hist.append({t = elapsed_t, w = rad_to_deg(sim.w.length())})
	while _vs_hist.size() > 1 and elapsed_t - float(_vs_hist[0].t) > win_s:
		_vs_hist.remove_at(0)
	while _w_hist.size() > 1 and elapsed_t - float(_w_hist[0].t) > 1.5:
		_w_hist.remove_at(0)

func _peak_window_vs() -> float:
	var m := 0.0
	for item in _vs_hist:
		m = maxf(m, float(item.vy))
	return m

func _peak_window_w() -> float:
	var m := 0.0
	for item in _w_hist:
		m = maxf(m, float(item.w))
	return m

func _tilt_deg(sim: Sim) -> float:
	var e := Sim.euler_yxz(sim.q.normalized())
	return rad_to_deg(maxf(absf(e.x), absf(e.z)))

func _ias_kt(sim: Sim) -> float:
	var vb := sim.q.inverse() * (sim.v - sim.wind)
	return maxf(0.0, -vb.z) * 1.943844

func _step_pad_hop(dt: float, sim: Sim) -> void:
	var pad: Dictionary = PADS[leg_ids[leg_idx]]
	var ppos: Vector3 = pad.pos
	var xz_dist := Vector2(sim.p.x - ppos.x, sim.p.z - ppos.z).length()
	var h_spd := Vector2(sim.v.x, sim.v.z).length()

	if sim.agl >= 1.5 and not sim.touch:
		_was_airborne = true
		if _had_contact and xz_dist > 35.0:
			_had_contact = false
			_bounces = 0

	if not _had_contact:
		_record_approach_window(sim, 0.55)

	if sim.touch:
		if not _had_contact and _was_airborne:
			_had_contact = true
			_contact_vs = maxf(_peak_window_vs(), absf(minf(0.0, sim.v.y)))
			_contact_w_deg = _peak_window_w()
			_contact_tilt_deg = _tilt_deg(sim)
		if _was_airborne and xz_dist <= 25.0 and h_spd < 2.5:
			_settled_t += dt
		else:
			_settled_t = 0.0
	else:
		if _had_contact and _was_airborne and xz_dist <= 35.0:
			_bounces += 1
			_had_contact = false
		_settled_t = 0.0

	var cue := ""
	var sev := "info"
	if not _was_airborne:
		cue = "Lift off to >= 1.5 m AGL and fly to %s" % pad.name
		sev = "info"
	elif xz_dist > 60.0:
		cue = "Fly heading %03d° · %.0f m to %s" % [_bearing_deg(sim.p, ppos), xz_dist, pad.name]
		sev = "info"
	elif xz_dist > 25.0:
		cue = "On final to %s (%.0f m) — slow below 15 kt" % [pad.name, xz_dist]
		sev = "amber"
	elif not sim.touch:
		cue = "Over %s (offset %.1f m) — set down gently (< 1.5 m/s)" % [pad.name, xz_dist]
		sev = "green" if xz_dist <= 6.0 else "amber"
	else:
		cue = "Hold steady on pad (%.1f / 0.5 s)" % minf(0.5, _settled_t)
		sev = "green"

	if _was_airborne and sim.touch and h_spd < 2.5 and xz_dist <= 25.0 and _settled_t >= 0.5:
		var vs := _contact_vs if _contact_vs > 0.0 else absf(minf(0.0, sim.v.y))
		var smooth := clampf(100.0 - _contact_tilt_deg * 3.0 - _contact_w_deg * 0.8 - float(_bounces) * 15.0, 0.0, 100.0)
		var dist_sc := clampf(100.0 * (1.0 - maxf(0.0, xz_dist - 1.5) / 23.5), 0.0, 100.0)
		var vs_sc := clampf(100.0 * (1.0 - maxf(0.0, vs - 0.5) / 3.0), 0.0, 100.0)
		var leg_score := 0.40 * dist_sc + 0.35 * vs_sc + 0.25 * smooth
		var res := {
			leg_index = leg_idx,
			pad_id = pad.id,
			pad_name = pad.name,
			pad_offset_m = xz_dist,
			touchdown_vs_mps = vs,
			smoothness = smooth,
			tilt_deg = _contact_tilt_deg,
			bounces = _bounces,
			score = leg_score,
			grade = grade_from_score(leg_score),
		}
		leg_results.append(res)
		var completed_idx := leg_idx
		leg_completed.emit(completed_idx, res)

		if leg_idx + 1 < leg_ids.size():
			leg_idx += 1
			_was_airborne = false
			_had_contact = false
			_bounces = 0
			_settled_t = 0.0
			_vs_hist.clear()
			_w_hist.clear()
			_contact_vs = 0.0
			_contact_w_deg = 0.0
			_contact_tilt_deg = 0.0
			var next_pad: Dictionary = PADS[leg_ids[leg_idx]]
			cue = "Leg %d graded %s (%.0f)! Next: %s" % [completed_idx + 1, res.grade, res.score, next_pad.name]
			sev = "green"
		else:
			var sum_score := 0.0
			for lr in leg_results:
				sum_score += float(lr.score)
			var mean_score := sum_score / maxf(1.0, float(leg_results.size()))
			var summary := {
				mission_id = current_id,
				title = current_info.title,
				category = current_info.category,
				passed = true,
				score = mean_score,
				grade = grade_from_score(mean_score),
				elapsed_s = elapsed_t,
				legs = leg_results.duplicate(true),
			}
			_complete_mission(sim, summary, "Route complete — Grade %s (%.1f%%)" % [summary.grade, mean_score])
			return

	_last_state = _build_state(sim, cue, sev)
	mission_updated.emit(_last_state)

func _step_hems_cargo(dt: float, sim: Sim) -> void:
	var pickup: Dictionary = PADS["airfield_cargo"]
	var dropoff: Dictionary = PADS["town"]
	var pickup_pos: Vector3 = pickup.pos
	var drop_pos: Vector3 = dropoff.pos
	var h_spd := Vector2(sim.v.x, sim.v.z).length()
	var nominal_len := clampf(sim.R * 1.1, 4.5, 9.0)
	var cargo_world := Vector3(pickup_pos.x, U.ground_h(pickup_pos.x, pickup_pos.z) + 0.45, pickup_pos.z)

	var cue := ""
	var sev := "info"

	if cargo_state == "WAITING_PICKUP":
		var xz_dist := Vector2(sim.p.x - pickup_pos.x, sim.p.z - pickup_pos.z).length()
		var hook_world := sim.q * sim.slung_hook + sim.p
		var hook_dist := hook_world.distance_to(cargo_world)
		var in_pickup := (xz_dist <= 4.5 or hook_dist <= nominal_len * 0.95) and sim.agl <= 5.5 and h_spd < 2.2
		if in_pickup:
			_pickup_hold_t += dt
			cue = "Hold steady over cargo (%.1f / 0.8 s)" % minf(0.8, _pickup_hold_t)
			sev = "green"
			if _pickup_hold_t >= 0.8:
				var m_add := 0.12 * float(sim.PHY.MASS)
				sim.payload_mass = m_add
				sim.attach_slung_load(m_add, nominal_len, cargo_world)
				cargo_state = "CARRYING"
				_pickup_hold_t = 0.0
				_dropoff_hold_t = 0.0
				_max_swing_deg = 0.0
				_cargo_vs_hist.clear()
				cue = "Cargo hooked (+24%% weight)! Fly to %s" % dropoff.name
				sev = "green"
		else:
			_pickup_hold_t = 0.0
			if xz_dist > 12.0:
				cue = "Hover to %s (%.0f m, brg %03d°)" % [pickup.name, xz_dist, _bearing_deg(sim.p, pickup_pos)]
				sev = "info"
			else:
				cue = "Center <= 4.5 m (now %.1f m), AGL <= 5.5 m (%.1f m), speed < 2.2 m/s" % [xz_dist, sim.agl]
				sev = "amber"
	elif cargo_state == "CARRYING":
		_max_swing_deg = maxf(_max_swing_deg, sim.slung_swing_deg)
		var c_sink := absf(minf(0.0, sim.slung_v.y)) if sim.slung_active else absf(minf(0.0, sim.v.y))
		_cargo_vs_hist.append({t = elapsed_t, vs = c_sink})
		while _cargo_vs_hist.size() > 1 and elapsed_t - float(_cargo_vs_hist[0].t) > 0.6:
			_cargo_vs_hist.remove_at(0)

		var cargo_xz := Vector2(sim.slung_p.x - drop_pos.x, sim.slung_p.z - drop_pos.z).length()
		var heli_xz := Vector2(sim.p.x - drop_pos.x, sim.p.z - drop_pos.z).length()
		var in_zone := cargo_xz <= float(dropoff.radius) or heli_xz <= float(dropoff.radius)
		var low_enough := sim.slung_on_ground or sim.agl <= 2.5

		if in_zone and low_enough and h_spd < 2.5:
			_dropoff_hold_t += dt
			cue = "Settle cargo in %s (%.1f / 0.8 s) or press R to release" % [dropoff.name, minf(0.8, _dropoff_hold_t)]
			sev = "green"
			if _dropoff_hold_t >= 0.8:
				_complete_hems_delivery(sim, cargo_xz)
				return
		else:
			_dropoff_hold_t = 0.0
			if sim.slung_swing_deg > 22.0:
				cue = "High sling swing (%.0f°) — smooth cyclic inputs! %.0f m to %s" % [sim.slung_swing_deg, heli_xz, dropoff.name]
				sev = "amber"
			elif in_zone:
				cue = "Over %s — descend gently to place load (or R to release)" % dropoff.name
				sev = "amber"
			else:
				cue = "Carry load to %s (%.0f m · swing %.0f°)" % [dropoff.name, heli_xz, sim.slung_swing_deg]
				sev = "info"

	_last_state = _build_state(sim, cue, sev)
	mission_updated.emit(_last_state)

func _complete_hems_delivery(sim: Sim, cargo_xz: float) -> void:
	var drop_pos: Vector3 = (PADS["town"] as Dictionary).pos
	var dist_m := minf(cargo_xz, Vector2(sim.p.x - drop_pos.x, sim.p.z - drop_pos.z).length())
	var place_vs := 0.0
	for item in _cargo_vs_hist:
		place_vs = maxf(place_vs, float(item.vs))
	var swing := maxf(_max_swing_deg, sim.slung_swing_deg)

	sim.payload_mass = 0.0
	sim.detach_slung_load()
	cargo_state = "DELIVERED"

	var dist_sc := clampf(100.0 * (1.0 - maxf(0.0, dist_m - 1.5) / 12.5), 0.0, 100.0)
	var vs_sc := clampf(100.0 * (1.0 - maxf(0.0, place_vs - 0.6) / 3.0), 0.0, 100.0)
	var sw_sc := clampf(100.0 - maxf(0.0, swing - 8.0) * 2.5, 0.0, 100.0)
	var score := 0.45 * dist_sc + 0.30 * vs_sc + 0.25 * sw_sc
	var summary := {
		mission_id = current_id,
		title = current_info.title,
		category = current_info.category,
		passed = true,
		score = score,
		grade = grade_from_score(score),
		elapsed_s = elapsed_t,
		dropoff_dist_m = dist_m,
		placement_vs_mps = place_vs,
		max_swing_deg = swing,
	}
	_complete_mission(sim, summary, "Cargo delivered! Grade %s (%.1f%%)" % [summary.grade, score])

func _step_drill_engine(dt: float, sim: Sim) -> void:
	if not failure_triggered:
		countdown_t -= dt
		if countdown_t <= 0.0:
			sim.fail.eng_out = true
			failure_triggered = true
		else:
			var cd_cue := "Engine failure in %.1f s — fly level ~50 kt East" % maxf(0.0, countdown_t)
			_last_state = _build_state(sim, cd_cue, "info")
			mission_updated.emit(_last_state)
			return

	var nr_pct := (sim.Om / maxf(sim.Om0, 1e-4)) * 100.0
	if not sim.touch and sim.agl > 6.0:
		_min_nr_pct = minf(_min_nr_pct, nr_pct)
	var ias_kt := _ias_kt(sim)
	var h_spd := Vector2(sim.v.x, sim.v.z).length()
	var has_wheels: bool = sim.S.has("pbrake")
	var safe_h_spd := 16.0 if has_wheels else 8.5

	if not sim.touch:
		_record_approach_window(sim, 0.5)
	elif not _had_contact:
		_had_contact = true
		_contact_vs = maxf(_peak_window_vs(), absf(minf(0.0, sim.v.y)))
		_contact_tilt_deg = _tilt_deg(sim)
	if sim.touch and has_wheels and sim.C.coll < 0.18:
		sim.S.pbrake = true

	var cue := ""
	var sev := "info"
	if sim.touch and h_spd < safe_h_spd:
		_settled_t += dt
		cue = "Touchdown — keep collective down & hold level (%.1f / 0.5 s)" % minf(0.5, _settled_t)
		sev = "green"
		if _settled_t >= 0.5:
			var vs := _contact_vs if _contact_vs > 0.0 else absf(minf(0.0, sim.v.y))
			var tracked_nr := _min_nr_pct if _min_nr_pct < 500.0 else nr_pct
			var vs_sc := clampf(100.0 * (1.0 - maxf(0.0, vs - 0.8) / 3.2), 0.0, 100.0)
			var nr_sc := clampf(100.0 - maxf(0.0, 88.0 - tracked_nr) * 4.0, 0.0, 100.0)
			var spd_free := 8.0 if has_wheels else 3.0
			var spd_sc := clampf(100.0 * (1.0 - maxf(0.0, h_spd - spd_free) / 8.0), 0.0, 100.0)
			var tilt_sc := clampf(100.0 - _contact_tilt_deg * 3.5, 0.0, 100.0)
			var score := 0.35 * vs_sc + 0.30 * nr_sc + 0.20 * spd_sc + 0.15 * tilt_sc
			var summary := {
				mission_id = current_id,
				title = current_info.title,
				category = current_info.category,
				passed = true,
				score = score,
				grade = grade_from_score(score),
				elapsed_s = elapsed_t,
				touchdown_vs_mps = vs,
				min_nr_pct = tracked_nr,
				touchdown_speed_mps = h_spd,
				contact_tilt_deg = _contact_tilt_deg,
			}
			_complete_mission(sim, summary, "Safe autorotation! Grade %s (%.1f%%)" % [summary.grade, score])
			return
	else:
		_settled_t = 0.0
		var disc_load := sim.effective_mass() / maxf(sim.AR, 1.0)
		var flare_agl := clampf(34.0 + (disc_load - 15.0) * 0.55, 34.0, 58.0)
		var cush_agl := clampf(11.0 + (disc_load - 15.0) * 0.18, 11.0, 20.0)
		if sim.touch:
			cue = "TOUCHDOWN! Collective FULL DOWN — hold level and brake (%.0f kt)" % (h_spd * 1.94384)
			sev = "amber"
		elif sim.agl <= cush_agl:
			cue = "LEVEL & CUSHION! Pull collective (W / Shift+W) to arrest sink"
			sev = "amber"
		elif sim.agl <= flare_agl:
			cue = "FLARE! Pitch nose up 15–20° to bleed speed & build Nr"
			sev = "amber"
		elif sim.C.coll > 0.35:
			cue = "ENGINE OUT — LOWER COLLECTIVE (S / Shift+S) immediately!"
			sev = "red"
		elif nr_pct < 88.0:
			cue = "LOW Nr (%.0f%%) — lower collective / aft cyclic to keep 90–120%% Nr" % nr_pct
			sev = "red"
		elif nr_pct > 128.0:
			cue = "HIGH Nr (%.0f%%) — raise collective slightly (target 90–120%%)" % nr_pct
			sev = "amber"
		elif ias_kt < 48.0:
			cue = "AIRSPEED LOW (%.0f kt) — cyclic forward toward 55–65 kt glide" % ias_kt
			sev = "amber"
		elif ias_kt > 75.0:
			cue = "AIRSPEED HIGH (%.0f kt) — cyclic aft toward 55–65 kt glide" % ias_kt
			sev = "amber"
		else:
			cue = "AUTOROTATION OK — %.0f%% Nr · %.0f kt · flare at %.0f m" % [nr_pct, ias_kt, flare_agl]
			sev = "green"

	_last_state = _build_state(sim, cue, sev)
	mission_updated.emit(_last_state)

func _step_drill_tail(dt: float, sim: Sim) -> void:
	if not failure_triggered:
		countdown_t -= dt
		if countdown_t <= 0.0:
			sim.fail.tr_out = true
			failure_triggered = true
		else:
			var cd_cue := "Tail-rotor failure in %.1f s — maintain forward airspeed" % maxf(0.0, countdown_t)
			_last_state = _build_state(sim, cd_cue, "info")
			mission_updated.emit(_last_state)
			return

	var yaw_deg_s := absf(rad_to_deg(sim.w.y))
	_peak_yaw_deg_s = maxf(_peak_yaw_deg_s, yaw_deg_s)
	var ias_kt := _ias_kt(sim)
	var h_spd := Vector2(sim.v.x, sim.v.z).length()

	if ias_kt >= 35.0 and yaw_deg_s < 12.0:
		_stabilized_t += dt
		if _stabilized_t >= 3.0:
			_stabilized_done = true
	elif not _stabilized_done:
		_stabilized_t = maxf(0.0, _stabilized_t - dt * 0.5)

	if not sim.touch:
		_record_approach_window(sim, 0.5)
	elif not _had_contact:
		_had_contact = true
		_contact_vs = maxf(_peak_window_vs(), absf(minf(0.0, sim.v.y)))
		_contact_tilt_deg = _tilt_deg(sim)

	var cue := ""
	var sev := "info"
	if sim.touch and h_spd < 12.0 and (_stabilized_done or elapsed_t > 5.0):
		_settled_t += dt
		cue = "Touchdown — hold level and reduce collective (%.1f / 0.4 s)" % minf(0.4, _settled_t)
		sev = "green"
		if _settled_t >= 0.4:
			var vs := _contact_vs if _contact_vs > 0.0 else absf(minf(0.0, sim.v.y))
			var yaw_sc := clampf(100.0 - maxf(0.0, _peak_yaw_deg_s - 15.0) * 1.4, 0.0, 100.0)
			var vs_sc := clampf(100.0 * (1.0 - maxf(0.0, vs - 0.8) / 3.2), 0.0, 100.0)
			var tilt_sc := clampf(100.0 - _contact_tilt_deg * 3.5, 0.0, 100.0)
			var score := 0.40 * yaw_sc + 0.35 * vs_sc + 0.25 * tilt_sc
			var summary := {
				mission_id = current_id,
				title = current_info.title,
				category = current_info.category,
				passed = true,
				score = score,
				grade = grade_from_score(score),
				elapsed_s = elapsed_t,
				peak_yaw_deg_s = _peak_yaw_deg_s,
				touchdown_vs_mps = vs,
				contact_tilt_deg = _contact_tilt_deg,
			}
			_complete_mission(sim, summary, "Tail-rotor recovery! Grade %s (%.1f%%)" % [summary.grade, score])
			return
	else:
		_settled_t = 0.0
		if yaw_deg_s > 25.0:
			cue = "HIGH YAW RATE (%.0f°/s) — lower collective power & accelerate >= 35 kt" % yaw_deg_s
			sev = "red"
		elif sim.agl <= 28.0 and h_spd > 10.0:
			cue = "BLEED SPEED < 20 kt (%.0f kt) & lower collective before skid contact!" % [h_spd * 1.943844]
			sev = "amber"
		elif ias_kt < 35.0:
			cue = "INCREASE AIRSPEED >= 35 kt (%.0f kt) so tail fin weathervanes" % ias_kt
			sev = "amber"
		elif not _stabilized_done:
			cue = "STABILIZE >= 35 kt & |yaw| < 12°/s (%.1f / 3.0 s) before landing" % minf(3.0, _stabilized_t)
			sev = "green"
		else:
			cue = "STABILIZED! Descend gently, reduce power & land < 20 kt"
			sev = "green"

	_last_state = _build_state(sim, cue, sev)
	mission_updated.emit(_last_state)

func _step_drill_vrs(dt: float, sim: Sim) -> void:
	_min_agl = minf(_min_agl, sim.agl)
	_peak_sink_mps = maxf(_peak_sink_mps, absf(minf(0.0, sim.v.y)))
	var ias_kt := _ias_kt(sim)
	var tilt := _tilt_deg(sim)

	var recovered_now := sim.agl > 15.0 and sim.vrs < 0.05 and ias_kt >= 36.0 and sim.v.y > -2.0 and tilt < 25.0
	if recovered_now:
		_recovery_hold_t += dt
	else:
		_recovery_hold_t = 0.0

	if _recovery_hold_t >= 2.0:
		var alt_lost := maxf(0.0, _start_agl - _min_agl)
		var alt_sc := clampf(100.0 * (1.0 - maxf(0.0, alt_lost - 45.0) / 145.0), 0.0, 100.0)
		var sink_sc := clampf(100.0 * (1.0 - maxf(0.0, _peak_sink_mps - 8.0) / 10.0), 0.0, 100.0)
		var time_sc := clampf(100.0 * (1.0 - maxf(0.0, elapsed_t - 5.0) / 15.0), 0.0, 100.0)
		var score := 0.45 * alt_sc + 0.30 * sink_sc + 0.25 * time_sc
		var summary := {
			mission_id = current_id,
			title = current_info.title,
			category = current_info.category,
			passed = true,
			score = score,
			grade = grade_from_score(score),
			elapsed_s = elapsed_t,
			altitude_lost_m = alt_lost,
			peak_sink_mps = _peak_sink_mps,
			recovery_time_s = elapsed_t,
		}
		_complete_mission(sim, summary, "VRS recovered! Grade %s (%.1f%%)" % [summary.grade, score])
		return

	var cue := ""
	var sev := "info"
	if sim.vrs > 0.2 and sim.C.coll > 0.65:
		cue = "DON'T PULL COLLECTIVE in VRS! Lower collective & push cyclic FORWARD"
		sev = "red"
	elif ias_kt < 36.0:
		cue = "VRS ACTIVE (%.0f%%) — cyclic FORWARD to >= 36 kt (now %.0f kt) & ease collective" % [sim.vrs * 100.0, ias_kt]
		sev = "red" if sim.vrs > 0.25 else "amber"
	elif sim.v.y <= -2.0:
		cue = "OUT OF DOWNWASH (%.0f kt) — raise collective smoothly to arrest sink" % ias_kt
		sev = "amber"
	else:
		cue = "RECOVERING — hold >= 36 kt & level (< 25°) (%.1f / 2.0 s)" % minf(2.0, _recovery_hold_t)
		sev = "green"

	_last_state = _build_state(sim, cue, sev)
	mission_updated.emit(_last_state)

func _handle_crash(sim: Sim) -> void:
	sim.payload_mass = 0.0
	sim.detach_slung_load()
	var reason := "Aircraft crashed during %s" % current_info.get("title", current_id)
	var summary := {
		mission_id = current_id,
		title = current_info.title,
		category = current_info.category,
		passed = false,
		score = 0.0,
		grade = "D",
		elapsed_s = elapsed_t,
		reason = reason,
		legs = leg_results.duplicate(true),
	}
	active = false
	finished = true
	failed = true
	_last_state = _build_state(sim, reason, "red")
	mission_updated.emit(_last_state)
	mission_failed.emit(reason, summary)

func _complete_mission(sim: Sim, summary: Dictionary, cue: String) -> void:
	sim.fail = {eng_out = false, tr_out = false, vrs_bias = 0.0}
	active = false
	finished = true
	failed = false
	_last_state = _build_state(sim, cue, "green")
	_last_state.summary = summary.duplicate(true)
	mission_updated.emit(_last_state)
	mission_completed.emit(summary)

static func _bearing_deg(from_pos: Vector3, to_pos: Vector3) -> int:
	var dx := to_pos.x - from_pos.x
	var dz := to_pos.z - from_pos.z
	return roundi(fposmod(rad_to_deg(atan2(dx, -dz)), 360.0)) % 360

func _build_state(sim: Sim, cue := "", severity := "info") -> Dictionary:
	var phase_text := ""
	var target_pos := Vector3.ZERO
	var target_name := ""
	var dist_m := 0.0
	var brg_deg := 0
	var leg_count := leg_ids.size()

	if current_id == "pad_hop" and leg_count > 0:
		var idx := clampi(leg_idx, 0, leg_count - 1)
		var pd: Dictionary = PADS[leg_ids[idx]]
		target_pos = pd.pos
		target_name = pd.name
		phase_text = "Leg %d/%d: %s" % [idx + 1, leg_count, target_name]
	elif current_id == "hems_cargo":
		var pd: Dictionary = PADS["airfield_cargo"] if cargo_state == "WAITING_PICKUP" else PADS["town"]
		target_pos = pd.pos
		target_name = pd.name
		phase_text = "%s (%s)" % [cargo_state, target_name]
	elif current_id != "":
		phase_text = current_info.get("title", current_id)

	if sim != null and target_name != "":
		dist_m = Vector2(sim.p.x - target_pos.x, sim.p.z - target_pos.z).length()
		brg_deg = _bearing_deg(sim.p, target_pos)

	return {
		active = active,
		finished = finished,
		failed = failed,
		id = current_id,
		title = current_info.get("title", ""),
		category = current_info.get("category", ""),
		phase_text = phase_text,
		coaching = cue,
		severity = severity,
		dist_m = dist_m,
		brg_deg = brg_deg,
		leg_idx = leg_idx,
		leg_count = leg_count,
		leg_ids = leg_ids.duplicate(),
		cargo_state = cargo_state,
		target_pos = target_pos,
		target_name = target_name,
		elapsed_s = elapsed_t,
	}
