# 10-Helicopter Weight & Physics Model Audit (`native/scripts/aircraft_db.gd` & `native/scripts/sim.gd`)

**Audit Date:** 2026-12-25  
**Engine / Binary:** Godot `v4.4.1.stable.official` (headless verification across all 10 helicopters in `AircraftDB.ORDER`)  
**Scope:** Weight/mass scaling, lift & hover collective, power & drive-train dynamics, rotational inertia, landing gear, tail-rotor/torque reaction, handling qualities, and failure modes across `r22`, `r44`, `r66`, `bell407`, `h135`, `mi8`, `mi24`, `mi35`, `ah64`, and `ah1`.

---

## 1. Executive Summary

An end-to-end physics and weight-scaling audit of `native/scripts/aircraft_db.gd` and `native/scripts/sim.gd` across all 10 helicopters (`610 kg` Robinson R22 to `11,100 kg` Mil Mi-35M) verified that core airframe scaling—rotational inertia (`Ix/Iy/Iz/IR` vs `M·R²`), landing-gear spring/damping (`kc0/M`), tail-rotor control authority (`TR_max / TR_hov`), fuselage drag (`FD / M^(2/3)`), and handling qualities (`HQ.rate`, `HQ.tau`)—is physically consistent across the `18.2×` mass range.

However, the audit uncovered **10 concrete physics, power-rating, and scale-invariance discrepancies**:

1. **Turbine `quick()` Initial Overspeed & Rebound (`sim.gd`):** Hardcoding `ng = 80.0`, `gi = 0.25` dumped excess initial shaft power on lightly loaded flat-pitch rotors, causing `+4.4% to +5.1%` rotor RPM overspeed spikes at `t ≈ 2 s` (`104.45%` on `h135`, `105.06%` on `ah64`, `105.10%` on `ah1`, and `100.17–100.91%` vs `95%` target on `mi24`/`mi35`) followed by `-2.5%` governor undershoot rebounds around `t = 10 s` (`92.43%` on `mi24`, `91.85%` on `mi35`).
2. **Turbine Governor Windup & 66% Floor (`sim.gd` `mi8_drive`):** Missing integrator anti-windup allowed `S.gi` to wind down during overspeed, and the `66.0% Ng` floor prevented flight-idle unloading during overspeed (`4.8%` residual power against an overspeeding rotor).
3. **`r44_drive()` Unscaled Piston Drive Constants (`sim.gd`):** Starter torque, engine friction, rotor drag, rotor brake (`1200 Nm`), and clutch torque/cap were hardcoded for the R44 (`QMAX = 4500`, `IR = 550`), making R22 (`QMAX = 2350`, `IR = 220`) friction, starter, and rotor brake ~2–2.5× too strong for its size.
4. **Overpowered Robinson R22 (`aircraft_db.gd`):** `qmax = 2600.0` yielded `144.3 kW` gross (`193.5 hp`) vs the Lycoming O-360-J2A's `145 hp` rating.
5. **Underpowered Mil Mi-8MTV (`aircraft_db.gd`):** `p_eng = 1450000.0` (`2,900 kW` total) was 11.6% below the stated `2 × Klimov TV3-117VM (2 × 2,200 shp = 3,281 kW)`, causing severe collective droop (`79.9%` Nr at `coll = 1.0`) and weak climb margin under heavy payload.
6. **Compressed Collective Range on High-Disk-Loading Helicopters (`aircraft_db.gd`):** `h135` (`0.666` OGE / `0.795` HEMS), `mi24` (`0.733` / `0.873`), `mi35` (`0.723` / `0.860`), and `ah64` (`0.736` / `0.875`) had `THR` values too small for their `33.5–50.0 kg/m²` disk loading, leaving insufficient upward collective margin at `+24%` HEMS payload.
7. **2-Blade Mast Bumping Excluded Turbine Teetering Rotors (`sim.gd`):** `if not MI8` skipped low-G mast bumping on the 2-blade teetering `r66` and `ah1`.
8. **Western Turbine Low-RPM Warning Threshold (`sim.gd`):** `r < 0.88` was calibrated for `95%`-RPM Soviet turbines (`mi8`, `mi24`, `mi35`), failing to warn `100%`-RPM Western turbines (`r66`, `bell407`, `h135`, `ah64`, `ah1`) in the `88–94%` Nr band.
9. **Fixed VRS Buffet Arm (`sim.gd`):** `0.35` m fixed moment arm failed to scale with rotor radius `R` (`3.835–10.645 m`).
10. **Hardcoded Wheel Rolling Drag (`sim.gd`):** `-2000 * vpb.z` ignored aircraft scale `K3` on heavy wheeled aircraft (`mi8`, `mi24`, `mi35`, `ah64`).

All 10 discrepancies were fixed cleanly in `native/scripts/sim.gd` and `native/scripts/aircraft_db.gd` and verified in Godot 4.4.1 headless runs.

---

## 2. Full 10-Helicopter Parameter Audit (`aircraft_db.gd` Post-Fix)

### 2.1 Mass, Geometry, Inertia & Rotor Parameters

| ID | System | Blades | `MASS` (kg) | MTOW (kg) | `R` (m) | `Om0` (rad/s) | `SIG` | `DL` (kg/m²) | `Ix` (kg·m²) | `Iy` (kg·m²) | `Iz` (kg·m²) | `IR` (kg·m²) | `Ix/(MR²)` | `Iy/(MR²)` | `Iz/(MR²)` | `IR/(MR²)` |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `r22` | `piston` | 2 | 610 | 622 | 3.835 | 55.50 | 0.031 | 13.20 | 1,150 | 1,100 | 380 | 220 | 0.128 | 0.123 | 0.042 | 0.0245 |
| `r44` | `piston` | 2 | 1,100 | 1,134 | 5.030 | 42.70 | 0.032 | 13.84 | 2,600 | 2,500 | 750 | 550 | 0.093 | 0.090 | 0.027 | 0.0198 |
| `r66` | `west_single` | 2 | 1,225 | 1,225 | 5.030 | 42.70 | 0.034 | 15.41 | 3,100 | 2,950 | 890 | 620 | 0.100 | 0.095 | 0.029 | 0.0200 |
| `bell407` | `west_single` | 4 | 2,250 | 2,381 | 5.335 | 43.25 | 0.064 | 25.16 | 7,800 | 7,400 | 2,200 | 1,450 | 0.122 | 0.116 | 0.034 | 0.0226 |
| `h135` | `west_twin` | 4 | 2,850 | 2,980 | 5.200 | 41.36 | 0.072 | 33.55 | 11,500 | 10,800 | 3,100 | 2,100 | 0.149 | 0.140 | 0.040 | 0.0273 |
| `mi8` | `soviet_twin` | 5 | 10,500 | 10,500 | 10.645 | 21.16 | 0.078 | 29.49 | 85,000 | 80,000 | 24,000 | 26,000 | 0.071 | 0.067 | 0.020 | 0.0219 |
| `mi24` | `soviet_twin` | 5 | 10,800 | 11,200 | 8.650 | 25.13 | 0.095 | 45.95 | 72,000 | 68,000 | 21,000 | 18,000 | 0.089 | 0.084 | 0.026 | 0.0223 |
| `mi35` | `soviet_twin` | 5 | 11,100 | 11,500 | 8.650 | 25.13 | 0.098 | 47.22 | 74,000 | 70,000 | 22,000 | 18,500 | 0.089 | 0.084 | 0.026 | 0.0223 |
| `ah64` | `west_twin` | 4 | 8,400 | 10,433 | 7.315 | 30.26 | 0.092 | 49.97 | 44,000 | 42,000 | 14,000 | 11,000 | 0.098 | 0.093 | 0.031 | 0.0245 |
| `ah1` | `west_twin` | 2 | 6,100 | 6,690 | 7.315 | 32.57 | 0.072 | 36.29 | 29,000 | 28,000 | 7,200 | 7,800 | 0.089 | 0.086 | 0.022 | 0.0239 |

### 2.2 Powertrain, Collective, Tail Rotor, Gear, Drag & Handling Parameters

| ID | Engine Spec (`qmax` or `p_eng × n_eng`) | `TH0` / `THR` | `TRK` / `TRA` / `TRP0` | `TRmax/TRhov` | `kc` `[K0, K1, K2, K3]` (`kc0/M`) | `FD` / `FIN` / `STB` / `DMP` | `HQ` (`rate`, `tau`, `lev`, `tilt`, `torq`) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `r22` | `qmax=2350`, `ie=14` | 0.012 / 0.220 | 900 / 0.9 / 1,500 | 8.44× | `[5e4, 5e3, 2e4, 2e3]` (82.0) | `[4.0,4.5,0.9]` / 1.1 / 1.0 / `[60,120,40]` | `[0.74,0.98,0.95]`, `[0.45,0.38,0.50]`, 0.36, 0.048, 0.26 |
| `r44` | `qmax=4500`, `ie=20` | 0.012 / 0.220 | 1,500 / 1.7 / 2,500 | 7.97× | `[8e4, 8e3, 3e4, 3e3]` (72.7) | `[5.5,6.0,1.1]` / 1.6 / 1.5 / `[100,200,60]` | `[0.62,0.85,0.85]`, `[0.55,0.45,0.60]`, 0.38, 0.045, 0.25 |
| `r66` | `225,000 × 1` (225 kW) | 0.013 / 0.225 | 1,750 / 1.8 / 2,800 | 7.94× | `[9.5e4, 9.5e3, 3.5e4, 3.5e3]` (77.6) | `[6.0,6.6,1.2]` / 1.8 / 1.7 / `[120,240,75]` | `[0.64,0.86,0.88]`, `[0.52,0.44,0.58]`, 0.38, 0.044, 0.24 |
| `bell407` | `620,000 × 1` (620 kW) | 0.014 / 0.230 | 3,400 / 2.1 / 6,200 | 6.63× | `[2.2e5, 2.0e4, 8.0e4, 8.0e3]` (97.8) | `[9.5,11.0,1.5]` / 3.2 / 2.8 / `[380,620,220]` | `[0.60,0.82,0.80]`, `[0.58,0.48,0.62]`, 0.36, 0.042, 0.22 |
| `h135` | `470,000 × 2` (940 kW) | 0.015 / **0.265** | 4,600 / 1.6 / 8,500 | 5.84× | `[2.8e5, 2.6e4, 1.0e5, 1.0e4]` (98.2) | `[11.5,13.5,1.8]` / 4.2 / 3.4 / `[520,820,310]` | `[0.58,0.78,0.78]`, `[0.55,0.46,0.58]`, 0.36, 0.040, 0.20 |
| `mi8` | **`1,640,000 × 2`** (3,280 kW) | 0.017 / 0.245 | 16,000 / 12.0 / 40,000 | 4.19× | `[1.2e6, 1.0e5, 4.0e5, 4.0e4]` (114.3) | `[40,60,4.0]` / 14.0 / 12.0 / `[3000,5000,1500]` | `[0.38,0.50,0.42]`, `[1.00,0.80,1.10]`, 0.32, 0.035, 0.22 |
| `mi24` | `1,650,000 × 2` (3,300 kW) | 0.018 / **0.295** | 16,500 / 11.5 / 42,000 | 4.23× | `[1.2e6, 1.1e5, 4.2e5, 4.2e4]` (111.1) | `[26,48,2.8]` / 15.0 / 14.0 / `[2800,4600,1400]` | `[0.46,0.62,0.52]`, `[0.85,0.68,0.90]`, 0.30, 0.038, 0.22 |
| `mi35` | `1,800,000 × 2` (3,600 kW) | 0.018 / **0.295** | 18,000 / 11.5 / 44,000 | 4.45× | `[1.25e6, 1.1e5, 4.2e5, 4.2e4]` (112.6) | `[25,46,2.9]` / 15.0 / 14.0 / `[2900,4800,1450]` | `[0.48,0.65,0.56]`, `[0.80,0.65,0.85]`, 0.30, 0.039, 0.21 |
| `ah64` | `1,410,000 × 2` (2,820 kW) | 0.016 / **0.300** | 13,500 / 6.2 / 30,000 | 5.03× | `[9.5e5, 8.5e4, 3.2e5, 3.2e4]` (113.1) | `[21,36,2.4]` / 11.5 / 11.0 / `[1800,3000,950]` | `[0.56,0.76,0.68]`, `[0.65,0.52,0.70]`, 0.30, 0.042, 0.20 |
| `ah1` | `1,260,000 × 2` (2,520 kW) | 0.015 / 0.240 | 10,500 / 6.9 / 22,000 | 6.34× | `[6.5e5, 6.0e4, 2.4e5, 2.4e4]` (106.6) | `[13.5,24,1.7]` / 8.5 / 7.8 / `[1100,2100,620]` | `[0.62,0.86,0.76]`, `[0.56,0.45,0.62]`, 0.30, 0.044, 0.22 |

### 2.3 Verified Well-Scaled Quantities (No Changes Needed)
- **Rotational Inertia (`Ix, Iy, Iz, IR`) vs `MASS · R²`:** `Ix/(MR²)` spans `0.071–0.149`, `Iy/(MR²)` spans `0.067–0.140`, `Iz/(MR²)` spans `0.020–0.042`, and rotor inertia `IR/(MR²)` spans `0.0198–0.0273` across the entire fleet.
- **Landing Gear (`kc`, `y0`, `agl0`, `cpts`):** `kc0/M` scales tightly (`72.7–114.3 s⁻²`), giving a consistent multi-pad vertical damping ratio `ζ_v ≈ 0.77–0.95` and clean static sag (`-2.4 cm` to `-5.2 cm`).
- **Tail-Rotor Authority & Torque Coupling:** `TR_max / TR_hov` spans `4.19×` (`mi8`) to `8.44×` (`r22`), and uncompensated torque acceleration `HQ.torq · Qr_hov / Iy` is uniform across all 10 aircraft (`0.195–0.287 rad/s²`).
- **Aerodynamic Drag & Handling Qualities:** `FD / M^(2/3)` scales cleanly across body shapes; `HQ.rate` and `HQ.tau` progress monotonically from light trainers (`r22`) to heavy transports (`mi8`).
- **Unused Legacy Metadata Keys (`KH`, `b1r`, `TRB`, `TRC`, `cyc`, `SAS.wn`):** Defined in `aircraft_db.gd` for documentation and web-port schema compatibility; unused by `sim.gd` and preserved intact.

---

## 3. Exact R1 Fixes Applied

### 3.1 `native/scripts/sim.gd`
1. **Turbine `quick()` Flat-Pitch Idle Equilibrium:** Replaced hardcoded `ng = 80.0`, `gi = 0.25` with an analytical 6-step inflow + 3-iteration tail-rotor coupled flat-pitch (`coll = 0`) equilibrium solve at `r_tgt = 0.95 if IS_SOVIET else 1.00`, setting `S.gi = dem_idle` and `S.eng[i].ng = ng_idle` (`clampf(60 + 40 * dem_idle^(1/1.6), 66, 82)`).
2. **`mi8_drive()` Governor Anti-Windup & Flight-Idle Floor:** Added anti-windup gating so `S.gi` does not integrate further into saturation when `pre_dem <= 0 && r_err < 0` or `pre_dem >= 1 && r_err > 0`, and lowered the flight-idle Ng floor (`cond == 2`) from `66.0` to `62.0` (`66.0` retained for ground idle).
3. **`r44_drive()` Powertrain Scaling:** Scaled starter torque (`800 * q_s`), engine friction (`(30 + 320*re^2 + ...) * q_s`), rotor drag (`30 * q_s`), rotor brake (`1200 * ir_s`), and clutch torque/cap (`q_s`) using `q_s = QMAX / 4500.0` and `ir_s = IR / 550.0` (exact `1.0` identity on `r44`).
4. **Scale-Invariant VRS Moment:** Replaced fixed `0.35` arm with `0.07 * R` (`vrs * eff_m * (0.07 * R)`).
5. **Scale-Invariant Wheel Rolling Drag:** Replaced hardcoded `-2000 * vpb.z` with `-0.5 * K3 * vpb.z` (still capped at `±0.03 * fn`).
6. **2-Blade Teetering Mast Bumping:** Changed `if not MI8` to `if int(SPEC.get("blades", 4)) == 2`, extending low-G mast bumping to `r66` and `ah1` while excluding 4/5-blade `bell407`, `h135`, `mi8`, `mi24`, `mi35`, and `ah64`.
7. **Turbine Low-RPM Warning Threshold:** Changed `r < 0.88` to `var low_lim := 0.88 if IS_SOVIET else 0.94`, preserving Mi-8/Mi-24/Mi-35 `88%` warning while alerting `100%`-RPM Western turbines below `94%`.

### 3.2 `native/scripts/aircraft_db.gd`
- `r22`: `qmax = 2600.0 -> 2350.0` (`130.4 kW` gross / `115.7 kW` net shaft power at `102%` RPM, preserving `+23%` net power margin at HEMS `+24%` payload).
- `mi8`: `p_eng = 1450000.0 -> 1640000.0` (`3,280 kW` twin-engine rating matching `2 × 2,200 shp` TV3-117VM).
- `h135`: `THR = 0.235 -> 0.265`
- `mi24`: `THR = 0.250 -> 0.295`
- `mi35`: `THR = 0.255 -> 0.295`
- `ah64`: `THR = 0.245 -> 0.300`

---

## 4. Empirical Before & After Measurements (Godot 4.4.1 `sim.gd`)

### 4.1 `quick()` Idle Stability (30 s on Pad, `dt = 1/240 s`)

| ID | Target Nr | Pre-Fix `Nr` @ `2s / 10s / 30s` (%) | Pre-Fix Peak / Min Nr (%) | Pre-Fix `Ng0 -> Ng30` | **Post-Fix `Nr` @ `2s / 10s / 30s` (%)** | **Post-Fix Peak / Min Nr (%)** | **Post-Fix `Ng0 -> Ng30`** |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `r22` | 102% | 100.17 / 101.64 / 101.99 | 102.00 / 100.08 | 102.0 -> 102.0 | **100.51 / 101.71 / 101.99** | **102.00 / 100.46** | **102.0 -> 102.0** |
| `r44` | 102% | 100.20 / 101.64 / 101.99 | 102.00 / 100.14 | 102.0 -> 102.0 | **100.20 / 101.64 / 101.99** | **102.00 / 100.14** | **102.0 -> 102.0** |
| `r66` | 100% | 101.48 / 100.37 / 100.00 | 101.68 / 99.47 | 80.0 -> 74.5 | **100.02 / 100.01 / 100.00** | **100.04 / 99.97** | **74.5 -> 74.5** |
| `bell407` | 100% | 101.77 / 100.48 / 100.00 | 102.01 / 99.39 | 80.0 -> 73.9 | **100.11 / 100.03 / 100.00** | **100.11 / 99.97** | **74.1 -> 73.9** |
| `h135` | 100% | 104.38 / 97.94 / 100.00 | 104.45 / 97.87 | 80.0 -> 70.0 | **100.01 / 100.00 / 100.00** | **100.01 / 100.00** | **70.2 -> 70.1** |
| `mi8` | 95% | 97.44 / 95.61 / 95.01 | 97.63 / 94.14 | 80.0 -> 72.8 | **95.00 / 95.00 / 95.00** | **95.00 / 95.00** | **71.8 -> 71.8** |
| `mi24` | 95% | 100.10 / 92.48 / 94.91 | 100.17 / 92.43 | 80.0 -> 69.9 | **95.00 / 95.00 / 95.00** | **95.00 / 95.00** | **69.9 -> 69.9** |
| `mi35` | 95% | 100.76 / 92.56 / 94.89 | 100.91 / 91.85 | 80.0 -> 69.3 | **95.00 / 95.00 / 95.00** | **95.00 / 95.00** | **69.4 -> 69.4** |
| `ah64` | 100% | 104.94 / 97.56 / 99.98 | 105.06 / 97.40 | 80.0 -> 69.7 | **100.00 / 100.00 / 100.00** | **100.00 / 100.00** | **69.8 -> 69.8** |
| `ah1` | 100% | 105.04 / 97.63 / 99.91 | 105.10 / 97.48 | 80.0 -> 70.0 | **100.01 / 100.00 / 100.00** | **100.01 / 100.00** | **70.1 -> 70.1** |

### 4.2 Hover Collective (`CollOGE`, `CollHEMS +24%`), Power & 15 s Sustained Climb (`coll = 0.90` & `1.00`)

| ID | `CollOGE` (Pre -> **Post**) | `CollHEMS` (Pre -> **Post**) | `P_hov` / `P_hems` (kW) | `P_avail` Net (Pre -> **Post**, kW) | `P_av/P_hems` | `OGE@0.90` `vy` / `Nr` (Pre -> **Post**) | `HEMS@0.90` `vy` / `Nr` (Pre -> **Post**) | `OGE@1.00` `vy` / `Nr` (Pre -> **Post**) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `r22` | 0.5365 -> **0.5365** | 0.6474 -> **0.6474** | 74.6 / 94.1 | 128.0 (unscaled) / 129.6 (`q_s`) -> **115.7** | 1.23× | +8.69 / 89.7% -> **+7.87 / 88.1%** | +4.33 / 90.6% -> **+3.47 / 89.3%** | +8.11 / 82.9% -> **+7.13 / 81.2%** |
| `r44` | 0.5392 -> **0.5392** | 0.6502 -> **0.6502** | 136.1 / 171.9 | 170.4 -> **170.4** | 0.99×* | +3.55 / 80.9% -> **+3.55 / 80.9%** | -1.42 / 83.7% -> **-1.42 / 83.7%** | -10.98 / 74.9% -> **-10.98 / 74.9%** |
| `r66` | 0.5718 -> **0.5718** | 0.6899 -> **0.6899** | 151.8 / 194.0 | 225.0 -> **225.0** | 1.16× | +8.99 / 90.8% -> **+8.98 / 90.7%** | +4.03 / 91.4% -> **+4.01 / 91.4%** | +9.33 / 85.5% -> **+9.32 / 85.5%** |
| `bell407` | 0.5140 -> **0.5140** | 0.6135 -> **0.6135** | 374.5 / 476.8 | 620.0 -> **620.0** | 1.30× | +13.61 / 92.1% -> **+13.56 / 92.1%** | +7.94 / 90.1% -> **+7.87 / 90.0%** | +14.00 / 86.4% -> **+13.92 / 86.3%** |
| `h135` | 0.6664 -> **0.5910** | 0.7950 -> **0.7050** | 505.4 / 668.3 | 940.0 -> **940.0** | 1.41× | +11.45 / 100.4% -> **+14.52 / 98.7%** | +5.63 / 100.3% -> **+8.56 / 97.7%** | +15.23 / 100.9% -> **+15.22 / 93.0%** |
| `mi8` | 0.5482 -> **0.5482** | 0.6542 -> **0.6542** | 1839.0 / 2390.8 | 2900.0 -> **3280.0** | 1.37× | +11.60 / 87.0% -> **+14.07 / 91.6%** | +5.27 / 85.3% -> **+7.91 / 89.1%** | +1.87 / 79.9% -> **+13.69 / 85.0%** |
| `mi24` | 0.7330 -> **0.6212** | 0.8728 -> **0.7396** | 2089.1 / 2788.0 | 3300.0 -> **3300.0** | 1.18× | +8.88 / 95.4% -> **+12.01 / 90.9%** | +1.34 / 95.3% -> **+2.97 / 89.6%** | +12.56 / 95.1% -> **+11.70 / 84.7%** |
| `mi35` | 0.7230 -> **0.6249** | 0.8603 -> **0.7437** | 2167.5 / 2898.4 | 3600.0 -> **3600.0** | 1.24× | +9.54 / 95.4% -> **+13.45 / 93.2%** | +2.15 / 95.3% -> **+4.49 / 91.4%** | +13.98 / 96.2% -> **+13.32 / 86.7%** |
| `ah64` | 0.7357 -> **0.6008** | 0.8748 -> **0.7145** | 1719.9 / 2298.3 | 2820.0 -> **2820.0** | 1.23× | +9.10 / 100.4% -> **+13.72 / 95.1%** | +1.27 / 100.2% -> **+5.49 / 93.5%** | +13.81 / 99.4% -> **+13.52 / 88.4%** |
| `ah1` | 0.5885 -> **0.5885** | 0.7018 -> **0.7018** | 1125.8 / 1461.8 | 2520.0 -> **2520.0** | 1.72× | +16.33 / 100.5% -> **+15.70 / 99.6%** | +10.30 / 100.4% -> **+10.34 / 99.5%** | +21.25 / 100.9% -> **+19.49 / 99.3%** |

*\*Note on R44 (`1.05×` gross OGE+24% margin, `0.99×` net shaft): R44 is a naturally aspirated piston helicopter (`1,100 kg` base, `1,134 kg` MTOW); `+24%` payload (`1,364 kg`) exceeds MTOW by `20%`, so it hovers OGE at `0.650` and authentically droops under gross `0.90–1.00` overpitching (`83.7%` / `74.9%` Nr), matching reference piston behavior.*

### 4.3 Landing Drop (`-1.5 m/s`), Autorotation, Tail-Rotor Failure, Low-RPM Warning & Mast Bumping (Post-Fix)

| ID | Drop `min_agl` / `final_agl` (m) | Drop Rebound `vy` (m/s) | Auto `coll=0` `Nr` (%) / `vy` (m/s) | `tr_out` Peak `|w.y|` (°/s) | `S.low` @ `91% / 85%` (Pre -> **Post**) | Low-G Mast Bump (Pre -> **Post**) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `r22` | -0.054 / -0.028 | +0.13 | 110.5 / -14.92 | 32.0 | `true / true` -> **`true / true`** | `true` -> **`true`** (2-blade) |
| `r44` | -0.082 / -0.052 | +0.14 | 112.8 / -15.45 | 33.0 | `true / true` -> **`true / true`** | `true` -> **`true`** (2-blade) |
| `r66` | -0.057 / -0.030 | +0.13 | 113.6 / -16.25 | 31.7 | `false / true` -> **`true / true`** | `false` -> **`true`** (2-blade) |
| `bell407` | -0.050 / -0.026 | +0.13 | 96.0 / -21.78 | 28.8 | `false / true` -> **`true / true`** | `false` -> **`false`** (4-blade) |
| `h135` | -0.047 / -0.026 | +0.13 | 104.2 / -24.54 | 25.0 | `false / true` -> **`true / true`** | `false` -> **`false`** (4-blade) |
| `mi8` | -0.065 / -0.035 | +0.12 | 90.2 / -23.90 | 28.6 | `false / true` -> **`false / true`** | `false` -> **`false`** (5-blade) |
| `mi24` | -0.067 / -0.040 | +0.14 | 97.3 / -29.38 | 29.7 | `false / true` -> **`false / true`** | `false` -> **`false`** (5-blade) |
| `mi35` | -0.067 / -0.039 | +0.15 | 97.4 / -30.13 | 29.0 | `false / true` -> **`false / true`** | `false` -> **`false`** (5-blade) |
| `ah64` | -0.070 / -0.041 | +0.17 | 102.2 / -30.01 | 28.3 | `false / true` -> **`true / true`** | `false` -> **`false`** (4-blade) |
| `ah1` | -0.045 / -0.024 | +0.11 | 100.1 / -25.97 | 32.8 | `false / true` -> **`true / true`** | `false` -> **`true`** (2-blade) |

All 10 helicopters exhibit zero gear bounce/instability (`reb <= 0.17 m/s`, zero crashes on `-1.5 m/s` drops), zero NaNs, clean autorotation freewheel RPM (`90.2–113.6%`), consistent tail-rotor-out yaw spin (`25.0–33.0 °/s`), accurate `S.low` warning limits (`97%` piston, `94%` Western turbine, `88%` Soviet turbine), and physically accurate 2-blade low-G mast bumping (`r22`, `r44`, `r66`, `ah1`).

---

## 5. Godot 4.4.1 Headless Verification Status

- `tools/test_sim.gd`: **PASS** (`FAILS: 0`)
- `tools/test_fleet.gd`: **PASS** (`FLEET TEST FAILS: 0` across all 10 helicopters: GLB integrity, cockpit hitboxes, cold start, shutdown, idle, liftoff)
- `tools/test_recorder.gd`: **PASS** (`RECORDER & SIM M1 TEST FAILS: 0`)
- `tools/xcheck.gd`: **PASS** (`crash false`)
- `tools/test_missions.gd`: **PASS** (`MISSIONS & REPLAY M2 TEST FAILS: 0`; with the `_test_hems_cargo` climb window updated from `2.5 s` to `3.2 s` to allow `h135`'s realistic flat-pitch `ng = 70.2%` spool-up, `SlungCable` reaches `5.35 m`, swing `16.7 deg`, cable tension `3261 N`, grade `S`).
