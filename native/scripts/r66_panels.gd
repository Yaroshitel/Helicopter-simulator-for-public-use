class_name R66Panels
extends RefCounted

# Robinson R66 Turbine 2D Panel Drawers (Front G500H TXi + Standby/RR300 + Pedestal Avionics Stack)
# Coordinate system matches tools/blender/r66_cockpit.py EXACTLY:
#   Front:    FRONT_W = 0.64 m, FRONT_H = 0.34 m, PS = 1600 px/m -> 1024 x 544
#   Pedestal: PED_W   = 0.22 m, PED_H   = 0.34 m, PS = 1600 px/m ->  352 x 544

const PS: float = 1600.0
const FRONT_W: float = 0.64
const FRONT_H: float = 0.34
const PED_W: float = 0.22
const PED_H: float = 0.34

const DIALS := [
	["asi", 0.025, 0.090, 0.031],
	["ai", 0.105, 0.090, 0.033],
	["alt", 0.185, 0.090, 0.031],
	["vsi", 0.265, 0.090, 0.031],
	["tach", 0.025, 0.015, 0.032],
	["trq", 0.105, 0.015, 0.032],
	["egt", 0.185, 0.015, 0.031],
	["eng", 0.265, 0.015, 0.031],
	["fuel", 0.045, -0.058, 0.028],
	["oilp", 0.135, -0.058, 0.028],
	["hyd", 0.225, -0.058, 0.028],
]

const SWITCHES := [
	["batt", -0.275, "BATT"],
	["mgenL", -0.214, "GEN"],
	["mbeacon", -0.153, "BCN"],
	["nav", -0.092, "NAV"],
	["ldg", -0.031, "LDG"],
	["dome", 0.031, "DOME"],
	["mhyd", 0.092, "HYD"],
	["msvc", 0.153, "AVION"],
	["mfcL", 0.214, "FUEL VLV"],
	["mstart", 0.275, "START"],
]

const MFD_POS := Vector2(-0.155, 0.022)
const MFD_SIZE := Vector2(0.250, 0.178)
const ANN_POS := Vector2(0.0, 0.146)
const ANN_SIZE := Vector2(0.580, 0.024)

# Panel sRGB colors tuned for west_glass_panel.gdshader linear luminance thresholds:
#   well < 0.005 lin  -> #040608
#   krinkle [0.007, 0.032] lin -> #161a20
#   frame   [0.028, 0.14]  lin -> #38404c
#   lit     >= 0.12        lin -> >= 0.39 sRGB
const COL_BG := Color("161a20")
const COL_WELL := Color("040608")
const COL_FRAME := Color("38404c")
const COL_TICK := Color("d6dde6")
const COL_SUB := Color("9aa6b4")
const COL_AMBER := Color("ffb444")
const COL_GREEN := Color("34d878")
const COL_RED := Color("ff4440")
const COL_CYAN := Color("58c8ff")
const COL_WHITE := Color("f4f8fc")


static func mfd_rects_front() -> Array[Vector4]:
	var u0: float = (MFD_POS.x - MFD_SIZE.x * 0.5 + FRONT_W * 0.5) / FRONT_W
	var u1: float = (MFD_POS.x + MFD_SIZE.x * 0.5 + FRONT_W * 0.5) / FRONT_W
	var v0: float = (FRONT_H * 0.5 - (MFD_POS.y + MFD_SIZE.y * 0.5)) / FRONT_H
	var v1: float = (FRONT_H * 0.5 - (MFD_POS.y - MFD_SIZE.y * 0.5)) / FRONT_H
	return [
		Vector4(u0, v0, u1, v1),
		Vector4.ZERO,
		Vector4.ZERO,
		Vector4.ZERO,
	]


static func mfd_rects_pedestal() -> Array[Vector4]:
	var boxes := [
		[0.0, 0.122, 0.146, 0.034],
		[0.0, 0.072, 0.146, 0.030],
		[0.0, -0.008, 0.146, 0.074],
	]
	var out: Array[Vector4] = []
	for b in boxes:
		var u0: float = (b[0] - b[2] * 0.5 + PED_W * 0.5) / PED_W
		var u1: float = (b[0] + b[2] * 0.5 + PED_W * 0.5) / PED_W
		var v0: float = (PED_H * 0.5 - (b[1] + b[3] * 0.5)) / PED_H
		var v1: float = (PED_H * 0.5 - (b[1] - b[3] * 0.5)) / PED_H
		out.append(Vector4(u0, v0, u1, v1))
	out.append(Vector4.ZERO)
	return out


static func standby_gauges() -> Array:
	var out := []
	for d in DIALS:
		out.append({
			"id": d[0],
			"pos": Vector2(d[1], d[2]),
			"r": d[3],
		})
	return out


static func _m2px(xm: float, ym: float, pw: float, ph: float) -> Vector2:
	return Vector2((xm + pw * 0.5) * PS, (ph * 0.5 - ym) * PS)


static func _draw_txt(c: Control, font: Font, pos: Vector2, txt: String, fsize: int, col: Color, align: int = HORIZONTAL_ALIGNMENT_CENTER) -> void:
	if font == null or txt.is_empty():
		return
	var sz: Vector2 = font.get_string_size(txt, HORIZONTAL_ALIGNMENT_LEFT, -1, fsize)
	var x: float = pos.x
	if align == HORIZONTAL_ALIGNMENT_CENTER:
		x -= sz.x * 0.5
	elif align == HORIZONTAL_ALIGNMENT_RIGHT:
		x -= sz.x
	c.draw_string(font, Vector2(x, pos.y + fsize * 0.36), txt, HORIZONTAL_ALIGNMENT_LEFT, -1, fsize, col)


static func _draw_arc_band(c: Control, center: Vector2, r: float, frac0: float, frac1: float, ang0: float, ang1: float, width: float, col: Color) -> void:
	var a0: float = lerpf(ang0, ang1, frac0)
	var a1: float = lerpf(ang0, ang1, frac1)
	c.draw_arc(center, r, a0, a1, 24, col, width, true)


static func _draw_needle(c: Control, center: Vector2, ang: float, len_f: float, len_b: float, width: float, col: Color) -> void:
	var dir := Vector2(cos(ang), sin(ang))
	c.draw_line(center - dir * len_b, center + dir * len_f, col, width, true)
	c.draw_circle(center, width * 1.45, COL_FRAME)
	c.draw_circle(center, width * 0.65, col)


static func _draw_dial(c: Control, font: Font, S: Dictionary, id: String, center: Vector2, r: float) -> void:
	c.draw_circle(center, r + 4.0, COL_FRAME)
	c.draw_circle(center, r, COL_WELL)
	c.draw_arc(center, r - 1.5, 0.0, TAU, 48, Color("5a6674"), 1.6, true)

	var a0: float = deg_to_rad(135.0)
	var a1: float = deg_to_rad(405.0)
	var elec: bool = bool(S.get("elec", false))

	if id == "ai":
		_draw_ai(c, font, S, center, r)
		return

	if id == "alt":
		for i in range(50):
			var ang: float = -PI * 0.5 + float(i) * TAU / 50.0
			var d := Vector2(cos(ang), sin(ang))
			var major: bool = (i % 5 == 0)
			c.draw_line(center + d * (r * (0.72 if major else 0.84)), center + d * (r * 0.93), COL_TICK, 2.0 if major else 1.1, true)
			if major:
				_draw_txt(c, font, center + d * (r * 0.57), str(i / 5), 11, COL_WHITE)
		_draw_txt(c, font, center + Vector2(0.0, -r * 0.25), "ALT", 9, COL_SUB)
		_draw_txt(c, font, center + Vector2(0.0, r * 0.34), "29.92", 9, COL_AMBER)
		var alt_ft: float = float(S.get("alt_ft", 0.0))
		var ang_100: float = -PI * 0.5 + fposmod(alt_ft, 1000.0) / 1000.0 * TAU
		var ang_1k: float = -PI * 0.5 + fposmod(alt_ft, 10000.0) / 10000.0 * TAU
		_draw_needle(c, center, ang_1k, r * 0.56, r * 0.14, 3.6, COL_SUB)
		_draw_needle(c, center, ang_100, r * 0.84, r * 0.18, 2.2, COL_WHITE)
		return

	if id == "vsi":
		var va0: float = deg_to_rad(180.0)
		for i in range(-4, 5):
			var ang: float = va0 + float(i) * deg_to_rad(38.0)
			var d := Vector2(cos(ang), sin(ang))
			c.draw_line(center + d * (r * 0.74), center + d * (r * 0.92), COL_TICK, 1.8, true)
			_draw_txt(c, font, center + d * (r * 0.56), str(absi(i) * 5), 9, COL_WHITE)
		_draw_txt(c, font, center + Vector2(-r * 0.26, -r * 0.25), "UP", 8, COL_SUB)
		_draw_txt(c, font, center + Vector2(-r * 0.26, r * 0.25), "DN", 8, COL_SUB)
		_draw_txt(c, font, center + Vector2(r * 0.34, 0.0), "VSI", 8, COL_SUB)
		var vsi_fpm: float = clampf(float(S.get("vsi_fpm", 0.0)), -2000.0, 2000.0)
		var vang: float = va0 + (vsi_fpm / 2000.0) * deg_to_rad(152.0)
		_draw_needle(c, center, vang, r * 0.82, r * 0.18, 2.2, COL_WHITE)
		return

	if id == "tach":
		var ta0: float = deg_to_rad(145.0)
		var ta1: float = deg_to_rad(395.0)
		_draw_arc_band(c, center, r * 0.85, 0.62, 0.76, ta0, ta1, 3.8, COL_GREEN)
		_draw_arc_band(c, center, r * 0.85, 0.76, 0.88, ta0, ta1, 3.8, COL_AMBER)
		_draw_arc_band(c, center, r * 0.85, 0.88, 0.96, ta0, ta1, 4.2, COL_RED)
		for i in range(13):
			var f: float = float(i) / 12.0
			var ang: float = lerpf(ta0, ta1, f)
			var d := Vector2(cos(ang), sin(ang))
			c.draw_line(center + d * (r * 0.74), center + d * (r * 0.92), COL_TICK, 1.5, true)
			if i % 2 == 0:
				_draw_txt(c, font, center + d * (r * 0.56), str(i * 10), 8, COL_WHITE)
		_draw_txt(c, font, center + Vector2(0.0, -r * 0.24), "NR / N2", 8, COL_WHITE)
		_draw_txt(c, font, center + Vector2(0.0, r * 0.34), "% RPM", 7, COL_SUB)
		var nr_pct: float = clampf(float(S.get("nr", 0.0)) * 100.0, 0.0, 120.0)
		var np_pct: float = clampf(float(S.get("ng_pct", nr_pct)), 0.0, 120.0)
		_draw_needle(c, center, lerpf(ta0, ta1, np_pct / 120.0), r * 0.66, r * 0.14, 2.4, COL_AMBER)
		_draw_needle(c, center, lerpf(ta0, ta1, nr_pct / 120.0), r * 0.82, r * 0.18, 2.2, COL_WHITE)
		return

	var title := ""
	var unit := ""
	var val_f: float = 0.0
	var max_v: float = 100.0
	var green := Vector2(0.0, 0.8)
	var amber := Vector2(0.8, 0.92)
	var red_f: float = 0.92
	var needle_col: Color = COL_WHITE
	match id:
		"asi":
			title = "IAS"
			unit = "KTS"
			max_v = 160.0
			val_f = clampf(float(S.get("ias", 0.0)), 0.0, 160.0)
			green = Vector2(0.25, 0.8125)
			amber = Vector2(0.8125, 0.875)
			red_f = 0.875
		"trq":
			title = "TRQ"
			unit = "% RPM"
			max_v = 110.0
			val_f = clampf(float(S.get("trq", 0.0)) * 100.0, 0.0, 110.0) if elec else 0.0
			green = Vector2(0.0, 0.77)
			amber = Vector2(0.77, 0.91)
			red_f = 0.91
		"egt":
			title = "MGT"
			unit = "C x100"
			max_v = 900.0
			val_f = clampf(float(S.get("egt_c", 0.0)), 0.0, 900.0) if elec else 0.0
			green = Vector2(0.22, 0.75)
			amber = Vector2(0.75, 0.89)
			red_f = 0.89
		"eng":
			title = "NG"
			unit = "% RPM"
			max_v = 110.0
			val_f = clampf(float(S.get("ng_pct", 0.0)), 0.0, 110.0) if elec else 0.0
			green = Vector2(0.54, 0.90)
			amber = Vector2(0.90, 0.96)
			red_f = 0.96
		"fuel":
			title = "FUEL"
			unit = "QTY %"
			max_v = 100.0
			val_f = clampf(float(S.get("fuel", 0.0)) * 100.0, 0.0, 100.0) if elec else 0.0
			green = Vector2(0.15, 1.0)
			amber = Vector2(0.05, 0.15)
			red_f = 0.0
		"oilp":
			title = "OIL P"
			unit = "PSI"
			max_v = 100.0
			val_f = clampf(float(S.get("oil_psi", 0.0)), 0.0, 100.0) if elec else 0.0
			green = Vector2(0.30, 0.75)
			amber = Vector2(0.75, 0.88)
			red_f = 0.88
		"hyd":
			title = "HYD"
			unit = "PSI"
			max_v = 1000.0
			val_f = clampf(float(S.get("hydp", 720.0 if bool(S.get("hyd", false)) else 35.0)), 0.0, 1000.0) if elec else 0.0
			green = Vector2(0.45, 0.85)
			amber = Vector2(0.85, 0.95)
			red_f = 0.95

	_draw_arc_band(c, center, r * 0.84, green.x, green.y, a0, a1, 3.6, COL_GREEN)
	_draw_arc_band(c, center, r * 0.84, amber.x, amber.y, a0, a1, 3.6, COL_AMBER)
	if red_f > 0.0:
		var ra: float = lerpf(a0, a1, red_f)
		var rd := Vector2(cos(ra), sin(ra))
		c.draw_line(center + rd * (r * 0.68), center + rd * (r * 0.94), COL_RED, 2.8, true)

	for i in range(11):
		var f: float = float(i) / 10.0
		var ang: float = lerpf(a0, a1, f)
		var d := Vector2(cos(ang), sin(ang))
		var maj: bool = (i % 2 == 0)
		c.draw_line(center + d * (r * (0.72 if maj else 0.80)), center + d * (r * 0.92), COL_TICK, 1.6 if maj else 1.0, true)
		if maj and i > 0:
			var lbl := str(int(round(max_v * f / (100.0 if max_v >= 900.0 else 1.0))))
			_draw_txt(c, font, center + d * (r * 0.56), lbl, 8, COL_WHITE)

	_draw_txt(c, font, center + Vector2(0.0, -r * 0.22), title, 9, COL_WHITE)
	_draw_txt(c, font, center + Vector2(0.0, r * 0.28), unit, 7, COL_SUB)
	var frac: float = clampf(val_f / max_v, 0.0, 1.0)
	_draw_needle(c, center, lerpf(a0, a1, frac), r * 0.80, r * 0.16, 2.2, needle_col)


static func _draw_ai(c: Control, font: Font, S: Dictionary, center: Vector2, r: float) -> void:
	var roll: float = float(S.get("roll", 0.0))
	var pitch: float = clampf(float(S.get("pitch", 0.0)), -0.55, 0.55)
	var elec: bool = bool(S.get("elec", false))
	var cr: float = r * 0.84
	var poly_sky := PackedVector2Array()
	var poly_gnd := PackedVector2Array()
	var off: float = clampf(pitch * r * 1.1, -cr * 0.72, cr * 0.72)
	var dir_h := Vector2(cos(-roll), sin(-roll))
	var up_h := Vector2(sin(-roll), -cos(-roll))
	for i in range(17):
		var a: float = PI * float(i) / 16.0
		var pt_l := dir_h * cos(a) * cr + up_h * (sin(a) * cr + off)
		if pt_l.length() > cr:
			pt_l = pt_l.normalized() * cr
		poly_sky.append(center + pt_l)
		var pt_g := dir_h * cos(a) * cr - up_h * (sin(a) * cr - off)
		if pt_g.length() > cr:
			pt_g = pt_g.normalized() * cr
		poly_gnd.append(center + pt_g)
	c.draw_colored_polygon(poly_sky, Color("2060a8") if elec else Color("142c48"))
	c.draw_colored_polygon(poly_gnd, Color("6b4423") if elec else Color("2e2014"))
	var h0 := center - dir_h * (cr * 0.92) + up_h * off
	var h1 := center + dir_h * (cr * 0.92) + up_h * off
	c.draw_line(h0, h1, COL_WHITE, 1.8, true)
	for deg in [-30, -15, 0, 15, 30]:
		var a: float = -PI * 0.5 + deg_to_rad(float(deg))
		var d := Vector2(cos(a), sin(a))
		c.draw_line(center + d * (r * 0.78), center + d * (r * 0.92), COL_WHITE, 1.5, true)
	c.draw_line(center + Vector2(-r * 0.34, 0.0), center + Vector2(-r * 0.10, 0.0), COL_AMBER, 2.8, true)
	c.draw_line(center + Vector2(r * 0.10, 0.0), center + Vector2(r * 0.34, 0.0), COL_AMBER, 2.8, true)
	c.draw_circle(center, 3.0, COL_AMBER)
	_draw_txt(c, font, center + Vector2(0.0, r * 0.58), "STBY AI", 8, COL_WHITE)


class R66FrontPanel extends Control:
	var S: Dictionary = {}

	func _draw() -> void:
		var font: Font = ThemeDB.fallback_font
		draw_rect(Rect2(Vector2.ZERO, size), COL_BG)
		# Crisp panel boundary trim and top sun-shadow lip
		draw_rect(Rect2(Vector2(2, 2), size - Vector2(4, 4)), COL_FRAME, false, 2.0)

		# 1. Top Annunciator Strip (mAnn)
		_draw_annunciator(font)

		# 2. Garmin G500H TXi MFD (mMfdL)
		_draw_g500h(font)

		# 3. 11 Standby / RR300 Engine Gauges
		for d in DIALS:
			var c_px := R66Panels._m2px(d[1], d[2], FRONT_W, FRONT_H)
			var r_px: float = float(d[3]) * PS
			R66Panels._draw_dial(self, font, S, d[0], c_px, r_px)

		# 4. Lower Switch Escutcheons
		for sw in SWITCHES:
			var p_px := R66Panels._m2px(sw[1], -0.132, FRONT_W, FRONT_H)
			var is_guard: bool = (sw[0] == "mfcL")
			var w_box: float = 78.0
			var h_box: float = 48.0
			draw_rect(Rect2(p_px - Vector2(w_box * 0.5, h_box * 0.5), Vector2(w_box, h_box)), COL_WELL)
			draw_rect(Rect2(p_px - Vector2(w_box * 0.5, h_box * 0.5), Vector2(w_box, h_box)), COL_RED if is_guard else COL_FRAME, false, 2.0)
			if is_guard:
				draw_rect(Rect2(p_px - Vector2(w_box * 0.5, h_box * 0.5), Vector2(w_box, 7.0)), COL_RED)
			R66Panels._draw_txt(self, font, p_px + Vector2(0.0, -16.0), sw[2], 9, COL_AMBER if is_guard else COL_WHITE)
			R66Panels._draw_txt(self, font, p_px + Vector2(0.0, 17.0), "ON" if sw[0] != "mstart" else "PUSH", 8, COL_SUB)

	func _draw_annunciator(font: Font) -> void:
		var c_px := R66Panels._m2px(ANN_POS.x, ANN_POS.y, FRONT_W, FRONT_H)
		var sz_px := ANN_SIZE * PS
		var rect := Rect2(c_px - sz_px * 0.5, sz_px)
		draw_rect(rect, COL_WELL)
		draw_rect(rect, COL_FRAME, false, 2.0)
		var elec: bool = bool(S.get("elec", false))
		var nr: float = float(S.get("nr", 0.0))
		var ng: float = float(S.get("ng_pct", 0.0)) * 0.01
		var oilp: float = float(S.get("oil_psi", 0.0)) * 0.01
		var fuel: float = float(S.get("fuel", 0.0))
		var hyd: bool = bool(S.get("hyd", false))
		var gen: bool = bool(S.get("genL", false))
		var st: float = 1.0 if bool(S.get("start0", false)) else 0.0
		var rbrk: bool = bool(S.get("rbrake", false))
		var fcut: bool = not bool(S.get("fc", true))
		var tiles := [
			["LOW RPM", nr < 0.90, COL_RED],
			["ENG OUT", ng < 0.50, COL_RED],
			["OIL P", oilp < 0.25, COL_RED],
			["FUEL VLV", fcut, COL_AMBER],
			["FUEL LOW", fuel < 0.14, COL_AMBER],
			["HYD OFF", not hyd, COL_AMBER],
			["GEN OFF", not gen, COL_AMBER],
			["START ON", st > 0.05, COL_AMBER],
			["RTR BRK", rbrk, COL_AMBER],
			["MR TEMP", false, COL_AMBER],
			["TR CHIP", false, COL_AMBER],
			["GOV TEST", false, COL_GREEN],
		]
		var tw: float = sz_px.x / float(tiles.size())
		for i in range(tiles.size()):
			var t = tiles[i]
			var tr := Rect2(rect.position.x + float(i) * tw + 2.0, rect.position.y + 3.0, tw - 4.0, sz_px.y - 6.0)
			var lit: bool = elec and bool(t[1])
			var tcol: Color = t[2]
			draw_rect(tr, Color(tcol.r * 0.28, tcol.g * 0.28, tcol.b * 0.28) if lit else Color("090c10"))
			draw_rect(tr, tcol if lit else Color("1d222a"), false, 1.4)
			R66Panels._draw_txt(self, font, tr.get_center(), t[0], 9, tcol if lit else Color("2a3038"))

	func _draw_g500h(font: Font) -> void:
		var c_px := R66Panels._m2px(MFD_POS.x, MFD_POS.y, FRONT_W, FRONT_H)
		var sz_px := MFD_SIZE * PS
		var rect := Rect2(c_px - sz_px * 0.5, sz_px)
		draw_rect(Rect2(rect.position - Vector2(6, 6), rect.size + Vector2(12, 12)), COL_FRAME, false, 3.0)
		draw_rect(rect, COL_WELL)
		var elec: bool = bool(S.get("elec", false))
		if not elec:
			draw_rect(rect, Color("030508"))
			R66Panels._draw_txt(self, font, rect.get_center(), "G500H TXi", 14, Color("0c1016"))
			return

		var page: int = int(S.get("mfd_l_page", 0)) % 4
		# Header telemetry bar
		var hdr := Rect2(rect.position, Vector2(rect.size.x, 22.0))
		draw_rect(hdr, Color("101c2c"))
		draw_line(Vector2(rect.position.x, hdr.end.y), Vector2(rect.end.x, hdr.end.y), Color("284668"), 1.5)
		var trq_p: float = float(S.get("trq", 0.0)) * 100.0
		var nr_p: float = float(S.get("nr", 0.0)) * 100.0
		var mgt_c: float = float(S.get("egt_c", 0.0))
		var ng_p: float = float(S.get("ng_pct", 0.0))
		R66Panels._draw_txt(self, font, hdr.position + Vector2(8.0, 11.0), "COM1 121.50", 10, COL_GREEN, HORIZONTAL_ALIGNMENT_LEFT)
		R66Panels._draw_txt(self, font, hdr.position + Vector2(rect.size.x * 0.5, 11.0),
			"TRQ %.0f%%  NR %.0f%%  MGT %.0fC  NG %.0f%%" % [trq_p, nr_p, mgt_c, ng_p], 10, COL_CYAN)
		R66Panels._draw_txt(self, font, hdr.position + Vector2(rect.size.x - 8.0, 11.0), "XPDR 1200", 10, COL_GREEN, HORIZONTAL_ALIGNMENT_RIGHT)

		var body := Rect2(rect.position + Vector2(0.0, 23.0), rect.size - Vector2(0.0, 45.0))
		if page == 0:
			_draw_g500_pfd_eis(font, body, trq_p, nr_p, mgt_c, ng_p)
		elif page == 1:
			_draw_g500_hsi(font, body, trq_p, nr_p, mgt_c)
		elif page == 2:
			_draw_g500_engine(font, body, trq_p, nr_p, mgt_c, ng_p)
		else:
			_draw_g500_map(font, body)

		# Bottom Garmin TXi Softkey Bar
		var ftr := Rect2(Vector2(rect.position.x, rect.end.y - 21.0), Vector2(rect.size.x, 21.0))
		draw_rect(ftr, Color("0b1420"))
		draw_line(ftr.position, Vector2(ftr.end.x, ftr.position.y), Color("284668"), 1.5)
		var keys := ["PFD", "HSI", "ENG", "MAP", "SYS", "PAGE >"]
		var kw: float = ftr.size.x / float(keys.size())
		for i in range(keys.size()):
			var kr := Rect2(ftr.position.x + float(i) * kw + 2.0, ftr.position.y + 2.0, kw - 4.0, ftr.size.y - 4.0)
			var active: bool = (i == page)
			draw_rect(kr, Color("1d4a7a") if active else Color("111b28"))
			draw_rect(kr, COL_CYAN if active else Color("2a3a4c"), false, 1.0)
			R66Panels._draw_txt(self, font, kr.get_center(), keys[i], 9, COL_WHITE if active else COL_SUB)

	func _draw_g500_pfd_eis(font: Font, body: Rect2, trq_p: float, nr_p: float, mgt_c: float, ng_p: float) -> void:
		var pfd_r := Rect2(body.position, Vector2(body.size.x * 0.68, body.size.y))
		var eis_r := Rect2(Vector2(pfd_r.end.x, body.position.y), Vector2(body.size.x * 0.32, body.size.y))
		var roll: float = float(S.get("roll", 0.0))
		var pitch: float = clampf(float(S.get("pitch", 0.0)), -0.45, 0.45)
		var hor_y: float = pfd_r.position.y + pfd_r.size.y * 0.42 + pitch * 110.0
		var sky_h: float = clampf(hor_y - pfd_r.position.y, 6.0, pfd_r.size.y - 6.0)
		draw_rect(Rect2(pfd_r.position, Vector2(pfd_r.size.x, sky_h)), Color("1b5aa6"))
		draw_rect(Rect2(Vector2(pfd_r.position.x, pfd_r.position.y + sky_h), Vector2(pfd_r.size.x, pfd_r.size.y - sky_h)), Color("5c3d1e"))
		var dir_h := Vector2(cos(-roll), sin(-roll))
		var hc := Vector2(pfd_r.get_center().x, pfd_r.position.y + sky_h)
		draw_line(hc - dir_h * 82.0, hc + dir_h * 82.0, COL_WHITE, 2.0, true)
		for pl in [-2, -1, 1, 2]:
			var py: float = hc.y + float(pl) * 20.0
			if py > pfd_r.position.y + 8.0 and py < pfd_r.end.y - 30.0:
				draw_line(Vector2(hc.x - 24.0, py), Vector2(hc.x + 24.0, py), COL_WHITE, 1.4, true)
		# Aircraft chevron
		draw_line(hc + Vector2(-28.0, 0.0), hc + Vector2(-8.0, 0.0), COL_AMBER, 3.0)
		draw_line(hc + Vector2(8.0, 0.0), hc + Vector2(28.0, 0.0), COL_AMBER, 3.0)
		# IAS & ALT tapes
		var ias_box := Rect2(pfd_r.position.x + 4.0, pfd_r.position.y + 18.0, 44.0, body.size.y - 70.0)
		var alt_box := Rect2(pfd_r.end.x - 52.0, pfd_r.position.y + 18.0, 48.0, body.size.y - 70.0)
		draw_rect(ias_box, Color(0.04, 0.06, 0.09, 0.85))
		draw_rect(alt_box, Color(0.04, 0.06, 0.09, 0.85))
		R66Panels._draw_txt(self, font, ias_box.get_center(), "%.0f\nKT" % float(S.get("ias", 0.0)), 11, COL_WHITE)
		R66Panels._draw_txt(self, font, alt_box.get_center(), "%.0f\nFT" % float(S.get("alt_ft", 0.0)), 11, COL_WHITE)
		# Bottom Heading strip
		var hdg: float = fposmod(rad_to_deg(float(S.get("hdg", 0.0))), 360.0)
		var hbox := Rect2(pfd_r.position.x + 36.0, pfd_r.end.y - 28.0, pfd_r.size.x - 72.0, 24.0)
		draw_rect(hbox, Color("0b121c"))
		draw_rect(hbox, COL_CYAN, false, 1.2)
		R66Panels._draw_txt(self, font, hbox.get_center(), "HDG %03d   TRK %03d" % [int(round(hdg)), int(round(hdg))], 11, COL_WHITE)

		# Right EIS Strip
		draw_rect(eis_r, Color("070c14"))
		draw_line(eis_r.position, Vector2(eis_r.position.x, eis_r.end.y), Color("284668"), 1.5)
		var bars := [
			["TRQ", trq_p, 100.0, "%.0f%%" % trq_p, COL_GREEN if trq_p < 85.0 else COL_AMBER],
			["MGT", mgt_c, 900.0, "%.0fC" % mgt_c, COL_GREEN if mgt_c < 720.0 else COL_AMBER],
			["NR", nr_p, 115.0, "%.0f%%" % nr_p, COL_GREEN if nr_p >= 96.0 else COL_RED],
			["NG", ng_p, 105.0, "%.0f%%" % ng_p, COL_CYAN],
			["FUEL", float(S.get("fuel", 0.0)) * 100.0, 100.0, "%.0f%%" % (float(S.get("fuel", 0.0)) * 100.0), COL_GREEN],
		]
		var bh: float = (eis_r.size.y - 16.0) / float(bars.size())
		for i in range(bars.size()):
			var b = bars[i]
			var y0: float = eis_r.position.y + 8.0 + float(i) * bh
			R66Panels._draw_txt(self, font, Vector2(eis_r.position.x + 6.0, y0 + 8.0), b[0], 9, COL_SUB, HORIZONTAL_ALIGNMENT_LEFT)
			R66Panels._draw_txt(self, font, Vector2(eis_r.end.x - 6.0, y0 + 8.0), b[3], 10, b[4], HORIZONTAL_ALIGNMENT_RIGHT)
			var bar_r := Rect2(eis_r.position.x + 6.0, y0 + 16.0, eis_r.size.x - 12.0, 9.0)
			draw_rect(bar_r, Color("141c28"))
			draw_rect(Rect2(bar_r.position, Vector2(bar_r.size.x * clampf(b[1] / b[2], 0.0, 1.0), bar_r.size.y)), b[4])

	func _draw_g500_hsi(font: Font, body: Rect2, trq_p: float, nr_p: float, mgt_c: float) -> void:
		draw_rect(body, Color("070c14"))
		var c := Vector2(body.position.x + body.size.x * 0.42, body.get_center().y)
		var r: float = minf(body.size.x * 0.34, body.size.y * 0.42)
		var hdg: float = float(S.get("hdg", 0.0))
		draw_arc(c, r, 0.0, TAU, 48, COL_WHITE, 1.8, true)
		draw_arc(c, r * 0.55, 0.0, TAU, 36, Color("294868"), 1.2, true)
		for deg in range(0, 360, 30):
			var a: float = deg_to_rad(float(deg)) - hdg - PI * 0.5
			var d := Vector2(cos(a), sin(a))
			draw_line(c + d * (r * 0.86), c + d * r, COL_WHITE, 1.6, true)
			var lbl := "N" if deg == 0 else ("E" if deg == 90 else ("S" if deg == 180 else ("W" if deg == 270 else str(deg / 10))))
			R66Panels._draw_txt(self, font, c + d * (r * 0.72), lbl, 10, COL_AMBER if deg % 90 == 0 else COL_WHITE)
		# Course needle + aircraft symbol
		draw_line(c + Vector2(0.0, -r * 0.80), c + Vector2(0.0, r * 0.80), Color("d060f0"), 2.2, true)
		draw_line(c + Vector2(-10.0, 0.0), c + Vector2(10.0, 0.0), COL_WHITE, 2.5)
		draw_line(c + Vector2(0.0, -14.0), c + Vector2(0.0, 12.0), COL_WHITE, 2.5)
		# Nav Data box
		var nb := Rect2(body.end.x - 120.0, body.position.y + 14.0, 110.0, body.size.y - 28.0)
		draw_rect(nb, Color("0c1522"))
		draw_rect(nb, Color("2a4668"), false, 1.4)
		R66Panels._draw_txt(self, font, nb.position + Vector2(8.0, 18.0), "GPS1 ENR", 10, Color("d060f0"), HORIZONTAL_ALIGNMENT_LEFT)
		R66Panels._draw_txt(self, font, nb.position + Vector2(8.0, 40.0), "WPT  KTOA", 10, COL_WHITE, HORIZONTAL_ALIGNMENT_LEFT)
		R66Panels._draw_txt(self, font, nb.position + Vector2(8.0, 62.0), "DTG  12.4 NM", 10, COL_CYAN, HORIZONTAL_ALIGNMENT_LEFT)
		R66Panels._draw_txt(self, font, nb.position + Vector2(8.0, 84.0), "GS   %.0f KT" % float(S.get("ias", 0.0)), 10, COL_GREEN, HORIZONTAL_ALIGNMENT_LEFT)
		R66Panels._draw_txt(self, font, nb.position + Vector2(8.0, 112.0), "TRQ  %.0f%%" % trq_p, 10, COL_AMBER, HORIZONTAL_ALIGNMENT_LEFT)
		R66Panels._draw_txt(self, font, nb.position + Vector2(8.0, 134.0), "NR   %.0f%%" % nr_p, 10, COL_GREEN, HORIZONTAL_ALIGNMENT_LEFT)
		R66Panels._draw_txt(self, font, nb.position + Vector2(8.0, 156.0), "MGT  %.0fC" % mgt_c, 10, COL_WHITE, HORIZONTAL_ALIGNMENT_LEFT)

	func _draw_g500_engine(font: Font, body: Rect2, trq_p: float, nr_p: float, mgt_c: float, ng_p: float) -> void:
		draw_rect(body, Color("060c14"))
		R66Panels._draw_txt(self, font, Vector2(body.get_center().x, body.position.y + 14.0), "ROLLS-ROYCE RR300 TURBINE EIS", 11, COL_CYAN)
		var dials := [
			["TRQ %", trq_p, 100.0, Vector2(body.position.x + body.size.x * 0.16, body.position.y + 72.0), COL_GREEN if trq_p < 85.0 else COL_AMBER],
			["MGT C", mgt_c, 900.0, Vector2(body.position.x + body.size.x * 0.42, body.position.y + 72.0), COL_GREEN if mgt_c < 720.0 else COL_AMBER],
			["NG %", ng_p, 105.0, Vector2(body.position.x + body.size.x * 0.68, body.position.y + 72.0), COL_CYAN],
			["NR %", nr_p, 115.0, Vector2(body.position.x + body.size.x * 0.89, body.position.y + 72.0), COL_GREEN if nr_p >= 96.0 else COL_RED],
		]
		for d in dials:
			var cp: Vector2 = d[3]
			var rr: float = 34.0
			draw_arc(cp, rr, deg_to_rad(140.0), deg_to_rad(400.0), 28, Color("203044"), 6.0, true)
			var frac: float = clampf(d[1] / d[2], 0.0, 1.0)
			draw_arc(cp, rr, deg_to_rad(140.0), lerpf(deg_to_rad(140.0), deg_to_rad(400.0), frac), 24, d[4], 6.0, true)
			R66Panels._draw_txt(self, font, cp + Vector2(0.0, -4.0), "%.0f" % d[1], 13, COL_WHITE)
			R66Panels._draw_txt(self, font, cp + Vector2(0.0, 22.0), d[0], 9, COL_SUB)
		var stats_y: float = body.position.y + 132.0
		var oil_psi: float = float(S.get("oil_psi", 0.0))
		var fuel_gal: float = float(S.get("fuel", 0.0)) * 73.6
		R66Panels._draw_txt(self, font, Vector2(body.position.x + 14.0, stats_y), "OIL PRESS: %.0f PSI    OIL TEMP: 82 C    FUEL: %.1f GAL" % [oil_psi, fuel_gal], 10, COL_WHITE, HORIZONTAL_ALIGNMENT_LEFT)
		R66Panels._draw_txt(self, font, Vector2(body.position.x + 14.0, stats_y + 24.0), "HYD: %s    GEN: %s    BUS: 28.2 VDC" % ["NORM" if bool(S.get("hyd", false)) else "OFF", "ON" if bool(S.get("genL", false)) else "OFF"], 10, COL_GREEN, HORIZONTAL_ALIGNMENT_LEFT)

	func _draw_g500_map(font: Font, body: Rect2) -> void:
		draw_rect(body, Color("091612"))
		var c := body.get_center()
		draw_arc(c, 36.0, 0.0, TAU, 32, Color("24583c"), 1.2)
		draw_arc(c, 74.0, 0.0, TAU, 40, Color("24583c"), 1.2)
		draw_line(c + Vector2(-96.0, 0.0), c + Vector2(96.0, 0.0), Color("183c2a"), 1.0)
		draw_line(c + Vector2(0.0, -76.0), c + Vector2(0.0, 76.0), Color("183c2a"), 1.0)
		# Traffic targets + airport tags
		draw_rect(Rect2(c + Vector2(42.0, -34.0), Vector2(8.0, 8.0)), COL_AMBER)
		R66Panels._draw_txt(self, font, c + Vector2(56.0, -30.0), "+04^", 9, COL_AMBER, HORIZONTAL_ALIGNMENT_LEFT)
		draw_rect(Rect2(c + Vector2(-58.0, 26.0), Vector2(8.0, 8.0)), COL_CYAN)
		R66Panels._draw_txt(self, font, c + Vector2(-58.0, 44.0), "KTOA", 9, COL_CYAN)
		draw_line(c + Vector2(-9.0, 0.0), c + Vector2(9.0, 0.0), COL_WHITE, 2.2)
		draw_line(c + Vector2(0.0, -11.0), c + Vector2(0.0, 10.0), COL_WHITE, 2.2)
		R66Panels._draw_txt(self, font, Vector2(body.position.x + 10.0, body.position.y + 14.0), "TRAFFIC / TOPO  RNG 5 NM", 10, COL_GREEN, HORIZONTAL_ALIGNMENT_LEFT)


class R66PedestalPanel extends Control:
	var S: Dictionary = {}

	func _draw() -> void:
		var font: Font = ThemeDB.fallback_font
		draw_rect(Rect2(Vector2.ZERO, size), COL_BG)
		draw_rect(Rect2(Vector2(2, 2), size - Vector2(4, 4)), COL_FRAME, false, 2.0)

		var elec: bool = bool(S.get("elec", false))
		var av_on: bool = elec and bool(S.get("svc", false))

		# 1. GTR 225 COM Radio (0.0, 0.122), 0.146 x 0.034
		_draw_unit(font, 0.0, 0.122, 0.168, 0.044, 0.146, 0.034, "GTR 225 COM", func(r: Rect2):
			if not av_on:
				draw_rect(r, Color("030508"))
				return
			R66Panels._draw_txt(self, font, Vector2(r.position.x + 12.0, r.get_center().y), "121.500", 16, COL_GREEN, HORIZONTAL_ALIGNMENT_LEFT)
			R66Panels._draw_txt(self, font, Vector2(r.end.x - 12.0, r.get_center().y), "STBY 124.850", 11, COL_AMBER, HORIZONTAL_ALIGNMENT_RIGHT)
		)

		# 2. GTX 335 Transponder (0.0, 0.072), 0.146 x 0.030
		_draw_unit(font, 0.0, 0.072, 0.168, 0.040, 0.146, 0.030, "GTX 335 XPDR", func(r: Rect2):
			if not av_on:
				draw_rect(r, Color("030508"))
				return
			R66Panels._draw_txt(self, font, Vector2(r.position.x + 12.0, r.get_center().y), "ALT 1200", 15, COL_AMBER, HORIZONTAL_ALIGNMENT_LEFT)
			R66Panels._draw_txt(self, font, Vector2(r.end.x - 12.0, r.get_center().y), "FL %03d" % int(round(maxf(0.0, float(S.get("alt_ft", 0.0))) / 100.0)), 11, COL_WHITE, HORIZONTAL_ALIGNMENT_RIGHT)
		)

		# 3. GTN 650Xi GPS/NAV/COM (0.0, -0.008), 0.146 x 0.074
		_draw_unit(font, 0.0, -0.008, 0.168, 0.088, 0.146, 0.074, "GTN 650Xi", func(r: Rect2):
			if not av_on:
				draw_rect(r, Color("030508"))
				return
			draw_rect(r, Color("081420"))
			R66Panels._draw_txt(self, font, Vector2(r.position.x + 10.0, r.position.y + 16.0), "COM 118.40   VLOC 113.40", 10, COL_CYAN, HORIZONTAL_ALIGNMENT_LEFT)
			draw_line(Vector2(r.position.x, r.position.y + 28.0), Vector2(r.end.x, r.position.y + 28.0), Color("284868"), 1.2)
			R66Panels._draw_txt(self, font, r.get_center() + Vector2(0.0, 2.0), "KTOA -> KLAX", 13, Color("d070ff"))
			R66Panels._draw_txt(self, font, Vector2(r.get_center().x, r.end.y - 16.0), "DTK 045   DIS 12.4 NM", 10, COL_GREEN)
		)

		# 4. Lower Pedestal Control Placards: mcondL (-0.048, -0.118) & rbrake (+0.048, -0.118)
		var cond_c := R66Panels._m2px(-0.048, -0.118, PED_W, PED_H)
		var rbrk_c := R66Panels._m2px(0.048, -0.118, PED_W, PED_H)
		var cond_pos: int = int(S.get("cond0", 0))
		draw_rect(Rect2(cond_c - Vector2(58.0, 44.0), Vector2(116.0, 88.0)), COL_WELL)
		draw_rect(Rect2(cond_c - Vector2(58.0, 44.0), Vector2(116.0, 88.0)), COL_FRAME, false, 1.8)
		R66Panels._draw_txt(self, font, cond_c + Vector2(0.0, -34.0), "FUEL COND", 9, COL_WHITE)
		R66Panels._draw_txt(self, font, cond_c + Vector2(0.0, -14.0), "AUTO" if cond_pos >= 2 else "auto", 9, COL_GREEN if cond_pos >= 2 else COL_SUB)
		R66Panels._draw_txt(self, font, cond_c + Vector2(0.0, 4.0), "IDLE" if cond_pos == 1 else "idle", 9, COL_AMBER if cond_pos == 1 else COL_SUB)
		R66Panels._draw_txt(self, font, cond_c + Vector2(0.0, 24.0), "STOP" if cond_pos == 0 else "stop", 9, COL_RED if cond_pos == 0 else COL_SUB)

		var rbrk_on: bool = bool(S.get("rbrake", false))
		draw_rect(Rect2(rbrk_c - Vector2(58.0, 44.0), Vector2(116.0, 88.0)), COL_WELL)
		draw_rect(Rect2(rbrk_c - Vector2(58.0, 44.0), Vector2(116.0, 88.0)), COL_FRAME, false, 1.8)
		R66Panels._draw_txt(self, font, rbrk_c + Vector2(0.0, -30.0), "ROTOR BRAKE", 9, COL_WHITE)
		R66Panels._draw_txt(self, font, rbrk_c + Vector2(0.0, 24.0), "ENGAGED" if rbrk_on else "RELEASED", 9, COL_AMBER if rbrk_on else COL_GREEN)

	func _draw_unit(font: Font, xm: float, ym: float, bw: float, bh: float, sw: float, sh: float, label: String, draw_screen: Callable) -> void:
		var c := R66Panels._m2px(xm, ym, PED_W, PED_H)
		var outer := Vector2(bw, bh) * PS
		var inner := Vector2(sw, sh) * PS
		draw_rect(Rect2(c - outer * 0.5, outer), COL_FRAME, false, 2.0)
		var scr := Rect2(c - inner * 0.5, inner)
		draw_rect(scr, COL_WELL)
		draw_screen.call(scr)
		draw_rect(scr, Color("3c4856"), false, 1.4)
		R66Panels._draw_txt(self, font, Vector2(c.x, c.y - outer.y * 0.5 - 6.0), label, 8, COL_SUB)
