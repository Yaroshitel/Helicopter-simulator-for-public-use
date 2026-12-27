"""Builds the Bell AH-1W SuperCobra (USMC HMLA-167) exterior in Blender 4.2 LTS.

Features:
  - Razor-slim (~0.99m wide) flat-sided multi-chine armored tandem gunship hull
  - True Blender BOOLEAN (solver='EXACT') flat-pane stepped tandem canopy cutouts
    (Pilot front windscreen, Pilot side panes, Pilot quarter panes, CPG skylight roof,
     CPG windscreen, CPG side/quarter panes)
  - Opaque inward-facing AH1_InteriorHull (-0.026m shell, CULL_BACK) + textured
    AH1_FrameJambs + double-walled AH1_CanopyGlass + chiseled AH1_CanopyMullions
  - Non-overlapping lightmap-packed UVs on AH1_MainHull for safe Cycles AO baking
  - M65/NTS EO nose turret + under-chin A/A49E-7 M197 3-barrel 20mm Gatling turret
  - Twin GE T700 nacelles (HMLA-167 red/black squadron check) + upturned IR exhaust ducts
    + AN/ALQ-144 IR jammer + swept stub wings (M261 19-tube Hydra + quad Hellfire/TOW)
  - Tapered tailboom ('MARINES' lettering) + driveshaft spine + M130 chaff + HStab +
    swept vertical fin + WSPS wire cutters + compact low skids at Z = 0.0
  - 2-blade wide-chord main rotor (HUB Z = 3.60) & starboard (+X) 2-blade tail rotor
    (TRP = (+0.32, -8.35, 3.50))
"""

from __future__ import annotations

import math
import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

import heli_lib as H
import heli_weathered_tex as W


# Unified faceted fuselage + stepped tandem canopy stations (y_bl, half-profile [(x, z), ...])
# Max outer width ~0.99m (half-width <= 0.50m). Every station has 7 half-points (12-point ring).
HULL_STATIONS = [
    (-2.40, [(0.0, 2.38), (0.20, 2.36), (0.30, 2.10), (0.34, 1.92), (0.32, 1.56), (0.22, 1.40), (0.0, 1.38)]),
    (-1.35, [(0.0, 2.66), (0.32, 2.64), (0.44, 2.24), (0.48, 2.02), (0.46, 1.18), (0.34, 0.98), (0.0, 0.96)]),
    ( 0.05, [(0.0, 2.78), (0.34, 2.76), (0.46, 2.30), (0.50, 2.08), (0.48, 1.08), (0.36, 0.90), (0.0, 0.88)]),
    ( 0.85, [(0.0, 2.82), (0.34, 2.80), (0.46, 2.16), (0.49, 1.98), (0.47, 1.08), (0.35, 0.90), (0.0, 0.88)]),
    ( 2.15, [(0.0, 2.76), (0.34, 2.74), (0.45, 2.08), (0.48, 1.88), (0.47, 1.08), (0.35, 0.90), (0.0, 0.88)]),
    ( 2.62, [(0.0, 2.24), (0.31, 2.22), (0.44, 1.92), (0.47, 1.76), (0.45, 1.10), (0.34, 0.92), (0.0, 0.90)]),
    ( 3.68, [(0.0, 2.18), (0.28, 2.16), (0.40, 1.78), (0.43, 1.60), (0.40, 1.14), (0.30, 0.98), (0.0, 0.96)]),
    ( 4.32, [(0.0, 1.84), (0.24, 1.82), (0.34, 1.62), (0.36, 1.50), (0.34, 1.18), (0.25, 1.06), (0.0, 1.04)]),
    ( 4.58, [(0.0, 1.58), (0.18, 1.56), (0.28, 1.48), (0.32, 1.38), (0.30, 1.22), (0.22, 1.12), (0.0, 1.10)]),
    ( 4.92, [(0.0, 1.48), (0.14, 1.46), (0.20, 1.40), (0.22, 1.32), (0.20, 1.24), (0.14, 1.18), (0.0, 1.16)]),
]


def _bm_merge(dst: bmesh.types.BMesh, src: bmesh.types.BMesh, mat_idx: int = 0) -> None:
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


def _bm_add_box(bm: bmesh.types.BMesh, sx: float, sy: float, sz: float, loc=(0, 0, 0), rot=(0, 0, 0), bevel: float = 0.0, mat_idx: int = 0) -> None:
    tmp = bmesh.new()
    bmesh.ops.create_cube(tmp, size=1.0)
    bmesh.ops.scale(tmp, vec=(sx, sy, sz), verts=tmp.verts)
    if bevel > 0.0:
        bmesh.ops.bevel(tmp, geom=tmp.edges[:], offset=bevel, segments=2, affect='EDGES', clamp_overlap=True)
    xf = Matrix.Translation(Vector(loc)) @ Euler(rot, 'XYZ').to_matrix().to_4x4()
    bmesh.ops.transform(tmp, matrix=xf, verts=tmp.verts)
    _bm_merge(bm, tmp, mat_idx=mat_idx)


def _bm_add_cyl(bm: bmesh.types.BMesh, r_top: float, r_bot: float, length: float, segs: int = 16, loc=(0, 0, 0), rot=(0, 0, 0), cap: bool = True, bevel_ends: float = 0.0, mat_idx: int = 0) -> None:
    tmp = bmesh.new()
    bmesh.ops.create_cone(tmp, cap_ends=cap, cap_tris=False, segments=segs, radius1=r_bot, radius2=r_top, depth=length)
    if bevel_ends > 0.0 and cap:
        tmp.edges.ensure_lookup_table()
        cap_edges = [e for e in tmp.edges if len(e.link_faces) == 2 and any(abs(f.normal.z) > 0.8 for f in e.link_faces)]
        if cap_edges:
            bmesh.ops.bevel(tmp, geom=cap_edges, offset=bevel_ends, segments=1, affect='EDGES', clamp_overlap=True)
    xf = Matrix.Translation(Vector(loc)) @ Euler(rot, 'XYZ').to_matrix().to_4x4()
    bmesh.ops.transform(tmp, matrix=xf, verts=tmp.verts)
    _bm_merge(bm, tmp, mat_idx=mat_idx)


def _bm_add_wedge(bm: bmesh.types.BMesh, sx: float, sy: float, sz: float, taper_x: float = 1.0, taper_z: float = 1.0, loc=(0, 0, 0), rot=(0, 0, 0), bevel: float = 0.0, mat_idx: int = 0) -> None:
    tmp = bmesh.new()
    bmesh.ops.create_cube(tmp, size=1.0)
    for v in tmp.verts:
        if v.co.y > 0:
            v.co.x *= sx * taper_x
            v.co.z *= sz * taper_z
        else:
            v.co.x *= sx
            v.co.z *= sz
        v.co.y *= sy
    if bevel > 0.0:
        bmesh.ops.bevel(tmp, geom=tmp.edges[:], offset=bevel, segments=1, affect='EDGES', clamp_overlap=True)
    xf = Matrix.Translation(Vector(loc)) @ Euler(rot, 'XYZ').to_matrix().to_4x4()
    bmesh.ops.transform(tmp, matrix=xf, verts=tmp.verts)
    _bm_merge(bm, tmp, mat_idx=mat_idx)


def _bm_add_tube(bm: bmesh.types.BMesh, points, radius: float, segs: int = 8, cap: bool = True, mat_idx: int = 0) -> None:
    pts = [Vector(p) for p in points]
    if len(pts) < 2:
        return
    tmp = bmesh.new()
    rings = []
    prev_n = Vector((0, 0, 1))
    for i, p in enumerate(pts):
        if i == 0:
            tg = (pts[1] - pts[0]).normalized()
        elif i == len(pts) - 1:
            tg = (pts[-1] - pts[-2]).normalized()
        else:
            tg = (pts[i + 1] - pts[i - 1]).normalized()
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
    if cap:
        tmp.faces.new(list(reversed(rings[0])))
        tmp.faces.new(rings[-1])
    _bm_merge(bm, tmp, mat_idx=mat_idx)


def _bm_add_polyline_beam(bm: bmesh.types.BMesh, points, half_thick: float, mat_idx: int = 0) -> None:
    pts = [Vector(p) for p in points]
    if len(pts) < 2:
        return
    tmp = bmesh.new()
    for i in range(len(pts) - 1):
        p0, p1 = pts[i], pts[i + 1]
        d = p1 - p0
        L = d.length
        if L < 1e-4:
            continue
        tg = d / L
        up = Vector((0, 0, 1)) if abs(tg.z) < 0.9 else Vector((1, 0, 0))
        rx = tg.cross(up).normalized() * half_thick
        rz = rx.cross(tg).normalized() * half_thick
        ext = tg * (half_thick * 0.55)
        a0, a1 = p0 - ext, p1 + ext
        r0 = [tmp.verts.new(a0 + sx * rx + sz * rz) for (sx, sz) in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        r1 = [tmp.verts.new(a1 + sx * rx + sz * rz) for (sx, sz) in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for k in range(4):
            kn = (k + 1) % 4
            tmp.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
        tmp.faces.new(list(reversed(r0)))
        tmp.faces.new(r1)
    _bm_merge(bm, tmp, mat_idx=mat_idx)


def _bm_add_loft_stations(bm: bmesh.types.BMesh, stations, cap_ends: bool = True, bevel_width: float = 0.0, mat_idx: int = 0) -> None:
    ordered = stations if stations[0][0] <= stations[-1][0] else list(reversed(stations))
    n_st = len(ordered)
    rings_pts = []
    for y, hprof in ordered:
        ring = [Vector((x, y, z)) for (x, z) in hprof]
        for (x, z) in reversed(hprof[1:-1]):
            ring.append(Vector((-x, y, z)))
        rings_pts.append(ring)
    n_rad = len(rings_pts[0])
    tmp = bmesh.new()
    v_rings = [[tmp.verts.new(p) for p in ring] for ring in rings_pts]
    for i in range(n_st - 1):
        r0, r1 = v_rings[i], v_rings[i + 1]
        for j in range(n_rad):
            jn = (j + 1) % n_rad
            try:
                tmp.faces.new((r0[j], r1[j], r1[jn], r0[jn]))
            except ValueError:
                pass
    if cap_ends:
        for idx in (0, n_st - 1):
            try:
                verts_cap = list(reversed(v_rings[idx])) if idx == 0 else list(v_rings[idx])
                tmp.faces.new(verts_cap)
            except ValueError:
                pass
    bmesh.ops.remove_doubles(tmp, verts=tmp.verts, dist=0.0003)
    if bevel_width > 0.0:
        tmp.normal_update()
        bevel_edges = [e for e in tmp.edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(18.0)]
        if bevel_edges:
            bmesh.ops.bevel(tmp, geom=bevel_edges, offset=bevel_width, segments=1, affect='EDGES', clamp_overlap=True)
    _bm_merge(bm, tmp, mat_idx=mat_idx)


def _bm_add_airfoil(bm: bmesh.types.BMesh, root_le, root_chord: float, tip_le, tip_chord: float, thickness: float = 0.12, axis: str = 'Z', n_prof: int = 16, mat_idx: int = 0) -> None:
    r_le = Vector(root_le)
    t_le = Vector(tip_le)
    tmp = bmesh.new()

    def naca(x):
        return 5.0 * thickness * (0.2969 * math.sqrt(max(x, 0.0)) - 0.1260 * x - 0.3516 * x**2 + 0.2843 * x**3 - 0.1015 * x**4)

    def make_ring(le, chord):
        ring = []
        for j in range(n_prof):
            ph = j / n_prof * math.tau
            xc = 0.5 * (1.0 + math.cos(ph))
            thick = math.copysign(naca(xc) * chord, math.sin(ph))
            if axis == 'X':
                p = le + Vector((thick, -xc * chord, 0.0))
            else:
                p = le + Vector((0.0, -xc * chord, thick))
            ring.append(tmp.verts.new(p))
        return ring

    r0 = make_ring(r_le, root_chord)
    r1 = make_ring(t_le, tip_chord)
    for j in range(n_prof):
        jn = (j + 1) % n_prof
        tmp.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
    tmp.faces.new(list(reversed(r0)))
    tmp.faces.new(r1)
    _bm_merge(bm, tmp, mat_idx=mat_idx)


def _bm_add_louver(bm: bmesh.types.BMesh, width: float, length: float, depth: float, n_slats: int, loc, rot=(0, 0, 0), mat_frame: int = 0, mat_dark: int = 1) -> None:
    xf = Matrix.Translation(Vector(loc)) @ Euler(rot, 'XYZ').to_matrix().to_4x4()
    tmp = bmesh.new()
    _bm_add_box(tmp, width, length, depth * 0.4, loc=(0, 0, 0), mat_idx=mat_dark)
    _bm_add_box(tmp, width, 0.018, depth, loc=(0, length * 0.5, depth * 0.3), mat_idx=mat_frame)
    _bm_add_box(tmp, width, 0.018, depth, loc=(0, -length * 0.5, depth * 0.3), mat_idx=mat_frame)
    _bm_add_box(tmp, 0.018, length, depth, loc=(-width * 0.5, 0, depth * 0.3), mat_idx=mat_frame)
    _bm_add_box(tmp, 0.018, length, depth, loc=(width * 0.5, 0, depth * 0.3), mat_idx=mat_frame)
    for k in range(n_slats):
        yy = -length * 0.42 + (k / max(1, n_slats - 1)) * (length * 0.84)
        _bm_add_box(tmp, width * 0.92, 0.012, depth * 0.9, loc=(0, yy, depth * 0.32), rot=(0.45, 0, 0), mat_idx=mat_frame)
    bmesh.ops.transform(tmp, matrix=xf, verts=tmp.verts)
    _bm_merge(bm, tmp, mat_idx=mat_frame)


def _bm_to_obj(name: str, bm: bmesh.types.BMesh, mats, parent=None, smooth: bool = True, split_angle: float = 30.0, uv_scale: float = 0.5) -> bpy.types.Object:
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    H.ensure_box_uvs_bmesh(bm, scale=uv_scale)
    if smooth and split_angle > 0.0:
        H._apply_edge_split(bm, split_angle)
    mesh = bpy.data.meshes.new(name)
    if mats is not None:
        if isinstance(mats, (list, tuple)):
            for m in mats:
                mesh.materials.append(m)
        else:
            mesh.materials.append(mats)
    bm.to_mesh(mesh)
    bm.free()
    if len(mesh.polygons) > 0:
        mesh.polygons.foreach_set("use_smooth", [bool(smooth)] * len(mesh.polygons))
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    if parent is not None:
        obj.parent = parent
    return obj


def _make_offset_hull_stations(wall_t: float, floor_pilot: float, floor_cpg: float) -> list:
    """Offsets HULL_STATIONS inward by `wall_t` over the tandem cockpit span y in [0.90, 4.46]."""
    def interp_prof(y_target: float) -> list[tuple[float, float]]:
        pts = HULL_STATIONS
        for i in range(len(pts) - 1):
            y0, p0 = pts[i]
            y1, p1 = pts[i + 1]
            if y0 <= y_target <= y1:
                t = (y_target - y0) / max(y1 - y0, 1e-6)
                return [(p0[k][0] * (1.0 - t) + p1[k][0] * t, p0[k][1] * (1.0 - t) + p1[k][1] * t) for k in range(len(p0))]
        return pts[-1][1]

    sample_ys = [0.90, 2.15, 2.34, 2.62, 3.68, 4.30, 4.46]
    out = []
    for y in sample_ys:
        prof = interp_prof(y)
        z_floor = floor_pilot if y <= 2.25 else floor_cpg
        # Build clean inset profile strictly inside outer skin
        # prof indices: 0=(0, z_roof), 1=(x_shoulder, z_shoulder), 2=(x_sill_hi, z_sill_hi), 3=(x_sill_lo, z_sill_lo), 4..6=lower hull
        p_roof_z = max(z_floor + 0.14, prof[0][1] - wall_t)
        p1_x = max(0.03, prof[1][0] - wall_t)
        p1_z = max(z_floor + 0.12, prof[1][1] - wall_t)
        p2_x = max(0.04, prof[2][0] - wall_t)
        p2_z = max(z_floor + 0.08, prof[2][1] - wall_t * 0.45)
        p3_x = max(0.04, prof[3][0] - wall_t)
        p3_z = max(z_floor + 0.04, prof[3][1])
        p4_x = max(0.03, prof[4][0] - wall_t * 1.1)
        p4_z = z_floor
        p5_x = max(0.02, prof[5][0] - wall_t * 1.1)
        p5_z = z_floor
        out.append((y, [
            (0.0, p_roof_z),
            (p1_x, p1_z),
            (p2_x, p2_z),
            (p3_x, p3_z),
            (p4_x, p4_z),
            (p5_x, p5_z),
            (0.0, z_floor),
        ]))
    return out


def _build_canopy_cutter_objs(mat_cutter) -> list[bpy.types.Object]:
    """Builds watertight manifold cutter prisms for every flat-pane AH-1W tandem canopy window."""
    cutters: list[bpy.types.Object] = []

    def _add_cutter(name: str, bm: bmesh.types.BMesh) -> None:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        cutters.append(_bm_to_obj(name, bm, mat_cutter, parent=None, smooth=False, split_angle=0.0))

    # 1. Pilot Front Windscreen (flat-pane sloped armored glass, wide x in [-0.295, +0.295], no center bar)
    bm_pws = bmesh.new()
    rings = []
    for y, zb, zt in ((2.17, 2.26, 2.92), (2.59, 2.02, 2.52)):
        rings.append([
            bm_pws.verts.new(Vector((-0.295, y, zb))),
            bm_pws.verts.new(Vector(( 0.295, y, zb))),
            bm_pws.verts.new(Vector(( 0.295, y, zt))),
            bm_pws.verts.new(Vector((-0.295, y, zt))),
        ])
    for j in range(4):
        jn = (j + 1) % 4
        bm_pws.faces.new((rings[0][j], rings[1][j], rings[1][jn], rings[0][jn]))
    bm_pws.faces.new(list(reversed(rings[0])))
    bm_pws.faces.new(rings[1])
    _add_cutter("__Cut_PilotWS", bm_pws)

    # 2. Pilot Side Canopy Panes (L/R, y in [0.98, 2.10], z from sill 1.98 up to roof edge 2.72)
    for tag, sd in (("L", -1.0), ("R", 1.0)):
        bm = bmesh.new()
        _bm_add_box(bm, 0.42, 1.12, 0.72, loc=(sd * 0.44, 1.54, 2.36), mat_idx=0)
        _add_cutter(f"__Cut_PilotSide_{tag}", bm)

    # 3. Pilot Front-Quarter Cheek Panes (L/R, y in [2.16, 2.56], flanking Pilot windscreen)
    for tag, sd in (("L", -1.0), ("R", 1.0)):
        bm = bmesh.new()
        _bm_add_box(bm, 0.30, 0.36, 0.56, loc=(sd * 0.45, 2.36, 2.18), mat_idx=0)
        _add_cutter(f"__Cut_PilotQtr_{tag}", bm)

    # 4. CPG Roof Skylight Pane (y in [2.66, 3.63], x in [-0.24, +0.24])
    bm_cr = bmesh.new()
    _bm_add_box(bm_cr, 0.48, 0.96, 0.38, loc=(0.0, 3.14, 2.18), mat_idx=0)
    _add_cutter("__Cut_CPGRoof", bm_cr)

    # 5. CPG Front Windscreen (y in [3.72, 4.30], x in [-0.21, +0.21])
    bm_cws = bmesh.new()
    rings = []
    for y, zb, zt in ((3.72, 1.72, 2.34), (4.30, 1.52, 2.02)):
        rings.append([
            bm_cws.verts.new(Vector((-0.21, y, zb))),
            bm_cws.verts.new(Vector(( 0.21, y, zb))),
            bm_cws.verts.new(Vector(( 0.21, y, zt))),
            bm_cws.verts.new(Vector((-0.21, y, zt))),
        ])
    for j in range(4):
        jn = (j + 1) % 4
        bm_cws.faces.new((rings[0][j], rings[1][j], rings[1][jn], rings[0][jn]))
    bm_cws.faces.new(list(reversed(rings[0])))
    bm_cws.faces.new(rings[1])
    _add_cutter("__Cut_CPGWS", bm_cws)

    # 6. CPG Side Canopy Panes & Front-Quarter Panes (L/R)
    for tag, sd in (("L", -1.0), ("R", 1.0)):
        bm1 = bmesh.new()
        _bm_add_box(bm1, 0.38, 0.96, 0.46, loc=(sd * 0.40, 3.14, 1.94), mat_idx=0)
        _add_cutter(f"__Cut_CPGSide_{tag}", bm1)

        bm2 = bmesh.new()
        _bm_add_box(bm2, 0.32, 0.50, 0.40, loc=(sd * 0.36, 3.98, 1.74), rot=(-0.28, 0.0, 0.0), mat_idx=0)
        _add_cutter(f"__Cut_CPGQtr_{tag}", bm2)

    return cutters


def _split_faces_by_mat_index(src_obj: bpy.types.Object, mat_idx: int, new_name: str, new_mat, parent, smooth: bool = True, split_angle: float = 28.0) -> bpy.types.Object:
    bm_src = bmesh.new()
    bm_src.from_mesh(src_obj.data)
    bm_dst = bmesh.new()
    uv_src = bm_src.loops.layers.uv.get("UVMap")
    uv_dst = bm_dst.loops.layers.uv.new("UVMap")
    vmap = {}
    for f in bm_src.faces:
        if f.material_index != mat_idx:
            continue
        vs = []
        for v in f.verts:
            nv = vmap.get(v)
            if nv is None:
                nv = bm_dst.verts.new(v.co)
                vmap[v] = nv
            vs.append(nv)
        try:
            nf = bm_dst.faces.new(vs)
            if uv_src is not None:
                for lp_d, lp_s in zip(nf.loops, f.loops):
                    lp_d[uv_dst].uv = lp_s[uv_src].uv
        except ValueError:
            pass
    bm_src.free()
    bmesh.ops.remove_doubles(bm_dst, verts=bm_dst.verts, dist=0.0003)
    bm_dst.normal_update()
    if smooth and split_angle > 0.0:
        H._apply_edge_split(bm_dst, split_angle)
    mesh = bpy.data.meshes.new(new_name)
    mesh.materials.append(new_mat)
    bm_dst.to_mesh(mesh)
    bm_dst.free()
    if len(mesh.polygons) > 0:
        mesh.polygons.foreach_set("use_smooth", [bool(smooth)] * len(mesh.polygons))
    obj = bpy.data.objects.new(new_name, mesh)
    bpy.context.collection.objects.link(obj)
    if parent is not None:
        obj.parent = parent
    return obj


def _apply_hull_non_overlapping_uvs(hull_obj: bpy.types.Object) -> None:
    if hull_obj is None or hull_obj.type != 'MESH' or len(hull_obj.data.polygons) == 0:
        return
    if not hull_obj.data.uv_layers:
        hull_obj.data.uv_layers.new(name="UVMap")
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active = hull_obj
    hull_obj.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_mode(type='FACE')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.lightmap_pack(
        PREF_CONTEXT='ALL_FACES',
        PREF_PACK_IN_ONE=True,
        PREF_NEW_UVLAYER=False,
        PREF_BOX_DIV=48,
        PREF_MARGIN_DIV=0.16,
    )
    bpy.ops.object.mode_set(mode='OBJECT')
    hull_obj.select_set(False)


def _assign_uv_rect(obj: bpy.types.Object, region: tuple[float, float, float, float], face_filter=None) -> None:
    if obj is None or obj.type != 'MESH' or len(obj.data.polygons) == 0:
        return
    W.pack_islands_into_rect(obj, region[0], region[1], region[2], region[3], angle_limit_deg=66.0, island_margin=0.012, face_filter=face_filter)


def _assign_trim_side_uvs(obj: bpy.types.Object, y_min: float, y_max: float, z_min: float, z_max: float, subrect=(0.02, 0.02, 0.98, 0.48)) -> None:
    if obj is None or obj.type != 'MESH' or len(obj.data.polygons) == 0:
        return
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    uv_layer = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")
    bm.normal_update()
    dy = max(y_max - y_min, 1e-4)
    dz = max(z_max - z_min, 1e-4)
    u0, v0, u1, v1 = subrect
    v_mid = 0.5 * (v0 + v1)
    vh = (v1 - v0) * 0.46
    mw = obj.matrix_world
    for f in bm.faces:
        cw = mw @ f.calc_center_median()
        nw = mw.to_3x3() @ f.normal
        is_stbd = (cw.x > 1e-4) or (abs(cw.x) <= 1e-4 and nw.x >= 0.0)
        for lp in f.loops:
            p = mw @ lp.vert.co
            ty = min(max((p.y - y_min) / dy, 0.002), 0.998)
            tz = min(max((p.z - z_min) / dz, 0.0), 1.0)
            if is_stbd:
                lp[uv_layer].uv = (u0 + ty * (u1 - u0), v_mid + 0.02 + tz * vh)
            else:
                lp[uv_layer].uv = (u0 + (1.0 - ty) * (u1 - u0), v0 + tz * vh)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def build_ah1_exterior(mats: dict, interior_regions: dict, hw_regions: dict) -> dict:
    """Builds the Bell AH-1W SuperCobra exterior, BOOLEAN canopy cutouts, InteriorHull, FrameJambs, Glass & Rotors."""
    mat_hull = mats["hull"]
    mat_trim = mats["trim"]
    mat_interior = mats["interior"]
    mat_hw = mats["hw"]
    mat_dark = mats["dark"]
    mat_steel = mats["steel"]
    mat_rotor = mats["rotor"]
    mat_glass = mats["glass"]
    mat_lens = mats["lens"]
    mat_jam = mats["jammer"]
    mat_band = mats["band"]

    fus = H.make_empty("Fuselage")

    # =========================================================================
    # 1. RAZOR-SLIM MULTI-CHINE HULL -> INNER CAVITY -> BOOLEAN CANOPY CUTOUTS
    # =========================================================================
    bm_hull = bmesh.new()
    _bm_add_loft_stations(bm_hull, HULL_STATIONS, cap_ends=True, bevel_width=0.0, mat_idx=0)
    hull_obj = _bm_to_obj("AH1_MainHull", bm_hull, mat_hull, parent=fus, smooth=True, split_angle=0.0)

    inner_st = _make_offset_hull_stations(wall_t=0.026, floor_pilot=1.28, floor_cpg=1.10)
    bm_in = bmesh.new()
    _bm_add_loft_stations(bm_in, inner_st, cap_ends=True, bevel_width=0.0, mat_idx=0)
    in_obj = _bm_to_obj("__AH1_InnerCavity", bm_in, mat_interior, parent=None, smooth=False, split_angle=0.0)

    mat_jamb_tmp = bpy.data.materials.new("__AH1_JambTmp")
    hull_obj.data.materials.append(mat_interior)  # slot 1 = InteriorHull
    hull_obj.data.materials.append(mat_jamb_tmp)  # slot 2 = FrameJambs

    # Step A: Carve hollow tandem cockpit interior cavity
    mod_in = hull_obj.modifiers.new(name="InnerCavity", type='BOOLEAN')
    mod_in.operation = 'DIFFERENCE'
    mod_in.solver = 'EXACT'
    mod_in.object = in_obj
    bpy.context.view_layer.objects.active = hull_obj
    bpy.ops.object.modifier_apply(modifier=mod_in.name)
    bpy.data.objects.remove(in_obj, do_unlink=True)

    # Step B: Cut flat-pane armored tandem canopy openings through outer + inner shells
    cutter_objs = _build_canopy_cutter_objs(mat_jamb_tmp)
    bpy.context.view_layer.objects.active = hull_obj
    for cut_p in cutter_objs:
        mod_w = hull_obj.modifiers.new(name="CanopyCut", type='BOOLEAN')
        mod_w.operation = 'DIFFERENCE'
        mod_w.solver = 'EXACT'
        mod_w.object = cut_p
        bpy.ops.object.modifier_apply(modifier=mod_w.name)

    # Step C: Extract AH1_InteriorHull (slot 1) & AH1_FrameJambs (slot 2), clean AH1_MainHull (slot 0)
    interior_hull_obj = _split_faces_by_mat_index(hull_obj, 1, "AH1_InteriorHull", mat_interior, parent=fus, smooth=True, split_angle=34.0)
    jambs_obj = _split_faces_by_mat_index(hull_obj, 2, "AH1_FrameJambs", mat_interior, parent=fus, smooth=False, split_angle=0.0)

    bm_outer = bmesh.new()
    bm_outer.from_mesh(hull_obj.data)
    del_faces = [f for f in bm_outer.faces if f.material_index != 0]
    if del_faces:
        bmesh.ops.delete(bm_outer, geom=del_faces, context='FACES')
        loose = [v for v in bm_outer.verts if not v.link_faces]
        if loose:
            bmesh.ops.delete(bm_outer, geom=loose, context='VERTS')
    bmesh.ops.recalc_face_normals(bm_outer, faces=bm_outer.faces)
    H._apply_edge_split(bm_outer, 24.0)
    bm_outer.to_mesh(hull_obj.data)
    bm_outer.free()
    while len(hull_obj.data.materials) > 1:
        hull_obj.data.materials.pop()
    if len(hull_obj.data.polygons) > 0:
        hull_obj.data.polygons.foreach_set("use_smooth", [True] * len(hull_obj.data.polygons))
    hull_obj.data.update()

    _apply_hull_non_overlapping_uvs(hull_obj)
    _assign_uv_rect(
        interior_hull_obj, interior_regions["tread"],
        face_filter=lambda f: f.calc_center_median().z < 1.32 and f.normal.z > 0.45,
    )
    _assign_uv_rect(
        interior_hull_obj, interior_regions["armor"],
        face_filter=lambda f: not (f.calc_center_median().z < 1.32 and f.normal.z > 0.45),
    )
    _assign_uv_rect(jambs_obj, interior_regions["jambs"])

    # =========================================================================
    # 2. DOUBLE-WALLED FLAT-PANE CANOPY GLAZING VIA EXACT BOOLEAN INTERSECTION
    # =========================================================================
    gl_out_st = _make_offset_hull_stations(wall_t=0.009, floor_pilot=1.70, floor_cpg=1.48)
    gl_in_st = _make_offset_hull_stations(wall_t=0.015, floor_pilot=1.70, floor_cpg=1.48)
    bm_go = bmesh.new()
    _bm_add_loft_stations(bm_go, gl_out_st, cap_ends=True, mat_idx=0)
    gl_base = _bm_to_obj("__AH1_GlassOut", bm_go, mat_glass, parent=None, smooth=False, split_angle=0.0)
    bm_gi = bmesh.new()
    _bm_add_loft_stations(bm_gi, gl_in_st, cap_ends=True, mat_idx=0)
    gl_in = _bm_to_obj("__AH1_GlassIn", bm_gi, mat_glass, parent=None, smooth=False, split_angle=0.0)

    mod_gs = gl_base.modifiers.new(name="GlassShell", type='BOOLEAN')
    mod_gs.operation = 'DIFFERENCE'
    mod_gs.solver = 'EXACT'
    mod_gs.object = gl_in
    bpy.context.view_layer.objects.active = gl_base
    bpy.ops.object.modifier_apply(modifier=mod_gs.name)
    bpy.data.objects.remove(gl_in, do_unlink=True)

    bm_gl_all = bmesh.new()
    for cut_p in cutter_objs:
        pane_mesh = gl_base.data.copy()
        pane_obj = bpy.data.objects.new("__AH1_PaneTmp", pane_mesh)
        bpy.context.collection.objects.link(pane_obj)
        mod_gi = pane_obj.modifiers.new(name="GlassIntersect", type='BOOLEAN')
        mod_gi.operation = 'INTERSECT'
        mod_gi.solver = 'EXACT'
        mod_gi.object = cut_p
        bpy.context.view_layer.objects.active = pane_obj
        bpy.ops.object.modifier_apply(modifier=mod_gi.name)
        if len(pane_obj.data.polygons) > 0:
            bm_p = bmesh.new()
            bm_p.from_mesh(pane_obj.data)
            _bm_merge(bm_gl_all, bm_p, mat_idx=0)
        pm = pane_obj.data
        bpy.data.objects.remove(pane_obj, do_unlink=True)
        bpy.data.meshes.remove(pm)
        cm = cut_p.data
        bpy.data.objects.remove(cut_p, do_unlink=True)
        bpy.data.meshes.remove(cm)

    gbm = gl_base.data
    bpy.data.objects.remove(gl_base, do_unlink=True)
    bpy.data.meshes.remove(gbm)
    bpy.data.materials.remove(mat_jamb_tmp)

    gl_shell = _bm_to_obj("AH1_CanopyGlass", bm_gl_all, mat_glass, parent=fus, smooth=False, split_angle=0.0)

    # Exterior chiseled canopy mullions, wipers, ammo vents & WSPS wire cutters
    bm_mull = bmesh.new()
    # Canopy structural mullions (clear of center windscreen sightline!)
    _bm_add_polyline_beam(bm_mull, [(-0.45, 2.15, 2.08), (-0.34, 2.15, 2.74), (0.34, 2.15, 2.74), (0.45, 2.15, 2.08)], 0.015, mat_idx=0)
    _bm_add_polyline_beam(bm_mull, [(-0.44, 2.62, 1.92), (-0.31, 2.62, 2.22), (0.31, 2.62, 2.22), (0.44, 2.62, 1.92)], 0.014, mat_idx=0)
    _bm_add_polyline_beam(bm_mull, [(-0.40, 3.68, 1.78), (-0.28, 3.68, 2.16), (0.28, 3.68, 2.16), (0.40, 3.68, 1.78)], 0.014, mat_idx=0)
    _bm_add_polyline_beam(bm_mull, [(-0.34, 4.32, 1.62), (-0.24, 4.32, 1.82), (0.24, 4.32, 1.82), (0.34, 4.32, 1.62)], 0.013, mat_idx=0)
    for sd in (-1.0, 1.0):
        _bm_add_polyline_beam(bm_mull, [(sd * 0.34, 0.85, 2.80), (sd * 0.34, 2.15, 2.74), (sd * 0.31, 2.62, 2.22), (sd * 0.28, 3.68, 2.16), (sd * 0.24, 4.32, 1.82)], 0.013, mat_idx=0)
        _bm_add_polyline_beam(bm_mull, [(sd * 0.46, 0.85, 2.16), (sd * 0.45, 2.15, 2.08), (sd * 0.44, 2.62, 1.92), (sd * 0.40, 3.68, 1.78), (sd * 0.34, 4.32, 1.62)], 0.014, mat_idx=0)
        _bm_add_louver(bm_mull, 0.22, 0.56, 0.025, 5, loc=(sd * 0.48, 2.85, 1.36), rot=(0, sd * math.pi / 2, 0), mat_frame=0, mat_dark=0)
    # Wipers (offset from center sightline)
    _bm_add_box(bm_mull, 0.013, 0.30, 0.013, loc=(-0.06, 4.24, 1.80), rot=(0.82, 0, 0.14), mat_idx=0)
    _bm_add_box(bm_mull, 0.013, 0.30, 0.013, loc=(-0.10, 2.52, 2.28), rot=(0.74, 0, 0.18), mat_idx=0)
    # Top & bottom WSPS wire cutters
    _bm_add_box(bm_mull, 0.045, 0.24, 0.035, loc=(0.0, 2.10, 2.80), mat_idx=0)
    _bm_add_wedge(bm_mull, 0.018, 0.24, 0.26, taper_x=0.6, taper_z=0.35, loc=(0.0, 2.14, 2.94), rot=(0.42, 0, 0), mat_idx=0)
    _bm_add_box(bm_mull, 0.045, 0.24, 0.035, loc=(0.0, 3.45, 0.90), mat_idx=0)
    _bm_add_wedge(bm_mull, 0.018, 0.24, 0.26, taper_x=0.6, taper_z=0.35, loc=(0.0, 3.49, 0.76), rot=(-0.42, 0, 0), mat_idx=0)
    mull_obj = _bm_to_obj("AH1_CanopyMullions", bm_mull, mat_dark, parent=fus, smooth=False, split_angle=0.0)

    # =========================================================================
    # 3. M65/NTS EO NOSE TURRET & A/A49E-7 M197 3-BARREL 20MM GATLING CHIN TURRET
    # =========================================================================
    bm_tur = bmesh.new()
    # mat slots: 0=trim(base), 1=dark, 2=steel, 3=lens
    _bm_add_box(bm_tur, 0.36, 0.42, 0.28, loc=(0.0, 4.92, 1.34), bevel=0.02, mat_idx=0)
    _bm_add_box(bm_tur, 0.38, 0.12, 0.04, loc=(0.0, 5.12, 1.48), mat_idx=1)
    _bm_add_box(bm_tur, 0.24, 0.06, 0.18, loc=(0.0, 5.11, 1.34), mat_idx=1)
    _bm_add_cyl(bm_tur, 0.072, 0.072, 0.08, 16, loc=(-0.06, 5.12, 1.34), rot=(math.pi / 2, 0, 0), mat_idx=3)
    _bm_add_cyl(bm_tur, 0.058, 0.058, 0.08, 16, loc=(0.06, 5.12, 1.34), rot=(math.pi / 2, 0, 0), mat_idx=3)

    _bm_add_cyl(bm_tur, 0.22, 0.24, 0.12, 16, loc=(0.0, 4.24, 1.06), mat_idx=1)
    _bm_add_box(bm_tur, 0.34, 0.48, 0.24, loc=(0.0, 4.30, 0.90), bevel=0.03, mat_idx=1)
    for k in range(3):
        a = k * (2.0 * math.pi / 3.0)
        _bm_add_cyl(bm_tur, 0.018, 0.020, 1.18, 10, loc=(math.cos(a) * 0.036, 5.02, 0.88 + math.sin(a) * 0.036), rot=(math.pi / 2, 0, 0), mat_idx=2)
    for yc in (5.05, 5.48):
        _bm_add_cyl(bm_tur, 0.058, 0.058, 0.07, 12, loc=(0.0, yc, 0.88), rot=(math.pi / 2, 0, 0), mat_idx=1)
    tur_obj = _bm_to_obj("AH1_TurretAndM197", bm_tur, [mat_trim, mat_dark, mat_steel, mat_lens], parent=fus, smooth=True, split_angle=34.0)
    _assign_uv_rect(tur_obj, (0.04, 0.04, 0.46, 0.44), face_filter=lambda f: f.material_index == 0)

    # =========================================================================
    # 4. TWIN GE T700 NACELLES (HMLA-167 CHECK), IR EXHAUSTS & AN/ALQ-144 JAMMER
    # =========================================================================
    bm_eng = bmesh.new()
    # mat slots: 0=trim(nacelle+emblem), 1=dark, 2=hw(exhaust), 3=jammer
    eng_st = [
        (-2.38, [(0.0, 2.66), (0.20, 2.64), (0.28, 2.42), (0.22, 2.26), (0.0, 2.26)]),
        (-1.55, [(0.0, 2.98), (0.42, 2.96), (0.58, 2.62), (0.50, 2.22), (0.0, 2.22)]),
        (-0.30, [(0.0, 3.08), (0.46, 3.06), (0.64, 2.68), (0.54, 2.26), (0.0, 2.26)]),
        ( 0.58, [(0.0, 2.98), (0.40, 2.96), (0.54, 2.64), (0.46, 2.34), (0.0, 2.34)]),
        ( 1.06, [(0.0, 2.76), (0.18, 2.74), (0.24, 2.58), (0.18, 2.46), (0.0, 2.46)]),
    ]
    _bm_add_loft_stations(bm_eng, eng_st, cap_ends=True, bevel_width=0.014, mat_idx=0)
    # Flush HMLA-167 red & black 2x2 squadron check plates on both nacelle flanks (y=-0.90, z=2.76)
    for sd in (-1.0, 1.0):
        _bm_add_box(bm_eng, 0.008, 0.24, 0.24, loc=(sd * 0.562, -0.90, 2.72), rot=(0.0, -sd * 0.36, 0.0), bevel=0.002, mat_idx=0)

    # AN/ALQ-144 IR jammer cylinder atop rear engine deck
    _bm_add_cyl(bm_eng, 0.14, 0.16, 0.10, 16, loc=(0.0, -1.40, 2.98), mat_idx=1)
    _bm_add_cyl(bm_eng, 0.12, 0.12, 0.16, 16, loc=(0.0, -1.40, 3.10), mat_idx=3)
    _bm_add_cyl(bm_eng, 0.08, 0.13, 0.06, 16, loc=(0.0, -1.40, 3.20), mat_idx=1)

    for sd in (-1.0, 1.0):
        _bm_add_box(bm_eng, 0.26, 0.48, 0.36, loc=(sd * 0.50, 0.26, 2.66), bevel=0.015, mat_idx=0)
        _bm_add_cyl(bm_eng, 0.16, 0.17, 0.16, 16, loc=(sd * 0.50, 0.50, 2.66), rot=(math.pi / 2, 0, 0), mat_idx=1)
        _bm_add_louver(bm_eng, 0.26, 0.72, 0.03, 6, loc=(sd * 0.62, -0.70, 2.64), rot=(0, sd * math.pi / 2, 0), mat_frame=0, mat_dark=1)
        _bm_add_box(bm_eng, 0.30, 0.72, 0.34, loc=(sd * 0.42, -1.96, 2.70), rot=(-0.18, 0, -sd * 0.10), bevel=0.02, mat_idx=0)
        _bm_add_cyl(bm_eng, 0.14, 0.15, 0.55, 16, loc=(sd * 0.44, -2.14, 2.74), rot=(math.pi / 2 - 0.24, 0, -sd * 0.12), mat_idx=2)

    eng_obj = _bm_to_obj("AH1_EngineNacelles", bm_eng, [mat_trim, mat_dark, mat_hw, mat_jam], parent=fus, smooth=True, split_angle=28.0)

    def _is_check_plate(f):
        c = f.calc_center_median()
        return f.material_index == 0 and abs(c.x) > 0.50 and -1.06 < c.y < -0.74 and 2.58 < c.z < 2.86 and abs(f.normal.x) > 0.75

    _assign_uv_rect(eng_obj, (0.04, 0.04, 0.46, 0.44), face_filter=lambda f: f.material_index == 0 and not _is_check_plate(f))
    _assign_uv_rect(eng_obj, hw_regions["exhaust"], face_filter=lambda f: f.material_index == 2)
    me_e = eng_obj.data
    uv_e = me_e.uv_layers.active.data
    for poly in me_e.polygons:
        c = poly.center
        if poly.material_index == 0 and abs(c.x) > 0.50 and -1.06 < c.y < -0.74 and 2.58 < c.z < 2.86 and abs(poly.normal.x) > 0.75:
            u0, v0, u1, v1 = 0.54, 0.74, 0.74, 0.96
            for li in poly.loop_indices:
                co = me_e.vertices[me_e.loops[li].vertex_index].co
                tu = 0.5 + (co.y + 0.90) / 0.22
                tv = 0.5 + (co.z - 2.72) / 0.22
                uv_e[li].uv = (u0 + max(0.0, min(1.0, tu)) * (u1 - u0), v0 + max(0.0, min(1.0, tv)) * (v1 - v0))

    # =========================================================================
    # 5. SWEPT STUB WINGS + OLIVE M261 HYDRA PODS & QUAD HELLFIRE/TOW RACKS
    # =========================================================================
    bm_wing = bmesh.new()
    # mat slots: 0=trim, 1=dark, 2=hw(pod_olive), 3=steel, 4=band, 5=lens
    for sd in (-1.0, 1.0):
        _bm_add_airfoil(bm_wing, (sd * 0.46, 0.68, 1.72), 1.44, (sd * 1.66, 0.28, 1.62), 0.94, thickness=0.11, axis='Z', mat_idx=0)
        _bm_add_box(bm_wing, 0.08, 0.96, 0.16, loc=(sd * 1.68, -0.18, 1.62), bevel=0.01, mat_idx=0)
        _bm_add_wedge(bm_wing, 0.095, 0.84, 0.32, taper_x=0.8, taper_z=0.85, loc=(sd * 0.96, -0.02, 1.48), mat_idx=1)
        _bm_add_wedge(bm_wing, 0.095, 0.84, 0.32, taper_x=0.8, taper_z=0.85, loc=(sd * 1.54, -0.08, 1.44), mat_idx=1)

        # M261 19-tube Hydra rocket pod
        hx, hy, hz = sd * 0.96, 0.04, 1.20
        _bm_add_cyl(bm_wing, 0.205, 0.205, 1.62, 20, loc=(hx, hy, hz), rot=(math.pi / 2, 0, 0), mat_idx=2)
        for yb in (-0.45, 0.45):
            _bm_add_cyl(bm_wing, 0.214, 0.214, 0.08, 20, loc=(hx, hy + yb, hz), rot=(math.pi / 2, 0, 0), mat_idx=1)
        _bm_add_cyl(bm_wing, 0.212, 0.212, 0.06, 20, loc=(hx, hy + 0.79, hz), rot=(math.pi / 2, 0, 0), mat_idx=1)
        _bm_add_cyl(bm_wing, 0.195, 0.195, 0.04, 18, loc=(hx, hy + 0.80, hz), rot=(math.pi / 2, 0, 0), mat_idx=1)
        _bm_add_cyl(bm_wing, 0.195, 0.195, 0.04, 18, loc=(hx, hy - 0.81, hz), rot=(math.pi / 2, 0, 0), mat_idx=1)
        _bm_add_cyl(bm_wing, 0.032, 0.032, 0.08, 8, loc=(hx, hy + 0.83, hz), rot=(math.pi / 2, 0, 0), mat_idx=3)
        for k in range(6):
            a = k * math.pi / 3.0
            _bm_add_cyl(bm_wing, 0.030, 0.030, 0.08, 8, loc=(hx + math.cos(a) * 0.075, hy + 0.83, hz + math.sin(a) * 0.075), rot=(math.pi / 2, 0, 0), mat_idx=3)
        for k in range(12):
            a = k * math.pi / 6.0
            _bm_add_cyl(bm_wing, 0.028, 0.028, 0.07, 8, loc=(hx + math.cos(a) * 0.145, hy + 0.825, hz + math.sin(a) * 0.145), rot=(math.pi / 2, 0, 0), mat_idx=3)

        # M299 quad Hellfire/TOW rack
        mx, my, mz = sd * 1.54, -0.02, 1.16
        _bm_add_box(bm_wing, 0.28, 0.92, 0.26, loc=(mx, my, mz), bevel=0.015, mat_idx=1)
        for dz in (-0.11, 0.11):
            _bm_add_box(bm_wing, 0.48, 0.14, 0.045, loc=(mx, my + 0.25, mz + dz), mat_idx=1)
            _bm_add_box(bm_wing, 0.48, 0.14, 0.045, loc=(mx, my - 0.25, mz + dz), mat_idx=1)
            for dx in (-0.21, 0.21):
                _bm_add_cyl(bm_wing, 0.076, 0.076, 1.56, 14, loc=(mx + dx, my, mz + dz), rot=(math.pi / 2, 0, 0), mat_idx=1)
                _bm_add_cyl(bm_wing, 0.052, 0.076, 0.14, 14, loc=(mx + dx, my + 0.84, mz + dz), rot=(math.pi / 2, 0, 0), mat_idx=5)
                _bm_add_cyl(bm_wing, 0.078, 0.078, 0.07, 14, loc=(mx + dx, my + 0.42, mz + dz), rot=(math.pi / 2, 0, 0), mat_idx=4)

    wing_obj = _bm_to_obj("AH1_StubWingsOrdnance", bm_wing, [mat_trim, mat_dark, mat_hw, mat_steel, mat_band, mat_lens], parent=fus, smooth=True, split_angle=34.0)
    _assign_uv_rect(wing_obj, (0.04, 0.04, 0.46, 0.44), face_filter=lambda f: f.material_index == 0)
    _assign_uv_rect(wing_obj, hw_regions["pod_olive"], face_filter=lambda f: f.material_index == 2)

    # =========================================================================
    # 6. TAPERED TAILBOOM ('MARINES'), DRIVESHAFT SPINE, CHAFF, ELEVATORS & FIN
    # =========================================================================
    bm_tail = bmesh.new()
    # mat slots: 0=trim, 1=dark, 2=steel
    boom_st = [
        (-8.02, [(0.0, 2.28), (0.11, 2.26), (0.16, 2.08), (0.11, 1.94), (0.0, 1.92)]),
        (-5.10, [(0.0, 2.38), (0.18, 2.36), (0.27, 2.02), (0.20, 1.70), (0.0, 1.68)]),
        (-2.25, [(0.0, 2.48), (0.28, 2.46), (0.38, 1.96), (0.30, 1.42), (0.0, 1.38)]),
    ]
    _bm_add_loft_stations(bm_tail, boom_st, cap_ends=True, bevel_width=0.008, mat_idx=0)
    spine_st = [
        (-7.65, [(0.0, 2.40), (0.07, 2.38), (0.09, 2.26), (0.0, 2.26)]),
        (-2.35, [(0.0, 2.62), (0.10, 2.60), (0.12, 2.46), (0.0, 2.46)]),
    ]
    _bm_add_loft_stations(bm_tail, spine_st, cap_ends=True, bevel_width=0.006, mat_idx=0)

    # M130 chaff dispenser & HF towelbar antenna
    _bm_add_box(bm_tail, 0.14, 0.44, 0.18, loc=(-0.28, -4.45, 2.08), bevel=0.01, mat_idx=0)
    _bm_add_box(bm_tail, 0.02, 0.38, 0.13, loc=(-0.348, -4.45, 2.08), mat_idx=1)
    _bm_add_tube(bm_tail, [(0.28, -6.40, 2.04), (0.40, -6.32, 2.04), (0.40, -3.18, 2.04), (0.28, -3.10, 2.04)], 0.010, 6, mat_idx=1)

    _bm_add_airfoil(bm_tail, (0.22, -5.65, 2.04), 0.70, (1.28, -5.95, 2.04), 0.46, thickness=0.10, axis='Z', mat_idx=0)
    _bm_add_airfoil(bm_tail, (-0.22, -5.65, 2.04), 0.70, (-1.28, -5.95, 2.04), 0.46, thickness=0.10, axis='Z', mat_idx=0)
    _bm_add_airfoil(bm_tail, (0.0, -7.25, 2.08), 1.20, (0.0, -8.38, 3.85), 0.66, thickness=0.13, axis='X', mat_idx=0)
    _bm_add_tube(bm_tail, [(0.0, -7.45, 1.90), (0.0, -7.85, 1.38), (0.0, -8.08, 1.92)], 0.028, 8, mat_idx=2)
    _bm_add_wedge(bm_tail, 0.020, 0.22, 0.32, taper_x=0.5, taper_z=0.55, loc=(0.0, -4.15, 2.66), rot=(-0.22, 0, 0), mat_idx=1)

    # Flush tailboom 'MARINES' stencil emblem plates (both flanks at y=-4.40, z=2.04)
    for sd in (-1.0, 1.0):
        _bm_add_box(bm_tail, 0.008, 1.35, 0.22, loc=(sd * 0.295, -4.40, 2.04), rot=(0.0, 0.0, -sd * 0.036), bevel=0.002, mat_idx=0)

    tail_obj = _bm_to_obj("AH1_TailEmpennage", bm_tail, [mat_trim, mat_dark, mat_steel], parent=fus, smooth=True, split_angle=28.0)

    def _is_marines_plate(f):
        c = f.center if hasattr(f, "center") else f.calc_center_median()
        return f.material_index == 0 and abs(c.x) > 0.26 and -5.12 < c.y < -3.68 and 1.90 < c.z < 2.18 and abs(f.normal.x) > 0.85

    _assign_trim_side_uvs(tail_obj, -8.50, -2.20, 1.20, 3.90, subrect=(0.02, 0.02, 0.48, 0.46))
    me_t = tail_obj.data
    uv_t = me_t.uv_layers.active.data
    for poly in me_t.polygons:
        if _is_marines_plate(poly):
            u0, v0, u1, v1 = 0.54, 0.52, 0.98, 0.70
            flip_u = 1.0 if poly.normal.x > 0 else -1.0
            for li in poly.loop_indices:
                co = me_t.vertices[me_t.loops[li].vertex_index].co
                tu = 0.5 + flip_u * ((co.y + 4.40) / 1.32)
                tv = 0.5 + ((co.z - 2.04) / 0.20)
                uv_t[li].uv = (u0 + max(0.0, min(1.0, tu)) * (u1 - u0), v0 + max(0.0, min(1.0, tv)) * (v1 - v0))

    # =========================================================================
    # 7. COMPACT LOW TUBULAR SKID LANDING GEAR (Z = 0.0 GROUND CONTACT)
    # =========================================================================
    gear_empty = H.build_skids(
        half_track=1.12, y_front=2.55, y_rear=-1.85, skid_r=0.056,
        strut_top_z=0.92, y_strut_f=1.55, y_strut_r=-0.75, top_half_w=0.44,
        mat_skid=mat_trim, mat_step=mat_dark,
    )
    for ch in gear_empty.children:
        if ch.type == 'MESH' and ch.data.materials and ch.data.materials[0] == mat_trim:
            _assign_uv_rect(ch, (0.04, 0.04, 0.46, 0.44))

    # =========================================================================
    # 8. 2-BLADE WIDE-CHORD MAIN ROTOR (Z = 3.60) & STARBOARD (+X) TAIL ROTOR
    # =========================================================================
    H.build_main_rotor(
        hub_loc=(0.0, 0.0, 3.60), n_blades=2, radius=7.315, chord=0.82,
        hub_r=0.28, mast_h=0.72, mat_metal=mat_steel, mat_dark=mat_dark,
        mat_blade=mat_rotor, tip_color=(0.90, 0.90, 0.88), stripe_color=(0.82, 0.16, 0.12),
    )
    H.build_tail_rotor(
        hub_loc=(0.32, -8.35, 3.50), n_blades=2, radius=1.48, chord=0.29,
        mat_metal=mat_steel, mat_dark=mat_dark, mat_blade=mat_rotor,
        stripe_color=(0.82, 0.16, 0.12),
    )
    for obj in bpy.data.objects:
        if obj.type != 'MESH':
            continue
        if obj.name.startswith(("MainBlade_", "TailBlade_")):
            obj.data.materials.clear()
            obj.data.materials.append(mat_rotor)
            for p in obj.data.polygons:
                p.material_index = 0

    # =========================================================================
    # 9. REQUIRED LIGHT EMPTIES
    # =========================================================================
    H.make_empty("NavLeft", loc=(-1.68, -0.18, 1.62))
    H.make_empty("NavRight", loc=(1.68, -0.18, 1.62))
    H.make_empty("NavTail", loc=(0.0, -8.50, 3.60))
    H.make_empty("StrobeTop", loc=(0.0, -8.38, 3.85))
    H.make_empty("StrobeBot", loc=(0.0, -1.00, 0.90))
    H.make_empty("LandingLight", loc=(0.0, 4.70, 0.98))

    return {
        "fuselage": fus,
        "hull_objs": [hull_obj],
        "interior_hull": interior_hull_obj,
        "jambs": jambs_obj,
        "glass": gl_shell,
        "mullions": mull_obj,
    }
