"""Builds a reference-matched, weathered Airbus H135 (SP-HXX HEMS) .blend and .glb in Blender 4.2 LTS.

Generates consolidated pure-NumPy PBR maps via `heli_weathered_tex.py`, builds the
Airbus H135 exterior (`h135_exterior.py`) with true BOOLEAN (EXACT) window cutouts,
opaque inward-facing `H135_InteriorHull` + `H135_FrameJambs`, and the Airbus Helionix
3-screen glass cockpit + HEMS medical cabin (`h135_cockpit.py`). Runs safe Cycles AO
baking onto non-overlapping UVs and exports `native/models/h135.glb`.
"""

from __future__ import annotations

import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import bpy
import numpy as np

import h135_cockpit as CK
import h135_exterior as EXT
import heli_lib as H
import heli_weathered_tex as W


INTERIOR_REGIONS = {
    "liner": (0.00, 0.50, 0.50, 1.00),
    "trim":  (0.50, 0.50, 1.00, 1.00),
    "floor": (0.00, 0.00, 0.50, 0.50),
    "jambs": (0.50, 0.00, 1.00, 0.50),
}

HW_REGIONS = {
    "dark":    (0.00, 0.50, 0.50, 1.00),
    "steel":   (0.50, 0.50, 1.00, 1.00),
    "exhaust": (0.00, 0.00, 0.50, 0.50),
    "rubber":  (0.50, 0.00, 1.00, 0.50),
}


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


def _draw_side_text(
    img: np.ndarray, text: str,
    y_center: float, z_center: float, height_m: float, color_rgb,
    y_min: float, y_max: float, z_min: float, z_max: float,
    v_stbd_0: float, v_stbd_1: float, v_port_0: float, v_port_1: float,
    u0: float = 0.0, u1: float = 1.0,
    outline_color=None,
) -> None:
    h_px, w_px = img.shape[:2]
    du = u1 - u0
    for side in ("stbd", "port"):
        if side == "stbd":
            u_c = u0 + ((y_center - y_min) / (y_max - y_min)) * du
            v_c = v_stbd_0 + ((z_center - z_min) / (z_max - z_min)) * (v_stbd_1 - v_stbd_0)
            px_h = (height_m / (z_max - z_min)) * (v_stbd_1 - v_stbd_0) * h_px
        else:
            u_c = u1 - ((y_center - y_min) / (y_max - y_min)) * du
            v_c = v_port_0 + ((z_center - z_min) / (z_max - z_min)) * (v_port_1 - v_port_0)
            px_h = (height_m / (z_max - z_min)) * (v_port_1 - v_port_0) * h_px
        cx = u_c * (w_px - 1)
        cy = (1.0 - v_c) * (h_px - 1)
        W.draw_vector_text(
            img, text, cx, cy, max(10.0, px_h),
            color=color_rgb, outline_color=outline_color,
            aspect_x=0.68, stroke_frac=0.13,
        )


def _stamp_flank_text(
    img: np.ndarray, orm: np.ndarray,
    x_map: np.ndarray, y_map: np.ndarray, z_map: np.ndarray, flank: np.ndarray,
    text: str, yc: float, zc: float, half_y: float, half_z: float,
    color_rgb, outline_rgb=None, px_w: int = 512, px_h: int = 128, rough_paint: float = 0.20,
) -> None:
    canvas = np.zeros((px_h, px_w, 3), dtype=np.float32)
    mask = np.zeros((px_h, px_w, 3), dtype=np.float32)
    W.draw_vector_text(canvas, text, px_w * 0.5, px_h * 0.5, px_h * 0.68, color=color_rgb, outline_color=outline_rgb, aspect_x=0.68, stroke_frac=0.13)
    W.draw_vector_text(mask, text, px_w * 0.5, px_h * 0.5, px_h * 0.68, color=(1.0, 1.0, 1.0), outline_color=(1.0, 1.0, 1.0) if outline_rgb is not None else None, aspect_x=0.68, stroke_frac=0.13)
    in_y = (y_map >= yc - half_y) & (y_map <= yc + half_y)
    in_z = (z_map >= zc - half_z) & (z_map <= zc + half_z)
    in_e = flank & in_y & in_z
    if not np.any(in_e):
        return
    u_txt = np.where(x_map >= 0.0, (y_map - (yc - half_y)) / (2.0 * half_y), ((yc + half_y) - y_map) / (2.0 * half_y))
    v_txt = 1.0 - (z_map - (zc - half_z)) / (2.0 * half_z)
    ex = np.clip((u_txt[in_e] * (px_w - 1)).astype(np.int32), 0, px_w - 1)
    ey = np.clip((v_txt[in_e] * (px_h - 1)).astype(np.int32), 0, px_h - 1)
    alpha_e = np.clip(mask[ey, ex, 0], 0.0, 1.0)
    for c in range(3):
        img[in_e, c] = img[in_e, c] * (1.0 - alpha_e) + canvas[ey, ex, c] * alpha_e
    orm[in_e, 1] = orm[in_e, 1] * (1.0 - alpha_e) + rough_paint * alpha_e


def _generate_hull_pbr(tex_dir: str) -> tuple[str, str, str]:
    """Allocates 2048x1024 H135 SP-HXX hull PBR paths (livery rasterized onto packed UVs post-build)."""
    w, h = 2048, 1024
    img = np.full((h, w, 3), 0.70, dtype=np.float32)
    hmap = np.full((h, w), 0.50, dtype=np.float32)
    orm = np.zeros((h, w, 3), dtype=np.float32)
    orm[:, :, 0] = 1.0
    orm[:, :, 1] = 0.20
    orm[:, :, 2] = 0.14
    return (
        W.write_png(os.path.join(tex_dir, "h135_hull_alb.png"), img),
        W.write_png(os.path.join(tex_dir, "h135_hull_nrm.png"), W.height_to_normal(hmap, strength=2.0)),
        W.write_png(os.path.join(tex_dir, "h135_hull_orm.png"), orm),
    )


def _rasterize_hull_livery_from_mesh(
    hull_objs: list, alb_path: str, nrm_path: str, orm_path: str
) -> None:
    """Rasterizes the SP-HXX HEMS livery (rescue yellow, glossy black raked nose/brow,
    sweeping red chevrons, royal-blue belly stripe + LOTNICZE POGOTOWIE, Star of Life,
    HEMS, seams/rivets & belly grime) onto H135_MainHull's packed non-overlapping UVMap."""
    w, h = 2048, 1024
    hit = np.zeros((h, w), dtype=bool)
    x_map = np.zeros((h, w), dtype=np.float32)
    y_map = np.zeros((h, w), dtype=np.float32)
    z_map = np.zeros((h, w), dtype=np.float32)
    nz_map = np.zeros((h, w), dtype=np.float32)

    for obj in hull_objs:
        if obj is None or obj.type != 'MESH' or not obj.data.uv_layers:
            continue
        mesh = obj.data
        uv_data = mesh.uv_layers.active.data
        verts = mesh.vertices
        for poly in mesh.polygons:
            if poly.loop_total != 3:
                continue
            l0 = poly.loop_start
            co0 = verts[mesh.loops[l0].vertex_index].co
            co1 = verts[mesh.loops[l0 + 1].vertex_index].co
            co2 = verts[mesh.loops[l0 + 2].vertex_index].co
            uv0 = uv_data[l0].uv
            uv1 = uv_data[l0 + 1].uv
            uv2 = uv_data[l0 + 2].uv

            px0, py0 = uv0.x * (w - 1), (1.0 - uv0.y) * (h - 1)
            px1, py1 = uv1.x * (w - 1), (1.0 - uv1.y) * (h - 1)
            px2, py2 = uv2.x * (w - 1), (1.0 - uv2.y) * (h - 1)

            denom = (py1 - py2) * (px0 - px2) + (px2 - px1) * (py0 - py2)
            if abs(denom) < 1e-6:
                continue

            x_lo = max(0, int(np.floor(min(px0, px1, px2))) - 1)
            x_hi = min(w - 1, int(np.ceil(max(px0, px1, px2))) + 1)
            y_lo = max(0, int(np.floor(min(py0, py1, py2))) - 1)
            y_hi = min(h - 1, int(np.ceil(max(py0, py1, py2))) + 1)
            if x_hi < x_lo or y_hi < y_lo:
                continue

            xs = np.arange(x_lo, x_hi + 1, dtype=np.float32)[None, :]
            ys = np.arange(y_lo, y_hi + 1, dtype=np.float32)[:, None]
            w0 = ((py1 - py2) * (xs - px2) + (px2 - px1) * (ys - py2)) / denom
            w1 = ((py2 - py0) * (xs - px2) + (px0 - px2) * (ys - py2)) / denom
            w2 = 1.0 - w0 - w1
            inside = (w0 >= -0.025) & (w1 >= -0.025) & (w2 >= -0.025)
            if not np.any(inside):
                continue

            sub_hit = hit[y_lo:y_hi + 1, x_lo:x_hi + 1]
            write_m = inside & (~sub_hit)
            if not np.any(write_m):
                continue
            sub_hit[write_m] = True
            x_map[y_lo:y_hi + 1, x_lo:x_hi + 1][write_m] = (w0 * co0.x + w1 * co1.x + w2 * co2.x)[write_m]
            y_map[y_lo:y_hi + 1, x_lo:x_hi + 1][write_m] = (w0 * co0.y + w1 * co1.y + w2 * co2.y)[write_m]
            z_map[y_lo:y_hi + 1, x_lo:x_hi + 1][write_m] = (w0 * co0.z + w1 * co1.z + w2 * co2.z)[write_m]
            nz_map[y_lo:y_hi + 1, x_lo:x_hi + 1][write_m] = float(poly.normal.z)

    dil_hit = hit.copy()
    for _ in range(4):
        for dy_s, dx_s in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            src_y0, src_y1 = max(0, -dy_s), h - max(0, dy_s)
            dst_y0, dst_y1 = max(0, dy_s), h - max(0, -dy_s)
            src_x0, src_x1 = max(0, -dx_s), w - max(0, dx_s)
            dst_x0, dst_x1 = max(0, dx_s), w - max(0, -dx_s)
            fill = dil_hit[src_y0:src_y1, src_x0:src_x1] & (~dil_hit[dst_y0:dst_y1, dst_x0:dst_x1])
            if np.any(fill):
                x_map[dst_y0:dst_y1, dst_x0:dst_x1][fill] = x_map[src_y0:src_y1, src_x0:src_x1][fill]
                y_map[dst_y0:dst_y1, dst_x0:dst_x1][fill] = y_map[src_y0:src_y1, src_x0:src_x1][fill]
                z_map[dst_y0:dst_y1, dst_x0:dst_x1][fill] = z_map[src_y0:src_y1, src_x0:src_x1][fill]
                nz_map[dst_y0:dst_y1, dst_x0:dst_x1][fill] = nz_map[src_y0:src_y1, src_x0:src_x1][fill]
                dil_hit[dst_y0:dst_y1, dst_x0:dst_x1][fill] = True

    yellow_rgb = (0.98, 0.78, 0.04)
    red_rgb = (0.86, 0.10, 0.09)
    black_rgb = (0.09, 0.10, 0.115)
    blue_rgb = (0.08, 0.22, 0.56)
    white_rgb = (0.95, 0.95, 0.94)

    img = np.ones((h, w, 3), dtype=np.float32)
    for c in range(3):
        img[:, :, c] = yellow_rgb[c]
    hmap = np.full((h, w), 0.50, dtype=np.float32)
    orm = np.ones((h, w, 3), dtype=np.float32)
    orm[:, :, 1] = 0.20
    orm[:, :, 2] = 0.14

    # Glossy black raked nose cone & canopy brow
    nose_black_z = 0.90 + np.clip((2.42 - y_map) / 0.80, 0.0, 1.0) * 1.12
    is_nose_black = (y_map >= 1.55) & (z_map >= nose_black_z)
    for c in range(3):
        img[:, :, c] = np.where(is_nose_black, black_rgb[c], img[:, :, c])

    flank = np.abs(x_map) > 0.18
    is_belly = (nz_map < -0.50) | ((z_map < 0.72) & (nz_map < -0.15))

    # Sweeping red chevrons along aft cabin & lower nose-to-aft swoosh
    arc_top1 = 1.62 - 0.14 * ((y_map + 0.6) ** 2) * (y_map > -1.8) + np.clip((-1.8 - y_map) / 3.0, 0.0, 1.0) * 0.25
    arc_bot1 = 1.38 - 0.18 * ((y_map + 0.6) ** 2) * (y_map > -1.8) + np.clip((-1.8 - y_map) / 3.0, 0.0, 1.0) * 0.36
    chev1 = flank & (y_map >= -2.20) & (y_map <= 0.45) & (z_map >= arc_bot1) & (z_map <= arc_top1)

    arc_top2 = 1.24 + np.clip((-0.4 - y_map) / 1.6, 0.0, 1.0) * 0.28 - np.clip((y_map - 0.2) / 1.8, 0.0, 1.0) * 0.30
    arc_bot2 = arc_top2 - 0.14 * np.clip(1.0 - np.abs(y_map + 0.4) / 2.2, 0.15, 1.0)
    chev2 = flank & (y_map >= -2.15) & (y_map <= 1.75) & (z_map >= arc_bot2) & (z_map <= arc_top2)
    for c in range(3):
        img[:, :, c] = np.where(chev1 | chev2, red_rgb[c], img[:, :, c])

    # Dark royal-blue belly stripe along lower cabin sill
    belly_z = 0.90 + np.clip((y_map - 1.1) / 1.4, 0.0, 1.0) * 0.16 - np.clip((-1.0 - y_map) / 1.0, 0.0, 1.0) * 0.05
    is_blue_belly = (y_map >= -1.55) & (y_map <= 2.05) & (np.abs(z_map - belly_z) < 0.095)
    for c in range(3):
        img[:, :, c] = np.where(is_blue_belly, blue_rgb[c], img[:, :, c])

    # Star of Life blue/white circular emblem on upper aft cabin flanks (y=-1.68, z=1.80)
    d_med = np.sqrt((y_map + 1.68) ** 2 + (z_map - 1.80) ** 2)
    med_white = flank & (d_med < 0.125)
    med_ring = flank & (d_med < 0.115) & (d_med > 0.104)
    ang_m = np.arctan2(z_map - 1.80, y_map + 1.68)
    cross_arms = flank & (d_med < 0.095) & ((np.abs(np.sin(ang_m * 3.0)) < 0.28) | (d_med < 0.028))
    for c in range(3):
        img[:, :, c] = np.where(med_white, white_rgb[c], img[:, :, c])
        img[:, :, c] = np.where(med_ring | cross_arms, blue_rgb[c], img[:, :, c])

    # Panel seams & rivets in fuselage 3D frame
    for y_seam in (-1.92, -1.44, -0.92, -0.35, 0.22, 0.78, 1.32, 1.85, 2.38):
        m = np.abs(y_map - y_seam) < 0.0045
        hmap[m] = 0.30
        img[m] *= 0.84
        orm[m, 1] = 0.34
    for z_seam in (0.85, 1.18, 1.56, 1.94):
        m = flank & (np.abs(z_map - z_seam) < 0.0045)
        hmap[m] = 0.32
        img[m] *= 0.86
        orm[m, 1] = 0.34

    W.apply_belly_grime(img, orm, is_belly.astype(np.float32), dust_color=(0.36, 0.35, 0.33), intensity=0.14, seed=1352)

    # Crisp flank markings: HEMS & LOTNICZE POGOTOWIE
    _stamp_flank_text(img, orm, x_map, y_map, z_map, flank, "HEMS", yc=-1.64, zc=2.04, half_y=0.26, half_z=0.09, color_rgb=black_rgb, px_w=384, px_h=128)
    _stamp_flank_text(img, orm, x_map, y_map, z_map, flank, "LOTNICZE POGOTOWIE", yc=0.18, zc=0.90, half_y=0.88, half_z=0.075, color_rgb=white_rgb, px_w=768, px_h=96)

    W.write_png(alb_path, np.clip(img, 0.0, 1.0))
    W.write_png(nrm_path, W.height_to_normal(hmap, strength=2.0))
    W.write_png(orm_path, orm)
    for im in bpy.data.images:
        fp = bpy.path.abspath(im.filepath)
        if os.path.normpath(fp) in (os.path.normpath(alb_path), os.path.normpath(nrm_path), os.path.normpath(orm_path)):
            im.reload()


def _generate_trim_pbr(tex_dir: str) -> tuple[str, str, str]:
    """1024x1024 H135 Arrius twin cowling, tailboom, stabilizer, endplates, Fenestron & fins PBR."""
    w, h = 1024, 1024
    img = np.ones((h, w, 3), dtype=np.float32)
    hmap = np.full((h, w), 0.50, dtype=np.float32)
    orm = np.ones((h, w, 3), dtype=np.float32)

    y_min, y_max = -6.95, 3.20
    z_min, z_max = 0.0, 3.60
    yy, xx = np.mgrid[0:h, 0:w]
    u = xx / float(w - 1)
    v_uv = 1.0 - yy / float(h - 1)
    is_stbd = v_uv >= 0.50
    y_m = np.where(is_stbd, y_min + u * (y_max - y_min), y_max - u * (y_max - y_min))
    tz = np.where(is_stbd, (v_uv - 0.52) / 0.46, v_uv / 0.46)
    z_m = z_min + np.clip(tz, 0.0, 1.0) * (z_max - z_min)

    yellow_rgb = (0.98, 0.78, 0.04)
    red_rgb = (0.86, 0.10, 0.09)
    black_rgb = (0.09, 0.10, 0.115)
    white_rgb = (0.95, 0.95, 0.94)

    for c in range(3):
        img[:, :, c] = yellow_rgb[c]

    # Black upper Safran Arrius 2B2+ twin-engine cowling deck & mast collar
    cowl_black_z = 2.32 - np.clip((-1.10 - y_m) / 1.15, 0.0, 1.0) * 0.40
    is_cowl_black = (y_m >= -2.25) & (y_m <= 1.40) & (z_m >= cowl_black_z)
    is_mast_black = (y_m >= -0.75) & (y_m <= 0.65) & (z_m >= 2.65)
    for c in range(3):
        img[:, :, c] = np.where(is_cowl_black | is_mast_black, black_rgb[c], img[:, :, c])

    # Sweeping red tailboom chevron + Fenestron center bar + stabilizer endplate stripe
    arc_top1 = 1.62 + np.clip((-1.8 - y_m) / 3.0, 0.0, 1.0) * 0.25
    arc_bot1 = 1.38 + np.clip((-1.8 - y_m) / 3.0, 0.0, 1.0) * 0.36
    chev1 = (y_m >= -4.8) & (y_m <= -1.75) & (z_m >= arc_bot1) & (z_m <= arc_top1)
    fen_red = (y_m <= -5.50) & (y_m >= -6.85) & (np.abs(z_m - 1.95) < 0.045)
    stab_red = (y_m <= -4.15) & (y_m >= -4.80) & (z_m >= 2.02) & (z_m <= 2.18)
    for c in range(3):
        img[:, :, c] = np.where(chev1 | fen_red | stab_red, red_rgb[c], img[:, :, c])

    # Polish white/red flag on upper vertical fin
    pf_x = (y_m >= -6.64) & (y_m <= -6.26)
    pf_w = pf_x & (z_m >= 3.17) & (z_m <= 3.27)
    pf_r = pf_x & (z_m >= 3.07) & (z_m < 3.17)
    for c in range(3):
        img[:, :, c] = np.where(pf_w, white_rgb[c], img[:, :, c])
        img[:, :, c] = np.where(pf_r, red_rgb[c], img[:, :, c])

    W.apply_panel_seams_and_rivets(
        img, hmap, orm,
        [0.08, 0.18, 0.28, 0.38, 0.48, 0.58, 0.68, 0.78, 0.88],
        [0.12, 0.26, 0.40, 0.60, 0.74, 0.88],
        rough_base=0.22, metal_base=0.16, chip_strength=0.12, seam_darken=0.16, seed=1353,
    )
    u_exh_stbd = (-1.95 - y_min) / (y_max - y_min)
    u_exh_port = 1.0 - u_exh_stbd
    W.apply_exhaust_soot(
        img, orm,
        [
            (u_exh_stbd, 0.16, 0.03, 0.06, 0.04, 0.30),
            (u_exh_port, 0.66, 0.06, 0.03, 0.04, 0.30),
        ],
        seed=1354,
    )

    _draw_side_text(
        img, "SP-HXX", y_center=-6.40, z_center=2.84, height_m=0.13,
        color_rgb=black_rgb, y_min=y_min, y_max=y_max, z_min=z_min, z_max=z_max,
        v_stbd_0=0.52, v_stbd_1=0.98, v_port_0=0.02, v_port_1=0.48,
    )
    _draw_side_text(
        img, "EC135", y_center=-0.05, z_center=2.84, height_m=0.085,
        color_rgb=white_rgb, y_min=y_min, y_max=y_max, z_min=z_min, z_max=z_max,
        v_stbd_0=0.52, v_stbd_1=0.98, v_port_0=0.02, v_port_1=0.48,
    )

    return (
        W.write_png(os.path.join(tex_dir, "h135_trim_alb.png"), np.clip(img, 0.0, 1.0)),
        W.write_png(os.path.join(tex_dir, "h135_trim_nrm.png"), W.height_to_normal(hmap, strength=2.0)),
        W.write_png(os.path.join(tex_dir, "h135_trim_orm.png"), orm),
    )


def _generate_interior_pbr(tex_dir: str) -> tuple[str, str, str]:
    """2048x1024 HEMS interior atlas (acoustic liner, composite trim, utility floor, jambs)."""
    W_PX, H_PX = 2048, 1024
    alb = np.zeros((H_PX, W_PX, 3), dtype=np.float32)
    hmap = np.full((H_PX, W_PX), 0.50, dtype=np.float32)
    orm = np.ones((H_PX, W_PX, 3), dtype=np.float32)

    def reg_slice(key: str):
        u0, v0, u1, v1 = INTERIOR_REGIONS[key]
        x0, x1 = int(round(u0 * W_PX)), int(round(u1 * W_PX))
        y0, y1 = int(round((1.0 - v1) * H_PX)), int(round((1.0 - v0) * H_PX))
        return slice(y0, y1), slice(x0, x1), y1 - y0, x1 - x0

    sy, sx, rh, rw = reg_slice("liner")
    alb[sy, sx], hmap[sy, sx], orm[sy, sx] = W.make_quilted_liner(
        rh, rw, base_rgb=(0.74, 0.74, 0.71), diamond_freq=12, grime_intensity=0.07, seed=1361,
    )
    sy, sx, rh, rw = reg_slice("trim")
    alb[sy, sx], hmap[sy, sx], orm[sy, sx] = W.make_painted_metal(
        rh, rw, base_rgb=(0.15, 0.165, 0.19), dark_rgb=(0.09, 0.10, 0.12),
        rough=0.60, metal=0.14, chip_intensity=0.06, grime_intensity=0.08, seed=1362,
    )
    sy, sx, rh, rw = reg_slice("floor")
    alb[sy, sx], hmap[sy, sx], orm[sy, sx] = W.make_treadplate_grime(
        rh, rw, base_rgb=(0.12, 0.13, 0.145), dust_rgb=(0.24, 0.24, 0.22),
        lug_freq=28, scuff_intensity=0.18, dust_intensity=0.10, seed=1363,
    )
    sy, sx, rh, rw = reg_slice("jambs")
    alb[sy, sx], hmap[sy, sx], orm[sy, sx] = W.make_anodized_krinkle(
        rh, rw, base_rgb=(0.09, 0.10, 0.115), rough=0.58, metal=0.22, wear_amount=0.12, seed=1364,
    )

    return (
        W.write_png(os.path.join(tex_dir, "h135_interior_alb.png"), alb),
        W.write_png(os.path.join(tex_dir, "h135_interior_nrm.png"), W.height_to_normal(hmap, strength=2.0)),
        W.write_png(os.path.join(tex_dir, "h135_interior_orm.png"), orm),
    )


def _generate_hw_pbr(tex_dir: str) -> tuple[str, str, str]:
    """512x512 hardware atlas (dark, steel, exhaust, rubber)."""
    S = 512
    alb = np.zeros((S, S, 3), dtype=np.float32)
    hmap = np.full((S, S), 0.50, dtype=np.float32)
    orm = np.ones((S, S, 3), dtype=np.float32)

    def reg_slice(key: str):
        u0, v0, u1, v1 = HW_REGIONS[key]
        x0, x1 = int(round(u0 * S)), int(round(u1 * S))
        y0, y1 = int(round((1.0 - v1) * S)), int(round((1.0 - v0) * S))
        return slice(y0, y1), slice(x0, x1), y1 - y0, x1 - x0

    sy, sx, rh, rw = reg_slice("dark")
    alb[sy, sx], hmap[sy, sx], orm[sy, sx] = W.make_anodized_krinkle(rh, rw, base_rgb=(0.09, 0.10, 0.115), rough=0.54, metal=0.36, wear_amount=0.16, seed=1371)
    sy, sx, rh, rw = reg_slice("steel")
    alb[sy, sx], hmap[sy, sx], orm[sy, sx] = W.make_painted_metal(rh, rw, base_rgb=(0.64, 0.67, 0.70), dark_rgb=(0.48, 0.51, 0.54), rough=0.24, metal=0.88, chip_intensity=0.05, grime_intensity=0.06, seed=1372)
    sy, sx, rh, rw = reg_slice("exhaust")
    alb[sy, sx], hmap[sy, sx], orm[sy, sx] = W.make_painted_metal(rh, rw, base_rgb=(0.46, 0.39, 0.33), dark_rgb=(0.24, 0.20, 0.18), rough=0.40, metal=0.78, chip_intensity=0.08, grime_intensity=0.24, seed=1373)
    sy, sx, rh, rw = reg_slice("rubber")
    alb[sy, sx], hmap[sy, sx], orm[sy, sx] = W.make_anodized_krinkle(rh, rw, base_rgb=(0.07, 0.075, 0.08), rough=0.82, metal=0.04, wear_amount=0.05, seed=1374)

    return (
        W.write_png(os.path.join(tex_dir, "h135_hw_alb.png"), alb),
        W.write_png(os.path.join(tex_dir, "h135_hw_nrm.png"), W.height_to_normal(hmap, strength=2.0)),
        W.write_png(os.path.join(tex_dir, "h135_hw_orm.png"), orm),
    )


def _generate_rotor_pbr(tex_dir: str) -> tuple[tuple[str, str, str], tuple[str, str, str]]:
    """512x512 H135 main rotor (dark grey with red/yellow tip bands) & Fenestron blade PBR maps."""
    mr_alb, mr_h, mr_orm = W.make_rotor_pbr(
        512, base_rgb=(0.18, 0.19, 0.21), le_rgb=(0.46, 0.48, 0.52),
        tip_rgb=(0.98, 0.78, 0.04), stripe_rgb=(0.86, 0.10, 0.09), seed=1381,
    )
    # Add alternating red/yellow outer bands on main rotor
    mr_alb[:, int(512 * 0.74):int(512 * 0.82), :3] = (0.86, 0.10, 0.09)
    mr_alb[:, int(512 * 0.82):int(512 * 0.89), :3] = (0.98, 0.78, 0.04)
    mr_paths = (
        W.write_png(os.path.join(tex_dir, "h135_mrotor_alb.png"), mr_alb),
        W.write_png(os.path.join(tex_dir, "h135_mrotor_nrm.png"), W.height_to_normal(mr_h, strength=1.8)),
        W.write_png(os.path.join(tex_dir, "h135_mrotor_orm.png"), mr_orm),
    )
    tr_alb, tr_h, tr_orm = W.make_rotor_pbr(
        512, base_rgb=(0.20, 0.22, 0.24), le_rgb=(0.42, 0.44, 0.48),
        tip_rgb=(0.94, 0.94, 0.92), stripe_rgb=(0.94, 0.94, 0.92), seed=1382,
    )
    tr_paths = (
        W.write_png(os.path.join(tex_dir, "h135_trotor_alb.png"), tr_alb),
        W.write_png(os.path.join(tex_dir, "h135_trotor_nrm.png"), W.height_to_normal(tr_h, strength=1.8)),
        W.write_png(os.path.join(tex_dir, "h135_trotor_orm.png"), tr_orm),
    )
    return mr_paths, tr_paths


def _generate_cockpit_panels_pbr(tex_dir: str) -> tuple[str, str, str, str]:
    """2048x1024 cockpit panels albedo + 1024x512 nrm/orm/em."""
    W_PX, H_PX = CK.PANEL_ATLAS_W, CK.PANEL_ATLAS_H
    charcoal = (28 / 255.0, 32 / 255.0, 38 / 255.0)
    charcoal_dark = (18 / 255.0, 21 / 255.0, 26 / 255.0)
    charcoal_light = (46 / 255.0, 52 / 255.0, 62 / 255.0)
    krinkle = (17 / 255.0, 20 / 255.0, 25 / 255.0)
    stencil = (234 / 255.0, 240 / 255.0, 246 / 255.0)
    stencil_dim = (172 / 255.0, 184 / 255.0, 196 / 255.0)
    amber = (0.96, 0.68, 0.24)

    alb, hmap, orm = W.make_painted_metal(
        H_PX, W_PX, base_rgb=charcoal, dark_rgb=charcoal_dark,
        rough=0.58, metal=0.18, chip_intensity=0.16, grime_intensity=0.10, seed=1391,
    )
    kr_alb, kr_h, kr_orm = W.make_anodized_krinkle(
        H_PX, W_PX, base_rgb=krinkle, rough=0.72, metal=0.10, grain_amp=0.022, wear_amount=0.08, seed=1392,
    )
    em = np.zeros((H_PX, W_PX, 3), dtype=np.float32)

    def make_mapper(rect_key: str, w_m: float, h_m: float):
        x0, y0, x1, y1 = CK.PANEL_RECTS_PX[rect_key]
        pw, ph = x1 - x0, y1 - y0
        cx, cy = (x0 + x1) * 0.5, (y0 + y1) * 0.5
        sx, sy = pw / w_m, ph / h_m

        def p2(xm: float, ym: float):
            return (cx + xm * sx, cy - ym * sy)

        def m2px(xm: float, ym: float, wm: float, hm: float):
            px, py = p2(xm, ym)
            return (int(px), int(py), int(px + wm * sx), int(py + hm * sy))

        return p2, m2px, sx, (x0, y0, x1, y1)

    def paint_subplate(rect_px, title: str = "", title_h: float = 12.0):
        rx0, ry0, rx1, ry1 = rect_px
        sx0, sx1 = max(2, rx0), min(W_PX - 2, rx1)
        sy0, sy1 = max(2, ry0), min(H_PX - 2, ry1)
        _fill_rect(alb, sx0 - 4, sy0 - 4, sx1 + 4, sy1 + 4, (0.04, 0.05, 0.06))
        alb[sy0:sy1, sx0:sx1] = kr_alb[sy0:sy1, sx0:sx1]
        hmap[sy0:sy1, sx0:sx1] = kr_h[sy0:sy1, sx0:sx1]
        orm[sy0:sy1, sx0:sx1] = kr_orm[sy0:sy1, sx0:sx1]
        _stroke_rect(alb, sx0, sy0, sx1, sy1, 2, (0.24, 0.27, 0.31))
        if title:
            tx = (sx0 + sx1) * 0.5
            ty = sy0 + title_h * 0.85 + 4
            W.draw_vector_text(alb, title, tx, ty, title_h, color=stencil, em_img=em)

    def paint_sw(p2, sx: float, xm: float, ym: float, label: str, top_t: str = "ON", bot_t: str = "OFF", guarded: bool = False):
        cx, cy = p2(xm, ym)
        bw = (0.036 if guarded else 0.028) * sx
        bh = 0.038 * sx
        bx0, by0, bx1, by1 = int(cx - bw * 0.5), int(cy - bh * 0.5), int(cx + bw * 0.5), int(cy + bh * 0.5)
        _fill_rect(alb, bx0, by0, bx1, by1, (0.05, 0.06, 0.07))
        _stroke_rect(alb, bx0, by0, bx1, by1, 2, (0.85, 0.67, 0.14) if guarded else (0.34, 0.38, 0.42))
        W.draw_vector_text(alb, label, cx, by0 - 9, 9.5, color=stencil, em_img=em)
        if top_t:
            W.draw_vector_text(alb, top_t, cx, by0 + 8, 7.5, color=stencil_dim, em_img=em)
        if bot_t:
            W.draw_vector_text(alb, bot_t, cx, by1 - 8, 7.5, color=(0.56, 0.60, 0.64), em_img=em)

    # A. Front Dashboard (0.80 x 0.34 m)
    p2, m2px, sx, f_rect = make_mapper("front", 0.80, 0.34)
    _stroke_rect(alb, f_rect[0] + 4, f_rect[1] + 4, f_rect[2] - 4, f_rect[3] - 4, 2, charcoal_light)
    paint_subplate(m2px(-0.370,  0.160, 0.740, 0.038))
    paint_subplate(m2px(-0.388,  0.118, 0.248, 0.188), "HELIONIX FND 1", title_h=10.0)
    paint_subplate(m2px(-0.124,  0.118, 0.248, 0.188), "HELIONIX MFD 2", title_h=10.0)
    paint_subplate(m2px( 0.140,  0.118, 0.248, 0.188), "HELIONIX FND 3", title_h=10.0)
    paint_subplate(m2px(-0.388, -0.074, 0.776, 0.088), "STBY IESI / RECONFIG", title_h=9.0)

    # B. Pedestal (0.24 x 0.50 m)
    p2, m2px, sx, _ = make_mapper("pedestal", 0.24, 0.50)
    paint_subplate(m2px(-0.110,  0.238, 0.220, 0.125), "APMS 4-AXIS AFCS", title_h=9.5)
    paint_subplate(m2px(-0.110,  0.105, 0.220, 0.175), "FUEL / APU / HYD", title_h=9.5)
    paint_sw(p2, sx, -0.078,  0.060, "BOOST")
    paint_sw(p2, sx, -0.026,  0.060, "XFER")
    paint_sw(p2, sx,  0.026,  0.060, "FUEL 1", "OPEN", "SHUT", guarded=True)
    paint_sw(p2, sx,  0.078,  0.060, "FUEL 2", "OPEN", "SHUT", guarded=True)
    paint_sw(p2, sx, -0.080, -0.024, "APU ON", "RUN", "OFF")
    paint_sw(p2, sx, -0.028, -0.024, "APU OFF", "STOP", "")
    W.draw_vector_text(alb, "SEL", *p2(0.028, -0.002), 8.5, color=stencil, em_img=em)
    paint_sw(p2, sx,  0.080, -0.024, "HYD")

    paint_subplate(m2px(-0.110, -0.078, 0.220, 0.162), "FADEC / START", title_h=9.5)
    paint_sw(p2, sx, -0.078, -0.155, "START", "CRNK", "RDY")
    paint_sw(p2, sx, -0.026, -0.155, "ABORT", "ABRT", "")
    for lbl, lx in (("ENG 1", 0.036), ("ENG 2", 0.084)):
        W.draw_vector_text(alb, lbl, *p2(lx, -0.112), 8.5, color=amber, em_img=em)
        W.draw_vector_text(alb, "FLT", *p2(lx, -0.126), 7.5, color=stencil, em_img=em)
        W.draw_vector_text(alb, "OFF", *p2(lx, -0.186), 7.5, color=(0.95, 0.45, 0.42), em_img=em)

    # C. Overhead Console (0.48 x 0.18 m)
    p2, m2px, sx, _ = make_mapper("overhead", 0.48, 0.18)
    paint_subplate(m2px(-0.228, 0.080, 0.362, 0.160), "OVERHEAD ELEC / LIGHTS", title_h=9.5)
    paint_subplate(m2px( 0.140, 0.080, 0.088, 0.160), "R-BRK", title_h=9.5)
    for xm, lbl in (
        (-0.195, "BATT"), (-0.145, "GEN 1"), (-0.095, "GEN 2"), (-0.045, "BCN"),
        ( 0.005, "NAV"),  ( 0.055, "LDG"),   ( 0.105, "DOME"),
    ):
        paint_sw(p2, sx, xm, -0.024, lbl)
    W.draw_vector_text(alb, "ON",  *p2(0.184,  0.038), 8.5, color=(0.95, 0.45, 0.42), em_img=em)
    W.draw_vector_text(alb, "OFF", *p2(0.184, -0.056), 8.5, color=stencil_dim, em_img=em)

    # D. Placards
    px0, py0, px1, py1 = CK.PANEL_RECTS_PX["placard_lim"]
    paint_subplate((px0 + 4, py0 + 4, px1 - 4, py1 - 4))
    W.draw_vector_text(alb, "AIRBUS H135 · HELIONIX", (px0 + px1) * 0.5, py0 + 32, 14.0, color=amber, em_img=em)
    W.draw_vector_text(alb, "VNE 140 KT · ARRIUS 2B2", (px0 + px1) * 0.5, py0 + 70, 12.0, color=stencil, em_img=em)

    px0, py0, px1, py1 = CK.PANEL_RECTS_PX["placard_rear"]
    paint_subplate((px0 + 4, py0 + 4, px1 - 4, py1 - 4))
    W.draw_vector_text(alb, "AIRBUS H135 · CLAMSHELL", (px0 + px1) * 0.5, py0 + 32, 14.0, color=stencil, em_img=em)
    W.draw_vector_text(alb, "PULL RED HANDLE TO OPEN", (px0 + px1) * 0.5, py0 + 70, 12.0, color=(0.95, 0.45, 0.42), em_img=em)

    os.makedirs(tex_dir, exist_ok=True)
    return (
        W.write_png(os.path.join(tex_dir, "h135_panels_alb.png"), alb),
        W.write_png(os.path.join(tex_dir, "h135_panels_nrm.png"), W.height_to_normal(W.downsample_mean(hmap, 2), strength=2.2)),
        W.write_png(os.path.join(tex_dir, "h135_panels_orm.png"), W.downsample_mean(orm, 2)),
        W.write_png(os.path.join(tex_dir, "h135_panels_em.png"), W.downsample_mean(em, 2)),
    )


def generate_h135_textures(tex_dir: str) -> dict:
    os.makedirs(tex_dir, exist_ok=True)
    mr_paths, tr_paths = _generate_rotor_pbr(tex_dir)
    return {
        "hull": _generate_hull_pbr(tex_dir),
        "trim": _generate_trim_pbr(tex_dir),
        "interior": _generate_interior_pbr(tex_dir),
        "hw": _generate_hw_pbr(tex_dir),
        "mrotor": mr_paths,
        "trotor": tr_paths,
        "panels": _generate_cockpit_panels_pbr(tex_dir),
    }


def build(out_glb: str, out_blend: str, tex_dir: str) -> None:
    H.reset_scene()
    tex = generate_h135_textures(tex_dir)

    mat_hull = H.make_pbr_mat("H135_Hull", *tex["hull"], cull_back=True, clearcoat=0.90, coat_rough=0.04, normal_strength=0.60)
    mat_trim = H.make_pbr_mat("H135_Trim", *tex["trim"], cull_back=True, clearcoat=0.90, coat_rough=0.04, normal_strength=0.55)
    mat_interior = H.make_pbr_mat("H135_Interior", *tex["interior"], cull_back=True, normal_strength=0.60)
    mat_hw = H.make_pbr_mat("H135_Hardware", *tex["hw"], cull_back=True, normal_strength=0.55)
    mat_mrotor = H.make_pbr_mat("H135_MainRotor", *tex["mrotor"], cull_back=True, clearcoat=0.35, normal_strength=0.50)
    mat_trotor = H.make_pbr_mat("H135_TailRotor", *tex["trotor"], cull_back=True, clearcoat=0.35, normal_strength=0.50)
    mat_panels = H.make_pbr_mat(
        "H135_CockpitPanels",
        albedo_path=tex["panels"][0], normal_path=tex["panels"][1],
        orm_path=tex["panels"][2], emission_path=tex["panels"][3],
        cull_back=True, normal_strength=0.55, emission_strength=0.0,
    )

    mat_dark = H.make_mat("H135_DarkMetal", color=(0.11, 0.12, 0.14), roughness=0.50, metallic=0.40, cull_back=True)
    mat_steel = H.make_mat("H135_Steel", color=(0.68, 0.71, 0.75), roughness=0.22, metallic=0.88, cull_back=True)
    mat_glass = H.make_mat("H135_Glass", color=(0.12, 0.19, 0.24), roughness=0.03, metallic=0.20, alpha=0.14, cull_back=True)
    mat_gglass = H.make_mat("H135_GaugeGlass", color=(0.76, 0.86, 0.90), roughness=0.04, metallic=0.12, coat=1.0, coat_rough=0.03, alpha=0.10, cull_back=True)
    mat_red = H.make_mat("H135_RedAnod", color=(0.84, 0.12, 0.10), roughness=0.30, metallic=0.36, cull_back=True)
    mat_yellow = H.make_mat("H135_YellowAnod", color=(0.92, 0.72, 0.10), roughness=0.34, metallic=0.24, cull_back=True)
    mat_white = H.make_mat("H135_WhiteTip", color=(0.93, 0.95, 0.96), roughness=0.28, metallic=0.14, cull_back=True)
    mat_leather = H.make_mat("H135_Leather", color=(0.12, 0.12, 0.13), roughness=0.56, metallic=0.06, cull_back=True)
    mat_btn_g = H.make_mat("H135_BtnGreen", color=(0.14, 0.42, 0.22), roughness=0.22, metallic=0.08, emission=(0.24, 0.88, 0.48), emission_strength=0.10, cull_back=True)
    mat_btn_a = H.make_mat("H135_BtnAmber", color=(0.45, 0.26, 0.10), roughness=0.22, metallic=0.08, emission=(1.0, 0.68, 0.36), emission_strength=0.10, cull_back=True)
    mat_oxy = H.make_mat("H135_OxyGreen", color=(0.12, 0.40, 0.24), roughness=0.36, metallic=0.28, cull_back=True)
    mat_visor = H.make_mat("H135_VisorSmoke", color=(0.08, 0.10, 0.13), roughness=0.05, metallic=0.12, alpha=0.44, cull_back=False)

    mats = {
        "hull": mat_hull,
        "trim": mat_trim,
        "interior": mat_interior,
        "hw": mat_hw,
        "mrotor": mat_mrotor,
        "trotor": mat_trotor,
        "panels": mat_panels,
        "dark": mat_dark,
        "steel": mat_steel,
        "glass": mat_glass,
        "gauge_glass": mat_gglass,
        "red": mat_red,
        "yellow": mat_yellow,
        "white": mat_white,
        "leather": mat_leather,
        "btn_green": mat_btn_g,
        "btn_amber": mat_btn_a,
        "oxy_green": mat_oxy,
        "visor_smoke": mat_visor,
    }

    ext_res = EXT.build_h135_exterior(mats, INTERIOR_REGIONS, HW_REGIONS)
    CK.build_h135_cockpit(mats, INTERIOR_REGIONS)

    for obj in bpy.data.objects:
        if obj.type == 'MESH' and not obj.data.uv_layers:
            H.smart_uv_unwrap(obj)

    H.triangulate_all()

    _rasterize_hull_livery_from_mesh(ext_res["hull_objs"], *tex["hull"])

    W.run_safe_ao_bake([
        {
            "name": "h135_hull",
            "objects": ext_res["hull_objs"],
            "material": mat_hull,
            "alb_path": tex["hull"][0],
            "orm_path": tex["hull"][2],
            "width": 1024,
            "height": 512,
            "margin_px": 8,
            "crevice_strength": 0.30,
            "require_non_overlapping": True,
        },
    ], samples=24)

    for m in list(bpy.data.materials):
        if m.users == 0:
            bpy.data.materials.remove(m)

    mesh_objs = [o for o in bpy.data.objects if o.type == 'MESH']
    tris = sum(len(o.data.polygons) for o in mesh_objs)
    total_texels = sum(im.size[0] * im.size[1] for im in bpy.data.images if im.users > 0)
    print(f"[build_h135] Triangles: {tris} | Mesh Objects: {len(mesh_objs)} | Materials: {len(bpy.data.materials)} | Embedded Texels: {total_texels:,}")

    H.save_blend(out_blend)
    H.export_glb(out_glb)


if __name__ == "__main__":
    repo_root = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
    build(
        os.path.join(repo_root, "native", "models", "h135.glb"),
        os.path.join(SCRIPT_DIR, "blend", "h135.blend"),
        os.path.join(SCRIPT_DIR, "textures", "h135"),
    )
