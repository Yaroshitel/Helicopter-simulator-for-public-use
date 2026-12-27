"""Shared Blender 4.2 cockpit geometry builders and Godot->Blender coordinate transforms.

Used across Mi-35M and the reworked Western/Robinson/Attack helicopter cockpits
(R22, R44, R66, Bell 407, H135, AH-64D, AH-1W).
"""

from __future__ import annotations

import math
from typing import Callable

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector
from mathutils.geometry import delaunay_2d_cdt

import heli_lib as H


# ---------------------------------------------------------------------------
# GODOT (ck / model) <-> BLENDER COORDINATE CONVERSIONS
# ---------------------------------------------------------------------------
# Blender -> Godot (export_yup=True): (bx, by, bz) -> (bx, bz, -by)
_C_BL_TO_GD = Matrix(((1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, -1.0, 0.0)))
_C_GD_TO_BL = _C_BL_TO_GD.transposed()


def gd_vec_to_bl(v) -> Vector:
    return Vector((float(v[0]), -float(v[2]), float(v[1])))


def gd_yxz_to_bl_rot(rx: float, ry: float, rz: float) -> Euler:
    r_gd = Matrix.Rotation(ry, 3, 'Y') @ Matrix.Rotation(rx, 3, 'X') @ Matrix.Rotation(rz, 3, 'Z')
    return (_C_GD_TO_BL @ r_gd @ _C_BL_TO_GD).to_euler('XYZ')


def gd_yxz_to_bl_mat4(pos_gd, rot_gd=(0.0, 0.0, 0.0)) -> Matrix:
    r_gd = Matrix.Rotation(rot_gd[1], 3, 'Y') @ Matrix.Rotation(rot_gd[0], 3, 'X') @ Matrix.Rotation(rot_gd[2], 3, 'Z')
    m = (_C_GD_TO_BL @ r_gd @ _C_BL_TO_GD).to_4x4()
    m.translation = gd_vec_to_bl(pos_gd)
    return m


def get_panel_uv_rect_from_px(
    rects_px: dict[str, tuple[int, int, int, int]],
    atlas_w: int,
    atlas_h: int,
    name: str,
) -> tuple[float, float, float, float]:
    x0, y0, x1, y1 = rects_px[name]
    return (
        x0 / float(atlas_w),
        1.0 - (y1 / float(atlas_h)),
        x1 / float(atlas_w),
        1.0 - (y0 / float(atlas_h)),
    )


def _resolve_uv_rect(
    panel_rect_key: str | tuple[float, float, float, float],
    uv_rect_fn: Callable[[str], tuple[float, float, float, float]] | None = None,
) -> tuple[float, float, float, float]:
    if isinstance(panel_rect_key, (tuple, list)) and len(panel_rect_key) == 4:
        return (
            float(panel_rect_key[0]),
            float(panel_rect_key[1]),
            float(panel_rect_key[2]),
            float(panel_rect_key[3]),
        )
    if uv_rect_fn is not None:
        return uv_rect_fn(str(panel_rect_key))
    return (0.0, 0.0, 1.0, 1.0)


# ---------------------------------------------------------------------------
# BMESH PRIMITIVES & MERGE HELPERS
# ---------------------------------------------------------------------------

def _bm_merge(dst: bmesh.types.BMesh, src: bmesh.types.BMesh, mat_idx: int = 0, xf: Matrix | None = None) -> None:
    if xf is not None:
        bmesh.ops.transform(src, matrix=xf, verts=src.verts)
    src.normal_update()
    uv_src = src.loops.layers.uv.get("UVMap")
    uv_dst = dst.loops.layers.uv.get("UVMap") or dst.loops.layers.uv.new("UVMap")
    vmap = {v: dst.verts.new(v.co) for v in src.verts}
    for f in src.faces:
        try:
            nf = dst.faces.new([vmap[v] for v in f.verts])
            nf.material_index = mat_idx if f.material_index == 0 else f.material_index
            if uv_src is not None:
                for lp_d, lp_s in zip(nf.loops, f.loops):
                    lp_d[uv_dst].uv = lp_s[uv_src].uv
        except ValueError:
            pass
    src.free()


def _add_mesh_obj(
    name: str,
    bm: bmesh.types.BMesh,
    mat=None,
    parent=None,
    smooth: bool = True,
    split_angle: float = 34.0,
    loc=(0, 0, 0),
    rot=(0, 0, 0),
    uv_scale: float = 0.5,
) -> bpy.types.Object:
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    H.ensure_box_uvs_bmesh(bm, scale=uv_scale)
    if smooth and split_angle > 0.0:
        H._apply_edge_split(bm, split_angle)
    mesh = bpy.data.meshes.new(name)
    if mat is not None:
        if isinstance(mat, (list, tuple)):
            for m in mat:
                mesh.materials.append(m)
        else:
            mesh.materials.append(mat)
    bm.to_mesh(mesh)
    bm.free()
    if len(mesh.polygons) > 0:
        mesh.polygons.foreach_set("use_smooth", [bool(smooth)] * len(mesh.polygons))
    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(loc)
    obj.rotation_euler = Euler(rot, 'XYZ')
    bpy.context.collection.objects.link(obj)
    if parent is not None:
        obj.parent = parent
    return obj


def _add_rbox_gd(
    dst: bmesh.types.BMesh,
    w: float,
    h: float,
    d: float,
    bevel: float,
    pos_gd=(0, 0, 0),
    rot_gd=(0, 0, 0),
    mat_idx: int = 0,
    xf_parent: Matrix | None = None,
) -> None:
    tmp = bmesh.new()
    bmesh.ops.create_cube(tmp, size=1.0)
    bmesh.ops.scale(tmp, vec=(w, d, h), verts=tmp.verts)
    if bevel > 0.0:
        bmesh.ops.bevel(tmp, geom=tmp.edges[:], offset=min(bevel, min(w, h, d) * 0.35), segments=2, affect='EDGES', clamp_overlap=True)
    m = gd_yxz_to_bl_mat4(pos_gd, rot_gd)
    if xf_parent is not None:
        m = xf_parent @ m
    _bm_merge(dst, tmp, mat_idx=mat_idx, xf=m)


def _add_cyl_gd(
    dst: bmesh.types.BMesh,
    r1: float,
    r2: float,
    length: float,
    segs: int = 16,
    pos_gd=(0, 0, 0),
    rot_gd=(0, 0, 0),
    bevel: float = 0.0,
    mat_idx: int = 0,
    xf_parent: Matrix | None = None,
) -> None:
    tmp = bmesh.new()
    bmesh.ops.create_cone(tmp, cap_ends=True, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=length)
    if bevel > 0.0:
        tmp.edges.ensure_lookup_table()
        cap_e = [e for e in tmp.edges if len(e.link_faces) == 2 and any(abs(f.normal.z) > 0.8 for f in e.link_faces)]
        if cap_e:
            bmesh.ops.bevel(tmp, geom=cap_e, offset=bevel, segments=1, affect='EDGES', clamp_overlap=True)
    m = gd_yxz_to_bl_mat4(pos_gd, rot_gd)
    if xf_parent is not None:
        m = xf_parent @ m
    _bm_merge(dst, tmp, mat_idx=mat_idx, xf=m)


def _add_torus_gd(
    dst: bmesh.types.BMesh,
    major_r: float,
    minor_r: float,
    segs_maj: int = 24,
    segs_min: int = 6,
    pos_gd=(0, 0, 0),
    rot_gd=(0, 0, 0),
    mat_idx: int = 0,
    xf_parent: Matrix | None = None,
) -> None:
    tmp = bmesh.new()
    rings = []
    for i in range(segs_maj):
        th = i / segs_maj * math.tau
        ct, st = math.cos(th), math.sin(th)
        ring = []
        for j in range(segs_min):
            ph = j / segs_min * math.tau
            rr = major_r + minor_r * math.cos(ph)
            zz = minor_r * math.sin(ph)
            ring.append(tmp.verts.new(Vector((rr * ct, rr * st, zz))))
        rings.append(ring)
    for i in range(segs_maj):
        inext = (i + 1) % segs_maj
        for j in range(segs_min):
            jnext = (j + 1) % segs_min
            tmp.faces.new((rings[i][j], rings[inext][j], rings[inext][jnext], rings[i][jnext]))
    m = gd_yxz_to_bl_mat4(pos_gd, rot_gd)
    if xf_parent is not None:
        m = xf_parent @ m
    _bm_merge(dst, tmp, mat_idx=mat_idx, xf=m)


def _add_sphere_gd(
    dst: bmesh.types.BMesh,
    r: float,
    segs: int = 12,
    rings: int = 8,
    pos_gd=(0, 0, 0),
    rot_gd=(0, 0, 0),
    mat_idx: int = 0,
    xf_parent: Matrix | None = None,
) -> None:
    tmp = bmesh.new()
    bmesh.ops.create_uvsphere(tmp, u_segments=segs, v_segments=rings, radius=r)
    m = gd_yxz_to_bl_mat4(pos_gd, rot_gd)
    if xf_parent is not None:
        m = xf_parent @ m
    _bm_merge(dst, tmp, mat_idx=mat_idx, xf=m)


def _add_tube_gd(
    dst: bmesh.types.BMesh,
    pts_gd,
    radius: float,
    segs: int = 8,
    mat_idx: int = 0,
    xf_parent: Matrix | None = None,
) -> None:
    pts = [gd_vec_to_bl(p) for p in pts_gd]
    if len(pts) < 2:
        return
    tmp = bmesh.new()
    rings = []
    prev_n = Vector((0, 0, 1))
    for i, p in enumerate(pts):
        tg = (pts[1] - pts[0]).normalized() if i == 0 else ((pts[-1] - pts[-2]).normalized() if i == len(pts) - 1 else (pts[i + 1] - pts[i - 1]).normalized())
        if tg.length < 1e-6:
            tg = Vector((0, 1, 0))
        nn = prev_n - tg * prev_n.dot(tg)
        if nn.length < 1e-3:
            alt = Vector((1, 0, 0)) if abs(tg.x) < 0.8 else Vector((0, 1, 0))
            nn = (alt - tg * alt.dot(tg)).normalized()
        else:
            nn.normalize()
        prev_n = nn
        bn = tg.cross(nn).normalized()
        rings.append([tmp.verts.new(p + (nn * math.cos(k / segs * math.tau) + bn * math.sin(k / segs * math.tau)) * radius) for k in range(segs)])
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for k in range(segs):
            kn = (k + 1) % segs
            tmp.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
    tmp.faces.new(list(reversed(rings[0])))
    tmp.faces.new(rings[-1])
    _bm_merge(dst, tmp, mat_idx=mat_idx, xf=xf_parent)


# ---------------------------------------------------------------------------
# STEPPED CDT FACEPLATE & HARDWARE BUILDERS
# ---------------------------------------------------------------------------

def _add_faceplate_with_cutouts(
    dst: bmesh.types.BMesh,
    w: float,
    h: float,
    panel_rect_key: str | tuple[float, float, float, float],
    circles: list[tuple[float, float, float]] = (),
    rects: list[tuple[float, float, float, float]] = (),
    thickness: float = 0.003,
    mat_idx: int = 0,
    xf_parent: Matrix | None = None,
    base_z: float = 0.0004,
    uv_rect_fn: Callable[[str], tuple[float, float, float, float]] | None = None,
) -> None:
    pts2d = [
        Vector((-w * 0.5, -h * 0.5)),
        Vector((w * 0.5, -h * 0.5)),
        Vector((w * 0.5, h * 0.5)),
        Vector((-w * 0.5, h * 0.5)),
    ]
    edges = [(0, 1), (1, 2), (2, 3), (3, 0)]
    for (cx, cy, r) in circles:
        bi = len(pts2d)
        for k in range(24):
            a = k * math.tau / 24
            pts2d.append(Vector((cx + math.cos(a) * r, cy + math.sin(a) * r)))
        for k in range(24):
            edges.append((bi + k, bi + (k + 1) % 24))
    for (rx, ry, rw, rh) in rects:
        bi = len(pts2d)
        pts2d.extend([
            Vector((rx - rw * 0.5, ry - rh * 0.5)),
            Vector((rx + rw * 0.5, ry - rh * 0.5)),
            Vector((rx + rw * 0.5, ry + rh * 0.5)),
            Vector((rx - rw * 0.5, ry + rh * 0.5)),
        ])
        edges.extend([(bi, bi + 1), (bi + 1, bi + 2), (bi + 2, bi + 3), (bi + 3, bi)])

    res_verts, _, res_faces, _, _, _ = delaunay_2d_cdt(pts2d, edges, [], 0, 1e-6)

    def _in_hole(px: float, py: float) -> bool:
        for (cx, cy, r) in circles:
            if (px - cx) ** 2 + (py - cy) ** 2 < (r * 0.96) ** 2:
                return True
        for (rx, ry, rw, rh) in rects:
            if abs(px - rx) < rw * 0.48 and abs(py - ry) < rh * 0.48:
                return True
        return False

    tmp = bmesh.new()
    uv_layer = tmp.loops.layers.uv.new("UVMap")
    u0, v0, u1, v1 = _resolve_uv_rect(panel_rect_key, uv_rect_fn)
    v_front = [tmp.verts.new(gd_vec_to_bl((v.x, v.y, base_z))) for v in res_verts]
    v_back = [tmp.verts.new(gd_vec_to_bl((v.x, v.y, base_z - thickness))) for v in res_verts]

    kept_faces = []
    for f_idx in res_faces:
        if len(f_idx) < 3:
            continue
        c2 = sum((res_verts[i] for i in f_idx), Vector((0.0, 0.0))) / float(len(f_idx))
        if abs(c2.x) > w * 0.5 or abs(c2.y) > h * 0.5 or _in_hole(c2.x, c2.y):
            continue
        kept_faces.append(f_idx)
        try:
            ff = tmp.faces.new([v_front[i] for i in f_idx])
            for lp, vi in zip(ff.loops, f_idx):
                p2 = res_verts[vi]
                lp[uv_layer].uv = (u0 + ((p2.x + w * 0.5) / w) * (u1 - u0), v0 + ((p2.y + h * 0.5) / h) * (v1 - v0))
            fb = tmp.faces.new([v_back[i] for i in reversed(f_idx)])
            for lp in fb.loops:
                lp[uv_layer].uv = (u0 + 0.01 * (u1 - u0), v0 + 0.01 * (v1 - v0))
        except ValueError:
            pass

    edge_count = {}
    for f_idx in kept_faces:
        n = len(f_idx)
        for k in range(n):
            a, b = f_idx[k], f_idx[(k + 1) % n]
            edge_count.setdefault((min(a, b), max(a, b)), []).append((a, b))
    for dir_list in edge_count.values():
        if len(dir_list) == 1:
            a, b = dir_list[0]
            try:
                fw = tmp.faces.new((v_front[b], v_front[a], v_back[a], v_back[b]))
                for lp in fw.loops:
                    lp[uv_layer].uv = (u0 + 0.01 * (u1 - u0), v0 + 0.01 * (v1 - v0))
            except ValueError:
                pass

    bmesh.ops.remove_doubles(tmp, verts=tmp.verts, dist=1e-5)
    tmp.normal_update()
    _bm_merge(dst, tmp, mat_idx=mat_idx, xf=xf_parent)


def _add_stepped_faceplate_with_cutouts(
    dst: bmesh.types.BMesh,
    w: float,
    h: float,
    panel_rect_key: str | tuple[float, float, float, float],
    subplates: list[tuple[float, float, float, float, float]],
    circles: list[tuple[float, float, float]] = (),
    rects: list[tuple[float, float, float, float]] = (),
    thickness: float = 0.003,
    mat_panel: int = 0,
    mat_bevel: int = 2,
    mat_steel: int = 3,
    xf_parent: Matrix | None = None,
    add_fasteners: bool = True,
    uv_rect_fn: Callable[[str], tuple[float, float, float, float]] | None = None,
) -> None:
    base_z = 0.0004
    _add_faceplate_with_cutouts(
        dst, w, h, panel_rect_key, circles=circles, rects=rects,
        thickness=thickness, mat_idx=mat_panel, xf_parent=xf_parent, base_z=base_z,
        uv_rect_fn=uv_rect_fn,
    )
    u0, v0, u1, v1 = _resolve_uv_rect(panel_rect_key, uv_rect_fn)
    cham = 0.0015

    for (sx_l, sy_t, sw, sh, z_step) in subplates:
        sx0 = max(-w * 0.5 + 1e-4, sx_l)
        sx1 = min(w * 0.5 - 1e-4, sx_l + sw)
        sy1 = min(h * 0.5 - 1e-4, sy_t)
        sy0 = max(-h * 0.5 + 1e-4, sy_t - sh)
        if sx1 - sx0 < 0.008 or sy1 - sy0 < 0.008:
            continue

        sub_circles = [(cx, cy, r) for (cx, cy, r) in circles if (cx + r > sx0 - 0.001 and cx - r < sx1 + 0.001 and cy + r > sy0 - 0.001 and cy - r < sy1 + 0.001)]
        sub_rects = [(rx, ry, rw, rh) for (rx, ry, rw, rh) in rects if (rx + rw * 0.5 > sx0 - 0.001 and rx - rw * 0.5 < sx1 + 0.001 and ry + rh * 0.5 > sy0 - 0.001 and ry - rh * 0.5 < sy1 + 0.001)]

        pts2d = [Vector((sx0, sy0)), Vector((sx1, sy0)), Vector((sx1, sy1)), Vector((sx0, sy1))]
        edges = [(0, 1), (1, 2), (2, 3), (3, 0)]
        for (cx, cy, r) in sub_circles:
            bi = len(pts2d)
            for k in range(24):
                a = k * math.tau / 24
                pts2d.append(Vector((cx + math.cos(a) * r, cy + math.sin(a) * r)))
            for k in range(24):
                edges.append((bi + k, bi + (k + 1) % 24))
        for (rx, ry, rw, rh) in sub_rects:
            bi = len(pts2d)
            pts2d.extend([
                Vector((rx - rw * 0.5, ry - rh * 0.5)),
                Vector((rx + rw * 0.5, ry - rh * 0.5)),
                Vector((rx + rw * 0.5, ry + rh * 0.5)),
                Vector((rx - rw * 0.5, ry + rh * 0.5)),
            ])
            edges.extend([(bi, bi + 1), (bi + 1, bi + 2), (bi + 2, bi + 3), (bi + 3, bi)])

        res_verts, _, res_faces, _, _, _ = delaunay_2d_cdt(pts2d, edges, [], 0, 1e-6)

        def _in_sub_hole(px: float, py: float) -> bool:
            for (cx, cy, r) in sub_circles:
                if (px - cx) ** 2 + (py - cy) ** 2 < (r * 0.96) ** 2:
                    return True
            for (rx, ry, rw, rh) in sub_rects:
                if abs(px - rx) < rw * 0.48 and abs(py - ry) < rh * 0.48:
                    return True
            return False

        def _near_cutout(p: Vector) -> bool:
            for (cx, cy, r) in sub_circles:
                if (p.x - cx) ** 2 + (p.y - cy) ** 2 < (r + 0.0025) ** 2:
                    return True
            for (rx, ry, rw, rh) in sub_rects:
                if abs(p.x - rx) < rw * 0.5 + 0.0025 and abs(p.y - ry) < rh * 0.5 + 0.0025:
                    return True
            return False

        tmp = bmesh.new()
        uv_layer = tmp.loops.layers.uv.new("UVMap")
        z_top = base_z + z_step
        z_bot = base_z - 0.0002
        v_top, v_bot = [], []
        for p in res_verts:
            on_outer = (abs(p.x - sx0) < 1e-4 or abs(p.x - sx1) < 1e-4 or abs(p.y - sy0) < 1e-4 or abs(p.y - sy1) < 1e-4)
            near_h = _near_cutout(p)
            vx, vy = p.x, p.y
            if on_outer and not near_h:
                if abs(p.x - sx0) < 1e-4:
                    vx += cham
                elif abs(p.x - sx1) < 1e-4:
                    vx -= cham
                if abs(p.y - sy0) < 1e-4:
                    vy += cham
                elif abs(p.y - sy1) < 1e-4:
                    vy -= cham
            v_top.append(tmp.verts.new(gd_vec_to_bl((vx, vy, z_top))))
            v_bot.append(tmp.verts.new(gd_vec_to_bl((p.x, p.y, z_bot))))

        kept_faces = []
        for f_idx in res_faces:
            if len(f_idx) < 3:
                continue
            c2 = sum((res_verts[i] for i in f_idx), Vector((0.0, 0.0))) / float(len(f_idx))
            if c2.x < sx0 or c2.x > sx1 or c2.y < sy0 or c2.y > sy1 or _in_sub_hole(c2.x, c2.y):
                continue
            kept_faces.append(f_idx)
            try:
                ff = tmp.faces.new([v_top[i] for i in f_idx])
                ff.material_index = mat_panel
                for lp, vi in zip(ff.loops, f_idx):
                    p2 = res_verts[vi]
                    lp[uv_layer].uv = (u0 + ((p2.x + w * 0.5) / w) * (u1 - u0), v0 + ((p2.y + h * 0.5) / h) * (v1 - v0))
            except ValueError:
                pass

        edge_count = {}
        for f_idx in kept_faces:
            n = len(f_idx)
            for k in range(n):
                a, b = f_idx[k], f_idx[(k + 1) % n]
                edge_count.setdefault((min(a, b), max(a, b)), []).append((a, b))
        for dir_list in edge_count.values():
            if len(dir_list) == 1:
                a, b = dir_list[0]
                try:
                    fw = tmp.faces.new((v_top[b], v_top[a], v_bot[a], v_bot[b]))
                    fw.material_index = mat_bevel
                except ValueError:
                    pass

        bmesh.ops.remove_doubles(tmp, verts=tmp.verts, dist=1e-5)
        tmp.normal_update()
        _bm_merge(dst, tmp, mat_idx=mat_panel, xf=xf_parent)

        if add_fasteners and sw >= 0.055 and sh >= 0.030:
            ins = min(0.0085, sw * 0.14, sh * 0.14)
            for fx in (sx0 + ins, sx1 - ins):
                for fy in (sy0 + ins, sy1 - ins):
                    if not _near_cutout(Vector((fx, fy))):
                        _add_cyl_gd(dst, 0.0020, 0.0022, 0.0014, 8, pos_gd=(fx, fy, z_top + 0.0007), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=mat_steel, xf_parent=xf_parent)


def _add_gauge_bezel_gd(
    dst_dark: bmesh.types.BMesh,
    dst_glass: bmesh.types.BMesh,
    x: float,
    y: float,
    r: float,
    gid: str,
    xf_parent: Matrix,
    mat_dark: int = 0,
    mat_steel: int = 1,
    z_off: float = 0.0,
) -> None:
    _add_torus_gd(dst_dark, r + 0.0023, 0.0046, 32, 8, pos_gd=(x, y, 0.0062 + z_off), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=mat_dark, xf_parent=xf_parent)
    _add_torus_gd(dst_dark, r - 0.0018, 0.0022, 28, 6, pos_gd=(x, y, 0.0032 + z_off), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=mat_dark, xf_parent=xf_parent)
    _add_torus_gd(dst_dark, r - 0.0004, 0.0012, 32, 6, pos_gd=(x, y, 0.0094 + z_off), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=mat_steel, xf_parent=xf_parent)
    sr = max(0.0022, min(0.0038, r * 0.075))
    for i in range(4):
        a = math.pi * 0.25 + i * math.tau * 0.25
        _add_cyl_gd(dst_dark, sr, sr, sr * 0.7, 10, pos_gd=(x + math.cos(a) * r * 1.13, y + math.sin(a) * r * 1.13, 0.0028 + z_off), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=mat_steel, xf_parent=xf_parent)
    gid_l = gid.lower()
    k_off = (-r * 0.88, -r * 0.88) if gid_l in ("malt", "mhsi", "alt", "galt", "dg") else ((r * 0.88, -r * 0.88) if gid_l in ("mai", "ai") else None)
    if k_off is not None:
        kr = max(0.0052, min(0.0080, r * 0.16))
        kx, ky = x + k_off[0], y + k_off[1]
        _add_cyl_gd(dst_dark, kr * 1.1, kr * 1.15, 0.003, 12, pos_gd=(kx, ky, 0.0045 + z_off), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=mat_steel, xf_parent=xf_parent)
        _add_cyl_gd(dst_dark, kr, kr * 1.04, 0.010, 14, pos_gd=(kx, ky, 0.0098 + z_off), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=mat_dark, xf_parent=xf_parent)
        _add_cyl_gd(dst_dark, kr * 0.55, kr * 0.55, 0.002, 12, pos_gd=(kx, ky, 0.0152 + z_off), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=mat_steel, xf_parent=xf_parent)
    _add_cyl_gd(dst_glass, r * 0.985, r * 0.985, 0.0016, 28, pos_gd=(x, y, 0.0055 + z_off), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=0, xf_parent=xf_parent)


def _add_mfd_bezel_gd(
    dst_static: bmesh.types.BMesh,
    dst_glass: bmesh.types.BMesh,
    cx: float,
    cy: float,
    w: float,
    h: float,
    xf_parent: Matrix,
    mat_dark: int,
    mat_steel: int,
    mat_pip: int,
    z_off: float = 0.0055,
    osb_per_side: int = 5,
    bottom_softkeys: int = 0,
    corner_knobs: bool = True,
    dual_knobs: bool = False,
) -> None:
    """Builds 3D chamfered glass MFD bezel with tactile OSB/softkeys, rotary knobs, and glass pane."""
    t = 0.012
    d = 0.012
    zc = z_off + d * 0.5
    _add_rbox_gd(dst_static, w + t * 2, t, d, 0.002, pos_gd=(cx, cy + h * 0.5 + t * 0.5, zc), mat_idx=mat_dark, xf_parent=xf_parent)
    _add_rbox_gd(dst_static, w + t * 2, t, d, 0.002, pos_gd=(cx, cy - h * 0.5 - t * 0.5, zc), mat_idx=mat_dark, xf_parent=xf_parent)
    _add_rbox_gd(dst_static, t, h, d, 0.002, pos_gd=(cx - w * 0.5 - t * 0.5, cy, zc), mat_idx=mat_dark, xf_parent=xf_parent)
    _add_rbox_gd(dst_static, t, h, d, 0.002, pos_gd=(cx + w * 0.5 + t * 0.5, cy, zc), mat_idx=mat_dark, xf_parent=xf_parent)

    it = 0.0018
    zi = z_off + d + 0.0005
    _add_rbox_gd(dst_static, w + it * 2, it, 0.002, 0.0, pos_gd=(cx, cy + h * 0.5, zi), mat_idx=mat_steel, xf_parent=xf_parent)
    _add_rbox_gd(dst_static, w + it * 2, it, 0.002, 0.0, pos_gd=(cx, cy - h * 0.5, zi), mat_idx=mat_steel, xf_parent=xf_parent)
    _add_rbox_gd(dst_static, it, h, 0.002, 0.0, pos_gd=(cx - w * 0.5, cy, zi), mat_idx=mat_steel, xf_parent=xf_parent)
    _add_rbox_gd(dst_static, it, h, 0.002, 0.0, pos_gd=(cx + w * 0.5, cy, zi), mat_idx=mat_steel, xf_parent=xf_parent)

    for sx in (-w * 0.5 - t * 0.55, w * 0.5 + t * 0.55):
        for sy in (-h * 0.5 - t * 0.55, h * 0.5 + t * 0.55):
            _add_cyl_gd(dst_static, 0.0026, 0.0026, 0.002, 8, pos_gd=(cx + sx, cy + sy, z_off + d + 0.0006), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=mat_steel, xf_parent=xf_parent)

    if osb_per_side > 0:
        for k in range(osb_per_side):
            f = -0.36 + (float(k) / max(1.0, float(osb_per_side - 1))) * 0.72
            for sy in (cy + h * 0.5 + t * 0.52, cy - h * 0.5 - t * 0.52):
                _add_rbox_gd(dst_static, 0.013, 0.0075, 0.007, 0.0014, pos_gd=(cx + f * w, sy, z_off + d + 0.0025), mat_idx=mat_dark, xf_parent=xf_parent)
                _add_rbox_gd(dst_static, 0.0075, 0.0022, 0.0018, 0.0, pos_gd=(cx + f * w, sy, z_off + d + 0.0062), mat_idx=mat_pip, xf_parent=xf_parent)
            for sx in (cx - w * 0.5 - t * 0.52, cx + w * 0.5 + t * 0.52):
                _add_rbox_gd(dst_static, 0.0075, 0.013, 0.007, 0.0014, pos_gd=(sx, cy + f * h, z_off + d + 0.0025), mat_idx=mat_dark, xf_parent=xf_parent)
                _add_rbox_gd(dst_static, 0.0022, 0.0075, 0.0018, 0.0, pos_gd=(sx, cy + f * h, z_off + d + 0.0062), mat_idx=mat_pip, xf_parent=xf_parent)

    if bottom_softkeys > 0:
        for k in range(bottom_softkeys):
            f = -0.40 + (float(k) / max(1.0, float(bottom_softkeys - 1))) * 0.80
            _add_rbox_gd(dst_static, 0.011, 0.0065, 0.006, 0.0012, pos_gd=(cx + f * w, cy - h * 0.5 - t * 0.52, z_off + d + 0.0022), mat_idx=mat_dark, xf_parent=xf_parent)
            _add_rbox_gd(dst_static, 0.0068, 0.0020, 0.0016, 0.0, pos_gd=(cx + f * w, cy - h * 0.5 - t * 0.52, z_off + d + 0.0056), mat_idx=mat_pip, xf_parent=xf_parent)

    if corner_knobs:
        for kx in (-w * 0.5 - t * 0.45, w * 0.5 + t * 0.45):
            _add_cyl_gd(dst_static, 0.0065, 0.0070, 0.011, 12, pos_gd=(cx + kx, cy - h * 0.5 - t * 0.45, z_off + d * 0.7), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=mat_dark, xf_parent=xf_parent)
            _add_cyl_gd(dst_static, 0.0040, 0.0040, 0.002, 10, pos_gd=(cx + kx, cy - h * 0.5 - t * 0.45, z_off + d * 0.7 + 0.006), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=mat_steel, xf_parent=xf_parent)

    if dual_knobs:
        for kx in (-w * 0.5 - t * 0.48, w * 0.5 + t * 0.48):
            ky = cy - h * 0.28
            _add_cyl_gd(dst_static, 0.0085, 0.0090, 0.011, 14, pos_gd=(cx + kx, ky, z_off + d * 0.75), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=mat_dark, xf_parent=xf_parent)
            _add_cyl_gd(dst_static, 0.0052, 0.0056, 0.010, 12, pos_gd=(cx + kx, ky, z_off + d * 0.75 + 0.009), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=mat_steel, xf_parent=xf_parent)

    _add_rbox_gd(dst_glass, w * 0.99, h * 0.99, 0.0015, 0.0, pos_gd=(cx, cy, z_off + 0.0015), mat_idx=0, xf_parent=xf_parent)


def _add_toggle_hardware(
    dst_static: bmesh.types.BMesh,
    pos_gd: tuple[float, float, float],
    scale: float,
    guarded: bool,
    xf_parent: Matrix,
    mat_dark: int,
    mat_steel: int,
    mat_yellow: int,
    mat_red: int,
    include_lever_static: bool = False,
    pose_x: float = 0.52,
    mat_tip: int = 0,
) -> None:
    px, py, pz = pos_gd
    sc = scale
    xf_sp = xf_parent @ gd_yxz_to_bl_mat4((px, py, pz))
    pw = (0.026 if guarded else 0.020) * sc
    ph = (0.034 if guarded else 0.024) * sc
    _add_rbox_gd(dst_static, pw, ph, 0.0020 * sc, 0.0004, pos_gd=(0, 0, 0.0010 * sc), mat_idx=mat_dark, xf_parent=xf_sp)
    _add_cyl_gd(dst_static, 0.0092 * sc, 0.0094 * sc, 0.0020 * sc, 14, pos_gd=(0, 0, 0.0026 * sc), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=mat_steel, xf_parent=xf_sp)
    _add_cyl_gd(dst_static, 0.0078 * sc, 0.0078 * sc, 0.0042 * sc, 6, pos_gd=(0, 0, 0.0052 * sc), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=mat_steel, xf_parent=xf_sp)
    _add_cyl_gd(dst_static, 0.0046 * sc, 0.0050 * sc, 0.0038 * sc, 10, pos_gd=(0, 0, 0.0076 * sc), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=mat_steel, xf_parent=xf_sp)
    if guarded:
        for sx in (-0.0128 * sc, 0.0128 * sc):
            _add_rbox_gd(dst_static, 0.0024 * sc, 0.034 * sc, 0.0024 * sc, 0.0004, pos_gd=(sx, 0, 0.0020 * sc), mat_idx=mat_yellow, xf_parent=xf_sp)
        for sx in (-0.0114 * sc, 0.0114 * sc):
            _add_rbox_gd(dst_static, 0.0028 * sc, 0.030 * sc, 0.024 * sc, 0.0004, pos_gd=(sx, 0.001 * sc, 0.0135 * sc), mat_idx=mat_red, xf_parent=xf_sp)
        _add_cyl_gd(dst_static, 0.0030 * sc, 0.0030 * sc, 0.028 * sc, 10, pos_gd=(0, 0.0165 * sc, 0.007 * sc), rot_gd=(0, 0, math.pi * 0.5), mat_idx=mat_steel, xf_parent=xf_sp)
        if include_lever_static:
            xf_gp = xf_sp @ gd_yxz_to_bl_mat4((0, 0.0165 * sc, 0.007 * sc), (-0.36, 0, 0))
            _add_rbox_gd(dst_static, 0.0255 * sc, 0.034 * sc, 0.018 * sc, 0.0025 * sc, pos_gd=(0, -0.013 * sc, 0.012 * sc), mat_idx=mat_red, xf_parent=xf_gp)
    if include_lever_static:
        xf_lev = xf_sp @ gd_yxz_to_bl_mat4((0, 0, 0.0084 * sc), (pose_x, 0, 0))
        _add_cyl_gd(dst_static, 0.0024 * sc, 0.0036 * sc, 0.023 * sc, 10, pos_gd=(0, 0, 0.0115 * sc), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=mat_steel, xf_parent=xf_lev)
        _add_cyl_gd(dst_static, 0.0037 * sc, 0.0046 * sc, 0.0062 * sc, 10, pos_gd=(0, 0, 0.0245 * sc), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=mat_tip, xf_parent=xf_lev)
        _add_sphere_gd(dst_static, 0.0046 * sc, 8, 6, pos_gd=(0, 0, 0.0274 * sc), mat_idx=mat_tip, xf_parent=xf_lev)


def _create_toggle_lever_obj(name: str, pos_gd, scale: float, tip_mat, parent_obj, mat_steel) -> bpy.types.Object:
    bm = bmesh.new()
    sc = scale
    _add_cyl_gd(bm, 0.0024 * sc, 0.0036 * sc, 0.023 * sc, 10, pos_gd=(0, 0, 0.0115 * sc), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=0)
    _add_torus_gd(bm, 0.0037 * sc, 0.0008 * sc, 12, 6, pos_gd=(0, 0, 0.0185 * sc), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=0)
    _add_cyl_gd(bm, 0.0037 * sc, 0.0046 * sc, 0.0062 * sc, 10, pos_gd=(0, 0, 0.0245 * sc), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=1)
    _add_sphere_gd(bm, 0.0046 * sc, 10, 6, pos_gd=(0, 0, 0.0274 * sc), mat_idx=1)
    return _add_mesh_obj(name, bm, mat=[mat_steel, tip_mat], parent=parent_obj, loc=gd_vec_to_bl((pos_gd[0], pos_gd[1], pos_gd[2] + 0.0084 * sc)))


def _create_guard_obj(name: str, pos_gd, scale: float, mat_red, parent_obj) -> bpy.types.Object:
    bm = bmesh.new()
    sc = scale
    _add_rbox_gd(bm, 0.0255 * sc, 0.034 * sc, 0.018 * sc, 0.0025 * sc, pos_gd=(0, -0.013 * sc, 0.012 * sc), mat_idx=0)
    return _add_mesh_obj(name, bm, mat=mat_red, parent=parent_obj, loc=gd_vec_to_bl((pos_gd[0], pos_gd[1] + 0.0165 * sc, pos_gd[2] + 0.007 * sc)), rot=gd_yxz_to_bl_rot(-0.36, 0.0, 0.0))


def _add_rotary_static(
    dst: bmesh.types.BMesh,
    pos_gd,
    r: float,
    pose_z: float,
    pointer: bool,
    white_cap: bool,
    xf_parent: Matrix,
    mat_dark: int,
    mat_steel: int,
    mat_white: int,
) -> None:
    xf_r = xf_parent @ gd_yxz_to_bl_mat4(pos_gd, (0, 0, pose_z))
    _add_cyl_gd(dst, r * 1.15, r * 1.25, 0.003, 14, pos_gd=(0, 0, 0.0015), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=mat_steel, xf_parent=xf_r)
    _add_cyl_gd(dst, r, r * 1.08, 0.012, 16, pos_gd=(0, 0, 0.008), rot_gd=(math.pi * 0.5, 0, 0), bevel=0.0012, mat_idx=mat_dark, xf_parent=xf_r)
    if pointer:
        _add_rbox_gd(dst, r * 0.36, r * 1.75, 0.007, 0.001, pos_gd=(0, r * 0.12, 0.015), mat_idx=mat_dark, xf_parent=xf_r)
        _add_rbox_gd(dst, r * 0.18, r * 0.85, 0.002, 0.0, pos_gd=(0, r * 0.42, 0.0185), mat_idx=mat_white, xf_parent=xf_r)
    if white_cap:
        _add_cyl_gd(dst, 0.011, 0.012, 0.014, 14, pos_gd=(0, 0, 0.011), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=mat_white, xf_parent=xf_r)


def _add_azs_grid_static(
    dst: bmesh.types.BMesh,
    cx: float,
    cy: float,
    cols: int,
    rows: int,
    dx: float,
    dy: float,
    xf_parent: Matrix,
    mat_steel: int,
    mat_white: int,
    mat_dark: int,
    z_off: float = 0.0,
) -> None:
    x0 = cx - (cols - 1) * dx * 0.5
    y0 = cy + (rows - 1) * dy * 0.5
    for r in range(rows):
        for c in range(cols):
            bx, by = x0 + c * dx, y0 - r * dy
            _add_cyl_gd(dst, 0.0056, 0.0056, 0.0030, 6, pos_gd=(bx, by, 0.0020 + z_off), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=mat_steel, xf_parent=xf_parent)
            _add_cyl_gd(dst, 0.0042, 0.0042, 0.0038, 10, pos_gd=(bx, by, 0.0052 + z_off), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=mat_white, xf_parent=xf_parent)
            _add_cyl_gd(dst, 0.0048, 0.0044, 0.0055, 12, pos_gd=(bx, by, 0.0086 + z_off), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=mat_dark, xf_parent=xf_parent)
