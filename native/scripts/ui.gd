class_name UI extends CanvasLayer
## Authentic aviation-grade 2D interface: live 3D apron hangar selector, minimal telemetry HUD,
## collapsible flight-deck drawer, controls overlay (F1), pilot's manual (M), and licences.

var main  # Main node
var root: Control
var start_box: Control
var help: PanelContainer; var panel: PanelContainer; var hud_l: Label; var tip: PanelContainer; var tip_l: RichTextLabel
var mode_l: RichTextLabel; var msg: RichTextLabel; var steps: RichTextLabel; var live := ""; var xh: Control
var stick: Panel; var sdot: Panel; var pmark: Panel; var cbar: ColorRect
var man: PanelContainer; var man_t: RichTextLabel; var lic: PanelContainer
var tod_s: HSlider; var tod_l: Label; var les_opt: OptionButton; var tip_id := ""
var cur_steps: Array = []; var cur_done: Array = []
var font_mono: SystemFont
var preview_air := "r44"
var start_running := true
var _air_btns := {}
var _spec_title: Label; var _spec_role: Label; var _spec_body: RichTextLabel

const AMBER := Color("e6a93c")
const CYAN := Color("6cc4e8")
const GREEN := Color("4cd97b")
const TEXT_HI := Color("edf1f5")
const TEXT_DIM := Color("8d9aa8")
const BG_DARK := Color(0.055, 0.068, 0.085, 0.88)
const BORDER_SUB := Color(0.24, 0.30, 0.37, 0.72)

func _ready() -> void:
	root = Control.new(); root.set_anchors_preset(Control.PRESET_FULL_RECT); root.mouse_filter = Control.MOUSE_FILTER_IGNORE; add_child(root)
	font_mono = SystemFont.new(); font_mono.font_names = PackedStringArray(["Consolas", "Cascadia Mono", "Menlo", "DejaVu Sans Mono", "monospace"])
	var th := Theme.new(); th.default_font_size = 13; root.theme = th

func sbox(alpha := 0.86, radius := 4, border := BORDER_SUB) -> StyleBoxFlat:
	var s := StyleBoxFlat.new()
	s.bg_color = Color(BG_DARK.r, BG_DARK.g, BG_DARK.b, alpha)
	s.border_color = border
	s.set_border_width_all(1)
	s.set_corner_radius_all(radius)
	s.content_margin_left = 12; s.content_margin_right = 12; s.content_margin_top = 8; s.content_margin_bottom = 8
	return s

func box(parent: Control, alpha := 0.86) -> PanelContainer:
	var p := PanelContainer.new(); p.add_theme_stylebox_override("panel", sbox(alpha)); parent.add_child(p); return p

func rtl(parent: Control, txt := "", fit := true) -> RichTextLabel:
	var r := RichTextLabel.new(); r.bbcode_enabled = true; r.fit_content = fit; r.text = txt; r.scroll_active = not fit
	r.mouse_filter = Control.MOUSE_FILTER_PASS; parent.add_child(r); return r

func button(parent: Control, txt: String, cb: Callable, accent := false) -> Button:
	var b := Button.new(); b.text = txt; b.pressed.connect(cb); b.focus_mode = Control.FOCUS_NONE
	var sb := sbox(0.92, 3, AMBER if accent else BORDER_SUB)
	sb.bg_color = Color(0.18, 0.14, 0.06, 0.95) if accent else Color(0.09, 0.115, 0.145, 0.92)
	sb.content_margin_top = 6; sb.content_margin_bottom = 6
	var sh := sb.duplicate() as StyleBoxFlat
	sh.border_color = AMBER; sh.bg_color = sb.bg_color.lightened(0.08)
	b.add_theme_stylebox_override("normal", sb)
	b.add_theme_stylebox_override("hover", sh)
	b.add_theme_stylebox_override("pressed", sh)
	b.add_theme_color_override("font_color", AMBER if accent else TEXT_HI)
	parent.add_child(b)
	return b

# ------------------------------------------------------------------ hangar / start screen
func show_start(selected_id := "r44") -> void:
	preview_air = selected_id
	_air_btns.clear()
	start_box = Control.new(); start_box.set_anchors_preset(Control.PRESET_FULL_RECT); start_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(start_box)

	# Subtle top header bar (keeps center viewport 100% open to showcase the live 3D helicopter on the apron!)
	var top := PanelContainer.new()
	var tsb := sbox(0.84, 0, Color(0.24, 0.30, 0.37, 0.5))
	tsb.border_width_left = 0; tsb.border_width_right = 0; tsb.border_width_top = 0
	top.add_theme_stylebox_override("panel", tsb)
	top.anchor_right = 1.0; top.offset_bottom = 52
	start_box.add_child(top)
	var thb := HBoxContainer.new(); thb.add_theme_constant_override("separation", 18); top.add_child(thb)
	var title_v := VBoxContainer.new(); title_v.add_theme_constant_override("separation", 0); thb.add_child(title_v)
	var t := Label.new(); t.text = "ROTARY WING FLIGHT SIMULATOR"
	t.add_theme_font_size_override("font_size", 18); t.add_theme_color_override("font_color", TEXT_HI); title_v.add_child(t)
	var sub := Label.new(); sub.text = "AERODYNAMICS, SYSTEMS & PROCEDURAL FLIGHT TRAINER"
	sub.add_theme_font_size_override("font_size", 10); sub.add_theme_color_override("font_color", TEXT_DIM); title_v.add_child(sub)
	var spacer := Control.new(); spacer.size_flags_horizontal = Control.SIZE_EXPAND_FILL; thb.add_child(spacer)
	button(thb, "Licences", show_licences)
	button(thb, "Quit", func(): main.get_tree().quit())

	# Left aircraft hangar roster
	var left := box(start_box, 0.88)
	left.anchor_bottom = 1.0; left.offset_left = 16; left.offset_right = 310; left.offset_top = 66; left.offset_bottom = -16
	var sc := ScrollContainer.new(); sc.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED; left.add_child(sc)
	var lv := VBoxContainer.new(); lv.size_flags_horizontal = Control.SIZE_EXPAND_FILL; lv.add_theme_constant_override("separation", 5); sc.add_child(lv)
	var hdr := Label.new(); hdr.text = "AIRCRAFT FLEET (10)"
	hdr.add_theme_font_size_override("font_size", 11); hdr.add_theme_color_override("font_color", AMBER); lv.add_child(hdr)

	var last_cat := ""
	for id in AircraftDB.all_ids():
		var sp := AircraftDB.get_spec(id)
		if sp.category != last_cat:
			last_cat = sp.category
			var cl := Label.new(); cl.text = last_cat
			cl.add_theme_font_size_override("font_size", 10); cl.add_theme_color_override("font_color", TEXT_DIM)
			var pad := MarginContainer.new(); pad.add_theme_constant_override("margin_top", 6); pad.add_child(cl); lv.add_child(pad)
		var b := Button.new()
		b.text = sp.name + "\n" + sp.role
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		b.focus_mode = Control.FOCUS_NONE
		b.custom_minimum_size = Vector2(0, 46)
		b.pressed.connect(func(): _select_preview(id))
		lv.add_child(b)
		_air_btns[id] = b

	# Right-bottom technical specification & flight setup card
	var right := box(start_box, 0.90)
	right.anchor_left = 1.0; right.anchor_right = 1.0; right.anchor_top = 1.0; right.anchor_bottom = 1.0
	right.offset_left = -396; right.offset_right = -16; right.offset_top = -410; right.offset_bottom = -16
	var rv := VBoxContainer.new(); rv.add_theme_constant_override("separation", 8); right.add_child(rv)
	_spec_title = Label.new(); _spec_title.add_theme_font_size_override("font_size", 20); _spec_title.add_theme_color_override("font_color", TEXT_HI); rv.add_child(_spec_title)
	_spec_role = Label.new(); _spec_role.add_theme_font_size_override("font_size", 11); _spec_role.add_theme_color_override("font_color", AMBER); rv.add_child(_spec_role)
	_spec_body = rtl(rv, ""); _spec_body.add_theme_font_override("normal_font", font_mono); _spec_body.add_theme_font_size_override("normal_font_size", 12)

	var sep := HSeparator.new(); rv.add_child(sep)
	var grid := GridContainer.new(); grid.columns = 2; grid.add_theme_constant_override("h_separation", 10); grid.add_theme_constant_override("v_separation", 6); rv.add_child(grid)

	var add_opt := func(lbl: String, items: Array, sel: int, cb: Callable):
		var l := Label.new(); l.text = lbl; l.add_theme_color_override("font_color", TEXT_DIM); l.add_theme_font_size_override("font_size", 12); grid.add_child(l)
		var ob := OptionButton.new(); ob.focus_mode = Control.FOCUS_NONE; ob.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		for s in items: ob.add_item(s)
		ob.selected = clampi(sel, 0, items.size() - 1); ob.item_selected.connect(cb); grid.add_child(ob)

	add_opt.call("Start state", ["Ready on Pad (Running)", "Cold & Dark (Checklist)"], 0 if start_running else 1, func(i): start_running = (i == 0))
	var tod_vals := [6.5, 13.5, 19.2, 22.5]
	add_opt.call("Time of day", ["Dawn (06:30)", "Afternoon (13:30)", "Golden Hour (19:12)", "Night (22:30)"], 1, func(i): main.TOD.h = tod_vals[i]; main.settings.tod = tod_vals[i]; main._last_tod = -1.0)
	add_opt.call("Graphics", ["Low (Light / Quiet)", "Medium (Balanced)", "High (Detailed)"], main.settings.quality, func(i): main.apply_quality(i))
	var caps := [60, 90, 120, 0]
	add_opt.call("FPS / Thermal Cap", ["60 FPS (Cool & Quiet)", "90 FPS", "120 FPS", "Uncapped"], maxi(0, caps.find(main.settings.fps_cap)), func(i): main.apply_fps_cap(caps[i]))

	var go := button(rv, "LAUNCH FLIGHT", func():
		main.settings.lesson = "free" if start_running else "start"
		main.switch_aircraft(preview_air, start_running)
	, true)
	go.custom_minimum_size = Vector2(0, 42)
	go.add_theme_font_size_override("font_size", 15)

	_refresh_preview_card()

func _select_preview(id: String) -> void:
	preview_air = id
	_refresh_preview_card()
	if main and main.has_method("preview_aircraft"):
		main.preview_aircraft(id)

func _refresh_preview_card() -> void:
	for id in _air_btns:
		var b: Button = _air_btns[id]
		var sel: bool = (id == preview_air)
		var sb := sbox(0.95 if sel else 0.65, 3, AMBER if sel else Color(0.20, 0.25, 0.31, 0.55))
		sb.border_width_left = 3 if sel else 1
		sb.bg_color = Color(0.12, 0.16, 0.21, 0.96) if sel else Color(0.06, 0.08, 0.10, 0.72)
		sb.content_margin_left = 10; sb.content_margin_top = 6; sb.content_margin_bottom = 6
		var sh := sb.duplicate() as StyleBoxFlat; sh.border_color = AMBER
		b.add_theme_stylebox_override("normal", sb); b.add_theme_stylebox_override("hover", sh); b.add_theme_stylebox_override("pressed", sh)
		b.add_theme_color_override("font_color", TEXT_HI if sel else Color("b6c0cc"))
	var sp := AircraftDB.get_spec(preview_air)
	if _spec_title: _spec_title.text = sp.name
	if _spec_role: _spec_role.text = "%s  //  %s" % [sp.category, sp.role.to_upper()]
	if _spec_body:
		_spec_body.text = (
			"[color=#8d9aa8]POWERPLANT [/color] %s\n" +
			"[color=#8d9aa8]MAIN ROTOR [/color] %s\n" +
			"[color=#8d9aa8]TAIL ROTOR [/color] %s\n" +
			"[color=#8d9aa8]MAX WEIGHT [/color] %s\n" +
			"[color=#8d9aa8]MAX SPEED  [/color] %s\n" +
			"[color=#8d9aa8]GEAR       [/color] %s"
		) % [sp.engine_desc, sp.rotor_desc, sp.tail_desc, sp.mtow_desc, sp.vne_desc, sp.gear_desc]

# ------------------------------------------------------------------ in-game UI
func build_game(air_id: String) -> void:
	var sp := AircraftDB.get_spec(air_id)
	# Controls reference overlay (hidden by default for unobstructed windshield; toggle with F1)
	help = box(root, 0.92); help.position = Vector2(14, 52); help.custom_minimum_size.x = 350; help.visible = false
	rtl(help, "[color=#e6a93c][b]FLIGHT CONTROLS[/b][/color]  [color=#8d9aa8](F1 to close)[/color]\n" +
		"Click viewport  — Capture mouse for cyclic (Esc releases)\n" +
		"Mouse X / Y     — Cyclic roll / pitch · [b]Space[/b] center\n" +
		"[b]Hold Alt[/b]        — Free look & click cockpit switches\n" +
		"[b]W / S[/b]           — Collective up / down\n" +
		"[b]A / D[/b]           — Anti-torque pedals · [b]X[/b] center\n" +
		"[b]T / G[/b]           — Throttle / governor grip\n" +
		"[b]V / C[/b]           — Cockpit / Chase / Orbit · Wheel zoom\n" +
		"[b]Z[/b] Reset view · [b]F[/b] Landing light · [b]Shift+F[/b] Dome light\n" +
		"[b]N[/b] +1 hour · [b]H[/b] Toggle drawer · [b]M[/b] Manual\n" +
		"[b]P[/b] Pause · [b]Backspace[/b] Reset · [b]F11[/b] Fullscreen · [b]I[/b] AI Pilot")

	# Minimal top status strip
	var mb := box(root, 0.72); mb.anchor_left = .5; mb.anchor_right = .5; mb.offset_top = 10; mb.grow_horizontal = Control.GROW_DIRECTION_BOTH
	mode_l = rtl(mb, ""); mode_l.autowrap_mode = TextServer.AUTOWRAP_OFF; mode_l.add_theme_font_size_override("normal_font_size", 11)

	# Collapsible right flight-deck drawer (H toggles)
	panel = box(root, 0.86); panel.anchor_left = 1; panel.anchor_right = 1; panel.anchor_bottom = 1
	panel.offset_left = -316; panel.offset_right = -12; panel.offset_top = 12; panel.offset_bottom = -112
	panel.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	var sc := ScrollContainer.new(); sc.custom_minimum_size = Vector2(284, 0); sc.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED; panel.add_child(sc)
	var v := VBoxContainer.new(); v.size_flags_horizontal = Control.SIZE_EXPAND_FILL; v.add_theme_constant_override("separation", 6); sc.add_child(v)

	var phdr := Label.new(); phdr.text = sp.name.to_upper()
	phdr.add_theme_font_size_override("font_size", 13); phdr.add_theme_color_override("font_color", AMBER); v.add_child(phdr)

	var row := func(lbl: String, c: Control):
		var h := HBoxContainer.new(); var l := Label.new(); l.text = lbl; l.add_theme_color_override("font_color", TEXT_DIM); l.add_theme_font_size_override("font_size", 12)
		h.add_child(l); c.size_flags_horizontal = Control.SIZE_EXPAND_FILL; h.add_child(c); v.add_child(h)

	var air := OptionButton.new(); air.focus_mode = Control.FOCUS_NONE
	var ids := AircraftDB.all_ids()
	for id in ids: air.add_item(AircraftDB.get_spec(id).name)
	air.selected = maxi(0, ids.find(air_id))
	air.item_selected.connect(func(i): main.switch_aircraft(ids[i], true))
	row.call("Aircraft ", air)

	les_opt = OptionButton.new(); les_opt.focus_mode = Control.FOCUS_NONE
	for s in ["Checklist: Cold Start", "Checklist: Shutdown", "Free Flight"]: les_opt.add_item(s)
	les_opt.selected = maxi(0, ["start", "shut", "free"].find(main.settings.lesson))
	les_opt.item_selected.connect(func(i): main.set_lesson(["start", "shut", "free"][i]))
	row.call("Mode ", les_opt)

	steps = rtl(v, ""); steps.custom_minimum_size.x = 276; steps.add_theme_font_size_override("normal_font_size", 12)

	var r := HBoxContainer.new(); r.add_theme_constant_override("separation", 6); v.add_child(r)
	button(r, "Quick Start", func(): main.quick(), true).size_flags_horizontal = Control.SIZE_EXPAND_FILL
	button(r, "Reset", func(): main.reset()).size_flags_horizontal = Control.SIZE_EXPAND_FILL

	var r_doc := HBoxContainer.new(); r_doc.add_theme_constant_override("separation", 6); v.add_child(r_doc)
	button(r_doc, "Manual (M)", toggle_manual).size_flags_horizontal = Control.SIZE_EXPAND_FILL
	button(r_doc, "Controls (F1)", toggle_help).size_flags_horizontal = Control.SIZE_EXPAND_FILL

	var sas := CheckBox.new(); sas.text = "SAS Attitude Hold"; sas.button_pressed = main.settings.sas; sas.focus_mode = Control.FOCUS_NONE
	sas.toggled.connect(func(b): main.settings.sas = b); v.add_child(sas)

	var sens := HSlider.new(); sens.min_value = .3; sens.max_value = 3; sens.step = .1; sens.value = main.settings.sens; sens.focus_mode = Control.FOCUS_NONE
	sens.value_changed.connect(func(x): main.settings.sens = x); row.call("Cyclic Sens ", sens)

	tod_s = HSlider.new(); tod_s.min_value = 0; tod_s.max_value = 24; tod_s.step = .05; tod_s.value = main.TOD.h; tod_s.focus_mode = Control.FOCUS_NONE
	tod_s.value_changed.connect(func(x): if tod_s.has_focus() or Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT): main.TOD.h = x; main.settings.tod = x; main._last_tod = -1.0)
	var th := HBoxContainer.new(); var tl := Label.new(); tl.text = "Time "; tl.add_theme_color_override("font_color", TEXT_DIM); th.add_child(tl); tod_s.size_flags_horizontal = Control.SIZE_EXPAND_FILL; th.add_child(tod_s); tod_l = Label.new(); tod_l.add_theme_font_override("font", font_mono); th.add_child(tod_l); v.add_child(th)

	var cyc := OptionButton.new(); cyc.focus_mode = Control.FOCUS_NONE
	var cv := [0.0, 1.0, 6.0, 60.0]
	for s in ["Paused", "1x (24m/day)", "6x (4m/day)", "60x (Demo)"]: cyc.add_item(s)
	cyc.selected = maxi(0, cv.find(main.settings.cyc)); cyc.item_selected.connect(func(i): main.TOD.speed = cv[i]; main.settings.cyc = cv[i]); row.call("Time Rate ", cyc)

	var wind := OptionButton.new(); wind.focus_mode = Control.FOCUS_NONE
	var wv := [0.0, 3.0, 6.0]
	for s in ["Calm (0 kt)", "Light (6 kt / 300°)", "Moderate (12 kt)"]: wind.add_item(s)
	wind.selected = maxi(0, wv.find(main.wind_spd)); wind.item_selected.connect(func(i): main.wind_spd = wv[i]; main.settings.wind = wv[i]); row.call("Wind ", wind)

	var q := OptionButton.new(); q.focus_mode = Control.FOCUS_NONE
	for s in ["Low", "Medium", "High"]: q.add_item(s)
	q.selected = main.settings.quality; q.item_selected.connect(func(i): main.apply_quality(i)); row.call("Graphics ", q)

	var fc := OptionButton.new(); fc.focus_mode = Control.FOCUS_NONE
	var caps := [60, 90, 120, 0]
	for s in ["60 FPS", "90 FPS", "120 FPS", "Uncapped"]: fc.add_item(s)
	fc.selected = maxi(0, caps.find(main.settings.fps_cap)); fc.item_selected.connect(func(i): main.apply_fps_cap(caps[i])); row.call("FPS Cap ", fc)

	var r2 := HBoxContainer.new(); r2.add_theme_constant_override("separation", 6); v.add_child(r2)
	button(r2, "Hangar", func(): main.switch_aircraft("")).size_flags_horizontal = Control.SIZE_EXPAND_FILL
	button(r2, "Licences", show_licences).size_flags_horizontal = Control.SIZE_EXPAND_FILL
	button(r2, "Quit", func(): main.get_tree().quit()).size_flags_horizontal = Control.SIZE_EXPAND_FILL

	# Minimal bottom-left aviation telemetry bar
	var hb := box(root, 0.80); hb.anchor_top = 1; hb.anchor_bottom = 1; hb.offset_left = 12; hb.offset_bottom = -12; hb.grow_vertical = Control.GROW_DIRECTION_BEGIN
	hud_l = Label.new(); hud_l.add_theme_font_override("font", font_mono); hud_l.add_theme_font_size_override("font_size", 12); hud_l.add_theme_color_override("font_color", TEXT_HI); hb.add_child(hud_l)

	# Compact cyclic + collective + pedal indicator (bottom-right)
	stick = Panel.new(); stick.add_theme_stylebox_override("panel", sbox(0.80, 4)); root.add_child(stick)
	stick.anchor_left = 1; stick.anchor_right = 1; stick.anchor_top = 1; stick.anchor_bottom = 1
	stick.offset_left = -108; stick.offset_right = -12; stick.offset_top = -104; stick.offset_bottom = -12
	var cl1 := ColorRect.new(); cl1.color = Color(0.32, 0.40, 0.48, 0.7); cl1.position = Vector2(52, 8); cl1.size = Vector2(1, 70); stick.add_child(cl1)
	var cl2 := ColorRect.new(); cl2.color = Color(0.32, 0.40, 0.48, 0.7); cl2.position = Vector2(17, 43); cl2.size = Vector2(70, 1); stick.add_child(cl2)
	sdot = Panel.new(); var ds := StyleBoxFlat.new(); ds.bg_color = AMBER; ds.set_corner_radius_all(4); sdot.add_theme_stylebox_override("panel", ds); sdot.size = Vector2(8, 8); stick.add_child(sdot)
	# Collective vertical bar on left edge
	var cbg := ColorRect.new(); cbg.color = Color(0.14, 0.18, 0.22, 0.9); cbg.position = Vector2(6, 8); cbg.size = Vector2(5, 70); stick.add_child(cbg)
	cbar = ColorRect.new(); cbar.color = CYAN; cbar.position = Vector2(6, 78); cbar.size = Vector2(5, 0); stick.add_child(cbar)
	# Pedal horizontal bar along bottom edge
	var pbg := ColorRect.new(); pbg.color = Color(0.14, 0.18, 0.22, 0.9); pbg.position = Vector2(17, 82); pbg.size = Vector2(70, 4); stick.add_child(pbg)
	pmark = Panel.new(); var psb := StyleBoxFlat.new(); psb.bg_color = GREEN; pmark.add_theme_stylebox_override("panel", psb); pmark.size = Vector2(6, 6); pmark.position = Vector2(49, 81); stick.add_child(pmark)

	tip = box(root, 0.92); tip.visible = false; tip.custom_minimum_size.x = 320; tip.mouse_filter = Control.MOUSE_FILTER_IGNORE; tip.z_index = 5
	tip_l = rtl(tip, ""); tip_l.custom_minimum_size.x = 300; tip_l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	xh = Control.new(); xh.visible = false; root.add_child(xh); xh.anchor_left = .5; xh.anchor_right = .5; xh.anchor_top = .5; xh.anchor_bottom = .5
	xh.draw.connect(func(): xh.draw_arc(Vector2.ZERO, 6, 0, TAU, 24, Color.BLACK, 3); xh.draw_arc(Vector2.ZERO, 6, 0, TAU, 24, AMBER, 1.5))
	msg = RichTextLabel.new(); msg.bbcode_enabled = true; msg.fit_content = true
	msg.anchor_left = .5; msg.anchor_right = .5; msg.anchor_top = .38; msg.anchor_bottom = .38; msg.offset_left = -350; msg.offset_right = 350; msg.offset_top = -60
	msg.add_theme_font_size_override("normal_font_size", 24); msg.add_theme_color_override("font_shadow_color", Color.BLACK)
	msg.add_theme_constant_override("shadow_offset_y", 2); msg.visible = false; msg.mouse_filter = Control.MOUSE_FILTER_IGNORE; root.add_child(msg)

func sync_lesson(k: String) -> void:
	if les_opt:
		var idx := ["start", "shut", "free"].find(k)
		if idx >= 0 and les_opt.selected != idx:
			les_opt.selected = idx

func render_steps(st: Array, done: Array) -> void:
	cur_steps = st; cur_done = done; _draw_steps()

func _draw_steps() -> void:
	if not steps: return
	var cur := cur_done.find(false); var s := ""
	for i in cur_steps.size():
		if cur_done[i]: s += "[color=#4cd97b][OK] " + cur_steps[i][1] + "[/color]\n"
		elif i == cur: s += "[color=#e6a93c]>[/color] [b]" + cur_steps[i][1] + "[/b]\n[color=#6cc4e8][font_size=11]" + live + "[/font_size][/color]\n"
		else: s += "[color=#7b8896]  " + cur_steps[i][1] + "[/color]\n"
	if cur < 0: s += "[color=#4cd97b][b]CHECKLIST COMPLETE[/b][/color]"
	steps.text = s

func set_live(t: String) -> void:
	if t != live:
		live = t; _draw_steps()

func set_mode(al: bool, fl: bool) -> void:
	if not mode_l: return
	xh.visible = al; xh.queue_redraw()
	if al:
		mode_l.text = "[color=#e6a93c]FREE LOOK[/color]  ·  Aim crosshair at switch & click  ·  Right-click reverses"
	elif fl:
		mode_l.text = "[color=#4cd97b]FLIGHT CONTROL ACTIVE[/color]  ·  [b]Alt[/b] Free Look  ·  [b]Esc[/b] Cursor  ·  [b]F1[/b] Controls  ·  [b]H[/b] Drawer"
	else:
		mode_l.text = "Click viewport to capture cyclic  ·  Right-drag to look  ·  [b]F1[/b] Controls  ·  [b]H[/b] Drawer"
	var C: Dictionary = main.sim.C
	sdot.position = Vector2(52 + C.cx * 32 - 4, 43 - C.cy * 32 - 4)
	var ch := clampf(C.coll, 0, 1) * 70.0
	cbar.position.y = 78.0 - ch; cbar.size.y = ch
	pmark.position.x = 52.0 + C.ped * 32.0 - 3.0

func tod_ui(h: float) -> void:
	if not tod_s: return
	if not Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT): tod_s.set_value_no_signal(h)
	var hh := int(h); tod_l.text = "%02d:%02d" % [hh, int((h - hh) * 60)]

func typing() -> bool: return false

func show_tip(p: Vector2, id: String) -> void:
	if not tip: return
	main.hover = id; tip_id = id
	if id == "" or not main.CTRL.has(id):
		tip.visible = false; return
	tip.visible = true; refresh_tip()
	var vs := root.get_viewport_rect().size
	tip.position = Vector2(minf(p.x + 18, vs.x - 340), minf(p.y + 14, vs.y - tip.size.y - 10))

func refresh_tip() -> void:
	if not tip or not tip.visible or tip_id == "": return
	var c: Dictionary = main.CTRL[tip_id]
	tip_l.text = "[color=#e6a93c][font_size=13][b]%s[/b][/font_size][/color]\n%s%s" % [c.n, c.d, ("\n[color=#6cc4e8]State: " + str(c.g.call()) + "[/color]") if c.has("g") else ""]

func show_msg(t: String) -> void:
	if msg: msg.text = "[center]" + t + "[/center]"; msg.visible = true
func hide_msg() -> void:
	if msg: msg.visible = false

func toggle_panels() -> void:
	if panel: panel.visible = not panel.visible

func toggle_help() -> void:
	if help: help.visible = not help.visible

func hud(m) -> void:
	var F: Sim = m.sim; var S := F.S; var e := Sim.euler_yxz(F.q); var vb := F.q.inverse() * (F.v - F.wind); var rr := F.Om / F.Om0
	var sp: Dictionary = F.SPEC
	var s := "%s  |  IAS %3d KT   GS %3d KT   HDG %03d°   AGL %4d FT   VS %+5d FPM\n" % [
		sp.short, roundi(maxf(0, -vb.z * 1.944)), roundi(Vector2(F.v.x, F.v.z).length() * 1.944),
		roundi(fposmod(-rad_to_deg(e.y), 360.0)) % 360, roundi(maxf(0, F.agl) * 3.281), roundi(F.v.y * 196.85)
	]
	if F.IS_TURBINE:
		var ng_str := "%d/%d%%" % [roundi(S.eng[0].ng), roundi(S.eng[1].ng)] if F.N_ENG > 1 else "%d%%" % roundi(S.eng[0].ng)
		s += "NR %3d%%   NG %s   EGT %3dC   COLL %3d%%   PED %+4d%%   CAM %s" % [
			roundi(rr * 100), ng_str, roundi(S.eng[0].egt), roundi(F.C.coll * 100), roundi(F.C.ped * 100),
			["COCKPIT", "CHASE", "ORBIT"][m.cam_mode]
		]
		if sp.metric:
			s += "   (%d km/h · %.1f m)" % [roundi(maxf(0, -vb.z * 3.6)), maxf(0, F.agl)]
	else:
		s += "NR %3d%%   ENG %3d%%   MAP %.1f\"   COLL %3d%%   PED %+4d%%   CAM %s" % [
			roundi(rr * 100), roundi(F.We / F.Om0 * 100), S.map, roundi(F.C.coll * 100), roundi(F.C.ped * 100),
			["COCKPIT", "CHASE", "ORBIT"][m.cam_mode]
		]
	var warns := ""
	if F.vrs > .3: warns += "  [VRS]"
	if not F.IS_TURBINE and S.ice > .1: warns += "  [CARB ICE]"
	if S.low: warns += "  [LOW RPM]"
	if m.paused: warns += "  [PAUSED]"
	if warns != "": s += "\n" + warns.strip_edges()
	hud_l.text = s

# ------------------------------------------------------------------ manual
func manual_open() -> bool: return man != null and man.visible

func toggle_manual() -> void:
	if man == null: _build_manual()
	elif man.visible:
		man.visible = false; return
	else: _fill_manual()
	man.visible = true
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE

func _build_manual() -> void:
	man = box(root, .96); man.set_anchors_preset(Control.PRESET_FULL_RECT); man.z_index = 8
	man.offset_left = 80; man.offset_right = -80; man.offset_top = 40; man.offset_bottom = -40
	var v := VBoxContainer.new(); man.add_child(v)
	var h := HBoxContainer.new(); h.alignment = BoxContainer.ALIGNMENT_END; v.add_child(h)
	button(h, "Close (M)", toggle_manual)
	man_t = rtl(v, "", false); man_t.size_flags_vertical = Control.SIZE_EXPAND_FILL; man_t.add_theme_font_size_override("normal_font_size", 14)
	man_t.selection_enabled = true
	_fill_manual()

func _fill_manual() -> void:
	var T := Catalog.text(); var mi8: bool = main.sim.IS_TURBINE
	var src: String = T.man8 if mi8 else T.man
	man_t.clear()
	var re := RegEx.new(); re.compile("\\[(diagram|photo):(\\w+)\\]|\\[gguide\\]|\\[mref\\]")
	var pos := 0
	for m in re.search_all(src):
		man_t.append_text(src.substr(pos, m.get_start() - pos)); pos = m.get_end()
		var tok := m.get_string()
		if tok == "[gguide]":
			if main.sim.AIR in ["r44", "mi8"]: _gauge_guide(main.sim.AIR == "mi8")
		elif tok == "[mref]":
			var C: Dictionary = main.CTRL
			for id in C:
				if id.ends_with("2"): continue
				man_t.append_text("[b]" + C[id].n + "[/b]\n    " + C[id].d + "\n")
		elif m.get_string(1) == "diagram": man_t.append_text(_diagram(m.get_string(2), mi8))
		else: pass
	man_t.append_text(src.substr(pos))

func _gauge_guide(mi8: bool) -> void:
	var T := Catalog.text(); var h = main.heli
	var vp: SubViewport = h.pn8_vp if mi8 else h.panel_vp
	var list: Array = h.G8 if mi8 else h.GA
	var PS: float = 1000.0 if mi8 else 1400.0
	for g in list:
		if g.get("dup", false): continue
		var at := AtlasTexture.new(); at.atlas = vp.get_texture()
		var c := Vector2(vp.size) / 2 + Vector2(g.x, -g.y) * PS; var r: float = g.r * PS * 1.15
		at.region = Rect2(c - Vector2(r, r), Vector2(2 * r, 2 * r))
		man_t.add_image(at, 110, 110)
		var nm: String = main.CTRL[g.id].n if main.CTRL.has(g.id) else g.id
		var desc: String = (T.guide8 if mi8 else T.guide).get(g.id, main.CTRL[g.id].d if main.CTRL.has(g.id) else "")
		man_t.append_text("  [b]" + nm + "[/b]\n" + desc + "\n\n")

func _diagram(id: String, mi8: bool) -> String:
	var D := {
		drive = "[code]Engine -> lower sheave -(V-belts)-> upper sheave + clutch -> sprag clutch -> main gearbox -> MAIN ROTOR\n                                                                          -> tail drive shaft -> TAIL ROTOR[/code]",
		engine = "[code]   cyl 2 =|        |= cyl 1\n   cyl 4 =|crankcase|= cyl 3     cooling fan · starter · alternator · dual magnetos\n   cyl 6 =|        |= cyl 5     carburetor / fuel injection + oil sump[/code]",
		gov = "[code]Collective -> correlator -> throttle valve -> engine + rotor RPM\n                    ^                                   |\n                    +------- governor motor <-----------+  holds 101-102 %[/code]",
		carb = "[code]OAT +15 C -> venturi -5 C (ice risk) -> cylinders\n               carb heat: warm shroud air melts throttle ice[/code]",
		turb = "[code]air -> compressor -> combustor -> gas-generator turbine (Ng) -> free power turbine (Nr) -> gearbox -> rotor[/code]"}
	if mi8 and id == "drive":
		return "[code]Turboshaft Engine(s) -> freewheel -> main reduction gearbox -> MAIN ROTOR\n                                                            -> tail drive shaft -> TAIL ROTOR[/code]\n"
	return D.get(id, "") + "\n"

# ------------------------------------------------------------------ licences
func show_licences() -> void:
	if lic:
		lic.visible = not lic.visible; return
	lic = box(root, .97); lic.set_anchors_preset(Control.PRESET_FULL_RECT); lic.z_index = 9
	lic.offset_left = 80; lic.offset_right = -80; lic.offset_top = 40; lic.offset_bottom = -40
	var v := VBoxContainer.new(); lic.add_child(v)
	var h := HBoxContainer.new(); h.alignment = BoxContainer.ALIGNMENT_END; v.add_child(h)
	button(h, "Close", func(): lic.visible = false)
	var t := rtl(v, "", false); t.size_flags_vertical = Control.SIZE_EXPAND_FILL; t.selection_enabled = true
	var own := FileAccess.get_file_as_string("res://LICENSE.txt")
	var s := "[color=#e6a93c][b]Helicopter Flying Simulator[/b][/color]\n\n" + own.replace("[", "[lb]") + "\n\n"
	s += "[color=#e6a93c][b]Trademarks[/b][/color]\nRobinson, Airbus, Bell, Boeing, and Mil are trademarks of their respective owners. Independent educational simulator.\n\n"
	s += "[color=#e6a93c][b]Godot Engine[/b][/color]\n" + Engine.get_license_text().replace("[", "[lb]") + "\n"
	t.text = s
