"""Evaluate classical (or RL) pilots on `HeliHoverEnv` and print a clean scoreboard.

Usage examples (from repository root):
    rl\\.venv\\Scripts\\python.exe -m rl.eval_pilot --pilot random --lev 1.0
    rl\\.venv\\Scripts\\python.exe -m rl.eval_pilot --pilot naive --lev 1.0
    rl\\.venv\\Scripts\\python.exe -m rl.eval_pilot --pilot pid --lev 0.0
    rl\\.venv\\Scripts\\python.exe -m rl.eval_pilot --pilot all --air mi8 --lev 0.0 --episodes 10
    rl\\.venv\\Scripts\\python.exe -m rl.eval_pilot --air all --lev 0.0 --json rl/docs/eval_real.json
"""

from __future__ import annotations

import argparse
from collections import Counter
import json
import math
from pathlib import Path
from typing import Any

import numpy as np

from .baselines import HandsOffPilot, NaivePilot, PIDPilot, Pilot, RandomPilot
from .env import HeliHoverEnv
from .sim import AIRCRAFT_DB, AIRCRAFT_IDS
from .train import find_model_zip


class PPOPilot:
    """Wrapper around a saved Stable-Baselines3 PPO checkpoint (+ VecNormalize)."""

    def __init__(
        self,
        model_path: str | Path,
        name: str | None = None,
        aircraft: str = "r44",
    ) -> None:
        from stable_baselines3 import PPO
        from stable_baselines3.common.vec_env import DummyVecEnv, VecNormalize

        p = Path(model_path)
        prefix = p.with_suffix("") if p.suffix == ".zip" else p
        self.name = name or prefix.name
        self.aircraft = aircraft
        self.model = PPO.load(str(prefix), device="cpu")
        vecnorm_path = Path(str(prefix) + "_vecnorm.pkl")
        if vecnorm_path.exists():
            dummy = DummyVecEnv([lambda: HeliHoverEnv(aircraft=aircraft)])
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
    survived_full = 0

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
                elif truncated:
                    survived_full += 1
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
        "success_rate": float(survived_full / max(1, episodes)),
        "top_outcome": f"{top_outcome} ({top_count}/{episodes})",
    }


def make_pilot(key: str, model_path: str | None = None, aircraft: str = "r44") -> Pilot:
    if key == "random":
        return RandomPilot(seed=42)
    if key == "handsoff":
        return HandsOffPilot()
    if key == "naive":
        return NaivePilot()
    if key == "pid":
        return PIDPilot()
    if key == "ppo":
        default_path = Path(__file__).resolve().parent / "models" / f"ppo_{aircraft}_real.zip"
        return PPOPilot(model_path or default_path, aircraft=aircraft)
    raise ValueError(f"Unknown pilot {key!r}")


def _eval_aircraft(
    aid: str,
    pilot_choice: str,
    model_path: str | None,
    episodes: int,
    lev_scale: float,
    wind: tuple[float, float, float],
    obs_mode: str,
) -> dict[str, Any]:
    spec = AIRCRAFT_DB[aid]
    env = HeliHoverEnv(
        aircraft=aid,
        lev_scale=lev_scale,
        wind=wind,
        obs_mode=obs_mode,
    )

    pilots: list[Pilot] = []
    if pilot_choice == "all":
        pilots.extend([make_pilot(k, aircraft=aid) for k in ("random", "handsoff", "naive", "pid")])
        for variant, label in (
            ("assist", "PPO (S1 assist)"),
            ("real", "PPO (S2 real)"),
        ):
            mpath = find_model_zip(aid, variant)
            if mpath.exists():
                pilots.append(PPOPilot(mpath, name=label, aircraft=aid))
    else:
        pilots.append(make_pilot(pilot_choice, model_path=model_path, aircraft=aid))

    print(
        f"\n=== Hover Benchmark | {spec['name']} ({aid}) | lev_scale={lev_scale} | "
        f"wind={wind} | obs={obs_mode} | {episodes} eps ==="
    )
    header = (
        f"{'Pilot':<16} {'Survive':>8} {'Reward':>9} {'RMSE':>8} "
        f"{'PeakTilt':>9} {'Panic':>7}  {'Most Common End'}"
    )
    print(header)
    print("-" * len(header))

    rows: list[dict[str, Any]] = []
    for pilot in pilots:
        try:
            r = evaluate_pilot(pilot, env, episodes=episodes)
            rows.append(r)
            print(
                f"{r['name']:<16} {r['survival_s']:>7.2f}s {r['reward']:>9.1f} "
                f"{r['rmse_m']:>7.2f}m {r['peak_tilt_deg']:>8.1f}° {r['jitter']:>7.3f}  "
                f"{r['top_outcome']}"
            )
        except NotImplementedError as exc:
            print(f"{pilot.name:<16}  [TODO] {exc}")
    print()
    env.close()

    return {
        "aircraft": aid,
        "name": spec["name"],
        "lev_scale": lev_scale,
        "wind": list(wind),
        "obs_mode": obs_mode,
        "episodes": episodes,
        "pilots": rows,
    }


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
        help="Self-leveling scale (1.0 = Godot assist, 0.0 = real unassisted).",
    )
    p.add_argument(
        "--air",
        choices=[*AIRCRAFT_IDS, "all"],
        default="r44",
        help="Helicopter ID to evaluate (or 'all' for all 10 helicopters).",
    )
    p.add_argument("--mi8", action="store_true", help="Alias for --air mi8.")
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
    p.add_argument(
        "--json",
        type=str,
        default=None,
        help="Optional output path to write structured JSON results.",
    )
    args = p.parse_args()

    air_choice = "mi8" if args.mi8 else args.air
    targets = list(AIRCRAFT_IDS) if air_choice == "all" else [air_choice]
    obs_mode = "blind_rates" if args.blind else "full"
    wind_tuple = (float(args.wind[0]), float(args.wind[1]), float(args.wind[2]))

    all_results: list[dict[str, Any]] = []
    for aid in targets:
        res = _eval_aircraft(
            aid=aid,
            pilot_choice=args.pilot,
            model_path=args.model,
            episodes=args.episodes,
            lev_scale=args.lev,
            wind=wind_tuple,
            obs_mode=obs_mode,
        )
        all_results.append(res)

    if args.json:
        out_path = Path(args.json)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        payload: Any = all_results[0] if len(all_results) == 1 else {"results": all_results}
        out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print(f"Saved JSON results -> {out_path}")


if __name__ == "__main__":
    main()
