"""Builds the Mil Mi-24V Hind (.glb) in Blender 4.2 LTS.

Real-world dimensions & visual hallmarks:
  - Fuselage length: ~17.51 m (nose y=+7.15 to tail fin aft y=-10.35)
  - Overall height:  ~4.35 m (rotor hub z=4.15 m)
  - Main rotor dia:  17.30 m (R = 8.65 m), 5-blade articulated, CW
  - Tail rotor dia:  3.91 m (R = 1.95 m), 3-blade on left (-X) side
  - Stub wingspan:   6.66 m (-12 deg anhedral droop), 6 pylons (B-8V20 rocket pods + wingtip Shturm ATGMs)
  - Iconic stepped tandem double-bubble cockpits, Yak-B 12.7mm chin Gatling turret, twin FOD intakes,
    retractable tricycle landing gear (GearNose, GearLeft, GearRight), green/brown camo over sky-blue belly.
"""

import math
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import heli_lib as H


def build_rocket_pod(name, loc, mat_body, mat_dark, parent):
    """B-8V20 80mm unguided rocket pod (cylindrical pod with conical nose cap & dark recessed face)."""
    g = H.make_empty(name, loc=loc, parent=parent)
    H.add_cylinder(name + "_Cyl", 0.23, 0.23, 1.85, 18, rot=(math.pi / 2, 0, 0), mat=mat_body, parent=g)
    H.add_cylinder(name + "_ConeF", 0.14, 0.23, 0.32, 18, loc=(0, 1.08, 0), rot=(math.pi / 2, 0, 0), mat=mat_body, parent=g)
    H.add_cylinder(name + "_FaceF", 0.13, 0.13, 0.04, 16, loc=(0, 1.24, 0), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=g)
    H.add_cylinder(name + "_ConeR", 0.23, 0.16, 0.26, 18, loc=(0, -1.05, 0), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=g)
    return g


def build_atgm_pair(name, loc, mat_tube, mat_dark, parent):
    """Dual 9M114 Shturm / 9M120 Ataka ATGM launch tubes."""
    g = H.make_empty(name, loc=loc, parent=parent)
    H.add_box(name + "_Rack", 0.34, 0.85, 0.06, loc=(0, 0, 0.05), mat=mat_dark, parent=g)
    for dx in (-0.11, 0.11):
        H.add_cylinder(name + f"_Tube_{dx}", 0.072, 0.072, 1.85, 14, loc=(dx, 0, -0.05), rot=(math.pi / 2, 0, 0), mat=mat_tube, parent=g)
        H.add_cylinder(name + f"_Cap_{dx}", 0.074, 0.074, 0.06, 14, loc=(dx, 0.94, -0.05), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=g)
    return g


def build(out_path: str) -> None:
    H.reset_scene()

    # Classic Soviet/Russian Hind tactical camouflage: olive-drab & dark earth over pale sky-blue underside
    liv_np = H.paint_camo_livery(
        w=1024, h=512,
        base_rgb=(0.31, 0.37, 0.26),
        patch_rgb=(0.37, 0.31, 0.22),
        belly_rgb=(0.56, 0.66, 0.72),
        seed=24,
    )
    mat_camo = H.make_textured_mat("Mi24_Camo", liv_np, roughness=0.58, metallic=0.06, coat=0.08)
    mat_green = H.make_mat("Mi24_Green", color=(0.31, 0.37, 0.26), roughness=0.58, metallic=0.06)
    mat_earth = H.make_mat("Mi24_Earth", color=(0.36, 0.30, 0.22), roughness=0.60, metallic=0.06)
    mat_glass = H.make_mat("Mi24_Glass", color=(0.14, 0.24, 0.26), roughness=0.04, metallic=0.25, alpha=0.38)
    mat_steel = H.make_mat("Mi24_Steel", color=(0.46, 0.49, 0.52), roughness=0.42, metallic=0.80)
    mat_dark = H.make_mat("Mi24_Dark", color=(0.12, 0.13, 0.14), roughness=0.58, metallic=0.35)
    mat_soot = H.make_mat("Mi24_Soot", color=(0.18, 0.18, 0.19), roughness=0.72, metallic=0.45)
    mat_pod = H.make_mat("Mi24_Pod", color=(0.48, 0.50, 0.52), roughness=0.45, metallic=0.62)

    fus = H.make_empty("Fuselage")

    # 1. Iconic Hind armored fuselage with stepped tandem nose & spacious troop bay (y = +7.10 to -2.60)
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
    H.loft_fuselage("Mi24_MainHull", fus_stations, n_len=84, n_rad=44, nx=3.2, nt=2.6, nb=3.8, cf=0.42, mat_body=mat_camo, parent=fus)

    # 2. Iconic Stepped Double-Bubble Tandem Canopies (Gunner forward lower + Pilot aft higher!)
    # Front gunner bubble canopy (y = +4.55 to +6.55)
    gunner_st = [
        (4.50, 0.58, 2.66, 2.12),
        (5.10, 0.62, 2.70, 2.02),
        (5.80, 0.56, 2.52, 1.90),
        (6.35, 0.40, 2.16, 1.70),
        (6.60, 0.14, 1.78, 1.64),
    ]
    H.loft_fuselage("Mi24_GunnerCanopyGlass", gunner_st, n_len=28, n_rad=28, nx=2.2, nt=2.0, nb=2.5, cf=0.30, mat_body=mat_glass, parent=fus)
    # Rear pilot bubble canopy (stepped up 0.55m higher! y = +2.45 to +4.65)
    pilot_st = [
        (2.40, 0.66, 3.22, 2.48),
        (3.05, 0.68, 3.28, 2.44),
        (3.85, 0.64, 3.20, 2.38),
        (4.42, 0.54, 2.90, 2.30),
        (4.68, 0.20, 2.58, 2.32),
    ]
    H.loft_fuselage("Mi24_PilotCanopyGlass", pilot_st, n_len=28, n_rad=28, nx=2.2, nt=2.0, nb=2.5, cf=0.30, mat_body=mat_glass, parent=fus)

    # Canopy armored frames / bows (placed clear of pilot eye at y=3.45!)
    for y_bow, hw, zt in ((6.25, 0.42, 2.22), (5.45, 0.60, 2.68), (4.55, 0.60, 2.68), (4.30, 0.58, 2.96), (2.70, 0.68, 3.26)):
        pts = [(math.cos(a) * hw, y_bow, zt - 0.56 + math.sin(a) * 0.56) for a in [i * math.pi / 12.0 for i in range(13)]]
        H.add_tube(f"CanopyBow_{y_bow:.2f}", pts, 0.026, 8, mat=mat_green, parent=fus)

    # Tandem cockpit interiors (low enough not to obscure pilot camera at z=2.96)
    H.add_cabin_interior(y_seat=3.30, z_floor=1.80, half_w=0.45, tandem=True, parent=fus)

    # 3. Twin TV3-117V Turboshaft Upper Cowling + Twin FOD Dust Deflector Intakes + Oil Cooler Intake
    eng_st = [
        (-2.55, 0.24, 3.10, 2.75),
        (-1.60, 0.78, 3.55, 2.86),
        (-0.20, 0.90, 3.74, 2.88),
        (1.30,  0.88, 3.70, 2.88),
        (2.35,  0.74, 3.48, 2.84),
        (2.70,  0.12, 3.15, 2.90),
    ]
    H.loft_fuselage("Mi24_EngineDeck", eng_st, n_len=44, n_rad=36, nx=3.0, nt=2.5, nb=3.5, cf=0.35, mat_body=mat_camo, parent=fus)

    for sd in (-1.0, 1.0):
        # Iconic twin circular intakes with domed FOD dust separators
        H.add_cylinder(f"Mi24_IntakeRing_{sd}", 0.34, 0.36, 0.26, 24, loc=(sd * 0.44, 2.55, 3.24), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=fus)
        H.add_sphere(f"Mi24_FODDome_{sd}", 0.32, 20, 10, scale=(1.0, 0.65, 1.0), loc=(sd * 0.44, 2.72, 3.24), mat=mat_earth, parent=fus)
        # Side exhaust ducts + EVU IR suppressor boxes
        H.add_cylinder(f"Mi24_Exhaust_{sd}", 0.20, 0.22, 0.65, 18, loc=(sd * 0.96, 0.40, 3.18), rot=(0, math.pi / 2 - sd * 0.25, -sd * 0.45), mat=mat_soot, parent=fus)
        H.add_box(f"Mi24_EVU_{sd}", 0.34, 1.15, 0.40, loc=(sd * 1.02, -0.05, 3.12), mat=mat_soot, parent=fus, bevel=0.04)
        # Cabin side troop portholes
        for yp in (-0.95, 0.05, 1.05):
            H.add_cylinder(f"Mi24_Port_{sd}_{yp:.1f}", 0.20, 0.20, 0.06, 16, loc=(sd * 0.97, yp, 1.95), rot=(0, math.pi / 2, 0), mat=mat_dark, parent=fus)
    # Oil-cooler intake scoop aft of main rotor mast
    H.add_box("Mi24_OilCooler", 0.56, 0.85, 0.42, loc=(0.0, -1.25, 3.68), mat=mat_green, parent=fus, bevel=0.04)

    # 4. Nose Armament (Yak-B 12.7mm 4-barrel chin Gatling turret) & Raduga-Sh / Optics Chin Pods
    H.add_sphere("Mi24_ChinTurret", 0.24, 18, 12, loc=(0.0, 6.72, 1.12), mat=mat_dark, parent=fus)
    for k in range(4):
        a = k * math.pi / 2.0
        H.add_cylinder(f"Mi24_GatlingBarrel_{k}", 0.016, 0.016, 1.05, 8, loc=(math.cos(a) * 0.042, 7.28, 1.10 + math.sin(a) * 0.042), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=fus)
    # Raduga-Sh & optics pods under chin + iconic angled nose air-data pitot boom
    H.add_sphere("Mi24_RadugaPod", 0.22, 16, 10, scale=(0.85, 1.45, 0.85), loc=(0.36, 6.08, 1.16), mat=mat_dark, parent=fus)
    H.add_sphere("Mi24_OpticsPod", 0.18, 16, 10, scale=(0.85, 1.35, 0.85), loc=(-0.36, 6.18, 1.18), mat=mat_dark, parent=fus)
    H.add_cylinder("Mi24_AirDataBoom", 0.014, 0.022, 1.45, 8, loc=(0.38, 7.25, 1.62), rot=(math.pi / 2 + 0.05, 0, -0.05), mat=mat_steel, parent=fus)

    # 5. Long Anhedral Stub Wings (wingspan 6.66m -> +/-3.33m, -12 deg droop!) + 6 Pylons + Rocket Pods & Shturm ATGMs
    for sd in (-1.0, 1.0):
        H.add_airfoil_fin(
            f"Mi24_StubWing_{sd}",
            (sd * 0.92, 0.85, 2.38), 1.75,
            (sd * 3.30, 0.32, 1.88), 1.15,
            thickness=0.12, axis='Z', mat=mat_green, parent=fus,
        )
        # Wingtip downward endplate rack
        H.add_box(f"Mi24_WingTipPlate_{sd}", 0.08, 1.18, 0.36, loc=(sd * 3.32, -0.22, 1.86), mat=mat_earth, parent=fus)
        # Inner pylon + Mid pylon: B-8V20 80mm rocket pods
        for idx, (xp, zp) in enumerate(((1.68, 2.04), (2.48, 1.86))):
            H.add_box(f"Mi24_Pylon_{sd}_{idx}", 0.10, 0.95, 0.34, loc=(sd * xp, -0.05, zp), mat=mat_dark, parent=fus)
            build_rocket_pod(f"Mi24_B8Pod_{sd}_{idx}", (sd * xp, -0.02, zp - 0.34), mat_pod, mat_dark, parent=fus)
        # Wingtip outer dual 9M114 Shturm ATGM tubes
        build_atgm_pair(f"Mi24_Shturm_{sd}", (sd * 3.36, -0.08, 1.66), mat_green, mat_dark, parent=fus)

    # 6. Tapered Tail Boom + Tall Swept Fin + Horizontal Stabilizer + Tail Skid
    boom_st = [
        (-9.65, 0.24, 2.68, 2.18),
        (-6.00, 0.40, 2.74, 1.96),
        (-2.45, 0.56, 2.82, 1.62),
    ]
    H.loft_fuselage("Mi24_TailBoom", boom_st, n_len=44, n_rad=32, nx=2.2, nt=2.1, nb=2.2, cf=0.5, mat_body=mat_camo, parent=fus)

    # Tall swept vertical fin (iconic Hind tail profile)
    H.add_airfoil_fin("Mi24_VertFin", (0.0, -8.85, 2.42), 1.35, (0.0, -10.15, 4.48), 0.72, thickness=0.14, axis='X', mat=mat_green, parent=fus)
    # Mid-boom horizontal stabilizer
    H.add_airfoil_fin("Mi24_HStab_R", (0.28, -7.85, 2.38), 0.85, (1.72, -8.10, 2.38), 0.55, thickness=0.11, axis='Z', mat=mat_earth, parent=fus)
    H.add_airfoil_fin("Mi24_HStab_L", (-0.28, -7.85, 2.38), 0.85, (-1.72, -8.10, 2.38), 0.55, thickness=0.11, axis='Z', mat=mat_earth, parent=fus)
    H.add_tube("Mi24_TailSkid", [(0.0, -8.90, 2.18), (0.0, -9.35, 1.38), (0.0, -9.85, 1.48)], 0.042, 8, mat=mat_steel, parent=fus)

    # 7. Retractable Tricycle Landing Gear (named GearNose, GearLeft, GearRight for GlbHeli retraction!)
    gear_nose = H.make_empty("GearNose", loc=(0.0, 4.45, 0.92))
    H.add_cylinder("NoseOleo", 0.065, 0.055, 0.72, 14, loc=(0.0, 0.0, -0.34), mat=mat_steel, parent=gear_nose)
    for dx in (-0.15, 0.15):
        H.build_wheel(f"NoseWheel_{dx}", 0.24, 0.11, (dx, 0.0, -0.68), parent=gear_nose)

    for tag, sd in (("GearLeft", -1.0), ("GearRight", 1.0)):
        gl = H.make_empty(tag, loc=(sd * 1.12, -0.45, 1.15))
        H.add_tube(tag + "_Strut", [(0.0, 0.0, 0.0), (sd * 0.42, 0.0, -0.78)], 0.065, 12, mat=mat_steel, parent=gl)
        H.add_tube(tag + "_Drag", [(0.0, 0.35, -0.10), (sd * 0.42, 0.0, -0.78)], 0.042, 10, mat=mat_dark, parent=gl)
        H.build_wheel(tag + "_Wheel", 0.37, 0.22, (sd * 0.52, 0.0, -0.78), parent=gl)

    # 8. 5-Blade Main Rotor (R=8.65m, hub z=4.15m) & 3-Blade Tail Rotor (R=1.95m, left side)
    H.build_main_rotor(
        hub_loc=(0.0, 0.15, 4.15), n_blades=5, radius=8.65, chord=0.56,
        hub_r=0.38, mast_h=0.62, mat_metal=mat_steel, mat_dark=mat_dark,
        blade_color=(0.24, 0.26, 0.25), tip_color=(0.90, 0.85, 0.20), stripe_color=(0.78, 0.14, 0.10),
    )
    H.build_tail_rotor(
        hub_loc=(-0.44, -9.95, 4.22), n_blades=3, radius=1.95, chord=0.26,
        mat_metal=mat_steel, blade_color=(0.24, 0.26, 0.25), stripe_color=(0.82, 0.16, 0.10),
    )

    H.export_glb(out_path)


if __name__ == "__main__":
    repo_root = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
    build(os.path.join(repo_root, "native", "models", "mi24.glb"))
