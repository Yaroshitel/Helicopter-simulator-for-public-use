"""Phase 5 & Fleet Benchmark Suite:
1) R44 Knowledge & Panic Matrix (`panic_matrix.json`, `panic_matrix.png`)
2) 10-Helicopter Fleet Benchmark & Stress Suite (`fleet_benchmark.json`,
   `fleet_physics_scaling.png`, `fleet_comparison.png`, `fleet_stress_matrix.png`)

Usage (from repository root):
    rl\\.venv\\Scripts\\python.exe -m rl.experiments
    rl\\.venv\\Scripts\\python.exe -m rl.experiments --skip-train --all-suites
    rl\\.venv\\Scripts\\python.exe -m rl.experiments --only-fleet
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import time
from typing import Any

import gymnasium as gym
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from stable_baselines3 import PPO
from stable_baselines3.common.monitor import Monitor
from stable_baselines3.common.vec_env import SubprocVecEnv, VecNormalize
import torch

from .baselines import HandsOffPilot, NaivePilot, PIDPilot, Pilot, RandomPilot
from .env import HeliHoverEnv, compute_hover_trim
from .eval_pilot import PPOPilot, evaluate_pilot
from .sim import AIRCRAFT_DB, AIRCRAFT_IDS, Sim, clampf, sstep
from .train import MODELS_DIR, PPO_CONFIG, RL_DIR, RUNS_DIR, find_model_zip, model_prefix

DOCS_DIR = RL_DIR / "docs"
CHARTS_DIR = DOCS_DIR / "charts"
DATA_DIR = DOCS_DIR / "data"
BLIND_PREFIX = model_prefix("r44", "blind")

# Pre-R1 values from rl/docs/PHYSICS_AUDIT.md for before/after comparisons
PRE_FIX_THR: dict[str, float] = {
    "h135": 0.235,
    "mi24": 0.250,
    "mi35": 0.255,
    "ah64": 0.245,
}
PRE_FIX_QMAX: dict[str, float] = {"r22": 2600.0}
PRE_FIX_PENG: dict[str, float] = {"mi8": 1_450_000.0}

# Pre-fix Godot sim.gd quick() 30s idle Nr summary (rl/docs/PHYSICS_AUDIT.md Section 4.1)
PRE_FIX_IDLE_STATS: dict[str, dict[str, float]] = {
    "r22": {"target": 102.0, "nr_2s": 100.17, "nr_10s": 101.64, "nr_30s": 101.99, "peak": 102.00, "min": 100.08},
    "r44": {"target": 102.0, "nr_2s": 100.20, "nr_10s": 101.64, "nr_30s": 101.99, "peak": 102.00, "min": 100.14},
    "r66": {"target": 100.0, "nr_2s": 101.48, "nr_10s": 100.37, "nr_30s": 100.00, "peak": 101.68, "min": 99.47},
    "bell407": {"target": 100.0, "nr_2s": 101.77, "nr_10s": 100.48, "nr_30s": 100.00, "peak": 102.01, "min": 99.39},
    "h135": {"target": 100.0, "nr_2s": 104.38, "nr_10s": 97.94, "nr_30s": 100.00, "peak": 104.45, "min": 97.87},
    "mi8": {"target": 95.0, "nr_2s": 97.44, "nr_10s": 95.61, "nr_30s": 95.01, "peak": 97.63, "min": 94.14},
    "mi24": {"target": 95.0, "nr_2s": 100.10, "nr_10s": 92.48, "nr_30s": 94.91, "peak": 100.17, "min": 92.43},
    "mi35": {"target": 95.0, "nr_2s": 100.76, "nr_10s": 92.56, "nr_30s": 94.89, "peak": 100.91, "min": 91.85},
    "ah64": {"target": 100.0, "nr_2s": 104.94, "nr_10s": 97.56, "nr_30s": 99.98, "peak": 105.06, "min": 97.40},
    "ah1": {"target": 100.0, "nr_2s": 105.04, "nr_10s": 97.63, "nr_30s": 99.91, "peak": 105.10, "min": 97.48},
}


def _make_blind_env(seed: int, rank: int):
    def _init() -> gym.Env:
        env: gym.Env = HeliHoverEnv(aircraft="r44", lev_scale=0.0, obs_mode="blind_rates")
        env = Monitor(env)
        env.reset(seed=seed + rank)
        return env

    return _init


def train_blind_ppo(total_steps: int = 300_000, n_envs: int = 8, seed: int = 77) -> None:
    """Train a PPO pilot from scratch on lev=0.0 with angular spin rates unplugged."""
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    BLIND_PREFIX.parent.mkdir(parents=True, exist_ok=True)
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    torch.set_num_threads(2)

    print(
        f"\n=== Training Blind-Rate PPO (R44, lev=0.0, obs_mode='blind_rates') "
        f"for {total_steps:,} steps ===",
        flush=True,
    )
    t0 = time.perf_counter()
    raw_env = SubprocVecEnv([_make_blind_env(seed, i) for i in range(n_envs)])
    vec_env = VecNormalize(raw_env, norm_obs=True, norm_reward=True, clip_obs=10.0)

    model = PPO(
        policy="MlpPolicy",
        env=vec_env,
        learning_rate=PPO_CONFIG["learning_rate"],
        n_steps=PPO_CONFIG["n_steps"],
        batch_size=PPO_CONFIG["batch_size"],
        n_epochs=PPO_CONFIG["n_epochs"],
        gamma=PPO_CONFIG["gamma"],
        gae_lambda=PPO_CONFIG["gae_lambda"],
        clip_range=PPO_CONFIG["clip_range"],
        ent_coef=PPO_CONFIG["ent_coef"],
        vf_coef=PPO_CONFIG["vf_coef"],
        max_grad_norm=PPO_CONFIG["max_grad_norm"],
        policy_kwargs={"net_arch": dict(pi=PPO_CONFIG["net_arch"], vf=PPO_CONFIG["net_arch"])},
        tensorboard_log=str(RUNS_DIR / "tb"),
        seed=seed,
        device="cpu",
        verbose=0,
    )
    model.learn(total_timesteps=total_steps, tb_log_name="ppo_r44_blind_rates")
    model.save(str(BLIND_PREFIX))
    vec_env.save(str(BLIND_PREFIX) + "_vecnorm.pkl")
    vec_env.close()
    print(f"Saved {BLIND_PREFIX}.zip in {time.perf_counter() - t0:.1f}s", flush=True)


SCENARIOS: list[dict[str, Any]] = [
    {
        "id": "r44_assist",
        "label": "R44 Assist\n(lev=1.0)",
        "short": "R44 Assist",
        "kwargs": {"mi8": False, "lev_scale": 1.0, "wind": (0.0, 0.0, 0.0), "obs_mode": "full"},
    },
    {
        "id": "r44_real",
        "label": "R44 Real\n(lev=0.0)",
        "short": "R44 Real",
        "kwargs": {"mi8": False, "lev_scale": 0.0, "wind": (0.0, 0.0, 0.0), "obs_mode": "full"},
    },
    {
        "id": "r44_storm",
        "label": "R44 Storm\n(10 m/s wind)",
        "short": "10 m/s Wind",
        "kwargs": {"mi8": False, "lev_scale": 0.0, "wind": (10.0, 0.0, 0.0), "obs_mode": "full"},
    },
    {
        "id": "r44_gyro_fail",
        "label": "Gyro Failure\n(blind rates)",
        "short": "Gyro Failure",
        "kwargs": {"mi8": False, "lev_scale": 0.0, "wind": (0.0, 0.0, 0.0), "obs_mode": "blind_rates"},
    },
    {
        "id": "mi8_transfer",
        "label": "Mi-8 Drop-In\n(10.5t CW)",
        "short": "Mi-8 Transfer",
        "kwargs": {"mi8": True, "lev_scale": 0.0, "wind": (0.0, 0.0, 0.0), "obs_mode": "full"},
    },
]


def load_all_pilots() -> list[tuple[str, Pilot]]:
    pilots: list[tuple[str, Pilot]] = [
        ("random", RandomPilot(seed=42)),
        ("naive", NaivePilot()),
        ("pid", PIDPilot()),
    ]
    for key, variant, label in (
        ("ppo_blind", "blind", "PPO (Blind-Trained)"),
        ("ppo_assist", "assist", "PPO (S1 Assist)"),
        ("ppo_real", "real", "PPO (S2 Real)"),
    ):
        p = find_model_zip("r44", variant)
        if p.exists():
            pilots.append((key, PPOPilot(p, name=label, aircraft="r44")))
    return pilots


def save_heatmap_png(matrix: dict[str, Any], out_path: Path) -> None:
    pilots = matrix["pilots"]
    scenarios = matrix["scenarios"]
    n_p, n_s = len(pilots), len(scenarios)

    rew_grid = np.zeros((n_p, n_s))
    tilt_grid = np.zeros((n_p, n_s))
    for i, p in enumerate(pilots):
        for j, s in enumerate(scenarios):
            cell = matrix["cells"][p["id"]][s["id"]]
            rew_grid[i, j] = cell["reward"]
            tilt_grid[i, j] = cell["peak_tilt_deg"]

    fig, axes = plt.subplots(1, 2, figsize=(13, 5.2), dpi=140)
    fig.patch.set_facecolor("#0f172a")

    configs = [
        (axes[0], rew_grid, "Hover Reward (out of 2,400 — higher is better)", "viridis", 0, 2400, "{:.0f}"),
        (axes[1], tilt_grid, "Peak Tilt Angle (° — lower is calmer)", "magma_r", 0, 60, "{:.1f}°"),
    ]
    for ax, grid, title, cmap, vmin, vmax, fmt in configs:
        ax.set_facecolor("#0f172a")
        im = ax.imshow(grid, cmap=cmap, vmin=vmin, vmax=vmax, aspect="auto")
        ax.set_title(title, color="#f8fafc", fontsize=11, pad=10, fontweight="bold")
        ax.set_xticks(range(n_s))
        ax.set_xticklabels([s["short"] for s in scenarios], color="#cbd5e1", fontsize=9, rotation=18, ha="right")
        ax.set_yticks(range(n_p))
        ax.set_yticklabels([p["name"] for p in pilots], color="#f1f5f9", fontsize=9)
        for i in range(n_p):
            for j in range(n_s):
                val = grid[i, j]
                norm = (val - vmin) / max(1e-6, vmax - vmin)
                is_light_bg = (norm < 0.45) if cmap.endswith("_r") else (norm > 0.55)
                txt_col = "#0f172a" if is_light_bg else "#f8fafc"
                ax.text(j, i, fmt.format(val), ha="center", va="center", color=txt_col, fontsize=9, fontweight="bold")
        cbar = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
        cbar.ax.yaxis.set_tick_params(color="#cbd5e1", labelcolor="#cbd5e1")

    fig.suptitle("Helicopter RL — Knowledge & Panic Matrix (10-Episode Averages)", color="#f8fafc", fontsize=13, fontweight="bold")
    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, facecolor=fig.get_facecolor())
    plt.close(fig)


def run_matrix(episodes: int = 10) -> dict[str, Any]:
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    RUNS_DIR.mkdir(parents=True, exist_ok=True)

    pilots = load_all_pilots()
    results: dict[str, Any] = {
        "episodes_per_cell": episodes,
        "pilots": [{"id": k, "name": p.name} for k, p in pilots],
        "scenarios": [{"id": s["id"], "short": s["short"], "kwargs": s["kwargs"]} for s in SCENARIOS],
        "cells": {k: {} for k, _ in pilots},
    }

    print(f"\n=== Running Knowledge & Panic Matrix ({len(pilots)} pilots x {len(SCENARIOS)} scenarios x {episodes} eps) ===", flush=True)
    for sc in SCENARIOS:
        env = HeliHoverEnv(**sc["kwargs"])
        print(f"\n--- Scenario: {sc['short']} ---", flush=True)
        for pkey, pilot in pilots:
            r = evaluate_pilot(pilot, env, episodes=episodes, base_seed=200)
            results["cells"][pkey][sc["id"]] = {
                "survival_s": round(r["survival_s"], 2),
                "reward": round(r["reward"], 1),
                "rmse_m": round(r["rmse_m"], 2),
                "peak_tilt_deg": round(r["peak_tilt_deg"], 1),
                "jitter": round(r["jitter"], 3),
                "top_outcome": r["top_outcome"],
            }
            print(
                f"  {pilot.name:<20} | surv={r['survival_s']:>5.2f}s | rew={r['reward']:>7.1f} "
                f"| rmse={r['rmse_m']:>5.2f}m | tilt={r['peak_tilt_deg']:>4.1f}° "
                f"| panic={r['jitter']:.3f} | {r['top_outcome']}",
                flush=True,
            )
        env.close()

    payload = json.dumps(results, indent=2)
    for out_json in (DATA_DIR / "panic_matrix.json", RUNS_DIR / "panic_matrix.json"):
        out_json.write_text(payload, encoding="utf-8")
        print(f"Saved matrix JSON -> {out_json}", flush=True)
    for out_png in (CHARTS_DIR / "panic_matrix.png", RUNS_DIR / "panic_matrix.png"):
        save_heatmap_png(results, out_png)
        print(f"Saved heatmap PNG -> {out_png}", flush=True)
    return results


# ==============================================================================
# 10-HELICOPTER FLEET BENCHMARK, PHYSICS SCALING & STRESS SUITE
# ==============================================================================

def _compute_oge_hover_metrics(sim: Sim, payload_frac: float = 0.0, thr_override: float | None = None, qmax_override: float | None = None, peng_override: float | None = None) -> dict[str, float]:
    """Compute exact sea-level OGE hover collective & power matching PHYSICS_AUDIT.md."""
    P = sim.PHY
    r = 0.95 if sim.IS_SOVIET else (1.00 if sim.IS_TURBINE else 1.02)
    Om = r * sim.Om0
    R = sim.R
    AR = sim.AR
    rho = 1.225
    ST = P["ST"]
    mass = sim.MASS * (1.0 + payload_frac)
    mg = mass * 9.81
    rho_ar_om2_r2 = rho * AR * Om * Om * R * R
    ct = mg / (sstep(ST[0], ST[1], r) * rho_ar_om2_r2)
    li = math.sqrt(1.15 * ct * 0.5)
    th = 3.0 * (2.0 * ct / (sim.SIG * sim.CLA) + 0.5 * li)
    thr = thr_override if thr_override is not None else float(P["THR"])
    coll = clampf((th - float(P["TH0"])) / thr, 0.0, 1.0)
    qr = (ct * li + sim.SIG * sim.CD0 * 0.125) * (rho_ar_om2_r2 * R)
    qmax = qmax_override if qmax_override is not None else sim.QMAX
    qb = sim.IR * 0.023 if sim.IS_TURBINE else 30.0 * (qmax / 4500.0)
    qd = qr + qb
    for _ in range(10):
        ttr = sim.DIR * qd / sim.TRP.z
        abs_ttr = abs(ttr)
        qtr = (abs_ttr * math.sqrt(abs_ttr / (2.0 * rho * P["TRA"])) / 0.75 + P["TRP0"] * r * r * r) / Om
        qd = qr + qtr + qb
    p_req_kw = qd * Om / 1000.0
    if sim.IS_TURBINE:
        peng = peng_override if peng_override is not None else sim.P_ENG
        p_avail_kw = peng * float(sim.N_ENG) / 1000.0
    else:
        q_s = qmax / 4500.0
        q_net = qmax * 0.95 - (30.0 + 320.0 * r * r) * q_s
        p_avail_kw = q_net * Om / 1000.0
    return {"coll": coll, "p_req_kw": p_req_kw, "p_avail_kw": p_avail_kw}


def _simulate_quick_idle_curve(aid: str, duration_s: float = 12.0) -> tuple[np.ndarray, np.ndarray]:
    """Run live post-fix Sim.quick() idle transient and return (t_arr, nr_pct_arr)."""
    sim = Sim(aid)
    sim.quick()
    dt = 1.0 / 240.0
    steps = int(round(duration_s / dt))
    stride = 8  # 30 Hz samples
    t_vals: list[float] = [0.0]
    nr_vals: list[float] = [100.0 * sim.Om / sim.Om0]
    for k in range(1, steps + 1):
        sim.step(dt)
        if k % stride == 0:
            t_vals.append(k * dt)
            nr_vals.append(100.0 * sim.Om / sim.Om0)
    return np.asarray(t_vals), np.asarray(nr_vals)


def collect_physics_scaling() -> list[dict[str, Any]]:
    """Collect verified physics & weight-scaling metrics for all 10 helicopters."""
    rows: list[dict[str, Any]] = []
    for aid in AIRCRAFT_IDS:
        spec = AIRCRAFT_DB[aid]
        sim = Sim(aid)
        trim_10m = compute_hover_trim(sim, (0.0, 10.0, 0.0))
        post_oge = _compute_oge_hover_metrics(sim, payload_frac=0.0)
        post_hems = _compute_oge_hover_metrics(sim, payload_frac=0.24)
        pre_oge = _compute_oge_hover_metrics(
            sim,
            payload_frac=0.0,
            thr_override=PRE_FIX_THR.get(aid),
            qmax_override=PRE_FIX_QMAX.get(aid),
            peng_override=PRE_FIX_PENG.get(aid),
        )
        pre_hems = _compute_oge_hover_metrics(
            sim,
            payload_frac=0.24,
            thr_override=PRE_FIX_THR.get(aid),
            qmax_override=PRE_FIX_QMAX.get(aid),
            peng_override=PRE_FIX_PENG.get(aid),
        )
        mr2 = sim.MASS * sim.R * sim.R
        _, nr_curve = _simulate_quick_idle_curve(aid, duration_s=15.0)
        idle_pre = PRE_FIX_IDLE_STATS[aid]
        rows.append({
            "id": aid,
            "name": spec["name"],
            "short": spec["short"],
            "system_type": spec["system_type"],
            "blades": int(sim.BLADES),
            "mass_kg": float(sim.MASS),
            "radius_m": float(sim.R),
            "disk_loading_kg_m2": round(sim.MASS / (math.pi * sim.R * sim.R), 2),
            "ix_over_mr2": round(sim.Ix / mr2, 4),
            "iy_over_mr2": round(sim.Iy / mr2, 4),
            "iz_over_mr2": round(sim.Iz / mr2, 4),
            "ir_over_mr2": round(sim.IR / mr2, 4),
            "trim_coll_10m": round(trim_10m["coll"], 4),
            "trim_coll_norm_10m": round(trim_10m["coll_norm"], 4),
            "coll_oge_pre": round(pre_oge["coll"], 4),
            "coll_oge_post": round(post_oge["coll"], 4),
            "coll_hems_pre": round(pre_hems["coll"], 4),
            "coll_hems_post": round(post_hems["coll"], 4),
            "p_hov_kw": round(post_oge["p_req_kw"], 1),
            "p_hems_kw": round(post_hems["p_req_kw"], 1),
            "p_avail_pre_kw": round(pre_oge["p_avail_kw"], 1),
            "p_avail_post_kw": round(post_oge["p_avail_kw"], 1),
            "power_margin_pre": round(pre_oge["p_avail_kw"] / pre_hems["p_req_kw"], 3),
            "power_margin_post": round(post_oge["p_avail_kw"] / post_hems["p_req_kw"], 3),
            "idle_target_pct": idle_pre["target"],
            "idle_pre_peak_pct": idle_pre["peak"],
            "idle_pre_min_pct": idle_pre["min"],
            "idle_post_peak_pct": round(float(np.max(nr_curve)), 2),
            "idle_post_min_pct": round(float(np.min(nr_curve)), 2),
            "idle_post_end_pct": round(float(nr_curve[-1]), 2),
        })
    return rows


def _round_eval(r: dict[str, Any]) -> dict[str, Any]:
    return {
        "name": r["name"],
        "survival_s": round(r["survival_s"], 2),
        "reward": round(r["reward"], 1),
        "rmse_m": round(r["rmse_m"], 2),
        "peak_tilt_deg": round(r["peak_tilt_deg"], 1),
        "jitter": round(r["jitter"], 3),
        "success_rate": round(r["success_rate"], 2),
        "top_outcome": r["top_outcome"],
    }


def _check_gate(
    ppo_res: dict[str, Any],
    handsoff_res: dict[str, Any],
    random_res: dict[str, Any],
    regime: str,
) -> dict[str, Any]:
    surv_ok = ppo_res["survival_s"] >= 18.0 or ppo_res["success_rate"] >= 0.90
    if regime == "assist":
        vs_ho_surv = ppo_res["survival_s"] >= handsoff_res["survival_s"]
    else:
        vs_ho_surv = ppo_res["survival_s"] > handsoff_res["survival_s"]
    vs_rand_surv = ppo_res["survival_s"] > random_res["survival_s"]
    rmse_ok = (ppo_res["rmse_m"] < handsoff_res["rmse_m"]) and (ppo_res["rmse_m"] < random_res["rmse_m"])
    rew_ok = (ppo_res["reward"] > handsoff_res["reward"]) and (ppo_res["reward"] > random_res["reward"])
    passed = bool(surv_ok and vs_ho_surv and vs_rand_surv and rmse_ok and rew_ok)
    return {
        "passed": passed,
        "survival_ok": surv_ok,
        "vs_handsoff_survival_ok": vs_ho_surv,
        "vs_random_survival_ok": vs_rand_surv,
        "rmse_ok": rmse_ok,
        "reward_ok": rew_ok,
    }


def save_fleet_physics_scaling_png(scaling: list[dict[str, Any]], out_path: Path) -> None:
    shorts = [r["short"] for r in scaling]
    masses = np.array([r["mass_kg"] for r in scaling])
    x = np.arange(len(shorts))

    fig, axes = plt.subplots(2, 2, figsize=(14.5, 9.5), dpi=150)
    fig.patch.set_facecolor("#0f172a")
    for ax in axes.flat:
        ax.set_facecolor("#111c33")
        ax.tick_params(colors="#cbd5e1", labelsize=8.5)
        for spine in ax.spines.values():
            spine.set_color("#334155")
        ax.grid(color="#1e293b", linestyle="--", linewidth=0.7, alpha=0.8)

    # Panel 1: OGE & HEMS Hover Collective (Pre vs Post R1)
    ax1 = axes[0, 0]
    w = 0.22
    ax1.bar(x - 1.5 * w, [r["coll_oge_pre"] for r in scaling], width=w, color="#64748b", label="OGE Pre-Fix")
    ax1.bar(x - 0.5 * w, [r["coll_oge_post"] for r in scaling], width=w, color="#38bdf8", label="OGE Post-Fix")
    ax1.bar(x + 0.5 * w, [r["coll_hems_pre"] for r in scaling], width=w, color="#f97316", alpha=0.75, label="HEMS +24% Pre-Fix")
    ax1.bar(x + 1.5 * w, [r["coll_hems_post"] for r in scaling], width=w, color="#22c55e", label="HEMS +24% Post-Fix")
    ax1.axhspan(0.51, 0.75, color="#22c55e", alpha=0.07)
    ax1.set_xticks(x)
    ax1.set_xticklabels(shorts, rotation=22, ha="right", color="#e2e8f0")
    ax1.set_ylim(0.4, 0.95)
    ax1.set_ylabel("Collective Fraction (0..1)", color="#e2e8f0", fontsize=9.5)
    ax1.set_title("Hover Collective Scaling (Pre vs Post R1 THR Fixes)", color="#f8fafc", fontsize=11, fontweight="bold")
    ax1.legend(loc="upper left", fontsize=7.8, facecolor="#0f172a", edgecolor="#334155", labelcolor="#e2e8f0", ncol=2)

    # Panel 2: Power vs Mass & Net HEMS Power Margin
    ax2 = axes[0, 1]
    ax2.plot(masses, [r["p_hov_kw"] for r in scaling], "o-", color="#38bdf8", lw=2, label="P_hover OGE (kW)")
    ax2.plot(masses, [r["p_hems_kw"] for r in scaling], "s--", color="#f59e0b", lw=1.8, label="P_hems +24% (kW)")
    ax2.plot(masses, [r["p_avail_post_kw"] for r in scaling], "^-", color="#22c55e", lw=2, label="P_avail Net Post-Fix (kW)")
    offsets = {
        "r22": (6, 4),
        "r44": (-20, 8),
        "mi8": (-26, -12),
        "mi35": (-30, 5),
        "ah64": (-32, 6),
        "ah1": (-28, 7),
    }
    for r in scaling:
        if r["id"] in offsets:
            ax2.annotate(r["short"], (r["mass_kg"], r["p_avail_post_kw"]), textcoords="offset points", xytext=offsets[r["id"]], color="#cbd5e1", fontsize=7.5)
    ax2.set_xscale("log")
    ax2.set_yscale("log")
    ax2.set_xlabel("Base Mass (kg, log scale)", color="#e2e8f0", fontsize=9.5)
    ax2.set_ylabel("Power (kW, log scale)", color="#e2e8f0", fontsize=9.5)
    ax2.set_title("Power Scaling Across 18.2× Mass Range (610–11,100 kg)", color="#f8fafc", fontsize=11, fontweight="bold")
    ax2.legend(loc="upper left", fontsize=8, facecolor="#0f172a", edgecolor="#334155", labelcolor="#e2e8f0")

    # Panel 3: Dimensionless Rotational Inertia vs M*R^2
    ax3 = axes[1, 0]
    ax3.plot(x, [r["ix_over_mr2"] for r in scaling], "o-", color="#38bdf8", lw=2, label="Ix / (M·R²)")
    ax3.plot(x, [r["iy_over_mr2"] for r in scaling], "s-", color="#a78bfa", lw=2, label="Iy / (M·R²)")
    ax3.plot(x, [r["iz_over_mr2"] for r in scaling], "^-", color="#f59e0b", lw=2, label="Iz / (M·R²)")
    ax3.plot(x, [r["ir_over_mr2"] for r in scaling], "d-", color="#22c55e", lw=2, label="IR / (M·R²)")
    ax3.set_xticks(x)
    ax3.set_xticklabels(shorts, rotation=22, ha="right", color="#e2e8f0")
    ax3.set_ylim(0.0, 0.17)
    ax3.set_ylabel("Dimensionless Inertia Ratio", color="#e2e8f0", fontsize=9.5)
    ax3.set_title("Rotational Inertia Scaling (Ix, Iy, Iz, IR / M·R²)", color="#f8fafc", fontsize=11, fontweight="bold")
    ax3.legend(loc="upper right", fontsize=8, facecolor="#0f172a", edgecolor="#334155", labelcolor="#e2e8f0", ncol=2)

    # Panel 4: quick() Idle RPM Transient (Live Post-Fix Curves vs Pre-Fix Peak/Min Envelope)
    ax4 = axes[1, 1]
    colors = {"h135": "#38bdf8", "ah64": "#22c55e", "ah1": "#a78bfa", "mi24": "#f59e0b", "mi35": "#f43f5e"}
    for aid, col in colors.items():
        t_arr, nr_arr = _simulate_quick_idle_curve(aid, duration_s=12.0)
        label_txt = f"{AIRCRAFT_DB[aid]['short']} post (target {PRE_FIX_IDLE_STATS[aid]['target']:.0f}%)"
        ax4.plot(t_arr, nr_arr, color=col, lw=2.0, label=label_txt)
        pre = PRE_FIX_IDLE_STATS[aid]
        ax4.plot([2.0, 10.0], [pre["nr_2s"], pre["nr_10s"]], "x--", color=col, alpha=0.55, lw=1.2)
    ax4.axhline(100.0, color="#94a3b8", ls=":", lw=1.0)
    ax4.axhline(95.0, color="#94a3b8", ls=":", lw=1.0)
    ax4.set_xlim(0, 12.0)
    ax4.set_ylim(91.0, 106.5)
    ax4.set_xlabel("Time Since quick() Start (s)", color="#e2e8f0", fontsize=9.5)
    ax4.set_ylabel("Main Rotor Nr (%)", color="#e2e8f0", fontsize=9.5)
    ax4.set_title("quick() Idle RPM: Solid=Post-Fix Live Sim | Dashed-X=Pre-Fix Spike", color="#f8fafc", fontsize=10.5, fontweight="bold")
    ax4.legend(loc="lower right", fontsize=7.5, facecolor="#0f172a", edgecolor="#334155", labelcolor="#e2e8f0")

    fig.suptitle("10-Helicopter Weight & Physics Scaling Audit (R1 Verified)", color="#f8fafc", fontsize=13.5, fontweight="bold")
    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, facecolor=fig.get_facecolor())
    plt.close(fig)


def save_fleet_comparison_png(fleet_data: dict[str, Any], out_path: Path) -> None:
    aircraft_list = fleet_data["aircraft"]
    shorts = [AIRCRAFT_DB[aid]["short"] for aid in aircraft_list]
    x = np.arange(len(aircraft_list))

    pilot_specs = [
        ("ppo_real", "PPO (S2 Real)", "#22c55e", "-o"),
        ("ppo_assist", "PPO (S1 Assist)", "#38bdf8", "-s"),
        ("pid", "Cascaded PID", "#a78bfa", "-^"),
        ("naive", "Naive (P-only)", "#f59e0b", "--d"),
        ("handsoff", "Hands-Off", "#94a3b8", ":x"),
    ]

    fig, axes = plt.subplots(2, 3, figsize=(17.5, 9.6), dpi=150)
    fig.patch.set_facecolor("#0f172a")
    for ax in axes.flat:
        ax.set_facecolor("#111c33")
        ax.tick_params(colors="#cbd5e1", labelsize=8.5)
        for spine in ax.spines.values():
            spine.set_color("#334155")
        ax.grid(color="#1e293b", linestyle="--", linewidth=0.7, alpha=0.8)

    panels = [
        (axes[0, 0], "reward", "Mean Hover Reward (lev=0.0, max 2,400)", (0, 2480), False),
        (axes[0, 1], "rmse_m", "Position Hover RMSE (m, lev=0.0 — lower is better)", None, True),
        (axes[0, 2], "survival_s", "Mean Survival Time (s, lev=0.0 — max 20.0s)", (0, 21.5), False),
        (axes[1, 0], "peak_tilt_deg", "Mean Peak Tilt Angle (°, lev=0.0 — lower is calmer)", (0, 72), False),
        (axes[1, 1], "jitter", "Control Stick Jitter (lev=0.0 — lower is smoother)", (0.0, 0.45), False),
    ]

    real_cells = fleet_data["real"]
    for ax, metric, title, ylim, logy in panels:
        for pkey, plabel, col, fmt in pilot_specs:
            vals = [max(0.05, real_cells[aid][pkey][metric]) if logy else real_cells[aid][pkey][metric] for aid in aircraft_list]
            ax.plot(x, vals, fmt, color=col, lw=2.0, markersize=5.5, label=plabel)
        if metric == "survival_s":
            ax.axhline(18.0, color="#ef4444", ls="--", lw=1.2, alpha=0.8, label="18.0s Gate")
        if logy:
            ax.set_yscale("log")
        if ylim is not None:
            ax.set_ylim(*ylim)
        ax.set_xticks(x)
        ax.set_xticklabels(shorts, rotation=24, ha="right", color="#e2e8f0")
        ax.set_title(title, color="#f8fafc", fontsize=10.5, fontweight="bold")
        ax.legend(loc="best", fontsize=7.5, facecolor="#0f172a", edgecolor="#334155", labelcolor="#e2e8f0", ncol=2)

    # Panel 6: Precision vs Smoothness (Reward vs Jitter across all 10 aircraft)
    ax6 = axes[1, 2]
    for pkey, plabel, col, fmt in pilot_specs:
        jits = [real_cells[aid][pkey]["jitter"] for aid in aircraft_list]
        rews = [real_cells[aid][pkey]["reward"] for aid in aircraft_list]
        ax6.scatter(jits, rews, color=col, s=46, alpha=0.88, label=plabel, edgecolors="#0f172a", linewidth=0.6)
    ax6.set_xlim(-0.02, 0.42)
    ax6.set_ylim(200, 2480)
    ax6.set_xlabel("Mean Stick Jitter", color="#e2e8f0", fontsize=9)
    ax6.set_ylabel("Mean Reward", color="#e2e8f0", fontsize=9)
    ax6.set_title("Precision vs Smoothness (All 10 Aircraft, lev=0.0)", color="#f8fafc", fontsize=10.5, fontweight="bold")
    ax6.legend(loc="lower right", fontsize=7.5, facecolor="#0f172a", edgecolor="#334155", labelcolor="#e2e8f0")

    fig.suptitle(
        "10-Helicopter Unassisted Hover Benchmark (lev_scale=0.0, 10 Deterministic Episodes/Cell)",
        color="#f8fafc",
        fontsize=13.5,
        fontweight="bold",
    )
    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, facecolor=fig.get_facecolor())
    plt.close(fig)


def save_fleet_stress_matrix_png(fleet_data: dict[str, Any], out_path: Path) -> None:
    aircraft_list = fleet_data["aircraft"]
    shorts = [AIRCRAFT_DB[aid]["short"] for aid in aircraft_list]
    n_a = len(aircraft_list)

    cols = [
        ("Assist\n(lev=1.0)", lambda aid: fleet_data["assist"][aid]["ppo_assist"]),
        ("Real\n(lev=0.0)", lambda aid: fleet_data["real"][aid]["ppo_real"]),
        ("10 m/s Wind\n(PPO Real)", lambda aid: fleet_data["stress"]["wind_10ms"][aid]["ppo_real"]),
        ("Gyro Fail\n(PPO Real)", lambda aid: fleet_data["stress"]["gyro_fail"][aid]["ppo_real"]),
        ("10 m/s Wind\n(PID)", lambda aid: fleet_data["stress"]["wind_10ms"][aid]["pid"]),
        ("Gyro Fail\n(PID)", lambda aid: fleet_data["stress"]["gyro_fail"][aid]["pid"]),
    ]
    n_c = len(cols)
    rew_grid = np.zeros((n_a, n_c))
    rmse_grid = np.zeros((n_a, n_c))
    for i, aid in enumerate(aircraft_list):
        for j, (_, getter) in enumerate(cols):
            cell = getter(aid)
            rew_grid[i, j] = cell["reward"]
            rmse_grid[i, j] = cell["rmse_m"]

    fig, axes = plt.subplots(1, 2, figsize=(14.5, 6.8), dpi=150)
    fig.patch.set_facecolor("#0f172a")

    configs = [
        (axes[0], rew_grid, "Hover Reward Across Regimes & Stress (max 2,400)", "viridis", 800, 2400, "{:.0f}"),
        (axes[1], rmse_grid, "Position RMSE Across Regimes & Stress (m — lower is tighter)", "magma_r", 0.0, 10.0, "{:.2f}m"),
    ]
    col_labels = [c[0] for c in cols]
    for ax, grid, title, cmap, vmin, vmax, fmt in configs:
        ax.set_facecolor("#0f172a")
        im = ax.imshow(grid, cmap=cmap, vmin=vmin, vmax=vmax, aspect="auto")
        ax.set_title(title, color="#f8fafc", fontsize=11, pad=10, fontweight="bold")
        ax.set_xticks(range(n_c))
        ax.set_xticklabels(col_labels, color="#cbd5e1", fontsize=8.5)
        ax.set_yticks(range(n_a))
        ax.set_yticklabels(shorts, color="#f1f5f9", fontsize=9)
        for i in range(n_a):
            for j in range(n_c):
                val = grid[i, j]
                norm = (val - vmin) / max(1e-6, vmax - vmin)
                is_light_bg = (norm < 0.45) if cmap.endswith("_r") else (norm > 0.55)
                txt_col = "#0f172a" if is_light_bg else "#f8fafc"
                ax.text(j, i, fmt.format(val), ha="center", va="center", color=txt_col, fontsize=8.5, fontweight="bold")
        cbar = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
        cbar.ax.yaxis.set_tick_params(color="#cbd5e1", labelcolor="#cbd5e1")

    fig.suptitle(
        "10-Helicopter Stress & Generalization Matrix (PPO vs PID, 10 Episodes/Cell)",
        color="#f8fafc",
        fontsize=13,
        fontweight="bold",
    )
    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, facecolor=fig.get_facecolor())
    plt.close(fig)


def run_fleet_benchmark(episodes: int = 10, base_seed: int = 100) -> dict[str, Any]:
    """Run complete 10-helicopter benchmark, stress tests, physics scaling, and charts."""
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    assist_results: dict[str, dict[str, Any]] = {}
    real_results: dict[str, dict[str, Any]] = {}
    wind_results: dict[str, dict[str, Any]] = {}
    gyro_results: dict[str, dict[str, Any]] = {}
    gates: dict[str, dict[str, Any]] = {}

    print(
        f"\n=== Running 10-Helicopter Fleet Benchmark ({len(AIRCRAFT_IDS)} aircraft, {episodes} eps/cell, base_seed={base_seed}) ===",
        flush=True,
    )

    for aid in AIRCRAFT_IDS:
        spec = AIRCRAFT_DB[aid]
        print(f"\n--- {spec['name']} ({aid}) ---", flush=True)

        ppo_assist_path = find_model_zip(aid, "assist")
        ppo_real_path = find_model_zip(aid, "real")
        if not ppo_assist_path.exists() or not ppo_real_path.exists():
            raise FileNotFoundError(
                f"Missing PPO checkpoint for {aid!r}: expected {ppo_assist_path} and {ppo_real_path}"
            )

        pilots: dict[str, Pilot] = {
            "random": RandomPilot(seed=42),
            "handsoff": HandsOffPilot(),
            "naive": NaivePilot(),
            "pid": PIDPilot(),
            "ppo_assist": PPOPilot(ppo_assist_path, name="PPO (S1 assist)", aircraft=aid),
            "ppo_real": PPOPilot(ppo_real_path, name="PPO (S2 real)", aircraft=aid),
        }

        # 1. Assist (lev=1.0)
        env_assist = HeliHoverEnv(aircraft=aid, lev_scale=1.0)
        assist_results[aid] = {}
        for pkey, pilot in pilots.items():
            assist_results[aid][pkey] = _round_eval(
                evaluate_pilot(pilot, env_assist, episodes=episodes, base_seed=base_seed)
            )
        env_assist.close()

        # 2. Real (lev=0.0)
        env_real = HeliHoverEnv(aircraft=aid, lev_scale=0.0)
        real_results[aid] = {}
        for pkey, pilot in pilots.items():
            real_results[aid][pkey] = _round_eval(
                evaluate_pilot(pilot, env_real, episodes=episodes, base_seed=base_seed)
            )
        env_real.close()

        # 3. Stress: 10 m/s Wind at lev=0.0
        env_wind = HeliHoverEnv(aircraft=aid, lev_scale=0.0, wind=(10.0, 0.0, 0.0))
        wind_results[aid] = {}
        for pkey in ("pid", "ppo_assist", "ppo_real"):
            wind_results[aid][pkey] = _round_eval(
                evaluate_pilot(pilots[pkey], env_wind, episodes=episodes, base_seed=base_seed)
            )
        env_wind.close()

        # 4. Stress: Gyro Failure (blind_rates) at lev=0.0
        env_gyro = HeliHoverEnv(aircraft=aid, lev_scale=0.0, obs_mode="blind_rates")
        gyro_results[aid] = {}
        for pkey in ("pid", "ppo_assist", "ppo_real"):
            gyro_results[aid][pkey] = _round_eval(
                evaluate_pilot(pilots[pkey], env_gyro, episodes=episodes, base_seed=base_seed)
            )
        env_gyro.close()

        # Acceptance Gates
        gate_assist = _check_gate(
            assist_results[aid]["ppo_assist"],
            assist_results[aid]["handsoff"],
            assist_results[aid]["random"],
            regime="assist",
        )
        gate_real = _check_gate(
            real_results[aid]["ppo_real"],
            real_results[aid]["handsoff"],
            real_results[aid]["random"],
            regime="real",
        )
        gates[aid] = {
            "assist": gate_assist,
            "real": gate_real,
            "all_passed": gate_assist["passed"] and gate_real["passed"],
        }

        a_m = assist_results[aid]["ppo_assist"]
        r_m = real_results[aid]["ppo_real"]
        print(
            f"  S1 Assist: surv={a_m['survival_s']:>5.2f}s rew={a_m['reward']:>7.1f} rmse={a_m['rmse_m']:>4.2f}m gate={'PASS' if gate_assist['passed'] else 'FAIL'}",
            flush=True,
        )
        print(
            f"  S2 Real:   surv={r_m['survival_s']:>5.2f}s rew={r_m['reward']:>7.1f} rmse={r_m['rmse_m']:>4.2f}m gate={'PASS' if gate_real['passed'] else 'FAIL'}",
            flush=True,
        )

    # Cross-aircraft zero-shot transfer (R44 -> Mi-8, lev=0.0)
    r44_to_mi8: dict[str, Any] = {}
    env_mi8 = HeliHoverEnv(aircraft="mi8", lev_scale=0.0)
    for key, variant, label in (
        ("ppo_r44_assist", "assist", "R44 PPO (S1 Assist) -> Mi-8"),
        ("ppo_r44_real", "real", "R44 PPO (S2 Real) -> Mi-8"),
    ):
        mp = find_model_zip("r44", variant)
        if mp.exists():
            r44_to_mi8[key] = _round_eval(
                evaluate_pilot(PPOPilot(mp, name=label, aircraft="r44"), env_mi8, episodes=episodes, base_seed=base_seed)
            )
    env_mi8.close()

    physics_scaling = collect_physics_scaling()
    all_passed = all(g["all_passed"] for g in gates.values())

    fleet_data: dict[str, Any] = {
        "episodes_per_cell": episodes,
        "base_seed": base_seed,
        "aircraft": list(AIRCRAFT_IDS),
        "all_gates_passed": all_passed,
        "gates": gates,
        "physics_scaling": physics_scaling,
        "assist": assist_results,
        "real": real_results,
        "stress": {
            "wind_10ms": wind_results,
            "gyro_fail": gyro_results,
            "r44_to_mi8_transfer": r44_to_mi8,
        },
    }

    out_json = DATA_DIR / "fleet_benchmark.json"
    out_json.write_text(json.dumps(fleet_data, indent=2), encoding="utf-8")
    print(f"\nSaved fleet benchmark JSON -> {out_json}", flush=True)

    p_scaling = CHARTS_DIR / "fleet_physics_scaling.png"
    p_comp = CHARTS_DIR / "fleet_comparison.png"
    p_stress = CHARTS_DIR / "fleet_stress_matrix.png"
    save_fleet_physics_scaling_png(physics_scaling, p_scaling)
    save_fleet_comparison_png(fleet_data, p_comp)
    save_fleet_stress_matrix_png(fleet_data, p_stress)
    print(f"Saved chart -> {p_scaling}", flush=True)
    print(f"Saved chart -> {p_comp}", flush=True)
    print(f"Saved chart -> {p_stress}", flush=True)
    print(f"Acceptance Gate Summary: {'ALL 20 MODELS PASSED' if all_passed else 'SOME MODELS FAILED'}", flush=True)
    return fleet_data


def main() -> None:
    p = argparse.ArgumentParser(description="Run Knowledge & Panic Matrix and 10-Helicopter Fleet Benchmark.")
    p.add_argument("--skip-train", action="store_true", help="Skip training ppo_r44_blind if it exists.")
    p.add_argument("--blind-steps", type=int, default=300_000)
    p.add_argument("--episodes", type=int, default=10)
    p.add_argument("--fleet", action="store_true", help="Also run 10-helicopter fleet benchmark & charts.")
    p.add_argument("--only-fleet", action="store_true", help="Run only the 10-helicopter fleet benchmark & charts.")
    p.add_argument("--all-suites", action="store_true", help="Run both R44 Panic Matrix and 10-helicopter fleet benchmark.")
    args = p.parse_args()

    if not args.only_fleet:
        if not args.skip_train or not (BLIND_PREFIX.with_suffix(".zip")).exists():
            train_blind_ppo(total_steps=args.blind_steps)
        run_matrix(episodes=args.episodes)

    if args.fleet or args.only_fleet or args.all_suites:
        run_fleet_benchmark(episodes=args.episodes)


if __name__ == "__main__":
    main()
