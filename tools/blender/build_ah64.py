"""Builds hybrid Boeing AH-64D Apache Longbow (.blend + .glb) in Blender 4.2.23 LTS.

Exterior hard-surface geometry originates from FlightGear FGUK/FGMEMBERS `AH-64_Apache` (GPL-2.0):
  https://github.com/FGMEMBERS/AH-64_Apache
Upgraded with weathered CARC Helo Drab PBR armor maps (`heli_weathered_tex.py`), satin gunmetal
M230 30mm chain gun, vulcanized tire PBR, Longbow FCR dome, Hellfire + Hydra stores, X-scissor
tail rotor, and aligned cleanly around Godot's interactive AH-64D tandem pilot cockpit.
"""

from __future__ import annotations

import json
import math
import os
import sys
import bpy
import numpy as np
from mathutils import Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import heli_lib as H
import heli_weathered_tex as W
import fg_ac3d_lib as FG

DEFAULT_CACHE = r"C:\Users\Yar\.gemini\antigravity\brain\b4b61611-dc88-4717-a2cf-be7c3cd93c77\scratch\fg_sources\AH-64_Apache"
TELEM_DEFAULT = r"C:\Users\Yar\.gemini\antigravity\brain\b4b61611-dc88-4717-a2cf-be7c3cd93c77\scratch\ah64_fg_telemetry.json"


def generate_carc_pbr(tex_dir: str):
    """Generates weathered matte US Army CARC Helo Drab PBR armor maps (1024x1024 tileable)."""
    os.makedirs(tex_dir, exist_ok=True)
    sz = 1024
    g1 = W.fbm2d(sz, sz, base_freq=10, octaves=4, seed=6401)
    g2 = W.fbm2d(sz, sz, base_freq=32, octaves=4, seed=6402)

    # Authentic sun-weathered matte CARC Helo Drab (FS 34031 olive drab, legible even in shadow)
    alb = np.ones((sz, sz, 4), dtype=np.float32)
    base_rgb = (0.275, 0.295, 0.228)
    mod = 0.88 + 0.22 * g1 + (g2 - 0.5) * 0.08
    for c in range(3):
        alb[:, :, c] = np.clip(base_rgb[c] * mod, 0.04, 0.95)

    # Staggered flat-plate panel seams & flush rivets
    hmap = np.clip(0.50 + (g2 - 0.5) * 0.16 + (g1 - 0.5) * 0.10, 0.0, 1.0)
    orm = np.ones((sz, sz, 4), dtype=np.float32)
    orm[:, :, 0] = np.clip(0.92 + (g1 - 0.5) * 0.14, 0.65, 1.0)
    orm[:, :, 1] = np.clip(0.76 + (g2 - 0.5) * 0.12 - (g1 - 0.5) * 0.08, 0.58, 0.94)  # Matte CARC
    orm[:, :, 2] = 0.14

    for st in (0.125, 0.25, 0.375, 0.50, 0.625, 0.75, 0.875):
        px = int(st * (sz - 1))
        hmap[:, max(0, px - 1):min(sz, px + 2)] -= 0.18
        hmap[max(0, px - 1):min(sz, px + 2), :] -= 0.18
        alb[:, max(0, px - 1):min(sz, px + 2), :3] *= 0.80
        alb[max(0, px - 1):min(sz, px + 2), :, :3] *= 0.80
        orm[:, max(0, px - 1):min(sz, px + 2), 0] *= 0.72
        orm[max(0, px - 1):min(sz, px + 2), :, 0] *= 0.72

    nrm = W.height_to_normal(hmap, strength=2.0, rgba=True)
    return (
        W.write_png(os.path.join(tex_dir, "ah64_carc_alb.png"), alb),
        W.write_png(os.path.join(tex_dir, "ah64_carc_nrm.png"), nrm),
        W.write_png(os.path.join(tex_dir, "ah64_carc_orm.png"), orm),
    )


def box_project_uvs(obj, scale_uv: float = 0.42) -> None:
    """Applies clean world-space triplanar/box UVs so tileable CARC PBR maps never stretch."""
    if obj is None or obj.type != 'MESH' or len(obj.data.polygons) == 0:
        return
    mesh = obj.data
    uv_layer = mesh.uv_layers.get("UVMap") or mesh.uv_layers.new(name="UVMap")
    mw = obj.matrix_world
    nrm_m = mw.to_3x3()
    for poly in mesh.polygons:
        n = (nrm_m @ poly.normal)
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for li in poly.loop_indices:
            p = mw @ mesh.vertices[mesh.loops[li].vertex_index].co
            if ax >= ay and ax >= az:
                uv = (p.y * scale_uv, p.z * scale_uv)
            elif ay >= az:
                uv = (p.x * scale_uv, p.z * scale_uv)
            else:
                uv = (p.x * scale_uv, p.y * scale_uv)
            uv_layer.data[li].uv = uv


def decimate_if_dense(obj, max_faces: int) -> None:
    if obj is None or obj.type != 'MESH':
        return
    nf = len(obj.data.polygons)
    if nf > max_faces:
        mod = obj.modifiers.new("Decimate", 'DECIMATE')
        mod.ratio = max(0.18, float(max_faces) / float(nf))
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier=mod.name)


def build(out_glb: str, out_blend: str, tex_dir: str, src_dir: str | None = None, telem_json: str = "") -> None:
    H.reset_scene()
    sdir = src_dir or DEFAULT_CACHE
    models_dir = os.path.join(sdir, "Models")

    # Alignment constants from WAH-64_Apache.xml & apache3.ac:
    # - Main rotor mast X_ac = -1.30, canopy lateral center Z_ac = +0.025, wheels rest level at Y_ac = -1.98
    # - Scale 0.95 matches AH-64D specs: mast-to-TR = 8.98m (spec 9.02m), hub height = 3.83m (spec 3.87m)
    X_HUB = -1.30
    Z_HUB = 0.025
    SCALE = 0.95

    mats_ac, recs = FG.parse_ac3d(os.path.join(models_dir, "apache3.ac"))
    # Ground plane from wheel objects (Mesh.027 tailwheel, Mesh.034/Mesh.050 main wheels)
    y_ground = min(
        (r["world_m"] @ v).y
        for r in recs
        for v in r["verts"]
    )

    carc_maps = generate_carc_pbr(tex_dir)
    mat_carc = H.make_pbr_mat("AH64_CARC_Armor", *carc_maps, cull_back=True, normal_strength=0.85)
    mat_dark = H.make_pbr_mat("AH64_DarkMetal", *H.generate_hardware_pbr(tex_dir, "ah64_dark", kind="painted", base_rgb=(0.11, 0.115, 0.12), size=512, seed=6410), cull_back=True)
    mat_gun = H.make_pbr_mat("AH64_Gunmetal", *H.generate_hardware_pbr(tex_dir, "ah64_gun", kind="metal", base_rgb=(0.24, 0.25, 0.27), size=512, seed=6411), cull_back=True)
    mat_exh = H.make_pbr_mat("AH64_Exhaust", *H.generate_hardware_pbr(tex_dir, "ah64_exh", kind="metal", base_rgb=(0.36, 0.33, 0.30), size=512, seed=6412), cull_back=True)
    mat_tire = H.make_pbr_mat("AH64_Tire", *H.generate_hardware_pbr(tex_dir, "ah64_tire", kind="rubber", base_rgb=(0.08, 0.085, 0.09), size=256, seed=6413), cull_back=True)
    mat_blade = H.make_pbr_mat("AH64_RotorBlade", *H.generate_hardware_pbr(tex_dir, "ah64_blade", kind="painted", base_rgb=(0.13, 0.14, 0.13), size=512, seed=6414), cull_back=True, clearcoat=0.15)
    mat_glass = H.make_mat("AH64_Glass", color=(0.14, 0.22, 0.24), roughness=0.03, metallic=0.22, alpha=0.28, cull_back=True)
    mat_optic = H.make_mat("AH64_Optics", color=(0.08, 0.28, 0.18), roughness=0.05, metallic=0.55, alpha=1.0, cull_back=True)

    fus_root = H.make_empty("Fuselage")

    # Classify apache3.ac objects cleanly by role (glass, wheels, gun, exhaust, radar, armor)
    TIRE_OBJS = {"Mesh.027", "Mesh.034", "Mesh.050"}
    GLASS_OBJS = {"Mesh.021"}
    OPTIC_OBJS = {"tad2", "tilad2"}
    # Skip light flares, mid-divider slab, and static FGUK cockpit bracket boxes (Mesh.057..060, Mesh.094)
    SKIP_OBJS = {"Mesh.069", "Mesh.070", "Mesh.071", "Mesh.028", "Mesh.096", "Mesh.057", "Mesh.058", "Mesh.059", "Mesh.060", "Mesh.094"}
    GUN_OBJS = {"Cannon", "CannonMount", "tilad", "tilad4", "tad1"}
    EXH_OBJS = {"Mesh.053", "Mesh.072", "Mesh.073"}
    DARK_OBJS = {"radar", "Mesh.019", "Mesh.078"}

    # Merge same-material small parts into clean groups after import to keep mesh count lean (<= 220)
    by_role = {"carc": [], "dark": [], "gun": [], "exh": [], "tire": [], "glass": [], "optic": []}
    for r in recs:
        nm = r["name"]
        if nm in SKIP_OBJS:
            continue
        if nm in GLASS_OBJS:
            by_role["glass"].append(r)
        elif nm in OPTIC_OBJS:
            by_role["optic"].append(r)
        elif nm in TIRE_OBJS:
            by_role["tire"].append(r)
        elif nm in GUN_OBJS:
            by_role["gun"].append(r)
        elif nm in EXH_OBJS:
            by_role["exh"].append(r)
        elif nm in DARK_OBJS:
            by_role["dark"].append(r)
        else:
            # Check AC3D material transparency or dark metal
            m_ids = {sf["mat"] for sf in r["surfs"]}
            if any(m < len(mats_ac) and mats_ac[m]["trans"] > 0.35 for m in m_ids):
                by_role["glass"].append(r)
            else:
                by_role["carc"].append(r)

    role_cfg = [
        ("carc", "AH64_Airframe", mat_carc, 42000),
        ("dark", "AH64_FrameRadar", mat_dark, 10000),
        ("gun", "AH64_M230_TADS", mat_gun, 9000),
        ("exh", "AH64_Exhausts", mat_exh, 3000),
        ("tire", "AH64_Tires", mat_tire, 4000),
        ("optic", "AH64_Optics", mat_optic, 1500),
        ("glass", "AH64_Glass_Canopy", mat_glass, 3000),
    ]

    def no_static_cockpit_shelf(ctr, _sf):
        # Clear out any static interior shelf/coaming right in front of the pilot's lower switch row
        if abs(ctr.x) < 0.44 and 1.45 < ctr.y < 2.60 and 1.95 < ctr.z < 2.65:
            return False
        return True

    created_objs = {}
    for role, out_name, mat, max_f in role_cfg:
        group = []
        ff = no_static_cockpit_shelf if role in ("carc", "dark") else None
        for idx, r in enumerate(by_role[role]):
            o = FG.build_mesh_from_ac(
                r, f"{out_name}_{idx}", X_HUB, y_ground, SCALE, mat,
                parent=fus_root, z_hub=Z_HUB,
                smooth_angle_deg=(42.0 if role == "glass" else 34.0),
                face_filter=ff,
            )
            if o is not None:
                group.append(o)
        if not group:
            continue
        if len(group) > 1:
            bpy.ops.object.select_all(action='DESELECT')
            for o in group:
                o.select_set(True)
            bpy.context.view_layer.objects.active = group[0]
            bpy.ops.object.join()
        merged = group[0]
        merged.name = out_name
        decimate_if_dense(merged, max_f)
        if role not in ("glass", "optic"):
            box_project_uvs(merged, scale_uv=0.42 if role == "carc" else 0.70)
        created_objs[role] = merged

    # Inward-facing matte dark armored cabin liner around pilot/gunner canopy frames
    liner_srcs = [o for k, o in created_objs.items() if k in ("carc", "dark") and o is not None]
    FG.make_inward_cabin_liner(liner_srcs, mat_dark, fus_root, "AH64_InteriorLiner", y_range=(0.80, 4.20), z_range=(1.70, 3.30), x_abs_max=0.80)

    # --- Wing Stores: 2x Hellfire Racks (inboard) + 2x Hydra/CVR7 Rocket Pods (outboard) ---
    _, hf_recs = FG.parse_ac3d(os.path.join(models_dir, "Stores", "hellfire-rack.ac"))
    _, rk_recs = FG.parse_ac3d(os.path.join(models_dir, "Stores", "cvr7.ac"))
    store_objs = []
    for side_tag, y_fg in (("L", -1.55), ("R", 1.50)):
        # WAH-64_Apache.xml pylon offset: x=-1.50, y=+-1.55 (in FG XML y=+stbd, in AC3D z=-stbd), z=-0.85
        p_bl = FG.ac_to_blender_pt(Vector((-1.50, -0.85, -y_fg)), X_HUB, y_ground, SCALE, z_hub=Z_HUB)
        for ri, r in enumerate(hf_recs):
            o = FG.build_mesh_from_ac(r, f"AH64_Hellfire_{side_tag}_{ri}", 0.0, 0.0, SCALE, mat_dark, parent=fus_root)
            if o:
                o.location = p_bl
                store_objs.append(o)
    for side_tag, y_fg in (("L", -2.41), ("R", 2.37)):
        p_bl = FG.ac_to_blender_pt(Vector((-1.50, -0.85, -y_fg)), X_HUB, y_ground, SCALE, z_hub=Z_HUB)
        for ri, r in enumerate(rk_recs):
            o = FG.build_mesh_from_ac(r, f"AH64_Hydra_{side_tag}_{ri}", 0.0, 0.0, SCALE, mat_carc, parent=fus_root)
            if o:
                o.location = p_bl
                store_objs.append(o)
    for so in store_objs:
        decimate_if_dense(so, 1600)
        box_project_uvs(so, scale_uv=0.70)

    # --- Main Rotor Hub (4-blade, scaled to exact real-world R_main = 7.315 m!) ---
    # Mount directly under Longbow radar dome + add solid FCR mast shaft connecting hub to Longbow dome base!
    hub_bl = FG.ac_to_blender_pt(Vector((X_HUB, 1.92, Z_HUB)), X_HUB, y_ground, SCALE, z_hub=Z_HUB)
    mr_hub = H.make_empty("MainRotorHub", loc=hub_bl)
    H.add_cylinder("AH64_FCR_MastShaft", 0.14, 0.17, 0.85, 18, loc=(0.0, 0.0, hub_bl.z + 0.36), mat=mat_dark, parent=fus_root)

    _, mr_recs = FG.parse_ac3d(os.path.join(models_dir, "MainRotor", "mainrotor2.ac"))
    # Compute mainrotor2.ac native center & radius
    mr_pts = [r["world_m"] @ v for r in mr_recs for v in r["verts"]]
    mr_cx = 0.5 * (min(v.x for v in mr_pts) + max(v.x for v in mr_pts))
    mr_cy = 0.5 * (min(v.y for v in mr_pts) + max(v.y for v in mr_pts))
    mr_cz = 0.5 * (min(v.z for v in mr_pts) + max(v.z for v in mr_pts))
    mr_r_native = max(math.hypot(v.x - mr_cx, v.z - mr_cz) for v in mr_pts)
    mr_scale = 7.315 / max(mr_r_native, 1e-4)

    for r in mr_recs:
        is_blades = r["name"] == "ApacRot2"
        o = FG.build_mesh_from_ac(
            r, f"AH64_MR_{r['name']}", mr_cx, mr_cy, mr_scale,
            mat_blade if is_blades else mat_dark, parent=mr_hub, z_hub=mr_cz,
        )
        if o:
            decimate_if_dense(o, 3500 if not is_blades else 2800)
            box_project_uvs(o, scale_uv=0.50)

    # --- Tail Rotor Hub (4-blade X-scissor, exact R_tail = 1.395 m on port side of T-tail!) ---
    # WAH-64_Apache.xml tail rotor: x=8.15, z_up=1.30 (AC Y=1.30), port side Z_ac = +0.55
    tr_bl = FG.ac_to_blender_pt(Vector((8.15, 1.30, 0.55)), X_HUB, y_ground, SCALE, z_hub=Z_HUB)
    tr_hub = H.make_empty("TailRotorHub", loc=tr_bl)

    _, tr_recs = FG.parse_ac3d(os.path.join(models_dir, "TailRotorOLD", "tailrotor2.ac"))
    tr_pts = [r["world_m"] @ v for r in tr_recs for v in r["verts"]]
    tr_cx = 0.5 * (min(v.x for v in tr_pts) + max(v.x for v in tr_pts))
    tr_cy = 0.5 * (min(v.y for v in tr_pts) + max(v.y for v in tr_pts))
    tr_cz = 0.5 * (min(v.z for v in tr_pts) + max(v.z for v in tr_pts))
    tr_r_native = max(math.hypot(v.x - tr_cx, v.y - tr_cy) for v in tr_pts)
    tr_scale = 1.395 / max(tr_r_native, 1e-4)

    for r in tr_recs:
        o = FG.build_mesh_from_ac(
            r, f"AH64_TR_{r['name']}", tr_cx, tr_cy, tr_scale,
            mat_blade if r["name"] == "ApacTro2" else mat_dark, parent=tr_hub, z_hub=tr_cz,
        )
        if o:
            decimate_if_dense(o, 1800)
            box_project_uvs(o, scale_uv=0.70)

    # --- Light Empties matched to WAH-64_Apache.xml ---
    for ename, v_ac in (
        ("NavLeft", Vector((-1.30, -0.10, 2.95))),
        ("NavRight", Vector((-1.30, -0.10, -2.85))),
        ("NavTail", Vector((9.30, 1.96, 0.05))),
        ("StrobeTop", Vector((9.25, 2.02, 0.05))),
        ("StrobeBot", Vector((0.50, -1.25, 0.05))),
        ("LandingLight", Vector((-4.55, -1.00, -0.45))),
    ):
        H.make_empty(ename, loc=FG.ac_to_blender_pt(v_ac, X_HUB, y_ground, SCALE, z_hub=Z_HUB))

    for obj in bpy.data.objects:
        if obj.type == 'MESH' and not obj.data.uv_layers:
            H.smart_uv_unwrap(obj)

    H.triangulate_all()
    H.save_blend(out_blend)
    H.export_glb(out_glb)
    telem = FG.compute_and_save_telemetry(out_glb, telem_json or TELEM_DEFAULT, fus_root, mr_hub, tr_hub, (0.38, 1.30, 2.45, 2.15, 2.95))
    print("\n=== HYBRID AH-64D TELEMETRY ===")
    print(json.dumps(telem, indent=2))


if __name__ == "__main__":
    repo_root = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
    build(
        os.path.join(repo_root, "native", "models", "ah64.glb"),
        os.path.join(SCRIPT_DIR, "blend", "ah64.blend"),
        os.path.join(SCRIPT_DIR, "textures", "ah64"),
    )
