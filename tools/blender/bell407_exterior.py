"""Builds the Bell 407GXi (D-HBEN) exterior in Blender 4.2 LTS.

Features:
  - Contoured Rolls-Royce 250-C47E upper engine cowling with side intake scoops,
    cooling screen array, and upturned dorsal exhaust stack
  - True Blender BOOLEAN (solver='EXACT') window cutouts for wrap-around windscreen,
    lower chin windows, overhead skylights, and 4 multi-pane cabin doors
  - Opaque inward-facing B407_InteriorHull (-0.028m shell, CULL_BACK) + textured
    B407_FrameJambs + double-walled B407_WindowGlass* / B407_CanopyGlass*
  - Non-overlapping planar/packed UVs on B407_MainHull for safe Cycles AO baking
  - Twin endplate horizontal stabilizer, ventral/dorsal fins, high sky-blue skids at Z=0,
    4-blade composite main rotor (HUB Z=3.50) & port 2-blade tail rotor (TRP=(-0.30, -6.75, 1.97))
"""

from __future__ import annotations

import math
import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

import heli_lib as H
import heli_weathered_tex as W


CAB_STATIONS = [
    (-2.05, 0.28, 2.02, 1.38),
    (-1.60, 0.46, 2.22, 1.04),
    (-1.05, 0.64, 2.38, 0.72),
    (-0.35, 0.71, 2.40, 0.62),
    ( 0.45, 0.71, 2.34, 0.60),
    ( 1.25, 0.68, 2.20, 0.60),
    ( 1.95, 0.60, 1.94, 0.64),
    ( 2.48, 0.44, 1.60, 0.76),
    ( 2.86, 0.24, 1.30, 0.92),
    ( 3.02, 0.09, 1.15, 1.03),
    ( 3.08, 0.02, 1.09, 1.06),
]

Y_MIN_HULL = -2.05
Y_MAX_HULL = 3.08
Z_MIN_HULL = 0.56
Z_MAX_HULL = 2.44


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


def _bm_to_obj(name: str, bm: bmesh.types.BMesh, mats, parent=None, smooth: bool = True, split_angle: float = 34.0, uv_scale: float = 0.5) -> bpy.types.Object:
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


def _make_offset_stations(base_stations, y0: float, y1: float, n_st: int, wall_t: float, floor_t: float) -> list[tuple[float, float, float, float]]:
    out = []
    for i in range(n_st + 1):
        u = i / float(n_st)
        y = y0 + (y1 - y0) * u
        hw = H._cr_interp(base_stations, y, 1)
        zt = H._cr_interp(base_stations, y, 2)
        zb = H._cr_interp(base_stations, y, 3)
        hw_i = max(0.015, hw - wall_t)
        zt_i = zt - wall_t
        zb_i = zb + floor_t
        if zt_i <= zb_i + 0.04:
            mid = 0.5 * (zt + zb)
            zt_i = mid + 0.02
            zb_i = mid - 0.02
        out.append((y, hw_i, zt_i, zb_i))
    return out


def _build_window_cutter_objs(mat_cutter) -> list[bpy.types.Object]:
    """Builds individual watertight manifold cutter objects for each Bell 407 window opening."""
    cutters: list[bpy.types.Object] = []

    def _add_cutter(name: str, bm: bmesh.types.BMesh) -> None:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        obj = _bm_to_obj(name, bm, mat_cutter, parent=None, smooth=False, split_angle=0.0)
        cutters.append(obj)

    # 1. Wrap-around panoramic windscreen (port & starboard separated by slim 0.024m center post)
    for tag, sd in (("L", -1.0), ("R", 1.0)):
        bm = bmesh.new()
        y_profs = [
            (1.44, 1.24, 2.26),
            (2.00, 1.32, 2.08),
            (2.70, 1.22, 1.62),
        ]
        rings = []
        for y, zb, zt in y_profs:
            x0, x1 = (sd * 0.92, sd * 0.012) if sd < 0 else (sd * 0.012, sd * 0.92)
            rings.append([
                bm.verts.new(Vector((x0, y, zb))),
                bm.verts.new(Vector((x1, y, zb))),
                bm.verts.new(Vector((x1, y, zt))),
                bm.verts.new(Vector((x0, y, zt))),
            ])
        for i in range(len(rings) - 1):
            r0, r1 = rings[i], rings[i + 1]
            for j in range(4):
                jn = (j + 1) % 4
                bm.faces.new((r0[j], r1[j], r1[jn], r0[jn]))
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
        _add_cutter(f"__Cut_Windscreen_{tag}", bm)

    # 2. Overhead tinted skylight eyebrow windows (y in [1.06, 1.38])
    for tag, sd in (("L", -1.0), ("R", 1.0)):
        bm = bmesh.new()
        _bm_add_box(bm, 0.36, 0.32, 0.46, loc=(sd * 0.27, 1.22, 2.24), mat_idx=0)
        _add_cutter(f"__Cut_Skylight_{tag}", bm)

    # 3. Lower nose chin / toe windows (y in [2.20, 2.82])
    for tag, sd in (("L", -1.0), ("R", 1.0)):
        bm = bmesh.new()
        _bm_add_box(bm, 0.38, 0.62, 0.48, loc=(sd * 0.27, 2.51, 0.94), rot=(-0.18, 0.0, 0.0), mat_idx=0)
        _add_cutter(f"__Cut_Chin_{tag}", bm)

    # 4. Multi-pane front & aft cabin doors (port & starboard)
    for tag, sd in (("L", -1.0), ("R", 1.0)):
        for wname, sx, sy, sz, loc in (
            ("DoorFwdUp",  0.50, 0.76, 0.90, (sd * 0.62,  1.00, 1.67)),
            ("DoorFwdLo",  0.46, 0.60, 0.28, (sd * 0.66,  1.00, 0.98)),
            ("DoorAftUp",  0.50, 0.96, 0.92, (sd * 0.64,  0.00, 1.70)),
            ("DoorAftLo",  0.46, 0.80, 0.28, (sd * 0.68,  0.00, 1.00)),
            ("QuarterWin", 0.48, 0.42, 0.82, (sd * 0.60, -0.81, 1.69)),
        ):
            bm = bmesh.new()
            _bm_add_box(bm, sx, sy, sz, loc=loc, mat_idx=0)
            _add_cutter(f"__Cut_{wname}_{tag}", bm)

    return cutters


def _apply_hull_non_overlapping_uvs(hull_obj: bpy.types.Object) -> None:
    """Assigns strictly non-overlapping padded UVs (ratio ~ 0.0 <= 0.12) to B407_MainHull
    so Cycles AO bake passes cleanly while 3D livery rasterization paints D-HBEN seamlessly."""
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
    """Maps faces of B407_InteriorHull / B407_FrameJambs into the 4 interior texture quadrants."""
    if obj is None or obj.type != 'MESH' or len(obj.data.polygons) == 0:
        return
    if "Jamb" in obj.name:
        r = regions["jambs"]
        W.pack_islands_into_rect(obj, r[0], r[1], r[2], r[3], angle_limit_deg=66.0, island_margin=0.015)
        return

    def _is_floor(f):
        c = f.calc_center_median()
        return c.z < 0.78 and f.normal.z > 0.45

    def _is_liner(f):
        c = f.calc_center_median()
        return (not _is_floor(f)) and (c.z > 1.65 or f.normal.z < -0.35)

    def _is_trim(f):
        return (not _is_floor(f)) and (not _is_liner(f))

    rf = regions["carpet"]
    rl = regions["liner"]
    rt = regions["trim"]
    W.pack_islands_into_rect(obj, rf[0], rf[1], rf[2], rf[3], face_filter=_is_floor)
    W.pack_islands_into_rect(obj, rl[0], rl[1], rl[2], rl[3], face_filter=_is_liner)
    W.pack_islands_into_rect(obj, rt[0], rt[1], rt[2], rt[3], face_filter=_is_trim)


def _split_faces_by_mat_index(src_obj: bpy.types.Object, mat_idx: int, new_name: str, new_mat, parent, smooth: bool = True, split_angle: float = 34.0) -> bpy.types.Object:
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


def build_bell407_exterior(mats: dict, interior_regions: dict, hw_regions: dict) -> dict:
    """Builds the Bell 407GXi exterior, BOOLEAN window cutouts, InteriorHull, FrameJambs, Glass, and Rotors."""
    mat_hull = mats["hull"]
    mat_trim = mats["trim"]
    mat_interior = mats["interior"]
    mat_dark = mats["dark"]
    mat_steel = mats["steel"]
    mat_hw = mats["hw"]
    mat_rotor = mats["rotor"]
    mat_glass = mats["glass"]

    fus = H.make_empty("Fuselage")

    # =========================================================================
    # 1. MAIN FUSELAGE SHELL -> BOOLEAN INNER CAVITY -> BOOLEAN WINDOW CUTOUTS
    # =========================================================================
    cab_outer, _ = H.loft_fuselage(
        "B407_MainHull", CAB_STATIONS, n_len=84, n_rad=56,
        nx=3.2, nt=2.5, nb=3.6, cf=0.44,
        mat_body=mat_hull, glass_fn=None, parent=fus, split_angle=0.0,
    )
    inner_st = _make_offset_stations(CAB_STATIONS, -1.10, 2.92, n_st=42, wall_t=0.028, floor_t=0.036)
    cab_inner, _ = H.loft_fuselage(
        "__B407_InnerCavity", inner_st, n_len=56, n_rad=44,
        nx=3.2, nt=2.5, nb=3.6, cf=0.44,
        mat_body=mat_interior, glass_fn=None, parent=None, split_angle=0.0,
    )
    mat_jamb_tmp = bpy.data.materials.new("__B407_JambTmp")
    cab_outer.data.materials.append(mat_interior)  # slot 1 = InteriorHull
    cab_outer.data.materials.append(mat_jamb_tmp)  # slot 2 = FrameJambs

    # Step A: Carve hollow cabin interior cavity (slot 1 = InteriorHull)
    mod_in = cab_outer.modifiers.new(name="InnerCavity", type='BOOLEAN')
    mod_in.operation = 'DIFFERENCE'
    mod_in.solver = 'EXACT'
    mod_in.object = cab_inner
    bpy.context.view_layer.objects.active = cab_outer
    bpy.ops.object.modifier_apply(modifier=mod_in.name)
    bpy.data.objects.remove(cab_inner, do_unlink=True)

    # Step B: Cut true window openings through BOTH outer skin & inner skin (slot 2 = FrameJambs)
    cutter_objs = _build_window_cutter_objs(mat_jamb_tmp)

    bpy.context.view_layer.objects.active = cab_outer
    for cut_p in cutter_objs:
        mod_win = cab_outer.modifiers.new(name="WindowCut", type='BOOLEAN')
        mod_win.operation = 'DIFFERENCE'
        mod_win.solver = 'EXACT'
        mod_win.object = cut_p
        bpy.ops.object.modifier_apply(modifier=mod_win.name)

    # Step C: Extract B407_InteriorHull (slot 1) & B407_FrameJambs (slot 2), keep outer skin (slot 0) on B407_MainHull
    interior_hull_obj = _split_faces_by_mat_index(cab_outer, 1, "B407_InteriorHull", mat_interior, parent=fus, smooth=True, split_angle=40.0)
    jambs_obj = _split_faces_by_mat_index(cab_outer, 2, "B407_FrameJambs", mat_interior, parent=fus, smooth=False, split_angle=0.0)

    # Clean outer skin on cab_outer
    bm_outer = bmesh.new()
    bm_outer.from_mesh(cab_outer.data)
    del_faces = [f for f in bm_outer.faces if f.material_index != 0]
    if del_faces:
        bmesh.ops.delete(bm_outer, geom=del_faces, context='FACES')
        loose = [v for v in bm_outer.verts if not v.link_faces]
        if loose:
            bmesh.ops.delete(bm_outer, geom=loose, context='VERTS')
    bmesh.ops.recalc_face_normals(bm_outer, faces=bm_outer.faces)
    H._apply_edge_split(bm_outer, 34.0)
    bm_outer.to_mesh(cab_outer.data)
    bm_outer.free()
    while len(cab_outer.data.materials) > 1:
        cab_outer.data.materials.pop()
    if len(cab_outer.data.polygons) > 0:
        cab_outer.data.polygons.foreach_set("use_smooth", [True] * len(cab_outer.data.polygons))
    cab_outer.data.update()

    _apply_hull_non_overlapping_uvs(cab_outer)
    _assign_interior_uv_regions(interior_hull_obj, interior_regions)
    _assign_interior_uv_regions(jambs_obj, interior_regions)

    # =========================================================================
    # 2. DOUBLE-WALLED CURVED GLAZING VIA EXACT BOOLEAN INTERSECTION
    # =========================================================================
    gl_outer_st = _make_offset_stations(CAB_STATIONS, -1.10, 2.92, n_st=42, wall_t=0.011, floor_t=0.011)
    gl_inner_st = _make_offset_stations(CAB_STATIONS, -1.10, 2.92, n_st=42, wall_t=0.016, floor_t=0.016)
    gl_base, _ = H.loft_fuselage(
        "__B407_GlassBase", gl_outer_st, n_len=72, n_rad=48,
        nx=3.2, nt=2.5, nb=3.6, cf=0.44,
        mat_body=mat_glass, glass_fn=None, parent=None, split_angle=0.0,
    )
    gl_in_obj, _ = H.loft_fuselage(
        "__B407_GlassIn", gl_inner_st, n_len=56, n_rad=44,
        nx=3.2, nt=2.5, nb=3.6, cf=0.44,
        mat_body=mat_glass, glass_fn=None, parent=None, split_angle=0.0,
    )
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
        pane_obj = bpy.data.objects.new("__B407_PaneTmp", pane_mesh)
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

    gl_shell = _bm_to_obj("B407_CanopyGlass", bm_gl_all, mat_glass, parent=fus, smooth=True, split_angle=40.0)

    # =========================================================================
    # 3. EXTERIOR MULLIONS, WIPERS, HANDLES, PITOTS & NOSE LANDING LAMP
    # =========================================================================
    H.add_box_polyline("B407_WindscreenCenterPost", [(0.0, 2.70, 1.24), (0.0, 2.15, 1.78), (0.0, 1.44, 2.16)], 0.012, mat=mat_dark, parent=fus)
    for sd in (-1.0, 1.0):
        H.add_box(f"B407_Wiper_{sd}", 0.012, 0.38, 0.012, loc=(sd * 0.22, 2.38, 1.56), rot=(0.78, 0, -sd * 0.15), mat=mat_dark, parent=fus)
        for yz in (1.40, 0.56, -0.54):
            H.add_box_polyline(f"B407_DoorPillar_{sd}_{yz:.2f}", [(sd * 0.68, yz, 0.86), (sd * 0.70, yz, 1.62), (sd * 0.46, yz, 2.12)], 0.012, mat=mat_dark, parent=fus)
        H.add_box(f"B407_HandleF_{sd}", 0.024, 0.13, 0.026, loc=(sd * 0.705, 0.68, 1.18), mat=mat_steel, parent=fus, bevel=0.004)
        H.add_box(f"B407_HandleR_{sd}", 0.024, 0.13, 0.026, loc=(sd * 0.715, -0.45, 1.18), mat=mat_steel, parent=fus, bevel=0.004)
        H.add_cylinder(f"B407_Pitot_{sd}", 0.007, 0.011, 0.28, 8, loc=(sd * 0.18, 2.98, 1.16), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=fus)
    H.add_cylinder("B407_NoseLamp", 0.062, 0.068, 0.05, 18, loc=(0.0, 3.04, 1.06), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=fus)

    # =========================================================================
    # 4. CONTOURED ROLLS-ROYCE 250-C47E COWLING, TAILBOOM, STAB & FINS (mat_trim)
    # =========================================================================
    trim_parts = []
    cowl_st = [
        (-2.02, [(0.0, 2.28), (0.18, 2.26), (0.25, 2.08), (0.20, 1.92), (0.0, 1.92)]),
        (-1.30, [(0.0, 2.74), (0.32, 2.72), (0.44, 2.44), (0.38, 2.14), (0.0, 2.14)]),
        (-0.38, [(0.0, 2.86), (0.36, 2.84), (0.50, 2.54), (0.44, 2.22), (0.0, 2.22)]),
        ( 0.38, [(0.0, 2.76), (0.32, 2.74), (0.44, 2.48), (0.38, 2.22), (0.0, 2.22)]),
        ( 0.98, [(0.0, 2.54), (0.24, 2.52), (0.32, 2.34), (0.26, 2.16), (0.0, 2.16)]),
        ( 1.24, [(0.0, 2.36), (0.12, 2.34), (0.16, 2.24), (0.12, 2.14), (0.0, 2.14)]),
    ]
    cowl_obj = H.loft_faceted("B407_EngineCowl", cowl_st, mat=mat_trim, parent=fus, bevel_width=0.014, split_angle=22.0)
    trim_parts.append(cowl_obj)

    for sd in (-1.0, 1.0):
        scoop = H.add_wedge(f"B407_IntakeScoop_{sd}", 0.14, 0.54, 0.24, taper_x=0.65, taper_z=0.75, loc=(sd * 0.41, 0.48, 2.48), mat=mat_trim, parent=fus, bevel=0.012)
        trim_parts.append(scoop)
        H.add_box(f"B407_IntakeHole_{sd}", 0.09, 0.06, 0.17, loc=(sd * 0.41, 0.74, 2.48), mat=mat_dark, parent=fus)
        for sk in range(5):
            yy_sc = -0.35 - sk * 0.17
            H.add_box(f"B407_CoolScreen_{sd}_{sk}", 0.024, 0.11, 0.11, loc=(sd * 0.46, yy_sc, 2.50), mat=mat_dark, parent=fus)

    exh_out = H.add_cylinder("B407_DorsalExhaust", 0.15, 0.17, 0.40, 20, loc=(0.0, -1.52, 2.80), rot=(math.radians(42.0), 0, 0), mat=mat_hw, parent=fus)
    _set_hw_uv_quadrant(exh_out, hw_regions["exhaust"])
    H.add_cylinder("B407_DorsalExhaustIn", 0.125, 0.125, 0.42, 18, loc=(0.0, -1.53, 2.81), rot=(math.radians(42.0), 0, 0), mat=mat_dark, parent=fus)

    boom_stations = [
        (-6.80, 0.110, 1.96, 1.74),
        (-4.50, 0.200, 2.00, 1.56),
        (-1.95, 0.300, 2.06, 1.38),
    ]
    boom_obj, _ = H.loft_fuselage("B407_TailBoom", boom_stations, n_len=44, n_rad=32, nx=2.2, nt=2.2, nb=2.2, cf=0.5, mat_body=mat_trim, parent=fus)
    spine_st = [
        (-6.60, [(0.0, 2.05), (0.06, 2.03), (0.07, 1.94), (0.0, 1.94)]),
        (-2.00, [(0.0, 2.18), (0.09, 2.16), (0.11, 2.04), (0.0, 2.04)]),
    ]
    spine_obj = H.loft_faceted("B407_DriveSpine", spine_st, mat=mat_trim, parent=fus, split_angle=24.0)
    h_r = H.add_airfoil_fin("B407_HStab_R", (0.14, -4.75, 1.78), 0.50, (1.06, -4.85, 1.78), 0.42, thickness=0.11, axis='Z', mat=mat_trim, parent=fus)
    h_l = H.add_airfoil_fin("B407_HStab_L", (-0.14, -4.75, 1.78), 0.50, (-1.06, -4.85, 1.78), 0.42, thickness=0.11, axis='Z', mat=mat_trim, parent=fus)
    trim_parts.extend([boom_obj, spine_obj, h_r, h_l])
    for sd in (-1.0, 1.0):
        ep = H.add_airfoil_fin(f"B407_Endplate_{sd}", (sd * 1.06, -4.78, 1.46), 0.46, (sd * 1.06, -4.92, 2.10), 0.40, thickness=0.08, axis='X', mat=mat_trim, parent=fus)
        trim_parts.append(ep)

    up_fin = H.add_airfoil_fin("B407_UpperFin", (0.0, -6.28, 1.88), 0.66, (0.0, -7.12, 3.06), 0.34, thickness=0.11, axis='X', mat=mat_trim, parent=fus)
    lo_fin = H.add_airfoil_fin("B407_LowerFin", (0.0, -6.34, 1.76), 0.52, (0.0, -6.96, 0.96), 0.28, thickness=0.10, axis='X', mat=mat_trim, parent=fus)
    trim_parts.extend([up_fin, lo_fin])

    for tp in trim_parts:
        _assign_trim_uvs(tp, -7.25, 3.12, 0.0, 3.15, subrect=(0.0, 0.0, 1.0, 1.0))

    H.add_tube("B407_TailSkid", [(0.0, -6.48, 1.00), (0.0, -6.82, 0.84), (0.0, -7.16, 0.94)], 0.020, 8, mat=mat_steel, parent=fus)
    H.add_wedge("B407_VHF", 0.016, 0.20, 0.30, taper_x=0.5, taper_z=0.5, loc=(0.0, -3.55, 2.20), rot=(-0.22, 0, 0), mat=mat_steel, parent=fus)

    # =========================================================================
    # 5. HIGH SKIDS AT Z = 0 & ROTORS (MAIN HUB Z = 3.50, TAIL TRP = -0.30, -6.75, 1.97)
    # =========================================================================
    gear_empty = H.build_skids(
        half_track=1.145, y_front=2.15, y_rear=-1.55, skid_r=0.048,
        strut_top_z=0.70, y_strut_f=1.22, y_strut_r=-0.70, top_half_w=0.62,
        mat_skid=mat_trim, mat_step=mat_dark,
    )
    # Map skids onto sky-blue region of trim atlas (top-right sky-blue zone y in [-0.5, 1.0], z in [2.3, 2.9])
    for ch in gear_empty.children:
        if ch.type == 'MESH' and ch.data.materials and ch.data.materials[0] == mat_trim:
            _assign_trim_uvs(ch, -2.5, 2.5, -1.0, 1.0, subrect=(0.55, 0.72, 0.82, 0.96))

    H.build_main_rotor(
        hub_loc=(0.0, 0.0, 3.50), n_blades=4, radius=5.335, chord=0.27,
        hub_r=0.24, mast_h=0.56, mat_metal=mat_steel, mat_dark=mat_dark,
        mat_blade=mat_rotor, beanie_color=(0.44, 0.60, 0.76),
    )
    H.build_tail_rotor(
        hub_loc=(-0.30, -6.75, 1.97), n_blades=2, radius=0.825, chord=0.135,
        mat_metal=mat_steel, mat_dark=mat_dark,
        mat_blade=mat_rotor,
    )
    for obj in bpy.data.objects:
        if obj.type != 'MESH':
            continue
        if obj.name.startswith(("MainBlade_", "TailBlade_")):
            obj.data.materials.clear()
            obj.data.materials.append(mat_rotor)
            for p in obj.data.polygons:
                p.material_index = 0
    beanie_obj = bpy.data.objects.get("HubBeanie")
    if beanie_obj is not None:
        beanie_obj.data.materials.clear()
        beanie_obj.data.materials.append(mat_trim)
        _assign_trim_uvs(beanie_obj, -1.0, 1.0, -1.0, 1.0, subrect=(0.55, 0.72, 0.82, 0.96))

    # =========================================================================
    # 6. REQUIRED LIGHT EMPTIES
    # =========================================================================
    H.make_empty("NavLeft", loc=(-1.06, -4.85, 2.08))
    H.make_empty("NavRight", loc=(1.06, -4.85, 2.08))
    H.make_empty("NavTail", loc=(0.0, -6.90, 1.88))
    H.make_empty("StrobeTop", loc=(0.0, -7.12, 3.10))
    H.make_empty("StrobeBot", loc=(0.0, -0.40, 0.56))
    H.make_empty("LandingLight", loc=(0.0, 3.06, 1.06))

    return {
        "fuselage": fus,
        "hull_objs": [cab_outer],
        "interior_hull": interior_hull_obj,
        "jambs": jambs_obj,
        "glass": gl_shell,
    }
