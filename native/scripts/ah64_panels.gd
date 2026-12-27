class_name AH64Panels
## High-resolution 2D SubViewport panel drawers & coordinate layouts for the Boeing AH-64D Apache Longbow.
## Uses 4 UPDATE_ONCE SubViewports (front, left, right, oh) paired with west_glass_panel.gdshader.
## Features dual green-phosphor 4-page MPDs (FLT/TSD/ENG/FCR), top EUFD, mAnn, 3 standby dials,
## left fuel/APU/start/power-lever console, right electrical/lighting/KU panel, and overhead hyd/rbrake.

const COLOR_CHARCOAL := Color("1e2228")
const COLOR_SUBPANEL := Color("111418")
const COLOR_WELL := Color("040608")
const COLOR_LCD_BG := Color("030906")
const COLOR_STENCIL := Color("eef3f6")
const COLOR_STENCIL_DIM := Color("9aa8b4")
const COLOR_NVG_GREEN := Color("3ee07a")
const COLOR_AMBER := Color("ffae2b")
const COLOR_RED := Color("ff3b2f")
const COLOR_CYAN := Color("5ec8ff")

const DEFAULT_PS := 1600.0
const FRONT_W := 0.66
const FRONT_H := 0.34
const LEFT_W := 0.21
const LEFT_H := 0.80
const RIGHT_W := 0.21
const RIGHT_H := 0.80
const OH_W := 0.36
const OH_H := 0.14

const MFD_PAGE_NAMES := ["FLT / IHADSS", "TSD / NAV", "ENG / T700", "FCR / WPN"]


static func front_layout() -> Dictionary:
	return AH64PanelBase.front_layout()


static func left_layout() -> Dictionary:
	return AH64PanelBase.left_layout()


static func right_layout() -> Dictionary:
	return AH64PanelBase.right_layout()


static func oh_layout() -> Dictionary:
	return AH64PanelBase.oh_layout()


class AH64PanelBase extends Gauges:
	const C_SUBPANEL := Color("111418")
	const C_WELL := Color("040608")
	const C_LCD_BG := Color("030906")
	const C_STENCIL := Color("eef3f6")
	const C_STENCIL_DIM := Color("9aa8b4")
	const C_NVG := Color("3ee07a")
	const C_NVG_DIM := Color("1c6e3d")
	const C_AMBER := Color("ffae2b")
	const C_RED := Color("ff3b2f")
	const C_CYAN := Color("5ec8ff")
	const C_SKY := Color("184c73")
	const C_GND := Color("4f361e")

	const DEF_PS := 1600.0
	const W_FRONT := 0.66
	const H_FRONT := 0.34
	const W_LEFT := 0.21
	const H_LEFT := 0.80
	const W_RIGHT := 0.21
	const H_RIGHT := 0.80
	const W_OH := 0.36
	const H_OH := 0.14

	var _ps: float = DEF_PS
	var _w: float = W_FRONT
	var _h: float = H_FRONT

	static func front_layout() -> Dictionary:
		var P := PI
		return {
			w = W_FRONT, h = H_FRONT,
			mfd_l = {id = "mMfdL", cx = -0.200, cy = -0.030, w = 0.146, h = 0.146},
			mfd_r = {id = "mMfdR", cx =  0.200, cy = -0.030, w = 0.146, h = 0.146},
			eufd  = {id = "eufd",  cx =  0.000, cy =  0.114, w = 0.220, h = 0.052},
			ann   = {id = "mAnn",  cx = -0.205, cy =  0.114, w = 0.128, h = 0.038},
			standby = [
				{id = "ai",  x =  0.000, y =  0.020, r = 0.036, o = {t = "STBY AI"}},
				{id = "asi", x = -0.050, y = -0.068, r = 0.032, o = {
					min = 0, max = 200, a0 = -0.5 * P + 0.30, a1 = 1.5 * P - 0.30,
					maj = 40, mn = 10, lab = [0, 40, 80, 120, 160, 200],
					arcs = [[158, 200, "#e03428", 0.86]], t = "ASI", t2 = "KTS"
				}},
				{id = "alt", x =  0.050, y = -0.068, r = 0.032, o = {
					min = 0, max = 10, a0 = -0.5 * P, a1 = 1.5 * P,
					maj = 1, mn = 0.2, lab = [0, 2, 4, 6, 8],
					t = "ALT", t2 = "100FT"
				}},
			],
		}

	static func left_layout() -> Dictionary:
		return {
			w = W_LEFT, h = H_LEFT,
			switches = [
				{id = "msvc",  x = -0.052, y = 0.275, txt = "SVC",    t0 = "ON",   t1 = "OFF"},
				{id = "mpL",   x =  0.048, y = 0.275, txt = "PWR L",  t0 = "ON",   t1 = "OFF"},
				{id = "mfcL",  x = -0.052, y = 0.185, txt = "FUEL 1", t0 = "OPEN", t1 = "SHUT", guarded = true},
				{id = "mfcR",  x =  0.048, y = 0.185, txt = "FUEL 2", t0 = "OPEN", t1 = "SHUT", guarded = true},
			],
			buttons = [
				{id = "mapuS",  x = -0.052, y =  0.075, txt = "APU ST"},
				{id = "mapuX",  x =  0.048, y =  0.075, txt = "APU OFF"},
				{id = "mstart", x = -0.052, y = -0.025, txt = "START"},
				{id = "mabort", x =  0.048, y = -0.025, txt = "ABORT"},
			],
			sel = {id = "msel", x = 0.0, y = 0.025, txt = "ENG SEL"},
			conds = [
				{id = "mcondL", x = -0.046, y = -0.185, txt = "PWR 1"},
				{id = "mcondR", x =  0.046, y = -0.185, txt = "PWR 2"},
			],
		}

	static func right_layout() -> Dictionary:
		return {
			w = W_RIGHT, h = H_RIGHT,
			pbrake = {id = "mpbrake", x = -0.045, y = 0.345, txt = "P BRK"},
			ku = {cx = 0.0, cy = -0.145, w = 0.145, h = 0.044},
			switches = [
				{id = "batt",    x = -0.052, y = 0.260, txt = "BATT"},
				{id = "mgenL",   x = -0.052, y = 0.185, txt = "GEN 1"},
				{id = "mgenR",   x =  0.048, y = 0.185, txt = "GEN 2"},
				{id = "mbeacon", x = -0.052, y = 0.105, txt = "BEACON"},
				{id = "nav",     x =  0.048, y = 0.105, txt = "NAV LT"},
				{id = "ldg",     x = -0.052, y = 0.035, txt = "LDG LT"},
				{id = "dome",    x =  0.048, y = 0.035, txt = "NVG"},
			],
		}

	static func oh_layout() -> Dictionary:
		return {
			w = W_OH, h = H_OH,
			mhyd = {id = "mhyd", x = -0.095, y = -0.006, txt = "HYD OVRD"},
			rbrake = {id = "rbrake", x = 0.095, y = 0.004, txt = "RTR BRK"},
		}

	func _to_px(x_m: float, y_m: float) -> Vector2:
		return Vector2((_w * 0.5 + x_m) * _ps, (_h * 0.5 - y_m) * _ps)

	func _rect_px(cx_m: float, cy_m: float, w_m: float, h_m: float) -> Rect2:
		var c := _to_px(cx_m, cy_m)
		var sz := Vector2(w_m * _ps, h_m * _ps)
		return Rect2(c - sz * 0.5, sz)

	func _draw_txt(pos: Vector2, txt_s: String, sz: int, col: Color, align := HORIZONTAL_ALIGNMENT_CENTER) -> void:
		var f := font if font != null else ThemeDB.fallback_font
		var w_px := maxf(float(sz) * float(maxi(txt_s.length(), 4)) * 1.15, 180.0)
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

	func _draw_ann_cell(rect: Rect2, label: String, active: bool, col: Color) -> void:
		var bg := col.darkened(0.62) if active else Color("060908")
		var brd := col if active else Color("1d2621")
		var fg := col.lightened(0.28) if active else Color("334038")
		draw_rect(rect, bg)
		draw_rect(rect, brd, false, 1.3)
		_draw_txt(rect.get_center(), label, maxi(8, int(rect.size.y * 0.42)), fg)

	func _draw_sw_esc(cx_m: float, cy_m: float, label: String, top_t: String, bot_t: String, guarded: bool = false) -> void:
		var c := _to_px(cx_m, cy_m)
		var bw := (0.034 if guarded else 0.026) * _ps
		var bh := 0.034 * _ps
		var r := Rect2(c - Vector2(bw * 0.5, bh * 0.5), Vector2(bw, bh))
		draw_rect(r, Color("07090c"))
		draw_rect(r, Color("d8aa22") if guarded else Color("424b56"), false, 1.3)
		_draw_txt(Vector2(c.x, r.position.y - 10.0), label, 11, C_STENCIL)
		if top_t != "":
			_draw_txt(Vector2(c.x, r.position.y + 8.0), top_t, 8, C_STENCIL_DIM)
		if bot_t != "":
			_draw_txt(Vector2(c.x, r.end.y - 8.0), bot_t, 8, Color("6e7a86"))

	func _draw_dial(g: Dictionary, val: float, powered: bool, eu: Vector3 = Vector3.ZERO) -> void:
		var c := _to_px(float(g.x), float(g.y))
		var r := float(g.r) * _ps
		draw_circle(c, r * 1.04, C_WELL)
		draw_arc(c, r * 0.98, 0.0, TAU, 40, Color("38404a"), 1.6)
		var o: Dictionary = g.o
		if str(g.id) == "ai":
			_draw_standby_ai(c, r, powered, eu)
			return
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
			draw_line(c + dir * (r * (0.72 if is_maj else 0.80)), c + dir * (r * 0.90), C_STENCIL if is_maj else C_STENCIL_DIM, 1.8 if is_maj else 1.0)
		if o.has("lab"):
			var labs: Array = o.lab
			var full_circ := absf(a1 - a0) >= TAU - 0.05
			var denom := float(labs.size()) if full_circ else maxf(1.0, float(labs.size() - 1))
			for i in range(labs.size()):
				var f := float(i) / denom if labs.size() > 1 else 0.0
				var a := lerpf(a0, a1, f)
				var pos := c + Vector2(cos(a), sin(a)) * (r * 0.56)
				_draw_txt(pos, str(labs[i]), maxi(8, int(r * 0.22)), C_STENCIL)
		_draw_txt(c + Vector2(0, -r * 0.22), str(o.get("t", "")), maxi(7, int(r * 0.20)), C_STENCIL_DIM)
		if o.has("t2"):
			_draw_txt(c + Vector2(0, r * 0.36), str(o.t2), maxi(7, int(r * 0.16)), C_STENCIL_DIM)
		var fv := clampf((val - mn_v) / maxf(1e-5, mx_v - mn_v), 0.0, 1.0)
		var ang := lerpf(a0, a1, fv)
		var dn := Vector2(cos(ang), sin(ang))
		var perp := Vector2(-dn.y, dn.x)
		draw_colored_polygon(PackedVector2Array([
			c - dn * (r * 0.16) - perp * (r * 0.045),
			c + dn * (r * 0.80),
			c - dn * (r * 0.16) + perp * (r * 0.045),
		]), C_STENCIL if powered else C_STENCIL_DIM)
		if str(g.id) == "alt":
			var fv2 := clampf(fmod(val, 100.0) / 10.0, 0.0, 1.0)
			var ang2 := lerpf(a0, a1, fv2)
			var dn2 := Vector2(cos(ang2), sin(ang2))
			draw_line(c, c + dn2 * (r * 0.50), C_AMBER, 2.0)
		draw_circle(c, r * 0.11, Color("1d2228"))
		draw_circle(c, r * 0.05, Color("66707c"))

	func _draw_standby_ai(c: Vector2, r: float, powered: bool, eu: Vector3) -> void:
		draw_circle(c, r * 0.90, C_SKY if powered else Color("141d24"))
		var pitch := eu.x if powered else 0.08
		var roll := -eu.z if powered else 0.12
		var pitch_px := clampf(pitch * 1.4, -0.7, 0.7) * r * 0.75
		var up := Vector2(sin(roll), -cos(roll))
		var right := Vector2(cos(roll), sin(roll))
		var mid := c - up * pitch_px
		var gnd_pts := PackedVector2Array()
		for i in range(25):
			var th := lerpf(-0.1, PI + 0.1, float(i) / 24.0)
			var p := mid + right * (cos(th) * r * 0.88) - up * (sin(th) * r * 0.88)
			var dv := p - c
			if dv.length() > r * 0.88:
				p = c + dv.normalized() * (r * 0.88)
			gnd_pts.append(p)
		if gnd_pts.size() >= 3:
			draw_colored_polygon(gnd_pts, C_GND if powered else Color("282018"))
		draw_line(mid - right * (r * 0.82), mid + right * (r * 0.82), C_STENCIL, 1.8)
		for deg in [-15, 15]:
			var off := -up * (deg_to_rad(float(deg)) * 1.4 * r * 0.75)
			draw_line(mid + off - right * (r * 0.25), mid + off + right * (r * 0.25), C_STENCIL_DIM, 1.3)
		draw_line(c + Vector2(-r * 0.42, 0), c + Vector2(-r * 0.14, 0), C_AMBER, 2.5)
		draw_line(c + Vector2(r * 0.14, 0), c + Vector2(r * 0.42, 0), C_AMBER, 2.5)
		draw_arc(c, r * 0.14, 0.0, PI, 12, C_AMBER, 2.2)
		draw_circle(c, 2.8, C_AMBER)
		draw_arc(c, r * 0.90, 0.0, TAU, 36, Color("14181d"), 4.5)
		if not powered:
			draw_rect(Rect2(c + Vector2(-r * 0.36, -r * 0.62), Vector2(r * 0.72, r * 0.24)), C_RED)
			_draw_txt(c + Vector2(0, -r * 0.50), "OFF", maxi(7, int(r * 0.18)), C_STENCIL)


class AH64FrontPanel extends AH64PanelBase:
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
		var eu := Sim.euler_yxz(F.q)
		var layout := front_layout()

		# 1. Top-left Master Caution/Warning Annunciator Matrix (mAnn)
		var ann_d: Dictionary = layout.ann
		var ann_r := _rect_px(float(ann_d.cx), float(ann_d.cy), float(ann_d.w), float(ann_d.h))
		draw_rect(ann_r.grow(1.5), Color("060807"))
		var eng: Array = S.get("eng", [{}, {}])
		var e0: Dictionary = eng[0] if eng.size() > 0 else {}
		var e1: Dictionary = eng[1] if eng.size() > 1 else {}
		var fcock: Array = S.get("fcock", [false, false])
		var cells := [
			["MSTR WARN", C_RED,   bool(S.get("low", false))],
			["MSTR CAUT", C_AMBER, bool(S.get("rbrake", false)) or bool(S.get("pbrake", false))],
			["LOW RPM",   C_RED,   bool(S.get("low", false))],
			["HYD LOW",   C_RED,   float(S.get("hydP", 0.0)) < 30.0],
			["ENG 1 OUT", C_AMBER, bool(fcock[0]) and float(e0.get("ng", 0.0)) < 25.0],
			["ENG 2 OUT", C_AMBER, bool(fcock[1]) and float(e1.get("ng", 0.0)) < 25.0],
		]
		var cols := 3
		var rows := 2
		var cw := ann_r.size.x / float(cols)
		var ch := ann_r.size.y / float(rows)
		for i in cells.size():
			var ci := i % cols
			var ri := i / cols
			var cr := Rect2(ann_r.position.x + float(ci) * cw + 2.0, ann_r.position.y + float(ri) * ch + 2.0, cw - 4.0, ch - 4.0)
			_draw_ann_cell(cr, str(cells[i][0]), el and bool(cells[i][2]), cells[i][1])

		# 2. Top-Center Enhanced Up-Front Display (EUFD)
		var eufd_d: Dictionary = layout.eufd
		var eufd_r := _rect_px(float(eufd_d.cx), float(eufd_d.cy), float(eufd_d.w), float(eufd_d.h))
		_draw_eufd(eufd_r, F)

		# 3. Dual Green-Phosphor MPDs (L-MPD, R-MPD)
		var r_l := _rect_px(float(layout.mfd_l.cx), float(layout.mfd_l.cy), float(layout.mfd_l.w), float(layout.mfd_l.h))
		var r_r := _rect_px(float(layout.mfd_r.cx), float(layout.mfd_r.cy), float(layout.mfd_r.w), float(layout.mfd_r.h))
		_draw_mpd(r_l, int(S.get("mfd_l_page", 0)), F, "L-MPD")
		_draw_mpd(r_r, int(S.get("mfd_r_page", 1)), F, "R-MPD")

		# 4. 3 Standby Dials (ai, asi, alt)
		var vb := F.q.inverse() * (F.v - F.wind)
		var ias_kt := maxf(0.0, -vb.z * 1.944)
		var alt_ft := maxf(0.0, F.p.y * 3.281)
		for g in layout.standby:
			var gid := str(g.id)
			var val := 0.0
			if gid == "asi":
				val = ias_kt
			elif gid == "alt":
				val = fmod(alt_ft, 1000.0) / 100.0
			_draw_dial(g, val, el if gid == "ai" else true, eu)

	func _draw_eufd(rect: Rect2, F: Sim) -> void:
		var S: Dictionary = F.S
		var el := bool(S.get("elec", false))
		draw_rect(rect, C_LCD_BG)
		draw_rect(rect, Color("142a1b"), false, 1.5)
		if not el:
			_draw_txt(rect.get_center(), "EUFD OFF", 11, Color("13261a"))
			return
		var apu: Dictionary = S.get("apu", {})
		var wca := "RTR BRK" if bool(S.get("rbrake", false)) else ("LOW RPM" if bool(S.get("low", false)) else ("PARK BRK" if bool(S.get("pbrake", false)) else "SYSTEMS NORM"))
		var wca_col := C_AMBER if (bool(S.get("rbrake", false)) or bool(S.get("low", false))) else C_NVG
		var apu_s := "APU:RUN" if bool(apu.get("on", false)) else ("APU:ST" if bool(apu.get("start", false)) else "APU:OFF")
		var fuel_lb := roundi(float(S.get("fuel", 0.0)) * 2.2046)
		var row_y0 := rect.position.y + 15.0
		var row_y1 := rect.position.y + 37.0
		var row_y2 := rect.position.y + 59.0
		_draw_txt(Vector2(rect.position.x + 10.0, row_y0), wca, 10, wca_col, HORIZONTAL_ALIGNMENT_LEFT)
		_draw_txt(Vector2(rect.position.x + 10.0, row_y1), "%s   HYD:%d BAR" % [apu_s, roundi(float(S.get("hydP", 0.0)))], 10, C_NVG, HORIZONTAL_ALIGNMENT_LEFT)
		_draw_txt(Vector2(rect.position.x + 10.0, row_y2), "FUEL:%04d LB  DC:%.1fV" % [fuel_lb, float(S.get("volts", 0.0))], 10, C_NVG, HORIZONTAL_ALIGNMENT_LEFT)
		_draw_txt(Vector2(rect.end.x - 10.0, row_y0), "VHF 122.85", 10, C_NVG, HORIZONTAL_ALIGNMENT_RIGHT)
		_draw_txt(Vector2(rect.end.x - 10.0, row_y1), "UHF 255.00", 10, C_NVG, HORIZONTAL_ALIGNMENT_RIGHT)
		_draw_txt(Vector2(rect.end.x - 10.0, row_y2), "XPDR  1200", 10, C_NVG, HORIZONTAL_ALIGNMENT_RIGHT)

	func _draw_mpd(rect: Rect2, page: int, F: Sim, slot_tag: String) -> void:
		var S: Dictionary = F.S
		var el := bool(S.get("elec", false))
		draw_rect(rect, C_LCD_BG)
		draw_rect(rect, Color("142b1c"), false, 1.8)
		if not el:
			draw_rect(rect.grow(-4.0), Color("020604"))
			_draw_txt(rect.get_center(), "MPD OFF", 13, Color("13261a"))
			return

		var pg := posmod(page, 4)
		var inner := Rect2(rect.position + Vector2(6.0, 20.0), rect.size - Vector2(12.0, 38.0))
		draw_rect(Rect2(rect.position + Vector2(3.0, 2.0), Vector2(rect.size.x - 6.0, 16.0)), Color("06140b"))
		draw_rect(Rect2(Vector2(rect.position.x + 3.0, rect.end.y - 17.0), Vector2(rect.size.x - 6.0, 15.0)), Color("06140b"))

		var tabs := ["FLT", "TSD", "ENG", "FCR"]
		for i in tabs.size():
			var tx := lerpf(rect.position.x + rect.size.x * 0.16, rect.position.x + rect.size.x * 0.62, float(i) / 3.0)
			if i == pg:
				draw_rect(Rect2(tx - 16.0, rect.position.y + 2.0, 32.0, 15.0), Color("124424"))
			_draw_txt(Vector2(tx, rect.position.y + 10.0), tabs[i], 9, C_NVG if i == pg else Color("2a7a47"))
		_draw_txt(Vector2(rect.end.x - 8.0, rect.position.y + 10.0), "%s · IHADSS" % slot_tag, 8, C_NVG, HORIZONTAL_ALIGNMENT_RIGHT)

		var bot_osb := ["FCR", "WPN", "TSD", "FLT", "ENG", "VID"]
		for k in bot_osb.size():
			var bx := rect.position.x + (float(k) + 0.5) * (rect.size.x / float(bot_osb.size()))
			_draw_txt(Vector2(bx, rect.end.y - 9.0), bot_osb[k], 8, Color("2e8f51"))

		match pg:
			0:
				_draw_mpd_flt(inner, F)
			1:
				_draw_mpd_tsd(inner, F)
			2:
				_draw_mpd_eng(inner, F)
			3:
				_draw_mpd_fcr(inner, F)

	func _draw_mpd_flt(inner: Rect2, F: Sim) -> void:
		var S: Dictionary = F.S
		var eu := Sim.euler_yxz(F.q)
		var pitch := eu.x
		var roll := -eu.z
		var hdg := fposmod(rad_to_deg(-eu.y), 360.0)
		var vb := F.q.inverse() * (F.v - F.wind)
		var ias_kt := maxf(0.0, -vb.z * 1.944)
		var alt_ft := maxf(0.0, F.p.y * 3.281)
		var agl_ft := maxf(0.0, F.agl * 3.281)
		var vs_fpm := F.v.y * 196.85
		var nr := clampf(F.Om / maxf(F.Om0, 0.1) * 100.0, 0.0, 120.0)
		var trq := clampf(F.C.coll * 88.0 + (10.0 if nr > 50.0 else 0.0), 0.0, 115.0)

		draw_rect(inner, Color("041108"))
		var c := inner.get_center()
		var up := Vector2(-sin(roll), -cos(roll))
		var rt := Vector2(-up.y, up.x)
		var hor := c - up * clampf(pitch * inner.size.y * 0.65, -inner.size.y * 0.36, inner.size.y * 0.36)
		var p_half := inner.size.x * 0.30
		draw_line(hor - rt * p_half, hor + rt * p_half, C_NVG, 2.0)
		for deg in [-20, -10, 10, 20]:
			var off := -up * clampf(deg_to_rad(float(deg)) * inner.size.y * 0.65, -inner.size.y * 0.35, inner.size.y * 0.35)
			var lc := hor + off
			if inner.grow(-18.0).has_point(lc):
				var hw := rt * (inner.size.x * 0.14)
				draw_line(lc - hw, lc + hw, C_NVG, 1.4)
				_draw_txt(lc + hw + Vector2(8, 0), "%d" % deg, 8, C_NVG)
		# Apache IHADSS boresight cross
		draw_line(c + Vector2(-14, 0), c + Vector2(-4, 0), C_NVG, 2.2)
		draw_line(c + Vector2(4, 0), c + Vector2(14, 0), C_NVG, 2.2)
		draw_line(c + Vector2(0, -14), c + Vector2(0, -4), C_NVG, 2.2)
		draw_line(c + Vector2(0, 4), c + Vector2(0, 14), C_NVG, 2.2)

		# Airspeed, Altitude, Heading, Torque & NR boxes
		draw_rect(Rect2(inner.position.x + 4.0, c.y - 14.0, 38.0, 28.0), Color("05180c"))
		draw_rect(Rect2(inner.position.x + 4.0, c.y - 14.0, 38.0, 28.0), C_NVG, false, 1.2)
		_draw_txt(Vector2(inner.position.x + 23.0, c.y), "%03dK" % roundi(ias_kt), 10, C_NVG)

		draw_rect(Rect2(inner.end.x - 44.0, c.y - 14.0, 40.0, 28.0), Color("05180c"))
		draw_rect(Rect2(inner.end.x - 44.0, c.y - 14.0, 40.0, 28.0), C_NVG, false, 1.2)
		_draw_txt(Vector2(inner.end.x - 24.0, c.y - 4.0), "%4d" % roundi(alt_ft), 9, C_NVG)
		_draw_txt(Vector2(inner.end.x - 24.0, c.y + 8.0), "%+4d" % roundi(vs_fpm), 8, C_NVG)

		_draw_txt(Vector2(c.x, inner.position.y + 10.0), "HDG %03d" % (roundi(hdg) % 360), 10, C_NVG)
		_draw_txt(Vector2(inner.position.x + 6.0, inner.end.y - 10.0), "TRQ %3d%%" % roundi(trq), 9, C_AMBER if trq > 95.0 else C_NVG, HORIZONTAL_ALIGNMENT_LEFT)
		_draw_txt(Vector2(c.x, inner.end.y - 10.0), "R%d" % roundi(agl_ft), 9, C_NVG)
		_draw_txt(Vector2(inner.end.x - 6.0, inner.end.y - 10.0), "NR %3d%%" % roundi(nr), 9, C_RED if bool(S.get("low", false)) else C_NVG, HORIZONTAL_ALIGNMENT_RIGHT)

	func _draw_mpd_tsd(inner: Rect2, F: Sim) -> void:
		draw_rect(inner, Color("030f07"))
		var eu := Sim.euler_yxz(F.q)
		var hdg := fposmod(rad_to_deg(-eu.y), 360.0)
		var vb := F.q.inverse() * (F.v - F.wind)
		var gs_kt := maxf(0.0, Vector2(vb.x, vb.z).length() * 1.944)
		var c := inner.get_center() + Vector2(0, 6.0)
		var r := minf(inner.size.x, inner.size.y) * 0.40
		for frac in [0.5, 1.0]:
			draw_arc(c, r * frac, 0.0, TAU, 36, C_NVG_DIM, 1.2)
		for d in range(0, 360, 30):
			var a := -deg_to_rad(hdg) + deg_to_rad(d) - PI * 0.5
			var u := Vector2(cos(a), sin(a))
			draw_line(c + u * (r * 0.88), c + u * r, C_NVG, 1.4)
		var px := clampf(F.p.x * 0.04, -r * 0.75, r * 0.75)
		var pz := clampf(F.p.z * 0.04, -r * 0.75, r * 0.75)
		var wp := c - Vector2(px, pz)
		draw_rect(Rect2(wp - Vector2(4, 4), Vector2(8, 8)), C_CYAN, false, 1.5)
		_draw_txt(wp + Vector2(12, 0), "W01", 8, C_CYAN, HORIZONTAL_ALIGNMENT_LEFT)
		draw_colored_polygon(PackedVector2Array([c + Vector2(0, -8), c + Vector2(6, 6), c + Vector2(-6, 6)]), C_NVG)
		_draw_txt(Vector2(inner.position.x + 6.0, inner.position.y + 10.0), "TSD  HDG %03d" % (roundi(hdg) % 360), 9, C_NVG, HORIZONTAL_ALIGNMENT_LEFT)
		_draw_txt(Vector2(inner.end.x - 6.0, inner.position.y + 10.0), "GS %dKT" % roundi(gs_kt), 9, C_NVG, HORIZONTAL_ALIGNMENT_RIGHT)
		_draw_txt(Vector2(inner.position.x + 6.0, inner.end.y - 10.0), "SCALE 5 KM", 9, C_NVG, HORIZONTAL_ALIGNMENT_LEFT)
		_draw_txt(Vector2(inner.end.x - 6.0, inner.end.y - 10.0), "CAQ ACTIVE", 9, C_NVG, HORIZONTAL_ALIGNMENT_RIGHT)

	func _draw_mpd_eng(inner: Rect2, F: Sim) -> void:
		draw_rect(inner, Color("041008"))
		var S: Dictionary = F.S
		var eng: Array = S.get("eng", [{}, {}])
		var e0: Dictionary = eng[0] if eng.size() > 0 else {}
		var e1: Dictionary = eng[1] if eng.size() > 1 else {}
		var ng1 := float(e0.get("ng", 0.0))
		var ng2 := float(e1.get("ng", 0.0))
		var tgt1 := float(e0.get("egt", 0.0))
		var tgt2 := float(e1.get("egt", 0.0))
		var nr := clampf(F.Om / maxf(F.Om0, 0.1) * 100.0, 0.0, 120.0)
		var trq := clampf(F.C.coll * 88.0 + (10.0 if nr > 50.0 else 0.0), 0.0, 115.0)
		var hyd := float(S.get("hydP", 0.0))
		_draw_txt(Vector2(inner.get_center().x, inner.position.y + 10.0), "GE T700-701C  ENG / SYS", 9, C_NVG)
		var rows := [
			["TRQ 1/2", trq, 115.0, C_AMBER if trq > 95.0 else C_NVG, "%3d%%" % roundi(trq)],
			["NG  1",   ng1, 105.0, C_NVG, "%3d%%" % roundi(ng1)],
			["NG  2",   ng2, 105.0, C_NVG, "%3d%%" % roundi(ng2)],
			["TGT 1",   tgt1, 950.0, C_AMBER if tgt1 > 850.0 else C_NVG, "%3dC" % roundi(tgt1)],
			["TGT 2",   tgt2, 950.0, C_AMBER if tgt2 > 850.0 else C_NVG, "%3dC" % roundi(tgt2)],
			["NR  RPM", nr, 110.0, C_RED if bool(S.get("low", false)) else C_NVG, "%3d%%" % roundi(nr)],
			["HYD PRI", hyd, 100.0, C_NVG if hyd > 35.0 else C_RED, "%3dB" % roundi(hyd)],
		]
		var y0 := inner.position.y + 26.0
		var dy := (inner.size.y - 34.0) / float(rows.size())
		for i in rows.size():
			var yy := y0 + float(i) * dy
			_draw_txt(Vector2(inner.position.x + 6.0, yy), str(rows[i][0]), 8, C_NVG, HORIZONTAL_ALIGNMENT_LEFT)
			var bx := inner.position.x + 62.0
			var bw := maxf(32.0, inner.size.x - 108.0)
			draw_rect(Rect2(bx, yy - 5.0, bw, 9.0), Color("092211"))
			draw_rect(Rect2(bx, yy - 5.0, bw * clampf(float(rows[i][1]) / float(rows[i][2]), 0.0, 1.0), 9.0), rows[i][3])
			_draw_txt(Vector2(inner.end.x - 6.0, yy), str(rows[i][4]), 8, rows[i][3], HORIZONTAL_ALIGNMENT_RIGHT)

	func _draw_mpd_fcr(inner: Rect2, F: Sim) -> void:
		draw_rect(inner, Color("030e07"))
		var c := Vector2(inner.get_center().x, inner.end.y - 26.0)
		var r := minf(inner.size.x * 0.44, inner.size.y * 0.68)
		for frac in [0.45, 0.75, 1.0]:
			draw_arc(c, r * frac, -PI * 0.85, -PI * 0.15, 28, C_NVG_DIM, 1.2)
		for a_deg in [-65.0, -30.0, 0.0, 30.0, 65.0]:
			var a := -PI * 0.5 + deg_to_rad(a_deg)
			draw_line(c, c + Vector2(cos(a), sin(a)) * r, C_NVG_DIM, 1.0)
		# Radar priority target symbols
		var tgt_a := c + Vector2(-r * 0.24, -r * 0.58)
		var tgt_b := c + Vector2( r * 0.30, -r * 0.72)
		draw_rect(Rect2(tgt_a - Vector2(5, 5), Vector2(10, 10)), C_NVG, false, 1.5)
		draw_circle(tgt_b, 5.0, C_AMBER, false, 1.5)
		_draw_txt(Vector2(inner.position.x + 6.0, inner.position.y + 10.0), "AN/APG-78  FCR  GTM", 9, C_NVG, HORIZONTAL_ALIGNMENT_LEFT)
		_draw_txt(Vector2(inner.end.x - 6.0, inner.position.y + 10.0), "8 KM", 9, C_NVG, HORIZONTAL_ALIGNMENT_RIGHT)
		_draw_txt(Vector2(inner.position.x + 6.0, inner.end.y - 10.0), "M230:1200  HYD:38", 8, C_NVG, HORIZONTAL_ALIGNMENT_LEFT)
		_draw_txt(Vector2(inner.end.x - 6.0, inner.end.y - 10.0), "HF:8 RF", 8, C_NVG if bool(F.S.get("elec", false)) else C_AMBER, HORIZONTAL_ALIGNMENT_RIGHT)


class AH64LeftConsole extends AH64PanelBase:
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
		var layout := left_layout()

		_draw_txt(_to_px(0.0, 0.365), "FUEL / APU / POWER", 12, C_STENCIL)
		for sw in layout.switches:
			_draw_sw_esc(float(sw.x), float(sw.y), str(sw.txt), str(sw.t0), str(sw.t1), bool(sw.get("guarded", false)))
		for b in layout.buttons:
			var r := _rect_px(float(b.x), float(b.y), 0.032, 0.024)
			draw_rect(r, Color("070c09"))
			draw_rect(r, C_NVG if el else Color("2a362e"), false, 1.3)
			_draw_txt(Vector2(r.get_center().x, r.position.y - 10.0), str(b.txt), 10, C_STENCIL)
		var sd: Dictionary = layout.sel
		var sp := _to_px(float(sd.x), float(sd.y))
		_draw_txt(sp + Vector2(0, -28.0), str(sd.txt), 10, C_STENCIL)
		_draw_txt(sp + Vector2(-24.0, 22.0), "1", 9, C_NVG if int(S.get("sel", 0)) == 0 else C_STENCIL_DIM)
		_draw_txt(sp + Vector2( 24.0, 22.0), "2", 9, C_NVG if int(S.get("sel", 0)) == 1 else C_STENCIL_DIM)

		_draw_txt(_to_px(0.0, -0.075), "POWER 1       POWER 2", 9, C_STENCIL)
		_draw_txt(_to_px(0.0, -0.105), "FLY", 10, C_NVG)
		_draw_txt(_to_px(0.0, -0.185), "IDLE", 10, C_STENCIL)
		_draw_txt(_to_px(0.0, -0.265), "OFF", 10, C_RED)
		var apu: Dictionary = S.get("apu", {})
		_draw_txt(_to_px(0.0, -0.345), "APU %d%%  FUEL %d" % [roundi(float(apu.get("n", 0.0))), roundi(float(S.get("fuel", 0.0)))], 10, C_NVG if el else C_STENCIL_DIM)


class AH64RightConsole extends AH64PanelBase:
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
		var layout := right_layout()

		var pb: Dictionary = layout.pbrake
		_draw_txt(_to_px(0.035, float(pb.y)), "PARK BRK", 10, C_AMBER if bool(S.get("pbrake", false)) else C_STENCIL)
		for sw in layout.switches:
			_draw_sw_esc(float(sw.x), float(sw.y), str(sw.txt), "ON", "OFF", false)

		# Live KU (Keyboard Unit) green-phosphor scratchpad display
		var ku: Dictionary = layout.ku
		var r_ku := _rect_px(float(ku.cx), float(ku.cy), float(ku.w), float(ku.h))
		draw_rect(r_ku, C_LCD_BG)
		draw_rect(r_ku, Color("142b1c"), false, 1.5)
		if el:
			_draw_txt(Vector2(r_ku.position.x + 8.0, r_ku.position.y + 18.0), "KU> DC %.1fV  GEN %d/%d" % [
				float(S.get("volts", 0.0)), 1 if bool(S.get("genL", false)) else 0, 1 if bool(S.get("genR", false)) else 0
			], 10, C_NVG, HORIZONTAL_ALIGNMENT_LEFT)
			_draw_txt(Vector2(r_ku.position.x + 8.0, r_ku.position.y + 42.0), "WP01  BATT:%s  NVG:%s" % [
				"ON" if batt else "OFF", "ON" if bool(S.get("dome", false)) else "OFF"
			], 10, C_NVG, HORIZONTAL_ALIGNMENT_LEFT)
		else:
			_draw_txt(r_ku.get_center(), "KU OFF", 10, Color("13261a"))


class AH64OverheadPanel extends AH64PanelBase:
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
		var layout := oh_layout()
		var mh: Dictionary = layout.mhyd
		var rb: Dictionary = layout.rbrake
		_draw_sw_esc(float(mh.x), float(mh.y), str(mh.txt), "OVRD", "NORM", true)
		_draw_txt(_to_px(0.0, 0.045), "NVG DOME", 10, C_NVG if bool(S.get("dome", false)) else C_STENCIL)
		_draw_txt(_to_px(float(rb.x), float(rb.y) + 0.042), str(rb.txt), 11, C_RED if bool(S.get("rbrake", false)) else C_STENCIL)
		_draw_txt(_to_px(float(rb.x), float(rb.y) - 0.038), "LOCK / OFF", 9, C_STENCIL_DIM)
