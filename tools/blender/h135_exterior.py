"""Builds the Airbus H135 (SP-HXX HEMS) exterior in Blender 4.2 LTS.

Features:
  - Contoured Safran Arrius 2B2+ twin-engine upper cowling with twin intake scoops,
    cooling louvers, and slanted metallic side exhausts
  - True Blender BOOLEAN (solver='EXACT') window cutouts for panoramic wrap-around
    windscreen, lower chin windows, overhead skylights, front crew doors, and
    sliding HEMS cabin doors (main + tall rear quarter window)
  - Opaque inward-facing H135_InteriorHull (-0.026m shell, CULL_BACK) + textured
    H135_FrameJambs + double-walled H135_CanopyGlass
  - Non-overlapping lightmap_pack UVs on H135_MainHull for safe Cycles AO baking
  - High-mounted tailboom, horizontal stabilizer with endplates, shrouded 10-blade
    Fenestron duct with stator vanes, swept upper fin & ventral fin, wire cutters,
    low-profile HEMS skids with bear-paws at Z=0, 4-blade bearingless main rotor
    (HUB Z=3.53) & 10-blade Fenestron (TRP=(0.0, -6.20, 1.95))
"""

from __future__ import annotations

import math
import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

import heli_lib as H
import heli_weathered_tex as W


CAB_STATIONS = [
    (-2.20, 0.34, 2.20, 1.32),
    (-1.85, 0.64, 2.42, 0.96),
    (-1.35, 0.76, 2.52, 0.70),
    (-0.60, 0.80, 2.54, 0.64),
    ( 0.30, 0.80, 2.48, 0.64),
    ( 1.15, 0.78, 2.38, 0.64),
    ( 1.85, 0.72, 2.22, 0.66),
    ( 2.45, 0.56, 1.86, 0.76),
    ( 2.88, 0.35, 1.44, 0.90),
    ( 3.10, 0.14, 1.20, 1.02),
    ( 3.16, 0.02, 1.12, 1.06),
]

Y_MIN_HULL = -2.20
Y_MAX_HULL = 3.16
Z_MIN_HULL = 0.62
Z_MAX_HULL = 2.56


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
    """Builds watertight manifold cutter objects for each H135 window opening."""
    cutters: list[bpy.types.Object] = []

    def _add_cutter(name: str, bm: bmesh.types.BMesh) -> None:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        obj = _bm_to_obj(name, bm, mat_cutter, parent=None, smooth=False, split_angle=0.0)
        cutters.append(obj)

    # 1. Panoramic wrap-around windscreen (port & starboard separated by slim 0.026m center post)
    for tag, sd in (("L", -1.0), ("R", 1.0)):
        bm = bmesh.new()
        y_profs = [
            (1.54, 1.24, 2.34),
            (2.15, 1.30, 2.18),
            (2.86, 1.18, 1.72),
        ]
        rings = []
        for y, zb, zt in y_profs:
            x0, x1 = (sd * 0.94, sd * 0.013) if sd < 0 else (sd * 0.013, sd * 0.94)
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

    # 2. Overhead tinted skylight eyebrow windows (y in [1.14, 1.48], cleanly aft of overhead console)
    for tag, sd in (("L", -1.0), ("R", 1.0)):
        bm = bmesh.new()
        _bm_add_box(bm, 0.36, 0.34, 0.44, loc=(sd * 0.28, 1.31, 2.32), mat_idx=0)
        _add_cutter(f"__Cut_Skylight_{tag}", bm)

    # 3. Lower nose chin windows (y in [2.17, 2.83])
    for tag, sd in (("L", -1.0), ("R", 1.0)):
        bm = bmesh.new()
        _bm_add_box(bm, 0.42, 0.66, 0.48, loc=(sd * 0.28, 2.50, 0.98), rot=(-0.18, 0.0, 0.0), mat_idx=0)
        _add_cutter(f"__Cut_Chin_{tag}", bm)

    # 4. Front crew door windows + sliding HEMS cabin door windows (main + tall rear quarter)
    for tag, sd in (("L", -1.0), ("R", 1.0)):
        for wname, sx, sy, sz, loc in (
            ("DoorFwd",      0.54, 0.72, 0.90, (sd * 0.66,  1.10, 1.68)),
            ("DoorSlide",    0.54, 1.12, 0.88, (sd * 0.68,  0.00, 1.68)),
            ("QuarterSlide", 0.54, 0.66, 0.92, (sd * 0.64, -1.06, 1.68)),
        ):
            bm = bmesh.new()
            _bm_add_box(bm, sx, sy, sz, loc=loc, mat_idx=0)
            _add_cutter(f"__Cut_{wname}_{tag}", bm)

    return cutters


def _apply_hull_non_overlapping_uvs(hull_obj: bpy.types.Object) -> None:
    """Assigns strictly non-overlapping padded UVs to H135_MainHull for clean Cycles AO baking."""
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


def _assign_trim_uvs(obj: bpy.types.Object, y_min: float, y_max: float, z_min: float, z_max: float, subrect=(0.0, 0.0, 1.0, 1.0)) -> None:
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
    """Maps faces of H135_InteriorHull / H135_FrameJambs into the 4 interior texture quadrants."""
    if obj is None or obj.type != 'MESH' or len(obj.data.polygons) == 0:
        return
    if "Jamb" in obj.name:
        r = regions["jambs"]
        W.pack_islands_into_rect(obj, r[0], r[1], r[2], r[3], angle_limit_deg=66.0, island_margin=0.015)
        return

    def _is_floor(f):
        c = f.calc_center_median()
        return c.z < 0.80 and f.normal.z > 0.45

    def _is_liner(f):
        c = f.calc_center_median()
        return (not _is_floor(f)) and (c.z > 1.72 or f.normal.z < -0.35)

    def _is_trim(f):
        return (not _is_floor(f)) and (not _is_liner(f))

    rf = regions["floor"]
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


def _build_fenestron_shroud(center_y: float, center_z: float, r_inner: float, r_outer: float, thickness: float, mat_trim, mat_dark, parent):
    """Builds a crisp edge-split hollow circular Fenestron duct + 5 internal stator vanes."""
    bm = bmesh.new()
    segs = 36
    hx = thickness * 0.5
    ro_l, ro_r, ri_l, ri_r = [], [], [], []
    for i in range(segs):
        a = i / segs * 2.0 * math.pi
        cy = center_y + math.cos(a) * r_outer
        cz = center_z + math.sin(a) * r_outer
        iy = center_y + math.cos(a) * r_inner
        iz = center_z + math.sin(a) * r_inner
        ro_l.append(bm.verts.new(Vector((-hx, cy, cz))))
        ro_r.append(bm.verts.new(Vector((hx, cy, cz))))
        ri_l.append(bm.verts.new(Vector((-hx * 0.90, iy, iz))))
        ri_r.append(bm.verts.new(Vector((hx * 0.90, iy, iz))))

    for i in range(segs):
        inext = (i + 1) % segs
        f1 = bm.faces.new((ro_l[i], ro_r[i], ro_r[inext], ro_l[inext]))
        f1.material_index = 0
        f2 = bm.faces.new((ri_l[inext], ri_r[inext], ri_r[i], ri_l[i]))
        f2.material_index = 1
        f3 = bm.faces.new((ro_l[inext], ri_l[inext], ri_l[i], ro_l[i]))
        f3.material_index = 0
        f4 = bm.faces.new((ro_r[i], ri_r[i], ri_r[inext], ro_r[inext]))
        f4.material_index = 0

    duct = H.add_mesh_object("H135_FenestronDuct", bm, mat=[mat_trim, mat_dark], parent=parent, smooth=True, split_angle=35.0)
    for k in range(5):
        ang = k * 2.0 * math.pi / 5.0 + 0.3
        H.add_box(
            f"H135_Stator_{k}", 0.04, 0.055, r_inner * 0.96,
            loc=(0.07, center_y + math.cos(ang) * r_inner * 0.48, center_z + math.sin(ang) * r_inner * 0.48),
            rot=(ang + math.pi / 2, 0, 0), mat=mat_dark, parent=parent,
        )
    return duct


def build_h135_exterior(mats: dict, interior_regions: dict, hw_regions: dict) -> dict:
    """Builds the Airbus H135 (SP-HXX HEMS) exterior, BOOLEAN cutouts, InteriorHull, FrameJambs, Glass & Rotors."""
    mat_hull = mats["hull"]
    mat_trim = mats["trim"]
    mat_interior = mats["interior"]
    mat_hw = mats["hw"]
    mat_dark = mats["dark"]
    mat_steel = mats["steel"]
    mat_mrotor = mats["mrotor"]
    mat_trotor = mats["trotor"]
    mat_glass = mats["glass"]

    fus = H.make_empty("Fuselage")

    # =========================================================================
    # 1. MAIN FUSELAGE SHELL -> BOOLEAN INNER CAVITY -> BOOLEAN WINDOW CUTOUTS
    # =========================================================================
    cab_outer, _ = H.loft_fuselage(
        "H135_MainHull", CAB_STATIONS, n_len=84, n_rad=56,
        nx=3.4, nt=2.6, nb=3.8, cf=0.45,
        mat_body=mat_hull, glass_fn=None, parent=fus, split_angle=0.0,
    )
    inner_st = _make_offset_stations(CAB_STATIONS, -1.55, 2.98, n_st=44, wall_t=0.026, floor_t=0.036)
    cab_inner, _ = H.loft_fuselage(
        "__H135_InnerCavity", inner_st, n_len=56, n_rad=44,
        nx=3.4, nt=2.6, nb=3.8, cf=0.45,
        mat_body=mat_interior, glass_fn=None, parent=None, split_angle=0.0,
    )
    mat_jamb_tmp = bpy.data.materials.new("__H135_JambTmp")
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

    # Step C: Extract H135_InteriorHull & H135_FrameJambs; retain outer skin on H135_MainHull
    interior_hull_obj = _split_faces_by_mat_index(cab_outer, 1, "H135_InteriorHull", mat_interior, parent=fus, smooth=True, split_angle=40.0)
    jambs_obj = _split_faces_by_mat_index(cab_outer, 2, "H135_FrameJambs", mat_interior, parent=fus, smooth=False, split_angle=0.0)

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
    gl_outer_st = _make_offset_stations(CAB_STATIONS, -1.55, 2.98, n_st=44, wall_t=0.010, floor_t=0.010)
    gl_inner_st = _make_offset_stations(CAB_STATIONS, -1.55, 2.98, n_st=44, wall_t=0.015, floor_t=0.015)
    gl_base, _ = H.loft_fuselage(
        "__H135_GlassBase", gl_outer_st, n_len=72, n_rad=48,
        nx=3.4, nt=2.6, nb=3.8, cf=0.45,
        mat_body=mat_glass, glass_fn=None, parent=None, split_angle=0.0,
    )
    gl_in_obj, _ = H.loft_fuselage(
        "__H135_GlassIn", gl_inner_st, n_len=56, n_rad=44,
        nx=3.4, nt=2.6, nb=3.8, cf=0.45,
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
        pane_obj = bpy.data.objects.new("__H135_PaneTmp", pane_mesh)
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

    gl_shell = _bm_to_obj("H135_CanopyGlass", bm_gl_all, mat_glass, parent=fus, smooth=True, split_angle=40.0)

    # =========================================================================
    # 3. EXTERIOR MULLIONS, WIPERS, HANDLES, SLIDING RAILS, PITOTS & WIRE CUTTERS
    # =========================================================================
    H.add_box_polyline("H135_CenterPost", [(0.0, 2.86, 1.24), (0.0, 2.38, 1.78), (0.0, 1.54, 2.28)], 0.013, mat=mat_dark, parent=fus)
    H.add_box_polyline("H135_ClamshellSeam", [(0.0, -2.14, 1.18), (0.0, -2.00, 1.72), (0.0, -1.88, 2.18)], 0.013, mat=mat_dark, parent=fus)
    for sd in (-1.0, 1.0):
        H.add_box(f"H135_Wiper_{sd}", 0.013, 0.40, 0.013, loc=(sd * 0.24, 2.55, 1.62), rot=(0.76, 0, -sd * 0.16), mat=mat_dark, parent=fus)
        for yp in (1.50, 0.66, -0.64):
            hw = 0.75 if yp > 0 else 0.79
            H.add_box_polyline(f"H135_Pillar_{sd}_{yp:.2f}", [(sd * hw, yp, 0.90), (sd * hw, yp, 1.72), (sd * hw * 0.62, yp, 2.28)], 0.013, mat=mat_dark, parent=fus)
        H.add_box(f"H135_HandleF_{sd}", 0.026, 0.13, 0.028, loc=(sd * 0.79, 0.78, 1.22), mat=mat_steel, parent=fus, bevel=0.004)
        H.add_box(f"H135_HandleS_{sd}", 0.026, 0.13, 0.028, loc=(sd * 0.81, 0.45, 1.22), mat=mat_steel, parent=fus, bevel=0.004)
        H.add_box_polyline(f"H135_DoorRail_{sd}", [(sd * 0.80, -1.48, 1.38), (sd * 0.81, -0.52, 1.38)], 0.014, mat=mat_steel, parent=fus)
        H.add_cylinder(f"H135_NoseLamp_{sd}", 0.046, 0.050, 0.045, 16, loc=(sd * 0.14, 3.09, 1.06), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=fus)
        H.add_cylinder(f"H135_Pitot_{sd}", 0.008, 0.012, 0.34, 8, loc=(sd * 0.24, 3.14, 1.18), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=fus)
    H.add_cylinder("H135_NoseSensor", 0.012, 0.018, 0.26, 8, loc=(0.0, 3.18, 0.96), rot=(math.pi / 2 + 0.22, 0, 0), mat=mat_dark, parent=fus)

    H.add_wire_cutter("H135_WSPS_Top", loc=(0.0, 1.60, 2.34), top=True, mat=mat_dark, parent=fus)
    H.add_wire_cutter("H135_WSPS_Bot", loc=(0.0, 2.25, 0.68), top=False, mat=mat_dark, parent=fus)
    H.add_wedge("H135_UHF", 0.018, 0.20, 0.28, taper_x=0.5, taper_z=0.5, loc=(0.0, -3.20, 2.38), rot=(-0.20, 0, 0), mat=mat_steel, parent=fus)

    # =========================================================================
    # 4. SAFRAN ARRIUS 2B2+ TWIN COWLING, TAILBOOM, STAB & FENESTRON (mat_trim)
    # =========================================================================
    trim_parts = []
    cowl_st = [
        (-2.22, [(0.0, 2.50), (0.20, 2.48), (0.28, 2.28), (0.22, 2.10), (0.0, 2.10)]),
        (-1.45, [(0.0, 2.90), (0.42, 2.88), (0.58, 2.58), (0.52, 2.26), (0.0, 2.26)]),
        (-0.55, [(0.0, 3.02), (0.48, 3.00), (0.66, 2.66), (0.60, 2.34), (0.0, 2.34)]),
        ( 0.38, [(0.0, 2.96), (0.44, 2.94), (0.58, 2.62), (0.52, 2.34), (0.0, 2.34)]),
        ( 1.08, [(0.0, 2.68), (0.26, 2.66), (0.36, 2.44), (0.30, 2.26), (0.0, 2.26)]),
        ( 1.38, [(0.0, 2.42), (0.10, 2.40), (0.14, 2.34), (0.10, 2.28), (0.0, 2.28)]),
    ]
    deck_obj = H.loft_faceted("H135_EngineDeck", cowl_st, mat=mat_trim, parent=fus, bevel_width=0.014, split_angle=22.0)
    trim_parts.append(deck_obj)

    for sd in (-1.0, 1.0):
        intake = H.add_box(f"H135_IntakeBox_{sd}", 0.24, 0.44, 0.26, loc=(sd * 0.34, 0.72, 2.66), mat=mat_trim, parent=fus, bevel=0.015)
        trim_parts.append(intake)
        H.add_cylinder(f"H135_Intake_{sd}", 0.14, 0.15, 0.14, 18, loc=(sd * 0.34, 0.94, 2.66), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=fus)
        H.add_louver_panel(f"H135_EngVent_{sd}", 0.24, 0.62, 0.03, 6, loc=(sd * 0.63, -0.58, 2.62), rot=(0, sd * math.pi / 2, 0), mat_frame=mat_dark, mat_dark=mat_dark, parent=fus)
        exh_out = H.add_cylinder(f"H135_Exhaust_{sd}", 0.135, 0.155, 0.52, 18, loc=(sd * 0.40, -1.80, 2.52), rot=(math.pi / 2 - 0.14, 0, sd * 0.32), mat=mat_hw, parent=fus)
        _set_hw_uv_quadrant(exh_out, hw_regions["exhaust"])
        H.add_cylinder(f"H135_ExhaustIn_{sd}", 0.11, 0.11, 0.54, 16, loc=(sd * 0.41, -1.82, 2.52), rot=(math.pi / 2 - 0.14, 0, sd * 0.32), mat=mat_dark, parent=fus)

    boom_st = [
        (-5.80, [(0.0, 2.04), (0.11, 2.02), (0.16, 1.86), (0.11, 1.70), (0.0, 1.68)]),
        (-3.80, [(0.0, 2.18), (0.18, 2.16), (0.26, 1.90), (0.18, 1.66), (0.0, 1.64)]),
        (-1.75, [(0.0, 2.36), (0.26, 2.34), (0.37, 1.98), (0.26, 1.60), (0.0, 1.58)]),
    ]
    boom_obj = H.loft_faceted("H135_TailBoom", boom_st, mat=mat_trim, parent=fus, bevel_width=0.010, split_angle=24.0)
    spine_st = [
        (-5.65, [(0.0, 2.14), (0.07, 2.12), (0.08, 2.00), (0.0, 2.00)]),
        (-1.85, [(0.0, 2.48), (0.10, 2.46), (0.12, 2.34), (0.0, 2.34)]),
    ]
    spine_obj = H.loft_faceted("H135_DriveSpine", spine_st, mat=mat_trim, parent=fus, split_angle=24.0)
    h_r = H.add_airfoil_fin("H135_HStab_R", (0.18, -4.35, 1.86), 0.48, (1.18, -4.52, 1.86), 0.36, thickness=0.11, axis='Z', mat=mat_trim, parent=fus)
    h_l = H.add_airfoil_fin("H135_HStab_L", (-0.18, -4.35, 1.86), 0.48, (-1.18, -4.52, 1.86), 0.36, thickness=0.11, axis='Z', mat=mat_trim, parent=fus)
    trim_parts.extend([boom_obj, spine_obj, h_r, h_l])
    for sd in (-1.0, 1.0):
        ep = H.add_airfoil_fin(f"H135_Endplate_{sd}", (sd * 1.18, -4.46, 1.58), 0.40, (sd * 1.18, -4.64, 2.18), 0.30, thickness=0.09, axis='X', mat=mat_trim, parent=fus)
        trim_parts.append(ep)

    fen_y, fen_z = -6.20, 1.95
    duct_obj = _build_fenestron_shroud(fen_y, fen_z, r_inner=0.52, r_outer=0.73, thickness=0.28, mat_trim=mat_trim, mat_dark=mat_dark, parent=fus)
    up_fin = H.add_airfoil_fin("H135_UpperFin", (0.0, -5.78, 2.48), 0.74, (0.0, -6.72, 3.55), 0.42, thickness=0.12, axis='X', mat=mat_trim, parent=fus)
    lo_fin = H.add_airfoil_fin("H135_LowerFin", (0.0, -5.82, 1.36), 0.56, (0.0, -6.18, 0.92), 0.26, thickness=0.11, axis='X', mat=mat_trim, parent=fus)
    trim_parts.extend([duct_obj, up_fin, lo_fin])

    for tp in trim_parts:
        _assign_trim_uvs(tp, -6.95, 3.20, 0.0, 3.60, subrect=(0.0, 0.0, 1.0, 1.0))

    H.add_tube("H135_TailSkid", [(0.0, -5.95, 0.96), (0.0, -6.18, 0.82), (0.0, -6.50, 0.92)], 0.020, 8, mat=mat_steel, parent=fus)

    # =========================================================================
    # 5. FIXED SKIDS + BEAR-PAWS AT Z = 0 & ROTORS (HUB Z = 3.53, TRP = (0, -6.20, 1.95))
    # =========================================================================
    H.build_skids(
        half_track=1.15, y_front=2.15, y_rear=-1.85, skid_r=0.052,
        strut_top_z=0.72, y_strut_f=1.18, y_strut_r=-0.92, top_half_w=0.68,
        mat_skid=mat_dark, mat_step=mat_dark, bear_paws=True,
    )

    H.build_main_rotor(
        hub_loc=(0.0, 0.0, 3.53), n_blades=4, radius=5.20, chord=0.27,
        hub_r=0.22, mast_h=0.46, mat_metal=mat_steel, mat_dark=mat_dark,
        mat_blade=mat_mrotor, sweep_tip=True, beanie_color=(0.14, 0.15, 0.17),
    )
    H.build_tail_rotor(
        hub_loc=(0.0, fen_y, fen_z), n_blades=10, radius=0.50, chord=0.065,
        fenestron=True, mat_metal=mat_steel, mat_dark=mat_dark,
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
    beanie_obj = bpy.data.objects.get("HubBeanie")
    if beanie_obj is not None:
        beanie_obj.data.materials.clear()
        beanie_obj.data.materials.append(mat_dark)

    # =========================================================================
    # 6. REQUIRED LIGHT EMPTIES
    # =========================================================================
    H.make_empty("NavLeft", loc=(-1.18, -4.52, 2.16))
    H.make_empty("NavRight", loc=(1.18, -4.52, 2.16))
    H.make_empty("NavTail", loc=(0.0, -6.92, 1.95))
    H.make_empty("StrobeTop", loc=(0.0, -6.72, 3.58))
    H.make_empty("StrobeBot", loc=(0.0, -0.40, 0.60))
    H.make_empty("LandingLight", loc=(0.0, 3.10, 1.06))

    return {
        "fuselage": fus,
        "hull_objs": [cab_outer],
        "interior_hull": interior_hull_obj,
        "jambs": jambs_obj,
        "glass": gl_shell,
    }
