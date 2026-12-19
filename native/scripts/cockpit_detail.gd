class_name CockpitDetail
## Shared high-detail 3D aircraft cockpit hardware builders used by R44, Mi-8, and all 8 GLB helicopters.
## Makes even the smallest toggle switch, hex nut, safety guard, circuit breaker, gauge bezel,
## rotary knob, avionics stack, glare shield, placard, and cabin fixture unmistakably crisp and lifelike.

## Detailed 3D aircraft toggle switch assembly (mounted on a panel facing +Z).
## opts: {guard: bool, tip: "white"|"red"|"yellow"|"chrome", led: bool, led_col: Color, scale: float, plate: bool}
## Returns {root: Node3D, pivot: Node3D, led_mat: StandardMaterial3D (or null)}
static func toggle(h: HeliBase, parent: Node3D, pos: Vector3, opts := {}) -> Dictionary:
	var sc: float = float(opts.get("scale", 1.0))
	var guarded: bool = bool(opts.get("guard", false))
	var tip_kind: String = str(opts.get("tip", "white"))
	var has_led: bool = bool(opts.get("led", false))
	var has_plate: bool = bool(opts.get("plate", true))
	var sp := h.grp(parent, pos.x, pos.y, pos.z)

	# 1. Recessed escutcheon mounting plate + brushed trim collar
	if has_plate:
		var pw := (0.028 if guarded else 0.022) * sc
		var ph := (0.036 if guarded else 0.026) * sc
		h.mk(Gfx.box(pw, ph, 0.0022 * sc), h.M.gunmetal, 0, 0, 0.0011 * sc, sp, false)
		# Tiny top/bottom plate fasteners
		for sy in [-ph * 0.39, ph * 0.39]:
			h.mk(Gfx.cyl(0.0014 * sc, 0.0014 * sc, 0.0015 * sc, 6), h.M.brushed, 0, sy, 0.0024 * sc, sp, false).rotation.x = PI / 2

	# 2. Serrated washer + bright brushed-chrome 6-sided hex lock-nut + threaded bushing sleeve
	h.mk(Gfx.cyl(0.0096 * sc, 0.0098 * sc, 0.0022 * sc, 16), h.M.brushed, 0, 0, 0.0028 * sc, sp, false).rotation.x = PI / 2
	h.mk(Gfx.cyl(0.0082 * sc, 0.0082 * sc, 0.0044 * sc, 6), h.M.chrome, 0, 0, 0.0054 * sc, sp, false).rotation.x = PI / 2
	h.mk(Gfx.cyl(0.0048 * sc, 0.0052 * sc, 0.0040 * sc, 12), h.M.steel, 0, 0, 0.0080 * sc, sp, false).rotation.x = PI / 2

	# 3. Articulated tapered bat-handle toggle lever + high-contrast flared tip cap
	var lev := h.grp(sp, 0, 0, 0.0088 * sc)
	h.mk(Gfx.cyl(0.0038 * sc, 0.0025 * sc, 0.024 * sc, 10), h.M.chrome, 0, 0, 0.012 * sc, lev, false).rotation.x = PI / 2
	# Ribbed grip collar ring near tip
	h.mk(Gfx.torus(0.0039 * sc, 0.0008 * sc, 12, 6), h.M.brushed, 0, 0, 0.0195 * sc, lev, false).rotation.x = PI / 2
	var tip_mat: Material = h.M.switch_tip
	if tip_kind == "red": tip_mat = h.M.red_anod
	elif tip_kind == "yellow": tip_mat = h.M.yellow_anod
	elif tip_kind == "chrome": tip_mat = h.M.chrome
	h.mk(Gfx.cyl(0.0048 * sc, 0.0039 * sc, 0.0065 * sc, 12), tip_mat, 0, 0, 0.0255 * sc, lev, false).rotation.x = PI / 2
	h.mk(Gfx.sphere(0.0048 * sc, 10, 6), tip_mat, 0, 0, 0.0285 * sc, lev, false)

	# 4. Authentic 3D hinged safety flip-guard (red anodized housing + angled flip hood + silver hinge pin + hazard rim)
	if guarded:
		# Hazard yellow/black trim strips along left/right edges of base
		for sx in [-0.0135 * sc, 0.0135 * sc]:
			h.mk(Gfx.box(0.0026 * sc, 0.035 * sc, 0.0026 * sc), h.M.yellow_anod, sx, 0, 0.0022 * sc, sp, false)
		# Red anodized side walls
		for sx in [-0.0118 * sc, 0.0118 * sc]:
			h.mk(Gfx.box(0.0030 * sc, 0.032 * sc, 0.028 * sc), h.M.red_anod, sx, 0.001 * sc, 0.0155 * sc, sp, false)
		# Flip-up upper cover hood (tilted open so the switch bat reads clearly!)
		var hood := h.mk(Gfx.box(0.0265 * sc, 0.014 * sc, 0.026 * sc), h.M.red_anod, 0, 0.020 * sc, 0.020 * sc, sp, false)
		hood.rotation.x = -0.52
		# Hinge barrel + brushed steel hinge pin
		h.mk(Gfx.cyl(0.0032 * sc, 0.0032 * sc, 0.029 * sc, 10), h.M.chrome, 0, 0.017 * sc, 0.007 * sc, sp, false).rotation.z = PI / 2

	# 5. Optional jewel status LED above the switch
	var led_mat: StandardMaterial3D = null
	if has_led:
		var lc: Color = opts.get("led_col", Color("38ee78"))
		h.mk(Gfx.cyl(0.0042 * sc, 0.0046 * sc, 0.0032 * sc, 12), h.M.chrome, 0, 0.0185 * sc, 0.0026 * sc, sp, false).rotation.x = PI / 2
		led_mat = StandardMaterial3D.new()
		led_mat.albedo_color = lc.darkened(0.65)
		led_mat.roughness = 0.14; led_mat.metallic_specular = 1.0
		led_mat.emission_enabled = true; led_mat.emission = lc; led_mat.emission_energy_multiplier = 0.0
		h.mk(Gfx.sphere(0.0031 * sc, 10, 6), led_mat, 0, 0.0185 * sc, 0.0042 * sc, sp, false)

	return {root = sp, pivot = lev, led_mat = led_mat}

## Korry-style square or Soviet round illuminated pushbutton with machined bezel & collar.
static func pushbutton(h: HeliBase, parent: Node3D, pos: Vector3, col: Color, square := false, sc := 1.0) -> Dictionary:
	var p := h.grp(parent, pos.x, pos.y, pos.z)
	var m := StandardMaterial3D.new()
	m.albedo_color = col; m.roughness = 0.22; m.clearcoat_enabled = true; m.clearcoat = 0.8
	m.emission_enabled = true; m.emission = col; m.emission_energy_multiplier = 0.25
	if square:
		h.mk(HeliBase.rbox(0.032 * sc, 0.022 * sc, 0.010 * sc, 0.0025 * sc), h.M.gunmetal, 0, 0, 0.005 * sc, p, false)
		h.mk(Gfx.box(0.027 * sc, 0.017 * sc, 0.003 * sc), h.M.brushed, 0, 0, 0.0095 * sc, p, false)
		h.mk(HeliBase.rbox(0.024 * sc, 0.014 * sc, 0.009 * sc, 0.002 * sc), m, 0, 0, 0.0125 * sc, p, false)
	else:
		h.mk(Gfx.cyl(0.022 * sc, 0.024 * sc, 0.010 * sc, 20), h.M.gunmetal, 0, 0, 0.005 * sc, p, false).rotation.x = PI / 2
		h.mk(Gfx.torus(0.0195 * sc, 0.0020 * sc, 20, 6), h.M.chrome, 0, 0, 0.010 * sc, p, false).rotation.x = PI / 2
		h.mk(Gfx.cyl(0.0155 * sc, 0.0165 * sc, 0.013 * sc, 20), m, 0, 0, 0.0155 * sc, p, false).rotation.x = PI / 2
	return {root = p, mat = m}

## Knurled rotary selector switch with bright silver skirt collar and high-contrast white pointer bar.
static func rotary(h: HeliBase, parent: Node3D, pos: Vector3, r := 0.016, pointer := true) -> Node3D:
	var g := h.grp(parent, pos.x, pos.y, pos.z)
	# Base index flange + chrome nut
	h.mk(Gfx.cyl(r * 1.22, r * 1.28, 0.004, 20), h.M.brushed, 0, 0, 0.002, g, false).rotation.x = PI / 2
	var k := h.grp(g, 0, 0, 0.004)
	# Skirt + knurled body
	h.mk(Gfx.cyl(r * 1.05, r * 1.12, 0.006, 18), h.M.gunmetal, 0, 0, 0.003, k, false).rotation.x = PI / 2
	h.mk(Gfx.cyl(r * 0.84, r * 0.94, 0.016, 16), h.M.knurl, 0, 0, 0.012, k, false).rotation.x = PI / 2
	# Chrome bevel cap rim
	h.mk(Gfx.torus(r * 0.80, r * 0.09, 18, 6), h.M.brushed, 0, 0, 0.020, k, false).rotation.x = PI / 2
	if pointer:
		# Classic aviation bar-knob ridge + crisp white index line
		h.mk(HeliBase.rbox(r * 0.52, r * 1.78, 0.010, r * 0.14), h.M.knurl, 0, 0, 0.018, k, false)
		h.mk(Gfx.box(r * 0.16, r * 1.55, 0.003), h.M.white_ring, 0, r * 0.06, 0.0235, k, false)
	return k

## Detailed dual-concentric avionics tuning knob (Garmin / Bendix / Collins style).
static func dual_knob(h: HeliBase, parent: Node3D, pos: Vector3, r := 0.013) -> void:
	var g := h.grp(parent, pos.x, pos.y, pos.z)
	h.mk(Gfx.cyl(r * 1.06, r * 1.12, 0.003, 18), h.M.brushed, 0, 0, 0.0015, g, false).rotation.x = PI / 2
	h.mk(Gfx.cyl(r * 0.96, r * 1.00, 0.011, 16), h.M.knurl, 0, 0, 0.007, g, false).rotation.x = PI / 2
	h.mk(Gfx.torus(r * 0.92, r * 0.08, 16, 6), h.M.chrome, 0, 0, 0.0125, g, false).rotation.x = PI / 2
	h.mk(Gfx.cyl(r * 0.56, r * 0.62, 0.011, 14), h.M.knurl, 0, 0, 0.0165, g, false).rotation.x = PI / 2
	h.mk(Gfx.cyl(r * 0.44, r * 0.44, 0.002, 14), h.M.chrome, 0, 0, 0.0225, g, false).rotation.x = PI / 2

## Detailed vernier push-pull knob (Mixture / Carb Heat) or T-handle (Rotor Brake / Fire).
static func pull_knob(h: HeliBase, parent: Node3D, pos: Vector3, col_mat: Material, t_handle := false) -> Node3D:
	var g := h.grp(parent, pos.x, pos.y, pos.z)
	# Chrome panel bushing + hex lock nut
	h.mk(Gfx.cyl(0.011, 0.011, 0.005, 6), h.M.chrome, 0, 0, 0.0025, g, false).rotation.x = PI / 2
	h.mk(Gfx.cyl(0.0042, 0.0042, 0.064, 10), h.M.chrome, 0, 0, 0.002, g, false).rotation.x = PI / 2
	var k := h.grp(g, 0, 0, 0.014)
	if t_handle:
		h.mk(Gfx.cyl(0.0055, 0.0055, 0.036, 10), h.M.chrome, 0, 0, 0.012, k, false).rotation.x = PI / 2
		h.mk(HeliBase.rbox(0.056, 0.016, 0.016, 0.005), col_mat, 0, 0, 0.032, k, false)
		for sx in [-0.018, 0.018]:
			h.mk(Gfx.torus(0.008, 0.0014, 12, 6), h.M.chrome, sx, 0, 0.032, k, false).rotation.y = PI / 2
	else:
		# Fluted aviation vernier knob with chrome release button in center
		h.mk(Gfx.cyl(0.0155, 0.0135, 0.018, 18), col_mat, 0, 0, 0.008, k, false).rotation.x = PI / 2
		h.mk(Gfx.torus(0.0155, 0.0018, 18, 6), col_mat, 0, 0, 0.014, k, false).rotation.x = PI / 2
		h.mk(Gfx.cyl(0.0062, 0.0062, 0.005, 14), h.M.chrome, 0, 0, 0.018, k, false).rotation.x = PI / 2
	return k

## Authentic 3D aircraft instrument bezel: stepped gunmetal case, machined chamfer ring,
## 4 corner slotted screws, recessed glass, AND realistic setting knob (BARO/CAGE/HDG/SET).
static func gauge_bezel(h: HeliBase, parent: Node3D, g: Dictionary, soviet := false) -> void:
	var r: float = float(g.r)
	var x: float = float(g.x)
	var y: float = float(g.y)
	var id: String = str(g.get("id", ""))
	# Outer stepped anodized case ring
	var outer := h.mk(Gfx.torus(r + 0.0025, 0.0046, 36, 8), h.M.gunmetal if not soviet else h.M.anod, x, y, 0.0042, parent, false)
	outer.rotation.x = PI / 2
	# Subtle machined inner metallic chamfer ring so every round dial pops cleanly
	var inner := h.mk(Gfx.torus(r - 0.0005, 0.0013, 36, 6), h.M.brushed if not soviet else h.M.steel, x, y, 0.0074, parent, false)
	inner.rotation.x = PI / 2
	# Glass cover + 4 corner slotted screws
	h.gauge_glass(r, x, y, parent, 4)

	# Authentic corner adjustment knobs on flight instruments
	var k_off := Vector2.ZERO
	var k_col: Material = h.M.knurl
	if id in ["alt", "mAlt", "mAlt2"]:
		k_off = Vector2(-r * 0.86, -r * 0.86)   # Kollsman barometric pressure knob
	elif id in ["ai", "mAi", "mAi2"]:
		k_off = Vector2(r * 0.86, -r * 0.86)    # Pitch trim / pull-to-cage knob
	elif id in ["dg", "mHsi", "mHsi2"]:
		k_off = Vector2(-r * 0.86, -r * 0.86)   # Heading bug / course knob
	elif id == "clk":
		k_off = Vector2(-r * 0.84, -r * 0.84)   # Clock set knob
	if k_off != Vector2.ZERO:
		var kr := clampf(r * 0.17, 0.0055, 0.0085)
		var kp := h.grp(parent, x + k_off.x, y + k_off.y, 0.003)
		h.mk(Gfx.cyl(kr * 1.1, kr * 1.15, 0.003, 12), h.M.brushed, 0, 0, 0.0015, kp, false).rotation.x = PI / 2
		h.mk(Gfx.cyl(kr, kr * 1.04, 0.011, 14), k_col, 0, 0, 0.007, kp, false).rotation.x = PI / 2
		h.mk(Gfx.cyl(kr * 0.55, kr * 0.55, 0.002, 12), h.M.chrome, 0, 0, 0.013, kp, false).rotation.x = PI / 2

## Klixon-style aircraft circuit-breaker panel with silver hex collars, white amp rings, and black plungers.
static func circuit_breaker_bank(h: HeliBase, parent: Node3D, pos: Vector3, rot: Vector3, cols: int, rows: int, dx := 0.032, dy := 0.038, title := "CIRCUIT BREAKERS") -> Node3D:
	var g := h.grp(parent, pos.x, pos.y, pos.z)
	g.rotation = rot
	var w := maxf(0.08, float(cols) * dx + 0.030)
	var hh := maxf(0.06, float(rows) * dy + 0.034)
	# Recessed anodized breaker plate + brushed perimeter trim + 4 screws
	h.mk(HeliBase.rbox(w, hh, 0.008, 0.003), h.M.gunmetal, 0, 0, -0.002, g, false)
	for sx in [-w * 0.45, w * 0.45]:
		for sy in [-hh * 0.43, hh * 0.43]:
			h.screw(sx, sy, 0.0025, g, 0.0028)
	var x0 := -float(cols - 1) * dx * 0.5
	var y0 := -float(rows - 1) * dy * 0.5 - 0.004
	for r in rows:
		for c in cols:
			var bx := x0 + c * dx
			var by := y0 + r * dy
			# Silver hex collar nut
			h.mk(Gfx.cyl(0.0068, 0.0068, 0.0035, 6), h.M.chrome, bx, by, 0.0035, g, false).rotation.x = PI / 2
			# High-contrast white amp indicator collar ring
			h.mk(Gfx.cyl(0.0052, 0.0052, 0.0045, 10), h.M.white_ring, bx, by, 0.0072, g, false).rotation.x = PI / 2
			# Black push-pull breaker cap with subtle chamfer
			h.mk(Gfx.cyl(0.0058, 0.0054, 0.0065, 12), h.M.rubber, bx, by, 0.0112, g, false).rotation.x = PI / 2
	if title != "":
		var lb := Label3D.new()
		lb.text = title; lb.font_size = 18; lb.pixel_size = 0.00058
		lb.position = Vector3(0, hh * 0.40, 0.0028)
		lb.modulate = Color("e4e8ee"); lb.outline_size = 0
		g.add_child(lb)
	return g

## Sculpted vinyl/leather glare shield with stitched edge bead, defroster louvers, and twin under-lip map/instrument floodlamps.
static func glareshield(h: HeliBase, parent: Node3D, w: float, d: float, y: float, z: float, style := "civil") -> Node3D:
	var g := h.grp(parent, 0, y, z)
	# Contoured padded vinyl shell
	var body := h.mk(HeliBase.rbox(w, 0.032, d, 0.014), h.M.vinyl, 0, 0, 0, g, false)
	body.rotation.x = 0.08
	# Stitched rolled front edge lip (catches warm specular edge light!)
	h.mk(Gfx.cyl(0.012, 0.012, w - 0.03, 14), h.M.leather_dark, 0, -0.004, d * 0.47, g, false).rotation.z = PI / 2
	# Defroster vent slots on top surface
	var nv := 2 if w < 0.72 else 3
	for i in nv:
		var vx := lerpf(-w * 0.28, w * 0.28, float(i) / maxf(1.0, float(nv - 1))) if nv > 1 else 0.0
		h.mk(Gfx.box(0.11, 0.004, 0.026), h.M.gunmetal, vx, 0.016, -d * 0.14, g, false)
		for s in 4:
			h.mk(Gfx.box(0.095, 0.005, 0.003), h.M.black, vx, 0.017, -d * 0.14 - 0.0075 + s * 0.005, g, false)
	# Twin under-lip instrument floodlamps (Soviet red/UV ARUFOSH cans OR sleek civil/NVG map bulbs)
	var is_sov := style == "soviet"
	var is_nvg := style == "nvg"
	var lcol := Color("ff5c38") if is_sov else (Color("56ff9a") if is_nvg else Color("ffe2b2"))
	var lx_off := w * 0.30
	for sx in [-lx_off, lx_off]:
		var lg := h.grp(g, sx, -0.022, d * 0.38)
		h.mk(Gfx.cyl(0.009, 0.011, 0.026, 12), h.M.gunmetal, 0, 0, 0, lg, false).rotation.x = 0.55
		h.mk(Gfx.torus(0.0095, 0.0014, 12, 6), h.M.chrome, 0, -0.006, -0.008, lg, false).rotation.x = 0.55
		h.mk(Gfx.sphere(0.0065, 8, 6), Gfx.unshaded(lcol, 1.8), 0, -0.006, -0.009, lg, false)
	return g

## Authentic wet magnetic standby compass (Whiskey compass on Western / KI-13 on Soviet) with bracket & deviation card.
static func compass(h: HeliBase, parent: Node3D, pos: Vector3, soviet := false) -> Node3D:
	var cg := h.grp(parent, pos.x, pos.y, pos.z)
	# Bolted base pedestal + chrome bracket arm
	h.mk(Gfx.box(0.044, 0.008, 0.034), h.M.gunmetal, 0, -0.032, 0, cg, false)
	for sx in [-0.016, 0.016]:
		h.mk(Gfx.cyl(0.0022, 0.0022, 0.004, 8), h.M.chrome, sx, -0.027, 0, cg, false)
	h.mk(Gfx.cyl(0.0065, 0.008, 0.024, 10), h.M.steel, 0, -0.018, 0, cg, false)
	if soviet:
		# Classic spherical KI-13 "Bullseye" Soviet standby compass
		h.mk(Gfx.sphere(0.032, 18, 10), h.M.gunmetal, 0, 0.010, 0, cg, false)
		h.mk(Gfx.torus(0.022, 0.0032, 20, 6), h.M.brushed, 0, 0.010, 0.024, cg, false).rotation.x = PI / 2
		h.mk(Gfx.cyl(0.020, 0.020, 0.006, 18), Gfx.mat(Color("e2dcc8"), 0.45), 0, 0.010, 0.025, cg, false).rotation.x = PI / 2
		h.mk(Gfx.box(0.0022, 0.024, 0.003), h.M.red_anod, 0, 0.010, 0.029, cg, false)
		h.mk(Gfx.cyl(0.021, 0.021, 0.002, 18), h.M.gglass, 0, 0.010, 0.030, cg, false).rotation.x = PI / 2
	else:
		# Classic Western aviation Whiskey compass (Airpath style)
		h.mk(HeliBase.rbox(0.066, 0.050, 0.048, 0.010), h.M.gunmetal, 0, 0.010, 0, cg, false)
		h.mk(Gfx.box(0.044, 0.026, 0.004), h.M.brushed, 0, 0.012, 0.023, cg, false)
		h.mk(Gfx.box(0.038, 0.020, 0.003), Gfx.mat(Color("e4dec8"), 0.42), 0, 0.012, 0.0255, cg, false)
		h.mk(Gfx.box(0.0022, 0.022, 0.0035), h.M.red_anod, 0, 0.012, 0.0272, cg, false)
		# N-S / E-W brass compensation screws on bottom front lip
		for sx in [-0.014, 0.014]:
			h.mk(Gfx.cyl(0.0028, 0.0028, 0.003, 8), h.M.brass, sx, -0.007, 0.025, cg, false).rotation.x = PI / 2
	# Miniature metallic deviation card holder below compass window
	h.mk(Gfx.box(0.048, 0.012, 0.003), h.M.brushed, 0, -0.020, 0.018, cg, false)
	h.mk(Gfx.box(0.042, 0.008, 0.0035), h.M.white_ring, 0, -0.020, 0.0188, cg, false)
	return cg

## 3D extruded avionics stack hardware overlaid cleanly on civil center pedestals (knobs, bezels, buttons, screws).
static func avionics_stack_3d(h: HeliBase, parent: Node3D, ped_w: float, ped_h: float, variant := "robinson") -> void:
	# Exact normalized [center_y_from_top, height] matching CivilPedestal (/520) and R44Pedestal (/560)
	var rows: Array
	if variant == "h135":
		rows = [[53.0 / 520.0, 78.0 / 520.0], [136.0 / 520.0, 68.0 / 520.0], [209.0 / 520.0, 58.0 / 520.0], [294.0 / 520.0, 92.0 / 520.0], [381.0 / 520.0, 62.0 / 520.0]]
	elif variant == "bell407":
		rows = [[69.0 / 520.0, 110.0 / 520.0], [167.0 / 520.0, 66.0 / 520.0], [242.0 / 520.0, 64.0 / 520.0], [320.0 / 520.0, 72.0 / 520.0], [397.0 / 520.0, 62.0 / 520.0]]
	elif variant == "r44":
		rows = [[49.0 / 560.0, 70.0 / 560.0], [124.0 / 560.0, 60.0 / 560.0], [187.0 / 560.0, 46.0 / 560.0], [280.0 / 560.0, 120.0 / 560.0]]
	else:
		rows = [[50.0 / 520.0, 72.0 / 520.0], [126.0 / 520.0, 60.0 / 520.0], [192.0 / 520.0, 52.0 / 520.0], [284.0 / 520.0, 112.0 / 520.0]]

	var uw := ped_w * 0.93
	for idx in rows.size():
		var yn: float = rows[idx][0]
		var hn: float = rows[idx][1]
		var cy := (0.5 - yn) * ped_h
		var uh := hn * ped_h
		# Machined bezel frame matching the exact 2D unit perimeter
		var t := 0.0038; var d := 0.0065
		h.mk(Gfx.box(uw + t * 2, t, d), h.M.gunmetal, 0, cy + uh * 0.5, d * 0.5, parent, false)
		h.mk(Gfx.box(uw + t * 2, t, d), h.M.gunmetal, 0, cy - uh * 0.5, d * 0.5, parent, false)
		h.mk(Gfx.box(t, uh, d), h.M.gunmetal, -uw * 0.5, cy, d * 0.5, parent, false)
		h.mk(Gfx.box(t, uh, d), h.M.gunmetal,  uw * 0.5, cy, d * 0.5, parent, false)
		# Right-side dual-concentric tuning knob tucked neatly inside right margin
		dual_knob(h, parent, Vector3(uw * 0.425, cy, 0.002), clampf(uh * 0.18, 0.0068, 0.0102))
		# Left-side volume/power knob on COM (0) and GPS (3) units, aligned cleanly on left margin
		if idx in [0, 3] and variant in ["robinson", "r44"]:
			h.mk(Gfx.cyl(0.0052, 0.0058, 0.010, 12), h.M.knurl, -uw * 0.435, cy - uh * 0.05, 0.006, parent, false).rotation.x = PI / 2
			h.mk(Gfx.cyl(0.0036, 0.0036, 0.002, 12), h.M.chrome, -uw * 0.435, cy - uh * 0.05, 0.0115, parent, false).rotation.x = PI / 2
		# Slim tactile bezel buttons mounted flush ON the bottom bezel rail (zero overlap with display text!)
		var nbtn := 5 if idx == 3 else 4
		var by := cy - uh * 0.50
		for b in nbtn:
			var bx := lerpf(-uw * 0.30, uw * 0.24, float(b) / maxf(1.0, float(nbtn - 1)))
			h.mk(Gfx.box(0.011, 0.0044, 0.0055), h.M.gunmetal, bx, by, d + 0.0018, parent, false)
			h.mk(Gfx.box(0.007, 0.0016, 0.0018), h.M.white_ring, bx, by, d + 0.0048, parent, false)

## Riveted metallic aviation placard (Limitations, Vne, Rotor RPM, Emergency Jettison, etc.)
static func placard(h: HeliBase, parent: Node3D, pos: Vector3, rot: Vector3, w: float, hh: float, header: String, body: String, style := "dark") -> Node3D:
	var g := h.grp(parent, pos.x, pos.y, pos.z)
	g.rotation = rot
	var bg_m: Material = h.M.placard_dark if style == "dark" else (h.M.red_anod if style == "red" else (h.M.placard_yellow if style == "yellow" else h.M.brushed))
	var fg := Color("f0f4f8") if style in ["dark", "red"] else Color("14161a")
	h.mk(Gfx.box(w, hh, 0.0024), bg_m, 0, 0, 0, g, false)
	for sx in [-w * 0.44, w * 0.44]:
		for sy in [-hh * 0.38, hh * 0.38]:
			h.mk(Gfx.cyl(0.0014, 0.0014, 0.002, 6), h.M.chrome, sx, sy, 0.0015, g, false).rotation.x = PI / 2
	var l1 := Label3D.new()
	l1.text = header; l1.font_size = 20; l1.pixel_size = clampf(hh * 0.012, 0.00038, 0.00072)
	l1.position = Vector3(0, hh * 0.22 if body != "" else 0.0, 0.0018)
	l1.modulate = Color("ffd166") if style == "dark" else fg; l1.outline_size = 0
	g.add_child(l1)
	if body != "":
		var l2 := Label3D.new()
		l2.text = body; l2.font_size = 15; l2.pixel_size = clampf(hh * 0.010, 0.00032, 0.00058)
		l2.position = Vector3(0, -hh * 0.18, 0.0018)
		l2.modulate = fg; l2.outline_size = 0
		g.add_child(l2)
	return g

## Translucent tinted aircraft sun visor on hinged brushed-chrome rod & clamp.
static func sun_visor(h: HeliBase, parent: Node3D, pos: Vector3, rot: Vector3, w := 0.28, hh := 0.10, green := false) -> Node3D:
	var g := h.grp(parent, pos.x, pos.y, pos.z)
	g.rotation = rot
	# Chrome hinge rod + clamping knuckles
	h.mk(Gfx.cyl(0.004, 0.004, w + 0.04, 10), h.M.chrome, 0, hh * 0.52, 0, g, false).rotation.z = PI / 2
	for sx in [-w * 0.32, w * 0.32]:
		h.mk(Gfx.box(0.016, 0.014, 0.012), h.M.gunmetal, sx, hh * 0.52, 0, g, false)
	# Tinted polycarbonate blade
	h.mk(Gfx.box(w, hh, 0.003), h.M.visor_green if green else h.M.visor_smoke, 0, 0, 0, g, false)
	return g

## Spherical adjustable cockpit eyeball air vent with chrome ring.
static func eyeball_vent(h: HeliBase, parent: Node3D, pos: Vector3, rot: Vector3, r := 0.022) -> void:
	var g := h.grp(parent, pos.x, pos.y, pos.z)
	g.rotation = rot
	h.mk(Gfx.torus(r, r * 0.16, 18, 6), h.M.chrome, 0, 0, 0.002, g, false).rotation.x = PI / 2
	h.mk(Gfx.sphere(r * 0.82, 14, 8), h.M.gunmetal, 0, 0, 0.001, g, false)
	h.mk(Gfx.cyl(r * 0.42, r * 0.42, r * 0.4, 12), h.M.black, 0, 0, r * 0.58, g, false).rotation.x = PI / 2
	for k in 3:
		h.mk(Gfx.box(r * 0.72, 0.0018, 0.003), h.M.brushed, 0, (-1 + k) * r * 0.22, r * 0.78, g, false)

## Braided cockpit wire loom / hydraulic conduit with metallic P-clamps.
static func cable_loom(h: HeliBase, parent: Node3D, pts: PackedVector3Array, r := 0.0085) -> void:
	if pts.size() < 2: return
	h.mk(Gfx.tube(pts, r, 8), h.M.rubber, 0, 0, 0, parent, false)
	for i in range(1, pts.size() - 1):
		h.mk(Gfx.sphere(r * 1.38, 8, 6), h.M.brushed, pts[i].x, pts[i].y, pts[i].z, parent, false)

## Overhead cockpit dome/map light housing with swivel spotlight eyeball and frosted lens.
static func dome_fixture(h: HeliBase, parent: Node3D, pos: Vector3, rot := Vector3.ZERO, nvg := false) -> StandardMaterial3D:
	var g := h.grp(parent, pos.x, pos.y, pos.z)
	g.rotation = rot
	h.mk(HeliBase.rbox(0.11, 0.022, 0.075, 0.008), h.M.gunmetal, 0, 0, 0, g, false)
	h.mk(Gfx.torus(0.022, 0.0025, 18, 6), h.M.chrome, 0, -0.011, 0, g, false)
	var lm := StandardMaterial3D.new()
	var c := Color("62ff9e") if nvg else Color("fff0d4")
	lm.albedo_color = c; lm.roughness = 0.2; lm.emission_enabled = true; lm.emission = c; lm.emission_energy_multiplier = 0.25
	h.mk(Gfx.cyl(0.020, 0.020, 0.005, 16), lm, 0, -0.012, 0, g, false)
	# Small rotary rheostat dimmer knob next to lens
	h.mk(Gfx.cyl(0.006, 0.007, 0.010, 10), h.M.knurl, 0.036, -0.012, 0, g, false)
	h.mk(Gfx.cyl(0.004, 0.004, 0.002, 10), h.M.chrome, 0.036, -0.018, 0, g, false)
	return lm

## Dense, realistic military/transport side console switchboard populated with gleaming toggles,
## hinged red safety guards, knurled rotary knobs, Klixon breakers, and backlit sub-panels.
static func populate_side_console(h: HeliBase, cons: Node3D, w: float, length: float, top_y: float, style := "nvg", side_sign := 1.0, skip_bays := 0) -> void:
	var is_sov := style == "soviet"
	var is_nvg := style == "nvg"
	var n_sub := 4
	var sub_l := (length - 0.08) / float(n_sub)
	for s in n_sub:
		if s < skip_bays:
			continue
		var zc := -length * 0.5 + 0.04 + (s + 0.5) * sub_l
		# Recessed modular sub-plate with brushed corner Dzus fasteners
		var sp := h.grp(cons, 0, top_y, zc)
		h.mk(Gfx.box(w - 0.022, 0.005, sub_l - 0.016), h.M.gunmetal if not is_sov else h.M.anod, 0, 0.0025, 0, sp, false)
		for sx in [-(w * 0.40), w * 0.40]:
			for sz in [-(sub_l * 0.39), sub_l * 0.39]:
				h.mk(Gfx.cyl(0.0026, 0.0026, 0.0025, 8), h.M.brushed, sx, 0.0055, sz, sp, false)
		# Sub-panel top-facing controls (rotate -PI/2 around X so +Z faces +Y up!)
		var face := h.grp(sp, 0, 0.005, 0)
		face.rotation.x = -PI / 2
		if s == 0:
			# Front bay: Illuminated rotary comms/radio + guarded master toggle
			rotary(h, face, Vector3(-side_sign * w * 0.22, 0.038, 0), 0.013, true)
			rotary(h, face, Vector3( side_sign * w * 0.22, 0.038, 0), 0.011, true)
			toggle(h, face, Vector3(-side_sign * w * 0.22, -0.035, 0), {guard = true, tip = "red", scale = 0.86, led = true, led_col = Color("ff4430")})
			toggle(h, face, Vector3( side_sign * w * 0.16, -0.035, 0), {tip = "white", scale = 0.86, led = true, led_col = Color("44f088")})
		elif s == 1:
			# Mid-front bay: Dense 2x3 gleaming toggle bank with phosphor-white tips + status jewel LEDs
			for r in 2:
				for c in 3:
					var tx := lerpf(-w * 0.30, w * 0.30, float(c) / 2.0)
					var ty := 0.036 - r * 0.068
					var t_res := toggle(h, face, Vector3(tx, ty, 0), {
						tip = "yellow" if (r == 0 and c == 0) else "white",
						scale = 0.78,
						led = (r == 0),
						led_col = Color("44ff88") if is_nvg else Color("ffb840")
					})
					t_res.pivot.rotation.x = -0.45 if (r + c) % 2 == 0 else 0.45
					if t_res.led_mat:
						t_res.led_mat.emission_energy_multiplier = 1.6 if (r + c) % 2 == 0 else 0.12
		elif s == 2:
			# Mid-rear bay: Backlit NVG/radio display + pushbuttons + rotary dimmer
			var bg_c := Color("123820") if is_nvg else (Color("2c1812") if is_sov else Color("142430"))
			var em_c := Color("3cff88") if is_nvg else (Color("ff6b38") if is_sov else Color("64c8ff"))
			var dsp := StandardMaterial3D.new()
			dsp.albedo_color = bg_c; dsp.roughness = 0.12; dsp.emission_enabled = true; dsp.emission = em_c; dsp.emission_energy_multiplier = 0.55
			h.mk(Gfx.box(w * 0.66, 0.044, 0.004), h.M.brushed, 0, 0.032, 0.002, face, false)
			h.mk(Gfx.box(w * 0.60, 0.036, 0.005), dsp, 0, 0.032, 0.0025, face, false)
			# Tactile mini-keypad / KDU buttons below screen
			for kr in 2:
				for kc in 4:
					var kx := lerpf(-w * 0.28, w * 0.28, float(kc) / 3.0)
					var ky := -0.018 - kr * 0.024
					h.mk(Gfx.box(0.014, 0.012, 0.006), h.M.gunmetal, kx, ky, 0.004, face, false)
					h.mk(Gfx.box(0.009, 0.005, 0.002), h.M.white_ring, kx, ky, 0.0075, face, false)
		else:
			# Rear bay: Klixon circuit breaker matrix (3x3) with crisp white amp rings
			circuit_breaker_bank(h, face, Vector3(0, 0, 0.002), Vector3.ZERO, 3, 3, 0.042, 0.044, "")

## Yellow/black striped emergency canopy jettison / fire-pull handle for military cockpits.
static func emergency_handle(h: HeliBase, parent: Node3D, pos: Vector3, rot := Vector3.ZERO) -> void:
	var g := h.grp(parent, pos.x, pos.y, pos.z)
	g.rotation = rot
	h.mk(Gfx.box(0.034, 0.080, 0.012), h.M.gunmetal, 0, 0, 0, g, false)
	for k in 5:
		var yy := -0.028 + k * 0.014
		h.mk(Gfx.cyl(0.0075, 0.0075, 0.014, 10), h.M.yellow_anod if k % 2 == 0 else h.M.black, 0, yy, 0.022, g, false)
	for sy in [-0.034, 0.034]:
		h.mk(Gfx.cyl(0.005, 0.005, 0.024, 8), h.M.chrome, 0, sy, 0.011, g, false).rotation.x = PI / 2

# ==============================================================================
# 360-DEGREE CABIN & REAR INTERIOR HARDWARE KIT (SEATS, BULKHEADS, RACKS, GEAR)
# ==============================================================================

## Sculpted civil aviation bucket seat with side bolsters, stitched cushions, chrome-post headrest & 4-point harness.
## Positioned with seat pan bottom at pos.y and backrest facing -Z (pass rot_y = PI for rear-facing VIP club seats).
static func seat_civil(h: HeliBase, parent: Node3D, pos: Vector3, w := 0.44, leather_mat: Material = null, with_harness := true, rot_y := 0.0) -> Node3D:
	var g := h.grp(parent, pos.x, pos.y, pos.z)
	g.rotation.y = rot_y
	var lm: Material = leather_mat if leather_mat != null else h.M.leather
	var belt_m := HeliBase.surf_mat(Color("28303e"), Color("1a202a"), 0.86, 0.0, 12.0, 1.2, 0.0, 0.08, 0.04)
	# Under-seat aluminum structural base box + fore/aft adjustment rails
	h.mk(HeliBase.rbox(w * 0.92, 0.09, 0.42, 0.015), h.M.gunmetal, 0, 0.045, 0.0, g, false)
	for sx in [-w * 0.38, w * 0.38]:
		h.mk(Gfx.box(0.022, 0.014, 0.44), h.M.steel, sx, 0.007, 0.0, g, false)
	# Sculpted seat cushion + raised thigh bolsters + stitched center pleats
	h.mk(HeliBase.rbox(w, 0.085, 0.44, 0.034), lm, 0, 0.125, -0.02, g, false)
	for sx in [-w * 0.44, w * 0.44]:
		h.mk(HeliBase.rbox(0.068, 0.072, 0.43, 0.028), lm, sx, 0.150, -0.02, g, false)
	for sz in [-0.12, 0.0, 0.11]:
		h.mk(Gfx.box(w * 0.72, 0.005, 0.010), h.M.black, 0, 0.168, sz, g, false)
	# Angled sculpted backrest + side lumbar bolsters + horizontal stitched ribs
	var bk := h.grp(g, 0, 0.43, 0.19)
	bk.rotation.x = 0.14
	h.mk(HeliBase.rbox(w * 0.96, 0.56, 0.088, 0.034), lm, 0, 0, 0, bk, false)
	for sx in [-w * 0.43, w * 0.43]:
		h.mk(HeliBase.rbox(0.068, 0.52, 0.105, 0.028), lm, sx, 0, -0.018, bk, false)
	for yy in [-0.15, 0.0, 0.15]:
		h.mk(Gfx.box(w * 0.70, 0.006, 0.010), h.M.black, 0, yy, -0.045, bk, false)
	# Backrest rear composite shell + map storage pocket
	h.mk(HeliBase.rbox(w * 0.88, 0.50, 0.018, 0.008), h.M.vinyl, 0, 0, 0.042, bk, false)
	h.mk(HeliBase.rbox(w * 0.70, 0.22, 0.018, 0.006), h.M.leather_dark, 0, -0.08, 0.056, bk, false)
	# Contoured headrest on twin brushed-chrome posts
	for sx in [-0.055, 0.055]:
		h.mk(Gfx.cyl(0.0065, 0.0065, 0.11, 10), h.M.chrome, sx, 0.30, 0.0, bk, false)
	h.mk(HeliBase.rbox(w * 0.62, 0.155, 0.078, 0.030), lm, 0, 0.37, -0.008, bk, false)
	# 4-point shoulder & lap harness webbing + brushed adjusters + quick-release chrome/red buckle
	if with_harness:
		for sd in [-1.0, 1.0]:
			var sb := h.mk(Gfx.box(0.034, 0.46, 0.008), belt_m, sd * w * 0.20, 0.02, -0.047, bk, false)
			sb.rotation.z = sd * 0.10
			h.mk(Gfx.box(0.040, 0.018, 0.011), h.M.brushed, sd * w * 0.19, 0.06, -0.050, bk, false)
			h.mk(Gfx.line_tube(Vector3(sd * w * 0.44, 0.17, 0.08), Vector3(sd * 0.05, 0.185, -0.08), 0.016, 4), belt_m, 0, 0, 0, g, false)
		h.mk(Gfx.cyl(0.036, 0.036, 0.014, 16), h.M.chrome, 0, 0.19, -0.09, g, false).rotation.x = PI / 2
		h.mk(Gfx.cyl(0.015, 0.015, 0.017, 12), h.M.red_anod, 0, 0.19, -0.092, g, false).rotation.x = PI / 2
	return g

## Authentic combat helicopter armored Kevlar/boron-carbide bucket seat with twin crash-attenuating rails,
## armored cheek wings, quilted ballistic cushions, 5-point military harness, inertia reel & rotary buckle.
static func seat_armored(h: HeliBase, parent: Node3D, pos: Vector3, armor_mat: Material = null, pad_mat: Material = null, w := 0.46) -> Node3D:
	var g := h.grp(parent, pos.x, pos.y, pos.z)
	var am: Material = armor_mat if armor_mat != null else HeliBase.surf_mat(Color("343b36"), Color("222724"), 0.56, 0.36, 12.0, 1.5, 0.0, 0.14, 0.05)
	var pm: Material = pad_mat if pad_mat != null else h.M.leather_dark
	var belt_m := HeliBase.surf_mat(Color("3a4438"), Color("252c24"), 0.88, 0.0, 12.0, 1.2, 0.0, 0.08, 0.04)
	# Twin vertical crash-attenuating steel energy-absorber guide tubes behind the bucket
	for sx in [-w * 0.34, w * 0.34]:
		h.mk(Gfx.cyl(0.016, 0.016, 0.78, 12), h.M.steel, sx, 0.38, 0.25, g, false)
		h.mk(Gfx.cyl(0.024, 0.024, 0.07, 12), h.M.gunmetal, sx, 0.12, 0.25, g, false)
		h.mk(Gfx.cyl(0.024, 0.024, 0.07, 12), h.M.gunmetal, sx, 0.64, 0.25, g, false)
	h.mk(Gfx.box(w * 0.74, 0.038, 0.042), h.M.gunmetal, 0, 0.72, 0.25, g, false) # upper inertia reel crossbar
	h.mk(HeliBase.rbox(0.08, 0.06, 0.06, 0.012), h.M.gunmetal, 0, 0.72, 0.28, g, false) # inertia reel drum cleanly behind headrest
	# Armored seat bucket pan + armored side thigh/torso wings (Kevlar/steel shell)
	h.mk(HeliBase.rbox(w + 0.04, 0.09, 0.44, 0.018), am, 0, 0.05, 0.0, g, false)
	h.mk(HeliBase.rbox(w * 0.90, 0.065, 0.40, 0.024), pm, 0, 0.115, -0.01, g, false)
	for sd in [-1.0, 1.0]:
		# Armored side cheek plates wrapping torso & thighs (distinctive Apache/Hind/Cobra look!)
		h.mk(HeliBase.rbox(0.032, 0.56, 0.24, 0.010), am, sd * (w * 0.50), 0.36, 0.10, g, false)
		h.mk(HeliBase.rbox(0.028, 0.18, 0.42, 0.008), am, sd * (w * 0.50), 0.14, -0.01, g, false)
		for bk in 3:
			h.screw(sd * (w * 0.48), 0.20 + bk * 0.16, 0.0, g, 0.0032)
	# Angled armored backrest plate + ribbed ballistic cushion + helmet headrest
	var bk := h.grp(g, 0, 0.44, 0.19)
	bk.rotation.x = 0.12
	h.mk(HeliBase.rbox(w, 0.62, 0.045, 0.014), am, 0, 0, 0.02, bk, false)
	h.mk(HeliBase.rbox(w * 0.88, 0.56, 0.055, 0.022), pm, 0, 0, -0.015, bk, false)
	for yy in [-0.18, -0.06, 0.06, 0.18]:
		h.mk(Gfx.box(w * 0.78, 0.007, 0.010), h.M.black, 0, yy, -0.044, bk, false)
	# Contoured armored headrest with helmet clearance recess
	h.mk(HeliBase.rbox(w * 0.56, 0.16, 0.065, 0.018), am, 0, 0.37, 0.01, bk, false)
	h.mk(HeliBase.rbox(w * 0.48, 0.13, 0.045, 0.018), pm, 0, 0.37, -0.018, bk, false)
	# 5-point military harness + chrome D-rings + rotary quick-release buckle
	for sd in [-1.0, 1.0]:
		var sb := h.mk(Gfx.box(0.036, 0.48, 0.008), belt_m, sd * 0.09, 0.02, -0.045, bk, false)
		sb.rotation.z = sd * 0.10
		h.mk(Gfx.box(0.042, 0.020, 0.011), h.M.brushed, sd * 0.088, 0.07, -0.048, bk, false)
		h.mk(Gfx.line_tube(Vector3(sd * w * 0.44, 0.16, 0.08), Vector3(sd * 0.05, 0.175, -0.08), 0.018, 4), belt_m, 0, 0, 0, g, false)
	h.mk(Gfx.cyl(0.038, 0.038, 0.016, 16), h.M.gunmetal, 0, 0.18, -0.09, g, false).rotation.x = PI / 2
	h.mk(Gfx.cyl(0.028, 0.028, 0.018, 16), h.M.chrome, 0, 0.18, -0.092, g, false).rotation.x = PI / 2
	h.mk(Gfx.cyl(0.012, 0.012, 0.020, 12), h.M.red_anod, 0, 0.18, -0.094, g, false).rotation.x = PI / 2
	return g

## Halon aircraft fire extinguisher mounted in brushed steel clamping bracket with brass valve & pressure gauge.
static func fire_extinguisher(h: HeliBase, parent: Node3D, pos: Vector3, rot := Vector3.ZERO, sc := 1.0) -> Node3D:
	var g := h.grp(parent, pos.x, pos.y, pos.z)
	g.rotation = rot
	g.scale = Vector3.ONE * sc
	h.mk(Gfx.box(0.064, 0.30, 0.008), h.M.gunmetal, 0, 0, -0.046, g, false)
	for sy in [-0.075, 0.065]:
		h.mk(Gfx.torus(0.045, 0.0045, 16, 6), h.M.brushed, 0, sy, 0, g, false)
	h.mk(Gfx.cyl(0.042, 0.042, 0.25, 16), h.M.red_anod, 0, -0.01, 0, g, false)
	h.mk(Gfx.sphere(0.042, 16, 8), h.M.red_anod, 0, 0.115, 0, g, false)
	h.mk(Gfx.cyl(0.016, 0.020, 0.042, 12), h.M.brass, 0, 0.165, 0, g, false)
	h.mk(Gfx.cyl(0.011, 0.011, 0.008, 12), h.M.white_ring, 0, 0.168, 0.018, g, false).rotation.x = PI / 2
	h.mk(Gfx.box(0.012, 0.010, 0.056), h.M.chrome, 0, 0.192, -0.022, g, false).rotation.x = -0.25
	h.mk(Gfx.cyl(0.007, 0.014, 0.048, 10), h.M.black, 0, 0.165, 0.036, g, false).rotation.x = PI / 2
	h.mk(Gfx.cyl(0.0428, 0.0428, 0.065, 16), h.M.white_ring, 0, 0.01, 0, g, false)
	return g

## Mounted aviation First Aid / survival kit case with high-contrast red cross emblem & chrome latches.
static func first_aid_kit(h: HeliBase, parent: Node3D, pos: Vector3, rot := Vector3.ZERO, olive := false) -> Node3D:
	var g := h.grp(parent, pos.x, pos.y, pos.z)
	g.rotation = rot
	var cm: Material = HeliBase.surf_mat(Color("4a5642"), Color("323b2c"), 0.72, 0.04, 12.0, 1.3, 0.0, 0.10, 0.04) if olive else h.M.white_ring
	h.mk(HeliBase.rbox(0.19, 0.14, 0.068, 0.010), cm, 0, 0, 0, g, false)
	h.mk(Gfx.box(0.062, 0.018, 0.004), h.M.red_anod, 0, 0, 0.035, g, false)
	h.mk(Gfx.box(0.018, 0.062, 0.004), h.M.red_anod, 0, 0, 0.035, g, false)
	for sx in [-0.055, 0.055]:
		h.mk(Gfx.box(0.014, 0.016, 0.010), h.M.chrome, sx, 0.068, 0.022, g, false)
	h.mk(Gfx.torus(0.024, 0.004, 12, 6), h.M.gunmetal, 0, 0.075, 0, g, false)
	return g

## Aviation pilot headset (David Clark / Bose style) hanging from a chrome bulkhead hook.
static func headset(h: HeliBase, parent: Node3D, pos: Vector3, rot := Vector3.ZERO, green_cups := true) -> Node3D:
	var g := h.grp(parent, pos.x, pos.y, pos.z)
	g.rotation = rot
	var cup_m: Material = HeliBase.surf_mat(Color("3b644a"), Color("264432"), 0.42, 0.12, 16.0, 0.9, 0.0, 0.18, 0.05) if green_cups else h.M.gunmetal
	h.mk(Gfx.box(0.024, 0.036, 0.006), h.M.brushed, 0, 0.095, -0.024, g, false)
	h.mk(Gfx.cyl(0.0045, 0.0045, 0.036, 8), h.M.chrome, 0, 0.090, -0.006, g, false).rotation.x = PI / 2
	h.mk(Gfx.torus(0.076, 0.004, 18, 6), h.M.chrome, 0, 0.015, 0, g, false)
	h.mk(HeliBase.rbox(0.082, 0.018, 0.022, 0.007), h.M.leather_dark, 0, 0.090, 0, g, false)
	for sd in [-1.0, 1.0]:
		h.mk(Gfx.sphere(0.036, 14, 8), cup_m, sd * 0.062, -0.040, 0, g, false).scale = Vector3(0.75, 1.0, 0.88)
		h.mk(Gfx.torus(0.032, 0.011, 14, 6), h.M.rubber, sd * 0.044, -0.040, 0, g, false).rotation.z = PI / 2
	h.mk(Gfx.line_tube(Vector3(-0.065, -0.058, 0.012), Vector3(-0.025, -0.092, 0.062), 0.0032, 6), h.M.gunmetal, 0, 0, 0, g, false)
	h.mk(Gfx.capsule(0.0085, 0.022), h.M.rubber, -0.022, -0.095, 0.066, g, false).rotation.z = 0.8
	return g

## Riveted rear-bulkhead LRU avionics / IFF / circuit-breaker rack with Dzus latches, louvers & status LEDs.
static func avionics_bay(h: HeliBase, parent: Node3D, pos: Vector3, rot: Vector3, w := 0.36, hh := 0.44, d := 0.14, style := "nvg") -> Node3D:
	var g := h.grp(parent, pos.x, pos.y, pos.z)
	g.rotation = rot
	var is_nvg: bool = style == "nvg"
	var led_c := Color("42ff88") if is_nvg else (Color("ff7040") if style == "soviet" else Color("ffb840"))
	h.mk(HeliBase.rbox(w, hh, d, 0.010), h.M.gunmetal, 0, 0, 0, g, false)
	for sx in [-w * 0.44, w * 0.44]:
		for sy in [-hh * 0.44, hh * 0.44]:
			h.screw(sx, sy, d * 0.5 + 0.001, g, 0.0035)
	var n_trays := 3
	var th := (hh - 0.04) / float(n_trays)
	for k in n_trays:
		var ty := (float(k) - 1.0) * th
		h.mk(Gfx.box(w - 0.036, th - 0.016, 0.008), h.M.anod, 0, ty, d * 0.5 + 0.003, g, false)
		for lv in 4:
			h.mk(Gfx.box(w * 0.42, 0.004, 0.004), h.M.black, -w * 0.12, ty - th * 0.22 + lv * (th * 0.14), d * 0.5 + 0.007, g, false)
		h.mk(Gfx.box(0.010, th * 0.50, 0.018), h.M.brushed, w * 0.36, ty, d * 0.5 + 0.012, g, false)
		h.mk(Gfx.cyl(0.012, 0.012, 0.016, 12), h.M.chrome, w * 0.22, ty - th * 0.12, d * 0.5 + 0.010, g, false).rotation.x = PI / 2
		h.mk(Gfx.sphere(0.0042, 8, 6), Gfx.unshaded(led_c if k != 1 else Color("44ee88"), 2.0), w * 0.22, ty + th * 0.18, d * 0.5 + 0.008, g, false)
	return g

## Contoured structural aircraft cabin rib arch framing ceiling & upper cabin sides.
static func cabin_rib_arch(h: HeliBase, parent: Node3D, w: float, y_bot: float, y_top: float, z: float, mat: Material) -> void:
	var tk := 0.042; var dp := 0.046
	var hw := w * 0.5
	var hh := y_top - y_bot
	var ym := (y_bot + y_top) * 0.5
	h.mk(HeliBase.rbox(tk, hh * 0.86, dp, 0.008), mat, -hw, ym - hh * 0.04, z, parent, false)
	h.mk(HeliBase.rbox(tk, hh * 0.86, dp, 0.008), mat,  hw, ym - hh * 0.04, z, parent, false)
	h.mk(HeliBase.rbox(w * 0.92, tk, dp, 0.010), mat, 0, y_top - tk * 0.4, z, parent, false)
	for sd in [-1.0, 1.0]:
		var gs := h.mk(HeliBase.rbox(0.14, tk, dp * 0.92, 0.008), mat, sd * (hw - 0.06), y_top - 0.06, z, parent, false)
		gs.rotation.z = -sd * 0.65

## Recessed overhead cabin LED dome / passenger reading light fixture.
static func ceiling_light(h: HeliBase, parent: Node3D, pos: Vector3, w := 0.22, warm := true) -> void:
	var g := h.grp(parent, pos.x, pos.y, pos.z)
	h.mk(HeliBase.rbox(w, 0.018, 0.065, 0.006), h.M.gunmetal, 0, 0, 0, g, false)
	h.mk(Gfx.box(w - 0.03, 0.006, 0.042), Gfx.unshaded(Color("fff2dc") if warm else Color("e6f4ff"), 1.35), 0, -0.010, 0, g, false)

