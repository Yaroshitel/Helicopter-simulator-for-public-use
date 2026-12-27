"""Builds the sculpted Robinson R66 Turbine (RA-06360) exterior in Blender 4.2.23 LTS:
- Lofted 5-seat fuselage with true EXACT BOOLEAN window cutouts (panoramic bubble
  windscreen + 4 door upper & lower glazing apertures)
- Opaque inward-facing R66_InteriorHull (-0.028m shell, CULL_BACK)
- Textured R66_FrameJambs bridging outer skin to interior hull + center windscreen bow
- Clearcoat R66_WindowGlass_* panes seated mid-jamb
- RR300 rear turbine exhaust shroud + cooling louvers + mast cowling
- Tailboom, empennage, 3 dorsal blade antennas, red/white tailguard stinger
- Teal-strut fixed skids contacting Blender Z = 0.0
- MainRotorHub (2-blade, Z=3.43m) & TailRotorHub (port 2-blade, (-0.28, -6.45, 1.80))
"""

from __future__ import annotations

import math
import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

import heli_lib as H
import heli_weathered_tex as W


# ---------------------------------------------------------------------------
# HELPERS
# ---------------------------------------------------------------------------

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


def _bm_add_wedge(bm: bmesh.types.BMesh, sx: float, sy: float, sz: float, taper_x: float = 0.5, taper_z: float = 0.35, loc=(0, 0, 0), rot=(0, 0, 0), mat_idx: int = 0) -> None:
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
    xf = Matrix.Translation(Vector(loc)) @ Euler(rot, 'XYZ').to_matrix().to_4x4()
    bmesh.ops.transform(tmp, matrix=xf, verts=tmp.verts)
    _bm_merge(bm, tmp, mat_idx=mat_idx)


def _bm_add_tube(bm: bmesh.types.BMesh, points, radius: float, segs: int = 10, cap: bool = True, mat_idx: int = 0) -> None:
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


def _bm_add_superellipse_loft(
    bm: bmesh.types.BMesh,
    stations,
    n_len: int,
    n_rad: int,
    nx: float,
    nt: float,
    nb: float,
    cf: float,
    cap_ends: bool = True,
    reverse_normals: bool = False,
    mat_idx: int = 0,
) -> None:
    pts = stations if stations[0][0] <= stations[-1][0] else list(reversed(stations))
    y_min = pts[0][0]
    y_max = pts[-1][0]

    def sample_pt(y, th):
        hw = max(H._cr_interp(pts, y, 1), 0.004)
        zt = H._cr_interp(pts, y, 2)
        zb = H._cr_interp(pts, y, 3)
        zc = zb + cf * (zt - zb)
        c = math.cos(th)
        s = math.sin(th)
        x = hw * math.copysign(abs(c) ** (2.0 / nx), c)
        if s >= 0:
            z = zc + (zt - zc) * (s ** (2.0 / nt))
        else:
            z = zc - (zc - zb) * ((-s) ** (2.0 / nb))
        return Vector((x, y, z))

    tmp = bmesh.new()
    grid = []
    for i in range(n_len + 1):
        u = i / float(n_len)
        y = y_min + (y_max - y_min) * (0.5 - 0.5 * math.cos(math.pi * u))
        ring = [tmp.verts.new(sample_pt(y, j / float(n_rad) * math.tau)) for j in range(n_rad)]
        grid.append(ring)

    for i in range(n_len):
        r0, r1 = grid[i], grid[i + 1]
        for j in range(n_rad):
            jn = (j + 1) % n_rad
            try:
                tmp.faces.new((r0[j], r1[j], r1[jn], r0[jn]))
            except ValueError:
                pass

    if cap_ends:
        for idx in (0, n_len):
            ring = grid[idx]
            cen = sum((v.co for v in ring), Vector((0, 0, 0))) / float(n_rad)
            vc = tmp.verts.new(cen)
            for j in range(n_rad):
                jn = (j + 1) % n_rad
                try:
                    if idx == 0:
                        tmp.faces.new((vc, ring[jn], ring[j]))
                    else:
                        tmp.faces.new((vc, ring[j], ring[jn]))
                except ValueError:
                    pass

    bmesh.ops.remove_doubles(tmp, verts=tmp.verts, dist=0.0003)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces[:])
    if reverse_normals:
        bmesh.ops.reverse_faces(tmp, faces=tmp.faces[:])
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
    bmesh.ops.remove_doubles(tmp, verts=tmp.verts, dist=0.0004)
    if bevel_width > 0.0:
        tmp.normal_update()
        bevel_edges = [e for e in tmp.edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(18.0)]
        if bevel_edges:
            bmesh.ops.bevel(tmp, geom=bevel_edges, offset=bevel_width, segments=2, affect='EDGES', clamp_overlap=True)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces[:])
    _bm_merge(bm, tmp, mat_idx=mat_idx)


def _bm_add_airfoil(bm: bmesh.types.BMesh, root_le, root_chord: float, tip_le, tip_chord: float, thickness: float = 0.12, axis: str = 'Z', n_prof: int = 18, mat_idx: int = 0) -> None:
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


def _bm_to_obj(name: str, bm: bmesh.types.BMesh, mats, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), smooth: bool = True, split_angle: float = 34.0, uv_scale: float = 0.5, recalc_normals: bool = True) -> bpy.types.Object:
    if recalc_normals:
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
    obj.location = Vector(loc)
    obj.rotation_euler = Euler(rot, 'XYZ')
    bpy.context.collection.objects.link(obj)
    if parent is not None:
        obj.parent = parent
    return obj


def _map_side_uv_rect(
    obj: bpy.types.Object,
    y_min: float,
    y_max: float,
    z_min: float,
    z_max: float,
    u_rect_port: tuple[float, float, float, float],
    u_rect_stbd: tuple[float, float, float, float],
    face_filter=None,
) -> None:
    """Maps side-facing faces linearly by (y, z) into disjoint port & stbd UV rects (zero UV overlap)."""
    if obj is None or obj.type != 'MESH' or len(obj.data.polygons) == 0:
        return
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    uv_layer = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")
    bm.normal_update()
    dy = max(y_max - y_min, 1e-4)
    dz = max(z_max - z_min, 1e-4)
    mw = obj.matrix_world
    for f in bm.faces:
        if face_filter is not None and not face_filter(f):
            continue
        c_world = mw @ f.calc_center_median()
        n_world = mw.to_3x3() @ f.normal
        is_stbd = (c_world.x > 1e-4) or (abs(c_world.x) <= 1e-4 and n_world.x > 0.0)
        u0, v0, u1, v1 = u_rect_stbd if is_stbd else u_rect_port
        for lp in f.loops:
            p = mw @ lp.vert.co
            ty = min(max((p.y - y_min) / dy, 0.0), 1.0)
            tz = min(max((p.z - z_min) / dz, 0.0), 1.0)
            tu = ty if is_stbd else (1.0 - ty)
            lp[uv_layer].uv = (u0 + tu * (u1 - u0), v0 + tz * (v1 - v0))
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def _assign_uv_rect_by_filter(obj: bpy.types.Object, u0: float, v0: float, u1: float, v1: float, filter_fn=None) -> None:
    bpy.context.tool_settings.mesh_select_mode = (False, False, True)
    W.pack_islands_into_rect(obj, u0, v0, u1, v1, angle_limit_deg=48.0, island_margin=0.030, face_filter=filter_fn)


def _sample_cabin_pt(stations, y: float, th: float, nx: float = 2.8, nt: float = 2.3, nb: float = 3.4, cf: float = 0.44, shrink: float = 0.0) -> Vector:
    pts = stations if stations[0][0] <= stations[-1][0] else list(reversed(stations))
    hw = max(H._cr_interp(pts, y, 1) - shrink, 0.004)
    zt = H._cr_interp(pts, y, 2) - shrink
    zb = H._cr_interp(pts, y, 3) + shrink
    zc = zb + cf * (zt - zb)
    c = math.cos(th)
    s = math.sin(th)
    x = hw * math.copysign(abs(c) ** (2.0 / nx), c)
    if s >= 0:
        z = zc + (zt - zc) * (s ** (2.0 / nt))
    else:
        z = zc - (zc - zb) * ((-s) ** (2.0 / nb))
    return Vector((x, y, z))


# ---------------------------------------------------------------------------
# MAIN EXTERIOR BUILDER (ROBINSON R66 TURBINE)
# ---------------------------------------------------------------------------

def build_r66_exterior(mats: dict) -> dict:
    """Builds the Robinson R66 Turbine exterior, Boolean window cutouts, opaque InteriorHull,
    textured FrameJambs, clearcoat WindowGlass, RR300 exhaust, 3 dorsal blade antennas,
    teal-strut fixed skids (Z=0), and main/tail rotors."""

    mat_air = mats["hull"]
    mat_trim = mats["trim"]
    mat_hw = mats["hw"]
    mat_struct = mats["struct"]
    mat_dark = mats["dark"]
    mat_steel = mats["steel"]
    mat_chrome = mats["chrome"]
    mat_glass = mats["glass"]
    mat_mrotor = mats["mrotor"]
    mat_trotor = mats["trotor"]

    fus = H.make_empty("Fuselage")

    # -------------------------------------------------------------------------
    # 1. 5-SEAT R66 FUSELAGE + TRUE EXACT BOOLEAN WINDOW CUTOUTS + INTERIOR HULL
    # -------------------------------------------------------------------------
    cab_stations = [
        (-1.48, 0.28, 1.98, 1.12),
        (-1.42, 0.44, 2.02, 0.96),
        (-1.10, 0.58, 2.12, 0.72),
        (-0.65, 0.68, 2.20, 0.60),
        (-0.20, 0.73, 2.22, 0.56),
        (0.25,  0.74, 2.14, 0.54),
        (0.85,  0.74, 2.08, 0.53),
        (1.45,  0.68, 1.94, 0.56),
        (1.95,  0.54, 1.68, 0.66),
        (2.30,  0.32, 1.38, 0.80),
        (2.44,  0.14, 1.16, 0.96),
        (2.49,  0.02, 1.06, 1.02),
    ]
    globals()["CAB_STATIONS"] = cab_stations

    SHELL_T = 0.028
    cab_inner_stations = []
    for (sy, shw, szt, szb) in cab_stations:
        if sy < -1.40 or sy > 2.34:
            continue
        cab_inner_stations.append((sy, max(0.08, shw - SHELL_T), szt - SHELL_T, szb + SHELL_T))
    # Cap ends slightly inside outer shell so inner cavity is strictly nested
    cab_inner_stations.insert(0, (-1.40, max(0.08, H._cr_interp(cab_stations, -1.40, 1) - SHELL_T),
                                  H._cr_interp(cab_stations, -1.40, 2) - SHELL_T,
                                  H._cr_interp(cab_stations, -1.40, 3) + SHELL_T))
    cab_inner_stations.append((2.34, max(0.08, H._cr_interp(cab_stations, 2.34, 1) - SHELL_T),
                               H._cr_interp(cab_stations, 2.34, 2) - SHELL_T,
                               H._cr_interp(cab_stations, 2.34, 3) + SHELL_T))

    bm_shell = bmesh.new()
    # mat 0 = outer skin (R66_Airframe), mat 1 = inner liner (R66_InteriorHull), mat 2 = jambs (R66_FrameJambs)
    _bm_add_superellipse_loft(bm_shell, cab_stations, 68, 48, 2.8, 2.3, 3.4, 0.44, cap_ends=True, reverse_normals=False, mat_idx=0)
    _bm_add_superellipse_loft(bm_shell, cab_inner_stations, 60, 44, 2.8, 2.3, 3.4, 0.44, cap_ends=True, reverse_normals=True, mat_idx=1)

    shell_obj = _bm_to_obj("R66_MainHull", bm_shell, [mat_air, mat_struct, mat_struct], parent=fus, smooth=True, split_angle=0.0, recalc_normals=False)

    # Window Cutters (mat_idx=2 -> cut faces become R66_FrameJambs!)
    bm_cut = bmesh.new()

    # A. Panoramic Bubble Windscreen Cutters (port & stbd halves leaving slim 2.4cm center bow at x=0)
    for sd in (-1.0, 1.0):
        x_in = 0.012 * sd
        x_out = 0.88 * sd
        x0 = min(x_in, x_out)
        x1 = max(x_in, x_out)
        # Lofted multi-station cutter following nose beltline while clearing outer crown zt cleanly
        ws_st = []
        for wy in (1.24, 1.40, 1.60, 1.80, 2.00, 2.20, 2.35):
            z_bot = 1.15 - max(0.0, wy - 1.24) * 0.10
            z_top = H._cr_interp(cab_stations, wy, 2) + 0.18
            ws_st.append((wy, x0, x1, z_bot, z_top))
        tmp_w = bmesh.new()
        rings_w = []
        for (wy, wx0, wx1, wz0, wz1) in ws_st:
            rings_w.append([
                tmp_w.verts.new(Vector((wx0, wy, wz0))),
                tmp_w.verts.new(Vector((wx1, wy, wz0))),
                tmp_w.verts.new(Vector((wx1, wy, wz1))),
                tmp_w.verts.new(Vector((wx0, wy, wz1))),
            ])
        for i in range(len(rings_w) - 1):
            r0, r1 = rings_w[i], rings_w[i + 1]
            for k in range(4):
                kn = (k + 1) % 4
                tmp_w.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
        tmp_w.faces.new(list(reversed(rings_w[0])))
        tmp_w.faces.new(rings_w[-1])
        bmesh.ops.recalc_face_normals(tmp_w, faces=tmp_w.faces[:])
        _bm_merge(bm_cut, tmp_w, mat_idx=0)

    # B. 4 Cabin Doors: Upper & Lower Glazing Cutters (Front y=[0.46..1.16], Rear y=[-0.14..0.38])
    for sd in (-1.0, 1.0):
        # Front door upper glazing (tapered inward above z=1.70 so roof crown stays intact)
        _bm_add_box(bm_cut, 0.56, 0.66, 0.64, loc=(sd * 0.74, 0.81, 1.56), rot=(0.0, -sd * 0.18, 0.0), bevel=0.025, mat_idx=0)
        # Front door lower glazing
        _bm_add_box(bm_cut, 0.52, 0.64, 0.21, loc=(sd * 0.74, 0.81, 1.00), bevel=0.015, mat_idx=0)
        # Rear door upper glazing
        _bm_add_box(bm_cut, 0.56, 0.48, 0.64, loc=(sd * 0.74, 0.12, 1.58), rot=(0.0, -sd * 0.18, 0.0), bevel=0.025, mat_idx=0)
        # Rear door lower glazing
        _bm_add_box(bm_cut, 0.52, 0.46, 0.21, loc=(sd * 0.74, 0.12, 1.02), bevel=0.015, mat_idx=0)

    cut_obj = _bm_to_obj("__R66_WindowCutters", bm_cut, mat_struct, parent=None, smooth=False, split_angle=0.0)

    mod_win = shell_obj.modifiers.new(name="WindowCutouts", type='BOOLEAN')
    mod_win.operation = 'DIFFERENCE'
    mod_win.solver = 'EXACT'
    mod_win.object = cut_obj
    bpy.context.view_layer.objects.active = shell_obj
    bpy.ops.object.modifier_apply(modifier=mod_win.name)
    bpy.data.objects.remove(cut_obj, do_unlink=True)

    # Separate Boolean result into 3 clean meshes:
    #   - R66_MainHull (mat_air, outward faces)
    #   - R66_InteriorHull (mat_struct, inward faces, CULL_BACK)
    #   - R66_FrameJambs (mat_struct charcoal jambs bridging outer->inner skin)
    bm_post = bmesh.new()
    bm_post.from_mesh(shell_obj.data)

    bm_outer = bmesh.new()
    bm_inner = bmesh.new()
    bm_jambs = bmesh.new()

    def _copy_face(src_f, dst_bm, vmap):
        vs = []
        for v in src_f.verts:
            nv = vmap.get(v)
            if nv is None:
                nv = dst_bm.verts.new(v.co)
                vmap[v] = nv
            vs.append(nv)
        try:
            dst_bm.faces.new(vs)
        except ValueError:
            pass

    vmap_o, vmap_i, vmap_j = {}, {}, {}
    for f in bm_post.faces:
        if f.material_index == 0:
            _copy_face(f, bm_outer, vmap_o)
        elif f.material_index == 1:
            _copy_face(f, bm_inner, vmap_i)
        else:
            _copy_face(f, bm_jambs, vmap_j)
    bm_post.free()

    # Add sculpted exterior mullions/handles/LED landing lights to jambs/hull
    for sd in (-1.0, 1.0):
        # Door handles (chrome)
        pass

    # Finalize R66_MainHull (outer skin only!)
    bm_outer.normal_update()
    H._apply_edge_split(bm_outer, 35.0)
    bm_outer.to_mesh(shell_obj.data)
    bm_outer.free()
    shell_obj.data.materials.clear()
    shell_obj.data.materials.append(mat_air)
    for p in shell_obj.data.polygons:
        p.material_index = 0
        p.use_smooth = True
    shell_obj.data.update()

    # Map R66_MainHull UVs into 3 strictly non-overlapping regions for safe Cycles AO bake!
    #   - Port flank (abs(n.z) < 0.68 and n.x <= -0.42):  [0.02, 0.28, 0.49, 0.96]
    #   - Stbd flank (abs(n.z) < 0.68 and n.x >= +0.42):  [0.51, 0.28, 0.98, 0.96]
    #   - Roof / Belly / Nose / Aft (all other faces):    [0.02, 0.02, 0.98, 0.24]
    _assign_uv_rect_by_filter(
        shell_obj, 0.02, 0.02, 0.98, 0.24,
        filter_fn=lambda f: abs(f.normal.z) >= 0.68 or abs(f.normal.x) < 0.42,
    )
    _map_side_uv_rect(
        shell_obj, y_min=-1.52, y_max=2.52, z_min=0.50, z_max=2.26,
        u_rect_port=(0.02, 0.28, 0.49, 0.96),
        u_rect_stbd=(0.51, 0.28, 0.98, 0.96),
        face_filter=lambda f: abs(f.normal.z) < 0.68 and abs(f.normal.x) >= 0.42,
    )

    # Finalize R66_InteriorHull (inward-facing opaque acoustic/vinyl liner, CULL_BACK)
    # Preserve exact inward normals produced before boolean (do NOT recalc_face_normals!)
    H.ensure_box_uvs_bmesh(bm_inner, scale=0.5)
    H._apply_edge_split(bm_inner, 36.0)
    int_obj = _bm_to_obj("R66_InteriorHull", bm_inner, mat_struct, parent=fus, smooth=True, split_angle=0.0, recalc_normals=False)

    # Add exterior/jamb structural trim (windscreen center bow, pillars, door beltlines) into R66_FrameJambs
    bow_pts = [_sample_cabin_pt(cab_stations, yy, math.pi * 0.5, shrink=0.012) for yy in (2.35, 2.20, 2.02, 1.85, 1.65, 1.45, 1.24)]
    _bm_add_polyline_beam(bm_jambs, bow_pts, 0.013, mat_idx=0)
    for sd in (-1.0, 1.0):
        for yz in (1.20, 0.42, -0.16):
            hw = 0.71 if yz > 0 else 0.69
            _bm_add_polyline_beam(bm_jambs, [(sd * hw, yz, 0.88), (sd * hw * 0.96, yz, 1.56), (sd * hw * 0.64, yz, 1.98)], 0.013, mat_idx=0)
        _bm_add_polyline_beam(bm_jambs, [(sd * 0.73, 0.47, 1.15), (sd * 0.72, 1.15, 1.15)], 0.011, mat_idx=0)
        _bm_add_polyline_beam(bm_jambs, [(sd * 0.71, -0.13, 1.17), (sd * 0.73, 0.37, 1.17)], 0.011, mat_idx=0)

    jambs_obj = _bm_to_obj("R66_FrameJambs", bm_jambs, mat_struct, parent=fus, smooth=True, split_angle=30.0, recalc_normals=False)

    # -------------------------------------------------------------------------
    # 2. CURVED MID-JAMB CLEARCOAT GLAZING (WINDSCREEN + 4 DOORS)
    # -------------------------------------------------------------------------
    def _build_curved_glass_pane(name: str, y0: float, y1: float, th_fn, n_y: int = 14, n_th: int = 12):
        bm_g = bmesh.new()
        grid_g = []
        for iy in range(n_y + 1):
            fy = iy / float(n_y)
            yy = y0 + (y1 - y0) * fy
            t0, t1 = th_fn(yy)
            row = []
            for it in range(n_th + 1):
                th = t0 + (t1 - t0) * (it / float(n_th))
                row.append(bm_g.verts.new(_sample_cabin_pt(cab_stations, yy, th, shrink=0.013)))
            grid_g.append(row)
        for iy in range(n_y):
            for it in range(n_th):
                try:
                    bm_g.faces.new((grid_g[iy][it], grid_g[iy + 1][it], grid_g[iy + 1][it + 1], grid_g[iy][it + 1]))
                except ValueError:
                    pass
        bmesh.ops.recalc_face_normals(bm_g, faces=bm_g.faces[:])
        return _bm_to_obj(name, bm_g, mat_glass, parent=fus, smooth=True, split_angle=45.0, recalc_normals=False)

    # Windscreen left & right bubble panes (th around pi/2 = top center)
    def _ws_th_r(yy: float) -> tuple[float, float]:
        # Starboard (+x): th in [-0.28..pi/2 - 0.025]
        th_bot = -0.18 - max(0.0, yy - 1.24) * 0.08
        th_top = math.pi * 0.5 - 0.025
        return (th_bot, th_top)

    def _ws_th_l(yy: float) -> tuple[float, float]:
        th_bot = math.pi + 0.18 + max(0.0, yy - 1.24) * 0.08
        th_top = math.pi * 0.5 + 0.025
        return (th_top, th_bot)

    _build_curved_glass_pane("R66_CanopyGlass_R", 1.24, 2.34, _ws_th_r, n_y=16, n_th=14)
    _build_curved_glass_pane("R66_CanopyGlass_L", 1.24, 2.34, _ws_th_l, n_y=16, n_th=14)

    # 4 Door panes (upper & lower glazing)
    for tag, sd in (("L", -1.0), ("R", 1.0)):
        for dtag, dy0, dy1 in (("F", 0.47, 1.15), ("R", -0.13, 0.37)):
            # Upper pane
            if sd > 0:
                _build_curved_glass_pane(f"R66_WindowGlass_{dtag}{tag}_Up", dy0, dy1, lambda _y: (0.04, 0.80), n_y=8, n_th=8)
                _build_curved_glass_pane(f"R66_WindowGlass_{dtag}{tag}_Lo", dy0 + 0.01, dy1 - 0.01, lambda _y: (-0.34, -0.07), n_y=6, n_th=5)
            else:
                _build_curved_glass_pane(f"R66_WindowGlass_{dtag}{tag}_Up", dy0, dy1, lambda _y: (math.pi - 0.80, math.pi - 0.04), n_y=8, n_th=8)
                _build_curved_glass_pane(f"R66_WindowGlass_{dtag}{tag}_Lo", dy0 + 0.01, dy1 - 0.01, lambda _y: (math.pi + 0.07, math.pi + 0.34), n_y=6, n_th=5)

    # -------------------------------------------------------------------------
    # 3. MAST COWL, TAILBOOM, EMPENNAGE (SHARED R66_TailMast NON-OVERLAPPING UVs)
    # -------------------------------------------------------------------------
    bm_tail = bmesh.new()
    # Mast cowling & RR300 engine bay
    cowl_st = [
        (-1.46, [(0.0, 2.04), (0.20, 2.02), (0.30, 1.76), (0.22, 1.52), (0.0, 1.50)]),
        (-0.85, [(0.0, 2.34), (0.28, 2.32), (0.38, 1.96), (0.30, 1.62), (0.0, 1.60)]),
        (-0.20, [(0.0, 3.04), (0.16, 3.02), (0.28, 2.48), (0.36, 2.08), (0.0, 2.06)]),
        (0.20,  [(0.0, 3.04), (0.15, 3.02), (0.25, 2.48), (0.32, 2.08), (0.0, 2.06)]),
        (0.55,  [(0.0, 2.32), (0.12, 2.30), (0.18, 2.16), (0.12, 2.06), (0.0, 2.04)]),
    ]
    _bm_add_loft_stations(bm_tail, cowl_st, cap_ends=True, bevel_width=0.012, mat_idx=1)

    # Sleek tapered tailboom (y = -1.35 to -6.50)
    tail_stations = [
        (-6.50, 0.090, 1.84, 1.66),
        (-3.90, 0.195, 1.88, 1.46),
        (-1.35, 0.310, 1.92, 1.24),
    ]
    _bm_add_superellipse_loft(bm_tail, tail_stations, 42, 28, 2.0, 2.0, 2.0, 0.5, cap_ends=True, mat_idx=0)

    # Empennage (Upper Fin, Lower Fin, HStab, Endplate)
    _bm_add_airfoil(bm_tail, (0.0, -5.85, 1.78), 0.46, (0.0, -6.38, 2.66), 0.25, thickness=0.10, axis='X', mat_idx=0)
    _bm_add_airfoil(bm_tail, (0.0, -5.90, 1.68), 0.38, (0.0, -6.32, 0.98), 0.22, thickness=0.10, axis='X', mat_idx=0)
    # Mark HStab & Endplate in mat_idx=1 so MastCowl + HStab + Endplate pack cleanly without overlapping TailCone
    _bm_add_airfoil(bm_tail, (0.08, -5.58, 1.60), 0.34, (0.82, -5.64, 1.60), 0.28, thickness=0.11, axis='Z', mat_idx=1)
    _bm_add_airfoil(bm_tail, (0.82, -5.60, 1.46), 0.28, (0.82, -5.64, 1.78), 0.25, thickness=0.08, axis='X', mat_idx=1)

    tail_obj = _bm_to_obj("R66_TailMast", bm_tail, [mat_trim, mat_trim], parent=fus, smooth=True, split_angle=34.0)

    # Non-overlapping UV layout on R66_TailTrim (1024x1024):
    #   - Top half [0.02..0.98, 0.52..0.98]: side-projected TailCone + Fins flanks
    #   - Bottom half [0.02..0.98, 0.02..0.48]: MastCowl + HStab + Endplate + leading/trailing/top/bottom caps packed cleanly!
    _assign_uv_rect_by_filter(
        tail_obj, 0.02, 0.02, 0.98, 0.48,
        filter_fn=lambda f: f.material_index == 1 or abs(f.normal.z) >= 0.65 or abs(f.normal.x) < 0.45,
    )
    _map_side_uv_rect(
        tail_obj, y_min=-6.60, y_max=-1.30, z_min=0.95, z_max=2.72,
        u_rect_port=(0.02, 0.52, 0.49, 0.98),
        u_rect_stbd=(0.51, 0.52, 0.98, 0.98),
        face_filter=lambda f: f.material_index == 0 and abs(f.normal.z) < 0.65 and abs(f.normal.x) >= 0.45,
    )
    # Collapse to single material slot on R66_TailMast
    for p in tail_obj.data.polygons:
        p.material_index = 0
    tail_obj.data.materials.pop(index=1)
    tail_obj.data.update()

    # -------------------------------------------------------------------------
    # 4. EXTERIOR HARDWARE CONSOLIDATED INTO R66_ExtHardware (RR300 EXHAUST,
    #    3 DORSAL ANTENNAS, STINGER, HANDLES, LANDING LIGHTS, LOUVERS)
    # -------------------------------------------------------------------------
    bm_hw = bmesh.new()
    # RR300 rear exhaust shroud + dark inner core
    _bm_add_cyl(bm_hw, 0.165, 0.185, 0.42, 22, loc=(0.0, -1.48, 1.90), rot=(math.pi / 2 - 0.10, 0, 0), mat_idx=3)
    _bm_add_cyl(bm_hw, 0.132, 0.132, 0.45, 20, loc=(0.0, -1.50, 1.90), rot=(math.pi / 2 - 0.10, 0, 0), mat_idx=1)

    # Engine cowl cooling louvers (port & stbd)
    for sd in (-1.0, 1.0):
        lx, ly, lz = sd * 0.36, -1.04, 1.84
        _bm_add_box(bm_hw, 0.015, 0.44, 0.18, loc=(lx - sd * 0.008, ly, lz), mat_idx=1)
        for k in range(6):
            yy = ly - 0.18 + k * (0.36 / 5.0)
            _bm_add_box(bm_hw, 0.022, 0.012, 0.16, loc=(lx + sd * 0.006, yy, lz), rot=(0, 0, sd * 0.45), mat_idx=1)
        # Door handles + LED nose landing lamps
        _bm_add_box(bm_hw, 0.025, 0.13, 0.026, loc=(sd * 0.74, 0.56, 1.14), mat_idx=2)
        _bm_add_box(bm_hw, 0.025, 0.13, 0.026, loc=(sd * 0.72, -0.06, 1.16), mat_idx=2)
        _bm_add_cyl(bm_hw, 0.046, 0.052, 0.045, 16, loc=(sd * 0.10, 2.44, 1.04), rot=(math.pi / 2, 0, 0), mat_idx=2)

    # Pitot tube + belly blade antenna + 3 dorsal blade antennas
    _bm_add_cyl(bm_hw, 0.007, 0.011, 0.30, 8, loc=(0.0, 0.50, 2.44), rot=(math.pi / 2, 0, 0), mat_idx=2)
    _bm_add_box(bm_hw, 0.014, 0.18, 0.16, loc=(0.0, 0.65, 0.44), mat_idx=1)
    for ay, az, ah in ((-2.05, 2.04, 0.28), (-3.05, 2.02, 0.30), (-4.15, 1.98, 0.28)):
        _bm_add_wedge(bm_hw, 0.014, 0.08, ah, taper_x=0.5, taper_z=0.35, loc=(0.0, ay, az), rot=(-0.48, 0, 0), mat_idx=2)

    # Red/white striped tailguard stinger (mat_idx=0 -> mapped to stinger rect on hw atlas)
    _bm_add_tube(bm_hw, [(0.0, -5.70, 1.42), (0.0, -5.98, 1.00), (0.0, -6.28, 0.86), (0.0, -6.64, 0.96)], 0.018, 8, mat_idx=4)

    hw_obj = _bm_to_obj("R66_ExtHardware", bm_hw, [mat_hw, mat_dark, mat_chrome, mat_hw, mat_hw], parent=fus, smooth=True, split_angle=34.0)
    # Map RR300 Exhaust shroud (mat_idx=3) -> [0.02, 0.52, 0.48, 0.98] of hw atlas
    _assign_uv_rect_by_filter(hw_obj, 0.02, 0.52, 0.48, 0.98, filter_fn=lambda f: f.material_index == 3)
    # Map Stinger (mat_idx=4) -> [0.52, 0.52, 0.98, 0.98] of hw atlas (red/white stripes along U)
    me_hw = hw_obj.data
    uv_hw = me_hw.uv_layers.active.data
    for poly in me_hw.polygons:
        if poly.material_index == 4:
            for li in poly.loop_indices:
                co = me_hw.vertices[me_hw.loops[li].vertex_index].co
                u_s = min(max((-co.y - 5.68) / 1.00, 0.0), 1.0)
                uv_hw[li].uv = (0.52 + u_s * 0.46, 0.75)

    # -------------------------------------------------------------------------
    # 5. TEAL-STRUT FIXED SKIDS (Z = 0.0 CONTACT!)
    # -------------------------------------------------------------------------
    bm_gear = bmesh.new()
    # mat slots: 0=teal strut (mat_hw teal rect), 1=skid runner (mat_hw dark rect), 2=dark step/saddle (mat_dark)
    half_track = 1.14
    y_front, y_rear = 1.95, -1.35
    skid_r = 0.044
    strut_top_z = 0.64
    y_sf, y_sr = 1.10, -0.52
    top_hw = 0.60

    for s in (-1.0, 1.0):
        x = s * half_track
        pts = [
            (x, y_rear - 0.16, skid_r + 0.05),
            (x, y_rear, skid_r),
            (x, 0.5 * (y_front + y_rear), skid_r),
            (x, y_front - 0.35, skid_r),
            (x, y_front - 0.08, skid_r + 0.12),
            (x, y_front + 0.14, skid_r + 0.32),
        ]
        _bm_add_tube(bm_gear, pts, skid_r, 12, mat_idx=1)
        for ys in (y_sf, y_sr):
            _bm_add_box(bm_gear, skid_r * 2.1, 0.28, skid_r * 0.45, loc=(x, ys, skid_r * 0.25), mat_idx=2)
            _bm_add_cyl(bm_gear, skid_r * 1.35, skid_r * 1.35, 0.14, 12, loc=(x, ys, skid_r * 1.05), rot=(math.pi / 2, 0, 0), mat_idx=2)
        _bm_add_box(bm_gear, 0.13, 0.58, 0.022, loc=(x - s * 0.03, y_sf + 0.18, strut_top_z * 0.48), mat_idx=2)

    for ys in (y_sf, y_sr):
        pts_c = [
            (-half_track, ys, skid_r + 0.01),
            (-half_track * 0.94, ys, strut_top_z * 0.54),
            (-top_hw, ys, strut_top_z),
            (top_hw, ys, strut_top_z),
            (half_track * 0.94, ys, strut_top_z * 0.54),
            (half_track, ys, skid_r + 0.01),
        ]
        _bm_add_tube(bm_gear, pts_c, skid_r * 0.92, 12, mat_idx=0)
        for s in (-1.0, 1.0):
            _bm_add_box(bm_gear, 0.14, 0.22, 0.12, loc=(s * (top_hw + 0.08), ys, strut_top_z - 0.06), bevel=0.015, mat_idx=2)

    gear_obj = _bm_to_obj("R66_LandingGear", bm_gear, [mat_hw, mat_hw, mat_dark], parent=fus, smooth=True, split_angle=38.0)
    _assign_uv_rect_by_filter(gear_obj, 0.02, 0.02, 0.48, 0.48, filter_fn=lambda f: f.material_index == 0)
    _assign_uv_rect_by_filter(gear_obj, 0.52, 0.02, 0.98, 0.48, filter_fn=lambda f: f.material_index == 1)

    # -------------------------------------------------------------------------
    # 6. MAIN ROTOR (Z=3.43, R=5.03) & PORT TAIL ROTOR (TRP=(-0.28, -6.45, 1.80))
    # -------------------------------------------------------------------------
    H.build_main_rotor(
        hub_loc=(0.0, 0.0, 3.43), n_blades=2, radius=5.03, chord=0.254,
        hub_r=0.16, mast_h=0.64, mat_metal=mat_steel, mat_dark=mat_dark,
        mat_blade=mat_mrotor,
    )
    H.build_tail_rotor(
        hub_loc=(-0.28, -6.45, 1.80), n_blades=2, radius=0.76, chord=0.105,
        mat_metal=mat_steel, mat_dark=mat_dark,
        mat_blade=mat_trotor,
    )
    for obj in bpy.data.objects:
        if obj.type != 'MESH':
            continue
        if obj.name.startswith("MainBlade_"):
            obj.data.materials.clear()
            obj.data.materials.append(mat_mrotor)
            for p in obj.data.polygons:
                p.material_index = 0
        elif obj.name.startswith("TailBlade_"):
            obj.data.materials.clear()
            obj.data.materials.append(mat_trotor)
            for p in obj.data.polygons:
                p.material_index = 0

    # -------------------------------------------------------------------------
    # 7. REQUIRED LIGHT EMPTIES
    # -------------------------------------------------------------------------
    H.make_empty("NavLeft", loc=(-0.74, 0.95, 1.32))
    H.make_empty("NavRight", loc=(0.74, 0.95, 1.32))
    H.make_empty("NavTail", loc=(0.0, -6.50, 1.75))
    H.make_empty("StrobeTop", loc=(0.0, -6.38, 2.70))
    H.make_empty("StrobeBot", loc=(0.0, -0.35, 0.50))
    H.make_empty("LandingLight", loc=(0.0, 2.46, 1.04))

    return {
        "hull_objs": [shell_obj],
        "trim_objs": [tail_obj],
        "jamb_objs": [jambs_obj],
        "int_objs": [int_obj],
        "struct_uv_jobs": [
            (jambs_obj, 0, "charcoal"),
            (int_obj, 0, "liner"),
        ],
    }
