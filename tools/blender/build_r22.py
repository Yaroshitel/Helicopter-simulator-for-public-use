"""Builds a crisp, detailed Robinson R22 Beta II (.glb) in Blender 4.2 LTS.

Real-world details:
  - 2048x1024 vintage ivory/crimson/gold livery with tangent-space riveted panel normal map
  - Compact 2-seat cabin with crisp 3D rectangular door/windscreen mullions, door handles & nose lamp bezel
  - Faceted slim mast fairing with pitot mast tube & side cooling louver vents
  - Detailed exposed Lycoming O-360 4-cylinder piston engine (finned cylinders, valve covers, cooling fan scroll,
    exhaust headers, muffler, V-belt sheave & welded chromoly steel-tube tailboom truss)
  - Detailed 2-blade teetering main rotor head (swashplate, scissor links, pitch horns) + port 2-blade tail rotor
  - Detailed skids with wear shoes, saddles & boarding steps
"""

import math
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import heli_lib as H


def build(out_path: str) -> None:
    H.reset_scene()

    liv_np, nrm_np = H.paint_civil_livery(
        w=2048, h=1024,
        base_rgb=(0.94, 0.92, 0.87),
        stripe1_rgb=(0.56, 0.08, 0.10),
        stripe2_rgb=(0.76, 0.58, 0.18),
        belly_rgb=(0.24, 0.14, 0.14),
        return_normal=True,
    )
    mat_paint = H.make_textured_mat("R22_Paint", liv_np, roughness=0.22, metallic=0.06, coat=0.88, coat_rough=0.04, normal_np=nrm_np, normal_strength=0.45)
    mat_solid = H.make_mat("R22_Ivory", color=(0.94, 0.92, 0.87), roughness=0.22, metallic=0.06, coat=0.88)
    mat_stripe = H.make_mat("R22_Crimson", color=(0.56, 0.08, 0.10), roughness=0.24, metallic=0.08, coat=0.84)
    mat_glass = H.make_mat("R22_Glass", color=(0.18, 0.25, 0.30), roughness=0.04, metallic=0.20, alpha=0.34)
    mat_steel = H.make_mat("R22_Steel", color=(0.54, 0.56, 0.60), roughness=0.36, metallic=0.84)
    mat_dark = H.make_mat("R22_Dark", color=(0.13, 0.14, 0.16), roughness=0.52, metallic=0.38)
    mat_eng = H.make_mat("R22_Eng", color=(0.28, 0.30, 0.33), roughness=0.55, metallic=0.74)
    mat_exh = H.make_mat("R22_Exh", color=(0.45, 0.35, 0.28), roughness=0.46, metallic=0.84)

    fus = H.make_empty("Fuselage")

    # 1. Compact teardrop 2-seat cabin capsule
    cab_stations = [
        (-0.22, 0.06, 1.56, 0.88),
        (-0.14, 0.38, 1.68, 0.62),
        (0.05,  0.52, 1.72, 0.50),
        (0.45,  0.56, 1.70, 0.46),
        (0.90,  0.55, 1.62, 0.47),
        (1.30,  0.48, 1.46, 0.52),
        (1.62,  0.34, 1.24, 0.63),
        (1.80,  0.16, 1.04, 0.78),
        (1.86,  0.02, 0.92, 0.88),
    ]

    def r22_glass(y, th, pt):
        s = math.sin(th)
        c = math.cos(th)
        if y > 0.85 and y < 1.82 and s > -0.32 and abs(th - math.pi / 2) > 0.04:
            return True
        if abs(c) > 0.42 and s > -0.05 and s < 0.78 and y > 0.08 and y < 0.78:
            return True
        return False

    H.loft_fuselage(
        "R22_Cabin", cab_stations, n_len=64, n_rad=44,
        nx=2.4, nt=2.1, nb=2.9, cf=0.44,
        mat_body=mat_paint, mat_glass=mat_glass, glass_fn=r22_glass, parent=fus, split_angle=35.0,
    )
    H.add_cabin_interior(y_seat=0.48, z_floor=0.52, half_w=0.46, tandem=False, parent=fus)

    # Crisp 3D rectangular door/windscreen mullions & door handles
    H.add_box_polyline("WindscreenCenterPost", [(0.0, 1.80, 0.96), (0.0, 1.55, 1.32), (0.0, 0.95, 1.62)], 0.012, mat=mat_dark, parent=fus)
    for sd in (-1.0, 1.0):
        H.add_box_polyline(f"DoorPillarF_{sd}", [(sd * 0.50, 0.82, 0.62), (sd * 0.53, 0.82, 1.28), (sd * 0.36, 0.82, 1.60)], 0.013, mat=mat_dark, parent=fus)
        H.add_box_polyline(f"DoorPillarR_{sd}", [(sd * 0.48, 0.05, 0.62), (sd * 0.50, 0.05, 1.30), (sd * 0.32, 0.05, 1.64)], 0.013, mat=mat_dark, parent=fus)
        H.add_box(f"R22_Handle_{sd}", 0.025, 0.11, 0.026, loc=(sd * 0.56, 0.22, 0.88), mat=mat_steel, parent=fus)

    # 2. Faceted R22 mast fairing with pitot tube & side cooling louvers
    cowl_st = [
        (-1.12, [(0.0, 1.50), (0.14, 1.48), (0.21, 1.26), (0.14, 1.08), (0.0, 1.06)]),
        (-0.68, [(0.0, 1.70), (0.18, 1.68), (0.26, 1.38), (0.18, 1.12), (0.0, 1.10)]),
        (-0.22, [(0.0, 1.90), (0.22, 1.88), (0.31, 1.56), (0.22, 1.22), (0.0, 1.20)]),
        (0.08,  [(0.0, 2.00), (0.20, 1.98), (0.30, 1.72), (0.20, 1.52), (0.0, 1.50)]),
        (0.36,  [(0.0, 1.88), (0.14, 1.86), (0.22, 1.72), (0.14, 1.62), (0.0, 1.60)]),
        (0.54,  [(0.0, 1.72), (0.06, 1.70), (0.08, 1.68), (0.06, 1.66), (0.0, 1.66)]),
    ]
    H.loft_faceted("R22_MastFairing", cowl_st, mat=mat_solid, parent=fus, bevel_width=0.012, split_angle=24.0)
    H.add_cylinder("R22_MastCone", 0.085, 0.22, 0.36, 20, loc=(0.0, -0.02, 2.08), mat=mat_solid, parent=fus)
    H.add_cylinder("R22_Pitot", 0.008, 0.011, 0.28, 8, loc=(0.0, 0.38, 1.96), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=fus)
    for sd in (-1.0, 1.0):
        H.add_louver_panel(f"R22_CowlVent_{sd}", 0.16, 0.36, 0.022, 5, loc=(sd * 0.27, -0.46, 1.48), rot=(0, sd * math.pi / 2, 0), mat_frame=mat_solid, mat_dark=mat_dark, parent=fus)

    # 3. Detailed exposed Lycoming O-360 engine + finned cylinders + belt sheave + welded steel-tube truss!
    H.add_box("R22_Crankcase", 0.28, 0.54, 0.22, loc=(0.0, -0.58, 0.88), mat=mat_eng, parent=fus, bevel=0.015)
    H.add_cylinder("R22_BeltSheave", 0.16, 0.16, 0.08, 18, loc=(0.0, -0.88, 0.90), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=fus)
    H.add_cylinder("R22_UpperSheave", 0.14, 0.14, 0.08, 18, loc=(0.0, -0.62, 1.30), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=fus)
    for sd in (-1.0, 1.0):
        for k in range(2):
            yc = -0.44 - k * 0.22 + sd * 0.03
            H.add_cylinder(f"Cyl_{sd}_{k}", 0.072, 0.072, 0.20, 14, loc=(sd * 0.22, yc, 0.88), rot=(0, math.pi / 2, 0), mat=mat_eng, parent=fus)
            H.add_box(f"ValveCov_{sd}_{k}", 0.04, 0.12, 0.11, loc=(sd * 0.33, yc, 0.88), mat=mat_dark, parent=fus, bevel=0.008)
            H.add_tube(f"Exh_{sd}_{k}", [(sd * 0.32, yc, 0.82), (sd * 0.26, yc - 0.14, 0.62), (sd * 0.10, -0.92, 0.56)], 0.018, 8, mat=mat_exh, parent=fus)
    H.add_cylinder("R22_Muffler", 0.075, 0.075, 0.36, 16, loc=(0.0, -0.95, 0.56), rot=(0, math.pi / 2, 0), mat=mat_exh, parent=fus)
    H.add_cylinder("R22_FanScroll", 0.26, 0.26, 0.14, 24, loc=(0.0, -0.22, 0.92), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=fus)
    for sd in (-1.0, 1.0):
        H.add_tube(f"FrameTop_{sd}", [(sd * 0.42, -0.14, 1.48), (sd * 0.18, -1.06, 1.38)], 0.018, 8, mat=mat_steel, parent=fus)
        H.add_tube(f"FrameBot_{sd}", [(sd * 0.42, -0.14, 0.64), (sd * 0.18, -1.06, 1.12)], 0.018, 8, mat=mat_steel, parent=fus)
        H.add_tube(f"FrameDiag_{sd}", [(sd * 0.42, -0.14, 0.64), (sd * 0.18, -1.06, 1.38)], 0.015, 8, mat=mat_steel, parent=fus)

    # 4. Slender tapered riveted aluminum tail cone
    tail_stations = [
        (-4.75, 0.068, 1.48, 1.34),
        (-2.80, 0.140, 1.49, 1.21),
        (-1.02, 0.225, 1.50, 1.06),
    ]
    H.loft_fuselage("R22_TailCone", tail_stations, n_len=36, n_rad=28, nx=2.0, nt=2.0, nb=2.0, cf=0.5, mat_body=mat_paint, parent=fus)

    # 5. Empennage
    H.add_airfoil_fin("R22_UpperFin", (0.0, -4.22, 1.44), 0.34, (0.0, -4.64, 2.08), 0.20, thickness=0.10, axis='X', mat=mat_solid, parent=fus)
    H.add_airfoil_fin("R22_LowerFin", (0.0, -4.26, 1.36), 0.30, (0.0, -4.60, 0.82), 0.18, thickness=0.10, axis='X', mat=mat_solid, parent=fus)
    H.add_airfoil_fin("R22_HStab", (0.06, -4.18, 1.32), 0.28, (0.64, -4.22, 1.32), 0.24, thickness=0.11, axis='Z', mat=mat_solid, parent=fus)
    H.add_airfoil_fin("R22_Endplate", (0.64, -4.18, 1.20), 0.24, (0.64, -4.22, 1.46), 0.22, thickness=0.08, axis='X', mat=mat_stripe, parent=fus)
    H.add_tube("R22_TailGuard", [(0.0, -4.35, 0.84), (0.0, -4.55, 0.72), (0.0, -4.82, 0.80)], 0.014, 8, mat=mat_steel, parent=fus)

    H.add_cylinder("R22_NoseLampBezel", 0.060, 0.064, 0.04, 16, loc=(0.0, 1.84, 0.86), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=fus)
    H.add_cylinder("R22_AntTop", 0.004, 0.007, 0.48, 6, loc=(0.0, -2.55, 1.72), rot=(-0.32, 0, 0), mat=mat_dark, parent=fus)

    # 6. Detailed skids
    H.build_skids(
        half_track=0.94, y_front=1.55, y_rear=-1.15, skid_r=0.036,
        strut_top_z=0.52, y_strut_f=0.92, y_strut_r=-0.42, top_half_w=0.45,
        mat_skid=mat_steel, mat_step=mat_dark,
    )

    # 7. Detailed 2-Blade Main Rotor & Port 2-Blade Tail Rotor
    H.build_main_rotor(
        hub_loc=(0.0, 0.0, 2.66), n_blades=2, radius=3.835, chord=0.183,
        hub_r=0.13, mast_h=0.56, mat_metal=mat_steel, mat_dark=mat_dark,
        blade_color=(0.15, 0.16, 0.17), stripe_color=(0.76, 0.12, 0.10),
    )
    H.build_tail_rotor(
        hub_loc=(-0.21, -4.72, 1.44), n_blades=2, radius=0.535, chord=0.088,
        mat_metal=mat_steel, mat_dark=mat_dark,
        blade_color=(0.16, 0.17, 0.18), stripe_color=(0.78, 0.14, 0.10),
    )

    H.export_glb(out_path)


if __name__ == "__main__":
    repo_root = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
    build(os.path.join(repo_root, "native", "models", "r22.glb"))
