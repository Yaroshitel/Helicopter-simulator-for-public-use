"""Builds a crisp, hard-surface faceted Mil Mi-35M (.glb) in Blender 4.2 LTS.

True-to-life Russian Aerospace Forces (VKS) Mi-35M hallmarks:
  - Faceted armored Hind hull in VKS tactical slate grey (2048x1024 riveted panel seams & normal map)
  - Modernized NPPU-23 twin-barrel 23mm flexible chin cannon + spherical GOES-324 FLIR turret + Vitebsk DIRCM
  - Clipped 5.30 m stub wings with 2 pylons/side: detailed B-8V20 20-tube pods & quad 9M120 Ataka ATGM racks
  - Heavy blocky baffled EVU infrared exhaust suppressors on both engine flanks
  - Fixed (non-retractable) heavy tricycle gear with chrome oleo pistons, mudguards & triangular truss braces
  - Detailed 5-blade composite swept-tip main rotor & 4-blade X-scissor quiet tail rotor
"""

import math
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import heli_lib as H
from build_mi24 import build_hind_core


def build(out_path: str) -> None:
    H.reset_scene()

    # Modern VKS Mi-35M tactical slate-grey ("eggplant grey") with 2048x1024 riveted panels & normal map
    liv_np, nrm_np = H.paint_camo_livery(
        w=2048, h=1024,
        base_rgb=(0.27, 0.30, 0.34),
        patch_rgb=(0.23, 0.26, 0.30),
        belly_rgb=(0.38, 0.42, 0.47),
        seed=35,
        return_normal=True,
    )
    mat_slate = H.make_textured_mat("Mi35_Slate", liv_np, roughness=0.52, metallic=0.12, coat=0.08, normal_np=nrm_np, normal_strength=0.60)
    mat_body = H.make_mat("Mi35_Body", color=(0.27, 0.30, 0.34), roughness=0.52, metallic=0.12)
    mat_acc = H.make_mat("Mi35_Accent", color=(0.34, 0.37, 0.42), roughness=0.48, metallic=0.18)
    mat_glass = H.make_mat("Mi35_Glass", color=(0.12, 0.20, 0.24), roughness=0.03, metallic=0.28, alpha=0.34)
    mat_steel = H.make_mat("Mi35_Steel", color=(0.48, 0.51, 0.55), roughness=0.36, metallic=0.84)
    mat_chrome = H.make_mat("Mi35_Chrome", color=(0.76, 0.78, 0.80), roughness=0.14, metallic=0.95)
    mat_dark = H.make_mat("Mi35_Dark", color=(0.11, 0.12, 0.13), roughness=0.56, metallic=0.40)
    mat_soot = H.make_mat("Mi35_Soot", color=(0.15, 0.15, 0.16), roughness=0.68, metallic=0.48)
    mat_lens = H.make_mat("Mi35_FLIRLens", color=(0.06, 0.15, 0.17), roughness=0.04, metallic=0.90)

    fus = H.make_empty("Fuselage")
    build_hind_core("Mi35", mat_slate, mat_body, mat_acc, mat_glass, mat_steel, mat_dark, mat_soot, mat_lens, fus)

    # Signature large angular baffled EVU IR exhaust suppressors on both flanks
    for sd in (-1.0, 1.0):
        H.add_box(f"Mi35_EVU_{sd}", 0.44, 1.54, 0.50, loc=(sd * 1.08, 0.05, 3.16), mat=mat_soot, parent=fus, bevel=0.025)
        H.add_louver_panel(f"Mi35_EVUBaffle_{sd}", 0.38, 1.15, 0.04, 7, loc=(sd * 1.30, 0.00, 3.16), rot=(0, sd * math.pi / 2, 0), mat_frame=mat_dark, mat_dark=mat_dark, parent=fus)
        H.add_box(f"Mi35_EVUMouth_{sd}", 0.28, 0.42, 0.36, loc=(sd * 1.24, -0.58, 3.14), mat=mat_dark, parent=fus)

    # 4. Signature Mi-35M Nose: NPPU-23 Twin-Barrel 23mm Chin Turret + Tucked-In GOES-324 FLIR Ball + Vitebsk DIRCM!
    H.add_box("Mi35_NPPU23Base", 0.36, 0.52, 0.28, loc=(0.0, 6.38, 1.14), mat=mat_dark, parent=fus, bevel=0.025)
    H.add_box("Mi35_NPPU23Guard", 0.22, 0.34, 0.14, loc=(0.0, 6.72, 1.12), mat=mat_acc, parent=fus)
    for dx in (-0.052, 0.052):
        H.add_cylinder(f"Mi35_GSh23Barrel_{dx}", 0.022, 0.026, 1.06, 10, loc=(dx, 7.05, 1.10), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=fus)
        H.add_cylinder(f"Mi35_GSh23Muzzle_{dx}", 0.034, 0.034, 0.12, 10, loc=(dx, 7.56, 1.10), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=fus)
    # Gyro-stabilized GOES-324 FLIR/TV turret ball tucked realistically underneath the starboard nose cheek!
    H.add_box("Mi35_FLIRMount", 0.30, 0.38, 0.18, loc=(0.36, 5.56, 1.24), mat=mat_dark, parent=fus, bevel=0.015)
    H.add_sphere("Mi35_FLIRBall", 0.22, 22, 14, loc=(0.36, 5.56, 1.04), mat=mat_acc, parent=fus)
    H.add_box("Mi35_FLIRFrame", 0.20, 0.08, 0.15, loc=(0.36, 5.76, 1.04), mat=mat_dark, parent=fus)
    H.add_cylinder("Mi35_FLIRWindow", 0.072, 0.072, 0.07, 16, loc=(0.31, 5.78, 1.04), rot=(math.pi / 2, 0, 0), mat=mat_lens, parent=fus)
    H.add_cylinder("Mi35_FLIRLaser", 0.048, 0.048, 0.07, 14, loc=(0.41, 5.78, 1.04), rot=(math.pi / 2, 0, 0), mat=mat_lens, parent=fus)
    # Left chin sensor tucked cleanly under port cheek & President-S Vitebsk DIRCM laser defense pods
    H.add_box("Mi35_LeftSensor", 0.24, 0.40, 0.20, loc=(-0.36, 5.62, 1.15), mat=mat_dark, parent=fus, bevel=0.03)
    for sd in (-1.0, 1.0):
        H.add_cylinder(f"Mi35_DIRCMMount_{sd}", 0.10, 0.12, 0.18, 12, loc=(sd * 0.58, -1.95, 1.12), mat=mat_dark, parent=fus)
        H.add_sphere(f"Mi35_DIRCM_{sd}", 0.14, 16, 10, loc=(sd * 0.58, -1.95, 0.98), mat=mat_acc, parent=fus)
    H.add_cylinder("Mi35_AirDataBoom", 0.014, 0.022, 1.20, 8, loc=(0.36, 7.00, 1.58), rot=(math.pi / 2 + 0.05, 0, -0.05), mat=mat_steel, parent=fus)

    # 5. Signature Clipped Mi-35M Stub Wings (5.30m span, 2 pylons/side: B-8V20 + Quad 9M120 Ataka!)
    for sd in (-1.0, 1.0):
        H.add_airfoil_fin(
            f"Mi35_ShortWing_{sd}",
            (sd * 0.94, 0.82, 2.38), 1.68,
            (sd * 2.64, 0.42, 2.02), 1.24,
            thickness=0.12, axis='Z', mat=mat_body, parent=fus,
        )
        H.add_box(f"Mi35_WingCap_{sd}", 0.10, 1.24, 0.28, loc=(sd * 2.66, -0.18, 2.00), mat=mat_acc, parent=fus, bevel=0.015)
        H.add_wedge(f"Mi35_PylonIn_{sd}", 0.11, 0.94, 0.36, taper_x=0.8, taper_z=0.85, loc=(sd * 1.58, -0.04, 2.04), mat=mat_dark, parent=fus)
        H.build_b8v20_pod(f"Mi35_B8Pod_{sd}", (sd * 1.58, 0.0, 1.70), mat_acc, mat_dark, mat_steel, parent=fus)
        H.add_wedge(f"Mi35_PylonOut_{sd}", 0.11, 0.90, 0.36, taper_x=0.8, taper_z=0.85, loc=(sd * 2.35, -0.08, 1.88), mat=mat_dark, parent=fus)
        H.build_atgm_pair(f"Mi35_AtakaTop_{sd}", (sd * 2.35, -0.05, 1.64), mat_body, mat_dark, parent=fus)
        H.build_atgm_pair(f"Mi35_AtakaBot_{sd}", (sd * 2.35, -0.05, 1.44), mat_body, mat_dark, parent=fus)

    # 6. Signature Fixed (Non-Retractable) Heavy Tricycle Landing Gear with Chrome Oleos & Truss Braces!
    gear = H.make_empty("LandingGear")
    H.add_oleo_strut("Mi35_NoseOleo", (0.0, 4.45, 1.02), (0.0, 4.45, 0.25), 0.072, mat_acc, mat_chrome, mat_dark, parent=gear)
    H.add_tube("Mi35_NoseBrace", [(0.0, 4.95, 0.96), (0.0, 4.45, 0.44)], 0.042, 10, mat=mat_dark, parent=gear)
    for dx in (-0.16, 0.16):
        H.build_wheel(f"Mi35_NoseWheel_{dx}", 0.25, 0.12, (dx, 4.45, 0.25), parent=gear)
    for sd in (-1.0, 1.0):
        H.add_oleo_strut(f"Mi35_MainOleo_{sd}", (sd * 0.96, -0.45, 1.18), (sd * 1.56, -0.45, 0.39), 0.078, mat_acc, mat_chrome, mat_dark, parent=gear)
        H.add_tube(f"Mi35_MainBraceF_{sd}", [(sd * 0.96, 0.18, 0.96), (sd * 1.54, -0.45, 0.39)], 0.048, 10, mat=mat_dark, parent=gear)
        H.add_tube(f"Mi35_MainBraceR_{sd}", [(sd * 0.96, -1.08, 0.96), (sd * 1.54, -0.45, 0.39)], 0.048, 10, mat=mat_dark, parent=gear)
        H.build_wheel(f"Mi35_MainWheel_{sd}", 0.39, 0.24, (sd * 1.66, -0.45, 0.39), parent=gear)

    # 7. Detailed Composite Swept-Tip 5-Blade Main Rotor & 4-Blade X-Scissor Tail Rotor!
    H.build_main_rotor(
        hub_loc=(0.0, 0.15, 4.15), n_blades=5, radius=8.65, chord=0.56,
        hub_r=0.40, mast_h=0.62, mat_metal=mat_steel, mat_dark=mat_dark,
        blade_color=(0.15, 0.16, 0.18), tip_color=(0.88, 0.88, 0.86), stripe_color=(0.82, 0.14, 0.10),
        sweep_tip=True,
    )
    H.build_tail_rotor(
        hub_loc=(-0.44, -9.95, 4.22), n_blades=4, radius=1.92, chord=0.23,
        x_scissor=True, mat_metal=mat_steel, mat_dark=mat_dark,
        blade_color=(0.15, 0.16, 0.18), stripe_color=(0.85, 0.16, 0.10),
    )

    H.export_glb(out_path)


if __name__ == "__main__":
    repo_root = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
    build(os.path.join(repo_root, "native", "models", "mi35.glb"))
