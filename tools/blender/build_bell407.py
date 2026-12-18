"""Builds the Bell 407GXi (.glb) in Blender 4.2 LTS.

Real-world dimensions & visual hallmarks:
  - Fuselage length: ~10.58 m (nose y=+3.05 to tail fin aft y=-7.50)
  - Overall height:  ~3.35 m (rotor hub z=3.34 m)
  - Cabin width:     1.42 m (classic sleek Bell JetRanger/407 sharp nose & bowed 5-seat cabin)
  - Main rotor dia:  10.67 m (R = 5.335 m), 4-blade composite rotor with iconic hub beanie, CCW
  - Tail rotor dia:  1.65 m (R = 0.825 m), 2-blade on left (-X) side
  - Empennage:       Mid-boom horizontal stabilizer with vertical rectangular endplates + tall swept fin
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

    # Sleek corporate/executive Bell 407GXi livery: pearl metallic white, slate charcoal & warm gold accent
    liv_np = H.paint_civil_livery(
        w=1024, h=512,
        base_rgb=(0.92, 0.93, 0.94),
        stripe1_rgb=(0.14, 0.17, 0.21),
        stripe2_rgb=(0.74, 0.56, 0.20),
        belly_rgb=(0.14, 0.16, 0.20),
    )
    mat_paint = H.make_textured_mat("B407_Paint", liv_np, roughness=0.18, metallic=0.18, coat=0.95, coat_rough=0.03)
    mat_white = H.make_mat("B407_White", color=(0.92, 0.93, 0.94), roughness=0.18, metallic=0.15, coat=0.95)
    mat_char = H.make_mat("B407_Charcoal", color=(0.14, 0.17, 0.21), roughness=0.22, metallic=0.28, coat=0.88)
    mat_gold = H.make_mat("B407_Gold", color=(0.74, 0.56, 0.20), roughness=0.24, metallic=0.55, coat=0.85)
    mat_glass = H.make_mat("B407_Glass", color=(0.12, 0.19, 0.24), roughness=0.03, metallic=0.25, alpha=0.35)
    mat_steel = H.make_mat("B407_Steel", color=(0.56, 0.59, 0.63), roughness=0.34, metallic=0.86)
    mat_dark = H.make_mat("B407_Dark", color=(0.11, 0.12, 0.14), roughness=0.50, metallic=0.38)
    mat_exh = H.make_mat("B407_Exhaust", color=(0.38, 0.34, 0.30), roughness=0.40, metallic=0.88)

    fus = H.make_empty("Fuselage")

    # 1. Iconic sleek pointed Bell 407 fuselage (nose y=+3.05 to tail boom transition y=-2.05)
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
        # Signature Bell twin sloped windscreens
        if y > 1.35 and y < 2.66 and s > -0.15 and abs(th - math.pi / 2) > 0.04:
            return True
        # Eyebrow tinted overhead skylights
        if y > 1.05 and y < 1.55 and s > 0.72 and abs(c) > 0.15:
            return True
        # Front door windows + large bowed passenger cabin windows + rear quarter windows
        if abs(c) > 0.42 and s > -0.02 and s < 0.74:
            if (y > 0.62 and y < 1.28) or (y > -0.58 and y < 0.50) or (y > -1.18 and y < -0.68):
                return True
        return False

    H.loft_fuselage(
        "B407_Cabin", cab_stations, n_len=84, n_rad=48,
        nx=2.7, nt=2.3, nb=3.2, cf=0.44,
        mat_body=mat_paint, mat_glass=mat_glass, glass_fn=b407_glass, parent=fus,
    )
    H.add_cabin_interior(y_seat=1.32, z_floor=0.66, half_w=0.58, tandem=False, parent=fus)

    # Center windscreen mullion & door pillars
    H.add_tube("B407_CenterPost", [(0.0, 2.64, 1.28), (0.0, 2.15, 1.76), (0.0, 1.35, 2.16)], 0.016, 8, mat=mat_dark, parent=fus)
    for sd in (-1.0, 1.0):
        for yz in (1.30, 0.56, -0.62):
            H.add_tube(f"B407_Pillar_{sd}_{yz:.2f}", [(sd * 0.67, yz, 0.84), (sd * 0.68, yz, 1.62), (sd * 0.44, yz, 2.12)], 0.014, 8, mat=mat_dark, parent=fus)

    # 2. Sculpted upper transmission & Rolls-Royce 250-C47E turbine cowling + forward particle-separator intake
    cowl_stations = [
        (-2.00, 0.24, 2.26, 1.92),
        (-1.30, 0.42, 2.74, 2.14),
        (-0.40, 0.48, 2.86, 2.22),
        (0.35,  0.42, 2.76, 2.22),
        (0.95,  0.30, 2.54, 2.16),
        (1.22,  0.14, 2.34, 2.14),
    ]
    H.loft_fuselage("B407_EngineCowl", cowl_stations, n_len=40, n_rad=36, nx=2.5, nt=2.3, nb=2.6, cf=0.36, mat_body=mat_char, parent=fus)

    # Single large forward intake scoop & single aft-swept central exhaust stack
    H.add_cylinder("B407_IntakeScoop", 0.22, 0.24, 0.28, 24, loc=(0.0, 0.96, 2.48), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=fus)
    H.add_cylinder("B407_Exhaust", 0.16, 0.18, 0.56, 24, loc=(0.0, -1.78, 2.48), rot=(math.pi / 2 - 0.16, 0, 0), mat=mat_exh, parent=fus)
    H.add_cylinder("B407_ExhaustIn", 0.135, 0.135, 0.58, 20, loc=(0.0, -1.80, 2.48), rot=(math.pi / 2 - 0.16, 0, 0), mat=mat_dark, parent=fus)

    # 3. Slender tapered aluminum tailboom (y = -1.95 to -7.05)
    boom_stations = [
        (-7.05, 0.105, 1.88, 1.66),
        (-4.50, 0.195, 1.95, 1.54),
        (-1.95, 0.295, 2.04, 1.38),
    ]
    H.loft_fuselage("B407_TailBoom", boom_stations, n_len=42, n_rad=32, nx=2.0, nt=2.0, nb=2.0, cf=0.5, mat_body=mat_paint, parent=fus)

    # 4. Iconic Bell 407 mid-boom horizontal stabilizer with vertical rectangular endplates
    H.add_airfoil_fin("B407_HStab_R", (0.14, -4.75, 1.74), 0.52, (1.10, -4.85, 1.74), 0.44, thickness=0.11, axis='Z', mat=mat_white, parent=fus)
    H.add_airfoil_fin("B407_HStab_L", (-0.14, -4.75, 1.74), 0.52, (-1.10, -4.85, 1.74), 0.44, thickness=0.11, axis='Z', mat=mat_white, parent=fus)
    for sd in (-1.0, 1.0):
        H.add_airfoil_fin(f"B407_Endplate_{sd}", (sd * 1.10, -4.78, 1.44), 0.48, (sd * 1.10, -4.84, 2.06), 0.44, thickness=0.08, axis='X', mat=mat_char, parent=fus)

    # 5. Tall swept Bell vertical dorsal fin + ventral fin + tail skid guard
    H.add_airfoil_fin("B407_UpperFin", (0.0, -6.42, 1.80), 0.68, (0.0, -7.28, 3.02), 0.36, thickness=0.11, axis='X', mat=mat_char, parent=fus)
    H.add_airfoil_fin("B407_LowerFin", (0.0, -6.48, 1.68), 0.52, (0.0, -7.08, 0.94), 0.26, thickness=0.10, axis='X', mat=mat_white, parent=fus)
    H.add_tube("B407_TailSkid", [(0.0, -6.62, 0.98), (0.0, -6.90, 0.82), (0.0, -7.25, 0.94)], 0.020, 8, mat=mat_steel, parent=fus)

    # Tail gearbox fairing & VHF / GPS antennas
    H.add_sphere("B407_TRFairing", 0.14, 16, 10, scale=(0.9, 1.5, 0.95), loc=(-0.05, -6.92, 1.88), mat=mat_char, parent=fus)
    H.add_cylinder("B407_VHF", 0.005, 0.008, 0.72, 6, loc=(0.0, -3.55, 2.30), rot=(-0.35, 0, 0), mat=mat_dark, parent=fus)
    H.add_box("B407_WSPS_Top", 0.016, 0.22, 0.28, loc=(0.0, 1.45, 2.32), rot=(0.35, 0, 0), mat=mat_dark, parent=fus)

    # 6. High skid landing gear (track 2.29m -> half_track 1.145m)
    H.build_skids(
        half_track=1.145, y_front=2.15, y_rear=-1.55, skid_r=0.048,
        strut_top_z=0.70, y_strut_f=1.22, y_strut_r=-0.70, top_half_w=0.62,
        mat_skid=mat_steel, mat_step=mat_dark,
    )

    # 7. 4-Blade Composite Main Rotor (R=5.335m, hub z=3.34m) with Bell 407 hub beanie + 2-blade tail rotor (R=0.825m)
    hub = H.build_main_rotor(
        hub_loc=(0.0, 0.0, 3.34), n_blades=4, radius=5.335, chord=0.27,
        hub_r=0.24, mast_h=0.52, mat_metal=mat_steel, mat_dark=mat_dark,
        blade_color=(0.14, 0.15, 0.17), tip_color=(0.92, 0.92, 0.90), stripe_color=(0.74, 0.56, 0.20),
    )
    # Sculpted Bell 407 composite rotor hub beanie
    H.add_sphere("B407_HubBeanie", 0.34, 24, 12, scale=(1.0, 1.0, 0.36), loc=(0, 0, 0.10), mat=mat_gold, parent=hub)

    H.build_tail_rotor(
        hub_loc=(-0.29, -6.92, 1.88), n_blades=2, radius=0.825, chord=0.135,
        mat_metal=mat_steel, blade_color=(0.15, 0.16, 0.18), stripe_color=(0.82, 0.14, 0.10),
    )

    H.export_glb(out_path)


if __name__ == "__main__":
    repo_root = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
    build(os.path.join(repo_root, "native", "models", "bell407.glb"))
