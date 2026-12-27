"""Builds the weathered Robinson R44 Raven II (G-OJAZ) exterior, true BOOLEAN (EXACT) window
cutouts, opaque inward-facing R44_InteriorHull, R44_FrameJambs, double-walled R44_WindowGlass_*,
and pure-NumPy heli_weathered_tex PBR maps + 3D-projected G-OJAZ livery."""

from __future__ import annotations

import math
import os
import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

import cockpit_common as CC
import heli_lib as H
import heli_weathered_tex as W


# ---------------------------------------------------------------------------
# VECTOR TEXT EVALUATOR FOR 3D-TO-UV LIVERY PROJECTION
# ---------------------------------------------------------------------------

_VEC_FONT: dict[str, list[tuple[float, float, float, float]]] = {
    'A': [(0.05, 0.0, 0.5, 1.0), (0.95, 0.0, 0.5, 1.0), (0.22, 0.36, 0.78, 0.36)],
    'D': [(0.1, 0.0, 0.1, 1.0), (0.1, 1.0, 0.66, 1.0), (0.66, 1.0, 0.92, 0.76), (0.92, 0.76, 0.92, 0.24), (0.92, 0.24, 0.66, 0.0), (0.1, 0.0, 0.66, 0.0)],
    'E': [(0.12, 0.0, 0.12, 1.0), (0.12, 1.0, 0.88, 1.0), (0.12, 0.52, 0.76, 0.52), (0.12, 0.0, 0.88, 0.0)],
    'G': [(0.9, 0.82, 0.72, 1.0), (0.72, 1.0, 0.28, 1.0), (0.28, 1.0, 0.08, 0.78), (0.08, 0.78, 0.08, 0.22), (0.08, 0.22, 0.28, 0.0), (0.28, 0.0, 0.74, 0.0), (0.74, 0.0, 0.92, 0.20), (0.92, 0.20, 0.92, 0.46), (0.56, 0.46, 0.92, 0.46)],
    'I': [(0.26, 1.0, 0.74, 1.0), (0.50, 0.0, 0.50, 1.0), (0.26, 0.0, 0.74, 0.0)],
    'J': [(0.78, 1.0, 0.78, 0.24), (0.78, 0.24, 0.58, 0.0), (0.58, 0.0, 0.26, 0.0), (0.26, 0.0, 0.10, 0.20)],
    'N': [(0.12, 0.0, 0.12, 1.0), (0.12, 1.0, 0.88, 0.0), (0.88, 0.0, 0.88, 1.0)],
    'O': [(0.28, 1.0, 0.72, 1.0), (0.72, 1.0, 0.92, 0.78), (0.92, 0.78, 0.92, 0.22), (0.92, 0.22, 0.72, 0.0), (0.72, 0.0, 0.28, 0.0), (0.28, 0.0, 0.08, 0.22), (0.08, 0.22, 0.08, 0.78), (0.08, 0.78, 0.28, 1.0)],
    'R': [(0.12, 0.0, 0.12, 1.0), (0.12, 1.0, 0.74, 1.0), (0.74, 1.0, 0.92, 0.82), (0.92, 0.82, 0.92, 0.60), (0.92, 0.60, 0.74, 0.46), (0.12, 0.46, 0.74, 0.46), (0.56, 0.46, 0.92, 0.0)],
    'V': [(0.06, 1.0, 0.50, 0.0), (0.50, 0.0, 0.94, 1.0)],
    'Z': [(0.10, 1.0, 0.90, 1.0), (0.90, 1.0, 0.10, 0.0), (0.10, 0.0, 0.90, 0.0)],
    '4': [(0.74, 0.0, 0.74, 1.0), (0.74, 1.0, 0.08, 0.32), (0.08, 0.32, 0.94, 0.32)],
    '-': [(0.20, 0.48, 0.80, 0.48)],
    ' ': [],
}


def _rasterize_objects_3d_to_uv(objs: list[bpy.types.Object], w: int, h: int, target_mat=None):
    """Rasterizes world-space (x, y, z, nx) onto (h, w) UV image space for exact 3D livery projection."""
    pos_x = np.zeros((h, w), dtype=np.float32)
    pos_y = np.zeros((h, w), dtype=np.float32)
    pos_z = np.zeros((h, w), dtype=np.float32)
    nrm_x = np.zeros((h, w), dtype=np.float32)
    cov = np.zeros((h, w), dtype=bool)

    for obj in objs:
        if obj is None or obj.type != 'MESH' or len(obj.data.polygons) == 0:
            continue
        me = obj.data
        if not me.uv_layers:
            continue
        mat_indices = None
        if target_mat is not None:
            mat_indices = {i for i, m in enumerate(me.materials) if m == target_mat}
            if not mat_indices:
                continue

        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.transform(bm, matrix=obj.matrix_world, verts=bm.verts)
        bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method='BEAUTY', ngon_method='BEAUTY')
        bm.normal_update()
        uv_layer = bm.loops.layers.uv.active

        for f in bm.faces:
            if mat_indices is not None and f.material_index not in mat_indices:
                continue
            if len(f.loops) != 3:
                continue
            lp0, lp1, lp2 = f.loops[0], f.loops[1], f.loops[2]
            uv0 = lp0[uv_layer].uv
            uv1 = lp1[uv_layer].uv
            uv2 = lp2[uv_layer].uv
            px0, py0 = uv0.x * (w - 1), (1.0 - uv0.y) * (h - 1)
            px1, py1 = uv1.x * (w - 1), (1.0 - uv1.y) * (h - 1)
            px2, py2 = uv2.x * (w - 1), (1.0 - uv2.y) * (h - 1)

            bx0 = max(0, int(math.floor(min(px0, px1, px2))))
            bx1 = min(w - 1, int(math.ceil(max(px0, px1, px2))))
            by0 = max(0, int(math.floor(min(py0, py1, py2))))
            by1 = min(h - 1, int(math.ceil(max(py0, py1, py2))))
            if bx1 < bx0 or by1 < by0:
                continue

            denom = (py1 - py2) * (px0 - px2) + (px2 - px1) * (py0 - py2)
            if abs(denom) < 1e-6:
                continue
            inv_d = 1.0 / denom

            yy, xx = np.mgrid[by0:by1 + 1, bx0:bx1 + 1]
            w0 = ((py1 - py2) * (xx - px2) + (px2 - px1) * (yy - py2)) * inv_d
            w1 = ((py2 - py0) * (xx - px2) + (px0 - px2) * (yy - py2)) * inv_d
            w2 = 1.0 - w0 - w1
            inside = (w0 >= -0.02) & (w1 >= -0.02) & (w2 >= -0.02)
            if not np.any(inside):
                continue

            p0, p1, p2 = lp0.vert.co, lp1.vert.co, lp2.vert.co
            fnx = float(f.normal.x)
            ix = w0[inside] * p0.x + w1[inside] * p1.x + w2[inside] * p2.x
            iy = w0[inside] * p0.y + w1[inside] * p1.y + w2[inside] * p2.y
            iz = w0[inside] * p0.z + w1[inside] * p1.z + w2[inside] * p2.z

            sl = (slice(by0, by1 + 1), slice(bx0, bx1 + 1))
            pos_x[sl][inside] = ix
            pos_y[sl][inside] = iy
            pos_z[sl][inside] = iz
            nrm_x[sl][inside] = fnx
            cov[sl][inside] = True

        bm.free()

    # Dilate 4 pixels into UV island gutters to eliminate mip seam artifacts
    for _ in range(4):
        grow = cov.copy()
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            sh_cov = np.roll(cov, (dy, dx), axis=(0, 1))
            fill = (~grow) & sh_cov
            if np.any(fill):
                pos_x[fill] = np.roll(pos_x, (dy, dx), axis=(0, 1))[fill]
                pos_y[fill] = np.roll(pos_y, (dy, dx), axis=(0, 1))[fill]
                pos_z[fill] = np.roll(pos_z, (dy, dx), axis=(0, 1))[fill]
                nrm_x[fill] = np.roll(nrm_x, (dy, dx), axis=(0, 1))[fill]
                grow |= fill
        cov = grow

    return pos_x, pos_y, pos_z, nrm_x, cov


def _stamp_text_3d(
    img: np.ndarray,
    orm: np.ndarray,
    pos_y: np.ndarray,
    pos_z: np.ndarray,
    nrm_x: np.ndarray,
    cov: np.ndarray,
    text: str,
    y_center: float,
    z_center: float,
    height_m: float,
    color_rgb: tuple[float, float, float],
    stroke_frac: float = 0.14,
    italic_shear: float = 0.12,
    char_aspect: float = 0.68,
    spacing: float = 0.24,
    rough_paint: float = 0.24,
    metal_paint: float = 0.35,
) -> None:
    """Stamps crisp SDF vector text onto both port & starboard 3D-projected UV pixels."""
    char_h = height_m
    char_w = height_m * char_aspect
    adv = char_w * (1.0 + spacing)
    total_w = max(1e-4, len(text) * adv - char_w * spacing)
    stroke_r = max(0.0012, stroke_frac * char_h * 0.5)
    pad = char_h * 0.6

    for side in ("stbd", "port"):
        side_mask = cov & ((nrm_x > 0.42) if side == "stbd" else (nrm_x < -0.42))
        if not np.any(side_mask):
            continue
        # Local text coordinates: tx goes left->right when viewing that side externally
        # Viewing stbd (+X): right is -Y (aft), left is +Y (nose) -> tx = y_center - pos_y
        # Viewing port (-X): right is +Y (nose), left is -Y (aft) -> tx = pos_y - y_center
        tx_all = (y_center - pos_y) if side == "stbd" else (pos_y - y_center)
        ty_all = pos_z - z_center
        roi = side_mask & (np.abs(tx_all) <= total_w * 0.5 + pad) & (np.abs(ty_all) <= char_h * 0.5 + pad)
        if not np.any(roi):
            continue

        tx = tx_all[roi] + total_w * 0.5
        ty = ty_all[roi] + char_h * 0.5
        dist_min = np.full(tx.shape, 1e6, dtype=np.float32)

        for idx, ch in enumerate(text.upper()):
            segs = _VEC_FONT.get(ch, [])
            if not segs:
                continue
            bx = idx * adv
            for (sx0, sy0, sx1, sy1) in segs:
                ax = bx + sx0 * char_w + sy0 * char_h * italic_shear
                ay = sy0 * char_h
                bx2 = bx + sx1 * char_w + sy1 * char_h * italic_shear
                by2 = sy1 * char_h
                vx, vy = bx2 - ax, by2 - ay
                denom = vx * vx + vy * vy + 1e-8
                t = np.clip(((tx - ax) * vx + (ty - ay) * vy) / denom, 0.0, 1.0)
                d = np.sqrt((tx - (ax + t * vx)) ** 2 + (ty - (ay + t * vy)) ** 2)
                dist_min = np.minimum(dist_min, d)

        feather = max(0.0018, stroke_r * 0.45)
        alpha = np.clip(1.0 - (dist_min - stroke_r) / feather, 0.0, 1.0)
        if np.any(alpha > 0.01):
            for c in range(3):
                img[roi, c] = img[roi, c] * (1.0 - alpha) + color_rgb[c] * alpha
            orm[roi, 1] = orm[roi, 1] * (1.0 - alpha) + rough_paint * alpha
            orm[roi, 2] = orm[roi, 2] * (1.0 - alpha) + metal_paint * alpha


# ---------------------------------------------------------------------------
# GEOMETRY HELPERS
# ---------------------------------------------------------------------------

def _loft_closed_cabin_shell(name: str, stations, n_len: int, n_rad: int, nx: float, nt: float, nb: float, cf: float, mats, parent=None) -> bpy.types.Object:
    pts = stations if stations[0][0] <= stations[-1][0] else list(reversed(stations))
    y_min, y_max = pts[0][0], pts[-1][0]

    def sample_pt(y: float, th: float) -> Vector:
        hw = max(H._cr_interp(pts, y, 1), 0.006)
        zt = H._cr_interp(pts, y, 2)
        zb = H._cr_interp(pts, y, 3)
        zc = zb + cf * (zt - zb)
        c, s = math.cos(th), math.sin(th)
        x = hw * math.copysign(abs(c) ** (2.0 / nx), c)
        z = (zc + (zt - zc) * (s ** (2.0 / nt))) if s >= 0.0 else (zc - (zc - zb) * ((-s) ** (2.0 / nb)))
        return Vector((x, y, z))

    grid = []
    for i in range(n_len + 1):
        u = i / float(n_len)
        y = y_min + (y_max - y_min) * (0.5 - 0.5 * math.cos(math.pi * u))
        grid.append([sample_pt(y, j / float(n_rad) * math.tau) for j in range(n_rad)])

    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.new("UVMap")
    v_grid = [[bm.verts.new(p) for p in ring] for ring in grid]

    for i in range(n_len):
        u0, u1 = i / float(n_len), (i + 1) / float(n_len)
        for j in range(n_rad):
            jn = (j + 1) % n_rad
            v0, v1 = j / float(n_rad), (j + 1) / float(n_rad)
            try:
                f = bm.faces.new((v_grid[i][j], v_grid[i + 1][j], v_grid[i + 1][jn], v_grid[i][jn]))
                for lp, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                    lp[uv_l].uv = uv
            except ValueError:
                pass

    for idx in (0, n_len):
        ring_v = v_grid[idx]
        cen = sum((v.co for v in ring_v), Vector((0, 0, 0))) / float(len(ring_v))
        vc = bm.verts.new(cen)
        for j in range(n_rad):
            jn = (j + 1) % n_rad
            try:
                if idx == 0:
                    bm.faces.new((vc, ring_v[jn], ring_v[j]))
                else:
                    bm.faces.new((vc, ring_v[j], ring_v[jn]))
            except ValueError:
                pass

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return H.add_mesh_object(name, bm, mat=mats, parent=parent, smooth=True, split_angle=0.0)


def _build_cutters_mesh(mat_jamb) -> bpy.types.Object:
    """Builds disjoint solid cutter volumes for R44 panoramic bubble windscreen & 4 doors (upper + lower)."""
    bm = bmesh.new()

    def add_prism(x0: float, x1: float, yz_poly: list[tuple[float, float]]):
        tmp = bmesh.new()
        v_l = [tmp.verts.new(Vector((x0, y, z))) for (y, z) in yz_poly]
        v_r = [tmp.verts.new(Vector((x1, y, z))) for (y, z) in yz_poly]
        n = len(yz_poly)
        try:
            tmp.faces.new(list(reversed(v_l)))
            tmp.faces.new(v_r)
            for k in range(n):
                kn = (k + 1) % n
                tmp.faces.new((v_l[k], v_l[kn], v_r[kn], v_r[k]))
        except ValueError:
            pass
        bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
        CC._bm_merge(bm, tmp, mat_idx=0)

    # 1. Panoramic bubble windscreen (Port x in [-0.85, -0.015], Stbd x in [+0.015, +0.85])
    # Sweeps cleanly from lower sill (clears nose landing lamps at y=2.33, z=0.86) up over roof arc
    ws_poly = [
        (1.18, 0.80),
        (1.62, 0.80),
        (2.04, 0.88),
        (2.30, 0.96),
        (2.30, 2.15),
        (1.18, 2.15),
    ]
    add_prism(-0.85, -0.015, ws_poly)
    add_prism( 0.015,  0.85, ws_poly)

    # 2. Front door upper & lower glazing (y in [0.32, 1.10]), leaving pillar at y in [1.10, 1.18] and beltline z in [1.01, 1.14]
    f_up_poly = [(0.32, 1.14), (1.10, 1.14), (1.10, 1.88), (0.32, 1.88)]
    f_lo_poly = [(0.32, 0.68), (1.10, 0.68), (1.10, 1.01), (0.32, 1.01)]
    for sd in (-1.0, 1.0):
        ax0, ax1 = (-0.90, -0.30) if sd < 0 else (0.30, 0.90)
        bx0, bx1 = (-0.90, -0.40) if sd < 0 else (0.40, 0.90)
        add_prism(ax0, ax1, f_up_poly)
        add_prism(bx0, bx1, f_lo_poly)

    # 3. Rear door upper & lower glazing (y in [-0.08, 0.24]), leaving center pillar at y in [0.24, 0.32]
    r_up_poly = [(-0.08, 1.14), (0.24, 1.14), (0.24, 1.84), (-0.08, 1.84)]
    r_lo_poly = [(-0.08, 0.72), (0.24, 0.72), (0.24, 1.01), (-0.08, 1.01)]
    for sd in (-1.0, 1.0):
        ax0, ax1 = (-0.90, -0.30) if sd < 0 else (0.30, 0.90)
        bx0, bx1 = (-0.90, -0.40) if sd < 0 else (0.40, 0.90)
        add_prism(ax0, ax1, r_up_poly)
        add_prism(bx0, bx1, r_lo_poly)

    return H.add_mesh_object("__R44_WindowCutters", bm, mat=mat_jamb, parent=None, smooth=False, split_angle=0.0)


def _apply_exact_boolean(target_obj: bpy.types.Object, op: str, cutter_obj: bpy.types.Object) -> None:
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    mod = target_obj.modifiers.new(name=f"Bool_{op}", type='BOOLEAN')
    mod.operation = op
    mod.solver = 'EXACT'
    mod.object = cutter_obj
    bpy.context.view_layer.objects.active = target_obj
    bpy.ops.object.modifier_apply(modifier=mod.name)


def _delete_faces_by_mat_idx(obj: bpy.types.Object, bad_idx: int) -> None:
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bad = [f for f in bm.faces if f.material_index == bad_idx]
    if bad:
        bmesh.ops.delete(bm, geom=bad, context='FACES')
        loose_v = [v for v in bm.verts if not v.link_faces]
        if loose_v:
            bmesh.ops.delete(bm, geom=loose_v, context='VERTS')
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def _duplicate_obj(src: bpy.types.Object, name: str, mats=None, parent=None) -> bpy.types.Object:
    mesh = src.data.copy()
    mesh.name = name
    if mats is not None:
        mesh.materials.clear()
        for m in (mats if isinstance(mats, (list, tuple)) else [mats]):
            mesh.materials.append(m)
    obj = bpy.data.objects.new(name, mesh)
    obj.location = src.location.copy()
    obj.rotation_euler = src.rotation_euler.copy()
    bpy.context.collection.objects.link(obj)
    if parent is not None:
        obj.parent = parent
    return obj


# ---------------------------------------------------------------------------
# MAIN R44 EXTERIOR BUILDER
# ---------------------------------------------------------------------------

def build_r44_exterior(mats: dict) -> dict:
    mat_hull = mats["hull"]
    mat_trim = mats["trim"]
    mat_struct = mats["struct"]
    mat_dark = mats["dark"]
    mat_steel = mats["steel"]
    mat_chrome = mats["chrome"]
    mat_exh = mats["exhaust"]
    mat_stinger = mats["stinger"]
    mat_mrotor = mats["mrotor"]
    mat_trotor = mats["trotor"]
    mat_glass = mats["glass"]
    mat_beacon = mats["beacon"]

    fus = H.make_empty("Fuselage")

    # =========================================================================
    # 1. CONTINUOUS CABIN + ENGINE BAY SHELL, INTERIOR HULL, JAMBS & GLAZING
    # =========================================================================
    hull_stations = [
        (-1.42, 0.29,  1.74, 1.12),
        (-1.05, 0.38,  1.80, 0.90),
        (-0.55, 0.48,  1.86, 0.72),
        (-0.24, 0.54,  1.90, 0.64),
        (-0.12, 0.58,  1.93, 0.56),
        ( 0.05, 0.63,  1.98, 0.50),
        ( 0.40, 0.675, 2.00, 0.48),
        ( 0.90, 0.685, 1.97, 0.47),
        ( 1.40, 0.675, 1.86, 0.48),
        ( 1.80, 0.62,  1.68, 0.52),
        ( 2.10, 0.52,  1.47, 0.60),
        ( 2.30, 0.32,  1.24, 0.76),
        ( 2.38, 0.03,  1.03, 0.97),
    ]
    wall_t = 0.026
    in_stations = [
        (-0.20, 0.535, 1.875, 0.645),
        (-0.12, 0.554, 1.904, 0.586),
        ( 0.05, 0.604, 1.954, 0.526),
        ( 0.40, 0.649, 1.974, 0.506),
        ( 0.90, 0.659, 1.944, 0.496),
        ( 1.40, 0.649, 1.834, 0.506),
        ( 1.80, 0.594, 1.654, 0.546),
        ( 2.10, 0.494, 1.444, 0.626),
        ( 2.30, 0.294, 1.214, 0.786),
        ( 2.354, 0.020, 1.038, 0.988),
    ]
    mid_stations = [
        (-0.16, 0.562, 1.912, 0.590),
        ( 0.05, 0.617, 1.967, 0.513),
        ( 0.40, 0.662, 1.987, 0.493),
        ( 0.90, 0.672, 1.957, 0.483),
        ( 1.40, 0.662, 1.847, 0.493),
        ( 1.80, 0.607, 1.667, 0.533),
        ( 2.10, 0.507, 1.457, 0.613),
        ( 2.30, 0.307, 1.227, 0.773),
        ( 2.367, 0.024, 1.034, 0.979),
    ]

    hull_obj = _loft_closed_cabin_shell("R44_MainHull", hull_stations, 76, 48, 2.6, 2.2, 3.1, 0.42, [mat_hull, mat_dark], parent=fus)
    # Keep pre-cut copies for jamb extraction
    jamb_hull_tmp = _duplicate_obj(hull_obj, "__R44_JambOuterTmp", [mat_struct, mat_dark])
    in_obj = _loft_closed_cabin_shell("R44_InteriorHull", in_stations, 60, 44, 2.6, 2.2, 3.1, 0.42, [mat_struct, mat_dark], parent=fus)
    in_solid_tmp = _duplicate_obj(in_obj, "__R44_InSolidTmp", [mat_struct, mat_dark])
    mid_obj = _loft_closed_cabin_shell("R44_MidGlassTmp", mid_stations, 60, 44, 2.6, 2.2, 3.1, 0.42, [mat_glass, mat_dark], parent=None)
    cutters_obj = _build_cutters_mesh(mat_dark)

    # Op 1: Carve true BOOLEAN (EXACT) window cutouts from R44_MainHull
    _apply_exact_boolean(hull_obj, 'DIFFERENCE', cutters_obj)
    _delete_faces_by_mat_idx(hull_obj, 1)
    hull_obj.data.materials.pop(index=1)
    bm_h = bmesh.new()
    bm_h.from_mesh(hull_obj.data)
    H._apply_edge_split(bm_h, 35.0)
    bm_h.to_mesh(hull_obj.data)
    bm_h.free()
    hull_obj.data.update()

    # Op 2: Carve identical cutouts from R44_InteriorHull and flip normals INWARD
    _apply_exact_boolean(in_obj, 'DIFFERENCE', cutters_obj)
    _delete_faces_by_mat_idx(in_obj, 1)
    in_obj.data.materials.pop(index=1)
    bm_in = bmesh.new()
    bm_in.from_mesh(in_obj.data)
    bmesh.ops.reverse_faces(bm_in, faces=bm_in.faces)
    H._apply_edge_split(bm_in, 35.0)
    bm_in.normal_update()
    bm_in.to_mesh(in_obj.data)
    bm_in.free()
    in_obj.data.update()

    # Op 3: Extract watertight 0.026m R44_FrameJambs bridging outer skin to InteriorHull
    _apply_exact_boolean(jamb_hull_tmp, 'DIFFERENCE', in_solid_tmp)
    bpy.data.objects.remove(in_solid_tmp, do_unlink=True)
    _apply_exact_boolean(jamb_hull_tmp, 'DIFFERENCE', cutters_obj)
    _delete_faces_by_mat_idx(jamb_hull_tmp, 0)
    jamb_hull_tmp.name = "R44_FrameJambs"
    jamb_hull_tmp.data.name = "R44_FrameJambs"
    jamb_hull_tmp.parent = fus
    jamb_hull_tmp.data.materials.clear()
    jamb_hull_tmp.data.materials.append(mat_struct)
    bm_j = bmesh.new()
    bm_j.from_mesh(jamb_hull_tmp.data)
    for f in bm_j.faces:
        f.material_index = 0
    bm_j.to_mesh(jamb_hull_tmp.data)
    bm_j.free()
    jamb_hull_tmp.data.update()

    # Op 4: Extract curved mid-wall glazing panes strictly inside jamb depth & solidify double-walled
    _apply_exact_boolean(mid_obj, 'INTERSECT', cutters_obj)
    _delete_faces_by_mat_idx(mid_obj, 1)
    mid_obj.data.materials.pop(index=1)
    bpy.data.objects.remove(cutters_obj, do_unlink=True)

    bm_mid = bmesh.new()
    bm_mid.from_mesh(mid_obj.data)
    bm_ws = bmesh.new()
    bm_dr = bmesh.new()
    for f in bm_mid.faces:
        c = f.calc_center_median()
        dst = bm_ws if c.y > 1.14 else bm_dr
        vs = [dst.verts.new(v.co) for v in f.verts]
        try:
            dst.faces.new(vs)
        except ValueError:
            pass
    bm_mid.free()
    bpy.data.objects.remove(mid_obj, do_unlink=True)

    for gname, gbm in (("R44_WindowGlass_Windscreen", bm_ws), ("R44_WindowGlass_Doors", bm_dr)):
        # Make double-walled (+0.002m / -0.002m) so CULL_BACK shows from both inside and outside
        g_obj = H.add_mesh_object(gname, gbm, mat=mat_glass, parent=fus, smooth=True, split_angle=45.0)
        mod_sol = g_obj.modifiers.new(name="DoubleWall", type='SOLIDIFY')
        mod_sol.thickness = 0.004
        mod_sol.offset = 0.0
        bpy.context.view_layer.objects.active = g_obj
        bpy.ops.object.modifier_apply(modifier=mod_sol.name)

    # =========================================================================
    # 2. EXTERIOR WINDSCREEN POST, DOOR HARDWARE, LOUVERS, EMPENNAGE & SKIDS
    # =========================================================================
    # Windscreen center post + door mullions/beltlines + chrome handles + nose lamps
    H.add_box_polyline("WindscreenCenterPost", [(0.0, 2.31, 1.02), (0.0, 2.02, 1.48), (0.0, 1.18, 1.88)], 0.012, mat=mat_dark, parent=fus)

    bm_ext_hw = bmesh.new()
    # mat slots: 0=dark, 1=chrome, 2=steel, 3=exhaust, 4=struct(hardware)
    for sd in (-1.0, 1.0):
        # Door beltlines & exterior trim ribs
        CC._bm_merge(bm_ext_hw, _tube_bm([(sd * 0.67, 0.30, 1.07), (sd * 0.66, 1.12, 1.07)], 0.012), mat_idx=0)
        CC._bm_merge(bm_ext_hw, _tube_bm([(sd * 0.62, -0.08, 1.08), (sd * 0.67, 0.24, 1.08)], 0.012), mat_idx=0)
        # Chrome door handles & hinges
        _add_box_raw(bm_ext_hw, 0.022, 0.11, 0.022, (sd * 0.68, 0.42, 1.04), mat_idx=1)
        _add_box_raw(bm_ext_hw, 0.022, 0.11, 0.022, (sd * 0.65, 0.02, 1.06), mat_idx=1)
        # Twin nose-mounted landing lamp bezels
        _add_cyl_raw(bm_ext_hw, 0.044, 0.050, 0.04, 18, (sd * 0.082, 2.33, 0.86), (math.pi / 2, 0, 0), mat_idx=1)
        # Mast upper intake louvers & aft engine bay cooling louvers
        _add_louver_raw(bm_ext_hw, 0.14, 0.24, 0.018, 5, (sd * 0.17, -0.02, 2.52), (0, sd * math.pi / 2, 0), mat_idx=0)
        _add_louver_raw(bm_ext_hw, 0.16, 0.42, 0.020, 6, (sd * 0.34, -1.04, 1.44), (0, sd * math.pi / 2, 0), mat_idx=0)

    _add_cyl_raw(bm_ext_hw, 0.007, 0.010, 0.28, 8, (0.0, 0.42, 2.22), (math.pi / 2, 0, 0), mat_idx=1)
    _add_cyl_raw(bm_ext_hw, 0.075, 0.085, 0.38, 16, (0.0, -1.25, 1.02), (math.pi / 2 + 0.18, 0, 0), mat_idx=3)
    _add_cyl_raw(bm_ext_hw, 0.004, 0.007, 0.62, 6, (0.0, -1.80, 1.98), (-0.38, 0, 0), mat_idx=1)
    H.add_mesh_object("R44_ExteriorHardware", bm_ext_hw, mat=[mat_dark, mat_chrome, mat_steel, mat_exh], parent=fus, smooth=True, split_angle=32.0)

    # Mast fairing, tailcone & empennage (using consolidated R44_Trim 1024x1024 atlas)
    cowl_st = [
        (-1.38, [(0.0, 1.74), (0.24, 1.72), (0.29, 1.50), (0.20, 1.32), (0.0, 1.30)]),
        (-0.80, [(0.0, 2.02), (0.28, 2.00), (0.34, 1.74), (0.26, 1.50), (0.0, 1.48)]),
        (-0.22, [(0.0, 2.74), (0.16, 2.72), (0.26, 2.28), (0.32, 1.96), (0.0, 1.94)]),
        ( 0.16, [(0.0, 2.74), (0.15, 2.72), (0.24, 2.28), (0.28, 1.98), (0.0, 1.96)]),
        ( 0.45, [(0.0, 2.16), (0.14, 2.14), (0.20, 2.02), (0.14, 1.96), (0.0, 1.94)]),
    ]
    mast_obj = H.loft_faceted("R44_MastFairing", cowl_st, mat=mat_trim, parent=fus, bevel_width=0.012, split_angle=24.0)

    tail_stations = [
        (-6.48, 0.085, 1.72, 1.54),
        (-3.90, 0.190, 1.73, 1.32),
        (-1.25, 0.300, 1.74, 1.10),
    ]
    tail_obj = _loft_closed_cabin_shell("R44_TailCone", tail_stations, 48, 32, 2.0, 2.0, 2.0, 0.5, [mat_trim], parent=fus)
    up_fin = H.add_airfoil_fin("R44_UpperFin", (0.0, -5.85, 1.66), 0.44, (0.0, -6.38, 2.52), 0.24, thickness=0.10, axis='X', mat=mat_trim, parent=fus)
    lo_fin = H.add_airfoil_fin("R44_LowerFin", (0.0, -5.90, 1.56), 0.38, (0.0, -6.30, 0.92), 0.20, thickness=0.10, axis='X', mat=mat_trim, parent=fus)
    h_stab = H.add_airfoil_fin("R44_HStab", (0.08, -5.52, 1.48), 0.34, (0.78, -5.58, 1.48), 0.28, thickness=0.11, axis='Z', mat=mat_trim, parent=fus)
    end_p = H.add_airfoil_fin("R44_Endplate", (0.78, -5.54, 1.36), 0.26, (0.78, -5.58, 1.64), 0.22, thickness=0.08, axis='X', mat=mat_trim, parent=fus)
    trim_objs = [mast_obj, tail_obj, up_fin, lo_fin, h_stab, end_p]

    H.add_tube("R44_TailGuard", [(0.0, -5.65, 1.32), (0.0, -5.90, 0.92), (0.0, -6.26, 0.80), (0.0, -6.62, 0.92)], 0.018, 8, mat=mat_stinger, parent=fus)
    H.add_cylinder("R44_TailBeacon", 0.028, 0.036, 0.075, 14, loc=(0.0, -5.75, 1.76), mat=mat_beacon, parent=fus)

    # Skids: navy cross-tubes (trim) + dark tubular runners (struct hardware)
    H.build_skids(
        half_track=1.10, y_front=2.00, y_rear=-1.33, skid_r=0.042,
        strut_top_z=0.63, y_strut_f=1.05, y_strut_r=-0.55, top_half_w=0.56,
        mat_skid=mat_struct, mat_step=mat_dark,
    )
    extra_struct_uv_jobs = [(jamb_hull_tmp, 0, "charcoal")]
    for obj in bpy.data.objects:
        if obj.name.startswith("CrossTube_"):
            obj.data.materials.clear()
            obj.data.materials.append(mat_trim)
            trim_objs.append(obj)
        elif obj.name.startswith("Skid_"):
            extra_struct_uv_jobs.append((obj, 0, "hardware"))

    # Main Rotor (HUB z = 3.12, R = 5.03) & Port Tail Rotor (TRP = -0.26, -6.38, 1.70)
    H.build_main_rotor(
        hub_loc=(0.0, 0.0, 3.12), n_blades=2, radius=5.03, chord=0.254,
        hub_r=0.15, mast_h=0.60, mat_metal=mat_steel, mat_dark=mat_dark,
        mat_blade=mat_mrotor,
    )
    H.build_tail_rotor(
        hub_loc=(-0.26, -6.38, 1.70), n_blades=2, radius=0.735, chord=0.105,
        mat_metal=mat_steel, mat_dark=mat_dark,
        mat_blade=mat_trotor,
    )
    for obj in bpy.data.objects:
        if obj.type == 'MESH':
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

    # Required Light Empties
    H.make_empty("NavLeft",      loc=(-0.67,  0.90, 1.24))
    H.make_empty("NavRight",     loc=( 0.67,  0.90, 1.24))
    H.make_empty("NavTail",      loc=( 0.00, -6.48, 1.66))
    H.make_empty("StrobeTop",    loc=( 0.00, -5.75, 1.80))
    H.make_empty("StrobeBot",    loc=( 0.00, -0.35, 0.50))
    H.make_empty("LandingLight", loc=( 0.00,  2.34, 0.86))

    # =========================================================================
    # 3. NON-OVERLAPPING UV PACKING FOR R44_MainHull, R44_Trim & R44_InteriorHull
    # =========================================================================
    # Isolate R44_MainHull UVs cleanly inside [0.015, 0.985]^2 via lightmap_pack
    _lightmap_pack_rect(hull_obj, 0.015, 0.015, 0.985, 0.985, box_div=48, margin_div=0.45)

    # Isolate R44_Trim UVs cleanly into disjoint grid rects
    trim_rects = W.allocate_grid_rects((0.015, 0.015, 0.985, 0.985), len(trim_objs), margin=0.010)
    for tobj, rect in zip(trim_objs, trim_rects):
        _lightmap_pack_rect(tobj, rect[0], rect[1], rect[2], rect[3], box_div=32, margin_div=0.45)

    # Pack R44_InteriorHull into carpet / vinyl / liner zones of R44_CockpitStruct
    # IMPORTANT: assign materials BEFORE material_index so materials.clear() doesn't reset indices!
    in_obj.data.materials.clear()
    for _ in range(3):
        in_obj.data.materials.append(mat_struct)
    bm_ih = bmesh.new()
    bm_ih.from_mesh(in_obj.data)
    for f in bm_ih.faces:
        cz = f.calc_center_median().z
        if cz < 0.64:
            f.material_index = 0
        elif cz < 1.24:
            f.material_index = 1
        else:
            f.material_index = 2
    bm_ih.to_mesh(in_obj.data)
    bm_ih.free()
    in_obj.data.update()
    extra_struct_uv_jobs.extend([(in_obj, 0, "carpet"), (in_obj, 1, "vinyl"), (in_obj, 2, "liner")])

    # Smart UV unwrap remaining small hardware meshes
    packed_set = {hull_obj, in_obj, jamb_hull_tmp} | set(trim_objs)
    for obj in bpy.data.objects:
        if obj.type == 'MESH' and obj not in packed_set and not obj.name.startswith(("MainBlade_", "TailBlade_", "Skid_")):
            H.smart_uv_unwrap(obj)

    return {
        "hull_objs": [hull_obj],
        "trim_objs": trim_objs,
        "struct_uv_jobs": extra_struct_uv_jobs,
    }


def _tube_bm(pts, radius: float, segs: int = 8) -> bmesh.types.BMesh:
    bm = bmesh.new()
    CC._add_tube_gd(bm, [(p[0], p[2], -p[1]) for p in pts], radius, segs, mat_idx=0)
    return bm


def _add_box_raw(dst: bmesh.types.BMesh, sx: float, sy: float, sz: float, loc, rot=(0, 0, 0), mat_idx: int = 0) -> None:
    tmp = bmesh.new()
    bmesh.ops.create_cube(tmp, size=1.0)
    bmesh.ops.scale(tmp, vec=(sx, sy, sz), verts=tmp.verts)
    bmesh.ops.bevel(tmp, geom=tmp.edges[:], offset=min(sx, sy, sz) * 0.14, segments=1, affect='EDGES', clamp_overlap=True)
    xf = Matrix.Translation(Vector(loc)) @ Euler(rot, 'XYZ').to_matrix().to_4x4()
    bmesh.ops.transform(tmp, matrix=xf, verts=tmp.verts)
    CC._bm_merge(dst, tmp, mat_idx=mat_idx)


def _add_cyl_raw(dst: bmesh.types.BMesh, r1: float, r2: float, length: float, segs: int, loc, rot=(0, 0, 0), mat_idx: int = 0) -> None:
    tmp = bmesh.new()
    bmesh.ops.create_cone(tmp, cap_ends=True, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=length)
    xf = Matrix.Translation(Vector(loc)) @ Euler(rot, 'XYZ').to_matrix().to_4x4()
    bmesh.ops.transform(tmp, matrix=xf, verts=tmp.verts)
    CC._bm_merge(dst, tmp, mat_idx=mat_idx)


def _add_louver_raw(dst: bmesh.types.BMesh, w: float, h: float, d: float, n_slats: int, loc, rot=(0, 0, 0), mat_idx: int = 0) -> None:
    xf = Matrix.Translation(Vector(loc)) @ Euler(rot, 'XYZ').to_matrix().to_4x4()
    tmp = bmesh.new()
    bmesh.ops.create_cube(tmp, size=1.0)
    bmesh.ops.scale(tmp, vec=(w, h, d * 0.4), verts=tmp.verts)
    bmesh.ops.transform(tmp, matrix=xf, verts=tmp.verts)
    CC._bm_merge(dst, tmp, mat_idx=mat_idx)
    for k in range(n_slats):
        yy = -h * 0.4 + k * (h * 0.8 / max(1, n_slats - 1))
        ts = bmesh.new()
        bmesh.ops.create_cube(ts, size=1.0)
        bmesh.ops.scale(ts, vec=(w * 0.88, h / (n_slats * 2.2), d * 0.7), verts=ts.verts)
        bmesh.ops.transform(ts, matrix=xf @ Matrix.Translation(Vector((0.0, yy, d * 0.35))) @ Euler((0.45, 0.0, 0.0), 'XYZ').to_matrix().to_4x4(), verts=ts.verts)
        CC._bm_merge(dst, ts, mat_idx=mat_idx)


def _lightmap_pack_rect(
    obj: bpy.types.Object,
    u0: float,
    v0: float,
    u1: float,
    v1: float,
    face_filter=None,
    box_div: int = 40,
    margin_div: float = 0.45,
) -> None:
    """Packs selected faces into [u0, u1] x [v0, v1] with zero AABB overlap for Cycles AO."""
    if obj is None or obj.type != 'MESH' or len(obj.data.polygons) == 0:
        return
    mesh = obj.data
    if not mesh.uv_layers:
        mesh.uv_layers.new(name="UVMap")
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bm = bmesh.from_edit_mesh(mesh)
    bm.faces.ensure_lookup_table()
    sel = 0
    for f in bm.faces:
        flag = True if face_filter is None else bool(face_filter(f))
        f.select = flag
        if flag:
            sel += 1
    bmesh.update_edit_mesh(mesh)
    if sel == 0:
        bpy.ops.object.mode_set(mode='OBJECT')
        obj.select_set(False)
        return
    bpy.ops.uv.lightmap_pack(
        PREF_CONTEXT='SEL_FACES',
        PREF_PACK_IN_ONE=True,
        PREF_NEW_UVLAYER=False,
        PREF_BOX_DIV=box_div,
        PREF_MARGIN_DIV=margin_div,
    )
    bm = bmesh.from_edit_mesh(mesh)
    uv_layer = bm.loops.layers.uv.active
    pad_u = (u1 - u0) * 0.025
    pad_v = (v1 - v0) * 0.025
    tu0, tu1 = u0 + pad_u, u1 - pad_u
    tv0, tv1 = v0 + pad_v, v1 - pad_v
    su, sv = tu1 - tu0, tv1 - tv0
    for f in bm.faces:
        if not f.select:
            continue
        for lp in f.loops:
            uv = lp[uv_layer].uv
            lp[uv_layer].uv = (tu0 + uv.x * su, tv0 + uv.y * sv)
    bmesh.update_edit_mesh(mesh)
    bpy.ops.object.mode_set(mode='OBJECT')
    obj.select_set(False)


# ---------------------------------------------------------------------------
# 3D-PROJECTED G-OJAZ TEXTURE SYNTHESIS (CALLED AFTER UV PACKING)
# ---------------------------------------------------------------------------

def _apply_3d_panel_seams(
    alb: np.ndarray,
    hmap: np.ndarray,
    orm: np.ndarray,
    px: np.ndarray,
    py: np.ndarray,
    pz: np.ndarray,
    cov: np.ndarray,
    y_seams: tuple[float, ...],
    z_seams: tuple[float, ...],
    chip_seed: int = 4401,
) -> None:
    """Applies seamless 3D-space airframe panel lines, rivets, and paint micro-weathering."""
    # Gentle airframe paint weathering noise in 3D space (continuous across all UV seams)
    wave = (
        0.55 * np.sin(py * 9.5 + px * 4.2) * np.cos(pz * 11.0 - py * 2.1)
        + 0.30 * np.sin(py * 23.0 - pz * 17.0)
        + 0.15 * np.cos(px * 31.0 + py * 29.0)
    )
    wear = np.where(cov, wave * 0.020, 0.0)
    alb[:, :, :3] = np.clip(alb[:, :, :3] * (1.0 - wear[:, :, None]), 0.0, 1.0)
    orm[:, :, 1] = np.clip(0.22 + np.where(cov, np.abs(wave) * 0.07, 0.0), 0.12, 0.45)
    orm[:, :, 2] = 0.28

    seam = np.zeros(cov.shape, dtype=bool)
    for ys in y_seams:
        seam |= cov & (np.abs(py - ys) < 0.0045)
    for zs in z_seams:
        seam |= cov & (np.abs(pz - zs) < 0.0045)

    # Flush rivets pitched every ~0.07 m along station bulkheads and stringers
    riv = np.zeros(cov.shape, dtype=bool)
    for ys in y_seams:
        band = cov & (np.abs(py - ys) > 0.007) & (np.abs(py - ys) < 0.015)
        phase_z = np.abs(((pz * 14.0) % 1.0) - 0.5) < 0.11
        riv |= band & phase_z
    for zs in z_seams:
        band = cov & (np.abs(pz - zs) > 0.007) & (np.abs(pz - zs) < 0.015)
        phase_y = np.abs(((py * 14.0) % 1.0) - 0.5) < 0.11
        riv |= band & phase_y

    alb[seam, :3] *= 0.72
    hmap[seam] = 0.28
    orm[seam, 1] = 0.48
    alb[riv, :3] *= 0.84
    hmap[riv] = 0.66
    orm[riv, 2] = 0.48


def paint_r44_livery_textures(tex_dir: str, hull_objs: list[bpy.types.Object], trim_objs: list[bpy.types.Object], mat_hull, mat_trim) -> tuple[tuple[str, str, str], tuple[str, str, str]]:
    """Generates weathered G-OJAZ navy+gold PBR maps projected directly onto packed non-overlapping UVs."""
    os.makedirs(tex_dir, exist_ok=True)
    navy_rgb = (0.09, 0.19, 0.46)
    gold_rgb = (0.80, 0.66, 0.30)

    # 1. R44_MainHull 2048x1024
    WH, HH = 2048, 1024
    h_alb = np.zeros((HH, WH, 3), dtype=np.float32)
    h_alb[:, :, :] = navy_rgb
    h_hmap = np.full((HH, WH), 0.50, dtype=np.float32)
    h_orm = np.ones((HH, WH, 3), dtype=np.float32)
    px, py, pz, nx, cov = _rasterize_objects_3d_to_uv(hull_objs, WH, HH, target_mat=mat_hull)
    _apply_3d_panel_seams(
        h_alb, h_hmap, h_orm, px, py, pz, cov,
        y_seams=(-1.15, -0.58, -0.05, 0.42, 0.96, 1.48, 1.98),
        z_seams=(0.68, 1.06, 1.44, 1.84),
        chip_seed=4401,
    )

    # Twin gold cheat-line pinstripes sweeping nose -> aft engine bay
    aft_lift = np.clip((-0.30 - py) / 1.15, 0.0, 1.0) ** 1.4 * 0.28
    z_g_main = 0.78 + aft_lift
    z_g_thin = z_g_main + 0.042
    gold_m = cov & ((np.abs(pz - z_g_main) < 0.016) | (np.abs(pz - z_g_thin) < 0.0065)) & (py >= -1.42) & (py <= 2.38)
    for c in range(3):
        h_alb[gold_m, c] = gold_rgb[c]
    h_orm[gold_m, 1] = 0.20
    h_orm[gold_m, 2] = 0.65

    # Gold R44 / RAVEN II cabin badge
    _stamp_text_3d(h_alb, h_orm, py, pz, nx, cov, "R44", y_center=-0.45, z_center=1.58, height_m=0.11, color_rgb=gold_rgb, stroke_frac=0.15, italic_shear=0.14)
    _stamp_text_3d(h_alb, h_orm, py, pz, nx, cov, "RAVEN II", y_center=-0.45, z_center=1.45, height_m=0.055, color_rgb=gold_rgb, stroke_frac=0.14, italic_shear=0.14)

    # Belly grime & aft engine exhaust soot
    belly_m = np.where(cov, np.clip((0.68 - pz) / 0.24, 0.0, 1.0), 0.0)
    W.apply_belly_grime(h_alb, h_orm, belly_m, dust_color=(0.38, 0.37, 0.34), intensity=0.18, seed=4402)
    soot = np.where(cov, np.exp(-((py + 1.20) / 0.35) ** 2) * np.exp(-((pz - 1.08) / 0.24) ** 2) * 0.22, 0.0)
    h_alb *= (1.0 - soot[:, :, None])
    h_orm[:, :, 1] = np.clip(h_orm[:, :, 1] + soot * 0.55, 0.12, 0.96)

    hull_paths = (
        W.write_png(os.path.join(tex_dir, "r44_hull_alb.png"), np.clip(h_alb, 0.0, 1.0)),
        W.write_png(os.path.join(tex_dir, "r44_hull_nrm.png"), W.height_to_normal(h_hmap, strength=2.0)),
        W.write_png(os.path.join(tex_dir, "r44_hull_orm.png"), h_orm),
    )

    # 2. R44_Trim 1024x1024 (tailboom G-OJAZ + DANGER, mast fairing, fins, stabs, cross-tubes)
    WT, HT = 1024, 1024
    t_alb = np.zeros((HT, WT, 3), dtype=np.float32)
    t_alb[:, :, :] = navy_rgb
    t_hmap = np.full((HT, WT), 0.50, dtype=np.float32)
    t_orm = np.ones((HT, WT, 3), dtype=np.float32)
    tpx, tpy, tpz, tnx, tcov = _rasterize_objects_3d_to_uv(trim_objs, WT, HT, target_mat=mat_trim)
    _apply_3d_panel_seams(
        t_alb, t_hmap, t_orm, tpx, tpy, tpz, tcov,
        y_seams=(-5.6, -4.6, -3.6, -2.6, -1.7),
        z_seams=(1.42, 1.72, 2.25),
        chip_seed=4403,
    )
    _stamp_text_3d(t_alb, t_orm, tpy, tpz, tnx, tcov, "G-OJAZ", y_center=-3.55, z_center=1.54, height_m=0.22, color_rgb=gold_rgb, stroke_frac=0.14, italic_shear=0.08)

    danger_box = tcov & (tpy >= -6.22) & (tpy <= -5.90) & (tpz >= 1.56) & (tpz <= 1.66) & (np.abs(tnx) > 0.40)
    for c, val in enumerate((0.78, 0.10, 0.10)):
        t_alb[danger_box, c] = val
    _stamp_text_3d(t_alb, t_orm, tpy, tpz, tnx, tcov, "DANGER", y_center=-6.06, z_center=1.61, height_m=0.055, color_rgb=(0.95, 0.95, 0.94), stroke_frac=0.16, italic_shear=0.0)

    trim_paths = (
        W.write_png(os.path.join(tex_dir, "r44_trim_alb.png"), np.clip(t_alb, 0.0, 1.0)),
        W.write_png(os.path.join(tex_dir, "r44_trim_nrm.png"), W.height_to_normal(t_hmap, strength=1.9)),
        W.write_png(os.path.join(tex_dir, "r44_trim_orm.png"), t_orm),
    )

    return hull_paths, trim_paths
