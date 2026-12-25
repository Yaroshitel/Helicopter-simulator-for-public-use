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

from rl.sim import (
    AIRCRAFT_IDS,
    Quat,
    Sim,
    TerrainHeightmap,
    Vec3,
    euler_yxz,
    shape,
    sstep,
    wrap_a,
)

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


@pytest.mark.parametrize("air", AIRCRAFT_IDS)
def test_mast_bumping_only_on_2blade_teetering(air: str):
    """Low-G mast bumping triggers on 2-blade teetering rotors (r22/r44/r66/ah1),
    and does not trigger on 4/5-blade articulated/rigid rotors (bell407/h135/mi8/mi24/mi35/ah64).
    """
    s = Sim(air)
    s.quick()
    s.p.set(0.0, 20.0, 0.0)
    s.v.set(0.0, 0.0, 0.0)
    s.w.set(0.0, 0.0, 1.0)
    s.C.coll = 0.0
    s.step(DT)
    if air in ("r22", "r44", "r66", "ah1"):
        assert s.BLADES == 2
        assert s.is_crashed is True
        assert "Mast bumping" in s.crash_msg
    else:
        assert s.BLADES >= 4
        assert s.is_crashed is False


def test_piston_q_s_and_ir_s_scaling():
    """Verify R1 piston q_s=QMAX/4500 and ir_s=IR/550 scaling on R22 vs R44."""
    r22 = Sim("r22")
    r44 = Sim("r44")
    assert r22.QMAX == pytest.approx(2350.0)
    assert r44.QMAX == pytest.approx(4500.0)

    # 1. Starter torque scales with q_s = QMAX / 4500
    for s in (r22, r44):
        s.S.batt = True
        s.S.key = 4
        s.S.clutch = False
        s.S.rbrake = False
        s.step(DT)
    # At We=0, starter Qs = 800 * q_s, friction=0 (since We==0 at start of step), Qd=0
    assert r22.We == pytest.approx(800.0 * (2350.0 / 4500.0) / r22.IE * DT, rel=1e-6)
    assert r44.We == pytest.approx(800.0 * 1.0 / r44.IE * DT, rel=1e-6)

    # 2. Rotor brake deceleration scales with q_s and ir_s = IR / 550
    r22_b = Sim("r22")
    r44_b = Sim("r44")
    for s in (r22_b, r44_b):
        s.Om = 0.5 * s.Om0
        s.We = 0.0
        s.S.rbrake = True
        s.S.clutch = False
        om_before = s.Om
        s.step(DT)
        q_s = s.QMAX / 4500.0
        ir_s = s.IR / 550.0
        # At coll=0, Om=0.5*Om0 on pad: Ql = Qr + Qtr + 30*q_s + 1200*ir_s
        # Compare against brake off to isolate exact brake term 1200 * ir_s / IR * DT
        s_nb = Sim(s.AIR)
        s_nb.Om = 0.5 * s_nb.Om0
        s_nb.We = 0.0
        s_nb.S.rbrake = False
        s_nb.S.clutch = False
        s_nb.step(DT)
        d_om = s_nb.Om - s.Om
        assert d_om == pytest.approx(1200.0 * ir_s / s.IR * DT, rel=1e-6)
        assert om_before > s.Om


@pytest.mark.parametrize("air", AIRCRAFT_IDS)
def test_low_rpm_warning_thresholds(air: str):
    """Verify R1 S.low RPM warning thresholds: 0.88 Soviet vs 0.94 Western turbine vs 0.97 piston."""
    s = Sim(air)
    s.quick()
    s.C.coll = 0.2
    if s.IS_SOVIET:
        lim = 0.88
    elif s.IS_TURBINE:
        lim = 0.94
    else:
        lim = 0.97

    # Just above threshold -> S.low stays False
    s.Om = (lim + 0.015) * s.Om0
    s.We = s.Om
    s.step(DT)
    assert s.S.low is False, f"{air}: expected S.low=False above {lim}"

    # Below threshold -> S.low triggers True
    s.Om = (lim - 0.025) * s.Om0
    s.We = s.Om
    s.step(DT)
    assert s.S.low is True, f"{air}: expected S.low=True below {lim}"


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
    assert s_sas.sas.sc <= 1e-12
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
# 6. 10-Helicopter Fleet Stability, Liftoff, and Godot 4.4.1 Numeric Parity
# ---------------------------------------------------------------------------

GODOT_SNAPSHOTS: dict[str, dict[str, object]] = {
    "r22": {
        "p": (2.25645565986633, 32.0057220458984, -1.48300731182098),
        "v": (1.24712097644806, 3.98348069190979, -0.513708114624023),
        "q": (0.0127113545313478, 0.0333935543894768, -0.00159402133431286, 0.999360144138336),
        "w": (0.0318200178444386, 0.0612857565283775, 0.0400674529373646),
        "Om": 56.3448397504347,
        "T": 5901.5586512184,
    },
    "r44": {
        "p": (1.90544319152832, 28.9137935638428, -1.13256299495697),
        "v": (1.05247390270233, 3.66965818405151, -0.370140671730042),
        "q": (0.00958653911948204, -0.0240322966128588, -0.000875323254149407, 0.999664843082428),
        "w": (0.0273388493806124, 0.0462834537029266, 0.0350069180130959),
        "Om": 43.6454700573979,
        "T": 10919.0071101926,
    },
    "r66": {
        "p": (1.92583096027374, 20.0131759643555, -1.18835806846619),
        "v": (1.06289541721344, 2.39113068580627, -0.401722460985184),
        "q": (0.0103458184748888, -0.00606592977419496, -0.00119552528485656, 0.999927401542664),
        "w": (0.0279721487313509, 0.0436174087226391, 0.0354616716504097),
        "Om": 42.1925794513896,
        "T": 11658.3997576832,
    },
    "bell407": {
        "p": (1.84260869026184, 37.8078193664551, -1.03142499923706),
        "v": (1.02582490444183, 5.36895036697388, -0.343688428401947),
        "q": (0.00899888481944799, -0.0325407348573208, -0.00176971906330436, 0.999428391456604),
        "w": (0.0266187898814678, 0.0392304882407188, 0.0336993969976902),
        "Om": 42.6479786856522,
        "T": 21636.742409541,
    },
    "h135": {
        "p": (1.53738296031952, 20.4386596679688, -1.26688826084137),
        "v": (0.862777829170227, 2.12717294692993, -0.508281707763672),
        "q": (0.00693210633471608, -0.0157007966190577, -0.00091403181431815, 0.999852299690247),
        "w": (0.0265663675963879, -0.0230505671352148, 0.0316031090915203),
        "Om": 41.1936756147605,
        "T": 26937.2937813427,
    },
    "mi8": {
        "p": (0.690843880176544, 38.1370048522949, -1.76004934310913),
        "v": (0.473614782094955, 4.09751749038696, -0.698504090309143),
        "q": (0.00116969970986247, 0.222077205777168, -0.00394676718860865, 0.975020408630371),
        "w": (0.0172453429549932, -0.0135419825091958, 0.0193908084183931),
        "Om": 19.9567521054169,
        "T": 100496.276425316,
    },
    "mi24": {
        "p": (0.81553703546524, 17.2488059997559, -1.55886602401733),
        "v": (0.5493483543396, 0.524248003959656, -0.664503335952759),
        "q": (0.00223127449862659, 0.149525493383408, -0.00424714712426066, 0.988746225833893),
        "w": (0.0212969612330198, -0.0147288050502539, 0.0245526470243931),
        "Om": 23.6867978406881,
        "T": 100322.22731028,
    },
    "mi35": {
        "p": (0.888391852378845, 17.3994617462158, -1.53630042076111),
        "v": (0.588418185710907, 0.456427991390228, -0.646652817726135),
        "q": (0.00277941767126322, 0.120692059397697, -0.00413012970238924, 0.992677509784698),
        "w": (0.0223497785627842, -0.0153187410905957, 0.0259151328355074),
        "Om": 23.737373039094,
        "T": 102906.902072683,
    },
    "ah64": {
        "p": (1.58354556560516, 20.5447616577148, 0.261444389820099),
        "v": (0.923895955085754, 1.56610810756683, -0.073223777115345),
        "q": (0.00753971422091126, -0.0768936052918434, -0.00325561780482531, 0.997005581855774),
        "w": (0.0254289340227842, 0.0314151793718338, 0.0313876606523991),
        "Om": 29.9003069793913,
        "T": 78224.1516936482,
    },
    "ah1": {
        "p": (1.75454926490784, 29.9825801849365, -0.987957537174225),
        "v": (1.01009523868561, 2.8500988483429, -0.344454526901245),
        "q": (0.00875460915267468, -0.0340182483196259, -0.00316510838456452, 0.999377965927124),
        "w": (0.0281638149172068, 0.0333747193217278, 0.0354834869503975),
        "Om": 32.5590811596351,
        "T": 57023.3093774741,
    },
}


@pytest.mark.parametrize("air", AIRCRAFT_IDS)
def test_quick_start_idle_stability(air: str):
    """Quick-start settles cleanly at 95%/100%/102% target RPM without +5% overspeed spike or crash."""
    s = Sim(air)
    s.quick()
    r_tgt = 0.95 if s.IS_SOVIET else (1.00 if s.IS_TURBINE else 1.02)

    max_r = 0.0
    min_r = 2.0
    for _ in range(int(10.0 * 240)):
        s.step(DT)
        r = s.Om / s.Om0
        if r > max_r:
            max_r = r
        if r < min_r:
            min_r = r

    assert not s.is_crashed, f"{air} crashed on idle pad: {s.crash_msg}"
    assert s.touch is True
    assert max_r < r_tgt + 0.015, f"{air} idle overspeed spike: max_r={max_r:.4f} vs tgt={r_tgt}"
    assert min_r > r_tgt - 0.025, f"{air} idle droop: min_r={min_r:.4f} vs tgt={r_tgt}"
    assert s.Om / s.Om0 == pytest.approx(r_tgt, abs=0.005)
    assert all(math.isfinite(val) for val in (*s.p, *s.v, *s.q, *s.w, s.Om, s.T))


@pytest.mark.parametrize("air", AIRCRAFT_IDS)
def test_collective_liftoff(air: str):
    """All 10 helicopters lift off cleanly (agl >= 0.3) with finite state and no crashes."""
    s = Sim(air)
    s.quick()
    run_sim(s, 1.0)

    def lift(_t: float) -> None:
        s.C.coll = min(0.68, max(0.0, s.C.coll + 0.25 / 240.0))
        s.C.ped = -0.22 * s.DIR

    run_sim(s, 6.0, lift)
    assert not s.is_crashed, f"{air} crashed during liftoff: {s.crash_msg}"
    assert s.agl >= 0.3, f"{air} did not lift off (agl={s.agl:.3f})"
    assert all(math.isfinite(val) for val in (*s.p, *s.v, *s.q, *s.w, s.Om, s.T))
    r_tgt = 0.95 if s.IS_SOVIET else (1.00 if s.IS_TURBINE else 1.02)
    assert r_tgt - 0.06 < s.Om / s.Om0 < r_tgt + 0.04


@pytest.mark.skipif(not HEIGHT_BIN.exists(), reason="native/baked/height.bin not found")
@pytest.mark.parametrize("air", AIRCRAFT_IDS)
def test_numeric_parity_against_godot_snapshots(air: str):
    """Compares 3D maneuver trajectories (idle + liftoff + wind + SAS + cyclic/pedal/collective)
    across all 10 helicopters against golden snapshots captured from Godot v4.4.1 (`sim.gd`).
    """
    hm = TerrainHeightmap(HEIGHT_BIN)
    s = Sim(air, terrain=hm)
    s.quick()
    run_sim(s, 2.0)

    dir_sign = s.DIR

    def lift(_t: float) -> None:
        s.C.coll = min(0.68, max(0.0, s.C.coll + 0.25 / 240.0))
        s.C.ped = -0.22 * dir_sign

    run_sim(s, 6.0, lift)
    s.wind.set(4.2, 0.0, -2.8)
    s.S.sas = True

    def man(t: float) -> None:
        s.C.coll = 0.60
        s.C.cx = 0.22 * math.sin(t * 1.3)
        s.C.cy = 0.26 * math.cos(t * 0.9)
        s.C.ped = -0.20 * dir_sign + 0.08 * math.sin(t)

    run_sim(s, 4.0, man)

    snap = GODOT_SNAPSHOTS[air]
    assert s.p.as_tuple() == pytest.approx(snap["p"], rel=1e-4, abs=1e-4)
    assert s.v.as_tuple() == pytest.approx(snap["v"], rel=1e-4, abs=1e-4)
    assert tuple(s.q) == pytest.approx(snap["q"], abs=1e-4)
    assert s.w.as_tuple() == pytest.approx(snap["w"], abs=1e-4)
    assert s.Om == pytest.approx(snap["Om"], rel=1e-5)
    assert s.T == pytest.approx(snap["T"], rel=1e-5)


@pytest.mark.skipif(not HEIGHT_BIN.exists(), reason="native/baked/height.bin not found")
def test_legacy_r44_mi8_godot_snapshots():
    """Preserves original R44 & post-R1 Mi-8 3D maneuver parity checks."""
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
        (2.08308362960815, 9.84129047393799, -1.50419735908508), rel=1e-4, abs=1e-4
    )
    assert r.v.as_tuple() == pytest.approx(
        (1.17726826667786, -0.496980726718903, -0.539867699146271), rel=1e-4, abs=1e-4
    )
    assert tuple(r.q) == pytest.approx(
        (0.011818777769804, 0.0441128425300121, -0.00229804799892008, 0.998954057693481),
        abs=1e-4,
    )
    assert r.w.as_tuple() == pytest.approx(
        (0.0330113247036934, 0.0540763139724731, 0.0413052253425121), abs=1e-4
    )
    assert r.Om == pytest.approx(43.4012976579185, rel=1e-5)
    assert r.T == pytest.approx(10380.0664550397, rel=1e-5)

    # Mi-8 quick + lift + 3D maneuver with wind & SAS (post-R1 snapshot)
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
        (-1.51034092903137, 22.4250087738037, -0.388163387775421), rel=1e-4, abs=1e-4
    )
    assert m.v.as_tuple() == pytest.approx(
        (-0.86505913734436, 0.861504733562469, -0.067232146859169), rel=1e-4, abs=1e-4
    )
    assert tuple(m.q) == pytest.approx(
        (0.00147658726200461, 0.172016814351082, 0.00881883315742016, 0.985053479671478),
        abs=1e-4,
    )
    assert m.w.as_tuple() == pytest.approx(
        (0.0158539451658726, -0.0150643587112427, -0.0142733016982675), abs=1e-4
    )
    assert m.Om == pytest.approx(20.042975462443, rel=1e-5)
    assert m.T == pytest.approx(97135.3937175865, rel=1e-5)

