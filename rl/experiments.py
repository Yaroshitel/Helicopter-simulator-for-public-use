"""Phase 5: "Knowledge & Panic" Matrix — trains a blind-rate PPO pilot and benchmarks
all 6 pilots across 5 progressively harder flight scenarios (300 total flights).

Usage (from repository root):
    rl\\.venv\\Scripts\\python.exe -m rl.experiments
    rl\\.venv\\Scripts\\python.exe -m rl.experiments --skip-train
"""

from __future__ import annotations

import argparse
import json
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

from .baselines import NaivePilot, PIDPilot, Pilot, RandomPilot
from .env import HeliHoverEnv
from .eval_pilot import PPOPilot, evaluate_pilot
from .train import MODELS_DIR, PPO_CONFIG, RUNS_DIR

BLIND_PREFIX = MODELS_DIR / "ppo_r44_blind"


def _make_blind_env(seed: int, rank: int):
    def _init() -> gym.Env:
        env: gym.Env = HeliHoverEnv(mi8=False, lev_scale=0.0, obs_mode="blind_rates")
        env = Monitor(env)
        env.reset(seed=seed + rank)
        return env
    return _init


def train_blind_ppo(total_steps: int = 300_000, n_envs: int = 8, seed: int = 77) -> None:
    """Train a PPO pilot from scratch on lev=0.0 with angular spin rates unplugged."""
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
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
    for key, fname, label in (
        ("ppo_blind", "ppo_r44_blind.zip", "PPO (Blind-Trained)"),
        ("ppo_assist", "ppo_r44_assist.zip", "PPO (S1 Assist)"),
        ("ppo_real", "ppo_r44_real.zip", "PPO (S2 Real)"),
    ):
        p = MODELS_DIR / fname
        if p.exists():
            pilots.append((key, PPOPilot(p, name=label)))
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
                txt_col = "#0f172a" if norm > 0.55 else "#f8fafc"
                ax.text(j, i, fmt.format(val), ha="center", va="center", color=txt_col, fontsize=9, fontweight="bold")
        cbar = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
        cbar.ax.yaxis.set_tick_params(color="#cbd5e1", labelcolor="#cbd5e1")

    fig.suptitle("Helicopter RL — Knowledge & Panic Matrix (10-Episode Averages)", color="#f8fafc", fontsize=13, fontweight="bold")
    fig.tight_layout()
    fig.savefig(out_path, facecolor=fig.get_facecolor())
    plt.close(fig)


def run_matrix(episodes: int = 10) -> dict[str, Any]:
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

    out_json = RUNS_DIR / "panic_matrix.json"
    out_json.write_text(json.dumps(results, indent=2), encoding="utf-8")
    out_png = RUNS_DIR / "panic_matrix.png"
    save_heatmap_png(results, out_png)
    print(f"\nSaved matrix JSON -> {out_json}", flush=True)
    print(f"Saved heatmap PNG -> {out_png}", flush=True)
    return results


def main() -> None:
    p = argparse.ArgumentParser(description="Run Phase 5 Knowledge & Panic Matrix.")
    p.add_argument("--skip-train", action="store_true", help="Skip training ppo_r44_blind if it exists.")
    p.add_argument("--blind-steps", type=int, default=300_000)
    p.add_argument("--episodes", type=int, default=10)
    args = p.parse_args()

    if not args.skip_train or not (BLIND_PREFIX.with_suffix(".zip")).exists():
        train_blind_ppo(total_steps=args.blind_steps)
    run_matrix(episodes=args.episodes)


if __name__ == "__main__":
    main()
