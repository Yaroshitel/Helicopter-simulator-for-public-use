"""Shared Blender 4.2 LTS world, architecture, foliage & terrain PBR modeling toolkit.

Coordinate convention inside Blender:
  +X = east/right
  +Y = forward (north) --> exports to Godot -Z
  +Z = up              --> exports to Godot +Y
  Z = 0 = ground contact plane (all grounded structures/trees/props rest at Z = 0)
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
if _THIS_DIR not in sys.path:
    sys.path.insert(0, _THIS_DIR)

from heli_lib import (
    reset_scene,
    make_empty,
    save_png,
    load_image_external,
    make_pbr_mat,
    make_mat,
    ensure_box_uvs_bmesh,
    smart_uv_unwrap,
    triangulate_all,
    save_blend,
    export_glb,
    add_mesh_object,
    _apply_edge_split,
    fbm2d,
    height_to_normal,
    sample_reference_palette,
)


# ---------------------------------------------------------------------------
# VERTEX COLOR & MULTI-SURFACE MESH ASSEMBLY (FOR GODOT MULTIMESH ISOLATION)
# ---------------------------------------------------------------------------

def set_vertex_color(obj, rgba=(1.0, 1.0, 1.0, 1.0)) -> None:
    """Writes a uniform vertex color attribute so Godot MultiMesh surfaces can isolate tinting."""
    if obj is None or obj.type != 'MESH':
        return
    mesh = obj.data
    col_attr = mesh.color_attributes.get("Color")
    if col_attr is None:
        col_attr = mesh.color_attributes.new(name="Color", type='BYTE_COLOR', domain='CORNER')
    c = (float(rgba[0]), float(rgba[1]), float(rgba[2]), float(rgba[3]))
    for item in col_attr.data:
        item.color = c


def create_multi_surface_object(
    name: str,
    parts: list[tuple[bmesh.types.BMesh, bpy.types.Material, bool]],
    split_angle: float = 36.0,
    loc=(0, 0, 0),
    rot=(0, 0, 0),
    parent=None,
    uv_scale: float = 0.25,
):
    """Combines multiple (bmesh, material, smooth) parts into a single multi-material Mesh object.

    Preserves distinct material slots (surface 0, surface 1, ...) so Godot's ArrayMesh
    extractor can enable vertex_color_use_as_albedo ONLY on surface 0 (e.g. house walls or
    tree leaves) while keeping roofs, windows, and bark untinted.
    """
    master = bmesh.new()
    uv_layer = master.loops.layers.uv.new("UVMap")
    mats = []
    face_smooth_flags = []

    for mat_idx, (bm_part, mat, is_smooth) in enumerate(parts):
        mats.append(mat)
        bmesh.ops.recalc_face_normals(bm_part, faces=bm_part.faces)
        ensure_box_uvs_bmesh(bm_part, scale=uv_scale)
        if is_smooth and split_angle > 0.0:
            _apply_edge_split(bm_part, split_angle)

        part_uv = bm_part.loops.layers.uv.get("UVMap")
        vert_map = {}
        for v in bm_part.verts:
            vert_map[v] = master.verts.new(v.co)
        for f in bm_part.faces:
            try:
                nf = master.faces.new([vert_map[v] for v in f.verts])
                nf.material_index = mat_idx
                nf.smooth = bool(is_smooth)
                if part_uv is not None:
                    for lp_src, lp_dst in zip(f.loops, nf.loops):
                        lp_dst[uv_layer].uv = lp_src[part_uv].uv
                face_smooth_flags.append(bool(is_smooth))
            except ValueError:
                pass
        bm_part.free()

    mesh = bpy.data.meshes.new(name)
    master.to_mesh(mesh)
    master.free()
    if len(mesh.polygons) > 0 and len(face_smooth_flags) == len(mesh.polygons):
        mesh.polygons.foreach_set("use_smooth", face_smooth_flags)
    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(loc)
    obj.rotation_euler = Euler(rot, 'XYZ')
    bpy.context.collection.objects.link(obj)
    for m in mats:
        obj.data.materials.append(m)
    if parent is not None:
        obj.parent = parent
    return obj


# ---------------------------------------------------------------------------
# ARCHITECTURAL & STRUCTURAL BMESH BUILDERS
# ---------------------------------------------------------------------------

def bm_box(sx: float, sy: float, sz: float, center=(0, 0, 0), rot=(0, 0, 0), uv_scale: float = 0.25) -> bmesh.types.BMesh:
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    if rot != (0, 0, 0):
        bmesh.ops.rotate(bm, verts=bm.verts, matrix=Euler(rot, 'XYZ').to_matrix())
    if center != (0, 0, 0):
        bmesh.ops.translate(bm, verts=bm.verts, vec=Vector(center))
    ensure_box_uvs_bmesh(bm, scale=uv_scale)
    return bm


def bm_cylinder(r_top: float, r_bot: float, height: float, segs: int = 16, center=(0, 0, 0), rot=(0, 0, 0), cap: bool = True, uv_scale: float = 0.25) -> bmesh.types.BMesh:
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=cap, cap_tris=False, segments=segs, radius1=r_bot, radius2=r_top, depth=height)
    if rot != (0, 0, 0):
        bmesh.ops.rotate(bm, verts=bm.verts, matrix=Euler(rot, 'XYZ').to_matrix())
    if center != (0, 0, 0):
        bmesh.ops.translate(bm, verts=bm.verts, vec=Vector(center))
    ensure_box_uvs_bmesh(bm, scale=uv_scale)
    return bm


def bm_merge(bms: list[bmesh.types.BMesh]) -> bmesh.types.BMesh:
    """Merges a list of BMesh objects into one BMesh, preserving UVMap."""
    out = bmesh.new()
    uv_out = out.loops.layers.uv.new("UVMap")
    for bm in bms:
        uv_src = bm.loops.layers.uv.get("UVMap")
        vmap = {v: out.verts.new(v.co) for v in bm.verts}
        for f in bm.faces:
            try:
                nf = out.faces.new([vmap[v] for v in f.verts])
                nf.smooth = f.smooth
                if uv_src is not None:
                    for ls, ld in zip(f.loops, nf.loops):
                        ld[uv_out].uv = ls[uv_src].uv
            except ValueError:
                pass
        bm.free()
    bmesh.ops.recalc_face_normals(out, faces=out.faces)
    return out


def add_pitched_roof_bm(
    width_x: float,
    depth_y: float,
    z_eave: float,
    ridge_h: float,
    overhang: float = 0.45,
    thickness: float = 0.16,
    hip: bool = False,
    uv_scale: float = 0.35,
) -> bmesh.types.BMesh:
    """Builds a pitched gable or hipped roof with overhanging eaves, fascia edge, and clean slope UVs."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    hx = width_x * 0.5 + overhang
    hy = depth_y * 0.5 + overhang
    rx = max(0.0, hx - hy * 0.7) if hip else hx

    # Outer & underside roof planes
    for dz, flip in ((thickness, False), (0.0, True)):
        p_fl = bm.verts.new(Vector((-hx, -hy, z_eave + dz)))
        p_fr = bm.verts.new(Vector((hx, -hy, z_eave + dz)))
        p_br = bm.verts.new(Vector((hx, hy, z_eave + dz)))
        p_bl = bm.verts.new(Vector((-hx, hy, z_eave + dz)))
        r_l = bm.verts.new(Vector((-rx, 0.0, z_eave + ridge_h + dz)))
        r_r = bm.verts.new(Vector((rx, 0.0, z_eave + ridge_h + dz)))

        if rx > 1e-4:
            faces_spec = [
                (p_fl, p_fr, r_r, r_l),
                (p_br, p_bl, r_l, r_r),
                (p_bl, p_fl, r_l),
                (p_fr, p_br, r_r),
            ]
        else:
            faces_spec = [
                (p_fl, p_fr, r_l),
                (p_fr, p_br, r_l),
                (p_br, p_bl, r_l),
                (p_bl, p_fl, r_l),
            ]
        for verts in faces_spec:
            vlist = list(reversed(verts)) if flip else list(verts)
            try:
                f = bm.faces.new(vlist)
                for lp in f.loops:
                    co = lp.vert.co
                    lp[uv_layer].uv = (co.x * uv_scale, (co.y + co.z) * uv_scale)
            except ValueError:
                pass

    # Fascia perimeter walls between top & bottom edges
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.001)
    # Add eave fascia box trim around base for crisp solid edge
    fascia_f = bm_box(hx * 2.0, 0.08, thickness, center=(0, -hy + 0.04, z_eave + thickness * 0.5), uv_scale=uv_scale)
    fascia_b = bm_box(hx * 2.0, 0.08, thickness, center=(0, hy - 0.04, z_eave + thickness * 0.5), uv_scale=uv_scale)
    fascia_l = bm_box(0.08, hy * 2.0, thickness, center=(-hx + 0.04, 0, z_eave + thickness * 0.5), uv_scale=uv_scale)
    fascia_r = bm_box(0.08, hy * 2.0, thickness, center=(hx - 0.04, 0, z_eave + thickness * 0.5), uv_scale=uv_scale)
    return bm_merge([bm, fascia_f, fascia_b, fascia_l, fascia_r])


def add_recessed_window_bm(
    width: float,
    height: float,
    center,
    yaw: float = 0.0,
    frame_w: float = 0.07,
    depth: float = 0.14,
    mullions: bool = True,
) -> tuple[bmesh.types.BMesh, bmesh.types.BMesh]:
    """Creates 3D window casing (sill, jambs, lintel, mullions) + recessed glazing pane facing -Y (rotated by yaw)."""
    rot = (0.0, 0.0, yaw)
    rm = Euler(rot, 'XYZ').to_matrix()
    c = Vector(center)

    def place(bm_p, local_off):
        bmesh.ops.rotate(bm_p, verts=bm_p.verts, matrix=rm)
        bmesh.ops.translate(bm_p, verts=bm_p.verts, vec=c + rm @ Vector(local_off))
        return bm_p

    frame_parts = [
        place(bm_box(width + frame_w * 2.4, depth * 1.4, frame_w * 0.9), (0, -depth * 0.25, -height * 0.5 - frame_w * 0.45)),  # sill
        place(bm_box(width + frame_w * 2.0, depth * 1.1, frame_w), (0, -depth * 0.1, height * 0.5 + frame_w * 0.5)),          # lintel
        place(bm_box(frame_w, depth, height), (-width * 0.5 - frame_w * 0.5, -depth * 0.05, 0)),                                # left jamb
        place(bm_box(frame_w, depth, height), (width * 0.5 + frame_w * 0.5, -depth * 0.05, 0)),                                 # right jamb
    ]
    if mullions:
        frame_parts.append(place(bm_box(frame_w * 0.6, depth * 0.5, height), (0, 0, 0)))
        frame_parts.append(place(bm_box(width, depth * 0.5, frame_w * 0.6), (0, 0, height * 0.16)))

    glass_bm = place(bm_box(width, 0.02, height), (0, 0.02, 0))
    return bm_merge(frame_parts), glass_bm


def add_truss_beam_bm(p0, p1, thickness: float = 0.08, uv_scale: float = 0.5) -> bmesh.types.BMesh:
    """Creates a structural steel strut/beam between 3D points p0 and p1."""
    a = Vector(p0)
    b = Vector(p1)
    d = b - a
    L = d.length
    if L < 1e-4:
        return bmesh.new()
    mid = (a + b) * 0.5
    z_ax = d / L
    up = Vector((0, 0, 1)) if abs(z_ax.z) < 0.92 else Vector((1, 0, 0))
    x_ax = up.cross(z_ax).normalized()
    y_ax = z_ax.cross(x_ax).normalized()
    rot_m = Matrix((x_ax, y_ax, z_ax)).transposed()

    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(thickness, thickness, L), verts=bm.verts)
    bmesh.ops.rotate(bm, verts=bm.verts, matrix=rot_m)
    bmesh.ops.translate(bm, verts=bm.verts, vec=mid)
    ensure_box_uvs_bmesh(bm, scale=uv_scale)
    return bm


# ---------------------------------------------------------------------------
# NATURE: FOLIAGE CARDS & TAPERED BARK TRUNKS
# ---------------------------------------------------------------------------

def add_tapered_trunk_bm(points, r_start: float, r_end: float, segs: int = 7) -> bmesh.types.BMesh:
    """Builds a smoothly tapered tree trunk/limb along 3D points with continuous bark UVs."""
    pts = [Vector(p) for p in points]
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    if len(pts) < 2:
        return bm

    rings = []
    cum = [0.0]
    for i in range(1, len(pts)):
        cum.append(cum[-1] + (pts[i] - pts[i - 1]).length)
    tot = max(cum[-1], 1e-4)

    prev_n = Vector((1, 0, 0))
    for i, p in enumerate(pts):
        s = cum[i] / tot
        r = r_start + (r_end - r_start) * s
        tg = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        if tg.length < 1e-5:
            tg = Vector((0, 0, 1))
        nn = prev_n - tg * prev_n.dot(tg)
        if nn.length < 1e-3:
            alt = Vector((0, 1, 0)) if abs(tg.y) < 0.8 else Vector((1, 0, 0))
            nn = (alt - tg * alt.dot(tg)).normalized()
        else:
            nn.normalize()
        prev_n = nn
        bn = tg.cross(nn).normalized()
        ring = []
        for k in range(segs):
            a = k / float(segs) * 2.0 * math.pi
            d = nn * math.cos(a) + bn * math.sin(a)
            ring.append(bm.verts.new(p + d * r))
        rings.append((cum[i] * 0.4, ring))

    for i in range(len(rings) - 1):
        v0, r0 = rings[i]
        v1, r1 = rings[i + 1]
        for k in range(segs):
            kn = (k + 1) % segs
            u0 = k / float(segs)
            u1 = (k + 1) / float(segs)
            f = bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
            f.smooth = True
            for lp, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                lp[uv_layer].uv = uv
    bm.faces.new(list(reversed(rings[0][1])))
    bm.faces.new(rings[-1][1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def add_foliage_cards_bm(
    clusters: list[tuple[Vector, float, float]],
    cards_per_cluster: int = 3,
    bend: float = 0.18,
    seed: int = 10,
) -> bmesh.types.BMesh:
    """Places multi-angle slightly curved foliage cards at crown cluster centers (UV 0..1 per card).

    `clusters` is a list of `(center_vec, card_width, card_height)`.
    Stays very low-poly (2 tris per planar card or 4 tris per bent card) so near trees stay <= 1,800 tris!
    """
    rng = np.random.default_rng(seed)
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    for center, cw, ch in clusters:
        cen = Vector(center)
        hw = cw * 0.5
        hh = ch * 0.5
        base_yaw = rng.uniform(0.0, math.pi)
        for ci in range(cards_per_cluster):
            yaw = base_yaw + ci * (math.pi / max(1, cards_per_cluster)) + rng.uniform(-0.18, 0.18)
            pitch = rng.uniform(-0.45, 0.45)
            roll = rng.uniform(-0.25, 0.25)
            rm = Euler((pitch, roll, yaw), 'XYZ').to_matrix()

            # 2-segment slightly cambered quad (6 verts, 2 quads = 4 tris) so silhouette has 3D volume
            dz_mid = bend * min(cw, ch) * 0.5
            pts_local = [
                Vector((-hw, 0.0, -hh)),
                Vector((0.0, dz_mid, -hh)),
                Vector((hw, 0.0, -hh)),
                Vector((-hw, 0.0, hh)),
                Vector((0.0, dz_mid, hh)),
                Vector((hw, 0.0, hh)),
            ]
            vs = [bm.verts.new(cen + rm @ p) for p in pts_local]
            uvs = [(0.0, 0.0), (0.5, 0.0), (1.0, 0.0), (0.0, 1.0), (0.5, 1.0), (1.0, 1.0)]
            for q_idx in ((0, 1, 4, 3), (1, 2, 5, 4)):
                f = bm.faces.new([vs[i] for i in q_idx])
                f.smooth = True
                for lp, idx in zip(f.loops, q_idx):
                    lp[uv_layer].uv = uvs[idx]

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


# ---------------------------------------------------------------------------
# WORLD PBR TEXTURE GENERATORS (BUILDINGS, NATURE, TERRAIN, INFRASTRUCTURE)
# ---------------------------------------------------------------------------

def generate_brick_stucco_pbr(
    out_dir: str,
    prefix: str,
    wall_rgb=(0.84, 0.80, 0.72),
    brick_mode: bool = False,
    size: int = 512,
    seed: int = 11,
):
    """Generates tileable brick or weathered stucco plaster Albedo + Normal + ORM maps."""
    os.makedirs(out_dir, exist_ok=True)
    h = w = size
    img = np.ones((h, w, 4), dtype=np.float32)
    hmap = np.full((h, w), 0.5, dtype=np.float32)
    orm = np.ones((h, w, 4), dtype=np.float32)

    n_coarse = fbm2d(h, w, base_freq=6, octaves=4, seed=seed)
    n_fine = fbm2d(h, w, base_freq=32, octaves=3, seed=seed + 7)

    if brick_mode:
        bw, bh = 32, 16
        rng = np.random.default_rng(seed)
        rows = h // bh
        cols = w // bw
        mortar_rgb = (0.68, 0.65, 0.60)
        for c in range(3):
            img[:, :, c] = mortar_rgb[c] + (n_fine - 0.5) * 0.08
        hmap[:, :] = 0.25
        for r in range(rows):
            off = (bw // 2) if (r % 2) else 0
            y0, y1 = r * bh + 2, (r + 1) * bh - 1
            for col in range(-1, cols + 1):
                x0 = (col * bw + off + 2)
                x1 = ((col + 1) * bw + off - 1)
                tone = rng.uniform(0.84, 1.14)
                for cx in range(max(0, x0), min(w, x1)):
                    for c in range(3):
                        img[y0:y1, cx, c] = np.clip(wall_rgb[c] * tone + (n_fine[y0:y1, cx] - 0.5) * 0.08, 0.0, 1.0)
                    hmap[y0:y1, cx] = 0.65 + (n_fine[y0:y1, cx] - 0.5) * 0.14
        orm[:, :, 0] = np.where(hmap < 0.4, 0.68, 0.96)
        orm[:, :, 1] = 0.88 + (n_fine - 0.5) * 0.08
        orm[:, :, 2] = 0.0
    else:
        for c in range(3):
            img[:, :, c] = np.clip(wall_rgb[c] + (n_coarse - 0.5) * 0.10 + (n_fine - 0.5) * 0.06, 0.0, 1.0)
        hmap = 0.45 + n_coarse * 0.12 + n_fine * 0.10
        # Subtle base plinth weathering along bottom edge
        yy = np.linspace(0.0, 1.0, h)[:, None]
        plinth = np.clip((yy - 0.85) / 0.15, 0.0, 1.0)
        img[:, :, :3] *= (1.0 - plinth[:, :, None] * 0.24)
        orm[:, :, 0] = np.clip(0.95 - plinth * 0.18, 0.0, 1.0)
        orm[:, :, 1] = np.clip(0.86 + (n_fine - 0.5) * 0.10, 0.1, 0.98)
        orm[:, :, 2] = 0.0

    nrm = height_to_normal(hmap, strength=2.6)
    alb_p = save_png(os.path.join(out_dir, f"{prefix}_alb.png"), img, 'sRGB')
    nrm_p = save_png(os.path.join(out_dir, f"{prefix}_nrm.png"), nrm, 'Non-Color')
    orm_p = save_png(os.path.join(out_dir, f"{prefix}_orm.png"), orm, 'Non-Color')
    return alb_p, nrm_p, orm_p


def generate_concrete_panel_pbr(
    out_dir: str,
    prefix: str,
    base_rgb=(0.74, 0.72, 0.68),
    floors: int = 5,
    bays: int = 8,
    lit_rate: float = 0.22,
    size_per_bay: int = 96,
    seed: int = 23,
):
    """Generates Soviet precast concrete apartment facade Albedo + Normal + ORM + Emission PNGs."""
    os.makedirs(out_dir, exist_ok=True)
    bw = fh = size_per_bay
    w = bays * bw
    h = floors * fh
    # Cap max dimension at 1024 per spec budget
    scale = min(1.0, 1024.0 / max(w, h))
    if scale < 1.0:
        bw = max(48, int(bw * scale))
        fh = max(48, int(fh * scale))
        w = bays * bw
        h = floors * fh

    rng = np.random.default_rng(seed)
    img = np.ones((h, w, 4), dtype=np.float32)
    hmap = np.full((h, w), 0.55, dtype=np.float32)
    orm = np.ones((h, w, 4), dtype=np.float32)
    em = np.zeros((h, w, 4), dtype=np.float32)
    em[:, :, 3] = 1.0

    grain = fbm2d(h, w, base_freq=18, octaves=4, seed=seed)
    for c in range(3):
        img[:, :, c] = np.clip(base_rgb[c] + (grain - 0.5) * 0.08, 0.0, 1.0)
    orm[:, :, 0] = 0.94
    orm[:, :, 1] = 0.88 + (grain - 0.5) * 0.08
    orm[:, :, 2] = 0.0

    lit_colors = [(0.92, 0.72, 0.42), (0.95, 0.80, 0.55), (0.85, 0.62, 0.35), (0.58, 0.68, 0.82)]
    curtain_colors = [(0.78, 0.74, 0.64), (0.64, 0.56, 0.48), (0.84, 0.82, 0.78), (0.48, 0.54, 0.60)]

    for f in range(floors):
        for b in range(bays):
            y0, y1 = f * fh, (f + 1) * fh
            x0, x1 = b * bw, (b + 1) * bw
            tone = rng.uniform(0.94, 1.06)
            if floors >= 4 and f == floors - 1:
                tone *= 0.82  # ground-floor plinth
            img[y0:y1, x0:x1, :3] *= tone

            # Panel mortar seams & floor drip ledge
            img[y0:y0 + 2, x0:x1, :3] *= 0.74
            img[y0:y1, x0:x0 + 2, :3] *= 0.76
            hmap[y0:y0 + 2, x0:x1] = 0.24
            hmap[y0:y1, x0:x0 + 2] = 0.24
            orm[y0:y0 + 2, x0:x1, 0] = 0.62
            orm[y0:y1, x0:x0 + 2, 0] = 0.62

            # Recessed framed multi-pane window
            wx0 = x0 + int(bw * 0.20)
            wx1 = x0 + int(bw * 0.80)
            wy0 = y0 + int(fh * 0.22)
            wy1 = y0 + int(fh * 0.74)
            # Shadow recess & sill
            img[wy0 - 3:wy1 + 3, wx0 - 3:wx1 + 3, :3] *= 0.68
            img[wy1 + 1:wy1 + 5, wx0 - 4:wx1 + 4, :3] = np.array(base_rgb) * 0.78
            hmap[wy0 - 3:wy1 + 3, wx0 - 3:wx1 + 3] = 0.30
            hmap[wy1 + 1:wy1 + 5, wx0 - 4:wx1 + 4] = 0.75
            # Window frame
            img[wy0 - 1:wy1 + 1, wx0 - 1:wx1 + 1, :3] = (0.78, 0.77, 0.73)
            # Glass interior gradient
            gh = max(1, wy1 - wy0)
            grad = np.linspace(0.11, 0.20, gh)[:, None]
            img[wy0:wy1, wx0:wx1, 0] = grad * 0.85
            img[wy0:wy1, wx0:wx1, 1] = grad * 1.02
            img[wy0:wy1, wx0:wx1, 2] = grad * 1.25
            hmap[wy0:wy1, wx0:wx1] = 0.14
            orm[wy0:wy1, wx0:wx1, 1] = 0.08  # glossy glass

            has_curtain = rng.random() < 0.44
            mid_x = (wx0 + wx1) // 2
            mid_y = wy0 + int(gh * 0.34)
            if has_curtain:
                cc = curtain_colors[int(rng.integers(0, len(curtain_colors)))]
                img[mid_y:wy1 - 1, wx0 + 1:mid_x - 1, :3] = cc
                orm[mid_y:wy1 - 1, wx0 + 1:mid_x - 1, 1] = 0.55

            # Mullions (preserved dark on night emission map!)
            img[wy0:wy1, mid_x - 1:mid_x + 1, :3] = (0.76, 0.75, 0.72)
            img[mid_y - 1:mid_y + 1, wx0:wx1, :3] = (0.76, 0.75, 0.72)

            if rng.random() < lit_rate:
                lc = np.array(lit_colors[int(rng.integers(0, len(lit_colors)))]) * rng.uniform(0.50, 0.95)
                vy = np.linspace(0.0, 1.0, gh)[:, None]
                lamp_grad = 0.55 + 0.45 * (1.0 - np.abs(vy - 0.35) * 1.4)
                em[wy0 + 1:wy1 - 1, wx0 + 1:wx1 - 1, :3] = lamp_grad[1:-1, :, None] * lc[None, None, :]
                if has_curtain:
                    em[mid_y:wy1 - 1, wx0 + 1:mid_x - 1, :3] *= 0.45
                # Keep mullions dark in emission
                em[wy0:wy1, mid_x - 1:mid_x + 1, :3] = 0.0
                em[mid_y - 1:mid_y + 1, wx0:wx1, :3] = 0.0

    # Vertical rain weathering streaks
    streak = fbm2d(h, w, base_freq=22, octaves=3, seed=seed + 55)
    img[:, :, :3] *= (0.94 + 0.08 * streak[:, :, None])
    img = np.clip(img, 0.0, 1.0)

    nrm = height_to_normal(hmap, strength=2.2)
    alb_p = save_png(os.path.join(out_dir, f"{prefix}_alb.png"), img, 'sRGB')
    nrm_p = save_png(os.path.join(out_dir, f"{prefix}_nrm.png"), nrm, 'Non-Color')
    orm_p = save_png(os.path.join(out_dir, f"{prefix}_orm.png"), orm, 'Non-Color')
    em_p = save_png(os.path.join(out_dir, f"{prefix}_em.png"), em, 'sRGB')
    return alb_p, nrm_p, orm_p, em_p


def generate_roof_tile_pbr(
    out_dir: str,
    prefix: str,
    tile_rgb=(0.56, 0.24, 0.16),
    standing_seam: bool = False,
    size: int = 512,
    seed: int = 31,
):
    """Generates overlapping roof tiles or standing-seam metal roofing PBR maps."""
    os.makedirs(out_dir, exist_ok=True)
    h = w = size
    img = np.ones((h, w, 4), dtype=np.float32)
    hmap = np.full((h, w), 0.5, dtype=np.float32)
    orm = np.ones((h, w, 4), dtype=np.float32)
    noise = fbm2d(h, w, base_freq=14, octaves=4, seed=seed)
    yy, xx = np.mgrid[0:h, 0:w]

    if standing_seam:
        rib = np.abs(np.sin((xx / float(w)) * math.pi * 16.0))
        rib_sharp = np.power(1.0 - rib, 10.0)
        for c in range(3):
            img[:, :, c] = tile_rgb[c] * (0.90 + 0.14 * noise) * (1.0 - 0.18 * rib_sharp)
        hmap = 0.40 + 0.45 * rib_sharp + (noise - 0.5) * 0.06
        orm[:, :, 0] = 0.96 - 0.20 * rib_sharp
        orm[:, :, 1] = 0.46 + (noise - 0.5) * 0.12
        orm[:, :, 2] = 0.72
    else:
        rows = 16
        cols = 16
        rh = h // rows
        cw = w // cols
        rng = np.random.default_rng(seed)
        row_t = (yy % rh) / float(rh)
        col_phase = (xx + ((yy // rh) % 2) * (cw // 2)) % cw
        tile_curve = np.sin((col_phase / float(cw)) * math.pi)
        for r in range(rows):
            for col in range(cols):
                y0, y1 = r * rh, (r + 1) * rh
                x0, x1 = col * cw, (col + 1) * cw
                t = rng.uniform(0.88, 1.12)
                img[y0:y1, x0:x1, :3] = np.array(tile_rgb) * t
        img[:, :, :3] *= (0.82 + 0.18 * row_t[:, :, None]) * (0.88 + 0.12 * tile_curve[:, :, None])
        img[yy % rh >= rh - 2, :3] *= 0.62
        hmap = 0.30 + 0.45 * row_t + 0.20 * tile_curve
        orm[:, :, 0] = 0.78 + 0.20 * row_t
        orm[:, :, 1] = 0.76 + (noise - 0.5) * 0.12
        orm[:, :, 2] = 0.0

    img = np.clip(img, 0.0, 1.0)
    nrm = height_to_normal(hmap, strength=3.0)
    alb_p = save_png(os.path.join(out_dir, f"{prefix}_alb.png"), img, 'sRGB')
    nrm_p = save_png(os.path.join(out_dir, f"{prefix}_nrm.png"), nrm, 'Non-Color')
    orm_p = save_png(os.path.join(out_dir, f"{prefix}_orm.png"), orm, 'Non-Color')
    return alb_p, nrm_p, orm_p


def generate_corrugated_steel_pbr(
    out_dir: str,
    prefix: str,
    base_rgb=(0.56, 0.58, 0.60),
    rust_amount: float = 0.30,
    size: int = 512,
    seed: int = 41,
):
    """Generates corrugated industrial steel cladding with weathered rust streaks."""
    os.makedirs(out_dir, exist_ok=True)
    h = w = size
    img = np.ones((h, w, 4), dtype=np.float32)
    orm = np.ones((h, w, 4), dtype=np.float32)
    yy, xx = np.mgrid[0:h, 0:w]
    wave = 0.5 + 0.5 * np.sin((xx / float(w)) * 2.0 * math.pi * 24.0)
    rust_n = fbm2d(h, w, base_freq=8, octaves=4, seed=seed)
    rust_mask = np.clip((rust_n - (1.0 - rust_amount)) * 3.2, 0.0, 1.0)
    rust_rgb = np.array([0.42, 0.20, 0.11], dtype=np.float32)

    for c in range(3):
        img[:, :, c] = base_rgb[c] * (0.88 + 0.18 * wave)
    img[:, :, :3] = img[:, :, :3] * (1.0 - rust_mask[:, :, None]) + rust_rgb[None, None, :] * rust_mask[:, :, None]
    hmap = 0.25 + 0.55 * wave + (rust_n - 0.5) * 0.08
    orm[:, :, 0] = 0.78 + 0.22 * wave
    orm[:, :, 1] = np.clip(0.42 + 0.45 * rust_mask, 0.1, 0.96)
    orm[:, :, 2] = np.clip(0.68 * (1.0 - rust_mask), 0.0, 1.0)

    nrm = height_to_normal(hmap, strength=3.4)
    alb_p = save_png(os.path.join(out_dir, f"{prefix}_alb.png"), np.clip(img, 0.0, 1.0), 'sRGB')
    nrm_p = save_png(os.path.join(out_dir, f"{prefix}_nrm.png"), nrm, 'Non-Color')
    orm_p = save_png(os.path.join(out_dir, f"{prefix}_orm.png"), orm, 'Non-Color')
    return alb_p, nrm_p, orm_p


def generate_bark_pbr(
    out_dir: str,
    prefix: str,
    base_rgb=(0.34, 0.26, 0.20),
    size: int = 512,
    seed: int = 51,
):
    """Generates vertically furrowed natural tree bark Albedo + Normal + ORM maps."""
    os.makedirs(out_dir, exist_ok=True)
    h = w = size
    # Elongated vertical bark ridges
    ridge = fbm2d(h // 2, w, base_freq=18, octaves=4, seed=seed)
    ridge = np.repeat(ridge, 2, axis=0)
    fine = fbm2d(h, w, base_freq=36, octaves=3, seed=seed + 9)
    furrow = np.clip(0.72 * ridge + 0.28 * fine, 0.0, 1.0)

    img = np.ones((h, w, 4), dtype=np.float32)
    for c in range(3):
        img[:, :, c] = np.clip(base_rgb[c] * (0.58 + 0.85 * furrow), 0.0, 1.0)
    orm = np.ones((h, w, 4), dtype=np.float32)
    orm[:, :, 0] = 0.55 + 0.45 * furrow
    orm[:, :, 1] = 0.92
    orm[:, :, 2] = 0.0

    nrm = height_to_normal(furrow, strength=4.2)
    alb_p = save_png(os.path.join(out_dir, f"{prefix}_alb.png"), img, 'sRGB')
    nrm_p = save_png(os.path.join(out_dir, f"{prefix}_nrm.png"), nrm, 'Non-Color')
    orm_p = save_png(os.path.join(out_dir, f"{prefix}_orm.png"), orm, 'Non-Color')
    return alb_p, nrm_p, orm_p


def generate_foliage_card_pbr(
    out_dir: str,
    prefix: str,
    kind: str = "leaf",
    size: int = 512,
    seed: int = 61,
):
    """Generates crisp alpha-cutout RGBA + Normal textures for deciduous leaf sprays, spruce boughs, or grass tufts."""
    os.makedirs(out_dir, exist_ok=True)
    h = w = size
    rng = np.random.default_rng(seed)
    rgba = np.zeros((h, w, 4), dtype=np.float32)
    hmap = np.full((h, w), 0.4, dtype=np.float32)
    yy, xx = np.mgrid[0:h, 0:w]
    u = xx / float(w)
    v = yy / float(h)

    if kind == "grass":
        # 14 tapered arching grass blades rising from bottom v=0 to v=1 (note flipud on save)
        for bi in range(18):
            bx = rng.uniform(0.12, 0.88)
            bh = rng.uniform(0.58, 0.95)
            lean = rng.uniform(-0.18, 0.18)
            bw_base = rng.uniform(0.018, 0.032)
            t = np.clip(v / bh, 0.0, 1.0)
            cx = bx + lean * (t * t)
            half_w = bw_base * (1.0 - t * 0.92)
            mask = (v <= bh) & (np.abs(u - cx) <= half_w)
            g_col = np.array([
                rng.uniform(0.24, 0.36),
                rng.uniform(0.40, 0.56),
                rng.uniform(0.14, 0.22),
            ], dtype=np.float32)
            tip_tint = (0.72 + 0.48 * t)[:, :, None]
            rgba[mask, :3] = np.clip(g_col[None, None, :] * tip_tint, 0.0, 1.0)[mask]
            rgba[mask, 3] = 1.0
            hmap[mask] = 0.55 + 0.25 * t[mask]
    elif kind == "needle":
        # Central woody twig + feathery drooping spruce needle shoots
        twig = (np.abs(u - 0.5) < 0.018) & (v > 0.05) & (v < 0.94)
        rgba[twig, :3] = (0.30, 0.22, 0.14)
        rgba[twig, 3] = 1.0
        for si in range(95):
            side = -1.0 if (si % 2 == 0) else 1.0
            sy = rng.uniform(0.08, 0.92)
            sx = 0.5 + side * rng.uniform(0.01, 0.06)
            ang = side * rng.uniform(0.35, 1.15) - 0.35
            length = rng.uniform(0.16, 0.38) * (1.0 - 0.45 * sy)
            dx = u - sx
            dy = v - sy
            along = dx * math.cos(ang) + dy * math.sin(ang)
            perp = -dx * math.sin(ang) + dy * math.cos(ang)
            n_w = 0.012 * (1.0 - np.clip(along / max(length, 1e-4), 0.0, 1.0) * 0.7)
            mask = (along >= 0.0) & (along <= length) & (np.abs(perp) <= n_w)
            col = np.array([rng.uniform(0.14, 0.24), rng.uniform(0.28, 0.42), rng.uniform(0.11, 0.18)], dtype=np.float32)
            rgba[mask, :3] = col
            rgba[mask, 3] = 1.0
            hmap[mask] = 0.65 + 0.20 * (1.0 - np.abs(perp[mask]) / 0.015)
    else:
        # Broad-leaved botanical leaf cluster spray
        for li in range(68):
            cx = rng.uniform(0.18, 0.82)
            cy = rng.uniform(0.18, 0.82)
            if (cx - 0.5) ** 2 + (cy - 0.5) ** 2 > 0.16:
                continue
            ang = rng.uniform(0.0, 2.0 * math.pi)
            rx = rng.uniform(0.065, 0.115)
            ry = rx * rng.uniform(0.45, 0.68)
            dx = u - cx
            dy = v - cy
            lx = dx * math.cos(ang) + dy * math.sin(ang)
            ly = -dx * math.sin(ang) + dy * math.cos(ang)
            dist = (lx / rx) ** 2 + (ly / ry) ** 2
            mask = dist <= 1.0
            col = np.array([rng.uniform(0.22, 0.36), rng.uniform(0.42, 0.58), rng.uniform(0.14, 0.24)], dtype=np.float32)
            shade = 0.82 + 0.30 * (1.0 - np.clip(dist, 0.0, 1.0))
            rgba[mask, :3] = np.clip(col[None, None, :] * shade[:, :, None], 0.0, 1.0)[mask]
            rgba[mask, 3] = 1.0
            hmap[mask] = 0.55 + 0.30 * (1.0 - dist[mask])

    nrm = height_to_normal(hmap, strength=2.6)
    alb_p = save_png(os.path.join(out_dir, f"{prefix}_alb.png"), rgba, 'sRGB')
    nrm_p = save_png(os.path.join(out_dir, f"{prefix}_nrm.png"), nrm, 'Non-Color')
    return alb_p, nrm_p


def generate_ground_pbr(
    out_dir: str,
    prefix: str,
    kind: str = "meadow",
    size: int = 1024,
    seed: int = 71,
):
    """Generates seamless tileable 1024x1024 Albedo + Normal maps for terrain biomes & airfield/rail surfaces."""
    os.makedirs(out_dir, exist_ok=True)
    h = w = size
    img = np.ones((h, w, 4), dtype=np.float32)
    n1 = fbm2d(h, w, base_freq=10, octaves=5, seed=seed)
    n2 = fbm2d(h, w, base_freq=36, octaves=3, seed=seed + 13)
    hmap = 0.6 * n1 + 0.4 * n2

    if kind == "meadow":
        base = np.array([0.34, 0.44, 0.22])
        dry = np.array([0.46, 0.44, 0.26])
        mix = np.clip((n1 - 0.35) * 1.8, 0.0, 1.0)
        img[:, :, :3] = base[None, None, :] * (1.0 - mix[:, :, None]) + dry[None, None, :] * mix[:, :, None]
        img[:, :, :3] *= (0.86 + 0.28 * n2[:, :, None])
    elif kind == "forest":
        base = np.array([0.20, 0.22, 0.14])
        moss = np.array([0.26, 0.32, 0.16])
        mix = np.clip((n1 - 0.40) * 2.0, 0.0, 1.0)
        img[:, :, :3] = base[None, None, :] * (1.0 - mix[:, :, None]) + moss[None, None, :] * mix[:, :, None]
        img[:, :, :3] *= (0.82 + 0.32 * n2[:, :, None])
    elif kind == "gravel":
        pebble = fbm2d(h, w, base_freq=64, octaves=3, seed=seed + 21)
        hmap = 0.4 * n1 + 0.6 * pebble
        v = 0.38 + 0.22 * pebble + (n1 - 0.5) * 0.12
        img[:, :, 0] = v * 1.04
        img[:, :, 1] = v * 0.99
        img[:, :, 2] = v * 0.92
    elif kind == "rock":
        yy, _ = np.mgrid[0:h, 0:w]
        strata = 0.5 + 0.5 * np.sin((yy / float(h)) * math.pi * 14.0 + n1 * 4.5)
        hmap = 0.45 * strata + 0.35 * n1 + 0.20 * n2
        v = 0.30 + 0.22 * strata + (n2 - 0.5) * 0.14
        img[:, :, 0] = v * 1.05
        img[:, :, 1] = v * 1.00
        img[:, :, 2] = v * 0.95
    elif kind == "concrete":
        rng = np.random.default_rng(seed)
        step = h // 8
        for sy in range(8):
            for sx in range(8):
                t = rng.uniform(0.88, 1.06)
                y0, y1 = sy * step, (sy + 1) * step
                x0, x1 = sx * step, (sx + 1) * step
                v = (0.58 + 0.14 * n1[y0:y1, x0:x1] + 0.08 * n2[y0:y1, x0:x1]) * t
                img[y0:y1, x0:x1, 0] = v
                img[y0:y1, x0:x1, 1] = v * 0.985
                img[y0:y1, x0:x1, 2] = v * 0.955
        for p in range(0, h, step):
            img[p:p + 3, :, :3] *= 0.65
            img[:, p:p + 3, :3] *= 0.65
            hmap[p:p + 3, :] = 0.22
            hmap[:, p:p + 3] = 0.22
    elif kind == "asphalt":
        agg = fbm2d(h, w, base_freq=72, octaves=3, seed=seed + 31)
        v = 0.18 + 0.10 * agg + (n1 - 0.5) * 0.06
        img[:, :, :3] = v[:, :, None]
        hmap = 0.35 + 0.35 * agg + 0.15 * n1
    elif kind == "ballast":
        stone = fbm2d(h, w, base_freq=64, octaves=3, seed=seed + 41)
        v = 0.32 + 0.20 * stone
        img[:, :, 0] = v * 1.05
        img[:, :, 1] = v * 0.98
        img[:, :, 2] = v * 0.90
        hmap = 0.35 + 0.50 * stone
        # Timber railway sleepers across ballast
        for y0 in range(12, h, h // 16):
            img[y0:y0 + (h // 32), int(w * 0.12):int(w * 0.88), :3] = (0.26, 0.20, 0.15)
            hmap[y0:y0 + (h // 32), int(w * 0.12):int(w * 0.88)] = 0.80

    img = np.clip(img, 0.0, 1.0)
    nrm = height_to_normal(hmap, strength=3.0)
    alb_p = save_png(os.path.join(out_dir, f"{prefix}_alb.png"), img, 'sRGB')
    nrm_p = save_png(os.path.join(out_dir, f"{prefix}_nrm.png"), nrm, 'Non-Color')
    return alb_p, nrm_p
