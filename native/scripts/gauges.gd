class_name Gauges extends Control
## 2D instrument-panel painter (drawn into a SubViewport that textures the 3D panel).
## Enhanced with multi-layered metallic sub-plates, beveled bezels, realistic instrument faces,
## Kollsman windows, pitch ladders, luminous needles with offset cast shadows, and switch escutcheons.

var PS := 1400.0
var font: Font
var heli: Node   # owner model (gives access to sim + data)
var bg := Color("24272b")

func _init() -> void:
	font = ThemeDB.fallback_font

func P2(x: float, y: float) -> Vector2:
	return Vector2(size.x / 2 + x * PS, size.y / 2 - y * PS)

func txt(t: String, p: Vector2, sz: float, col := Color("f2f2f2"), align := HORIZONTAL_ALIGNMENT_CENTER) -> void:
	var w := font.get_string_size(t, HORIZONTAL_ALIGNMENT_LEFT, -1, int(sz)).x
	var x := p.x - (w / 2 if align == HORIZONTAL_ALIGNMENT_CENTER else 0.0)
	draw_string(font, Vector2(x, p.y + sz * .35), t, HORIZONTAL_ALIGNMENT_LEFT, -1, int(sz), col)

func A(g: Dictionary, v: float) -> float:
	var o: Dictionary = g.o
	return o.a0 + (v - o.min) / (o.max - o.min) * (o.a1 - o.a0)

## Draws a rich painted metal panel background with subtle top glare-shield shading,
## beveled perimeter seam, and optional recessed modular sub-plates.
func panel_plate(base_col: Color, subplates: Array = []) -> void:
	draw_rect(Rect2(Vector2.ZERO, size), base_col)
	# Subtle vertical lighting gradient (darker at top under glare shield overhang)
	for i in 12:
		var f := float(i) / 12.0
		var y0 := f * size.y * 0.24
		draw_rect(Rect2(0, y0, size.x, size.y * 0.022), Color(0, 0, 0, (1.0 - f) * 0.28))
	# Crisp brushed perimeter panel bevel
	draw_rect(Rect2(2, 2, size.x - 4, size.y - 4), base_col.lightened(0.22), false, 2.0)
	draw_rect(Rect2(5, 5, size.x - 10, size.y - 10), base_col.darkened(0.35), false, 1.5)
	# Optional modular recessed instrument sub-plates: each entry = [Rect2, optional title]
	for sp in subplates:
		var r: Rect2 = sp[0]
		var title: String = sp[1] if sp.size() > 1 else ""
		draw_rect(r, base_col.darkened(0.14))
		# Engraved bevel seam (dark top-left, bright bottom-right highlight)
		draw_line(r.position, Vector2(r.end.x, r.position.y), base_col.darkened(0.45), 2.0)
		draw_line(r.position, Vector2(r.position.x, r.end.y), base_col.darkened(0.45), 2.0)
		draw_line(Vector2(r.position.x, r.end.y), r.end, base_col.lightened(0.18), 1.5)
		draw_line(Vector2(r.end.x, r.position.y), r.end, base_col.lightened(0.18), 1.5)
		# Tiny Dzus screw heads at sub-plate corners
		for cx in [r.position.x + 8, r.end.x - 8]:
			for cy in [r.position.y + 8, r.end.y - 8]:
				draw_circle(Vector2(cx, cy), 3.2, base_col.darkened(0.45))
				draw_circle(Vector2(cx, cy), 2.2, base_col.lightened(0.28))
		if title != "":
			var tw := font.get_string_size(title, HORIZONTAL_ALIGNMENT_LEFT, -1, 11).x + 14.0
			var tx := r.get_center().x
			draw_rect(Rect2(tx - tw * 0.5, r.position.y - 7, tw, 14), base_col)
			txt(title, Vector2(tx, r.position.y), 11, Color("c8d4de"))

## Draws a high-contrast switch escutcheon box with ON/OFF ticks and crisp legend so every switch stands out!
func switch_legend(x_m: float, y_sw_m: float, label: String, on_txt := "ON", off_txt := "OFF", col := Color("eceff4"), fsz := 12.0, guarded := false) -> void:
	var c := P2(x_m, y_sw_m)
	var bw := 48.0 if guarded else 42.0
	var bh := 56.0
	var box := Rect2(c - Vector2(bw * 0.5, bh * 0.5 + 4.0), Vector2(bw, bh))
	# Recessed dark collar plate + subtle light border
	draw_rect(box, Color(0.05, 0.06, 0.07, 0.45))
	draw_rect(box, Color("d4a020") if guarded else Color(0.55, 0.60, 0.66, 0.42), false, 1.5)
	if guarded:
		# Hazard diagonal corner ticks for guarded switches
		draw_line(box.position, box.position + Vector2(8, 0), Color("e6b822"), 2.5)
		draw_line(box.position, box.position + Vector2(0, 8), Color("e6b822"), 2.5)
		draw_line(Vector2(box.end.x, box.position.y), Vector2(box.end.x - 8, box.position.y), Color("e6b822"), 2.5)
		draw_line(Vector2(box.end.x, box.position.y), Vector2(box.end.x, box.position.y + 8), Color("e6b822"), 2.5)
	# Label above switch
	txt(label, Vector2(c.x, box.position.y - 8.0), fsz, col)
	# Crisp micro ON / OFF engraved markings
	if on_txt != "":
		txt(on_txt, Vector2(c.x, c.y - 21.0), 8.5, Color("a8e6b8"))
	if off_txt != "":
		txt(off_txt, Vector2(c.x, c.y + 22.0), 8.5, Color("98a4b0"))

## dial face: recessed case shadow, machined bezel, arcs, crisp ticks, numbers, titles, glass sheen
func dial(g: Dictionary) -> void:
	var c := P2(g.x, g.y); var Rr: float = g.r * PS
	# Soft outer ambient occlusion drop shadow onto panel face
	draw_circle(c + Vector2(0, Rr * 0.06), Rr * 1.15, Color(0, 0, 0, 0.34))
	# Square-cornered aircraft instrument mounting flange hint
	var fr := Rr * 1.07
	draw_rect(Rect2(c - Vector2(fr, fr), Vector2(fr * 2.0, fr * 2.0)), Color(0.04, 0.045, 0.052, 0.55))
	# Bezel: dark case, bright machined top bevel, inner recess shadow, finely graded face
	draw_circle(c, Rr * 1.09, Color("07080a"))
	draw_arc(c, Rr * 1.045, 0, TAU, 64, Color("3c4148"), Rr * .075, true)
	draw_arc(c, Rr * 1.055, -2.55, -.60, 32, Color("9aa2ac"), Rr * .032, true)
	draw_arc(c, Rr * 1.055, .60, 2.55, 32, Color("14161a"), Rr * .032, true)
	draw_circle(c, Rr * 1.005, Color("010102"))
	draw_circle(c, Rr * .985, Color("0d0f12"))
	# Subtle dome face shading + upper bezel cast shadow inside the dial well
	for i in 5:
		draw_circle(c + Vector2(0, -Rr * .05 * i), Rr * (.96 - i * .15), Color(1, 1, 1, .013))
	draw_arc(c, Rr * .93, -2.8, -0.35, 32, Color(0, 0, 0, 0.42), Rr * .11, true)

	if not g.has("o") or g.o is not Dictionary: return
	var o: Dictionary = g.o
	for ar in o.get("arcs", []):
		var rr: float = ar[3] if ar.size() > 3 else .86
		draw_arc(c, Rr * rr, A(g, ar[0]), A(g, ar[1]), 28, Color(ar[2]), Rr * .10, true)
	var v: float = o.min
	while v <= o.max + 1e-6:
		var q = (v - o.min) / o.maj; var big := absf(q - roundf(q)) < 1e-3; var a := A(g, v)
		var d := Vector2(cos(a), sin(a))
		draw_line(c + d * Rr * .95, c + d * Rr * (.75 if big else .85), Color("f4f6f8"), Rr * (.046 if big else .024), true)
		v += o.mn
	var small: bool = g.r <= .03
	for lv in o.lab:
		var a := A(g, lv); var s: String = o.fmt.call(lv) if o.has("fmt") else _num(lv)
		txt(s, c + Vector2(cos(a), sin(a)) * Rr * .59, Rr * (.24 if small else .175), Color("f2f4f6"))
	txt(o.t, c + Vector2(0, Rr * .30), Rr * (.16 if small else .115), Color("ccd2d8"))
	if o.has("t2"): txt(o.t2, c + Vector2(0, Rr * .45), Rr * (.16 if small else .108), Color("aab2bc"))
	# Kollsman barometric pressure window on Altimeter dials
	var gid: String = str(g.get("id", ""))
	if gid in ["alt", "mAlt", "mAlt2"]:
		var kr := Rect2(c + Vector2(Rr * .28, -Rr * .12), Vector2(Rr * .46, Rr * .24))
		draw_rect(kr, Color("07080a"))
		draw_rect(kr, Color("707882"), false, 1.5)
		txt("1013" if gid.begins_with("m") else "29.92", kr.get_center(), Rr * .125, Color("f0f2e8"))
	# Subtle diagonal anti-reflective glass reflection highlight
	draw_line(c + Vector2(-Rr * .55, -Rr * .42), c + Vector2(-Rr * .18, -Rr * .66), Color(0.85, 0.92, 1.0, 0.08), Rr * .09, true)

func _num(v: float) -> String:
	return str(int(v)) if absf(v - roundf(v)) < 1e-6 else str(v)

func needle(g: Dictionary, a: float, len := .82, w := .05, col := Color("f4f4f4")) -> void:
	var c := P2(g.x, g.y); var Rr: float = g.r * PS
	var pts := PackedVector2Array([
		Vector2(-Rr * .20, -Rr * w * 1.05),
		Vector2(Rr * len * 0.82, -Rr * w * .38),
		Vector2(Rr * len, 0.0),
		Vector2(Rr * len * 0.82, Rr * w * .38),
		Vector2(-Rr * .20, Rr * w * 1.05)
	])
	# Offset cast shadow onto dial face for crisp 3D depth!
	draw_set_transform(c + Vector2(Rr * 0.035, Rr * 0.045), a, Vector2.ONE)
	draw_colored_polygon(pts, Color(0, 0, 0, .52))
	# Main luminous needle
	draw_set_transform(c, a, Vector2.ONE)
	draw_colored_polygon(pts, col)
	# Counterweight base + machined center hub cap with specular dot
	draw_circle(Vector2(-Rr * .16, 0), Rr * .055, col.darkened(0.35))
	draw_circle(Vector2.ZERO, Rr * .10, Color("181a1e"))
	draw_arc(Vector2.ZERO, Rr * .10, 0, TAU, 20, Color("565c66"), Rr * .018, true)
	draw_circle(Vector2(-Rr * .025, -Rr * .025), Rr * .038, Color("8a929e"))
	draw_set_transform(Vector2.ZERO, 0, Vector2.ONE)

## Individual segmented aircraft annunciator lens with recessed dark bezel and realistic bloom when lit
func ann(x: float, y: float, w: float, h: float, t: String, col: Color, on: bool, fsz := 13.0) -> void:
	var r := Rect2(P2(x, y), Vector2(w * PS, h * PS))
	# Bezel surround
	draw_rect(r.grow(2.5), Color("090a0c"))
	draw_rect(r.grow(1.5), Color("3c424a"), false, 1.2)
	if on:
		draw_rect(r.grow(5), Color(col, .32))
		draw_rect(r, col)
		# Subtle inner top glass highlight on lit lens
		draw_rect(Rect2(r.position + Vector2(2, 2), Vector2(r.size.x - 4, r.size.y * 0.28)), Color(1, 1, 1, 0.22))
		txt(t, r.get_center(), fsz, Color("140800"))
	else:
		draw_rect(r, Color("15171a"))
		draw_rect(r.grow(-1.0), Color("24282e"), false, 1.0)
		txt(t, r.get_center(), fsz, Color("545860"))

## pitch / bank attitude ball (western style: horizon rolls)
func attitude_w(g: Dictionary, pit: float, rol: float, el: bool) -> void:
	var c := P2(g.x, g.y); var Rr: float = g.r * PS * .94
	var n := Vector2(-sin(rol), -cos(rol))   # screen "up" after the roll
	var off := pit * Rr * 2.2
	draw_circle(c, Rr, Color("724420"))
	_fill_half(c, Rr, n, off, Color("2972be"))
	var t := Vector2(n.y, -n.x)
	var hc := c - n * off
	draw_line(hc - t * Rr, hc + t * Rr, Color.WHITE, 2.2)
	for pp in [-20, -15, -10, -5, 5, 10, 15, 20]:
		var y = hc + n * (pp * PI / 180 * Rr * 2.2); var hw := Rr * (.15 if pp % 10 else .30)
		if (y - c).length() < Rr * .88:
			draw_line(y - t * hw, y + t * hw, Color.WHITE, 2.0)
	for b in [-60, -30, -20, -10, 0, 10, 20, 30, 60]:
		var a := -PI / 2 + deg_to_rad(b)
		draw_line(c + Vector2(cos(a), sin(a)) * Rr * .84, c + Vector2(cos(a), sin(a)) * Rr * (.93 if b % 30 else .98), Color.WHITE, 2.0)
	# Roll pointer triangle at top
	var pt_top := c + Vector2(0, -Rr * .83)
	draw_colored_polygon(PackedVector2Array([pt_top, pt_top + Vector2(-Rr * .07, Rr * .11), pt_top + Vector2(Rr * .07, Rr * .11)]), Color("ff9b1a"))
	# Miniature aircraft reference symbol with black outline for crisp readability
	var wing := PackedVector2Array([c + Vector2(-Rr * .55, 0), c + Vector2(-Rr * .18, 0), c + Vector2(0, Rr * .10), c + Vector2(Rr * .18, 0), c + Vector2(Rr * .55, 0)])
	draw_polyline(wing, Color.BLACK, 6.0)
	draw_polyline(wing, Color("ff9b1a"), 3.6)
	draw_circle(c, Rr * .045, Color("ff9b1a"))
	if not el:
		draw_rect(Rect2(c + Vector2(-Rr * .5, Rr * .35), Vector2(Rr * .42, Rr * .22)), Color("dd2222"))
		txt("OFF", c + Vector2(-Rr * .29, Rr * .46), Rr * .17)

## fills the part of the disc on the +n side of the line at distance -off along n (sky)
func _fill_half(c: Vector2, Rr: float, n: Vector2, off: float, col: Color) -> void:
	var d := -off
	if d <= -Rr:
		draw_circle(c, Rr, col); return
	if d >= Rr: return
	var t := Vector2(n.y, -n.x); var h := sqrt(Rr * Rr - d * d)
	var a0 := (n * d + t * h).angle(); var a1 := (n * d - t * h).angle()
	var pts := PackedVector2Array()
	var an := n.angle()
	var da := wrapf(a1 - a0, -PI, PI)
	var mid := a0 + da / 2
	if absf(wrapf(mid - an, -PI, PI)) > PI / 2: da = da - signf(da) * TAU
	for i in 33:
		var a := a0 + da * i / 32; pts.append(c + Vector2(cos(a), sin(a)) * Rr)
	draw_colored_polygon(pts, col)

func compass(g: Dictionary, hdg: float, el: bool, fs := .18) -> void:
	var c := P2(g.x, g.y); var Rr: float = g.r * PS * .94
	var rot := -deg_to_rad(hdg if el else 0.0)
	for d in range(0, 360, 5):
		var a := rot + deg_to_rad(d) - PI / 2; var u := Vector2(cos(a), sin(a))
		draw_line(c + u * Rr * .95, c + u * Rr * (.88 if d % 10 else .79), Color("f0f2f4"), 1.2 if d % 10 else 2.2)
		if d % 30 == 0:
			var lab: String = {0: "N", 90: "E", 180: "S", 270: "W"}.get(d, str(d / 10))
			draw_set_transform(c + u * Rr * .63, a + PI / 2, Vector2.ONE)
			txt(lab, Vector2.ZERO, Rr * fs, Color("ffd166") if d == 0 else Color("f0f2f4"))
			draw_set_transform(Vector2.ZERO, 0, Vector2.ONE)
	var o := Color("ff9b1a")
	draw_line(c + Vector2(0, -Rr * .98), c + Vector2(0, -Rr * .75), o, 3.2); draw_line(c + Vector2(0, -Rr * .35), c + Vector2(0, Rr * .35), o, 3.0)
	draw_line(c + Vector2(-Rr * .28, 0), c + Vector2(Rr * .28, 0), o, 3.0); draw_line(c + Vector2(-Rr * .12, Rr * .30), c + Vector2(Rr * .12, Rr * .30), o, 3.0)
	# Top lubber triangle
	var lt := c + Vector2(0, -Rr * .96)
	draw_colored_polygon(PackedVector2Array([lt, lt + Vector2(-Rr * .07, -Rr * .10), lt + Vector2(Rr * .07, -Rr * .10)]), o)

func digital(g: Dictionary, lines: Array, el: bool) -> void:
	var c := P2(g.x, g.y); var Rr: float = g.r * PS
	var dr := Rect2(c - Vector2(Rr * .80, Rr * .60), Vector2(Rr * 1.60, Rr * 1.20))
	draw_rect(dr.grow(2.0), Color("363b42"), false, 1.5)
	draw_rect(dr, Color("07100a"))
	if not el: return
	var fs := Rr * (.26 if g.r > .03 else .30)
	for i in lines.size():
		txt(lines[i], c + Vector2(0, (i - (lines.size() - 1) / 2.0) * Rr * .36), fs, Color("7dff9a"))
