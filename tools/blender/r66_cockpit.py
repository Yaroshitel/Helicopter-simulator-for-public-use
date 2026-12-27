"""Builds the modernized Robinson R66 Turbine 5-seat tan saddle-leather interior &
interactive Garmin G500H TXi glass + standby cockpit in Blender 4.2.23 LTS.

Includes:
- R66_PilotCockpit root at CK_ORIGIN_BL = (0.0, 0.82, 1.22)
- R66_PanelAnchor_Front (Garmin G500H TXi MFD + 11 standby/RR300 dials + mAnn + 10 switches + guarded mfcL)
- R66_PanelAnchor_Pedestal (GTR 225 / GTX 335 / GTN 650Xi + 3-pos R66_CondLever_L + R66_RotorBrakeT)
- Authentic Robinson teetering T-bar cyclic (R66_CyclicPivot), collective (R66_CollectivePivot),
  twist grip (R66_TwistGripPivot), and anti-torque pedals (R66_Pedal_L/R)
- 5-seat tan saddle-leather chairs (R66_Chair_Pilot/Copilot/RearL/RearC/RearR), acoustic soffit ceiling,
  aft turbine firewall (R66_Partition), Halon fire extinguisher, David Clark headset, First Aid & placard
"""

from __future__ import annotations

import math
import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

import cockpit_common as CC
import heli_lib as H
import heli_weathered_tex as W
import r66_exterior as EXT


# ---------------------------------------------------------------------------
# ATLAS & COORDINATE CONSTANTS
# ---------------------------------------------------------------------------

STRUCT_REGIONS = {
    "charcoal": (0.01, 0.51, 0.47, 0.96),
    "leather":  (0.49, 0.51, 0.79, 0.96),
    "vinyl":    (0.81, 0.51, 0.99, 0.96),
    "carpet":   (0.01, 0.02, 0.33, 0.49),
    "quilt":    (0.35, 0.02, 0.66, 0.49),
    "liner":    (0.68, 0.02, 0.99, 0.49),
}

PANEL_ATLAS_W = 2048
PANEL_ATLAS_H = 1024
PANEL_RECTS_PX = {
    "front":        (16,   16,   1296, 696),
    "pedestal":     (1328, 16,   1768, 696),
    "placard_lim":  (16,   720,  520,  856),
    "placard_rear": (16,   872,  520,  1008),
    "swatches":     (544,  720,  2032, 1008),
}


def get_panel_uv_rect(name: str) -> tuple[float, float, float, float]:
    return CC.get_panel_uv_rect_from_px(PANEL_RECTS_PX, PANEL_ATLAS_W, PANEL_ATLAS_H, name)


_C_BL_TO_GD = CC._C_BL_TO_GD
_C_GD_TO_BL = CC._C_GD_TO_BL
CK_ORIGIN_BL = Vector((0.0, 0.82, 1.22))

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


def _add_tan_chair(
    bm: bmesh.types.BMesh,
    pos_gd: tuple[float, float, float],
    width: float,
    back_h: float,
    has_headrest: bool = True,
    mat_leather: int = 0,
    mat_charcoal: int = 1,
    mat_dark: int = 2,
) -> None:
    xf = gd_yxz_to_bl_mat4(pos_gd)
    # Base plinth & sliding rails
    _add_rbox_gd(bm, width * 0.84, 0.13, 0.38, 0.012, pos_gd=(0.0, 0.075, 0.02), mat_idx=mat_charcoal, xf_parent=xf)
    # Contoured tan saddle-leather seat pan & side bolsters
    _add_rbox_gd(bm, width, 0.085, 0.42, 0.022, pos_gd=(0.0, 0.175, -0.02), mat_idx=mat_leather, xf_parent=xf)
    for sd in (-1.0, 1.0):
        _add_rbox_gd(bm, 0.055, 0.065, 0.38, 0.016, pos_gd=(sd * (width * 0.44), 0.215, -0.02), mat_idx=mat_leather, xf_parent=xf)
    # Reclined contoured backrest + lumbar bolster
    xf_bk = xf @ gd_yxz_to_bl_mat4((0.0, 0.19, 0.16), (-0.14, 0.0, 0.0))
    _add_rbox_gd(bm, width * 0.94, back_h, 0.085, 0.024, pos_gd=(0.0, back_h * 0.5, 0.0), mat_idx=mat_leather, xf_parent=xf_bk)
    for sd in (-1.0, 1.0):
        _add_rbox_gd(bm, 0.05, back_h * 0.82, 0.065, 0.016, pos_gd=(sd * (width * 0.43), back_h * 0.48, -0.025), mat_idx=mat_leather, xf_parent=xf_bk)
        # Shoulder harness strap
        _add_rbox_gd(bm, 0.036, back_h * 0.78, 0.014, 0.004, pos_gd=(sd * (width * 0.22), back_h * 0.54, -0.048), mat_idx=mat_dark, xf_parent=xf_bk)
    if has_headrest:
        _add_rbox_gd(bm, width * 0.52, 0.17, 0.075, 0.020, pos_gd=(0.0, back_h + 0.10, -0.015), mat_idx=mat_leather, xf_parent=xf_bk)
        for sx in (-0.06, 0.06):
            _add_cyl_gd(bm, 0.008, 0.008, 0.08, 8, pos_gd=(sx, back_h + 0.01, -0.005), mat_idx=mat_charcoal, xf_parent=xf_bk)


# ---------------------------------------------------------------------------
# MAIN PILOT COCKPIT BUILDER (ROBINSON R66 TURBINE)
# ---------------------------------------------------------------------------

def build_r66_cockpit(mats: dict, extra_struct_uv_jobs: list | None = None) -> dict:
    mat_struct = mats["struct"]
    mat_panels = mats["panels"]
    mat_dark = mats["dark"]
    mat_steel = mats["steel"]
    mat_chrome = mats["chrome"]
    mat_red = mats["red"]
    mat_yellow = mats["yellow"]
    mat_white = mats["white"]
    mat_gglass = mats["gauge_glass"]
    mat_visor = mats["visor_smoke"]
    mat_dome = mats["dome_lens"]
    mat_rubber = mats["rubber"]
    mat_pip = mats["pip_blue"]

    ck = H.make_empty("R66_PilotCockpit", loc=tuple(CK_ORIGIN_BL))

    anchors_spec = {
        "Front":    ((0.0, 0.18, -0.70), (-0.22, 0.0, 0.0)),
        "Pedestal": ((0.0, -0.09, -0.58), (-0.72, 0.0, 0.0)),
    }
    anchors = {}
    anchor_xfs = {}
    for k, (pos_ck, rot_gd) in anchors_spec.items():
        xf = gd_yxz_to_bl_mat4(pos_ck, rot_gd)
        rot_bl = gd_yxz_to_bl_rot(*rot_gd)
        anchors[k] = H.make_empty(f"R66_PanelAnchor_{k}", loc=tuple(gd_vec_to_bl(pos_ck)), rot=tuple(rot_bl), parent=ck)
        anchor_xfs[k] = xf

    struct_uv_jobs = []
    panel_objs = []

    # =========================================================================
    # 1. CABIN FLOOR, FOOTWELL, HEEL MATS, SIDE SILLS & CEILING SOFFIT
    # =========================================================================
    bm_tub = bmesh.new()
    # mat slots: 0=carpet, 1=charcoal, 2=vinyl, 3=leather, 4=liner, 5=dark, 6=chrome, 7=rubber
    # Main cabin floor (-0.90 to +1.30 in ck Z -> y_bl = +1.72 to -0.48)
    _add_rbox_gd(bm_tub, 1.12, 0.042, 2.22, 0.010, pos_gd=(0.0, -0.32, 0.20), mat_idx=0)
    # Forward under-panel footwell kickboard (kept below windscreen sill z_sill)
    _add_rbox_gd(bm_tub, 0.94, 0.22, 0.045, 0.010, pos_gd=(0.0, -0.21, -0.82), mat_idx=2)
    # Center console floor tunnel connecting front pedestal back to mast column
    _add_rbox_gd(bm_tub, 0.24, 0.14, 1.65, 0.016, pos_gd=(0.0, -0.24, 0.24), mat_idx=2)

    # Pilot & Copilot rubber heel mats with brushed tread strips
    for hx in (-0.26, 0.26):
        _add_rbox_gd(bm_tub, 0.28, 0.012, 0.42, 0.005, pos_gd=(hx, -0.296, -0.62), mat_idx=7)
        for tk in range(4):
            _add_rbox_gd(bm_tub, 0.22, 0.004, 0.010, 0.0, pos_gd=(hx, -0.289, -0.74 + tk * 0.08), mat_idx=6)

    # Side door sills, padded tan leather armrests & chrome door latches
    for sd in (-1.0, 1.0):
        _add_rbox_gd(bm_tub, 0.060, 0.14, 1.98, 0.014, pos_gd=(sd * 0.56, -0.23, 0.20), mat_idx=2)
        _add_rbox_gd(bm_tub, 0.055, 0.042, 0.40, 0.014, pos_gd=(sd * 0.57, 0.00, 0.02), mat_idx=3)
        _add_rbox_gd(bm_tub, 0.022, 0.022, 0.10, 0.005, pos_gd=(sd * 0.56, 0.08, -0.24), mat_idx=6)
        # Avionics loom along lower sill
        _add_tube_gd(bm_tub, [(sd * 0.51, -0.27, -0.58), (sd * 0.51, -0.27, 0.15), (sd * 0.51, -0.27, 1.05)], 0.007, 8, mat_idx=5)

    # Contoured acoustic soffit ceiling + contoured overhead console spine (strictly inside R66_InteriorHull!)
    cab_st = getattr(EXT, "CAB_STATIONS", [
        (-1.48, 0.28, 1.98, 1.12), (-1.42, 0.44, 2.02, 0.96), (-1.10, 0.58, 2.12, 0.72),
        (-0.65, 0.68, 2.20, 0.60), (-0.20, 0.73, 2.22, 0.56), (0.25,  0.74, 2.14, 0.54),
        (0.85,  0.74, 2.08, 0.53), (1.45,  0.68, 1.94, 0.56), (1.95,  0.54, 1.68, 0.66),
        (2.30,  0.32, 1.38, 0.80), (2.44,  0.14, 1.16, 0.96), (2.49,  0.02, 1.06, 1.02),
    ])

    def _add_contoured_soffit() -> None:
        tmp = bmesh.new()
        n_y, n_th = 14, 10
        y0_s, y1_s = -0.36, 1.16
        th0_s, th1_s = math.pi * 0.5 - 0.52, math.pi * 0.5 + 0.52
        grid_out, grid_in = [], []
        for iy in range(n_y + 1):
            yy = y0_s + (y1_s - y0_s) * (iy / float(n_y))
            row_o, row_i = [], []
            for it in range(n_th + 1):
                th = th0_s + (th1_s - th0_s) * (it / float(n_th))
                p_o = EXT._sample_cabin_pt(cab_st, yy, th, shrink=0.036) - CK_ORIGIN_BL
                p_i = EXT._sample_cabin_pt(cab_st, yy, th, shrink=0.056) - CK_ORIGIN_BL
                row_o.append(tmp.verts.new(p_o))
                row_i.append(tmp.verts.new(p_i))
            grid_out.append(row_o)
            grid_in.append(row_i)
        for iy in range(n_y):
            for it in range(n_th):
                tmp.faces.new((grid_out[iy][it], grid_out[iy + 1][it], grid_out[iy + 1][it + 1], grid_out[iy][it + 1]))
                tmp.faces.new((grid_in[iy][it], grid_in[iy][it + 1], grid_in[iy + 1][it + 1], grid_in[iy + 1][it]))
        for it in range(n_th):
            tmp.faces.new((grid_out[0][it], grid_out[0][it + 1], grid_in[0][it + 1], grid_in[0][it]))
            tmp.faces.new((grid_out[n_y][it], grid_in[n_y][it], grid_in[n_y][it + 1], grid_out[n_y][it + 1]))
        for iy in range(n_y):
            tmp.faces.new((grid_out[iy][0], grid_in[iy][0], grid_in[iy + 1][0], grid_out[iy + 1][0]))
            tmp.faces.new((grid_out[iy][n_th], grid_out[iy + 1][n_th], grid_in[iy + 1][n_th], grid_in[iy][n_th]))
        bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces[:])
        CC._bm_merge(bm_tub, tmp, mat_idx=4)

    def _add_contoured_spine() -> None:
        tmp = bmesh.new()
        n_y = 12
        y0_sp, y1_sp = -0.34, 1.12
        hw_sp = 0.075
        rings = []
        for iy in range(n_y + 1):
            yy = y0_sp + (y1_sp - y0_sp) * (iy / float(n_y))
            zc = EXT._sample_cabin_pt(cab_st, yy, math.pi * 0.5, shrink=0.0).z
            zt = zc - 0.048
            zb = zc - 0.076
            pts = [
                Vector((-hw_sp, yy, zb)) - CK_ORIGIN_BL,
                Vector(( hw_sp, yy, zb)) - CK_ORIGIN_BL,
                Vector(( hw_sp, yy, zt)) - CK_ORIGIN_BL,
                Vector((-hw_sp, yy, zt)) - CK_ORIGIN_BL,
            ]
            rings.append([tmp.verts.new(p) for p in pts])
        for iy in range(n_y):
            r0, r1 = rings[iy], rings[iy + 1]
            for k in range(4):
                kn = (k + 1) % 4
                tmp.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
        tmp.faces.new(list(reversed(rings[0])))
        tmp.faces.new(rings[-1])
        bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces[:])
        CC._bm_merge(bm_tub, tmp, mat_idx=1)

    _add_contoured_soffit()
    _add_contoured_spine()
    # Dome light housing at (0.0, 0.76, -0.14) flush with contoured spine bottom
    xf_df = gd_yxz_to_bl_mat4((0.0, 0.76, -0.14))
    _add_cyl_gd(bm_tub, 0.038, 0.044, 0.024, 16, mat_idx=5, xf_parent=xf_df)
    _add_torus_gd(bm_tub, 0.036, 0.003, 16, 6, pos_gd=(0.0, -0.012, 0.0), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=6, xf_parent=xf_df)

    tub_obj = _add_mesh_obj("R66_CockpitTub", bm_tub, mat=[mat_struct, mat_struct, mat_struct, mat_struct, mat_struct, mat_dark, mat_chrome, mat_rubber], parent=ck)
    struct_uv_jobs.extend([(tub_obj, 0, "carpet"), (tub_obj, 1, "charcoal"), (tub_obj, 2, "vinyl"), (tub_obj, 3, "leather"), (tub_obj, 4, "liner")])

    # Overhead Dome Lens & Twin Smoked Sun Visors
    bm_dlens = bmesh.new()
    _add_sphere_gd(bm_dlens, 0.028, 14, 8, pos_gd=(0.0, -0.012, 0.0), mat_idx=0)
    _add_mesh_obj("R66_DomeLens", bm_dlens, mat=mat_dome, parent=ck, loc=tuple(gd_vec_to_bl((0.0, 0.76, -0.14))))

    for tag, sd in (("L", -1.0), ("R", 1.0)):
        bm_vis = bmesh.new()
        _add_rbox_gd(bm_vis, 0.24, 0.070, 0.004, 0.001, mat_idx=0)
        _add_mesh_obj(f"R66_SunVisor_{tag}", bm_vis, mat=mat_visor, parent=ck, loc=tuple(gd_vec_to_bl((sd * 0.19, 0.68, -0.38))), rot=tuple(gd_yxz_to_bl_rot(0.65, 0.0, 0.0)))

    # =========================================================================
    # 2. 5-SEAT TAN SADDLE-LEATHER CHAIRS + AFT TURBINE FIREWALL (R66_Partition)
    # =========================================================================
    bm_chairs = bmesh.new()
    # 2 Front Chairs (Pilot +X=0.26, Copilot -X=-0.26, ck Z=+0.02)
    _add_tan_chair(bm_chairs, (0.26, -0.30, 0.04), 0.42, 0.56, has_headrest=True, mat_leather=0, mat_charcoal=1, mat_dark=2)
    _add_tan_chair(bm_chairs, (-0.26, -0.30, 0.04), 0.42, 0.56, has_headrest=True, mat_leather=0, mat_charcoal=1, mat_dark=2)
    # 3-Across Rear Bench (R66 5-seat layout at ck Z=+0.74)
    for rx in (-0.34, 0.0, 0.34):
        _add_tan_chair(bm_chairs, (rx, -0.30, 0.74), 0.33, 0.52, has_headrest=True, mat_leather=0, mat_charcoal=1, mat_dark=2)
    chairs_obj = _add_mesh_obj("R66_Chair_Assembly", bm_chairs, mat=[mat_struct, mat_struct, mat_dark], parent=ck)
    struct_uv_jobs.extend([(chairs_obj, 0, "leather"), (chairs_obj, 1, "charcoal")])

    # Aft Turbine Firewall Partition (R66_Partition, NEVER "bulkhead"!)
    bm_part = bmesh.new()
    # mat slots: 0=panels, 1=quilt, 2=charcoal, 3=dark, 4=red, 5=white, 6=steel
    _add_rbox_gd(bm_part, 1.12, 0.56, 0.065, 0.016, pos_gd=(0.0, -0.04, 1.24), mat_idx=2)
    _add_rbox_gd(bm_part, 0.88, 0.54, 0.065, 0.018, pos_gd=(0.0, 0.48, 1.24), mat_idx=1)
    # Mast transmission tunnel box in center of aft partition
    _add_rbox_gd(bm_part, 0.24, 1.14, 0.16, 0.022, pos_gd=(0.0, 0.24, 1.16), mat_idx=2)
    # Halon Fire Extinguisher (port side)
    _add_cyl_gd(bm_part, 0.048, 0.048, 0.26, 14, pos_gd=(-0.36, 0.26, 1.16), mat_idx=4)
    _add_cyl_gd(bm_part, 0.018, 0.022, 0.045, 10, pos_gd=(-0.36, 0.41, 1.16), mat_idx=3)
    # David Clark Headset (starboard hook)
    _add_torus_gd(bm_part, 0.068, 0.008, 16, 6, pos_gd=(0.36, 0.54, 1.17), rot_gd=(0.0, math.pi * 0.5, 0.0), mat_idx=3)
    for dy in (-0.06, 0.06):
        _add_cyl_gd(bm_part, 0.036, 0.036, 0.038, 12, pos_gd=(0.36, 0.47, 1.17 + dy), rot_gd=(0.0, 0.0, math.pi * 0.5), mat_idx=3)
    # First Aid Kit
    _add_rbox_gd(bm_part, 0.18, 0.12, 0.055, 0.008, pos_gd=(0.35, 0.18, 1.17), mat_idx=5)
    # Baggage / Limitations Placard facing forward into cabin
    xf_rp = gd_yxz_to_bl_mat4((0.0, 0.66, 1.075), (0.0, math.pi, 0.0))
    _add_faceplate_with_cutouts(bm_part, 0.24, 0.042, "placard_rear", thickness=0.004, mat_idx=0, xf_parent=xf_rp)
    part_obj = _add_mesh_obj("R66_Partition", bm_part, mat=[mat_panels, mat_struct, mat_struct, mat_dark, mat_red, mat_white, mat_steel], parent=ck)
    struct_uv_jobs.extend([(part_obj, 1, "quilt"), (part_obj, 2, "charcoal")])
    panel_objs.append(part_obj)

    # =========================================================================
    # 3. FRONT DASHBOARD: G500H TXi MFD + 11 STANDBY/ENGINE DIALS + mAnn + 10 SWITCHES
    # =========================================================================
    # 11 dials: asi, ai, alt, vsi, tach, trq, egt, eng, fuel, oilp, hyd
    front_gauges = [
        ("asi",  0.025,  0.090, 0.031),
        ("ai",   0.105,  0.090, 0.033),
        ("alt",  0.185,  0.090, 0.031),
        ("vsi",  0.265,  0.090, 0.031),
        ("tach", 0.025,  0.015, 0.032),
        ("trq",  0.105,  0.015, 0.032),
        ("egt",  0.185,  0.015, 0.031),
        ("eng",  0.265,  0.015, 0.031),
        ("fuel", 0.045, -0.058, 0.028),
        ("oilp", 0.135, -0.058, 0.028),
        ("hyd",  0.225, -0.058, 0.028),
    ]
    front_circles = [(gx, gy, gr * 0.98) for _, gx, gy, gr in front_gauges]
    front_rects = [
        (0.0, 0.146, 0.580, 0.024),        # Top mAnn strip
        (-0.155, 0.022, 0.250, 0.178),     # Left Garmin G500H TXi MFD
    ]
    front_subplates = [
        (-0.296,  0.162, 0.592, 0.032, 0.0045),  # Annunciator subplate
        (-0.296,  0.122, 0.282, 0.214, 0.0055),  # G500H TXi glass subplate
        (-0.008,  0.122, 0.304, 0.214, 0.0055),  # Standby & RR300 engine stack subplate
        (-0.296, -0.102, 0.592, 0.058, 0.0050),  # Lower electrical/fuel switchbar
    ]

    bm_front = bmesh.new()
    bm_front_gl = bmesh.new()
    xf_f = anchor_xfs["Front"]
    # mat slots: 0=panels, 1=struct(charcoal), 2=struct(vinyl), 3=dark, 4=steel, 5=pip_blue, 6=yellow, 7=red, 8=white
    _add_stepped_faceplate_with_cutouts(
        bm_front, 0.64, 0.34, "front", front_subplates,
        circles=front_circles, rects=front_rects, thickness=0.003,
        mat_panel=0, mat_bevel=3, mat_steel=4, xf_parent=xf_f,
    )
    # Recessed instrument housing behind faceplate
    _add_rbox_gd(bm_front, 0.672, 0.372, 0.140, 0.016, pos_gd=(0.0, 0.0, -0.075), mat_idx=1, xf_parent=xf_f)

    # Garmin G500H TXi 3D bezel + 6 bottom softkeys + dual concentric knobs + glass
    _add_mfd_bezel_gd(
        bm_front, bm_front_gl, -0.155, 0.022, 0.250, 0.178, xf_f,
        mat_dark=3, mat_steel=4, mat_pip=5, z_off=0.0055,
        osb_per_side=0, bottom_softkeys=6, corner_knobs=False, dual_knobs=True,
    )

    # 11 Standby + RR300 Engine Gauge Bezels + Glass
    for gid, gx, gy, gr in front_gauges:
        _add_gauge_bezel_gd(bm_front, bm_front_gl, gx, gy, gr, gid, xf_f, mat_dark=3, mat_steel=4, z_off=0.0055)

    # Top mAnn annunciator bezel rails
    _add_rbox_gd(bm_front, 0.590, 0.003, 0.006, 0.0005, pos_gd=(0.0, 0.146 + 0.014, 0.0072), mat_idx=3, xf_parent=xf_f)
    _add_rbox_gd(bm_front, 0.590, 0.003, 0.006, 0.0005, pos_gd=(0.0, 0.146 - 0.014, 0.0072), mat_idx=3, xf_parent=xf_f)

    # Padded vinyl glare shield + defroster vents + standby wet compass + placard
    gs_w, gs_d, gs_y = 0.68, 0.19, 0.34 * 0.5 + 0.020
    xf_gs = xf_f @ gd_yxz_to_bl_mat4((0.0, gs_y, 0.016))
    _add_rbox_gd(bm_front, 0.660, 0.018, 0.055, 0.004, pos_gd=(0.0, 0.34 * 0.5 + 0.009, -0.014), mat_idx=2, xf_parent=xf_f)
    _add_rbox_gd(bm_front, gs_w, 0.028, gs_d, 0.012, pos_gd=(0.0, 0.0, 0.0), rot_gd=(0.08, 0.0, 0.0), mat_idx=2, xf_parent=xf_gs)
    _add_cyl_gd(bm_front, 0.011, 0.011, gs_w - 0.024, 14, pos_gd=(0.0, -0.004, gs_d * 0.46), rot_gd=(0.0, 0.0, math.pi * 0.5), mat_idx=2, xf_parent=xf_gs)
    for vx in (-0.18, 0.0, 0.18):
        _add_rbox_gd(bm_front, 0.095, 0.004, 0.022, 0.001, pos_gd=(vx, 0.015, -gs_d * 0.12), mat_idx=3, xf_parent=xf_gs)

    # Whiskey compass + R66 Limitations Placard on glare shield
    xf_ki = xf_f @ gd_yxz_to_bl_mat4((0.0, 0.34 * 0.5 + 0.052, 0.03))
    _add_cyl_gd(bm_front, 0.022, 0.024, 0.034, 14, pos_gd=(0, -0.008, 0), mat_idx=3, xf_parent=xf_ki)
    _add_sphere_gd(bm_front, 0.019, 12, 8, pos_gd=(0, 0.008, 0), mat_idx=3, xf_parent=xf_ki)
    xf_pl = xf_f @ gd_yxz_to_bl_mat4((-0.17, 0.34 * 0.5 + 0.034, 0.082), (-0.55, 0, 0))
    _add_faceplate_with_cutouts(bm_front, 0.15, 0.032, "placard_lim", thickness=0.003, mat_idx=0, xf_parent=xf_pl)

    # 10 Interactive Switches along lower dashboard bar (y = -0.132, x in [-0.275, +0.275])
    front_sw_specs = [
        ("batt",    -0.275, -0.132, False, 0.78, mat_yellow),
        ("mgenL",   -0.214, -0.132, False, 0.78, mat_yellow),
        ("mbeacon", -0.153, -0.132, False, 0.78, mat_red),
        ("nav",     -0.092, -0.132, False, 0.78, mat_white),
        ("ldg",     -0.031, -0.132, False, 0.78, mat_white),
        ("dome",     0.031, -0.132, False, 0.78, mat_white),
        ("mhyd",     0.092, -0.132, False, 0.78, mat_yellow),
        ("msvc",     0.153, -0.132, False, 0.78, mat_white),
        ("mfcL",     0.214, -0.132, True,  0.80, mat_red),
        ("mstart",   0.275, -0.132, False, 0.80, mat_yellow),
    ]
    for cid, sx, sy, grd, sc, tmat in front_sw_specs:
        _add_toggle_hardware(bm_front, (sx, sy, 0.0054), sc, grd, xf_f, 3, 4, 6, 7, include_lever_static=False)
        sw_obj = _create_toggle_lever_obj(f"R66_Sw_{cid}", (sx, sy, 0.0054), sc, tmat, anchors["Front"], mat_steel)
        m_loc = xf_f @ Matrix.Translation(sw_obj.location) @ sw_obj.rotation_euler.to_matrix().to_4x4()
        sw_obj.parent = ck
        sw_obj.location = m_loc.translation
        sw_obj.rotation_euler = m_loc.to_euler('XYZ')
        if grd:
            g_obj = _create_guard_obj(f"R66_Guard_{cid}", (sx, sy, 0.0054), sc, mat_red, anchors["Front"])
            m_gloc = xf_f @ Matrix.Translation(g_obj.location) @ g_obj.rotation_euler.to_matrix().to_4x4()
            g_obj.parent = ck
            g_obj.location = m_gloc.translation
            g_obj.rotation_euler = m_gloc.to_euler('XYZ')

    front_obj = _add_mesh_obj(
        "R66_FrontDashboard", bm_front,
        mat=[mat_panels, mat_struct, mat_struct, mat_dark, mat_steel, mat_pip, mat_yellow, mat_red, mat_white],
        parent=ck,
    )
    _add_mesh_obj("R66_GaugeGlass_Front", bm_front_gl, mat=mat_gglass, parent=ck)
    struct_uv_jobs.extend([(front_obj, 1, "charcoal"), (front_obj, 2, "vinyl")])
    panel_objs.append(front_obj)

    # =========================================================================
    # 4. CENTER AVIONICS PEDESTAL: GTR 225, GTX 335, GTN 650Xi, mcondL & rbrake
    # =========================================================================
    xf_p = anchor_xfs["Pedestal"]
    ped_rects = [
        (0.0,  0.122, 0.146, 0.034),   # GTR 225 LCD
        (0.0,  0.072, 0.146, 0.030),   # GTX 335 LCD
        (0.0, -0.008, 0.146, 0.074),   # GTN 650Xi Glass Screen
        (-0.048, -0.118, 0.014, 0.062),  # mcondL gated slot
    ]
    ped_subplates = [
        (-0.100,  0.158, 0.200, 0.226, 0.0050),  # Avionics stack
        (-0.100, -0.076, 0.200, 0.084, 0.0055),  # Turbine Fuel Control & Rotor Brake Deck
    ]
    bm_ped = bmesh.new()
    bm_ped_gl = bmesh.new()
    _add_stepped_faceplate_with_cutouts(
        bm_ped, 0.22, 0.34, "pedestal", ped_subplates,
        rects=ped_rects, thickness=0.003,
        mat_panel=0, mat_bevel=2, mat_steel=3, xf_parent=xf_p,
    )
    # Pedestal housing box down to floor tunnel
    _add_rbox_gd(bm_ped, 0.240, 0.360, 0.165, 0.014, pos_gd=(0.0, 0.0, -0.086), mat_idx=1, xf_parent=xf_p)

    # GTR 225 & GTX 335 slim bezels + knobs
    for cy_u, h_u in ((0.122, 0.034), (0.072, 0.030)):
        _add_mfd_bezel_gd(bm_ped, bm_ped_gl, 0.0, cy_u, 0.146, h_u, xf_p, mat_dark=2, mat_steel=3, mat_pip=4, z_off=0.0050, osb_per_side=0, bottom_softkeys=0, corner_knobs=False, dual_knobs=False)
        _add_rotary_static(bm_ped, (-0.086, cy_u, 0.0055), 0.008, 0.2, True, False, xf_p, 2, 3, 5)
        _add_rotary_static(bm_ped, (0.086, cy_u, 0.0055), 0.008, -0.2, True, False, xf_p, 2, 3, 5)

    # GTN 650Xi glass bezel + dual knob
    _add_mfd_bezel_gd(bm_ped, bm_ped_gl, 0.0, -0.008, 0.146, 0.074, xf_p, mat_dark=2, mat_steel=3, mat_pip=4, z_off=0.0050, osb_per_side=0, bottom_softkeys=0, corner_knobs=False, dual_knobs=True)

    # Rotor brake collar at (+0.048, -0.118)
    _add_cyl_gd(bm_ped, 0.014, 0.016, 0.008, 14, pos_gd=(0.048, -0.118, 0.007), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=3, xf_parent=xf_p)

    ped_obj = _add_mesh_obj("R66_Pedestal", bm_ped, mat=[mat_panels, mat_struct, mat_dark, mat_steel, mat_pip, mat_white], parent=ck)
    _add_mesh_obj("R66_GaugeGlass_Ped", bm_ped_gl, mat=mat_gglass, parent=ck)
    struct_uv_jobs.append((ped_obj, 1, "charcoal"))
    panel_objs.append(ped_obj)

    # Animated 3-pos Condition Lever (R66_CondLever_L) at (-0.048, -0.118, 0.005)
    bm_cl = bmesh.new()
    _add_cyl_gd(bm_cl, 0.0044, 0.0048, 0.046, 10, pos_gd=(0.0, 0.0, 0.023), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=0)
    _add_rbox_gd(bm_cl, 0.024, 0.016, 0.026, 0.004, pos_gd=(0.0, 0.0, 0.048), mat_idx=1)
    _add_rbox_gd(bm_cl, 0.018, 0.006, 0.004, 0.0, pos_gd=(0.0, 0.0, 0.062), mat_idx=2)
    xf_cl = xf_p @ gd_yxz_to_bl_mat4((-0.048, -0.118, 0.005))
    _add_mesh_obj("R66_CondLever_L", bm_cl, mat=[mat_steel, mat_red, mat_white], parent=ck, loc=tuple(xf_cl.translation), rot=tuple(xf_cl.to_euler('XYZ')))

    # Animated Robinson Rotor Brake T-Handle (R66_RotorBrakeT) at (+0.048, -0.118, 0.008)
    bm_rb = bmesh.new()
    _add_cyl_gd(bm_rb, 0.0048, 0.0048, 0.046, 10, pos_gd=(0.0, 0.0, 0.023), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=0)
    _add_rbox_gd(bm_rb, 0.064, 0.016, 0.016, 0.004, pos_gd=(0.0, 0.0, 0.048), mat_idx=1)
    xf_rb = xf_p @ gd_yxz_to_bl_mat4((0.048, -0.118, 0.008))
    _add_mesh_obj("R66_RotorBrakeT", bm_rb, mat=[mat_steel, mat_red], parent=ck, loc=tuple(xf_rb.translation), rot=tuple(xf_rb.to_euler('XYZ')))

    # =========================================================================
    # 5. AUTHENTIC ROBINSON T-BAR CYCLIC, COLLECTIVE + TWIST GRIP, PEDALS
    # =========================================================================
    # Robinson Teetering T-Bar Cyclic (pivot at (0.0, -0.24, -0.26) in ck)
    bm_cyc = bmesh.new()
    # mat slots: 0=vinyl(boot), 1=chrome, 2=dark, 3=rubber, 4=red
    _add_cyl_gd(bm_cyc, 0.030, 0.052, 0.09, 14, pos_gd=(0.0, 0.025, 0.0), mat_idx=0)
    _add_torus_gd(bm_cyc, 0.052, 0.004, 16, 6, pos_gd=(0.0, 0.002, 0.0), mat_idx=1)
    _add_cyl_gd(bm_cyc, 0.018, 0.022, 0.48, 12, pos_gd=(0.0, 0.27, 0.0), mat_idx=2)
    # Central teetering pivot yoke & cross-bar (bar_w = 0.50m)
    _add_cyl_gd(bm_cyc, 0.024, 0.024, 0.048, 14, pos_gd=(0.0, 0.52, 0.0), mat_idx=1)
    _add_cyl_gd(bm_cyc, 0.014, 0.014, 0.50, 12, pos_gd=(0.0, 0.52, 0.0), rot_gd=(0.0, 0.0, math.pi * 0.5), mat_idx=2)
    for gx in (-0.24, 0.24):
        _add_cyl_gd(bm_cyc, 0.018, 0.020, 0.11, 14, pos_gd=(gx, 0.57, 0.0), mat_idx=3)
        for rk in range(4):
            _add_torus_gd(bm_cyc, 0.0195, 0.0018, 14, 5, pos_gd=(gx, 0.535 + rk * 0.022, 0.0), mat_idx=2)
        _add_sphere_gd(bm_cyc, 0.020, 10, 6, pos_gd=(gx, 0.625, 0.0), mat_idx=3)
        _add_cyl_gd(bm_cyc, 0.0065, 0.0065, 0.012, 10, pos_gd=(gx + 0.010, 0.615, -0.016), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=4)
    cyc_obj = _add_mesh_obj("R66_CyclicPivot", bm_cyc, mat=[mat_struct, mat_chrome, mat_dark, mat_rubber, mat_red], parent=ck, loc=tuple(gd_vec_to_bl((0.0, -0.24, -0.26))))
    struct_uv_jobs.append((cyc_obj, 0, "vinyl"))

    # Pilot Collective (left side of right pilot seat: ck=(+0.04, -0.10, 0.04))
    bm_col = bmesh.new()
    _add_cyl_gd(bm_col, 0.028, 0.034, 0.045, 12, pos_gd=(0.0, -0.012, 0.0), mat_idx=0)
    _add_cyl_gd(bm_col, 0.013, 0.017, 0.44, 12, pos_gd=(0.0, 0.0, -0.22), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=1)
    _add_cyl_gd(bm_col, 0.022, 0.022, 0.018, 14, pos_gd=(0.0, 0.0, -0.39), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=2)
    col_obj = _add_mesh_obj("R66_CollectivePivot", bm_col, mat=[mat_struct, mat_dark, mat_chrome], parent=ck, loc=tuple(gd_vec_to_bl((0.04, -0.10, 0.04))))
    struct_uv_jobs.append((col_obj, 0, "vinyl"))

    bm_grip = bmesh.new()
    _add_cyl_gd(bm_grip, 0.022, 0.022, 0.11, 16, rot_gd=(math.pi * 0.5, 0, 0), mat_idx=0)
    for k in range(4):
        _add_torus_gd(bm_grip, 0.0225, 0.0024, 16, 4, pos_gd=(0.0, 0.0, -0.042 + k * 0.026), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=0)
    _add_rbox_gd(bm_grip, 0.052, 0.042, 0.058, 0.010, pos_gd=(0.0, 0.020, -0.072), mat_idx=1)
    _add_sphere_gd(bm_grip, 0.006, 8, 6, pos_gd=(-0.014, 0.042, -0.072), mat_idx=2)
    _add_mesh_obj("R66_TwistGripPivot", bm_grip, mat=[mat_rubber, mat_dark, mat_red], parent=col_obj, loc=tuple(gd_vec_to_bl((0.0, 0.0, -0.44))))

    # Pilot Anti-Torque Pedals (x = 0.26 ± 0.12 = 0.14, 0.38; y=-0.18, z=-0.74)
    for tag, px in (("L", 0.14), ("R", 0.38)):
        bm_ped = bmesh.new()
        _add_rbox_gd(bm_ped, 0.078, 0.110, 0.018, 0.005, mat_idx=0)
        for tk in range(4):
            _add_rbox_gd(bm_ped, 0.062, 0.011, 0.005, 0.001, pos_gd=(0.0, -0.034 + tk * 0.022, 0.010), mat_idx=1)
        _add_cyl_gd(bm_ped, 0.009, 0.009, 0.12, 8, pos_gd=(0.0, -0.055, 0.025), mat_idx=1)
        _add_mesh_obj(f"R66_Pedal_{tag}", bm_ped, mat=[mat_dark, mat_steel], parent=ck, loc=tuple(gd_vec_to_bl((px, -0.18, -0.74))), rot=tuple(gd_yxz_to_bl_rot(-0.48, 0.0, 0.0)))

    # =========================================================================
    # 6. NON-OVERLAPPING UV PACKING FOR ALL R66_CockpitStruct MESHES
    # =========================================================================
    if extra_struct_uv_jobs:
        struct_uv_jobs.extend(extra_struct_uv_jobs)
    by_region = {}
    for obj, mat_idx, rkey in struct_uv_jobs:
        by_region.setdefault(rkey, []).append((obj, mat_idx))

    struct_objs = []
    seen_objs = set()
    skip_ao_names = {"R66_FrontDashboard", "R66_Pedestal", "R66_Partition", "R66_InteriorHull"}
    bpy.context.tool_settings.mesh_select_mode = (False, False, True)
    for rkey, items in by_region.items():
        base_rect = STRUCT_REGIONS[rkey]
        rects = W.allocate_grid_rects(base_rect, len(items), margin=0.010)
        for (obj, mat_idx), rect in zip(items, rects):
            W.pack_islands_into_rect(
                obj, rect[0], rect[1], rect[2], rect[3],
                angle_limit_deg=26.0, island_margin=0.016,
                face_filter=lambda f, mi=mat_idx: f.material_index == mi,
            )
            if obj.name not in seen_objs:
                seen_objs.add(obj.name)
                if obj.name not in skip_ao_names:
                    struct_objs.append(obj)

    # Pack any untextured solid-material faces on AO-baked struct_objs into dedicated top margin [0.01, 0.968, 0.99, 0.996]
    for obj in struct_objs:
        has_extra = any(m != mat_struct for m in obj.data.materials)
        if has_extra:
            W.pack_islands_into_rect(
                obj, 0.01, 0.968, 0.99, 0.996,
                angle_limit_deg=26.0, island_margin=0.014,
                face_filter=lambda f, ms=mat_struct, mats_l=obj.data.materials: mats_l[f.material_index] != ms,
            )

    return {
        "cockpit_root": ck,
        "struct_objs": struct_objs,
        "panel_objs": panel_objs,
    }
