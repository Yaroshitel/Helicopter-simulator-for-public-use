"""Classical (non-ML) helicopter hover pilots — Phase 3 Hands-On Lab!

Your mission as Lead Engineer:
Implement `NaivePilot` (Part 1) and `PIDPilot` (Part 2) below, then test them
against `RandomPilot` using:

    rl\\.venv\\Scripts\\python.exe -m rl.eval_pilot --pilot naive --lev 1.0
    rl\\.venv\\Scripts\\python.exe -m rl.eval_pilot --pilot pid --lev 1.0
    rl\\.venv\\Scripts\\python.exe -m rl.eval_pilot --pilot pid --lev 0.0

Sign Cheatsheet (verified directly from `rl/sim.py` & `rl/env.py`):
-------------------------------------------------------------------
Unpacked observations (real physical units via `unpack_obs(obs)`):
  ex, ey, ez     Target offset in meters in YOUR heading frame:
                   ex > 0  -> target is to your RIGHT
                   ey > 0  -> target is ABOVE you
                   ez < 0  -> target is AHEAD of you  (ez > 0 = BEHIND)
  vbx, vby, vbz  Your body-frame velocity in m/s:
                   vbx > 0 -> moving RIGHT
                   vby > 0 -> moving UP
                   vbz < 0 -> moving FORWARD
  pitch, roll    Attitude in radians:
                   pitch < 0 -> nose tilted DOWN (accelerates FORWARD, -z)
                   roll  < 0 -> tilted RIGHT     (accelerates RIGHT, +x)
  yaw_err        Heading error in radians (> 0 = nose pointed LEFT of target)
  wx, wy, wz     Body spin rates in rad/s (pitch rate, yaw rate, roll rate)

4 Continuous Actions (each clipped to [-1, 1]):
  cx         Roll cyclic:   +cx -> rolls RIGHT (wz < 0, roll < 0) -> moves RIGHT (+x)
  cy         Pitch cyclic:  +cy -> pitches DOWN (wx < 0, pitch < 0) -> moves FORWARD (-z)
  coll_norm  Collective:    +coll_norm -> MORE lift (+y); hover trim is ~0.079 (R44)
  ped        Pedals:        +ped -> yaws RIGHT (wy < 0, decreases yaw_err)
"""

from __future__ import annotations

import math
from typing import Protocol

import numpy as np


def unpack_obs(obs: np.ndarray) -> dict[str, float]:
    """Convert the 19-D normalized Gymnasium observation into readable physical units."""
    return {
        "ex": float(obs[0]) * 10.0,        # m (+right)
        "ey": float(obs[1]) * 10.0,        # m (+up)
        "ez": float(obs[2]) * 10.0,        # m (-forward, +back)
        "vbx": float(obs[3]) * 10.0,       # m/s (+right)
        "vby": float(obs[4]) * 10.0,       # m/s (+up)
        "vbz": float(obs[5]) * 10.0,       # m/s (-forward)
        "pitch": float(obs[6]),            # rad (<0 nose down)
        "roll": float(obs[7]),             # rad (<0 tilted right)
        "yaw_err": math.atan2(float(obs[8]), float(obs[9])),  # rad (>0 nose left)
        "wx": float(obs[10]) * 3.0,        # rad/s (pitch rate)
        "wy": float(obs[11]) * 3.0,        # rad/s (yaw rate)
        "wz": float(obs[12]) * 3.0,        # rad/s (roll rate)
        "rpm_dev": float(obs[13]) / 5.0,   # (Om / Om0) - 1
        "agl": float(obs[14]) * 20.0,      # m
    }


class Pilot(Protocol):
    name: str

    def reset(self, trim_coll_norm: float = 0.0794) -> None: ...
    def act(self, obs: np.ndarray) -> np.ndarray: ...


class RandomPilot:
    """Reference baseline: thrashes all 4 sticks randomly every step."""

    name = "Random"

    def __init__(self, seed: int = 0) -> None:
        self.rng = np.random.default_rng(seed)

    def reset(self, trim_coll_norm: float = 0.0794) -> None:
        pass

    def act(self, obs: np.ndarray) -> np.ndarray:
        return self.rng.uniform(-1.0, 1.0, size=4).astype(np.float32)


class HandsOffPilot:
    """Reference baseline: holds exact hover collective trim and lets go of cyclic/pedals."""

    name = "Hands-Off"

    def __init__(self) -> None:
        self.trim_coll_norm = 0.0794

    def reset(self, trim_coll_norm: float = 0.0794) -> None:
        self.trim_coll_norm = trim_coll_norm

    def act(self, obs: np.ndarray) -> np.ndarray:
        return np.array([0.0, 0.0, self.trim_coll_norm, 0.0], dtype=np.float32)


class NaivePilot:
    """PART 1 (YOUR TURN): Proportional-Only (P-Only) Beginner Pilot.

    Think like a brand-new student pilot who ONLY looks at *where* the target is
    (position & heading error) and ignores velocity, tilt, and spin damping!
    Spoiler: It will probably overshoot and oscillate — that's the point!
    """

    name = "Naive (P-only)"

    def __init__(
        self,
        kp_xy: float = 0.15,
        kp_y: float = 0.20,
        kp_yaw: float = 0.80,
    ) -> None:
        self.kp_xy = kp_xy
        self.kp_y = kp_y
        self.kp_yaw = kp_yaw
        self.trim_coll_norm = 0.0794

    def reset(self, trim_coll_norm: float = 0.0794) -> None:
        self.trim_coll_norm = trim_coll_norm

    def act(self, obs: np.ndarray) -> np.ndarray:
        s = unpack_obs(obs)

        # ------------------------------------------------------------------
        # TODO (Part 1): Fill in the 4 naive P-only stick equations!
        # Hints (check the Sign Cheatsheet at the top of this file):
        #   - Target to your RIGHT (s["ex"] > 0)  -> push cx POSITIVE
        #   - Target AHEAD of you  (s["ez"] < 0)  -> push cy POSITIVE
        #   - Target ABOVE you     (s["ey"] > 0)  -> coll_norm ABOVE self.trim_coll_norm
        #   - Nose LEFT of target  (s["yaw_err"] > 0) -> push ped POSITIVE
        # ------------------------------------------------------------------


        cx = s["ex"] * self.kp_xy
        cy = s["ez"] * -self.kp_xy
        coll_norm = s["ey"] * self.kp_y + self.trim_coll_norm
        ped = s["yaw_err"] * self.kp_yaw
        return np.clip([cx, cy, coll_norm, ped], -1.0, 1.0).astype(np.float32)


class PIDPilot:
    """PART 2 (YOUR TURN): Cascaded PID Hover Pilot.

    Real helicopter autopilots use a two-layer (cascaded) loop:
      1. Outer position loop: turns (position error, velocity) -> desired tilt angle
         (capped at `max_tilt` rad so we never flip upside down!).
      2. Inner attitude loop: turns (current tilt - desired tilt, spin rate) -> cyclic stick!
      3. Vertical & Yaw loops: altitude PID (with integral trim) + yaw PD.
    """

    name = "PID"

    def __init__(
        self,
        # Outer position -> tilt gains
        kp_xy: float = 0.06,
        kd_xy: float = 0.08,
        max_tilt: float = 0.22,   # ~12.6 deg max bank/pitch command
        # Inner attitude -> cyclic gains
        kp_att: float = 2.5,
        kd_rate: float = 0.6,
        # Altitude (collective) PID gains
        kp_y: float = 0.25,
        kd_y: float = 0.22,
        ki_y: float = 0.04,
        # Yaw (pedal) PD gains
        kp_yaw: float = 1.2,
        kd_yaw: float = 0.5,
        dt: float = 8.0 / 240.0,
    ) -> None:
        self.kp_xy = kp_xy
        self.kd_xy = kd_xy
        self.max_tilt = max_tilt
        self.kp_att = kp_att
        self.kd_rate = kd_rate
        self.kp_y = kp_y
        self.kd_y = kd_y
        self.ki_y = ki_y
        self.kp_yaw = kp_yaw
        self.kd_yaw = kd_yaw
        self.dt = dt
        self.trim_coll_norm = 0.0794
        self.int_ey = 0.0

    def reset(self, trim_coll_norm: float = 0.0794) -> None:
        self.trim_coll_norm = trim_coll_norm
        self.int_ey = 0.0

    def act(self, obs: np.ndarray) -> np.ndarray:
        s = unpack_obs(obs)

        # Accumulate altitude error (Integral term) with anti-windup clamp
        self.int_ey = float(np.clip(self.int_ey + s["ey"] * self.dt, -5.0, 5.0))

        # ------------------------------------------------------------------
        # TODO (Part 2): Fill in the cascaded PID hover controller!
        #
        # Step A — Outer position loop (compute desired roll & pitch angles):
        #   - Want to move RIGHT (ex > 0, or brake vbx > 0) -> NEGATIVE roll_des
        #       roll_des = -np.clip(self.kp_xy * s["ex"] - self.kd_xy * s["vbx"], -self.max_tilt, self.max_tilt)
        #   - Want to move FORWARD (ez < 0, or brake vbz < 0) -> NEGATIVE pitch_des
        #       pitch_des = np.clip(self.kp_xy * s["ez"] - self.kd_xy * s["vbz"], -self.max_tilt, self.max_tilt)
        #
        # Step B — Inner attitude loop (drive roll -> roll_des, pitch -> pitch_des, damp spin):
        #   - Careful with sign! Remember: +cx makes wz NEGATIVE (rolls right),
        #     so if roll > roll_des (too far left), we need +cx, and if wz > 0
        #     (spinning left), we ALSO need +cx to brake!
        #       cx = self.kp_att * (s["roll"] - roll_des) + self.kd_rate * s["wz"]
        #       cy = self.kp_att * (s["pitch"] - pitch_des) + self.kd_rate * s["wx"]
        #
        # Step C — Vertical (collective) & Yaw (pedals):
        #       coll_norm = self.trim_coll_norm + self.kp_y * s["ey"] - self.kd_y * s["vby"] + self.ki_y * self.int_ey
        #       ped = self.kp_yaw * s["yaw_err"] + self.kd_yaw * s["wy"]
        # ------------------------------------------------------------------
        roll_des = -np.clip(self.kp_xy * s["ex"] - self.kd_xy * s["vbx"], -self.max_tilt, self.max_tilt)
        pitch_des = np.clip(self.kp_xy * s["ez"] - self.kd_xy * s["vbz"], -self.max_tilt, self.max_tilt)
        cx = self.kp_att * (s["roll"] - roll_des) + self.kd_rate * s["wz"]
        cy = self.kp_att * (s["pitch"] - pitch_des) + self.kd_rate * s["wx"]
        coll_norm = self.trim_coll_norm + self.kp_y * s["ey"] - self.kd_y * s["vby"] + self.ki_y * self.int_ey
        ped = self.kp_yaw * s["yaw_err"] + self.kd_yaw * s["wy"]
        return np.clip([cx, cy, coll_norm, ped], -1.0, 1.0).astype(np.float32)
