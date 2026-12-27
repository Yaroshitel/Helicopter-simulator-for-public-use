"""Builds the Robinson R22 Beta II (CC-AOP) complete Blender 4.2.23 scene, weathered
NumPy PBR textures, non-overlapping Cycles AO bake, and exports native/models/r22.glb.

Run headless:
  blender -b -P tools/blender/build_r22.py
"""

from __future__ import annotations

import math
import os
import sys

import numpy as np

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import bpy

import heli_lib as H
import heli_weathered_tex as W
import r22_exterior as EXT
import r22_cockpit as CK


TEX_DIR = os.path.join(SCRIPT_DIR, "textures", "r22")
BLEND_PATH = os.path.join(SCRIPT_DIR, "blend", "r22.blend")
GLB_PATH = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "..", "native", "models", "r22.glb"))


def _rgb_hex(hex_str: str) -> tuple[float, float, float]:
    h = hex_str.lstrip("#")
    return (int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0)


def _fill_rect(arr: np.ndarray, x0: int, y0: int, x1: int, y1: int, col: tuple[float, ...]) -> None:
    h, w = arr.shape[:2]
    ix0, ix1 = max(0, int(x0)), min(w, int(x1))
    iy0, iy1 = max(0, int(y0)), min(h, int(y1))
    if ix1 > ix0 and iy1 > iy0:
        arr[iy0:iy1, ix0:ix1] = col[:arr.shape[2]]


def _stroke_rect(arr: np.ndarray, x0: int, y0: int, x1: int, y1: int, t: int, col: tuple[float, ...]) -> None:
    _fill_rect(arr, x0, y0, x1, y0 + t, col)
    _fill_rect(arr, x0, y1 - t, x1, y1, col)
    _fill_rect(arr, x0, y0, x0 + t, y1, col)
    _fill_rect(arr, x1 - t, y0, x1, y1, col)


def _fill_circle(arr: np.ndarray, cx: float, cy: float, r: float, col: tuple[float, ...]) -> None:
    h, w = arr.shape[:2]
    x0, x1 = max(0, int(cx - r - 2)), min(w, int(cx + r + 3))
    y0, y1 = max(0, int(cy - r - 2)), min(h, int(cy + r + 3))
    if x1 <= x0 or y1 <= y0:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1]
    m = ((xx - cx) ** 2 + (yy - cy) ** 2) <= (r * r)
    arr[y0:y1, x0:x1][m] = col[:arr.shape[2]]


def _draw_circle_outline(arr: np.ndarray, cx: float, cy: float, r: float, thick: float, col: tuple[float, ...]) -> None:
    h, w = arr.shape[:2]
    x0, x1 = max(0, int(cx - r - thick - 2)), min(w, int(cx + r + thick + 3))
    y0, y1 = max(0, int(cy - r - thick - 2)), min(h, int(cy + r + thick + 3))
    if x1 <= x0 or y1 <= y0:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1]
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    m = (d >= r - thick * 0.5) & (d <= r + thick * 0.5)
    arr[y0:y1, x0:x1][m] = col[:arr.shape[2]]


def _paint_r22_livery(
    alb: np.ndarray, orm: np.ndarray,
    y_min: float, y_max: float, z_min: float, z_max: float,
    is_hull: bool,
) -> None:
    """Applies Robinson R22 Beta II white/navy/crimson/gold cheatlines & registration."""
    h, w = alb.shape[:2]
    navy = np.array(_rgb_hex("#122c56"), dtype=np.float32)
    crim = np.array(_rgb_hex("#aa1a24"), dtype=np.float32)
    gold = np.array(_rgb_hex("#c89b3c"), dtype=np.float32)

    yy, xx = np.mgrid[0:h, 0:w]
    u = xx.astype(np.float32) / max(1, w - 1)
    v = 1.0 - (yy.astype(np.float32) / max(1, h - 1))  # PNG top row -> UV v=1

    is_stbd = v >= 0.50
    tz = np.where(is_stbd, (v - 0.52) / 0.46, (v - 0.02) / 0.46)
    valid = (tz >= 0.0) & (tz <= 1.0)

    if is_hull:
        ty = np.where(is_stbd, u, 1.0 - u)
        y_m = y_min + ty * (y_max - y_min)
        z_m = z_min + tz * (z_max - z_min)
        band_z = np.where(
            y_m > 1.12,
            0.76 + (y_m - 1.12) * 0.24,
            0.72 + 0.09 * np.sin((y_m + 0.30) * 1.15),
        )
        dz = z_m - band_z
        m_navy = valid & (np.abs(dz) < 0.042)
        m_crim = valid & (dz >= 0.042) & (dz < 0.064)
        m_gold = valid & (dz > -0.056) & (dz <= -0.042)
        alb[m_navy] = navy
        alb[m_crim] = crim
        alb[m_gold] = gold
        orm[m_navy | m_crim | m_gold, 1] = 0.24

        # Vector stencil "R22 BETA II" on upper cabin side behind door
        W.draw_vector_text(alb, "R22 BETA II", w * 0.17, h * 0.33, h * 0.036, color=_rgb_hex("#122c56"))
        W.draw_vector_text(alb, "R22 BETA II", w * 0.83, h * 0.83, h * 0.036, color=_rgb_hex("#122c56"))
    else:
        m_navy = valid & (tz >= 0.34) & (tz <= 0.43)
        m_crim = valid & (tz > 0.43) & (tz <= 0.48)
        m_gold = valid & (tz >= 0.315) & (tz < 0.34)
        alb[m_navy] = navy
        alb[m_crim] = crim
        alb[m_gold] = gold
        orm[m_navy | m_crim | m_gold, 1] = 0.24

        # Registration "CC-AOP" cleanly along starboard & port tailboom sides
        W.draw_vector_text(alb, "CC-AOP", w * 0.46, h * 0.22, h * 0.064, color=_rgb_hex("#122c56"))
        W.draw_vector_text(alb, "CC-AOP", w * 0.54, h * 0.72, h * 0.064, color=_rgb_hex("#122c56"))


def _generate_hull_and_trim_textures() -> dict[str, tuple[str, str, str]]:
    os.makedirs(TEX_DIR, exist_ok=True)
    out = {}

    # 1. R22_Hull (2048x1024): Robinson white + navy/crimson stripes + rivets + chipping
    w_h, h_h = 2048, 1024
    alb, h_map, orm = W.make_painted_metal(
        h_h, w_h, base_rgb=(0.91, 0.91, 0.89),
        rough=0.28, metal=0.04, chip_intensity=0.14, grime_intensity=0.08, seed=2201,
    )
    _paint_r22_livery(alb, orm, -0.52, 1.90, 0.40, 1.80, is_hull=True)
    W.apply_panel_seams_and_rivets(
        alb, h_map, orm,
        stations=[0.12, 0.24, 0.38, 0.52, 0.66, 0.80, 0.90],
        stringers=[0.16, 0.32, 0.48, 0.66, 0.82],
        rough_base=0.28, metal_base=0.04, chip_strength=0.18, seam_darken=0.14, rivet_step_px=20, seed=2202,
    )
    yy_h, _ = np.mgrid[0:h_h, 0:w_h]
    v_h = 1.0 - yy_h.astype(np.float32) / max(1, h_h - 1)
    belly_mask = np.clip(1.0 - np.where(v_h >= 0.5, (v_h - 0.52) / 0.16, (v_h - 0.02) / 0.16), 0.0, 1.0)
    W.apply_belly_grime(alb, orm, belly_mask, intensity=0.18, seed=2203)
    nrm = W.height_to_normal(h_map, strength=1.5)
    p_alb = os.path.join(TEX_DIR, "r22_hull_alb.png")
    p_nrm = os.path.join(TEX_DIR, "r22_hull_nrm.png")
    p_orm = os.path.join(TEX_DIR, "r22_hull_orm.png")
    W.write_png(p_alb, alb)
    W.write_png(p_nrm, nrm)
    W.write_png(p_orm, orm)
    out["hull"] = (p_alb, p_nrm, p_orm)

    # 2. R22_Trim (2048x1024): Mast fairing, tailboom, fins with CC-AOP + exhaust soot
    w_t, h_t = 2048, 1024
    alb_t, h_tmap, orm_t = W.make_painted_metal(
        h_t, w_t, base_rgb=(0.90, 0.90, 0.88),
        rough=0.29, metal=0.04, chip_intensity=0.16, grime_intensity=0.10, seed=2211,
    )
    _paint_r22_livery(alb_t, orm_t, -4.90, 0.35, 0.35, 2.40, is_hull=False)
    W.apply_panel_seams_and_rivets(
        alb_t, h_tmap, orm_t,
        stations=[0.10, 0.25, 0.40, 0.55, 0.70, 0.85],
        stringers=[0.18, 0.48, 0.68],
        rough_base=0.29, metal_base=0.04, chip_strength=0.18, seam_darken=0.14, rivet_step_px=18, seed=2212,
    )
    W.apply_exhaust_soot(
        alb_t, orm_t,
        plumes=[(0.86, 0.36, 0.14, 0.06, 0.12, 0.26), (0.14, 0.86, 0.06, 0.14, 0.12, 0.26)],
        seed=2213,
    )
    nrm_t = W.height_to_normal(h_tmap, strength=1.5)
    pt_alb = os.path.join(TEX_DIR, "r22_trim_alb.png")
    pt_nrm = os.path.join(TEX_DIR, "r22_trim_nrm.png")
    pt_orm = os.path.join(TEX_DIR, "r22_trim_orm.png")
    W.write_png(pt_alb, alb_t)
    W.write_png(pt_nrm, nrm_t)
    W.write_png(pt_orm, orm_t)
    out["trim"] = (pt_alb, pt_nrm, pt_orm)
    return out


def _copy_rect_uv(
    dst_alb: np.ndarray, dst_h: np.ndarray, dst_orm: np.ndarray,
    src_alb: np.ndarray, src_h: np.ndarray, src_orm: np.ndarray,
    rect_uv: tuple[float, float, float, float],
) -> None:
    """Copies (H, W, 3) swatch arrays into a UV rectangle (u0, v0, u1, v1) of top-down PNG dst."""
    dh, dw = dst_h.shape
    u0, v0, u1, v1 = rect_uv
    x0 = max(0, int(u0 * dw) - 4)
    x1 = min(dw, int(u1 * dw) + 4)
    # UV v=0 is bottom (y=dh), v=1 is top (y=0)
    y0 = max(0, int((1.0 - v1) * dh) - 4)
    y1 = min(dh, int((1.0 - v0) * dh) + 4)
    th, tw = y1 - y0, x1 - x0
    if th <= 0 or tw <= 0:
        return
    sh, sw = src_h.shape
    sy = np.clip((np.arange(th) * sh) // th, 0, sh - 1)[:, None]
    sx = np.clip((np.arange(tw) * sw) // tw, 0, sw - 1)[None, :]
    dst_alb[y0:y1, x0:x1] = src_alb[sy, sx]
    dst_h[y0:y1, x0:x1] = src_h[sy, sx]
    dst_orm[y0:y1, x0:x1] = src_orm[sy, sx]


def _generate_consolidated_hw_atlas() -> tuple[str, str, str]:
    """1024x512 atlas packing skid/dark/steel/eng/exh hardware textures."""
    w, h = 1024, 512
    alb = np.full((h, w, 3), 0.22, dtype=np.float32)
    h_map = np.full((h, w), 0.50, dtype=np.float32)
    orm = np.zeros((h, w, 3), dtype=np.float32)
    orm[:, :, 0] = 0.95
    orm[:, :, 1] = 0.45
    orm[:, :, 2] = 0.50

    a1, hm1, o1 = W.make_painted_metal(256, 320, base_rgb=(0.68, 0.70, 0.72), rough=0.36, metal=0.80, chip_intensity=0.18, seed=2221)
    _copy_rect_uv(alb, h_map, orm, a1, hm1, o1, EXT.HW_RECTS["skid"])

    a2, hm2, o2 = W.make_anodized_krinkle(256, 320, base_rgb=(0.08, 0.085, 0.095), rough=0.62, metal=0.14, seed=2222)
    _copy_rect_uv(alb, h_map, orm, a2, hm2, o2, EXT.HW_RECTS["dark"])

    a3, hm3, o3 = W.make_painted_metal(256, 320, base_rgb=(0.50, 0.52, 0.55), rough=0.30, metal=0.88, chip_intensity=0.10, seed=2223)
    _copy_rect_uv(alb, h_map, orm, a3, hm3, o3, EXT.HW_RECTS["steel"])

    a4, hm4, o4 = W.make_painted_metal(256, 480, base_rgb=(0.30, 0.32, 0.35), rough=0.44, metal=0.66, grime_intensity=0.28, seed=2224)
    _copy_rect_uv(alb, h_map, orm, a4, hm4, o4, EXT.HW_RECTS["eng"])

    a5, hm5, o5 = W.make_painted_metal(256, 480, base_rgb=(0.44, 0.32, 0.23), rough=0.40, metal=0.82, grime_intensity=0.35, seed=2226)
    W.apply_exhaust_soot(a5, o5, plumes=[(0.5, 0.5, 0.4, 0.4, 0.4, 0.35)], seed=2227)
    _copy_rect_uv(alb, h_map, orm, a5, hm5, o5, EXT.HW_RECTS["exh"])

    nrm = W.height_to_normal(h_map, strength=1.7)
    p_alb = os.path.join(TEX_DIR, "r22_hw_alb.png")
    p_nrm = os.path.join(TEX_DIR, "r22_hw_nrm.png")
    p_orm = os.path.join(TEX_DIR, "r22_hw_orm.png")
    W.write_png(p_alb, alb)
    W.write_png(p_nrm, nrm)
    W.write_png(p_orm, orm)
    return p_alb, p_nrm, p_orm


def _generate_rotor_textures() -> tuple[tuple[str, str, str], tuple[str, str, str]]:
    sz = 512
    ma, mn_h, mo = W.make_rotor_pbr(
        size=sz, base_rgb=(0.14, 0.15, 0.17), le_rgb=(0.46, 0.48, 0.50),
        tip_rgb=(0.94, 0.78, 0.08), stripe_rgb=(0.82, 0.15, 0.11), seed=2231,
    )
    ta, tn_h, to = W.make_rotor_pbr(
        size=sz, base_rgb=(0.16, 0.17, 0.19), le_rgb=(0.46, 0.48, 0.50),
        tip_rgb=(0.95, 0.80, 0.10), stripe_rgb=(0.88, 0.14, 0.14), seed=2232,
    )
    mn = W.height_to_normal(mn_h, strength=1.4)
    tn = W.height_to_normal(tn_h, strength=1.4)

    pm = (os.path.join(TEX_DIR, "r22_mr_alb.png"), os.path.join(TEX_DIR, "r22_mr_nrm.png"), os.path.join(TEX_DIR, "r22_mr_orm.png"))
    pt = (os.path.join(TEX_DIR, "r22_tr_alb.png"), os.path.join(TEX_DIR, "r22_tr_nrm.png"), os.path.join(TEX_DIR, "r22_tr_orm.png"))
    W.write_png(pm[0], ma)
    W.write_png(pm[1], mn)
    W.write_png(pm[2], mo)
    W.write_png(pt[0], ta)
    W.write_png(pt[1], tn)
    W.write_png(pt[2], to)
    return pm, pt


def _generate_cockpit_struct_textures() -> tuple[str, str, str]:
    """2048x1024 atlas matching CK.STRUCT_REGIONS (charcoal, tan, vinyl, quilt, carpet)."""
    w, h = 2048, 1024
    alb = np.full((h, w, 3), 0.16, dtype=np.float32)
    h_map = np.full((h, w), 0.50, dtype=np.float32)
    orm = np.zeros((h, w, 3), dtype=np.float32)
    orm[:, :, 0] = 0.95
    orm[:, :, 1] = 0.72
    orm[:, :, 2] = 0.04

    a_c, h_c, o_c = W.make_anodized_krinkle(512, 1024, base_rgb=(0.11, 0.118, 0.13), rough=0.68, metal=0.06, seed=2241)
    _copy_rect_uv(alb, h_map, orm, a_c, h_c, o_c, CK.STRUCT_REGIONS["charcoal"])

    a_t, h_t, o_t = W.make_anodized_krinkle(512, 1024, base_rgb=(0.56, 0.44, 0.30), rough=0.58, metal=0.0, wear_amount=0.04, seed=2242)
    _copy_rect_uv(alb, h_map, orm, a_t, h_t, o_t, CK.STRUCT_REGIONS["tan"])

    a_v, h_v, o_v = W.make_anodized_krinkle(512, 696, base_rgb=(0.13, 0.14, 0.155), rough=0.64, metal=0.02, seed=2243)
    _copy_rect_uv(alb, h_map, orm, a_v, h_v, o_v, CK.STRUCT_REGIONS["vinyl"])

    a_q, h_q, o_q = W.make_quilted_liner(512, 676, base_rgb=(0.24, 0.25, 0.27), seed=2244)
    _copy_rect_uv(alb, h_map, orm, a_q, h_q, o_q, CK.STRUCT_REGIONS["quilt"])

    a_k, h_k, o_k = W.make_treadplate_grime(512, 676, base_rgb=(0.16, 0.165, 0.18), seed=2245)
    _copy_rect_uv(alb, h_map, orm, a_k, h_k, o_k, CK.STRUCT_REGIONS["carpet"])

    nrm = W.height_to_normal(h_map, strength=2.0)
    p_alb = os.path.join(TEX_DIR, "r22_ck_struct_alb.png")
    p_nrm = os.path.join(TEX_DIR, "r22_ck_struct_nrm.png")
    p_orm = os.path.join(TEX_DIR, "r22_ck_struct_orm.png")
    W.write_png(p_alb, alb)
    W.write_png(p_nrm, nrm)
    W.write_png(p_orm, orm)
    return p_alb, p_nrm, p_orm


def _generate_cockpit_panel_textures() -> tuple[str, str, str, str]:
    """2048x1024 alb + 1024x512 nrm/orm/em matching CK.PANEL_RECTS_PX."""
    W_PX, H_PX = CK.PANEL_ATLAS_W, CK.PANEL_ATLAS_H
    alb, hmap, orm = W.make_anodized_krinkle(
        H_PX, W_PX, base_rgb=(0.115, 0.125, 0.145), rough=0.68, metal=0.14, wear_amount=0.14, seed=2251,
    )
    kr_alb, kr_h, kr_orm = W.make_anodized_krinkle(
        H_PX, W_PX, base_rgb=(0.145, 0.158, 0.182), rough=0.64, metal=0.16, wear_amount=0.10, seed=2252,
    )
    em = np.zeros((H_PX, W_PX, 3), dtype=np.float32)

    stencil = (0.90, 0.90, 0.88)
    dim = (0.72, 0.74, 0.76)
    amber = (0.96, 0.72, 0.34)
    red = (0.88, 0.18, 0.16)

    def make_mapper(key: str, mw: float, mh: float):
        x0, y0, x1, y1 = CK.PANEL_RECTS_PX[key]
        cx, cy = (x0 + x1) * 0.5, (y0 + y1) * 0.5
        sx = (x1 - x0) / mw
        sy = (y1 - y0) / mh

        def p2(xm: float, ym: float) -> tuple[float, float]:
            return (cx + xm * sx, cy - ym * sy)

        def m2px(xm: float, ym: float, wm: float, hm: float) -> tuple[int, int, int, int]:
            px, py = p2(xm, ym)
            return (int(px), int(py), int(px + wm * sx), int(py + hm * sy))

        return p2, m2px, sx, (x0, y0, x1, y1)

    def paint_subplate(r_px: tuple[int, int, int, int]) -> None:
        rx0, ry0, rx1, ry1 = r_px
        sx0, sx1 = max(2, rx0), min(W_PX - 2, rx1)
        sy0, sy1 = max(2, ry0), min(H_PX - 2, ry1)
        alb[sy0:sy1, sx0:sx1] = kr_alb[sy0:sy1, sx0:sx1]
        hmap[sy0:sy1, sx0:sx1] = kr_h[sy0:sy1, sx0:sx1]
        orm[sy0:sy1, sx0:sx1] = kr_orm[sy0:sy1, sx0:sx1]
        _stroke_rect(alb, sx0, sy0, sx1, sy1, 2, (0.28, 0.30, 0.34))

    # A. Front panel (0.48 x 0.34)
    p2, m2px, sx, f_rect = make_mapper("front", 0.48, 0.34)
    _stroke_rect(alb, f_rect[0] + 6, f_rect[1] + 6, f_rect[2] - 6, f_rect[3] - 6, 3, (0.26, 0.28, 0.32))
    paint_subplate(m2px(-0.222, -0.088, 0.444, 0.068))
    sw_labels = [
        ("CLUTCH", -0.200, True), ("BATT", -0.156, False), ("ALT", -0.112, False),
        ("AVION", -0.068, False), ("GOV", -0.024, False), ("STRB", 0.020, False),
        ("NAV", 0.064, False), ("LDG", 0.108, False), ("DOME", 0.152, False),
    ]
    for lbl, sx_m, guarded in sw_labels:
        px, py = p2(sx_m, -0.118)
        bw = (0.030 if guarded else 0.024) * sx
        bh = 0.038 * sx
        _fill_rect(alb, int(px - bw * 0.5), int(py - bh * 0.5), int(px + bw * 0.5), int(py + bh * 0.5), (0.05, 0.06, 0.07))
        _stroke_rect(alb, int(px - bw * 0.5), int(py - bh * 0.5), int(px + bw * 0.5), int(py + bh * 0.5), 2, red if guarded else (0.36, 0.40, 0.44))
        W.draw_vector_text(alb, lbl, px, py - bh * 0.65, 11.0, color=red if guarded else stencil, em_img=em)
    kx, ky = p2(0.204, -0.114)
    _draw_circle_outline(alb, kx, ky, 0.018 * sx, 3.0, amber)
    W.draw_vector_text(alb, "MAG", kx, ky - 0.026 * sx, 11.0, color=amber, em_img=em)

    # B. Pedestal (0.24 x 0.34)
    p2p, m2p, sxp, p_rect = make_mapper("pedestal", 0.24, 0.34)
    _stroke_rect(alb, p_rect[0] + 5, p_rect[1] + 5, p_rect[2] - 5, p_rect[3] - 5, 3, (0.26, 0.28, 0.32))
    paint_subplate(m2p(-0.106, -0.072, 0.212, 0.092))
    for lx, ly, txt, col in [
        (-0.062, -0.078, "MIXTURE", red),
        (0.062, -0.078, "CARB HEAT", amber),
        (-0.062, -0.122, "FUEL ON", stencil),
        (0.062, -0.122, "R-BRAKE", amber),
    ]:
        px, py = p2p(lx, ly)
        W.draw_vector_text(alb, txt, px, py, 12.0, color=col, em_img=em)

    # C. CB bank (0.22 x 0.10)
    p2c, _, _, c_rect = make_mapper("cb_bank", 0.22, 0.10)
    paint_subplate(c_rect)
    W.draw_vector_text(alb, "CIRCUIT BREAKERS", *p2c(0.0, 0.038), 14.0, color=amber)
    W.draw_vector_text(alb, "INST  AVION  GOV  ENG  HORN", *p2c(0.0, 0.014), 10.0, color=dim)
    W.draw_vector_text(alb, "NAV   STRB   LDG  CLK  TACH", *p2c(0.0, -0.038), 10.0, color=dim)

    # D. Placards
    for key, pw, ph, bg, title, line2, fg in [
        ("placard_lim", 0.22, 0.042, (0.09, 0.11, 0.15), "ROBINSON R22 BETA II", "VNE 102 KT  SOLO FROM RIGHT", stencil),
        ("placard_rear", 0.22, 0.042, (0.11, 0.12, 0.14), "CHK CLUTCH LIGHT", "DISENGAGE ENG > 8 SEC", amber),
        ("placard_caut", 0.22, 0.042, (0.44, 0.09, 0.09), "CAUTION: LOW RPM", "LOWER COLLECTIVE IMMEDIATELY", stencil),
    ]:
        p2pl, _, _, pl_rect = make_mapper(key, pw, ph)
        _fill_rect(alb, pl_rect[0] + 4, pl_rect[1] + 4, pl_rect[2] - 4, pl_rect[3] - 4, bg)
        _stroke_rect(alb, pl_rect[0] + 4, pl_rect[1] + 4, pl_rect[2] - 4, pl_rect[3] - 4, 2, (0.65, 0.68, 0.72))
        W.draw_vector_text(alb, title, *p2pl(0.0, 0.008), 18.0, color=fg)
        W.draw_vector_text(alb, line2, *p2pl(0.0, -0.010), 14.0, color=stencil)

    nrm = W.height_to_normal(hmap, strength=1.5)
    nrm_s = W.downsample_mean(nrm, factor=2)
    orm_s = W.downsample_mean(orm, factor=2)
    em_s = W.downsample_mean(em, factor=2)

    p_alb = os.path.join(TEX_DIR, "r22_panels_alb.png")
    p_nrm = os.path.join(TEX_DIR, "r22_panels_nrm.png")
    p_orm = os.path.join(TEX_DIR, "r22_panels_orm.png")
    p_em = os.path.join(TEX_DIR, "r22_panels_em.png")
    W.write_png(p_alb, alb)
    W.write_png(p_nrm, nrm_s)
    W.write_png(p_orm, orm_s)
    W.write_png(p_em, em_s)
    return p_alb, p_nrm, p_orm, p_em


# ---------------------------------------------------------------------------
# MATERIALS & SCENE ASSEMBLY
# ---------------------------------------------------------------------------

def _build_materials() -> dict[str, bpy.types.Material]:
    ht = _generate_hull_and_trim_textures()
    hw_t = _generate_consolidated_hw_atlas()
    mr_t, tr_t = _generate_rotor_textures()
    st_t = _generate_cockpit_struct_textures()
    pn_t = _generate_cockpit_panel_textures()

    mat_hull = H.make_pbr_mat("R22_Hull", *ht["hull"], metallic_scale=1.0, roughness_scale=1.0, clearcoat=0.35, coat_rough=0.14)
    mat_trim = H.make_pbr_mat("R22_Trim", *ht["trim"], metallic_scale=1.0, roughness_scale=1.0, clearcoat=0.30, coat_rough=0.16)
    mat_hw = H.make_pbr_mat("R22_Hardware", *hw_t, metallic_scale=1.0, roughness_scale=1.0)
    mat_struct = H.make_pbr_mat("R22_CockpitStruct", *st_t, metallic_scale=1.0, roughness_scale=1.0)
    mat_mrotor = H.make_pbr_mat("R22_MainRotor", *mr_t, metallic_scale=1.0, roughness_scale=1.0)
    mat_trotor = H.make_pbr_mat("R22_TailRotor", *tr_t, metallic_scale=1.0, roughness_scale=1.0)
    mat_panels = H.make_pbr_mat(
        "R22_CockpitPanels", pn_t[0], pn_t[1], pn_t[2],
        emission_path=pn_t[3], emission_strength=0.0, metallic_scale=1.0, roughness_scale=1.0,
    )

    mat_glass = H.make_mat("R22_CanopyGlass", (0.76, 0.88, 0.96, 1.0), metallic=0.0, roughness=0.04, alpha=0.14, coat=1.0)
    mat_gauge_glass = H.make_mat("R22_GaugeGlass", (0.80, 0.90, 0.98, 1.0), metallic=0.0, roughness=0.03, alpha=0.10, coat=1.0)
    mat_visor_smoke = H.make_mat("R22_SunVisorSmoke", (0.04, 0.14, 0.09, 1.0), metallic=0.0, roughness=0.06, alpha=0.44, coat=1.0)

    mat_dark = H.make_mat("R22_DarkMetal", (0.09, 0.095, 0.105, 1.0), metallic=0.45, roughness=0.52)
    mat_steel = H.make_mat("R22_Steel", (0.58, 0.60, 0.64, 1.0), metallic=0.88, roughness=0.28)
    mat_chrome = H.make_mat("R22_Chrome", (0.84, 0.86, 0.88, 1.0), metallic=0.96, roughness=0.14)
    mat_red = H.make_mat("R22_SafetyRed", (0.76, 0.11, 0.10, 1.0), metallic=0.10, roughness=0.36)
    mat_yellow = H.make_mat("R22_WarningYellow", (0.90, 0.72, 0.08, 1.0), metallic=0.10, roughness=0.38)
    mat_white = H.make_mat("R22_EngravedWhite", (0.88, 0.88, 0.86, 1.0), metallic=0.0, roughness=0.45)
    mat_brass = H.make_mat("R22_Brass", (0.74, 0.56, 0.24, 1.0), metallic=0.85, roughness=0.32)

    return {
        "hull": mat_hull,
        "trim": mat_trim,
        "hw": mat_hw,
        "struct": mat_struct,
        "mrotor": mat_mrotor,
        "trotor": mat_trotor,
        "panels": mat_panels,
        "glass": mat_glass,
        "gauge_glass": mat_gauge_glass,
        "visor_smoke": mat_visor_smoke,
        "dark": mat_dark,
        "steel": mat_steel,
        "chrome": mat_chrome,
        "red": mat_red,
        "yellow": mat_yellow,
        "white": mat_white,
        "brass": mat_brass,
    }


def _print_telemetry(glb_path: str) -> None:
    meshes = [o for o in bpy.data.objects if o.type == 'MESH']
    total_tris = sum(sum(max(1, len(p.vertices) - 2) for p in o.data.polygons) for o in meshes)
    mats = set()
    for o in meshes:
        for slot in o.material_slots:
            if slot.material is not None:
                mats.add(slot.material.name)

    imgs = {}
    for m in mats:
        mat = bpy.data.materials.get(m)
        if not mat or not mat.use_nodes:
            continue
        for nd in mat.node_tree.nodes:
            if nd.type == 'TEX_IMAGE' and nd.image is not None:
                img = nd.image
                imgs[img.name] = (img.size[0], img.size[1])

    raw_texels = sum(w * h for w, h in imgs.values())
    vram_mb = raw_texels * 4.0 * 1.333 / (1024.0 * 1024.0)
    size_mib = os.path.getsize(glb_path) / (1024.0 * 1024.0)
    print(f"[R22 TELEMETRY] GLB: {size_mib:.2f} MiB (<=35.0)")
    print(f"[R22 TELEMETRY] Meshes: {len(meshes)} (<=220), Tris: {total_tris} ([25000, 120000]), UniqueMats: {len(mats)} (<=22)")
    print(f"[R22 TELEMETRY] RawTexels: {raw_texels / 1e6:.2f}M (<=32.0M), EstRGBA8+Mip VRAM: {vram_mb:.2f} MB (<=180.0)")


def main() -> None:
    H.reset_scene()
    mats = _build_materials()

    ext_res = EXT.build_r22_exterior(mats)
    ck_res = CK.build_r22_cockpit(mats)

    H.triangulate_all()

    # Non-overlapping AO bake (MainHull isolated from R22_InteriorHull!)
    ao_jobs = [
        {
            "name": "R22_Hull_AO",
            "objects": ext_res["hull_objs"],
            "material": mats["hull"],
            "alb_path": os.path.join(TEX_DIR, "r22_hull_alb.png"),
            "orm_path": os.path.join(TEX_DIR, "r22_hull_orm.png"),
            "width": 1024,
            "height": 512,
            "crevice_strength": 0.42,
            "require_non_overlapping": True,
        },
        {
            "name": "R22_Struct_AO",
            "objects": ck_res["struct_objs"],
            "material": mats["struct"],
            "alb_path": os.path.join(TEX_DIR, "r22_ck_struct_alb.png"),
            "orm_path": os.path.join(TEX_DIR, "r22_ck_struct_orm.png"),
            "width": 1024,
            "height": 512,
            "crevice_strength": 0.48,
            "require_non_overlapping": True,
        },
        {
            "name": "R22_Panels_AO",
            "objects": ck_res["panel_objs"],
            "material": mats["panels"],
            "alb_path": os.path.join(TEX_DIR, "r22_panels_alb.png"),
            "orm_path": os.path.join(TEX_DIR, "r22_panels_orm.png"),
            "width": 1024,
            "height": 512,
            "crevice_strength": 0.32,
            "require_non_overlapping": False,
        },
    ]
    W.run_safe_ao_bake(ao_jobs, samples=16, distance=0.65)

    H.save_blend(BLEND_PATH)
    H.export_glb(GLB_PATH)
    _print_telemetry(GLB_PATH)


if __name__ == "__main__":
    main()
