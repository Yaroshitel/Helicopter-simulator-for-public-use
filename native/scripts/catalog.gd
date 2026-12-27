class_name Catalog
## Every switch / control / gauge: name, description (from data/text.json), live value and click action; plus the lessons.

static var TEXT: Dictionary

static func text() -> Dictionary:
	if TEXT.is_empty():
		TEXT = JSON.parse_string(FileAccess.get_file_as_string("res://data/text.json"))
	return TEXT

static func OO(b) -> String: return "ON" if b else "OFF"

static func _tailor_piston_tooltips(out: Dictionary, sim: Sim) -> void:
	if sim.AIR == "r44":
		return
	var nm: String = str(sim.SPEC.name)
	var sh: String = str(sim.SPEC.short)
	for k in out:
		out[k].n = str(out[k].n).replace("R44", sh)
		out[k].d = str(out[k].d).replace("R44", sh)
	if out.has("asi"):
		out.asi.d = "Speed through the air in knots (pitot-static, no power needed). Red line %s (Vne). Unreliable below ~20 kt and when moving sideways or backwards." % str(sim.SPEC.vne_desc)
	if out.has("cyc"):
		out.cyc.n = "CYCLIC (%s T-bar)" % sh
	if out.has("rbrake"):
		out.rbrake.d = "Stops and locks the %s rotor when parked. Must be released before start (R-BRAKE light). Never apply above ~50 %% rotor RPM." % sh
	if out.has("fuelV"):
		out.fuelV.d = "Opens fuel flow from the tanks to the %s engine (%s)." % [nm, str(sim.SPEC.engine_desc)]

static func _tailor_turbine_tooltips(out: Dictionary, sim: Sim) -> void:
	var nm: String = str(sim.SPEC.name)
	var sh: String = str(sim.SPEC.short)
	var is_mi8: bool = sim.AIR == "mi8"
	var is_single: bool = sim.N_ENG == 1
	var is_h135: bool = sim.AIR == "h135"
	var elec_loc := "overhead" if (is_mi8 or is_h135) else ("panel" if is_single else "right console")
	var tgt_nr := 95 if sim.IS_SOVIET else 100
	var hyd_unit := "kgf/cm²" if sim.SPEC.metric else "bar"

	# Add tooltips for GLB turbine gauge IDs so hovering any dial in R66/B407/Mi-24/Mi-35/AH-64/AH-1 shows clear info
	var glb_ga := {
		asi = ["AIRSPEED indicator", "Indicated airspeed (%s max Vne)." % str(sim.SPEC.vne_desc)],
		ai = ["ATTITUDE indicator", "Gyro artificial horizon showing pitch and bank. Requires DC electrical power."],
		alt = ["ALTIMETER", "Barometric altitude above sea level."],
		vsi = ["VERTICAL SPEED indicator", "Climb and descent rate. Avoid steep descents at low airspeed to prevent vortex ring state."],
		dg = ["HEADING / COMPASS indicator", "Magnetic heading indicator. Requires electrical power."],
		tach = ["DUAL TACHOMETER (N2 / Nr)", "Shows power-turbine and main-rotor RPM in %%. Normal governed flight speed is %d %%." % tgt_nr],
		nr = ["ROTOR RPM (Nr %)", "Main rotor speed in %%. Normal flight range centered around %d %%." % tgt_nr],
		trq = ["TORQUE indicator (%)", "Transmission torque load as a percentage of maximum continuous rating."],
		eng = ["GAS GENERATOR RPM (Ng / N1 %)", "Turbine compressor speed in %%. Ground idle ~66 %%, flight 72–100 %%."],
		egt = ["TURBINE GAS TEMP (EGT / MGT / TGT °C)", "Exhaust / inter-turbine gas temperature. Monitor closely during start to avoid hot starts."],
		hyd = ["HYDRAULIC PRESSURE", "Main flight-control hydraulic pressure (%s). Normal operating range 45–65 %s." % [hyd_unit, hyd_unit]],
		fuel = ["FUEL QUANTITY (%)", "Remaining Jet-A turbine fuel percentage."],
		oilp = ["ENGINE OIL PRESSURE", "Turbine lubrication oil pressure."],
	}
	for gid in glb_ga:
		if not out.has(gid):
			out[gid] = {n = glb_ga[gid][0], d = glb_ga[gid][1]}

	if is_mi8:
		return

	if is_single:
		out.batt = {n = "BATTERY (master)", d = "Connects the 28 V battery on the %s to the DC bus. Powers the electric starter, boost pump, annunciators, and instruments until the generator comes online." % nm}
		out.mgenL = {n = "GENERATOR", d = "Engine-driven 28 V DC starter-generator on the %s. Switch ON once the turbine reaches ground idle to power the bus and recharge the battery." % sh}
		out.mhyd = {n = "HYDRAULICS — Flight Control Boost", d = "Powers the hydraulic flight-control servos on the %s. The gearbox-driven pump builds pressure once the rotor spins up — switch ON at idle and wait for pressure > 40 %s." % [nm, hyd_unit]}
		out.mbeacon = {n = "BEACON (anti-collision)", d = "Flashing red anti-collision beacon on the %s tail fin. Switch ON before starting the engine and whenever the rotor is turning." % sh}
		out.msvc = {n = "FUEL BOOST PUMP", d = "Electric boost pump supplying pressurized Jet-A fuel from the tank to the %s turbine (%s). Must be ON before start." % [sh, str(sim.SPEC.engine_desc)]}
		out.mfcL = {n = "FUEL SHUTOFF VALVE (guarded)", d = "Firewall fuel shutoff valve for the %s turbine. Must be OPEN for fuel to reach the engine; close during shutdown or fire." % sh}
		out.mstart = {n = "ENGINE START", d = "Engages the electric starter-generator on the %s to spool the gas generator (Ng) and ignite the turbine to ground idle (~66 %% Ng)." % sh}
		out.mcondL = {n = "CONDITION / FUEL CONTROL LEVER", d = "STOP: cuts off fuel. IDLE: ground idle (~66 %% Ng) for start and warm-up. AUTO / FLIGHT: governs the rotor at %d %% Nr. Click to advance, right-click to retard." % tgt_nr}
	else:
		out.batt = {n = "BATTERIES (%s)" % elec_loc, d = "Connects the 24–28 V batteries on the %s to the DC bus. Powers the APU starter, engine start system, fuel pumps, warning lights, and instruments until the generators come online." % nm}
		out.mgenL = {n = "GENERATOR 1 (%s)" % elec_loc, d = "Engine 1 electrical generator on the %s. Switch ON once engine 1 reaches ground idle." % sh}
		out.mgenR = {n = "GENERATOR 2 (%s)" % elec_loc, d = "Engine 2 electrical generator on the %s. Switch ON once engine 2 reaches ground idle." % sh}
		out.mhyd = {n = "HYDRAULICS — MAIN system", d = "Powers the main hydraulic flight-control boosters on the %s (%s). Gearbox-driven pumps build pressure once the rotor turns; backup hydraulics take over automatically if main pressure drops." % [nm, str(sim.SPEC.mtow_desc)]}
		out.mbeacon = {n = "BEACON (anti-collision)", d = "Flashing red anti-collision beacons on the %s tail fin and belly. Switch ON before starting the APU or engines." % sh}
		out.msvc = {n = "FEED / BOOST FUEL PUMP", d = "Electric boost pump supplying pressurized fuel to the APU and both %s engines (%s). Must be ON before starting." % [sh, str(sim.SPEC.engine_desc)]}
		if not sim.IS_SOVIET:
			out.mfcL = {n = "FUEL SHUTOFF VALVE 1 (guarded)", d = "Engine 1 firewall fuel shutoff valve on the %s. Must be OPEN before starting engine 1." % sh}
			out.mfcR = {n = "FUEL SHUTOFF VALVE 2 (guarded)", d = "Engine 2 firewall fuel shutoff valve on the %s. Must be OPEN before starting engine 2." % sh}
			out.mapuS = {n = "APU START", d = "Starts the %s Auxiliary Power Unit to supply electrical power and bleed air for engine starting. Requires battery and fuel boost pump ON." % sh}
			out.mapuX = {n = "APU STOP", d = "Shuts the %s APU down once both main engines and generators are online." % sh}
		out.mcondL = {n = "ENGINE 1 CONDITION LEVER", d = "STOP: fuel cut-off. IDLE: ground idle (~66 %% Ng) for start. AUTO: governs rotor at %d %% Nr. Click to advance, right-click to retard." % tgt_nr}
		out.mcondR = {n = "ENGINE 2 CONDITION LEVER", d = "Same as engine 1, for engine 2 on the %s. Click to advance, right-click to retard." % sh}

	out.ldg = {n = "LANDING / SEARCH LIGHT", d = "Nose-mounted high-intensity landing and taxi floodlights on the %s for night operations." % sh}
	out.rbrake = {n = "ROTOR BRAKE", d = "Brakes the %s main-rotor drive when parked. Release before engine start; apply after shutdown below ~30 %% Nr." % sh}
	out.mpbrake = {n = "PARKING BRAKE (wheel brakes)", d = "Locks the main landing-gear wheels on the %s (%s). Release before taxi or lift-off." % [sh, str(sim.SPEC.gear_desc)]}
	out.coll = {n = "COLLECTIVE lever", d = "W raise / S lower. Changes pitch of all %d main rotor blades on the %s (%s) together to control climb and descent." % [int(sim.SPEC.blades), sh, str(sim.SPEC.engine_desc)]}
	out.twist = {n = "THROTTLE / GOVERNOR twist grip", d = "T open / G close. Fully closed holds ground idle; fully open gives the %s governor full authority to hold %d %% Nr automatically." % [sh, tgt_nr]}
	out.cyc = {n = "CYCLIC stick", d = "Mouse. Tilts the %s main rotor disc (%s · %s) to control pitch, roll, and airspeed." % [sh, str(sim.SPEC.rotor_desc), str(sim.SPEC.mtow_desc)]}
	if sim.DIR > 0.0:
		out.ped = {n = "ANTI-TORQUE PEDALS", d = "A left / D right, X centre. The %s main rotor turns COUNTER-CLOCKWISE (seen from above), so torque yaws the nose RIGHT — hold LEFT pedal (A) in a hover." % sh}
	else:
		out.ped = {n = "ANTI-TORQUE PEDALS", d = "A left / D right, X centre. The %s main rotor turns CLOCKWISE (seen from above), so torque yaws the nose LEFT — hold RIGHT pedal (D) in a hover." % sh}

	if sim.AIR == "mi24":
		_tailor_mi24_tooltips(out, sim)
	elif sim.AIR == "mi35":
		_tailor_mi35_tooltips(out, sim)
	elif sim.AIR == "r66":
		out.mMfdL = {
			n = "GARMIN G500H TXi MFD",
			d = "Left dual-pane Garmin G500H TXi primary/multi-function glass display on the R66 Turbine. Click (or right-click) to cycle pages: PFD / AI, HSI / NAV, RR300 ENG / SYS, TRAFFIC / MAP."
		}
	elif sim.AIR == "bell407":
		out.mMfdL = {
			n = "G1000H NXi — LEFT GDU (PFD)",
			d = "Left 10.4-inch Garmin G1000H NXi GDU 1050H display. Click (or right-click) to cycle pages: PFD / SVT, HSI / NAV, 250-C47E EIS / SYS, MOVING MAP."
		}
		out.mMfdR = {
			n = "G1000H NXi — RIGHT GDU (MFD)",
			d = "Right 10.4-inch Garmin G1000H NXi GDU 1050H display. Click (or right-click) to cycle pages: PFD / SVT, HSI / NAV, 250-C47E EIS / SYS, MOVING MAP."
		}
	elif sim.AIR == "h135":
		out.mMfdL = {
			n = "HELIONIX FND/MFD — LEFT",
			d = "Left Airbus Helionix wide-screen flight/navigation display on the H135. Click (or right-click) to cycle pages: FND / PFD, NAVD / MAP, VEMD / FLI, HEMS / SYS."
		}
		out.mMfdC = {
			n = "HELIONIX FND/MFD — CENTER",
			d = "Center Airbus Helionix flight/vehicle monitoring display on the H135. Click (or right-click) to cycle pages: FND / PFD, NAVD / MAP, VEMD / FLI, HEMS / SYS."
		}
		out.mMfdR = {
			n = "HELIONIX FND/MFD — RIGHT",
			d = "Right Airbus Helionix mission/navigation display on the H135. Click (or right-click) to cycle pages: FND / PFD, NAVD / MAP, VEMD / FLI, HEMS / SYS."
		}
	elif sim.AIR == "ah64":
		out.mMfdL = {
			n = "L-MPD (LEFT MULTI-PURPOSE DISPLAY)",
			d = "Apache left green-phosphor MPD. Click (or right-click) to cycle pages: FLT / IHADSS, TSD / NAV, ENG / T700, FCR / WPN."
		}
		out.mMfdR = {
			n = "R-MPD (RIGHT MULTI-PURPOSE DISPLAY)",
			d = "Apache right green-phosphor MPD. Click (or right-click) to cycle pages: FLT / IHADSS, TSD / NAV, ENG / T700, FCR / WPN."
		}
	elif sim.AIR == "ah1":
		out.mMfdR = {
			n = "NTS / WPN CRT MFD",
			d = "AH-1W SuperCobra lower-right tactical Night Targeting System & weapons CRT display. Click (or right-click) to cycle pages: NTS / FLIR, WPN / STORES, T700 / ENG, HSI / NAV."
		}

static func _tailor_mi24_tooltips(out: Dictionary, sim: Sim) -> void:
	for copilot_id in ["mAsi2", "mAi2", "mAlt2", "mNr2", "mHsi2", "mVsi2"]:
		out.erase(copilot_id)

	# Mi-24V gauges (zero Mi-8/R44 text, 335 km/h Vne, Cyrillic + English)
	out.mAsi = {
		n = "AIRSPEED (УС-450 / US-450)",
		d = "Indicated airspeed in km/h (pitot-static, no power needed). Typical climb 140 km/h, cruise 250–270 km/h. Red line 335 km/h (181 kt) is the Mi-24V never-exceed speed (Vne)."
	}
	out.mAi = {
		n = "ATTITUDE (ПКП-72 / АГБ-3К)",
		d = "Soviet gyro artificial horizon (ПКП-72 / АГБ-3К). The yellow aircraft symbol tilts with your bank while the horizon line shifts vertically with pitch. Needs DC electrical power (shows АГБ flag when unpowered)."
	}
	out.mAlt = {
		n = "BAROMETRIC ALTIMETER (ВД-10)",
		d = "Barometric altitude in metres (long needle = hundreds of metres, short needle = thousands). Baro window calibrated in hPa (1013)."
	}
	out.mNr = {
		n = "ROTOR RPM (ИТЭ-1 / НВ %)",
		d = "Mi-24V 5-blade main rotor speed in %. Normal governed speed is 95 % (green arc 90–98 %, yellow 98–102 %, red >102 %; below 88 % triggers ОПАСН ОБОР warning). Driven by its own tachogenerator so it reads with batteries off."
	}
	out.mFuel = {
		n = "FUEL QUANTITY (ТОПЛИВОМЕР, кг)",
		d = "Total Mi-24V internal fuel remaining in kilograms (0–1,800 kg scale). Low-fuel red arc below 270 kg."
	}
	out.mMgb = {
		n = "MAIN GEARBOX & ROTOR ANTI-ICE (ВР-24 / СЕКЦИИ НВ)",
		d = "Mi-24V VR-24 main gearbox oil pressure (normal 2.5–5 kgf/cm²) and main rotor blade anti-ice section monitor on the right console."
	}
	out.mAnn = {
		n = "WARNING / CAUTION PANEL (ТАБЛО)",
		d = "Top dashboard annunciator strip: ОПАСН ОБОР (low Nr), ТОРМ НВ (rotor brake), АВТОПИЛОТ (SAS), ГИДРО ОСН (main hyd), ШАССИ УБР (gear retracted), АИ-9В (APU), СТОЯН ТОРМ (parking brake), ПОЖАР (fire)."
	}
	out.mGear = {
		n = "LANDING GEAR (ШАССИ)",
		d = "Lower-left gear sub-panel showing Mi-24V retractable tricycle landing gear lever (УБРАНО / ВЫПУЩЕНО) and wheel lock lamps (НОС, ЛЕВ, ПР). Retracts automatically above 6 m AGL.",
		g = func(): return "RETRACTED (УБРАНО)" if sim.agl > 6.0 and not sim.touch else "DOWN & LOCKED (ВЫПУЩЕНО)"
	}

	# Mi-24V wrap-around controls (Left Console, Right Console, Overhead Switch Bank)
	out.mcondL = {
		n = "ENGINE 1 CONDITION LEVER (ЛЕВ)",
		d = "Left console inner ledge. STOP (СТОП): fuel cut-off. IDLE (МАЛ ГАЗ): ground idle (~66 % Ng) for start. AUTO (АВТОМАТ): governs rotor at 95 % Nr. Click to advance, right-click to retard."
	}
	out.mcondR = {
		n = "ENGINE 2 CONDITION LEVER (ПРАВ)",
		d = "Left console inner ledge. STOP (СТОП): fuel cut-off. IDLE (МАЛ ГАЗ): ground idle (~66 % Ng) for start. AUTO (АВТОМАТ): governs rotor at 95 % Nr. Click to advance, right-click to retard."
	}
	out.msvc = {
		n = "SERVICE TANK PUMP (РАСХОДНЫХ)",
		d = "Left console fuel bank. Electric booster pump feeding pressurized fuel from the service tank to the AI-9V APU and both TV3-117V engines. Must be ON before start."
	}
	out.mpL = {
		n = "TANK PUMPS 1 & 2 (НАСОСЫ БАКОВ)",
		d = "Left console fuel bank. Main fuel tank transfer pumps keeping the service tank full. Click to toggle both pumps."
	}
	out.mfcL = {
		n = "FIRE COCK 1 (ПОЖАР КРАН 1, guarded)",
		d = "Left console fuel bank under red safety cover. Firewall fuel shutoff valve for engine 1 (ОТКР = open, ЗАКР = closed). Must be OPEN before starting engine 1."
	}
	out.mfcR = {
		n = "FIRE COCK 2 (ПОЖАР КРАН 2, guarded)",
		d = "Left console fuel bank under red safety cover. Firewall fuel shutoff valve for engine 2 (ОТКР = open, ЗАКР = closed). Must be OPEN before starting engine 2."
	}
	out.mapuS = {
		n = "AI-9V APU START (ТУРБОАГРЕГАТ — ЗАПУСК)",
		d = "Left console start panel. Starts the AI-9V auxiliary power unit on battery power (~20 s) to supply ~2 kgf/cm² compressed air for engine air starters. Requires battery and service pump ON."
	}
	out.mapuX = {
		n = "AI-9V APU STOP (СТОП АИ-9В)",
		d = "Left console start panel. Shuts down the AI-9V APU once both TV3-117V engines and generators are online."
	}
	out.msel = {
		n = "START SELECTOR (ЛЕВ / ПРАВ)",
		d = "Left console start panel. Selects which engine ЗАПУСК cranks: engine 1 (ЛЕВ) or engine 2 (ПРАВ). Start one engine at a time."
	}
	out.mstart = {
		n = "ENGINE START (ЗАПУСК ДВИГАТЕЛЕЙ)",
		d = "Left console start panel. Starts the automatic air-starter and ignition sequence on the selected TV3-117V engine up to ground idle (~66 % Ng). Watch EGT (2УТ-6К): press ПРЕКРАЩ ЗАПУСКА if rising past ~750 °C."
	}
	out.mabort = {
		n = "START ABORT (ПРЕКРАЩ ЗАПУСКА)",
		d = "Left console start panel. Immediately aborts the active engine start sequence (hung or hot start)."
	}
	out.batt = {
		n = "BATTERIES (АККУМ 1/2 — ПОСТОЯННЫЙ ТОК)",
		d = "Right console DC electrical panel. Connects the two 24 V batteries to the DC bus to power the AI-9V APU starter, fuel pumps, warning lamps, and instruments until generators come online."
	}
	out.mgenL = {
		n = "GENERATOR 1 (ГЕНЕР ЛЕВ — ПЕРЕМЕННЫЙ ТОК)",
		d = "Right console AC electrical panel. Engine 1 generator on the Mi-24V. Switch ON once engine 1 reaches ground idle."
	}
	out.mgenR = {
		n = "GENERATOR 2 (ГЕНЕР ПРАВ — ПЕРЕМЕННЫЙ ТОК)",
		d = "Right console AC electrical panel. Engine 2 generator on the Mi-24V. Switch ON once engine 2 reaches ground idle."
	}
	out.nav = {
		n = "NAV LIGHTS (АНО / ОГНИ)",
		d = "Right console РАДИОНАВИГАЦИЯ panel. Wingtip red/green and tail white navigation position lights."
	}
	out.mbeacon = {
		n = "BEACON (МАЯК)",
		d = "Right console РАДИОНАВИГАЦИЯ panel. Flashing red anti-collision beacons on the Mi-24V. Switch ON before starting the APU or engines."
	}
	out.ldg = {
		n = "LANDING LIGHT (ФАРА)",
		d = "Right console РАДИОНАВИГАЦИЯ panel. High-intensity nose landing and taxi floodlights."
	}
	out.dome = {
		n = "RED NIGHT LIGHTING (КРАСНЫЙ ПОДСВЕТ)",
		d = "Right console КРАСНЫЙ ПОДСВЕТ panel (also Shift+F). Activates red Soviet cockpit floodlamps (АРУФОШ) and crimson instrument/label backlighting for night operations."
	}
	out.mpbrake = {
		n = "PARKING BRAKE (СТОЯН ТОРМОЗ)",
		d = "Right console front-inner lip. Locks the Mi-24V tricycle landing-gear wheels when parked. Release before taxi or lift-off."
	}
	out.mhyd = {
		n = "HYDRAULICS — MAIN (ВЕРХНИЙ ПУЛЬТ — ГИДРО ОСН)",
		d = "Overhead switch bank. Powers the Mi-24V main hydraulic flight-control servos (45–65 kgf/cm²). Gearbox-driven pumps build pressure once the rotor turns; backup hydraulics take over automatically if main pressure drops."
	}
	out.rbrake = {
		n = "ROTOR BRAKE (ТОРМОЗ НВ — ВЕРХНИЙ ПУЛЬТ)",
		d = "Overhead switch bank right rail. Brakes and locks the Mi-24V 5-blade main rotor when parked. Release (РАСТОРМ) before start; apply (ТОРМОЗ) after shutdown below ~30 % Nr."
	}

static func _tailor_mi35_tooltips(out: Dictionary, sim: Sim) -> void:
	_tailor_mi24_tooltips(out, sim)
	out.erase("mGear_sw")
	out.erase("mpR")
	out.mGear = {
		n = "LANDING GEAR (ШАССИ)",
		d = "Lower-left gear sub-panel showing Mi-35M retractable tricycle landing gear lever (УБРАНО / ВЫПУЩЕНО) and wheel lock lamps (НОС, ЛЕВ, ПР). Click to retract/extend; automatically retracts above 6 m AGL unless overridden."
	}
	out.mMfdL = {
		n = "MFI-10-6M MFD — LEFT (МФИ-Л)",
		d = "Left 10-inch NVG-compatible glass Multi-Function Display. Click (or right-click) to cycle pages: PFD/ADI (КПП), HSI/NAV (НПП), VK-2500 Engine/Systems (ДВИГ), OPS-24N EO/FLIR & Weapons (ВООР)."
	}
	out.mMfdR = {
		n = "MFI-10-6M MFD — RIGHT (МФИ-П)",
		d = "Right 10-inch NVG-compatible glass Multi-Function Display. Click (or right-click) to cycle pages: PFD/ADI (КПП), HSI/NAV (НПП), VK-2500 Engine/Systems (ДВИГ), OPS-24N EO/FLIR & Weapons (ВООР)."
	}
	out.cyc = {
		n = "CYCLIC STICK (РУЧКА УПРАВЛЕНИЯ)",
		d = "Mi-35M Hind-E center cyclic stick with trim hat and weapons release. Controls main-rotor swashplate pitch & roll. Do not exceed Vne 167 kt (310 km/h)."
	}
	out.coll = {
		n = "COLLECTIVE & TWIST GRIP (ШАГ-ГАЗ)",
		d = "Left-hand collective lever with VK-2500 throttle twist grip. Raise collective (W) after both engines are at AUTO/FLIGHT and 95 % Nr."
	}
	out.mstart = {
		n = "ENGINE START (ЗАПУСК ДВИГАТЕЛЕЙ)",
		d = "Left console start panel. Starts the automatic air-starter and ignition sequence on the selected Klimov VK-2500 (2,400 shp) engine up to ground idle (~66 % Ng)."
	}
	out.mgenL = {
		n = "GENERATOR 1 (ГЕНЕР ЛЕВ — ПЕРЕМЕННЫЙ ТОК)",
		d = "Right console AC electrical panel. Engine 1 generator on the Mi-35M. Switch ON once engine 1 reaches ground idle."
	}
	out.mgenR = {
		n = "GENERATOR 2 (ГЕНЕР ПРАВ — ПЕРЕМЕННЫЙ ТОК)",
		d = "Right console AC electrical panel. Engine 2 generator on the Mi-35M. Switch ON once engine 2 reaches ground idle."
	}
	out.mbeacon = {
		n = "BEACON (МАЯК)",
		d = "Right console РАДИОНАВИГАЦИЯ panel. Flashing red anti-collision beacons on the Mi-35M. Switch ON before starting the APU or engines."
	}
	out.dome = {
		n = "NVG COCKPIT LIGHTING (ПОДСВЕТ НВГ)",
		d = "Right console NVG lighting switch (also Shift+F). Activates emerald-green NVG-compatible cockpit floodlamps and backlit displays for night operations."
	}
	out.mpbrake = {
		n = "PARKING BRAKE (СТОЯН ТОРМОЗ)",
		d = "Right console front-inner lip. Locks the Mi-35M retractable tricycle landing-gear wheels when parked. Release before taxi or lift-off."
	}
	out.mhyd = {
		n = "HYDRAULICS — MAIN (ВЕРХНИЙ ПУЛЬТ — ГИДРО ОСН)",
		d = "Overhead switch bank. Powers the Mi-35M main hydraulic flight-control servos (45–65 kgf/cm²). Backup hydraulics take over automatically if main pressure drops."
	}
	out.rbrake = {
		n = "ROTOR BRAKE (ТОРМОЗ НВ — ВЕРХНИЙ ПУЛЬТ)",
		d = "Overhead switch bank right rail. Brakes and locks the Mi-35M 5-blade composite main rotor when parked. Release before start; apply below ~30 % Nr."
	}

static func build(sim: Sim) -> Dictionary:
	var T := text(); var S := sim.S; var C := sim.C
	var out := {}
	if not sim.MI8:
		var src: Dictionary = T.ctrl
		for id in src: out[id] = {n = src[id].n, d = src[id].d}
		for id in T.ga: if not out.has(id): out[id] = {n = T.ga[id].n, d = T.ga[id].d}
		if T.ga.has("alt"): out["galt"] = {n = T.ga.alt.n, d = T.ga.alt.d}
		out["dome"] = {n = "Cockpit Dome Light", d = "Interior cockpit flood/dome light for illuminating instruments, consoles, and switches at night."}
		_tailor_piston_tooltips(out, sim)
		var tg := func(k: String): return func(_b := false): S[k] = not S[k]
		for k in ["batt", "alt", "avion", "gov", "strobe", "nav", "ldg", "dome", "clutch", "mix", "fuelV", "rbrake"]: out[k].a = tg.call(k)
		out.carb.a = func(_b := false): S.carb = fmod(S.carb + .5, 1.5)
		var g := {batt = func(): return OO(sim.S.batt), alt = func(): return OO(sim.S.alt), avion = func(): return OO(sim.S.avion), gov = func(): return OO(sim.S.gov),
			strobe = func(): return OO(sim.S.strobe), nav = func(): return OO(sim.S.nav), ldg = func(): return OO(sim.S.ldg), dome = func(): return OO(sim.S.dome),
			clutch = func(): return "ENGAGE" if sim.S.clutch else "DISENGAGE", key = func(): return ["OFF", "R", "L", "BOTH", "START"][sim.S.key],
			mix = func(): return "RICH" if sim.S.mix else "CUT-OFF", carb = func(): return ["COLD", "HALF", "FULL HOT"][int(sim.S.carb * 2)],
			fuelV = func(): return OO(sim.S.fuelV), rbrake = func(): return "APPLIED" if sim.S.rbrake else "RELEASED",
			coll = func(): return "%d %%" % roundi(sim.C.coll * 100),
			twist = func(): return "grip %d %% open (with correlator/governor %d %%) → ENGINE RPM %d %%" % [roundi(sim.S.twist * 100), roundi(sim.S.thr * 100), roundi(sim.We / sim.Om0 * 100)],
			cyc = func(): return "fwd %d %%, right %d %%" % [roundi(sim.C.cy * 100), roundi(sim.C.cx * 100)], ped = func(): return "%d %% (− = left)" % roundi(sim.C.ped * 100),
			ann = func(): return "powered" if sim.S.elec else "no power"}
		for k in g: out[k].g = g[k]
		if bool(sim.SPEC.get("retract_gear", false)) and out.has("mGear"):
			out.mGear.a = func(_b := false):
				S["gear_manual"] = true
				S["gear"] = not bool(S.get("gear", false))
			out.mGear.g = func():
				var gp := float(sim.S.get("gear_pos", 1.0 if bool(sim.S.get("gear", false)) else 0.0))
				if gp > 0.90: return "RETRACTED (УБРАНО)"
				if gp < 0.10: return "DOWN & LOCKED (ВЫПУЩЕНО)"
				return "IN TRANSIT (%d%%)" % roundi(gp * 100.0)
		var mfd_pages_by_air := {
			"mi35": ["PFD / ADI", "HSI / NAV", "VK-2500 / SYS", "OPS-24N / WPN"],
			"r66": ["PFD / AI", "HSI / NAV", "RR300 ENG / SYS", "TRAFFIC / MAP"],
			"bell407": ["PFD / SVT", "HSI / NAV", "250-C47E EIS", "MOVING MAP"],
			"h135": ["FND / PFD", "NAVD / MAP", "VEMD / FLI", "HEMS / SYS"],
			"ah64": ["FLT / IHADSS", "TSD / NAV", "ENG / T700", "FCR / WPN"],
			"ah1": ["NTS / FLIR", "WPN / STORES", "T700 / ENG", "HSI / NAV"],
		}
		if mfd_pages_by_air.has(sim.AIR):
			var page_names: Array = mfd_pages_by_air[sim.AIR]
			var n_pages := page_names.size()
			if out.has("mMfdL"):
				if not S.has("mfd_l_page"): S["mfd_l_page"] = 0
				out.mMfdL.a = func(b := false): S["mfd_l_page"] = posmod(int(S.get("mfd_l_page", 0)) + (-1 if b else 1), n_pages)
				out.mMfdL.g = func(): return page_names[posmod(int(sim.S.get("mfd_l_page", 0)), n_pages)]
			if out.has("mMfdC"):
				if not S.has("mfd_c_page"): S["mfd_c_page"] = 1
				out.mMfdC.a = func(b := false): S["mfd_c_page"] = posmod(int(S.get("mfd_c_page", 1)) + (-1 if b else 1), n_pages)
				out.mMfdC.g = func(): return page_names[posmod(int(sim.S.get("mfd_c_page", 1)), n_pages)]
			if out.has("mMfdR"):
				var r_def := 0 if sim.AIR == "ah1" else (1 if sim.AIR in ["bell407", "ah64"] else 2)
				if not S.has("mfd_r_page"): S["mfd_r_page"] = r_def
				out.mMfdR.a = func(b := false): S["mfd_r_page"] = posmod(int(S.get("mfd_r_page", r_def)) + (-1 if b else 1), n_pages)
				out.mMfdR.g = func(): return page_names[posmod(int(sim.S.get("mfd_r_page", r_def)), n_pages)]
	else:
		var src: Dictionary = T.ctrl8
		for id in src: out[id] = {n = src[id].n, d = src[id].d}
		if sim.IS_SOVIET:
			for id in T.g8names:
				var base: String = id.trim_suffix("2")
				if not out.has(id): out[id] = {n = T.g8names[id], d = T.guide8.get(base, "")}
		out["dome"] = {n = "Cockpit Dome Light", d = "Interior cockpit flood/dome light for illuminating instruments, consoles, and switches at night."}
		_tailor_turbine_tooltips(out, sim)
		var tg := func(k: String): return func(_b := false): S[k] = not S[k]
		for k in ["batt", "nav", "ldg", "dome", "rbrake"]: out[k].a = tg.call(k)
		out.mgenL.a = tg.call("genL"); out.mgenR.a = tg.call("genR"); out.mhyd.a = tg.call("hyd"); out.mbeacon.a = tg.call("beacon"); out.msvc.a = tg.call("svc"); out.mpbrake.a = tg.call("pbrake")
		out.mpL.a = func(_b := false): var v: bool = not (S.pL and S.pR); S.pL = v; S.pR = v
		out.mfcL.a = func(_b := false): S.fcock[0] = not S.fcock[0]
		out.mfcR.a = func(_b := false): S.fcock[1] = not S.fcock[1]
		out.mapuS.a = func(_b := false): if S.batt: S.apuReq = true
		out.mapuX.a = func(_b := false): S.apu.on = false; S.apu.start = false
		out.msel.a = func(_b := false): S.sel = S.sel ^ 1
		out.mstart.a = func(_b := false):
			var E: Dictionary = S.eng[S.sel]
			if S.elec and not E.running: E.start = true; E.st = 0.0
		out.mabort.a = func(_b := false): for E in S.eng: E.start = false
		out.mcondL.a = func(b := false): S.cond[0] = clampi(S.cond[0] + (-1 if b else 1), 0, 2)
		out.mcondR.a = func(b := false): S.cond[1] = clampi(S.cond[1] + (-1 if b else 1), 0, 2)
		var cn := ["STOP", "IDLE", "AUTO"]
		var hyd_u := "kgf/cm²" if sim.SPEC.metric else "bar"
		var g := {batt = func(): return OO(sim.S.batt), mgenL = func(): return OO(sim.S.genL), mgenR = func(): return OO(sim.S.genR),
			mhyd = func(): return "%s · main %d / backup %d %s" % [OO(sim.S.hyd), int(sim.S.hydP), int(sim.S.hydB), hyd_u], nav = func(): return OO(sim.S.nav),
			mbeacon = func(): return OO(sim.S.beacon), ldg = func(): return OO(sim.S.ldg), dome = func(): return OO(sim.S.dome), msvc = func(): return OO(sim.S.svc), mpL = func(): return OO(sim.S.pL and sim.S.pR),
			mfcL = func(): return "OPEN" if sim.S.fcock[0] else "CLOSED", mfcR = func(): return "OPEN" if sim.S.fcock[1] else "CLOSED",
			mapuS = func(): return "APU running" if sim.S.apu.on else ("starting… %d %%" % int(sim.S.apu.n) if sim.S.apu.start else "off"),
			mapuX = func(): return "running" if sim.S.apu.on else "off", msel = func(): return "engine %d" % (sim.S.sel + 1),
			mstart = func(): return "starting engine %d" % (sim.S.sel + 1) if sim.S.eng[sim.S.sel].start else "ready", mabort = func(): return "",
			mcondL = func(): return cn[sim.S.cond[0]], mcondR = func(): return cn[sim.S.cond[1]], rbrake = func(): return "APPLIED" if sim.S.rbrake else "RELEASED",
			mpbrake = func(): return "ON" if sim.S.pbrake else "OFF", coll = func(): return "%d %% · blade pitch %.1f°" % [roundi(sim.C.coll * 100), sim.th * 57.3],
			twist = func(): return "%d %% open" % roundi(sim.S.twist * 100), cyc = func(): return "fwd %d %%, right %d %%" % [roundi(sim.C.cy * 100), roundi(sim.C.cx * 100)],
			ped = func(): return "%d %% (+ = right)" % roundi(sim.C.ped * 100), mAnn = func(): return "powered" if sim.S.elec else "no power"}
		for k in g: out[k].g = g[k]
		if bool(sim.SPEC.get("retract_gear", false)) and out.has("mGear"):
			out.mGear.a = func(_b := false):
				S["gear_manual"] = true
				S["gear"] = not bool(S.get("gear", false))
			out.mGear.g = func():
				var gp := float(sim.S.get("gear_pos", 1.0 if bool(sim.S.get("gear", false)) else 0.0))
				if gp > 0.90: return "RETRACTED (УБРАНО)"
				if gp < 0.10: return "DOWN & LOCKED (ВЫПУЩЕНО)"
				return "IN TRANSIT (%d%%)" % roundi(gp * 100.0)
		var mfd_pages_by_air := {
			"mi35": ["PFD / ADI", "HSI / NAV", "VK-2500 / SYS", "OPS-24N / WPN"],
			"r66": ["PFD / AI", "HSI / NAV", "RR300 ENG / SYS", "TRAFFIC / MAP"],
			"bell407": ["PFD / SVT", "HSI / NAV", "250-C47E EIS", "MOVING MAP"],
			"h135": ["FND / PFD", "NAVD / MAP", "VEMD / FLI", "HEMS / SYS"],
			"ah64": ["FLT / IHADSS", "TSD / NAV", "ENG / T700", "FCR / WPN"],
			"ah1": ["NTS / FLIR", "WPN / STORES", "T700 / ENG", "HSI / NAV"],
		}
		if mfd_pages_by_air.has(sim.AIR):
			var page_names: Array = mfd_pages_by_air[sim.AIR]
			var n_pages := page_names.size()
			if out.has("mMfdL"):
				if not S.has("mfd_l_page"): S["mfd_l_page"] = 0
				out.mMfdL.a = func(b := false): S["mfd_l_page"] = posmod(int(S.get("mfd_l_page", 0)) + (-1 if b else 1), n_pages)
				out.mMfdL.g = func(): return page_names[posmod(int(sim.S.get("mfd_l_page", 0)), n_pages)]
			if out.has("mMfdC"):
				if not S.has("mfd_c_page"): S["mfd_c_page"] = 1
				out.mMfdC.a = func(b := false): S["mfd_c_page"] = posmod(int(S.get("mfd_c_page", 1)) + (-1 if b else 1), n_pages)
				out.mMfdC.g = func(): return page_names[posmod(int(sim.S.get("mfd_c_page", 1)), n_pages)]
			if out.has("mMfdR"):
				var r_def := 0 if sim.AIR == "ah1" else (1 if sim.AIR in ["bell407", "ah64"] else 2)
				if not S.has("mfd_r_page"): S["mfd_r_page"] = r_def
				out.mMfdR.a = func(b := false): S["mfd_r_page"] = posmod(int(S.get("mfd_r_page", r_def)) + (-1 if b else 1), n_pages)
				out.mMfdR.g = func(): return page_names[posmod(int(sim.S.get("mfd_r_page", r_def)), n_pages)]
		if not sim.IS_TWIN:
			for k in ["mgenR", "mpL", "mfcR", "mapuS", "mapuX", "msel", "mabort", "mcondR"]:
				out.erase(k)
		var has_wheels := false
		for cp in sim.CPTS:
			if str(cp.t) == "w":
				has_wheels = true
				break
		if not has_wheels:
			out.erase("mpbrake")
	return out

static func lessons(sim: Sim, ht: Callable) -> Dictionary:
	var S := sim.S; var C := sim.C
	var re := func() -> float: return sim.We / sim.Om0
	if sim.MI8 and sim.N_ENG == 1:
		return {start = [
			["rbrake", "Rotor brake — RELEASE", func(): return not S.rbrake],
			["batt", "Battery — ON", func(): return S.batt],
			["mbeacon", "Beacon — ON", func(): return S.beacon],
			["msvc", "Fuel boost pump — ON", func(): return S.svc],
			["mfcL", "Fuel shutoff valve — OPEN (guarded)", func(): return S.fcock[0]],
			["mcondL", "Condition lever — IDLE", func(): return S.cond[0] >= 1],
			["mstart", "ENGINE START — spool turbine to ground idle (Ng > 64 %)", func(): return S.eng[0].running and S.eng[0].ng > 64],
			["mgenL", "Generator — ON", func(): return S.genL],
			["mhyd", "Hydraulics — ON (wait for pressure > 40)", func(): return S.hyd and S.hydP > 40],
			["mcondL", "Condition lever — FLIGHT / AUTO", func(): return S.cond[0] == 2],
			["twist", "Throttle grip — OPEN (T): rotor accelerates to 100 %", func(): return sim.Om / sim.Om0 > .96],
			["coll", "Collective — raise slowly (W) to a 1–3 m hover", func(): return sim.agl > .6 and sim.agl < 3.5],
			["cyc", "Hold a stable hover for 5 s", func(): return ht.call() > 5]],
			shut = [
			["coll", "Collective — full down", func(): return C.coll < .02],
			["twist", "Throttle grip — IDLE (G)", func(): return S.twist < .05],
			["mcondL", "Condition lever — CUT-OFF (right-click)", func(): return S.cond[0] == 0],
			["rbrake", "Rotor brake — apply below 30 % Nr", func(): return S.rbrake and sim.Om / sim.Om0 < .3],
			["mfcL", "Fuel valve — CLOSE", func(): return not S.fcock[0]],
			["msvc", "Fuel boost pump — OFF", func(): return not S.svc],
			["mgenL", "Generator — OFF", func(): return not S.genL],
			["mhyd", "Hydraulics — OFF", func(): return not S.hyd],
			["mbeacon", "Beacon — OFF", func(): return not S.beacon],
			["batt", "Battery — OFF", func(): return not S.batt]],
			free = [["cyc", "Free flight — " + sim.SPEC.name, func(): return false]]}
	if sim.MI8:
		var is_mi8 := sim.AIR == "mi8"
		var is_hind := sim.AIR in ["mi24", "mi35"]
		var is_h135 := sim.AIR == "h135"
		var elec_loc := "overhead" if (is_mi8 or is_h135) else "right console"
		var sys_loc := "console" if is_mi8 else ("left console" if is_hind else "panel")
		var cond_loc := "overhead" if is_mi8 else ("left console" if is_hind else "panel")
		var pbrk_loc := "console" if is_mi8 else "right console"
		var rbrk_loc := "red lever, overhead" if (is_mi8 or is_hind) else elec_loc
		var hyd_loc := " (overhead)" if is_hind else ""
		var left_tag := " (left console)" if is_hind else ""
		var has_wheels := false
		for cp in sim.CPTS:
			if cp.t == "w":
				has_wheels = true
				break
		var start_steps: Array = [
			["rbrake", "Rotor brake — RELEASE (%s)" % rbrk_loc, func(): return not S.rbrake],
			["batt", "Batteries — ON (%s)" % elec_loc, func(): return S.batt],
			["mbeacon", "Beacon — ON (%s)" % elec_loc, func(): return S.beacon],
			["msvc", "Service tank pump — ON (%s)" % sys_loc, func(): return S.svc],
			["mpL", "Tank pumps — ON (%s)" % sys_loc, func(): return S.pL and S.pR],
			["mfcL", "Fire cocks 1 and 2 — OPEN (guarded%s)" % (", left console" if is_hind else ""), func(): return S.fcock[0] and S.fcock[1]],
			["mapuS", "APU — press START%s; wait for APU ON and air pressure ~2" % left_tag, func(): return S.apu.on and S.apu.air > 1.5],
			["mcondL", "Engine 1 condition lever — IDLE (%s)" % cond_loc, func(): return S.cond[0] >= 1],
			["msel", "Start selector — 1%s" % left_tag, func(): return S.sel == 0],
			["mstart", "ENGINE START — engine 1 to ground idle (Ng ~66 %, EGT below 750 °C)" + left_tag, func(): return S.eng[0].running and S.eng[0].ng > 64],
			["mcondR", "Engine 2 condition lever — IDLE (%s)" % cond_loc, func(): return S.cond[1] >= 1],
			["msel", "Start selector — 2%s" % left_tag, func(): return S.sel == 1],
			["mstart", "ENGINE START — engine 2 to ground idle" + left_tag, func(): return S.eng[1].running and S.eng[1].ng > 64],
			["mgenL", "Generators 1 and 2 — ON (%s)" % elec_loc, func(): return S.genL and S.genR],
			["mapuX", "APU — STOP" + left_tag, func(): return not S.apu.on and not S.apu.start],
			["mhyd", "Hydraulics MAIN — ON%s (pressure 45–65)" % hyd_loc, func(): return S.hyd and S.hydP > 40],
			["mcondL", "Both condition levers — AUTO" + left_tag, func(): return S.cond[0] == 2 and S.cond[1] == 2],
			["twist", ("Correction grip — fully RIGHT (T): rotor rises to 95 %" if sim.IS_SOVIET else "Throttle grip — fully RIGHT (T): rotor rises to 100 %"), func(): return sim.Om / sim.Om0 > (.93 if sim.IS_SOVIET else .96)],
		]
		if has_wheels:
			start_steps.append(["mpbrake", "Parking brake — OFF (%s)" % pbrk_loc, func(): return not S.pbrake])
		start_steps.append(["coll", "Collective — raise slowly (W) to a 1–3 m hover; tap A/D to hold the heading", func(): return sim.agl > .6 and sim.agl < 3.5])
		start_steps.append(["cyc", "Hold a stable hover for 5 s", func(): return ht.call() > 5])

		var shut_steps: Array = [
			["coll", "Collective — full down", func(): return C.coll < .02],
			["twist", "Correction grip — fully LEFT (G)", func(): return S.twist < .05],
			["mcondL", "Condition levers — IDLE (cool down, right-click%s)" % (", left console" if is_hind else ""), func(): return S.cond[0] == 1 and S.cond[1] == 1],
		]
		if has_wheels:
			shut_steps.append(["mpbrake", "Parking brake — ON (%s)" % pbrk_loc, func(): return S.pbrake])
		shut_steps.append_array([
			["mcondL", "Condition levers — STOP (right-click%s)" % (", left console" if is_hind else ""), func(): return S.cond[0] == 0 and S.cond[1] == 0],
			["rbrake", "Rotor brake — apply below 30 % rotor RPM" + (" (overhead)" if is_hind else ""), func(): return S.rbrake and sim.Om / sim.Om0 < .3],
			["mfcL", "Fire cocks — CLOSE" + left_tag, func(): return not S.fcock[0] and not S.fcock[1]],
			["msvc", "Service pump OFF; tank pumps OFF" + left_tag, func(): return not S.svc and not S.pL and not S.pR],
			["mgenL", "Generators — OFF (%s)" % elec_loc if is_hind else "Generators — OFF", func(): return not S.genL and not S.genR],
			["mhyd", "Hydraulics — OFF" + hyd_loc, func(): return not S.hyd],
			["mbeacon", "Beacon — OFF (%s)" % elec_loc if is_hind else "Beacon — OFF", func(): return not S.beacon],
			["batt", "Batteries — OFF (%s)" % elec_loc if is_hind else "Batteries — OFF", func(): return not S.batt],
		])
		var free_txt: String = "Free flight — hover-taxi, take off at 100 km/h, and feel how much slower the 10-tonne Mi-8 answers than the R44" if is_mi8 else ("Free flight — " + str(sim.SPEC.name))
		return {start = start_steps, shut = shut_steps, free = [["cyc", free_txt, func(): return false]]}
	return {start = [
		["rbrake", "Rotor brake — RELEASE", func(): return not S.rbrake], ["fuelV", "Fuel shut-off valve — ON", func(): return S.fuelV], ["batt", "Battery — ON", func(): return S.batt], ["strobe", "Strobe — ON", func(): return S.strobe],
		["clutch", "Clutch switch — confirm DISENGAGED", func(): return not S.clutch], ["mix", "Mixture — RICH (push in)", func(): return S.mix], ["twist", "Throttle grip — crack open ~10 % (T open / G close)", func(): return S.twist > .04 and S.twist < .3],
		["key", "Key — hold START; release to BOTH when engine fires", func(): return S.running and S.key == 3], ["oilp", "Oil pressure — green within 30 s", func(): return S.oilP > 25], ["alt", "Alternator — ON", func(): return S.alt], ["avion", "Avionics — ON", func(): return S.avion],
		["twist", "Throttle — adjust (T / G) until ENGINE RPM (white tach needle) reads 50–60 %", func(): return re.call() > .48 and re.call() < .68], ["clutch", "Clutch — ENGAGE (rotor must turn within 5 s)", func(): return S.clutch and sim.Om > .3], ["ann", "Wait — CLUTCH light OUT (keep engine 50–70 %)", func(): return S.clutchE >= 1],
		["cat", "Carb heat — keep CAT out of the yellow arc", func(): return S.carbT > 5 or S.carbT < -15], ["gov", "Governor — ON", func(): return S.gov], ["twist", "Throttle — open (T) until ENGINE RPM passes ~85 %; governor then holds 101–102 %", func(): return sim.Om / sim.Om0 > .99],
		["coll", "Collective — W: raise slowly to a 3-ft hover (click the view to fly, tap A/D to hold the heading)", func(): return sim.agl > .6 and sim.agl < 2.5], ["cyc", "Hold a stable hover for 5 s", func(): return ht.call() > 5]],
		shut = [["coll", "Collective — full down", func(): return C.coll < .02], ["gov", "Governor — OFF", func(): return not S.gov], ["twist", "Throttle — close (G) until ENGINE RPM is below 70 %", func(): return re.call() < .7], ["clutch", "Clutch — DISENGAGE", func(): return not S.clutch],
		["ann", "Wait — CLUTCH light OUT", func(): return S.clutchE <= 0], ["mix", "Mixture — CUT-OFF (pull)", func(): return not S.mix], ["key", "Key — OFF", func(): return S.key == 0], ["rbrake", "Rotor brake — apply below 50 % rotor RPM", func(): return S.rbrake and sim.Om / sim.Om0 < .5],
		["avion", "Avionics — OFF", func(): return not S.avion], ["alt", "Alternator — OFF", func(): return not S.alt], ["strobe", "Strobe — OFF", func(): return not S.strobe], ["batt", "Battery — OFF", func(): return not S.batt], ["fuelV", "Fuel valve — OFF", func(): return not S.fuelV]],
		free = [["cyc", "Free flight — try: 3-ft hover, hover-taxi to the runway, take-off at 60 kt, autorotation (throttle closed, collective down, right pedal)", func(): return false]]}
