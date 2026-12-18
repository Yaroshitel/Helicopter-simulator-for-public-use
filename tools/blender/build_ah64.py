"""Builds a crisp, hard-surface faceted Boeing AH-64D Apache Longbow (.glb) in Blender 4.2 LTS.

True-to-life angular flat-plate architecture:
  - Multi-chine faceted armored hull (no smooth balloon lofts!) with beveled sheet-metal creases
  - Authentic flat-pane stepped tandem armored canopy (CPG forward + Pilot raised aft) with heavy mullions
  - Chunky trapezoidal EFAB avionics side sponsons with recessed louver vents, access panels & boarding steps
  - Detailed M-TADS/PNVS "Arrowhead" sensor suite (multi-aperture FLIR/DVO/laser) & M230 30mm chain gun
  - Twin angular high-mounted GE T700 engine nacelles with compressor intakes, louvered panels & Black Hole IR suppressors
  - Stub wings with wingtip ECM pods, M261 19-tube Hydra pods & M299 quad finned AGM-114 Hellfire racks
  - Faceted sloping tailboom with driveshaft spine fairing, M130 chaff/flare box, towel-bar HF antenna, low stabilator
  - Detailed trailing-arm main gear with chrome oleo pistons & scissor links + sturdy trailing-fork tailwheel
  - Detailed 4-blade articulated main rotor + AN/APG-78 Longbow radome + sleek 4-blade X-scissor tail rotor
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

    # Authentic US Army CARC Helo Drab Green with 2048x1024 riveted panel lines & tangent normal map
    liv_np, nrm_np = H.paint_camo_livery(
        w=2048, h=1024,
        base_rgb=(0.27, 0.30, 0.23),
        patch_rgb=(0.24, 0.27, 0.20),
        belly_rgb=(0.24, 0.27, 0.21),
        seed=64,
        return_normal=True,
    )
    mat_drab = H.make_textured_mat("AH64_Drab", liv_np, roughness=0.66, metallic=0.08, coat=0.04, normal_np=nrm_np, normal_strength=0.60)
    mat_plate = H.make_mat("AH64_Plate", color=(0.26, 0.29, 0.22), roughness=0.64, metallic=0.10)
    mat_panel = H.make_mat("AH64_Panel", color=(0.22, 0.25, 0.19), roughness=0.68, metallic=0.14)
    mat_dark = H.make_mat("AH64_Dark", color=(0.11, 0.12, 0.12), roughness=0.56, metallic=0.40)
    mat_steel = H.make_mat("AH64_Steel", color=(0.48, 0.51, 0.54), roughness=0.34, metallic=0.86)
    mat_chrome = H.make_mat("AH64_Chrome", color=(0.76, 0.78, 0.80), roughness=0.14, metallic=0.95)
    mat_glass = H.make_mat("AH64_Glass", color=(0.10, 0.17, 0.19), roughness=0.03, metallic=0.30, alpha=0.34)
    mat_lens = H.make_mat("AH64_Lens", color=(0.06, 0.15, 0.17), roughness=0.04, metallic=0.90)
    mat_band = H.make_mat("AH64_Yellow", color=(0.86, 0.72, 0.12), roughness=0.42, metallic=0.10)

    fus = H.make_empty("Fuselage")

    # 1. CHISELED MULTI-CHINE FACETED APACHE MAIN HULL (6-point symmetric armor cross-sections!)
    # Half-profile: top-center, upper-deck shoulder, mid-flank chine, lower-chine, belly-edge, keel-center
    hull_st = [
        (-2.25, [(0.0, 2.54), (0.32, 2.50), (0.46, 2.15), (0.44, 1.65), (0.28, 1.44), (0.0, 1.42)]),
        (-1.10, [(0.0, 2.86), (0.50, 2.82), (0.66, 2.34), (0.64, 1.46), (0.44, 1.14), (0.0, 1.10)]),
        (0.25,  [(0.0, 2.94), (0.56, 2.90), (0.70, 2.38), (0.68, 1.38), (0.48, 1.06), (0.0, 1.04)]),
        (1.05,  [(0.0, 2.86), (0.52, 2.82), (0.66, 2.32), (0.64, 1.36), (0.46, 1.06), (0.0, 1.04)]),
        # Cockpit armored bathtub sill steps cleanly down so pilot & CPG have crystal-clear flat glass!
        (1.32,  [(0.0, 2.24), (0.52, 2.24), (0.64, 2.08), (0.62, 1.36), (0.46, 1.08), (0.0, 1.06)]),
        (2.85,  [(0.0, 2.02), (0.48, 2.02), (0.58, 1.88), (0.58, 1.34), (0.44, 1.10), (0.0, 1.08)]),
        (4.15,  [(0.0, 1.78), (0.44, 1.78), (0.52, 1.66), (0.50, 1.34), (0.38, 1.16), (0.0, 1.14)]),
        (4.68,  [(0.0, 1.73), (0.38, 1.72), (0.46, 1.59), (0.44, 1.35), (0.32, 1.20), (0.0, 1.18)]),
        (4.85,  [(0.0, 1.72), (0.36, 1.70), (0.44, 1.56), (0.42, 1.36), (0.30, 1.22), (0.0, 1.20)]),
        (5.22,  [(0.0, 1.64), (0.28, 1.62), (0.34, 1.50), (0.32, 1.38), (0.22, 1.30), (0.0, 1.28)]),
    ]
    H.loft_faceted("AH64_MainHull", hull_st, mat=mat_drab, parent=fus, bevel_width=0.014, split_angle=22.0, open_top_y=(1.30, 4.70))

    # Raised armored transmission doghouse spine & cooling deck behind rotor mast
    dog_st = [
        (-2.15, [(0.0, 2.74), (0.30, 2.72), (0.42, 2.48), (0.36, 2.36), (0.0, 2.36)]),
        (-0.85, [(0.0, 3.06), (0.42, 3.04), (0.58, 2.76), (0.52, 2.66), (0.0, 2.66)]),
        (0.55,  [(0.0, 3.10), (0.44, 3.08), (0.60, 2.80), (0.54, 2.68), (0.0, 2.68)]),
        (1.02,  [(0.0, 2.98), (0.38, 2.96), (0.50, 2.72), (0.44, 2.62), (0.0, 2.62)]),
    ]
    H.loft_faceted("AH64_Doghouse", dog_st, mat=mat_plate, parent=fus, bevel_width=0.012, split_angle=22.0)
    H.add_louver_panel("AH64_TopVent", 0.56, 0.85, 0.04, 7, loc=(0.0, -1.25, 2.96), mat_frame=mat_plate, mat_dark=mat_dark, parent=fus)

    # 2. ICONIC CHUNKY BLOCKY TRAPEZOIDAL EFAB AVIONICS SIDE SPONSONS (with louvers & hatches!)
    for sd in (-1.0, 1.0):
        efab_st = [
            (-0.75, [(0.0, 1.88), (0.14, 1.86), (0.20, 1.50), (0.16, 1.16), (0.0, 1.14)]),
            (0.35,  [(0.0, 1.94), (0.28, 1.92), (0.40, 1.62), (0.36, 1.12), (0.0, 1.10)]),
            (2.75,  [(0.0, 1.90), (0.28, 1.88), (0.40, 1.58), (0.36, 1.12), (0.0, 1.10)]),
            (3.78,  [(0.0, 1.74), (0.22, 1.72), (0.30, 1.48), (0.26, 1.18), (0.0, 1.16)]),
            (4.32,  [(0.0, 1.56), (0.06, 1.54), (0.08, 1.40), (0.06, 1.26), (0.0, 1.24)]),
        ]
        ef = H.loft_faceted(f"AH64_EFAB_{sd}", efab_st, mat=mat_plate, parent=fus, bevel_width=0.015, split_angle=22.0)
        ef.location.x = sd * 0.70
        # Recessed cooling louvers & forward avionics bay latches on outer EFAB face
        H.add_louver_panel(f"AH64_EFABVent1_{sd}", 0.24, 0.52, 0.03, 5, loc=(sd * 1.06, 2.25, 1.50), rot=(0, sd * math.pi / 2, 0), mat_frame=mat_panel, mat_dark=mat_dark, parent=fus)
        H.add_louver_panel(f"AH64_EFABVent2_{sd}", 0.24, 0.44, 0.03, 4, loc=(sd * 1.06, 1.35, 1.50), rot=(0, sd * math.pi / 2, 0), mat_frame=mat_panel, mat_dark=mat_dark, parent=fus)
        # Boarding handhold / step recess
        H.add_box(f"AH64_Step_{sd}", 0.14, 0.26, 0.03, loc=(sd * 1.04, 3.05, 1.16), mat=mat_dark, parent=fus)

    # 3. AUTHENTIC FLAT-PANE MULTI-FRAME STEPPED TANDEM APACHE CANOPY!
    # Cross-section stations: (0, z_roof_center), (x_roof_edge, z_roof_edge), (x_sill, z_sill)
    canopy_st = [
        (1.05, [(0.0, 3.02), (0.38, 3.00), (0.58, 2.22)]),
        (2.42, [(0.0, 2.98), (0.36, 2.96), (0.56, 2.08)]),
        (2.82, [(0.0, 2.66), (0.36, 2.64), (0.55, 2.00)]),
        (4.05, [(0.0, 2.48), (0.34, 2.46), (0.50, 1.80)]),
        (4.68, [(0.0, 2.12), (0.30, 2.10), (0.44, 1.72)]),
        (4.94, [(0.0, 1.76), (0.28, 1.76), (0.36, 1.70)]),
    ]
    H.build_faceted_canopy(
        "AH64", canopy_st, mat_glass=mat_glass, mat_frame=mat_plate,
        frame_r=0.024, parent=fus,
        skip_frame_stations=(1,),  # keep pilot's direct forward view crisp, framed at 2.82 step bow & 1.05 rear bow
        add_center_post=False,
        solid_roof_mat=mat_panel,
    )
    # Windscreen wipers on both CPG & Pilot flat windshields
    H.add_box("AH64_WiperFront", 0.015, 0.34, 0.015, loc=(0.06, 4.74, 1.94), rot=(0.82, 0, -0.15), mat=mat_dark, parent=fus)
    H.add_box("AH64_WiperRear", 0.015, 0.34, 0.015, loc=(0.06, 2.64, 2.82), rot=(0.72, 0, -0.12), mat=mat_dark, parent=fus)
    H.add_cabin_interior(y_seat=1.60, z_floor=1.52, half_w=0.44, tandem=True, parent=fus)

    # 4. DETAILED M-TADS / PNVS "ARROWHEAD" NOSE SENSOR TURRET (tightly tucked into snub nose!) & M230 30MM CHAIN GUN!
    H.add_box("AH64_TADSBase", 0.54, 0.56, 0.38, loc=(0.0, 5.22, 1.48), mat=mat_plate, parent=fus, bevel=0.02)
    H.add_box("AH64_TADSGuard", 0.58, 0.20, 0.42, loc=(0.0, 5.06, 1.48), mat=mat_panel, parent=fus, bevel=0.015)
    H.add_cylinder("AH64_TADS_FLIR_House", 0.145, 0.145, 0.24, 16, loc=(-0.145, 5.46, 1.48), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=fus)
    H.add_cylinder("AH64_TADS_FLIR_Lens", 0.11, 0.11, 0.05, 16, loc=(-0.145, 5.58, 1.48), rot=(math.pi / 2, 0, 0), mat=mat_lens, parent=fus)
    H.add_cylinder("AH64_TADS_DVO_House", 0.13, 0.13, 0.24, 16, loc=(0.145, 5.46, 1.48), rot=(math.pi / 2, 0, 0), mat=mat_plate, parent=fus)
    H.add_cylinder("AH64_TADS_DVO_Lens", 0.095, 0.095, 0.05, 16, loc=(0.145, 5.58, 1.48), rot=(math.pi / 2, 0, 0), mat=mat_lens, parent=fus)
    # Upper PNVS swivel turret tucked tightly above TADS directly in front of CPG glass
    H.add_cylinder("AH64_PNVSNeck", 0.11, 0.14, 0.16, 16, loc=(0.0, 5.14, 1.74), mat=mat_dark, parent=fus)
    H.add_box("AH64_PNVSHead", 0.24, 0.30, 0.20, loc=(0.0, 5.20, 1.88), mat=mat_plate, parent=fus, bevel=0.02)
    H.add_cylinder("AH64_PNVSLens", 0.075, 0.075, 0.10, 14, loc=(0.0, 5.36, 1.88), rot=(math.pi / 2, 0, 0), mat=mat_lens, parent=fus)

    # M230 30mm Chain Gun neatly under CPG chin (doesn't overhang past nose!)
    H.add_cylinder("AH64_GunRing", 0.28, 0.30, 0.14, 18, loc=(0.0, 3.25, 1.06), mat=mat_dark, parent=fus)
    H.add_box("AH64_GunYokeL", 0.05, 0.30, 0.26, loc=(-0.17, 3.28, 0.90), mat=mat_panel, parent=fus)
    H.add_box("AH64_GunYokeR", 0.05, 0.30, 0.26, loc=(0.17, 3.28, 0.90), mat=mat_panel, parent=fus)
    H.add_box("AH64_M230Receiver", 0.24, 0.70, 0.22, loc=(0.0, 3.34, 0.82), mat=mat_dark, parent=fus, bevel=0.015)
    H.add_cylinder("AH64_M230Jacket", 0.054, 0.060, 0.38, 12, loc=(0.0, 3.84, 0.82), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=fus)
    H.add_cylinder("AH64_M230Barrel", 0.028, 0.036, 1.24, 12, loc=(0.0, 4.38, 0.82), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=fus)
    H.add_cylinder("AH64_M230Muzzle", 0.040, 0.040, 0.12, 12, loc=(0.0, 5.00, 0.82), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=fus)

    # 5. TWIN ANGULAR HIGH-MOUNTED GE T700 ENGINE NACELLES + BLACK HOLE IR EXHAUST SUPPRESSORS!
    for sd in (-1.0, 1.0):
        nac_st = [
            (-1.95, [(0.0, 2.74), (0.18, 2.72), (0.24, 2.50), (0.18, 2.30), (0.0, 2.28)]),
            (-1.05, [(0.0, 2.90), (0.30, 2.88), (0.40, 2.56), (0.34, 2.18), (0.0, 2.16)]),
            (0.75,  [(0.0, 2.92), (0.32, 2.90), (0.42, 2.58), (0.36, 2.18), (0.0, 2.16)]),
            (1.48,  [(0.0, 2.82), (0.28, 2.80), (0.36, 2.54), (0.30, 2.24), (0.0, 2.22)]),
            (1.76,  [(0.0, 2.70), (0.20, 2.68), (0.26, 2.52), (0.20, 2.34), (0.0, 2.32)]),
        ]
        n_obj = H.loft_faceted(f"AH64_Nacelle_{sd}", nac_st, mat=mat_drab, parent=fus, bevel_width=0.012, split_angle=22.0)
        n_obj.location.x = sd * 0.98
        # Intake lip ring + recessed turbine compressor cone
        H.add_cylinder(f"AH64_IntakeLip_{sd}", 0.25, 0.27, 0.18, 18, loc=(sd * 0.98, 1.72, 2.52), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=fus)
        H.add_cylinder(f"AH64_IntakeCone_{sd}", 0.04, 0.12, 0.20, 12, loc=(sd * 0.98, 1.76, 2.52), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=fus)
        # Engine maintenance doors & louvers on outer nacelle wall
        H.add_louver_panel(f"AH64_NacVent_{sd}", 0.30, 0.65, 0.03, 6, loc=(sd * 1.38, -0.05, 2.55), rot=(0, sd * math.pi / 2, 0), mat_frame=mat_plate, mat_dark=mat_dark, parent=fus)
        # Blocky multi-slot Black Hole IR exhaust suppressor aft
        H.add_box(f"AH64_IRSupp_{sd}", 0.44, 1.05, 0.48, loc=(sd * 1.14, -1.38, 2.52), mat=mat_panel, parent=fus, bevel=0.02)
        H.add_louver_panel(f"AH64_IRSlots_{sd}", 0.36, 0.82, 0.04, 6, loc=(sd * 1.36, -1.42, 2.52), rot=(0, sd * math.pi / 2, 0), mat_frame=mat_dark, mat_dark=mat_dark, parent=fus)

    # 6. STUB WINGS + ECM TIP PODS + DETAILED M261 19-TUBE HYDRA PODS & FINNED AGM-114 HELLFIRES!
    for sd in (-1.0, 1.0):
        H.add_airfoil_fin(
            f"AH64_Wing_{sd}",
            (sd * 0.72, 0.88, 1.88), 1.50,
            (sd * 2.58, 0.48, 1.72), 0.96,
            thickness=0.13, axis='Z', mat=mat_plate, parent=fus,
        )
        # Wingtip ECM/countermeasure fairing pods with forward/aft radar warning receivers
        H.add_box(f"AH64_TipPod_{sd}", 0.18, 1.14, 0.22, loc=(sd * 2.64, 0.00, 1.72), mat=mat_panel, parent=fus, bevel=0.015)
        H.add_cylinder(f"AH64_TipRWR_F_{sd}", 0.055, 0.075, 0.14, 10, loc=(sd * 2.64, 0.62, 1.72), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=fus)
        H.add_cylinder(f"AH64_TipRWR_R_{sd}", 0.055, 0.075, 0.14, 10, loc=(sd * 2.64, -0.62, 1.72), rot=(-math.pi / 2, 0, 0), mat=mat_dark, parent=fus)
        # Inner pylon: M261 19-tube Hydra 70 rocket pod
        H.add_wedge(f"AH64_PylonIn_{sd}", 0.11, 0.94, 0.36, taper_x=0.8, taper_z=0.85, loc=(sd * 1.44, 0.02, 1.62), mat=mat_dark, parent=fus)
        H.build_hydra_pod(f"AH64_Hydra_{sd}", (sd * 1.44, 0.08, 1.32), mat_plate, mat_dark, mat_steel, parent=fus)
        # Outer pylon: M299 quad AGM-114 Hellfire missile rack with finned missiles
        H.add_wedge(f"AH64_PylonOut_{sd}", 0.11, 0.94, 0.36, taper_x=0.8, taper_z=0.85, loc=(sd * 2.22, -0.02, 1.56), mat=mat_dark, parent=fus)
        H.build_hellfire_rack(f"AH64_Hellfire_{sd}", (sd * 2.22, 0.05, 1.24), mat_dark, mat_dark, mat_band, mat_lens, parent=fus)

    # 7. CHISELED FACETED TAILBOOM + DRIVESHAFT SPINE + CHAFF DISPENSER + TOWEL-BAR ANTENNA + LOW STABILATOR!
    boom_st = [
        (-8.22, [(0.0, 1.56), (0.14, 1.54), (0.22, 1.26), (0.16, 0.98), (0.0, 0.96)]),
        (-5.20, [(0.0, 2.08), (0.24, 2.05), (0.36, 1.66), (0.28, 1.26), (0.0, 1.24)]),
        (-2.05, [(0.0, 2.56), (0.32, 2.52), (0.48, 2.04), (0.38, 1.46), (0.0, 1.42)]),
    ]
    H.loft_faceted("AH64_TailBoom", boom_st, mat=mat_drab, parent=fus, bevel_width=0.010, split_angle=22.0)
    # Tail rotor driveshaft spine cover along top of tailboom
    spine_st = [
        (-7.90, [(0.0, 1.72), (0.08, 1.70), (0.10, 1.54), (0.0, 1.54)]),
        (-2.15, [(0.0, 2.72), (0.11, 2.70), (0.13, 2.52), (0.0, 2.52)]),
    ]
    H.loft_faceted("AH64_DriveSpine", spine_st, mat=mat_panel, parent=fus, split_angle=22.0)

    # M130 Chaff/Flare dispenser box on port tailboom & HF towel-bar antenna on starboard tailboom
    H.add_chaff_dispenser("AH64_M130Chaff", loc=(-0.36, -4.60, 1.72), rot=(0, 0, math.pi), mat_box=mat_plate, mat_dark=mat_dark, parent=fus)
    H.add_towelbar_antenna("AH64_HFAntenna", y0=-6.60, y1=-3.20, x=0.36, z=1.68, stand_off=0.14, mat=mat_dark, parent=fus)

    # Tall angular swept vertical fin + low-mounted wide horizontal stabilator
    H.add_airfoil_fin("AH64_VertFin", (0.0, -7.25, 1.24), 1.38, (0.0, -8.68, 3.48), 0.72, thickness=0.14, axis='X', mat=mat_plate, parent=fus)
    H.add_airfoil_fin("AH64_Stabilator_R", (0.20, -7.65, 1.12), 0.74, (1.72, -7.85, 1.12), 0.56, thickness=0.11, axis='Z', mat=mat_plate, parent=fus)
    H.add_airfoil_fin("AH64_Stabilator_L", (-0.20, -7.65, 1.12), 0.74, (-1.72, -7.85, 1.12), 0.56, thickness=0.11, axis='Z', mat=mat_plate, parent=fus)

    # Wire-strike cutters & blade antennas
    H.add_wire_cutter("AH64_WSPS_Top", loc=(0.0, 2.52, 2.98), top=True, mat=mat_dark, parent=fus)
    H.add_wire_cutter("AH64_WSPS_Bot", loc=(0.0, 4.65, 1.16), top=False, mat=mat_dark, parent=fus)
    H.add_wedge("AH64_UHFBlade", 0.022, 0.24, 0.34, taper_x=0.5, taper_z=0.55, loc=(0.0, -4.45, 2.40), rot=(-0.22, 0, 0), mat=mat_dark, parent=fus)

    # 8. DETAILED TRAILING-ARM LANDING GEAR (chrome oleos, scissor torque links, profiled tires, tailwheel fork!)
    gear = H.make_empty("LandingGear")
    for sd in (-1.0, 1.0):
        # Heavy box-section trailing arm + hydraulic oleo shock strut with chrome piston
        H.add_box_polyline(f"AH64_MainArm_{sd}", [(sd * 0.88, 2.28, 1.24), (sd * 1.18, 1.65, 0.42)], 0.068, mat=mat_plate, parent=gear)
        H.add_oleo_strut(f"AH64_MainOleo_{sd}", (sd * 0.82, 1.84, 1.38), (sd * 1.14, 1.70, 0.50), 0.056, mat_panel, mat_chrome, mat_dark, parent=gear)
        H.build_wheel(f"AH64_MainWheel_{sd}", 0.42, 0.26, (sd * 1.26, 1.65, 0.42), parent=gear)
    # Sturdy trailing-fork tailwheel directly under tailboom base
    H.add_box_polyline("AH64_TailFork", [(0.0, -7.95, 1.02), (0.0, -8.32, 0.24)], 0.052, mat=mat_plate, parent=gear)
    H.add_oleo_strut("AH64_TailOleo", (0.0, -8.14, 1.02), (0.0, -8.30, 0.28), 0.036, mat_panel, mat_chrome, mat_dark, parent=gear)
    H.build_wheel("AH64_TailWheel", 0.22, 0.14, (0.0, -8.34, 0.22), parent=gear)

    # 9. DETAILED 4-BLADE ARTICULATED MAIN ROTOR + LONGBOW RADOME + 4-BLADE X-SCISSOR TAIL ROTOR!
    H.build_main_rotor(
        hub_loc=(0.0, 0.0, 3.72), n_blades=4, radius=7.315, chord=0.53,
        hub_r=0.35, mast_h=0.68, mat_metal=mat_steel, mat_dark=mat_dark,
        blade_color=(0.16, 0.18, 0.16), tip_color=(0.86, 0.84, 0.22), stripe_color=(0.76, 0.16, 0.12),
        sweep_tip=True, longbow_radar=True,
    )
    H.build_tail_rotor(
        hub_loc=(-0.34, -8.46, 3.18), n_blades=4, radius=1.40, chord=0.18,
        x_scissor=True, mat_metal=mat_steel, mat_dark=mat_dark,
        blade_color=(0.16, 0.18, 0.16), stripe_color=(0.82, 0.72, 0.16),
    )

    H.export_glb(out_path)


if __name__ == "__main__":
    repo_root = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
    build(os.path.join(repo_root, "native", "models", "ah64.glb"))
