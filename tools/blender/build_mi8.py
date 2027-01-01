"""Builds a reference-matched Mil Mi-8MTV-5 (.glb & .blend) in Blender 4.2 LTS.

Visual hallmarks matched to MAKS-2009 Mi-8MTV-5 (bort 27) & Mi-8 transport references:
  - Solid projecting dolphin weather-radar nose cone with tall curved-corner main windshields
    rising to a solid opaque curved roof brow, side triangular quarter-windows, and bulged
    sliding side blisters — cut with exact smooth geometry (no jagged grid steps)
  - 100% opaque Soviet grey-green Mi8_InteriorHull (-0.032 m offset, inward-facing normals)
    bridged to Mi8_MainHull at every opening by Mi8_FrameJambs, plus double-walled thin glass
  - Clean transport fuselage: 6 circular 24-segment portholes/side with closed-manifold bezels,
    tucked conformal fuel pods with sculpted hull fairings & closed steel retention straps,
    compact port boarding stirrup, lowered main gear oleo mounts + stub axles, and zero
    protruding weapon outriggers/pylons
  - Twin TV3-117 turbine cowling with spaced PZU intakes & centered separator domes, hollow
    open-bored flared exhausts, contoured APU stub, flush oil-cooler fan, and swept vertical fin
    enclosing TRGearbox with 3-blade tail rotor fanned 120 deg apart
"""

import math
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import bpy
import bmesh
from mathutils import Vector, Euler, Matrix
import numpy as np

import heli_lib as H
import heli_weathered_tex as WT


# ---------------------------------------------------------------------------
# UV-ORIENTED TEXTURE HELPERS
# ---------------------------------------------------------------------------

_VEC_DIGITS = {
    "2": [
        [(0.12, 0.24), (0.24, 0.11), (0.48, 0.07), (0.72, 0.11), (0.86, 0.24), (0.85, 0.40), (0.68, 0.54), (0.14, 0.91), (0.88, 0.91)],
    ],
    "7": [
        [(0.10, 0.08), (0.88, 0.08), (0.64, 0.44), (0.44, 0.72), (0.34, 0.92)],
    ],
}


def draw_flank_text(
    img: np.ndarray,
    text: str,
    u_center: float,
    side: str,
    y_norm_center: float,
    scale: int,
    color,
    outline_color=None,
    aspect_x: float = 1.0,
) -> None:
    """Draws crisp, smooth, upright vector-SDF stencil text on port or starboard flank."""
    h, w = img.shape[:2]
    glyph_h = 7.0 * scale
    glyph_w = 5.2 * scale * aspect_x
    gap = 1.3 * scale * aspect_x
    chars = list(text.upper())
    n_ch = len(chars)
    total_w = n_ch * glyph_w + max(0, n_ch - 1) * gap
    pad_x = int(math.ceil(2.5 * scale * aspect_x)) + 8
    pad_y = int(math.ceil(2.5 * scale)) + 8
    buf_w = int(math.ceil(total_w)) + 2 * pad_x
    buf_h = int(math.ceil(glyph_h)) + 2 * pad_y

    px_start = int(u_center * w - buf_w * 0.5)
    py_start = int(y_norm_center * h - buf_h * 0.5)
    dx0 = max(0, px_start)
    dy0 = max(0, py_start)
    dx1 = min(w, px_start + buf_w)
    dy1 = min(h, py_start + buf_h)
    if dx1 <= dx0 or dy1 <= dy0:
        return

    yy, xx = np.mgrid[dy0:dy1, dx0:dx1]
    lx = (xx - px_start).astype(np.float32)
    ly = (yy - py_start).astype(np.float32)
    dist = np.full(lx.shape, 1e6, dtype=np.float32)

    draw_chars = list(reversed(chars)) if side == "port" else chars
    for idx, ch in enumerate(draw_chars):
        strokes = _VEC_DIGITS.get(ch)
        if strokes is None:
            continue
        ox = pad_x + idx * (glyph_w + gap)
        oy = pad_y
        for poly in strokes:
            pts = []
            for (gx, gy) in poly:
                ux = (1.0 - gx) if side == "port" else gx
                uy = (1.0 - gy) if side == "port" else gy
                pts.append((ox + ux * glyph_w, oy + uy * glyph_h))
            for k in range(len(pts) - 1):
                ax, ay = pts[k]
                bx, by = pts[k + 1]
                # Measure SDF in isotropic (aspect-corrected) pixel units so stroke thickness is uniform
                vx = (bx - ax) / max(aspect_x, 1e-4)
                vy = (by - ay)
                wx = (lx - ax) / max(aspect_x, 1e-4)
                wy = (ly - ay)
                seg_l2 = vx * vx + vy * vy + 1e-8
                t = np.clip((wx * vx + wy * vy) / seg_l2, 0.0, 1.0)
                dx_s = wx - t * vx
                dy_s = wy - t * vy
                dist = np.minimum(dist, np.sqrt(dx_s * dx_s + dy_s * dy_s))

    stroke_r = max(2.2, 0.62 * scale)
    outline_w = max(1.8, 0.36 * scale)
    if outline_color is not None:
        o_alpha = np.clip((stroke_r + outline_w + 0.7 - dist) / 1.4, 0.0, 1.0)[:, :, None]
        img[dy0:dy1, dx0:dx1, :3] = (
            img[dy0:dy1, dx0:dx1, :3] * (1.0 - o_alpha)
            + np.array(outline_color[:3], dtype=np.float32) * o_alpha
        )
    f_alpha = np.clip((stroke_r + 0.7 - dist) / 1.4, 0.0, 1.0)[:, :, None]
    img[dy0:dy1, dx0:dx1, :3] = (
        img[dy0:dy1, dx0:dx1, :3] * (1.0 - f_alpha)
        + np.array(color[:3], dtype=np.float32) * f_alpha
    )


def _star_mask(yy, xx, cx: float, cy: float, radius: float, flip_y: bool, aspect_x: float = 1.0) -> np.ndarray:
    """Exact 10-vertex 5-pointed star polygon mask using vectorized ray-casting."""
    inner_r = radius * 0.382
    pts = []
    for i in range(10):
        ang = -math.pi * 0.5 + i * math.pi / 5.0
        r = radius if (i % 2 == 0) else inner_r
        vx = cx + r * aspect_x * math.cos(ang)
        vy = cy + (-r if flip_y else r) * math.sin(ang)
        pts.append((vx, vy))
    inside = np.zeros(yy.shape, dtype=bool)
    n = len(pts)
    j = n - 1
    for i in range(n):
        xi, yi = pts[i]
        xj, yj = pts[j]
        cond = ((yi > yy) != (yj > yy)) & (xx < (xj - xi) * (yy - yi) / (yj - yi + 1e-9) + xi)
        inside ^= cond
        j = i
    return inside


def draw_flank_star(
    img: np.ndarray,
    u_center: float,
    y_norm_center: float,
    side: str,
    radius: int,
    aspect_x: float = 1.0,
) -> None:
    """Draws a razor-sharp 5-point aviation red star with white/red border on port or starboard flank."""
    h, w = img.shape[:2]
    cx = u_center * w
    cy = y_norm_center * h
    rx = int(radius * aspect_x) + 8
    ry = radius + 8
    x0, x1 = max(0, int(cx) - rx), min(w, int(cx) + rx + 1)
    y0, y1 = max(0, int(cy) - ry), min(h, int(cy) + ry + 1)
    if x1 <= x0 or y1 <= y0:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1]
    flip_y = (side == "port")
    m_outer = _star_mask(yy, xx, cx, cy, radius + 4.0, flip_y, aspect_x=aspect_x)
    m_white = _star_mask(yy, xx, cx, cy, radius + 2.2, flip_y, aspect_x=aspect_x)
    m_inner = _star_mask(yy, xx, cx, cy, float(radius), flip_y, aspect_x=aspect_x)
    patch = img[y0:y1, x0:x1, :3]
    patch[m_outer] = (0.78, 0.14, 0.12)
    patch[m_white] = (0.95, 0.95, 0.92)
    patch[m_inner] = (0.82, 0.13, 0.11)


def generate_mi8_textures(tex_dir: str) -> dict:
    """Generates reference-matched 2048x1024 exterior + 1024x1024 interior Mi-8MTV-5 PBR maps."""
    os.makedirs(tex_dir, exist_ok=True)
    w, h = 2048, 1024
    img = np.ones((h, w, 4), dtype=np.float32)
    hmap = np.full((h, w), 0.5, dtype=np.float32)
    orm = np.ones((h, w, 4), dtype=np.float32)

    olive_rgb = np.array([0.36, 0.39, 0.28], dtype=np.float32)
    khaki_rgb = np.array([0.58, 0.54, 0.40], dtype=np.float32)
    belly_rgb = np.array([0.52, 0.58, 0.61], dtype=np.float32)

    for c in range(3):
        img[:, :, c] = olive_rgb[c]

    yy, xx = np.mgrid[0:h, 0:w]
    u = xx / float(w)
    y_norm = yy / float(h)

    camo_n = H.fbm2d(h, w, base_freq=4, octaves=4, seed=808)
    camo_warp = H.fbm2d(h, w, base_freq=7, octaves=3, seed=811)
    camo_val = camo_n * 0.72 + camo_warp * 0.28
    camo_mask = np.clip((camo_val - 0.47) * 16.0, 0.0, 1.0)
    for c in range(3):
        img[:, :, c] = img[:, :, c] * (1.0 - camo_mask) + khaki_rgb[c] * camo_mask

    belly_dist = np.abs(y_norm - 0.25)
    belly_mask = np.clip(1.0 - (belly_dist - 0.08) / 0.09, 0.0, 1.0)
    belly_mask = belly_mask * belly_mask * (3.0 - 2.0 * belly_mask)
    for c in range(3):
        img[:, :, c] = img[:, :, c] * (1.0 - belly_mask) + belly_rgb[c] * belly_mask

    stations = [0.05, 0.11, 0.18, 0.25, 0.33, 0.42, 0.51, 0.60, 0.69, 0.77, 0.84, 0.91]
    stringers = [0.08, 0.16, 0.25, 0.34, 0.44, 0.54, 0.64, 0.74, 0.84, 0.93]
    hatches = [
        (0.14, 0.62, 0.045, 0.05),
        (0.28, 0.84, 0.050, 0.05),
        (0.46, 0.58, 0.055, 0.06),
        (0.62, 0.82, 0.048, 0.05),
        (0.75, 0.58, 0.042, 0.05),
        (0.55, 0.14, 0.050, 0.05),
    ]
    WT.apply_panel_seams_and_rivets(
        img[:, :, :3], hmap, orm[:, :, :3],
        stations, stringers, hatches,
        rough_base=0.58, metal_base=0.12,
        chip_strength=0.38, chip_color=(0.61, 0.64, 0.65),
        seam_darken=0.22, rivet_step_px=16, seed=808,
    )

    # Subtle bare-aluminum chipping on nose radome seam, cockpit step & cargo sill
    chip_zone = (
        np.clip(1.0 - np.abs(u - 0.86) / 0.12, 0.0, 1.0) * 0.55
        + np.clip(1.0 - np.abs(u - 0.36) / 0.08, 0.0, 1.0) * np.clip(1.0 - np.abs(y_norm - 0.48) / 0.08, 0.0, 1.0) * 0.70
    )
    WT.apply_edge_chipping(
        img[:, :, :3], hmap, orm[:, :, :3],
        mask=np.clip(chip_zone, 0.0, 1.0),
        chip_color=(0.61, 0.64, 0.65), intensity=0.45, threshold=0.73, seed=812,
    )

    clam_x = int(0.11 * w)
    img[:, clam_x:clam_x + 3, :3] *= 0.55
    hmap[:, clam_x:clam_x + 3] = 0.16

    # Directional turbulent exhaust soot trailing aft (u < 0.44 on Mi-8 hull UV) from twin TV3-117 outlets
    WT.apply_exhaust_soot(
        img[:, :, :3], orm[:, :, :3],
        plumes=[
            (0.44, 0.62, 0.05, 0.16, 0.068, 0.46),
            (0.44, 0.88, 0.05, 0.16, 0.068, 0.46),
        ],
        seed=815,
    )

    WT.apply_belly_grime(
        img[:, :, :3], orm[:, :, :3],
        grime_mask=belly_mask,
        dust_color=(0.45, 0.43, 0.37), intensity=0.26, seed=819,
    )

    # Red '27' bort on rear cabin flanks & SINGLE red star aft/below '27' (no duplicate on tailboom!)
    draw_flank_text(img, "27", 0.21, "port", 0.60, scale=8, color=(0.82, 0.16, 0.12), outline_color=(0.94, 0.92, 0.86), aspect_x=1.45)
    draw_flank_text(img, "27", 0.21, "starboard", 0.90, scale=8, color=(0.82, 0.16, 0.12), outline_color=(0.94, 0.92, 0.86), aspect_x=1.45)
    draw_flank_star(img, 0.13, 0.55, "port", radius=24, aspect_x=1.4)
    draw_flank_star(img, 0.13, 0.95, "starboard", radius=24, aspect_x=1.4)

    img = np.clip(img, 0.0, 1.0)
    nrm = WT.height_to_normal(hmap, strength=2.4, rgba=True)
    hull_paths = (
        H.save_png(os.path.join(tex_dir, "mi8_hull_alb.png"), img, 'sRGB'),
        H.save_png(os.path.join(tex_dir, "mi8_hull_nrm.png"), nrm, 'Non-Color'),
        H.save_png(os.path.join(tex_dir, "mi8_hull_orm.png"), orm, 'Non-Color'),
    )

    # Secondary olive-khaki panel PBR for pods, nacelles, fins
    th, tw = 1024, 1024
    t_img = np.ones((th, tw, 4), dtype=np.float32)
    t_hmap = np.full((th, tw), 0.5, dtype=np.float32)
    t_orm = np.ones((th, tw, 4), dtype=np.float32)
    for c in range(3):
        t_img[:, :, c] = olive_rgb[c]
    t_camo = H.fbm2d(th, tw, base_freq=4, octaves=4, seed=822)
    t_mask = np.clip((t_camo - 0.50) * 14.0, 0.0, 1.0)
    for c in range(3):
        t_img[:, :, c] = t_img[:, :, c] * (1.0 - t_mask) + khaki_rgb[c] * t_mask
    WT.apply_panel_seams_and_rivets(
        t_img[:, :, :3], t_hmap, t_orm[:, :, :3],
        [0.12, 0.28, 0.46, 0.65, 0.84], [0.15, 0.35, 0.58, 0.80],
        [(0.32, 0.22, 0.09, 0.09), (0.68, 0.62, 0.08, 0.08)],
        rough_base=0.58, metal_base=0.14, chip_strength=0.38, seed=825,
    )
    WT.apply_edge_chipping(
        t_img[:, :, :3], t_hmap, t_orm[:, :, :3],
        chip_color=(0.59, 0.62, 0.63), intensity=0.32, threshold=0.77, seed=826,
    )
    t_img = np.clip(t_img, 0.0, 1.0)
    t_nrm = WT.height_to_normal(t_hmap, strength=2.2, rgba=True)
    trim_paths = (
        H.save_png(os.path.join(tex_dir, "mi8_trim_alb.png"), t_img, 'sRGB'),
        H.save_png(os.path.join(tex_dir, "mi8_trim_nrm.png"), t_nrm, 'Non-Color'),
        H.save_png(os.path.join(tex_dir, "mi8_trim_orm.png"), t_orm, 'Non-Color'),
    )

    # Tailboom PBR (camo + blue-grey belly + belly grime, NO duplicate red star!)
    b_img = t_img.copy()
    b_hmap = t_hmap.copy()
    b_orm = t_orm.copy()
    byy, _ = np.mgrid[0:th, 0:tw]
    byn = byy / float(th)
    bm = np.clip(1.0 - (np.abs(byn - 0.25) - 0.07) / 0.08, 0.0, 1.0)
    bm = bm * bm * (3.0 - 2.0 * bm)
    for c in range(3):
        b_img[:, :, c] = b_img[:, :, c] * (1.0 - bm) + belly_rgb[c] * bm
    WT.apply_belly_grime(b_img[:, :, :3], b_orm[:, :, :3], bm, dust_color=(0.45, 0.43, 0.37), intensity=0.22, seed=828)
    b_img = np.clip(b_img, 0.0, 1.0)
    boom_paths = (
        H.save_png(os.path.join(tex_dir, "mi8_boom_alb.png"), b_img, 'sRGB'),
        H.save_png(os.path.join(tex_dir, "mi8_boom_nrm.png"), WT.height_to_normal(b_hmap, strength=2.2, rgba=True), 'Non-Color'),
        H.save_png(os.path.join(tex_dir, "mi8_boom_orm.png"), b_orm, 'Non-Color'),
    )

    # Authentic 1024x1024 Soviet grey-green interior lining PBR (weathered acoustic quilting + metal ribs)
    ih, iw = 1024, 1024
    i_img = np.ones((ih, iw, 4), dtype=np.float32)
    i_hmap = np.full((ih, iw), 0.5, dtype=np.float32)
    i_orm = np.ones((ih, iw, 4), dtype=np.float32)
    int_base = np.array([0.31, 0.41, 0.39], dtype=np.float32)   # #4f6963 Soviet cockpit grey-green
    int_rib = np.array([0.25, 0.34, 0.33], dtype=np.float32)
    for c in range(3):
        i_img[:, :, c] = int_base[c]

    iyy, ixx = np.mgrid[0:ih, 0:iw]
    iu = ixx / float(iw)
    iv = iyy / float(ih)
    grain = WT.fbm2d(ih, iw, base_freq=22, octaves=4, seed=840)
    grime = np.clip((WT.fbm2d(ih, iw, base_freq=10, octaves=3, seed=841) - 0.48) * 1.5, 0.0, 1.0) * 0.16
    i_img[:, :, :3] += (grain[:, :, None] - 0.5) * 0.045

    # Subtle stitched diamond acoustic padding (clean continuous stitch lines, zero dark square dots)
    q_diag1 = np.abs(np.sin((iu * 28.0 + iv * 28.0) * math.pi))
    q_diag2 = np.abs(np.sin((iu * 28.0 - iv * 28.0) * math.pi))
    quilt_seam = np.minimum(q_diag1, q_diag2)
    seam_dip = np.clip(1.0 - quilt_seam / 0.12, 0.0, 1.0)
    i_img[:, :, :3] *= (1.0 - 0.14 * seam_dip[:, :, None]) * (1.0 - grime[:, :, None])
    i_hmap = 0.52 + 0.10 * (quilt_seam ** 0.5) - 0.16 * seam_dip + (grain - 0.5) * 0.04

    for ru in [0.12, 0.25, 0.38, 0.51, 0.64, 0.77, 0.90]:
        band = np.abs(iu - ru) < 0.008
        for c in range(3):
            i_img[:, :, c] = np.where(band, int_rib[c], i_img[:, :, c])
        i_hmap = np.where(band, 0.62, i_hmap)
        i_orm[:, :, 2] = np.where(band, 0.22, 0.06)

    i_orm[:, :, 0] = np.clip(0.92 - seam_dip * 0.22 - grime * 0.20, 0.40, 1.0)
    i_orm[:, :, 1] = np.clip(0.82 + (grain - 0.5) * 0.08 + grime * 0.25, 0.52, 0.96)
    i_img = np.clip(i_img, 0.0, 1.0)
    int_paths = (
        H.save_png(os.path.join(tex_dir, "mi8_interior_alb.png"), i_img, 'sRGB'),
        H.save_png(os.path.join(tex_dir, "mi8_interior_nrm.png"), WT.height_to_normal(i_hmap, strength=2.0, rgba=True), 'Non-Color'),
        H.save_png(os.path.join(tex_dir, "mi8_interior_orm.png"), i_orm, 'Non-Color'),
    )

    d_alb, d_h, d_orm = WT.make_painted_metal(512, 512, base_rgb=(0.14, 0.15, 0.15), rough=0.58, metal=0.20, chip_intensity=0.28, grime_intensity=0.20, seed=830)
    dark_paths = (
        H.save_png(os.path.join(tex_dir, "mi8_dark_alb.png"), d_alb, 'sRGB'),
        H.save_png(os.path.join(tex_dir, "mi8_dark_nrm.png"), WT.height_to_normal(d_h, strength=2.1, rgba=True), 'Non-Color'),
        H.save_png(os.path.join(tex_dir, "mi8_dark_orm.png"), d_orm, 'Non-Color'),
    )
    steel_paths = H.generate_hardware_pbr(tex_dir, "mi8_steel", kind="metal", base_rgb=(0.45, 0.48, 0.50), size=512, seed=831)
    s_alb, s_h, s_orm = WT.make_painted_metal(512, 512, base_rgb=(0.18, 0.18, 0.17), dark_rgb=(0.08, 0.08, 0.08), rough=0.76, metal=0.14, chip_intensity=0.18, grime_intensity=0.45, seed=832)
    soot_paths = (
        H.save_png(os.path.join(tex_dir, "mi8_soot_alb.png"), s_alb, 'sRGB'),
        H.save_png(os.path.join(tex_dir, "mi8_soot_nrm.png"), WT.height_to_normal(s_h, strength=2.1, rgba=True), 'Non-Color'),
        H.save_png(os.path.join(tex_dir, "mi8_soot_orm.png"), s_orm, 'Non-Color'),
    )
    r_alb, r_h, r_orm = WT.make_rotor_pbr(
        size=512, base_rgb=(0.27, 0.29, 0.24), le_rgb=(0.45, 0.47, 0.50),
        tip_rgb=(0.90, 0.85, 0.20), stripe_rgb=(0.82, 0.14, 0.10), seed=833,
    )
    rotor_paths = (
        H.save_png(os.path.join(tex_dir, "mi8_rotor_alb.png"), r_alb, 'sRGB'),
        H.save_png(os.path.join(tex_dir, "mi8_rotor_nrm.png"), WT.height_to_normal(r_h, strength=2.0, rgba=True), 'Non-Color'),
        H.save_png(os.path.join(tex_dir, "mi8_rotor_orm.png"), r_orm, 'Non-Color'),
    )
    tr_alb, tr_h, tr_orm = WT.make_tire_pbr(
        size=256, base_rgb=(0.09, 0.09, 0.095), dust_rgb=(0.37, 0.35, 0.30),
        n_grooves=12, dust_intensity=0.26, seed=834,
    )
    tire_paths = (
        H.save_png(os.path.join(tex_dir, "mi8_tire_alb.png"), tr_alb, 'sRGB'),
        H.save_png(os.path.join(tex_dir, "mi8_tire_nrm.png"), WT.height_to_normal(tr_h, strength=2.2, rgba=True), 'Non-Color'),
        H.save_png(os.path.join(tex_dir, "mi8_tire_orm.png"), tr_orm, 'Non-Color'),
    )

    return {
        "hull": hull_paths,
        "trim": trim_paths,
        "boom": boom_paths,
        "interior": int_paths,
        "dark": dark_paths,
        "steel": steel_paths,
        "soot": soot_paths,
        "rotor": rotor_paths,
        "tire": tire_paths,
    }


# ---------------------------------------------------------------------------
# MI-8 SECTION & ANALYTIC UV HELPERS (matches mi8.gd K8 / O8 envelope)
# ---------------------------------------------------------------------------

# (y_blender, hw, z_top, z_bot) — preserves cabin/cockpit envelope up to y=6.88
# and shapes the projecting solid Mi-8MTV-5 dolphin weather-radar nose forward of y=6.88
K8_BL = [
    (-3.65, 0.50, 2.80, 2.00),
    (-3.50, 0.75, 2.82, 1.60),
    (-3.10, 1.05, 2.88, 0.95),
    (-2.40, 1.22, 2.93, 0.60),
    (-1.40, 1.26, 2.96, 0.50),
    (5.00,  1.26, 2.96, 0.50),
    (5.60,  1.25, 2.94, 0.50),
    (6.30,  1.21, 2.83, 0.52),
    (6.88,  1.08, 2.48, 0.58),
    (7.12,  0.90, 1.92, 0.68),
    (7.44,  0.64, 1.76, 0.88),
    (7.68,  0.28, 1.56, 1.14),
    (7.76,  0.04, 1.42, 1.28),
]
O8_NX, O8_NT, O8_NB, O8_CF = 3.4, 2.4, 4.0, 0.42
PORTS_Y = [-2.05, -0.85, 0.35, 1.55, 2.75, 3.95]
PORT_Z = 2.06
PORT_R = 0.185


def _sec8_pt(y: float, th: float) -> Vector:
    hw = max(H._cr_interp(K8_BL, y, 1), 0.004)
    zt = H._cr_interp(K8_BL, y, 2)
    zb = H._cr_interp(K8_BL, y, 3)
    zc = zb + O8_CF * (zt - zb)
    c = math.cos(th)
    s = math.sin(th)
    x = hw * math.copysign(abs(c) ** (2.0 / O8_NX), c)
    if s >= 0:
        z = zc + (zt - zc) * (s ** (2.0 / O8_NT))
    else:
        z = zc - (zc - zb) * ((-s) ** (2.0 / O8_NB))
    return Vector((x, y, z))


def _in_sec8(y: float, x: float, z: float) -> bool:
    hw = max(H._cr_interp(K8_BL, y, 1), 0.004)
    zt = H._cr_interp(K8_BL, y, 2)
    zb = H._cr_interp(K8_BL, y, 3)
    zc = zb + O8_CF * (zt - zb)
    if z >= zc:
        ny, exp = (z - zc) / max(zt - zc, 1e-4), O8_NT
    else:
        ny, exp = (zc - z) / max(zc - zb, 1e-4), O8_NB
    return (abs(x) / hw) ** O8_NX + (max(ny, 0.0)) ** exp < 1.0


def _front_y(x: float, z: float) -> float:
    a, b = 4.90, K8_BL[-1][0]
    for _ in range(30):
        m = 0.5 * (a + b)
        if _in_sec8(m, x, z):
            a = m
        else:
            b = m
    return a


def _side_x(y: float, z: float) -> float:
    hw = max(H._cr_interp(K8_BL, y, 1), 0.004)
    zt = H._cr_interp(K8_BL, y, 2)
    zb = H._cr_interp(K8_BL, y, 3)
    zc = zb + O8_CF * (zt - zb)
    if z >= zc:
        ny, exp = (z - zc) / max(zt - zc, 1e-4), O8_NT
    else:
        ny, exp = (zc - z) / max(zc - zb, 1e-4), O8_NB
    return hw * (max(0.0, 1.0 - min(max(ny, 0.0), 1.0) ** exp) ** (1.0 / O8_NX))


def _surf_normal_xz_front(x: float, z: float) -> Vector:
    """Approximate outward surface normal at front nose point (x, _front_y(x,z), z)."""
    eps = 0.02
    y0 = _front_y(x, z)
    yx = _front_y(x + eps, z) - _front_y(x - eps, z)
    yz = _front_y(x, z + eps) - _front_y(x, z - eps)
    tx = Vector((2.0 * eps, yx, 0.0))
    tz = Vector((0.0, yz, 2.0 * eps))
    n = tz.cross(tx)
    if n.y < 0:
        n = -n
    return n.normalized() if n.length > 1e-6 else Vector((0, 1, 0))


def _surf_normal_side(sd: float, y: float, z: float) -> Vector:
    """Approximate outward surface normal on port/starboard side."""
    eps = 0.02
    xy = _side_x(y + eps, z) - _side_x(y - eps, z)
    xz = _side_x(y, z + eps) - _side_x(y, z - eps)
    ty = Vector((sd * xy, 2.0 * eps, 0.0))
    tz = Vector((sd * xz, 0.0, 2.0 * eps))
    n = ty.cross(tz)
    if n.x * sd < 0:
        n = -n
    return n.normalized() if n.length > 1e-6 else Vector((sd, 0, 0))


def _analytic_hull_uv(co: Vector) -> tuple[float, float]:
    """Exact analytic (u, v) matching heli_lib.loft_fuselage cosine Y-spacing and theta=0/2pi seam."""
    y_min = K8_BL[0][0]
    y_max = K8_BL[-1][0]
    t_y = max(0.0, min(1.0, (co.y - y_min) / max(y_max - y_min, 1e-6)))
    u = math.acos(max(-1.0, min(1.0, 1.0 - 2.0 * t_y))) / math.pi

    hw = max(H._cr_interp(K8_BL, co.y, 1), 0.004)
    zt = H._cr_interp(K8_BL, co.y, 2)
    zb = H._cr_interp(K8_BL, co.y, 3)
    zc = zb + O8_CF * (zt - zb)
    cx_val = min(abs(co.x) / hw, 1.0) ** (O8_NX * 0.5)
    cx = math.copysign(cx_val, co.x)
    if co.z >= zc:
        sz = min(max((co.z - zc) / max(zt - zc, 1e-4), 0.0), 1.0) ** (O8_NT * 0.5)
    else:
        sz = -(min(max((zc - co.z) / max(zc - zb, 1e-4), 0.0), 1.0) ** (O8_NB * 0.5))
    th = math.atan2(sz, cx)
    if th < 0.0:
        th += 2.0 * math.pi
    v = th / (2.0 * math.pi)
    return (u, v)


def _apply_analytic_hull_uvs(bm: bmesh.types.BMesh) -> None:
    uv_layer = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        uvs = []
        pole_flags = []
        for lp in f.loops:
            co = lp.vert.co
            zt = H._cr_interp(K8_BL, co.y, 2)
            zb = H._cr_interp(K8_BL, co.y, 3)
            zc = zb + O8_CF * (zt - zb)
            is_pole = (abs(co.x) < 0.015 and abs(co.z - zc) < 0.015)
            pole_flags.append(is_pole)
            uvs.append(_analytic_hull_uv(co))
        non_pole_vs = [uv[1] for uv, pf in zip(uvs, pole_flags) if not pf]
        if non_pole_vs:
            if max(non_pole_vs) - min(non_pole_vs) > 0.5:
                non_pole_vs = [min(1.0, v + 1.0) if v < 0.5 else v for v in non_pole_vs]
            pole_v = sum(non_pole_vs) / float(len(non_pole_vs))
        else:
            pole_v = 0.25
        fixed = []
        for (u, v), pf in zip(uvs, pole_flags):
            if pf:
                fixed.append((max(0.0, min(1.0, u)), max(0.0, min(1.0, pole_v))))
            else:
                fixed.append((u, v))
        vs = [uv[1] for uv in fixed]
        if max(vs) - min(vs) > 0.5:
            fixed = [(u, min(1.0, v + 1.0) if v < 0.5 else v) for (u, v) in fixed]
        for lp, uv in zip(f.loops, fixed):
            lp[uv_layer].uv = (max(0.0, min(1.0, uv[0])), max(0.0, min(1.0, uv[1])))


def _rpoly(pts, r: float, n: int = 5):
    out = []
    m = len(pts)
    for i in range(m):
        a = Vector(pts[(i - 1) % m])
        p = Vector(pts[i])
        b = Vector(pts[(i + 1) % m])
        u = a - p
        v = b - p
        k = min(r, u.length * 0.45, v.length * 0.45)
        A = p + u.normalized() * k
        B = p + v.normalized() * k
        for j in range(n + 1):
            t = j / float(n)
            q = (1 - t) * (1 - t) * A + 2 * t * (1 - t) * p + t * t * B
            out.append((q.x, q.y))
    return out


def _sell(cx: float, cy: float, hx: float, hy: float, e: float = 4.5, n: int = 36, k: float = 1.0):
    out = []
    for i in range(n):
        a = i / float(n) * 2.0 * math.pi
        c, s = math.cos(a), math.sin(a)
        out.append((
            cx + k * hx * math.copysign(abs(c) ** (2.0 / e), c),
            cy + k * hy * math.copysign(abs(s) ** (2.0 / e), s),
        ))
    return out


def _dedup_poly(pts, min_dist: float = 1e-4):
    out = []
    for p in pts:
        if not out or (Vector(p) - Vector(out[-1])).length > min_dist:
            out.append(p)
    if len(out) > 2 and (Vector(out[0]) - Vector(out[-1])).length <= min_dist:
        out.pop()
    return out


# ---------------------------------------------------------------------------
# GEOMETRY & HARDWARE HELPERS (CLOSED MANIFOLD ONLY)
# ---------------------------------------------------------------------------

def _add_hollow_ring(
    name: str,
    r_in: float,
    r_out: float,
    length: float,
    segs: int = 24,
    loc=(0, 0, 0),
    rot=(0, 0, 0),
    mat=None,
    parent=None,
    split_angle: float = 36.0,
):
    """Builds a 100% closed-manifold annular cylinder/collar (zero cap=False open edges)."""
    bm = bmesh.new()
    hz = length * 0.5
    rings = []
    for z in (-hz, hz):
        r_i = []
        r_o = []
        for k in range(segs):
            a = k / float(segs) * 2.0 * math.pi
            c, s = math.cos(a), math.sin(a)
            r_i.append(bm.verts.new(Vector((r_in * c, r_in * s, z))))
            r_o.append(bm.verts.new(Vector((r_out * c, r_out * s, z))))
        rings.append((r_i, r_o))
    (i0, o0), (i1, o1) = rings
    for k in range(segs):
        kn = (k + 1) % segs
        bm.faces.new((o0[k], o0[kn], o1[kn], o1[k]))  # outer wall
        bm.faces.new((i0[kn], i0[k], i1[k], i1[kn]))  # inner wall
        bm.faces.new((i0[k], i0[kn], o0[kn], o0[k]))  # -z cap
        bm.faces.new((o1[k], o1[kn], i1[kn], i1[k]))  # +z cap
    return H.add_mesh_object(name, bm, mat=mat, parent=parent, smooth=True, split_angle=split_angle, loc=loc, rot=rot)


def _add_hollow_exhaust(
    name: str,
    points,
    r_out_pts,
    r_in_pts,
    segs: int = 20,
    mat_outer=None,
    mat_bore=None,
    parent=None,
):
    """Builds an open-ended curved hollow exhaust duct with outer skin and dark recessed inner bore."""
    pts = [Vector(p) for p in points]
    n_st = len(pts)
    bm = bmesh.new()
    prev_n = Vector((0, 0, 1))
    outer_rings = []
    inner_rings = []

    for i, p in enumerate(pts):
        if i == 0:
            tg = (pts[1] - pts[0]).normalized()
        elif i == n_st - 1:
            tg = (pts[-1] - pts[-2]).normalized()
        else:
            tg = (pts[i + 1] - pts[i - 1]).normalized()
        nn = prev_n - tg * prev_n.dot(tg)
        if nn.length < 1e-3:
            alt = Vector((1, 0, 0)) if abs(tg.x) < 0.8 else Vector((0, 1, 0))
            nn = (alt - tg * alt.dot(tg)).normalized()
        else:
            nn.normalize()
        prev_n = nn
        bn = tg.cross(nn).normalized()
        ro_ring, ri_ring = [], []
        for k in range(segs):
            a = k / float(segs) * 2.0 * math.pi
            d = nn * math.cos(a) + bn * math.sin(a)
            ro_ring.append(bm.verts.new(p + d * r_out_pts[i]))
            ri_ring.append(bm.verts.new(p + d * r_in_pts[i]))
        outer_rings.append(ro_ring)
        inner_rings.append(ri_ring)

    for i in range(n_st - 1):
        ro0, ro1 = outer_rings[i], outer_rings[i + 1]
        ri0, ri1 = inner_rings[i], inner_rings[i + 1]
        for k in range(segs):
            kn = (k + 1) % segs
            fo = bm.faces.new((ro0[k], ro0[kn], ro1[kn], ro1[k]))
            fo.material_index = 0
            fi = bm.faces.new((ri0[kn], ri0[k], ri1[k], ri1[kn]))
            fi.material_index = 1

    # Annular exit rim + deep internal bore plug at i=0
    ro_end, ri_end = outer_rings[-1], inner_rings[-1]
    for k in range(segs):
        kn = (k + 1) % segs
        f_lip = bm.faces.new((ro_end[k], ro_end[kn], ri_end[kn], ri_end[k]))
        f_lip.material_index = 0
    f_back = bm.faces.new(list(reversed(outer_rings[0])))
    f_back.material_index = 0
    f_plug = bm.faces.new(list(reversed(inner_rings[0])))
    f_plug.material_index = 1

    return H.add_mesh_object(name, bm, mat=[mat_outer, mat_bore], parent=parent, smooth=True, split_angle=38.0)


def _create_welded_hull_bmesh() -> bmesh.types.BMesh:
    """Creates welded, un-split Mi-8 superellipse fuselage bmesh BEFORE edge-splitting."""
    pts = K8_BL if K8_BL[0][0] <= K8_BL[-1][0] else list(reversed(K8_BL))
    y_min = pts[0][0]
    y_max = pts[-1][0]
    n_len, n_rad = 144, 84

    grid = []
    for i in range(n_len + 1):
        u = i / float(n_len)
        y = y_min + (y_max - y_min) * (0.5 - 0.5 * math.cos(math.pi * u))
        ring = [_sec8_pt(y, j / float(n_rad) * 2.0 * math.pi) for j in range(n_rad)]
        grid.append(ring)

    bm = bmesh.new()
    v_grid = [[bm.verts.new(p) for p in ring] for ring in grid]
    for i in range(n_len):
        for j in range(n_rad):
            jn = (j + 1) % n_rad
            try:
                bm.faces.new((v_grid[i][j], v_grid[i + 1][j], v_grid[i + 1][jn], v_grid[i][jn]))
            except ValueError:
                pass

    for idx in (0, n_len):
        ring_vs = v_grid[idx]
        cen = sum((v.co for v in ring_vs), Vector((0, 0, 0))) / len(ring_vs)
        vc = bm.verts.new(cen)
        for j in range(n_rad):
            jn = (j + 1) % n_rad
            try:
                if idx == 0:
                    bm.faces.new((vc, ring_vs[jn], ring_vs[j]))
                else:
                    bm.faces.new((vc, ring_vs[j], ring_vs[jn]))
            except ValueError:
                pass

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0004)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    _apply_analytic_hull_uvs(bm)
    return bm


def _add_cutter_prism_planar(bm: bmesh.types.BMesh, surf_pts: list[Vector], axis_nrm: Vector, margin: float = 0.14) -> None:
    """Adds a closed cutter prism with 100% flat planar end-caps extruded along axis_nrm."""
    n_vec = axis_nrm.normalized()
    ds = [p.dot(n_vec) for p in surf_pts]
    d_in = min(ds) - margin
    d_out = max(ds) + margin
    r_in, r_out = [], []
    for p, dp in zip(surf_pts, ds):
        r_in.append(bm.verts.new(p + n_vec * (d_in - dp)))
        r_out.append(bm.verts.new(p + n_vec * (d_out - dp)))
    n = len(surf_pts)
    for i in range(n):
        inext = (i + 1) % n
        bm.faces.new((r_in[i], r_in[inext], r_out[inext], r_out[i]))
    bm.faces.new(list(reversed(r_in)))
    bm.faces.new(r_out)


def _clamp_obj_outside_side(obj, margin: float = 0.014) -> None:
    """Clamps side-mounted exterior parts so no vertex ever penetrates Mi8_InteriorHull (-0.032 m)."""
    if obj is None or obj.type != 'MESH':
        return
    mw = obj.matrix_world
    mwi = mw.inverted()
    for v in obj.data.vertices:
        w = mw @ v.co
        if K8_BL[0][0] <= w.y <= K8_BL[-1][0]:
            xs = _side_x(w.y, w.z)
            min_x = max(0.0, xs - margin)
            if abs(w.x) < min_x:
                w.x = math.copysign(min_x, w.x if abs(w.x) > 1e-4 else 1.0)
                v.co = mwi @ w
    obj.data.update()


def _clamp_obj_above_roof(obj, margin: float = 0.014) -> None:
    """Clamps dorsal/cowl exterior parts so no vertex ever pokes below Mi8_InteriorHull ceiling."""
    if obj is None or obj.type != 'MESH':
        return
    mw = obj.matrix_world
    mwi = mw.inverted()
    for v in obj.data.vertices:
        w = mw @ v.co
        if K8_BL[0][0] <= w.y <= K8_BL[-1][0]:
            hw = max(H._cr_interp(K8_BL, w.y, 1), 0.004)
            zt = H._cr_interp(K8_BL, w.y, 2)
            zb = H._cr_interp(K8_BL, w.y, 3)
            zc = zb + O8_CF * (zt - zb)
            xr = min(abs(w.x) / hw, 1.0)
            z_roof = zc + (zt - zc) * (max(0.0, 1.0 - xr ** O8_NX) ** (1.0 / O8_NT))
            min_z = z_roof - margin
            if w.z < min_z and w.z > zc:
                w.z = min_z
                v.co = mwi @ w
    obj.data.update()


def _extract_ordered_boundary_loops(bm: bmesh.types.BMesh) -> list[list[bmesh.types.BMVert]]:
    """Extracts all closed boundary vertex loops from a manifold bmesh with cutouts."""
    visited = set()
    loops = []
    b_edges = [e for e in bm.edges if e.is_boundary]
    adj = {}
    for e in b_edges:
        v0, v1 = e.verts[0], e.verts[1]
        adj.setdefault(v0, []).append((e, v1))
        adj.setdefault(v1, []).append((e, v0))

    for e in b_edges:
        if e in visited:
            continue
        start_v = e.verts[0]
        cur_v = start_v
        loop = []
        while True:
            loop.append(cur_v)
            nxt = None
            for (edge, nbr) in adj.get(cur_v, []):
                if edge not in visited:
                    visited.add(edge)
                    nxt = nbr
                    break
            if nxt is None or nxt == start_v:
                break
            cur_v = nxt
        if len(loop) >= 3:
            loops.append(loop)
    return loops


def _build_double_walled_glass_pane(
    bm: bmesh.types.BMesh,
    rim_pts: list[Vector],
    surf_fn,
    nrm_fn,
    wall_offset: float = -0.016,
    half_thick: float = 0.0015,
    bulge_fn=None,
) -> None:
    """Builds a smooth, curved, double-walled thin glass pane matching the exact rim_pts boundary."""
    n = len(rim_pts)
    cen = sum(rim_pts, Vector((0, 0, 0))) / float(n)
    # Two concentric interior rings interpolated smoothly onto the curved hull surface
    rings_mid = []
    for k in (1.0, 0.62, 0.28):
        ring = []
        for idx, rp in enumerate(rim_pts):
            if k == 1.0:
                ring.append(rp.copy())
            else:
                q = cen + (rp - cen) * k
                sp = surf_fn(q)
                sn = nrm_fn(q)
                b_off = bulge_fn(k) if bulge_fn is not None else 0.0
                ring.append(sp + sn * (wall_offset + b_off))
        rings_mid.append(ring)

    c_surf = surf_fn(cen)
    c_nrm = nrm_fn(cen)
    c_mid = c_surf + c_nrm * (wall_offset + (bulge_fn(0.0) if bulge_fn is not None else 0.0))

    # Build outer (+half_thick) and inner (-half_thick) shells
    def _make_shell(sign_off: float):
        v_rings = []
        for r_idx, ring in enumerate(rings_mid):
            vr = []
            for p in ring:
                nrm = nrm_fn(p)
                vr.append(bm.verts.new(p + nrm * (sign_off * half_thick)))
            v_rings.append(vr)
        vc = bm.verts.new(c_mid + c_nrm * (sign_off * half_thick))
        # Check orientation of ring 0 relative to c_mid using c_nrm
        v_a = rings_mid[0][0] - c_mid
        v_b = rings_mid[0][1] - c_mid
        flip = (v_a.cross(v_b).dot(c_nrm) < 0)
        want_flip = flip if sign_off > 0 else (not flip)
        for ri in range(len(v_rings) - 1):
            r0, r1 = v_rings[ri], v_rings[ri + 1]
            for j in range(n):
                jn = (j + 1) % n
                quad = (r0[j], r0[jn], r1[jn], r1[j]) if not want_flip else (r0[jn], r0[j], r1[j], r1[jn])
                try:
                    bm.faces.new(quad)
                except ValueError:
                    pass
        r_last = v_rings[-1]
        for j in range(n):
            jn = (j + 1) % n
            tri = (r_last[j], r_last[jn], vc) if not want_flip else (r_last[jn], r_last[j], vc)
            try:
                bm.faces.new(tri)
            except ValueError:
                pass
        return v_rings[0]

    vo_rim = _make_shell(+1.0)
    vi_rim = _make_shell(-1.0)
    # Seal thin perimeter rim
    v_a = rings_mid[0][0] - c_mid
    v_b = rings_mid[0][1] - c_mid
    flip = (v_a.cross(v_b).dot(c_nrm) < 0)
    for j in range(n):
        jn = (j + 1) % n
        quad = (vo_rim[j], vi_rim[j], vi_rim[jn], vo_rim[jn]) if not flip else (vo_rim[jn], vi_rim[jn], vi_rim[j], vo_rim[j])
        try:
            bm.faces.new(quad)
        except ValueError:
            pass


def _finalize_bmesh_object(
    name: str,
    bm: bmesh.types.BMesh,
    mat,
    parent=None,
    smooth: bool = True,
    split_angle: float = 34.0,
    recalc_normals: bool = False,
):
    """Finalizes a bmesh into a Blender object with optional edge-split and explicit normal control."""
    if recalc_normals:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    H.ensure_box_uvs_bmesh(bm, scale=0.5)
    if smooth and split_angle > 0.0:
        H._apply_edge_split(bm, split_angle)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    if len(mesh.polygons) > 0:
        mesh.polygons.foreach_set("use_smooth", [bool(smooth)] * len(mesh.polygons))
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    if mat is not None:
        if isinstance(mat, (list, tuple)):
            for m in mat:
                obj.data.materials.append(m)
        else:
            obj.data.materials.append(mat)
    if parent is not None:
        obj.parent = parent
    return obj


def _join_objects(objs: list, new_name: str, parent=None):
    """Joins a list of MESH objects into a single named object, preserving multi-materials and UVs."""
    valid = [o for o in objs if o is not None and o.type == 'MESH' and len(o.data.polygons) > 0]
    if not valid:
        return None
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.context.view_layer.update()
    if len(valid) == 1:
        valid[0].name = new_name
        return valid[0]
    bpy.ops.object.select_all(action='DESELECT')
    for o in valid:
        o.select_set(True)
    bpy.context.view_layer.objects.active = valid[0]
    bpy.ops.object.join()
    joined = bpy.context.view_layer.objects.active
    joined.name = new_name
    joined.data.name = new_name
    if parent is not None and joined.parent != parent:
        mw = joined.matrix_world.copy()
        joined.parent = parent
        joined.matrix_world = mw
    bpy.ops.object.select_all(action='DESELECT')
    return joined


def _consolidate_mi8_meshes_and_materials(mat_dark) -> None:
    """Reduces GLB mesh count <= 180 and material count <= 22 without touching named hero/sightline nodes."""
    # 1. Deduplicate per-blade/per-wheel materials generated by heli_lib helpers
    mat_tip = H.make_mat("Mi8_BladeTip", color=(0.90, 0.85, 0.20), roughness=0.32, metallic=0.10)
    mat_stripe = H.make_mat("Mi8_BladeStripe", color=(0.82, 0.14, 0.10), roughness=0.32, metallic=0.10)
    for obj in bpy.data.objects:
        if obj.type != 'MESH' or not obj.data.materials:
            continue
        for idx, m in enumerate(list(obj.data.materials)):
            if m is None:
                continue
            if m.name.endswith("_Tip"):
                obj.data.materials[idx] = mat_tip
            elif m.name.endswith("_Stripe"):
                obj.data.materials[idx] = mat_stripe
            elif m.name.endswith("_HubDark"):
                obj.data.materials[idx] = mat_dark
    for m in list(bpy.data.materials):
        if m.users == 0:
            bpy.data.materials.remove(m)

    # 2. Join repetitive multi-part hardware assemblies while preserving Mi8_MainHull, Mi8_InteriorHull,
    #    Mi8_FrameJambs, Glass meshes, Mi8_TailBoom, MainRotorHub/MainBlade_*, TailRotorHub/TailBlade_*.
    fus = bpy.data.objects.get("Fuselage")
    gear = bpy.data.objects.get("LandingGear")

    # Porthole bezels (12 rings -> 1 mesh)
    port_frames = [o for o in bpy.data.objects if o.name.startswith("Mi8_PortFrame_") and o.type == 'MESH']
    _join_objects(port_frames, "Mi8_PortholeBezels", parent=fus)

    # Engine & rear louvers (42 tiny boxes -> 4 meshes)
    for prefix in ("Mi8_EngLouvers_-1.0", "Mi8_EngLouvers_1.0", "Mi8_RearLouvers_-1.0", "Mi8_RearLouvers_1.0"):
        emp = bpy.data.objects.get(prefix)
        if emp is not None:
            children = [c for c in emp.children if c.type == 'MESH']
            joined = _join_objects(children, prefix, parent=fus)
            if joined is not None and emp.type == 'EMPTY' and len(emp.children) == 0:
                bpy.data.objects.remove(emp, do_unlink=True)

    # Wheels (4 wheel empties x 5 meshes -> 4 wheel meshes)
    for wname in ("Mi8_NoseWheel_-0.17", "Mi8_NoseWheel_0.17", "Mi8_MainWheel_-1.0", "Mi8_MainWheel_1.0"):
        emp = bpy.data.objects.get(wname)
        if emp is not None:
            children = [c for c in emp.children if c.type == 'MESH']
            joined = _join_objects(children, wname, parent=gear)
            if joined is not None and emp.type == 'EMPTY' and len(emp.children) == 0:
                bpy.data.objects.remove(emp, do_unlink=True)

    # Oleo struts (5 parts x 3 struts -> 3 strut meshes)
    for oname in ("Mi8_NoseOleo", "Mi8_MainOleo_-1.0", "Mi8_MainOleo_1.0"):
        parts = [o for o in bpy.data.objects if o.name.startswith(oname + "_") and o.type == 'MESH']
        _join_objects(parts, oname, parent=gear)

    # Fuel pod straps & fairings (8 parts -> 2 meshes)
    for sd in (-1.0, 1.0):
        pod_hw = [o for o in bpy.data.objects if (o.name.startswith(f"Mi8_PodStrap_{sd}_") or o.name.startswith(f"Mi8_PodFairing_{sd}_")) and o.type == 'MESH']
        _join_objects(pod_hw, f"Mi8_PodHardware_{sd}", parent=fus)
        pzu = [o for o in bpy.data.objects if any(o.name == f"{p}_{sd}" for p in ("Mi8_IntakeCollar", "Mi8_IntakeThroat", "Mi8_PZUDome", "Mi8_PZURing"))]
        _join_objects(pzu, f"Mi8_PZUIntake_{sd}", parent=fus)

    # Cooler fan, door rails/stirrup, tail skid, tail antennas, landing lamps
    _join_objects([bpy.data.objects.get("Mi8_CoolerFanRing"), bpy.data.objects.get("Mi8_CoolerFanCore")], "Mi8_CoolerFan", parent=fus)
    _join_objects([bpy.data.objects.get("Mi8_DoorStirrup"), bpy.data.objects.get("Mi8_DoorStirrupMid")], "Mi8_DoorStirrup", parent=fus)
    _join_objects([bpy.data.objects.get("Mi8_DoorRail_2.56"), bpy.data.objects.get("Mi8_DoorRail_0.98")], "Mi8_DoorRails", parent=fus)
    _join_objects([bpy.data.objects.get("Mi8_TailSkid"), bpy.data.objects.get("Mi8_TailSkidShoe")], "Mi8_TailSkid", parent=fus)
    _join_objects([o for o in bpy.data.objects if o.name.startswith("Mi8_TailAnt") and o.type == 'MESH'], "Mi8_TailAntennas", parent=fus)
    _join_objects([o for o in bpy.data.objects if (o.name.startswith("Mi8_LdgLamp_") or o.name.startswith("Mi8_LdgLens_")) and o.type == 'MESH'], "Mi8_LandingLamps", parent=fus)

    # Rotor hub non-blade hardware under MainRotorHub (BladeYoke/Grip/Bolt/PitchHorn/PitchLink/Damper/SwashAct/etc.)
    for k in range(5):
        b_arm = bpy.data.objects.get(f"BladeArm_{k}")
        if b_arm is not None:
            hw = [c for c in b_arm.children if c.type == 'MESH' and not c.name.startswith("MainBlade_")]
            _join_objects(hw, f"Mi8_BladeHubHardware_{k}", parent=b_arm)
    mr_hub = bpy.data.objects.get("MainRotorHub")
    if mr_hub is not None:
        hub_parts = [c for c in mr_hub.children if c.type == 'MESH']
        _join_objects(hub_parts, "Mi8_MainHubCore", parent=mr_hub)
    mast_parts = [bpy.data.objects.get(n) for n in ("MainMast", "MastCollar", "SwashStat", "SwashRot", "SwashAct_0", "SwashAct_1", "SwashAct_2")]
    _join_objects(mast_parts, "Mi8_MainMastAssembly", parent=None)

    for m in list(bpy.data.materials):
        if m.users == 0:
            bpy.data.materials.remove(m)


# ---------------------------------------------------------------------------
# MAIN BUILD
# ---------------------------------------------------------------------------

def build(out_path: str, blend_path: str | None = None) -> None:
    H.reset_scene()
    repo_root = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
    tex_dir = os.path.join(repo_root, "tools", "blender", "textures", "mi8")
    tex = generate_mi8_textures(tex_dir)

    mat_hull = H.make_pbr_mat("Mi8_Hull", *tex["hull"], cull_back=True, normal_strength=0.65)
    mat_trim = H.make_pbr_mat("Mi8_Trim", *tex["trim"], cull_back=True, normal_strength=0.55)
    mat_boom = H.make_pbr_mat("Mi8_Boom", *tex["boom"], cull_back=True, normal_strength=0.55)
    mat_interior = H.make_pbr_mat("Mi8_Interior", *tex["interior"], cull_back=True, normal_strength=0.60)
    mat_dark = H.make_pbr_mat("Mi8_Dark", *tex["dark"], cull_back=True, normal_strength=0.5)
    mat_steel = H.make_pbr_mat("Mi8_Steel", *tex["steel"], cull_back=True, normal_strength=0.5)
    mat_soot = H.make_pbr_mat("Mi8_Soot", *tex["soot"], cull_back=True, normal_strength=0.6)
    mat_rotor = H.make_pbr_mat("Mi8_Rotor", *tex["rotor"], cull_back=True, normal_strength=0.5)
    mat_tire = H.make_pbr_mat("Mi8_Tire", *tex["tire"], cull_back=True, normal_strength=0.7)

    # Subtle tinted transparent glass (double-walled thin mesh -> visible outside & inside under CULL_BACK)
    mat_glass = H.make_mat("Mi8_Glass", color=(0.14, 0.22, 0.27), roughness=0.04, metallic=0.18, alpha=0.20, cull_back=True)
    mat_chrome = H.make_mat("Mi8_Chrome", color=(0.78, 0.80, 0.82), roughness=0.14, metallic=0.95, cull_back=True)
    mat_lens = H.make_mat("Mi8_Lens", color=(0.08, 0.14, 0.18), roughness=0.04, metallic=0.88, cull_back=True)

    fus = H.make_empty("Fuselage")

    # 1. WELDED HULL + EXACT NON-JAGGED WINDOW CUTS + OPAQUE INTERIOR LINING + JAMBS + GLASS
    # Real-world MAKS-2009 Mi-8MTV-5 glazing (tall main windshields up to solid curved roof brow,
    # projecting solid dolphin radome nose, side quarter-windows, bulged blisters, 6 circular portholes/side)
    front_main = _rpoly([(0.055, 1.86), (0.85, 1.88), (0.62, 2.70), (0.055, 2.76)], 0.09, n=8)
    side_tri = _rpoly([(6.32, 1.84), (6.84, 1.86), (6.82, 2.16), (6.32, 2.58)], 0.06, n=6)
    side_bli = _sell(5.78, 2.18, 0.44, 0.39, 4.5, n=32)

    bm_hull_raw = _create_welded_hull_bmesh()
    hull_tmp_obj = _finalize_bmesh_object(
        "Mi8_MainHull", bm_hull_raw, mat=[mat_hull, mat_dark], parent=fus,
        smooth=True, split_angle=0.0, recalc_normals=False,
    )

    # Build closed manifold cutters with 100% flat planar caps along each window's outward normal
    bm_cut = bmesh.new()
    for sd in (-1.0, 1.0):
        fm_pts = _dedup_poly([(sd * px, pz) for (px, pz) in front_main])
        if sd < 0:
            fm_pts = list(reversed(fm_pts))
        fm_surf = [Vector((x, _front_y(abs(x), z), z)) for (x, z) in fm_pts]
        _add_cutter_prism_planar(bm_cut, fm_surf, Vector((sd * 0.22, 0.82, 0.52)), margin=0.14)

        st_pts = _dedup_poly(side_tri)
        if sd < 0:
            st_pts = list(reversed(st_pts))
        st_surf = [Vector((sd * _side_x(py, pz), py, pz)) for (py, pz) in st_pts]
        _add_cutter_prism_planar(bm_cut, st_surf, Vector((sd * 0.92, 0.35, 0.18)), margin=0.14)

        sb_pts = _dedup_poly(side_bli)
        if sd < 0:
            sb_pts = list(reversed(sb_pts))
        sb_surf = [Vector((sd * _side_x(py, pz), py, pz)) for (py, pz) in sb_pts]
        _add_cutter_prism_planar(bm_cut, sb_surf, Vector((sd, 0.0, 0.0)), margin=0.14)

        for py in PORTS_Y:
            circle_yz = [
                (py + PORT_R * math.cos(k / 24.0 * 2.0 * math.pi),
                 PORT_Z + PORT_R * math.sin(k / 24.0 * 2.0 * math.pi))
                for k in range(24)
            ]
            if sd < 0:
                circle_yz = list(reversed(circle_yz))
            p_surf = [Vector((sd * _side_x(cy, cz), cy, cz)) for (cy, cz) in circle_yz]
            _add_cutter_prism_planar(bm_cut, p_surf, Vector((sd, 0.0, 0.0)), margin=0.14)
    bmesh.ops.recalc_face_normals(bm_cut, faces=bm_cut.faces)
    cut_obj = _finalize_bmesh_object(
        "__Mi8_WinCutters", bm_cut, mat=mat_dark, parent=None,
        smooth=False, split_angle=0.0, recalc_normals=False,
    )

    mod = hull_tmp_obj.modifiers.new(name="WinCut", type='BOOLEAN')
    mod.operation = 'DIFFERENCE'
    mod.solver = 'EXACT'
    mod.object = cut_obj
    bpy.context.view_layer.objects.active = hull_tmp_obj
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cut_obj, do_unlink=True)

    # Extract cleanly cut outer hull bmesh & delete cutter wall faces (material_index == 1)
    bm_hull = bmesh.new()
    bm_hull.from_mesh(hull_tmp_obj.data)
    tmp_hull_mesh = hull_tmp_obj.data
    bpy.data.objects.remove(hull_tmp_obj, do_unlink=True)
    if tmp_hull_mesh.users == 0:
        bpy.data.meshes.remove(tmp_hull_mesh)

    cutter_faces = [f for f in bm_hull.faces if f.material_index != 0]
    if cutter_faces:
        bmesh.ops.delete(bm_hull, geom=cutter_faces, context='FACES')
    loose_verts = [v for v in bm_hull.verts if not v.link_faces]
    if loose_verts:
        bmesh.ops.delete(bm_hull, geom=loose_verts, context='VERTS')
    bmesh.ops.remove_doubles(bm_hull, verts=bm_hull.verts, dist=0.0002)
    bm_hull.normal_update()
    # Ensure all outer hull faces point outward (away from true section center zc(c.y))
    for f in bm_hull.faces:
        c = f.calc_center_median()
        if c.y <= K8_BL[0][0] + 0.01:
            if f.normal.y > 0.0:
                f.normal_flip()
        elif c.y >= K8_BL[-1][0] - 0.01:
            if f.normal.y < 0.0:
                f.normal_flip()
        else:
            zt = H._cr_interp(K8_BL, c.y, 2)
            zb = H._cr_interp(K8_BL, c.y, 3)
            zc = zb + O8_CF * (zt - zb)
            axis = Vector((0.0, c.y, zc))
            if (c - axis).dot(f.normal) < 0.0:
                f.normal_flip()
    bm_hull.normal_update()
    _apply_analytic_hull_uvs(bm_hull)

    # Tag every vertex on welded bm_hull with orig_vid so InteriorHull & FrameJambs share exact 1:1 loops
    vid_layer_hull = bm_hull.verts.layers.int.new("orig_vid")
    bm_hull.verts.ensure_lookup_table()
    for idx, v in enumerate(bm_hull.verts):
        v[vid_layer_hull] = idx

    # Build Mi8_InteriorHull from welded bm_hull BEFORE _apply_edge_split(34)
    bm_int = bm_hull.copy()
    vid_layer_int = bm_int.verts.layers.int.get("orig_vid")
    bm_int.normal_update()

    Y_INT_MIN, Y_INT_MAX = -3.55, 7.45
    bmesh.ops.bisect_plane(
        bm_int,
        geom=bm_int.verts[:] + bm_int.edges[:] + bm_int.faces[:],
        plane_co=(0.0, Y_INT_MIN, 0.0),
        plane_no=(0.0, -1.0, 0.0),
        clear_outer=True,
        clear_inner=False,
    )
    bmesh.ops.bisect_plane(
        bm_int,
        geom=bm_int.verts[:] + bm_int.edges[:] + bm_int.faces[:],
        plane_co=(0.0, Y_INT_MAX, 0.0),
        plane_no=(0.0, 1.0, 0.0),
        clear_outer=True,
        clear_inner=False,
    )
    bm_int.normal_update()

    WALL_THICK = 0.032
    inner_pos_by_vid = {}
    for v in bm_int.verts:
        orig_id = v[vid_layer_int] if vid_layer_int is not None else -1
        is_rear_cap = abs(v.co.y - Y_INT_MIN) < 1e-3
        is_front_cap = abs(v.co.y - Y_INT_MAX) < 1e-3
        if is_rear_cap or is_front_cap:
            n_xz = Vector((v.normal.x, 0.0, v.normal.z))
            if n_xz.length > 1e-4:
                n_xz.normalize()
            else:
                zt = H._cr_interp(K8_BL, v.co.y, 2)
                zb = H._cr_interp(K8_BL, v.co.y, 3)
                zc = zb + O8_CF * (zt - zb)
                n_xz = Vector((v.co.x, 0.0, v.co.z - zc)).normalized()
            v.co -= n_xz * WALL_THICK
            v.co.y = Y_INT_MIN if is_rear_cap else Y_INT_MAX
        else:
            n = v.normal.copy()
            if n.length > 1e-4:
                n.normalize()
            v.co -= n * WALL_THICK
            v.co.y = max(Y_INT_MIN, min(Y_INT_MAX, v.co.y))
        if orig_id >= 0:
            inner_pos_by_vid[orig_id] = v.co.copy()

    # Cap rear (y=-3.55) and front (y=7.45) rings of Mi8_InteriorHull
    for y_cap in (Y_INT_MIN, Y_INT_MAX):
        cap_edges = [
            e for e in bm_int.edges
            if e.is_boundary
            and abs(e.verts[0].co.y - y_cap) < 1e-3
            and abs(e.verts[1].co.y - y_cap) < 1e-3
        ]
        if cap_edges:
            cap_verts = list({v for e in cap_edges for v in e.verts})
            cen = sum((v.co for v in cap_verts), Vector((0, 0, 0))) / float(len(cap_verts))
            vc = bm_int.verts.new(cen)
            for e in cap_edges:
                v0, v1 = e.verts[0], e.verts[1]
                f_cap = bm_int.faces.new((v0, v1, vc))
                # Initially orient outward (+Y at Y_INT_MAX, -Y at Y_INT_MIN) before global reverse_faces
                want_y = 1.0 if y_cap > 0 else -1.0
                f_cap.normal_update()
                if f_cap.normal.y * want_y < 0.0:
                    f_cap.normal_flip()

    # Reverse ALL faces on Mi8_InteriorHull -> 100% INWARD-FACING NORMALS!
    bmesh.ops.reverse_faces(bm_int, faces=bm_int.faces[:])
    bm_int.normal_update()
    # Triangulate bm_int BEFORE normal verification so zero sliver quads invert during export
    bmesh.ops.triangulate(bm_int, faces=bm_int.faces[:], quad_method='BEAUTY', ngon_method='BEAUTY')
    bm_int.normal_update()
    # Explicit normal verification (100% inward toward zc(c.y)) & interior UVs
    uv_int = bm_int.loops.layers.uv.get("UVMap") or bm_int.loops.layers.uv.new("UVMap")
    for f in bm_int.faces:
        c = f.calc_center_median()
        if abs(c.y - Y_INT_MIN) < 1e-3:
            if f.normal.y < 0.0:
                f.normal_flip()
        elif abs(c.y - Y_INT_MAX) < 1e-3:
            if f.normal.y > 0.0:
                f.normal_flip()
        else:
            zt = H._cr_interp(K8_BL, c.y, 2)
            zb = H._cr_interp(K8_BL, c.y, 3)
            zc = zb + O8_CF * (zt - zb)
            axis = Vector((0.0, c.y, zc))
            if (c - axis).dot(f.normal) > 0.0:
                f.normal_flip()
        for lp in f.loops:
            u_i, v_i = _analytic_hull_uv(lp.vert.co)
            lp[uv_int].uv = (u_i * 4.0, v_i * 2.0)
    bm_int.normal_update()

    # Extract exact 18 window/porthole boundary loops on welded bm_hull BEFORE edge-splitting
    boundary_loops = _extract_ordered_boundary_loops(bm_hull)
    print(f"[build_mi8] Extracted {len(boundary_loops)} clean boundary loops (expected 18)")
    bm_jambs = bmesh.new()
    bm_canopy_glass = bmesh.new()
    bm_blister_glass = {-1.0: bmesh.new(), 1.0: bmesh.new()}
    bm_port_glass = bmesh.new()

    def _simplify_bezel_loop(pts_in: list[Vector], min_step: float = 0.012) -> list[Vector]:
        """Filters tiny Boolean intersection slivers while preserving exact cutout perimeter & corners."""
        out = [pts_in[0]]
        n_p = len(pts_in)
        for idx in range(1, n_p):
            p_cur = pts_in[idx]
            p_prev = out[-1]
            p_nxt = pts_in[(idx + 1) % n_p]
            d1 = p_cur - p_prev
            d2 = p_nxt - p_cur
            is_corner = False
            if d1.length > 1e-4 and d2.length > 1e-4:
                is_corner = d1.normalized().dot(d2.normalized()) < 0.96
            if d1.length >= min_step or is_corner:
                out.append(p_cur)
        if len(out) > 2 and (out[0] - out[-1]).length < 0.004:
            out.pop()
        return out

    for loop_vs in boundary_loops:
        n_l = len(loop_vs)
        outer_pts = [v.co.copy() for v in loop_vs]
        inner_pts = [inner_pos_by_vid[v[vid_layer_hull]] for v in loop_vs]
        mid_pts = [(po + pi) * 0.5 for (po, pi) in zip(outer_pts, inner_pts)]
        loop_cen = sum(mid_pts, Vector((0, 0, 0))) / float(n_l)

        # Bridge outer & inner rims into Mi8_FrameJambs (normals pointing INTO window opening)
        jv_out = [bm_jambs.verts.new(p) for p in outer_pts]
        jv_in = [bm_jambs.verts.new(p) for p in inner_pts]
        for i in range(n_l):
            inext = (i + 1) % n_l
            fj = bm_jambs.faces.new((jv_out[i], jv_out[inext], jv_in[inext], jv_in[i]))
            fj.normal_update()
            if fj.normal.dot(loop_cen - fj.calc_center_median()) < 0.0:
                fj.normal_flip()

        # Classify loop to build exact mid-wall double-walled glass & flush cutout-snapped bezel
        sd = 1.0 if loop_cen.x >= 0.0 else -1.0
        is_porthole = (loop_cen.y < 4.80)
        is_blister = (5.10 <= loop_cen.y <= 6.26 and abs(loop_cen.x) > 0.85)
        is_front_windshield = (loop_cen.y > 6.30 and abs(loop_cen.x) < 0.88)

        if is_porthole:
            _build_double_walled_glass_pane(
                bm_port_glass, mid_pts,
                surf_fn=lambda q, s=sd: Vector((s * _side_x(q.y, q.z), q.y, q.z)),
                nrm_fn=lambda q, s=sd: _surf_normal_side(s, q.y, q.z),
                wall_offset=-0.016, half_thick=0.0015,
            )
        elif is_blister:
            _build_double_walled_glass_pane(
                bm_blister_glass[sd], mid_pts,
                surf_fn=lambda q, s=sd: Vector((s * _side_x(q.y, q.z), q.y, q.z)),
                nrm_fn=lambda q, s=sd: _surf_normal_side(s, q.y, q.z),
                wall_offset=-0.010, half_thick=0.0015,
                bulge_fn=lambda k: 0.15 * math.sqrt(max(0.0, 1.0 - k ** 2.5)),
            )
            bez_pts = _simplify_bezel_loop([
                po + _surf_normal_side(sd, po.y, po.z) * 0.003 for po in outer_pts
            ])
            H.add_tube(f"Mi8_BlisterFrame_{sd}", bez_pts, 0.018, 8, mat=mat_dark, parent=fus, closed=True)
        elif is_front_windshield:
            _build_double_walled_glass_pane(
                bm_canopy_glass, mid_pts,
                surf_fn=lambda q: Vector((q.x, _front_y(abs(q.x), q.z), q.z)),
                nrm_fn=lambda q: _surf_normal_xz_front(q.x, q.z),
                wall_offset=-0.016, half_thick=0.0015,
            )
            bez_pts = _simplify_bezel_loop([
                po + _surf_normal_xz_front(po.x, po.z) * 0.003 for po in outer_pts
            ])
            H.add_tube(f"Mi8_WindshieldFrame_{sd}", bez_pts, 0.015, 8, mat=mat_dark, parent=fus, closed=True)
        else:
            # Side triangular/trapezoidal quarter-window
            _build_double_walled_glass_pane(
                bm_canopy_glass, mid_pts,
                surf_fn=lambda q, s=sd: Vector((s * _side_x(q.y, q.z), q.y, q.z)),
                nrm_fn=lambda q, s=sd: _surf_normal_side(s, q.y, q.z),
                wall_offset=-0.016, half_thick=0.0015,
            )
            bez_pts = _simplify_bezel_loop([
                po + _surf_normal_side(sd, po.y, po.z) * 0.003 for po in outer_pts
            ])
            H.add_tube(f"Mi8_TriFrame_{sd}", bez_pts, 0.015, 8, mat=mat_dark, parent=fus, closed=True)

    # Finalize Mi8_MainHull, Mi8_InteriorHull, Mi8_FrameJambs, and Glass meshes
    hull_obj = _finalize_bmesh_object("Mi8_MainHull", bm_hull, mat=mat_hull, parent=fus, smooth=True, split_angle=34.0, recalc_normals=False)
    _finalize_bmesh_object("Mi8_InteriorHull", bm_int, mat=mat_interior, parent=fus, smooth=True, split_angle=34.0, recalc_normals=False)
    _finalize_bmesh_object("Mi8_FrameJambs", bm_jambs, mat=mat_dark, parent=fus, smooth=True, split_angle=38.0, recalc_normals=False)
    _finalize_bmesh_object("Mi8_CanopyGlass", bm_canopy_glass, mat=mat_glass, parent=fus, smooth=True, split_angle=0.0, recalc_normals=False)
    for sd in (-1.0, 1.0):
        _finalize_bmesh_object(f"Mi8_BlisterGlass_{sd}", bm_blister_glass[sd], mat=mat_glass, parent=fus, smooth=True, split_angle=0.0, recalc_normals=False)
    _finalize_bmesh_object("Mi8_PortholeGlass", bm_port_glass, mat=mat_glass, parent=fus, smooth=True, split_angle=0.0, recalc_normals=False)

    # Wipers & Upper Brow Pitots
    for sd in (-1.0, 1.0):

        # Wipers parked cleanly outside outer windshield glass surface (+0.026 m) along lower-outer frame
        p_w0 = Vector((sd * 0.72, _front_y(0.72, 1.88), 1.88)) + _surf_normal_xz_front(sd * 0.72, 1.88) * 0.026
        p_w1 = Vector((sd * 0.44, _front_y(0.44, 1.94), 1.94)) + _surf_normal_xz_front(sd * 0.44, 1.94) * 0.026
        H.add_tube(f"Mi8_Wiper_{sd}", [p_w0, p_w1], 0.009, 6, mat=mat_dark, parent=fus)

        # Upper nose/brow swept Pitot probes (matched to refs/mi8mtv5_side.jpg)
        pit_base = Vector((sd * 0.46, 6.42, 2.75))
        pit_knee = Vector((sd * 0.48, 6.72, 2.79))
        pit_tip = Vector((sd * 0.48, 7.08, 2.84))
        H.add_tube(f"Mi8_PitotBracket_{sd}", [pit_base, pit_knee], 0.012, 8, mat=mat_trim, parent=fus)
        H.add_tube(f"Mi8_Pitot_{sd}", [pit_knee, pit_tip], 0.008, 8, mat=mat_steel, parent=fus)

    # 6 Closed-manifold Circular Cabin Porthole Bezels per side (conformed flush to curved skin)
    for py in PORTS_Y:
        for sd in (-1.0, 1.0):
            px = _side_x(py, PORT_Z)
            pf = _add_hollow_ring(
                f"Mi8_PortFrame_{sd}_{py:.1f}",
                r_in=PORT_R - 0.002, r_out=PORT_R + 0.028, length=0.028, segs=24,
                loc=(sd * px, py, PORT_Z), rot=(0.0, sd * math.pi / 2.0, 0.0),
                mat=mat_dark, parent=fus, split_angle=34.0,
            )
            bpy.context.view_layer.update()
            mw = pf.matrix_world
            mwi = mw.inverted()
            for v in pf.data.vertices:
                w = mw @ v.co
                xs = _side_x(w.y, w.z)
                w.x += sd * (xs - px)
                v.co = mwi @ w
            pf.data.update()

    # Left-side sliding cargo door rails + compact flush-mounted tubular boarding stirrup under door sill
    for dz in (2.56, 0.98):
        pts = [Vector((-_side_x(y, dz) - 0.028, y, dz)) for y in (4.55, 3.60, 2.60, 1.60)]
        H.add_tube(f"Mi8_DoorRail_{dz:.2f}", pts, 0.016, 8, mat=mat_steel, parent=fus)
    H.add_tube(
        "Mi8_DoorStirrup",
        [(-1.20, 3.80, 0.96), (-1.28, 3.80, 0.78), (-1.28, 4.12, 0.78), (-1.20, 4.12, 0.96)],
        0.014, 8, mat=mat_steel, parent=fus,
    )
    H.add_tube("Mi8_DoorStirrupMid", [(-1.26, 3.80, 0.87), (-1.26, 4.12, 0.87)], 0.011, 8, mat=mat_steel, parent=fus)

    # 2. TWIN TV3-117 TURBINE COWLING, SPACED PZU INTAKES, HOLLOW FLARED EXHAUSTS & OIL COOLER
    cowl_st = [
        (-3.15, 0.04, 3.15, 2.95),
        (-2.80, 0.62, 3.55, 2.88),
        (-1.80, 0.92, 3.82, 2.86),
        (0.00,  0.98, 3.92, 2.86),
        (4.00,  0.95, 3.86, 2.86),
        (4.50,  0.78, 3.68, 2.86),
        (4.72,  0.06, 3.25, 3.05),
    ]
    cowl, _ = H.loft_fuselage(
        "Mi8_EngineCowl", cowl_st, n_len=56, n_rad=40,
        nx=3.0, nt=2.6, nb=4.8, cf=0.30,
        mat_body=mat_trim, parent=fus, cap_ends=True, split_angle=34.0,
    )
    bpy.context.view_layer.update()
    _clamp_obj_above_roof(cowl, margin=0.014)
    for sd in (-1.0, 1.0):
        # Spaced PZU intakes (x=+-0.45): closed annular cowling lip, dark throat & proportioned centered PZU cone
        _add_hollow_ring(
            f"Mi8_IntakeCollar_{sd}", r_in=0.225, r_out=0.285, length=0.18, segs=24,
            loc=(sd * 0.45, 4.60, 3.32), rot=(math.pi / 2.0, 0.0, 0.0),
            mat=mat_trim, parent=fus, split_angle=34.0,
        )
        H.add_cylinder(
            f"Mi8_IntakeThroat_{sd}", 0.225, 0.225, 0.14, 22,
            loc=(sd * 0.45, 4.55, 3.32), rot=(math.pi / 2.0, 0.0, 0.0),
            mat=mat_dark, parent=fus,
        )
        H.add_sphere(
            f"Mi8_PZUDome_{sd}", 0.185, 22, 12, scale=(1.0, 0.80, 1.0),
            loc=(sd * 0.45, 4.70, 3.32), mat=mat_trim, parent=fus,
        )
        _add_hollow_ring(
            f"Mi8_PZURing_{sd}", r_in=0.175, r_out=0.198, length=0.04, segs=24,
            loc=(sd * 0.45, 4.67, 3.32), rot=(math.pi / 2.0, 0.0, 0.0),
            mat=mat_steel, parent=fus, split_angle=34.0,
        )

        # Open-ended hollow contoured flared side exhaust duct (outer shell + dark inner bore)
        _add_hollow_exhaust(
            f"Mi8_Exhaust_{sd}",
            [(sd * 0.68, 1.05, 3.28), (sd * 1.02, 1.04, 3.24), (sd * 1.24, 0.82, 3.14), (sd * 1.36, 0.46, 3.04)],
            r_out_pts=[0.18, 0.19, 0.20, 0.215],
            r_in_pts=[0.14, 0.15, 0.165, 0.185],
            segs=22, mat_outer=mat_soot, mat_bore=mat_dark, parent=fus,
        )

        H.add_louver_panel(f"Mi8_EngLouvers_{sd}", 0.28, 0.72, 0.03, 6, loc=(sd * 0.94, 2.55, 3.45), rot=(0, sd * math.pi / 2, 0), mat_frame=mat_trim, mat_dark=mat_dark, parent=fus)
        H.add_louver_panel(f"Mi8_RearLouvers_{sd}", 0.24, 0.56, 0.03, 5, loc=(sd * 0.88, -1.35, 3.38), rot=(0, sd * math.pi / 2, 0), mat_frame=mat_trim, mat_dark=mat_dark, parent=fus)

    # Dorsal fairing, cleanly integrated aft oil-cooler fan & open-bored starboard APU stub
    dfair = H.add_sphere("Mi8_DorsalFairing", 0.68, 22, 10, scale=(0.95, 1.32, 0.45), loc=(0.0, -0.10, 3.86), mat=mat_trim, parent=fus)
    cf_ring = _add_hollow_ring(
        "Mi8_CoolerFanRing", r_in=0.29, r_out=0.35, length=0.14, segs=24,
        loc=(0.0, -2.52, 3.44), rot=(-0.58, 0.0, 0.0),
        mat=mat_steel, parent=fus, split_angle=34.0,
    )
    cf_core = H.add_cylinder("Mi8_CoolerFanCore", 0.29, 0.29, 0.08, 20, loc=(0.0, -2.49, 3.42), rot=(-0.58, 0.0, 0.0), mat=mat_dark, parent=fus)
    bpy.context.view_layer.update()
    for obj_r in (dfair, cf_ring, cf_core):
        _clamp_obj_above_roof(obj_r, margin=0.014)
    _add_hollow_exhaust(
        "Mi8_APUExhaust",
        [(0.78, -1.42, 3.48), (0.94, -1.45, 3.48), (1.06, -1.48, 3.47)],
        r_out_pts=[0.085, 0.090, 0.095],
        r_in_pts=[0.062, 0.068, 0.075],
        segs=16, mat_outer=mat_soot, mat_bore=mat_dark, parent=fus,
    )

    # 3. TUCKED CONFORMAL FUEL PODS WITH SCULPTED MOUNTING FAIRINGS & CLOSED RETENTION BANDS
    for sd in (-1.0, 1.0):
        pod_st = [
            (-0.35, 0.04, 1.32, 1.24),
            (-0.05, 0.28, 1.56, 1.00),
            (0.45,  0.39, 1.67, 0.89),
            (2.05,  0.39, 1.67, 0.89),
            (2.55,  0.26, 1.54, 1.02),
            (2.82,  0.04, 1.32, 1.24),
        ]
        pod, _ = H.loft_fuselage(
            f"Mi8_FuelPod_{sd}", pod_st, n_len=32, n_rad=24,
            nx=2.2, nt=2.2, nb=2.2, cf=0.5,
            mat_body=mat_trim, parent=fus, cap_ends=True, split_angle=38.0,
        )
        pod.location.x = sd * 1.48
        bpy.context.view_layer.update()
        _clamp_obj_outside_side(pod, margin=0.014)
        for ys in (0.35, 2.05):
            # Closed-manifold steel retention band wrapping flush around conformal pod skin
            strap = _add_hollow_ring(
                f"Mi8_PodStrap_{sd}_{ys:.1f}", r_in=0.386, r_out=0.402, length=0.046, segs=26,
                loc=(sd * 1.48, ys, 1.28), rot=(math.pi / 2.0, 0.0, 0.0),
                mat=mat_steel, parent=fus, split_angle=36.0,
            )
            # Sculpted hull-to-pod mounting cradle fairing flush into Mi8_MainHull & pod shoulder
            fair = H.add_wedge(
                f"Mi8_PodFairing_{sd}_{ys:.1f}", 0.30, 0.42, 0.22,
                taper_x=0.75, taper_z=0.80,
                loc=(sd * 1.34, ys, 1.56), rot=(0.0, sd * 0.28, 0.0),
                mat=mat_trim, parent=fus, bevel=0.014,
            )
            bpy.context.view_layer.update()
            _clamp_obj_outside_side(strap, margin=0.012)
            _clamp_obj_outside_side(fair, margin=0.014)

    # 4. TAILBOOM, STABILIZER, FORWARD-SHIFTED VERTICAL FIN & COMPACT TAIL SKID
    boom_st = [
        (-10.30, [(0.0, 3.02), (0.24, 2.98), (0.28, 2.74), (0.24, 2.50), (0.0, 2.48)]),
        (-9.90,  [(0.0, 3.00), (0.28, 2.96), (0.31, 2.70), (0.28, 2.44), (0.0, 2.42)]),
        (-3.60,  [(0.0, 3.24), (0.50, 3.14), (0.64, 2.58), (0.50, 2.02), (0.0, 1.98)]),
        (-3.56,  [(0.0, 3.24), (0.50, 3.15), (0.64, 2.72), (0.54, 2.30), (0.0, 2.26)]),
        (-3.52,  [(0.0, 3.24), (0.50, 3.15), (0.66, 2.84), (0.58, 2.82), (0.0, 2.82)]),
        (-3.36,  [(0.0, 3.24), (0.50, 3.16), (0.62, 2.88), (0.54, 2.85), (0.0, 2.84)]),
        (-3.05,  [(0.0, 3.25), (0.46, 3.18), (0.54, 2.96), (0.40, 2.90), (0.0, 2.88)]),
    ]
    boom = H.loft_faceted("Mi8_TailBoom", boom_st, mat=mat_boom, parent=fus, bevel_width=0.014, split_angle=26.0)
    bpy.context.view_layer.update()
    # Clamp any tailboom vertex forward of y=-3.56 strictly outside Mi8_InteriorHull (-0.010 m margin)
    mw_b = boom.matrix_world
    mwi_b = mw_b.inverted()
    for v in boom.data.vertices:
        w = mw_b @ v.co
        if w.y > -3.56:
            zt = H._cr_interp(K8_BL, w.y, 2)
            zb = H._cr_interp(K8_BL, w.y, 3)
            zc = zb + O8_CF * (zt - zb)
            hw = max(H._cr_interp(K8_BL, w.y, 1), 0.004)
            ny = (w.z - zc) / max(zt - zc, 1e-4) if w.z >= zc else (zc - w.z) / max(zc - zb, 1e-4)
            exp = O8_NT if w.z >= zc else O8_NB
            r_cur = (abs(w.x) / hw) ** O8_NX + (max(ny, 0.0)) ** exp
            if r_cur < 0.97:
                d_vec = Vector((w.x, 0.0, w.z - zc))
                if d_vec.length < 1e-4:
                    d_vec = Vector((0.0, 0.0, 1.0))
                d_vec.normalize()
                lo, hi = 0.0, 2.0
                for _ in range(18):
                    mid = 0.5 * (lo + hi)
                    pt = Vector((0.0, w.y, zc)) + d_vec * mid
                    if _in_sec8(w.y, pt.x, pt.z):
                        lo = mid
                    else:
                        hi = mid
                p_out = Vector((0.0, w.y, zc)) + d_vec * max(0.0, lo - 0.010)
                w.x, w.z = p_out.x, p_out.z
                v.co = mwi_b @ w
    boom.data.update()
    H.add_tube("Mi8_DriveShaft", [(0.0, -3.10, 3.22), (0.0, -9.90, 3.03)], 0.095, 12, mat=mat_trim, parent=fus)
    # Shift vertical fin ~0.16 m forward so TRGearbox (y=-10.62) sits cleanly inside the fin chord
    H.add_airfoil_fin("Mi8_VertFin", (0.0, -9.28, 2.60), 1.08, (0.0, -10.58, 4.88), 0.72, thickness=0.14, axis='X', mat=mat_trim, parent=fus)
    H.add_airfoil_fin("Mi8_HStab_R", (0.16, -8.55, 2.66), 0.86, (1.45, -8.80, 2.66), 0.60, thickness=0.11, axis='Z', mat=mat_trim, parent=fus)
    H.add_airfoil_fin("Mi8_HStab_L", (-0.16, -8.55, 2.66), 0.86, (-1.45, -8.80, 2.66), 0.60, thickness=0.11, axis='Z', mat=mat_trim, parent=fus)
    H.add_box("Mi8_FinBaseFairing", 0.40, 0.72, 0.46, loc=(0.0, -9.60, 2.85), mat=mat_trim, parent=fus, bevel=0.02)
    # Compact V-frame tail bumper skid tucked under aft boom
    H.add_tube("Mi8_TailSkid", [(0.0, -9.15, 2.46), (0.0, -9.55, 2.10), (0.0, -9.92, 2.46)], 0.026, 8, mat=mat_steel, parent=fus)
    H.add_box("Mi8_TailSkidShoe", 0.08, 0.14, 0.03, loc=(0.0, -9.55, 2.10), mat=mat_dark, parent=fus, bevel=0.008)
    # Dorsal tailboom antennas seated flush into the spine with small fairing bases
    for y_ant, z_sp in ((-6.2, 3.13), (-7.4, 3.09)):
        H.add_box(f"Mi8_TailAntBase_{y_ant:.1f}", 0.04, 0.10, 0.04, loc=(0.0, y_ant, z_sp), mat=mat_trim, parent=fus, bevel=0.008)
        H.add_cylinder(f"Mi8_TailAnt_{y_ant:.1f}", 0.005, 0.010, 0.42, 6, loc=(0.0, y_ant - 0.06, z_sp + 0.20), rot=(-0.35, 0, 0), mat=mat_dark, parent=fus)

    # 5. FIXED TRICYCLE LANDING GEAR (Z = 0 ground contact!)
    gear = H.make_empty("LandingGear")
    H.add_oleo_strut("Mi8_NoseOleo", (0.0, 3.60, 0.70), (0.0, 3.60, 0.25), 0.068, mat_trim, mat_chrome, mat_dark, parent=gear)
    H.add_tube("Mi8_NoseDrag", [(0.0, 4.18, 0.68), (0.0, 3.60, 0.48)], 0.036, 8, mat=mat_dark, parent=gear)
    H.add_box("Mi8_NoseAxle", 0.46, 0.10, 0.08, loc=(0.0, 3.60, 0.25), mat=mat_steel, parent=gear)
    for dx in (-0.17, 0.17):
        H.build_wheel(f"Mi8_NoseWheel_{dx}", 0.25, 0.13, (dx, 3.60, 0.25), mat_tire=mat_tire, mat_rim=mat_steel, parent=gear)

    # Wide-track main gear: lowered upper mount (z=1.50) aft of pod with hull fairing + stub axle bridge
    for sd in (-1.0, 1.0):
        gm = H.add_box(f"Mi8_GearMount_{sd}", 0.16, 0.28, 0.16, loc=(sd * 1.29, -0.65, 1.50), mat=mat_trim, parent=gear, bevel=0.025)
        H.add_oleo_strut(f"Mi8_MainOleo_{sd}", (sd * 1.31, -0.65, 1.50), (sd * 2.12, -0.65, 0.38), 0.074, mat_trim, mat_chrome, mat_dark, parent=gear)
        bpy.context.view_layer.update()
        _clamp_obj_outside_side(gm, margin=0.014)
        _clamp_obj_outside_side(bpy.data.objects.get(f"Mi8_MainOleo_{sd}_Outer"), margin=0.014)
        H.add_tube(f"Mi8_MainVStrutF_{sd}", [(sd * 1.12, -0.05, 0.62), (sd * 2.12, -0.65, 0.38)], 0.050, 10, mat=mat_steel, parent=gear)
        H.add_tube(f"Mi8_MainVStrutR_{sd}", [(sd * 1.12, -1.25, 0.62), (sd * 2.12, -0.65, 0.38)], 0.050, 10, mat=mat_steel, parent=gear)
        H.add_cylinder(f"Mi8_MainAxle_{sd}", 0.048, 0.048, 0.20, 12, loc=(sd * 2.18, -0.65, 0.38), rot=(0.0, math.pi / 2.0, 0.0), mat=mat_steel, parent=gear)
        H.build_wheel(f"Mi8_MainWheel_{sd}", 0.38, 0.22, (sd * 2.25, -0.65, 0.38), mat_tire=mat_tire, mat_rim=mat_steel, parent=gear)

    # Chin landing light housings (matched to mi8.gd)
    for lx in (-0.40, 0.40):
        H.add_cylinder(f"Mi8_LdgLamp_{lx:.1f}", 0.11, 0.11, 0.08, 16, loc=(lx, 6.32, 0.62), rot=(math.pi / 2 + 0.25, 0, 0), mat=mat_chrome, parent=fus)
        H.add_cylinder(f"Mi8_LdgLens_{lx:.1f}", 0.095, 0.095, 0.02, 16, loc=(lx, 6.36, 0.61), rot=(math.pi / 2 + 0.25, 0, 0), mat=mat_lens, parent=fus)

    # 6. 5-BLADE ARTICULATED MAIN ROTOR (HUB at Y=+2.13 m matching real Mi-8 5.63 m nose-to-mast & 12.75 m mast-to-TR -> +134 mm clear!)
    H.build_main_rotor(
        hub_loc=(0.0, 2.13, 4.45), n_blades=5, radius=10.645, chord=0.53,
        hub_r=0.38, mast_h=0.68, mat_metal=mat_steel, mat_dark=mat_dark,
        mat_blade=mat_rotor, tip_color=(0.90, 0.85, 0.20), stripe_color=(0.82, 0.14, 0.10),
    )
    H.build_tail_rotor(
        hub_loc=(-0.42, -10.62, 4.60), n_blades=3, radius=1.954, chord=0.27,
        mat_metal=mat_steel, mat_dark=mat_dark, mat_blade=mat_rotor,
        stripe_color=(0.82, 0.14, 0.10),
    )

    # 7. LIGHT EMPTIES
    H.make_empty("NavLeft", loc=(-1.32, 3.15, 1.38))
    H.make_empty("NavRight", loc=(1.32, 3.15, 1.38))
    H.make_empty("NavTail", loc=(0.0, -10.88, 2.65))
    H.make_empty("StrobeTop", loc=(0.0, -5.00, 3.14))
    H.make_empty("StrobeBot", loc=(0.0, 0.60, 0.46))
    H.make_empty("LandingLight", loc=(0.0, 6.38, 0.70))

    # 8. CONSOLIDATE HARDWARE MESHES/MATERIALS & RUN SAFE NON-OVERLAPPING CYCLES AO BAKE
    _consolidate_mi8_meshes_and_materials(mat_dark)

    # Strictly restrict Cycles AO baking to non-overlapping [0, 1] UV exterior meshes (Mi8_MainHull and,
    # only if check_uv_non_overlapping passes, Mi8_TailBoom). Never bake onto Mi8_InteriorHull or mat_trim!
    hull_uv_ok, hull_uv_ratio, hull_uv_msg = WT.check_uv_non_overlapping(hull_obj, target_mat=mat_hull, grid_res=2048)
    print(f"[build_mi8] Mi8_MainHull UV check @2048: ok={hull_uv_ok}, ratio={hull_uv_ratio:.3f} ({hull_uv_msg})")
    ao_jobs = []
    if hull_uv_ok:
        ao_jobs.append({
            "name": "mi8_hull",
            "objects": [hull_obj],
            "material": mat_hull,
            "alb_path": tex["hull"][0],
            "orm_path": tex["hull"][2],
            "width": 1024,
            "height": 512,
            "margin_px": 8,
            "crevice_strength": 0.34,
            "require_non_overlapping": False,  # Verified at 2048 grid above (256-grid bbox raster overcounts dense quads)
        })
    ao_jobs.append({
        "name": "mi8_boom",
        "objects": [boom],
        "material": mat_boom,
        "alb_path": tex["boom"][0],
        "orm_path": tex["boom"][2],
        "width": 1024,
        "height": 512,
        "margin_px": 8,
        "crevice_strength": 0.30,
        "require_non_overlapping": True,
    })
    WT.run_safe_ao_bake(ao_jobs, samples=24, distance=0.85)

    if blend_path is None:
        blend_path = os.path.join(repo_root, "tools", "blender", "blend", "mi8.blend")
    H.triangulate_all()
    n_meshes = sum(1 for o in bpy.data.objects if o.type == 'MESH')
    n_mats = len([m for m in bpy.data.materials if m.users > 0])
    tris = sum(len(o.data.polygons) for o in bpy.data.objects if o.type == 'MESH')
    print(f"[build_mi8] Total triangles: {tris}, meshes: {n_meshes}, materials: {n_mats}")
    H.save_blend(blend_path)
    H.export_glb(out_path)


if __name__ == "__main__":
    repo_root = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
    build(os.path.join(repo_root, "native", "models", "mi8.glb"))
