# Helicopter RL Plan (`Helicopter-simulator-for-public-use`)

## 1. Goal
Turn the existing Godot helicopter simulator (Robinson R44 & Mil Mi-8) into a **Reinforcement Learning (RL) and flight-control benchmark**:
1. Teach an AI pilot from scratch to hover and fly the R44 (and later Mi-8) using **Route A**: a fast Python physics mirror + Gymnasium environment + Stable-Baselines3 (PPO/SAC), connected back to Godot for 3D visualization.
2. Run real, portfolio-worthy ML experiments (reward shaping, naive vs. PID vs. RL controllers, "panic" & stability ablations under wind and disabled self-leveling).
3. Explain every ML/RL concept step-by-step along the way (assuming zero prior ML background).

---

## 2. Repository & Environment Facts
- **Local Repo:** `C:\Users\Yar\.gemini\antigravity\scratch\Helicopter-simulator-for-public-use`
- **Existing Godot Sim (`native/`):**
  - `native/scripts/sim.gd` — self-contained `RefCounted` physics engine (zero UI/3D dependencies).
  - `native/scripts/util.gd` — math helpers (`sstep`, `wrap_a`) and terrain height (`ground_h`).
  - `native/baked/height.bin` — raw `float32` heightmap (`601 × 601`, `TS = 9000 m`, `TN = 600`).
  - `native/tools/test_sim.gd` — headless sanity tests running at `dt = 1/240 s`.
- **New RL Subdirectory (`rl/`):**
  - Dedicated directory keeping the repo root clean.
  - Isolated Python 3.12 virtual environment (`py -3.12 -m venv rl/.venv`) for `numpy`, `gymnasium`, `stable-baselines3`, `torch`, `matplotlib`, `pytest`.

### Key Physics Details from `sim.gd`
- **Aircraft:**
  - **R44 (`MI8 = false`):** CCW rotor (`DIR = +1.0`), `Om0 = 42.7 rad/s`, `R = 5.03 m`, `MASS = 1100 kg`, Lycoming O-540 + clutch + governor, `HQ.lev = 0.38`.
  - **Mi-8 (`MI8 = true`):** CW rotor (`DIR = -1.0`), `Om0 = 21.16 rad/s`, `R = 10.645 m`, `MASS = 10500 kg`, twin TV3-117 turbines + APU, `HQ.lev = 0.32`.
- **Controls (4 continuous actions):**
  - `cx` ∈ `[-1, 1]` (roll cyclic: `+` = right)
  - `cy` ∈ `[-1, 1]` (pitch cyclic: `+` = forward / nose down)
  - `coll` ∈ `[0, 1]` (collective pitch: up/down thrust)
  - `ped` ∈ `[-1, 1]` (anti-torque pedals: `+` = yaw right)
- **Built-in Aerodynamics & Failure Modes:**
  - Dynamic momentum inflow, ground effect, wind vector (`wind`), optional SAS.
  - Crash/hazard states: **Vortex Ring State (`vrs`)**, **R44 Mast Bumping** (low-G + roll), **Dynamic Rollover**, **Tail Strike**, **Hard Landing**, **Low Rotor RPM**.
- **Important Tuning Lever (`HQ.lev`):**
  - `sim.gd` currently includes a gentle self-leveling term (`HQ.lev = 0.38` for R44) to make keyboard flying manageable.
  - Making `lev` configurable (`0.38` → `0.0`) lets us both improve sim realism and test true unstable helicopter hovering in RL!

---

## 3. Phased Roadmap

### Phase 1 — Python Physics Mirror & Parity Tests ✅ COMPLETED
- **Files:** `rl/sim.py`, `rl/tests/test_sim_parity.py`, `rl/requirements.txt`, `rl/.gitignore`, `rl/__init__.py`
- **Results:**
  - Exact 1:1 port of `native/scripts/sim.gd` + `native/scripts/util.gd` math & `height.bin` loader.
  - Verified **16/16 pytest tests passing** (`rl/.venv/Scripts/python.exe -m pytest -v rl/tests/test_sim_parity.py`), including **direct numeric parity against Godot v4.4.1** (`C:\Users\Yar\Desktop\BF6 Portal\Godot_v4.4.1-stable_win64.exe`) across 18 state variables on R44 & Mi-8 maneuvers (`max_rel ~1e-6` to `2e-5`, pure float32 vs float64 difference).
  - Throughput: **~52,800 steps/s (~220x realtime)** single-core on R44 flat hover at `240 Hz`.
  - `native/` untouched.
- **Learning Checkpoint:** How physics sub-stepping (`240 Hz` physics vs. `30–60 Hz` AI decisions) works, and why headless Python runs orders of magnitude faster than rendering 3D graphics.

### Phase 2 — Gymnasium Hover Environment & Reward Shaping ✅ COMPLETED
- **Files:** `rl/env.py`, `rl/tests/test_env.py`
- **Results:**
  - Implemented `HeliHoverEnv(gymnasium.Env)` + exact equilibrium solver `compute_hover_trim` (R44 `coll=0.5397`, Mi-8 `coll=0.5283`, `< 1e-7 m` drift over 20 s open-loop at `lev_scale=0.0`).
  - **19-D heading-aligned observation space** (with `obs_mode="blind_rates"` ready for Phase 5) and **4-D continuous action space** `[-1, 1]^4` at `30 Hz` (`8 × 240 Hz` substeps).
  - Anti-reward-hacking shaped hover reward (max `+4.0/step`, `-100.0` crash penalty).
  - **27/27 pytest tests passing** + `gymnasium.utils.env_checker.check_env` passed with **0 warnings** across R44/Mi-8/`lev=0`/`blind_rates`.
  - Throughput: **5,750 env steps/s (~191.7x realtime)** single-core.
- **Learning Checkpoint:** Observations, actions, episodes, `terminated` vs. `truncated`, and how bad reward functions trigger hilarious reward hacking.

### Phase 3 — Classical Baselines & First RL Pilot (PPO / SAC) ✅ COMPLETED
- **Files:** `rl/baselines.py`, `rl/eval_pilot.py`, `rl/train.py`, `rl/models/ppo_r44_assist.zip`, `rl/models/ppo_r44_real.zip`, `rl/runs/ppo_r44_history.json`, `rl/runs/tb/`
- **Results (10-episode R44 `lev=0.0` unstable hover benchmark):**
  - **Random:** `6.78 s` · `239.8` reward · `10.30 m` RMSE · `1.560` panic
  - **Naive (P-only):** `7.34 s` · `402.0` reward · `6.55 m` RMSE · `55.5°` peak tilt (PIO)
  - **Cascaded PID:** `20.00 s` (`10/10`) · `1,499.8` reward · `4.46 m` RMSE · `14.3°` peak tilt · `0.011` panic
  - **PPO (Stage 1 `lev=1.0`, 350k steps):** `20.00 s` (`10/10`) · `2,348.2` reward · `0.38 m` RMSE · `0.219` panic
  - **PPO (Stage 2 `lev=0.0`, +400k steps):** **`20.00 s` (`10/10`) · `2,371.4 / 2,400` reward · `0.29 m` RMSE · `5.6°` peak tilt · `0.114` panic** (also `2,360.3` / `0.37 m` in unseen `6 m/s` crosswind!)
  - TensorBoard (`2.22.0`) installed and wired into `rl/train.py` (`rl/runs/tb/`, live on port 6006).
- **Learning Checkpoint:** How neural network policies + PPO update weights, reading training curves, and the precision-vs-smoothness tradeoff (Stage 2 cut stick jitter by nearly 4× while tightening RMSE to `0.29 m`).

### Phase 4 — Godot 3D Playback Bridge ✅ COMPLETED
- **Files:** `rl/bridge.py`, `rl/launch_godot_ai.py`, `native/scripts/ai_bridge.gd`, minimal hook in `native/scripts/main.gd` + `lev_scale` support in `native/scripts/sim.gd`
- **Results:**
  - 30 Hz local UDP bridge (`127.0.0.1:5555`) serving `PPO (S2 real)`, `PPO (S1 assist)`, `PID`, and `Naive` pilots directly into Godot 4.4.1 3D R44 & Mi-8.
  - Added 3D glowing hover target ring (green `< 1 m`, amber `> 1 m`), top HUD status banner, live hotkeys (`I` AI toggle, `Tab` pilot cycle, `K` 10 m hover drop, `O` set target here, `L` toggle `lev_scale 1.0/0.0`), and one-command launcher (`rl/launch_godot_ai.py`).
  - Verified live end-to-end inside Godot 4.4.1 (`lev=0.0` unstable R44): PPO snapped from `0.97 m / 5.3°` down to `< 0.64 m / 0.4°` within 2.5 seconds over UDP.

### Phase 5 — Experiments & Portfolio Showcase ✅ COMPLETED
- **Files:** `rl/experiments.py`, `rl/README.md`, `rl/docs/panic_matrix.png`, `rl/docs/panic_matrix.json`, `rl/docs/godot_ppo_live.png`, `rl/models/ppo_r44_blind.zip`
- **Completed:**
  - Trained `PPO (Blind-Trained)` from scratch (`300k` steps, `obs_mode="blind_rates"`, `lev=0.0`).
  - Ran the full **6 Pilots × 5 Scenarios × 10 Episodes (300 flights)** Knowledge & Panic Matrix (`R44 Assist`, `R44 Real`, `10 m/s Wind`, `Gyro Failure`, `Mi-8 Transfer`).
  - Documented 4 key empirical findings (Untrained-channel mast bumping, R44→Mi-8 dynamics overfitting, unseen 10 m/s wind mastery, and PID smoothness vs. PPO precision) in `rl/README.md` and pushed cleanly to branch `rl-hover-benchmark`.
- **Optional Future Missions:** Universal R44+Mi-8 Domain Randomization, pad takeoff-to-hover, VRS recovery, or FAI hanging water-bucket slalom.

### Phase 6 — 10-Helicopter Weight Audit, Simulator Fixes & Full-Fleet RL Benchmark ✅ COMPLETED
- **Files:** `rl/docs/PHYSICS_AUDIT.md`, `rl/docs/charts/`, `rl/docs/data/`, `rl/models/<air>/`, `rl/sim.py`, `rl/env.py`, `rl/train.py`, `rl/eval_pilot.py`, `rl/experiments.py`, `rl/bridge.py`, `rl/README.md`, `native/scripts/sim.gd`, `native/scripts/aircraft_db.gd`, `native/scripts/ai_bridge.gd`
- **Completed:**
  - Audited all 10 helicopters (`610–11,100 kg`) and resolved 10 weight, powertrain, governor, and scale-invariance discrepancies in Godot and Python (`98/98` parity & Gymnasium tests passing, `<= 3.86e-5 m` drift).
  - Trained both `assist` (`lev=1.0`) and `real` (`lev=0.0`) PPO hover pilots for all 10 helicopters (`20` models + `ppo_r44_blind`), organized cleanly under `rl/models/<air>/` — **20/20 passed** with `20.00 s` (`10/10`) survival and `0.27–0.49 m` RMSE.
  - Published the full 10-helicopter presentation in `rl/README.md` with charts in `rl/docs/charts/` and raw JSON data in `rl/docs/data/`.

---

## 4. Workflow & Orchestration Notes
- **Main chat = Orchestrator & Guide:** Keeps high-level state, explains every ML step clearly before/after implementation, and decides what to tackle next.
- **Subagents = Tinkering & Heavy Lifting:** Delegate code porting, unit testing, reward experiments, and training runs to subagents so their raw logs don't clutter the main conversation context.
- **Source of Truth:** Update this file as phases complete or designs change so any future conversation can pick up immediately.
