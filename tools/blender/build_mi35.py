"""Builds the Mil Mi-35M (.glb) in Blender 4.2 LTS.

Real-world visual hallmarks distinguishing Mi-35M from classic Mi-24:
  - Modern dark charcoal-grey / slate tactical VKS finish
  - Clipped/shortened stub wings (wingspan ~5.30 m, 2 pylons per side = 4 stations total)
  - Fixed (non-retractable) rugged tricycle landing gear with heavy exposed struts
  - X-shaped 4-blade quiet scissor tail rotor (derived from Mi-28)
  - Twin-barrel GSh-23L 23mm flexible NPPU-23 chin turret + large spherical GOES-324 FLIR turret under starboard chin
  - Composite 5-blade swept-tip main rotor & blocky EVU infrared exhaust suppressors
"""

import math
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import heli_lib as H
from build_mi24 import build_rocket_pod, build_atgm_pair


def build(out_path: str) -> None:
    H.reset_scene()

    # Modern VKS Mi-35M tactical slate-grey ("eggplant grey") finish, readable in daylight & shadow
    liv_np = H.paint_camo_livery(
        w=1024, h=512,
        base_rgb=(0.27, 0.30, 0.34),
        patch_rgb=(0.23, 0.26, 0.30),
        belly_rgb=(0.38, 0.42, 0.47),
        seed=35,
    )
    mat_slate = H.make_textured_mat("Mi35_Slate", liv_np, roughness=0.52, metallic=0.12, coat=0.10)
    mat_body = H.make_mat("Mi35_Body", color=(0.27, 0.30, 0.34), roughness=0.52, metallic=0.12)
    mat_acc = H.make_mat("Mi35_Accent", color=(0.34, 0.37, 0.42), roughness=0.48, metallic=0.18)
    mat_glass = H.make_mat("Mi35_Glass", color=(0.12, 0.20, 0.24), roughness=0.03, metallic=0.28, alpha=0.38)
    mat_steel = H.make_mat("Mi35_Steel", color=(0.46, 0.49, 0.53), roughness=0.38, metallic=0.82)
    mat_dark = H.make_mat("Mi35_Dark", color=(0.10, 0.11, 0.12), roughness=0.58, metallic=0.38)
    mat_soot = H.make_mat("Mi35_Soot", color=(0.14, 0.14, 0.15), roughness=0.70, metallic=0.48)
    mat_lens = H.make_mat("Mi35_FLIRLens", color=(0.06, 0.14, 0.16), roughness=0.04, metallic=0.85)

    fus = H.make_empty("Fuselage")

    # 1. Modernized Hind armored hull (y = +7.10 to -2.60)
    fus_stations = [
        (-2.60, 0.52, 2.75, 1.65),
        (-2.00, 0.84, 2.86, 1.12),
        (-1.00, 0.96, 2.94, 0.88),
        (0.50,  0.98, 2.96, 0.86),
        (2.00,  0.95, 2.90, 0.86),
        (2.90,  0.84, 2.52, 0.90),
        (3.85,  0.74, 2.44, 0.94),
        (4.85,  0.66, 2.18, 1.00),
        (5.85,  0.56, 1.98, 1.08),
        (6.65,  0.42, 1.72, 1.18),
        (7.05,  0.18, 1.48, 1.28),
        (7.16,  0.03, 1.38, 1.34),
    ]
    H.loft_fuselage("Mi35_MainHull", fus_stations, n_len=84, n_rad=44, nx=3.2, nt=2.6, nb=3.8, cf=0.42, mat_body=mat_slate, parent=fus)

    # 2. Stepped Double-Bubble Tandem Canopies
    gunner_st = [
        (4.50, 0.58, 2.66, 2.12),
        (5.10, 0.62, 2.70, 2.02),
        (5.80, 0.56, 2.52, 1.90),
        (6.35, 0.40, 2.16, 1.70),
        (6.60, 0.14, 1.78, 1.64),
    ]
    H.loft_fuselage("Mi35_GunnerCanopyGlass", gunner_st, n_len=28, n_rad=28, nx=2.2, nt=2.0, nb=2.5, cf=0.30, mat_body=mat_glass, parent=fus)
    pilot_st = [
        (2.40, 0.66, 3.22, 2.48),
        (3.05, 0.68, 3.28, 2.44),
        (3.85, 0.64, 3.20, 2.38),
        (4.42, 0.54, 2.90, 2.30),
        (4.68, 0.20, 2.58, 2.32),
    ]
    H.loft_fuselage("Mi35_PilotCanopyGlass", pilot_st, n_len=28, n_rad=28, nx=2.2, nt=2.0, nb=2.5, cf=0.30, mat_body=mat_glass, parent=fus)

    for y_bow, hw, zt in ((6.25, 0.42, 2.22), (5.45, 0.60, 2.68), (4.55, 0.60, 2.68), (4.30, 0.58, 2.96), (2.70, 0.68, 3.26)):
        pts = [(math.cos(a) * hw, y_bow, zt - 0.56 + math.sin(a) * 0.56) for a in [i * math.pi / 12.0 for i in range(13)]]
        H.add_tube(f"CanopyBow_{y_bow:.2f}", pts, 0.026, 8, mat=mat_body, parent=fus)

    H.add_cabin_interior(y_seat=3.30, z_floor=1.80, half_w=0.45, tandem=True, parent=fus)

    # 3. Twin VK-2500 Engine Cowling + FOD Intakes + Heavy Blocky EVU Exhaust Suppressors
    eng_st = [
        (-2.55, 0.24, 3.10, 2.75),
        (-1.60, 0.78, 3.55, 2.86),
        (-0.20, 0.90, 3.74, 2.88),
        (1.30,  0.88, 3.70, 2.88),
        (2.35,  0.74, 3.48, 2.84),
        (2.70,  0.12, 3.15, 2.90),
    ]
    H.loft_fuselage("Mi35_EngineDeck", eng_st, n_len=44, n_rad=36, nx=3.0, nt=2.5, nb=3.5, cf=0.35, mat_body=mat_slate, parent=fus)

    for sd in (-1.0, 1.0):
        H.add_cylinder(f"Mi35_IntakeRing_{sd}", 0.34, 0.36, 0.28, 24, loc=(sd * 0.44, 2.55, 3.24), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=fus)
        H.add_sphere(f"Mi35_FODDome_{sd}", 0.32, 20, 10, scale=(1.0, 0.65, 1.0), loc=(sd * 0.44, 2.72, 3.24), mat=mat_acc, parent=fus)
        # Signature large angular EVU IR exhaust suppressor boxes
        H.add_box(f"Mi35_EVU_{sd}", 0.42, 1.48, 0.48, loc=(sd * 1.08, 0.05, 3.16), mat=mat_soot, parent=fus, bevel=0.05)
        H.add_box(f"Mi35_EVUMouth_{sd}", 0.26, 0.42, 0.34, loc=(sd * 1.24, -0.52, 3.14), mat=mat_dark, parent=fus)
        for yp in (-0.95, 0.05, 1.05):
            H.add_cylinder(f"Mi35_Port_{sd}_{yp:.1f}", 0.19, 0.19, 0.06, 16, loc=(sd * 0.97, yp, 1.95), rot=(0, math.pi / 2, 0), mat=mat_dark, parent=fus)
    H.add_box("Mi35_OilCooler", 0.58, 0.88, 0.44, loc=(0.0, -1.25, 3.68), mat=mat_body, parent=fus, bevel=0.04)

    # 4. Signature Mi-35M Nose: NPPU-23 Twin-Barrel 23mm Chin Turret + Large Spherical GOES-324 FLIR Ball!
    H.add_box("Mi35_NPPU23Base", 0.36, 0.56, 0.28, loc=(0.0, 6.62, 1.12), mat=mat_dark, parent=fus, bevel=0.04)
    for dx in (-0.055, 0.055):
        H.add_cylinder(f"Mi35_GSh23Barrel_{dx}", 0.024, 0.028, 1.42, 10, loc=(dx, 7.45, 1.08), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=fus)
    # Large gyro-stabilized GOES-324 FLIR/TV turret ball under starboard nose
    H.add_cylinder("Mi35_FLIRNeck", 0.15, 0.17, 0.22, 16, loc=(0.40, 6.18, 1.22), mat=mat_dark, parent=fus)
    H.add_sphere("Mi35_FLIRBall", 0.26, 22, 14, loc=(0.40, 6.18, 1.02), mat=mat_acc, parent=fus)
    H.add_cylinder("Mi35_FLIRWindow", 0.11, 0.11, 0.08, 16, loc=(0.40, 6.42, 1.02), rot=(math.pi / 2, 0, 0), mat=mat_lens, parent=fus)
    # Left chin sensor & President-S Vitebsk DIRCM laser defense turrets under rear belly
    H.add_sphere("Mi35_LeftSensor", 0.16, 16, 10, loc=(-0.38, 6.22, 1.15), mat=mat_dark, parent=fus)
    for sd in (-1.0, 1.0):
        H.add_sphere(f"Mi35_DIRCM_{sd}", 0.14, 14, 10, loc=(sd * 0.58, -1.95, 1.02), mat=mat_acc, parent=fus)
    H.add_cylinder("Mi35_AirDataBoom", 0.014, 0.022, 1.35, 8, loc=(0.38, 7.20, 1.62), rot=(math.pi / 2 + 0.05, 0, -0.05), mat=mat_steel, parent=fus)

    # 5. Signature Clipped/Shortened Mi-35M Stub Wings (wingspan 5.30m -> +/-2.65m, 2 pylons per side!)
    for sd in (-1.0, 1.0):
        H.add_airfoil_fin(
            f"Mi35_ShortWing_{sd}",
            (sd * 0.92, 0.80, 2.38), 1.65,
            (sd * 2.62, 0.42, 2.02), 1.22,
            thickness=0.12, axis='Z', mat=mat_body, parent=fus,
        )
        H.add_box(f"Mi35_WingCap_{sd}", 0.08, 1.20, 0.26, loc=(sd * 2.64, -0.18, 2.00), mat=mat_acc, parent=fus)
        # Station 1 (inner): B-8V20 80mm rocket pod
        H.add_box(f"Mi35_PylonIn_{sd}", 0.10, 0.92, 0.34, loc=(sd * 1.58, -0.04, 2.04), mat=mat_dark, parent=fus)
        build_rocket_pod(f"Mi35_B8Pod_{sd}", (sd * 1.58, 0.0, 1.70), mat_acc, mat_dark, parent=fus)
        # Station 2 (outer): Quad 9M120 Ataka ATGM rack (2 stacked pairs!)
        H.add_box(f"Mi35_PylonOut_{sd}", 0.10, 0.88, 0.34, loc=(sd * 2.35, -0.08, 1.88), mat=mat_dark, parent=fus)
        build_atgm_pair(f"Mi35_AtakaTop_{sd}", (sd * 2.35, -0.05, 1.64), mat_body, mat_dark, parent=fus)
        build_atgm_pair(f"Mi35_AtakaBot_{sd}", (sd * 2.35, -0.05, 1.44), mat_body, mat_dark, parent=fus)

    # 6. Tapered Tail Boom + Tall Swept Fin + Horizontal Stabilizer + Tail Skid
    boom_st = [
        (-9.65, 0.24, 2.68, 2.18),
        (-6.00, 0.40, 2.74, 1.96),
        (-2.45, 0.56, 2.82, 1.62),
    ]
    H.loft_fuselage("Mi35_TailBoom", boom_st, n_len=44, n_rad=32, nx=2.2, nt=2.1, nb=2.2, cf=0.5, mat_body=mat_slate, parent=fus)

    H.add_airfoil_fin("Mi35_VertFin", (0.0, -8.85, 2.42), 1.35, (0.0, -10.15, 4.48), 0.72, thickness=0.14, axis='X', mat=mat_body, parent=fus)
    H.add_airfoil_fin("Mi35_HStab_R", (0.28, -7.85, 2.38), 0.85, (1.68, -8.10, 2.38), 0.55, thickness=0.11, axis='Z', mat=mat_acc, parent=fus)
    H.add_airfoil_fin("Mi35_HStab_L", (-0.28, -7.85, 2.38), 0.85, (-1.68, -8.10, 2.38), 0.55, thickness=0.11, axis='Z', mat=mat_acc, parent=fus)
    H.add_tube("Mi35_TailSkid", [(0.0, -8.90, 2.18), (0.0, -9.35, 1.38), (0.0, -9.85, 1.48)], 0.042, 8, mat=mat_steel, parent=fus)

    # 7. Signature Fixed (Non-Retractable) Heavy Tricycle Landing Gear!
    gear = H.make_empty("LandingGear")
    H.add_cylinder("Mi35_NoseStrut", 0.075, 0.068, 0.80, 14, loc=(0.0, 4.45, 0.62), mat=mat_steel, parent=gear)
    H.add_tube("Mi35_NoseBrace", [(0.0, 4.92, 0.96), (0.0, 4.45, 0.42)], 0.042, 10, mat=mat_dark, parent=gear)
    for dx in (-0.16, 0.16):
        H.build_wheel(f"Mi35_NoseWheel_{dx}", 0.25, 0.12, (dx, 4.45, 0.25), parent=gear)
    for sd in (-1.0, 1.0):
        # Heavy fixed trailing-arm main gear struts (visibly beefier & fixed vs Mi-24!)
        H.add_tube(f"Mi35_MainStrut_{sd}", [(sd * 0.96, -0.45, 1.18), (sd * 1.56, -0.45, 0.39)], 0.082, 12, mat=mat_steel, parent=gear)
        H.add_tube(f"Mi35_MainBraceF_{sd}", [(sd * 0.96, 0.15, 0.96), (sd * 1.54, -0.45, 0.39)], 0.048, 10, mat=mat_dark, parent=gear)
        H.add_tube(f"Mi35_MainBraceR_{sd}", [(sd * 0.96, -1.05, 0.96), (sd * 1.54, -0.45, 0.39)], 0.048, 10, mat=mat_dark, parent=gear)
        H.build_wheel(f"Mi35_MainWheel_{sd}", 0.39, 0.24, (sd * 1.66, -0.45, 0.39), parent=gear)

    # 8. Composite Swept-Tip 5-Blade Main Rotor (R=8.65m) & Signature X-Shaped 4-Blade Scissor Tail Rotor!
    H.build_main_rotor(
        hub_loc=(0.0, 0.15, 4.15), n_blades=5, radius=8.65, chord=0.56,
        hub_r=0.40, mast_h=0.62, mat_metal=mat_steel, mat_dark=mat_dark,
        blade_color=(0.14, 0.15, 0.17), tip_color=(0.88, 0.88, 0.86), stripe_color=(0.82, 0.14, 0.10),
        sweep_tip=True,
    )
    H.build_tail_rotor(
        hub_loc=(-0.44, -9.95, 4.22), n_blades=4, radius=1.92, chord=0.25,
        x_scissor=True, mat_metal=mat_steel,
        blade_color=(0.15, 0.16, 0.18), stripe_color=(0.85, 0.16, 0.10),
    )

    H.export_glb(out_path)


if __name__ == "__main__":
    repo_root = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
    build(os.path.join(repo_root, "native", "models", "mi35.glb"))
