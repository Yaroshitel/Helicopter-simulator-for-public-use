"""Builds a reference-matched Robinson R44 Raven II (G-OJAZ) .blend and .glb in Blender 4.2.23 LTS.

Reference hallmarks (G-OJAZ):
  - Deep metallic navy blue glossy clearcoat finish across cabin, mast fairing, tailboom, fins & skid struts
  - Twin gold cheat-line pinstripes sweeping from nose to aft engine cowling, gold 'G-OJAZ' tailboom
    registration, and gold 'R44 / Raven II' cabin badge
  - Panoramic bubble windscreen with slim center mullion, twin side doors with upper + lower glazing,
    chrome door latches & hinges, and twin recessed nose landing lights
  - Tall tapered mast fairing with upper intake louvers, recessed aft engine-bay cooling louvers,
    red/white striped tailguard stinger, red tailboom strobe beacon, and white VHF whip antenna
  - Exact alignment with r44.gd: model_y=-1.15 -> MainRotorHub=(0,0,3.12), TailRotorHub=(-0.26,-6.38,1.70),
    and full clearance around the CAB_K cockpit interior envelope (y=-0.24..2.38, hw>=0.66, z=0.49..1.98)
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
    'A': [(0.05, 0.0, 0.5, 1.0), (0.95, 0.0, 0.5, 1.0), (0.22, 0.36, 0.78, 0.36)],
    'B': [(0.1, 0.0, 0.1, 1.0), (0.1, 1.0, 0.72, 1.0), (0.72, 1.0, 0.88, 0.82), (0.88, 0.82, 0.88, 0.62), (0.88, 0.62, 0.70, 0.52), (0.1, 0.52, 0.74, 0.52), (0.74, 0.52, 0.92, 0.38), (0.92, 0.38, 0.92, 0.16), (0.92, 0.16, 0.74, 0.0), (0.1, 0.0, 0.74, 0.0)],
    'C': [(0.9, 0.82, 0.72, 1.0), (0.72, 1.0, 0.28, 1.0), (0.28, 1.0, 0.08, 0.78), (0.08, 0.78, 0.08, 0.22), (0.08, 0.22, 0.28, 0.0), (0.28, 0.0, 0.72, 0.0), (0.72, 0.0, 0.9, 0.18)],
    'D': [(0.1, 0.0, 0.1, 1.0), (0.1, 1.0, 0.66, 1.0), (0.66, 1.0, 0.92, 0.76), (0.92, 0.76, 0.92, 0.24), (0.92, 0.24, 0.66, 0.0), (0.1, 0.0, 0.66, 0.0)],
    'E': [(0.12, 0.0, 0.12, 1.0), (0.12, 1.0, 0.88, 1.0), (0.12, 0.52, 0.76, 0.52), (0.12, 0.0, 0.88, 0.0)],
    'F': [(0.12, 0.0, 0.12, 1.0), (0.12, 1.0, 0.88, 1.0), (0.12, 0.52, 0.76, 0.52)],
    'G': [(0.9, 0.82, 0.72, 1.0), (0.72, 1.0, 0.28, 1.0), (0.28, 1.0, 0.08, 0.78), (0.08, 0.78, 0.08, 0.22), (0.08, 0.22, 0.28, 0.0), (0.28, 0.0, 0.74, 0.0), (0.74, 0.0, 0.92, 0.20), (0.92, 0.20, 0.92, 0.46), (0.56, 0.46, 0.92, 0.46)],
    'H': [(0.12, 0.0, 0.12, 1.0), (0.88, 0.0, 0.88, 1.0), (0.12, 0.52, 0.88, 0.52)],
    'I': [(0.26, 1.0, 0.74, 1.0), (0.50, 0.0, 0.50, 1.0), (0.26, 0.0, 0.74, 0.0)],
    'J': [(0.78, 1.0, 0.78, 0.24), (0.78, 0.24, 0.58, 0.0), (0.58, 0.0, 0.26, 0.0), (0.26, 0.0, 0.10, 0.20)],
    'K': [(0.12, 0.0, 0.12, 1.0), (0.88, 1.0, 0.14, 0.46), (0.36, 0.62, 0.90, 0.0)],
    'L': [(0.14, 1.0, 0.14, 0.0), (0.14, 0.0, 0.88, 0.0)],
    'M': [(0.08, 0.0, 0.08, 1.0), (0.08, 1.0, 0.50, 0.32), (0.50, 0.32, 0.92, 1.0), (0.92, 1.0, 0.92, 0.0)],
    'N': [(0.12, 0.0, 0.12, 1.0), (0.12, 1.0, 0.88, 0.0), (0.88, 0.0, 0.88, 1.0)],
    'O': [(0.28, 1.0, 0.72, 1.0), (0.72, 1.0, 0.92, 0.78), (0.92, 0.78, 0.92, 0.22), (0.92, 0.22, 0.72, 0.0), (0.72, 0.0, 0.28, 0.0), (0.28, 0.0, 0.08, 0.22), (0.08, 0.22, 0.08, 0.78), (0.08, 0.78, 0.28, 1.0)],
    'P': [(0.12, 0.0, 0.12, 1.0), (0.12, 1.0, 0.74, 1.0), (0.74, 1.0, 0.92, 0.82), (0.92, 0.82, 0.92, 0.60), (0.92, 0.60, 0.74, 0.46), (0.12, 0.46, 0.74, 0.46)],
    'Q': [(0.28, 1.0, 0.72, 1.0), (0.72, 1.0, 0.92, 0.78), (0.92, 0.78, 0.92, 0.22), (0.92, 0.22, 0.72, 0.0), (0.72, 0.0, 0.28, 0.0), (0.28, 0.0, 0.08, 0.22), (0.08, 0.22, 0.08, 0.78), (0.08, 0.78, 0.28, 1.0), (0.58, 0.24, 0.94, -0.06)],
    'R': [(0.12, 0.0, 0.12, 1.0), (0.12, 1.0, 0.74, 1.0), (0.74, 1.0, 0.92, 0.82), (0.92, 0.82, 0.92, 0.60), (0.92, 0.60, 0.74, 0.46), (0.12, 0.46, 0.74, 0.46), (0.56, 0.46, 0.92, 0.0)],
    'S': [(0.88, 0.84, 0.70, 1.0), (0.70, 1.0, 0.26, 1.0), (0.26, 1.0, 0.10, 0.84), (0.10, 0.84, 0.10, 0.64), (0.10, 0.64, 0.28, 0.52), (0.28, 0.52, 0.74, 0.48), (0.74, 0.48, 0.90, 0.34), (0.90, 0.34, 0.90, 0.14), (0.90, 0.14, 0.72, 0.0), (0.72, 0.0, 0.26, 0.0), (0.26, 0.0, 0.08, 0.16)],
    'T': [(0.06, 1.0, 0.94, 1.0), (0.50, 0.0, 0.50, 1.0)],
    'U': [(0.10, 1.0, 0.10, 0.24), (0.10, 0.24, 0.28, 0.0), (0.28, 0.0, 0.72, 0.0), (0.72, 0.0, 0.90, 0.24), (0.90, 0.24, 0.90, 1.0)],
    'V': [(0.06, 1.0, 0.50, 0.0), (0.50, 0.0, 0.94, 1.0)],
    'W': [(0.04, 1.0, 0.26, 0.0), (0.26, 0.0, 0.50, 0.66), (0.50, 0.66, 0.74, 0.0), (0.74, 0.0, 0.96, 1.0)],
    'X': [(0.10, 1.0, 0.90, 0.0), (0.10, 0.0, 0.90, 1.0)],
    'Y': [(0.10, 1.0, 0.50, 0.48), (0.90, 1.0, 0.50, 0.48), (0.50, 0.48, 0.50, 0.0)],
    'Z': [(0.10, 1.0, 0.90, 1.0), (0.90, 1.0, 0.10, 0.0), (0.10, 0.0, 0.90, 0.0)],
    '0': [(0.28, 1.0, 0.72, 1.0), (0.72, 1.0, 0.90, 0.76), (0.90, 0.76, 0.90, 0.24), (0.90, 0.24, 0.72, 0.0), (0.72, 0.0, 0.28, 0.0), (0.28, 0.0, 0.10, 0.24), (0.10, 0.24, 0.10, 0.76), (0.10, 0.76, 0.28, 1.0)],
    '4': [(0.74, 0.0, 0.74, 1.0), (0.74, 1.0, 0.08, 0.32), (0.08, 0.32, 0.94, 0.32)],
    '-': [(0.20, 0.48, 0.80, 0.48)],
    ' ': [],
}


def draw_vector_text_both_sides(
    img: np.ndarray, orm: np.ndarray, text: str,
    y_center: float, z_center: float, height_m: float, color_rgb,
    y_min: float, y_max: float, z_min: float, z_max: float,
    stroke_frac: float = 0.14, italic_shear: float = 0.12,
    char_aspect: float = 0.68, spacing: float = 0.24,
    rough_paint: float = 0.24, metal_paint: float = 0.35,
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


def generate_r44_airframe_pbr(tex_dir: str, y_min: float, y_max: float, z_min: float, z_max: float):
    """Generates reference-matched 2048x1024 G-OJAZ (R44 Raven II) PBR maps."""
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

    # Deep metallic navy blue glossy base (matching G-OJAZ, sRGB-calibrated for Forward+)
    navy_rgb = np.array([0.09, 0.19, 0.46], dtype=np.float32)
    for c in range(3):
        img[:, :, c] = navy_rgb[c]

    # Twin gold cheat-line pinstripes sweeping from nose (y=2.36) back to aft engine bay (y=-1.45)
    # Curves slightly upward along aft engine bay just like r44.jpg!
    aft_lift = np.clip((-0.30 - y_m) / 1.15, 0.0, 1.0) ** 1.4 * 0.28
    z_gold_main = 0.78 + aft_lift
    z_gold_thin = z_gold_main + 0.042
    gold_mask = ((np.abs(z_m - z_gold_main) < 0.016) | (np.abs(z_m - z_gold_thin) < 0.0065)) & (y_m >= -1.45) & (y_m <= 2.38)
    gold_rgb = (0.80, 0.66, 0.30)
    for c in range(3):
        img[:, :, c] = np.where(gold_mask, gold_rgb[c], img[:, :, c])

    # Aerospace skin micro-grain, staggered seams, rivets & inspection hatches
    stations = [0.06, 0.13, 0.21, 0.29, 0.38, 0.47, 0.56, 0.65, 0.74, 0.83, 0.92]
    stringers = [0.08, 0.17, 0.26, 0.36, 0.56, 0.66, 0.76, 0.86]
    hatches = [
        (0.42, 0.30, 0.040, 0.045),
        (0.58, 0.25, 0.045, 0.045),
        (0.42, 0.80, 0.040, 0.045),
        (0.58, 0.75, 0.045, 0.045),
    ]
    H._apply_aerospace_skin_detail(img, hmap, orm, stations, stringers, hatches, 0.18, 0.28, seed=44)

    orm[:, :, 2] = np.where(gold_mask, 0.65, orm[:, :, 2])

    # Gold 'G-OJAZ' tailboom registration & 'R44' / 'RAVEN II' cabin badge
    draw_vector_text_both_sides(img, orm, "G-OJAZ", y_center=-3.55, z_center=1.54, height_m=0.22,
                                color_rgb=gold_rgb, y_min=y_min, y_max=y_max, z_min=z_min, z_max=z_max,
                                stroke_frac=0.14, italic_shear=0.08)
    draw_vector_text_both_sides(img, orm, "R44", y_center=-0.45, z_center=1.58, height_m=0.11,
                                color_rgb=gold_rgb, y_min=y_min, y_max=y_max, z_min=z_min, z_max=z_max,
                                stroke_frac=0.15, italic_shear=0.14)
    draw_vector_text_both_sides(img, orm, "RAVEN II", y_center=-0.45, z_center=1.45, height_m=0.055,
                                color_rgb=gold_rgb, y_min=y_min, y_max=y_max, z_min=z_min, z_max=z_max,
                                stroke_frac=0.14, italic_shear=0.14)

    # Small red/white DANGER marking on tailboom cleanly behind horizontal stabilizer (seen in G-OJAZ)
    danger_box = (y_m >= -6.22) & (y_m <= -5.90) & (z_m >= 1.56) & (z_m <= 1.66)
    for c, val in enumerate((0.78, 0.10, 0.10)):
        img[:, :, c] = np.where(danger_box, val, img[:, :, c])
    draw_vector_text_both_sides(img, orm, "DANGER", y_center=-6.06, z_center=1.61, height_m=0.055,
                                color_rgb=(0.95, 0.95, 0.94), y_min=y_min, y_max=y_max, z_min=z_min, z_max=z_max,
                                stroke_frac=0.16, italic_shear=0.0)

    img = np.clip(img, 0.0, 1.0)
    nrm = H.height_to_normal(hmap, strength=2.2)
    return (
        H.save_png(os.path.join(tex_dir, "r44_airframe_alb.png"), img, 'sRGB'),
        H.save_png(os.path.join(tex_dir, "r44_airframe_nrm.png"), nrm, 'Non-Color'),
        H.save_png(os.path.join(tex_dir, "r44_airframe_orm.png"), orm, 'Non-Color'),
    )


def generate_r44_rotor_pbr(tex_dir: str):
    """Generates R44 main rotor (yellow/white tip) and tail rotor (black/white warning stripes) PBR maps."""
    os.makedirs(tex_dir, exist_ok=True)
    # Main rotor blade (matching r44.jpg: dark grey base + long high-vis yellow/white tip)
    h, w = 256, 1024
    img = np.ones((h, w, 4), dtype=np.float32)
    hmap = np.full((h, w), 0.5, dtype=np.float32)
    orm = np.ones((h, w, 4), dtype=np.float32)
    grain = H.fbm2d(h, w, base_freq=24, octaves=4, seed=440)
    for c, v in enumerate((0.22, 0.23, 0.25)):
        img[:, :, c] = v + (grain - 0.5) * 0.03
    le_h = int(h * 0.14)
    img[:le_h, :, :3] = 0.52 + (grain[:le_h, :, None] - 0.5) * 0.04
    hmap[le_h, :] = 0.25
    u0, u1 = int(w * 0.72), int(w * 0.88)
    img[:, u0:u1, :3] = (0.94, 0.72, 0.12)
    img[:, u1:, :3] = (0.94, 0.94, 0.92)
    orm[:, :, 0] = 0.96
    orm[:, :, 1] = 0.30 + (grain - 0.5) * 0.06
    orm[:, :, 2] = 0.22
    orm[:le_h, :, 2] = 0.78
    orm[:, u0:, 2] = 0.06
    mr_paths = (
        H.save_png(os.path.join(tex_dir, "r44_mrotor_alb.png"), np.clip(img, 0, 1), 'sRGB'),
        H.save_png(os.path.join(tex_dir, "r44_mrotor_nrm.png"), H.height_to_normal(hmap, 2.0), 'Non-Color'),
        H.save_png(os.path.join(tex_dir, "r44_mrotor_orm.png"), orm, 'Non-Color'),
    )

    # Tail rotor blade: crisp black & white alternating diagonal stripes (seen in r44.jpg!)
    img_t = np.ones((h, w, 4), dtype=np.float32)
    orm_t = np.ones((h, w, 4), dtype=np.float32)
    yy, xx = np.mgrid[0:h, 0:w]
    u = xx / float(w)
    v = yy / float(h)
    stripe_phase = ((u * 5.0 + v * 0.35) % 1.0) < 0.5
    for c in range(3):
        img_t[:, :, c] = np.where(stripe_phase, 0.92, 0.08) + (grain - 0.5) * 0.03
    img_t[:, :int(w * 0.16), :3] = (0.14, 0.15, 0.16)
    orm_t[:, :, 0] = 0.96
    orm_t[:, :, 1] = 0.28 + (grain - 0.5) * 0.06
    orm_t[:, :, 2] = 0.10
    tr_paths = (
        H.save_png(os.path.join(tex_dir, "r44_trotor_alb.png"), np.clip(img_t, 0, 1), 'sRGB'),
        H.save_png(os.path.join(tex_dir, "r44_trotor_nrm.png"), H.height_to_normal(hmap, 1.8), 'Non-Color'),
        H.save_png(os.path.join(tex_dir, "r44_trotor_orm.png"), orm_t, 'Non-Color'),
    )
    return mr_paths, tr_paths


def generate_striped_stinger_pbr(tex_dir: str):
    """Generates red/white striped tailguard stinger PBR texture."""
    os.makedirs(tex_dir, exist_ok=True)
    h, w = 128, 512
    img = np.ones((h, w, 4), dtype=np.float32)
    orm = np.ones((h, w, 4), dtype=np.float32)
    hmap = np.full((h, w), 0.5, dtype=np.float32)
    grain = H.fbm2d(h, w, base_freq=16, octaves=3, seed=445)
    _, xx = np.mgrid[0:h, 0:w]
    red = ((xx / float(w) * 10.0) % 1.0) < 0.5
    img[:, :, 0] = np.where(red, 0.84, 0.94) + (grain - 0.5) * 0.03
    img[:, :, 1] = np.where(red, 0.10, 0.94) + (grain - 0.5) * 0.03
    img[:, :, 2] = np.where(red, 0.09, 0.92) + (grain - 0.5) * 0.03
    orm[:, :, 0] = 0.95
    orm[:, :, 1] = 0.28
    orm[:, :, 2] = 0.15
    return (
        H.save_png(os.path.join(tex_dir, "r44_stinger_alb.png"), np.clip(img, 0, 1), 'sRGB'),
        H.save_png(os.path.join(tex_dir, "r44_stinger_nrm.png"), H.height_to_normal(hmap, 1.5), 'Non-Color'),
        H.save_png(os.path.join(tex_dir, "r44_stinger_orm.png"), orm, 'Non-Color'),
    )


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

    Y_MIN, Y_MAX = -6.65, 2.42
    Z_MIN, Z_MAX = 0.0, 2.95

    alb_p, nrm_p, orm_p = generate_r44_airframe_pbr(tex_dir, Y_MIN, Y_MAX, Z_MIN, Z_MAX)
    mat_air = H.make_pbr_mat(
        "R44_Airframe", albedo_path=alb_p, normal_path=nrm_p, orm_path=orm_p,
        cull_back=True, clearcoat=0.95, coat_rough=0.03, normal_strength=0.60,
    )

    nv_a, nv_n, nv_o = H.generate_hardware_pbr(tex_dir, "r44_navystrut", kind="painted", base_rgb=(0.09, 0.19, 0.46), size=512, seed=401)
    mat_strut = H.make_pbr_mat("R44_Strut", nv_a, nv_n, nv_o, cull_back=True, clearcoat=0.85, metallic_scale=1.1)

    sk_a, sk_n, sk_o = H.generate_hardware_pbr(tex_dir, "r44_skid", kind="painted", base_rgb=(0.12, 0.13, 0.15), size=512, seed=402)
    mat_skid = H.make_pbr_mat("R44_Skid", sk_a, sk_n, sk_o, cull_back=True, clearcoat=0.25)

    dk_a, dk_n, dk_o = H.generate_hardware_pbr(tex_dir, "r44_dark", kind="painted", base_rgb=(0.10, 0.11, 0.13), size=512, seed=403)
    mat_dark = H.make_pbr_mat("R44_Dark", dk_a, dk_n, dk_o, cull_back=True)

    st_a, st_n, st_o = H.generate_hardware_pbr(tex_dir, "r44_steel", kind="metal", base_rgb=(0.55, 0.57, 0.61), size=512, seed=404)
    mat_steel = H.make_pbr_mat("R44_Steel", st_a, st_n, st_o, cull_back=True)

    exh_a, exh_n, exh_o = H.generate_hardware_pbr(tex_dir, "r44_exh", kind="metal", base_rgb=(0.42, 0.34, 0.28), size=512, seed=405)
    mat_exh = H.make_pbr_mat("R44_Exhaust", exh_a, exh_n, exh_o, cull_back=True)

    stg_a, stg_n, stg_o = generate_striped_stinger_pbr(tex_dir)
    mat_stinger = H.make_pbr_mat("R44_Stinger", stg_a, stg_n, stg_o, cull_back=True, clearcoat=0.4)

    mr_paths, tr_paths = generate_r44_rotor_pbr(tex_dir)
    mat_mrotor = H.make_pbr_mat("R44_MainRotor", *mr_paths, cull_back=True, clearcoat=0.35)
    mat_trotor = H.make_pbr_mat("R44_TailRotor", *tr_paths, cull_back=True, clearcoat=0.35)

    mat_glass = H.make_mat("R44_Glass", color=(0.14, 0.22, 0.28), roughness=0.03, metallic=0.22, alpha=0.28, cull_back=True)
    mat_chrome = H.make_mat("R44_Chrome", color=(0.85, 0.87, 0.90), roughness=0.12, metallic=0.96, cull_back=True)
    mat_beacon = H.make_mat("R44_Beacon", color=(0.78, 0.06, 0.06), roughness=0.18, metallic=0.10, cull_back=True)

    fus = H.make_empty("Fuselage")
    airframe_parts = []

    # 1. Sleek 4-seat R44 cabin enclosing CAB_K envelope cleanly (+0.02m clearance, zero inward poke)
    # CAB_K in Godot: z=-2.38..0.24 => Blender y=-0.24..2.38
    cab_stations = [
        (-0.24, 0.04, 1.76, 0.94),
        (-0.15, 0.44, 1.91, 0.68),
        (0.00,  0.60, 1.98, 0.54),
        (0.40,  0.675, 2.00, 0.48),
        (0.90,  0.685, 1.97, 0.47),
        (1.40,  0.675, 1.86, 0.48),
        (1.80,  0.62, 1.68, 0.52),
        (2.10,  0.52, 1.47, 0.60),
        (2.30,  0.32, 1.24, 0.76),
        (2.38,  0.03, 1.03, 0.97),
    ]

    def r44_glass(y, th, pt):
        s = math.sin(th)
        c = math.cos(th)
        # Panoramic bubble windscreen (with slim center mullion kept solid)
        if 1.18 < y < 2.34 and s > -0.34 and abs(th - math.pi / 2) > 0.03:
            return True
        # Twin side doors: upper window + lower glazing panel (authentic R44!)
        if abs(c) > 0.42:
            if (0.30 < y < 1.12) or (-0.08 < y < 0.24):
                if (0.08 < s < 0.78) or (-0.42 < s < -0.08):
                    return True
        return False

    cab_body, _ = H.loft_fuselage(
        "R44_Cabin", cab_stations, n_len=84, n_rad=56,
        nx=2.6, nt=2.2, nb=3.1, cf=0.42,
        mat_body=mat_air, mat_glass=mat_glass, glass_fn=r44_glass, parent=fus, split_angle=35.0,
    )
    airframe_parts.append(cab_body)

    # Placeholder seats/bulkhead named Seat_*/InteriorBulkhead (hidden automatically in Godot by _tune_materials)
    H.add_cabin_interior(y_seat=0.55, z_floor=0.50, half_w=0.56, tandem=False, parent=fus)

    # Windscreen center mullion, door frames, lower door mullions, latches, hinges & twin nose landing lights
    H.add_box_polyline("WindscreenCenterPost", [(0.0, 2.33, 1.04), (0.0, 2.02, 1.48), (0.0, 1.20, 1.88)], 0.012, mat=mat_dark, parent=fus)
    for sd in (-1.0, 1.0):
        for yp in (1.15, 0.27, -0.10):
            hw = 0.67 if yp > 0 else 0.56
            H.add_box_polyline(f"DoorPillar_{sd}_{yp:.2f}", [(sd * hw, yp, 0.62), (sd * hw * 0.99, yp, 1.38), (sd * hw * 0.65, yp, 1.92)], 0.013, mat=mat_dark, parent=fus)
        # Mid-door horizontal beltline separating upper & lower R44 door windows
        H.add_box_polyline(f"DoorBeltF_{sd}", [(sd * 0.67, 0.30, 1.06), (sd * 0.66, 1.12, 1.06)], 0.011, mat=mat_dark, parent=fus)
        H.add_box_polyline(f"DoorBeltR_{sd}", [(sd * 0.62, -0.08, 1.08), (sd * 0.67, 0.24, 1.08)], 0.011, mat=mat_dark, parent=fus)
        # Chrome door handles & hinges
        H.add_box(f"R44_HandleF_{sd}", 0.022, 0.11, 0.022, loc=(sd * 0.68, 0.42, 1.04), mat=mat_chrome, parent=fus)
        H.add_box(f"R44_HandleR_{sd}", 0.022, 0.11, 0.022, loc=(sd * 0.65, 0.02, 1.06), mat=mat_chrome, parent=fus)
        # Twin nose-mounted landing lights in recessed fairing
        H.add_cylinder(f"R44_NoseLampBezel_{sd}", 0.044, 0.050, 0.04, 18, loc=(sd * 0.082, 2.33, 0.86), rot=(math.pi / 2, 0, 0), mat=mat_chrome, parent=fus)

    # 2. Aft engine bay cowling (starts at y <= -0.10, behind cockpit rear bulkhead!) & tall tapered mast fairing
    bay_stations = [
        (-1.42, 0.29, 1.74, 1.12),
        (-1.05, 0.38, 1.80, 0.90),
        (-0.55, 0.48, 1.86, 0.72),
        (-0.10, 0.56, 1.92, 0.62),
    ]
    bay_obj, _ = H.loft_fuselage("R44_EngineBay", bay_stations, n_len=40, n_rad=40, nx=2.4, nt=2.2, nb=2.5, cf=0.45, mat_body=mat_air, parent=fus)
    airframe_parts.append(bay_obj)

    cowl_st = [
        (-1.38, [(0.0, 1.74), (0.24, 1.72), (0.29, 1.50), (0.20, 1.32), (0.0, 1.30)]),
        (-0.80, [(0.0, 2.02), (0.28, 2.00), (0.34, 1.74), (0.26, 1.50), (0.0, 1.48)]),
        (-0.22, [(0.0, 2.74), (0.16, 2.72), (0.26, 2.28), (0.32, 1.96), (0.0, 1.94)]),
        (0.16,  [(0.0, 2.74), (0.15, 2.72), (0.24, 2.28), (0.28, 1.98), (0.0, 1.96)]),
        (0.45,  [(0.0, 2.16), (0.14, 2.14), (0.20, 2.02), (0.14, 1.96), (0.0, 1.94)]),
    ]
    mast_obj = H.loft_faceted("R44_MastFairing", cowl_st, mat=mat_air, parent=fus, bevel_width=0.012, split_angle=24.0)
    airframe_parts.append(mast_obj)

    # Mast upper intake louvers, aft engine bay cooling louvers, lower exhaust muffler & OAT probe
    for sd in (-1.0, 1.0):
        H.add_louver_panel(f"R44_MastLouvre_{sd}", 0.14, 0.24, 0.018, 5, loc=(sd * 0.17, -0.02, 2.52), rot=(0, sd * math.pi / 2, 0), mat_frame=mat_dark, mat_dark=mat_dark, parent=fus)
        H.add_louver_panel(f"R44_BayLouvre_{sd}", 0.16, 0.42, 0.020, 6, loc=(sd * 0.34, -1.04, 1.44), rot=(0, sd * math.pi / 2, 0), mat_frame=mat_dark, mat_dark=mat_dark, parent=fus)
    H.add_cylinder("R44_Pitot", 0.007, 0.010, 0.28, 8, loc=(0.0, 0.42, 2.22), rot=(math.pi / 2, 0, 0), mat=mat_chrome, parent=fus)
    H.add_cylinder("R44_Exhaust", 0.075, 0.085, 0.38, 16, loc=(0.0, -1.25, 1.02), rot=(math.pi / 2 + 0.18, 0, 0), mat=mat_exh, parent=fus)

    # 3. Slender tapered tailboom (y = -1.25 to -6.48, TRP = (-0.26, -6.38, 1.70))
    tail_stations = [
        (-6.48, 0.085, 1.72, 1.54),
        (-3.90, 0.190, 1.73, 1.32),
        (-1.25, 0.300, 1.74, 1.10),
    ]
    tail_obj, _ = H.loft_fuselage("R44_TailCone", tail_stations, n_len=48, n_rad=32, nx=2.0, nt=2.0, nb=2.0, cf=0.5, mat_body=mat_air, parent=fus)
    airframe_parts.append(tail_obj)

    # 4. Empennage (dorsal fin, ventral fin, starboard horizontal stab + endplate, red/white tailguard stinger, strobe, VHF antenna)
    up_fin = H.add_airfoil_fin("R44_UpperFin", (0.0, -5.85, 1.66), 0.44, (0.0, -6.38, 2.52), 0.24, thickness=0.10, axis='X', mat=mat_air, parent=fus)
    lo_fin = H.add_airfoil_fin("R44_LowerFin", (0.0, -5.90, 1.56), 0.38, (0.0, -6.30, 0.92), 0.20, thickness=0.10, axis='X', mat=mat_air, parent=fus)
    h_stab = H.add_airfoil_fin("R44_HStab", (0.08, -5.52, 1.48), 0.34, (0.78, -5.58, 1.48), 0.28, thickness=0.11, axis='Z', mat=mat_air, parent=fus)
    end_p = H.add_airfoil_fin("R44_Endplate", (0.78, -5.54, 1.36), 0.26, (0.78, -5.58, 1.64), 0.22, thickness=0.08, axis='X', mat=mat_air, parent=fus)
    airframe_parts.extend([up_fin, lo_fin, h_stab, end_p])

    H.add_tube("R44_TailGuard", [(0.0, -5.65, 1.32), (0.0, -5.90, 0.92), (0.0, -6.26, 0.80), (0.0, -6.62, 0.92)], 0.018, 8, mat=mat_stinger, parent=fus)
    H.add_cylinder("R44_TailBeacon", 0.028, 0.036, 0.075, 14, loc=(0.0, -5.75, 1.76), mat=mat_beacon, parent=fus)
    H.add_cylinder("R44_VHFAnt", 0.004, 0.007, 0.62, 6, loc=(0.0, -1.80, 1.98), rot=(-0.38, 0, 0), mat=mat_chrome, parent=fus)

    for part in airframe_parts:
        apply_side_atlas_uvs(part, Y_MIN, Y_MAX, Z_MIN, Z_MAX)

    # 5. Skids: navy blue cross-tubes + black/dark tubular runners (matching r44.jpg)
    H.build_skids(
        half_track=1.10, y_front=2.00, y_rear=-1.33, skid_r=0.042,
        strut_top_z=0.63, y_strut_f=1.05, y_strut_r=-0.55, top_half_w=0.56,
        mat_skid=mat_skid, mat_step=mat_dark,
    )
    for obj in bpy.data.objects:
        if obj.name.startswith("CrossTube_"):
            obj.data.materials.clear()
            obj.data.materials.append(mat_strut)

    # 6. Main Rotor (HUB z = 3.12, R = 5.03) & Port Tail Rotor (TRP = -0.26, -6.38, 1.70)
    H.build_main_rotor(
        hub_loc=(0.0, 0.0, 3.12), n_blades=2, radius=5.03, chord=0.254,
        hub_r=0.15, mast_h=0.60, mat_metal=mat_steel, mat_dark=mat_dark,
        mat_blade=mat_mrotor,
    )
    H.build_tail_rotor(
        hub_loc=(-0.26, -6.38, 1.70), n_blades=2, radius=0.735, chord=0.105,
        mat_metal=mat_steel, mat_dark=mat_dark,
        mat_blade=mat_trotor,
    )
    assign_pbr_to_rotor_blades(mat_mrotor, mat_trotor)

    # 7. Required Light Empties
    H.make_empty("NavLeft", loc=(-0.67, 0.90, 1.24))
    H.make_empty("NavRight", loc=(0.67, 0.90, 1.24))
    H.make_empty("NavTail", loc=(0.0, -6.48, 1.66))
    H.make_empty("StrobeTop", loc=(0.0, -5.75, 1.80))
    H.make_empty("StrobeBot", loc=(0.0, -0.35, 0.50))
    H.make_empty("LandingLight", loc=(0.0, 2.34, 0.86))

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
        os.path.join(repo_root, "native", "models", "r44.glb"),
        os.path.join(SCRIPT_DIR, "blend", "r44.blend"),
        os.path.join(SCRIPT_DIR, "textures", "r44"),
    )
