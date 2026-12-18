"""Shared Blender 4.2 LTS hard-surface helicopter modeling & PBR livery toolkit.

Coordinate convention inside Blender:
  +X = starboard (right)
  +Y = forward (nose)   --> exports to Godot -Z (nose)
  +Z = up               --> exports to Godot +Y (up)
  Z = 0 = ground contact plane (bottom of skids / tires)

Named hierarchy expected by Godot's GlbHeli (native/scripts/glb_heli.gd):
  - MainRotorHub : Empty at rotor hub center (blades + hub children rotate around local Z -> Godot Y)
  - TailRotorHub : Empty at tail rotor center (blades rotate around local X -> Godot X)
  - GearNose / GearLeft / GearRight : optional retractable gear groups (Mi-24)
  - Objects whose name contains "Glass" or "Canopy" receive transparent aircraft glass in Godot.
"""

from __future__ import annotations
import math
import os
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler
import numpy as np


def reset_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.0


def make_empty(name: str, loc=(0.0, 0.0, 0.0), rot=(0.0, 0.0, 0.0), parent=None):
    obj = bpy.data.objects.new(name, None)
    obj.location = Vector(loc)
    obj.rotation_euler = Euler(rot, 'XYZ')
    bpy.context.collection.objects.link(obj)
    if parent is not None:
        obj.parent = parent
    return obj


def make_mat(
    name: str,
    color=(0.8, 0.8, 0.8, 1.0),
    roughness=0.35,
    metallic=0.1,
    coat=0.0,
    coat_rough=0.05,
    alpha=1.0,
    emission=None,
    emission_strength=0.0,
):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (color[0], color[1], color[2], 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = coat_rough
    if alpha < 0.999:
        bsdf.inputs["Alpha"].default_value = alpha
        if hasattr(mat, 'blend_method'):
            mat.blend_method = 'BLEND'
    if emission is not None and emission_strength > 0.0:
        bsdf.inputs["Emission Color"].default_value = (emission[0], emission[1], emission[2], 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def _pack_rgba_image(name: str, rgba_np: np.ndarray):
    h, w, _ = rgba_np.shape
    img = bpy.data.images.new(name, width=w, height=h, alpha=True)
    flipped = np.flipud(rgba_np).astype(np.float32)
    img.pixels.foreach_set(flipped.ravel())
    img.pack()
    return img


def make_textured_mat(
    name: str,
    rgba_np: np.ndarray,
    roughness=0.32,
    metallic=0.08,
    coat=0.45,
    coat_rough=0.06,
    normal_np: np.ndarray | None = None,
    normal_strength: float = 0.55,
):
    """Creates a crisp PBR material backed by a packed 2048x1024 sRGB albedo PNG."""
    img = _pack_rgba_image(name + "_img", rgba_np)
    mat = make_mat(name, roughness=roughness, metallic=metallic, coat=coat, coat_rough=coat_rough)
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    # Note: omit glTF normal-map socket because Blender 4.2 glTF export without tangents can zero normals in Godot;
    # crisp panel seams, rivets, hatches and sheet-metal contrast are baked directly into the 2048x1024 albedo map.
    return mat


def _apply_edge_split(bm: bmesh.types.BMesh, split_angle_deg: float) -> None:
    """Splits edges sharper than split_angle_deg so hard-surface creases stay razor sharp in glTF/Godot."""
    if split_angle_deg <= 0.0:
        return
    thresh = math.radians(split_angle_deg)
    bm.normal_update()
    sharp = []
    for e in bm.edges:
        if len(e.link_faces) == 2:
            if e.calc_face_angle(0.0) >= thresh:
                sharp.append(e)
    if sharp:
        bmesh.ops.split_edges(bm, edges=sharp)


def add_mesh_object(
    name: str,
    bm: bmesh.types.BMesh,
    mat=None,
    parent=None,
    smooth: bool = True,
    split_angle: float = 34.0,
    loc=(0, 0, 0),
    rot=(0, 0, 0),
):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if smooth and split_angle > 0.0:
        _apply_edge_split(bm, split_angle)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    if smooth:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    else:
        mesh.polygons.foreach_set("use_smooth", [False] * len(mesh.polygons))
    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(loc)
    obj.rotation_euler = Euler(rot, 'XYZ')
    bpy.context.collection.objects.link(obj)
    if mat is not None:
        if isinstance(mat, (list, tuple)):
            for m in mat:
                obj.data.materials.append(m)
        else:
            obj.data.materials.append(mat)
    if parent is not None:
        obj.parent = parent
    return obj


# ---------------------------------------------------------------------------
# HARD-SURFACE FACETED / CHINE LOFTING (Blocky & Realistic Aerospace Skins)
# ---------------------------------------------------------------------------

def loft_faceted(
    name: str,
    stations: list[tuple[float, list[tuple[float, float]]]],
    mat=None,
    parent=None,
    cap_ends: bool = True,
    bevel_width: float = 0.0,
    split_angle: float = 24.0,
    smooth: bool = True,
):
    """Builds a crisp, hard-surface multi-chine fuselage or cowling from explicit symmetric polygon stations.

    Each station is `(y, half_profile)` where `half_profile` is an ordered list of `(x, z)` points
    from TOP CENTER `(0, z_top)` down the STARBOARD (+X) flank to BOTTOM CENTER `(0, z_bot)`.
    The function automatically mirrors the profile to the PORT (-X) side to build a watertight
    polygonal hull with exact flat/faceted armor panels and crisp chine lines (no Catmull-Rom ballooning!).
    All stations must have the same number of points in `half_profile`.
    """
    ordered = stations if stations[0][0] <= stations[-1][0] else list(reversed(stations))
    n_st = len(ordered)
    y_min = ordered[0][0]
    y_max = max(ordered[-1][0], y_min + 1e-4)

    rings_pts = []
    for y, hprof in ordered:
        # Build closed ring CCW around +Y: top(0) -> starboard(+x) -> bottom(0) -> port(-x)
        ring = []
        for (x, z) in hprof:
            ring.append(Vector((x, y, z)))
        for (x, z) in reversed(hprof[1:-1]):
            ring.append(Vector((-x, y, z)))
        rings_pts.append(ring)

    n_rad = len(rings_pts[0])
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    v_rings = [[bm.verts.new(p) for p in ring] for ring in rings_pts]

    for i in range(n_st - 1):
        u0 = (ordered[i][0] - y_min) / (y_max - y_min)
        u1 = (ordered[i + 1][0] - y_min) / (y_max - y_min)
        r0 = v_rings[i]
        r1 = v_rings[i + 1]
        for j in range(n_rad):
            jn = (j + 1) % n_rad
            # Map v so top=0.25, stbd=0.0, bottom=0.75, port=0.5 (matches camo/civil liveries!)
            v0 = (0.25 - j / float(n_rad)) % 1.0
            v1 = (0.25 - (j + 1) / float(n_rad)) % 1.0
            if abs(v1 - v0) > 0.5:
                v1 = v0 - 1.0 / float(n_rad)
            try:
                f = bm.faces.new((r0[j], r1[j], r1[jn], r0[jn]))
                for loop, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                    loop[uv_layer].uv = uv
            except ValueError:
                pass

    if cap_ends:
        for idx in (0, n_st - 1):
            ring = v_rings[idx]
            try:
                verts_cap = list(reversed(ring)) if idx == 0 else list(ring)
                f = bm.faces.new(verts_cap)
                for loop in f.loops:
                    loop[uv_layer].uv = (0.0 if idx == 0 else 1.0, 0.25)
            except ValueError:
                pass

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0004)
    if bevel_width > 0.0:
        bm.normal_update()
        bevel_edges = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(18.0)]
        if bevel_edges:
            bmesh.ops.bevel(bm, geom=bevel_edges, offset=bevel_width, segments=1, affect='EDGES', clamp_overlap=True)

    return add_mesh_object(name, bm, mat=mat, parent=parent, smooth=smooth, split_angle=split_angle)


def build_faceted_canopy(
    name: str,
    stations: list[tuple[float, list[tuple[float, float]]]],
    mat_glass,
    mat_frame,
    frame_r: float = 0.022,
    parent=None,
    skip_frame_stations: tuple[int, ...] = (),
    add_center_post: bool = True,
    add_roof_cap: bool = True,
    solid_roof_mat=None,
):
    """Builds a realistic multi-pane faceted armored glass canopy + crisp 3D structural mullions on every seam.

    Each station is `(y, half_profile)` from TOP-CENTER `(0, z_top)` down starboard to SILL `(x_sill, z_sill)`.
    If `solid_roof_mat` is given, the top flat roof panes (index 0->1) become opaque armor roof while side/front
    panes remain crystal-clear flat glass!
    """
    ordered = stations if stations[0][0] <= stations[-1][0] else list(reversed(stations))
    n_st = len(ordered)
    k_half = len(ordered[0][1])

    # Build full cross-section arcs (port sill -> ... -> top -> ... -> stbd sill)
    arcs = []
    for y, hprof in ordered:
        port = [Vector((-x, y, z)) for (x, z) in reversed(hprof[1:])]
        stbd = [Vector((x, y, z)) for (x, z) in hprof]
        arcs.append(port + stbd)
    n_pts = len(arcs[0])
    top_idx = k_half - 1

    bm_glass = bmesh.new()
    bm_roof = bmesh.new() if solid_roof_mat is not None else None

    for i in range(n_st - 1):
        a0 = arcs[i]
        a1 = arcs[i + 1]
        for j in range(n_pts - 1):
            # Keep roof glass clear (real attack helicopter canopies have overhead glass framed by armor rails!)
            vs = [bm_glass.verts.new(p) for p in (a0[j], a0[j + 1], a1[j + 1], a1[j])]
            try:
                bm_glass.faces.new(vs)
            except ValueError:
                pass

    # Front & rear end windshield panes (if first/last station isn't pinched to a point)
    for idx in (0, n_st - 1):
        arc = arcs[idx]
        if (arc[0] - arc[-1]).length > 0.08:
            # Close front/back glass panel from sill to roof
            vs = [bm_glass.verts.new(p) for p in (arc if idx == n_st - 1 else list(reversed(arc)))]
            try:
                bm_glass.faces.new(vs)
            except ValueError:
                pass

    bmesh.ops.remove_doubles(bm_glass, verts=bm_glass.verts, dist=0.0005)
    g_obj = add_mesh_object(name + "_CanopyGlass", bm_glass, mat=mat_glass, parent=parent, smooth=False, split_angle=0.0)

    if bm_roof is not None and len(bm_roof.faces) > 0:
        bmesh.ops.remove_doubles(bm_roof, verts=bm_roof.verts, dist=0.0005)
        add_mesh_object(name + "_RoofArmor", bm_roof, mat=solid_roof_mat, parent=parent, smooth=False, split_angle=0.0)
    elif bm_roof is not None:
        bm_roof.free()

    # 3D structural frame bows at stations + longitudinal rails along every chine
    for i, arc in enumerate(arcs):
        if i in skip_frame_stations:
            continue
        add_box_polyline(f"{name}_Bow_{i}", arc, frame_r * 1.15, mat=mat_frame, parent=parent)

    for j in range(n_pts):
        if (not add_center_post) and j == top_idx:
            continue
        rail_pts = [arcs[i][j] for i in range(n_st)]
        r_mult = 1.25 if j in (0, n_pts - 1) else 0.92
        add_box_polyline(f"{name}_Rail_{j}", rail_pts, frame_r * r_mult, mat=mat_frame, parent=parent)

    return g_obj


def add_box_polyline(name: str, points, half_thick: float, mat=None, parent=None):
    """Sweeps a crisp rectangular structural beam (instead of round noodle tubes) along 3D points."""
    pts = [Vector(p) for p in points]
    if len(pts) < 2:
        return None
    bm = bmesh.new()
    for i in range(len(pts) - 1):
        p0 = pts[i]
        p1 = pts[i + 1]
        d = p1 - p0
        L = d.length
        if L < 1e-4:
            continue
        tg = d / L
        up = Vector((0, 0, 1)) if abs(tg.z) < 0.9 else Vector((1, 0, 0))
        rx = tg.cross(up).normalized() * half_thick
        rz = rx.cross(tg).normalized() * half_thick
        ext = tg * (half_thick * 0.65)
        a0 = p0 - ext
        a1 = p1 + ext
        r0 = [bm.verts.new(a0 + sx * rx + sz * rz) for (sx, sz) in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        r1 = [bm.verts.new(a1 + sx * rx + sz * rz) for (sx, sz) in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for k in range(4):
            kn = (k + 1) % 4
            bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
        bm.faces.new(list(reversed(r0)))
        bm.faces.new(r1)
    return add_mesh_object(name, bm, mat=mat, parent=parent, smooth=False, split_angle=0.0)


def _cr_interp(stations, y: float, col: int) -> float:
    pts = stations if stations[0][0] <= stations[-1][0] else list(reversed(stations))
    n = len(pts)
    if y <= pts[0][0]:
        return pts[0][col]
    if y >= pts[-1][0]:
        return pts[-1][col]
    i = 0
    while i < n - 2 and y > pts[i + 1][0]:
        i += 1
    def pk(j):
        return pts[max(0, min(n - 1, j))]
    y0 = pk(i)[0]
    h = max(pk(i + 1)[0] - y0, 1e-6)
    t = max(0.0, min(1.0, (y - y0) / h))
    def slope(j):
        a = pk(j - 1)
        b = pk(j + 1)
        dy = b[0] - a[0]
        return ((b[col] - a[col]) / (dy if abs(dy) > 1e-6 else 1.0)) * h
    v0 = pk(i)[col]
    v1 = pk(i + 1)[col]
    m0 = slope(i)
    m1 = slope(i + 1)
    t2 = t * t
    t3 = t2 * t
    return (2*t3 - 3*t2 + 1)*v0 + (t3 - 2*t2 + t)*m0 + (-2*t3 + 3*t2)*v1 + (t3 - t2)*m1


def loft_fuselage(
    name: str,
    stations,
    n_len: int = 72,
    n_rad: int = 40,
    nx: float = 2.4,
    nt: float = 2.2,
    nb: float = 3.0,
    cf: float = 0.44,
    mat_body=None,
    mat_glass=None,
    glass_fn=None,
    parent=None,
    cap_ends: bool = True,
    split_angle: float = 36.0,
):
    """Builds a smooth superellipse loft along Y (for curved civil noses/tailcones), with sharp edge-split support."""
    pts = stations if stations[0][0] <= stations[-1][0] else list(reversed(stations))
    y_min = pts[0][0]
    y_max = pts[-1][0]

    def sample_pt(y, th):
        hw = max(_cr_interp(pts, y, 1), 0.004)
        zt = _cr_interp(pts, y, 2)
        zb = _cr_interp(pts, y, 3)
        zc = zb + cf * (zt - zb)
        c = math.cos(th)
        s = math.sin(th)
        x = hw * math.copysign(abs(c) ** (2.0 / nx), c)
        if s >= 0:
            z = zc + (zt - zc) * (s ** (2.0 / nt))
        else:
            z = zc - (zc - zb) * ((-s) ** (2.0 / nb))
        return Vector((x, y, z))

    grid = []
    ys = []
    for i in range(n_len + 1):
        u = i / n_len
        y = y_min + (y_max - y_min) * (0.5 - 0.5 * math.cos(math.pi * u))
        ys.append(y)
        ring = []
        for j in range(n_rad):
            th = j / n_rad * 2.0 * math.pi
            ring.append(sample_pt(y, th))
        grid.append(ring)

    bm_body = bmesh.new()
    bm_glass = bmesh.new() if glass_fn is not None else None
    uv_body = bm_body.loops.layers.uv.new("UVMap")
    uv_glass = bm_glass.loops.layers.uv.new("UVMap") if bm_glass is not None else None

    def add_quad(bm, uv_layer, p00, p10, p11, p01, u0, u1, v0, v1):
        vs = [bm.verts.new(p) for p in (p00, p10, p11, p01)]
        try:
            f = bm.faces.new(vs)
        except ValueError:
            return
        uvs = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
        for loop, uv in zip(f.loops, uvs):
            loop[uv_layer].uv = uv

    for i in range(n_len):
        u0 = i / n_len
        u1 = (i + 1) / n_len
        ym = 0.5 * (ys[i] + ys[i + 1])
        for j in range(n_rad):
            jn = (j + 1) % n_rad
            v0 = j / n_rad
            v1 = (j + 1) / n_rad
            thm = ((j + 0.5) / n_rad) * 2.0 * math.pi
            p00 = grid[i][j]
            p10 = grid[i + 1][j]
            p11 = grid[i + 1][jn]
            p01 = grid[i][jn]
            pm = (p00 + p10 + p11 + p01) * 0.25
            is_g = glass_fn is not None and glass_fn(ym, thm, pm)
            if is_g:
                add_quad(bm_glass, uv_glass, p00, p10, p11, p01, u0, u1, v0, v1)
            else:
                add_quad(bm_body, uv_body, p00, p10, p11, p01, u0, u1, v0, v1)

    bmesh.ops.remove_doubles(bm_body, verts=bm_body.verts, dist=0.0005)
    if cap_ends:
        for idx in (0, n_len):
            ring_pts = grid[idx]
            cen = sum(ring_pts, Vector((0, 0, 0))) / len(ring_pts)
            vc = bm_body.verts.new(cen)
            vring = [bm_body.verts.new(p) for p in ring_pts]
            for j in range(n_rad):
                jn = (j + 1) % n_rad
                try:
                    if idx == 0:
                        bm_body.faces.new((vc, vring[jn], vring[j]))
                    else:
                        bm_body.faces.new((vc, vring[j], vring[jn]))
                except ValueError:
                    pass
        bmesh.ops.remove_doubles(bm_body, verts=bm_body.verts, dist=0.0005)

    body_obj = add_mesh_object(name, bm_body, mat=mat_body, parent=parent, smooth=True, split_angle=split_angle)
    glass_obj = None
    if bm_glass is not None and len(bm_glass.faces) > 0:
        bmesh.ops.remove_doubles(bm_glass, verts=bm_glass.verts, dist=0.0005)
        glass_obj = add_mesh_object(name + "_CanopyGlass", bm_glass, mat=mat_glass, parent=parent, smooth=True, split_angle=split_angle)
    elif bm_glass is not None:
        bm_glass.free()
    return body_obj, glass_obj


# ---------------------------------------------------------------------------
# PRIMITIVES WITH CRISP HARD-SURFACE EDGE SPLITTING
# ---------------------------------------------------------------------------

def add_cylinder(name, radius_top, radius_bot, length, segs=20, loc=(0, 0, 0), rot=(0, 0, 0), mat=None, parent=None, cap=True, split_angle=38.0):
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm, cap_ends=cap, cap_tris=False, segments=segs,
        radius1=radius_bot, radius2=radius_top, depth=length,
    )
    return add_mesh_object(name, bm, mat=mat, parent=parent, smooth=True, split_angle=split_angle, loc=loc, rot=rot)


def add_box(name, sx, sy, sz, loc=(0, 0, 0), rot=(0, 0, 0), mat=None, parent=None, bevel=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    if bevel > 0.0:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=1, affect='EDGES', clamp_overlap=True)
    return add_mesh_object(name, bm, mat=mat, parent=parent, smooth=False, split_angle=0.0, loc=loc, rot=rot)


def add_wedge(name, sx, sy, sz, taper_x=1.0, taper_z=1.0, loc=(0, 0, 0), rot=(0, 0, 0), mat=None, parent=None, bevel=0.0):
    """Creates a tapered aerospace fairing / wedge block along +Y (front end scaled by taper_x, taper_z)."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        if v.co.y > 0:
            v.co.x *= sx * taper_x
            v.co.z *= sz * taper_z
        else:
            v.co.x *= sx
            v.co.z *= sz
        v.co.y *= sy
    if bevel > 0.0:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=1, affect='EDGES', clamp_overlap=True)
    return add_mesh_object(name, bm, mat=mat, parent=parent, smooth=False, split_angle=0.0, loc=loc, rot=rot)


def add_sphere(name, r, segs=20, rings=12, scale=(1, 1, 1), loc=(0, 0, 0), rot=(0, 0, 0), mat=None, parent=None):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=r)
    if scale != (1, 1, 1):
        bmesh.ops.scale(bm, vec=scale, verts=bm.verts)
    return add_mesh_object(name, bm, mat=mat, parent=parent, smooth=True, split_angle=50.0, loc=loc, rot=rot)


def add_tube(name, points, radius, segs=12, mat=None, parent=None, closed=False):
    pts = [Vector(p) for p in points]
    if len(pts) < 2:
        return None
    bm = bmesh.new()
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
        ring = []
        for k in range(segs):
            a = k / segs * 2.0 * math.pi
            d = nn * math.cos(a) + bn * math.sin(a)
            ring.append(bm.verts.new(p + d * radius))
        rings.append(ring)

    n_rings = len(rings)
    for i in range(n_rings - (0 if closed else 1)):
        r0 = rings[i]
        r1 = rings[(i + 1) % n_rings]
        for k in range(segs):
            kn = (k + 1) % segs
            bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))

    if not closed:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])

    return add_mesh_object(name, bm, mat=mat, parent=parent, smooth=True, split_angle=42.0)


def add_airfoil_fin(
    name: str,
    root_le,
    root_chord: float,
    tip_le,
    tip_chord: float,
    thickness: float = 0.12,
    axis: str = 'X',
    mat=None,
    parent=None,
    n_prof: int = 16,
):
    r_le = Vector(root_le)
    t_le = Vector(tip_le)
    bm = bmesh.new()

    def naca(x):
        return 5.0 * thickness * (0.2969 * math.sqrt(max(x, 0.0)) - 0.1260 * x - 0.3516 * x**2 + 0.2843 * x**3 - 0.1015 * x**4)

    def make_ring(le, chord):
        ring = []
        for j in range(n_prof):
            ph = j / n_prof * 2.0 * math.pi
            xc = 0.5 * (1.0 + math.cos(ph))
            thick = math.copysign(naca(xc) * chord, math.sin(ph))
            if axis == 'X':
                p = le + Vector((thick, -xc * chord, 0.0))
            else:
                p = le + Vector((0.0, -xc * chord, thick))
            ring.append(bm.verts.new(p))
        return ring

    r0 = make_ring(r_le, root_chord)
    r1 = make_ring(t_le, tip_chord)
    for j in range(n_prof):
        jn = (j + 1) % n_prof
        bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
    bm.faces.new(list(reversed(r0)))
    bm.faces.new(r1)
    return add_mesh_object(name, bm, mat=mat, parent=parent, smooth=True, split_angle=38.0)


# ---------------------------------------------------------------------------
# DETAILED MECHANICAL ASSEMBLIES (LOUVERS, ANTENNAS, GEAR, ROTORS, WEAPONS)
# ---------------------------------------------------------------------------

def add_louver_panel(name: str, width: float, length: float, depth: float, n_slats: int, loc, rot=(0, 0, 0), mat_frame=None, mat_dark=None, parent=None):
    """Creates a crisp recessed 3D louver vent / engine cooling grille with angled metal slats."""
    g = make_empty(name, loc=loc, rot=rot, parent=parent)
    add_box(name + "_Back", width, length, depth * 0.4, loc=(0, 0, 0), mat=mat_dark, parent=g)
    add_box(name + "_FrameT", width, 0.018, depth, loc=(0, length * 0.5, depth * 0.3), mat=mat_frame, parent=g)
    add_box(name + "_FrameB", width, 0.018, depth, loc=(0, -length * 0.5, depth * 0.3), mat=mat_frame, parent=g)
    add_box(name + "_FrameL", 0.018, length, depth, loc=(-width * 0.5, 0, depth * 0.3), mat=mat_frame, parent=g)
    add_box(name + "_FrameR", 0.018, length, depth, loc=(width * 0.5, 0, depth * 0.3), mat=mat_frame, parent=g)
    for k in range(n_slats):
        yy = -length * 0.42 + (k / max(1, n_slats - 1)) * (length * 0.84)
        add_box(f"{name}_Slat_{k}", width * 0.92, 0.012, depth * 0.9, loc=(0, yy, depth * 0.32), rot=(0.45, 0, 0), mat=mat_frame, parent=g)
    return g


def add_chaff_dispenser(name: str, loc, rot=(0, 0, 0), mat_box=None, mat_dark=None, parent=None):
    """M130 / ASO-2V rectangular chaff/flare countermeasure dispenser box with visible cartridge grid."""
    g = make_empty(name, loc=loc, rot=rot, parent=parent)
    add_box(name + "_Case", 0.14, 0.44, 0.18, loc=(0, 0, 0), mat=mat_box, parent=g, bevel=0.01)
    add_box(name + "_Face", 0.02, 0.38, 0.13, loc=(0.068, 0, 0), mat=mat_dark, parent=g)
    return g


def add_towelbar_antenna(name: str, y0: float, y1: float, x: float, z: float, stand_off: float, mat=None, parent=None):
    """Iconic aviation HF/UHF towel-bar antenna mounted on tailboom flank or spine."""
    pts = [(x, y0, z), (x + stand_off, y0 + 0.08, z), (x + stand_off, y1 - 0.08, z), (x, y1, z)]
    return add_tube(name, pts, 0.010, 6, mat=mat, parent=parent)


def add_wire_cutter(name: str, loc, top: bool = True, mat=None, parent=None):
    """WSPS cable-cutter blade with notched serrated deflector."""
    g = make_empty(name, loc=loc, parent=parent)
    s = 1.0 if top else -1.0
    add_box(name + "_Base", 0.045, 0.24, 0.035, loc=(0, 0, 0), mat=mat, parent=g)
    add_wedge(name + "_Blade", 0.018, 0.24, 0.28, taper_x=0.6, taper_z=0.35, loc=(0, 0.04, s * 0.14), rot=(s * 0.42, 0, 0), mat=mat, parent=g)
    return g


def add_oleo_strut(name: str, p_top, p_bot, r_outer: float, mat_body, mat_chrome, mat_dark, parent=None):
    """Detailed hydraulic landing-gear oleo strut with chrome inner piston and scissor torque links."""
    pt = Vector(p_top)
    pb = Vector(p_bot)
    d = pb - pt
    L = d.length
    if L < 0.05:
        return None
    mid_p = pt + d * 0.35
    bot_p = pt + d * 0.78
    add_tube(name + "_Outer", [pt, pt + d * 0.58], r_outer, 12, mat=mat_body, parent=parent)
    add_tube(name + "_Chrome", [pt + d * 0.52, pb], r_outer * 0.68, 12, mat=mat_chrome, parent=parent)
    add_tube(name + "_Collar", [pt + d * 0.55, pt + d * 0.61], r_outer * 1.24, 12, mat=mat_dark, parent=parent)
    # Scissor torque links aft of the oleo
    knee = pt + d * 0.64 + Vector((0, -r_outer * 2.6, 0))
    add_tube(name + "_ScisU", [pt + d * 0.46, knee], r_outer * 0.26, 6, mat=mat_dark, parent=parent)
    add_tube(name + "_ScisL", [knee, bot_p], r_outer * 0.26, 6, mat=mat_dark, parent=parent)


def add_cabin_interior(y_seat: float, z_floor: float, half_w: float, tandem: bool = False, parent=None):
    """Adds opaque cabin floor, armored rear bulkhead, consoles, and sculpted seats with headrests."""
    mat_floor = make_mat("CabinFloor", color=(0.11, 0.12, 0.13), roughness=0.88, metallic=0.15)
    mat_seat = make_mat("CabinSeat", color=(0.17, 0.15, 0.14), roughness=0.68, metallic=0.08)
    mat_armor = make_mat("CabinArmor", color=(0.15, 0.16, 0.16), roughness=0.72, metallic=0.28)
    add_box("InteriorFloor", half_w * 1.65, 1.55, 0.06, loc=(0.0, y_seat + 0.15, z_floor), mat=mat_floor, parent=parent)
    add_box("InteriorBulkhead", half_w * 1.65, 0.08, 0.88, loc=(0.0, y_seat - 0.50, z_floor + 0.44), mat=mat_armor, parent=parent)
    if tandem:
        for idx, ys in enumerate((y_seat, y_seat + 1.48)):
            zf = z_floor - (0.26 if idx == 1 else 0.0)
            add_box(f"SeatBase_{idx}", 0.44, 0.42, 0.10, loc=(0.0, ys, zf + 0.16), mat=mat_seat, parent=parent, bevel=0.02)
            add_box(f"SeatBack_{idx}", 0.44, 0.09, 0.56, loc=(0.0, ys - 0.18, zf + 0.48), rot=(0.14, 0, 0), mat=mat_seat, parent=parent, bevel=0.02)
            add_box(f"SeatArmorL_{idx}", 0.04, 0.36, 0.48, loc=(-0.24, ys - 0.04, zf + 0.42), mat=mat_armor, parent=parent)
            add_box(f"SeatArmorR_{idx}", 0.04, 0.36, 0.48, loc=(0.24, ys - 0.04, zf + 0.42), mat=mat_armor, parent=parent)
            # Side avionics consoles
            add_box(f"SideConsL_{idx}", 0.14, 0.68, 0.22, loc=(-half_w * 0.72, ys + 0.12, zf + 0.24), mat=mat_armor, parent=parent)
            add_box(f"SideConsR_{idx}", 0.14, 0.68, 0.22, loc=(half_w * 0.72, ys + 0.12, zf + 0.24), mat=mat_armor, parent=parent)
    else:
        xs = (-half_w * 0.46, half_w * 0.46)
        for idx, xs_i in enumerate(xs):
            add_box(f"SeatBase_{idx}", 0.40, 0.42, 0.09, loc=(xs_i, y_seat, z_floor + 0.16), mat=mat_seat, parent=parent, bevel=0.02)
            add_box(f"SeatBack_{idx}", 0.40, 0.09, 0.52, loc=(xs_i, y_seat - 0.18, z_floor + 0.44), rot=(0.14, 0, 0), mat=mat_seat, parent=parent, bevel=0.02)
            add_box(f"SeatHead_{idx}", 0.24, 0.08, 0.16, loc=(xs_i, y_seat - 0.22, z_floor + 0.76), mat=mat_seat, parent=parent, bevel=0.02)
        add_box("CenterPedestal", 0.18, 0.65, 0.36, loc=(0.0, y_seat + 0.32, z_floor + 0.22), mat=mat_armor, parent=parent)


def build_rotor_blade_mesh(
    name: str,
    r0: float,
    r1: float,
    chord: float,
    thickness: float = 0.12,
    twist: float = -0.12,
    tip_color=(0.86, 0.86, 0.84),
    stripe_color=(0.80, 0.12, 0.10),
    base_color=(0.14, 0.15, 0.16),
    sweep_tip: bool = False,
):
    """Builds a NACA-0012 twisted rotor blade extending along +X from r0 to r1 with painted tips."""
    bm = bmesh.new()
    n_span = 22
    n_prof = 16
    mat_base = make_mat(name + "_Base", color=base_color, roughness=0.38, metallic=0.22)
    mat_tip = make_mat(name + "_Tip", color=tip_color, roughness=0.32, metallic=0.10)
    mat_str = make_mat(name + "_Stripe", color=stripe_color, roughness=0.32, metallic=0.10)

    def naca(x):
        return 5.0 * thickness * (0.2969 * math.sqrt(max(x, 0.0)) - 0.1260 * x - 0.3516 * x**2 + 0.2843 * x**3 - 0.1015 * x**4)

    rings = []
    for i in range(n_span + 1):
        s = i / n_span
        r = r0 + (r1 - r0) * s
        ch = chord * (0.72 if (sweep_tip and s > 0.92) else 1.0)
        y_sweep = -0.18 * chord * max(0.0, (s - 0.88) / 0.12) if sweep_tip else 0.0
        tw = twist * (s - 0.7)
        ct = math.cos(tw)
        st = math.sin(tw)
        ring = []
        for j in range(n_prof):
            ph = j / n_prof * 2.0 * math.pi
            xc = 0.5 * (1.0 + math.cos(ph))
            zz = math.copysign(naca(xc) * ch, math.sin(ph))
            yy = (0.25 - xc) * ch
            ry = yy * ct - zz * st + y_sweep
            rz = yy * st + zz * ct
            ring.append(bm.verts.new(Vector((r, ry, rz))))
        rings.append((s, ring))

    for i in range(n_span):
        s_mid = 0.5 * (rings[i][0] + rings[i + 1][0])
        m_idx = 0
        if s_mid > 0.94:
            m_idx = 2
        elif s_mid > 0.89:
            m_idx = 1
        r_a = rings[i][1]
        r_b = rings[i + 1][1]
        for j in range(n_prof):
            jn = (j + 1) % n_prof
            f = bm.faces.new((r_a[j], r_a[jn], r_b[jn], r_b[j]))
            f.material_index = m_idx

    bm.faces.new(list(reversed(rings[0][1]))).material_index = 0
    bm.faces.new(rings[-1][1]).material_index = 2
    return bm, [mat_base, mat_tip, mat_str]


def build_main_rotor(
    hub_loc,
    n_blades: int,
    radius: float,
    chord: float,
    hub_r: float = 0.22,
    mast_h: float = 0.55,
    mat_metal=None,
    mat_dark=None,
    blade_color=(0.14, 0.15, 0.16),
    tip_color=(0.88, 0.88, 0.86),
    stripe_color=(0.78, 0.12, 0.10),
    sweep_tip: bool = False,
    longbow_radar: bool = False,
    beanie_color=None,
):
    """Creates MainRotorHub empty + detailed mechanical rotor head: mast boot, dual swashplate,
    scissor drive links, pitch rods, elastomeric grips, lead-lag dampers, and N blades."""
    if mat_metal is None:
        mat_metal = make_mat("RotorSteel", color=(0.46, 0.49, 0.53), roughness=0.38, metallic=0.84)
    if mat_dark is None:
        mat_dark = make_mat("RotorDark", color=(0.13, 0.14, 0.15), roughness=0.52, metallic=0.45)

    # Static mast, lower transmission collar & stationary/rotating swashplates
    mast_z = hub_loc[2] - mast_h * 0.5
    add_cylinder("MainMast", hub_r * 0.34, hub_r * 0.40, mast_h, 20, loc=(hub_loc[0], hub_loc[1], mast_z), mat=mat_metal)
    add_cylinder("MastCollar", hub_r * 0.68, hub_r * 0.85, mast_h * 0.24, 18, loc=(hub_loc[0], hub_loc[1], hub_loc[2] - mast_h * 0.86), mat=mat_dark)
    sw_z = hub_loc[2] - mast_h * 0.44
    add_cylinder("SwashStat", hub_r * 0.94, hub_r * 0.98, 0.045, 24, loc=(hub_loc[0], hub_loc[1], sw_z - 0.03), mat=mat_dark)
    add_cylinder("SwashRot", hub_r * 0.90, hub_r * 0.94, 0.045, 24, loc=(hub_loc[0], hub_loc[1], sw_z + 0.025), mat=mat_metal)
    # Control actuator rods into stationary swashplate
    for k in range(3):
        a = k * 2.0 * math.pi / 3.0 + 0.3
        ax = hub_loc[0] + math.cos(a) * hub_r * 0.82
        ay = hub_loc[1] + math.sin(a) * hub_r * 0.82
        add_cylinder(f"SwashAct_{k}", 0.018, 0.022, mast_h * 0.45, 8, loc=(ax, ay, sw_z - mast_h * 0.25), mat=mat_metal)

    hub = make_empty("MainRotorHub", loc=hub_loc)
    add_cylinder("HubCore", hub_r * 0.86, hub_r * 0.96, 0.20, 20, loc=(0, 0, 0), mat=mat_metal, parent=hub)
    add_cylinder("HubFlange", hub_r * 1.05, hub_r * 1.05, 0.055, 20, loc=(0, 0, 0.08), mat=mat_dark, parent=hub)

    if beanie_color is not None:
        mat_cap = make_mat("RotorBeanie", color=beanie_color, roughness=0.25, metallic=0.25, coat=0.5)
        add_cylinder("HubBeanie", hub_r * 0.65, hub_r * 1.02, 0.18, 22, loc=(0, 0, 0.16), mat=mat_cap, parent=hub)
    else:
        add_cylinder("HubCap", hub_r * 0.55, hub_r * 0.86, 0.12, 18, loc=(0, 0, 0.14), mat=mat_dark, parent=hub)

    # Dual rotating scissor links from hub down to swashplate
    for sd in (-1.0, 1.0):
        knee = (sd * hub_r * 1.12, 0.0, -mast_h * 0.22)
        add_tube(f"RotScisU_{sd}", [(sd * hub_r * 0.72, 0.0, -0.04), knee], 0.016, 6, mat=mat_metal, parent=hub)
        add_tube(f"RotScisL_{sd}", [knee, (sd * hub_r * 0.86, 0.0, -mast_h * 0.40)], 0.016, 6, mat=mat_metal, parent=hub)

    if longbow_radar:
        # Authentic AN/APG-78 Longbow mast-mounted cheese-wheel radome with recessed equatorial sensor band
        mat_rad = make_mat("LongbowRadome", color=(0.27, 0.30, 0.24), roughness=0.58, metallic=0.14)
        mat_band_r = make_mat("LongbowBand", color=(0.15, 0.16, 0.15), roughness=0.45, metallic=0.35)
        add_cylinder("LongbowCollar", 0.16, 0.22, 0.14, 16, loc=(0, 0, 0.22), mat=mat_dark, parent=hub)
        add_cylinder("LongbowMast", 0.12, 0.13, 0.42, 16, loc=(0, 0, 0.42), mat=mat_dark, parent=hub)
        add_cylinder("LongbowDrumBot", 0.62, 0.56, 0.14, 24, loc=(0, 0, 0.62), mat=mat_rad, parent=hub)
        add_cylinder("LongbowDrumMid", 0.64, 0.64, 0.14, 24, loc=(0, 0, 0.75), mat=mat_band_r, parent=hub)
        add_cylinder("LongbowDrumTop", 0.54, 0.62, 0.14, 24, loc=(0, 0, 0.88), mat=mat_rad, parent=hub)
        add_cylinder("LongbowCap", 0.36, 0.54, 0.07, 24, loc=(0, 0, 0.98), mat=mat_rad, parent=hub)

    r_root = hub_r * 1.55
    for k in range(n_blades):
        az = k * (2.0 * math.pi / n_blades)
        b_arm = make_empty(f"BladeArm_{k}", rot=(0, 0, az), parent=hub)
        # Blade root yoke, elastomeric hinge block, pitch horn & hydraulic lead-lag damper
        add_box(f"BladeYoke_{k}", r_root * 0.78, chord * 0.44, 0.095, loc=(r_root * 0.48, 0, 0), mat=mat_dark, parent=b_arm, bevel=0.01)
        add_box(f"BladeGrip_{k}", r_root * 0.42, chord * 0.58, 0.072, loc=(r_root * 0.86, 0, 0), mat=mat_metal, parent=b_arm, bevel=0.008)
        # Blade root clamp bolts
        for bx in (0.76, 0.94):
            add_cylinder(f"Bolt_{k}_{bx:.2f}", 0.018, 0.018, 0.095, 8, loc=(r_root * bx, 0, 0), mat=mat_dark, parent=b_arm)
        # Pitch horn & push-pull pitch link down to rotating swashplate
        add_box(f"PitchHorn_{k}", 0.07, chord * 0.42, 0.04, loc=(hub_r * 0.92, -chord * 0.24, -0.02), mat=mat_metal, parent=b_arm)
        add_cylinder(f"PitchLink_{k}", 0.014, 0.014, mast_h * 0.44, 8, loc=(hub_r * 0.88, -chord * 0.38, -mast_h * 0.21), mat=mat_metal, parent=b_arm)
        # Lead-lag damper cylinder (for 4- and 5-blade articulated heads)
        if n_blades >= 4:
            add_cylinder(f"Damper_{k}", 0.032, 0.032, hub_r * 0.75, 10, loc=(hub_r * 0.85, chord * 0.26, 0.04), rot=(0, math.pi / 2, 0.35), mat=mat_dark, parent=b_arm)
        bm, mats = build_rotor_blade_mesh(
            f"MainBlade_{k}", r_root, radius, chord,
            base_color=blade_color, tip_color=tip_color, stripe_color=stripe_color, sweep_tip=sweep_tip
        )
        add_mesh_object(f"MainBlade_{k}", bm, mat=mats, parent=b_arm, smooth=True, split_angle=40.0)
    return hub


def build_tail_rotor(
    hub_loc,
    n_blades: int,
    radius: float,
    chord: float,
    x_scissor: bool = False,
    fenestron: bool = False,
    mat_metal=None,
    mat_dark=None,
    blade_color=(0.16, 0.17, 0.18),
    stripe_color=(0.82, 0.14, 0.10),
):
    """Creates TailRotorHub empty + 90-deg gearbox fairing, pitch spider, blade grips, and blades."""
    if mat_metal is None:
        mat_metal = make_mat("TRSteel", color=(0.48, 0.50, 0.54), roughness=0.38, metallic=0.82)
    if mat_dark is None:
        mat_dark = make_mat("TRDark", color=(0.13, 0.14, 0.15), roughness=0.52, metallic=0.45)

    # Static 90-degree tail gearbox housing mounted on fin side
    if not fenestron:
        side = -1.0 if hub_loc[0] < 0 else 1.0
        add_cylinder("TRGearbox", 0.13, 0.15, abs(hub_loc[0]) * 1.15, 14, loc=(hub_loc[0] * 0.48, hub_loc[1], hub_loc[2]), rot=(0, math.pi / 2, 0), mat=mat_dark)
        add_cylinder("TRShaft", 0.045, 0.045, abs(hub_loc[0]) * 0.6, 12, loc=(hub_loc[0] * 0.85, hub_loc[1], hub_loc[2]), rot=(0, math.pi / 2, 0), mat=mat_metal)

    hub = make_empty("TailRotorHub", loc=hub_loc)
    add_cylinder("TRCore", 0.085 if not fenestron else 0.14, 0.095 if not fenestron else 0.14, 0.16, 16, rot=(0, math.pi / 2, 0), mat=mat_metal, parent=hub)
    if not fenestron:
        side = -1.0 if hub_loc[0] < 0 else 1.0
        add_cylinder("TRPitchSpider", 0.045, 0.065, 0.14, 12, loc=(side * 0.10, 0, 0), rot=(0, math.pi / 2, 0), mat=mat_dark, parent=hub)

    if x_scissor and n_blades == 4:
        angles = [(0.0, -0.052), (math.pi, -0.052), (math.radians(55.0), 0.052), (math.radians(235.0), 0.052)]
    elif fenestron:
        angles = [(k * 2.0 * math.pi / n_blades + 0.09 * math.sin(2 * k), 0.0) for k in range(n_blades)]
    else:
        angles = [(k * 2.0 * math.pi / n_blades, 0.0) for k in range(n_blades)]

    for k, (ang, x_off) in enumerate(angles):
        r0 = 0.11 if not fenestron else 0.14
        if not fenestron:
            add_box(f"TRGrip_{k}", 0.045, chord * 0.52, r0 * 1.4, loc=(x_off, 0, 0), rot=(ang, 0, 0), mat=mat_dark, parent=hub)
        bm, mats = build_rotor_blade_mesh(
            f"TailBlade_{k}", r0, radius, chord,
            thickness=0.11, twist=-0.08,
            base_color=blade_color, tip_color=(0.90, 0.90, 0.88), stripe_color=stripe_color,
        )
        add_mesh_object(f"TailBlade_{k}", bm, mat=mats, parent=hub, smooth=True, split_angle=40.0, loc=(x_off, 0, 0), rot=(ang, -math.pi / 2, 0))
    return hub


def build_skids(
    half_track: float,
    y_front: float,
    y_rear: float,
    skid_r: float,
    strut_top_z: float,
    y_strut_f: float,
    y_strut_r: float,
    top_half_w: float,
    mat_skid=None,
    mat_step=None,
    bear_paws: bool = False,
):
    """Builds detailed tubular landing skids with wear shoes, fairing cuffs, cross-tubes, steps, and optional bear-paws."""
    if mat_skid is None:
        mat_skid = make_mat("SkidMetal", color=(0.24, 0.26, 0.29), roughness=0.40, metallic=0.74)
    if mat_step is None:
        mat_step = make_mat("SkidStep", color=(0.11, 0.12, 0.13), roughness=0.85, metallic=0.20)
    gear = make_empty("LandingGear")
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
        add_tube(f"SkidTube_{'R' if s > 0 else 'L'}", pts, skid_r, 12, mat=mat_skid, parent=gear)
        # Heavy skid wear shoes under front & rear contact points
        for ys in (y_strut_f, y_strut_r):
            add_box(f"SkidShoe_{s}_{ys:.1f}", skid_r * 2.1, 0.28, skid_r * 0.45, loc=(x, ys, skid_r * 0.25), mat=mat_step, parent=gear)
            add_cylinder(f"SkidSaddle_{s}_{ys:.1f}", skid_r * 1.35, skid_r * 1.35, 0.14, 12, loc=(x, ys, skid_r * 1.05), rot=(math.pi / 2, 0, 0), mat=mat_step, parent=gear)
        # Boarding step with support brackets
        add_box(f"SkidStep_{'R' if s > 0 else 'L'}", 0.13, 0.58, 0.022, loc=(x - s * 0.03, y_strut_f + 0.18, strut_top_z * 0.48), mat=mat_step, parent=gear)
        if bear_paws:
            add_box(f"BearPaw_{'R' if s > 0 else 'L'}", 0.34, 0.48, 0.025, loc=(x, y_rear + 0.28, 0.015), mat=mat_step, parent=gear, bevel=0.008)
    for tag, ys in (("F", y_strut_f), ("R", y_strut_r)):
        pts = [
            (-half_track, ys, skid_r + 0.01),
            (-half_track * 0.94, ys, strut_top_z * 0.54),
            (-top_half_w, ys, strut_top_z),
            (top_half_w, ys, strut_top_z),
            (half_track * 0.94, ys, strut_top_z * 0.54),
            (half_track, ys, skid_r + 0.01),
        ]
        add_tube(f"CrossTube_{tag}", pts, skid_r * 0.92, 12, mat=mat_skid, parent=gear)
        # Aerodynamic strut cuff fairings where cross-tubes enter lower fuselage
        for s in (-1.0, 1.0):
            add_box(f"StrutCuff_{tag}_{s}", 0.14, 0.22, 0.12, loc=(s * (top_half_w + 0.08), ys, strut_top_z - 0.06), mat=mat_step, parent=gear, bevel=0.015)
    return gear


def build_wheel(name, radius, width, loc, mat_tire=None, mat_rim=None, parent=None):
    """Builds a realistic aircraft tire with beveled sidewalls, recessed metallic rim, brake hub, and lug ring."""
    if mat_tire is None:
        mat_tire = make_mat("TireRubber", color=(0.085, 0.09, 0.095), roughness=0.90, metallic=0.04)
    if mat_rim is None:
        mat_rim = make_mat("WheelRim", color=(0.50, 0.52, 0.54), roughness=0.36, metallic=0.78)
    mat_hub = make_mat(name + "_HubDark", color=(0.14, 0.15, 0.16), roughness=0.50, metallic=0.65)
    g = make_empty(name, loc=loc, parent=parent)
    # Tread center + beveled shoulders for authentic fat aircraft tire profile
    add_cylinder(name + "_Tread", radius, radius, width * 0.62, 24, rot=(0, math.pi / 2, 0), mat=mat_tire, parent=g, split_angle=45.0)
    for sd in (-1.0, 1.0):
        add_cylinder(name + f"_Side_{sd}", radius * 0.88, radius, width * 0.20, 24, loc=(sd * width * 0.40, 0, 0), rot=(0, sd * math.pi / 2, 0), mat=mat_tire, parent=g, split_angle=45.0)
    add_cylinder(name + "_Rim", radius * 0.56, radius * 0.56, width * 0.96, 18, rot=(0, math.pi / 2, 0), mat=mat_rim, parent=g)
    add_cylinder(name + "_Hub", radius * 0.28, radius * 0.28, width * 1.10, 14, rot=(0, math.pi / 2, 0), mat=mat_hub, parent=g)
    return g


# ---------------------------------------------------------------------------
# DETAILED MILITARY ORDNANCE PODS & MISSILES
# ---------------------------------------------------------------------------

def build_hydra_pod(name, loc, mat_pod, mat_dark, mat_steel=None, parent=None):
    """Detailed M261 19-tube 70mm Hydra rocket pod with visible recessed tubes, warheads, and lug bands."""
    if mat_steel is None:
        mat_steel = make_mat(name + "_Stl", color=(0.48, 0.50, 0.52), roughness=0.40, metallic=0.80)
    g = make_empty(name, loc=loc, parent=parent)
    add_cylinder(name + "_Body", 0.205, 0.205, 1.62, 20, rot=(math.pi / 2, 0, 0), mat=mat_pod, parent=g)
    # Reinforced twin mounting clamp bands & nose/tail rings
    for yb in (-0.45, 0.45):
        add_cylinder(name + f"_Band_{yb:.2f}", 0.214, 0.214, 0.08, 20, loc=(0, yb, 0), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=g)
    add_cylinder(name + "_CollarF", 0.212, 0.212, 0.06, 20, loc=(0, 0.79, 0), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=g)
    add_cylinder(name + "_FaceF", 0.195, 0.195, 0.04, 18, loc=(0, 0.80, 0), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=g)
    add_cylinder(name + "_FaceR", 0.195, 0.195, 0.04, 18, loc=(0, -0.81, 0), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=g)
    # Visible 7-cluster + outer ring of 70mm rocket launch tubes / warhead noses
    add_cylinder(name + "_RktC", 0.032, 0.032, 0.08, 8, loc=(0, 0.83, 0), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=g)
    for k in range(6):
        a = k * math.pi / 3.0
        add_cylinder(name + f"_RktIn_{k}", 0.030, 0.030, 0.08, 8, loc=(math.cos(a) * 0.075, 0.83, math.sin(a) * 0.075), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=g)
    for k in range(12):
        a = k * math.pi / 6.0
        add_cylinder(name + f"_RktOut_{k}", 0.028, 0.028, 0.07, 8, loc=(math.cos(a) * 0.145, 0.825, math.sin(a) * 0.145), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=g)
    return g


def build_hellfire_rack(name, loc, mat_rack, mat_missile, mat_band, mat_lens=None, parent=None):
    """Detailed M299 4-rail AGM-114 Hellfire launcher with sway braces, seeker domes, bands, and cruciform fins."""
    if mat_lens is None:
        mat_lens = make_mat(name + "_Seeker", color=(0.08, 0.18, 0.22), roughness=0.05, metallic=0.88)
    g = make_empty(name, loc=loc, parent=parent)
    add_box(name + "_Core", 0.28, 0.92, 0.26, loc=(0, 0, 0), mat=mat_rack, parent=g, bevel=0.015)
    # Upper & lower horizontal crossbars
    for dz in (-0.11, 0.11):
        add_box(name + f"_Arm_{dz:.2f}", 0.48, 0.14, 0.045, loc=(0, 0.25, dz), mat=mat_rack, parent=g)
        add_box(name + f"_ArmR_{dz:.2f}", 0.48, 0.14, 0.045, loc=(0, -0.25, dz), mat=mat_rack, parent=g)
    for dx in (-0.23, 0.23):
        for dz in (-0.12, 0.12):
            tag = f"{name}_{dx:.2f}_{dz:.2f}"
            add_cylinder(tag + "_Body", 0.078, 0.078, 1.54, 14, loc=(dx, 0.02, dz), rot=(math.pi / 2, 0, 0), mat=mat_missile, parent=g)
            add_sphere(tag + "_Seeker", 0.077, 12, 8, scale=(1, 1.35, 1), loc=(dx, 0.80, dz), mat=mat_lens, parent=g)
            add_cylinder(tag + "_Band", 0.081, 0.081, 0.075, 12, loc=(dx, 0.56, dz), rot=(math.pi / 2, 0, 0), mat=mat_band, parent=g)
            # Cruciform rear steering fins + forward strakes
            add_box(tag + "_FinV", 0.012, 0.28, 0.34, loc=(dx, -0.58, dz), mat=mat_missile, parent=g)
            add_box(tag + "_FinH", 0.34, 0.28, 0.012, loc=(dx, -0.58, dz), mat=mat_missile, parent=g)
            add_box(tag + "_StrakeV", 0.010, 0.16, 0.20, loc=(dx, 0.42, dz), mat=mat_missile, parent=g)
            add_box(tag + "_StrakeH", 0.20, 0.16, 0.010, loc=(dx, 0.42, dz), mat=mat_missile, parent=g)
    return g


def build_b8v20_pod(name, loc, mat_body, mat_dark, mat_steel=None, parent=None):
    """Detailed Soviet B-8V20 20-tube 80mm rocket pod with stepped conical nose shroud and visible launch tubes."""
    if mat_steel is None:
        mat_steel = make_mat(name + "_Stl", color=(0.52, 0.54, 0.56), roughness=0.38, metallic=0.82)
    g = make_empty(name, loc=loc, parent=parent)
    add_cylinder(name + "_Cyl", 0.235, 0.235, 1.82, 20, rot=(math.pi / 2, 0, 0), mat=mat_body, parent=g)
    for yb in (-0.52, 0.52):
        add_cylinder(name + f"_Ring_{yb:.2f}", 0.244, 0.244, 0.07, 20, loc=(0, yb, 0), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=g)
    add_cylinder(name + "_ConeF", 0.145, 0.235, 0.34, 20, loc=(0, 1.08, 0), rot=(math.pi / 2, 0, 0), mat=mat_body, parent=g)
    add_cylinder(name + "_FaceF", 0.140, 0.140, 0.04, 16, loc=(0, 1.24, 0), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=g)
    add_cylinder(name + "_ConeR", 0.235, 0.165, 0.26, 20, loc=(0, -1.04, 0), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=g)
    # Visible 80mm rocket launch tubes around forward face
    for k in range(8):
        a = k * math.pi / 4.0
        add_cylinder(name + f"_Tube_{k}", 0.028, 0.028, 0.08, 8, loc=(math.cos(a) * 0.095, 1.25, math.sin(a) * 0.095), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=g)
    return g


def build_atgm_pair(name, loc, mat_tube, mat_dark, parent=None):
    """Detailed dual 9M114 Shturm / 9M120 Ataka ATGM launch tubes with ribbed end collars & rail."""
    g = make_empty(name, loc=loc, parent=parent)
    add_box(name + "_Rack", 0.36, 0.92, 0.065, loc=(0, 0, 0.055), mat=mat_dark, parent=g)
    for dx in (-0.115, 0.115):
        add_cylinder(name + f"_Tube_{dx}", 0.074, 0.074, 1.88, 14, loc=(dx, 0, -0.05), rot=(math.pi / 2, 0, 0), mat=mat_tube, parent=g)
        for yb in (-0.65, 0.0, 0.65):
            add_cylinder(name + f"_Band_{dx}_{yb:.1f}", 0.081, 0.081, 0.06, 14, loc=(dx, yb, -0.05), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=g)
        add_cylinder(name + f"_CapF_{dx}", 0.078, 0.078, 0.07, 14, loc=(dx, 0.96, -0.05), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=g)
        add_cylinder(name + f"_CapR_{dx}", 0.078, 0.078, 0.07, 14, loc=(dx, -0.96, -0.05), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=g)
    return g


# ---------------------------------------------------------------------------
# HIGH-RESOLUTION 2048x1024 PBR LIVERIES + TANGENT-SPACE PANEL/RIVET NORMALS
# ---------------------------------------------------------------------------

def _height_to_normal(height: np.ndarray, strength: float = 2.0) -> np.ndarray:
    """Converts a 2D height map (0..1) into an RGBA tangent-space normal map."""
    gx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * strength
    gy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * strength
    nx = -gx
    ny = gy
    nz = np.ones_like(height)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    nrm = np.ones((height.shape[0], height.shape[1], 4), dtype=np.float32)
    nrm[:, :, 0] = nx * inv * 0.5 + 0.5
    nrm[:, :, 1] = ny * inv * 0.5 + 0.5
    nrm[:, :, 2] = nz * inv * 0.5 + 0.5
    return nrm


def paint_camo_livery(
    w: int = 2048,
    h: int = 1024,
    base_rgb=(0.28, 0.32, 0.24),
    patch_rgb=(0.24, 0.27, 0.20),
    belly_rgb=(0.45, 0.53, 0.56),
    seed: int = 42,
    panel_lines: bool = True,
    return_normal: bool = False,
):
    """Generates a crisp 2048x1024 weathered military livery with per-panel tonal variation,
    recessed panel seams, rivet rows, access hatches, exhaust soot, and optional normal map."""
    rng = np.random.default_rng(seed)
    img = np.ones((h, w, 4), dtype=np.float32)
    height = np.full((h, w), 0.5, dtype=np.float32)
    for c in range(3):
        img[:, :, c] = base_rgb[c]

    yy, xx = np.mgrid[0:h, 0:w]
    v = yy / float(h)
    u = xx / float(w)

    if belly_rgb is not None:
        belly_mask = np.clip(1.0 - np.abs(v - 0.75) / 0.17, 0.0, 1.0)
        belly_mask = belly_mask * belly_mask * (3.0 - 2.0 * belly_mask)
        for c in range(3):
            img[:, :, c] = img[:, :, c] * (1.0 - belly_mask) + belly_rgb[c] * belly_mask

    if patch_rgb is not None:
        for _ in range(44):
            cx = rng.uniform(0, w)
            cy = rng.uniform(0, h)
            rx = rng.uniform(w * 0.05, w * 0.15)
            ry = rng.uniform(h * 0.06, h * 0.19)
            dist = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2
            m = np.clip(1.0 - dist, 0.0, 1.0)
            m = np.where(m > 0.25, 0.88, 0.0)
            if belly_rgb is not None:
                m *= (1.0 - belly_mask)
            for c in range(3):
                img[:, :, c] = img[:, :, c] * (1.0 - m) + patch_rgb[c] * m

    if panel_lines:
        cols = 18
        rows = 12
        pw = w // cols
        ph = h // rows
        # Subtle per-sheet metal tonal variation so armor/skin plates read as individual panels
        for r in range(rows):
            for c_i in range(cols):
                tint = rng.uniform(0.95, 1.05)
                img[r * ph:(r + 1) * ph, c_i * pw:(c_i + 1) * pw, :3] *= tint
        # Crisp dark panel seams + recessed height grooves + rivet rows
        for px in range(0, w, pw):
            img[:, px:px + 3, :3] *= 0.74
            height[:, px:px + 3] = 0.22
            # Rivet dots beside vertical seams
            if px + 8 < w:
                for ry in range(8, h, 18):
                    img[ry:ry + 2, px + 6:px + 8, :3] *= 0.84
                    height[ry:ry + 2, px + 6:px + 8] = 0.68
        for py in range(0, h, ph):
            img[py:py + 2, :, :3] *= 0.76
            height[py:py + 2, :] = 0.24
            if py + 7 < h:
                for rx in range(10, w, 20):
                    img[py + 5:py + 7, rx:rx + 2, :3] *= 0.84
                    height[py + 5:py + 7, rx:rx + 2] = 0.68
        # Service hatches & fastener plates
        for _ in range(16):
            hx = int(rng.integers(w // 8, w - w // 8))
            hy = int(rng.integers(h // 8, h - h // 8))
            hw = int(rng.integers(24, 68))
            hh = int(rng.integers(18, 46))
            img[hy:hy + hh, hx:hx + hw, :3] *= rng.uniform(0.90, 1.08)
            img[hy:hy + 2, hx:hx + hw, :3] *= 0.68
            img[hy + hh - 2:hy + hh, hx:hx + hw, :3] *= 0.68
            img[hy:hy + hh, hx:hx + 2, :3] *= 0.68
            img[hy:hy + hh, hx + hw - 2:hx + hw, :3] *= 0.68
            height[hy:hy + 2, hx:hx + hw] = 0.18
            height[hy + hh - 2:hy + hh, hx:hx + hw] = 0.18
            height[hy:hy + hh, hx:hx + 2] = 0.18
            height[hy:hy + hh, hx + hw - 2:hx + hw] = 0.18

    # Exhaust soot along upper mid-fuselage
    soot = np.exp(-((u - 0.48) / 0.13) ** 2) * np.exp(-((v - 0.22) / 0.11) ** 2) * 0.26
    img[:, :, :3] *= (1.0 - soot[:, :, None])
    img = np.clip(img, 0.0, 1.0)
    if return_normal:
        return img, _height_to_normal(height, strength=2.6)
    return img


def paint_civil_livery(
    w: int = 2048,
    h: int = 1024,
    base_rgb=(0.93, 0.93, 0.91),
    stripe1_rgb=(0.11, 0.20, 0.42),
    stripe2_rgb=(0.74, 0.11, 0.12),
    belly_rgb=(0.14, 0.18, 0.26),
    return_normal: bool = False,
):
    """Generates a crisp 2048x1024 glossy civil helicopter livery with cheat-lines, belly tone, panel seams & rivets."""
    img = np.ones((h, w, 4), dtype=np.float32)
    height = np.full((h, w), 0.5, dtype=np.float32)
    for c in range(3):
        img[:, :, c] = base_rgb[c]
    yy, xx = np.mgrid[0:h, 0:w]
    v = yy / float(h)
    for vc in (0.93, 0.57):
        s1 = (np.abs(v - vc) < 0.032)
        s2 = (np.abs(v - (vc - 0.044)) < 0.011)
        for c in range(3):
            img[:, :, c] = np.where(s1, stripe1_rgb[c], img[:, :, c])
            img[:, :, c] = np.where(s2, stripe2_rgb[c], img[:, :, c])
    if belly_rgb is not None:
        bm = (v > 0.66) & (v < 0.84)
        for c in range(3):
            img[:, :, c] = np.where(bm, belly_rgb[c], img[:, :, c])
    pw = w // 16
    ph = h // 10
    for px in range(0, w, pw):
        img[:, px:px + 2, :3] *= 0.86
        height[:, px:px + 2] = 0.28
    for py in range(0, h, ph):
        img[py:py + 1, :, :3] *= 0.90
        height[py:py + 1, :] = 0.34
    img = np.clip(img, 0.0, 1.0)
    if return_normal:
        return img, _height_to_normal(height, strength=1.8)
    return img


def export_glb(filepath: str) -> None:
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=filepath,
        export_format='GLB',
        export_yup=True,
        export_apply=True,
        export_texcoords=True,
        export_normals=True,
        export_materials='EXPORT',
        export_image_format='AUTO',
        export_extras=False,
    )
    size_kb = os.path.getsize(filepath) / 1024.0
    print(f"[heli_lib] Exported {filepath} ({size_kb:.1f} KB)")
