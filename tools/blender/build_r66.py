"""Builds the weathered PBR Robinson R66 Turbine (RA-06360) .blend and .glb in Blender 4.2.23 LTS.

Uses heli_weathered_tex.py for pure-NumPy weathered PBR maps + safe Cycles AO baking
on isolated non-overlapping UV maps, r66_exterior.py for Boolean window cutouts,
opaque InteriorHull, FrameJambs, RR300 exhaust, 3 dorsal antennas, and teal-strut skids,
and r66_cockpit.py for the 5-seat tan saddle-leather interior & Garmin G500H TXi cockpit.
"""

from __future__ import annotations

import math
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import bpy
import numpy as np

import heli_lib as H
import heli_weathered_tex as W
import r66_cockpit as CK
import r66_exterior as EXT


# ---------------------------------------------------------------------------
# PURE-NUMPY R66 PBR TEXTURE GENERATION
# ---------------------------------------------------------------------------

def _fill_circle(arr: np.ndarray, cx: float, cy: float, r: float, col: tuple[float, float, float]) -> None:
    h, w = arr.shape[:2]
    x0, x1 = max(0, int(cx - r - 2)), min(w, int(cx + r + 3))
    y0, y1 = max(0, int(cy - r - 2)), min(h, int(cy + r + 3))
    if x1 <= x0 or y1 <= y0:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1]
    m = (xx - cx) ** 2 + (yy - cy) ** 2 <= r * r
    arr[y0:y1, x0:x1, :3][m] = col


def _fill_rect(arr: np.ndarray, x0: int, y0: int, x1: int, y1: int, col: tuple[float, float, float]) -> None:
    h, w = arr.shape[:2]
    cx0, cx1 = max(0, int(x0)), min(w, int(x1))
    cy0, cy1 = max(0, int(y0)), min(h, int(y1))
    if cx1 > cx0 and cy1 > cy0:
        arr[cy0:cy1, cx0:cx1, :3] = col


def _stroke_rect(arr: np.ndarray, x0: int, y0: int, x1: int, y1: int, thick: int, col: tuple[float, float, float]) -> None:
    t = max(1, int(thick))
    _fill_rect(arr, x0, y0, x1, y0 + t, col)
    _fill_rect(arr, x0, y1 - t, x1, y1, col)
    _fill_rect(arr, x0, y0, x0 + t, y1, col)
    _fill_rect(arr, x1 - t, y0, x1, y1, col)


def _generate_r66_hull_pbr(tex_dir: str) -> tuple[str, str, str]:
    """2048x1024 non-overlapping PBR atlas for R66_MainHull (port/stbd flanks + roof/belly)."""
    W_PX, H_PX = 2048, 1024
    y_min, y_max = -1.52, 2.52
    z_min, z_max = 0.50, 2.26

    teal_rgb = (0.075, 0.29, 0.43)
    silver_rgb = (0.91, 0.93, 0.94)

    img = np.ones((H_PX, W_PX, 3), dtype=np.float32)
    for c in range(3):
        img[:, :, c] = teal_rgb[c]
    hmap = np.full((H_PX, W_PX), 0.50, dtype=np.float32)
    orm = np.ones((H_PX, W_PX, 3), dtype=np.float32)

    yy, xx = np.mgrid[0:H_PX, 0:W_PX]
    u = xx / float(W_PX - 1)
    v_uv = 1.0 - yy / float(H_PX - 1)

    in_flank = (v_uv >= 0.27)
    is_stbd = (u >= 0.50)
    ty = np.where(is_stbd, (u - 0.51) / 0.47, 1.0 - (u - 0.02) / 0.47)
    tz = (v_uv - 0.28) / 0.68
    y_m = y_min + np.clip(ty, 0.0, 1.0) * (y_max - y_min)
    z_m = z_min + np.clip(tz, 0.0, 1.0) * (z_max - z_min)

    # Twin white/silver cheat-line stripes sweeping cleanly from nose to aft baggage bay
    aft_lift = np.clip((-0.20 - y_m) / 1.35, 0.0, 1.0) ** 1.2 * 0.30
    nose_drop = np.clip((y_m - 1.60) / 0.90, 0.0, 1.0) * 0.06
    z_st1 = 1.04 + aft_lift - nose_drop
    z_st2 = z_st1 - 0.048
    stripe_main = in_flank & (np.abs(z_m - z_st1) < 0.022) & (y_m >= -1.50) & (y_m <= 2.48)
    stripe_thin = in_flank & (np.abs(z_m - z_st2) < 0.008) & (y_m >= -1.50) & (y_m <= 2.48)
    for c in range(3):
        img[:, :, c] = np.where(stripe_main | stripe_thin, silver_rgb[c], img[:, :, c])

    # Circular white crest emblem on aft baggage bay flank (y=-0.78, z=1.12)
    d_crest = np.sqrt((y_m + 0.78) ** 2 + (z_m - 1.12) ** 2)
    crest_ring = in_flank & (d_crest < 0.13)
    crest_inner = in_flank & (d_crest < 0.11) & (d_crest > 0.085)
    for c in range(3):
        img[:, :, c] = np.where(crest_ring, 0.92, img[:, :, c])
        img[:, :, c] = np.where(crest_inner, 0.06, img[:, :, c])

    # Aerospace skin weathering (seams, flush rivets, hatches, subtle chipping)
    W.apply_panel_seams_and_rivets(
        img, hmap, orm,
        stations=[0.08, 0.16, 0.24, 0.34, 0.44, 0.56, 0.66, 0.76, 0.85, 0.93],
        stringers=[0.12, 0.24, 0.38, 0.52, 0.66, 0.80, 0.91],
        hatches=[(0.18, 0.46, 0.04, 0.045), (0.78, 0.46, 0.04, 0.045)],
        rough_base=0.18, metal_base=0.28, chip_strength=0.18, seam_darken=0.14, seed=6601,
    )
    W.apply_belly_grime(
        img, orm,
        np.where(v_uv < 0.25, 0.65, 0.0).astype(np.float32),
        dust_color=(0.32, 0.33, 0.31), intensity=0.14, seed=6602,
    )

    # Crisp 'R66 / TURBINE' cabin badge on port & stbd flanks
    for side in ("port", "stbd"):
        u0, u1 = (0.51, 0.98) if side == "stbd" else (0.02, 0.49)
        for txt_s, zc, h_m in (("R66", 1.70, 0.115), ("TURBINE", 1.57, 0.055)):
            ty_c = (-0.42 - y_min) / (y_max - y_min)
            tu_c = ty_c if side == "stbd" else (1.0 - ty_c)
            u_c = u0 + tu_c * (u1 - u0)
            v_c = 0.28 + ((zc - z_min) / (z_max - z_min)) * 0.68
            cx_px = u_c * (W_PX - 1)
            cy_px = (1.0 - v_c) * (H_PX - 1)
            h_px = h_m * (0.68 * (H_PX - 1) / (z_max - z_min))
            W.draw_vector_text(img, txt_s, cx_px, cy_px, h_px, color=silver_rgb, aspect_x=0.72, stroke_frac=0.13)

    return (
        W.write_png(os.path.join(tex_dir, "r66_hull_alb.png"), img),
        W.write_png(os.path.join(tex_dir, "r66_hull_nrm.png"), W.height_to_normal(hmap, strength=2.0)),
        W.write_png(os.path.join(tex_dir, "r66_hull_orm.png"), orm),
    )


def _generate_r66_trim_pbr(tex_dir: str) -> tuple[str, str, str]:
    """1024x1024 non-overlapping PBR atlas for R66_TailMast (tailboom, fins, mast cowl, HStab)."""
    W_PX, H_PX = 1024, 1024
    y_min, y_max = -6.60, 0.60
    z_min, z_max = 0.95, 3.08

    teal_rgb = (0.075, 0.29, 0.43)
    silver_rgb = (0.91, 0.93, 0.94)

    img = np.ones((H_PX, W_PX, 3), dtype=np.float32)
    for c in range(3):
        img[:, :, c] = teal_rgb[c]
    hmap = np.full((H_PX, W_PX), 0.50, dtype=np.float32)
    orm = np.ones((H_PX, W_PX, 3), dtype=np.float32)

    yy, xx = np.mgrid[0:H_PX, 0:W_PX]
    u = xx / float(W_PX - 1)
    v_uv = 1.0 - yy / float(H_PX - 1)
    in_side = (v_uv >= 0.50)
    is_stbd = (u >= 0.50)
    ty = np.where(is_stbd, (u - 0.51) / 0.47, 1.0 - (u - 0.02) / 0.47)
    tz = (v_uv - 0.52) / 0.46
    y_m = y_min + np.clip(ty, 0.0, 1.0) * (y_max - y_min)
    z_m = z_min + np.clip(tz, 0.0, 1.0) * (z_max - z_min)

    # Russian tricolor flag on upper vertical fin (y=-6.22..-5.88, z=2.12..2.33)
    fx = in_side & (y_m >= -6.22) & (y_m <= -5.88)
    f_w = fx & (z_m >= 2.26) & (z_m <= 2.33)
    f_b = fx & (z_m >= 2.19) & (z_m < 2.26)
    f_r = fx & (z_m >= 2.12) & (z_m < 2.19)
    for c, val in enumerate((0.94, 0.94, 0.93)):
        img[:, :, c] = np.where(f_w, val, img[:, :, c])
    for c, val in enumerate((0.08, 0.24, 0.68)):
        img[:, :, c] = np.where(f_b, val, img[:, :, c])
    for c, val in enumerate((0.82, 0.12, 0.12)):
        img[:, :, c] = np.where(f_r, val, img[:, :, c])

    W.apply_panel_seams_and_rivets(
        img, hmap, orm,
        stations=[0.12, 0.26, 0.40, 0.54, 0.68, 0.82],
        stringers=[0.14, 0.30, 0.58, 0.74, 0.88],
        rough_base=0.20, metal_base=0.26, chip_strength=0.16, seam_darken=0.14, seed=6610,
    )

    # RR300 rear exhaust soot darkening on tailboom root (y≈-1.45..-2.2, z≈1.78..2.02)
    turb = W.fbm2d(H_PX, W_PX, base_freq=18, octaves=3, seed=6611)
    soot = np.where(in_side, np.exp(-((y_m + 1.65) / 0.48) ** 2) * np.exp(-((z_m - 1.88) / 0.18) ** 2) * 0.34 * (0.7 + 0.4 * turb), 0.0)
    img[:, :, :3] *= (1.0 - soot[:, :, None])
    orm[:, :, 1] = np.clip(orm[:, :, 1] + soot * 0.72, 0.12, 0.96)

    # Crisp 'RA-06360' tailboom registration on both sides
    for side in ("port", "stbd"):
        u0, u1 = (0.51, 0.98) if side == "stbd" else (0.02, 0.49)
        ty_c = (-3.55 - y_min) / (y_max - y_min)
        tu_c = ty_c if side == "stbd" else (1.0 - ty_c)
        u_c = u0 + tu_c * (u1 - u0)
        v_c = 0.52 + ((1.74 - z_min) / (z_max - z_min)) * 0.46
        cx_px = u_c * (W_PX - 1)
        cy_px = (1.0 - v_c) * (H_PX - 1)
        h_px = 0.21 * (0.46 * (H_PX - 1) / (z_max - z_min))
        W.draw_vector_text(img, "RA-06360", cx_px, cy_px, h_px, color=silver_rgb, aspect_x=0.68, stroke_frac=0.13)

    return (
        W.write_png(os.path.join(tex_dir, "r66_trim_alb.png"), img),
        W.write_png(os.path.join(tex_dir, "r66_trim_nrm.png"), W.height_to_normal(hmap, strength=2.0)),
        W.write_png(os.path.join(tex_dir, "r66_trim_orm.png"), orm),
    )


def _generate_r66_hw_pbr(tex_dir: str) -> tuple[str, str, str]:
    """1024x512 consolidated hardware atlas (teal struts, skid runners, RR300 exhaust, striped stinger)."""
    W_PX, H_PX = 1024, 512
    alb = np.zeros((H_PX, W_PX, 3), dtype=np.float32)
    hmap = np.full((H_PX, W_PX), 0.50, dtype=np.float32)
    orm = np.ones((H_PX, W_PX, 3), dtype=np.float32)

    hw, hh = W_PX // 2, H_PX // 2
    # Bottom-left (v in [0, 0.5], y_px in [256, 512]): Teal Struts
    a, hm, om = W.make_painted_metal(hh, hw, base_rgb=(0.075, 0.29, 0.43), rough=0.22, metal=0.28, chip_intensity=0.18, grime_intensity=0.10, seed=6621)
    alb[hh:, :hw], hmap[hh:, :hw], orm[hh:, :hw] = a, hm, om

    # Bottom-right (v in [0, 0.5], x_px in [512, 1024]): Dark Skid Runners
    a, hm, om = W.make_painted_metal(hh, hw, base_rgb=(0.12, 0.13, 0.15), rough=0.42, metal=0.35, chip_intensity=0.35, grime_intensity=0.22, seed=6622)
    alb[hh:, hw:], hmap[hh:, hw:], orm[hh:, hw:] = a, hm, om

    # Top-left (v in [0.5, 1.0], x_px in [0, 512]): RR300 Brushed Titanium/Steel Exhaust
    a, hm, om = W.make_painted_metal(hh, hw, base_rgb=(0.54, 0.51, 0.48), rough=0.32, metal=0.84, chip_intensity=0.10, grime_intensity=0.24, seed=6623)
    alb[:hh, :hw], hmap[:hh, :hw], orm[:hh, :hw] = a, hm, om

    # Top-right (v in [0.5, 1.0], x_px in [512, 1024]): Red/White Striped Tailguard Stinger
    grain = W.fbm2d(hh, hw, base_freq=16, octaves=3, seed=6624)
    _, xx = np.mgrid[0:hh, 0:hw]
    red = ((xx / float(hw) * 10.0) % 1.0) < 0.5
    stg = np.ones((hh, hw, 3), dtype=np.float32)
    stg[:, :, 0] = np.where(red, 0.84, 0.94) + (grain - 0.5) * 0.03
    stg[:, :, 1] = np.where(red, 0.10, 0.94) + (grain - 0.5) * 0.03
    stg[:, :, 2] = np.where(red, 0.09, 0.92) + (grain - 0.5) * 0.03
    alb[:hh, hw:] = np.clip(stg, 0.0, 1.0)
    orm[:hh, hw:, 0] = 0.95
    orm[:hh, hw:, 1] = 0.28
    orm[:hh, hw:, 2] = 0.15

    return (
        W.write_png(os.path.join(tex_dir, "r66_hw_alb.png"), alb),
        W.write_png(os.path.join(tex_dir, "r66_hw_nrm.png"), W.height_to_normal(hmap, strength=1.8)),
        W.write_png(os.path.join(tex_dir, "r66_hw_orm.png"), orm),
    )


def _generate_r66_rotor_pbr(tex_dir: str):
    """Main (1024x256) and black/white striped Tail (512x256) rotor PBR maps."""
    mr_alb, mr_h, mr_orm = W.make_rotor_pbr(
        512, base_rgb=(0.20, 0.21, 0.23), le_rgb=(0.50, 0.52, 0.55),
        tip_rgb=(0.94, 0.94, 0.92), stripe_rgb=(0.92, 0.42, 0.06), seed=6631,
    )
    mr_paths = (
        W.write_png(os.path.join(tex_dir, "r66_mrotor_alb.png"), mr_alb),
        W.write_png(os.path.join(tex_dir, "r66_mrotor_nrm.png"), W.height_to_normal(mr_h, strength=1.8)),
        W.write_png(os.path.join(tex_dir, "r66_mrotor_orm.png"), mr_orm),
    )

    h, w = 256, 512
    grain = W.fbm2d(h, w, base_freq=18, octaves=3, seed=6632)
    yy, xx = np.mgrid[0:h, 0:w]
    stripe_phase = (((xx / float(w)) * 5.0 + (yy / float(h)) * 0.35) % 1.0) < 0.5
    tr_alb = np.ones((h, w, 3), dtype=np.float32)
    for c in range(3):
        tr_alb[:, :, c] = np.where(stripe_phase, 0.92, 0.08) + (grain - 0.5) * 0.03
    tr_alb[:, :int(w * 0.16), :] = (0.14, 0.15, 0.16)
    tr_h = 0.50 + (grain - 0.5) * 0.08
    tr_orm = np.ones((h, w, 3), dtype=np.float32)
    tr_orm[:, :, 0] = 0.96
    tr_orm[:, :, 1] = 0.28 + (grain - 0.5) * 0.06
    tr_orm[:, :, 2] = 0.10
    tr_paths = (
        W.write_png(os.path.join(tex_dir, "r66_trotor_alb.png"), np.clip(tr_alb, 0, 1)),
        W.write_png(os.path.join(tex_dir, "r66_trotor_nrm.png"), W.height_to_normal(tr_h, strength=1.6)),
        W.write_png(os.path.join(tex_dir, "r66_trotor_orm.png"), tr_orm),
    )
    return mr_paths, tr_paths


def _generate_cockpit_struct_textures(tex_dir: str) -> tuple[str, str, str]:
    """2048x1024 interior/cockpit structural atlas (tan saddle leather, charcoal, vinyl, carpet, quilt, liner)."""
    W_PX, H_PX = 2048, 1024
    alb = np.zeros((H_PX, W_PX, 3), dtype=np.float32)
    hmap = np.full((H_PX, W_PX), 0.50, dtype=np.float32)
    orm = np.ones((H_PX, W_PX, 3), dtype=np.float32)

    def reg_slice(key: str):
        u0, v0, u1, v1 = CK.STRUCT_REGIONS[key]
        x0, x1 = int(round(u0 * W_PX)), int(round(u1 * W_PX))
        y0, y1 = int(round((1.0 - v1) * H_PX)), int(round((1.0 - v0) * H_PX))
        return slice(y0, y1), slice(x0, x1), y1 - y0, x1 - x0

    # Charcoal frame / jambs / console housing
    sy, sx, rh, rw = reg_slice("charcoal")
    a, hm, om = W.make_painted_metal(
        rh, rw, base_rgb=(0.118, 0.133, 0.157), dark_rgb=(0.082, 0.092, 0.110),
        rough=0.56, metal=0.18, chip_intensity=0.22, grime_intensity=0.12, seed=6641,
    )
    alb[sy, sx], hmap[sy, sx], orm[sy, sx] = a, hm, om

    # Warm Tan Saddle Leather (R66 5-seat signature!)
    sy, sx, rh, rw = reg_slice("leather")
    a, hm, om = W.make_painted_metal(
        rh, rw, base_rgb=(0.54, 0.35, 0.20), dark_rgb=(0.39, 0.24, 0.13),
        rough=0.52, metal=0.02, chip_intensity=0.0, grime_intensity=0.10, seed=6642,
    )
    alb[sy, sx], hmap[sy, sx], orm[sy, sx] = a, hm, om

    # Padded Dark Vinyl (glare shield, boots, sills)
    sy, sx, rh, rw = reg_slice("vinyl")
    a, hm, om = W.make_painted_metal(
        rh, rw, base_rgb=(0.115, 0.125, 0.145), dark_rgb=(0.075, 0.082, 0.096),
        rough=0.72, metal=0.04, chip_intensity=0.0, grime_intensity=0.10, seed=6643,
    )
    alb[sy, sx], hmap[sy, sx], orm[sy, sx] = a, hm, om

    # Charcoal Woven Carpet
    sy, sx, rh, rw = reg_slice("carpet")
    a, hm, om = W.make_quilted_liner(rh, rw, base_rgb=(0.135, 0.145, 0.160), diamond_freq=18, grime_intensity=0.14, seed=6644)
    alb[sy, sx], hmap[sy, sx], orm[sy, sx] = a, hm, om

    # Aft Turbine Firewall Acoustic Quilt
    sy, sx, rh, rw = reg_slice("quilt")
    a, hm, om = W.make_quilted_liner(rh, rw, base_rgb=(0.24, 0.25, 0.26), diamond_freq=10, grime_intensity=0.15, seed=6645)
    alb[sy, sx], hmap[sy, sx], orm[sy, sx] = a, hm, om

    # Warm Slate-Cream Acoustic Cabin Liner / Ceiling Soffit (InteriorHull)
    sy, sx, rh, rw = reg_slice("liner")
    a, hm, om = W.make_quilted_liner(rh, rw, base_rgb=(0.36, 0.35, 0.33), diamond_freq=14, grime_intensity=0.10, seed=6646)
    alb[sy, sx], hmap[sy, sx], orm[sy, sx] = a, hm, om

    return (
        W.write_png(os.path.join(tex_dir, "r66_cockpit_struct_alb.png"), alb),
        W.write_png(os.path.join(tex_dir, "r66_cockpit_struct_nrm.png"), W.height_to_normal(hmap, strength=2.0)),
        W.write_png(os.path.join(tex_dir, "r66_cockpit_struct_orm.png"), orm),
    )


def _generate_cockpit_panel_atlas(tex_dir: str) -> tuple[str, str, str, str]:
    """2048x1024 panel atlas (nrm/orm/em downsampled 2x to 1024x512 for lean VRAM)."""
    W_PX, H_PX = CK.PANEL_ATLAS_W, CK.PANEL_ATLAS_H
    charcoal_rgb = (30 / 255.0, 34 / 255.0, 40 / 255.0)
    charcoal_dark = (20 / 255.0, 23 / 255.0, 28 / 255.0)
    charcoal_light = (48 / 255.0, 54 / 255.0, 62 / 255.0)
    krinkle_rgb = (18 / 255.0, 21 / 255.0, 26 / 255.0)
    well_rgb = (4 / 255.0, 5 / 255.0, 7 / 255.0)
    stencil_rgb = (234 / 255.0, 240 / 255.0, 244 / 255.0)
    stencil_dim = (176 / 255.0, 186 / 255.0, 196 / 255.0)
    amber_rgb = (0.96, 0.72, 0.22)

    alb, hmap, orm = W.make_painted_metal(
        H_PX, W_PX, base_rgb=charcoal_rgb, dark_rgb=charcoal_dark,
        rough=0.58, metal=0.16, chip_intensity=0.18, grime_intensity=0.10, seed=6651,
    )
    kr_alb, kr_h, kr_orm = W.make_anodized_krinkle(
        H_PX, W_PX, base_rgb=krinkle_rgb, rough=0.74, metal=0.10, grain_amp=0.024, wear_amount=0.10, seed=6652,
    )
    em = np.zeros((H_PX, W_PX, 3), dtype=np.float32)

    def make_mapper(rect_key: str, w_m: float, h_m: float):
        x0, y0, x1, y1 = CK.PANEL_RECTS_PX[rect_key]
        pw, ph = x1 - x0, y1 - y0
        cx, cy = (x0 + x1) * 0.5, (y0 + y1) * 0.5
        sx, sy = pw / w_m, ph / h_m

        def p2(xm: float, ym: float) -> tuple[float, float]:
            return (cx + xm * sx, cy - ym * sy)

        def m2px(xm: float, ym: float, wm: float, hm: float) -> tuple[int, int, int, int]:
            px, py = p2(xm, ym)
            return (int(px), int(py), int(px + wm * sx), int(py + hm * sy))

        return p2, m2px, sx, (x0, y0, x1, y1)

    def paint_krinkle_subplate(rect_px: tuple[int, int, int, int], title: str = "", title_h: float = 12.0) -> None:
        rx0, ry0, rx1, ry1 = rect_px
        sx0, sx1 = max(2, rx0), min(W_PX - 2, rx1)
        sy0, sy1 = max(2, ry0), min(H_PX - 2, ry1)
        _fill_rect(alb, sx0 - 5, sy0 - 5, sx1 + 5, sy1 + 5, (0.04, 0.05, 0.06))
        alb[sy0:sy1, sx0:sx1] = kr_alb[sy0:sy1, sx0:sx1]
        hmap[sy0:sy1, sx0:sx1] = kr_h[sy0:sy1, sx0:sx1]
        orm[sy0:sy1, sx0:sx1] = kr_orm[sy0:sy1, sx0:sx1]
        _stroke_rect(alb, sx0, sy0, sx1, sy1, 2, (0.24, 0.27, 0.30))
        if title:
            tx = (sx0 + sx1) * 0.5
            ty = sy0 + title_h * 0.9 + 4
            tw = len(title) * title_h * 0.85 + 16
            _fill_rect(alb, int(tx - tw * 0.5), int(ty - title_h * 0.7), int(tx + tw * 0.5), int(ty + title_h * 0.7), charcoal_dark)
            W.draw_vector_text(alb, title, tx, ty, title_h, color=stencil_rgb, em_img=em)

    # A. Front Dashboard (0.64 x 0.34 m)
    p2, m2px, sx, f_rect = make_mapper("front", 0.64, 0.34)
    _stroke_rect(alb, f_rect[0] + 4, f_rect[1] + 4, f_rect[2] - 4, f_rect[3] - 4, 3, charcoal_light)
    paint_krinkle_subplate(m2px(-0.296, 0.162, 0.592, 0.032))
    paint_krinkle_subplate(m2px(-0.296, 0.122, 0.282, 0.214), "G500H TXI")
    paint_krinkle_subplate(m2px(-0.008, 0.122, 0.304, 0.214), "RR300 / STBY")
    paint_krinkle_subplate(m2px(-0.296, -0.102, 0.592, 0.058))

    sw_labels = [
        (-0.275, "BATT", False), (-0.214, "GEN", False), (-0.153, "BCN", False),
        (-0.092, "NAV", False),  (-0.031, "LDG", False), (0.031, "DOME", False),
        (0.092,  "HYD", False),  (0.153,  "PUMP", False), (0.214, "FUEL", True),
        (0.275,  "START", False),
    ]
    for sx_m, lbl, grd in sw_labels:
        cx, cy = p2(sx_m, -0.132)
        bw = (0.032 if grd else 0.025) * sx
        bh = 0.038 * sx
        _fill_rect(alb, int(cx - bw * 0.5), int(cy - bh * 0.5), int(cx + bw * 0.5), int(cy + bh * 0.5), (0.04, 0.05, 0.06))
        _stroke_rect(alb, int(cx - bw * 0.5), int(cy - bh * 0.5), int(cx + bw * 0.5), int(cy + bh * 0.5), 2, (0.86, 0.68, 0.14) if grd else (0.36, 0.40, 0.44))
        W.draw_vector_text(alb, lbl, cx, cy - bh * 0.5 - 9, 10.0, color=stencil_rgb, em_img=em)

    # B. Pedestal (0.22 x 0.34 m)
    p2, m2px, sx, _ = make_mapper("pedestal", 0.22, 0.34)
    paint_krinkle_subplate(m2px(-0.100, 0.158, 0.200, 0.226), "GARMIN AVIONICS", 11.0)
    paint_krinkle_subplate(m2px(-0.100, -0.076, 0.200, 0.084), "FUEL / R-BRAKE", 10.0)
    W.draw_vector_text(alb, "AUTO", *p2(-0.048, -0.082), 9.0, color=stencil_rgb, em_img=em)
    W.draw_vector_text(alb, "STOP", *p2(-0.048, -0.154), 9.0, color=(0.94, 0.42, 0.38), em_img=em)
    W.draw_vector_text(alb, "R-BRK", *p2(0.048, -0.154), 9.0, color=amber_rgb, em_img=em)

    # C. Placards
    px0, py0, px1, py1 = CK.PANEL_RECTS_PX["placard_lim"]
    paint_krinkle_subplate((px0 + 4, py0 + 4, px1 - 4, py1 - 4))
    W.draw_vector_text(alb, "ROBINSON R66 TURBINE", (px0 + px1) * 0.5, py0 + 44, 16.0, color=amber_rgb, em_img=em)
    W.draw_vector_text(alb, "VNE 140 KT - RR300 300 SHP", (px0 + px1) * 0.5, py0 + 88, 13.0, color=stencil_rgb, em_img=em)

    px0, py0, px1, py1 = CK.PANEL_RECTS_PX["placard_rear"]
    paint_krinkle_subplate((px0 + 4, py0 + 4, px1 - 4, py1 - 4))
    W.draw_vector_text(alb, "ROBINSON R66 TURBINE", (px0 + px1) * 0.5, py0 + 44, 16.0, color=stencil_rgb, em_img=em)
    W.draw_vector_text(alb, "BAGGAGE MAX 300 LB - HALON", (px0 + px1) * 0.5, py0 + 88, 13.0, color=stencil_dim, em_img=em)

    os.makedirs(tex_dir, exist_ok=True)
    alb_p = W.write_png(os.path.join(tex_dir, "r66_cockpit_panels_alb.png"), alb)
    nrm_p = W.write_png(os.path.join(tex_dir, "r66_cockpit_panels_nrm.png"), W.height_to_normal(W.downsample_mean(hmap, 2), strength=2.2))
    orm_p = W.write_png(os.path.join(tex_dir, "r66_cockpit_panels_orm.png"), W.downsample_mean(orm, 2))
    em_p = W.write_png(os.path.join(tex_dir, "r66_cockpit_panels_em.png"), W.downsample_mean(em, 2))
    return alb_p, nrm_p, orm_p, em_p


def generate_r66_textures(tex_dir: str) -> dict:
    os.makedirs(tex_dir, exist_ok=True)
    mr_paths, tr_paths = _generate_r66_rotor_pbr(tex_dir)
    return {
        "hull": _generate_r66_hull_pbr(tex_dir),
        "trim": _generate_r66_trim_pbr(tex_dir),
        "hw": _generate_r66_hw_pbr(tex_dir),
        "mrotor": mr_paths,
        "trotor": tr_paths,
        "struct": _generate_cockpit_struct_textures(tex_dir),
        "panels": _generate_cockpit_panel_atlas(tex_dir),
    }


def build(out_glb: str, out_blend: str, tex_dir: str) -> None:
    H.reset_scene()
    tex = generate_r66_textures(tex_dir)

    mat_hull = H.make_pbr_mat("R66_Airframe", *tex["hull"], cull_back=True, clearcoat=0.90, coat_rough=0.04, normal_strength=0.58)
    mat_trim = H.make_pbr_mat("R66_TailTrim", *tex["trim"], cull_back=True, clearcoat=0.88, coat_rough=0.04, normal_strength=0.55)
    mat_hw = H.make_pbr_mat("R66_Hardware", *tex["hw"], cull_back=True, clearcoat=0.35, normal_strength=0.55)
    mat_mrotor = H.make_pbr_mat("R66_MainRotor", *tex["mrotor"], cull_back=True, clearcoat=0.30, normal_strength=0.50)
    mat_trotor = H.make_pbr_mat("R66_TailRotor", *tex["trotor"], cull_back=True, clearcoat=0.30, normal_strength=0.50)
    mat_struct = H.make_pbr_mat("R66_CockpitStruct", *tex["struct"], cull_back=True, normal_strength=0.62)
    mat_panels = H.make_pbr_mat(
        "R66_CockpitPanels",
        albedo_path=tex["panels"][0],
        normal_path=tex["panels"][1],
        orm_path=tex["panels"][2],
        emission_path=tex["panels"][3],
        cull_back=True,
        normal_strength=0.58,
        emission_strength=0.0,
    )

    mat_dark = H.make_mat("R66_DarkMetal", color=(0.10, 0.11, 0.13), roughness=0.52, metallic=0.40, cull_back=True)
    mat_steel = H.make_mat("R66_Steel", color=(0.64, 0.67, 0.71), roughness=0.22, metallic=0.90, cull_back=True)
    mat_glass = H.make_mat("R66_Glass", color=(0.14, 0.22, 0.28), roughness=0.03, metallic=0.18, alpha=0.14, coat=1.0, coat_rough=0.03, cull_back=True)
    mat_gglass = H.make_mat("R66_GaugeGlass", color=(0.76, 0.86, 0.88), roughness=0.04, metallic=0.12, coat=1.0, coat_rough=0.03, alpha=0.10, cull_back=True)
    mat_visor = H.make_mat("R66_VisorSmoke", color=(0.07, 0.10, 0.10), roughness=0.06, metallic=0.10, coat=1.0, coat_rough=0.04, alpha=0.42, cull_back=True)
    mat_red = H.make_mat("R66_RedAnod", color=(0.82, 0.14, 0.12), roughness=0.32, metallic=0.34, cull_back=True)
    mat_white = H.make_mat("R66_WhiteTip", color=(0.93, 0.95, 0.96), roughness=0.28, metallic=0.14, cull_back=True)
    mat_dome = H.make_mat("R66_DomeLens", color=(0.95, 0.82, 0.58), roughness=0.18, metallic=0.04, cull_back=True)

    mats = {
        "hull": mat_hull,
        "trim": mat_trim,
        "hw": mat_hw,
        "mrotor": mat_mrotor,
        "trotor": mat_trotor,
        "struct": mat_struct,
        "panels": mat_panels,
        "dark": mat_dark,
        "steel": mat_steel,
        "chrome": mat_steel,
        "rubber": mat_dark,
        "glass": mat_glass,
        "gauge_glass": mat_gglass,
        "visor_smoke": mat_visor,
        "red": mat_red,
        "yellow": mat_white,
        "white": mat_white,
        "pip_blue": mat_steel,
        "dome_lens": mat_dome,
    }

    ext_res = EXT.build_r66_exterior(mats)
    ck_res = CK.build_r66_cockpit(mats, extra_struct_uv_jobs=ext_res["struct_uv_jobs"])

    # Consolidate any extra auxiliary materials added by rotor helpers so total unique materials <= 22
    core_mats = set(mats.values())
    for obj in bpy.data.objects:
        if obj.type != 'MESH':
            continue
        for idx, m in enumerate(list(obj.data.materials)):
            if m is None or m in core_mats:
                continue
            mn = m.name.lower()
            if "blade" in mn and "tail" in mn:
                obj.data.materials[idx] = mat_trotor
            elif "blade" in mn:
                obj.data.materials[idx] = mat_mrotor
            elif any(k in mn for k in ("bolt", "chrome", "steel", "alloy", "tip")):
                obj.data.materials[idx] = mat_steel
            else:
                obj.data.materials[idx] = mat_dark
    for m in list(bpy.data.materials):
        if m.users == 0:
            bpy.data.materials.remove(m)

    W.run_safe_ao_bake([
        {
            "name": "r66_exterior_hull",
            "objects": ext_res["hull_objs"],
            "material": mat_hull,
            "alb_path": tex["hull"][0],
            "orm_path": tex["hull"][2],
            "width": 1024,
            "height": 512,
            "margin_px": 8,
            "crevice_strength": 0.30,
        },
        {
            "name": "r66_tail_trim",
            "objects": ext_res["trim_objs"],
            "material": mat_trim,
            "alb_path": tex["trim"][0],
            "orm_path": tex["trim"][2],
            "width": 512,
            "height": 512,
            "margin_px": 6,
            "crevice_strength": 0.28,
        },
        {
            "name": "r66_cockpit_struct",
            "objects": ck_res["struct_objs"],
            "material": mat_struct,
            "alb_path": tex["struct"][0],
            "orm_path": tex["struct"][2],
            "width": 1024,
            "height": 512,
            "margin_px": 6,
            "crevice_strength": 0.34,
        },
    ], samples=24)

    H.triangulate_all()

    mesh_objs = [o for o in bpy.data.objects if o.type == 'MESH']
    tris = sum(len(o.data.polygons) for o in mesh_objs)
    total_texels = sum(im.size[0] * im.size[1] for im in bpy.data.images if im.users > 0)
    vram_mb = float(total_texels) * 4.0 * (4.0 / 3.0) / 1048576.0
    print(f"[build_r66] Triangles: {tris} | Mesh Objects: {len(mesh_objs)} | Materials: {len(bpy.data.materials)} | Embedded Texels: {total_texels:,} ({total_texels/1e6:.2f}M) | VRAM: {vram_mb:.1f} MB")

    H.save_blend(out_blend)
    H.export_glb(out_glb)


if __name__ == "__main__":
    repo_root = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
    build(
        os.path.join(repo_root, "native", "models", "r66.glb"),
        os.path.join(SCRIPT_DIR, "blend", "r66.blend"),
        os.path.join(SCRIPT_DIR, "textures", "r66"),
    )
