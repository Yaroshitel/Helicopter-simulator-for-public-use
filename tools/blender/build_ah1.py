"""Builds a reference-matched, hard-surface Bell AH-1W SuperCobra (.glb & .blend) in Blender 4.2 LTS.

Visual hallmarks matched to Wikimedia Commons HMLA-167 AH-1W reference:
  - Razor-slim (~0.99 m wide) flat-sided multi-chine armored tandem gunship hull
  - USMC two-tone tactical light/medium ghost grey PBR livery (2048x1024 Albedo/Normal/ORM)
    with low-vis '45' bort, USMC emblem, 'MARINES' tailboom lettering & red/black squadron check
  - Angular flat-pane stepped tandem canopy with dark mullions, wipers & top/bottom wire cutters
  - Snub nose M65/NTS EO turret + under-chin A/A49E-7 M197 3-barrel 20mm Gatling turret
  - Wide-spaced twin GE T700 upper nacelles with upturned IR exhaust ducts & AN/ALQ-144 jammer
  - Swept stub wings with olive-green M261 19-tube Hydra pods & quad Hellfire/TOW racks
  - Compact low tubular skids (Z=0 ground contact)
  - 2-blade wide-chord teetering main rotor (HUB z=3.60) & starboard (+X) 2-blade tail rotor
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


def generate_ah1_textures(tex_dir: str) -> dict:
    """Generates reference-matched 2048x1024 AH-1W USMC ghost-grey PBR texture maps."""
    os.makedirs(tex_dir, exist_ok=True)
    w, h = 2048, 1024
    img = np.ones((h, w, 4), dtype=np.float32)
    hmap = np.full((h, w), 0.5, dtype=np.float32)
    orm = np.ones((h, w, 4), dtype=np.float32)

    # Reference USMC ghost grey tones from ah1.jpg
    light_grey = np.array([0.50, 0.53, 0.56], dtype=np.float32)
    med_grey = np.array([0.40, 0.43, 0.47], dtype=np.float32)

    for c in range(3):
        img[:, :, c] = light_grey[c]

    yy, xx = np.mgrid[0:h, 0:w]
    u = xx / float(w)
    y_norm = yy / float(h)

    # Upper deck & upper flanks medium ghost grey (y_norm ~ 0.58..0.92), lighter grey lower flanks/belly
    upper_dist = np.abs(y_norm - 0.75)
    upper_mask = np.clip(1.0 - (upper_dist - 0.14) / 0.08, 0.0, 1.0)
    upper_mask = upper_mask * upper_mask * (3.0 - 2.0 * upper_mask)
    for c in range(3):
        img[:, :, c] = img[:, :, c] * (1.0 - upper_mask) + med_grey[c] * upper_mask

    # Organic tactical weathering
    weath = H.fbm2d(h, w, base_freq=6, octaves=4, seed=101)
    img[:, :, :3] *= (0.94 + weath[:, :, None] * 0.10)

    stations = [0.06, 0.15, 0.24, 0.34, 0.44, 0.54, 0.64, 0.74, 0.84, 0.93]
    stringers = [0.08, 0.18, 0.28, 0.38, 0.48, 0.58, 0.68, 0.78, 0.88, 0.95]
    hatches = [
        (0.22, 0.60, 0.045, 0.05),
        (0.38, 0.86, 0.050, 0.055),
        (0.56, 0.58, 0.055, 0.05),
        (0.74, 0.84, 0.045, 0.05),
    ]
    H._apply_aerospace_skin_detail(img, hmap, orm, stations, stringers, hatches, rough_base=0.58, metal_base=0.12, seed=105)

    for ev in (0.64, 0.86):
        soot = np.exp(-((u - 0.18) / 0.12) ** 2) * np.exp(-((y_norm - ev) / 0.06) ** 2) * 0.28
        img[:, :, :3] *= (1.0 - soot[:, :, None])
        orm[:, :, 1] = np.clip(orm[:, :, 1] + soot * 0.70, 0.08, 0.98)

    # Low-vis '45' bort on forward flank below canopy (u ~ 0.72)
    draw_flank_text(img, "45", 0.72, "port", 0.56, scale=7, color=(0.24, 0.27, 0.30), aspect_x=0.9)
    draw_flank_text(img, "45", 0.72, "starboard", 0.94, scale=7, color=(0.24, 0.27, 0.30), aspect_x=0.9)

    img = np.clip(img, 0.0, 1.0)
    hull_paths = (
        H.save_png(os.path.join(tex_dir, "ah1_hull_alb.png"), img, 'sRGB'),
        H.save_png(os.path.join(tex_dir, "ah1_hull_nrm.png"), H.height_to_normal(hmap, strength=2.2), 'Non-Color'),
        H.save_png(os.path.join(tex_dir, "ah1_hull_orm.png"), orm, 'Non-Color'),
    )

    # Upper medium ghost grey PBR (cowling, wings, fin)
    th, tw = 1024, 1024
    t_img = np.ones((th, tw, 4), dtype=np.float32)
    t_hmap = np.full((th, tw), 0.5, dtype=np.float32)
    t_orm = np.ones((th, tw, 4), dtype=np.float32)
    for c in range(3):
        t_img[:, :, c] = med_grey[c]
    H._apply_aerospace_skin_detail(
        t_img, t_hmap, t_orm,
        [0.14, 0.30, 0.48, 0.66, 0.84], [0.16, 0.36, 0.58, 0.80],
        [(0.34, 0.24, 0.09, 0.09), (0.68, 0.64, 0.08, 0.08)],
        rough_base=0.58, metal_base=0.14, seed=108,
    )
    t_img = np.clip(t_img, 0.0, 1.0)
    top_paths = (
        H.save_png(os.path.join(tex_dir, "ah1_top_alb.png"), t_img, 'sRGB'),
        H.save_png(os.path.join(tex_dir, "ah1_top_nrm.png"), H.height_to_normal(t_hmap, strength=2.0), 'Non-Color'),
        H.save_png(os.path.join(tex_dir, "ah1_top_orm.png"), t_orm, 'Non-Color'),
    )

    # Nacelle PBR with HMLA-167 red & black 2x2 squadron check emblem (ah1.jpg)
    n_img = t_img.copy()
    n_hmap = t_hmap.copy()
    n_orm = t_orm.copy()
    for (yn, rev) in ((0.56, False), (0.94, True)):
        cx = int(0.32 * tw)
        cy = int(yn * th)
        sz = 18
        for r_i, c_i, col in (
            (0, 0, (0.78, 0.14, 0.12)),
            (0, 1, (0.12, 0.12, 0.13)),
            (1, 0, (0.12, 0.12, 0.13)),
            (1, 1, (0.78, 0.14, 0.12)),
        ):
            y0 = cy - sz + (1 - r_i if not rev else r_i) * sz
            x0 = cx - sz + c_i * sz
            n_img[y0:y0 + sz, x0:x0 + sz, :3] = col
    n_img = np.clip(n_img, 0.0, 1.0)
    nac_paths = (
        H.save_png(os.path.join(tex_dir, "ah1_nac_alb.png"), n_img, 'sRGB'),
        H.save_png(os.path.join(tex_dir, "ah1_nac_nrm.png"), H.height_to_normal(n_hmap, strength=2.0), 'Non-Color'),
        H.save_png(os.path.join(tex_dir, "ah1_nac_orm.png"), n_orm, 'Non-Color'),
    )

    # Tailboom PBR with low-vis 'MARINES' stencil
    b_img = t_img.copy()
    b_hmap = t_hmap.copy()
    b_orm = t_orm.copy()
    byy, _ = np.mgrid[0:th, 0:tw]
    byn = byy / float(th)
    bm = np.clip(1.0 - (np.abs(byn - 0.25) - 0.08) / 0.08, 0.0, 1.0)
    for c in range(3):
        b_img[:, :, c] = b_img[:, :, c] * (1.0 - bm) + light_grey[c] * bm
    draw_flank_text(b_img, "MARINES", 0.62, "port", 0.56, scale=6, color=(0.24, 0.27, 0.30), aspect_x=0.85)
    draw_flank_text(b_img, "MARINES", 0.62, "starboard", 0.94, scale=6, color=(0.24, 0.27, 0.30), aspect_x=0.85)
    b_img = np.clip(b_img, 0.0, 1.0)
    boom_paths = (
        H.save_png(os.path.join(tex_dir, "ah1_boom_alb.png"), b_img, 'sRGB'),
        H.save_png(os.path.join(tex_dir, "ah1_boom_nrm.png"), H.height_to_normal(b_hmap, strength=2.0), 'Non-Color'),
        H.save_png(os.path.join(tex_dir, "ah1_boom_orm.png"), b_orm, 'Non-Color'),
    )

    panel_paths = H.generate_hardware_pbr(tex_dir, "ah1_panel", kind="painted", base_rgb=(0.34, 0.37, 0.41), size=512, seed=110)
    dark_paths = H.generate_hardware_pbr(tex_dir, "ah1_dark", kind="painted", base_rgb=(0.12, 0.13, 0.14), size=512, seed=111)
    steel_paths = H.generate_hardware_pbr(tex_dir, "ah1_steel", kind="metal", base_rgb=(0.50, 0.53, 0.57), size=512, seed=112)
    exh_paths = H.generate_hardware_pbr(tex_dir, "ah1_exh", kind="metal", base_rgb=(0.28, 0.26, 0.25), size=512, seed=113)
    pod_paths = H.generate_hardware_pbr(tex_dir, "ah1_pod_olive", kind="painted", base_rgb=(0.29, 0.33, 0.23), size=512, seed=114)
    band_paths = H.generate_hardware_pbr(tex_dir, "ah1_band", kind="painted", base_rgb=(0.86, 0.72, 0.12), size=512, seed=115)
    rotor_paths = H.generate_hardware_pbr(tex_dir, "ah1_rotor", kind="rotor", base_rgb=(0.15, 0.16, 0.17), accent_rgb=(0.84, 0.16, 0.12), size=512, seed=116)

    return {
        "hull": hull_paths,
        "top": top_paths,
        "nac": nac_paths,
        "boom": boom_paths,
        "panel": panel_paths,
        "dark": dark_paths,
        "steel": steel_paths,
        "exh": exh_paths,
        "pod": pod_paths,
        "band": band_paths,
        "rotor": rotor_paths,
    }


def build(out_path: str, blend_path: str | None = None) -> None:
    H.reset_scene()
    repo_root = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
    tex_dir = os.path.join(repo_root, "tools", "blender", "textures", "ah1")
    tex = generate_ah1_textures(tex_dir)

    mat_grey = H.make_pbr_mat("AH1_Grey", *tex["hull"], cull_back=True, normal_strength=0.60)
    mat_top = H.make_pbr_mat("AH1_TopGrey", *tex["top"], cull_back=True, normal_strength=0.55)
    mat_nac = H.make_pbr_mat("AH1_Nacelle", *tex["nac"], cull_back=True, normal_strength=0.55)
    mat_boom = H.make_pbr_mat("AH1_Boom", *tex["boom"], cull_back=True, normal_strength=0.55)
    mat_panel = mat_top  # Share upper ghost-grey PBR to keep material count well below 22
    mat_dark = H.make_pbr_mat("AH1_Dark", *tex["dark"], cull_back=True, normal_strength=0.50)
    mat_steel = H.make_pbr_mat("AH1_Steel", *tex["steel"], cull_back=True, normal_strength=0.50)
    mat_exh = H.make_pbr_mat("AH1_Exhaust", *tex["exh"], cull_back=True, normal_strength=0.50)
    mat_pod = H.make_pbr_mat("AH1_PodOlive", *tex["pod"], cull_back=True, normal_strength=0.55)
    mat_band = mat_dark  # Share matte dark hardware PBR
    mat_rotor = H.make_pbr_mat("AH1_Rotor", *tex["rotor"], cull_back=True, normal_strength=0.50)

    # Hardware-only accents per R2
    mat_glass = H.make_mat("AH1_Glass", color=(0.10, 0.17, 0.21), roughness=0.03, metallic=0.30, alpha=0.32, cull_back=True)
    mat_lens = H.make_mat("AH1_Lens", color=(0.06, 0.16, 0.17), roughness=0.04, metallic=0.90, cull_back=True)
    mat_jam = H.make_mat("AH1_Jammer", color=(0.55, 0.12, 0.12), roughness=0.22, metallic=0.65, cull_back=True)

    fus = H.make_empty("Fuselage")

    # 1. RAZOR-SLIM FLAT-SIDED MULTI-CHINE COBRA FUSELAGE (~0.99 m wide)
    hull_st = [
        (-2.40, [(0.0, 2.38), (0.24, 2.36), (0.34, 2.02), (0.32, 1.56), (0.22, 1.40), (0.0, 1.38)]),
        (-1.35, [(0.0, 2.66), (0.38, 2.64), (0.48, 2.12), (0.46, 1.18), (0.34, 0.98), (0.0, 0.96)]),
        (0.05,  [(0.0, 2.76), (0.42, 2.74), (0.50, 2.14), (0.48, 1.08), (0.36, 0.90), (0.0, 0.88)]),
        (0.85,  [(0.0, 2.68), (0.40, 2.66), (0.49, 2.08), (0.47, 1.08), (0.35, 0.90), (0.0, 0.88)]),
        (1.15,  [(0.0, 2.02), (0.42, 2.02), (0.49, 1.88), (0.47, 1.08), (0.35, 0.90), (0.0, 0.88)]),
        (2.45,  [(0.0, 1.86), (0.40, 1.86), (0.47, 1.72), (0.45, 1.10), (0.34, 0.92), (0.0, 0.90)]),
        (3.75,  [(0.0, 1.70), (0.36, 1.70), (0.43, 1.56), (0.40, 1.14), (0.30, 0.98), (0.0, 0.96)]),
        (4.52,  [(0.0, 1.60), (0.28, 1.58), (0.35, 1.44), (0.33, 1.20), (0.24, 1.08), (0.0, 1.06)]),
        (4.92,  [(0.0, 1.50), (0.19, 1.48), (0.23, 1.38), (0.21, 1.24), (0.14, 1.18), (0.0, 1.16)]),
    ]
    H.loft_faceted("AH1_MainHull", hull_st, mat=mat_grey, parent=fus, bevel_width=0.012, split_angle=22.0, open_top_y=(1.12, 4.55))

    for sd in (-1.0, 1.0):
        H.add_louver_panel(f"AH1_AmmoVent_{sd}", 0.22, 0.56, 0.025, 5, loc=(sd * 0.48, 2.85, 1.36), rot=(0, sd * math.pi / 2, 0), mat_frame=mat_top, mat_dark=mat_dark, parent=fus)

    # 2. CHISELED FLAT-PANE STEPPED TANDEM COBRA CANOPY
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
        frame_r=0.020, parent=fus, skip_frame_stations=(1,),
        add_center_post=False, solid_roof_mat=mat_panel,
    )
    H.add_box("AH1_WiperF", 0.014, 0.30, 0.014, loc=(0.05, 4.38, 1.80), rot=(0.82, 0, -0.14), mat=mat_dark, parent=fus)
    H.add_box("AH1_WiperR", 0.014, 0.30, 0.014, loc=(0.05, 2.38, 2.64), rot=(0.74, 0, -0.12), mat=mat_dark, parent=fus)
    H.add_cabin_interior(y_seat=1.42, z_floor=1.34, half_w=0.38, tandem=True, parent=fus)

    # 3. M65/NTS EO NOSE TURRET & A/A49E-7 M197 3-BARREL 20MM GATLING CHIN TURRET
    H.add_box("AH1_NTSBox", 0.36, 0.42, 0.28, loc=(0.0, 4.92, 1.34), mat=mat_top, parent=fus, bevel=0.02)
    H.add_box("AH1_NTSVisor", 0.38, 0.12, 0.04, loc=(0.0, 5.12, 1.48), mat=mat_panel, parent=fus)
    H.add_box("AH1_NTSRecess", 0.24, 0.06, 0.18, loc=(0.0, 5.11, 1.34), mat=mat_dark, parent=fus)
    H.add_cylinder("AH1_NTSLens1", 0.072, 0.072, 0.08, 16, loc=(-0.06, 5.12, 1.34), rot=(math.pi / 2, 0, 0), mat=mat_lens, parent=fus)
    H.add_cylinder("AH1_NTSLens2", 0.058, 0.058, 0.08, 16, loc=(0.06, 5.12, 1.34), rot=(math.pi / 2, 0, 0), mat=mat_lens, parent=fus)

    H.add_cylinder("AH1_TurretCollar", 0.22, 0.24, 0.12, 16, loc=(0.0, 4.24, 1.06), mat=mat_panel, parent=fus)
    H.add_box("AH1_TurretDrum", 0.34, 0.48, 0.24, loc=(0.0, 4.30, 0.90), mat=mat_dark, parent=fus, bevel=0.03)
    for k in range(3):
        a = k * (2.0 * math.pi / 3.0)
        H.add_cylinder(f"AH1_M197Barrel_{k}", 0.018, 0.020, 1.18, 8, loc=(math.cos(a) * 0.036, 5.02, 0.88 + math.sin(a) * 0.036), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=fus)
    for yc in (5.05, 5.48):
        H.add_cylinder(f"AH1_M197Clamp_{yc:.2f}", 0.058, 0.058, 0.07, 12, loc=(0.0, yc, 0.88), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=fus)

    # 4. WIDE-SPACED TWIN GE T700 NACELLES, UPTURNED IR EXHAUST DUCTS & AN/ALQ-144 JAMMER
    eng_st = [
        (-2.38, [(0.0, 2.66), (0.20, 2.64), (0.28, 2.42), (0.22, 2.26), (0.0, 2.26)]),
        (-1.55, [(0.0, 2.98), (0.42, 2.96), (0.58, 2.62), (0.50, 2.22), (0.0, 2.22)]),
        (-0.30, [(0.0, 3.08), (0.46, 3.06), (0.64, 2.68), (0.54, 2.26), (0.0, 2.26)]),
        (0.58,  [(0.0, 2.98), (0.40, 2.96), (0.54, 2.64), (0.46, 2.34), (0.0, 2.34)]),
        (1.06,  [(0.0, 2.76), (0.18, 2.74), (0.24, 2.58), (0.18, 2.46), (0.0, 2.46)]),
    ]
    H.loft_faceted("AH1_EngineDeck", eng_st, mat=mat_nac, parent=fus, bevel_width=0.014, split_angle=22.0)

    # AN/ALQ-144 IR jammer cylinder atop rear engine deck (distinctive red/amber beacon in ah1.jpg)
    H.add_cylinder("AH1_IRJamBase", 0.14, 0.16, 0.10, 16, loc=(0.0, -1.40, 2.98), mat=mat_dark, parent=fus)
    H.add_cylinder("AH1_IRJamCore", 0.12, 0.12, 0.16, 16, loc=(0.0, -1.40, 3.10), mat=mat_jam, parent=fus)
    H.add_cylinder("AH1_IRJamCap", 0.08, 0.13, 0.06, 16, loc=(0.0, -1.40, 3.20), mat=mat_dark, parent=fus)

    for sd in (-1.0, 1.0):
        H.add_box(f"AH1_IntakeBox_{sd}", 0.26, 0.48, 0.36, loc=(sd * 0.50, 0.26, 2.66), mat=mat_panel, parent=fus, bevel=0.015)
        H.add_cylinder(f"AH1_IntakeMouth_{sd}", 0.16, 0.17, 0.16, 16, loc=(sd * 0.50, 0.50, 2.66), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=fus)
        H.add_louver_panel(f"AH1_EngVent_{sd}", 0.26, 0.72, 0.03, 6, loc=(sd * 0.62, -0.70, 2.64), rot=(0, sd * math.pi / 2, 0), mat_frame=mat_top, mat_dark=mat_dark, parent=fus)
        # Upturned & flared T700 IR exhaust duct
        H.add_box(f"AH1_ExhShroud_{sd}", 0.30, 0.72, 0.34, loc=(sd * 0.42, -1.96, 2.70), rot=(-0.18, 0, -sd * 0.10), mat=mat_panel, parent=fus, bevel=0.02)
        H.add_cylinder(f"AH1_ExhPipe_{sd}", 0.14, 0.15, 0.55, 16, loc=(sd * 0.44, -2.14, 2.74), rot=(math.pi / 2 - 0.24, 0, -sd * 0.12), mat=mat_exh, parent=fus)

    # 5. SWEPT STUB WINGS + OLIVE HYDRA 19-TUBE PODS & QUAD HELLFIRE/TOW RACKS
    for sd in (-1.0, 1.0):
        H.add_airfoil_fin(
            f"AH1_Wing_{sd}",
            (sd * 0.46, 0.68, 1.72), 1.44,
            (sd * 1.66, 0.28, 1.62), 0.94,
            thickness=0.11, axis='Z', mat=mat_top, parent=fus,
        )
        H.add_box(f"AH1_WingCap_{sd}", 0.08, 0.96, 0.16, loc=(sd * 1.68, -0.18, 1.62), mat=mat_panel, parent=fus, bevel=0.01)
        H.add_wedge(f"AH1_PylonIn_{sd}", 0.095, 0.84, 0.32, taper_x=0.8, taper_z=0.85, loc=(sd * 0.96, -0.02, 1.48), mat=mat_dark, parent=fus)
        H.build_hydra_pod(f"AH1_Hydra_{sd}", (sd * 0.96, 0.04, 1.20), mat_pod, mat_dark, mat_steel, parent=fus)
        H.add_wedge(f"AH1_PylonOut_{sd}", 0.095, 0.84, 0.32, taper_x=0.8, taper_z=0.85, loc=(sd * 1.54, -0.08, 1.44), mat=mat_dark, parent=fus)
        H.build_hellfire_rack(f"AH1_Missiles_{sd}", (sd * 1.54, -0.02, 1.16), mat_dark, mat_dark, mat_band, mat_lens, parent=fus)

    # 6. FACETED TAPERED TAILBOOM + DRIVESHAFT SPINE + CHAFF BOX + ELEVATORS + SWEPT FIN
    # Real AH-1W mast-to-tail-rotor separation is 9.05-9.15 m (fixes -480mm main-vs-tail rotor overlap -> +290mm clear!)
    boom_st = [
        (-8.78, [(0.0, 2.28), (0.11, 2.26), (0.16, 2.08), (0.11, 1.94), (0.0, 1.92)]),
        (-5.50, [(0.0, 2.38), (0.18, 2.36), (0.27, 2.02), (0.20, 1.70), (0.0, 1.68)]),
        (-2.25, [(0.0, 2.48), (0.28, 2.46), (0.38, 1.96), (0.30, 1.42), (0.0, 1.38)]),
    ]
    H.loft_faceted("AH1_TailBoom", boom_st, mat=mat_boom, parent=fus, bevel_width=0.008, split_angle=22.0)
    spine_st = [
        (-8.42, [(0.0, 2.40), (0.07, 2.38), (0.09, 2.26), (0.0, 2.26)]),
        (-2.35, [(0.0, 2.62), (0.10, 2.60), (0.12, 2.46), (0.0, 2.46)]),
    ]
    H.loft_faceted("AH1_DriveSpine", spine_st, mat=mat_panel, parent=fus, split_angle=22.0)

    H.add_chaff_dispenser("AH1_M130Chaff", loc=(-0.28, -4.65, 2.08), rot=(0, 0, math.pi), mat_box=mat_top, mat_dark=mat_dark, parent=fus)
    H.add_towelbar_antenna("AH1_HFAnt", y0=-6.85, y1=-3.25, x=0.28, z=2.04, stand_off=0.12, mat=mat_dark, parent=fus)

    H.add_airfoil_fin("AH1_HStab_R", (0.22, -6.05, 2.04), 0.70, (1.28, -6.35, 2.04), 0.46, thickness=0.10, axis='Z', mat=mat_top, parent=fus)
    H.add_airfoil_fin("AH1_HStab_L", (-0.22, -6.05, 2.04), 0.70, (-1.28, -6.35, 2.04), 0.46, thickness=0.10, axis='Z', mat=mat_top, parent=fus)
    H.add_airfoil_fin("AH1_VertFin", (0.0, -7.98, 2.08), 1.24, (0.0, -9.12, 3.85), 0.68, thickness=0.13, axis='X', mat=mat_top, parent=fus)
    H.add_tube("AH1_TailSkid", [(0.0, -8.20, 1.90), (0.0, -8.62, 1.38), (0.0, -8.84, 1.92)], 0.028, 8, mat=mat_steel, parent=fus)

    H.add_wire_cutter("AH1_WSPS_Top", loc=(0.0, 2.22, 2.76), top=True, mat=mat_dark, parent=fus)
    H.add_wire_cutter("AH1_WSPS_Bot", loc=(0.0, 3.45, 0.90), top=False, mat=mat_dark, parent=fus)
    H.add_wedge("AH1_UHFBlade", 0.020, 0.22, 0.32, taper_x=0.5, taper_z=0.55, loc=(0.0, -4.35, 2.66), rot=(-0.22, 0, 0), mat=mat_dark, parent=fus)

    # 7. COMPACT LOW TUBULAR SKID LANDING GEAR (Z=0 ground contact)
    H.build_skids(
        half_track=1.12, y_front=2.55, y_rear=-1.85, skid_r=0.056,
        strut_top_z=0.92, y_strut_f=1.55, y_strut_r=-0.75, top_half_w=0.44,
        mat_skid=mat_top, mat_step=mat_dark,
    )

    # 8. 2-BLADE WIDE-CHORD MAIN ROTOR (HUB z=3.60) & STARBOARD (+X) 2-BLADE TAIL ROTOR (TRP=(0.32,-9.12,3.50))
    H.build_main_rotor(
        hub_loc=(0.0, 0.0, 3.60), n_blades=2, radius=7.315, chord=0.82,
        hub_r=0.28, mast_h=0.72, mat_metal=mat_steel, mat_dark=mat_dark,
        mat_blade=mat_rotor, tip_color=(0.90, 0.90, 0.88), stripe_color=(0.82, 0.16, 0.12),
    )
    H.build_tail_rotor(
        hub_loc=(0.32, -9.12, 3.50), n_blades=2, radius=1.48, chord=0.29,
        mat_metal=mat_steel, mat_dark=mat_dark, mat_blade=mat_rotor,
        stripe_color=(0.82, 0.16, 0.12),
    )

    # 9. Light Empties
    H.make_empty("NavLeft", loc=(-1.68, -0.18, 1.62))
    H.make_empty("NavRight", loc=(1.68, -0.18, 1.62))
    H.make_empty("NavTail", loc=(0.0, -9.28, 3.60))
    H.make_empty("StrobeTop", loc=(0.0, -9.12, 3.85))
    H.make_empty("StrobeBot", loc=(0.0, -1.00, 0.90))
    H.make_empty("LandingLight", loc=(0.0, 4.70, 0.98))

    # Batch-merge ALL static non-rotor, non-glass sub-parts (including louver/weapon/skid children) by material
    mr_hub = bpy.data.objects.get("MainRotorHub")
    tr_hub = bpy.data.objects.get("TailRotorHub")

    def _is_under_rotor(obj):
        p = obj
        while p is not None:
            if p == mr_hub or p == tr_hub:
                return True
            p = p.parent
        return False

    # Remap hidden interior placeholder seats/bulkheads onto mat_dark to avoid extra material slots
    for o in list(bpy.data.objects):
        if o.type == 'MESH' and any(k in o.name.lower() for k in ("seat", "bulkhead")):
            o.data.materials.clear()
            o.data.materials.append(mat_dark)

    groups = {}
    for o in list(bpy.data.objects):
        if o.type != 'MESH' or _is_under_rotor(o):
            continue
        ln = o.name.lower()
        if any(k in ln for k in ("glass", "canopy", "window", "seat", "bulkhead", "frame", "mullion", "pillar", "post")):
            continue
        if len(o.data.materials) != 1:
            continue
        m = o.data.materials[0]
        if m is None:
            continue
        groups.setdefault(m.name, []).append(o)
    for mname, objs in groups.items():
        if len(objs) <= 1:
            continue
        bpy.ops.object.select_all(action='DESELECT')
        for o in objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        bpy.ops.object.join()
        merged = bpy.context.view_layer.objects.active
        merged.name = f"AH1_Batch_{mname}"
        if merged.parent != fus:
            mw = merged.matrix_world.copy()
            merged.parent = fus
            merged.matrix_world = mw

    if blend_path is None:
        blend_path = os.path.join(repo_root, "tools", "blender", "blend", "ah1.blend")
    H.triangulate_all()
    tris = sum(len(o.data.polygons) for o in bpy.data.objects if o.type == 'MESH')
    print(f"[build_ah1] Total triangles: {tris}")
    H.save_blend(blend_path)
    H.export_glb(out_path)


if __name__ == "__main__":
    repo_root = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
    build(os.path.join(repo_root, "native", "models", "ah1.glb"))
