"""Local UDP AI Pilot Bridge for Godot 3D live playback (`native/scripts/ai_bridge.gd`).

Listens on 127.0.0.1:5555 (configurable) for 30 Hz JSON telemetry packets from Godot,
builds the exact same 19-D heading-aligned observation as `rl/env.py`, queries the
selected pilot (`ppo_real`, `ppo_assist`, `pid`, or `naive`), and replies with
4 continuous control commands `[cx, cy, coll_norm, ped]`.

Usage (from repository root):
    rl\\.venv\\Scripts\\python.exe -m rl.bridge
    rl\\.venv\\Scripts\\python.exe -m rl.bridge --port 5555
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import socket
import time
from typing import Any

import numpy as np

from .baselines import NaivePilot, PIDPilot, Pilot
from .env import compute_hover_trim
from .eval_pilot import PPOPilot
from .sim import AIRCRAFT_DB, Sim, _euler_yxz_raw, _quat_rot, clampf, wrap_a
from .train import find_model_zip

RL_DIR = Path(__file__).resolve().parent
MODELS_DIR = RL_DIR / "models"

PILOT_ORDER = ("ppo_real", "ppo_assist", "ppo_blind", "pid", "naive")


def build_obs_from_packet(pkt: dict[str, Any]) -> tuple[np.ndarray, float, float]:
    """Build the exact 19-D `HeliHoverEnv` observation from a Godot UDP JSON packet."""
    px, py, pz = (float(v) for v in pkt["p"])
    vx, vy, vz = (float(v) for v in pkt["v"])
    qx, qy, qz, qw = (float(v) for v in pkt["q"])
    wx, wy, wz = (float(v) for v in pkt["w"])
    tx, ty, tz = (float(v) for v in pkt["target"])
    target_yaw = float(pkt.get("target_yaw", 0.0))
    om = float(pkt["Om"])
    om0 = float(pkt["Om0"])
    agl = float(pkt["agl"])
    prev_act = pkt.get("prev_act", [0.0, 0.0, 0.0794, 0.0])
    blind = bool(pkt.get("blind", False))

    pitch, yaw, roll = _euler_yxz_raw(qx, qy, qz, qw)
    yaw_err = wrap_a(yaw - target_yaw)

    # Heading-aligned target offset (+x pilot right, +y up, -z pilot forward)
    dx = tx - px
    dy = ty - py
    dz = tz - pz
    cy = math.cos(yaw)
    sy = math.sin(yaw)
    ex_h = dx * cy - dz * sy
    ey_h = dy
    ez_h = dx * sy + dz * cy
    pos_err = math.sqrt(dx * dx + dy * dy + dz * dz)

    # Body-frame linear velocity: q^-1 * v
    vbx, vby, vbz = _quat_rot(-qx, -qy, -qz, qw, vx, vy, vz)
    rpm_dev = ((om / max(1e-6, om0)) - 1.0) * 5.0

    obs = np.empty(19, dtype=np.float32)
    obs[0] = ex_h * 0.1
    obs[1] = ey_h * 0.1
    obs[2] = ez_h * 0.1
    obs[3] = vbx * 0.1
    obs[4] = vby * 0.1
    obs[5] = vbz * 0.1
    obs[6] = pitch
    obs[7] = roll
    obs[8] = math.sin(yaw_err)
    obs[9] = math.cos(yaw_err)
    if blind:
        obs[10] = 0.0
        obs[11] = 0.0
        obs[12] = 0.0
    else:
        obs[10] = wx / 3.0
        obs[11] = wy / 3.0
        obs[12] = wz / 3.0
    obs[13] = rpm_dev
    obs[14] = agl * 0.05
    obs[15] = float(prev_act[0])
    obs[16] = float(prev_act[1])
    obs[17] = float(prev_act[2])
    obs[18] = float(prev_act[3])
    np.clip(obs, -100.0, 100.0, out=obs)

    up_y = clampf(1.0 - 2.0 * (qx * qx + qz * qz), -1.0, 1.0)
    tilt_deg = math.degrees(math.acos(up_y))
    return obs, pos_err, tilt_deg


class PilotRegistry:
    """Loads and serves all available pilots (per-aircraft PPO checkpoints + classical baselines)."""

    def __init__(self, air: str = "r44") -> None:
        self.default_air: str = air if air in AIRCRAFT_DB else "r44"
        self._by_air: dict[str, dict[str, Pilot]] = {}
        self._labels_by_air: dict[str, dict[str, str]] = {}
        self._sims: dict[str, Sim] = {}

        self.ensure_air(self.default_air)
        self.pilots: dict[str, Pilot] = self._by_air[self.default_air]
        self.labels: dict[str, str] = self._labels_by_air[self.default_air]

    def ensure_air(self, air: str) -> str:
        aid = air if air in AIRCRAFT_DB else "r44"
        if aid in self._by_air:
            return aid

        pilots: dict[str, Pilot] = {}
        labels: dict[str, str] = {}

        ppo_real = find_model_zip(aid, "real")
        if ppo_real.exists():
            pilots["ppo_real"] = PPOPilot(ppo_real, name="PPO (S2 real)", aircraft=aid)
            labels["ppo_real"] = "PPO (S2 real)"

        ppo_assist = find_model_zip(aid, "assist")
        if ppo_assist.exists():
            pilots["ppo_assist"] = PPOPilot(ppo_assist, name="PPO (S1 assist)", aircraft=aid)
            labels["ppo_assist"] = "PPO (S1 assist)"

        ppo_blind = find_model_zip(aid, "blind")
        if ppo_blind.exists():
            pilots["ppo_blind"] = PPOPilot(ppo_blind, name="PPO (Blind-Trained)", aircraft=aid)
            labels["ppo_blind"] = "PPO (Blind-Trained)"

        pilots["pid"] = PIDPilot()
        labels["pid"] = "PID (Classical)"

        pilots["naive"] = NaivePilot()
        labels["naive"] = "Naive (P-only)"

        self._by_air[aid] = pilots
        self._labels_by_air[aid] = labels
        return aid

    def trim_coll_norm(
        self, air: str, target_pos: tuple[float, float, float] = (0.0, 10.0, 0.0)
    ) -> float:
        aid = self.ensure_air(air)
        sim = self._sims.get(aid)
        if sim is None:
            sim = Sim(aid)
            self._sims[aid] = sim
        return float(compute_hover_trim(sim, target_pos)["coll_norm"])

    def get_label(self, key: str, air: str | None = None) -> str:
        aid = self.ensure_air(air or self.default_air)
        return self._labels_by_air[aid].get(key, key)

    def get(self, key: str, air: str | None = None) -> tuple[str, Pilot]:
        aid = self.ensure_air(air or self.default_air)
        pilots = self._by_air[aid]
        if key in pilots:
            return key, pilots[key]
        for fallback in PILOT_ORDER:
            if fallback in pilots:
                return fallback, pilots[fallback]
        raise RuntimeError("No pilots loaded!")


def run_bridge(
    host: str = "127.0.0.1",
    port: int = 5555,
    quiet: bool = False,
    sock: socket.socket | None = None,
    ready_event: Any = None,
    air: str = "r44",
) -> None:
    registry = PilotRegistry(air=air)
    if sock is None:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.bind((host, port))
    else:
        host, port = sock.getsockname()[:2]
    sock.settimeout(0.5)
    if ready_event is not None:
        ready_event.set()

    if not quiet:
        avail = ", ".join(f"{k} ({registry.labels[k]})" for k in PILOT_ORDER if k in registry.pilots)
        print(f"[AI Bridge] Listening on udp://{host}:{port} (default air={registry.default_air})", flush=True)
        print(f"[AI Bridge] Loaded pilots: {avail}", flush=True)
        print("[AI Bridge] Waiting for Godot... (Press Ctrl+C to stop)", flush=True)

    last_pilot_key = ""
    last_air = ""
    last_log_t = 0.0
    pkt_count = 0

    try:
        while True:
            try:
                raw, addr = sock.recvfrom(4096)
            except socket.timeout:
                continue

            try:
                pkt = json.loads(raw.decode("utf-8"))
            except Exception:
                continue

            pkt_air = str(pkt.get("air", "mi8" if pkt.get("mi8", False) else registry.default_air))
            req_key = str(pkt.get("pilot", "ppo_real"))
            key, pilot = registry.get(req_key, air=pkt_air)
            label = registry.get_label(key, air=pkt_air)

            # Reset pilot integrator when switching pilots/aircraft or starting a hover
            if pkt.get("reset", False) or key != last_pilot_key or pkt_air != last_air:
                tgt = pkt.get("target", [0.0, 10.0, 0.0])
                target_pos = (float(tgt[0]), float(tgt[1]), float(tgt[2]))
                trim_coll = registry.trim_coll_norm(pkt_air, target_pos)
                pilot.reset(trim_coll_norm=trim_coll)
                if not quiet and (key != last_pilot_key or pkt_air != last_air):
                    print(f"[AI Bridge] Active pilot ({pkt_air}) -> {label}", flush=True)
                last_pilot_key = key
                last_air = pkt_air

            obs, pos_err, tilt_deg = build_obs_from_packet(pkt)
            act = np.clip(pilot.act(obs), -1.0, 1.0)
            cx, cy, coll_norm, ped = (float(act[0]), float(act[1]), float(act[2]), float(act[3]))
            coll = 0.5 * (coll_norm + 1.0)

            reply = {
                "act": [round(cx, 5), round(cy, 5), round(coll_norm, 5), round(ped, 5)],
                "coll": round(coll, 5),
                "pilot_key": key,
                "pilot_label": label,
                "pos_err": round(pos_err, 3),
                "tilt_deg": round(tilt_deg, 2),
                "seq": int(pkt.get("seq", 0)),
            }
            sock.sendto(json.dumps(reply).encode("utf-8"), addr)

            pkt_count += 1
            now = time.monotonic()
            if not quiet and (now - last_log_t) >= 2.0:
                last_log_t = now
                print(
                    f"[AI Bridge] {label:<15} ({pkt_air}) | err={pos_err:>5.2f}m "
                    f"| tilt={tilt_deg:>4.1f}° | coll={coll:.2f} | pkts={pkt_count}",
                    flush=True,
                )
    except KeyboardInterrupt:
        if not quiet:
            print("\n[AI Bridge] Stopped.", flush=True)
    finally:
        sock.close()


def main() -> None:
    p = argparse.ArgumentParser(description="UDP AI pilot server for Godot 3D simulator.")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=5555)
    p.add_argument("--air", choices=list(AIRCRAFT_DB.keys()), default="r44")
    p.add_argument("--quiet", action="store_true")
    args = p.parse_args()
    run_bridge(host=args.host, port=args.port, quiet=args.quiet, air=args.air)


if __name__ == "__main__":
    main()
