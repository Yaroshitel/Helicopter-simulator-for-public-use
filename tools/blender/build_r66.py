"""Builds a reference-matched Robinson R66 Turbine (RA-06360) .blend and .glb in Blender 4.2.23 LTS.

Reference hallmarks (RA-06360):
  - Deep metallic teal-blue glossy finish with twin crisp white/silver cheat-line stripes
  - Deeper squared-off aft baggage compartment & prominent rear RR300 turbine exhaust duct with
    brushed metal heat shield lip
  - White 'R66 / TURBINE' cabin badge, circular aft emblem, 'RA-06360' tailboom registration,
    and Russian tricolor decal on upper vertical fin
  - Three dorsal blade/whip antennas along the upper tailboom
  - Tall tapered mast fairing, panoramic bubble windscreen, twin side doors with lower glazing,
    red/white striped tailguard stinger, and black/white striped port tail rotor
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
    'R': [(0.12, 0.0, 0.12, 1.0), (0.12, 1.0, 0.74, 1.0), (0.74, 1.0, 0.92, 0.82), (0.92, 0.82, 0.92, 0.60), (0.92, 0.60, 0.74, 0.46), (0.12, 0.46, 0.74, 0.46), (0.56, 0.46, 0.92, 0.0)],
    'S': [(0.88, 0.84, 0.70, 1.0), (0.70, 1.0, 0.26, 1.0), (0.26, 1.0, 0.10, 0.84), (0.10, 0.84, 0.10, 0.64), (0.10, 0.64, 0.28, 0.52), (0.28, 0.52, 0.74, 0.48), (0.74, 0.48, 0.90, 0.34), (0.90, 0.34, 0.90, 0.14), (0.90, 0.14, 0.72, 0.0), (0.72, 0.0, 0.26, 0.0), (0.26, 0.0, 0.08, 0.16)],
    'T': [(0.06, 1.0, 0.94, 1.0), (0.50, 0.0, 0.50, 1.0)],
    'U': [(0.10, 1.0, 0.10, 0.24), (0.10, 0.24, 0.28, 0.0), (0.28, 0.0, 0.72, 0.0), (0.72, 0.0, 0.90, 0.24), (0.90, 0.24, 0.90, 1.0)],
    '0': [(0.28, 1.0, 0.72, 1.0), (0.72, 1.0, 0.90, 0.76), (0.90, 0.76, 0.90, 0.24), (0.90, 0.24, 0.72, 0.0), (0.72, 0.0, 0.28, 0.0), (0.28, 0.0, 0.10, 0.24), (0.10, 0.24, 0.10, 0.76), (0.10, 0.76, 0.28, 1.0)],
    '3': [(0.12, 0.84, 0.30, 1.0), (0.30, 1.0, 0.72, 1.0), (0.72, 1.0, 0.88, 0.80), (0.88, 0.80, 0.70, 0.54), (0.42, 0.54, 0.70, 0.54), (0.70, 0.54, 0.90, 0.34), (0.90, 0.34, 0.90, 0.18), (0.90, 0.18, 0.72, 0.0), (0.72, 0.0, 0.28, 0.0), (0.28, 0.0, 0.10, 0.16)],
    '6': [(0.82, 0.88, 0.64, 1.0), (0.64, 1.0, 0.28, 1.0), (0.28, 1.0, 0.10, 0.74), (0.10, 0.74, 0.10, 0.20), (0.10, 0.20, 0.30, 0.0), (0.30, 0.0, 0.72, 0.0), (0.72, 0.0, 0.90, 0.18), (0.90, 0.18, 0.90, 0.38), (0.90, 0.38, 0.70, 0.54), (0.70, 0.54, 0.12, 0.54)],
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


def generate_r66_airframe_pbr(tex_dir: str, y_min: float, y_max: float, z_min: float, z_max: float):
    """Generates reference-matched 2048x1024 RA-06360 (R66 Turbine) PBR maps."""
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

    # Dark teal-blue metallic base (matching RA-06360, sRGB-calibrated for Forward+)
    teal_rgb = (0.075, 0.29, 0.43)
    for c in range(3):
        img[:, :, c] = teal_rgb[c]

    # White/silver twin cheat-line stripes sweeping cleanly from lower nose to aft baggage bulkhead
    aft_lift = np.clip((-0.20 - y_m) / 1.35, 0.0, 1.0) ** 1.2 * 0.30
    nose_drop = np.clip((y_m - 1.60) / 0.90, 0.0, 1.0) * 0.06
    z_st1 = 1.04 + aft_lift - nose_drop
    z_st2 = z_st1 - 0.048
    stripe_main = (np.abs(z_m - z_st1) < 0.022) & (y_m >= -1.52) & (y_m <= 2.50)
    stripe_thin = (np.abs(z_m - z_st2) < 0.008) & (y_m >= -1.52) & (y_m <= 2.50)
    silver_rgb = (0.90, 0.92, 0.93)
    for c in range(3):
        img[:, :, c] = np.where(stripe_main | stripe_thin, silver_rgb[c], img[:, :, c])

    # Circular white crest emblem on aft baggage bay flank (seen in RA-06360)
    d_crest = np.sqrt((y_m + 0.78) ** 2 + (z_m - 1.12) ** 2)
    crest_ring = (d_crest < 0.13)
    crest_inner = (d_crest < 0.11) & (d_crest > 0.085)
    for c in range(3):
        img[:, :, c] = np.where(crest_ring, 0.92, img[:, :, c])
        img[:, :, c] = np.where(crest_inner, 0.06, img[:, :, c])

    # Russian tricolor flag on upper vertical fin (y=-6.15..-5.85, z=2.12..2.32)
    fx = (y_m >= -6.22) & (y_m <= -5.88)
    f_w = fx & (z_m >= 2.26) & (z_m <= 2.33)
    f_b = fx & (z_m >= 2.19) & (z_m < 2.26)
    f_r = fx & (z_m >= 2.12) & (z_m < 2.19)
    for c, val in enumerate((0.94, 0.94, 0.93)):
        img[:, :, c] = np.where(f_w, val, img[:, :, c])
    for c, val in enumerate((0.08, 0.24, 0.68)):
        img[:, :, c] = np.where(f_b, val, img[:, :, c])
    for c, val in enumerate((0.82, 0.12, 0.12)):
        img[:, :, c] = np.where(f_r, val, img[:, :, c])

    # Aerospace skin micro-grain, staggered seams, rivets & inspection hatches
    stations = [0.06, 0.14, 0.22, 0.30, 0.39, 0.48, 0.57, 0.66, 0.75, 0.84, 0.92]
    stringers = [0.08, 0.17, 0.26, 0.36, 0.56, 0.66, 0.76, 0.86]
    hatches = [
        (0.41, 0.29, 0.042, 0.045),
        (0.56, 0.24, 0.045, 0.045),
        (0.41, 0.79, 0.042, 0.045),
        (0.56, 0.74, 0.045, 0.045),
    ]
    H._apply_aerospace_skin_detail(img, hmap, orm, stations, stringers, hatches, 0.18, 0.28, seed=66)

    # Turbine exhaust soot darkening around aft top duct (y≈-1.45..-2.1, z≈1.78..2.02)
    soot = np.exp(-((y_m + 1.65) / 0.45) ** 2) * np.exp(-((z_m - 1.88) / 0.18) ** 2) * 0.28
    img[:, :, :3] *= (1.0 - soot[:, :, None])
    orm[:, :, 1] = np.clip(orm[:, :, 1] + soot * 0.75, 0.08, 0.96)
    orm[:, :, 2] = np.where(stripe_main | stripe_thin, 0.14, orm[:, :, 2])

    # Crisp 'RA-06360' tailboom registration & 'R66 TURBINE' cabin badge
    draw_vector_text_both_sides(img, orm, "RA-06360", y_center=-3.55, z_center=1.74, height_m=0.21,
                                color_rgb=silver_rgb, y_min=y_min, y_max=y_max, z_min=z_min, z_max=z_max,
                                stroke_frac=0.14, italic_shear=0.06)
    draw_vector_text_both_sides(img, orm, "R66", y_center=-0.42, z_center=1.70, height_m=0.115,
                                color_rgb=silver_rgb, y_min=y_min, y_max=y_max, z_min=z_min, z_max=z_max,
                                stroke_frac=0.15, italic_shear=0.12)
    draw_vector_text_both_sides(img, orm, "TURBINE", y_center=-0.42, z_center=1.57, height_m=0.055,
                                color_rgb=silver_rgb, y_min=y_min, y_max=y_max, z_min=z_min, z_max=z_max,
                                stroke_frac=0.14, italic_shear=0.08)

    img = np.clip(img, 0.0, 1.0)
    nrm = H.height_to_normal(hmap, strength=2.2)
    return (
        H.save_png(os.path.join(tex_dir, "r66_airframe_alb.png"), img, 'sRGB'),
        H.save_png(os.path.join(tex_dir, "r66_airframe_nrm.png"), nrm, 'Non-Color'),
        H.save_png(os.path.join(tex_dir, "r66_airframe_orm.png"), orm, 'Non-Color'),
    )


def generate_r66_rotor_pbr(tex_dir: str):
    os.makedirs(tex_dir, exist_ok=True)
    h, w = 256, 1024
    img = np.ones((h, w, 4), dtype=np.float32)
    hmap = np.full((h, w), 0.5, dtype=np.float32)
    orm = np.ones((h, w, 4), dtype=np.float32)
    grain = H.fbm2d(h, w, base_freq=24, octaves=4, seed=660)
    for c, v in enumerate((0.20, 0.21, 0.23)):
        img[:, :, c] = v + (grain - 0.5) * 0.03
    le_h = int(h * 0.14)
    img[:le_h, :, :3] = 0.50 + (grain[:le_h, :, None] - 0.5) * 0.04
    hmap[le_h, :] = 0.25
    u0, u1 = int(w * 0.86), int(w * 0.92)
    img[:, u0:u1, :3] = (0.94, 0.94, 0.92)
    img[:, u1:, :3] = (0.92, 0.42, 0.06)
    orm[:, :, 0] = 0.96
    orm[:, :, 1] = 0.30 + (grain - 0.5) * 0.06
    orm[:, :, 2] = 0.22
    orm[:le_h, :, 2] = 0.78
    orm[:, u0:, 2] = 0.06
    mr_paths = (
        H.save_png(os.path.join(tex_dir, "r66_mrotor_alb.png"), np.clip(img, 0, 1), 'sRGB'),
        H.save_png(os.path.join(tex_dir, "r66_mrotor_nrm.png"), H.height_to_normal(hmap, 2.0), 'Non-Color'),
        H.save_png(os.path.join(tex_dir, "r66_mrotor_orm.png"), orm, 'Non-Color'),
    )

    img_t = np.ones((h, w, 4), dtype=np.float32)
    orm_t = np.ones((h, w, 4), dtype=np.float32)
    yy, xx = np.mgrid[0:h, 0:w]
    stripe_phase = (((xx / float(w)) * 5.0 + (yy / float(h)) * 0.35) % 1.0) < 0.5
    for c in range(3):
        img_t[:, :, c] = np.where(stripe_phase, 0.92, 0.08) + (grain - 0.5) * 0.03
    img_t[:, :int(w * 0.16), :3] = (0.14, 0.15, 0.16)
    orm_t[:, :, 0] = 0.96
    orm_t[:, :, 1] = 0.28 + (grain - 0.5) * 0.06
    orm_t[:, :, 2] = 0.10
    tr_paths = (
        H.save_png(os.path.join(tex_dir, "r66_trotor_alb.png"), np.clip(img_t, 0, 1), 'sRGB'),
        H.save_png(os.path.join(tex_dir, "r66_trotor_nrm.png"), H.height_to_normal(hmap, 1.8), 'Non-Color'),
        H.save_png(os.path.join(tex_dir, "r66_trotor_orm.png"), orm_t, 'Non-Color'),
    )
    return mr_paths, tr_paths


def generate_striped_stinger_pbr(tex_dir: str):
    os.makedirs(tex_dir, exist_ok=True)
    h, w = 128, 512
    img = np.ones((h, w, 4), dtype=np.float32)
    orm = np.ones((h, w, 4), dtype=np.float32)
    hmap = np.full((h, w), 0.5, dtype=np.float32)
    grain = H.fbm2d(h, w, base_freq=16, octaves=3, seed=665)
    _, xx = np.mgrid[0:h, 0:w]
    red = ((xx / float(w) * 10.0) % 1.0) < 0.5
    img[:, :, 0] = np.where(red, 0.84, 0.94) + (grain - 0.5) * 0.03
    img[:, :, 1] = np.where(red, 0.10, 0.94) + (grain - 0.5) * 0.03
    img[:, :, 2] = np.where(red, 0.09, 0.92) + (grain - 0.5) * 0.03
    orm[:, :, 0] = 0.95
    orm[:, :, 1] = 0.28
    orm[:, :, 2] = 0.15
    return (
        H.save_png(os.path.join(tex_dir, "r66_stinger_alb.png"), np.clip(img, 0, 1), 'sRGB'),
        H.save_png(os.path.join(tex_dir, "r66_stinger_nrm.png"), H.height_to_normal(hmap, 1.5), 'Non-Color'),
        H.save_png(os.path.join(tex_dir, "r66_stinger_orm.png"), orm, 'Non-Color'),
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

    Y_MIN, Y_MAX = -6.70, 2.55
    Z_MIN, Z_MAX = 0.0, 3.20

    alb_p, nrm_p, orm_p = generate_r66_airframe_pbr(tex_dir, Y_MIN, Y_MAX, Z_MIN, Z_MAX)
    mat_air = H.make_pbr_mat(
        "R66_Airframe", albedo_path=alb_p, normal_path=nrm_p, orm_path=orm_p,
        cull_back=True, clearcoat=0.94, coat_rough=0.03, normal_strength=0.60,
    )

    tl_a, tl_n, tl_o = H.generate_hardware_pbr(tex_dir, "r66_tealstrut", kind="painted", base_rgb=(0.075, 0.29, 0.43), size=512, seed=601)
    mat_strut = H.make_pbr_mat("R66_Strut", tl_a, tl_n, tl_o, cull_back=True, clearcoat=0.85)

    sk_a, sk_n, sk_o = H.generate_hardware_pbr(tex_dir, "r66_skid", kind="painted", base_rgb=(0.12, 0.13, 0.15), size=512, seed=602)
    mat_skid = H.make_pbr_mat("R66_Skid", sk_a, sk_n, sk_o, cull_back=True, clearcoat=0.25)

    dk_a, dk_n, dk_o = H.generate_hardware_pbr(tex_dir, "r66_dark", kind="painted", base_rgb=(0.11, 0.12, 0.14), size=512, seed=603)
    mat_dark = H.make_pbr_mat("R66_Dark", dk_a, dk_n, dk_o, cull_back=True)

    st_a, st_n, st_o = H.generate_hardware_pbr(tex_dir, "r66_steel", kind="metal", base_rgb=(0.56, 0.59, 0.63), size=512, seed=604)
    mat_steel = H.make_pbr_mat("R66_Steel", st_a, st_n, st_o, cull_back=True)

    exh_a, exh_n, exh_o = H.generate_hardware_pbr(tex_dir, "r66_exh", kind="metal", base_rgb=(0.54, 0.51, 0.48), size=512, seed=605)
    mat_exh = H.make_pbr_mat("R66_Exhaust", exh_a, exh_n, exh_o, cull_back=True)

    stg_a, stg_n, stg_o = generate_striped_stinger_pbr(tex_dir)
    mat_stinger = H.make_pbr_mat("R66_Stinger", stg_a, stg_n, stg_o, cull_back=True, clearcoat=0.4)

    mr_paths, tr_paths = generate_r66_rotor_pbr(tex_dir)
    mat_mrotor = H.make_pbr_mat("R66_MainRotor", *mr_paths, cull_back=True, clearcoat=0.35)
    mat_trotor = H.make_pbr_mat("R66_TailRotor", *tr_paths, cull_back=True, clearcoat=0.35)

    mat_glass = H.make_mat("R66_Glass", color=(0.14, 0.22, 0.28), roughness=0.03, metallic=0.22, alpha=0.30, cull_back=True)
    mat_chrome = H.make_mat("R66_Chrome", color=(0.85, 0.87, 0.90), roughness=0.12, metallic=0.96, cull_back=True)

    fus = H.make_empty("Fuselage")
    airframe_parts = []

    # 1. Wider 5-seat R66 fuselage with deeper, squared-off aft baggage compartment (matching RA-06360)
    cab_stations = [
        (-1.48, 0.28, 1.98, 1.12),
        (-1.42, 0.44, 2.02, 0.96),
        (-1.10, 0.58, 2.12, 0.72),
        (-0.65, 0.68, 2.20, 0.60),
        (-0.20, 0.73, 2.22, 0.56),
        (0.25,  0.74, 2.14, 0.54),
        (0.85,  0.74, 2.08, 0.53),
        (1.45,  0.68, 1.94, 0.56),
        (1.95,  0.54, 1.68, 0.66),
        (2.30,  0.32, 1.38, 0.80),
        (2.44,  0.14, 1.16, 0.96),
        (2.49,  0.02, 1.06, 1.02),
    ]

    def r66_glass(y, th, pt):
        s = math.sin(th)
        c = math.cos(th)
        if 1.24 < y < 2.40 and s > -0.34 and abs(th - math.pi / 2) > 0.03:
            return True
        if abs(c) > 0.44:
            if (0.46 < y < 1.16) or (-0.14 < y < 0.38):
                if (0.04 < s < 0.78) or (-0.36 < s < -0.06):
                    return True
        return False

    cab_obj, _ = H.loft_fuselage(
        "R66_Cabin", cab_stations, n_len=84, n_rad=52,
        nx=2.8, nt=2.3, nb=3.4, cf=0.44,
        mat_body=mat_air, mat_glass=mat_glass, glass_fn=r66_glass, parent=fus, split_angle=35.0,
    )
    airframe_parts.append(cab_obj)
    H.add_cabin_interior(y_seat=0.72, z_floor=0.58, half_w=0.60, tandem=False, parent=fus)

    # Window mullions, door horizontal beltlines, handles & dual recessed nose LED landing lamps
    H.add_box_polyline("WindscreenBow", [(0.0, 2.40, 1.08), (0.0, 2.05, 1.56), (0.0, 1.30, 1.96)], 0.014, mat=mat_dark, parent=fus)
    for sd in (-1.0, 1.0):
        for yz in (1.20, 0.42, -0.18):
            hw = 0.71 if yz > 0 else 0.69
            H.add_box_polyline(f"Pillar_{sd}_{yz:.2f}", [(sd * hw, yz, 0.80), (sd * hw * 0.96, yz, 1.56), (sd * hw * 0.65, yz, 2.00)], 0.014, mat=mat_dark, parent=fus)
        H.add_box_polyline(f"DoorBeltF_{sd}", [(sd * 0.73, 0.46, 1.16), (sd * 0.72, 1.16, 1.16)], 0.011, mat=mat_dark, parent=fus)
        H.add_box_polyline(f"DoorBeltR_{sd}", [(sd * 0.71, -0.14, 1.18), (sd * 0.73, 0.38, 1.18)], 0.011, mat=mat_dark, parent=fus)
        H.add_box(f"R66_HandleF_{sd}", 0.025, 0.13, 0.026, loc=(sd * 0.74, 0.56, 1.14), mat=mat_chrome, parent=fus)
        H.add_box(f"R66_HandleR_{sd}", 0.025, 0.13, 0.026, loc=(sd * 0.72, -0.06, 1.16), mat=mat_chrome, parent=fus)
        H.add_cylinder(f"R66_LdgLight_{sd}", 0.046, 0.052, 0.045, 18, loc=(sd * 0.10, 2.44, 1.04), rot=(math.pi / 2, 0, 0), mat=mat_chrome, parent=fus)

    # 2. Tall tapered R66 mast fairing & RR300 turbine cowling + prominent brushed-metal rear exhaust duct
    cowl_st = [
        (-1.46, [(0.0, 2.04), (0.20, 2.02), (0.30, 1.76), (0.22, 1.52), (0.0, 1.50)]),
        (-0.85, [(0.0, 2.34), (0.28, 2.32), (0.38, 1.96), (0.30, 1.62), (0.0, 1.60)]),
        (-0.20, [(0.0, 3.04), (0.16, 3.02), (0.28, 2.48), (0.36, 2.08), (0.0, 2.06)]),
        (0.20,  [(0.0, 3.04), (0.15, 3.02), (0.25, 2.48), (0.32, 2.08), (0.0, 2.06)]),
        (0.55,  [(0.0, 2.32), (0.12, 2.30), (0.18, 2.16), (0.12, 2.06), (0.0, 2.04)]),
    ]
    mast_obj = H.loft_faceted("R66_MastCowl", cowl_st, mat=mat_air, parent=fus, bevel_width=0.012, split_angle=24.0)
    airframe_parts.append(mast_obj)
    H.add_cylinder("R66_Pitot", 0.007, 0.011, 0.30, 8, loc=(0.0, 0.50, 2.44), rot=(math.pi / 2, 0, 0), mat=mat_chrome, parent=fus)

    # Prominent rear RR300 turbine exhaust duct with brushed metal heat shield lip
    H.add_cylinder("R66_ExhaustShroud", 0.165, 0.185, 0.42, 22, loc=(0.0, -1.48, 1.90), rot=(math.pi / 2 - 0.10, 0, 0), mat=mat_exh, parent=fus)
    H.add_cylinder("R66_ExhaustInner", 0.132, 0.132, 0.45, 20, loc=(0.0, -1.50, 1.90), rot=(math.pi / 2 - 0.10, 0, 0), mat=mat_dark, parent=fus)
    for sd in (-1.0, 1.0):
        H.add_louver_panel(f"R66_Louvre_{sd}", 0.18, 0.44, 0.022, 6, loc=(sd * 0.36, -1.04, 1.84), rot=(0, sd * math.pi / 2, 0), mat_frame=mat_dark, mat_dark=mat_dark, parent=fus)

    # 3. Sleek tapered tailboom (y = -1.35 to -6.50, TRP = (-0.28, -6.45, 1.80))
    tail_stations = [
        (-6.50, 0.090, 1.84, 1.66),
        (-3.90, 0.195, 1.88, 1.46),
        (-1.35, 0.310, 1.92, 1.24),
    ]
    tail_obj, _ = H.loft_fuselage("R66_TailCone", tail_stations, n_len=48, n_rad=32, nx=2.0, nt=2.0, nb=2.0, cf=0.5, mat_body=mat_air, parent=fus)
    airframe_parts.append(tail_obj)

    # 4. Empennage + 3 signature dorsal blade antennas on upper tailboom + red/white stinger!
    up_fin = H.add_airfoil_fin("R66_UpperFin", (0.0, -5.85, 1.78), 0.46, (0.0, -6.38, 2.66), 0.25, thickness=0.10, axis='X', mat=mat_air, parent=fus)
    lo_fin = H.add_airfoil_fin("R66_LowerFin", (0.0, -5.90, 1.68), 0.38, (0.0, -6.32, 0.98), 0.22, thickness=0.10, axis='X', mat=mat_air, parent=fus)
    h_stab = H.add_airfoil_fin("R66_HStab", (0.08, -5.58, 1.60), 0.34, (0.82, -5.64, 1.60), 0.28, thickness=0.11, axis='Z', mat=mat_air, parent=fus)
    end_p = H.add_airfoil_fin("R66_Endplate", (0.82, -5.60, 1.46), 0.28, (0.82, -5.64, 1.78), 0.25, thickness=0.08, axis='X', mat=mat_air, parent=fus)
    airframe_parts.extend([up_fin, lo_fin, h_stab, end_p])

    H.add_tube("R66_TailGuard", [(0.0, -5.70, 1.42), (0.0, -5.98, 1.00), (0.0, -6.28, 0.86), (0.0, -6.64, 0.96)], 0.018, 8, mat=mat_stinger, parent=fus)

    # Three white dorsal blade antennas spaced along upper tailboom (seen in RA-06360!)
    for idx, (ay, az, ah) in enumerate(((-2.05, 2.04, 0.28), (-3.05, 2.02, 0.30), (-4.15, 1.98, 0.28))):
        H.add_wedge(f"R66_DorsalAnt_{idx}", 0.014, 0.08, ah, taper_x=0.5, taper_z=0.35, loc=(0.0, ay, az), rot=(-0.48, 0, 0), mat=mat_chrome, parent=fus)
    H.add_box("R66_BellyBlade", 0.014, 0.18, 0.16, loc=(0.0, 0.65, 0.44), mat=mat_dark, parent=fus)

    for part in airframe_parts:
        apply_side_atlas_uvs(part, Y_MIN, Y_MAX, Z_MIN, Z_MAX)

    # 5. Skids: teal-blue cross-tubes + dark runners
    H.build_skids(
        half_track=1.14, y_front=1.95, y_rear=-1.35, skid_r=0.044,
        strut_top_z=0.64, y_strut_f=1.10, y_strut_r=-0.52, top_half_w=0.60,
        mat_skid=mat_skid, mat_step=mat_dark,
    )
    for obj in bpy.data.objects:
        if obj.name.startswith("CrossTube_"):
            obj.data.materials.clear()
            obj.data.materials.append(mat_strut)

    # 6. Main Rotor (HUB z = 3.43, R = 5.03) & Port Tail Rotor (TRP = -0.28, -6.45, 1.80)
    H.build_main_rotor(
        hub_loc=(0.0, 0.0, 3.43), n_blades=2, radius=5.03, chord=0.254,
        hub_r=0.16, mast_h=0.64, mat_metal=mat_steel, mat_dark=mat_dark,
        mat_blade=mat_mrotor,
    )
    H.build_tail_rotor(
        hub_loc=(-0.28, -6.45, 1.80), n_blades=2, radius=0.76, chord=0.105,
        mat_metal=mat_steel, mat_dark=mat_dark,
        mat_blade=mat_trotor,
    )
    assign_pbr_to_rotor_blades(mat_mrotor, mat_trotor)

    # 7. Required Light Empties
    H.make_empty("NavLeft", loc=(-0.74, 0.95, 1.32))
    H.make_empty("NavRight", loc=(0.74, 0.95, 1.32))
    H.make_empty("NavTail", loc=(0.0, -6.50, 1.75))
    H.make_empty("StrobeTop", loc=(0.0, -6.38, 2.70))
    H.make_empty("StrobeBot", loc=(0.0, -0.35, 0.50))
    H.make_empty("LandingLight", loc=(0.0, 2.46, 1.04))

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
        os.path.join(repo_root, "native", "models", "r66.glb"),
        os.path.join(SCRIPT_DIR, "blend", "r66.blend"),
        os.path.join(SCRIPT_DIR, "textures", "r66"),
    )
