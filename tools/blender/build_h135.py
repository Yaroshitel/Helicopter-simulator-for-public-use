"""Builds a crisp, hard-surface detailed Airbus H135 (EC135) (.glb) in Blender 4.2 LTS.

Visual hallmarks:
  - 2048x1024 HEMS rescue livery with tangent-space panel-seam & rivet normal map
  - Panoramic sloped windscreen + chin windows + crisp 3D door pillars, wipers, handles & sliding door rails
  - Faceted twin Safran Arrius 2B2+ engine cowling with recessed intakes, side louvers & twin exhaust shrouds
  - Crisp hollow Fenestron shroud (sharp edge-split rim, 6 stator vanes, 10-blade fan) + canted swept upper fin
  - Mid-boom horizontal stabilizer with vertical tip endplates + driveshaft spine fairing
  - Wide skids with wear shoes, boarding steps, fuselage cuffs, and HEMS bear-paw pads + top/bottom wire cutters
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
    """Builds a crisp edge-split hollow circular Fenestron duct + internal stator vanes."""
    bm = bmesh.new()
    segs = 32
    hx = thickness * 0.5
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
        f1 = bm.faces.new((ro_l[i], ro_r[i], ro_r[inext], ro_l[inext]))
        f1.material_index = 0
        f2 = bm.faces.new((ri_l[inext], ri_r[inext], ri_r[i], ri_l[i]))
        f2.material_index = 1
        f3 = bm.faces.new((ro_l[inext], ri_l[inext], ri_l[i], ro_l[i]))
        f3.material_index = 0
        f4 = bm.faces.new((ro_r[i], ri_r[i], ri_r[inext], ro_r[inext]))
        f4.material_index = 0

    H.add_mesh_object("H135_FenestronDuct", bm, mat=[mat_body, mat_inner], parent=parent, smooth=True, split_angle=35.0)
    # 5 angled stator vanes behind the fan plane supporting the central Fenestron gearbox
    for k in range(5):
        ang = k * 2.0 * math.pi / 5.0 + 0.3
        H.add_box(f"H135_Stator_{k}", 0.04, 0.055, r_inner * 0.96, loc=(0.07, center_y + math.cos(ang) * r_inner * 0.48, center_z + math.sin(ang) * r_inner * 0.48), rot=(ang + math.pi / 2, 0, 0), mat=mat_inner, parent=parent)


def build(out_path: str) -> None:
    H.reset_scene()

    liv_np, nrm_np = H.paint_civil_livery(
        w=2048, h=1024,
        base_rgb=(0.94, 0.94, 0.93),
        stripe1_rgb=(0.76, 0.10, 0.11),
        stripe2_rgb=(0.11, 0.16, 0.25),
        belly_rgb=(0.14, 0.17, 0.22),
        return_normal=True,
    )
    mat_paint = H.make_textured_mat("H135_Paint", liv_np, roughness=0.22, metallic=0.10, coat=0.90, coat_rough=0.04, normal_np=nrm_np, normal_strength=0.45)
    mat_white = H.make_mat("H135_White", color=(0.94, 0.94, 0.93), roughness=0.22, metallic=0.08, coat=0.90)
    mat_red = H.make_mat("H135_Red", color=(0.76, 0.10, 0.11), roughness=0.24, metallic=0.10, coat=0.86)
    mat_navy = H.make_mat("H135_Navy", color=(0.11, 0.16, 0.25), roughness=0.26, metallic=0.15, coat=0.78)
    mat_glass = H.make_mat("H135_Glass", color=(0.12, 0.20, 0.25), roughness=0.03, metallic=0.25, alpha=0.34)
    mat_steel = H.make_mat("H135_Steel", color=(0.54, 0.57, 0.61), roughness=0.34, metallic=0.86)
    mat_dark = H.make_mat("H135_Dark", color=(0.12, 0.13, 0.15), roughness=0.52, metallic=0.38)
    mat_exh = H.make_mat("H135_Exhaust", color=(0.35, 0.32, 0.30), roughness=0.42, metallic=0.86)

    fus = H.make_empty("Fuselage")

    # 1. Crisp sculpted H135 fuselage with flat-sided cabin doors & panoramic nose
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
        if y > 1.55 and y < 2.86 and s > -0.18 and abs(th - math.pi / 2) > 0.03:
            return True
        if y > 2.25 and y < 2.82 and s < -0.26 and s > -0.68 and abs(c) > 0.18:
            return True
        if abs(c) > 0.45 and s > -0.02 and s < 0.72:
            if (y > 0.72 and y < 1.48) or (y > -0.58 and y < 0.60) or (y > -1.35 and y < -0.72):
                return True
        return False

    H.loft_fuselage(
        "H135_Cabin", cab_stations, n_len=84, n_rad=48,
        nx=3.4, nt=2.6, nb=3.8, cf=0.45,
        mat_body=mat_paint, mat_glass=mat_glass, glass_fn=h135_glass, parent=fus, split_angle=34.0,
    )
    H.add_cabin_interior(y_seat=1.42, z_floor=0.68, half_w=0.64, tandem=False, parent=fus)

    # Crisp 3D structural window frames, windscreen wipers, door handles, sliding door track & nose light bar
    H.add_box_polyline("H135_CenterPost", [(0.0, 2.85, 1.24), (0.0, 2.38, 1.74), (0.0, 1.54, 2.25)], 0.016, mat=mat_dark, parent=fus)
    H.add_box_polyline("H135_ClamshellSeam", [(0.0, -2.08, 1.18), (0.0, -1.96, 1.72), (0.0, -1.86, 2.15)], 0.014, mat=mat_dark, parent=fus)
    for sd in (-1.0, 1.0):
        # Windscreen wipers
        H.add_box(f"H135_Wiper_{sd}", 0.014, 0.42, 0.014, loc=(sd * 0.24, 2.55, 1.58), rot=(0.76, 0, -sd * 0.16), mat=mat_dark, parent=fus)
        # Door pillars (A, B, C) & handles
        for yp in (1.50, 0.66, -0.64):
            hw = 0.74 if yp > 0 else 0.78
            H.add_box_polyline(f"H135_Pillar_{sd}_{yp:.2f}", [(sd * hw, yp, 0.90), (sd * hw, yp, 1.72), (sd * hw * 0.62, yp, 2.26)], 0.014, mat=mat_dark, parent=fus)
        H.add_box(f"H135_HandleF_{sd}", 0.03, 0.14, 0.035, loc=(sd * 0.78, 0.78, 1.22), mat=mat_steel, parent=fus)
        H.add_box(f"H135_HandleS_{sd}", 0.03, 0.14, 0.035, loc=(sd * 0.80, 0.45, 1.22), mat=mat_steel, parent=fus)
        # Sliding door rail with aft bumper stop
        H.add_box_polyline(f"H135_DoorRail_{sd}", [(sd * 0.79, -1.48, 1.38), (sd * 0.80, -0.52, 1.38)], 0.016, mat=mat_steel, parent=fus)
        # Dual nose LED landing lights
        H.add_cylinder(f"H135_NoseLamp_{sd}", 0.052, 0.055, 0.05, 16, loc=(sd * 0.14, 3.09, 1.06), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=fus)

    # 2. CRISP FACETED TWIN-ENGINE COWLING DECK (Safran Arrius 2B2+ nacelles with recessed louvers & exhausts!)
    cowl_st = [
        (-2.22, [(0.0, 2.50), (0.20, 2.48), (0.28, 2.28), (0.22, 2.10), (0.0, 2.10)]),
        (-1.45, [(0.0, 2.90), (0.42, 2.88), (0.58, 2.58), (0.52, 2.26), (0.0, 2.26)]),
        (-0.55, [(0.0, 3.02), (0.48, 3.00), (0.66, 2.66), (0.60, 2.34), (0.0, 2.34)]),
        (0.38,  [(0.0, 2.96), (0.44, 2.94), (0.58, 2.62), (0.52, 2.34), (0.0, 2.34)]),
        (1.08,  [(0.0, 2.68), (0.26, 2.66), (0.36, 2.44), (0.30, 2.26), (0.0, 2.26)]),
        (1.38,  [(0.0, 2.40), (0.10, 2.38), (0.14, 2.32), (0.10, 2.28), (0.0, 2.28)]),
    ]
    H.loft_faceted("H135_EngineDeck", cowl_st, mat=mat_red, parent=fus, bevel_width=0.014, split_angle=22.0)

    for sd in (-1.0, 1.0):
        # Angular engine intake housings + recessed dark ducts + side louver vents + exhaust nozzles
        H.add_box(f"H135_IntakeBox_{sd}", 0.24, 0.44, 0.26, loc=(sd * 0.34, 0.72, 2.66), mat=mat_navy, parent=fus, bevel=0.015)
        H.add_cylinder(f"H135_Intake_{sd}", 0.14, 0.15, 0.14, 18, loc=(sd * 0.34, 0.94, 2.66), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=fus)
        H.add_louver_panel(f"H135_EngVent_{sd}", 0.24, 0.62, 0.03, 6, loc=(sd * 0.63, -0.58, 2.62), rot=(0, sd * math.pi / 2, 0), mat_frame=mat_red, mat_dark=mat_dark, parent=fus)
        H.add_cylinder(f"H135_Exhaust_{sd}", 0.13, 0.15, 0.54, 18, loc=(sd * 0.34, -1.86, 2.54), rot=(math.pi / 2 - 0.12, 0, sd * 0.14), mat=mat_exh, parent=fus)
        H.add_cylinder(f"H135_ExhaustIn_{sd}", 0.105, 0.105, 0.56, 16, loc=(sd * 0.34, -1.88, 2.54), rot=(math.pi / 2 - 0.12, 0, sd * 0.14), mat=mat_dark, parent=fus)
        H.add_cylinder(f"H135_Pitot_{sd}", 0.010, 0.014, 0.34, 8, loc=(sd * 0.28, 3.12, 1.18), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=fus)

    # 3. High-mounted faceted-spine tailboom (y = -1.75 to -5.85)
    boom_st = [
        (-5.85, [(0.0, 2.02), (0.11, 2.00), (0.16, 1.84), (0.11, 1.68), (0.0, 1.66)]),
        (-3.80, [(0.0, 2.16), (0.18, 2.14), (0.26, 1.88), (0.18, 1.64), (0.0, 1.62)]),
        (-1.75, [(0.0, 2.36), (0.26, 2.34), (0.37, 1.96), (0.26, 1.58), (0.0, 1.56)]),
    ]
    H.loft_faceted("H135_TailBoom", boom_st, mat=mat_white, parent=fus, bevel_width=0.010, split_angle=24.0)
    spine_st = [
        (-5.65, [(0.0, 2.14), (0.07, 2.12), (0.08, 2.00), (0.0, 2.00)]),
        (-1.85, [(0.0, 2.48), (0.10, 2.46), (0.12, 2.34), (0.0, 2.34)]),
    ]
    H.loft_faceted("H135_DriveSpine", spine_st, mat=mat_navy, parent=fus, split_angle=24.0)

    # 4. Mid-boom horizontal stabilizer with vertical endplates
    H.add_airfoil_fin("H135_HStab_R", (0.18, -4.35, 1.84), 0.48, (1.18, -4.52, 1.84), 0.36, thickness=0.11, axis='Z', mat=mat_red, parent=fus)
    H.add_airfoil_fin("H135_HStab_L", (-0.18, -4.35, 1.84), 0.48, (-1.18, -4.52, 1.84), 0.36, thickness=0.11, axis='Z', mat=mat_red, parent=fus)
    for sd in (-1.0, 1.0):
        H.add_airfoil_fin(f"H135_Endplate_{sd}", (sd * 1.18, -4.46, 1.56), 0.40, (sd * 1.18, -4.64, 2.16), 0.30, thickness=0.09, axis='X', mat=mat_red, parent=fus)

    # 5. Signature Fenestron shrouded duct + canted upper swept fin + lower tail bumper
    fen_y, fen_z = -6.22, 1.92
    build_fenestron_shroud(fen_y, fen_z, r_inner=0.52, r_outer=0.72, thickness=0.28, mat_body=mat_red, mat_inner=mat_dark, parent=fus)
    H.add_airfoil_fin("H135_UpperFin", (0.0, -5.78, 2.48), 0.72, (0.0, -6.72, 3.55), 0.40, thickness=0.12, axis='X', mat=mat_red, parent=fus)
    H.add_airfoil_fin("H135_LowerFin", (0.0, -5.82, 1.34), 0.56, (0.0, -6.18, 0.92), 0.26, thickness=0.11, axis='X', mat=mat_navy, parent=fus)
    H.add_tube("H135_TailSkid", [(0.0, -5.95, 0.96), (0.0, -6.18, 0.82), (0.0, -6.50, 0.92)], 0.020, 8, mat=mat_steel, parent=fus)

    # Wire-strike cutters & UHF blade antenna
    H.add_wire_cutter("H135_WSPS_Top", loc=(0.0, 1.65, 2.28), top=True, mat=mat_dark, parent=fus)
    H.add_wire_cutter("H135_WSPS_Bot", loc=(0.0, 2.25, 0.68), top=False, mat=mat_dark, parent=fus)
    H.add_wedge("H135_UHF", 0.018, 0.20, 0.28, taper_x=0.5, taper_z=0.5, loc=(0.0, -3.20, 2.38), rot=(-0.20, 0, 0), mat=mat_dark, parent=fus)

    # 6. Detailed HEMS skids with wear shoes, steps, cuffs & bear-paw pads!
    H.build_skids(
        half_track=1.15, y_front=2.15, y_rear=-1.85, skid_r=0.052,
        strut_top_z=0.72, y_strut_f=1.18, y_strut_r=-0.92, top_half_w=0.68,
        mat_skid=mat_dark, mat_step=mat_steel, bear_paws=True,
    )

    # 7. Detailed 4-Blade Bearingless Main Rotor & 10-Blade Fenestron Fan!
    H.build_main_rotor(
        hub_loc=(0.0, 0.0, 3.46), n_blades=4, radius=5.20, chord=0.27,
        hub_r=0.22, mast_h=0.46, mat_metal=mat_steel, mat_dark=mat_dark,
        blade_color=(0.15, 0.16, 0.18), tip_color=(0.94, 0.85, 0.15), stripe_color=(0.82, 0.12, 0.10),
        sweep_tip=True, beanie_color=(0.14, 0.15, 0.17),
    )
    H.build_tail_rotor(
        hub_loc=(0.0, fen_y, fen_z), n_blades=10, radius=0.50, chord=0.065,
        fenestron=True, mat_metal=mat_steel, mat_dark=mat_dark,
        blade_color=(0.18, 0.19, 0.21), stripe_color=(0.85, 0.85, 0.85),
    )

    H.export_glb(out_path)


if __name__ == "__main__":
    repo_root = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
    build(os.path.join(repo_root, "native", "models", "h135.glb"))
