"""Builds a reference-matched Mil Mi-8MTV-5 (.glb & .blend) in Blender 4.2 LTS.

Visual hallmarks matched to Wikimedia Commons MAKS-2009 Mi-8MTV-5 reference:
  - Rounded multi-pane glazed nose (main windscreens, eyebrow panes, chin observation windows,
    bulged side blisters, dark structural frames, twin wipers & pitot probes)
  - Broad pod-and-boom cargo fuselage matching mi8.gd K8/O8 interior envelope with 6 circular
    portholes/side, left sliding cargo door rails, boarding step & rear clamshell seam
  - Large conformal external side fuel pods with steel mounting straps & tubular weapon outrigger trusses
  - Twin TV3-117 turbine cowling atop cabin with circular PZU dust-separator domes, flared side
    exhausts, dorsal avionics/APU fairing & aft oil-cooler fan grille
  - Weathered olive/khaki-tan camouflage over pale blue-grey belly with red star, red '27' bort,
    and realistic exhaust soot plumes (2048x1024 PBR Albedo/Normal/ORM)
  - Fixed tricycle gear (twin-wheel steerable nose gear + wide-track main oleo struts)
  - 5-blade articulated main rotor (HUB = 4.45 m) & 3-blade port tail rotor (TRP = (-0.42, -10.62, 4.60))
"""

import math
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import bpy
import bmesh
from mathutils import Vector
import numpy as np

import heli_lib as H


# ---------------------------------------------------------------------------
# UV-ORIENTED TEXTURE HELPERS (correct y_norm = 1.0 - v_uv for loft_faceted)
# ---------------------------------------------------------------------------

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
    """Draws crisp, upright, un-mirrored stencil text on port or starboard flank.

    Coordinate proof (Blender +X starboard, +Y noseward, +Z up; loft_fuselage/loft_faceted U=tail->nose):
      - Starboard (+X): looking from +X at -X with +Z up -> Right = (-1,0,0)x(0,0,1) = (0,+1,0) = +Y (+U).
        Up (+Z) = v_blender increasing (0 -> 0.25) = y_norm decreasing (1 -> 0.75) = -row.
        => Normal X, Normal Y!
      - Port (-X): looking from -X at +X with +Z up -> Right = (+1,0,0)x(0,0,1) = (0,-1,0) = -Y (-U).
        Up (+Z) = v_blender decreasing (0.50 -> 0.25) = y_norm increasing (0.50 -> 0.75) = +row.
        => Mirrored X (and reversed chars), Flipped Y!
    """
    h, w = img.shape[:2]
    glyphs = H._FONT_5X7
    sx = max(1, int(round(scale * aspect_x)))
    sy = max(1, scale)
    step = 6 * sx
    total_w = max(1, len(text) * step - sx)
    glyph_h = 7 * sy

    # Render into a high-res local buffer and smooth slightly for crisp anti-aliased edges
    buf_w = total_w + 4 * sx
    buf_h = glyph_h + 4 * sy
    mask = np.zeros((buf_h, buf_w), dtype=np.float32)

    chars = list(text.upper())
    if side == "port":
        chars = list(reversed(chars))

    cx = 2 * sx
    cy = 2 * sy
    for ch in chars:
        g = glyphs.get(ch)
        if g is None:
            cx += step
            continue
        for ri, row_s in enumerate(g):
            r_use = (6 - ri) if side == "port" else ri
            for ci, bit in enumerate(row_s):
                if bit != '1':
                    continue
                c_use = (4 - ci) if side == "port" else ci
                x0 = cx + c_use * sx
                y0 = cy + r_use * sy
                mask[y0:y0 + sy, x0:x0 + sx] = 1.0
        cx += step

    # Mild 3x3 smoothing + crisp threshold for rounded-corner anti-aliased lettering
    sm = (
        mask
        + np.roll(mask, 1, axis=0) + np.roll(mask, -1, axis=0)
        + np.roll(mask, 1, axis=1) + np.roll(mask, -1, axis=1)
    ) / 5.0
    fill = np.clip((sm - 0.35) * 3.0, 0.0, 1.0)

    px_start = int(u_center * w - buf_w * 0.5)
    py_start = int(y_norm_center * h - buf_h * 0.5)
    dx0 = max(0, px_start)
    dy0 = max(0, py_start)
    dx1 = min(w, px_start + buf_w)
    dy1 = min(h, py_start + buf_h)
    if dx1 <= dx0 or dy1 <= dy0:
        return
    bx0, by0 = dx0 - px_start, dy0 - py_start
    bx1, by1 = bx0 + (dx1 - dx0), by0 + (dy1 - dy0)

    if outline_color is not None:
        out = mask.copy()
        rad = max(2, scale // 2 + 1)
        for oy in range(-rad, rad + 1):
            for ox in range(-rad, rad + 1):
                if ox * ox + oy * oy <= rad * rad:
                    out = np.maximum(out, np.roll(np.roll(mask, oy, axis=0), ox, axis=1))
        o_alpha = np.clip(out[by0:by1, bx0:bx1], 0.0, 1.0)[:, :, None]
        img[dy0:dy1, dx0:dx1, :3] = (
            img[dy0:dy1, dx0:dx1, :3] * (1.0 - o_alpha)
            + np.array(outline_color[:3], dtype=np.float32) * o_alpha
        )

    f_alpha = fill[by0:by1, bx0:bx1, None]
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
    """Generates reference-matched 2048x1024 Mi-8MTV-5 camo + hardware PBR texture maps."""
    os.makedirs(tex_dir, exist_ok=True)
    w, h = 2048, 1024
    img = np.ones((h, w, 4), dtype=np.float32)
    hmap = np.full((h, w), 0.5, dtype=np.float32)
    orm = np.ones((h, w, 4), dtype=np.float32)

    # Reference colors from mi8.jpg: warm olive green + sandy khaki-tan over pale blue-grey belly
    olive_rgb = np.array([0.36, 0.39, 0.28], dtype=np.float32)
    khaki_rgb = np.array([0.58, 0.54, 0.40], dtype=np.float32)
    belly_rgb = np.array([0.52, 0.58, 0.61], dtype=np.float32)

    for c in range(3):
        img[:, :, c] = olive_rgb[c]

    yy, xx = np.mgrid[0:h, 0:w]
    u = xx / float(w)
    y_norm = yy / float(h)

    # Organic wavy multi-octave camo bands matching mi8.jpg
    camo_n = H.fbm2d(h, w, base_freq=4, octaves=4, seed=808)
    camo_warp = H.fbm2d(h, w, base_freq=7, octaves=3, seed=811)
    camo_val = camo_n * 0.72 + camo_warp * 0.28
    camo_mask = np.clip((camo_val - 0.47) * 16.0, 0.0, 1.0)
    for c in range(3):
        img[:, :, c] = img[:, :, c] * (1.0 - camo_mask) + khaki_rgb[c] * camo_mask

    # Pale blue-grey belly centered at y_norm = 0.25 (v_uv = 0.75 in loft_fuselage / loft_faceted)
    belly_dist = np.abs(y_norm - 0.25)
    belly_mask = np.clip(1.0 - (belly_dist - 0.08) / 0.09, 0.0, 1.0)
    belly_mask = belly_mask * belly_mask * (3.0 - 2.0 * belly_mask)
    for c in range(3):
        img[:, :, c] = img[:, :, c] * (1.0 - belly_mask) + belly_rgb[c] * belly_mask

    # Non-uniform aerospace panel seams, rivets & hatches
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
    H._apply_aerospace_skin_detail(img, hmap, orm, stations, stringers, hatches, rough_base=0.58, metal_base=0.12, seed=808)

    # Rear clamshell door split seam along fuselage aft (u ~ 0.08..0.14)
    clam_x = int(0.11 * w)
    img[:, clam_x:clam_x + 3, :3] *= 0.55
    hmap[:, clam_x:clam_x + 3] = 0.16

    # Exhaust soot plumes behind upper engine nacelles (upper flanks y_norm ~ 0.62 and 0.88, u ~ 0.28..0.52)
    for ev in (0.62, 0.88):
        soot = np.exp(-((u - 0.38) / 0.14) ** 2) * np.exp(-((y_norm - ev) / 0.07) ** 2) * 0.42
        img[:, :, :3] *= (1.0 - soot[:, :, None])
        orm[:, :, 1] = np.clip(orm[:, :, 1] + soot * 0.75, 0.08, 0.98)

    # Subtle grime on belly
    dust = belly_mask * (0.08 + 0.08 * H.fbm2d(h, w, base_freq=10, octaves=3, seed=819))
    img[:, :, :3] *= (1.0 - dust[:, :, None])

    # Red '27' bort number on rear cabin flanks (u ~ 0.21) & red star on tailboom root
    draw_flank_text(img, "27", 0.21, "port", 0.60, scale=7, color=(0.82, 0.16, 0.12), outline_color=(0.94, 0.92, 0.86), aspect_x=1.5)
    draw_flank_text(img, "27", 0.21, "starboard", 0.90, scale=7, color=(0.82, 0.16, 0.12), outline_color=(0.94, 0.92, 0.86), aspect_x=1.5)
    draw_flank_star(img, 0.10, 0.56, "port", radius=24, aspect_x=1.4)
    draw_flank_star(img, 0.10, 0.94, "starboard", radius=24, aspect_x=1.4)

    img = np.clip(img, 0.0, 1.0)
    nrm = H.height_to_normal(hmap, strength=2.4)
    hull_paths = (
        H.save_png(os.path.join(tex_dir, "mi8_hull_alb.png"), img, 'sRGB'),
        H.save_png(os.path.join(tex_dir, "mi8_hull_nrm.png"), nrm, 'Non-Color'),
        H.save_png(os.path.join(tex_dir, "mi8_hull_orm.png"), orm, 'Non-Color'),
    )

    # Secondary olive-khaki panel PBR for pods, nacelles, tailboom, fins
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
    H._apply_aerospace_skin_detail(
        t_img, t_hmap, t_orm,
        [0.12, 0.28, 0.46, 0.65, 0.84], [0.15, 0.35, 0.58, 0.80],
        [(0.32, 0.22, 0.09, 0.09), (0.68, 0.62, 0.08, 0.08)],
        rough_base=0.58, metal_base=0.14, seed=825,
    )
    t_img = np.clip(t_img, 0.0, 1.0)
    t_nrm = H.height_to_normal(t_hmap, strength=2.2)
    trim_paths = (
        H.save_png(os.path.join(tex_dir, "mi8_trim_alb.png"), t_img, 'sRGB'),
        H.save_png(os.path.join(tex_dir, "mi8_trim_nrm.png"), t_nrm, 'Non-Color'),
        H.save_png(os.path.join(tex_dir, "mi8_trim_orm.png"), t_orm, 'Non-Color'),
    )

    # Tailboom PBR with red star + '27' cue
    b_img = t_img.copy()
    b_hmap = t_hmap.copy()
    b_orm = t_orm.copy()
    # Pale blue underside along y_norm ~ 0.25 on tailboom
    byy, _ = np.mgrid[0:th, 0:tw]
    byn = byy / float(th)
    bm = np.clip(1.0 - (np.abs(byn - 0.25) - 0.07) / 0.08, 0.0, 1.0)
    bm = bm * bm * (3.0 - 2.0 * bm)
    for c in range(3):
        b_img[:, :, c] = b_img[:, :, c] * (1.0 - bm) + belly_rgb[c] * bm
    draw_flank_star(b_img, 0.86, 0.56, "port", radius=36, aspect_x=0.85)
    draw_flank_star(b_img, 0.86, 0.94, "starboard", radius=36, aspect_x=0.85)
    b_img = np.clip(b_img, 0.0, 1.0)
    boom_paths = (
        H.save_png(os.path.join(tex_dir, "mi8_boom_alb.png"), b_img, 'sRGB'),
        H.save_png(os.path.join(tex_dir, "mi8_boom_nrm.png"), H.height_to_normal(b_hmap, strength=2.2), 'Non-Color'),
        H.save_png(os.path.join(tex_dir, "mi8_boom_orm.png"), b_orm, 'Non-Color'),
    )

    # Hardware PBR maps (dark structural metal, steel, rotor blades, tires)
    dark_paths = H.generate_hardware_pbr(tex_dir, "mi8_dark", kind="painted", base_rgb=(0.15, 0.16, 0.15), size=512, seed=830)
    steel_paths = H.generate_hardware_pbr(tex_dir, "mi8_steel", kind="metal", base_rgb=(0.45, 0.48, 0.50), size=512, seed=831)
    soot_paths = H.generate_hardware_pbr(tex_dir, "mi8_soot", kind="painted", base_rgb=(0.19, 0.19, 0.18), size=512, seed=832)
    rotor_paths = H.generate_hardware_pbr(tex_dir, "mi8_rotor", kind="rotor", base_rgb=(0.28, 0.30, 0.25), accent_rgb=(0.82, 0.16, 0.12), size=512, seed=833)
    tire_paths = H.generate_hardware_pbr(tex_dir, "mi8_tire", kind="tire", size=512, seed=834)

    return {
        "hull": hull_paths,
        "trim": trim_paths,
        "boom": boom_paths,
        "dark": dark_paths,
        "steel": steel_paths,
        "soot": soot_paths,
        "rotor": rotor_paths,
        "tire": tire_paths,
    }


# ---------------------------------------------------------------------------
# MI-8 SECTION & WINDOW HELPERS (matches mi8.gd K8 / O8 envelope exactly!)
# ---------------------------------------------------------------------------

# Converted from mi8.gd K8 (z_godot -> y_blender = -z_godot): (y_blender, hw, z_top, z_bot)
K8_BL = [
    (-3.65, 0.50, 2.80, 2.00),
    (-3.50, 0.75, 2.82, 1.60),
    (-3.10, 1.05, 2.88, 0.95),
    (-2.40, 1.22, 2.93, 0.60),
    (-1.40, 1.26, 2.96, 0.50),
    (5.00,  1.26, 2.96, 0.50),
    (5.60,  1.25, 2.94, 0.50),
    (6.30,  1.21, 2.83, 0.52),
    (6.88,  1.08, 2.60, 0.58),
    (7.28,  0.83, 2.30, 0.72),
    (7.52,  0.46, 1.95, 0.95),
    (7.62,  0.05, 1.55, 1.32),
]
O8_NX, O8_NT, O8_NB, O8_CF = 3.4, 2.4, 4.0, 0.42
PORTS_Y = [-2.05, -0.85, 0.35, 1.55, 2.75, 3.95]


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
    a, b = 4.90, 7.62
    for _ in range(28):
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


def _in_poly(poly, x: float, y: float) -> bool:
    c = False
    j = len(poly) - 1
    for i in range(len(poly)):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi + 1e-9) + xi:
            c = not c
        j = i
    return c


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


def build(out_path: str, blend_path: str | None = None) -> None:
    H.reset_scene()
    repo_root = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
    tex_dir = os.path.join(repo_root, "tools", "blender", "textures", "mi8")
    tex = generate_mi8_textures(tex_dir)

    mat_hull = H.make_pbr_mat("Mi8_Hull", *tex["hull"], cull_back=True, normal_strength=0.65)
    mat_trim = H.make_pbr_mat("Mi8_Trim", *tex["trim"], cull_back=True, normal_strength=0.55)
    mat_boom = H.make_pbr_mat("Mi8_Boom", *tex["boom"], cull_back=True, normal_strength=0.55)
    mat_dark = H.make_pbr_mat("Mi8_Dark", *tex["dark"], cull_back=True, normal_strength=0.5)
    mat_steel = H.make_pbr_mat("Mi8_Steel", *tex["steel"], cull_back=True, normal_strength=0.5)
    mat_soot = H.make_pbr_mat("Mi8_Soot", *tex["soot"], cull_back=True, normal_strength=0.6)
    mat_rotor = H.make_pbr_mat("Mi8_Rotor", *tex["rotor"], cull_back=True, normal_strength=0.5)
    mat_tire = H.make_pbr_mat("Mi8_Tire", *tex["tire"], cull_back=True, normal_strength=0.7)

    # Hardware-only accent materials allowed per R2
    mat_glass = H.make_mat("Mi8_Glass", color=(0.14, 0.22, 0.27), roughness=0.03, metallic=0.24, alpha=0.30, cull_back=True)
    mat_chrome = H.make_mat("Mi8_Chrome", color=(0.78, 0.80, 0.82), roughness=0.14, metallic=0.95, cull_back=True)
    mat_lens = H.make_mat("Mi8_Lens", color=(0.08, 0.14, 0.18), roughness=0.04, metallic=0.88, cull_back=True)

    fus = H.make_empty("Fuselage")

    # 1. POD-AND-BOOM CARGO HULL (exact K8/O8 envelope so mi8.gd interior fits seamlessly!)
    # Multi-pane nose glazing + chin observation windows + side blister opening + 6 circular portholes/side
    front_main = _rpoly([(0.06, 1.80), (0.86, 1.80), (0.97, 2.42), (0.06, 2.56)], 0.08)
    front_brow = _rpoly([(0.09, 2.65), (0.83, 2.53), (0.71, 2.78), (0.09, 2.84)], 0.05)
    front_chin = _rpoly([(0.16, 1.18), (0.72, 1.24), (0.76, 1.64), (0.14, 1.64)], 0.06)
    side_tri = _rpoly([(6.31, 1.78), (6.93, 1.78), (6.31, 2.46)], 0.06)
    side_bli = _sell(5.80, 2.18, 0.45, 0.41, 4.5, n=32)

    def mi8_glass(ym: float, thm: float, pm: Vector) -> bool:
        c = math.cos(thm)
        if ym > 5.30:
            ax = abs(pm.x)
            pz = pm.z
            for poly in (front_main, front_brow, front_chin):
                if _in_poly(poly, ax, pz) and pm.y > _front_y(ax, pz) - 0.06:
                    return True
            if _in_poly(side_tri, ym, pz) or _in_poly(side_bli, ym, pz):
                return True
            return False
        if abs(c) > 0.58 and -2.40 < ym < 4.30:
            for py in PORTS_Y:
                if (ym - py) ** 2 + (pm.z - 2.02) ** 2 < 0.036:
                    return True
        return False

    H.loft_fuselage(
        "Mi8_MainHull", K8_BL, n_len=144, n_rad=84,
        nx=O8_NX, nt=O8_NT, nb=O8_NB, cf=O8_CF,
        mat_body=mat_hull, mat_glass=mat_glass, glass_fn=mi8_glass,
        parent=fus, cap_ends=True, split_angle=34.0,
    )

    # 3D Structural Window Frames, Mullions, Blister Bubbles, Porthole Rings, Wipers & Pitots
    def _wpt(is_front: bool, sd: float, a: float, b: float) -> Vector:
        if is_front:
            return Vector((sd * a, _front_y(a, b) + 0.008, b))
        return Vector((sd * (_side_x(a, b) + 0.008), a, b))

    for is_front, poly in ((True, front_main), (True, front_brow), (True, front_chin), (False, side_tri)):
        for sd in (-1.0, 1.0):
            pts = [_wpt(is_front, sd, p[0], p[1]) for p in poly]
            pts.append(pts[0])
            H.add_tube(f"Mi8_WinFrame_{is_front}_{sd}_{len(poly)}", pts, 0.024, 6, mat=mat_dark, parent=fus)

    # Outward-bulging side sliding blister canopies + frames
    for sd in (-1.0, 1.0):
        nr, na = 6, 28
        bm_b = bmesh.new()
        rings = []
        for i in range(nr + 1):
            r = i / float(nr)
            ring = []
            for py, pz in _sell(5.80, 2.18, 0.45, 0.41, 4.5, n=na, k=r):
                bulge = 0.16 * math.sqrt(max(0.0, 1.0 - r ** 2.5))
                ring.append(bm_b.verts.new(Vector((sd * (_side_x(py, pz) + bulge), py, pz))))
            rings.append(ring)
        for i in range(nr):
            for j in range(na):
                jn = (j + 1) % na
                v00, v01 = rings[i][j], rings[i][jn]
                v10, v11 = rings[i + 1][j], rings[i + 1][jn]
                if sd > 0:
                    bm_b.faces.new((v00, v10, v01))
                    bm_b.faces.new((v01, v10, v11))
                else:
                    bm_b.faces.new((v00, v01, v10))
                    bm_b.faces.new((v01, v11, v10))
        H.add_mesh_object(f"Mi8_BlisterGlass_{sd}", bm_b, mat=mat_glass, parent=fus, smooth=True, split_angle=0.0)
        rim_pts = [Vector((sd * (_side_x(py, pz) + 0.015), py, pz)) for (py, pz) in side_bli]
        rim_pts.append(rim_pts[0])
        H.add_tube(f"Mi8_BlisterFrame_{sd}", rim_pts, 0.032, 6, mat=mat_dark, parent=fus)

        # Wipers & Nose Pitot Tubes
        wa = _wpt(True, sd, 0.46, 1.84) + Vector((0, 0.03, 0.02))
        wb = _wpt(True, sd, 0.80, 2.12) + Vector((0, 0.03, 0.02))
        H.add_tube(f"Mi8_Wiper_{sd}", [wa, wb], 0.010, 6, mat=mat_dark, parent=fus)
        py_pit = _front_y(0.62, 1.62)
        H.add_cylinder(f"Mi8_Pitot_{sd}", 0.010, 0.018, 0.62, 8, loc=(sd * 0.66, py_pit + 0.22, 1.62), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=fus)

    # 6 Circular Cabin Porthole Frames per side
    for py in PORTS_Y:
        for sd in (-1.0, 1.0):
            px = _side_x(py, 2.02)
            H.add_cylinder(f"Mi8_PortFrame_{sd}_{py:.1f}", 0.215, 0.215, 0.045, 20, loc=(sd * px, py, 2.02), rot=(0, sd * math.pi / 2, 0), mat=mat_dark, parent=fus, cap=False)

    # Left-side sliding cargo door rails, handle & boarding step
    for dz in (2.56, 0.98):
        pts = [Vector((-_side_x(y, dz) - 0.035, y, dz)) for y in (4.55, 3.60, 2.60, 1.60)]
        H.add_tube(f"Mi8_DoorRail_{dz:.2f}", pts, 0.018, 8, mat=mat_steel, parent=fus)
    H.add_box("Mi8_DoorStep", 0.28, 0.44, 0.032, loc=(-1.42, 3.96, 0.72), mat=mat_dark, parent=fus, bevel=0.008)
    for y_st in (3.78, 4.14):
        H.add_tube(f"Mi8_StepBrace_{y_st:.2f}", [(-1.30, y_st, 0.73), (-1.18, y_st, 1.00)], 0.018, 6, mat=mat_steel, parent=fus)

    # 2. TWIN TV3-117 TURBINE COWLING, PZU DUST DOMES, FLARED EXHAUSTS & OIL COOLER
    cowl_st = [
        (-3.15, 0.04, 3.15, 2.95),
        (-2.80, 0.62, 3.55, 2.88),
        (-1.80, 0.92, 3.82, 2.86),
        (0.00,  0.98, 3.92, 2.86),
        (4.00,  0.95, 3.86, 2.86),
        (4.50,  0.78, 3.68, 2.86),
        (4.72,  0.06, 3.25, 3.05),
    ]
    H.loft_fuselage(
        "Mi8_EngineCowl", cowl_st, n_len=56, n_rad=40,
        nx=3.0, nt=2.6, nb=4.8, cf=0.30,
        mat_body=mat_trim, parent=fus, cap_ends=True, split_angle=34.0,
    )
    for sd in (-1.0, 1.0):
        # Circular intake collar + recessed dark throat + mushroom PZU dust-separator dome
        H.add_cylinder(f"Mi8_IntakeCollar_{sd}", 0.29, 0.31, 0.22, 22, loc=(sd * 0.42, 4.60, 3.32), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=fus)
        H.add_cylinder(f"Mi8_IntakeThroat_{sd}", 0.24, 0.24, 0.08, 20, loc=(sd * 0.42, 4.68, 3.32), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=fus)
        H.add_sphere(f"Mi8_PZUDome_{sd}", 0.38, 24, 12, scale=(1.0, 0.68, 1.0), loc=(sd * 0.42, 4.74, 3.32), mat=mat_trim, parent=fus)
        H.add_cylinder(f"Mi8_PZURing_{sd}", 0.39, 0.39, 0.05, 24, loc=(sd * 0.42, 4.72, 3.32), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=fus, cap=False)
        # Flared oval side exhaust duct
        H.add_tube(
            f"Mi8_Exhaust_{sd}",
            [(sd * 0.68, 1.00, 3.28), (sd * 1.00, 1.12, 3.26), (sd * 1.28, 0.88, 3.16), (sd * 1.42, 0.45, 3.04)],
            0.21, 16, mat=mat_soot, parent=fus,
        )
        # Side engine access latches & cooling louvers
        H.add_louver_panel(f"Mi8_EngLouvers_{sd}", 0.28, 0.72, 0.03, 6, loc=(sd * 0.94, 2.55, 3.45), rot=(0, sd * math.pi / 2, 0), mat_frame=mat_trim, mat_dark=mat_dark, parent=fus)
        H.add_louver_panel(f"Mi8_RearLouvers_{sd}", 0.24, 0.56, 0.03, 5, loc=(sd * 0.88, -1.35, 3.38), rot=(0, sd * math.pi / 2, 0), mat_frame=mat_trim, mat_dark=mat_dark, parent=fus)

    # Dorsal transmission/APU fairing & aft oil-cooler fan housing
    H.add_sphere("Mi8_DorsalFairing", 0.68, 22, 10, scale=(0.95, 1.32, 0.45), loc=(0.0, -0.10, 3.86), mat=mat_trim, parent=fus)
    H.add_cylinder("Mi8_CoolerFanRing", 0.38, 0.38, 0.14, 22, loc=(0.0, -2.55, 3.60), rot=(-0.62, 0, 0), mat=mat_steel, parent=fus)
    H.add_cylinder("Mi8_CoolerFanCore", 0.32, 0.32, 0.16, 20, loc=(0.0, -2.56, 3.60), rot=(-0.62, 0, 0), mat=mat_dark, parent=fus)
    H.add_cylinder("Mi8_APUExhaust", 0.09, 0.11, 0.32, 14, loc=(1.04, -1.40, 3.55), rot=(0, math.pi / 2, 0), mat=mat_soot, parent=fus)

    # 3. CONFORMAL EXTERNAL SIDE FUEL PODS + TUBULAR OUTRIGGER WEAPON TRUSSES (mi8.jpg)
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
        pod.location.x = sd * 1.60
        for ys in (0.35, 2.05):
            H.add_cylinder(f"Mi8_PodStrap_{sd}_{ys:.1f}", 0.405, 0.405, 0.045, 24, loc=(sd * 1.60, ys, 1.28), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=fus, cap=False)
            H.add_tube(f"Mi8_PodStrut_{sd}_{ys:.1f}", [(sd * 1.30, ys, 1.50), (sd * 1.22, ys, 1.78)], 0.028, 8, mat=mat_steel, parent=fus)

        # Signature Mi-8MTV-5 tubular outrigger weapon racks above the fuel pods
        H.add_tube(f"Mi8_OutriggerTop_{sd}", [(sd * 1.20, 0.45, 2.06), (sd * 2.48, -0.05, 1.88)], 0.032, 8, mat=mat_steel, parent=fus)
        H.add_tube(f"Mi8_OutriggerBot_{sd}", [(sd * 1.22, -0.35, 1.55), (sd * 2.48, -0.05, 1.88)], 0.028, 8, mat=mat_steel, parent=fus)
        H.add_tube(f"Mi8_OutriggerFwd_{sd}", [(sd * 1.22, 0.85, 1.66), (sd * 2.15, 0.10, 1.88)], 0.026, 8, mat=mat_steel, parent=fus)
        H.add_box(f"Mi8_OutriggerBar_{sd}", 1.18, 0.16, 0.10, loc=(sd * 2.02, -0.02, 1.86), rot=(0, sd * 0.08, 0), mat=mat_trim, parent=fus, bevel=0.01)
        for xp in (1.76, 2.38):
            H.add_wedge(f"Mi8_WeaponPylon_{sd}_{xp:.2f}", 0.09, 0.86, 0.24, taper_x=0.8, taper_z=0.85, loc=(sd * xp, -0.05, 1.72), mat=mat_dark, parent=fus)

    # 4. TAILBOOM, STABILIZER, SWEPT VERTICAL FIN & TAIL GEARBOX
    boom_st = [
        (-10.30, [(0.0, 3.02), (0.24, 2.98), (0.28, 2.74), (0.24, 2.50), (0.0, 2.48)]),
        (-9.90,  [(0.0, 3.00), (0.28, 2.96), (0.31, 2.70), (0.28, 2.44), (0.0, 2.42)]),
        (-3.00,  [(0.0, 3.25), (0.52, 3.16), (0.66, 2.58), (0.52, 1.94), (0.0, 1.90)]),
    ]
    H.loft_faceted("Mi8_TailBoom", boom_st, mat=mat_boom, parent=fus, bevel_width=0.014, split_angle=26.0)
    H.add_tube("Mi8_DriveShaft", [(0.0, -3.10, 3.22), (0.0, -9.90, 3.03)], 0.095, 12, mat=mat_trim, parent=fus)
    H.add_airfoil_fin("Mi8_VertFin", (0.0, -9.45, 2.60), 1.05, (0.0, -10.85, 4.88), 0.62, thickness=0.14, axis='X', mat=mat_trim, parent=fus)
    H.add_airfoil_fin("Mi8_HStab_R", (0.16, -8.55, 2.66), 0.86, (1.45, -8.80, 2.66), 0.60, thickness=0.11, axis='Z', mat=mat_trim, parent=fus)
    H.add_airfoil_fin("Mi8_HStab_L", (-0.16, -8.55, 2.66), 0.86, (-1.45, -8.80, 2.66), 0.60, thickness=0.11, axis='Z', mat=mat_trim, parent=fus)
    H.add_box("Mi8_FinBaseFairing", 0.40, 0.72, 0.46, loc=(0.0, -9.75, 2.85), mat=mat_trim, parent=fus, bevel=0.02)
    H.add_tube("Mi8_TailSkid", [(0.0, -8.85, 2.46), (0.0, -9.40, 1.88), (0.0, -9.90, 1.94), (0.0, -10.12, 2.50)], 0.036, 8, mat=mat_steel, parent=fus)
    for y_ant in (-6.2, -7.4):
        H.add_cylinder(f"Mi8_TailAnt_{y_ant:.1f}", 0.005, 0.010, 0.88, 6, loc=(0.0, y_ant, 3.55), rot=(-0.4, 0, 0), mat=mat_dark, parent=fus)

    # 5. FIXED TRICYCLE LANDING GEAR (Z = 0 ground contact!)
    gear = H.make_empty("LandingGear")
    # Twin-wheel steerable nose gear at y = 3.60, wheel radius = 0.25 -> center z = 0.25
    H.add_oleo_strut("Mi8_NoseOleo", (0.0, 3.60, 1.08), (0.0, 3.60, 0.25), 0.068, mat_trim, mat_chrome, mat_dark, parent=gear)
    H.add_tube("Mi8_NoseDrag", [(0.0, 4.18, 0.74), (0.0, 3.60, 0.48)], 0.036, 8, mat=mat_dark, parent=gear)
    H.add_box("Mi8_NoseAxle", 0.46, 0.10, 0.08, loc=(0.0, 3.60, 0.25), mat=mat_steel, parent=gear)
    for dx in (-0.17, 0.17):
        H.build_wheel(f"Mi8_NoseWheel_{dx}", 0.25, 0.13, (dx, 3.60, 0.25), mat_tire=mat_tire, mat_rim=mat_steel, parent=gear)

    # Wide-track main gear at x = ±2.25, y = -0.65, wheel radius = 0.38 -> center z = 0.38
    for sd in (-1.0, 1.0):
        H.add_oleo_strut(f"Mi8_MainOleo_{sd}", (sd * 1.40, -0.65, 1.95), (sd * 2.15, -0.65, 0.42), 0.078, mat_trim, mat_chrome, mat_dark, parent=gear)
        H.add_tube(f"Mi8_MainVStrutF_{sd}", [(sd * 1.12, -0.05, 0.62), (sd * 2.15, -0.65, 0.40)], 0.052, 10, mat=mat_steel, parent=gear)
        H.add_tube(f"Mi8_MainVStrutR_{sd}", [(sd * 1.12, -1.25, 0.62), (sd * 2.15, -0.65, 0.40)], 0.052, 10, mat=mat_steel, parent=gear)
        H.build_wheel(f"Mi8_MainWheel_{sd}", 0.38, 0.22, (sd * 2.25, -0.65, 0.38), mat_tire=mat_tire, mat_rim=mat_steel, parent=gear)

    # Chin landing light housings (matched to mi8.gd)
    for lx in (-0.40, 0.40):
        H.add_cylinder(f"Mi8_LdgLamp_{lx:.1f}", 0.11, 0.11, 0.08, 16, loc=(lx, 6.32, 0.62), rot=(math.pi / 2 + 0.25, 0, 0), mat=mat_chrome, parent=fus)
        H.add_cylinder(f"Mi8_LdgLens_{lx:.1f}", 0.095, 0.095, 0.02, 16, loc=(lx, 6.36, 0.61), rot=(math.pi / 2 + 0.25, 0, 0), mat=mat_lens, parent=fus)

    # 6. 5-BLADE ARTICULATED MAIN ROTOR (HUB.z = 4.45) & 3-BLADE PORT TAIL ROTOR (TRP = (-0.42, -10.62, 4.60))
    H.build_main_rotor(
        hub_loc=(0.0, 0.0, 4.45), n_blades=5, radius=10.645, chord=0.53,
        hub_r=0.38, mast_h=0.68, mat_metal=mat_steel, mat_dark=mat_dark,
        mat_blade=mat_rotor, tip_color=(0.90, 0.85, 0.20), stripe_color=(0.82, 0.14, 0.10),
    )
    H.build_tail_rotor(
        hub_loc=(-0.42, -10.62, 4.60), n_blades=3, radius=1.954, chord=0.27,
        mat_metal=mat_steel, mat_dark=mat_dark, mat_blade=mat_rotor,
        stripe_color=(0.82, 0.14, 0.10),
    )

    # 7. LIGHT EMPTIES
    H.make_empty("NavLeft", loc=(-1.62, 2.75, 1.28))
    H.make_empty("NavRight", loc=(1.62, 2.75, 1.28))
    H.make_empty("NavTail", loc=(0.0, -10.88, 2.65))
    H.make_empty("StrobeTop", loc=(0.0, -5.00, 3.14))
    H.make_empty("StrobeBot", loc=(0.0, 0.60, 0.46))
    H.make_empty("LandingLight", loc=(0.0, 6.38, 0.70))

    if blend_path is None:
        blend_path = os.path.join(repo_root, "tools", "blender", "blend", "mi8.blend")
    H.triangulate_all()
    tris = sum(len(o.data.polygons) for o in bpy.data.objects if o.type == 'MESH')
    print(f"[build_mi8] Total triangles: {tris}")
    H.save_blend(blend_path)
    H.export_glb(out_path)


if __name__ == "__main__":
    repo_root = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
    build(os.path.join(repo_root, "native", "models", "mi8.glb"))
