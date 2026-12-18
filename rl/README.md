# Helicopter RL & Flight-Control Benchmark (`rl/`)

Reinforcement Learning (PPO) and classical flight-control benchmark built directly on a 1:1 Python mirror of the Godot 4 helicopter physics engine (`native/scripts/sim.gd`), supporting both the **Robinson R44** (1,100 kg, CCW rotor) and **Mil Mi-8** (10,500 kg, CW rotor).

![Live PPO Hover in Godot 4.4.1](docs/godot_ppo_live.png)

## Highlights
- **Exact Sim-to-Sim Parity:** [`sim.py`](sim.py) ports `native/scripts/sim.gd` (dynamic momentum inflow, ground effect, Vortex Ring State, R44 mast bumping, dynamic rollover, tail strike, engine governor, and `601×601` terrain heightmap) with **≤ 0.002% relative drift** against Godot 4.4.1 across 18 state variables, running at **~220× real-time** single-core (`240 Hz`).
- **Gymnasium Environment:** [`env.py`](env.py) (`HeliHoverEnv`) wraps `sim.py` at 30 Hz control (`8 × 240 Hz` substeps), 19-D heading-aligned observations (including `obs_mode="blind_rates"`), exact hover equilibrium solver, and bounded anti-reward-hacking hover shaping (**27/27 pytest tests**, 0 `check_env` warnings).
- **Classical vs. RL Pilots:** Benchmarks Random, Naive P-only, Cascaded PID ([`baselines.py`](baselines.py)), Blind-Rate PPO, Stage 1 PPO (`lev=1.0`), and Stage 2 PPO (`lev=0.0`, 2-stage curriculum in [`train.py`](train.py)).
- **Live Godot 3D Bridge:** [`bridge.py`](bridge.py) + [`launch_godot_ai.py`](launch_godot_ai.py) stream 30 Hz UDP control into Godot 4 (`native/scripts/ai_bridge.gd`) with a glowing 3D hover target ring and live hotkeys (`I` Human↔AI, `Tab` pilot switcher, `K` 10 m hover drop, `O` move target, `L` toggle `lev_scale 1.0/0.0`).

---

## Knowledge & Panic Matrix (6 Pilots × 5 Stress Scenarios × 10 Episodes = 300 Flights)

![Knowledge & Panic Matrix](docs/panic_matrix.png)

| Pilot | R44 Assist (`lev=1.0`) | R44 Real (`lev=0.0`) | 10 m/s Wind (`lev=0.0`) | Gyro Failure (`blind`) | Mi-8 Transfer (`lev=0.0`) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Random** | 250 (`10.8m`) | 267 (`11.1m`) | 272 (`11.4m`) | 248 (`10.0m`) | 228 (`11.2m`) |
| **Naive (P-only)** | 558 (`52°` PIO) | 384 (`64°` PIO) | 374 (`59°` PIO) | 384 (`64°` PIO) | 384 (`66°` PIO) |
| **Cascaded PID** | 1,971 (`1.75m`) | 1,514 (`4.25m`) | 1,506 (`4.13m`) | 1,587 (`3.17m`) | 1,174 (`9.64m`) |
| **PPO (Blind-Trained)** | 862 *(7/10 mast bump)* | 1,248 (`29.8°`) | 1,049 *(6/10 mast bump)* | **2,349 (`0.25m`)** | 644 (`53.0°`) |
| **PPO (S1 Assist)** | 2,358 (`0.32m`) | 2,358 (`0.32m`) | 2,130 (`1.18m`) | 1,978 (`23.2°`) | **1,847 (`2.10m`, 10/10)** |
| **PPO (S2 Real)** | **2,377 (`0.27m`)** | **2,377 (`0.27m`)** | **2,306 (`0.60m`)** | 2,241 (`0.36m`) | 1,560 (`32.1°`, 6/10) |

### Key Empirical Findings
1. **Untrained-Channel Instability (Mast Bumping):** `PPO (Blind-Trained)` mastered zero-gyro hover (`2,349 / 2,400`, `0.25 m` RMSE), beating both full-sensor PPO policies under gyro failure. When spin rates were reconnected, live signals flowed into untrained random first-layer weights and triggered R44 mast bumping on 7/10 flights.
2. **Dynamics Overfitting (R44 → Mi-8):** Fine-tuning `PPO (S2)` on unstable R44 dynamics improved in-distribution accuracy (`0.27 m` vs `0.32 m`) and unseen 10 m/s wind rejection (`0.60 m` vs `1.18 m`), yet degraded zero-shot transfer to the 10.5-ton clockwise-rotor Mi-8 (`32.1°` peak tilt, 6/10 survival vs. Stage 1's `6.8°`, 10/10).
3. **Smoothness vs. Precision:** Hand-coded Cascaded PID maintained the lowest control jitter (`0.005–0.013`) across all conditions, while PPO traded modest stick activity (`0.114`) for ~15× tighter hover RMSE on unstable `lev=0.0` physics.

---

## Quickstart

```powershell
# 1. Create isolated Python 3.12 environment and install dependencies
py -3.12 -m venv rl\.venv
rl\.venv\Scripts\python.exe -m pip install torch --index-url https://download.pytorch.org/whl/cpu
rl\.venv\Scripts\python.exe -m pip install -r rl\requirements.txt

# 2. Run parity & Gymnasium test suite (27 tests)
rl\.venv\Scripts\python.exe -m pytest -v rl/tests/

# 3. Watch trained PPO / PID / Naive fly live in Godot 4.4+
rl\.venv\Scripts\python.exe -m rl.launch_godot_ai
rl\.venv\Scripts\python.exe -m rl.launch_godot_ai --mi8 --pilot ppo_real --lev 0.0

# 4. Retrain PPO (2-stage curriculum) & view TensorBoard
rl\.venv\Scripts\python.exe -m rl.train
rl\.venv\Scripts\tensorboard.exe --logdir rl/runs/tb --port 6006

# 5. Reproduce the 300-flight Knowledge & Panic Matrix
rl\.venv\Scripts\python.exe -m rl.experiments --skip-train
```
