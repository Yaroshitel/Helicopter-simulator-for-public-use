"""Train PPO helicopter hover pilots (2-stage curriculum: lev=1.0 -> lev=0.0).

Usage (from repository root):
    rl\\.venv\\Scripts\\python.exe -m rl.train
    rl\\.venv\\Scripts\\python.exe -m rl.train --air mi8
    rl\\.venv\\Scripts\\python.exe -m rl.train --air all --stage1-steps 350000 --stage2-steps 400000
    rl\\.venv\\Scripts\\python.exe -m rl.train --stage2-wind 4.0
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import time
from typing import Any, Callable

import gymnasium as gym
import numpy as np
from stable_baselines3 import PPO
from stable_baselines3.common.callbacks import BaseCallback
from stable_baselines3.common.monitor import Monitor
from stable_baselines3.common.vec_env import DummyVecEnv, SubprocVecEnv, VecNormalize
import torch

from .env import HeliHoverEnv
from .sim import AIRCRAFT_IDS


# ==============================================================================
# LEAD ENGINEER HYPERPARAMETER BLOCK — Tweak these to experiment with PPO!
# ==============================================================================
PPO_CONFIG: dict[str, Any] = {
    # --- Curriculum & Environment ---
    "n_envs": 8,                  # Parallel helicopters flying at once
    "stage1_steps": 350_000,      # Stage 1 practice steps on lev=1.0 (assisted)
    "stage2_steps": 400_000,      # Stage 2 fine-tune steps on lev=0.0 (real unassisted)
    "stage2_wind_max": 0.0,       # Max random horizontal wind (m/s) in Stage 2 (0.0 = calm)
    "eval_freq": 25_000,          # Run a test flight every N env steps
    "seed": 42,

    # --- Neural Network Brain ---
    "net_arch": [64, 64],         # 2 hidden layers of 64 neurons (19 -> 64 -> 64 -> 4)

    # --- PPO Learning Knobs ---
    "learning_rate": 3e-4,        # Step size when nudging weights (too high = unstable)
    "n_steps": 1024,              # Steps collected per env before each update (8 * 1024 = 8192)
    "batch_size": 256,            # Minibatch size during gradient descent
    "n_epochs": 10,               # Passes over each collected batch
    "gamma": 0.99,                # Discount factor (0.99 = cares ~100 steps / 3.3s ahead)
    "gae_lambda": 0.95,           # Advantage smoothing (trades bias vs. variance)
    "clip_range": 0.2,            # "Proximal" safety leash: max policy change per update
    "ent_coef": 0.005,            # Exploration bonus (keeps trying slightly new stick moves)
    "vf_coef": 0.5,               # Weight on critic (value function) loss
    "max_grad_norm": 0.5,         # Gradient clipping ceiling to prevent exploding updates
}
# ==============================================================================

RL_DIR = Path(__file__).resolve().parent
MODELS_DIR = RL_DIR / "models"
RUNS_DIR = RL_DIR / "runs"


def model_prefix(aircraft: str, variant: str) -> Path:
    """Return organized checkpoint prefix `rl/models/<air>/ppo_<air>_<variant>`."""
    aid = aircraft.lower()
    return MODELS_DIR / aid / f"ppo_{aid}_{variant}"


def find_model_zip(aircraft: str, variant: str) -> Path:
    """Locate a saved PPO `.zip` in `rl/models/<air>/` with flat-directory fallback."""
    aid = aircraft.lower()
    nested = MODELS_DIR / aid / f"ppo_{aid}_{variant}.zip"
    if nested.exists():
        return nested
    flat = MODELS_DIR / f"ppo_{aid}_{variant}.zip"
    if flat.exists():
        return flat
    return nested


class RandomWindWrapper(gym.Wrapper):
    """Samples a constant horizontal wind vector per episode when `wind_max > 0`."""

    def __init__(self, env: gym.Env, wind_max: float = 0.0) -> None:
        super().__init__(env)
        self.wind_max = float(wind_max)

    def reset(
        self, *, seed: int | None = None, options: dict[str, Any] | None = None
    ) -> tuple[np.ndarray, dict[str, Any]]:
        opts = dict(options) if options else {}
        if self.wind_max > 0.0 and "wind" not in opts:
            # Let underlying env seed its RNG first if provided, or sample via np_random
            if seed is not None:
                rng = np.random.default_rng(seed + 99991)
            else:
                rng = self.env.unwrapped.np_random
            speed = float(rng.uniform(0.0, self.wind_max))
            angle = float(rng.uniform(0.0, 2.0 * math.pi))
            opts["wind"] = (speed * math.cos(angle), 0.0, speed * math.sin(angle))
        return self.env.reset(seed=seed, options=opts)


def make_env_fn(
    lev_scale: float,
    seed: int,
    rank: int,
    wind_max: float = 0.0,
    aircraft: str = "r44",
    mi8: bool | None = None,
) -> Callable[[], gym.Env]:
    air_arg: str | bool = ("mi8" if mi8 else "r44") if mi8 is not None else aircraft

    def _init() -> gym.Env:
        env: gym.Env = HeliHoverEnv(aircraft=air_arg, lev_scale=lev_scale)
        if wind_max > 0.0:
            env = RandomWindWrapper(env, wind_max=wind_max)
        env = Monitor(env)
        env.reset(seed=seed + rank)
        return env

    return _init


def build_vec_env(
    n_envs: int,
    lev_scale: float,
    seed: int,
    wind_max: float = 0.0,
    use_subproc: bool = True,
    aircraft: str = "r44",
) -> DummyVecEnv | SubprocVecEnv:
    fns = [
        make_env_fn(lev_scale, seed, i, wind_max=wind_max, aircraft=aircraft)
        for i in range(n_envs)
    ]
    if use_subproc and n_envs > 1:
        return SubprocVecEnv(fns)
    return DummyVecEnv(fns)


def evaluate_sb3_model(
    model: PPO,
    vec_norm: VecNormalize,
    lev_scale: float,
    episodes: int = 10,
    base_seed: int = 100,
    wind: tuple[float, float, float] = (0.0, 0.0, 0.0),
    aircraft: str = "r44",
) -> dict[str, float]:
    """Deterministic evaluation on true unnormalized HeliHoverEnv."""
    env = HeliHoverEnv(aircraft=aircraft, lev_scale=lev_scale, wind=wind)
    survivals, rewards, rmses, peak_tilts, jitters = [], [], [], [], []
    survived_full = 0

    for ep in range(episodes):
        obs, _ = env.reset(seed=base_seed + ep)
        ep_rew = 0.0
        sq_err = 0.0
        jit_sum = 0.0
        max_tilt = 0.0
        steps = 0

        while True:
            obs_norm = vec_norm.normalize_obs(obs)
            action, _ = model.predict(obs_norm, deterministic=True)
            obs, reward, terminated, truncated, info = env.step(action)
            ep_rew += reward
            sq_err += info["pos_err"] ** 2
            jit_sum += info["jitter"]
            if info["tilt_deg"] > max_tilt:
                max_tilt = info["tilt_deg"]
            steps += 1
            if terminated or truncated:
                if truncated and not terminated:
                    survived_full += 1
                break

        survivals.append(steps * env.step_dt)
        rewards.append(ep_rew)
        rmses.append(math.sqrt(sq_err / max(1, steps)))
        peak_tilts.append(max_tilt)
        jitters.append(jit_sum / max(1, steps))

    return {
        "survival_s": float(np.mean(survivals)),
        "reward": float(np.mean(rewards)),
        "rmse_m": float(np.mean(rmses)),
        "peak_tilt_deg": float(np.mean(peak_tilts)),
        "jitter": float(np.mean(jitters)),
        "success_rate": float(survived_full / episodes),
    }


class HoverEvalCallback(BaseCallback):
    """Periodically runs deterministic hover evaluations and saves best checkpoint."""

    def __init__(
        self,
        vec_norm: VecNormalize,
        lev_scale: float,
        eval_freq: int,
        save_prefix: Path,
        stage_name: str,
        step_offset: int = 0,
        episodes: int = 8,
        aircraft: str = "r44",
    ) -> None:
        super().__init__()
        self.vec_norm = vec_norm
        self.lev_scale = lev_scale
        self.eval_freq = eval_freq
        self.save_prefix = save_prefix
        self.stage_name = stage_name
        self.step_offset = step_offset
        self.episodes = episodes
        self.aircraft = aircraft
        self.best_reward = -1e9
        self.history: list[dict[str, Any]] = []
        self._last_eval_step = -eval_freq
        self._t0 = time.perf_counter()

    def _run_eval(self) -> None:
        metrics = evaluate_sb3_model(
            self.model,  # type: ignore[arg-type]
            self.vec_norm,
            lev_scale=self.lev_scale,
            episodes=self.episodes,
            aircraft=self.aircraft,
        )
        elapsed = time.perf_counter() - self._t0
        record = {
            "stage": self.stage_name,
            "stage_steps": int(self.num_timesteps),
            "total_steps": int(self.step_offset + self.num_timesteps),
            "elapsed_s": round(elapsed, 1),
            **{k: round(v, 4) for k, v in metrics.items()},
        }
        self.history.append(record)

        marker = ""
        if metrics["reward"] > self.best_reward:
            self.best_reward = metrics["reward"]
            self.model.save(str(self.save_prefix))
            self.vec_norm.save(str(self.save_prefix) + "_vecnorm.pkl")
            marker = " *best*"

        self.logger.record("eval/survival_s", metrics["survival_s"])
        self.logger.record("eval/reward", metrics["reward"])
        self.logger.record("eval/rmse_m", metrics["rmse_m"])
        self.logger.record("eval/peak_tilt_deg", metrics["peak_tilt_deg"])
        self.logger.record("eval/panic_jitter", metrics["jitter"])
        self.logger.record("eval/success_rate", metrics["success_rate"])
        self.logger.dump(self.num_timesteps)

        print(
            f"[{self.stage_name}] step={self.num_timesteps:>7,} "
            f"| survive={metrics['survival_s']:>5.2f}s "
            f"| rew={metrics['reward']:>7.1f} "
            f"| rmse={metrics['rmse_m']:>5.2f}m "
            f"| tilt={metrics['peak_tilt_deg']:>4.1f}° "
            f"| panic={metrics['jitter']:.3f} "
            f"| {elapsed:>5.1f}s{marker}",
            flush=True,
        )

    def _on_training_start(self) -> None:
        self._t0 = time.perf_counter()
        self._last_eval_step = 0
        self._run_eval()

    def _on_step(self) -> bool:
        if (self.num_timesteps - self._last_eval_step) >= self.eval_freq:
            self._last_eval_step = self.num_timesteps
            self._run_eval()
        return True

    def _on_training_end(self) -> None:
        if self.num_timesteps > self._last_eval_step:
            self._run_eval()


def train_curriculum(
    cfg: dict[str, Any],
    use_subproc: bool = True,
    stage_only: int | None = None,
    aircraft: str = "r44",
    save_history: bool = True,
) -> dict[str, Any]:
    """Run 2-stage PPO curriculum: Stage 1 (lev=1.0) -> Stage 2 (lev=0.0)."""
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    RUNS_DIR.mkdir(parents=True, exist_ok=True)

    # Keep CPU thread contention low when running multiple parallel env processes
    torch.set_num_threads(2)

    air = aircraft.lower()
    air_upper = air.upper()
    all_history: list[dict[str, Any]] = []
    stage1_prefix = model_prefix(air, "assist")
    stage2_prefix = model_prefix(air, "real")
    stage1_prefix.parent.mkdir(parents=True, exist_ok=True)
    tb_log_dir = str(RUNS_DIR / "tb")

    # ---- STAGE 1: Assisted (lev_scale = 1.0) ----
    if stage_only in (None, 1):
        print(
            f"\n=== Stage 1: Training PPO on {air_upper} (lev_scale=1.0) "
            f"for {cfg['stage1_steps']:,} steps ({cfg['n_envs']} envs) ===",
            flush=True,
        )
        raw_env1 = build_vec_env(
            n_envs=cfg["n_envs"],
            lev_scale=1.0,
            seed=cfg["seed"],
            wind_max=0.0,
            use_subproc=use_subproc,
            aircraft=air,
        )
        env1 = VecNormalize(raw_env1, norm_obs=True, norm_reward=True, clip_obs=10.0)

        model1 = PPO(
            policy="MlpPolicy",
            env=env1,
            learning_rate=cfg["learning_rate"],
            n_steps=cfg["n_steps"],
            batch_size=cfg["batch_size"],
            n_epochs=cfg["n_epochs"],
            gamma=cfg["gamma"],
            gae_lambda=cfg["gae_lambda"],
            clip_range=cfg["clip_range"],
            ent_coef=cfg["ent_coef"],
            vf_coef=cfg["vf_coef"],
            max_grad_norm=cfg["max_grad_norm"],
            policy_kwargs={"net_arch": dict(pi=cfg["net_arch"], vf=cfg["net_arch"])},
            tensorboard_log=tb_log_dir,
            seed=cfg["seed"],
            device="cpu",
            verbose=0,
        )

        cb1 = HoverEvalCallback(
            vec_norm=env1,
            lev_scale=1.0,
            eval_freq=cfg["eval_freq"],
            save_prefix=stage1_prefix,
            stage_name=f"{air_upper} S1 lev=1.0",
            step_offset=0,
            aircraft=air,
        )
        model1.learn(
            total_timesteps=cfg["stage1_steps"],
            callback=cb1,
            tb_log_name=f"ppo_{air}_stage1_assist",
        )
        all_history.extend(cb1.history)
        env1.close()

    # ---- STAGE 2: Real Unstable (lev_scale = 0.0, curriculum fine-tune) ----
    if stage_only in (None, 2):
        print(
            f"\n=== Stage 2: Fine-tuning PPO on real unstable {air_upper} (lev_scale=0.0, "
            f"wind_max={cfg['stage2_wind_max']} m/s) for {cfg['stage2_steps']:,} steps ===",
            flush=True,
        )
        raw_env2 = build_vec_env(
            n_envs=cfg["n_envs"],
            lev_scale=0.0,
            seed=cfg["seed"] + 1000,
            wind_max=cfg["stage2_wind_max"],
            use_subproc=use_subproc,
            aircraft=air,
        )
        stage1_vecnorm_path = Path(str(stage1_prefix) + "_vecnorm.pkl")
        if stage1_vecnorm_path.exists():
            env2 = VecNormalize.load(str(stage1_vecnorm_path), raw_env2)
            env2.training = True
            env2.norm_reward = True
        else:
            env2 = VecNormalize(raw_env2, norm_obs=True, norm_reward=True, clip_obs=10.0)

        stage1_zip = Path(str(stage1_prefix) + ".zip")
        if stage1_zip.exists():
            model2 = PPO.load(
                str(stage1_prefix),
                env=env2,
                device="cpu",
                tensorboard_log=tb_log_dir,
                custom_objects={
                    "learning_rate": cfg["learning_rate"] * 0.7,
                    "ent_coef": cfg["ent_coef"],
                },
            )
        else:
            model2 = PPO(
                policy="MlpPolicy",
                env=env2,
                learning_rate=cfg["learning_rate"],
                n_steps=cfg["n_steps"],
                batch_size=cfg["batch_size"],
                n_epochs=cfg["n_epochs"],
                gamma=cfg["gamma"],
                gae_lambda=cfg["gae_lambda"],
                clip_range=cfg["clip_range"],
                ent_coef=cfg["ent_coef"],
                vf_coef=cfg["vf_coef"],
                max_grad_norm=cfg["max_grad_norm"],
                policy_kwargs={"net_arch": dict(pi=cfg["net_arch"], vf=cfg["net_arch"])},
                tensorboard_log=tb_log_dir,
                seed=cfg["seed"] + 1000,
                device="cpu",
                verbose=0,
            )

        cb2 = HoverEvalCallback(
            vec_norm=env2,
            lev_scale=0.0,
            eval_freq=cfg["eval_freq"],
            save_prefix=stage2_prefix,
            stage_name=f"{air_upper} S2 lev=0.0",
            step_offset=cfg["stage1_steps"] if stage_only is None else 0,
            aircraft=air,
        )
        model2.learn(
            total_timesteps=cfg["stage2_steps"],
            callback=cb2,
            tb_log_name=f"ppo_{air}_stage2_real",
        )
        all_history.extend(cb2.history)
        env2.close()

    summary = {"aircraft": air, "config": cfg, "history": all_history}
    if save_history:
        hist_path = RUNS_DIR / f"ppo_{air}_history.json"
        hist_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
        print(f"\nSaved training history -> {hist_path}")
    return summary


def main() -> None:
    p = argparse.ArgumentParser(description="Train 2-stage PPO helicopter hover pilot.")
    p.add_argument(
        "--air",
        choices=[*AIRCRAFT_IDS, "all"],
        default="r44",
        help="Helicopter ID to train (or 'all' for all 10 helicopters).",
    )
    p.add_argument("--mi8", action="store_true", help="Alias for --air mi8.")
    p.add_argument("--stage1-steps", type=int, default=PPO_CONFIG["stage1_steps"])
    p.add_argument("--stage2-steps", type=int, default=PPO_CONFIG["stage2_steps"])
    p.add_argument("--stage2-wind", type=float, default=PPO_CONFIG["stage2_wind_max"])
    p.add_argument("--eval-freq", type=int, default=PPO_CONFIG["eval_freq"])
    p.add_argument("--n-envs", type=int, default=PPO_CONFIG["n_envs"])
    p.add_argument("--seed", type=int, default=PPO_CONFIG["seed"])
    p.add_argument("--lr", type=float, default=PPO_CONFIG["learning_rate"])
    p.add_argument("--ent-coef", type=float, default=PPO_CONFIG["ent_coef"])
    p.add_argument("--gamma", type=float, default=PPO_CONFIG["gamma"])
    p.add_argument("--clip", type=float, default=PPO_CONFIG["clip_range"])
    p.add_argument("--stage-only", type=int, choices=[1, 2], default=None)
    p.add_argument("--no-history", action="store_true", help="Disable writing rl/runs/ppo_{air}_history.json.")
    p.add_argument("--dummy-vec", action="store_true", help="Use DummyVecEnv instead of SubprocVecEnv.")
    args = p.parse_args()

    cfg = dict(PPO_CONFIG)
    cfg.update(
        stage1_steps=args.stage1_steps,
        stage2_steps=args.stage2_steps,
        stage2_wind_max=args.stage2_wind,
        eval_freq=args.eval_freq,
        n_envs=args.n_envs,
        seed=args.seed,
        learning_rate=args.lr,
        ent_coef=args.ent_coef,
        gamma=args.gamma,
        clip_range=args.clip,
    )
    air_choice = "mi8" if args.mi8 else args.air
    targets = list(AIRCRAFT_IDS) if air_choice == "all" else [air_choice]
    for aid in targets:
        train_curriculum(
            cfg,
            use_subproc=not args.dummy_vec,
            stage_only=args.stage_only,
            aircraft=aid,
            save_history=not args.no_history,
        )


if __name__ == "__main__":
    main()
