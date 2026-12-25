"""Cycles 4.2 LTS Ambient Occlusion baker & non-overlapping UV packer for Mi-24V Hind.

Uses OPTIX GPU acceleration (with automatic CUDA -> CPU fallback), OpenImageDenoise,
margin >= 6 px, single-pass proxy baking (zero GPU VRAM spikes), and composites baked AO
directly into ORM R-channel and subtly into albedo crevices using pure NumPy.
"""

from __future__ import annotations

import math
import os
import bmesh
import bpy
import numpy as np


def _set_cycles_device(device_mode: str, samples: int = 24) -> str:
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.025
    scene.cycles.use_denoising = True
    if hasattr(scene.cycles, "denoiser"):
        scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    if hasattr(scene.cycles, "denoising_use_gpu"):
        scene.cycles.denoising_use_gpu = False
    if hasattr(scene.cycles, "use_auto_tile"):
        scene.cycles.use_auto_tile = False

    scene.world = scene.world or bpy.data.worlds.new("BakeWorld")
    scene.world.light_settings.distance = 0.85
    scene.cycles.max_bounces = 1
    scene.cycles.diffuse_bounces = 1
    scene.cycles.glossy_bounces = 0

    if device_mode == 'CPU':
        scene.cycles.device = 'CPU'
        return 'CPU'

    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = device_mode
        prefs.get_devices()
        devs = [d for d in prefs.devices if d.type == device_mode]
        if devs:
            for d in prefs.devices:
                d.use = (d.type == device_mode)
            scene.cycles.device = 'GPU'
            return device_mode
    except Exception:
        pass
    scene.cycles.device = 'CPU'
    return 'CPU'


def pack_islands_into_rect(
    obj: bpy.types.Object,
    u0: float,
    v0: float,
    u1: float,
    v1: float,
    angle_limit_deg: float = 66.0,
    island_margin: float = 0.015,
    face_filter=None,
) -> None:
    """Smart-UV-projects selected faces of `obj` and maps them cleanly into [u0,u1]x[v0,v1]."""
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
    sel_count = 0
    for f in bm.faces:
        flag = True if face_filter is None else bool(face_filter(f))
        f.select = flag
        if flag:
            sel_count += 1
    bmesh.update_edit_mesh(mesh)

    if sel_count == 0:
        bpy.ops.object.mode_set(mode='OBJECT')
        obj.select_set(False)
        return

    try:
        bpy.ops.uv.smart_project(
            angle_limit=math.radians(angle_limit_deg),
            island_margin=island_margin,
            correct_aspect=True,
        )
    except Exception:
        pass

    bm = bmesh.from_edit_mesh(mesh)
    uv_layer = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")
    min_u, min_v = 1e9, 1e9
    max_u, max_v = -1e9, -1e9
    for f in bm.faces:
        if not f.select:
            continue
        for lp in f.loops:
            uv = lp[uv_layer].uv
            min_u = min(min_u, uv.x)
            min_v = min(min_v, uv.y)
            max_u = max(max_u, uv.x)
            max_v = max(max_v, uv.y)

    du = max(max_u - min_u, 1e-5)
    dv = max(max_v - min_v, 1e-5)
    pad_u = (u1 - u0) * 0.025
    pad_v = (v1 - v0) * 0.025
    tu0, tu1 = u0 + pad_u, u1 - pad_u
    tv0, tv1 = v0 + pad_v, v1 - pad_v
    su = tu1 - tu0
    sv = tv1 - tv0

    for f in bm.faces:
        if not f.select:
            continue
        for lp in f.loops:
            uv = lp[uv_layer].uv
            lp[uv_layer].uv = (
                tu0 + ((uv.x - min_u) / du) * su,
                tv0 + ((uv.y - min_v) / dv) * sv,
            )

    bmesh.update_edit_mesh(mesh)
    bpy.ops.object.mode_set(mode='OBJECT')
    obj.select_set(False)


def allocate_grid_rects(
    base_rect: tuple[float, float, float, float],
    count: int,
    margin: float = 0.010,
) -> list[tuple[float, float, float, float]]:
    """Subdivides a base UV rect into `count` non-overlapping sub-rects with >= margin."""
    u0, v0, u1, v1 = base_rect
    cols = max(1, math.ceil(math.sqrt(count)))
    rows = max(1, math.ceil(count / float(cols)))
    cw = (u1 - u0) / float(cols)
    rh = (v1 - v0) / float(rows)
    mu = min(margin, cw * 0.15)
    mv = min(margin, rh * 0.15)
    out = []
    for idx in range(count):
        r = idx // cols
        c = idx % cols
        su0 = u0 + c * cw + mu
        sv0 = v0 + r * rh + mv
        su1 = u0 + (c + 1) * cw - mu
        sv1 = v0 + (r + 1) * rh - mv
        out.append((su0, sv0, su1, sv1))
    return out


def _build_ao_proxy_mesh(
    name: str,
    objects: list[bpy.types.Object],
    target_mat: bpy.types.Material,
    bake_img: bpy.types.Image,
) -> tuple[bpy.types.Object, bpy.types.Material]:
    """Merges only polygons using `target_mat` from `objects` into a single world-space proxy mesh."""
    bm_proxy = bmesh.new()
    uv_dst = bm_proxy.loops.layers.uv.new("UVMap")
    depsgraph = bpy.context.evaluated_depsgraph_get()

    for obj in objects:
        if obj is None or obj.type != 'MESH' or len(obj.data.polygons) == 0:
            continue
        mat_indices = {i for i, m in enumerate(obj.data.materials) if m == target_mat}
        if not mat_indices:
            continue
        eval_obj = obj.evaluated_get(depsgraph)
        me = eval_obj.data
        bm_src = bmesh.new()
        bm_src.from_mesh(me)
        bmesh.ops.transform(bm_src, matrix=obj.matrix_world, verts=bm_src.verts)
        uv_src = bm_src.loops.layers.uv.get("UVMap")
        vmap = {}
        for f in bm_src.faces:
            if f.material_index not in mat_indices:
                continue
            f_verts = []
            for v in f.verts:
                nv = vmap.get(v)
                if nv is None:
                    nv = bm_proxy.verts.new(v.co)
                    vmap[v] = nv
                f_verts.append(nv)
            try:
                nf = bm_proxy.faces.new(f_verts)
                if uv_src is not None:
                    for lp_d, lp_s in zip(nf.loops, f.loops):
                        lp_d[uv_dst].uv = lp_s[uv_src].uv
            except ValueError:
                pass
        bm_src.free()

    bm_proxy.normal_update()
    proxy_mesh = bpy.data.meshes.new(f"__tmp_mesh_{name}")
    bm_proxy.to_mesh(proxy_mesh)
    bm_proxy.free()

    # Lightweight clay bake material (does NOT load 4K albedo/normal onto GPU!)
    bake_mat = bpy.data.materials.new(f"__tmp_mat_{name}")
    bake_mat.use_nodes = True
    nt = bake_mat.node_tree
    tn = nt.nodes.new("ShaderNodeTexImage")
    tn.image = bake_img
    tn.select = True
    nt.nodes.active = tn
    proxy_mesh.materials.append(bake_mat)

    proxy_obj = bpy.data.objects.new(f"__tmp_obj_{name}", proxy_mesh)
    bpy.context.collection.objects.link(proxy_obj)
    return proxy_obj, bake_mat


def _bake_ao_image(
    name: str,
    width: int,
    height: int,
    objects: list[bpy.types.Object],
    target_mat: bpy.types.Material,
    margin_px: int = 8,
    samples: int = 24,
) -> np.ndarray | None:
    """Bakes Cycles AO for `objects` via a single-pass world-space proxy mesh."""
    valid_objs = [o for o in objects if o is not None and o.type == 'MESH' and len(o.data.polygons) > 0]
    if not valid_objs:
        return None

    img_name = f"__tmp_ao_{name}"
    old = bpy.data.images.get(img_name)
    if old is not None:
        bpy.data.images.remove(old)
    ao_img = bpy.data.images.new(img_name, width=width, height=height, alpha=False, float_buffer=False)
    ao_img.colorspace_settings.name = 'Non-Color'

    proxy_obj, bake_mat = _build_ao_proxy_mesh(name, valid_objs, target_mat, ao_img)
    if len(proxy_obj.data.polygons) == 0:
        bpy.data.objects.remove(proxy_obj, do_unlink=True)
        bpy.data.materials.remove(bake_mat)
        bpy.data.images.remove(ao_img)
        return None

    # Hide original target objects from render during proxy bake so they don't self-shadow duplicate faces,
    # while keeping all non-target geometry (glass excluded) as real occluders!
    # Also temporarily assign a lightweight clay material to non-target occluders so Cycles never uploads 4K textures to GPU!
    prev_hide = {}
    for o in valid_objs:
        prev_hide[o.name] = o.hide_render
        o.hide_render = True
    glass_hidden = []
    saved_occ_mats = []
    occ_clay = bpy.data.materials.new(f"__tmp_occ_{name}")
    occ_clay.use_nodes = True
    for o in bpy.data.objects:
        if o.type == 'MESH' and o != proxy_obj and not o.hide_render:
            ln = o.name.lower()
            if ("glass" in ln or "combiner" in ln or "visor" in ln) and ("frame" not in ln):
                o.hide_render = True
                glass_hidden.append(o)
            else:
                old_mats = list(o.data.materials)
                if old_mats:
                    saved_occ_mats.append((o, old_mats))
                    for si in range(len(old_mats)):
                        o.data.materials[si] = occ_clay

    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='DESELECT')
    proxy_obj.hide_render = False
    proxy_obj.select_set(True)
    bpy.context.view_layer.objects.active = proxy_obj

    ao_arr = None
    for mode in ('OPTIX', 'CUDA', 'CPU'):
        used = _set_cycles_device(mode, samples=samples)
        # Clear bake image to sentinel 0.0 before each attempt
        ao_img.pixels.foreach_set(np.zeros(width * height * 4, dtype=np.float32))
        try:
            bpy.ops.object.bake(
                type='AO',
                margin=margin_px,
                use_clear=True,
                use_selected_to_active=False,
            )
            buf = np.empty(width * height * 4, dtype=np.float32)
            ao_img.pixels.foreach_get(buf)
            rgba = buf.reshape((height, width, 4))
            cand = np.flipud(rgba[:, :, 0]).copy()
            # Guard against silent GPU OOM leaving an unbaked/black image!
            if float(cand.max()) > 0.35 and float(cand.mean()) > 0.02:
                ao_arr = cand
                print(f"[mi24_bake] Baked {name} AO ({width}x{height}) on {used} (min={cand.min():.2f}, mean={cand.mean():.2f}, max={cand.max():.2f})")
                break
            else:
                print(f"[mi24_bake] {used} bake produced blank output for {name}; retrying next backend...")
        except Exception as ex:
            print(f"[mi24_bake] {used} bake attempt failed for {name}: {ex}")

    for o, old_mats in saved_occ_mats:
        for si, m in enumerate(old_mats):
            o.data.materials[si] = m
    bpy.data.materials.remove(occ_clay)
    for o in valid_objs:
        o.hide_render = prev_hide[o.name]
    for o in glass_hidden:
        o.hide_render = False

    proxy_obj.select_set(False)
    pmesh = proxy_obj.data
    bpy.data.objects.remove(proxy_obj, do_unlink=True)
    bpy.data.meshes.remove(pmesh)
    bpy.data.materials.remove(bake_mat)
    bpy.data.images.remove(ao_img)
    return ao_arr


def _composite_ao_into_maps(
    alb_path: str,
    orm_path: str,
    ao_arr: np.ndarray,
    crevice_strength: float = 0.38,
) -> None:
    """Multiplies baked AO (H_ao, W_ao) into ORM R channel and subtly into albedo crevices."""
    def _load_png_np(p: str, colorspace: str) -> np.ndarray:
        im = bpy.data.images.load(os.path.abspath(p), check_existing=False)
        im.colorspace_settings.name = colorspace
        w, h = im.size[0], im.size[1]
        buf = np.empty(w * h * 4, dtype=np.float32)
        im.pixels.foreach_get(buf)
        bpy.data.images.remove(im)
        return np.flipud(buf.reshape((h, w, 4))).copy()

    def _save_png_np(p: str, arr: np.ndarray, colorspace: str) -> None:
        h, w = arr.shape[:2]
        im = bpy.data.images.new("__tmp_comp", width=w, height=h, alpha=True, float_buffer=False)
        im.colorspace_settings.name = colorspace
        im.pixels.foreach_set(np.flipud(np.clip(arr, 0.0, 1.0)).astype(np.float32).ravel())
        im.filepath_raw = os.path.abspath(p)
        im.file_format = 'PNG'
        im.save()
        bpy.data.images.remove(im)

    def _resize_bilinear(arr2d: np.ndarray, th: int, tw: int) -> np.ndarray:
        sh, sw = arr2d.shape
        if (sh, sw) == (th, tw):
            return arr2d
        yi = np.linspace(0, sh - 1, th)
        xi = np.linspace(0, sw - 1, tw)
        y0 = np.floor(yi).astype(np.int32)
        x0 = np.floor(xi).astype(np.int32)
        y1 = np.minimum(y0 + 1, sh - 1)
        x1 = np.minimum(x0 + 1, sw - 1)
        fy = (yi - y0)[:, None]
        fx = (xi - x0)[None, :]
        v00 = arr2d[y0[:, None], x0[None, :]]
        v10 = arr2d[y0[:, None], x1[None, :]]
        v01 = arr2d[y1[:, None], x0[None, :]]
        v11 = arr2d[y1[:, None], x1[None, :]]
        return (v00 * (1 - fx) + v10 * fx) * (1 - fy) + (v01 * (1 - fx) + v11 * fx) * fy

    # Keep unbaked outside-island gutter pixels (== 0.0) at 1.0 so they never darken edges
    unbaked = ao_arr < 0.01
    ao_clean = np.where(unbaked, 1.0, np.clip(np.power(np.clip(ao_arr, 0.0, 1.0), 1.10), 0.22, 1.0))

    orm = _load_png_np(orm_path, 'Non-Color')
    ao_orm = _resize_bilinear(ao_clean, orm.shape[0], orm.shape[1])
    orm[:, :, 0] = np.clip(orm[:, :, 0] * ao_orm, 0.0, 1.0)
    _save_png_np(orm_path, orm, 'Non-Color')

    alb = _load_png_np(alb_path, 'sRGB')
    ao_alb = _resize_bilinear(ao_clean, alb.shape[0], alb.shape[1])
    crev = (1.0 - crevice_strength) + crevice_strength * ao_alb
    alb[:, :, :3] = np.clip(alb[:, :, :3] * crev[:, :, None], 0.0, 1.0)
    _save_png_np(alb_path, alb, 'sRGB')


def run_ao_bake_pipeline(
    hull_objs: list[bpy.types.Object],
    hull_mat: bpy.types.Material,
    hull_paths: tuple[str, str, str],
    struct_objs: list[bpy.types.Object],
    struct_mat: bpy.types.Material,
    struct_paths: tuple[str, str, str],
    panel_objs: list[bpy.types.Object],
    panel_mat: bpy.types.Material,
    panel_paths: tuple[str, str, str, str],
    samples: int = 24,
) -> None:
    """Runs Cycles AO bakes and composites AO into ORM R + Albedo for exterior hull & cockpit."""
    ao_struct = _bake_ao_image("cockpit_struct", 1024, 512, struct_objs, struct_mat, margin_px=6, samples=samples)
    if ao_struct is not None:
        _composite_ao_into_maps(struct_paths[0], struct_paths[2], ao_struct, crevice_strength=0.38)
        print("[mi24_bake] Composited AO into mi24_cockpit_struct")

    ao_panel = _bake_ao_image("cockpit_panels", 1024, 512, panel_objs, panel_mat, margin_px=6, samples=samples)
    if ao_panel is not None:
        _composite_ao_into_maps(panel_paths[0], panel_paths[2], ao_panel, crevice_strength=0.22)
        print("[mi24_bake] Composited AO into mi24_cockpit_panels")

    ao_hull = _bake_ao_image("exterior_hull", 1024, 512, hull_objs, hull_mat, margin_px=8, samples=samples)
    if ao_hull is not None:
        _composite_ao_into_maps(hull_paths[0], hull_paths[2], ao_hull, crevice_strength=0.35)
        print("[mi24_bake] Composited AO into mi24_hull")

    for img in bpy.data.images:
        if img.filepath:
            try:
                img.reload()
            except Exception:
                pass
