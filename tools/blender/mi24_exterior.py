"""Builds the sculpted, beveled Mil Mi-24V Hind exterior, rotors, gear, turret, gunner cockpit, and troop cabin."""

from __future__ import annotations

import math
import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

import heli_lib as H
import mi24_bake as B


# ---------------------------------------------------------------------------
# BMESH GEOMETRY BUILDERS (ACCUMULATED FOR LOW OBJECT COUNT)
# ---------------------------------------------------------------------------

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


def _bm_add_sphere(bm: bmesh.types.BMesh, r: float, segs: int = 18, rings: int = 10, scale=(1, 1, 1), loc=(0, 0, 0), rot=(0, 0, 0), mat_idx: int = 0) -> None:
    tmp = bmesh.new()
    bmesh.ops.create_uvsphere(tmp, u_segments=segs, v_segments=rings, radius=r)
    bmesh.ops.scale(tmp, vec=scale, verts=tmp.verts)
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


def _bm_add_loft_stations(bm: bmesh.types.BMesh, stations, cap_ends: bool = True, open_top_y=None, bevel_width: float = 0.0, mat_idx: int = 0) -> None:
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
        ym = 0.5 * (ordered[i][0] + ordered[i + 1][0])
        carve_top = open_top_y is not None and (open_top_y[0] <= ym <= open_top_y[1])
        r0, r1 = v_rings[i], v_rings[i + 1]
        for j in range(n_rad):
            if carve_top and (j == 0 or j == n_rad - 1):
                continue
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
    _bm_merge(bm, tmp, mat_idx=mat_idx)


def _bm_add_airfoil(bm: bmesh.types.BMesh, root_le, root_chord: float, tip_le, tip_chord: float, thickness: float = 0.12, axis: str = 'Z', n_prof: int = 20, mat_idx: int = 0) -> None:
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


def _bm_merge(dst: bmesh.types.BMesh, src: bmesh.types.BMesh, mat_idx: int = 0) -> None:
    src.normal_update()
    vmap = {}
    uv_src = src.loops.layers.uv.get("UVMap")
    uv_dst = dst.loops.layers.uv.get("UVMap") or dst.loops.layers.uv.new("UVMap")
    for v in src.verts:
        vmap[v] = dst.verts.new(v.co)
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


def _bm_to_obj(name: str, bm: bmesh.types.BMesh, mats, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), smooth: bool = True, split_angle: float = 34.0, uv_scale: float = 0.5) -> bpy.types.Object:
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    H.ensure_box_uvs_bmesh(bm, scale=uv_scale)
    if smooth and split_angle > 0.0:
        H._apply_edge_split(bm, split_angle)
    mesh = bpy.data.meshes.new(name)
    # CRITICAL: append materials BEFORE bm.to_mesh(mesh), otherwise Blender clamps material_index to 0!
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


def _assign_uv_rect_by_filter(obj: bpy.types.Object, u0: float, v0: float, u1: float, v1: float, filter_fn=None) -> None:
    B.pack_islands_into_rect(obj, u0, v0, u1, v1, angle_limit_deg=66.0, island_margin=0.012, face_filter=filter_fn)


# ---------------------------------------------------------------------------
# CANOPY & GLAZING HELPERS
# ---------------------------------------------------------------------------

def _build_canopy_pair(
    name: str,
    stations,
    mat_glass,
    mat_frame,
    frame_r: float,
    parent,
    skip_frame_stations: tuple[int, ...] = (),
    add_center_post: bool = False,
):
    """Builds smooth multi-station canopy glazing + merged beveled frame arches/rails + solid roof armor."""
    ordered = stations if stations[0][0] <= stations[-1][0] else list(reversed(stations))
    n_st = len(ordered)
    k_half = len(ordered[0][1])

    arcs = []
    for y, hprof in ordered:
        port = [Vector((-x, y, z)) for (x, z) in reversed(hprof[1:])]
        stbd = [Vector((x, y, z)) for (x, z) in hprof]
        arcs.append(port + stbd)
    n_pts = len(arcs[0])
    top_idx = k_half - 1

    bm_glass = bmesh.new()
    bm_frame = bmesh.new()

    for i in range(n_st - 1):
        a0, a1 = arcs[i], arcs[i + 1]
        for j in range(n_pts - 1):
            vs = [bm_glass.verts.new(p) for p in (a0[j], a0[j + 1], a1[j + 1], a1[j])]
            try:
                bm_glass.faces.new(vs)
            except ValueError:
                pass

    for idx in (0, n_st - 1):
        arc = arcs[idx]
        if (arc[0] - arc[-1]).length > 0.08:
            vs = [bm_glass.verts.new(p) for p in (arc if idx == n_st - 1 else list(reversed(arc)))]
            try:
                bm_glass.faces.new(vs)
            except ValueError:
                pass

    bmesh.ops.remove_doubles(bm_glass, verts=bm_glass.verts, dist=0.0005)
    g_obj = _bm_to_obj(name + "_CanopyGlass", bm_glass, mat_glass, parent=parent, smooth=True, split_angle=45.0)

    def _add_polyline(pts, half_t):
        for k in range(len(pts) - 1):
            p0, p1 = pts[k], pts[k + 1]
            d = p1 - p0
            L = d.length
            if L < 1e-4:
                continue
            tg = d / L
            up = Vector((0, 0, 1)) if abs(tg.z) < 0.9 else Vector((1, 0, 0))
            rx = tg.cross(up).normalized()
            rz = rx.cross(tg).normalized()
            mid = (p0 + p1) * 0.5
            basis = Matrix((rx, tg, rz)).transposed().to_4x4()
            tmp = bmesh.new()
            bmesh.ops.create_cube(tmp, size=1.0)
            bmesh.ops.scale(tmp, vec=(half_t * 2.0, L + half_t * 1.3, half_t * 2.0), verts=tmp.verts)
            bmesh.ops.bevel(tmp, geom=tmp.edges[:], offset=half_t * 0.28, segments=2, affect='EDGES', clamp_overlap=True)
            bmesh.ops.transform(tmp, matrix=Matrix.Translation(mid) @ basis, verts=tmp.verts)
            _bm_merge(bm_frame, tmp, mat_idx=0)

    for i, arc in enumerate(arcs):
        if i in skip_frame_stations:
            continue
        _add_polyline(arc, frame_r * 1.15)

    for j in range(n_pts):
        if (not add_center_post) and j == top_idx:
            continue
        rail_pts = [arcs[i][j] for i in range(n_st)]
        r_mult = 1.25 if j in (0, n_pts - 1) else 0.94
        _add_polyline(rail_pts, frame_r * r_mult)

    f_obj = _bm_to_obj(name + "_CanopyFrame", bm_frame, mat_frame, parent=parent, smooth=True, split_angle=35.0)
    return g_obj, f_obj


# ---------------------------------------------------------------------------
# MAIN EXTERIOR BUILDER
# ---------------------------------------------------------------------------

def build_mi24_exterior(mats: dict) -> dict:
    """Builds sculpted Mi-24V exterior, rotors, gear, turret, gunner cockpit, and troop cabin.

    Returns dict containing `hull_objs` (for Cycles AO baking) and key node references.
    """
    mat_hull = mats["hull"]
    mat_trim = mats["trim"]
    mat_struct = mats["struct"]
    mat_panels = mats["panels"]
    mat_dark = mats["dark"]
    mat_steel = mats["steel"]
    mat_soot = mats["soot"]
    mat_rotor = mats["rotor"]
    mat_tire = mats["tire"]
    mat_glass = mats["glass"]
    mat_lens = mats["lens"]

    fus = H.make_empty("Fuselage")

    # =========================================================================
    # 1. SCULPTED MULTI-CHINE DOUBLE-BUBBLE FUSELAGE + ENGINE DOGHOUSE + PZU
    # =========================================================================
    bm_hull = bmesh.new()

    # Smooth 20-station double-bubble Hind hull (y = -2.65 aft boom transition .. +7.26 nose cone)
    hull_st = [
        (-2.65, [(0.0, 2.74), (0.38, 2.70), (0.54, 2.30), (0.48, 1.80), (0.32, 1.66), (0.0, 1.64)]),
        (-2.25, [(0.0, 2.82), (0.52, 2.78), (0.72, 2.34), (0.70, 1.48), (0.50, 1.24), (0.0, 1.22)]),
        (-1.85, [(0.0, 2.88), (0.66, 2.84), (0.90, 2.36), (0.88, 1.32), (0.64, 1.06), (0.0, 1.04)]),
        (-1.20, [(0.0, 2.94), (0.74, 2.90), (0.98, 2.38), (0.98, 1.20), (0.74, 0.90), (0.0, 0.86)]),
        (-0.45, [(0.0, 2.96), (0.76, 2.92), (1.00, 2.40), (1.00, 1.18), (0.76, 0.88), (0.0, 0.86)]),
        (0.65,  [(0.0, 2.96), (0.76, 2.92), (1.00, 2.40), (1.00, 1.18), (0.76, 0.88), (0.0, 0.86)]),
        (1.65,  [(0.0, 2.92), (0.73, 2.88), (0.97, 2.36), (0.96, 1.18), (0.72, 0.88), (0.0, 0.86)]),
        (2.15,  [(0.0, 2.74), (0.69, 2.70), (0.91, 2.30), (0.90, 1.20), (0.66, 0.90), (0.0, 0.88)]),
        (2.55,  [(0.0, 2.48), (0.64, 2.48), (0.84, 2.24), (0.84, 1.24), (0.62, 0.92), (0.0, 0.90)]),
        (3.25,  [(0.0, 2.45), (0.61, 2.45), (0.79, 2.21), (0.79, 1.26), (0.58, 0.94), (0.0, 0.92)]),
        (3.90,  [(0.0, 2.42), (0.58, 2.42), (0.74, 2.18), (0.74, 1.28), (0.54, 0.96), (0.0, 0.94)]),
        (4.45,  [(0.0, 2.28), (0.56, 2.26), (0.71, 2.04), (0.70, 1.30), (0.51, 0.99), (0.0, 0.97)]),
        (4.95,  [(0.0, 2.10), (0.53, 2.09), (0.67, 1.90), (0.65, 1.32), (0.47, 1.03), (0.0, 1.01)]),
        (5.50,  [(0.0, 1.99), (0.48, 1.98), (0.62, 1.80), (0.60, 1.34), (0.43, 1.07), (0.0, 1.05)]),
        (5.95,  [(0.0, 1.92), (0.43, 1.92), (0.57, 1.72), (0.55, 1.36), (0.39, 1.11), (0.0, 1.09)]),
        (6.40,  [(0.0, 1.79), (0.38, 1.78), (0.49, 1.61), (0.46, 1.35), (0.33, 1.16), (0.0, 1.14)]),
        (6.72,  [(0.0, 1.68), (0.33, 1.66), (0.42, 1.50), (0.39, 1.34), (0.27, 1.20), (0.0, 1.18)]),
        (7.02,  [(0.0, 1.54), (0.24, 1.52), (0.30, 1.41), (0.26, 1.32), (0.18, 1.24), (0.0, 1.23)]),
        (7.24,  [(0.0, 1.40), (0.07, 1.39), (0.09, 1.36), (0.07, 1.32), (0.04, 1.29), (0.0, 1.28)]),
    ]
    _bm_add_loft_stations(bm_hull, hull_st, cap_ends=True, open_top_y=(2.52, 6.58), bevel_width=0.015, mat_idx=0)

    # Armored side cheek plates + troop cabin door bezels/step rails + recessed porthole frames (hull material=0, dark=1, steel=2)
    for sd in (-1.0, 1.0):
        # Cockpit/gunner side armor cheek plates (tucked flush against fuselage curve)
        _bm_add_box(bm_hull, 0.032, 1.85, 0.32, loc=(sd * 0.69, 3.65, 2.00), rot=(0.0, sd * 0.14, -sd * 0.06), bevel=0.009, mat_idx=0)
        _bm_add_box(bm_hull, 0.028, 1.32, 0.26, loc=(sd * 0.52, 5.50, 1.66), rot=(0.0, sd * 0.14, -sd * 0.12), bevel=0.008, mat_idx=0)
        # Split clamshell troop cabin door frames, hinges, latch handle & folding step
        _bm_add_box(bm_hull, 0.038, 1.68, 0.055, loc=(sd * 1.00, 0.20, 1.56), bevel=0.008, mat_idx=0)
        _bm_add_box(bm_hull, 0.038, 1.68, 0.045, loc=(sd * 1.00, 0.20, 2.30), bevel=0.008, mat_idx=0)
        _bm_add_box(bm_hull, 0.038, 0.050, 0.76, loc=(sd * 1.00, -0.62, 1.93), bevel=0.008, mat_idx=0)
        _bm_add_box(bm_hull, 0.038, 0.050, 0.76, loc=(sd * 1.00, 1.02, 1.93), bevel=0.008, mat_idx=0)
        _bm_add_box(bm_hull, 0.042, 0.14, 0.035, loc=(sd * 1.01, 0.52, 1.66), bevel=0.005, mat_idx=2)
        _bm_add_box(bm_hull, 0.15, 0.76, 0.036, loc=(sd * 0.96, 0.25, 1.08), bevel=0.006, mat_idx=1)
        _bm_add_tube(bm_hull, [(sd * 0.98, -0.10, 1.08), (sd * 1.03, -0.10, 0.90), (sd * 1.03, 0.60, 0.90), (sd * 0.98, 0.60, 1.08)], 0.013, 8, mat_idx=2)
        # 3 beveled rectangular troop cabin porthole window frames + recessed jambs
        for yp in (-0.85, 0.15, 1.15):
            # Outer raised bezel (hollow 4-bar frame so glass sits recessed!)
            _bm_add_box(bm_hull, 0.042, 0.44, 0.045, loc=(sd * 0.995, yp, 2.13), bevel=0.006, mat_idx=0)
            _bm_add_box(bm_hull, 0.042, 0.44, 0.045, loc=(sd * 0.995, yp, 1.79), bevel=0.006, mat_idx=0)
            _bm_add_box(bm_hull, 0.042, 0.045, 0.34, loc=(sd * 0.995, yp - 0.195, 1.96), bevel=0.006, mat_idx=0)
            _bm_add_box(bm_hull, 0.042, 0.045, 0.34, loc=(sd * 0.995, yp + 0.195, 1.96), bevel=0.006, mat_idx=0)

    # Recessed Wheel Wells (belly frames/cavities for Nose & Main gear)
    # Nose wheel well bezel + recessed dark ceiling
    _bm_add_box(bm_hull, 0.48, 0.92, 0.16, loc=(0.0, 4.45, 0.99), bevel=0.012, mat_idx=1)
    for sd in (-1.0, 1.0):
        _bm_add_box(bm_hull, 0.42, 0.72, 0.18, loc=(sd * 1.02, -0.45, 1.04), bevel=0.015, mat_idx=1)

    # Twin TV3-117 Engine Doghouse (8 sculpted stations)
    eng_st = [
        (-2.55, [(0.0, 3.12), (0.28, 3.10), (0.38, 2.90), (0.30, 2.74), (0.0, 2.74)]),
        (-1.85, [(0.0, 3.48), (0.54, 3.44), (0.76, 3.14), (0.68, 2.84), (0.0, 2.84)]),
        (-1.10, [(0.0, 3.68), (0.66, 3.64), (0.90, 3.28), (0.82, 2.86), (0.0, 2.86)]),
        (-0.15, [(0.0, 3.76), (0.70, 3.72), (0.96, 3.34), (0.88, 2.88), (0.0, 2.88)]),
        (0.85,  [(0.0, 3.74), (0.69, 3.70), (0.95, 3.32), (0.87, 2.88), (0.0, 2.88)]),
        (1.65,  [(0.0, 3.66), (0.65, 3.62), (0.89, 3.26), (0.81, 2.86), (0.0, 2.86)]),
        (2.38,  [(0.0, 3.50), (0.58, 3.46), (0.80, 3.16), (0.72, 2.84), (0.0, 2.84)]),
        (2.68,  [(0.0, 3.22), (0.48, 3.20), (0.60, 3.04), (0.52, 2.88), (0.0, 2.88)]),
    ]
    _bm_add_loft_stations(bm_hull, eng_st, cap_ends=True, bevel_width=0.014, mat_idx=0)

    # Twin bulbous PZU dust-separator domes, splitter vanes, intake collars, louvers & VR-24 oil cooler
    for sd in (-1.0, 1.0):
        cx = sd * 0.44
        _bm_add_cyl(bm_hull, 0.37, 0.39, 0.28, 24, loc=(cx, 2.54, 3.26), rot=(math.pi / 2, 0, 0), bevel_ends=0.01, mat_idx=2)
        _bm_add_cyl(bm_hull, 0.31, 0.31, 0.08, 22, loc=(cx, 2.66, 3.26), rot=(math.pi / 2, 0, 0), mat_idx=1)
        _bm_add_sphere(bm_hull, 0.35, 24, 14, scale=(1.0, 0.68, 1.0), loc=(cx, 2.76, 3.26), mat_idx=0)
        _bm_add_cyl(bm_hull, 0.365, 0.365, 0.045, 24, loc=(cx, 2.72, 3.26), rot=(math.pi / 2, 0, 0), cap=False, mat_idx=2)
        # PZU central splitter vane & intake bypass lip
        _bm_add_box(bm_hull, 0.025, 0.14, 0.42, loc=(cx, 2.80, 3.26), bevel=0.005, mat_idx=1)
        _bm_add_box(bm_hull, 0.42, 0.14, 0.025, loc=(cx, 2.80, 3.26), bevel=0.005, mat_idx=1)
        # Side engine cooling louvers (beveled frame + 7 angled slats)
        lx, ly, lz = sd * 0.94, 1.45, 3.26
        _bm_add_box(bm_hull, 0.03, 0.80, 0.34, loc=(lx - sd * 0.01, ly, lz), bevel=0.005, mat_idx=1)
        for k in range(7):
            yy = ly - 0.32 + k * (0.64 / 6.0)
            _bm_add_box(bm_hull, 0.045, 0.016, 0.28, loc=(lx + sd * 0.012, yy, lz), rot=(0, 0, sd * 0.42), mat_idx=0)

    # Dorsal VR-24 oil cooler fairing + recessed fan grille
    _bm_add_box(bm_hull, 0.62, 0.96, 0.44, loc=(0.0, -1.25, 3.72), bevel=0.024, mat_idx=0)
    _bm_add_box(bm_hull, 0.50, 0.06, 0.32, loc=(0.0, -0.77, 3.72), bevel=0.006, mat_idx=1)
    for k in range(5):
        _bm_add_box(bm_hull, 0.46, 0.02, 0.016, loc=(0.0, -0.74, 3.60 + k * 0.06), mat_idx=2)

    # Upturned exhaust ducts & baffled EVU IR suppressors (mat_idx=3 soot)
    for sd in (-1.0, 1.0):
        _bm_add_cyl(bm_hull, 0.20, 0.23, 0.66, 20, loc=(sd * 0.96, 0.40, 3.18), rot=(0.12, math.pi / 2 - sd * 0.28, -sd * 0.44), bevel_ends=0.012, mat_idx=3)
        _bm_add_box(bm_hull, 0.36, 1.18, 0.42, loc=(sd * 1.05, -0.05, 3.12), bevel=0.030, mat_idx=3)
        _bm_add_box(bm_hull, 0.06, 0.92, 0.32, loc=(sd * 1.22, -0.08, 3.12), bevel=0.008, mat_idx=1)
        for k in range(5):
            _bm_add_box(bm_hull, 0.05, 0.020, 0.28, loc=(sd * 1.25, -0.42 + k * 0.17, 3.12), rot=(0, 0, sd * 0.45), mat_idx=3)

    # Starboard Raduga-Sh pod + port FLIR dome + port cheek landing light + pitot boom + antennas
    _bm_add_box(bm_hull, 0.32, 0.58, 0.30, loc=(0.32, 5.82, 1.12), bevel=0.042, mat_idx=0)
    _bm_add_cyl(bm_hull, 0.105, 0.115, 0.06, 18, loc=(0.32, 6.10, 1.12), rot=(math.pi / 2, 0, 0), cap=False, mat_idx=1)
    _bm_add_sphere(bm_hull, 0.20, 20, 12, loc=(-0.22, 5.88, 1.04), mat_idx=1)
    _bm_add_cyl(bm_hull, 0.105, 0.115, 0.09, 18, loc=(-0.585, 5.20, 1.23), rot=(math.pi / 2 + 0.18, 0, -0.16), mat_idx=2)
    # Air-data pitot boom + pitch/yaw vanes
    _bm_add_cyl(bm_hull, 0.012, 0.022, 1.32, 10, loc=(0.34, 7.06, 1.62), rot=(math.pi / 2 + 0.16, 0, -0.08), mat_idx=2)
    _bm_add_box(bm_hull, 0.16, 0.08, 0.010, loc=(0.38, 7.56, 1.72), bevel=0.002, mat_idx=2)
    _bm_add_box(bm_hull, 0.010, 0.08, 0.16, bevel=0.002, loc=(0.38, 7.56, 1.72), mat_idx=2)

    hull_obj = _bm_to_obj("Mi24_MainHull", bm_hull, [mat_hull, mat_dark, mat_steel, mat_soot], parent=fus, smooth=True, split_angle=32.0)

    # Unwrap Mi24_MainHull non-overlapping into [0,1] respecting camo (v in [0.34,0.98]) and sky-blue belly (v in [0.02,0.26])
    def _is_hull_belly(f):
        c = f.calc_center_median()
        return (f.material_index == 0) and (c.z < (1.18 + max(0.0, c.y - 4.4) * 0.055) or f.normal.z < -0.32)

    _assign_uv_rect_by_filter(
        hull_obj, 0.02, 0.02, 0.72, 0.26,
        filter_fn=_is_hull_belly,
    )
    _assign_uv_rect_by_filter(
        hull_obj, 0.02, 0.34, 0.49, 0.98,
        filter_fn=lambda f: (f.material_index == 0) and not _is_hull_belly(f) and (f.calc_center_median().x <= 0.0),
    )
    _assign_uv_rect_by_filter(
        hull_obj, 0.51, 0.34, 0.98, 0.98,
        filter_fn=lambda f: (f.material_index == 0) and not _is_hull_belly(f) and (f.calc_center_median().x > 0.0),
    )

    # Cabin porthole glass panes (name contains "Glass" -> transparent in Godot)
    for tag, sd in (("L", -1.0), ("R", 1.0)):
        bm_win = bmesh.new()
        for yp in (-0.85, 0.15, 1.15):
            _bm_add_box(bm_win, 0.016, 0.35, 0.27, loc=(sd * 0.995, yp, 1.96), mat_idx=0)
        _bm_to_obj(f"Mi24_CabinWinGlass_{tag}", bm_win, mat_glass, parent=fus, smooth=False, split_angle=0.0)

    # Optical lenses (Raduga-Sh + port cheek landing light)
    bm_lens = bmesh.new()
    _bm_add_cyl(bm_lens, 0.088, 0.088, 0.04, 16, loc=(0.32, 6.12, 1.12), rot=(math.pi / 2, 0, 0), mat_idx=0)
    _bm_add_cyl(bm_lens, 0.084, 0.084, 0.02, 16, loc=(-0.595, 5.24, 1.22), rot=(math.pi / 2 + 0.18, 0, -0.16), mat_idx=0)
    _bm_to_obj("Mi24_ExtLenses", bm_lens, mat_lens, parent=fus, smooth=True, split_angle=35.0)

    # =========================================================================
    # 2. STEPPED TANDEM CANOPIES + WIPERS
    # =========================================================================
    gunner_st = [
        (4.52, [(0.0, 2.66), (0.36, 2.64), (0.58, 2.40), (0.64, 2.10)]),
        (5.55, [(0.0, 2.62), (0.34, 2.60), (0.56, 2.36), (0.60, 1.96)]),
        (6.28, [(0.0, 2.22), (0.28, 2.20), (0.44, 2.02), (0.48, 1.76)]),
        (6.60, [(0.0, 1.76), (0.20, 1.76), (0.32, 1.70), (0.36, 1.66)]),
    ]
    _build_canopy_pair("Mi24_Gunner", gunner_st, mat_glass, mat_trim, frame_r=0.022, parent=fus)

    # Exact CANOPY_STATIONS match for pilot bubble canopy (SPEC §4.2 / test_mi24_cockpit §5a)
    pilot_st = [
        (2.42, [(0.0, 3.28), (0.40, 3.26), (0.66, 2.96), (0.72, 2.44)]),
        (3.85, [(0.0, 3.24), (0.38, 3.22), (0.62, 2.92), (0.68, 2.40)]),
        (4.36, [(0.0, 2.92), (0.34, 2.90), (0.54, 2.70), (0.60, 2.34)]),
        (4.66, [(0.0, 2.52), (0.28, 2.52), (0.44, 2.46), (0.50, 2.32)]),
    ]
    _build_canopy_pair("Mi24_Pilot", pilot_st, mat_glass, mat_trim, frame_r=0.024, parent=fus, skip_frame_stations=(1,))
    for fn in ("Mi24_Gunner_CanopyFrame", "Mi24_Pilot_CanopyFrame"):
        fo = bpy.data.objects.get(fn)
        if fo:
            _assign_uv_rect_by_filter(fo, 0.03, 0.44, 0.48, 0.96)

    # Pilot canopy periscope & roof armor strip
    bm_peri = bmesh.new()
    _bm_add_box(bm_peri, 0.14, 0.24, 0.14, loc=(0.34, 3.85, 3.29), bevel=0.015, mat_idx=0)
    _bm_to_obj("Mi24_Pilot_PeriscopeFrame", bm_peri, mat_dark, parent=fus, smooth=True, split_angle=35.0)

    # Animated wipers (pivoted at windscreen lower edges)
    bm_wp = bmesh.new()
    _bm_add_box(bm_wp, 0.014, 0.016, 0.36, loc=(0.0, 0.13, 0.18), rot=(-0.62, 0.0, 0.0), bevel=0.003, mat_idx=0)
    _bm_add_box(bm_wp, 0.024, 0.018, 0.028, loc=(0.0, 0.0, 0.0), bevel=0.004, mat_idx=0)
    _bm_to_obj("Mi24_Wiper_Pilot", bm_wp, mat_dark, parent=fus, loc=(0.0, 4.58, 2.56))

    bm_wg = bmesh.new()
    _bm_add_box(bm_wg, 0.014, 0.016, 0.34, loc=(0.0, 0.11, 0.17), rot=(-0.58, 0.0, 0.0), bevel=0.003, mat_idx=0)
    _bm_add_box(bm_wg, 0.022, 0.018, 0.026, loc=(0.0, 0.0, 0.0), bevel=0.004, mat_idx=0)
    _bm_to_obj("Mi24_Wiper_Gunner", bm_wg, mat_dark, parent=fus, loc=(0.0, 6.46, 1.84))

    # =========================================================================
    # 3. ASYMMETRIC TAIL BOOM & EMPENNAGE + STUB WINGS + ORDNANCE
    # =========================================================================
    bm_tail = bmesh.new()
    # Extended -0.73 m aft to match real Mi-24 mast-to-tail-rotor separation (~10.83 m, +217 mm planar rotor clearance)
    boom_st = [
        (-10.41, [(0.0, 2.68), (0.17, 2.66), (0.25, 2.42), (0.18, 2.20), (0.0, 2.18)]),
        (-8.35, [(0.0, 2.71), (0.22, 2.69), (0.33, 2.38), (0.24, 2.09), (0.0, 2.07)]),
        (-6.10, [(0.0, 2.75), (0.29, 2.72), (0.43, 2.34), (0.31, 1.96), (0.0, 1.94)]),
        (-4.10, [(0.0, 2.79), (0.35, 2.76), (0.51, 2.29), (0.38, 1.80), (0.0, 1.77)]),
        (-2.45, [(0.0, 2.82), (0.40, 2.78), (0.58, 2.24), (0.44, 1.66), (0.0, 1.62)]),
    ]
    _bm_add_loft_stations(bm_tail, boom_st, cap_ends=True, bevel_width=0.012, mat_idx=0)
    spine_st = [
        (-9.93, [(0.0, 2.84), (0.10, 2.82), (0.12, 2.66), (0.0, 2.66)]),
        (-6.10, [(0.0, 2.92), (0.12, 2.90), (0.14, 2.74), (0.0, 2.74)]),
        (-2.55, [(0.0, 3.00), (0.14, 2.98), (0.16, 2.80), (0.0, 2.80)]),
    ]
    _bm_add_loft_stations(bm_tail, spine_st, cap_ends=True, bevel_width=0.008, mat_idx=0)
    _bm_add_airfoil(bm_tail, (0.0, -9.58, 2.42), 1.38, (0.0, -10.88, 4.48), 0.74, thickness=0.14, axis='X', mat_idx=0)
    _bm_add_airfoil(bm_tail, (0.28, -8.35, 2.38), 0.88, (1.72, -8.60, 2.38), 0.56, thickness=0.11, axis='Z', mat_idx=0)
    _bm_add_airfoil(bm_tail, (-0.28, -8.35, 2.38), 0.88, (-1.72, -8.60, 2.38), 0.56, thickness=0.11, axis='Z', mat_idx=0)
    # ASO-2V chaff dispensers, HF towel-bar antenna, tail skid, 90-deg gearbox fairing
    for sd in (-1.0, 1.0):
        _bm_add_box(bm_tail, 0.14, 0.44, 0.18, loc=(sd * 0.46, -4.15, 2.18), bevel=0.012, mat_idx=0)
        _bm_add_box(bm_tail, 0.025, 0.38, 0.13, loc=(sd * 0.525, -4.15, 2.18), mat_idx=1)
    _bm_add_tube(bm_tail, [(0.40, -7.30, 2.45), (0.54, -7.22, 2.45), (0.54, -3.88, 2.45), (0.40, -3.80, 2.45)], 0.011, 8, mat_idx=1)
    _bm_add_tube(bm_tail, [(0.0, -9.63, 2.22), (0.0, -10.08, 1.48), (0.0, -10.38, 2.20)], 0.042, 8, mat_idx=2)
    _bm_add_cyl(bm_tail, 0.13, 0.15, 0.44, 14, loc=(-0.18, -10.68, 4.20), rot=(0, math.pi / 2, 0), mat_idx=1)
    _bm_add_cyl(bm_tail, 0.045, 0.045, 0.24, 12, loc=(-0.32, -10.68, 4.20), rot=(0, math.pi / 2, 0), mat_idx=2)

    # Flush tailboom emblem plates (Red Star aft at y=-6.40, Bort '24' fwd at y=-3.40; mat_idx=0 -> mapped to emblem quadrant)
    for sd in (-1.0, 1.0):
        # At y=-6.40, boom center z=2.36, half-width ~0.405 with taper ~0.048 rad
        _bm_add_box(bm_tail, 0.008, 0.44, 0.40, loc=(sd * 0.402, -6.40, 2.38), rot=(0.0, 0.0, -sd * 0.048), bevel=0.002, mat_idx=0)
        # At y=-3.35, boom center z=2.24, half-width ~0.53 with taper ~0.046 rad
        _bm_add_box(bm_tail, 0.008, 0.36, 0.36, loc=(sd * 0.525, -3.35, 2.32), rot=(0.0, 0.0, -sd * 0.046), bevel=0.002, mat_idx=0)

    tail_obj = _bm_to_obj("Mi24_TailEmpennage", bm_tail, [mat_trim, mat_dark, mat_steel], parent=fus, smooth=True, split_angle=34.0)
    def _is_star_plate(f):
        c = f.calc_center_median()
        return f.material_index == 0 and abs(c.x) > 0.36 and -6.66 < c.y < -6.14 and 2.15 < c.z < 2.62 and abs(f.normal.x) > 0.85
    def _is_bort_plate(f):
        c = f.calc_center_median()
        return f.material_index == 0 and abs(c.x) > 0.48 and -3.56 < c.y < -3.14 and 2.10 < c.z < 2.54 and abs(f.normal.x) > 0.85
    _assign_uv_rect_by_filter(tail_obj, 0.02, 0.04, 0.96, 0.36, filter_fn=lambda f: not _is_star_plate(f) and not _is_bort_plate(f) and (f.normal.z < -0.35 or f.calc_center_median().z < 2.15))
    _assign_uv_rect_by_filter(tail_obj, 0.03, 0.44, 0.49, 0.96, filter_fn=lambda f: not _is_star_plate(f) and not _is_bort_plate(f) and not (f.normal.z < -0.35 or f.calc_center_median().z < 2.15))
    # Map outward emblem faces to clean star & bort '24' rects in mi24_trim top-right quadrant
    me_t = tail_obj.data
    uv_t = me_t.uv_layers.active.data
    for poly in me_t.polygons:
        c = poly.center
        nx = poly.normal.x
        is_star = poly.material_index == 0 and abs(c.x) > 0.36 and -6.66 < c.y < -6.14 and 2.15 < c.z < 2.62 and abs(nx) > 0.85
        is_bort = poly.material_index == 0 and abs(c.x) > 0.48 and -3.56 < c.y < -3.14 and 2.10 < c.z < 2.54 and abs(nx) > 0.85
        if is_star:
            u0, v0, u1, v1 = 0.555, 0.555, 0.765, 0.965
            yc, zc, hy, hz = -6.40, 2.38, 0.21, 0.19
        elif is_bort:
            u0, v0, u1, v1 = 0.795, 0.555, 0.965, 0.965
            yc, zc, hy, hz = -3.35, 2.32, 0.17, 0.17
        else:
            continue
        flip_u = 1.0 if nx > 0 else -1.0
        for li in poly.loop_indices:
            co = me_t.vertices[me_t.loops[li].vertex_index].co
            tu = 0.5 + flip_u * ((co.y - yc) / (2.0 * hy))
            tv = 0.5 + ((co.z - zc) / (2.0 * hz))
            uv_t[li].uv = (u0 + max(0.0, min(1.0, tu)) * (u1 - u0), v0 + max(0.0, min(1.0, tv)) * (v1 - v0))

    # 12-deg Anhedral NACA Stub Wings + 4 BD3-57KrVM Pylons + B-8V20 Rocket Pods + 9M114 Shturm
    bm_wing = bmesh.new()
    for sd in (-1.0, 1.0):
        _bm_add_airfoil(bm_wing, (sd * 0.94, 0.88, 2.38), 1.78, (sd * 3.32, 0.32, 1.88), 1.16, thickness=0.12, axis='Z', mat_idx=0)
        # Wing-root fillet fairing
        _bm_add_box(bm_wing, 0.24, 1.65, 0.26, loc=(sd * 0.98, 0.02, 2.36), bevel=0.04, mat_idx=0)
        # Wingtip launch rail endplate
        _bm_add_box(bm_wing, 0.09, 1.24, 0.52, loc=(sd * 3.34, -0.22, 1.78), bevel=0.015, mat_idx=0)
        # 2 pylons per wing (4 total underwing pylons)
        for idx, (xp, zp) in enumerate(((1.68, 2.04), (2.48, 1.86))):
            _bm_add_box(bm_wing, 0.11, 0.96, 0.34, loc=(sd * xp, -0.05, zp), bevel=0.018, mat_idx=1)
            # Sway braces
            for dy in (-0.30, 0.30):
                _bm_add_box(bm_wing, 0.24, 0.04, 0.06, loc=(sd * xp, -0.05 + dy, zp - 0.14), bevel=0.005, mat_idx=1)
            # B-8V20 20-tube rocket pod on each pylon
            px, py, pz = sd * xp, -0.02, zp - 0.34
            _bm_add_cyl(bm_wing, 0.235, 0.235, 1.78, 20, loc=(px, py, pz), rot=(math.pi / 2, 0, 0), bevel_ends=0.01, mat_idx=2)
            _bm_add_cyl(bm_wing, 0.145, 0.235, 0.34, 20, loc=(px, py + 1.06, pz), rot=(math.pi / 2, 0, 0), mat_idx=2)
            _bm_add_cyl(bm_wing, 0.235, 0.165, 0.26, 20, loc=(px, py - 1.02, pz), rot=(math.pi / 2, 0, 0), mat_idx=1)
            _bm_add_cyl(bm_wing, 0.140, 0.140, 0.04, 16, loc=(px, py + 1.22, pz), rot=(math.pi / 2, 0, 0), mat_idx=1)
            # 20 recessed rocket launch tubes (inner 8 + outer 12)
            for k in range(8):
                a = k * math.tau / 8.0
                _bm_add_cyl(bm_wing, 0.024, 0.024, 0.07, 8, loc=(px + math.cos(a) * 0.07, py + 1.23, pz + math.sin(a) * 0.07), rot=(math.pi / 2, 0, 0), mat_idx=1)
            for k in range(12):
                a = k * math.tau / 12.0
                _bm_add_cyl(bm_wing, 0.022, 0.022, 0.07, 8, loc=(px + math.cos(a) * 0.13, py + 1.18, pz + math.sin(a) * 0.13), rot=(math.pi / 2, 0, 0), mat_idx=1)

        # Dual 9M114 Shturm ATGM canisters per wingtip
        sx, sy, sz = sd * 3.38, -0.08, 1.54
        _bm_add_box(bm_wing, 0.36, 0.92, 0.065, loc=(sx, sy, sz + 0.055), bevel=0.008, mat_idx=1)
        for dx in (-0.115, 0.115):
            _bm_add_cyl(bm_wing, 0.074, 0.074, 1.88, 14, loc=(sx + dx, sy, sz - 0.05), rot=(math.pi / 2, 0, 0), mat_idx=0)
            for yb in (-0.65, 0.0, 0.65):
                _bm_add_cyl(bm_wing, 0.081, 0.081, 0.06, 14, loc=(sx + dx, sy + yb, sz - 0.05), rot=(math.pi / 2, 0, 0), mat_idx=1)
            _bm_add_cyl(bm_wing, 0.078, 0.078, 0.07, 14, loc=(sx + dx, sy + 0.96, sz - 0.05), rot=(math.pi / 2, 0, 0), mat_idx=1)
            _bm_add_cyl(bm_wing, 0.078, 0.078, 0.07, 14, loc=(sx + dx, sy - 0.96, sz - 0.05), rot=(math.pi / 2, 0, 0), mat_idx=1)

    wing_obj = _bm_to_obj("Mi24_StubWings", bm_wing, [mat_trim, mat_dark, mat_steel], parent=fus, smooth=True, split_angle=34.0)
    _assign_uv_rect_by_filter(wing_obj, 0.02, 0.04, 0.96, 0.34, filter_fn=lambda f: f.normal.z < -0.25)
    _assign_uv_rect_by_filter(wing_obj, 0.03, 0.44, 0.49, 0.96, filter_fn=lambda f: f.normal.z >= -0.25)

    # =========================================================================
    # 4. ARTICULATED CHIN TURRET (YaKB-12.7 4-BARREL ROTARY CANNON)
    # =========================================================================
    tyaw = H.make_empty("Mi24_TurretYaw", loc=(0.04, 6.45, 1.18), parent=fus)
    bm_ty = bmesh.new()
    _bm_add_cyl(bm_ty, 0.17, 0.19, 0.16, 18, loc=(0.0, 0.0, 0.06), bevel_ends=0.015, mat_idx=0)
    _bm_to_obj("Mi24_TurretYawMesh", bm_ty, mat_dark, parent=tyaw)

    tpitch = H.make_empty("Mi24_TurretPitch", loc=(0.0, 0.04, -0.02), parent=tyaw)
    bm_tp = bmesh.new()
    _bm_add_box(bm_tp, 0.30, 0.42, 0.24, loc=(0.0, 0.05, 0.0), bevel=0.045, mat_idx=0)
    _bm_add_cyl(bm_tp, 0.09, 0.11, 0.16, 14, loc=(0.0, 0.24, 0.0), rot=(math.pi / 2, 0, 0), mat_idx=0)
    _bm_to_obj("Mi24_TurretPitchMesh", bm_tp, mat_dark, parent=tpitch)

    bm_tb = bmesh.new()
    for k in range(4):
        a = k * math.pi / 2.0
        _bm_add_cyl(bm_tb, 0.015, 0.016, 0.94, 10, loc=(math.cos(a) * 0.038, 0.47, math.sin(a) * 0.038), rot=(math.pi / 2, 0, 0), mat_idx=0)
    _bm_add_cyl(bm_tb, 0.062, 0.062, 0.075, 14, loc=(0.0, 0.85, 0.0), rot=(math.pi / 2, 0, 0), mat_idx=1)
    _bm_add_cyl(bm_tb, 0.058, 0.058, 0.05, 14, loc=(0.0, 0.50, 0.0), rot=(math.pi / 2, 0, 0), mat_idx=1)
    _bm_to_obj("Mi24_TurretBarrels", bm_tb, [mat_steel, mat_dark], parent=tpitch, loc=(0.0, 0.22, 0.0))

    # =========================================================================
    # 5. RETRACTABLE TRICYCLE GEAR + HINGED OPEN GEAR DOORS (Z=0 GROUND CONTACT)
    # =========================================================================
    # Hinged gear bay doors in OPEN (gear-down) pose
    bm_gdn = bmesh.new()
    _bm_add_box(bm_gdn, 0.36, 0.58, 0.025, loc=(0.0, -0.29, -0.14), rot=(1.38, 0.0, 0.0), bevel=0.005, mat_idx=0)
    gdn_obj = _bm_to_obj("Mi24_GearDoor_Nose", bm_gdn, mat_hull, parent=fus, loc=(0.0, 4.95, 0.90))
    _assign_uv_rect_by_filter(gdn_obj, 0.74, 0.02, 0.82, 0.24)

    gd_lr = []
    for tag, sd, u_span in (("Mi24_GearDoor_Left", -1.0, (0.83, 0.90)), ("Mi24_GearDoor_Right", 1.0, (0.91, 0.98))):
        bm_gd = bmesh.new()
        _bm_add_box(bm_gd, 0.025, 0.62, 0.34, loc=(0.0, 0.0, -0.17), rot=(0.0, sd * 0.15, 0.0), bevel=0.006, mat_idx=0)
        gd_obj = _bm_to_obj(tag, bm_gd, mat_hull, parent=fus, loc=(sd * 1.35, -0.45, 0.98))
        _assign_uv_rect_by_filter(gd_obj, u_span[0], 0.02, u_span[1], 0.24)
        gd_lr.append(gd_obj)

    # Nose Gear (loc (0, 4.45, 0.92), twin wheels r=0.24 at z=-0.68 -> tire bottom at Z=0.00!)
    gear_nose = H.make_empty("GearNose", loc=(0.0, 4.45, 0.92))
    bm_gn_s = bmesh.new()
    _bm_add_tube(bm_gn_s, [(0.0, 0.0, 0.0), (0.0, 0.0, -0.42)], 0.062, 14, mat_idx=0)
    _bm_add_tube(bm_gn_s, [(0.0, 0.0, -0.36), (0.0, 0.0, -0.68)], 0.042, 14, mat_idx=1)
    _bm_add_tube(bm_gn_s, [(0.0, 0.0, -0.34), (0.0, -0.16, -0.48), (0.0, 0.0, -0.56)], 0.016, 8, mat_idx=2)
    _bm_add_tube(bm_gn_s, [(-0.18, 0.0, -0.68), (0.18, 0.0, -0.68)], 0.032, 10, mat_idx=1)
    _bm_to_obj("Mi24_NoseStrut", bm_gn_s, [mat_hull, mat_steel, mat_dark], parent=gear_nose)
    bm_gn_w = bmesh.new()
    for dx in (-0.15, 0.15):
        _bm_add_cyl(bm_gn_w, 0.24, 0.24, 0.075, 24, loc=(dx, 0.0, -0.68), rot=(0, math.pi / 2, 0), bevel_ends=0.018, mat_idx=0)
        _bm_add_cyl(bm_gn_w, 0.135, 0.135, 0.105, 18, loc=(dx, 0.0, -0.68), rot=(0, math.pi / 2, 0), mat_idx=1)
        _bm_add_cyl(bm_gn_w, 0.065, 0.065, 0.125, 12, loc=(dx, 0.0, -0.68), rot=(0, math.pi / 2, 0), mat_idx=2)
    _bm_to_obj("Mi24_NoseWheels", bm_gn_w, [mat_tire, mat_steel, mat_dark], parent=gear_nose)

    # Main Left & Right Gear (loc (±1.12, -0.45, 1.15), wheels r=0.37 at z=-0.78 -> tire bottom at Z=0.00!)
    for tag, sd in (("GearLeft", -1.0), ("GearRight", 1.0)):
        gl = H.make_empty(tag, loc=(sd * 1.12, -0.45, 1.15))
        bm_gs = bmesh.new()
        _bm_add_tube(bm_gs, [(0.0, 0.0, 0.0), (sd * 0.26, 0.0, -0.48)], 0.066, 14, mat_idx=0)
        _bm_add_tube(bm_gs, [(sd * 0.22, 0.0, -0.40), (sd * 0.44, 0.0, -0.78)], 0.045, 14, mat_idx=1)
        _bm_add_tube(bm_gs, [(0.0, 0.35, -0.10), (sd * 0.42, 0.0, -0.78)], 0.040, 10, mat_idx=2)
        _bm_add_tube(bm_gs, [(sd * 0.20, 0.0, -0.35), (sd * 0.20, -0.18, -0.52), (sd * 0.36, 0.0, -0.64)], 0.016, 8, mat_idx=2)
        _bm_to_obj(tag + "_Strut", bm_gs, [mat_hull, mat_steel, mat_dark], parent=gl)

        bm_gw = bmesh.new()
        _bm_add_cyl(bm_gw, 0.37, 0.37, 0.16, 28, loc=(sd * 0.52, 0.0, -0.78), rot=(0, math.pi / 2, 0), bevel_ends=0.025, mat_idx=0)
        _bm_add_cyl(bm_gw, 0.205, 0.205, 0.21, 18, loc=(sd * 0.52, 0.0, -0.78), rot=(0, math.pi / 2, 0), mat_idx=1)
        _bm_add_cyl(bm_gw, 0.105, 0.105, 0.24, 14, loc=(sd * 0.52, 0.0, -0.78), rot=(0, math.pi / 2, 0), mat_idx=2)
        _bm_to_obj(tag + "_Wheel", bm_gw, [mat_tire, mat_steel, mat_dark], parent=gl)

    # =========================================================================
    # 6. 5-BLADE MAIN ROTOR & 3-BLADE TAIL ROTOR (SINGLE Mi24_Rotor MATERIAL!)
    # =========================================================================
    hub_loc = (0.0, 0.15, 4.13)
    hub_r = 0.38
    mast_h = 0.62
    sw_z = hub_loc[2] - mast_h * 0.44
    bm_mast = bmesh.new()
    _bm_add_cyl(bm_mast, hub_r * 0.34, hub_r * 0.40, mast_h, 20, loc=(hub_loc[0], hub_loc[1], hub_loc[2] - mast_h * 0.5), mat_idx=0)
    _bm_add_cyl(bm_mast, hub_r * 0.68, hub_r * 0.85, mast_h * 0.24, 18, loc=(hub_loc[0], hub_loc[1], hub_loc[2] - mast_h * 0.86), mat_idx=1)
    _bm_add_cyl(bm_mast, hub_r * 0.94, hub_r * 0.98, 0.045, 24, loc=(hub_loc[0], hub_loc[1], sw_z - 0.03), mat_idx=1)
    _bm_add_cyl(bm_mast, hub_r * 0.90, hub_r * 0.94, 0.045, 24, loc=(hub_loc[0], hub_loc[1], sw_z + 0.025), mat_idx=0)
    for k in range(3):
        a = k * math.tau / 3.0 + 0.3
        _bm_add_cyl(bm_mast, 0.018, 0.022, mast_h * 0.45, 8, loc=(hub_loc[0] + math.cos(a) * hub_r * 0.82, hub_loc[1] + math.sin(a) * hub_r * 0.82, sw_z - mast_h * 0.25), mat_idx=0)
    _bm_to_obj("MainMast", bm_mast, [mat_steel, mat_dark])

    mr_hub = H.make_empty("MainRotorHub", loc=hub_loc)
    bm_mhub = bmesh.new()
    _bm_add_cyl(bm_mhub, hub_r * 0.86, hub_r * 0.96, 0.20, 20, loc=(0, 0, 0), mat_idx=0)
    _bm_add_cyl(bm_mhub, hub_r * 1.05, hub_r * 1.05, 0.055, 20, loc=(0, 0, 0.08), mat_idx=1)
    _bm_add_cyl(bm_mhub, hub_r * 0.65, hub_r * 1.02, 0.18, 22, loc=(0, 0, 0.16), bevel_ends=0.02, mat_idx=2)
    for sd in (-1.0, 1.0):
        knee = (sd * hub_r * 1.12, 0.0, -mast_h * 0.22)
        _bm_add_tube(bm_mhub, [(sd * hub_r * 0.72, 0.0, -0.04), knee, (sd * hub_r * 0.86, 0.0, -mast_h * 0.40)], 0.016, 6, mat_idx=0)

    r_root = hub_r * 1.55
    chord = 0.56
    radius = 8.65
    bm_blades = bmesh.new()
    uv_bl = bm_blades.loops.layers.uv.new("UVMap")

    def _naca12(x):
        return 5.0 * 0.12 * (0.2969 * math.sqrt(max(x, 0.0)) - 0.1260 * x - 0.3516 * x**2 + 0.2843 * x**3 - 0.1015 * x**4)

    for k in range(5):
        az = k * math.tau / 5.0
        rot_az = Matrix.Rotation(az, 4, 'Z')
        # Hub arm hardware
        arm_tmp = bmesh.new()
        _bm_add_box(arm_tmp, r_root * 0.78, chord * 0.44, 0.095, loc=(r_root * 0.48, 0, 0), bevel=0.01, mat_idx=1)
        _bm_add_box(arm_tmp, r_root * 0.42, chord * 0.58, 0.072, loc=(r_root * 0.86, 0, 0), bevel=0.008, mat_idx=0)
        _bm_add_box(arm_tmp, 0.07, chord * 0.42, 0.04, loc=(hub_r * 0.92, -chord * 0.24, -0.02), mat_idx=0)
        _bm_add_cyl(arm_tmp, 0.014, 0.014, mast_h * 0.44, 8, loc=(hub_r * 0.88, -chord * 0.38, -mast_h * 0.21), mat_idx=0)
        _bm_add_cyl(arm_tmp, 0.032, 0.032, hub_r * 0.75, 10, loc=(hub_r * 0.85, chord * 0.26, 0.04), rot=(0, math.pi / 2, 0.35), mat_idx=1)
        bmesh.ops.transform(arm_tmp, matrix=rot_az, verts=arm_tmp.verts)
        _bm_merge(bm_mhub, arm_tmp)

        # Twisted NACA-0012 blade mapped to single Mi24_Rotor texture (leading edge v near 1.0 top of image -> v in [0.88, 1.0], tip stripes u > 0.89)
        n_span, n_prof = 18, 14
        b_tmp = bmesh.new()
        uv_t = b_tmp.loops.layers.uv.new("UVMap")
        rings = []
        for i in range(n_span + 1):
            s = i / n_span
            r = r_root + (radius - r_root) * s
            tw = -0.12 * (s - 0.7)
            ct, st = math.cos(tw), math.sin(tw)
            ring = []
            for j in range(n_prof):
                ph = j / n_prof * math.tau
                xc = 0.5 * (1.0 + math.cos(ph))
                zz = math.copysign(_naca12(xc) * chord, math.sin(ph))
                yy = (0.25 - xc) * chord
                ring.append((xc, b_tmp.verts.new(Vector((r, yy * ct - zz * st, yy * st + zz * ct)))))
            rings.append((s, ring))
        for i in range(n_span):
            s0, r_a = rings[i]
            s1, r_b = rings[i + 1]
            for j in range(n_prof):
                jn = (j + 1) % n_prof
                xc0, v_a0 = r_a[j]
                xc1, v_a1 = r_a[jn]
                _, v_b1 = r_b[jn]
                _, v_b0 = r_b[j]
                f = b_tmp.faces.new((v_a0, v_a1, v_b1, v_b0))
                # Map leading edge (xc near 0) to v near 0.96 (top of Mi24_Rotor texture) and chordwise to [0.15, 0.96]
                va = 0.98 - xc0 * 0.82
                vb = 0.98 - xc1 * 0.82
                for lp, uv in zip(f.loops, ((s0, va), (s0, vb), (s1, vb), (s1, va))):
                    lp[uv_t].uv = uv
        bmesh.ops.transform(b_tmp, matrix=rot_az, verts=b_tmp.verts)
        _bm_merge(bm_blades, b_tmp, mat_idx=0)

    _bm_to_obj("Mi24_MainHubCore", bm_mhub, [mat_steel, mat_dark, mat_hull], parent=mr_hub)
    _bm_to_obj("Mi24_MainBlades", bm_blades, mat_rotor, parent=mr_hub, split_angle=42.0)

    # 3-Blade Port Tail Rotor
    tr_loc = (-0.38, -10.68, 4.20)
    tr_hub = H.make_empty("TailRotorHub", loc=tr_loc)
    bm_tr = bmesh.new()
    _bm_add_cyl(bm_tr, 0.085, 0.095, 0.16, 16, rot=(0, math.pi / 2, 0), mat_idx=0)
    _bm_add_cyl(bm_tr, 0.045, 0.065, 0.14, 12, loc=(-0.10, 0, 0), rot=(0, math.pi / 2, 0), mat_idx=1)
    bm_tb2 = bmesh.new()
    for k in range(3):
        ang = k * math.tau / 3.0
        rx_rot = Matrix.Rotation(ang, 4, 'X')
        g_tmp = bmesh.new()
        _bm_add_box(g_tmp, 0.045, 0.26 * 0.52, 0.15, mat_idx=1)
        bmesh.ops.transform(g_tmp, matrix=rx_rot, verts=g_tmp.verts)
        _bm_merge(bm_tr, g_tmp)

        b_tmp = bmesh.new()
        uv_t = b_tmp.loops.layers.uv.new("UVMap")
        rings = []
        for i in range(13):
            s = i / 12.0
            r = 0.11 + (1.95 - 0.11) * s
            tw = -0.08 * (s - 0.7)
            ct, st = math.cos(tw), math.sin(tw)
            ring = []
            for j in range(12):
                ph = j / 12.0 * math.tau
                xc = 0.5 * (1.0 + math.cos(ph))
                zz = math.copysign(_naca12(xc) * 0.26, math.sin(ph))
                yy = (0.25 - xc) * 0.26
                ring.append((xc, b_tmp.verts.new(Vector((0.0, yy * ct - zz * st, r)))))
            rings.append((s, ring))
        for i in range(12):
            s0, r_a = rings[i]
            s1, r_b = rings[i + 1]
            for j in range(12):
                jn = (j + 1) % 12
                xc0, v_a0 = r_a[j]
                xc1, v_a1 = r_a[jn]
                _, v_b1 = r_b[jn]
                _, v_b0 = r_b[j]
                f = b_tmp.faces.new((v_a0, v_a1, v_b1, v_b0))
                va = 0.98 - xc0 * 0.82
                vb = 0.98 - xc1 * 0.82
                for lp, uv in zip(f.loops, ((s0, va), (s0, vb), (s1, vb), (s1, va))):
                    lp[uv_t].uv = uv
        bmesh.ops.transform(b_tmp, matrix=rx_rot, verts=b_tmp.verts)
        _bm_merge(bm_tb2, b_tmp, mat_idx=0)
    _bm_to_obj("Mi24_TailHubCore", bm_tr, [mat_steel, mat_dark], parent=tr_hub)
    _bm_to_obj("Mi24_TailBlades", bm_tb2, mat_rotor, parent=tr_hub, split_angle=42.0)

    # =========================================================================
    # 7. NON-BLOCKY GUNNER / WSO COCKPIT & REAR TROOP CABIN (NO "seat"/"bulkhead"!)
    # =========================================================================
    # Gunner / WSO Cockpit (y = 4.65 .. 6.45) - mat_idx: 0=teal, 1=vinyl, 2=tread
    bm_gun = bmesh.new()
    _bm_add_box(bm_gun, 0.78, 1.50, 0.04, loc=(0.0, 5.42, 1.44), bevel=0.01, mat_idx=2)
    for sd in (-1.0, 1.0):
        _bm_add_box(bm_gun, 0.16, 1.10, 0.24, loc=(sd * 0.38, 5.48, 1.62), bevel=0.016, mat_idx=0)
        # Sidewall cable bundle along gunner console
        _bm_add_tube(bm_gun, [(sd * 0.36, 4.95, 1.76), (sd * 0.36, 5.45, 1.76), (sd * 0.32, 5.95, 1.74)], 0.008, 6, mat_idx=1)
    _bm_add_box(bm_gun, 0.64, 0.36, 0.28, loc=(0.0, 6.08, 1.72), rot=(-0.22, 0.0, 0.0), bevel=0.025, mat_idx=0)
    _bm_add_box(bm_gun, 0.56, 0.28, 0.04, loc=(0.0, 6.04, 1.86), rot=(0.12, 0.0, 0.0), bevel=0.012, mat_idx=1)
    # Coaming grab bar
    _bm_add_tube(bm_gun, [(-0.22, 5.96, 1.89), (-0.22, 5.91, 1.91), (0.22, 5.91, 1.91), (0.22, 5.96, 1.89)], 0.007, 6, mat_idx=1)
    _bm_add_box(bm_gun, 0.22, 0.24, 0.26, loc=(0.14, 5.90, 1.94), bevel=0.02, mat_idx=1)
    _bm_add_cyl(bm_gun, 0.065, 0.085, 0.16, 14, loc=(0.14, 5.74, 1.98), rot=(math.pi / 2 + 0.15, 0, 0), mat_idx=1)
    _bm_add_cyl(bm_gun, 0.016, 0.022, 0.36, 10, loc=(0.0, 5.26, 1.64), rot=(0.12, 0, 0), mat_idx=1)
    gun_obj = _bm_to_obj("Mi24_GunnerCockpit", bm_gun, [mat_struct, mat_struct, mat_struct], parent=fus)

    # Gunner armored bucket chair (named Mi24_ArmoredChair_Gunner -> NEVER "seat"!)
    bm_gc = bmesh.new()
    _bm_add_box(bm_gc, 0.44, 0.42, 0.08, loc=(0.0, 4.92, 1.58), bevel=0.02, mat_idx=0)
    _bm_add_box(bm_gc, 0.44, 0.09, 0.56, loc=(0.0, 4.72, 1.88), rot=(0.14, 0, 0), bevel=0.022, mat_idx=0)
    _bm_add_box(bm_gc, 0.28, 0.09, 0.22, loc=(0.0, 4.66, 2.24), rot=(0.08, 0, 0), bevel=0.02, mat_idx=0)
    for sd in (-1.0, 1.0):
        _bm_add_box(bm_gc, 0.04, 0.34, 0.46, loc=(sd * 0.23, 4.82, 1.84), bevel=0.012, mat_idx=0)
    gc_obj = _bm_to_obj("Mi24_ArmoredChair_Gunner", bm_gc, mat_struct, parent=fus)

    # Rear Troop Cabin (y = -1.90 .. +2.10, visible through portholes!)
    bm_cabin = bmesh.new()
    _bm_add_box(bm_cabin, 1.78, 3.80, 0.04, loc=(0.0, 0.15, 1.04), bevel=0.01, mat_idx=0)
    _bm_add_box(bm_cabin, 1.38, 3.70, 0.04, loc=(0.0, 0.15, 2.74), bevel=0.01, mat_idx=0)
    for sd in (-1.0, 1.0):
        _bm_add_box(bm_cabin, 0.04, 3.70, 0.90, loc=(sd * 0.88, 0.15, 1.48), bevel=0.01, mat_idx=0)
        _bm_add_box(bm_cabin, 0.04, 3.70, 0.56, loc=(sd * 0.82, 0.15, 2.45), bevel=0.01, mat_idx=0)
        # Cabin overhead cable conduit & troop grab rail
        _bm_add_tube(bm_cabin, [(sd * 0.58, -1.65, 2.66), (sd * 0.58, 0.15, 2.66), (sd * 0.58, 1.95, 2.66)], 0.012, 6, mat_idx=0)
        _bm_add_tube(bm_cabin, [(sd * 0.42, -1.35, 2.58), (sd * 0.42, 1.65, 2.58)], 0.009, 6, mat_idx=0)
    for y_rib in (-1.35, -0.35, 0.65, 1.65):
        _bm_add_box(bm_cabin, 1.68, 0.06, 0.06, loc=(0.0, y_rib, 2.70), bevel=0.01, mat_idx=0)
    _bm_add_box(bm_cabin, 1.56, 0.06, 1.68, loc=(0.0, -1.78, 1.88), bevel=0.015, mat_idx=0)
    _bm_add_box(bm_cabin, 1.46, 0.06, 1.68, loc=(0.0, 2.08, 1.88), bevel=0.015, mat_idx=0)
    # Forward cabin bulkhead mounted equipment box & oxygen/hydraulic lines
    _bm_add_box(bm_cabin, 0.34, 0.10, 0.42, loc=(-0.40, 2.02, 2.15), bevel=0.012, mat_idx=0)
    _bm_add_cyl(bm_cabin, 0.055, 0.055, 0.36, 10, loc=(0.45, 2.00, 1.95), mat_idx=0)
    cab_obj = _bm_to_obj("Mi24_TroopCabin", bm_cabin, mat_struct, parent=fus)

    bench_objs = []
    for tag, sd in (("Mi24_CabinBench_L", -1.0), ("Mi24_CabinBench_R", 1.0)):
        bm_b = bmesh.new()
        _bm_add_box(bm_b, 0.38, 2.80, 0.06, loc=(sd * 0.62, 0.15, 1.42), bevel=0.014, mat_idx=0)
        _bm_add_box(bm_b, 0.06, 2.80, 0.42, loc=(sd * 0.80, 0.15, 1.65), bevel=0.014, mat_idx=0)
        for yp in (-1.05, -0.25, 0.55, 1.35):
            _bm_add_cyl(bm_b, 0.014, 0.014, 0.38, 8, loc=(sd * 0.48, yp, 1.23), mat_idx=0)
        b_obj = _bm_to_obj(tag, bm_b, mat_struct, parent=fus)
        bench_objs.append(b_obj)

    ext_struct_jobs = [
        (gun_obj, 0, "teal"),
        (gun_obj, 1, "vinyl"),
        (gun_obj, 2, "tread"),
        (gc_obj, 0, "vinyl"),
        (cab_obj, 0, "quilt"),
        (bench_objs[0], 0, "vinyl"),
        (bench_objs[1], 0, "vinyl"),
    ]

    # =========================================================================
    # 8. LIGHT EMPTIES (Exact coordinates for GlbHeli._setup_lights)
    # =========================================================================
    H.make_empty("NavLeft", loc=(-3.34, -0.18, 1.88))
    H.make_empty("NavRight", loc=(3.34, -0.18, 1.88))
    H.make_empty("NavTail", loc=(0.0, -11.08, 3.60))
    H.make_empty("StrobeTop", loc=(0.0, -10.83, 4.48))
    H.make_empty("StrobeBot", loc=(0.0, -1.00, 0.86))
    H.make_empty("LandingLight", loc=(-0.57, 5.24, 1.23))

    return {
        "fuselage": fus,
        "hull_objs": [hull_obj, gdn_obj] + gd_lr,
        "trim_objs": [tail_obj, wing_obj],
        "struct_uv_jobs": ext_struct_jobs,
    }
