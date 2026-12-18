"""Builds a crisp, hard-surface faceted Bell AH-1W SuperCobra (.glb) in Blender 4.2 LTS.

True-to-life USMC SuperCobra hard-surface details:
  - Razor-slim 0.99m flat-sided multi-chine armored tandem fuselage (no blobby curves!)
  - Iconic flat-pane chiseled Cobra canopy with heavy armored mullions, roof frame & wipers
  - Boxy NTS FLIR nose turret + A/A49E-7 chin turret with M197 3-barrel 20mm Gatling & barrel clamp
  - Angular twin GE T700 engine doghouse with rectangular side intakes, louvered hatches & dual aft IR exhaust ducts
  - Boxy swept stub wings with detailed M261 19-tube Hydra pods & finned quad AGM-114/TOW racks
  - Faceted tapered tailboom with driveshaft spine, M130 chaff dispenser, towel-bar antenna, mid-boom elevators & swept fin
  - Sturdy skids with wear shoes, boarding steps & fuselage cross-tube cuffs
  - Detailed 2-blade wide-chord teetering main rotor head + starboard (+X) 2-blade tail rotor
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

    # Authentic USMC Two-Tone Tactical Ghost Grey with 2048x1024 riveted panel seams & tangent normal map
    liv_np, nrm_np = H.paint_camo_livery(
        w=2048, h=1024,
        base_rgb=(0.45, 0.48, 0.52),
        patch_rgb=(0.40, 0.43, 0.47),
        belly_rgb=(0.56, 0.59, 0.63),
        seed=1,
        return_normal=True,
    )
    mat_grey = H.make_textured_mat("AH1_Grey", liv_np, roughness=0.56, metallic=0.10, coat=0.06, normal_np=nrm_np, normal_strength=0.55)
    mat_top = H.make_mat("AH1_TopGrey", color=(0.42, 0.45, 0.49), roughness=0.58, metallic=0.12)
    mat_panel = H.make_mat("AH1_Panel", color=(0.35, 0.38, 0.42), roughness=0.60, metallic=0.16)
    mat_dark = H.make_mat("AH1_Dark", color=(0.11, 0.12, 0.13), roughness=0.56, metallic=0.40)
    mat_steel = H.make_mat("AH1_Steel", color=(0.50, 0.53, 0.57), roughness=0.34, metallic=0.86)
    mat_glass = H.make_mat("AH1_Glass", color=(0.10, 0.17, 0.21), roughness=0.03, metallic=0.30, alpha=0.34)
    mat_lens = H.make_mat("AH1_Lens", color=(0.06, 0.14, 0.17), roughness=0.04, metallic=0.90)
    mat_exh = H.make_mat("AH1_Exhaust", color=(0.28, 0.26, 0.25), roughness=0.44, metallic=0.84)
    mat_band = H.make_mat("AH1_Yellow", color=(0.86, 0.72, 0.12), roughness=0.42, metallic=0.10)

    fus = H.make_empty("Fuselage")

    # 1. RAZOR-SLIM FLAT-SIDED MULTI-CHINE COBRA FUSELAGE (only 0.99m wide!)
    hull_st = [
        (-2.40, [(0.0, 2.38), (0.24, 2.36), (0.34, 2.02), (0.32, 1.56), (0.22, 1.40), (0.0, 1.38)]),
        (-1.35, [(0.0, 2.66), (0.38, 2.64), (0.48, 2.12), (0.46, 1.18), (0.34, 0.98), (0.0, 0.96)]),
        (0.05,  [(0.0, 2.76), (0.42, 2.74), (0.50, 2.14), (0.48, 1.08), (0.36, 0.90), (0.0, 0.88)]),
        (0.85,  [(0.0, 2.68), (0.40, 2.66), (0.49, 2.08), (0.47, 1.08), (0.35, 0.90), (0.0, 0.88)]),
        # Stepped armored cockpit sill for razor-clear flat-pane Cobra canopy!
        (1.15,  [(0.0, 2.02), (0.42, 2.02), (0.49, 1.88), (0.47, 1.08), (0.35, 0.90), (0.0, 0.88)]),
        (2.45,  [(0.0, 1.86), (0.40, 1.86), (0.47, 1.72), (0.45, 1.10), (0.34, 0.92), (0.0, 0.90)]),
        (3.75,  [(0.0, 1.70), (0.36, 1.70), (0.43, 1.56), (0.40, 1.14), (0.30, 0.98), (0.0, 0.96)]),
        (4.52,  [(0.0, 1.60), (0.28, 1.58), (0.35, 1.44), (0.33, 1.20), (0.24, 1.08), (0.0, 1.06)]),
        (4.92,  [(0.0, 1.50), (0.19, 1.48), (0.23, 1.38), (0.21, 1.24), (0.14, 1.18), (0.0, 1.16)]),
    ]
    H.loft_faceted("AH1_MainHull", hull_st, mat=mat_grey, parent=fus, bevel_width=0.012, split_angle=22.0, open_top_y=(1.12, 4.55))

    # Lower ammo-bay side fairing cheeks & service louvers
    for sd in (-1.0, 1.0):
        H.add_louver_panel(f"AH1_AmmoVent_{sd}", 0.22, 0.56, 0.025, 5, loc=(sd * 0.48, 2.85, 1.36), rot=(0, sd * math.pi / 2, 0), mat_frame=mat_top, mat_dark=mat_dark, parent=fus)

    # 2. ICONIC CHISELED FLAT-PANE STEPPED TANDEM COBRA CANOPY!
    canopy_st = [
        (0.82, [(0.0, 2.82), (0.30, 2.80), (0.48, 2.02)]),
        (2.15, [(0.0, 2.76), (0.29, 2.74), (0.47, 1.88)]),
        (2.58, [(0.0, 2.48), (0.29, 2.46), (0.46, 1.84)]),
        (3.68, [(0.0, 2.30), (0.27, 2.28), (0.42, 1.70)]),
        (4.32, [(0.0, 1.98), (0.24, 1.96), (0.36, 1.60)]),
        (4.58, [(0.0, 1.62), (0.22, 1.62), (0.28, 1.58)]),
    ]
    H.build_faceted_canopy(
        "AH1", canopy_st, mat_glass=mat_glass, mat_frame=mat_dark,
        frame_r=0.020, parent=fus,
        skip_frame_stations=(1,),
        add_center_post=False,
        solid_roof_mat=mat_panel,
    )
    H.add_box("AH1_WiperF", 0.014, 0.30, 0.014, loc=(0.05, 4.38, 1.80), rot=(0.82, 0, -0.14), mat=mat_dark, parent=fus)
    H.add_box("AH1_WiperR", 0.014, 0.30, 0.014, loc=(0.05, 2.38, 2.64), rot=(0.74, 0, -0.12), mat=mat_dark, parent=fus)
    H.add_cabin_interior(y_seat=1.42, z_floor=1.34, half_w=0.38, tandem=True, parent=fus)

    # 3. COMPACT TUCKED-IN NTS FLIR NOSE TURRET & A/A49E-7 M197 3-BARREL 20MM GATLING CHIN TURRET!
    H.add_box("AH1_NTSBox", 0.36, 0.42, 0.28, loc=(0.0, 4.92, 1.34), mat=mat_top, parent=fus, bevel=0.02)
    H.add_box("AH1_NTSVisor", 0.38, 0.12, 0.04, loc=(0.0, 5.12, 1.48), mat=mat_panel, parent=fus)
    H.add_cylinder("AH1_NTSLens1", 0.082, 0.082, 0.10, 16, loc=(-0.09, 5.13, 1.34), rot=(math.pi / 2, 0, 0), mat=mat_lens, parent=fus)
    H.add_cylinder("AH1_NTSLens2", 0.072, 0.072, 0.10, 16, loc=(0.09, 5.13, 1.34), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=fus)
    # Armored chin turret tucked neatly under nose (no excessive overhang!)
    H.add_cylinder("AH1_TurretCollar", 0.22, 0.24, 0.12, 16, loc=(0.0, 4.24, 1.06), mat=mat_panel, parent=fus)
    H.add_box("AH1_TurretDrum", 0.34, 0.48, 0.24, loc=(0.0, 4.30, 0.90), mat=mat_dark, parent=fus, bevel=0.03)
    for k in range(3):
        a = k * (2.0 * math.pi / 3.0)
        H.add_cylinder(f"AH1_M197Barrel_{k}", 0.018, 0.020, 1.18, 8, loc=(math.cos(a) * 0.036, 5.02, 0.88 + math.sin(a) * 0.036), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=fus)
    for yc in (5.05, 5.48):
        H.add_cylinder(f"AH1_M197Clamp_{yc:.2f}", 0.058, 0.058, 0.07, 12, loc=(0.0, yc, 0.88), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=fus)

    # 4. ANGULAR TWIN GE T700 ENGINE COWLING, RECTANGULAR SIDE INTAKES & DUAL EXHAUST DUCTS!
    eng_st = [
        (-2.38, [(0.0, 2.66), (0.20, 2.64), (0.28, 2.42), (0.22, 2.26), (0.0, 2.26)]),
        (-1.55, [(0.0, 2.98), (0.42, 2.96), (0.58, 2.62), (0.50, 2.22), (0.0, 2.22)]),
        (-0.30, [(0.0, 3.08), (0.46, 3.06), (0.64, 2.68), (0.54, 2.26), (0.0, 2.26)]),
        (0.58,  [(0.0, 2.98), (0.40, 2.96), (0.54, 2.64), (0.46, 2.34), (0.0, 2.34)]),
        (1.06,  [(0.0, 2.76), (0.18, 2.74), (0.24, 2.58), (0.18, 2.46), (0.0, 2.46)]),
    ]
    H.loft_faceted("AH1_EngineDeck", eng_st, mat=mat_top, parent=fus, bevel_width=0.014, split_angle=22.0)
    # Toilet-bowl IR exhaust deflector scoops & recessed side turbine intakes
    for sd in (-1.0, 1.0):
        H.add_box(f"AH1_IntakeBox_{sd}", 0.24, 0.44, 0.34, loc=(sd * 0.50, 0.26, 2.66), mat=mat_panel, parent=fus, bevel=0.015)
        H.add_cylinder(f"AH1_IntakeMouth_{sd}", 0.15, 0.16, 0.14, 16, loc=(sd * 0.50, 0.48, 2.66), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=fus)
        H.add_louver_panel(f"AH1_EngVent_{sd}", 0.26, 0.72, 0.03, 6, loc=(sd * 0.62, -0.70, 2.64), rot=(0, sd * math.pi / 2, 0), mat_frame=mat_top, mat_dark=mat_dark, parent=fus)
        H.add_box(f"AH1_ExhShroud_{sd}", 0.30, 0.72, 0.34, loc=(sd * 0.42, -1.96, 2.68), rot=(0.12, 0, -sd * 0.10), mat=mat_panel, parent=fus, bevel=0.02)
        H.add_cylinder(f"AH1_ExhPipe_{sd}", 0.14, 0.15, 0.55, 16, loc=(sd * 0.44, -2.14, 2.70), rot=(math.pi / 2 - 0.16, 0, -sd * 0.12), mat=mat_exh, parent=fus)

    # 5. SWEPT STUB WINGS + DETAILED HYDRA 19-TUBE PODS & FINNED QUAD HELLFIRE/TOW RACKS!
    for sd in (-1.0, 1.0):
        H.add_airfoil_fin(
            f"AH1_Wing_{sd}",
            (sd * 0.46, 0.68, 1.72), 1.44,
            (sd * 1.66, 0.28, 1.62), 0.94,
            thickness=0.11, axis='Z', mat=mat_top, parent=fus,
        )
        H.add_box(f"AH1_WingCap_{sd}", 0.08, 0.96, 0.16, loc=(sd * 1.68, -0.18, 1.62), mat=mat_panel, parent=fus, bevel=0.01)
        H.add_wedge(f"AH1_PylonIn_{sd}", 0.095, 0.84, 0.32, taper_x=0.8, taper_z=0.85, loc=(sd * 0.96, -0.02, 1.48), mat=mat_dark, parent=fus)
        H.build_hydra_pod(f"AH1_Hydra_{sd}", (sd * 0.96, 0.04, 1.20), mat_top, mat_dark, mat_steel, parent=fus)
        H.add_wedge(f"AH1_PylonOut_{sd}", 0.095, 0.84, 0.32, taper_x=0.8, taper_z=0.85, loc=(sd * 1.54, -0.08, 1.44), mat=mat_dark, parent=fus)
        H.build_hellfire_rack(f"AH1_Missiles_{sd}", (sd * 1.54, -0.02, 1.16), mat_dark, mat_dark, mat_band, mat_lens, parent=fus)

    # 6. FACETED TAPERED TAILBOOM + DRIVESHAFT SPINE + CHAFF BOX + MID-BOOM ELEVATORS + TALL SWEPT FIN!
    boom_st = [
        (-8.02, [(0.0, 2.28), (0.11, 2.26), (0.16, 2.08), (0.11, 1.94), (0.0, 1.92)]),
        (-5.10, [(0.0, 2.38), (0.18, 2.36), (0.27, 2.02), (0.20, 1.70), (0.0, 1.68)]),
        (-2.25, [(0.0, 2.48), (0.28, 2.46), (0.38, 1.96), (0.30, 1.42), (0.0, 1.38)]),
    ]
    H.loft_faceted("AH1_TailBoom", boom_st, mat=mat_grey, parent=fus, bevel_width=0.008, split_angle=22.0)
    spine_st = [
        (-7.65, [(0.0, 2.40), (0.07, 2.38), (0.09, 2.26), (0.0, 2.26)]),
        (-2.35, [(0.0, 2.62), (0.10, 2.60), (0.12, 2.46), (0.0, 2.46)]),
    ]
    H.loft_faceted("AH1_DriveSpine", spine_st, mat=mat_panel, parent=fus, split_angle=22.0)

    H.add_chaff_dispenser("AH1_M130Chaff", loc=(-0.28, -4.45, 2.08), rot=(0, 0, math.pi), mat_box=mat_top, mat_dark=mat_dark, parent=fus)
    H.add_towelbar_antenna("AH1_HFAnt", y0=-6.40, y1=-3.10, x=0.28, z=2.04, stand_off=0.12, mat=mat_dark, parent=fus)

    H.add_airfoil_fin("AH1_HStab_R", (0.22, -5.65, 2.04), 0.70, (1.28, -5.95, 2.04), 0.46, thickness=0.10, axis='Z', mat=mat_top, parent=fus)
    H.add_airfoil_fin("AH1_HStab_L", (-0.22, -5.65, 2.04), 0.70, (-1.28, -5.95, 2.04), 0.46, thickness=0.10, axis='Z', mat=mat_top, parent=fus)
    H.add_airfoil_fin("AH1_VertFin", (0.0, -7.25, 2.08), 1.20, (0.0, -8.38, 3.85), 0.66, thickness=0.13, axis='X', mat=mat_top, parent=fus)
    H.add_tube("AH1_TailSkid", [(0.0, -7.45, 1.90), (0.0, -7.85, 1.28), (0.0, -8.25, 1.38)], 0.028, 8, mat=mat_steel, parent=fus)

    # Wire-strike cutters & UHF blade antenna
    H.add_wire_cutter("AH1_WSPS_Top", loc=(0.0, 2.22, 2.76), top=True, mat=mat_dark, parent=fus)
    H.add_wire_cutter("AH1_WSPS_Bot", loc=(0.0, 3.45, 0.90), top=False, mat=mat_dark, parent=fus)
    H.add_wedge("AH1_UHFBlade", 0.020, 0.22, 0.32, taper_x=0.5, taper_z=0.55, loc=(0.0, -4.15, 2.66), rot=(-0.22, 0, 0), mat=mat_dark, parent=fus)

    # 7. DETAILED SKID LANDING GEAR (wear shoes, steps & fuselage cuffs)
    H.build_skids(
        half_track=1.12, y_front=2.55, y_rear=-1.85, skid_r=0.056,
        strut_top_z=0.92, y_strut_f=1.55, y_strut_r=-0.75, top_half_w=0.44,
        mat_skid=mat_dark, mat_step=mat_steel,
    )

    # 8. DETAILED 2-BLADE WIDE-CHORD MAIN ROTOR & STARBOARD (+X) 2-BLADE TAIL ROTOR!
    H.build_main_rotor(
        hub_loc=(0.0, 0.0, 3.78), n_blades=2, radius=7.315, chord=0.82,
        hub_r=0.28, mast_h=0.78, mat_metal=mat_steel, mat_dark=mat_dark,
        blade_color=(0.14, 0.15, 0.16), tip_color=(0.90, 0.90, 0.88), stripe_color=(0.82, 0.16, 0.12),
    )
    H.build_tail_rotor(
        hub_loc=(0.34, -8.25, 3.62), n_blades=2, radius=1.48, chord=0.29,
        mat_metal=mat_steel, mat_dark=mat_dark,
        blade_color=(0.14, 0.15, 0.16), stripe_color=(0.82, 0.16, 0.12),
    )

    H.export_glb(out_path)


if __name__ == "__main__":
    repo_root = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
    build(os.path.join(repo_root, "native", "models", "ah1.glb"))
