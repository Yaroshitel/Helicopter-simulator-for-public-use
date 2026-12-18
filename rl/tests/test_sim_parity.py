"""Parity and physics verification tests for `rl/sim.py` against `native/scripts/sim.gd`."""

from __future__ import annotations

import math
import sys
from pathlib import Path

import pytest

# Allow running pytest from either repo root or `rl/`
RL_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = RL_DIR.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from rl.sim import Quat, Sim, TerrainHeightmap, Vec3, euler_yxz, shape, sstep, wrap_a

DT = 1.0 / 240.0
HEIGHT_BIN = REPO_ROOT / "native" / "baked" / "height.bin"


def run_sim(sim: Sim, secs: float, ctrl_fn=None) -> None:
    steps = int(secs * 240)
    for i in range(steps):
        if ctrl_fn is not None:
            ctrl_fn(i * DT)
        sim.step(DT)


# ---------------------------------------------------------------------------
# 1. Exact scenarios from `native/tools/test_sim.gd`
# ---------------------------------------------------------------------------


def test_r44_quick_start_and_liftoff():
    """Replicates test_sim.gd #1: R44 quick start -> idle on pad -> raise collective."""
    s = Sim(mi8=False)
    s.quick()
    s.S.twist = 0.25
    run_sim(s, 2.0)

    assert s.Om / s.Om0 == pytest.approx(1.02, abs=0.02)
    assert s.We / s.Om0 == pytest.approx(1.02, abs=0.02)
    assert s.touch is True
    assert not s.is_crashed

    def hov(_t: float) -> None:
        s.C.coll = min(0.58, max(0.0, s.C.coll + 0.3 / 240.0))
        s.C.ped = -0.25

    run_sim(s, 6.0, hov)
    assert s.agl >= 0.3, f"R44 did not lift off (agl={s.agl:.3f})"
    assert not s.is_crashed, f"R44 crashed unexpectedly: {s.crash_msg}"
    assert 0.95 < s.Om / s.Om0 < 1.06


def test_r44_cold_start_and_governor():
    """Replicates test_sim.gd #2: R44 cold start, clutch engage, governor to 101-102%."""
    s = Sim(mi8=False)
    s.S.rbrake = False
    s.S.fuelV = True
    s.S.batt = True
    s.S.strobe = True
    s.S.mix = True
    s.S.twist = 0.1
    s.S.key = 4
    run_sim(s, 4.0)
    s.S.key = 3
    run_sim(s, 3.0)

    assert s.S.running is True, "R44 engine did not start"
    assert s.S.oilP > 15.0

    s.S.alt = True
    s.S.clutch = True
    run_sim(
        s,
        30.0,
        lambda _t: setattr(
            s.S,
            "twist",
            min(1.0, max(0.0, s.S.twist + (0.6 - s.We / s.Om0) * 0.5 / 240.0)),
        ),
    )
    s.S.gov = True
    run_sim(
        s,
        15.0,
        lambda _t: setattr(s.S, "twist", min(1.0, s.S.twist + 0.1 / 240.0)),
    )

    assert s.S.clutchE == pytest.approx(1.0, abs=1e-6)
    assert s.Om / s.Om0 >= 0.99, f"Governor did not reach 101-102% (r={s.Om / s.Om0:.4f})"


def test_mi8_cold_start_and_liftoff():
    """Replicates test_sim.gd #3: Mi-8 APU, twin TV3-117 start, AUTO governor, liftoff."""
    m = Sim(mi8=True)
    m.S.rbrake = False
    m.S.batt = True
    m.S.beacon = True
    m.S.svc = True
    m.S.pL = True
    m.S.pR = True
    m.S.fcock = [True, True]
    m.S.apuReq = True
    run_sim(m, 25.0)

    assert m.S.apu.on is True
    assert m.S.apu.air == pytest.approx(2.2, abs=1e-3)

    m.S.cond[0] = 1
    m.S.sel = 0
    m.S.eng[0].update(start=True, st=0.0)
    run_sim(m, 50.0)

    m.S.cond[1] = 1
    m.S.sel = 1
    m.S.eng[1].update(start=True, st=0.0)
    run_sim(m, 50.0)

    assert m.S.eng[0].running is True
    assert m.S.eng[1].running is True
    assert m.S.eng[0].ng > 60.0
    assert m.S.eng[1].ng > 60.0

    m.S.genL = True
    m.S.genR = True
    m.S.apu.on = False
    m.S.hyd = True
    m.S.cond = [2, 2]
    m.S.twist = 1.0
    m.S.pbrake = False
    run_sim(m, 40.0)

    assert m.Om / m.Om0 >= 0.93, f"Mi-8 rotor not at 95% (r={m.Om / m.Om0:.4f})"
    assert m.S.hydP > 60.0

    def lift(_t: float) -> None:
        m.C.coll = min(0.62, max(0.0, m.C.coll + 0.2 / 240.0))
        m.C.ped = 0.25

    run_sim(m, 10.0, lift)
    assert m.agl >= 0.3, f"Mi-8 did not lift off (agl={m.agl:.3f})"
    assert not m.is_crashed, f"Mi-8 crashed unexpectedly: {m.crash_msg}"


def test_mi8_quick_start_liftoff():
    """Mi-8 quick-start lifts off cleanly when collective is raised."""
    m = Sim(mi8=True)
    m.quick()
    run_sim(m, 1.0)
    assert not m.is_crashed

    def lift(_t: float) -> None:
        m.C.coll = min(0.62, max(0.0, m.C.coll + 0.2 / 240.0))
        m.C.ped = 0.25

    run_sim(m, 8.0, lift)
    assert m.agl >= 0.3
    assert not m.is_crashed


# ---------------------------------------------------------------------------
# 2. Godot 4 Math & Euler YXZ Convention Checks
# ---------------------------------------------------------------------------


def test_euler_yxz_convention():
    """Replicates test_sim.gd Euler check + full YXZ round-trip + gimbal lock."""
    # Exact test_sim.gd case: Quaternion(UP, 0.5) * Quaternion(RIGHT, 0.2)
    q_up = Quat.from_axis_angle((0.0, 1.0, 0.0), 0.5)
    q_right = Quat.from_axis_angle((1.0, 0.0, 0.0), 0.2)
    e = Sim.euler_yxz(q_up * q_right)
    assert e.x == pytest.approx(0.2, abs=1e-7)
    assert e.y == pytest.approx(0.5, abs=1e-7)
    assert e.z == pytest.approx(0.0, abs=1e-7)

    # Full YXZ composition: Ry(yaw) * Rx(pitch) * Rz(roll)
    yaw, pitch, roll = -0.73, 0.31, -0.42
    qy = Quat.from_axis_angle((0.0, 1.0, 0.0), yaw)
    qx = Quat.from_axis_angle((1.0, 0.0, 0.0), pitch)
    qz = Quat.from_axis_angle((0.0, 0.0, 1.0), roll)
    e3 = euler_yxz(qy * qx * qz)
    assert e3.x == pytest.approx(pitch, abs=1e-7)
    assert e3.y == pytest.approx(yaw, abs=1e-7)
    assert e3.z == pytest.approx(roll, abs=1e-7)

    # Gimbal lock at pitch = +pi/2
    q_gl = Quat.from_axis_angle((0.0, 1.0, 0.0), 0.4) * Quat.from_axis_angle(
        (1.0, 0.0, 0.0), math.pi * 0.5
    )
    e_gl = euler_yxz(q_gl)
    assert e_gl.x == pytest.approx(math.pi * 0.5, abs=1e-6)
    assert e_gl.z == pytest.approx(0.0, abs=1e-7)


def test_math_helpers():
    assert sstep(0.0, 1.0, -1.0) == 0.0
    assert sstep(0.0, 1.0, 0.5) == pytest.approx(0.5)
    assert sstep(0.0, 1.0, 2.0) == 1.0
    assert wrap_a(math.pi * 2.0 + 0.3) == pytest.approx(0.3, abs=1e-7)
    assert wrap_a(-math.pi * 2.0 - 0.3) == pytest.approx(-0.3, abs=1e-7)
    assert shape(0.0) == 0.0
    assert shape(1.0) == 1.0
    assert shape(-1.0) == -1.0
    assert shape(0.5) == pytest.approx(0.25 * 0.5 + 0.75 * 0.125)


# ---------------------------------------------------------------------------
# 3. Failure, Hazard, and Crash Triggers
# ---------------------------------------------------------------------------


def test_crash_hard_landing_and_callback_once():
    events: list[str] = []
    s = Sim(mi8=False, on_crash=events.append)
    s.quick()
    # Drop straight into ground faster than R44 vyLim (-3.6 m/s)
    s.p.set(0.0, 1.05, 0.0)
    s.v.set(0.0, -6.0, 0.0)
    s.step(DT)
    s.step(DT)

    assert s.is_crashed is True
    assert "Hard landing" in s.crash_msg
    assert len(events) == 1


def test_crash_tail_strike():
    s = Sim(mi8=False)
    s.quick()
    # Pitch nose up (+X rotation) so aft tail contact point (0, -0.33, 6.62) dips below y=0
    s.q = Quat.from_axis_angle((1.0, 0.0, 0.0), 0.35)
    s.p.set(0.0, 1.9, 0.0)
    s.v.set(0.0, -3.0, 0.0)
    s.step(DT)

    assert s.is_crashed is True
    assert "Tail rotor" in s.crash_msg


def test_crash_skid_rollover_at_speed():
    s = Sim(mi8=False)
    s.quick()
    s.p.set(0.0, 1.05, 0.0)
    s.v.set(16.0, -0.5, 0.0)
    s.step(DT)

    assert s.is_crashed is True
    assert "rollover" in s.crash_msg.lower()


def test_crash_dynamic_rollover():
    s = Sim(mi8=False)
    s.quick()
    # Excessive roll angle (> 0.55 rad) while touching the ground
    s.q = Quat.from_axis_angle((0.0, 0.0, 1.0), 0.65)
    s.p.set(0.0, 1.1, 0.0)
    s.v.set(0.0, 0.0, 0.0)
    s.step(DT)

    assert s.is_crashed is True
    assert "Dynamic rollover" in s.crash_msg


def test_crash_r44_mast_bumping_only_on_r44():
    # R44: low-G (coll=0) + high roll rate (|w.z| > 0.7) at agl > 2 with rotor > 80%
    r44 = Sim(mi8=False)
    r44.quick()
    r44.p.set(0.0, 20.0, 0.0)
    r44.v.set(0.0, 0.0, 0.0)
    r44.w.set(0.0, 0.0, 1.0)
    r44.C.coll = 0.0
    r44.step(DT)
    assert r44.is_crashed is True
    assert "Mast bumping" in r44.crash_msg

    # Mi-8 has an articulated rotor -> mast bumping trigger must NOT fire
    mi8 = Sim(mi8=True)
    mi8.quick()
    mi8.p.set(0.0, 20.0, 0.0)
    mi8.v.set(0.0, 0.0, 0.0)
    mi8.w.set(0.0, 0.0, 1.0)
    mi8.C.coll = 0.0
    mi8.step(DT)
    assert mi8.is_crashed is False


def test_vrs_and_low_rpm_warnings():
    s = Sim(mi8=False)
    s.quick()
    s.p.set(0.0, 80.0, 0.0)
    s.C.coll = 0.45
    # Vertical descent near VRS sweet spot (dsc ~ 0.95) at zero horizontal speed
    s.v.set(0.0, -5.0, 0.0)
    run_sim(s, 0.5)
    assert s.vrs > 0.0, f"Expected VRS > 0 during vertical descent, got {s.vrs}"

    # Low RPM flag on R44: elec=True, r < 0.97, coll > 0.03
    s.Om = 0.90 * s.Om0
    s.We = s.Om
    s.C.coll = 0.2
    s.step(DT)
    assert s.S.low is True

    # Low RPM flag on Mi-8: elec=True, r < 0.88, engine running
    m = Sim(mi8=True)
    m.quick()
    m.Om = 0.80 * m.Om0
    m.step(DT)
    assert m.S.low is True


# ---------------------------------------------------------------------------
# 4. Self-Leveling (`lev_scale`), Wind, and SAS
# ---------------------------------------------------------------------------


def test_lev_scale_controls_self_leveling():
    """lev_scale=1.0 restores a tilted aircraft toward level; lev_scale=0.0 does not."""
    s_lev = Sim(mi8=False, lev_scale=1.0)
    s_raw = Sim(mi8=False, lev_scale=0.0)
    for s in (s_lev, s_raw):
        s.quick()
        s.p.set(0.0, 30.0, 0.0)
        s.q = Quat.from_axis_angle((0.0, 0.0, 1.0), 0.25)  # rolled 0.25 rad
        s.C.coll = 0.45

    run_sim(s_lev, 3.0)
    run_sim(s_raw, 3.0)

    roll_lev = abs(euler_yxz(s_lev.q).z)
    roll_raw = abs(euler_yxz(s_raw.q).z)
    assert roll_lev < 0.12, f"Expected lev_scale=1.0 to self-level, roll={roll_lev:.3f}"
    assert roll_raw > 0.22, f"Expected lev_scale=0.0 to stay tilted, roll={roll_raw:.3f}"
    assert roll_lev < roll_raw * 0.6


def test_wind_and_sas():
    # Wind pushes hovering helicopter downwind
    s_calm = Sim(mi8=False)
    s_wind = Sim(mi8=False)
    for s in (s_calm, s_wind):
        s.quick()
        s.p.set(0.0, 30.0, 0.0)
        s.C.coll = 0.45
    s_wind.wind.set(10.0, 0.0, 0.0)
    run_sim(s_calm, 3.0)
    run_sim(s_wind, 3.0)
    assert s_wind.p.x > s_calm.p.x + 1.0
    assert s_wind.v.x > 0.5

    # SAS engages airborne and generates corrective actuator output when disturbed
    s_sas = Sim(mi8=False, lev_scale=0.0)
    s_sas.quick()
    s_sas.p.set(0.0, 30.0, 0.0)
    s_sas.C.coll = 0.45
    s_sas.S.sas = True
    run_sim(s_sas, 1.0)  # allow SAS sc/sp timers to lock attitude reference
    assert s_sas.sas.sc <= 0.0
    s_sas.w.set(0.3, 0.0, 0.0)
    run_sim(s_sas, 0.5)
    assert abs(s_sas.sas.d) > 0.01


# ---------------------------------------------------------------------------
# 5. Optional Baked Terrain Heightmap (`native/baked/height.bin`)
# ---------------------------------------------------------------------------


@pytest.mark.skipif(not HEIGHT_BIN.exists(), reason="native/baked/height.bin not found")
def test_heightmap_loading_and_interpolation():
    hm = TerrainHeightmap(HEIGHT_BIN)
    # Helipad origin is flat near 0.0
    assert hm.ground_h(0.0, 0.0) == pytest.approx(0.0, abs=1e-3)
    # Lake center at (230, 265) is carved below water level (-3.2 m)
    assert hm.ground_h(230.0, 265.0) < -3.2
    # Out-of-bounds clamping does not crash
    h_edge = hm.ground_h(99999.0, -99999.0)
    assert math.isfinite(h_edge)

    # Verify triangle interpolation consistency inside a cell (both triangles fx > fz and fx <= fz)
    step = hm.TS / hm.TN
    x0, z0 = 1500.0, 1500.0
    h00 = hm.ground_h(x0, z0)
    h10 = hm.ground_h(x0 + step, z0)
    h01 = hm.ground_h(x0, z0 + step)
    h11 = hm.ground_h(x0 + step, z0 + step)
    # Upper-left triangle (fx=0.75 > fz=0.25)
    assert hm.ground_h(x0 + 0.75 * step, z0 + 0.25 * step) == pytest.approx(
        h00 + (h10 - h00) * 0.75 + (h11 - h10) * 0.25, abs=1e-5
    )
    # Lower-right triangle (fx=0.25 <= fz=0.75)
    assert hm.ground_h(x0 + 0.25 * step, z0 + 0.75 * step) == pytest.approx(
        h00 + (h11 - h01) * 0.25 + (h01 - h00) * 0.75, abs=1e-5
    )

    # Sim accepts terrain path or TerrainHeightmap instance
    sim_t = Sim(mi8=False, terrain=hm)
    assert sim_t.ground_h(230.0, 265.0) == pytest.approx(hm.ground_h(230.0, 265.0))


# ---------------------------------------------------------------------------
# 6. Numeric Trajectory Parity Against Godot 4.4.1 (`native/scripts/sim.gd`)
# ---------------------------------------------------------------------------


@pytest.mark.skipif(not HEIGHT_BIN.exists(), reason="native/baked/height.bin not found")
def test_numeric_parity_against_godot_snapshots():
    """Compares 3D maneuver trajectories (wind + SAS + cyclic + collective) against
    golden snapshots captured directly from Godot v4.4.1 running `native/scripts/sim.gd`.
    Residual ~1e-6 to 2e-5 reflects Godot float32 Vector3/Quaternion vs Python float64.
    """
    hm = TerrainHeightmap(HEIGHT_BIN)

    # R44 quick + lift + 3D maneuver with wind & SAS
    r = Sim(mi8=False, terrain=hm)
    r.quick()
    r.S.twist = 0.25
    run_sim(r, 2.0)

    def r_lift(_t: float) -> None:
        r.C.coll = min(0.58, max(0.0, r.C.coll + 0.3 / 240.0))
        r.C.ped = -0.25

    run_sim(r, 6.0, r_lift)
    r.wind.set(4.5, 0.0, -3.0)
    r.S.sas = True

    def r_man(t: float) -> None:
        r.C.coll = 0.50
        r.C.cx = 0.25 * math.sin(t * 1.3)
        r.C.cy = 0.30 * math.cos(t * 0.9)
        r.C.ped = -0.18 + 0.1 * math.sin(t)

    run_sim(r, 4.0, r_man)

    assert r.p.as_tuple() == pytest.approx(
        (2.0830948353, 9.8412904739, -1.5041915178), rel=1e-4, abs=1e-4
    )
    assert r.v.as_tuple() == pytest.approx(
        (1.1772686243, -0.4969808459, -0.5398677588), rel=1e-4, abs=1e-4
    )
    assert tuple(r.q) == pytest.approx(
        (0.0118187778, 0.0441128127, -0.0022980480, 0.9989540577), abs=1e-4
    )
    assert r.w.as_tuple() == pytest.approx(
        (0.0330113247, 0.0540763140, 0.0413052253), abs=1e-4
    )
    assert r.Om == pytest.approx(43.4012976565, rel=1e-5)
    assert r.T == pytest.approx(10380.0663761988, rel=1e-5)

    # Mi-8 quick + lift + 3D maneuver with wind & SAS
    m = Sim(mi8=True, terrain=hm)
    m.quick()
    run_sim(m, 1.0)

    def m_lift(_t: float) -> None:
        m.C.coll = min(0.62, max(0.0, m.C.coll + 0.2 / 240.0))
        m.C.ped = 0.25

    run_sim(m, 6.0, m_lift)
    m.wind.set(-5.0, 0.0, 2.5)
    m.S.sas = True

    def m_man(t: float) -> None:
        m.C.coll = 0.52
        m.C.cx = -0.20 * math.sin(t * 1.1)
        m.C.cy = 0.25 * math.cos(t * 0.8)
        m.C.ped = 0.20 + 0.1 * math.cos(t)

    run_sim(m, 4.0, m_man)

    assert m.p.as_tuple() == pytest.approx(
        (-1.5503610373, 20.8504905701, -0.3704153299), rel=1e-4, abs=1e-4
    )
    assert m.v.as_tuple() == pytest.approx(
        (-0.8723082542, 0.8772790432, -0.0502371155), rel=1e-4, abs=1e-4
    )
    assert tuple(m.q) == pytest.approx(
        (0.0016146395, 0.1869094968, 0.0087697757, 0.9823367596), abs=1e-4
    )
    assert m.Om == pytest.approx(20.0465469344, rel=1e-5)
    assert m.T == pytest.approx(97096.5309931593, rel=1e-5)

