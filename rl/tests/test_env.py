"""Unit tests for `HeliHoverEnv` (`rl/env.py`)."""

from __future__ import annotations

import math
import sys
import warnings
from pathlib import Path

import numpy as np
import pytest
from gymnasium.utils.env_checker import check_env

# Allow running pytest from either repo root, `rl/`, or elsewhere
RL_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = RL_DIR.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from rl.env import HeliHoverEnv
from rl.sim import AIRCRAFT_IDS, Quat


REQUIRED_INFO_KEYS = {
    "r_total",
    "r_pos",
    "r_vel",
    "r_att",
    "r_smooth",
    "r_crash",
    "pos_err",
    "agl",
    "tilt_deg",
    "jitter",
    "crashed",
    "crash_reason",
    "vrs",
    "rpm_pct",
}


@pytest.mark.parametrize(
    "kwargs",
    [
        *[{"aircraft": air, "lev_scale": 1.0, "obs_mode": "full"} for air in AIRCRAFT_IDS],
        {"aircraft": "r44", "lev_scale": 0.0, "obs_mode": "full"},
        {"aircraft": "r44", "lev_scale": 1.0, "obs_mode": "blind_rates"},
        {"mi8": False, "lev_scale": 1.0, "obs_mode": "full"},
        {"mi8": True, "lev_scale": 1.0, "obs_mode": "full"},
    ],
)
def test_gymnasium_check_env(kwargs: dict) -> None:
    """Official Gymnasium env_checker passes with zero warnings across configs."""
    env = HeliHoverEnv(**kwargs)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        check_env(env, skip_render_check=True)
    # Filter out any non-gymnasium deprecation noise if present, fail on gym UserWarnings
    gym_warnings = [w for w in caught if issubclass(w.category, UserWarning)]
    assert not gym_warnings, f"check_env emitted warnings: {[str(w.message) for w in gym_warnings]}"
    env.close()


def test_seed_determinism() -> None:
    """Resetting with the same seed and replaying identical actions is bit-exact."""
    env1 = HeliHoverEnv(mi8=False, lev_scale=1.0, spawn_noise=1.0)
    env2 = HeliHoverEnv(mi8=False, lev_scale=1.0, spawn_noise=1.0)

    obs1, info1 = env1.reset(seed=42)
    obs2, info2 = env2.reset(seed=42)
    np.testing.assert_array_equal(obs1, obs2)
    assert info1 == info2

    rng = np.random.default_rng(12345)
    for _ in range(40):
        act = rng.uniform(-1.0, 1.0, size=(4,)).astype(np.float32)
        o1, r1, t1, tr1, i1 = env1.step(act)
        o2, r2, t2, tr2, i2 = env2.step(act)
        np.testing.assert_array_equal(o1, o2)
        assert r1 == r2
        assert t1 == t2
        assert tr1 == tr2
        assert i1 == i2
        if t1 or tr1:
            break


def test_obs_mode_blind_rates() -> None:
    """obs_mode='blind_rates' zeros angular velocity slots [10:13] even during fast spin."""
    env_full = HeliHoverEnv(obs_mode="full", spawn_noise=0.0)
    env_blind = HeliHoverEnv(obs_mode="blind_rates", spawn_noise=0.0)

    env_full.reset(seed=7)
    env_blind.reset(seed=7)

    # Apply strong cyclic + pedal roll/yaw command to excite angular rates
    spin_action = np.array([0.8, -0.6, env_full.trim["coll_norm"], 0.9], dtype=np.float32)
    for _ in range(10):
        obs_full, _, _, _, _ = env_full.step(spin_action)
        obs_blind, _, _, _, _ = env_blind.step(spin_action)

    # Full mode clearly sees nonzero body angular rates
    assert np.linalg.norm(obs_full[10:13]) > 0.1
    # Blind mode strictly zeros indices 10..12 while keeping all other channels identical
    np.testing.assert_array_equal(obs_blind[10:13], np.zeros(3, dtype=np.float32))
    np.testing.assert_allclose(obs_blind[:10], obs_full[:10], atol=1e-6)
    np.testing.assert_allclose(obs_blind[13:], obs_full[13:], atol=1e-6)

    with pytest.raises(ValueError):
        HeliHoverEnv(obs_mode="invalid_mode")


def test_heading_aligned_target_error() -> None:
    """Target error obs[0:3] is expressed in heading-aligned frame (+x right, +y up, -z forward)."""
    env = HeliHoverEnv(spawn_noise=0.0, target_pos=(0.0, 10.0, 0.0))
    env.reset(seed=0)

    # Rotate yaw by +90 deg (nose points along -X, right side along -Z, aft along +X)
    q = Quat.from_axis_angle((0.0, 1.0, 0.0), math.pi / 2.0)
    env.sim.q.set(q.x, q.y, q.z, q.w)

    # Place heli at (+5, 10, 0) so target is 5m ahead of nose (-X in world)
    env.sim.p.set(5.0, 10.0, 0.0)
    obs, *_ = env._build_obs_and_metrics()
    np.testing.assert_allclose(obs[0:3], [0.0, 0.0, -0.5], atol=1e-5)

    # Place heli at (0, 10, +5) so target is 5m to pilot's right (-Z in world)
    env.sim.p.set(0.0, 10.0, 5.0)
    obs, *_ = env._build_obs_and_metrics()
    np.testing.assert_allclose(obs[0:3], [0.5, 0.0, 0.0], atol=1e-5)


@pytest.mark.parametrize("air", AIRCRAFT_IDS)
def test_trimmed_hover_truncation(air: str) -> None:
    """All 10 helicopters hold trimmed hover for full 20s -> truncated=True, terminated=False."""
    env = HeliHoverEnv(aircraft=air, lev_scale=0.0, spawn_noise=0.0, max_episode_sec=20.0)
    assert env.aircraft == air
    obs, info = env.reset(seed=0)
    assert obs.shape == (19,)
    assert obs.dtype == np.float32
    assert info["pos_err"] < 1e-6

    total_reward = 0.0
    terminated = False
    truncated = False
    steps = 0
    while not (terminated or truncated):
        obs, reward, terminated, truncated, info = env.step(env.trim_action)
        total_reward += reward
        steps += 1
        assert REQUIRED_INFO_KEYS.issubset(info.keys())

    assert steps == env.max_steps == 600
    assert terminated is False
    assert truncated is True
    assert info["crashed"] is False
    assert info["r_crash"] == 0.0
    assert info["pos_err"] < 0.02
    assert total_reward > 2350.0  # near max 4.0 * 600 = 2400.0
    env.close()


@pytest.mark.parametrize("mi8", [False, True])
def test_trimmed_hover_truncation_and_mi8_smoke(mi8: bool) -> None:
    """Backwards-compatibility smoke check: `mi8=False/True` maps to R44/Mi-8 trimmed hover."""
    env = HeliHoverEnv(mi8=mi8, lev_scale=0.0, spawn_noise=0.0, max_episode_sec=20.0)
    assert env.aircraft == ("mi8" if mi8 else "r44")
    obs, info = env.reset(seed=0)
    assert obs.shape == (19,)
    assert obs.dtype == np.float32
    assert info["pos_err"] < 1e-6

    total_reward = 0.0
    terminated = False
    truncated = False
    steps = 0
    while not (terminated or truncated):
        obs, reward, terminated, truncated, info = env.step(env.trim_action)
        total_reward += reward
        steps += 1
        assert REQUIRED_INFO_KEYS.issubset(info.keys())

    assert steps == env.max_steps == 600
    assert terminated is False
    assert truncated is True
    assert info["crashed"] is False
    assert info["r_crash"] == 0.0
    assert info["pos_err"] < 0.02
    assert total_reward > 2350.0  # near max 4.0 * 600 = 2400.0
    env.close()


def test_termination_modes() -> None:
    """Verify terminated=True (and truncated=False) on ground strike, extreme tilt, and OOB."""
    # 1. Ground strike via zero collective dive
    env = HeliHoverEnv(spawn_noise=0.0, max_episode_sec=20.0)
    env.reset(seed=1)
    dive_act = np.array([0.0, 0.0, -1.0, 0.0], dtype=np.float32)
    terminated = False
    truncated = False
    info: dict = {}
    for _ in range(env.max_steps):
        _, _, terminated, truncated, info = env.step(dive_act)
        if terminated or truncated:
            break
    assert terminated is True
    assert truncated is False
    assert info["crashed"] is True
    assert info["r_crash"] == -env.CRASH_PENALTY
    assert info["crash_reason"] != ""

    # 2. Excessive tilt (> 75 deg) via full roll cyclic with lev_scale=0.0
    env_tilt = HeliHoverEnv(lev_scale=0.0, spawn_noise=0.0, max_episode_sec=20.0)
    env_tilt.reset(seed=2)
    roll_act = np.array([1.0, 0.0, env_tilt.trim["coll_norm"], 0.0], dtype=np.float32)
    terminated = False
    truncated = False
    for _ in range(env_tilt.max_steps):
        _, _, terminated, truncated, info = env_tilt.step(roll_act)
        if terminated or truncated:
            break
    assert terminated is True
    assert truncated is False
    assert info["r_crash"] == -env_tilt.CRASH_PENALTY
    assert "attitude" in info["crash_reason"].lower() or info["sim_crashed"]

    # 3. Out-of-bounds (> 25 m) via full collective climb
    env_oob = HeliHoverEnv(lev_scale=1.0, spawn_noise=0.0, max_episode_sec=20.0)
    env_oob.reset(seed=3)
    climb_act = np.array([0.0, 0.0, 1.0, 0.0], dtype=np.float32)
    terminated = False
    truncated = False
    for _ in range(env_oob.max_steps):
        _, _, terminated, truncated, info = env_oob.step(climb_act)
        if terminated or truncated:
            break
    assert terminated is True
    assert truncated is False
    assert "out of bounds" in info["crash_reason"].lower()


def test_reward_ordering_anti_hacking() -> None:
    """Steady trimmed hover > hands-off bad action > random thrashing > immediate crash."""

    def rollout_return(action_fn, *, spawn_noise: float = 0.25, seed: int = 10) -> float:
        env = HeliHoverEnv(lev_scale=1.0, spawn_noise=spawn_noise, max_episode_sec=20.0)
        env.reset(seed=seed)
        total = 0.0
        for step_idx in range(env.max_steps):
            act = action_fn(env, step_idx)
            _, r, term, trunc, _ = env.step(act)
            total += r
            if term or trunc:
                break
        return total

    # 1. Steady trimmed hover (clean)
    ret_steady = rollout_return(lambda e, _: e.trim_action, spawn_noise=0.0, seed=10)

    # 2. Hands-off bad action (mis-trimmed collective + slight roll offset -> drifts off)
    ret_bad_const = rollout_return(
        lambda e, _: np.clip(
            e.trim_action + np.array([0.05, 0.0, 0.06, 0.0], dtype=np.float32),
            -1.0,
            1.0,
        ),
        spawn_noise=0.25,
        seed=10,
    )

    # 3. Random thrashing (averaged over 5 seeds to eliminate variance)
    rng = np.random.default_rng(99)
    ret_random = float(
        np.mean(
            [
                rollout_return(
                    lambda e, _: rng.uniform(-1.0, 1.0, size=(4,)).astype(np.float32),
                    spawn_noise=0.25,
                    seed=10 + s,
                )
                for s in range(5)
            ]
        )
    )

    # 4. Immediate crash (zero collective + full roll dive into ground / mast bump)
    ret_crash = rollout_return(
        lambda e, _: np.array([1.0, 1.0, -1.0, 0.0], dtype=np.float32),
        spawn_noise=0.25,
        seed=10,
    )

    assert ret_steady > ret_bad_const > ret_random > ret_crash, (
        f"Expected steady ({ret_steady:.1f}) > bad_const ({ret_bad_const:.1f}) "
        f"> random ({ret_random:.1f}) > crash ({ret_crash:.1f})"
    )
