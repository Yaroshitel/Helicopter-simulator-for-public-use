class_name AH1Panels
## High-resolution 2D SubViewport panel drawers & layouts for the Bell AH-1W SuperCobra cockpit.
## Uses 4 UPDATE_ONCE SubViewports (front, left, right, overhead) paired with west_glass_panel.gdshader.
## Classic Cobra dense 9-dial analog tactical panel + compact lower-right NTS/WPN CRT + top annunciator strip.

const COLOR_CHARCOAL := Color("1e2228")
const COLOR_SUBPANEL := Color("15191f")
const COLOR_WELL := Color("040608")
const COLOR_LCD_BG := Color("030a06")
const COLOR_STENCIL := Color("eef3f6")
const COLOR_STENCIL_DIM := Color("9aa8b4")
const COLOR_NVG_GREEN := Color("3ee07a")
const COLOR_CYAN := Color("44d8c8")
const COLOR_AMBER := Color("ffae2b")
const COLOR_RED := Color("ff3b2f")

const DEFAULT_PS := 1800.0
const FRONT_W := 0.54
const FRONT_H := 0.32
const LEFT_W := 0.155
const LEFT_H := 0.64
const RIGHT_W := 0.155
const RIGHT_H := 0.64
const OH_W := 0.34
const OH_H := 0.12

const MFD_PAGE_NAMES := ["NTS / FLIR", "WPN / STORES", "T700 / ENG", "HSI / NAV"]


static func front_layout() -> Dictionary:
	return AH1PanelBase.front_layout()


static func left_layout() -> Dictionary:
	return AH1PanelBase.left_layout()


static func right_layout() -> Dictionary:
	return AH1PanelBase.right_layout()


static func oh_layout() -> Dictionary:
	return AH1PanelBase.oh_layout()


class AH1PanelBase extends Gauges:
	const C_SUBPANEL := Color("15191f")
	const C_WELL := Color("040608")
	const C_LCD_BG := Color("030a06")
	const C_STENCIL := Color("eef3f6")
	const C_STENCIL_DIM := Color("9aa8b4")
	const C_NVG := Color("3ee07a")
	const C_CYAN := Color("44d8c8")
	const C_AMBER := Color("ffae2b")
	const C_RED := Color("ff3b2f")
	const C_SKY := Color("1a5a8c")
	const C_GND := Color("5a3b1e")

	const DEF_PS := 1800.0
	const W_FRONT := 0.54
	const H_FRONT := 0.32
	const W_LEFT := 0.155
	const H_LEFT := 0.64
	const W_RIGHT := 0.155
	const H_RIGHT := 0.64
	const W_OH := 0.34
	const H_OH := 0.12

	var _ps: float = DEF_PS
	var _w: float = W_FRONT
	var _h: float = H_FRONT

	static func front_layout() -> Dictionary:
		var P := PI
		return {
			w = W_FRONT, h = H_FRONT,
			ann = {id = "mAnn", cx = 0.0, cy = 0.136, w = 0.480, h = 0.024},
			mfd_r = {id = "mMfdR", cx = 0.162, cy = -0.024, w = 0.160, h = 0.148},
			gauges = [
				{id = "asi", x = -0.195, y = 0.068, r = 0.036, o = {
					min = 0, max = 200, a0 = -0.5 * P + 0.25, a1 = 1.5 * P - 0.25,
					maj = 40, mn = 10, lab = [0, 40, 80, 120, 160, 200],
					arcs = [[152, 200, "#e03428", 0.86]], t = "IAS", t2 = "KTS"
				}},
				{id = "dg", x = -0.195, y = -0.015, r = 0.036, o = {t = "HDG"}},
				{id = "eng", x = -0.195, y = -0.098, r = 0.034, o = {
					min = 0, max = 110, a0 = 0.72 * P, a1 = 2.28 * P,
					maj = 20, mn = 10, lab = [0, 40, 80, 100],
					arcs = [[65, 100, "#34d678", 0.84], [102, 110, "#e03428", 0.84]], t = "NG 1/2", t2 = "% RPM"
				}},
				{id = "ai", x = -0.095, y = 0.068, r = 0.042, o = {t = "ADI"}},
				{id = "alt", x = -0.095, y = -0.022, r = 0.036, o = {
					min = 0, max = 10, a0 = -0.5 * P, a1 = 1.5 * P,
					maj = 1, mn = 0.2, lab = [0, 2, 4, 6, 8],
					t = "ALT", t2 = "100FT"
				}},
				{id = "egt", x = -0.095, y = -0.105, r = 0.034, o = {
					min = 100, max = 1000, a0 = 0.72 * P, a1 = 2.28 * P,
					maj = 200, mn = 100, lab = [200, 600, 900],
					arcs = [[450, 820, "#34d678", 0.84], [820, 1000, "#e03428", 0.84]], t = "TGT", t2 = "°C"
				}},
				{id = "trq", x = 0.012, y = 0.072, r = 0.035, o = {
					min = 0, max = 110, a0 = 0.72 * P, a1 = 2.28 * P,
					maj = 20, mn = 10, lab = [0, 40, 80, 100],
					arcs = [[0, 85, "#34d678", 0.84], [85, 100, "#ffb000", 0.84], [100, 110, "#e03428", 0.84]], t = "TORQ", t2 = "%"
				}},
				{id = "tach", x = 0.012, y = -0.012, r = 0.035, o = {
					min = 0, max = 110, a0 = 0.72 * P, a1 = 2.28 * P,
					maj = 20, mn = 10, lab = [0, 40, 80, 100],
					arcs = [[95, 104, "#34d678", 0.84], [104, 110, "#e03428", 0.84]], t = "NR/NP", t2 = "%"
				}},
				{id = "vsi", x = 0.012, y = -0.098, r = 0.034, o = {
					min = -3, max = 3, a0 = 0.12 * P, a1 = 1.88 * P,
					maj = 1, mn = 0.5, lab = [-3, -2, -1, 0, 1, 2, 3],
					t = "VSI", t2 = "x1000"
				}},
			],
		}

	static func left_layout() -> Dictionary:
		return {
			w = W_LEFT, h = H_LEFT,
			switches = [
				{id = "msvc",  x = -0.040, y = 0.245, txt = "FUEL BST", t0 = "ON",   t1 = "OFF", guarded = false},
				{id = "mpL",   x =  0.036, y = 0.245, txt = "FUEL XFR", t0 = "ON",   t1 = "OFF", guarded = false},
				{id = "mfcL",  x = -0.040, y = 0.165, txt = "FUEL #1",  t0 = "OPEN", t1 = "OFF", guarded = true},
				{id = "mfcR",  x =  0.036, y = 0.165, txt = "FUEL #2",  t0 = "OPEN", t1 = "OFF", guarded = true},
			],
			buttons = [
				{id = "mapuS",  x = -0.042, y =  0.065, txt = "APU ST", col = C_NVG},
				{id = "mapuX",  x =  0.038, y =  0.065, txt = "APU SP", col = C_AMBER},
				{id = "mstart", x = -0.042, y = -0.070, txt = "START",  col = C_NVG},
				{id = "mabort", x =  0.038, y = -0.070, txt = "ABORT",  col = C_RED},
			],
			sel = {id = "msel", x = 0.0, y = -0.005, txt = "ENG1 OFF ENG2"},
			conds = [
				{id = "mcondL", x = -0.034, y = -0.205, txt = "T700 1"},
				{id = "mcondR", x =  0.034, y = -0.205, txt = "T700 2"},
			],
		}

	static func right_layout() -> Dictionary:
		return {
			w = W_RIGHT, h = H_RIGHT,
			switches = [
				{id = "batt",    x = -0.038, y =  0.235, txt = "BATT",     t0 = "ON",  t1 = "OFF"},
				{id = "mgenL",   x = -0.038, y =  0.135, txt = "GEN #1",   t0 = "ON",  t1 = "OFF"},
				{id = "mgenR",   x =  0.038, y =  0.135, txt = "GEN #2",   t0 = "ON",  t1 = "OFF"},
				{id = "mbeacon", x = -0.038, y =  0.025, txt = "BEACON",   t0 = "ON",  t1 = "OFF"},
				{id = "nav",     x =  0.038, y =  0.025, txt = "NAV LTS",  t0 = "BRT", t1 = "OFF"},
				{id = "ldg",     x = -0.038, y = -0.085, txt = "LDG LT",   t0 = "ON",  t1 = "OFF"},
				{id = "dome",    x =  0.038, y = -0.085, txt = "NVG DOME", t0 = "BRT", t1 = "OFF"},
			],
		}

	static func oh_layout() -> Dictionary:
		return {
			w = W_OH, h = H_OH,
			switches = [
				{id = "mhyd",   x = -0.085, y = 0.0, txt = "HYD BOOST", t0 = "ON",  t1 = "OFF", warn = false},
				{id = "rbrake", x =  0.085, y = 0.0, txt = "ROTOR BRK", t0 = "REL", t1 = "BRK", warn = true},
			],
		}

	func _to_px(x_m: float, y_m: float) -> Vector2:
		return Vector2((_w * 0.5 + x_m) * _ps, (_h * 0.5 - y_m) * _ps)

	func _rect_px(cx_m: float, cy_m: float, w_m: float, h_m: float) -> Rect2:
		var c := _to_px(cx_m, cy_m)
		var sz := Vector2(w_m * _ps, h_m * _ps)
		return Rect2(c - sz * 0.5, sz)

	func _draw_txt(pos: Vector2, txt_s: String, sz: int, col: Color, align := HORIZONTAL_ALIGNMENT_CENTER) -> void:
		var f := font if font != null else ThemeDB.fallback_font
		var w_px := maxf(float(sz) * float(maxi(txt_s.length(), 4)) * 1.15, 160.0)
		var x0 := pos.x
		if align == HORIZONTAL_ALIGNMENT_CENTER:
			x0 -= w_px * 0.5
		elif align == HORIZONTAL_ALIGNMENT_RIGHT:
			x0 -= w_px
		draw_string(f, Vector2(x0, pos.y + float(sz) * 0.34), txt_s, align, w_px, sz, col)

	func _clip_rect_halfplane(rect: Rect2, p0: Vector2, normal_in: Vector2) -> PackedVector2Array:
		var poly: Array[Vector2] = [
			rect.position,
			Vector2(rect.end.x, rect.position.y),
			rect.end,
			Vector2(rect.position.x, rect.end.y),
		]
		var out: Array[Vector2] = []
		for i in poly.size():
			var a: Vector2 = poly[i]
			var b: Vector2 = poly[(i + 1) % poly.size()]
			var da := (a - p0).dot(normal_in)
			var db := (b - p0).dot(normal_in)
			if da >= 0.0:
				out.append(a)
				if db < 0.0:
					out.append(a.lerp(b, da / maxf(1e-6, da - db)))
			elif db >= 0.0:
				out.append(a.lerp(b, (-da) / maxf(1e-6, db - da)))
		return PackedVector2Array(out)

	func _draw_ann_cell(rect: Rect2, label: String, active: bool, col: Color, powered: bool) -> void:
		var bg := col.darkened(0.62) if active else Color("070a0d")
		var brd := col if active else (Color("242b33") if powered else Color("161c22"))
		var fg := col.lightened(0.28) if active else (Color("424c58") if powered else Color("232a32"))
		draw_rect(rect, bg)
		draw_rect(rect, brd, false, 1.4)
		_draw_txt(rect.get_center(), label, maxi(8, int(rect.size.y * 0.42)), fg)

	func _draw_sw_esc(cx_m: float, cy_m: float, label: String, top_t: String, bot_t: String, guarded: bool = false, warn_col: bool = false) -> void:
		var c := _to_px(cx_m, cy_m)
		var bw := (0.036 if guarded else 0.028) * _ps
		var bh := 0.036 * _ps
		var r := Rect2(c - Vector2(bw * 0.5, bh * 0.5), Vector2(bw, bh))
		draw_rect(r, Color("07090c"))
		draw_rect(r, Color("e03428") if (guarded or warn_col) else Color("4a5462"), false, 1.4)
		_draw_txt(Vector2(c.x, r.position.y - 10.0), label, 10, C_AMBER if warn_col else C_STENCIL)
		if top_t != "":
			_draw_txt(Vector2(c.x, r.position.y + 8.0), top_t, 8, C_NVG)
		if bot_t != "":
			_draw_txt(Vector2(c.x, r.end.y - 8.0), bot_t, 8, Color("6e7a86"))

	func _draw_dial(g: Dictionary, val: float, val2: float, has_val2: bool, powered: bool) -> void:
		var c := _to_px(float(g.x), float(g.y))
		var r := float(g.r) * _ps
		draw_circle(c, r * 1.04, C_WELL)
		draw_arc(c, r * 0.98, 0.0, TAU, 40, Color("38404a"), 1.6)
		var o: Dictionary = g.o
		var mn_v := float(o.get("min", 0.0))
		var mx_v := float(o.get("max", 100.0))
		var a0 := float(o.get("a0", -PI * 0.5))
		var a1 := float(o.get("a1", PI * 1.5))
		if o.has("arcs"):
			for arc_def in o.arcs:
				var f0 := clampf((float(arc_def[0]) - mn_v) / maxf(1e-5, mx_v - mn_v), 0.0, 1.0)
				var f1 := clampf((float(arc_def[1]) - mn_v) / maxf(1e-5, mx_v - mn_v), 0.0, 1.0)
				draw_arc(c, r * float(arc_def[3]), lerpf(a0, a1, f0), lerpf(a0, a1, f1), 20, Color(str(arc_def[2])), 2.6)
		var minor_step := float(o.get("mn", 10.0))
		var major_step := float(o.get("maj", 50.0))
		var n_minor := int(round((mx_v - mn_v) / maxf(1e-4, minor_step)))
		for i in range(n_minor + 1):
			var v := mn_v + float(i) * minor_step
			var f := clampf((v - mn_v) / maxf(1e-5, mx_v - mn_v), 0.0, 1.0)
			var a := lerpf(a0, a1, f)
			var is_maj := absf(fmod(v - mn_v + major_step * 0.01, major_step)) < major_step * 0.05
			var dir := Vector2(cos(a), sin(a))
			draw_line(c + dir * (r * (0.72 if is_maj else 0.80)), c + dir * (r * 0.90), C_STENCIL if is_maj else C_STENCIL_DIM, 1.7 if is_maj else 1.0)
		if o.has("lab"):
			var labs: Array = o.lab
			var full_circ := absf(a1 - a0) >= TAU - 0.05
			var denom := float(labs.size()) if full_circ else maxf(1.0, float(labs.size() - 1))
			for i in range(labs.size()):
				var f := float(i) / denom if labs.size() > 1 else 0.0
				var a := lerpf(a0, a1, f)
				var pos := c + Vector2(cos(a), sin(a)) * (r * 0.56)
				_draw_txt(pos, str(labs[i]), maxi(8, int(r * 0.21)), C_STENCIL)
		_draw_txt(c + Vector2(0, -r * 0.24), str(o.get("t", "")), maxi(7, int(r * 0.19)), C_STENCIL_DIM)
		if o.has("t2"):
			_draw_txt(c + Vector2(0, r * 0.36), str(o.t2), maxi(7, int(r * 0.16)), C_STENCIL_DIM)

		if str(g.id) == "alt":
			# Baro Kollsmann window + 1000-ft broad hand + 100-ft pointer
			var kw := Rect2(c.x + r * 0.20, c.y - r * 0.12, r * 0.48, r * 0.22)
			draw_rect(kw, Color("070a0e"))
			draw_rect(kw, Color("485460"), false, 1.0)
			_draw_txt(kw.get_center(), "29.92", maxi(7, int(r * 0.14)), C_STENCIL)
			var fv2 := clampf(fmod(val2, 100.0) / 10.0, 0.0, 1.0)
			var ang2 := lerpf(a0, a1, fv2)
			var dn2 := Vector2(cos(ang2), sin(ang2))
			draw_line(c, c + dn2 * (r * 0.52), C_AMBER, 2.4)

		if has_val2 and str(g.id) != "alt":
			var fv2 := clampf((val2 - mn_v) / maxf(1e-5, mx_v - mn_v), 0.0, 1.0)
			var ang2 := lerpf(a0, a1, fv2)
			var dn2 := Vector2(cos(ang2), sin(ang2))
			var perp2 := Vector2(-dn2.y, dn2.x)
			draw_colored_polygon(PackedVector2Array([
				c - dn2 * (r * 0.14) - perp2 * (r * 0.036),
				c + dn2 * (r * 0.72),
				c - dn2 * (r * 0.14) + perp2 * (r * 0.036),
			]), C_AMBER if powered else Color("6a5020"))

		var fv := clampf((val - mn_v) / maxf(1e-5, mx_v - mn_v), 0.0, 1.0)
		var ang := lerpf(a0, a1, fv)
		var dn := Vector2(cos(ang), sin(ang))
		var perp := Vector2(-dn.y, dn.x)
		draw_colored_polygon(PackedVector2Array([
			c - dn * (r * 0.16) - perp * (r * 0.044),
			c + dn * (r * 0.80),
			c - dn * (r * 0.16) + perp * (r * 0.044),
		]), C_STENCIL if powered else C_STENCIL_DIM)
		draw_circle(c, r * 0.11, Color("1d2228"))
		draw_circle(c, r * 0.05, Color("66707c"))

	func _draw_adi(g: Dictionary, pitch: float, roll: float, powered: bool) -> void:
		var c := _to_px(float(g.x), float(g.y))
		var r := float(g.r) * _ps
		draw_circle(c, r * 1.04, C_WELL)
		draw_arc(c, r * 0.98, 0.0, TAU, 44, Color("38404a"), 1.6)
		var ir := r * 0.88
		draw_circle(c, ir, C_SKY if powered else Color("141e26"))
		var p_eff := pitch if powered else 0.0
		var r_eff := -roll if powered else 0.0
		var up := Vector2(sin(r_eff), -cos(r_eff))
		var rt := Vector2(-up.y, up.x)
		var hor := c - up * clampf(p_eff * ir * 1.45, -ir * 0.72, ir * 0.72)
		var gnd_pts := PackedVector2Array()
		for i in 29:
			var th := lerpf(-0.08, PI + 0.08, float(i) / 28.0)
			var pt := hor + rt * (cos(th) * ir) - up * (sin(th) * ir)
			var dv := pt - c
			if dv.length() > ir:
				pt = c + dv.normalized() * ir
			gnd_pts.append(pt)
		if gnd_pts.size() >= 3:
			draw_colored_polygon(gnd_pts, C_GND if powered else Color("241c15"))
		var hl := hor - rt * ir
		var hr := hor + rt * ir
		if (hl - c).length() > ir:
			hl = c + (hl - c).normalized() * ir
		if (hr - c).length() > ir:
			hr = c + (hr - c).normalized() * ir
		draw_line(hl, hr, C_STENCIL, 2.0)
		for deg in [-15, 15]:
			var off := -up * (deg_to_rad(float(deg)) * 1.45 * ir)
			var lc := hor + off
			if (lc - c).length() < ir * 0.75:
				draw_line(lc - rt * (ir * 0.28), lc + rt * (ir * 0.28), C_STENCIL_DIM, 1.3)
		draw_line(c + Vector2(-ir * 0.42, 0), c + Vector2(-ir * 0.14, 0), C_AMBER, 2.6)
		draw_line(c + Vector2(ir * 0.14, 0), c + Vector2(ir * 0.42, 0), C_AMBER, 2.6)
		draw_arc(c, ir * 0.14, 0.0, PI, 12, C_AMBER, 2.2)
		draw_circle(c, 2.8, C_AMBER)
		draw_arc(c, ir, 0.0, TAU, 36, Color("14181d"), 4.0)
		if not powered:
			var fl := Rect2(c.x - r * 0.42, c.y - r * 0.62, r * 0.36, r * 0.18)
			draw_rect(fl, Color("c82820"))
			_draw_txt(fl.get_center(), "OFF", maxi(7, int(r * 0.14)), C_STENCIL)

	func _draw_dg(g: Dictionary, hdg_deg: float, powered: bool) -> void:
		var c := _to_px(float(g.x), float(g.y))
		var r := float(g.r) * _ps
		draw_circle(c, r * 1.04, C_WELL)
		draw_arc(c, r * 0.98, 0.0, TAU, 44, Color("38404a"), 1.6)
		draw_circle(c, r * 0.88, Color("070a0e"))
		var rot := -deg_to_rad(hdg_deg if powered else 0.0)
		for d in range(0, 360, 15):
			var a := rot + deg_to_rad(float(d)) - PI * 0.5
			var u := Vector2(cos(a), sin(a))
			draw_line(c + u * (r * (0.72 if d % 30 == 0 else 0.78)), c + u * (r * 0.86), C_STENCIL if d % 30 == 0 else C_STENCIL_DIM, 1.6 if d % 30 == 0 else 1.0)
			if d % 30 == 0:
				var lbl: String = {0: "N", 90: "E", 180: "S", 270: "W"}.get(d, str(d / 10))
				_draw_txt(c + u * (r * 0.56), lbl, maxi(7, int(r * 0.20)), C_AMBER if d == 0 else C_STENCIL)
		# Lubber triangle & aircraft silhouette
		draw_colored_polygon(PackedVector2Array([
			c + Vector2(0, -r * 0.88),
			c + Vector2(-4.0, -r * 0.74),
			c + Vector2(4.0, -r * 0.74),
		]), C_AMBER)
		draw_line(c + Vector2(0, -r * 0.30), c + Vector2(0, r * 0.30), C_STENCIL, 2.0)
		draw_line(c + Vector2(-r * 0.26, -r * 0.02), c + Vector2(r * 0.26, -r * 0.02), C_STENCIL, 2.0)
		draw_line(c + Vector2(-r * 0.12, r * 0.22), c + Vector2(r * 0.12, r * 0.22), C_STENCIL, 1.8)


class AH1FrontPanel extends AH1PanelBase:
	var sim_ref: Sim = null

	func _init(s: Sim = null, ps: float = DEF_PS) -> void:
		sim_ref = s
		_ps = ps
		_w = W_FRONT
		_h = H_FRONT

	func _draw() -> void:
		draw_rect(Rect2(Vector2.ZERO, Vector2(_w * _ps, _h * _ps)), C_SUBPANEL)
		if sim_ref == null:
			return
		var F: Sim = sim_ref
		var S: Dictionary = F.S
		var el: bool = bool(S.get("elec", false))
		var lay := front_layout()

		# 1. Top mAnn caution/warning annunciator strip
		var ann_d: Dictionary = lay.ann
		var ann_r := _rect_px(float(ann_d.cx), float(ann_d.cy), float(ann_d.w), float(ann_d.h))
		draw_rect(ann_r, Color("06080b"))
		var apu: Dictionary = S.get("apu", {})
		var cells := [
			["MSTR WARN", C_RED,   bool(S.get("low", false))],
			["RPM LOW",   C_RED,   bool(S.get("low", false))],
			["HYD PRESS", C_RED,   float(S.get("hydP", 0.0)) < 35.0],
			["GEN 1",     C_AMBER, not bool(S.get("genL", false))],
			["GEN 2",     C_AMBER, not bool(S.get("genR", false))],
			["FUEL LOW",  C_AMBER, float(S.get("fuel", 0.0)) < 250.0],
			["APU ON",    C_NVG,   bool(apu.get("on", false))],
			["R-BRAKE",   C_AMBER, bool(S.get("rbrake", false))],
		]
		var cw := ann_r.size.x / float(cells.size())
		for i in cells.size():
			var cr := Rect2(ann_r.position.x + float(i) * cw + 2.0, ann_r.position.y + 2.0, cw - 4.0, ann_r.size.y - 4.0)
			_draw_ann_cell(cr, str(cells[i][0]), el and bool(cells[i][2]), cells[i][1], el)

		# 2. Classic 9 Analog Cobra Dials
		var eu := Sim.euler_yxz(F.q)
		var vb := F.q.inverse() * (F.v - F.wind)
		var ias_kt := maxf(0.0, -vb.z * 1.944)
		var hdg_deg := fposmod(rad_to_deg(-eu.y), 360.0)
		var alt_ft := maxf(0.0, F.p.y * 3.281)
		var vs_kfpm := clampf(F.v.y * 0.19685, -3.0, 3.0)
		var nr := clampf(F.Om / maxf(F.Om0, 0.1) * 100.0, 0.0, 115.0)
		var np_pct := clampf(F.We / maxf(F.Om0, 0.1) * 100.0, 0.0, 115.0)
		var eng: Array = S.get("eng", [{}, {}])
		var e0: Dictionary = eng[0] if eng.size() > 0 else {}
		var e1: Dictionary = eng[1] if eng.size() > 1 else {}
		var ng1 := float(e0.get("ng", 0.0))
		var ng2 := float(e1.get("ng", 0.0))
		var egt1 := float(e0.get("egt", 15.0))
		var egt2 := float(e1.get("egt", 15.0))
		var trq := clampf(F.C.coll * 86.0 + (12.0 if nr > 50.0 else 0.0), 0.0, 115.0)

		for g in lay.gauges:
			var gid := str(g.id)
			match gid:
				"asi":
					_draw_dial(g, ias_kt, 0.0, false, true)
				"dg":
					_draw_dg(g, hdg_deg, el)
				"eng":
					_draw_dial(g, ng1 if el else 0.0, ng2 if el else 0.0, true, el)
				"ai":
					_draw_adi(g, eu.x, eu.z, el)
				"alt":
					_draw_dial(g, fmod(alt_ft, 1000.0) / 100.0, alt_ft / 1000.0, true, true)
				"egt":
					_draw_dial(g, egt1 if el else 100.0, egt2 if el else 100.0, true, el)
				"trq":
					_draw_dial(g, trq if el else 0.0, 0.0, false, el)
				"tach":
					_draw_dial(g, nr, np_pct, true, true)
				"vsi":
					_draw_dial(g, vs_kfpm, 0.0, false, true)

		# 3. Lower-Right Compact NTS / WPN CRT Tactical MFD (mMfdR)
		var mr: Dictionary = lay.mfd_r
		var r_mfd := _rect_px(float(mr.cx), float(mr.cy), float(mr.w), float(mr.h))
		_draw_nts_crt(r_mfd, int(S.get("mfd_r_page", 0)), F)

	func _draw_nts_crt(rect: Rect2, page: int, F: Sim) -> void:
		var S: Dictionary = F.S
		var el := bool(S.get("elec", false))
		draw_rect(rect, C_LCD_BG)
		draw_rect(rect, Color("163622"), false, 2.0)
		if not el:
			draw_rect(rect.grow(-4.0), Color("030705"))
			_draw_txt(rect.get_center(), "NTS CRT OFF", 13, Color("14241a"))
			return

		var pg := posmod(page, 4)
		var inner := Rect2(rect.position + Vector2(6.0, 20.0), rect.size - Vector2(12.0, 38.0))
		draw_rect(Rect2(rect.position + Vector2(3.0, 2.0), Vector2(rect.size.x - 6.0, 16.0)), Color("06160c"))
		draw_rect(Rect2(Vector2(rect.position.x + 3.0, rect.end.y - 16.0), Vector2(rect.size.x - 6.0, 14.0)), Color("06160c"))

		var tabs := ["NTS", "WPN", "ENG", "HSI"]
		for i in tabs.size():
			var tx := lerpf(rect.position.x + rect.size.x * 0.14, rect.position.x + rect.size.x * 0.86, float(i) / 3.0)
			if i == pg:
				draw_rect(Rect2(tx - 18.0, rect.position.y + 2.0, 36.0, 15.0), Color("144426"))
			_draw_txt(Vector2(tx, rect.position.y + 10.0), tabs[i], 9, C_NVG if i == pg else Color("4a9062"))

		var titles := ["NTS-A / FLIR", "WPN / STORES", "T700-401 / ENG", "HSI / NAV"]
		_draw_txt(Vector2(rect.position.x + 8.0, rect.end.y - 8.0), titles[pg], 9, C_NVG, HORIZONTAL_ALIGNMENT_LEFT)
		_draw_txt(Vector2(rect.end.x - 8.0, rect.end.y - 8.0), "NVG" if bool(S.get("dome", false)) else "DAY", 9, C_CYAN, HORIZONTAL_ALIGNMENT_RIGHT)

		match pg:
			0:
				_draw_crt_nts(inner, F)
			1:
				_draw_crt_wpn(inner, F)
			2:
				_draw_crt_eng(inner, F)
			3:
				_draw_crt_hsi(inner, F)

	func _draw_crt_nts(inner: Rect2, F: Sim) -> void:
		draw_rect(inner, Color("020804"))
		draw_rect(inner, Color("18482a"), false, 1.2)
		var c := inner.get_center()
		# FLIR FOV brackets & crosshair reticle
		for sx in [-1.0, 1.0]:
			for sy in [-1.0, 1.0]:
				var pt := c + Vector2(sx * 46.0, sy * 34.0)
				draw_line(pt, pt - Vector2(sx * 14.0, 0.0), C_NVG, 1.8)
				draw_line(pt, pt - Vector2(0.0, sy * 12.0), C_NVG, 1.8)
		draw_line(c + Vector2(-24, 0), c + Vector2(-7, 0), C_NVG, 1.5)
		draw_line(c + Vector2(7, 0), c + Vector2(24, 0), C_NVG, 1.5)
		draw_line(c + Vector2(0, -20), c + Vector2(0, -7), C_NVG, 1.5)
		draw_line(c + Vector2(0, 7), c + Vector2(0, 20), C_NVG, 1.5)
		draw_circle(c, 5.0, C_NVG, false, 1.2)
		var vb := F.q.inverse() * (F.v - F.wind)
		var ias_kt := maxf(0.0, -vb.z * 1.944)
		var agl_ft := maxf(0.0, F.agl * 3.281)
		_draw_txt(Vector2(inner.position.x + 8.0, inner.position.y + 13.0), "FLIR WFOV", 9, C_NVG, HORIZONTAL_ALIGNMENT_LEFT)
		_draw_txt(Vector2(inner.end.x - 8.0, inner.position.y + 13.0), "LSR 1688", 9, C_AMBER, HORIZONTAL_ALIGNMENT_RIGHT)
		_draw_txt(Vector2(inner.position.x + 8.0, inner.end.y - 11.0), "IAS %dKT  AGL %dFT" % [roundi(ias_kt), roundi(agl_ft)], 9, C_NVG, HORIZONTAL_ALIGNMENT_LEFT)
		_draw_txt(Vector2(inner.end.x - 8.0, inner.end.y - 11.0), "20MM RDY", 9, C_CYAN, HORIZONTAL_ALIGNMENT_RIGHT)

	func _draw_crt_wpn(inner: Rect2, _F: Sim) -> void:
		draw_rect(inner, Color("020804"))
		draw_rect(inner, Color("18482a"), false, 1.2)
		var c := inner.get_center()
		_draw_txt(Vector2(c.x, inner.position.y + 13.0), "AH-1W STORES MGMT", 9, C_NVG)
		# Stub wing line + 4 pylons
		draw_line(Vector2(c.x - 86.0, c.y - 12.0), Vector2(c.x + 86.0, c.y - 12.0), C_NVG, 2.2)
		draw_rect(Rect2(c.x - 14.0, c.y - 26.0, 28.0, 28.0), Color("0a2414"))
		draw_rect(Rect2(c.x - 14.0, c.y - 26.0, 28.0, 28.0), C_NVG, false, 1.4)
		var pylons := [
			[-74.0, "HFx4", C_NVG],
			[-38.0, "RK19", C_AMBER],
			[ 38.0, "RK19", C_AMBER],
			[ 74.0, "HFx4", C_NVG],
		]
		for p in pylons:
			var px := c.x + float(p[0])
			draw_line(Vector2(px, c.y - 12.0), Vector2(px, c.y + 8.0), C_NVG, 1.8)
			draw_rect(Rect2(px - 16.0, c.y + 10.0, 32.0, 20.0), Color("071c10"))
			draw_rect(Rect2(px - 16.0, c.y + 10.0, 32.0, 20.0), p[2], false, 1.2)
			_draw_txt(Vector2(px, c.y + 20.0), str(p[1]), 8, p[2])
		_draw_txt(Vector2(c.x, inner.end.y - 12.0), "M197 20MM: 750   HYDRA: 38   AGM-114: 8", 8, C_NVG)

	func _draw_crt_eng(inner: Rect2, F: Sim) -> void:
		draw_rect(inner, Color("020804"))
		draw_rect(inner, Color("18482a"), false, 1.2)
		var S: Dictionary = F.S
		var eng: Array = S.get("eng", [{}, {}])
		var e0: Dictionary = eng[0] if eng.size() > 0 else {}
		var e1: Dictionary = eng[1] if eng.size() > 1 else {}
		var nr := clampf(F.Om / maxf(F.Om0, 0.1) * 100.0, 0.0, 115.0)
		var trq := clampf(F.C.coll * 86.0 + (12.0 if nr > 50.0 else 0.0), 0.0, 115.0)
		var cols := [
			["NG1", float(e0.get("ng", 0.0)), 105.0, C_NVG],
			["NG2", float(e1.get("ng", 0.0)), 105.0, C_NVG],
			["TG1", float(e0.get("egt", 15.0)), 1000.0, C_AMBER],
			["TG2", float(e1.get("egt", 15.0)), 1000.0, C_AMBER],
			["TRQ", trq, 110.0, C_RED if trq > 98.0 else C_NVG],
			["NR",  nr,  110.0, C_RED if bool(S.get("low", false)) else C_NVG],
		]
		var bw := (inner.size.x - 16.0) / float(cols.size())
		var bar_top := inner.position.y + 18.0
		var bar_h := inner.size.y - 54.0
		for i in cols.size():
			var bx := inner.position.x + 8.0 + float(i) * bw + 4.0
			var w := bw - 8.0
			draw_rect(Rect2(bx, bar_top, w, bar_h), Color("07180e"))
			draw_rect(Rect2(bx, bar_top, w, bar_h), Color("1d4a2e"), false, 1.0)
			var fh := bar_h * clampf(float(cols[i][1]) / float(cols[i][2]), 0.0, 1.0)
			draw_rect(Rect2(bx + 2.0, bar_top + bar_h - fh, w - 4.0, fh), cols[i][3])
			_draw_txt(Vector2(bx + w * 0.5, bar_top - 7.0), str(cols[i][0]), 8, C_STENCIL_DIM)
			_draw_txt(Vector2(bx + w * 0.5, bar_top + bar_h + 10.0), "%d" % roundi(float(cols[i][1])), 8, cols[i][3])
		_draw_txt(Vector2(inner.position.x + 8.0, inner.end.y - 9.0), "HYD %d  FUEL %d" % [roundi(float(S.get("hydP", 0.0))), roundi(float(S.get("fuel", 0.0)))], 8, C_CYAN, HORIZONTAL_ALIGNMENT_LEFT)

	func _draw_crt_hsi(inner: Rect2, F: Sim) -> void:
		draw_rect(inner, Color("020804"))
		draw_rect(inner, Color("18482a"), false, 1.2)
		var eu := Sim.euler_yxz(F.q)
		var hdg := fposmod(rad_to_deg(-eu.y), 360.0)
		var c := inner.get_center() + Vector2(0, 4.0)
		var r := minf(inner.size.x, inner.size.y) * 0.36
		draw_arc(c, r, 0.0, TAU, 40, C_NVG, 1.5)
		var rot := -deg_to_rad(hdg)
		for d in range(0, 360, 30):
			var a := rot + deg_to_rad(float(d)) - PI * 0.5
			var u := Vector2(cos(a), sin(a))
			draw_line(c + u * (r * 0.80), c + u * r, C_NVG, 1.5)
			var lbl: String = {0: "N", 90: "E", 180: "S", 270: "W"}.get(d, str(d / 10))
			_draw_txt(c + u * (r * 0.62), lbl, 8, C_AMBER if d == 0 else C_NVG)
		draw_line(c + Vector2(0, -10), c + Vector2(0, 10), C_STENCIL, 1.8)
		draw_line(c + Vector2(-9, 0), c + Vector2(9, 0), C_STENCIL, 1.8)
		var vb := F.q.inverse() * (F.v - F.wind)
		_draw_txt(Vector2(inner.position.x + 8.0, inner.position.y + 12.0), "HDG %03d°" % (roundi(hdg) % 360), 9, C_NVG, HORIZONTAL_ALIGNMENT_LEFT)
		_draw_txt(Vector2(inner.end.x - 8.0, inner.position.y + 12.0), "GS %dKT" % roundi(maxf(0.0, Vector2(vb.x, vb.z).length() * 1.944)), 9, C_CYAN, HORIZONTAL_ALIGNMENT_RIGHT)


class AH1LeftConsole extends AH1PanelBase:
	var sim_ref: Sim = null

	func _init(s: Sim = null, ps: float = DEF_PS) -> void:
		sim_ref = s
		_ps = ps
		_w = W_LEFT
		_h = H_LEFT

	func _draw() -> void:
		draw_rect(Rect2(Vector2.ZERO, Vector2(_w * _ps, _h * _ps)), C_SUBPANEL)
		if sim_ref == null:
			return
		var S: Dictionary = sim_ref.S
		var el := bool(S.get("elec", false))
		var lay := left_layout()

		_draw_txt(_to_px(0.0, 0.294), "FUEL / ENG SYS", 11, C_STENCIL)
		_draw_txt(_to_px(0.0, 0.110), "APU / T700 START", 11, C_STENCIL)
		_draw_txt(_to_px(0.0, -0.114), "THROT 1    2", 11, C_AMBER)
		_draw_txt(_to_px(0.0, -0.280), "FLY / IDLE / OFF", 10, C_STENCIL_DIM)

		for sw in lay.switches:
			_draw_sw_esc(float(sw.x), float(sw.y), str(sw.txt), str(sw.t0), str(sw.t1), bool(sw.guarded), bool(sw.guarded))

		for b in lay.buttons:
			var r := _rect_px(float(b.x), float(b.y), 0.028, 0.024)
			draw_rect(r, Color("070a0d"))
			draw_rect(r, b.col, false, 1.2)
			_draw_txt(_to_px(float(b.x), float(b.y) + 0.021), str(b.txt), 9, b.col)

		var sel_idx := clampi(int(S.get("sel", 0)), 0, 1)
		_draw_txt(_to_px(0.0, 0.025), "ENG 1   SEL   ENG 2", 9, C_STENCIL)
		_draw_txt(_to_px(0.0, -0.032), "ACT: ENG %d" % (sel_idx + 1), 9, C_NVG if el else C_STENCIL_DIM)

		# Condition lever gate ticks
		for cd in lay.conds:
			var cx := float(cd.x)
			var cy := float(cd.y)
			var gr := _rect_px(cx, cy, 0.018, 0.108)
			draw_rect(gr, C_WELL)
			draw_rect(gr, Color("4a5462"), false, 1.2)
			_draw_txt(_to_px(cx, cy + 0.068), str(cd.txt), 9, C_STENCIL)

		var apu: Dictionary = S.get("apu", {})
		var fcock: Array = S.get("fcock", [false, false])
		var flags := [
			["APU", bool(apu.get("on", false)), C_NVG],
			["BST", bool(S.get("svc", false)), C_NVG],
			["XFR", bool(S.get("pL", false)), C_NVG],
			["FC1", bool(fcock[0]), C_AMBER],
			["FC2", bool(fcock[1]), C_AMBER],
		]
		for i in flags.size():
			var fx := lerpf(-0.056, 0.056, float(i) / 4.0)
			var fr := _rect_px(fx, -0.304, 0.024, 0.018)
			_draw_ann_cell(fr, str(flags[i][0]), el and bool(flags[i][1]), flags[i][2], el)


class AH1RightConsole extends AH1PanelBase:
	var sim_ref: Sim = null

	func _init(s: Sim = null, ps: float = DEF_PS) -> void:
		sim_ref = s
		_ps = ps
		_w = W_RIGHT
		_h = H_RIGHT

	func _draw() -> void:
		draw_rect(Rect2(Vector2.ZERO, Vector2(_w * _ps, _h * _ps)), C_SUBPANEL)
		if sim_ref == null:
			return
		var S: Dictionary = sim_ref.S
		var el := bool(S.get("elec", false))
		var batt := bool(S.get("batt", false))
		var lay := right_layout()

		_draw_txt(_to_px(0.0, 0.294), "DC / AC POWER", 11, C_STENCIL)
		_draw_txt(_to_px(0.0, 0.090), "EXT / NVG LTS", 11, C_STENCIL)
		_draw_txt(_to_px(0.0, -0.145), "ARC-210 / ICS", 11, C_STENCIL_DIM)

		for sw in lay.switches:
			_draw_sw_esc(float(sw.x), float(sw.y), str(sw.txt), str(sw.t0), str(sw.t1), false, false)

		var volts := float(S.get("volts", 0.0))
		if volts <= 0.1:
			volts = 28.2 if (el and (bool(S.get("genL", false)) or bool(S.get("genR", false)))) else (24.4 if batt else 0.0)
		var vr := _rect_px(0.036, 0.205, 0.056, 0.024)
		draw_rect(vr, C_WELL)
		draw_rect(vr, Color("384450"), false, 1.2)
		_draw_txt(vr.get_center(), "%.1fV" % volts, 10, C_NVG if (el or batt) else Color("2b3630"))

		var flags := [
			["BATT", batt, C_NVG],
			["GEN1", el and bool(S.get("genL", false)), C_NVG],
			["GEN2", el and bool(S.get("genR", false)), C_NVG],
			["BCN",  el and bool(S.get("beacon", false)), C_AMBER],
			["LDG",  el and bool(S.get("ldg", false)), C_CYAN],
		]
		for i in flags.size():
			var fx := lerpf(-0.056, 0.056, float(i) / 4.0)
			var fr := _rect_px(fx, -0.304, 0.024, 0.018)
			_draw_ann_cell(fr, str(flags[i][0]), bool(flags[i][1]), flags[i][2], el or batt)


class AH1OverheadPanel extends AH1PanelBase:
	var sim_ref: Sim = null

	func _init(s: Sim = null, ps: float = DEF_PS) -> void:
		sim_ref = s
		_ps = ps
		_w = W_OH
		_h = H_OH

	func _draw() -> void:
		draw_rect(Rect2(Vector2.ZERO, Vector2(_w * _ps, _h * _ps)), C_SUBPANEL)
		if sim_ref == null:
			return
		var S: Dictionary = sim_ref.S
		var el := bool(S.get("elec", false))
		var lay := oh_layout()
		_draw_txt(_to_px(0.0, 0.044), "HYDRAULIC BOOST / ROTOR BRAKE", 11, C_STENCIL)
		for sw in lay.switches:
			_draw_sw_esc(float(sw.x), float(sw.y), str(sw.txt), str(sw.t0), str(sw.t1), false, bool(sw.warn))
		var hyd_r := _rect_px(-0.085, -0.042, 0.068, 0.018)
		var rb_r := _rect_px(0.085, -0.042, 0.068, 0.018)
		_draw_ann_cell(hyd_r, "HYD %d" % roundi(float(S.get("hydP", 0.0))), el and bool(S.get("hyd", false)), C_NVG, el)
		_draw_ann_cell(rb_r, "R-BRK", el and bool(S.get("rbrake", false)), C_RED, el)
