"""Shared Blender 4.2 LTS helicopter modeling & PBR livery toolkit.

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
        mat.blend_method = 'BLEND' if hasattr(mat, 'blend_method') else 'HASHED'
    if emission is not None and emission_strength > 0.0:
        bsdf.inputs["Emission Color"].default_value = (emission[0], emission[1], emission[2], 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def make_textured_mat(
    name: str,
    rgba_np: np.ndarray,
    roughness=0.32,
    metallic=0.08,
    coat=0.45,
    coat_rough=0.06,
):
    """Creates a PBR material backed by an in-memory packed PNG image (H x W x 4 float32 0..1)."""
    h, w, _ = rgba_np.shape
    img = bpy.data.images.new(name + "_img", width=w, height=h, alpha=True)
    # Blender expects bottom-up RGBA flat float array
    flipped = np.flipud(rgba_np).astype(np.float32)
    img.pixels.foreach_set(flipped.ravel())
    img.pack()

    mat = make_mat(name, roughness=roughness, metallic=metallic, coat=coat, coat_rough=coat_rough)
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def add_mesh_object(name: str, bm: bmesh.types.BMesh, mat=None, parent=None, smooth=True, loc=(0, 0, 0), rot=(0, 0, 0)):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    if smooth:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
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


def _cr_interp(stations, y: float, col: int) -> float:
    """Catmull-Rom / cubic Hermite interpolation of station parameter along fuselage Y (nose +Y to tail -Y)."""
    # Stations must be sorted descending or ascending in Y; normalize to ascending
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
):
    """Builds a smooth superellipse loft along Y.
    Each station: [y, half_width, z_top, z_bottom] (optionally 5th: x_center_offset).
    If glass_fn(y, theta, pt) returns True, those faces are assigned to a separate CanopyGlass mesh
    so Godot renders crisp translucent windows with zero Z-fighting!
    """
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
        # cosine spacing gives finer resolution at nose & tail tips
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

    body_obj = add_mesh_object(name, bm_body, mat=mat_body, parent=parent, smooth=True)
    glass_obj = None
    if bm_glass is not None and len(bm_glass.faces) > 0:
        bmesh.ops.remove_doubles(bm_glass, verts=bm_glass.verts, dist=0.0005)
        glass_obj = add_mesh_object(name + "_CanopyGlass", bm_glass, mat=mat_glass, parent=parent, smooth=True)
    elif bm_glass is not None:
        bm_glass.free()
    return body_obj, glass_obj


def add_cabin_interior(y_seat: float, z_floor: float, half_w: float, tandem: bool = False, parent=None):
    """Adds opaque cabin floor, rear bulkhead, and sculpted leather/armored seats so windows never look hollow."""
    mat_floor = make_mat("CabinFloor", color=(0.11, 0.12, 0.13), roughness=0.88, metallic=0.15)
    mat_seat = make_mat("CabinSeat", color=(0.18, 0.15, 0.13), roughness=0.65, metallic=0.08)
    mat_bulk = make_mat("CabinBulkhead", color=(0.24, 0.25, 0.27), roughness=0.82, metallic=0.18)
    add_box("InteriorFloor", half_w * 1.65, 1.45, 0.06, loc=(0.0, y_seat + 0.15, z_floor), mat=mat_floor, parent=parent)
    add_box("InteriorBulkhead", half_w * 1.65, 0.08, 0.92, loc=(0.0, y_seat - 0.52, z_floor + 0.48), mat=mat_bulk, parent=parent)
    if tandem:
        for idx, ys in enumerate((y_seat, y_seat + 1.45)):
            zf = z_floor - (0.28 if idx == 1 else 0.0)
            add_box(f"SeatBase_{idx}", 0.44, 0.42, 0.10, loc=(0.0, ys, zf + 0.18), mat=mat_seat, parent=parent, bevel=0.02)
            add_box(f"SeatBack_{idx}", 0.44, 0.10, 0.62, loc=(0.0, ys - 0.18, zf + 0.52), rot=(0.14, 0, 0), mat=mat_seat, parent=parent, bevel=0.02)
    else:
        xs = (-half_w * 0.46, half_w * 0.46)
        for idx, xs_i in enumerate(xs):
            add_box(f"SeatBase_{idx}", 0.40, 0.42, 0.09, loc=(xs_i, y_seat, z_floor + 0.18), mat=mat_seat, parent=parent, bevel=0.02)
            add_box(f"SeatBack_{idx}", 0.40, 0.09, 0.58, loc=(xs_i, y_seat - 0.18, z_floor + 0.48), rot=(0.14, 0, 0), mat=mat_seat, parent=parent, bevel=0.02)


def add_cylinder(name, radius_top, radius_bot, length, segs=20, loc=(0, 0, 0), rot=(0, 0, 0), mat=None, parent=None, cap=True):
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=cap,
        cap_tris=False,
        segments=segs,
        radius1=radius_bot,
        radius2=radius_top,
        depth=length,
    )
    return add_mesh_object(name, bm, mat=mat, parent=parent, smooth=True, loc=loc, rot=rot)


def add_box(name, sx, sy, sz, loc=(0, 0, 0), rot=(0, 0, 0), mat=None, parent=None, bevel=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    if bevel > 0.0:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=2, affect='EDGES', clamp_overlap=True)
    return add_mesh_object(name, bm, mat=mat, parent=parent, smooth=(bevel > 0.0), loc=loc, rot=rot)


def add_sphere(name, r, segs=20, rings=12, scale=(1, 1, 1), loc=(0, 0, 0), rot=(0, 0, 0), mat=None, parent=None):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=r)
    if scale != (1, 1, 1):
        bmesh.ops.scale(bm, vec=scale, verts=bm.verts)
    return add_mesh_object(name, bm, mat=mat, parent=parent, smooth=True, loc=loc, rot=rot)


def add_tube(name, points, radius, segs=12, mat=None, parent=None, closed=False):
    """Smooth swept circular tube along 3D points."""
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

    return add_mesh_object(name, bm, mat=mat, parent=parent, smooth=True)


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
    """Builds a clean NACA-00xx symmetric airfoil wing, stabilizer, or vertical fin.
    axis='X' -> thickness along X (vertical fin / endplate, chord along -Y)
    axis='Z' -> thickness along Z (horizontal wing / stabilizer, chord along -Y)
    """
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
            # chord runs aft (-Y) from leading edge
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
    return add_mesh_object(name, bm, mat=mat, parent=parent, smooth=True)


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
    n_span = 20
    n_prof = 16
    mat_base = make_mat(name + "_Base", color=base_color, roughness=0.35, metallic=0.2)
    mat_tip = make_mat(name + "_Tip", color=tip_color, roughness=0.3, metallic=0.1)
    mat_str = make_mat(name + "_Stripe", color=stripe_color, roughness=0.3, metallic=0.1)

    def naca(x):
        return 5.0 * thickness * (0.2969 * math.sqrt(max(x, 0.0)) - 0.1260 * x - 0.3516 * x**2 + 0.2843 * x**3 - 0.1015 * x**4)

    rings = []
    for i in range(n_span + 1):
        s = i / n_span
        r = r0 + (r1 - r0) * s
        ch = chord * (0.72 if (sweep_tip and s > 0.92) else 1.0)
        y_sweep = -0.14 * chord * max(0.0, (s - 0.88) / 0.12) if sweep_tip else 0.0
        tw = twist * (s - 0.7)
        ct = math.cos(tw)
        st = math.sin(tw)
        ring = []
        for j in range(n_prof):
            ph = j / n_prof * 2.0 * math.pi
            xc = 0.5 * (1.0 + math.cos(ph))
            zz = math.copysign(naca(xc) * ch, math.sin(ph))
            yy = (0.25 - xc) * ch  # +Y leading edge
            # twist around X axis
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
):
    """Creates MainRotorHub empty + detailed rotor head, swashplate, cuffs, and N blades."""
    if mat_metal is None:
        mat_metal = make_mat("RotorSteel", color=(0.45, 0.48, 0.52), roughness=0.42, metallic=0.82)
    if mat_dark is None:
        mat_dark = make_mat("RotorDark", color=(0.12, 0.13, 0.14), roughness=0.55, metallic=0.45)

    # Static mast & swashplate below hub
    mast_z = hub_loc[2] - mast_h * 0.5
    add_cylinder("MainMast", hub_r * 0.34, hub_r * 0.42, mast_h, 20, loc=(hub_loc[0], hub_loc[1], mast_z), mat=mat_metal)
    add_cylinder("Swashplate", hub_r * 0.92, hub_r * 0.96, 0.06, 24, loc=(hub_loc[0], hub_loc[1], hub_loc[2] - mast_h * 0.45), mat=mat_dark)

    hub = make_empty("MainRotorHub", loc=hub_loc)
    add_cylinder("HubCore", hub_r * 0.85, hub_r * 0.95, 0.24, 24, loc=(0, 0, 0), mat=mat_metal, parent=hub)
    add_sphere("HubCap", hub_r * 0.80, 20, 10, scale=(1, 1, 0.45), loc=(0, 0, 0.14), mat=mat_dark, parent=hub)

    if longbow_radar:
        # AN/APG-78 Longbow mast-mounted millimeter-wave radome
        mat_rad = make_mat("LongbowRadome", color=(0.24, 0.27, 0.22), roughness=0.58, metallic=0.15)
        add_cylinder("LongbowMast", 0.11, 0.12, 0.58, 16, loc=(0, 0, 0.38), mat=mat_dark, parent=hub)
        add_cylinder("LongbowDrum", 0.58, 0.62, 0.36, 28, loc=(0, 0, 0.72), mat=mat_rad, parent=hub)
        add_sphere("LongbowCapTop", 0.58, 28, 10, scale=(1, 1, 0.26), loc=(0, 0, 0.90), mat=mat_rad, parent=hub)
        add_sphere("LongbowCapBot", 0.62, 28, 10, scale=(1, 1, 0.22), loc=(0, 0, 0.54), mat=mat_rad, parent=hub)

    r_root = hub_r * 1.45
    for k in range(n_blades):
        az = k * (2.0 * math.pi / n_blades)
        b_arm = make_empty(f"BladeArm_{k}", rot=(0, 0, az), parent=hub)
        add_box(f"BladeCuff_{k}", r_root * 0.95, chord * 0.55, 0.08, loc=(r_root * 0.55, 0, 0), mat=mat_metal, parent=b_arm, bevel=0.01)
        add_cylinder(f"PitchLink_{k}", 0.012, 0.012, mast_h * 0.48, 8, loc=(hub_r * 0.75, -chord * 0.32, -mast_h * 0.22), mat=mat_metal, parent=b_arm)
        bm, mats = build_rotor_blade_mesh(
            f"MainBlade_{k}", r_root, radius, chord,
            base_color=blade_color, tip_color=tip_color, stripe_color=stripe_color, sweep_tip=sweep_tip
        )
        add_mesh_object(f"MainBlade_{k}", bm, mat=mats, parent=b_arm, smooth=True)
    return hub


def build_tail_rotor(
    hub_loc,
    n_blades: int,
    radius: float,
    chord: float,
    x_scissor: bool = False,
    fenestron: bool = False,
    mat_metal=None,
    blade_color=(0.16, 0.17, 0.18),
    stripe_color=(0.82, 0.14, 0.10),
):
    """Creates TailRotorHub empty + blades rotating around local X axis (normal to tail fin)."""
    if mat_metal is None:
        mat_metal = make_mat("TRSteel", color=(0.48, 0.50, 0.54), roughness=0.40, metallic=0.80)
    hub = make_empty("TailRotorHub", loc=hub_loc)
    add_cylinder("TRCore", 0.075 if not fenestron else 0.13, 0.085 if not fenestron else 0.13, 0.14, 16, rot=(0, math.pi / 2, 0), mat=mat_metal, parent=hub)

    if x_scissor and n_blades == 4:
        # 55°/125° quiet scissor spacing in two offset axial planes (Mi-35M & AH-64)
        angles = [(0.0, -0.045), (math.pi, -0.045), (math.radians(55.0), 0.045), (math.radians(235.0), 0.045)]
    elif fenestron:
        # Asymmetric phase-modulated 10-blade shrouded fan (H135 Fenestron)
        angles = [(k * 2.0 * math.pi / n_blades + 0.09 * math.sin(2 * k), 0.0) for k in range(n_blades)]
    else:
        angles = [(k * 2.0 * math.pi / n_blades, 0.0) for k in range(n_blades)]

    for k, (ang, x_off) in enumerate(angles):
        bm, mats = build_rotor_blade_mesh(
            f"TailBlade_{k}", 0.09 if not fenestron else 0.13, radius, chord,
            thickness=0.11, twist=-0.08,
            base_color=blade_color, tip_color=(0.90, 0.90, 0.88), stripe_color=stripe_color,
        )
        # Rotate blade from +X onto +Z, then spin by ang around X axis
        b_obj = add_mesh_object(f"TailBlade_{k}", bm, mat=mats, parent=hub, smooth=True, loc=(x_off, 0, 0), rot=(ang, -math.pi / 2, 0))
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
):
    """Builds realistic curved tubular landing skids + swept cross-tubes + boarding steps."""
    if mat_skid is None:
        mat_skid = make_mat("SkidMetal", color=(0.24, 0.26, 0.29), roughness=0.42, metallic=0.72)
    if mat_step is None:
        mat_step = make_mat("SkidStep", color=(0.11, 0.12, 0.13), roughness=0.85, metallic=0.20)
    gear = make_empty("LandingGear")
    for s in (-1.0, 1.0):
        x = s * half_track
        pts = [
            (x, y_rear - 0.15, skid_r + 0.04),
            (x, y_rear, skid_r),
            (x, 0.5 * (y_front + y_rear), skid_r),
            (x, y_front - 0.35, skid_r),
            (x, y_front - 0.08, skid_r + 0.12),
            (x, y_front + 0.12, skid_r + 0.32),
        ]
        add_tube(f"SkidTube_{'R' if s > 0 else 'L'}", pts, skid_r, 12, mat=mat_skid, parent=gear)
        # Step plate
        add_box(f"SkidStep_{'R' if s > 0 else 'L'}", 0.11, 0.45, 0.02, loc=(x - s * 0.04, y_strut_f + 0.2, strut_top_z * 0.45), mat=mat_step, parent=gear)
    for tag, ys in (("F", y_strut_f), ("R", y_strut_r)):
        pts = [
            (-half_track, ys, skid_r + 0.01),
            (-half_track * 0.96, ys, strut_top_z * 0.52),
            (-top_half_w, ys, strut_top_z),
            (top_half_w, ys, strut_top_z),
            (half_track * 0.96, ys, strut_top_z * 0.52),
            (half_track, ys, skid_r + 0.01),
        ]
        add_tube(f"CrossTube_{tag}", pts, skid_r * 0.92, 12, mat=mat_skid, parent=gear)
    return gear


def build_wheel(name, radius, width, loc, mat_tire=None, mat_rim=None, parent=None):
    """Builds a tire + metallic wheel hub centered at loc (axle along X)."""
    if mat_tire is None:
        mat_tire = make_mat("TireRubber", color=(0.08, 0.085, 0.09), roughness=0.90, metallic=0.05)
    if mat_rim is None:
        mat_rim = make_mat("WheelRim", color=(0.56, 0.58, 0.60), roughness=0.35, metallic=0.80)
    g = make_empty(name, loc=loc, parent=parent)
    add_cylinder(name + "_Tire", radius, radius, width, 24, rot=(0, math.pi / 2, 0), mat=mat_tire, parent=g)
    add_cylinder(name + "_Rim", radius * 0.58, radius * 0.58, width * 1.06, 18, rot=(0, math.pi / 2, 0), mat=mat_rim, parent=g)
    return g


def paint_camo_livery(
    w: int = 1024,
    h: int = 512,
    base_rgb=(0.24, 0.28, 0.21),
    patch_rgb=(0.17, 0.20, 0.16),
    belly_rgb=(0.45, 0.53, 0.56),
    seed: int = 42,
    panel_lines: bool = True,
) -> np.ndarray:
    """Generates a crisp weathered military/utility livery with panel seams, rivets, and exhaust soot."""
    rng = np.random.default_rng(seed)
    img = np.ones((h, w, 4), dtype=np.float32)
    img[:, :, 0] = base_rgb[0]
    img[:, :, 1] = base_rgb[1]
    img[:, :, 2] = base_rgb[2]

    # Belly band (theta around 1.5*PI -> v ~ 0.75)
    yy, xx = np.mgrid[0:h, 0:w]
    v = yy / float(h)
    u = xx / float(w)
    if belly_rgb is not None:
        belly_mask = np.clip(1.0 - np.abs(v - 0.75) / 0.18, 0.0, 1.0)
        belly_mask = belly_mask * belly_mask * (3.0 - 2.0 * belly_mask)
        for c in range(3):
            img[:, :, c] = img[:, :, c] * (1.0 - belly_mask) + belly_rgb[c] * belly_mask

    # Organic camouflage / tonal weathering patches
    if patch_rgb is not None:
        for _ in range(38):
            cx = rng.uniform(0, w)
            cy = rng.uniform(0, h)
            rx = rng.uniform(w * 0.05, w * 0.16)
            ry = rng.uniform(h * 0.06, h * 0.20)
            dist = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2
            m = np.clip(1.0 - dist, 0.0, 1.0)
            m = np.where(m > 0.25, 0.85, 0.0)
            if belly_rgb is not None:
                m *= (1.0 - belly_mask)
            for c in range(3):
                img[:, :, c] = img[:, :, c] * (1.0 - m) + patch_rgb[c] * m

    # Panel seams & subtle shading
    if panel_lines:
        for px in range(0, w, max(32, w // 14)):
            img[:, px:px + 2, :3] *= 0.82
        for py in range(0, h, max(24, h // 10)):
            img[py:py + 1, :, :3] *= 0.85

    # Subtle exhaust soot along upper mid-fuselage
    soot = np.exp(-((u - 0.48) / 0.14) ** 2) * np.exp(-((v - 0.22) / 0.12) ** 2) * 0.28
    img[:, :, :3] *= (1.0 - soot[:, :, None])
    return np.clip(img, 0.0, 1.0)


def paint_civil_livery(
    w: int = 1024,
    h: int = 512,
    base_rgb=(0.93, 0.93, 0.91),
    stripe1_rgb=(0.11, 0.20, 0.42),
    stripe2_rgb=(0.74, 0.11, 0.12),
    belly_rgb=(0.14, 0.18, 0.26),
) -> np.ndarray:
    """Generates a crisp glossy civil helicopter livery with cheat-lines, belly tone, and panel seams."""
    img = np.ones((h, w, 4), dtype=np.float32)
    for c in range(3):
        img[:, :, c] = base_rgb[c]
    yy, xx = np.mgrid[0:h, 0:w]
    v = yy / float(h)
    # Bilateral side cheat-lines (v around 0.06 & 0.56 -> sides; belly around v ~ 0.75)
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
    # Subtle panel seams
    for px in range(0, w, w // 12):
        img[:, px:px + 1, :3] *= 0.90
    return np.clip(img, 0.0, 1.0)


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
