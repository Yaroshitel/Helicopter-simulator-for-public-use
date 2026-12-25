extends Node3D
## Live UDP bridge connecting Godot 3D to Python RL / classical pilots (`rl/bridge.py`).
## Hotkeys (wired in main.gd):
##   I   — Toggle AI Pilot ON / OFF (Human vs. AI)
##   Tab — Cycle pilot: PPO (S2 real) -> PPO (S1 assist) -> PID -> Naive
##   O   — Move 3D hover target to current helicopter position
##   K   — Instant 10 m mid-air hover drop (exact RL benchmark start!)
##   L   — Toggle sim.lev_scale between 1.0 (Godot assist) and 0.0 (real unstable)

const PILOTS := ["ppo_real", "ppo_assist", "ppo_blind", "pid", "naive"]
const PILOT_NAMES := {
	"ppo_real": "PPO (S2 real)",
	"ppo_assist": "PPO (S1 assist)",
	"ppo_blind": "PPO (Blind-Trained)",
	"pid": "PID (Classical)",
	"naive": "Naive (P-only)",
}

var sim: Sim
var main_ref: Node3D
var enabled := false
var pilot_idx := 0
var blind_rates := false
var host := "127.0.0.1"
var port := 5555

var target_pos := Vector3(0.0, 10.0, 0.0)
var target_yaw := 0.0

var _udp := PacketPeerUDP.new()
var _connected := false
var _tx_accum := 0.0
var _seq := 0
var _need_reset := true
var _last_reply_t := -10.0
var _last_act := [0.0, 0.0, 0.0794, 0.0]
var _last_label := "PPO (S2 real)"
var _last_err := 0.0
var _last_tilt := 0.0

var _marker: Node3D
var _ring_mat: StandardMaterial3D
var _hud_layer: CanvasLayer
var _hud_label: Label


func setup(p_main: Node3D, p_sim: Sim, p_port: int = 5555) -> void:
	main_ref = p_main
	sim = p_sim
	port = p_port
	var gh := U.ground_h(0.0, 0.0)
	target_pos = Vector3(0.0, gh + 10.0, 0.0)
	var trim := _compute_hover_trim(target_pos)
	_last_act[2] = float(trim.coll_norm)
	_build_marker()
	_build_hud()
	_connect_udp()


func _compute_hover_trim(t_pos: Vector3) -> Dictionary:
	var r := 0.95 if sim.IS_SOVIET else (1.00 if sim.IS_TURBINE else 1.02)
	var Om := r * sim.Om0
	var R := sim.R
	var AR := sim.AR
	var rho := 1.225 * exp(-maxf(0.0, t_pos.y) / 9000.0)
	var dr := rho / 1.225

	var gh := U.ground_h(t_pos.x, t_pos.z)
	var hA := (t_pos.y + sim.HUB.y) - gh
	var ge := 1.0
	if hA < R * 1.5:
		var h_eff := maxf(hA, R * 0.3)
		var ratio := R / (4.0 * h_eff)
		ge = minf(1.35, 1.0 / (1.0 - ratio * ratio))

	var ST: Array = sim.PHY.ST
	var rho_ar_om2_r2 := rho * AR * Om * Om * R * R
	var mg := sim.effective_mass() * 9.81
	var CT := mg / (ge * U.sstep(float(ST[0]), float(ST[1]), r) * rho_ar_om2_r2)
	var li := sqrt(1.15 * CT * 0.5)
	var th := 3.0 * (2.0 * CT / (sim.SIG * sim.CLA) + 0.5 * li)
	var coll := clampf((th - float(sim.PHY.TH0)) / float(sim.PHY.THR), 0.0, 1.0)
	var Qr := (CT * li + sim.SIG * sim.CD0 * 0.125) * (rho_ar_om2_r2 * R)

	var qb := sim.IR * 0.023 if sim.IS_TURBINE else 30.0 * (sim.QMAX / 4500.0)
	var Qd := Qr + qb
	for _k in 10:
		var Ttr := sim.DIR * Qd / sim.TRP.z
		var abs_ttr := absf(Ttr)
		var Qtr := (abs_ttr * sqrt(abs_ttr / (2.0 * rho * float(sim.PHY.TRA))) / 0.75 + float(sim.PHY.TRP0) * r * r * r) / Om
		Qd = Qr + Qtr + qb

	var trim := {
		coll = coll,
		coll_norm = 2.0 * coll - 1.0,
		ped = 0.0,
		Om = Om,
		li = li,
		Qd = Qd,
		T = mg,
	}
	if sim.IS_TURBINE:
		var P_req := Qd * Om
		var ep_each := P_req / float(sim.N_ENG)
		var ng_norm := pow(ep_each / sim.P_ENG, 1.0 / 1.6)
		var ng := 60.0 + 40.0 * ng_norm
		var dem := pow((ng - 60.0) / 40.0, 1.6)
		var gi := clampf(dem - 0.55 * coll, -0.5, 1.0)
		trim["ng"] = ng
		trim["gi"] = gi
		trim["hydP"] = 65.0
		trim["mgbP"] = 4.0
		trim["hb"] = 1.0
	else:
		var q_s := sim.QMAX / 4500.0
		var Qn := Qd + (30.0 + 320.0 * r * r) * q_s
		var frac := Qn / sim.QMAX
		var base_f := frac / minf(r * 2.5, 1.0)
		var dr_term := minf(dr * 1.02, 1.0)
		var thr_pow := (base_f + 0.05 * r) / dr_term
		var thr := pow((thr_pow - 0.03) / 0.97, 1.0 / 1.5)
		var gi := clampf(thr - (0.25 + 0.4 * coll), -1.0, 1.0)
		trim["We"] = Om
		trim["gi"] = gi
	return trim


func _connect_udp() -> void:
	_udp.close()
	var err := _udp.connect_to_host(host, port)
	_connected = (err == OK)


func _build_marker() -> void:
	_marker = Node3D.new()
	_ring_mat = StandardMaterial3D.new()
	_ring_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_ring_mat.albedo_color = Color(0.18, 0.95, 0.45, 0.85)
	_ring_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_ring_mat.no_depth_test = false

	var torus := TorusMesh.new()
	torus.inner_radius = 1.65
	torus.outer_radius = 1.95
	torus.rings = 32
	torus.ring_segments = 12
	var ring := MeshInstance3D.new()
	ring.mesh = torus
	ring.material_override = _ring_mat
	ring.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_marker.add_child(ring)

	var dot_mesh := SphereMesh.new()
	dot_mesh.radius = 0.22
	dot_mesh.height = 0.44
	var dot := MeshInstance3D.new()
	dot.mesh = dot_mesh
	dot.material_override = _ring_mat
	dot.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_marker.add_child(dot)

	_marker.position = target_pos
	_marker.visible = false
	add_child(_marker)


func _build_hud() -> void:
	_hud_layer = CanvasLayer.new()
	_hud_layer.layer = 15

	var panel := PanelContainer.new()
	panel.anchor_left = 0.5
	panel.anchor_right = 0.5
	panel.anchor_top = 0.0
	panel.offset_left = -360.0
	panel.offset_right = 360.0
	panel.offset_top = 48.0
	panel.offset_bottom = 82.0

	var sb := StyleBoxFlat.new()
	sb.bg_color = Color(0.06, 0.08, 0.12, 0.78)
	sb.border_color = Color(0.25, 0.78, 0.48, 0.75)
	sb.set_border_width_all(1)
	sb.set_corner_radius_all(6)
	sb.content_margin_left = 12
	sb.content_margin_right = 12
	sb.content_margin_top = 5
	sb.content_margin_bottom = 5
	panel.add_theme_stylebox_override("panel", sb)

	_hud_label = Label.new()
	_hud_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_hud_label.add_theme_font_size_override("font_size", 13)
	_hud_label.add_theme_color_override("font_color", Color(0.92, 0.96, 0.98))
	panel.add_child(_hud_label)

	_hud_layer.add_child(panel)
	_hud_layer.visible = false
	add_child(_hud_layer)
	_refresh_hud(0.0)


func show_hud(v: bool) -> void:
	if _hud_layer:
		_hud_layer.visible = v


func set_pilot_by_key(key: String) -> void:
	var idx := PILOTS.find(key)
	if idx >= 0:
		pilot_idx = idx
		_last_label = PILOT_NAMES.get(key, key)
		_need_reset = true


func toggle_ai() -> void:
	enabled = not enabled
	_need_reset = true
	_marker.visible = enabled
	show_hud(enabled)
	if enabled and sim:
		# If currently flying well above ground, hold target near current height; otherwise 10m above pad
		if sim.agl > 2.5:
			set_target_here()
		else:
			var gh := U.ground_h(sim.p.x, sim.p.z)
			target_pos = Vector3(sim.p.x, gh + 10.0, sim.p.z)
			target_yaw = Sim.euler_yxz(sim.q).y
			_marker.position = target_pos
		_last_act = [sim.C.cx, sim.C.cy, 2.0 * sim.C.coll - 1.0, sim.C.ped]


func cycle_pilot() -> void:
	pilot_idx = (pilot_idx + 1) % PILOTS.size()
	_last_label = PILOT_NAMES[PILOTS[pilot_idx]]
	_need_reset = true


func set_target_here() -> void:
	if not sim: return
	var gh := U.ground_h(sim.p.x, sim.p.z)
	target_pos = Vector3(sim.p.x, maxf(gh + 3.0, sim.p.y), sim.p.z)
	target_yaw = Sim.euler_yxz(sim.q).y
	_marker.position = target_pos
	_need_reset = true


func toggle_lev_scale() -> void:
	if not sim: return
	sim.lev_scale = 0.0 if sim.lev_scale > 0.5 else 1.0


func spawn_hover_10m(with_perturbation: bool = true) -> void:
	if not sim: return
	sim.reset()
	sim.quick()
	var gh := U.ground_h(0.0, 0.0)
	target_pos = Vector3(0.0, gh + 10.0, 0.0)
	target_yaw = 0.0
	_marker.position = target_pos

	# Start in clean mid-air hover equilibrium (matching rl/env.py)
	var trim := _compute_hover_trim(target_pos)
	var coll_trim := float(trim.coll)
	sim.p = target_pos + (Vector3(0.7, -0.3, -0.6) if with_perturbation else Vector3.ZERO)
	sim.v = Vector3(0.25, 0.0, -0.2) if with_perturbation else Vector3.ZERO
	if with_perturbation:
		sim.q = (Quaternion(Vector3.UP, 0.12) * Quaternion(Vector3.RIGHT, 0.06) * Quaternion(Vector3.BACK, -0.07)).normalized()
	else:
		sim.q = Quaternion.IDENTITY
	sim.w = Vector3.ZERO
	sim.Om = float(trim.Om)
	sim.li = float(trim.li)
	sim.lam = float(trim.li)
	sim.Qd = float(trim.Qd)
	sim.Qref = float(trim.Qd)
	sim.T = float(trim.T)
	sim.S.gi = float(trim.gi)
	if sim.IS_TURBINE:
		var ng := float(trim.ng)
		for i in sim.N_ENG:
			sim.S.eng[i].ng = ng
		sim.S.hydP = float(trim.hydP)
		sim.S.mgbP = float(trim.mgbP)
		sim.S.hb = float(trim.hb)
	else:
		sim.We = float(trim.We)
	sim.C.cx = 0.0; sim.C.cy = 0.0; sim.C.tx = 0.0; sim.C.ty = 0.0
	sim.C.coll = coll_trim; sim.C.ped = float(trim.ped)
	sim.agl = sim.p.y - U.ground_h(sim.p.x, sim.p.z) - sim.PHY.agl0

	_last_act = [0.0, 0.0, float(trim.coll_norm), float(trim.ped)]
	_need_reset = true
	_marker.visible = true
	if main_ref and main_ref.ui:
		main_ref.ui.hide_msg()


func step_control(dt: float, t_now: float) -> void:
	if not sim: return

	# Always drain incoming UDP replies
	while _connected and _udp.get_available_packet_count() > 0:
		var raw := _udp.get_packet().get_string_from_utf8()
		var parsed = JSON.parse_string(raw)
		if typeof(parsed) == TYPE_DICTIONARY and parsed.has("act"):
			var a: Array = parsed["act"]
			if a.size() == 4:
				_last_act = [float(a[0]), float(a[1]), float(a[2]), float(a[3])]
				_last_label = str(parsed.get("pilot_label", _last_label))
				_last_err = float(parsed.get("pos_err", _last_err))
				_last_tilt = float(parsed.get("tilt_deg", _last_tilt))
				_last_reply_t = t_now

	if enabled and not sim.is_crashed:
		_tx_accum += dt
		if _tx_accum >= (1.0 / 30.0) or _need_reset:
			_tx_accum = 0.0
			_send_state()
			_need_reset = false

		# Apply latest AI controls directly (and mirror to tx/ty so cockpit cyclic animates)
		sim.C.cx = clampf(float(_last_act[0]), -1.0, 1.0)
		sim.C.cy = clampf(float(_last_act[1]), -1.0, 1.0)
		sim.C.tx = sim.C.cx
		sim.C.ty = sim.C.cy
		sim.C.coll = clampf(0.5 * (float(_last_act[2]) + 1.0), 0.0, 1.0)
		sim.C.ped = clampf(float(_last_act[3]), -1.0, 1.0)

	# Update 3D target ring color (green when < 1m, amber otherwise)
	var live_err := sim.p.distance_to(target_pos)
	if _marker and _marker.visible:
		_ring_mat.albedo_color = Color(0.18, 0.95, 0.45, 0.85) if live_err < 1.0 else Color(0.98, 0.72, 0.18, 0.85)

	_refresh_hud(t_now)


func _send_state() -> void:
	if not _connected:
		_connect_udp()
	if not _connected:
		return
	_seq += 1
	var pkt := {
		"seq": _seq,
		"pilot": PILOTS[pilot_idx],
		"reset": _need_reset,
		"air": sim.AIR,
		"mi8": sim.MI8,
		"blind": blind_rates,
		"p": [sim.p.x, sim.p.y, sim.p.z],
		"v": [sim.v.x, sim.v.y, sim.v.z],
		"q": [sim.q.x, sim.q.y, sim.q.z, sim.q.w],
		"w": [sim.w.x, sim.w.y, sim.w.z],
		"Om": sim.Om,
		"Om0": sim.Om0,
		"agl": sim.agl,
		"target": [target_pos.x, target_pos.y, target_pos.z],
		"target_yaw": target_yaw,
		"prev_act": _last_act,
	}
	_udp.put_packet(JSON.stringify(pkt).to_utf8_buffer())


func _refresh_hud(t_now: float) -> void:
	if not _hud_label or not sim: return
	var lev_txt := "lev=1.0" if sim.lev_scale > 0.5 else "lev=0.0(real)"
	var live_err := sim.p.distance_to(target_pos)
	var up_y := clampf(1.0 - 2.0 * (sim.q.x * sim.q.x + sim.q.z * sim.q.z), -1.0, 1.0)
	var tilt_deg := rad_to_deg(acos(up_y))
	if enabled:
		var link := "LIVE" if (t_now - _last_reply_t) < 1.0 else "NO BRIDGE (run rl/bridge.py)"
		_hud_label.text = "AI [%s]: %s  |  err %.2fm  |  tilt %.1f°  |  %s  |  [I] Human  [Tab] Pilot  [K] 10m Drop  [L] lev" % [
			link, _last_label, live_err, tilt_deg, lev_txt
		]
	else:
		_hud_label.text = "HUMAN PILOT  |  err %.2fm  |  tilt %.1f°  |  %s  |  [I] AI On (%s)  [Tab] Pilot  [K] 10m Drop  [L] lev" % [
			live_err, tilt_deg, lev_txt, PILOT_NAMES[PILOTS[pilot_idx]]
		]
