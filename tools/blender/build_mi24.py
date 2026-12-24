"""Builds a reference-matched, hard-surface Mil Mi-24V Hind (.glb & .blend) in Blender 4.2 LTS.

Visual hallmarks matched to Wikimedia Commons Mil Mi-24 reference:
  - Flat-sided multi-chine armored troop hull with recessed framed square portholes & step rails
  - Stepped tandem bubble/flat-armored gunner & raised pilot canopies with olive frames & wipers
  - Two-tone green/olive wavy camo over pale sky-blue underside (2048x1024 PBR Albedo/Normal/ORM)
  - Prominent bulbous olive PZU dust-separator domes above pilot canopy & side engine louvers
  - Nose-chin YaKB-12.7 4-barrel rotary cannon turret + starboard Raduga-Sh pod + port chin dome
    + long angled air-data pitot boom with pitch/yaw vanes & port cheek landing light
  - Anhedral stub wings (green camo top / pale sky-blue bottom) with 3 pylons/side: B-8V20 rocket
    pods + wingtip launch rail plates with dual 9M114 Shturm ATGM tubes
  - Retractable tricycle gear (GearNose, GearLeft, GearRight) with chrome oleo struts & treaded tires
  - 5-blade articulated main rotor (HUB z=4.13) & 3-blade port tail rotor (TRP=(-0.38, -9.95, 4.20))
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
from build_mi8 import draw_flank_star, draw_flank_text


def generate_mi24_textures(tex_dir: str) -> dict:
    """Generates reference-matched 2048x1024 Mi-24V two-tone green/sky-blue PBR texture maps."""
    os.makedirs(tex_dir, exist_ok=True)
    w, h = 2048, 1024
    img = np.ones((h, w, 4), dtype=np.float32)
    hmap = np.full((h, w), 0.5, dtype=np.float32)
    orm = np.ones((h, w, 4), dtype=np.float32)

    # Reference colors from mi24.jpg: two-tone green/olive camo over pale sky-blue underside
    green_dark = np.array([0.27, 0.34, 0.20], dtype=np.float32)
    green_olive = np.array([0.46, 0.48, 0.27], dtype=np.float32)
    sky_blue = np.array([0.62, 0.75, 0.80], dtype=np.float32)

    for c in range(3):
        img[:, :, c] = green_dark[c]

    yy, xx = np.mgrid[0:h, 0:w]
    u = xx / float(w)
    y_norm = yy / float(h)

    camo_n = H.fbm2d(h, w, base_freq=4, octaves=4, seed=2401)
    camo_w = H.fbm2d(h, w, base_freq=7, octaves=3, seed=2402)
    camo_mask = np.clip((camo_n * 0.72 + camo_w * 0.28 - 0.47) * 16.0, 0.0, 1.0)
    for c in range(3):
        img[:, :, c] = img[:, :, c] * (1.0 - camo_mask) + green_olive[c] * camo_mask

    # Crisp pale sky-blue belly at y_norm = 0.25 (v_uv = 0.75), wrapping up lower flanks
    belly_dist = np.abs(y_norm - 0.25)
    belly_mask = np.clip(1.0 - (belly_dist - 0.09) / 0.06, 0.0, 1.0)
    belly_mask = belly_mask * belly_mask * (3.0 - 2.0 * belly_mask)
    for c in range(3):
        img[:, :, c] = img[:, :, c] * (1.0 - belly_mask) + sky_blue[c] * belly_mask

    stations = [0.06, 0.14, 0.22, 0.30, 0.39, 0.48, 0.57, 0.66, 0.75, 0.83, 0.91]
    stringers = [0.09, 0.18, 0.27, 0.36, 0.46, 0.56, 0.66, 0.76, 0.86, 0.94]
    hatches = [
        (0.18, 0.62, 0.045, 0.05),
        (0.32, 0.84, 0.050, 0.055),
        (0.49, 0.60, 0.055, 0.05),
        (0.64, 0.82, 0.045, 0.05),
        (0.78, 0.58, 0.042, 0.048),
    ]
    H._apply_aerospace_skin_detail(img, hmap, orm, stations, stringers, hatches, rough_base=0.56, metal_base=0.14, seed=2405)

    for ev in (0.64, 0.86):
        soot = np.exp(-((u - 0.34) / 0.14) ** 2) * np.exp(-((y_norm - ev) / 0.07) ** 2) * 0.36
        img[:, :, :3] *= (1.0 - soot[:, :, None])
        orm[:, :, 1] = np.clip(orm[:, :, 1] + soot * 0.75, 0.08, 0.98)

    img = np.clip(img, 0.0, 1.0)
    hull_paths = (
        H.save_png(os.path.join(tex_dir, "mi24_hull_alb.png"), img, 'sRGB'),
        H.save_png(os.path.join(tex_dir, "mi24_hull_nrm.png"), H.height_to_normal(hmap, strength=2.4), 'Non-Color'),
        H.save_png(os.path.join(tex_dir, "mi24_hull_orm.png"), orm, 'Non-Color'),
    )

    # Olive/green camo trim (FOD domes, canopy frames, engine deck, fin)
    th, tw = 1024, 1024
    o_img = np.ones((th, tw, 4), dtype=np.float32)
    o_hmap = np.full((th, tw), 0.5, dtype=np.float32)
    o_orm = np.ones((th, tw, 4), dtype=np.float32)
    for c in range(3):
        o_img[:, :, c] = green_dark[c]
    o_m = np.clip((H.fbm2d(th, tw, base_freq=4, octaves=4, seed=2408) - 0.48) * 14.0, 0.0, 1.0)
    for c in range(3):
        o_img[:, :, c] = o_img[:, :, c] * (1.0 - o_m) + green_olive[c] * o_m
    H._apply_aerospace_skin_detail(
        o_img, o_hmap, o_orm,
        [0.14, 0.30, 0.48, 0.66, 0.84], [0.16, 0.36, 0.58, 0.80],
        [(0.34, 0.24, 0.09, 0.09), (0.68, 0.64, 0.08, 0.08)],
        rough_base=0.56, metal_base=0.14, seed=2409,
    )
    o_img = np.clip(o_img, 0.0, 1.0)
    olive_paths = (
        H.save_png(os.path.join(tex_dir, "mi24_olive_alb.png"), o_img, 'sRGB'),
        H.save_png(os.path.join(tex_dir, "mi24_olive_nrm.png"), H.height_to_normal(o_hmap, strength=2.2), 'Non-Color'),
        H.save_png(os.path.join(tex_dir, "mi24_olive_orm.png"), o_orm, 'Non-Color'),
    )

    # Tailboom PBR: olive camo over pale sky-blue underside + red star
    b_img = o_img.copy()
    b_hmap = o_hmap.copy()
    b_orm = o_orm.copy()
    byy, _ = np.mgrid[0:th, 0:tw]
    byn = byy / float(th)
    bm = np.clip(1.0 - (np.abs(byn - 0.25) - 0.08) / 0.06, 0.0, 1.0)
    bm = bm * bm * (3.0 - 2.0 * bm)
    for c in range(3):
        b_img[:, :, c] = b_img[:, :, c] * (1.0 - bm) + sky_blue[c] * bm
    draw_flank_star(b_img, 0.22, 0.56, "port", radius=36, aspect_x=0.8)
    draw_flank_star(b_img, 0.22, 0.94, "starboard", radius=36, aspect_x=0.8)
    b_img = np.clip(b_img, 0.0, 1.0)
    boom_paths = (
        H.save_png(os.path.join(tex_dir, "mi24_boom_alb.png"), b_img, 'sRGB'),
        H.save_png(os.path.join(tex_dir, "mi24_boom_nrm.png"), H.height_to_normal(b_hmap, strength=2.2), 'Non-Color'),
        H.save_png(os.path.join(tex_dir, "mi24_boom_orm.png"), b_orm, 'Non-Color'),
    )

    # Stub-wing PBR: green camo top (y_norm >= 0.5) / pale sky-blue underside (y_norm < 0.5)
    w_img = o_img.copy()
    w_hmap = o_hmap.copy()
    w_orm = o_orm.copy()
    w_sky = np.clip((0.50 - byn) * 30.0, 0.0, 1.0)
    for c in range(3):
        w_img[:, :, c] = w_img[:, :, c] * (1.0 - w_sky) + sky_blue[c] * w_sky
    w_img = np.clip(w_img, 0.0, 1.0)
    wing_paths = (
        H.save_png(os.path.join(tex_dir, "mi24_wing_alb.png"), w_img, 'sRGB'),
        H.save_png(os.path.join(tex_dir, "mi24_wing_nrm.png"), H.height_to_normal(w_hmap, strength=2.2), 'Non-Color'),
        H.save_png(os.path.join(tex_dir, "mi24_wing_orm.png"), w_orm, 'Non-Color'),
    )

    sky_paths = H.generate_hardware_pbr(tex_dir, "mi24_sky", kind="painted", base_rgb=tuple(float(x) for x in sky_blue), size=512, seed=2412)
    dark_paths = H.generate_hardware_pbr(tex_dir, "mi24_dark", kind="painted", base_rgb=(0.13, 0.14, 0.14), size=512, seed=2413)
    steel_paths = H.generate_hardware_pbr(tex_dir, "mi24_steel", kind="metal", base_rgb=(0.46, 0.49, 0.52), size=512, seed=2414)
    soot_paths = H.generate_hardware_pbr(tex_dir, "mi24_soot", kind="painted", base_rgb=(0.18, 0.18, 0.18), size=512, seed=2415)
    pod_paths = H.generate_hardware_pbr(tex_dir, "mi24_pod", kind="metal", base_rgb=(0.52, 0.55, 0.56), size=512, seed=2416)
    rotor_paths = H.generate_hardware_pbr(tex_dir, "mi24_rotor", kind="rotor", base_rgb=(0.25, 0.28, 0.23), accent_rgb=(0.82, 0.14, 0.10), size=512, seed=2417)
    tire_paths = H.generate_hardware_pbr(tex_dir, "mi24_tire", kind="tire", size=512, seed=2418)

    return {
        "hull": hull_paths,
        "olive": olive_paths,
        "boom": boom_paths,
        "wing": wing_paths,
        "sky": sky_paths,
        "dark": dark_paths,
        "steel": steel_paths,
        "soot": soot_paths,
        "pod": pod_paths,
        "rotor": rotor_paths,
        "tire": tire_paths,
    }


def build_hind_core(
    prefix: str,
    mat_camo,
    mat_main,
    mat_accent,
    mat_boom,
    mat_wing,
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
        H.add_box(f"{prefix}_DoorRail_{sd}", 0.04, 1.65, 0.05, loc=(sd * 1.00, 0.20, 1.56), mat=mat_main, parent=fus)
        H.add_box(f"{prefix}_TroopStep_{sd}", 0.14, 0.72, 0.035, loc=(sd * 0.96, 0.25, 1.08), mat=mat_dark, parent=fus)
        for yp in (-0.85, 0.15, 1.15):
            H.add_box(f"{prefix}_WinFrame_{sd}_{yp:.1f}", 0.05, 0.42, 0.34, loc=(sd * 0.99, yp, 1.96), mat=mat_accent, parent=fus)
            H.add_box(f"{prefix}_WinPane_{sd}_{yp:.1f}", 0.06, 0.34, 0.26, loc=(sd * 0.995, yp, 1.96), mat=mat_dark, parent=fus)

    # 2. STEPPED FACETED DOUBLE-CANOPY GREENHOUSE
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
    pilot_st = [
        (2.42, [(0.0, 3.28), (0.40, 3.26), (0.66, 2.96), (0.72, 2.44)]),
        (3.85, [(0.0, 3.24), (0.38, 3.22), (0.62, 2.92), (0.68, 2.40)]),
        (4.36, [(0.0, 2.92), (0.34, 2.90), (0.54, 2.70), (0.60, 2.34)]),
        (4.66, [(0.0, 2.52), (0.28, 2.52), (0.44, 2.46), (0.50, 2.32)]),
    ]
    H.build_faceted_canopy(
        prefix + "_Pilot", pilot_st, mat_glass=mat_glass, mat_frame=mat_main,
        frame_r=0.024, parent=fus, skip_frame_stations=(1,),
        add_center_post=False, solid_roof_mat=mat_main,
    )
    H.add_box(prefix + "_WiperG", 0.016, 0.36, 0.016, loc=(0.06, 6.44, 1.98), rot=(0.82, 0, -0.15), mat=mat_dark, parent=fus)
    H.add_box(prefix + "_WiperP", 0.016, 0.38, 0.016, loc=(0.06, 4.50, 2.72), rot=(0.78, 0, -0.15), mat=mat_dark, parent=fus)
    H.add_box(prefix + "_Periscope", 0.14, 0.22, 0.14, loc=(0.34, 3.85, 3.28), mat=mat_dark, parent=fus, bevel=0.01)

    H.add_cabin_interior(y_seat=3.30, z_floor=1.78, half_w=0.48, tandem=True, parent=fus)

    # 3. ENGINE DOGHOUSE + TWIN BULBOUS PZU FOD DUST SEPARATORS + LOUVERS + OIL COOLER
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
        H.add_cylinder(f"{prefix}_IntakeCollar_{sd}", 0.37, 0.39, 0.28, 22, loc=(sd * 0.44, 2.54, 3.26), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=fus)
        H.add_cylinder(f"{prefix}_IntakeHole_{sd}", 0.31, 0.31, 0.08, 20, loc=(sd * 0.44, 2.66, 3.26), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=fus)
        H.add_sphere(f"{prefix}_FODDome_{sd}", 0.35, 22, 12, scale=(1.0, 0.66, 1.0), loc=(sd * 0.44, 2.75, 3.26), mat=mat_accent, parent=fus)
        H.add_cylinder(f"{prefix}_FODRing_{sd}", 0.36, 0.36, 0.04, 22, loc=(sd * 0.44, 2.72, 3.26), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=fus, cap=False)
        H.add_louver_panel(f"{prefix}_EngVent_{sd}", 0.32, 0.78, 0.035, 7, loc=(sd * 0.94, 1.45, 3.26), rot=(0, sd * math.pi / 2, 0), mat_frame=mat_main, mat_dark=mat_dark, parent=fus)

    H.add_box(prefix + "_OilCooler", 0.62, 0.94, 0.44, loc=(0.0, -1.25, 3.72), mat=mat_main, parent=fus, bevel=0.02)
    H.add_box(prefix + "_OilGrille", 0.50, 0.06, 0.32, loc=(0.0, -0.78, 3.72), mat=mat_dark, parent=fus)

    # 4. FACETED TAILBOOM, DRIVESHAFT SPINE, ASO-2V DISPENSERS & FINS
    boom_st = [
        (-9.68, [(0.0, 2.68), (0.17, 2.66), (0.25, 2.42), (0.18, 2.20), (0.0, 2.18)]),
        (-6.00, [(0.0, 2.74), (0.28, 2.72), (0.42, 2.34), (0.30, 1.98), (0.0, 1.96)]),
        (-2.45, [(0.0, 2.82), (0.40, 2.78), (0.58, 2.24), (0.44, 1.66), (0.0, 1.62)]),
    ]
    H.loft_faceted(prefix + "_TailBoom", boom_st, mat=mat_boom, parent=fus, bevel_width=0.010, split_angle=22.0)
    spine_st = [
        (-9.20, [(0.0, 2.84), (0.10, 2.82), (0.12, 2.66), (0.0, 2.66)]),
        (-2.55, [(0.0, 3.00), (0.14, 2.98), (0.16, 2.80), (0.0, 2.80)]),
    ]
    H.loft_faceted(prefix + "_DriveSpine", spine_st, mat=mat_main, parent=fus, split_angle=22.0)

    for sd in (-1.0, 1.0):
        H.add_chaff_dispenser(f"{prefix}_ASO2V_{sd}", loc=(sd * 0.46, -4.15, 2.18), rot=(0, 0, 0 if sd > 0 else math.pi), mat_box=mat_main, mat_dark=mat_dark, parent=fus)
    H.add_towelbar_antenna(prefix + "_HFAnt", y0=-7.30, y1=-3.80, x=0.40, z=2.45, stand_off=0.14, mat=mat_dark, parent=fus)

    H.add_airfoil_fin(prefix + "_VertFin", (0.0, -8.85, 2.42), 1.38, (0.0, -10.15, 4.48), 0.74, thickness=0.14, axis='X', mat=mat_main, parent=fus)
    H.add_airfoil_fin(prefix + "_HStab_R", (0.28, -7.85, 2.38), 0.88, (1.72, -8.10, 2.38), 0.56, thickness=0.11, axis='Z', mat=mat_wing, parent=fus)
    H.add_airfoil_fin(prefix + "_HStab_L", (-0.28, -7.85, 2.38), 0.88, (-1.72, -8.10, 2.38), 0.56, thickness=0.11, axis='Z', mat=mat_wing, parent=fus)
    H.add_tube(prefix + "_TailSkid", [(0.0, -8.90, 2.22), (0.0, -9.35, 1.48), (0.0, -9.65, 2.20)], 0.042, 8, mat=mat_steel, parent=fus)


def build(out_path: str, blend_path: str | None = None) -> None:
    H.reset_scene()
    repo_root = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
    tex_dir = os.path.join(repo_root, "tools", "blender", "textures", "mi24")
    tex = generate_mi24_textures(tex_dir)

    mat_camo = H.make_pbr_mat("Mi24_Camo", *tex["hull"], cull_back=True, normal_strength=0.65)
    mat_olive = H.make_pbr_mat("Mi24_Olive", *tex["olive"], cull_back=True, normal_strength=0.55)
    mat_boom = H.make_pbr_mat("Mi24_Boom", *tex["boom"], cull_back=True, normal_strength=0.55)
    mat_wing = H.make_pbr_mat("Mi24_Wing", *tex["wing"], cull_back=True, normal_strength=0.55)
    mat_sky = H.make_pbr_mat("Mi24_Sky", *tex["sky"], cull_back=True, normal_strength=0.45)
    mat_dark = H.make_pbr_mat("Mi24_Dark", *tex["dark"], cull_back=True, normal_strength=0.5)
    mat_steel = H.make_pbr_mat("Mi24_Steel", *tex["steel"], cull_back=True, normal_strength=0.5)
    mat_soot = H.make_pbr_mat("Mi24_Soot", *tex["soot"], cull_back=True, normal_strength=0.6)
    mat_pod = H.make_pbr_mat("Mi24_Pod", *tex["pod"], cull_back=True, normal_strength=0.5)
    mat_rotor = H.make_pbr_mat("Mi24_Rotor", *tex["rotor"], cull_back=True, normal_strength=0.5)
    mat_tire = H.make_pbr_mat("Mi24_Tire", *tex["tire"], cull_back=True, normal_strength=0.7)

    # Hardware-only accents per R2
    mat_glass = H.make_mat("Mi24_Glass", color=(0.14, 0.24, 0.26), roughness=0.04, metallic=0.25, alpha=0.32, cull_back=True)
    mat_chrome = H.make_mat("Mi24_Chrome", color=(0.76, 0.78, 0.80), roughness=0.14, metallic=0.95, cull_back=True)
    mat_lens = H.make_mat("Mi24_Lens", color=(0.06, 0.15, 0.17), roughness=0.04, metallic=0.88, cull_back=True)

    fus = H.make_empty("Fuselage")
    build_hind_core(
        "Mi24", mat_camo, mat_olive, mat_olive, mat_boom, mat_wing,
        mat_glass, mat_steel, mat_dark, mat_soot, mat_lens, fus,
    )

    # Side exhaust ducts & EVU suppressors
    for sd in (-1.0, 1.0):
        H.add_cylinder(f"Mi24_Exhaust_{sd}", 0.20, 0.22, 0.65, 18, loc=(sd * 0.96, 0.40, 3.18), rot=(0, math.pi / 2 - sd * 0.25, -sd * 0.45), mat=mat_soot, parent=fus)
        H.add_box(f"Mi24_EVU_{sd}", 0.36, 1.18, 0.42, loc=(sd * 1.04, -0.05, 3.12), mat=mat_soot, parent=fus, bevel=0.025)
        H.add_louver_panel(f"Mi24_EVUSlots_{sd}", 0.30, 0.82, 0.035, 5, loc=(sd * 1.22, -0.08, 3.12), rot=(0, sd * math.pi / 2, 0), mat_frame=mat_dark, mat_dark=mat_dark, parent=fus)

    # 4. Nose Armament (YaKB-12.7 4-barrel cannon turret) + Starboard Raduga-Sh Box + Port Chin Sensor Ball
    H.add_box("Mi24_ChinTurret", 0.34, 0.48, 0.28, loc=(0.04, 6.52, 1.18), mat=mat_dark, parent=fus, bevel=0.04)
    for k in range(4):
        a = k * math.pi / 2.0
        H.add_cylinder(f"Mi24_GatlingBarrel_{k}", 0.016, 0.016, 0.94, 8, loc=(0.04 + math.cos(a) * 0.040, 7.04, 1.16 + math.sin(a) * 0.040), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=fus)
    H.add_cylinder("Mi24_GatlingClamp", 0.064, 0.064, 0.075, 12, loc=(0.04, 7.40, 1.16), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=fus)

    # Starboard Raduga-Sh rectangular guidance pod & port spherical FLIR dome (matching mi24.jpg)
    H.add_box("Mi24_RadugaPod", 0.32, 0.56, 0.30, loc=(0.32, 5.82, 1.12), mat=mat_sky, parent=fus, bevel=0.04)
    H.add_cylinder("Mi24_RadugaLens", 0.09, 0.09, 0.07, 14, loc=(0.32, 6.12, 1.12), rot=(math.pi / 2, 0, 0), mat=mat_lens, parent=fus)
    H.add_sphere("Mi24_ChinDome", 0.20, 18, 12, loc=(-0.22, 5.88, 1.04), mat=mat_dark, parent=fus)
    # Recessed landing light on port forward cheek (visible in mi24.jpg)
    H.add_cylinder("Mi24_CheekLdgRing", 0.10, 0.11, 0.08, 16, loc=(-0.56, 5.20, 1.24), rot=(math.pi / 2 + 0.18, 0, -0.16), mat=mat_steel, parent=fus)
    H.add_cylinder("Mi24_CheekLdgLens", 0.085, 0.085, 0.02, 16, loc=(-0.57, 5.24, 1.23), rot=(math.pi / 2 + 0.18, 0, -0.16), mat=mat_lens, parent=fus)
    # Angled nose air-data pitot boom with vanes
    H.add_cylinder("Mi24_AirDataBoom", 0.014, 0.022, 1.32, 8, loc=(0.34, 7.06, 1.62), rot=(math.pi / 2 + 0.16, 0, -0.08), mat=mat_steel, parent=fus)
    H.add_box("Mi24_BoomVaneH", 0.15, 0.08, 0.012, loc=(0.38, 7.56, 1.72), mat=mat_steel, parent=fus)
    H.add_box("Mi24_BoomVaneV", 0.012, 0.08, 0.15, loc=(0.38, 7.56, 1.72), mat=mat_steel, parent=fus)

    # 5. Long Anhedral Stub Wings (3 pylons/side: inner/mid B-8V20 + wingtip drop plates & Shturm ATGMs)
    for sd in (-1.0, 1.0):
        H.add_airfoil_fin(
            f"Mi24_StubWing_{sd}",
            (sd * 0.94, 0.88, 2.38), 1.78,
            (sd * 3.32, 0.32, 1.88), 1.16,
            thickness=0.12, axis='Z', mat=mat_wing, parent=fus,
        )
        H.add_box(f"Mi24_WingTipPlate_{sd}", 0.09, 1.22, 0.52, loc=(sd * 3.34, -0.22, 1.78), mat=mat_olive, parent=fus, bevel=0.01)
        for idx, (xp, zp) in enumerate(((1.68, 2.04), (2.48, 1.86))):
            H.add_wedge(f"Mi24_Pylon_{sd}_{idx}", 0.11, 0.98, 0.36, taper_x=0.8, taper_z=0.85, loc=(sd * xp, -0.05, zp), mat=mat_dark, parent=fus)
            if idx == 0:
                H.build_b8v20_pod(f"Mi24_B8Pod_{sd}", (sd * xp, -0.02, zp - 0.34), mat_pod, mat_dark, mat_steel, parent=fus)
        H.build_atgm_pair(f"Mi24_Shturm_{sd}", (sd * 3.38, -0.08, 1.54), mat_olive, mat_dark, parent=fus)

    # 6. Retractable Tricycle Gear (GearNose, GearLeft, GearRight) with Z=0 ground contact
    gear_nose = H.make_empty("GearNose", loc=(0.0, 4.45, 0.92))
    H.add_oleo_strut("NoseOleo", (0.0, 0.0, 0.0), (0.0, 0.0, -0.68), 0.062, mat_sky, mat_chrome, mat_dark, parent=gear_nose)
    for dx in (-0.15, 0.15):
        H.build_wheel(f"NoseWheel_{dx}", 0.24, 0.11, (dx, 0.0, -0.68), mat_tire=mat_tire, mat_rim=mat_steel, parent=gear_nose)

    for tag, sd in (("GearLeft", -1.0), ("GearRight", 1.0)):
        gl = H.make_empty(tag, loc=(sd * 1.12, -0.45, 1.15))
        H.add_oleo_strut(tag + "_Oleo", (0.0, 0.0, 0.0), (sd * 0.42, 0.0, -0.78), 0.066, mat_sky, mat_chrome, mat_dark, parent=gl)
        H.add_tube(tag + "_Drag", [(0.0, 0.35, -0.10), (sd * 0.42, 0.0, -0.78)], 0.040, 10, mat=mat_dark, parent=gl)
        H.build_wheel(tag + "_Wheel", 0.37, 0.22, (sd * 0.52, 0.0, -0.78), mat_tire=mat_tire, mat_rim=mat_steel, parent=gl)

    # 7. Detailed 5-Blade Articulated Main Rotor (HUB z=4.13) & 3-Blade Port Tail Rotor (TRP=(-0.38, -9.95, 4.20))
    H.build_main_rotor(
        hub_loc=(0.0, 0.15, 4.13), n_blades=5, radius=8.65, chord=0.56,
        hub_r=0.38, mast_h=0.62, mat_metal=mat_steel, mat_dark=mat_dark,
        mat_blade=mat_rotor, tip_color=(0.90, 0.85, 0.20), stripe_color=(0.78, 0.14, 0.10),
        beanie_color=(0.62, 0.74, 0.79),
    )
    H.build_tail_rotor(
        hub_loc=(-0.38, -9.95, 4.20), n_blades=3, radius=1.95, chord=0.26,
        mat_metal=mat_steel, mat_dark=mat_dark, mat_blade=mat_rotor,
        stripe_color=(0.82, 0.16, 0.10),
    )

    # 8. Light Empties
    H.make_empty("NavLeft", loc=(-3.34, -0.18, 1.88))
    H.make_empty("NavRight", loc=(3.34, -0.18, 1.88))
    H.make_empty("NavTail", loc=(0.0, -10.35, 3.60))
    H.make_empty("StrobeTop", loc=(0.0, -10.10, 4.48))
    H.make_empty("StrobeBot", loc=(0.0, -1.00, 0.86))
    H.make_empty("LandingLight", loc=(-0.57, 5.24, 1.23))

    if blend_path is None:
        blend_path = os.path.join(repo_root, "tools", "blender", "blend", "mi24.blend")
    H.triangulate_all()
    tris = sum(len(o.data.polygons) for o in bpy.data.objects if o.type == 'MESH')
    print(f"[build_mi24] Total triangles: {tris}")
    H.save_blend(blend_path)
    H.export_glb(out_path)


if __name__ == "__main__":
    repo_root = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
    build(os.path.join(repo_root, "native", "models", "mi24.glb"))
