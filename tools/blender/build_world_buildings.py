"""Blender 4.2 LTS builder for all environment building & airfield structure assets (M4).

Outputs:
  - tools/blender/blend/world/*.blend (compressed, external relative textures)
  - tools/blender/textures/world/*.png
  - native/models/world/*.glb (strictly flat)

Run:
  blender --background --python tools/blender/build_world_buildings.py
"""

from __future__ import annotations
import math
import os
import sys
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler
import numpy as np

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_REPO_ROOT = os.path.abspath(os.path.join(_THIS_DIR, "..", ".."))
if _THIS_DIR not in sys.path:
    sys.path.insert(0, _THIS_DIR)

from heli_lib import (
    reset_scene,
    make_empty,
    save_png,
    make_pbr_mat,
    make_mat,
    ensure_box_uvs_bmesh,
    triangulate_all,
    save_blend,
    export_glb,
    add_mesh_object,
    fbm2d,
    height_to_normal,
)
from world_lib import (
    create_multi_surface_object,
    bm_box,
    bm_cylinder,
    bm_merge,
    add_pitched_roof_bm,
    add_recessed_window_bm,
    add_truss_beam_bm,
    generate_brick_stucco_pbr,
    generate_concrete_panel_pbr,
    generate_roof_tile_pbr,
    generate_corrugated_steel_pbr,
)

BLEND_DIR = os.path.join(_THIS_DIR, "blend", "world")
TEX_DIR = os.path.join(_THIS_DIR, "textures", "world")
OUT_DIR = os.path.join(_REPO_ROOT, "native", "models", "world")


def _check_tri_budget(label: str, limit: int) -> None:
    triangulate_all()
    total = 0
    for obj in bpy.data.objects:
        if obj.type == 'MESH':
            for p in obj.data.polygons:
                total += max(1, len(p.vertices) - 2)
    print(f"[buildings] {label}: {total} tris (budget <= {limit})")
    if total > limit:
        raise RuntimeError(f"{label} exceeded triangle budget: {total} > {limit}")


def _save_and_export(name: str, tri_limit: int) -> None:
    _check_tri_budget(name, tri_limit)
    blend_path = os.path.join(BLEND_DIR, f"{name}.blend")
    glb_path = os.path.join(OUT_DIR, f"{name}.glb")
    save_blend(blend_path)
    export_glb(glb_path)


# ---------------------------------------------------------------------------
# EXTRA PBR TEXTURES (WINDOWS/DOORS, LIMESTONE, DOME METAL, CHIMNEY, FUEL)
# ---------------------------------------------------------------------------

def ensure_building_textures() -> dict:
    os.makedirs(TEX_DIR, exist_ok=True)
    T = {}

    # Private houses stucco & brick
    T["stucco_cream"] = generate_brick_stucco_pbr(TEX_DIR, "house_stucco_a", wall_rgb=(0.90, 0.87, 0.80), brick_mode=False, size=512, seed=101)
    T["stucco_warm"] = generate_brick_stucco_pbr(TEX_DIR, "house_stucco_b", wall_rgb=(0.86, 0.78, 0.68), brick_mode=False, size=512, seed=102)
    T["stone_plinth"] = generate_brick_stucco_pbr(TEX_DIR, "stone_plinth", wall_rgb=(0.56, 0.53, 0.48), brick_mode=True, size=512, seed=103)
    T["brick_red"] = generate_brick_stucco_pbr(TEX_DIR, "brick_red", wall_rgb=(0.58, 0.28, 0.20), brick_mode=True, size=512, seed=104)
    T["roof_shingle"] = generate_roof_tile_pbr(TEX_DIR, "roof_shingle", tile_rgb=(0.34, 0.30, 0.27), standing_seam=False, size=512, seed=105)
    T["roof_terracotta"] = generate_roof_tile_pbr(TEX_DIR, "roof_terracotta", tile_rgb=(0.64, 0.28, 0.18), standing_seam=False, size=512, seed=106)
    T["roof_seam_green"] = generate_roof_tile_pbr(TEX_DIR, "roof_seam_green", tile_rgb=(0.24, 0.34, 0.28), standing_seam=True, size=512, seed=107)
    T["roof_tar"] = generate_brick_stucco_pbr(TEX_DIR, "roof_tar", wall_rgb=(0.32, 0.31, 0.30), brick_mode=False, size=512, seed=108)

    # Window/door atlas for private houses, office & tower (left half = framed window with night glow, right half = timber panel door)
    w_img = np.ones((512, 512, 4), dtype=np.float32)
    w_em = np.zeros((512, 512, 4), dtype=np.float32)
    w_em[:, :, 3] = 1.0
    w_orm = np.ones((512, 512, 4), dtype=np.float32)
    w_h = np.full((512, 512), 0.5, dtype=np.float32)
    # Left half: multi-pane cottage window
    w_img[:, :256, :3] = (0.14, 0.18, 0.24)
    w_orm[:, :256, 1] = 0.08
    w_h[:, :256] = 0.2
    # Warm interior glow (muted mullions)
    yy, xx = np.mgrid[0:512, 0:256]
    grad = 0.60 + 0.40 * (1.0 - np.abs(yy / 512.0 - 0.38) * 1.4)
    w_em[:, :256, 0] = np.clip(0.95 * grad, 0.0, 1.0)
    w_em[:, :256, 1] = np.clip(0.76 * grad, 0.0, 1.0)
    w_em[:, :256, 2] = np.clip(0.45 * grad, 0.0, 1.0)
    # Red-brown / cream mullions on left half
    for mx in (0, 84, 170, 246):
        w_img[:, mx:mx + 10, :3] = (0.58, 0.24, 0.18)
        w_em[:, mx:mx + 10, :3] = 0.0
        w_orm[:, mx:mx + 10, 1] = 0.68
        w_h[:, mx:mx + 10] = 0.72
    for my in (0, 170, 340, 502):
        w_img[my:my + 10, :256, :3] = (0.58, 0.24, 0.18)
        w_em[my:my + 10, :256, :3] = 0.0
        w_orm[my:my + 10, :256, 1] = 0.68
        w_h[my:my + 10, :256] = 0.72
    # Right half: recessed paneled timber entry door
    grain = fbm2d(512, 256, base_freq=20, octaves=3, seed=109)
    w_img[:, 256:, 0] = 0.36 + 0.08 * grain
    w_img[:, 256:, 1] = 0.18 + 0.05 * grain
    w_img[:, 256:, 2] = 0.13 + 0.04 * grain
    w_orm[:, 256:, 1] = 0.72
    w_orm[:, 256:, 2] = 0.0
    w_h[:, 256:] = 0.55 + 0.15 * grain
    for py0, py1 in ((48, 220), (268, 460)):
        w_img[py0:py1, 290:478, :3] *= 0.80
        w_h[py0:py1, 290:478] = 0.35
    # Brass doorknob
    w_img[245:265, 465:482, :3] = (0.82, 0.66, 0.28)
    w_orm[245:265, 465:482, 1] = 0.28
    w_orm[245:265, 465:482, 2] = 0.88
    T["win_door"] = (
        save_png(os.path.join(TEX_DIR, "house_windoor_alb.png"), np.clip(w_img, 0, 1), 'sRGB'),
        save_png(os.path.join(TEX_DIR, "house_windoor_nrm.png"), height_to_normal(w_h, 2.4), 'Non-Color'),
        save_png(os.path.join(TEX_DIR, "house_windoor_orm.png"), w_orm, 'Non-Color'),
        save_png(os.path.join(TEX_DIR, "house_windoor_em.png"), w_em, 'sRGB'),
    )

    # Panel blocks (K5, K5s, P9, T12)
    T["panel_k5"] = generate_concrete_panel_pbr(TEX_DIR, "panel_k5", base_rgb=(0.76, 0.73, 0.68), floors=5, bays=10, lit_rate=0.22, size_per_bay=88, seed=201)
    T["panel_k5s"] = generate_concrete_panel_pbr(TEX_DIR, "panel_k5s", base_rgb=(0.73, 0.72, 0.69), floors=5, bays=6, lit_rate=0.24, size_per_bay=96, seed=202)
    T["panel_p9"] = generate_concrete_panel_pbr(TEX_DIR, "panel_p9", base_rgb=(0.78, 0.74, 0.68), floors=9, bays=8, lit_rate=0.21, size_per_bay=96, seed=203)
    T["panel_t12"] = generate_concrete_panel_pbr(TEX_DIR, "panel_t12", base_rgb=(0.75, 0.73, 0.70), floors=12, bays=4, lit_rate=0.23, size_per_bay=84, seed=204)
    T["balcony_green"] = generate_brick_stucco_pbr(TEX_DIR, "balcony_green", wall_rgb=(0.30, 0.44, 0.34), brick_mode=False, size=256, seed=205)
    T["concrete_trim"] = generate_brick_stucco_pbr(TEX_DIR, "concrete_trim", wall_rgb=(0.68, 0.67, 0.64), brick_mode=False, size=256, seed=206)

    # Industrial plant textures
    T["plant_steel"] = generate_corrugated_steel_pbr(TEX_DIR, "plant_steel", base_rgb=(0.50, 0.48, 0.45), rust_amount=0.38, size=512, seed=301)
    T["plant_steel_dark"] = generate_corrugated_steel_pbr(TEX_DIR, "plant_steel_dark", base_rgb=(0.34, 0.33, 0.32), rust_amount=0.32, size=512, seed=302)
    # Plant clerestory window strip emission
    ps_alb, ps_nrm, ps_orm = T["plant_steel"]
    # Build dedicated plant hall wall + clerestory window emission
    ph_img = np.array(fbm2d(512, 512, base_freq=8, octaves=4, seed=303), dtype=np.float32)
    yy, xx = np.mgrid[0:512, 0:512]
    wave = 0.5 + 0.5 * np.sin((xx / 512.0) * 2.0 * math.pi * 28.0)
    rust_m = np.clip((ph_img - 0.60) * 3.0, 0.0, 1.0)
    alb = np.ones((512, 512, 4), dtype=np.float32)
    alb[:, :, 0] = 0.52 * (0.88 + 0.16 * wave) * (1.0 - rust_m) + 0.40 * rust_m
    alb[:, :, 1] = 0.50 * (0.88 + 0.16 * wave) * (1.0 - rust_m) + 0.21 * rust_m
    alb[:, :, 2] = 0.47 * (0.88 + 0.16 * wave) * (1.0 - rust_m) + 0.13 * rust_m
    em = np.zeros((512, 512, 4), dtype=np.float32)
    em[:, :, 3] = 1.0
    orm = np.ones((512, 512, 4), dtype=np.float32)
    orm[:, :, 0] = 0.78 + 0.20 * wave
    orm[:, :, 1] = 0.48 + 0.40 * rust_m
    orm[:, :, 2] = 0.62 * (1.0 - rust_m)
    hmap = 0.30 + 0.45 * wave
    rng = np.random.default_rng(304)
    # Upper clerestory industrial window band
    for bx in range(16, 496, 64):
        alb[64:148, bx:bx + 44, :3] = (0.14, 0.16, 0.18)
        orm[64:148, bx:bx + 44, 1] = 0.15
        orm[64:148, bx:bx + 44, 2] = 0.0
        hmap[64:148, bx:bx + 44] = 0.18
        if rng.random() < 0.72:
            em[66:146, bx + 2:bx + 42, :3] = (0.98, 0.72, 0.38)
            em[66:146, bx + 22:bx + 24, :3] = 0.0
            em[104:106, bx + 2:bx + 42, :3] = 0.0
    T["plant_hall_wall"] = (
        save_png(os.path.join(TEX_DIR, "plant_hall_alb.png"), np.clip(alb, 0, 1), 'sRGB'),
        save_png(os.path.join(TEX_DIR, "plant_hall_nrm.png"), height_to_normal(hmap, 3.2), 'Non-Color'),
        save_png(os.path.join(TEX_DIR, "plant_hall_orm.png"), orm, 'Non-Color'),
        save_png(os.path.join(TEX_DIR, "plant_hall_em.png"), em, 'sRGB'),
    )

    # Chimney red/white aviation bands + soot
    ch_img = np.ones((512, 256, 4), dtype=np.float32)
    ch_h = np.full((512, 256), 0.5, dtype=np.float32)
    ch_orm = np.ones((512, 256, 4), dtype=np.float32)
    cn = fbm2d(512, 256, base_freq=18, octaves=4, seed=305)
    for b in range(8):
        y0, y1 = b * 64, (b + 1) * 64
        col = (0.74, 0.17, 0.13) if (b % 2 == 0) else (0.90, 0.88, 0.83)
        for c in range(3):
            ch_img[y0:y1, :, c] = col[c] * (0.86 + 0.20 * cn[y0:y1, :])
    # Soot darkening at top (rows 0..72)
    soot = np.clip(1.0 - np.arange(512)[:, None] / 72.0, 0.0, 1.0)
    ch_img[:, :, :3] *= (1.0 - 0.65 * soot[:, :, None])
    ch_h = 0.40 + 0.30 * cn
    ch_orm[:, :, 0] = 0.88
    ch_orm[:, :, 1] = 0.86
    ch_orm[:, :, 2] = 0.0
    T["chimney"] = (
        save_png(os.path.join(TEX_DIR, "plant_chimney_alb.png"), np.clip(ch_img, 0, 1), 'sRGB'),
        save_png(os.path.join(TEX_DIR, "plant_chimney_nrm.png"), height_to_normal(ch_h, 2.4), 'Non-Color'),
        save_png(os.path.join(TEX_DIR, "plant_chimney_orm.png"), ch_orm, 'Non-Color'),
    )

    # Church whitewashed dressed limestone & dark metallic onion dome
    T["church_stone"] = generate_brick_stucco_pbr(TEX_DIR, "church_limestone", wall_rgb=(0.91, 0.89, 0.84), brick_mode=True, size=512, seed=401)
    dome_img = np.ones((512, 512, 4), dtype=np.float32)
    dome_n = fbm2d(512, 512, base_freq=14, octaves=3, seed=402)
    yy, xx = np.mgrid[0:512, 0:512]
    seam = np.power(1.0 - np.abs(np.sin((xx / 512.0) * math.pi * 24.0)), 14.0)
    for c, base in enumerate((0.14, 0.16, 0.20)):
        dome_img[:, :, c] = np.clip(base * (0.85 + 0.24 * dome_n) * (1.0 - 0.25 * seam), 0.0, 1.0)
    dome_orm = np.ones((512, 512, 4), dtype=np.float32)
    dome_orm[:, :, 0] = 0.94 - 0.2 * seam
    dome_orm[:, :, 1] = 0.26 + 0.14 * dome_n
    dome_orm[:, :, 2] = 0.86
    T["church_dome"] = (
        save_png(os.path.join(TEX_DIR, "church_dome_alb.png"), dome_img, 'sRGB'),
        save_png(os.path.join(TEX_DIR, "church_dome_nrm.png"), height_to_normal(0.5 + 0.35 * seam + 0.1 * dome_n, 2.5), 'Non-Color'),
        save_png(os.path.join(TEX_DIR, "church_dome_orm.png"), dome_orm, 'Non-Color'),
    )
    T["church_gold"] = generate_roof_tile_pbr(TEX_DIR, "church_gold", tile_rgb=(0.86, 0.68, 0.24), standing_seam=True, size=256, seed=403)

    # Airfield hangar & tower & fuel tank & windsock
    T["hangar_siding"] = generate_corrugated_steel_pbr(TEX_DIR, "hangar_siding", base_rgb=(0.80, 0.81, 0.80), rust_amount=0.06, size=512, seed=501)
    T["hangar_door"] = generate_corrugated_steel_pbr(TEX_DIR, "hangar_door", base_rgb=(0.44, 0.48, 0.52), rust_amount=0.08, size=512, seed=502)
    T["tower_brick"] = generate_concrete_panel_pbr(TEX_DIR, "tower_brick", base_rgb=(0.64, 0.34, 0.26), floors=3, bays=3, lit_rate=0.35, size_per_bay=128, seed=503)
    T["office_wall"] = generate_concrete_panel_pbr(TEX_DIR, "office_wall", base_rgb=(0.88, 0.86, 0.81), floors=1, bays=4, lit_rate=0.35, size_per_bay=128, seed=504)
    # Fuel tank white with red/yellow hazard band
    ft_img = np.ones((512, 512, 4), dtype=np.float32)
    ft_n = fbm2d(512, 512, base_freq=16, octaves=3, seed=505)
    ft_img[:, :, :3] = (0.86 + 0.08 * ft_n)[:, :, None]
    ft_img[220:250, :, :3] = (0.78, 0.18, 0.14)
    ft_img[250:268, :, :3] = (0.90, 0.72, 0.14)
    ft_orm = np.ones((512, 512, 4), dtype=np.float32)
    ft_orm[:, :, 0] = 0.96
    ft_orm[:, :, 1] = 0.36 + 0.12 * ft_n
    ft_orm[:, :, 2] = 0.30
    T["fuel_tank"] = (
        save_png(os.path.join(TEX_DIR, "fuel_tank_alb.png"), np.clip(ft_img, 0, 1), 'sRGB'),
        save_png(os.path.join(TEX_DIR, "fuel_tank_nrm.png"), height_to_normal(0.5 + 0.1 * ft_n, 1.5), 'Non-Color'),
        save_png(os.path.join(TEX_DIR, "fuel_tank_orm.png"), ft_orm, 'Non-Color'),
    )
    # Windsock orange/white bands
    ws_img = np.ones((256, 512, 4), dtype=np.float32)
    ws_n = fbm2d(256, 512, base_freq=22, octaves=3, seed=506)
    for b in range(5):
        x0, x1 = int(b * 512 / 5), int((b + 1) * 512 / 5)
        col = (0.95, 0.34, 0.08) if (b % 2 == 0) else (0.94, 0.93, 0.90)
        for c in range(3):
            ws_img[:, x0:x1, c] = col[c] * (0.90 + 0.16 * ws_n[:, x0:x1])
    ws_orm = np.ones((256, 512, 4), dtype=np.float32)
    ws_orm[:, :, 0] = 0.95
    ws_orm[:, :, 1] = 0.82
    ws_orm[:, :, 2] = 0.0
    T["windsock"] = (
        save_png(os.path.join(TEX_DIR, "windsock_alb.png"), np.clip(ws_img, 0, 1), 'sRGB'),
        save_png(os.path.join(TEX_DIR, "windsock_nrm.png"), height_to_normal(0.5 + 0.2 * ws_n, 2.0), 'Non-Color'),
        save_png(os.path.join(TEX_DIR, "windsock_orm.png"), ws_orm, 'Non-Color'),
    )
    return T


def _uv_map_quad_bm(bm: bmesh.types.BMesh, u0: float, u1: float, v0: float, v1: float) -> None:
    uv_layer = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        if len(f.verts) == 4:
            for lp, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                lp[uv_layer].uv = uv


def _add_mapped_window_and_door(
    frame_bms: list,
    glass_bms: list,
    w: float,
    h: float,
    center,
    yaw: float,
    is_door: bool = False,
    mullions: bool = True,
):
    fbm, _ = add_recessed_window_bm(w, h, center, yaw=yaw, frame_w=0.08, depth=0.16, mullions=(mullions and not is_door))
    frame_bms.append(fbm)

    # Create explicit front-facing quad in glass_bms with clean 0..1 atlas UVs (left half = window, right half = door)
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    rm = Euler((0, 0, yaw), 'XYZ').to_matrix()
    c = Vector(center)
    hw, hh = w * 0.5, h * 0.5
    pts = [Vector((-hw, -0.04, -hh)), Vector((hw, -0.04, -hh)), Vector((hw, -0.04, hh)), Vector((-hw, -0.04, hh))]
    vs = [bm.verts.new(c + rm @ p) for p in pts]
    f = bm.faces.new(vs)
    u0, u1 = (0.52, 0.98) if is_door else (0.02, 0.48)
    for lp, uv in zip(f.loops, ((u0, 0.02), (u1, 0.02), (u1, 0.98), (u0, 0.98))):
        lp[uv_layer].uv = uv
    glass_bms.append(bm)


# ---------------------------------------------------------------------------
# 1. PRIVATE HOUSES (house_private_a.glb, house_private_b.glb)
# ---------------------------------------------------------------------------

def build_private_house(name: str, two_story: bool, T: dict) -> None:
    reset_scene()
    if two_story:
        W, D, H = 9.4, 7.6, 5.6
        ridge_h = 2.8
        stucco_t = T["stucco_warm"]
        roof_t = T["roof_terracotta"]
        plinth_t = T["brick_red"]
        hip = True
    else:
        W, D, H = 9.0, 7.2, 3.4
        ridge_h = 2.7
        stucco_t = T["stucco_cream"]
        roof_t = T["roof_shingle"]
        plinth_t = T["stone_plinth"]
        hip = False

    mat_wall = make_pbr_mat(f"{name}_Wall", *stucco_t, roughness_scale=1.0, metallic_scale=0.0)
    mat_roof = make_pbr_mat(f"{name}_Roof", *roof_t, roughness_scale=1.0, metallic_scale=0.0)
    mat_trim = make_pbr_mat(f"{name}_Trim", *plinth_t, roughness_scale=1.0, metallic_scale=0.0)
    mat_win = make_pbr_mat(f"{name}_WinDoor", *T["win_door"], roughness_scale=1.0, metallic_scale=1.0, emission_strength=1.0)

    # Surface 0: Main stucco walls + gable end triangles
    wall_parts = [bm_box(W, D, H - 0.55, center=(0, 0, 0.55 + (H - 0.55) * 0.5), uv_scale=0.28)]
    if not hip:
        # Gable end masonry infill at X = +/- W/2
        for sx in (-1.0, 1.0):
            gbm = bmesh.new()
            uv_l = gbm.loops.layers.uv.new("UVMap")
            x = sx * (W * 0.5 - 0.02)
            v0 = gbm.verts.new(Vector((x, -D * 0.5, H)))
            v1 = gbm.verts.new(Vector((x, D * 0.5, H)))
            v2 = gbm.verts.new(Vector((x, 0.0, H + ridge_h)))
            f = gbm.faces.new((v0, v1, v2) if sx > 0 else (v1, v0, v2))
            for lp in f.loops:
                lp[uv_l].uv = (lp.vert.co.y * 0.28, lp.vert.co.z * 0.28)
            wall_parts.append(gbm)
    if not two_story:
        # Reference cottage small side lean-to porch annex on -X
        wall_parts.append(bm_box(2.2, 2.8, 2.2, center=(-W * 0.5 - 1.05, 0.4, 1.1), uv_scale=0.28))

    # Surface 1: Steeply pitched overhanging roof
    roof_parts = [add_pitched_roof_bm(W, D, z_eave=H - 0.08, ridge_h=ridge_h, overhang=0.48, thickness=0.18, hip=hip, uv_scale=0.42)]
    if not two_story:
        roof_parts.append(bm_box(2.4, 3.1, 0.16, center=(-W * 0.5 - 1.1, 0.4, 2.35), rot=(0, -0.35, 0), uv_scale=0.45))

    # Surface 2: Stone/brick foundation plinth + chimney + window casings + entry stoop
    trim_parts = [
        bm_box(W + 0.16, D + 0.16, 0.62, center=(0, 0, 0.31), uv_scale=0.45),
        # Tapered exterior gable-end chimney stack
        bm_box(1.05, 1.05, H + ridge_h + 0.6, center=(-W * 0.5 - 0.32, 0.0, (H + ridge_h + 0.6) * 0.5), uv_scale=0.45),
        bm_box(1.22, 1.22, 0.18, center=(-W * 0.5 - 0.32, 0.0, H + ridge_h + 0.68), uv_scale=0.45),
        # Entry doorstep
        bm_box(1.6, 0.9, 0.18, center=(-1.0, -D * 0.5 - 0.45, 0.09), uv_scale=0.5),
    ]
    if two_story:
        # Front entry porch canopy & posts
        trim_parts.append(bm_box(2.2, 1.2, 0.14, center=(-1.0, -D * 0.5 - 0.55, 2.65), rot=(0.18, 0, 0), uv_scale=0.5))
        for px in (-1.95, -0.05):
            trim_parts.append(bm_box(0.14, 0.14, 2.55, center=(px, -D * 0.5 - 1.0, 1.28), uv_scale=0.5))

    # Surface 3: Recessed framed windows + doors with night emission
    win_parts = []
    # Front (-Y) facade
    _add_mapped_window_and_door(trim_parts, win_parts, 1.15, 2.15, (-1.0, -D * 0.5 - 0.02, 1.18), 0.0, is_door=True)
    _add_mapped_window_and_door(trim_parts, win_parts, 1.35, 1.35, (-2.8, -D * 0.5 - 0.02, 1.65), 0.0, is_door=False)
    _add_mapped_window_and_door(trim_parts, win_parts, 1.35, 1.35, (1.2, -D * 0.5 - 0.02, 1.65), 0.0, is_door=False)
    _add_mapped_window_and_door(trim_parts, win_parts, 1.35, 1.35, (3.1, -D * 0.5 - 0.02, 1.65), 0.0, is_door=False)
    # Back (+Y) facade
    _add_mapped_window_and_door(trim_parts, win_parts, 1.35, 1.35, (-2.4, D * 0.5 + 0.02, 1.65), math.pi, is_door=False)
    _add_mapped_window_and_door(trim_parts, win_parts, 1.35, 1.35, (0.2, D * 0.5 + 0.02, 1.65), math.pi, is_door=False)
    _add_mapped_window_and_door(trim_parts, win_parts, 1.35, 1.35, (2.6, D * 0.5 + 0.02, 1.65), math.pi, is_door=False)
    # East (+X) gable end
    _add_mapped_window_and_door(trim_parts, win_parts, 1.25, 1.30, (W * 0.5 + 0.02, -1.5, 1.65), math.pi * 0.5, is_door=False)
    _add_mapped_window_and_door(trim_parts, win_parts, 1.25, 1.30, (W * 0.5 + 0.02, 1.5, 1.65), math.pi * 0.5, is_door=False)

    if two_story:
        for wx in (-2.8, -1.0, 1.2, 3.1):
            _add_mapped_window_and_door(trim_parts, win_parts, 1.25, 1.30, (wx, -D * 0.5 - 0.02, 4.15), 0.0, is_door=False)
        for wx in (-2.4, 0.2, 2.6):
            _add_mapped_window_and_door(trim_parts, win_parts, 1.25, 1.30, (wx, D * 0.5 + 0.02, 4.15), math.pi, is_door=False)

    create_multi_surface_object(
        name,
        [
            (bm_merge(wall_parts), mat_wall, False),
            (bm_merge(roof_parts), mat_roof, False),
            (bm_merge(trim_parts), mat_trim, False),
            (bm_merge(win_parts), mat_win, False),
        ],
        split_angle=0.0,
    )
    _save_and_export(name, 2500)


# ---------------------------------------------------------------------------
# 2. SOVIET CONCRETE PANEL BLOCKS (K5, K5s, P9, T12)
# ---------------------------------------------------------------------------

def _uv_panel_box(W: float, D: float, H: float, u_reps_long: float = 1.0, u_reps_short: float = 0.4) -> bmesh.types.BMesh:
    """Closed manifold box with clean 0..1 vertical facade UVs (bottom plinth at z=0, top floor at z=H)."""
    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.new("UVMap")
    hw, hd = W * 0.5, D * 0.5
    faces = [
        (Vector((-hw, -hd, 0)), Vector((hw, -hd, 0)), Vector((hw, -hd, H)), Vector((-hw, -hd, H)), u_reps_long),
        (Vector((hw, hd, 0)), Vector((-hw, hd, 0)), Vector((-hw, hd, H)), Vector((hw, hd, H)), u_reps_long),
        (Vector((hw, -hd, 0)), Vector((hw, hd, 0)), Vector((hw, hd, H)), Vector((hw, -hd, H)), u_reps_short),
        (Vector((-hw, hd, 0)), Vector((-hw, -hd, 0)), Vector((-hw, -hd, H)), Vector((-hw, hd, H)), u_reps_short),
    ]
    for p0, p1, p2, p3, urep in faces:
        vs = [bm.verts.new(p) for p in (p0, p1, p2, p3)]
        f = bm.faces.new(vs)
        for lp, uv in zip(f.loops, ((0.0, 0.0), (urep, 0.0), (urep, 1.0), (0.0, 1.0))):
            lp[uv_l].uv = uv
    # Top and bottom caps so recalc_face_normals always faces outward!
    for cap_pts in (
        (Vector((-hw, hd, H)), Vector((-hw, -hd, H)), Vector((hw, -hd, H)), Vector((hw, hd, H))),
        (Vector((-hw, -hd, 0)), Vector((-hw, hd, 0)), Vector((hw, hd, 0)), Vector((hw, -hd, 0))),
    ):
        fc = bm.faces.new([bm.verts.new(p) for p in cap_pts])
        for lp in fc.loops:
            lp[uv_l].uv = (0.0, 1.0)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.001)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def build_panel_block(name: str, W: float, H: float, D: float, floors: int, bays_x: int, tex_key: str, T: dict) -> None:
    reset_scene()
    mat_facade = make_pbr_mat(f"{name}_Facade", *T[tex_key], roughness_scale=1.0, metallic_scale=0.0, emission_strength=1.0)
    mat_balc = make_pbr_mat(f"{name}_Balcony", *T["balcony_green"], roughness_scale=1.0, metallic_scale=0.0)
    mat_roof = make_pbr_mat(f"{name}_Roof", *T["roof_tar"], roughness_scale=1.0, metallic_scale=0.0)

    # Surface 0: Precast concrete facade walls
    wall_bm = _uv_panel_box(W, D, H, u_reps_long=1.0, u_reps_short=round(D / max(W, 1.0) * 2.0) * 0.5 or 0.5)

    # Surface 1: Projecting balconies + entry canopies + ground plinth trim
    balc_parts = []
    fh = H / float(floors)
    bay_w = W / float(bays_x)
    # Place vertical columns of projecting balconies matching Tbilisi Brezhnevka reference
    balc_cols = [b for b in range(1, bays_x - 1, 2)]
    if not balc_cols:
        balc_cols = [1]
    # Keep total balcony count reasonable so tri count stays <= 2,500
    step_f = 1 if floors <= 5 else (2 if floors <= 9 else 2)
    for b in balc_cols:
        bx = -W * 0.5 + (b + 0.5) * bay_w
        bw = min(bay_w * 0.84, 3.6)
        for f in range(1, floors, step_f):
            fz = f * fh
            for sy in (-1.0, 1.0):
                by = sy * (D * 0.5 + 0.52)
                # Concrete slab + front/side railing
                balc_parts.append(bm_box(bw, 1.05, 0.16, center=(bx, by, fz + 0.08), uv_scale=0.5))
                balc_parts.append(bm_box(bw, 0.10, 0.92, center=(bx, by + sy * 0.48, fz + 0.60), uv_scale=0.5))
                balc_parts.append(bm_box(0.08, 1.02, 0.92, center=(bx - bw * 0.5 + 0.04, by, fz + 0.60), uv_scale=0.5))
                balc_parts.append(bm_box(0.08, 1.02, 0.92, center=(bx + bw * 0.5 - 0.04, by, fz + 0.60), uv_scale=0.5))
    # Ground-floor stairwell entry canopies
    for e_idx in range(max(1, bays_x // 4)):
        ex = -W * 0.5 + (e_idx + 0.5) * (W / max(1, bays_x // 4))
        balc_parts.append(bm_box(2.6, 1.2, 0.18, center=(ex, -D * 0.5 - 0.55, 2.75), uv_scale=0.5))

    # Surface 2: Parapet roof coping, tar roof deck, elevator shaft penthouse, rooftop HVAC
    par_h = 0.68
    par_t = 0.38
    roof_parts = [
        bm_box(W - 0.2, D - 0.2, 0.2, center=(0, 0, H - 0.1), uv_scale=0.2),
        bm_box(W + 0.1, par_t, par_h, center=(0, -D * 0.5 + par_t * 0.5, H + par_h * 0.5 - 0.05), uv_scale=0.4),
        bm_box(W + 0.1, par_t, par_h, center=(0, D * 0.5 - par_t * 0.5, H + par_h * 0.5 - 0.05), uv_scale=0.4),
        bm_box(par_t, D - par_t * 1.8, par_h, center=(-W * 0.5 + par_t * 0.5, 0, H + par_h * 0.5 - 0.05), uv_scale=0.4),
        bm_box(par_t, D - par_t * 1.8, par_h, center=(W * 0.5 - par_t * 0.5, 0, H + par_h * 0.5 - 0.05), uv_scale=0.4),
        # Rooftop elevator shaft penthouse
        bm_box(4.8, 3.8, 2.5, center=(0, 0, H + 1.25), uv_scale=0.35),
        bm_box(5.1, 4.1, 0.18, center=(0, 0, H + 2.55), uv_scale=0.35),
        # Rooftop HVAC unit + exhaust fan hood + TV antenna mast
        bm_box(2.2, 1.6, 1.1, center=(-min(W * 0.25, 5.0), 1.0, H + 0.55), uv_scale=0.5),
        bm_cylinder(0.42, 0.42, 0.35, segs=8, center=(-min(W * 0.25, 5.0) - 0.5, 1.0, H + 1.25), uv_scale=0.5),
        bm_cylinder(0.06, 0.08, 3.6, segs=6, center=(1.8, 0.8, H + 4.3), uv_scale=0.5),
    ]

    create_multi_surface_object(
        name,
        [
            (wall_bm, mat_facade, False),
            (bm_merge(balc_parts), mat_balc, False),
            (bm_merge(roof_parts), mat_roof, False),
        ],
        split_angle=0.0,
    )
    _save_and_export(name, 2500)


# ---------------------------------------------------------------------------
# 3. FERRO-ALLOY INDUSTRIAL PLANT (hall, chimney, gastank, conveyor)
# ---------------------------------------------------------------------------

def build_plant_assets(T: dict) -> None:
    # A. plant_hall.glb (60m x 28m x 20m wall, clerestory monitor to 26.5m)
    reset_scene()
    mat_wall = make_pbr_mat("PlantHall_Wall", *T["plant_hall_wall"], roughness_scale=1.0, metallic_scale=1.0, emission_strength=1.0)
    mat_steel = make_pbr_mat("PlantHall_Steel", *T["plant_steel_dark"], roughness_scale=1.0, metallic_scale=1.0)

    W, D, H = 60.0, 28.0, 20.0
    wall_parts = [
        _uv_panel_box(W, D, H, u_reps_long=3.0, u_reps_short=1.5),
        # Clerestory roof monitor (seated cleanly into pitched main roof ridge)
        _uv_panel_box(W - 6.0, 7.6, 3.8, u_reps_long=3.0, u_reps_short=0.5),
    ]
    bmesh.ops.translate(wall_parts[1], verts=wall_parts[1].verts, vec=Vector((0, 0, H + 2.6)))

    steel_parts = [
        # Main pitched roof
        add_pitched_roof_bm(W, D, z_eave=H - 0.1, ridge_h=4.2, overhang=0.6, thickness=0.22, hip=False, uv_scale=0.18),
        # Clerestory monitor roof
        add_pitched_roof_bm(W - 6.0, 7.6, z_eave=H + 6.3, ridge_h=1.4, overhang=0.4, thickness=0.18, hip=False, uv_scale=0.25),
    ]
    # Vertical structural steel pilasters along flanks
    for ix in range(7):
        px = -W * 0.5 + ix * (W / 6.0)
        for sy in (-1.0, 1.0):
            steel_parts.append(bm_box(0.55, 0.75, H, center=(px, sy * (D * 0.5 + 0.15), H * 0.5), uv_scale=0.4))
    # External overhead exhaust header pipe & brackets
    steel_parts.append(bm_cylinder(0.75, 0.75, W - 4.0, segs=12, center=(0, -D * 0.5 - 1.3, H * 0.68), rot=(0, math.pi * 0.5, 0), uv_scale=0.35))
    for ix in range(5):
        px = -W * 0.4 + ix * (W * 0.2)
        steel_parts.append(bm_box(0.35, 1.5, 0.4, center=(px, -D * 0.5 - 0.75, H * 0.64), uv_scale=0.5))
    # Industrial roll-up doors on front & end
    for dx in (-18.0, 18.0):
        steel_parts.append(bm_box(7.5, 0.3, 6.2, center=(dx, -D * 0.5 - 0.05, 3.1), uv_scale=0.4))

    create_multi_surface_object(
        "plant_hall",
        [
            (bm_merge(wall_parts), mat_wall, False),
            (bm_merge(steel_parts), mat_steel, False),
        ],
        split_angle=35.0,
    )
    _save_and_export("plant_hall", 12000)

    # B. plant_chimney.glb (canonical height 100m, r_bot=4.0m, r_top=2.88m -> Z=0..100)
    reset_scene()
    mat_ch = make_pbr_mat("PlantChimney_Band", *T["chimney"], roughness_scale=1.0, metallic_scale=0.0)
    mat_cat = make_pbr_mat("PlantChimney_Steel", *T["plant_steel_dark"], roughness_scale=1.0, metallic_scale=1.0)
    Hc = 100.0
    rb, rt = 4.0, 2.88
    ch_bm = bmesh.new()
    uv_l = ch_bm.loops.layers.uv.new("UVMap")
    segs = 24
    rings = []
    for iz in range(9):
        t = iz / 8.0
        z = t * Hc
        r = rb + (rt - rb) * t
        ring = [ch_bm.verts.new(Vector((math.cos(k / segs * math.tau) * r, math.sin(k / segs * math.tau) * r, z))) for k in range(segs)]
        rings.append((t, ring))
    for iz in range(8):
        v0, r0 = rings[iz]
        v1, r1 = rings[iz + 1]
        for k in range(segs):
            kn = (k + 1) % segs
            f = ch_bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
            f.smooth = True
            for lp, uv in zip(f.loops, ((k / segs, v0), ((k + 1) / segs, v0), ((k + 1) / segs, v1), (k / segs, v1))):
                lp[uv_l].uv = uv
    ch_bm.faces.new(list(reversed(rings[0][1])))
    ch_bm.faces.new(rings[-1][1])

    cat_parts = []
    for z_cat in (55.0, 97.5):
        rc = rb + (rt - rb) * (z_cat / Hc)
        # Octagonal maintenance catwalk deck + handrail
        cat_parts.append(bm_cylinder(rc + 1.05, rc + 1.05, 0.25, segs=16, center=(0, 0, z_cat), uv_scale=0.5))
        for k in range(16):
            a0 = k / 16.0 * math.tau
            a1 = (k + 1) / 16.0 * math.tau
            rr = rc + 0.98
            p0 = Vector((math.cos(a0) * rr, math.sin(a0) * rr, z_cat + 1.05))
            p1 = Vector((math.cos(a1) * rr, math.sin(a1) * rr, z_cat + 1.05))
            cat_parts.append(add_truss_beam_bm(p0, p1, thickness=0.08))
            cat_parts.append(add_truss_beam_bm(Vector((p0.x, p0.y, z_cat)), p0, thickness=0.08))
    # Concrete base collar
    cat_parts.append(bm_cylinder(rb + 0.55, rb + 0.75, 3.2, segs=16, center=(0, 0, 1.6), uv_scale=0.4))

    create_multi_surface_object(
        "plant_chimney",
        [
            (ch_bm, mat_ch, True),
            (bm_merge(cat_parts), mat_cat, False),
        ],
        split_angle=45.0,
    )
    _save_and_export("plant_chimney", 12000)

    # C. plant_gastank.glb (domed blast-furnace scrubber tower, unit radius=1.0 scaled or canonical r=9, h=14)
    reset_scene()
    mat_gt = make_pbr_mat("GasTank_Body", *T["plant_steel"], roughness_scale=1.0, metallic_scale=1.0)
    mat_gt_d = make_pbr_mat("GasTank_Steel", *T["plant_steel_dark"], roughness_scale=1.0, metallic_scale=1.0)
    Rg, Hg = 9.0, 13.5
    gt_parts = [bm_cylinder(Rg, Rg, Hg, segs=24, center=(0, 0, Hg * 0.5), uv_scale=0.14)]
    # Domed top
    d_bm = bmesh.new()
    bmesh.ops.create_uvsphere(d_bm, u_segments=24, v_segments=10, radius=Rg)
    for v in list(d_bm.verts):
        if v.co.z < -0.01:
            v.co.z = 0.0
        else:
            v.co.z *= 0.38
        v.co.z += Hg
    ensure_box_uvs_bmesh(d_bm, scale=0.15)
    gt_parts.append(d_bm)

    rib_parts = [
        bm_cylinder(Rg + 0.45, Rg + 0.55, 1.0, segs=24, center=(0, 0, 0.5), uv_scale=0.3),
        bm_cylinder(Rg + 0.85, Rg + 0.85, 0.22, segs=24, center=(0, 0, Hg - 0.5), uv_scale=0.3),
        bm_cylinder(1.5, 1.5, 2.2, segs=12, center=(0, 0, Hg + Rg * 0.38 + 0.6), uv_scale=0.4),
    ]
    for k in range(12):
        a = k / 12.0 * math.tau
        rib_parts.append(bm_box(0.32, 0.45, Hg, center=(math.cos(a) * (Rg + 0.12), math.sin(a) * (Rg + 0.12), Hg * 0.5), rot=(0, 0, a), uv_scale=0.4))
    create_multi_surface_object(
        "plant_gastank",
        [
            (bm_merge(gt_parts), mat_gt, True),
            (bm_merge(rib_parts), mat_gt_d, False),
        ],
        split_angle=42.0,
    )
    _save_and_export("plant_gastank", 12000)

    # D. plant_conveyor.glb (40m elevated steel truss ore conveyor gallery along -Y..+Y, z=0..3m)
    reset_scene()
    mat_cov = make_pbr_mat("Conveyor_Hood", *T["plant_steel"], roughness_scale=1.0, metallic_scale=1.0)
    mat_truss = make_pbr_mat("Conveyor_Truss", *T["plant_steel_dark"], roughness_scale=1.0, metallic_scale=1.0)
    Lc = 40.0
    hood_parts = [
        bm_cylinder(1.25, 1.25, Lc, segs=10, center=(0, 0, 1.65), rot=(math.pi * 0.5, 0, 0), uv_scale=0.25),
        bm_box(2.5, Lc, 0.35, center=(0, 0, 0.25), uv_scale=0.25),
    ]
    truss_parts = []
    n_bays = 10
    dy = Lc / n_bays
    for sx in (-1.3, 1.3):
        truss_parts.append(add_truss_beam_bm((sx, -Lc * 0.5, 0.1), (sx, Lc * 0.5, 0.1), thickness=0.14))
        truss_parts.append(add_truss_beam_bm((sx, -Lc * 0.5, 2.2), (sx, Lc * 0.5, 2.2), thickness=0.14))
        for i in range(n_bays + 1):
            y0 = -Lc * 0.5 + i * dy
            truss_parts.append(add_truss_beam_bm((sx, y0, 0.1), (sx, y0, 2.2), thickness=0.11))
            if i < n_bays:
                y1 = y0 + dy
                truss_parts.append(add_truss_beam_bm((sx, y0, 0.1), (sx, y1, 2.2), thickness=0.09))
                truss_parts.append(add_truss_beam_bm((sx, y0, 2.2), (sx, y1, 0.1), thickness=0.09))
    create_multi_surface_object(
        "plant_conveyor",
        [
            (bm_merge(hood_parts), mat_cov, True),
            (bm_merge(truss_parts), mat_truss, False),
        ],
        split_angle=35.0,
    )
    _save_and_export("plant_conveyor", 12000)


# ---------------------------------------------------------------------------
# 4. HILLTOP EASTERN ORTHODOX CHURCH (church.glb)
# ---------------------------------------------------------------------------

def _onion_dome_bm(radius: float, height: float, center, segs: int = 20) -> bmesh.types.BMesh:
    """Builds a bulbous Russian/Orthodox onion dome profile revolved around Z."""
    # Profile (r_norm, z_norm)
    prof = [
        (0.74, 0.00),
        (0.95, 0.18),
        (1.00, 0.34),
        (0.86, 0.52),
        (0.56, 0.68),
        (0.26, 0.82),
        (0.10, 0.94),
        (0.02, 1.00),
    ]
    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.new("UVMap")
    cx, cy, cz = center
    rings = []
    for rn, zn in prof:
        r = radius * rn
        z = cz + height * zn
        ring = [bm.verts.new(Vector((cx + math.cos(k / segs * math.tau) * r, cy + math.sin(k / segs * math.tau) * r, z))) for k in range(segs)]
        rings.append((zn, ring))
    for i in range(len(rings) - 1):
        v0, r0 = rings[i]
        v1, r1 = rings[i + 1]
        for k in range(segs):
            kn = (k + 1) % segs
            f = bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
            f.smooth = True
            for lp, uv in zip(f.loops, ((k / segs, v0), ((k + 1) / segs, v0), ((k + 1) / segs, v1), (k / segs, v1))):
                lp[uv_l].uv = uv
    bm.faces.new(list(reversed(rings[0][1])))
    bm.faces.new(rings[-1][1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def build_church(T: dict) -> None:
    reset_scene()
    mat_stone = make_pbr_mat("Church_Limestone", *T["church_stone"], roughness_scale=1.0, metallic_scale=0.0)
    mat_dome = make_pbr_mat("Church_Dome", *T["church_dome"], roughness_scale=1.0, metallic_scale=1.0)
    mat_gold = make_pbr_mat("Church_Gold", *T["church_gold"], roughness_scale=0.35, metallic_scale=1.0)
    mat_slit = make_mat("Church_Lancet", color=(0.08, 0.09, 0.11, 1.0), roughness=0.25, metallic=0.1)

    stone_parts = [
        # Main cubic nave (12.4 x 12.4 x 10.6 m)
        bm_box(12.4, 12.4, 10.6, center=(0, 0, 5.3), uv_scale=0.25),
        # Base plinth step
        bm_box(13.2, 13.2, 0.65, center=(0, 0, 0.325), uv_scale=0.35),
        # Three semicircular eastern apses (+Y in Blender)
        bm_cylinder(2.6, 2.7, 9.2, segs=12, center=(0, 6.0, 4.6), uv_scale=0.28),
        bm_cylinder(1.8, 1.9, 8.2, segs=10, center=(-3.5, 5.8, 4.1), uv_scale=0.28),
        bm_cylinder(1.8, 1.9, 8.2, segs=10, center=(3.5, 5.8, 4.1), uv_scale=0.28),
        # Western porch projection (-Y)
        bm_box(5.6, 2.2, 6.2, center=(0, -6.9, 3.1), uv_scale=0.28),
        # Tall cylindrical central drum
        bm_cylinder(3.15, 3.25, 7.2, segs=20, center=(0, 0, 14.2), uv_scale=0.28),
        # Drum stepped base pedestal
        bm_box(7.2, 7.2, 1.2, center=(0, 0, 11.2), uv_scale=0.3),
        # Side chapel / bell tower annex (matching reference side building at X=-10.5, Y=-3.0)
        bm_box(6.4, 8.2, 5.8, center=(-10.8, -1.5, 2.9), uv_scale=0.28),
        bm_cylinder(1.3, 1.35, 2.6, segs=14, center=(-10.8, -1.5, 7.6), uv_scale=0.3),
    ]
    # Vertical pilaster strips & arched zakomary gables on all 4 nave facades
    for rot_z in (0.0, math.pi * 0.5, math.pi, -math.pi * 0.5):
        rm = Euler((0, 0, rot_z), 'XYZ').to_matrix()
        for px in (-6.0, -2.0, 2.0, 6.0):
            p = rm @ Vector((px, -6.28, 5.3))
            stone_parts.append(bm_box(0.55, 0.28, 10.6, center=p, rot=(0, 0, rot_z), uv_scale=0.35))
        # Curved blind arcade (zakomary) gables at roofline
        for gx in (-4.0, 0.0, 4.0):
            gp = rm @ Vector((gx, -6.1, 10.65))
            stone_parts.append(bm_cylinder(1.9, 1.9, 0.45, segs=10, center=gp, rot=(math.pi * 0.5, 0, rot_z), uv_scale=0.35))

    # Recessed dark lancet windows on drum & nave
    slit_parts = []
    for k in range(8):
        a = k / 8.0 * math.tau
        slit_parts.append(bm_box(0.45, 0.22, 2.6, center=(math.cos(a) * 3.16, math.sin(a) * 3.16, 14.5), rot=(0, 0, a + math.pi * 0.5), uv_scale=0.5))
    for rot_z in (0.0, math.pi * 0.5, math.pi, -math.pi * 0.5):
        rm = Euler((0, 0, rot_z), 'XYZ').to_matrix()
        for wx in (-4.0, 0.0, 4.0):
            wp = rm @ Vector((wx, -6.24, 6.4))
            slit_parts.append(bm_box(0.55, 0.16, 2.6, center=wp, rot=(0, 0, rot_z), uv_scale=0.5))
    # Main dark portal doorway
    slit_parts.append(bm_box(1.8, 0.25, 3.2, center=(0, -8.02, 1.6), uv_scale=0.5))

    # Bulbous dark metallic onion domes & pitched chapel roof
    dome_parts = [
        _onion_dome_bm(3.75, 6.2, center=(0, 0, 17.6), segs=22),
        _onion_dome_bm(1.65, 2.8, center=(-10.8, -1.5, 8.8), segs=16),
        add_pitched_roof_bm(6.4, 8.2, z_eave=5.75, ridge_h=1.6, overhang=0.35, thickness=0.16, hip=True, uv_scale=0.4),
    ]
    bmesh.ops.translate(dome_parts[2], verts=dome_parts[2].verts, vec=Vector((-10.8, -1.5, 0.0)))

    # Gilded Orthodox crosses & spire balls
    gold_parts = []
    for cx, cy, z_base, h_c in ((0.0, 0.0, 23.7, 2.8), (-10.8, -1.5, 11.5, 1.6)):
        gold_parts.append(bm_cylinder(0.28, 0.42, 0.6, segs=10, center=(cx, cy, z_base + 0.25), uv_scale=0.5))
        gold_parts.append(bm_box(0.14, 0.14, h_c, center=(cx, cy, z_base + h_c * 0.5 + 0.3), uv_scale=0.5))
        gold_parts.append(bm_box(h_c * 0.58, 0.14, 0.14, center=(cx, cy, z_base + h_c * 0.68), uv_scale=0.5))
        gold_parts.append(bm_box(h_c * 0.32, 0.12, 0.12, center=(cx, cy, z_base + h_c * 0.88), uv_scale=0.5))

    create_multi_surface_object(
        "church",
        [
            (bm_merge(stone_parts), mat_stone, False),
            (bm_merge(dome_parts), mat_dome, True),
            (bm_merge(gold_parts), mat_gold, False),
            (bm_merge(slit_parts), mat_slit, False),
        ],
        split_angle=40.0,
    )
    _save_and_export("church", 12000)


# ---------------------------------------------------------------------------
# 5. AIRFIELD COMPLEX (hangar, tower, office, fueltank, windsock, floodlight)
# ---------------------------------------------------------------------------

def build_airfield_assets(T: dict) -> None:
    # A. airfield_hangar.glb (30m wide X, 22m deep Y, 7m walls + arched roof to 11.3m; front door faces -Y -> Godot +Z)
    reset_scene()
    mat_siding = make_pbr_mat("Hangar_Siding", *T["hangar_siding"], roughness_scale=1.0, metallic_scale=1.0)
    mat_roof = make_pbr_mat("Hangar_Roof", *T["roof_seam_green"], roughness_scale=1.0, metallic_scale=1.0)
    mat_brick = make_pbr_mat("Hangar_Brick", *T["brick_red"], roughness_scale=1.0, metallic_scale=0.0)
    mat_door = make_pbr_mat("Hangar_Door", *T["hangar_door"], roughness_scale=1.0, metallic_scale=1.0)

    W, D, H = 30.0, 22.0, 7.0
    siding_parts = [
        # Side & rear walls
        bm_box(W, 0.4, H - 1.6, center=(0, D * 0.5 - 0.2, 1.6 + (H - 1.6) * 0.5), uv_scale=0.25),
        bm_box(0.4, D, H - 1.6, center=(-W * 0.5 + 0.2, 0, 1.6 + (H - 1.6) * 0.5), uv_scale=0.25),
        bm_box(0.4, D, H - 1.6, center=(W * 0.5 - 0.2, 0, 1.6 + (H - 1.6) * 0.5), uv_scale=0.25),
    ]
    # Arch roof (closed barrel vault slab along X, span along Y=22m -> r=11.3m scaled Z*0.38)
    arch_parts = []
    gable_parts = []
    segs = 20
    r = 11.3
    hl = 15.3
    for i in range(segs):
        a0 = i / segs * math.pi
        a1 = (i + 1) / segs * math.pi
        y0, z0 = math.cos(a0) * r, H + math.sin(a0) * r * 0.38
        y1, z1 = math.cos(a1) * r, H + math.sin(a1) * r * 0.38
        ym, zm = 0.5 * (y0 + y1), 0.5 * (z0 + z1)
        seg_len = math.hypot(y1 - y0, z1 - z0) + 0.04
        ang = math.atan2(z1 - z0, y1 - y0)
        arch_parts.append(bm_box(hl * 2.0, seg_len, 0.22, center=(0, ym, zm), rot=(ang, 0, 0), uv_scale=0.18))
        # Gable end vertical infill strips on +/-X (solid closed boxes so normals never invert)
        strip_h = max(0.2, zm - H)
        for sx in (-1.0, 1.0):
            gable_parts.append(bm_box(0.32, abs(y1 - y0) + 0.05, strip_h, center=(sx * (W * 0.5 - 0.16), ym, H + strip_h * 0.5), uv_scale=0.25))
    arch_bm = bm_merge(arch_parts)
    siding_parts.extend(gable_parts)

    # Brick corner pilasters & lower wainscot band (matching Moton Field reference!)
    brick_parts = [
        bm_box(W + 0.2, 0.5, 1.6, center=(0, D * 0.5 - 0.2, 0.8), uv_scale=0.35),
        bm_box(0.5, D + 0.2, 1.6, center=(-W * 0.5 + 0.2, 0, 0.8), uv_scale=0.35),
        bm_box(0.5, D + 0.2, 1.6, center=(W * 0.5 - 0.2, 0, 0.8), uv_scale=0.35),
    ]
    for cx, cy in ((-W * 0.5 + 0.6, -D * 0.5 + 0.4), (W * 0.5 - 0.6, -D * 0.5 + 0.4),
                   (-W * 0.5 + 0.6, D * 0.5 - 0.4), (W * 0.5 - 0.6, D * 0.5 - 0.4)):
        brick_parts.append(bm_box(1.5, 1.3, H + 0.4, center=(cx, cy, (H + 0.4) * 0.5), uv_scale=0.35))

    # Multi-panel sliding steel hangar doors (-Y side) + header beam + louver vents
    door_parts = [
        bm_box(26.8, 0.55, 0.42, center=(0, -D * 0.5 + 0.1, 6.45), uv_scale=0.35),
    ]
    for k in range(6):
        dx = -11.0 + k * 4.4
        dy_off = 0.08 if (k % 2 == 0) else -0.06
        door_parts.append(bm_box(4.35, 0.22, 6.2, center=(dx, -D * 0.5 + 0.18 + dy_off, 3.1), uv_scale=0.3))
    # Louver vents in gable ends
    for sx in (-1.0, 1.0):
        door_parts.append(bm_box(0.2, 1.4, 2.2, center=(sx * W * 0.5, 0, H + 2.1), uv_scale=0.5))

    create_multi_surface_object(
        "airfield_hangar",
        [
            (bm_merge(siding_parts), mat_siding, False),
            (arch_bm, mat_roof, True),
            (bm_merge(brick_parts), mat_brick, False),
            (bm_merge(door_parts), mat_door, False),
        ],
        split_angle=35.0,
    )
    _save_and_export("airfield_hangar", 12000)

    # B. airfield_tower.glb (6x6x9.2m brick shaft + sloped octagonal glass ATC cab 9.2..12.6m + radome + mast 15.6m)
    reset_scene()
    mat_tw_brick = make_pbr_mat("Tower_Brick", *T["tower_brick"], roughness_scale=1.0, metallic_scale=0.0, emission_strength=1.0)
    mat_tw_trim = make_pbr_mat("Tower_Trim", *T["concrete_trim"], roughness_scale=1.0, metallic_scale=0.0)
    mat_tw_roof = make_pbr_mat("Tower_Roof", *T["plant_steel_dark"], roughness_scale=1.0, metallic_scale=1.0)
    mat_tw_glass = make_mat("Tower_CabGlass", color=(0.18, 0.28, 0.34, 0.58), roughness=0.04, metallic=0.35, alpha=0.58)
    mat_radome = make_mat("Tower_Radome", color=(0.90, 0.90, 0.88, 1.0), roughness=0.35, metallic=0.1)

    shaft_bm = _uv_panel_box(6.0, 6.0, 9.0, u_reps_long=1.0, u_reps_short=1.0)
    trim_parts = [
        # Lower concrete plinth & upper gallery deck
        bm_box(6.4, 6.4, 0.5, center=(0, 0, 0.25), uv_scale=0.4),
        bm_cylinder(4.3, 3.8, 0.65, segs=8, center=(0, 0, 9.2), rot=(0, 0, math.pi / 8), uv_scale=0.3),
        # Gallery safety railing
    ]
    for k in range(8):
        a0 = k * math.tau / 8.0 + math.pi / 8
        a1 = (k + 1) * math.tau / 8.0 + math.pi / 8
        p0 = Vector((math.cos(a0) * 4.1, math.sin(a0) * 4.1, 10.2))
        p1 = Vector((math.cos(a1) * 4.1, math.sin(a1) * 4.1, 10.2))
        trim_parts.append(add_truss_beam_bm(p0, p1, thickness=0.08))
        trim_parts.append(add_truss_beam_bm(Vector((p0.x, p0.y, 9.4)), p0, thickness=0.08))

    # Sloped octagonal cab glass & steel mullions + overhanging roof + antenna
    cab_glass = bm_cylinder(4.1, 3.5, 3.1, segs=8, center=(0, 0, 10.95), rot=(0, 0, math.pi / 8), cap=False, uv_scale=0.4)
    cab_roof_parts = [
        bm_cylinder(4.8, 4.4, 0.5, segs=8, center=(0, 0, 12.6), rot=(0, 0, math.pi / 8), uv_scale=0.3),
        bm_box(0.16, 0.16, 2.8, center=(0, 0, 14.2), uv_scale=0.5),
    ]
    for k in range(8):
        a = k * math.tau / 8.0 + math.pi / 8
        cab_roof_parts.append(add_truss_beam_bm(
            Vector((math.cos(a) * 3.55, math.sin(a) * 3.55, 9.4)),
            Vector((math.cos(a) * 4.15, math.sin(a) * 4.15, 12.45)),
            thickness=0.12,
        ))
    # Radome sphere
    rad_bm = bmesh.new()
    bmesh.ops.create_uvsphere(rad_bm, u_segments=14, v_segments=8, radius=0.72)
    bmesh.ops.translate(rad_bm, verts=rad_bm.verts, vec=Vector((0, 0, 13.3)))
    ensure_box_uvs_bmesh(rad_bm, scale=0.5)

    create_multi_surface_object(
        "airfield_tower",
        [
            (shaft_bm, mat_tw_brick, False),
            (bm_merge(trim_parts), mat_tw_trim, False),
            (bm_merge(cab_roof_parts), mat_tw_roof, False),
            (cab_glass, mat_tw_glass, False),
            (rad_bm, mat_radome, True),
        ],
        split_angle=35.0,
    )
    _save_and_export("airfield_tower", 12000)

    # C. airfield_office.glb (10m x 8m x 4.0m clapboard/stucco operations building)
    reset_scene()
    mat_off_w = make_pbr_mat("Office_Wall", *T["office_wall"], roughness_scale=1.0, metallic_scale=0.0, emission_strength=1.0)
    mat_off_r = make_pbr_mat("Office_Roof", *T["roof_shingle"], roughness_scale=1.0, metallic_scale=0.0)
    mat_off_t = make_pbr_mat("Office_Trim", *T["brick_red"], roughness_scale=1.0, metallic_scale=0.0)
    mat_off_wd = make_pbr_mat("Office_WinDoor", *T["win_door"], roughness_scale=1.0, metallic_scale=1.0, emission_strength=1.0)

    off_wall = _uv_panel_box(10.0, 8.0, 4.0, u_reps_long=1.0, u_reps_short=0.75)
    off_roof = add_pitched_roof_bm(10.0, 8.0, z_eave=3.95, ridge_h=1.8, overhang=0.45, thickness=0.16, hip=True, uv_scale=0.4)
    off_trim_parts = [
        bm_box(10.2, 8.2, 0.48, center=(0, 0, 0.24), uv_scale=0.45),
        bm_box(2.2, 1.2, 0.14, center=(0, -4.55, 2.55), rot=(0.2, 0, 0), uv_scale=0.5),
        bm_box(1.8, 1.1, 0.20, center=(0, -4.55, 0.10), uv_scale=0.5),
        bm_box(1.4, 1.2, 0.75, center=(3.2, 1.6, 4.55), uv_scale=0.5),
    ]
    off_win_parts = []
    _add_mapped_window_and_door(off_trim_parts, off_win_parts, 1.15, 2.15, (0.0, -4.02, 1.18), 0.0, is_door=True)
    for wx in (-3.2, -1.6, 1.8, 3.4):
        _add_mapped_window_and_door(off_trim_parts, off_win_parts, 1.20, 1.25, (wx, -4.02, 1.75), 0.0, is_door=False)
        _add_mapped_window_and_door(off_trim_parts, off_win_parts, 1.20, 1.25, (wx, 4.02, 1.75), math.pi, is_door=False)
    for wy in (-2.0, 2.0):
        _add_mapped_window_and_door(off_trim_parts, off_win_parts, 1.20, 1.25, (-5.02, wy, 1.75), -math.pi * 0.5, is_door=False)
        _add_mapped_window_and_door(off_trim_parts, off_win_parts, 1.20, 1.25, (5.02, wy, 1.75), math.pi * 0.5, is_door=False)
    create_multi_surface_object(
        "airfield_office",
        [
            (off_wall, mat_off_w, False),
            (off_roof, mat_off_r, False),
            (bm_merge(off_trim_parts), mat_off_t, False),
            (bm_merge(off_win_parts), mat_off_wd, False),
        ],
        split_angle=0.0,
    )
    _save_and_export("airfield_office", 2500)

    # D. airfield_fueltank.glb (horizontal cylindrical tank r=1.6, L=7.0 on concrete cradles at Z=2.1)
    reset_scene()
    mat_ft = make_pbr_mat("FuelTank_Body", *T["fuel_tank"], roughness_scale=1.0, metallic_scale=1.0)
    mat_ft_c = make_pbr_mat("FuelTank_Cradle", *T["concrete_trim"], roughness_scale=1.0, metallic_scale=0.0)
    mat_ft_s = make_pbr_mat("FuelTank_Steel", *T["plant_steel_dark"], roughness_scale=1.0, metallic_scale=1.0)

    tank_bm = bmesh.new()
    bmesh.ops.create_uvsphere(tank_bm, u_segments=20, v_segments=12, radius=1.6)
    for v in tank_bm.verts:
        # Stretch cylinder barrel along X (length ~7m + domed caps)
        if v.co.x > 0.05:
            v.co.x = v.co.x * 0.65 + 3.2
        elif v.co.x < -0.05:
            v.co.x = v.co.x * 0.65 - 3.2
        v.co.z += 2.25
    ensure_box_uvs_bmesh(tank_bm, scale=0.14)

    cradle_bm = bm_merge([
        bm_box(0.55, 3.0, 1.3, center=(-2.4, 0, 0.65), uv_scale=0.4),
        bm_box(0.55, 3.0, 1.3, center=(2.4, 0, 0.65), uv_scale=0.4),
    ])
    steel_bm = bm_merge([
        bm_cylinder(0.35, 0.35, 0.35, segs=10, center=(0, 0, 3.95), uv_scale=0.5),
        bm_box(2.4, 0.9, 0.08, center=(0, 0, 3.92), uv_scale=0.5),
        add_truss_beam_bm((-1.2, -0.45, 4.7), (1.2, -0.45, 4.7), thickness=0.06),
        add_truss_beam_bm((-1.2, 0.45, 4.7), (1.2, 0.45, 4.7), thickness=0.06),
        bm_box(0.08, 0.6, 3.9, center=(3.5, -1.65, 1.95), uv_scale=0.5),
    ])
    create_multi_surface_object(
        "airfield_fueltank",
        [
            (tank_bm, mat_ft, True),
            (cradle_bm, mat_ft_c, False),
            (steel_bm, mat_ft_s, False),
        ],
        split_angle=45.0,
    )
    _save_and_export("airfield_fueltank", 2500)

    # E. windsock.glb (mast Z=0..6m, Empty "Arm" at (0,0,6) with fabric cone extending along -Y -> Godot +Z!)
    reset_scene()
    mat_mast = make_mat("Windsock_Mast", color=(0.88, 0.88, 0.86, 1.0), roughness=0.38, metallic=0.65)
    mat_sock = make_pbr_mat("Windsock_Fabric", *T["windsock"], cull_back=False, roughness_scale=1.0, metallic_scale=0.0)

    mast_bm = bm_merge([
        bm_cylinder(0.28, 0.34, 0.25, segs=10, center=(0, 0, 0.125), uv_scale=0.5),
        bm_cylinder(0.055, 0.085, 6.0, segs=10, center=(0, 0, 3.0), uv_scale=0.5),
    ])
    add_mesh_object("WindsockMast", mast_bm, mat=mat_mast, smooth=True, split_angle=40.0)

    arm_empty = make_empty("Arm", loc=(0.0, 0.0, 6.0))
    # Open-ended striped windsock cone along -Y (Y = -0.35 .. -3.35 -> Godot +Z!)
    sock_bm = bmesh.new()
    uv_l = sock_bm.loops.layers.uv.new("UVMap")
    segs = 18
    n_rings = 6
    rings = []
    for ir in range(n_rings + 1):
        t = ir / float(n_rings)
        y = -0.30 - t * 3.0
        r = 0.36 * (1.0 - t) + 0.14 * t
        ring = [sock_bm.verts.new(Vector((math.cos(k / segs * math.tau) * r, y, math.sin(k / segs * math.tau) * r))) for k in range(segs)]
        rings.append((t, ring))
    for ir in range(n_rings):
        u0, r0 = rings[ir]
        u1, r1 = rings[ir + 1]
        for k in range(segs):
            kn = (k + 1) % segs
            f = sock_bm.faces.new((r0[k], r1[k], r1[kn], r0[kn]))
            f.smooth = True
            for lp, uv in zip(f.loops, ((u0, k / segs), (u1, k / segs), (u1, (k + 1) / segs), (u0, (k + 1) / segs))):
                lp[uv_l].uv = uv
    bmesh.ops.recalc_face_normals(sock_bm, faces=sock_bm.faces)
    add_mesh_object("WindsockCone", sock_bm, mat=mat_sock, parent=arm_empty, smooth=True, split_angle=0.0)
    # Throat hoop + bridle struts attached to Arm
    hoop_bm = bm_merge([
        add_truss_beam_bm((0, 0, 0), (0, -0.30, 0.36), thickness=0.025),
        add_truss_beam_bm((0, 0, 0), (-0.31, -0.30, -0.18), thickness=0.025),
        add_truss_beam_bm((0, 0, 0), (0.31, -0.30, -0.18), thickness=0.025),
    ])
    add_mesh_object("WindsockBridle", hoop_bm, mat=mat_mast, parent=arm_empty, smooth=False, split_angle=0.0)
    _save_and_export("windsock", 2500)

    # F. floodlight_mast.glb (11.0m galvanized mast + twin floodlight housings at Z=11.0)
    reset_scene()
    mat_pole = make_pbr_mat("Flood_Pole", *T["plant_steel"], roughness_scale=0.6, metallic_scale=0.9)
    mat_head = make_pbr_mat("Flood_Housing", *T["plant_steel_dark"], roughness_scale=0.6, metallic_scale=0.9)
    mat_lens = make_mat("Flood_Lens", color=(0.95, 0.90, 0.76, 1.0), roughness=0.08, metallic=0.1, emission=(0.95, 0.88, 0.68), emission_strength=0.6)

    pole_parts = [
        bm_cylinder(0.32, 0.38, 0.35, segs=10, center=(0, 0, 0.175), uv_scale=0.5),
        bm_cylinder(0.11, 0.18, 11.0, segs=10, center=(0, 0, 5.5), uv_scale=0.35),
        bm_box(1.8, 0.16, 0.16, center=(0, 0, 11.0), uv_scale=0.5),
    ]
    for z_step in range(1, 20):
        pole_parts.append(bm_box(0.45, 0.05, 0.05, center=(0, 0.18, z_step * 0.52), uv_scale=0.5))
    head_parts = []
    lens_parts = []
    for hx in (-0.65, 0.65):
        head_parts.append(bm_box(0.55, 0.42, 0.34, center=(hx, -0.15, 11.18), rot=(-0.22, 0, 0), uv_scale=0.5))
        lens_parts.append(bm_box(0.46, 0.04, 0.26, center=(hx, -0.35, 11.13), rot=(-0.22, 0, 0), uv_scale=0.5))

    create_multi_surface_object(
        "floodlight_mast",
        [
            (bm_merge(pole_parts), mat_pole, True),
            (bm_merge(head_parts), mat_head, False),
            (bm_merge(lens_parts), mat_lens, False),
        ],
        split_angle=40.0,
    )
    _save_and_export("floodlight_mast", 2500)


# ---------------------------------------------------------------------------
# MAIN ENTRYPOINT
# ---------------------------------------------------------------------------

def main() -> None:
    os.makedirs(BLEND_DIR, exist_ok=True)
    os.makedirs(TEX_DIR, exist_ok=True)
    os.makedirs(OUT_DIR, exist_ok=True)

    T = ensure_building_textures()

    build_private_house("house_private_a", two_story=False, T=T)
    build_private_house("house_private_b", two_story=True, T=T)

    build_panel_block("panel_block_k5", 60.0, 15.0, 12.0, floors=5, bays_x=10, tex_key="panel_k5", T=T)
    build_panel_block("panel_block_k5s", 36.0, 15.0, 12.0, floors=5, bays_x=6, tex_key="panel_k5s", T=T)
    build_panel_block("panel_block_p9", 42.0, 27.0, 13.0, floors=9, bays_x=8, tex_key="panel_p9", T=T)
    build_panel_block("panel_block_t12", 18.0, 36.0, 18.0, floors=12, bays_x=4, tex_key="panel_t12", T=T)

    build_plant_assets(T)
    build_church(T)
    build_airfield_assets(T)
    print("[buildings] All building assets built and exported successfully.")


if __name__ == "__main__":
    main()
