"""Builds the Robinson R66 Turbine (.glb) in Blender 4.2 LTS.

Real-world dimensions & visual hallmarks vs R44:
  - Overall length (fuselage): ~8.95 m (nose y=+2.48 to tail tip y=-6.48)
  - Overall height: 3.48 m (20 cm taller mast than R44!)
  - Cabin width:    1.47 m (20 cm wider than R44, 5 seats + rear baggage compartment)
  - Enclosed turbine belly (no exposed piston cylinders!) + signature oval RR300 exhaust duct aft of mast
  - Main rotor dia: 10.06 m (R = 5.03 m), 2-blade teetering, CCW
  - Tail rotor dia: 1.52 m (R = 0.76 m), 2-blade on left (-X) side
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

    # Sleek modern R66 Turbine livery: pearl silver-white, metallic sapphire blue & crimson accent
    liv_np = H.paint_civil_livery(
        w=1024, h=512,
        base_rgb=(0.94, 0.95, 0.96),
        stripe1_rgb=(0.08, 0.18, 0.38),
        stripe2_rgb=(0.68, 0.14, 0.16),
        belly_rgb=(0.10, 0.16, 0.28),
    )
    mat_paint = H.make_textured_mat("R66_Paint", liv_np, roughness=0.18, metallic=0.12, coat=0.95, coat_rough=0.03)
    mat_white = H.make_mat("R66_White", color=(0.94, 0.95, 0.96), roughness=0.18, metallic=0.10, coat=0.95)
    mat_blue = H.make_mat("R66_Blue", color=(0.08, 0.18, 0.38), roughness=0.20, metallic=0.22, coat=0.90)
    mat_glass = H.make_mat("R66_Glass", color=(0.14, 0.22, 0.28), roughness=0.03, metallic=0.25, alpha=0.35)
    mat_steel = H.make_mat("R66_Steel", color=(0.56, 0.59, 0.63), roughness=0.34, metallic=0.86)
    mat_dark = H.make_mat("R66_Dark", color=(0.13, 0.14, 0.16), roughness=0.50, metallic=0.38)
    mat_exh = H.make_mat("R66_Exhaust", color=(0.36, 0.33, 0.30), roughness=0.40, metallic=0.88)
    mat_soot = H.make_mat("R66_Soot", color=(0.08, 0.08, 0.09), roughness=0.85, metallic=0.15)

    fus = H.make_empty("Fuselage")

    # 1. Wider 5-seat aerodynamic fuselage + enclosed baggage bay & RR300 engine bay (nose +2.48 to tail join -1.45)
    cab_stations = [
        (-1.45, 0.30, 1.88, 1.18),
        (-1.10, 0.42, 2.02, 0.92),
        (-0.65, 0.58, 2.18, 0.68),
        (-0.20, 0.69, 2.26, 0.58),
        (0.25,  0.735, 2.12, 0.54),
        (0.85,  0.735, 2.08, 0.53),
        (1.45,  0.68, 1.94, 0.56),
        (1.95,  0.54, 1.68, 0.66),
        (2.30,  0.32, 1.38, 0.80),
        (2.44,  0.14, 1.16, 0.96),
        (2.49,  0.02, 1.06, 1.02),
    ]

    def r66_glass(y, th, pt):
        s = math.sin(th)
        c = math.cos(th)
        # Sleek twin-pane curved windscreen
        if y > 1.24 and y < 2.40 and s > -0.36 and abs(th - math.pi / 2) > 0.03:
            return True
        # Front & rear cabin door windows (4 side windows total)
        if abs(c) > 0.44 and s > -0.02 and s < 0.78:
            if (y > 0.46 and y < 1.16) or (y > -0.14 and y < 0.38):
                return True
        return False

    H.loft_fuselage(
        "R66_Cabin", cab_stations, n_len=80, n_rad=48,
        nx=2.5, nt=2.2, nb=3.0, cf=0.44,
        mat_body=mat_paint, mat_glass=mat_glass, glass_fn=r66_glass, parent=fus,
    )
    H.add_cabin_interior(y_seat=0.72, z_floor=0.58, half_w=0.60, tandem=False, parent=fus)

    # Flush window mullions & door frames
    H.add_tube("WindscreenBow", [(0.0, 2.40, 1.08), (0.0, 2.05, 1.56), (0.0, 1.30, 1.96)], 0.014, 8, mat=mat_dark, parent=fus)
    for sd in (-1.0, 1.0):
        for yz in (1.20, 0.42, -0.18):
            hw = 0.70 if yz > 0 else 0.68
            H.add_tube(f"Pillar_{sd}_{yz:.2f}", [(sd * hw, yz, 0.82), (sd * hw * 0.96, yz, 1.56), (sd * hw * 0.65, yz, 1.98)], 0.014, 8, mat=mat_dark, parent=fus)

    # 2. Taller sculpted R66 mast fairing & RR300 turbine cowling
    cowl_stations = [
        (-1.42, 0.27, 2.04, 1.48),
        (-0.85, 0.38, 2.38, 1.56),
        (-0.20, 0.42, 2.52, 1.88),
        (0.25,  0.34, 2.44, 1.98),
        (0.65,  0.14, 2.18, 2.04),
        (0.82,  0.02, 2.08, 2.06),
    ]
    H.loft_fuselage("R66_MastCowl", cowl_stations, n_len=40, n_rad=36, nx=2.4, nt=2.3, nb=2.5, cf=0.35, mat_body=mat_white, parent=fus)

    # Taller mast conical boot (20cm higher than R44)
    H.add_cylinder("R66_MastBoot", 0.10, 0.30, 0.46, 28, loc=(0.0, 0.0, 2.66), mat=mat_white, parent=fus)

    # Signature RR300 oval turbine exhaust stack protruding aft of upper cowl + side NACA intakes
    H.add_cylinder("R66_ExhaustOuter", 0.14, 0.16, 0.44, 24, loc=(0.0, -1.42, 1.86), rot=(math.pi / 2 - 0.14, 0, 0), mat=mat_exh, parent=fus)
    H.add_cylinder("R66_ExhaustInner", 0.115, 0.115, 0.46, 20, loc=(0.0, -1.44, 1.86), rot=(math.pi / 2 - 0.14, 0, 0), mat=mat_soot, parent=fus)
    for sd in (-1.0, 1.0):
        # Side cooling scoops & louvre grilles
        H.add_sphere(f"R66_Intake_{sd}", 0.14, 16, 10, scale=(0.35, 1.4, 0.7), loc=(sd * 0.41, -0.55, 2.06), mat=mat_blue, parent=fus)
        H.add_box(f"R66_Louvre_{sd}", 0.02, 0.32, 0.16, loc=(sd * 0.46, -0.82, 1.62), mat=mat_dark, parent=fus)
        # Recessed dual nose LED landing lights
        H.add_cylinder(f"R66_LdgLight_{sd}", 0.048, 0.052, 0.04, 18, loc=(sd * 0.12, 2.44, 1.04), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=fus)

    # 3. Sleek tapered tail cone (y = -1.35 to -6.48)
    tail_stations = [
        (-6.48, 0.088, 1.82, 1.64),
        (-3.90, 0.195, 1.84, 1.42),
        (-1.35, 0.305, 1.88, 1.18),
    ]
    H.loft_fuselage("R66_TailCone", tail_stations, n_len=44, n_rad=32, nx=2.0, nt=2.0, nb=2.0, cf=0.5, mat_body=mat_paint, parent=fus)

    # 4. Empennage: dorsal/ventral fins, right horizontal stab + endplate, tail skid guard
    H.add_airfoil_fin("R66_UpperFin", (0.0, -5.85, 1.76), 0.45, (0.0, -6.38, 2.62), 0.25, thickness=0.10, axis='X', mat=mat_white, parent=fus)
    H.add_airfoil_fin("R66_LowerFin", (0.0, -5.90, 1.66), 0.38, (0.0, -6.32, 0.96), 0.22, thickness=0.10, axis='X', mat=mat_blue, parent=fus)
    H.add_airfoil_fin("R66_HStab", (0.08, -5.58, 1.58), 0.34, (0.82, -5.64, 1.58), 0.28, thickness=0.11, axis='Z', mat=mat_white, parent=fus)
    H.add_airfoil_fin("R66_Endplate", (0.82, -5.60, 1.44), 0.28, (0.82, -5.64, 1.76), 0.25, thickness=0.08, axis='X', mat=mat_blue, parent=fus)
    H.add_tube("R66_TailGuard", [(0.0, -6.02, 0.98), (0.0, -6.28, 0.84), (0.0, -6.62, 0.94)], 0.018, 8, mat=mat_steel, parent=fus)

    # Tail gearbox & antennas
    H.add_cylinder("R66_TRGearbox", 0.082, 0.092, 0.19, 18, loc=(-0.11, -6.42, 1.78), rot=(0, math.pi / 2, 0), mat=mat_dark, parent=fus)
    H.add_cylinder("R66_VHF", 0.004, 0.008, 0.65, 6, loc=(0.0, -3.45, 2.15), rot=(-0.34, 0, 0), mat=mat_dark, parent=fus)
    H.add_box("R66_BellyBlade", 0.014, 0.18, 0.16, loc=(0.0, 0.65, 0.44), mat=mat_dark, parent=fus)

    # 5. Skid landing gear (track 2.28m -> half_track 1.14m)
    H.build_skids(
        half_track=1.14, y_front=1.95, y_rear=-1.35, skid_r=0.044,
        strut_top_z=0.64, y_strut_f=1.10, y_strut_r=-0.52, top_half_w=0.60,
        mat_skid=mat_steel, mat_step=mat_dark,
    )

    # 6. Main Rotor (2 blades, R=5.03m, hub at z=3.42m — taller mast!) & Tail Rotor (2 blades, R=0.76m)
    H.build_main_rotor(
        hub_loc=(0.0, 0.0, 3.42), n_blades=2, radius=5.03, chord=0.254,
        hub_r=0.16, mast_h=0.68, mat_metal=mat_steel, mat_dark=mat_dark,
        blade_color=(0.14, 0.15, 0.17), stripe_color=(0.76, 0.12, 0.12),
    )
    H.build_tail_rotor(
        hub_loc=(-0.27, -6.42, 1.78), n_blades=2, radius=0.76, chord=0.105,
        mat_metal=mat_steel, blade_color=(0.15, 0.16, 0.18), stripe_color=(0.78, 0.14, 0.12),
    )

    H.export_glb(out_path)


if __name__ == "__main__":
    repo_root = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
    build(os.path.join(repo_root, "native", "models", "r66.glb"))
