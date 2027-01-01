"""Shared AC3D (.ac) importer, FlightGear-to-Blender coordinate leveling, PBR texture upgrade,
inward cabin liner builder, and quantitative swept-volume telemetry helpers for Blender 4.2 LTS.

All coordinate transforms are right-handed (det = +1) mapping AC3D (+X aft, +Y up, +Z port)
to repo Blender convention (+X starboard, +Y forward, +Z up, Z = 0 ground plane).
"""

from __future__ import annotations

import json
import math
import os
import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix

import heli_lib as H
import heli_weathered_tex as W


def parse_ac3d(filepath: str) -> tuple[list[dict], list[dict]]:
    """Parses an AC3D (.ac) file into parsed material dicts + flat mesh dicts with world matrices."""
    mats: list[dict] = []
    meshes: list[dict] = []

    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
        lines = [ln.strip() for ln in f]

    idx = 0
    n_lines = len(lines)

    def parse_mat_line(ln: str) -> dict:
        parts = ln.split()
        name = parts[1].strip('"') if len(parts) > 1 else "mat"
        d = {"name": name, "rgb": (0.8, 0.8, 0.8), "spec": (0.3, 0.3, 0.3), "shi": 32.0, "trans": 0.0}
        i = 2
        while i < len(parts):
            tok = parts[i]
            if tok == "rgb" and i + 3 < len(parts):
                d["rgb"] = (float(parts[i + 1]), float(parts[i + 2]), float(parts[i + 3]))
                i += 4
            elif tok == "spec" and i + 3 < len(parts):
                d["spec"] = (float(parts[i + 1]), float(parts[i + 2]), float(parts[i + 3]))
                i += 4
            elif tok == "shi" and i + 1 < len(parts):
                d["shi"] = float(parts[i + 1])
                i += 2
            elif tok == "trans" and i + 1 < len(parts):
                d["trans"] = float(parts[i + 1])
                i += 2
            else:
                i += 1
        return d

    def read_object(parent_mat: Matrix) -> None:
        nonlocal idx
        header = lines[idx]
        idx += 1
        obj_type = header.split()[1] if len(header.split()) > 1 else "poly"
        name = ""
        tex = ""
        crease = 36.0
        loc = Vector((0.0, 0.0, 0.0))
        rot_m = Matrix.Identity(3)
        verts: list[Vector] = []
        surfs: list[dict] = []
        kids = 0

        while idx < n_lines:
            ln = lines[idx]
            idx += 1
            if not ln:
                continue
            if ln.startswith("name "):
                name = ln[5:].strip('"')
            elif ln.startswith("texture "):
                tex = ln[8:].strip('"')
            elif ln.startswith("crease "):
                try:
                    crease = float(ln.split()[1])
                except ValueError:
                    pass
            elif ln.startswith("loc "):
                p = [float(x) for x in ln.split()[1:4]]
                loc = Vector(p)
            elif ln.startswith("rot "):
                p = [float(x) for x in ln.split()[1:10]]
                rot_m = Matrix((p[0:3], p[3:6], p[6:9]))
            elif ln.startswith("numvert "):
                nv = int(ln.split()[1])
                for _ in range(nv):
                    vp = lines[idx].split()
                    idx += 1
                    verts.append(Vector((float(vp[0]), float(vp[1]), float(vp[2]))))
            elif ln.startswith("numsurf "):
                ns = int(ln.split()[1])
                for _ in range(ns):
                    flags = 0
                    mat_i = 0
                    refs = []
                    while idx < n_lines:
                        sl = lines[idx]
                        idx += 1
                        if sl.startswith("SURF "):
                            flags = int(sl.split()[1], 16)
                        elif sl.startswith("mat "):
                            mat_i = int(sl.split()[1])
                        elif sl.startswith("refs "):
                            nr = int(sl.split()[1])
                            for _ in range(nr):
                                rp = lines[idx].split()
                                idx += 1
                                refs.append((int(rp[0]), float(rp[1]), float(rp[2])))
                            break
                    if (flags & 0x0F) == 0 and len(refs) >= 3:
                        surfs.append({"flags": flags, "mat": mat_i, "refs": refs})
            elif ln.startswith("kids "):
                kids = int(ln.split()[1])
                break

        local_m = rot_m.to_4x4()
        local_m.translation = loc
        world_m = parent_mat @ local_m

        if verts and surfs:
            meshes.append({
                "name": name or f"ac_obj_{len(meshes)}",
                "type": obj_type,
                "tex": tex,
                "crease": crease,
                "world_m": world_m,
                "verts": verts,
                "surfs": surfs,
            })

        for _ in range(kids):
            while idx < n_lines and not lines[idx].startswith("OBJECT "):
                idx += 1
            if idx < n_lines:
                read_object(world_m)

    while idx < n_lines:
        ln = lines[idx]
        if ln.startswith("MATERIAL "):
            mats.append(parse_mat_line(ln))
            idx += 1
        elif ln.startswith("OBJECT "):
            read_object(Matrix.Identity(4))
        else:
            idx += 1

    return mats, meshes


def ac_to_blender_pt(
    v: Vector,
    x_hub: float,
    y_ground: float,
    scale: float = 1.0,
    level_rad: float = 0.0,
    z_hub: float = 0.0,
) -> Vector:
    """Right-handed (det=+1) AC3D (+X aft, +Y up, +Z port) -> Blender (+X stbd, +Y fwd, +Z up)."""
    y_fwd = -(v.x - x_hub)
    z_up = v.y
    if abs(level_rad) > 1e-8:
        c = math.cos(level_rad)
        s = math.sin(level_rad)
        y_rot = y_fwd * c - z_up * s
        z_rot = y_fwd * s + z_up * c
    else:
        y_rot = y_fwd
        z_rot = z_up
    return Vector((
        -(v.z - z_hub) * scale,
        y_rot * scale,
        (z_rot - y_ground) * scale,
    ))


def build_mesh_from_ac(
    rec: dict,
    obj_name: str,
    x_hub: float,
    y_ground: float,
    scale: float,
    mat,
    parent=None,
    pivot_bl: Vector | None = None,
    double_sided_force: bool = False,
    smooth_angle_deg: float = 36.0,
    level_rad: float = 0.0,
    z_hub: float = 0.0,
    face_filter=None,
    point_xform=None,
    recalc_normals: bool = True,
):
    """Builds a validated, edge-split Blender mesh object from a parsed AC3D record."""
    wm = rec["world_m"]
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    bl_verts = []
    for v in rec["verts"]:
        vw = wm @ v
        p = ac_to_blender_pt(vw, x_hub, y_ground, scale, level_rad=level_rad, z_hub=z_hub)
        if point_xform is not None:
            p = point_xform(p)
        if pivot_bl is not None:
            p = p - pivot_bl
        bl_verts.append(bm.verts.new(p))
    bm.verts.ensure_lookup_table()

    seen_faces = set()
    for sf in rec["surfs"]:
        refs = sf["refs"]
        clean_refs = []
        used = set()
        for vi, u, vv in refs:
            if vi not in used and 0 <= vi < len(bl_verts):
                used.add(vi)
                clean_refs.append((vi, u, vv))
        if len(clean_refs) < 3:
            continue
        f_verts = [bl_verts[r[0]] for r in clean_refs]
        if face_filter is not None:
            ctr = sum((v.co for v in f_verts), Vector((0.0, 0.0, 0.0))) / len(f_verts)
            if not face_filter(ctr, sf):
                continue
        key = tuple(sorted(r[0] for r in clean_refs))
        is_smooth = bool(sf["flags"] & 0x10)
        if key not in seen_faces:
            try:
                f = bm.faces.new(f_verts)
                f.smooth = is_smooth
                for lp, (_, u, vv) in zip(f.loops, clean_refs):
                    lp[uv_layer].uv = (u, vv)
                seen_faces.add(key)
            except ValueError:
                pass
        if double_sided_force:
            rev_verts = [bm.verts.new(v.co) for v in reversed(f_verts)]
            try:
                fr = bm.faces.new(rev_verts)
                fr.smooth = is_smooth
                for lp, (_, u, vv) in zip(fr.loops, reversed(clean_refs)):
                    lp[uv_layer].uv = (u, vv)
            except ValueError:
                pass

    if len(bm.faces) == 0:
        bm.free()
        return None

    if recalc_normals and not double_sided_force:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new(obj_name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.validate(verbose=False, clean_customdata=False)
    mesh.update()

    obj = bpy.data.objects.new(obj_name, mesh)
    bpy.context.collection.objects.link(obj)
    if parent is not None:
        obj.parent = parent
    if mat is not None:
        obj.data.materials.append(mat)

    if smooth_angle_deg is not None and len(obj.data.polygons) > 0:
        mod = obj.modifiers.new("EdgeSplit", 'EDGE_SPLIT')
        mod.use_edge_angle = True
        mod.split_angle = math.radians(smooth_angle_deg)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier=mod.name)

    return obj


def load_image_np(filepath: str) -> np.ndarray:
    """Loads any Blender-supported image (PNG/JPG) into a top-down (H, W, 4) float32 [0..1] array."""
    img = bpy.data.images.load(filepath, check_existing=False)
    w, h = img.size[0], img.size[1]
    arr = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(arr)
    bpy.data.images.remove(img)
    return np.flipud(arr.reshape((h, w, 4))).copy()


def upgrade_diffuse_to_pbr(
    diffuse_path: str,
    out_dir: str,
    prefix: str,
    normal_src_path: str | None = None,
    paint_rough: float = 0.24,
    dark_rough: float = 0.48,
    metal_rough: float = 0.28,
    seed: int = 101,
    max_dim: int = 2048,
) -> tuple[str, str, str]:
    """Upgrades a FlightGear diffuse map (+ optional normal map) into PBR Albedo / Normal / ORM."""
    os.makedirs(out_dir, exist_ok=True)
    src = load_image_np(diffuse_path)
    h, w = src.shape[:2]
    if max(h, w) > max_dim:
        sc = max_dim / float(max(h, w))
        nh, nw = max(64, int(round(h * sc))), max(64, int(round(w * sc)))
        ys = np.linspace(0, h - 1, nh).astype(np.int32)
        xs = np.linspace(0, w - 1, nw).astype(np.int32)
        src = src[np.ix_(ys, xs)]
        h, w = nh, nw

    rgb = np.clip(src[:, :, :3], 0.0, 1.0).copy()
    r, g, b = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    sat = np.maximum(np.maximum(r, g), b) - np.minimum(np.minimum(r, g), b)

    is_dark = lum < 0.16
    is_metal_grey = (lum >= 0.45) & (lum <= 0.84) & (sat < 0.10)

    grain_fine = W.fbm2d(h, w, base_freq=26, octaves=4, seed=seed)
    grain_broad = W.fbm2d(h, w, base_freq=7, octaves=3, seed=seed + 1)

    if normal_src_path and os.path.exists(normal_src_path):
        nrm_fg = load_image_np(normal_src_path)
        if nrm_fg.shape[:2] != (h, w):
            ys = np.linspace(0, nrm_fg.shape[0] - 1, h).astype(np.int32)
            xs = np.linspace(0, nrm_fg.shape[1] - 1, w).astype(np.int32)
            nrm_fg = nrm_fg[np.ix_(ys, xs)]
        nx = nrm_fg[:, :, 0] - 0.5
        ny = nrm_fg[:, :, 1] - 0.5
        edge_mag = np.clip(np.sqrt(nx * nx + ny * ny) * 3.8, 0.0, 1.0)
        micro = W.height_to_normal(grain_fine * 0.24 + grain_broad * 0.16, strength=0.85, rgba=True)
        nrm_out = np.ones((h, w, 4), dtype=np.float32)
        nrm_out[:, :, 0] = np.clip(nrm_fg[:, :, 0] + (micro[:, :, 0] - 0.5) * 0.35, 0.0, 1.0)
        nrm_out[:, :, 1] = np.clip(nrm_fg[:, :, 1] + (micro[:, :, 1] - 0.5) * 0.35, 0.0, 1.0)
        nrm_out[:, :, 2] = np.clip(nrm_fg[:, :, 2], 0.5, 1.0)
    else:
        # Derive subtle panel/seam normal relief from luminance gradients + micro skin grain
        gx = np.abs(np.roll(lum, -1, axis=1) - np.roll(lum, 1, axis=1))
        gy = np.abs(np.roll(lum, -1, axis=0) - np.roll(lum, 1, axis=0))
        edge_mag = np.clip(np.sqrt(gx * gx + gy * gy) * 4.5, 0.0, 1.0)
        hmap = np.clip(0.50 + (grain_fine - 0.5) * 0.18 + (grain_broad - 0.5) * 0.12 - edge_mag * 0.18, 0.0, 1.0)
        nrm_out = W.height_to_normal(hmap, strength=1.4, rgba=True)

    crevice = 1.0 - edge_mag * 0.24
    tonal = 0.965 + 0.050 * grain_broad + (grain_fine - 0.5) * 0.025
    rgb = np.clip(rgb * (tonal * crevice)[:, :, None], 0.0, 1.0)

    alb_out = np.ones((h, w, 4), dtype=np.float32)
    alb_out[:, :, :3] = rgb

    orm = np.ones((h, w, 4), dtype=np.float32)
    orm[:, :, 0] = np.clip(1.0 - edge_mag * 0.38 - (1.0 - grain_broad) * 0.06, 0.45, 1.0)
    rough = np.where(
        is_dark,
        dark_rough + (grain_fine - 0.5) * 0.09,
        np.where(
            is_metal_grey,
            metal_rough + (grain_fine - 0.5) * 0.08,
            paint_rough + (grain_fine - 0.5) * 0.06 + edge_mag * 0.20,
        ),
    )
    metal = np.where(is_metal_grey, 0.78, np.where(is_dark, 0.20, 0.07))
    orm[:, :, 1] = np.clip(rough, 0.12, 0.94)
    orm[:, :, 2] = np.clip(metal, 0.0, 0.95)

    return (
        W.write_png(os.path.join(out_dir, f"{prefix}_alb.png"), alb_out),
        W.write_png(os.path.join(out_dir, f"{prefix}_nrm.png"), nrm_out),
        W.write_png(os.path.join(out_dir, f"{prefix}_orm.png"), orm),
    )


def make_inward_cabin_liner(
    src_objs: list,
    mat_liner,
    parent,
    name: str,
    y_range: tuple[float, float],
    z_range: tuple[float, float],
    x_abs_max: float = 0.95,
    offset_m: float = 0.012,
    split_deg: float = 32.0,
):
    """Duplicates opaque cabin/door shell faces inward and flips normals so Godot CULL_BACK
    shows solid matte pillars, sills, and frames from inside the user's cockpit."""
    bm = bmesh.new()
    y0, y1 = y_range
    z0, z1 = z_range
    for obj in src_objs:
        if obj is None or obj.type != 'MESH':
            continue
        mw = obj.matrix_world
        bm_tmp = bmesh.new()
        bm_tmp.from_mesh(obj.data)
        bm_tmp.transform(mw)
        bm_tmp.normal_update()
        for f in bm_tmp.faces:
            c = f.calc_center_median()
            if not (y0 <= c.y <= y1 and z0 <= c.z <= z1 and abs(c.x) <= x_abs_max):
                continue
            n = f.normal
            if n.length < 1e-6:
                continue
            pts = [v.co - n * offset_m for v in reversed(f.verts)]
            try:
                nv = [bm.verts.new(p) for p in pts]
                nf = bm.faces.new(nv)
                nf.smooth = f.smooth
            except ValueError:
                pass
        bm_tmp.free()

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.002)
    uv_layer = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        for lp in f.loops:
            p = lp.vert.co
            lp[uv_layer].uv = (p.y * 1.4, p.z * 1.4)

    m = bpy.data.meshes.new(name)
    bm.to_mesh(m)
    bm.free()
    m.validate(verbose=False, clean_customdata=False)
    m.update()

    liner = bpy.data.objects.new(name, m)
    bpy.context.collection.objects.link(liner)
    liner.parent = parent
    liner.data.materials.append(mat_liner)
    if len(liner.data.polygons) > 0:
        mod = liner.modifiers.new("EdgeSplit", 'EDGE_SPLIT')
        mod.use_edge_angle = True
        mod.split_angle = math.radians(split_deg)
        bpy.context.view_layer.objects.active = liner
        bpy.ops.object.modifier_apply(modifier=mod.name)
    return liner


def compute_and_save_telemetry(
    out_glb: str,
    telem_json: str,
    fus_root,
    mr_hub,
    tr_hub,
    cockpit_core_box: tuple[float, float, float, float, float],
) -> dict:
    """Measures GLB budgets, landmarks, 3D swept-volume rotor clearances (+-0.05 rad flapping),
    and cockpit core intrusions; saves JSON for proportions-auditor sign-off."""
    bpy.context.view_layer.update()
    all_meshes = [o for o in bpy.data.objects if o.type == 'MESH']
    fus_meshes = [o for o in all_meshes if o.parent == fus_root]
    mr_meshes = [o for o in all_meshes if o.parent == mr_hub]
    tr_meshes = [o for o in all_meshes if o.parent == tr_hub]

    def w_bbox(objs):
        xs, ys, zs = [], [], []
        for o in objs:
            mw = o.matrix_world
            for v in o.data.vertices:
                p = mw @ v.co
                xs.append(p.x); ys.append(p.y); zs.append(p.z)
        return {"min": [min(xs), min(ys), min(zs)], "max": [max(xs), max(ys), max(zs)]} if xs else None

    hub_bl = mr_hub.matrix_world.translation
    tr_bl = tr_hub.matrix_world.translation
    bb_all = w_bbox(all_meshes)
    bb_fus = w_bbox(fus_meshes)
    bb_mr = w_bbox(mr_meshes)
    bb_tr = w_bbox(tr_meshes)

    r_main = 0.0
    for o in mr_meshes:
        mw = o.matrix_world
        for v in o.data.vertices:
            p = mw @ v.co
            r_main = max(r_main, math.hypot(p.x - hub_bl.x, p.y - hub_bl.y))

    r_tail = 0.0
    for o in tr_meshes:
        mw = o.matrix_world
        for v in o.data.vertices:
            p = mw @ v.co
            r_tail = max(r_tail, math.hypot(p.y - tr_bl.y, p.z - tr_bl.z))

    # 3D swept-volume minimum clearance of main rotor cone (+-0.05 rad) vs all non-glass fuselage parts
    min_3d_tail = 999.0
    min_3d_boom = 999.0
    min_3d_roof = 999.0
    closest_tail_pt = None
    cx_max, cy0, cy1, cz0, cz1 = cockpit_core_box
    intruders = []

    tail_cut_y = tr_bl.y + max(1.2, r_tail * 1.4)
    for o in fus_meshes:
        ln = o.name.lower()
        is_gl = ("glass" in ln) or ("liner" in ln)
        mw = o.matrix_world
        icnt = 0
        for v in o.data.vertices:
            p = mw @ v.co
            if not is_gl and abs(p.x) < cx_max and cy0 < p.y < cy1 and cz0 < p.z < cz1:
                icnt += 1
            rho = math.hypot(p.x - hub_bl.x, p.y - hub_bl.y)
            if rho < 0.75:
                continue
            r_cl = min(rho, r_main)
            dr = max(0.0, rho - r_main)
            z_lo = hub_bl.z - 0.05 * r_cl - 0.03
            z_hi = hub_bl.z + 0.05 * r_cl + 0.03
            dz = max(0.0, z_lo - p.z, p.z - z_hi)
            d3 = math.hypot(dr, dz)
            if p.y < tail_cut_y:
                if d3 < min_3d_tail:
                    min_3d_tail = d3
                    closest_tail_pt = [round(p.x, 3), round(p.y, 3), round(p.z, 3)]
            elif p.y < -1.2:
                min_3d_boom = min(min_3d_boom, d3)
            elif p.y > 0.8:
                min_3d_roof = min(min_3d_roof, d3)
        if icnt > 0:
            intruders.append({"obj": o.name, "verts": icnt})

    glb_bytes = os.path.getsize(out_glb) if os.path.exists(out_glb) else 0
    telem = {
        "glb_mib": round(glb_bytes / (1024 * 1024), 3),
        "mesh_objects": len(all_meshes),
        "total_tris": sum(len(o.data.polygons) for o in all_meshes),
        "unique_materials": len(set(m for o in all_meshes for m in o.data.materials if m is not None)),
        "hub_bl": [round(hub_bl.x, 4), round(hub_bl.y, 4), round(hub_bl.z, 4)],
        "tail_hub_bl": [round(tr_bl.x, 4), round(tr_bl.y, 4), round(tr_bl.z, 4)],
        "r_main_m": round(r_main, 4),
        "r_tail_m": round(r_tail, 4),
        "mast_to_tail_y_m": round(abs(hub_bl.y - tr_bl.y), 4),
        "fuselage_length_m": round(bb_fus["max"][1] - bb_fus["min"][1], 4) if bb_fus else 0.0,
        "overall_length_rotors_m": round(bb_all["max"][1] - bb_all["min"][1], 4) if bb_all else 0.0,
        "fuselage_width_m": round(bb_fus["max"][0] - bb_fus["min"][0], 4) if bb_fus else 0.0,
        "overall_height_m": round(bb_all["max"][2] - bb_all["min"][2], 4) if bb_all else 0.0,
        "nose_to_mast_m": round(bb_fus["max"][1] - hub_bl.y, 4) if bb_fus else 0.0,
        "ground_min_z_m": round(bb_fus["min"][2], 4) if bb_fus else 0.0,
        "bb_fus": bb_fus,
        "bb_mr": bb_mr,
        "bb_tr": bb_tr,
        "clearances": {
            "main_tip_to_tail_disc_xy_m": round(abs(hub_bl.y - tr_bl.y) - (r_main + r_tail), 4),
            "min_3d_swept_gap_tail_m": round(min_3d_tail, 4),
            "closest_tail_pt_bl": closest_tail_pt,
            "min_3d_swept_gap_boom_m": round(min_3d_boom, 4),
            "min_3d_swept_gap_roof_m": round(min_3d_roof, 4),
            "main_tip_flapped_minus005_to_ground_z_m": round(hub_bl.z - r_main * 0.05, 4),
        },
        "cockpit_intruders": intruders,
    }
    if telem_json:
        os.makedirs(os.path.dirname(telem_json), exist_ok=True)
        with open(telem_json, "w", encoding="utf-8") as f:
            json.dump(telem, f, indent=2)
    return telem
