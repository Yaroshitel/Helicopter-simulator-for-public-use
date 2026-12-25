class_name Mi24Panels
## High-resolution 2D SubViewport panel drawers & shared coordinate/layout API for the Mi-24V Hind cockpit.
## Matches contact_sheet.png keyframes #1..#9 and SPEC.md §§4-6 with 1-to-1 alignment for 3D hardware in M2.

const COLOR_TEAL := Color("2b7f7c")
const COLOR_TEAL_DARK := Color("1d5755")
const COLOR_TEAL_LIGHT := Color("3d9a96")
const COLOR_KRINKLE := Color("1a1d21")      # linear maxc ~ 0.015 (in [0.010, 0.025] for mi24_panel.gdshader)
const COLOR_WELL := Color("030405")         # linear maxc < 0.004 (flat inner dial well behind 3D glass)
const COLOR_STENCIL := Color("f0f4f6")
const COLOR_STENCIL_DIM := Color("b8c4cc")
const COLOR_AMBER := Color("ffb830")
const COLOR_RED := Color("ff3428")
const COLOR_GREEN := Color("34e66e")
const COLOR_CYAN := Color("38e0c8")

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

static func get_cyrillic_font() -> Font:
	return Mi24PanelBase.get_cyrillic_font()

static func front_gauges() -> Array:
	return Mi24PanelBase.front_gauges()

static func front_layout() -> Dictionary:
	return Mi24PanelBase.front_layout()

static func gear_layout() -> Dictionary:
	return Mi24PanelBase.gear_layout()

static func left_layout() -> Dictionary:
	return Mi24PanelBase.left_layout()

static func right_layout() -> Dictionary:
	return Mi24PanelBase.right_layout()

static func overhead_layout() -> Dictionary:
	return Mi24PanelBase.overhead_layout()


# ==============================================================================
# SHARED SOVIET PANEL BASE, FONT, LAYOUT DEFINITIONS & DRAWING PRIMITIVES
# ==============================================================================
class Mi24PanelBase extends Gauges:
	const C_TEAL := Color("2b7f7c")
	const C_TEAL_DARK := Color("1d5755")
	const C_TEAL_LIGHT := Color("3d9a96")
	const C_KRINKLE := Color("1a1d21")
	const C_WELL := Color("030405")
	const C_STENCIL := Color("f0f4f6")
	const C_STENCIL_DIM := Color("b8c4cc")
	const C_AMBER := Color("ffb830")
	const C_RED := Color("ff3428")
	const C_GREEN := Color("34e66e")
	const C_CYAN := Color("38e0c8")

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

	static func front_gauges() -> Array:
		var P := PI
		return [
			# Row 1 (upper, y = +0.088)
			{id = "mAsi", x = -0.265, y = 0.088, r = 0.044, o = {
				min = 0, max = 350, a0 = -0.5 * P + 0.24, a1 = 1.5 * P - 0.24,
				maj = 50, mn = 10, lab = [0, 50, 100, 150, 200, 250, 300, 350],
				arcs = [[335, 350, "#e02822", 0.86]], t = "УС-450", t2 = "км/ч"
			}},
			{id = "mAi", x = -0.138, y = 0.088, r = 0.054, draw = "ai"},
			{id = "mAlt", x = -0.008, y = 0.088, r = 0.044, o = {
				min = 0, max = 10, a0 = -0.5 * P, a1 = 1.5 * P,
				maj = 1, mn = 0.2, lab = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
				t = "ВД-10", t2 = "Н ×100м"
			}},
			{id = "mNr", x = 0.118, y = 0.088, r = 0.043, o = {
				min = 0, max = 110, a0 = 0.75 * P, a1 = 2.25 * P,
				maj = 20, mn = 5, lab = [0, 20, 40, 60, 80, 100],
				arcs = [[90, 98, "#2bb24c", 0.85], [98, 102, "#e0b000", 0.85], [102, 110, "#dd2222", 0.85]],
				t = "ИТЭ-1", t2 = "НВ %"
			}},
			{id = "mEgt", x = 0.244, y = 0.088, r = 0.042, o = {
				min = 100, max = 1000, a0 = 0.75 * P, a1 = 2.25 * P,
				maj = 200, mn = 50, lab = [200, 400, 600, 800, 1000],
				arcs = [[450, 850, "#2bb24c", 0.85], [850, 950, "#e0b000", 0.85], [950, 1000, "#dd2222", 0.85]],
				t = "2УТ-6К", t2 = "t° ГАЗ"
			}},
			# Row 2 (lower, y = -0.034)
			{id = "mVsi", x = -0.265, y = -0.034, r = 0.042, o = {
				min = -20, max = 20, a0 = 0.1 * P, a1 = 1.9 * P,
				maj = 10, mn = 2, lab = [-20, -10, 0, 10, 20],
				fmt = func(v): return str(absi(int(v))), t = "ВАР-30", t2 = "м/с"
			}},
			{id = "mHsi", x = -0.138, y = -0.034, r = 0.046, draw = "hsi"},
			{id = "mNg", x = -0.008, y = -0.034, r = 0.043, o = {
				min = 0, max = 110, a0 = 0.75 * P, a1 = 2.25 * P,
				maj = 20, mn = 5, lab = [0, 20, 40, 60, 80, 100],
				arcs = [[66, 98, "#2bb24c", 0.85], [98, 101, "#e0b000", 0.85], [101, 110, "#dd2222", 0.85]],
				t = "ИТЭ-2", t2 = "ТК 1/2 %"
			}},
			{id = "mHyd", x = 0.144, y = -0.034, r = 0.039, o = {
				min = 0, max = 100, a0 = 0.75 * P, a1 = 2.25 * P,
				maj = 25, mn = 5, lab = [0, 50, 100],
				arcs = [[45, 75, "#2bb24c", 0.85]], t = "ГИДРО", t2 = "кгс/см²"
			}},
			{id = "mFuel", x = 0.256, y = -0.034, r = 0.039, o = {
				min = 0, max = 1800, a0 = 0.75 * P, a1 = 2.25 * P,
				maj = 600, mn = 150, lab = [0, 600, 1200, 1800],
				arcs = [[0, 270, "#dd2222", 0.85]], t = "ТОПЛИВО", t2 = "кг"
			}},
			# Row 3 (auxiliary lower corners, y = -0.140)
			{id = "mRalt", x = -0.265, y = -0.140, r = 0.032, o = {
				min = 0, max = 300, a0 = -0.5 * P, a1 = 1.4 * P,
				maj = 50, mn = 10, lab = [0, 100, 200, 300],
				arcs = [[0, 20, "#e0b000", 0.85]], t = "РВ-5", t2 = "м"
			}},
			{id = "mPitch", x = 0.256, y = -0.140, r = 0.032, o = {
				min = 0, max = 16, a0 = 0.75 * P, a1 = 2.25 * P,
				maj = 4, mn = 1, lab = [0, 4, 8, 12, 16],
				arcs = [[14, 16, "#dd2222", 0.85]], t = "УШВ", t2 = "град"
			}},
		]

	static func front_layout() -> Dictionary:
		return {
			w = W_FRONT,
			h = H_FRONT,
			ps = DEF_PS,
			ann_box = {x = 0.0, y = 0.172, w = 0.624, h = 0.025},
			shkala = {x = 0.068, y = -0.034, w = 0.024, h = 0.088},
			gauges = front_gauges(),
		}

	static func gear_layout() -> Dictionary:
		return {
			w = W_GEAR,
			h = H_GEAR,
			ps = DEF_PS,
			lever = Vector2(-0.038, 0.008),
			sw_backup = {id = "decor_gear_bk", x = 0.042, y = -0.032, guard = true, tip = "red"},
			lamps_center = Vector2(0.036, 0.022),
		}

	static func left_layout() -> Dictionary:
		var P := PI
		var gauges := [
			{id = "mApuT", x = -0.068, y = 0.372, r = 0.025, o = {
				min = 0, max = 900, a0 = 0.75 * P, a1 = 2.25 * P,
				maj = 300, mn = 50, lab = [0, 300, 600, 900],
				arcs = [[720, 900, "#dd2222", 0.85]], t = "t°"
			}},
			{id = "mApuP", x = -0.068, y = 0.298, r = 0.025, o = {
				min = 0, max = 4, a0 = 0.75 * P, a1 = 2.25 * P,
				maj = 1, mn = 0.25, lab = [0, 1, 2, 3, 4],
				arcs = [[1.5, 2.6, "#2bb24c", 0.85]], t = "Р"
			}},
		]
		var controls := [
			# Forward bay: AI-9V & Engine Start
			{id = "mapuS", x = 0.012, y = 0.336, kind = "pushbutton", color = Color("2bd24c"), label = "ЗАПУСК АИ-9В"},
			{id = "mapuX", x = 0.078, y = 0.336, kind = "pushbutton", color = Color("d22222"), label = "СТОП АИ-9В"},
			{id = "msel", x = 0.012, y = 0.276, kind = "rotary", r = 0.016, label = "ЛЕВ — ПРАВ"},
			{id = "mstart", x = 0.078, y = 0.276, kind = "pushbutton", color = Color("36d86c"), label = "ЗАПУСК ДВИГ."},
			{id = "mabort", x = 0.078, y = 0.226, kind = "pushbutton", color = Color("d22222"), label = "ПРЕКРАЩ ЗАПУСКА"},
			{id = "decor_bleed", x = -0.068, y = 0.220, kind = "toggle", guard = true, tip = "red", scale = 0.72},
			# Mid-forward bay: R-863 / ARK Radio
			{id = "decor_ark_emerg", x = -0.072, y = 0.066, kind = "toggle", guard = true, tip = "red", scale = 0.78},
			{id = "decor_ark_vol", x = 0.010, y = 0.064, kind = "rotary", r = 0.015, label = "ГРОМК"},
			{id = "decor_ark_freq", x = 0.076, y = 0.064, kind = "rotary", r = 0.015, label = "ЧАСТ"},
			# Mid-aft bay: Fuel / Fire / Wiper bank
			{id = "decor_wiper_l", x = -0.086, y = -0.105, kind = "toggle", tip = "white", scale = 0.82},
			{id = "msvc", x = -0.043, y = -0.105, kind = "toggle", tip = "white", scale = 0.84},
			{id = "mpL", x = 0.000, y = -0.105, kind = "toggle", tip = "white", scale = 0.84},
			{id = "mfcL", x = 0.043, y = -0.105, kind = "toggle", guard = true, tip = "red", scale = 0.84},
			{id = "mfcR", x = 0.086, y = -0.105, kind = "toggle", guard = true, tip = "red", scale = 0.84},
			# Aft bay: Condition lever gate coordinates (referenced by M2 inner ledge & console)
			{id = "mcondL", x = 0.045, y = -0.315, kind = "lever_slot", y_min = -0.385, y_max = -0.245, label = "ЛЕВ"},
			{id = "mcondR", x = 0.088, y = -0.315, kind = "lever_slot", y_min = -0.385, y_max = -0.245, label = "ПРАВ"},
		]
		return {
			w = W_LEFT,
			h = H_LEFT,
			ps = DEF_PS,
			gauges = gauges,
			controls = controls,
			drum_rect = {x = 0.044, y = 0.125, w = 0.105, h = 0.026},
		}

	static func right_layout() -> Dictionary:
		var P := PI
		var gauges := [
			{id = "mVolt", x = -0.082, y = 0.385, r = 0.024, o = {
				min = 0, max = 30, a0 = 0.75 * P, a1 = 2.25 * P,
				maj = 10, mn = 2, lab = [0, 10, 20, 30],
				arcs = [[24, 29, "#2bb24c", 0.85]], t = "0-30 В"
			}},
			{id = "mAmp", x = -0.028, y = 0.385, r = 0.021, o = {
				min = -60, max = 60, a0 = 0.75 * P, a1 = 2.25 * P,
				maj = 60, mn = 15, lab = [-60, 0, 60], t = "АМП"
			}},
			{id = "mAcVolt", x = -0.080, y = 0.162, r = 0.023, o = {
				min = 0, max = 150, a0 = 0.75 * P, a1 = 2.25 * P,
				maj = 50, mn = 10, lab = [0, 50, 100, 150],
				arcs = [[110, 120, "#2bb24c", 0.85]], t = "115 В"
			}},
			{id = "mMgb", x = 0.058, y = 0.390, r = 0.025, o = {
				min = 0, max = 8, a0 = 0.75 * P, a1 = 2.25 * P,
				maj = 2, mn = 0.5, lab = [0, 4, 8],
				arcs = [[2.5, 5.0, "#2bb24c", 0.85]], t = "СЕКЦ НВ"
			}},
		]
		var controls := [
			# DC Power (ПОСТОЯННЫЙ ТОК)
			{id = "batt", x = -0.092, y = 0.295, kind = "toggle", tip = "yellow", scale = 0.80},
			{id = "decor_vu6a", x = -0.058, y = 0.295, kind = "toggle", tip = "white", scale = 0.78},
			{id = "decor_aer", x = -0.024, y = 0.295, kind = "toggle", tip = "white", scale = 0.78},
			# AC Power (ПЕРЕМЕННЫЙ ТОК)
			{id = "decor_ac_sel", x = -0.028, y = 0.162, kind = "rotary", r = 0.016, label = "ПРОВЕРКА"},
			{id = "mgenL", x = -0.092, y = 0.070, kind = "toggle", tip = "yellow", scale = 0.80},
			{id = "mgenR", x = -0.058, y = 0.070, kind = "toggle", tip = "yellow", scale = 0.80},
			{id = "decor_preob", x = -0.024, y = 0.070, kind = "toggle", tip = "white", scale = 0.78},
			# Red Night Lighting & ECS (КРАСНЫЙ ПОДСВЕТ)
			{id = "dome", x = 0.026, y = 0.125, kind = "toggle", tip = "white", scale = 0.82},
			{id = "decor_dim_board", x = 0.080, y = 0.145, kind = "rotary", r = 0.013, label = "ДОСКА"},
			{id = "decor_dim_cons", x = 0.080, y = 0.095, kind = "rotary", r = 0.013, label = "ПУЛЬТЫ"},
			{id = "decor_ecs_filt", x = 0.032, y = 0.048, kind = "toggle", tip = "white", scale = 0.72},
			{id = "decor_ecs_temp", x = 0.082, y = 0.048, kind = "rotary", r = 0.011, label = "ЗАДАТЧИК Т"},
			# Radio-navigation (РАДИОНАВИГАЦИЯ)
			{id = "decor_ralt_sw", x = -0.088, y = -0.100, kind = "toggle", tip = "white", scale = 0.78},
			{id = "decor_diss", x = -0.044, y = -0.100, kind = "toggle", tip = "white", scale = 0.78},
			{id = "decor_dvs", x = 0.000, y = -0.100, kind = "toggle", tip = "white", scale = 0.78},
			{id = "decor_gyro", x = 0.044, y = -0.100, kind = "toggle", tip = "white", scale = 0.78},
			{id = "decor_kurs", x = 0.088, y = -0.100, kind = "toggle", tip = "white", scale = 0.78},
			{id = "nav", x = -0.088, y = -0.178, kind = "toggle", tip = "white", scale = 0.84},
			{id = "mbeacon", x = -0.044, y = -0.178, kind = "toggle", tip = "red", scale = 0.84},
			{id = "ldg", x = 0.000, y = -0.178, kind = "toggle", tip = "white", scale = 0.84},
			{id = "decor_siren", x = 0.044, y = -0.178, kind = "toggle", tip = "white", scale = 0.78},
			{id = "decor_sro_r", x = 0.088, y = -0.178, kind = "toggle", guard = true, tip = "red", scale = 0.78},
			{id = "decor_nav_k1", x = -0.006, y = -0.258, kind = "rotary", r = 0.013, label = "ЗАПИСЬ"},
			{id = "decor_nav_k2", x = 0.036, y = -0.258, kind = "rotary", r = 0.013, label = "ПОДСВЕТ"},
			# Parking brake reference (also placed on inner-front lip by M2)
			{id = "mpbrake", x = -0.095, y = 0.440, kind = "lever_lip", label = "СТОЯН ТОРМ"},
		]
		return {
			w = W_RIGHT,
			h = H_RIGHT,
			ps = DEF_PS,
			gauges = gauges,
			controls = controls,
			azs_grid = {x = 0.058, y = 0.285, cols = 4, rows = 3, dx = 0.022, dy = 0.028},
			autopusk_pos = Vector2(-0.058, -0.254),
		}

	static func overhead_layout() -> Dictionary:
		return {
			w = W_OVERHEAD,
			h = H_OVERHEAD,
			ps = DEF_PS,
			controls = [
				{id = "mhyd", x = -0.165, y = -0.008, kind = "toggle", tip = "yellow", scale = 0.88},
				{id = "decor_pvd", x = -0.105, y = -0.008, kind = "toggle", tip = "white", scale = 0.84},
				{id = "decor_wiper_oh", x = -0.045, y = -0.008, kind = "toggle", tip = "white", scale = 0.84},
				{id = "decor_fan_oh", x = 0.015, y = -0.008, kind = "toggle", tip = "white", scale = 0.84},
				{id = "rbrake", x = 0.170, y = -0.008, kind = "lever_slot", y_min = -0.046, y_max = 0.036, label = "ТОРМОЗ НВ"},
			],
			azs_grid = {x = 0.090, y = -0.006, cols = 2, rows = 2, dx = 0.034, dy = 0.036},
		}

	func _init() -> void:
		super._init()
		font = get_cyrillic_font()
		PS = DEF_PS

	func _sc() -> float:
		return PS / 1400.0

	func _sim_ref() -> Sim:
		if heli != null and "sim" in heli:
			return heli.sim
		return null

	func _gear_val() -> float:
		if heli != null and "gear_state" in heli:
			return float(heli.gear_state)
		return 0.0

	## Weathered Soviet #2b7f7c base frame with multi-ring contact AO, patina bands, and matte-black #1a1d21 krinkle sub-plates
	func draw_soviet_frame(subplates: Array = []) -> void:
		draw_rect(Rect2(Vector2.ZERO, size), C_TEAL)
		# Subtle weathered patina shading & upper glare-shield overhang gradient
		for i in 10:
			var f := float(i) / 10.0
			draw_rect(Rect2(0, f * size.y * 0.22, size.x, size.y * 0.024), Color(0, 0, 0, (1.0 - f) * 0.18))
		# Outer structural rib bevel
		draw_rect(Rect2(2, 2, size.x - 4, size.y - 4), C_TEAL_LIGHT, false, 2.0)
		draw_rect(Rect2(5, 5, size.x - 10, size.y - 10), C_TEAL_DARK, false, 2.0)

		for sp in subplates:
			var r: Rect2 = sp[0]
			var title: String = sp[1] if sp.size() > 1 else ""
			var fill_col: Color = sp[2] if sp.size() > 2 else C_KRINKLE
			# Multi-ring 2D contact AO cast onto the turquoise frame under each modular sub-plate
			draw_rect(r.grow(7.0), Color(0.01, 0.03, 0.03, 0.20))
			draw_rect(r.grow(4.0), Color(0.01, 0.02, 0.02, 0.34))
			draw_rect(r.grow(1.5), Color(0.0, 0.01, 0.01, 0.55))
			# Matte-black krinkle sub-plate (#1a1d21 -> linear ~0.015)
			draw_rect(r, fill_col)
			# Machined chamfer border
			draw_line(r.position, Vector2(r.end.x, r.position.y), Color(0, 0, 0, 0.72), 2.0)
			draw_line(r.position, Vector2(r.position.x, r.end.y), Color(0, 0, 0, 0.72), 2.0)
			draw_line(Vector2(r.position.x, r.end.y), r.end, Color(0.28, 0.36, 0.38, 0.45), 1.5)
			draw_line(Vector2(r.end.x, r.position.y), r.end, Color(0.28, 0.36, 0.38, 0.45), 1.5)
			# Slotted corner screws
			var inset := minf(9.0 * _sc(), minf(r.size.x, r.size.y) * 0.16)
			for cx in [r.position.x + inset, r.end.x - inset]:
				for cy in [r.position.y + inset, r.end.y - inset]:
					draw_screw_2d(Vector2(cx, cy), 3.3 * _sc())
			if title != "":
				var fsz := 10.0 * _sc()
				var tw := font.get_string_size(title, HORIZONTAL_ALIGNMENT_LEFT, -1, int(fsz)).x + 12.0 * _sc()
				if tw > r.size.x - 8.0 * _sc():
					fsz = 7.4 * _sc()
					tw = minf(r.size.x - 6.0 * _sc(), font.get_string_size(title, HORIZONTAL_ALIGNMENT_LEFT, -1, int(fsz)).x + 10.0 * _sc())
				var tx := r.get_center().x
				var ty := r.position.y + 8.0 * _sc()
				draw_rect(Rect2(tx - tw * 0.5, ty - 6.5 * _sc(), tw, 13.0 * _sc()), C_TEAL_DARK)
				draw_rect(Rect2(tx - tw * 0.5, ty - 6.5 * _sc(), tw, 13.0 * _sc()), C_TEAL_LIGHT, false, 1.0)
				txt(title, Vector2(tx, ty), fsz, C_STENCIL)

	func draw_screw_2d(p: Vector2, r: float) -> void:
		draw_circle(p + Vector2(0.8, 1.0), r * 1.25, Color(0, 0, 0, 0.45))
		draw_circle(p, r, Color("485058"))
		draw_circle(p, r * 0.78, Color("8a949e"))
		var ang := fposmod(p.x * 0.13 + p.y * 0.07, PI)
		var dv := Vector2(cos(ang), sin(ang)) * r * 0.68
		draw_line(p - dv, p + dv, Color("14171a"), maxf(1.2, r * 0.34))

	## Deeply recessed Soviet round dial with multi-ring contact AO + #030405 linear well
	func soviet_dial(g: Dictionary) -> void:
		var c := P2(float(g.x), float(g.y))
		var Rr: float = float(g.r) * PS
		# Multi-ring 2D contact AO under flange & outer bezel
		draw_circle(c + Vector2(0, Rr * 0.05), Rr * 1.25, Color(0, 0, 0, 0.22))
		draw_circle(c + Vector2(0, Rr * 0.03), Rr * 1.17, Color(0, 0, 0, 0.34))
		draw_circle(c + Vector2(0, Rr * 0.02), Rr * 1.11, Color(0, 0, 0, 0.52))
		# Square Soviet instrument mounting flange shadow
		var fr := Rr * 1.08
		draw_rect(Rect2(c - Vector2(fr, fr), Vector2(fr * 2.0, fr * 2.0)), Color(0.015, 0.02, 0.025, 0.55))
		# Bezel surround + deep linear-dark well (#030405 -> maxc_lin < 0.004)
		draw_circle(c, Rr * 1.07, Color("06080a"))
		draw_arc(c, Rr * 1.03, 0, TAU, 56, Color("2e333a"), Rr * 0.065, true)
		draw_arc(c, Rr * 1.04, -2.55, -0.60, 28, Color("7e8892"), Rr * 0.024, true)
		draw_circle(c, Rr * 0.98, C_WELL)
		# Upper inner bezel cast shadow inside the well
		draw_arc(c, Rr * 0.92, -2.75, -0.40, 28, Color(0.0, 0.0, 0.0, 0.55), Rr * 0.10, true)

		if not g.has("o") or g.o is not Dictionary:
			return
		var o: Dictionary = g.o
		for ar in o.get("arcs", []):
			var rr: float = ar[3] if ar.size() > 3 else 0.86
			draw_arc(c, Rr * rr, A(g, float(ar[0])), A(g, float(ar[1])), 28, Color(ar[2]), Rr * 0.09, true)
		var v: float = float(o.min)
		var safety := 0
		while v <= float(o.max) + 1e-6 and safety < 240:
			safety += 1
			var q := (v - float(o.min)) / float(o.maj)
			var big := absf(q - roundf(q)) < 1e-3
			var a := A(g, v)
			var d := Vector2(cos(a), sin(a))
			draw_line(c + d * Rr * 0.94, c + d * Rr * (0.73 if big else 0.84), C_STENCIL, Rr * (0.044 if big else 0.022), true)
			v += float(o.mn)
		var small: bool = float(g.r) <= 0.033
		for lv in o.lab:
			var a := A(g, float(lv))
			var s: String = o.fmt.call(lv) if o.has("fmt") else _num(float(lv))
			txt(s, c + Vector2(cos(a), sin(a)) * Rr * 0.57, Rr * (0.22 if small else 0.165), C_STENCIL)
		txt(str(o.t), c + Vector2(0, Rr * 0.28), Rr * (0.155 if small else 0.112), C_STENCIL_DIM)
		if o.has("t2"):
			txt(str(o.t2), c + Vector2(0, Rr * 0.44), Rr * (0.135 if small else 0.102), Color("98a6b0"))

		var gid := str(g.get("id", ""))
		if gid == "mAlt":
			var kr := Rect2(c + Vector2(Rr * 0.28, -Rr * 0.12), Vector2(Rr * 0.46, Rr * 0.24))
			draw_rect(kr, C_WELL)
			draw_rect(kr, Color("6c7680"), false, 1.4)
			txt("1013", kr.get_center(), Rr * 0.125, C_STENCIL)
		if gid in ["mEgt", "mNg"]:
			txt("1", c + Vector2(-Rr * 0.20, -Rr * 0.22), Rr * 0.13, C_STENCIL)
			txt("2", c + Vector2(Rr * 0.20, -Rr * 0.22), Rr * 0.13, Color("ffd166"))

	## Soviet AGB-3K / PKP-72 attitude indicator: horizon moves with pitch, aircraft symbol rolls with bank
	func soviet_ai(g: Dictionary, pit: float, rol: float, el: bool) -> void:
		var c := P2(float(g.x), float(g.y))
		var Rr: float = float(g.r) * PS * 0.93
		draw_circle(c, Rr, Color("5a381e"))
		_fill_half(c, Rr, Vector2(0, -1), pit * Rr * 2.1, Color("296ab0"))
		var hy := c.y + pit * Rr * 2.1
		if absf(hy - c.y) < Rr:
			var dx := sqrt(maxf(0.0, Rr * Rr - (hy - c.y) * (hy - c.y)))
			draw_line(Vector2(c.x - dx, hy), Vector2(c.x + dx, hy), C_STENCIL, 2.2)
		for p in [-20, -10, 10, 20]:
			var yy := hy - float(p) * PI / 180.0 * Rr * 2.1
			if absf(yy - c.y) < Rr * 0.88:
				var hw := Rr * (0.28 if abs(p) == 10 else 0.18)
				draw_line(Vector2(c.x - hw, yy), Vector2(c.x + hw, yy), C_STENCIL, 1.8)
		for b in [-60, -30, -15, 0, 15, 30, 60]:
			var a := -PI / 2.0 + deg_to_rad(b)
			draw_line(c + Vector2(cos(a), sin(a)) * Rr * 0.85, c + Vector2(cos(a), sin(a)) * Rr * 0.98, C_STENCIL, 1.8)
		draw_set_transform(c, rol if el else 0.0, Vector2.ONE)
		var ycol := Color("ffd030")
		draw_line(Vector2(-Rr * 0.68, 0), Vector2(-Rr * 0.13, 0), Color.BLACK, 6.5)
		draw_line(Vector2(Rr * 0.13, 0), Vector2(Rr * 0.68, 0), Color.BLACK, 6.5)
		draw_line(Vector2(-Rr * 0.68, 0), Vector2(-Rr * 0.13, 0), ycol, 4.0)
		draw_line(Vector2(Rr * 0.13, 0), Vector2(Rr * 0.68, 0), ycol, 4.0)
		draw_line(Vector2(0, -Rr * 0.10), Vector2(0, -Rr * 0.30), ycol, 3.6)
		draw_circle(Vector2.ZERO, Rr * 0.065, ycol)
		draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE)
		if not el:
			var fr := Rect2(c + Vector2(Rr * 0.14, Rr * 0.32), Vector2(Rr * 0.44, Rr * 0.22))
			draw_rect(fr, Color("cc2222"))
			txt("АГБ", fr.get_center(), Rr * 0.14, C_STENCIL)

	## Segmented Soviet annunciator tile (centered at x_m, y_m)
	func soviet_ann(x_m: float, y_m: float, w_m: float, h_m: float, label: String, col: Color, on: bool, fsz_1400 := 10.0) -> void:
		var c := P2(x_m, y_m)
		var sz := Vector2(w_m * PS, h_m * PS)
		var r := Rect2(c - sz * 0.5, sz)
		draw_rect(r.grow(3.0 * _sc()), Color(0, 0, 0, 0.55))
		draw_rect(r.grow(1.5 * _sc()), Color("384048"), false, 1.3)
		if on:
			draw_rect(r.grow(3.5 * _sc()), Color(col, 0.28))
			draw_rect(r, col)
			draw_rect(Rect2(r.position + Vector2(2, 2), Vector2(r.size.x - 4, r.size.y * 0.26)), Color(1, 1, 1, 0.22))
			txt(label, r.get_center(), fsz_1400 * _sc(), Color("120804"))
		else:
			draw_rect(r, Color("101316"))
			draw_rect(r.grow(-1.0), Color("242930"), false, 1.0)
			txt(label, r.get_center(), fsz_1400 * _sc(), Color("6a747e"))

	## Recessed Soviet toggle escutcheon with Cyrillic ON/OFF ticks and contact AO
	func soviet_switch_box(x_m: float, y_m: float, label: String, top_txt := "ВКЛ", bot_txt := "ОТКЛ", guarded := false, fsz_1400 := 9.0) -> void:
		var c := P2(x_m, y_m)
		var sc := _sc()
		var bw := (44.0 if guarded else 36.0) * sc
		var bh := 50.0 * sc
		var box := Rect2(c - Vector2(bw * 0.5, bh * 0.5), Vector2(bw, bh))
		draw_rect(box.grow(2.5 * sc), Color(0, 0, 0, 0.40))
		draw_rect(box, Color("0d1013"))
		draw_rect(box, Color("d4a020") if guarded else Color(0.45, 0.52, 0.56, 0.50), false, 1.3)
		if guarded:
			draw_line(box.position, box.position + Vector2(7 * sc, 0), Color("e6b822"), 2.2)
			draw_line(box.position, box.position + Vector2(0, 7 * sc), Color("e6b822"), 2.2)
			draw_line(Vector2(box.end.x, box.position.y), Vector2(box.end.x - 7 * sc, box.position.y), Color("e6b822"), 2.2)
			draw_line(Vector2(box.end.x, box.position.y), Vector2(box.end.x, box.position.y + 7 * sc), Color("e6b822"), 2.2)
		if label != "":
			txt(label, Vector2(c.x, box.position.y - 8.5 * sc), fsz_1400 * sc, C_STENCIL)
		if top_txt != "":
			txt(top_txt, Vector2(c.x, c.y - 17.5 * sc), 7.2 * sc, C_STENCIL_DIM)
		if bot_txt != "":
			txt(bot_txt, Vector2(c.x, c.y + 18.5 * sc), 7.2 * sc, Color("8c98a2"))

	## Recessed ring AO + markings for pushbutton or rotary knob
	func soviet_ctrl_pad(x_m: float, y_m: float, r_m: float, label: String, col_ring := Color("56626a"), fsz_1400 := 9.0, y_lbl_off := -1.0) -> void:
		var c := P2(x_m, y_m)
		var Rr := r_m * PS
		draw_circle(c, Rr * 1.26, Color(0, 0, 0, 0.42))
		draw_circle(c, Rr * 1.08, Color("0c0e11"))
		draw_arc(c, Rr * 1.04, 0, TAU, 28, col_ring, 1.5 * _sc(), true)
		if label != "":
			var ly := (c.y - Rr - 9.0 * _sc()) if y_lbl_off < 0.0 else (c.y + y_lbl_off * PS)
			txt(label, Vector2(c.x, ly), fsz_1400 * _sc(), C_STENCIL)

	## Klixon-style AZS circuit breaker 2D pad grid
	func draw_azs_matrix(cx_m: float, cy_m: float, cols: int, rows: int, dx_m: float, dy_m: float, labels: Array = []) -> void:
		var x0 := cx_m - float(cols - 1) * dx_m * 0.5
		var y0 := cy_m + float(rows - 1) * dy_m * 0.5
		var idx := 0
		for r in rows:
			for c in cols:
				var p := P2(x0 + c * dx_m, y0 - r * dy_m)
				var rr := 8.5 * _sc()
				draw_circle(p, rr * 1.35, Color(0, 0, 0, 0.45))
				draw_circle(p, rr, Color("24292f"))
				draw_arc(p, rr * 0.92, 0, TAU, 16, Color("aeb8c2"), 1.3 * _sc(), true)
				draw_circle(p, rr * 0.54, Color("0c0e11"))
				if idx < labels.size() and str(labels[idx]) != "":
					txt(str(labels[idx]), p + Vector2(0, rr + 5.5 * _sc()), 6.2 * _sc(), C_STENCIL_DIM)
				idx += 1


# ==============================================================================
# 1. MI-24 FRONT INSTRUMENT DASHBOARD (0.72m x 0.41m)
# ==============================================================================
class Mi24FrontPanel extends Mi24PanelBase:
	var gauges_def: Array = []

	func _init() -> void:
		super._init()
		gauges_def = front_gauges()

	func _draw() -> void:
		var sc := _sc()
		var sim := _sim_ref()
		var S: Dictionary = sim.S if sim != null else {}
		var el: bool = bool(S.get("elec", false))
		var e := Sim.euler_yxz(sim.q) if sim != null else Vector3.ZERO
		var hdg := fposmod(-rad_to_deg(e.y), 360.0)
		var vb := (sim.q.inverse() * (sim.v - sim.wind)) if sim != null else Vector3.ZERO
		var ias_kmh := maxf(0.0, -vb.z * 3.6)
		var alt_m := maxf(0.0, sim.p.y) if sim != null else 0.0
		var agl_m := maxf(0.0, sim.agl) if sim != null else 0.0
		var vs_ms := sim.v.y if sim != null else 0.0
		var nr := clampf(sim.Om / maxf(sim.Om0, 0.1) * 100.0, 0.0, 120.0) if sim != null else 0.0
		var eng_arr: Array = S.get("eng", [{}, {}])
		var eng0: Dictionary = eng_arr[0] if eng_arr.size() > 0 else {}
		var eng1: Dictionary = eng_arr[1] if eng_arr.size() > 1 else {}
		var ng0 := clampf(float(eng0.get("ng", 0.0)), 0.0, 115.0)
		var ng1 := clampf(float(eng1.get("ng", 0.0)), 0.0, 115.0)
		var egt0 := clampf(float(eng0.get("egt", 15.0)), 100.0, 1000.0)
		var egt1 := clampf(float(eng1.get("egt", 15.0)), 100.0, 1000.0)
		var hyd_p := float(S.get("hydP", 0.0)) if el else 0.0
		var hyd_b := float(S.get("hydB", 0.0)) if el else 0.0
		var fuel_kg := clampf(float(S.get("fuel", 1800.0)), 0.0, 1800.0) if el else 0.0
		var pitch_deg := clampf(sim.th * 57.3, 0.0, 16.0) if sim != null else 1.0
		var gstate := _gear_val()

		# Sub-plates: left flight instruments (ПИЛОТАЖНЫЕ) and right engines/systems (ДВИГАТЕЛИ)
		var r_flight := Rect2(P2(-0.332, 0.152), Vector2(0.380 * PS, 0.340 * PS))
		var r_eng := Rect2(P2(0.052, 0.152), Vector2(0.280 * PS, 0.340 * PS))
		var r_ann := Rect2(P2(-0.318, 0.190), Vector2(0.636 * PS, 0.034 * PS))
		draw_soviet_frame([
			[r_ann, "", C_KRINKLE],
			[r_flight, "ПИЛОТАЖНЫЕ", C_KRINKLE],
			[r_eng, "ДВИГАТЕЛИ", C_KRINKLE],
		])

		txt("МИ-24В · ПАНЕЛЬ ПРИБОРОВ", P2(-0.138, -0.172), 9.5 * sc, C_STENCIL)
		txt("УШВ · ГИДРО · ТОПЛИВО", P2(0.144, -0.172), 9.5 * sc, C_STENCIL)

		# 8 segmented top annunciators (mAnn)
		var apu_d: Dictionary = S.get("apu", {})
		var apu_lit := bool(apu_d.get("on", false)) or bool(apu_d.get("start", false))
		var eng_out := bool(sim.fail.get("eng_out", false)) if sim != null else false
		var anns := [
			["ОПАСН ОБОР", C_RED, bool(S.get("low", false))],
			["ТОРМ НВ", C_AMBER, bool(S.get("rbrake", false))],
			["АВТОПИЛОТ", C_GREEN, bool(S.get("sas", false))],
			["ГИДРО ОСН", C_RED, float(S.get("hydP", 0.0)) < 30.0],
			["ШАССИ УБР", C_CYAN, gstate > 0.5],
			["АИ-9В", C_GREEN if bool(apu_d.get("on", false)) else C_AMBER, apu_lit],
			["СТОЯН ТОРМ", C_AMBER, bool(S.get("pbrake", false))],
			["ПОЖАР", C_RED, eng_out],
		]
		var total_w := 0.616
		var step := total_w / float(anns.size())
		var x_start := -total_w * 0.5 + step * 0.5
		for i in anns.size():
			soviet_ann(x_start + i * step, 0.172, step * 0.92, 0.024, anns[i][0], anns[i][1], el and bool(anns[i][2]), 8.5)

		# 12 recessed 3D gauges
		for g in gauges_def:
			soviet_dial(g)
			var gid := str(g.id)
			match gid:
				"mAsi":
					needle(g, A(g, clampf(ias_kmh, 0.0, 350.0)), 0.84, 0.05, C_STENCIL)
				"mAi":
					soviet_ai(g, e.x if el else 0.0, -e.z if el else 0.0, el)
				"mAlt":
					needle(g, A(g, fmod(alt_m, 1000.0) / 100.0), 0.85, 0.042, C_STENCIL)
					needle(g, A(g, fmod(alt_m, 10000.0) / 1000.0), 0.54, 0.075, C_STENCIL)
				"mNr":
					needle(g, A(g, clampf(nr, 0.0, 110.0)), 0.82, 0.052, Color("ffd166"))
				"mEgt":
					needle(g, A(g, clampf(egt0, 100.0, 1000.0)), 0.84, 0.045, C_STENCIL)
					needle(g, A(g, clampf(egt1, 100.0, 1000.0)), 0.64, 0.055, Color("ffd166"))
				"mVsi":
					needle(g, A(g, clampf(vs_ms, -20.0, 20.0)), 0.82, 0.048, C_STENCIL)
				"mHsi":
					compass(g, hdg, el, 0.19)
				"mNg":
					needle(g, A(g, clampf(ng0, 0.0, 110.0)), 0.84, 0.045, C_STENCIL)
					needle(g, A(g, clampf(ng1, 0.0, 110.0)), 0.64, 0.055, Color("ffd166"))
				"mHyd":
					needle(g, A(g, clampf(hyd_p, 0.0, 100.0)), 0.84, 0.045, C_STENCIL)
					needle(g, A(g, clampf(hyd_b, 0.0, 100.0)), 0.64, 0.055, Color("ffd166"))
				"mFuel":
					needle(g, A(g, clampf(fuel_kg, 0.0, 1800.0)), 0.82, 0.05, C_STENCIL)
				"mRalt":
					needle(g, A(g, clampf(agl_m, 0.0, 300.0) if el else 0.0), 0.82, 0.05, C_STENCIL)
				"mPitch":
					needle(g, A(g, clampf(pitch_deg, 0.0, 16.0)), 0.82, 0.05, C_STENCIL)

		# Vertical ШКАЛА trim/pitch tape at x = +0.068, y = -0.034 (w = 0.024, h = 0.088)
		_draw_shkala(sim)

	func _draw_shkala(sim: Sim) -> void:
		var sc := _sc()
		var c := P2(0.068, -0.034)
		var sz := Vector2(0.024 * PS, 0.088 * PS)
		var r := Rect2(c - sz * 0.5, sz)
		draw_rect(r.grow(4.0 * sc), Color(0, 0, 0, 0.45))
		draw_rect(r.grow(1.5 * sc), Color("3c444c"))
		draw_rect(r, C_WELL)
		draw_rect(r, Color("727c86"), false, 1.4)
		txt("ШКАЛА", Vector2(c.x, r.position.y - 8.5 * sc), 7.5 * sc, C_STENCIL)
		for k in 6:
			var frac := float(k) / 5.0
			var ty := lerpf(r.end.y - 10.0 * sc, r.position.y + 10.0 * sc, frac)
			draw_line(Vector2(r.position.x + 3.0 * sc, ty), Vector2(r.position.x + 11.0 * sc, ty), C_STENCIL, 1.4 * sc)
			txt(str(k * 2), Vector2(r.end.x - 9.0 * sc, ty), 7.0 * sc, C_STENCIL_DIM)
		var coll_f := clampf(sim.C.coll, 0.0, 1.0) if sim != null else 0.25
		var py := lerpf(r.end.y - 10.0 * sc, r.position.y + 10.0 * sc, coll_f)
		var ptr := PackedVector2Array([
			Vector2(r.position.x + 2.0 * sc, py - 3.5 * sc),
			Vector2(r.position.x + 15.0 * sc, py),
			Vector2(r.position.x + 2.0 * sc, py + 3.5 * sc),
		])
		draw_colored_polygon(ptr, C_AMBER)


# ==============================================================================
# 2. MI-24 LOWER-LEFT LANDING GEAR SUB-PANEL (0.16m x 0.15m)
# ==============================================================================
class Mi24GearSubPanel extends Mi24PanelBase:
	func _draw() -> void:
		var sc := _sc()
		var r_in := Rect2(P2(-0.072, 0.066), Vector2(0.144 * PS, 0.132 * PS))
		draw_soviet_frame([[r_in, "ШАССИ", C_KRINKLE]])

		var g_top := P2(-0.038, 0.038)
		var g_bot := P2(-0.038, -0.022)
		draw_rect(Rect2(g_top - Vector2(6.5 * sc, 4 * sc), Vector2(13 * sc, g_bot.y - g_top.y + 8 * sc)), C_WELL)
		draw_rect(Rect2(g_top - Vector2(6.5 * sc, 4 * sc), Vector2(13 * sc, g_bot.y - g_top.y + 8 * sc)), Color("5c646c"), false, 1.2)
		txt("УБРАНО", P2(-0.038, 0.050), 7.8 * sc, C_STENCIL)
		txt("ВЫПУЩЕНО", P2(-0.038, -0.036), 7.4 * sc, C_STENCIL)

		soviet_switch_box(0.042, -0.032, "КРАН", "ОСНОВН", "ДУБЛИР", true, 7.2)

		var gs := _gear_val()
		var sim := _sim_ref()
		var el: bool = bool(sim.S.get("elec", false)) if sim != null else false
		var transit := el and gs >= 0.1 and gs <= 0.9
		var down_locked := el and gs < 0.1
		var lx_cols := [0.012, 0.036, 0.060]
		var lamp_r := 6.0 * sc
		txt("НОС  ЛЕВ  ПР", P2(0.036, 0.046), 6.5 * sc, C_STENCIL_DIM)
		for row in 2:
			var ly_m := 0.028 if row == 0 else 0.008
			for col_i in 3:
				var p := P2(lx_cols[col_i], ly_m)
				draw_circle(p, lamp_r * 1.28, Color(0, 0, 0, 0.6))
				draw_circle(p, lamp_r * 1.05, Color("3c444c"))
				if row == 0:
					var lcol := Color("ff3a28") if transit else Color("1d1111")
					draw_circle(p, lamp_r * 0.85, lcol)
					if transit:
						draw_circle(p - Vector2(1.5 * sc, 1.5 * sc), lamp_r * 0.25, Color(1, 0.85, 0.8, 0.55))
				else:
					var gcol := Color("2ee866") if down_locked else Color("0d1c12")
					draw_circle(p, lamp_r * 0.85, gcol)
					if down_locked:
						draw_circle(p - Vector2(1.5 * sc, 1.5 * sc), lamp_r * 0.25, Color(0.85, 1, 0.88, 0.55))


# ==============================================================================
# 3. MI-24 LEFT CONSOLE (ЛЕВЫЙ ПУЛЬТ, 0.24m x 0.90m)
# ==============================================================================
class Mi24LeftConsole extends Mi24PanelBase:
	var lay: Dictionary = {}

	func _init() -> void:
		super._init()
		lay = left_layout()

	func _draw() -> void:
		var sc := _sc()
		var sim := _sim_ref()
		var S: Dictionary = sim.S if sim != null else {}
		var el: bool = bool(S.get("elec", false))
		var apu: Dictionary = S.get("apu", {})

		var sp_apu_ga := Rect2(P2(-0.112, 0.428), Vector2(0.088 * PS, 0.224 * PS))
		var sp_start := Rect2(P2(-0.018, 0.428), Vector2(0.130 * PS, 0.224 * PS))
		var sp_ark_l := Rect2(P2(-0.112, 0.188), Vector2(0.080 * PS, 0.165 * PS))
		var sp_radio := Rect2(P2(-0.024, 0.188), Vector2(0.136 * PS, 0.165 * PS))
		var sp_fuel := Rect2(P2(-0.112, 0.008), Vector2(0.224 * PS, 0.185 * PS))
		var sp_aft_l := Rect2(P2(-0.112, -0.192), Vector2(0.124 * PS, 0.235 * PS))
		var sp_cond := Rect2(P2(0.018, -0.192), Vector2(0.094 * PS, 0.235 * PS))
		draw_soviet_frame([
			[sp_apu_ga, "", C_KRINKLE],
			[sp_start, "ТУРБОАГРЕГАТ — ЗАПУСК ДВИГАТЕЛЕЙ", C_KRINKLE],
			[sp_ark_l, "", C_KRINKLE],
			[sp_radio, "Р-863 · АРК", C_KRINKLE],
			[sp_fuel, "ТОПЛИВНАЯ СИСТЕМА", C_KRINKLE],
			[sp_aft_l, "АЗС · ПЗУ", C_KRINKLE],
			[sp_cond, "ЛЕВ / ПРАВ", C_KRINKLE],
		])

		# 1. Forward Bay: AI-9V Gauges + Air Bleed Placard + Engine Start Controls
		for g in lay.gauges:
			soviet_dial(g)
			var gid := str(g.id)
			if gid == "mApuT":
				needle(g, A(g, clampf(float(apu.get("egt", 15.0)), 0.0, 900.0)), 0.82, 0.055, C_STENCIL)
			elif gid == "mApuP":
				needle(g, A(g, clampf(float(apu.get("air", 0.0)), 0.0, 4.0)), 0.82, 0.055, C_STENCIL)

		txt("СТРАВЛИВАНИЕ", P2(-0.068, 0.264), 6.0 * sc, C_STENCIL)
		txt("ВОЗДУХА ИЗ ТОПЛИВНОЙ", P2(-0.068, 0.256), 5.2 * sc, C_STENCIL_DIM)
		txt("СИСТЕМЫ АИ-9В", P2(-0.068, 0.248), 5.4 * sc, C_STENCIL_DIM)
		soviet_switch_box(-0.068, 0.220, "", "ОТКР", "ЗАКР", true, 6.0)

		txt("ВНИМАНИЕ! НЕ ПРОИЗВОДИ ЗАПУСК", P2(0.047, 0.402), 6.0 * sc, C_AMBER)
		txt("ДРУГОГО ДВИГАТЕЛЯ ДО ПОЛНОГО", P2(0.047, 0.394), 5.8 * sc, C_STENCIL_DIM)
		txt("ОТКЛЮЧЕНИЯ ПРЕДЫДУЩЕГО", P2(0.047, 0.386), 5.8 * sc, C_STENCIL_DIM)

		soviet_ctrl_pad(0.012, 0.336, 0.020, "ЗАПУСК АИ-9В", Color("36c860"), 6.6)
		soviet_ctrl_pad(0.078, 0.336, 0.020, "СТОП АИ-9В", Color("d83830"), 6.8)
		soviet_ctrl_pad(0.012, 0.276, 0.019, "ЛЕВ — ПРАВ", C_STENCIL_DIM, 6.8)
		txt("ЛЕВ      ПРАВ", P2(0.012, 0.251), 6.4 * sc, C_AMBER)
		soviet_ctrl_pad(0.078, 0.276, 0.020, "ЗАПУСК", Color("36c860"), 7.0)
		soviet_ctrl_pad(0.078, 0.226, 0.016, "ПРЕКРАЩ ЗАПУСКА", Color("d83830"), 5.8)

		# 2. Mid-Forward Bay: Radio R-863 / ARK
		for dx in [-0.088, -0.052]:
			soviet_dial({id = "decor_kdkp", x = dx, y = 0.145, r = 0.015})
		txt("КД КП", P2(-0.070, 0.118), 7.2 * sc, C_STENCIL)
		soviet_switch_box(-0.072, 0.066, "СТИРАН БЕДСТВ", "ВКЛ", "ВЫКЛ", true, 6.2)

		txt("НАСТР", P2(0.002, 0.165), 6.8 * sc, C_STENCIL)
		txt("КОНТРОЛЬ", P2(0.045, 0.165), 6.8 * sc, C_STENCIL)
		txt("АВАР", P2(0.088, 0.165), 6.8 * sc, C_STENCIL)
		txt("КГЦ", P2(0.044, 0.147), 6.8 * sc, C_STENCIL_DIM)
		var dr_c := P2(0.044, 0.125)
		var dr_sz := Vector2(0.105 * PS, 0.026 * PS)
		var dr := Rect2(dr_c - dr_sz * 0.5, dr_sz)
		draw_rect(dr.grow(2.5 * sc), Color(0, 0, 0, 0.55))
		draw_rect(dr, C_WELL)
		draw_rect(dr, Color("6c7680"), false, 1.4)
		txt("0 2 0 0 0 . 0", dr.get_center(), 11.0 * sc, C_STENCIL)
		soviet_ctrl_pad(0.010, 0.064, 0.019, "ГРОМК", C_STENCIL_DIM, 7.2)
		soviet_ctrl_pad(0.076, 0.064, 0.019, "ЧАСТ", C_STENCIL_DIM, 7.2)

		# 3. Mid-Aft Bay: Fuel & Fire Annunciators + Switches
		var fcock: Array = S.get("fcock", [false, false])
		var fuel_anns := [
			[-0.086, "НАСОС РАСХ", C_AMBER, bool(S.get("svc", false))],
			[-0.043, "БАК 1", C_AMBER, bool(S.get("pL", false))],
			[0.000, "БАК 2", C_AMBER, bool(S.get("pR", false))],
			[0.043, "ПОЖАР КРАН 1", C_AMBER, bool(fcock[0])],
			[0.086, "ПОЖАР КРАН 2", C_AMBER, bool(fcock[1])],
		]
		for fa in fuel_anns:
			soviet_ann(float(fa[0]), -0.025, 0.039, 0.022, str(fa[1]), fa[2], el and bool(fa[3]), 6.2)

		txt("СРО", P2(-0.086, -0.052), 6.5 * sc, C_STENCIL_DIM)
		txt("РАСХОДНЫХ", P2(-0.043, -0.052), 6.2 * sc, C_STENCIL)
		txt("НАСОСЫ БАКОВ", P2(0.000, -0.052), 6.0 * sc, C_STENCIL)
		soviet_switch_box(-0.086, -0.105, "СТЕКЛООЧИСТ", "ВКЛ", "ОТКЛ", false, 5.8)
		soviet_switch_box(-0.043, -0.105, "РАСХОДН", "ВКЛ", "ОТКЛ", false, 6.6)
		soviet_switch_box(0.000, -0.105, "БАКИ 1-2", "ВКЛ", "ОТКЛ", false, 6.6)
		soviet_switch_box(0.043, -0.105, "ПОЖАР 1", "ОТКР", "ЗАКР", true, 6.6)
		soviet_switch_box(0.086, -0.105, "ПОЖАР 2", "ОТКР", "ЗАКР", true, 6.6)

		# 4. Aft Bay: Condition Lever Quadrant + AZS Breakers
		draw_azs_matrix(-0.050, -0.295, 3, 4, 0.032, 0.042, [
			"АЗС 1", "АЗС 2", "ПЗУ",
			"ОБОГР", "НАСОС", "СРО",
			"АРК", "Р-863", "КРАН",
			"ТОПЛ", "ЗАПУСК", "АИ-9В",
		])
		txt("ЛЕВ      ПРАВ", P2(0.066, -0.214), 8.2 * sc, C_AMBER)
		for lx_m in [0.045, 0.088]:
			var s_top := P2(lx_m, -0.242)
			var s_bot := P2(lx_m, -0.390)
			draw_rect(Rect2(s_top - Vector2(4.5 * sc, 4 * sc), Vector2(9 * sc, s_bot.y - s_top.y + 8 * sc)), C_WELL)
			draw_rect(Rect2(s_top - Vector2(4.5 * sc, 4 * sc), Vector2(9 * sc, s_bot.y - s_top.y + 8 * sc)), Color("606a72"), false, 1.2)
		txt("АВТОМАТ", P2(0.066, -0.232), 6.2 * sc, C_STENCIL)
		txt("МАЛ ГАЗ", P2(0.066, -0.315), 6.2 * sc, C_STENCIL_DIM)
		txt("СТОП", P2(0.066, -0.402), 6.5 * sc, Color("ff7870"))


# ==============================================================================
# 4. MI-24 RIGHT CONSOLE (ПРАВЫЙ ПУЛЬТ, 0.24m x 0.96m)
# ==============================================================================
class Mi24RightConsole extends Mi24PanelBase:
	var lay: Dictionary = {}

	func _init() -> void:
		super._init()
		lay = right_layout()

	func _draw() -> void:
		var sc := _sc()
		var sim := _sim_ref()
		var S: Dictionary = sim.S if sim != null else {}
		var el: bool = bool(S.get("elec", false))
		var volts := float(S.get("volts", 0.0))
		var ac_v := 115.0 if (el and (bool(S.get("genL", false)) or bool(S.get("genR", false)))) else 0.0
		var amps := 18.0 if (bool(S.get("genL", false)) or bool(S.get("genR", false))) else (-14.0 if bool(S.get("batt", false)) else 0.0)
		var mgb_p := float(S.get("mgbP", 0.0)) if el else 0.0

		var sp_dc := Rect2(P2(-0.114, 0.460), Vector2(0.110 * PS, 0.215 * PS))
		var sp_ac := Rect2(P2(-0.114, 0.235), Vector2(0.110 * PS, 0.215 * PS))
		var sp_blade := Rect2(P2(0.004, 0.460), Vector2(0.110 * PS, 0.240 * PS))
		var sp_red := Rect2(P2(0.004, 0.210), Vector2(0.110 * PS, 0.190 * PS))
		var sp_rad := Rect2(P2(-0.114, 0.010), Vector2(0.228 * PS, 0.310 * PS))
		var sp_aft := Rect2(P2(-0.114, -0.310), Vector2(0.228 * PS, 0.150 * PS))
		draw_soviet_frame([
			[sp_dc, "ПОСТОЯННЫЙ ТОК", C_KRINKLE],
			[sp_ac, "ПЕРЕМЕННЫЙ ТОК", C_KRINKLE],
			[sp_blade, "СЕКЦИИ ЛОПАСТЕЙ НВ", C_KRINKLE],
			[sp_red, "КРАСНЫЙ ПОДСВЕТ", C_KRINKLE],
			[sp_rad, "Р А Д И О Н А В И Г А Ц И Я", C_KRINKLE],
			[sp_aft, "СИГНАЛЬНЫЕ РАКЕТЫ · АЗС", C_KRINKLE],
		])

		# 1. DC / AC / Rotor Blade Heating / Red Night Lighting Dials
		for g in lay.gauges:
			soviet_dial(g)
			var gid := str(g.id)
			if gid == "mVolt":
				needle(g, A(g, clampf(volts, 0.0, 30.0)), 0.82, 0.055, C_STENCIL)
			elif gid == "mAmp":
				needle(g, A(g, clampf(amps, -60.0, 60.0)), 0.82, 0.055, C_STENCIL)
			elif gid == "mAcVolt":
				needle(g, A(g, clampf(ac_v, 0.0, 150.0)), 0.82, 0.055, C_STENCIL)
			elif gid == "mMgb":
				needle(g, A(g, clampf(mgb_p, 0.0, 8.0)), 0.82, 0.055, C_STENCIL)

		txt("АМПЕРМЕТР", P2(-0.028, 0.348), 5.6 * sc, C_STENCIL_DIM)
		soviet_switch_box(-0.092, 0.295, "АККУМ 1/2", "ВКЛ", "ОТКЛ", false, 5.4)
		soviet_switch_box(-0.058, 0.295, "ВУ-6А", "ВКЛ", "ОТКЛ", false, 5.4)
		soviet_switch_box(-0.024, 0.295, "АЭРОДР ПИТ", "ВКЛ", "ОТКЛ", false, 5.0)

		soviet_ctrl_pad(-0.028, 0.162, 0.019, "ПРОВЕРКА", C_STENCIL_DIM, 6.0)
		soviet_switch_box(-0.092, 0.070, "ГЕНЕР ЛЕВ", "ВКЛ", "ОТКЛ", false, 5.4)
		soviet_switch_box(-0.058, 0.070, "ГЕНЕР ПРАВ", "ВКЛ", "ОТКЛ", false, 5.4)
		soviet_switch_box(-0.024, 0.070, "ПРЕОБР", "ВКЛ", "ОТКЛ", false, 5.2)

		var ag: Dictionary = lay.azs_grid
		draw_azs_matrix(float(ag.x), float(ag.y), int(ag.cols), int(ag.rows), float(ag.dx), float(ag.dy), [
			"АЗС", "АЗС", "АЗС", "АЗС",
			"НВ", "ПВД", "ДИСС", "РАД",
			"ОСВ", "АНО", "ФАР", "МАЯК",
		])

		txt("ПРИБОРНОЙ ДОСКИ И БОК. ПУЛЬТОВ", P2(0.058, 0.186), 5.0 * sc, C_STENCIL_DIM)
		soviet_switch_box(0.026, 0.125, "ПОДСВЕТ", "ВКЛ", "ОТКЛ", false, 5.8)
		soviet_ctrl_pad(0.080, 0.145, 0.016, "ДОСКА", C_STENCIL_DIM, 5.8)
		soviet_ctrl_pad(0.080, 0.095, 0.016, "ПУЛЬТЫ", C_STENCIL_DIM, 5.8)
		txt("РАЗГЕРМ КАБИНЫ", P2(0.032, 0.072), 4.8 * sc, C_STENCIL_DIM)
		txt("ФИЛЬТР", P2(0.032, 0.036), 5.2 * sc, C_STENCIL_DIM)
		txt("НОРМАЛЬН ГОРЯЧ-ХОЛОД", P2(0.062, 0.028), 4.5 * sc, C_STENCIL_DIM)
		soviet_ctrl_pad(0.082, 0.048, 0.013, "ЗАДАТЧИК Т", C_STENCIL_DIM, 5.0)

		# 2. РАДИОНАВИГАЦИЯ
		var rad_anns := [
			[-0.088, "НОЧЬ", C_AMBER, bool(S.get("dome", false))],
			[-0.044, "КОНТР ТАБЛО", C_GREEN, el],
			[0.000, "ОТКАЗ", C_RED, bool(S.get("low", false))],
			[0.044, "ПРОВЕРКА", C_AMBER, false],
			[0.088, "ПОВТОР", C_AMBER, false],
		]
		for ra in rad_anns:
			soviet_ann(float(ra[0]), -0.034, 0.040, 0.020, str(ra[1]), ra[2], el and bool(ra[3]), 5.8)

		soviet_switch_box(-0.088, -0.100, "РАДИО ВЫСОТ", "ВКЛ", "ОТКЛ", false, 5.4)
		soviet_switch_box(-0.044, -0.100, "ДИСС", "ВКЛ", "ОТКЛ", false, 5.8)
		soviet_switch_box(0.000, -0.100, "ДВС НА ДИ", "ВКЛ", "ОТКЛ", false, 5.6)
		soviet_switch_box(0.044, -0.100, "ГИРОВЕРТ 1 2", "1", "2", false, 5.2)
		soviet_switch_box(0.088, -0.100, "КУРС СИСТ", "ВКЛ", "ОТКЛ", false, 5.6)

		soviet_switch_box(-0.088, -0.178, "АНО", "ВКЛ", "ОТКЛ", false, 6.4)
		soviet_switch_box(-0.044, -0.178, "МАЯК", "ВКЛ", "ОТКЛ", false, 6.4)
		soviet_switch_box(0.000, -0.178, "ФАРА", "ВКЛ", "ОТКЛ", false, 6.4)
		soviet_switch_box(0.044, -0.178, "СИРЕНА ПИТ", "ВКЛ", "ОТКЛ", false, 5.4)
		soviet_switch_box(0.088, -0.178, "СРО", "ВКЛ", "ОТКЛ", true, 6.2)

		var r_ap := Rect2(P2(-0.095, -0.220), Vector2(0.190 * PS, 0.072 * PS))
		draw_rect(r_ap, Color("14171b"))
		draw_rect(r_ap, Color("48525a"), false, 1.4)
		var eng_arr: Array = S.get("eng", [{}, {}])
		var apu_d: Dictionary = S.get("apu", {})
		var ap_on := el and (bool(apu_d.get("on", false)) or bool(eng_arr[0].get("running", false)) or bool(eng_arr[1].get("running", false)))
		var ap_pos: Vector2 = lay.autopusk_pos
		var ap_p := P2(ap_pos.x, ap_pos.y)
		var ap_r := 11.5 * sc
		draw_circle(ap_p, ap_r * 1.25, Color(0, 0, 0, 0.55))
		draw_circle(ap_p, ap_r, Color("2ee866") if ap_on else Color("163420"))
		draw_arc(ap_p, ap_r, 0, TAU, 24, Color("72828a"), 1.6 * sc, true)
		txt("АВТОПУСК", P2(ap_pos.x, ap_pos.y + 0.022), 6.2 * sc, C_STENCIL)
		soviet_ctrl_pad(-0.006, -0.258, 0.015, "ЗАПИСЬ", C_STENCIL_DIM, 5.8)
		soviet_ctrl_pad(0.036, -0.258, 0.015, "ПОДСВЕТ", C_STENCIL_DIM, 5.8)
		txt("ПУСК", P2(0.076, -0.256), 6.5 * sc, C_STENCIL_DIM)

		# 3. Aft Bay: Signal Flares 1-4 + AZS
		for k in 4:
			var fx := -0.078 + float(k) * 0.034
			soviet_ctrl_pad(fx, -0.355, 0.012, str(k + 1), Color("4a545e"), 6.5)
		txt("СИГНАЛЬНЫЕ РАКЕТЫ", P2(-0.028, -0.388), 6.0 * sc, C_STENCIL_DIM)
		draw_azs_matrix(0.076, -0.380, 2, 2, 0.028, 0.038, ["АЗС", "РАК", "ОГНИ", "ПИТ"])


# ==============================================================================
# 5. MI-24 OVERHEAD SWITCH BANK (ВЕРХНИЙ ПУЛЬТ, 0.46m x 0.15m)
# ==============================================================================
class Mi24OverheadPanel extends Mi24PanelBase:
	func _draw() -> void:
		var sc := _sc()
		var ol := overhead_layout()
		var r_sw := Rect2(P2(-0.214, 0.058), Vector2(0.275 * PS, 0.116 * PS))
		var r_azs := Rect2(P2(0.066, 0.058), Vector2(0.066 * PS, 0.116 * PS))
		var r_rb := Rect2(P2(0.138, 0.058), Vector2(0.076 * PS, 0.116 * PS))
		draw_soviet_frame([
			[r_sw, "ВЕРХНИЙ ПУЛЬТ · ГИДРОСИСТЕМА", C_KRINKLE],
			[r_azs, "АЗС", C_KRINKLE],
			[r_rb, "ТОРМОЗ НВ", C_KRINKLE],
		])

		soviet_switch_box(-0.165, -0.008, "ГИДРО ОСН", "ВКЛ", "ОТКЛ", false, 7.6)
		soviet_switch_box(-0.105, -0.008, "ОБОГРЕВ ПВД", "ВКЛ", "ОТКЛ", false, 7.0)
		soviet_switch_box(-0.045, -0.008, "СТЕКЛООЧИСТ", "ВКЛ", "ОТКЛ", false, 6.8)
		soviet_switch_box(0.015, -0.008, "ВЕНТИЛЯТОР", "ВКЛ", "ОТКЛ", false, 7.0)

		var ag: Dictionary = ol.azs_grid
		draw_azs_matrix(float(ag.x), float(ag.y), int(ag.cols), int(ag.rows), float(ag.dx), float(ag.dy), ["ГИДР", "ПВД", "СТЕК", "ВЕНТ"])

		var rb_x := 0.170
		var s_top := P2(rb_x, 0.036)
		var s_bot := P2(rb_x, -0.046)
		draw_rect(Rect2(s_top - Vector2(6.5 * sc, 4 * sc), Vector2(13 * sc, s_bot.y - s_top.y + 8 * sc)), C_WELL)
		draw_rect(Rect2(s_top - Vector2(6.5 * sc, 4 * sc), Vector2(13 * sc, s_bot.y - s_top.y + 8 * sc)), Color("68727a"), false, 1.3)
		txt("РАСТОРМ", P2(rb_x, 0.048), 6.5 * sc, C_STENCIL)
		txt("ТОРМОЗ", P2(rb_x, -0.054), 6.5 * sc, Color("ff8078"))
