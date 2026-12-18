class_name SimAudio extends Node
## Real-world sampled helicopter audio engine.
## Each helicopter plays its own unique IRL recorded rotor, engine/turbine, and (where recorded) interior cockpit
## OGG loops from res://sounds/<aircraft_id>/, dynamically pitch- and filter-modulated by live flight physics.
## Compatible with both the 2-aircraft main branch (Sim.MI8) and the 10-aircraft fleet (Sim.AIR / IS_TURBINE / N_ENG).

var sim: Sim
var V := {}          # voice name -> {p: AudioStreamPlayer, bus: int, g: float, r: float, loaded: bool}
var out_bus := -1
var has_interior := false
var click_stream: AudioStream = null
var _bus_names: Array[String] = []

func _sim_air() -> String:
	var v = sim.get("AIR")
	return str(v) if v != null else ("mi8" if sim.MI8 else "r44")

func _sim_is_turbine() -> bool:
	var v = sim.get("IS_TURBINE")
	return bool(v) if v != null else sim.MI8

func _sim_is_soviet() -> bool:
	var v = sim.get("IS_SOVIET")
	return bool(v) if v != null else sim.MI8

func _sim_n_eng() -> int:
	var v = sim.get("N_ENG")
	return int(v) if v != null else (2 if sim.MI8 else 1)

func _sim_p_eng() -> float:
	var v = sim.get("P_ENG")
	return float(v) if v != null else 1450000.0

static func load_ogg(path: String, loop := true) -> AudioStream:
	if FileAccess.file_exists(path):
		var bytes := FileAccess.get_file_as_bytes(path)
		if bytes.size() > 0:
			var ogg := AudioStreamOggVorbis.load_from_buffer(bytes)
			if ogg != null:
				ogg.loop = loop
				return ogg
	if ResourceLoader.exists(path):
		var res := ResourceLoader.load(path)
		if res is AudioStreamOggVorbis:
			var dup := res.duplicate() as AudioStreamOggVorbis
			dup.loop = loop
			return dup
		if res is AudioStream:
			return res
	return null

func _ready() -> void:
	var id := _sim_air()
	var dir := "res://sounds/" + id + "/"
	var shared := "res://sounds/shared/"
	var turb := _sim_is_turbine()
	var n_eng := _sim_n_eng()

	out_bus = _bus("HeliOut", "Master")
	var lp := AudioEffectLowPassFilter.new()
	lp.cutoff_hz = 2400.0
	AudioServer.add_bus_effect(out_bus, lp)
	var cp := AudioEffectCompressor.new()
	cp.threshold = -4.0
	cp.ratio = 3.0
	AudioServer.add_bus_effect(out_bus, cp)
	AudioServer.set_bus_volume_db(out_bus, linear_to_db(0.78))

	# Per-aircraft real-world recorded main rotor + flight loop
	var rot_s := load_ogg(dir + "rotor.ogg", true)
	if rot_s == null:
		push_warning("SimAudio: missing rotor recording at " + dir + "rotor.ogg")
	_voice("rot", rot_s, "low", 14000.0)

	# Optional authentic interior cockpit recording (e.g. R44, Mi-8)
	var int_s := load_ogg(dir + "interior.ogg", true)
	has_interior = int_s != null
	if has_interior:
		_voice("rot_in", int_s, "low", 12000.0)

	# Per-aircraft real-world engine / turbine idle & spool recording
	var eng_s := load_ogg(dir + "engine.ogg", true)
	if eng_s == null:
		push_warning("SimAudio: missing engine recording at " + dir + "engine.ogg")
	if turb:
		for i in n_eng:
			var s_i: AudioStream = eng_s.duplicate() if (eng_s != null and i > 0) else eng_s
			_voice("eng_%d" % i, s_i, "low", 2200.0)
		_voice("apu", load_ogg(shared + "apu.ogg", true), "low", 1100.0)
	else:
		_voice("eng", eng_s, "low", 2200.0)
		_voice("st", load_ogg(shared + "starter.ogg", true), "low", 2800.0)
		_voice("cl", load_ogg(shared + "starter.ogg", true), "low", 900.0)

	# Shared real-world recorded cockpit & flight effects
	_voice("wind", load_ogg(shared + "wind.ogg", true), "low", 500.0)
	_voice("horn", load_ogg(shared + "horn.ogg", true), "low", 1600.0)
	click_stream = load_ogg(shared + "click.ogg", false)

	for k in V:
		AudioServer.set_bus_bypass_effects(V[k].bus, true)

func _exit_tree() -> void:
	for bn in _bus_names:
		var idx := AudioServer.get_bus_index(bn)
		if idx >= 0:
			AudioServer.remove_bus(idx)
	_bus_names.clear()
	var oi := AudioServer.get_bus_index("HeliOut")
	if oi >= 0:
		AudioServer.remove_bus(oi)
	out_bus = -1

func _bus(n: String, send: String) -> int:
	var i := AudioServer.get_bus_index(n)
	if i >= 0:
		AudioServer.remove_bus(i)
	AudioServer.add_bus()
	i = AudioServer.bus_count - 1
	AudioServer.set_bus_name(i, n)
	AudioServer.set_bus_send(i, send)
	if n != "HeliOut":
		_bus_names.append(n)
	return i

func _voice(n: String, s: AudioStream, ft: String, f: float, q := 0.7) -> void:
	var b := _bus("H_" + n, "HeliOut")
	if ft != "":
		var e: AudioEffectFilter = {
			"low": AudioEffectLowPassFilter,
			"high": AudioEffectHighPassFilter,
			"band": AudioEffectBandPassFilter,
		}[ft].new()
		e.cutoff_hz = f
		e.resonance = clampf(q, 0.1, 1.0)
		AudioServer.add_bus_effect(b, e)
	var p := AudioStreamPlayer.new()
	p.stream = s
	p.bus = "H_" + n
	p.volume_db = -80.0
	p.pitch_scale = 1.0
	add_child(p)
	V[n] = {p = p, bus = b, g = 0.0, r = 1.0, loaded = s != null}

func _sv(n: String, gain: float, rate := -1.0, k := 0.20) -> void:
	if not V.has(n):
		return
	var v: Dictionary = V[n]
	if not v.loaded:
		return
	v.g += (gain - v.g) * k
	var p: AudioStreamPlayer = v.p
	var silent: bool = v.g < 1e-4 and gain < 1e-4
	if silent:
		if p.playing:
			p.stop()
			AudioServer.set_bus_bypass_effects(v.bus, true)
		return
	if not p.playing:
		AudioServer.set_bus_bypass_effects(v.bus, false)
		p.play()
	p.volume_db = linear_to_db(maxf(v.g, 1e-5))
	if rate >= 0.0:
		v.r += (rate - v.r) * k
		p.pitch_scale = clampf(v.r, 0.18, 2.2)

func _cut(n: String, f: float) -> void:
	if not V.has(n):
		return
	var e := AudioServer.get_bus_effect(V[n].bus, 0) as AudioEffectFilter
	if e:
		e.cutoff_hz = clampf(f, 80.0, 20000.0)

func click() -> void:
	if click_stream == null:
		return
	var p := AudioStreamPlayer.new()
	p.stream = click_stream
	p.volume_db = linear_to_db(0.45)
	add_child(p)
	p.play()
	p.finished.connect(p.queue_free)

func update(inside: bool, dist: float) -> void:
	var F := sim
	var S := sim.S
	var re := F.We / F.Om0
	var rr := F.Om / F.Om0
	var att := 1.0 if inside else 1.0 / maxf(1.0, dist / 12.0)
	var ias := (F.v - F.wind).length()
	var load := clampf(absf(F.T) / (F.MASS * 9.81), 0.0, 1.6)
	var desc := clampf(-F.v.y / 4.0, 0.0, 1.0) * clampf(ias / 25.0, 0.0, 1.0)
	var turb := _sim_is_turbine()
	var soviet := _sim_is_soviet()
	var n_eng := _sim_n_eng()
	var p_eng := _sim_p_eng()

	# Nominal operating rotor RPM ratio (1.0x playback = authentic real-world pitch at normal flight RPM)
	var nom_r := 0.95 if soviet else (1.02 if not turb else 1.00)
	var r_norm := rr / nom_r
	var rot_pitch := clampf(0.28 + 0.72 * r_norm, 0.22, 1.35)
	var rot_env := U.sstep(0.03, 0.55, rr) * (0.42 + 0.48 * load + 0.28 * desc)

	# Rotor layer (blend real cockpit interior recording when available and seated inside)
	var ext_mix := 0.28 if (inside and has_interior) else (0.72 if inside else 1.0)
	_sv("rot", att * 0.78 * rot_env * ext_mix, rot_pitch, 0.18)
	_cut("rot", 1600.0 + 11000.0 * clampf(r_norm, 0.0, 1.0) + 2500.0 * load + 3000.0 * desc)

	if has_interior:
		var in_gain := (0.78 * rot_env) if inside else 0.0
		_sv("rot_in", in_gain, rot_pitch, 0.18)
		_cut("rot_in", 2200.0 + 6500.0 * clampf(r_norm, 0.0, 1.0) + 1500.0 * load)

	# Engine / turbine layer — warm, quiet ground-idle & cold-start undertone that ducks cleanly under the rotor
	if turb:
		var k_view := 0.50 if inside else att * 0.72
		var rot_duck := 1.0 - 0.65 * U.sstep(0.50, 0.95, rr)
		for i in n_eng:
			var E: Dictionary = S.eng[i]
			var ng: float = clampf(E.ng / 100.0, 0.0, 1.15)
			var pwr: float = clampf(E.p / maxf(p_eng, 1.0), 0.0, 1.2)
			var active: bool = E.ng > 3.0 or E.running or E.start
			var eg := 0.0
			if active:
				eg = (0.16 + 0.18 * pwr) if E.running else (0.14 * U.sstep(0.03, 0.35, ng))
				eg *= k_view * rot_duck * (0.72 if n_eng > 1 else 1.0)
			# Subtle twin-engine detune for authentic acoustic beating between Engine 1 and Engine 2
			var detune := 1.0 + (0.014 if i == 1 else 0.0)
			var epitch := clampf((0.55 + 0.45 * ng) * detune, 0.40, 1.18)
			_sv("eng_%d" % i, eg, epitch, 0.18)
			_cut("eng_%d" % i, 600.0 + 1600.0 * ng)

		# Quiet muffled APU / air-starter spool
		var a: float = clampf(S.apu.n / 100.0, 0.0, 1.0)
		var starting := bool(S.eng[0].start) or (n_eng > 1 and bool(S.eng[1].start))
		var apu_g := (0.10 * U.sstep(0.02, 0.30, a) + (0.06 if starting else 0.0)) * k_view
		_sv("apu", apu_g, clampf(0.55 + 0.45 * a, 0.45, 1.10), 0.18)
		_cut("apu", 550.0 + 750.0 * a + (350.0 if starting else 0.0))
	else:
		# Piston engine (Lycoming O-360 / IO-540): warm ground idle before clutch engagement,
		# ducks smoothly beneath the full-RPM flight recording once the rotor spins up.
		var run: bool = S.get("running", false)
		var frac: float = float(S.get("frac", 0.0))
		var idle_blend := 1.0 - 0.65 * U.sstep(0.50, 0.95, rr)
		var eg := ((0.26 + 0.20 * frac) if run else (0.14 if re > 0.02 else 0.0)) * idle_blend * (0.60 if inside else att * 0.78)
		var epitch := clampf(0.48 + 0.52 * (re / 0.65), 0.38, 1.30)
		_sv("eng", eg, epitch, 0.20)
		_cut("eng", 550.0 + 1600.0 * frac + 800.0 * clampf(re, 0.0, 1.2))
		_sv("st", 0.24 * (0.80 if inside else att) if S.starter else 0.0, clampf(0.85 + 0.55 * re, 0.75, 1.25), 0.5)
		_sv("cl", 0.05 * (0.8 if inside else att * 0.25) if (S.cm and S.elec) else 0.0, 1.35, 0.4)

	# Airspeed wind rush
	var wf := pow(clampf(ias / 60.0, 0.0, 1.0), 2.0)
	_cut("wind", 240.0 + ias * 40.0)
	_sv("wind", wf * (0.28 if inside else 0.18 * att), clampf(0.85 + 0.30 * clampf(ias / 70.0, 0.0, 1.0), 0.8, 1.25), 0.15)

	# Gentle low-rotor-RPM headset warning horn (non-piercing)
	_sv("horn", 0.08 if (S.low and rr > 0.1) else 0.0, 1.0, 0.75)

	# Master cockpit acoustic insulation low-pass filter
	if out_bus >= 0:
		var lp := AudioServer.get_bus_effect(out_bus, 0) as AudioEffectLowPassFilter
		if lp:
			var target_cut := (2800.0 if has_interior else 1950.0) if inside else 15000.0
			lp.cutoff_hz += (target_cut - lp.cutoff_hz) * 0.15
