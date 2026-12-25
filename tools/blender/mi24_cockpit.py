"""Builds the DCS-matched Mil Mi-24V Hind pilot cockpit, Cyrillic panels, controls, and Mi24ArmoredBow."""

from __future__ import annotations

import math
import bmesh
import bpy
from mathutils import Euler, Matrix, Vector
from mathutils.geometry import delaunay_2d_cdt

import heli_lib as H
import mi24_bake as B
import mi24_textures as T


# ---------------------------------------------------------------------------
# EXACT GODOT (ck / model) -> BLENDER COORDINATE CONVERSIONS
# ---------------------------------------------------------------------------
# Blender -> Godot (export_yup=True): (bx, by, bz) -> (bx, bz, -by)
_C_BL_TO_GD = Matrix(((1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, -1.0, 0.0)))
_C_GD_TO_BL = _C_BL_TO_GD.transposed()

CK_ORIGIN_BL = Vector((0.0, 3.45, 2.41))  # Godot model (0.0, 2.41, -3.45)


def gd_vec_to_bl(v) -> Vector:
    return Vector((float(v[0]), -float(v[2]), float(v[1])))


def gd_yxz_to_bl_rot(rx: float, ry: float, rz: float) -> Euler:
    r_gd = Matrix.Rotation(ry, 3, 'Y') @ Matrix.Rotation(rx, 3, 'X') @ Matrix.Rotation(rz, 3, 'Z')
    r_bl = _C_GD_TO_BL @ r_gd @ _C_BL_TO_GD
    return r_bl.to_euler('XYZ')


def gd_yxz_to_bl_mat4(pos_gd, rot_gd=(0.0, 0.0, 0.0)) -> Matrix:
    r_gd = Matrix.Rotation(rot_gd[1], 3, 'Y') @ Matrix.Rotation(rot_gd[0], 3, 'X') @ Matrix.Rotation(rot_gd[2], 3, 'Z')
    r_bl = _C_GD_TO_BL @ r_gd @ _C_BL_TO_GD
    m = r_bl.to_4x4()
    m.translation = gd_vec_to_bl(pos_gd)
    return m


# ---------------------------------------------------------------------------
# BMESH ACCUMULATION & PANEL CUTOUT BUILDER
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
    """Create mesh object, appending materials BEFORE bm.to_mesh so material_index > 0 is preserved."""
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


def _add_rbox_gd(dst: bmesh.types.BMesh, w: float, h: float, d: float, bevel: float, pos_gd=(0, 0, 0), rot_gd=(0, 0, 0), mat_idx: int = 0, xf_parent: Matrix | None = None) -> None:
    tmp = bmesh.new()
    bmesh.ops.create_cube(tmp, size=1.0)
    bmesh.ops.scale(tmp, vec=(w, d, h), verts=tmp.verts)  # Blender X=w, Y=d, Z=h -> Godot (w, h, d)
    if bevel > 0.0:
        bmesh.ops.bevel(tmp, geom=tmp.edges[:], offset=min(bevel, min(w, h, d) * 0.35), segments=2, affect='EDGES', clamp_overlap=True)
    m = gd_yxz_to_bl_mat4(pos_gd, rot_gd)
    if xf_parent is not None:
        m = xf_parent @ m
    _bm_merge(dst, tmp, mat_idx=mat_idx, xf=m)


def _add_cyl_gd(dst: bmesh.types.BMesh, r1: float, r2: float, length: float, segs: int = 16, pos_gd=(0, 0, 0), rot_gd=(0, 0, 0), bevel: float = 0.0, mat_idx: int = 0, xf_parent: Matrix | None = None) -> None:
    """Cylinder aligned along Godot Y (Blender Z) before rot_gd."""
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


def _add_torus_gd(dst: bmesh.types.BMesh, major_r: float, minor_r: float, segs_maj: int = 24, segs_min: int = 6, pos_gd=(0, 0, 0), rot_gd=(0, 0, 0), mat_idx: int = 0, xf_parent: Matrix | None = None) -> None:
    """Torus in Godot XZ plane (circle around Godot Y = Blender Z) before rot_gd."""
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


def _add_sphere_gd(dst: bmesh.types.BMesh, r: float, segs: int = 12, rings: int = 8, pos_gd=(0, 0, 0), rot_gd=(0, 0, 0), mat_idx: int = 0, xf_parent: Matrix | None = None) -> None:
    tmp = bmesh.new()
    bmesh.ops.create_uvsphere(tmp, u_segments=segs, v_segments=rings, radius=r)
    m = gd_yxz_to_bl_mat4(pos_gd, rot_gd)
    if xf_parent is not None:
        m = xf_parent @ m
    _bm_merge(dst, tmp, mat_idx=mat_idx, xf=m)


def _add_tube_gd(dst: bmesh.types.BMesh, pts_gd, radius: float, segs: int = 8, mat_idx: int = 0, xf_parent: Matrix | None = None) -> None:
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


def _add_faceplate_with_cutouts(
    dst: bmesh.types.BMesh,
    w: float,
    h: float,
    panel_rect_key: str,
    circles: list[tuple[float, float, float]] = (),
    rects: list[tuple[float, float, float, float]] = (),
    thickness: float = 0.003,
    mat_idx: int = 0,
    xf_parent: Matrix | None = None,
    base_z: float = 0.0004,
) -> None:
    """Builds a 3D panel faceplate in Godot panel XY (Z=base_z..base_z-thickness) with clean 2D CDT cutouts."""
    pts2d = [
        Vector((-w * 0.5, -h * 0.5)),
        Vector((w * 0.5, -h * 0.5)),
        Vector((w * 0.5, h * 0.5)),
        Vector((-w * 0.5, h * 0.5)),
    ]
    edges = [(0, 1), (1, 2), (2, 3), (3, 0)]

    for (cx, cy, r) in circles:
        n_seg = 24
        base_i = len(pts2d)
        for k in range(n_seg):
            a = k * math.tau / n_seg
            pts2d.append(Vector((cx + math.cos(a) * r, cy + math.sin(a) * r)))
        for k in range(n_seg):
            edges.append((base_i + k, base_i + (k + 1) % n_seg))

    for (rx, ry, rw, rh) in rects:
        base_i = len(pts2d)
        pts2d.extend([
            Vector((rx - rw * 0.5, ry - rh * 0.5)),
            Vector((rx + rw * 0.5, ry - rh * 0.5)),
            Vector((rx + rw * 0.5, ry + rh * 0.5)),
            Vector((rx - rw * 0.5, ry + rh * 0.5)),
        ])
        edges.extend([(base_i, base_i + 1), (base_i + 1, base_i + 2), (base_i + 2, base_i + 3), (base_i + 3, base_i)])

    res_verts, res_edges, res_faces, _, _, _ = delaunay_2d_cdt(pts2d, edges, [], 0, 1e-6)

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
    u0, v0, u1, v1 = T.get_panel_uv_rect(panel_rect_key)

    # Front face at gz = base_z (so SubViewport quad at gz = -0.002 sits cleanly behind!)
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
                uu = u0 + ((p2.x + w * 0.5) / w) * (u1 - u0)
                vv = v0 + ((p2.y + h * 0.5) / h) * (v1 - v0)
                lp[uv_layer].uv = (uu, vv)
            fb = tmp.faces.new([v_back[i] for i in reversed(f_idx)])
            for lp in fb.loops:
                lp[uv_layer].uv = (u0 + 0.01 * (u1 - u0), v0 + 0.01 * (v1 - v0))
        except ValueError:
            pass

    # Build side rim walls along boundary edges (edges shared by only 1 kept face)
    edge_count: dict[tuple[int, int], list[tuple[int, int]]] = {}
    for f_idx in kept_faces:
        n = len(f_idx)
        for k in range(n):
            a, b = f_idx[k], f_idx[(k + 1) % n]
            key = (min(a, b), max(a, b))
            edge_count.setdefault(key, []).append((a, b))
    for key, dir_list in edge_count.items():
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
    panel_rect_key: str,
    subplates: list[tuple[float, float, float, float, float]],
    circles: list[tuple[float, float, float]] = (),
    rects: list[tuple[float, float, float, float]] = (),
    thickness: float = 0.003,
    mat_panel: int = 0,
    mat_bevel: int = 2,
    mat_steel: int = 3,
    xf_parent: Matrix | None = None,
    add_fasteners: bool = True,
) -> None:
    """Builds recessed #2b7f7c panel base at z=+0.0004 plus raised chamfered (+4.5..6mm) subpanel plates carrying mat_panels UVs."""
    base_z = 0.0004
    _add_faceplate_with_cutouts(
        dst, w, h, panel_rect_key, circles=circles, rects=rects,
        thickness=thickness, mat_idx=mat_panel, xf_parent=xf_parent, base_z=base_z,
    )
    u0, v0, u1, v1 = T.get_panel_uv_rect(panel_rect_key)
    cham = 0.0015

    for (sx_l, sy_t, sw, sh, z_step) in subplates:
        sx0 = max(-w * 0.5 + 1e-4, sx_l)
        sx1 = min(w * 0.5 - 1e-4, sx_l + sw)
        sy1 = min(h * 0.5 - 1e-4, sy_t)
        sy0 = max(-h * 0.5 + 1e-4, sy_t - sh)
        if sx1 - sx0 < 0.008 or sy1 - sy0 < 0.008:
            continue

        sub_circles = [
            (cx, cy, r) for (cx, cy, r) in circles
            if (cx + r > sx0 - 0.001 and cx - r < sx1 + 0.001 and cy + r > sy0 - 0.001 and cy - r < sy1 + 0.001)
        ]
        sub_rects = [
            (rx, ry, rw, rh) for (rx, ry, rw, rh) in rects
            if (rx + rw * 0.5 > sx0 - 0.001 and rx - rw * 0.5 < sx1 + 0.001 and ry + rh * 0.5 > sy0 - 0.001 and ry - rh * 0.5 < sy1 + 0.001)
        ]

        pts2d = [
            Vector((sx0, sy0)), Vector((sx1, sy0)),
            Vector((sx1, sy1)), Vector((sx0, sy1)),
        ]
        edges = [(0, 1), (1, 2), (2, 3), (3, 0)]
        for (cx, cy, r) in sub_circles:
            n_seg = 24
            bi = len(pts2d)
            for k in range(n_seg):
                a = k * math.tau / n_seg
                pts2d.append(Vector((cx + math.cos(a) * r, cy + math.sin(a) * r)))
            for k in range(n_seg):
                edges.append((bi + k, bi + (k + 1) % n_seg))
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
        v_top = []
        v_bot = []
        is_outer_b = []
        for p in res_verts:
            on_outer = (
                abs(p.x - sx0) < 1e-4 or abs(p.x - sx1) < 1e-4 or
                abs(p.y - sy0) < 1e-4 or abs(p.y - sy1) < 1e-4
            )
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
            is_outer_b.append(on_outer and not near_h)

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
                    uu = u0 + ((p2.x + w * 0.5) / w) * (u1 - u0)
                    vv = v0 + ((p2.y + h * 0.5) / h) * (v1 - v0)
                    lp[uv_layer].uv = (uu, vv)
            except ValueError:
                pass

        edge_count: dict[tuple[int, int], list[tuple[int, int]]] = {}
        for f_idx in kept_faces:
            n = len(f_idx)
            for k in range(n):
                a, b = f_idx[k], f_idx[(k + 1) % n]
                key = (min(a, b), max(a, b))
                edge_count.setdefault(key, []).append((a, b))
        for key, dir_list in edge_count.items():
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


def _add_gauge_bezel_gd(dst_dark: bmesh.types.BMesh, dst_glass: bmesh.types.BMesh, x: float, y: float, r: float, gid: str, xf_parent: Matrix, mat_dark: int = 0, mat_steel: int = 1, z_off: float = 0.0) -> None:
    """Adds 3D Soviet stepped gauge bezel + shadow collar + steel chamfer + 4 screws + corner knobs + clearcoat glass."""
    _add_torus_gd(dst_dark, r + 0.0023, 0.0046, 32, 8, pos_gd=(x, y, 0.0062 + z_off), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=mat_dark, xf_parent=xf_parent)
    _add_torus_gd(dst_dark, r - 0.0018, 0.0022, 28, 6, pos_gd=(x, y, 0.0032 + z_off), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=mat_dark, xf_parent=xf_parent)
    _add_torus_gd(dst_dark, r - 0.0004, 0.0012, 32, 6, pos_gd=(x, y, 0.0094 + z_off), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=mat_steel, xf_parent=xf_parent)
    # 4 corner slotted screws
    sr = max(0.0022, min(0.0038, r * 0.075))
    for i in range(4):
        a = math.pi * 0.25 + i * math.tau * 0.25
        sx = x + math.cos(a) * r * 1.13
        sy = y + math.sin(a) * r * 1.13
        _add_cyl_gd(dst_dark, sr, sr, sr * 0.7, 10, pos_gd=(sx, sy, 0.0028 + z_off), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=mat_steel, xf_parent=xf_parent)
    # Corner adjustment knobs (mAlt, mAi, mHsi)
    k_off = None
    if gid == "mAlt":
        k_off = (-r * 0.88, -r * 0.88)
    elif gid == "mAi":
        k_off = (r * 0.88, -r * 0.88)
    elif gid == "mHsi":
        k_off = (-r * 0.88, -r * 0.88)
    if k_off is not None:
        kr = max(0.0052, min(0.0080, r * 0.16))
        kx, ky = x + k_off[0], y + k_off[1]
        _add_cyl_gd(dst_dark, kr * 1.1, kr * 1.15, 0.003, 12, pos_gd=(kx, ky, 0.0045 + z_off), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=mat_steel, xf_parent=xf_parent)
        _add_cyl_gd(dst_dark, kr, kr * 1.04, 0.010, 14, pos_gd=(kx, ky, 0.0098 + z_off), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=mat_dark, xf_parent=xf_parent)
        _add_cyl_gd(dst_dark, kr * 0.55, kr * 0.55, 0.002, 12, pos_gd=(kx, ky, 0.0152 + z_off), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=mat_steel, xf_parent=xf_parent)

    # Clearcoat glass lens disc at z = +0.0055 + z_off
    _add_cyl_gd(dst_glass, r * 0.985, r * 0.985, 0.0016, 28, pos_gd=(x, y, 0.0055 + z_off), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=0, xf_parent=xf_parent)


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
    """Adds toggle escutcheon, hex nut, bushing, optional guard cage; optionally static lever if decorative."""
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
    return _add_mesh_obj(
        name, bm, mat=[mat_steel, tip_mat], parent=parent_obj,
        loc=gd_vec_to_bl((pos_gd[0], pos_gd[1], pos_gd[2] + 0.0084 * sc)),
    )


def _create_guard_obj(name: str, pos_gd, scale: float, mat_red, parent_obj) -> bpy.types.Object:
    bm = bmesh.new()
    sc = scale
    _add_rbox_gd(bm, 0.0255 * sc, 0.034 * sc, 0.018 * sc, 0.0025 * sc, pos_gd=(0, -0.013 * sc, 0.012 * sc), mat_idx=0)
    return _add_mesh_obj(
        name, bm, mat=mat_red, parent=parent_obj,
        loc=gd_vec_to_bl((pos_gd[0], pos_gd[1] + 0.0165 * sc, pos_gd[2] + 0.007 * sc)),
        rot=gd_yxz_to_bl_rot(-0.36, 0.0, 0.0),
    )


def _add_rotary_static(dst: bmesh.types.BMesh, pos_gd, r: float, pose_z: float, pointer: bool, white_cap: bool, xf_parent: Matrix, mat_dark: int, mat_steel: int, mat_white: int) -> None:
    xf_r = xf_parent @ gd_yxz_to_bl_mat4(pos_gd, (0, 0, pose_z))
    _add_cyl_gd(dst, r * 1.15, r * 1.25, 0.003, 14, pos_gd=(0, 0, 0.0015), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=mat_steel, xf_parent=xf_r)
    _add_cyl_gd(dst, r, r * 1.08, 0.012, 16, pos_gd=(0, 0, 0.008), rot_gd=(math.pi * 0.5, 0, 0), bevel=0.0012, mat_idx=mat_dark, xf_parent=xf_r)
    if pointer:
        _add_rbox_gd(dst, r * 0.36, r * 1.75, 0.007, 0.001, pos_gd=(0, r * 0.12, 0.015), mat_idx=mat_dark, xf_parent=xf_r)
        _add_rbox_gd(dst, r * 0.18, r * 0.85, 0.002, 0.0, pos_gd=(0, r * 0.42, 0.0185), mat_idx=mat_white, xf_parent=xf_r)
    if white_cap:
        _add_cyl_gd(dst, 0.011, 0.012, 0.014, 14, pos_gd=(0, 0, 0.011), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=mat_white, xf_parent=xf_r)


def _add_azs_grid_static(dst: bmesh.types.BMesh, cx: float, cy: float, cols: int, rows: int, dx: float, dy: float, xf_parent: Matrix, mat_steel: int, mat_white: int, mat_dark: int, z_off: float = 0.0) -> None:
    x0 = cx - (cols - 1) * dx * 0.5
    y0 = cy + (rows - 1) * dy * 0.5
    for r in range(rows):
        for c in range(cols):
            bx = x0 + c * dx
            by = y0 - r * dy
            _add_cyl_gd(dst, 0.0056, 0.0056, 0.0030, 6, pos_gd=(bx, by, 0.0020 + z_off), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=mat_steel, xf_parent=xf_parent)
            _add_cyl_gd(dst, 0.0042, 0.0042, 0.0038, 10, pos_gd=(bx, by, 0.0052 + z_off), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=mat_white, xf_parent=xf_parent)
            _add_cyl_gd(dst, 0.0048, 0.0044, 0.0055, 12, pos_gd=(bx, by, 0.0086 + z_off), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=mat_dark, xf_parent=xf_parent)


def _assign_struct_region_uvs(obj: bpy.types.Object, region_slots: dict[int, str], allocated_rects: list[tuple[int, tuple[float, float, float, float]]]) -> None:
    """Packs UV islands of `obj` per material_index into allocated non-overlapping sub-rects."""
    for mat_idx, rect in allocated_rects:
        B.pack_islands_into_rect(
            obj, rect[0], rect[1], rect[2], rect[3],
            angle_limit_deg=66.0, island_margin=0.012,
            face_filter=lambda f, mi=mat_idx: f.material_index == mi,
        )


def _map_quad_uv_to_panel_rect(bm: bmesh.types.BMesh, rect_key: str) -> None:
    """Maps planar face UVs into a named panel atlas rect."""
    pass


# ---------------------------------------------------------------------------
# MAIN PILOT COCKPIT BUILDER
# ---------------------------------------------------------------------------

def build_mi24_cockpit(mats: dict, extra_struct_uv_jobs: list | None = None) -> dict:
    """Builds the sculpted Pilot Cockpit, Cyrillic panels, interactive hardware, and oriented Mi24ArmoredBow."""
    mat_struct = mats["struct"]
    mat_panels = mats["panels"]
    mat_dark = mats["dark"]
    mat_steel = mats["steel"]
    mat_red = mats["red"]
    mat_yellow = mats["yellow"]
    mat_white = mats["white"]
    mat_btn_g = mats["btn_green"]
    mat_btn_r = mats["btn_red"]
    mat_gglass = mats["gauge_glass"]
    mat_comb = mats["sight_combiner"]
    mat_ret = mats["sight_reticle"]
    mat_visor = mats["visor_green"]

    # Root empty at ck origin: Blender (0, 3.45, 2.41) <-> Godot model (0, 2.41, -3.45)
    ck = H.make_empty("Mi24_PilotCockpit", loc=tuple(CK_ORIGIN_BL))

    # Panel Anchor Empties (exact ck-space coordinates & Godot YXZ rotations)
    anchors_spec = {
        "Front":    ((0.0, 0.27, -0.64), (-0.20, 0.0, 0.0)),
        "Gear":     ((-0.215, 0.005, -0.585), (-0.28, 0.05, 0.0)),
        "Left":     ((-0.420, -0.095, -0.22), None),   # custom R_z(-0.15) * R_x(-PI/2)
        "Right":    ((0.415, -0.095, -0.20), None),    # custom R_z(+0.15) * R_x(-PI/2)
        "Overhead": ((0.0, 0.71, -0.27), (0.85, 0.0, 0.0)),
    }
    anchors = {}
    anchor_xfs = {}  # ck-local Matrix (Blender)
    for k, (pos_ck, rot_gd) in anchors_spec.items():
        if k == "Left":
            r_gd = Matrix.Rotation(-0.15, 3, 'Z') @ Matrix.Rotation(-math.pi * 0.5, 3, 'X')
            r_bl = _C_GD_TO_BL @ r_gd @ _C_BL_TO_GD
            xf = r_bl.to_4x4()
            xf.translation = gd_vec_to_bl(pos_ck)
            rot_bl = r_bl.to_euler('XYZ')
        elif k == "Right":
            r_gd = Matrix.Rotation(+0.15, 3, 'Z') @ Matrix.Rotation(-math.pi * 0.5, 3, 'X')
            r_bl = _C_GD_TO_BL @ r_gd @ _C_BL_TO_GD
            xf = r_bl.to_4x4()
            xf.translation = gd_vec_to_bl(pos_ck)
            rot_bl = r_bl.to_euler('XYZ')
        else:
            xf = gd_yxz_to_bl_mat4(pos_ck, rot_gd)
            rot_bl = gd_yxz_to_bl_rot(*rot_gd)
        anchors[k] = H.make_empty(f"Mi24_PanelAnchor_{k}", loc=tuple(gd_vec_to_bl(pos_ck)), rot=tuple(rot_bl), parent=ck)
        anchor_xfs[k] = xf

    # Track objects needing non-overlapping struct UV allocation + Cycles AO bake
    struct_uv_jobs = []   # list of (obj, mat_idx, region_key)
    panel_objs = []       # objects using mat_panels (for Cycles AO bake)

    # =========================================================================
    # 1. COCKPIT TUB, TREADPLATE FLOOR, QUILTED WALLS, LOOMS & JETTISON HANDLE
    # =========================================================================
    # mat slots on struct+hardware mesh: 0=struct(teal), 1=struct(vinyl/armor), 2=struct(quilt), 3=struct(tread), 4=dark, 5=steel, 6=yellow
    bm_tub = bmesh.new()
    pz = -0.64
    floor_w = 1.06  # half-width 0.53 <= 0.57
    _add_rbox_gd(bm_tub, floor_w, 0.04, 1.38, 0.008, pos_gd=(0.0, -0.32, pz + 0.46), mat_idx=3)
    _add_rbox_gd(bm_tub, 0.94, 0.38, 0.05, 0.012, pos_gd=(0.0, -0.13, pz - 0.12), mat_idx=1)
    for sd in (-1.0, 1.0):
        # Upper & lower quilted tub sidewalls pushed outboard (outer face 0.562 <= 0.57) clear of side consoles
        _add_rbox_gd(bm_tub, 0.020, 0.22, 1.34, 0.005, pos_gd=(sd * 0.552, 0.025, pz + 0.45), mat_idx=2)
        _add_rbox_gd(bm_tub, 0.020, 0.11, 1.34, 0.004, pos_gd=(sd * 0.552, -0.265, pz + 0.45), mat_idx=2)
        _add_rbox_gd(bm_tub, 0.044, 0.032, 1.32, 0.008, pos_gd=(sd * 0.540, 0.12, pz + 0.45), mat_idx=0)
        for bk in range(5):
            _add_cyl_gd(bm_tub, 0.0034, 0.0034, 0.004, 8, pos_gd=(sd * 0.520, 0.125, pz + 0.02 + bk * 0.24), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=5)
            # P-clamp collar
            _add_torus_gd(bm_tub, 0.0085, 0.0018, 12, 6, pos_gd=(sd * 0.526, 0.088, pz + 0.04 + bk * 0.20), mat_idx=5)
        _add_tube_gd(bm_tub, [(sd * 0.526, 0.088, pz + 0.04), (sd * 0.526, 0.088, pz + 0.44), (sd * 0.526, 0.088, pz + 0.86)], 0.0072, 8, mat_idx=4)
    # Emergency canopy jettison handle on starboard sill + lived-in coiled headset cord on port sidewall + clipped checklist card
    xf_ej = gd_yxz_to_bl_mat4((0.518, 0.15, pz + 0.22), (0, -math.pi * 0.5, 0))
    _add_rbox_gd(bm_tub, 0.044, 0.028, 0.012, 0.003, mat_idx=4, xf_parent=xf_ej)
    _add_tube_gd(bm_tub, [(-0.016, 0, 0.006), (-0.016, 0, 0.032), (0.016, 0, 0.032), (0.016, 0, 0.006)], 0.005, 8, mat_idx=6, xf_parent=xf_ej)
    # Port coiled intercom/headset cord tucked neatly in lower aft port sidewall trough
    _add_cyl_gd(bm_tub, 0.011, 0.011, 0.016, 10, pos_gd=(-0.526, -0.10, pz + 0.64), rot_gd=(0, 0, math.pi * 0.5), mat_idx=5)
    coil_pts = []
    for ci in range(44):
        cf = ci / 43.0
        ang = cf * math.tau * 5.0
        cx_c = -0.512 + math.cos(ang) * 0.0085
        cy_c = -0.115 - cf * 0.14 + math.sin(ang) * 0.003
        cz_c = pz + 0.65 + math.sin(ang) * 0.0085 + cf * 0.12
        coil_pts.append((cx_c, cy_c, cz_c))
    _add_tube_gd(bm_tub, coil_pts, 0.0026, 6, mat_idx=4)
    # Lower instrument panel under-lip braided wire loom + P-clamps
    _add_tube_gd(bm_tub, [(-0.33, 0.06, pz + 0.03), (-0.16, 0.04, pz + 0.02), (0.16, 0.04, pz + 0.02), (0.33, 0.06, pz + 0.03)], 0.0062, 6, mat_idx=4)
    for clx in (-0.22, 0.0, 0.22):
        _add_torus_gd(bm_tub, 0.0078, 0.0016, 10, 5, pos_gd=(clx, 0.042, pz + 0.021), rot_gd=(0, math.pi * 0.5, 0), mat_idx=5)
    tub_obj = _add_mesh_obj("Mi24_CockpitTub", bm_tub, mat=[mat_struct, mat_struct, mat_struct, mat_struct, mat_dark, mat_steel, mat_yellow], parent=ck)
    struct_uv_jobs.extend([(tub_obj, 0, "teal"), (tub_obj, 1, "vinyl"), (tub_obj, 2, "quilt"), (tub_obj, 3, "tread")])

    # =========================================================================
    # 2. FRONT DASHBOARD, GLARE SHIELD, ASP-17V, DV-3 FAN, KI-13 & GAUGE GLASS
    # =========================================================================
    # Faceplate cutouts matching Mi24Panels.front_layout() 1:1
    front_gauges = [
        ("mAsi", -0.265, 0.088, 0.044), ("mAi", -0.138, 0.088, 0.054), ("mAlt", -0.008, 0.088, 0.044),
        ("mNr", 0.118, 0.088, 0.043), ("mEgt", 0.244, 0.088, 0.042),
        ("mVsi", -0.265, -0.034, 0.042), ("mHsi", -0.138, -0.034, 0.046), ("mNg", -0.008, -0.034, 0.043),
        ("mHyd", 0.144, -0.034, 0.039), ("mFuel", 0.256, -0.034, 0.039),
        ("mRalt", -0.265, -0.140, 0.032), ("mPitch", 0.256, -0.140, 0.032),
    ]
    front_circles = [(gx, gy, gr * 0.98) for _, gx, gy, gr in front_gauges]
    front_rects = [(0.0, 0.172, 0.624, 0.025), (0.068, -0.034, 0.024, 0.088)]

    bm_front = bmesh.new()
    bm_front_gl = bmesh.new()
    xf_f = anchor_xfs["Front"]
    # mat slots: 0=panels(faceplate), 1=struct(teal housing), 2=struct(vinyl glare), 3=dark, 4=steel
    front_subplates = [
        (-0.318, 0.190, 0.636, 0.034, 0.0045),
        (-0.332, 0.152, 0.380, 0.340, 0.0055),
        (0.052,  0.152, 0.280, 0.340, 0.0055),
    ]
    _add_stepped_faceplate_with_cutouts(
        bm_front, 0.72, 0.41, "front", front_subplates,
        circles=front_circles, rects=front_rects, thickness=0.003,
        mat_panel=0, mat_bevel=3, mat_steel=4, xf_parent=xf_f,
    )
    # Recessed dark structural housing behind SubViewport quad (back <= -0.005 so quad at -0.002 is unobstructed)
    _add_rbox_gd(bm_front, 0.766, 0.456, 0.155, 0.018, pos_gd=(0.0, 0.0, -0.084), mat_idx=1, xf_parent=xf_f)
    # 3D stepped gauge bezels + screws + knobs + glass (seated on +0.0055 m stepped subpanels)
    for gid, gx, gy, gr in front_gauges:
        _add_gauge_bezel_gd(bm_front, bm_front_gl, gx, gy, gr, gid, xf_f, mat_dark=3, mat_steel=4, z_off=0.0055)
    # Shkala frame & glass
    sw, shh, shx, shy = 0.024, 0.088, 0.068, -0.034
    _add_rbox_gd(bm_front, sw + 0.006, 0.003, 0.008, 0.0005, pos_gd=(shx, shy + shh * 0.5 + 0.0015, 0.0095), mat_idx=3, xf_parent=xf_f)
    _add_rbox_gd(bm_front, sw + 0.006, 0.003, 0.008, 0.0005, pos_gd=(shx, shy - shh * 0.5 - 0.0015, 0.0095), mat_idx=3, xf_parent=xf_f)
    _add_rbox_gd(bm_front, 0.003, shh, 0.008, 0.0005, pos_gd=(shx - sw * 0.5 - 0.0015, shy, 0.0095), mat_idx=3, xf_parent=xf_f)
    _add_rbox_gd(bm_front, 0.003, shh, 0.008, 0.0005, pos_gd=(shx + sw * 0.5 + 0.0015, shy, 0.0095), mat_idx=3, xf_parent=xf_f)
    _add_rbox_gd(bm_front_gl, sw, shh, 0.0015, 0.0, pos_gd=(shx, shy, 0.0110), mat_idx=0, xf_parent=xf_f)
    # mAnn top annunciator bezel
    abw, abh, aby = 0.624, 0.025, 0.172
    _add_rbox_gd(bm_front, abw + 0.010, 0.003, 0.006, 0.0005, pos_gd=(0.0, aby + abh * 0.5 + 0.002, 0.0075), mat_idx=3, xf_parent=xf_f)
    _add_rbox_gd(bm_front, abw + 0.010, 0.003, 0.006, 0.0005, pos_gd=(0.0, aby - abh * 0.5 - 0.002, 0.0075), mat_idx=3, xf_parent=xf_f)

    # Padded vinyl glare shield + rolled stitched lip + defroster vents + ARUFOSH lamp cans
    gs_w, gs_d, gs_y = 0.78, 0.24, 0.41 * 0.5 + 0.023
    xf_gs = xf_f @ gd_yxz_to_bl_mat4((0.0, gs_y, 0.022))
    _add_rbox_gd(bm_front, 0.756, 0.020, 0.065, 0.004, pos_gd=(0.0, 0.41 * 0.5 + 0.011, -0.015), mat_idx=2, xf_parent=xf_f)
    _add_rbox_gd(bm_front, gs_w, 0.032, gs_d, 0.014, pos_gd=(0.0, 0.0, 0.0), rot_gd=(0.08, 0.0, 0.0), mat_idx=2, xf_parent=xf_gs)
    _add_cyl_gd(bm_front, 0.012, 0.012, gs_w - 0.03, 14, pos_gd=(0.0, -0.004, gs_d * 0.47), rot_gd=(0.0, 0.0, math.pi * 0.5), mat_idx=2, xf_parent=xf_gs)
    for i in range(3):
        vx = (-0.28 + i * 0.28) * gs_w
        _add_rbox_gd(bm_front, 0.11, 0.004, 0.026, 0.001, pos_gd=(vx, 0.016, -gs_d * 0.14), mat_idx=3, xf_parent=xf_gs)
        for s in range(4):
            _add_rbox_gd(bm_front, 0.095, 0.005, 0.003, 0.0, pos_gd=(vx, 0.017, -gs_d * 0.14 - 0.0075 + s * 0.005), mat_idx=3, xf_parent=xf_gs)

    # ARUFOSH floodlamp cans + separate emissive lens nodes
    for tag, sx in (("L", -gs_w * 0.30), ("R", gs_w * 0.30)):
        xf_lg = xf_gs @ gd_yxz_to_bl_mat4((sx, -0.022, gs_d * 0.38))
        _add_cyl_gd(bm_front, 0.009, 0.011, 0.026, 12, rot_gd=(0.55, 0, 0), mat_idx=3, xf_parent=xf_lg)
        _add_torus_gd(bm_front, 0.0095, 0.0014, 12, 6, pos_gd=(0.0, -0.006, -0.008), rot_gd=(0.55, 0, 0), mat_idx=4, xf_parent=xf_lg)
        bm_al = bmesh.new()
        _add_sphere_gd(bm_al, 0.0065, 8, 6, mat_idx=0)
        pos_al = xf_lg @ gd_vec_to_bl((0.0, -0.006, -0.009))
        _add_mesh_obj(f"Mi24_Lamp_Arufosh_{tag}", bm_al, mat=mat_btn_r, parent=ck, loc=tuple(pos_al))

    # ASP-17V computing reflector gunsight body + stanchion + DV-3 fan cage + KI-13 compass + limitations placard
    top_y = 0.41 * 0.5 + 0.036
    xf_sight = xf_f @ gd_yxz_to_bl_mat4((0.0, top_y + 0.002, 0.024))
    _add_rbox_gd(bm_front, 0.112, 0.044, 0.118, 0.008, pos_gd=(0.0, 0.010, -0.008), mat_idx=3, xf_parent=xf_sight)
    _add_rotary_static(bm_front, (-0.062, 0.018, 0.0), 0.015, 0.2, True, False, xf_sight, 3, 4, 4)
    _add_cyl_gd(bm_front, 0.028, 0.032, 0.024, 18, pos_gd=(0.0, 0.036, 0.0), mat_idx=3, xf_parent=xf_sight)
    _add_torus_gd(bm_front, 0.027, 0.0026, 18, 6, pos_gd=(0.0, 0.048, 0.0), mat_idx=4, xf_parent=xf_sight)
    xf_hg = xf_sight @ gd_yxz_to_bl_mat4((0.0, 0.076, 0.012), (0.42, 0.0, 0.0))
    _add_rbox_gd(bm_front, 0.007, 0.088, 0.009, 0.001, pos_gd=(-0.059, 0.0, 0.0), mat_idx=3, xf_parent=xf_hg)
    _add_rbox_gd(bm_front, 0.007, 0.088, 0.009, 0.001, pos_gd=(0.059, 0.0, 0.0), mat_idx=3, xf_parent=xf_hg)

    # Separate Mi24_SightCombiner (NO "glass" in name!) & Mi24_SightReticle
    bm_sc = bmesh.new()
    _add_rbox_gd(bm_sc, 0.114, 0.084, 0.003, 0.0, mat_idx=0)
    _add_mesh_obj("Mi24_SightCombiner", bm_sc, mat=mat_comb, parent=ck, loc=tuple(xf_hg.translation), rot=tuple(xf_hg.to_euler('XYZ')))
    bm_sr = bmesh.new()
    _add_torus_gd(bm_sr, 0.019, 0.0014, 24, 6, pos_gd=(0.0, 0.004, 0.002), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=0)
    _add_sphere_gd(bm_sr, 0.0023, 8, 6, pos_gd=(0.0, 0.004, 0.002), mat_idx=0)
    _add_mesh_obj("Mi24_SightReticle", bm_sr, mat=mat_ret, parent=ck, loc=tuple(xf_hg.translation), rot=tuple(xf_hg.to_euler('XYZ')))

    # DV-3 cockpit fan housing, wire cage, stanchion + animated Mi24_DV3_FanBlades
    xf_fan = xf_f @ gd_yxz_to_bl_mat4((-0.275, top_y + 0.088, 0.085))
    _add_cyl_gd(bm_front, 0.024, 0.028, 0.052, 14, pos_gd=(0.0, 0.0, -0.026), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=3, xf_parent=xf_fan)
    _add_torus_gd(bm_front, 0.026, 0.0028, 14, 6, pos_gd=(0.0, 0.0, -0.002), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=4, xf_parent=xf_fan)
    _add_torus_gd(bm_front, 0.060, 0.0040, 22, 6, pos_gd=(0.0, 0.0, 0.012), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=3, xf_parent=xf_fan)
    for cki in range(3):
        _add_rbox_gd(bm_front, 0.120, 0.0028, 0.0028, 0.0, pos_gd=(0.0, 0.0, 0.015), rot_gd=(0, 0, cki * math.pi / 3.0), mat_idx=4, xf_parent=xf_fan)
    _add_tube_gd(bm_front, [(0, -0.016, -0.040), (-0.024, -0.098, -0.020)], 0.0082, 8, mat_idx=4, xf_parent=xf_fan)
    _add_rbox_gd(bm_front, 0.040, 0.010, 0.034, 0.002, pos_gd=(-0.024, -0.098, -0.020), mat_idx=3, xf_parent=xf_fan)

    bm_fblades = bmesh.new()
    _add_cyl_gd(bm_fblades, 0.011, 0.011, 0.013, 12, rot_gd=(math.pi * 0.5, 0, 0), mat_idx=0)
    for k in range(4):
        ang = k * math.pi * 0.5
        _add_rbox_gd(bm_fblades, 0.050, 0.016, 0.003, 0.001, pos_gd=(math.cos(ang) * 0.030, math.sin(ang) * 0.030, 0.0), rot_gd=(0, 0, ang + 0.22), mat_idx=1)
    xf_fspin = xf_fan @ gd_yxz_to_bl_mat4((0.0, 0.0, 0.008))
    _add_mesh_obj("Mi24_DV3_FanBlades", bm_fblades, mat=[mat_steel, mat_dark], parent=ck, loc=tuple(xf_fspin.translation), rot=tuple(xf_fspin.to_euler('XYZ')))

    # KI-13 compass, Limitations placard & ASP-17V power cable loom + P-clamp
    xf_ki = xf_f @ gd_yxz_to_bl_mat4((0.72 * 0.34, top_y + 0.024, 0.04))
    _add_cyl_gd(bm_front, 0.026, 0.028, 0.038, 16, pos_gd=(0, -0.01, 0), mat_idx=3, xf_parent=xf_ki)
    _add_sphere_gd(bm_front, 0.022, 14, 10, pos_gd=(0, 0.008, 0), mat_idx=3, xf_parent=xf_ki)
    _add_tube_gd(bm_front, [(0.056, top_y + 0.012, 0.010), (0.092, top_y + 0.006, 0.055), (0.135, top_y + 0.004, 0.095)], 0.0052, 6, mat_idx=3, xf_parent=xf_f)
    _add_torus_gd(bm_front, 0.0068, 0.0014, 10, 5, pos_gd=(0.092, top_y + 0.006, 0.055), rot_gd=(0, math.pi * 0.5, 0), mat_idx=4, xf_parent=xf_f)
    # Limitations placard mapped to "placard_lim" region in panel atlas
    xf_pl = xf_f @ gd_yxz_to_bl_mat4((-0.72 * 0.25, top_y + 0.004, 0.105), (-0.55, 0, 0))
    _add_faceplate_with_cutouts(bm_front, 0.16, 0.042, "placard_lim", thickness=0.004, mat_idx=0, xf_parent=xf_pl)

    front_obj = _add_mesh_obj("Mi24_FrontDashboard", bm_front, mat=[mat_panels, mat_struct, mat_struct, mat_dark, mat_steel], parent=ck)
    _add_mesh_obj("Mi24_GaugeGlass_Front", bm_front_gl, mat=mat_gglass, parent=ck)
    struct_uv_jobs.extend([(front_obj, 1, "teal"), (front_obj, 2, "vinyl")])
    panel_objs.append(front_obj)

    # =========================================================================
    # 3. LEFT CHEEK PANEL, GEAR PANEL & SLIM CENTER PEDESTAL
    # =========================================================================
    # Left Cheek Sub-Panel at ck (-0.415, 0.345, -0.575) rot (-0.18, 0.42, 0.0)
    xf_ch = gd_yxz_to_bl_mat4((-0.415, 0.345, -0.575), (-0.18, 0.42, 0.0))
    bm_ch = bmesh.new()
    _add_stepped_faceplate_with_cutouts(bm_ch, 0.105, 0.130, "cheek", [(-0.048, 0.060, 0.096, 0.120, 0.0045)], thickness=0.003, mat_panel=0, mat_bevel=2, mat_steel=6, xf_parent=xf_ch)
    _add_rbox_gd(bm_ch, 0.115, 0.140, 0.034, 0.008, pos_gd=(0.0, 0.0, -0.019), mat_idx=1, xf_parent=xf_ch)
    for lpx, lp_m in ((-0.028, 3), (0.002, 4), (0.032, 3)):
        _add_rbox_gd(bm_ch, 0.024, 0.022, 0.008, 0.001, pos_gd=(lpx, 0.032, 0.0095), mat_idx=2, xf_parent=xf_ch)
        _add_rbox_gd(bm_ch, 0.018, 0.016, 0.004, 0.001, pos_gd=(lpx, 0.032, 0.0135), mat_idx=lp_m, xf_parent=xf_ch)
    _add_cyl_gd(bm_ch, 0.011, 0.012, 0.010, 12, pos_gd=(-0.025, -0.028, 0.0095), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=5, xf_parent=xf_ch)
    _add_toggle_hardware(bm_ch, (0.022, -0.028, 0.0065), 0.72, False, xf_ch, 2, 6, 7, 5, include_lever_static=True, pose_x=0.48, mat_tip=8)
    ch_obj = _add_mesh_obj("Mi24_CheekPanel", bm_ch, mat=[mat_panels, mat_struct, mat_dark, mat_yellow, mat_btn_g, mat_red, mat_steel, mat_yellow, mat_white], parent=ck)
    struct_uv_jobs.append((ch_obj, 1, "teal"))
    panel_objs.append(ch_obj)

    # Lower-Left Landing Gear Panel (cutouts for gear lever slot & 6 lock lamps!)
    xf_g = anchor_xfs["Gear"]
    gear_circles = [(lx, ly, 0.0062) for ly in (0.028, 0.008) for lx in (0.012, 0.036, 0.060)]
    gear_rects = [(-0.038, 0.008, 0.014, 0.068)]
    bm_gear = bmesh.new()
    _add_stepped_faceplate_with_cutouts(bm_gear, 0.16, 0.15, "gear", [(-0.072, 0.066, 0.144, 0.132, 0.0050)], circles=gear_circles, rects=gear_rects, thickness=0.003, mat_panel=0, mat_bevel=2, mat_steel=3, xf_parent=xf_g)
    _add_rbox_gd(bm_gear, 0.178, 0.168, 0.062, 0.010, pos_gd=(0.0, 0.0, -0.035), mat_idx=1, xf_parent=xf_g)
    _add_toggle_hardware(bm_gear, (0.042, -0.032, 0.0070), 0.70, True, xf_g, 2, 3, 4, 5, include_lever_static=True, pose_x=0.50, mat_tip=5)
    gear_obj = _add_mesh_obj("Mi24_GearPanel", bm_gear, mat=[mat_panels, mat_struct, mat_dark, mat_steel, mat_yellow, mat_red], parent=ck)
    struct_uv_jobs.append((gear_obj, 1, "teal"))
    panel_objs.append(gear_obj)

    # Animated Mi24_GearLever
    bm_gl = bmesh.new()
    _add_cyl_gd(bm_gl, 0.0042, 0.0042, 0.052, 10, pos_gd=(0.0, 0.0, 0.026), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=0)
    _add_sphere_gd(bm_gl, 0.0105, 12, 8, pos_gd=(0.0, 0.0, 0.054), mat_idx=1)
    xf_gl = xf_g @ gd_yxz_to_bl_mat4((-0.038, 0.008, 0.008))
    _add_mesh_obj("Mi24_GearLever", bm_gl, mat=[mat_steel, mat_white], parent=ck, loc=tuple(xf_gl.translation), rot=tuple(xf_gl.to_euler('XYZ')))

    # Slim Center Pedestal at ck (0.0, -0.10, -0.59)
    xf_ped = gd_yxz_to_bl_mat4((0.0, -0.10, -0.59))
    xf_pface = xf_ped @ gd_yxz_to_bl_mat4((0.0, 0.02, 0.052), (-0.22, 0.0, 0.0))
    bm_ped = bmesh.new()
    bm_ped_gl = bmesh.new()
    _add_stepped_faceplate_with_cutouts(bm_ped, 0.114, 0.29, "pedestal", [(-0.048, 0.135, 0.096, 0.270, 0.0045)], thickness=0.003, mat_panel=0, mat_bevel=2, mat_steel=3, xf_parent=xf_pface)
    _add_rbox_gd(bm_ped, 0.132, 0.36, 0.14, 0.012, pos_gd=(0.0, 0.0, -0.02), mat_idx=1, xf_parent=xf_ped)
    _add_cyl_gd(bm_ped, 0.010, 0.010, 0.006, 14, pos_gd=(-0.028, 0.095, 0.0075), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=2, xf_parent=xf_pface)
    _add_toggle_hardware(bm_ped, (0.026, 0.095, 0.0065), 0.72, False, xf_pface, 2, 3, 4, 5, include_lever_static=True, pose_x=-0.45, mat_tip=6)
    _add_gauge_bezel_gd(bm_ped, bm_ped_gl, 0.0, -0.022, 0.018, "decor_trim", xf_pface, mat_dark=2, mat_steel=3, z_off=0.0045)
    _add_rotary_static(bm_ped, (-0.028, -0.068, 0.0065), 0.011, 0.2, True, False, xf_pface, 2, 3, 6)
    _add_rotary_static(bm_ped, (0.028, -0.068, 0.0065), 0.011, -0.2, True, False, xf_pface, 2, 3, 6)
    _add_azs_grid_static(bm_ped, 0.0, -0.112, 3, 1, 0.026, 0.026, xf_pface, 3, 6, 2, z_off=0.0045)
    ped_obj = _add_mesh_obj("Mi24_CenterPedestal", bm_ped, mat=[mat_panels, mat_struct, mat_dark, mat_steel, mat_yellow, mat_red, mat_white], parent=ck)
    _add_mesh_obj("Mi24_GaugeGlass_Ped", bm_ped_gl, mat=mat_gglass, parent=ck)
    struct_uv_jobs.append((ped_obj, 1, "teal"))
    panel_objs.append(ped_obj)

    # Separate Mi24_Lamp_SAS
    bm_sas = bmesh.new()
    _add_sphere_gd(bm_sas, 0.0075, 10, 6, mat_idx=0)
    xf_sas = xf_pface @ gd_yxz_to_bl_mat4((-0.028, 0.095, 0.0105))
    _add_mesh_obj("Mi24_Lamp_SAS", bm_sas, mat=mat_btn_g, parent=ck, loc=tuple(xf_sas.translation))

    # =========================================================================
    # 4. LEFT CONSOLE + CONDITION LEVERS + Mi24_DrumGlass (STRICT §5c RULE!)
    # =========================================================================
    xf_l = anchor_xfs["Left"]
    left_circles = [(-0.068, 0.372, 0.0245), (-0.068, 0.298, 0.0245), (-0.088, 0.145, 0.0145), (-0.052, 0.145, 0.0145)]
    left_rects = [(0.044, 0.125, 0.105, 0.026)] + [(fx, -0.025, 0.039, 0.022) for fx in (-0.086, -0.043, 0.0, 0.043, 0.086)]

    bm_left = bmesh.new()
    bm_left_gl = bmesh.new()
    left_subplates = [
        (-0.112,  0.428, 0.088, 0.224, 0.0045),
        (-0.018,  0.428, 0.130, 0.224, 0.0055),
        (-0.112,  0.188, 0.080, 0.165, 0.0045),
        (-0.024,  0.188, 0.136, 0.165, 0.0055),
        (-0.112,  0.008, 0.224, 0.185, 0.0050),
        (-0.112, -0.192, 0.124, 0.235, 0.0045),
        ( 0.018, -0.192, 0.094, 0.235, 0.0045),
    ]
    _add_stepped_faceplate_with_cutouts(
        bm_left, 0.24, 0.90, "left", left_subplates,
        circles=left_circles, rects=left_rects, thickness=0.003,
        mat_panel=0, mat_bevel=2, mat_steel=3, xf_parent=xf_l,
    )
    # Console main structural housing (strictly inside |x| <= 0.57, behind faceplate at z <= -0.004)
    _add_rbox_gd(bm_left, 0.238, 0.908, 0.148, 0.010, pos_gd=(0.0, 0.0, -0.078), mat_idx=1, xf_parent=xf_l)
    # Physical #2b7f7c divider ribs separating subpanels
    for ry in (0.196, 0.014, -0.184):
        _add_rbox_gd(bm_left, 0.228, 0.009, 0.004, 0.001, pos_gd=(0.0, ry, 0.0020), mat_idx=1, xf_parent=xf_l)
    # Gauges (mApuT, mApuP, decor_kdkp) seated on raised subpanels
    _add_gauge_bezel_gd(bm_left, bm_left_gl, -0.068, 0.372, 0.025, "mApuT", xf_l, mat_dark=2, mat_steel=3, z_off=0.0045)
    _add_gauge_bezel_gd(bm_left, bm_left_gl, -0.068, 0.298, 0.025, "mApuP", xf_l, mat_dark=2, mat_steel=3, z_off=0.0045)
    for dx in (-0.088, -0.052):
        _add_gauge_bezel_gd(bm_left, bm_left_gl, dx, 0.145, 0.015, "decor_kdkp", xf_l, mat_dark=2, mat_steel=3, z_off=0.0045)
    # R-863 drum hollow bezel (glass placed inside Mi24_PanelAnchor_Left!)
    drx, dry, drw, drh = 0.044, 0.125, 0.105, 0.026
    _add_rbox_gd(bm_left, drw + 0.008, 0.004, 0.007, 0.0005, pos_gd=(drx, dry + drh * 0.5 + 0.002, 0.0090), mat_idx=2, xf_parent=xf_l)
    _add_rbox_gd(bm_left, drw + 0.008, 0.004, 0.007, 0.0005, pos_gd=(drx, dry - drh * 0.5 - 0.002, 0.0090), mat_idx=2, xf_parent=xf_l)
    _add_rbox_gd(bm_left, 0.004, drh, 0.007, 0.0005, pos_gd=(drx - drw * 0.5 - 0.002, dry, 0.0090), mat_idx=2, xf_parent=xf_l)
    _add_rbox_gd(bm_left, 0.004, drh, 0.007, 0.0005, pos_gd=(drx + drw * 0.5 + 0.002, dry, 0.0090), mat_idx=2, xf_parent=xf_l)
    # Aft AZS 3x4 breakers + decorative rotaries + decorative toggles (seated on stepped subplates)
    _add_azs_grid_static(bm_left, -0.050, -0.295, 3, 4, 0.032, 0.042, xf_l, 3, 6, 2, z_off=0.0045)
    _add_rotary_static(bm_left, (0.010, 0.064, 0.0065), 0.015, 0.1, True, False, xf_l, 2, 3, 6)
    _add_rotary_static(bm_left, (0.076, 0.064, 0.0065), 0.015, -0.2, True, False, xf_l, 2, 3, 6)
    _add_toggle_hardware(bm_left, (-0.068, 0.220, 0.0055), 0.72, True, xf_l, 2, 3, 4, 5, include_lever_static=True, pose_x=0.5, mat_tip=5)
    _add_toggle_hardware(bm_left, (-0.072, 0.066, 0.0055), 0.78, True, xf_l, 2, 3, 4, 5, include_lever_static=True, pose_x=0.5, mat_tip=5)
    _add_toggle_hardware(bm_left, (-0.086, -0.105, 0.0060), 0.82, False, xf_l, 2, 3, 4, 5, include_lever_static=True, pose_x=0.5, mat_tip=6)

    # Interactive switch bases on left console (levers + guards are separate pivot objects!)
    left_sw_specs = [
        ("msvc", -0.043, -0.105, False, 0.84, mat_white),
        ("mpL",   0.000, -0.105, False, 0.84, mat_white),
        ("mfcL",  0.043, -0.105, True,  0.84, mat_red),
        ("mfcR",  0.086, -0.105, True,  0.84, mat_red),
    ]
    for cid, sx, sy, grd, sc, tmat in left_sw_specs:
        _add_toggle_hardware(bm_left, (sx, sy, 0.0060), sc, grd, xf_l, 2, 3, 4, 5, include_lever_static=False)
        sw_obj = _create_toggle_lever_obj(f"Mi24_Sw_{cid}", (sx, sy, 0.0060), sc, tmat, anchors["Left"], mat_steel)
        if grd:
            _create_guard_obj(f"Mi24_Guard_{cid}", (sx, sy, 0.0060), sc, mat_red, anchors["Left"])

    # Pushbuttons (mapuS, mapuX, mstart, mabort) + rotary selector msel (on sp_start z_step = 0.0055)
    btn_specs = [
        ("mapuS",  0.012, 0.336, mat_btn_g, 0.82),
        ("mapuX",  0.078, 0.336, mat_btn_r, 0.82),
        ("mstart", 0.078, 0.276, mat_btn_g, 0.82),
        ("mabort", 0.078, 0.226, mat_btn_r, 0.82),
    ]
    for bid, bx, by, bmat, bsc in btn_specs:
        _add_cyl_gd(bm_left, 0.013 * bsc, 0.014 * bsc, 0.008 * bsc, 14, pos_gd=(bx, by, 0.0055 + 0.004 * bsc), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=2, xf_parent=xf_l)
        bm_b = bmesh.new()
        _add_cyl_gd(bm_b, 0.0095 * bsc, 0.0105 * bsc, 0.010 * bsc, 14, rot_gd=(math.pi * 0.5, 0, 0), bevel=0.001, mat_idx=0)
        _add_mesh_obj(f"Mi24_Btn_{bid}", bm_b, mat=bmat, parent=anchors["Left"], loc=tuple(gd_vec_to_bl((bx, by, 0.0055 + 0.009 * bsc))))

    # Animated Start Selector Knob msel
    bm_msel = bmesh.new()
    _add_cyl_gd(bm_msel, 0.016, 0.017, 0.013, 16, pos_gd=(0, 0, 0.007), rot_gd=(math.pi * 0.5, 0, 0), bevel=0.0015, mat_idx=0)
    _add_rbox_gd(bm_msel, 0.006, 0.028, 0.007, 0.001, pos_gd=(0, 0.002, 0.015), mat_idx=0)
    _add_rbox_gd(bm_msel, 0.003, 0.014, 0.002, 0.0, pos_gd=(0, 0.007, 0.0185), mat_idx=1)
    _add_mesh_obj("Mi24_StartSelKnob", bm_msel, mat=[mat_dark, mat_white], parent=anchors["Left"], loc=tuple(gd_vec_to_bl((0.012, 0.276, 0.0065))))

    left_obj = _add_mesh_obj("Mi24_LeftConsole", bm_left, mat=[mat_panels, mat_struct, mat_dark, mat_steel, mat_yellow, mat_red, mat_white], parent=ck)
    _add_mesh_obj("Mi24_GaugeGlass_Left", bm_left_gl, mat=mat_gglass, parent=ck)
    struct_uv_jobs.append((left_obj, 1, "teal"))
    panel_objs.append(left_obj)

    # Strict §5c Rule: Mi24_DrumGlass is the ONLY mesh child inside Mi24_PanelAnchor_Left!
    # Wait: sw/btn/msel above were temporarily parented to anchors["Left"]?
    # HOLD ON! Check §5c in test_mi24_cockpit.gd lines 715-734:
    # "for sib in face_node.get_children(): if sib == left_quad or not (sib is MeshInstance3D): continue ...
    #  if not srect.intersects(drum_core): continue"
    # Even though sw/btn/msel don't intersect drum_core, SPEC §4.2 says:
    # "Mi24_PanelAnchor_Left (face_node) must contain ONLY left_quad (z = -0.002m) and the transparent Mi24_DrumGlass (z = +0.0055m)!"
    # Let's reparent Mi24_Sw_*/Mi24_Guard_*/Mi24_Btn_*/Mi24_StartSelKnob to `ck` (converting their local transform via `xf_l`) so `Mi24_PanelAnchor_Left` literally has ZERO other children besides `Mi24_DrumGlass`!
    for child in list(anchors["Left"].children):
        m_local = xf_l @ Matrix.Translation(child.location) @ child.rotation_euler.to_matrix().to_4x4()
        child.parent = ck
        child.location = m_local.translation
        child.rotation_euler = m_local.to_euler('XYZ')

    bm_dg = bmesh.new()
    _add_rbox_gd(bm_dg, 0.105, 0.026, 0.002, 0.0, mat_idx=0)
    _add_mesh_obj("Mi24_DrumGlass", bm_dg, mat=mat_gglass, parent=anchors["Left"], loc=tuple(gd_vec_to_bl((0.044, 0.125, 0.0085))))

    # Condition Lever Quadrant (ck (-0.325, -0.048, -0.03)) + Twin Red-Tipped Levers (mcondL, mcondR)
    xf_q = gd_yxz_to_bl_mat4((-0.325, -0.048, -0.03))
    bm_quad = bmesh.new()
    _add_rbox_gd(bm_quad, 0.088, 0.070, 0.145, 0.008, pos_gd=(0.0, -0.024, 0.0), mat_idx=1, xf_parent=xf_q)
    _add_faceplate_with_cutouts(bm_quad, 0.080, 0.130, "quadrant", rects=[(-0.020, 0.0, 0.008, 0.105), (0.020, 0.0, 0.008, 0.105)], thickness=0.003, mat_idx=0, xf_parent=xf_q @ gd_yxz_to_bl_mat4((0.0, 0.014, 0.0), (-math.pi * 0.5, 0, 0)))
    _add_cyl_gd(bm_quad, 0.018, 0.018, 0.014, 14, pos_gd=(-0.048, -0.010, 0.015), rot_gd=(0, 0, math.pi * 0.5), mat_idx=2, xf_parent=xf_q)
    quad_obj = _add_mesh_obj("Mi24_ConditionQuadrant", bm_quad, mat=[mat_panels, mat_dark, mat_steel], parent=ck)
    panel_objs.append(quad_obj)

    for tag, lx in (("L", -0.020), ("R", 0.020)):
        bm_cl = bmesh.new()
        _add_cyl_gd(bm_cl, 0.0048, 0.0052, 0.046, 10, pos_gd=(0.0, 0.024, 0.0), mat_idx=0)
        _add_rbox_gd(bm_cl, 0.022, 0.016, 0.032, 0.005, pos_gd=(0.0, 0.052, 0.0), mat_idx=1)
        _add_rbox_gd(bm_cl, 0.016, 0.004, 0.008, 0.0, pos_gd=(0.0, 0.061, -0.008), mat_idx=2)
        _add_mesh_obj(f"Mi24_CondLever_{tag}", bm_cl, mat=[mat_steel, mat_red, mat_white], parent=ck, loc=tuple(gd_vec_to_bl((-0.325 + lx, -0.042, -0.03))))

    # =========================================================================
    # 5. RIGHT CONSOLE + PARKING BRAKE
    # =========================================================================
    xf_r = anchor_xfs["Right"]
    right_circles = [(-0.082, 0.385, 0.0235), (-0.028, 0.385, 0.0205), (-0.080, 0.162, 0.0225), (0.058, 0.390, 0.0245)]
    right_rects = [(rx, -0.034, 0.040, 0.020) for rx in (-0.088, -0.044, 0.0, 0.044, 0.088)]

    bm_right = bmesh.new()
    bm_right_gl = bmesh.new()
    right_subplates = [
        (-0.114,  0.460, 0.110, 0.215, 0.0050),
        (-0.114,  0.235, 0.110, 0.215, 0.0050),
        ( 0.004,  0.460, 0.110, 0.240, 0.0045),
        ( 0.004,  0.210, 0.110, 0.190, 0.0055),
        (-0.114,  0.010, 0.228, 0.310, 0.0050),
        (-0.114, -0.310, 0.228, 0.150, 0.0045),
    ]
    _add_stepped_faceplate_with_cutouts(
        bm_right, 0.24, 0.96, "right", right_subplates,
        circles=right_circles, rects=right_rects, thickness=0.003,
        mat_panel=0, mat_bevel=2, mat_steel=3, xf_parent=xf_r,
    )
    _add_rbox_gd(bm_right, 0.238, 0.968, 0.148, 0.010, pos_gd=(0.0, 0.0, -0.078), mat_idx=1, xf_parent=xf_r)
    for ry in (0.240, 0.014, -0.306):
        _add_rbox_gd(bm_right, 0.230, 0.008, 0.004, 0.001, pos_gd=(0.0, ry, 0.0020), mat_idx=1, xf_parent=xf_r)
    _add_rbox_gd(bm_right, 0.008, 0.44, 0.004, 0.001, pos_gd=(0.002, 0.24, 0.0020), mat_idx=1, xf_parent=xf_r)

    for gid, gx, gy, gr, gz in (("mVolt", -0.082, 0.385, 0.024, 0.0050), ("mAmp", -0.028, 0.385, 0.021, 0.0050), ("mAcVolt", -0.080, 0.162, 0.023, 0.0050), ("mMgb", 0.058, 0.390, 0.025, 0.0045)):
        _add_gauge_bezel_gd(bm_right, bm_right_gl, gx, gy, gr, gid, xf_r, mat_dark=2, mat_steel=3, z_off=gz)

    _add_azs_grid_static(bm_right, 0.058, 0.285, 4, 3, 0.022, 0.028, xf_r, 3, 6, 2, z_off=0.0045)
    _add_azs_grid_static(bm_right, 0.076, -0.380, 2, 2, 0.028, 0.038, xf_r, 3, 6, 2, z_off=0.0045)
    # Signal flare buttons 1-4
    for k in range(4):
        fx = -0.078 + k * 0.034
        _add_cyl_gd(bm_right, 0.009, 0.010, 0.006, 12, pos_gd=(fx, -0.355, 0.0075), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=2, xf_parent=xf_r)
        _add_cyl_gd(bm_right, 0.0065, 0.007, 0.008, 12, pos_gd=(fx, -0.355, 0.0115), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=3, xf_parent=xf_r)

    # AUTOPUSK bezel + separate Mi24_Lamp_Autopusk
    _add_cyl_gd(bm_right, 0.0115, 0.0125, 0.006, 16, pos_gd=(-0.058, -0.254, 0.0080), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=3, xf_parent=xf_r)
    bm_ap = bmesh.new()
    _add_sphere_gd(bm_ap, 0.0085, 12, 8, mat_idx=0)
    _add_mesh_obj("Mi24_Lamp_Autopusk", bm_ap, mat=mat_btn_g, parent=ck, loc=tuple((xf_r @ gd_vec_to_bl((-0.058, -0.254, 0.0105)))))

    # Decorative rotaries & toggles
    for rx, ry, rr, wcap, rz in ((-0.028, 0.162, 0.016, False, 0.0050), (0.080, 0.145, 0.013, False, 0.0055), (0.080, 0.095, 0.013, False, 0.0055), (0.082, 0.048, 0.011, False, 0.0055), (-0.006, -0.258, 0.013, True, 0.0050), (0.036, -0.258, 0.013, True, 0.0050)):
        _add_rotary_static(bm_right, (rx, ry, 0.001 + rz), rr, 0.25, True, wcap, xf_r, 2, 3, 6)
    for tx, ty, grd, tz in ((-0.058, 0.295, False, 0.0050), (-0.024, 0.295, False, 0.0050), (-0.024, 0.070, False, 0.0050), (0.032, 0.048, False, 0.0055), (-0.088, -0.100, False, 0.0050), (-0.044, -0.100, False, 0.0050), (0.0, -0.100, False, 0.0050), (0.044, -0.100, False, 0.0050), (0.088, -0.100, False, 0.0050), (0.044, -0.178, False, 0.0050), (0.088, -0.178, True, 0.0050)):
        _add_toggle_hardware(bm_right, (tx, ty, 0.001 + tz), 0.78, grd, xf_r, 2, 3, 4, 5, include_lever_static=True, pose_x=0.5, mat_tip=6)

    # Interactive switches on right console (positioned in ck space!)
    right_sw_specs = [
        ("batt",    -0.092,  0.295, 0.80, mat_yellow, 0.0050),
        ("mgenL",   -0.092,  0.070, 0.80, mat_yellow, 0.0050),
        ("mgenR",   -0.058,  0.070, 0.80, mat_yellow, 0.0050),
        ("dome",     0.026,  0.125, 0.82, mat_white,  0.0055),
        ("nav",     -0.088, -0.178, 0.84, mat_white,  0.0050),
        ("mbeacon", -0.044, -0.178, 0.84, mat_red,    0.0050),
        ("ldg",      0.000, -0.178, 0.84, mat_white,  0.0050),
    ]
    for cid, sx, sy, sc, tmat, tz in right_sw_specs:
        _add_toggle_hardware(bm_right, (sx, sy, 0.001 + tz), sc, False, xf_r, 2, 3, 4, 5, include_lever_static=False)
        sw_obj = _create_toggle_lever_obj(f"Mi24_Sw_{cid}", (sx, sy, 0.001 + tz), sc, tmat, ck, mat_steel)
        m_loc = xf_r @ Matrix.Translation(sw_obj.location) @ sw_obj.rotation_euler.to_matrix().to_4x4()
        sw_obj.location = m_loc.translation
        sw_obj.rotation_euler = m_loc.to_euler('XYZ')

    # Clipped emergency checklist placard tucked onto forward right console edge (lived-in clutter!)
    xf_clip = xf_r @ gd_yxz_to_bl_mat4((-0.02, 0.445, 0.012), (-0.18, 0.08, 0.22))
    _add_faceplate_with_cutouts(bm_right, 0.115, 0.032, "placard_ej", thickness=0.0025, mat_idx=0, xf_parent=xf_clip)
    _add_rbox_gd(bm_right, 0.018, 0.010, 0.005, 0.001, pos_gd=(-0.035, 0.012, 0.002), mat_idx=3, xf_parent=xf_clip)

    # Parking Brake Lip + Animated Mi24_ParkBrakeLever
    xf_pb = gd_yxz_to_bl_mat4((0.275, -0.020, -0.575))
    _add_rbox_gd(bm_right, 0.052, 0.050, 0.068, 0.008, pos_gd=(0.008, -0.018, 0.0), mat_idx=1, xf_parent=xf_pb)
    _add_rbox_gd(bm_right, 0.010, 0.005, 0.054, 0.0, pos_gd=(0.0, 0.008, 0.0), mat_idx=2, xf_parent=xf_pb)
    bm_pbl = bmesh.new()
    _add_cyl_gd(bm_pbl, 0.0046, 0.0048, 0.046, 10, pos_gd=(0.0, 0.023, 0.0), mat_idx=0)
    _add_sphere_gd(bm_pbl, 0.0105, 12, 8, pos_gd=(0.0, 0.048, 0.0), mat_idx=1)
    _add_mesh_obj("Mi24_ParkBrakeLever", bm_pbl, mat=[mat_steel, mat_red], parent=ck, loc=tuple(gd_vec_to_bl((0.275, -0.014, -0.575))))

    right_obj = _add_mesh_obj("Mi24_RightConsole", bm_right, mat=[mat_panels, mat_struct, mat_dark, mat_steel, mat_yellow, mat_red, mat_white], parent=ck)
    _add_mesh_obj("Mi24_GaugeGlass_Right", bm_right_gl, mat=mat_gglass, parent=ck)
    struct_uv_jobs.append((right_obj, 1, "teal"))
    panel_objs.append(right_obj)

    # =========================================================================
    # 6. OVERHEAD CONSOLE, ROTOR BRAKE, DOME LIGHT FIXTURE & SUN VISOR
    # =========================================================================
    xf_oh = anchor_xfs["Overhead"]
    bm_oh = bmesh.new()
    oh_subplates = [
        (-0.214, 0.058, 0.275, 0.116, 0.0050),
        ( 0.066, 0.058, 0.066, 0.116, 0.0055),
        ( 0.138, 0.058, 0.076, 0.116, 0.0045),
    ]
    _add_stepped_faceplate_with_cutouts(
        bm_oh, 0.46, 0.15, "overhead", oh_subplates,
        rects=[(0.170, -0.008, 0.016, 0.086)], thickness=0.003,
        mat_panel=0, mat_bevel=2, mat_steel=3, xf_parent=xf_oh,
    )
    _add_rbox_gd(bm_oh, 0.482, 0.172, 0.028, 0.008, pos_gd=(0.0, 0.0, -0.016), mat_idx=1, xf_parent=xf_oh)
    _add_azs_grid_static(bm_oh, 0.090, -0.006, 2, 2, 0.034, 0.036, xf_oh, 3, 6, 2, z_off=0.0055)
    for tx in (-0.105, -0.045, 0.015):
        _add_toggle_hardware(bm_oh, (tx, -0.008, 0.0070), 0.84, False, xf_oh, 2, 3, 4, 5, include_lever_static=True, pose_x=0.5, mat_tip=6)
    _add_toggle_hardware(bm_oh, (-0.165, -0.008, 0.0070), 0.88, False, xf_oh, 2, 3, 4, 5, include_lever_static=False)
    sw_hyd = _create_toggle_lever_obj("Mi24_Sw_mhyd", (-0.165, -0.008, 0.0070), 0.88, mat_yellow, ck, mat_steel)
    m_hyd = xf_oh @ Matrix.Translation(sw_hyd.location) @ sw_hyd.rotation_euler.to_matrix().to_4x4()
    sw_hyd.location = m_hyd.translation
    sw_hyd.rotation_euler = m_hyd.to_euler('XYZ')

    # Overhead Dome Fixture body (separate Mi24_DomeLens)
    xf_df = gd_yxz_to_bl_mat4((0.0, 0.76, -0.08))
    _add_cyl_gd(bm_oh, 0.036, 0.042, 0.024, 16, mat_idx=2, xf_parent=xf_df)
    _add_torus_gd(bm_oh, 0.035, 0.003, 16, 6, pos_gd=(0, -0.012, 0), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=3, xf_parent=xf_df)
    oh_obj = _add_mesh_obj("Mi24_OverheadConsole", bm_oh, mat=[mat_panels, mat_struct, mat_dark, mat_steel, mat_yellow, mat_red, mat_white], parent=ck)
    struct_uv_jobs.append((oh_obj, 1, "teal"))
    panel_objs.append(oh_obj)

    bm_dlens = bmesh.new()
    _add_sphere_gd(bm_dlens, 0.028, 14, 8, pos_gd=(0.0, -0.012, 0.0), mat_idx=0)
    _add_mesh_obj("Mi24_DomeLens", bm_dlens, mat=mat_btn_r, parent=ck, loc=tuple(gd_vec_to_bl((0.0, 0.76, -0.08))))

    # Animated Mi24_RotorBrakeLever
    bm_rb = bmesh.new()
    _add_cyl_gd(bm_rb, 0.0048, 0.0052, 0.058, 10, pos_gd=(0.0, 0.0, 0.028), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=0)
    _add_rbox_gd(bm_rb, 0.022, 0.036, 0.018, 0.005, pos_gd=(0.0, 0.0, 0.060), mat_idx=1)
    xf_rb = xf_oh @ gd_yxz_to_bl_mat4((0.170, -0.008, 0.0085))
    _add_mesh_obj("Mi24_RotorBrakeLever", bm_rb, mat=[mat_steel, mat_red], parent=ck, loc=tuple(xf_rb.translation), rot=tuple(xf_rb.to_euler('XYZ')))

    # Green-tinted Sun Visor
    bm_vis = bmesh.new()
    _add_rbox_gd(bm_vis, 0.32, 0.082, 0.004, 0.001, mat_idx=0)
    _add_mesh_obj("Mi24_SunVisor", bm_vis, mat=mat_visor, parent=ck, loc=tuple(gd_vec_to_bl((0.0, 0.72, -0.36))), rot=tuple(gd_yxz_to_bl_rot(0.75, 0.0, 0.0)))

    # =========================================================================
    # 7. FLIGHT CONTROLS (CYCLIC, COLLECTIVE + TWIST GRIP, PEDALS) & CHAIR/PARTITION
    # =========================================================================
    # Cyclic Stick (origin at ck (0.0, -0.22, -0.28))
    bm_cyc = bmesh.new()
    _add_cyl_gd(bm_cyc, 0.032, 0.056, 0.09, 14, pos_gd=(0.0, 0.025, 0.0), mat_idx=0)
    _add_torus_gd(bm_cyc, 0.056, 0.004, 16, 6, pos_gd=(0.0, 0.002, 0.0), mat_idx=1)
    _add_cyl_gd(bm_cyc, 0.015, 0.019, 0.38, 12, pos_gd=(0.0, 0.20, 0.0), mat_idx=2)
    _add_rbox_gd(bm_cyc, 0.044, 0.12, 0.052, 0.015, pos_gd=(0.0, 0.41, 0.0), mat_idx=2)
    _add_cyl_gd(bm_cyc, 0.011, 0.013, 0.018, 10, pos_gd=(0.0, 0.460, 0.018), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=2)
    _add_cyl_gd(bm_cyc, 0.007, 0.007, 0.004, 10, pos_gd=(0.0, 0.460, 0.027), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=1)
    _add_sphere_gd(bm_cyc, 0.0075, 8, 6, pos_gd=(0.016, 0.448, 0.018), mat_idx=3)
    _add_sphere_gd(bm_cyc, 0.006, 8, 6, pos_gd=(-0.015, 0.445, 0.016), mat_idx=4)
    cyc_obj = _add_mesh_obj("Mi24_CyclicPivot", bm_cyc, mat=[mat_struct, mat_steel, mat_dark, mat_red, mat_yellow], parent=ck, loc=tuple(gd_vec_to_bl((0.0, -0.22, -0.28))))
    struct_uv_jobs.append((cyc_obj, 0, "vinyl"))

    # Collective + Twist Grip (origin at ck (-0.22, -0.12, 0.02))
    bm_col = bmesh.new()
    _add_cyl_gd(bm_col, 0.030, 0.036, 0.045, 12, pos_gd=(0.0, -0.012, 0.0), mat_idx=0)
    _add_cyl_gd(bm_col, 0.013, 0.017, 0.44, 12, pos_gd=(0.0, 0.0, -0.22), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=1)
    _add_cyl_gd(bm_col, 0.022, 0.022, 0.018, 14, pos_gd=(0.0, 0.0, -0.39), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=2)
    col_obj = _add_mesh_obj("Mi24_CollectivePivot", bm_col, mat=[mat_struct, mat_dark, mat_steel], parent=ck, loc=tuple(gd_vec_to_bl((-0.22, -0.12, 0.02))))
    struct_uv_jobs.append((col_obj, 0, "vinyl"))

    bm_grip = bmesh.new()
    _add_cyl_gd(bm_grip, 0.022, 0.022, 0.11, 16, rot_gd=(math.pi * 0.5, 0, 0), mat_idx=0)
    for k in range(4):
        _add_torus_gd(bm_grip, 0.0225, 0.0024, 16, 4, pos_gd=(0.0, 0.0, -0.042 + k * 0.026), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=0)
    _add_rbox_gd(bm_grip, 0.054, 0.044, 0.062, 0.010, pos_gd=(0.0, 0.020, -0.076), mat_idx=0)
    _add_cyl_gd(bm_grip, 0.005, 0.005, 0.014, 8, pos_gd=(0.015, 0.043, -0.074), mat_idx=1)
    _add_sphere_gd(bm_grip, 0.006, 8, 6, pos_gd=(-0.014, 0.043, -0.076), mat_idx=2)
    _add_mesh_obj("Mi24_TwistGripPivot", bm_grip, mat=[mat_dark, mat_steel, mat_red], parent=col_obj, loc=tuple(gd_vec_to_bl((0.0, 0.0, -0.45))))

    # Rudder Pedals (ck (±0.12, -0.14, -0.59))
    for tag, px in (("L", -0.12), ("R", 0.12)):
        bm_ped = bmesh.new()
        _add_rbox_gd(bm_ped, 0.080, 0.118, 0.020, 0.006, mat_idx=0)
        for tk in range(4):
            _add_rbox_gd(bm_ped, 0.064, 0.011, 0.005, 0.001, pos_gd=(0.0, -0.036 + tk * 0.024, 0.011), mat_idx=1)
        _add_cyl_gd(bm_ped, 0.010, 0.010, 0.13, 8, pos_gd=(0.0, -0.06, 0.03), mat_idx=1)
        _add_mesh_obj(f"Mi24_Pedal_{tag}", bm_ped, mat=[mat_dark, mat_steel], parent=ck, loc=tuple(gd_vec_to_bl((px, -0.14, -0.59))), rot=tuple(gd_yxz_to_bl_rot(-0.48, 0.0, 0.0)))

    # Sculpted KM-1 Armored Pilot Chair (Mi24_ArmoredChair_Pilot — NEVER "seat"!)
    # Pilot seat model space: (0.0, floor_y + 0.01, -3.22) -> ck (0.0, -0.31, +0.23)
    bm_chair = bmesh.new()
    xf_chp = gd_yxz_to_bl_mat4((0.0, -0.31, 0.23))
    _add_rbox_gd(bm_chair, 0.45, 0.08, 0.44, 0.020, pos_gd=(0.0, 0.08, 0.0), mat_idx=0, xf_parent=xf_chp)
    _add_rbox_gd(bm_chair, 0.44, 0.60, 0.09, 0.024, pos_gd=(0.0, 0.40, 0.18), rot_gd=(-0.14, 0.0, 0.0), mat_idx=0, xf_parent=xf_chp)
    _add_rbox_gd(bm_chair, 0.28, 0.22, 0.09, 0.022, pos_gd=(0.0, 0.78, 0.24), rot_gd=(-0.08, 0.0, 0.0), mat_idx=0, xf_parent=xf_chp)
    for sd in (-1.0, 1.0):
        _add_rbox_gd(bm_chair, 0.04, 0.50, 0.36, 0.012, pos_gd=(sd * 0.23, 0.36, 0.08), mat_idx=1, xf_parent=xf_chp)
        _add_rbox_gd(bm_chair, 0.04, 0.18, 0.14, 0.010, pos_gd=(sd * 0.16, 0.78, 0.18), mat_idx=1, xf_parent=xf_chp)
    chair_obj = _add_mesh_obj("Mi24_ArmoredChair_Pilot", bm_chair, mat=[mat_struct, mat_struct], parent=ck)
    struct_uv_jobs.extend([(chair_obj, 0, "vinyl"), (chair_obj, 1, "bow")])

    # Rear Aft Partition (NEVER "bulkhead"!) at ck z = +0.61 (model z = -2.84)
    bm_part = bmesh.new()
    bh_z, bh_w, bh_bot, bh_top = 0.61, 1.06, -0.53, 0.73  # relative to ck (y_model=2.41 -> 1.88..3.14)
    h_low = (bh_top - bh_bot) * 0.72
    h_top = (bh_top - bh_bot) * 0.30
    _add_rbox_gd(bm_part, bh_w, h_low, 0.07, 0.018, pos_gd=(0.0, bh_bot + h_low * 0.5, bh_z), mat_idx=1)
    _add_rbox_gd(bm_part, bh_w * 0.84, h_top, 0.07, 0.018, pos_gd=(0.0, bh_top - h_top * 0.5, bh_z), mat_idx=2)
    _add_rbox_gd(bm_part, bh_w * 0.76, 0.042, 0.63, 0.012, pos_gd=(0.0, bh_top - 0.01, bh_z - 0.28), mat_idx=2)
    for sd in (-1.0, 1.0):
        _add_rbox_gd(bm_part, 0.024, 0.16, 0.72, 0.008, pos_gd=(sd * 0.556, 0.045, 0.25), mat_idx=2)
        _add_tube_gd(bm_part, [(sd * 0.41, -0.18, bh_z - 0.05), (sd * 0.41, 0.26, bh_z - 0.05), (sd * 0.35, 0.59, bh_z - 0.05)], 0.008, 8, mat_idx=3)
    # Avionics rack + fire extinguisher + first-aid kit + placard on aft partition
    face_z = bh_z - 0.045
    _add_rbox_gd(bm_part, 0.26, 0.38, 0.10, 0.012, pos_gd=(-0.33, 0.24, face_z - 0.045), mat_idx=3)
    _add_cyl_gd(bm_part, 0.052, 0.052, 0.28, 14, pos_gd=(0.36, 0.02, face_z - 0.038), mat_idx=4)
    _add_rbox_gd(bm_part, 0.18, 0.12, 0.055, 0.008, pos_gd=(-0.33, -0.10, face_z - 0.028), mat_idx=5)
    xf_rp = gd_yxz_to_bl_mat4((0.0, bh_top - 0.14, face_z - 0.008), (0.0, math.pi, 0.0))
    _add_faceplate_with_cutouts(bm_part, 0.26, 0.038, "placard_rear", thickness=0.004, mat_idx=0, xf_parent=xf_rp)
    part_obj = _add_mesh_obj("Mi24_AftPartition", bm_part, mat=[mat_panels, mat_struct, mat_struct, mat_dark, mat_red, mat_white], parent=ck)
    struct_uv_jobs.extend([(part_obj, 1, "quilt"), (part_obj, 2, "bow")])
    panel_objs.append(part_obj)

    # =========================================================================
    # 8. ORIENTED PER-SEGMENT Mi24ArmoredBow (test_mi24_cockpit.gd §5b!)
    # =========================================================================
    # Placed at top-level `Mi24ArmoredBow` in Blender (model space in Godot!)
    # Zero sphere rivets in Blender (M2 mi24_cockpit.gd mounts >=20 4mm SphereMesh rivets).
    bow_root = H.make_empty("Mi24ArmoredBow")

    def _add_oriented_bow_segment(name: str, p0_gd: Vector, p1_gd: Vector, thick_rad: float, thick_z: float, mat, bevel_f: float = 0.22) -> bpy.types.Object | None:
        mid_gd = (p0_gd + p1_gd) * 0.5
        d_gd = p1_gd - p0_gd
        L = d_gd.length
        if L < 1e-4:
            return None
        u_gd = d_gd / L
        ref_z = Vector((0.0, 0.0, 1.0))
        norm_in = ref_z.cross(u_gd)
        if norm_in.length < 1e-4:
            norm_in = Vector((0.0, 1.0, 0.0)).cross(u_gd)
        norm_in.normalize()
        side_z = u_gd.cross(norm_in).normalized()
        # Godot basis columns: (u_gd, norm_in, side_z) -> Blender basis C^T @ B_gd @ C
        b_gd = Matrix((u_gd, norm_in, side_z)).transposed()
        b_bl = _C_GD_TO_BL @ b_gd @ _C_BL_TO_GD

        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        # Local size in Godot: (L + 0.012, thick_rad, thick_z) -> Blender (L + 0.012, thick_z, thick_rad)
        bmesh.ops.scale(bm, vec=(L + 0.012, thick_z, thick_rad), verts=bm.verts)
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=min(thick_rad, thick_z) * bevel_f, segments=2, affect='EDGES', clamp_overlap=True)
        obj = _add_mesh_obj(name, bm, mat=mat, parent=bow_root, loc=tuple(gd_vec_to_bl(mid_gd)), rot=tuple(b_bl.to_euler('XYZ')))
        return obj

    z_main = -3.96
    half_pts = [
        Vector((0.000, 3.095, z_main)),
        Vector((0.325, 3.058, z_main)),
        Vector((0.495, 2.815, z_main)),
        Vector((0.525, 2.385, z_main)),
    ]
    arch_pts = [Vector((-p.x, p.y, p.z)) for p in reversed(half_pts[1:])] + half_pts
    for i in range(len(arch_pts) - 1):
        a, b = arch_pts[i], arch_pts[i + 1]
        seg = _add_oriented_bow_segment(f"Mi24_BowSeg_{i}", a, b, 0.052, 0.064, mat_struct)
        if seg:
            struct_uv_jobs.append((seg, 0, "bow"))
        inset_a = a.lerp(Vector((0.0, 2.385, z_main)), 0.05) + Vector((0.0, 0.0, -0.026))
        inset_b = b.lerp(Vector((0.0, 2.385, z_main)), 0.05) + Vector((0.0, 0.0, -0.026))
        _add_oriented_bow_segment(f"Mi24_BowSeal_{i}", inset_a, inset_b, 0.016, 0.014, mat_dark, bevel_f=0.15)

    # Clean beveled top-apex gusset collar closing the V-notch seam between Mi24_BowSeg_2 & Mi24_BowSeg_3 (strictly y >= 3.04)
    bm_apex = bmesh.new()
    bmesh.ops.create_cube(bm_apex, size=1.0)
    bmesh.ops.scale(bm_apex, vec=(0.068, 0.066, 0.054), verts=bm_apex.verts)
    bmesh.ops.bevel(bm_apex, geom=bm_apex.edges[:], offset=0.011, segments=2, affect='EDGES', clamp_overlap=True)
    apex_obj = _add_mesh_obj("Mi24_BowApexCap", bm_apex, mat=mat_struct, parent=bow_root, loc=tuple(gd_vec_to_bl((0.0, 3.096, z_main))))
    struct_uv_jobs.append((apex_obj, 0, "bow"))

    # Grab handles on upper-left & upper-right bow
    for tag, sd in (("L", -1.0), ("R", 1.0)):
        bm_gr = bmesh.new()
        g0 = Vector((sd * 0.34, 3.00, z_main + 0.036))
        g1 = Vector((sd * 0.45, 2.86, z_main + 0.036))
        _add_tube_gd(bm_gr, [g0, g1], 0.0085, 8, mat_idx=0)
        _add_tube_gd(bm_gr, [g0, g0 + Vector((0, 0, -0.030))], 0.0065, 8, mat_idx=1)
        _add_tube_gd(bm_gr, [g1, g1 + Vector((0, 0, -0.030))], 0.0065, 8, mat_idx=1)
        _add_mesh_obj(f"Mi24_BowGrab_{tag}", bm_gr, mat=[mat_dark, mat_steel], parent=bow_root)

    # Aft interior arch at z = -3.52
    z_aft = -3.52
    aft_half = [
        Vector((0.000, 3.192, z_aft)),
        Vector((0.340, 3.182, z_aft)),
        Vector((0.525, 2.905, z_aft)),
        Vector((0.545, 2.409, z_aft)),
    ]
    aft_pts = [Vector((-p.x, p.y, p.z)) for p in reversed(aft_half[1:])] + aft_half
    for i in range(len(aft_pts) - 1):
        seg = _add_oriented_bow_segment(f"Mi24_BowAftSeg_{i}", aft_pts[i], aft_pts[i + 1], 0.036, 0.042, mat_struct)
        if seg:
            struct_uv_jobs.append((seg, 0, "bow"))

    # Lower windshield crossbar (tightly oriented box at model (0, 2.75, -4.28), rot.x = 0.25)
    bm_cb = bmesh.new()
    bmesh.ops.create_cube(bm_cb, size=1.0)
    bmesh.ops.scale(bm_cb, vec=(0.94, 0.058, 0.044), verts=bm_cb.verts)
    bmesh.ops.bevel(bm_cb, geom=bm_cb.edges[:], offset=0.010, segments=2, affect='EDGES', clamp_overlap=True)
    cb_obj = _add_mesh_obj("Mi24_BowCrossbar", bm_cb, mat=mat_struct, parent=bow_root, loc=tuple(gd_vec_to_bl((0.0, 2.75, -4.28))), rot=tuple(gd_yxz_to_bl_rot(0.25, 0.0, 0.0)))
    struct_uv_jobs.append((cb_obj, 0, "bow"))

    # A-Pillars & longitudinal canopy sill/crown rails
    for tag, sd in (("L", -1.0), ("R", 1.0)):
        specs = [
            (f"Mi24_BowAPillar_{tag}", Vector((sd * 0.46, 2.75, -4.28)), Vector((sd * 0.495, 2.815, z_main)), 0.038, 0.044),
            (f"Mi24_BowSillFwd_{tag}", Vector((sd * 0.48, 2.36, -4.28)), Vector((sd * 0.525, 2.385, z_main)), 0.036, 0.040),
            (f"Mi24_BowRailCrown_{tag}", Vector((sd * 0.325, 3.058, z_main)), Vector((sd * aft_half[1].x, aft_half[1].y, z_aft)), 0.034, 0.038),
            (f"Mi24_BowRailShld_{tag}", Vector((sd * 0.495, 2.815, z_main)), Vector((sd * aft_half[2].x, aft_half[2].y, z_aft)), 0.034, 0.038),
            (f"Mi24_BowRailAft_{tag}", Vector((sd * aft_half[2].x, aft_half[2].y, z_aft)), Vector((sd * 0.525, 2.86, -2.84)), 0.034, 0.038),
            (f"Mi24_BowRailSill_{tag}", Vector((sd * 0.525, 2.385, z_main)), Vector((sd * 0.545, 2.40, -2.84)), 0.036, 0.042),
        ]
        for rname, p0, p1, tw, td in specs:
            seg = _add_oriented_bow_segment(rname, p0, p1, tw, td, mat_struct)
            if seg:
                struct_uv_jobs.append((seg, 0, "bow"))

    # =========================================================================
    # 9. PACK NON-OVERLAPPING UVs ON ALL Mi24_CockpitStruct MESHES FOR CYCLES AO
    # =========================================================================
    if extra_struct_uv_jobs:
        struct_uv_jobs.extend(extra_struct_uv_jobs)
    by_region: dict[str, list[tuple[bpy.types.Object, int]]] = {}
    for obj, mat_idx, rkey in struct_uv_jobs:
        by_region.setdefault(rkey, []).append((obj, mat_idx))

    struct_objs = []
    seen_objs = set()
    for rkey, items in by_region.items():
        base_rect = T.STRUCT_REGIONS[rkey]
        rects = B.allocate_grid_rects(base_rect, len(items), margin=0.008)
        for (obj, mat_idx), rect in zip(items, rects):
            B.pack_islands_into_rect(
                obj, rect[0], rect[1], rect[2], rect[3],
                angle_limit_deg=66.0, island_margin=0.015,
                face_filter=lambda f, mi=mat_idx: f.material_index == mi,
            )
            if obj.name not in seen_objs:
                seen_objs.add(obj.name)
                struct_objs.append(obj)

    return {
        "cockpit_root": ck,
        "bow_root": bow_root,
        "struct_objs": struct_objs,
        "panel_objs": panel_objs,
    }
