"""Master orchestrator for building the Boeing AH-64D Apache Longbow GLB.

Pipeline:
  1. Generate consolidated PBR texture atlases in tools/blender/textures/ah64/
     (ah64_hull, ah64_trim, ah64_interior, ah64_hw, ah64_rotor, ah64_tire, ah64_panels).
  2. Build AH-64D exterior (Boolean canopy cutouts, AH64_InteriorHull, AH64_FrameJambs,
     AH64_CanopyGlass, Longbow FCR radome, M-TADS/PNVS, M230, T700 suppressors, weapons).
  3. Build tandem AH-64D cockpit (Pilot + CPG stations, 4 panel anchors, 3D switches/levers).
  4. Triangulate, rasterize CARC Helo Drab livery + weathering onto AH64_MainHull's
     non-overlapping lightmap UVs, and run Cycles AO bake -> ah64_hull_orm.png.
  5. Verify material / mesh / triangle / texel budgets, prune unused datablocks,
     save tools/blender/blend/ah64.blend, and export native/models/ah64.glb.

Run headless:
  blender.exe -b -P tools/blender/build_ah64.py
"""

from __future__ import annotations

import math
import os
import sys

import bmesh
import bpy
import numpy as np

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if THIS_DIR not in sys.path:
    sys.path.insert(0, THIS_DIR)

import heli_lib as H
import heli_weathered_tex as W
import ah64_exterior as EXT
import ah64_cockpit as CK


TEX_DIR = os.path.join(THIS_DIR, "textures", "ah64")
BLEND_OUT = os.path.join(THIS_DIR, "blend", "ah64.blend")
GLB_OUT = os.path.abspath(os.path.join(THIS_DIR, "..", "..", "native", "models", "ah64.glb"))

CARC_DRAB = (0.145, 0.162, 0.108)
CARC_DARK = (0.095, 0.108, 0.072)


def _ensure_dirs() -> None:
    os.makedirs(TEX_DIR, exist_ok=True)
    os.makedirs(os.path.dirname(BLEND_OUT), exist_ok=True)
    os.makedirs(os.path.dirname(GLB_OUT), exist_ok=True)


def _save_pbr_set(
    prefix: str, alb: np.ndarray, hmap: np.ndarray, orm: np.ndarray,
    nrm_strength: float = 2.0, em: np.ndarray | None = None,
) -> dict:
    nrm = W.height_to_normal(hmap, strength=nrm_strength)
    paths = {
        "alb": os.path.join(TEX_DIR, f"{prefix}_alb.png"),
        "nrm": os.path.join(TEX_DIR, f"{prefix}_nrm.png"),
        "orm": os.path.join(TEX_DIR, f"{prefix}_orm.png"),
    }
    W.write_png(paths["alb"], np.clip(alb, 0.0, 1.0))
    W.write_png(paths["nrm"], np.clip(nrm, 0.0, 1.0))
    W.write_png(paths["orm"], np.clip(orm, 0.0, 1.0))
    if em is not None:
        paths["em"] = os.path.join(TEX_DIR, f"{prefix}_em.png")
        W.write_png(paths["em"], np.clip(em, 0.0, 1.0))
    return paths


def _generate_base_textures() -> dict:
    """Generates trim, interior, hw, rotor, tire, panels, and placeholder hull textures."""
    tex_sets = {}

    # 1. Hull placeholder (overwritten after geometry build with true 3D barycentric CARC bake)
    hw, hh = 2048, 1024
    alb_h, h_h, orm_h = W.make_painted_metal(hh, hw, CARC_DRAB, dark_rgb=CARC_DARK, rough=0.68, metal=0.12, seed=6401)
    tex_sets["hull"] = _save_pbr_set("ah64_hull", alb_h, h_h, orm_h, nrm_strength=2.0)

    # 2. Trim (1024x1024) - tailboom, wings, nacelles, weapons, 'UNITED STATES ARMY', '95037'
    tw, th = 1024, 1024
    alb_t, h_t, orm_t = W.make_painted_metal(th, tw, CARC_DRAB, dark_rgb=CARC_DARK, rough=0.66, metal=0.14, seed=6402)
    W.apply_panel_seams_and_rivets(
        alb_t, h_t, orm_t,
        stations=[0.12, 0.24, 0.36, 0.48, 0.60, 0.72, 0.84],
        stringers=[0.18, 0.38, 0.62, 0.82],
        rough_base=0.66, metal_base=0.14, chip_strength=0.25, seed=6402,
    )
    W.apply_exhaust_soot(alb_t, orm_t, [(0.86, 0.50, 0.14, 0.06, 0.12, 0.24)], seed=6402)
    # Readable stencils on both Starboard (top half py in [40, 480]) and Port (bottom half py in [540, 980])
    mark_col = (0.09, 0.10, 0.08)
    W.draw_vector_text(alb_t, "UNITED STATES ARMY", 560, 260, height_px=26, color=mark_col, anchor="mm")
    W.draw_vector_text(alb_t, "95037",              165, 255, height_px=30, color=mark_col, anchor="mm")
    W.draw_vector_text(alb_t, "UNITED STATES ARMY", 464, 770, height_px=26, color=mark_col, anchor="mm")
    W.draw_vector_text(alb_t, "95037",              855, 765, height_px=30, color=mark_col, anchor="mm")
    tex_sets["trim"] = _save_pbr_set("ah64_trim", alb_t, h_t, orm_t, nrm_strength=2.2)

    # 3. Interior atlas (1024x1024) - 4 quadrants: tub (TL), armor (TR), tread (BL), jambs (BR)
    iw, ih = 1024, 1024
    alb_i = np.zeros((ih, iw, 3), dtype=np.float32)
    h_i = np.full((ih, iw), 0.5, dtype=np.float32)
    orm_i = np.zeros((ih, iw, 3), dtype=np.float32)

    a_tub, h_tub, o_tub = W.make_quilted_liner(512, 512, (0.068, 0.076, 0.062), seed=6403)
    alb_i[0:512, 0:512] = a_tub
    h_i[0:512, 0:512] = h_tub
    orm_i[0:512, 0:512] = o_tub

    a_arm, h_arm, o_arm = W.make_anodized_krinkle(512, 512, (0.056, 0.060, 0.058), rough=0.78, metal=0.06, seed=6404)
    alb_i[0:512, 512:1024] = a_arm
    h_i[0:512, 512:1024] = h_arm
    orm_i[0:512, 512:1024] = o_arm

    a_trd, h_trd, o_trd = W.make_treadplate_grime(512, 512, (0.072, 0.074, 0.072), seed=6405)
    alb_i[512:1024, 0:512] = a_trd
    h_i[512:1024, 0:512] = h_trd
    orm_i[512:1024, 0:512] = o_trd

    a_jmb, h_jmb, o_jmb = W.make_painted_metal(512, 512, (0.062, 0.064, 0.066), rough=0.52, metal=0.25, chip_intensity=0.18, seed=6406)
    alb_i[512:1024, 512:1024] = a_jmb
    h_i[512:1024, 512:1024] = h_jmb
    orm_i[512:1024, 512:1024] = o_jmb
    tex_sets["interior"] = _save_pbr_set("ah64_interior", alb_i, h_i, orm_i, nrm_strength=2.4)

    # 4. Hardware / exhaust titanium soot (512x512)
    alb_hw, h_hw, orm_hw = W.make_painted_metal(512, 512, (0.095, 0.092, 0.088), rough=0.50, metal=0.72, chip_intensity=0.25, seed=6407)
    W.apply_exhaust_soot(alb_hw, orm_hw, [(0.50, 0.50, 0.35, 0.35, 0.35, 0.48)], seed=6407)
    tex_sets["hw"] = _save_pbr_set("ah64_hw", alb_hw, h_hw, orm_hw, nrm_strength=2.0)

    # 5. Rotor blade PBR (512x512)
    alb_r, h_r, orm_r = W.make_rotor_pbr(512, base_rgb=(0.075, 0.078, 0.074), tip_rgb=(0.76, 0.58, 0.08), stripe_rgb=(0.14, 0.14, 0.12), seed=6408)
    tex_sets["rotor"] = _save_pbr_set("ah64_rotor", alb_r, h_r, orm_r, nrm_strength=1.8)

    # 6. Tire PBR (256x256)
    alb_ti, h_ti, orm_ti = W.make_tire_pbr(256, seed=6409)
    tex_sets["tire"] = _save_pbr_set("ah64_tire", alb_ti, h_ti, orm_ti, nrm_strength=2.2)

    # 7. Cockpit panels (2048x1024 alb + 1024x512 nrm/orm/em)
    pw, ph = CK.PANELS_W, CK.PANELS_H
    alb_p, h_p, orm_p = W.make_anodized_krinkle(ph, pw, (0.085, 0.095, 0.105), rough=0.74, metal=0.08, seed=6410)
    em_p = np.zeros((ph, pw, 3), dtype=np.float32)

    def _fill_px(img: np.ndarray, rx0: int, ry0: int, rx1: int, ry1: int, rgb: tuple[float, float, float]) -> None:
        img[max(0, ry0):min(ph, ry1), max(0, rx0):min(pw, rx1)] = rgb

    def _panel_px(rect_key: str, u: float, v: float) -> tuple[int, int]:
        x0, y0, x1, y1 = CK.PANEL_RECTS_PX[rect_key]
        return int(x0 + u * (x1 - x0)), int(y0 + v * (y1 - y0))

    # Front panel subplates & dark cutout wells (<0.005 linear)
    x0, y0, x1, y1 = CK.PANEL_RECTS_PX["front"]
    _fill_px(alb_p, x0 + 12, y0 + 12, x1 - 12, y0 + 18, (0.18, 0.20, 0.22))
    _fill_px(alb_p, x0 + 12, y1 - 18, x1 - 12, y1 - 12, (0.18, 0.20, 0.22))
    for cx, cy, bw, bh in (
        (-0.200, -0.030, 0.156, 0.156),
        ( 0.200, -0.030, 0.156, 0.156),
        ( 0.000,  0.114, 0.226, 0.056),
        (-0.205,  0.114, 0.132, 0.042),
    ):
        u0 = (cx - bw * 0.5) / CK.FRONT_W + 0.5
        u1 = (cx + bw * 0.5) / CK.FRONT_W + 0.5
        v0 = 0.5 - (cy + bh * 0.5) / CK.FRONT_H
        v1 = 0.5 - (cy - bh * 0.5) / CK.FRONT_H
        px0, py0 = _panel_px("front", u0, v0)
        px1, py1 = _panel_px("front", u1, v1)
        _fill_px(alb_p, px0, py0, px1, py1, (0.016, 0.020, 0.024))

    stencil_col = (0.86, 0.90, 0.86)
    for txt, u, v, sc in (
        ("L MPD",          0.197, 0.292, 14),
        ("R MPD",          0.803, 0.292, 14),
        ("EUFD",           0.500, 0.032, 13),
        ("WARN",           0.189, 0.042, 13),
        ("FIRE 1  APU  2", 0.810, 0.055, 13),
        ("STBY AI",        0.500, 0.264, 12),
        ("ASI",            0.424, 0.555, 12),
        ("ALT",            0.576, 0.555, 12),
    ):
        px, py = _panel_px("front", u, v)
        W.draw_vector_text(alb_p, txt, px, py, height_px=sc, color=stencil_col, anchor="mm", em_img=em_p, em_val=0.92)

    for txt, u, y_loc, sc in (
        ("SVC",     0.25,  0.320, 14),
        ("PWR L",   0.73,  0.320, 14),
        ("FUEL 1",  0.25,  0.230, 13),
        ("FUEL 2",  0.73,  0.230, 13),
        ("APU ST",  0.25,  0.115, 13),
        ("APU OFF", 0.73,  0.115, 13),
        ("ENG SEL", 0.50,  0.068, 13),
        ("START",   0.25,  0.010, 12),
        ("ABORT",   0.73,  0.010, 12),
        ("POWER 1", 0.27, -0.062, 11),
        ("POWER 2", 0.73, -0.062, 11),
        ("FLY",     0.50, -0.105, 12),
        ("IDLE",    0.50, -0.185, 12),
        ("OFF",     0.50, -0.265, 12),
    ):
        v = 0.5 - y_loc / CK.LEFT_H
        px, py = _panel_px("left", u, v)
        W.draw_vector_text(alb_p, txt, px, py, height_px=sc, color=stencil_col, anchor="mm", em_img=em_p, em_val=0.92)

    ku_x0, ku_y0 = _panel_px("right", (-0.0725 / CK.RIGHT_W + 0.5), (0.5 - (-0.123) / CK.RIGHT_H))
    ku_x1, ku_y1 = _panel_px("right", ( 0.0725 / CK.RIGHT_W + 0.5), (0.5 - (-0.167) / CK.RIGHT_H))
    _fill_px(alb_p, ku_x0, ku_y0, ku_x1, ku_y1, (0.016, 0.020, 0.024))
    for txt, u, y_loc, sc in (
        ("P BRK",   0.54,  0.345, 13),
        ("BATT",    0.26,  0.295, 14),
        ("GEN 1",   0.26,  0.220, 13),
        ("GEN 2",   0.73,  0.220, 13),
        ("BEACON",  0.26,  0.140, 13),
        ("NAV LT",  0.73,  0.140, 13),
        ("LDG LT",  0.26,  0.068, 13),
        ("NVG",     0.73,  0.068, 13),
        ("KU KEYB", 0.50, -0.098, 13),
    ):
        v = 0.5 - y_loc / CK.RIGHT_H
        px, py = _panel_px("right", u, v)
        W.draw_vector_text(alb_p, txt, px, py, height_px=sc, color=stencil_col, anchor="mm", em_img=em_p, em_val=0.92)

    for txt, u, v, sc in (
        ("HYD OVRD", 0.23, 0.26, 13),
        ("NVG DOME", 0.50, 0.20, 12),
        ("RTR BRK",  0.77, 0.26, 13),
    ):
        px, py = _panel_px("oh", u, v)
        W.draw_vector_text(alb_p, txt, px, py, height_px=sc, color=stencil_col, anchor="mm", em_img=em_p, em_val=0.92)

    # Save 2048x1024 albedo and 1024x512 nrm/orm/em to fit comfortably under VRAM budget
    nrm_p = W.height_to_normal(h_p, strength=1.8)
    nrm_p_lo = W.downsample_mean(nrm_p, 2)
    orm_p_lo = W.downsample_mean(orm_p, 2)
    em_p_lo = W.downsample_mean(em_p, 2)
    paths_p = {
        "alb": os.path.join(TEX_DIR, "ah64_panels_alb.png"),
        "nrm": os.path.join(TEX_DIR, "ah64_panels_nrm.png"),
        "orm": os.path.join(TEX_DIR, "ah64_panels_orm.png"),
        "em":  os.path.join(TEX_DIR, "ah64_panels_em.png"),
    }
    W.write_png(paths_p["alb"], np.clip(alb_p, 0.0, 1.0))
    W.write_png(paths_p["nrm"], np.clip(nrm_p_lo, 0.0, 1.0))
    W.write_png(paths_p["orm"], np.clip(orm_p_lo, 0.0, 1.0))
    W.write_png(paths_p["em"], np.clip(em_p_lo, 0.0, 1.0))
    tex_sets["panels"] = paths_p

    return tex_sets


def _make_tex_pbr_mat(name: str, paths: dict, emission_strength: float = 0.0, metallic: float = 0.1) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    mat.use_backface_culling = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Metallic"].default_value = metallic

    tex_alb = nt.nodes.new("ShaderNodeTexImage")
    tex_alb.image = bpy.data.images.load(paths["alb"], check_existing=True)
    nt.links.new(tex_alb.outputs["Color"], bsdf.inputs["Base Color"])

    tex_nrm = nt.nodes.new("ShaderNodeTexImage")
    tex_nrm.image = bpy.data.images.load(paths["nrm"], check_existing=True)
    tex_nrm.image.colorspace_settings.name = "Non-Color"
    nrm_map = nt.nodes.new("ShaderNodeNormalMap")
    nrm_map.inputs["Strength"].default_value = 1.0
    nt.links.new(tex_nrm.outputs["Color"], nrm_map.inputs["Color"])
    nt.links.new(nrm_map.outputs["Normal"], bsdf.inputs["Normal"])

    tex_orm = nt.nodes.new("ShaderNodeTexImage")
    tex_orm.image = bpy.data.images.load(paths["orm"], check_existing=True)
    tex_orm.image.colorspace_settings.name = "Non-Color"
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tex_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    if "em" in paths:
        tex_em = nt.nodes.new("ShaderNodeTexImage")
        tex_em.image = bpy.data.images.load(paths["em"], check_existing=True)
        nt.links.new(tex_em.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def _make_simple_mat(name: str, rgba, metallic: float = 0.0, roughness: float = 0.45, alpha: float = 1.0, em_rgb=None, em_strength: float = 0.0) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    if alpha >= 0.99:
        mat.use_backface_culling = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (rgba[0], rgba[1], rgba[2], 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Alpha"].default_value = alpha
    if alpha < 0.99:
        mat.blend_method = 'BLEND'
    if em_rgb is not None:
        bsdf.inputs["Emission Color"].default_value = (em_rgb[0], em_rgb[1], em_rgb[2], 1.0)
        bsdf.inputs["Emission Strength"].default_value = em_strength
    return mat


def _rasterize_hull_pbr(hull_obj: bpy.types.Object, hull_paths: dict) -> None:
    """Rasters true 3D CARC Helo Drab livery, grime & panel seams onto AH64_MainHull's non-overlapping UV atlas."""
    w, h = 2048, 1024
    mesh = hull_obj.data
    uv_layer = mesh.uv_layers.active
    if uv_layer is None:
        return

    alb_f = np.zeros((h, w, 3), dtype=np.float32)
    alb_f[:, :, 0] = CARC_DRAB[0]
    alb_f[:, :, 1] = CARC_DRAB[1]
    alb_f[:, :, 2] = CARC_DRAB[2]
    height_f = np.full((h, w), 0.5, dtype=np.float32)
    rough_f = np.full((h, w), 0.68, dtype=np.float32)

    world_pos = np.zeros((h, w, 3), dtype=np.float32)
    mask = np.zeros((h, w), dtype=bool)
    mw = hull_obj.matrix_world

    for poly in mesh.polygons:
        if len(poly.loop_indices) != 3:
            continue
        li0, li1, li2 = poly.loop_indices
        u0, v0 = uv_layer.data[li0].uv
        u1, v1 = uv_layer.data[li1].uv
        u2, v2 = uv_layer.data[li2].uv
        p0 = mw @ mesh.vertices[mesh.loops[li0].vertex_index].co
        p1 = mw @ mesh.vertices[mesh.loops[li1].vertex_index].co
        p2 = mw @ mesh.vertices[mesh.loops[li2].vertex_index].co

        px0, py0 = u0 * (w - 1), (1.0 - v0) * (h - 1)
        px1, py1 = u1 * (w - 1), (1.0 - v1) * (h - 1)
        px2, py2 = u2 * (w - 1), (1.0 - v2) * (h - 1)

        bx0 = max(0, int(math.floor(min(px0, px1, px2))) - 1)
        bx1 = min(w - 1, int(math.ceil(max(px0, px1, px2))) + 1)
        by0 = max(0, int(math.floor(min(py0, py1, py2))) - 1)
        by1 = min(h - 1, int(math.ceil(max(py0, py1, py2))) + 1)
        if bx1 < bx0 or by1 < by0:
            continue

        denom = (py1 - py2) * (px0 - px2) + (px2 - px1) * (py0 - py2)
        if abs(denom) < 1e-6:
            continue

        xs = np.arange(bx0, bx1 + 1, dtype=np.float32)[None, :] + 0.5
        ys = np.arange(by0, by1 + 1, dtype=np.float32)[:, None] + 0.5
        w0 = ((py1 - py2) * (xs - px2) + (px2 - px1) * (ys - py2)) / denom
        w1 = ((py2 - py0) * (xs - px2) + (px0 - px2) * (ys - py2)) / denom
        w2 = 1.0 - w0 - w1
        tri = (w0 >= -0.02) & (w1 >= -0.02) & (w2 >= -0.02)
        if not np.any(tri):
            continue

        sub_wp = world_pos[by0:by1 + 1, bx0:bx1 + 1]
        sub_m = mask[by0:by1 + 1, bx0:bx1 + 1]
        for k in range(3):
            sub_wp[tri, k] = w0[tri] * p0[k] + w1[tri] * p1[k] + w2[tri] * p2[k]
        sub_m[tri] = True

    noise_lo = W.fbm2d(h, w, base_freq=10, octaves=4, seed=6411)
    wx = world_pos[:, :, 0]
    wy = world_pos[:, :, 1]
    wz = world_pos[:, :, 2]

    tone = 0.90 + 0.22 * noise_lo
    alb_f[mask, 0] *= tone[mask]
    alb_f[mask, 1] *= tone[mask]
    alb_f[mask, 2] *= tone[mask]
    rough_f[mask] = np.clip(0.62 + 0.14 * noise_lo[mask], 0.45, 0.88)

    # Anti-glare flat black strip on nose ahead of CPG windscreen
    ag_mask = mask & (wy > 4.60) & (wz > 1.48) & (np.abs(wx) < 0.34)
    alb_f[ag_mask] = [0.065, 0.070, 0.065]
    rough_f[ag_mask] = 0.86

    # Belly grime
    belly = mask & (wz < 1.26)
    g_fac = np.clip((1.26 - wz) * 1.4, 0.0, 0.38)
    alb_f[belly, 0] *= (1.0 - g_fac[belly])
    alb_f[belly, 1] *= (1.0 - g_fac[belly])
    alb_f[belly, 2] *= (1.0 - g_fac[belly])

    # Turbine exhaust soot aft of Black Hole IR nacelles
    soot = mask & (wy > -2.65) & (wy < -1.15) & (wz > 1.85) & (wz < 2.75) & (np.abs(wx) > 0.46)
    s_fac = np.clip(1.0 - np.abs(wy + 1.85) * 1.1, 0.0, 0.48)
    alb_f[soot, 0] *= (1.0 - s_fac[soot])
    alb_f[soot, 1] *= (1.0 - s_fac[soot])
    alb_f[soot, 2] *= (1.0 - s_fac[soot])

    # Structural panel seams along Y stations
    seams = mask & (np.abs((wy * 2.2) - np.round(wy * 2.2)) < 0.015)
    alb_f[seams] *= 0.68
    height_f[seams] -= 0.14

    # 3px edge dilation to avoid dark mip bleeding at UV seams
    for _ in range(3):
        dil = np.pad(alb_f, ((1, 1), (1, 1), (0, 0)), mode='edge')
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nb_m = np.pad(mask, 1, mode='constant')[1 + dy:h + 1 + dy, 1 + dx:w + 1 + dx]
            fill = (~mask) & nb_m
            alb_f[fill] = dil[1 + dy:h + 1 + dy, 1 + dx:w + 1 + dx][fill]
            mask = mask | fill

    nrm_f = W.height_to_normal(height_f, strength=2.4)
    orm_f = np.zeros((h, w, 3), dtype=np.float32)
    orm_f[:, :, 0] = 1.0
    orm_f[:, :, 1] = np.clip(rough_f, 0.0, 1.0)
    orm_f[:, :, 2] = 0.12

    W.write_png(hull_paths["alb"], np.clip(alb_f, 0.0, 1.0))
    W.write_png(hull_paths["nrm"], np.clip(nrm_f, 0.0, 1.0))
    W.write_png(hull_paths["orm"], np.clip(orm_f, 0.0, 1.0))
    for img in bpy.data.images:
        if os.path.abspath(bpy.path.abspath(img.filepath)) in {
            os.path.abspath(hull_paths["alb"]),
            os.path.abspath(hull_paths["nrm"]),
            os.path.abspath(hull_paths["orm"]),
        }:
            img.reload()


def _triangulate_all_meshes() -> int:
    total_tris = 0
    for obj in list(bpy.data.objects):
        if obj.type != 'MESH' or len(obj.data.polygons) == 0:
            continue
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method='BEAUTY', ngon_method='BEAUTY')
        bm.to_mesh(obj.data)
        bm.free()
        obj.data.update()
        total_tris += len(obj.data.polygons)
    return total_tris


def _prune_unused_datablocks() -> None:
    for m in list(bpy.data.materials):
        if m.users == 0:
            bpy.data.materials.remove(m)
    for img in list(bpy.data.images):
        if img.users == 0:
            bpy.data.images.remove(img)


def _print_telemetry(total_tris: int) -> None:
    meshes = [o for o in bpy.data.objects if o.type == 'MESH']
    mats = list(bpy.data.materials)
    texels = 0
    for img in bpy.data.images:
        if img.size[0] > 0 and img.size[1] > 0:
            texels += img.size[0] * img.size[1]
    glb_mb = os.path.getsize(GLB_OUT) / (1024.0 * 1024.0) if os.path.exists(GLB_OUT) else 0.0
    vram_mb = (texels * 4 * 1.333) / (1024.0 * 1024.0)
    print("=== AH-64D TELEMETRY ===")
    print(f"GLB size: {glb_mb:.2f} MiB (budget <= 35.00)")
    print(f"Triangles: {total_tris} (budget 25,000..120,000)")
    print(f"Mesh objects: {len(meshes)} (budget <= 220)")
    print(f"Materials: {len(mats)} (budget <= 22)")
    print(f"Raw texels: {texels / 1e6:.2f}M (budget <= 32.0M)")
    print(f"RGBA8+mip VRAM est: {vram_mb:.1f} MB (budget <= 180.0 MB)")


def main() -> None:
    _ensure_dirs()
    bpy.ops.wm.read_factory_settings(use_empty=True)

    tex_sets = _generate_base_textures()

    interior_regions = {
        "tub":   (0.01, 0.51, 0.49, 0.99),
        "armor": (0.51, 0.51, 0.99, 0.99),
        "tread": (0.01, 0.01, 0.49, 0.49),
        "jambs": (0.51, 0.01, 0.99, 0.49),
    }
    hw_regions = {
        "soot": (0.01, 0.01, 0.99, 0.99),
    }

    mats = {
        "hull":      _make_tex_pbr_mat("AH64_Hull_Mat", tex_sets["hull"], metallic=0.12),
        "trim":      _make_tex_pbr_mat("AH64_Trim_Mat", tex_sets["trim"], metallic=0.14),
        "interior":  _make_tex_pbr_mat("AH64_Interior_Mat", tex_sets["interior"], metallic=0.05),
        "hw":        _make_tex_pbr_mat("AH64_HW_Mat", tex_sets["hw"], metallic=0.72),
        "rotor":     _make_tex_pbr_mat("AH64_Rotor_Mat", tex_sets["rotor"], metallic=0.08),
        "tire":      _make_tex_pbr_mat("AH64_Tire_Mat", tex_sets["tire"], metallic=0.0),
        "panels":    _make_tex_pbr_mat("AH64_Panels_Mat", tex_sets["panels"], emission_strength=0.0, metallic=0.10),
        "dark":      _make_simple_mat("AH64_Dark", (0.032, 0.034, 0.036), metallic=0.25, roughness=0.55),
        "steel":     _make_simple_mat("AH64_Steel", (0.28, 0.30, 0.32), metallic=0.88, roughness=0.30),
        "chrome":    _make_simple_mat("AH64_Chrome", (0.68, 0.70, 0.72), metallic=0.96, roughness=0.16),
        "red":       _make_simple_mat("AH64_GuardRed", (0.58, 0.04, 0.04), metallic=0.08, roughness=0.34),
        "yellow":    _make_simple_mat("AH64_CautionYellow", (0.76, 0.54, 0.04), metallic=0.08, roughness=0.38),
        "green":     _make_simple_mat("AH64_CapGreen", (0.06, 0.36, 0.14), metallic=0.05, roughness=0.35),
        "band":      _make_simple_mat("AH64_LongbowBand", (0.075, 0.082, 0.060), metallic=0.12, roughness=0.65),
        "glass":     _make_simple_mat("AH64_CanopyGlassMat", (0.14, 0.22, 0.24), metallic=0.0, roughness=0.04, alpha=0.12),
        "lens":      _make_simple_mat("AH64_FLIRLens", (0.06, 0.12, 0.16), metallic=0.45, roughness=0.08),
        "dome_lens": _make_simple_mat("AH64_DomeLensMat", (0.12, 0.42, 0.22), metallic=0.0, roughness=0.18, alpha=0.82),
        "reticle":   _make_simple_mat("AH64_SightReticleMat", (0.18, 0.85, 0.36), metallic=0.0, roughness=0.2, alpha=0.55, em_rgb=(0.24, 0.88, 0.42), em_strength=0.0),
    }

    ext_res = EXT.build_ah64_exterior(mats, interior_regions, hw_regions)
    CK.build_ah64_cockpit(mats, interior_regions)

    total_tris = _triangulate_all_meshes()
    hull_objs = ext_res.get("hull_objs") or []
    hull_obj = hull_objs[0] if hull_objs else None
    if hull_obj is not None:
        _rasterize_hull_pbr(hull_obj, tex_sets["hull"])
        W.run_safe_ao_bake(
            [{
                "name": "AH64_Hull_AO",
                "objects": [hull_obj],
                "material": mats["hull"],
                "alb_path": tex_sets["hull"]["alb"],
                "orm_path": tex_sets["hull"]["orm"],
                "width": 2048,
                "height": 1024,
                "crevice_strength": 0.35,
                "require_non_overlapping": True,
            }],
            samples=24,
            distance=0.85,
        )

    _prune_unused_datablocks()

    bpy.ops.wm.save_as_mainfile(filepath=BLEND_OUT)
    bpy.ops.export_scene.gltf(
        filepath=GLB_OUT,
        export_format='GLB',
        use_selection=False,
        export_apply=True,
        export_yup=True,
        export_texcoords=True,
        export_normals=True,
        export_materials='EXPORT',
        export_image_format='AUTO',
        export_cameras=False,
        export_lights=False,
    )
    _print_telemetry(total_tris)


if __name__ == "__main__":
    main()
