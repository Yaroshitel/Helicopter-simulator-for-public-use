"""Builds hybrid Bell 407GXi (.blend + .glb) in Blender 4.2.23 LTS.

Exterior geometry & Niagara executive livery originate from FlightGear FGUK/FGMEMBERS `bell407` (GPL-2.0):
  https://github.com/FGMEMBERS/bell407
Upgraded into Forward+ PBR (clearcoat cobalt/silver executive finish, crevice AO, metallic hardware,
inward-facing matte charcoal cabin pillars) and aligned cleanly around Godot's interactive Bell 407GXi cockpit.
"""

from __future__ import annotations

import math
import os
import sys
import bpy
from mathutils import Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import heli_lib as H
import fg_ac3d_lib as FG

DEFAULT_CACHE = r"C:\Users\Yar\.gemini\antigravity\brain\b4b61611-dc88-4717-a2cf-be7c3cd93c77\scratch\fg_sources\bell407"
TELEM_DEFAULT = r"C:\Users\Yar\.gemini\antigravity\brain\b4b61611-dc88-4717-a2cf-be7c3cd93c77\scratch\bell407_fg_telemetry.json"


def build(out_glb: str, out_blend: str, tex_dir: str, src_dir: str | None = None, telem_json: str = "") -> None:
    H.reset_scene()
    sdir = src_dir or DEFAULT_CACHE
    models_dir = os.path.join(sdir, "Models")
    livery_dir = os.path.join(models_dir, "liveries", "Niagara")

    X_HUB = 0.0
    SCALE = 1.01  # Brings fuselage 10.54m -> 10.65m (real Bell 407: 10.58m) & main rotor R=5.31m (real: 5.335m)
    LEVEL_RAD = 0.0  # Bell407.ac skids are already flat (< 3 cm across 3.1 m length)

    _, recs = FG.parse_ac3d(os.path.join(models_dir, "Bell407.ac"))
    rec_by_name = {r["name"]: r for r in recs}

    # Exact skid ground datum from fuselage2 lowest points
    f2_rec = rec_by_name["fuselage2"]
    y_ground = min(FG.ac_to_blender_pt(f2_rec["world_m"] @ v, X_HUB, 0.0, 1.0).z for v in f2_rec["verts"])

    # Upgrade Niagara executive Bell 407 textures into Forward+ PBR
    fus_maps = FG.upgrade_diffuse_to_pbr(os.path.join(livery_dir, "Fuselage_T.jpg"), tex_dir, "bell407_fus", paint_rough=0.20, dark_rough=0.45, metal_rough=0.28, seed=4071, max_dim=2048)
    tail_maps = FG.upgrade_diffuse_to_pbr(os.path.join(livery_dir, "Fuselage_Tail_T.jpg"), tex_dir, "bell407_tail", paint_rough=0.22, dark_rough=0.46, metal_rough=0.28, seed=4072, max_dim=1024)
    misc_maps = FG.upgrade_diffuse_to_pbr(os.path.join(models_dir, "Misc_T.jpg"), tex_dir, "bell407_misc", paint_rough=0.34, dark_rough=0.44, metal_rough=0.30, seed=4073, max_dim=1024)

    mat_fus = H.make_pbr_mat("Bell407_Fuselage", *fus_maps, cull_back=True, clearcoat=0.82, coat_rough=0.04, normal_strength=0.75)
    mat_tail = H.make_pbr_mat("Bell407_TailBoom", *tail_maps, cull_back=True, clearcoat=0.75, coat_rough=0.05, normal_strength=0.75)
    mat_misc = H.make_pbr_mat("Bell407_Hardware", *misc_maps, cull_back=True, clearcoat=0.22, coat_rough=0.14, normal_strength=0.65)
    mat_liner = H.make_pbr_mat("Bell407_CabinLiner", *H.generate_hardware_pbr(tex_dir, "bell407_liner", kind="painted", base_rgb=(0.17, 0.19, 0.22), size=512, seed=4074), cull_back=True, roughness_scale=0.92, metallic_scale=0.04)
    mat_glass = H.make_mat("Bell407_Glass", color=(0.12, 0.20, 0.25), roughness=0.03, metallic=0.22, alpha=0.28, cull_back=True)

    fus_root = H.make_empty("Fuselage")

    # Filter out FGUK's built-in static instrument dashboard slab inside the cockpit core so Godot's G1000H panel is 100% unobstructed!
    def no_static_dash(ctr, _sf):
        if abs(ctr.x) < 0.58 and 1.20 < ctr.y < 2.35 and 0.78 < ctr.z < 1.72:
            return False
        return True

    # Note: Skip `bell407_2` (FG static interior seats/dash) so Godot's interactive Bell 407GXi cockpit & VIP cabin fit cleanly!
    obj_fus = FG.build_mesh_from_ac(rec_by_name["fuselage"], "Bell407_Fuselage", X_HUB, y_ground, SCALE, mat_fus, parent=fus_root, level_rad=LEVEL_RAD, face_filter=no_static_dash)
    obj_f2 = FG.build_mesh_from_ac(rec_by_name["fuselage2"], "Bell407_HardwareSkids", X_HUB, y_ground, SCALE, mat_misc, parent=fus_root, level_rad=LEVEL_RAD, face_filter=no_static_dash)
    FG.build_mesh_from_ac(rec_by_name["tailboom"], "Bell407_TailBoom", X_HUB, y_ground, SCALE, mat_tail, parent=fus_root, level_rad=LEVEL_RAD)
    FG.build_mesh_from_ac(rec_by_name["glass"], "Bell407_Glass_Canopy", X_HUB, y_ground, SCALE, mat_glass, parent=fus_root, smooth_angle_deg=44.0, level_rad=LEVEL_RAD)

    # Inward-facing matte charcoal cabin pillars/sills so cockpit view has zero single-sided backface holes
    FG.make_inward_cabin_liner([obj_fus, obj_f2], mat_liner, fus_root, "Bell407_InteriorLiner", y_range=(-1.20, 3.05), z_range=(0.45, 2.25), x_abs_max=0.90)

    # Main Rotor Hub (Bell-407.xml axis: X=0, Y_ac=2.20, Z=0)
    # Note: Bell407.ac puts hub & 4 blades in mainrotor1 and hub cuff/mast fairings in mainrotor2
    hub_bl = FG.ac_to_blender_pt(Vector((0.0, 2.20, 0.0)), X_HUB, y_ground, SCALE, level_rad=LEVEL_RAD)
    mr_hub = H.make_empty("MainRotorHub", loc=hub_bl)
    FG.build_mesh_from_ac(rec_by_name["mainrotor1"], "Bell407_MainRotorBlades", X_HUB, y_ground, SCALE, mat_misc, parent=mr_hub, pivot_bl=hub_bl, level_rad=LEVEL_RAD)
    if "mainrotor2" in rec_by_name:
        FG.build_mesh_from_ac(rec_by_name["mainrotor2"], "Bell407_MainRotorHubCap", X_HUB, y_ground, SCALE, mat_fus, parent=mr_hub, pivot_bl=hub_bl, level_rad=LEVEL_RAD)

    # Tail Rotor Hub (Bell-407.xml center: x-m=6.88, y-m=0, z-m=1.18; scale TR mesh 0.919 around hub to exact 1.650m Bell 407 diameter!)
    tr_rec = rec_by_name["tailrotor"]
    tr_zs = [(tr_rec["world_m"] @ v).z for v in tr_rec["verts"]]
    tr_ac = Vector((6.88, 1.18, 0.5 * (min(tr_zs) + max(tr_zs))))
    tr_bl = FG.ac_to_blender_pt(tr_ac, X_HUB, y_ground, SCALE, level_rad=LEVEL_RAD)
    tr_hub = H.make_empty("TailRotorHub", loc=tr_bl)
    tr_obj = FG.build_mesh_from_ac(tr_rec, "Bell407_TailRotorBlades", X_HUB, y_ground, SCALE, mat_misc, parent=tr_hub, pivot_bl=tr_bl, double_sided_force=True, level_rad=LEVEL_RAD)
    if tr_obj is not None:
        for v in tr_obj.data.vertices:
            v.co *= 0.919
        tr_obj.data.update()

    # Light Empties matched to Bell407.ac geometry
    for ename, v_ac in (
        ("NavLeft", Vector((4.85, 0.55, 1.18))),
        ("NavRight", Vector((4.85, 0.55, -1.18))),
        ("NavTail", Vector((7.55, 2.22, 0.0))),
        ("StrobeTop", Vector((7.42, 2.28, 0.0))),
        ("StrobeBot", Vector((0.80, -0.48, 0.0))),
        ("LandingLight", Vector((-2.95, -0.20, 0.0))),
    ):
        H.make_empty(ename, loc=FG.ac_to_blender_pt(v_ac, X_HUB, y_ground, SCALE, level_rad=LEVEL_RAD))

    for obj in bpy.data.objects:
        if obj.type == 'MESH' and not obj.data.uv_layers:
            H.smart_uv_unwrap(obj)

    H.triangulate_all()
    H.save_blend(out_blend)
    H.export_glb(out_glb)
    telem = FG.compute_and_save_telemetry(out_glb, telem_json or TELEM_DEFAULT, fus_root, mr_hub, tr_hub, (0.48, 0.80, 2.00, 0.85, 1.85))
    import json
    print("\n=== HYBRID BELL 407 TELEMETRY ===")
    print(json.dumps(telem, indent=2))


if __name__ == "__main__":
    repo_root = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
    build(
        os.path.join(repo_root, "native", "models", "bell407.glb"),
        os.path.join(SCRIPT_DIR, "blend", "bell407.blend"),
        os.path.join(SCRIPT_DIR, "textures", "bell407"),
    )
