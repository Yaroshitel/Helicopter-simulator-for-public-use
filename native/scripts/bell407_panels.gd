class_name Bell407Panels
## High-resolution 2D SubViewport panel drawers & layouts for the Bell 407GXi Garmin G1000H NXi cockpit.
## Uses 2 UPDATE_ONCE SubViewports (front_vp + ped_vp) paired with west_glass_panel.gdshader.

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
const FRONT_W := 0.76
const FRONT_H := 0.36
const PED_W := 0.21
const PED_H := 0.44

const MFD_PAGE_NAMES := ["PFD / SVT", "HSI / NAV", "250-C47E EIS", "MOVING MAP"]


static func front_layout() -> Dictionary:
	return Bell407PanelBase.front_layout()


static func ped_layout() -> Dictionary:
	return Bell407PanelBase.ped_layout()


class Bell407PanelBase extends Gauges:
	const C_SUBPANEL := Color("1b2028")
	const C_WELL := Color("040608")
	const C_LCD_BG := Color("060c14")
	const C_STENCIL := Color("eef3f6")
	const C_STENCIL_DIM := Color("9aa8b4")
	const C_CYAN := Color("5ec8ff")
	const C_GREEN := Color("3ee07a")
	const C_AMBER := Color("ffae2b")
	const C_RED := Color("ff3b2f")
	const C_SKY := Color("1c5d88")
	const C_GND := Color("5a3b1e")

	const DEF_PS := 1600.0
	const W_FRONT := 0.76
	const H_FRONT := 0.36
	const W_PED := 0.21
	const H_PED := 0.44

	var _ps: float = DEF_PS
	var _w: float = W_FRONT
	var _h: float = H_FRONT

	static func front_layout() -> Dictionary:
		var P := PI
		return {
			w = W_FRONT, h = H_FRONT,
			mfd_l = {id = "mMfdL", cx = -0.215, cy = 0.014, w = 0.242, h = 0.184},
			mfd_r = {id = "mMfdR", cx =  0.215, cy = 0.014, w = 0.242, h = 0.184},
			esi   = {id = "ai",    cx =  0.000, cy = 0.078, w = 0.074, h = 0.064},
			ann   = {id = "mAnn",  cx =  0.000, cy = 0.152, w = 0.660, h = 0.024},
			standby = [
				{id = "asi", x = -0.038, y = -0.020, r = 0.0265, o = {
					min = 0, max = 160, a0 = -0.5 * P + 0.32, a1 = 1.5 * P - 0.32,
					maj = 20, mn = 10, lab = [0, 40, 80, 120, 160],
					arcs = [[140, 160, "#e03428", 0.86]], t = "ASI", t2 = "KTS"
				}},
				{id = "alt", x =  0.038, y = -0.020, r = 0.0265, o = {
					min = 0, max = 10, a0 = -0.5 * P, a1 = 1.5 * P,
					maj = 1, mn = 0.2, lab = [0, 2, 4, 6, 8],
					t = "ALT", t2 = "100FT"
				}},
			],
			rbrake = {id = "rbrake", x = -0.300, y = -0.138, txt = "ROTOR BRK"},
			switches = [
				{id = "batt",    x = -0.215, y = -0.138, txt = "BATT"},
				{id = "mgenL",   x = -0.130, y = -0.138, txt = "GEN"},
				{id = "mhyd",    x = -0.045, y = -0.138, txt = "HYD"},
				{id = "mbeacon", x =  0.045, y = -0.138, txt = "BCN"},
				{id = "nav",     x =  0.130, y = -0.138, txt = "NAV"},
				{id = "ldg",     x =  0.215, y = -0.138, txt = "LDG"},
				{id = "dome",    x =  0.300, y = -0.138, txt = "DOME"},
			],
		}

	static func ped_layout() -> Dictionary:
		return {
			w = W_PED, h = H_PED,
			gtc = {cx = 0.0, cy =  0.132, w = 0.146, h = 0.094},
			gma = {cx = 0.0, cy =  0.032, w = 0.156, h = 0.046},
			gtx = {cx = 0.0, cy = -0.036, w = 0.156, h = 0.046},
			cond = {id = "mcondL", x = 0.068, y = -0.145, txt = "COND"},
			switches = [
				{id = "msvc",   x = -0.068, y = -0.145, txt = "BOOST"},
				{id = "mfcL",   x = -0.022, y = -0.145, txt = "FUEL V", guarded = true},
				{id = "mstart", x =  0.024, y = -0.145, txt = "START"},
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

	func _draw_ann_cell(rect: Rect2, label: String, active: bool, col: Color) -> void:
		var bg := col.darkened(0.62) if active else Color("080b0e")
		var brd := col if active else Color("242b33")
		var fg := col.lightened(0.28) if active else Color("4a5460")
		draw_rect(rect, bg)
		draw_rect(rect, brd, false, 1.5)
		_draw_txt(rect.get_center(), label, maxi(9, int(rect.size.y * 0.44)), fg)

	func _draw_sw_esc(cx_m: float, cy_m: float, label: String, top_t: String, bot_t: String, guarded: bool = false) -> void:
		var c := _to_px(cx_m, cy_m)
		var bw := (0.036 if guarded else 0.028) * _ps
		var bh := 0.038 * _ps
		var r := Rect2(c - Vector2(bw * 0.5, bh * 0.5), Vector2(bw, bh))
		draw_rect(r, Color("07090c"))
		draw_rect(r, Color("d8aa22") if guarded else Color("4a5462"), false, 1.4)
		_draw_txt(Vector2(c.x, r.position.y - 11.0), label, 12, C_STENCIL)
		if top_t != "":
			_draw_txt(Vector2(c.x, r.position.y + 9.0), top_t, 9, C_STENCIL_DIM)
		if bot_t != "":
			_draw_txt(Vector2(c.x, r.end.y - 9.0), bot_t, 9, Color("6e7a86"))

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
				draw_arc(c, r * float(arc_def[3]), lerpf(a0, a1, f0), lerpf(a0, a1, f1), 20, Color(str(arc_def[2])), 2.8)
		var minor_step := float(o.get("mn", 10.0))
		var major_step := float(o.get("maj", 50.0))
		var n_minor := int(round((mx_v - mn_v) / maxf(1e-4, minor_step)))
		for i in range(n_minor + 1):
			var v := mn_v + float(i) * minor_step
			var f := clampf((v - mn_v) / maxf(1e-5, mx_v - mn_v), 0.0, 1.0)
			var a := lerpf(a0, a1, f)
			var is_maj := absf(fmod(v - mn_v + major_step * 0.01, major_step)) < major_step * 0.05
			var dir := Vector2(cos(a), sin(a))
			draw_line(c + dir * (r * (0.72 if is_maj else 0.80)), c + dir * (r * 0.90), C_STENCIL if is_maj else C_STENCIL_DIM, 1.8 if is_maj else 1.1)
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
			draw_line(c, c + dn2 * (r * 0.50), C_AMBER, 2.2)
		draw_circle(c, r * 0.11, Color("1d2228"))
		draw_circle(c, r * 0.05, Color("66707c"))


class Bell407FrontPanel extends Bell407PanelBase:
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
		var fcock: Array = S.get("fcock", [false])
		var cells := [
			["MSTR WARN", C_RED, S.get("low", false)],
			["MSTR CAUT", C_AMBER, S.get("rbrake", false)],
			["FADEC AUTO", C_GREEN, el],
			["HYD PRESS", C_RED, float(S.get("hydP", 0.0)) < 30.0],
			["R-BRAKE", C_AMBER, S.get("rbrake", false)],
			["LOW RPM", C_RED, S.get("low", false)],
			["FUEL V", C_AMBER, not bool(fcock[0])],
			["SAS ON", C_GREEN, S.get("sas", false)],
		]
		var cw := ann_r.size.x / float(cells.size())
		for i in cells.size():
			var cr := Rect2(ann_r.position.x + float(i) * cw + 2.0, ann_r.position.y + 2.0, cw - 4.0, ann_r.size.y - 4.0)
			_draw_ann_cell(cr, str(cells[i][0]), el and bool(cells[i][2]), cells[i][1])

		# 2. Dual 10.4" Garmin G1000H NXi GDU 1050H Screens
		var r_l := _rect_px(float(layout.mfd_l.cx), float(layout.mfd_l.cy), float(layout.mfd_l.w), float(layout.mfd_l.h))
		var r_r := _rect_px(float(layout.mfd_r.cx), float(layout.mfd_r.cy), float(layout.mfd_r.w), float(layout.mfd_r.h))
		_draw_gdu(r_l, int(S.get("mfd_l_page", 0)), F, "GDU 1 (PFD)")
		_draw_gdu(r_r, int(S.get("mfd_r_page", 1)), F, "GDU 2 (MFD)")

		# 3. Center ESI-500 Digital Standby + Analog ASI & ALT
		var r_esi := _rect_px(float(layout.esi.cx), float(layout.esi.cy), float(layout.esi.w), float(layout.esi.h))
		_draw_esi500(r_esi, F)

		var eu := Sim.euler_yxz(F.q)
		var vb := F.q.inverse() * (F.v - F.wind)
		var ias_kt := maxf(0.0, -vb.z * 1.944)
		var alt_ft := maxf(0.0, F.p.y * 3.281)
		for g in layout.standby:
			var val := ias_kt if str(g.id) == "asi" else fmod(alt_ft, 1000.0) / 100.0
			_draw_dial(g, val, el)

		# 4. Lower Switchbar Escutcheons
		var rb: Dictionary = layout.rbrake
		_draw_sw_esc(float(rb.x), float(rb.y), str(rb.txt), "PULL", "OFF", false)
		for sw in layout.switches:
			_draw_sw_esc(float(sw.x), float(sw.y), str(sw.txt), "ON", "OFF", false)

	func _draw_esi500(rect: Rect2, F: Sim) -> void:
		var el := bool(F.S.get("elec", false))
		draw_rect(rect, Color("050910"))
		draw_rect(rect, Color("1a2634"), false, 1.5)
		if not el:
			_draw_txt(rect.get_center(), "ESI OFF", 10, Color("1a2430"))
			return
		var eu := Sim.euler_yxz(F.q)
		var c := rect.get_center()
		var hr := minf(rect.size.x, rect.size.y) * 0.38
		var up := Vector2(sin(-eu.z), -cos(-eu.z))
		var rt := Vector2(-up.y, up.x)
		var hor := c - up * clampf(eu.x * hr * 1.6, -hr * 0.7, hr * 0.7)
		draw_rect(rect.grow(-4.0), C_SKY)
		var g_pts := PackedVector2Array([
			hor - rt * (rect.size.x * 0.45),
			hor + rt * (rect.size.x * 0.45),
			Vector2(rect.end.x - 4.0, rect.end.y - 4.0),
			Vector2(rect.position.x + 4.0, rect.end.y - 4.0),
		])
		draw_colored_polygon(g_pts, C_GND)
		draw_line(hor - rt * (rect.size.x * 0.44), hor + rt * (rect.size.x * 0.44), C_STENCIL, 1.6)
		draw_line(c + Vector2(-14, 0), c + Vector2(-5, 0), C_AMBER, 2.2)
		draw_line(c + Vector2(5, 0), c + Vector2(14, 0), C_AMBER, 2.2)
		draw_circle(c, 2.2, C_AMBER)
		var vb := F.q.inverse() * (F.v - F.wind)
		var ias_kt := maxf(0.0, -vb.z * 1.944)
		var alt_ft := maxf(0.0, F.p.y * 3.281)
		_draw_txt(Vector2(rect.position.x + 18.0, rect.position.y + 12.0), "%dKT" % roundi(ias_kt), 9, C_CYAN)
		_draw_txt(Vector2(rect.end.x - 20.0, rect.position.y + 12.0), "%dFT" % roundi(alt_ft), 9, C_CYAN)
		_draw_txt(Vector2(c.x, rect.end.y - 9.0), "ESI-500", 8, C_STENCIL)

	func _draw_gdu(rect: Rect2, page: int, F: Sim, slot_tag: String) -> void:
		var S: Dictionary = F.S
		var el := bool(S.get("elec", false))
		draw_rect(rect, C_LCD_BG)
		draw_rect(rect, Color("182638"), false, 2.0)
		if not el:
			draw_rect(rect.grow(-4.0), Color("05080c"))
			_draw_txt(rect.get_center(), "G1000H OFF", 15, Color("192432"))
			return

		var pg := posmod(page, 4)
		var inner := Rect2(rect.position + Vector2(6.0, 22.0), rect.size - Vector2(12.0, 42.0))
		draw_rect(Rect2(rect.position + Vector2(3.0, 2.0), Vector2(rect.size.x - 6.0, 18.0)), Color("091624"))
		draw_rect(Rect2(Vector2(rect.position.x + 3.0, rect.end.y - 19.0), Vector2(rect.size.x - 6.0, 17.0)), Color("091624"))

		var tabs := ["PFD", "HSI", "EIS", "MAP"]
		for i in tabs.size():
			var tx := lerpf(rect.position.x + rect.size.x * 0.14, rect.position.x + rect.size.x * 0.62, float(i) / 3.0)
			if i == pg:
				draw_rect(Rect2(tx - 20.0, rect.position.y + 2.0, 40.0, 17.0), Color("163b5e"))
			_draw_txt(Vector2(tx, rect.position.y + 11.0), tabs[i], 10, C_CYAN if i == pg else Color("6a8eab"))
		_draw_txt(Vector2(rect.end.x - 8.0, rect.position.y + 11.0), "%s · COM 122.85" % slot_tag, 9, C_GREEN, HORIZONTAL_ALIGNMENT_RIGHT)

		var sk := ["INSET", "PFD", "OBS", "CDI", "DME", "XPDR", "IDENT", "TMR", "NRST", "ALRT"]
		for k in sk.size():
			_draw_txt(Vector2(rect.position.x + (float(k) + 0.5) * (rect.size.x / float(sk.size())), rect.end.y - 10.0), sk[k], 8, Color("9ec6e6"))

		match pg:
			0:
				_draw_gdu_pfd(inner, F)
			1:
				_draw_gdu_hsi(inner, F)
			2:
				_draw_gdu_eis(inner, F)
			3:
				_draw_gdu_map(inner, F)

	func _draw_gdu_pfd(inner: Rect2, F: Sim) -> void:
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
		var eng: Array = S.get("eng", [{}])
		var ng := float(eng[0].get("ng", 0.0))
		var egt := float(eng[0].get("egt", 0.0))
		var trq := clampf(F.C.coll * 85.0 + (12.0 if nr > 50.0 else 0.0), 0.0, 115.0)

		# Left EIS sidebar on PFD (Bell 407 G1000H layout)
		var eis_r := Rect2(inner.position, Vector2(68.0, inner.size.y))
		draw_rect(eis_r, Color("071018"))
		draw_rect(eis_r, Color("20364c"), false, 1.2)
		var bars := [
			["TRQ", trq, 110.0, C_GREEN],
			["MGT", egt, 950.0, C_AMBER],
			["NG",  ng,  105.0, C_CYAN],
			["NR",  nr,  110.0, C_RED if bool(S.get("low", false)) else C_GREEN],
		]
		for i in bars.size():
			var y0 := eis_r.position.y + 18.0 + float(i) * 52.0
			_draw_txt(Vector2(eis_r.get_center().x, y0), str(bars[i][0]), 9, C_STENCIL_DIM)
			var br := Rect2(eis_r.position.x + 8.0, y0 + 10.0, eis_r.size.x - 16.0, 10.0)
			draw_rect(br, Color("0c1824"))
			draw_rect(Rect2(br.position, Vector2(br.size.x * clampf(float(bars[i][1]) / float(bars[i][2]), 0.0, 1.0), br.size.y)), bars[i][3])
			_draw_txt(Vector2(eis_r.get_center().x, y0 + 28.0), "%d" % roundi(float(bars[i][1])), 10, C_STENCIL)

		# Synthetic Vision PFD area
		var pfd_r := Rect2(inner.position.x + 72.0, inner.position.y, inner.size.x - 72.0, inner.size.y)
		var c := pfd_r.get_center()
		draw_rect(pfd_r, C_SKY)
		var up := Vector2(-sin(roll), -cos(roll))
		var rt := Vector2(-up.y, up.x)
		var hor := c - up * clampf(pitch * pfd_r.size.y * 0.6, -pfd_r.size.y * 0.42, pfd_r.size.y * 0.42)
		var g_pts := PackedVector2Array([
			hor - rt * (pfd_r.size.x * 0.65),
			hor + rt * (pfd_r.size.x * 0.65),
			hor + rt * (pfd_r.size.x * 0.65) - up * (pfd_r.size.y * 1.4),
			hor - rt * (pfd_r.size.x * 0.65) - up * (pfd_r.size.y * 1.4),
		])
		var clip_r := PackedVector2Array([
			pfd_r.position,
			Vector2(pfd_r.end.x, pfd_r.position.y),
			pfd_r.end,
			Vector2(pfd_r.position.x, pfd_r.end.y),
		])
		var clipped := Geometry2D.intersect_polygons(g_pts, clip_r)
		for poly in clipped:
			if poly.size() >= 3:
				draw_colored_polygon(poly, C_GND)
		draw_line(hor - rt * (pfd_r.size.x * 0.45), hor + rt * (pfd_r.size.x * 0.45), C_STENCIL, 2.0)
		draw_line(c + Vector2(-24, 0), c + Vector2(-8, 0), C_AMBER, 2.8)
		draw_line(c + Vector2(8, 0), c + Vector2(24, 0), C_AMBER, 2.8)
		draw_circle(c, 3.0, C_AMBER)

		# Airspeed & Altitude boxes
		draw_rect(Rect2(pfd_r.position.x + 6.0, c.y - 20.0, 56.0, 40.0), Color("071018"))
		draw_rect(Rect2(pfd_r.position.x + 6.0, c.y - 20.0, 56.0, 40.0), C_CYAN, false, 1.4)
		_draw_txt(Vector2(pfd_r.position.x + 34.0, c.y - 4.0), "%3d" % roundi(ias_kt), 14, C_STENCIL)
		_draw_txt(Vector2(pfd_r.position.x + 34.0, c.y + 12.0), "KT", 9, C_CYAN)

		draw_rect(Rect2(pfd_r.end.x - 68.0, c.y - 20.0, 62.0, 40.0), Color("071018"))
		draw_rect(Rect2(pfd_r.end.x - 68.0, c.y - 20.0, 62.0, 40.0), C_CYAN, false, 1.4)
		_draw_txt(Vector2(pfd_r.end.x - 37.0, c.y - 4.0), "%4d" % roundi(alt_ft), 13, C_STENCIL)
		_draw_txt(Vector2(pfd_r.end.x - 37.0, c.y + 12.0), "%+4d" % roundi(vs_fpm), 9, C_GREEN)

		draw_rect(Rect2(c.x - 34.0, pfd_r.position.y + 6.0, 68.0, 20.0), Color("071018"))
		draw_rect(Rect2(c.x - 34.0, pfd_r.position.y + 6.0, 68.0, 20.0), C_CYAN, false, 1.2)
		_draw_txt(Vector2(c.x, pfd_r.position.y + 16.0), "HDG %03d" % (roundi(hdg) % 360), 11, C_STENCIL)
		_draw_txt(Vector2(c.x, pfd_r.end.y - 14.0), "RAD ALT %d FT" % roundi(agl_ft), 10, C_GREEN)

	func _draw_gdu_hsi(inner: Rect2, F: Sim) -> void:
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
			draw_line(c + u * (r * 0.84), c + u * r, C_STENCIL if d % 30 == 0 else C_STENCIL_DIM, 1.8 if d % 30 == 0 else 1.0)
			if d % 30 == 0:
				var lbl: String = {0: "N", 90: "E", 180: "S", 270: "W"}.get(d, str(d / 10))
				_draw_txt(c + u * (r * 0.68), lbl, 10, C_AMBER if d == 0 else C_STENCIL)
		draw_line(c - Vector2(0, r * 0.55), c + Vector2(0, r * 0.55), Color("ff44cc"), 2.0)
		draw_line(c - Vector2(12, 0), c + Vector2(12, 0), C_STENCIL, 2.2)
		_draw_txt(Vector2(inner.position.x + 10.0, inner.position.y + 14.0), "HDG %03d°" % (roundi(hdg) % 360), 11, C_CYAN, HORIZONTAL_ALIGNMENT_LEFT)
		_draw_txt(Vector2(inner.end.x - 10.0, inner.position.y + 14.0), "GS %d KT" % roundi(gs_kt), 11, C_GREEN, HORIZONTAL_ALIGNMENT_RIGHT)
		_draw_txt(Vector2(inner.position.x + 10.0, inner.end.y - 12.0), "DTK 000° · GPS", 10, Color("ff44cc"), HORIZONTAL_ALIGNMENT_LEFT)

	func _draw_gdu_eis(inner: Rect2, F: Sim) -> void:
		draw_rect(inner, Color("07111a"))
		var S: Dictionary = F.S
		var eng: Array = S.get("eng", [{}])
		var nr := clampf(F.Om / maxf(F.Om0, 0.1) * 100.0, 0.0, 120.0)
		var ng := float(eng[0].get("ng", 0.0))
		var egt := float(eng[0].get("egt", 0.0))
		var trq := clampf(F.C.coll * 85.0 + (12.0 if nr > 50.0 else 0.0), 0.0, 115.0)
		var fuel := clampf(float(S.get("fuel", 0.0)) / 1800.0 * 100.0, 0.0, 100.0)
		var hyd := float(S.get("hydP", 0.0))
		_draw_txt(Vector2(inner.get_center().x, inner.position.y + 14.0), "ROLLS-ROYCE 250-C47E · FADEC EIS", 11, C_CYAN)
		var rows := [
			["ROTOR NR", nr, 110.0, C_RED if bool(S.get("low", false)) else C_GREEN, "%3d %%" % roundi(nr)],
			["TORQUE",   trq, 110.0, C_AMBER if trq > 90.0 else C_GREEN, "%3d %%" % roundi(trq)],
			["NG SPEED", ng, 105.0, C_CYAN, "%3d %%" % roundi(ng)],
			["MGT TEMP", egt, 950.0, C_AMBER, "%3d °C" % roundi(egt)],
			["HYD PSI",  hyd, 100.0, C_GREEN if hyd > 35.0 else C_RED, "%3d BAR" % roundi(hyd)],
			["FUEL QTY", fuel, 100.0, C_CYAN, "%3d %%" % roundi(fuel)],
		]
		var y0 := inner.position.y + 34.0
		var dy := (inner.size.y - 44.0) / float(rows.size())
		for i in rows.size():
			var yy := y0 + float(i) * dy
			_draw_txt(Vector2(inner.position.x + 12.0, yy), str(rows[i][0]), 10, C_STENCIL_DIM, HORIZONTAL_ALIGNMENT_LEFT)
			var bx := inner.position.x + 88.0
			var bw := maxf(40.0, inner.size.x - 164.0)
			draw_rect(Rect2(bx, yy - 6.0, bw, 12.0), Color("0d1822"))
			draw_rect(Rect2(bx, yy - 6.0, bw * clampf(float(rows[i][1]) / float(rows[i][2]), 0.0, 1.0), 12.0), rows[i][3])
			_draw_txt(Vector2(inner.end.x - 10.0, yy), str(rows[i][4]), 10, C_STENCIL, HORIZONTAL_ALIGNMENT_RIGHT)

	func _draw_gdu_map(inner: Rect2, F: Sim) -> void:
		draw_rect(inner, Color("071410"))
		var c := inner.get_center()
		for rr in [34.0, 68.0, 102.0]:
			if rr < minf(inner.size.x, inner.size.y) * 0.48:
				draw_arc(c, rr, 0.0, TAU, 36, Color("193c2e"), 1.2)
		var px := clampf(F.p.x * 0.04, -inner.size.x * 0.35, inner.size.x * 0.35)
		var pz := clampf(F.p.z * 0.04, -inner.size.y * 0.35, inner.size.y * 0.35)
		var hp := c - Vector2(px, pz)
		draw_circle(hp, 6.0, C_CYAN)
		_draw_txt(hp + Vector2(12, 0), "PAD", 9, C_CYAN, HORIZONTAL_ALIGNMENT_LEFT)
		draw_colored_polygon(PackedVector2Array([c + Vector2(0, -9), c + Vector2(7, 7), c + Vector2(-7, 7)]), C_STENCIL)
		_draw_txt(Vector2(inner.position.x + 10.0, inner.position.y + 14.0), "MOVING MAP · TRK UP · 2 NM", 10, C_GREEN, HORIZONTAL_ALIGNMENT_LEFT)
		_draw_txt(Vector2(inner.end.x - 10.0, inner.end.y - 12.0), "TERRAIN / ADS-B OK", 10, C_CYAN, HORIZONTAL_ALIGNMENT_RIGHT)


class Bell407PedestalPanel extends Bell407PanelBase:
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

		# 1. GTC 570H Touchscreen Controller
		var r_gtc := _rect_px(float(layout.gtc.cx), float(layout.gtc.cy), float(layout.gtc.w), float(layout.gtc.h))
		draw_rect(r_gtc, C_LCD_BG)
		draw_rect(r_gtc, Color("1a2a3c"), false, 1.8)
		if el:
			_draw_txt(Vector2(r_gtc.get_center().x, r_gtc.position.y + 14.0), "GARMIN GTC 570H", 11, C_CYAN)
			var tiles := ["NAV", "COM", "MAP", "EIS", "PROC", "SYS"]
			var tw := (r_gtc.size.x - 24.0) / 3.0
			var th := (r_gtc.size.y - 34.0) / 2.0
			for i in tiles.size():
				var col_i := i % 3
				var row_i := i / 3
				var tr := Rect2(r_gtc.position.x + 8.0 + float(col_i) * (tw + 4.0), r_gtc.position.y + 24.0 + float(row_i) * (th + 4.0), tw, th)
				draw_rect(tr, Color("0d2034"))
				draw_rect(tr, Color("2e5c88"), false, 1.2)
				_draw_txt(tr.get_center(), tiles[i], 11, C_STENCIL)
		else:
			_draw_txt(r_gtc.get_center(), "GTC 570H OFF", 11, Color("192432"))

		# 2. GMA 350H Audio & GTX 345R XPDR
		var r_gma := _rect_px(float(layout.gma.cx), float(layout.gma.cy), float(layout.gma.w), float(layout.gma.h))
		draw_rect(r_gma, C_LCD_BG)
		draw_rect(r_gma, Color("223040"), false, 1.4)
		if el:
			_draw_txt(Vector2(r_gma.get_center().x, r_gma.position.y + 14.0), "GMA 350H AUDIO", 10, C_STENCIL_DIM)
			_draw_txt(Vector2(r_gma.get_center().x, r_gma.position.y + 38.0), "COM1   COM2   ICS   MKR", 11, C_STENCIL)

		var r_gtx := _rect_px(float(layout.gtx.cx), float(layout.gtx.cy), float(layout.gtx.w), float(layout.gtx.h))
		draw_rect(r_gtx, C_LCD_BG)
		draw_rect(r_gtx, Color("223040"), false, 1.4)
		if el:
			_draw_txt(Vector2(r_gtx.get_center().x, r_gtx.position.y + 14.0), "GTX 345R XPDR", 10, C_STENCIL_DIM)
			_draw_txt(Vector2(r_gtx.get_center().x, r_gtx.position.y + 38.0), "1200   ALT   ADS-B", 11, C_GREEN)

		# 3. FADEC / Fuel Switchbank
		for sw in layout.switches:
			var cid := str(sw.id)
			var t0 := "OPEN" if cid == "mfcL" else ("CRNK" if cid == "mstart" else "ON")
			var t1 := "SHUT" if cid == "mfcL" else "OFF"
			_draw_sw_esc(float(sw.x), float(sw.y), str(sw.txt), t0, t1, bool(sw.get("guarded", false)))
