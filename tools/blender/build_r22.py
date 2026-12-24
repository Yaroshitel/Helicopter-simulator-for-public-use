"""Builds a reference-matched Robinson R22 Beta II (CC-AOP) .blend and .glb in Blender 4.2.23 LTS.

Reference hallmarks (CC-AOP):
  - Dark metallic charcoal-grey cabin, mast fairing, and tailboom with glossy clearcoat PBR maps
  - Vibrant orange aft-cabin/cowling wrap stripe with white 'R22 Beta II' lettering
  - Crisp white 'CC-AOP' tailboom registration, mast emblem, and upper mast cooling louvers
  - Wrap-around clear bubble windscreen with dark center mullion, side doors with curved glazing,
    small chin air vent, and recessed nose landing lamp
  - Exposed Lycoming O-360 4-cylinder piston engine with side cooling scroll/volute, exhaust headers,
    muffler, belt sheaves, and welded steel-tube truss supporting the slender tapered tailboom
  - Low dark-grey tubular skids with curved forward tips, wear shoes, and steps
  - 2-blade teetering main rotor + port 2-blade tail rotor + required light Empties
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


# ---------------------------------------------------------------------------
# ANTI-ALIASED VECTOR FONT + BILATERAL SIDE-ELEVATION UV PROJECTION
# ---------------------------------------------------------------------------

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
    '1': [(0.26, 0.78, 0.54, 1.0), (0.54, 1.0, 0.54, 0.0), (0.24, 0.0, 0.84, 0.0)],
    '2': [(0.10, 0.76, 0.28, 1.0), (0.28, 1.0, 0.74, 1.0), (0.74, 1.0, 0.90, 0.80), (0.90, 0.80, 0.86, 0.58), (0.86, 0.58, 0.10, 0.0), (0.10, 0.0, 0.92, 0.0)],
    '3': [(0.12, 0.84, 0.30, 1.0), (0.30, 1.0, 0.72, 1.0), (0.72, 1.0, 0.88, 0.80), (0.88, 0.80, 0.70, 0.54), (0.42, 0.54, 0.70, 0.54), (0.70, 0.54, 0.90, 0.34), (0.90, 0.34, 0.90, 0.18), (0.90, 0.18, 0.72, 0.0), (0.72, 0.0, 0.28, 0.0), (0.28, 0.0, 0.10, 0.16)],
    '4': [(0.74, 0.0, 0.74, 1.0), (0.74, 1.0, 0.08, 0.32), (0.08, 0.32, 0.94, 0.32)],
    '5': [(0.88, 1.0, 0.16, 1.0), (0.16, 1.0, 0.14, 0.56), (0.14, 0.56, 0.72, 0.56), (0.72, 0.56, 0.90, 0.38), (0.90, 0.38, 0.90, 0.16), (0.90, 0.16, 0.70, 0.0), (0.70, 0.0, 0.24, 0.0), (0.24, 0.0, 0.10, 0.14)],
    '6': [(0.82, 0.88, 0.64, 1.0), (0.64, 1.0, 0.28, 1.0), (0.28, 1.0, 0.10, 0.74), (0.10, 0.74, 0.10, 0.20), (0.10, 0.20, 0.30, 0.0), (0.30, 0.0, 0.72, 0.0), (0.72, 0.0, 0.90, 0.18), (0.90, 0.18, 0.90, 0.38), (0.90, 0.38, 0.70, 0.54), (0.70, 0.54, 0.12, 0.54)],
    '7': [(0.10, 1.0, 0.92, 1.0), (0.92, 1.0, 0.34, 0.0)],
    '8': [(0.28, 1.0, 0.72, 1.0), (0.72, 1.0, 0.88, 0.82), (0.88, 0.82, 0.88, 0.64), (0.88, 0.64, 0.70, 0.52), (0.70, 0.52, 0.30, 0.52), (0.30, 0.52, 0.12, 0.64), (0.12, 0.64, 0.12, 0.82), (0.12, 0.82, 0.28, 1.0), (0.30, 0.52, 0.10, 0.36), (0.10, 0.36, 0.10, 0.16), (0.10, 0.16, 0.28, 0.0), (0.28, 0.0, 0.72, 0.0), (0.72, 0.0, 0.90, 0.16), (0.90, 0.16, 0.90, 0.36), (0.90, 0.36, 0.70, 0.52)],
    '9': [(0.88, 0.48, 0.28, 0.48), (0.28, 0.48, 0.10, 0.64), (0.10, 0.64, 0.10, 0.84), (0.10, 0.84, 0.28, 1.0), (0.28, 1.0, 0.72, 1.0), (0.72, 1.0, 0.90, 0.80), (0.90, 0.80, 0.90, 0.20), (0.90, 0.20, 0.70, 0.0), (0.70, 0.0, 0.24, 0.0)],
    '-': [(0.20, 0.48, 0.80, 0.48)],
    '.': [(0.45, 0.04, 0.55, 0.04)],
    ' ': [],
}


def draw_vector_text_both_sides(
    img: np.ndarray,
    orm: np.ndarray,
    text: str,
    y_center: float,
    z_center: float,
    height_m: float,
    color_rgb: tuple[float, float, float],
    y_min: float,
    y_max: float,
    z_min: float,
    z_max: float,
    stroke_frac: float = 0.14,
    italic_shear: float = 0.16,
    char_aspect: float = 0.68,
    spacing: float = 0.24,
    rough_paint: float = 0.28,
    metal_paint: float = 0.06,
) -> None:
    """Renders crisp anti-aliased vector lettering onto both Port and Starboard halves in meter coords."""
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
                vx = bx2 - ax
                vy = by2 - ay
                denom = vx * vx + vy * vy + 1e-6
                t = np.clip(((xx - ax) * vx + (yy - ay) * vy) / denom, 0.0, 1.0)
                dx = xx - (ax + t * vx)
                dy = yy - (ay + t * vy)
                d = np.sqrt(dx * dx + dy * dy)
                dist_min = np.minimum(dist_min, d)

        alpha = np.clip(1.0 - (dist_min - stroke_r) / 1.4, 0.0, 1.0)
        if np.any(alpha > 0.01):
            for c in range(3):
                img[y0:y1, x0:x1, c] = img[y0:y1, x0:x1, c] * (1.0 - alpha) + color_rgb[c] * alpha
            orm[y0:y1, x0:x1, 1] = orm[y0:y1, x0:x1, 1] * (1.0 - alpha) + rough_paint * alpha
            orm[y0:y1, x0:x1, 2] = orm[y0:y1, x0:x1, 2] * (1.0 - alpha) + metal_paint * alpha


def apply_side_atlas_uvs(obj, y_min: float, y_max: float, z_min: float, z_max: float) -> None:
    """Assigns clean Port/Starboard side-elevation atlas UVs in physical (Y, Z) coordinates."""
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
                u = ty
                v = 0.52 + 0.46 * tz
            else:
                u = 1.0 - ty
                v = 0.02 + 0.46 * tz
            lp[uv_layer].uv = (u, v)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def generate_r22_airframe_pbr(tex_dir: str, y_min: float, y_max: float, z_min: float, z_max: float):
    """Generates reference-matched 2048x1024 CC-AOP (R22 Beta II) PBR maps."""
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

    # Dark metallic charcoal-grey fuselage (matching CC-AOP reference, sRGB-calibrated for Forward+)
    base_grey = np.array([0.32, 0.33, 0.32], dtype=np.float32)
    for c in range(3):
        img[:, :, c] = base_grey[c]

    # Subtle silver-grey nose trim lip + vibrant orange cowling wrap on aft cabin!
    # In r22.jpg, the orange band sweeps diagonally from upper aft cabin (y≈-0.48..0.04 at z=1.5)
    # down-forward to y≈0.18..0.38 near z=0.50.
    y_front_edge = 0.02 + (1.50 - z_m) * 0.30
    y_back_edge = -0.52 + (1.50 - z_m) * 0.18
    orange_mask = (y_m >= y_back_edge) & (y_m <= y_front_edge) & (z_m >= 0.42) & (z_m <= 1.62)
    # Smooth anti-aliased transition
    orange_rgb = np.array([0.92, 0.34, 0.03], dtype=np.float32)
    for c in range(3):
        img[:, :, c] = np.where(orange_mask, orange_rgb[c], img[:, :, c])

    # Thin black accent border along front edge of orange wrap
    seam_edge = np.abs(y_m - y_front_edge) < 0.009
    seam_edge &= (z_m >= 0.44) & (z_m <= 1.56)
    for c in range(3):
        img[:, :, c] = np.where(seam_edge, 0.05, img[:, :, c])

    # Aerospace skin micro-grain, staggered seams, rivets & inspection hatches
    stations = [0.06, 0.14, 0.22, 0.31, 0.40, 0.49, 0.57, 0.66, 0.75, 0.84, 0.92]
    stringers = [0.10, 0.20, 0.30, 0.40, 0.58, 0.68, 0.78, 0.88]
    hatches = [
        (0.45, 0.32, 0.035, 0.045),
        (0.62, 0.26, 0.045, 0.040),
        (0.45, 0.82, 0.035, 0.045),
        (0.62, 0.76, 0.045, 0.040),
    ]
    H._apply_aerospace_skin_detail(img, hmap, orm, stations, stringers, hatches, 0.22, 0.28, seed=22)

    # Make orange wrap glossy non-metallic enamel paint (lower metal, glossy clearcoat)
    orm[:, :, 2] = np.where(orange_mask, 0.08, orm[:, :, 2])
    orm[:, :, 1] = np.where(orange_mask, 0.20, orm[:, :, 1])

    # Exhaust soot subtle darkening under tailboom root (y≈-0.9..-1.6, z≈0.7..1.05)
    soot = np.exp(-((y_m + 1.05) / 0.45) ** 2) * np.exp(-((z_m - 0.85) / 0.25) ** 2) * 0.22
    img[:, :, :3] *= (1.0 - soot[:, :, None])
    orm[:, :, 1] = np.clip(orm[:, :, 1] + soot * 0.75, 0.08, 0.95)

    # Crisp white 'CC-AOP' on tailboom, 'R22' / 'Beta II' on orange wrap, and mast emblem
    draw_vector_text_both_sides(img, orm, "CC-AOP", y_center=-2.85, z_center=1.28, height_m=0.25,
                                color_rgb=(0.95, 0.95, 0.94), y_min=y_min, y_max=y_max, z_min=z_min, z_max=z_max,
                                stroke_frac=0.16, italic_shear=0.05)
    draw_vector_text_both_sides(img, orm, "R22", y_center=-0.22, z_center=1.30, height_m=0.115,
                                color_rgb=(0.96, 0.96, 0.95), y_min=y_min, y_max=y_max, z_min=z_min, z_max=z_max,
                                stroke_frac=0.18, italic_shear=0.22)
    draw_vector_text_both_sides(img, orm, "BETA II", y_center=-0.24, z_center=1.18, height_m=0.065,
                                color_rgb=(0.95, 0.95, 0.94), y_min=y_min, y_max=y_max, z_min=z_min, z_max=z_max,
                                stroke_frac=0.16, italic_shear=0.18)
    draw_vector_text_both_sides(img, orm, "R22", y_center=-0.04, z_center=1.96, height_m=0.085,
                                color_rgb=(0.88, 0.89, 0.90), y_min=y_min, y_max=y_max, z_min=z_min, z_max=z_max,
                                stroke_frac=0.14, italic_shear=0.08)

    # Mast upper cooling louver dark slots painted cleanly into height/ORM as well as 3D louvers
    louver_mask = (y_m >= -0.18) & (y_m <= 0.14) & (z_m >= 2.24) & (z_m <= 2.36)
    img[:, :, :3] = np.where(louver_mask[:, :, None] & ((np.abs((y_m * 35) % 1.0 - 0.5)) < 0.18)[:, :, None], 0.05, img[:, :, :3])

    img = np.clip(img, 0.0, 1.0)
    nrm = H.height_to_normal(hmap, strength=2.2)
    alb_p = H.save_png(os.path.join(tex_dir, "r22_airframe_alb.png"), img, 'sRGB')
    nrm_p = H.save_png(os.path.join(tex_dir, "r22_airframe_nrm.png"), nrm, 'Non-Color')
    orm_p = H.save_png(os.path.join(tex_dir, "r22_airframe_orm.png"), orm, 'Non-Color')
    return alb_p, nrm_p, orm_p


def generate_rotor_pbr(tex_dir: str, prefix: str, base_rgb, stripe1_rgb, stripe2_rgb, seed: int = 10):
    """Generates a PBR rotor blade texture with titanium leading edge & dual tip warning bands."""
    os.makedirs(tex_dir, exist_ok=True)
    h, w = 256, 1024
    img = np.ones((h, w, 4), dtype=np.float32)
    hmap = np.full((h, w), 0.5, dtype=np.float32)
    orm = np.ones((h, w, 4), dtype=np.float32)
    grain = H.fbm2d(h, w, base_freq=24, octaves=4, seed=seed)

    for c in range(3):
        img[:, :, c] = base_rgb[c] + (grain - 0.5) * 0.035

    # Leading edge titanium/stainless erosion strip along top edge (v = 0..0.14)
    le_h = int(h * 0.14)
    img[:le_h, :, :3] = np.clip(np.array([0.46, 0.48, 0.50]) + (grain[:le_h, :, None] - 0.5) * 0.04, 0.0, 1.0)
    hmap[le_h, :] = 0.25

    # Tip warning bands (u = 0.87..0.93 and 0.93..1.00)
    u0 = int(w * 0.87)
    u1 = int(w * 0.93)
    img[:, u0:u1, :3] = stripe1_rgb[:3]
    img[:, u1:, :3] = stripe2_rgb[:3]

    orm[:, :, 0] = 0.96
    orm[:, :, 1] = 0.32 + (grain - 0.5) * 0.06
    orm[:, :, 2] = 0.18
    orm[:le_h, :, 2] = 0.78
    orm[:, u0:, 2] = 0.06
    orm[:, u0:, 1] = 0.26

    img = np.clip(img, 0.0, 1.0)
    nrm = H.height_to_normal(hmap, strength=2.0)
    return (
        H.save_png(os.path.join(tex_dir, f"{prefix}_alb.png"), img, 'sRGB'),
        H.save_png(os.path.join(tex_dir, f"{prefix}_nrm.png"), nrm, 'Non-Color'),
        H.save_png(os.path.join(tex_dir, f"{prefix}_orm.png"), orm, 'Non-Color'),
    )


def assign_pbr_to_rotor_blades(mat_main, mat_tail) -> None:
    """Replaces all material slots on MainBlade_* and TailBlade_* with full PBR materials."""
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

    Y_MIN, Y_MAX = -4.90, 1.90
    Z_MIN, Z_MAX = 0.0, 2.55

    alb_p, nrm_p, orm_p = generate_r22_airframe_pbr(tex_dir, Y_MIN, Y_MAX, Z_MIN, Z_MAX)
    mat_air = H.make_pbr_mat(
        "R22_Airframe", albedo_path=alb_p, normal_path=nrm_p, orm_path=orm_p,
        cull_back=True, clearcoat=0.88, coat_rough=0.04, normal_strength=0.65,
    )

    # Hardware PBR maps (skids, dark structure, engine, exhaust, rotor metal, blades)
    sk_a, sk_n, sk_o = H.generate_hardware_pbr(tex_dir, "r22_skid", kind="painted", base_rgb=(0.14, 0.15, 0.155), size=512, seed=201)
    mat_skid = H.make_pbr_mat("R22_Skid", sk_a, sk_n, sk_o, cull_back=True, clearcoat=0.25)

    dk_a, dk_n, dk_o = H.generate_hardware_pbr(tex_dir, "r22_dark", kind="painted", base_rgb=(0.11, 0.12, 0.13), size=512, seed=202)
    mat_dark = H.make_pbr_mat("R22_Dark", dk_a, dk_n, dk_o, cull_back=True)

    st_a, st_n, st_o = H.generate_hardware_pbr(tex_dir, "r22_steel", kind="metal", base_rgb=(0.54, 0.56, 0.60), size=512, seed=203)
    mat_steel = H.make_pbr_mat("R22_Steel", st_a, st_n, st_o, cull_back=True)

    eng_a, eng_n, eng_o = H.generate_hardware_pbr(tex_dir, "r22_eng", kind="metal", base_rgb=(0.36, 0.38, 0.40), size=512, seed=204)
    mat_eng = H.make_pbr_mat("R22_Engine", eng_a, eng_n, eng_o, cull_back=True)

    exh_a, exh_n, exh_o = H.generate_hardware_pbr(tex_dir, "r22_exh", kind="metal", base_rgb=(0.44, 0.35, 0.29), size=512, seed=205)
    mat_exh = H.make_pbr_mat("R22_Exhaust", exh_a, exh_n, exh_o, cull_back=True)

    mr_a, mr_n, mr_o = generate_rotor_pbr(tex_dir, "r22_mrotor", base_rgb=(0.14, 0.15, 0.16), stripe1_rgb=(0.94, 0.94, 0.92), stripe2_rgb=(0.92, 0.36, 0.04), seed=206)
    mat_mrotor = H.make_pbr_mat("R22_MainRotor", mr_a, mr_n, mr_o, cull_back=True, clearcoat=0.35)

    tr_a, tr_n, tr_o = generate_rotor_pbr(tex_dir, "r22_trotor", base_rgb=(0.15, 0.16, 0.17), stripe1_rgb=(0.94, 0.94, 0.92), stripe2_rgb=(0.86, 0.18, 0.08), seed=207)
    mat_trotor = H.make_pbr_mat("R22_TailRotor", tr_a, tr_n, tr_o, cull_back=True, clearcoat=0.35)

    # Glazing & tiny chrome/lamp lens accents
    mat_glass = H.make_mat("R22_Glass", color=(0.16, 0.23, 0.28), roughness=0.03, metallic=0.22, alpha=0.30, cull_back=True)
    mat_chrome = H.make_mat("R22_Chrome", color=(0.82, 0.84, 0.87), roughness=0.14, metallic=0.95, cull_back=True)

    fus = H.make_empty("Fuselage")
    airframe_parts = []

    # 1. Compact 2-seat teardrop cabin + orange aft wrap fairing (leaves cockpit y=0..1.85 unobstructed)
    cab_stations = [
        (-0.48, 0.24, 1.56, 0.62),
        (-0.34, 0.44, 1.66, 0.50),
        (-0.12, 0.54, 1.72, 0.46),
        (0.25,  0.58, 1.73, 0.45),
        (0.65,  0.58, 1.72, 0.45),
        (1.02,  0.52, 1.62, 0.48),
        (1.36,  0.44, 1.44, 0.54),
        (1.64,  0.30, 1.22, 0.66),
        (1.80,  0.14, 1.04, 0.80),
        (1.86,  0.02, 0.94, 0.89),
    ]

    def r22_glass(y, th, pt):
        s = math.sin(th)
        c = math.cos(th)
        if 0.88 < y < 1.80 and s > -0.30 and abs(th - math.pi / 2) > 0.035:
            return True
        if abs(c) > 0.40 and -0.06 < s < 0.78 and 0.14 < y < 0.80:
            return True
        return False

    cab_body, _ = H.loft_fuselage(
        "R22_Cabin", cab_stations, n_len=72, n_rad=48,
        nx=2.4, nt=2.1, nb=2.9, cf=0.44,
        mat_body=mat_air, mat_glass=mat_glass, glass_fn=r22_glass, parent=fus, split_angle=35.0,
    )
    airframe_parts.append(cab_body)
    H.add_cabin_interior(y_seat=0.52, z_floor=0.48, half_w=0.46, tandem=False, parent=fus)

    # Windscreen center mullion, curved door frames, door handles, chin air vent & nose lamp
    H.add_box_polyline("WindscreenCenterPost", [(0.0, 1.82, 0.94), (0.0, 1.56, 1.32), (0.0, 0.90, 1.66)], 0.012, mat=mat_dark, parent=fus)
    for sd in (-1.0, 1.0):
        H.add_box_polyline(f"DoorPillarF_{sd}", [(sd * 0.50, 0.84, 0.62), (sd * 0.54, 0.84, 1.28), (sd * 0.34, 0.84, 1.64)], 0.013, mat=mat_dark, parent=fus)
        H.add_box_polyline(f"DoorPillarR_{sd}", [(sd * 0.50, 0.10, 0.62), (sd * 0.52, 0.10, 1.30), (sd * 0.32, 0.10, 1.66)], 0.013, mat=mat_dark, parent=fus)
        H.add_box_polyline(f"DoorSill_{sd}", [(sd * 0.52, 0.10, 0.62), (sd * 0.50, 0.84, 0.62)], 0.011, mat=mat_dark, parent=fus)
        H.add_box(f"R22_Handle_{sd}", 0.022, 0.10, 0.024, loc=(sd * 0.57, 0.22, 0.88), mat=mat_chrome, parent=fus)
        # Chin rectangular air scoop/vent on lower forward cabin flanks (seen in CC-AOP)
        H.add_box(f"R22_ChinVent_{sd}", 0.03, 0.09, 0.045, loc=(sd * 0.45, 0.94, 0.78), mat=mat_dark, parent=fus)
    H.add_cylinder("R22_NoseLampBezel", 0.056, 0.062, 0.04, 18, loc=(0.0, 1.84, 0.88), rot=(math.pi / 2, 0, 0), mat=mat_chrome, parent=fus)

    # 2. Tall slim R22 mast fairing with upper cooling louvers & pitot mast
    cowl_st = [
        (-0.56, [(0.0, 1.60), (0.14, 1.58), (0.21, 1.34), (0.14, 1.12), (0.0, 1.10)]),
        (-0.28, [(0.0, 1.88), (0.18, 1.86), (0.25, 1.56), (0.18, 1.30), (0.0, 1.28)]),
        (-0.04, [(0.0, 2.38), (0.13, 2.36), (0.18, 1.98), (0.22, 1.64), (0.0, 1.62)]),
        (0.14,  [(0.0, 2.38), (0.12, 2.36), (0.17, 1.98), (0.20, 1.68), (0.0, 1.66)]),
        (0.32,  [(0.0, 1.88), (0.10, 1.86), (0.14, 1.74), (0.10, 1.66), (0.0, 1.64)]),
    ]
    mast_obj = H.loft_faceted("R22_MastFairing", cowl_st, mat=mat_air, parent=fus, bevel_width=0.010, split_angle=24.0)
    airframe_parts.append(mast_obj)
    H.add_cylinder("R22_Pitot", 0.007, 0.010, 0.26, 8, loc=(0.0, 0.36, 2.02), rot=(math.pi / 2, 0, 0), mat=mat_chrome, parent=fus)
    for sd in (-1.0, 1.0):
        H.add_louver_panel(f"R22_MastLouvre_{sd}", 0.12, 0.22, 0.016, 5, loc=(sd * 0.14, 0.02, 2.26), rot=(0, sd * math.pi / 2, 0), mat_frame=mat_dark, mat_dark=mat_dark, parent=fus)

    # 3. Exposed Lycoming O-360 piston engine + prominent side cooling fan scroll + welded steel-tube truss!
    H.add_box("R22_Crankcase", 0.26, 0.52, 0.22, loc=(0.0, -0.66, 0.88), mat=mat_eng, parent=fus, bevel=0.015)
    H.add_cylinder("R22_BeltSheave", 0.15, 0.15, 0.07, 18, loc=(0.0, -0.94, 0.90), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=fus)
    H.add_cylinder("R22_UpperSheave", 0.13, 0.13, 0.07, 18, loc=(0.0, -0.68, 1.28), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=fus)
    # Prominent squirrel-cage cooling fan volute/scroll (matches CC-AOP reference!)
    H.add_cylinder("R22_FanScroll", 0.24, 0.24, 0.18, 24, loc=(0.14, -0.78, 1.04), rot=(0.15, math.pi / 2 - 0.35, 0), mat=mat_eng, parent=fus)
    H.add_cylinder("R22_FanIntakeRing", 0.17, 0.21, 0.09, 20, loc=(0.24, -0.84, 1.05), rot=(0.15, math.pi / 2 - 0.35, 0), mat=mat_dark, parent=fus)
    for sd in (-1.0, 1.0):
        for k in range(2):
            yc = -0.52 - k * 0.20 + sd * 0.03
            H.add_cylinder(f"Cyl_{sd}_{k}", 0.070, 0.070, 0.19, 14, loc=(sd * 0.21, yc, 0.88), rot=(0, math.pi / 2, 0), mat=mat_eng, parent=fus)
            H.add_box(f"ValveCov_{sd}_{k}", 0.038, 0.11, 0.10, loc=(sd * 0.32, yc, 0.88), mat=mat_dark, parent=fus, bevel=0.008)
            H.add_tube(f"Exh_{sd}_{k}", [(sd * 0.30, yc, 0.82), (sd * 0.24, yc - 0.14, 0.62), (sd * 0.08, -0.96, 0.56)], 0.017, 8, mat=mat_exh, parent=fus)
    H.add_cylinder("R22_Muffler", 0.068, 0.068, 0.36, 16, loc=(0.0, -1.00, 0.56), rot=(0, math.pi / 2, 0), mat=mat_exh, parent=fus)
    H.add_cylinder("R22_Tailpipe", 0.032, 0.034, 0.20, 12, loc=(0.04, -1.16, 0.52), rot=(math.pi / 2 + 0.18, 0, 0), mat=mat_exh, parent=fus)

    # Welded steel-tube truss frame supporting tailboom and lower engine bay
    for sd in (-1.0, 1.0):
        H.add_tube(f"FrameTop_{sd}", [(sd * 0.36, -0.32, 1.44), (sd * 0.18, -1.06, 1.38)], 0.016, 8, mat=mat_skid, parent=fus)
        H.add_tube(f"FrameBot_{sd}", [(sd * 0.36, -0.34, 0.64), (sd * 0.18, -1.06, 1.12)], 0.016, 8, mat=mat_skid, parent=fus)
        H.add_tube(f"FrameDiag_{sd}", [(sd * 0.36, -0.34, 0.64), (sd * 0.18, -1.06, 1.38)], 0.014, 8, mat=mat_skid, parent=fus)
        H.add_tube(f"FrameLow_{sd}", [(sd * 0.36, -0.34, 0.64), (sd * 0.22, -0.82, 0.62), (sd * 0.18, -1.06, 1.12)], 0.013, 8, mat=mat_skid, parent=fus)

    # 4. Slender tapered tailboom (joins truss cleanly at y = -1.02)
    tail_stations = [
        (-4.78, 0.068, 1.44, 1.30),
        (-2.85, 0.135, 1.46, 1.18),
        (-1.02, 0.215, 1.48, 1.06),
    ]
    tail_obj, _ = H.loft_fuselage("R22_TailCone", tail_stations, n_len=36, n_rad=28, nx=2.0, nt=2.0, nb=2.0, cf=0.5, mat_body=mat_air, parent=fus)
    airframe_parts.append(tail_obj)

    # 5. Empennage + whip antennas + curved tailguard stinger
    up_fin = H.add_airfoil_fin("R22_UpperFin", (0.0, -4.24, 1.40), 0.34, (0.0, -4.64, 2.04), 0.20, thickness=0.10, axis='X', mat=mat_air, parent=fus)
    lo_fin = H.add_airfoil_fin("R22_LowerFin", (0.0, -4.28, 1.32), 0.30, (0.0, -4.58, 0.80), 0.18, thickness=0.10, axis='X', mat=mat_air, parent=fus)
    h_stab = H.add_airfoil_fin("R22_HStab", (0.06, -4.20, 1.30), 0.28, (0.64, -4.24, 1.30), 0.24, thickness=0.11, axis='Z', mat=mat_air, parent=fus)
    end_p = H.add_airfoil_fin("R22_Endplate", (0.64, -4.20, 1.18), 0.24, (0.64, -4.24, 1.44), 0.22, thickness=0.08, axis='X', mat=mat_air, parent=fus)
    airframe_parts.extend([up_fin, lo_fin, h_stab, end_p])

    H.add_tube("R22_TailGuard", [(0.0, -4.38, 0.82), (0.0, -4.58, 0.70), (0.0, -4.84, 0.78)], 0.014, 8, mat=mat_skid, parent=fus)
    # White angled whip antennas on upper tailboom (seen in CC-AOP)
    H.add_cylinder("R22_Ant1", 0.004, 0.006, 0.46, 6, loc=(0.0, -1.65, 1.68), rot=(-0.38, 0, 0), mat=mat_chrome, parent=fus)
    H.add_cylinder("R22_Ant2", 0.004, 0.006, 0.42, 6, loc=(0.0, -2.55, 1.66), rot=(-0.38, 0, 0), mat=mat_chrome, parent=fus)

    # Project all airframe parts into the unified 2048x1024 CC-AOP side-elevation livery atlas
    for part in airframe_parts:
        apply_side_atlas_uvs(part, Y_MIN, Y_MAX, Z_MIN, Z_MAX)

    # 6. Low tubular skids (dark grey/black)
    H.build_skids(
        half_track=0.92, y_front=1.52, y_rear=-1.12, skid_r=0.034,
        strut_top_z=0.50, y_strut_f=0.90, y_strut_r=-0.40, top_half_w=0.44,
        mat_skid=mat_skid, mat_step=mat_dark,
    )

    # 7. Detailed 2-Blade Main Rotor (HUB z = 2.70) & Port 2-Blade Tail Rotor (TRP = -0.20, -4.75, 1.37)
    H.build_main_rotor(
        hub_loc=(0.0, 0.0, 2.70), n_blades=2, radius=3.835, chord=0.183,
        hub_r=0.13, mast_h=0.54, mat_metal=mat_steel, mat_dark=mat_dark,
        mat_blade=mat_mrotor,
    )
    H.build_tail_rotor(
        hub_loc=(-0.20, -4.75, 1.37), n_blades=2, radius=0.535, chord=0.088,
        mat_metal=mat_steel, mat_dark=mat_dark,
        mat_blade=mat_trotor,
    )
    assign_pbr_to_rotor_blades(mat_mrotor, mat_trotor)

    # 8. Required Light Empties (NavLeft, NavRight, NavTail, StrobeTop, StrobeBot, LandingLight)
    H.make_empty("NavLeft", loc=(-0.56, 0.80, 1.24))
    H.make_empty("NavRight", loc=(0.56, 0.80, 1.24))
    H.make_empty("NavTail", loc=(0.0, -4.78, 1.38))
    H.make_empty("StrobeTop", loc=(0.0, -4.64, 2.08))
    H.make_empty("StrobeBot", loc=(0.0, -0.30, 0.44))
    H.make_empty("LandingLight", loc=(0.0, 1.86, 0.88))

    # Smart UV unwrap only hardware/non-airframe parts (keep airframe side-atlas UVs intact)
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
        os.path.join(repo_root, "native", "models", "r22.glb"),
        os.path.join(SCRIPT_DIR, "blend", "r22.blend"),
        os.path.join(SCRIPT_DIR, "textures", "r22"),
    )
