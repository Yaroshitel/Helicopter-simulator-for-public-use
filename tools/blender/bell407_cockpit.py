"""Builds the Bell 407GXi Garmin G1000H NXi glass cockpit & Executive VIP Club Cabin in Blender 4.2 LTS.

Features:
  - B407_PilotCockpit root at CK_ORIGIN_BL = (0.0, 1.25, 1.29) matching Godot cam_seat offset
  - Stepped CDT faceplate dashboard (Front 0.76x0.36m) with dual 10.4" GDU 1050H bezels,
    softkeys, dual-concentric knobs, center ESI-500 digital standby + analog ASI/ALT + top mAnn
  - Sloped Center Pedestal (0.21x0.44m) with GTC 570H touchscreen, GMA 350H audio, GTX 345R XPDR,
    and FADEC/Fuel switchbank (msvc, guarded mfcL, mstart, 3-pos B407_CondLever)
  - Lower Front switchbar with B407_RotorBrakeLever + 7 toggles (batt, mgenL, mhyd, mbeacon, nav, ldg, dome)
    all positioned for unobstructed ray-picking from cam_seat()
  - Dual conventional curved cyclics (B407_CyclicPivot), collective (B407_CollectivePivot),
    twist grip (B407_TwistGripPivot), pedals (B407_Pedal_L/R)
  - Executive VIP Club Cabin (2 front chairs, 2 rear-facing club chairs, refreshment console,
    3 rear forward-facing chairs, cabin rib arches, aft transmission B407_Partition)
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
    "front":        (16,   16,  1296, 622),
    "pedestal":     (1328, 16,  1748, 896),
    "placard_lim":  (16,   650, 480,  770),
    "placard_rear": (16,   790, 480,  910),
    "swatches":     (1768, 16,  2032, 1008),
}


def get_panel_uv_rect(name: str) -> tuple[float, float, float, float]:
    return CC.get_panel_uv_rect_from_px(PANEL_RECTS_PX, PANEL_ATLAS_W, PANEL_ATLAS_H, name)


CK_ORIGIN_BL = Vector((0.0, 1.25, 1.29))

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


def _add_vip_chair(
    bm: bmesh.types.BMesh,
    pos_gd: tuple[float, float, float],
    yaw_gd: float,
    width: float,
    has_headrest: bool,
    mat_leather: int,
    mat_dark: int,
    mat_steel: int,
) -> None:
    """Adds an executive leather chair (named Chair, never 'seat') in ck-relative Godot coords."""
    xf = gd_yxz_to_bl_mat4(pos_gd, (0.0, yaw_gd, 0.0))
    # Pedestal base & rails
    _add_rbox_gd(bm, width * 0.72, 0.08, 0.34, 0.012, pos_gd=(0.0, 0.04, 0.0), mat_idx=mat_dark, xf_parent=xf)
    for sx in (-width * 0.30, width * 0.30):
        _add_cyl_gd(bm, 0.011, 0.011, 0.38, 8, pos_gd=(sx, 0.015, 0.0), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=mat_steel, xf_parent=xf)
    # Contoured lower cushion + side bolsters
    _add_rbox_gd(bm, width, 0.095, 0.42, 0.025, pos_gd=(0.0, 0.125, -0.02), mat_idx=mat_leather, xf_parent=xf)
    for sx in (-width * 0.44, width * 0.44):
        _add_rbox_gd(bm, 0.055, 0.075, 0.38, 0.018, pos_gd=(sx, 0.16, -0.02), mat_idx=mat_leather, xf_parent=xf)
    # Reclined backrest + lumbar bolster
    xf_bk = xf @ gd_yxz_to_bl_mat4((0.0, 0.34, 0.19), (0.14, 0.0, 0.0))
    _add_rbox_gd(bm, width * 0.94, 0.46, 0.085, 0.024, pos_gd=(0.0, 0.0, 0.0), mat_idx=mat_leather, xf_parent=xf_bk)
    _add_rbox_gd(bm, width * 0.76, 0.36, 0.030, 0.012, pos_gd=(0.0, -0.02, -0.036), mat_idx=mat_leather, xf_parent=xf_bk)
    if has_headrest:
        _add_rbox_gd(bm, width * 0.52, 0.13, 0.075, 0.020, pos_gd=(0.0, 0.28, -0.01), mat_idx=mat_leather, xf_parent=xf_bk)
        for sx in (-0.06, 0.06):
            _add_cyl_gd(bm, 0.008, 0.008, 0.08, 8, pos_gd=(sx, 0.22, -0.01), mat_idx=mat_steel, xf_parent=xf_bk)
    # Fold-down executive armrests
    for sx in (-width * 0.50, width * 0.50):
        _add_rbox_gd(bm, 0.042, 0.040, 0.28, 0.012, pos_gd=(sx, 0.26, 0.06), mat_idx=mat_leather, xf_parent=xf)


def build_bell407_cockpit(mats: dict, interior_regions: dict) -> dict:
    """Builds B407_PilotCockpit, stepped G1000H NXi dashboard, pedestal, controls, and VIP cabin."""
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
    mat_gglass = mats["gauge_glass"]
    mat_visor = mats["visor_smoke"]

    ck = H.make_empty("B407_PilotCockpit", loc=tuple(CK_ORIGIN_BL))

    # Anchors in ck-relative Godot coordinates (+X stbd, +Y up, -Z fwd)
    anchors_spec = {
        "Front":    ((0.0, 0.20, -0.74), (-0.22, 0.0, 0.0)),
        "Pedestal": ((0.0, -0.08, -0.45), (-0.98, 0.0, 0.0)),
    }
    anchors = {}
    anchor_xfs = {}
    for k, (pos_ck, rot_gd) in anchors_spec.items():
        xf = gd_yxz_to_bl_mat4(pos_ck, rot_gd)
        rot_bl = gd_yxz_to_bl_rot(*rot_gd)
        anchors[k] = H.make_empty(f"B407_PanelAnchor_{k}", loc=tuple(gd_vec_to_bl(pos_ck)), rot=tuple(rot_bl), parent=ck)
        anchor_xfs[k] = xf

    panel_objs = []
    interior_uv_jobs = []

    # =========================================================================
    # 1. COCKPIT TUB, FOOTWELL CLOSURE, CARPET FLOOR & LUXURY TRIM
    # =========================================================================
    bm_tub = bmesh.new()
    # Carpeted cabin floor extending from pedal/heel area (ck z=-0.81) to aft partition (ck z=+2.15),
    # leaving port/starboard forward chin window wells (z < -0.81, |x| > 0.11) unobstructed!
    # In ck-relative coords, cabin floor surface is at y = -0.61 (y_bl_z = 1.29 - 0.61 = 0.68m)
    _add_rbox_gd(bm_tub, 1.12, 0.036, 2.96, 0.008, pos_gd=(0.0, -0.62, 0.67), mat_idx=0)
    # Center pedestal forward support column (between L/R chin windows) + slim upper under-dash valance
    _add_rbox_gd(bm_tub, 0.21, 0.60, 0.14, 0.012, pos_gd=(0.0, -0.32, -0.92), mat_idx=1)
    _add_rbox_gd(bm_tub, 0.94, 0.16, 0.06, 0.010, pos_gd=(0.0, -0.02, -0.88), mat_idx=1)
    # Pilot/copilot rubber heel pads on floor
    for hx in (-0.30, 0.30):
        _add_rbox_gd(bm_tub, 0.28, 0.012, 0.40, 0.004, pos_gd=(hx, -0.598, -0.56), mat_idx=2)
    # Lower side sill trim & armrests
    for sd in (-1.0, 1.0):
        _add_rbox_gd(bm_tub, 0.050, 0.16, 2.70, 0.014, pos_gd=(sd * 0.59, -0.50, 0.55), mat_idx=1)
        _add_rbox_gd(bm_tub, 0.055, 0.042, 0.46, 0.014, pos_gd=(sd * 0.55, -0.14, 0.02), mat_idx=3)
    # Cabin rib arches (at ck z = +0.59 and +1.47 -> y_bl = +0.66 and -0.22)
    for rz in (0.59, 1.47):
        _add_tube_gd(bm_tub, [(-0.61, -0.56, rz), (-0.64, 0.15, rz), (-0.42, 0.98, rz), (0.0, 1.06, rz), (0.42, 0.98, rz), (0.64, 0.15, rz), (0.61, -0.56, rz)], 0.024, 8, mat_idx=1)
    # Copilot static cyclic & pedals (starboard pilot controls are animated separately)
    _add_cyl_gd(bm_tub, 0.036, 0.050, 0.07, 12, pos_gd=(-0.30, -0.58, -0.24), mat_idx=3)
    _add_tube_gd(bm_tub, [(-0.30, -0.56, -0.24), (-0.30, -0.34, -0.27), (-0.30, -0.16, -0.20)], 0.015, 8, mat_idx=2)
    _add_rbox_gd(bm_tub, 0.038, 0.11, 0.044, 0.012, pos_gd=(-0.30, -0.10, -0.20), mat_idx=2)
    for px in (-0.39, -0.21):
        _add_rbox_gd(bm_tub, 0.072, 0.11, 0.018, 0.005, pos_gd=(px, -0.44, -0.64), rot_gd=(-0.48, 0, 0), mat_idx=2)
    # Eyeball air vents under dash
    for vx in (-0.32, 0.32):
        _add_cyl_gd(bm_tub, 0.024, 0.026, 0.022, 14, pos_gd=(vx, -0.02, -0.80), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=2)

    tub_obj = _add_mesh_obj("B407_CockpitTub", bm_tub, mat=[mat_interior, mat_interior, mat_dark, mat_leather], parent=ck)
    interior_uv_jobs.extend([(tub_obj, 0, "carpet"), (tub_obj, 1, "trim")])

    # =========================================================================
    # 2. FRONT DASHBOARD: GARMIN G1000H NXi DUAL 10.4" GDU 1050H + ESI-500 + STANDBY
    # =========================================================================
    # Front dimensions: 0.76m x 0.36m
    standby_gauges = [
        ("asi", -0.038, -0.020, 0.0265),
        ("alt",  0.038, -0.020, 0.0265),
    ]
    front_circles = [(gx, gy, gr * 0.98) for _, gx, gy, gr in standby_gauges]
    front_rects = [
        (0.0,    0.152, 0.660, 0.024),   # top mAnn strip
        (-0.215, 0.014, 0.242, 0.184),   # Left GDU 1050H (mMfdL)
        ( 0.215, 0.014, 0.242, 0.184),   # Right GDU 1050H (mMfdR)
        ( 0.000, 0.078, 0.074, 0.064),   # Center ESI-500 digital standby (ai)
        (-0.300,-0.138, 0.014, 0.044),   # Rotor brake slot
    ]
    front_subplates = [
        (-0.340,  0.172, 0.680, 0.036, 0.0045),
        (-0.354,  0.126, 0.278, 0.226, 0.0055),
        (-0.072,  0.126, 0.144, 0.226, 0.0050),
        ( 0.076,  0.126, 0.278, 0.226, 0.0055),
        (-0.354, -0.104, 0.708, 0.068, 0.0045),
    ]

    bm_front = bmesh.new()
    bm_front_gl = bmesh.new()
    xf_f = anchor_xfs["Front"]
    # mat slots: 0=panels, 1=interior(trim), 2=dark, 3=steel, 4=leather, 5=white, 6=yellow, 7=red, 8=btn_amber
    _add_stepped_faceplate_with_cutouts(
        bm_front, 0.76, 0.36, "front", front_subplates,
        circles=front_circles, rects=front_rects, thickness=0.003,
        mat_panel=0, mat_bevel=2, mat_steel=3, xf_parent=xf_f,
    )
    # Main instrument housing backing
    _add_rbox_gd(bm_front, 0.796, 0.396, 0.155, 0.018, pos_gd=(0.0, 0.0, -0.082), mat_idx=1, xf_parent=xf_f)

    # Dual 10.4" GDU 1050H machined bezels with 10 bottom softkeys + dual-concentric knobs + glass
    for mx in (-0.215, 0.215):
        _add_mfd_bezel_gd(
            bm_front, bm_front_gl, mx, 0.014, 0.242, 0.184, xf_f,
            mat_dark=2, mat_steel=3, mat_pip=5, z_off=0.0055,
            osb_per_side=0, bottom_softkeys=10, corner_knobs=True, dual_knobs=True,
        )
    # Center ESI-500 digital standby bezel + glass
    _add_mfd_bezel_gd(
        bm_front, bm_front_gl, 0.0, 0.078, 0.074, 0.064, xf_f,
        mat_dark=2, mat_steel=3, mat_pip=5, z_off=0.0050,
        osb_per_side=0, bottom_softkeys=4, corner_knobs=True, dual_knobs=False,
    )
    # Standby analog ASI & ALT bezels + glass
    for gid, gx, gy, gr in standby_gauges:
        _add_gauge_bezel_gd(bm_front, bm_front_gl, gx, gy, gr, gid, xf_f, mat_dark=2, mat_steel=3, z_off=0.0050)

    # Top mAnn annunciator frame
    abw, abh, aby = 0.660, 0.024, 0.152
    _add_rbox_gd(bm_front, abw + 0.008, 0.003, 0.006, 0.0005, pos_gd=(0.0, aby + abh * 0.5 + 0.002, 0.0072), mat_idx=2, xf_parent=xf_f)
    _add_rbox_gd(bm_front, abw + 0.008, 0.003, 0.006, 0.0005, pos_gd=(0.0, aby - abh * 0.5 - 0.002, 0.0072), mat_idx=2, xf_parent=xf_f)

    # Lower Front switch hardware (batt, mgenL, mhyd, mbeacon, nav, ldg, dome) — unobstructed from cam_seat()!
    front_sw_specs = [
        ("batt",    -0.215, -0.138, 0.84, mat_yellow),
        ("mgenL",   -0.130, -0.138, 0.84, mat_yellow),
        ("mhyd",    -0.045, -0.138, 0.84, mat_yellow),
        ("mbeacon",  0.045, -0.138, 0.84, mat_red),
        ("nav",      0.130, -0.138, 0.84, mat_white),
        ("ldg",      0.215, -0.138, 0.84, mat_white),
        ("dome",     0.300, -0.138, 0.84, mat_white),
    ]
    for cid, sx, sy, sc, tmat in front_sw_specs:
        _add_toggle_hardware(bm_front, (sx, sy, 0.0055), sc, False, xf_f, 2, 3, 6, 7, include_lever_static=False)
        sw_obj = _create_toggle_lever_obj(f"B407_Sw_{cid}", (sx, sy, 0.0055), sc, tmat, anchors["Front"], mat_steel)
        m_loc = xf_f @ Matrix.Translation(sw_obj.location) @ sw_obj.rotation_euler.to_matrix().to_4x4()
        sw_obj.parent = ck
        sw_obj.location = m_loc.translation
        sw_obj.rotation_euler = m_loc.to_euler('XYZ')

    # Padded leather glare shield (sleek low-profile over top of panel so -4 deg forward windscreen cone is unobstructed)
    gs_w, gs_d, gs_y = 0.80, 0.175, 0.36 * 0.5 + 0.016
    xf_gs = xf_f @ gd_yxz_to_bl_mat4((0.0, gs_y, -0.020))
    _add_rbox_gd(bm_front, 0.78, 0.024, gs_d, 0.010, pos_gd=(0.0, 0.0, 0.0), rot_gd=(0.06, 0.0, 0.0), mat_idx=4, xf_parent=xf_gs)
    _add_cyl_gd(bm_front, 0.011, 0.011, gs_w - 0.03, 14, pos_gd=(0.0, -0.003, gs_d * 0.46), rot_gd=(0.0, 0.0, math.pi * 0.5), mat_idx=4, xf_parent=xf_gs)
    # Defrost vents on glare shield
    for vx in (-0.24, 0.24):
        _add_rbox_gd(bm_front, 0.12, 0.004, 0.024, 0.001, pos_gd=(vx, 0.014, -0.02), mat_idx=2, xf_parent=xf_gs)
    # Under-glare warm incandescent panel floodlamp cans
    for tag, sx in (("L", -0.24), ("R", 0.24)):
        xf_lg = xf_gs @ gd_yxz_to_bl_mat4((sx, -0.018, gs_d * 0.36))
        _add_cyl_gd(bm_front, 0.008, 0.010, 0.022, 12, rot_gd=(0.55, 0, 0), mat_idx=2, xf_parent=xf_lg)
        bm_al = bmesh.new()
        _add_sphere_gd(bm_al, 0.0058, 8, 6, mat_idx=0)
        pos_al = xf_lg @ gd_vec_to_bl((0.0, -0.005, -0.007))
        _add_mesh_obj(f"B407_Lamp_Panel_{tag}", bm_al, mat=mat_btn_a, parent=ck, loc=tuple(pos_al))

    # Master Warning / Caution pushbutton caps on glare shield lip
    for nm, px_c, m_cap in (("B407_Lamp_Warn", -0.24, mat_red), ("B407_Lamp_Caut", -0.19, mat_btn_a)):
        _add_rbox_gd(bm_front, 0.028, 0.018, 0.014, 0.002, pos_gd=(px_c, 0.002, gs_d * 0.44), mat_idx=2, xf_parent=xf_gs)
        bm_lc = bmesh.new()
        _add_rbox_gd(bm_lc, 0.022, 0.013, 0.006, 0.001, mat_idx=0)
        xf_lc = xf_gs @ gd_yxz_to_bl_mat4((px_c, 0.002, gs_d * 0.44 + 0.007))
        _add_mesh_obj(nm, bm_lc, mat=m_cap, parent=ck, loc=tuple(xf_lc.translation), rot=tuple(xf_lc.to_euler('XYZ')))

    # Standby magnetic compass on center glare shield + Bell 407GXi placard
    xf_comp = xf_gs @ gd_yxz_to_bl_mat4((0.02, 0.028, 0.02))
    _add_cyl_gd(bm_front, 0.022, 0.024, 0.032, 14, pos_gd=(0, -0.008, 0), mat_idx=2, xf_parent=xf_comp)
    _add_sphere_gd(bm_front, 0.018, 12, 8, pos_gd=(0, 0.006, 0), mat_idx=2, xf_parent=xf_comp)
    xf_pl = xf_gs @ gd_yxz_to_bl_mat4((0.21, 0.016, 0.03), (-0.32, 0, 0))
    _add_faceplate_with_cutouts(bm_front, 0.16, 0.038, "placard_lim", thickness=0.003, mat_idx=0, xf_parent=xf_pl)

    front_obj = _add_mesh_obj(
        "B407_FrontDashboard", bm_front,
        mat=[mat_panels, mat_interior, mat_dark, mat_steel, mat_leather, mat_white, mat_yellow, mat_red, mat_btn_a],
        parent=ck,
    )
    _add_mesh_obj("B407_GaugeGlass_Front", bm_front_gl, mat=mat_gglass, parent=ck)
    interior_uv_jobs.append((front_obj, 1, "trim"))
    panel_objs.append(front_obj)

    # Animated B407_RotorBrakeLever at Front (-0.300, -0.138, 0.0055)
    bm_rb = bmesh.new()
    _add_cyl_gd(bm_rb, 0.0044, 0.0048, 0.048, 10, pos_gd=(0.0, 0.0, 0.024), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=0)
    _add_rbox_gd(bm_rb, 0.026, 0.018, 0.014, 0.004, pos_gd=(0.0, 0.0, 0.050), mat_idx=1)
    xf_rb = xf_f @ gd_yxz_to_bl_mat4((-0.300, -0.138, 0.0055))
    _add_mesh_obj("B407_RotorBrakeLever", bm_rb, mat=[mat_steel, mat_red], parent=ck, loc=tuple(xf_rb.translation), rot=tuple(xf_rb.to_euler('XYZ')))

    # =========================================================================
    # 3. CENTER AVIONICS PEDESTAL (GTC 570H, GMA 350H, GTX 345R, FADEC SWITCHBANK)
    # =========================================================================
    xf_ped = anchor_xfs["Pedestal"]
    bm_ped = bmesh.new()
    bm_ped_gl = bmesh.new()
    ped_rects = [
        (0.0,  0.132, 0.146, 0.094),   # GTC 570H touchscreen
        (0.0,  0.032, 0.156, 0.046),   # GMA 350H audio
        (0.0, -0.036, 0.156, 0.046),   # GTX 345R XPDR
        (0.068, -0.145, 0.014, 0.060), # mcondL gated slot
    ]
    ped_subplates = [
        (-0.096,  0.208, 0.192, 0.278, 0.0050),  # Avionics stack
        (-0.096, -0.080, 0.192, 0.128, 0.0045),  # FADEC / Fuel / Start switchbank
    ]
    _add_stepped_faceplate_with_cutouts(
        bm_ped, 0.21, 0.44, "pedestal", ped_subplates,
        rects=ped_rects, thickness=0.003,
        mat_panel=0, mat_bevel=2, mat_steel=3, xf_parent=xf_ped,
    )
    # Pedestal housing box extending down to floor
    _add_rbox_gd(bm_ped, 0.218, 0.465, 0.24, 0.014, pos_gd=(0.0, 0.0, -0.125), mat_idx=1, xf_parent=xf_ped)
    # GTC 570H bezel + dual rotary knobs + glass
    _add_mfd_bezel_gd(
        bm_ped, bm_ped_gl, 0.0, 0.132, 0.146, 0.094, xf_ped,
        mat_dark=2, mat_steel=3, mat_pip=5, z_off=0.0050,
        osb_per_side=0, bottom_softkeys=0, corner_knobs=True, dual_knobs=False,
    )
    # GMA 350H & GTX 345R slim bezel trims & glass panes
    for ry, rh in ((0.032, 0.046), (-0.036, 0.046)):
        _add_rbox_gd(bm_ped, 0.162, 0.004, 0.007, 0.0005, pos_gd=(0.0, ry + rh * 0.5 + 0.002, 0.0075), mat_idx=2, xf_parent=xf_ped)
        _add_rbox_gd(bm_ped, 0.162, 0.004, 0.007, 0.0005, pos_gd=(0.0, ry - rh * 0.5 - 0.002, 0.0075), mat_idx=2, xf_parent=xf_ped)
        _add_rbox_gd(bm_ped_gl, 0.154, rh * 0.96, 0.0015, 0.0, pos_gd=(0.0, ry, 0.0065), mat_idx=0, xf_parent=xf_ped)
        _add_rotary_static(bm_ped, (-0.084, ry, 0.0055), 0.0075, 0.2, True, False, xf_ped, 2, 3, 5)
        _add_rotary_static(bm_ped, ( 0.084, ry, 0.0055), 0.0075, -0.2, True, False, xf_ped, 2, 3, 5)

    # FADEC / Fuel / Start interactive switches on Pedestal (msvc, guarded mfcL, mstart)
    ped_sw_specs = [
        ("msvc",   -0.068, -0.145, False, 0.84, mat_white),
        ("mfcL",   -0.022, -0.145, True,  0.84, mat_red),
        ("mstart",  0.024, -0.145, False, 0.84, mat_btn_g),
    ]
    for cid, sx, sy, grd, sc, tmat in ped_sw_specs:
        _add_toggle_hardware(bm_ped, (sx, sy, 0.0055), sc, grd, xf_ped, 2, 3, 6, 7, include_lever_static=False)
        sw_obj = _create_toggle_lever_obj(f"B407_Sw_{cid}", (sx, sy, 0.0055), sc, tmat, anchors["Pedestal"], mat_steel)
        m_loc = xf_ped @ Matrix.Translation(sw_obj.location) @ sw_obj.rotation_euler.to_matrix().to_4x4()
        sw_obj.parent = ck
        sw_obj.location = m_loc.translation
        sw_obj.rotation_euler = m_loc.to_euler('XYZ')
        if grd:
            gd_obj = _create_guard_obj(f"B407_Guard_{cid}", (sx, sy, 0.0055), sc, mat_red, anchors["Pedestal"])
            mg = xf_ped @ Matrix.Translation(gd_obj.location) @ gd_obj.rotation_euler.to_matrix().to_4x4()
            gd_obj.parent = ck
            gd_obj.location = mg.translation
            gd_obj.rotation_euler = mg.to_euler('XYZ')

    ped_obj = _add_mesh_obj(
        "B407_CenterPedestal", bm_ped,
        mat=[mat_panels, mat_interior, mat_dark, mat_steel, mat_leather, mat_white, mat_yellow, mat_red],
        parent=ck,
    )
    _add_mesh_obj("B407_GaugeGlass_Ped", bm_ped_gl, mat=mat_gglass, parent=ck)
    interior_uv_jobs.append((ped_obj, 1, "trim"))
    panel_objs.append(ped_obj)

    # Animated B407_CondLever (3-pos STOP / IDLE / AUTO in gated slot at pedestal (0.068, -0.145))
    bm_cl = bmesh.new()
    _add_cyl_gd(bm_cl, 0.0046, 0.0050, 0.048, 10, pos_gd=(0.0, 0.0, 0.024), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=0)
    _add_rbox_gd(bm_cl, 0.022, 0.018, 0.022, 0.005, pos_gd=(0.0, 0.0, 0.052), mat_idx=1)
    _add_rbox_gd(bm_cl, 0.016, 0.004, 0.004, 0.0, pos_gd=(0.0, 0.0, 0.063), mat_idx=2)
    xf_cl = xf_ped @ gd_yxz_to_bl_mat4((0.068, -0.145, 0.0055))
    _add_mesh_obj("B407_CondLever", bm_cl, mat=[mat_steel, mat_yellow, mat_white], parent=ck, loc=tuple(xf_cl.translation), rot=tuple(xf_cl.to_euler('XYZ')))

    # =========================================================================
    # 4. OVERHEAD DOME LIGHT FIXTURE & SMOKED SUN VISORS
    # =========================================================================
    bm_oh = bmesh.new()
    xf_df = gd_yxz_to_bl_mat4((0.0, 0.78, 0.08))
    _add_cyl_gd(bm_oh, 0.038, 0.044, 0.024, 16, mat_idx=0, xf_parent=xf_df)
    _add_torus_gd(bm_oh, 0.036, 0.003, 16, 6, pos_gd=(0, -0.012, 0), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=1, xf_parent=xf_df)
    _add_mesh_obj("B407_DomeFixture", bm_oh, mat=[mat_dark, mat_steel], parent=ck)

    bm_dl = bmesh.new()
    _add_sphere_gd(bm_dl, 0.028, 14, 8, pos_gd=(0.0, -0.012, 0.0), mat_idx=0)
    _add_mesh_obj("B407_DomeLens", bm_dl, mat=mat_btn_a, parent=ck, loc=tuple(gd_vec_to_bl((0.0, 0.78, 0.08))))

    for tag, vx in (("L", -0.26), ("R", 0.26)):
        bm_vis = bmesh.new()
        _add_rbox_gd(bm_vis, 0.28, 0.068, 0.004, 0.001, mat_idx=0)
        _add_mesh_obj(f"B407_SunVisor_{tag}", bm_vis, mat=mat_visor, parent=ck, loc=tuple(gd_vec_to_bl((vx, 0.74, -0.28))), rot=tuple(gd_yxz_to_bl_rot(0.95, 0.0, 0.0)))

    # =========================================================================
    # 5. FLIGHT CONTROLS (PILOT CURVED CYCLIC, COLLECTIVE + TWIST, PEDALS)
    # =========================================================================
    # Pilot cyclic at (+0.30, -0.48, -0.24)
    bm_cyc = bmesh.new()
    _add_cyl_gd(bm_cyc, 0.032, 0.052, 0.08, 14, pos_gd=(0.0, 0.04, 0.0), mat_idx=0)
    _add_torus_gd(bm_cyc, 0.052, 0.004, 16, 6, pos_gd=(0.0, 0.005, 0.0), mat_idx=1)
    # Authentic curved conventional Bell 407 cyclic tube
    _add_tube_gd(bm_cyc, [(0.0, 0.04, 0.0), (0.0, 0.22, -0.04), (0.0, 0.36, 0.02)], 0.016, 10, mat_idx=2)
    _add_rbox_gd(bm_cyc, 0.042, 0.115, 0.048, 0.014, pos_gd=(0.0, 0.42, 0.03), mat_idx=2)
    _add_cyl_gd(bm_cyc, 0.010, 0.012, 0.016, 10, pos_gd=(0.0, 0.468, 0.048), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=2)
    _add_sphere_gd(bm_cyc, 0.0070, 8, 6, pos_gd=(0.015, 0.456, 0.046), mat_idx=3)
    _add_sphere_gd(bm_cyc, 0.0058, 8, 6, pos_gd=(-0.014, 0.452, 0.044), mat_idx=4)
    _add_mesh_obj("B407_CyclicPivot", bm_cyc, mat=[mat_leather, mat_steel, mat_dark, mat_red, mat_yellow], parent=ck, loc=tuple(gd_vec_to_bl((0.30, -0.60, -0.24))))

    # Pilot collective at (+0.135, -0.44, 0.04) — clears center pedestal x in [-0.105, +0.105] cleanly!
    col_loc_bl = tuple(gd_vec_to_bl((0.135, -0.44, 0.04)))
    bm_col = bmesh.new()
    _add_cyl_gd(bm_col, 0.026, 0.042, 0.06, 12, pos_gd=(0.0, -0.02, -0.02), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=0)
    _add_cyl_gd(bm_col, 0.014, 0.017, 0.42, 12, pos_gd=(0.0, 0.0, -0.21), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=1)
    _add_cyl_gd(bm_col, 0.022, 0.022, 0.018, 14, pos_gd=(0.0, 0.0, -0.37), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=2)
    col_obj = _add_mesh_obj("B407_CollectivePivot", bm_col, mat=[mat_leather, mat_dark, mat_steel], parent=ck, loc=col_loc_bl)

    bm_tw = bmesh.new()
    _add_cyl_gd(bm_tw, 0.022, 0.022, 0.12, 14, rot_gd=(math.pi * 0.5, 0, 0), mat_idx=0)
    for k in range(4):
        _add_torus_gd(bm_tw, 0.023, 0.0022, 14, 5, pos_gd=(0, 0, -0.042 + k * 0.028), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=1)
    _add_rbox_gd(bm_tw, 0.056, 0.044, 0.062, 0.009, pos_gd=(0.0, 0.020, -0.080), mat_idx=1)
    _add_cyl_gd(bm_tw, 0.005, 0.005, 0.014, 8, pos_gd=(0.015, 0.042, -0.078), mat_idx=2)
    _add_sphere_gd(bm_tw, 0.006, 8, 6, pos_gd=(-0.014, 0.042, -0.080), mat_idx=3)
    _add_mesh_obj("B407_TwistGripPivot", bm_tw, mat=[mat_leather, mat_dark, mat_steel, mat_red], parent=col_obj, loc=tuple(gd_vec_to_bl((0.0, 0.0, -0.44))))

    for tag, px in (("L", 0.21), ("R", 0.39)):
        bm_pedl = bmesh.new()
        _add_rbox_gd(bm_pedl, 0.078, 0.115, 0.020, 0.006, mat_idx=0)
        for tk in range(4):
            _add_rbox_gd(bm_pedl, 0.064, 0.010, 0.005, 0.0, pos_gd=(0, -0.036 + tk * 0.024, 0.011), mat_idx=1)
        _add_cyl_gd(bm_pedl, 0.009, 0.009, 0.12, 8, pos_gd=(0, -0.06, 0.02), mat_idx=1)
        _add_mesh_obj(f"B407_Pedal_{tag}", bm_pedl, mat=[mat_dark, mat_steel], parent=ck, loc=tuple(gd_vec_to_bl((px, -0.44, -0.64))), rot=tuple(gd_yxz_to_bl_rot(-0.48, 0.0, 0.0)))

    # =========================================================================
    # 6. EXECUTIVE VIP CLUB CABIN (NO "seat" OR "bulkhead" SUBSTRINGS!)
    # =========================================================================
    # 2 Front Dark-Leather Chairs (headrests kept <= ck y=+0.30 -> z_bl <= 1.59m so lateral -90 deg clears!)
    for tag, sx in (("Pilot", 0.30), ("Copilot", -0.30)):
        bm_ch = bmesh.new()
        _add_vip_chair(bm_ch, (0.0, 0.0, 0.0), 0.0, 0.42, True, mat_leather=0, mat_dark=1, mat_steel=2)
        _add_mesh_obj(f"B407_Chair_{tag}", bm_ch, mat=[mat_leather, mat_dark, mat_steel], parent=ck, loc=tuple(gd_vec_to_bl((sx, -0.59, 0.02))))

    # 2 Rear-Facing VIP Club Chairs (ck z = +0.91 -> y_bl = +0.34)
    for tag, sx in (("Club_L", -0.31), ("Club_R", 0.31)):
        bm_ch = bmesh.new()
        _add_vip_chair(bm_ch, (0.0, 0.0, 0.0), math.pi, 0.38, True, mat_leather=0, mat_dark=1, mat_steel=2)
        _add_mesh_obj(f"B407_Chair_{tag}", bm_ch, mat=[mat_leather, mat_dark, mat_steel], parent=ck, loc=tuple(gd_vec_to_bl((sx, -0.59, 0.91))))

    # Center Executive Refreshment Console between club chairs
    bm_rc = bmesh.new()
    _add_rbox_gd(bm_rc, 0.22, 0.34, 0.44, 0.020, pos_gd=(0.0, 0.17, 0.0), mat_idx=0)
    _add_rbox_gd(bm_rc, 0.18, 0.014, 0.38, 0.004, pos_gd=(0.0, 0.345, 0.0), mat_idx=1)
    for cz in (-0.11, 0.11):
        _add_torus_gd(bm_rc, 0.036, 0.005, 16, 6, pos_gd=(0.0, 0.354, cz), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=2)
    _add_mesh_obj("B407_RefreshmentConsole", bm_rc, mat=[mat_leather, mat_dark, mat_steel], parent=ck, loc=tuple(gd_vec_to_bl((0.0, -0.59, 0.91))))

    # 3 Forward-Facing Rear VIP Chairs (ck z = +1.87 -> y_bl = -0.62)
    for tag, sx in (("Rear_L", -0.34), ("Rear_C", 0.0), ("Rear_R", 0.34)):
        bm_ch = bmesh.new()
        _add_vip_chair(bm_ch, (0.0, 0.0, 0.0), 0.0, 0.32, True, mat_leather=0, mat_dark=1, mat_steel=2)
        _add_mesh_obj(f"B407_Chair_{tag}", bm_ch, mat=[mat_leather, mat_dark, mat_steel], parent=ck, loc=tuple(gd_vec_to_bl((sx, -0.59, 1.87))))

    # Sealed Aft Transmission Partition (B407_Partition at ck z = +2.25 -> y_bl = -1.00)
    bm_part = bmesh.new()
    # Lower dark trim section + upper cream headliner section + center transmission mast shroud
    _add_rbox_gd(bm_part, 1.10, 0.66, 0.07, 0.016, pos_gd=(0.0, -0.26, 2.25), mat_idx=0)
    _add_rbox_gd(bm_part, 1.06, 0.58, 0.07, 0.018, pos_gd=(0.0,  0.34, 2.25), mat_idx=1)
    _add_rbox_gd(bm_part, 0.86, 0.24, 0.07, 0.018, pos_gd=(0.0,  0.74, 2.24), mat_idx=1)
    _add_rbox_gd(bm_part, 0.26, 1.18, 0.13, 0.022, pos_gd=(0.0,  0.10, 2.19), mat_idx=2)
    # Halon Fire Extinguisher, Headset & Placard mounted on partition facing forward
    _add_cyl_gd(bm_part, 0.044, 0.044, 0.26, 14, pos_gd=(-0.38, 0.16, 2.17), mat_idx=3)
    _add_cyl_gd(bm_part, 0.016, 0.022, 0.04, 10, pos_gd=(-0.38, 0.30, 2.17), mat_idx=4)
    _add_torus_gd(bm_part, 0.065, 0.010, 16, 6, pos_gd=(0.38, 0.28, 2.18), mat_idx=2)
    _add_rbox_gd(bm_part, 0.16, 0.12, 0.05, 0.010, pos_gd=(0.35, 0.02, 2.18), mat_idx=5)
    xf_pr = gd_yxz_to_bl_mat4((0.0, 0.56, 2.11), (0.0, math.pi, 0.0))
    _add_faceplate_with_cutouts(bm_part, 0.24, 0.048, "placard_rear", thickness=0.004, mat_idx=6, xf_parent=xf_pr)

    part_obj = _add_mesh_obj(
        "B407_Partition", bm_part,
        mat=[mat_interior, mat_interior, mat_dark, mat_red, mat_steel, mat_white, mat_panels],
        parent=ck,
    )
    interior_uv_jobs.append((part_obj, 0, "trim"))
    interior_uv_jobs.append((part_obj, 1, "liner"))
    panel_objs.append(part_obj)

    for obj, mat_idx, reg_key in interior_uv_jobs:
        r = interior_regions[reg_key]
        W_mod = __import__("heli_weathered_tex")
        W_mod.pack_islands_into_rect(obj, r[0], r[1], r[2], r[3], angle_limit_deg=66.0, island_margin=0.012, face_filter=lambda f, mi=mat_idx: f.material_index == mi)

    return {
        "ck": ck,
        "panel_objs": panel_objs,
    }
