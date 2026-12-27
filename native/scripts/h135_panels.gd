class_name H135Panels
## High-resolution 2D SubViewport panel drawers & layouts for the Airbus H135 Helionix cockpit.
## Uses 3 UPDATE_ONCE SubViewports (front_vp + ped_vp + oh_vp) paired with west_glass_panel.gdshader.

const COLOR_CHARCOAL := Color("1e2228")
const COLOR_SUBPANEL := Color("1b2028")
const COLOR_WELL := Color("040608")
const COLOR_LCD_BG := Color("060c14")
const COLOR_STENCIL := Color("eef3f6")
const COLOR_STENCIL_DIM := Color("9aa8b4")
const COLOR_CYAN := Color("5ec8ff")
const COLOR_GREEN := Color("3ee07a")
const COLOR_AMBER := Color("ffae2b")
const COLOR_RED := Color("ff3b2f")

const DEFAULT_PS := 1600.0
const FRONT_W := 0.80
const FRONT_H := 0.34
const PED_W := 0.24
const PED_H := 0.50
const OH_W := 0.48
const OH_H := 0.18

const MFD_PAGE_NAMES := ["FND / PFD", "NAVD / MAP", "VEMD / FLI", "HEMS / SYS"]


static func front_layout() -> Dictionary:
	return H135PanelBase.front_layout()


static func ped_layout() -> Dictionary:
	return H135PanelBase.ped_layout()


static func oh_layout() -> Dictionary:
	return H135PanelBase.oh_layout()


class H135PanelBase extends Gauges:
	const C_SUBPANEL := Color("1b2028")
	const C_WELL := Color("040608")
	const C_LCD_BG := Color("060c14")
	const C_STENCIL := Color("eef3f6")
	const C_STENCIL_DIM := Color("9aa8b4")
	const C_CYAN := Color("5ec8ff")
	const C_GREEN := Color("3ee07a")
	const C_AMBER := Color("ffae2b")
	const C_RED := Color("ff3b2f")
	const C_SKY := Color("1a5a8c")
	const C_GND := Color("5a3b1e")

	const DEF_PS := 1600.0
	const W_FRONT := 0.80
	const H_FRONT := 0.34
	const W_PED := 0.24
	const H_PED := 0.50
	const W_OH := 0.48
	const H_OH := 0.18

	var _ps: float = DEF_PS
	var _w: float = W_FRONT
	var _h: float = H_FRONT

	static func front_layout() -> Dictionary:
		var P := PI
		return {
			w = W_FRONT, h = H_FRONT,
			mfd_l = {id = "mMfdL", cx = -0.264, cy =  0.026, w = 0.214, h = 0.162},
			mfd_c = {id = "mMfdC", cx =  0.000, cy =  0.026, w = 0.214, h = 0.162},
			mfd_r = {id = "mMfdR", cx =  0.264, cy =  0.026, w = 0.214, h = 0.162},
			iesi  = {id = "ai",    cx =  0.000, cy = -0.118, w = 0.064, h = 0.056},
			ann   = {id = "mAnn",  cx =  0.000, cy =  0.140, w = 0.720, h = 0.024},
			standby = [
				{id = "asi", x = -0.078, y = -0.118, r = 0.0245, o = {
					min = 0, max = 160, a0 = -0.5 * P + 0.32, a1 = 1.5 * P - 0.32,
					maj = 20, mn = 10, lab = [0, 40, 80, 120, 160],
					arcs = [[140, 160, "#e03428", 0.86]], t = "ASI", t2 = "KTS"
				}},
				{id = "alt", x =  0.078, y = -0.118, r = 0.0245, o = {
					min = 0, max = 10, a0 = -0.5 * P, a1 = 1.5 * P,
					maj = 1, mn = 0.2, lab = [0, 2, 4, 6, 8],
					t = "ALT", t2 = "100FT"
				}},
			],
		}

	static func ped_layout() -> Dictionary:
		return {
			w = W_PED, h = H_PED,
			apms = {cx = 0.0, cy = 0.178, w = 0.178, h = 0.072},
			switches = [
				{id = "msvc",   x = -0.078, y =  0.060, txt = "BOOST",   t0 = "ON",   t1 = "OFF"},
				{id = "mpL",    x = -0.026, y =  0.060, txt = "XFER",    t0 = "ON",   t1 = "OFF"},
				{id = "mfcL",   x =  0.026, y =  0.060, txt = "FUEL 1",  t0 = "OPEN", t1 = "SHUT", guarded = true},
				{id = "mfcR",   x =  0.078, y =  0.060, txt = "FUEL 2",  t0 = "OPEN", t1 = "SHUT", guarded = true},
				{id = "mapuS",  x = -0.080, y = -0.024, txt = "APU ON",  t0 = "RUN",  t1 = "OFF"},
				{id = "mapuX",  x = -0.028, y = -0.024, txt = "APU OFF", t0 = "STOP", t1 = ""},
				{id = "mhyd",   x =  0.080, y = -0.024, txt = "HYD",     t0 = "ON",   t1 = "OFF"},
				{id = "mstart", x = -0.078, y = -0.155, txt = "START",   t0 = "CRNK", t1 = "RDY"},
				{id = "mabort", x = -0.026, y = -0.155, txt = "ABORT",   t0 = "ABRT", t1 = ""},
			],
			sel = {id = "msel", x = 0.028, y = -0.024, txt = "SEL"},
			conds = [
				{id = "mcondL", x = 0.036, y = -0.155, txt = "ENG 1"},
				{id = "mcondR", x = 0.084, y = -0.155, txt = "ENG 2"},
			],
		}

	static func oh_layout() -> Dictionary:
		return {
			w = W_OH, h = H_OH,
			rbrake = {id = "rbrake", x = 0.184, y = -0.010, txt = "R-BRK"},
			switches = [
				{id = "batt",    x = -0.195, y = -0.024, txt = "BATT"},
				{id = "mgenL",   x = -0.145, y = -0.024, txt = "GEN 1"},
				{id = "mgenR",   x = -0.095, y = -0.024, txt = "GEN 2"},
				{id = "mbeacon", x = -0.045, y = -0.024, txt = "BCN"},
				{id = "nav",     x =  0.005, y = -0.024, txt = "NAV"},
				{id = "ldg",     x =  0.055, y = -0.024, txt = "LDG"},
				{id = "dome",    x =  0.105, y = -0.024, txt = "DOME"},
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
		var bg := col.darkened(0.62) if active else Color("080b0e")
		var brd := col if active else Color("242b33")
		var fg := col.lightened(0.28) if active else Color("4a5460")
		draw_rect(rect, bg)
		draw_rect(rect, brd, false, 1.4)
		_draw_txt(rect.get_center(), label, maxi(8, int(rect.size.y * 0.42)), fg)

	func _draw_sw_esc(cx_m: float, cy_m: float, label: String, top_t: String, bot_t: String, guarded: bool = false) -> void:
		var c := _to_px(cx_m, cy_m)
		var bw := (0.036 if guarded else 0.028) * _ps
		var bh := 0.038 * _ps
		var r := Rect2(c - Vector2(bw * 0.5, bh * 0.5), Vector2(bw, bh))
		draw_rect(r, Color("07090c"))
		draw_rect(r, Color("d8aa22") if guarded else Color("4a5462"), false, 1.4)
		_draw_txt(Vector2(c.x, r.position.y - 10.0), label, 11, C_STENCIL)
		if top_t != "":
			_draw_txt(Vector2(c.x, r.position.y + 8.0), top_t, 8, C_STENCIL_DIM)
		if bot_t != "":
			_draw_txt(Vector2(c.x, r.end.y - 8.0), bot_t, 8, Color("6e7a86"))

	func _draw_dial(g: Dictionary, val: float, powered: bool) -> void:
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
				_draw_txt(pos, str(labs[i]), maxi(8, int(r * 0.22)), C_STENCIL)
		_draw_txt(c + Vector2(0, -r * 0.24), str(o.get("t", "")), maxi(7, int(r * 0.20)), C_STENCIL_DIM)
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


class H135FrontPanel extends H135PanelBase:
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
		var layout := front_layout()

		# 1. Top mAnn annunciator bar
		var ann_d: Dictionary = layout.ann
		var ann_r := _rect_px(float(ann_d.cx), float(ann_d.cy), float(ann_d.w), float(ann_d.h))
		draw_rect(ann_r.grow(2.0), Color("070a0d"))
		var fcock: Array = S.get("fcock", [false, false])
		var apu: Dictionary = S.get("apu", {})
		var cells := [
			["MSTR WARN", C_RED,   S.get("low", false)],
			["MSTR CAUT", C_AMBER, S.get("rbrake", false)],
			["4-AX AFCS", C_GREEN, S.get("sas", false)],
			["FADEC 1/2", C_GREEN, el and (bool(fcock[0]) or bool(fcock[1]))],
			["HYD 1/2",   C_RED,   float(S.get("hydP", 0.0)) < 30.0],
			["R-BRAKE",   C_AMBER, S.get("rbrake", false)],
			["APU ON",    C_CYAN,  bool(apu.get("on", false)) or bool(apu.get("start", false))],
			["LOW RPM",   C_RED,   S.get("low", false)],
		]
		var cw := ann_r.size.x / float(cells.size())
		for i in cells.size():
			var cr := Rect2(ann_r.position.x + float(i) * cw + 2.0, ann_r.position.y + 2.0, cw - 4.0, ann_r.size.y - 4.0)
			_draw_ann_cell(cr, str(cells[i][0]), el and bool(cells[i][2]), cells[i][1])

		# 2. 3 Wide Airbus Helionix FND/MFD Displays (mMfdL, mMfdC, mMfdR)
		var r_l := _rect_px(float(layout.mfd_l.cx), float(layout.mfd_l.cy), float(layout.mfd_l.w), float(layout.mfd_l.h))
		var r_c := _rect_px(float(layout.mfd_c.cx), float(layout.mfd_c.cy), float(layout.mfd_c.w), float(layout.mfd_c.h))
		var r_r := _rect_px(float(layout.mfd_r.cx), float(layout.mfd_r.cy), float(layout.mfd_r.w), float(layout.mfd_r.h))
		_draw_helionix(r_l, int(S.get("mfd_l_page", 0)), F, "FND 1")
		_draw_helionix(r_c, int(S.get("mfd_c_page", 1)), F, "MFD 2")
		_draw_helionix(r_r, int(S.get("mfd_r_page", 2)), F, "FND 3")

		# 3. Center Thales IESI Digital Standby + Analog ASI & ALT
		var r_iesi := _rect_px(float(layout.iesi.cx), float(layout.iesi.cy), float(layout.iesi.w), float(layout.iesi.h))
		_draw_iesi(r_iesi, F)

		var vb := F.q.inverse() * (F.v - F.wind)
		var ias_kt := maxf(0.0, -vb.z * 1.944)
		var alt_ft := maxf(0.0, F.p.y * 3.281)
		for g in layout.standby:
			var val := ias_kt if str(g.id) == "asi" else fmod(alt_ft, 1000.0) / 100.0
			_draw_dial(g, val, el)

		# Left/Right lower subplate legends
		_draw_txt(_to_px(-0.264, -0.090), "RECONFIG  ·  CHRONO", 9, C_STENCIL_DIM)
		_draw_txt(_to_px( 0.264, -0.090), "VEMD BRT  ·  AFCS",   9, C_STENCIL_DIM)

	func _draw_iesi(rect: Rect2, F: Sim) -> void:
		var el := bool(F.S.get("elec", false))
		draw_rect(rect, Color("050910"))
		draw_rect(rect, Color("1a2634"), false, 1.5)
		if not el:
			_draw_txt(rect.get_center(), "IESI OFF", 9, Color("1a2430"))
			return
		var eu := Sim.euler_yxz(F.q)
		var inner := rect.grow(-4.0)
		var c := inner.get_center()
		var hr := minf(inner.size.x, inner.size.y) * 0.42
		var up := Vector2(sin(-eu.z), -cos(-eu.z))
		var rt := Vector2(-up.y, up.x)
		var hor := c - up * clampf(eu.x * hr * 1.6, -hr * 0.75, hr * 0.75)
		draw_rect(inner, C_SKY)
		var g_poly := _clip_rect_halfplane(inner, hor, -up)
		if g_poly.size() >= 3:
			draw_colored_polygon(g_poly, C_GND)
		draw_line(hor - rt * (inner.size.x * 0.44), hor + rt * (inner.size.x * 0.44), C_STENCIL, 1.5)
		draw_line(c + Vector2(-12, 0), c + Vector2(-4, 0), C_AMBER, 2.0)
		draw_line(c + Vector2(4, 0), c + Vector2(12, 0), C_AMBER, 2.0)
		draw_circle(c, 2.0, C_AMBER)
		var vb := F.q.inverse() * (F.v - F.wind)
		var ias_kt := maxf(0.0, -vb.z * 1.944)
		var alt_ft := maxf(0.0, F.p.y * 3.281)
		_draw_txt(Vector2(inner.position.x + 16.0, inner.position.y + 10.0), "%dKT" % roundi(ias_kt), 8, C_CYAN)
		_draw_txt(Vector2(inner.end.x - 18.0, inner.position.y + 10.0), "%dFT" % roundi(alt_ft), 8, C_CYAN)
		_draw_txt(Vector2(c.x, inner.end.y - 7.0), "IESI", 8, C_STENCIL)

	func _draw_helionix(rect: Rect2, page: int, F: Sim, slot_tag: String) -> void:
		var S: Dictionary = F.S
		var el := bool(S.get("elec", false))
		draw_rect(rect, C_LCD_BG)
		draw_rect(rect, Color("182638"), false, 2.0)
		if not el:
			draw_rect(rect.grow(-4.0), Color("05080c"))
			_draw_txt(rect.get_center(), "HELIONIX OFF", 13, Color("192432"))
			return

		var pg := posmod(page, 4)
		var inner := Rect2(rect.position + Vector2(5.0, 20.0), rect.size - Vector2(10.0, 38.0))
		draw_rect(Rect2(rect.position + Vector2(3.0, 2.0), Vector2(rect.size.x - 6.0, 17.0)), Color("091624"))
		draw_rect(Rect2(Vector2(rect.position.x + 3.0, rect.end.y - 17.0), Vector2(rect.size.x - 6.0, 15.0)), Color("091624"))

		var tabs := ["FND", "NAVD", "VEMD", "HEMS"]
		for i in tabs.size():
			var tx := lerpf(rect.position.x + rect.size.x * 0.14, rect.position.x + rect.size.x * 0.64, float(i) / 3.0)
			if i == pg:
				draw_rect(Rect2(tx - 18.0, rect.position.y + 2.0, 36.0, 16.0), Color("163b5e"))
			_draw_txt(Vector2(tx, rect.position.y + 10.0), tabs[i], 9, C_CYAN if i == pg else Color("6a8eab"))
		_draw_txt(Vector2(rect.end.x - 8.0, rect.position.y + 10.0), "%s · AFCS" % slot_tag, 8, C_GREEN, HORIZONTAL_ALIGNMENT_RIGHT)

		var sk := ["FND", "NAVD", "FLI", "SYS", "DMAP", "MSG", "BRT"]
		for k in sk.size():
			_draw_txt(Vector2(rect.position.x + (float(k) + 0.5) * (rect.size.x / float(sk.size())), rect.end.y - 9.0), sk[k], 8, Color("9ec6e6"))

		match pg:
			0:
				_draw_helionix_fnd(inner, F)
			1:
				_draw_helionix_navd(inner, F)
			2:
				_draw_helionix_vemd(inner, F)
			3:
				_draw_helionix_hems(inner, F)

	func _draw_helionix_fnd(inner: Rect2, F: Sim) -> void:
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
		var eng: Array = S.get("eng", [{}, {}])
		var ng1 := float(eng[0].get("ng", 0.0)) if eng.size() > 0 else 0.0
		var ng2 := float(eng[1].get("ng", 0.0)) if eng.size() > 1 else 0.0
		var trq := clampf(F.C.coll * 85.0 + (12.0 if nr > 50.0 else 0.0), 0.0, 115.0)
		var fli := clampf(maxf(trq, maxf(ng1, ng2)) / 10.0, 0.0, 10.5)

		# Left compact FLI (First Limit Indicator) strip
		var fli_r := Rect2(inner.position, Vector2(56.0, inner.size.y))
		draw_rect(fli_r, Color("071018"))
		draw_rect(fli_r, Color("20364c"), false, 1.2)
		var bars := [
			["FLI", fli, 10.0, C_AMBER if fli > 8.5 else C_GREEN],
			["TRQ", trq, 110.0, C_GREEN],
			["NR",  nr,  110.0, C_RED if bool(S.get("low", false)) else C_GREEN],
		]
		for i in bars.size():
			var y0 := fli_r.position.y + 14.0 + float(i) * 58.0
			_draw_txt(Vector2(fli_r.get_center().x, y0), str(bars[i][0]), 8, C_STENCIL_DIM)
			var br := Rect2(fli_r.position.x + 6.0, y0 + 9.0, fli_r.size.x - 12.0, 9.0)
			draw_rect(br, Color("0c1824"))
			draw_rect(Rect2(br.position, Vector2(br.size.x * clampf(float(bars[i][1]) / float(bars[i][2]), 0.0, 1.0), br.size.y)), bars[i][3])
			_draw_txt(Vector2(fli_r.get_center().x, y0 + 26.0), "%.1f" % float(bars[i][1]) if i == 0 else "%d" % roundi(float(bars[i][1])), 9, C_STENCIL)

		var pfd_r := Rect2(inner.position.x + 60.0, inner.position.y, inner.size.x - 60.0, inner.size.y)
		var c := pfd_r.get_center()
		draw_rect(pfd_r, C_SKY)
		var up := Vector2(-sin(roll), -cos(roll))
		var rt := Vector2(up.y, -up.x)
		var hor := c - up * clampf(pitch * pfd_r.size.y * 0.6, -pfd_r.size.y * 0.42, pfd_r.size.y * 0.42)
		var g_poly := _clip_rect_halfplane(pfd_r, hor, -up)
		if g_poly.size() >= 3:
			draw_colored_polygon(g_poly, C_GND)
		draw_line(hor - rt * (pfd_r.size.x * 0.44), hor + rt * (pfd_r.size.x * 0.44), C_STENCIL, 1.8)
		draw_line(c + Vector2(-20, 0), c + Vector2(-7, 0), C_AMBER, 2.5)
		draw_line(c + Vector2(7, 0), c + Vector2(20, 0), C_AMBER, 2.5)
		draw_circle(c, 2.8, C_AMBER)

		draw_rect(Rect2(pfd_r.position.x + 4.0, c.y - 18.0, 48.0, 36.0), Color("071018"))
		draw_rect(Rect2(pfd_r.position.x + 4.0, c.y - 18.0, 48.0, 36.0), C_CYAN, false, 1.3)
		_draw_txt(Vector2(pfd_r.position.x + 28.0, c.y - 4.0), "%3d" % roundi(ias_kt), 12, C_STENCIL)
		_draw_txt(Vector2(pfd_r.position.x + 28.0, c.y + 10.0), "KT", 8, C_CYAN)

		draw_rect(Rect2(pfd_r.end.x - 56.0, c.y - 18.0, 52.0, 36.0), Color("071018"))
		draw_rect(Rect2(pfd_r.end.x - 56.0, c.y - 18.0, 52.0, 36.0), C_CYAN, false, 1.3)
		_draw_txt(Vector2(pfd_r.end.x - 30.0, c.y - 4.0), "%4d" % roundi(alt_ft), 11, C_STENCIL)
		_draw_txt(Vector2(pfd_r.end.x - 30.0, c.y + 10.0), "%+4d" % roundi(vs_fpm), 8, C_GREEN)

		draw_rect(Rect2(c.x - 32.0, pfd_r.position.y + 5.0, 64.0, 18.0), Color("071018"))
		draw_rect(Rect2(c.x - 32.0, pfd_r.position.y + 5.0, 64.0, 18.0), C_CYAN, false, 1.2)
		_draw_txt(Vector2(c.x, pfd_r.position.y + 14.0), "HDG %03d" % (roundi(hdg) % 360), 10, C_STENCIL)
		_draw_txt(Vector2(c.x, pfd_r.end.y - 12.0), "RALT %d FT" % roundi(agl_ft), 9, C_GREEN)

	func _draw_helionix_navd(inner: Rect2, F: Sim) -> void:
		draw_rect(inner, Color("07121c"))
		var eu := Sim.euler_yxz(F.q)
		var hdg := fposmod(rad_to_deg(-eu.y), 360.0)
		var vb := F.q.inverse() * (F.v - F.wind)
		var gs_kt := maxf(0.0, Vector2(vb.x, vb.z).length() * 1.944)
		var c := inner.get_center() + Vector2(0, 6.0)
		var r := minf(inner.size.x, inner.size.y) * 0.40
		draw_circle(c, r, Color("091726"))
		draw_arc(c, r, 0.0, TAU, 48, C_CYAN, 1.8)
		var rot := -deg_to_rad(hdg)
		for d in range(0, 360, 15):
			var a := rot + deg_to_rad(d) - PI * 0.5
			var u := Vector2(cos(a), sin(a))
			draw_line(c + u * (r * 0.84), c + u * r, C_STENCIL if d % 30 == 0 else C_STENCIL_DIM, 1.6 if d % 30 == 0 else 1.0)
			if d % 30 == 0:
				var lbl: String = {0: "N", 90: "E", 180: "S", 270: "W"}.get(d, str(d / 10))
				_draw_txt(c + u * (r * 0.68), lbl, 9, C_AMBER if d == 0 else C_STENCIL)
		draw_line(c - Vector2(0, r * 0.55), c + Vector2(0, r * 0.55), Color("ff44cc"), 1.8)
		draw_line(c - Vector2(10, 0), c + Vector2(10, 0), C_STENCIL, 2.0)
		_draw_txt(Vector2(inner.position.x + 8.0, inner.position.y + 12.0), "HDG %03d°" % (roundi(hdg) % 360), 10, C_CYAN, HORIZONTAL_ALIGNMENT_LEFT)
		_draw_txt(Vector2(inner.end.x - 8.0, inner.position.y + 12.0), "GS %d KT" % roundi(gs_kt), 10, C_GREEN, HORIZONTAL_ALIGNMENT_RIGHT)
		_draw_txt(Vector2(inner.position.x + 8.0, inner.end.y - 10.0), "HEMS WP1 · EPWA", 9, Color("ff44cc"), HORIZONTAL_ALIGNMENT_LEFT)

	func _draw_helionix_vemd(inner: Rect2, F: Sim) -> void:
		draw_rect(inner, Color("07111a"))
		var S: Dictionary = F.S
		var eng: Array = S.get("eng", [{}, {}])
		var nr := clampf(F.Om / maxf(F.Om0, 0.1) * 100.0, 0.0, 120.0)
		var ng1 := float(eng[0].get("ng", 0.0)) if eng.size() > 0 else 0.0
		var ng2 := float(eng[1].get("ng", 0.0)) if eng.size() > 1 else 0.0
		var egt1 := float(eng[0].get("egt", 0.0)) if eng.size() > 0 else 0.0
		var egt2 := float(eng[1].get("egt", 0.0)) if eng.size() > 1 else 0.0
		var trq := clampf(F.C.coll * 85.0 + (12.0 if nr > 50.0 else 0.0), 0.0, 115.0)
		var fuel := clampf(float(S.get("fuel", 0.0)) / 1800.0 * 100.0, 0.0, 100.0)
		var hyd := float(S.get("hydP", 0.0))
		_draw_txt(Vector2(inner.get_center().x, inner.position.y + 12.0), "ARRIUS 2B2+ · TWIN FADEC VEMD", 9, C_CYAN)
		var rows := [
			["ROTOR NR", nr, 110.0, C_RED if bool(S.get("low", false)) else C_GREEN, "%3d %%" % roundi(nr)],
			["TRQ 1/2",  trq, 110.0, C_AMBER if trq > 90.0 else C_GREEN, "%3d %%" % roundi(trq)],
			["N1 ENG1",  ng1, 105.0, C_CYAN, "%3d %%" % roundi(ng1)],
			["N1 ENG2",  ng2, 105.0, C_CYAN, "%3d %%" % roundi(ng2)],
			["TOT 1/2",  maxf(egt1, egt2), 950.0, C_AMBER, "%3d C" % roundi(maxf(egt1, egt2))],
			["HYD 1/2",  hyd, 100.0, C_GREEN if hyd > 35.0 else C_RED, "%3d B" % roundi(hyd)],
			["FUEL QTY", fuel, 100.0, C_CYAN, "%3d %%" % roundi(fuel)],
		]
		var y0 := inner.position.y + 30.0
		var dy := (inner.size.y - 38.0) / float(rows.size())
		for i in rows.size():
			var yy := y0 + float(i) * dy
			_draw_txt(Vector2(inner.position.x + 8.0, yy), str(rows[i][0]), 9, C_STENCIL_DIM, HORIZONTAL_ALIGNMENT_LEFT)
			var bx := inner.position.x + 74.0
			var bw := maxf(36.0, inner.size.x - 134.0)
			draw_rect(Rect2(bx, yy - 5.0, bw, 10.0), Color("0d1822"))
			draw_rect(Rect2(bx, yy - 5.0, bw * clampf(float(rows[i][1]) / float(rows[i][2]), 0.0, 1.0), 10.0), rows[i][3])
			_draw_txt(Vector2(inner.end.x - 8.0, yy), str(rows[i][4]), 9, C_STENCIL, HORIZONTAL_ALIGNMENT_RIGHT)

	func _draw_helionix_hems(inner: Rect2, F: Sim) -> void:
		draw_rect(inner, Color("071410"))
		var S: Dictionary = F.S
		var c := inner.get_center()
		for rr in [28.0, 56.0, 84.0]:
			if rr < minf(inner.size.x, inner.size.y) * 0.45:
				draw_arc(c, rr, 0.0, TAU, 36, Color("193c2e"), 1.2)
		var px := clampf(F.p.x * 0.04, -inner.size.x * 0.35, inner.size.x * 0.35)
		var pz := clampf(F.p.z * 0.04, -inner.size.y * 0.35, inner.size.y * 0.35)
		var hp := c - Vector2(px, pz)
		draw_circle(hp, 5.0, C_CYAN)
		_draw_txt(hp + Vector2(10, 0), "LPR", 8, C_CYAN, HORIZONTAL_ALIGNMENT_LEFT)
		draw_colored_polygon(PackedVector2Array([c + Vector2(0, -8), c + Vector2(6, 6), c + Vector2(-6, 6)]), C_STENCIL)
		_draw_txt(Vector2(inner.position.x + 8.0, inner.position.y + 12.0), "SP-HXX HEMS · HTG / SVS", 9, C_GREEN, HORIZONTAL_ALIGNMENT_LEFT)
		_draw_txt(Vector2(inner.end.x - 8.0, inner.end.y - 10.0), "DC %.1fV · O2 OK" % float(S.get("volts", 28.0)), 9, C_CYAN, HORIZONTAL_ALIGNMENT_RIGHT)


class H135PedestalPanel extends H135PanelBase:
	var sim_ref: Sim = null

	func _init(s: Sim = null, ps: float = DEF_PS) -> void:
		sim_ref = s
		_ps = ps
		_w = W_PED
		_h = H_PED

	func _draw() -> void:
		draw_rect(Rect2(Vector2.ZERO, Vector2(_w * _ps, _h * _ps)), C_SUBPANEL)
		if sim_ref == null:
			return
		var S: Dictionary = sim_ref.S
		var el := bool(S.get("elec", false))
		var layout := ped_layout()

		# 1. APMS 4-Axis Autopilot Controller
		var r_ap := _rect_px(float(layout.apms.cx), float(layout.apms.cy), float(layout.apms.w), float(layout.apms.h))
		draw_rect(r_ap, C_LCD_BG)
		draw_rect(r_ap, Color("1a2a3c"), false, 1.8)
		if el:
			_draw_txt(Vector2(r_ap.get_center().x, r_ap.position.y + 13.0), "APMS 4-AXIS AFCS", 10, C_CYAN)
			var modes := ["AP1", "AP2", "SAS", "ALT", "HDG", "HOV"]
			var mw := (r_ap.size.x - 20.0) / 3.0
			var mh := (r_ap.size.y - 30.0) / 2.0
			for i in modes.size():
				var col_i := i % 3
				var row_i := i / 3
				var mr := Rect2(r_ap.position.x + 6.0 + float(col_i) * (mw + 4.0), r_ap.position.y + 22.0 + float(row_i) * (mh + 4.0), mw, mh)
				var active := (i in [0, 1]) or (i == 2 and bool(S.get("sas", false)))
				draw_rect(mr, Color("103024") if active else Color("0d2034"))
				draw_rect(mr, C_GREEN if active else Color("2e5c88"), false, 1.2)
				_draw_txt(mr.get_center(), modes[i], 10, C_GREEN if active else C_STENCIL)
		else:
			_draw_txt(r_ap.get_center(), "APMS OFF", 11, Color("192432"))

		# 2. Fuel / APU / Hydraulics / Start Switchbank
		for sw in layout.switches:
			_draw_sw_esc(float(sw.x), float(sw.y), str(sw.txt), str(sw.get("t0", "ON")), str(sw.get("t1", "OFF")), bool(sw.get("guarded", false)))

		var sd: Dictionary = layout.sel
		var sp := _to_px(float(sd.x), float(sd.y))
		_draw_txt(sp + Vector2(0, -28.0), "SEL", 10, C_STENCIL)
		_draw_txt(sp + Vector2(-18.0, 26.0), "1", 9, C_CYAN if int(S.get("sel", 0)) == 0 else C_STENCIL_DIM)
		_draw_txt(sp + Vector2( 18.0, 26.0), "2", 9, C_CYAN if int(S.get("sel", 0)) == 1 else C_STENCIL_DIM)

		# 3. Dual FADEC Condition Lever Labels
		for cd in layout.conds:
			var cp := _to_px(float(cd.x), float(cd.y))
			_draw_txt(cp + Vector2(0, -48.0), str(cd.txt), 10, C_AMBER)
			_draw_txt(cp + Vector2(0, -32.0), "FLT", 8, C_STENCIL)
			_draw_txt(cp + Vector2(0,  34.0), "OFF", 8, C_RED)


class H135OverheadPanel extends H135PanelBase:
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
		var layout := oh_layout()
		_draw_txt(_to_px(-0.045, 0.072), "OVERHEAD DC / GEN / LIGHTING · CB", 10, C_STENCIL)
		for sw in layout.switches:
			_draw_sw_esc(float(sw.x), float(sw.y), str(sw.txt), "ON", "OFF", false)
		var rb: Dictionary = layout.rbrake
		draw_rect(_rect_px(float(rb.x), float(rb.y), 0.016, 0.086), C_WELL)
