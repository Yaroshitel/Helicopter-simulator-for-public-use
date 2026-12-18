"""Python port of the Godot helicopter flight physics engine (`native/scripts/sim.gd`).

Supports both:
- Robinson R44 (`mi8=False`): CCW rotor, Lycoming O-540 piston engine, belt/sprag clutch, governor.
- Mil Mi-8 (`mi8=True`): CW rotor, twin TV3-117 free turbines, AI-9V APU, gearbox-driven hydraulics.

Coordinate system (identical to Godot / `sim.gd`):
- Body axes: +X right, +Y up, +Z aft (nose points along -Z).
- World axes: +X east, +Y up, +Z south (north is -Z).
- Attitude: YXZ Euler angles `(pitch=x, yaw=y, roll=z)`.
"""

from __future__ import annotations

import array
import math
from pathlib import Path
from typing import Callable, Optional

# Local bindings for hot-loop speed
_sin = math.sin
_cos = math.cos
_asin = math.asin
_atan2 = math.atan2
_exp = math.exp
_sqrt = math.sqrt
_hypot = math.hypot
_fabs = math.fabs
_pi = math.pi


class AttrDict(dict):
    """Dictionary that also supports attribute-style access (`d.key` and `d["key"]`)."""

    def __getattr__(self, name: str):
        try:
            return self[name]
        except KeyError as exc:
            raise AttributeError(name) from exc

    def __setattr__(self, name: str, value) -> None:
        self[name] = value


class Vec3:
    """Lightweight mutable 3D vector with `.x, .y, .z` access and tuple unpacking."""

    __slots__ = ("x", "y", "z")

    def __init__(self, x: float = 0.0, y: float = 0.0, z: float = 0.0) -> None:
        self.x = float(x)
        self.y = float(y)
        self.z = float(z)

    def set(self, x: float, y: float, z: float) -> None:
        self.x = float(x)
        self.y = float(y)
        self.z = float(z)

    def copy(self) -> "Vec3":
        return Vec3(self.x, self.y, self.z)

    def as_tuple(self) -> tuple[float, float, float]:
        return (self.x, self.y, self.z)

    def __iter__(self):
        yield self.x
        yield self.y
        yield self.z

    def __getitem__(self, idx: int) -> float:
        if idx == 0:
            return self.x
        if idx == 1:
            return self.y
        if idx == 2:
            return self.z
        raise IndexError(idx)

    def __repr__(self) -> str:
        return f"Vec3({self.x:.6g}, {self.y:.6g}, {self.z:.6g})"


class Quat:
    """Lightweight mutable unit quaternion `(x, y, z, w)` matching Godot 4 conventions."""

    __slots__ = ("x", "y", "z", "w")

    def __init__(
        self, x: float = 0.0, y: float = 0.0, z: float = 0.0, w: float = 1.0
    ) -> None:
        self.x = float(x)
        self.y = float(y)
        self.z = float(z)
        self.w = float(w)

    def set(self, x: float, y: float, z: float, w: float) -> None:
        self.x = float(x)
        self.y = float(y)
        self.z = float(z)
        self.w = float(w)

    def copy(self) -> "Quat":
        return Quat(self.x, self.y, self.z, self.w)

    def normalized(self) -> "Quat":
        n = _sqrt(self.x * self.x + self.y * self.y + self.z * self.z + self.w * self.w)
        if n == 0.0:
            return Quat(0.0, 0.0, 0.0, 1.0)
        inv = 1.0 / n
        return Quat(self.x * inv, self.y * inv, self.z * inv, self.w * inv)

    def inverse(self) -> "Quat":
        """Conjugate (exact inverse for a unit quaternion, matching Godot `Quaternion.inverse()`)."""
        return Quat(-self.x, -self.y, -self.z, self.w)

    def __mul__(self, other):
        if isinstance(other, Quat):
            ax, ay, az, aw = self.x, self.y, self.z, self.w
            bx, by, bz, bw = other.x, other.y, other.z, other.w
            return Quat(
                aw * bx + ax * bw + ay * bz - az * by,
                aw * by - ax * bz + ay * bw + az * bx,
                aw * bz + ax * by - ay * bx + az * bw,
                aw * bw - ax * bx - ay * by - az * bz,
            )
        if isinstance(other, Vec3):
            rx, ry, rz = _quat_rot(
                self.x, self.y, self.z, self.w, other.x, other.y, other.z
            )
            return Vec3(rx, ry, rz)
        return NotImplemented

    @staticmethod
    def from_axis_angle(axis: Vec3 | tuple[float, float, float], angle: float) -> "Quat":
        ax, ay, az = axis[0], axis[1], axis[2]
        n = _sqrt(ax * ax + ay * ay + az * az)
        if n == 0.0:
            return Quat()
        s = _sin(0.5 * angle) / n
        return Quat(ax * s, ay * s, az * s, _cos(0.5 * angle))

    def __iter__(self):
        yield self.x
        yield self.y
        yield self.z
        yield self.w

    def __repr__(self) -> str:
        return f"Quat({self.x:.6g}, {self.y:.6g}, {self.z:.6g}, {self.w:.6g})"


# ---------------------------------------------------------------------------
# Fast scalar / math helpers (matching Godot `util.gd` and built-in math)
# ---------------------------------------------------------------------------


def clampf(x: float, lo: float, hi: float) -> float:
    return lo if x < lo else (hi if x > hi else x)


def sstep(a: float, b: float, x: float) -> float:
    """Smoothstep matching `U.sstep(a, b, x)` in `native/scripts/util.gd`."""
    t = (x - a) / (b - a)
    if t <= 0.0:
        return 0.0
    if t >= 1.0:
        return 1.0
    return t * t * (3.0 - 2.0 * t)


def wrap_a(a: float) -> float:
    """Wrap angle to `(-pi, pi]` matching `U.wrap_a(a)`."""
    return _atan2(_sin(a), _cos(a))


def shape(x: float) -> float:
    """Stick shaping curve from `Sim.shape(x)`."""
    if x < -1.0:
        x = -1.0
    elif x > 1.0:
        x = 1.0
    return 0.25 * x + 0.75 * x * x * x


def _quat_rot(
    qx: float, qy: float, qz: float, qw: float, vx: float, vy: float, vz: float
) -> tuple[float, float, float]:
    """Rotate vector `(vx, vy, vz)` by unit quaternion `(qx, qy, qz, qw)`."""
    tx = 2.0 * (qy * vz - qz * vy)
    ty = 2.0 * (qz * vx - qx * vz)
    tz = 2.0 * (qx * vy - qy * vx)
    return (
        vx + qw * tx + (qy * tz - qz * ty),
        vy + qw * ty + (qz * tx - qx * tz),
        vz + qw * tz + (qx * ty - qy * tx),
    )


def _euler_yxz_raw(
    qx: float, qy: float, qz: float, qw: float
) -> tuple[float, float, float]:
    """Extract YXZ Euler angles `(pitch=x, yaw=y, roll=z)` matching `Sim.euler_yxz`."""
    # Compute Godot Basis(q) columns directly (handles non-unit q via s = 2 / |q|^2)
    d = qx * qx + qy * qy + qz * qz + qw * qw
    s = 2.0 / d if d > 0.0 else 2.0
    xs = qx * s
    ys = qy * s
    zs = qz * s
    wx = qw * xs
    wy = qw * ys
    wz = qw * zs
    xx = qx * xs
    xy = qx * ys
    xz = qx * zs
    yy = qy * ys
    yz = qy * zs
    zz = qz * zs

    # Basis columns in Godot 4:
    # b.x = (1 - (yy + zz), xy + wz,       xz - wy)
    # b.y = (xy - wz,       1 - (xx + zz), yz + wx)
    # b.z = (xz + wy,       yz - wx,       1 - (xx + yy))
    m23 = yz - wx  # b.z.y
    c = -1.0 if m23 < -1.0 else (1.0 if m23 > 1.0 else m23)
    ex = _asin(-c)
    if _fabs(m23) < 0.9999999:
        ey = _atan2(xz + wy, 1.0 - (xx + yy))  # atan2(b.z.x, b.z.z)
        ez = _atan2(xy + wz, 1.0 - (xx + zz))  # atan2(b.x.y, b.y.y)
    else:
        ey = _atan2(-(xz - wy), 1.0 - (yy + zz))  # atan2(-b.x.z, b.x.x)
        ez = 0.0
    return (ex, ey, ez)


def euler_yxz(q: Quat) -> Vec3:
    """Three.js / Godot YXZ Euler decomposition `(x=pitch, y=yaw, z=roll)`."""
    ex, ey, ez = _euler_yxz_raw(q.x, q.y, q.z, q.w)
    return Vec3(ex, ey, ez)


# ---------------------------------------------------------------------------
# Optional baked heightmap terrain (matches `native/scripts/util.gd`)
# ---------------------------------------------------------------------------


class TerrainHeightmap:
    """Loads `native/baked/height.bin` (`601 x 601` float32 grid) for exact `U.ground_h` queries."""

    TS: float = 9000.0
    TN: int = 600

    def __init__(self, path: str | Path) -> None:
        raw = Path(path).read_bytes()
        expected_floats = (self.TN + 1) * (self.TN + 1)
        if len(raw) != expected_floats * 4:
            raise ValueError(
                f"Expected {expected_floats * 4} bytes in {path}, got {len(raw)}"
            )
        arr = array.array("f")
        arr.frombytes(raw)
        self._h = arr
        self._step = self.TS / self.TN  # 15.0 m
        self._half_ts = self.TS * 0.5  # 4500.0 m
        self._max_g = self.TN - 1e-3
        self._n = self.TN + 1  # 601

    def ground_h(self, x: float, z: float) -> float:
        """Triangle-interpolated terrain height matching `U.ground_h(x, z)`."""
        gx = (x + self._half_ts) / self._step
        if gx < 0.0:
            gx = 0.0
        elif gx > self._max_g:
            gx = self._max_g
        gz = (z + self._half_ts) / self._step
        if gz < 0.0:
            gz = 0.0
        elif gz > self._max_g:
            gz = self._max_g

        i = int(gx)
        j = int(gz)
        fx = gx - i
        fz = gz - j
        h = self._h
        idx = j * self._n + i
        h00 = h[idx]
        h10 = h[idx + 1]
        h01 = h[idx + self._n]
        h11 = h[idx + self._n + 1]
        # Same diagonal split as the mesh (00-11)
        if fx > fz:
            return h00 + (h10 - h00) * fx + (h11 - h10) * fz
        return h00 + (h11 - h01) * fx + (h01 - h00) * fz


# ---------------------------------------------------------------------------
# Main Helicopter Physics Engine (1:1 port of `native/scripts/sim.gd`)
# ---------------------------------------------------------------------------


class Sim:
    """Headless helicopter flight model, engine/drive systems, and ground contact.

    Parameters
    ----------
    mi8:
        `False` for Robinson R44 (default), `True` for Mil Mi-8.
    lev_scale:
        Multiplier on `HQ["lev"]` self-leveling (`1.0` = exact `sim.gd` parity,
        `0.0` = true unstable helicopter hover with no artificial self-leveling).
    terrain:
        Optional `TerrainHeightmap` instance or path to `native/baked/height.bin`.
        Defaults to `None` (flat ground `h = 0.0`) for maximum RL training throughput.
    on_crash:
        Optional callback `fn(msg: str)` invoked once on the first crash event.
    """

    CLA: float = 5.7
    QMAX: float = 4500.0
    IE: float = 20.0

    def __init__(
        self,
        mi8: bool = False,
        lev_scale: float = 1.0,
        terrain: Optional[TerrainHeightmap | str | Path] = None,
        on_crash: Optional[Callable[[str], None]] = None,
    ) -> None:
        self.MI8: bool = bool(mi8)
        self.lev_scale: float = float(lev_scale)
        self.on_crash = on_crash

        if terrain is None:
            self.terrain: Optional[TerrainHeightmap] = None
        elif isinstance(terrain, TerrainHeightmap):
            self.terrain = terrain
        else:
            self.terrain = TerrainHeightmap(terrain)

        if self.MI8:
            self.PHY = AttrDict(
                Om0=21.16,
                R=10.645,
                SIG=0.078,
                CD0=0.0095,
                MASS=10500.0,
                Ix=85000.0,
                Iy=80000.0,
                Iz=24000.0,
                IR=26000.0,
                HUB=Vec3(0.0, 2.55, 0.0),
                TRP=Vec3(-0.42, 2.7, 10.62),
                TAIL=Vec3(0.0, 0.9, 9.6),
                TH0=0.017,
                THR=0.245,
                ST=(0.7, 0.85),
                DIR=-1.0,
                TRK=16000.0,
                TRB=0.3,
                TRG=0.7,
                TRC=600.0,
                TRA=12.0,
                TRP0=40000.0,
                FD=(40.0, 60.0, 4.0),
                FIN=14.0,
                STB=12.0,
                DMP=(3000.0, 5000.0, 1500.0),
                SAS=AttrDict(wn=(1.0, 1.1, 0.8), A=(0.2, 0.2, 0.15)),
                KH=150000.0,
                b1r=0.046,
                kc=(1.2e6, 1e5, 4e5, 4e4),
                y0=1.87,
                agl0=1.9,
                vyLim=-4.0,
                cyc=(0.12, 0.10),
                pick=3.2,
                lag=0.12,
                cpts=(
                    (0.0, -1.9, -3.6, "n"),
                    (2.25, -1.9, 0.65, "w"),
                    (-2.25, -1.9, 0.65, "w"),
                    (0.0, -0.95, 10.35, "t"),
                ),
                HQ=AttrDict(
                    rate=(0.38, 0.50, 0.42),
                    tau=(1.0, 0.8, 1.1),
                    lev=0.32,
                    tilt=0.035,
                    torq=0.22,
                ),
            )
        else:
            self.PHY = AttrDict(
                Om0=42.7,
                R=5.03,
                SIG=0.032,
                CD0=0.0095,
                MASS=1100.0,
                Ix=2600.0,
                Iy=2500.0,
                Iz=750.0,
                IR=550.0,
                HUB=Vec3(0.0, 1.97, 0.0),
                TRP=Vec3(-0.26, 0.55, 6.38),
                TAIL=Vec3(0.0, 0.45, 6.0),
                TH0=0.012,
                THR=0.22,
                ST=(0.6, 0.8),
                DIR=1.0,
                TRK=1500.0,
                TRB=0.12,
                TRG=0.88,
                TRC=45.0,
                TRA=1.7,
                TRP0=2500.0,
                FD=(5.5, 6.0, 1.1),
                FIN=1.6,
                STB=1.5,
                DMP=(100.0, 200.0, 60.0),
                SAS=AttrDict(wn=(1.3, 1.6, 0.0), A=(0.2, 0.2, 0.0)),
                KH=0.0,
                b1r=0.0,
                kc=(8e4, 8e3, 3e4, 3e3),
                y0=1.13,
                agl0=1.12,
                vyLim=-3.6,
                cyc=(0.17, 0.13),
                pick=2.5,
                lag=0.07,
                cpts=(
                    (1.1, -1.1, -1.4, ""),
                    (-1.1, -1.1, -1.4, ""),
                    (1.1, -1.1, 1.15, ""),
                    (-1.1, -1.1, 1.15, ""),
                    (0.0, -0.33, 6.62, "t"),
                ),
                HQ=AttrDict(
                    rate=(0.62, 0.85, 0.85),
                    tau=(0.55, 0.45, 0.6),
                    lev=0.38,
                    tilt=0.045,
                    torq=0.25,
                ),
            )

        P = self.PHY
        self.Om0: float = P["Om0"]
        self.R: float = P["R"]
        self.SIG: float = P["SIG"]
        self.CD0: float = P["CD0"]
        self.MASS: float = P["MASS"]
        self.Ix: float = P["Ix"]
        self.Iy: float = P["Iy"]
        self.Iz: float = P["Iz"]
        self.IR: float = P["IR"]
        self.DIR: float = P["DIR"]
        self.AR: float = _pi * self.R * self.R
        self.HUB: Vec3 = P["HUB"]
        self.TRP: Vec3 = P["TRP"]
        self.TAIL: Vec3 = P["TAIL"]
        self.HQ: AttrDict = P["HQ"]

        # Contact points: list of AttrDict(r=Vec3, t=str, anc=Optional[tuple[float, float, float]])
        self.CPTS: list[AttrDict] = [
            AttrDict(r=Vec3(a[0], a[1], a[2]), t=a[3], anc=None) for a in P["cpts"]
        ]

        # Flight state
        self.p = Vec3()
        self.v = Vec3()
        self.q = Quat()
        self.w = Vec3()
        self.wind = Vec3()

        self.Om: float = 0.0
        self.We: float = 0.0
        self.li: float = 0.03
        self.lam: float = 0.03
        self.a1: float = 0.0
        self.b1: float = 0.0
        self.T: float = 0.0
        self.vrs: float = 0.0
        self.is_crashed: bool = False
        self.crash_msg: str = ""
        self.touch: bool = False
        self.agl: float = 0.0
        self.th: float = 0.0
        self.mu: float = 0.0
        self.Qd: float = 0.0
        self.Ttr: float = 0.0
        self.Qref: float = 0.0

        self.sas = AttrDict(
            p=0.0,
            r=0.0,
            y=0.0,
            x=0.0,
            z=0.0,
            d=0.0,
            sc=0.0,
            sp=0.0,
            pc=[0.0, 0.0, 0.0],
        )
        self.S = AttrDict()
        self.C = AttrDict(cx=0.0, cy=0.0, tx=0.0, ty=0.0, coll=0.0, ped=0.0)

        self.reset()

    @staticmethod
    def euler_yxz(qq: Quat) -> Vec3:
        """Three.js / Godot YXZ Euler decomposition `(x=pitch, y=yaw, z=roll)`."""
        return euler_yxz(qq)

    @staticmethod
    def shape(x: float) -> float:
        return shape(x)

    def ground_h(self, x: float, z: float) -> float:
        if self.terrain is None:
            return 0.0
        return self.terrain.ground_h(x, z)

    def reset(self) -> None:
        self.p.set(0.0, self.PHY["y0"], 0.0)
        self.v.set(0.0, 0.0, 0.0)
        self.q.set(0.0, 0.0, 0.0, 1.0)
        self.w.set(0.0, 0.0, 0.0)

        self.Om = 0.0
        self.We = 0.0
        self.li = 0.03
        self.lam = 0.03
        self.a1 = 0.0
        self.b1 = 0.0
        self.T = 0.0
        self.vrs = 0.0
        self.is_crashed = False
        self.crash_msg = ""
        self.touch = False
        self.agl = 0.0
        self.th = 0.0
        self.mu = 0.0
        self.Qd = 0.0
        self.Ttr = 0.0
        self.Qref = 0.0

        self.sas.update(
            p=0.0,
            r=0.0,
            y=0.0,
            x=0.0,
            z=0.0,
            d=0.0,
            sc=1.0,
            sp=1.0,
            pc=[0.0, 0.0, 0.0],
        )

        self.S.clear()
        self.S.update(
            batt=False,
            alt=False,
            avion=False,
            gov=False,
            strobe=False,
            nav=False,
            ldg=False,
            clutch=False,
            clutchE=0.0,
            key=0,
            mix=False,
            carb=0.0,
            fuelV=False,
            rbrake=True,
            twist=0.0,
            running=False,
            fuelM=24.0,
            fuelA=14.0,
            oilT=59.0,
            oilP=0.0,
            cht=59.0,
            ice=0.0,
            batQ=1.0,
            gi=0.0,
            thr=0.0,
            frac=0.0,
            carbT=15.0,
            amps=0.0,
            starter=False,
            cm=False,
            elec=False,
            low=False,
            hb=1.0,
            sas=False,
            vsi=0.0,
            map=0.0,
            hobbs=1234.5,
        )
        if self.MI8:
            self.S.update(
                eng=[
                    AttrDict(
                        ng=0.0,
                        running=False,
                        start=False,
                        st=0.0,
                        egt=15.0,
                        oil=0.0,
                        p=0.0,
                    ),
                    AttrDict(
                        ng=0.0,
                        running=False,
                        start=False,
                        st=0.0,
                        egt=15.0,
                        oil=0.0,
                        p=0.0,
                    ),
                ],
                apu=AttrDict(n=0.0, on=False, start=False, egt=15.0, air=0.0),
                cond=[0, 0],
                fcock=[False, False],
                svc=False,
                pL=False,
                pR=False,
                genL=False,
                genR=False,
                hyd=False,
                sel=0,
                pbrake=True,
                beacon=False,
                fuel=1800.0,
                hydP=0.0,
                hydB=0.0,
                mgbP=0.0,
                mgbT=15.0,
                volts=0.0,
                apuReq=False,
            )

        self.C.update(cx=0.0, cy=0.0, tx=0.0, ty=0.0, coll=0.0, ped=0.0)
        for c in self.CPTS:
            c["anc"] = None

    def quick(self) -> None:
        """Hot-start on the pad with rotor at flight RPM (exact match to `Sim.quick()`)."""
        self.reset()
        if self.MI8:
            self.S.update(
                batt=True,
                genL=True,
                genR=True,
                hyd=True,
                nav=True,
                beacon=True,
                svc=True,
                pL=True,
                pR=True,
                fcock=[True, True],
                cond=[2, 2],
                rbrake=False,
                pbrake=False,
                twist=1.0,
                gi=0.25,
            )
            for E in self.S["eng"]:
                E.update(ng=80.0, running=True, egt=650.0, oil=3.5)
            self.Om = 0.95 * self.Om0
            self.C["ped"] = 0.0
            return
        self.S.update(
            batt=True,
            alt=True,
            avion=True,
            gov=True,
            strobe=True,
            nav=True,
            clutch=True,
            clutchE=1.0,
            key=3,
            mix=True,
            fuelV=True,
            rbrake=False,
            twist=0.25,
            running=True,
            oilT=180.0,
            oilP=80.0,
            cht=330.0,
        )
        self.Om = 1.02 * self.Om0
        self.We = self.Om
        self.C["ped"] = 0.0

    def crash(self, msg: str) -> None:
        if self.is_crashed:
            return
        self.is_crashed = True
        self.crash_msg = msg
        if self.on_crash is not None:
            self.on_crash(msg)

    @staticmethod
    def _ap(x: float, t: float, k: float, dt: float) -> float:
        a = k * dt
        return x + (t - x) * (1.0 if a > 1.0 else a)

    def _sas_step_raw(
        self,
        dt: float,
        r: float,
        ex: float,
        ey: float,
        ez: float,
        wx: float,
        wy: float,
        wz: float,
    ) -> tuple[float, float, float]:
        """Limited-authority attitude-hold SAS (`Sim.sas_step`). Returns `(roll, pitch, yaw)`."""
        A = self.sas
        S = self.S
        C = self.C
        on = bool(S["sas"]) and r > 0.9 and (not self.touch) and (S["elec"] is not False)

        cx = C["cx"]
        cy = C["cy"]
        ped = C["ped"]
        pc = A["pc"]
        mv = _fabs(cx - pc[0]) + _fabs(cy - pc[1])
        mp = _fabs(ped - pc[2])
        pc[0] = cx
        pc[1] = cy
        pc[2] = ped

        ra = _hypot(wx, wz) < 0.05
        ry = _fabs(wy) < 0.05
        sc = A["sc"]
        sp = A["sp"]
        sc = sc - dt if (on and mv < 0.12 * dt and (ra or sc <= 0.0)) else 0.5
        sp = sp - dt if (on and mp < 0.05 * dt and (ry or sp <= 0.0)) else 0.5
        A["sc"] = sc
        A["sp"] = sp
        if sc > 0.0:
            A["p"] = ex
            A["r"] = ez
        if sp > 0.0:
            A["y"] = ey

        R0 = self.HQ["rate"]
        lim = self.PHY["SAS"]["A"]
        dp = 0.0 if sc > 0.0 else (ex - A["p"])
        dr = 0.0 if sc > 0.0 else (ez - A["r"])
        if on:
            ty = clampf((1.2 * dp + 0.5 * wx) / R0[0], -lim[0], lim[0])
            tx = clampf((1.2 * dr + 0.5 * wz) / R0[1], -lim[1], lim[1])
            if lim[2] > 0.0:
                dy = 0.0 if sp > 0.0 else wrap_a(ey - A["y"])
                tz = clampf((0.8 * dy + 0.5 * wy) / R0[2], -lim[2], lim[2])
            else:
                tz = 0.0
        else:
            ty = 0.0
            tx = 0.0
            tz = 0.0

        step_lim = 0.8 * dt
        ad = A["d"] + clampf(ty - A["d"], -step_lim, step_lim)
        ax = A["x"] + clampf(tx - A["x"], -step_lim, step_lim)
        az = A["z"] + clampf(tz - A["z"], -step_lim, step_lim)
        A["d"] = ad
        A["x"] = ax
        A["z"] = az
        return (ax, ad, az)  # x=roll, y=pitch, z=yaw

    def sas_step(self, dt: float, r: float) -> Vec3:
        ex, ey, ez = _euler_yxz_raw(self.q.x, self.q.y, self.q.z, self.q.w)
        ax, ad, az = self._sas_step_raw(
            dt, r, ex, ey, ez, self.w.x, self.w.y, self.w.z
        )
        return Vec3(ax, ad, az)

    def step(self, dt: float) -> None:
        """Advance physics, engine/drive systems, and ground contact by `dt` seconds."""
        # Unpack hot state into local floats for speed
        p_obj = self.p
        v_obj = self.v
        q_obj = self.q
        w_obj = self.w
        px, py, pz = p_obj.x, p_obj.y, p_obj.z
        vx, vy, vz = v_obj.x, v_obj.y, v_obj.z
        qx, qy, qz, qw = q_obj.x, q_obj.y, q_obj.z, q_obj.w
        wx, wy, wz = w_obj.x, w_obj.y, w_obj.z
        iqx, iqy, iqz, iqw = -qx, -qy, -qz, qw

        PHY = self.PHY
        HQ = self.HQ
        S = self.S
        C = self.C
        Om = self.Om
        Om0 = self.Om0
        R = self.R
        SIG = self.SIG
        MASS = self.MASS
        Ix = self.Ix
        Iy = self.Iy
        Iz = self.Iz
        DIR = self.DIR
        AR = self.AR
        terrain = self.terrain

        rho = 1.225 * _exp(-(py if py > 0.0 else 0.0) / 9000.0)
        dr = rho / 1.225
        h5 = 0.5 * rho
        hb = S["hb"]

        # Relative wind in body frame: vb = q^-1 * (v - wind)
        wind_obj = self.wind
        vbx, vby, vbz = _quat_rot(
            iqx, iqy, iqz, iqw, vx - wind_obj.x, vy - wind_obj.y, vz - wind_obj.z
        )
        r = Om / Om0
        OR = Om * R
        if OR < 5.0:
            OR = 5.0
        u = -vbz
        mu = _hypot(vbx, vbz) / OR
        self.mu = mu

        # Collective pitch & SAS
        coll = C["coll"]
        cx = C["cx"]
        cy = C["cy"]
        ped = C["ped"]
        th = PHY["TH0"] + coll * PHY["THR"]
        self.th = th

        # Compute Euler angles once (q does not change until the end of step)
        ex, ey, ez = _euler_yxz_raw(qx, qy, qz, qw)
        svx, svy, svz = self._sas_step_raw(dt, r, ex, ey, ez, wx, wy, wz)

        # Disc tilt lag
        tilt = HQ["tilt"] * hb
        k = dt / PHY["lag"]
        if k > 1.0:
            k = 1.0
        scx = shape(cx)
        scy = shape(cy)
        a1 = self.a1 + (scy * tilt - self.a1) * k
        b1 = self.b1 + (scx * tilt - self.b1) * k
        self.a1 = a1
        self.b1 = b1

        # Rotor thrust normal in body frame
        sb1 = _sin(b1)
        cb1 = _cos(b1)
        sa1 = _sin(a1)
        ca1 = _cos(a1)
        nx = sb1
        ny = ca1 * cb1
        nz = -sa1
        lc = (vbx * nx + vby * ny + vbz * nz) / OR

        # Momentum inflow (induced-power factor 1.15) with dynamic inflow
        mu2 = mu * mu
        sig_cla_2 = SIG * self.CLA * 0.5
        th_term = th * (1.0 / 3.0 + mu2 * 0.5)
        le = self.li
        for _ in range(6):
            lm = lc + le
            ct = sig_cla_2 * (th_term - lm * 0.5)
            if ct > 0.0:
                denom = _hypot(mu, lm)
                if denom < 0.015:
                    denom = 0.015
                le += (1.15 * ct / (2.0 * denom) - le) * 0.5
            else:
                le *= 0.5

        om_clamped = Om if Om > 1.0 else 1.0
        v_inf = _hypot(mu, lc + self.li)
        if v_inf < 0.02:
            v_inf = 0.02
        k_li = dt * 4.0 * om_clamped * v_inf / 0.85
        if k_li > 1.0:
            k_li = 1.0
        li = self.li + (le - self.li) * k_li
        self.li = li

        lam = lc + li
        self.lam = lam
        CT = sig_cla_2 * (th_term - lam * 0.5)

        # Vortex Ring State (VRS)
        ct_pos = CT if CT > 1e-4 else 1e-4
        lh = _sqrt(ct_pos * 0.5)
        dsc = -lc / lh
        if r > 0.5 and mu < 0.08:
            vrs_term = 1.0 - _fabs(dsc - 0.95) / 0.6
            vrs = vrs_term * (1.0 - mu / 0.08) if vrs_term > 0.0 else 0.0
        else:
            vrs = 0.0
        self.vrs = vrs

        # Ground effect (IGE)
        hub = self.HUB
        rhx, rhy, rhz = _quat_rot(qx, qy, qz, qw, hub.x, hub.y, hub.z)
        hwx = rhx + px
        hwy = rhy + py
        hwz = rhz + pz
        hA = hwy - (0.0 if terrain is None else terrain.ground_h(hwx, hwz))
        ge = 1.0
        if hA < R * 1.5:
            h_eff = hA if hA > R * 0.3 else R * 0.3
            ratio = R / (4.0 * h_eff)
            ge_raw = 1.0 / (1.0 - ratio * ratio)
            if ge_raw > 1.35:
                ge_raw = 1.35
            fade = 1.0 - mu / 0.12
            if fade > 0.0:
                ge = 1.0 + (ge_raw - 1.0) * fade

        ST = PHY["ST"]
        rho_ar_om2_r2 = rho * AR * Om * Om * R * R
        T = CT * (1.0 - 0.4 * vrs) * ge * sstep(ST[0], ST[1], r) * rho_ar_om2_r2
        self.T = T
        Qr = (
            (CT if CT > 0.0 else 0.0) * lam
            + SIG * self.CD0 * 0.125 * (1.0 + 4.6 * mu2)
        ) * (rho_ar_om2_r2 * R)

        # Tail rotor thrust & power (uses previous step's Qd, matching sim.gd)
        if Om > 1.0:
            trk_r2 = PHY["TRK"] * r * r
            tr_lim = 2.5 * trk_r2
            ttr_raw = (
                DIR * self.Qd / self.TRP.z - ped * trk_r2 * PHY["TRG"] * 0.5 * dr
            )
            Ttr = clampf(ttr_raw, -tr_lim, tr_lim)
            abs_ttr = _fabs(Ttr)
            Qtr = (
                abs_ttr * _sqrt(abs_ttr / (2.0 * rho * PHY["TRA"])) / 0.75
                + PHY["TRP0"] * r * r * r
            ) / Om
        else:
            Ttr = 0.0
            Qtr = 0.0
        self.Ttr = Ttr

        # Engine & drive
        self.Qd = 0.0
        if self.MI8:
            self.Qd = self.mi8_drive(dt, Qr + Qtr, r)
        else:
            self.r44_drive(dt, Qr + Qtr, dr)
        Qd = self.Qd

        # Body forces: rotor thrust + fuselage parasitic drag
        FD = PHY["FD"]
        fx = nx * T - h5 * FD[0] * vbx * _fabs(vbx)
        fy = ny * T - h5 * FD[1] * vby * _fabs(vby)
        fz = nz * T - h5 * FD[2] * vbz * _fabs(vbz)

        # Rotor control authority
        lf = clampf(T / (MASS * 9.81), 0.0, 1.2)
        au = (
            sstep(0.45, 0.9, r)
            * (0.25 + 0.75 * (1.0 if lf > 1.0 else lf))
            * (1.0 if hb >= 1.0 else 0.45)
        )

        # Self-leveling (scaled by `self.lev_scale`: 1.0 = sim.gd, 0.0 = unstable)
        RT = HQ["rate"]
        TA = HQ["tau"]
        lev = HQ["lev"] * self.lev_scale
        lvx = lev * (ex + 1.5 * ex * ex * ex)
        lvz = lev * (ez + 1.5 * ez * ez * ez)

        # Commanded angular rates
        wxc = -RT[0] * (scy + svy) - lvx
        wzc = -RT[1] * (scx + svx) - lvz
        wyc = -RT[2] * (shape(ped) + svz)
        if self.touch:
            wyc *= 0.5

        mx = Ix * (wxc - wx) / TA[0] * au
        mz = Iz * (wzc - wz) / TA[1] * au

        # Torque reaction: only torque changes kick the nose
        k_qref = dt / 2.5
        if k_qref > 1.0:
            k_qref = 1.0
        self.Qref += (Qd - self.Qref) * k_qref
        my = Iy * (wyc - wy) / TA[2] * au - DIR * HQ["torq"] * (Qd - self.Qref)

        # Vertical fin & horizontal stabilizer
        tail = self.TAIL
        tx_t, ty_t, tz_t = tail.x, tail.y, tail.z
        # vt = w x TAIL + vb
        vtx = (wy * tz_t - wz * ty_t) + vbx
        vty = (wz * tx_t - wx * tz_t) + vby
        au_abs = _fabs(u)
        sp = au_abs * sstep(3.0, 20.0, au_abs) + 0.5
        finx = -h5 * PHY["FIN"] * sp * vtx
        finy = -h5 * PHY["STB"] * sp * vty * 0.3
        fx += finx
        fy += finy
        # m.y += (TAIL x fin).y = tz_t * finx - tx_t * 0
        my += tz_t * finx

        # Airframe angular damping
        D = PHY["DMP"]
        mx -= wx * D[0]
        my -= wy * D[1]
        mz -= wz * D[2]

        # Transform forces to world frame
        Fwx, Fwy, Fwz = _quat_rot(qx, qy, qz, qw, fx, fy, fz)

        # Ground contact
        gh_c = 0.0 if terrain is None else terrain.ground_h(px, pz)
        agl = py - gh_c - PHY["agl0"]
        self.agl = agl
        touch = False
        if agl < 25.0:
            K0, K1, K2, K3 = PHY["kc"]
            vy_lim = PHY["vyLim"]
            pbrake = S.get("pbrake", False)
            for c in self.CPTS:
                cr = c["r"]
                crx, cry, crz = cr.x, cr.y, cr.z
                rcx, rcy, rcz = _quat_rot(qx, qy, qz, qw, crx, cry, crz)
                pwx = rcx + px
                pwy = rcy + py
                pwz = rcz + pz
                gh_p = 0.0 if terrain is None else terrain.ground_h(pwx, pwz)
                pen = gh_p - pwy
                if pen <= 0.0:
                    c["anc"] = None
                    continue
                touch = True
                # vp = q * (w x c.r) + v
                wcrx = wy * crz - wz * cry
                wcry = wz * crx - wx * crz
                wcrz = wx * cry - wy * crx
                rvx, rvy, rvz = _quat_rot(qx, qy, qz, qw, wcrx, wcry, wcrz)
                vpx = rvx + vx
                vpy = rvy + vy
                vpz = rvz + vz

                fn = K0 * pen - K1 * vpy
                if fn < 0.0:
                    fn = 0.0
                lim = 0.55 * fn
                ct_type = c["t"]
                if ct_type == "n" or (ct_type == "w" and not pbrake):
                    c["anc"] = None
                    vpbx, _, vpbz = _quat_rot(iqx, iqy, iqz, iqw, vpx, vpy, vpz)
                    fl = K3 * 4.0 if ct_type == "w" else K3 * 0.08
                    fcx_b = clampf(-fl * vpbx, -lim, lim)
                    fcz_b = clampf(-2000.0 * vpbz, -0.03 * fn, 0.03 * fn)
                    fcx, _, fcz = _quat_rot(qx, qy, qz, qw, fcx_b, 0.0, fcz_b)
                    fcy = fn
                else:
                    anc = c["anc"]
                    if anc is None:
                        anc = (pwx, pwy, pwz)
                        c["anc"] = anc
                    fcx = -K2 * (pwx - anc[0]) - K3 * vpx
                    fcz = -K2 * (pwz - anc[2]) - K3 * vpz
                    ft = _hypot(fcx, fcz)
                    if ft > lim:
                        scale = lim / ft
                        fcx *= scale
                        fcz *= scale
                        c["anc"] = (pwx, pwy, pwz)
                    fcy = fn

                Fwx += fcx
                Fwy += fcy
                Fwz += fcz
                # m += c.r x (qi * fc)
                qfcx, qfcy, qfcz = _quat_rot(iqx, iqy, iqz, iqw, fcx, fcy, fcz)
                mx += cry * qfcz - crz * qfcy
                my += crz * qfcx - crx * qfcz
                mz += crx * qfcy - cry * qfcx

                if vpy < (-2.2 if ct_type == "t" else vy_lim):
                    if ct_type == "t":
                        self.crash("Tail rotor / tail bumper strike")
                    else:
                        self.crash(f"Hard landing ({int(round(-vpy * 197.0))} ft/min)")
                if ct_type == "" and _hypot(vpx, vpz) > 13.0:
                    self.crash("Skids caught the ground at speed — rollover")
        else:
            for c in self.CPTS:
                c["anc"] = None
        self.touch = touch

        # Dynamic rollover & R44 mast bumping
        if touch:
            if _fabs(ez) > 0.55 or ex < -0.5 or ex > 0.6:
                self.crash("Dynamic rollover — blades struck the ground")
        if (
            (not self.MI8)
            and agl > 2.0
            and T < 0.15 * MASS * 9.81
            and r > 0.8
            and _fabs(wz) > 0.7
        ):
            self.crash("Mast bumping (low-G + roll)")

        # Semi-implicit Euler integration
        Fwy -= MASS * 9.81
        dt_m = dt / MASS
        vx += Fwx * dt_m
        vy += Fwy * dt_m
        vz += Fwz * dt_m
        px += vx * dt
        py += vy * dt
        pz += vz * dt

        wx += mx / Ix * dt
        wy += my / Iy * dt
        wz += mz / Iz * dt

        # q = (q * Quat(wx*dt/2, wy*dt/2, wz*dt/2, 1)).normalized()
        hdt = 0.5 * dt
        dx = wx * hdt
        dy = wy * hdt
        dz = wz * hdt
        nqx = qx + qw * dx + qy * dz - qz * dy
        nqy = qy + qw * dy + qz * dx - qx * dz
        nqz = qz + qw * dz + qx * dy - qy * dx
        nqw = qw - qx * dx - qy * dy - qz * dz
        inv_qn = 1.0 / _sqrt(nqx * nqx + nqy * nqy + nqz * nqz + nqw * nqw)

        p_obj.x, p_obj.y, p_obj.z = px, py, pz
        v_obj.x, v_obj.y, v_obj.z = vx, vy, vz
        w_obj.x, w_obj.y, w_obj.z = wx, wy, wz
        q_obj.x = nqx * inv_qn
        q_obj.y = nqy * inv_qn
        q_obj.z = nqz * inv_qn
        q_obj.w = nqw * inv_qn

        # Low-RPM warning flag
        if self.MI8:
            eng = S["eng"]
            S["low"] = bool(
                S["elec"] and r < 0.88 and (eng[0]["running"] or eng[1]["running"])
            )
        else:
            S["low"] = bool(S["elec"] and r < 0.97 and coll > 0.03)

    # ------------------------------------------------------------------
    # R44 drive: Lycoming O-540, belt clutch, sprag clutch, governor
    # ------------------------------------------------------------------
    def r44_drive(self, dt: float, Ql0: float, dr: float) -> None:
        S = self.S
        C = self.C
        Om = self.Om
        We = self.We
        Om0 = self.Om0
        IR = self.IR
        IE = self.IE

        re = We / Om0
        key = S["key"]
        mags = 0.0 if key == 0 else (1.0 if key >= 3 else 0.96)
        elec = bool(S["batt"] and S["batQ"] > 0.03)
        S["elec"] = elec

        thr = S["twist"] + 0.4 * C["coll"]
        gv = bool(S["gov"] and elec and 0.8 < re < 1.2)
        if gv:
            err = 1.02 - re
            gi = clampf(S["gi"] + err * 2.0 * dt, -1.0, 1.0)
            S["gi"] = gi
            thr += gi + err * 10.0
        else:
            S["gi"] *= 1.0 - dt
        thr = clampf(thr, 0.0, 1.0)
        S["thr"] = thr

        carbT = (
            11.0
            - 12.0 * (1.0 - thr) * clampf(re / 0.6, 0.0, 1.0)
            + S["carb"] * 32.0 * clampf(re / 0.5, 0.0, 1.0)
        )
        S["carbT"] = carbT

        running = S["running"]
        ice = S["ice"]
        if running:
            if -15.0 < carbT < 5.0:
                ice = min(0.6, ice + dt * 0.0005)
            elif carbT >= 5.0:
                ice = max(0.0, ice - dt * 0.03)
            S["ice"] = ice

        fuelOK = bool(S["fuelV"] and S["mix"] and S["fuelM"] > 0.0)
        if running and (not fuelOK or mags == 0.0 or re < 0.05 or ice > 0.55):
            running = False
        if (not running) and fuelOK and mags > 0.0 and re > 0.08 and thr < 0.6:
            running = True
        S["running"] = running

        starter = bool(key == 4 and elec)
        S["starter"] = starter
        Qs = max(0.0, 800.0 * (1.0 - re / 0.14)) if starter else 0.0

        if running:
            dr_term = dr * 1.02
            if dr_term > 1.0:
                dr_term = 1.0
            base_f = (
                (0.03 + 0.97 * (thr**1.5))
                * mags
                * (1.0 - ice)
                * (1.0 - 0.07 * S["carb"])
                * dr_term
                - 0.05 * re
            )
            frac = (base_f if base_f > 0.0 else 0.0) * clampf(re * 2.5, 0.0, 1.0)
        else:
            frac = 0.0
        S["frac"] = frac

        Qn = (
            self.QMAX * frac
            + Qs
            - (
                (30.0 + 320.0 * re * re + (0.0 if running else 220.0))
                if We > 0.01
                else 0.0
            )
        )
        Ql = Ql0 + ((30.0 + (1200.0 if S["rbrake"] else 0.0)) if Om > 0.01 else 0.0)

        tgt = 1.0 if S["clutch"] else 0.0
        cm = False
        clutchE = S["clutchE"]
        if elec and clutchE != tgt:
            sgn = 1.0 if tgt > clutchE else -1.0
            clutchE = clampf(clutchE + sgn * dt / 9.0, 0.0, 1.0)
            S["clutchE"] = clutchE
            cm = True
        S["cm"] = cm

        if clutchE >= 1.0 and (Om - 0.3) <= We <= (Om + 0.6):
            aE = Qn / IE
            aR = -Ql / IR
            aC = (Qn - Ql) / (IE + IR)
            if aR > aE:
                We += aE * dt
                Om += aR * dt
            else:
                Om += aC * dt
                We = Om
                self.Qd = Ql + IR * aC
        else:
            e2 = clutchE * clutchE
            q_cap_eng = Qn * 0.9 + (We - 0.35 * Om0) * 60.0
            if q_cap_eng < 0.0:
                q_cap_eng = 0.0
            q_hi = e2 * 1500.0
            if q_cap_eng < q_hi:
                q_hi = q_cap_eng
            Qd = clampf(e2 * 3000.0 * (We - Om), 0.0, q_hi)
            self.Qd = Qd
            We += (Qn - Qd) / IE * dt
            Om += (Qd - Ql) / IR * dt

        self.We = We if We > 0.0 else 0.0
        self.Om = Om if Om > 0.0 else 0.0

        if running:
            fuelM = S["fuelM"] - (2.5 + 16.0 * frac * re) / 3600.0 * dt
            if fuelM < 0.0:
                fuelM = 0.0
            fuelA = S["fuelA"]
            if fuelA > 0.0 and fuelM < 29.0:
                t_xf = dt * 0.004
                if fuelA < t_xf:
                    t_xf = fuelA
                fuelA -= t_xf
                fuelM += t_xf
                S["fuelA"] = fuelA
            S["fuelM"] = fuelM

        ap = self._ap
        S["oilP"] = ap(
            S["oilP"], clampf(18.0 + 75.0 * re, 0.0, 92.0) if running else 0.0, 1.5, dt
        )
        S["oilT"] = ap(
            S["oilT"],
            110.0 + 90.0 * re * (0.5 + 0.5 * frac) if running else 59.0,
            0.012,
            dt,
        )
        S["cht"] = ap(
            S["cht"],
            220.0 + 260.0 * frac * re + 40.0 * re if running else 59.0,
            0.05,
            dt,
        )

        chg = bool(S["alt"] and running and re > 0.5 and S["batt"])
        load = (
            (
                2.0
                + (6.0 if S["avion"] else 0.0)
                + (8.0 if S["ldg"] else 0.0)
                + (3.0 if S["nav"] else 0.0)
                + (2.0 if S["strobe"] else 0.0)
                + (10.0 if cm else 0.0)
            )
            if elec
            else 0.0
        ) + (150.0 if starter else 0.0)
        batQ = S["batQ"]
        S["amps"] = min(60.0, (1.0 - batQ) * 300.0 + 3.0) if chg else -load
        S["batQ"] = clampf(
            batQ + ((1.0 - batQ) * 0.01 if chg else -load * 1.5e-5) * dt, 0.0, 1.0
        )

    # ------------------------------------------------------------------
    # Mi-8 drive: twin TV3-117 turbines, AI-9V APU, gearbox hydraulics
    # ------------------------------------------------------------------
    def mi8_drive(self, dt: float, Ql: float, r: float) -> float:
        S = self.S
        C = self.C
        A = S["apu"]
        E0, E1 = S["eng"]
        ap = self._ap

        gen = bool((S["genL"] and E0["ng"] > 60.0) or (S["genR"] and E1["ng"] > 60.0))
        elec = bool((S["batt"] and S["batQ"] > 0.05) or gen)
        S["elec"] = elec
        S["volts"] = (
            28.4 if gen else ((22.0 + 3.0 * S["batQ"]) if S["batt"] else 0.0)
        )
        drain = (
            0.0035
            if A["start"]
            else (0.002 if (E0["start"] or E1["start"]) else (0.0002 if elec else 0.0))
        )
        S["batQ"] = clampf(S["batQ"] + (0.004 if gen else -drain) * dt, 0.0, 1.0)

        fuelP = bool(elec and S["svc"] and S["fuel"] > 0.0)
        if S["apuReq"] and elec and fuelP and not A["on"]:
            A["start"] = True
        S["apuReq"] = False

        if A["start"]:
            an = min(100.0, A["n"] + dt * (3.0 if A["n"] < 30.0 else 8.0))
            A["n"] = an
            if an >= 100.0:
                A["start"] = False
                A["on"] = True
        if A["on"] and not fuelP:
            A["on"] = False
        if not A["on"] and not A["start"]:
            A["n"] = max(0.0, A["n"] - dt * 10.0)
        A["egt"] = ap(
            A["egt"],
            (640.0 if A["n"] > 25.0 else 200.0)
            if A["start"]
            else (520.0 if A["on"] else 15.0),
            0.6 if (A["on"] or A["start"]) else 0.08,
            dt,
        )
        A["air"] = (
            2.2 if A["on"] else ((A["n"] / 100.0 * 1.4) if A["start"] else 0.0)
        )

        # Governor: pitch-gas correlator + integral trim holds rotor at 95%
        cond = S["cond"]
        if cond[0] == 2 or cond[1] == 2:
            S["gi"] = clampf(S["gi"] + (0.95 - r) * 1.2 * dt, -0.5, 1.0)
        dem = clampf(S["gi"] + (0.95 - r) * 8.0 + 0.55 * C["coll"], 0.0, 1.0) * S["twist"]
        gNg = max(66.0, 60.0 + 40.0 * (dem**0.625))

        P = 0.0
        fcock = S["fcock"]
        has_boost = bool(S["pL"] or S["pR"] or S["fuel"] > 0.0)
        for i in range(2):
            E = S["eng"][i]
            fOK = bool(fuelP and fcock[i] and has_boost and cond[i] > 0)
            if E["start"]:
                E["st"] += dt
                if A["air"] > 1.2:
                    E["ng"] += dt * (
                        (1.5 if E["ng"] < 40.0 else 2.2)
                        if E["running"]
                        else (1.6 if E["ng"] < 22.0 else 0.15)
                    )
                if not E["running"] and E["ng"] > 14.0 and fOK:
                    E["running"] = True
                if E["ng"] >= 55.0 or E["st"] > 70.0 or not elec:
                    E["start"] = False
            if E["running"] and not fOK:
                E["running"] = False
            if E["running"] and not E["start"]:
                tg = gNg if cond[i] == 2 else 66.0
                if E["ng"] < 64.0:
                    E["ng"] += dt * 2.2
                else:
                    E["ng"] += (tg - E["ng"]) * dt / (
                        1.0 + (1.6 if E["ng"] < 75.0 else 0.4)
                    )
            if not E["running"] and not E["start"]:
                E["ng"] = max(0.0, E["ng"] - dt * (5.0 if E["ng"] > 20.0 else 2.5))

            if E["running"]:
                ng_norm = (E["ng"] - 60.0) / 40.0
                ep = 1.45e6 * (ng_norm**1.6) if ng_norm > 0.0 else 0.0
            else:
                ep = 0.0
            E["p"] = ep
            P += ep
            E["egt"] = ap(
                E["egt"],
                (
                    (700.0 - 4.0 * E["ng"])
                    if E["ng"] < 60.0
                    else (430.0 + 520.0 * clampf((E["ng"] - 62.0) / 38.0, 0.0, 1.1))
                )
                if E["running"]
                else 15.0,
                0.8 if E["running"] else 0.05,
                dt,
            )
            E["oil"] = ap(
                E["oil"],
                clampf(E["ng"] / 20.0, 0.0, 3.8) if E["running"] else 0.0,
                1.2,
                dt,
            )

        if P > 0.0:
            nrun = int(E0["running"]) + int(E1["running"])
            S["fuel"] = max(0.0, S["fuel"] - (nrun * 70.0 + P * 2.5e-4) / 3600.0 * dt)

        om_eff = self.Om if self.Om > 0.25 * self.Om0 else 0.25 * self.Om0
        Qe = min(P / om_eff, 2.4e5)
        Qb = (600.0 + (6e4 if S["rbrake"] else 0.0)) if self.Om > 0.01 else 0.0
        self.Om = max(0.0, self.Om + (Qe - Ql - Qb) / self.IR * dt)

        S["hydP"] = (
            ap(S["hydP"], 65.0 * sstep(0.2, 0.55, r), 2.0, dt)
            if S["hyd"]
            else ap(S["hydP"], 0.0, 1.0, dt)
        )
        S["hydB"] = (
            ap(S["hydB"], 48.0 * sstep(0.3, 0.6, r), 2.0, dt)
            if (S["hydP"] < 30.0 and r > 0.3)
            else ap(S["hydB"], 0.0, 1.0, dt)
        )
        S["hb"] = 1.0 if (S["hydP"] > 30.0 or S["hydB"] > 30.0) else 0.3
        S["mgbP"] = ap(S["mgbP"], 4.0 * sstep(0.15, 0.6, r), 1.0, dt)
        S["mgbT"] = ap(S["mgbT"], 15.0 + 60.0 * r, 0.01, dt)
        return Qe
