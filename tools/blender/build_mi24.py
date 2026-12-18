"""Builds a crisp, hard-surface faceted Mil Mi-24V Hind (.glb) in Blender 4.2 LTS.

True-to-life brutalist Soviet gunship geometry:
  - Flat-sided multi-chine armored troop hull with recessed framed square portholes & split cargo door trim
  - Authentic flat-armored-windscreen stepped tandem double-canopy with heavy mullions, wipers & roof periscope
  - Boxy twin TV3-117V engine doghouse with twin FOD dust-separator domes, side louvers, EVU ducts & oil-cooler scoop
  - Detailed Yak-B 12.7mm 4-barrel chin Gatling turret, Raduga-Sh & optics chin pods, angled air-data pitot boom
  - 6.66 m anhedral stub wings with 4 detailed B-8V20 20-tube rocket pods & wingtip dual 9M114 Shturm ATGM racks
  - Faceted tailboom with driveshaft spine, ASO-2V chaff/flare dispensers, towel-bar antenna & tall swept fin
  - Detailed retractable tricycle gear (GearNose, GearLeft, GearRight) with chrome oleo struts & scissor torque links
  - Detailed 5-blade articulated main rotor + port-side 3-blade tail rotor
"""

import math
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import heli_lib as H


def build_hind_core(
    prefix: str,
    mat_camo,
    mat_main,
    mat_accent,
    mat_glass,
    mat_steel,
    mat_dark,
    mat_soot,
    mat_lens,
    fus,
) -> None:
    """Shared hard-surface faceted armored Hind hull, stepped double-canopy, and engine doghouse."""
    # 1. Brutalist flat-sided multi-chine armored Hind fuselage (y = -2.65 to +7.18)
    hull_st = [
        (-2.65, [(0.0, 2.74), (0.38, 2.70), (0.54, 2.30), (0.48, 1.80), (0.32, 1.66), (0.0, 1.64)]),
        (-1.95, [(0.0, 2.86), (0.64, 2.82), (0.88, 2.36), (0.86, 1.38), (0.62, 1.14), (0.0, 1.12)]),
        (-0.95, [(0.0, 2.94), (0.74, 2.90), (0.98, 2.38), (0.98, 1.20), (0.74, 0.90), (0.0, 0.86)]),
        (0.65,  [(0.0, 2.96), (0.76, 2.92), (1.00, 2.40), (1.00, 1.18), (0.76, 0.88), (0.0, 0.86)]),
        (2.05,  [(0.0, 2.90), (0.72, 2.86), (0.96, 2.34), (0.94, 1.18), (0.70, 0.88), (0.0, 0.86)]),
        # Cockpit sill steps cleanly below pilot & gunner canopies!
        (2.55,  [(0.0, 2.48), (0.64, 2.48), (0.84, 2.24), (0.84, 1.24), (0.62, 0.92), (0.0, 0.90)]),
        (3.90,  [(0.0, 2.42), (0.58, 2.42), (0.74, 2.18), (0.74, 1.28), (0.54, 0.96), (0.0, 0.94)]),
        (4.85,  [(0.0, 2.12), (0.54, 2.12), (0.68, 1.92), (0.66, 1.32), (0.48, 1.02), (0.0, 1.00)]),
        (5.90,  [(0.0, 1.94), (0.44, 1.94), (0.58, 1.74), (0.56, 1.36), (0.40, 1.10), (0.0, 1.08)]),
        (6.56,  [(0.0, 1.74), (0.36, 1.72), (0.46, 1.56), (0.43, 1.34), (0.30, 1.18), (0.0, 1.16)]),
        (6.70,  [(0.0, 1.70), (0.34, 1.68), (0.44, 1.52), (0.40, 1.34), (0.28, 1.20), (0.0, 1.18)]),
        (7.16,  [(0.0, 1.46), (0.18, 1.44), (0.22, 1.36), (0.18, 1.30), (0.12, 1.26), (0.0, 1.26)]),
    ]
    H.loft_faceted(prefix + "_MainHull", hull_st, mat=mat_camo, parent=fus, bevel_width=0.014, split_angle=22.0, open_top_y=(2.52, 6.58))

    # Armored troop-cabin rectangular recessed windows, split clamshell door trim & step rails
    for sd in (-1.0, 1.0):
        # Upper/lower cargo door rub-rails & boarding step
        H.add_box(f"{prefix}_DoorRail_{sd}", 0.04, 1.65, 0.05, loc=(sd * 1.00, 0.20, 1.56), mat=mat_main, parent=fus)
        H.add_box(f"{prefix}_TroopStep_{sd}", 0.14, 0.72, 0.035, loc=(sd * 0.96, 0.25, 1.08), mat=mat_dark, parent=fus)
        for yp in (-0.85, 0.15, 1.15):
            # Armored rectangular troop window frame + recessed dark glass
            H.add_box(f"{prefix}_WinFrame_{sd}_{yp:.1f}", 0.05, 0.42, 0.34, loc=(sd * 0.99, yp, 1.96), mat=mat_accent, parent=fus)
            H.add_box(f"{prefix}_WinPane_{sd}_{yp:.1f}", 0.06, 0.34, 0.26, loc=(sd * 0.995, yp, 1.96), mat=mat_dark, parent=fus)

    # 2. STEPPED FACETED DOUBLE-CANOPY GREENHOUSE (Flat armored windscreens + multi-pane bubble doors!)
    # Front gunner cockpit (y = 4.50 to 6.56)
    gunner_st = [
        (4.52, [(0.0, 2.66), (0.36, 2.64), (0.58, 2.40), (0.64, 2.10)]),
        (5.55, [(0.0, 2.62), (0.34, 2.60), (0.56, 2.36), (0.60, 1.96)]),
        (6.28, [(0.0, 2.22), (0.28, 2.20), (0.44, 2.02), (0.48, 1.76)]),
        (6.60, [(0.0, 1.76), (0.20, 1.76), (0.32, 1.70), (0.36, 1.66)]),
    ]
    H.build_faceted_canopy(
        prefix + "_Gunner", gunner_st, mat_glass=mat_glass, mat_frame=mat_main,
        frame_r=0.022, parent=fus, add_center_post=False, solid_roof_mat=mat_main,
    )
    # Rear pilot raised cockpit (y = 2.42 to 4.66)
    pilot_st = [
        (2.42, [(0.0, 3.28), (0.40, 3.26), (0.66, 2.96), (0.72, 2.44)]),
        (3.85, [(0.0, 3.24), (0.38, 3.22), (0.62, 2.92), (0.68, 2.40)]),
        (4.36, [(0.0, 2.92), (0.34, 2.90), (0.54, 2.70), (0.60, 2.34)]),
        (4.66, [(0.0, 2.52), (0.28, 2.52), (0.44, 2.46), (0.50, 2.32)]),
    ]
    H.build_faceted_canopy(
        prefix + "_Pilot", pilot_st, mat_glass=mat_glass, mat_frame=mat_main,
        frame_r=0.024, parent=fus,
        skip_frame_stations=(1,),  # crystal-clear pilot view at y=3.45!
        add_center_post=False,
        solid_roof_mat=mat_main,
    )
    # Armored windscreen wipers & pilot periscope mirror housing
    H.add_box(prefix + "_WiperG", 0.016, 0.36, 0.016, loc=(0.06, 6.44, 1.98), rot=(0.82, 0, -0.15), mat=mat_dark, parent=fus)
    H.add_box(prefix + "_WiperP", 0.016, 0.38, 0.016, loc=(0.06, 4.50, 2.72), rot=(0.78, 0, -0.15), mat=mat_dark, parent=fus)
    H.add_box(prefix + "_Periscope", 0.14, 0.22, 0.14, loc=(0.34, 3.85, 3.28), mat=mat_dark, parent=fus, bevel=0.01)

    H.add_cabin_interior(y_seat=3.30, z_floor=1.78, half_w=0.48, tandem=True, parent=fus)

    # 3. BOXY ARMORED ENGINE DOGHOUSE + TWIN FOD DUST SEPARATORS + LOUVERS + OIL COOLER SCOOP!
    eng_st = [
        (-2.55, [(0.0, 3.12), (0.28, 3.10), (0.38, 2.90), (0.30, 2.74), (0.0, 2.74)]),
        (-1.60, [(0.0, 3.58), (0.60, 3.54), (0.84, 3.22), (0.76, 2.86), (0.0, 2.86)]),
        (-0.15, [(0.0, 3.76), (0.70, 3.72), (0.96, 3.34), (0.88, 2.88), (0.0, 2.88)]),
        (1.35,  [(0.0, 3.72), (0.68, 3.68), (0.94, 3.30), (0.86, 2.88), (0.0, 2.88)]),
        (2.38,  [(0.0, 3.50), (0.58, 3.46), (0.80, 3.16), (0.72, 2.84), (0.0, 2.84)]),
        (2.68,  [(0.0, 3.22), (0.48, 3.20), (0.60, 3.04), (0.52, 2.88), (0.0, 2.88)]),
    ]
    H.loft_faceted(prefix + "_EngineDeck", eng_st, mat=mat_camo, parent=fus, bevel_width=0.014, split_angle=22.0)

    for sd in (-1.0, 1.0):
        # Twin circular intake collars + recessed black duct + domed PZU FOD dust deflectors!
        H.add_cylinder(f"{prefix}_IntakeCollar_{sd}", 0.35, 0.37, 0.28, 22, loc=(sd * 0.44, 2.54, 3.24), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=fus)
        H.add_cylinder(f"{prefix}_IntakeHole_{sd}", 0.30, 0.30, 0.08, 20, loc=(sd * 0.44, 2.66, 3.24), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=fus)
        H.add_sphere(f"{prefix}_FODDome_{sd}", 0.31, 20, 10, scale=(1.0, 0.62, 1.0), loc=(sd * 0.44, 2.74, 3.24), mat=mat_accent, parent=fus)
        # Side engine access louvers
        H.add_louver_panel(f"{prefix}_EngVent_{sd}", 0.32, 0.78, 0.035, 7, loc=(sd * 0.94, 1.45, 3.26), rot=(0, sd * math.pi / 2, 0), mat_frame=mat_main, mat_dark=mat_dark, parent=fus)

    # Boxy oil-cooler intake scoop aft of main rotor mast with recessed front grille
    H.add_box(prefix + "_OilCooler", 0.62, 0.94, 0.44, loc=(0.0, -1.25, 3.72), mat=mat_main, parent=fus, bevel=0.02)
    H.add_box(prefix + "_OilGrille", 0.50, 0.06, 0.32, loc=(0.0, -0.78, 3.72), mat=mat_dark, parent=fus)

    # Faceted Hind tailboom + driveshaft spine + ASO-2V chaff dispensers + towel-bar antenna + fin
    boom_st = [
        (-9.68, [(0.0, 2.68), (0.17, 2.66), (0.25, 2.42), (0.18, 2.20), (0.0, 2.18)]),
        (-6.00, [(0.0, 2.74), (0.28, 2.72), (0.42, 2.34), (0.30, 1.98), (0.0, 1.96)]),
        (-2.45, [(0.0, 2.82), (0.40, 2.78), (0.58, 2.24), (0.44, 1.66), (0.0, 1.62)]),
    ]
    H.loft_faceted(prefix + "_TailBoom", boom_st, mat=mat_camo, parent=fus, bevel_width=0.010, split_angle=22.0)
    spine_st = [
        (-9.20, [(0.0, 2.84), (0.10, 2.82), (0.12, 2.66), (0.0, 2.66)]),
        (-2.55, [(0.0, 3.00), (0.14, 2.98), (0.16, 2.80), (0.0, 2.80)]),
    ]
    H.loft_faceted(prefix + "_DriveSpine", spine_st, mat=mat_accent, parent=fus, split_angle=22.0)

    # Iconic triple ASO-2V flare racks mounted on lower rear tailboom sides
    for sd in (-1.0, 1.0):
        H.add_chaff_dispenser(f"{prefix}_ASO2V_{sd}", loc=(sd * 0.46, -4.15, 2.18), rot=(0, 0, 0 if sd > 0 else math.pi), mat_box=mat_accent, mat_dark=mat_dark, parent=fus)
    H.add_towelbar_antenna(prefix + "_HFAnt", y0=-7.30, y1=-3.80, x=0.40, z=2.45, stand_off=0.14, mat=mat_dark, parent=fus)

    H.add_airfoil_fin(prefix + "_VertFin", (0.0, -8.85, 2.42), 1.38, (0.0, -10.15, 4.48), 0.74, thickness=0.14, axis='X', mat=mat_main, parent=fus)
    H.add_airfoil_fin(prefix + "_HStab_R", (0.28, -7.85, 2.38), 0.88, (1.72, -8.10, 2.38), 0.56, thickness=0.11, axis='Z', mat=mat_accent, parent=fus)
    H.add_airfoil_fin(prefix + "_HStab_L", (-0.28, -7.85, 2.38), 0.88, (-1.72, -8.10, 2.38), 0.56, thickness=0.11, axis='Z', mat=mat_accent, parent=fus)
    H.add_tube(prefix + "_TailSkid", [(0.0, -8.90, 2.18), (0.0, -9.35, 1.38), (0.0, -9.85, 1.48)], 0.042, 8, mat=mat_steel, parent=fus)


def build(out_path: str) -> None:
    H.reset_scene()

    # Classic Soviet/Russian Hind tactical camouflage (2048x1024 + tangent normal map)
    liv_np, nrm_np = H.paint_camo_livery(
        w=2048, h=1024,
        base_rgb=(0.31, 0.37, 0.26),
        patch_rgb=(0.37, 0.31, 0.22),
        belly_rgb=(0.56, 0.66, 0.72),
        seed=24,
        return_normal=True,
    )
    mat_camo = H.make_textured_mat("Mi24_Camo", liv_np, roughness=0.58, metallic=0.08, coat=0.06, normal_np=nrm_np, normal_strength=0.60)
    mat_green = H.make_mat("Mi24_Green", color=(0.31, 0.37, 0.26), roughness=0.58, metallic=0.08)
    mat_earth = H.make_mat("Mi24_Earth", color=(0.36, 0.30, 0.22), roughness=0.60, metallic=0.08)
    mat_glass = H.make_mat("Mi24_Glass", color=(0.14, 0.24, 0.26), roughness=0.04, metallic=0.25, alpha=0.34)
    mat_steel = H.make_mat("Mi24_Steel", color=(0.48, 0.51, 0.55), roughness=0.36, metallic=0.84)
    mat_chrome = H.make_mat("Mi24_Chrome", color=(0.76, 0.78, 0.80), roughness=0.14, metallic=0.95)
    mat_dark = H.make_mat("Mi24_Dark", color=(0.12, 0.13, 0.14), roughness=0.56, metallic=0.40)
    mat_soot = H.make_mat("Mi24_Soot", color=(0.18, 0.18, 0.19), roughness=0.70, metallic=0.48)
    mat_pod = H.make_mat("Mi24_Pod", color=(0.50, 0.52, 0.55), roughness=0.42, metallic=0.66)
    mat_lens = H.make_mat("Mi24_Lens", color=(0.06, 0.15, 0.17), roughness=0.04, metallic=0.88)

    fus = H.make_empty("Fuselage")
    build_hind_core("Mi24", mat_camo, mat_green, mat_earth, mat_glass, mat_steel, mat_dark, mat_soot, mat_lens, fus)

    # Side exhaust ducts & classic Hind EVU suppressors
    for sd in (-1.0, 1.0):
        H.add_cylinder(f"Mi24_Exhaust_{sd}", 0.20, 0.22, 0.65, 18, loc=(sd * 0.96, 0.40, 3.18), rot=(0, math.pi / 2 - sd * 0.25, -sd * 0.45), mat=mat_soot, parent=fus)
        H.add_box(f"Mi24_EVU_{sd}", 0.36, 1.18, 0.42, loc=(sd * 1.04, -0.05, 3.12), mat=mat_soot, parent=fus, bevel=0.025)
        H.add_louver_panel(f"Mi24_EVUSlots_{sd}", 0.30, 0.82, 0.035, 5, loc=(sd * 1.22, -0.08, 3.12), rot=(0, sd * math.pi / 2, 0), mat_frame=mat_dark, mat_dark=mat_dark, parent=fus)

    # 4. Nose Armament (Yak-B 12.7mm 4-barrel chin Gatling turret) & Tucked-In Raduga-Sh / Optics Chin Pods
    H.add_box("Mi24_ChinTurret", 0.36, 0.50, 0.30, loc=(0.0, 6.48, 1.14), mat=mat_dark, parent=fus, bevel=0.04)
    for k in range(4):
        a = k * math.pi / 2.0
        H.add_cylinder(f"Mi24_GatlingBarrel_{k}", 0.016, 0.016, 0.94, 8, loc=(math.cos(a) * 0.040, 7.00, 1.12 + math.sin(a) * 0.040), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=fus)
    H.add_cylinder("Mi24_GatlingClamp", 0.064, 0.064, 0.075, 12, loc=(0.0, 7.36, 1.12), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=fus)
    # Raduga-Sh & optics pods tucked snugly under chin + angled nose air-data pitot boom
    H.add_box("Mi24_RadugaPod", 0.30, 0.58, 0.28, loc=(0.36, 5.70, 1.16), mat=mat_dark, parent=fus, bevel=0.04)
    H.add_cylinder("Mi24_RadugaLens", 0.09, 0.09, 0.07, 14, loc=(0.36, 6.00, 1.16), rot=(math.pi / 2, 0, 0), mat=mat_lens, parent=fus)
    H.add_box("Mi24_OpticsPod", 0.26, 0.50, 0.24, loc=(-0.36, 5.76, 1.18), mat=mat_dark, parent=fus, bevel=0.04)
    H.add_cylinder("Mi24_OpticsLens", 0.075, 0.075, 0.07, 14, loc=(-0.36, 6.02, 1.18), rot=(math.pi / 2, 0, 0), mat=mat_lens, parent=fus)
    H.add_cylinder("Mi24_AirDataBoom", 0.014, 0.022, 1.25, 8, loc=(0.36, 7.02, 1.58), rot=(math.pi / 2 + 0.05, 0, -0.05), mat=mat_steel, parent=fus)
    H.add_box("Mi24_BoomVane", 0.14, 0.08, 0.012, loc=(0.34, 7.48, 1.60), mat=mat_steel, parent=fus)

    # 5. Long Anhedral Stub Wings (6.66m span, -12 deg droop) + 4 detailed B-8V20 20-tube pods + Shturm ATGMs!
    for sd in (-1.0, 1.0):
        H.add_airfoil_fin(
            f"Mi24_StubWing_{sd}",
            (sd * 0.94, 0.88, 2.38), 1.78,
            (sd * 3.32, 0.32, 1.88), 1.16,
            thickness=0.12, axis='Z', mat=mat_green, parent=fus,
        )
        H.add_box(f"Mi24_WingTipPlate_{sd}", 0.09, 1.22, 0.38, loc=(sd * 3.34, -0.22, 1.86), mat=mat_earth, parent=fus, bevel=0.01)
        for idx, (xp, zp) in enumerate(((1.68, 2.04), (2.48, 1.86))):
            H.add_wedge(f"Mi24_Pylon_{sd}_{idx}", 0.11, 0.98, 0.36, taper_x=0.8, taper_z=0.85, loc=(sd * xp, -0.05, zp), mat=mat_dark, parent=fus)
            H.build_b8v20_pod(f"Mi24_B8Pod_{sd}_{idx}", (sd * xp, -0.02, zp - 0.34), mat_pod, mat_dark, mat_steel, parent=fus)
        H.build_atgm_pair(f"Mi24_Shturm_{sd}", (sd * 3.38, -0.08, 1.66), mat_green, mat_dark, parent=fus)

    # 6. Retractable Tricycle Gear (GearNose, GearLeft, GearRight) with chrome oleo struts & scissor links!
    gear_nose = H.make_empty("GearNose", loc=(0.0, 4.45, 0.92))
    H.add_oleo_strut("NoseOleo", (0.0, 0.0, 0.0), (0.0, 0.0, -0.68), 0.062, mat_earth, mat_chrome, mat_dark, parent=gear_nose)
    for dx in (-0.15, 0.15):
        H.build_wheel(f"NoseWheel_{dx}", 0.24, 0.11, (dx, 0.0, -0.68), parent=gear_nose)

    for tag, sd in (("GearLeft", -1.0), ("GearRight", 1.0)):
        gl = H.make_empty(tag, loc=(sd * 1.12, -0.45, 1.15))
        H.add_oleo_strut(tag + "_Oleo", (0.0, 0.0, 0.0), (sd * 0.42, 0.0, -0.78), 0.066, mat_earth, mat_chrome, mat_dark, parent=gl)
        H.add_tube(tag + "_Drag", [(0.0, 0.35, -0.10), (sd * 0.42, 0.0, -0.78)], 0.040, 10, mat=mat_dark, parent=gl)
        H.build_wheel(tag + "_Wheel", 0.37, 0.22, (sd * 0.52, 0.0, -0.78), parent=gl)

    # 7. Detailed 5-Blade Articulated Main Rotor & 3-Blade Port Tail Rotor!
    H.build_main_rotor(
        hub_loc=(0.0, 0.15, 4.15), n_blades=5, radius=8.65, chord=0.56,
        hub_r=0.38, mast_h=0.62, mat_metal=mat_steel, mat_dark=mat_dark,
        blade_color=(0.24, 0.26, 0.25), tip_color=(0.90, 0.85, 0.20), stripe_color=(0.78, 0.14, 0.10),
    )
    H.build_tail_rotor(
        hub_loc=(-0.44, -9.95, 4.22), n_blades=3, radius=1.95, chord=0.26,
        mat_metal=mat_steel, mat_dark=mat_dark,
        blade_color=(0.24, 0.26, 0.25), stripe_color=(0.82, 0.16, 0.10),
    )

    H.export_glb(out_path)


if __name__ == "__main__":
    repo_root = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
    build(os.path.join(repo_root, "native", "models", "mi24.glb"))
