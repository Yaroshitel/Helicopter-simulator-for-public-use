"""Builds a reference-matched, weathered Bell 407GXi (D-HBEN) .blend and .glb in Blender 4.2 LTS.

Generates consolidated pure-NumPy PBR maps via `heli_weathered_tex.py`, builds the
Bell 407GXi exterior (`bell407_exterior.py`) with true BOOLEAN (EXACT) window cutouts,
opaque inward-facing `B407_InteriorHull` + `B407_FrameJambs`, and the Garmin G1000H NXi
glass cockpit + executive VIP club cabin (`bell407_cockpit.py`). Runs safe Cycles AO
baking onto non-overlapping UVs and exports `native/models/bell407.glb`.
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

import bell407_cockpit as CK
import bell407_exterior as EXT
import heli_lib as H
import heli_weathered_tex as W


INTERIOR_REGIONS = {
    "liner":  (0.00, 0.50, 0.50, 1.00),
    "trim":   (0.50, 0.50, 1.00, 1.00),
    "carpet": (0.00, 0.00, 0.50, 0.50),
    "jambs":  (0.50, 0.00, 1.00, 0.50),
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


def _fill_circle(arr: np.ndarray, cx: float, cy: float, r: float, col: tuple[float, float, float]) -> None:
    h, w = arr.shape[:2]
    x0, x1 = max(0, int(cx - r - 2)), min(w, int(cx + r + 3))
    y0, y1 = max(0, int(cy - r - 2)), min(h, int(cy + r + 3))
    if x1 <= x0 or y1 <= y0:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1]
    m = (xx - cx) ** 2 + (yy - cy) ** 2 <= r * r
    arr[y0:y1, x0:x1, :3][m] = col


def _draw_side_text(
    img: np.ndarray, orm: np.ndarray, text: str,
    y_center: float, z_center: float, height_m: float, color_rgb,
    y_min: float, y_max: float, z_min: float, z_max: float,
    v_stbd_0: float, v_stbd_1: float, v_port_0: float, v_port_1: float,
    u0: float = 0.02, u1: float = 0.98,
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
            img, text, cx, cy, max(12.0, px_h),
            color=color_rgb, outline_color=(0.08, 0.14, 0.24),
            aspect_x=0.72, stroke_frac=0.13,
        )


def _generate_hull_pbr(tex_dir: str) -> tuple[str, str, str]:
    """Allocates 2048x1024 D-HBEN main fuselage PBR paths (livery rasterized onto packed UVs post-build)."""
    w, h = 2048, 1024
    img = np.full((h, w, 3), 0.55, dtype=np.float32)
    hmap = np.full((h, w), 0.50, dtype=np.float32)
    orm = np.zeros((h, w, 3), dtype=np.float32)
    orm[:, :, 0] = 1.0
    orm[:, :, 1] = 0.22
    orm[:, :, 2] = 0.24
    return (
        W.write_png(os.path.join(tex_dir, "b407_hull_alb.png"), img),
        W.write_png(os.path.join(tex_dir, "b407_hull_nrm.png"), W.height_to_normal(hmap, strength=2.0)),
        W.write_png(os.path.join(tex_dir, "b407_hull_orm.png"), orm),
    )


def _rasterize_hull_livery_from_mesh(
    hull_objs: list, alb_path: str, nrm_path: str, orm_path: str
) -> None:
    """Rasterizes the D-HBEN livery (sky/royal blue, cheatlines, gold 407, seams/rivets, belly grime)
    onto B407_MainHull's packed non-overlapping UVMap in Blender, then reloads the images."""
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

    # 4-pass dilation into island margins so mipmaps/seams never sample background
    dil_hit = hit.copy()
    for _ in range(4):
        for dy_s, dx_s in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            src_y0 = max(0, -dy_s)
            src_y1 = h - max(0, dy_s)
            dst_y0 = max(0, dy_s)
            dst_y1 = h - max(0, -dy_s)
            src_x0 = max(0, -dx_s)
            src_x1 = w - max(0, dx_s)
            dst_x0 = max(0, dx_s)
            dst_x1 = w - max(0, -dx_s)
            fill = dil_hit[src_y0:src_y1, src_x0:src_x1] & (~dil_hit[dst_y0:dst_y1, dst_x0:dst_x1])
            if np.any(fill):
                x_map[dst_y0:dst_y1, dst_x0:dst_x1][fill] = x_map[src_y0:src_y1, src_x0:src_x1][fill]
                y_map[dst_y0:dst_y1, dst_x0:dst_x1][fill] = y_map[src_y0:src_y1, src_x0:src_x1][fill]
                z_map[dst_y0:dst_y1, dst_x0:dst_x1][fill] = z_map[src_y0:src_y1, src_x0:src_x1][fill]
                nz_map[dst_y0:dst_y1, dst_x0:dst_x1][fill] = nz_map[src_y0:src_y1, src_x0:src_x1][fill]
                dil_hit[dst_y0:dst_y1, dst_x0:dst_x1][fill] = True

    sky_blue = (0.48, 0.65, 0.80)
    royal_blue = (0.10, 0.29, 0.64)
    white_rgb = (0.94, 0.95, 0.96)
    red_rgb = (0.78, 0.10, 0.12)
    gold_rgb = (0.88, 0.74, 0.22)

    img = np.ones((h, w, 3), dtype=np.float32)
    for c in range(3):
        img[:, :, c] = sky_blue[c]
    hmap = np.full((h, w), 0.50, dtype=np.float32)
    orm = np.ones((h, w, 3), dtype=np.float32)
    orm[:, :, 1] = 0.22
    orm[:, :, 2] = 0.24

    belt_z = 1.12 + np.clip((-0.65 - y_map) / 1.40, 0.0, 1.0) * 0.72
    is_belly = (nz_map < -0.50) | ((z_map < 0.74) & (nz_map < -0.15))
    is_royal = (z_map < belt_z) | ((y_map > 2.20) & (z_map < 1.15)) | is_belly
    for c in range(3):
        img[:, :, c] = np.where(is_royal, royal_blue[c], img[:, :, c])

    flank = (~is_belly) & (np.abs(x_map) > 0.18)
    stripe_w = flank & (np.abs(z_map - (belt_z + 0.025)) < 0.018) & (y_map >= -2.05) & (y_map <= 3.06)
    stripe_r = flank & (np.abs(z_map - (belt_z - 0.075)) < 0.010) & (y_map >= -2.05) & (y_map <= 3.06)
    for c in range(3):
        img[:, :, c] = np.where(stripe_w, white_rgb[c], img[:, :, c])
        img[:, :, c] = np.where(stripe_r, red_rgb[c], img[:, :, c])

    # Crisp panel seams & rivets in fuselage 3D frame (y_map, z_map)
    for y_seam in (-1.90, -1.42, -0.92, -0.35, 0.22, 0.78, 1.32, 1.85, 2.38):
        m = np.abs(y_map - y_seam) < 0.0045
        hmap[m] = 0.30
        img[m] *= 0.84
        orm[m, 1] = 0.36
    for z_seam in (0.85, 1.18, 1.56, 1.92):
        m = flank & (np.abs(z_map - z_seam) < 0.0045)
        hmap[m] = 0.32
        img[m] *= 0.86
        orm[m, 1] = 0.35

    W.apply_belly_grime(img, orm, is_belly.astype(np.float32), dust_color=(0.38, 0.37, 0.35), intensity=0.14, seed=4072)
    orm[:, :, 2] = np.where(stripe_w | stripe_r, 0.08, orm[:, :, 2])

    # Render crisp gold '407' emblem canvas and sample onto both flanks cleanly
    ew, eh = 384, 160
    emb = np.zeros((eh, ew, 3), dtype=np.float32)
    emb_mask = np.zeros((eh, ew, 3), dtype=np.float32)
    W.draw_vector_text(
        emb, "407", ew * 0.5, eh * 0.5, 96.0,
        color=gold_rgb, outline_color=(0.08, 0.14, 0.24),
        aspect_x=0.72, stroke_frac=0.13,
    )
    W.draw_vector_text(
        emb_mask, "407", ew * 0.5, eh * 0.5, 96.0,
        color=(1.0, 1.0, 1.0), outline_color=(1.0, 1.0, 1.0),
        aspect_x=0.72, stroke_frac=0.13,
    )
    yc_e, zc_e, hy_e, hz_e = -1.36, 1.34, 0.24, 0.125
    in_y = (y_map >= yc_e - hy_e) & (y_map <= yc_e + hy_e)
    in_z = (z_map >= zc_e - hz_e) & (z_map <= zc_e + hz_e)
    in_e = flank & in_y & in_z
    if np.any(in_e):
        # Right-reading on both flanks: stbd (+X) reads -Y -> +Y; port (-X) reads +Y -> -Y
        u_txt = np.where(x_map >= 0.0, (y_map - (yc_e - hy_e)) / (2.0 * hy_e), ((yc_e + hy_e) - y_map) / (2.0 * hy_e))
        v_txt = 1.0 - (z_map - (zc_e - hz_e)) / (2.0 * hz_e)
        ex = np.clip((u_txt[in_e] * (ew - 1)).astype(np.int32), 0, ew - 1)
        ey = np.clip((v_txt[in_e] * (eh - 1)).astype(np.int32), 0, eh - 1)
        alpha_e = np.clip(emb_mask[ey, ex, 0], 0.0, 1.0)
        for c in range(3):
            img_slice = img[in_e, c]
            img[in_e, c] = img_slice * (1.0 - alpha_e) + emb[ey, ex, c] * alpha_e
        orm[in_e, 2] = orm[in_e, 2] * (1.0 - alpha_e) + 0.52 * alpha_e

    W.write_png(alb_path, np.clip(img, 0.0, 1.0))
    W.write_png(nrm_path, W.height_to_normal(hmap, strength=2.0))
    W.write_png(orm_path, orm)
    for im in bpy.data.images:
        fp = bpy.path.abspath(im.filepath)
        if os.path.normpath(fp) in (os.path.normpath(alb_path), os.path.normpath(nrm_path), os.path.normpath(orm_path)):
            im.reload()


def _generate_trim_pbr(tex_dir: str) -> tuple[str, str, str]:
    """1024x1024 D-HBEN cowling, tailboom, stabilizer, endplates, fins, skids & beanie PBR."""
    w, h = 1024, 1024
    img = np.ones((h, w, 3), dtype=np.float32)
    hmap = np.full((h, w), 0.50, dtype=np.float32)
    orm = np.ones((h, w, 3), dtype=np.float32)

    y_min, y_max = -7.25, 3.12
    z_min, z_max = 0.0, 3.15
    yy, xx = np.mgrid[0:h, 0:w]
    u = xx / float(w - 1)
    v_uv = 1.0 - yy / float(h - 1)
    is_stbd = v_uv >= 0.50
    y_m = np.where(is_stbd, y_min + u * (y_max - y_min), y_max - u * (y_max - y_min))
    tz = np.where(is_stbd, (v_uv - 0.52) / 0.46, v_uv / 0.46)
    z_m = z_min + np.clip(tz, 0.0, 1.0) * (z_max - z_min)

    sky_blue = (0.48, 0.65, 0.80)
    royal_blue = (0.10, 0.29, 0.64)
    white_rgb = (0.94, 0.95, 0.96)

    for c in range(3):
        img[:, :, c] = sky_blue[c]

    is_tail_zone = y_m < -2.05
    is_ventral_sky = (y_m < -5.80) & (z_m < 1.66)
    # Upper engine cowl (y > -2.05, z > 1.92) stays sky_blue; tailboom & endplates are royal_blue!
    is_royal = is_tail_zone & (~is_ventral_sky)
    for c in range(3):
        img[:, :, c] = np.where(is_royal, royal_blue[c], img[:, :, c])

    # White diagonal slash on vertical fin
    fin_stripe = (y_m <= -6.25) & (z_m >= 1.95) & (np.abs((y_m + 6.55) * 0.75 + (z_m - 2.35) * 0.30) < 0.028)
    for c in range(3):
        img[:, :, c] = np.where(fin_stripe, white_rgb[c], img[:, :, c])

    # German flag on sky-blue ventral fin
    gf_x = (y_m >= -6.92) & (y_m <= -6.48)
    for c, val in enumerate((0.06, 0.06, 0.07)):
        img[:, :, c] = np.where(gf_x & (z_m >= 1.34) & (z_m <= 1.42), val, img[:, :, c])
    for c, val in enumerate((0.82, 0.10, 0.10)):
        img[:, :, c] = np.where(gf_x & (z_m >= 1.26) & (z_m < 1.34), val, img[:, :, c])
    for c, val in enumerate((0.95, 0.78, 0.06)):
        img[:, :, c] = np.where(gf_x & (z_m >= 1.18) & (z_m < 1.26), val, img[:, :, c])

    W.apply_panel_seams_and_rivets(
        img, hmap, orm,
        [0.10, 0.22, 0.34, 0.46, 0.58, 0.70, 0.82, 0.92],
        [0.12, 0.26, 0.40, 0.60, 0.74, 0.88],
        rough_base=0.22, metal_base=0.22, chip_strength=0.14, seam_darken=0.16, seed=4073,
    )
    # Dorsal exhaust soot behind stack on both sides of cowling
    u_exh_stbd = (-1.65 - y_min) / (y_max - y_min)
    u_exh_port = 1.0 - u_exh_stbd
    W.apply_exhaust_soot(
        img, orm,
        [
            (u_exh_stbd, 0.12, 0.02, 0.06, 0.04, 0.32),
            (u_exh_port, 0.62, 0.06, 0.02, 0.04, 0.32),
        ],
        seed=4074,
    )

    _draw_side_text(
        img, orm, "D-HBEN", y_center=-3.45, z_center=1.78, height_m=0.23,
        color_rgb=white_rgb, y_min=y_min, y_max=y_max, z_min=z_min, z_max=z_max,
        v_stbd_0=0.52, v_stbd_1=0.98, v_port_0=0.0, v_port_1=0.46, u0=0.0, u1=1.0,
    )

    return (
        W.write_png(os.path.join(tex_dir, "b407_trim_alb.png"), np.clip(img, 0.0, 1.0)),
        W.write_png(os.path.join(tex_dir, "b407_trim_nrm.png"), W.height_to_normal(hmap, strength=2.0)),
        W.write_png(os.path.join(tex_dir, "b407_trim_orm.png"), orm),
    )


def _generate_interior_pbr(tex_dir: str) -> tuple[str, str, str]:
    """2048x1024 executive VIP interior atlas (liner, dark trim, carpet, jambs)."""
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
        rh, rw, base_rgb=(0.76, 0.74, 0.69), diamond_freq=12, grime_intensity=0.06, seed=4081,
    )
    sy, sx, rh, rw = reg_slice("trim")
    alb[sy, sx], hmap[sy, sx], orm[sy, sx] = W.make_painted_metal(
        rh, rw, base_rgb=(0.13, 0.145, 0.165), dark_rgb=(0.08, 0.09, 0.105),
        rough=0.62, metal=0.12, chip_intensity=0.06, grime_intensity=0.08, seed=4082,
    )
    sy, sx, rh, rw = reg_slice("carpet")
    alb[sy, sx], hmap[sy, sx], orm[sy, sx] = W.make_quilted_liner(
        rh, rw, base_rgb=(0.14, 0.145, 0.155), diamond_freq=28, grime_intensity=0.10, seed=4083,
    )
    sy, sx, rh, rw = reg_slice("jambs")
    alb[sy, sx], hmap[sy, sx], orm[sy, sx] = W.make_anodized_krinkle(
        rh, rw, base_rgb=(0.09, 0.10, 0.115), rough=0.58, metal=0.22, wear_amount=0.12, seed=4084,
    )

    return (
        W.write_png(os.path.join(tex_dir, "b407_interior_alb.png"), alb),
        W.write_png(os.path.join(tex_dir, "b407_interior_nrm.png"), W.height_to_normal(hmap, strength=2.0)),
        W.write_png(os.path.join(tex_dir, "b407_interior_orm.png"), orm),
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
    alb[sy, sx], hmap[sy, sx], orm[sy, sx] = W.make_anodized_krinkle(rh, rw, base_rgb=(0.09, 0.10, 0.115), rough=0.54, metal=0.36, wear_amount=0.16, seed=4091)
    sy, sx, rh, rw = reg_slice("steel")
    alb[sy, sx], hmap[sy, sx], orm[sy, sx] = W.make_painted_metal(rh, rw, base_rgb=(0.64, 0.67, 0.70), dark_rgb=(0.48, 0.51, 0.54), rough=0.24, metal=0.88, chip_intensity=0.05, grime_intensity=0.06, seed=4092)
    sy, sx, rh, rw = reg_slice("exhaust")
    alb[sy, sx], hmap[sy, sx], orm[sy, sx] = W.make_painted_metal(rh, rw, base_rgb=(0.44, 0.36, 0.30), dark_rgb=(0.24, 0.20, 0.18), rough=0.42, metal=0.76, chip_intensity=0.08, grime_intensity=0.26, seed=4093)
    sy, sx, rh, rw = reg_slice("rubber")
    alb[sy, sx], hmap[sy, sx], orm[sy, sx] = W.make_anodized_krinkle(rh, rw, base_rgb=(0.07, 0.075, 0.08), rough=0.82, metal=0.04, wear_amount=0.05, seed=4094)

    return (
        W.write_png(os.path.join(tex_dir, "b407_hw_alb.png"), alb),
        W.write_png(os.path.join(tex_dir, "b407_hw_nrm.png"), W.height_to_normal(hmap, strength=2.0)),
        W.write_png(os.path.join(tex_dir, "b407_hw_orm.png"), orm),
    )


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
        rough=0.58, metal=0.18, chip_intensity=0.18, grime_intensity=0.10, seed=4061,
    )
    kr_alb, kr_h, kr_orm = W.make_anodized_krinkle(
        H_PX, W_PX, base_rgb=krinkle, rough=0.72, metal=0.10, grain_amp=0.022, wear_amount=0.08, seed=4062,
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

    def paint_subplate(rect_px, title: str = "", title_h: float = 13.0):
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
        W.draw_vector_text(alb, label, cx, by0 - 9, 10.0, color=stencil, em_img=em)
        W.draw_vector_text(alb, top_t, cx, by0 + 8, 8.0, color=stencil_dim, em_img=em)
        W.draw_vector_text(alb, bot_t, cx, by1 - 8, 8.0, color=(0.56, 0.60, 0.64), em_img=em)

    # A. Front Dashboard (0.76 x 0.36 m)
    p2, m2px, sx, f_rect = make_mapper("front", 0.76, 0.36)
    _stroke_rect(alb, f_rect[0] + 4, f_rect[1] + 4, f_rect[2] - 4, f_rect[3] - 4, 2, charcoal_light)
    paint_subplate(m2px(-0.340, 0.172, 0.680, 0.036))
    paint_subplate(m2px(-0.354, 0.126, 0.278, 0.226), "GDU 1050H PFD", title_h=11.0)
    paint_subplate(m2px(-0.072, 0.126, 0.144, 0.226), "STBY", title_h=11.0)
    paint_subplate(m2px( 0.076, 0.126, 0.278, 0.226), "GDU 1050H MFD", title_h=11.0)
    paint_subplate(m2px(-0.354,-0.104, 0.708, 0.068))
    W.draw_vector_text(alb, "ROTOR BRK", *p2(-0.300, -0.109), 9.5, color=(0.95, 0.45, 0.40), em_img=em)
    for cid, sxm, lbl in (
        ("batt", -0.215, "BATT"), ("mgenL", -0.130, "GEN"), ("mhyd", -0.045, "HYD"),
        ("mbeacon", 0.045, "BCN"), ("nav", 0.130, "NAV"), ("ldg", 0.215, "LDG"), ("dome", 0.300, "DOME"),
    ):
        paint_sw(p2, sx, sxm, -0.138, lbl)

    # B. Pedestal (0.21 x 0.44 m)
    p2, m2px, sx, _ = make_mapper("pedestal", 0.21, 0.44)
    paint_subplate(m2px(-0.096,  0.208, 0.192, 0.278), "GARMIN G1000H", title_h=10.0)
    paint_subplate(m2px(-0.096, -0.080, 0.192, 0.128), "FADEC / FUEL", title_h=10.0)
    paint_sw(p2, sx, -0.068, -0.145, "BOOST")
    paint_sw(p2, sx, -0.022, -0.145, "FUEL V", "OPEN", "SHUT", guarded=True)
    paint_sw(p2, sx,  0.024, -0.145, "START", "CRNK", "OFF")
    W.draw_vector_text(alb, "COND", *p2(0.068, -0.106), 9.5, color=amber, em_img=em)
    W.draw_vector_text(alb, "AUTO", *p2(0.068, -0.124), 8.0, color=stencil, em_img=em)
    W.draw_vector_text(alb, "STOP", *p2(0.068, -0.180), 8.0, color=(0.95, 0.45, 0.42), em_img=em)

    # C. Placards
    px0, py0, px1, py1 = CK.PANEL_RECTS_PX["placard_lim"]
    paint_subplate((px0 + 4, py0 + 4, px1 - 4, py1 - 4))
    W.draw_vector_text(alb, "BELL 407GXi · G1000H NXi", (px0 + px1) * 0.5, py0 + 38, 16.0, color=amber, em_img=em)
    W.draw_vector_text(alb, "VNE 140 KT · RR 250-C47E", (px0 + px1) * 0.5, py0 + 82, 14.0, color=stencil, em_img=em)

    px0, py0, px1, py1 = CK.PANEL_RECTS_PX["placard_rear"]
    paint_subplate((px0 + 4, py0 + 4, px1 - 4, py1 - 4))
    W.draw_vector_text(alb, "BELL 407GXi EXECUTIVE", (px0 + px1) * 0.5, py0 + 38, 16.0, color=stencil, em_img=em)
    W.draw_vector_text(alb, "EMERGENCY EXIT · DOORS", (px0 + px1) * 0.5, py0 + 82, 14.0, color=(0.95, 0.45, 0.42), em_img=em)

    os.makedirs(tex_dir, exist_ok=True)
    return (
        W.write_png(os.path.join(tex_dir, "b407_panels_alb.png"), alb),
        W.write_png(os.path.join(tex_dir, "b407_panels_nrm.png"), W.height_to_normal(W.downsample_mean(hmap, 2), strength=2.2)),
        W.write_png(os.path.join(tex_dir, "b407_panels_orm.png"), W.downsample_mean(orm, 2)),
        W.write_png(os.path.join(tex_dir, "b407_panels_em.png"), W.downsample_mean(em, 2)),
    )


def generate_bell407_textures(tex_dir: str) -> dict:
    os.makedirs(tex_dir, exist_ok=True)
    r_alb, r_h, r_orm = W.make_rotor_pbr(
        512, base_rgb=(0.80, 0.82, 0.84), le_rgb=(0.48, 0.50, 0.54),
        tip_rgb=(0.94, 0.94, 0.92), stripe_rgb=(0.78, 0.12, 0.12), seed=4079,
    )
    rotor_paths = (
        W.write_png(os.path.join(tex_dir, "b407_rotor_alb.png"), r_alb),
        W.write_png(os.path.join(tex_dir, "b407_rotor_nrm.png"), W.height_to_normal(r_h, strength=1.8)),
        W.write_png(os.path.join(tex_dir, "b407_rotor_orm.png"), r_orm),
    )
    return {
        "hull": _generate_hull_pbr(tex_dir),
        "trim": _generate_trim_pbr(tex_dir),
        "interior": _generate_interior_pbr(tex_dir),
        "hw": _generate_hw_pbr(tex_dir),
        "rotor": rotor_paths,
        "panels": _generate_cockpit_panels_pbr(tex_dir),
    }


def build(out_glb: str, out_blend: str, tex_dir: str) -> None:
    H.reset_scene()
    tex = generate_bell407_textures(tex_dir)

    mat_hull = H.make_pbr_mat("B407_Hull", *tex["hull"], cull_back=True, clearcoat=0.88, coat_rough=0.04, normal_strength=0.60)
    mat_trim = H.make_pbr_mat("B407_Trim", *tex["trim"], cull_back=True, clearcoat=0.88, coat_rough=0.04, normal_strength=0.55)
    mat_interior = H.make_pbr_mat("B407_Interior", *tex["interior"], cull_back=True, normal_strength=0.60)
    mat_hw = H.make_pbr_mat("B407_Hardware", *tex["hw"], cull_back=True, normal_strength=0.55)
    mat_rotor = H.make_pbr_mat("B407_Rotor", *tex["rotor"], cull_back=True, clearcoat=0.35, normal_strength=0.50)
    mat_panels = H.make_pbr_mat(
        "B407_CockpitPanels",
        albedo_path=tex["panels"][0], normal_path=tex["panels"][1],
        orm_path=tex["panels"][2], emission_path=tex["panels"][3],
        cull_back=True, normal_strength=0.55, emission_strength=0.0,
    )

    mat_dark = H.make_mat("B407_DarkMetal", color=(0.11, 0.12, 0.14), roughness=0.50, metallic=0.40, cull_back=True)
    mat_steel = H.make_mat("B407_Steel", color=(0.68, 0.71, 0.75), roughness=0.22, metallic=0.88, cull_back=True)
    mat_glass = H.make_mat("B407_Glass", color=(0.12, 0.19, 0.24), roughness=0.03, metallic=0.20, alpha=0.14, cull_back=True)
    mat_gglass = H.make_mat("B407_GaugeGlass", color=(0.76, 0.86, 0.90), roughness=0.04, metallic=0.12, coat=1.0, coat_rough=0.03, alpha=0.10, cull_back=True)
    mat_red = H.make_mat("B407_RedAnod", color=(0.82, 0.14, 0.12), roughness=0.30, metallic=0.36, cull_back=True)
    mat_yellow = H.make_mat("B407_YellowAnod", color=(0.90, 0.70, 0.12), roughness=0.34, metallic=0.24, cull_back=True)
    mat_white = H.make_mat("B407_WhiteTip", color=(0.93, 0.95, 0.96), roughness=0.28, metallic=0.14, cull_back=True)
    mat_leather = H.make_mat("B407_Leather", color=(0.12, 0.11, 0.10), roughness=0.56, metallic=0.06, cull_back=True)
    mat_btn_g = H.make_mat("B407_BtnGreen", color=(0.14, 0.42, 0.22), roughness=0.22, metallic=0.08, emission=(0.24, 0.88, 0.48), emission_strength=0.10, cull_back=True)
    mat_btn_a = H.make_mat("B407_BtnAmber", color=(0.45, 0.26, 0.10), roughness=0.22, metallic=0.08, emission=(1.0, 0.68, 0.36), emission_strength=0.10, cull_back=True)
    mat_visor = H.make_mat("B407_VisorSmoke", color=(0.08, 0.10, 0.13), roughness=0.05, metallic=0.12, alpha=0.44, cull_back=False)

    mats = {
        "hull": mat_hull,
        "trim": mat_trim,
        "interior": mat_interior,
        "hw": mat_hw,
        "rotor": mat_rotor,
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
        "visor_smoke": mat_visor,
    }

    ext_res = EXT.build_bell407_exterior(mats, INTERIOR_REGIONS, HW_REGIONS)
    ck_res = CK.build_bell407_cockpit(mats, INTERIOR_REGIONS)

    for obj in bpy.data.objects:
        if obj.type == 'MESH' and not obj.data.uv_layers:
            H.smart_uv_unwrap(obj)

    H.triangulate_all()

    _rasterize_hull_livery_from_mesh(ext_res["hull_objs"], *tex["hull"])

    W.run_safe_ao_bake([
        {
            "name": "b407_hull",
            "objects": ext_res["hull_objs"],
            "material": mat_hull,
            "alb_path": tex["hull"][0],
            "orm_path": tex["hull"][2],
            "width": 1024,
            "height": 512,
            "margin_px": 8,
            "crevice_strength": 0.32,
            "require_non_overlapping": True,
        },
    ], samples=24)

    for m in list(bpy.data.materials):
        if m.users == 0:
            bpy.data.materials.remove(m)

    mesh_objs = [o for o in bpy.data.objects if o.type == 'MESH']
    tris = sum(len(o.data.polygons) for o in mesh_objs)
    total_texels = sum(im.size[0] * im.size[1] for im in bpy.data.images if im.users > 0)
    print(f"[build_bell407] Triangles: {tris} | Mesh Objects: {len(mesh_objs)} | Materials: {len(bpy.data.materials)} | Embedded Texels: {total_texels:,}")

    H.save_blend(out_blend)
    H.export_glb(out_glb)


if __name__ == "__main__":
    repo_root = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
    build(
        os.path.join(repo_root, "native", "models", "bell407.glb"),
        os.path.join(SCRIPT_DIR, "blend", "bell407.blend"),
        os.path.join(SCRIPT_DIR, "textures", "bell407"),
    )
