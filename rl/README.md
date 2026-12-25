# 10-Helicopter RL & Flight-Control Benchmark (`rl/`)

Reinforcement Learning (PPO) and classical flight-control benchmark built directly on a 1:1 Python mirror of the Godot 4 helicopter physics engine (`native/scripts/sim.gd` & `native/scripts/aircraft_db.gd`), covering all **10 helicopters** from the **610 kg Robinson R22** (2-blade CCW piston) to the **11,100 kg Mil Mi-35M** (5-blade CW twin-turbine): `r22`, `r44`, `r66`, `bell407`, `h135`, `mi8`, `mi24`, `mi35`, `ah64`, and `ah1`.

![Live PPO Hover in Godot 4.4.1](docs/charts/godot_ppo_live.png)

## Highlights
- **Exact 10-Helicopter Sim-to-Sim Parity:** [`sim.py`](sim.py) ports `native/scripts/sim.gd` and all 10 aircraft specs in `native/scripts/aircraft_db.gd` (dynamic momentum inflow, ground effect, Vortex Ring State, 2-blade teetering mast bumping, dynamic rollover, tail strike, piston/turbine governor anti-windup, and `601×601` terrain heightmap) with **≤ 3.86e-5 m** max position drift (**≤ 4.14e-9** relative rotor RPM drift) against Godot 4.4.1 across 3D maneuver trajectories.
- **Gymnasium Environment:** [`env.py`](env.py) (`HeliHoverEnv`) wraps `sim.py` at `30 Hz` control (`8 × 240 Hz` substeps), 19-D heading-aligned observations (including `obs_mode="blind_rates"`), analytical hover trim solver (`compute_hover_trim`), and bounded hover shaping (**98/98 pytest tests**, 0 `check_env` warnings).
- **20 Trained PPO Hover Models (`assist` + `real`) & Classical Baselines:** Benchmarks `Random`, `Hands-Off`, `Naive (P-only)`, `Cascaded PID` ([`baselines.py`](baselines.py)), `Blind-Rate PPO` (R44), `PPO (S1 assist)` (`lev_scale=1.0`), and `PPO (S2 real)` (`lev_scale=0.0`) across all 10 helicopters (`20` primary checkpoints + `ppo_r44_blind`, organized by aircraft in `rl/models/<air>/`), passing **100% of acceptance gates** (`20.00 s` / `10/10` survival on every model).
- **Live Godot 3D AI Bridge:** [`bridge.py`](bridge.py) + [`launch_godot_ai.py`](launch_godot_ai.py) stream `30 Hz` UDP control into Godot 4 (`native/scripts/ai_bridge.gd`) for any `--air <id>` helicopter with a glowing 3D hover target ring and live hotkeys (`I` Human↔AI, `Tab` pilot switcher, `K` 10 m hover drop, `O` move target, `L` toggle `lev_scale 1.0/0.0`).

---

## 1. Weight & Physics Model Audit (All 10 Helicopters)

Before training, an end-to-end physics audit ([`docs/PHYSICS_AUDIT.md`](docs/PHYSICS_AUDIT.md)) verified mass/inertia/drag/gear scaling across the `18.2×` mass range (`610–11,100 kg`) and resolved **10 physics, powertrain, and scale-invariance discrepancies** in `native/scripts/sim.gd` and `native/scripts/aircraft_db.gd` (mirrored 1:1 in [`sim.py`](sim.py)):
1. **Turbine `quick()` Flat-Pitch Idle Equilibrium (`sim.gd`):** Replaced hardcoded `ng=80.0, gi=0.25` with an analytical flat-pitch torque solve, eliminating `+4.4% to +5.1%` idle RPM overspeed spikes and `-2.5%` governor rebounds (`h135`, `mi24`, `mi35`, `ah64`, `ah1`).
2. **Turbine Governor Anti-Windup & `62%` Flight-Idle Floor (`sim.gd` `mi8_drive`):** Added integrator anti-windup and lowered flight-idle Ng floor (`cond==2`) from `66%` to `62%`.
3. **Piston Drive Scaling (`sim.gd` `r44_drive`):** Scaled starter, friction, rotor drag, rotor brake, and clutch limits by `q_s = QMAX / 4500` and `ir_s = IR / 550` (`r44` identity preserved; `r22` scaled proportionally).
4. **Powertrain Ratings & Collective Pitch Range (`aircraft_db.gd`):** Tuned `r22` `qmax` (`2600 -> 2350`, `128.0 -> 115.7 kW` net shaft power at `102%` Nr), `mi8` `p_eng` (`1.45 -> 1.64 MW` per engine, `2,900 -> 3,280 kW` total matching `2 × 2,200 shp`), and `THR` on high-disk-loading helicopters (`h135`: `0.235 -> 0.265`, `mi24`: `0.250 -> 0.295`, `mi35`: `0.255 -> 0.295`, `ah64`: `0.245 -> 0.300`) so all 10 aircraft hover OGE in `[0.514, 0.625]` and `+24%` HEMS in `[0.614, 0.744]`.
5. **Scale-Invariant Hazards & Warnings (`sim.gd`):** Applied low-G mast bumping to all 2-blade teetering rotors (`r22`, `r44`, `r66`, `ah1` via `blades == 2`), added `94%` Western turbine low-RPM warning (`88%` Soviet, `97%` piston), scaled VRS buffet arm to `0.07 * R`, and scaled wheel rolling drag to `0.5 * K3`.

![10-Helicopter Weight & Physics Scaling Audit](docs/charts/fleet_physics_scaling.png)

| ID | Short | System | Blades | Mass (kg) | `R` (m) | `DL` (kg/m²) | `CollOGE` (Pre → **Post**) | `CollHEMS` +24% (Pre → **Post**) | `P_avail` Net (kW, `P_av/P_hems`) | Target Nr | `quick()` Idle Peak / Min Nr % (Pre → **Post**) |
| :--- | :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `r22` | R22 | `piston` | 2 | 610 | 3.835 | 13.20 | 0.5365 | 0.6474 | 128.0 → **115.7** (`1.23×`) | 102% | 102.00 / 100.08 → **102.00 / 100.46** |
| `r44` | R44 | `piston` | 2 | 1,100 | 5.030 | 13.84 | 0.5392 | 0.6502 | 170.4 (`0.99×`) | 102% | 102.00 / 100.14 → **102.00 / 100.14** |
| `r66` | R66 | `west_single` | 2 | 1,225 | 5.030 | 15.41 | 0.5718 | 0.6899 | 225.0 (`1.16×`) | 100% | 101.68 / 99.47 → **100.04 / 99.97** |
| `bell407` | B407 | `west_single` | 4 | 2,250 | 5.335 | 25.16 | 0.5140 | 0.6135 | 620.0 (`1.30×`) | 100% | 102.01 / 99.39 → **100.11 / 99.97** |
| `h135` | H135 | `west_twin` | 4 | 2,850 | 5.200 | 33.55 | 0.6664 → **0.5910** | 0.7950 → **0.7050** | 940.0 (`1.41×`) | 100% | 104.45 / 97.87 → **100.01 / 100.00** |
| `mi8` | Mi-8 | `soviet_twin` | 5 | 10,500 | 10.645 | 29.49 | 0.5482 | 0.6542 | 2900.0 → **3280.0** (`1.37×`) | 95% | 97.63 / 94.14 → **95.00 / 95.00** |
| `mi24` | Mi-24 | `soviet_twin` | 5 | 10,800 | 8.650 | 45.95 | 0.7330 → **0.6212** | 0.8728 → **0.7396** | 3300.0 (`1.18×`) | 95% | 100.17 / 92.43 → **95.00 / 95.00** |
| `mi35` | Mi-35 | `soviet_twin` | 5 | 11,100 | 8.650 | 47.22 | 0.7230 → **0.6249** | 0.8603 → **0.7437** | 3600.0 (`1.24×`) | 95% | 100.91 / 91.85 → **95.00 / 95.00** |
| `ah64` | AH-64 | `west_twin` | 4 | 8,400 | 7.315 | 49.97 | 0.7357 → **0.6008** | 0.8748 → **0.7145** | 2820.0 (`1.23×`) | 100% | 105.06 / 97.40 → **100.00 / 100.00** |
| `ah1` | AH-1W | `west_twin` | 2 | 6,100 | 7.315 | 36.29 | 0.5885 | 0.7018 | 2520.0 (`1.72×`) | 100% | 105.10 / 97.48 → **100.01 / 100.00** |

*Full parameter tables, drop-test contact metrics, autorotation, tail-rotor-out yaw spin, and Godot 4.4.1 verification details are recorded in [`docs/PHYSICS_AUDIT.md`](docs/PHYSICS_AUDIT.md).*

---

## 2. 10-Helicopter RL & Baseline Evaluation (`fleet_benchmark.json`)

Every trained `assist` (`lev_scale=1.0`) and `real` (`lev_scale=0.0`) model was trained with the 2-stage curriculum (`350,000` Stage 1 steps + `400,000` Stage 2 steps in [`train.py`](train.py)) and evaluated across `10` deterministic `20.0 s` (`600`-step) episodes (`base_seed=100`) alongside `Random`, `Hands-Off`, `Naive (P-only)`, and `Cascaded PID` in both regimes ([`docs/data/fleet_benchmark.json`](docs/data/fleet_benchmark.json)).

![10-Helicopter Unassisted Hover Benchmark](docs/charts/fleet_comparison.png)

### 2.1 Unassisted Real Physics (`lev_scale = 0.0` — 10 Aircraft × 6 Pilots)

| Aircraft | Pilot | Survive | Reward | RMSE | PeakTilt | Jitter | Most Common End |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| `r22` | Random | 7.48s | 281.6 | 10.74m | 14.3° | 1.553 | Out of bounds (10/10) |
| `r22` | Hands-Off | 7.85s | 406.0 | 11.50m | 5.7° | 0.000 | Out of bounds (10/10) |
| `r22` | Naive (P-only) | 7.23s | 391.5 | 6.83m | 62.9° | 0.017 | Hard landing (4/10) |
| `r22` | PID | 20.00s | 1629.7 | 3.28m | 13.6° | 0.010 | Survived 20s (10/10) |
| `r22` | **PPO (S1 assist)** | 20.00s | 2346.8 | 0.43m | 5.1° | 0.008 | Survived 20s (10/10) |
| `r22` | **PPO (S2 real)** | 20.00s | 2359.0 | 0.31m | 5.8° | 0.286 | Survived 20s (10/10) |
| `r44` | Random | 8.19s | 327.0 | 10.13m | 15.0° | 1.557 | Out of bounds (10/10) |
| `r44` | Hands-Off | 7.98s | 415.4 | 11.49m | 5.8° | 0.000 | Out of bounds (10/10) |
| `r44` | Naive (P-only) | 7.34s | 402.0 | 6.55m | 55.5° | 0.017 | Out of bounds (5/10) |
| `r44` | PID | 20.00s | 1499.8 | 4.46m | 14.3° | 0.011 | Survived 20s (10/10) |
| `r44` | **PPO (S1 assist)** | 20.00s | 2346.8 | 0.43m | 5.2° | 0.129 | Survived 20s (10/10) |
| `r44` | **PPO (S2 real)** | 20.00s | 2351.9 | 0.28m | 6.2° | 0.346 | Survived 20s (10/10) |
| `r66` | Random | 5.19s | 176.6 | 8.11m | 13.4° | 1.546 | Ground strike (7/10) |
| `r66` | Hands-Off | 7.94s | 412.3 | 11.50m | 5.8° | 0.000 | Out of bounds (10/10) |
| `r66` | Naive (P-only) | 7.31s | 400.0 | 6.52m | 56.3° | 0.016 | Out of bounds (5/10) |
| `r66` | PID | 20.00s | 1519.8 | 4.26m | 14.3° | 0.010 | Survived 20s (10/10) |
| `r66` | **PPO (S1 assist)** | 20.00s | 2357.8 | 0.30m | 5.5° | 0.330 | Survived 20s (10/10) |
| `r66` | **PPO (S2 real)** | 20.00s | 2373.2 | 0.29m | 6.4° | 0.100 | Survived 20s (10/10) |
| `bell407` | Random | 6.67s | 242.0 | 10.44m | 16.0° | 1.573 | Out of bounds (10/10) |
| `bell407` | Hands-Off | 8.04s | 418.9 | 11.51m | 5.8° | 0.000 | Out of bounds (10/10) |
| `bell407` | Naive (P-only) | 7.39s | 405.4 | 6.53m | 54.4° | 0.017 | Out of bounds (5/10) |
| `bell407` | PID | 20.00s | 1467.2 | 4.79m | 14.4° | 0.011 | Survived 20s (10/10) |
| `bell407` | **PPO (S1 assist)** | 20.00s | 2360.5 | 0.37m | 5.2° | 0.075 | Survived 20s (10/10) |
| `bell407` | **PPO (S2 real)** | 20.00s | 2365.2 | 0.27m | 6.2° | 0.241 | Survived 20s (10/10) |
| `h135` | Random | 4.07s | 146.3 | 5.34m | 9.1° | 1.552 | Hard landing (4/10) |
| `h135` | Hands-Off | 7.98s | 415.2 | 11.49m | 5.8° | 0.000 | Out of bounds (10/10) |
| `h135` | Naive (P-only) | 7.42s | 406.8 | 6.51m | 53.1° | 0.016 | Out of bounds (5/10) |
| `h135` | PID | 20.00s | 1466.1 | 4.85m | 14.2° | 0.011 | Survived 20s (10/10) |
| `h135` | **PPO (S1 assist)** | 20.00s | 2351.1 | 0.41m | 5.2° | 0.012 | Survived 20s (10/10) |
| `h135` | **PPO (S2 real)** | 20.00s | 2351.8 | 0.29m | 5.6° | 0.371 | Survived 20s (10/10) |
| `mi8` | Random | 8.17s | 314.1 | 10.82m | 10.3° | 1.562 | Out of bounds (10/10) |
| `mi8` | Hands-Off | 9.11s | 538.4 | 10.71m | 6.3° | 0.000 | Out of bounds (9/10) |
| `mi8` | Naive (P-only) | 8.38s | 456.2 | 6.74m | 59.4° | 0.016 | Hard landing (6/10) |
| `mi8` | PID | 19.83s | 1226.1 | 9.03m | 15.5° | 0.012 | Survived 20s (9/10) |
| `mi8` | **PPO (S1 assist)** | 20.00s | 2344.0 | 0.43m | 5.3° | 0.279 | Survived 20s (10/10) |
| `mi8` | **PPO (S2 real)** | 20.00s | 2355.9 | 0.34m | 5.6° | 0.236 | Survived 20s (10/10) |
| `mi24` | Random | 3.51s | 120.8 | 4.84m | 7.7° | 1.550 | Ground strike (9/10) |
| `mi24` | Hands-Off | 9.01s | 497.6 | 11.53m | 6.1° | 0.000 | Out of bounds (9/10) |
| `mi24` | Naive (P-only) | 7.93s | 433.6 | 6.60m | 62.1° | 0.016 | Hard landing (4/10) |
| `mi24` | PID | 20.00s | 1308.6 | 6.99m | 15.6° | 0.012 | Survived 20s (10/10) |
| `mi24` | **PPO (S1 assist)** | 20.00s | 2341.4 | 0.43m | 5.2° | 0.284 | Survived 20s (10/10) |
| `mi24` | **PPO (S2 real)** | 20.00s | 2361.2 | 0.33m | 5.4° | 0.221 | Survived 20s (10/10) |
| `mi35` | Random | 3.47s | 129.1 | 4.29m | 7.5° | 1.557 | Ground strike (9/10) |
| `mi35` | Hands-Off | 8.75s | 467.9 | 11.61m | 6.1° | 0.000 | Out of bounds (10/10) |
| `mi35` | Naive (P-only) | 7.83s | 428.3 | 6.59m | 62.0° | 0.016 | Hard landing (4/10) |
| `mi35` | PID | 20.00s | 1329.2 | 6.54m | 15.5° | 0.012 | Survived 20s (10/10) |
| `mi35` | **PPO (S1 assist)** | 20.00s | 2335.3 | 0.50m | 5.2° | 0.224 | Survived 20s (10/10) |
| `mi35` | **PPO (S2 real)** | 20.00s | 2353.9 | 0.30m | 5.6° | 0.362 | Survived 20s (10/10) |
| `ah64` | Random | 4.09s | 146.4 | 5.57m | 9.5° | 1.562 | Ground strike (9/10) |
| `ah64` | Hands-Off | 8.17s | 428.5 | 11.52m | 5.9° | 0.000 | Out of bounds (10/10) |
| `ah64` | Naive (P-only) | 7.46s | 410.8 | 6.35m | 55.4° | 0.016 | Hard landing (5/10) |
| `ah64` | PID | 20.00s | 1421.8 | 5.28m | 14.8° | 0.011 | Survived 20s (10/10) |
| `ah64` | **PPO (S1 assist)** | 20.00s | 2351.2 | 0.39m | 5.2° | 0.262 | Survived 20s (10/10) |
| `ah64` | **PPO (S2 real)** | 20.00s | 2365.3 | 0.30m | 5.7° | 0.157 | Survived 20s (10/10) |
| `ah1` | Random | 4.88s | 159.9 | 7.43m | 11.6° | 1.565 | Ground strike (6/10) |
| `ah1` | Hands-Off | 7.99s | 416.2 | 11.50m | 5.8° | 0.000 | Out of bounds (10/10) |
| `ah1` | Naive (P-only) | 7.31s | 401.0 | 6.49m | 55.4° | 0.017 | Out of bounds (5/10) |
| `ah1` | PID | 20.00s | 1495.0 | 4.50m | 14.3° | 0.011 | Survived 20s (10/10) |
| `ah1` | **PPO (S1 assist)** | 20.00s | 2339.4 | 0.43m | 5.2° | 0.162 | Survived 20s (10/10) |
| `ah1` | **PPO (S2 real)** | 20.00s | 2360.0 | 0.29m | 5.7° | 0.310 | Survived 20s (10/10) |

### 2.2 Godot Assisted Physics (`lev_scale = 1.0` — 10 Aircraft × 6 Pilots)

| Aircraft | Pilot | Survive | Reward | RMSE | PeakTilt | Jitter | Most Common End |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| `r22` | Random | 8.89s | 339.1 | 9.92m | 10.0° | 1.564 | Out of bounds (6/10) |
| `r22` | Hands-Off | 13.24s | 752.6 | 13.39m | 5.4° | 0.000 | Out of bounds (10/10) |
| `r22` | Naive (P-only) | 10.33s | 555.9 | 8.91m | 64.2° | 0.017 | Tail rotor / tail bumper strike (4/10) |
| `r22` | PID | 20.00s | 2031.7 | 1.49m | 6.0° | 0.005 | Survived 20s (10/10) |
| `r22` | **PPO (S1 assist)** | 20.00s | 2346.6 | 0.43m | 5.1° | 0.007 | Survived 20s (10/10) |
| `r22` | **PPO (S2 real)** | 20.00s | 2359.1 | 0.31m | 5.8° | 0.286 | Survived 20s (10/10) |
| `r44` | Random | 8.79s | 334.8 | 10.53m | 8.1° | 1.563 | Out of bounds (6/10) |
| `r44` | Hands-Off | 13.77s | 801.8 | 13.27m | 5.4° | 0.000 | Out of bounds (9/10) |
| `r44` | Naive (P-only) | 10.50s | 578.1 | 8.91m | 59.4° | 0.016 | Out of bounds (4/10) |
| `r44` | PID | 20.00s | 1952.7 | 1.81m | 6.7° | 0.005 | Survived 20s (10/10) |
| `r44` | **PPO (S1 assist)** | 20.00s | 2346.8 | 0.43m | 5.2° | 0.127 | Survived 20s (10/10) |
| `r44` | **PPO (S2 real)** | 20.00s | 2351.9 | 0.28m | 6.1° | 0.346 | Survived 20s (10/10) |
| `r66` | Random | 5.78s | 241.7 | 6.73m | 7.2° | 1.553 | Ground strike (9/10) |
| `r66` | Hands-Off | 13.73s | 798.1 | 13.33m | 5.4° | 0.000 | Out of bounds (9/10) |
| `r66` | Naive (P-only) | 10.81s | 586.4 | 9.27m | 60.4° | 0.016 | Tail rotor / tail bumper strike (4/10) |
| `r66` | PID | 20.00s | 1969.2 | 1.74m | 6.5° | 0.005 | Survived 20s (10/10) |
| `r66` | **PPO (S1 assist)** | 20.00s | 2357.6 | 0.30m | 5.5° | 0.334 | Survived 20s (10/10) |
| `r66` | **PPO (S2 real)** | 20.00s | 2373.5 | 0.29m | 6.2° | 0.099 | Survived 20s (10/10) |
| `bell407` | Random | 10.89s | 444.0 | 11.83m | 8.3° | 1.557 | Out of bounds (10/10) |
| `bell407` | Hands-Off | 13.35s | 774.2 | 13.16m | 5.5° | 0.000 | Out of bounds (9/10) |
| `bell407` | Naive (P-only) | 10.37s | 570.9 | 9.01m | 56.8° | 0.016 | Out of bounds (5/10) |
| `bell407` | PID | 20.00s | 1899.0 | 2.04m | 7.4° | 0.006 | Survived 20s (10/10) |
| `bell407` | **PPO (S1 assist)** | 20.00s | 2360.5 | 0.37m | 5.2° | 0.077 | Survived 20s (10/10) |
| `bell407` | **PPO (S2 real)** | 20.00s | 2365.4 | 0.27m | 6.1° | 0.241 | Survived 20s (10/10) |
| `h135` | Random | 4.17s | 173.0 | 4.60m | 6.7° | 1.561 | Ground strike (9/10) |
| `h135` | Hands-Off | 13.33s | 771.9 | 13.22m | 5.5° | 0.000 | Out of bounds (9/10) |
| `h135` | Naive (P-only) | 10.62s | 581.9 | 9.16m | 56.8° | 0.015 | Out of bounds (4/10) |
| `h135` | PID | 20.00s | 1898.7 | 2.05m | 7.3° | 0.006 | Survived 20s (10/10) |
| `h135` | **PPO (S1 assist)** | 20.00s | 2351.3 | 0.41m | 5.2° | 0.013 | Survived 20s (10/10) |
| `h135` | **PPO (S2 real)** | 20.00s | 2351.9 | 0.29m | 5.5° | 0.371 | Survived 20s (10/10) |
| `mi8` | Random | 10.61s | 436.5 | 11.46m | 6.7° | 1.565 | Out of bounds (7/10) |
| `mi8` | Hands-Off | 13.30s | 825.5 | 12.17m | 5.7° | 0.000 | Out of bounds (8/10) |
| `mi8` | Naive (P-only) | 10.14s | 587.1 | 8.24m | 36.8° | 0.014 | Out of bounds (8/10) |
| `mi8` | PID | 20.00s | 1582.4 | 4.12m | 9.2° | 0.009 | Survived 20s (10/10) |
| `mi8` | **PPO (S1 assist)** | 20.00s | 2344.7 | 0.42m | 5.2° | 0.279 | Survived 20s (10/10) |
| `mi8` | **PPO (S2 real)** | 20.00s | 2356.2 | 0.34m | 5.5° | 0.238 | Survived 20s (10/10) |
| `mi24` | Random | 3.81s | 148.2 | 4.41m | 6.6° | 1.566 | Ground strike (6/10) |
| `mi24` | Hands-Off | 12.60s | 743.3 | 12.37m | 5.6° | 0.000 | Out of bounds (9/10) |
| `mi24` | Naive (P-only) | 9.85s | 559.7 | 8.37m | 43.8° | 0.014 | Out of bounds (7/10) |
| `mi24` | PID | 20.00s | 1646.7 | 3.51m | 9.7° | 0.008 | Survived 20s (10/10) |
| `mi24` | **PPO (S1 assist)** | 20.00s | 2342.0 | 0.43m | 5.2° | 0.283 | Survived 20s (10/10) |
| `mi24` | **PPO (S2 real)** | 20.00s | 2361.5 | 0.32m | 5.3° | 0.220 | Survived 20s (10/10) |
| `mi35` | Random | 3.49s | 124.1 | 4.52m | 7.0° | 1.556 | Ground strike (7/10) |
| `mi35` | Hands-Off | 12.52s | 732.4 | 12.48m | 5.6° | 0.000 | Out of bounds (9/10) |
| `mi35` | Naive (P-only) | 9.74s | 554.0 | 8.26m | 44.6° | 0.014 | Out of bounds (7/10) |
| `mi35` | PID | 20.00s | 1675.9 | 3.30m | 9.7° | 0.008 | Survived 20s (10/10) |
| `mi35` | **PPO (S1 assist)** | 20.00s | 2335.7 | 0.49m | 5.2° | 0.228 | Survived 20s (10/10) |
| `mi35` | **PPO (S2 real)** | 20.00s | 2353.9 | 0.30m | 5.5° | 0.363 | Survived 20s (10/10) |
| `ah64` | Random | 4.42s | 154.6 | 5.75m | 7.5° | 1.553 | Ground strike (4/10) |
| `ah64` | Hands-Off | 12.36s | 710.4 | 12.84m | 5.5° | 0.000 | Out of bounds (9/10) |
| `ah64` | Naive (P-only) | 9.62s | 540.9 | 8.24m | 48.5° | 0.015 | Out of bounds (5/10) |
| `ah64` | PID | 20.00s | 1782.5 | 2.62m | 9.1° | 0.007 | Survived 20s (10/10) |
| `ah64` | **PPO (S1 assist)** | 20.00s | 2351.5 | 0.39m | 5.2° | 0.262 | Survived 20s (10/10) |
| `ah64` | **PPO (S2 real)** | 20.00s | 2365.5 | 0.30m | 5.7° | 0.157 | Survived 20s (10/10) |
| `ah1` | Random | 4.52s | 164.0 | 5.70m | 7.7° | 1.546 | Ground strike (9/10) |
| `ah1` | Hands-Off | 12.27s | 700.2 | 13.03m | 5.5° | 0.000 | Out of bounds (9/10) |
| `ah1` | Naive (P-only) | 9.56s | 530.7 | 8.46m | 54.9° | 0.016 | Out of bounds (4/10) |
| `ah1` | PID | 20.00s | 1860.7 | 2.18m | 8.4° | 0.006 | Survived 20s (10/10) |
| `ah1` | **PPO (S1 assist)** | 20.00s | 2339.7 | 0.43m | 5.2° | 0.163 | Survived 20s (10/10) |
| `ah1` | **PPO (S2 real)** | 20.00s | 2360.0 | 0.29m | 5.7° | 0.311 | Survived 20s (10/10) |

---

## 3. 10-Helicopter Stress & Generalization Matrix (`fleet_benchmark.json`)

![10-Helicopter Stress & Generalization Matrix](docs/charts/fleet_stress_matrix.png)

Reward (`RMSE`, plus survival/tilt where below `20.00s` or `> 10°`) across `10` episodes/cell (`base_seed=100`):

| Aircraft | Assist (`lev=1.0`) PPO S1 | Real (`lev=0.0`) PPO S2 | 10 m/s Wind (`lev=0.0`) PPO S1 | 10 m/s Wind (`lev=0.0`) PPO S2 | 10 m/s Wind (`lev=0.0`) PID | Gyro Fail (`blind`, `lev=0.0`) PPO S1 | Gyro Fail (`blind`, `lev=0.0`) PPO S2 | Gyro Fail (`blind`, `lev=0.0`) PID |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `r22` | 2346.6 (`0.43m`) | 2359.0 (`0.31m`) | 1967.3 (`1.83m`) | **2251.5 (`0.77m`)** | 1658.9 (`3.12m`) | **2311.6 (`0.44m`)** | 2283.6 (`0.32m`, 20.00s, 7.6°) | 1730.4 (`2.46m`) |
| `r44` | 2346.8 (`0.43m`) | 2351.9 (`0.28m`) | 2015.0 (`1.63m`) | **2275.2 (`0.66m`)** | 1535.3 (`4.22m`) | **2318.7 (`0.36m`)** | 2248.1 (`0.34m`, 20.00s, 11.9°) | 1588.0 (`3.24m`) |
| `r66` | 2357.6 (`0.30m`) | 2373.2 (`0.29m`) | 2275.5 (`0.69m`) | **2336.0 (`0.48m`)** | 1553.0 (`4.04m`) | **2275.3 (`0.32m`)** | 2136.0 (`1.25m`, 19.65s, 19.0°) | 1613.2 (`3.07m`) |
| `bell407` | 2360.5 (`0.37m`) | 2365.2 (`0.27m`) | 2176.9 (`1.08m`) | **2321.0 (`0.53m`)** | 1501.9 (`4.52m`) | **2314.3 (`0.37m`)** | 874.8 (`5.81m`, 13.21s, 54.6°) | 1545.5 (`3.56m`) |
| `h135` | 2351.3 (`0.41m`) | 2351.8 (`0.29m`) | 2143.7 (`1.17m`) | **2310.3 (`0.52m`)** | 1498.6 (`4.59m`) | **2318.5 (`0.40m`)** | 1203.2 (`5.00m`, 16.96s, 68.5°) | 1540.9 (`3.66m`) |
| `mi8` | 2344.7 (`0.42m`) | 2355.9 (`0.34m`) | 2229.8 (`0.87m`) | **2298.5 (`0.63m`)** | 1276.3 (`8.63m`) | **2309.5 (`0.42m`)** | 1587.7 (`4.96m`, 18.47s, 43.4°) | 1250.3 (`7.76m`) |
| `mi24` | 2342.0 (`0.43m`) | 2361.2 (`0.33m`) | 2258.0 (`0.79m`) | **2339.1 (`0.46m`)** | 1332.7 (`6.81m`) | **2310.7 (`0.40m`)** | 1837.7 (`2.18m`, 19.02s, 28.0°) | 1328.0 (`5.92m`) |
| `mi35` | 2335.7 (`0.49m`) | 2353.9 (`0.30m`) | 2294.1 (`0.67m`) | **2344.3 (`0.37m`)** | 1352.6 (`6.36m`) | **2301.0 (`0.43m`)** | 1262.1 (`3.38m`, 16.14s, 48.8°) | 1355.3 (`5.50m`) |
| `ah64` | 2351.5 (`0.39m`) | 2365.3 (`0.30m`) | 2278.1 (`0.72m`) | **2338.6 (`0.46m`)** | 1447.9 (`5.05m`) | **2287.4 (`0.41m`)** | 2247.4 (`0.45m`, 20.00s, 11.5°) | 1479.1 (`4.12m`) |
| `ah1` | 2339.7 (`0.43m`) | 2360.0 (`0.29m`) | 2283.0 (`0.69m`) | **2346.9 (`0.37m`)** | 1518.1 (`4.35m`) | **2300.2 (`0.43m`)** | 2258.5 (`0.42m`, 20.00s, 8.4°) | 1582.9 (`3.26m`) |

**Zero-Shot R44 → Mi-8 Transfer (`lev_scale=0.0`, `base_seed=100`):**
- `R44 PPO (S1 Assist) -> Mi-8`: `20.00s`, `1680.7` reward, `3.79m` RMSE, `6.4°` peak tilt, `0.017` jitter, `Survived 20s (10/10)`
- `R44 PPO (S2 Real) -> Mi-8`: `17.91s`, `1495.4` reward, `3.85m` RMSE, `28.3°` peak tilt, `0.058` jitter, `Survived 20s (6/10)`

---

## 4. R44 Knowledge & Panic Matrix (6 Pilots × 5 Scenarios × 10 Episodes = 300 Flights)

![Knowledge & Panic Matrix](docs/charts/panic_matrix.png)

Recorded on post-R1 physics in [`docs/data/panic_matrix.json`](docs/data/panic_matrix.json) (`base_seed=200`, `10` episodes/cell):

| Pilot | R44 Assist (`lev=1.0`) | R44 Real (`lev=0.0`) | 10 m/s Wind (`lev=0.0`) | Gyro Failure (`blind`) | Mi-8 Transfer (`lev=0.0`) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Random** | 253.8 (6.83s, `10.24m`, 9.1°, jit 1.559, Out of bounds (7/10)) | 243.8 (7.00s, `10.79m`, 14.6°, jit 1.567, Out of bounds (9/10)) | 243.7 (7.36s, `11.61m`, 14.7°, jit 1.557, Out of bounds (10/10)) | 255.3 (7.54s, `10.80m`, 14.1°, jit 1.554, Out of bounds (9/10)) | 269.2 (7.43s, `11.48m`, 10.3°, jit 1.549, Out of bounds (10/10)) |
| **Naive (P-only)** | 558.2 (9.89s, `8.22m`, 52.0°, jit 0.016, Out of bounds (5/10)) | 383.8 (7.10s, `6.67m`, 64.2°, jit 0.016, Out of bounds (3/10)) | 374.9 (7.17s, `6.64m`, 58.8°, jit 0.017, Out of bounds (5/10)) | 383.8 (7.10s, `6.67m`, 64.2°, jit 0.016, Out of bounds (3/10)) | 383.8 (7.60s, `7.34m`, 65.7°, jit 0.016, Out of bounds (3/10)) |
| **PID** | 1971.1 (20.00s, `1.75m`, 6.3°, jit 0.005, Survived 20s (10/10)) | 1514.3 (20.00s, `4.25m`, 14.4°, jit 0.011, Survived 20s (10/10)) | 1506.4 (20.00s, `4.13m`, 14.1°, jit 0.011, Survived 20s (10/10)) | 1587.2 (20.00s, `3.17m`, 15.9°, jit 0.013, Survived 20s (10/10)) | 1174.2 (19.81s, `9.65m`, 15.8°, jit 0.013, Survived 20s (9/10)) |
| **PPO (Blind-Trained)** | 1676.6 (20.00s, `2.07m`, 20.3°, jit 0.180, Survived 20s (10/10)) | 1475.2 (20.00s, `2.76m`, 25.4°, jit 0.166, Survived 20s (10/10)) | 1470.9 (20.00s, `3.09m`, 32.9°, jit 0.157, Survived 20s (10/10)) | **2342.5** (20.00s, `0.25m`, 5.8°, jit 0.296, Survived 20s (10/10)) | 335.5 (9.45s, `9.38m`, 52.9°, jit 0.065, Out of bounds (5/10)) |
| **PPO (S1 Assist)** | **2362.1** (20.00s, `0.35m`, 5.1°, jit 0.125, Survived 20s (10/10)) | **2362.1** (20.00s, `0.35m`, 5.1°, jit 0.125, Survived 20s (10/10)) | 2021.2 (20.00s, `1.60m`, 5.2°, jit 0.010, Survived 20s (10/10)) | 2325.4 (20.00s, `0.32m`, 5.9°, jit 0.221, Survived 20s (10/10)) | **1691.4** (20.00s, `3.74m`, 6.8°, jit 0.017, Survived 20s (10/10)) |
| **PPO (S2 Real)** | 2356.3 (20.00s, `0.27m`, 5.4°, jit 0.345, Survived 20s (10/10)) | 2356.4 (20.00s, `0.27m`, 5.5°, jit 0.345, Survived 20s (10/10)) | **2275.6** (20.00s, `0.66m`, 5.4°, jit 0.336, Survived 20s (10/10)) | 2260.7 (20.00s, `0.31m`, 10.8°, jit 0.193, Survived 20s (10/10)) | 1428.2 (17.42s, `4.23m`, 26.9°, jit 0.059, Survived 20s (5/10)) |

---

## 5. Key Empirical Findings

1. **Unified Scaling Enables Single-Recipe Fleet Convergence:** After fixing turbine flat-pitch idle equilibrium, anti-windup, collective throw (`h135`, `mi24`, `mi35`, `ah64`), and `r22`/`mi8` power ratings, every helicopter across the `18.2×` mass range (`610–11,100 kg`) converged to `20.00 s` (`10/10`) survival in both `assist` (`lev=1.0`) and `real` (`lev=0.0`) regimes using the same `350k + 400k` PPO curriculum.
2. **PPO Precision vs. Classical PID Smoothness (`lev=0.0`):** Across all 10 helicopters on unassisted `lev=0.0` physics, `PPO (S2 real)` achieved `2,351.8–2,373.2` reward (mean `2,359.7`) and `0.27–0.34 m` RMSE (mean `0.30 m`, ~18× tighter than `PID`'s `3.28–9.03 m`, mean `5.40 m`) with `5.4°–6.4°` peak tilt (vs `PID`'s `13.6°–15.6°`). `PID` maintained much lower stick activity (`0.010–0.012` jitter vs `0.100–0.371` for `PPO (S2 real)`), while `Hands-Off` (`7.85–9.11 s`) and `Naive (P-only)` (`7.23–8.38 s`, `53.1°–62.9°` PIO tilt) failed on every aircraft.
3. **Wind Rejection vs. Gyro-Failure Generalization Across the Fleet:** Under an unseen `10 m/s` crosswind (`lev=0.0`), `PPO (S2 real)` dominated all 10 helicopters (`20.00 s`, `2,251.5–2,346.9` reward, `0.37–0.77 m` RMSE vs `PPO (S1 assist)` `0.67–1.83 m` and `PID` `3.12–8.63 m`). Under `Gyro Failure (blind_rates, lev=0.0)`, however, `PPO (S1 assist)` stayed `10/10` (`20.00 s`, `2,275.3–2,318.7` reward, `0.32–0.44 m` RMSE) across all 10 airframes, whereas `PPO (S2 real)` relied heavily on live angular rate feedback—dropping to `13.21 s` (`0/10`, `5.81 m`, `54.6°`) on `bell407`, `16.96 s` (`0/10`, `5.00 m`, `68.5°`) on `h135`, and `16.14 s` (`1/10`, `3.38 m`, `48.8°`) on `mi35`.
4. **Untrained-Channel Instability (`ppo_r44_blind`):** `PPO (Blind-Trained)` dominated `Gyro Failure` (`2,342.5` reward, `0.25 m` RMSE, `5.8°` tilt). When spin rates were reconnected, signals fed into untrained input weights caused large attitude oscillations (`20.3°` tilt / `2.07 m` RMSE on `r44_assist`; `25.4°` / `2.76 m` on `r44_real`; `32.9°` / `3.09 m` on `r44_storm`) and immediate failure on `mi8_transfer` (`9.45 s`, `335.5` reward, `52.9°` tilt, `Out of bounds (5/10)`).
5. **Dynamics Overfitting on Zero-Shot Transfer (`R44 → Mi-8`):** Fine-tuning `R44 PPO (S2 Real)` on `lev=0.0` tightened R44 hover (`0.27 m` vs `0.35 m`) and `10 m/s` wind rejection (`0.66 m` vs `1.60 m`), yet degraded zero-shot transfer to the `10.5`-ton clockwise-rotor `Mi-8` (`1,495.4` reward, `17.91 s`, `28.3°` tilt, `6/10` at `base_seed=100`; `1,428.2`, `17.42 s`, `26.9°`, `5/10` at `base_seed=200`) relative to `R44 PPO (S1 Assist)` (`1,680.7–1,691.4` reward, `20.00 s`, `6.4°–6.8°` tilt, `10/10`).

---

## 6. Directory Layout

```text
rl/
├── README.md                 # Full 10-helicopter review presentation (this file)
├── RL_PLAN.md                # Phased project roadmap & milestones
├── sim.py                    # 10-helicopter 1:1 Python mirror of native/scripts/sim.gd
├── env.py                    # HeliHoverEnv Gymnasium environment (30 Hz, 19-D obs)
├── baselines.py              # Random, Hands-Off, Naive (P-only), Cascaded PID
├── train.py                  # 2-stage PPO curriculum trainer (assist -> real)
├── eval_pilot.py             # Deterministic multi-aircraft benchmark evaluator
├── experiments.py            # Fleet benchmark, stress matrix & chart generator
├── bridge.py                 # 30 Hz local UDP AI bridge for Godot 4
├── launch_godot_ai.py        # One-command Godot 4 + AI bridge launcher
├── docs/
│   ├── PHYSICS_AUDIT.md      # 10-helicopter weight & physics scaling audit
│   ├── charts/               # Generated benchmark & audit PNG figures
│   └── data/                 # Raw JSON benchmark outputs (fleet_benchmark, panic_matrix)
├── models/
│   └── <aircraft_id>/        # Per-helicopter PPO .zip + _vecnorm.pkl checkpoints (10 folders)
└── tests/                    # 98 parity & Gymnasium verification tests
```

---

## 7. Reproducible Quickstart & Commands

```powershell
# 1. Create isolated Python 3.12 environment and install dependencies
py -3.12 -m venv rl\.venv
rl\.venv\Scripts\python.exe -m pip install torch --index-url https://download.pytorch.org/whl/cpu
rl\.venv\Scripts\python.exe -m pip install -r rl\requirements.txt

# 2. Run 10-helicopter parity & Gymnasium test suite (98 tests)
rl\.venv\Scripts\python.exe -m pytest -v rl/tests/

# 3. Run Godot 4.4.1 headless simulator verification tools
& "C:\Users\Yar\Desktop\BF6 Portal\Godot_v4.4.1-stable_win64.exe" --headless --path native -s tools/test_sim.gd | Out-String
& "C:\Users\Yar\Desktop\BF6 Portal\Godot_v4.4.1-stable_win64.exe" --headless --path native -s tools/test_fleet.gd | Out-String
& "C:\Users\Yar\Desktop\BF6 Portal\Godot_v4.4.1-stable_win64.exe" --headless --path native -s tools/test_recorder.gd | Out-String
& "C:\Users\Yar\Desktop\BF6 Portal\Godot_v4.4.1-stable_win64.exe" --headless --path native -s tools/test_missions.gd | Out-String

# 4. Evaluate saved models & baselines (any --air ID or --air all)
rl\.venv\Scripts\python.exe -m rl.eval_pilot --pilot all --air r44 --lev 0.0 --episodes 10
rl\.venv\Scripts\python.exe -m rl.eval_pilot --pilot all --air mi8 --lev 0.0 --episodes 10
rl\.venv\Scripts\python.exe -m rl.eval_pilot --pilot all --air all --lev 0.0 --json rl/runs/eval_real.json

# 5. Reproduce the R44 Panic Matrix & 10-Helicopter Fleet Benchmark + charts
rl\.venv\Scripts\python.exe -m rl.experiments --skip-train --all-suites
rl\.venv\Scripts\python.exe -m rl.experiments --only-fleet

# 6. Retrain PPO (single aircraft or all 10 helicopters) & view TensorBoard
rl\.venv\Scripts\python.exe -m rl.train --air r44
rl\.venv\Scripts\python.exe -m rl.train --air all --stage1-steps 350000 --stage2-steps 400000
rl\.venv\Scripts\tensorboard.exe --logdir rl/runs/tb --port 6006

# 7. Watch trained PPO / PID / Naive fly live in Godot 4.4+ (any --air)
rl\.venv\Scripts\python.exe -m rl.launch_godot_ai --air r44 --pilot ppo_real --lev 0.0
rl\.venv\Scripts\python.exe -m rl.launch_godot_ai --air mi8 --pilot ppo_real --lev 0.0
rl\.venv\Scripts\python.exe -m rl.launch_godot_ai --air ah64 --pilot ppo_real --lev 0.0
```
