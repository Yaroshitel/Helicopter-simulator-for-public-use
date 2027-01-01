"""Builds hybrid Airbus H135 / Eurocopter EC135 P2 (.blend + .glb) in Blender 4.2.23 LTS.

Exterior geometry & authored normal/livery maps originate from FlightGear FGAddon `ec135` (GPLv2):
  https://sourceforge.net/p/flightgear/fgaddon/HEAD/tree/trunk/Aircraft/ec135/
Upgraded into Forward+ PBR (clearcoat rescue yellow, crevice AO, dark carbon-composite blades,
inward-facing matte charcoal cabin pillars) and aligned cleanly around Godot's interactive H135 cockpit.
"""

from __future__ import annotations

import math
import os
import sys
import urllib.request
import bpy
import numpy as np
from mathutils import Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import heli_lib as H
import heli_weathered_tex as W
import fg_ac3d_lib as FG

FGADDON_BASE = "https://svn.code.sf.net/p/flightgear/fgaddon/trunk/Aircraft/ec135/Models/"
DEFAULT_CACHE = r"C:\Users\Yar\.gemini\antigravity\brain\b4b61611-dc88-4717-a2cf-be7c3cd93c77\scratch\fg_ec135"
REQ_FILES = [
    "ec135.ac",
    "rotors/mainrotor.ac",
    "rotors/Rotorblade.png",
    "Effects/normalmap.png",
    "liveries/ADAC.png",
]


def ensure_fg_sources(src_dir: str) -> str:
    os.makedirs(src_dir, exist_ok=True)
    headers = {"User-Agent": "Mozilla/5.0"}
    for rel in REQ_FILES:
        dst = os.path.join(src_dir, rel.replace("/", os.sep))
        if os.path.exists(dst) and os.path.getsize(dst) > 0:
            continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        req = urllib.request.Request(FGADDON_BASE + rel, headers=headers)
        with urllib.request.urlopen(req, timeout=30) as r:
            with open(dst, "wb") as f:
                f.write(r.read())
    return src_dir


def build_h135_pbr_maps(src_dir: str, tex_dir: str):
    alb_p, nrm_p, orm_p = FG.upgrade_diffuse_to_pbr(
        os.path.join(src_dir, "liveries", "ADAC.png"),
        tex_dir,
        "h135_airframe",
        normal_src_path=os.path.join(src_dir, "Effects", "normalmap.png"),
        paint_rough=0.22,
        dark_rough=0.46,
        metal_rough=0.28,
        seed=1351,
    )
    # Upgrade Rotorblade.png from default teal to realistic dark carbon-composite with yellow safety tips
    rb = FG.load_image_np(os.path.join(src_dir, "rotors", "Rotorblade.png"))
    rh, rw = rb.shape[:2]
    rgb = rb[:, :, :3].copy()
    is_yel = (rgb[:, :, 0] > 0.55) & (rgb[:, :, 1] > 0.55) & (rgb[:, :, 2] < 0.35)
    lum = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
    for c, bv in enumerate((0.15, 0.16, 0.18)):
        rgb[:, :, c] = np.where(is_yel, rgb[:, :, c], np.clip(bv * (0.65 + 0.70 * lum), 0.06, 0.42))
    rb[:, :, :3] = rgb
    grain = W.fbm2d(rh, rw, base_freq=16, octaves=3, seed=1355)
    rb_orm = np.ones((rh, rw, 4), dtype=np.float32)
    rb_orm[:, :, 0] = 0.95
    rb_orm[:, :, 1] = np.clip(0.32 + (grain - 0.5) * 0.08, 0.18, 0.55)
    rb_orm[:, :, 2] = 0.22
    rb_nrm = W.height_to_normal(grain * 0.20, strength=1.0, rgba=True)
    mr_paths = (
        W.write_png(os.path.join(tex_dir, "h135_mrotor_alb.png"), rb),
        W.write_png(os.path.join(tex_dir, "h135_mrotor_nrm.png"), rb_nrm),
        W.write_png(os.path.join(tex_dir, "h135_mrotor_orm.png"), rb_orm),
    )
    return (alb_p, nrm_p, orm_p), mr_paths


def build(out_glb: str, out_blend: str, tex_dir: str, src_dir: str | None = None, telem_json: str = "") -> None:
    H.reset_scene()
    sdir = ensure_fg_sources(src_dir or (DEFAULT_CACHE if os.path.exists(DEFAULT_CACHE) else os.path.join(tex_dir, "_fg_src")))

    # Level FGAddon's 2.86 deg cruise nose-down pitch so skids sit dead flat on Z=0
    X_HUB = 3.023
    LEVEL_RAD = math.radians(2.86)
    SCALE = 1.02

    _, body_recs = FG.parse_ac3d(os.path.join(sdir, "ec135.ac"))
    rec_by_name = {r["name"]: r for r in body_recs}
    skid_rec = rec_by_name["midskid"]
    y_ground = min(FG.ac_to_blender_pt(skid_rec["world_m"] @ v, X_HUB, 0.0, 1.0, level_rad=LEVEL_RAD).z for v in skid_rec["verts"])

    air_maps, mr_maps = build_h135_pbr_maps(sdir, tex_dir)
    mat_air = H.make_pbr_mat("H135_Airframe", *air_maps, cull_back=True, clearcoat=0.78, coat_rough=0.045, normal_strength=0.90)
    mat_blade = H.make_pbr_mat("H135_MainRotor", *mr_maps, cull_back=True, clearcoat=0.25, coat_rough=0.12, normal_strength=0.60)
    mat_dark = H.make_pbr_mat("H135_Dark", *H.generate_hardware_pbr(tex_dir, "h135_dark", kind="painted", base_rgb=(0.11, 0.12, 0.14), size=512, seed=301), cull_back=True)
    mat_steel = H.make_pbr_mat("H135_Steel", *H.generate_hardware_pbr(tex_dir, "h135_steel", kind="metal", base_rgb=(0.56, 0.59, 0.63), size=512, seed=302), cull_back=True)
    mat_exh = H.make_pbr_mat("H135_Exhaust", *H.generate_hardware_pbr(tex_dir, "h135_exh", kind="metal", base_rgb=(0.44, 0.39, 0.35), size=512, seed=303), cull_back=True)
    mat_liner = H.make_pbr_mat("H135_CabinLiner", *H.generate_hardware_pbr(tex_dir, "h135_liner", kind="painted", base_rgb=(0.17, 0.19, 0.21), size=512, seed=304), cull_back=True, roughness_scale=0.92, metallic_scale=0.04)
    mat_glass = H.make_mat("H135_Glass", color=(0.14, 0.22, 0.27), roughness=0.03, metallic=0.22, alpha=0.28, cull_back=True)
    mat_chrome = H.make_mat("H135_Chrome", color=(0.86, 0.88, 0.91), roughness=0.14, metallic=0.94, cull_back=True)

    fus_root = H.make_empty("Fuselage")

    airframe_keep = [
        "fuselage", "frontdoor.L", "frontdoor.R", "backdoor.L", "backdoor.R",
        "reardoor_win.L", "reardoor_win.R", "nosefl", "nonIBF", "Plane",
        "midskid", "standardstep", "wirecutter_up", "wirecutter_down", "wirecutter_midskid",
    ]
    glass_keep = ["windscreen", "glas", "frontdoorglas.L", "frontdoorglas.R", "backdoorglas.L", "backdoorglas.R", "rearwin.L", "rearwin.R"]
    hw_map = {
        "exhaust": mat_exh, "engine": mat_dark, "antenna": mat_dark, "wiper1": mat_dark, "wiperblade": mat_dark,
        "frontdoorhandle.L": mat_chrome, "frontdoorhandle.R": mat_chrome, "backdoorhandle.L": mat_chrome, "backdoorhandle.R": mat_chrome,
        "frontlight": mat_chrome, "strobes": mat_steel,
    }
    thin_ds = {"wirecutter_up", "wirecutter_down", "wirecutter_midskid", "antenna"}

    liner_srcs = []
    for nm in airframe_keep:
        r = rec_by_name.get(nm)
        if not r:
            continue
        obj = FG.build_mesh_from_ac(r, f"H135_{nm.replace('.', '_')}", X_HUB, y_ground, SCALE, mat_air, parent=fus_root, double_sided_force=(nm in thin_ds), level_rad=LEVEL_RAD)
        if obj and nm in ("fuselage", "frontdoor.L", "frontdoor.R", "backdoor.L", "backdoor.R", "reardoor_win.L", "reardoor_win.R"):
            liner_srcs.append(obj)

    for nm, m in hw_map.items():
        r = rec_by_name.get(nm)
        if r:
            FG.build_mesh_from_ac(r, f"H135_{nm.replace('.', '_')}", X_HUB, y_ground, SCALE, m, parent=fus_root, double_sided_force=(nm in thin_ds), level_rad=LEVEL_RAD)

    for nm in glass_keep:
        r = rec_by_name.get(nm)
        if r:
            FG.build_mesh_from_ac(r, f"H135_Glass_{nm.replace('.', '_')}", X_HUB, y_ground, SCALE, mat_glass, parent=fus_root, smooth_angle_deg=42.0, level_rad=LEVEL_RAD)

    FG.make_inward_cabin_liner(liner_srcs, mat_liner, fus_root, "H135_InteriorLiner", y_range=(-2.30, 3.10), z_range=(0.52, 2.48), x_abs_max=0.90)

    # Fenestron Tail Rotor Hub
    fen_bl = FG.ac_to_blender_pt(Vector((8.863155, 0.8773625, -0.0975705)), X_HUB, y_ground, SCALE, level_rad=LEVEL_RAD)
    tr_hub = H.make_empty("TailRotorHub", loc=fen_bl)
    if "Tblade" in rec_by_name:
        FG.build_mesh_from_ac(rec_by_name["Tblade"], "H135_TailRotorBlades", X_HUB, y_ground, SCALE, mat_dark, parent=tr_hub, pivot_bl=fen_bl, double_sided_force=True, level_rad=LEVEL_RAD)

    # Bearingless 4-Blade Main Rotor Hub
    hub_bl = FG.ac_to_blender_pt(Vector((X_HUB, 1.801, 0.0)), X_HUB, y_ground, SCALE, level_rad=LEVEL_RAD)
    hub_bl.y = 0.0
    mr_hub = H.make_empty("MainRotorHub", loc=hub_bl)
    if "rotorcap" in rec_by_name:
        FG.build_mesh_from_ac(rec_by_name["rotorcap"], "H135_RotorCap", X_HUB, y_ground, SCALE, mat_air, parent=mr_hub, pivot_bl=hub_bl, level_rad=LEVEL_RAD)

    _, mr_recs = FG.parse_ac3d(os.path.join(sdir, "rotors", "mainrotor.ac"))
    for r in mr_recs:
        nm = r["name"]
        if nm.lower().startswith("blurred"):
            continue
        m = mat_blade if nm.lower().startswith("blade") else (mat_steel if nm.lower() in ("mastandswashplate", "scissor", "cylinder.001") else mat_dark)
        FG.build_mesh_from_ac(r, f"H135_MR_{nm.replace('.', '_')}", 0.0, 0.0, SCALE, m, parent=mr_hub)

    # Light Empties
    for ename, v_ac in (
        ("NavLeft", Vector((7.32, 0.62, 1.41))),
        ("NavRight", Vector((7.32, 0.62, -1.41))),
        ("NavTail", Vector((9.86, 2.58, 0.0))),
        ("StrobeTop", Vector((9.76, 2.66, 0.0))),
        ("StrobeBot", Vector((4.00, -0.84, 0.0))),
        ("LandingLight", Vector((-0.14, -0.19, 0.0))),
    ):
        H.make_empty(ename, loc=FG.ac_to_blender_pt(v_ac, X_HUB, y_ground, SCALE, level_rad=LEVEL_RAD))

    for obj in bpy.data.objects:
        if obj.type == 'MESH' and not obj.data.uv_layers:
            H.smart_uv_unwrap(obj)

    H.triangulate_all()
    H.save_blend(out_blend)
    H.export_glb(out_glb)
    if telem_json:
        FG.compute_and_save_telemetry(out_glb, telem_json, fus_root, mr_hub, tr_hub, (0.50, 1.20, 2.22, 1.15, 2.02))


if __name__ == "__main__":
    repo_root = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
    build(
        os.path.join(repo_root, "native", "models", "h135.glb"),
        os.path.join(SCRIPT_DIR, "blend", "h135.blend"),
        os.path.join(SCRIPT_DIR, "textures", "h135"),
    )
