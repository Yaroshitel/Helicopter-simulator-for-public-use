"""Builds the Boeing AH-64D Apache Longbow (.glb) in Blender 4.2 LTS.

Real-world dimensions & visual hallmarks:
  - Fuselage length: ~15.0 m (nose TADS y=+6.15 to tail fin aft y=-8.85)
  - Overall height:  ~4.95 m to top of Longbow radome (rotor hub z=3.95 m)
  - Main rotor dia:  14.63 m (R = 7.315 m), 4-blade articulated + AN/APG-78 Longbow mast radome, CCW
  - Tail rotor dia:  2.79 m (R = 1.40 m), 4-blade X-scissor quiet tail rotor on left (-X) side
  - Stub wingspan:   5.23 m, 4 pylons (M261 Hydra 70 rocket pods + M299 quad AGM-114 Hellfire racks)
  - Angular flat-pane stepped tandem canopy, boxy EFAB side sponsons, twin high T700 nacelles with
    Black Hole IR suppressors, TADS/PNVS nose turret, M230 30mm chain gun under chin, fixed tailwheel gear.
"""

import math
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import heli_lib as H


def build_hellfire_rack(name, loc, mat_rack, mat_missile, mat_band, parent):
    """M299 4-rail AGM-114 Hellfire launcher with 4 missiles."""
    g = H.make_empty(name, loc=loc, parent=parent)
    H.add_box(name + "_Body", 0.36, 0.95, 0.28, loc=(0, 0, 0), mat=mat_rack, parent=g, bevel=0.02)
    for dx in (-0.21, 0.21):
        for dz in (-0.12, 0.12):
            H.add_cylinder(name + f"_M_{dx}_{dz}", 0.078, 0.078, 1.55, 12, loc=(dx, 0.04, dz), rot=(math.pi / 2, 0, 0), mat=mat_missile, parent=g)
            H.add_sphere(name + f"_Nose_{dx}_{dz}", 0.078, 12, 8, scale=(1, 1.4, 1), loc=(dx, 0.82, dz), mat=mat_missile, parent=g)
            H.add_cylinder(name + f"_Band_{dx}_{dz}", 0.080, 0.080, 0.08, 12, loc=(dx, 0.56, dz), rot=(math.pi / 2, 0, 0), mat=mat_band, parent=g)
    return g


def build_hydra_pod(name, loc, mat_pod, mat_dark, parent):
    """M261 19-tube 70mm Hydra rocket launcher pod."""
    g = H.make_empty(name, loc=loc, parent=parent)
    H.add_cylinder(name + "_Tube", 0.205, 0.205, 1.65, 18, rot=(math.pi / 2, 0, 0), mat=mat_pod, parent=g)
    H.add_cylinder(name + "_FaceF", 0.19, 0.19, 0.04, 16, loc=(0, 0.83, 0), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=g)
    H.add_cylinder(name + "_FaceR", 0.19, 0.19, 0.04, 16, loc=(0, -0.83, 0), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=g)
    return g


def build(out_path: str) -> None:
    H.reset_scene()

    # Authentic US Army CARC Helo Drab Green (readable matte tactical olive)
    liv_np = H.paint_camo_livery(
        w=1024, h=512,
        base_rgb=(0.28, 0.31, 0.24),
        patch_rgb=(0.25, 0.28, 0.21),
        belly_rgb=(0.25, 0.28, 0.22),
        seed=64,
    )
    mat_drab = H.make_textured_mat("AH64_Drab", liv_np, roughness=0.66, metallic=0.06, coat=0.04)
    mat_body = H.make_mat("AH64_Body", color=(0.28, 0.31, 0.24), roughness=0.66, metallic=0.06)
    mat_dark = H.make_mat("AH64_Dark", color=(0.10, 0.11, 0.11), roughness=0.62, metallic=0.35)
    mat_steel = H.make_mat("AH64_Steel", color=(0.44, 0.47, 0.50), roughness=0.40, metallic=0.82)
    mat_glass = H.make_mat("AH64_Glass", color=(0.10, 0.16, 0.18), roughness=0.03, metallic=0.32, alpha=0.40)
    mat_lens = H.make_mat("AH64_Lens", color=(0.06, 0.14, 0.16), roughness=0.04, metallic=0.88)
    mat_band = H.make_mat("AH64_Yellow", color=(0.82, 0.68, 0.12), roughness=0.45, metallic=0.10)

    fus = H.make_empty("Fuselage")

    # 1. Angular slender tandem Apache fuselage (y = +5.45 to -2.20), stepped down cleanly under canopy sills!
    fus_st = [
        (-2.20, 0.44, 2.52, 1.44),
        (-1.20, 0.64, 2.84, 1.15),
        (0.20,  0.68, 2.92, 1.05),
        (1.05,  0.66, 2.86, 1.05),
        (1.45,  0.62, 2.24, 1.06),
        (2.85,  0.58, 2.02, 1.08),
        (4.10,  0.52, 1.80, 1.14),
        (5.05,  0.44, 1.72, 1.24),
        (5.48,  0.34, 1.66, 1.32),
    ]
    H.loft_fuselage("AH64_MainHull", fus_st, n_len=64, n_rad=36, nx=4.8, nt=3.6, nb=4.5, cf=0.42, mat_body=mat_drab, parent=fus)

    # 2. Iconic Chunky Trapezoidal EFAB Avionics Side Sponsons along lower cockpit flanks!
    for sd in (-1.0, 1.0):
        efab_st = [
            (-0.65, 0.16, 1.88, 1.12),
            (0.45,  0.36, 1.92, 1.08),
            (2.85,  0.36, 1.88, 1.10),
            (3.95,  0.28, 1.74, 1.18),
            (4.55,  0.04, 1.56, 1.26),
        ]
        b_efab, _ = H.loft_fuselage(f"AH64_EFAB_{sd}", efab_st, n_len=24, n_rad=20, nx=5.0, nt=4.0, nb=4.0, cf=0.5, mat_body=mat_body, parent=fus)
        b_efab.location.x = sd * 0.72

    # 3. Iconic Angular Flat-Pane Stepped Tandem Canopy (CPG front + Pilot raised aft, crystal-clear greenhouse!)
    canopy_st = [
        (0.95, 0.58, 2.98, 2.20),
        (1.65, 0.60, 3.04, 2.16),
        (2.55, 0.56, 2.94, 2.02),
        (3.20, 0.52, 2.54, 1.92),
        (4.25, 0.48, 2.48, 1.80),
        (4.85, 0.40, 2.14, 1.72),
        (5.12, 0.28, 1.80, 1.66),
    ]
    H.loft_fuselage("AH64_CanopyGlass", canopy_st, n_len=32, n_rad=24, nx=6.0, nt=5.0, nb=4.0, cf=0.25, mat_body=mat_glass, parent=fus)
    # Heavy flat-glass canopy armor framing bars (clear of pilot eye at y=1.85!)
    for yb, hw, zt in ((4.72, 0.42, 2.18), (3.85, 0.50, 2.50), (2.78, 0.55, 2.78), (1.15, 0.58, 3.00)):
        H.add_tube(f"AH64_Bow_{yb:.2f}", [(-hw, yb, zt - 0.62), (-hw * 0.82, yb, zt), (hw * 0.82, yb, zt), (hw, yb, zt - 0.62)], 0.032, 6, mat=mat_body, parent=fus)
    H.add_cabin_interior(y_seat=1.60, z_floor=1.55, half_w=0.42, tandem=True, parent=fus)

    # 4. Signature TADS / PNVS Nose Sensor Turret ("Arrowhead") & M230 30mm Chain Gun under chin!
    # Lower TADS housing + twin optic barrels
    H.add_box("AH64_TADSBase", 0.58, 0.78, 0.42, loc=(0.0, 5.75, 1.50), mat=mat_body, parent=fus, bevel=0.04)
    H.add_cylinder("AH64_TADS_FLIR", 0.14, 0.14, 0.34, 16, loc=(-0.15, 6.08, 1.48), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=fus)
    H.add_cylinder("AH64_TADS_DVO", 0.12, 0.12, 0.34, 16, loc=(0.15, 6.08, 1.48), rot=(math.pi / 2, 0, 0), mat=mat_lens, parent=fus)
    # Upper PNVS turret perched directly above TADS
    H.add_cylinder("AH64_PNVSNeck", 0.13, 0.16, 0.24, 16, loc=(0.0, 5.68, 1.82), mat=mat_dark, parent=fus)
    H.add_box("AH64_PNVSHead", 0.26, 0.36, 0.24, loc=(0.0, 5.76, 1.98), mat=mat_body, parent=fus, bevel=0.03)
    H.add_cylinder("AH64_PNVSLens", 0.085, 0.085, 0.10, 14, loc=(0.0, 5.95, 1.98), rot=(math.pi / 2, 0, 0), mat=mat_lens, parent=fus)

    # M230 30mm Chain Gun under forward belly
    H.add_cylinder("AH64_GunRing", 0.28, 0.30, 0.18, 18, loc=(0.0, 3.65, 1.02), mat=mat_dark, parent=fus)
    H.add_box("AH64_M230Receiver", 0.26, 0.72, 0.24, loc=(0.0, 3.72, 0.80), mat=mat_dark, parent=fus, bevel=0.02)
    H.add_cylinder("AH64_M230Barrel", 0.032, 0.042, 1.48, 12, loc=(0.0, 4.72, 0.78), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=fus)
    H.add_cylinder("AH64_M230Muzzle", 0.045, 0.045, 0.12, 12, loc=(0.0, 5.46, 0.78), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=fus)

    # 5. Twin High-Mounted Widely Spaced GE T700 Engine Nacelles + Black Hole IR Exhaust Suppressors!
    for sd in (-1.0, 1.0):
        nac_st = [
            (-1.95, 0.18, 2.74, 2.30),
            (-1.10, 0.36, 2.86, 2.18),
            (0.65,  0.38, 2.88, 2.18),
            (1.45,  0.32, 2.80, 2.24),
            (1.75,  0.14, 2.68, 2.34),
        ]
        n_obj, _ = H.loft_fuselage(f"AH64_Nacelle_{sd}", nac_st, n_len=28, n_rad=24, nx=4.2, nt=3.2, nb=3.2, cf=0.45, mat_body=mat_drab, parent=fus)
        n_obj.location.x = sd * 0.96
        # Forward circular engine intake & Black Hole IR suppressor aft
        H.add_cylinder(f"AH64_Intake_{sd}", 0.24, 0.26, 0.24, 20, loc=(sd * 0.96, 1.68, 2.52), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=fus)
        H.add_box(f"AH64_IRSupp_{sd}", 0.42, 0.95, 0.46, loc=(sd * 1.12, -1.35, 2.52), mat=mat_dark, parent=fus, bevel=0.04)

    # 6. Stub Wings (wingspan 5.23m -> +/-2.61m) + 4 Pylons + Hydra 70 Rocket Pods & 8 AGM-114 Hellfires!
    for sd in (-1.0, 1.0):
        H.add_airfoil_fin(
            f"AH64_Wing_{sd}",
            (sd * 0.74, 0.85, 1.88), 1.48,
            (sd * 2.58, 0.48, 1.72), 0.95,
            thickness=0.13, axis='Z', mat=mat_body, parent=fus,
        )
        # Wingtip ECM/countermeasure fairing pods
        H.add_box(f"AH64_TipPod_{sd}", 0.16, 1.08, 0.22, loc=(sd * 2.62, 0.02, 1.72), mat=mat_dark, parent=fus, bevel=0.03)
        # Inner pylon: M261 19-tube Hydra 70 rocket pod
        H.add_box(f"AH64_PylonIn_{sd}", 0.09, 0.88, 0.34, loc=(sd * 1.44, 0.02, 1.62), mat=mat_dark, parent=fus)
        build_hydra_pod(f"AH64_Hydra_{sd}", (sd * 1.44, 0.08, 1.32), mat_body, mat_dark, parent=fus)
        # Outer pylon: M299 quad AGM-114 Hellfire missile rack
        H.add_box(f"AH64_PylonOut_{sd}", 0.09, 0.88, 0.34, loc=(sd * 2.22, -0.02, 1.56), mat=mat_dark, parent=fus)
        build_hellfire_rack(f"AH64_Hellfire_{sd}", (sd * 2.22, 0.05, 1.24), mat_dark, mat_dark, mat_band, parent=fus)

    # 7. Tapered Angular Tail Boom sloping gently aft + Swept Vertical Fin + Low Stabilator + Sturdy Tailwheel!
    boom_st = [
        (-8.20, 0.22, 1.56, 0.96),
        (-5.20, 0.36, 2.08, 1.24),
        (-2.05, 0.48, 2.56, 1.42),
    ]
    H.loft_fuselage("AH64_TailBoom", boom_st, n_len=36, n_rad=24, nx=4.2, nt=3.5, nb=3.5, cf=0.45, mat_body=mat_drab, parent=fus)

    # Tall angular swept vertical fin + low-mounted wide horizontal stabilator at base of fin (iconic Apache!)
    H.add_airfoil_fin("AH64_VertFin", (0.0, -7.25, 1.24), 1.38, (0.0, -8.68, 3.48), 0.72, thickness=0.14, axis='X', mat=mat_body, parent=fus)
    H.add_airfoil_fin("AH64_Stabilator_R", (0.20, -7.65, 1.12), 0.74, (1.72, -7.85, 1.12), 0.56, thickness=0.11, axis='Z', mat=mat_body, parent=fus)
    H.add_airfoil_fin("AH64_Stabilator_L", (-0.20, -7.65, 1.12), 0.74, (-1.72, -7.85, 1.12), 0.56, thickness=0.11, axis='Z', mat=mat_body, parent=fus)

    # Wire-strike cutters & UHF blade antennas
    H.add_box("AH64_WSPS_Top", 0.02, 0.28, 0.32, loc=(0.0, 2.55, 3.06), rot=(0.45, 0, 0), mat=mat_dark, parent=fus)
    H.add_cylinder("AH64_AntTail", 0.008, 0.012, 0.75, 6, loc=(0.0, -4.60, 2.48), rot=(-0.25, 0, 0), mat=mat_dark, parent=fus)

    # 8. Fixed Tailwheel Conventional Landing Gear (trailing-arm main wheels forward + short sturdy tailwheel under fin!)
    gear = H.make_empty("LandingGear")
    for sd in (-1.0, 1.0):
        # Trailing-link main shock struts & wide rugged tires
        H.add_tube(f"AH64_MainArm_{sd}", [(sd * 0.88, 2.25, 1.24), (sd * 1.18, 1.65, 0.42)], 0.085, 12, mat=mat_body, parent=gear)
        H.add_tube(f"AH64_MainOleo_{sd}", [(sd * 0.82, 1.85, 1.38), (sd * 1.12, 1.72, 0.56)], 0.055, 10, mat=mat_steel, parent=gear)
        H.build_wheel(f"AH64_MainWheel_{sd}", 0.42, 0.26, (sd * 1.26, 1.65, 0.42), parent=gear)
    # Short angled tailwheel trailing fork directly under tailboom base
    H.add_tube("AH64_TailStrut", [(0.0, -7.95, 1.02), (0.0, -8.32, 0.24)], 0.068, 10, mat=mat_body, parent=gear)
    H.add_tube("AH64_TailOleo", [(0.0, -8.12, 1.02), (0.0, -8.30, 0.32)], 0.042, 10, mat=mat_steel, parent=gear)
    H.build_wheel("AH64_TailWheel", 0.22, 0.14, (0.0, -8.34, 0.22), parent=gear)

    # 9. 4-Blade Main Rotor (R=7.315m) + Signature Longbow Radome + Sleek 4-Blade X-Scissor Tail Rotor (R=1.40m)!
    H.build_main_rotor(
        hub_loc=(0.0, 0.0, 3.72), n_blades=4, radius=7.315, chord=0.53,
        hub_r=0.35, mast_h=0.68, mat_metal=mat_steel, mat_dark=mat_dark,
        blade_color=(0.16, 0.18, 0.16), tip_color=(0.86, 0.84, 0.22), stripe_color=(0.76, 0.16, 0.12),
        sweep_tip=True, longbow_radar=True,
    )
    H.build_tail_rotor(
        hub_loc=(-0.34, -8.46, 3.18), n_blades=4, radius=1.40, chord=0.18,
        x_scissor=True, mat_metal=mat_steel,
        blade_color=(0.16, 0.18, 0.16), stripe_color=(0.82, 0.72, 0.16),
    )

    H.export_glb(out_path)


if __name__ == "__main__":
    repo_root = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
    build(os.path.join(repo_root, "native", "models", "ah64.glb"))
