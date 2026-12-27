class_name R22Panels
## High-resolution 2D SubViewport panel drawers & coordinate layouts for the Robinson R22 Beta II cockpit.
## Matches r22_cockpit.py physical meters, dial coordinates, and SubViewport quads 1:1.

const DEFAULT_PS := 1600.0
const FRONT_W := 0.48
const FRONT_H := 0.34
const PED_W := 0.24
const PED_H := 0.34


static func gauge_specs() -> Array:
	return R22PanelBase.gauge_specs()


static func front_switch_specs() -> Array:
	return R22PanelBase.front_switch_specs()


static func pedestal_ctrl_specs() -> Array:
	return R22PanelBase.pedestal_ctrl_specs()


class R22PanelBase extends Gauges:
	const C_PANEL := Color("1e2228")
	const C_SUB := Color("161a20")
	const C_WELL := Color("030405")
	const C_STENCIL := Color("eceff4")
	const C_AMBER := Color("ffb866")
	const C_RED := Color("ef4444")
	const C_GREEN := Color("3ee07a")
	const C_CYAN := Color("56d8ff")

	static func _gauges_dict() -> Array:
		var A0 := deg_to_rad(135.0)
		var A1 := deg_to_rad(405.0)
		var fmt10 := func(v: float) -> String: return str(int(v / 10.0))
		return [
			{"id": "tach", "c_id": "tach", "x": -0.178, "y": 0.088, "r": 0.032, "o": {
				"t": "ROTOR / ENG", "t2": "% RPM", "min": 50.0, "max": 120.0, "maj": 10.0, "mn": 5.0,
				"a0": A0, "a1": A1, "lab": [60.0, 80.0, 97.0, 104.0, 110.0],
				"arcs": [[50.0, 97.0, "f59e0b"], [97.0, 104.0, "22c55e"], [104.0, 120.0, "ef4444"]],
			}},
			{"id": "asi", "c_id": "asi", "x": -0.098, "y": 0.088, "r": 0.032, "o": {
				"t": "AIRSPEED", "t2": "KNOTS", "min": 0.0, "max": 130.0, "maj": 20.0, "mn": 5.0,
				"a0": deg_to_rad(-90.0), "a1": deg_to_rad(235.0), "lab": [0.0, 20.0, 40.0, 60.0, 80.0, 100.0, 120.0],
				"arcs": [[40.0, 85.0, "22c55e"], [85.0, 102.0, "f59e0b"], [102.0, 130.0, "ef4444"]],
			}},
			{"id": "ai", "c_id": "ai", "x": -0.018, "y": 0.088, "r": 0.034, "o": null},
			{"id": "alt", "c_id": "galt", "x": 0.062, "y": 0.088, "r": 0.032, "o": {
				"t": "ALT", "t2": "100 FT", "min": 0.0, "max": 10.0, "maj": 1.0, "mn": 0.2,
				"a0": -PI / 2.0, "a1": -PI / 2.0 + TAU, "lab": [0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0],
			}},
			{"id": "map", "c_id": "map", "x": -0.178, "y": 0.012, "r": 0.031, "o": {
				"t": "MAN PRESS", "t2": "IN HG", "min": 10.0, "max": 32.0, "maj": 5.0, "mn": 1.0,
				"a0": A0, "a1": A1, "lab": [10.0, 15.0, 20.0, 25.0, 30.0],
				"arcs": [[16.0, 24.5, "22c55e"], [24.5, 27.0, "f59e0b"], [27.0, 32.0, "ef4444"]],
			}},
			{"id": "vsi", "c_id": "vsi", "x": -0.098, "y": 0.012, "r": 0.031, "o": {
				"t": "VERT SPD", "t2": "100 FPM", "min": -20.0, "max": 20.0, "maj": 5.0, "mn": 1.0,
				"a0": deg_to_rad(10.0), "a1": deg_to_rad(350.0), "lab": [-20.0, -10.0, 0.0, 10.0, 20.0],
			}},
			{"id": "clk", "c_id": "clk", "x": -0.018, "y": 0.012, "r": 0.028, "o": null},
			{"id": "hobbs", "c_id": "hobbs", "x": 0.062, "y": 0.012, "r": 0.028, "o": null},
			{"id": "oilt", "c_id": "oilt", "x": 0.138, "y": 0.100, "r": 0.021, "o": {
				"t": "OIL T", "t2": "F", "min": 60.0, "max": 260.0, "maj": 50.0, "mn": 25.0,
				"a0": A0, "a1": A1, "lab": [100.0, 150.0, 200.0, 250.0],
				"arcs": [[120.0, 220.0, "22c55e"], [220.0, 260.0, "ef4444"]],
			}},
			{"id": "oilp", "c_id": "oilp", "x": 0.198, "y": 0.100, "r": 0.021, "o": {
				"t": "OIL P", "t2": "PSI", "min": 0.0, "max": 120.0, "maj": 30.0, "mn": 15.0,
				"a0": A0, "a1": A1, "lab": [0.0, 30.0, 60.0, 90.0, 120.0],
				"arcs": [[0.0, 25.0, "ef4444"], [55.0, 95.0, "22c55e"], [95.0, 120.0, "ef4444"]],
			}},
			{"id": "cht", "c_id": "cht", "x": 0.138, "y": 0.048, "r": 0.021, "o": {
				"t": "CHT", "t2": "F", "min": 100.0, "max": 520.0, "maj": 100.0, "mn": 50.0,
				"a0": A0, "a1": A1, "lab": [100.0, 200.0, 300.0, 400.0, 500.0],
				"arcs": [[200.0, 440.0, "22c55e"], [440.0, 520.0, "ef4444"]],
			}},
			{"id": "cat", "c_id": "cat", "x": 0.198, "y": 0.048, "r": 0.021, "o": {
				"t": "CARB T", "t2": "C", "min": -20.0, "max": 40.0, "maj": 15.0, "mn": 5.0,
				"a0": A0, "a1": A1, "lab": [-20.0, 0.0, 20.0, 40.0],
				"arcs": [[-15.0, 5.0, "f59e0b"]],
			}},
			{"id": "fuelm", "c_id": "fuelm", "x": 0.138, "y": -0.004, "r": 0.021, "o": {
				"t": "MAIN", "t2": "GAL", "min": 0.0, "max": 20.0, "maj": 5.0, "mn": 2.5,
				"a0": A0, "a1": A1, "lab": [0.0, 5.0, 10.0, 15.0, 20.0],
				"arcs": [[0.0, 2.5, "ef4444"]],
			}},
			{"id": "fuela", "c_id": "fuela", "x": 0.198, "y": -0.004, "r": 0.021, "o": {
				"t": "AUX", "t2": "GAL", "min": 0.0, "max": 12.0, "maj": 4.0, "mn": 2.0,
				"a0": A0, "a1": A1, "lab": [0.0, 4.0, 8.0, 12.0],
				"arcs": [[0.0, 1.5, "ef4444"]],
			}},
			{"id": "amm", "c_id": "amm", "x": 0.168, "y": -0.056, "r": 0.021, "o": {
				"t": "AMPS", "min": -60.0, "max": 60.0, "maj": 30.0, "mn": 15.0,
				"a0": A0, "a1": A1, "lab": [-60.0, -30.0, 0.0, 30.0, 60.0],
				"fmt": fmt10,
			}},
		]

	static func gauge_specs() -> Array:
		var out := []
		for g in _gauges_dict():
			out.append({"id": g.c_id, "x": g.x, "y": g.y, "r": g.r})
		return out

	static func front_switch_specs() -> Array:
		return [
			{"id": "clutch", "x": -0.200, "y": -0.118, "label": "CLUTCH", "on": "ENG", "off": "DIS", "col": Color("ef4444"), "guarded": true},
			{"id": "batt",   "x": -0.156, "y": -0.118, "label": "BATT",   "on": "ON",  "off": "OFF", "col": C_STENCIL, "guarded": false},
			{"id": "alt",    "x": -0.112, "y": -0.118, "label": "ALT",    "on": "ON",  "off": "OFF", "col": C_STENCIL, "guarded": false},
			{"id": "avion",  "x": -0.068, "y": -0.118, "label": "AVION",  "on": "ON",  "off": "OFF", "col": C_STENCIL, "guarded": false},
			{"id": "gov",    "x": -0.024, "y": -0.118, "label": "GOV",    "on": "ON",  "off": "OFF", "col": C_STENCIL, "guarded": false},
			{"id": "strobe", "x":  0.020, "y": -0.118, "label": "STRB",   "on": "ON",  "off": "OFF", "col": C_STENCIL, "guarded": false},
			{"id": "nav",    "x":  0.064, "y": -0.118, "label": "NAV",    "on": "ON",  "off": "OFF", "col": C_STENCIL, "guarded": false},
			{"id": "ldg",    "x":  0.108, "y": -0.118, "label": "LDG",    "on": "ON",  "off": "OFF", "col": C_STENCIL, "guarded": false},
			{"id": "dome",   "x":  0.152, "y": -0.118, "label": "DOME",   "on": "ON",  "off": "OFF", "col": C_AMBER,   "guarded": false},
		]

	static func pedestal_ctrl_specs() -> Array:
		return [
			{"id": "mix",    "x": -0.062, "y": -0.102, "label": "MIXTURE"},
			{"id": "carb",   "x":  0.062, "y": -0.102, "label": "CARB HEAT"},
			{"id": "fuelV",  "x": -0.062, "y": -0.146, "label": "FUEL ON"},
			{"id": "rbrake", "x":  0.062, "y": -0.146, "label": "R-BRAKE"},
		]


class R22FrontPanel extends R22PanelBase:
	var _specs: Array = []
	var _vsi_f: float = 0.0
	var _vsi_prev_alt: float = 0.0
	var _vsi_inited: bool = false

	func _init() -> void:
		super._init()
		PS = DEFAULT_PS
		size = Vector2(FRONT_W * PS, FRONT_H * PS)
		_specs = _gauges_dict()

	func _sim_obj():
		if heli != null and "sim" in heli:
			return heli.sim
		return null

	func compute_dirty_key(sim) -> String:
		if sim == null or sim.S == null:
			return "uninit"
		var S = sim.S
		var pwr: bool = bool(S.get("batt", false)) or bool(S.get("elec", false))
		var av: bool = pwr and bool(S.get("avion", false))
		var om0: float = maxf(float(sim.Om0), 0.001)
		var mr := int(round(clampf(float(sim.Om) / om0 * 100.0, 0.0, 130.0) * 2.0))
		var er := int(round(clampf(float(sim.We) / om0 * 100.0, 0.0, 130.0) * 2.0))
		var vb: Vector3 = sim.q.inverse() * (sim.v - sim.wind)
		var kts := int(round(maxf(0.0, -vb.z * 1.94384)))
		var alt_i := int(round(sim.p.y * 3.28084 * 0.25))
		var e: Vector3 = Sim.euler_yxz(sim.q)
		var pit_i := int(round(e.x * 40.0)) if av else 0
		var rol_i := int(round(e.z * 40.0)) if av else 0
		var amb := 29.92 * exp(-maxf(0.0, sim.p.y) / 8400.0)
		var re := clampf(float(sim.We) / om0, 0.0, 1.0)
		var map_v := amb - (amb - amb * (0.25 + 0.68 * float(S.get("frac", 0.0)))) * clampf(re * 2.0, 0.0, 1.0)
		var map_i := int(round(map_v * 2.0))
		var vsi_i := int(round(sim.v.y * 19.685))
		var ot_i := int(round(float(S.get("oilT", 60.0)) * 0.5)) if pwr else 0
		var op_i := int(round(float(S.get("oilP", 0.0)) * 0.5))
		var ch_i := int(round(float(S.get("cht", 100.0)) * 0.5)) if pwr else 0
		var ct_i := int(round(float(S.get("carbT", 15.0))))
		var fm_i := int(round(float(S.get("fuelM", 0.0)) * 2.0)) if pwr else 0
		var fa_i := int(round(float(S.get("fuelA", 0.0)) * 2.0)) if pwr else 0
		var am_i := int(round(float(S.get("amps", 0.0)))) if pwr else 0
		var hb_i := int(floor(float(S.get("hobbs", 0.0)) * 10.0))
		var clk_s := int(Time.get_ticks_msec() / 1000) if pwr else 0
		var flags := "%d%d%d%d%d%d%d%d" % [
			1 if pwr else 0,
			1 if av else 0,
			1 if bool(S.get("clutch", false)) else 0,
			1 if bool(S.get("cm", false)) else 0,
			1 if bool(S.get("low", false)) else 0,
			1 if not bool(S.get("alt", false)) else 0,
			1 if bool(S.get("rbrake", false)) else 0,
			1 if not bool(S.get("gov", false)) else 0,
		]
		return "%s|%d|%d|%d|%d|%d|%d|%d|%d|%d|%d|%d|%d|%d|%d|%d|%d|%d" % [
			flags, mr, er, kts, alt_i, pit_i, rol_i, map_i, vsi_i, ot_i, op_i, ch_i, ct_i, fm_i, fa_i, am_i, hb_i, clk_s
		]

	func _draw() -> void:
		var sim = _sim_obj()
		var S = sim.S if sim != null else null
		var pwr := S != null and (bool(S.get("batt", false)) or bool(S.get("elec", false)))
		var el := S != null and bool(S.get("elec", false))
		var av := pwr and bool(S.get("avion", false))

		# Sub-plates: Top ann housing, left flight/map group, right engine/fuel group, lower switch bar
		panel_plate(C_PANEL, [
			[Rect2(P2(-0.222, 0.160), Vector2(0.444 * PS, 0.028 * PS)), ""],
			[Rect2(P2(-0.222, 0.128), Vector2(0.324 * PS, 0.164 * PS)), "FLIGHT / NAV"],
			[Rect2(P2(0.108, 0.128), Vector2(0.116 * PS, 0.214 * PS)), "ENGINE / FUEL"],
			[Rect2(P2(-0.222, -0.088), Vector2(0.444 * PS, 0.068 * PS)), ""],
		])

		# 1. Top annunciator strip (strictly dark when unpowered!)
		var ann_w := 0.052
		var ann_h := 0.018
		var ann_y := 0.155
		var om0: float = maxf(float(sim.Om0), 0.001) if sim != null else 53.4
		var we_r: float = float(sim.We) / om0 if sim != null else 0.0
		var lamps := [
			["CLUTCH",   Color("f59e0b"), pwr and bool(S.get("cm", false))],
			["MR TEMP",  Color("ef4444"), false],
			["LOW RPM",  Color("ef4444"), pwr and bool(S.get("low", false))],
			["ALT",      Color("f59e0b"), pwr and not (bool(S.get("alt", false)) and bool(S.get("running", false)) and we_r > 0.5)],
			["LOW FUEL", Color("f59e0b"), pwr and float(S.get("fuelM", 20.0)) < 3.0],
			["R-BRAKE",  Color("f59e0b"), pwr and bool(S.get("rbrake", false))],
			["OIL",      Color("ef4444"), pwr and float(S.get("oilP", 0.0)) < 25.0],
			["GOV OFF",  Color("f59e0b"), pwr and not bool(S.get("gov", false))],
		]
		var x_start := -0.210
		var x_step := 0.053
		for i in lamps.size():
			var lm = lamps[i]
			ann(x_start + i * x_step, ann_y, ann_w, ann_h, lm[0], lm[1], lm[2], 10.5)

		var e: Vector3 = Sim.euler_yxz(sim.q) if sim != null else Vector3.ZERO
		var vb: Vector3 = (sim.q.inverse() * (sim.v - sim.wind)) if sim != null else Vector3.ZERO
		var ias_kts: float = maxf(0.0, -vb.z * 1.94384)
		if sim != null:
			var vsi_tgt: float = sim.v.y * 196.85 / 1000.0
			_vsi_f = lerpf(_vsi_f, vsi_tgt, 0.25)

		# 2. All 15 dials
		for g in _specs:
			dial(g)
			var gid: String = g.id
			if gid == "ai":
				var pit: float = clampf(e.x, -0.5, 0.5) if (sim != null and av) else 0.0
				var rol: float = clampf(-e.z, -1.2, 1.2) if (sim != null and av) else 0.0
				attitude_w(g, pit, rol, av)
			elif gid == "clk":
				if pwr:
					var tm := Time.get_time_dict_from_system()
					var volts := 14.1 if float(S.get("amps", 0.0)) > 0.0 else 12.4 * minf(1.0, float(S.get("batQ", 1.0)) + 0.6)
					digital(g, ["%02d:%02d UTC" % [tm.hour, tm.minute], "%.1f V" % volts], true)
				else:
					digital(g, [], false)
			elif gid == "hobbs":
				var hb := float(S.get("hobbs", 0.0)) if S != null else 0.0
				var hb_on := pwr or (S != null and float(S.get("oilP", 0.0)) > 10.0)
				digital(g, ["HOBBS", "%06.1f" % hb], hb_on)
			elif gid == "tach":
				var r_pct := clampf(float(sim.Om) / om0 * 100.0, 50.0, 120.0) if (sim != null and pwr) else 50.0
				var e_pct := clampf(float(sim.We) / om0 * 100.0, 50.0, 120.0) if (sim != null and pwr) else 50.0
				needle(g, A(g, e_pct), 0.72, 0.044, C_AMBER)
				needle(g, A(g, r_pct), 0.84, 0.046, C_STENCIL)
				var cp := P2(g.x, g.y)
				var rr: float = g.r * PS
				txt("R", cp + Vector2(-rr * 0.30, -rr * 0.20), rr * 0.17, C_STENCIL)
				txt("E", cp + Vector2(rr * 0.30, -rr * 0.20), rr * 0.17, C_AMBER)
			elif gid == "asi":
				var kts := clampf(0.0 if ias_kts < 15.0 else ias_kts, 0.0, 130.0)
				needle(g, A(g, kts), 0.84, 0.048, C_STENCIL)
			elif gid == "alt":
				var ft := maxf(0.0, sim.p.y * 3.28084) if sim != null else 0.0
				needle(g, A(g, fmod(ft, 10000.0) / 1000.0), 0.56, 0.068, C_AMBER)
				needle(g, A(g, fmod(ft, 1000.0) / 100.0), 0.84, 0.044, C_STENCIL)
			elif gid == "map":
				var amb := 29.92 * exp(-maxf(0.0, sim.p.y if sim != null else 0.0) / 8400.0)
				var mv := clampf(amb - (amb - amb * (0.25 + 0.68 * float(S.get("frac", 0.0)))) * clampf(we_r * 2.0, 0.0, 1.0) if S != null else 29.9, 10.0, 32.0)
				needle(g, A(g, mv), 0.84, 0.048, C_STENCIL)
			elif gid == "vsi":
				var vv := clampf(_vsi_f * 10.0, -20.0, 20.0)
				needle(g, A(g, vv), 0.84, 0.048, C_STENCIL)
			elif gid == "oilt":
				var v := clampf(float(S.get("oilT", 60.0)), 60.0, 260.0) if (S != null and pwr) else 60.0
				needle(g, A(g, v), 0.82, 0.056, C_STENCIL)
			elif gid == "oilp":
				var v := clampf(float(S.get("oilP", 0.0)), 0.0, 120.0) if (S != null and (pwr or float(S.get("oilP", 0.0)) > 0.0)) else 0.0
				needle(g, A(g, v), 0.82, 0.056, C_STENCIL)
			elif gid == "cht":
				var v := clampf(float(S.get("cht", 100.0)), 100.0, 520.0) if (S != null and pwr) else 100.0
				needle(g, A(g, v), 0.82, 0.056, C_STENCIL)
			elif gid == "cat":
				var v := clampf(float(S.get("carbT", 15.0)), -20.0, 40.0) if (S != null and pwr) else -20.0
				needle(g, A(g, v), 0.82, 0.056, C_STENCIL)
			elif gid == "fuelm":
				var v := clampf(float(S.get("fuelM", 0.0)) * (20.0 / 24.0), 0.0, 20.0) if (S != null and pwr) else 0.0
				needle(g, A(g, v), 0.82, 0.056, C_STENCIL)
			elif gid == "fuela":
				var v := clampf(float(S.get("fuelA", 0.0)) * (12.0 / 14.0), 0.0, 12.0) if (S != null and pwr) else 0.0
				needle(g, A(g, v), 0.82, 0.056, C_STENCIL)
			elif gid == "amm":
				var v := clampf(float(S.get("amps", 0.0)), -60.0, 60.0) if (S != null and (el or pwr)) else 0.0
				needle(g, A(g, v), 0.82, 0.056, C_STENCIL)

		# 3. Switch legends + Ignition Key ring legend
		for sw in front_switch_specs():
			switch_legend(sw.x, sw.y, sw.label, sw.on, sw.off, sw.col, 10.5, sw.guarded)

		var kp := P2(0.204, -0.114)
		var kr := 0.018 * PS
		draw_circle(kp, kr * 1.1, Color("060708"))
		draw_arc(kp, kr, 0, TAU, 28, C_AMBER, 2.0, true)
		txt("MAG", kp + Vector2(0, -kr - 10.0), 10.5, C_AMBER)
		txt("B", kp + Vector2(0, -kr + 7.0), 8.0, C_STENCIL)


class R22PedestalPanel extends R22PanelBase:
	func _init() -> void:
		super._init()
		PS = DEFAULT_PS
		size = Vector2(PED_W * PS, PED_H * PS)

	func _sim_obj():
		if heli != null and "sim" in heli:
			return heli.sim
		return null

	func compute_dirty_key(sim) -> String:
		if sim == null or sim.S == null:
			return "uninit"
		var S = sim.S
		var pwr: bool = bool(S.get("batt", false)) or bool(S.get("elec", false))
		var av: bool = pwr and bool(S.get("avion", false))
		if not av:
			return "off|%d|%d|%d|%d" % [
				1 if bool(S.get("mix", false)) else 0,
				int(round(float(S.get("carb", 0.0)) * 10.0)),
				1 if bool(S.get("fuelV", false)) else 0,
				1 if bool(S.get("rbrake", false)) else 0,
			]
		var e: Vector3 = Sim.euler_yxz(sim.q)
		var spd_i := int(round(sim.v.length() * 1.94384))
		var hdg_i := int(round(wrapf(rad_to_deg(-e.y), 0.0, 360.0) * 0.5))
		var alt_i := int(round(sim.p.y * 3.28084 * 0.1))
		return "on|%d|%d|%d|%d|%d|%d|%d" % [
			spd_i, hdg_i, alt_i,
			1 if bool(S.get("mix", false)) else 0,
			int(round(float(S.get("carb", 0.0)) * 10.0)),
			1 if bool(S.get("fuelV", false)) else 0,
			1 if bool(S.get("rbrake", false)) else 0,
		]

	func _draw() -> void:
		var sim = _sim_obj()
		var S = sim.S if sim != null else null
		var pwr := S != null and (bool(S.get("batt", false)) or bool(S.get("elec", false)))
		var av := pwr and bool(S.get("avion", false))

		panel_plate(C_PANEL, [
			[Rect2(P2(-0.108, 0.156), Vector2(0.216 * PS, 0.220 * PS)), "AVIONICS"],
			[Rect2(P2(-0.108, -0.072), Vector2(0.216 * PS, 0.092 * PS)), "ENGINE / ROTOR"],
		])

		# 1. Garmin GTR 225 COM (center y = 0.128, w = 0.172, h = 0.036)
		_draw_radio_box(0.0, 0.128, 0.166, 0.032, "GTR 225 COM", "118.100 ACT", "121.500 STBY", av, Color("142e1a"), C_GREEN)
		# 2. Garmin GTX 335 Transponder (center y = 0.076, w = 0.172, h = 0.030)
		var alt_fl := int(round((sim.p.y * 3.28084) / 100.0)) if sim != null else 0
		_draw_radio_box(0.0, 0.076, 0.166, 0.026, "GTX 335 XPDR", "ALT  1200", "FL %03d" % maxi(0, alt_fl), av, Color("0f1b2b"), C_CYAN)
		# 3. Garmin GMA 350H Audio (center y = 0.032, w = 0.172, h = 0.022)
		_draw_radio_box(0.0, 0.032, 0.166, 0.018, "GMA 350H", "COM1  ICS  SPKR", "", av, Color("141920"), C_STENCIL)

		# 4. Garmin GTN 650Xi GPS/NAV (center y = -0.028, w = 0.172, h = 0.056)
		var gc := P2(0.0, -0.028)
		var gw := 0.166 * PS
		var gh := 0.050 * PS
		var gr := Rect2(gc - Vector2(gw * 0.5, gh * 0.5), Vector2(gw, gh))
		draw_rect(gr.grow(2.0), Color("050608"))
		draw_rect(gr, Color("08141c") if av else C_WELL)
		draw_rect(gr, Color("2e3540"), false, 1.5)
		if av:
			var e: Vector3 = Sim.euler_yxz(sim.q) if sim != null else Vector3.ZERO
			var hdg: float = wrapf(rad_to_deg(-e.y), 0.0, 360.0) if sim != null else 0.0
			var gs: float = (sim.v as Vector3).length() * 1.94384 if sim != null else 0.0
			var mrect := Rect2(gr.position + Vector2(6, 6), Vector2(gr.size.x * 0.56, gr.size.y - 12))
			draw_rect(mrect, Color("0a2016"))
			draw_rect(mrect, Color("235a3e"), false, 1.0)
			var mc := mrect.get_center()
			draw_line(Vector2(mc.x, mrect.position.y + 4), Vector2(mc.x, mrect.end.y - 4), Color("ff44cc"), 2.0)
			draw_colored_polygon(PackedVector2Array([
				mc + Vector2(0, -6), mc + Vector2(-5, 5), mc + Vector2(5, 5),
			]), Color.WHITE)
			var rx := mrect.end.x + 8.0
			txt("GTN 650Xi", Vector2(rx + 42.0, gr.position.y + 11.0), 9.0, C_CYAN)
			txt("GS  %3d KT" % int(round(gs)), Vector2(rx + 42.0, gr.position.y + 26.0), 9.5, C_GREEN)
			txt("TRK %03d°" % int(round(hdg)), Vector2(rx + 42.0, gr.position.y + 41.0), 9.5, C_STENCIL)
			txt("WPT KTOA", Vector2(rx + 42.0, gr.position.y + 56.0), 9.0, C_AMBER)

		# 5. Lower control legends (MIXTURE, CARB HEAT, FUEL ON, R-BRAKE)
		for ctrl in pedestal_ctrl_specs():
			var p := P2(ctrl.x, ctrl.y + 0.022)
			draw_rect(Rect2(p - Vector2(36.0, 9.0), Vector2(72.0, 18.0)), Color("090b0d"))
			txt(ctrl.label, p, 9.5, C_AMBER if ctrl.id in ["carb", "rbrake"] else C_STENCIL)

	func _draw_radio_box(x: float, y: float, w_m: float, h_m: float, hdr: String, l1: String, l2: String, on: bool, bg_on: Color, col_on: Color) -> void:
		var c := P2(x, y)
		var r := Rect2(c - Vector2(w_m * PS * 0.5, h_m * PS * 0.5), Vector2(w_m * PS, h_m * PS))
		draw_rect(r.grow(2.0), Color("050608"))
		draw_rect(r, bg_on if on else C_WELL)
		draw_rect(r, Color("2e3540"), false, 1.4)
		if on:
			if hdr != "":
				txt(hdr, Vector2(r.position.x + r.size.x * 0.5, r.position.y + 8.0), 8.0, C_AMBER)
			if l2 != "":
				txt(l1, Vector2(r.position.x + r.size.x * 0.30, r.get_center().y + 5.0), 10.5, col_on)
				txt(l2, Vector2(r.position.x + r.size.x * 0.74, r.get_center().y + 5.0), 9.5, C_AMBER)
			else:
				txt(l1, Vector2(r.get_center().x, r.get_center().y + 5.0), 9.5, col_on)
