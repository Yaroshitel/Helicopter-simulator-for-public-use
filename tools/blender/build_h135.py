"""Builds the Airbus H135 (EC135) (.glb) in Blender 4.2 LTS.

Real-world dimensions & visual hallmarks:
  - Fuselage length: ~10.20 m (nose y=+3.15 to Fenestron fin aft y=-7.05)
  - Overall height:  ~3.51 m (rotor hub z=3.46 m, fin tip z=3.55 m)
  - Cabin width:     1.56 m (half-width 0.78 m), large sliding doors + aft clamshell doors
  - Main rotor dia:  10.40 m (R = 5.20 m), 4-blade bearingless composite rotor, CW
  - Tail rotor:      Iconic Fenestron shrouded duct (10-blade fan inside circular shroud) + canted vertical fin
  - Horizontal stab: Mid-boom horizontal stabilizer with vertical tip endplates
"""

import math
import os
import sys
import bpy
import bmesh
from mathutils import Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import heli_lib as H


def build_fenestron_shroud(center_y: float, center_z: float, r_inner: float, r_outer: float, thickness: float, mat_body, mat_inner, parent):
    """Builds a true hollow circular Fenestron duct (open hole through X axis!) + upper swept fin & lower bumper."""
    bm = bmesh.new()
    segs = 32
    hx = thickness * 0.5
    # Create outer and inner rings on both +X and -X faces
    ro_l, ro_r, ri_l, ri_r = [], [], [], []
    for i in range(segs):
        a = i / segs * 2.0 * math.pi
        cy = center_y + math.cos(a) * r_outer
        cz = center_z + math.sin(a) * r_outer
        iy = center_y + math.cos(a) * r_inner
        iz = center_z + math.sin(a) * r_inner
        ro_l.append(bm.verts.new(Vector((-hx, cy, cz))))
        ro_r.append(bm.verts.new(Vector((hx, cy, cz))))
        ri_l.append(bm.verts.new(Vector((-hx * 0.92, iy, iz))))
        ri_r.append(bm.verts.new(Vector((hx * 0.92, iy, iz))))

    for i in range(segs):
        inext = (i + 1) % segs
        # Outer rim
        f1 = bm.faces.new((ro_l[i], ro_r[i], ro_r[inext], ro_l[inext]))
        f1.material_index = 0
        # Inner duct tunnel (dark lined)
        f2 = bm.faces.new((ri_l[inext], ri_r[inext], ri_r[i], ri_l[i]))
        f2.material_index = 1
        # Left & right annular cheeks
        f3 = bm.faces.new((ro_l[inext], ri_l[inext], ri_l[i], ro_l[i]))
        f3.material_index = 0
        f4 = bm.faces.new((ro_r[i], ri_r[i], ri_r[inext], ro_r[inext]))
        f4.material_index = 0

    H.add_mesh_object("H135_FenestronDuct", bm, mat=[mat_body, mat_inner], parent=parent, smooth=True)


def build(out_path: str) -> None:
    H.reset_scene()

    # Iconic HEMS / Air Ambulance livery: crisp alpine white, high-vis rescue red & slate navy belly
    liv_np = H.paint_civil_livery(
        w=1024, h=512,
        base_rgb=(0.94, 0.94, 0.93),
        stripe1_rgb=(0.76, 0.10, 0.11),
        stripe2_rgb=(0.11, 0.16, 0.25),
        belly_rgb=(0.14, 0.17, 0.22),
    )
    mat_paint = H.make_textured_mat("H135_Paint", liv_np, roughness=0.20, metallic=0.10, coat=0.92, coat_rough=0.03)
    mat_white = H.make_mat("H135_White", color=(0.94, 0.94, 0.93), roughness=0.20, metallic=0.08, coat=0.92)
    mat_red = H.make_mat("H135_Red", color=(0.76, 0.10, 0.11), roughness=0.22, metallic=0.10, coat=0.88)
    mat_navy = H.make_mat("H135_Navy", color=(0.11, 0.16, 0.25), roughness=0.24, metallic=0.15, coat=0.80)
    mat_glass = H.make_mat("H135_Glass", color=(0.12, 0.20, 0.25), roughness=0.03, metallic=0.25, alpha=0.36)
    mat_steel = H.make_mat("H135_Steel", color=(0.54, 0.57, 0.61), roughness=0.35, metallic=0.85)
    mat_dark = H.make_mat("H135_Dark", color=(0.12, 0.13, 0.15), roughness=0.52, metallic=0.38)
    mat_exh = H.make_mat("H135_Exhaust", color=(0.35, 0.32, 0.30), roughness=0.42, metallic=0.86)

    fus = H.make_empty("Fuselage")

    # 1. Modern rounded H135 cabin fuselage (nose y=+3.15 to rear clamshell doors y=-2.15)
    cab_stations = [
        (-2.15, 0.32, 2.15, 1.38),
        (-1.85, 0.62, 2.38, 1.02),
        (-1.35, 0.74, 2.48, 0.72),
        (-0.60, 0.78, 2.52, 0.64),
        (0.30,  0.78, 2.46, 0.62),
        (1.15,  0.76, 2.32, 0.62),
        (1.85,  0.70, 2.08, 0.66),
        (2.45,  0.54, 1.72, 0.76),
        (2.88,  0.34, 1.38, 0.90),
        (3.10,  0.14, 1.18, 1.02),
        (3.16,  0.02, 1.10, 1.06),
    ]

    def h135_glass(y, th, pt):
        s = math.sin(th)
        c = math.cos(th)
        # Wide panoramic sloped cockpit windscreen
        if y > 1.55 and y < 2.86 and s > -0.18 and abs(th - math.pi / 2) > 0.03:
            return True
        # Lower chin observation windows
        if y > 2.25 and y < 2.82 and s < -0.26 and s > -0.68 and abs(c) > 0.18:
            return True
        # Cockpit door windows + large sliding cabin door windows + rear quarter windows
        if abs(c) > 0.45 and s > -0.02 and s < 0.72:
            if (y > 0.72 and y < 1.48) or (y > -0.58 and y < 0.60) or (y > -1.35 and y < -0.72):
                return True
        return False

    H.loft_fuselage(
        "H135_Cabin", cab_stations, n_len=84, n_rad=48,
        nx=2.9, nt=2.4, nb=3.4, cf=0.45,
        mat_body=mat_paint, mat_glass=mat_glass, glass_fn=h135_glass, parent=fus,
    )
    H.add_cabin_interior(y_seat=1.65, z_floor=0.68, half_w=0.64, tandem=False, parent=fus)

    # Windscreen post, cabin mullions, clamshell door vertical split line
    H.add_tube("H135_CenterPost", [(0.0, 2.84, 1.24), (0.0, 2.38, 1.74), (0.0, 1.56, 2.24)], 0.018, 8, mat=mat_dark, parent=fus)
    H.add_tube("H135_ClamshellSeam", [(0.0, -2.08, 1.18), (0.0, -1.96, 1.72), (0.0, -1.86, 2.15)], 0.012, 6, mat=mat_dark, parent=fus)
    for sd in (-1.0, 1.0):
        # Sliding door rail
        H.add_tube(f"H135_DoorRail_{sd}", [(sd * 0.79, -1.42, 1.38), (sd * 0.80, -0.55, 1.38)], 0.014, 8, mat=mat_steel, parent=fus)

    # 2. Upper twin-engine cowling deck (safran Arrius 2B2+ nacelles)
    cowl_stations = [
        (-2.20, 0.24, 2.48, 2.10),
        (-1.45, 0.56, 2.88, 2.26),
        (-0.55, 0.64, 3.00, 2.34),
        (0.35,  0.56, 2.94, 2.34),
        (1.05,  0.34, 2.66, 2.26),
        (1.38,  0.04, 2.38, 2.28),
    ]
    H.loft_fuselage("H135_EngineDeck", cowl_stations, n_len=44, n_rad=36, nx=2.8, nt=2.4, nb=2.8, cf=0.35, mat_body=mat_red, parent=fus)

    # Twin forward engine intakes & dual aft turbine exhaust nozzles
    for sd in (-1.0, 1.0):
        H.add_cylinder(f"H135_Intake_{sd}", 0.16, 0.18, 0.42, 20, loc=(sd * 0.34, 0.72, 2.66), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=fus)
        H.add_cylinder(f"H135_Exhaust_{sd}", 0.13, 0.15, 0.52, 20, loc=(sd * 0.34, -1.85, 2.54), rot=(math.pi / 2 - 0.12, 0, sd * 0.14), mat=mat_exh, parent=fus)
        H.add_cylinder(f"H135_Pitot_{sd}", 0.010, 0.014, 0.32, 8, loc=(sd * 0.28, 3.12, 1.18), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=fus)

    # 3. High-mounted sleek tapered tailboom (y = -1.75 to -6.05)
    boom_stations = [
        (-5.85, 0.16, 2.02, 1.66),
        (-3.80, 0.25, 2.16, 1.62),
        (-1.75, 0.36, 2.36, 1.56),
    ]
    H.loft_fuselage("H135_TailBoom", boom_stations, n_len=36, n_rad=28, nx=2.2, nt=2.2, nb=2.2, cf=0.5, mat_body=mat_white, parent=fus)

    # 4. Mid-boom horizontal stabilizer with iconic vertical endplates
    H.add_airfoil_fin("H135_HStab_R", (0.18, -4.35, 1.84), 0.48, (1.18, -4.52, 1.84), 0.36, thickness=0.11, axis='Z', mat=mat_red, parent=fus)
    H.add_airfoil_fin("H135_HStab_L", (-0.18, -4.35, 1.84), 0.48, (-1.18, -4.52, 1.84), 0.36, thickness=0.11, axis='Z', mat=mat_red, parent=fus)
    for sd in (-1.0, 1.0):
        H.add_airfoil_fin(f"H135_Endplate_{sd}", (sd * 1.18, -4.46, 1.56), 0.40, (sd * 1.18, -4.64, 2.16), 0.30, thickness=0.09, axis='X', mat=mat_red, parent=fus)

    # 5. Signature Fenestron shrouded duct + canted upper swept fin + lower tail bumper
    fen_y, fen_z = -6.22, 1.92
    build_fenestron_shroud(fen_y, fen_z, r_inner=0.52, r_outer=0.72, thickness=0.28, mat_body=mat_red, mat_inner=mat_dark, parent=fus)
    # Upper swept vertical fin rising cleanly above the Fenestron shroud
    H.add_airfoil_fin("H135_UpperFin", (0.0, -5.78, 2.48), 0.72, (0.0, -6.72, 3.55), 0.40, thickness=0.12, axis='X', mat=mat_red, parent=fus)
    # Lower ventral bumper fin & tail skid
    H.add_airfoil_fin("H135_LowerFin", (0.0, -5.82, 1.34), 0.56, (0.0, -6.18, 0.92), 0.26, thickness=0.11, axis='X', mat=mat_navy, parent=fus)
    H.add_tube("H135_TailSkid", [(0.0, -5.95, 0.96), (0.0, -6.18, 0.82), (0.0, -6.50, 0.92)], 0.020, 8, mat=mat_steel, parent=fus)
    # Stator support strut across Fenestron center holding hub gearbox
    H.add_box("H135_FenStator", 0.07, 0.14, 1.04, loc=(0.06, fen_y, fen_z), mat=mat_dark, parent=fus)

    # Wire-strike cutters (top & bottom — classic HEMS H135 detail!)
    H.add_airfoil_fin("H135_WSPS_Top", (0.0, 1.72, 2.22), 0.24, (0.0, 1.58, 2.52), 0.06, thickness=0.08, axis='X', mat=mat_dark, parent=fus)
    H.add_airfoil_fin("H135_WSPS_Bot", (0.0, 2.25, 0.68), 0.22, (0.0, 2.08, 0.42), 0.06, thickness=0.08, axis='X', mat=mat_dark, parent=fus)

    # 6. Skid landing gear (wide H135 stance, half_track 1.15m)
    H.build_skids(
        half_track=1.15, y_front=2.15, y_rear=-1.85, skid_r=0.052,
        strut_top_z=0.72, y_strut_f=1.18, y_strut_r=-0.92, top_half_w=0.68,
        mat_skid=mat_dark, mat_step=mat_steel,
    )

    # 7. 4-Blade Bearingless Main Rotor (R=5.20m, hub z=3.46m) & 10-Blade Fenestron Fan inside shroud!
    H.build_main_rotor(
        hub_loc=(0.0, 0.0, 3.46), n_blades=4, radius=5.20, chord=0.27,
        hub_r=0.22, mast_h=0.46, mat_metal=mat_steel, mat_dark=mat_dark,
        blade_color=(0.15, 0.16, 0.18), tip_color=(0.94, 0.85, 0.15), stripe_color=(0.82, 0.12, 0.10),
        sweep_tip=True,
    )
    H.build_tail_rotor(
        hub_loc=(0.0, fen_y, fen_z), n_blades=10, radius=0.50, chord=0.065,
        fenestron=True, mat_metal=mat_steel,
        blade_color=(0.18, 0.19, 0.21), stripe_color=(0.85, 0.85, 0.85),
    )

    H.export_glb(out_path)


if __name__ == "__main__":
    repo_root = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
    build(os.path.join(repo_root, "native", "models", "h135.glb"))
