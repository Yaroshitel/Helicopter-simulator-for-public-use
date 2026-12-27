"""Builds the Robinson R22 Beta II (CC-AOP) weathered exterior, Boolean window cutouts,
opaque inward-facing R22_InteriorHull, textured R22_FrameJambs, clearcoat glazing,
exposed Lycoming O-360-J2A flat-4 engine, cooling fan volute, steel-tube truss,
low tubular skids, 2-blade main rotor, and port 2-blade tail rotor.
"""

from __future__ import annotations

import math
import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

import heli_lib as H
import heli_weathered_tex as W


# ---------------------------------------------------------------------------
# BILATERAL SIDE-ELEVATION UV PROJECTION & HARDWARE ATLAS REGIONS
# ---------------------------------------------------------------------------

# Consolidated exterior hardware atlas (1024x512) UV rects
HW_RECTS = {
    "skid":  (0.02, 0.52, 0.31, 0.98),
    "dark":  (0.35, 0.52, 0.64, 0.98),
    "steel": (0.68, 0.52, 0.98, 0.98),
    "eng":   (0.02, 0.02, 0.48, 0.48),
    "exh":   (0.52, 0.02, 0.98, 0.48),
}


def apply_side_atlas_uvs(obj, y_min: float, y_max: float, z_min: float, z_max: float) -> None:
    """Assigns non-overlapping Port/Starboard side-elevation atlas UVs using half-perimeter angle."""
    if obj is None or obj.type != 'MESH' or len(obj.data.polygons) == 0:
        return
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    uv_layer = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")
    bm.normal_update()
    dy = max(y_max - y_min, 1e-4)
    z_mid = 0.5 * (z_min + z_max)
    z_half = max(0.5 * (z_max - z_min), 1e-4)
    mw = obj.matrix_world
    for f in bm.faces:
        c_world = mw @ f.calc_center_median()
        n_world = (mw.to_3x3() @ f.normal)
        is_stbd = (c_world.x > 1e-4) or (abs(c_world.x) <= 1e-4 and n_world.x > 0.0)
        for lp in f.loops:
            p = mw @ lp.vert.co
            ty = min(max((p.y - y_min) / dy, 0.002), 0.998)
            # Follow hull centerline arc z_mid(y) toward tapering nose so nose caps do not fold
            z_local = z_mid - 0.18 * min(1.0, max(0.0, (p.y - 0.65) / 1.21))
            dx = abs(p.x) + 1e-4
            dz = (p.z - z_local) / z_half * 0.55
            t_arc = 0.5 + math.atan2(dz, dx) / math.pi
            t_arc = min(max(t_arc, 0.002), 0.998)
            if is_stbd:
                u = ty
                v = 0.52 + 0.46 * t_arc
            else:
                u = 1.0 - ty
                v = 0.02 + 0.46 * t_arc
            lp[uv_layer].uv = (u, v)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def _assign_hw_uv_rect(obj, rect_key: str) -> None:
    """Maps all faces of `obj` into a packed hardware atlas swatch without tiling outside [0,1]."""
    if obj is None or obj.type != 'MESH' or len(obj.data.polygons) == 0:
        return
    u0, v0, u1, v1 = HW_RECTS[rect_key]
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    uv_layer = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")
    bm.normal_update()
    du = u1 - u0
    dv = v1 - v0
    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for lp in f.loops:
            co = lp.vert.co
            if ax >= ay and ax >= az:
                tx, ty = co.y * 0.45, co.z * 0.45
            elif ay >= ax and ay >= az:
                tx, ty = co.x * 0.45, co.z * 0.45
            else:
                tx, ty = co.x * 0.45, co.y * 0.45
            # Fold smoothly inside [0.05, 0.95] of the swatch rect (zero bleed!)
            fx = 0.05 + 0.90 * (0.5 + 0.45 * math.sin(tx * math.pi))
            fy = 0.05 + 0.90 * (0.5 + 0.45 * math.sin(ty * math.pi))
            lp[uv_layer].uv = (u0 + fx * du, v0 + fy * dv)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def _assign_hw_uv_rect_by_mat(obj, mat_idx_to_key: dict[int, str]) -> None:
    if obj is None or obj.type != 'MESH' or len(obj.data.polygons) == 0:
        return
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    uv_layer = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")
    bm.normal_update()
    for f in bm.faces:
        key = mat_idx_to_key.get(f.material_index)
        if not key:
            continue
        u0, v0, u1, v1 = HW_RECTS[key]
        du, dv = u1 - u0, v1 - v0
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for lp in f.loops:
            co = lp.vert.co
            if ax >= ay and ax >= az:
                tx, ty = co.y * 0.45, co.z * 0.45
            elif ay >= ax and ay >= az:
                tx, ty = co.x * 0.45, co.z * 0.45
            else:
                tx, ty = co.x * 0.45, co.y * 0.45
            fx = 0.05 + 0.90 * (0.5 + 0.45 * math.sin(tx * math.pi))
            fy = 0.05 + 0.90 * (0.5 + 0.45 * math.sin(ty * math.pi))
            lp[uv_layer].uv = (u0 + fx * du, v0 + fy * dv)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def _assign_pbr_to_rotor_blades(mat_main, mat_tail) -> None:
    for obj in bpy.data.objects:
        if obj.type != 'MESH':
            continue
        if obj.name.startswith("MainBlade_"):
            obj.data.materials.clear()
            obj.data.materials.append(mat_main)
            for p in obj.data.polygons:
                p.material_index = 0
        elif obj.name.startswith("TailBlade_"):
            obj.data.materials.clear()
            obj.data.materials.append(mat_tail)
            for p in obj.data.polygons:
                p.material_index = 0


# ---------------------------------------------------------------------------
# BOOLEAN WINDOW CUTTERS, SHELL CARVING & WATERTIGHT FRAME JAMBS
# ---------------------------------------------------------------------------

def _make_prism_cutter(bm: bmesh.types.BMesh, x_in: float, x_out: float, profile_yz: list[tuple[float, float, float]]) -> None:
    """Adds a closed manifold prism solid along X from `x_in` to `x_out` for EXACT Boolean carving."""
    x0, x1 = min(x_in, x_out), max(x_in, x_out)
    ring_l = []
    ring_r = []
    for (y, zb, zt) in profile_yz:
        ring_l.append(bm.verts.new((x0, y, zb)))
        ring_r.append(bm.verts.new((x1, y, zb)))
    for (y, zb, zt) in reversed(profile_yz):
        ring_l.append(bm.verts.new((x0, y, zt)))
        ring_r.append(bm.verts.new((x1, y, zt)))
    n = len(ring_l)
    bm.faces.new(list(reversed(ring_l)))
    bm.faces.new(ring_r)
    for k in range(n):
        kn = (k + 1) % n
        bm.faces.new((ring_l[k], ring_l[kn], ring_r[kn], ring_r[k]))


def _build_window_cutters(pad: float = 0.0) -> tuple[bpy.types.Object, bpy.types.Object, bpy.types.Object, bpy.types.Object]:
    """Creates combined cutter + 3 per-zone glass intersect cutters (windscreen, doors, chin)."""
    def _add_ws(bm: bmesh.types.BMesh, p: float):
        prof = [
            (0.88 - p, 0.88 - p, 1.74 + p),
            (1.25,     0.87 - p, 1.66 + p),
            (1.58,     0.90 - p, 1.44 + p),
            (1.76 + p, 0.94 - p, 1.24 + p),
        ]
        for sd in (-1.0, 1.0):
            _make_prism_cutter(bm, sd * max(0.012, 0.016 - p), sd * 0.74, prof)

    def _add_doors(bm: bmesh.types.BMesh, p: float):
        prof = [
            (0.14 - p, 0.96 - p, 1.56 + p),
            (0.46,     0.96 - p, 1.60 + p),
            (0.80 + p, 0.96 - p, 1.56 + p),
        ]
        for sd in (-1.0, 1.0):
            _make_prism_cutter(bm, sd * (0.26 - p), sd * 0.74, prof)

    def _add_chin(bm: bmesh.types.BMesh, p: float):
        prof = [
            (0.92 - p, 0.56 - p, 0.88 + p),
            (1.26,     0.58 - p, 0.89 + p),
            (1.58 + p, 0.64 - p, 0.88 + p),
        ]
        for sd in (-1.0, 1.0):
            _make_prism_cutter(bm, sd * (0.16 - p), sd * 0.72, prof)

    def _to_obj(nm: str, bm: bmesh.types.BMesh) -> bpy.types.Object:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        return H.add_mesh_object(nm, bm, mat=None, parent=None, smooth=False, split_angle=0.0)

    bm_all = bmesh.new()
    _add_ws(bm_all, pad)
    _add_doors(bm_all, pad)
    _add_chin(bm_all, pad)

    bm_ws = bmesh.new()
    _add_ws(bm_ws, pad + 0.004)

    bm_dr = bmesh.new()
    _add_doors(bm_dr, pad + 0.004)

    bm_ch = bmesh.new()
    _add_chin(bm_ch, pad + 0.004)

    return (
        _to_obj("__R22_Cut_All", bm_all),
        _to_obj("__R22_Cut_WS", bm_ws),
        _to_obj("__R22_Cut_Doors", bm_dr),
        _to_obj("__R22_Cut_Chin", bm_ch),
    )


def _apply_exact_boolean_and_strip(target_obj, cutter_obj, operation: str, mat_cut, strip_mat_idx: int = 1, flip_normals: bool = False) -> None:
    """Applies EXACT Boolean and strips cutter-generated interior cap faces (`strip_mat_idx`)."""
    if len(cutter_obj.data.materials) == 0:
        cutter_obj.data.materials.append(mat_cut)
    else:
        cutter_obj.data.materials[0] = mat_cut

    mod = target_obj.modifiers.new(name="BoolWin", type='BOOLEAN')
    mod.operation = operation
    mod.solver = 'EXACT'
    mod.object = cutter_obj
    bpy.context.view_layer.objects.active = target_obj
    bpy.ops.object.modifier_apply(modifier=mod.name)

    bm = bmesh.new()
    bm.from_mesh(target_obj.data)
    drop_faces = [f for f in bm.faces if f.material_index == strip_mat_idx]
    if drop_faces:
        bmesh.ops.delete(bm, geom=drop_faces, context='FACES')
        loose_v = [v for v in bm.verts if not v.link_faces]
        if loose_v:
            bmesh.ops.delete(bm, geom=loose_v, context='VERTS')
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if flip_normals:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    bm.to_mesh(target_obj.data)
    bm.free()
    if len(target_obj.data.materials) > strip_mat_idx:
        target_obj.data.materials.pop(index=strip_mat_idx)
    target_obj.data.update()


def _build_frame_jambs_from_hull(hull_obj, mat_struct, parent, in_depth: float = 0.032, out_lip: float = 0.0025) -> bpy.types.Object:
    """Extrudes outer cutout boundary loops radially inward (`-0.032m`) to seal skin-to-InteriorHull."""
    bm_src = bmesh.new()
    bm_src.from_mesh(hull_obj.data)
    bm_src.edges.ensure_lookup_table()
    b_edges = [e for e in bm_src.edges if len(e.link_faces) == 1]

    bm_j = bmesh.new()
    uv_layer = bm_j.loops.layers.uv.new("UVMap")
    # Use dark charcoal region of cockpit_struct atlas: (0.02..0.48, 0.52..0.98)
    u0, v0, u1, v1 = 0.04, 0.54, 0.46, 0.96

    def _radial_dir(p: Vector) -> Vector:
        # Radial vector away from cabin core axis (0, y, 0.96)
        r = Vector((p.x, 0.0, p.z - 0.96))
        if r.length < 1e-4:
            return Vector((0.0, 0.0, 1.0))
        return r.normalized()

    for e in b_edges:
        p0 = e.verts[0].co.copy()
        p1 = e.verts[1].co.copy()
        # Orient along the adjacent outer face normal so jamb faces face inward into window opening
        f_adj = e.link_faces[0]
        # Check winding of edge in f_adj
        d_edge = p1 - p0
        if d_edge.length < 1e-5:
            continue
        r0 = _radial_dir(p0)
        r1 = _radial_dir(p1)
        vo0 = bm_j.verts.new(p0 + r0 * out_lip)
        vo1 = bm_j.verts.new(p1 + r1 * out_lip)
        vi0 = bm_j.verts.new(p0 - r0 * in_depth)
        vi1 = bm_j.verts.new(p1 - r1 * in_depth)
        # Ensure normal points inward toward window aperture (aligned with edge x inward_dir vs f_adj)
        try:
            f = bm_j.faces.new((vo0, vo1, vi1, vi0))
            if f.normal.dot(f_adj.normal) < 0.0:
                pass
            for k, lp in enumerate(f.loops):
                tu = 0.15 if k in (0, 3) else 0.85
                tv = 0.15 if k in (0, 1) else 0.85
                lp[uv_layer].uv = (u0 + tu * (u1 - u0), v0 + tv * (v1 - v0))
        except ValueError:
            pass

    bm_src.free()
    bmesh.ops.remove_doubles(bm_j, verts=bm_j.verts, dist=0.0004)
    # Build two-sided or inward-correct jambs by using a thin solidified gasket collar
    bm_solid = bmesh.new()
    uv_s = bm_solid.loops.layers.uv.new("UVMap")
    # Extrude each jamb quad slightly tangentially (~3mm) so CULL_BACK shows from both cockpit and exterior!
    bm_j.normal_update()
    v_map_a = {}
    v_map_b = {}
    thick_t = 0.0035
    for v in bm_j.verts:
        # Compute average face normal at vertex
        vn = Vector((0.0, 0.0, 0.0))
        for f in v.link_faces:
            vn += f.normal
        if vn.length < 1e-5:
            vn = Vector((1.0, 0.0, 0.0))
        else:
            vn.normalize()
        v_map_a[v] = bm_solid.verts.new(v.co + vn * thick_t)
        v_map_b[v] = bm_solid.verts.new(v.co - vn * thick_t)

    for f in bm_j.faces:
        try:
            fa = bm_solid.faces.new([v_map_a[v] for v in f.verts])
            fb = bm_solid.faces.new([v_map_b[v] for v in reversed(f.verts)])
            for ff in (fa, fb):
                for k, lp in enumerate(ff.loops):
                    tu = 0.15 if k in (0, 3) else 0.85
                    tv = 0.15 if k in (0, 1) else 0.85
                    lp[uv_s].uv = (u0 + tu * (u1 - u0), v0 + tv * (v1 - v0))
        except ValueError:
            pass
    # Bridge outer & inner edges of the gasket collar
    for e in bm_j.edges:
        if len(e.link_faces) == 1:
            v0, v1 = e.verts[0], e.verts[1]
            try:
                fc = bm_solid.faces.new((v_map_a[v0], v_map_a[v1], v_map_b[v1], v_map_b[v0]))
                for lp in fc.loops:
                    lp[uv_s].uv = (0.25, 0.75)
            except ValueError:
                pass
    bm_j.free()
    bmesh.ops.recalc_face_normals(bm_solid, faces=bm_solid.faces)
    return H.add_mesh_object("R22_FrameJambs", bm_solid, mat=mat_struct, parent=parent, smooth=True, split_angle=35.0)


# ---------------------------------------------------------------------------
# MAIN EXTERIOR BUILDER
# ---------------------------------------------------------------------------

def build_r22_exterior(mats: dict) -> dict:
    mat_hull = mats["hull"]
    mat_trim = mats["trim"]
    mat_hw = mats["hw"]
    mat_struct = mats["struct"]
    mat_mrotor = mats["mrotor"]
    mat_trotor = mats["trotor"]
    mat_glass = mats["glass"]
    mat_chrome = mats["chrome"]

    fus = H.make_empty("Fuselage")

    # =========================================================================
    # 1. TEARDROP CABIN: OUTER HULL + INWARD INTERIOR HULL + BOOLEAN WINDOWS
    # =========================================================================
    cab_stations = [
        (-0.48, 0.24, 1.56, 0.62),
        (-0.34, 0.44, 1.66, 0.50),
        (-0.12, 0.54, 1.72, 0.46),
        (0.25,  0.58, 1.73, 0.45),
        (0.65,  0.58, 1.72, 0.45),
        (1.02,  0.52, 1.62, 0.48),
        (1.36,  0.44, 1.44, 0.54),
        (1.64,  0.30, 1.22, 0.66),
        (1.80,  0.14, 1.04, 0.80),
        (1.86,  0.02, 0.94, 0.89),
    ]

    def _offset_stations(sts, off: float):
        out = []
        for (y, hw, zt, zb) in sts:
            yc = zb + 0.44 * (zt - zb)
            hw_o = max(0.015, hw - off)
            zt_o = max(yc + 0.015, zt - off)
            zb_o = min(yc - 0.015, zb + off)
            out.append((y, hw_o, zt_o, zb_o))
        return out

    # Outer main hull (slot 0 = mat_hull, temp slot 1 = mat_struct for boolean strip)
    hull_obj, _ = H.loft_fuselage(
        "R22_MainHull", cab_stations, n_len=72, n_rad=48,
        nx=2.4, nt=2.1, nb=2.9, cf=0.44,
        mat_body=mat_hull, mat_glass=None, glass_fn=None, parent=fus, split_angle=0.0,
    )
    hull_obj.data.materials.append(mat_struct)

    # Inward-facing opaque interior hull (-0.028m offset, slot 0 = mat_struct, temp slot 1 = mat_hull)
    int_stations = _offset_stations(cab_stations, 0.028)
    int_obj, _ = H.loft_fuselage(
        "R22_InteriorHull", int_stations, n_len=72, n_rad=48,
        nx=2.4, nt=2.1, nb=2.9, cf=0.44,
        mat_body=mat_struct, mat_glass=None, glass_fn=None, parent=fus, split_angle=0.0,
    )
    int_obj.data.materials.append(mat_hull)

    # Mid-depth glazing shells (-0.014m offset) for crisp curved bubble windscreen, doors & chin panes
    mid_stations = _offset_stations(cab_stations, 0.014)
    ws_glass_obj, _ = H.loft_fuselage(
        "R22_CanopyGlass_Windscreen", mid_stations, n_len=72, n_rad=48,
        nx=2.4, nt=2.1, nb=2.9, cf=0.44,
        mat_body=mat_glass, mat_glass=None, glass_fn=None, parent=fus, split_angle=0.0,
    )
    ws_glass_obj.data.materials.append(mat_struct)

    dr_glass_obj, _ = H.loft_fuselage(
        "R22_WindowGlass_Doors", mid_stations, n_len=72, n_rad=48,
        nx=2.4, nt=2.1, nb=2.9, cf=0.44,
        mat_body=mat_glass, mat_glass=None, glass_fn=None, parent=fus, split_angle=0.0,
    )
    dr_glass_obj.data.materials.append(mat_struct)

    ch_glass_obj, _ = H.loft_fuselage(
        "R22_WindowGlass_Chin", mid_stations, n_len=72, n_rad=48,
        nx=2.4, nt=2.1, nb=2.9, cf=0.44,
        mat_body=mat_glass, mat_glass=None, glass_fn=None, parent=fus, split_angle=0.0,
    )
    ch_glass_obj.data.materials.append(mat_struct)

    cut_all, cut_ws, cut_dr, cut_ch = _build_window_cutters(pad=0.0)
    _apply_exact_boolean_and_strip(hull_obj, cut_all, 'DIFFERENCE', mat_struct, strip_mat_idx=1, flip_normals=False)
    _apply_exact_boolean_and_strip(int_obj, cut_all, 'DIFFERENCE', mat_hull, strip_mat_idx=1, flip_normals=True)
    _apply_exact_boolean_and_strip(ws_glass_obj, cut_ws, 'INTERSECT', mat_struct, strip_mat_idx=1, flip_normals=False)
    _apply_exact_boolean_and_strip(dr_glass_obj, cut_dr, 'INTERSECT', mat_struct, strip_mat_idx=1, flip_normals=False)
    _apply_exact_boolean_and_strip(ch_glass_obj, cut_ch, 'INTERSECT', mat_struct, strip_mat_idx=1, flip_normals=False)

    for co in (cut_all, cut_ws, cut_dr, cut_ch):
        bpy.data.objects.remove(co, do_unlink=True)

    # Apply smooth edge-split on R22_MainHull after boolean cutout
    bm_h = bmesh.new()
    bm_h.from_mesh(hull_obj.data)
    bmesh.ops.recalc_face_normals(bm_h, faces=bm_h.faces)
    H._apply_edge_split(bm_h, 34.0)
    bm_h.to_mesh(hull_obj.data)
    bm_h.free()
    hull_obj.data.polygons.foreach_set("use_smooth", [True] * len(hull_obj.data.polygons))
    hull_obj.data.update()

    # Assign R22_InteriorHull UVs to charcoal/vinyl/liner swatches in R22_CockpitStruct
    # Lower tub/floor -> vinyl (0.02..0.32, 0.02..0.48), walls -> charcoal (0.02..0.48, 0.52..0.98), roof -> quilt (0.35..0.65, 0.02..0.48)
    bm_in = bmesh.new()
    bm_in.from_mesh(int_obj.data)
    uv_in = bm_in.loops.layers.uv.get("UVMap") or bm_in.loops.layers.uv.new("UVMap")
    for f in bm_in.faces:
        c = f.calc_center_median()
        if c.z > 1.38 and f.normal.z < -0.25:
            u0, v0, u1, v1 = 0.36, 0.04, 0.64, 0.46  # acoustic headliner
        elif c.z < 0.78:
            u0, v0, u1, v1 = 0.03, 0.04, 0.31, 0.46  # dark lower vinyl tub
        else:
            u0, v0, u1, v1 = 0.03, 0.54, 0.47, 0.96  # charcoal structural walls
        for lp in f.loops:
            co = lp.vert.co
            tx = 0.1 + 0.8 * ((co.y + 0.5) * 0.4 % 1.0)
            ty = 0.1 + 0.8 * ((co.x + co.z) * 0.5 % 1.0)
            lp[uv_in].uv = (u0 + tx * (u1 - u0), v0 + ty * (v1 - v0))
    bm_in.to_mesh(int_obj.data)
    bm_in.free()
    int_obj.data.polygons.foreach_set("use_smooth", [True] * len(int_obj.data.polygons))
    int_obj.data.update()

    # Watertight textured window jambs bridging outer hull to interior hull
    _build_frame_jambs_from_hull(hull_obj, mat_struct, fus, in_depth=0.032, out_lip=0.0025)

    # Project R22_MainHull ONLY into hull atlas (strictly non-overlapping for Cycles AO bake!)
    apply_side_atlas_uvs(hull_obj, -0.52, 1.90, 0.40, 1.80)

    # Windscreen center mullion, door frame accents, door handles, chin air vents & nose landing lamp
    wc_post = H.add_box_polyline("WindscreenCenterPost", [(0.0, 1.80, 0.94), (0.0, 1.56, 1.32), (0.0, 0.90, 1.66)], 0.011, mat=mat_hw, parent=fus)
    _assign_hw_uv_rect(wc_post, "dark")

    hw_dark_objs = []
    for sd in (-1.0, 1.0):
        hw_dark_objs.append(H.add_box_polyline(f"DoorPillarF_{sd}", [(sd * 0.50, 0.84, 0.62), (sd * 0.54, 0.84, 1.28), (sd * 0.34, 0.84, 1.64)], 0.011, mat=mat_hw, parent=fus))
        hw_dark_objs.append(H.add_box_polyline(f"DoorPillarR_{sd}", [(sd * 0.50, 0.10, 0.62), (sd * 0.52, 0.10, 1.30), (sd * 0.32, 0.10, 1.66)], 0.011, mat=mat_hw, parent=fus))
        hw_dark_objs.append(H.add_box_polyline(f"DoorSill_{sd}", [(sd * 0.52, 0.10, 0.62), (sd * 0.50, 0.84, 0.62)], 0.010, mat=mat_hw, parent=fus))
        H.add_box(f"R22_Handle_{sd}", 0.022, 0.10, 0.024, loc=(sd * 0.57, 0.22, 0.88), mat=mat_chrome, parent=fus)
        hw_dark_objs.append(H.add_box(f"R22_ChinVent_{sd}", 0.03, 0.09, 0.045, loc=(sd * 0.45, 0.94, 0.78), mat=mat_hw, parent=fus))
    H.add_cylinder("R22_NoseLampBezel", 0.056, 0.062, 0.04, 18, loc=(0.0, 1.84, 0.88), rot=(math.pi / 2, 0, 0), mat=mat_chrome, parent=fus)
    for o in hw_dark_objs:
        _assign_hw_uv_rect(o, "dark")

    # =========================================================================
    # 2. SLIM MAST FAIRING, COOLING LOUVERS & PITOT (ON mat_trim)
    # =========================================================================
    trim_parts = []
    cowl_st = [
        (-0.56, [(0.0, 1.60), (0.14, 1.58), (0.21, 1.34), (0.14, 1.12), (0.0, 1.10)]),
        (-0.28, [(0.0, 1.88), (0.18, 1.86), (0.25, 1.56), (0.18, 1.30), (0.0, 1.28)]),
        (-0.04, [(0.0, 2.38), (0.13, 2.36), (0.18, 1.98), (0.22, 1.64), (0.0, 1.62)]),
        (0.14,  [(0.0, 2.38), (0.12, 2.36), (0.17, 1.98), (0.20, 1.68), (0.0, 1.66)]),
        (0.32,  [(0.0, 1.88), (0.10, 1.86), (0.14, 1.74), (0.10, 1.66), (0.0, 1.64)]),
    ]
    mast_obj = H.loft_faceted("R22_MastFairing", cowl_st, mat=mat_trim, parent=fus, bevel_width=0.010, split_angle=24.0)
    trim_parts.append(mast_obj)
    H.add_cylinder("R22_Pitot", 0.007, 0.010, 0.26, 8, loc=(0.0, 0.36, 2.02), rot=(math.pi / 2, 0, 0), mat=mat_chrome, parent=fus)
    for sd in (-1.0, 1.0):
        lv = H.add_louver_panel(f"R22_MastLouvre_{sd}", 0.12, 0.22, 0.016, 5, loc=(sd * 0.14, 0.02, 2.26), rot=(0, sd * math.pi / 2, 0), mat_frame=mat_hw, mat_dark=mat_hw, parent=fus)
        for ch in lv.children:
            _assign_hw_uv_rect(ch, "dark")

    # =========================================================================
    # 3. EXPOSED LYCOMING O-360 FLAT-4 ENGINE + FAN VOLUTE + STEEL-TUBE TRUSS
    # =========================================================================
    eng_parts = []
    steel_parts = []
    exh_parts = []
    dark_parts = []
    skid_parts = []

    eng_parts.append(H.add_box("R22_Crankcase", 0.26, 0.52, 0.22, loc=(0.0, -0.66, 0.88), mat=mat_hw, parent=fus, bevel=0.015))
    steel_parts.append(H.add_cylinder("R22_BeltSheave", 0.15, 0.15, 0.07, 18, loc=(0.0, -0.94, 0.90), rot=(math.pi / 2, 0, 0), mat=mat_hw, parent=fus))
    steel_parts.append(H.add_cylinder("R22_UpperSheave", 0.13, 0.13, 0.07, 18, loc=(0.0, -0.68, 1.28), rot=(math.pi / 2, 0, 0), mat=mat_hw, parent=fus))
    eng_parts.append(H.add_cylinder("R22_FanScroll", 0.24, 0.24, 0.18, 24, loc=(0.14, -0.78, 1.04), rot=(0.15, math.pi / 2 - 0.35, 0), mat=mat_hw, parent=fus))
    dark_parts.append(H.add_cylinder("R22_FanIntakeRing", 0.17, 0.21, 0.09, 20, loc=(0.24, -0.84, 1.05), rot=(0.15, math.pi / 2 - 0.35, 0), mat=mat_hw, parent=fus))

    for sd in (-1.0, 1.0):
        for k in range(2):
            yc = -0.52 - k * 0.20 + sd * 0.03
            eng_parts.append(H.add_cylinder(f"Cyl_{sd}_{k}", 0.070, 0.070, 0.19, 14, loc=(sd * 0.21, yc, 0.88), rot=(0, math.pi / 2, 0), mat=mat_hw, parent=fus))
            dark_parts.append(H.add_box(f"ValveCov_{sd}_{k}", 0.038, 0.11, 0.10, loc=(sd * 0.32, yc, 0.88), mat=mat_hw, parent=fus, bevel=0.008))
            exh_parts.append(H.add_tube(f"Exh_{sd}_{k}", [(sd * 0.30, yc, 0.82), (sd * 0.24, yc - 0.14, 0.62), (sd * 0.08, -0.96, 0.56)], 0.017, 8, mat=mat_hw, parent=fus))
    exh_parts.append(H.add_cylinder("R22_Muffler", 0.068, 0.068, 0.36, 16, loc=(0.0, -1.00, 0.56), rot=(0, math.pi / 2, 0), mat=mat_hw, parent=fus))
    exh_parts.append(H.add_cylinder("R22_Tailpipe", 0.032, 0.034, 0.20, 12, loc=(0.04, -1.16, 0.52), rot=(math.pi / 2 + 0.18, 0, 0), mat=mat_hw, parent=fus))

    # Welded steel-tube truss frame
    for sd in (-1.0, 1.0):
        skid_parts.append(H.add_tube(f"FrameTop_{sd}", [(sd * 0.36, -0.32, 1.44), (sd * 0.18, -1.06, 1.38)], 0.016, 8, mat=mat_hw, parent=fus))
        skid_parts.append(H.add_tube(f"FrameBot_{sd}", [(sd * 0.36, -0.34, 0.64), (sd * 0.18, -1.06, 1.12)], 0.016, 8, mat=mat_hw, parent=fus))
        skid_parts.append(H.add_tube(f"FrameDiag_{sd}", [(sd * 0.36, -0.34, 0.64), (sd * 0.18, -1.06, 1.38)], 0.014, 8, mat=mat_hw, parent=fus))
        skid_parts.append(H.add_tube(f"FrameLow_{sd}", [(sd * 0.36, -0.34, 0.64), (sd * 0.22, -0.82, 0.62), (sd * 0.18, -1.06, 1.12)], 0.013, 8, mat=mat_hw, parent=fus))

    # =========================================================================
    # 4. TAILBOOM, EMPENNAGE, ANTENNAS & TAILGUARD (ON mat_trim)
    # =========================================================================
    tail_stations = [
        (-4.78, 0.068, 1.44, 1.30),
        (-2.85, 0.135, 1.46, 1.18),
        (-1.02, 0.215, 1.48, 1.06),
    ]
    tail_obj, _ = H.loft_fuselage("R22_TailCone", tail_stations, n_len=36, n_rad=28, nx=2.0, nt=2.0, nb=2.0, cf=0.5, mat_body=mat_trim, parent=fus)
    trim_parts.append(tail_obj)

    up_fin = H.add_airfoil_fin("R22_UpperFin", (0.0, -4.24, 1.40), 0.34, (0.0, -4.64, 2.04), 0.20, thickness=0.10, axis='X', mat=mat_trim, parent=fus)
    lo_fin = H.add_airfoil_fin("R22_LowerFin", (0.0, -4.28, 1.32), 0.30, (0.0, -4.58, 0.80), 0.18, thickness=0.10, axis='X', mat=mat_trim, parent=fus)
    h_stab = H.add_airfoil_fin("R22_HStab", (0.06, -4.20, 1.30), 0.28, (0.64, -4.24, 1.30), 0.24, thickness=0.11, axis='Z', mat=mat_trim, parent=fus)
    end_p = H.add_airfoil_fin("R22_Endplate", (0.64, -4.20, 1.18), 0.24, (0.64, -4.24, 1.44), 0.22, thickness=0.08, axis='X', mat=mat_trim, parent=fus)
    trim_parts.extend([up_fin, lo_fin, h_stab, end_p])

    skid_parts.append(H.add_tube("R22_TailGuard", [(0.0, -4.38, 0.82), (0.0, -4.58, 0.70), (0.0, -4.84, 0.78)], 0.014, 8, mat=mat_hw, parent=fus))
    H.add_cylinder("R22_Ant1", 0.004, 0.006, 0.46, 6, loc=(0.0, -1.65, 1.68), rot=(-0.38, 0, 0), mat=mat_chrome, parent=fus)
    H.add_cylinder("R22_Ant2", 0.004, 0.006, 0.42, 6, loc=(0.0, -2.55, 1.66), rot=(-0.38, 0, 0), mat=mat_chrome, parent=fus)

    for part in trim_parts:
        apply_side_atlas_uvs(part, -4.90, 0.40, 0.0, 2.55)

    # =========================================================================
    # 5. LOW TUBULAR SKIDS (Z = 0 GROUND CONTACT)
    # =========================================================================
    skid_root = H.build_skids(
        half_track=0.92, y_front=1.52, y_rear=-1.12, skid_r=0.034,
        strut_top_z=0.50, y_strut_f=0.90, y_strut_r=-0.40, top_half_w=0.44,
        mat_skid=mat_hw, mat_step=mat_hw,
    )
    for ch in skid_root.children:
        if "SkidTube" in ch.name or "CrossTube" in ch.name:
            skid_parts.append(ch)
        else:
            dark_parts.append(ch)

    # =========================================================================
    # 6. 2-BLADE MAIN ROTOR (HUB z=2.70) & PORT 2-BLADE TAIL ROTOR (-0.20, -4.75, 1.37)
    # =========================================================================
    mr_hub = H.build_main_rotor(
        hub_loc=(0.0, 0.0, 2.70), n_blades=2, radius=3.835, chord=0.183,
        hub_r=0.13, mast_h=0.54, mat_metal=mat_hw, mat_dark=mat_hw,
        mat_blade=mat_mrotor,
    )
    tr_hub = H.build_tail_rotor(
        hub_loc=(-0.20, -4.75, 1.37), n_blades=2, radius=0.535, chord=0.088,
        mat_metal=mat_hw, mat_dark=mat_hw,
        mat_blade=mat_trotor,
    )
    _assign_pbr_to_rotor_blades(mat_mrotor, mat_trotor)

    for obj in bpy.data.objects:
        if obj.type != 'MESH':
            continue
        if obj.name in ("MainMast", "SwashRot", "HubCore") or obj.name.startswith(("SwashAct_", "RotScis", "BladeGrip_", "PitchHorn_", "PitchLink_", "TRShaft", "TRCore")):
            steel_parts.append(obj)
        elif obj.name in ("MastCollar", "SwashStat", "HubFlange", "HubCap", "TRGearbox", "TRPitchSpider") or obj.name.startswith(("BladeYoke_", "Bolt_", "TRGrip_")):
            dark_parts.append(obj)

    for o in eng_parts:
        _assign_hw_uv_rect(o, "eng")
    for o in exh_parts:
        _assign_hw_uv_rect(o, "exh")
    for o in steel_parts:
        _assign_hw_uv_rect(o, "steel")
    for o in dark_parts:
        _assign_hw_uv_rect(o, "dark")
    for o in skid_parts:
        _assign_hw_uv_rect(o, "skid")

    # =========================================================================
    # 7. REQUIRED LIGHT EMPTIES
    # =========================================================================
    H.make_empty("NavLeft", loc=(-0.56, 0.80, 1.24))
    H.make_empty("NavRight", loc=(0.56, 0.80, 1.24))
    H.make_empty("NavTail", loc=(0.0, -4.78, 1.38))
    H.make_empty("StrobeTop", loc=(0.0, -4.64, 2.08))
    H.make_empty("StrobeBot", loc=(0.0, -0.30, 0.44))
    H.make_empty("LandingLight", loc=(0.0, 1.86, 0.88))

    return {
        "fuselage": fus,
        "hull_objs": [hull_obj],
        "interior_hull": int_obj,
        "trim_objs": trim_parts,
    }
