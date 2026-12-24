"""Blender 4.2 LTS builder for vehicles, freight train, modular bridge, power pylon & streetlight (M4).

Outputs:
  - tools/blender/blend/world/*.blend (compressed, external relative textures)
  - tools/blender/textures/world/*.png
  - native/models/world/*.glb (strictly flat)

Run:
  blender --background --python tools/blender/build_world_props.py
"""

from __future__ import annotations
import math
import os
import sys
import bpy
import bmesh
from mathutils import Vector, Euler
import numpy as np

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_REPO_ROOT = os.path.abspath(os.path.join(_THIS_DIR, "..", ".."))
if _THIS_DIR not in sys.path:
    sys.path.insert(0, _THIS_DIR)

from heli_lib import (
    reset_scene,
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
    add_truss_beam_bm,
    generate_brick_stucco_pbr,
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
    print(f"[props] {label}: {total} tris (budget <= {limit})")
    if total > limit:
        raise RuntimeError(f"{label} exceeded triangle budget: {total} > {limit}")


def _save_and_export(name: str, tri_limit: int) -> None:
    _check_tri_budget(name, tri_limit)
    save_blend(os.path.join(BLEND_DIR, f"{name}.blend"))
    export_glb(os.path.join(OUT_DIR, f"{name}.glb"))


# ---------------------------------------------------------------------------
# PBR TEXTURES FOR VEHICLES, ROLLING STOCK, BRIDGE & INFRASTRUCTURE
# ---------------------------------------------------------------------------

def ensure_prop_textures() -> dict:
    os.makedirs(TEX_DIR, exist_ok=True)
    T = {}

    # 1. Sedan body clearcoat paint PBR (white base for MultiMesh tinting + subtle door/panel seam AO)
    c_img = np.ones((512, 512, 4), dtype=np.float32)
    cn = fbm2d(512, 512, base_freq=18, octaves=3, seed=801)
    c_img[:, :, :3] = 0.94 + 0.04 * cn[:, :, None]
    ch = 0.50 + 0.06 * cn
    c_orm = np.ones((512, 512, 4), dtype=np.float32)
    c_orm[:, :, 0] = 0.96
    c_orm[:, :, 1] = 0.22 + 0.04 * cn
    c_orm[:, :, 2] = 0.34
    T["car_body"] = (
        save_png(os.path.join(TEX_DIR, "car_body_alb.png"), c_img, 'sRGB'),
        save_png(os.path.join(TEX_DIR, "car_body_nrm.png"), height_to_normal(ch, 1.2), 'Non-Color'),
        save_png(os.path.join(TEX_DIR, "car_body_orm.png"), c_orm, 'Non-Color'),
    )

    # Tire rubber + alloy rim
    t_img = np.ones((256, 256, 4), dtype=np.float32)
    tn = fbm2d(256, 256, base_freq=28, octaves=3, seed=802)
    t_img[:, :, :3] = (0.11 + 0.04 * tn)[:, :, None]
    t_orm = np.ones((256, 256, 4), dtype=np.float32)
    t_orm[:, :, 0] = 0.90
    t_orm[:, :, 1] = 0.84
    t_orm[:, :, 2] = 0.08
    T["car_trim"] = (
        save_png(os.path.join(TEX_DIR, "car_trim_alb.png"), t_img, 'sRGB'),
        save_png(os.path.join(TEX_DIR, "car_trim_nrm.png"), height_to_normal(0.5 + 0.25 * tn, 2.0), 'Non-Color'),
        save_png(os.path.join(TEX_DIR, "car_trim_orm.png"), t_orm, 'Non-Color'),
    )
    r_img = np.ones((256, 256, 4), dtype=np.float32)
    r_img[:, :, :3] = (0.76 + 0.08 * tn)[:, :, None]
    r_orm = np.ones((256, 256, 4), dtype=np.float32)
    r_orm[:, :, 0] = 0.95
    r_orm[:, :, 1] = 0.26
    r_orm[:, :, 2] = 0.88
    T["car_rim"] = (
        save_png(os.path.join(TEX_DIR, "car_rim_alb.png"), r_img, 'sRGB'),
        save_png(os.path.join(TEX_DIR, "car_rim_nrm.png"), height_to_normal(0.5 + 0.1 * tn, 1.5), 'Non-Color'),
        save_png(os.path.join(TEX_DIR, "car_rim_orm.png"), r_orm, 'Non-Color'),
    )

    # 2. 2TE10 Soviet Diesel Locomotive livery texture (dark green, orange nose stripes, yellow waist line, louvers)
    # Side / nose atlas (512x512): U=0..1 along length/width, V=0..1 bottom-to-top (flipped on save)
    loco_img = np.ones((512, 512, 4), dtype=np.float32)
    ln = fbm2d(512, 512, base_freq=16, octaves=4, seed=810)
    # Base 2TE10 forest green
    for c, v in enumerate((0.14, 0.40, 0.22)):
        loco_img[:, :, c] = np.clip(v * (0.90 + 0.20 * ln), 0.0, 1.0)
    lh = 0.50 + 0.15 * ln
    l_orm = np.ones((512, 512, 4), dtype=np.float32)
    l_orm[:, :, 0] = 0.92
    l_orm[:, :, 1] = 0.46 + 0.14 * ln
    l_orm[:, :, 2] = 0.35
    # Narrow lower dark skirt band (rows 472..512 -> bottom)
    loco_img[472:, :, :3] = (0.14, 0.15, 0.14)
    # Yellow horizontal waist stripe across whole flank
    loco_img[345:360, :, :3] = (0.90, 0.72, 0.16)
    # Bold orange nose warning stripes (left quarter U=0..160)
    loco_img[265:302, :160, :3] = (0.94, 0.38, 0.08)
    loco_img[332:370, :160, :3] = (0.94, 0.38, 0.08)
    # Engine-room louver grilles (U=190..465, rows 145..285)
    for gx in range(195, 460, 28):
        loco_img[150:275, gx:gx + 18, :3] *= 0.62
        lh[150:275, gx:gx + 18] = 0.25
        for ly in range(155, 270, 8):
            loco_img[ly:ly + 3, gx + 1:gx + 17, :3] *= 0.72
            lh[ly:ly + 3, gx + 1:gx + 17] = 0.65
    # Cab side windows (U=42..135, rows 115..205)
    loco_img[115:205, 42:135, :3] = (0.08, 0.11, 0.15)
    l_orm[115:205, 42:135, 1] = 0.06
    T["train_loco"] = (
        save_png(os.path.join(TEX_DIR, "train_loco_alb.png"), np.clip(loco_img, 0, 1), 'sRGB'),
        save_png(os.path.join(TEX_DIR, "train_loco_nrm.png"), height_to_normal(lh, 2.8), 'Non-Color'),
        save_png(os.path.join(TEX_DIR, "train_loco_orm.png"), l_orm, 'Non-Color'),
    )

    # Boxcar & tanker weathered steel (white-neutral base for MultiMesh tinting) + smooth dark steel for roof/bogies
    T["train_wagon"] = generate_corrugated_steel_pbr(TEX_DIR, "train_wagon", base_rgb=(0.82, 0.80, 0.78), rust_amount=0.14, size=512, seed=811)
    T["train_steel"] = generate_brick_stucco_pbr(TEX_DIR, "train_steel", wall_rgb=(0.20, 0.21, 0.22), brick_mode=False, size=512, seed=812)

    # Bridge concrete & steel guardrail & galvanized pylon steel
    T["bridge_concrete"] = generate_brick_stucco_pbr(TEX_DIR, "bridge_concrete", wall_rgb=(0.66, 0.65, 0.61), brick_mode=False, size=512, seed=820)
    T["bridge_asphalt"] = generate_brick_stucco_pbr(TEX_DIR, "bridge_asphalt", wall_rgb=(0.22, 0.22, 0.23), brick_mode=False, size=512, seed=821)
    T["galv_steel"] = generate_corrugated_steel_pbr(TEX_DIR, "galv_steel", base_rgb=(0.56, 0.59, 0.62), rust_amount=0.12, size=512, seed=830)
    return T


# ---------------------------------------------------------------------------
# 1. PASSENGER SEDAN (car_sedan.glb) — 6 named meshes matching Gfx.car_meshes()
# ---------------------------------------------------------------------------

def _loft_car_body(stations: list[tuple[float, list[tuple[float, float]]]], uv_scale: float = 0.45) -> bmesh.types.BMesh:
    """Lofts a symmetric, smoothly contoured 3D car body from (y, [(x, z), ...]) half-profile stations."""
    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.new("UVMap")
    rings = []
    for y, hprof in stations:
        # Mirror half-profile from bottom center -> outer flank -> roof center -> back down port side
        ring_pts = [Vector((x, y, z)) for (x, z) in hprof]
        for (x, z) in reversed(hprof[1:-1]):
            ring_pts.append(Vector((-x, y, z)))
        rings.append([bm.verts.new(p) for p in ring_pts])

    n_rad = len(rings[0])
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for j in range(n_rad):
            jn = (j + 1) % n_rad
            try:
                f = bm.faces.new((r0[j], r1[j], r1[jn], r0[jn]))
                f.smooth = True
                for lp in f.loops:
                    co = lp.vert.co
                    lp[uv_l].uv = (co.y * uv_scale, (co.x + co.z) * uv_scale)
            except ValueError:
                pass
    for idx in (0, len(rings) - 1):
        try:
            f = bm.faces.new(list(reversed(rings[idx])) if idx == 0 else list(rings[idx]))
            for lp in f.loops:
                co = lp.vert.co
                lp[uv_l].uv = (co.x * uv_scale, co.z * uv_scale)
        except ValueError:
            pass
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def build_car_sedan(T: dict) -> None:
    reset_scene()
    mat_body = make_pbr_mat("Car_Body", *T["car_body"], roughness_scale=1.0, metallic_scale=1.0, clearcoat=0.85, coat_rough=0.03)
    mat_glass = make_mat("Car_Glass", color=(0.03, 0.04, 0.06, 1.0), roughness=0.06, metallic=0.15, coat=0.9, coat_rough=0.02)
    mat_trim = make_pbr_mat("Car_Trim", *T["car_trim"], roughness_scale=1.0, metallic_scale=1.0)
    mat_rim = make_pbr_mat("Car_Rim", *T["car_rim"], roughness_scale=1.0, metallic_scale=1.0)
    mat_hl = make_mat("Car_Headlight", color=(0.94, 0.93, 0.86, 1.0), roughness=0.08, metallic=0.20, coat=0.8)
    mat_tl = make_mat("Car_Taillight", color=(0.66, 0.06, 0.06, 1.0), roughness=0.10, metallic=0.18, coat=0.8)

    # Sculpted 3-box Toyota Corolla sedan silhouette (front = -Y -> Godot +Z, Z=0 ground plane)
    # Each station has 6 half-profile points from bottom-center up the side to top-center:
    #   (0, z_bot), (x_sill, z_sill), (x_belt, z_belt), (x_shld, z_shld), (x_roof, z_roof), (0, z_top)
    body_stations = [
        (-2.26, [(0.0, 0.24), (0.62, 0.25), (0.78, 0.44), (0.74, 0.64), (0.58, 0.70), (0.0, 0.72)]),  # front bumper fascia
        (-2.06, [(0.0, 0.23), (0.80, 0.25), (0.88, 0.50), (0.85, 0.74), (0.70, 0.82), (0.0, 0.84)]),  # front nose / fender start
        (-1.68, [(0.0, 0.24), (0.83, 0.26), (0.91, 0.56), (0.89, 0.84), (0.76, 0.90), (0.0, 0.92)]),  # over front wheel arch
        (-1.02, [(0.0, 0.24), (0.83, 0.26), (0.90, 0.54), (0.88, 0.90), (0.74, 0.94), (0.0, 0.95)]),  # cowl / A-pillar base
        (-0.34, [(0.0, 0.24), (0.83, 0.26), (0.90, 0.56), (0.85, 0.96), (0.65, 1.35), (0.0, 1.38)]),  # roof front header (recessed under windshield)
        (0.28,  [(0.0, 0.24), (0.83, 0.26), (0.90, 0.56), (0.85, 0.98), (0.68, 1.41), (0.0, 1.44)]),  # roof crown
        (0.86,  [(0.0, 0.24), (0.83, 0.26), (0.90, 0.56), (0.85, 0.98), (0.64, 1.35), (0.0, 1.38)]),  # roof rear header (recessed under rear glass)
        (1.48,  [(0.0, 0.24), (0.83, 0.26), (0.90, 0.56), (0.88, 0.98), (0.72, 1.02), (0.0, 1.04)]),  # trunk deck base
        (1.98,  [(0.0, 0.26), (0.80, 0.28), (0.87, 0.56), (0.85, 0.92), (0.68, 0.98), (0.0, 1.00)]),  # rear quarter / trunk lip
        (2.22,  [(0.0, 0.28), (0.66, 0.30), (0.80, 0.52), (0.77, 0.84), (0.62, 0.90), (0.0, 0.92)]),  # rear bumper fascia
    ]
    body_bm = bm_merge([
        _loft_car_body(body_stations, uv_scale=0.45),
        # Painted roof cap & A/C-pillars framing the dark glossy greenhouse glass
        bm_box(1.36, 1.18, 0.05, center=(0, 0.26, 1.425), uv_scale=0.5),
        add_truss_beam_bm((-0.81, -0.96, 0.97), (-0.69, -0.34, 1.41), thickness=0.075),
        add_truss_beam_bm((0.81, -0.96, 0.97), (0.69, -0.34, 1.41), thickness=0.075),
        add_truss_beam_bm((-0.80, 1.44, 1.04), (-0.67, 0.84, 1.40), thickness=0.095),
        add_truss_beam_bm((0.80, 1.44, 1.04), (0.67, 0.84, 1.40), thickness=0.095),
        # Sculpted aerodynamic side mirrors
        bm_box(0.18, 0.14, 0.09, center=(-0.92, -0.58, 1.03), rot=(0, 0, -0.18), uv_scale=0.6),
        bm_box(0.18, 0.14, 0.09, center=(0.92, -0.58, 1.03), rot=(0, 0, 0.18), uv_scale=0.6),
    ])
    add_mesh_object("Body", body_bm, mat=mat_body, smooth=True, split_angle=42.0)

    # Dark glossy tinted greenhouse glazing (cleanly proud of recessed cabin shell across windshield, sides & rear!)
    glass_stations = [
        (-0.96, [(0.0, 0.98), (0.72, 0.98), (0.79, 0.98), (0.77, 0.99), (0.68, 1.00), (0.0, 1.01)]),
        (-0.34, [(0.0, 1.00), (0.85, 1.00), (0.87, 1.02), (0.80, 1.20), (0.69, 1.38), (0.0, 1.41)]),
        (0.28,  [(0.0, 1.00), (0.85, 1.00), (0.87, 1.02), (0.80, 1.21), (0.69, 1.39), (0.0, 1.42)]),
        (0.84,  [(0.0, 1.00), (0.85, 1.00), (0.87, 1.02), (0.79, 1.19), (0.68, 1.37), (0.0, 1.40)]),
        (1.42,  [(0.0, 1.04), (0.70, 1.04), (0.77, 1.05), (0.75, 1.06), (0.65, 1.07), (0.0, 1.08)]),
    ]
    glass_bm = _loft_car_body(glass_stations, uv_scale=0.5)
    add_mesh_object("Glass", glass_bm, mat=mat_glass, smooth=True, split_angle=40.0)

    # Trim: 4 rubber tires + integrated lower front grille + subtle lower lip + B-pillars
    trim_parts = [
        # Integrated front lower grille & splitter lip (flush with bumper)
        bm_box(1.08, 0.08, 0.18, center=(0, -2.24, 0.42), uv_scale=0.5),
        bm_box(0.84, 0.08, 0.11, center=(0, -2.23, 0.61), uv_scale=0.5),
        bm_box(1.42, 0.06, 0.10, center=(0, 2.21, 0.36), uv_scale=0.5),
        # Lower rocker sill trim between wheels
        bm_box(1.74, 2.02, 0.07, center=(0, 0.0, 0.24), uv_scale=0.5),
        # B-pillar gloss black divider strips
        bm_box(1.68, 0.08, 0.38, center=(0, 0.24, 1.18), uv_scale=0.5),
    ]
    for wy in (-1.38, 1.38):
        for wx in (-0.80, 0.80):
            trim_parts.append(bm_cylinder(0.32, 0.32, 0.22, segs=18, center=(wx, wy, 0.32), rot=(0, math.pi * 0.5, 0), uv_scale=0.5))
    add_mesh_object("Trim", bm_merge(trim_parts), mat=mat_trim, smooth=True, split_angle=40.0)

    # Multi-spoke alloy rims
    rim_parts = []
    for wy in (-1.38, 1.38):
        for wx in (-0.81, 0.81):
            rim_parts.append(bm_cylinder(0.20, 0.20, 0.23, segs=14, center=(wx, wy, 0.32), rot=(0, math.pi * 0.5, 0), uv_scale=0.6))
    add_mesh_object("Rim", bm_merge(rim_parts), mat=mat_rim, smooth=True, split_angle=40.0)

    # Flush wrap-around headlights (-Y front) & taillights (+Y rear), cleanly visible at fascia corners
    hl_bm = bm_merge([
        bm_box(0.36, 0.18, 0.10, center=(-0.60, -2.19, 0.67), rot=(0.10, 0, -0.34), uv_scale=0.6),
        bm_box(0.36, 0.18, 0.10, center=(0.60, -2.19, 0.67), rot=(0.10, 0, 0.34), uv_scale=0.6),
    ])
    add_mesh_object("Headlight", hl_bm, mat=mat_hl, smooth=True, split_angle=35.0)

    tl_bm = bm_merge([
        bm_box(0.38, 0.14, 0.11, center=(-0.62, 2.13, 0.81), rot=(0, 0, 0.26), uv_scale=0.6),
        bm_box(0.38, 0.14, 0.11, center=(0.62, 2.13, 0.81), rot=(0, 0, -0.26), uv_scale=0.6),
    ])
    add_mesh_object("Taillight", tl_bm, mat=mat_tl, smooth=True, split_angle=35.0)

    _save_and_export("car_sedan", 2500)


# ---------------------------------------------------------------------------
# 2. SOVIET FREIGHT TRAIN (train_loco, train_wagon, train_tanker)
# ---------------------------------------------------------------------------

def _add_bogie_bm(y_cen: float, axles: int = 2) -> bmesh.types.BMesh:
    parts = [bm_box(2.05, 1.4 * axles, 0.34, center=(0, y_cen, 0.52), uv_scale=0.4)]
    for ai in range(axles):
        ay = y_cen + (ai - (axles - 1) * 0.5) * 1.35
        parts.append(bm_cylinder(0.09, 0.09, 1.85, segs=8, center=(0, ay, 0.44), rot=(0, math.pi * 0.5, 0), uv_scale=0.5))
        for wx in (-0.76, 0.76):
            parts.append(bm_cylinder(0.44, 0.44, 0.14, segs=12, center=(wx, ay, 0.44), rot=(0, math.pi * 0.5, 0), uv_scale=0.5))
    return bm_merge(parts)


def build_train_assets(T: dict) -> None:
    # A. train_loco.glb (2TE10 Soviet green diesel locomotive, ~17.6m long, Z=0 rail head)
    reset_scene()
    mat_body = make_pbr_mat("Loco_Body", *T["train_loco"], roughness_scale=1.0, metallic_scale=1.0)
    mat_steel = make_pbr_mat("Loco_Steel", *T["train_steel"], roughness_scale=1.0, metallic_scale=1.0)
    mat_glass = make_mat("Loco_Glass", color=(0.10, 0.14, 0.18, 1.0), roughness=0.05, metallic=0.45)
    mat_plow = make_mat("Loco_Plow", color=(0.68, 0.16, 0.12, 1.0), roughness=0.55, metallic=0.25)

    # Closed manifold body mapped with 0..1 side/nose livery UVs (front nose at -Y)
    bm_body = bmesh.new()
    uv_l = bm_body.loops.layers.uv.new("UVMap")
    hw, hl, z0, z1 = 1.55, 8.8, 1.15, 3.88
    sides = [
        # Left/Right flanks (U: front=0 .. rear=1, V: bottom=0 .. top=1)
        (Vector((-hw, -hl, z0)), Vector((-hw, hl, z0)), Vector((-hw, hl, z1)), Vector((-hw, -hl, z1)), 0.0, 1.0),
        (Vector((hw, hl, z0)), Vector((hw, -hl, z0)), Vector((hw, -hl, z1)), Vector((hw, hl, z1)), 1.0, 0.0),
        # Front & Rear cab faces (map U=0..0.28 orange nose stripes!)
        (Vector((hw, -hl, z0)), Vector((-hw, -hl, z0)), Vector((-hw, -hl, z1)), Vector((hw, -hl, z1)), 0.0, 0.28),
        (Vector((-hw, hl, z0)), Vector((hw, hl, z0)), Vector((hw, hl, z1)), Vector((-hw, hl, z1)), 0.0, 0.28),
    ]
    for p0, p1, p2, p3, u0, u1 in sides:
        vs = [bm_body.verts.new(p) for p in (p0, p1, p2, p3)]
        f = bm_body.faces.new(vs)
        for lp, uv in zip(f.loops, ((u0, 0.0), (u1, 0.0), (u1, 1.0), (u0, 1.0))):
            lp[uv_l].uv = uv
    # Top & bottom caps so recalc_face_normals ALWAYS orients outward!
    for cap_pts in (
        (Vector((-hw, hl, z1)), Vector((-hw, -hl, z1)), Vector((hw, -hl, z1)), Vector((hw, hl, z1))),
        (Vector((-hw, -hl, z0)), Vector((-hw, hl, z0)), Vector((hw, hl, z0)), Vector((hw, -hl, z0))),
    ):
        fc = bm_body.faces.new([bm.verts.new(p) for p in cap_pts]) if False else bm_body.faces.new([bm_body.verts.new(p) for p in cap_pts])
        for lp in fc.loops:
            lp[uv_l].uv = (0.5, 0.9)
    bmesh.ops.remove_doubles(bm_body, verts=bm_body.verts, dist=0.001)
    bmesh.ops.recalc_face_normals(bm_body, faces=bm_body.faces)

    steel_parts = [
        # Low gently cambered 2TE10 roof (z = 3.88 .. 4.18) + radiator fan housings + compact exhaust stacks
        bm_box(3.04, 17.7, 0.16, center=(0, 0, 3.95), uv_scale=0.25),
        bm_box(2.38, 17.4, 0.14, center=(0, 0, 4.08), uv_scale=0.25),
        # Subtle beveled roof side eaves
        bm_box(0.46, 17.5, 0.12, center=(-1.30, 0, 4.02), rot=(0, -0.32, 0), uv_scale=0.25),
        bm_box(0.46, 17.5, 0.12, center=(1.30, 0, 4.02), rot=(0, 0.32, 0), uv_scale=0.25),
        # Low roof cooling fan grilles & twin diesel exhaust mufflers
        bm_box(1.85, 2.6, 0.14, center=(0, -1.6, 4.20), uv_scale=0.4),
        bm_box(1.85, 2.6, 0.14, center=(0, 3.8, 4.20), uv_scale=0.4),
        bm_cylinder(0.22, 0.25, 0.28, segs=10, center=(0, -5.2, 4.26), uv_scale=0.5),
        bm_cylinder(0.22, 0.25, 0.28, segs=10, center=(0, 1.2, 4.26), uv_scale=0.5),
        # Underframe chassis & central fuel/battery tank tucked between bogies
        bm_box(3.06, 17.8, 0.28, center=(0, 0, 1.04), uv_scale=0.3),
        bm_box(2.15, 5.8, 0.62, center=(0, 0, 0.60), uv_scale=0.4),
        _add_bogie_bm(-5.4, axles=3),
        _add_bogie_bm(5.4, axles=3),
    ]
    # Twin cab windshields & central headlight housing + cab side glazing
    glass_parts = [
        bm_box(1.05, 0.08, 0.78, center=(-0.65, -hl - 0.02, 3.16), uv_scale=0.5),
        bm_box(1.05, 0.08, 0.78, center=(0.65, -hl - 0.02, 3.16), uv_scale=0.5),
        bm_box(1.05, 0.08, 0.78, center=(-0.65, hl + 0.02, 3.16), uv_scale=0.5),
        bm_box(1.05, 0.08, 0.78, center=(0.65, hl + 0.02, 3.16), uv_scale=0.5),
        bm_cylinder(0.22, 0.22, 0.14, segs=10, center=(0, -hl - 0.04, 2.54), rot=(math.pi * 0.5, 0, 0), uv_scale=0.5),
    ]
    # Red buffer beams / snowplows
    plow_parts = [
        bm_box(2.96, 0.44, 0.42, center=(0, -hl - 0.18, 0.68), uv_scale=0.4),
        bm_box(2.96, 0.44, 0.42, center=(0, hl + 0.18, 0.68), uv_scale=0.4),
    ]
    create_multi_surface_object(
        "train_loco",
        [
            (bm_body, mat_body, False),
            (bm_merge(steel_parts), mat_steel, True),
            (bm_merge(glass_parts), mat_glass, False),
            (bm_merge(plow_parts), mat_plow, False),
        ],
        split_angle=35.0,
    )
    _save_and_export("train_loco", 12000)

    # B. train_wagon.glb (14.0m ribbed steel boxcar, surface 0 = tinted body, surface 1 = bogies/frame/roof)
    reset_scene()
    mat_wag = make_pbr_mat("Wagon_Body", *T["train_wagon"], roughness_scale=1.0, metallic_scale=1.0)
    mat_steel = make_pbr_mat("Wagon_Steel", *T["train_steel"], roughness_scale=1.0, metallic_scale=1.0)
    wag_body = bm_merge([
        bm_box(3.0, 14.0, 2.95, center=(0, 0, 2.48), uv_scale=0.22),
        # Sliding side cargo doors
        bm_box(3.12, 2.8, 2.65, center=(0, 0, 2.45), uv_scale=0.25),
    ])
    wag_under = bm_merge([
        bm_box(3.12, 14.2, 0.22, center=(0, 0, 4.02), uv_scale=0.25),
        bm_box(2.85, 14.2, 0.30, center=(0, 0, 0.90), uv_scale=0.35),
        _add_bogie_bm(-4.8, axles=2),
        _add_bogie_bm(4.8, axles=2),
    ])
    create_multi_surface_object(
        "train_wagon",
        [
            (wag_body, mat_wag, False),
            (wag_under, mat_steel, False),
        ],
        split_angle=35.0,
    )
    _save_and_export("train_wagon", 2500)

    # C. train_tanker.glb (13.6m cylindrical tank car, surface 0 = tinted tank, surface 1 = bogies/catwalk/dome)
    reset_scene()
    mat_wag = make_pbr_mat("Tanker_Body", *T["train_wagon"], roughness_scale=1.0, metallic_scale=1.0)
    mat_steel = make_pbr_mat("Tanker_Steel", *T["train_steel"], roughness_scale=1.0, metallic_scale=1.0)
    tank_bm = bmesh.new()
    bmesh.ops.create_uvsphere(tank_bm, u_segments=20, v_segments=12, radius=1.45)
    for v in tank_bm.verts:
        if v.co.y > 0.05:
            v.co.y = v.co.y * 0.65 + 5.6
        elif v.co.y < -0.05:
            v.co.y = v.co.y * 0.65 - 5.6
        v.co.z += 2.38
    ensure_box_uvs_bmesh(tank_bm, scale=0.18)

    tank_under = bm_merge([
        bm_box(2.75, 13.6, 0.28, center=(0, 0, 0.92), uv_scale=0.35),
        bm_box(1.1, 1.5, 0.35, center=(0, -3.6, 1.15), uv_scale=0.4),
        bm_box(1.1, 1.5, 0.35, center=(0, 3.6, 1.15), uv_scale=0.4),
        bm_cylinder(0.45, 0.45, 0.48, segs=12, center=(0, 0, 3.92), uv_scale=0.5),
        bm_box(0.85, 5.2, 0.08, center=(0, 0, 3.85), uv_scale=0.5),
        bm_box(0.08, 0.55, 2.8, center=(1.55, 0, 2.4), uv_scale=0.5),
        _add_bogie_bm(-4.6, axles=2),
        _add_bogie_bm(4.6, axles=2),
    ])
    create_multi_surface_object(
        "train_tanker",
        [
            (tank_bm, mat_wag, True),
            (tank_under, mat_steel, False),
        ],
        split_angle=42.0,
    )
    _save_and_export("train_tanker", 2500)


# ---------------------------------------------------------------------------
# 3. MODULAR RIVER BRIDGE (bridge_span, bridge_pier, bridge_abutment)
# ---------------------------------------------------------------------------

def build_bridge_assets(T: dict) -> None:
    # A. bridge_span.glb: 26.0m modular span along Y (-13..+13), road top Z=1.48, underside I-girders Z=0.25..1.25
    reset_scene()
    mat_conc = make_pbr_mat("Bridge_Concrete", *T["bridge_concrete"], roughness_scale=1.0, metallic_scale=0.0)
    mat_asph = make_pbr_mat("Bridge_Asphalt", *T["bridge_asphalt"], roughness_scale=1.0, metallic_scale=0.0)
    mat_rail = make_pbr_mat("Bridge_Guardrail", *T["galv_steel"], roughness_scale=1.0, metallic_scale=1.0)
    Ls = 26.0
    conc_parts = [
        # Main deck structural slab
        bm_box(12.2, Ls, 0.28, center=(0, 0, 1.32), uv_scale=0.22),
        # Raised pedestrian sidewalk edge curbs
        bm_box(1.1, Ls, 0.24, center=(-5.55, 0, 1.56), uv_scale=0.3),
        bm_box(1.1, Ls, 0.24, center=(5.55, 0, 1.56), uv_scale=0.3),
    ]
    # 5 longitudinal prestressed concrete I-girders underneath (matching River Calder Bridge reference!)
    for gx in (-4.6, -2.3, 0.0, 2.3, 4.6):
        conc_parts.append(bm_box(0.38, Ls, 0.88, center=(gx, 0, 0.74), uv_scale=0.25))
        conc_parts.append(bm_box(0.68, Ls, 0.18, center=(gx, 0, 0.26), uv_scale=0.25))
    # Cross diaphragm beams at ends & midpoint
    for gy in (-Ls * 0.48, 0.0, Ls * 0.48):
        conc_parts.append(bm_box(10.0, 0.35, 0.78, center=(0, gy, 0.72), uv_scale=0.3))

    asph_bm = bm_box(10.0, Ls, 0.06, center=(0, 0, 1.48), uv_scale=0.22)

    rail_parts = []
    for sx in (-1.0, 1.0):
        rx = sx * 5.85
        rail_parts.append(bm_box(0.10, Ls, 0.12, center=(rx, 0, 2.48), uv_scale=0.4))
        rail_parts.append(bm_box(0.08, Ls, 0.08, center=(rx, 0, 2.08), uv_scale=0.4))
        for pi in range(11):
            py = -Ls * 0.5 + (pi + 0.5) * (Ls / 11.0)
            rail_parts.append(bm_box(0.10, 0.10, 0.88, center=(rx, py, 2.08), uv_scale=0.5))

    create_multi_surface_object(
        "bridge_span",
        [
            (bm_merge(conc_parts), mat_conc, False),
            (asph_bm, mat_asph, False),
            (bm_merge(rail_parts), mat_rail, False),
        ],
        split_angle=0.0,
    )
    _save_and_export("bridge_span", 2500)

    # B. bridge_pier.glb: Concrete hammerhead cap beam (Z=-0.7..0.25), twin piers, river pile-cap footing (Z=-8.5..-5.0)
    reset_scene()
    mat_conc = make_pbr_mat("Bridge_Pier_Concrete", *T["bridge_concrete"], roughness_scale=1.0, metallic_scale=0.0)
    pier_parts = [
        # Hammerhead cap beam supporting the 5 girders at Z=0.25
        bm_box(10.8, 1.6, 0.95, center=(0, 0, -0.225), uv_scale=0.25),
        # Twin rectangular river columns
        bm_box(1.3, 1.3, 5.2, center=(-3.1, 0, -3.2), uv_scale=0.25),
        bm_box(1.3, 1.3, 5.2, center=(3.1, 0, -3.2), uv_scale=0.25),
        # Protective river footing plinth
        bm_box(9.4, 2.6, 3.6, center=(0, 0, -6.9), uv_scale=0.22),
    ]
    create_multi_surface_object("bridge_pier", [(bm_merge(pier_parts), mat_conc, False)], split_angle=0.0)
    _save_and_export("bridge_pier", 2500)

    # C. bridge_abutment.glb: Bridge seat + retaining backwall + flared wingwalls (facing +Y -> span side)
    reset_scene()
    mat_conc = make_pbr_mat("Bridge_Abutment_Concrete", *T["bridge_concrete"], roughness_scale=1.0, metallic_scale=0.0)
    ab_parts = [
        bm_box(12.6, 3.2, 5.0, center=(0, -1.6, -2.25), uv_scale=0.22),
        bm_box(12.6, 1.0, 1.3, center=(0, -2.7, 0.90), uv_scale=0.25),
        # Flared wingwalls
        bm_box(0.75, 4.4, 4.6, center=(-6.0, -3.8, -0.8), rot=(0, 0, -0.22), uv_scale=0.25),
        bm_box(0.75, 4.4, 4.6, center=(6.0, -3.8, -0.8), rot=(0, 0, 0.22), uv_scale=0.25),
    ]
    create_multi_surface_object("bridge_abutment", [(bm_merge(ab_parts), mat_conc, False)], split_angle=0.0)
    _save_and_export("bridge_abutment", 2500)


# ---------------------------------------------------------------------------
# 4. HIGH-VOLTAGE LATTICE PYLON & COBRA-HEAD STREETLIGHT
# ---------------------------------------------------------------------------

def build_pylon(T: dict) -> None:
    reset_scene()
    mat_steel = make_pbr_mat("Pylon_GalvSteel", *T["galv_steel"], roughness_scale=1.0, metallic_scale=1.0)
    mat_ins = make_mat("Pylon_Insulator", color=(0.24, 0.54, 0.50, 1.0), roughness=0.14, metallic=0.12)

    steel_parts = []
    # Tapered 4-leg tower bays up to waist Z=20m, then Y-flare to Z=26m, upper cross-arm at Z=31m, earth peaks Z=34.2m
    levels = [
        (0.0, 2.3, 2.3),
        (6.5, 1.8, 1.8),
        (13.5, 1.3, 1.3),
        (20.0, 0.95, 0.95),
        (26.0, 1.45, 0.85),
        (31.0, 0.95, 0.65),
    ]
    for li in range(len(levels) - 1):
        z0, x0, y0 = levels[li]
        z1, x1, y1 = levels[li + 1]
        c0 = [Vector((sx * x0, sy * y0, z0)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        c1 = [Vector((sx * x1, sy * y1, z1)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for k in range(4):
            kn = (k + 1) % 4
            # Corner leg
            steel_parts.append(add_truss_beam_bm(c0[k], c1[k], thickness=0.20 if li < 3 else 0.16))
            # Horizontal brace at top of bay
            steel_parts.append(add_truss_beam_bm(c1[k], c1[kn], thickness=0.11))
            # X-diagonal bracing on each face
            steel_parts.append(add_truss_beam_bm(c0[k], c1[kn], thickness=0.08))
            steel_parts.append(add_truss_beam_bm(c0[kn], c1[k], thickness=0.08))

    # Wide lower horizontal cross-arm at Z=26m (X: -6.8 .. +6.8, wire attach X=+/-6.6)
    for sx in (-1.0, 1.0):
        tip = Vector((sx * 6.8, 0.0, 26.0))
        steel_parts.append(add_truss_beam_bm((sx * 1.45, -0.85, 26.0), tip, thickness=0.14))
        steel_parts.append(add_truss_beam_bm((sx * 1.45, 0.85, 26.0), tip, thickness=0.14))
        steel_parts.append(add_truss_beam_bm((sx * 1.30, 0.0, 27.6), tip, thickness=0.11))
        # Twin lightning-arrester earth peaks
        peak = Vector((sx * 1.45, 0.0, 34.2))
        steel_parts.append(add_truss_beam_bm((sx * 0.95, -0.65, 31.0), peak, thickness=0.11))
        steel_parts.append(add_truss_beam_bm((sx * 0.95, 0.65, 31.0), peak, thickness=0.11))
    # Upper cross-arm at Z=31m
    steel_parts.append(add_truss_beam_bm((-4.2, 0.0, 31.0), (4.2, 0.0, 31.0), thickness=0.14))

    # Hanging glass/ceramic insulator strings at conductor attach points ((-6.6, 26), (6.6, 26), (0, 31))
    ins_parts = []
    for ix, iz in ((-6.6, 26.0), (6.6, 26.0), (0.0, 31.0)):
        for di in range(4):
            ins_parts.append(bm_cylinder(0.18, 0.21, 0.14, segs=8, center=(ix, 0.0, iz - 0.25 - di * 0.22), uv_scale=0.6))

    create_multi_surface_object(
        "pylon",
        [
            (bm_merge(steel_parts), mat_steel, False),
            (bm_merge(ins_parts), mat_ins, True),
        ],
        split_angle=35.0,
    )
    _save_and_export("pylon", 2500)


def build_streetlight(T: dict) -> None:
    reset_scene()
    mat_pole = make_pbr_mat("Streetlight_Pole", *T["galv_steel"], roughness_scale=0.7, metallic_scale=0.9)
    mat_lamp = make_mat("Streetlight_Diffuser", color=(0.94, 0.90, 0.78, 1.0), roughness=0.12, metallic=0.1, emission=(0.95, 0.78, 0.45), emission_strength=0.4)

    pole_parts = [
        bm_cylinder(0.22, 0.26, 0.30, segs=8, center=(0, 0, 0.15), uv_scale=0.5),
        bm_cylinder(0.08, 0.15, 8.6, segs=10, center=(0, 0, 4.3), uv_scale=0.4),
        # Curved swan-neck bracket arm extending along -X (matching lp in world_builder.gd!)
        add_truss_beam_bm((0.0, 0.0, 8.4), (-0.85, 0.0, 8.85), thickness=0.09),
        add_truss_beam_bm((-0.85, 0.0, 8.85), (-1.55, 0.0, 8.80), thickness=0.08),
        # Cobra-head die-cast aluminum housing
        bm_box(0.68, 0.32, 0.16, center=(-1.62, 0.0, 8.76), uv_scale=0.6),
    ]
    lamp_bm = bm_box(0.52, 0.24, 0.05, center=(-1.66, 0.0, 8.66), uv_scale=0.6)

    create_multi_surface_object(
        "streetlight",
        [
            (bm_merge(pole_parts), mat_pole, True),
            (lamp_bm, mat_lamp, False),
        ],
        split_angle=35.0,
    )
    _save_and_export("streetlight", 2500)


def main() -> None:
    os.makedirs(BLEND_DIR, exist_ok=True)
    os.makedirs(TEX_DIR, exist_ok=True)
    os.makedirs(OUT_DIR, exist_ok=True)

    T = ensure_prop_textures()

    build_car_sedan(T)
    build_train_assets(T)
    build_bridge_assets(T)
    build_pylon(T)
    build_streetlight(T)
    print("[props] All surrounding prop assets built and exported successfully.")


if __name__ == "__main__":
    main()
