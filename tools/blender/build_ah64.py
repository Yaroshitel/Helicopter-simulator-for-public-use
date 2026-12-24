"""Builds a reference-matched, hard-surface Boeing AH-64D Apache Longbow (.glb & .blend) in Blender 4.2 LTS.

Visual hallmarks matched to Wikimedia Commons AH-64D reference:
  - Chiseled multi-chine flat-plate armored hull in matte CARC Helo Drab olive-brown (2048x1024 PBR)
  - Low-vis 'UNITED STATES ARMY' tailboom lettering & '95037' fin serial markings
  - Stepped flat-pane tandem canopy (CPG forward, raised Pilot aft) with top/bottom WSPS wire cutters
  - Chunky trapezoidal EFAB avionics sponsons with louvered access bays & boarding steps
  - Bulbous M-TADS/PNVS 'Arrowhead' nose sensor turret & under-chin M230 30mm chain gun
  - High-mounted twin GE T700 nacelles with circular intakes & Black Hole IR exhaust suppressors
  - Stub wings with wingtip ECM pods, M261 19-tube Hydra pods & M299 quad AGM-114 Hellfire racks
  - Trailing-arm main gear + trailing-fork tailwheel (Z=0 ground contact)
  - AN/APG-78 Longbow mast radome atop 4-blade articulated rotor & 4-blade X-scissor tail rotor
"""

import math
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import bpy
import numpy as np

import heli_lib as H
from build_mi8 import draw_flank_text


def generate_ah64_textures(tex_dir: str) -> dict:
    """Generates reference-matched 2048x1024 AH-64D CARC Helo Drab PBR texture maps."""
    os.makedirs(tex_dir, exist_ok=True)
    w, h = 2048, 1024
    img = np.ones((h, w, 4), dtype=np.float32)
    hmap = np.full((h, w), 0.5, dtype=np.float32)
    orm = np.ones((h, w, 4), dtype=np.float32)

    # Reference CARC Helo Drab olive-brown from ah64.jpg
    carc_base = np.array([0.24, 0.25, 0.18], dtype=np.float32)
    carc_dark = np.array([0.20, 0.21, 0.15], dtype=np.float32)

    for c in range(3):
        img[:, :, c] = carc_base[c]

    yy, xx = np.mgrid[0:h, 0:w]
    u = xx / float(w)
    y_norm = yy / float(h)

    weath = H.fbm2d(h, w, base_freq=5, octaves=4, seed=6401)
    w_mask = np.clip((weath - 0.45) * 3.5, 0.0, 1.0)
    for c in range(3):
        img[:, :, c] = img[:, :, c] * (1.0 - w_mask * 0.45) + carc_dark[c] * (w_mask * 0.45)

    stations = [0.07, 0.15, 0.24, 0.33, 0.42, 0.51, 0.60, 0.69, 0.78, 0.87, 0.94]
    stringers = [0.08, 0.17, 0.27, 0.37, 0.47, 0.57, 0.67, 0.77, 0.87, 0.95]
    hatches = [
        (0.20, 0.62, 0.045, 0.05),
        (0.36, 0.84, 0.050, 0.055),
        (0.54, 0.60, 0.055, 0.05),
        (0.72, 0.82, 0.045, 0.05),
    ]
    H._apply_aerospace_skin_detail(img, hmap, orm, stations, stringers, hatches, rough_base=0.72, metal_base=0.10, seed=6405)

    for ev in (0.64, 0.86):
        soot = np.exp(-((u - 0.22) / 0.14) ** 2) * np.exp(-((y_norm - ev) / 0.07) ** 2) * 0.34
        img[:, :, :3] *= (1.0 - soot[:, :, None])
        orm[:, :, 1] = np.clip(orm[:, :, 1] + soot * 0.65, 0.12, 0.98)

    img = np.clip(img, 0.0, 1.0)
    hull_paths = (
        H.save_png(os.path.join(tex_dir, "ah64_hull_alb.png"), img, 'sRGB'),
        H.save_png(os.path.join(tex_dir, "ah64_hull_nrm.png"), H.height_to_normal(hmap, strength=2.4), 'Non-Color'),
        H.save_png(os.path.join(tex_dir, "ah64_hull_orm.png"), orm, 'Non-Color'),
    )

    # Plate / Wing / Nacelle CARC PBR
    th, tw = 1024, 1024
    p_img = np.ones((th, tw, 4), dtype=np.float32)
    p_hmap = np.full((th, tw), 0.5, dtype=np.float32)
    p_orm = np.ones((th, tw, 4), dtype=np.float32)
    for c in range(3):
        p_img[:, :, c] = carc_base[c] * 0.96
    H._apply_aerospace_skin_detail(
        p_img, p_hmap, p_orm,
        [0.14, 0.30, 0.48, 0.66, 0.84], [0.16, 0.36, 0.58, 0.80],
        [(0.34, 0.24, 0.09, 0.09), (0.68, 0.64, 0.08, 0.08)],
        rough_base=0.70, metal_base=0.12, seed=6408,
    )
    p_img = np.clip(p_img, 0.0, 1.0)
    plate_paths = (
        H.save_png(os.path.join(tex_dir, "ah64_plate_alb.png"), p_img, 'sRGB'),
        H.save_png(os.path.join(tex_dir, "ah64_plate_nrm.png"), H.height_to_normal(p_hmap, strength=2.2), 'Non-Color'),
        H.save_png(os.path.join(tex_dir, "ah64_plate_orm.png"), p_orm, 'Non-Color'),
    )

    # Tailboom PBR with low-vis 'UNITED STATES ARMY' lettering
    b_img = p_img.copy()
    b_hmap = p_hmap.copy()
    b_orm = p_orm.copy()
    draw_flank_text(b_img, "UNITED STATES ARMY", 0.56, "port", 0.56, scale=4, color=(0.08, 0.08, 0.07), aspect_x=0.95)
    draw_flank_text(b_img, "UNITED STATES ARMY", 0.56, "starboard", 0.94, scale=4, color=(0.08, 0.08, 0.07), aspect_x=0.95)
    b_img = np.clip(b_img, 0.0, 1.0)
    boom_paths = (
        H.save_png(os.path.join(tex_dir, "ah64_boom_alb.png"), b_img, 'sRGB'),
        H.save_png(os.path.join(tex_dir, "ah64_boom_nrm.png"), H.height_to_normal(b_hmap, strength=2.2), 'Non-Color'),
        H.save_png(os.path.join(tex_dir, "ah64_boom_orm.png"), b_orm, 'Non-Color'),
    )

    panel_paths = H.generate_hardware_pbr(tex_dir, "ah64_panel", kind="painted", base_rgb=(0.20, 0.21, 0.16), size=512, seed=6410)
    dark_paths = H.generate_hardware_pbr(tex_dir, "ah64_dark", kind="painted", base_rgb=(0.11, 0.12, 0.11), size=512, seed=6411)
    steel_paths = H.generate_hardware_pbr(tex_dir, "ah64_steel", kind="metal", base_rgb=(0.46, 0.49, 0.52), size=512, seed=6412)
    band_paths = H.generate_hardware_pbr(tex_dir, "ah64_band", kind="painted", base_rgb=(0.86, 0.72, 0.12), size=512, seed=6413)
    rotor_paths = H.generate_hardware_pbr(tex_dir, "ah64_rotor", kind="rotor", base_rgb=(0.16, 0.17, 0.15), accent_rgb=(0.80, 0.18, 0.12), size=512, seed=6414)
    tire_paths = H.generate_hardware_pbr(tex_dir, "ah64_tire", kind="tire", size=512, seed=6415)

    return {
        "hull": hull_paths,
        "plate": plate_paths,
        "boom": boom_paths,
        "panel": panel_paths,
        "dark": dark_paths,
        "steel": steel_paths,
        "band": band_paths,
        "rotor": rotor_paths,
        "tire": tire_paths,
    }


def build(out_path: str, blend_path: str | None = None) -> None:
    H.reset_scene()
    repo_root = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
    tex_dir = os.path.join(repo_root, "tools", "blender", "textures", "ah64")
    tex = generate_ah64_textures(tex_dir)

    mat_drab = H.make_pbr_mat("AH64_Drab", *tex["hull"], cull_back=True, normal_strength=0.65)
    mat_plate = H.make_pbr_mat("AH64_Plate", *tex["plate"], cull_back=True, normal_strength=0.55)
    mat_boom = H.make_pbr_mat("AH64_Boom", *tex["boom"], cull_back=True, normal_strength=0.55)
    mat_panel = H.make_pbr_mat("AH64_Panel", *tex["panel"], cull_back=True, normal_strength=0.50)
    mat_dark = H.make_pbr_mat("AH64_Dark", *tex["dark"], cull_back=True, normal_strength=0.50)
    mat_steel = H.make_pbr_mat("AH64_Steel", *tex["steel"], cull_back=True, normal_strength=0.50)
    mat_band = H.make_pbr_mat("AH64_Yellow", *tex["band"], cull_back=True, normal_strength=0.40)
    mat_rotor = H.make_pbr_mat("AH64_Rotor", *tex["rotor"], cull_back=True, normal_strength=0.50)
    mat_tire = H.make_pbr_mat("AH64_Tire", *tex["tire"], cull_back=True, normal_strength=0.70)

    # Hardware-only accents per R2
    mat_glass = H.make_mat("AH64_Glass", color=(0.10, 0.17, 0.19), roughness=0.03, metallic=0.30, alpha=0.32, cull_back=True)
    mat_chrome = H.make_mat("AH64_Chrome", color=(0.76, 0.78, 0.80), roughness=0.14, metallic=0.95, cull_back=True)
    mat_lens = H.make_mat("AH64_Lens", color=(0.06, 0.15, 0.17), roughness=0.04, metallic=0.90, cull_back=True)

    fus = H.make_empty("Fuselage")

    # 1. CHISELED MULTI-CHINE FACETED APACHE MAIN HULL
    hull_st = [
        (-2.25, [(0.0, 2.54), (0.32, 2.50), (0.46, 2.15), (0.44, 1.65), (0.28, 1.44), (0.0, 1.42)]),
        (-1.10, [(0.0, 2.86), (0.50, 2.82), (0.66, 2.34), (0.64, 1.46), (0.44, 1.14), (0.0, 1.10)]),
        (0.25,  [(0.0, 2.94), (0.56, 2.90), (0.70, 2.38), (0.68, 1.38), (0.48, 1.06), (0.0, 1.04)]),
        (1.05,  [(0.0, 2.86), (0.52, 2.82), (0.66, 2.32), (0.64, 1.36), (0.46, 1.06), (0.0, 1.04)]),
        (1.32,  [(0.0, 2.24), (0.52, 2.24), (0.64, 2.08), (0.62, 1.36), (0.46, 1.08), (0.0, 1.06)]),
        (2.85,  [(0.0, 2.02), (0.48, 2.02), (0.58, 1.88), (0.58, 1.34), (0.44, 1.10), (0.0, 1.08)]),
        (4.15,  [(0.0, 1.78), (0.44, 1.78), (0.52, 1.66), (0.50, 1.34), (0.38, 1.16), (0.0, 1.14)]),
        (4.68,  [(0.0, 1.73), (0.38, 1.72), (0.46, 1.59), (0.44, 1.35), (0.32, 1.20), (0.0, 1.18)]),
        (4.85,  [(0.0, 1.72), (0.36, 1.70), (0.44, 1.56), (0.42, 1.36), (0.30, 1.22), (0.0, 1.20)]),
        (5.22,  [(0.0, 1.64), (0.28, 1.62), (0.34, 1.50), (0.32, 1.38), (0.22, 1.30), (0.0, 1.28)]),
    ]
    H.loft_faceted("AH64_MainHull", hull_st, mat=mat_drab, parent=fus, bevel_width=0.014, split_angle=22.0, open_top_y=(1.30, 4.70))

    dog_st = [
        (-2.15, [(0.0, 2.74), (0.30, 2.72), (0.42, 2.48), (0.36, 2.36), (0.0, 2.36)]),
        (-0.85, [(0.0, 3.06), (0.42, 3.04), (0.58, 2.76), (0.52, 2.66), (0.0, 2.66)]),
        (0.55,  [(0.0, 3.10), (0.44, 3.08), (0.60, 2.80), (0.54, 2.68), (0.0, 2.68)]),
        (1.02,  [(0.0, 2.98), (0.38, 2.96), (0.50, 2.72), (0.44, 2.62), (0.0, 2.62)]),
    ]
    H.loft_faceted("AH64_Doghouse", dog_st, mat=mat_plate, parent=fus, bevel_width=0.012, split_angle=22.0)
    H.add_louver_panel("AH64_TopVent", 0.56, 0.85, 0.04, 7, loc=(0.0, -1.25, 2.96), mat_frame=mat_plate, mat_dark=mat_dark, parent=fus)

    # 2. CHUNKY TRAPEZOIDAL EFAB AVIONICS SIDE SPONSONS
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
        H.add_louver_panel(f"AH64_EFABVent1_{sd}", 0.24, 0.52, 0.03, 5, loc=(sd * 1.06, 2.25, 1.50), rot=(0, sd * math.pi / 2, 0), mat_frame=mat_panel, mat_dark=mat_dark, parent=fus)
        H.add_louver_panel(f"AH64_EFABVent2_{sd}", 0.24, 0.44, 0.03, 4, loc=(sd * 1.06, 1.35, 1.50), rot=(0, sd * math.pi / 2, 0), mat_frame=mat_panel, mat_dark=mat_dark, parent=fus)
        H.add_box(f"AH64_Step_{sd}", 0.14, 0.26, 0.03, loc=(sd * 1.04, 3.05, 1.16), mat=mat_dark, parent=fus)

    # 3. STEPPED FLAT-PANE TANDEM APACHE CANOPY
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
        frame_r=0.024, parent=fus, skip_frame_stations=(1,),
        add_center_post=False, solid_roof_mat=mat_panel,
    )
    H.add_box("AH64_WiperFront", 0.015, 0.34, 0.015, loc=(0.06, 4.74, 1.94), rot=(0.82, 0, -0.15), mat=mat_dark, parent=fus)
    H.add_box("AH64_WiperRear", 0.015, 0.34, 0.015, loc=(0.06, 2.64, 2.82), rot=(0.72, 0, -0.12), mat=mat_dark, parent=fus)
    H.add_cabin_interior(y_seat=1.60, z_floor=1.52, half_w=0.44, tandem=True, parent=fus)

    # 4. M-TADS / PNVS ARROWHEAD NOSE TURRET & M230 30MM CHAIN GUN
    H.add_box("AH64_TADSBase", 0.54, 0.56, 0.38, loc=(0.0, 5.22, 1.48), mat=mat_plate, parent=fus, bevel=0.02)
    H.add_box("AH64_TADSGuard", 0.58, 0.20, 0.42, loc=(0.0, 5.06, 1.48), mat=mat_panel, parent=fus, bevel=0.015)
    H.add_cylinder("AH64_TADS_FLIR_House", 0.145, 0.145, 0.24, 16, loc=(-0.145, 5.46, 1.48), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=fus)
    H.add_cylinder("AH64_TADS_FLIR_Lens", 0.11, 0.11, 0.05, 16, loc=(-0.145, 5.58, 1.48), rot=(math.pi / 2, 0, 0), mat=mat_lens, parent=fus)
    H.add_cylinder("AH64_TADS_DVO_House", 0.13, 0.13, 0.24, 16, loc=(0.145, 5.46, 1.48), rot=(math.pi / 2, 0, 0), mat=mat_plate, parent=fus)
    H.add_cylinder("AH64_TADS_DVO_Lens", 0.095, 0.095, 0.05, 16, loc=(0.145, 5.58, 1.48), rot=(math.pi / 2, 0, 0), mat=mat_lens, parent=fus)
    H.add_cylinder("AH64_PNVSNeck", 0.11, 0.14, 0.16, 16, loc=(0.0, 5.14, 1.74), mat=mat_dark, parent=fus)
    H.add_box("AH64_PNVSHead", 0.24, 0.30, 0.20, loc=(0.0, 5.20, 1.88), mat=mat_plate, parent=fus, bevel=0.02)
    H.add_cylinder("AH64_PNVSLens", 0.075, 0.075, 0.10, 14, loc=(0.0, 5.36, 1.88), rot=(math.pi / 2, 0, 0), mat=mat_lens, parent=fus)

    H.add_cylinder("AH64_GunRing", 0.28, 0.30, 0.14, 18, loc=(0.0, 3.25, 1.06), mat=mat_dark, parent=fus)
    H.add_box("AH64_GunYokeL", 0.05, 0.30, 0.26, loc=(-0.17, 3.28, 0.90), mat=mat_panel, parent=fus)
    H.add_box("AH64_GunYokeR", 0.05, 0.30, 0.26, loc=(0.17, 3.28, 0.90), mat=mat_panel, parent=fus)
    H.add_box("AH64_M230Receiver", 0.24, 0.70, 0.22, loc=(0.0, 3.34, 0.82), mat=mat_dark, parent=fus, bevel=0.015)
    H.add_cylinder("AH64_M230Jacket", 0.054, 0.060, 0.38, 12, loc=(0.0, 3.84, 0.82), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=fus)
    H.add_cylinder("AH64_M230Barrel", 0.028, 0.036, 1.24, 12, loc=(0.0, 4.38, 0.82), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=fus)
    H.add_cylinder("AH64_M230Muzzle", 0.040, 0.040, 0.12, 12, loc=(0.0, 5.00, 0.82), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=fus)

    # 5. TWIN GE T700 ENGINE NACELLES + BLACK HOLE IR EXHAUST SUPPRESSORS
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
        H.add_cylinder(f"AH64_IntakeLip_{sd}", 0.25, 0.27, 0.18, 18, loc=(sd * 0.98, 1.72, 2.52), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=fus)
        H.add_cylinder(f"AH64_IntakeCone_{sd}", 0.04, 0.12, 0.20, 12, loc=(sd * 0.98, 1.76, 2.52), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=fus)
        H.add_louver_panel(f"AH64_NacVent_{sd}", 0.30, 0.65, 0.03, 6, loc=(sd * 1.38, -0.05, 2.55), rot=(0, sd * math.pi / 2, 0), mat_frame=mat_plate, mat_dark=mat_dark, parent=fus)
        H.add_box(f"AH64_IRSupp_{sd}", 0.44, 1.05, 0.48, loc=(sd * 1.14, -1.38, 2.52), mat=mat_panel, parent=fus, bevel=0.02)
        H.add_louver_panel(f"AH64_IRSlots_{sd}", 0.36, 0.82, 0.04, 6, loc=(sd * 1.36, -1.42, 2.52), rot=(0, sd * math.pi / 2, 0), mat_frame=mat_dark, mat_dark=mat_dark, parent=fus)

    # 6. STUB WINGS + ECM TIP PODS + M261 19-TUBE HYDRA PODS & M299 QUAD HELLFIRE RACKS
    for sd in (-1.0, 1.0):
        H.add_airfoil_fin(
            f"AH64_Wing_{sd}",
            (sd * 0.72, 0.88, 1.88), 1.50,
            (sd * 2.58, 0.48, 1.72), 0.96,
            thickness=0.13, axis='Z', mat=mat_plate, parent=fus,
        )
        H.add_box(f"AH64_TipPod_{sd}", 0.18, 1.14, 0.22, loc=(sd * 2.64, 0.00, 1.72), mat=mat_panel, parent=fus, bevel=0.015)
        H.add_cylinder(f"AH64_TipRWR_F_{sd}", 0.055, 0.075, 0.14, 10, loc=(sd * 2.64, 0.62, 1.72), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=fus)
        H.add_cylinder(f"AH64_TipRWR_R_{sd}", 0.055, 0.075, 0.14, 10, loc=(sd * 2.64, -0.62, 1.72), rot=(-math.pi / 2, 0, 0), mat=mat_dark, parent=fus)
        H.add_wedge(f"AH64_PylonIn_{sd}", 0.11, 0.94, 0.36, taper_x=0.8, taper_z=0.85, loc=(sd * 1.44, 0.02, 1.62), mat=mat_dark, parent=fus)
        H.build_hydra_pod(f"AH64_Hydra_{sd}", (sd * 1.44, 0.08, 1.32), mat_plate, mat_dark, mat_steel, parent=fus)
        H.add_wedge(f"AH64_PylonOut_{sd}", 0.11, 0.94, 0.36, taper_x=0.8, taper_z=0.85, loc=(sd * 2.22, -0.02, 1.56), mat=mat_dark, parent=fus)
        H.build_hellfire_rack(f"AH64_Hellfire_{sd}", (sd * 2.22, 0.05, 1.24), mat_dark, mat_dark, mat_band, mat_lens, parent=fus)

    # 7. CHISELED TAILBOOM + SPINE + CHAFF BOX + HF ANTENNA + LOW STABILATOR
    boom_st = [
        (-8.22, [(0.0, 1.56), (0.14, 1.54), (0.22, 1.26), (0.16, 0.98), (0.0, 0.96)]),
        (-5.20, [(0.0, 2.08), (0.24, 2.05), (0.36, 1.66), (0.28, 1.26), (0.0, 1.24)]),
        (-2.05, [(0.0, 2.56), (0.32, 2.52), (0.48, 2.04), (0.38, 1.46), (0.0, 1.42)]),
    ]
    H.loft_faceted("AH64_TailBoom", boom_st, mat=mat_boom, parent=fus, bevel_width=0.010, split_angle=22.0)
    spine_st = [
        (-7.90, [(0.0, 1.72), (0.08, 1.70), (0.10, 1.54), (0.0, 1.54)]),
        (-2.15, [(0.0, 2.72), (0.11, 2.70), (0.13, 2.52), (0.0, 2.52)]),
    ]
    H.loft_faceted("AH64_DriveSpine", spine_st, mat=mat_panel, parent=fus, split_angle=22.0)

    H.add_chaff_dispenser("AH64_M130Chaff", loc=(-0.36, -4.60, 1.72), rot=(0, 0, math.pi), mat_box=mat_plate, mat_dark=mat_dark, parent=fus)
    H.add_towelbar_antenna("AH64_HFAntenna", y0=-6.60, y1=-3.20, x=0.36, z=1.68, stand_off=0.14, mat=mat_dark, parent=fus)

    H.add_airfoil_fin("AH64_VertFin", (0.0, -7.25, 1.24), 1.38, (0.0, -8.68, 3.48), 0.72, thickness=0.14, axis='X', mat=mat_plate, parent=fus)
    H.add_airfoil_fin("AH64_Stabilator_R", (0.20, -7.65, 1.12), 0.74, (1.72, -7.85, 1.12), 0.56, thickness=0.11, axis='Z', mat=mat_plate, parent=fus)
    H.add_airfoil_fin("AH64_Stabilator_L", (-0.20, -7.65, 1.12), 0.74, (-1.72, -7.85, 1.12), 0.56, thickness=0.11, axis='Z', mat=mat_plate, parent=fus)

    H.add_wire_cutter("AH64_WSPS_Top", loc=(0.0, 2.52, 2.98), top=True, mat=mat_dark, parent=fus)
    H.add_wire_cutter("AH64_WSPS_Bot", loc=(0.0, 4.65, 1.16), top=False, mat=mat_dark, parent=fus)
    H.add_wedge("AH64_UHFBlade", 0.022, 0.24, 0.34, taper_x=0.5, taper_z=0.55, loc=(0.0, -4.45, 2.40), rot=(-0.22, 0, 0), mat=mat_dark, parent=fus)

    # 8. TRAILING-ARM MAIN GEAR + TRAILING-FORK TAILWHEEL (Z=0 ground contact)
    gear = H.make_empty("LandingGear")
    for sd in (-1.0, 1.0):
        H.add_box_polyline(f"AH64_MainArm_{sd}", [(sd * 0.88, 2.28, 1.24), (sd * 1.18, 1.65, 0.42)], 0.068, mat=mat_plate, parent=gear)
        H.add_oleo_strut(f"AH64_MainOleo_{sd}", (sd * 0.82, 1.84, 1.38), (sd * 1.14, 1.70, 0.50), 0.056, mat_panel, mat_chrome, mat_dark, parent=gear)
        H.build_wheel(f"AH64_MainWheel_{sd}", 0.42, 0.26, (sd * 1.26, 1.65, 0.42), mat_tire=mat_tire, mat_rim=mat_steel, parent=gear)
    H.add_box_polyline("AH64_TailFork", [(0.0, -7.95, 1.02), (0.0, -8.32, 0.24)], 0.052, mat=mat_plate, parent=gear)
    H.add_oleo_strut("AH64_TailOleo", (0.0, -8.14, 1.02), (0.0, -8.30, 0.28), 0.036, mat_panel, mat_chrome, mat_dark, parent=gear)
    H.build_wheel("AH64_TailWheel", 0.22, 0.14, (0.0, -8.34, 0.22), mat_tire=mat_tire, mat_rim=mat_steel, parent=gear)

    # 9. 4-BLADE MAIN ROTOR (HUB z=3.72) + LONGBOW RADOME + 4-BLADE X-SCISSOR TAIL ROTOR (TRP=(-0.34,-8.46,3.18))
    H.build_main_rotor(
        hub_loc=(0.0, 0.0, 3.72), n_blades=4, radius=7.315, chord=0.53,
        hub_r=0.35, mast_h=0.68, mat_metal=mat_steel, mat_dark=mat_dark,
        mat_blade=mat_rotor, tip_color=(0.86, 0.84, 0.22), stripe_color=(0.76, 0.16, 0.12),
        sweep_tip=True, longbow_radar=True, mat_radome=mat_plate,
    )
    H.build_tail_rotor(
        hub_loc=(-0.34, -8.46, 3.18), n_blades=4, radius=1.40, chord=0.18,
        x_scissor=True, mat_metal=mat_steel, mat_dark=mat_dark,
        mat_blade=mat_rotor, stripe_color=(0.82, 0.72, 0.16),
    )

    # 10. Light Empties
    H.make_empty("NavLeft", loc=(-2.64, 0.50, 1.72))
    H.make_empty("NavRight", loc=(2.64, 0.50, 1.72))
    H.make_empty("NavTail", loc=(0.0, -8.82, 3.30))
    H.make_empty("StrobeTop", loc=(0.0, -8.68, 3.48))
    H.make_empty("StrobeBot", loc=(0.0, -1.00, 1.06))
    H.make_empty("LandingLight", loc=(0.0, 4.95, 1.12))

    if blend_path is None:
        blend_path = os.path.join(repo_root, "tools", "blender", "blend", "ah64.blend")
    H.triangulate_all()
    tris = sum(len(o.data.polygons) for o in bpy.data.objects if o.type == 'MESH')
    print(f"[build_ah64] Total triangles: {tris}")
    H.save_blend(blend_path)
    H.export_glb(out_path)


if __name__ == "__main__":
    repo_root = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
    build(os.path.join(repo_root, "native", "models", "ah64.glb"))
