"""Builds a crisp, hard-surface detailed Bell 407GXi (.glb) in Blender 4.2 LTS.

Visual hallmarks:
  - 2048x1024 executive pearl-white/charcoal/gold livery with tangent-space riveted panel normal map
  - Sleek Bell 407 fuselage with sharp structural window mullions, door handles, wipers & nose pitot/lamps
  - Faceted angular Rolls-Royce 250-C47E upper turbine cowling with recessed intake grille, side louvers & exhaust stack
  - Tapered tailboom with driveshaft spine fairing, mid-boom stabilizer with vertical endplates & tall swept fin
  - Detailed high skids with wear shoes, steps & fuselage cuffs + top/bottom wire cutters
  - Detailed 4-blade composite main rotor with iconic Bell 407 gold hub beanie & port 2-blade tail rotor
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
        base_rgb=(0.92, 0.93, 0.94),
        stripe1_rgb=(0.14, 0.17, 0.21),
        stripe2_rgb=(0.74, 0.56, 0.20),
        belly_rgb=(0.14, 0.16, 0.20),
        return_normal=True,
    )
    mat_paint = H.make_textured_mat("B407_Paint", liv_np, roughness=0.20, metallic=0.18, coat=0.92, coat_rough=0.04, normal_np=nrm_np, normal_strength=0.45)
    mat_white = H.make_mat("B407_White", color=(0.92, 0.93, 0.94), roughness=0.20, metallic=0.15, coat=0.92)
    mat_char = H.make_mat("B407_Charcoal", color=(0.15, 0.18, 0.22), roughness=0.24, metallic=0.28, coat=0.86)
    mat_gold = H.make_mat("B407_Gold", color=(0.74, 0.56, 0.20), roughness=0.24, metallic=0.55, coat=0.85)
    mat_glass = H.make_mat("B407_Glass", color=(0.12, 0.19, 0.24), roughness=0.03, metallic=0.25, alpha=0.34)
    mat_steel = H.make_mat("B407_Steel", color=(0.56, 0.59, 0.63), roughness=0.34, metallic=0.86)
    mat_dark = H.make_mat("B407_Dark", color=(0.11, 0.12, 0.14), roughness=0.50, metallic=0.38)
    mat_exh = H.make_mat("B407_Exhaust", color=(0.38, 0.34, 0.30), roughness=0.40, metallic=0.88)

    fus = H.make_empty("Fuselage")

    # 1. Iconic sleek Bell 407 fuselage with crisp window framing
    cab_stations = [
        (-2.05, 0.28, 2.02, 1.38),
        (-1.60, 0.46, 2.22, 1.04),
        (-1.05, 0.64, 2.38, 0.72),
        (-0.35, 0.71, 2.40, 0.62),
        (0.45,  0.71, 2.34, 0.60),
        (1.25,  0.68, 2.20, 0.60),
        (1.95,  0.60, 1.94, 0.64),
        (2.48,  0.44, 1.60, 0.76),
        (2.86,  0.24, 1.30, 0.92),
        (3.02,  0.09, 1.15, 1.03),
        (3.08,  0.02, 1.09, 1.06),
    ]

    def b407_glass(y, th, pt):
        s = math.sin(th)
        c = math.cos(th)
        if y > 1.35 and y < 2.66 and s > -0.15 and abs(th - math.pi / 2) > 0.04:
            return True
        if y > 1.05 and y < 1.55 and s > 0.72 and abs(c) > 0.15:
            return True
        if abs(c) > 0.42 and s > -0.02 and s < 0.74:
            if (y > 0.62 and y < 1.28) or (y > -0.58 and y < 0.50) or (y > -1.18 and y < -0.68):
                return True
        return False

    H.loft_fuselage(
        "B407_Cabin", cab_stations, n_len=84, n_rad=48,
        nx=3.2, nt=2.5, nb=3.6, cf=0.44,
        mat_body=mat_paint, mat_glass=mat_glass, glass_fn=b407_glass, parent=fus, split_angle=34.0,
    )
    H.add_cabin_interior(y_seat=1.32, z_floor=0.66, half_w=0.58, tandem=False, parent=fus)

    # Crisp 3D rectangular windscreen mullion, door pillars, handles, wipers & nose lamps
    H.add_box_polyline("B407_CenterPost", [(0.0, 2.66, 1.28), (0.0, 2.15, 1.76), (0.0, 1.35, 2.18)], 0.015, mat=mat_dark, parent=fus)
    for sd in (-1.0, 1.0):
        H.add_box(f"B407_Wiper_{sd}", 0.013, 0.38, 0.013, loc=(sd * 0.22, 2.38, 1.56), rot=(0.78, 0, -sd * 0.15), mat=mat_dark, parent=fus)
        for yz in (1.30, 0.56, -0.62):
            H.add_box_polyline(f"B407_Pillar_{sd}_{yz:.2f}", [(sd * 0.68, yz, 0.84), (sd * 0.70, yz, 1.62), (sd * 0.45, yz, 2.14)], 0.014, mat=mat_dark, parent=fus)
        H.add_box(f"B407_HandleF_{sd}", 0.03, 0.13, 0.032, loc=(sd * 0.71, 0.68, 1.18), mat=mat_steel, parent=fus)
        H.add_box(f"B407_HandleR_{sd}", 0.03, 0.13, 0.032, loc=(sd * 0.72, -0.45, 1.18), mat=mat_steel, parent=fus)
        H.add_cylinder(f"B407_Pitot_{sd}", 0.008, 0.012, 0.30, 8, loc=(sd * 0.20, 2.98, 1.16), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=fus)
    H.add_cylinder("B407_NoseLamp", 0.068, 0.072, 0.05, 18, loc=(0.0, 3.04, 1.06), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=fus)

    # 2. CRISP FACETED UPPER TRANSMISSION & ROLLS-ROYCE 250-C47E TURBINE COWLING!
    cowl_st = [
        (-2.02, [(0.0, 2.28), (0.18, 2.26), (0.25, 2.08), (0.20, 1.92), (0.0, 1.92)]),
        (-1.30, [(0.0, 2.76), (0.32, 2.74), (0.44, 2.44), (0.38, 2.14), (0.0, 2.14)]),
        (-0.38, [(0.0, 2.88), (0.36, 2.86), (0.50, 2.54), (0.44, 2.22), (0.0, 2.22)]),
        (0.38,  [(0.0, 2.78), (0.32, 2.76), (0.44, 2.48), (0.38, 2.22), (0.0, 2.22)]),
        (0.98,  [(0.0, 2.56), (0.24, 2.54), (0.32, 2.34), (0.26, 2.16), (0.0, 2.16)]),
        (1.24,  [(0.0, 2.36), (0.12, 2.34), (0.16, 2.24), (0.12, 2.14), (0.0, 2.14)]),
    ]
    H.loft_faceted("B407_EngineCowl", cowl_st, mat=mat_char, parent=fus, bevel_width=0.014, split_angle=22.0)

    # Particle-separator intake lip + recessed louvers + aft central exhaust stack
    H.add_box("B407_IntakeLip", 0.44, 0.24, 0.34, loc=(0.0, 1.00, 2.48), mat=mat_char, parent=fus, bevel=0.015)
    H.add_cylinder("B407_IntakeScoop", 0.19, 0.20, 0.16, 20, loc=(0.0, 1.12, 2.48), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=fus)
    for sd in (-1.0, 1.0):
        H.add_louver_panel(f"B407_CowlVent_{sd}", 0.22, 0.62, 0.03, 6, loc=(sd * 0.46, -0.55, 2.48), rot=(0, sd * math.pi / 2, 0), mat_frame=mat_char, mat_dark=mat_dark, parent=fus)
    H.add_cylinder("B407_Exhaust", 0.16, 0.18, 0.56, 20, loc=(0.0, -1.78, 2.48), rot=(math.pi / 2 - 0.16, 0, 0), mat=mat_exh, parent=fus)
    H.add_cylinder("B407_ExhaustIn", 0.135, 0.135, 0.58, 18, loc=(0.0, -1.80, 2.48), rot=(math.pi / 2 - 0.16, 0, 0), mat=mat_dark, parent=fus)

    # 3. Slender tapered aluminum tailboom + driveshaft spine fairing
    boom_stations = [
        (-7.05, 0.105, 1.88, 1.66),
        (-4.50, 0.195, 1.95, 1.54),
        (-1.95, 0.295, 2.04, 1.38),
    ]
    H.loft_fuselage("B407_TailBoom", boom_stations, n_len=42, n_rad=32, nx=2.2, nt=2.2, nb=2.2, cf=0.5, mat_body=mat_paint, parent=fus)
    spine_st = [
        (-6.75, [(0.0, 1.98), (0.06, 1.96), (0.07, 1.86), (0.0, 1.86)]),
        (-2.00, [(0.0, 2.16), (0.09, 2.14), (0.11, 2.02), (0.0, 2.02)]),
    ]
    H.loft_faceted("B407_DriveSpine", spine_st, mat=mat_char, parent=fus, split_angle=24.0)

    # 4. Iconic Bell 407 mid-boom horizontal stabilizer with vertical rectangular endplates
    H.add_airfoil_fin("B407_HStab_R", (0.14, -4.75, 1.74), 0.52, (1.10, -4.85, 1.74), 0.44, thickness=0.11, axis='Z', mat=mat_white, parent=fus)
    H.add_airfoil_fin("B407_HStab_L", (-0.14, -4.75, 1.74), 0.52, (-1.10, -4.85, 1.74), 0.44, thickness=0.11, axis='Z', mat=mat_white, parent=fus)
    for sd in (-1.0, 1.0):
        H.add_airfoil_fin(f"B407_Endplate_{sd}", (sd * 1.10, -4.78, 1.44), 0.48, (sd * 1.10, -4.84, 2.06), 0.44, thickness=0.08, axis='X', mat=mat_char, parent=fus)

    # 5. Tall swept Bell vertical dorsal fin + ventral fin + tail skid guard
    H.add_airfoil_fin("B407_UpperFin", (0.0, -6.42, 1.80), 0.68, (0.0, -7.28, 3.02), 0.36, thickness=0.11, axis='X', mat=mat_char, parent=fus)
    H.add_airfoil_fin("B407_LowerFin", (0.0, -6.48, 1.68), 0.52, (0.0, -7.08, 0.94), 0.26, thickness=0.10, axis='X', mat=mat_white, parent=fus)
    H.add_tube("B407_TailSkid", [(0.0, -6.62, 0.98), (0.0, -6.90, 0.82), (0.0, -7.25, 0.94)], 0.020, 8, mat=mat_steel, parent=fus)

    # Tail gearbox fairing, wire cutters & VHF blade antenna
    H.add_box("B407_TRFairing", 0.22, 0.38, 0.24, loc=(-0.05, -6.92, 1.88), mat=mat_char, parent=fus, bevel=0.03)
    H.add_wire_cutter("B407_WSPS_Top", loc=(0.0, 1.45, 2.26), top=True, mat=mat_dark, parent=fus)
    H.add_wire_cutter("B407_WSPS_Bot", loc=(0.0, 2.10, 0.64), top=False, mat=mat_dark, parent=fus)
    H.add_wedge("B407_VHF", 0.016, 0.20, 0.30, taper_x=0.5, taper_z=0.5, loc=(0.0, -3.55, 2.18), rot=(-0.22, 0, 0), mat=mat_dark, parent=fus)

    # 6. Detailed high skid landing gear
    H.build_skids(
        half_track=1.145, y_front=2.15, y_rear=-1.55, skid_r=0.048,
        strut_top_z=0.70, y_strut_f=1.22, y_strut_r=-0.70, top_half_w=0.62,
        mat_skid=mat_steel, mat_step=mat_dark,
    )

    # 7. Detailed 4-Blade Composite Main Rotor with Bell 407 gold hub beanie & 2-blade tail rotor!
    H.build_main_rotor(
        hub_loc=(0.0, 0.0, 3.34), n_blades=4, radius=5.335, chord=0.27,
        hub_r=0.24, mast_h=0.52, mat_metal=mat_steel, mat_dark=mat_dark,
        blade_color=(0.14, 0.15, 0.17), tip_color=(0.92, 0.92, 0.90), stripe_color=(0.74, 0.56, 0.20),
        beanie_color=(0.74, 0.56, 0.20),
    )
    H.build_tail_rotor(
        hub_loc=(-0.29, -6.92, 1.88), n_blades=2, radius=0.825, chord=0.135,
        mat_metal=mat_steel, mat_dark=mat_dark,
        blade_color=(0.15, 0.16, 0.18), stripe_color=(0.82, 0.14, 0.10),
    )

    H.export_glb(out_path)


if __name__ == "__main__":
    repo_root = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
    build(os.path.join(repo_root, "native", "models", "bell407.glb"))
