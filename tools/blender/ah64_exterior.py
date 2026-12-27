"""Builds the sculpted, multi-chine Boeing AH-64D Apache Longbow exterior in Blender 4.2 LTS.

Features:
  - True Blender BOOLEAN (solver='EXACT') stepped tandem canopy/hull cutouts
  - Opaque inward-facing AH64_InteriorHull (-0.028m stepped CPG + Pilot tub, CULL_BACK)
    + textured AH64_FrameJambs + double-walled AH64_CanopyGlass
  - Chiseled CARC Helo Drab main hull, doghouse, EFAB avionics sponsons with louvers & steps
  - Bulbous M-TADS/PNVS Arrowhead nose sensor turret & under-chin M230 30mm chain gun
  - Twin GE T700 nacelles with circular intakes & Black Hole IR exhaust suppressors
  - Stub wings with ECM tip pods, M261 19-tube Hydra pods & M299 quad Hellfire racks
  - Chiseled tailboom ('UNITED STATES ARMY' + '95037'), M130 chaff box, HF towelbar, low stabilator
  - Fixed trailing-arm main gear + trailing-fork tailwheel at Z=0 ground contact
  - 4-blade main rotor (HUB Z=3.72) + AN/APG-78 Longbow radome + 4-blade X-tail (-0.34, -8.46, 3.18)
"""

from __future__ import annotations

import math
import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

import heli_lib as H
import heli_weathered_tex as W


# Unified multi-chine Apache hull + stepped tandem canopy profile (10 stations, 6 half-ring pts)
AH64_HULL_STATIONS = [
    (-2.25, [(0.0, 2.54), (0.32, 2.50), (0.46, 2.15), (0.44, 1.65), (0.28, 1.44), (0.0, 1.42)]),
    (-1.10, [(0.0, 2.86), (0.50, 2.82), (0.66, 2.34), (0.64, 1.46), (0.44, 1.14), (0.0, 1.10)]),
    ( 0.25, [(0.0, 2.94), (0.56, 2.90), (0.70, 2.38), (0.68, 1.38), (0.48, 1.06), (0.0, 1.04)]),
    ( 1.05, [(0.0, 3.04), (0.40, 3.02), (0.62, 2.26), (0.64, 1.36), (0.46, 1.06), (0.0, 1.04)]),
    ( 2.40, [(0.0, 3.02), (0.38, 3.00), (0.60, 2.12), (0.62, 1.36), (0.46, 1.08), (0.0, 1.06)]),
    ( 2.84, [(0.0, 2.50), (0.35, 2.48), (0.56, 1.98), (0.60, 1.35), (0.45, 1.09), (0.0, 1.07)]),
    ( 4.05, [(0.0, 2.40), (0.34, 2.38), (0.52, 1.80), (0.54, 1.34), (0.40, 1.15), (0.0, 1.13)]),
    ( 4.68, [(0.0, 1.76), (0.30, 1.74), (0.46, 1.56), (0.44, 1.35), (0.32, 1.20), (0.0, 1.18)]),
    ( 4.92, [(0.0, 1.72), (0.28, 1.70), (0.42, 1.54), (0.40, 1.36), (0.30, 1.22), (0.0, 1.20)]),
    ( 5.22, [(0.0, 1.64), (0.24, 1.62), (0.34, 1.50), (0.32, 1.38), (0.22, 1.30), (0.0, 1.28)]),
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


def _bm_to_obj(name: str, bm: bmesh.types.BMesh, mats, parent=None, smooth: bool = True, split_angle: float = 28.0, uv_scale: float = 0.5) -> bpy.types.Object:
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


def _offset_faceted_stations(
    stations, y0: float, y1: float, wall_t: float, floor_fn=None
) -> list[tuple[float, list[tuple[float, float]]]]:
    """Builds inward-offset faceted stations clipped to [y0, y1] for inner cavity / glazing shell."""
    ordered = stations if stations[0][0] <= stations[-1][0] else list(reversed(stations))

    def _interp_prof(y: float) -> list[tuple[float, float]]:
        if y <= ordered[0][0]:
            return list(ordered[0][1])
        if y >= ordered[-1][0]:
            return list(ordered[-1][1])
        for i in range(len(ordered) - 1):
            ya, pa = ordered[i]
            yb, pb = ordered[i + 1]
            if ya <= y <= yb:
                t = (y - ya) / max(yb - ya, 1e-6)
                return [(pa[k][0] + (pb[k][0] - pa[k][0]) * t, pa[k][1] + (pb[k][1] - pa[k][1]) * t) for k in range(len(pa))]
        return list(ordered[-1][1])

    ys = [y0]
    for y, _ in ordered:
        if y0 + 0.04 < y < y1 - 0.04:
            ys.append(y)
    ys.append(y1)
    # Add step transition stations for CPG->Pilot floor step around y=2.62..2.70 if floor_fn is set
    if floor_fn is not None:
        for y_step in (2.60, 2.70):
            if y0 + 0.02 < y_step < y1 - 0.02 and all(abs(y_step - yy) > 0.03 for yy in ys):
                ys.append(y_step)
        ys.sort()

    out = []
    for y in ys:
        prof = _interp_prof(y)
        fl = floor_fn(y) if floor_fn is not None else None
        # Points 0..5: 0=(0,z_top), 1=(x_roof, z_roof), 2=(x_sill, z_sill), 3=(x_chine, z_chine), 4=(x_bot, z_bot), 5=(0, z_bot)
        new_p = []
        for idx, (x, z) in enumerate(prof):
            nx = max(0.0, x - wall_t) if idx in (1, 2, 3, 4) else 0.0
            if idx == 0:
                nz = z - wall_t
            elif idx == 1:
                nz = z - wall_t * 0.92
            elif idx == 2:
                nz = z - wall_t * 0.25
            elif idx == 3:
                nz = z + wall_t * 0.35
            else:
                nz = z + wall_t
            if fl is not None and nz < fl:
                nz = fl
            if idx == 2 and fl is not None and nz < fl + 0.12:
                nz = fl + 0.12
            new_p.append((nx, nz))
        # Ensure strictly descending/valid vertical order at top
        if new_p[0][1] <= new_p[5][1] + 0.05:
            mid = 0.5 * (new_p[0][1] + new_p[5][1])
            new_p[0] = (0.0, mid + 0.03)
            new_p[5] = (0.0, mid - 0.03)
        out.append((y, new_p))
    return out


def _build_canopy_cutters(mat_cutter) -> list[bpy.types.Object]:
    """Builds watertight manifold cutters for all AH-64D flat-pane tandem canopy apertures."""
    cutters: list[bpy.types.Object] = []

    def _add_cutter(name: str, bm: bmesh.types.BMesh) -> None:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        cutters.append(_bm_to_obj(name, bm, mat_cutter, parent=None, smooth=False, split_angle=0.0))

    # 1. Pilot Front Windscreen (unobstructed center pane across x in [-0.34, +0.34], y in [2.36, 2.90])
    bm_pf = bmesh.new()
    rings = []
    for y, zb, zt in ((2.36, 2.50, 3.06), (2.64, 2.50, 2.86), (2.90, 2.46, 2.66)):
        rings.append([
            bm_pf.verts.new(Vector((-0.34, y, zb))),
            bm_pf.verts.new(Vector(( 0.34, y, zb))),
            bm_pf.verts.new(Vector(( 0.34, y, zt))),
            bm_pf.verts.new(Vector((-0.34, y, zt))),
        ])
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for j in range(4):
            jn = (j + 1) % 4
            bm_pf.faces.new((r0[j], r1[j], r1[jn], r0[jn]))
    bm_pf.faces.new(list(reversed(rings[0])))
    bm_pf.faces.new(rings[-1])
    _add_cutter("__Cut_PilotFront", bm_pf)

    # 2. Pilot Port & Starboard Side Canopy Windows (y in [1.22, 2.34], z in [2.20, 2.95])
    for tag, sd in (("L", -1.0), ("R", 1.0)):
        bm = bmesh.new()
        _bm_add_box(bm, 0.44, 1.12, 0.74, loc=(sd * 0.50, 1.78, 2.57), mat_idx=0)
        _add_cutter(f"__Cut_PilotSide_{tag}", bm)

    # 3. CPG Front Windscreen (sloping flat pane y in [4.02, 4.74], x in [-0.28, +0.28])
    bm_cf = bmesh.new()
    rings_c = []
    for y, zb, zt in ((4.02, 1.94, 2.44), (4.38, 1.88, 2.18), (4.74, 1.72, 1.90)):
        rings_c.append([
            bm_cf.verts.new(Vector((-0.28, y, zb))),
            bm_cf.verts.new(Vector(( 0.28, y, zb))),
            bm_cf.verts.new(Vector(( 0.28, y, zt))),
            bm_cf.verts.new(Vector((-0.28, y, zt))),
        ])
    for i in range(len(rings_c) - 1):
        r0, r1 = rings_c[i], rings_c[i + 1]
        for j in range(4):
            jn = (j + 1) % 4
            bm_cf.faces.new((r0[j], r1[j], r1[jn], r0[jn]))
    bm_cf.faces.new(list(reversed(rings_c[0])))
    bm_cf.faces.new(rings_c[-1])
    _add_cutter("__Cut_CPGFront", bm_cf)

    # 4. CPG Port & Starboard Side Windows (y in [2.94, 3.96], z in [1.94, 2.38])
    for tag, sd in (("L", -1.0), ("R", 1.0)):
        bm = bmesh.new()
        _bm_add_box(bm, 0.42, 1.02, 0.44, loc=(sd * 0.47, 3.45, 2.16), mat_idx=0)
        _add_cutter(f"__Cut_CPGSide_{tag}", bm)

    return cutters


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


def _assign_trim_uvs(obj: bpy.types.Object, y_min: float, y_max: float, z_min: float, z_max: float, subrect=(0.02, 0.02, 0.98, 0.98)) -> None:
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


def _assign_interior_uv_regions(obj: bpy.types.Object, regions: dict) -> None:
    if obj is None or obj.type != 'MESH' or len(obj.data.polygons) == 0:
        return
    if "Jamb" in obj.name:
        r = regions["jambs"]
        W.pack_islands_into_rect(obj, r[0], r[1], r[2], r[3], angle_limit_deg=66.0, island_margin=0.015)
        return

    def _is_floor(f):
        c = f.calc_center_median()
        return c.z < 1.72 and f.normal.z > 0.45

    def _is_armor(f):
        return (not _is_floor(f)) and f.normal.z < 0.25 and abs(f.normal.x) < 0.55

    def _is_tub(f):
        return (not _is_floor(f)) and (not _is_armor(f))

    rf = regions["tread"]
    ra = regions["armor"]
    rt = regions["tub"]
    W.pack_islands_into_rect(obj, rf[0], rf[1], rf[2], rf[3], face_filter=_is_floor)
    W.pack_islands_into_rect(obj, ra[0], ra[1], ra[2], ra[3], face_filter=_is_armor)
    W.pack_islands_into_rect(obj, rt[0], rt[1], rt[2], rt[3], face_filter=_is_tub)


def _split_faces_by_mat_index(src_obj: bpy.types.Object, mat_idx: int, new_name: str, new_mat, parent, smooth: bool = True, split_angle: float = 24.0) -> bpy.types.Object:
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


def _set_hw_uv_quadrant(obj: bpy.types.Object, region: tuple[float, float, float, float]) -> None:
    if obj is None or obj.type != 'MESH' or len(obj.data.polygons) == 0:
        return
    W.pack_islands_into_rect(obj, region[0], region[1], region[2], region[3], angle_limit_deg=66.0, island_margin=0.012)


def _reassign_material(obj: bpy.types.Object, mat) -> None:
    if obj is None or obj.type != 'MESH':
        return
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    for p in obj.data.polygons:
        p.material_index = 0


def _join_mesh_list(objs: list[bpy.types.Object], new_name: str, parent=None) -> bpy.types.Object | None:
    """Joins a list of mesh objects into one multi-material mesh object under `parent`, preserving transforms & UVs."""
    valid = [o for o in objs if o is not None and o.type == 'MESH' and len(o.data.polygons) > 0]
    if not valid:
        return None
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='DESELECT')
    anchor = bpy.data.objects.new(new_name, bpy.data.meshes.new(new_name))
    bpy.context.collection.objects.link(anchor)
    if parent is not None:
        anchor.parent = parent
    anchor.select_set(True)
    for o in valid:
        o.select_set(True)
    bpy.context.view_layer.objects.active = anchor
    bpy.ops.object.join()
    anchor.select_set(False)
    return anchor


def _join_subtree_meshes(root_obj: bpy.types.Object, new_name: str, parent=None) -> bpy.types.Object | None:
    """Collects all mesh descendants of `root_obj`, joins them into `new_name` under `parent`, and removes empty `root_obj`."""
    meshes: list[bpy.types.Object] = []
    stack = [root_obj]
    while stack:
        cur = stack.pop()
        if cur.type == 'MESH':
            meshes.append(cur)
        stack.extend(list(cur.children))
    res = _join_mesh_list(meshes, new_name, parent=parent)
    if root_obj != res and len(root_obj.children) == 0:
        bpy.data.objects.remove(root_obj, do_unlink=True)
    return res


def build_ah64_exterior(mats: dict, interior_regions: dict, hw_regions: dict) -> dict:
    """Builds the Boeing AH-64D Apache Longbow exterior, BOOLEAN canopy cutouts, InteriorHull, FrameJambs, Glass, and Rotors."""
    mat_hull = mats["hull"]
    mat_trim = mats["trim"]
    mat_interior = mats["interior"]
    mat_hw = mats["hw"]
    mat_dark = mats["dark"]
    mat_steel = mats["steel"]
    mat_chrome = mats["chrome"]
    mat_band = mats["band"]
    mat_rotor = mats["rotor"]
    mat_tire = mats["tire"]
    mat_glass = mats["glass"]
    mat_lens = mats["lens"]

    fus = H.make_empty("Fuselage")

    # =========================================================================
    # 1. CHISELED MULTI-CHINE MAIN HULL -> BOOLEAN CAVITY -> BOOLEAN CUTOUTS
    # =========================================================================
    hull_obj = H.loft_faceted(
        "AH64_MainHull", AH64_HULL_STATIONS, mat=mat_hull, parent=fus,
        bevel_width=0.014, split_angle=0.0, open_top_y=None,
    )
    inner_st = _offset_faceted_stations(
        AH64_HULL_STATIONS, 1.15, 4.78, wall_t=0.028,
        floor_fn=lambda y: 1.64 if y < 2.66 else 1.34,
    )
    inner_obj = H.loft_faceted(
        "__AH64_InnerCavity", inner_st, mat=mat_interior, parent=None,
        bevel_width=0.0, split_angle=0.0, open_top_y=None,
    )
    mat_jamb_tmp = bpy.data.materials.new("__AH64_JambTmp")
    hull_obj.data.materials.append(mat_interior)  # slot 1 = InteriorHull
    hull_obj.data.materials.append(mat_jamb_tmp)  # slot 2 = FrameJambs

    # Step A: Carve stepped tandem cockpit cavity (slot 1 = InteriorHull)
    mod_in = hull_obj.modifiers.new(name="InnerCavity", type='BOOLEAN')
    mod_in.operation = 'DIFFERENCE'
    mod_in.solver = 'EXACT'
    mod_in.object = inner_obj
    bpy.context.view_layer.objects.active = hull_obj
    bpy.ops.object.modifier_apply(modifier=mod_in.name)
    bpy.data.objects.remove(inner_obj, do_unlink=True)

    # Step B: Cut true flat-pane tandem canopy apertures (slot 2 = FrameJambs)
    cutter_objs = _build_canopy_cutters(mat_jamb_tmp)
    bpy.context.view_layer.objects.active = hull_obj
    for cut_p in cutter_objs:
        mod_win = hull_obj.modifiers.new(name="WindowCut", type='BOOLEAN')
        mod_win.operation = 'DIFFERENCE'
        mod_win.solver = 'EXACT'
        mod_win.object = cut_p
        bpy.ops.object.modifier_apply(modifier=mod_win.name)

    # Step C: Extract AH64_InteriorHull (slot 1) & AH64_FrameJambs (slot 2)
    interior_hull_obj = _split_faces_by_mat_index(hull_obj, 1, "AH64_InteriorHull", mat_interior, parent=fus, smooth=True, split_angle=28.0)
    jambs_obj = _split_faces_by_mat_index(hull_obj, 2, "AH64_FrameJambs", mat_interior, parent=fus, smooth=False, split_angle=0.0)

    # Clean outer skin on AH64_MainHull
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
    _assign_interior_uv_regions(interior_hull_obj, interior_regions)
    _assign_interior_uv_regions(jambs_obj, interior_regions)

    # =========================================================================
    # 2. DOUBLE-WALLED FLAT-PANE GLAZING VIA EXACT BOOLEAN INTERSECTION
    # =========================================================================
    gl_outer_st = _offset_faceted_stations(AH64_HULL_STATIONS, 1.15, 4.78, wall_t=0.011)
    gl_inner_st = _offset_faceted_stations(AH64_HULL_STATIONS, 1.15, 4.78, wall_t=0.016)
    gl_base = H.loft_faceted("__AH64_GlassBase", gl_outer_st, mat=mat_glass, parent=None, bevel_width=0.0, split_angle=0.0)
    gl_in_obj = H.loft_faceted("__AH64_GlassIn", gl_inner_st, mat=mat_glass, parent=None, bevel_width=0.0, split_angle=0.0)

    mod_gs = gl_base.modifiers.new(name="GlassShell", type='BOOLEAN')
    mod_gs.operation = 'DIFFERENCE'
    mod_gs.solver = 'EXACT'
    mod_gs.object = gl_in_obj
    bpy.context.view_layer.objects.active = gl_base
    bpy.ops.object.modifier_apply(modifier=mod_gs.name)
    bpy.data.objects.remove(gl_in_obj, do_unlink=True)

    bm_gl_all = bmesh.new()
    for cut_p in cutter_objs:
        pane_mesh = gl_base.data.copy()
        pane_obj = bpy.data.objects.new("__AH64_PaneTmp", pane_mesh)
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

    gl_shell = _bm_to_obj("AH64_CanopyGlass", bm_gl_all, mat_glass, parent=fus, smooth=False, split_angle=0.0)

    # Thick chiseled canopy mullions & wipers (outer perimeter frames, clear of Pilot sightlines!)
    for sd in (-1.0, 1.0):
        H.add_box_polyline(f"AH64_CanopyMullionFwd_{sd}", [(sd * 0.35, 2.38, 3.01), (sd * 0.36, 2.86, 2.50)], 0.016, mat=mat_dark, parent=fus)
        H.add_box_polyline(f"AH64_CanopyMullionCPG_{sd}", [(sd * 0.29, 4.04, 2.39), (sd * 0.29, 4.70, 1.78)], 0.015, mat=mat_dark, parent=fus)
        H.add_box_polyline(f"AH64_CanopySillRail_{sd}", [(sd * 0.60, 1.15, 2.24), (sd * 0.58, 2.40, 2.11), (sd * 0.54, 2.84, 1.98), (sd * 0.50, 4.05, 1.80)], 0.016, mat=mat_dark, parent=fus)
    # Park wipers neatly along the lower port windscreen sill so center sightline is 100% unobstructed
    H.add_box("AH64_WiperFront", 0.014, 0.28, 0.014, loc=(-0.14, 4.70, 1.74), rot=(0.0, 0.18, 1.52), mat=mat_dark, parent=fus)
    H.add_box("AH64_WiperRear",  0.014, 0.28, 0.014, loc=(-0.16, 2.86, 2.47), rot=(0.0, 0.12, 1.54), mat=mat_dark, parent=fus)

    # =========================================================================
    # 3. DOGHOUSE, EFAB AVIONICS SPONSONS, TADS/PNVS, M230 CHAIN GUN
    # =========================================================================
    trim_parts = []
    dog_st = [
        (-2.15, [(0.0, 2.74), (0.30, 2.72), (0.42, 2.48), (0.36, 2.36), (0.0, 2.36)]),
        (-0.85, [(0.0, 3.06), (0.42, 3.04), (0.58, 2.76), (0.52, 2.66), (0.0, 2.66)]),
        ( 0.55, [(0.0, 3.10), (0.44, 3.08), (0.60, 2.80), (0.54, 2.68), (0.0, 2.68)]),
        ( 1.02, [(0.0, 2.98), (0.38, 2.96), (0.50, 2.72), (0.44, 2.62), (0.0, 2.62)]),
    ]
    dog_obj = H.loft_faceted("AH64_Doghouse", dog_st, mat=mat_trim, parent=fus, bevel_width=0.012, split_angle=22.0)
    trim_parts.append(dog_obj)
    H.add_louver_panel("AH64_TopVent", 0.56, 0.85, 0.04, 7, loc=(0.0, -1.25, 2.96), mat_frame=mat_trim, mat_dark=mat_dark, parent=fus)

    for sd in (-1.0, 1.0):
        efab_st = [
            (-0.75, [(0.0, 1.88), (0.14, 1.86), (0.20, 1.50), (0.16, 1.16), (0.0, 1.14)]),
            ( 0.35, [(0.0, 1.94), (0.28, 1.92), (0.40, 1.62), (0.36, 1.12), (0.0, 1.10)]),
            ( 2.75, [(0.0, 1.90), (0.28, 1.88), (0.40, 1.58), (0.36, 1.12), (0.0, 1.10)]),
            ( 3.78, [(0.0, 1.74), (0.22, 1.72), (0.30, 1.48), (0.26, 1.18), (0.0, 1.16)]),
            ( 4.32, [(0.0, 1.56), (0.06, 1.54), (0.08, 1.40), (0.06, 1.26), (0.0, 1.24)]),
        ]
        ef = H.loft_faceted(f"AH64_EFAB_{sd}", efab_st, mat=mat_trim, parent=fus, bevel_width=0.015, split_angle=22.0)
        ef.location.x = sd * 0.70
        trim_parts.append(ef)
        H.add_louver_panel(f"AH64_EFABVent1_{sd}", 0.24, 0.52, 0.03, 5, loc=(sd * 1.06, 2.25, 1.50), rot=(0, sd * math.pi / 2, 0), mat_frame=mat_trim, mat_dark=mat_dark, parent=fus)
        H.add_louver_panel(f"AH64_EFABVent2_{sd}", 0.24, 0.44, 0.03, 4, loc=(sd * 1.06, 1.35, 1.50), rot=(0, sd * math.pi / 2, 0), mat_frame=mat_trim, mat_dark=mat_dark, parent=fus)
        H.add_box(f"AH64_Step_{sd}", 0.14, 0.26, 0.03, loc=(sd * 1.04, 3.05, 1.16), mat=mat_dark, parent=fus)

    # M-TADS / PNVS Arrowhead Nose Turret
    tads_b = H.add_box("AH64_TADSBase", 0.54, 0.56, 0.38, loc=(0.0, 5.22, 1.48), mat=mat_trim, parent=fus, bevel=0.02)
    tads_g = H.add_box("AH64_TADSGuard", 0.58, 0.20, 0.42, loc=(0.0, 5.06, 1.48), mat=mat_trim, parent=fus, bevel=0.015)
    H.add_cylinder("AH64_TADS_FLIR_House", 0.145, 0.145, 0.24, 16, loc=(-0.145, 5.46, 1.48), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=fus)
    H.add_cylinder("AH64_TADS_FLIR_Lens", 0.11, 0.11, 0.05, 16, loc=(-0.145, 5.58, 1.48), rot=(math.pi / 2, 0, 0), mat=mat_lens, parent=fus)
    dvo_h = H.add_cylinder("AH64_TADS_DVO_House", 0.13, 0.13, 0.24, 16, loc=(0.145, 5.46, 1.48), rot=(math.pi / 2, 0, 0), mat=mat_trim, parent=fus)
    H.add_cylinder("AH64_TADS_DVO_Lens", 0.095, 0.095, 0.05, 16, loc=(0.145, 5.58, 1.48), rot=(math.pi / 2, 0, 0), mat=mat_lens, parent=fus)
    H.add_cylinder("AH64_PNVSNeck", 0.11, 0.14, 0.16, 16, loc=(0.0, 5.14, 1.74), mat=mat_dark, parent=fus)
    pnvs_h = H.add_box("AH64_PNVSHead", 0.24, 0.30, 0.20, loc=(0.0, 5.20, 1.88), mat=mat_trim, parent=fus, bevel=0.02)
    H.add_cylinder("AH64_PNVSLens", 0.075, 0.075, 0.10, 14, loc=(0.0, 5.36, 1.88), rot=(math.pi / 2, 0, 0), mat=mat_lens, parent=fus)
    trim_parts.extend([tads_b, tads_g, dvo_h, pnvs_h])

    # Under-chin M230 30mm Chain Gun
    H.add_cylinder("AH64_GunRing", 0.28, 0.30, 0.14, 18, loc=(0.0, 3.25, 1.06), mat=mat_dark, parent=fus)
    H.add_box("AH64_GunYokeL", 0.05, 0.30, 0.26, loc=(-0.17, 3.28, 0.90), mat=mat_dark, parent=fus)
    H.add_box("AH64_GunYokeR", 0.05, 0.30, 0.26, loc=(0.17, 3.28, 0.90), mat=mat_dark, parent=fus)
    H.add_box("AH64_M230Receiver", 0.24, 0.70, 0.22, loc=(0.0, 3.34, 0.82), mat=mat_dark, parent=fus, bevel=0.015)
    H.add_cylinder("AH64_M230Jacket", 0.054, 0.060, 0.38, 12, loc=(0.0, 3.84, 0.82), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=fus)
    H.add_cylinder("AH64_M230Barrel", 0.028, 0.036, 1.24, 12, loc=(0.0, 4.38, 0.82), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=fus)
    H.add_cylinder("AH64_M230Muzzle", 0.040, 0.040, 0.12, 12, loc=(0.0, 5.00, 0.82), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=fus)

    # =========================================================================
    # 4. TWIN GE T700 ENGINE NACELLES + BLACK HOLE IR EXHAUST SUPPRESSORS
    # =========================================================================
    for sd in (-1.0, 1.0):
        nac_st = [
            (-1.95, [(0.0, 2.74), (0.18, 2.72), (0.24, 2.50), (0.18, 2.30), (0.0, 2.28)]),
            (-1.05, [(0.0, 2.90), (0.30, 2.88), (0.40, 2.56), (0.34, 2.18), (0.0, 2.16)]),
            ( 0.75, [(0.0, 2.92), (0.32, 2.90), (0.42, 2.58), (0.36, 2.18), (0.0, 2.16)]),
            ( 1.48, [(0.0, 2.82), (0.28, 2.80), (0.36, 2.54), (0.30, 2.24), (0.0, 2.22)]),
            ( 1.76, [(0.0, 2.70), (0.20, 2.68), (0.26, 2.52), (0.20, 2.34), (0.0, 2.32)]),
        ]
        n_obj = H.loft_faceted(f"AH64_Nacelle_{sd}", nac_st, mat=mat_trim, parent=fus, bevel_width=0.012, split_angle=22.0)
        n_obj.location.x = sd * 0.98
        trim_parts.append(n_obj)
        H.add_cylinder(f"AH64_IntakeLip_{sd}", 0.25, 0.27, 0.18, 18, loc=(sd * 0.98, 1.72, 2.52), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=fus)
        H.add_cylinder(f"AH64_IntakeCone_{sd}", 0.04, 0.12, 0.20, 12, loc=(sd * 0.98, 1.76, 2.52), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=fus)
        H.add_louver_panel(f"AH64_NacVent_{sd}", 0.30, 0.65, 0.03, 6, loc=(sd * 1.38, -0.05, 2.55), rot=(0, sd * math.pi / 2, 0), mat_frame=mat_trim, mat_dark=mat_dark, parent=fus)
        ir_s = H.add_box(f"AH64_IRSupp_{sd}", 0.44, 1.05, 0.48, loc=(sd * 1.14, -1.38, 2.52), mat=mat_hw, parent=fus, bevel=0.02)
        _set_hw_uv_quadrant(ir_s, hw_regions["soot"])
        H.add_louver_panel(f"AH64_IRSlots_{sd}", 0.36, 0.82, 0.04, 6, loc=(sd * 1.36, -1.42, 2.52), rot=(0, sd * math.pi / 2, 0), mat_frame=mat_dark, mat_dark=mat_dark, parent=fus)

    # =========================================================================
    # 5. STUB WINGS + ECM TIP PODS + M261 HYDRA + M299 QUAD HELLFIRE
    # =========================================================================
    for sd in (-1.0, 1.0):
        w_obj = H.add_airfoil_fin(
            f"AH64_Wing_{sd}",
            (sd * 0.72, 0.88, 1.88), 1.50,
            (sd * 2.58, 0.48, 1.72), 0.96,
            thickness=0.13, axis='Z', mat=mat_trim, parent=fus,
        )
        tp = H.add_box(f"AH64_TipPod_{sd}", 0.18, 1.14, 0.22, loc=(sd * 2.64, 0.00, 1.72), mat=mat_trim, parent=fus, bevel=0.015)
        trim_parts.extend([w_obj, tp])
        H.add_cylinder(f"AH64_TipRWR_F_{sd}", 0.055, 0.075, 0.14, 10, loc=(sd * 2.64, 0.62, 1.72), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=fus)
        H.add_cylinder(f"AH64_TipRWR_R_{sd}", 0.055, 0.075, 0.14, 10, loc=(sd * 2.64, -0.62, 1.72), rot=(-math.pi / 2, 0, 0), mat=mat_dark, parent=fus)
        H.add_wedge(f"AH64_PylonIn_{sd}", 0.11, 0.94, 0.36, taper_x=0.8, taper_z=0.85, loc=(sd * 1.44, 0.02, 1.62), mat=mat_dark, parent=fus)
        hy = H.build_hydra_pod(f"AH64_Hydra_{sd}", (sd * 1.44, 0.08, 1.32), mat_trim, mat_dark, mat_steel, parent=fus)
        for ch in hy.children:
            if ch.type == 'MESH' and ch.data.materials and ch.data.materials[0] == mat_trim:
                trim_parts.append(ch)
        H.add_wedge(f"AH64_PylonOut_{sd}", 0.11, 0.94, 0.36, taper_x=0.8, taper_z=0.85, loc=(sd * 2.22, -0.02, 1.56), mat=mat_dark, parent=fus)
        H.build_hellfire_rack(f"AH64_Hellfire_{sd}", (sd * 2.22, 0.05, 1.24), mat_dark, mat_dark, mat_band, mat_lens, parent=fus)

    # =========================================================================
    # 6. CHISELED TAILBOOM ('UNITED STATES ARMY' + '95037'), CHAFF, STABILATOR
    # =========================================================================
    boom_st = [
        (-8.22, [(0.0, 1.56), (0.14, 1.54), (0.22, 1.26), (0.16, 0.98), (0.0, 0.96)]),
        (-5.20, [(0.0, 2.08), (0.24, 2.05), (0.36, 1.66), (0.28, 1.26), (0.0, 1.24)]),
        (-2.05, [(0.0, 2.56), (0.32, 2.52), (0.48, 2.04), (0.38, 1.46), (0.0, 1.42)]),
    ]
    boom_obj = H.loft_faceted("AH64_TailBoom", boom_st, mat=mat_trim, parent=fus, bevel_width=0.010, split_angle=22.0)
    spine_st = [
        (-7.90, [(0.0, 1.72), (0.08, 1.70), (0.10, 1.54), (0.0, 1.54)]),
        (-2.15, [(0.0, 2.72), (0.11, 2.70), (0.13, 2.52), (0.0, 2.52)]),
    ]
    spine_obj = H.loft_faceted("AH64_DriveSpine", spine_st, mat=mat_trim, parent=fus, split_angle=22.0)
    vfin_obj = H.add_airfoil_fin("AH64_VertFin", (0.0, -7.25, 1.24), 1.38, (0.0, -8.68, 3.48), 0.72, thickness=0.14, axis='X', mat=mat_trim, parent=fus)
    hs_r = H.add_airfoil_fin("AH64_Stabilator_R", (0.20, -7.65, 1.12), 0.74, (1.72, -7.85, 1.12), 0.56, thickness=0.11, axis='Z', mat=mat_trim, parent=fus)
    hs_l = H.add_airfoil_fin("AH64_Stabilator_L", (-0.20, -7.65, 1.12), 0.74, (-1.72, -7.85, 1.12), 0.56, thickness=0.11, axis='Z', mat=mat_trim, parent=fus)
    trim_parts.extend([boom_obj, spine_obj, vfin_obj, hs_r, hs_l])

    for tp in trim_parts:
        _assign_trim_uvs(tp, -8.80, 5.60, 0.80, 3.60, subrect=(0.0, 0.0, 1.0, 1.0))

    H.add_chaff_dispenser("AH64_M130Chaff", loc=(-0.36, -4.60, 1.72), rot=(0, 0, math.pi), mat_box=mat_trim, mat_dark=mat_dark, parent=fus)
    H.add_towelbar_antenna("AH64_HFAntenna", y0=-6.60, y1=-3.20, x=0.36, z=1.68, stand_off=0.14, mat=mat_dark, parent=fus)

    H.add_wire_cutter("AH64_WSPS_Top", loc=(0.0, 2.48, 3.04), top=True, mat=mat_dark, parent=fus)
    H.add_wire_cutter("AH64_WSPS_Bot", loc=(0.0, 4.65, 1.16), top=False, mat=mat_dark, parent=fus)
    H.add_wedge("AH64_UHFBlade", 0.022, 0.24, 0.34, taper_x=0.5, taper_z=0.55, loc=(0.0, -4.45, 2.40), rot=(-0.22, 0, 0), mat=mat_dark, parent=fus)

    # =========================================================================
    # 7. TRAILING-ARM MAIN GEAR + TRAILING-FORK TAILWHEEL (Z = 0 CONTACT)
    # =========================================================================
    gear = H.make_empty("LandingGear")
    for sd in (-1.0, 1.0):
        H.add_box_polyline(f"AH64_MainArm_{sd}", [(sd * 0.88, 2.28, 1.24), (sd * 1.18, 1.65, 0.42)], 0.068, mat=mat_trim, parent=gear)
        H.add_oleo_strut(f"AH64_MainOleo_{sd}", (sd * 0.82, 1.84, 1.38), (sd * 1.14, 1.70, 0.50), 0.056, mat_trim, mat_chrome, mat_dark, parent=gear)
        w_m = H.build_wheel(f"AH64_MainWheel_{sd}", 0.42, 0.26, (sd * 1.26, 1.65, 0.42), mat_tire=mat_tire, mat_rim=mat_steel, parent=gear)
        for ch in w_m.children:
            if ch.name.endswith("_Hub"):
                _reassign_material(ch, mat_dark)

    H.add_box_polyline("AH64_TailFork", [(0.0, -7.95, 1.02), (0.0, -8.32, 0.24)], 0.052, mat=mat_trim, parent=gear)
    H.add_oleo_strut("AH64_TailOleo", (0.0, -8.14, 1.02), (0.0, -8.30, 0.28), 0.036, mat_trim, mat_chrome, mat_dark, parent=gear)
    w_t = H.build_wheel("AH64_TailWheel", 0.22, 0.14, (0.0, -8.34, 0.22), mat_tire=mat_tire, mat_rim=mat_steel, parent=gear)
    for ch in w_t.children:
        if ch.name.endswith("_Hub"):
            _reassign_material(ch, mat_dark)

    # =========================================================================
    # 8. 4-BLADE MAIN ROTOR (HUB Z=3.72) + LONGBOW RADOME + 4-BLADE X-TAIL
    # =========================================================================
    H.build_main_rotor(
        hub_loc=(0.0, 0.0, 3.72), n_blades=4, radius=7.315, chord=0.53,
        hub_r=0.35, mast_h=0.68, mat_metal=mat_steel, mat_dark=mat_dark,
        mat_blade=mat_rotor, sweep_tip=True, longbow_radar=True, mat_radome=mat_trim,
    )
    H.build_tail_rotor(
        hub_loc=(-0.34, -8.46, 3.18), n_blades=4, radius=1.40, chord=0.18,
        x_scissor=True, mat_metal=mat_steel, mat_dark=mat_dark,
        mat_blade=mat_rotor,
    )
    # Consolidate blade & Longbow band materials to stay strictly within <= 22 materials budget
    for obj in bpy.data.objects:
        if obj.type != 'MESH':
            continue
        if obj.name.startswith(("MainBlade_", "TailBlade_")):
            _reassign_material(obj, mat_rotor)
        elif obj.name == "LongbowDrumMid":
            _reassign_material(obj, mat_dark)

    # =========================================================================
    # 9. CONSOLIDATE STATIC EXTERIOR SUB-MESHES (BUDGET <= 220 MESH OBJECTS)
    # =========================================================================
    # Join weapon pods (each ~30-45 objects -> 1)
    for sd, tag in ((-1.0, "L"), (1.0, "R")):
        hy_root = bpy.data.objects.get(f"AH64_Hydra_{sd}")
        if hy_root is not None:
            _join_subtree_meshes(hy_root, f"AH64_HydraPod_{tag}", parent=fus)
        hf_root = bpy.data.objects.get(f"AH64_Hellfire_{sd}")
        if hf_root is not None:
            _join_subtree_meshes(hf_root, f"AH64_HellfireRack_{tag}", parent=fus)

    # Join louver panels & static exterior fittings under Fuselage
    keep_fus = {
        "AH64_MainHull", "AH64_InteriorHull", "AH64_FrameJambs", "AH64_CanopyGlass",
        "AH64_TailBoom", "AH64_VertFin", "AH64_Stabilator_L", "AH64_Stabilator_R",
        "AH64_Wing_-1.0", "AH64_Wing_1.0", "AH64_Doghouse",
        "AH64_HydraPod_L", "AH64_HydraPod_R", "AH64_HellfireRack_L", "AH64_HellfireRack_R",
    }
    louver_objs = []
    detail_objs = []
    stack = list(fus.children)
    while stack:
        cur = stack.pop()
        stack.extend(list(cur.children))
        if cur.type != 'MESH' or cur.name in keep_fus:
            continue
        if any(tok in cur.name for tok in ("TopVent", "EFABVent", "NacVent", "IRSlots")):
            louver_objs.append(cur)
        else:
            detail_objs.append(cur)
    _join_mesh_list(louver_objs, "AH64_Louvers", parent=fus)
    _join_mesh_list(detail_objs, "AH64_ExtDetails", parent=fus)
    # Remove any empty intermediate containers under Fuselage (e.g. M130Chaff, HFAntenna, WSPS)
    for ch in list(fus.children):
        if ch.type == 'EMPTY' and len(ch.children) == 0:
            bpy.data.objects.remove(ch, do_unlink=True)

    # Join LandingGear meshes into MainL, MainR, Tail
    gear_l, gear_r, gear_t = [], [], []
    stack = list(gear.children)
    while stack:
        cur = stack.pop()
        stack.extend(list(cur.children))
        if cur.type != 'MESH':
            continue
        if "_-1.0" in cur.name:
            gear_l.append(cur)
        elif "_1.0" in cur.name:
            gear_r.append(cur)
        else:
            gear_t.append(cur)
    _join_mesh_list(gear_l, "AH64_MainGear_L", parent=gear)
    _join_mesh_list(gear_r, "AH64_MainGear_R", parent=gear)
    _join_mesh_list(gear_t, "AH64_TailGear", parent=gear)
    for ch in list(gear.children):
        if ch.type == 'EMPTY' and len(ch.children) == 0:
            bpy.data.objects.remove(ch, do_unlink=True)

    # Join non-blade rotor hub / mast / tail hub details (keeping MainRotorHub & TailRotorHub + 4+4 blades intact)
    mast_objs = [bpy.data.objects.get(n) for n in ("MainMast", "MastCollar", "SwashStat", "SwashRot", "SwashAct_0", "SwashAct_1", "SwashAct_2")]
    _join_mesh_list([o for o in mast_objs if o is not None], "AH64_MastAssembly")

    mr_hub = bpy.data.objects.get("MainRotorHub")
    if mr_hub is not None:
        hub_parts = []
        stack = list(mr_hub.children)
        while stack:
            cur = stack.pop()
            stack.extend(list(cur.children))
            if cur.type == 'MESH' and not cur.name.startswith("MainBlade_"):
                hub_parts.append(cur)
        _join_mesh_list(hub_parts, "AH64_MainHubAndRadome", parent=mr_hub)

    tr_gbx = [bpy.data.objects.get(n) for n in ("TRGearbox", "TRShaft")]
    _join_mesh_list([o for o in tr_gbx if o is not None], "AH64_TRGearbox")

    tr_hub = bpy.data.objects.get("TailRotorHub")
    if tr_hub is not None:
        tr_parts = []
        stack = list(tr_hub.children)
        while stack:
            cur = stack.pop()
            stack.extend(list(cur.children))
            if cur.type == 'MESH' and not cur.name.startswith("TailBlade_"):
                tr_parts.append(cur)
        _join_mesh_list(tr_parts, "AH64_TailHub", parent=tr_hub)

    # =========================================================================
    # 10. REQUIRED LIGHT EMPTIES
    # =========================================================================
    H.make_empty("NavLeft", loc=(-2.64, 0.50, 1.72))
    H.make_empty("NavRight", loc=(2.64, 0.50, 1.72))
    H.make_empty("NavTail", loc=(0.0, -8.82, 3.30))
    H.make_empty("StrobeTop", loc=(0.0, -8.68, 3.48))
    H.make_empty("StrobeBot", loc=(0.0, -1.00, 1.06))
    H.make_empty("LandingLight", loc=(0.0, 4.95, 1.12))

    return {
        "fuselage": fus,
        "hull_objs": [hull_obj],
        "interior_hull": interior_hull_obj,
        "jambs": jambs_obj,
        "glass": gl_shell,
    }
