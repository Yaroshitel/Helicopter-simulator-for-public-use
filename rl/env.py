"""Gymnasium hover environment wrapping the 10-helicopter flight physics mirror (`rl/sim.py`).

Control interface (30 Hz default = 8 physics substeps at 240 Hz):
- Action: `Box([-1, 1]^4, float32)` -> `[cx, cy, coll_norm, ped]`
  where `coll = 0.5 * (coll_norm + 1.0)` in `[0, 1]`.
- Observation (`shape=(19,)`, `float32`):
  - `[0:3]`   Heading-aligned target offset `(ex, ey, ez) / 10.0`
              (`target_pos - pos` rotated by `-yaw` around `+Y`: `+x` right, `+y` up, `-z` forward)
  - `[3:6]`   Body-frame linear velocity `(vbx, vby, vbz) / 10.0`
  - `[6:10]`  Attitude `(pitch, roll, sin(yaw_err), cos(yaw_err))`
  - `[10:13]` Body angular velocity `(wx, wy, wz) / 3.0` (zeros when `obs_mode="blind_rates"`)
  - `[13]`    Rotor RPM deviation `((Om / Om0) - 1.0) * 5.0`
  - `[14]`    Height above ground `agl / 20.0`
  - `[15:19]` Previous action `prev_action` in `[-1, 1]^4`
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Optional

import gymnasium as gym
from gymnasium import spaces
import numpy as np

from .sim import (
    Quat,
    Sim,
    TerrainHeightmap,
    _euler_yxz_raw,
    _quat_rot,
    clampf,
    sstep,
    wrap_a,
)

_sin = math.sin
_cos = math.cos
_exp = math.exp
_sqrt = math.sqrt
_acos = math.acos
_degrees = math.degrees


def compute_hover_trim(
    sim: Sim, target_pos: tuple[float, float, float]
) -> dict[str, float]:
    """Compute exact steady-state hover equilibrium for `sim` at `target_pos`.

    Solves the coupled rotor thrust, induced inflow (`li`), ground-effect (`ge`),
    tail-rotor power, and engine/governor equilibrium so `reset()` spawns smoothly
    airborne without an initial plunge or yaw kick.
    """
    P = sim.PHY
    tx, ty, tz = float(target_pos[0]), float(target_pos[1]), float(target_pos[2])

    r = 0.95 if sim.IS_SOVIET else (1.00 if sim.IS_TURBINE else 1.02)
    Om = r * sim.Om0
    R = sim.R
    AR = sim.AR
    rho = 1.225 * _exp(-(ty if ty > 0.0 else 0.0) / 9000.0)
    dr = rho / 1.225

    gh = sim.ground_h(tx, tz)
    hA = (ty + sim.HUB.y) - gh
    ge = 1.0
    if hA < R * 1.5:
        h_eff = hA if hA > R * 0.3 else R * 0.3
        ratio = R / (4.0 * h_eff)
        ge_raw = 1.0 / (1.0 - ratio * ratio)
        ge = 1.35 if ge_raw > 1.35 else ge_raw

    ST = P["ST"]
    rho_ar_om2_r2 = rho * AR * Om * Om * R * R
    mg = sim.effective_mass() * 9.81
    CT = mg / (ge * sstep(ST[0], ST[1], r) * rho_ar_om2_r2)
    li = _sqrt(1.15 * CT * 0.5)
    th = 3.0 * (2.0 * CT / (sim.SIG * sim.CLA) + 0.5 * li)
    coll = clampf((th - P["TH0"]) / P["THR"], 0.0, 1.0)
    Qr = (CT * li + sim.SIG * sim.CD0 * 0.125) * (rho_ar_om2_r2 * R)

    # Fixed-point solve for coupled tail rotor torque Qtr(Qd)
    qb = sim.IR * 0.023 if sim.IS_TURBINE else 30.0 * (sim.QMAX / 4500.0)
    Qd = Qr + qb
    for _ in range(10):
        Ttr = sim.DIR * Qd / sim.TRP.z
        abs_ttr = abs(Ttr)
        Qtr = (
            abs_ttr * _sqrt(abs_ttr / (2.0 * rho * P["TRA"])) / 0.75
            + P["TRP0"] * r * r * r
        ) / Om
        Qd = Qr + Qtr + qb

    trim: dict[str, float] = {
        "coll": coll,
        "coll_norm": 2.0 * coll - 1.0,
        "ped": 0.0,
        "Om": Om,
        "li": li,
        "vi": li * Om * R,
        "Qd": Qd,
        "T": mg,
    }

    if sim.IS_TURBINE:
        P_req = Qd * Om
        ep_each = P_req / float(sim.N_ENG)
        ng_norm = (ep_each / sim.P_ENG) ** (1.0 / 1.6)
        ng = 60.0 + 40.0 * ng_norm
        dem = ((ng - 60.0) / 40.0) ** 1.6
        gi = clampf(dem - 0.55 * coll, -0.5, 1.0)
        trim.update(ng=ng, gi=gi, hydP=65.0, mgbP=4.0, hb=1.0)
    else:
        q_s = sim.QMAX / 4500.0
        Qn = Qd + (30.0 + 320.0 * r * r) * q_s
        frac = Qn / sim.QMAX
        base_f = frac / min(r * 2.5, 1.0)
        dr_term = min(dr * 1.02, 1.0)
        thr_pow = (base_f + 0.05 * r) / dr_term
        thr = ((thr_pow - 0.03) / 0.97) ** (1.0 / 1.5)
        gi = clampf(thr - (0.25 + 0.4 * coll), -1.0, 1.0)
        trim.update(We=Om, gi=gi)

    return trim


class HeliHoverEnv(gym.Env):
    """Mid-air helicopter hover environment supporting all 10 helicopters."""

    metadata = {"render_modes": []}

    DT_PHYS: float = 1.0 / 240.0

    # Termination thresholds
    MAX_POS_ERR: float = 25.0
    MAX_TILT_DEG: float = 75.0
    MAX_TILT_RAD: float = math.radians(75.0)
    MIN_AGL: float = 0.25

    # Anti-reward-hacking shaped hover reward weights (max +4.0 / step -> +2400 over 20 s)
    W_ALIVE: float = 0.50
    W_POS_COARSE: float = 1.20
    SIGMA_POS_COARSE: float = 6.0
    W_POS_FINE: float = 0.80
    SIGMA_POS_FINE: float = 1.5
    W_VEL: float = 0.60
    SIGMA_VEL: float = 2.5
    W_ATT: float = 0.50
    SIGMA_ATT: float = 0.25
    W_RATE: float = 0.20
    SIGMA_RATE: float = 0.6
    W_YAW: float = 0.20
    SIGMA_YAW: float = 0.5
    W_SMOOTH: float = 0.15
    CRASH_PENALTY: float = 100.0

    # Precomputed inverse squared sigmas for fast step() evaluation
    _INV_POS_COARSE_SQ: float = 1.0 / (SIGMA_POS_COARSE * SIGMA_POS_COARSE)
    _INV_POS_FINE_SQ: float = 1.0 / (SIGMA_POS_FINE * SIGMA_POS_FINE)
    _INV_VEL_SQ: float = 1.0 / (SIGMA_VEL * SIGMA_VEL)
    _INV_ATT_SQ: float = 1.0 / (SIGMA_ATT * SIGMA_ATT)
    _INV_RATE_SQ: float = 1.0 / (SIGMA_RATE * SIGMA_RATE)
    _INV_YAW_SQ: float = 1.0 / (SIGMA_YAW * SIGMA_YAW)

    def __init__(
        self,
        aircraft: str | bool = "r44",
        lev_scale: float = 1.0,
        substeps: int = 8,
        max_episode_sec: float = 20.0,
        target_pos: tuple[float, float, float] = (0.0, 10.0, 0.0),
        wind: tuple[float, float, float] = (0.0, 0.0, 0.0),
        spawn_noise: float = 1.0,
        obs_mode: str = "full",
        terrain: Optional[TerrainHeightmap | str | Path] = None,
        *,
        mi8: Optional[bool] = None,
    ) -> None:
        super().__init__()

        if obs_mode not in ("full", "blind_rates"):
            raise ValueError(
                f"obs_mode must be 'full' or 'blind_rates', got {obs_mode!r}"
            )
        if substeps < 1:
            raise ValueError(f"substeps must be >= 1, got {substeps}")
        if max_episode_sec <= 0.0:
            raise ValueError(f"max_episode_sec must be > 0, got {max_episode_sec}")
        if spawn_noise < 0.0:
            raise ValueError(f"spawn_noise must be >= 0, got {spawn_noise}")

        self.lev_scale: float = float(lev_scale)
        self.substeps: int = int(substeps)
        self.step_dt: float = self.substeps * self.DT_PHYS
        self.max_episode_sec: float = float(max_episode_sec)
        self.max_steps: int = max(1, int(round(self.max_episode_sec / self.step_dt)))

        self.target_pos: tuple[float, float, float] = (
            float(target_pos[0]),
            float(target_pos[1]),
            float(target_pos[2]),
        )
        self.target_yaw: float = 0.0
        self.wind: tuple[float, float, float] = (
            float(wind[0]),
            float(wind[1]),
            float(wind[2]),
        )
        self.spawn_noise: float = float(spawn_noise)
        self.obs_mode: str = obs_mode

        air_arg = ("mi8" if mi8 else "r44") if mi8 is not None else aircraft
        self.sim = Sim(air_arg, lev_scale=self.lev_scale, terrain=terrain)
        self.aircraft: str = self.sim.AIR
        self.mi8: bool = self.sim.MI8
        self.trim: dict[str, float] = compute_hover_trim(self.sim, self.target_pos)
        self.trim_action: np.ndarray = np.array(
            [0.0, 0.0, self.trim["coll_norm"], self.trim["ped"]], dtype=np.float32
        )

        # Episode-active target/wind (can be overridden per episode via reset options)
        self._ep_target: tuple[float, float, float] = self.target_pos
        self._ep_wind: tuple[float, float, float] = self.wind
        self._ep_trim: dict[str, float] = self.trim

        self.action_space = spaces.Box(
            low=-1.0, high=1.0, shape=(4,), dtype=np.float32
        )
        self.observation_space = spaces.Box(
            low=-100.0, high=100.0, shape=(19,), dtype=np.float32
        )

        self.step_count: int = 0
        self.prev_action: np.ndarray = self.trim_action.copy()

    def _apply_trim(self, target: tuple[float, float, float], trim: dict[str, float]) -> None:
        sim = self.sim
        sim.quick()
        sim.p.set(target[0], target[1], target[2])
        sim.v.set(0.0, 0.0, 0.0)
        sim.q.set(0.0, 0.0, 0.0, 1.0)
        sim.w.set(0.0, 0.0, 0.0)

        sim.Om = trim["Om"]
        sim.li = trim["li"]
        sim.lam = trim["li"]
        sim.Qd = trim["Qd"]
        sim.Qref = trim["Qd"]
        sim.T = trim["T"]
        sim.S["gi"] = trim["gi"]

        if sim.IS_TURBINE:
            ng = trim["ng"]
            for i in range(sim.N_ENG):
                sim.S["eng"][i]["ng"] = ng
            sim.S["hydP"] = trim["hydP"]
            sim.S["mgbP"] = trim["mgbP"]
            sim.S["hb"] = trim["hb"]
        else:
            sim.We = trim["We"]

        sim.C["cx"] = 0.0
        sim.C["cy"] = 0.0
        sim.C["coll"] = trim["coll"]
        sim.C["ped"] = trim["ped"]

    def _build_obs_and_metrics(
        self,
    ) -> tuple[np.ndarray, float, float, float, float, float, float, float, float]:
        sim = self.sim
        tx, ty, tz = self._ep_target
        px, py, pz = sim.p.x, sim.p.y, sim.p.z
        vx, vy, vz = sim.v.x, sim.v.y, sim.v.z
        qx, qy, qz, qw = sim.q.x, sim.q.y, sim.q.z, sim.q.w
        wx, wy, wz = sim.w.x, sim.w.y, sim.w.z

        pitch, yaw, roll = _euler_yxz_raw(qx, qy, qz, qw)
        yaw_err = wrap_a(yaw - self.target_yaw)

        # Target position error (target - pos) rotated by -yaw around +Y:
        # +x = pilot right, +y = up, -z = pilot forward.
        dx = tx - px
        dy = ty - py
        dz = tz - pz
        cy = _cos(yaw)
        sy = _sin(yaw)
        ex_h = dx * cy - dz * sy
        ey_h = dy
        ez_h = dx * sy + dz * cy
        pos_err_sq = dx * dx + dy * dy + dz * dz
        pos_err = _sqrt(pos_err_sq)

        # Body-frame linear velocity: q^-1 * v
        vbx, vby, vbz = _quat_rot(-qx, -qy, -qz, qw, vx, vy, vz)
        speed_sq = vx * vx + vy * vy + vz * vz

        rpm_dev = ((sim.Om / sim.Om0) - 1.0) * 5.0
        agl = sim.agl

        obs = np.empty(19, dtype=np.float32)
        obs[0] = ex_h * 0.1
        obs[1] = ey_h * 0.1
        obs[2] = ez_h * 0.1
        obs[3] = vbx * 0.1
        obs[4] = vby * 0.1
        obs[5] = vbz * 0.1
        obs[6] = pitch
        obs[7] = roll
        obs[8] = _sin(yaw_err)
        obs[9] = _cos(yaw_err)
        if self.obs_mode == "blind_rates":
            obs[10] = 0.0
            obs[11] = 0.0
            obs[12] = 0.0
        else:
            obs[10] = wx / 3.0
            obs[11] = wy / 3.0
            obs[12] = wz / 3.0
        obs[13] = rpm_dev
        obs[14] = agl * 0.05
        obs[15] = self.prev_action[0]
        obs[16] = self.prev_action[1]
        obs[17] = self.prev_action[2]
        obs[18] = self.prev_action[3]
        np.clip(obs, -100.0, 100.0, out=obs)

        # Exact body-up tilt angle from vertical (y-component of basis column b.y)
        up_y = clampf(1.0 - 2.0 * (qx * qx + qz * qz), -1.0, 1.0)
        tilt_deg = _degrees(_acos(up_y))

        return obs, pos_err, pos_err_sq, speed_sq, pitch, roll, yaw_err, tilt_deg, agl

    def reset(
        self,
        *,
        seed: Optional[int] = None,
        options: Optional[dict[str, Any]] = None,
    ) -> tuple[np.ndarray, dict[str, Any]]:
        super().reset(seed=seed)

        opts = options or {}
        if "target_pos" in opts:
            tp = opts["target_pos"]
            self._ep_target = (float(tp[0]), float(tp[1]), float(tp[2]))
            self._ep_trim = compute_hover_trim(self.sim, self._ep_target)
        else:
            self._ep_target = self.target_pos
            self._ep_trim = self.trim

        if "wind" in opts:
            w = opts["wind"]
            self._ep_wind = (float(w[0]), float(w[1]), float(w[2]))
        else:
            self._ep_wind = self.wind

        noise = float(opts.get("spawn_noise", self.spawn_noise))

        self._apply_trim(self._ep_target, self._ep_trim)
        self.sim.wind.set(self._ep_wind[0], self._ep_wind[1], self._ep_wind[2])

        if noise > 0.0:
            rng = self.np_random
            dx = float(rng.uniform(-1.0, 1.0) * noise)
            dy = float(rng.uniform(-0.5, 0.5) * noise)
            dz = float(rng.uniform(-1.0, 1.0) * noise)

            px = self._ep_target[0] + dx
            pz = self._ep_target[2] + dz
            min_py = self.sim.ground_h(px, pz) + self.sim.PHY["agl0"] + 2.0
            py = max(min_py, self._ep_target[1] + dy)
            self.sim.p.set(px, py, pz)

            self.sim.v.set(
                float(rng.uniform(-0.5, 0.5) * noise),
                float(rng.uniform(-0.3, 0.3) * noise),
                float(rng.uniform(-0.5, 0.5) * noise),
            )

            pitch = float(rng.uniform(-0.12, 0.12) * noise)
            roll = float(rng.uniform(-0.12, 0.12) * noise)
            yaw = float(rng.uniform(-0.35, 0.35) * noise)
            q = (
                Quat.from_axis_angle((0.0, 1.0, 0.0), yaw)
                * Quat.from_axis_angle((1.0, 0.0, 0.0), pitch)
                * Quat.from_axis_angle((0.0, 0.0, 1.0), roll)
            ).normalized()
            self.sim.q.set(q.x, q.y, q.z, q.w)

            self.sim.w.set(
                float(rng.uniform(-0.10, 0.10) * noise),
                float(rng.uniform(-0.10, 0.10) * noise),
                float(rng.uniform(-0.10, 0.10) * noise),
            )

        gh = self.sim.ground_h(self.sim.p.x, self.sim.p.z)
        self.sim.agl = self.sim.p.y - gh - self.sim.PHY["agl0"]

        self.step_count = 0
        self.prev_action = np.array(
            [0.0, 0.0, self._ep_trim["coll_norm"], self._ep_trim["ped"]],
            dtype=np.float32,
        )

        obs, pos_err, _, _, _, _, _, tilt_deg, agl = self._build_obs_and_metrics()
        info = {
            "pos_err": pos_err,
            "agl": agl,
            "tilt_deg": tilt_deg,
            "jitter": 0.0,
            "crashed": False,
            "crash_reason": "",
            "vrs": self.sim.vrs,
            "rpm_pct": (self.sim.Om / self.sim.Om0) * 100.0,
        }
        return obs, info

    def step(
        self, action: np.ndarray
    ) -> tuple[np.ndarray, float, bool, bool, dict[str, Any]]:
        act = np.clip(np.asarray(action, dtype=np.float32).reshape(4), -1.0, 1.0)

        d0 = float(act[0] - self.prev_action[0])
        d1 = float(act[1] - self.prev_action[1])
        d2 = float(act[2] - self.prev_action[2])
        d3 = float(act[3] - self.prev_action[3])
        jitter_sq = d0 * d0 + d1 * d1 + d2 * d2 + d3 * d3
        jitter = _sqrt(jitter_sq)

        sim = self.sim
        C = sim.C
        C["cx"] = float(act[0])
        C["cy"] = float(act[1])
        C["coll"] = 0.5 * (float(act[2]) + 1.0)
        C["ped"] = float(act[3])

        dt = self.DT_PHYS
        for _ in range(self.substeps):
            sim.step(dt)
            if sim.is_crashed:
                break

        self.prev_action = act.copy()
        self.step_count += 1

        (
            obs,
            pos_err,
            pos_err_sq,
            speed_sq,
            pitch,
            roll,
            yaw_err,
            tilt_deg,
            agl,
        ) = self._build_obs_and_metrics()

        # Termination checks
        crash_reason = ""
        if sim.is_crashed:
            crash_reason = sim.crash_msg
        elif agl < self.MIN_AGL:
            crash_reason = f"Ground strike (AGL {agl:.2f} m < {self.MIN_AGL:.2f} m)"
        elif abs(pitch) > self.MAX_TILT_RAD or abs(roll) > self.MAX_TILT_RAD:
            peak_deg = max(abs(_degrees(pitch)), abs(_degrees(roll)))
            crash_reason = f"Excessive attitude ({peak_deg:.1f} deg > {self.MAX_TILT_DEG:.0f} deg)"
        elif pos_err > self.MAX_POS_ERR:
            crash_reason = f"Out of bounds ({pos_err:.1f} m > {self.MAX_POS_ERR:.0f} m)"

        terminated = bool(crash_reason)
        truncated = (not terminated) and (self.step_count >= self.max_steps)

        # Smooth bounded positive hover shaping + smoothness penalty + crash penalty
        wx, wy, wz = sim.w.x, sim.w.y, sim.w.z
        w_sq = wx * wx + wy * wy + wz * wz
        att_sq = pitch * pitch + roll * roll

        r_alive = 0.0 if terminated else self.W_ALIVE
        r_pos = self.W_POS_COARSE * _exp(-pos_err_sq * self._INV_POS_COARSE_SQ) + (
            self.W_POS_FINE * _exp(-pos_err_sq * self._INV_POS_FINE_SQ)
        )
        r_vel = self.W_VEL * _exp(-speed_sq * self._INV_VEL_SQ)
        r_att = self.W_ATT * _exp(-att_sq * self._INV_ATT_SQ)
        r_rate = self.W_RATE * _exp(-w_sq * self._INV_RATE_SQ)
        r_yaw = self.W_YAW * _exp(-(yaw_err * yaw_err) * self._INV_YAW_SQ)
        r_smooth = -self.W_SMOOTH * jitter_sq
        r_crash = -self.CRASH_PENALTY if terminated else 0.0
        r_total = float(
            r_alive + r_pos + r_vel + r_att + r_rate + r_yaw + r_smooth + r_crash
        )

        info = {
            "r_total": r_total,
            "r_alive": r_alive,
            "r_pos": r_pos,
            "r_vel": r_vel,
            "r_att": r_att,
            "r_rate": r_rate,
            "r_yaw": r_yaw,
            "r_smooth": r_smooth,
            "r_crash": r_crash,
            "pos_err": pos_err,
            "agl": agl,
            "tilt_deg": tilt_deg,
            "jitter": jitter,
            "crashed": terminated,
            "sim_crashed": sim.is_crashed,
            "crash_reason": crash_reason,
            "vrs": sim.vrs,
            "rpm_pct": (sim.Om / sim.Om0) * 100.0,
        }
        return obs, r_total, terminated, truncated, info
