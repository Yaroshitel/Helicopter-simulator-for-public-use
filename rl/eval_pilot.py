"""Evaluate classical (or RL) pilots on `HeliHoverEnv` and print a clean scoreboard.

Usage examples (from repository root):
    rl\\.venv\\Scripts\\python.exe -m rl.eval_pilot --pilot random --lev 1.0
    rl\\.venv\\Scripts\\python.exe -m rl.eval_pilot --pilot naive --lev 1.0
    rl\\.venv\\Scripts\\python.exe -m rl.eval_pilot --pilot pid --lev 0.0
    rl\\.venv\\Scripts\\python.exe -m rl.eval_pilot --pilot all --lev 0.0 --episodes 10
"""

from __future__ import annotations

import argparse
from collections import Counter
import math
from pathlib import Path
from typing import Any

import numpy as np

from .baselines import HandsOffPilot, NaivePilot, PIDPilot, Pilot, RandomPilot
from .env import HeliHoverEnv


class PPOPilot:
    """Wrapper around a saved Stable-Baselines3 PPO checkpoint (+ VecNormalize)."""

    def __init__(self, model_path: str | Path, name: str | None = None) -> None:
        from stable_baselines3 import PPO
        from stable_baselines3.common.vec_env import DummyVecEnv, VecNormalize

        p = Path(model_path)
        prefix = p.with_suffix("") if p.suffix == ".zip" else p
        self.name = name or prefix.name
        self.model = PPO.load(str(prefix), device="cpu")
        vecnorm_path = Path(str(prefix) + "_vecnorm.pkl")
        if vecnorm_path.exists():
            dummy = DummyVecEnv([lambda: HeliHoverEnv()])
            self.vec_norm: VecNormalize | None = VecNormalize.load(str(vecnorm_path), dummy)
            self.vec_norm.training = False
            self.vec_norm.norm_reward = False
        else:
            self.vec_norm = None

    def reset(self, trim_coll_norm: float = 0.0794) -> None:
        pass

    def act(self, obs: np.ndarray) -> np.ndarray:
        inp = self.vec_norm.normalize_obs(obs) if self.vec_norm is not None else obs
        action, _ = self.model.predict(inp, deterministic=True)
        return np.asarray(action, dtype=np.float32)


def evaluate_pilot(
    pilot: Pilot,
    env: HeliHoverEnv,
    episodes: int = 10,
    base_seed: int = 100,
) -> dict[str, Any]:
    """Run `episodes` deterministic rollouts and aggregate hover & panic metrics."""
    survivals: list[float] = []
    rewards: list[float] = []
    rmses: list[float] = []
    peak_tilts: list[float] = []
    jitters: list[float] = []
    outcomes: Counter[str] = Counter()

    for ep in range(episodes):
        obs, _ = env.reset(seed=base_seed + ep)
        pilot.reset(trim_coll_norm=float(env._ep_trim["coll_norm"]))

        ep_rew = 0.0
        sq_err_sum = 0.0
        jitter_sum = 0.0
        peak_tilt = 0.0
        steps = 0
        end_label = "Survived 20s"

        while True:
            action = pilot.act(obs)
            obs, reward, terminated, truncated, info = env.step(action)
            ep_rew += reward
            sq_err_sum += info["pos_err"] ** 2
            jitter_sum += info["jitter"]
            if info["tilt_deg"] > peak_tilt:
                peak_tilt = info["tilt_deg"]
            steps += 1

            if terminated or truncated:
                if terminated:
                    reason = info["crash_reason"] or "Crash"
                    end_label = reason.split("(")[0].strip()
                break

        survivals.append(steps * env.step_dt)
        rewards.append(ep_rew)
        rmses.append(math.sqrt(sq_err_sum / max(1, steps)))
        peak_tilts.append(peak_tilt)
        jitters.append(jitter_sum / max(1, steps))
        outcomes[end_label] += 1

    top_outcome, top_count = outcomes.most_common(1)[0]
    return {
        "name": pilot.name,
        "survival_s": float(np.mean(survivals)),
        "reward": float(np.mean(rewards)),
        "rmse_m": float(np.mean(rmses)),
        "peak_tilt_deg": float(np.mean(peak_tilts)),
        "jitter": float(np.mean(jitters)),
        "top_outcome": f"{top_outcome} ({top_count}/{episodes})",
    }


def make_pilot(key: str, model_path: str | None = None) -> Pilot:
    if key == "random":
        return RandomPilot(seed=42)
    if key == "handsoff":
        return HandsOffPilot()
    if key == "naive":
        return NaivePilot()
    if key == "pid":
        return PIDPilot()
    if key == "ppo":
        default_path = Path(__file__).resolve().parent / "models" / "ppo_r44_real.zip"
        return PPOPilot(model_path or default_path)
    raise ValueError(f"Unknown pilot {key!r}")


def main() -> None:
    p = argparse.ArgumentParser(description="Benchmark helicopter hover pilots.")
    p.add_argument(
        "--pilot",
        choices=["random", "handsoff", "naive", "pid", "ppo", "all"],
        default="all",
        help="Which pilot(s) to evaluate.",
    )
    p.add_argument(
        "--model",
        type=str,
        default=None,
        help="Path to a saved PPO model .zip (for --pilot ppo).",
    )
    p.add_argument("--episodes", type=int, default=10, help="Number of eval episodes.")
    p.add_argument(
        "--lev",
        type=float,
        default=1.0,
        help="Self-leveling scale (1.0 = Godot assist, 0.0 = real unstable R44).",
    )
    p.add_argument("--mi8", action="store_true", help="Fly Mi-8 instead of R44.")
    p.add_argument(
        "--wind",
        type=float,
        nargs=3,
        default=(0.0, 0.0, 0.0),
        metavar=("WX", "WY", "WZ"),
        help="Constant wind vector in m/s (e.g. --wind 6 0 0).",
    )
    p.add_argument(
        "--blind",
        action="store_true",
        help="Mask angular spin rates (obs_mode='blind_rates').",
    )
    args = p.parse_args()

    aircraft = "Mi-8" if args.mi8 else "R44"
    obs_mode = "blind_rates" if args.blind else "full"
    env = HeliHoverEnv(
        mi8=args.mi8,
        lev_scale=args.lev,
        wind=tuple(args.wind),
        obs_mode=obs_mode,
    )

    pilots: list[Pilot] = []
    if args.pilot == "all":
        pilots.extend([make_pilot(k) for k in ("random", "handsoff", "naive", "pid")])
        models_dir = Path(__file__).resolve().parent / "models"
        for fname, label in (
            ("ppo_r44_assist.zip", "PPO (S1 assist)"),
            ("ppo_r44_real.zip", "PPO (S2 real)"),
        ):
            mpath = models_dir / fname
            if mpath.exists():
                pilots.append(PPOPilot(mpath, name=label))
    else:
        pilots.append(make_pilot(args.pilot, model_path=args.model))

    print(
        f"\n=== Hover Benchmark | {aircraft} | lev_scale={args.lev} | "
        f"wind={tuple(args.wind)} | obs={obs_mode} | {args.episodes} eps ==="
    )
    header = (
        f"{'Pilot':<16} {'Survive':>8} {'Reward':>9} {'RMSE':>8} "
        f"{'PeakTilt':>9} {'Panic':>7}  {'Most Common End'}"
    )
    print(header)
    print("-" * len(header))

    for pilot in pilots:
        try:
            r = evaluate_pilot(pilot, env, episodes=args.episodes)
            print(
                f"{r['name']:<16} {r['survival_s']:>7.2f}s {r['reward']:>9.1f} "
                f"{r['rmse_m']:>7.2f}m {r['peak_tilt_deg']:>8.1f}° {r['jitter']:>7.3f}  "
                f"{r['top_outcome']}"
            )
        except NotImplementedError as exc:
            print(f"{pilot.name:<16}  [TODO] {exc}")
    print()


if __name__ == "__main__":
    main()
