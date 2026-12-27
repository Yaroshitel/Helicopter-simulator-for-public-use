"""Builds the weathered Robinson R44 Raven II (G-OJAZ) .blend and .glb in Blender 4.2.23 LTS.

Generates pure-NumPy weathered PBR maps via `heli_weathered_tex.py`, builds the sculpted R44
exterior with true BOOLEAN (EXACT) window cutouts, opaque inward-facing R44_InteriorHull,
R44_FrameJambs, double-walled clearcoat glazing (`r44_exterior.py`), and 4-seat leather cabin
+ 16-dial stepped analog + Garmin cockpit (`r44_cockpit.py`), runs safe Cycles AO baking onto
non-overlapping UVs, and exports `native/models/r44.glb` within Forward+ budgets.
"""

from __future__ import annotations

import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import bpy
import numpy as np

import heli_lib as H
import heli_weathered_tex as W
import r44_cockpit as CK
import r44_exterior as EXT


# ---------------------------------------------------------------------------
# PURE-NUMPY R44 COCKPIT, STRUCT, ROTOR & STINGER PBR GENERATORS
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


def _generate_cockpit_panel_atlas(tex_dir: str) -> tuple[str, str, str, str]:
    W_PX, H_PX = CK.PANEL_ATLAS_W, CK.PANEL_ATLAS_H
    charcoal_rgb = (34 / 255.0, 38 / 255.0, 44 / 255.0)
    charcoal_dark = (22 / 255.0, 25 / 255.0, 30 / 255.0)
    charcoal_light = (52 / 255.0, 58 / 255.0, 66 / 255.0)
    krinkle_rgb = (24 / 255.0, 28 / 255.0, 34 / 255.0)
    well_rgb = (4 / 255.0, 5 / 255.0, 7 / 255.0)
    stencil_rgb = (238 / 255.0, 242 / 255.0, 246 / 255.0)
    stencil_dim = (180 / 255.0, 190 / 255.0, 200 / 255.0)
    amber_rgb = (1.0, 0.72, 0.24)

    alb, hmap, orm = W.make_painted_metal(
        H_PX, W_PX, base_rgb=charcoal_rgb, dark_rgb=charcoal_dark,
        rough=0.60, metal=0.14, chip_intensity=0.18, grime_intensity=0.10, seed=4451,
    )
    kr_alb, kr_h, kr_orm = W.make_anodized_krinkle(
        H_PX, W_PX, base_rgb=krinkle_rgb, rough=0.72, metal=0.10, grain_amp=0.024, wear_amount=0.10, seed=4452,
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

    def paint_krinkle_subplate(rect_px: tuple[int, int, int, int], title: str = "", title_h: float = 11.0) -> None:
        rx0, ry0, rx1, ry1 = rect_px
        sx0, sx1 = max(2, rx0), min(W_PX - 2, rx1)
        sy0, sy1 = max(2, ry0), min(H_PX - 2, ry1)
        _fill_rect(alb, sx0 - 4, sy0 - 4, sx1 + 4, sy1 + 4, (0.04, 0.05, 0.06))
        alb[sy0:sy1, sx0:sx1] = kr_alb[sy0:sy1, sx0:sx1]
        hmap[sy0:sy1, sx0:sx1] = kr_h[sy0:sy1, sx0:sx1]
        orm[sy0:sy1, sx0:sx1] = kr_orm[sy0:sy1, sx0:sx1]
        _stroke_rect(alb, sx0, sy0, sx1, sy1, 2, (0.26, 0.29, 0.33))
        if title:
            tx = (sx0 + sx1) * 0.5
            ty = sy0 + title_h * 0.8 + 4
            tw = len(title) * title_h * 0.84 + 14
            _fill_rect(alb, int(tx - tw * 0.5), int(ty - title_h * 0.7), int(tx + tw * 0.5), int(ty + title_h * 0.7), charcoal_dark)
            W.draw_vector_text(alb, title, tx, ty, title_h, color=stencil_rgb, em_img=em)

    def paint_switch_esc(p2, sx: float, xm: float, ym: float, label: str, top_t: str = "ON", bot_t: str = "OFF", guarded: bool = False) -> None:
        cx, cy = p2(xm, ym)
        bw = (0.036 if guarded else 0.030) * sx
        bh = 0.044 * sx
        bx0, by0, bx1, by1 = int(cx - bw * 0.5), int(cy - bh * 0.5), int(cx + bw * 0.5), int(cy + bh * 0.5)
        _fill_rect(alb, bx0, by0, bx1, by1, (0.05, 0.06, 0.07))
        _stroke_rect(alb, bx0, by0, bx1, by1, 2, (0.85, 0.67, 0.14) if guarded else (0.34, 0.38, 0.42))
        W.draw_vector_text(alb, label, cx, by0 - 11.0, 10.5, color=stencil_rgb, em_img=em)
        W.draw_vector_text(alb, top_t, cx, by0 + 8.0, 7.5, color=stencil_dim, em_img=em)
        W.draw_vector_text(alb, bot_t, cx, by1 - 8.0, 7.5, color=(0.56, 0.60, 0.64), em_img=em)

    # A. Front Dashboard (0.80 x 0.42 m)
    p2, m2px, sx, f_rect = make_mapper("front", 0.80, 0.42)
    _stroke_rect(alb, f_rect[0] + 4, f_rect[1] + 4, f_rect[2] - 4, f_rect[3] - 4, 2, charcoal_light)
    paint_krinkle_subplate(m2px(-0.388,  0.200, 0.776, 0.040), "")
    paint_krinkle_subplate(m2px(-0.365,  0.150, 0.455, 0.238), "FLIGHT INSTRUMENTS", title_h=10.5)
    paint_krinkle_subplate(m2px( 0.102,  0.150, 0.292, 0.175), "ENGINE - FUEL", title_h=10.5)
    paint_krinkle_subplate(m2px(-0.388, -0.095, 0.776, 0.105), "ELECTRICAL - LIGHTS - IGNITION", title_h=10.0)
    for _, gx, gy, gr in CK.FRONT_GAUGES:
        cx, cy = p2(gx, gy)
        _fill_circle(alb, cx, cy, gr * sx, well_rgb)
    sw_lab = {"avion": "AVION", "ldg": "LDG", "nav": "NAV", "dome": "DOME", "strobe": "STRB"}
    for cid, sx_m in CK.FRONT_SWX:
        is_cl = (cid == "clutch")
        paint_switch_esc(p2, sx, sx_m, -0.145, sw_lab.get(cid, cid.upper()), "ENG" if is_cl else "ON", "DIS" if is_cl else "OFF", is_cl)
    kx, ky = p2(0.27, -0.14)
    _fill_circle(alb, kx, ky, 32, (0.06, 0.07, 0.08))
    W.draw_vector_text(alb, "IGNITION", kx, ky + 36, 10.0, color=amber_rgb, em_img=em)

    # B. Pedestal (0.30 x 0.40 m)
    p2, m2px, sx, _ = make_mapper("pedestal", 0.30, 0.40)
    paint_krinkle_subplate(m2px(-0.142,  0.192, 0.284, 0.246), "")
    paint_krinkle_subplate(m2px(-0.142, -0.062, 0.284, 0.130), "")
    W.draw_vector_text(alb, "MIXTURE",     *p2(-0.08, -0.076), 10.0, color=stencil_rgb, em_img=em)
    W.draw_vector_text(alb, "CARB HEAT",   *p2( 0.08, -0.076), 10.0, color=stencil_rgb, em_img=em)
    W.draw_vector_text(alb, "FUEL VALVE",  *p2(-0.08, -0.138), 10.0, color=stencil_rgb, em_img=em)
    W.draw_vector_text(alb, "ROTOR BRAKE", *p2( 0.08, -0.138), 10.0, color=stencil_rgb, em_img=em)

    # C. Console & Aft CB Plates + Placards
    for key, title in (("console_cb", "CIRCUIT BREAKERS"), ("aft_cb", "ELT / AFT CB")):
        x0, y0, x1, y1 = CK.PANEL_RECTS_PX[key]
        paint_krinkle_subplate((x0 + 4, y0 + 4, x1 - 4, y1 - 4), title, title_h=14.0)

    x0, y0, x1, y1 = CK.PANEL_RECTS_PX["placard_lim"]
    paint_krinkle_subplate((x0 + 4, y0 + 4, x1 - 4, y1 - 4), "")
    W.draw_vector_text(alb, "ROBINSON R44 RAVEN II", (x0 + x1) * 0.5, y0 + 36, 17.0, color=amber_rgb, em_img=em)
    W.draw_vector_text(alb, "VNE 130 KT  RPM 101-102%", (x0 + x1) * 0.5, y0 + 78, 14.0, color=stencil_rgb, em_img=em)

    x0, y0, x1, y1 = CK.PANEL_RECTS_PX["placard_lowg"]
    _fill_rect(alb, x0 + 4, y0 + 4, x1 - 4, y1 - 4, (0.82, 0.62, 0.12))
    _stroke_rect(alb, x0 + 4, y0 + 4, x1 - 4, y1 - 4, 3, (0.06, 0.07, 0.08))
    W.draw_vector_text(alb, "CAUTION LOW-G", (x0 + x1) * 0.5, y0 + 36, 17.0, color=(0.06, 0.07, 0.08))
    W.draw_vector_text(alb, "AVOID ABRUPT FWD CYCLIC", (x0 + x1) * 0.5, y0 + 78, 13.0, color=(0.06, 0.07, 0.08))

    x0, y0, x1, y1 = CK.PANEL_RECTS_PX["placard_rear"]
    paint_krinkle_subplate((x0 + 4, y0 + 4, x1 - 4, y1 - 4), "")
    W.draw_vector_text(alb, "ROBINSON R44 RAVEN II", (x0 + x1) * 0.5, y0 + 36, 16.0, color=amber_rgb, em_img=em)
    W.draw_vector_text(alb, "BAGGAGE MAX 50 LB PER SEAT", (x0 + x1) * 0.5, y0 + 78, 13.0, color=stencil_rgb, em_img=em)

    os.makedirs(tex_dir, exist_ok=True)
    alb_p = W.write_png(os.path.join(tex_dir, "r44_panels_alb.png"), alb)
    nrm_p = W.write_png(os.path.join(tex_dir, "r44_panels_nrm.png"), W.height_to_normal(W.downsample_mean(hmap, 2), strength=2.2))
    orm_p = W.write_png(os.path.join(tex_dir, "r44_panels_orm.png"), W.downsample_mean(orm, 2))
    em_p = W.write_png(os.path.join(tex_dir, "r44_panels_em.png"), W.downsample_mean(em, 2))
    return alb_p, nrm_p, orm_p, em_p


def _generate_cockpit_struct_textures(tex_dir: str) -> tuple[str, str, str]:
    W_PX, H_PX = 2048, 1024
    alb = np.zeros((H_PX, W_PX, 3), dtype=np.float32)
    hmap = np.full((H_PX, W_PX), 0.50, dtype=np.float32)
    orm = np.ones((H_PX, W_PX, 3), dtype=np.float32)

    def reg_slice(key: str):
        u0, v0, u1, v1 = CK.STRUCT_REGIONS[key]
        x0, x1 = int(round(u0 * W_PX)), int(round(u1 * W_PX))
        y0, y1 = int(round((1.0 - v1) * H_PX)), int(round((1.0 - v0) * H_PX))
        return slice(y0, y1), slice(x0, x1), y1 - y0, x1 - x0

    # Charcoal structural metal & window jambs
    sy, sx, rh, rw = reg_slice("charcoal")
    a, hm, om = W.make_painted_metal(
        rh, rw, base_rgb=(0.12, 0.135, 0.16), dark_rgb=(0.08, 0.09, 0.11),
        rough=0.58, metal=0.18, chip_intensity=0.22, grime_intensity=0.12, seed=4461,
    )
    alb[sy, sx], hmap[sy, sx], orm[sy, sx] = a, hm, om

    # Charcoal lower vinyl trim & glare shield
    sy, sx, rh, rw = reg_slice("vinyl")
    a, hm, om = W.make_painted_metal(
        rh, rw, base_rgb=(0.14, 0.15, 0.17), dark_rgb=(0.09, 0.10, 0.12),
        rough=0.72, metal=0.04, chip_intensity=0.0, grime_intensity=0.14, seed=4462,
    )
    alb[sy, sx], hmap[sy, sx], orm[sy, sx] = a, hm, om

    # Stitched saddle leather for 4 chairs
    sy, sx, rh, rw = reg_slice("leather")
    a, hm, om = W.make_painted_metal(
        rh, rw, base_rgb=(0.35, 0.27, 0.20), dark_rgb=(0.24, 0.18, 0.13),
        rough=0.52, metal=0.02, chip_intensity=0.0, grime_intensity=0.12, seed=4463,
    )
    alb[sy, sx], hmap[sy, sx], orm[sy, sx] = a, hm, om

    # Woven dark charcoal aviation carpet floor
    sy, sx, rh, rw = reg_slice("carpet")
    a, hm, om = W.make_quilted_liner(rh, rw, base_rgb=(0.14, 0.15, 0.17), diamond_freq=18, grime_intensity=0.16, seed=4464)
    om[:, :, 1] = np.clip(om[:, :, 1] + 0.08, 0.72, 0.96)
    alb[sy, sx], hmap[sy, sx], orm[sy, sx] = a, hm, om

    # Light-warm grey acoustic ceiling liner
    sy, sx, rh, rw = reg_slice("liner")
    a, hm, om = W.make_quilted_liner(rh, rw, base_rgb=(0.56, 0.55, 0.52), diamond_freq=12, grime_intensity=0.10, seed=4465)
    alb[sy, sx], hmap[sy, sx], orm[sy, sx] = a, hm, om

    # Skid / tubular hardware dark painted metal
    sy, sx, rh, rw = reg_slice("hardware")
    a, hm, om = W.make_painted_metal(
        rh, rw, base_rgb=(0.12, 0.13, 0.15), dark_rgb=(0.08, 0.09, 0.10),
        rough=0.44, metal=0.28, chip_intensity=0.26, grime_intensity=0.16, seed=4466,
    )
    alb[sy, sx], hmap[sy, sx], orm[sy, sx] = a, hm, om

    return (
        W.write_png(os.path.join(tex_dir, "r44_struct_alb.png"), alb),
        W.write_png(os.path.join(tex_dir, "r44_struct_nrm.png"), W.height_to_normal(hmap, strength=2.1)),
        W.write_png(os.path.join(tex_dir, "r44_struct_orm.png"), orm),
    )


def _generate_rotor_and_stinger_textures(tex_dir: str) -> tuple[tuple[str, str, str], tuple[str, str, str], tuple[str, str, str]]:
    os.makedirs(tex_dir, exist_ok=True)
    # Main rotor (256x1024): dark grey + yellow/white high-vis tip
    h, w = 256, 1024
    grain = W.fbm2d(h, w, base_freq=24, octaves=4, seed=4471)
    img = np.ones((h, w, 3), dtype=np.float32)
    for c, v in enumerate((0.22, 0.23, 0.25)):
        img[:, :, c] = v + (grain - 0.5) * 0.03
    le_h = int(h * 0.14)
    img[:le_h, :, :] = 0.52 + (grain[:le_h, :, None] - 0.5) * 0.04
    hmap = np.full((h, w), 0.5, dtype=np.float32)
    hmap[le_h, :] = 0.25
    u0, u1 = int(w * 0.72), int(w * 0.88)
    img[:, u0:u1, :] = (0.94, 0.72, 0.12)
    img[:, u1:, :] = (0.94, 0.94, 0.92)
    orm = np.ones((h, w, 3), dtype=np.float32)
    orm[:, :, 0] = 0.96
    orm[:, :, 1] = 0.30 + (grain - 0.5) * 0.06
    orm[:, :, 2] = 0.22
    orm[:le_h, :, 2] = 0.78
    orm[:, u0:, 2] = 0.06
    mr_paths = (
        W.write_png(os.path.join(tex_dir, "r44_mrotor_alb.png"), np.clip(img, 0, 1)),
        W.write_png(os.path.join(tex_dir, "r44_mrotor_nrm.png"), W.height_to_normal(hmap, 2.0)),
        W.write_png(os.path.join(tex_dir, "r44_mrotor_orm.png"), orm),
    )

    # Tail rotor (128x512): crisp black & white warning stripes
    ht, wt = 128, 512
    gt = W.fbm2d(ht, wt, base_freq=18, octaves=3, seed=4472)
    yy, xx = np.mgrid[0:ht, 0:wt]
    stripe_phase = ((xx / float(wt) * 5.0 + yy / float(ht) * 0.35) % 1.0) < 0.5
    img_t = np.ones((ht, wt, 3), dtype=np.float32)
    for c in range(3):
        img_t[:, :, c] = np.where(stripe_phase, 0.92, 0.08) + (gt - 0.5) * 0.03
    img_t[:, :int(wt * 0.16), :] = (0.14, 0.15, 0.16)
    orm_t = np.ones((ht, wt, 3), dtype=np.float32)
    orm_t[:, :, 0] = 0.96
    orm_t[:, :, 1] = 0.28 + (gt - 0.5) * 0.06
    orm_t[:, :, 2] = 0.10
    tr_paths = (
        W.write_png(os.path.join(tex_dir, "r44_trotor_alb.png"), np.clip(img_t, 0, 1)),
        W.write_png(os.path.join(tex_dir, "r44_trotor_nrm.png"), W.height_to_normal(np.full((ht, wt), 0.5, dtype=np.float32), 1.8)),
        W.write_png(os.path.join(tex_dir, "r44_trotor_orm.png"), orm_t),
    )

    # Stinger (128x512): red & white stripes
    gs = W.fbm2d(ht, wt, base_freq=16, octaves=3, seed=4473)
    red = ((xx / float(wt) * 10.0) % 1.0) < 0.5
    img_s = np.ones((ht, wt, 3), dtype=np.float32)
    img_s[:, :, 0] = np.where(red, 0.84, 0.94) + (gs - 0.5) * 0.03
    img_s[:, :, 1] = np.where(red, 0.10, 0.94) + (gs - 0.5) * 0.03
    img_s[:, :, 2] = np.where(red, 0.09, 0.92) + (gs - 0.5) * 0.03
    orm_s = np.ones((ht, wt, 3), dtype=np.float32)
    orm_s[:, :, 0] = 0.95
    orm_s[:, :, 1] = 0.28
    orm_s[:, :, 2] = 0.15
    stg_paths = (
        W.write_png(os.path.join(tex_dir, "r44_stinger_alb.png"), np.clip(img_s, 0, 1)),
        W.write_png(os.path.join(tex_dir, "r44_stinger_nrm.png"), W.height_to_normal(np.full((ht, wt), 0.5, dtype=np.float32), 1.5)),
        W.write_png(os.path.join(tex_dir, "r44_stinger_orm.png"), orm_s),
    )

    return mr_paths, tr_paths, stg_paths


def _cleanup_legacy_r44_textures(tex_dir: str, keep_paths: set[str]) -> None:
    if not os.path.isdir(tex_dir):
        return
    for fn in os.listdir(tex_dir):
        fp = os.path.abspath(os.path.join(tex_dir, fn))
        if fp not in keep_paths and fn.lower().endswith(".png"):
            try:
                os.remove(fp)
            except OSError:
                pass


def _attach_pbr_maps(mat, paths: tuple[str, str, str], clearcoat: float = 0.0, coat_rough: float = 0.05, normal_strength: float = 0.55) -> None:
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = clearcoat
        bsdf.inputs["Coat Roughness"].default_value = coat_rough

    tex_alb = nt.nodes.new("ShaderNodeTexImage")
    tex_alb.location = (-480, 320)
    tex_alb.image = H.load_image_external(paths[0], 'sRGB')
    nt.links.new(tex_alb.outputs["Color"], bsdf.inputs["Base Color"])

    tex_nrm = nt.nodes.new("ShaderNodeTexImage")
    tex_nrm.location = (-480, -280)
    tex_nrm.image = H.load_image_external(paths[1], 'Non-Color')
    nrm_node = nt.nodes.new("ShaderNodeNormalMap")
    nrm_node.location = (-200, -280)
    nrm_node.space = 'TANGENT'
    nrm_node.inputs["Strength"].default_value = normal_strength
    nt.links.new(tex_nrm.outputs["Color"], nrm_node.inputs["Color"])
    nt.links.new(nrm_node.outputs["Normal"], bsdf.inputs["Normal"])

    tex_orm = nt.nodes.new("ShaderNodeTexImage")
    tex_orm.location = (-480, 20)
    tex_orm.image = H.load_image_external(paths[2], 'Non-Color')
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    sep.location = (-240, 20)
    nt.links.new(tex_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])


def build(out_glb: str, out_blend: str, tex_dir: str) -> None:
    H.reset_scene()
    os.makedirs(tex_dir, exist_ok=True)

    struct_paths = _generate_cockpit_struct_textures(tex_dir)
    panels_paths = _generate_cockpit_panel_atlas(tex_dir)
    mr_paths, tr_paths, stg_paths = _generate_rotor_and_stinger_textures(tex_dir)

    # <= 21 Materials total (strictly <= 22 budget)
    mat_hull = H.make_mat("R44_Hull", color=(0.09, 0.19, 0.46), roughness=0.22, metallic=0.28, coat=0.95, coat_rough=0.03, cull_back=True)
    mat_trim = H.make_mat("R44_Trim", color=(0.09, 0.19, 0.46), roughness=0.22, metallic=0.28, coat=0.95, coat_rough=0.03, cull_back=True)
    mat_struct = H.make_pbr_mat("R44_CockpitStruct", *struct_paths, cull_back=True, normal_strength=0.60)
    mat_panels = H.make_pbr_mat(
        "R44_CockpitPanels",
        albedo_path=panels_paths[0],
        normal_path=panels_paths[1],
        orm_path=panels_paths[2],
        emission_path=panels_paths[3],
        cull_back=True,
        normal_strength=0.55,
        emission_strength=0.0,
    )
    mat_mrotor = H.make_pbr_mat("R44_MainRotor", *mr_paths, cull_back=True, clearcoat=0.35, normal_strength=0.45)
    mat_trotor = H.make_pbr_mat("R44_TailRotor", *tr_paths, cull_back=True, clearcoat=0.35, normal_strength=0.45)
    mat_stinger = H.make_pbr_mat("R44_Stinger", *stg_paths, cull_back=True, clearcoat=0.40, normal_strength=0.45)

    mat_dark = H.make_mat("R44_DarkMetal", color=(0.11, 0.12, 0.14), roughness=0.52, metallic=0.42, cull_back=True)
    mat_steel = H.make_mat("R44_Steel", color=(0.62, 0.65, 0.68), roughness=0.26, metallic=0.86, cull_back=True)
    mat_chrome = H.make_mat("R44_Chrome", color=(0.86, 0.88, 0.91), roughness=0.12, metallic=0.96, cull_back=True)
    mat_exh = H.make_mat("R44_Exhaust", color=(0.42, 0.34, 0.28), roughness=0.46, metallic=0.82, cull_back=True)
    mat_glass = H.make_mat("R44_Glass", color=(0.14, 0.22, 0.28), roughness=0.03, metallic=0.18, alpha=0.14, cull_back=True)
    mat_gglass = H.make_mat("R44_GaugeGlass", color=(0.76, 0.86, 0.88), roughness=0.04, metallic=0.12, coat=1.0, coat_rough=0.03, alpha=0.10, cull_back=True)
    mat_red = H.make_mat("R44_RedAnod", color=(0.81, 0.14, 0.12), roughness=0.30, metallic=0.34, cull_back=True)
    mat_yellow = H.make_mat("R44_YellowAnod", color=(0.90, 0.70, 0.11), roughness=0.36, metallic=0.24, cull_back=True)
    mat_white = H.make_mat("R44_WhiteTip", color=(0.93, 0.95, 0.96), roughness=0.28, metallic=0.14, cull_back=True)
    mat_brass = H.make_mat("R44_Brass", color=(0.80, 0.64, 0.28), roughness=0.28, metallic=0.72, cull_back=True)
    mat_dome_lens = H.make_mat("R44_DomeLens", color=(0.95, 0.88, 0.72), roughness=0.22, metallic=0.04, emission=(1.0, 0.72, 0.40), emission_strength=0.0, cull_back=True)
    mat_lamp_g = H.make_mat("R44_LampGreen", color=(0.14, 0.42, 0.22), roughness=0.22, metallic=0.08, emission=(0.24, 0.90, 0.50), emission_strength=0.0, cull_back=True)
    mat_lamp_a = H.make_mat("R44_LampAmber", color=(0.48, 0.30, 0.08), roughness=0.22, metallic=0.08, emission=(1.0, 0.68, 0.15), emission_strength=0.0, cull_back=True)
    mat_visor = H.make_mat("R44_VisorSmoke", color=(0.08, 0.10, 0.13), roughness=0.05, metallic=0.12, alpha=0.46, cull_back=True)

    mats = {
        "hull": mat_hull,
        "trim": mat_trim,
        "struct": mat_struct,
        "panels": mat_panels,
        "mrotor": mat_mrotor,
        "trotor": mat_trotor,
        "stinger": mat_stinger,
        "dark": mat_dark,
        "steel": mat_steel,
        "chrome": mat_chrome,
        "exhaust": mat_exh,
        "glass": mat_glass,
        "gauge_glass": mat_gglass,
        "red": mat_red,
        "yellow": mat_yellow,
        "white": mat_white,
        "brass": mat_brass,
        "beacon": mat_red,
        "dome_lens": mat_dome_lens,
        "lamp_green": mat_lamp_g,
        "lamp_amber": mat_lamp_a,
        "visor": mat_visor,
    }

    ext_res = EXT.build_r44_exterior(mats)
    ck_res = CK.build_r44_cockpit(mats, extra_struct_uv_jobs=ext_res["struct_uv_jobs"])

    H.triangulate_all()

    hull_paths, trim_paths = EXT.paint_r44_livery_textures(
        tex_dir, ext_res["hull_objs"], ext_res["trim_objs"], mat_hull, mat_trim,
    )
    _attach_pbr_maps(mat_hull, hull_paths, clearcoat=0.95, coat_rough=0.03, normal_strength=0.55)
    _attach_pbr_maps(mat_trim, trim_paths, clearcoat=0.95, coat_rough=0.03, normal_strength=0.50)

    keep_paths = {
        os.path.abspath(p)
        for p in (*hull_paths, *trim_paths, *struct_paths, *panels_paths, *mr_paths, *tr_paths, *stg_paths)
    }
    _cleanup_legacy_r44_textures(tex_dir, keep_paths)

    W.run_safe_ao_bake([
        {
            "name": "r44_cockpit_struct",
            "objects": ck_res["struct_objs"],
            "material": mat_struct,
            "alb_path": struct_paths[0],
            "orm_path": struct_paths[2],
            "width": 1024,
            "height": 512,
            "margin_px": 6,
            "crevice_strength": 0.34,
        },
        {
            "name": "r44_cockpit_panels",
            "objects": ck_res["panel_objs"],
            "material": mat_panels,
            "alb_path": panels_paths[0],
            "orm_path": panels_paths[2],
            "width": 1024,
            "height": 512,
            "margin_px": 6,
            "crevice_strength": 0.22,
        },
        {
            "name": "r44_exterior_hull",
            "objects": ext_res["hull_objs"],
            "material": mat_hull,
            "alb_path": hull_paths[0],
            "orm_path": hull_paths[2],
            "width": 1024,
            "height": 512,
            "margin_px": 8,
            "crevice_strength": 0.30,
        },
        {
            "name": "r44_exterior_trim",
            "objects": ext_res["trim_objs"],
            "material": mat_trim,
            "alb_path": trim_paths[0],
            "orm_path": trim_paths[2],
            "width": 512,
            "height": 512,
            "margin_px": 6,
            "crevice_strength": 0.28,
        },
    ], samples=32)

    bpy.ops.outliner.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
    mesh_objs = [o for o in bpy.data.objects if o.type == 'MESH']
    tris = sum(len(o.data.polygons) for o in mesh_objs)
    used_mats = [m for m in bpy.data.materials if m.users > 0]
    total_texels = sum(im.size[0] * im.size[1] for im in bpy.data.images if im.users > 0)
    vram_mb = float(total_texels) * 4.0 * (4.0 / 3.0) / 1048576.0
    print(f"[build_r44] Triangles: {tris} | Mesh Objects: {len(mesh_objs)} | Materials: {len(used_mats)} | Embedded Texels: {total_texels:,} ({total_texels/1e6:.2f}M) | VRAM: {vram_mb:.1f} MB")

    H.save_blend(out_blend)
    H.export_glb(out_glb)


if __name__ == "__main__":
    repo_root = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
    build(
        os.path.join(repo_root, "native", "models", "r44.glb"),
        os.path.join(SCRIPT_DIR, "blend", "r44.blend"),
        os.path.join(SCRIPT_DIR, "textures", "r44"),
    )
