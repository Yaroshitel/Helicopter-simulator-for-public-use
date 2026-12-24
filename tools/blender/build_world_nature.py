"""Blender 4.2 LTS builder for all nature assets & seamless terrain PBR textures (M4).

Outputs:
  - tools/blender/blend/world/*.blend (compressed, external relative textures)
  - tools/blender/textures/world/*.png
  - native/textures/world/*.png (strictly flat, <= 1024x1024)
  - native/models/world/*.glb (strictly flat)

Run:
  blender --background --python tools/blender/build_world_nature.py
"""

from __future__ import annotations
import math
import os
import shutil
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
    triangulate_all,
    save_blend,
    export_glb,
    fbm2d,
    height_to_normal,
)
from world_lib import (
    create_multi_surface_object,
    bm_box,
    bm_merge,
    add_tapered_trunk_bm,
    add_foliage_cards_bm,
    generate_bark_pbr,
    generate_ground_pbr,
)

BLEND_DIR = os.path.join(_THIS_DIR, "blend", "world")
TEX_DIR = os.path.join(_THIS_DIR, "textures", "world")
NAT_TEX_DIR = os.path.join(_REPO_ROOT, "native", "textures", "world")
OUT_DIR = os.path.join(_REPO_ROOT, "native", "models", "world")


def _check_tri_budget(label: str, limit: int) -> None:
    triangulate_all()
    total = 0
    for obj in bpy.data.objects:
        if obj.type == 'MESH':
            for p in obj.data.polygons:
                total += max(1, len(p.vertices) - 2)
    print(f"[nature] {label}: {total} tris (budget <= {limit})")
    if total > limit:
        raise RuntimeError(f"{label} exceeded triangle budget: {total} > {limit}")


def _save_and_export(name: str, tri_limit: int) -> None:
    _check_tri_budget(name, tri_limit)
    save_blend(os.path.join(BLEND_DIR, f"{name}.blend"))
    export_glb(os.path.join(OUT_DIR, f"{name}.glb"))


# ---------------------------------------------------------------------------
# HIGH-DETAIL BOTANICAL FOLIAGE, GRASS & TERRAIN PBR TEXTURES
# ---------------------------------------------------------------------------

def generate_botanical_foliage_textures() -> dict:
    os.makedirs(TEX_DIR, exist_ok=True)
    os.makedirs(NAT_TEX_DIR, exist_ok=True)
    T = {}

    # 1. Furrowed bark
    bark_alb, bark_nrm, bark_orm = generate_bark_pbr(NAT_TEX_DIR, "bark", base_rgb=(0.35, 0.27, 0.20), size=512, seed=51)
    T["bark"] = (bark_alb, bark_nrm, bark_orm)
    # Keep only flat PNGs in native/textures/world; remove _orm into tools/blender/textures/world
    bark_orm_blend = os.path.join(TEX_DIR, "bark_orm.png")
    shutil.move(bark_orm, bark_orm_blend)
    shutil.copy2(bark_alb, os.path.join(TEX_DIR, "bark_alb.png"))
    shutil.copy2(bark_nrm, os.path.join(TEX_DIR, "bark_nrm.png"))
    T["bark"] = (os.path.join(TEX_DIR, "bark_alb.png"), os.path.join(TEX_DIR, "bark_nrm.png"), bark_orm_blend)

    # 2. Broad-leaved oak/maple botanical leaf spray (512x512 RGBA + normal)
    h = w = 512
    rng = np.random.default_rng(601)
    rgba = np.zeros((h, w, 4), dtype=np.float32)
    hmap = np.full((h, w), 0.35, dtype=np.float32)
    yy, xx = np.mgrid[0:h, 0:w]
    u = xx / float(w)
    v = 1.0 - yy / float(h)  # v=0 at bottom of PNG, v=1 at top of PNG

    # Woody central twig + forks
    for x0, y0, x1, y1, rad in (
        (0.50, 0.04, 0.50, 0.65, 0.012),
        (0.50, 0.25, 0.24, 0.58, 0.008),
        (0.50, 0.35, 0.76, 0.68, 0.008),
        (0.50, 0.52, 0.34, 0.84, 0.006),
        (0.50, 0.56, 0.66, 0.86, 0.006),
    ):
        dx, dy = x1 - x0, y1 - y0
        L2 = dx * dx + dy * dy
        t = np.clip(((u - x0) * dx + (v - y0) * dy) / L2, 0.0, 1.0)
        dist = np.hypot(u - (x0 + t * dx), v - (y0 + t * dy))
        m = dist <= rad * (1.0 - 0.5 * t)
        rgba[m, :3] = (0.30, 0.22, 0.14)
        rgba[m, 3] = 1.0
        hmap[m] = 0.45

    # Individual pointed botanical leaves clustered along twigs
    for li in range(115):
        cx = rng.uniform(0.16, 0.84)
        cy = rng.uniform(0.14, 0.88)
        if ((cx - 0.5) / 0.40) ** 2 + ((cy - 0.52) / 0.42) ** 2 > 1.0:
            continue
        ang = rng.uniform(0.0, math.tau)
        rx = rng.uniform(0.060, 0.105)
        ry = rx * rng.uniform(0.46, 0.64)
        dx = u - cx
        dy = v - cy
        lx = dx * math.cos(ang) + dy * math.sin(ang)
        ly = -dx * math.sin(ang) + dy * math.cos(ang)
        # Tapered ovate leaf shape with slight serration
        t_x = np.clip((lx + rx) / (2.0 * rx), 0.0, 1.0)
        serr = 1.0 + 0.08 * np.sin(t_x * math.pi * 10.0)
        w_leaf = ry * np.sin(t_x * math.pi) ** 0.72 * serr
        mask = (np.abs(lx) <= rx) & (np.abs(ly) <= w_leaf)
        col = np.array([
            rng.uniform(0.24, 0.38),
            rng.uniform(0.44, 0.60),
            rng.uniform(0.15, 0.25),
        ], dtype=np.float32)
        vein = np.exp(-np.abs(ly) / max(ry * 0.08, 1e-4)) * 0.15
        edge_sh = 0.86 + 0.24 * (1.0 - np.clip(np.abs(ly) / np.maximum(w_leaf, 1e-4), 0.0, 1.0))
        leaf_col = np.clip(col[None, None, :] * (edge_sh[:, :, None] + vein[:, :, None]), 0.0, 1.0)
        rgba[mask, :3] = leaf_col[mask]
        rgba[mask, 3] = 1.0
        hmap[mask] = 0.55 + 0.30 * (1.0 - np.clip(np.abs(ly[mask]) / np.maximum(w_leaf[mask], 1e-4), 0.0, 1.0))

    leaf_nrm = height_to_normal(hmap, strength=2.8)
    save_png(os.path.join(NAT_TEX_DIR, "foliage_leaf_alb.png"), rgba, 'sRGB')
    save_png(os.path.join(NAT_TEX_DIR, "foliage_leaf_nrm.png"), leaf_nrm, 'Non-Color')
    T["leaf"] = (
        save_png(os.path.join(TEX_DIR, "foliage_leaf_alb.png"), rgba, 'sRGB'),
        save_png(os.path.join(TEX_DIR, "foliage_leaf_nrm.png"), leaf_nrm, 'Non-Color'),
    )

    # 3. Norway Spruce (Picea abies) bough card: woody stem from bottom-center (v=0) fanning outward to tip (v=1)
    rng = np.random.default_rng(602)
    n_rgba = np.zeros((h, w, 4), dtype=np.float32)
    n_hmap = np.full((h, w), 0.35, dtype=np.float32)
    # Central main bough stem + 4 pairs of lateral shoots
    shoots = [(0.50, 0.04, 0.50, 0.94, 0.011)]
    for k in range(5):
        sy = 0.14 + k * 0.15
        span = 0.42 * (1.0 - k * 0.13)
        for side in (-1.0, 1.0):
            shoots.append((0.50, sy, 0.50 + side * span, min(0.95, sy + 0.22), 0.007))
    for x0, y0, x1, y1, rad in shoots:
        dx, dy = x1 - x0, y1 - y0
        L2 = dx * dx + dy * dy
        t = np.clip(((u - x0) * dx + (v - y0) * dy) / L2, 0.0, 1.0)
        dist = np.hypot(u - (x0 + t * dx), v - (y0 + t * dy))
        m = dist <= rad * (1.0 - 0.5 * t)
        n_rgba[m, :3] = (0.30, 0.21, 0.14)
        n_rgba[m, 3] = 1.0
        n_hmap[m] = 0.45

        # Dense needles fanning along both sides of every shoot
        sh_ang = math.atan2(dy, dx)
        n_needles = 64
        for ni in range(n_needles):
            nt = (ni + rng.uniform(0.0, 0.8)) / float(n_needles)
            bx = x0 + dx * nt
            by = y0 + dy * nt
            for side in (-1.0, 1.0):
                n_ang = sh_ang + side * rng.uniform(0.45, 0.95)
                n_len = rng.uniform(0.055, 0.105) * (1.0 - 0.35 * nt)
                ux = u - bx
                vy = v - by
                along = ux * math.cos(n_ang) + vy * math.sin(n_ang)
                perp = -ux * math.sin(n_ang) + vy * math.cos(n_ang)
                nw = 0.0075 * (1.0 - np.clip(along / max(n_len, 1e-4), 0.0, 1.0) * 0.65)
                nm = (along >= 0.0) & (along <= n_len) & (np.abs(perp) <= nw)
                col = np.array([
                    rng.uniform(0.16, 0.26),
                    rng.uniform(0.32, 0.46),
                    rng.uniform(0.12, 0.20),
                ], dtype=np.float32)
                n_rgba[nm, :3] = col
                n_rgba[nm, 3] = 1.0
                n_hmap[nm] = 0.62 + 0.25 * (1.0 - np.abs(perp[nm]) / 0.009)
    # Small warm brown hanging spruce cones (visible in reference Picea_abies.jpg!)
    for cx, cy in ((0.36, 0.42), (0.64, 0.48), (0.43, 0.70), (0.57, 0.72)):
        cm = ((u - cx) / 0.016) ** 2 + ((v - cy) / 0.036) ** 2 <= 1.0
        n_rgba[cm, :3] = (0.48, 0.31, 0.16)
        n_rgba[cm, 3] = 1.0
        n_hmap[cm] = 0.85

    needle_nrm = height_to_normal(n_hmap, strength=2.8)
    save_png(os.path.join(NAT_TEX_DIR, "foliage_needle_alb.png"), n_rgba, 'sRGB')
    save_png(os.path.join(NAT_TEX_DIR, "foliage_needle_nrm.png"), needle_nrm, 'Non-Color')
    T["needle"] = (
        save_png(os.path.join(TEX_DIR, "foliage_needle_alb.png"), n_rgba, 'sRGB'),
        save_png(os.path.join(TEX_DIR, "foliage_needle_nrm.png"), needle_nrm, 'Non-Color'),
    )

    # 4. Grass tuft alpha cutout (512x512 RGBA, roots at bottom v=0, tips rising to v=1)
    rng = np.random.default_rng(603)
    g_rgba = np.zeros((h, w, 4), dtype=np.float32)
    for bi in range(28):
        bx = rng.uniform(0.14, 0.86)
        bh = rng.uniform(0.55, 0.96)
        lean = rng.uniform(-0.22, 0.22)
        bw = rng.uniform(0.016, 0.030)
        t = np.clip(v / bh, 0.0, 1.0)
        cx = bx + lean * (t * t)
        hw = bw * (1.0 - t * 0.92)
        gm = (v <= bh) & (np.abs(u - cx) <= hw)
        col = np.array([
            rng.uniform(0.32, 0.48),
            rng.uniform(0.46, 0.64),
            rng.uniform(0.18, 0.28),
        ], dtype=np.float32)
        tip_t = (0.65 + 0.55 * t)[:, :, None]
        g_rgba[gm, :3] = np.clip(col[None, None, :] * tip_t, 0.0, 1.0)[gm]
        g_rgba[gm, 3] = 1.0

    save_png(os.path.join(NAT_TEX_DIR, "grass_clump.png"), g_rgba, 'sRGB')
    T["grass"] = save_png(os.path.join(TEX_DIR, "grass_clump.png"), g_rgba, 'sRGB')

    # 5. Seamless 1024x1024 terrain & infrastructure PBR maps in native/textures/world/ with sharp micro-detail
    for prefix, kind, seed in (
        ("terrain_meadow", "meadow", 701),
        ("terrain_forest", "forest", 702),
        ("terrain_gravel", "gravel", 703),
        ("terrain_rock", "rock", 704),
        ("apron_concrete", "concrete", 705),
        ("asphalt", "asphalt", 706),
        ("ballast", "ballast", 707),
    ):
        generate_ground_pbr(NAT_TEX_DIR, prefix, kind=kind, size=1024, seed=seed)

    # Sharpen ground & rock maps with high-frequency micro-detail (grass blades, pebbles, rock cracks, asphalt aggregate)
    _sharpen_ground_maps()
    return T


def _sharpen_ground_maps() -> None:
    sz = 1024
    hf1 = fbm2d(sz, sz, base_freq=96, octaves=3, seed=771)
    hf2 = fbm2d(sz, sz, base_freq=220, octaves=2, seed=772)
    micro = 0.6 * hf1 + 0.4 * hf2
    specs = {
        "terrain_meadow": (0.24, 3.8, (0.35, 0.45, 0.22), (0.48, 0.46, 0.26)),
        "terrain_forest": (0.26, 4.0, (0.19, 0.21, 0.13), (0.28, 0.33, 0.16)),
        "terrain_gravel": (0.32, 4.5, (0.44, 0.41, 0.35), (0.30, 0.29, 0.27)),
        "terrain_rock": (0.34, 5.2, (0.32, 0.30, 0.27), (0.48, 0.45, 0.40)),
        "apron_concrete": (0.14, 3.2, None, None),
        "asphalt": (0.22, 3.8, None, None),
        "ballast": (0.30, 4.4, None, None),
    }
    n1 = fbm2d(sz, sz, base_freq=14, octaves=4, seed=773)
    yy, xx = np.mgrid[0:sz, 0:sz]
    for prefix, (amp, nstr, c_lo, c_hi) in specs.items():
        if c_lo is not None:
            img = np.ones((sz, sz, 4), dtype=np.float32)
            if prefix == "terrain_rock":
                strata = 0.5 + 0.5 * np.sin((yy / float(sz)) * math.pi * 22.0 + n1 * 5.0 + hf1 * 1.6)
                crack = np.clip(1.0 - np.abs(hf1 - 0.5) * 18.0, 0.0, 1.0)
                mix_t = np.clip(0.55 * strata + 0.45 * n1, 0.0, 1.0)
                hmap = 0.40 * strata + 0.30 * n1 + 0.30 * micro - 0.25 * crack
                for ch in range(3):
                    img[:, :, ch] = c_lo[ch] * (1.0 - mix_t) + c_hi[ch] * mix_t
                img[:, :, :3] *= (0.82 + 0.36 * micro[:, :, None]) * (1.0 - 0.32 * crack[:, :, None])
            elif prefix == "terrain_gravel":
                peb = np.sin(xx * 0.45 + hf1 * 6.0) * np.cos(yy * 0.45 + hf2 * 6.0) * 0.5 + 0.5
                hmap = 0.35 * n1 + 0.65 * (0.5 * peb + 0.5 * micro)
                mix_t = np.clip(0.5 * peb + 0.5 * n1, 0.0, 1.0)
                for ch in range(3):
                    img[:, :, ch] = c_lo[ch] * (1.0 - mix_t) + c_hi[ch] * mix_t
                img[:, :, :3] *= (0.84 + 0.32 * micro[:, :, None])
            else:
                mix_t = np.clip((n1 - 0.35) * 1.8, 0.0, 1.0)
                hmap = 0.45 * n1 + 0.55 * micro
                for ch in range(3):
                    img[:, :, ch] = c_lo[ch] * (1.0 - mix_t) + c_hi[ch] * mix_t
                img[:, :, :3] *= (1.0 - amp + 2.0 * amp * micro[:, :, None])
            save_png(os.path.join(NAT_TEX_DIR, f"{prefix}_alb.png"), np.clip(img, 0.0, 1.0), 'sRGB')
            save_png(os.path.join(NAT_TEX_DIR, f"{prefix}_nrm.png"), height_to_normal(hmap, strength=nstr), 'Non-Color')


# ---------------------------------------------------------------------------
# TREES, VINEYARDS & GRASS CLUMP
# ---------------------------------------------------------------------------

def build_deciduous(name: str, seed: int, T: dict) -> None:
    reset_scene()
    rng = np.random.default_rng(seed)
    mat_bark = make_pbr_mat(f"{name}_Bark", T["bark"][0], T["bark"][1], T["bark"][2], roughness_scale=1.0, metallic_scale=0.0)
    mat_leaf = make_pbr_mat(f"{name}_Leaf", T["leaf"][0], T["leaf"][1], cull_back=False, roughness_scale=0.82, metallic_scale=0.0, alpha_clip=True, alpha_threshold=0.42)

    # Tapered trunk + root flare + 5 forked primary limbs (total ~320 tris)
    trunk_pts = [(0.0, 0.0, 0.0), (0.04, 0.02, 1.4), (-0.03, 0.05, 3.0), (0.02, -0.02, 4.8)]
    wood = [add_tapered_trunk_bm(trunk_pts, 0.34, 0.14, segs=7)]
    limb_tips = []
    for i in range(5):
        a = i * math.tau / 5.0 + rng.uniform(-0.25, 0.25)
        z0 = 3.2 + i * 0.32
        r1 = rng.uniform(1.5, 2.2)
        z1 = rng.uniform(5.8, 7.4)
        p_mid = Vector((math.cos(a) * r1 * 0.52, math.sin(a) * r1 * 0.52, (z0 + z1) * 0.52))
        p_tip = Vector((math.cos(a) * r1, math.sin(a) * r1, z1))
        wood.append(add_tapered_trunk_bm([(0.0, 0.0, z0), p_mid, p_tip], 0.12, 0.045, segs=5))
        limb_tips.append(p_tip)

    # ~90 leaf cluster centers around limbs & upper crown -> 90 * 3 * 4 = 1,080 leaf tris (total <= 1,500 tris!)
    clusters = []
    for tip in limb_tips:
        for _ in range(12):
            off = Vector((rng.uniform(-1.3, 1.3), rng.uniform(-1.3, 1.3), rng.uniform(-0.9, 1.3)))
            clusters.append((tip + off, rng.uniform(1.5, 2.2), rng.uniform(1.4, 2.0)))
    for _ in range(28):
        a = rng.uniform(0.0, math.tau)
        rr = rng.uniform(0.0, 2.1)
        cz = rng.uniform(6.2, 8.6) - rr * 0.25
        clusters.append((Vector((math.cos(a) * rr, math.sin(a) * rr, cz)), rng.uniform(1.6, 2.3), rng.uniform(1.5, 2.1)))

    leaf_bm = add_foliage_cards_bm(clusters, cards_per_cluster=3, bend=0.22, seed=seed + 10)
    create_multi_surface_object(
        name,
        [
            (bm_merge(wood), mat_bark, True),
            (leaf_bm, mat_leaf, True),
        ],
        split_angle=45.0,
    )
    _save_and_export(name, 1800)


def build_deciduous_far(T: dict) -> None:
    reset_scene()
    mat_bark = make_pbr_mat("TreeDecFar_Bark", T["bark"][0], T["bark"][1], T["bark"][2], roughness_scale=1.0, metallic_scale=0.0)
    mat_leaf = make_pbr_mat("TreeDecFar_Leaf", T["leaf"][0], T["leaf"][1], cull_back=False, roughness_scale=0.85, metallic_scale=0.0, alpha_clip=True, alpha_threshold=0.42)

    trunk = add_tapered_trunk_bm([(0, 0, 0), (0, 0, 5.5)], 0.32, 0.15, segs=5)
    clusters = [
        (Vector((0.0, 0.0, 6.7)), 6.6, 5.4),
        (Vector((0.0, 0.0, 6.3)), 6.2, 5.2),
    ]
    leaf_bm = add_foliage_cards_bm(clusters, cards_per_cluster=4, bend=0.18, seed=801)
    create_multi_surface_object(
        "tree_deciduous_far",
        [
            (trunk, mat_bark, True),
            (leaf_bm, mat_leaf, True),
        ],
        split_angle=45.0,
    )
    _save_and_export("tree_deciduous_far", 250)


def _add_drooping_boughs_bm(
    tiers: list[tuple[float, float, int, float]],
    droop_deg: float = 24.0,
    seed: int = 901,
) -> bmesh.types.BMesh:
    """Builds radiating drooping spruce needle-bough cards with v=0 at trunk and v=1 at outer tip."""
    rng = np.random.default_rng(seed)
    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.new("UVMap")

    for z_tier, b_len, n_boughs, b_width in tiers:
        base_a = rng.uniform(0.0, math.tau)
        for bi in range(n_boughs):
            yaw = base_a + bi * (math.tau / n_boughs) + rng.uniform(-0.14, 0.14)
            pitch = math.radians(droop_deg + rng.uniform(-5.0, 6.0))
            roll = rng.uniform(-0.28, 0.28)
            L = b_len * rng.uniform(0.88, 1.12)
            W = b_width * rng.uniform(0.90, 1.12)
            hw = W * 0.5
            # Bough runs from (0,0,0) outward along +X (with Z droop at mid & tip) then rotated by yaw
            dz_mid = -math.sin(pitch * 0.6) * L * 0.45 + 0.08
            dz_tip = -math.sin(pitch) * L
            x_mid = L * 0.52
            x_tip = L
            local_pts = [
                Vector((0.08, -hw * 0.65, 0.0)),
                Vector((0.08, hw * 0.65, 0.0)),
                Vector((x_mid, -hw, dz_mid)),
                Vector((x_mid, hw, dz_mid)),
                Vector((x_tip, -hw * 0.72, dz_tip)),
                Vector((x_tip, hw * 0.72, dz_tip)),
            ]
            rm = Euler((roll, 0.0, yaw), 'XYZ').to_matrix()
            origin = Vector((0.0, 0.0, z_tier + rng.uniform(-0.18, 0.18)))
            vs = [bm.verts.new(origin + rm @ p) for p in local_pts]
            uvs = [(0.15, 0.0), (0.85, 0.0), (0.0, 0.52), (1.0, 0.52), (0.1, 1.0), (0.9, 1.0)]
            for q in ((0, 2, 3, 1), (2, 4, 5, 3)):
                f = bm.faces.new([vs[i] for i in q])
                f.smooth = True
                for lp, idx in zip(f.loops, q):
                    lp[uv_l].uv = uvs[idx]

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def build_conifer(name: str, seed: int, T: dict) -> None:
    reset_scene()
    mat_bark = make_pbr_mat(f"{name}_Bark", T["bark"][0], T["bark"][1], T["bark"][2], roughness_scale=1.0, metallic_scale=0.0)
    mat_needle = make_pbr_mat(f"{name}_Needle", T["needle"][0], T["needle"][1], cull_back=False, roughness_scale=0.84, metallic_scale=0.0, alpha_clip=True, alpha_threshold=0.42)

    H = 12.4
    trunk = add_tapered_trunk_bm([(0, 0, 0), (0, 0, 4.5), (0, 0, 8.8), (0, 0, H - 0.3)], 0.28, 0.05, segs=6)
    # 14 conical tiers of drooping spruce boughs matching Picea_abies.jpg
    tiers = []
    for k in range(14):
        t = k / 13.0
        z = 1.1 + t * (H - 2.0)
        b_len = 3.2 * (1.0 - 0.82 * t) + 0.45
        n_b = max(6, int(round(13 - 6.5 * t)))
        b_w = 1.65 * (1.0 - 0.50 * t) + 0.48
        tiers.append((z, b_len, n_b, b_w))
    boughs = _add_drooping_boughs_bm(tiers, droop_deg=25.0, seed=seed)
    # Upright spire crown + inner volume foliage cards
    inner_clusters = [(Vector((0, 0, H - 0.55)), 1.0, 1.9)]
    for k in range(6):
        z_in = 2.2 + k * 1.4
        r_in = 1.8 * (1.0 - k / 6.5)
        inner_clusters.append((Vector((0, 0, z_in)), r_in * 1.5, 1.6))
    spire = add_foliage_cards_bm(inner_clusters, cards_per_cluster=3, bend=0.10, seed=seed + 5)

    create_multi_surface_object(
        name,
        [
            (trunk, mat_bark, True),
            (bm_merge([boughs, spire]), mat_needle, True),
        ],
        split_angle=45.0,
    )
    _save_and_export(name, 1800)


def build_conifer_far(T: dict) -> None:
    reset_scene()
    mat_bark = make_pbr_mat("TreeConFar_Bark", T["bark"][0], T["bark"][1], T["bark"][2], roughness_scale=1.0, metallic_scale=0.0)
    mat_needle = make_pbr_mat("TreeConFar_Needle", T["needle"][0], T["needle"][1], cull_back=False, roughness_scale=0.86, metallic_scale=0.0, alpha_clip=True, alpha_threshold=0.42)

    trunk = add_tapered_trunk_bm([(0, 0, 0), (0, 0, 10.5)], 0.26, 0.07, segs=5)
    tiers = [
        (2.2, 3.2, 6, 2.6),
        (5.2, 2.4, 6, 2.1),
        (8.4, 1.5, 5, 1.5),
    ]
    boughs = _add_drooping_boughs_bm(tiers, droop_deg=26.0, seed=910)
    spire = add_foliage_cards_bm([(Vector((0, 0, 10.4)), 1.6, 2.8)], cards_per_cluster=3, bend=0.06, seed=911)
    create_multi_surface_object(
        "tree_conifer_far",
        [
            (trunk, mat_bark, True),
            (bm_merge([boughs, spire]), mat_needle, True),
        ],
        split_angle=45.0,
    )
    _save_and_export("tree_conifer_far", 250)


def build_cypress(T: dict) -> None:
    reset_scene()
    mat_bark = make_pbr_mat("Cypress_Bark", T["bark"][0], T["bark"][1], T["bark"][2], roughness_scale=1.0, metallic_scale=0.0)
    mat_needle = make_pbr_mat("Cypress_Foliage", T["needle"][0], T["needle"][1], cull_back=False, roughness_scale=0.84, metallic_scale=0.0, alpha_clip=True, alpha_threshold=0.42)

    H = 9.6
    trunk = add_tapered_trunk_bm([(0, 0, 0), (0, 0, H - 0.6)], 0.18, 0.04, segs=6)
    tiers = []
    for k in range(11):
        t = k / 10.0
        z = 0.9 + t * (H - 1.6)
        r = 0.95 * math.sin(0.2 + t * 2.5) + 0.25
        tiers.append((z, r, 6, 0.95))
    # Upward-swept boughs (negative droop angle)
    boughs = _add_drooping_boughs_bm(tiers, droop_deg=-42.0, seed=920)
    spire = add_foliage_cards_bm([(Vector((0, 0, H - 0.3)), 0.7, 1.4)], cards_per_cluster=3, bend=0.05, seed=921)
    create_multi_surface_object(
        "tree_cypress",
        [
            (trunk, mat_bark, True),
            (bm_merge([boughs, spire]), mat_needle, True),
        ],
        split_angle=45.0,
    )
    _save_and_export("tree_cypress", 1800)


def build_vineyard_row(T: dict) -> None:
    reset_scene()
    mat_wood = make_pbr_mat("Vineyard_Wood", T["bark"][0], T["bark"][1], T["bark"][2], roughness_scale=1.0, metallic_scale=0.0)
    mat_leaf = make_pbr_mat("Vineyard_Leaf", T["leaf"][0], T["leaf"][1], cull_back=False, roughness_scale=0.84, metallic_scale=0.0, alpha_clip=True, alpha_threshold=0.42)

    wood_parts = [
        bm_box(0.09, 0.09, 1.75, center=(-1.85, 0, 0.875), uv_scale=0.5),
        bm_box(0.09, 0.09, 1.75, center=(1.85, 0, 0.875), uv_scale=0.5),
        bm_box(5.0, 0.03, 0.03, center=(0, 0, 0.85), uv_scale=0.5),
        bm_box(5.0, 0.03, 0.03, center=(0, 0, 1.45), uv_scale=0.5),
    ]
    clusters = []
    for vx in (-1.65, 0.0, 1.65):
        wood_parts.append(add_tapered_trunk_bm([(vx, 0, 0), (vx + 0.04, 0.02, 0.9)], 0.07, 0.035, segs=5))
        for dx in (-0.55, 0.0, 0.55):
            for dz in (0.85, 1.25):
                clusters.append((Vector((vx + dx, 0.0, dz)), 1.05, 0.85))
    leaf_bm = add_foliage_cards_bm(clusters, cards_per_cluster=2, bend=0.14, seed=930)
    create_multi_surface_object(
        "vineyard_row",
        [
            (bm_merge(wood_parts), mat_wood, False),
            (leaf_bm, mat_leaf, True),
        ],
        split_angle=35.0,
    )
    _save_and_export("vineyard_row", 1800)


def build_grass_clump(T: dict) -> None:
    reset_scene()
    mat_grass = make_pbr_mat("GrassClump_Mat", T["grass"], cull_back=False, roughness_scale=0.84, metallic_scale=0.0, alpha_clip=True, alpha_threshold=0.35)

    # 3 intersecting gently arched quad cards (12 tris total)
    # v_blender = 0 at Z = 0 (roots -> bottom of grass_clump.png), v_blender = 1 at Z = 0.42 (tips -> top of PNG)
    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.new("UVMap")
    for k in range(3):
        yaw = k * math.pi / 3.0
        rm = Euler((0, 0, yaw), 'XYZ').to_matrix()
        hw, h_top = 0.32, 0.42
        pts = [
            Vector((-hw, 0.0, 0.0)),
            Vector((hw, 0.0, 0.0)),
            Vector((-hw * 1.08, 0.05, h_top * 0.5)),
            Vector((hw * 1.08, 0.05, h_top * 0.5)),
            Vector((-hw * 1.15, 0.10, h_top)),
            Vector((hw * 1.15, 0.10, h_top)),
        ]
        vs = [bm.verts.new(rm @ p) for p in pts]
        uvs = [(0.0, 0.0), (1.0, 0.0), (0.0, 0.5), (1.0, 0.5), (0.0, 1.0), (1.0, 1.0)]
        for q in ((0, 1, 3, 2), (2, 3, 5, 4)):
            f = bm.faces.new([vs[i] for i in q])
            f.smooth = True
            for lp, idx in zip(f.loops, q):
                lp[uv_l].uv = uvs[idx]
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    create_multi_surface_object("grass_clump", [(bm, mat_grass, True)], split_angle=0.0)
    _save_and_export("grass_clump", 250)


def main() -> None:
    os.makedirs(BLEND_DIR, exist_ok=True)
    os.makedirs(TEX_DIR, exist_ok=True)
    os.makedirs(NAT_TEX_DIR, exist_ok=True)
    os.makedirs(OUT_DIR, exist_ok=True)

    T = generate_botanical_foliage_textures()

    build_deciduous("tree_deciduous_a", seed=101, T=T)
    build_deciduous("tree_deciduous_b", seed=202, T=T)
    build_deciduous_far(T)
    build_conifer("tree_conifer_a", seed=301, T=T)
    build_conifer("tree_conifer_b", seed=402, T=T)
    build_conifer_far(T)
    build_cypress(T)
    build_vineyard_row(T)
    build_grass_clump(T)
    print("[nature] All nature models and terrain textures built and exported successfully.")


if __name__ == "__main__":
    main()
