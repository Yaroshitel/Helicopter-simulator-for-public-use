"""Builds the Bell AH-1W SuperCobra razor-slim tandem cockpit in Blender 4.2 LTS.

Geometry strictly honors the slim ~0.99m outer AH-1W hull width:
  - Inner AH1_CockpitTub width <= 0.77m (|x| <= 0.385m, outer skirt <= 0.405m)
  - Side consoles Left & Right: width 0.155m centered at x = +/-0.305m (|x| <= 0.382m)
  - Front classic Cobra analog + NTS/WPN CRT dashboard: 0.54m x 0.32m (|x| <= 0.295m)
  - Overhead console: 0.34m x 0.12m (|x| <= 0.17m) tilted toward cam_seat
  - Front CPG station (TSU sight unit + AH1_Chair_CPG) + AH1_Partition_Mid +
    Aft Pilot station (AH1_Chair_Pilot + AH1_Partition_Aft + HUD + flight controls)
  - ZERO mesh/object names containing 'seat' or 'bulkhead'
"""

from __future__ import annotations

import math
import bmesh
import bpy
from mathutils import Matrix, Vector

import heli_lib as H
import cockpit_common as CC


PANEL_ATLAS_W = 2048
PANEL_ATLAS_H = 2048
PANEL_RECTS_PX = {
    "front":        (16,   16,  1260, 748),
    "left":         (16,   784, 300,  1240),
    "right":        (340,  784, 300,  1240),
    "overhead":     (668,  784, 720,  254),
    "placard_lim":  (1308, 16,  680,  220),
    "placard_rear": (1308, 260, 680,  220),
    "placard_ej":   (1308, 504, 360,  220),
    "tsu_panel":    (668,  1068, 680, 480),
}


def get_panel_uv_rect(name: str) -> tuple[float, float, float, float]:
    x0, y0, w_r, h_r = PANEL_RECTS_PX[name]
    return (
        x0 / float(PANEL_ATLAS_W),
        1.0 - ((y0 + h_r) / float(PANEL_ATLAS_H)),
        (x0 + w_r) / float(PANEL_ATLAS_W),
        1.0 - (y0 / float(PANEL_ATLAS_H)),
    )


_C_BL_TO_GD = CC._C_BL_TO_GD
_C_GD_TO_BL = CC._C_GD_TO_BL

# Catalog ah1: cam_seat = (0, 1.08, -1.60), model_y = -1.35 -> seat_model = (0, 2.43, -1.60)
# Godot ck origin = (0, 2.43 - 0.52, -1.60) = (0, 1.91, -1.60) -> Blender (0, 1.60, 1.91)
CK_ORIGIN_BL = Vector((0.0, 1.60, 1.91))

gd_vec_to_bl = CC.gd_vec_to_bl
gd_yxz_to_bl_rot = CC.gd_yxz_to_bl_rot
gd_yxz_to_bl_mat4 = CC.gd_yxz_to_bl_mat4

_bm_merge = CC._bm_merge
_add_mesh_obj = CC._add_mesh_obj
_add_rbox_gd = CC._add_rbox_gd
_add_cyl_gd = CC._add_cyl_gd
_add_torus_gd = CC._add_torus_gd
_add_sphere_gd = CC._add_sphere_gd
_add_tube_gd = CC._add_tube_gd
_add_gauge_bezel_gd = CC._add_gauge_bezel_gd
_add_mfd_bezel_gd = CC._add_mfd_bezel_gd
_add_toggle_hardware = CC._add_toggle_hardware
_create_toggle_lever_obj = CC._create_toggle_lever_obj
_create_guard_obj = CC._create_guard_obj
_add_rotary_static = CC._add_rotary_static
_add_azs_grid_static = CC._add_azs_grid_static


def _add_faceplate_with_cutouts(
    dst: bmesh.types.BMesh,
    w: float,
    h: float,
    panel_rect_key: str,
    circles: list[tuple[float, float, float]] = (),
    rects: list[tuple[float, float, float, float]] = (),
    thickness: float = 0.003,
    mat_idx: int = 0,
    xf_parent: Matrix | None = None,
    base_z: float = 0.0004,
) -> None:
    CC._add_faceplate_with_cutouts(
        dst, w, h, panel_rect_key,
        circles=circles, rects=rects, thickness=thickness,
        mat_idx=mat_idx, xf_parent=xf_parent, base_z=base_z,
        uv_rect_fn=get_panel_uv_rect,
    )


def _add_stepped_faceplate_with_cutouts(
    dst: bmesh.types.BMesh,
    w: float,
    h: float,
    panel_rect_key: str,
    subplates: list[tuple[float, float, float, float, float]],
    circles: list[tuple[float, float, float]] = (),
    rects: list[tuple[float, float, float, float]] = (),
    thickness: float = 0.003,
    mat_panel: int = 0,
    mat_bevel: int = 2,
    mat_steel: int = 3,
    xf_parent: Matrix | None = None,
    add_fasteners: bool = True,
) -> None:
    CC._add_stepped_faceplate_with_cutouts(
        dst, w, h, panel_rect_key, subplates,
        circles=circles, rects=rects, thickness=thickness,
        mat_panel=mat_panel, mat_bevel=mat_bevel, mat_steel=mat_steel,
        xf_parent=xf_parent, add_fasteners=add_fasteners,
        uv_rect_fn=get_panel_uv_rect,
    )


def _build_armored_chair(
    name: str,
    pos_gd: tuple[float, float, float],
    parent: bpy.types.Object,
    mat_armor: bpy.types.Material,
    mat_fabric: bpy.types.Material,
    mat_dark: bpy.types.Material,
    mat_steel: bpy.types.Material,
    mat_belt: bpy.types.Material,
    is_pilot: bool,
    struct_uv_jobs: list,
) -> bpy.types.Object:
    """Builds a slim AH-1W crashworthy armored crew chair (ZERO 'seat' substring in name)."""
    bm = bmesh.new()
    # mat slots: 0=armor(struct), 1=fabric(struct), 2=dark, 3=steel, 4=belt(olive/yellow)
    w_shell = 0.34 if is_pilot else 0.33
    d_pan = 0.38 if is_pilot else 0.36
    h_back = 0.72 if is_pilot else 0.62

    # Under-pan crash attenuation pedestals & rails
    _add_rbox_gd(bm, w_shell - 0.04, 0.24, d_pan - 0.08, 0.010, pos_gd=(0.0, -0.22, 0.02), mat_idx=2)
    for sx in (-1.0, 1.0):
        _add_cyl_gd(bm, 0.014, 0.016, 0.28, 10, pos_gd=(sx * 0.11, -0.22, 0.10), mat_idx=3)

    # Armored bucket pan & side Kevlar wings (slim: max half-width ~0.185m)
    _add_rbox_gd(bm, w_shell, 0.055, d_pan, 0.012, pos_gd=(0.0, -0.075, -0.02), mat_idx=0)
    for sx in (-1.0, 1.0):
        _add_rbox_gd(bm, 0.022, 0.13, d_pan - 0.02, 0.008, pos_gd=(sx * (w_shell * 0.5 + 0.006), -0.02, -0.01), mat_idx=0)
        # Side shoulder Kevlar wings
        _add_rbox_gd(bm, 0.022, 0.44, 0.15, 0.008, pos_gd=(sx * (w_shell * 0.5 + 0.006), 0.30, 0.13), rot_gd=(0.14, 0.0, 0.0), mat_idx=0)

    # Cushioned ballistic pan & contoured ribbed backrest (eye is ~0.55m above top of cushion)
    _add_rbox_gd(bm, w_shell - 0.02, 0.068, d_pan - 0.04, 0.018, pos_gd=(0.0, -0.022, -0.03), mat_idx=1)
    for r in range(4):
        _add_rbox_gd(bm, w_shell - 0.06, 0.018, 0.064, 0.006, pos_gd=(0.0, 0.010, -0.14 + r * 0.078), mat_idx=1)

    xf_bk = gd_yxz_to_bl_mat4((0.0, 0.31, 0.175), (0.14, 0.0, 0.0))
    _add_rbox_gd(bm, w_shell - 0.01, h_back, 0.045, 0.012, pos_gd=(0.0, 0.0, 0.024), mat_idx=0, xf_parent=xf_bk)
    _add_rbox_gd(bm, w_shell - 0.03, h_back - 0.06, 0.056, 0.016, pos_gd=(0.0, 0.0, -0.012), mat_idx=1, xf_parent=xf_bk)
    for r in range(5):
        _add_rbox_gd(bm, w_shell - 0.07, 0.082, 0.018, 0.005, pos_gd=(0.0, -0.22 + r * 0.105, -0.038), mat_idx=1, xf_parent=xf_bk)
    # Armored headrest
    _add_rbox_gd(bm, 0.21, 0.15, 0.065, 0.016, pos_gd=(0.0, h_back * 0.5 + 0.04, -0.01), mat_idx=1, xf_parent=xf_bk)

    # 5-point harness straps + central rotary release buckle
    for sx in (-1.0, 1.0):
        _add_rbox_gd(bm, 0.036, 0.42, 0.010, 0.002, pos_gd=(sx * 0.075, 0.10, -0.042), rot_gd=(0.0, 0.0, -sx * 0.10), mat_idx=4, xf_parent=xf_bk)
    _add_cyl_gd(bm, 0.030, 0.030, 0.016, 14, pos_gd=(0.0, 0.04, -0.04), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=3)

    obj = _add_mesh_obj(name, bm, mat=[mat_armor, mat_fabric, mat_dark, mat_steel, mat_belt], parent=parent, loc=gd_vec_to_bl(pos_gd))
    struct_uv_jobs.extend([(obj, 0, "charcoal"), (obj, 1, "fabric")])
    return obj


# ---------------------------------------------------------------------------
# MAIN TANDEM COBRA COCKPIT BUILDER
# ---------------------------------------------------------------------------

def build_ah1_cockpit(mats: dict, extra_struct_uv_jobs: list | None = None) -> dict:
    mat_struct = mats["struct"]
    mat_panels = mats["panels"]
    mat_dark = mats["dark"]
    mat_steel = mats["steel"]
    mat_red = mats["red"]
    mat_yellow = mats["yellow"]
    mat_white = mats["white"]
    mat_btn_g = mats["btn_green"]
    mat_btn_r = mats["btn_red"]
    mat_gglass = mats["gauge_glass"]
    mat_comb = mats["sight_combiner"]
    mat_ret = mats["sight_reticle"]
    mat_visor = mats["visor_smoke"]

    ck = H.make_empty("AH1_PilotCockpit", loc=tuple(CK_ORIGIN_BL))

    # Strict slim-hull panel anchors (every coordinate kept well inside |x| <= 0.39m):
    # Pilot eye in ck-coords = (0.0, +0.52, 0.0) -> Blender (0.0, 1.60, 2.43)
    anchors_spec = {
        "Front":    ((0.0, 0.22, -0.56), (-0.22, 0.0, 0.0)),
        "Left":     ((-0.305, -0.155, -0.18), None),
        "Right":    ((0.305, -0.155, -0.18), None),
        "Overhead": ((0.0, 0.76, -0.32), (0.85, 0.0, 0.0)),
    }
    anchors = {}
    anchor_xfs = {}
    for k, (pos_ck, rot_gd) in anchors_spec.items():
        if k == "Left":
            r_gd = Matrix.Rotation(-0.14, 3, 'Z') @ Matrix.Rotation(-math.pi * 0.5, 3, 'X')
            r_bl = _C_GD_TO_BL @ r_gd @ _C_BL_TO_GD
            xf = r_bl.to_4x4()
            xf.translation = gd_vec_to_bl(pos_ck)
            rot_bl = r_bl.to_euler('XYZ')
        elif k == "Right":
            r_gd = Matrix.Rotation(+0.14, 3, 'Z') @ Matrix.Rotation(-math.pi * 0.5, 3, 'X')
            r_bl = _C_GD_TO_BL @ r_gd @ _C_BL_TO_GD
            xf = r_bl.to_4x4()
            xf.translation = gd_vec_to_bl(pos_ck)
            rot_bl = r_bl.to_euler('XYZ')
        else:
            xf = gd_yxz_to_bl_mat4(pos_ck, rot_gd)
            rot_bl = gd_yxz_to_bl_rot(*rot_gd)
        anchors[k] = H.make_empty(f"AH1_PanelAnchor_{k}", loc=tuple(gd_vec_to_bl(pos_ck)), rot=tuple(rot_bl), parent=ck)
        anchor_xfs[k] = xf

    struct_uv_jobs = []
    panel_objs = []

    # =========================================================================
    # 1. RAZOR-SLIM TUB, TREADPLATE FLOOR, LINERS, HARNESS LOOMS & COIL CORD
    #    Max tub outer half-width <= 0.405m (well inside 0.45m inner hull!)
    # =========================================================================
    bm_tub = bmesh.new()
    # mat slots: 0=charcoal(struct), 1=vinyl(struct), 2=liner(struct), 3=tread(struct), 4=dark, 5=steel, 6=yellow
    # Pilot cockpit floor at z_bl = 1.35 -> ck y = -0.56 (7cm above 1.28 inner hull bottom)
    _add_rbox_gd(bm_tub, 0.76, 0.036, 1.24, 0.008, pos_gd=(0.0, -0.56, -0.04), mat_idx=3)
    # Footwell / rudder pedal trough box forward under front dashboard
    _add_rbox_gd(bm_tub, 0.70, 0.30, 0.04, 0.010, pos_gd=(0.0, -0.39, -0.66), mat_idx=1)
    # CPG lower floor deck (y_bl in [2.32, 3.82] => ck z in [-2.22, -0.72], floor z_bl = 1.15 => ck y = -0.76)
    _add_rbox_gd(bm_tub, 0.62, 0.032, 1.48, 0.008, pos_gd=(0.0, -0.76, -1.46), mat_idx=3)

    # Slim inner tub side wall skirts & sill rails (|x| <= 0.395m -> zero exterior poke!)
    for sd in (-1.0, 1.0):
        _add_rbox_gd(bm_tub, 0.020, 0.46, 1.24, 0.005, pos_gd=(sd * 0.390, -0.30, -0.04), mat_idx=2)
        _add_rbox_gd(bm_tub, 0.038, 0.032, 1.26, 0.007, pos_gd=(sd * 0.386, -0.04, -0.04), mat_idx=0)
        # Canopy grab handles & hydraulic lines along slim side rails
        for bk in range(4):
            _add_cyl_gd(bm_tub, 0.003, 0.003, 0.005, 8, pos_gd=(sd * 0.372, -0.03, -0.45 + bk * 0.28), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=5)
        _add_tube_gd(bm_tub, [(sd * 0.375, -0.09, -0.46), (sd * 0.375, -0.09, 0.0), (sd * 0.375, -0.09, 0.46)], 0.006, 8, mat_idx=4)

    # Emergency canopy jettison handle on starboard sill (yellow/black loop)
    xf_ej = gd_yxz_to_bl_mat4((0.365, -0.01, -0.34), (0.0, -math.pi * 0.5, 0.0))
    _add_rbox_gd(bm_tub, 0.042, 0.026, 0.012, 0.003, mat_idx=4, xf_parent=xf_ej)
    _add_tube_gd(bm_tub, [(-0.015, 0, 0.006), (-0.015, 0, 0.030), (0.015, 0, 0.030), (0.015, 0, 0.006)], 0.0048, 8, mat_idx=6, xf_parent=xf_ej)

    # Coiled helmet ICS cord on port sill
    _add_cyl_gd(bm_tub, 0.010, 0.010, 0.015, 10, pos_gd=(-0.376, -0.14, 0.14), rot_gd=(0, 0, math.pi * 0.5), mat_idx=5)
    coil_pts = []
    for ci in range(40):
        cf = ci / 39.0
        ang = cf * math.tau * 4.5
        coil_pts.append((-0.360 + math.cos(ang) * 0.007, -0.16 - cf * 0.14, 0.15 + math.sin(ang) * 0.007 + cf * 0.08))
    _add_tube_gd(bm_tub, coil_pts, 0.0024, 6, mat_idx=4)

    tub_obj = _add_mesh_obj("AH1_CockpitTub", bm_tub, mat=[mat_struct, mat_struct, mat_struct, mat_struct, mat_dark, mat_steel, mat_yellow], parent=ck)
    struct_uv_jobs.extend([(tub_obj, 0, "charcoal"), (tub_obj, 1, "vinyl"), (tub_obj, 2, "liner"), (tub_obj, 3, "tread")])

    # =========================================================================
    # 2. CLASSIC COBRA FRONT DASHBOARD (9 ANALOG DIALS + COMPACT NTS/WPN CRT)
    #    Width = 0.54m, Height = 0.32m -> max width w/ glare shield = 0.59m (|x| <= 0.295m)
    # =========================================================================
    FRONT_W, FRONT_H = 0.54, 0.32
    analog_gauges = [
        # Col 1 (x = -0.195)
        ("mAsi",  -0.195,  0.068, 0.036),
        ("mDg",   -0.195, -0.015, 0.036),
        ("mEng",  -0.195, -0.098, 0.034),
        # Col 2 (x = -0.095)
        ("mAi",   -0.095,  0.068, 0.042),
        ("mAlt",  -0.095, -0.022, 0.036),
        ("mEgt",  -0.095, -0.105, 0.034),
        # Col 3 (x = +0.012)
        ("mTrq",   0.012,  0.072, 0.035),
        ("mTach",  0.012, -0.012, 0.035),
        ("mVsi",   0.012, -0.098, 0.034),
    ]
    front_circles = [(gx, gy, gr * 0.98) for _, gx, gy, gr in analog_gauges]
    # Top mAnn strip + lower-right compact NTS/WPN CRT (mMfdR)
    front_rects = [
        (0.0,   0.136, 0.480, 0.024),
        (0.162, -0.024, 0.160, 0.148),
    ]
    front_subplates = [
        (-0.248,  0.151, 0.496, 0.030, 0.0045),
        (-0.252,  0.114, 0.304, 0.258, 0.0055),
        ( 0.064,  0.114, 0.192, 0.258, 0.0055),
    ]

    bm_front = bmesh.new()
    bm_front_gl = bmesh.new()
    xf_f = anchor_xfs["Front"]
    # mat slots: 0=panels, 1=charcoal(struct), 2=vinyl(struct), 3=dark, 4=steel, 5=btn_green
    _add_stepped_faceplate_with_cutouts(
        bm_front, FRONT_W, FRONT_H, "front", front_subplates,
        circles=front_circles, rects=front_rects, thickness=0.003,
        mat_panel=0, mat_bevel=3, mat_steel=4, xf_parent=xf_f,
    )
    # Recessed instrument tub & backing shroud behind dashboard (width 0.56m <= 0.59m)
    _add_rbox_gd(bm_front, 0.565, 0.350, 0.130, 0.016, pos_gd=(0.0, 0.0, -0.072), mat_idx=1, xf_parent=xf_f)

    # 9 Analog Gauge 3D Bezels + Glass + Baro/HDG setting knobs
    for gid, gx, gy, gr in analog_gauges:
        _add_gauge_bezel_gd(bm_front, bm_front_gl, gx, gy, gr, gid, xf_f, mat_dark=3, mat_steel=4, z_off=0.0055)

    # Lower-right NTS/WPN CRT 3D Bezel + OSBs + Brightness knobs + Glass
    _add_mfd_bezel_gd(
        bm_front, bm_front_gl, 0.162, -0.024, 0.160, 0.148, xf_f,
        mat_dark=3, mat_steel=4, mat_pip=5, z_off=0.0055,
        osb_per_side=4, bottom_softkeys=4, corner_knobs=False, dual_knobs=True,
    )

    # Top mAnn annunciator bezel frame
    abw, abh, aby = 0.480, 0.024, 0.136
    _add_rbox_gd(bm_front, abw + 0.008, 0.003, 0.006, 0.0005, pos_gd=(0.0, aby + abh * 0.5 + 0.002, 0.0075), mat_idx=3, xf_parent=xf_f)
    _add_rbox_gd(bm_front, abw + 0.008, 0.003, 0.006, 0.0005, pos_gd=(0.0, aby - abh * 0.5 - 0.002, 0.0075), mat_idx=3, xf_parent=xf_f)

    # Compact matte vinyl glare shield (width 0.585m => |x| <= 0.2925m inside 0.314m canopy shoulder!)
    gs_w, gs_d, gs_y = 0.585, 0.19, FRONT_H * 0.5 + 0.020
    xf_gs = xf_f @ gd_yxz_to_bl_mat4((0.0, gs_y, 0.022))
    _add_rbox_gd(bm_front, 0.570, 0.018, 0.055, 0.004, pos_gd=(0.0, FRONT_H * 0.5 + 0.010, -0.012), mat_idx=2, xf_parent=xf_f)
    _add_rbox_gd(bm_front, gs_w, 0.028, gs_d, 0.012, pos_gd=(0.0, 0.0, 0.0), rot_gd=(0.08, 0.0, 0.0), mat_idx=2, xf_parent=xf_gs)
    _add_cyl_gd(bm_front, 0.010, 0.010, gs_w - 0.03, 12, pos_gd=(0.0, -0.004, gs_d * 0.47), rot_gd=(0.0, 0.0, math.pi * 0.5), mat_idx=2, xf_parent=xf_gs)
    for vx in (-0.16, 0.0, 0.16):
        _add_rbox_gd(bm_front, 0.09, 0.004, 0.022, 0.001, pos_gd=(vx, 0.014, -gs_d * 0.14), mat_idx=3, xf_parent=xf_gs)
        _add_cyl_gd(bm_front, 0.009, 0.010, 0.020, 10, pos_gd=(vx * 1.15, -0.022, gs_d * 0.42), rot_gd=(0.35, 0, 0), mat_idx=3, xf_parent=xf_gs)

    # Standby magnetic compass on right-side glare shield brow
    _add_cyl_gd(bm_front, 0.017, 0.017, 0.030, 12, pos_gd=(0.195, 0.032, 0.020), mat_idx=3, xf_parent=xf_gs)
    _add_rbox_gd(bm_front, 0.026, 0.020, 0.022, 0.002, pos_gd=(0.195, 0.032, 0.030), mat_idx=3, xf_parent=xf_gs)

    front_obj = _add_mesh_obj(
        "AH1_FrontDashboard", bm_front,
        mat=[mat_panels, mat_struct, mat_struct, mat_dark, mat_steel, mat_btn_g], parent=ck,
    )
    panel_objs.append(front_obj)
    struct_uv_jobs.extend([(front_obj, 1, "charcoal"), (front_obj, 2, "vinyl")])
    _add_mesh_obj("AH1_FrontGlass", bm_front_gl, mat=mat_gglass, parent=ck, smooth=False, split_angle=0.0)

    # =========================================================================
    # 3. NVG REFLECTOR HUD / HELMET SIGHT COMBINER (ATOP GLARE SHIELD)
    # =========================================================================
    bm_hud = bmesh.new()
    xf_h = gd_yxz_to_bl_mat4((0.0, 0.435, -0.455), (0.0, 0.0, 0.0))
    _add_rbox_gd(bm_hud, 0.145, 0.026, 0.095, 0.004, pos_gd=(0.0, 0.0, 0.0), mat_idx=0, xf_parent=xf_h)
    _add_cyl_gd(bm_hud, 0.038, 0.042, 0.016, 20, pos_gd=(0.0, 0.016, 0.006), mat_idx=0, xf_parent=xf_h)
    for sx in (-1.0, 1.0):
        _add_rbox_gd(bm_hud, 0.010, 0.105, 0.018, 0.002, pos_gd=(sx * 0.072, 0.060, 0.010), rot_gd=(-0.38, 0.0, 0.0), mat_idx=0, xf_parent=xf_h)
    _add_mesh_obj("AH1_HUDFrame", bm_hud, mat=[mat_dark, mat_steel], parent=ck)

    bm_comb = bmesh.new()
    _add_rbox_gd(bm_comb, 0.132, 0.098, 0.003, 0.0008, pos_gd=(0.0, 0.064, 0.010), rot_gd=(-0.38, 0.0, 0.0), mat_idx=0, xf_parent=xf_h)
    _add_mesh_obj("AH1_HUDGlass", bm_comb, mat=mat_comb, parent=ck, smooth=False, split_angle=0.0)

    bm_ret = bmesh.new()
    xf_ret = xf_h @ gd_yxz_to_bl_mat4((0.0, 0.066, 0.008), (-0.38 + math.pi * 0.5, 0.0, 0.0))
    _add_torus_gd(bm_ret, 0.024, 0.0010, 20, 6, mat_idx=0, xf_parent=xf_ret)
    _add_torus_gd(bm_ret, 0.003, 0.0009, 10, 5, mat_idx=0, xf_parent=xf_ret)
    for dx, dz in ((-0.032, 0), (0.032, 0), (0, -0.032), (0, 0.032)):
        _add_rbox_gd(bm_ret, 0.014 if dx else 0.0018, 0.0018, 0.0018 if dx else 0.014, 0.0, pos_gd=(dx, 0.0, dz), mat_idx=0, xf_parent=xf_ret)
    _add_mesh_obj("AH1_HUDReticle", bm_ret, mat=mat_ret, parent=ck)

    # =========================================================================
    # 4. SLIM LEFT CONSOLE (ENGINE / FUEL / APU / T700 CONDITION LEVERS)
    #    Width = 0.155m centered at x = -0.305 -> |x| <= 0.382m (inside hull!)
    # =========================================================================
    SIDE_W, SIDE_H = 0.155, 0.64
    bm_left = bmesh.new()
    xf_l = anchor_xfs["Left"]
    # mat slots: 0=panels, 1=charcoal(struct), 2=dark, 3=steel, 4=red, 5=yellow, 6=btn_g, 7=btn_r, 8=white
    _add_stepped_faceplate_with_cutouts(
        bm_left, SIDE_W, SIDE_H, "left",
        subplates=[
            (-0.072,  0.300, 0.144, 0.175, 0.0030),
            (-0.072,  0.115, 0.144, 0.215, 0.0030),
            (-0.072, -0.105, 0.144, 0.185, 0.0030),
        ],
        thickness=0.0025, mat_panel=0, mat_bevel=2, mat_steel=3, xf_parent=xf_l,
    )
    _add_rbox_gd(bm_left, SIDE_W + 0.010, SIDE_H + 0.012, 0.090, 0.008, pos_gd=(0.0, 0.0, -0.048), mat_idx=1, xf_parent=xf_l)

    left_switches = {
        "msvc":  (-0.040,  0.245, mat_white),
        "mpL":   ( 0.036,  0.245, mat_white),
        "mfcL":  (-0.040,  0.165, mat_red),
        "mfcR":  ( 0.036,  0.165, mat_red),
    }
    for sid, (sx, sy, tip_m) in left_switches.items():
        grd = sid in ("mfcL", "mfcR")
        _add_toggle_hardware(bm_left, (sx, sy, 0.0034), 0.90, grd, xf_l, mat_dark=2, mat_steel=3, mat_yellow=5, mat_red=4, include_lever_static=False)
        if grd:
            _create_guard_obj(f"AH1_Guard_{sid}", (sx, sy, 0.0034), 0.90, mat_red, anchors["Left"])
        _create_toggle_lever_obj(f"AH1_Sw_{sid}", (sx, sy, 0.0034), 0.90, tip_m, anchors["Left"], mat_steel)

    # APU & Twin T700 Start Panel (middle subplate)
    for bid, px, py, bmat in (
        ("mapuS",  -0.042,  0.065, mat_btn_g),
        ("mapuX",   0.038,  0.065, mat_btn_r),
        ("mstart", -0.042, -0.070, mat_btn_g),
        ("mabort",  0.038, -0.070, mat_btn_r),
    ):
        _add_rbox_gd(bm_left, 0.022, 0.020, 0.006, 0.001, pos_gd=(px, py, 0.005), mat_idx=2, xf_parent=xf_l)
        bm_btn = bmesh.new()
        _add_rbox_gd(bm_btn, 0.016, 0.014, 0.006, 0.001, pos_gd=(0.0, 0.0, 0.0), mat_idx=0)
        _add_mesh_obj(f"AH1_Btn_{bid}", bm_btn, mat=bmat, parent=anchors["Left"], loc=tuple(gd_vec_to_bl((px, py, 0.009))))

    # Selector knob (msel)
    _add_cyl_gd(bm_left, 0.018, 0.020, 0.005, 16, pos_gd=(0.0, -0.005, 0.005), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=2, xf_parent=xf_l)
    bm_sel = bmesh.new()
    _add_cyl_gd(bm_sel, 0.011, 0.013, 0.016, 12, pos_gd=(0.0, 0.0, 0.008), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=0)
    _add_rbox_gd(bm_sel, 0.004, 0.020, 0.010, 0.001, pos_gd=(0.0, 0.005, 0.014), mat_idx=1)
    _add_mesh_obj("AH1_StartSelKnob", bm_sel, mat=[mat_dark, mat_white], parent=anchors["Left"], loc=tuple(gd_vec_to_bl((0.0, -0.005, 0.008))))

    # Slotted twin T700 condition lever quadrant (aft section: mcondL, mcondR)
    _add_rbox_gd(bm_left, 0.118, 0.132, 0.014, 0.003, pos_gd=(0.0, -0.205, 0.006), mat_idx=2, xf_parent=xf_l)
    for lx in (-0.034, 0.034):
        _add_rbox_gd(bm_left, 0.014, 0.104, 0.005, 0.001, pos_gd=(lx, -0.205, 0.012), mat_idx=1, xf_parent=xf_l)
    for lid, lx in (("L", -0.034), ("R", 0.034)):
        bm_cl = bmesh.new()
        _add_rbox_gd(bm_cl, 0.007, 0.009, 0.064, 0.001, pos_gd=(0.0, 0.0, 0.032), mat_idx=0)
        _add_cyl_gd(bm_cl, 0.012, 0.012, 0.024, 12, pos_gd=(0.0, 0.0, 0.068), rot_gd=(0.0, 0.0, math.pi * 0.5), mat_idx=1)
        _add_mesh_obj(f"AH1_CondLever_{lid}", bm_cl, mat=[mat_steel, mat_yellow], parent=anchors["Left"], loc=tuple(gd_vec_to_bl((lx, -0.205, 0.010))))

    left_obj = _add_mesh_obj(
        "AH1_LeftConsole", bm_left,
        mat=[mat_panels, mat_struct, mat_dark, mat_steel, mat_red, mat_yellow, mat_btn_g, mat_btn_r, mat_white],
        parent=ck,
    )
    panel_objs.append(left_obj)
    struct_uv_jobs.append((left_obj, 1, "charcoal"))

    # =========================================================================
    # 5. SLIM RIGHT CONSOLE (ELECTRICAL / LIGHTING / RADIO DECK)
    #    Width = 0.155m centered at x = +0.305 -> |x| <= 0.382m (inside hull!)
    # =========================================================================
    bm_right = bmesh.new()
    xf_r = anchor_xfs["Right"]
    _add_stepped_faceplate_with_cutouts(
        bm_right, SIDE_W, SIDE_H, "right",
        subplates=[
            (-0.072,  0.300, 0.144, 0.195, 0.0030),
            (-0.072,  0.095, 0.144, 0.215, 0.0030),
            (-0.072, -0.130, 0.144, 0.165, 0.0030),
        ],
        thickness=0.0025, mat_panel=0, mat_bevel=2, mat_steel=3, xf_parent=xf_r,
    )
    _add_rbox_gd(bm_right, SIDE_W + 0.010, SIDE_H + 0.012, 0.090, 0.008, pos_gd=(0.0, 0.0, -0.048), mat_idx=1, xf_parent=xf_r)

    right_switches = {
        "batt":    (-0.038,  0.235, mat_yellow),
        "mgenL":   (-0.038,  0.135, mat_yellow),
        "mgenR":   ( 0.038,  0.135, mat_yellow),
        "mbeacon": (-0.038,  0.025, mat_red),
        "nav":     ( 0.038,  0.025, mat_white),
        "ldg":     (-0.038, -0.085, mat_white),
        "dome":    ( 0.038, -0.085, mat_white),
    }
    for sid, (sx, sy, tip_mat) in right_switches.items():
        _add_toggle_hardware(bm_right, (sx, sy, 0.0034), 0.90, False, xf_r, mat_dark=2, mat_steel=3, mat_yellow=5, mat_red=4, include_lever_static=False)
        _create_toggle_lever_obj(f"AH1_Sw_{sid}", (sx, sy, 0.0034), 0.90, tip_mat, anchors["Right"], mat_steel)

    # Decorative UHF/VHF & ICS rotary knobs in aft radio bay
    for kx, ky in ((-0.038, -0.215), (0.038, -0.215), (-0.038, -0.275), (0.038, -0.275)):
        _add_rotary_static(bm_right, (kx, ky, 0.0034), 0.011, 0.25, True, False, xf_r, mat_dark=2, mat_steel=3, mat_white=6)
    _add_azs_grid_static(bm_right, 0.038, 0.235, 1, 1, 0.025, 0.025, xf_r, mat_steel=3, mat_white=6, mat_dark=2, z_off=0.0034)

    right_obj = _add_mesh_obj(
        "AH1_RightConsole", bm_right,
        mat=[mat_panels, mat_struct, mat_dark, mat_steel, mat_red, mat_yellow, mat_white],
        parent=ck,
    )
    panel_objs.append(right_obj)
    struct_uv_jobs.append((right_obj, 1, "charcoal"))

    # =========================================================================
    # 6. OVERHEAD HYDRAULIC & ROTOR BRAKE CONSOLE (0.34m x 0.12m)
    # =========================================================================
    OH_W, OH_H = 0.34, 0.12
    bm_oh = bmesh.new()
    xf_oh = anchor_xfs["Overhead"]
    _add_stepped_faceplate_with_cutouts(
        bm_oh, OH_W, OH_H, "overhead",
        subplates=[(-0.162, 0.052, 0.120, 0.104, 0.003), (0.042, 0.052, 0.120, 0.104, 0.003)],
        thickness=0.0025, mat_panel=0, mat_bevel=2, mat_steel=3, xf_parent=xf_oh,
    )
    _add_rbox_gd(bm_oh, OH_W + 0.018, OH_H + 0.018, 0.064, 0.008, pos_gd=(0.0, 0.0, -0.035), mat_idx=1, xf_parent=xf_oh)
    for sid, sx, sy, tip_m in (("mhyd", -0.085, 0.0, mat_yellow), ("rbrake", 0.085, 0.0, mat_red)):
        _add_toggle_hardware(bm_oh, (sx, sy, 0.0034), 0.95, False, xf_oh, mat_dark=2, mat_steel=3, mat_yellow=5, mat_red=4, include_lever_static=False)
        _create_toggle_lever_obj(f"AH1_Sw_{sid}", (sx, sy, 0.0034), 0.95, tip_m, anchors["Overhead"], mat_steel)
    _add_azs_grid_static(bm_oh, 0.0, 0.0, 3, 2, 0.025, 0.044, xf_oh, mat_steel=3, mat_white=6, mat_dark=2, z_off=0.0005)

    oh_obj = _add_mesh_obj(
        "AH1_OverheadConsole", bm_oh,
        mat=[mat_panels, mat_struct, mat_dark, mat_steel, mat_red, mat_yellow, mat_white],
        parent=ck,
    )
    panel_objs.append(oh_obj)
    struct_uv_jobs.append((oh_obj, 1, "charcoal"))

    # =========================================================================
    # 7. ARMORED PILOT & CPG CHAIRS, PARTITIONS & FRONT CPG TSU SIGHT STATION
    #    (STRICTLY NO 'seat' or 'bulkhead' SUBSTRINGS!)
    # =========================================================================
    _build_armored_chair(
        "AH1_Chair_Pilot", (0.0, -0.20, 0.03), ck,
        mat_struct, mat_struct, mat_dark, mat_steel, mat_yellow, True, struct_uv_jobs,
    )
    # Front CPG chair in forward stepped cockpit (y_bl = 3.12 => ck z = -1.52, lower floor -0.76)
    _build_armored_chair(
        "AH1_Chair_CPG", (0.0, -0.44, -1.52), ck,
        mat_struct, mat_struct, mat_dark, mat_steel, mat_yellow, False, struct_uv_jobs,
    )

    # Armored Partitions (Mid divider between CPG & Pilot + Aft firewall behind Pilot)
    bm_part = bmesh.new()
    # AH1_Partition_Mid at ck z = -0.68 (y_bl = 2.28), from CPG floor -0.76 up to Pilot glare shield y = +0.20 (z_bl = 2.11)
    # Width 0.72m (|x| <= 0.36m, well inside inner hull!)
    _add_rbox_gd(bm_part, 0.72, 0.94, 0.052, 0.010, pos_gd=(0.0, -0.29, -0.68), mat_idx=0)
    # Padded top crash roll on divider
    _add_cyl_gd(bm_part, 0.034, 0.034, 0.70, 14, pos_gd=(0.0, 0.18, -0.68), rot_gd=(0.0, 0.0, math.pi * 0.5), mat_idx=1)

    # AH1_Partition_Aft at ck z = +0.60 (y_bl = 1.00), sealing rear Pilot bay up to canopy roof
    _add_rbox_gd(bm_part, 0.74, 0.88, 0.050, 0.010, pos_gd=(0.0, -0.14, 0.60), mat_idx=0)
    _add_rbox_gd(bm_part, 0.56, 0.52, 0.048, 0.010, pos_gd=(0.0, 0.50, 0.60), mat_idx=0)
    part_obj = _add_mesh_obj("AH1_Partitions", bm_part, mat=[mat_struct, mat_struct, mat_dark], parent=ck)
    struct_uv_jobs.extend([(part_obj, 0, "charcoal"), (part_obj, 1, "vinyl")])

    # Front CPG M65/NTS Telescopic Sight Unit (TSU) column + CPG glare shield & side consoles
    bm_cpg = bmesh.new()
    # CPG side consoles (narrow: |x| in [0.19, 0.31], well inside tapering nose hull!)
    for sd in (-1.0, 1.0):
        _add_rbox_gd(bm_cpg, 0.115, 0.12, 0.68, 0.008, pos_gd=(sd * 0.250, -0.44, -1.62), mat_idx=0)
    # CPG glare shield & TSU optical pedestal at y_bl = 3.70 (ck z = -2.10)
    _add_rbox_gd(bm_cpg, 0.44, 0.22, 0.16, 0.012, pos_gd=(0.0, -0.32, -2.06), mat_idx=1)
    _add_cyl_gd(bm_cpg, 0.095, 0.110, 0.34, 16, pos_gd=(0.0, -0.22, -1.96), rot_gd=(0.45, 0.0, 0.0), mat_idx=2)
    _add_rbox_gd(bm_cpg, 0.24, 0.12, 0.14, 0.012, pos_gd=(0.0, -0.09, -1.86), rot_gd=(0.25, 0.0, 0.0), mat_idx=2)
    # Dual TSU pantograph handgrips
    for sd in (-1.0, 1.0):
        _add_cyl_gd(bm_cpg, 0.015, 0.017, 0.12, 10, pos_gd=(sd * 0.14, -0.14, -1.80), mat_idx=2)
    # CPG textured backup panel plate
    _add_faceplate_with_cutouts(bm_cpg, 0.32, 0.18, "tsu_panel", thickness=0.004, mat_idx=4, xf_parent=gd_yxz_to_bl_mat4((0.0, -0.26, -1.95), (-0.30, 0.0, 0.0)))
    cpg_obj = _add_mesh_obj("AH1_TSU_Station", bm_cpg, mat=[mat_struct, mat_struct, mat_dark, mat_steel, mat_panels], parent=ck)
    panel_objs.append(cpg_obj)
    struct_uv_jobs.extend([(cpg_obj, 0, "charcoal"), (cpg_obj, 1, "vinyl")])

    # =========================================================================
    # 8. FLIGHT CONTROLS: CYCLIC, COLLECTIVE, TWIST GRIP & RUDDER PEDALS
    # =========================================================================
    bm_cyc = bmesh.new()
    _add_cyl_gd(bm_cyc, 0.044, 0.056, 0.048, 16, pos_gd=(0.0, 0.0, 0.0), mat_idx=0)
    _add_tube_gd(bm_cyc, [(0.0, 0.01, 0.0), (0.0, 0.12, -0.02), (0.0, 0.24, 0.04), (0.0, 0.34, 0.02)], 0.012, 10, mat_idx=1)
    _add_cyl_gd(bm_cyc, 0.018, 0.020, 0.135, 14, pos_gd=(0.0, 0.39, 0.02), rot_gd=(0.12, 0.0, 0.0), mat_idx=0)
    _add_rbox_gd(bm_cyc, 0.042, 0.046, 0.036, 0.008, pos_gd=(0.0, 0.455, 0.015), mat_idx=0)
    for hx, hy, hz, mi in ((0.0, 0.468, 0.028, 2), (-0.014, 0.464, 0.022, 3), (0.0, 0.435, -0.004, 2)):
        _add_cyl_gd(bm_cyc, 0.005, 0.006, 0.010, 8, pos_gd=(hx, hy, hz), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=mi)
    _add_mesh_obj("AH1_CyclicPivot", bm_cyc, mat=[mat_dark, mat_steel, mat_red, mat_yellow], parent=ck, loc=gd_vec_to_bl((0.0, -0.44, -0.26)))

    bm_col = bmesh.new()
    _add_cyl_gd(bm_col, 0.034, 0.042, 0.055, 14, pos_gd=(0.0, 0.0, 0.0), mat_idx=0)
    _add_tube_gd(bm_col, [(0.0, 0.0, 0.0), (0.0, 0.045, -0.10), (0.0, 0.075, -0.21)], 0.012, 10, mat_idx=1)
    coll_piv = _add_mesh_obj("AH1_CollectivePivot", bm_col, mat=[mat_dark, mat_steel], parent=ck, loc=gd_vec_to_bl((-0.185, -0.32, 0.05)))

    bm_tw = bmesh.new()
    _add_cyl_gd(bm_tw, 0.017, 0.017, 0.115, 14, pos_gd=(0.0, 0.0, -0.055), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=0)
    _add_rbox_gd(bm_tw, 0.042, 0.036, 0.046, 0.006, pos_gd=(0.0, 0.012, -0.125), mat_idx=0)
    _add_cyl_gd(bm_tw, 0.005, 0.005, 0.010, 8, pos_gd=(0.010, 0.022, -0.125), mat_idx=2)
    _add_mesh_obj("AH1_TwistGripPivot", bm_tw, mat=[mat_dark, mat_steel, mat_red], parent=coll_piv, loc=gd_vec_to_bl((0.0, 0.075, -0.21)))

    # Anti-torque rudder pedals
    for tag, px in (("L", -0.120), ("R", 0.120)):
        bm_ped = bmesh.new()
        _add_tube_gd(bm_ped, [(0.0, 0.0, 0.0), (0.0, 0.10, 0.02)], 0.009, 8, mat_idx=1)
        _add_rbox_gd(bm_ped, 0.088, 0.115, 0.016, 0.003, pos_gd=(0.0, 0.125, 0.024), rot_gd=(-0.32, 0, 0), mat_idx=0)
        _add_rbox_gd(bm_ped, 0.072, 0.022, 0.010, 0.002, pos_gd=(0.0, 0.082, 0.018), mat_idx=1)
        _add_mesh_obj(f"AH1_Pedal_{tag}", bm_ped, mat=[mat_dark, mat_steel], parent=ck, loc=gd_vec_to_bl((px, -0.50, -0.49)))

    # =========================================================================
    # 9. COCKPIT DATA PLACARDS
    # =========================================================================
    bm_pl = bmesh.new()
    _add_faceplate_with_cutouts(bm_pl, 0.110, 0.036, "placard_lim", thickness=0.0015, mat_idx=0, xf_parent=gd_yxz_to_bl_mat4((-0.14, 0.405, -0.43), (-1.28, 0.0, 0.0)))
    _add_faceplate_with_cutouts(bm_pl, 0.140, 0.044, "placard_rear", thickness=0.0015, mat_idx=0, xf_parent=gd_yxz_to_bl_mat4((0.0, 0.24, 0.568), (0.0, math.pi, 0.0)))
    _add_faceplate_with_cutouts(bm_pl, 0.068, 0.040, "placard_ej", thickness=0.0015, mat_idx=0, xf_parent=gd_yxz_to_bl_mat4((0.365, -0.055, -0.34), (0.0, -math.pi * 0.5, 0.0)))
    pl_obj = _add_mesh_obj("AH1_Placards", bm_pl, mat=mat_panels, parent=ck)
    panel_objs.append(pl_obj)

    if extra_struct_uv_jobs is not None:
        extra_struct_uv_jobs.extend(struct_uv_jobs)

    return {
        "ck": ck,
        "anchors": anchors,
        "struct_uv_jobs": struct_uv_jobs,
        "panel_objs": panel_objs,
    }
