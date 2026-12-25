"""One-click launcher: starts the Python UDP AI bridge + Godot 4.4.1 3D simulator.

Usage (from repository root):
    rl\\.venv\\Scripts\\python.exe -m rl.launch_godot_ai
    rl\\.venv\\Scripts\\python.exe -m rl.launch_godot_ai --pilot pid --lev 0.0
    rl\\.venv\\Scripts\\python.exe -m rl.launch_godot_ai --mi8 --pilot ppo_real
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import socket
import subprocess
import sys
import threading
import time

from .bridge import PILOT_ORDER, run_bridge
from .sim import AIRCRAFT_IDS


def bind_free_udp_socket(host: str, preferred: int) -> tuple[socket.socket, int]:
    """Bind and return a UDP socket on `preferred`, or the next free local port."""
    for candidate in range(preferred, preferred + 30):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            s.bind((host, candidate))
            return s, candidate
        except OSError:
            s.close()
            continue
    raise OSError(f"No free UDP port found near {preferred}")

REPO_ROOT = Path(__file__).resolve().parent.parent
NATIVE_DIR = REPO_ROOT / "native"

DEFAULT_GODOT_CANDIDATES = [
    Path(r"C:\Users\Yar\Desktop\BF6 Portal\Godot_v4.4.1-stable_win64.exe"),
    Path(r"C:\Program Files\Godot\Godot_v4.4.1-stable_win64.exe"),
]


def find_godot(explicit: str | None = None) -> Path:
    if explicit:
        p = Path(explicit)
        if p.exists():
            return p
        raise FileNotFoundError(f"Godot executable not found at {p}")
    env_p = os.environ.get("GODOT_BIN")
    if env_p and Path(env_p).exists():
        return Path(env_p)
    for cand in DEFAULT_GODOT_CANDIDATES:
        if cand.exists():
            return cand
    raise FileNotFoundError(
        "Could not locate Godot 4 executable. Pass --godot <path-to-godot.exe>."
    )


def main() -> None:
    p = argparse.ArgumentParser(description="Launch Godot 3D helicopter sim with live AI pilot.")
    p.add_argument("--pilot", choices=list(PILOT_ORDER), default="ppo_real")
    p.add_argument(
        "--air",
        choices=list(AIRCRAFT_IDS),
        default="r44",
        help="Helicopter model to fly (default: r44).",
    )
    p.add_argument("--mi8", action="store_true", help="Launch Mil Mi-8 instead of Robinson R44 (alias for --air mi8).")
    p.add_argument("--lev", type=float, default=0.0, help="Initial lev_scale (0.0 = real unstable, 1.0 = Godot assist).")
    p.add_argument("--cam", type=int, default=2, choices=[0, 1, 2], help="Camera: 0=cockpit, 1=chase, 2=orbit.")
    p.add_argument("--wind", type=float, default=0.0, help="Wind speed in m/s.")
    p.add_argument("--port", type=int, default=5555, help="Local UDP port.")
    p.add_argument("--godot", type=str, default=None, help="Path to Godot 4 executable.")
    p.add_argument("--shot", type=str, default=None, help="Optional screenshot path (auto-exits after --wait).")
    p.add_argument("--wait", type=float, default=6.0, help="Seconds to wait before --shot.")
    args = p.parse_args()

    godot_bin = find_godot(args.godot)
    sock, port = bind_free_udp_socket("127.0.0.1", args.port)
    if port != args.port:
        print(f"[Launcher] Port {args.port} busy; bound UDP port {port} instead.", flush=True)

    air = "mi8" if args.mi8 else args.air

    # Start UDP AI bridge in a daemon thread and wait until models are loaded
    ready = threading.Event()
    bridge_thread = threading.Thread(
        target=run_bridge,
        kwargs={
            "host": "127.0.0.1",
            "port": port,
            "quiet": False,
            "sock": sock,
            "ready_event": ready,
            "air": air,
        },
        daemon=True,
    )
    bridge_thread.start()
    ready.wait(timeout=15.0)
    cmd = [
        str(godot_bin),
        "--path",
        str(NATIVE_DIR),
        "res://main.tscn",
        "--",
        f"--air={air}",
        "--quick",
        f"--cam={args.cam}",
        "--ai",
        f"--ai-pilot={args.pilot}",
        f"--ai-port={port}",
        f"--lev={args.lev}",
        f"--wind={args.wind}",
    ]
    if args.shot:
        cmd.extend([f"--shot={args.shot}", f"--wait={args.wait}"])

    print(f"[Launcher] Starting Godot ({air.upper()}, pilot={args.pilot}, lev={args.lev})...", flush=True)
    proc = subprocess.run(cmd)
    sys.exit(proc.returncode)


if __name__ == "__main__":
    main()
