class_name Mi35Panels
## High-resolution 2D SubViewport panel drawers & coordinate layouts for the Mil Mi-35M Hind-E cockpit.
## Modernized dark charcoal/slate-black cockpit (#1e2228 frames, #111418 subpanels) with
## dual live 4-page MFI-10-6M glass MFDs, 3 standby gauges, top annunciator strip, and side/overhead consoles.

const COLOR_CHARCOAL := Color("1e2228")
const COLOR_SUBPANEL := Color("111418")
const COLOR_WELL := Color("040608")
const COLOR_LCD_BG := Color("040a08")
const COLOR_STENCIL := Color("eef3f6")
const COLOR_STENCIL_DIM := Color("9aa8b4")
const COLOR_NVG_GREEN := Color("3ee07a")
const COLOR_AMBER := Color("ffae2b")
const COLOR_RED := Color("ff3b2f")
const COLOR_CYAN := Color("34d6c4")

const DEFAULT_PS := 1600.0
const FRONT_W := 0.72
const FRONT_H := 0.41
const GEAR_W := 0.16
const GEAR_H := 0.15
const LEFT_W := 0.24
const LEFT_H := 0.90
const RIGHT_W := 0.24
const RIGHT_H := 0.96
const OVERHEAD_W := 0.46
const OVERHEAD_H := 0.15

const MFD_PAGE_NAMES := ["PFD / ADI", "HSI / NAV", "VK-2500 / SYS", "OPS-24N / WPN"]


static func get_cyrillic_font() -> Font:
	return Mi35PanelBase.get_cyrillic_font()


static func standby_gauges() -> Array:
	return Mi35PanelBase.standby_gauges()


static func front_layout() -> Dictionary:
	return Mi35PanelBase.front_layout()


static func gear_layout() -> Dictionary:
	return Mi35PanelBase.gear_layout()


static func left_layout() -> Dictionary:
	return Mi35PanelBase.left_layout()


static func right_layout() -> Dictionary:
	return Mi35PanelBase.right_layout()


static func overhead_layout() -> Dictionary:
	return Mi35PanelBase.overhead_layout()


class Mi35PanelBase extends Gauges:
	const C_CHARCOAL := Color("1e2228")
	const C_SUBPANEL := Color("111418")
	const C_WELL := Color("040608")
	const C_LCD_BG := Color("040a08")
	const C_STENCIL := Color("eef3f6")
	const C_STENCIL_DIM := Color("9aa8b4")
	const C_NVG := Color("3ee07a")
	const C_AMBER := Color("ffae2b")
	const C_RED := Color("ff3b2f")
	const C_CYAN := Color("34d6c4")
	const C_SKY := Color("1c5d88")
	const C_GND := Color("4f361e")

	const DEF_PS := 1600.0
	const W_FRONT := 0.72
	const H_FRONT := 0.41
	const W_GEAR := 0.16
	const H_GEAR := 0.15
	const W_LEFT := 0.24
	const H_LEFT := 0.90
	const W_RIGHT := 0.24
	const H_RIGHT := 0.96
	const W_OVERHEAD := 0.46
	const H_OVERHEAD := 0.15

	static var _CYR_FONT: Font = null

	static func get_cyrillic_font() -> Font:
		if _CYR_FONT != null:
			return _CYR_FONT
		var sf := SystemFont.new()
		sf.font_names = PackedStringArray(["Bahnschrift", "Arial", "DejaVu Sans", "Liberation Sans", "sans-serif"])
		sf.font_weight = 500
		if sf.has_char(0x0410) and sf.has_char(0x042F):
			_CYR_FONT = sf
		else:
			_CYR_FONT = ThemeDB.fallback_font
		return _CYR_FONT

	static func standby_gauges() -> Array:
		var P := PI
		return [
			{id = "mAi", x = 0.0, y = 0.088, r = 0.035, o = {t = "ИКР-1"}},
			{id = "mAsi", x = 0.0, y = -0.002, r = 0.033, o = {
				min = 0, max = 350, a0 = -0.5 * P + 0.38, a1 = 1.5 * P - 0.38,
				maj = 50, mn = 25, lab = [0, 50, 100, 150, 200, 250, 300, 350],
				arcs = [[310, 350, "#e03428", 0.86]], t = "УС-450", t2 = "км/ч"
			}},
			{id = "mAlt", x = 0.0, y = -0.088, r = 0.033, o = {
				min = 0, max = 1000, a0 = -0.5 * P, a1 = 1.5 * P,
				maj = 100, mn = 20, lab = [0, 2, 4, 6, 8],
				t = "ВД-10В", t2 = "×100 м"
			}},
		]

	static func front_layout() -> Dictionary:
		return {
			w = W_FRONT, h = H_FRONT,
			standby = standby_gauges(),
			mfd_l = {id = "mMfdL", cx = -0.204, cy = 0.004, w = 0.210, h = 0.196},
			mfd_r = {id = "mMfdR", cx =  0.204, cy = 0.004, w = 0.210, h = 0.196},
			ann = {cx = 0.0, cy = 0.172, w = 0.624, h = 0.025},
		}

	static func gear_layout() -> Dictionary:
		return {
			w = W_GEAR, h = H_GEAR,
			lever = Vector2(-0.038, 0.008),
			backup_sw = Vector2(0.042, -0.032),
			lamps_x = [0.012, 0.036, 0.060],
			lamps_y = [0.028, 0.008],
		}

	static func left_layout() -> Dictionary:
		var P := PI
		return {
			w = W_LEFT, h = H_LEFT,
			gauges = [
				{id = "mApuT", x = -0.068, y = 0.372, r = 0.0245, o = {
					min = 0, max = 1000, a0 = 0.72 * P, a1 = 2.28 * P,
					maj = 200, mn = 100, lab = [0, 2, 4, 6, 8, 10],
					arcs = [[720, 1000, "#e03428", 0.85]], t = "Т Г ВСУ", t2 = "°C×100"
				}},
				{id = "mApuP", x = -0.068, y = 0.298, r = 0.0245, o = {
					min = 0, max = 4, a0 = 0.72 * P, a1 = 2.28 * P,
					maj = 1, mn = 0.5, lab = [0, 1, 2, 3, 4],
					arcs = [[1.5, 3.6, "#34d678", 0.84]], t = "Р ВСУ", t2 = "кг/см²"
				}},
				{id = "decor_kdkp1", x = -0.088, y = 0.145, r = 0.0145, o = {
					min = 0, max = 100, a0 = 0.72 * P, a1 = 2.28 * P,
					maj = 50, mn = 25, lab = [0, 50, 100], t = "ТОПЛ"
				}},
				{id = "decor_kdkp2", x = -0.052, y = 0.145, r = 0.0145, o = {
					min = 0, max = 100, a0 = 0.72 * P, a1 = 2.28 * P,
					maj = 50, mn = 25, lab = [0, 50, 100], t = "МАСЛ"
				}},
			],
			drum = {cx = 0.044, cy = 0.125, w = 0.105, h = 0.026},
			flags_y = -0.025,
			flags_xs = [-0.086, -0.043, 0.0, 0.043, 0.086],
			buttons = [
				{id = "mapuS",  x = 0.012, y = 0.336, txt = "ПУСК ВСУ"},
				{id = "mapuX",  x = 0.078, y = 0.336, txt = "СТОП ВСУ"},
				{id = "mstart", x = 0.078, y = 0.276, txt = "ЗАПУСК"},
				{id = "mabort", x = 0.078, y = 0.226, txt = "ПРЕКР"},
			],
			selectors = [{id = "msel", x = 0.012, y = 0.276}],
			switches = [
				{id = "decor_antice", x = -0.068, y = 0.220, txt = "ПОС"},
				{id = "decor_pumps2", x = -0.072, y = 0.066, txt = "БАК Р"},
				{id = "decor_xfeed",  x = -0.086, y = -0.105, txt = "КОЛЬЦ"},
				{id = "msvc",         x = -0.043, y = -0.105, txt = "НАС Р"},
				{id = "mpL",          x =  0.000, y = -0.105, txt = "НАС 1"},
				{id = "mfcL",         x =  0.043, y = -0.105, txt = "ПК 1"},
				{id = "mfcR",         x =  0.086, y = -0.105, txt = "ПК 2"},
			],
		}

	static func right_layout() -> Dictionary:
		var P := PI
		return {
			w = W_RIGHT, h = H_RIGHT,
			gauges = [
				{id = "mVolt", x = -0.082, y = 0.385, r = 0.0235, o = {
					min = 0, max = 30, a0 = 0.72 * P, a1 = 2.28 * P,
					maj = 10, mn = 5, lab = [0, 10, 20, 30],
					arcs = [[24, 29, "#34d678", 0.85]], t = "В 27", t2 = "V"
				}},
				{id = "mAmp", x = -0.028, y = 0.385, r = 0.0205, o = {
					min = 0, max = 400, a0 = 0.72 * P, a1 = 2.28 * P,
					maj = 100, mn = 50, lab = [0, 1, 2, 3, 4],
					t = "А ГЕН", t2 = "×100"
				}},
				{id = "mAcVolt", x = -0.080, y = 0.162, r = 0.0225, o = {
					min = 0, max = 130, a0 = 0.72 * P, a1 = 2.28 * P,
					maj = 30, mn = 15, lab = [0, 60, 120],
					arcs = [[108, 122, "#34d678", 0.85]], t = "115 В", t2 = "Гц"
				}},
				{id = "mMgb", x = 0.058, y = 0.390, r = 0.0245, o = {
					min = 0, max = 120, a0 = 0.72 * P, a1 = 2.28 * P,
					maj = 30, mn = 15, lab = [0, 30, 60, 90, 120],
					arcs = [[35, 95, "#34d678", 0.85], [100, 120, "#e03428", 0.85]], t = "Т ГР", t2 = "°C"
				}},
			],
			flags_y = -0.034,
			flags_xs = [-0.088, -0.044, 0.0, 0.044, 0.088],
			switches = [
				{id = "batt",         x = -0.092, y =  0.295, txt = "АККУМ"},
				{id = "decor_inv1",   x = -0.058, y =  0.295, txt = "ПТ-1"},
				{id = "decor_inv2",   x = -0.024, y =  0.295, txt = "ПО-500"},
				{id = "mgenL",        x = -0.092, y =  0.070, txt = "ГЕН 1"},
				{id = "mgenR",        x = -0.058, y =  0.070, txt = "ГЕН 2"},
				{id = "decor_rect",   x = -0.024, y =  0.070, txt = "ВУ"},
				{id = "dome",         x =  0.026, y =  0.125, txt = "ОСВ К"},
				{id = "decor_panel",  x =  0.032, y =  0.048, txt = "НВГ"},
				{id = "nav",          x = -0.088, y = -0.178, txt = "АНО"},
				{id = "mbeacon",      x = -0.044, y = -0.178, txt = "МАЯК"},
				{id = "ldg",          x =  0.000, y = -0.178, txt = "ФАРА"},
				{id = "decor_taxi",   x =  0.044, y = -0.178, txt = "РУЛ"},
				{id = "decor_wiper",  x =  0.088, y = -0.178, txt = "СТЕКЛ"},
			],
		}

	static func overhead_layout() -> Dictionary:
		return {
			w = W_OVERHEAD, h = H_OVERHEAD,
			switches = [
				{id = "mhyd",        x = -0.165, y = -0.008, txt = "ГИДР ОСН"},
				{id = "decor_hyd2",  x = -0.105, y = -0.008, txt = "ГИДР ДУБЛ"},
				{id = "decor_fire",  x = -0.045, y = -0.008, txt = "ППС"},
				{id = "decor_pvd",   x =  0.015, y = -0.008, txt = "ПВД"},
			],
			rbrake = {x = 0.170, y = -0.008, txt = "ТОРМ НВ"},
		}

	var _ps: float = DEF_PS
	var _w: float = W_FRONT
	var _h: float = H_FRONT
	var _standby_pitch: float = 0.0
	var _standby_roll: float = 0.0

	func _to_px(x_m: float, y_m: float) -> Vector2:
		return Vector2((_w * 0.5 + x_m) * _ps, (_h * 0.5 - y_m) * _ps)

	func _draw_plate_bg() -> void:
		draw_rect(Rect2(Vector2.ZERO, Vector2(_w * _ps, _h * _ps)), C_SUBPANEL)

	func _draw_txt(pos: Vector2, txt: String, sz: int, col: Color, align := HORIZONTAL_ALIGNMENT_CENTER) -> void:
		var f := get_cyrillic_font()
		var w_px := maxf(float(sz) * float(maxi(txt.length(), 4)) * 1.15, 220.0)
		var x0 := pos.x
		if align == HORIZONTAL_ALIGNMENT_CENTER:
			x0 -= w_px * 0.5
		elif align == HORIZONTAL_ALIGNMENT_RIGHT:
			x0 -= w_px
		draw_string(f, Vector2(x0, pos.y), txt, align, w_px, sz, col)

	func _draw_screw(cx_m: float, cy_m: float) -> void:
		var c := _to_px(cx_m, cy_m)
		draw_circle(c, 5.0, Color("2e343c"))
		draw_circle(c, 3.8, Color("181c22"))
		draw_line(c + Vector2(-2.5, -1.5), c + Vector2(2.5, 1.5), Color("0a0c10"), 1.3)

	func _draw_ann_cell(rect: Rect2, txt: String, active: bool, col: Color) -> void:
		var bg := col.darkened(0.68) if active else Color("090c10")
		var brd := col if active else Color("242b33")
		var fg := col.lightened(0.28) if active else Color("3b444f")
		draw_rect(rect, bg)
		draw_rect(rect, brd, false, 1.6)
		_draw_txt(Vector2(rect.position.x + rect.size.x * 0.5, rect.position.y + rect.size.y * 0.70), txt, maxi(10, int(rect.size.y * 0.48)), fg)

	func _draw_dial(g: Dictionary, val: float, powered: bool) -> void:
		var c := _to_px(float(g.x), float(g.y))
		var r := float(g.r) * _ps
		draw_circle(c, r * 1.04, C_WELL)
		draw_arc(c, r * 0.99, 0.0, TAU, 48, Color("3c444d"), 1.8)
		var o: Dictionary = g.o
		if str(g.id) == "mAi":
			_draw_standby_adi(c, r, powered)
			return
		var mn_v := float(o.get("min", 0.0))
		var mx_v := float(o.get("max", 100.0))
		var a0 := float(o.get("a0", -PI * 0.5))
		var a1 := float(o.get("a1", PI * 1.5))
		if o.has("arcs"):
			for arc_def in o.arcs:
				var f0 := clampf((float(arc_def[0]) - mn_v) / maxf(1e-5, mx_v - mn_v), 0.0, 1.0)
				var f1 := clampf((float(arc_def[1]) - mn_v) / maxf(1e-5, mx_v - mn_v), 0.0, 1.0)
				draw_arc(c, r * float(arc_def[3]), lerpf(a0, a1, f0), lerpf(a0, a1, f1), 24, Color(str(arc_def[2])), 3.2)
		var minor_step := float(o.get("mn", 10.0))
		var major_step := float(o.get("maj", 50.0))
		var n_minor := int(round((mx_v - mn_v) / maxf(1e-4, minor_step)))
		for i in range(n_minor + 1):
			var v := mn_v + float(i) * minor_step
			var f := clampf((v - mn_v) / maxf(1e-5, mx_v - mn_v), 0.0, 1.0)
			var a := lerpf(a0, a1, f)
			var is_maj := absf(fmod(v - mn_v + major_step * 0.01, major_step)) < major_step * 0.05
			var r_in := r * (0.72 if is_maj else 0.80)
			var r_out := r * 0.90
			var dir := Vector2(cos(a), sin(a))
			draw_line(c + dir * r_in, c + dir * r_out, C_STENCIL if is_maj else C_STENCIL_DIM, 2.0 if is_maj else 1.2)
		if o.has("lab"):
			var labs: Array = o.lab
			var full_circ := absf(a1 - a0) >= TAU - 0.05
			var denom := float(labs.size()) if full_circ else maxf(1.0, float(labs.size() - 1))
			for i in range(labs.size()):
				var f := float(i) / denom if labs.size() > 1 else 0.0
				var a := lerpf(a0, a1, f)
				var pos := c + Vector2(cos(a), sin(a)) * (r * 0.56) + Vector2(0, r * 0.08)
				_draw_txt(pos, str(labs[i]), maxi(8, int(r * 0.22)), C_STENCIL)
		_draw_txt(c + Vector2(0, -r * 0.22), str(o.get("t", "")), maxi(8, int(r * 0.20)), C_STENCIL_DIM)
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
		draw_circle(c, r * 0.11, Color("1d2228"))
		draw_circle(c, r * 0.05, Color("5a636e"))

	func _draw_standby_adi(c: Vector2, r: float, powered: bool) -> void:
		draw_circle(c, r * 0.90, C_SKY if powered else Color("18242e"))
		var pitch_px := clampf(_standby_pitch * 1.4, -0.7, 0.7) * r * 0.75
		var up := Vector2(sin(_standby_roll), -cos(_standby_roll))
		var right := Vector2(cos(_standby_roll), sin(_standby_roll))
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
			draw_colored_polygon(gnd_pts, C_GND if powered else Color("2a2219"))
		draw_line(mid - right * (r * 0.82), mid + right * (r * 0.82), C_STENCIL, 2.0)
		for deg in [-15, 15]:
			var off := -up * (deg_to_rad(float(deg)) * 1.4 * r * 0.75)
			draw_line(mid + off - right * (r * 0.25), mid + off + right * (r * 0.25), C_STENCIL_DIM, 1.4)
		draw_line(c + Vector2(-r * 0.42, 0), c + Vector2(-r * 0.14, 0), C_AMBER, 2.6)
		draw_line(c + Vector2(r * 0.14, 0), c + Vector2(r * 0.42, 0), C_AMBER, 2.6)
		draw_arc(c, r * 0.14, 0.0, PI, 12, C_AMBER, 2.4)
		draw_circle(c, 3.0, C_AMBER)
		draw_arc(c, r * 0.90, 0.0, TAU, 36, Color("14181d"), 5.0)
		_draw_txt(c + Vector2(0, -r * 0.60), "ИКР", maxi(7, int(r * 0.16)), C_STENCIL)

	# ==========================================================================
	# MFI-10-6M GLASS MFD PAGE RENDERERS
	# ==========================================================================
	func _draw_mfd_screen(rect: Rect2, page: int, sim: Sim, slot_tag: String) -> void:
		var S: Dictionary = sim.S
		var el: bool = bool(S.get("elec", false))
		draw_rect(rect, C_LCD_BG)
		draw_rect(rect, Color("14221a"), false, 2.0)
		if not el:
			draw_rect(rect.grow(-6.0), Color("050907"))
			_draw_txt(rect.get_center(), "МФИ-10 ВЫКЛ", 16, Color("1d2e24"))
			return

		var pad := 10.0
		var inner := Rect2(rect.position + Vector2(pad, 24.0), rect.size - Vector2(pad * 2.0, 46.0))
		draw_rect(Rect2(rect.position + Vector2(4.0, 3.0), Vector2(rect.size.x - 8.0, 18.0)), Color("07140d"))
		draw_rect(Rect2(Vector2(rect.position.x + 4.0, rect.end.y - 20.0), Vector2(rect.size.x - 8.0, 17.0)), Color("07140d"))

		var pg := posmod(page, 4)
		var titles := ["КПП / ПНК", "НПП / НАВ", "ВК-2500 / СИСТ", "ОПС-24Н / ВООР"]
		var top_tabs := ["КПП", "НПП", "ДВИГ", "ВООР", "ТЕСТ"]
		for i in range(5):
			var tx := lerpf(rect.position.x + rect.size.x * 0.14, rect.position.x + rect.size.x * 0.86, float(i) / 4.0)
			var act := (i == pg)
			if act:
				draw_rect(Rect2(tx - 24.0, rect.position.y + 3.0, 48.0, 17.0), Color("16482b"))
			_draw_txt(Vector2(tx, rect.position.y + 16.0), top_tabs[i], 11, C_NVG if act else Color("68a87e"))

		_draw_txt(Vector2(rect.position.x + 12.0, rect.end.y - 6.0), "%s  %s" % [slot_tag, titles[pg]], 10, C_NVG, HORIZONTAL_ALIGNMENT_LEFT)
		var nv_tag := "НВГ" if bool(S.get("dome", false)) else "ДЕНЬ"
		_draw_txt(Vector2(rect.end.x - 10.0, rect.end.y - 6.0), "АП:%s  %s" % ["ВКЛ" if bool(S.get("sas", false)) else "ВЫКЛ", nv_tag], 10, C_CYAN, HORIZONTAL_ALIGNMENT_RIGHT)

		match pg:
			0:
				_draw_mfd_pfd(inner, sim)
			1:
				_draw_mfd_hsi(inner, sim)
			2:
				_draw_mfd_eng(inner, sim)
			3:
				_draw_mfd_ops(inner, sim)

	func _draw_mfd_pfd(inner: Rect2, sim: Sim) -> void:
		var S: Dictionary = sim.S
		var eu := Sim.euler_yxz(sim.q)
		var pitch := eu.x
		var hdg := fposmod(rad_to_deg(-eu.y), 360.0)
		var roll := eu.z

		var ctr := inner.get_center()
		var adi_r := minf(inner.size.x, inner.size.y) * 0.36
		var adi_c := ctr + Vector2(0, -6.0)

		var sky_rect := Rect2(adi_c - Vector2(adi_r, adi_r), Vector2(adi_r * 2.0, adi_r * 2.0))
		draw_rect(sky_rect, Color("0a3c61"))
		var up := Vector2(sin(roll), -cos(roll))
		var right := Vector2(cos(roll), sin(roll))
		var p_off := clampf(pitch * 1.5, -0.85, 0.85) * adi_r
		var horiz := adi_c - up * p_off
		var hl := Vector2(clampf(horiz.x - right.x * adi_r * 1.1, sky_rect.position.x, sky_rect.end.x), clampf(horiz.y - right.y * adi_r * 1.1, sky_rect.position.y, sky_rect.end.y))
		var hr := Vector2(clampf(horiz.x + right.x * adi_r * 1.1, sky_rect.position.x, sky_rect.end.x), clampf(horiz.y + right.y * adi_r * 1.1, sky_rect.position.y, sky_rect.end.y))
		var bl := Vector2(sky_rect.position.x, sky_rect.end.y)
		var br := Vector2(sky_rect.end.x, sky_rect.end.y)
		draw_colored_polygon(PackedVector2Array([hl, hr, br, bl]), Color("472d16"))
		draw_line(hl, hr, C_NVG, 2.2)

		for deg in [-20, -10, 10, 20]:
			var off := -up * (deg_to_rad(float(deg)) * 1.5 * adi_r)
			var lc := horiz + off
			if sky_rect.has_point(lc):
				var half := right * (adi_r * 0.28)
				draw_line(lc - half, lc + half, C_STENCIL, 1.5)
				_draw_txt(lc + half + Vector2(10, 4), "%d" % deg, 10, C_STENCIL)

		draw_rect(sky_rect, C_NVG, false, 1.5)
		draw_line(adi_c + Vector2(-34, 0), adi_c + Vector2(-12, 0), C_AMBER, 2.8)
		draw_line(adi_c + Vector2(12, 0), adi_c + Vector2(34, 0), C_AMBER, 2.8)
		draw_circle(adi_c, 3.2, C_AMBER)

		var ias_kmh := sim.v.length() * 3.6
		var t_l := Rect2(inner.position.x + 2.0, inner.position.y + 16.0, 50.0, inner.size.y - 44.0)
		draw_rect(t_l, Color("07110b"))
		draw_rect(t_l, C_NVG, false, 1.2)
		_draw_txt(Vector2(t_l.get_center().x, t_l.position.y - 4.0), "V км/ч", 10, C_STENCIL_DIM)
		_draw_txt(Vector2(t_l.get_center().x, t_l.get_center().y + 5.0), "%03d" % roundi(ias_kmh), 15, C_NVG)
		var v_col := C_RED if ias_kmh > 310.0 else (C_AMBER if ias_kmh > 280.0 else C_NVG)
		draw_rect(Rect2(t_l.end.x - 5.0, t_l.position.y + 4.0, 4.0, (t_l.size.y - 8.0) * clampf(ias_kmh / 335.0, 0.0, 1.0)), v_col)

		var alt_m := maxf(0.0, sim.p.y)
		var t_r := Rect2(inner.end.x - 54.0, inner.position.y + 16.0, 52.0, inner.size.y - 44.0)
		draw_rect(t_r, Color("07110b"))
		draw_rect(t_r, C_NVG, false, 1.2)
		_draw_txt(Vector2(t_r.get_center().x, t_r.position.y - 4.0), "H м", 10, C_STENCIL_DIM)
		_draw_txt(Vector2(t_r.get_center().x, t_r.get_center().y - 4.0), "%04d" % roundi(alt_m), 14, C_NVG)
		_draw_txt(Vector2(t_r.get_center().x, t_r.get_center().y + 16.0), "%+.1f" % sim.v.y, 11, C_CYAN)

		var rpm_pct := clampf(sim.Om / maxf(1e-3, sim.Om0) * 100.0, 0.0, 120.0)
		_draw_txt(Vector2(inner.position.x + 12.0, inner.end.y - 6.0), "КУРС %03d°" % roundi(hdg), 12, C_NVG, HORIZONTAL_ALIGNMENT_LEFT)
		_draw_txt(Vector2(inner.end.x - 10.0, inner.end.y - 6.0), "НВ %d%%  ШАГ %d°" % [roundi(rpm_pct), roundi(float(sim.C.coll) * 14.0)], 11, C_CYAN, HORIZONTAL_ALIGNMENT_RIGHT)
		if bool(S.get("rbrake", false)):
			_draw_txt(Vector2(adi_c.x, adi_c.y + adi_r + 16.0), "ТОРМ НВ", 12, C_RED)

	func _draw_mfd_hsi(inner: Rect2, sim: Sim) -> void:
		var eu := Sim.euler_yxz(sim.q)
		var hdg := fposmod(rad_to_deg(-eu.y), 360.0)
		var h_rad := deg_to_rad(hdg)
		var c := inner.get_center() + Vector2(0, 4.0)
		var r := minf(inner.size.x, inner.size.y) * 0.38

		draw_circle(c, r, Color("07130c"))
		draw_arc(c, r, 0.0, TAU, 48, C_NVG, 1.8)
		draw_arc(c, r * 0.52, 0.0, TAU, 36, Color("17492c"), 1.2)
		for deg_i in range(0, 360, 30):
			var a := deg_to_rad(float(deg_i)) - h_rad - PI * 0.5
			var dir := Vector2(cos(a), sin(a))
			draw_line(c + dir * (r * 0.84), c + dir * r, C_NVG, 1.8)
			var lbl: String = str(["С", "3", "6", "В", "12", "15", "Ю", "21", "24", "З", "30", "33"][deg_i / 30])
			_draw_txt(c + dir * (r * 0.70) + Vector2(0, 4), lbl, 11, C_STENCIL if deg_i % 90 == 0 else C_NVG)
		draw_colored_polygon(PackedVector2Array([
			c + Vector2(0, -r - 2.0),
			c + Vector2(-6.0, -r - 12.0),
			c + Vector2(6.0, -r - 12.0),
		]), C_AMBER)
		draw_line(c + Vector2(0, -14), c + Vector2(0, 14), C_STENCIL, 2.2)
		draw_line(c + Vector2(-12, -2), c + Vector2(12, -2), C_STENCIL, 2.2)
		draw_line(c + Vector2(-6, 11), c + Vector2(6, 11), C_STENCIL, 2.0)

		var spd_kmh := sim.v.length() * 3.6
		_draw_txt(Vector2(inner.position.x + 8.0, inner.position.y + 18.0), "МПК %03d°" % roundi(hdg), 12, C_NVG, HORIZONTAL_ALIGNMENT_LEFT)
		_draw_txt(Vector2(inner.end.x - 8.0, inner.position.y + 18.0), "W %03d км/ч" % roundi(spd_kmh), 12, C_CYAN, HORIZONTAL_ALIGNMENT_RIGHT)
		_draw_txt(Vector2(inner.position.x + 8.0, inner.end.y - 6.0), "ДН %.2f  ВД %.2f" % [sim.p.x * 0.001, sim.p.z * 0.001], 11, C_STENCIL_DIM, HORIZONTAL_ALIGNMENT_LEFT)
		_draw_txt(Vector2(inner.end.x - 8.0, inner.end.y - 6.0), "РВ %03d м" % roundi(maxf(0.0, sim.p.y)), 11, C_NVG, HORIZONTAL_ALIGNMENT_RIGHT)

	func _draw_mfd_eng(inner: Rect2, sim: Sim) -> void:
		var S: Dictionary = sim.S
		var eng: Array = S.get("eng", [{}, {}])
		var e0: Dictionary = eng[0] if eng.size() > 0 else {}
		var e1: Dictionary = eng[1] if eng.size() > 1 else {}
		var n1 := float(e0.get("ng", 0.0))
		var n2 := float(e1.get("ng", 0.0))
		var egt1 := float(e0.get("egt", 15.0))
		var egt2 := float(e1.get("egt", 15.0))
		var nr := clampf(sim.Om / maxf(1e-3, sim.Om0) * 100.0, 0.0, 120.0)
		var fuel_kg := float(S.get("fuel", 0.0))
		var apu: Dictionary = S.get("apu", {})
		var apu_rpm := float(apu.get("n", 0.0))

		_draw_txt(Vector2(inner.get_center().x, inner.position.y + 15.0), "КОНТРОЛЬ ВК-2500 И ТРАНСМИССИИ", 12, C_NVG)

		var cols := [
			{lbl = "N1 ЛЕВ", val = n1, maxv = 105.0, unit = "%", warn = 98.0},
			{lbl = "N1 ПР",  val = n2, maxv = 105.0, unit = "%", warn = 98.0},
			{lbl = "T4 ЛЕВ", val = egt1, maxv = 1050.0, unit = "°C", warn = 910.0},
			{lbl = "T4 ПР",  val = egt2, maxv = 1050.0, unit = "°C", warn = 910.0},
			{lbl = "ОБОР НВ", val = nr, maxv = 110.0, unit = "%", warn = 103.0},
		]
		var bw := (inner.size.x - 24.0) / float(cols.size())
		var bar_top := inner.position.y + 34.0
		var bar_h := inner.size.y - 94.0
		for i in range(cols.size()):
			var cd: Dictionary = cols[i]
			var bx := inner.position.x + 12.0 + float(i) * bw + 6.0
			var w := bw - 12.0
			var bg_r := Rect2(bx, bar_top, w, bar_h)
			draw_rect(bg_r, Color("08150d"))
			draw_rect(bg_r, Color("204d30"), false, 1.2)
			var frac := clampf(float(cd.val) / float(cd.maxv), 0.0, 1.0)
			var fh := bar_h * frac
			var b_col := C_RED if float(cd.val) >= float(cd.warn) else C_NVG
			draw_rect(Rect2(bx + 2.0, bar_top + bar_h - fh, w - 4.0, fh), b_col)
			_draw_txt(Vector2(bx + w * 0.5, bar_top - 4.0), str(cd.lbl), 10, C_STENCIL_DIM)
			_draw_txt(Vector2(bx + w * 0.5, bar_top + bar_h + 15.0), "%d%s" % [roundi(float(cd.val)), str(cd.unit)], 11, b_col)

		var sy := inner.end.y - 24.0
		draw_line(Vector2(inner.position.x + 8.0, sy - 14.0), Vector2(inner.end.x - 8.0, sy - 14.0), Color("19422a"), 1.2)
		_draw_txt(Vector2(inner.position.x + 10.0, sy), "ТОПЛ %d кг   ВСУ %d%%" % [roundi(fuel_kg), roundi(apu_rpm)], 11, C_CYAN, HORIZONTAL_ALIGNMENT_LEFT)
		var sys_ok := bool(S.get("hyd", false)) and (bool(S.get("genL", false)) or bool(S.get("genR", false)))
		_draw_txt(Vector2(inner.end.x - 10.0, sy), "ГИДР:%s  ГЕН:%d/%d" % [
			"НОРМ" if bool(S.get("hyd", false)) else "ОТКЛ",
			1 if bool(S.get("genL", false)) else 0,
			1 if bool(S.get("genR", false)) else 0,
		], 11, C_NVG if sys_ok else C_AMBER, HORIZONTAL_ALIGNMENT_RIGHT)

	func _draw_mfd_ops(inner: Rect2, sim: Sim) -> void:
		var S: Dictionary = sim.S
		var c := inner.get_center()
		draw_rect(inner, Color("030906"))
		draw_rect(inner, Color("1a4a2b"), false, 1.5)
		for sd in [-1.0, 1.0]:
			for sy in [-1.0, 1.0]:
				var corner := c + Vector2(sd * 56.0, sy * 42.0)
				draw_line(corner, corner - Vector2(sd * 16.0, 0.0), C_NVG, 2.0)
				draw_line(corner, corner - Vector2(0.0, sy * 14.0), C_NVG, 2.0)
		draw_line(c + Vector2(-28, 0), c + Vector2(-8, 0), C_NVG, 1.6)
		draw_line(c + Vector2(8, 0), c + Vector2(28, 0), C_NVG, 1.6)
		draw_line(c + Vector2(0, -24), c + Vector2(0, -8), C_NVG, 1.6)
		draw_line(c + Vector2(0, 8), c + Vector2(0, 24), C_NVG, 1.6)
		draw_circle(c, 5.0, C_NVG, false, 1.3)

		_draw_txt(Vector2(inner.position.x + 10.0, inner.position.y + 18.0), "ОПС-24Н  ТПВ  ШИРОК", 11, C_NVG, HORIZONTAL_ALIGNMENT_LEFT)
		_draw_txt(Vector2(inner.end.x - 10.0, inner.position.y + 18.0), "ЛД ГОТОВ", 11, C_AMBER, HORIZONTAL_ALIGNMENT_RIGHT)
		_draw_txt(Vector2(inner.position.x + 10.0, inner.end.y - 8.0), "НППУ-23: 450   Б-8В20: 40   АТАКА: 8", 11, C_NVG, HORIZONTAL_ALIGNMENT_LEFT)
		var g_txt := "СТОЯН ТОРМ" if bool(S.get("pbrake", false)) else "ШАССИ УП.Н"
		_draw_txt(Vector2(inner.end.x - 10.0, inner.end.y - 26.0), g_txt, 10, C_CYAN, HORIZONTAL_ALIGNMENT_RIGHT)


# ==============================================================================
# 1. FRONT DASHBOARD (DUAL MFI-10-6M GLASS MFDs + 3 STANDBY DIALS + mAnn)
# ==============================================================================
class Mi35FrontPanel extends Mi35PanelBase:
	var sim_ref: Sim = null

	func _init(s: Sim = null, ps: float = DEF_PS) -> void:
		sim_ref = s
		_ps = ps
		_w = W_FRONT
		_h = H_FRONT

	func _draw() -> void:
		_draw_plate_bg()
		if sim_ref == null:
			return
		var sim := sim_ref
		var S: Dictionary = sim.S
		var el: bool = bool(S.get("elec", false))
		var eu := Sim.euler_yxz(sim.q)
		_standby_pitch = eu.x
		_standby_roll = eu.z

		var lay := front_layout()
		var ann_r := Rect2(
			_to_px(float(lay.ann.cx) - float(lay.ann.w) * 0.5, float(lay.ann.cy) + float(lay.ann.h) * 0.5),
			Vector2(float(lay.ann.w) * _ps, float(lay.ann.h) * _ps)
		)
		draw_rect(ann_r, Color("07090b"))
		var eng: Array = S.get("eng", [{}, {}])
		var e0: Dictionary = eng[0] if eng.size() > 0 else {}
		var e1: Dictionary = eng[1] if eng.size() > 1 else {}
		var apu: Dictionary = S.get("apu", {})
		var fcock: Array = S.get("fcock", [false, false])
		var warn_eng1 := el and bool(fcock[0]) and float(e0.get("ng", 0.0)) < 25.0
		var warn_eng2 := el and bool(fcock[1]) and float(e1.get("ng", 0.0)) < 25.0
		var rpm_low := el and sim.Om < sim.Om0 * 0.85 and (float(e0.get("ng", 0.0)) > 35.0 or float(e1.get("ng", 0.0)) > 35.0)
		var gs := float(S.get("gear_pos", 1.0 if bool(S.get("gear", false)) else 0.0))
		var cells := [
			{t = "ПОЖАР",    on = false, col = C_RED},
			{t = "ОБОР НВ",  on = rpm_low, col = C_RED},
			{t = "ГИДР",     on = el and not bool(S.get("hyd", false)), col = C_AMBER},
			{t = "ОТК ДВ1",  on = warn_eng1, col = C_AMBER},
			{t = "ОТК ДВ2",  on = warn_eng2, col = C_AMBER},
			{t = "ГЕН 1",    on = el and not bool(S.get("genL", false)), col = C_AMBER},
			{t = "ГЕН 2",    on = el and not bool(S.get("genR", false)), col = C_AMBER},
			{t = "ВСУ",      on = el and bool(apu.get("on", false)), col = C_NVG},
			{t = "ОСТ ТОРМ", on = el and bool(S.get("pbrake", false)), col = C_AMBER},
			{t = "ШАССИ УБР", on = el and gs > 0.5, col = C_CYAN},
		]
		var cw := ann_r.size.x / float(cells.size())
		for i in range(cells.size()):
			var cr := Rect2(ann_r.position.x + float(i) * cw + 2.0, ann_r.position.y + 2.0, cw - 4.0, ann_r.size.y - 4.0)
			_draw_ann_cell(cr, str(cells[i].t), bool(cells[i].on), cells[i].col)

		var l_pg: int = int(S.get("mfd_l_page", 0))
		var r_pg: int = int(S.get("mfd_r_page", 2))
		var mfd_l: Dictionary = lay.mfd_l
		var mfd_r: Dictionary = lay.mfd_r
		var rl := Rect2(_to_px(float(mfd_l.cx) - float(mfd_l.w) * 0.5, float(mfd_l.cy) + float(mfd_l.h) * 0.5), Vector2(float(mfd_l.w) * _ps, float(mfd_l.h) * _ps))
		var rr := Rect2(_to_px(float(mfd_r.cx) - float(mfd_r.w) * 0.5, float(mfd_r.cy) + float(mfd_r.h) * 0.5), Vector2(float(mfd_r.w) * _ps, float(mfd_r.h) * _ps))
		_draw_mfd_screen(rl, l_pg, sim, "МФИ-Л")
		_draw_mfd_screen(rr, r_pg, sim, "МФИ-П")

		var g_list: Array = lay.standby
		var ias_kmh := sim.v.length() * 3.6
		var alt_m := fposmod(maxf(0.0, sim.p.y), 1000.0)
		_draw_dial(g_list[0], 0.0, el)
		_draw_dial(g_list[1], ias_kmh, true)
		_draw_dial(g_list[2], alt_m, true)

		_draw_txt(_to_px(0.0, 0.145), "РЕЗЕРВ ПР", 12, C_STENCIL_DIM)
		for sx in [-0.34, 0.0, 0.34]:
			for sy in [-0.19, 0.195]:
				_draw_screw(sx, sy)


# ==============================================================================
# 2. LEFT CONSOLE (APU, FUEL PUMPS, START, DRUM READOUT)
# ==============================================================================
class Mi35LeftConsole extends Mi35PanelBase:
	var sim_ref: Sim = null

	func _init(s: Sim = null, ps: float = DEF_PS) -> void:
		sim_ref = s
		_ps = ps
		_w = W_LEFT
		_h = H_LEFT

	func _draw() -> void:
		_draw_plate_bg()
		if sim_ref == null:
			return
		var sim := sim_ref
		var S: Dictionary = sim.S
		var el: bool = bool(S.get("elec", false))
		var lay := left_layout()

		_draw_txt(_to_px(0.0, 0.428), "ЗАПУСК ВСУ И ДВИГ", 15, C_STENCIL)
		_draw_txt(_to_px(0.0, -0.004), "ТОПЛИВНАЯ СИСТЕМА", 14, C_STENCIL)

		var g_list: Array = lay.gauges
		var apu: Dictionary = S.get("apu", {})
		var apu_t := float(apu.get("egt", 15.0))
		var apu_p := float(apu.get("air", 0.0))
		var eng: Array = S.get("eng", [{}, {}])
		var e0_run := bool(eng[0].get("running", false)) if eng.size() > 0 else false
		var e1_run := bool(eng[1].get("running", false)) if eng.size() > 1 else false
		_draw_dial(g_list[0], apu_t if el else 0.0, el)
		_draw_dial(g_list[1], apu_p if el else 0.0, el)
		_draw_dial(g_list[2], float(S.get("fuel", 0.0)) / 18.0 if el else 0.0, el)
		_draw_dial(g_list[3], 72.0 if (el and (e0_run or e1_run)) else 0.0, el)

		var dr: Dictionary = lay.drum
		var dr_r := Rect2(_to_px(float(dr.cx) - float(dr.w) * 0.5, float(dr.cy) + float(dr.h) * 0.5), Vector2(float(dr.w) * _ps, float(dr.h) * _ps))
		draw_rect(dr_r, C_WELL)
		draw_rect(dr_r, Color("48545e"), false, 2.0)
		_draw_txt(dr_r.get_center() + Vector2(0, 7.0), "%04d кг" % roundi(float(S.get("fuel", 0.0))), 20, C_NVG if el else Color("4a5650"))

		var fy := float(lay.flags_y)
		var fxs: Array = lay.flags_xs
		var fcock: Array = S.get("fcock", [false, false])
		var flags := [
			{t = "АИ-9В", on = el and bool(apu.get("on", false)), col = C_NVG},
			{t = "НАС Р", on = el and bool(S.get("svc", false)), col = C_NVG},
			{t = "НАС 1", on = el and bool(S.get("pL", false)), col = C_NVG},
			{t = "ПК 1",  on = el and bool(fcock[0]), col = C_AMBER},
			{t = "ПК 2",  on = el and bool(fcock[1]), col = C_AMBER},
		]
		for i in range(5):
			var fr := Rect2(_to_px(float(fxs[i]) - 0.0195, fy + 0.011), Vector2(0.039 * _ps, 0.022 * _ps))
			_draw_ann_cell(fr, str(flags[i].t), bool(flags[i].on), flags[i].col)

		for b in lay.buttons:
			_draw_txt(_to_px(float(b.x), float(b.y) - 0.022), str(b.txt), 11, C_STENCIL)
		_draw_txt(_to_px(0.012, 0.244), "ДВ 1 / 2", 11, C_STENCIL_DIM)
		for sw in lay.switches:
			_draw_txt(_to_px(float(sw.x), float(sw.y) - 0.026), str(sw.txt), 11, C_STENCIL)
		for sy in [0.435, 0.195, 0.015, -0.185, -0.425]:
			_draw_screw(-0.105, sy)
			_draw_screw(0.105, sy)


# ==============================================================================
# 3. RIGHT CONSOLE (ELECTRICAL, GENERATORS, NVG LIGHTING, MGB TEMP)
# ==============================================================================
class Mi35RightConsole extends Mi35PanelBase:
	var sim_ref: Sim = null

	func _init(s: Sim = null, ps: float = DEF_PS) -> void:
		sim_ref = s
		_ps = ps
		_w = W_RIGHT
		_h = H_RIGHT

	func _draw() -> void:
		_draw_plate_bg()
		if sim_ref == null:
			return
		var sim := sim_ref
		var S: Dictionary = sim.S
		var el: bool = bool(S.get("elec", false))
		var lay := right_layout()

		_draw_txt(_to_px(-0.055, 0.455), "ЭЛЕКТРОПИТ", 14, C_STENCIL)
		_draw_txt(_to_px(0.058, 0.455), "РЕДУКТОР", 14, C_STENCIL)
		_draw_txt(_to_px(0.0, -0.012), "ВНЕШН СВЕТ И НВГ", 14, C_STENCIL)

		var g_list: Array = lay.gauges
		var v_dc := float(S.get("volts", 0.0))
		if v_dc <= 0.1:
			v_dc = 28.2 if (el and (bool(S.get("genL", false)) or bool(S.get("genR", false)))) else (24.4 if bool(S.get("batt", false)) else 0.0)
		var amp := (115.0 if bool(S.get("genL", false)) else 0.0) + (95.0 if bool(S.get("genR", false)) else 0.0)
		var ac_v := 115.0 if (el and (bool(S.get("genL", false)) or bool(S.get("genR", false)))) else 0.0
		var mgb_t := float(S.get("mgbT", 20.0))
		_draw_dial(g_list[0], v_dc, el)
		_draw_dial(g_list[1], amp if el else 0.0, el)
		_draw_dial(g_list[2], ac_v, el)
		_draw_dial(g_list[3], mgb_t if el else 0.0, el)

		var fy := float(lay.flags_y)
		var fxs: Array = lay.flags_xs
		var flags := [
			{t = "АККУМ", on = bool(S.get("batt", false)), col = C_NVG},
			{t = "ГЕН 1", on = el and bool(S.get("genL", false)), col = C_NVG},
			{t = "ГЕН 2", on = el and bool(S.get("genR", false)), col = C_NVG},
			{t = "АНО",   on = el and bool(S.get("nav", false)), col = C_NVG},
			{t = "ФАРА",  on = el and bool(S.get("ldg", false)), col = C_CYAN},
		]
		for i in range(5):
			var fr := Rect2(_to_px(float(fxs[i]) - 0.020, fy + 0.010), Vector2(0.040 * _ps, 0.020 * _ps))
			_draw_ann_cell(fr, str(flags[i].t), bool(flags[i].on), flags[i].col)

		var apu: Dictionary = S.get("apu", {})
		_draw_txt(_to_px(-0.058, -0.278), "АВТОПУСК", 11, C_NVG if bool(apu.get("on", false)) else C_STENCIL_DIM)
		for sw in lay.switches:
			_draw_txt(_to_px(float(sw.x), float(sw.y) - 0.025), str(sw.txt), 11, C_STENCIL)
		for sy in [0.46, 0.24, 0.01, -0.28, -0.45]:
			_draw_screw(-0.105, sy)
			_draw_screw(0.105, sy)


# ==============================================================================
# 4. OVERHEAD CONSOLE (HYDRAULICS & ROTOR BRAKE)
# ==============================================================================
class Mi35OverheadPanel extends Mi35PanelBase:
	var sim_ref: Sim = null

	func _init(s: Sim = null, ps: float = DEF_PS) -> void:
		sim_ref = s
		_ps = ps
		_w = W_OVERHEAD
		_h = H_OVERHEAD

	func _draw() -> void:
		_draw_plate_bg()
		if sim_ref == null:
			return
		var sim := sim_ref
		var S: Dictionary = sim.S
		var lay := overhead_layout()
		_draw_txt(_to_px(-0.04, 0.052), "ВЕРХНИЙ ЩИТОК (ГИДР / ППС / ТОРМОЗ НВ)", 14, C_STENCIL)
		for sw in lay.switches:
			var col := C_NVG if (str(sw.id) == "mhyd" and bool(S.get("hyd", false))) else C_STENCIL
			_draw_txt(_to_px(float(sw.x), float(sw.y) - 0.032), str(sw.txt), 12, col)
		var rb: Dictionary = lay.rbrake
		var rb_on := bool(S.get("rbrake", false))
		_draw_txt(_to_px(float(rb.x), float(rb.y) + 0.054), str(rb.txt), 12, C_RED if rb_on else C_STENCIL)
		for sx in [-0.215, 0.0, 0.215]:
			for sy in [-0.062, 0.062]:
				_draw_screw(sx, sy)


# ==============================================================================
# 5. LOWER-LEFT RETRACTABLE LANDING GEAR SUB-PANEL (0.16m x 0.15m)
# ==============================================================================
class Mi35GearSubPanel extends Mi35PanelBase:
	var sim_ref: Sim = null
	var heli_ref: HeliBase = null

	func _init(s: Sim = null, ps: float = DEF_PS, h: HeliBase = null) -> void:
		sim_ref = s
		heli_ref = h
		_ps = ps
		_w = W_GEAR
		_h = H_GEAR

	func _draw() -> void:
		_draw_plate_bg()
		var sc := _ps / DEF_PS
		draw_rect(Rect2(Vector2(6.0, 6.0), Vector2(_w * _ps - 12.0, _h * _ps - 12.0)), Color("2c323a"), false, 2.0)
		_draw_txt(_to_px(0.0, 0.056), "ШАССИ", maxi(11, int(13.0 * sc)), C_STENCIL)

		var g_top := _to_px(-0.038, 0.038)
		var g_bot := _to_px(-0.038, -0.022)
		var slot_r := Rect2(g_top - Vector2(6.5 * sc, 4.0 * sc), Vector2(13.0 * sc, g_bot.y - g_top.y + 8.0 * sc))
		draw_rect(slot_r, C_WELL)
		draw_rect(slot_r, Color("48525c"), false, 1.5)
		_draw_txt(_to_px(-0.038, 0.046), "УБРАНО", maxi(9, int(10.0 * sc)), C_STENCIL)
		_draw_txt(_to_px(-0.038, -0.040), "ВЫПУЩЕНО", maxi(8, int(9.0 * sc)), C_STENCIL)

		_draw_txt(_to_px(0.042, -0.008), "КРАН", maxi(9, int(10.0 * sc)), C_STENCIL)
		_draw_txt(_to_px(0.042, -0.052), "ДУБЛИР", maxi(8, int(9.0 * sc)), C_STENCIL_DIM)

		var el := false
		var gs := 0.0
		if sim_ref != null:
			el = bool(sim_ref.S.get("elec", false))
			gs = float(sim_ref.S.get("gear_pos", 1.0 if bool(sim_ref.S.get("gear", false)) else 0.0))
		if heli_ref != null and "gear_state" in heli_ref:
			gs = float(heli_ref.get("gear_state"))
		var transit := el and gs >= 0.1 and gs <= 0.9
		var down_locked := el and gs < 0.1

		var lx_cols := [0.012, 0.036, 0.060]
		var lamp_r := 0.0062 * _ps
		_draw_txt(_to_px(0.036, 0.042), "НОС  ЛЕВ  ПР", maxi(8, int(9.5 * sc)), C_STENCIL_DIM)
		for row in 2:
			var ly_m := 0.028 if row == 0 else 0.008
			for col_i in 3:
				var p := _to_px(lx_cols[col_i], ly_m)
				draw_circle(p, lamp_r * 1.15, Color("20262c"))
				if row == 0:
					var rcol := C_RED if transit else Color("160b0b")
					draw_circle(p, lamp_r * 0.90, rcol)
					if transit:
						draw_circle(p - Vector2(1.5 * sc, 1.5 * sc), lamp_r * 0.25, Color(1.0, 0.85, 0.8, 0.55))
				else:
					var gcol := Color("2ee866") if down_locked else Color("0a170e")
					draw_circle(p, lamp_r * 0.90, gcol)
					if down_locked:
						draw_circle(p - Vector2(1.5 * sc, 1.5 * sc), lamp_r * 0.25, Color(0.85, 1.0, 0.88, 0.55))

		for sx in [-0.070, 0.070]:
			for sy in [-0.064, 0.064]:
				_draw_screw(sx, sy)
