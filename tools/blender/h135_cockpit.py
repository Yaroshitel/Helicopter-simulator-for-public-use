"""Builds the Airbus H135 (SP-HXX HEMS) Helionix 3-screen glass cockpit & HEMS cabin in Blender 4.2 LTS.

Features:
  - H135_PilotCockpit root at CK_ORIGIN_BL = (0.0, 1.55, 1.31) matching Godot cam_seat offset
  - Stepped CDT faceplate dashboard (Front 0.80x0.34m) with 3 wide Helionix FND/MFD bezels
    (mMfdL, mMfdC, mMfdR), bottom softkeys, corner knobs, center Thales IESI (ai) +
    standby ASI/ALT + top mAnn annunciator strip + low-profile glare shield
  - Sloped Center Pedestal (0.24x0.50m) with APMS 4-axis autopilot panel, Fuel/APU/Hyd/Start
    switches (msvc, mpL, red-guarded mfcL/mfcR, mapuS, mapuX, rotary msel, mhyd, mstart,
    mabort), and dual 3-pos FADEC levers (H135_CondLever_L/R)
  - Tilted Overhead Console (0.48x0.18m at +0.85 rad toward cam_seat) with batt, mgenL, mgenR,
    mbeacon, nav, ldg, dome, overhead CB bank, and gated H135_RotorBrakeLever (rbrake)
  - Flight controls: H135_CyclicPivot, H135_CollectivePivot, H135_TwistGripPivot, H135_Pedal_L/R
  - HEMS Cabin: 2 front pilot chairs, 1 rear-facing HEMS medic chair, 3 rear crew chairs,
    starboard H135_MedRack (twin green oxygen bottles + brass valves + backlit vitals monitor +
    first-aid kit), overhead grab rails, rib arches, and aft clamshell H135_Partition
    — zero "seat" or "bulkhead" substrings in any object name!
"""

from __future__ import annotations

import math
import bmesh
import bpy
from mathutils import Matrix, Vector

import cockpit_common as CC
import heli_lib as H


PANEL_ATLAS_W = 2048
PANEL_ATLAS_H = 1024
PANEL_RECTS_PX = {
    "front":        (16,   16,  1296, 560),
    "pedestal":     (1328, 16,  1736, 866),
    "overhead":     (16,   580, 976,  940),
    "placard_lim":  (992,  580, 1300, 680),
    "placard_rear": (992,  700, 1300, 800),
    "swatches":     (1756, 16,  2032, 1008),
}


def get_panel_uv_rect(name: str) -> tuple[float, float, float, float]:
    return CC.get_panel_uv_rect_from_px(PANEL_RECTS_PX, PANEL_ATLAS_W, PANEL_ATLAS_H, name)


# cam_seat = (0.32, 0.58, -1.55), model_y = -1.25 -> seat_model = (0.32, 1.83, -1.55)
# ck_model = (0.0, 1.31, -1.55) -> Blender (0.0, 1.55, 1.31)
CK_ORIGIN_BL = Vector((0.0, 1.55, 1.31))

gd_vec_to_bl = CC.gd_vec_to_bl
gd_yxz_to_bl_rot = CC.gd_yxz_to_bl_rot
gd_yxz_to_bl_mat4 = CC.gd_yxz_to_bl_mat4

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


def _add_hems_chair(
    bm: bmesh.types.BMesh,
    pos_gd: tuple[float, float, float],
    yaw_gd: float,
    width: float,
    has_headrest: bool,
    mat_leather: int,
    mat_dark: int,
    mat_steel: int,
) -> None:
    """Adds a modern HEMS crew/pilot chair (never named 'seat') in ck-relative Godot coords."""
    xf = gd_yxz_to_bl_mat4(pos_gd, (0.0, yaw_gd, 0.0))
    _add_rbox_gd(bm, width * 0.74, 0.08, 0.34, 0.012, pos_gd=(0.0, 0.04, 0.0), mat_idx=mat_dark, xf_parent=xf)
    for sx in (-width * 0.30, width * 0.30):
        _add_cyl_gd(bm, 0.011, 0.011, 0.38, 8, pos_gd=(sx, 0.015, 0.0), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=mat_steel, xf_parent=xf)
    _add_rbox_gd(bm, width, 0.092, 0.42, 0.024, pos_gd=(0.0, 0.125, -0.02), mat_idx=mat_leather, xf_parent=xf)
    for sx in (-width * 0.44, width * 0.44):
        _add_rbox_gd(bm, 0.052, 0.072, 0.38, 0.016, pos_gd=(sx, 0.16, -0.02), mat_idx=mat_leather, xf_parent=xf)
    xf_bk = xf @ gd_yxz_to_bl_mat4((0.0, 0.34, 0.19), (0.14, 0.0, 0.0))
    _add_rbox_gd(bm, width * 0.94, 0.45, 0.082, 0.022, pos_gd=(0.0, 0.0, 0.0), mat_idx=mat_leather, xf_parent=xf_bk)
    _add_rbox_gd(bm, width * 0.76, 0.35, 0.028, 0.012, pos_gd=(0.0, -0.02, -0.036), mat_idx=mat_leather, xf_parent=xf_bk)
    if has_headrest:
        _add_rbox_gd(bm, width * 0.50, 0.12, 0.070, 0.018, pos_gd=(0.0, 0.27, -0.01), mat_idx=mat_leather, xf_parent=xf_bk)
        for sx in (-0.06, 0.06):
            _add_cyl_gd(bm, 0.008, 0.008, 0.08, 8, pos_gd=(sx, 0.21, -0.01), mat_idx=mat_steel, xf_parent=xf_bk)
    for sx in (-width * 0.50, width * 0.50):
        _add_rbox_gd(bm, 0.040, 0.038, 0.26, 0.012, pos_gd=(sx, 0.25, 0.05), mat_idx=mat_leather, xf_parent=xf)


def _create_rotary_knob_obj(name: str, pos_gd, r: float, parent_obj, mat_dark, mat_steel, mat_white) -> bpy.types.Object:
    bm = bmesh.new()
    _add_cyl_gd(bm, r * 1.15, r * 1.25, 0.003, 14, pos_gd=(0, 0, 0.0015), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=1)
    _add_cyl_gd(bm, r, r * 1.08, 0.012, 16, pos_gd=(0, 0, 0.008), rot_gd=(math.pi * 0.5, 0, 0), bevel=0.0012, mat_idx=0)
    _add_rbox_gd(bm, r * 0.38, r * 1.78, 0.007, 0.001, pos_gd=(0, r * 0.14, 0.015), mat_idx=0)
    _add_rbox_gd(bm, r * 0.20, r * 0.90, 0.002, 0.0, pos_gd=(0, r * 0.45, 0.0185), mat_idx=2)
    return _add_mesh_obj(name, bm, mat=[mat_dark, mat_steel, mat_white], parent=parent_obj, loc=gd_vec_to_bl(pos_gd))


def build_h135_cockpit(mats: dict, interior_regions: dict) -> dict:
    """Builds H135_PilotCockpit, 3-screen Helionix dashboard, pedestal, tilted overhead & HEMS cabin."""
    mat_interior = mats["interior"]
    mat_panels = mats["panels"]
    mat_dark = mats["dark"]
    mat_steel = mats["steel"]
    mat_red = mats["red"]
    mat_yellow = mats["yellow"]
    mat_white = mats["white"]
    mat_leather = mats["leather"]
    mat_btn_g = mats["btn_green"]
    mat_btn_a = mats["btn_amber"]
    mat_oxy = mats["oxy_green"]
    mat_gglass = mats["gauge_glass"]
    mat_visor = mats["visor_smoke"]

    ck = H.make_empty("H135_PilotCockpit", loc=tuple(CK_ORIGIN_BL))

    # Anchors in ck-relative Godot coordinates (+X stbd, +Y up, -Z fwd)
    anchors_spec = {
        "Front":    ((0.0,  0.23, -0.74), (-0.22, 0.0, 0.0)),
        "Pedestal": ((0.0, -0.09, -0.43), (-1.02, 0.0, 0.0)),
        "Overhead": ((0.0,  0.76, -0.34), ( 0.85, 0.0, 0.0)),
    }
    anchors = {}
    anchor_xfs = {}
    for k, (pos_ck, rot_gd) in anchors_spec.items():
        xf = gd_yxz_to_bl_mat4(pos_ck, rot_gd)
        rot_bl = gd_yxz_to_bl_rot(*rot_gd)
        anchors[k] = H.make_empty(f"H135_PanelAnchor_{k}", loc=tuple(gd_vec_to_bl(pos_ck)), rot=tuple(rot_bl), parent=ck)
        anchor_xfs[k] = xf

    panel_objs = []
    interior_uv_jobs = []

    # =========================================================================
    # 1. COCKPIT TUB, UTILITY FLOOR, COMPOSITE SIDEWALLS & GRAB RAILS
    # =========================================================================
    bm_tub = bmesh.new()
    # Non-slip ribbed utility floor from footwell (ck z=-1.10 -> y_bl=2.65) to aft partition (ck z=+2.42 -> y_bl=-0.87)
    # In ck-relative coords, cabin floor top surface is at y = -0.62 (z_bl = 1.31 - 0.62 = 0.69m)
    _add_rbox_gd(bm_tub, 1.22, 0.036, 3.45, 0.008, pos_gd=(0.0, -0.635, 0.68), mat_idx=0)
    # Narrow center footwell closure behind pedestal (width 0.42m keeps lower chin windows unobstructed!)
    _add_rbox_gd(bm_tub, 0.42, 0.50, 0.05, 0.012, pos_gd=(0.0, -0.37, -0.88), mat_idx=1)
    # Pilot/copilot rubber heel mats
    for hx in (-0.32, 0.32):
        _add_rbox_gd(bm_tub, 0.28, 0.012, 0.40, 0.004, pos_gd=(hx, -0.612, -0.56), mat_idx=2)
    # Lower side sill trim, armrests & overhead steel HEMS grab rails
    for sd in (-1.0, 1.0):
        _add_rbox_gd(bm_tub, 0.052, 0.16, 3.00, 0.014, pos_gd=(sd * 0.62, -0.52, 0.68), mat_idx=1)
        _add_rbox_gd(bm_tub, 0.055, 0.042, 0.44, 0.014, pos_gd=(sd * 0.58, -0.15, 0.02), mat_idx=3)
        _add_tube_gd(bm_tub, [(sd * 0.46, 0.84, 0.32), (sd * 0.46, 0.84, 2.25)], 0.011, 8, mat_idx=4)
    # Cabin structural rib arches (ck z = +0.58 and +1.58)
    for rz in (0.58, 1.58):
        _add_tube_gd(bm_tub, [(-0.64, -0.58, rz), (-0.68, 0.16, rz), (-0.44, 0.98, rz), (0.0, 1.08, rz), (0.44, 0.98, rz), (0.68, 0.16, rz), (0.64, -0.58, rz)], 0.024, 8, mat_idx=1)
    # Copilot static cyclic & pedals (starboard pilot controls are animated separately)
    _add_cyl_gd(bm_tub, 0.034, 0.048, 0.07, 12, pos_gd=(-0.32, -0.59, -0.24), mat_idx=3)
    _add_tube_gd(bm_tub, [(-0.32, -0.57, -0.24), (-0.32, -0.35, -0.27), (-0.32, -0.16, -0.20)], 0.015, 8, mat_idx=2)
    _add_rbox_gd(bm_tub, 0.038, 0.11, 0.044, 0.012, pos_gd=(-0.32, -0.10, -0.20), mat_idx=2)
    for px in (-0.41, -0.23):
        _add_rbox_gd(bm_tub, 0.072, 0.11, 0.018, 0.005, pos_gd=(px, -0.45, -0.64), rot_gd=(-0.48, 0, 0), mat_idx=2)
    # Eyeball air vents under dash
    for vx in (-0.34, 0.34):
        _add_cyl_gd(bm_tub, 0.024, 0.026, 0.022, 14, pos_gd=(vx, -0.02, -0.80), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=2)

    tub_obj = _add_mesh_obj("H135_CockpitTub", bm_tub, mat=[mat_interior, mat_interior, mat_dark, mat_leather, mat_steel], parent=ck)
    interior_uv_jobs.extend([(tub_obj, 0, "floor"), (tub_obj, 1, "trim")])

    # =========================================================================
    # 2. FRONT DASHBOARD: AIRBUS HELIONIX 3-SCREEN FND/MFD + IESI + STANDBY
    # =========================================================================
    # Front dimensions: 0.80m x 0.34m
    standby_gauges = [
        ("asi", -0.078, -0.118, 0.0245),
        ("alt",  0.078, -0.118, 0.0245),
    ]
    front_circles = [(gx, gy, gr * 0.98) for _, gx, gy, gr in standby_gauges]
    front_rects = [
        ( 0.000,  0.140, 0.720, 0.024),   # top mAnn strip
        (-0.264,  0.026, 0.214, 0.162),   # Left Helionix FND/MFD (mMfdL)
        ( 0.000,  0.026, 0.214, 0.162),   # Center Helionix FND/MFD (mMfdC)
        ( 0.264,  0.026, 0.214, 0.162),   # Right Helionix FND/MFD (mMfdR)
        ( 0.000, -0.118, 0.064, 0.056),   # Center Thales IESI standby (ai)
    ]
    front_subplates = [
        (-0.370,  0.160, 0.740, 0.038, 0.0045),
        (-0.388,  0.118, 0.248, 0.188, 0.0055),
        (-0.124,  0.118, 0.248, 0.188, 0.0055),
        ( 0.140,  0.118, 0.248, 0.188, 0.0055),
        (-0.388, -0.074, 0.776, 0.088, 0.0050),
    ]

    bm_front = bmesh.new()
    bm_front_gl = bmesh.new()
    xf_f = anchor_xfs["Front"]
    _add_stepped_faceplate_with_cutouts(
        bm_front, 0.80, 0.34, "front", front_subplates,
        circles=front_circles, rects=front_rects, thickness=0.003,
        mat_panel=0, mat_bevel=2, mat_steel=3, xf_parent=xf_f,
    )
    _add_rbox_gd(bm_front, 0.836, 0.376, 0.155, 0.018, pos_gd=(0.0, 0.0, -0.082), mat_idx=1, xf_parent=xf_f)

    # 3 Wide Airbus Helionix FND/MFD Bezels + 7 Bottom Softkeys + Corner Knobs + Glass
    for mx in (-0.264, 0.000, 0.264):
        _add_mfd_bezel_gd(
            bm_front, bm_front_gl, mx, 0.026, 0.214, 0.162, xf_f,
            mat_dark=2, mat_steel=3, mat_pip=5, z_off=0.0055,
            osb_per_side=0, bottom_softkeys=7, corner_knobs=True, dual_knobs=False,
        )
    # Center Thales IESI Digital Standby Bezel + Glass
    _add_mfd_bezel_gd(
        bm_front, bm_front_gl, 0.0, -0.118, 0.064, 0.056, xf_f,
        mat_dark=2, mat_steel=3, mat_pip=5, z_off=0.0050,
        osb_per_side=0, bottom_softkeys=4, corner_knobs=True, dual_knobs=False,
    )
    # Standby Analog ASI & ALT Bezels + Glass
    for gid, gx, gy, gr in standby_gauges:
        _add_gauge_bezel_gd(bm_front, bm_front_gl, gx, gy, gr, gid, xf_f, mat_dark=2, mat_steel=3, z_off=0.0050)

    # Helionix Reconfiguration / Brightness / Chrono rotary knobs on lower flanks
    for rx in (-0.310, -0.220, 0.220, 0.310):
        _add_rotary_static(bm_front, (rx, -0.118, 0.0055), 0.0095, 0.2, True, False, xf_f, 2, 3, 5)

    # Top mAnn annunciator frame
    abw, abh, aby = 0.720, 0.024, 0.140
    _add_rbox_gd(bm_front, abw + 0.008, 0.003, 0.006, 0.0005, pos_gd=(0.0, aby + abh * 0.5 + 0.002, 0.0072), mat_idx=2, xf_parent=xf_f)
    _add_rbox_gd(bm_front, abw + 0.008, 0.003, 0.006, 0.0005, pos_gd=(0.0, aby - abh * 0.5 - 0.002, 0.0072), mat_idx=2, xf_parent=xf_f)

    # Low-profile padded glare shield (clears -4 deg forward windscreen sightline cleanly!)
    gs_w, gs_d, gs_y = 0.84, 0.17, 0.34 * 0.5 + 0.018
    xf_gs = xf_f @ gd_yxz_to_bl_mat4((0.0, gs_y, -0.024))
    _add_rbox_gd(bm_front, 0.82, 0.022, gs_d, 0.010, pos_gd=(0.0, 0.0, 0.0), rot_gd=(0.06, 0.0, 0.0), mat_idx=4, xf_parent=xf_gs)
    _add_cyl_gd(bm_front, 0.010, 0.010, gs_w - 0.03, 14, pos_gd=(0.0, -0.003, gs_d * 0.46), rot_gd=(0.0, 0.0, math.pi * 0.5), mat_idx=4, xf_parent=xf_gs)
    for vx in (-0.25, 0.25):
        _add_rbox_gd(bm_front, 0.12, 0.004, 0.024, 0.001, pos_gd=(vx, 0.012, -0.02), mat_idx=2, xf_parent=xf_gs)
    for tag, sx in (("L", -0.25), ("R", 0.25)):
        xf_lg = xf_gs @ gd_yxz_to_bl_mat4((sx, -0.016, gs_d * 0.36))
        _add_cyl_gd(bm_front, 0.008, 0.010, 0.022, 12, rot_gd=(0.55, 0, 0), mat_idx=2, xf_parent=xf_lg)
        bm_al = bmesh.new()
        _add_sphere_gd(bm_al, 0.0056, 8, 6, mat_idx=0)
        pos_al = xf_lg @ gd_vec_to_bl((0.0, -0.005, -0.007))
        _add_mesh_obj(f"H135_Lamp_Panel_{tag}", bm_al, mat=mat_btn_a, parent=ck, loc=tuple(pos_al))

    for nm, px_c, m_cap in (("H135_Lamp_Warn", -0.24, mat_red), ("H135_Lamp_Caut", -0.19, mat_btn_a)):
        _add_rbox_gd(bm_front, 0.028, 0.018, 0.014, 0.002, pos_gd=(px_c, 0.002, gs_d * 0.44), mat_idx=2, xf_parent=xf_gs)
        bm_lc = bmesh.new()
        _add_rbox_gd(bm_lc, 0.022, 0.013, 0.006, 0.001, mat_idx=0)
        xf_lc = xf_gs @ gd_yxz_to_bl_mat4((px_c, 0.002, gs_d * 0.44 + 0.007))
        _add_mesh_obj(nm, bm_lc, mat=m_cap, parent=ck, loc=tuple(xf_lc.translation), rot=tuple(xf_lc.to_euler('XYZ')))

    xf_comp = xf_gs @ gd_yxz_to_bl_mat4((0.02, 0.024, 0.02))
    _add_cyl_gd(bm_front, 0.020, 0.022, 0.028, 14, pos_gd=(0, -0.006, 0), mat_idx=2, xf_parent=xf_comp)
    _add_sphere_gd(bm_front, 0.016, 12, 8, pos_gd=(0, 0.006, 0), mat_idx=2, xf_parent=xf_comp)
    xf_pl = xf_gs @ gd_yxz_to_bl_mat4((0.22, 0.014, 0.03), (-0.32, 0, 0))
    _add_faceplate_with_cutouts(bm_front, 0.16, 0.036, "placard_lim", thickness=0.003, mat_idx=0, xf_parent=xf_pl)

    front_obj = _add_mesh_obj(
        "H135_FrontDashboard", bm_front,
        mat=[mat_panels, mat_interior, mat_dark, mat_steel, mat_leather, mat_white, mat_yellow, mat_red, mat_btn_a],
        parent=ck,
    )
    _add_mesh_obj("H135_GaugeGlass_Front", bm_front_gl, mat=mat_gglass, parent=ck)
    interior_uv_jobs.append((front_obj, 1, "trim"))
    panel_objs.append(front_obj)

    # =========================================================================
    # 3. CENTER PEDESTAL (APMS 4-AXIS AUTOPILOT, FUEL/APU/HYD, DUAL FADEC)
    # =========================================================================
    xf_ped = anchor_xfs["Pedestal"]
    bm_ped = bmesh.new()
    bm_ped_gl = bmesh.new()
    ped_rects = [
        (0.000,  0.178, 0.178, 0.072),   # APMS 4-axis autopilot screen
        (0.036, -0.155, 0.014, 0.068),   # mcondL gated slot
        (0.084, -0.155, 0.014, 0.068),   # mcondR gated slot
    ]
    ped_subplates = [
        (-0.110,  0.238, 0.220, 0.125, 0.0050),   # APMS 4-axis autopilot
        (-0.110,  0.105, 0.220, 0.175, 0.0048),   # Fuel / APU / Hydraulics
        (-0.110, -0.078, 0.220, 0.162, 0.0050),   # Engine Start & Dual FADEC
    ]
    _add_stepped_faceplate_with_cutouts(
        bm_ped, 0.24, 0.50, "pedestal", ped_subplates,
        rects=ped_rects, thickness=0.003,
        mat_panel=0, mat_bevel=2, mat_steel=3, xf_parent=xf_ped,
    )
    _add_rbox_gd(bm_ped, 0.248, 0.525, 0.25, 0.014, pos_gd=(0.0, 0.0, -0.130), mat_idx=1, xf_parent=xf_ped)

    # APMS 4-Axis Autopilot Bezel + Tactile Keys + Knobs + Glass
    _add_mfd_bezel_gd(
        bm_ped, bm_ped_gl, 0.0, 0.178, 0.178, 0.072, xf_ped,
        mat_dark=2, mat_steel=3, mat_pip=5, z_off=0.0050,
        osb_per_side=0, bottom_softkeys=6, corner_knobs=True, dual_knobs=False,
    )

    # Interactive Pedestal Switches: Fuel / APU / Hydraulics / Start / Abort
    # (msvc, mpL, guarded mfcL, guarded mfcR, mapuS, mapuX, rotary msel, mhyd, mstart, mabort)
    ped_sw_specs = [
        ("msvc",   -0.078,  0.060, False, 0.80, mat_white),
        ("mpL",    -0.026,  0.060, False, 0.80, mat_white),
        ("mfcL",    0.026,  0.060, True,  0.80, mat_red),
        ("mfcR",    0.078,  0.060, True,  0.80, mat_red),
        ("mapuS",  -0.080, -0.024, False, 0.80, mat_yellow),
        ("mapuX",  -0.028, -0.024, False, 0.80, mat_red),
        ("mhyd",    0.080, -0.024, False, 0.80, mat_yellow),
        ("mstart", -0.078, -0.155, False, 0.82, mat_btn_g),
        ("mabort", -0.026, -0.155, False, 0.82, mat_red),
    ]
    for cid, sx, sy, grd, sc, tmat in ped_sw_specs:
        _add_toggle_hardware(bm_ped, (sx, sy, 0.0055), sc, grd, xf_ped, 2, 3, 6, 7, include_lever_static=False)
        sw_obj = _create_toggle_lever_obj(f"H135_Sw_{cid}", (sx, sy, 0.0055), sc, tmat, anchors["Pedestal"], mat_steel)
        m_loc = xf_ped @ Matrix.Translation(sw_obj.location) @ sw_obj.rotation_euler.to_matrix().to_4x4()
        sw_obj.parent = ck
        sw_obj.location = m_loc.translation
        sw_obj.rotation_euler = m_loc.to_euler('XYZ')
        if grd:
            gd_obj = _create_guard_obj(f"H135_Guard_{cid}", (sx, sy, 0.0055), sc, mat_red, anchors["Pedestal"])
            mg = xf_ped @ Matrix.Translation(gd_obj.location) @ gd_obj.rotation_euler.to_matrix().to_4x4()
            gd_obj.parent = ck
            gd_obj.location = mg.translation
            gd_obj.rotation_euler = mg.to_euler('XYZ')

    # Animated Start Selector Rotary Knob (msel: ENG 1 / ENG 2) at Pedestal (+0.028, -0.024)
    kn_msel = _create_rotary_knob_obj("H135_Knob_msel", (0.028, -0.024, 0.0055), 0.012, anchors["Pedestal"], mat_dark, mat_steel, mat_white)
    m_kn = xf_ped @ Matrix.Translation(kn_msel.location) @ kn_msel.rotation_euler.to_matrix().to_4x4()
    kn_msel.parent = ck
    kn_msel.location = m_kn.translation
    kn_msel.rotation_euler = m_kn.to_euler('XYZ')

    ped_obj = _add_mesh_obj(
        "H135_CenterPedestal", bm_ped,
        mat=[mat_panels, mat_interior, mat_dark, mat_steel, mat_leather, mat_white, mat_yellow, mat_red],
        parent=ck,
    )
    _add_mesh_obj("H135_GaugeGlass_Ped", bm_ped_gl, mat=mat_gglass, parent=ck)
    interior_uv_jobs.append((ped_obj, 1, "trim"))
    panel_objs.append(ped_obj)

    # Dual Animated FADEC Condition Levers (mcondL, mcondR: OFF / IDLE / FLIGHT)
    for tag, lx in (("L", 0.036), ("R", 0.084)):
        bm_cl = bmesh.new()
        _add_cyl_gd(bm_cl, 0.0044, 0.0048, 0.046, 10, pos_gd=(0.0, 0.0, 0.023), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=0)
        _add_rbox_gd(bm_cl, 0.020, 0.018, 0.022, 0.005, pos_gd=(0.0, 0.0, 0.050), mat_idx=1)
        _add_rbox_gd(bm_cl, 0.015, 0.004, 0.004, 0.0, pos_gd=(0.0, 0.0, 0.061), mat_idx=2)
        xf_cl = xf_ped @ gd_yxz_to_bl_mat4((lx, -0.155, 0.0055))
        _add_mesh_obj(f"H135_CondLever_{tag}", bm_cl, mat=[mat_steel, mat_yellow, mat_white], parent=ck, loc=tuple(xf_cl.translation), rot=tuple(xf_cl.to_euler('XYZ')))

    # =========================================================================
    # 4. TILTED OVERHEAD CONSOLE (+0.85 rad toward cam_seat): ELEC, LIGHTS, ROTOR BRAKE
    # =========================================================================
    xf_oh = anchor_xfs["Overhead"]
    bm_oh = bmesh.new()
    oh_subplates = [
        (-0.228, 0.080, 0.362, 0.160, 0.0050),   # Electrical & Lighting switchbank + CBs
        ( 0.140, 0.080, 0.088, 0.160, 0.0055),   # Rotor Brake quadrant
    ]
    _add_stepped_faceplate_with_cutouts(
        bm_oh, 0.48, 0.18, "overhead", oh_subplates,
        rects=[(0.184, -0.010, 0.016, 0.086)], thickness=0.003,
        mat_panel=0, mat_bevel=2, mat_steel=3, xf_parent=xf_oh,
    )
    _add_rbox_gd(bm_oh, 0.502, 0.202, 0.032, 0.008, pos_gd=(0.0, 0.0, -0.018), mat_idx=1, xf_parent=xf_oh)
    _add_azs_grid_static(bm_oh, -0.045, 0.048, 6, 1, 0.052, 0.032, xf_oh, 3, 5, 2, z_off=0.0050)

    oh_sw_specs = [
        ("batt",    -0.195, -0.024, 0.84, mat_yellow),
        ("mgenL",   -0.145, -0.024, 0.84, mat_yellow),
        ("mgenR",   -0.095, -0.024, 0.84, mat_yellow),
        ("mbeacon", -0.045, -0.024, 0.84, mat_red),
        ("nav",      0.005, -0.024, 0.84, mat_white),
        ("ldg",      0.055, -0.024, 0.84, mat_white),
        ("dome",     0.105, -0.024, 0.84, mat_white),
    ]
    for cid, sx, sy, sc, tmat in oh_sw_specs:
        _add_toggle_hardware(bm_oh, (sx, sy, 0.0055), sc, False, xf_oh, 2, 3, 6, 7, include_lever_static=False)
        sw_obj = _create_toggle_lever_obj(f"H135_Sw_{cid}", (sx, sy, 0.0055), sc, tmat, anchors["Overhead"], mat_steel)
        m_loc = xf_oh @ Matrix.Translation(sw_obj.location) @ sw_obj.rotation_euler.to_matrix().to_4x4()
        sw_obj.parent = ck
        sw_obj.location = m_loc.translation
        sw_obj.rotation_euler = m_loc.to_euler('XYZ')

    # Overhead Dome Fixture & Lens
    xf_df = gd_yxz_to_bl_mat4((0.0, 0.82, 0.06))
    _add_cyl_gd(bm_oh, 0.038, 0.044, 0.024, 16, mat_idx=2, xf_parent=xf_df)
    _add_torus_gd(bm_oh, 0.036, 0.003, 16, 6, pos_gd=(0, -0.012, 0), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=3, xf_parent=xf_df)

    oh_obj = _add_mesh_obj(
        "H135_OverheadConsole", bm_oh,
        mat=[mat_panels, mat_interior, mat_dark, mat_steel, mat_leather, mat_white, mat_yellow, mat_red],
        parent=ck,
    )
    interior_uv_jobs.append((oh_obj, 1, "trim"))
    panel_objs.append(oh_obj)

    bm_dl = bmesh.new()
    _add_sphere_gd(bm_dl, 0.028, 14, 8, pos_gd=(0.0, -0.012, 0.0), mat_idx=0)
    _add_mesh_obj("H135_DomeLens", bm_dl, mat=mat_btn_a, parent=ck, loc=tuple(gd_vec_to_bl((0.0, 0.82, 0.06))))

    # Animated H135_RotorBrakeLever on Overhead at (+0.184, -0.010, 0.0065)
    bm_rb = bmesh.new()
    _add_cyl_gd(bm_rb, 0.0048, 0.0052, 0.054, 10, pos_gd=(0.0, 0.0, 0.026), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=0)
    _add_rbox_gd(bm_rb, 0.022, 0.036, 0.018, 0.005, pos_gd=(0.0, 0.0, 0.056), mat_idx=1)
    xf_rb = xf_oh @ gd_yxz_to_bl_mat4((0.184, -0.010, 0.0065))
    _add_mesh_obj("H135_RotorBrakeLever", bm_rb, mat=[mat_steel, mat_red], parent=ck, loc=tuple(xf_rb.translation), rot=tuple(xf_rb.to_euler('XYZ')))

    for tag, vx in (("L", -0.27), ("R", 0.27)):
        bm_vis = bmesh.new()
        _add_rbox_gd(bm_vis, 0.28, 0.068, 0.004, 0.001, mat_idx=0)
        _add_mesh_obj(f"H135_SunVisor_{tag}", bm_vis, mat=mat_visor, parent=ck, loc=tuple(gd_vec_to_bl((vx, 0.72, -0.44))), rot=tuple(gd_yxz_to_bl_rot(0.95, 0.0, 0.0)))

    # =========================================================================
    # 5. FLIGHT CONTROLS (PILOT CYCLIC, COLLECTIVE + TWIST GRIP, PEDALS)
    # =========================================================================
    bm_cyc = bmesh.new()
    _add_cyl_gd(bm_cyc, 0.032, 0.052, 0.08, 14, pos_gd=(0.0, 0.04, 0.0), mat_idx=0)
    _add_torus_gd(bm_cyc, 0.052, 0.004, 16, 6, pos_gd=(0.0, 0.005, 0.0), mat_idx=1)
    _add_tube_gd(bm_cyc, [(0.0, 0.04, 0.0), (0.0, 0.22, -0.04), (0.0, 0.36, 0.02)], 0.016, 10, mat_idx=2)
    _add_rbox_gd(bm_cyc, 0.042, 0.115, 0.048, 0.014, pos_gd=(0.0, 0.42, 0.03), mat_idx=2)
    _add_cyl_gd(bm_cyc, 0.010, 0.012, 0.016, 10, pos_gd=(0.0, 0.468, 0.048), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=2)
    _add_sphere_gd(bm_cyc, 0.0070, 8, 6, pos_gd=(0.015, 0.456, 0.046), mat_idx=3)
    _add_sphere_gd(bm_cyc, 0.0058, 8, 6, pos_gd=(-0.014, 0.452, 0.044), mat_idx=4)
    _add_mesh_obj("H135_CyclicPivot", bm_cyc, mat=[mat_leather, mat_steel, mat_dark, mat_red, mat_yellow], parent=ck, loc=tuple(gd_vec_to_bl((0.32, -0.60, -0.24))))

    col_loc_bl = tuple(gd_vec_to_bl((0.155, -0.44, 0.04)))
    bm_col = bmesh.new()
    _add_cyl_gd(bm_col, 0.026, 0.042, 0.06, 12, pos_gd=(0.0, -0.02, -0.02), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=0)
    _add_cyl_gd(bm_col, 0.014, 0.017, 0.42, 12, pos_gd=(0.0, 0.0, -0.21), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=1)
    _add_cyl_gd(bm_col, 0.022, 0.022, 0.018, 14, pos_gd=(0.0, 0.0, -0.37), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=2)
    col_obj = _add_mesh_obj("H135_CollectivePivot", bm_col, mat=[mat_leather, mat_dark, mat_steel], parent=ck, loc=col_loc_bl)

    bm_tw = bmesh.new()
    _add_cyl_gd(bm_tw, 0.022, 0.022, 0.12, 14, rot_gd=(math.pi * 0.5, 0, 0), mat_idx=0)
    for k in range(4):
        _add_torus_gd(bm_tw, 0.023, 0.0022, 14, 5, pos_gd=(0, 0, -0.042 + k * 0.028), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=1)
    _add_rbox_gd(bm_tw, 0.056, 0.044, 0.062, 0.009, pos_gd=(0.0, 0.020, -0.080), mat_idx=1)
    _add_cyl_gd(bm_tw, 0.005, 0.005, 0.014, 8, pos_gd=(0.015, 0.042, -0.078), mat_idx=2)
    _add_sphere_gd(bm_tw, 0.006, 8, 6, pos_gd=(-0.014, 0.042, -0.080), mat_idx=3)
    _add_mesh_obj("H135_TwistGripPivot", bm_tw, mat=[mat_leather, mat_dark, mat_steel, mat_red], parent=col_obj, loc=tuple(gd_vec_to_bl((0.0, 0.0, -0.44))))

    for tag, px in (("L", 0.23), ("R", 0.41)):
        bm_pedl = bmesh.new()
        _add_rbox_gd(bm_pedl, 0.078, 0.115, 0.020, 0.006, mat_idx=0)
        for tk in range(4):
            _add_rbox_gd(bm_pedl, 0.064, 0.010, 0.005, 0.0, pos_gd=(0, -0.036 + tk * 0.024, 0.011), mat_idx=1)
        _add_cyl_gd(bm_pedl, 0.009, 0.009, 0.12, 8, pos_gd=(0, -0.06, 0.02), mat_idx=1)
        _add_mesh_obj(f"H135_Pedal_{tag}", bm_pedl, mat=[mat_dark, mat_steel], parent=ck, loc=tuple(gd_vec_to_bl((px, -0.45, -0.64))), rot=tuple(gd_yxz_to_bl_rot(-0.48, 0.0, 0.0)))

    # =========================================================================
    # 6. HEMS CABIN: PILOT/CREW CHAIRS, MEDIC CHAIR, MEDICAL RACK, CLAMSHELL PARTITION
    #    (ZERO "seat" or "bulkhead" substrings in any node name!)
    # =========================================================================
    # 2 Front Pilot Chairs (headrests kept <= ck y=+0.28 so lateral -90 deg sightline clears!)
    for tag, sx in (("Pilot", 0.32), ("Copilot", -0.32)):
        bm_ch = bmesh.new()
        _add_hems_chair(bm_ch, (0.0, 0.0, 0.0), 0.0, 0.42, True, mat_leather=0, mat_dark=1, mat_steel=2)
        _add_mesh_obj(f"H135_Chair_{tag}", bm_ch, mat=[mat_leather, mat_dark, mat_steel], parent=ck, loc=tuple(gd_vec_to_bl((sx, -0.60, 0.02))))

    # 1 Port Rear-Facing HEMS Medic Chair (ck z = +0.84 -> y_bl = +0.71)
    bm_med_ch = bmesh.new()
    _add_hems_chair(bm_med_ch, (0.0, 0.0, 0.0), math.pi, 0.38, True, mat_leather=0, mat_dark=1, mat_steel=2)
    _add_mesh_obj("H135_Chair_Medic", bm_med_ch, mat=[mat_leather, mat_dark, mat_steel], parent=ck, loc=tuple(gd_vec_to_bl((-0.34, -0.60, 0.84))))

    # Starboard HEMS Medical Rack (H135_MedRack: cabinet + twin oxygen bottles + brass valves + vitals monitor + first aid)
    bm_mr = bmesh.new()
    _add_rbox_gd(bm_mr, 0.28, 0.80, 0.62, 0.018, pos_gd=(0.0, 0.40, 0.0), mat_idx=0)
    for oz in (-0.14, 0.14):
        _add_cyl_gd(bm_mr, 0.054, 0.054, 0.56, 14, pos_gd=(-0.10, 0.34, oz), mat_idx=1)
        _add_cyl_gd(bm_mr, 0.018, 0.022, 0.06, 10, pos_gd=(-0.10, 0.65, oz), mat_idx=2)
    _add_rbox_gd(bm_mr, 0.022, 0.20, 0.28, 0.004, pos_gd=(-0.145, 0.60, 0.0), mat_idx=3)
    _add_rbox_gd(bm_mr, 0.010, 0.16, 0.24, 0.002, pos_gd=(-0.156, 0.60, 0.0), mat_idx=4)
    _add_rbox_gd(bm_mr, 0.14, 0.18, 0.10, 0.012, pos_gd=(-0.150, 0.22, 0.0), mat_idx=5)
    mr_obj = _add_mesh_obj(
        "H135_MedRack", bm_mr,
        mat=[mat_interior, mat_oxy, mat_yellow, mat_dark, mat_btn_g, mat_red],
        parent=ck, loc=tuple(gd_vec_to_bl((0.44, -0.60, 0.94))),
    )
    interior_uv_jobs.append((mr_obj, 0, "trim"))

    # 3 Forward-Facing Rear HEMS Crew Chairs (ck z = +1.96 -> y_bl = -0.41)
    for tag, sx in (("Rear_L", -0.36), ("Rear_C", 0.0), ("Rear_R", 0.36)):
        bm_ch = bmesh.new()
        _add_hems_chair(bm_ch, (0.0, 0.0, 0.0), 0.0, 0.33, True, mat_leather=0, mat_dark=1, mat_steel=2)
        _add_mesh_obj(f"H135_Chair_{tag}", bm_ch, mat=[mat_leather, mat_dark, mat_steel], parent=ck, loc=tuple(gd_vec_to_bl((sx, -0.60, 1.96))))

    # Sealed Aft Clamshell Partition (H135_Partition at ck z = +2.42 -> y_bl = -0.87)
    bm_part = bmesh.new()
    _add_rbox_gd(bm_part, 1.16, 0.72, 0.08, 0.018, pos_gd=(0.0, -0.26, 2.42), mat_idx=0)
    _add_rbox_gd(bm_part, 1.10, 0.62, 0.08, 0.018, pos_gd=(0.0,  0.38, 2.42), mat_idx=1)
    _add_rbox_gd(bm_part, 0.88, 0.22, 0.08, 0.018, pos_gd=(0.0,  0.76, 2.41), mat_idx=1)
    # Clamshell center door seam + red emergency egress handle + Halon extinguisher + headset + placard
    _add_rbox_gd(bm_part, 0.014, 1.08, 0.018, 0.002, pos_gd=(0.0, 0.22, 2.375), mat_idx=2)
    _add_rbox_gd(bm_part, 0.044, 0.14, 0.032, 0.008, pos_gd=(0.06, 0.26, 2.36), mat_idx=3)
    _add_cyl_gd(bm_part, 0.044, 0.044, 0.26, 14, pos_gd=(-0.42, 0.16, 2.35), mat_idx=3)
    _add_cyl_gd(bm_part, 0.016, 0.022, 0.04, 10, pos_gd=(-0.42, 0.30, 2.35), mat_idx=4)
    _add_torus_gd(bm_part, 0.065, 0.010, 16, 6, pos_gd=(0.40, 0.28, 2.36), mat_idx=2)
    xf_pr = gd_yxz_to_bl_mat4((0.0, 0.56, 2.36), (0.0, math.pi, 0.0))
    _add_faceplate_with_cutouts(bm_part, 0.26, 0.048, "placard_rear", thickness=0.004, mat_idx=5, xf_parent=xf_pr)

    part_obj = _add_mesh_obj(
        "H135_Partition", bm_part,
        mat=[mat_interior, mat_interior, mat_dark, mat_red, mat_steel, mat_panels],
        parent=ck,
    )
    interior_uv_jobs.extend([(part_obj, 0, "trim"), (part_obj, 1, "liner")])
    panel_objs.append(part_obj)

    W_mod = __import__("heli_weathered_tex")
    for obj, mat_idx, reg_key in interior_uv_jobs:
        r = interior_regions[reg_key]
        W_mod.pack_islands_into_rect(obj, r[0], r[1], r[2], r[3], angle_limit_deg=66.0, island_margin=0.012, face_filter=lambda f, mi=mat_idx: f.material_index == mi)

    return {
        "ck": ck,
        "panel_objs": panel_objs,
    }
