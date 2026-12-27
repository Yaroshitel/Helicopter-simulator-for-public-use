class_name R44Panels
## 2D SubViewport panel drawers & 16-dial layout for the Robinson R44 Raven II (PS = 1400.0).
## Matches ui.gd:_gauge_guide() ('galt' -> 'alt') and robinson_panel.gdshader linear masks.

const DEFAULT_PS := 1400.0
const FRONT_W := 0.80
const FRONT_H := 0.42
const PED_W := 0.30
const PED_H := 0.40

const SWX := [
	["clutch", -0.345],
	["batt",   -0.250],
	["alt",    -0.190],
	["avion",  -0.130],
	["gov",    -0.070],
	["strobe", -0.010],
	["nav",     0.050],
	["ldg",     0.110],
	["dome",    0.170],
]


static func front_gauges() -> Array:
	var fu := func(v: float) -> String: return ("½" if v < 1.0 else "F") if v else "E"
	return [
		{id = "tach", x = -0.30, y = 0.085, r = 0.046, o = {min = 0, max = 110, a0 = 0.75 * PI, a1 = 2.25 * PI, maj = 10, mn = 2, lab = [0, 20, 40, 60, 80, 100], arcs = [[90, 108, "#2bb24c", 0.76], [101, 102, "#2bb24c", 0.90], [108, 110, "#dd2222", 0.86], [0, 90, "#cc3333", 0.76]], t = "RPM %", t2 = "ENG  ROTOR"}},
		{id = "asi",  x = -0.19, y = 0.085, r = 0.046, o = {min = 0, max = 150, a0 = -0.5 * PI + 0.25, a1 = 1.5 * PI - 0.25, maj = 10, mn = 5, lab = [0, 20, 40, 60, 80, 100, 120, 140], arcs = [[129, 131, "#dd2222", 0.86]], t = "KNOTS", t2 = "AIRSPEED"}},
		{id = "ai",   x = -0.08, y = 0.085, r = 0.046},
		{id = "galt", x =  0.03, y = 0.085, r = 0.046, o = {min = 0, max = 10, a0 = -0.5 * PI, a1 = 1.5 * PI, maj = 1, mn = 0.2, lab = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9], t = "ALT", t2 = "100 FT"}},
		{id = "map",  x = -0.30, y = -0.03, r = 0.046, o = {min = 10, max = 30, a0 = 0.75 * PI, a1 = 2.25 * PI, maj = 5, mn = 1, lab = [10, 15, 20, 25, 30], arcs = [[15, 25.6, "#2bb24c"], [25.6, 26.2, "#dd2222"]], t = "MAN PRESS", t2 = "IN HG"}},
		{id = "vsi",  x = -0.19, y = -0.03, r = 0.046, o = {min = -2, max = 2, a0 = 0.1 * PI, a1 = 1.9 * PI, maj = 0.5, mn = 0.1, lab = [-2, -1, 0, 1, 2], fmt = func(v): return str(absi(int(v))), t = "VERT SPEED", t2 = "×1000 FPM"}},
		{id = "dg",   x = -0.08, y = -0.03, r = 0.046},
		{id = "clk",  x =  0.03, y = -0.03, r = 0.046},
		{id = "oilt", x = 0.145, y = 0.095, r = 0.027, o = {min = 50, max = 250, a0 = 0.75 * PI, a1 = 2.25 * PI, maj = 50, mn = 25, lab = [50, 150, 250], arcs = [[75, 245, "#2bb24c"], [245, 250, "#dd2222"]], t = "OIL °F"}},
		{id = "oilp", x = 0.215, y = 0.095, r = 0.027, o = {min = 0, max = 100, a0 = 0.75 * PI, a1 = 2.25 * PI, maj = 25, mn = 5, lab = [0, 50, 100], arcs = [[0, 25, "#dd2222"], [25, 95, "#2bb24c"], [95, 100, "#dd2222"]], t = "OIL PSI"}},
		{id = "cht",  x = 0.285, y = 0.095, r = 0.027, o = {min = 200, max = 500, a0 = 0.75 * PI, a1 = 2.25 * PI, maj = 100, mn = 50, lab = [200, 300, 400, 500], arcs = [[200, 495, "#2bb24c"], [495, 500, "#dd2222"]], t = "CHT °F"}},
		{id = "cat",  x = 0.355, y = 0.095, r = 0.027, o = {min = -30, max = 30, a0 = 0.75 * PI, a1 = 2.25 * PI, maj = 10, mn = 5, lab = [-30, 0, 30], arcs = [[-15, 5, "#e0b000"]], t = "CARB °C"}},
		{id = "fuelm", x = 0.145, y = 0.025, r = 0.027, o = {min = 0, max = 1, a0 = 0.75 * PI, a1 = 2.25 * PI, maj = 0.5, mn = 0.25, lab = [0, 0.5, 1], fmt = fu, arcs = [[0, 0.1, "#dd2222"]], t = "MAIN"}},
		{id = "fuela", x = 0.215, y = 0.025, r = 0.027, o = {min = 0, max = 1, a0 = 0.75 * PI, a1 = 2.25 * PI, maj = 0.5, mn = 0.25, lab = [0, 0.5, 1], fmt = fu, t = "AUX"}},
		{id = "amm",  x = 0.285, y = 0.025, r = 0.027, o = {min = -60, max = 60, a0 = 0.75 * PI, a1 = 2.25 * PI, maj = 30, mn = 10, lab = [-60, 0, 60], t = "AMPS"}},
		{id = "hobbs", x = 0.355, y = 0.025, r = 0.027},
	]


class R44FrontPanel extends Gauges:
	var sim_ref: Sim = null
	var gauges_def: Array = []

	func _init(s: Sim = null, ps: float = DEFAULT_PS, gauges_in: Array = []) -> void:
		super()
		sim_ref = s
		PS = ps
		gauges_def = gauges_in

	func _draw() -> void:
		panel_plate(Color("20242a"), [
			[Rect2(P2(-0.365, 0.150), Vector2(0.455 * PS, 0.238 * PS)), "FLIGHT INSTRUMENTS"],
			[Rect2(P2( 0.102, 0.150), Vector2(0.292 * PS, 0.175 * PS)), "ENGINE · FUEL"],
			[Rect2(P2(-0.388, -0.095), Vector2(0.776 * PS, 0.105 * PS)), "ELECTRICAL · LIGHTS · IGNITION"],
		])
		if sim_ref == null:
			return
		var F: Sim = sim_ref
		var S: Dictionary = F.S
		var el: bool = bool(S.get("elec", false))

		var G := {}
		for g in gauges_def:
			G[str(g.id)] = g
			dial(g)
			if str(g.id) == "galt":
				var c := P2(float(g.x), float(g.y))
				var Rr: float = float(g.r) * PS
				var kr := Rect2(c + Vector2(Rr * 0.28, -Rr * 0.12), Vector2(Rr * 0.46, Rr * 0.24))
				draw_rect(kr, Color("07080a"))
				draw_rect(kr, Color("707882"), false, 1.5)
				txt("29.92", kr.get_center(), Rr * 0.125, Color("f0f2e8"))

		var sw_lab := {avion = "AVION", ldg = "LDG", nav = "NAV", dome = "DOME", strobe = "STRB"}
		for sw in R44Panels.SWX:
			var id: String = str(sw[0])
			var is_cl := (id == "clutch")
			switch_legend(float(sw[1]), -0.145, sw_lab.get(id, id.to_upper()), "ENG" if is_cl else "ON", "DIS" if is_cl else "OFF", Color("eef2f6"), 13.0, is_cl)

		var k := P2(0.27, -0.14)
		draw_circle(k, 38, Color(0.06, 0.07, 0.08, 0.55))
		draw_arc(k, 38, 0, TAU, 32, Color("6c7480"), 1.5, true)
		var kl := ["OFF", "R", "L", "BOTH", "START"]
		for i in 5:
			var a := -PI / 2.0 + float(i - 2) * 0.5
			draw_line(k + Vector2(cos(a), sin(a)) * 28.0, k + Vector2(cos(a), sin(a)) * 37.0, Color("d8e0e8"), 2.0)
			txt(kl[i], k + Vector2(cos(a), sin(a)) * 50.0, 12, Color("eef2f6"))
		txt("IGNITION", k + Vector2(0, 50), 12, Color("ffd166"))

		var e := Sim.euler_yxz(F.q)
		var hdg := fposmod(-rad_to_deg(e.y), 360.0)
		var vb := F.q.inverse() * (F.v - F.wind)
		var ias := maxf(0.0, -vb.z * 1.944)
		var re := clampf(F.We / maxf(1e-3, F.Om0), 0.0, 1.0)
		var amb := 29.92 * exp(-maxf(0.0, F.p.y) / 8400.0)
		var map_val := float(S.get("map", amb - (amb - amb * (0.25 + 0.68 * float(S.get("frac", 0.0)))) * clampf(re * 2.0, 0.0, 1.0)))

		needle(G.tach, A(G.tach, clampf(F.We / maxf(1e-3, F.Om0) * 100.0, 0.0, 110.0) if el else 0.0))
		needle(G.tach, A(G.tach, clampf(F.Om / maxf(1e-3, F.Om0) * 100.0, 0.0, 110.0) if el else 0.0), 0.66, 0.07, Color("ffd166"))
		needle(G.asi, A(G.asi, 0.0 if ias < 15.0 else minf(150.0, ias)))
		var alt_ft := maxf(0.0, F.p.y) * 3.281
		needle(G.galt, A(G.galt, fmod(alt_ft, 1000.0) / 100.0), 0.84, 0.04)
		needle(G.galt, A(G.galt, fmod(alt_ft, 10000.0) / 1000.0), 0.52, 0.08)
		needle(G.vsi, A(G.vsi, clampf(float(S.get("vsi", F.v.y * 0.19685)), -2.0, 2.0)))
		needle(G.map, A(G.map, clampf(map_val, 10.0, 30.0)))
		needle(G.oilt, A(G.oilt, clampf(float(S.get("oilT", 59.0)), 50.0, 250.0) if el else 50.0))
		needle(G.oilp, A(G.oilp, float(S.get("oilP", 0.0)) if el else 0.0))
		needle(G.cht, A(G.cht, clampf(float(S.get("cht", 59.0)), 200.0, 500.0) if el else 200.0))
		needle(G.cat, A(G.cat, clampf(float(S.get("carbT", 15.0)), -30.0, 30.0) if el else -30.0))
		needle(G.fuelm, A(G.fuelm, float(S.get("fuelM", 0.0)) / 30.0 if el else 0.0))
		needle(G.fuela, A(G.fuela, float(S.get("fuelA", 0.0)) / 17.0 if el else 0.0))
		needle(G.amm, A(G.amm, clampf(float(S.get("amps", 0.0)), -60.0, 60.0) if el else 0.0))
		attitude_w(G.ai, e.x if el else 0.0, -e.z if el else 0.0, el)
		compass(G.dg, hdg, el)

		var tm := Time.get_time_dict_from_system()
		var bus_v := 14.1 if float(S.get("amps", 0.0)) > 0.0 else 12.4 * minf(1.0, float(S.get("batQ", 1.0)) + 0.6)
		digital(G.clk, ["OAT 15°C", "%02d:%02d" % [tm.hour, tm.minute], "%.1f V" % bus_v], el)
		digital(G.hobbs, ["%.1f" % float(S.get("hobbs", 1234.5))], el)

		var ANN := [
			["CLUTCH", "#ffb000", bool(S.get("cm", false))],
			["ALT", "#ff3030", not (bool(S.get("alt", false)) and bool(S.get("running", false)) and F.We / maxf(1e-3, F.Om0) > 0.5)],
			["OIL", "#ff3030", float(S.get("oilP", 0.0)) < 25.0],
			["LOW FUEL", "#ff3030", float(S.get("fuelM", 24.0)) < 3.0],
			["LOW RPM", "#ff3030", bool(S.get("low", false))],
			["STARTER ON", "#ffb000", bool(S.get("starter", false))],
			["GOV OFF", "#ffb000", not bool(S.get("gov", false))],
			["ROTOR BRAKE", "#ffb000", bool(S.get("rbrake", false))],
			["MR CHIP", "#ff3030", false],
			["TR CHIP", "#ff3030", false],
		]
		for i in ANN.size():
			ann(-0.381 + float(i) * 0.0766, 0.194, 0.07, 0.028, str(ANN[i][0]), Color(str(ANN[i][1])), el and bool(ANN[i][2]))


class R44PedestalPanel extends Gauges:
	var sim_ref: Sim = null

	func _init(s: Sim = null, ps: float = DEFAULT_PS) -> void:
		super()
		sim_ref = s
		PS = ps

	func _draw() -> void:
		panel_plate(Color("1e2127"))
		if sim_ref == null:
			return
		var S: Dictionary = sim_ref.S
		var on: bool = bool(S.get("avion", false)) and bool(S.get("elec", false))
		var sx := size.x / 420.0
		var sy := size.y / 560.0

		var unit := func(y: float, hh: float, t: String, tx: String, col := Color("ffb347")):
			draw_rect(Rect2(Vector2(14 * sx, y * sy), Vector2(392 * sx, hh * sy)), Color("050709"))
			draw_rect(Rect2(Vector2(14 * sx, y * sy), Vector2(392 * sx, hh * sy)), Color("3c434d"), false, 1.5)
			txt(t, Vector2(24 * sx, (y + 13) * sy), 12, Color("a8b2be") if on else Color("383e46"), HORIZONTAL_ALIGNMENT_LEFT)
			if on and tx != "":
				txt(tx, Vector2(68 * sx, (y + hh * 0.56) * sy), 24, col, HORIZONTAL_ALIGNMENT_LEFT)

		unit.call(14,  70,  "COM/NAV  GTR 225", "122.850 ⇄ 121.500", Color("ffb84d"))
		unit.call(94,  60,  "XPDR  GTX 335",    "1200   ALT   ADS-B", Color("48f09c"))
		unit.call(164, 46,  "AUDIO  GMA 350H",  "COM1  ICS  PA  MKR", Color("b8d0e4"))
		unit.call(220, 120, "GPS  GTN 650Xi",   "", Color("5ec8ff"))
		if on:
			draw_rect(Rect2(Vector2(54 * sx, 240 * sy), Vector2(288 * sx, 84 * sy)), Color("0c2616"))
			draw_rect(Rect2(Vector2(54 * sx, 240 * sy), Vector2(288 * sx, 84 * sy)), Color("2e6842"), false, 1.5)
			txt("DTK 000°  GS 0 KT  TRK ---", Vector2(72 * sx, 266 * sy), 13, Color("52ff9a"), HORIZONTAL_ALIGNMENT_LEFT)
			txt("VALLEY HELIPAD  ·  WPT 01", Vector2(72 * sx, 298 * sy), 12, Color("a0e8c0"), HORIZONTAL_ALIGNMENT_LEFT)

		for l in [["MIXTURE", 98, 386], ["CARB HEAT", 322, 386], ["FUEL VALVE", 98, 476], ["ROTOR BRAKE", 322, 476]]:
			txt(str(l[0]), Vector2(float(l[1]) * sx, float(l[2]) * sy), 14, Color("eef2f6"))
		txt("PULL = CUT-OFF", Vector2(98 * sx, 452 * sy), 11, Color("ff6655"))
		txt("PULL = HOT",     Vector2(322 * sx, 452 * sy), 11, Color("c4ccd4"))
		txt("ON ↑   OFF →",   Vector2(98 * sx, 545 * sy), 11, Color("c4ccd4"))
		txt("PULL = ON",      Vector2(322 * sx, 545 * sy), 11, Color("ff8866"))
