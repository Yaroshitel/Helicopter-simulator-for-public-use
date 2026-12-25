# 10-Helicopter AI Pilot & Physics Benchmark (`rl/`)

Can an AI learn from scratch to hover **10 completely different helicopters**—from a tiny **610 kg two-seat trainer** (Robinson R22) up to a massive **11,100 kg armored gunship** (Mil Mi-35M)—using the exact same flight physics as our Godot 4 desktop simulator?

Yes! Every single one of the **10 helicopters** (`r22`, `r44`, `r66`, `bell407`, `h135`, `mi8`, `mi24`, `mi35`, `ah64`, `ah1`) now has:
1. A **verified, weight-accurate physics model** (audited and fixed before any AI training),
2. **Two trained AI pilots** (`assist` and `real` — **20 AI models total**, plus a sensor-blind R44 test pilot), and
3. A **live 3D playback bridge** so you can watch the AI fly inside Godot 4 and toggle control between Human and AI with a single key (`I`).

![Live PPO Hover in Godot 4.4.1](docs/charts/godot_ppo_live.png)

> **How to read this screenshot:** This is the trained AI flying live inside the Godot 4 simulator. The **green glowing ring** is the 3D hover target (it turns green when the helicopter stays within 1 meter of the center, amber if it drifts out). The bar at the top shows which pilot is flying (`PPO`), how far off-target it is (`Err`), and how level the helicopter is (`Tilt`).

---

## New Here? Plain-English Cheat Sheet (No Physics Degree Needed!)

If you aren't a physicist or ML engineer, here is everything you need to read every table and graph on this page:

### How the Hover Test Works
We spawn the helicopter **10 meters in the air** with a small random nudge (slightly off-center, slightly tilted, slightly drifting) and give the pilot **20 seconds** to recover and hold steady inside the target ring.
- **Score (`Reward`):** Every 1/30th of a second, the pilot earns up to **+4 points** for staying close to the ring, holding still, and keeping level—up to a perfect score of **2,400 points** over 20 seconds. Crashing or drifting too far away immediately ends the flight with a **-100 point penalty**.
- **Survive (`20.00s` max):** How many seconds the pilot stayed airborne and inside the safe zone before crashing or drifting away. **`20.00s (10/10)`** means it survived all 10 test flights cleanly.

### Everyday Meanings of Every Abbreviation

| Term / Symbol | Plain-English Meaning | What "Good" Looks Like |
| :--- | :--- | :--- |
| **Nr (%)** | **Main Rotor Speed** as a percentage of normal flying speed (like car engine RPM, except for the spinning blades overhead). If it drops too low, the blades stall and lose lift. | Stays locked near the helicopter's target (**95%** on Soviet helis, **100%** on Western turbines, **102%** on Robinson pistons). |
| **Ng (%)** | **Turbine Core Speed** — how fast the jet-turbine gas generator inside the engine is spinning (separate from the overhead rotor blades). | Smooth ~70% at idle on the pad; ramps up smoothly when you pull collective. |
| **DL (kg/m²)** | **Disk Loading** — helicopter weight divided by the circle area of its rotor blades. Light trainers have low DL (~13 kg/m²); heavy gunships pack a lot of weight onto smaller blades (~50 kg/m²). | Higher DL = heavier feel, faster sinking, more power needed to hover. |
| **CollOGE / CollHEMS** | **Collective Lever Position** (`0.0` = fully down, `1.0` = fully up) needed to hover high in open air (**OGE** = *Out of Ground Effect*, no ground cushion) or while carrying a heavy **+24% HEMS/cargo load**. | Ideally around **0.51–0.63** empty (and **< 0.75** loaded) so the pilot still has plenty of lever room left to climb. |
| **CW / CCW** | **Clockwise / Counter-Clockwise** rotor spin direction (seen from above). Russian helicopters (`Mi-8/24/35`) and the `H135` spin CW; US/Robinson helicopters spin CCW—so their anti-torque pedals work in opposite directions! | — |
| **lev_scale (`1.0` vs `0.0`)** | **Self-Leveling Assist.** `1.0` = *Assisted* mode (the helicopter gently tries to level itself upright, like training wheels for keyboard/mouse flying). `0.0` = *Real / Unassisted* mode (a real helicopter is naturally unstable—like balancing a broomstick on your hand!). | Good pilots survive **`lev_scale = 0.0`**. |
| **RMSE (m)** | **Average Distance Error** from the center of the hover ring (in meters). | **Smaller is better!** `0.30 m` = locked within 1 foot of the bullseye; `10 m` = drifting all over the sky. |
| **PeakTilt (°)** | **Steepest Tilt Angle** the helicopter leaned during the flight. | **Smaller is calmer!** `5–6°` = smooth & controlled; `50°+` = wild out-of-control wobbling (**PIO** = *Pilot-Induced Oscillation*). |
| **Jitter / Panic** | **How violently the pilot shakes the controls** from one frame to the next. | **Smaller is smoother.** `0.01` = silky smooth; `1.55` = random button mashing. |
| **Random / Hands-Off** | **Baseline dummy pilots:** *Random* mashes random controls; *Hands-Off* leaves the controls centered at hover trim without correcting drift. | Both drift away or crash in **3–9 seconds**. |
| **Naive (P-only)** | **Simple reflex controller:** pushes straight toward the target without checking how fast it's already moving. | Always overshoots and swings back-and-forth violently (`53°–66°` tilt) until it crashes! |
| **PID** | **Classic Engineering Autopilot** (*Proportional–Integral–Derivative*): hand-tuned math controller like a traditional drone flight controller. | Very smooth (`~0.01` jitter) and survives 20s, but drifts **3–9 m** off target. |
| **PPO (S1 Assist / S2 Real)** | **Our Reinforcement Learning AI** (*Proximal Policy Optimization*): a neural network that practiced hovering **750,000 times** through trial and error—first with training wheels (**Stage 1 Assist**, `lev=1.0`), then fine-tuned with training wheels removed (**Stage 2 Real**, `lev=0.0`). | Survives **20.00s (10/10)** on every helicopter and holds within **~0.30 m** of the ring! |
| **Gyro Failure (`blind`)** | **Broken Spin-Rate Sensor:** we unplug the AI's gyroscope (it can still see its tilt angle and position, just not how fast it is currently rotating). | Tests whether a pilot panics when a sensor fails mid-flight. |

---

## Highlights
- **100% Matching Python & Godot Physics:** [`sim.py`](sim.py) mirrors `native/scripts/sim.gd` and all 10 aircraft in `native/scripts/aircraft_db.gd` down to **≤ 0.04 millimeters** (`3.86e-5 m`) position difference and **≤ 0.0000004%** rotor speed difference against Godot 4.4.1 (**98/98 automated tests passing**).
- **20 Trained AI Pilots (`assist` + `real` for All 10 Helicopters):** Organized cleanly by helicopter in `rl/models/<aircraft>/`. **Every single one of the 20 models passed 10/10 flights (`20.00 s`)**, beating both dummy baselines and the classical PID autopilot by ~18× on hover precision.
- **Watch Them Fly Live in 3D:** [`bridge.py`](bridge.py) + [`launch_godot_ai.py`](launch_godot_ai.py) stream the AI's controls straight into Godot 4 (`I` toggles AI ON/OFF, `Tab` switches pilots, `K` drops into a 10 m hover test, `O` moves the target ring, `L` toggles training wheels ON/OFF).

---

## 1. Weight & Physics Audit — Do All 10 Helicopters Behave Like Their Weight?

Before teaching any AI to fly, we audited every helicopter across the **18.2× weight range** (`610 kg` Robinson R22 up to `11,100 kg` Mil Mi-35M) in [`docs/PHYSICS_AUDIT.md`](docs/PHYSICS_AUDIT.md). Core weight scaling (inertia, landing gear springs, body drag, tail rotor strength) was already solid, **but we caught and fixed 10 real bugs**:

1. **Turbine Startup RPM Spike (`sim.gd`):** Starting a turbine helicopter in "Quick Start" previously guessed `80%` engine power on flat blades, causing a sudden **+4.4% to +5.1% rotor overspeed jump** followed by a dip. Now the simulator solves the exact flat-pitch idle power mathematically—rotor speed stays rock-steady (`0.00%` wobble) from second zero.
2. **Smarter Turbine Governor (`sim.gd`):** Added anti-windup protection and lowered the flight-idle floor (`66% → 62%`) so the engine stops pushing excess power into an overspeeding rotor.
3. **Scaled Piston Mechanics (`sim.gd`):** The tiny 610 kg R22 previously inherited the heavier R44's starter motor, friction, and rotor brake (`2×` too strong for its size). All piston drive constants now scale cleanly with engine torque and rotor inertia.
4. **Realistic Engine Power & Collective Throw (`aircraft_db.gd`):**
   - Toned down the slightly overpowered **R22** (`128.0 → 115.7 kW` net) to match its real 145 hp engine.
   - Boosted the underpowered **Mi-8** (`2,900 → 3,280 kW`) to match its real twin 2,200 shp engines so it climbs cleanly even with heavy cargo.
   - Widened blade-pitch range (`THR`) on the heaviest disk-loading helicopters (**H135, Mi-24, Mi-35, AH-64**) so hovering takes a natural **51%–63% collective** empty (instead of maxing out at 73%–87% before you even add cargo!).
5. **Consistent Safety & Failure Physics (`sim.gd`):** Enabled realistic 2-blade low-G mast bumping on **all** 2-blade teetering helicopters (`R22`, `R44`, `R66`, `AH-1`), added the proper **94%** low-RPM warning for Western turbines (`88%` Soviet, `97%` piston), and scaled VRS shake and wheel rolling drag to each helicopter's actual size and weight.

![10-Helicopter Weight & Physics Scaling Audit](docs/charts/fleet_physics_scaling.png)

> **How to read this 2×2 chart:**
> - **Top-Left (Hover Collective — Before vs. After):** Bars show how high you must pull the collective lever (`0` = bottom, `1` = top) just to hover. The faded bars on `H135`, `Mi-24`, `Mi-35`, and `AH-64` were way too close to the ceiling (`0.67–0.74` empty, `0.80–0.87` with cargo); the solid post-fix bars bring **all 10 helicopters** neatly into the comfortable `0.51–0.63` zone.
> - **Top-Right (Power Scaling across the 18.2× Weight Range):** Plots weight vs. hover power (blue/orange) and net engine power (green) on a log-log scale. The green line stays safely above the hover curves, confirming realistic power margins from the 610 kg R22 up to the 11,100 kg Mi-35M.
> - **Bottom-Left (Rotational Inertia Ratios):** Plots normalized pitch/yaw/roll/rotor inertia (`I / M·R²`) across all 10 helicopters—staying inside tight, physically consistent bands so heavier helicopters feel proportionally heavier and slower to turn.
> - **Bottom-Right (Startup Idle Rotor Speed `Nr`):** Dashed lines with `×` markers show the old `+5%` overspeed spike and `-2.5%` dip after Quick Start; the flat solid horizontal lines show our post-fix rotor speed locked dead-on `95%` (Soviet) and `100%` (Western) from second zero!

### All 10 Helicopters at a Glance (Lightest → Heaviest Classes)

| ID | Helicopter | Engine Type | Blades | Weight | Rotor Radius | Disk Loading (`DL`) | Hover Lever Empty (Before → **After**) | Hover Lever +24% Cargo (Before → **After**) | Net Power (`Margin Loaded`) | Target Rotor Speed (`Nr`) | Idle RPM Peak/Min (Before → **After**) |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `r22` | Robinson R22 | Piston | 2 | 610 kg | 3.84 m | 13.2 kg/m² | 0.54 | 0.65 | 128 → **116 kW** (`1.23×`) | 102% | 102.0 / 100.1 → **102.0 / 100.5** |
| `r44` | Robinson R44 | Piston | 2 | 1,100 kg | 5.03 m | 13.8 kg/m² | 0.54 | 0.65 | 170 kW (`0.99×`) | 102% | 102.0 / 100.1 → **102.0 / 100.1** |
| `r66` | Robinson R66 | 1× Turbine | 2 | 1,225 kg | 5.03 m | 15.4 kg/m² | 0.57 | 0.69 | 225 kW (`1.16×`) | 100% | 101.7 / 99.5 → **100.0 / 100.0** |
| `bell407` | Bell 407GXi | 1× Turbine | 4 | 2,250 kg | 5.34 m | 25.2 kg/m² | 0.51 | 0.61 | 620 kW (`1.30×`) | 100% | 102.0 / 99.4 → **100.1 / 100.0** |
| `h135` | Airbus H135 | 2× Turbine | 4 | 2,850 kg | 5.20 m | 33.6 kg/m² | 0.67 → **0.59** | 0.80 → **0.71** | 940 kW (`1.41×`) | 100% | 104.5 / 97.9 → **100.0 / 100.0** |
| `mi8` | Mil Mi-8MTV | 2× Soviet Turb. | 5 | 10,500 kg | 10.65 m | 29.5 kg/m² | 0.55 | 0.65 | 2,900 → **3,280 kW** (`1.37×`) | 95% | 97.6 / 94.1 → **95.0 / 95.0** |
| `mi24` | Mil Mi-24V Hind | 2× Soviet Turb. | 5 | 10,800 kg | 8.65 m | 46.0 kg/m² | 0.73 → **0.62** | 0.87 → **0.74** | 3,300 kW (`1.18×`) | 95% | 100.2 / 92.4 → **95.0 / 95.0** |
| `mi35` | Mil Mi-35M | 2× Soviet Turb. | 5 | 11,100 kg | 8.65 m | 47.2 kg/m² | 0.72 → **0.62** | 0.86 → **0.74** | 3,600 kW (`1.24×`) | 95% | 100.9 / 91.9 → **95.0 / 95.0** |
| `ah64` | Boeing AH-64D | 2× Turbine | 4 | 8,400 kg | 7.32 m | 50.0 kg/m² | 0.74 → **0.60** | 0.87 → **0.71** | 2,820 kW (`1.23×`) | 100% | 105.1 / 97.4 → **100.0 / 100.0** |
| `ah1` | Bell AH-1W | 2× Turbine | 2 | 6,100 kg | 7.32 m | 36.3 kg/m² | 0.59 | 0.70 | 2,520 kW (`1.72×`) | 100% | 105.1 / 97.5 → **100.0 / 100.0** |

*Full engineering tables and Godot test logs are in [`docs/PHYSICS_AUDIT.md`](docs/PHYSICS_AUDIT.md).*

---

## 2. How Well Did the 20 AI Pilots Learn to Hover?

Each of the 10 helicopters was trained with the exact same 2-stage curriculum (`350,000` steps assisted → `400,000` steps unassisted in [`train.py`](train.py)), then tested on **10 identical 20-second flights** against 4 non-AI baselines (`Random`, `Hands-Off`, `Naive`, and `Cascaded PID`). Raw data: [`docs/data/fleet_benchmark.json`](docs/data/fleet_benchmark.json).

![10-Helicopter Unassisted Hover Benchmark](docs/charts/fleet_comparison.png)

> **How to read this 6-panel chart (Unassisted "Real" Physics, `lev_scale = 0.0`):**
> - **Top-Left (Hover Score out of 2,400 — higher is better):** Green (**PPO S2 Real**) and blue (**PPO S1 Assist**) hug the very top (`~2,350–2,373`) on every helicopter; **PID** (purple) sits around `1,226–1,630`, while **Naive** and **Hands-Off** crash near `400–540`.
> - **Top-Middle (Drift Distance `RMSE` in meters, log scale — lower is better):** Our **PPO S2 Real** AI hugs the bottom at **`0.27–0.34 m`** (~1 foot!) across all 10 helicopters—roughly **18× tighter** than PID (`3.3–9.0 m`).
> - **Top-Right (Survival Time out of 20 s):** Both PPO lines and PID sit flat at the `20.0 s` ceiling (well above the `18.0 s` dashed pass line); Naive and Hands-Off die around `7–9 s`.
> - **Bottom-Left (Peak Tilt Angle — lower is calmer):** PPO stays rock-steady at `5–6°`, PID leans `14–16°`, and Naive swings violently to `53°–63°` (PIO!).
> - **Bottom-Middle (Stick Jitter — lower is smoother):** PID is silky smooth (`~0.01`), while PPO trades modest micro-corrections (`0.10–0.37`) for pinpoint accuracy.
> - **Bottom-Right (Precision vs. Smoothness Scatter):** Each dot is one helicopter—PPO clusters at the top (`~2,360` score), PID sits in the middle-left (smooth but lower score), and Naive/Hands-Off sit at the bottom-left.

<details>
<summary><strong>Click to expand full 10-Helicopter Scoreboards (Unassisted <code>lev=0.0</code> & Assisted <code>lev=1.0</code> — all 120 pilot rows)</strong></summary>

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
| `r22` | PID | 20.00s | 2033.2 | 1.48m | 6.2° | 0.005 | Survived 20s (10/10) |
| `r22` | **PPO (S1 assist)** | 20.00s | 2346.6 | 0.43m | 5.1° | 0.008 | Survived 20s (10/10) |
| `r22` | **PPO (S2 real)** | 20.00s | 2359.0 | 0.31m | 5.8° | 0.285 | Survived 20s (10/10) |
| `r44` | Random | 8.88s | 350.6 | 10.17m | 9.8° | 1.560 | Out of bounds (9/10) |
| `r44` | Hands-Off | 13.79s | 787.3 | 13.31m | 5.4° | 0.000 | Out of bounds (10/10) |
| `r44` | Naive (P-only) | 10.67s | 599.2 | 7.91m | 56.8° | 0.017 | Out of bounds (5/10) |
| `r44` | PID | 20.00s | 1986.1 | 1.66m | 6.4° | 0.005 | Survived 20s (10/10) |
| `r44` | **PPO (S1 assist)** | 20.00s | 2346.8 | 0.43m | 5.2° | 0.129 | Survived 20s (10/10) |
| `r44` | **PPO (S2 real)** | 20.00s | 2351.8 | 0.28m | 6.1° | 0.346 | Survived 20s (10/10) |
| `r66` | Random | 5.22s | 190.4 | 7.93m | 12.1° | 1.547 | Ground strike (7/10) |
| `r66` | Hands-Off | 13.71s | 782.1 | 13.32m | 5.4° | 0.000 | Out of bounds (10/10) |
| `r66` | Naive (P-only) | 10.62s | 595.4 | 7.83m | 57.6° | 0.017 | Out of bounds (5/10) |
| `r66` | PID | 20.00s | 1995.5 | 1.62m | 6.5° | 0.005 | Survived 20s (10/10) |
| `r66` | **PPO (S1 assist)** | 20.00s | 2357.6 | 0.30m | 5.5° | 0.329 | Survived 20s (10/10) |
| `r66` | **PPO (S2 real)** | 20.00s | 2373.1 | 0.29m | 6.4° | 0.100 | Survived 20s (10/10) |
| `bell407` | Random | 7.43s | 277.2 | 10.30m | 11.4° | 1.564 | Out of bounds (10/10) |
| `bell407` | Hands-Off | 13.68s | 781.9 | 13.33m | 5.4° | 0.000 | Out of bounds (10/10) |
| `bell407` | Naive (P-only) | 10.48s | 595.0 | 7.92m | 54.6° | 0.016 | Out of bounds (5/10) |
| `bell407` | PID | 20.00s | 1951.1 | 1.80m | 6.8° | 0.005 | Survived 20s (10/10) |
| `bell407` | **PPO (S1 assist)** | 20.00s | 2360.5 | 0.37m | 5.2° | 0.075 | Survived 20s (10/10) |
| `bell407` | **PPO (S2 real)** | 20.00s | 2365.2 | 0.27m | 6.2° | 0.241 | Survived 20s (10/10) |
| `h135` | Random | 4.24s | 162.8 | 5.18m | 8.3° | 1.552 | Hard landing (5/10) |
| `h135` | Hands-Off | 13.59s | 775.4 | 13.35m | 5.4° | 0.000 | Out of bounds (10/10) |
| `h135` | Naive (P-only) | 10.67s | 609.4 | 7.67m | 54.3° | 0.016 | Out of bounds (5/10) |
| `h135` | PID | 20.00s | 1948.9 | 1.80m | 6.7° | 0.005 | Survived 20s (10/10) |
| `h135` | **PPO (S1 assist)** | 20.00s | 2351.3 | 0.41m | 5.2° | 0.012 | Survived 20s (10/10) |
| `h135` | **PPO (S2 real)** | 20.00s | 2351.8 | 0.29m | 5.6° | 0.371 | Survived 20s (10/10) |
| `mi8` | Random | 9.33s | 367.5 | 10.62m | 8.6° | 1.564 | Out of bounds (10/10) |
| `mi8` | Hands-Off | 14.37s | 886.4 | 12.16m | 6.3° | 0.000 | Out of bounds (9/10) |
| `mi8` | Naive (P-only) | 11.79s | 665.8 | 8.66m | 58.1° | 0.016 | Hard landing (5/10) |
| `mi8` | PID | 20.00s | 1720.8 | 2.86m | 7.8° | 0.006 | Survived 20s (10/10) |
| `mi8` | **PPO (S1 assist)** | 20.00s | 2344.7 | 0.42m | 5.3° | 0.280 | Survived 20s (10/10) |
| `mi8` | **PPO (S2 real)** | 20.00s | 2355.9 | 0.34m | 5.6° | 0.236 | Survived 20s (10/10) |
| `mi24` | Random | 3.60s | 132.7 | 4.82m | 7.4° | 1.551 | Ground strike (9/10) |
| `mi24` | Hands-Off | 13.94s | 806.1 | 13.38m | 5.5° | 0.000 | Out of bounds (10/10) |
| `mi24` | Naive (P-only) | 10.60s | 609.0 | 8.33m | 62.6° | 0.016 | Hard landing (5/10) |
| `mi24` | PID | 20.00s | 1789.8 | 2.51m | 8.7° | 0.006 | Survived 20s (10/10) |
| `mi24` | **PPO (S1 assist)** | 20.00s | 2342.0 | 0.43m | 5.2° | 0.286 | Survived 20s (10/10) |
| `mi24` | **PPO (S2 real)** | 20.00s | 2361.2 | 0.33m | 5.4° | 0.221 | Survived 20s (10/10) |
| `mi35` | Random | 3.55s | 140.4 | 4.30m | 7.2° | 1.557 | Ground strike (9/10) |
| `mi35` | Hands-Off | 13.52s | 773.7 | 13.51m | 5.5° | 0.000 | Out of bounds (10/10) |
| `mi35` | Naive (P-only) | 10.46s | 601.7 | 8.31m | 63.3° | 0.016 | Hard landing (5/10) |
| `mi35` | PID | 20.00s | 1796.9 | 2.48m | 8.6° | 0.006 | Survived 20s (10/10) |
| `mi35` | **PPO (S1 assist)** | 20.00s | 2335.7 | 0.49m | 5.2° | 0.225 | Survived 20s (10/10) |
| `mi35` | **PPO (S2 real)** | 20.00s | 2353.9 | 0.30m | 5.6° | 0.362 | Survived 20s (10/10) |
| `ah64` | Random | 4.19s | 158.1 | 5.54m | 9.0° | 1.563 | Ground strike (9/10) |
| `ah64` | Hands-Off | 12.69s | 720.8 | 13.68m | 5.4° | 0.000 | Out of bounds (10/10) |
| `ah64` | Naive (P-only) | 9.52s | 545.1 | 7.80m | 57.5° | 0.017 | Hard landing (6/10) |
| `ah64` | PID | 20.00s | 1833.4 | 2.31m | 8.6° | 0.006 | Survived 20s (10/10) |
| `ah64` | **PPO (S1 assist)** | 20.00s | 2351.5 | 0.39m | 5.2° | 0.262 | Survived 20s (10/10) |
| `ah64` | **PPO (S2 real)** | 20.00s | 2365.3 | 0.30m | 5.7° | 0.157 | Survived 20s (10/10) |
| `ah1` | Random | 4.98s | 170.7 | 7.36m | 10.6° | 1.564 | Ground strike (6/10) |
| `ah1` | Hands-Off | 12.40s | 702.0 | 13.73m | 5.4° | 0.000 | Out of bounds (10/10) |
| `ah1` | Naive (P-only) | 9.35s | 532.9 | 7.77m | 57.6° | 0.017 | Hard landing (4/10) |
| `ah1` | PID | 20.00s | 1860.7 | 2.18m | 8.4° | 0.006 | Survived 20s (10/10) |
| `ah1` | **PPO (S1 assist)** | 20.00s | 2339.7 | 0.43m | 5.2° | 0.163 | Survived 20s (10/10) |
| `ah1` | **PPO (S2 real)** | 20.00s | 2360.0 | 0.29m | 5.7° | 0.311 | Survived 20s (10/10) |

</details>

---

## 3. Stress Tests — What Happens in a Storm or When a Sensor Fails?

Next, we threw two nasty surprises at the pilots across all 10 helicopters:
- **10 m/s Crosswind (~36 km/h / 20 kt gust):** None of the pilots ever practiced in a wind this strong (the AI only saw `0–5 m/s` winds during Stage 2 training).
- **Gyro Failure (`blind`):** We unplugged the helicopter's spin-rate sensor mid-flight so the pilot can't feel how fast it is rotating.

![10-Helicopter Stress & Generalization Matrix](docs/charts/fleet_stress_matrix.png)

> **How to read these two side-by-side heatmaps:**
> - **Left heatmap (Hover Score out of 2,400):** **Bright yellow/green (`~2,300+`)** = rock-solid mastery; **dark purple/blue (`< 1,500`)** = struggling.
> - **Right heatmap (Drift Distance `RMSE` in meters):** **Bright cream/yellow (`0.3–0.8 m`)** = pinpoint accuracy; **dark purple/black (`5–9 m`)** = drifting far away.
> - **The big surprise:** Look at Column 3 vs. Column 4! **PPO Real** crushes the unseen `10 m/s` storm on every single helicopter (`2,251–2,347` score, `0.37–0.77 m` drift — bright yellow on both sides!), *but* when its gyroscope breaks (Column 4), some fine-tuned S2 models (`bell407`, `h135`, `mi35`) turn dark purple (`3.4–5.8 m` drift) because they became deeply reliant on live gyro rates—while the gentler **PPO S1 Assist** (shown in the table below) stayed `10/10` calm (`0.32–0.44 m`) across all 10 helicopters!

| Aircraft | Normal Assist (PPO S1) | Normal Real (PPO S2) | 10 m/s Wind (PPO S1) | 10 m/s Wind (PPO S2) | 10 m/s Wind (PID) | Broken Gyro (PPO S1) | Broken Gyro (PPO S2) | Broken Gyro (PID) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `r22` | 2346.6 (`0.43m`) | 2359.0 (`0.31m`) | 1967.3 (`1.83m`) | **2251.5 (`0.77m`)** | 1658.9 (`3.12m`) | **2311.6 (`0.44m`)** | 2283.6 (`0.32m`, 20s, 7.6°) | 1730.4 (`2.46m`) |
| `r44` | 2346.8 (`0.43m`) | 2351.9 (`0.28m`) | 2015.0 (`1.63m`) | **2275.2 (`0.66m`)** | 1535.3 (`4.22m`) | **2318.7 (`0.36m`)** | 2248.1 (`0.34m`, 20s, 11.9°) | 1588.0 (`3.24m`) |
| `r66` | 2357.6 (`0.30m`) | 2373.2 (`0.29m`) | 2275.5 (`0.69m`) | **2336.0 (`0.48m`)** | 1553.0 (`4.04m`) | **2275.3 (`0.32m`)** | 2136.0 (`1.25m`, 19.7s, 19.0°) | 1613.2 (`3.07m`) |
| `bell407` | 2360.5 (`0.37m`) | 2365.2 (`0.27m`) | 2176.9 (`1.08m`) | **2321.0 (`0.53m`)** | 1501.9 (`4.52m`) | **2314.3 (`0.37m`)** | 874.8 (`5.81m`, 13.2s, 54.6°) | 1545.5 (`3.56m`) |
| `h135` | 2351.3 (`0.41m`) | 2351.8 (`0.29m`) | 2143.7 (`1.17m`) | **2310.3 (`0.52m`)** | 1498.6 (`4.59m`) | **2318.5 (`0.40m`)** | 1203.2 (`5.00m`, 17.0s, 68.5°) | 1540.9 (`3.66m`) |
| `mi8` | 2344.7 (`0.42m`) | 2355.9 (`0.34m`) | 2229.8 (`0.87m`) | **2298.5 (`0.63m`)** | 1276.3 (`8.63m`) | **2309.5 (`0.42m`)** | 1587.7 (`4.96m`, 18.5s, 43.4°) | 1250.3 (`7.76m`) |
| `mi24` | 2342.0 (`0.43m`) | 2361.2 (`0.33m`) | 2258.0 (`0.79m`) | **2339.1 (`0.46m`)** | 1332.7 (`6.81m`) | **2310.7 (`0.40m`)** | 1837.7 (`2.18m`, 19.0s, 28.0°) | 1328.0 (`5.92m`) |
| `mi35` | 2335.7 (`0.49m`) | 2353.9 (`0.30m`) | 2294.1 (`0.67m`) | **2344.3 (`0.37m`)** | 1352.6 (`6.36m`) | **2301.0 (`0.43m`)** | 1262.1 (`3.38m`, 16.1s, 48.8°) | 1355.3 (`5.50m`) |
| `ah64` | 2351.5 (`0.39m`) | 2365.3 (`0.30m`) | 2278.1 (`0.72m`) | **2338.6 (`0.46m`)** | 1447.9 (`5.05m`) | **2287.4 (`0.41m`)** | 2247.4 (`0.45m`, 20s, 11.5°) | 1479.1 (`4.12m`) |
| `ah1` | 2339.7 (`0.43m`) | 2360.0 (`0.29m`) | 2283.0 (`0.69m`) | **2346.9 (`0.37m`)** | 1518.1 (`4.35m`) | **2300.2 (`0.43m`)** | 2258.5 (`0.42m`, 20s, 8.4°) | 1582.9 (`3.26m`) |

**What if you put an R44 AI pilot into a 10.5-ton Mi-8 with zero training ("Zero-Shot Transfer")?**
- `R44 PPO (S1 Assist) -> Mi-8`: **Survived 10/10 (`20.00s`)**, `1,680.7` score, `3.79m` drift, calm `6.4°` tilt.
- `R44 PPO (S2 Real) -> Mi-8`: Only **6/10 survived (`17.91s`)**, `1,495.4` score, `28.3°` wobble—because specializing too tightly on the nimble 1.1-ton R44 made it over-react on a heavy 10.5-ton helicopter whose rotor spins the opposite way!

---

## 4. R44 "Knowledge & Panic" Matrix (300 Flights)

To test *why* AI pilots panic, we also trained a special **Blind-Trained PPO** on the R44 with its gyroscope permanently unplugged (`obs_mode="blind_rates"`), then compared all 6 R44 pilots across 5 scenarios (`docs/data/panic_matrix.json`, `base_seed=200`, 10 flights per square):

![Knowledge & Panic Matrix](docs/charts/panic_matrix.png)

> **How to read this side-by-side chart:**
> - **Left heatmap (Score out of 2,400):** Bright yellow/green = great hover; dark purple = crash.
> - **Right heatmap (Peak Tilt in degrees):** Bright yellow (`< 10°`) = calm & upright; dark purple/black (`50°+`) = violent panic & flipping!
> - **Look at the `PPO (Blind-Trained)` row:** It gets the **highest score of everyone** when the gyro is broken (`2,342.5`, bright yellow on the left & calm `5.8°` on the right). *Yet when you plug the working gyro back in*, it gets confused (`20°–33°` tilt!) because live numbers suddenly flood into untrained neural-network inputs!

| Pilot | R44 Assist (`lev=1.0`) | R44 Real (`lev=0.0`) | 10 m/s Wind (`lev=0.0`) | Broken Gyro (`blind`) | Mi-8 Transfer (`lev=0.0`) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Random** | 253.8 (6.83s, `10.2m`, 9.1°) | 243.8 (7.00s, `10.8m`, 14.6°) | 243.7 (7.36s, `11.6m`, 14.7°) | 255.3 (7.54s, `10.8m`, 14.1°) | 269.2 (7.43s, `11.5m`, 10.3°) |
| **Naive (P-only)** | 558.2 (9.89s, `8.2m`, 52.0°) | 383.8 (7.10s, `6.7m`, 64.2°) | 374.9 (7.17s, `6.6m`, 58.8°) | 383.8 (7.10s, `6.7m`, 64.2°) | 383.8 (7.60s, `7.3m`, 65.7°) |
| **PID** | 1971.1 (20.0s, `1.75m`, 6.3°) | 1514.3 (20.0s, `4.25m`, 14.4°) | 1506.4 (20.0s, `4.13m`, 14.1°) | 1587.2 (20.0s, `3.17m`, 15.9°) | 1174.2 (19.8s, `9.65m`, 15.8°) |
| **PPO (Blind-Trained)** | 1676.6 (20.0s, `2.07m`, 20.3°) | 1475.2 (20.0s, `2.76m`, 25.4°) | 1470.9 (20.0s, `3.09m`, 32.9°) | **2342.5** (20.0s, `0.25m`, 5.8°) | 335.5 (9.45s, `9.38m`, 52.9°) |
| **PPO (S1 Assist)** | **2362.1** (20.0s, `0.35m`, 5.1°) | **2362.1** (20.0s, `0.35m`, 5.1°) | 2021.2 (20.0s, `1.60m`, 5.2°) | 2325.4 (20.0s, `0.32m`, 5.9°) | **1691.4** (20.0s, `3.74m`, 6.8°) |
| **PPO (S2 Real)** | 2356.3 (20.0s, `0.27m`, 5.4°) | 2356.4 (20.0s, `0.27m`, 5.5°) | **2275.6** (20.0s, `0.66m`, 5.4°) | 2260.7 (20.0s, `0.31m`, 10.8°) | 1428.2 (17.4s, `4.23m`, 26.9°) |

---

## 5. Five Big Takeaways (In Plain English)

1. **Fixing the Physics First Made One AI Recipe Work for All 10 Helicopters:** Once startup overspeed, collective throw, and power ratings were properly calibrated across the `610–11,100 kg` range, the exact same training recipe mastered every single helicopter (`20.00 s` / `10/10` survival on all 20 models).
2. **AI Precision vs. Classic Autopilot Smoothness:** Our unassisted AI (`PPO S2 Real`) holds hover **~18× tighter** than the classic PID autopilot (`0.30 m` average drift vs. `5.40 m`) and leans half as far (`5.4°–6.4°` vs. `13.6°–15.6°`). The tradeoff is busier micro-corrections on the stick (`0.10–0.37` jitter vs. PID's ultra-smooth `0.01`).
3. **Training for Tough Conditions Creates a Tradeoff (Wind vs. Broken Sensors):** Fine-tuning on wind + unstable physics (`PPO S2 Real`) crushed the unseen `10 m/s` storm (`0.37–0.77 m` drift across all 10 helicopters!), *but* made the AI lean heavily on live gyro feedback—so unplugging the gyro tripped up several S2 models while the conservative S1 models stayed `10/10` calm.
4. **Never Feed Live Data Into Untrained AI Inputs:** The blind-trained AI mastered flying with no gyro (`0.25 m` drift), yet wobbling happened the moment we reconnected the working gyro—because random untrained neural weights reacted to signals they had never seen during training.
5. **Specialization Hurts Transfer to a Different Helicopter:** Fine-tuning the R44 AI for maximum R44 precision actually made it *worse* when dropped cold into a 10.5-ton Mi-8 (`6/10` vs. `10/10` survival)—showing why training per-helicopter models (or multi-aircraft domain randomization) matters!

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
