class_name CockpitPanels
## Real-life per-aircraft 2D instrument panel and civil avionics pedestal renderers for all 8 Blender GLB helicopters.
## Enhanced with beveled modular sub-plates, Dzus corner screws, switch escutcheons with ON/OFF engravings,
## richer tactical & Garmin PFD/MFD symbology, and recessed display frames.

# ==============================================================================
# 1. MAIN INSTRUMENT PANEL PAINTER (8 REAL-LIFE CONFIGURATIONS)
# ==============================================================================
class MainPanel extends Gauges:
	var gauges_def: Array = []   # round dial definitions matching 3D torus bezels in GlbHeli
	var sw_defs: Array = []      # [id, x_m, getter, label]

	func _draw() -> void:
		var h: GlbHeli = heli
		var F: Sim = h.sim
		var S: Dictionary = F.S
		var id: String = F.AIR
		var el: bool = S.elec
		var e := Sim.euler_yxz(F.q)
		var hdg := fposmod(-rad_to_deg(e.y), 360.0)
		var vb := F.q.inverse() * (F.v - F.wind)
		var ias_kt := maxf(0.0, -vb.z * 1.944)
		var ias_kmh := maxf(0.0, -vb.z * 3.6)
		var alt_ft := maxf(0.0, F.p.y * 3.281)
		var alt_m := maxf(0.0, F.p.y)
		var agl_ft := maxf(0.0, F.agl * 3.281)
		var agl_m := maxf(0.0, F.agl)
		var vs_fpm := F.v.y * 196.85
		var vs_ms := F.v.y
		var nr := clampf(F.Om / maxf(F.Om0, 0.1) * 100.0, 0.0, 120.0)
		var eng_pct := clampf(S.eng[0].ng if F.IS_TURBINE else (F.We / maxf(F.Om0, 0.1) * 100.0), 0.0, 115.0)
		var eng2_pct := clampf(S.eng[1].ng if (F.IS_TURBINE and F.N_ENG >= 2) else eng_pct, 0.0, 115.0)
		var trq := clampf(F.C.coll * 85.0 + (12.0 if nr > 50.0 else 0.0), 0.0, 115.0) if el else 0.0
		var egt := float(S.eng[0].egt) if F.IS_TURBINE else 380.0
		var fuel_pct := clampf((float(S.fuel) / 1800.0 * 100.0) if F.IS_TURBINE else (float(S.fuelM) / 30.0 * 100.0), 0.0, 100.0)

		match id:
			"r22":
				_draw_r22(F, S, el, e, hdg, ias_kt, alt_ft, vs_fpm, nr, eng_pct, fuel_pct)
			"r66":
				_draw_r66(F, S, el, e, hdg, ias_kt, alt_ft, agl_ft, vs_fpm, nr, eng_pct, trq, egt, fuel_pct)
			"bell407":
				_draw_bell407(F, S, el, e, hdg, ias_kt, alt_ft, agl_ft, vs_fpm, nr, eng_pct, trq, egt, fuel_pct)
			"h135":
				_draw_h135(F, S, el, e, hdg, ias_kt, alt_ft, agl_ft, vs_fpm, nr, eng_pct, eng2_pct, trq, egt, fuel_pct)
			"mi24":
				_draw_mi24(F, S, el, e, hdg, ias_kmh, alt_m, vs_ms, nr, eng_pct, eng2_pct, egt, fuel_pct)
			"mi35":
				_draw_mi35(F, S, el, e, hdg, ias_kmh, alt_m, agl_m, vs_ms, nr, eng_pct, eng2_pct, trq, egt, fuel_pct)
			"ah64":
				_draw_ah64(F, S, el, e, hdg, ias_kt, alt_ft, agl_ft, vs_fpm, nr, eng_pct, eng2_pct, trq, egt, fuel_pct)
			"ah1":
				_draw_ah1(F, S, el, e, hdg, ias_kt, alt_ft, agl_ft, vs_fpm, nr, eng_pct, eng2_pct, trq, egt, fuel_pct)

	# ------------------------------------------------------------------ helper: draw round dials & switch legends
	func _draw_dials_and_values(G: Dictionary, F: Sim, S: Dictionary, el: bool, e: Vector3, hdg: float, spd: float, alt: float, vs: float, nr: float, eng1: float, egt: float, fuel_pct: float, trq: float, metric: bool) -> void:
		for g in gauges_def:
			dial(g)
		if G.has("ai"):
			attitude_w(G.ai, e.x if el else 0.0, -e.z if el else 0.0, el)
		if G.has("dg"):
			compass(G.dg, hdg, el, 0.22)
		if G.has("asi"):
			needle(G.asi, A(G.asi, clampf(spd, 0.0, float(G.asi.o.max))))
		if G.has("alt"):
			needle(G.alt, A(G.alt, fmod(alt, 1000.0) / 100.0), 0.84, 0.04)
			needle(G.alt, A(G.alt, fmod(alt, 10000.0) / 1000.0), 0.52, 0.08)
		if G.has("vsi"):
			var vv := vs if metric else vs / 1000.0
			needle(G.vsi, A(G.vsi, clampf(vv, float(G.vsi.o.min), float(G.vsi.o.max))))
		if G.has("tach"):
			needle(G.tach, A(G.tach, clampf(eng1, 0.0, 110.0) if el else 0.0), 0.82, 0.05, Color.WHITE)
			needle(G.tach, A(G.tach, clampf(nr, 0.0, 110.0) if el else 0.0), 0.66, 0.07, Color("ffd166"))
		if G.has("nr"):
			needle(G.nr, A(G.nr, clampf(nr, 0.0, 110.0) if el else 0.0), 0.80, 0.06, Color("ffd166"))
		if G.has("trq"):
			needle(G.trq, A(G.trq, clampf(trq, 0.0, 110.0)))
		if G.has("eng"):
			needle(G.eng, A(G.eng, clampf(eng1, 0.0, 110.0)))
		if G.has("egt"):
			needle(G.egt, A(G.egt, clampf(egt, 100.0, 1000.0)))
		if G.has("map"):
			var amb := 29.92 * exp(-F.p.y / 8400.0)
			var mp := amb - (amb - amb * (0.25 + 0.68 * float(S.get("frac", 0.5)))) * clampf(eng1 / 50.0, 0.0, 1.0)
			needle(G.map, A(G.map, clampf(mp, 10.0, 30.0)))
		if G.has("oilp"):
			needle(G.oilp, A(G.oilp, float(S.get("oilP", 65.0)) if el else 0.0))
		if G.has("oilt"):
			needle(G.oilt, A(G.oilt, float(S.get("oilT", 175.0)) if el else 50.0))
		if G.has("cht"):
			needle(G.cht, A(G.cht, float(S.get("cht", 340.0)) if el else 200.0))
		if G.has("cat"):
			needle(G.cat, A(G.cat, float(S.get("carbT", 12.0)) if el else -30.0))
		if G.has("fuel"):
			needle(G.fuel, A(G.fuel, clampf(fuel_pct, 0.0, 100.0)))
		if G.has("hyd"):
			needle(G.hyd, A(G.hyd, float(S.get("hydP", 65.0)) if el else 0.0))
		if G.has("amm"):
			needle(G.amm, A(G.amm, clampf(float(S.get("amps", 12.0)), -60.0, 60.0) if el else 0.0))

	static func _sw_texts(cid: String) -> Array:
		match cid:
			"mfcL", "mfcR": return ["OPEN", "SHUT"]
			"clutch": return ["ENG", "DIS"]
			"mcondL", "mcondR": return ["AUTO", "STOP"]
			"msel": return ["ENG 2", "ENG 1"]
			"mapuS": return ["RUN", "OFF"]
			"mapuX": return ["STOP", ""]
			"mstart": return ["CRNK", "RDY"]
			"mabort": return ["ABRT", ""]
		return ["ON", "OFF"]

	func _draw_switches_bar(ph_m: float, col: Color = Color("eef2f6"), sw_y_override := 999.0) -> void:
		var sw_y := sw_y_override if sw_y_override < 900.0 else (-ph_m * 0.40)
		# Engraved horizontal divider line separating instruments from lower switch panel
		var div_y := P2(0.0, sw_y + 0.042).y
		draw_line(Vector2(16, div_y), Vector2(size.x - 16, div_y), Color(0, 0, 0, 0.55), 2.0)
		draw_line(Vector2(16, div_y + 2), Vector2(size.x - 16, div_y + 2), Color(1, 1, 1, 0.16), 1.0)
		var fsz := 10.0 if sw_defs.size() >= 11 else 11.5
		for sd in sw_defs:
			var cid: String = sd[0]
			var guarded := cid in ["clutch", "mfcL", "mfcR"]
			var tt := _sw_texts(cid)
			switch_legend(float(sd[1]), sw_y, str(sd[3]), tt[0], tt[1], col, fsz, guarded)

	func _draw_mfd_horizon(r: Rect2, e: Vector3, acc: Color, bg: Color, tactical: bool, ias_str: String, alt_str: String, vs_str: String, hdg: float, agl_str: String, title_str: String = "") -> void:
		draw_rect(r, bg)
		var hc := r.get_center()
		var hr := minf(r.size.x, r.size.y) * 0.34
		if tactical:
			draw_circle(hc, hr, Color(bg.r * 1.45, bg.g * 1.75, bg.b * 1.35))
			draw_arc(hc, hr, 0, TAU, 48, acc, 2.2, true)
			# Tactical compass tick marks around outer horizon ring
			for k in 12:
				var a := float(k) / 12.0 * TAU
				draw_line(hc + Vector2(cos(a), sin(a)) * hr * 0.90, hc + Vector2(cos(a), sin(a)) * hr, acc, 1.5)
			var roll := -e.z; var pit := e.x
			var up := Vector2(-sin(roll), -cos(roll))
			var rt := Vector2(up.y, -up.x)
			var hor := hc - up * (pit * hr * 1.8)
			draw_line(hor - rt * hr * 0.92, hor + rt * hr * 0.92, acc, 2.4)
			for p_deg in [-20, -10, 10, 20]:
				var po := hor - up * (deg_to_rad(p_deg) * hr * 1.8)
				var w_k := 0.34 if abs(p_deg) == 10 else 0.22
				if (po - hc).length() < hr * 0.85:
					draw_line(po - rt * hr * w_k, po + rt * hr * w_k, acc, 1.6)
			draw_line(hc - Vector2(hr * 0.34, 0), hc + Vector2(hr * 0.34, 0), Color("ffd166"), 3.2)
			draw_circle(hc, 4.2, Color("ffd166"))
		else:
			var roll := -e.z; var pit := e.x
			var g_ai := {x = (hc.x - size.x * 0.5) / PS, y = (size.y * 0.5 - hc.y) / PS, r = hr / PS}
			attitude_w(g_ai, pit, roll, true)
			# Airspeed & Altitude vertical tape frames with tick marks
			for side in [0, 1]:
				var tr := Rect2(r.position.x + 8, hc.y - 56, 64, 112) if side == 0 else Rect2(r.end.x - 76, hc.y - 56, 68, 112)
				draw_rect(tr, Color(0.03, 0.05, 0.08, 0.88))
				draw_rect(tr, Color("486886"), false, 1.5)
				for tk in 7:
					var ty := tr.position.y + 10 + tk * 15
					var tx0 := tr.end.x - 8 if side == 0 else tr.position.x
					draw_line(Vector2(tx0, ty), Vector2(tx0 + 8, ty), Color("7da0be"), 1.2)
		if title_str != "":
			txt(title_str, Vector2(r.position.x + 12, r.position.y + 15), 12, Color("9cb8ce"), HORIZONTAL_ALIGNMENT_LEFT)
		draw_rect(Rect2(hc.x - 54, r.position.y + 8, 108, 24), Color(0.03, 0.05, 0.07))
		draw_rect(Rect2(hc.x - 54, r.position.y + 8, 108, 24), acc, false, 1.6)
		txt("HDG %03d" % (roundi(hdg) % 360), Vector2(hc.x, r.position.y + 20), 15, Color("f0f6fa"))
		txt(ias_str, Vector2(r.position.x + 40, hc.y), 16, acc)
		txt(alt_str, Vector2(r.end.x - 42, hc.y - 10), 15, acc)
		txt(vs_str, Vector2(r.end.x - 42, hc.y + 14), 12, Color("b8d0e0"))
		txt(agl_str, Vector2(hc.x, r.end.y - 20), 14, acc)

	func _draw_eng_bars(r: Rect2, header: String, acc: Color, bg: Color, nr: float, trq: float, ng1: float, ng2: float, twin: bool, egt: float, fuel: float, low_rpm: bool) -> void:
		draw_rect(r, bg)
		txt(header, Vector2(r.get_center().x, r.position.y + 20), 14.5, acc)
		draw_line(Vector2(r.position.x + 10, r.position.y + 34), Vector2(r.end.x - 10, r.position.y + 34), Color(acc.r, acc.g, acc.b, 0.42), 1.5)
		var rows := [
			["NR", nr, 110.0, Color("ff4038") if low_rpm else acc, "%3d%%" % roundi(nr)],
			["TRQ", trq, 110.0, Color("ffd166"), "%3d%%" % roundi(trq)],
			["NG1", ng1, 105.0, acc, "%3d%%" % roundi(ng1)],
		]
		if twin:
			rows.append(["NG2", ng2, 105.0, acc, "%3d%%" % roundi(ng2)])
		rows.append(["EGT", egt, 1000.0, Color("ff9e44"), "%3dC" % roundi(egt)])
		rows.append(["FUEL", fuel, 100.0, Color("7cc8ff"), "%3d%%" % roundi(fuel)])
		var y0 := r.position.y + 52.0
		var dy := minf(34.0, (r.size.y - 72.0) / float(rows.size()))
		for i in rows.size():
			var row: Array = rows[i]
			var yy := y0 + i * dy
			txt(row[0], Vector2(r.position.x + 28, yy), 13, Color("d4e0e8"))
			var bx := r.position.x + 56.0
			var bw := maxf(30.0, r.size.x - 118.0)
			draw_rect(Rect2(bx, yy - 7, bw, 14), Color(0.07, 0.10, 0.13))
			draw_rect(Rect2(bx, yy - 7, bw, 14), Color(0.24, 0.30, 0.36), false, 1.0)
			draw_rect(Rect2(bx + 1, yy - 6, maxf(0.0, bw * clampf(float(row[1]) / float(row[2]), 0.0, 1.0) - 2.0), 12), row[3])
			txt(row[4], Vector2(bx + bw + 32, yy), 13, Color("f4f8fc"))

	# ------------------------------------------------------------------ 1. ROBINSON R22 BETA II
	func _draw_r22(F: Sim, S: Dictionary, el: bool, e: Vector3, hdg: float, ias_kt: float, alt_ft: float, vs_fpm: float, nr: float, eng_pct: float, fuel_pct: float) -> void:
		panel_plate(Color("262a31"), [
			[Rect2(P2(-0.255, 0.152), Vector2(0.415 * PS, 0.205 * PS)), "FLIGHT"],
			[Rect2(P2(0.158, 0.152), Vector2(0.105 * PS, 0.205 * PS)), "ENG"],
		])
		var G := {}; for g in gauges_def: G[g.id] = g
		_draw_dials_and_values(G, F, S, el, e, hdg, ias_kt, alt_ft, vs_fpm, nr, eng_pct, 0.0, fuel_pct, 0.0, false)
		var lamps := [
			["CLUTCH", "#ffb000", S.get("cm", false)], ["ALT", "#ff3030", not S.get("alt", true)],
			["OIL", "#ff3030", float(S.get("oilP", 65)) < 25], ["LOW FUEL", "#ff3030", fuel_pct < 12],
			["LOW RPM", "#ff3030", S.low], ["STARTER", "#ffb000", S.get("starter", false)],
			["GOV OFF", "#ffb000", not S.get("gov", true)], ["R-BRAKE", "#ffb000", S.rbrake],
		]
		var aw := 0.54 / float(lamps.size())
		for i in lamps.size():
			ann(-0.27 + i * aw, 0.175, aw * 0.92, 0.022, lamps[i][0], Color(lamps[i][1]), el and lamps[i][2], 9)
		_draw_switches_bar(0.37, Color("eef2f6"), -0.088)
		# Ignition key dial markings on far right of R22 switch bar (matching 3D ignition key barrel)
		var kp := P2(0.425 * 0.62, -0.088)
		draw_circle(kp, 25, Color(0.06, 0.07, 0.08, 0.55))
		draw_arc(kp, 25, 0, TAU, 28, Color("6c7480"), 1.4, true)
		var kl := ["OFF", "R", "L", "BOTH", "STRT"]
		for ki in 5:
			var ka := -PI / 2 + (ki - 2) * 0.5
			draw_line(kp + Vector2(cos(ka), sin(ka)) * 19, kp + Vector2(cos(ka), sin(ka)) * 25, Color("d8e0e8"), 1.6)
			txt(kl[ki], kp + Vector2(cos(ka), sin(ka)) * 34, 8.5, Color("eef2f6"))
		txt("IGN", kp + Vector2(0, 34), 9.5, Color("ffd166"))
		# Lower unobstructed engine & rotor control strip (Rotor Brake, Fuel Valve, Mixture, Carb Heat)
		var d2_y := P2(0.0, -0.118).y
		draw_line(Vector2(16, d2_y), Vector2(size.x - 16, d2_y), Color(0, 0, 0, 0.55), 2.0)
		draw_line(Vector2(16, d2_y + 2), Vector2(size.x - 16, d2_y + 2), Color(1, 1, 1, 0.14), 1.0)
		for ctrl_lbl in [
			[-0.21, "ROTOR BRAKE", "PULL = ON", Color("ff8866")],
			[-0.07, "FUEL VALVE",  "ON ↑  OFF →", Color("c4ccd4")],
			[ 0.07, "MIXTURE",     "IN = RICH", Color("ff7766")],
			[ 0.21, "CARB HEAT",   "PULL = HOT", Color("c4ccd4")],
		]:
			var cp := P2(float(ctrl_lbl[0]), -0.148)
			draw_rect(Rect2(cp - Vector2(72, 32), Vector2(144, 60)), Color(0.05, 0.06, 0.07, 0.42))
			draw_rect(Rect2(cp - Vector2(72, 32), Vector2(144, 60)), Color(0.50, 0.56, 0.62, 0.35), false, 1.2)
			txt(str(ctrl_lbl[1]), cp + Vector2(0, -23), 10.5, Color("eef2f6"))
			txt(str(ctrl_lbl[2]), cp + Vector2(0,  21), 9.0, ctrl_lbl[3])

	# ------------------------------------------------------------------ 2. ROBINSON R66 TURBINE
	func _draw_r66(F: Sim, S: Dictionary, el: bool, e: Vector3, hdg: float, ias_kt: float, alt_ft: float, agl_ft: float, vs_fpm: float, nr: float, eng_pct: float, trq: float, egt: float, fuel_pct: float) -> void:
		panel_plate(Color("232830"), [
			[Rect2(P2(0.015, 0.128), Vector2(0.285 * PS, 0.205 * PS)), "TURBINE RR300"],
		])
		var r_pfd := Rect2(size.x * 0.04, size.y * 0.16, size.x * 0.44, size.y * 0.56)
		draw_rect(r_pfd.grow(5), Color("333944"))
		if el:
			_draw_mfd_horizon(r_pfd, e, Color("62caff"), Color("0a1320"), false, "%3d KT" % roundi(ias_kt), "%4d FT" % roundi(alt_ft), "%+4d" % roundi(vs_fpm), hdg, "AGL %d FT" % roundi(agl_ft), "G500H PFD")
		else:
			draw_rect(r_pfd, Color("090b0d"))
		draw_rect(r_pfd, Color("566272"), false, 2.0)
		var G := {}; for g in gauges_def: G[g.id] = g
		_draw_dials_and_values(G, F, S, el, e, hdg, ias_kt, alt_ft, vs_fpm, nr, eng_pct, egt, fuel_pct, trq, false)
		var lamps := [
			["LOW RPM", "#ff3030", S.low], ["ENG FIRE", "#ff3030", false], ["GEN", "#ffb000", not (S.genL and S.eng[0].ng > 60)],
			["LOW FUEL", "#ff3030", fuel_pct < 12], ["HYD", "#ffb000", S.hydP < 30], ["R-BRAKE", "#ffb000", S.rbrake], ["SAS ON", "#33cc66", S.sas],
		]
		var aw := 0.58 / float(lamps.size())
		for i in lamps.size():
			ann(-0.29 + i * aw, 0.155, aw * 0.92, 0.022, lamps[i][0], Color(lamps[i][1]), el and lamps[i][2], 9)
		_draw_switches_bar(0.34)

	# ------------------------------------------------------------------ 3. BELL 407GXi (GARMIN G1000H NXi)
	func _draw_bell407(F: Sim, S: Dictionary, el: bool, e: Vector3, hdg: float, ias_kt: float, alt_ft: float, agl_ft: float, vs_fpm: float, nr: float, eng_pct: float, trq: float, egt: float, fuel_pct: float) -> void:
		panel_plate(Color("21262d"), [
			[Rect2(P2(-0.056, 0.125), Vector2(0.112 * PS, 0.200 * PS)), "STBY"],
		])
		var r_l := Rect2(size.x * 0.035, size.y * 0.14, size.x * 0.39, size.y * 0.56)
		var r_r := Rect2(size.x * 0.575, size.y * 0.14, size.x * 0.39, size.y * 0.56)
		for r in [r_l, r_r]:
			draw_rect(r.grow(5), Color("323842"))
			draw_rect(r, Color("090c10"))
			draw_rect(r, Color("566272"), false, 2.0)
		if el:
			_draw_mfd_horizon(r_l, e, Color("5ec8ff"), Color("091422"), false, "%3d KT" % roundi(ias_kt), "%4d FT" % roundi(alt_ft), "%+4d" % roundi(vs_fpm), hdg, "AGL %d FT" % roundi(agl_ft), "G1000H NXi PFD")
			_draw_eng_bars(r_r, "BELL 407GXi  ·  M250-C47E", Color("5ec8ff"), Color("08111b"), nr, trq, eng_pct, eng_pct, false, egt, fuel_pct, S.low)
			for r in [r_l, r_r]:
				draw_rect(Rect2(r.position.x + 2, r.end.y - 18, r.size.x - 4, 16), Color("101e2e"))
				var sk := ["INSET", "PFD", "OBS", "CDI", "DME", "XPDR", "IDENT", "TMR", "NRST", "ALRT"]
				for k in sk.size():
					txt(sk[k], Vector2(r.position.x + (k + 0.5) * (r.size.x / sk.size()), r.end.y - 10), 8, Color("b4d8f2"))
		var G := {}; for g in gauges_def: G[g.id] = g
		_draw_dials_and_values(G, F, S, el, e, hdg, ias_kt, alt_ft, vs_fpm, nr, eng_pct, egt, fuel_pct, trq, false)
		var lamps := [["MASTER WARN", "#ff3030", S.low], ["MASTER CAUT", "#ffb000", S.rbrake], ["FADEC AUTO", "#33cc66", el], ["HYD", "#ff3030", S.hydP < 30], ["SAS", "#33cc66", S.sas]]
		var aw := 0.66 / float(lamps.size())
		for i in lamps.size():
			ann(-0.33 + i * aw, 0.155, aw * 0.90, 0.024, lamps[i][0], Color(lamps[i][1]), el and lamps[i][2], 10)
		_draw_switches_bar(0.34)

	# ------------------------------------------------------------------ 4. AIRBUS H135 (3-SCREEN HELIONIX)
	func _draw_h135(F: Sim, S: Dictionary, el: bool, e: Vector3, hdg: float, ias_kt: float, alt_ft: float, agl_ft: float, vs_fpm: float, nr: float, eng1: float, eng2: float, trq: float, egt: float, fuel_pct: float) -> void:
		panel_plate(Color("22272f"))
		var w3 := size.x * 0.285
		var r1 := Rect2(size.x * 0.035, size.y * 0.15, w3, size.y * 0.55)
		var r2 := Rect2(size.x * 0.358, size.y * 0.15, w3, size.y * 0.55)
		var r3 := Rect2(size.x * 0.680, size.y * 0.15, w3, size.y * 0.55)
		for r in [r1, r2, r3]:
			draw_rect(r.grow(4), Color("343b46"))
			draw_rect(r, Color("090c10"))
			draw_rect(r, Color("566272"), false, 2.0)
		if el:
			_draw_mfd_horizon(r1, e, Color("5cd4ff"), Color("091420"), false, "%3d KT" % roundi(ias_kt), "%4d FT" % roundi(alt_ft), "%+4d" % roundi(vs_fpm), hdg, "AGL %d FT" % roundi(agl_ft), "FND 1 · PFD")
			_draw_eng_bars(r2, "HELIONIX · FLI / ARRIUS", Color("5cd4ff"), Color("08111a"), nr, trq, eng1, eng2, true, egt, fuel_pct, S.low)
			draw_rect(r3, Color("08121b"))
			txt("FND 2 · NAV / AFCS", Vector2(r3.get_center().x, r3.position.y + 18), 13, Color("5cd4ff"))
			var hc3 := r3.get_center() + Vector2(0, 8)
			var hr3 := minf(r3.size.x, r3.size.y) * 0.31
			var g_hsi := {x = (hc3.x - size.x * 0.5) / PS, y = (size.y * 0.5 - hc3.y) / PS, r = hr3 / PS}
			compass(g_hsi, hdg, true, 0.25)
			txt("AFCS: " + ("ATT/HDG" if S.sas else "STBY"), Vector2(hc3.x, r3.end.y - 18), 13, Color("44ee88") if S.sas else Color("ffb84d"))
		var lamps := [["WARNING", "#ff3030", S.low], ["CAUTION", "#ffb000", S.rbrake], ["4-AXIS AFCS", "#33cc66", S.sas], ["ENG 1/2 FADEC", "#33cc66", el], ["HYD 1/2", "#ff3030", S.hydP < 30]]
		var aw := 0.70 / float(lamps.size())
		for i in lamps.size():
			ann(-0.35 + i * aw, 0.152, aw * 0.90, 0.022, lamps[i][0], Color(lamps[i][1]), el and lamps[i][2], 10)
		_draw_switches_bar(0.33)

	# ------------------------------------------------------------------ 5. MIL MI-24V HIND (SOVIET TURQUOISE ANALOG)
	func _draw_mi24(F: Sim, S: Dictionary, el: bool, e: Vector3, hdg: float, ias_kmh: float, alt_m: float, vs_ms: float, nr: float, eng1: float, _eng2: float, egt: float, fuel_pct: float) -> void:
		panel_plate(Color("366a6f"), [
			[Rect2(P2(-0.292, 0.138), Vector2(0.372 * PS, 0.230 * PS)), "ПИЛОТАЖНЫЕ · FLIGHT"],
			[Rect2(P2(0.088, 0.138), Vector2(0.205 * PS, 0.230 * PS)), "ДВИГАТЕЛИ · ENG"],
		])
		var G := {}; for g in gauges_def: G[g.id] = g
		_draw_dials_and_values(G, F, S, el, e, hdg, ias_kmh, alt_m, vs_ms, nr, eng1, egt, fuel_pct, 0.0, true)
		var lamps := [
			["ОПАСН ОБОР", "#ff3030", S.low], ["ТОРМ НВ", "#ffb000", S.rbrake],
			["АВТОПИЛОТ", "#33dd66", S.sas], ["ГИДРО ОСН", "#ff3030", S.hydP < 30],
			["ШАССИ УБР", "#44ccff", heli.gear_state > 0.5], ["ПОЖАР", "#ff3030", false],
		]
		var aw := 0.58 / float(lamps.size())
		for i in lamps.size():
			ann(-0.29 + i * aw, 0.162, aw * 0.92, 0.024, lamps[i][0], Color(lamps[i][1]), el and lamps[i][2], 9)
		_draw_switches_bar(0.36, Color("f0f6f6"))

	# ------------------------------------------------------------------ 6. MIL MI-35M (NVG DUAL MFI-10-6M + STANDBY DIALS)
	func _draw_mi35(F: Sim, S: Dictionary, el: bool, e: Vector3, hdg: float, ias_kmh: float, alt_m: float, agl_m: float, vs_ms: float, nr: float, eng1: float, eng2: float, trq: float, egt: float, fuel_pct: float) -> void:
		panel_plate(Color("1f242c"), [
			[Rect2(P2(-0.046, 0.135), Vector2(0.092 * PS, 0.230 * PS)), "РЕЗЕРВ"],
		])
		var r_l := Rect2(size.x * 0.035, size.y * 0.14, size.x * 0.36, size.y * 0.56)
		var r_r := Rect2(size.x * 0.605, size.y * 0.14, size.x * 0.36, size.y * 0.56)
		for r in [r_l, r_r]:
			draw_rect(r.grow(5), Color("2f3640"))
			draw_rect(r, Color("070c0a"))
			draw_rect(r, Color("4c6058"), false, 2.0)
		if el:
			_draw_mfd_horizon(r_l, e, Color("48f09c"), Color("07140f"), true, "%3d KMH" % roundi(ias_kmh), "%4d M" % roundi(alt_m), "%+.1f" % vs_ms, hdg, "AGL %d M" % roundi(agl_m), "MFI-10-6M · ПНК")
			_draw_eng_bars(r_r, "Ми-35М · ВК-2500 / ГОЭС", Color("48f09c"), Color("07140f"), nr, trq, eng1, eng2, true, egt, fuel_pct, S.low)
		var G := {}; for g in gauges_def: G[g.id] = g
		_draw_dials_and_values(G, F, S, el, e, hdg, ias_kmh, alt_m, vs_ms, nr, eng1, egt, fuel_pct, trq, true)
		var lamps := [["LOW RPM", "#ff3030", S.low], ["R-BRAKE", "#ffb000", S.rbrake], ["SAU-V24", "#33dd77", S.sas], ["HYD", "#ff3030", S.hydP < 30], ["GOES-324", "#48f09c", el]]
		var aw := 0.60 / float(lamps.size())
		for i in lamps.size():
			ann(-0.30 + i * aw, 0.162, aw * 0.90, 0.024, lamps[i][0], Color(lamps[i][1]), el and lamps[i][2], 9)
		_draw_switches_bar(0.36, Color("d4ece0"))

	# ------------------------------------------------------------------ 7. BOEING AH-64D APACHE (DUAL 6x6 MPDs + EUFD + STANDBY)
	func _draw_ah64(F: Sim, S: Dictionary, el: bool, e: Vector3, hdg: float, ias_kt: float, alt_ft: float, agl_ft: float, vs_fpm: float, nr: float, eng1: float, eng2: float, trq: float, egt: float, fuel_pct: float) -> void:
		panel_plate(Color("1e2228"), [
			[Rect2(P2(-0.046, 0.118), Vector2(0.092 * PS, 0.220 * PS)), "STBY"],
		])
		var r_eufd := Rect2(size.x * 0.24, size.y * 0.03, size.x * 0.52, size.y * 0.13)
		draw_rect(r_eufd.grow(3), Color("30363e"))
		draw_rect(r_eufd, Color("061409") if el else Color("090b0c"))
		draw_rect(r_eufd, Color("486850"), false, 1.5)
		if el:
			var warn_txt := "LOW ROTOR RPM" if S.low else ("ROTOR BRAKE ON" if S.rbrake else "ENG 1/2 NORM  ·  HYD PRI/UTIL OK")
			txt(warn_txt, Vector2(r_eufd.position.x + 12, r_eufd.position.y + 18), 12, Color("ff5040") if S.low else Color("54ff84"), HORIZONTAL_ALIGNMENT_LEFT)
			txt("VHF 122.85   UHF 243.00   XPDR 1200   FUEL %3d%%" % roundi(fuel_pct), Vector2(r_eufd.position.x + 12, r_eufd.position.y + 40), 11, Color("54ff84"), HORIZONTAL_ALIGNMENT_LEFT)
		var r_l := Rect2(size.x * 0.04, size.y * 0.20, size.x * 0.35, size.y * 0.51)
		var r_r := Rect2(size.x * 0.61, size.y * 0.20, size.x * 0.35, size.y * 0.51)
		for r in [r_l, r_r]:
			draw_rect(r.grow(6), Color("2f353d"))
			draw_rect(r, Color("061209") if el else Color("080a0b"))
			draw_rect(r, Color("4c6054"), false, 2.0)
		if el:
			_draw_mfd_horizon(r_l, e, Color("4eff82"), Color("06140a"), true, "%3d KT" % roundi(ias_kt), "%4d FT" % roundi(alt_ft), "%+4d" % roundi(vs_fpm), hdg, "RDR %d FT" % roundi(agl_ft), "FLT")
			_draw_eng_bars(r_r, "ENG / TSD · T700-701C", Color("4eff82"), Color("06140a"), nr, trq, eng1, eng2, true, egt, fuel_pct, S.low)
			var osb_l := ["FLT", "FUEL", "PERF", "UTIL", "WCA", "ASE"]
			var osb_r := ["ENG", "TSD", "WPN", "FCR", "COM", "DMS"]
			for k in 6:
				var xx_l := r_l.position.x + (k + 0.5) * (r_l.size.x / 6.0)
				var xx_r := r_r.position.x + (k + 0.5) * (r_r.size.x / 6.0)
				txt(osb_l[k], Vector2(xx_l, r_l.end.y - 8), 8.5, Color("5eff90"))
				txt(osb_r[k], Vector2(xx_r, r_r.end.y - 8), 8.5, Color("5eff90"))
		var G := {}; for g in gauges_def: G[g.id] = g
		_draw_dials_and_values(G, F, S, el, e, hdg, ias_kt, alt_ft, vs_fpm, nr, eng1, egt, fuel_pct, trq, false)
		_draw_switches_bar(0.38, Color("ccf0d8"))

	# ------------------------------------------------------------------ 8. BELL AH-1W SUPERCOBRA (USMC ANALOG + NTS FLIR)
	func _draw_ah1(F: Sim, S: Dictionary, el: bool, e: Vector3, hdg: float, ias_kt: float, alt_ft: float, agl_ft: float, vs_fpm: float, nr: float, eng1: float, eng2: float, trq: float, egt: float, fuel_pct: float) -> void:
		panel_plate(Color("22262d"), [
			[Rect2(P2(-0.255, 0.135), Vector2(0.335 * PS, 0.220 * PS)), "FLIGHT"],
			[Rect2(P2(0.085, 0.135), Vector2(0.172 * PS, 0.118 * PS)), "T700"],
		])
		var G := {}; for g in gauges_def: G[g.id] = g
		_draw_dials_and_values(G, F, S, el, e, hdg, ias_kt, alt_ft, vs_fpm, nr, eng1, egt, fuel_pct, trq, false)
		var r_nts := Rect2(size.x * 0.725, size.y * 0.45, size.x * 0.23, size.y * 0.26)
		draw_rect(r_nts.grow(4), Color("323842"))
		draw_rect(r_nts, Color("07160c") if el else Color("0a0c0e"))
		draw_rect(r_nts, Color("4e6456"), false, 1.5)
		if el:
			txt("NTS / WPN", Vector2(r_nts.get_center().x, r_nts.position.y + 13), 10, Color("54ff84"))
			var cc := r_nts.get_center() + Vector2(0, 4)
			draw_line(cc - Vector2(20, 0), cc + Vector2(20, 0), Color("54ff84"), 1.5)
			draw_line(cc - Vector2(0, 15), cc + Vector2(0, 15), Color("54ff84"), 1.5)
			draw_rect(Rect2(cc - Vector2(9, 7), Vector2(18, 14)), Color("54ff84"), false, 1.2)
			txt("20MM  HYD  HF", Vector2(r_nts.get_center().x, r_nts.end.y - 9), 9, Color("54ff84"))
		var lamps := [["MASTER CAUT", "#ffb000", S.rbrake], ["LOW RPM", "#ff3030", S.low], ["ENG 1/2", "#33dd77", el], ["HYD", "#ff3030", S.hydP < 30], ["SCAS", "#33dd77", S.sas]]
		var aw := 0.50 / float(lamps.size())
		for i in lamps.size():
			ann(-0.25 + i * aw, 0.160, aw * 0.90, 0.022, lamps[i][0], Color(lamps[i][1]), el and lamps[i][2], 9)
		_draw_switches_bar(0.36, Color("dce6ee"))


# ==============================================================================
# 2. CIVIL LOWER AVIONICS PEDESTAL PAINTER (COM/NAV, XPDR, AUDIO, GPS/GTC/APMS)
# ==============================================================================
class CivilPedestal extends Gauges:
	var variant: String = "r22"   # "r22", "r66", "bell407", "h135"

	func _draw() -> void:
		var h: GlbHeli = heli
		var S: Dictionary = h.sim.S
		var on: bool = (S.avion and S.elec) if variant == "r22" else S.elec
		panel_plate(Color("1e2229"))
		var sx := size.x / 400.0
		var sy := size.y / 520.0
		var unit := func(y: float, hh: float, t: String, tx: String, col: Color, pad_l := 26.0):
			draw_rect(Rect2(Vector2(14 * sx, y * sy), Vector2(372 * sx, hh * sy)), Color("0a0d11"))
			draw_rect(Rect2(Vector2(14 * sx, y * sy), Vector2(372 * sx, hh * sy)), Color("4a5462"), false, 1.5)
			txt(t, Vector2(22 * sx, (y + 13) * sy), 11, Color("a2b0be"), HORIZONTAL_ALIGNMENT_LEFT)
			if on:
				txt(tx, Vector2(pad_l * sx, (y + hh * 0.56) * sy), 18, col, HORIZONTAL_ALIGNMENT_LEFT)

		if variant == "h135":
			unit.call(14, 78, "APMS  4-AXIS AUTOPILOT", "HDG   ALT   VS   HOV", Color("5cd4ff"))
			unit.call(102, 68, "COM 1 / NAV 1", "122.850  ⇄  118.400", Color("ffb84d"))
			unit.call(180, 58, "TRANSPONDER / ADS-B", "1200   ALT   GPS", Color("48f09c"))
			unit.call(248, 92, "FADEC  ENG 1  /  ENG 2", "OFF  ·  IDLE  ·  FLIGHT", Color("eef4f8"))
			unit.call(350, 62, "AUDIO / INTERCOM", "VHF1  VHF2  PA  HEMS", Color("b4d0e6"))
		elif variant == "bell407":
			unit.call(14, 110, "GARMIN GTC 570H TOUCH", "NAV · COM · MAP · SYS", Color("5ec8ff"))
			unit.call(134, 66, "GMA 350H AUDIO", "COM1  COM2  ICS  MKR", Color("eef4f8"))
			unit.call(210, 64, "GTX 345R XPDR", "1200   ALT   ADS-B", Color("48f09c"))
			unit.call(284, 72, "FADEC / FUEL VALVE", "RUN  ·  MANUAL  ·  OFF", Color("ffb84d"))
			unit.call(366, 62, "ECS / DEFOG / LTS", "NORM   PANEL   NVG", Color("b4d0e6"))
		elif variant == "r66":
			unit.call(14, 72, "COM / NAV  GTR 225", "122.850 ⇄ 121.500", Color("ffb84d"), 56.0)
			unit.call(96, 60, "XPDR  GTX 335", "1200   ALT", Color("48f09c"))
			unit.call(166, 52, "AUDIO  GMA 350", "COM  ICS  AUX", Color("d0dce8"))
			unit.call(228, 112, "GPS  GTN 650Xi", "DTK 000°  GS 0 KT", Color("5ec8ff"), 56.0)
			unit.call(354, 76, "RR300 TURBINE · ECS", "FUEL  ·  CABIN HEAT  ·  BLEED", Color("b4d0e6"))
		else:
			unit.call(14, 72, "COM / NAV  GTR 225", "122.850 ⇄ 121.500", Color("ffb84d"), 56.0)
			unit.call(96, 60, "XPDR  GTX 335", "1200   ALT", Color("48f09c"))
			unit.call(166, 52, "AUDIO  GMA 350", "COM  ICS  AUX", Color("d0dce8"))
			unit.call(228, 112, "GPS  GTN 650Xi", "DTK 000°  GS 0 KT", Color("5ec8ff"), 56.0)
			unit.call(354, 76, "R22 BETA II · LYCOMING O-360", "CARB  ·  CLUTCH  ·  GOV", Color("b4d0e6"))


# ==============================================================================
# 3. SECONDARY INTERACTIVE SWITCHBOARD PAINTER (H135 OVERHEAD & MILITARY CONSOLES)
# ==============================================================================
class SubSwitchPanel extends Gauges:
	var bg_col: Color = Color("22272f")
	var text_col: Color = Color("eef2f6")
	var title: String = "ELECTRICAL · LIGHTS"
	var sw_defs: Array = []   # [cid, x_m, y_m, getter, label]

	func _draw() -> void:
		panel_plate(bg_col)
		if title != "":
			draw_rect(Rect2(10, 6, size.x - 20, 20), bg_col.darkened(0.28))
			txt(title, Vector2(size.x * 0.5, 16), 11.5, Color("ffd166"))
		for sd in sw_defs:
			var cid: String = sd[0]
			var guarded := cid in ["clutch", "mfcL", "mfcR"]
			var tt := MainPanel._sw_texts(cid)
			switch_legend(float(sd[1]), float(sd[2]), str(sd[4]), tt[0], tt[1], text_col, 10.5, guarded)
