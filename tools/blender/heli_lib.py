"""Shared Blender 4.2 LTS hard-surface helicopter modeling & PBR livery toolkit.

Coordinate convention inside Blender:
  +X = starboard (right)
  +Y = forward (nose)   --> exports to Godot -Z (nose)
  +Z = up               --> exports to Godot +Y (up)
  Z = 0 = ground contact plane (bottom of skids / tires)

Named hierarchy expected by Godot's HeliBase / GlbHeli / R44 / Mi8:
  - MainRotorHub : Empty at rotor hub center (blades + hub children rotate around local Z -> Godot Y)
  - TailRotorHub : Empty at tail rotor center (blades rotate around local X -> Godot X)
  - GearNose / GearLeft / GearRight : optional retractable gear groups (Mi-24)
  - Optional light Empties: NavLeft, NavRight, NavTail, StrobeTop, StrobeBot, LandingLight
  - Objects whose name contains "Glass" or "Canopy" (and not Frame/Mullion/Roof/Bow/Pillar/Post)
    receive transparent aircraft glass in Godot.
"""

from __future__ import annotations
import math
import os
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler
import numpy as np


# ---------------------------------------------------------------------------
# SCENE, OBJECT & HIERARCHY HELPERS
# ---------------------------------------------------------------------------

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


# ---------------------------------------------------------------------------
# EXTERNAL TEXTURE I/O & BLENDER 4.2 PBR MATERIAL PIPELINE
# ---------------------------------------------------------------------------

def save_png(filepath: str, arr_np: np.ndarray, colorspace: str = 'sRGB') -> str:
    """Saves an (H, W, 3|4) float32 0..1 array cleanly to an external PNG without packing into .blend."""
    abs_path = os.path.abspath(filepath)
    os.makedirs(os.path.dirname(abs_path), exist_ok=True)
    h, w = arr_np.shape[:2]
    if arr_np.shape[2] == 3:
        rgba = np.ones((h, w, 4), dtype=np.float32)
        rgba[:, :, :3] = np.clip(arr_np, 0.0, 1.0)
    else:
        rgba = np.clip(arr_np, 0.0, 1.0).astype(np.float32)

    img_name = "__tmp_save_" + os.path.basename(abs_path)
    old = bpy.data.images.get(img_name)
    if old is not None:
        bpy.data.images.remove(old)

    img = bpy.data.images.new(img_name, width=w, height=h, alpha=True, float_buffer=False)
    img.colorspace_settings.name = colorspace
    flipped = np.flipud(rgba)
    img.pixels.foreach_set(flipped.ravel())
    img.filepath_raw = abs_path
    img.file_format = 'PNG'
    img.save()
    bpy.data.images.remove(img)
    return abs_path


def load_image_external(filepath: str, colorspace: str = 'sRGB'):
    """Loads an external PNG/JPG image with explicit colorspace (no duplicate packing)."""
    abs_path = os.path.abspath(filepath)
    img = bpy.data.images.load(abs_path, check_existing=True)
    img.colorspace_settings.name = colorspace
    return img


def make_pbr_mat(
    name: str,
    albedo_path: str | None = None,
    normal_path: str | None = None,
    orm_path: str | None = None,
    emission_path: str | None = None,
    cull_back: bool = True,
    roughness_scale: float = 1.0,
    metallic_scale: float = 1.0,
    clearcoat: float = 0.0,
    coat_rough: float = 0.05,
    alpha_clip: bool = False,
    alpha_threshold: float = 0.42,
    alpha_blend: bool = False,
    base_tint=None,
    normal_strength: float = 1.0,
    emission_strength: float = 1.0,
):
    """Creates a Blender 4.2 Principled BSDF PBR material wired to external Albedo/Normal/ORM/Emission maps.

    ORM channel layout:
      R = Ambient Occlusion (optional)
      G = Roughness -> Principled BSDF["Roughness"]
      B = Metallic  -> Principled BSDF["Metallic"]
    """
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    mat.use_backface_culling = bool(cull_back)
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = max(0.0, min(1.0, roughness_scale))
    bsdf.inputs["Metallic"].default_value = max(0.0, min(1.0, metallic_scale))
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = clearcoat
        bsdf.inputs["Coat Roughness"].default_value = coat_rough

    if albedo_path is not None:
        tex_alb = nt.nodes.new("ShaderNodeTexImage")
        tex_alb.location = (-480, 320)
        tex_alb.image = load_image_external(albedo_path, 'sRGB')
        if base_tint is not None and tuple(base_tint[:3]) != (1.0, 1.0, 1.0):
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = 'RGBA'
            mix.blend_type = 'MULTIPLY'
            mix.location = (-200, 320)
            mix.inputs["Factor"].default_value = 1.0
            mix.inputs[7].default_value = (base_tint[0], base_tint[1], base_tint[2], 1.0)
            nt.links.new(tex_alb.outputs["Color"], mix.inputs[6])
            nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
        else:
            nt.links.new(tex_alb.outputs["Color"], bsdf.inputs["Base Color"])

        if alpha_clip or alpha_blend:
            nt.links.new(tex_alb.outputs["Alpha"], bsdf.inputs["Alpha"])
            if alpha_clip:
                if hasattr(mat, 'blend_method'):
                    mat.blend_method = 'CLIP'
                if hasattr(mat, 'alpha_threshold'):
                    mat.alpha_threshold = alpha_threshold
            else:
                if hasattr(mat, 'blend_method'):
                    mat.blend_method = 'BLEND'
                if hasattr(mat, 'surface_render_method'):
                    mat.surface_render_method = 'BLENDED'

    if normal_path is not None:
        tex_nrm = nt.nodes.new("ShaderNodeTexImage")
        tex_nrm.location = (-480, -280)
        tex_nrm.image = load_image_external(normal_path, 'Non-Color')
        nrm_node = nt.nodes.new("ShaderNodeNormalMap")
        nrm_node.location = (-200, -280)
        nrm_node.space = 'TANGENT'
        nrm_node.inputs["Strength"].default_value = normal_strength
        nt.links.new(tex_nrm.outputs["Color"], nrm_node.inputs["Color"])
        nt.links.new(nrm_node.outputs["Normal"], bsdf.inputs["Normal"])

    if orm_path is not None:
        tex_orm = nt.nodes.new("ShaderNodeTexImage")
        tex_orm.location = (-480, 20)
        tex_orm.image = load_image_external(orm_path, 'Non-Color')
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        sep.location = (-240, 20)
        nt.links.new(tex_orm.outputs["Color"], sep.inputs["Color"])

        if abs(roughness_scale - 1.0) > 1e-4:
            mul_r = nt.nodes.new("ShaderNodeMath")
            mul_r.operation = 'MULTIPLY'
            mul_r.use_clamp = True
            mul_r.location = (-60, 40)
            mul_r.inputs[1].default_value = roughness_scale
            nt.links.new(sep.outputs["Green"], mul_r.inputs[0])
            nt.links.new(mul_r.outputs["Value"], bsdf.inputs["Roughness"])
        else:
            nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])

        if abs(metallic_scale - 1.0) > 1e-4:
            mul_m = nt.nodes.new("ShaderNodeMath")
            mul_m.operation = 'MULTIPLY'
            mul_m.use_clamp = True
            mul_m.location = (-60, -100)
            mul_m.inputs[1].default_value = metallic_scale
            nt.links.new(sep.outputs["Blue"], mul_m.inputs[0])
            nt.links.new(mul_m.outputs["Value"], bsdf.inputs["Metallic"])
        else:
            nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    if emission_path is not None:
        tex_em = nt.nodes.new("ShaderNodeTexImage")
        tex_em.location = (-480, -560)
        tex_em.image = load_image_external(emission_path, 'sRGB')
        nt.links.new(tex_em.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emission_strength

    return mat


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
    cull_back: bool = True,
):
    """Creates a simple Principled shader (intended for glass/chrome/unlit accents per R2)."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    mat.use_backface_culling = bool(cull_back)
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
        if hasattr(mat, 'surface_render_method'):
            mat.surface_render_method = 'BLENDED'
    if emission is not None and emission_strength > 0.0:
        bsdf.inputs["Emission Color"].default_value = (emission[0], emission[1], emission[2], 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def _pack_rgba_image(name: str, rgba_np: np.ndarray, colorspace: str = 'sRGB'):
    h, w, _ = rgba_np.shape
    img = bpy.data.images.new(name, width=w, height=h, alpha=True)
    img.colorspace_settings.name = colorspace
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
    orm_np: np.ndarray | None = None,
    cull_back: bool = True,
    tex_dir: str | None = None,
):
    """Creates a PBR material from NumPy maps (saving external PNGs if tex_dir is given, else packed)."""
    if tex_dir is not None:
        os.makedirs(tex_dir, exist_ok=True)
        alb_p = save_png(os.path.join(tex_dir, f"{name}_alb.png"), rgba_np, 'sRGB')
        nrm_p = save_png(os.path.join(tex_dir, f"{name}_nrm.png"), normal_np, 'Non-Color') if normal_np is not None else None
        orm_p = save_png(os.path.join(tex_dir, f"{name}_orm.png"), orm_np, 'Non-Color') if orm_np is not None else None
        mat = make_pbr_mat(
            name,
            albedo_path=alb_p,
            normal_path=nrm_p,
            orm_path=orm_p,
            cull_back=cull_back,
            roughness_scale=1.0 if orm_p else roughness,
            metallic_scale=1.0 if orm_p else metallic,
            clearcoat=coat,
            coat_rough=coat_rough,
            normal_strength=normal_strength,
        )
        return mat

    img = _pack_rgba_image(name + "_img", rgba_np, 'sRGB')
    mat = make_mat(name, roughness=roughness, metallic=metallic, coat=coat, coat_rough=coat_rough, cull_back=cull_back)
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])

    if normal_np is not None:
        nrm_img = _pack_rgba_image(name + "_nrm_img", normal_np, 'Non-Color')
        tex_n = nt.nodes.new("ShaderNodeTexImage")
        tex_n.image = nrm_img
        nrm_node = nt.nodes.new("ShaderNodeNormalMap")
        nrm_node.space = 'TANGENT'
        nrm_node.inputs["Strength"].default_value = normal_strength
        nt.links.new(tex_n.outputs["Color"], nrm_node.inputs["Color"])
        nt.links.new(nrm_node.outputs["Normal"], bsdf.inputs["Normal"])

    if orm_np is not None:
        orm_img = _pack_rgba_image(name + "_orm_img", orm_np, 'Non-Color')
        tex_o = nt.nodes.new("ShaderNodeTexImage")
        tex_o.image = orm_img
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(tex_o.outputs["Color"], sep.inputs["Color"])
        nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
        nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    return mat


# ---------------------------------------------------------------------------
# UV PROJECTION, TRIANGULATION, .BLEND SAVING & GLB EXPORT
# ---------------------------------------------------------------------------

def ensure_box_uvs_bmesh(bm: bmesh.types.BMesh, scale: float = 0.5) -> None:
    """Assigns clean tri-planar box UVs to any bmesh lacking a UV layer or having zeroed UVs."""
    uv_layer = bm.loops.layers.uv.get("UVMap")
    if uv_layer is None:
        uv_layer = bm.loops.layers.uv.new("UVMap")
    else:
        # Check if any non-zero UVs already exist; if so, preserve authored UVs
        has_uv = False
        for f in bm.faces:
            for lp in f.loops:
                uv = lp[uv_layer].uv
                if abs(uv.x) > 1e-6 or abs(uv.y) > 1e-6:
                    has_uv = True
                    break
            if has_uv:
                return

    bm.normal_update()
    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for lp in f.loops:
            co = lp.vert.co
            if ax >= ay and ax >= az:
                lp[uv_layer].uv = (co.y * scale, co.z * scale)
            elif ay >= ax and ay >= az:
                lp[uv_layer].uv = (co.x * scale, co.z * scale)
            else:
                lp[uv_layer].uv = (co.x * scale, co.y * scale)


def smart_uv_unwrap(obj, angle_limit_deg: float = 66.0, island_margin: float = 0.015, scale_fallback: float = 0.5) -> None:
    """Performs clean Smart UV Project on a MESH object (with deterministic box-UV fallback)."""
    if obj is None or obj.type != 'MESH' or len(obj.data.polygons) == 0:
        return
    mesh = obj.data
    if not mesh.uv_layers:
        mesh.uv_layers.new(name="UVMap")
    try:
        prev_active = bpy.context.view_layer.objects.active
        bpy.ops.object.select_all(action='DESELECT')
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.smart_project(
            angle_limit=math.radians(angle_limit_deg),
            island_margin=island_margin,
            correct_aspect=True,
        )
        bpy.ops.object.mode_set(mode='OBJECT')
        obj.select_set(False)
        if prev_active is not None:
            bpy.context.view_layer.objects.active = prev_active
    except Exception:
        if obj.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        bm = bmesh.new()
        bm.from_mesh(mesh)
        ensure_box_uvs_bmesh(bm, scale=scale_fallback)
        bm.to_mesh(mesh)
        bm.free()


def triangulate_all() -> None:
    """Triangulates every mesh in the scene prior to glTF export so export_tangents=True never fails."""
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for obj in bpy.data.objects:
        if obj.type != 'MESH':
            continue
        mesh = obj.data
        if len(mesh.polygons) == 0:
            continue
        has_ngon_or_quad = any(len(p.vertices) != 3 for p in mesh.polygons)
        has_uv = len(mesh.uv_layers) > 0
        if not has_uv or has_ngon_or_quad:
            bm = bmesh.new()
            bm.from_mesh(mesh)
            if not has_uv:
                ensure_box_uvs_bmesh(bm, scale=0.5)
            if has_ngon_or_quad:
                bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method='BEAUTY', ngon_method='BEAUTY')
            bm.normal_update()
            bm.to_mesh(mesh)
            bm.free()
            mesh.update()


def save_blend(filepath: str) -> None:
    """Saves a compressed .blend with external relative texture paths (no duplicate packed PNGs)."""
    abs_path = os.path.abspath(filepath)
    os.makedirs(os.path.dirname(abs_path), exist_ok=True)
    # Remove any unpacked/duplicate temp images with 0 users
    for img in list(bpy.data.images):
        if img.users == 0:
            bpy.data.images.remove(img)
    bpy.ops.wm.save_as_mainfile(filepath=abs_path, compress=True)
    try:
        bpy.ops.file.make_paths_relative()
        bpy.ops.wm.save_as_mainfile(filepath=abs_path, compress=True)
    except Exception:
        pass
    size_kb = os.path.getsize(abs_path) / 1024.0
    print(f"[heli_lib] Saved blend {abs_path} ({size_kb:.1f} KB)")


def export_glb(filepath: str) -> None:
    """Triangulates all meshes and exports a self-contained GLB with tangents, normals, UVs, and PBR maps."""
    abs_path = os.path.abspath(filepath)
    os.makedirs(os.path.dirname(abs_path), exist_ok=True)
    triangulate_all()
    bpy.ops.export_scene.gltf(
        filepath=abs_path,
        export_format='GLB',
        export_yup=True,
        export_apply=True,
        export_texcoords=True,
        export_normals=True,
        export_tangents=True,
        export_materials='EXPORT',
        export_image_format='AUTO',
        export_extras=False,
    )
    size_kb = os.path.getsize(abs_path) / 1024.0
    print(f"[heli_lib] Exported {abs_path} ({size_kb:.1f} KB)")


# ---------------------------------------------------------------------------
# EDGE SPLITTING & MESH OBJECT CREATION
# ---------------------------------------------------------------------------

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
    uv_scale: float = 0.5,
):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ensure_box_uvs_bmesh(bm, scale=uv_scale)
    if smooth and split_angle > 0.0:
        _apply_edge_split(bm, split_angle)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    if len(mesh.polygons) > 0:
        mesh.polygons.foreach_set("use_smooth", [bool(smooth)] * len(mesh.polygons))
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
# HARD-SURFACE FACETED / CHINE LOFTING & SUPERELLIPSE FUSELAGE LOFTING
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
    open_top_y: tuple[float, float] | None = None,
):
    """Builds a crisp, hard-surface multi-chine fuselage or cowling from explicit symmetric polygon stations."""
    ordered = stations if stations[0][0] <= stations[-1][0] else list(reversed(stations))
    n_st = len(ordered)
    y_min = ordered[0][0]
    y_max = max(ordered[-1][0], y_min + 1e-4)

    rings_pts = []
    for y, hprof in ordered:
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
        ym = 0.5 * (ordered[i][0] + ordered[i + 1][0])
        carve_top = open_top_y is not None and (open_top_y[0] <= ym <= open_top_y[1])
        r0 = v_rings[i]
        r1 = v_rings[i + 1]
        for j in range(n_rad):
            if carve_top and (j == 0 or j == n_rad - 1):
                continue
            jn = (j + 1) % n_rad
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
    """Builds a realistic multi-pane faceted armored glass canopy + crisp 3D structural mullions."""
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
    bm_roof = bmesh.new() if solid_roof_mat is not None else None

    for i in range(n_st - 1):
        a0 = arcs[i]
        a1 = arcs[i + 1]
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
    g_obj = add_mesh_object(name + "_CanopyGlass", bm_glass, mat=mat_glass, parent=parent, smooth=False, split_angle=0.0)

    if bm_roof is not None and len(bm_roof.faces) > 0:
        bmesh.ops.remove_doubles(bm_roof, verts=bm_roof.verts, dist=0.0005)
        add_mesh_object(name + "_RoofArmor", bm_roof, mat=solid_roof_mat, parent=parent, smooth=False, split_angle=0.0)
    elif bm_roof is not None:
        bm_roof.free()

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
    """Sweeps a crisp rectangular structural beam along 3D points."""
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
    return (2 * t3 - 3 * t2 + 1) * v0 + (t3 - 2 * t2 + t) * m0 + (-2 * t3 + 3 * t2) * v1 + (t3 - t2) * m1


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
                        f = bm_body.faces.new((vc, vring[jn], vring[j]))
                    else:
                        f = bm_body.faces.new((vc, vring[j], vring[jn]))
                    for loop in f.loops:
                        loop[uv_body].uv = (0.0 if idx == 0 else 1.0, 0.25)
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
# PRIMITIVES WITH CRISP HARD-SURFACE EDGE SPLITTING & CLEAN UVS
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
    """Creates a tapered aerospace fairing / wedge block along +Y."""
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
    uv_layer = bm.loops.layers.uv.new("UVMap")
    rings = []
    cum_len = [0.0]
    for i in range(1, len(pts)):
        cum_len.append(cum_len[-1] + (pts[i] - pts[i - 1]).length)
    total_len = max(cum_len[-1], 1e-4)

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
        u0 = cum_len[i] / total_len
        u1 = cum_len[(i + 1) % n_rings] / total_len if i + 1 < n_rings else 1.0
        for k in range(segs):
            kn = (k + 1) % segs
            v0 = k / float(segs)
            v1 = (k + 1) / float(segs)
            f = bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
            for lp, uv in zip(f.loops, ((u0, v0), (u0, v1), (u1, v1), (u1, v0))):
                lp[uv_layer].uv = uv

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
    uv_layer = bm.loops.layers.uv.new("UVMap")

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
        v0 = j / float(n_prof)
        v1 = (j + 1) / float(n_prof)
        f = bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
        for lp, uv in zip(f.loops, ((0.0, v0), (0.0, v1), (1.0, v1), (1.0, v0))):
            lp[uv_layer].uv = uv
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
    g = make_empty(name, loc=loc, rot=rot, parent=parent)
    add_box(name + "_Case", 0.14, 0.44, 0.18, loc=(0, 0, 0), mat=mat_box, parent=g, bevel=0.01)
    add_box(name + "_Face", 0.02, 0.38, 0.13, loc=(0.068, 0, 0), mat=mat_dark, parent=g)
    return g


def add_towelbar_antenna(name: str, y0: float, y1: float, x: float, z: float, stand_off: float, mat=None, parent=None):
    pts = [(x, y0, z), (x + stand_off, y0 + 0.08, z), (x + stand_off, y1 - 0.08, z), (x, y1, z)]
    return add_tube(name, pts, 0.010, 6, mat=mat, parent=parent)


def add_wire_cutter(name: str, loc, top: bool = True, mat=None, parent=None):
    g = make_empty(name, loc=loc, parent=parent)
    s = 1.0 if top else -1.0
    add_box(name + "_Base", 0.045, 0.24, 0.035, loc=(0, 0, 0), mat=mat, parent=g)
    add_wedge(name + "_Blade", 0.018, 0.24, 0.28, taper_x=0.6, taper_z=0.35, loc=(0, 0.04, s * 0.14), rot=(s * 0.42, 0, 0), mat=mat, parent=g)
    return g


def add_oleo_strut(name: str, p_top, p_bot, r_outer: float, mat_body, mat_chrome, mat_dark, parent=None):
    pt = Vector(p_top)
    pb = Vector(p_bot)
    d = pb - pt
    L = d.length
    if L < 0.05:
        return None
    bot_p = pt + d * 0.78
    add_tube(name + "_Outer", [pt, pt + d * 0.58], r_outer, 12, mat=mat_body, parent=parent)
    add_tube(name + "_Chrome", [pt + d * 0.52, pb], r_outer * 0.68, 12, mat=mat_chrome, parent=parent)
    add_tube(name + "_Collar", [pt + d * 0.55, pt + d * 0.61], r_outer * 1.24, 12, mat=mat_dark, parent=parent)
    knee = pt + d * 0.64 + Vector((0, -r_outer * 2.6, 0))
    add_tube(name + "_ScisU", [pt + d * 0.46, knee], r_outer * 0.26, 6, mat=mat_dark, parent=parent)
    add_tube(name + "_ScisL", [knee, bot_p], r_outer * 0.26, 6, mat=mat_dark, parent=parent)


def add_cabin_interior(y_seat: float, z_floor: float, half_w: float, tandem: bool = False, parent=None):
    """Adds non-obstructing rear cabin bulkhead and seats (hidden in Godot via _tune_materials)."""
    mat_seat = make_mat("CabinSeat", color=(0.17, 0.15, 0.14), roughness=0.68, metallic=0.08)
    mat_armor = make_mat("CabinArmor", color=(0.15, 0.16, 0.16), roughness=0.72, metallic=0.28)
    if tandem:
        add_box("InteriorBulkhead", half_w * 1.45, 0.06, 0.72, loc=(0.0, y_seat - 0.48, z_floor + 0.36), mat=mat_armor, parent=parent)
        for idx, ys in enumerate((y_seat - 0.08, y_seat + 1.48)):
            zf = z_floor - (0.28 if idx == 1 else 0.0)
            add_box(f"SeatBase_{idx}", 0.40, 0.38, 0.08, loc=(0.0, ys, zf + 0.10), mat=mat_seat, parent=parent, bevel=0.02)
            add_box(f"SeatBack_{idx}", 0.40, 0.07, 0.46, loc=(0.0, ys - 0.19, zf + 0.38), rot=(0.14, 0, 0), mat=mat_seat, parent=parent, bevel=0.02)
    else:
        add_box("InteriorBulkhead", half_w * 1.55, 0.06, 0.80, loc=(0.0, y_seat - 0.52, z_floor + 0.42), mat=mat_armor, parent=parent)
        xs = (-half_w * 0.46, half_w * 0.46)
        for idx, xs_i in enumerate(xs):
            add_box(f"SeatBase_{idx}", 0.38, 0.38, 0.08, loc=(xs_i, y_seat - 0.06, z_floor + 0.14), mat=mat_seat, parent=parent, bevel=0.02)
            add_box(f"SeatBack_{idx}", 0.38, 0.07, 0.48, loc=(xs_i, y_seat - 0.24, z_floor + 0.40), rot=(0.14, 0, 0), mat=mat_seat, parent=parent, bevel=0.02)
            add_box(f"SeatHead_{idx}", 0.22, 0.07, 0.14, loc=(xs_i, y_seat - 0.28, z_floor + 0.70), mat=mat_seat, parent=parent, bevel=0.02)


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
    mat_blade=None,
    mat_tip=None,
    mat_stripe=None,
):
    """Builds a NACA-0012 twisted rotor blade extending along +X from r0 to r1 with clean UVs & painted tips."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    n_span = 22
    n_prof = 16
    if mat_blade is None:
        mat_blade = make_mat(name + "_Base", color=base_color, roughness=0.38, metallic=0.22)
    if mat_tip is None:
        mat_tip = make_mat(name + "_Tip", color=tip_color, roughness=0.32, metallic=0.10)
    if mat_stripe is None:
        mat_stripe = make_mat(name + "_Stripe", color=stripe_color, roughness=0.32, metallic=0.10)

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
        s0 = rings[i][0]
        s1 = rings[i + 1][0]
        s_mid = 0.5 * (s0 + s1)
        m_idx = 0
        if s_mid > 0.94:
            m_idx = 2
        elif s_mid > 0.89:
            m_idx = 1
        r_a = rings[i][1]
        r_b = rings[i + 1][1]
        for j in range(n_prof):
            jn = (j + 1) % n_prof
            v0 = j / float(n_prof)
            v1 = (j + 1) / float(n_prof)
            f = bm.faces.new((r_a[j], r_a[jn], r_b[jn], r_b[j]))
            f.material_index = m_idx
            for lp, uv in zip(f.loops, ((s0, v0), (s0, v1), (s1, v1), (s1, v0))):
                lp[uv_layer].uv = uv

    f0 = bm.faces.new(list(reversed(rings[0][1])))
    f0.material_index = 0
    f1 = bm.faces.new(rings[-1][1])
    f1.material_index = 2
    return bm, [mat_blade, mat_tip, mat_stripe]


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
    mat_blade=None,
    mat_radome=None,
):
    """Creates MainRotorHub empty + mechanical rotor head + N blades."""
    if mat_metal is None:
        mat_metal = make_mat("RotorSteel", color=(0.46, 0.49, 0.53), roughness=0.38, metallic=0.84)
    if mat_dark is None:
        mat_dark = make_mat("RotorDark", color=(0.13, 0.14, 0.15), roughness=0.52, metallic=0.45)

    mast_z = hub_loc[2] - mast_h * 0.5
    add_cylinder("MainMast", hub_r * 0.34, hub_r * 0.40, mast_h, 20, loc=(hub_loc[0], hub_loc[1], mast_z), mat=mat_metal)
    add_cylinder("MastCollar", hub_r * 0.68, hub_r * 0.85, mast_h * 0.24, 18, loc=(hub_loc[0], hub_loc[1], hub_loc[2] - mast_h * 0.86), mat=mat_dark)
    sw_z = hub_loc[2] - mast_h * 0.44
    add_cylinder("SwashStat", hub_r * 0.94, hub_r * 0.98, 0.045, 24, loc=(hub_loc[0], hub_loc[1], sw_z - 0.03), mat=mat_dark)
    add_cylinder("SwashRot", hub_r * 0.90, hub_r * 0.94, 0.045, 24, loc=(hub_loc[0], hub_loc[1], sw_z + 0.025), mat=mat_metal)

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

    for sd in (-1.0, 1.0):
        knee = (sd * hub_r * 1.12, 0.0, -mast_h * 0.22)
        add_tube(f"RotScisU_{sd}", [(sd * hub_r * 0.72, 0.0, -0.04), knee], 0.016, 6, mat=mat_metal, parent=hub)
        add_tube(f"RotScisL_{sd}", [knee, (sd * hub_r * 0.86, 0.0, -mast_h * 0.40)], 0.016, 6, mat=mat_metal, parent=hub)

    if longbow_radar:
        mat_rad = mat_radome if mat_radome is not None else make_mat("LongbowRadome", color=(0.27, 0.30, 0.24), roughness=0.58, metallic=0.14)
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
        add_box(f"BladeYoke_{k}", r_root * 0.78, chord * 0.44, 0.095, loc=(r_root * 0.48, 0, 0), mat=mat_dark, parent=b_arm, bevel=0.01)
        add_box(f"BladeGrip_{k}", r_root * 0.42, chord * 0.58, 0.072, loc=(r_root * 0.86, 0, 0), mat=mat_metal, parent=b_arm, bevel=0.008)
        for bx in (0.76, 0.94):
            add_cylinder(f"Bolt_{k}_{bx:.2f}", 0.018, 0.018, 0.095, 8, loc=(r_root * bx, 0, 0), mat=mat_dark, parent=b_arm)
        add_box(f"PitchHorn_{k}", 0.07, chord * 0.42, 0.04, loc=(hub_r * 0.92, -chord * 0.24, -0.02), mat=mat_metal, parent=b_arm)
        add_cylinder(f"PitchLink_{k}", 0.014, 0.014, mast_h * 0.44, 8, loc=(hub_r * 0.88, -chord * 0.38, -mast_h * 0.21), mat=mat_metal, parent=b_arm)
        if n_blades >= 4:
            add_cylinder(f"Damper_{k}", 0.032, 0.032, hub_r * 0.75, 10, loc=(hub_r * 0.85, chord * 0.26, 0.04), rot=(0, math.pi / 2, 0.35), mat=mat_dark, parent=b_arm)
        bm, mats = build_rotor_blade_mesh(
            f"MainBlade_{k}", r_root, radius, chord,
            base_color=blade_color, tip_color=tip_color, stripe_color=stripe_color,
            sweep_tip=sweep_tip, mat_blade=mat_blade,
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
    mat_blade=None,
):
    """Creates TailRotorHub empty + 90-deg gearbox fairing, pitch spider, blade grips, and blades."""
    if mat_metal is None:
        mat_metal = make_mat("TRSteel", color=(0.48, 0.50, 0.54), roughness=0.38, metallic=0.82)
    if mat_dark is None:
        mat_dark = make_mat("TRDark", color=(0.13, 0.14, 0.15), roughness=0.52, metallic=0.45)

    if not fenestron:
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
            mat_blade=mat_blade,
        )
        bmesh.ops.rotate(bm, verts=bm.verts, matrix=Matrix.Rotation(-math.pi / 2.0, 3, 'Y'))
        add_mesh_object(f"TailBlade_{k}", bm, mat=mats, parent=hub, smooth=True, split_angle=40.0, loc=(x_off, 0, 0), rot=(ang, 0.0, 0.0))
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
        for ys in (y_strut_f, y_strut_r):
            add_box(f"SkidShoe_{s}_{ys:.1f}", skid_r * 2.1, 0.28, skid_r * 0.45, loc=(x, ys, skid_r * 0.25), mat=mat_step, parent=gear)
            add_cylinder(f"SkidSaddle_{s}_{ys:.1f}", skid_r * 1.35, skid_r * 1.35, 0.14, 12, loc=(x, ys, skid_r * 1.05), rot=(math.pi / 2, 0, 0), mat=mat_step, parent=gear)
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
        for s in (-1.0, 1.0):
            add_box(f"StrutCuff_{tag}_{s}", 0.14, 0.22, 0.12, loc=(s * (top_half_w + 0.08), ys, strut_top_z - 0.06), mat=mat_step, parent=gear, bevel=0.015)
    return gear


def build_wheel(name, radius, width, loc, mat_tire=None, mat_rim=None, parent=None):
    if mat_tire is None:
        mat_tire = make_mat("TireRubber", color=(0.085, 0.09, 0.095), roughness=0.90, metallic=0.04)
    if mat_rim is None:
        mat_rim = make_mat("WheelRim", color=(0.50, 0.52, 0.54), roughness=0.36, metallic=0.78)
    mat_hub = make_mat(name + "_HubDark", color=(0.14, 0.15, 0.16), roughness=0.50, metallic=0.65)
    g = make_empty(name, loc=loc, parent=parent)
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
    if mat_steel is None:
        mat_steel = make_mat(name + "_Stl", color=(0.48, 0.50, 0.52), roughness=0.40, metallic=0.80)
    g = make_empty(name, loc=loc, parent=parent)
    add_cylinder(name + "_Body", 0.205, 0.205, 1.62, 20, rot=(math.pi / 2, 0, 0), mat=mat_pod, parent=g)
    for yb in (-0.45, 0.45):
        add_cylinder(name + f"_Band_{yb:.2f}", 0.214, 0.214, 0.08, 20, loc=(0, yb, 0), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=g)
    add_cylinder(name + "_CollarF", 0.212, 0.212, 0.06, 20, loc=(0, 0.79, 0), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=g)
    add_cylinder(name + "_FaceF", 0.195, 0.195, 0.04, 18, loc=(0, 0.80, 0), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=g)
    add_cylinder(name + "_FaceR", 0.195, 0.195, 0.04, 18, loc=(0, -0.81, 0), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=g)
    add_cylinder(name + "_RktC", 0.032, 0.032, 0.08, 8, loc=(0, 0.83, 0), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=g)
    for k in range(6):
        a = k * math.pi / 3.0
        add_cylinder(name + f"_RktIn_{k}", 0.030, 0.030, 0.08, 8, loc=(math.cos(a) * 0.075, 0.83, math.sin(a) * 0.075), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=g)
    for k in range(12):
        a = k * math.pi / 6.0
        add_cylinder(name + f"_RktOut_{k}", 0.028, 0.028, 0.07, 8, loc=(math.cos(a) * 0.145, 0.825, math.sin(a) * 0.145), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=g)
    return g


def build_hellfire_rack(name, loc, mat_rack, mat_missile, mat_band, mat_lens=None, parent=None):
    if mat_lens is None:
        mat_lens = make_mat(name + "_Seeker", color=(0.08, 0.18, 0.22), roughness=0.05, metallic=0.88)
    g = make_empty(name, loc=loc, parent=parent)
    add_box(name + "_Core", 0.28, 0.92, 0.26, loc=(0, 0, 0), mat=mat_rack, parent=g, bevel=0.015)
    for dz in (-0.11, 0.11):
        add_box(name + f"_Arm_{dz:.2f}", 0.48, 0.14, 0.045, loc=(0, 0.25, dz), mat=mat_rack, parent=g)
        add_box(name + f"_ArmR_{dz:.2f}", 0.48, 0.14, 0.045, loc=(0, -0.25, dz), mat=mat_rack, parent=g)
    for dx in (-0.23, 0.23):
        for dz in (-0.12, 0.12):
            tag = f"{name}_{dx:.2f}_{dz:.2f}"
            add_cylinder(tag + "_Body", 0.078, 0.078, 1.54, 14, loc=(dx, 0.02, dz), rot=(math.pi / 2, 0, 0), mat=mat_missile, parent=g)
            add_sphere(tag + "_Seeker", 0.077, 12, 8, scale=(1, 1.35, 1), loc=(dx, 0.80, dz), mat=mat_lens, parent=g)
            add_cylinder(tag + "_Band", 0.081, 0.081, 0.075, 12, loc=(dx, 0.56, dz), rot=(math.pi / 2, 0, 0), mat=mat_band, parent=g)
            add_box(tag + "_FinV", 0.012, 0.28, 0.34, loc=(dx, -0.58, dz), mat=mat_missile, parent=g)
            add_box(tag + "_FinH", 0.34, 0.28, 0.012, loc=(dx, -0.58, dz), mat=mat_missile, parent=g)
            add_box(tag + "_StrakeV", 0.010, 0.16, 0.20, loc=(dx, 0.42, dz), mat=mat_missile, parent=g)
            add_box(tag + "_StrakeH", 0.20, 0.16, 0.010, loc=(dx, 0.42, dz), mat=mat_missile, parent=g)
    return g


def build_b8v20_pod(name, loc, mat_body, mat_dark, mat_steel=None, parent=None):
    if mat_steel is None:
        mat_steel = make_mat(name + "_Stl", color=(0.52, 0.54, 0.56), roughness=0.38, metallic=0.82)
    g = make_empty(name, loc=loc, parent=parent)
    add_cylinder(name + "_Cyl", 0.235, 0.235, 1.82, 20, rot=(math.pi / 2, 0, 0), mat=mat_body, parent=g)
    for yb in (-0.52, 0.52):
        add_cylinder(name + f"_Ring_{yb:.2f}", 0.244, 0.244, 0.07, 20, loc=(0, yb, 0), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=g)
    add_cylinder(name + "_ConeF", 0.145, 0.235, 0.34, 20, loc=(0, 1.08, 0), rot=(math.pi / 2, 0, 0), mat=mat_body, parent=g)
    add_cylinder(name + "_FaceF", 0.140, 0.140, 0.04, 16, loc=(0, 1.24, 0), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=g)
    add_cylinder(name + "_ConeR", 0.235, 0.165, 0.26, 20, loc=(0, -1.04, 0), rot=(math.pi / 2, 0, 0), mat=mat_dark, parent=g)
    for k in range(8):
        a = k * math.pi / 4.0
        add_cylinder(name + f"_Tube_{k}", 0.028, 0.028, 0.08, 8, loc=(math.cos(a) * 0.095, 1.25, math.sin(a) * 0.095), rot=(math.pi / 2, 0, 0), mat=mat_steel, parent=g)
    return g


def build_atgm_pair(name, loc, mat_tube, mat_dark, parent=None):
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
# HIGH-RESOLUTION REFERENCE-DRIVEN PBR MAP COMPOSITORS (ALBEDO + NORMAL + ORM)
# ---------------------------------------------------------------------------

def fbm2d(h: int, w: int, base_freq: int = 8, octaves: int = 4, seed: int = 1, tile: bool = True) -> np.ndarray:
    """Fast tileable multi-octave value noise in [0, 1] using pure NumPy."""
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), dtype=np.float32)
    amp = 0.5
    norm = 0.0
    yy, xx = np.mgrid[0:h, 0:w]
    for oct_i in range(octaves):
        freq_x = max(2, base_freq * (1 << oct_i))
        freq_y = max(2, int(round(freq_x * (h / float(w)))))
        grid = rng.uniform(0.0, 1.0, size=(freq_y, freq_x)).astype(np.float32)
        gx = (xx / float(w)) * freq_x
        gy = (yy / float(h)) * freq_y
        ix0 = np.floor(gx).astype(np.int32)
        iy0 = np.floor(gy).astype(np.int32)
        fx = gx - ix0
        fy = gy - iy0
        sx = fx * fx * (3.0 - 2.0 * fx)
        sy = fy * fy * (3.0 - 2.0 * fy)
        if tile:
            ix0m = ix0 % freq_x
            iy0m = iy0 % freq_y
            ix1m = (ix0 + 1) % freq_x
            iy1m = (iy0 + 1) % freq_y
        else:
            ix0m = np.clip(ix0, 0, freq_x - 1)
            iy0m = np.clip(iy0, 0, freq_y - 1)
            ix1m = np.clip(ix0 + 1, 0, freq_x - 1)
            iy1m = np.clip(iy0 + 1, 0, freq_y - 1)
        v00 = grid[iy0m, ix0m]
        v10 = grid[iy0m, ix1m]
        v01 = grid[iy1m, ix0m]
        v11 = grid[iy1m, ix1m]
        vx0 = v00 * (1.0 - sx) + v10 * sx
        vx1 = v01 * (1.0 - sx) + v11 * sx
        acc += (vx0 * (1.0 - sy) + vx1 * sy) * amp
        norm += amp
        amp *= 0.5
    return np.clip(acc / max(norm, 1e-6), 0.0, 1.0)


def height_to_normal(height: np.ndarray, strength: float = 2.0) -> np.ndarray:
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


_height_to_normal = height_to_normal


def sample_reference_palette(ref_path: str) -> dict:
    """Samples representative dark/mid/bright/accent RGB tones from a real-world reference photo."""
    abs_p = os.path.abspath(ref_path)
    img = bpy.data.images.load(abs_p, check_existing=False)
    w, h = img.size[0], img.size[1]
    arr = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(arr)
    bpy.data.images.remove(img)
    rgb = arr.reshape((h, w, 4))[:, :, :3]
    # Focus on center 60% crop where subject usually sits
    y0, y1 = int(h * 0.2), int(h * 0.8)
    x0, x1 = int(w * 0.2), int(w * 0.8)
    sub = rgb[y0:y1, x0:x1].reshape(-1, 3)
    lum = 0.2126 * sub[:, 0] + 0.7152 * sub[:, 1] + 0.0722 * sub[:, 2]
    sat = np.max(sub, axis=1) - np.min(sub, axis=1)
    q20 = np.percentile(lum, 20)
    q50 = np.percentile(lum, 50)
    q80 = np.percentile(lum, 80)
    dark = np.median(sub[lum <= q20], axis=0) if np.any(lum <= q20) else np.mean(sub, axis=0)
    mid = np.median(sub[(lum >= q20) & (lum <= q80)], axis=0) if np.any((lum >= q20) & (lum <= q80)) else np.mean(sub, axis=0)
    bright = np.median(sub[lum >= q80], axis=0) if np.any(lum >= q80) else np.mean(sub, axis=0)
    hi_sat = sub[sat > np.percentile(sat, 85)] if np.any(sat > 0.1) else sub
    accent = np.median(hi_sat, axis=0)
    return {
        "dark": tuple(float(x) for x in dark),
        "mid": tuple(float(x) for x in mid),
        "bright": tuple(float(x) for x in bright),
        "accent": tuple(float(x) for x in accent),
        "mean": tuple(float(x) for x in np.mean(sub, axis=0)),
    }


_FONT_5X7 = {
    'A': ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    'B': ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    'C': ["01111", "10000", "10000", "10000", "10000", "10000", "01111"],
    'D': ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    'E': ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    'F': ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    'G': ["01111", "10000", "10000", "10111", "10001", "10001", "01110"],
    'H': ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    'I': ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    'J': ["00111", "00010", "00010", "00010", "10010", "10010", "01100"],
    'K': ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    'L': ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    'M': ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    'N': ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    'O': ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    'P': ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    'Q': ["01110", "10001", "10001", "10001", "10101", "10010", "01101"],
    'R': ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    'S': ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    'T': ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    'U': ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    'V': ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    'W': ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    'X': ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
    'Y': ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    'Z': ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    '0': ["01110", "10011", "10101", "10101", "11001", "10001", "01110"],
    '1': ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    '2': ["01110", "10001", "00001", "00110", "01000", "10000", "11111"],
    '3': ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    '4': ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    '5': ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    '6': ["01110", "10000", "11110", "10001", "10001", "10001", "01110"],
    '7': ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    '8': ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    '9': ["01110", "10001", "10001", "01111", "00001", "00001", "01110"],
    '-': ["00000", "00000", "00000", "11111", "00000", "00000", "00000"],
    ' ': ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
}


def draw_stencil_text(img: np.ndarray, text: str, x: int, y: int, scale: int, color, mirror_x: bool = False) -> None:
    """Draws crisp aircraft registration or stencil lettering onto an RGBA float32 array."""
    h, w = img.shape[:2]
    cx = x
    step = 6 * scale
    for ch in text.upper():
        glyph = _FONT_5X7.get(ch)
        if glyph is None:
            cx += step
            continue
        for row_i, row_s in enumerate(glyph):
            for col_i, bit in enumerate(row_s):
                if bit == '1':
                    px0 = cx + ((4 - col_i) if mirror_x else col_i) * scale
                    py0 = y + row_i * scale
                    px1 = min(w, px0 + scale)
                    py1 = min(h, py0 + scale)
                    px0c = max(0, px0)
                    py0c = max(0, py0)
                    if px1 > px0c and py1 > py0c:
                        img[py0c:py1, px0c:px1, :3] = color[:3]
        cx += step


def draw_star_emblem(img: np.ndarray, cx: int, cy: int, radius: int, fill_rgb=(0.76, 0.12, 0.10), border_rgb=(0.95, 0.95, 0.92)) -> None:
    """Draws a crisp 5-pointed aviation star emblem with thin outline."""
    h, w = img.shape[:2]
    x0, x1 = max(0, cx - radius - 3), min(w, cx + radius + 4)
    y0, y1 = max(0, cy - radius - 3), min(h, cy + radius + 4)
    if x1 <= x0 or y1 <= y0:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1]
    dx = xx - cx
    dy = yy - cy
    ang = np.arctan2(dy, dx) + math.pi * 0.5
    r = np.sqrt(dx * dx + dy * dy)
    # 5-point star polar radius
    k = 5.0
    sector = np.abs(np.mod(ang, 2.0 * math.pi / k) - math.pi / k)
    r_star = radius * (0.40 + 0.60 * np.power(np.cos(sector * k * 0.5), 2.0))
    # Sharp polygonal star approximation
    inner_r = radius * 0.39
    denom = np.cos(sector) * (radius - inner_r) + inner_r * np.cos(math.pi / k)
    r_poly = (radius * inner_r * math.cos(math.pi / k)) / np.maximum(np.abs(denom), 1e-4)
    mask_border = r <= r_poly + 2.0
    mask_fill = r <= r_poly
    patch = img[y0:y1, x0:x1, :3]
    patch[mask_border] = border_rgb[:3]
    patch[mask_fill] = fill_rgb[:3]


def _apply_aerospace_skin_detail(
    img: np.ndarray,
    height: np.ndarray,
    orm: np.ndarray,
    station_us: list[float],
    stringer_vs: list[float],
    hatches: list[tuple[float, float, float, float]],
    rough_base: float,
    metal_base: float,
    seed: int = 42,
) -> None:
    """Applies realistic staggered aircraft skin panels, flush rivets, AO seams, micro-grain, and hatches."""
    h, w = img.shape[:2]
    rng = np.random.default_rng(seed)

    # Multi-scale aluminum/composite surface micro-grain + subtle oil streaking
    grain = fbm2d(h, w, base_freq=28, octaves=4, seed=seed + 11)
    streak = fbm2d(h, w, base_freq=14, octaves=3, seed=seed + 29)
    # Stretch streak longitudinally along fuselage (U)
    streak_dir = 0.65 * np.roll(streak, 3, axis=1) + 0.35 * streak
    micro = (grain - 0.5) * 0.045 + (streak_dir - 0.5) * 0.035
    img[:, :, :3] = np.clip(img[:, :, :3] + micro[:, :, None], 0.0, 1.0)
    height += (grain - 0.5) * 0.04

    # Set base ORM channels (R=AO, G=Roughness, B=Metallic)
    orm[:, :, 0] = np.clip(0.96 - (1.0 - grain) * 0.06, 0.0, 1.0)
    orm[:, :, 1] = np.clip(rough_base + (grain - 0.5) * 0.08 + (streak_dir - 0.5) * 0.05, 0.06, 0.96)
    orm[:, :, 2] = np.clip(metal_base, 0.0, 1.0)

    # Non-uniform aerospace station bulkheads + staggered longitudinal skin panels
    us_px = sorted({int(u * w) for u in station_us if 0 < int(u * w) < w - 2})
    vs_px = sorted({int(v * h) for v in stringer_vs if 0 < int(v * h) < h - 2})

    # Per-panel subtle tonal & roughness variation
    u_bounds = [0] + us_px + [w]
    v_bounds = [0] + vs_px + [h]
    for vi in range(len(v_bounds) - 1):
        y0, y1 = v_bounds[vi], v_bounds[vi + 1]
        for ui in range(len(u_bounds) - 1):
            x0, x1 = u_bounds[ui], u_bounds[ui + 1]
            # Stagger every other vertical seam cleanly
            if (vi + ui) % 3 == 0 and (x1 - x0) > 24:
                continue
            tone = rng.uniform(0.955, 1.045)
            r_j = rng.uniform(-0.03, 0.03)
            img[y0:y1, x0:x1, :3] *= tone
            orm[y0:y1, x0:x1, 1] = np.clip(orm[y0:y1, x0:x1, 1] + r_j, 0.06, 0.96)

    # Panel seams (recessed height, darkened AO, slightly rougher grime inside groove)
    for px in us_px:
        img[:, px:px + 2, :3] *= 0.72
        height[:, px:px + 2] = 0.22
        orm[:, px:px + 2, 0] *= 0.60
        orm[:, px:px + 2, 1] = np.clip(orm[:, px:px + 2, 1] + 0.14, 0.0, 1.0)
        # Double staggered rivet rows along station seams
        if px + 7 < w:
            ry = np.arange(6, h - 4, 14)
            img[ry, px + 5, :3] *= 0.85
            img[ry + 1, px + 6, :3] *= 0.85
            height[ry, px + 5] = 0.66
            height[ry + 1, px + 6] = 0.66
            orm[ry, px + 5, 2] = np.maximum(orm[ry, px + 5, 2], 0.45)

    for py in vs_px:
        img[py:py + 2, :, :3] *= 0.74
        height[py:py + 2, :] = 0.24
        orm[py:py + 2, :, 0] *= 0.62
        orm[py:py + 2, :, 1] = np.clip(orm[py:py + 2, :, 1] + 0.12, 0.0, 1.0)
        if py + 6 < h:
            rx = np.arange(8, w - 4, 16)
            img[py + 5, rx, :3] *= 0.86
            height[py + 5, rx] = 0.66

    # Service hatches, inspection doors, and fastener rings
    for (hu, hv, hw, hh) in hatches:
        x0 = max(2, int(hu * w))
        y0 = max(2, int(hv * h))
        x1 = min(w - 2, x0 + max(16, int(hw * w)))
        y1 = min(h - 2, y0 + max(12, int(hh * h)))
        img[y0:y1, x0:x1, :3] *= rng.uniform(0.92, 1.06)
        img[y0:y0 + 2, x0:x1, :3] *= 0.65
        img[y1 - 2:y1, x0:x1, :3] *= 0.65
        img[y0:y1, x0:x0 + 2, :3] *= 0.65
        img[y0:y1, x1 - 2:x1, :3] *= 0.65
        height[y0:y0 + 2, x0:x1] = 0.18
        height[y1 - 2:y1, x0:x1] = 0.18
        height[y0:y1, x0:x0 + 2] = 0.18
        height[y0:y1, x1 - 2:x1] = 0.18
        orm[y0:y0 + 2, x0:x1, 0] *= 0.55
        orm[y1 - 2:y1, x0:x1, 0] *= 0.55


def generate_airframe_pbr(
    out_dir: str,
    prefix: str,
    width: int = 2048,
    height_px: int = 1024,
    base_rgb=(0.28, 0.32, 0.24),
    camo_rgb=None,
    belly_rgb=None,
    stripe1_rgb=None,
    stripe2_rgb=None,
    stripe_vs: tuple[float, float] = (0.93, 0.57),
    registration: str | None = None,
    bort_number: str | None = None,
    red_star: bool = False,
    exhaust_zones: list[tuple[float, float, float, float, float]] | None = None,
    roughness_base: float = 0.34,
    metallic_base: float = 0.12,
    seed: int = 42,
):
    """Generates reference-grade 2048x1024 PBR Albedo, Normal, and ORM PNGs for an aircraft fuselage.

    Returns (albedo_path, normal_path, orm_path).
    """
    os.makedirs(out_dir, exist_ok=True)
    h, w = height_px, width
    img = np.ones((h, w, 4), dtype=np.float32)
    hmap = np.full((h, w), 0.5, dtype=np.float32)
    orm = np.ones((h, w, 4), dtype=np.float32)
    for c in range(3):
        img[:, :, c] = base_rgb[c]

    yy, xx = np.mgrid[0:h, 0:w]
    u = xx / float(w)
    v = yy / float(h)

    if camo_rgb is not None:
        camo_noise = fbm2d(h, w, base_freq=5, octaves=4, seed=seed + 3)
        camo_mask = np.clip((camo_noise - 0.48) * 14.0, 0.0, 1.0)
        for c in range(3):
            img[:, :, c] = img[:, :, c] * (1.0 - camo_mask) + camo_rgb[c] * camo_mask

    if belly_rgb is not None:
        belly_mask = np.clip(1.0 - np.abs(v - 0.75) / 0.17, 0.0, 1.0)
        belly_mask = belly_mask * belly_mask * (3.0 - 2.0 * belly_mask)
        for c in range(3):
            img[:, :, c] = img[:, :, c] * (1.0 - belly_mask) + belly_rgb[c] * belly_mask

    if stripe1_rgb is not None:
        for vc in stripe_vs:
            s1 = np.abs(v - vc) < 0.028
            for c in range(3):
                img[:, :, c] = np.where(s1, stripe1_rgb[c], img[:, :, c])
            if stripe2_rgb is not None:
                s2 = np.abs(v - (vc - 0.040)) < 0.010
                for c in range(3):
                    img[:, :, c] = np.where(s2, stripe2_rgb[c], img[:, :, c])

    # Authentic non-uniform station bulkheads & stringer lines
    stations = [0.06, 0.13, 0.21, 0.28, 0.36, 0.45, 0.54, 0.63, 0.71, 0.79, 0.87, 0.94]
    stringers = [0.08, 0.17, 0.26, 0.35, 0.46, 0.58, 0.68, 0.78, 0.88, 0.95]
    hatches = [
        (0.24, 0.14, 0.045, 0.055),
        (0.38, 0.40, 0.050, 0.065),
        (0.49, 0.20, 0.060, 0.050),
        (0.66, 0.34, 0.042, 0.050),
        (0.58, 0.84, 0.048, 0.055),
        (0.31, 0.72, 0.055, 0.045),
    ]
    _apply_aerospace_skin_detail(img, hmap, orm, stations, stringers, hatches, roughness_base, metallic_base, seed=seed)

    # Exhaust soot plumes (darken albedo, raise roughness to matte soot)
    if exhaust_zones is None:
        exhaust_zones = [(0.48, 0.22, 0.12, 0.10, 0.28)]
    for (eu, ev, su, sv, strength) in exhaust_zones:
        soot = np.exp(-((u - eu) / su) ** 2) * np.exp(-((v - ev) / sv) ** 2) * strength
        img[:, :, :3] *= (1.0 - soot[:, :, None])
        orm[:, :, 1] = np.clip(orm[:, :, 1] + soot * 0.85, 0.05, 0.98)

    # Crisp registration / bort / star markings on port & starboard flanks
    if registration:
        reg_col = (0.94, 0.92, 0.86) if sum(base_rgb) < 1.5 else (0.12, 0.14, 0.18)
        draw_stencil_text(img, registration, int(w * 0.18), int(h * 0.03), scale=4, color=reg_col)
        draw_stencil_text(img, registration, int(w * 0.18), int(h * 0.49), scale=4, color=reg_col)
    if bort_number:
        bort_col = (0.88, 0.16, 0.12)
        draw_stencil_text(img, bort_number, int(w * 0.56), int(h * 0.06), scale=6, color=bort_col)
        draw_stencil_text(img, bort_number, int(w * 0.56), int(h * 0.48), scale=6, color=bort_col)
    if red_star:
        draw_star_emblem(img, int(w * 0.26), int(h * 0.08), radius=24)
        draw_star_emblem(img, int(w * 0.26), int(h * 0.50), radius=24)

    img = np.clip(img, 0.0, 1.0)
    nrm = height_to_normal(hmap, strength=2.4)
    alb_path = save_png(os.path.join(out_dir, f"{prefix}_alb.png"), img, 'sRGB')
    nrm_path = save_png(os.path.join(out_dir, f"{prefix}_nrm.png"), nrm, 'Non-Color')
    orm_path = save_png(os.path.join(out_dir, f"{prefix}_orm.png"), orm, 'Non-Color')
    return alb_path, nrm_path, orm_path


def generate_hardware_pbr(
    out_dir: str,
    prefix: str,
    kind: str = "metal",
    base_rgb=(0.45, 0.48, 0.52),
    accent_rgb=(0.82, 0.14, 0.10),
    size: int = 512,
    seed: int = 99,
):
    """Generates PBR Albedo + Normal + ORM PNGs for rotors, tires, cowlings, or ordnance."""
    os.makedirs(out_dir, exist_ok=True)
    h = w = size
    img = np.ones((h, w, 4), dtype=np.float32)
    hmap = np.full((h, w), 0.5, dtype=np.float32)
    orm = np.ones((h, w, 4), dtype=np.float32)
    grain = fbm2d(h, w, base_freq=24, octaves=4, seed=seed)

    if kind == "tire":
        for c in range(3):
            img[:, :, c] = 0.085 + (grain - 0.5) * 0.03
        # Circumferential tread grooves
        for gx in range(0, w, w // 12):
            img[:, gx:gx + 4, :3] *= 0.65
            hmap[:, gx:gx + 4] = 0.20
        orm[:, :, 0] = 0.90
        orm[:, :, 1] = 0.88 + (grain - 0.5) * 0.08
        orm[:, :, 2] = 0.02
    elif kind == "rotor":
        for c in range(3):
            img[:, :, c] = base_rgb[c] + (grain - 0.5) * 0.04
        # Composite leading-edge titanium erosion strip along v=0..0.12 and tip warning bands
        img[:int(h * 0.12), :, :3] = np.clip(np.array([0.42, 0.44, 0.47]) + (grain[:int(h * 0.12), :, None] - 0.5) * 0.04, 0.0, 1.0)
        hmap[int(h * 0.12), :] = 0.30
        img[:, int(w * 0.89):int(w * 0.94), :3] = (0.90, 0.88, 0.82)
        img[:, int(w * 0.94):, :3] = accent_rgb[:3]
        orm[:, :, 0] = 0.95
        orm[:, :, 1] = 0.36 + (grain - 0.5) * 0.08
        orm[:, :, 2] = 0.18
        orm[:int(h * 0.12), :, 2] = 0.72
    else:
        # Brushed aerospace metal / painted hardware
        streak = 0.7 * np.roll(grain, 4, axis=1) + 0.3 * grain
        for c in range(3):
            img[:, :, c] = base_rgb[c] + (streak - 0.5) * 0.06
        hmap = 0.45 + streak * 0.12
        orm[:, :, 0] = 0.94
        orm[:, :, 1] = 0.38 + (streak - 0.5) * 0.12
        orm[:, :, 2] = 0.72 if kind == "metal" else 0.25

    img = np.clip(img, 0.0, 1.0)
    nrm = height_to_normal(hmap, strength=2.2)
    alb_path = save_png(os.path.join(out_dir, f"{prefix}_alb.png"), img, 'sRGB')
    nrm_path = save_png(os.path.join(out_dir, f"{prefix}_nrm.png"), nrm, 'Non-Color')
    orm_path = save_png(os.path.join(out_dir, f"{prefix}_orm.png"), orm, 'Non-Color')
    return alb_path, nrm_path, orm_path


# Backward-compatible NumPy generators upgraded away from uniform 18x12 grids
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
    """Generates a 2048x1024 organic weathered military livery with staggered aerospace panels & optional normal map."""
    img = np.ones((h, w, 4), dtype=np.float32)
    hmap = np.full((h, w), 0.5, dtype=np.float32)
    orm = np.ones((h, w, 4), dtype=np.float32)
    for c in range(3):
        img[:, :, c] = base_rgb[c]

    yy, xx = np.mgrid[0:h, 0:w]
    v = yy / float(h)
    u = xx / float(w)

    if patch_rgb is not None:
        camo_noise = fbm2d(h, w, base_freq=5, octaves=4, seed=seed + 3)
        camo_mask = np.clip((camo_noise - 0.48) * 14.0, 0.0, 1.0)
        for c in range(3):
            img[:, :, c] = img[:, :, c] * (1.0 - camo_mask) + patch_rgb[c] * camo_mask

    if belly_rgb is not None:
        belly_mask = np.clip(1.0 - np.abs(v - 0.75) / 0.17, 0.0, 1.0)
        belly_mask = belly_mask * belly_mask * (3.0 - 2.0 * belly_mask)
        for c in range(3):
            img[:, :, c] = img[:, :, c] * (1.0 - belly_mask) + belly_rgb[c] * belly_mask

    if panel_lines:
        stations = [0.07, 0.14, 0.23, 0.31, 0.40, 0.49, 0.57, 0.66, 0.74, 0.83, 0.91]
        stringers = [0.09, 0.19, 0.28, 0.38, 0.49, 0.60, 0.71, 0.81, 0.91]
        hatches = [(0.26, 0.16, 0.04, 0.05), (0.46, 0.38, 0.05, 0.06), (0.64, 0.24, 0.04, 0.05)]
        _apply_aerospace_skin_detail(img, hmap, orm, stations, stringers, hatches, 0.58, 0.12, seed=seed)

    soot = np.exp(-((u - 0.48) / 0.13) ** 2) * np.exp(-((v - 0.22) / 0.11) ** 2) * 0.26
    img[:, :, :3] *= (1.0 - soot[:, :, None])
    img = np.clip(img, 0.0, 1.0)
    if return_normal:
        return img, height_to_normal(hmap, strength=2.6)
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
    """Generates a 2048x1024 glossy civil livery with cheat-lines, belly tone, staggered seams & rivets."""
    img = np.ones((h, w, 4), dtype=np.float32)
    hmap = np.full((h, w), 0.5, dtype=np.float32)
    orm = np.ones((h, w, 4), dtype=np.float32)
    for c in range(3):
        img[:, :, c] = base_rgb[c]
    yy, _ = np.mgrid[0:h, 0:w]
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
    stations = [0.09, 0.18, 0.29, 0.41, 0.52, 0.64, 0.76, 0.88]
    stringers = [0.12, 0.25, 0.39, 0.52, 0.66, 0.80, 0.92]
    _apply_aerospace_skin_detail(img, hmap, orm, stations, stringers, [(0.42, 0.18, 0.04, 0.04)], 0.24, 0.08, seed=77)
    img = np.clip(img, 0.0, 1.0)
    if return_normal:
        return img, height_to_normal(hmap, strength=1.8)
    return img
