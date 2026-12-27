class_name UI extends CanvasLayer
## Authentic aviation-grade 2D interface: live 3D apron hangar selector, minimal telemetry HUD,
## collapsible flight-deck drawer, missions/drills coaching, replay bar, landing debrief, manual (M), and licences.

var main  # Main node
var root: Control
var start_box: Control
var help: PanelContainer; var panel: PanelContainer; var hud_l: Label; var tip: PanelContainer; var tip_l: RichTextLabel
var mode_l: RichTextLabel; var msg: RichTextLabel; var steps: RichTextLabel; var live := ""; var xh: Control
var stick: Panel; var sdot: Panel; var pmark: Panel; var cbar: ColorRect; var tbar: ColorRect
var man: PanelContainer; var man_t: RichTextLabel; var lic: PanelContainer
var tod_s: HSlider; var tod_l: Label; var les_opt: OptionButton; var tip_id := ""
var cur_steps: Array = []; var cur_done: Array = []
var font_mono: SystemFont
var preview_air := "r44"
var start_running := true
var _air_btns := {}
var _spec_title: Label; var _spec_role: Label; var _spec_body: RichTextLabel

# Hangar & in-flight mission / replay / debrief UI nodes
var start_mission_opt: OptionButton
var start_mission_brief: Label
var start_state_opt: OptionButton
var mission_opt: OptionButton
var mission_box: RichTextLabel
var mission_start_btn: Button
var mission_abort_btn: Button
var release_cargo_btn: Button
var watch_replay_btn: Button
var ribbon_btn: Button
var mission_banner: PanelContainer
var mission_banner_l: RichTextLabel

var replay_bar: PanelContainer
var replay_play_btn: Button
var replay_slider: HSlider
var replay_time_l: Label
var replay_ribbon_btn: Button
var replay_exit_btn: Button
var _replay_speed_btns := {}
var _replay_cam_btns: Array[Button] = []
var _scrub_updating := false
var _replay_active := false

var debrief_card: PanelContainer
var debrief_body: RichTextLabel
var _last_mission_id := ""
var _last_mission_state := {}

const AMBER := Color("e6a93c")
const CYAN := Color("6cc4e8")
const GREEN := Color("4cd97b")
const RED := Color("ff3b30")
const THROTTLE_COL := Color("ff9f1c")
const TEXT_HI := Color("edf1f5")
const TEXT_DIM := Color("8d9aa8")
const BG_DARK := Color(0.055, 0.068, 0.085, 0.88)
const BORDER_SUB := Color(0.24, 0.30, 0.37, 0.72)

const MISSION_IDS: Array[String] = ["", "pad_hop", "hems_cargo", "drill_engine", "drill_tail", "drill_vrs"]
const MISSION_FALLBACK := {
	"": {
		title = "Free Flight / Checklists",
		category = "FREE FLIGHT",
		brief = "Open airfield sandbox with interactive Cold Start and Shutdown checklists.",
	},
	"pad_hop": {
		title = "Precision Pad Hopping",
		category = "LANDING",
		brief = "4-leg route (Airfield -> Town -> Ferro-Alloy -> Hilltop Church) graded on accuracy & smoothness.",
	},
	"hems_cargo": {
		title = "HEMS / Cargo Transport",
		category = "TRANSPORT",
		brief = "Hover-hook slung supply pod at Airfield staging and deliver to Town Clearing.",
	},
	"drill_engine": {
		title = "Drill: Engine Failure / Autorotation",
		category = "EMERGENCY",
		brief = "Engine flameout at 260 m AGL — lower collective, hold 55-65 kt glide & Nr, flare and cushion.",
	},
	"drill_tail": {
		title = "Drill: Tail-Rotor Failure",
		category = "EMERGENCY",
		brief = "Loss of anti-torque thrust at 150 m AGL — use airspeed weathervaning and execute a run-on landing.",
	},
	"drill_vrs": {
		title = "Drill: VRS Recovery",
		category = "EMERGENCY",
		brief = "High-sink settling with power at 220 m AGL — fly forward out of downwash before adding collective.",
	},
}

func _ready() -> void:
	root = Control.new(); root.set_anchors_preset(Control.PRESET_FULL_RECT); root.mouse_filter = Control.MOUSE_FILTER_IGNORE; add_child(root)
	font_mono = SystemFont.new(); font_mono.font_names = PackedStringArray(["Consolas", "Cascadia Mono", "Menlo", "DejaVu Sans Mono", "monospace"])
	var th := Theme.new(); th.default_font_size = 13; root.theme = th

func _mission_meta(id: String) -> Dictionary:
	var txt := Catalog.text()
	var missions: Dictionary = txt.get("missions", {})
	var key := "free" if id == "" else id
	if missions.has(key) and missions[key] is Dictionary:
		var m: Dictionary = missions[key]
		var fb: Dictionary = MISSION_FALLBACK.get(id, MISSION_FALLBACK[""])
		return {
			title = str(m.get("title", fb.title)),
			category = str(m.get("category", fb.category)),
			brief = str(m.get("brief", fb.brief)),
		}
	return MISSION_FALLBACK.get(id, MISSION_FALLBACK[""])

func _get_pending_mission_id() -> String:
	if main != null and "pending_mission_id" in main:
		return str(main.get("pending_mission_id"))
	return ""

func _set_pending_mission_id(id: String) -> void:
	if main != null and "pending_mission_id" in main:
		main.set("pending_mission_id", id)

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
	_style_button(b, accent)
	parent.add_child(b)
	return b

func _style_button(b: Button, accent: bool, active_col: Color = AMBER) -> void:
	var sb := sbox(0.92, 3, active_col if accent else BORDER_SUB)
	sb.bg_color = Color(active_col.r * 0.22, active_col.g * 0.20, active_col.b * 0.12, 0.95) if accent else Color(0.09, 0.115, 0.145, 0.92)
	sb.content_margin_top = 6; sb.content_margin_bottom = 6
	var sh := sb.duplicate() as StyleBoxFlat
	sh.border_color = active_col; sh.bg_color = sb.bg_color.lightened(0.08)
	b.add_theme_stylebox_override("normal", sb)
	b.add_theme_stylebox_override("hover", sh)
	b.add_theme_stylebox_override("pressed", sh)
	b.add_theme_color_override("font_color", active_col if accent else TEXT_HI)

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

	# Right-bottom technical specification & flight setup card (expanded upward for Mission / Drill selector)
	var right := box(start_box, 0.90)
	right.anchor_left = 1.0; right.anchor_right = 1.0; right.anchor_top = 1.0; right.anchor_bottom = 1.0
	right.offset_left = -410; right.offset_right = -16; right.offset_top = -510; right.offset_bottom = -16
	var rv := VBoxContainer.new(); rv.add_theme_constant_override("separation", 7); right.add_child(rv)
	_spec_title = Label.new(); _spec_title.add_theme_font_size_override("font_size", 20); _spec_title.add_theme_color_override("font_color", TEXT_HI); rv.add_child(_spec_title)
	_spec_role = Label.new(); _spec_role.add_theme_font_size_override("font_size", 11); _spec_role.add_theme_color_override("font_color", AMBER); rv.add_child(_spec_role)
	_spec_body = rtl(rv, ""); _spec_body.add_theme_font_override("normal_font", font_mono); _spec_body.add_theme_font_size_override("normal_font_size", 12)

	var sep := HSeparator.new(); rv.add_child(sep)
	var grid := GridContainer.new(); grid.columns = 2; grid.add_theme_constant_override("h_separation", 10); grid.add_theme_constant_override("v_separation", 6); rv.add_child(grid)

	var add_opt := func(lbl: String, items: Array, sel: int, cb: Callable) -> OptionButton:
		var l := Label.new(); l.text = lbl; l.add_theme_color_override("font_color", TEXT_DIM); l.add_theme_font_size_override("font_size", 12); grid.add_child(l)
		var ob := OptionButton.new(); ob.focus_mode = Control.FOCUS_NONE; ob.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		for s in items: ob.add_item(s)
		ob.selected = clampi(sel, 0, items.size() - 1); ob.item_selected.connect(cb); grid.add_child(ob)
		return ob

	var cur_mid := _get_pending_mission_id()
	var m_idx := maxi(0, MISSION_IDS.find(cur_mid))
	if cur_mid != "":
		start_running = true
	var m_titles: Array = []
	for mid in MISSION_IDS:
		m_titles.append(_mission_meta(mid).title)

	start_mission_opt = add_opt.call("Mission / Drill", m_titles, m_idx, func(i: int): _on_start_mission_selected(i))
	start_state_opt = add_opt.call("Start state", ["Ready on Pad (Running)", "Cold & Dark (Checklist)"], 0 if start_running else 1, func(i: int): start_running = (i == 0))
	var tod_vals := [6.5, 13.5, 19.2, 22.5]
	add_opt.call("Time of day", ["Dawn (06:30)", "Afternoon (13:30)", "Golden Hour (19:12)", "Night (22:30)"], 1, func(i): main.TOD.h = tod_vals[i]; main.settings.tod = tod_vals[i]; main._last_tod = -1.0)
	add_opt.call("Graphics", ["Low (Light / Quiet)", "Medium (Balanced)", "High (Detailed)"], main.settings.quality, func(i): main.apply_quality(i))
	var caps := [60, 90, 120, 0]
	add_opt.call("FPS / Thermal Cap", ["60 FPS (Cool & Quiet)", "90 FPS", "120 FPS", "Uncapped"], maxi(0, caps.find(main.settings.fps_cap)), func(i): main.apply_fps_cap(caps[i]))

	start_mission_brief = Label.new()
	start_mission_brief.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	start_mission_brief.custom_minimum_size = Vector2(0, 32)
	start_mission_brief.add_theme_font_size_override("font_size", 11)
	start_mission_brief.add_theme_color_override("font_color", CYAN)
	rv.add_child(start_mission_brief)
	_update_start_mission_brief(MISSION_IDS[m_idx])

	var go := button(rv, "LAUNCH FLIGHT", func():
		var mid: String = MISSION_IDS[start_mission_opt.selected] if start_mission_opt else ""
		_set_pending_mission_id(mid)
		main.settings.lesson = "free" if start_running else "start"
		main.switch_aircraft(preview_air, start_running)
	, true)
	go.custom_minimum_size = Vector2(0, 42)
	go.add_theme_font_size_override("font_size", 15)

	_refresh_preview_card()

func _on_start_mission_selected(idx: int) -> void:
	var mid: String = MISSION_IDS[clampi(idx, 0, MISSION_IDS.size() - 1)]
	_set_pending_mission_id(mid)
	_update_start_mission_brief(mid)
	if mid != "":
		start_running = true
		if start_state_opt:
			start_state_opt.selected = 0

func _update_start_mission_brief(mid: String) -> void:
	if not start_mission_brief:
		return
	var meta := _mission_meta(mid)
	start_mission_brief.text = meta.brief
	start_mission_brief.add_theme_color_override("font_color", TEXT_DIM if mid == "" else CYAN)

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
	_replay_speed_btns.clear()
	_replay_cam_btns.clear()
	_replay_active = false
	_last_mission_state.clear()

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
		"[b]R[/b]               — Release slung cargo (HEMS drop-off)\n" +
		"[b]Z[/b] Reset view · [b]F[/b] Landing light · [b]Shift+F[/b] Dome light\n" +
		"[b]N[/b] +1 hour · [b]H[/b] Toggle drawer · [b]M[/b] Manual\n" +
		"[b]P[/b] Pause · [b]Backspace[/b] Reset · [b]F11[/b] Fullscreen · [b]I[/b] AI Pilot")

	# Minimal top status strip
	var mb := box(root, 0.72); mb.anchor_left = .5; mb.anchor_right = .5; mb.offset_top = 10; mb.grow_horizontal = Control.GROW_DIRECTION_BOTH
	mode_l = rtl(mb, ""); mode_l.autowrap_mode = TextServer.AUTOWRAP_OFF; mode_l.add_theme_font_size_override("normal_font_size", 11)

	# Top-center compact live mission & coaching callout panel below mode_l
	mission_banner = box(root, 0.86)
	mission_banner.anchor_left = 0.5; mission_banner.anchor_right = 0.5
	mission_banner.offset_top = 46; mission_banner.grow_horizontal = Control.GROW_DIRECTION_BOTH
	mission_banner.mouse_filter = Control.MOUSE_FILTER_IGNORE
	mission_banner.visible = false
	mission_banner_l = rtl(mission_banner, "")
	mission_banner_l.custom_minimum_size = Vector2(400, 0)
	mission_banner_l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	mission_banner_l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	mission_banner_l.add_theme_font_size_override("normal_font_size", 12)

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

	# Missions & Drills section
	v.add_child(HSeparator.new())
	var mhdr := Label.new(); mhdr.text = "MISSIONS & DRILLS"
	mhdr.add_theme_font_size_override("font_size", 11); mhdr.add_theme_color_override("font_color", AMBER); v.add_child(mhdr)

	mission_opt = OptionButton.new(); mission_opt.focus_mode = Control.FOCUS_NONE
	for mid in MISSION_IDS:
		mission_opt.add_item(_mission_meta(mid).title)
	mission_opt.selected = maxi(0, MISSION_IDS.find(_get_pending_mission_id()))
	row.call("Mission ", mission_opt)

	var mr := HBoxContainer.new(); mr.add_theme_constant_override("separation", 6); v.add_child(mr)
	mission_start_btn = button(mr, "Start / Restart", _on_start_mission_pressed, true)
	mission_start_btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	mission_abort_btn = button(mr, "Abort", _on_abort_mission_pressed)
	mission_abort_btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	release_cargo_btn = button(v, "Release Cargo", _on_release_cargo_pressed)
	release_cargo_btn.disabled = true

	mission_box = rtl(v, "[color=#8d9aa8]No active mission. Select a mission or drill above.[/color]")
	mission_box.custom_minimum_size.x = 276
	mission_box.add_theme_font_size_override("normal_font_size", 11)

	# Replay & Debrief section
	v.add_child(HSeparator.new())
	var rhdr := Label.new(); rhdr.text = "REPLAY & DEBRIEF"
	rhdr.add_theme_font_size_override("font_size", 11); rhdr.add_theme_color_override("font_color", AMBER); v.add_child(rhdr)
	var rr := HBoxContainer.new(); rr.add_theme_constant_override("separation", 6); v.add_child(rr)
	watch_replay_btn = button(rr, "Watch Last Replay", _on_watch_replay_pressed)
	watch_replay_btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	ribbon_btn = button(rr, "3D Path Ribbon", _on_toggle_ribbon_pressed)
	ribbon_btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL

	v.add_child(HSeparator.new())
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

	# Compact cyclic + collective + pedal + throttle indicator (bottom-right)
	stick = Panel.new(); stick.add_theme_stylebox_override("panel", sbox(0.80, 4)); root.add_child(stick)
	stick.anchor_left = 1; stick.anchor_right = 1; stick.anchor_top = 1; stick.anchor_bottom = 1
	stick.offset_left = -122; stick.offset_right = -12; stick.offset_top = -104; stick.offset_bottom = -12
	var cl1 := ColorRect.new(); cl1.color = Color(0.32, 0.40, 0.48, 0.7); cl1.position = Vector2(52, 8); cl1.size = Vector2(1, 70); stick.add_child(cl1)
	var cl2 := ColorRect.new(); cl2.color = Color(0.32, 0.40, 0.48, 0.7); cl2.position = Vector2(17, 43); cl2.size = Vector2(70, 1); stick.add_child(cl2)
	sdot = Panel.new(); var ds := StyleBoxFlat.new(); ds.bg_color = AMBER; ds.set_corner_radius_all(4); sdot.add_theme_stylebox_override("panel", ds); sdot.size = Vector2(8, 8); stick.add_child(sdot)
	# Collective vertical bar on left edge (CYAN)
	var cbg := ColorRect.new(); cbg.color = Color(0.14, 0.18, 0.22, 0.9); cbg.position = Vector2(6, 8); cbg.size = Vector2(5, 70); stick.add_child(cbg)
	cbar = ColorRect.new(); cbar.color = CYAN; cbar.position = Vector2(6, 78); cbar.size = Vector2(5, 0); stick.add_child(cbar)
	# Throttle vertical bar on right edge (THROTTLE_COL)
	var tbg := ColorRect.new(); tbg.color = Color(0.14, 0.18, 0.22, 0.9); tbg.position = Vector2(96, 8); tbg.size = Vector2(5, 70); stick.add_child(tbg)
	tbar = ColorRect.new(); tbar.color = THROTTLE_COL; tbar.position = Vector2(96, 78); tbar.size = Vector2(5, 0); stick.add_child(tbar)
	# Pedal horizontal bar along bottom edge (GREEN)
	var pbg := ColorRect.new(); pbg.color = Color(0.14, 0.18, 0.22, 0.9); pbg.position = Vector2(17, 82); pbg.size = Vector2(70, 4); stick.add_child(pbg)
	pmark = Panel.new(); var psb := StyleBoxFlat.new(); psb.bg_color = GREEN; pmark.add_theme_stylebox_override("panel", psb); pmark.size = Vector2(6, 6); pmark.position = Vector2(49, 81); stick.add_child(pmark)

	_build_replay_bar()
	_build_debrief_card()

	tip = box(root, 0.92); tip.visible = false; tip.custom_minimum_size.x = 320; tip.mouse_filter = Control.MOUSE_FILTER_IGNORE; tip.z_index = 5
	tip_l = rtl(tip, ""); tip_l.custom_minimum_size.x = 300; tip_l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	xh = Control.new(); xh.visible = false; root.add_child(xh); xh.anchor_left = .5; xh.anchor_right = .5; xh.anchor_top = .5; xh.anchor_bottom = .5
	xh.draw.connect(func(): xh.draw_arc(Vector2.ZERO, 6, 0, TAU, 24, Color.BLACK, 3); xh.draw_arc(Vector2.ZERO, 6, 0, TAU, 24, AMBER, 1.5))
	msg = RichTextLabel.new(); msg.bbcode_enabled = true; msg.fit_content = true
	msg.anchor_left = .5; msg.anchor_right = .5; msg.anchor_top = .38; msg.anchor_bottom = .38; msg.offset_left = -350; msg.offset_right = 350; msg.offset_top = -60
	msg.add_theme_font_size_override("normal_font_size", 24); msg.add_theme_color_override("font_shadow_color", Color.BLACK)
	msg.add_theme_constant_override("shadow_offset_y", 2); msg.visible = false; msg.mouse_filter = Control.MOUSE_FILTER_IGNORE; root.add_child(msg)

func _build_replay_bar() -> void:
	replay_bar = box(root, 0.92)
	replay_bar.anchor_left = 0.5; replay_bar.anchor_right = 0.5
	replay_bar.anchor_top = 1.0; replay_bar.anchor_bottom = 1.0
	replay_bar.offset_top = -94; replay_bar.offset_bottom = -12
	replay_bar.grow_horizontal = Control.GROW_DIRECTION_BOTH
	replay_bar.visible = false
	replay_bar.z_index = 6

	var rv := VBoxContainer.new(); rv.add_theme_constant_override("separation", 6); replay_bar.add_child(rv)

	var top_r := HBoxContainer.new(); top_r.add_theme_constant_override("separation", 8); rv.add_child(top_r)
	replay_play_btn = button(top_r, "Play", func():
		if main and main.has_method("set_replay_playing"):
			main.set_replay_playing(not bool(main.get("replay_playing")))
	, true)
	replay_play_btn.custom_minimum_size.x = 64

	replay_slider = HSlider.new()
	replay_slider.min_value = 0.0; replay_slider.max_value = 1.0; replay_slider.step = 0.033
	replay_slider.custom_minimum_size = Vector2(240, 20)
	replay_slider.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	replay_slider.focus_mode = Control.FOCUS_NONE
	replay_slider.value_changed.connect(func(val: float):
		if _scrub_updating: return
		if main and main.has_method("scrub_replay"):
			main.scrub_replay(val)
	)
	top_r.add_child(replay_slider)

	replay_time_l = Label.new()
	replay_time_l.text = "00:00.0 / 00:00.0"
	replay_time_l.add_theme_font_override("font", font_mono)
	replay_time_l.add_theme_font_size_override("font_size", 12)
	replay_time_l.add_theme_color_override("font_color", TEXT_HI)
	top_r.add_child(replay_time_l)

	var bot_r := HBoxContainer.new(); bot_r.add_theme_constant_override("separation", 5); rv.add_child(bot_r)
	for pair in [[0.25, "0.25x"], [0.5, "0.5x"], [1.0, "1.0x"]]:
		var s_val: float = pair[0]
		var s_lbl: String = pair[1]
		var sb := button(bot_r, s_lbl, func():
			if main and main.has_method("set_replay_speed"):
				main.set_replay_speed(s_val)
		)
		_replay_speed_btns[s_val] = sb

	bot_r.add_child(VSeparator.new())
	var cam_names := ["Cockpit", "Chase", "Tower", "Fly-By"]
	for i in cam_names.size():
		var idx := i
		var cb := button(bot_r, cam_names[i], func():
			if main and main.has_method("set_replay_cam"):
				main.set_replay_cam(idx)
		)
		_replay_cam_btns.append(cb)

	bot_r.add_child(VSeparator.new())
	replay_ribbon_btn = button(bot_r, "3D Path", func():
		if main and main.has_method("toggle_ribbon"):
			main.toggle_ribbon()
	)
	replay_exit_btn = button(bot_r, "Exit Replay", func():
		if main and main.has_method("exit_replay"):
			main.exit_replay()
	, true)

func _build_debrief_card() -> void:
	debrief_card = box(root, 0.95)
	debrief_card.anchor_left = 0.5; debrief_card.anchor_right = 0.5
	debrief_card.anchor_top = 0.5; debrief_card.anchor_bottom = 0.5
	debrief_card.grow_horizontal = Control.GROW_DIRECTION_BOTH
	debrief_card.grow_vertical = Control.GROW_DIRECTION_BOTH
	debrief_card.custom_minimum_size = Vector2(460, 0)
	debrief_card.visible = false
	debrief_card.z_index = 7

	var dv := VBoxContainer.new(); dv.add_theme_constant_override("separation", 8); debrief_card.add_child(dv)
	var hdr := Label.new(); hdr.text = "APPROACH & LANDING DEBRIEF"
	hdr.add_theme_font_size_override("font_size", 15); hdr.add_theme_color_override("font_color", AMBER); dv.add_child(hdr)
	dv.add_child(HSeparator.new())

	debrief_body = rtl(dv, "")
	debrief_body.custom_minimum_size = Vector2(436, 0)
	debrief_body.add_theme_font_override("normal_font", font_mono)
	debrief_body.add_theme_font_size_override("normal_font_size", 12)

	dv.add_child(HSeparator.new())
	var br := HBoxContainer.new(); br.add_theme_constant_override("separation", 6); dv.add_child(br)
	button(br, "Watch Replay", func():
		hide_debrief_card()
		if main and main.has_method("enter_replay"):
			main.enter_replay()
	, true).size_flags_horizontal = Control.SIZE_EXPAND_FILL
	button(br, "Toggle 3D Path", func():
		if main and main.has_method("toggle_ribbon"):
			main.toggle_ribbon()
	).size_flags_horizontal = Control.SIZE_EXPAND_FILL
	button(br, "Restart Mission", func():
		hide_debrief_card()
		if _last_mission_id != "" and main and main.has_method("start_mission"):
			main.start_mission(_last_mission_id)
		elif main and main.has_method("reset"):
			main.reset()
	).size_flags_horizontal = Control.SIZE_EXPAND_FILL
	button(br, "Close", hide_debrief_card).size_flags_horizontal = Control.SIZE_EXPAND_FILL

# ------------------------------------------------------------------ drawer mission/replay actions
func _on_start_mission_pressed() -> void:
	if not mission_opt: return
	var mid: String = MISSION_IDS[clampi(mission_opt.selected, 0, MISSION_IDS.size() - 1)]
	if mid == "":
		if main and main.has_method("abort_mission"):
			main.abort_mission()
		if main and main.has_method("set_lesson"):
			main.set_lesson("free")
	else:
		_last_mission_id = mid
		if main and main.has_method("start_mission"):
			main.start_mission(mid)

func _on_abort_mission_pressed() -> void:
	if main and main.has_method("abort_mission"):
		main.abort_mission()

func _on_release_cargo_pressed() -> void:
	if not main: return
	if main.has_method("release_cargo"):
		main.release_cargo()
		return
	var mm = main.get("mission_mgr")
	if mm != null and mm.has_method("release_cargo"):
		mm.release_cargo(main.get("sim"))

func _on_watch_replay_pressed() -> void:
	if main and main.has_method("enter_replay"):
		main.enter_replay()

func _on_toggle_ribbon_pressed() -> void:
	if main and main.has_method("toggle_ribbon"):
		main.toggle_ribbon()

# ------------------------------------------------------------------ public M2<->M3 contract methods
func sync_mission_ui(mission_id: String) -> void:
	if mission_id != "":
		_last_mission_id = mission_id
	if mission_opt:
		var idx := MISSION_IDS.find(mission_id)
		if idx >= 0 and mission_opt.selected != idx:
			mission_opt.selected = idx

func update_mission_hud(state: Dictionary) -> void:
	_last_mission_state = state.duplicate(true)
	var active := bool(state.get("active", false))
	var mid := str(state.get("id", ""))
	if active and mid != "":
		sync_mission_ui(mid)

	if not active:
		if mission_banner:
			mission_banner.visible = false
		if release_cargo_btn:
			release_cargo_btn.disabled = true
		if mission_box:
			mission_box.text = "[color=#8d9aa8]No active mission. Select a mission or drill above.[/color]"
		return

	var title := str(state.get("title", _mission_meta(mid).title))
	var phase_text := str(state.get("phase_text", ""))
	var coaching := str(state.get("coaching", ""))
	var sev := str(state.get("severity", "AMBER")).to_upper()
	var dist_m := float(state.get("dist_m", 0.0))
	var brg_deg := fposmod(float(state.get("brg_deg", 0.0)), 360.0)
	var leg_idx := int(state.get("leg_idx", 0))
	var leg_count := int(state.get("leg_count", 0))
	var cargo_state := str(state.get("cargo_state", ""))

	var sev_hex := "#e6a93c"
	var sev_col := AMBER
	if sev in ["RED", "DANGER", "CRITICAL", "WARN_RED"]:
		sev_hex = "#ff3b30"; sev_col = RED
	elif sev in ["GREEN", "OK", "GOOD"]:
		sev_hex = "#4cd97b"; sev_col = GREEN
	elif sev == "INFO":
		sev_hex = "#6cc4e8"; sev_col = CYAN

	var dist_str := "%.0f m" % dist_m if dist_m < 1000.0 else "%.2f km" % (dist_m / 1000.0)
	var brg_str := "%03d°" % (roundi(brg_deg) % 360)
	var phase_parts: PackedStringArray = []
	if leg_count > 0:
		phase_parts.append("Leg %d/%d" % [clampi(leg_idx + 1, 1, leg_count), leg_count])
	if phase_text != "":
		phase_parts.append(phase_text)
	if cargo_state != "" and not (cargo_state in phase_text):
		phase_parts.append(cargo_state)
	var phase_line := " · ".join(phase_parts)

	if mission_banner and mission_banner_l:
		var b_sb := sbox(0.88, 4, sev_col)
		mission_banner.add_theme_stylebox_override("panel", b_sb)
		var txt := "[center][color=#6cc4e8][b]%s[/b][/color]" % title
		if phase_line != "":
			txt += "  ·  %s" % phase_line
		txt += "  ·  [color=#edf1f5]DST %s  BRG %s[/color]" % [dist_str, brg_str]
		if coaching != "":
			txt += "\n[color=%s][b]%s[/b][/color]" % [sev_hex, coaching]
		txt += "[/center]"
		mission_banner_l.text = txt
		mission_banner.visible = true

	if mission_box:
		var dtxt := "[color=#6cc4e8][b]%s[/b][/color]\n" % title
		if phase_line != "":
			dtxt += "%s\n" % phase_line
		dtxt += "[color=#8d9aa8]DST[/color] %s   [color=#8d9aa8]BRG[/color] %s" % [dist_str, brg_str]
		if coaching != "":
			dtxt += "\n[color=%s]%s[/color]" % [sev_hex, coaching]
		mission_box.text = dtxt

	if release_cargo_btn:
		release_cargo_btn.disabled = (cargo_state != "CARRYING")

func show_debrief_card(debrief: Dictionary) -> void:
	if not debrief_card or not debrief_body:
		return
	var vs_mps := float(debrief.get("touchdown_vs_mps", 0.0))
	var vs_fpm := roundi(vs_mps * 196.85)
	var pad_off := float(debrief.get("pad_offset_m", 0.0))
	var pad_name := str(debrief.get("pad_name", "Pad"))
	var rpm_min := float(debrief.get("rpm_min_pct", 0.0))
	var rpm_max := float(debrief.get("rpm_max_pct", 0.0))
	var bank_deg := float(debrief.get("bank_deg", 0.0))
	var pitch_deg := float(debrief.get("pitch_deg", 0.0))

	var vs_col := "#4cd97b" if vs_mps <= 1.5 else ("#e6a93c" if vs_mps <= 3.0 else "#ff3b30")
	var txt := (
		"[color=#8d9aa8]TOUCHDOWN VS   [/color][color=%s]%.2f m/s[/color] (%d ft/min)\n" +
		"[color=#8d9aa8]PAD OFFSET     [/color][color=#edf1f5]%.1f m[/color] (%s)\n" +
		"[color=#8d9aa8]ROTOR RPM      [/color][color=#edf1f5]%.1f%% / %.1f%%[/color] (min / max)\n" +
		"[color=#8d9aa8]CONTACT ATT    [/color][color=#edf1f5]%+.1f deg / %+.1f deg[/color] (bank / pitch)"
	) % [vs_col, vs_mps, vs_fpm, pad_off, pad_name, rpm_min, rpm_max, bank_deg, pitch_deg]

	var summary: Variant = debrief.get("mission_summary", {})
	if summary is Dictionary and not (summary as Dictionary).is_empty():
		var ms: Dictionary = summary
		var mid := str(ms.get("mission_id", ms.get("id", "")))
		if mid != "":
			_last_mission_id = mid
		var grade := str(ms.get("grade", "-"))
		var g_col := "#4cd97b" if grade in ["S", "A"] else ("#e6a93c" if grade in ["B", "C"] else "#ff3b30")
		var score := float(ms.get("score", 0.0))
		var m_title := str(ms.get("title", "Mission"))
		txt += "\n\n[color=#e6a93c][b]MISSION / DRILL GRADE[/b][/color]\n"
		txt += "[color=#6cc4e8]%s[/color]  —  Score [b]%.0f[/b]/100  Grade [color=%s][b]%s[/b][/color]" % [m_title, score, g_col, grade]
		var reason := str(ms.get("reason", ms.get("failure_reason", "")))
		if reason != "":
			txt += "\n[color=#8d9aa8]%s[/color]" % reason
		var legs: Variant = ms.get("legs", [])
		if legs is Array and (legs as Array).size() > 0:
			txt += "\n"
			for i in (legs as Array).size():
				var lg: Variant = (legs as Array)[i]
				if lg is Dictionary:
					var d: Dictionary = lg
					var l_name := str(d.get("pad_name", d.get("name", "Leg %d" % (i + 1))))
					var l_off := float(d.get("pad_offset_m", 0.0))
					var l_vs := float(d.get("touchdown_vs_mps", 0.0))
					var l_sc := float(d.get("score", 0.0))
					txt += "\n  [color=#8d9aa8]%d.[/color] %-16s  off %.1fm  vs %.2fm/s  [b]%.0f[/b]" % [i + 1, l_name, l_off, l_vs, l_sc]
		var details: Variant = ms.get("details", "")
		if details is String and details != "":
			txt += "\n%s" % details
		else:
			var extras: PackedStringArray = []
			if ms.has("dropoff_dist_m"): extras.append("Drop-off Offset: %.1f m" % float(ms.dropoff_dist_m))
			if ms.has("placement_vs_mps"): extras.append("Cargo VS: %.2f m/s" % float(ms.placement_vs_mps))
			elif ms.has("cargo_vs_mps"): extras.append("Cargo VS: %.2f m/s" % float(ms.cargo_vs_mps))
			if ms.has("max_swing_deg"): extras.append("Max Swing: %.1f deg" % float(ms.max_swing_deg))
			if ms.has("min_nr_pct"): extras.append("Min Nr: %.1f%%" % float(ms.min_nr_pct))
			if ms.has("altitude_lost_m"): extras.append("Alt Lost: %.1f m" % float(ms.altitude_lost_m))
			elif ms.has("alt_lost_m"): extras.append("Alt Lost: %.1f m" % float(ms.alt_lost_m))
			if ms.has("peak_sink_mps"): extras.append("Peak Sink: %.2f m/s" % float(ms.peak_sink_mps))
			if ms.has("recovery_time_s"): extras.append("Recovery: %.1f s" % float(ms.recovery_time_s))
			elif ms.has("recovery_s"): extras.append("Recovery: %.1f s" % float(ms.recovery_s))
			if ms.has("peak_yaw_deg_s"): extras.append("Peak Yaw: %.1f deg/s" % float(ms.peak_yaw_deg_s))
			if extras.size() > 0:
				txt += "\n  [color=#8d9aa8]%s[/color]" % " · ".join(extras)

	debrief_body.text = txt
	debrief_card.visible = true

func hide_debrief_card() -> void:
	if debrief_card:
		debrief_card.visible = false

func set_replay_mode(active: bool) -> void:
	_replay_active = active
	if replay_bar:
		replay_bar.visible = active
	if active:
		hide_debrief_card()
		if tip: tip.visible = false
		if xh: xh.visible = false

func update_replay_ui(t: float, t_min: float, t_max: float, playing: bool, speed: float, cam_mode: int) -> void:
	if replay_play_btn:
		replay_play_btn.text = "Pause" if playing else "Play"
	if replay_slider:
		_scrub_updating = true
		var hi := maxf(t_min + 0.033, t_max)
		replay_slider.min_value = t_min
		replay_slider.max_value = hi
		replay_slider.value = clampf(t, t_min, hi)
		_scrub_updating = false
	if replay_time_l:
		replay_time_l.text = "%s / %s" % [_fmt_time(t - t_min), _fmt_time(maxf(0.0, t_max - t_min))]
	for s_val in _replay_speed_btns:
		var b: Button = _replay_speed_btns[s_val]
		_style_button(b, absf(float(s_val) - speed) < 0.01, AMBER)
	for i in _replay_cam_btns.size():
		_style_button(_replay_cam_btns[i], i == clampi(cam_mode, 0, _replay_cam_btns.size() - 1), CYAN)
	_sync_stick_indicators()

static func _fmt_time(sec: float) -> String:
	var total_tenths := roundi(maxf(0.0, sec) * 10.0)
	var mins := total_tenths / 600
	var rem_tenths := total_tenths % 600
	return "%02d:%02d.%d" % [mins, rem_tenths / 10, rem_tenths % 10]

# ------------------------------------------------------------------ checklists / mode / HUD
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

func _sync_stick_indicators() -> void:
	if not main or main.get("sim") == null:
		return
	var F: Sim = main.sim
	var C: Dictionary = F.C
	if sdot:
		sdot.position = Vector2(52.0 + float(C.get("cx", 0.0)) * 32.0 - 4.0, 43.0 - float(C.get("cy", 0.0)) * 32.0 - 4.0)
	if cbar:
		var ch := clampf(float(C.get("coll", 0.0)), 0.0, 1.0) * 70.0
		cbar.position.y = 78.0 - ch; cbar.size.y = ch
	if pmark:
		pmark.position.x = 52.0 + float(C.get("ped", 0.0)) * 32.0 - 3.0
	if tbar:
		var thr_val: float
		if not F.MI8 and float(F.S.get("thr", 0.0)) > 0.0:
			thr_val = float(F.S.get("thr", 0.0))
		else:
			thr_val = float(F.S.get("twist", 0.0))
		var th_h := clampf(thr_val, 0.0, 1.0) * 70.0
		tbar.position.y = 78.0 - th_h; tbar.size.y = th_h

func set_mode(al: bool, fl: bool) -> void:
	if not mode_l: return
	if _replay_active or (main != null and bool(main.get("replay_active"))):
		if xh: xh.visible = false
		mode_l.text = "[color=#6cc4e8]REPLAY MODE[/color]  ·  [b]Space[/b] Play/Pause  ·  [b]Left/Right[/b] Scrub  ·  [b]C[/b] Camera  ·  [b]Esc[/b] Exit"
		_sync_stick_indicators()
		return
	xh.visible = al; xh.queue_redraw()
	if al:
		mode_l.text = "[color=#e6a93c]FREE LOOK[/color]  ·  Aim crosshair at switch & click  ·  Right-click reverses"
	elif fl:
		mode_l.text = "[color=#4cd97b]FLIGHT CONTROL ACTIVE[/color]  ·  [b]Alt[/b] Free Look  ·  [b]Esc[/b] Cursor  ·  [b]F1[/b] Controls  ·  [b]H[/b] Drawer"
	else:
		mode_l.text = "Click viewport to capture cyclic  ·  Right-drag to look  ·  [b]F1[/b] Controls  ·  [b]H[/b] Drawer"
	_sync_stick_indicators()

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
	var is_rep := bool(m.get("replay_active"))
	var cam_str: String
	if is_rep:
		cam_str = ["COCKPIT", "CHASE", "TOWER", "FLY-BY"][clampi(int(m.get("replay_cam_mode")), 0, 3)]
	else:
		cam_str = ["COCKPIT", "CHASE", "ORBIT"][clampi(int(m.get("cam_mode")), 0, 2)]

	var s := "%s  |  IAS %3d KT   GS %3d KT   HDG %03d°   AGL %4d FT   VS %+5d FPM\n" % [
		sp.short, roundi(maxf(0, -vb.z * 1.944)), roundi(Vector2(F.v.x, F.v.z).length() * 1.944),
		roundi(fposmod(-rad_to_deg(e.y), 360.0)) % 360, roundi(maxf(0, F.agl) * 3.281), roundi(F.v.y * 196.85)
	]
	if F.IS_TURBINE:
		var ng_str := "%d/%d%%" % [roundi(S.eng[0].ng), roundi(S.eng[1].ng)] if F.N_ENG > 1 else "%d%%" % roundi(S.eng[0].ng)
		s += "NR %3d%%   NG %s   EGT %3dC   COLL %3d%%   PED %+4d%%   CAM %s" % [
			roundi(rr * 100), ng_str, roundi(S.eng[0].egt), roundi(F.C.coll * 100), roundi(F.C.ped * 100),
			cam_str
		]
		if sp.metric:
			s += "   (%d km/h · %.1f m)" % [roundi(maxf(0, -vb.z * 3.6)), maxf(0, F.agl)]
	else:
		s += "NR %3d%%   ENG %3d%%   MAP %.1f\"   COLL %3d%%   PED %+4d%%   CAM %s" % [
			roundi(rr * 100), roundi(F.We / F.Om0 * 100), S.map, roundi(F.C.coll * 100), roundi(F.C.ped * 100),
			cam_str
		]
	var warns := ""
	if F.vrs > .3: warns += "  [VRS]"
	if not F.IS_TURBINE and S.ice > .1: warns += "  [CARB ICE]"
	if S.low: warns += "  [LOW RPM]"
	if bool(m.get("paused")): warns += "  [PAUSED]"
	if is_rep: warns += "  [REPLAY]"
	if warns != "": s += "\n" + warns.strip_edges()
	hud_l.text = s
	if watch_replay_btn:
		var rec = m.get("recorder")
		if rec != null and rec.has_method("size"):
			watch_replay_btn.disabled = rec.size() < 2
	_sync_stick_indicators()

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
	if h == null: return
	var vp: SubViewport = h.pn8_vp if mi8 else h.panel_vp
	var list: Array = h.G8 if mi8 else h.GA
	if vp == null or list == null or list.is_empty(): return
	var PS: float = 1000.0 if mi8 else 1400.0
	var gdict: Dictionary = T.guide8 if mi8 else T.guide
	for g in list:
		if g.get("dup", false): continue
		var gid: String = str(g.id)
		var guide_id: String = "alt" if gid == "galt" else gid
		var at := AtlasTexture.new(); at.atlas = vp.get_texture()
		var c := Vector2(vp.size) / 2 + Vector2(g.x, -g.y) * PS; var r: float = g.r * PS * 1.15
		at.region = Rect2(c - Vector2(r, r), Vector2(2 * r, 2 * r))
		man_t.add_image(at, 110, 110)
		var nm: String = main.CTRL[gid].n if main.CTRL.has(gid) else ("ALTIMETER" if gid == "galt" else gid)
		var desc: String = gdict.get(guide_id, main.CTRL[gid].d if main.CTRL.has(gid) else "")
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
