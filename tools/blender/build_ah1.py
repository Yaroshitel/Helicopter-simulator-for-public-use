"""Builds the Bell AH-1W SuperCobra (.glb) in Blender 4.2 LTS.

Real-world dimensions & visual hallmarks:
  - Fuselage length: ~13.90 m (nose y=+5.45 to tail fin aft y=-8.45)
  - Overall height:  ~4.19 m (rotor hub z=3.78 m)
  - Razor-slim tandem fuselage (~0.99 m wide -> half-width 0.49 m!)
  - Flat-pane armored stepped tandem canopy, NTS nose FLIR box, M197 3-barrel 20mm Gatling chin turret
  - Twin GE T700-GE-401 intakes & dual aft exhaust shrouds
  - Stub wings (wingspan 3.28 m) with Hydra 70 rocket pods & quad TOW/Hellfire missile racks
  - 2-blade wide-chord main rotor (14.63 m dia, R = 7.315 m, CCW)
  - 2-blade wide-chord tail rotor (2.97 m dia, R = 1.48 m) on starboard (+X) side
  - Fixed tubular skid landing gear + USMC two-tone tactical ghost grey livery
"""

import math
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import heli_lib as H
from build_ah64 import build_hellfire_rack, build_hydra_pod


def build(out_path: str) -> None:
    H.reset_scene()

    # Authentic USMC Two-Tone Tactical Ghost Grey finish
    liv_np = H.paint_camo_livery(
        w=1024, h=512,
        base_rgb=(0.45, 0.48, 0.52),
        patch_rgb=(0.40, 0.43, 0.47),
        belly_rgb=(0.56, 0.59, 0.63),
        seed=1,
    )
    mat_grey = H.make_textured_mat("AH1_Grey", liv_np, roughness=0.56, metallic=0.10, coat=0.06)
    mat_top = H.make_mat("AH1_TopGrey", color=(0.43, 0.46, 0.50), roughness=0.58, metallic=0.10)
    mat_dark = H.make_mat("AH1_Dark", color=(0.11, 0.12, 0.13), roughness=0.58, metallic=0.38)
    mat_steel = H.make_mat("AH1_Steel", color=(0.48, 0.51, 0.55), roughness=0.38, metallic=0.82)
    mat_glass = H.make_mat("AH1_Glass", color=(0.10, 0.16, 0.20), roughness=0.03, metallic=0.30, alpha=0.38)
    mat_lens = H.make_mat("AH1_Lens", color=(0.06, 0.13, 0.16), roughness=0.04, metallic=0.86)
    mat_exh = H.make_mat("AH1_Exhaust", color=(0.30, 0.28, 0.26), roughness=0.45, metallic=0.84)
    mat_band = H.make_mat("AH1_Yellow", color=(0.84, 0.70, 0.14), roughness=0.45, metallic=0.10)

    fus = H.make_empty("Fuselage")

    # 1. Iconic razor-narrow AH-1W tandem fuselage (half-width only 0.49m! y = +5.25 to -2.40), stepped down under canopy!
    fus_st = [
        (-2.40, 0.34, 2.38, 1.38),
        (-1.40, 0.46, 2.66, 0.96),
        (0.00,  0.50, 2.76, 0.88),
        (0.85,  0.49, 2.68, 0.88),
        (1.25,  0.48, 2.04, 0.88),
        (2.45,  0.46, 1.88, 0.90),
        (3.75,  0.43, 1.72, 0.96),
        (4.75,  0.36, 1.62, 1.06),
        (5.22,  0.22, 1.52, 1.18),
        (5.32,  0.04, 1.44, 1.32),
    ]
    H.loft_fuselage("AH1_MainHull", fus_st, n_len=72, n_rad=36, nx=4.4, nt=3.4, nb=4.0, cf=0.42, mat_body=mat_grey, parent=fus)

    # 2. Iconic Flat-Pane Stepped Tandem Cobra Canopy (sleek, sharp, clear greenhouse!)
    canopy_st = [
        (0.75, 0.46, 2.78, 2.02),
        (1.45, 0.48, 2.82, 1.98),
        (2.25, 0.46, 2.72, 1.88),
        (2.90, 0.43, 2.36, 1.80),
        (3.85, 0.40, 2.28, 1.70),
        (4.45, 0.34, 1.98, 1.60),
        (4.75, 0.20, 1.66, 1.54),
    ]
    H.loft_fuselage("AH1_CanopyGlass", canopy_st, n_len=32, n_rad=24, nx=5.8, nt=4.8, nb=3.8, cf=0.25, mat_body=mat_glass, parent=fus)
    for yb, hw, zt in ((4.35, 0.35, 2.04), (3.45, 0.41, 2.30), (2.55, 0.45, 2.58), (0.95, 0.47, 2.80)):
        H.add_tube(f"AH1_Bow_{yb:.2f}", [(-hw, yb, zt - 0.56), (-hw * 0.80, yb, zt), (hw * 0.80, yb, zt), (hw, yb, zt - 0.56)], 0.026, 6, mat=mat_dark, parent=fus)
    H.add_cabin_interior(y_seat=1.40, z_floor=1.36, half_w=0.38, tandem=True, parent=fus)

    # 3. Signature NTS Nose FLIR Turret & A/A49E-7 M197 3-Barrel 20mm Gatling Chin Turret!
    H.add_box("AH1_NTSBox", 0.40, 0.58, 0.34, loc=(0.0, 5.28, 1.38), mat=mat_top, parent=fus, bevel=0.04)
    H.add_cylinder("AH1_NTSLens1", 0.095, 0.095, 0.14, 16, loc=(-0.10, 5.56, 1.38), rot=(math.pi / 2, 0, 0), mat=mat_lens, parent=fus)
    H.add_cylinder("AH1_NTSLens2", 0.085, 0.085, 0.14, 16, loc=(0.10, 5.56, 1.38), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=fus)
    # Chin turret & 3-barrel 20mm M197 Gatling cannon
    H.add_sphere("AH1_ChinTurret", 0.26, 18, 12, scale=(1.0, 1.2, 0.85), loc=(0.0, 4.78, 0.94), mat=mat_dark, parent=fus)
    for k in range(3):
        a = k * (2.0 * math.pi / 3.0)
        H.add_cylinder(f"AH1_M197Barrel_{k}", 0.020, 0.022, 1.48, 8, loc=(math.cos(a) * 0.040, 5.65, 0.90 + math.sin(a) * 0.040), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=fus)
    H.add_cylinder("AH1_M197Clamp", 0.062, 0.062, 0.08, 12, loc=(0.0, 6.22, 0.90), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=fus)

    # 4. Twin GE T700-GE-401 Upper Engine Cowling, Side Intakes & Dual Aft Exhaust Shrouds
    eng_st = [
        (-2.35, 0.24, 2.62, 2.26),
        (-1.55, 0.56, 2.94, 2.22),
        (-0.35, 0.62, 3.06, 2.26),
        (0.55,  0.54, 2.96, 2.34),
        (1.05,  0.22, 2.74, 2.48),
    ]
    H.loft_fuselage("AH1_EngineDeck", eng_st, n_len=36, n_rad=30, nx=3.2, nt=2.6, nb=3.0, cf=0.38, mat_body=mat_top, parent=fus)
    for sd in (-1.0, 1.0):
        # Twin side engine intakes & iconic dual angled exhaust shrouds
        H.add_cylinder(f"AH1_Intake_{sd}", 0.20, 0.22, 0.36, 18, loc=(sd * 0.44, 0.22, 2.66), rot=(math.pi / 2, 0, sd * 0.12), mat=mat_dark, parent=fus)
        H.add_cylinder(f"AH1_Exhaust_{sd}", 0.19, 0.21, 0.72, 18, loc=(sd * 0.42, -1.98, 2.68), rot=(math.pi / 2 - 0.16, 0, -sd * 0.12), mat=mat_exh, parent=fus)

    # 5. Swept Stub Wings (wingspan 3.28m -> +/-1.64m) + 4 Pylons + Hydra 70 Pods & Quad TOW/Hellfire Racks!
    for sd in (-1.0, 1.0):
        H.add_airfoil_fin(
            f"AH1_Wing_{sd}",
            (sd * 0.48, 0.65, 1.72), 1.42,
            (sd * 1.64, 0.28, 1.62), 0.92,
            thickness=0.11, axis='Z', mat=mat_top, parent=fus,
        )
        # Inner pylon: Hydra 70 rocket pod
        H.add_box(f"AH1_PylonIn_{sd}", 0.08, 0.80, 0.30, loc=(sd * 0.96, -0.02, 1.48), mat=mat_dark, parent=fus)
        build_hydra_pod(f"AH1_Hydra_{sd}", (sd * 0.96, 0.04, 1.20), mat_top, mat_dark, parent=fus)
        # Outer pylon: Quad Hellfire/TOW launcher rack
        H.add_box(f"AH1_PylonOut_{sd}", 0.08, 0.80, 0.30, loc=(sd * 1.54, -0.08, 1.44), mat=mat_dark, parent=fus)
        build_hellfire_rack(f"AH1_Missiles_{sd}", (sd * 1.54, -0.02, 1.16), mat_dark, mat_dark, mat_band, parent=fus)

    # 6. Long Slender Tapered Tailboom + Mid-Boom Swept Stabilizers + Tall Swept Cobra Fin
    boom_st = [
        (-8.00, 0.15, 2.28, 1.92),
        (-5.10, 0.26, 2.36, 1.68),
        (-2.25, 0.38, 2.48, 1.38),
    ]
    H.loft_fuselage("AH1_TailBoom", boom_st, n_len=40, n_rad=28, nx=2.4, nt=2.2, nb=2.4, cf=0.5, mat_body=mat_grey, parent=fus)

    # Mid-boom swept horizontal elevators & tall swept vertical fin
    H.add_airfoil_fin("AH1_HStab_R", (0.22, -5.65, 2.04), 0.68, (1.28, -5.95, 2.04), 0.44, thickness=0.10, axis='Z', mat=mat_top, parent=fus)
    H.add_airfoil_fin("AH1_HStab_L", (-0.22, -5.65, 2.04), 0.68, (-1.28, -5.95, 2.04), 0.44, thickness=0.10, axis='Z', mat=mat_top, parent=fus)
    H.add_airfoil_fin("AH1_VertFin", (0.0, -7.25, 2.08), 1.18, (0.0, -8.38, 3.85), 0.64, thickness=0.13, axis='X', mat=mat_top, parent=fus)
    H.add_tube("AH1_TailSkid", [(0.0, -7.45, 1.90), (0.0, -7.85, 1.28), (0.0, -8.25, 1.38)], 0.028, 8, mat=mat_steel, parent=fus)

    # Wire-strike cutters & VHF whip
    H.add_box("AH1_WSPS_Top", 0.018, 0.24, 0.28, loc=(0.0, 2.25, 2.86), rot=(0.45, 0, 0), mat=mat_dark, parent=fus)
    H.add_box("AH1_WSPS_Bot", 0.018, 0.22, 0.24, loc=(0.0, 3.45, 0.82), rot=(-0.45, 0, 0), mat=mat_dark, parent=fus)
    H.add_cylinder("AH1_Ant", 0.006, 0.010, 0.72, 6, loc=(0.0, -4.15, 2.70), rot=(-0.30, 0, 0), mat=mat_dark, parent=fus)

    # 7. Fixed Tubular Skid Landing Gear (wide sturdy Cobra skids, track 2.24m -> half_track 1.12m)
    H.build_skids(
        half_track=1.12, y_front=2.55, y_rear=-1.85, skid_r=0.056,
        strut_top_z=0.92, y_strut_f=1.55, y_strut_r=-0.75, top_half_w=0.44,
        mat_skid=mat_dark, mat_step=mat_steel,
    )

    # 8. Signature Wide-Chord 2-Blade Teetering Main Rotor (R=7.315m) & Starboard (+X) 2-Blade Tail Rotor (R=1.48m)!
    H.build_main_rotor(
        hub_loc=(0.0, 0.0, 3.78), n_blades=2, radius=7.315, chord=0.82,
        hub_r=0.28, mast_h=0.78, mat_metal=mat_steel, mat_dark=mat_dark,
        blade_color=(0.13, 0.14, 0.15), tip_color=(0.90, 0.90, 0.88), stripe_color=(0.82, 0.16, 0.12),
    )
    H.build_tail_rotor(
        hub_loc=(0.34, -8.25, 3.62), n_blades=2, radius=1.48, chord=0.29,
        mat_metal=mat_steel, blade_color=(0.13, 0.14, 0.15), stripe_color=(0.82, 0.16, 0.12),
    )

    H.export_glb(out_path)


if __name__ == "__main__":
    repo_root = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
    build(os.path.join(repo_root, "native", "models", "ah1.glb"))
