"""Builds a reference-matched, hard-surface Mil Mi-35M (.glb & .blend) in Blender 4.2 LTS.

Visual hallmarks matched to Wikimedia Commons Mi-35M reference:
  - Faceted armored Hind-E hull in dark charcoal-grey tactical finish (2048x1024 PBR Albedo/Normal/ORM)
  - Yellow bort '54' below forward intake collar, red star & tailboom registration stencils
  - Twin-barrel NPPU-23 (GSh-23L) 23mm flexible chin cannon + black lower chin radome
  - Prominent light-grey cylindrical/ball OPS-24N EO/FLIR turret under starboard nose + Vitebsk DIRCM
  - Prominent angular baffled EVU IR exhaust suppressors aft of twin engine nacelles
  - Cropped 5.30 m stub wings with 2 pylons/side (B-8V20 20-tube pods + quad 9M120 Ataka ATGMs, no tip rails)
  - Fixed non-retractable heavy tricycle gear (Z=0 ground contact)
  - 5-blade composite swept-tip main rotor & 4-blade X-scissor tail rotor with red/white tip stripes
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
from build_mi24 import build_hind_core


def generate_mi35_textures(tex_dir: str) -> dict:
    """Generates reference-matched 2048x1024 Mi-35M dark charcoal-grey PBR texture maps."""
    os.makedirs(tex_dir, exist_ok=True)
    w, h = 2048, 1024
    img = np.ones((h, w, 4), dtype=np.float32)
    hmap = np.full((h, w), 0.5, dtype=np.float32)
    orm = np.ones((h, w, 4), dtype=np.float32)

    # Reference colors from mi35.jpg: dark charcoal-grey ("eggplant grey") tactical finish
    charcoal_base = np.array([0.24, 0.26, 0.29], dtype=np.float32)
    charcoal_dark = np.array([0.20, 0.22, 0.25], dtype=np.float32)
    belly_grey = np.array([0.33, 0.36, 0.40], dtype=np.float32)

    for c in range(3):
        img[:, :, c] = charcoal_base[c]

    yy, xx = np.mgrid[0:h, 0:w]
    u = xx / float(w)
    y_norm = yy / float(h)

    camo_n = H.fbm2d(h, w, base_freq=5, octaves=4, seed=3501)
    camo_m = np.clip((camo_n - 0.46) * 10.0, 0.0, 1.0)
    for c in range(3):
        img[:, :, c] = img[:, :, c] * (1.0 - camo_m) + charcoal_dark[c] * camo_m

    belly_mask = np.clip(1.0 - (np.abs(y_norm - 0.25) - 0.09) / 0.07, 0.0, 1.0)
    belly_mask = belly_mask * belly_mask * (3.0 - 2.0 * belly_mask)
    for c in range(3):
        img[:, :, c] = img[:, :, c] * (1.0 - belly_mask) + belly_grey[c] * belly_mask

    stations = [0.06, 0.14, 0.22, 0.30, 0.39, 0.48, 0.57, 0.66, 0.75, 0.83, 0.91]
    stringers = [0.09, 0.18, 0.27, 0.36, 0.46, 0.56, 0.66, 0.76, 0.86, 0.94]
    hatches = [
        (0.18, 0.62, 0.045, 0.05),
        (0.32, 0.84, 0.050, 0.055),
        (0.49, 0.60, 0.055, 0.05),
        (0.64, 0.82, 0.045, 0.05),
        (0.78, 0.58, 0.042, 0.048),
    ]
    H._apply_aerospace_skin_detail(img, hmap, orm, stations, stringers, hatches, rough_base=0.52, metal_base=0.14, seed=3505)

    for ev in (0.64, 0.86):
        soot = np.exp(-((u - 0.34) / 0.14) ** 2) * np.exp(-((y_norm - ev) / 0.07) ** 2) * 0.38
        img[:, :, :3] *= (1.0 - soot[:, :, None])
        orm[:, :, 1] = np.clip(orm[:, :, 1] + soot * 0.75, 0.08, 0.98)

    # Yellow bort '54' on forward hull flank below intake collar (u ~ 0.60)
    draw_flank_text(img, "54", 0.58, "port", 0.58, scale=8, color=(0.90, 0.76, 0.18), outline_color=(0.14, 0.15, 0.17), aspect_x=1.2)
    draw_flank_text(img, "54", 0.58, "starboard", 0.92, scale=8, color=(0.90, 0.76, 0.18), outline_color=(0.14, 0.15, 0.17), aspect_x=1.2)
    draw_flank_star(img, 0.18, 0.55, "port", radius=24, aspect_x=1.1)
    draw_flank_star(img, 0.18, 0.95, "starboard", radius=24, aspect_x=1.1)

    img = np.clip(img, 0.0, 1.0)
    hull_paths = (
        H.save_png(os.path.join(tex_dir, "mi35_hull_alb.png"), img, 'sRGB'),
        H.save_png(os.path.join(tex_dir, "mi35_hull_nrm.png"), H.height_to_normal(hmap, strength=2.4), 'Non-Color'),
        H.save_png(os.path.join(tex_dir, "mi35_hull_orm.png"), orm, 'Non-Color'),
    )

    # Secondary dark charcoal tactical trim (wings, cowling, frames, fin)
    th, tw = 1024, 1024
    t_img = np.ones((th, tw, 4), dtype=np.float32)
    t_hmap = np.full((th, tw), 0.5, dtype=np.float32)
    t_orm = np.ones((th, tw, 4), dtype=np.float32)
    for c in range(3):
        t_img[:, :, c] = charcoal_base[c]
    H._apply_aerospace_skin_detail(
        t_img, t_hmap, t_orm,
        [0.14, 0.30, 0.48, 0.66, 0.84], [0.16, 0.36, 0.58, 0.80],
        [(0.34, 0.24, 0.09, 0.09), (0.68, 0.64, 0.08, 0.08)],
        rough_base=0.52, metal_base=0.16, seed=3509,
    )
    t_img = np.clip(t_img, 0.0, 1.0)
    trim_paths = (
        H.save_png(os.path.join(tex_dir, "mi35_trim_alb.png"), t_img, 'sRGB'),
        H.save_png(os.path.join(tex_dir, "mi35_trim_nrm.png"), H.height_to_normal(t_hmap, strength=2.2), 'Non-Color'),
        H.save_png(os.path.join(tex_dir, "mi35_trim_orm.png"), t_orm, 'Non-Color'),
    )

    # Tailboom PBR with low-vis stencil & yellow bort/red star cues
    b_img = t_img.copy()
    b_hmap = t_hmap.copy()
    b_orm = t_orm.copy()
    draw_flank_text(b_img, "RF-95591", 0.45, "port", 0.56, scale=5, color=(0.76, 0.78, 0.82), aspect_x=0.9)
    draw_flank_text(b_img, "RF-95591", 0.45, "starboard", 0.94, scale=5, color=(0.76, 0.78, 0.82), aspect_x=0.9)
    draw_flank_star(b_img, 0.82, 0.56, "port", radius=32, aspect_x=0.85)
    draw_flank_star(b_img, 0.82, 0.94, "starboard", radius=32, aspect_x=0.85)
    b_img = np.clip(b_img, 0.0, 1.0)
    boom_paths = (
        H.save_png(os.path.join(tex_dir, "mi35_boom_alb.png"), b_img, 'sRGB'),
        H.save_png(os.path.join(tex_dir, "mi35_boom_nrm.png"), H.height_to_normal(b_hmap, strength=2.2), 'Non-Color'),
        H.save_png(os.path.join(tex_dir, "mi35_boom_orm.png"), b_orm, 'Non-Color'),
    )

    flir_paths = H.generate_hardware_pbr(tex_dir, "mi35_flir", kind="painted", base_rgb=(0.64, 0.67, 0.70), size=512, seed=3511)
    dark_paths = H.generate_hardware_pbr(tex_dir, "mi35_dark", kind="painted", base_rgb=(0.11, 0.12, 0.13), size=512, seed=3512)
    steel_paths = H.generate_hardware_pbr(tex_dir, "mi35_steel", kind="metal", base_rgb=(0.48, 0.51, 0.55), size=512, seed=3513)
    soot_paths = H.generate_hardware_pbr(tex_dir, "mi35_soot", kind="painted", base_rgb=(0.15, 0.15, 0.16), size=512, seed=3514)
    pod_paths = H.generate_hardware_pbr(tex_dir, "mi35_pod", kind="metal", base_rgb=(0.38, 0.41, 0.45), size=512, seed=3515)
    rotor_paths = H.generate_hardware_pbr(tex_dir, "mi35_rotor", kind="rotor", base_rgb=(0.16, 0.17, 0.19), accent_rgb=(0.84, 0.16, 0.12), size=512, seed=3516)
    tire_paths = H.generate_hardware_pbr(tex_dir, "mi35_tire", kind="tire", size=512, seed=3517)

    return {
        "hull": hull_paths,
        "trim": trim_paths,
        "boom": boom_paths,
        "flir": flir_paths,
        "dark": dark_paths,
        "steel": steel_paths,
        "soot": soot_paths,
        "pod": pod_paths,
        "rotor": rotor_paths,
        "tire": tire_paths,
    }


def build(out_path: str, blend_path: str | None = None) -> None:
    H.reset_scene()
    repo_root = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
    tex_dir = os.path.join(repo_root, "tools", "blender", "textures", "mi35")
    tex = generate_mi35_textures(tex_dir)

    mat_slate = H.make_pbr_mat("Mi35_Slate", *tex["hull"], cull_back=True, normal_strength=0.65)
    mat_body = H.make_pbr_mat("Mi35_Body", *tex["trim"], cull_back=True, normal_strength=0.55)
    mat_boom = H.make_pbr_mat("Mi35_Boom", *tex["boom"], cull_back=True, normal_strength=0.55)
    mat_flir = H.make_pbr_mat("Mi35_FLIRBody", *tex["flir"], cull_back=True, normal_strength=0.45)
    mat_dark = H.make_pbr_mat("Mi35_Dark", *tex["dark"], cull_back=True, normal_strength=0.5)
    mat_steel = H.make_pbr_mat("Mi35_Steel", *tex["steel"], cull_back=True, normal_strength=0.5)
    mat_soot = H.make_pbr_mat("Mi35_Soot", *tex["soot"], cull_back=True, normal_strength=0.6)
    mat_pod = H.make_pbr_mat("Mi35_Pod", *tex["pod"], cull_back=True, normal_strength=0.5)
    mat_rotor = H.make_pbr_mat("Mi35_Rotor", *tex["rotor"], cull_back=True, normal_strength=0.5)
    mat_tire = H.make_pbr_mat("Mi35_Tire", *tex["tire"], cull_back=True, normal_strength=0.7)

    # Hardware-only accents per R2
    mat_glass = H.make_mat("Mi35_Glass", color=(0.12, 0.20, 0.24), roughness=0.03, metallic=0.28, alpha=0.32, cull_back=True)
    mat_chrome = H.make_mat("Mi35_Chrome", color=(0.76, 0.78, 0.80), roughness=0.14, metallic=0.95, cull_back=True)
    mat_lens = H.make_mat("Mi35_FLIRLens", color=(0.06, 0.16, 0.20), roughness=0.04, metallic=0.90, cull_back=True)

    fus = H.make_empty("Fuselage")
    build_hind_core(
        "Mi35", mat_slate, mat_body, mat_body, mat_boom, mat_body,
        mat_glass, mat_steel, mat_dark, mat_soot, mat_lens, fus,
    )

    # Signature large angular baffled EVU IR exhaust suppressors on both flanks
    for sd in (-1.0, 1.0):
        H.add_box(f"Mi35_EVU_{sd}", 0.44, 1.54, 0.50, loc=(sd * 1.08, 0.05, 3.16), mat=mat_soot, parent=fus, bevel=0.025)
        H.add_louver_panel(f"Mi35_EVUBaffle_{sd}", 0.38, 1.15, 0.04, 7, loc=(sd * 1.30, 0.00, 3.16), rot=(0, sd * math.pi / 2, 0), mat_frame=mat_dark, mat_dark=mat_dark, parent=fus)
        H.add_box(f"Mi35_EVUMouth_{sd}", 0.28, 0.42, 0.36, loc=(sd * 1.24, -0.58, 3.14), mat=mat_dark, parent=fus)

    # 4. Nose: NPPU-23 Twin-Barrel 23mm Cannon + Black Chin Radome + Light-Grey OPS-24N EO/FLIR Turret
    H.add_box("Mi35_NPPU23Base", 0.36, 0.52, 0.28, loc=(0.0, 6.38, 1.14), mat=mat_dark, parent=fus, bevel=0.025)
    H.add_box("Mi35_NPPU23Guard", 0.22, 0.34, 0.14, loc=(0.0, 6.72, 1.12), mat=mat_body, parent=fus)
    for dx in (-0.052, 0.052):
        H.add_cylinder(f"Mi35_GSh23Barrel_{dx}", 0.022, 0.026, 1.06, 10, loc=(dx, 7.05, 1.10), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=fus)
        H.add_cylinder(f"Mi35_GSh23Muzzle_{dx}", 0.034, 0.034, 0.12, 10, loc=(dx, 7.56, 1.10), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=fus)
    # Black chin radome under nose cannon (mi35.jpg)
    H.add_sphere("Mi35_ChinRadome", 0.22, 18, 12, scale=(0.95, 1.25, 0.72), loc=(0.0, 6.26, 0.94), mat=mat_dark, parent=fus)

    # Large cylindrical/spherical light-grey OPS-24N gyro-stabilized EO/FLIR turret under starboard/port nose
    H.add_cylinder("Mi35_FLIRUpperCyl", 0.21, 0.22, 0.28, 20, loc=(0.32, 5.46, 1.24), mat=mat_flir, parent=fus)
    H.add_sphere("Mi35_FLIRBall", 0.24, 22, 14, loc=(0.32, 5.46, 1.00), mat=mat_flir, parent=fus)
    H.add_box("Mi35_FLIRBezel", 0.22, 0.10, 0.18, loc=(0.32, 5.66, 1.00), mat=mat_dark, parent=fus, bevel=0.01)
    H.add_cylinder("Mi35_FLIRWindow", 0.074, 0.074, 0.08, 16, loc=(0.27, 5.70, 1.00), rot=(math.pi / 2, 0, 0), mat=mat_lens, parent=fus)
    H.add_cylinder("Mi35_FLIRLaser", 0.048, 0.048, 0.08, 14, loc=(0.37, 5.70, 1.00), rot=(math.pi / 2, 0, 0), mat=mat_lens, parent=fus)

    H.add_box("Mi35_LeftSensor", 0.24, 0.40, 0.20, loc=(-0.34, 5.62, 1.15), mat=mat_dark, parent=fus, bevel=0.03)
    for sd in (-1.0, 1.0):
        H.add_cylinder(f"Mi35_DIRCMMount_{sd}", 0.10, 0.12, 0.18, 12, loc=(sd * 0.58, -1.95, 1.12), mat=mat_dark, parent=fus)
        H.add_sphere(f"Mi35_DIRCM_{sd}", 0.14, 16, 10, loc=(sd * 0.58, -1.95, 0.98), mat=mat_body, parent=fus)
    H.add_cylinder("Mi35_AirDataBoom", 0.014, 0.022, 1.20, 8, loc=(0.36, 7.00, 1.58), rot=(math.pi / 2 + 0.05, 0, -0.05), mat=mat_steel, parent=fus)

    # 5. Cropped Mi-35M Stub Wings (2 pylons/side, no wingtip rails)
    for sd in (-1.0, 1.0):
        H.add_airfoil_fin(
            f"Mi35_ShortWing_{sd}",
            (sd * 0.94, 0.82, 2.38), 1.68,
            (sd * 2.64, 0.42, 2.02), 1.24,
            thickness=0.12, axis='Z', mat=mat_body, parent=fus,
        )
        H.add_box(f"Mi35_WingCap_{sd}", 0.10, 1.24, 0.28, loc=(sd * 2.66, -0.18, 2.00), mat=mat_dark, parent=fus, bevel=0.015)
        H.add_wedge(f"Mi35_PylonIn_{sd}", 0.11, 0.94, 0.36, taper_x=0.8, taper_z=0.85, loc=(sd * 1.58, -0.04, 2.04), mat=mat_dark, parent=fus)
        H.build_b8v20_pod(f"Mi35_B8Pod_{sd}", (sd * 1.58, 0.0, 1.70), mat_pod, mat_dark, mat_steel, parent=fus)
        H.add_wedge(f"Mi35_PylonOut_{sd}", 0.11, 0.90, 0.36, taper_x=0.8, taper_z=0.85, loc=(sd * 2.35, -0.08, 1.88), mat=mat_dark, parent=fus)
        H.build_atgm_pair(f"Mi35_AtakaTop_{sd}", (sd * 2.35, -0.05, 1.64), mat_body, mat_dark, parent=fus)
        H.build_atgm_pair(f"Mi35_AtakaBot_{sd}", (sd * 2.35, -0.05, 1.44), mat_body, mat_dark, parent=fus)

    # 6. Fixed Non-Retractable Heavy Tricycle Gear (Z=0 ground contact)
    gear = H.make_empty("LandingGear")
    H.add_oleo_strut("Mi35_NoseOleo", (0.0, 4.45, 1.02), (0.0, 4.45, 0.25), 0.072, mat_body, mat_chrome, mat_dark, parent=gear)
    H.add_tube("Mi35_NoseBrace", [(0.0, 4.95, 0.96), (0.0, 4.45, 0.44)], 0.042, 10, mat=mat_dark, parent=gear)
    for dx in (-0.16, 0.16):
        H.build_wheel(f"Mi35_NoseWheel_{dx}", 0.25, 0.12, (dx, 4.45, 0.25), mat_tire=mat_tire, mat_rim=mat_steel, parent=gear)
    for sd in (-1.0, 1.0):
        H.add_oleo_strut(f"Mi35_MainOleo_{sd}", (sd * 0.96, -0.45, 1.18), (sd * 1.56, -0.45, 0.39), 0.078, mat_body, mat_chrome, mat_dark, parent=gear)
        H.add_tube(f"Mi35_MainBraceF_{sd}", [(sd * 0.96, 0.18, 0.96), (sd * 1.54, -0.45, 0.39)], 0.048, 10, mat=mat_dark, parent=gear)
        H.add_tube(f"Mi35_MainBraceR_{sd}", [(sd * 0.96, -1.08, 0.96), (sd * 1.54, -0.45, 0.39)], 0.048, 10, mat=mat_dark, parent=gear)
        H.build_wheel(f"Mi35_MainWheel_{sd}", 0.39, 0.24, (sd * 1.66, -0.45, 0.39), mat_tire=mat_tire, mat_rim=mat_steel, parent=gear)

    # 7. Composite Swept-Tip 5-Blade Main Rotor (HUB z=4.13) & 4-Blade X-Scissor Tail Rotor (TRP=(-0.38,-9.95,4.20))
    H.build_main_rotor(
        hub_loc=(0.0, 0.15, 4.13), n_blades=5, radius=8.65, chord=0.56,
        hub_r=0.40, mast_h=0.62, mat_metal=mat_steel, mat_dark=mat_dark,
        mat_blade=mat_rotor, tip_color=(0.88, 0.88, 0.86), stripe_color=(0.82, 0.14, 0.10),
        sweep_tip=True,
    )
    H.build_tail_rotor(
        hub_loc=(-0.38, -9.95, 4.20), n_blades=4, radius=1.92, chord=0.23,
        x_scissor=True, mat_metal=mat_steel, mat_dark=mat_dark,
        mat_blade=mat_rotor, stripe_color=(0.85, 0.16, 0.10),
    )

    # 8. Light Empties
    H.make_empty("NavLeft", loc=(-2.66, -0.18, 2.00))
    H.make_empty("NavRight", loc=(2.66, -0.18, 2.00))
    H.make_empty("NavTail", loc=(0.0, -10.35, 3.60))
    H.make_empty("StrobeTop", loc=(0.0, -10.10, 4.48))
    H.make_empty("StrobeBot", loc=(0.0, -1.00, 0.86))
    H.make_empty("LandingLight", loc=(0.0, 5.20, 0.98))

    if blend_path is None:
        blend_path = os.path.join(repo_root, "tools", "blender", "blend", "mi35.blend")
    H.triangulate_all()
    tris = sum(len(o.data.polygons) for o in bpy.data.objects if o.type == 'MESH')
    print(f"[build_mi35] Total triangles: {tris}")
    H.save_blend(blend_path)
    H.export_glb(out_path)


if __name__ == "__main__":
    repo_root = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
    build(os.path.join(repo_root, "native", "models", "mi35.glb"))
