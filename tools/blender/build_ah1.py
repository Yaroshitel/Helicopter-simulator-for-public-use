"""Procedural Blender build script for Bell AH-1W SuperCobra (USMC HMLA-167).

Generates consolidated PBR atlases in tools/blender/textures/ah1/, builds the
AH-1W exterior + tandem cockpit, bakes non-overlapping Cycles AO onto AH1_MainHull
and AH1 cockpit panels, and exports:
  - tools/blender/blend/ah1.blend
  - native/models/ah1.glb

Usage:
  blender -b -P tools/blender/build_ah1.py
"""

from __future__ import annotations

import math
import os
import sys

import bpy
import numpy as np

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import heli_lib as H
import heli_weathered_tex as W
import ah1_exterior as EXT
import ah1_cockpit as CK


INTERIOR_REGIONS = {
    "charcoal": (0.00, 0.50, 0.50, 1.00),
    "vinyl":    (0.50, 0.50, 1.00, 1.00),
    "armor":    (0.00, 0.25, 0.50, 0.50),
    "jambs":    (0.50, 0.25, 1.00, 0.50),
    "liner":    (0.00, 0.00, 0.34, 0.25),
    "fabric":   (0.34, 0.00, 0.68, 0.25),
    "tread":    (0.68, 0.00, 1.00, 0.25),
}

HW_REGIONS = {
    "exhaust":   (0.00, 0.00, 0.50, 1.00),
    "pod_olive": (0.50, 0.00, 1.00, 1.00),
}


def _fill_rect(img: np.ndarray, x0: float, y0: float, x1: float, y1: float, col) -> None:
    h, w = img.shape[:2]
    ix0 = max(0, min(w, int(round(min(x0, x1)))))
    ix1 = max(0, min(w, int(round(max(x0, x1)))))
    iy0 = max(0, min(h, int(round(min(y0, y1)))))
    iy1 = max(0, min(h, int(round(max(y0, y1)))))
    if ix1 > ix0 and iy1 > iy0:
        img[iy0:iy1, ix0:ix1] = col


def _stroke_rect(img: np.ndarray, x0: float, y0: float, x1: float, y1: float, lw: float, col) -> None:
    _fill_rect(img, x0, y0, x1, y0 + lw, col)
    _fill_rect(img, x0, y1 - lw, x1, y1, col)
    _fill_rect(img, x0, y0, x0 + lw, y1, col)
    _fill_rect(img, x1 - lw, y0, x1, y1, col)


def _draw_circle_disc(img: np.ndarray, cx: float, cy: float, r: float, col) -> None:
    h, w = img.shape[:2]
    x0 = max(0, int(math.floor(cx - r - 1)))
    x1 = min(w, int(math.ceil(cx + r + 2)))
    y0 = max(0, int(math.floor(cy - r - 1)))
    y1 = min(h, int(math.ceil(cy + r + 2)))
    if x1 <= x0 or y1 <= y0:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1]
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    mask = np.clip(r + 0.5 - d, 0.0, 1.0)
    if img.ndim == 3:
        img[y0:y1, x0:x1] = img[y0:y1, x0:x1] * (1.0 - mask[:, :, None]) + np.asarray(col, dtype=np.float32) * mask[:, :, None]
    else:
        img[y0:y1, x0:x1] = img[y0:y1, x0:x1] * (1.0 - mask) + float(col) * mask


def _assign_struct_uvs(struct_uv_jobs: list) -> None:
    """Remaps UVs for each (obj, mat_idx, region_key) into consolidated INTERIOR_REGIONS."""
    for obj, slot_idx, reg_key in struct_uv_jobs:
        u0, v0, u1, v1 = INTERIOR_REGIONS[reg_key]
        me = obj.data
        uv_layer = me.uv_layers.active
        if uv_layer is None:
            H.smart_uv_unwrap(obj)
            uv_layer = me.uv_layers.active
        uv_data = uv_layer.data
        polys = [p for p in me.polygons if p.material_index == slot_idx]
        if not polys:
            continue
        umin, vmin = 1e9, 1e9
        umax, vmax = -1e9, -1e9
        for poly in polys:
            for li in poly.loop_indices:
                u, v = uv_data[li].uv
                if u < umin:
                    umin = u
                if u > umax:
                    umax = u
                if v < vmin:
                    vmin = v
                if v > vmax:
                    vmax = v
        du = max(umax - umin, 1e-4)
        dv = max(vmax - vmin, 1e-4)
        pad_u = (u1 - u0) * 0.04
        pad_v = (v1 - v0) * 0.04
        ru0, ru1 = u0 + pad_u, u1 - pad_u
        rv0, rv1 = v0 + pad_v, v1 - pad_v
        for poly in polys:
            for li in poly.loop_indices:
                u, v = uv_data[li].uv
                nu = (u - umin) / du
                nv = (v - vmin) / dv
                uv_data[li].uv = (ru0 + nu * (ru1 - ru0), rv0 + nv * (rv1 - rv0))


def _rasterize_hull_livery_from_mesh(hull_objs: list, alb_path: str, nrm_path: str, orm_path: str) -> None:
    """Rasterizes crisp USMC Ghost Grey TPS livery, rivets, seams & HMLA-167 'TV 08' directly onto lightmap UVs."""
    w, h = 2048, 1024
    x_map = np.zeros((h, w), dtype=np.float32)
    y_map = np.zeros((h, w), dtype=np.float32)
    z_map = np.zeros((h, w), dtype=np.float32)
    nz_map = np.zeros((h, w), dtype=np.float32)
    hit = np.zeros((h, w), dtype=bool)

    for obj in hull_objs:
        me = obj.data
        uv_layer = me.uv_layers.active
        if uv_layer is None:
            continue
        uv_data = uv_layer.data
        verts = me.vertices
        loops = me.loops
        for poly in me.polygons:
            if poly.material_index != 0 or len(poly.loop_indices) < 3:
                continue
            l0, l1, l2 = poly.loop_indices[0], poly.loop_indices[1], poly.loop_indices[2]
            co0 = verts[loops[l0].vertex_index].co
            co1 = verts[loops[l1].vertex_index].co
            co2 = verts[loops[l2].vertex_index].co
            uv0 = uv_data[l0].uv
            uv1 = uv_data[l1].uv
            uv2 = uv_data[l2].uv

            px0, py0 = uv0.x * w, (1.0 - uv0.y) * h
            px1, py1 = uv1.x * w, (1.0 - uv1.y) * h
            px2, py2 = uv2.x * w, (1.0 - uv2.y) * h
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

    # 4-pass island border dilation so mipmaps never bleed background texels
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

    # USMC TPS Two-Tone Ghost Grey (FS 35237 upper / FS 36320 belly & lower flanks)
    top_grey = np.array([0.36, 0.40, 0.45], dtype=np.float32)
    low_grey = np.array([0.45, 0.50, 0.55], dtype=np.float32)
    antiglare = np.array([0.11, 0.12, 0.13], dtype=np.float32)

    img = np.ones((h, w, 3), dtype=np.float32)
    hmap = np.full((h, w), 0.50, dtype=np.float32)
    orm = np.ones((h, w, 3), dtype=np.float32)
    orm[:, :, 1] = 0.64  # Matte USMC tactical paint roughness
    orm[:, :, 2] = 0.14  # Low metallic dielectric coating

    # Subtle weathered grain
    rng = np.random.default_rng(167)
    grain = rng.normal(0.0, 0.014, size=(h // 2, w // 2)).astype(np.float32)
    grain = np.repeat(np.repeat(grain, 2, axis=0), 2, axis=1)

    is_belly = (nz_map < -0.42) | (z_map < 1.38)
    blend = np.clip((z_map - 1.30) / 0.34, 0.0, 1.0)
    for c in range(3):
        img[:, :, c] = np.clip(low_grey[c] * (1.0 - blend) + top_grey[c] * blend + grain, 0.04, 0.96)

    # Anti-glare matte black strip ahead of CPG windscreen
    is_ag = (y_map > 4.26) & (y_map < 4.92) & (z_map > 1.34) & (np.abs(x_map) < 0.25)
    for c in range(3):
        img[:, :, c] = np.where(is_ag, antiglare[c], img[:, :, c])
    orm[:, :, 1] = np.where(is_ag, 0.84, orm[:, :, 1])

    # Crisp panel seams & rivets in 3D aircraft coordinates
    flank = (~is_belly) & (np.abs(x_map) > 0.18)
    for y_seam in (-2.00, -1.35, -0.60, 0.05, 0.85, 1.60, 2.15, 2.62, 3.68, 4.32):
        m = np.abs(y_map - y_seam) < 0.005
        hmap[m] = 0.30
        img[m] *= 0.82
        orm[m, 1] = 0.78
    for z_seam in (1.16, 1.54, 1.90):
        m = flank & (np.abs(z_map - z_seam) < 0.0045)
        hmap[m] = 0.32
        img[m] *= 0.84
        orm[m, 1] = 0.76

    # Tactical dark-grey USMC national star-bar & '08' squadron stencil on nose/flanks
    ew, eh = 384, 160
    emblem = np.zeros((eh, ew, 4), dtype=np.float32)
    t_rgb = (0.19, 0.22, 0.25)
    W.draw_vector_text(emblem, "08", 110, 82, 92.0, color=(*t_rgb, 1.0), aspect_x=0.76, stroke_frac=0.14)
    W.draw_vector_text(emblem, "DANGER", 285, 82, 36.0, color=(0.56, 0.18, 0.16, 1.0), aspect_x=0.78, stroke_frac=0.13)

    u_em = np.where(x_map > 0.0, (y_map - (-0.30)) / 1.10, (0.80 - y_map) / 1.10)
    v_em = (1.72 - z_map) / 0.42
    m_em = flank & (u_em >= 0.0) & (u_em <= 1.0) & (v_em >= 0.0) & (v_em <= 1.0) & (y_map > -0.35) & (y_map < 0.85)
    if np.any(m_em):
        ix = np.clip((u_em[m_em] * (ew - 1)).astype(np.int32), 0, ew - 1)
        iy = np.clip((v_em[m_em] * (eh - 1)).astype(np.int32), 0, eh - 1)
        a_em = emblem[iy, ix, 3]
        for c in range(3):
            cur = img[:, :, c][m_em]
            img[:, :, c][m_em] = cur * (1.0 - a_em) + emblem[iy, ix, c] * a_em

    W.apply_belly_grime(img, orm, is_belly.astype(np.float32), dust_color=(0.30, 0.29, 0.27), intensity=0.22, seed=1672)

    W.write_png(alb_path, img)
    W.write_png(nrm_path, W.height_to_normal(hmap, strength=2.2))
    W.write_png(orm_path, orm)


def _generate_trim_pbr(tex_dir: str) -> tuple[str, str, str]:
    """1024x1024 consolidated trim atlas: USMC Ghost Grey + HMLA-167 2x2 check + 'MARINES' stencil."""
    W_PX, H_PX = 1024, 1024
    alb, hmap, orm = W.make_painted_metal(
        H_PX, W_PX,
        base_rgb=(0.38, 0.42, 0.47),
        dark_rgb=(0.24, 0.27, 0.31),
        rough=0.62, metal=0.16,
        chip_intensity=0.35, grime_intensity=0.22, seed=1673,
    )

    # Bottom-half panel seams
    for sx in (128, 256, 384, 512):
        _fill_rect(alb, sx - 1, 0, sx + 1, H_PX, (0.28, 0.31, 0.36))
        _fill_rect(hmap, sx - 1, 0, sx + 1, H_PX, 0.32)

    # UV rect (0.54, 0.74, 0.74, 0.96) -> v in [0.74, 0.96] -> y_px in [41, 266]
    # HMLA-167 Gunfighter 2x2 red & black squadron checkerboard
    cx0, cy0, cx1, cy1 = int(0.54 * W_PX), int((1.0 - 0.96) * H_PX), int(0.74 * W_PX), int((1.0 - 0.74) * H_PX)
    mx, my = (cx0 + cx1) // 2, (cy0 + cy1) // 2
    red_c = (0.76, 0.12, 0.12)
    blk_c = (0.08, 0.09, 0.10)
    _fill_rect(alb, cx0, cy0, mx, my, red_c)
    _fill_rect(alb, mx, cy0, cx1, my, blk_c)
    _fill_rect(alb, cx0, my, mx, cy1, blk_c)
    _fill_rect(alb, mx, my, cx1, cy1, red_c)
    _stroke_rect(alb, cx0, cy0, cx1, cy1, 3, (0.14, 0.15, 0.17))

    # UV rect (0.54, 0.52, 0.98, 0.70) -> v in [0.52, 0.70] -> y_px in [307, 491]
    # 'MARINES' dark tactical tailboom stencil
    mx0, my0, mx1, my1 = int(0.54 * W_PX), int((1.0 - 0.70) * H_PX), int(0.98 * W_PX), int((1.0 - 0.52) * H_PX)
    _fill_rect(alb, mx0, my0, mx1, my1, (0.38, 0.42, 0.47))
    W.draw_vector_text(
        alb, "MARINES",
        (mx0 + mx1) * 0.5, (my0 + my1) * 0.5, 62.0,
        color=(0.15, 0.17, 0.20), aspect_x=0.76, stroke_frac=0.14,
    )

    return (
        W.write_png(os.path.join(tex_dir, "ah1_trim_alb.png"), alb),
        W.write_png(os.path.join(tex_dir, "ah1_trim_nrm.png"), W.height_to_normal(hmap, strength=2.2)),
        W.write_png(os.path.join(tex_dir, "ah1_trim_orm.png"), orm),
    )


def _generate_interior_pbr(tex_dir: str) -> tuple[str, str, str]:
    """1024x1024 consolidated cockpit structure + AH1_InteriorHull + AH1_FrameJambs PBR atlas."""
    W_PX, H_PX = 1024, 1024
    alb = np.zeros((H_PX, W_PX, 3), dtype=np.float32)
    hmap = np.full((H_PX, W_PX), 0.50, dtype=np.float32)
    orm = np.ones((H_PX, W_PX, 3), dtype=np.float32)

    def reg_slice(key: str):
        u0, v0, u1, v1 = INTERIOR_REGIONS[key]
        x0, x1 = int(round(u0 * W_PX)), int(round(u1 * W_PX))
        y0, y1 = int(round((1.0 - v1) * H_PX)), int(round((1.0 - v0) * H_PX))
        return slice(y0, y1), slice(x0, x1), y1 - y0, x1 - x0

    # Charcoal Matte Cockpit Structure (#1d2126)
    sy, sx, rh, rw = reg_slice("charcoal")
    a, hm, om = W.make_painted_metal(
        rh, rw, base_rgb=(0.115, 0.128, 0.148), dark_rgb=(0.075, 0.085, 0.098),
        rough=0.60, metal=0.18, chip_intensity=0.34, grime_intensity=0.15, seed=1681,
    )
    alb[sy, sx], hmap[sy, sx], orm[sy, sx] = a, hm, om

    # Matte Padded Vinyl Glare Shield
    sy, sx, rh, rw = reg_slice("vinyl")
    a, hm, om = W.make_painted_metal(
        rh, rw, base_rgb=(0.10, 0.105, 0.118), dark_rgb=(0.06, 0.065, 0.074),
        rough=0.68, metal=0.04, chip_intensity=0.04, grime_intensity=0.14, seed=1682,
    )
    alb[sy, sx], hmap[sy, sx], orm[sy, sx] = a, hm, om

    # AH1_InteriorHull Matte Dark Grey Kevlar Armor
    sy, sx, rh, rw = reg_slice("armor")
    a, hm, om = W.make_painted_metal(
        rh, rw, base_rgb=(0.135, 0.148, 0.165), dark_rgb=(0.085, 0.095, 0.110),
        rough=0.62, metal=0.16, chip_intensity=0.28, grime_intensity=0.18, seed=1683,
    )
    alb[sy, sx], hmap[sy, sx], orm[sy, sx] = a, hm, om

    # AH1_FrameJambs Anodized Canopy Cutout Reveals
    sy, sx, rh, rw = reg_slice("jambs")
    a, hm, om = W.make_painted_metal(
        rh, rw, base_rgb=(0.11, 0.12, 0.135), dark_rgb=(0.07, 0.078, 0.088),
        rough=0.52, metal=0.32, chip_intensity=0.38, grime_intensity=0.10, seed=1684,
    )
    alb[sy, sx], hmap[sy, sx], orm[sy, sx] = a, hm, om

    # Ribbed Cockpit Ballistic Liner
    sy, sx, rh, rw = reg_slice("liner")
    a, hm, om = W.make_painted_metal(
        rh, rw, base_rgb=(0.14, 0.155, 0.172), dark_rgb=(0.09, 0.10, 0.115),
        rough=0.78, metal=0.04, chip_intensity=0.05, grime_intensity=0.14, seed=1685,
    )
    yy = np.linspace(0.0, 1.0, rh)[:, None]
    rib = 0.5 + 0.5 * np.sin(yy * math.tau * 8.0)
    a *= (0.86 + 0.14 * rib[:, :, None])
    hm = 0.38 + 0.24 * rib
    alb[sy, sx], hmap[sy, sx], orm[sy, sx] = a, hm, om

    # Olive-Drab Tactical Ballistic Nylon Chair Fabric
    sy, sx, rh, rw = reg_slice("fabric")
    a, hm, om = W.make_painted_metal(
        rh, rw, base_rgb=(0.19, 0.22, 0.17), dark_rgb=(0.13, 0.15, 0.11),
        rough=0.84, metal=0.02, chip_intensity=0.04, grime_intensity=0.16, seed=1686,
    )
    alb[sy, sx], hmap[sy, sx], orm[sy, sx] = a, hm, om

    # Non-Skid Diamond Treadplate Deck
    sy, sx, rh, rw = reg_slice("tread")
    a, hm, om = W.make_treadplate_grime(
        rh, rw, base_rgb=(0.11, 0.12, 0.13), dust_rgb=(0.24, 0.25, 0.24),
        lug_freq=22, scuff_intensity=0.44, dust_intensity=0.22, seed=1687,
    )
    alb[sy, sx], hmap[sy, sx], orm[sy, sx] = a, hm, om

    return (
        W.write_png(os.path.join(tex_dir, "ah1_interior_alb.png"), alb),
        W.write_png(os.path.join(tex_dir, "ah1_interior_nrm.png"), W.height_to_normal(hmap, strength=2.3)),
        W.write_png(os.path.join(tex_dir, "ah1_interior_orm.png"), orm),
    )


def _generate_hw_pbr(tex_dir: str) -> tuple[str, str, str]:
    """512x512 consolidated hardware atlas (heat-blued T700 IR exhaust + olive M261/Hellfire body)."""
    W_PX, H_PX = 512, 512
    alb = np.zeros((H_PX, W_PX, 3), dtype=np.float32)
    hmap = np.full((H_PX, W_PX), 0.50, dtype=np.float32)
    orm = np.ones((H_PX, W_PX, 3), dtype=np.float32)

    # Left half: heat-blued titanium T700 IR exhaust
    a_ex, h_ex, o_ex = W.make_painted_metal(
        H_PX, W_PX // 2, base_rgb=(0.19, 0.17, 0.18), dark_rgb=(0.11, 0.10, 0.12),
        rough=0.36, metal=0.78, chip_intensity=0.22, grime_intensity=0.36, seed=1691,
    )
    alb[:, :W_PX // 2], hmap[:, :W_PX // 2], orm[:, :W_PX // 2] = a_ex, h_ex, o_ex

    # Right half: Olive drab M261 Hydra pod & missile airframe
    a_od, h_od, o_od = W.make_painted_metal(
        H_PX, W_PX // 2, base_rgb=(0.24, 0.28, 0.20), dark_rgb=(0.15, 0.18, 0.12),
        rough=0.58, metal=0.20, chip_intensity=0.35, grime_intensity=0.20, seed=1692,
    )
    alb[:, W_PX // 2:], hmap[:, W_PX // 2:], orm[:, W_PX // 2:] = a_od, h_od, o_od

    return (
        W.write_png(os.path.join(tex_dir, "ah1_hw_alb.png"), alb),
        W.write_png(os.path.join(tex_dir, "ah1_hw_nrm.png"), W.height_to_normal(hmap, strength=2.1)),
        W.write_png(os.path.join(tex_dir, "ah1_hw_orm.png"), orm),
    )


def _generate_cockpit_panel_atlas(tex_dir: str) -> tuple[str, str, str, str]:
    """2048x2048 Cobra matte black tactical panel atlas + NVG emerald-green emission map."""
    W_PX, H_PX = CK.PANEL_ATLAS_W, CK.PANEL_ATLAS_H
    alb = np.full((H_PX, W_PX, 3), (0.09, 0.10, 0.12), dtype=np.float32)
    hmap = np.full((H_PX, W_PX), 0.50, dtype=np.float32)
    orm = np.zeros((H_PX, W_PX, 3), dtype=np.float32)
    orm[:, :, 0] = 1.0
    orm[:, :, 1] = 0.62
    orm[:, :, 2] = 0.12
    em = np.zeros((H_PX, W_PX, 3), dtype=np.float32)

    panel_bg = (0.105, 0.115, 0.132)
    sub_bg = (0.125, 0.138, 0.158)
    edge_hi = (0.28, 0.30, 0.34)
    edge_lo = (0.04, 0.045, 0.052)
    stencil_rgb = (0.90, 0.93, 0.91)
    stencil_dim = (0.64, 0.70, 0.68)
    nvg_grn_rgb = (0.24, 0.88, 0.48)  # NVG #3ee07a emerald green
    amber_rgb = (0.92, 0.70, 0.24)
    red_rgb = (0.90, 0.22, 0.18)

    rng = np.random.default_rng(1699)
    crinkle = rng.normal(0.0, 0.015, size=(H_PX // 2, W_PX // 2)).astype(np.float32)
    crinkle = np.repeat(np.repeat(crinkle, 2, axis=0), 2, axis=1)

    for key, rect in CK.PANEL_RECTS_PX.items():
        x0, y0, w_r, h_r = rect
        _fill_rect(alb, x0, y0, x0 + w_r, y0 + h_r, panel_bg)
        sub_c = alb[y0:y0 + h_r, x0:x0 + w_r]
        sub_c += crinkle[y0:y0 + h_r, x0:x0 + w_r, None]
        np.clip(sub_c, 0.02, 0.98, out=sub_c)
        hmap[y0:y0 + h_r, x0:x0 + w_r] = 0.50 + crinkle[y0:y0 + h_r, x0:x0 + w_r] * 1.4

    def make_mapper(key: str, w_m: float, h_m: float):
        rx, ry, rw, rh = CK.PANEL_RECTS_PX[key]
        sx = rw / w_m
        sy = rh / h_m

        def p2(x_m: float, y_m: float) -> tuple[float, float]:
            return rx + (w_m * 0.5 + x_m) * sx, ry + (h_m * 0.5 - y_m) * sy

        def m2px(x_tl: float, y_tl: float, bw: float, bh: float):
            px0, py0 = p2(x_tl, y_tl)
            return px0, py0, px0 + bw * sx, py0 + bh * sy

        return p2, m2px, sx, sy

    def paint_subplate(bounds_px, title: str, title_h: float = 11.0):
        px0, py0, px1, py1 = bounds_px
        _fill_rect(alb, px0, py0, px1, py1, sub_bg)
        _stroke_rect(alb, px0, py0, px1, py1, 2.0, edge_lo)
        _stroke_rect(alb, px0 + 2, py0 + 2, px1 - 2, py1 - 2, 1.5, edge_hi)
        _fill_rect(hmap, px0 + 2, py0 + 2, px1 - 2, py1 - 2, 0.62)
        for sx_c, sy_c in ((px0 + 9, py0 + 9), (px1 - 9, py0 + 9), (px0 + 9, py1 - 9), (px1 - 9, py1 - 9)):
            _draw_circle_disc(alb, sx_c, sy_c, 3.2, (0.34, 0.37, 0.42))
            _draw_circle_disc(hmap, sx_c, sy_c, 3.2, 0.72)
        if title:
            tw = len(title) * title_h * 0.64 + 14.0
            cx = (px0 + px1) * 0.5
            _fill_rect(alb, cx - tw * 0.5, py0 - title_h * 0.55, cx + tw * 0.5, py0 + title_h * 0.55, panel_bg)
            W.draw_vector_text(alb, title, cx, py0 + 1.0, title_h, color=stencil_rgb, em_img=em)

    def paint_switch_esc(p2, sx: float, x_m: float, y_m: float, lbl: str, up_lbl: str, dn_lbl: str, warn: bool = False, lbl_h: float = 10.0):
        cx, cy = p2(x_m, y_m)
        W.draw_vector_text(alb, lbl, cx, cy - 30.0, lbl_h, color=amber_rgb if warn else stencil_rgb, em_img=em)
        W.draw_vector_text(alb, up_lbl, cx, cy - 19.0, max(7.0, lbl_h * 0.74), color=nvg_grn_rgb, em_img=em)
        W.draw_vector_text(alb, dn_lbl, cx, cy + 20.0, max(7.0, lbl_h * 0.74), color=stencil_dim, em_img=em)
        if warn:
            _stroke_rect(alb, cx - 22, cy - 16, cx + 22, cy + 20, 2.5, red_rgb)
            _stroke_rect(em, cx - 22, cy - 16, cx + 22, cy + 20, 2.5, (0.55, 0.10, 0.08))

    # ---- A. FRONT CLASSIC COBRA PANEL (0.54 x 0.32 m) ----
    p2, m2px, sx, _ = make_mapper("front", 0.54, 0.32)
    paint_subplate(m2px(-0.248, 0.151, 0.496, 0.030), "")
    paint_subplate(m2px(-0.252, 0.114, 0.304, 0.258), "FLIGHT / ENG INST", title_h=12.0)
    paint_subplate(m2px( 0.064, 0.114, 0.192, 0.258), "NTS / WPN CRT", title_h=12.0)
    for gid, gx, gy, gr, lbl in (
        ("mAsi", -0.195,  0.068, 0.036, "IAS"),
        ("mDg",  -0.195, -0.015, 0.036, "HDG"),
        ("mEng", -0.195, -0.098, 0.034, "NG"),
        ("mAi",  -0.095,  0.068, 0.042, "ADI"),
        ("mAlt", -0.095, -0.022, 0.036, "ALT"),
        ("mEgt", -0.095, -0.105, 0.034, "TGT"),
        ("mTrq",  0.012,  0.072, 0.035, "TORQ"),
        ("mTach", 0.012, -0.012, 0.035, "NR/NP"),
        ("mVsi",  0.012, -0.098, 0.034, "VSI"),
    ):
        px, py = p2(gx, gy)
        _draw_circle_disc(alb, px, py, (gr + 0.004) * sx, (0.04, 0.045, 0.055))
        W.draw_vector_text(alb, lbl, px, py - (gr + 0.0075) * sx, 9.5, color=stencil_rgb, em_img=em)

    # Top NTS/WPN CRT header notes above mMfdR
    W.draw_vector_text(alb, "NTS-A / FLIR / STORES", *p2(0.162, 0.088), 11.0, color=nvg_grn_rgb, em_img=em)
    W.draw_vector_text(alb, "BRT  CON  GAIN  SYM", *p2(0.162, -0.118), 9.5, color=stencil_dim, em_img=em)

    # ---- B. LEFT CONSOLE (0.155 x 0.64 m) ----
    p2, m2px, sx, _ = make_mapper("left", 0.155, 0.64)
    paint_subplate(m2px(-0.072,  0.300, 0.144, 0.175), "FUEL / AVIONICS", title_h=10.5)
    paint_subplate(m2px(-0.072,  0.115, 0.144, 0.215), "APU / T700 START", title_h=10.5)
    paint_subplate(m2px(-0.072, -0.105, 0.144, 0.185), "ENG COND LEVERS", title_h=10.0)
    paint_switch_esc(p2, sx, -0.040,  0.245, "FUEL BST", "ON", "OFF", False, 8.5)
    paint_switch_esc(p2, sx,  0.036,  0.245, "FUEL XFR", "ON", "OFF", False, 8.5)
    paint_switch_esc(p2, sx, -0.040,  0.165, "FUEL #1", "OPEN", "OFF", True, 8.5)
    paint_switch_esc(p2, sx,  0.036,  0.165, "FUEL #2", "OPEN", "OFF", True, 8.5)
    W.draw_vector_text(alb, "APU ST", *p2(-0.042,  0.086), 8.5, color=nvg_grn_rgb, em_img=em)
    W.draw_vector_text(alb, "APU SP", *p2( 0.038,  0.086), 8.5, color=amber_rgb, em_img=em)
    W.draw_vector_text(alb, "ENG1  OFF  ENG2", *p2(0.0, 0.025), 8.0, color=stencil_rgb, em_img=em)
    W.draw_vector_text(alb, "START", *p2(-0.042, -0.048), 8.5, color=nvg_grn_rgb, em_img=em)
    W.draw_vector_text(alb, "ABORT", *p2( 0.038, -0.048), 8.5, color=red_rgb, em_img=em)
    W.draw_vector_text(alb, "THROT 1   2", *p2(0.0, -0.128), 9.0, color=amber_rgb, em_img=em)
    W.draw_vector_text(alb, "FLY / IDLE / OFF", *p2(0.0, -0.278), 8.0, color=stencil_dim, em_img=em)

    # ---- C. RIGHT CONSOLE (0.155 x 0.64 m) ----
    p2, m2px, sx, _ = make_mapper("right", 0.155, 0.64)
    paint_subplate(m2px(-0.072,  0.300, 0.144, 0.195), "DC / AC POWER", title_h=10.5)
    paint_subplate(m2px(-0.072,  0.095, 0.144, 0.215), "EXT / NVG LTS", title_h=10.5)
    paint_subplate(m2px(-0.072, -0.130, 0.144, 0.165), "UHF / ICS COM", title_h=10.5)
    paint_switch_esc(p2, sx, -0.038,  0.235, "BATT", "ON", "OFF", False, 9.0)
    paint_switch_esc(p2, sx, -0.038,  0.135, "GEN #1", "ON", "OFF", False, 8.5)
    paint_switch_esc(p2, sx,  0.038,  0.135, "GEN #2", "ON", "OFF", False, 8.5)
    paint_switch_esc(p2, sx, -0.038,  0.025, "BEACON", "ON", "OFF", False, 8.5)
    paint_switch_esc(p2, sx,  0.038,  0.025, "NAV LTS", "BRT", "OFF", False, 8.5)
    paint_switch_esc(p2, sx, -0.038, -0.085, "LDG LT", "ON", "OFF", False, 8.5)
    paint_switch_esc(p2, sx,  0.038, -0.085, "NVG DOME", "BRT", "OFF", False, 8.5)
    W.draw_vector_text(alb, "ARC-210  ICS", *p2(0.0, -0.168), 8.5, color=stencil_dim, em_img=em)

    # ---- D. OVERHEAD CONSOLE (0.34 x 0.12 m) ----
    p2, m2px, sx, _ = make_mapper("overhead", 0.34, 0.12)
    paint_subplate(m2px(-0.162, 0.052, 0.120, 0.104), "HYD SYS", title_h=10.5)
    paint_subplate(m2px( 0.042, 0.052, 0.120, 0.104), "ROTOR BRK", title_h=10.5)
    paint_switch_esc(p2, sx, -0.085, 0.0, "HYD BOOST", "ON", "OFF", False, 9.5)
    paint_switch_esc(p2, sx,  0.085, 0.0, "ROTOR BRK", "REL", "BRK", True, 9.5)

    # ---- E. DATA PLACARDS & CPG TSU ----
    x0, y0, w_r, h_r = CK.PANEL_RECTS_PX["placard_lim"]
    paint_subplate((x0 + 4, y0 + 4, x0 + w_r - 4, y0 + h_r - 4), "")
    W.draw_vector_text(alb, "AH-1W SUPERCOBRA · T700-GE-401", x0 + w_r * 0.5, y0 + 68, 22.0, color=amber_rgb, em_img=em)
    W.draw_vector_text(alb, "MAX GW 14,750 LB · VNE 190 KT · NVG", x0 + w_r * 0.5, y0 + 138, 19.0, color=stencil_rgb, em_img=em)

    x0, y0, w_r, h_r = CK.PANEL_RECTS_PX["placard_rear"]
    paint_subplate((x0 + 4, y0 + 4, x0 + w_r - 4, y0 + h_r - 4), "")
    W.draw_vector_text(alb, "HMLA-167 WARRIORS · USMC", x0 + w_r * 0.5, y0 + 68, 22.0, color=stencil_rgb, em_img=em)
    W.draw_vector_text(alb, "AVIONICS BAY · CIRCUIT BREAKERS", x0 + w_r * 0.5, y0 + 138, 18.0, color=stencil_dim, em_img=em)

    x0, y0, w_r, h_r = CK.PANEL_RECTS_PX["placard_ej"]
    _fill_rect(alb, x0 + 4, y0 + 4, x0 + w_r - 4, y0 + h_r - 4, (0.78, 0.60, 0.10))
    _stroke_rect(alb, x0 + 4, y0 + 4, x0 + w_r - 4, y0 + h_r - 4, 5, (0.07, 0.08, 0.09))
    W.draw_vector_text(alb, "CANOPY JETTISON", x0 + w_r * 0.5, y0 + h_r * 0.5, 22.0, color=(0.05, 0.06, 0.07))

    x0, y0, w_r, h_r = CK.PANEL_RECTS_PX["tsu_panel"]
    paint_subplate((x0 + 8, y0 + 8, x0 + w_r - 8, y0 + h_r - 8), "M65 / NTS TSU")
    W.draw_vector_text(alb, "CPG WEAPONS & FLIR SIGHT", x0 + w_r * 0.5, y0 + 160, 22.0, color=nvg_grn_rgb, em_img=em)
    W.draw_vector_text(alb, "TOW / HELLFIRE / 20MM", x0 + w_r * 0.5, y0 + 280, 20.0, color=stencil_rgb, em_img=em)

    os.makedirs(tex_dir, exist_ok=True)
    alb_p = W.write_png(os.path.join(tex_dir, "ah1_panels_alb.png"), alb)
    h_s = W.downsample_mean(hmap, 2)
    nrm_p = W.write_png(os.path.join(tex_dir, "ah1_panels_nrm.png"), W.height_to_normal(h_s, strength=2.2))
    orm_p = W.write_png(os.path.join(tex_dir, "ah1_panels_orm.png"), W.downsample_mean(orm, 2))
    em_p = W.write_png(os.path.join(tex_dir, "ah1_panels_em.png"), W.downsample_mean(em, 2))
    return alb_p, nrm_p, orm_p, em_p


def generate_ah1_textures(tex_dir: str) -> dict:
    os.makedirs(tex_dir, exist_ok=True)
    # Placeholder 2048x1024 hull maps (overwritten after mesh UV packing)
    h_alb = np.full((1024, 2048, 3), (0.38, 0.42, 0.47), dtype=np.float32)
    h_nrm = np.full((1024, 2048, 3), (0.5, 0.5, 1.0), dtype=np.float32)
    h_orm = np.full((1024, 2048, 3), (1.0, 0.62, 0.14), dtype=np.float32)
    hull_paths = (
        W.write_png(os.path.join(tex_dir, "ah1_hull_alb.png"), h_alb),
        W.write_png(os.path.join(tex_dir, "ah1_hull_nrm.png"), h_nrm),
        W.write_png(os.path.join(tex_dir, "ah1_hull_orm.png"), h_orm),
    )

    r_alb, r_h, r_orm = W.make_rotor_pbr(
        512, base_rgb=(0.14, 0.15, 0.17), le_rgb=(0.44, 0.46, 0.50),
        tip_rgb=(0.90, 0.90, 0.88), stripe_rgb=(0.82, 0.16, 0.12), seed=1678,
    )
    rotor_paths = (
        W.write_png(os.path.join(tex_dir, "ah1_rotor_alb.png"), r_alb),
        W.write_png(os.path.join(tex_dir, "ah1_rotor_nrm.png"), W.height_to_normal(r_h, strength=2.0)),
        W.write_png(os.path.join(tex_dir, "ah1_rotor_orm.png"), r_orm),
    )

    return {
        "hull": hull_paths,
        "trim": _generate_trim_pbr(tex_dir),
        "interior": _generate_interior_pbr(tex_dir),
        "hw": _generate_hw_pbr(tex_dir),
        "rotor": rotor_paths,
        "panels": _generate_cockpit_panel_atlas(tex_dir),
    }


def build(out_path: str, blend_path: str | None = None) -> None:
    H.reset_scene()
    repo_root = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
    tex_dir = os.path.join(repo_root, "tools", "blender", "textures", "ah1")
    tex = generate_ah1_textures(tex_dir)

    # <= 21 materials total (strictly <= 22 budget, ~21.5M raw texels <= 32.0M)
    mat_hull = H.make_pbr_mat("AH1_Hull", *tex["hull"], cull_back=True, normal_strength=0.60)
    mat_trim = H.make_pbr_mat("AH1_Trim", *tex["trim"], cull_back=True, normal_strength=0.55)
    mat_interior = H.make_pbr_mat("AH1_Interior", *tex["interior"], cull_back=True, normal_strength=0.65)
    mat_hw = H.make_pbr_mat("AH1_Hardware", *tex["hw"], cull_back=True, normal_strength=0.55)
    mat_rotor = H.make_pbr_mat("AH1_Rotor", *tex["rotor"], cull_back=True, normal_strength=0.50)
    mat_panels = H.make_pbr_mat(
        "AH1_CockpitPanels",
        albedo_path=tex["panels"][0], normal_path=tex["panels"][1],
        orm_path=tex["panels"][2], emission_path=tex["panels"][3],
        cull_back=True, normal_strength=0.55, emission_strength=0.0,
    )

    mat_dark = H.make_mat("AH1_DarkMetal", color=(0.11, 0.12, 0.14), roughness=0.52, metallic=0.40, cull_back=True)
    mat_steel = H.make_mat("AH1_Steel", color=(0.66, 0.69, 0.72), roughness=0.22, metallic=0.88, cull_back=True)
    mat_glass = H.make_mat("AH1_Glass", color=(0.13, 0.21, 0.26), roughness=0.03, metallic=0.20, alpha=0.18, cull_back=True)
    mat_gglass = H.make_mat("AH1_GaugeGlass", color=(0.76, 0.86, 0.90), roughness=0.04, metallic=0.12, coat=1.0, coat_rough=0.03, alpha=0.10, cull_back=True)
    mat_lens = H.make_mat("AH1_Lens", color=(0.06, 0.15, 0.18), roughness=0.04, metallic=0.88, cull_back=True)
    mat_jam = H.make_mat("AH1_Jammer", color=(0.30, 0.22, 0.14), roughness=0.20, metallic=0.82, cull_back=True)
    mat_band = H.make_mat("AH1_OliveBand", color=(0.82, 0.66, 0.18), roughness=0.40, metallic=0.15, cull_back=True)
    mat_comb = H.make_mat("AH1_SightCombiner", color=(0.24, 0.90, 0.48), roughness=0.02, metallic=0.12, alpha=0.12, cull_back=False)
    mat_ret = H.make_mat("AH1_SightReticle", color=(0.24, 0.90, 0.48), roughness=0.20, metallic=0.0, emission=(0.24, 0.90, 0.48), emission_strength=2.6, cull_back=False)
    mat_red = H.make_mat("AH1_RedAnod", color=(0.82, 0.14, 0.12), roughness=0.30, metallic=0.36, cull_back=True)
    mat_yellow = H.make_mat("AH1_YellowAnod", color=(0.90, 0.70, 0.12), roughness=0.34, metallic=0.24, cull_back=True)
    mat_white = H.make_mat("AH1_WhiteTip", color=(0.93, 0.95, 0.96), roughness=0.28, metallic=0.14, cull_back=True)
    mat_btn_g = H.make_mat("AH1_BtnGreen", color=(0.14, 0.42, 0.22), roughness=0.22, metallic=0.08, emission=(0.24, 0.88, 0.48), emission_strength=0.12, cull_back=True)
    mat_btn_r = H.make_mat("AH1_BtnRed", color=(0.45, 0.10, 0.08), roughness=0.22, metallic=0.08, emission=(1.0, 0.18, 0.10), emission_strength=0.12, cull_back=True)
    mat_visor = H.make_mat("AH1_VisorSmoke", color=(0.08, 0.10, 0.13), roughness=0.05, metallic=0.12, alpha=0.44, cull_back=False)

    mats = {
        "hull": mat_hull,
        "trim": mat_trim,
        "interior": mat_interior,
        "struct": mat_interior,
        "hw": mat_hw,
        "rotor": mat_rotor,
        "panels": mat_panels,
        "dark": mat_dark,
        "steel": mat_steel,
        "glass": mat_glass,
        "gauge_glass": mat_gglass,
        "lens": mat_lens,
        "jammer": mat_jam,
        "band": mat_band,
        "sight_combiner": mat_comb,
        "sight_reticle": mat_ret,
        "red": mat_red,
        "yellow": mat_yellow,
        "white": mat_white,
        "btn_green": mat_btn_g,
        "btn_red": mat_btn_r,
        "visor_smoke": mat_visor,
    }

    ext_res = EXT.build_ah1_exterior(mats, INTERIOR_REGIONS, HW_REGIONS)
    ck_res = CK.build_ah1_cockpit(mats)

    for obj in bpy.data.objects:
        if obj.type == 'MESH' and not obj.data.uv_layers:
            H.smart_uv_unwrap(obj)

    _assign_struct_uvs(ck_res["struct_uv_jobs"])
    H.triangulate_all()

    _rasterize_hull_livery_from_mesh(ext_res["hull_objs"], *tex["hull"])

    W.run_safe_ao_bake([
        {
            "name": "ah1_hull",
            "objects": ext_res["hull_objs"],
            "material": mat_hull,
            "alb_path": tex["hull"][0],
            "orm_path": tex["hull"][2],
            "width": 1024,
            "height": 512,
            "margin_px": 8,
            "crevice_strength": 0.34,
            "require_non_overlapping": True,
        },
        {
            "name": "ah1_cockpit_panels",
            "objects": ck_res["panel_objs"],
            "material": mat_panels,
            "alb_path": tex["panels"][0],
            "orm_path": tex["panels"][2],
            "width": 1024,
            "height": 1024,
            "margin_px": 6,
            "crevice_strength": 0.22,
            "require_non_overlapping": True,
        },
    ], samples=32)

    for m in list(bpy.data.materials):
        if m.users == 0:
            bpy.data.materials.remove(m)

    mesh_objs = [o for o in bpy.data.objects if o.type == 'MESH']
    tris = sum(len(o.data.polygons) for o in mesh_objs)
    total_texels = sum(im.size[0] * im.size[1] for im in bpy.data.images if im.users > 0)
    print(f"[build_ah1] Triangles: {tris} | Mesh Objects: {len(mesh_objs)} | Materials: {len(bpy.data.materials)} | Embedded Texels: {total_texels:,}")

    if blend_path is None:
        blend_path = os.path.join(repo_root, "tools", "blender", "blend", "ah1.blend")
    H.save_blend(blend_path)
    H.export_glb(out_path)


if __name__ == "__main__":
    repo_root = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
    build(os.path.join(repo_root, "native", "models", "ah1.glb"))
