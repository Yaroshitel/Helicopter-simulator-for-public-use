"""Builds a reference-matched Bell 407GXi (D-HBEN) .blend and .glb in Blender 4.2.23 LTS.

Reference hallmarks (D-HBEN):
  - Metallic sky-blue upper fuselage & contoured cowling + darker metallic royal-blue lower belly,
    tailboom, dorsal fin, and stabilizer endplates, divided by crisp white & red cheat-line pinstripes
  - Gold '407' aft cabin emblem, white 'D-HBEN' tailboom registration, and German flag on ventral fin
  - Streamlined long-nose utility fuselage with wrap-around windscreen, lower chin windows, skylight,
    and two multi-pane cabin doors with dark frames & chrome handles
  - Contoured upper Rolls-Royce 250-C47E engine cowling with side intake scoops, row of square
    cooling screens, and single upturned brushed-metal dorsal exhaust stack
  - 4-blade composite main rotor with wide sky-blue hub beanie + port 2-blade tail rotor
  - Horizontal stabilizer with twin swept vertical endplates + ventral fin + high sky-blue tubular skids
"""

from __future__ import annotations
import math
import os
import sys
import bpy
import bmesh
import numpy as np
from mathutils import Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import heli_lib as H


_VEC_FONT: dict[str, list[tuple[float, float, float, float]]] = {
    'B': [(0.1, 0.0, 0.1, 1.0), (0.1, 1.0, 0.72, 1.0), (0.72, 1.0, 0.88, 0.82), (0.88, 0.82, 0.88, 0.62), (0.88, 0.62, 0.70, 0.52), (0.1, 0.52, 0.74, 0.52), (0.74, 0.52, 0.92, 0.38), (0.92, 0.38, 0.92, 0.16), (0.92, 0.16, 0.74, 0.0), (0.1, 0.0, 0.74, 0.0)],
    'D': [(0.1, 0.0, 0.1, 1.0), (0.1, 1.0, 0.66, 1.0), (0.66, 1.0, 0.92, 0.76), (0.92, 0.76, 0.92, 0.24), (0.92, 0.24, 0.66, 0.0), (0.1, 0.0, 0.66, 0.0)],
    'E': [(0.12, 0.0, 0.12, 1.0), (0.12, 1.0, 0.88, 1.0), (0.12, 0.52, 0.76, 0.52), (0.12, 0.0, 0.88, 0.0)],
    'H': [(0.12, 0.0, 0.12, 1.0), (0.88, 0.0, 0.88, 1.0), (0.12, 0.52, 0.88, 0.52)],
    'N': [(0.12, 0.0, 0.12, 1.0), (0.12, 1.0, 0.88, 0.0), (0.88, 0.0, 0.88, 1.0)],
    '0': [(0.28, 1.0, 0.72, 1.0), (0.72, 1.0, 0.90, 0.76), (0.90, 0.76, 0.90, 0.24), (0.90, 0.24, 0.72, 0.0), (0.72, 0.0, 0.28, 0.0), (0.28, 0.0, 0.10, 0.24), (0.10, 0.24, 0.10, 0.76), (0.10, 0.76, 0.28, 1.0)],
    '4': [(0.74, 0.0, 0.74, 1.0), (0.74, 1.0, 0.08, 0.32), (0.08, 0.32, 0.94, 0.32)],
    '7': [(0.10, 1.0, 0.92, 1.0), (0.92, 1.0, 0.34, 0.0)],
    '-': [(0.20, 0.48, 0.80, 0.48)],
    ' ': [],
}


def draw_vector_text_both_sides(
    img: np.ndarray, orm: np.ndarray, text: str,
    y_center: float, z_center: float, height_m: float, color_rgb,
    y_min: float, y_max: float, z_min: float, z_max: float,
    stroke_frac: float = 0.14, italic_shear: float = 0.10,
    char_aspect: float = 0.68, spacing: float = 0.24,
    rough_paint: float = 0.24, metal_paint: float = 0.12,
) -> None:
    h_px, w_px = img.shape[:2]
    px_per_m_x = (w_px - 1) / (y_max - y_min)
    px_per_m_y = (0.46 * (h_px - 1)) / (z_max - z_min)
    char_h_px = height_m * px_per_m_y
    char_w_px = height_m * char_aspect * px_per_m_x
    adv_px = char_w_px * (1.0 + spacing)
    total_w_px = max(1.0, len(text) * adv_px - char_w_px * spacing)
    stroke_r = max(1.0, stroke_frac * char_h_px * 0.5)

    for side in ("port", "stbd"):
        if side == "port":
            cx_m = (y_center - y_min) / (y_max - y_min) * (w_px - 1)
            v_uv = 0.52 + 0.46 * (z_center - z_min) / (z_max - z_min)
        else:
            cx_m = (1.0 - (y_center - y_min) / (y_max - y_min)) * (w_px - 1)
            v_uv = 0.02 + 0.46 * (z_center - z_min) / (z_max - z_min)
        cy_m = (1.0 - v_uv) * (h_px - 1)

        x_start = cx_m - total_w_px * 0.5
        y_bot = cy_m + char_h_px * 0.5
        y_top = cy_m - char_h_px * 0.5
        x0 = max(0, int(math.floor(x_start - stroke_r * 2 - 4)))
        x1 = min(w_px, int(math.ceil(x_start + total_w_px + char_h_px * abs(italic_shear) + stroke_r * 2 + 4)))
        y0 = max(0, int(math.floor(y_top - stroke_r * 2 - 4)))
        y1 = min(h_px, int(math.ceil(y_bot + stroke_r * 2 + 4)))
        if x1 <= x0 or y1 <= y0:
            continue

        yy, xx = np.mgrid[y0:y1, x0:x1]
        dist_min = np.full((y1 - y0, x1 - x0), 1e6, dtype=np.float32)
        for idx, ch in enumerate(text.upper()):
            segs = _VEC_FONT.get(ch, [])
            if not segs:
                continue
            bx = x_start + idx * adv_px
            for (sx0, sy0, sx1, sy1) in segs:
                ax = bx + sx0 * char_w_px + sy0 * char_h_px * italic_shear
                ay = y_bot - sy0 * char_h_px
                bx2 = bx + sx1 * char_w_px + sy1 * char_h_px * italic_shear
                by2 = y_bot - sy1 * char_h_px
                vx, vy = bx2 - ax, by2 - ay
                denom = vx * vx + vy * vy + 1e-6
                t = np.clip(((xx - ax) * vx + (yy - ay) * vy) / denom, 0.0, 1.0)
                d = np.sqrt((xx - (ax + t * vx)) ** 2 + (yy - (ay + t * vy)) ** 2)
                dist_min = np.minimum(dist_min, d)

        alpha = np.clip(1.0 - (dist_min - stroke_r) / 1.4, 0.0, 1.0)
        if np.any(alpha > 0.01):
            for c in range(3):
                img[y0:y1, x0:x1, c] = img[y0:y1, x0:x1, c] * (1.0 - alpha) + color_rgb[c] * alpha
            orm[y0:y1, x0:x1, 1] = orm[y0:y1, x0:x1, 1] * (1.0 - alpha) + rough_paint * alpha
            orm[y0:y1, x0:x1, 2] = orm[y0:y1, x0:x1, 2] * (1.0 - alpha) + metal_paint * alpha


def apply_side_atlas_uvs(obj, y_min: float, y_max: float, z_min: float, z_max: float) -> None:
    if obj is None or obj.type != 'MESH' or len(obj.data.polygons) == 0:
        return
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    uv_layer = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")
    bm.normal_update()
    dy = max(y_max - y_min, 1e-4)
    dz = max(z_max - z_min, 1e-4)
    mw = obj.matrix_world
    for f in bm.faces:
        c_world = mw @ f.calc_center_median()
        n_world = (mw.to_3x3() @ f.normal)
        is_stbd = (c_world.x > 1e-4) or (abs(c_world.x) <= 1e-4 and n_world.x > 0.0)
        for lp in f.loops:
            p = mw @ lp.vert.co
            ty = min(max((p.y - y_min) / dy, 0.002), 0.998)
            tz = min(max((p.z - z_min) / dz, 0.0), 1.0)
            if is_stbd:
                lp[uv_layer].uv = (ty, 0.52 + 0.46 * tz)
            else:
                lp[uv_layer].uv = (1.0 - ty, 0.02 + 0.46 * tz)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def generate_bell407_airframe_pbr(tex_dir: str, y_min: float, y_max: float, z_min: float, z_max: float):
    """Generates reference-matched 2048x1024 D-HBEN (Bell 407) PBR maps."""
    os.makedirs(tex_dir, exist_ok=True)
    w, h = 2048, 1024
    img = np.ones((h, w, 4), dtype=np.float32)
    hmap = np.full((h, w), 0.5, dtype=np.float32)
    orm = np.ones((h, w, 4), dtype=np.float32)

    yy, xx = np.mgrid[0:h, 0:w]
    u = xx / float(w - 1)
    v_uv = 1.0 - yy / float(h - 1)
    is_port = yy < (h // 2)
    y_m = np.where(is_port, y_min + u * (y_max - y_min), y_max - u * (y_max - y_min))
    tz = np.where(is_port, (v_uv - 0.52) / 0.46, (v_uv - 0.02) / 0.46)
    z_m = z_min + np.clip(tz, 0.0, 1.0) * (z_max - z_min)

    sky_blue = (0.48, 0.65, 0.80)
    royal_blue = (0.10, 0.29, 0.64)
    white_rgb = (0.94, 0.95, 0.96)
    red_rgb = (0.78, 0.10, 0.12)
    gold_rgb = (0.86, 0.72, 0.22)

    # Start with metallic sky-blue upper hull
    for c in range(3):
        img[:, :, c] = sky_blue[c]

    # Royal-blue tailboom, upper vertical fin, stabilizer endplates, and lower nose/cabin beltline band
    # Beltline curves gently up behind cabin (y=-0.8..-2.05) to cover the whole tailboom above z=1.50
    belt_z = 1.12 + np.clip((-0.65 - y_m) / 1.40, 0.0, 1.0) * 0.72
    is_tail_zone = (y_m < -2.05)
    # Ventral fin (z < 1.62 behind y=-5.8) is sky-blue in D-HBEN!
    is_ventral_sky = (y_m < -5.80) & (z_m < 1.66)
    # Horizontal stab (y=-5.3..-4.3, z=1.65..1.88) has sky-blue upper & royal-blue endplates
    is_royal = ((z_m < belt_z) & (z_m > 0.96) & (y_m >= -2.05)) | (is_tail_zone & (~is_ventral_sky))
    # Nose lower royal-blue swoosh
    is_royal |= (y_m > 2.20) & (z_m < 1.15) & (z_m > 0.92)

    for c in range(3):
        img[:, :, c] = np.where(is_royal, royal_blue[c], img[:, :, c])

    # Crisp white & thin red cheat-line pinstripes dividing sky-blue and royal-blue!
    stripe_w = (np.abs(z_m - (belt_z + 0.025)) < 0.016) & (y_m >= -2.05) & (y_m <= 3.06)
    stripe_r = (np.abs(z_m - (belt_z - 0.075)) < 0.008) & (y_m >= -2.05) & (y_m <= 3.06)
    # Subtle white diagonal slash on endplates & vertical fin (matching D-HBEN)
    fin_stripe = (y_m <= -6.25) & (z_m >= 1.95) & (np.abs((y_m + 6.55) * 0.75 + (z_m - 2.35) * 0.30) < 0.025)
    for c in range(3):
        img[:, :, c] = np.where(stripe_w | fin_stripe, white_rgb[c], img[:, :, c])
        img[:, :, c] = np.where(stripe_r, red_rgb[c], img[:, :, c])

    # German flag (black / red / gold) on the sky-blue ventral fin (y=-6.92..-6.45, z=1.18..1.42)
    gf_x = (y_m >= -6.92) & (y_m <= -6.48)
    gf_b = gf_x & (z_m >= 1.34) & (z_m <= 1.42)
    gf_r = gf_x & (z_m >= 1.26) & (z_m < 1.34)
    gf_g = gf_x & (z_m >= 1.18) & (z_m < 1.26)
    for c, val in enumerate((0.06, 0.06, 0.07)):
        img[:, :, c] = np.where(gf_b, val, img[:, :, c])
    for c, val in enumerate((0.82, 0.10, 0.10)):
        img[:, :, c] = np.where(gf_r, val, img[:, :, c])
    for c, val in enumerate((0.95, 0.78, 0.06)):
        img[:, :, c] = np.where(gf_g, val, img[:, :, c])

    # Aerospace skin micro-grain, staggered seams, rivets & inspection hatches
    stations = [0.06, 0.13, 0.21, 0.29, 0.37, 0.46, 0.55, 0.64, 0.73, 0.82, 0.91]
    stringers = [0.08, 0.17, 0.26, 0.36, 0.56, 0.66, 0.76, 0.86]
    hatches = [
        (0.38, 0.28, 0.045, 0.045),
        (0.55, 0.22, 0.050, 0.045),
        (0.38, 0.78, 0.045, 0.045),
        (0.55, 0.72, 0.050, 0.045),
    ]
    H._apply_aerospace_skin_detail(img, hmap, orm, stations, stringers, hatches, 0.20, 0.28, seed=407)

    # Soot darkening behind upturned dorsal exhaust stack (y=-1.55..-2.10, z=2.55..2.85)
    soot = np.exp(-((y_m + 1.75) / 0.38) ** 2) * np.exp(-((z_m - 2.68) / 0.16) ** 2) * 0.25
    img[:, :, :3] *= (1.0 - soot[:, :, None])
    orm[:, :, 1] = np.clip(orm[:, :, 1] + soot * 0.75, 0.08, 0.96)
    orm[:, :, 2] = np.where(stripe_w | stripe_r, 0.10, orm[:, :, 2])

    # Crisp white 'D-HBEN' tailboom registration & gold '407' emblem
    draw_vector_text_both_sides(img, orm, "D-HBEN", y_center=-3.45, z_center=1.78, height_m=0.22,
                                color_rgb=white_rgb, y_min=y_min, y_max=y_max, z_min=z_min, z_max=z_max,
                                stroke_frac=0.14, italic_shear=0.06)
    draw_vector_text_both_sides(img, orm, "407", y_center=-1.28, z_center=1.40, height_m=0.13,
                                color_rgb=gold_rgb, y_min=y_min, y_max=y_max, z_min=z_min, z_max=z_max,
                                stroke_frac=0.16, italic_shear=0.24)

    img = np.clip(img, 0.0, 1.0)
    nrm = H.height_to_normal(hmap, strength=2.2)
    return (
        H.save_png(os.path.join(tex_dir, "b407_airframe_alb.png"), img, 'sRGB'),
        H.save_png(os.path.join(tex_dir, "b407_airframe_nrm.png"), nrm, 'Non-Color'),
        H.save_png(os.path.join(tex_dir, "b407_airframe_orm.png"), orm, 'Non-Color'),
    )


def generate_bell407_rotor_pbr(tex_dir: str):
    os.makedirs(tex_dir, exist_ok=True)
    h, w = 256, 1024
    img = np.ones((h, w, 4), dtype=np.float32)
    hmap = np.full((h, w), 0.5, dtype=np.float32)
    orm = np.ones((h, w, 4), dtype=np.float32)
    grain = H.fbm2d(h, w, base_freq=24, octaves=4, seed=4070)
    # Matching bell407.jpg: light-grey/off-white composite blades with red/dark tip stripes
    for c, v in enumerate((0.80, 0.82, 0.84)):
        img[:, :, c] = v + (grain - 0.5) * 0.03
    le_h = int(h * 0.14)
    img[:le_h, :, :3] = 0.48 + (grain[:le_h, :, None] - 0.5) * 0.04
    hmap[le_h, :] = 0.25
    u0, u1 = int(w * 0.88), int(w * 0.94)
    img[:, u0:u1, :3] = (0.78, 0.12, 0.12)
    img[:, u1:, :3] = (0.94, 0.94, 0.92)
    orm[:, :, 0] = 0.96
    orm[:, :, 1] = 0.30 + (grain - 0.5) * 0.06
    orm[:, :, 2] = 0.18
    orm[:le_h, :, 2] = 0.78
    mr_paths = (
        H.save_png(os.path.join(tex_dir, "b407_mrotor_alb.png"), np.clip(img, 0, 1), 'sRGB'),
        H.save_png(os.path.join(tex_dir, "b407_mrotor_nrm.png"), H.height_to_normal(hmap, 2.0), 'Non-Color'),
        H.save_png(os.path.join(tex_dir, "b407_mrotor_orm.png"), orm, 'Non-Color'),
    )

    img_t = np.ones((h, w, 4), dtype=np.float32)
    orm_t = np.ones((h, w, 4), dtype=np.float32)
    for c, v in enumerate((0.76, 0.78, 0.80)):
        img_t[:, :, c] = v + (grain - 0.5) * 0.03
    img_t[:, int(w * 0.75):int(w * 0.88), :3] = (0.14, 0.16, 0.18)
    img_t[:, int(w * 0.88):, :3] = (0.80, 0.12, 0.12)
    orm_t[:, :, 0] = 0.96
    orm_t[:, :, 1] = 0.30 + (grain - 0.5) * 0.06
    orm_t[:, :, 2] = 0.15
    tr_paths = (
        H.save_png(os.path.join(tex_dir, "b407_trotor_alb.png"), np.clip(img_t, 0, 1), 'sRGB'),
        H.save_png(os.path.join(tex_dir, "b407_trotor_nrm.png"), H.height_to_normal(hmap, 1.8), 'Non-Color'),
        H.save_png(os.path.join(tex_dir, "b407_trotor_orm.png"), orm_t, 'Non-Color'),
    )
    return mr_paths, tr_paths


def assign_pbr_to_rotor_blades(mat_main, mat_tail) -> None:
    for obj in bpy.data.objects:
        if obj.type != 'MESH':
            continue
        if obj.name.startswith("MainBlade_"):
            obj.data.materials.clear()
            obj.data.materials.append(mat_main)
            for p in obj.data.polygons:
                p.material_index = 0
        elif obj.name.startswith("TailBlade_"):
            obj.data.materials.clear()
            obj.data.materials.append(mat_tail)
            for p in obj.data.polygons:
                p.material_index = 0


def build(out_glb: str, out_blend: str, tex_dir: str) -> None:
    H.reset_scene()

    Y_MIN, Y_MAX = -7.25, 3.12
    Z_MIN, Z_MAX = 0.0, 3.15

    alb_p, nrm_p, orm_p = generate_bell407_airframe_pbr(tex_dir, Y_MIN, Y_MAX, Z_MIN, Z_MAX)
    mat_air = H.make_pbr_mat(
        "B407_Airframe", albedo_path=alb_p, normal_path=nrm_p, orm_path=orm_p,
        cull_back=True, clearcoat=0.92, coat_rough=0.04, normal_strength=0.60,
    )

    sk_a, sk_n, sk_o = H.generate_hardware_pbr(tex_dir, "b407_skid", kind="painted", base_rgb=(0.44, 0.60, 0.76), size=512, seed=701)
    mat_skid = H.make_pbr_mat("B407_Skid", sk_a, sk_n, sk_o, cull_back=True, clearcoat=0.75)

    dk_a, dk_n, dk_o = H.generate_hardware_pbr(tex_dir, "b407_dark", kind="painted", base_rgb=(0.11, 0.12, 0.14), size=512, seed=702)
    mat_dark = H.make_pbr_mat("B407_Dark", dk_a, dk_n, dk_o, cull_back=True)

    st_a, st_n, st_o = H.generate_hardware_pbr(tex_dir, "b407_steel", kind="metal", base_rgb=(0.56, 0.59, 0.63), size=512, seed=703)
    mat_steel = H.make_pbr_mat("B407_Steel", st_a, st_n, st_o, cull_back=True)

    exh_a, exh_n, exh_o = H.generate_hardware_pbr(tex_dir, "b407_exh", kind="metal", base_rgb=(0.52, 0.44, 0.36), size=512, seed=704)
    mat_exh = H.make_pbr_mat("B407_Exhaust", exh_a, exh_n, exh_o, cull_back=True)

    cap_a, cap_n, cap_o = H.generate_hardware_pbr(tex_dir, "b407_beanie", kind="painted", base_rgb=(0.44, 0.60, 0.76), size=512, seed=705)
    mat_beanie = H.make_pbr_mat("B407_Beanie", cap_a, cap_n, cap_o, cull_back=True, clearcoat=0.85)

    mr_paths, tr_paths = generate_bell407_rotor_pbr(tex_dir)
    mat_mrotor = H.make_pbr_mat("B407_MainRotor", *mr_paths, cull_back=True, clearcoat=0.35)
    mat_trotor = H.make_pbr_mat("B407_TailRotor", *tr_paths, cull_back=True, clearcoat=0.35)

    mat_glass = H.make_mat("B407_Glass", color=(0.12, 0.19, 0.24), roughness=0.03, metallic=0.22, alpha=0.30, cull_back=True)
    mat_chrome = H.make_mat("B407_Chrome", color=(0.85, 0.87, 0.90), roughness=0.12, metallic=0.96, cull_back=True)

    fus = H.make_empty("Fuselage")
    airframe_parts = []

    # 1. Streamlined long-nose Bell 407 fuselage with wrap-around upper/chin glazing & multi-pane doors
    cab_stations = [
        (-2.05, 0.28, 2.02, 1.38),
        (-1.60, 0.46, 2.22, 1.04),
        (-1.05, 0.64, 2.38, 0.72),
        (-0.35, 0.71, 2.40, 0.62),
        (0.45,  0.71, 2.34, 0.60),
        (1.25,  0.68, 2.20, 0.60),
        (1.95,  0.60, 1.94, 0.64),
        (2.48,  0.44, 1.60, 0.76),
        (2.86,  0.24, 1.30, 0.92),
        (3.02,  0.09, 1.15, 1.03),
        (3.08,  0.02, 1.09, 1.06),
    ]

    def b407_glass(y, th, pt):
        s = math.sin(th)
        c = math.cos(th)
        # Panoramic windscreen + skylight eyebrow windows
        if 1.35 < y < 2.66 and s > -0.15 and abs(th - math.pi / 2) > 0.035:
            return True
        if 1.05 < y < 1.55 and s > 0.72 and abs(c) > 0.15:
            return True
        # Nose chin windows (seen in bell407.jpg!)
        if 2.22 < y < 2.84 and -0.62 < s < -0.22 and abs(c) > 0.16:
            return True
        # Multi-pane forward & aft cabin doors
        if abs(c) > 0.42 and -0.02 < s < 0.74:
            if (0.62 < y < 1.28) or (-0.58 < y < 0.50) or (-1.18 < y < -0.68):
                return True
        return False

    cab_obj, _ = H.loft_fuselage(
        "B407_Cabin", cab_stations, n_len=84, n_rad=52,
        nx=3.2, nt=2.5, nb=3.6, cf=0.44,
        mat_body=mat_air, mat_glass=mat_glass, glass_fn=b407_glass, parent=fus, split_angle=34.0,
    )
    airframe_parts.append(cab_obj)
    H.add_cabin_interior(y_seat=1.12, z_floor=0.66, half_w=0.58, tandem=False, parent=fus)

    # Windscreen center mullion, door pillars, handles, wipers, pitots & nose lamp
    H.add_box_polyline("B407_CenterPost", [(0.0, 2.66, 1.28), (0.0, 2.15, 1.76), (0.0, 1.35, 2.18)], 0.015, mat=mat_dark, parent=fus)
    for sd in (-1.0, 1.0):
        H.add_box(f"B407_Wiper_{sd}", 0.013, 0.38, 0.013, loc=(sd * 0.22, 2.38, 1.56), rot=(0.78, 0, -sd * 0.15), mat=mat_dark, parent=fus)
        for yz in (1.30, 0.56, -0.62):
            H.add_box_polyline(f"B407_Pillar_{sd}_{yz:.2f}", [(sd * 0.68, yz, 0.84), (sd * 0.70, yz, 1.62), (sd * 0.45, yz, 2.14)], 0.014, mat=mat_dark, parent=fus)
        H.add_box(f"B407_HandleF_{sd}", 0.026, 0.13, 0.028, loc=(sd * 0.71, 0.68, 1.18), mat=mat_chrome, parent=fus)
        H.add_box(f"B407_HandleR_{sd}", 0.026, 0.13, 0.028, loc=(sd * 0.72, -0.45, 1.18), mat=mat_chrome, parent=fus)
        H.add_cylinder(f"B407_Pitot_{sd}", 0.007, 0.011, 0.28, 8, loc=(sd * 0.18, 2.98, 1.16), rot=(math.pi / 2, 0, 0), mat=mat_chrome, parent=fus)
    H.add_cylinder("B407_NoseLamp", 0.062, 0.068, 0.05, 18, loc=(0.0, 3.04, 1.06), rot=(math.pi / 2, 0, 0), mat=mat_chrome, parent=fus)

    # 2. Contoured upper sky-blue engine cowling with side intake scoops, square cooling screen array & upturned dorsal exhaust stack!
    cowl_st = [
        (-2.02, [(0.0, 2.28), (0.18, 2.26), (0.25, 2.08), (0.20, 1.92), (0.0, 1.92)]),
        (-1.30, [(0.0, 2.74), (0.32, 2.72), (0.44, 2.44), (0.38, 2.14), (0.0, 2.14)]),
        (-0.38, [(0.0, 2.86), (0.36, 2.84), (0.50, 2.54), (0.44, 2.22), (0.0, 2.22)]),
        (0.38,  [(0.0, 2.76), (0.32, 2.74), (0.44, 2.48), (0.38, 2.22), (0.0, 2.22)]),
        (0.98,  [(0.0, 2.54), (0.24, 2.52), (0.32, 2.34), (0.26, 2.16), (0.0, 2.16)]),
        (1.24,  [(0.0, 2.36), (0.12, 2.34), (0.16, 2.24), (0.12, 2.14), (0.0, 2.14)]),
    ]
    cowl_obj = H.loft_faceted("B407_EngineCowl", cowl_st, mat=mat_air, parent=fus, bevel_width=0.014, split_angle=22.0)
    airframe_parts.append(cowl_obj)

    # Side intake scoops + 5-panel square cooling screen array + single upturned dorsal exhaust stack (matching bell407.jpg!)
    for sd in (-1.0, 1.0):
        scoop = H.add_wedge(f"B407_IntakeScoop_{sd}", 0.14, 0.54, 0.24, taper_x=0.65, taper_z=0.75, loc=(sd * 0.41, 0.48, 2.48), mat=mat_air, parent=fus, bevel=0.012)
        airframe_parts.append(scoop)
        H.add_box(f"B407_IntakeHole_{sd}", 0.09, 0.06, 0.17, loc=(sd * 0.41, 0.74, 2.48), mat=mat_dark, parent=fus)
        # 5 crisp square dark cooling screens in a horizontal row along aft cowling flank
        for sk in range(5):
            yy_sc = -0.35 - sk * 0.17
            H.add_box(f"B407_CoolScreen_{sd}_{sk}", 0.024, 0.11, 0.11, loc=(sd * 0.46, yy_sc, 2.50), mat=mat_dark, parent=fus)
    # Single upturned dorsal exhaust stack (angled upward & aft, seen in bell407.jpg!)
    H.add_cylinder("B407_DorsalExhaust", 0.15, 0.17, 0.40, 20, loc=(0.0, -1.52, 2.80), rot=(math.radians(42.0), 0, 0), mat=mat_exh, parent=fus)
    H.add_cylinder("B407_DorsalExhaustIn", 0.125, 0.125, 0.42, 18, loc=(0.0, -1.53, 2.81), rot=(math.radians(42.0), 0, 0), mat=mat_dark, parent=fus)

    # 3. Slender royal-blue tapered tailboom + driveshaft spine fairing (TRP = (-0.30, -6.75, 1.97))
    boom_stations = [
        (-6.80, 0.110, 1.96, 1.74),
        (-4.50, 0.200, 2.00, 1.56),
        (-1.95, 0.300, 2.06, 1.38),
    ]
    boom_obj, _ = H.loft_fuselage("B407_TailBoom", boom_stations, n_len=44, n_rad=32, nx=2.2, nt=2.2, nb=2.2, cf=0.5, mat_body=mat_air, parent=fus)
    spine_st = [
        (-6.60, [(0.0, 2.05), (0.06, 2.03), (0.07, 1.94), (0.0, 1.94)]),
        (-2.00, [(0.0, 2.18), (0.09, 2.16), (0.11, 2.04), (0.0, 2.04)]),
    ]
    spine_obj = H.loft_faceted("B407_DriveSpine", spine_st, mat=mat_air, parent=fus, split_angle=24.0)
    airframe_parts.extend([boom_obj, spine_obj])

    # 4. Horizontal stabilizer with twin swept vertical endplates + dorsal/ventral tail fins
    h_r = H.add_airfoil_fin("B407_HStab_R", (0.14, -4.75, 1.78), 0.50, (1.06, -4.85, 1.78), 0.42, thickness=0.11, axis='Z', mat=mat_air, parent=fus)
    h_l = H.add_airfoil_fin("B407_HStab_L", (-0.14, -4.75, 1.78), 0.50, (-1.06, -4.85, 1.78), 0.42, thickness=0.11, axis='Z', mat=mat_air, parent=fus)
    airframe_parts.extend([h_r, h_l])
    for sd in (-1.0, 1.0):
        ep = H.add_airfoil_fin(f"B407_Endplate_{sd}", (sd * 1.06, -4.78, 1.46), 0.46, (sd * 1.06, -4.92, 2.10), 0.40, thickness=0.08, axis='X', mat=mat_air, parent=fus)
        airframe_parts.append(ep)

    up_fin = H.add_airfoil_fin("B407_UpperFin", (0.0, -6.28, 1.88), 0.66, (0.0, -7.12, 3.06), 0.34, thickness=0.11, axis='X', mat=mat_air, parent=fus)
    lo_fin = H.add_airfoil_fin("B407_LowerFin", (0.0, -6.34, 1.76), 0.52, (0.0, -6.96, 0.96), 0.28, thickness=0.10, axis='X', mat=mat_air, parent=fus)
    airframe_parts.extend([up_fin, lo_fin])

    H.add_tube("B407_TailSkid", [(0.0, -6.48, 1.00), (0.0, -6.82, 0.84), (0.0, -7.16, 0.94)], 0.020, 8, mat=mat_steel, parent=fus)
    H.add_wedge("B407_VHF", 0.016, 0.20, 0.30, taper_x=0.5, taper_z=0.5, loc=(0.0, -3.55, 2.20), rot=(-0.22, 0, 0), mat=mat_chrome, parent=fus)

    for part in airframe_parts:
        apply_side_atlas_uvs(part, Y_MIN, Y_MAX, Z_MIN, Z_MAX)

    # 5. High tubular skids painted metallic sky-blue (matching D-HBEN)
    H.build_skids(
        half_track=1.145, y_front=2.15, y_rear=-1.55, skid_r=0.048,
        strut_top_z=0.70, y_strut_f=1.22, y_strut_r=-0.70, top_half_w=0.62,
        mat_skid=mat_skid, mat_step=mat_dark,
    )

    # 6. 4-Blade Composite Main Rotor (HUB z = 3.50, R = 5.335) & Port Tail Rotor (TRP = -0.30, -6.75, 1.97)
    H.build_main_rotor(
        hub_loc=(0.0, 0.0, 3.50), n_blades=4, radius=5.335, chord=0.27,
        hub_r=0.24, mast_h=0.56, mat_metal=mat_steel, mat_dark=mat_dark,
        mat_blade=mat_mrotor, beanie_color=(0.44, 0.60, 0.76),
    )
    H.build_tail_rotor(
        hub_loc=(-0.30, -6.75, 1.97), n_blades=2, radius=0.825, chord=0.135,
        mat_metal=mat_steel, mat_dark=mat_dark,
        mat_blade=mat_trotor,
    )
    assign_pbr_to_rotor_blades(mat_mrotor, mat_trotor)
    beanie_obj = bpy.data.objects.get("HubBeanie")
    if beanie_obj is not None:
        beanie_obj.data.materials.clear()
        beanie_obj.data.materials.append(mat_beanie)

    # 7. Required Light Empties
    H.make_empty("NavLeft", loc=(-1.06, -4.85, 2.08))
    H.make_empty("NavRight", loc=(1.06, -4.85, 2.08))
    H.make_empty("NavTail", loc=(0.0, -6.90, 1.88))
    H.make_empty("StrobeTop", loc=(0.0, -7.12, 3.10))
    H.make_empty("StrobeBot", loc=(0.0, -0.40, 0.56))
    H.make_empty("LandingLight", loc=(0.0, 3.06, 1.06))

    air_set = set(airframe_parts)
    for obj in bpy.data.objects:
        if obj.type == 'MESH' and obj not in air_set and not obj.name.startswith(("MainBlade_", "TailBlade_")):
            H.smart_uv_unwrap(obj)

    H.triangulate_all()
    H.save_blend(out_blend)
    H.export_glb(out_glb)


if __name__ == "__main__":
    repo_root = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
    build(
        os.path.join(repo_root, "native", "models", "bell407.glb"),
        os.path.join(SCRIPT_DIR, "blend", "bell407.blend"),
        os.path.join(SCRIPT_DIR, "textures", "bell407"),
    )
