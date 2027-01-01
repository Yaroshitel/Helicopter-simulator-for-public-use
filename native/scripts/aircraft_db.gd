class_name AircraftDB
## Authoritative specifications, physics parameters, cockpit profiles, and model metadata for all 10 helicopters.

const ORDER := ["r22", "r44", "r66", "bell407", "h135", "mi8", "mi24", "mi35", "ah64", "ah1"]

static var _DB: Dictionary = {}

static func all_ids() -> Array:
	return ORDER

static func get_spec(id: String) -> Dictionary:
	if _DB.is_empty():
		_init_db()
	return _DB.get(id, _DB["r44"])

static func _init_db() -> void:
	_DB = {
		"r22": {
			id = "r22", name = "Robinson R22 Beta II", short = "R22",
			category = "CIVIL / LIGHT", role = "Light Piston Trainer",
			engine_desc = "1 × Lycoming O-360-J2A (145 hp)",
			rotor_desc = "2-blade teetering · 7.67 m · CCW",
			tail_desc = "2-blade · 1.07 m",
			mtow_desc = "622 kg (1,370 lb)", vne_desc = "102 kt (189 km/h)", gear_desc = "Fixed Skids",
			system_type = "piston", cockpit_style = "robinson", metric = false,
			model_path = "res://models/r22.glb",
			orb_d = 12.5, chase_d = 13.5, model_y = -0.92,
			cam_seat = Vector3(0.20, 0.40, -0.56), fwd = {y = 0.05, p = -0.10},
			blades = 2, tail_blades = 2, tr_ratio = 6.2, fenestron = false, x_tail = false, retract_gear = false,
			audio = {f_rot = 17.7, hz = 54.0, dk = 32.0, tr_f = 109.0, piston = true, twin = false, cyls = 4},
			phy = {
				Om0 = 55.5, R = 3.835, SIG = 0.031, CD0 = 0.0095, MASS = 610.0,
				Ix = 1150.0, Iy = 1100.0, Iz = 380.0, IR = 220.0,
				HUB = Vector3(0, 1.78, 0), TRP = Vector3(-0.20, 0.45, 4.75), TAIL = Vector3(0, 0.35, 4.4),
				TH0 = 0.012, THR = 0.22, ST = [0.6, 0.8], DIR = 1.0,
				TRK = 900.0, TRB = 0.12, TRG = 0.88, TRC = 28.0, TRA = 0.9, TRP0 = 1500.0,
				FD = [4.0, 4.5, 0.9], FIN = 1.1, STB = 1.0, DMP = [60.0, 120.0, 40.0],
				SAS = {wn = [1.4, 1.7, 0.0], A = [0.18, 0.18, 0.0]},
				KH = 0.0, b1r = 0.0, kc = [5e4, 5e3, 2e4, 2e3],
				y0 = 0.92, agl0 = 0.90, vyLim = -3.4, cyc = [0.18, 0.14], pick = 2.4, lag = 0.06,
				cpts = [[0.92, -0.90, -1.15, ""], [-0.92, -0.90, -1.15, ""], [0.92, -0.90, 0.95, ""], [-0.92, -0.90, 0.95, ""], [0, -0.25, 4.90, "t"]],
				HQ = {rate = [0.74, 0.98, 0.95], tau = [0.45, 0.38, 0.50], lev = 0.36, tilt = 0.048, torq = 0.26},
				qmax = 2600.0, ie = 14.0
			}
		},
		"r44": {
			id = "r44", name = "Robinson R44 Raven II", short = "R44",
			category = "CIVIL / LIGHT", role = "Light 4-Seat Utility",
			engine_desc = "1 × Lycoming IO-540 (245 hp)",
			rotor_desc = "2-blade teetering · 10.06 m · CCW",
			tail_desc = "2-blade · 1.47 m",
			mtow_desc = "1,134 kg (2,500 lb)", vne_desc = "130 kt (240 km/h)", gear_desc = "Fixed Skids",
			system_type = "piston", cockpit_style = "r44_native", metric = false,
			model_path = "res://models/r44.glb",
			orb_d = 15.5, chase_d = 17.0, model_y = -1.15,
			cam_seat = Vector3(0.33, 0.50, -0.55), fwd = {y = 0.10, p = -0.13},
			blades = 2, tail_blades = 2, tr_ratio = 5.95, fenestron = false, x_tail = false, retract_gear = false,
			audio = {f_rot = 13.6, hz = 48.0, dk = 28.0, tr_f = 80.9, piston = true, twin = false, cyls = 6},
			phy = {
				Om0 = 42.7, R = 5.03, SIG = 0.032, CD0 = 0.0095, MASS = 1100.0,
				Ix = 2600.0, Iy = 2500.0, Iz = 750.0, IR = 550.0,
				HUB = Vector3(0, 1.97, 0), TRP = Vector3(-0.26, 0.55, 6.38), TAIL = Vector3(0, 0.45, 6.0),
				TH0 = 0.012, THR = 0.22, ST = [0.6, 0.8], DIR = 1.0,
				TRK = 1500.0, TRB = 0.12, TRG = 0.88, TRC = 45.0, TRA = 1.7, TRP0 = 2500.0,
				FD = [5.5, 6.0, 1.1], FIN = 1.6, STB = 1.5, DMP = [100.0, 200.0, 60.0],
				SAS = {wn = [1.3, 1.6, 0.0], A = [0.2, 0.2, 0.0]},
				KH = 0.0, b1r = 0.0, kc = [8e4, 8e3, 3e4, 3e3],
				y0 = 1.13, agl0 = 1.12, vyLim = -3.6, cyc = [0.17, 0.13], pick = 2.5, lag = 0.07,
				cpts = [[1.1, -1.1, -1.4, ""], [-1.1, -1.1, -1.4, ""], [1.1, -1.1, 1.15, ""], [-1.1, -1.1, 1.15, ""], [0, -0.33, 6.62, "t"]],
				HQ = {rate = [0.62, 0.85, 0.85], tau = [0.55, 0.45, 0.6], lev = 0.38, tilt = 0.045, torq = 0.25},
				qmax = 4500.0, ie = 20.0
			}
		},
		"r66": {
			id = "r66", name = "Robinson R66 Turbine", short = "R66",
			category = "CIVIL / LIGHT", role = "Light 5-Seat Turbine",
			engine_desc = "1 × Rolls-Royce RR300 (300 shp)",
			rotor_desc = "2-blade teetering · 10.06 m · CCW",
			tail_desc = "2-blade · 1.52 m",
			mtow_desc = "1,225 kg (2,700 lb)", vne_desc = "140 kt (259 km/h)", gear_desc = "Fixed Skids",
			system_type = "west_single", cockpit_style = "west_glass", metric = false,
			model_path = "res://models/r66.glb",
			orb_d = 16.0, chase_d = 17.5, model_y = -1.18,
			cam_seat = Vector3(0.26, 0.56, -0.82), fwd = {y = 0.05, p = -0.10},
			blades = 2, tail_blades = 2, tr_ratio = 5.9, fenestron = false, x_tail = false, retract_gear = false,
			audio = {f_rot = 13.6, hz = 46.0, dk = 26.0, tr_f = 80.0, piston = false, twin = false, cyls = 0},
			phy = {
				Om0 = 42.7, R = 5.03, SIG = 0.034, CD0 = 0.0095, MASS = 1225.0,
				Ix = 3100.0, Iy = 2950.0, Iz = 890.0, IR = 620.0,
				HUB = Vector3(0, 2.25, 0), TRP = Vector3(-0.28, 0.62, 6.45), TAIL = Vector3(0, 0.48, 6.05),
				TH0 = 0.013, THR = 0.225, ST = [0.6, 0.8], DIR = 1.0,
				TRK = 1750.0, TRB = 0.13, TRG = 0.87, TRC = 52.0, TRA = 1.8, TRP0 = 2800.0,
				FD = [6.0, 6.6, 1.2], FIN = 1.8, STB = 1.7, DMP = [120.0, 240.0, 75.0],
				SAS = {wn = [1.3, 1.6, 0.8], A = [0.22, 0.22, 0.12]},
				KH = 0.0, b1r = 0.0, kc = [9.5e4, 9.5e3, 3.5e4, 3.5e3],
				y0 = 1.18, agl0 = 1.16, vyLim = -3.7, cyc = [0.16, 0.13], pick = 2.6, lag = 0.07,
				cpts = [[1.15, -1.16, -1.45, ""], [-1.15, -1.16, -1.45, ""], [1.15, -1.16, 1.20, ""], [-1.15, -1.16, 1.20, ""], [0, -0.34, 6.68, "t"]],
				HQ = {rate = [0.64, 0.86, 0.88], tau = [0.52, 0.44, 0.58], lev = 0.38, tilt = 0.044, torq = 0.24},
				p_eng = 225000.0, n_eng = 1
			}
		},
		"bell407": {
			id = "bell407", name = "Bell 407GXi", short = "B407",
			category = "CIVIL / LIGHT", role = "Executive / Utility Turbine",
			engine_desc = "1 × Rolls-Royce 250-C47E (862 shp)",
			rotor_desc = "4-blade composite · 10.67 m · CCW",
			tail_desc = "2-blade · 1.65 m",
			mtow_desc = "2,381 kg (5,250 lb)", vne_desc = "140 kt (259 km/h)", gear_desc = "High Skids",
			system_type = "west_single", cockpit_style = "west_glass", metric = false,
			model_path = "res://models/bell407.glb",
			orb_d = 18.0, chase_d = 19.5, model_y = -1.25,
			cam_seat = Vector3(0.30, 0.38, -1.22), fwd = {y = 0.04, p = -0.10},
			blades = 4, tail_blades = 2, tr_ratio = 6.18, fenestron = false, x_tail = false, retract_gear = false,
			audio = {f_rot = 27.5, hz = 42.0, dk = 24.0, tr_f = 84.5, piston = false, twin = false, cyls = 0},
			phy = {
				Om0 = 43.25, R = 5.335, SIG = 0.064, CD0 = 0.0095, MASS = 2250.0,
				Ix = 7800.0, Iy = 7400.0, Iz = 2200.0, IR = 1450.0,
				HUB = Vector3(0, 2.25, 0), TRP = Vector3(-0.30, 0.72, 6.75), TAIL = Vector3(0, 0.55, 6.3),
				TH0 = 0.014, THR = 0.23, ST = [0.65, 0.82], DIR = 1.0,
				TRK = 3400.0, TRB = 0.14, TRG = 0.86, TRC = 110.0, TRA = 2.1, TRP0 = 6200.0,
				FD = [9.5, 11.0, 1.5], FIN = 3.2, STB = 2.8, DMP = [380.0, 620.0, 220.0],
				SAS = {wn = [1.2, 1.5, 0.9], A = [0.22, 0.22, 0.15]},
				KH = 18000.0, b1r = 0.015, kc = [2.2e5, 2.0e4, 8.0e4, 8.0e3],
				y0 = 1.25, agl0 = 1.24, vyLim = -3.8, cyc = [0.15, 0.12], pick = 2.8, lag = 0.075,
				cpts = [[1.15, -1.24, -1.75, ""], [-1.15, -1.24, -1.75, ""], [1.15, -1.24, 1.45, ""], [-1.15, -1.24, 1.45, ""], [0, -0.35, 6.90, "t"]],
				HQ = {rate = [0.60, 0.82, 0.80], tau = [0.58, 0.48, 0.62], lev = 0.36, tilt = 0.042, torq = 0.22},
				p_eng = 620000.0, n_eng = 1
			}
		},
		"h135": {
			id = "h135", name = "Airbus H135", short = "H135",
			category = "CIVIL / LIGHT", role = "Twin-Turbine HEMS / Utility",
			engine_desc = "2 × Safran Arrius 2B2+ (2 × 633 shp)",
			rotor_desc = "4-blade bearingless · 10.40 m · CW",
			tail_desc = "Fenestron shrouded fan (10-blade)",
			mtow_desc = "2,980 kg (6,570 lb)", vne_desc = "140 kt (259 km/h)", gear_desc = "Fixed Skids",
			system_type = "west_twin", cockpit_style = "west_glass", metric = false,
			model_path = "res://models/h135.glb",
			orb_d = 18.5, chase_d = 20.0, model_y = -1.25,
			cam_seat = Vector3(0.32, 0.58, -1.55), fwd = {y = 0.04, p = -0.10},
			blades = 4, tail_blades = 10, tr_ratio = 9.0, fenestron = true, x_tail = false, retract_gear = false,
			audio = {f_rot = 26.3, hz = 38.0, dk = 22.0, tr_f = 220.0, piston = false, twin = true, cyls = 0},
			phy = {
				Om0 = 41.36, R = 5.20, SIG = 0.072, CD0 = 0.0095, MASS = 2850.0,
				Ix = 11500.0, Iy = 10800.0, Iz = 3100.0, IR = 2100.0,
				HUB = Vector3(0, 2.28, 0), TRP = Vector3(0.0, 0.70, 6.20), TAIL = Vector3(0, 0.65, 5.95),
				TH0 = 0.015, THR = 0.235, ST = [0.65, 0.82], DIR = -1.0,
				TRK = 4600.0, TRB = 0.16, TRG = 0.84, TRC = 150.0, TRA = 1.6, TRP0 = 8500.0,
				FD = [11.5, 13.5, 1.8], FIN = 4.2, STB = 3.4, DMP = [520.0, 820.0, 310.0],
				SAS = {wn = [1.2, 1.4, 1.0], A = [0.24, 0.24, 0.18]},
				KH = 32000.0, b1r = 0.02, kc = [2.8e5, 2.6e4, 1.0e5, 1.0e4],
				y0 = 1.25, agl0 = 1.24, vyLim = -3.8, cyc = [0.14, 0.12], pick = 2.8, lag = 0.08,
				cpts = [[1.15, -1.24, -1.85, ""], [-1.15, -1.24, -1.85, ""], [1.15, -1.24, 1.65, ""], [-1.15, -1.24, 1.65, ""], [0, -0.35, 6.45, "t"]],
				HQ = {rate = [0.58, 0.78, 0.78], tau = [0.55, 0.46, 0.58], lev = 0.36, tilt = 0.040, torq = 0.20},
				p_eng = 470000.0, n_eng = 2
			}
		},
		"mi8": {
			id = "mi8", name = "Mil Mi-8MTV", short = "Mi-8",
			category = "TRANSPORT / UTILITY", role = "Heavy Twin-Turbine Transport",
			engine_desc = "2 × Klimov TV3-117VM (2 × 2,200 shp)",
			rotor_desc = "5-blade articulated · 21.29 m · CW",
			tail_desc = "3-blade · 3.91 m",
			mtow_desc = "10,500 kg (23,150 lb)", vne_desc = "135 kt (250 km/h)", gear_desc = "Fixed Tricycle Wheels",
			system_type = "soviet_twin", cockpit_style = "mi8_native", metric = true,
			model_path = "res://models/mi8.glb",
			orb_d = 32.0, chase_d = 32.0, model_y = -1.90,
			cam_seat = Vector3(-0.55, 0.33, -5.32), fwd = {y = -0.06, p = -0.12},
			blades = 5, tail_blades = 3, tr_ratio = 5.58, fenestron = false, x_tail = false, retract_gear = false,
			audio = {f_rot = 16.0, hz = 30.0, dk = 16.0, tr_f = 56.2, piston = false, twin = true, cyls = 0},
			phy = {
				Om0 = 21.16, R = 10.645, SIG = 0.078, CD0 = 0.0095, MASS = 10500.0,
				Ix = 85000.0, Iy = 80000.0, Iz = 24000.0, IR = 26000.0,
				HUB = Vector3(0, 2.55, 0), TRP = Vector3(-0.42, 2.7, 10.62), TAIL = Vector3(0, 0.9, 9.6),
				TH0 = 0.017, THR = 0.245, ST = [0.7, 0.85], DIR = -1.0,
				TRK = 16000.0, TRB = 0.3, TRG = 0.7, TRC = 600.0, TRA = 12.0, TRP0 = 40000.0,
				FD = [40.0, 60.0, 4.0], FIN = 14.0, STB = 12.0, DMP = [3000.0, 5000.0, 1500.0],
				SAS = {wn = [1.0, 1.1, 0.8], A = [0.2, 0.2, 0.15]},
				KH = 150000.0, b1r = 0.046, kc = [1.2e6, 1e5, 4e5, 4e4],
				y0 = 1.87, agl0 = 1.9, vyLim = -4.0, cyc = [0.12, 0.10], pick = 3.2, lag = 0.12,
				cpts = [[0, -1.9, -3.6, "n"], [2.25, -1.9, 0.65, "w"], [-2.25, -1.9, 0.65, "w"], [0, -0.95, 10.35, "t"]],
				HQ = {rate = [0.38, 0.50, 0.42], tau = [1.0, 0.8, 1.1], lev = 0.32, tilt = 0.035, torq = 0.22},
				p_eng = 1450000.0, n_eng = 2
			}
		},
		"mi24": {
			id = "mi24", name = "Mil Mi-24V Hind", short = "Mi-24",
			category = "ATTACK / GUNSHIP", role = "Heavy Attack / Assault Gunship",
			engine_desc = "2 × Klimov TV3-117V (2 × 2,200 shp)",
			rotor_desc = "5-blade articulated · 17.30 m · CW",
			tail_desc = "3-blade · 3.91 m",
			mtow_desc = "11,200 kg (24,690 lb)", vne_desc = "181 kt (335 km/h)", gear_desc = "Retractable Tricycle",
			system_type = "soviet_twin", cockpit_style = "soviet_attack", metric = true,
			model_path = "res://models/mi24.glb",
			orb_d = 28.0, chase_d = 29.0, model_y = -1.75,
			cam_seat = Vector3(0.0, 1.18, -3.45), fwd = {y = 0.0, p = -0.10},
			blades = 5, tail_blades = 3, tr_ratio = 5.4, fenestron = false, x_tail = false, retract_gear = true,
			audio = {f_rot = 20.0, hz = 32.0, dk = 18.0, tr_f = 64.8, piston = false, twin = true, cyls = 0},
			phy = {
				Om0 = 25.13, R = 8.65, SIG = 0.095, CD0 = 0.0098, MASS = 10800.0,
				Ix = 72000.0, Iy = 68000.0, Iz = 21000.0, IR = 18000.0,
				HUB = Vector3(0, 2.38, 0), TRP = Vector3(-0.38, 2.45, 10.68), TAIL = Vector3(0, 0.9, 9.8),
				TH0 = 0.018, THR = 0.25, ST = [0.7, 0.85], DIR = -1.0,
				TRK = 16500.0, TRB = 0.28, TRG = 0.72, TRC = 580.0, TRA = 11.5, TRP0 = 42000.0,
				FD = [26.0, 48.0, 2.8], FIN = 15.0, STB = 14.0, DMP = [2800.0, 4600.0, 1400.0],
				SAS = {wn = [1.0, 1.2, 0.85], A = [0.22, 0.22, 0.16]},
				KH = 145000.0, b1r = 0.04, kc = [1.2e6, 1.1e5, 4.2e5, 4.2e4],
				y0 = 1.75, agl0 = 1.75, vyLim = -4.2, cyc = [0.13, 0.11], pick = 3.0, lag = 0.10,
				cpts = [[0, -1.75, -4.4, "n"], [1.65, -1.75, 0.45, "w"], [-1.65, -1.75, 0.45, "w"], [0, -0.75, 10.5, "t"]],
				HQ = {rate = [0.46, 0.62, 0.52], tau = [0.85, 0.68, 0.90], lev = 0.30, tilt = 0.038, torq = 0.22},
				p_eng = 1650000.0, n_eng = 2
			}
		},
		"mi35": {
			id = "mi35", name = "Mil Mi-35M", short = "Mi-35",
			category = "ATTACK / GUNSHIP", role = "Modernized All-Weather Gunship",
			engine_desc = "2 × Klimov VK-2500 (2 × 2,400 shp)",
			rotor_desc = "5-blade composite · 17.30 m · CW",
			tail_desc = "4-blade X-scissor · 3.84 m",
			mtow_desc = "11,500 kg (25,350 lb)", vne_desc = "167 kt (310 km/h)", gear_desc = "Retractable Tricycle",
			system_type = "soviet_twin", cockpit_style = "soviet_glass", metric = true,
			model_path = "res://models/mi35.glb",
			orb_d = 28.0, chase_d = 29.0, model_y = -1.75,
			cam_seat = Vector3(0.0, 1.18, -3.45), fwd = {y = 0.0, p = -0.10},
			blades = 5, tail_blades = 4, tr_ratio = 5.4, fenestron = false, x_tail = true, retract_gear = true,
			audio = {f_rot = 20.0, hz = 33.0, dk = 18.0, tr_f = 86.0, piston = false, twin = true, cyls = 0},
			phy = {
				Om0 = 25.13, R = 8.65, SIG = 0.098, CD0 = 0.0095, MASS = 11100.0,
				Ix = 74000.0, Iy = 70000.0, Iz = 22000.0, IR = 18500.0,
				HUB = Vector3(0, 2.38, 0), TRP = Vector3(-0.38, 2.45, 10.68), TAIL = Vector3(0, 0.9, 9.8),
				TH0 = 0.018, THR = 0.255, ST = [0.7, 0.85], DIR = -1.0,
				TRK = 18000.0, TRB = 0.28, TRG = 0.72, TRC = 600.0, TRA = 11.5, TRP0 = 44000.0,
				FD = [25.0, 46.0, 2.9], FIN = 15.0, STB = 14.0, DMP = [2900.0, 4800.0, 1450.0],
				SAS = {wn = [1.05, 1.25, 0.9], A = [0.24, 0.24, 0.18]},
				KH = 155000.0, b1r = 0.04, kc = [1.25e6, 1.1e5, 4.2e5, 4.2e4],
				y0 = 1.75, agl0 = 1.75, vyLim = -4.3, cyc = [0.13, 0.11], pick = 3.0, lag = 0.095,
				cpts = [[0, -1.75, -4.4, "n"], [1.65, -1.75, 0.45, "w"], [-1.65, -1.75, 0.45, "w"], [0, -0.75, 10.5, "t"]],
				HQ = {rate = [0.48, 0.65, 0.56], tau = [0.80, 0.65, 0.85], lev = 0.30, tilt = 0.039, torq = 0.21},
				p_eng = 1800000.0, n_eng = 2
			}
		},
		"ah64": {
			id = "ah64", name = "Boeing AH-64D Apache", short = "AH-64",
			category = "ATTACK / GUNSHIP", role = "Heavy Tandem Attack Helicopter",
			engine_desc = "2 × GE T700-GE-701C (2 × 1,890 shp)",
			rotor_desc = "4-blade articulated · 14.63 m · CCW",
			tail_desc = "4-blade X-scissor · 2.79 m",
			mtow_desc = "10,433 kg (23,000 lb)", vne_desc = "158 kt (293 km/h)", gear_desc = "Fixed Tailwheel",
			system_type = "west_twin", cockpit_style = "us_attack", metric = false,
			model_path = "res://models/ah64.glb",
			orb_d = 24.5, chase_d = 25.5, model_y = -1.55,
			cam_seat = Vector3(0.0, 1.18, -1.85), fwd = {y = 0.0, p = -0.10},
			blades = 4, tail_blades = 4, tr_ratio = 4.86, fenestron = false, x_tail = true, retract_gear = false,
			audio = {f_rot = 19.3, hz = 34.0, dk = 19.0, tr_f = 94.0, piston = false, twin = true, cyls = 0},
			phy = {
				Om0 = 30.26, R = 7.315, SIG = 0.092, CD0 = 0.0095, MASS = 8400.0,
				Ix = 44000.0, Iy = 42000.0, Iz = 14000.0, IR = 11000.0,
				HUB = Vector3(0, 2.17, 0), TRP = Vector3(-0.34, 1.63, 8.46), TAIL = Vector3(0, 0.55, 8.1),
				TH0 = 0.016, THR = 0.245, ST = [0.68, 0.84], DIR = 1.0,
				TRK = 13500.0, TRB = 0.24, TRG = 0.76, TRC = 420.0, TRA = 6.2, TRP0 = 30000.0,
				FD = [21.0, 36.0, 2.4], FIN = 11.5, STB = 11.0, DMP = [1800.0, 3000.0, 950.0],
				SAS = {wn = [1.15, 1.35, 1.0], A = [0.25, 0.25, 0.20]},
				KH = 110000.0, b1r = 0.032, kc = [9.5e5, 8.5e4, 3.2e5, 3.2e4],
				y0 = 1.55, agl0 = 1.54, vyLim = -4.5, cyc = [0.14, 0.12], pick = 2.8, lag = 0.085,
				cpts = [[1.25, -1.54, -1.65, "w"], [-1.25, -1.54, -1.65, "w"], [0, -1.50, 8.25, "n"], [0, -0.70, 8.80, "t"]],
				HQ = {rate = [0.56, 0.76, 0.68], tau = [0.65, 0.52, 0.70], lev = 0.30, tilt = 0.042, torq = 0.20},
				p_eng = 1410000.0, n_eng = 2
			}
		},
		"ah1": {
			id = "ah1", name = "Bell AH-1W SuperCobra", short = "AH-1W",
			category = "ATTACK / GUNSHIP", role = "Agile Twin-Engine Attack Gunship",
			engine_desc = "2 × GE T700-GE-401 (2 × 1,690 shp)",
			rotor_desc = "2-blade wide-chord · 14.63 m · CCW",
			tail_desc = "2-blade · 2.97 m",
			mtow_desc = "6,690 kg (14,750 lb)", vne_desc = "152 kt (282 km/h)", gear_desc = "Fixed Skids",
			system_type = "west_twin", cockpit_style = "us_attack", metric = false,
			model_path = "res://models/ah1.glb",
			orb_d = 23.0, chase_d = 24.0, model_y = -1.35,
			cam_seat = Vector3(0.0, 1.08, -1.60), fwd = {y = 0.0, p = -0.10},
			blades = 2, tail_blades = 2, tr_ratio = 5.1, fenestron = false, x_tail = false, retract_gear = false,
			audio = {f_rot = 10.4, hz = 34.0, dk = 18.0, tr_f = 53.0, piston = false, twin = true, cyls = 0},
			phy = {
				Om0 = 32.57, R = 7.315, SIG = 0.072, CD0 = 0.0095, MASS = 6100.0,
				Ix = 29000.0, Iy = 28000.0, Iz = 7200.0, IR = 7800.0,
				HUB = Vector3(0, 2.25, 0), TRP = Vector3(0.32, 2.15, 9.12), TAIL = Vector3(0, 0.85, 8.65),
				TH0 = 0.015, THR = 0.24, ST = [0.66, 0.82], DIR = 1.0,
				TRK = 10500.0, TRB = 0.20, TRG = 0.80, TRC = 310.0, TRA = 6.9, TRP0 = 22000.0,
				FD = [13.5, 24.0, 1.7], FIN = 8.5, STB = 7.8, DMP = [1100.0, 2100.0, 620.0],
				SAS = {wn = [1.2, 1.4, 1.0], A = [0.24, 0.24, 0.18]},
				KH = 0.0, b1r = 0.0, kc = [6.5e5, 6.0e4, 2.4e5, 2.4e4],
				y0 = 1.35, agl0 = 1.34, vyLim = -4.2, cyc = [0.15, 0.13], pick = 2.6, lag = 0.078,
				cpts = [[1.12, -1.34, -2.05, ""], [-1.12, -1.34, -2.05, ""], [1.12, -1.34, 1.75, ""], [-1.12, -1.34, 1.75, ""], [0, -0.55, 9.30, "t"]],
				HQ = {rate = [0.62, 0.86, 0.76], tau = [0.56, 0.45, 0.62], lev = 0.30, tilt = 0.044, torq = 0.22},
				p_eng = 1260000.0, n_eng = 2
			}
		}
	}
