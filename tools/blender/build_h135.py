"""Builds a reference-matched Airbus H135 (EC135 SP-HXX HEMS) .blend and .glb in Blender 4.2.23 LTS.

Reference hallmarks (SP-HXX HEMS):
  - Bright rescue yellow fuselage, tailboom & Fenestron shroud with dynamic sweeping red chevrons
    and dark royal-blue belly stripe
  - Steeply raked glossy black nose cone & canopy brow with twin pitot/sensor probes and wire cutters
  - Large panoramic cockpit canopy, chin windows, front crew doors + sliding side doors with square
    and tall rear windows, door handles & sliding door rails
  - Black/dark-grey upper Safran Arrius 2B2+ twin-engine cowling with twin intakes, louvers,
    slanted metallic side exhausts, 'HEMS', 'EC135', Star-of-Life emblem, Polish flag & 'SP-HXX'
  - Bearingless 4-blade main rotor with red/yellow tip bands + shrouded 10-blade Fenestron tail fan
    with endplate horizontal stabilizers, ventral fin & dark charcoal skids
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
    'C': [(0.9, 0.82, 0.72, 1.0), (0.72, 1.0, 0.28, 1.0), (0.28, 1.0, 0.08, 0.78), (0.08, 0.78, 0.08, 0.22), (0.08, 0.22, 0.28, 0.0), (0.28, 0.0, 0.72, 0.0), (0.72, 0.0, 0.9, 0.18)],
    'E': [(0.12, 0.0, 0.12, 1.0), (0.12, 1.0, 0.88, 1.0), (0.12, 0.52, 0.76, 0.52), (0.12, 0.0, 0.88, 0.0)],
    'G': [(0.9, 0.82, 0.72, 1.0), (0.72, 1.0, 0.28, 1.0), (0.28, 1.0, 0.08, 0.78), (0.08, 0.78, 0.08, 0.22), (0.08, 0.22, 0.28, 0.0), (0.28, 0.0, 0.74, 0.0), (0.74, 0.0, 0.92, 0.20), (0.92, 0.20, 0.92, 0.46), (0.56, 0.46, 0.92, 0.46)],
    'H': [(0.12, 0.0, 0.12, 1.0), (0.88, 0.0, 0.88, 1.0), (0.12, 0.52, 0.88, 0.52)],
    'I': [(0.26, 1.0, 0.74, 1.0), (0.50, 0.0, 0.50, 1.0), (0.26, 0.0, 0.74, 0.0)],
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
    'W': [(0.04, 1.0, 0.26, 0.0), (0.26, 0.0, 0.50, 0.66), (0.50, 0.66, 0.74, 0.0), (0.74, 0.0, 0.96, 1.0)],
    'X': [(0.10, 1.0, 0.90, 0.0), (0.10, 0.0, 0.90, 1.0)],
    'Z': [(0.10, 1.0, 0.90, 1.0), (0.90, 1.0, 0.10, 0.0), (0.10, 0.0, 0.90, 0.0)],
    '1': [(0.26, 0.78, 0.54, 1.0), (0.54, 1.0, 0.54, 0.0), (0.24, 0.0, 0.84, 0.0)],
    '3': [(0.12, 0.84, 0.30, 1.0), (0.30, 1.0, 0.72, 1.0), (0.72, 1.0, 0.88, 0.80), (0.88, 0.80, 0.70, 0.54), (0.42, 0.54, 0.70, 0.54), (0.70, 0.54, 0.90, 0.34), (0.90, 0.34, 0.90, 0.18), (0.90, 0.18, 0.72, 0.0), (0.72, 0.0, 0.28, 0.0), (0.28, 0.0, 0.10, 0.16)],
    '5': [(0.88, 1.0, 0.16, 1.0), (0.16, 1.0, 0.14, 0.56), (0.14, 0.56, 0.72, 0.56), (0.72, 0.56, 0.90, 0.38), (0.90, 0.38, 0.90, 0.16), (0.90, 0.16, 0.70, 0.0), (0.70, 0.0, 0.24, 0.0), (0.24, 0.0, 0.10, 0.14)],
    '-': [(0.20, 0.48, 0.80, 0.48)],
    ' ': [],
}


def draw_vector_text_both_sides(
    img: np.ndarray, orm: np.ndarray, text: str,
    y_center: float, z_center: float, height_m: float, color_rgb,
    y_min: float, y_max: float, z_min: float, z_max: float,
    stroke_frac: float = 0.14, italic_shear: float = 0.08,
    char_aspect: float = 0.68, spacing: float = 0.22,
    rough_paint: float = 0.24, metal_paint: float = 0.06,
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


def generate_h135_airframe_pbr(tex_dir: str, y_min: float, y_max: float, z_min: float, z_max: float):
    """Generates reference-matched 2048x1024 SP-HXX HEMS (Airbus H135) PBR maps."""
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

    yellow_rgb = (0.98, 0.78, 0.04)
    red_rgb = (0.86, 0.10, 0.09)
    black_rgb = (0.09, 0.10, 0.115)
    blue_rgb = (0.08, 0.22, 0.56)
    white_rgb = (0.95, 0.95, 0.94)

    # Rescue yellow primary livery
    for c in range(3):
        img[:, :, c] = yellow_rgb[c]

    # Steeply raked glossy black nose cone & upper cockpit brow (matching SP-HXX)
    nose_black_z = 0.88 + np.clip((2.40 - y_m) / 0.80, 0.0, 1.0) * 1.10
    is_nose_black = (y_m >= 1.55) & (z_m >= nose_black_z)
    # Black/dark-grey upper Arrius twin-engine cowling deck (z > 2.38 aft of y=0.65, sloping back to y=-2.22)
    cowl_black_z = 2.32 - np.clip((-1.10 - y_m) / 1.15, 0.0, 1.0) * 0.40
    is_cowl_black = (y_m >= -2.25) & (y_m <= 1.40) & (z_m >= cowl_black_z)
    # Also black mast fairing front & top collar (y=-0.6..0.6, z=2.4..3.1)
    is_mast_black = (y_m >= -0.75) & (y_m <= 0.65) & (z_m >= 2.65)

    for c in range(3):
        img[:, :, c] = np.where(is_nose_black | is_cowl_black | is_mast_black, black_rgb[c], img[:, :, c])

    # Sweeping red chevrons along aft fuselage & tapering down the tailboom (iconic SP-HXX!)
    # Upper sweeping red arc: y in [-4.5, 0.5], rising softly around y=-0.8 then tapering into tailboom stripe
    arc_top1 = 1.62 - 0.14 * ((y_m + 0.6) ** 2) * (y_m > -1.8) + np.clip((-1.8 - y_m) / 3.0, 0.0, 1.0) * 0.25
    arc_bot1 = 1.38 - 0.18 * ((y_m + 0.6) ** 2) * (y_m > -1.8) + np.clip((-1.8 - y_m) / 3.0, 0.0, 1.0) * 0.36
    chev1 = (y_m >= -4.8) & (y_m <= 0.45) & (z_m >= arc_bot1) & (z_m <= arc_top1)
    # Second lower sweeping red swoosh from nose chin to aft belly
    arc_top2 = 1.24 + np.clip((-0.4 - y_m) / 1.6, 0.0, 1.0) * 0.28 - np.clip((y_m - 0.2) / 1.8, 0.0, 1.0) * 0.30
    arc_bot2 = arc_top2 - 0.14 * np.clip(1.0 - np.abs(y_m + 0.4) / 2.2, 0.15, 1.0)
    chev2 = (y_m >= -2.15) & (y_m <= 1.75) & (z_m >= arc_bot2) & (z_m <= arc_top2)
    # Red stripe along horizontal stabilizer endplate & Fenestron center bar
    fen_red = (y_m <= -5.50) & (y_m >= -6.85) & (np.abs(z_m - 1.95) < 0.045)
    stab_red = (y_m <= -4.15) & (y_m >= -4.80) & (z_m >= 2.02) & (z_m <= 2.18)

    for c in range(3):
        img[:, :, c] = np.where(chev1 | chev2 | fen_red | stab_red, red_rgb[c], img[:, :, c])

    # Dark royal-blue belly stripe along lower cabin sill (carrying rescue lettering)
    belly_z = 0.90 + np.clip((y_m - 1.1) / 1.4, 0.0, 1.0) * 0.16 - np.clip((-1.0 - y_m) / 1.0, 0.0, 1.0) * 0.05
    is_blue_belly = (y_m >= -1.55) & (y_m <= 2.05) & (np.abs(z_m - belly_z) < 0.09)
    for c in range(3):
        img[:, :, c] = np.where(is_blue_belly, blue_rgb[c], img[:, :, c])

    # Star of Life circular blue/white medical emblem on upper aft fuselage (y=-1.68, z=1.80)
    d_med = np.sqrt((y_m + 1.68) ** 2 + (z_m - 1.80) ** 2)
    med_white = d_med < 0.125
    med_ring = (d_med < 0.115) & (d_med > 0.104)
    # 6-arm medical cross inside circle
    ang_m = np.arctan2(z_m - 1.80, y_m + 1.68)
    cross_arms = (d_med < 0.095) & ((np.abs(np.sin(ang_m * 3.0)) < 0.28) | (d_med < 0.028))
    for c in range(3):
        img[:, :, c] = np.where(med_white, white_rgb[c], img[:, :, c])
        img[:, :, c] = np.where(med_ring | cross_arms, blue_rgb[c], img[:, :, c])

    # Polish white/red flag on upper vertical fin (y=-6.62..-6.26, z=3.08..3.26)
    pf_x = (y_m >= -6.64) & (y_m <= -6.26)
    pf_w = pf_x & (z_m >= 3.17) & (z_m <= 3.27)
    pf_r = pf_x & (z_m >= 3.07) & (z_m < 3.17)
    for c in range(3):
        img[:, :, c] = np.where(pf_w, white_rgb[c], img[:, :, c])
        img[:, :, c] = np.where(pf_r, red_rgb[c], img[:, :, c])

    # Aerospace skin micro-grain, staggered seams, rivets & inspection hatches
    stations = [0.06, 0.13, 0.21, 0.29, 0.37, 0.46, 0.55, 0.64, 0.73, 0.82, 0.91]
    stringers = [0.08, 0.17, 0.26, 0.36, 0.56, 0.66, 0.76, 0.86]
    hatches = [
        (0.39, 0.28, 0.045, 0.045),
        (0.55, 0.23, 0.050, 0.045),
        (0.39, 0.78, 0.045, 0.045),
        (0.55, 0.73, 0.050, 0.045),
    ]
    H._apply_aerospace_skin_detail(img, hmap, orm, stations, stringers, hatches, 0.20, 0.10, seed=135)

    # Soot around slanted Arrius twin exhausts (y=-1.75..-2.35, z=2.40..2.70)
    soot = np.exp(-((y_m + 1.95) / 0.40) ** 2) * np.exp(-((z_m - 2.52) / 0.16) ** 2) * 0.26
    img[:, :, :3] *= (1.0 - soot[:, :, None])
    orm[:, :, 1] = np.clip(orm[:, :, 1] + soot * 0.75, 0.08, 0.96)

    # Crisp markings: 'SP-HXX' centered inside yellow Fenestron fin, 'HEMS' on upper aft cabin, 'EC135' on mast,
    # and white 'LOTNICZE POGOTOWIE' on the dark-blue belly stripe!
    draw_vector_text_both_sides(img, orm, "SP-HXX", y_center=-6.40, z_center=2.84, height_m=0.125,
                                color_rgb=black_rgb, y_min=y_min, y_max=y_max, z_min=z_min, z_max=z_max,
                                stroke_frac=0.14, italic_shear=0.10)
    draw_vector_text_both_sides(img, orm, "HEMS", y_center=-1.64, z_center=2.04, height_m=0.095,
                                color_rgb=black_rgb, y_min=y_min, y_max=y_max, z_min=z_min, z_max=z_max,
                                stroke_frac=0.16, italic_shear=0.05)
    draw_vector_text_both_sides(img, orm, "EC135", y_center=-0.05, z_center=2.84, height_m=0.080,
                                color_rgb=white_rgb, y_min=y_min, y_max=y_max, z_min=z_min, z_max=z_max,
                                stroke_frac=0.14, italic_shear=0.06)
    draw_vector_text_both_sides(img, orm, "LOTNICZE POGOTOWIE", y_center=0.18, z_center=0.90, height_m=0.072,
                                color_rgb=white_rgb, y_min=y_min, y_max=y_max, z_min=z_min, z_max=z_max,
                                stroke_frac=0.14, italic_shear=0.05)

    img = np.clip(img, 0.0, 1.0)
    nrm = H.height_to_normal(hmap, strength=2.2)
    return (
        H.save_png(os.path.join(tex_dir, "h135_airframe_alb.png"), img, 'sRGB'),
        H.save_png(os.path.join(tex_dir, "h135_airframe_nrm.png"), nrm, 'Non-Color'),
        H.save_png(os.path.join(tex_dir, "h135_airframe_orm.png"), orm, 'Non-Color'),
    )


def generate_h135_rotor_pbr(tex_dir: str):
    """Generates H135 main rotor (dark grey with red/yellow tip bands) and Fenestron blade PBR maps."""
    os.makedirs(tex_dir, exist_ok=True)
    h, w = 256, 1024
    img = np.ones((h, w, 4), dtype=np.float32)
    hmap = np.full((h, w), 0.5, dtype=np.float32)
    orm = np.ones((h, w, 4), dtype=np.float32)
    grain = H.fbm2d(h, w, base_freq=24, octaves=4, seed=1350)
    for c, v in enumerate((0.18, 0.19, 0.21)):
        img[:, :, c] = v + (grain - 0.5) * 0.03
    le_h = int(h * 0.14)
    img[:le_h, :, :3] = 0.46 + (grain[:le_h, :, None] - 0.5) * 0.04
    hmap[le_h, :] = 0.25
    # Alternating red & rescue-yellow bands on outer 30% of blade (seen in h135.jpg!)
    for (f0, f1, col) in (
        (0.68, 0.78, (0.86, 0.10, 0.09)),
        (0.78, 0.86, (0.98, 0.78, 0.04)),
        (0.86, 0.94, (0.86, 0.10, 0.09)),
        (0.94, 1.00, (0.98, 0.78, 0.04)),
    ):
        img[:, int(w * f0):int(w * f1), :3] = col
    orm[:, :, 0] = 0.96
    orm[:, :, 1] = 0.30 + (grain - 0.5) * 0.06
    orm[:, :, 2] = 0.18
    orm[:le_h, :, 2] = 0.78
    mr_paths = (
        H.save_png(os.path.join(tex_dir, "h135_mrotor_alb.png"), np.clip(img, 0, 1), 'sRGB'),
        H.save_png(os.path.join(tex_dir, "h135_mrotor_nrm.png"), H.height_to_normal(hmap, 2.0), 'Non-Color'),
        H.save_png(os.path.join(tex_dir, "h135_mrotor_orm.png"), orm, 'Non-Color'),
    )

    img_t = np.ones((h, w, 4), dtype=np.float32)
    orm_t = np.ones((h, w, 4), dtype=np.float32)
    for c, v in enumerate((0.20, 0.22, 0.24)):
        img_t[:, :, c] = v + (grain - 0.5) * 0.03
    img_t[:, int(w * 0.86):, :3] = (0.94, 0.94, 0.92)
    orm_t[:, :, 0] = 0.96
    orm_t[:, :, 1] = 0.32 + (grain - 0.5) * 0.06
    orm_t[:, :, 2] = 0.25
    tr_paths = (
        H.save_png(os.path.join(tex_dir, "h135_trotor_alb.png"), np.clip(img_t, 0, 1), 'sRGB'),
        H.save_png(os.path.join(tex_dir, "h135_trotor_nrm.png"), H.height_to_normal(hmap, 1.8), 'Non-Color'),
        H.save_png(os.path.join(tex_dir, "h135_trotor_orm.png"), orm_t, 'Non-Color'),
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


def build_fenestron_shroud(center_y: float, center_z: float, r_inner: float, r_outer: float, thickness: float, mat_body, mat_inner, parent):
    """Builds a crisp edge-split hollow circular Fenestron duct + internal stator vanes."""
    bm = bmesh.new()
    segs = 36
    hx = thickness * 0.5
    ro_l, ro_r, ri_l, ri_r = [], [], [], []
    for i in range(segs):
        a = i / segs * 2.0 * math.pi
        cy = center_y + math.cos(a) * r_outer
        cz = center_z + math.sin(a) * r_outer
        iy = center_y + math.cos(a) * r_inner
        iz = center_z + math.sin(a) * r_inner
        ro_l.append(bm.verts.new(Vector((-hx, cy, cz))))
        ro_r.append(bm.verts.new(Vector((hx, cy, cz))))
        ri_l.append(bm.verts.new(Vector((-hx * 0.90, iy, iz))))
        ri_r.append(bm.verts.new(Vector((hx * 0.90, iy, iz))))

    for i in range(segs):
        inext = (i + 1) % segs
        f1 = bm.faces.new((ro_l[i], ro_r[i], ro_r[inext], ro_l[inext]))
        f1.material_index = 0
        f2 = bm.faces.new((ri_l[inext], ri_r[inext], ri_r[i], ri_l[i]))
        f2.material_index = 1
        f3 = bm.faces.new((ro_l[inext], ri_l[inext], ri_l[i], ro_l[i]))
        f3.material_index = 0
        f4 = bm.faces.new((ro_r[i], ri_r[i], ri_r[inext], ro_r[inext]))
        f4.material_index = 0

    duct = H.add_mesh_object("H135_FenestronDuct", bm, mat=[mat_body, mat_inner], parent=parent, smooth=True, split_angle=35.0)
    # 5 angled stator vanes behind the fan plane supporting the central Fenestron gearbox
    for k in range(5):
        ang = k * 2.0 * math.pi / 5.0 + 0.3
        H.add_box(f"H135_Stator_{k}", 0.04, 0.055, r_inner * 0.96, loc=(0.07, center_y + math.cos(ang) * r_inner * 0.48, center_z + math.sin(ang) * r_inner * 0.48), rot=(ang + math.pi / 2, 0, 0), mat=mat_inner, parent=parent)
    return duct


def build(out_glb: str, out_blend: str, tex_dir: str) -> None:
    H.reset_scene()

    Y_MIN, Y_MAX = -6.95, 3.20
    Z_MIN, Z_MAX = 0.0, 3.60

    alb_p, nrm_p, orm_p = generate_h135_airframe_pbr(tex_dir, Y_MIN, Y_MAX, Z_MIN, Z_MAX)
    mat_air = H.make_pbr_mat(
        "H135_Airframe", albedo_path=alb_p, normal_path=nrm_p, orm_path=orm_p,
        cull_back=True, clearcoat=0.90, coat_rough=0.04, normal_strength=0.60,
    )

    dk_a, dk_n, dk_o = H.generate_hardware_pbr(tex_dir, "h135_dark", kind="painted", base_rgb=(0.11, 0.12, 0.14), size=512, seed=301)
    mat_dark = H.make_pbr_mat("H135_Dark", dk_a, dk_n, dk_o, cull_back=True)

    st_a, st_n, st_o = H.generate_hardware_pbr(tex_dir, "h135_steel", kind="metal", base_rgb=(0.54, 0.57, 0.61), size=512, seed=302)
    mat_steel = H.make_pbr_mat("H135_Steel", st_a, st_n, st_o, cull_back=True)

    exh_a, exh_n, exh_o = H.generate_hardware_pbr(tex_dir, "h135_exh", kind="metal", base_rgb=(0.45, 0.41, 0.37), size=512, seed=303)
    mat_exh = H.make_pbr_mat("H135_Exhaust", exh_a, exh_n, exh_o, cull_back=True)

    mr_paths, tr_paths = generate_h135_rotor_pbr(tex_dir)
    mat_mrotor = H.make_pbr_mat("H135_MainRotor", *mr_paths, cull_back=True, clearcoat=0.35)
    mat_trotor = H.make_pbr_mat("H135_TailRotor", *tr_paths, cull_back=True, clearcoat=0.35)

    mat_glass = H.make_mat("H135_Glass", color=(0.12, 0.20, 0.25), roughness=0.03, metallic=0.22, alpha=0.30, cull_back=True)
    mat_chrome = H.make_mat("H135_Chrome", color=(0.85, 0.87, 0.90), roughness=0.12, metallic=0.96, cull_back=True)

    fus = H.make_empty("Fuselage")
    airframe_parts = []

    # 1. Modern smooth-contoured HEMS fuselage with steeply raked nose cone & panoramic canopy
    cab_stations = [
        (-2.15, 0.32, 2.15, 1.38),
        (-1.85, 0.62, 2.38, 1.02),
        (-1.35, 0.74, 2.48, 0.72),
        (-0.60, 0.78, 2.52, 0.64),
        (0.30,  0.78, 2.46, 0.62),
        (1.15,  0.76, 2.32, 0.62),
        (1.85,  0.70, 2.08, 0.66),
        (2.45,  0.54, 1.72, 0.76),
        (2.88,  0.34, 1.38, 0.90),
        (3.10,  0.14, 1.18, 1.02),
        (3.16,  0.02, 1.10, 1.06),
    ]

    def h135_glass(y, th, pt):
        s = math.sin(th)
        c = math.cos(th)
        # Panoramic cockpit canopy
        if 1.55 < y < 2.86 and s > -0.18 and abs(th - math.pi / 2) > 0.03:
            return True
        # Lower chin windows
        if 2.25 < y < 2.82 and -0.68 < s < -0.26 and abs(c) > 0.18:
            return True
        # Front crew doors + sliding side doors (square main window + tall rear window!)
        if abs(c) > 0.45 and -0.04 < s < 0.72:
            if (0.72 < y < 1.48) or (-0.58 < y < 0.60) or (-1.35 < y < -0.72):
                return True
        return False

    cab_obj, _ = H.loft_fuselage(
        "H135_Cabin", cab_stations, n_len=84, n_rad=52,
        nx=3.4, nt=2.6, nb=3.8, cf=0.45,
        mat_body=mat_air, mat_glass=mat_glass, glass_fn=h135_glass, parent=fus, split_angle=34.0,
    )
    airframe_parts.append(cab_obj)
    H.add_cabin_interior(y_seat=1.42, z_floor=0.68, half_w=0.64, tandem=False, parent=fus)

    # Structural window mullions, wipers, door handles, sliding rail, pitot probes & nose lamps
    H.add_box_polyline("H135_CenterPost", [(0.0, 2.85, 1.24), (0.0, 2.38, 1.74), (0.0, 1.54, 2.25)], 0.015, mat=mat_dark, parent=fus)
    H.add_box_polyline("H135_ClamshellSeam", [(0.0, -2.08, 1.18), (0.0, -1.96, 1.72), (0.0, -1.86, 2.15)], 0.013, mat=mat_dark, parent=fus)
    for sd in (-1.0, 1.0):
        H.add_box(f"H135_Wiper_{sd}", 0.014, 0.42, 0.014, loc=(sd * 0.24, 2.55, 1.58), rot=(0.76, 0, -sd * 0.16), mat=mat_dark, parent=fus)
        for yp in (1.50, 0.66, -0.64):
            hw = 0.74 if yp > 0 else 0.78
            H.add_box_polyline(f"H135_Pillar_{sd}_{yp:.2f}", [(sd * hw, yp, 0.90), (sd * hw, yp, 1.72), (sd * hw * 0.62, yp, 2.26)], 0.014, mat=mat_dark, parent=fus)
        H.add_box(f"H135_HandleF_{sd}", 0.028, 0.14, 0.032, loc=(sd * 0.78, 0.78, 1.22), mat=mat_chrome, parent=fus)
        H.add_box(f"H135_HandleS_{sd}", 0.028, 0.14, 0.032, loc=(sd * 0.80, 0.45, 1.22), mat=mat_chrome, parent=fus)
        H.add_box_polyline(f"H135_DoorRail_{sd}", [(sd * 0.79, -1.48, 1.38), (sd * 0.80, -0.52, 1.38)], 0.015, mat=mat_steel, parent=fus)
        H.add_cylinder(f"H135_NoseLamp_{sd}", 0.048, 0.052, 0.045, 16, loc=(sd * 0.14, 3.09, 1.06), rot=(math.pi / 2, 0, 0), mat=mat_chrome, parent=fus)
        # Forward pitot & sensor probes on black nose cone (seen in SP-HXX!)
        H.add_cylinder(f"H135_Pitot_{sd}", 0.008, 0.013, 0.36, 8, loc=(sd * 0.24, 3.14, 1.18), rot=(math.pi / 2, 0, 0), mat=mat_chrome, parent=fus)
    H.add_cylinder("H135_NoseSensor", 0.012, 0.018, 0.28, 8, loc=(0.0, 3.18, 0.96), rot=(math.pi / 2 + 0.22, 0, 0), mat=mat_dark, parent=fus)

    # 2. Black/dark-grey upper Arrius twin-engine cowling with slanted side exhausts & intake scoops
    cowl_st = [
        (-2.22, [(0.0, 2.50), (0.20, 2.48), (0.28, 2.28), (0.22, 2.10), (0.0, 2.10)]),
        (-1.45, [(0.0, 2.90), (0.42, 2.88), (0.58, 2.58), (0.52, 2.26), (0.0, 2.26)]),
        (-0.55, [(0.0, 3.02), (0.48, 3.00), (0.66, 2.66), (0.60, 2.34), (0.0, 2.34)]),
        (0.38,  [(0.0, 2.96), (0.44, 2.94), (0.58, 2.62), (0.52, 2.34), (0.0, 2.34)]),
        (1.08,  [(0.0, 2.68), (0.26, 2.66), (0.36, 2.44), (0.30, 2.26), (0.0, 2.26)]),
        (1.38,  [(0.0, 2.40), (0.10, 2.38), (0.14, 2.32), (0.10, 2.28), (0.0, 2.28)]),
    ]
    deck_obj = H.loft_faceted("H135_EngineDeck", cowl_st, mat=mat_air, parent=fus, bevel_width=0.014, split_angle=22.0)
    airframe_parts.append(deck_obj)

    for sd in (-1.0, 1.0):
        intake = H.add_box(f"H135_IntakeBox_{sd}", 0.24, 0.44, 0.26, loc=(sd * 0.34, 0.72, 2.66), mat=mat_air, parent=fus, bevel=0.015)
        airframe_parts.append(intake)
        H.add_cylinder(f"H135_Intake_{sd}", 0.14, 0.15, 0.14, 18, loc=(sd * 0.34, 0.94, 2.66), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=fus)
        H.add_louver_panel(f"H135_EngVent_{sd}", 0.24, 0.62, 0.03, 6, loc=(sd * 0.63, -0.58, 2.62), rot=(0, sd * math.pi / 2, 0), mat_frame=mat_dark, mat_dark=mat_dark, parent=fus)
        # Slanted metallic side exhausts (characteristic of H135 Arrius cowling!)
        H.add_cylinder(f"H135_Exhaust_{sd}", 0.135, 0.155, 0.52, 18, loc=(sd * 0.40, -1.80, 2.52), rot=(math.pi / 2 - 0.14, 0, sd * 0.32), mat=mat_exh, parent=fus)
        H.add_cylinder(f"H135_ExhaustIn_{sd}", 0.11, 0.11, 0.54, 16, loc=(sd * 0.41, -1.82, 2.52), rot=(math.pi / 2 - 0.14, 0, sd * 0.32), mat=mat_dark, parent=fus)

    # 3. High-mounted yellow tailboom + driveshaft spine fairing (Fenestron TRP = (0.0, -6.20, 1.95))
    boom_st = [
        (-5.80, [(0.0, 2.04), (0.11, 2.02), (0.16, 1.86), (0.11, 1.70), (0.0, 1.68)]),
        (-3.80, [(0.0, 2.18), (0.18, 2.16), (0.26, 1.90), (0.18, 1.66), (0.0, 1.64)]),
        (-1.75, [(0.0, 2.36), (0.26, 2.34), (0.37, 1.98), (0.26, 1.60), (0.0, 1.58)]),
    ]
    boom_obj = H.loft_faceted("H135_TailBoom", boom_st, mat=mat_air, parent=fus, bevel_width=0.010, split_angle=24.0)
    spine_st = [
        (-5.65, [(0.0, 2.14), (0.07, 2.12), (0.08, 2.00), (0.0, 2.00)]),
        (-1.85, [(0.0, 2.48), (0.10, 2.46), (0.12, 2.34), (0.0, 2.34)]),
    ]
    spine_obj = H.loft_faceted("H135_DriveSpine", spine_st, mat=mat_air, parent=fus, split_angle=24.0)
    airframe_parts.extend([boom_obj, spine_obj])

    # 4. Mid-boom horizontal stabilizer with endplate fins
    h_r = H.add_airfoil_fin("H135_HStab_R", (0.18, -4.35, 1.86), 0.48, (1.18, -4.52, 1.86), 0.36, thickness=0.11, axis='Z', mat=mat_air, parent=fus)
    h_l = H.add_airfoil_fin("H135_HStab_L", (-0.18, -4.35, 1.86), 0.48, (-1.18, -4.52, 1.86), 0.36, thickness=0.11, axis='Z', mat=mat_air, parent=fus)
    airframe_parts.extend([h_r, h_l])
    for sd in (-1.0, 1.0):
        ep = H.add_airfoil_fin(f"H135_Endplate_{sd}", (sd * 1.18, -4.46, 1.58), 0.40, (sd * 1.18, -4.64, 2.18), 0.30, thickness=0.09, axis='X', mat=mat_air, parent=fus)
        airframe_parts.append(ep)

    # 5. Shrouded 10-blade Fenestron duct + swept upper fin (with SP-HXX & Polish flag) + ventral fin
    fen_y, fen_z = -6.20, 1.95
    duct_obj = build_fenestron_shroud(fen_y, fen_z, r_inner=0.52, r_outer=0.73, thickness=0.28, mat_body=mat_air, mat_inner=mat_dark, parent=fus)
    up_fin = H.add_airfoil_fin("H135_UpperFin", (0.0, -5.78, 2.48), 0.74, (0.0, -6.72, 3.55), 0.42, thickness=0.12, axis='X', mat=mat_air, parent=fus)
    lo_fin = H.add_airfoil_fin("H135_LowerFin", (0.0, -5.82, 1.36), 0.56, (0.0, -6.18, 0.92), 0.26, thickness=0.11, axis='X', mat=mat_air, parent=fus)
    airframe_parts.extend([duct_obj, up_fin, lo_fin])

    H.add_tube("H135_TailSkid", [(0.0, -5.95, 0.96), (0.0, -6.18, 0.82), (0.0, -6.50, 0.92)], 0.020, 8, mat=mat_steel, parent=fus)

    # Wire-strike cutters & UHF antennas
    H.add_wire_cutter("H135_WSPS_Top", loc=(0.0, 1.65, 2.28), top=True, mat=mat_dark, parent=fus)
    H.add_wire_cutter("H135_WSPS_Bot", loc=(0.0, 2.25, 0.68), top=False, mat=mat_dark, parent=fus)
    H.add_wedge("H135_UHF", 0.018, 0.20, 0.28, taper_x=0.5, taper_z=0.5, loc=(0.0, -3.20, 2.38), rot=(-0.20, 0, 0), mat=mat_chrome, parent=fus)

    for part in airframe_parts:
        apply_side_atlas_uvs(part, Y_MIN, Y_MAX, Z_MIN, Z_MAX)

    # 6. HEMS dark charcoal low-profile skids + bear-paw pads
    H.build_skids(
        half_track=1.15, y_front=2.15, y_rear=-1.85, skid_r=0.052,
        strut_top_z=0.72, y_strut_f=1.18, y_strut_r=-0.92, top_half_w=0.68,
        mat_skid=mat_dark, mat_step=mat_dark, bear_paws=True,
    )

    # 7. Bearingless 4-Blade Main Rotor (HUB z = 3.53, R = 5.20) & 10-Blade Fenestron (0.0, -6.20, 1.95)
    H.build_main_rotor(
        hub_loc=(0.0, 0.0, 3.53), n_blades=4, radius=5.20, chord=0.27,
        hub_r=0.22, mast_h=0.46, mat_metal=mat_steel, mat_dark=mat_dark,
        mat_blade=mat_mrotor, sweep_tip=True, beanie_color=(0.14, 0.15, 0.17),
    )
    H.build_tail_rotor(
        hub_loc=(0.0, fen_y, fen_z), n_blades=10, radius=0.50, chord=0.065,
        fenestron=True, mat_metal=mat_steel, mat_dark=mat_dark,
        mat_blade=mat_trotor,
    )
    assign_pbr_to_rotor_blades(mat_mrotor, mat_trotor)
    beanie_obj = bpy.data.objects.get("HubBeanie")
    if beanie_obj is not None:
        beanie_obj.data.materials.clear()
        beanie_obj.data.materials.append(mat_dark)

    # 8. Required Light Empties
    H.make_empty("NavLeft", loc=(-1.18, -4.52, 2.16))
    H.make_empty("NavRight", loc=(1.18, -4.52, 2.16))
    H.make_empty("NavTail", loc=(0.0, -6.92, 1.95))
    H.make_empty("StrobeTop", loc=(0.0, -6.72, 3.58))
    H.make_empty("StrobeBot", loc=(0.0, -0.40, 0.60))
    H.make_empty("LandingLight", loc=(0.0, 3.10, 1.06))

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
        os.path.join(repo_root, "native", "models", "h135.glb"),
        os.path.join(SCRIPT_DIR, "blend", "h135.blend"),
        os.path.join(SCRIPT_DIR, "textures", "h135"),
    )
