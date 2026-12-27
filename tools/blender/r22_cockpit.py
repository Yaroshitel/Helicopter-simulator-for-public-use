"""Builds the Robinson R22 Beta II interactive 3D cockpit in Blender 4.2:
- R22_PilotCockpit at CK_ORIGIN_BL = (0.0, 0.56, 0.80)
- R22_FrontDashboard (0.48m x 0.34m) with 15 recessed analog/digital dials, top ann strip,
  9 toggle switches (red-guarded clutch), and rotating R22_KeyBarrel
- R22_Pedestal (0.24m x 0.34m) with Garmin GTR 225 / GTX 335 / GMA 350H / GTN 650Xi bezels,
  R22_MixKnob, R22_CarbKnob, R22_FuelValve, R22_RotorBrakeT
- Authentic Robinson teetering T-bar cyclic (R22_CyclicPivot), dual collective levers
  (R22_CollectivePivot) + throttle twist grip (R22_TwistGripPivot), dual pedals (R22_Pedal_L/R)
- 2 tan stitched leather chairs (R22_Chair_Pilot, R22_Chair_Student — never "seat" or "bulkhead"),
  R22_Partition with Halon extinguisher, David Clark headset, CB bank & placard.
"""

from __future__ import annotations

import math
import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

import cockpit_common as CC
import heli_lib as H
import heli_weathered_tex as W


# ---------------------------------------------------------------------------
# ATLAS & COORDINATE CONSTANTS
# ---------------------------------------------------------------------------

STRUCT_REGIONS = {
    "charcoal": (0.00, 0.50, 0.50, 1.00),
    "tan":      (0.50, 0.50, 1.00, 1.00),
    "vinyl":    (0.00, 0.00, 0.34, 0.50),
    "quilt":    (0.34, 0.00, 0.67, 0.50),
    "carpet":   (0.67, 0.00, 1.00, 0.50),
}

PANEL_ATLAS_W = 2048
PANEL_ATLAS_H = 1024
PANEL_RECTS_PX = {
    "front":        (16,   16,   1040, 740),
    "pedestal":     (1072, 16,   1584, 740),
    "cb_bank":      (1616, 16,   2032, 360),
    "placard_lim":  (16,   772,  680,  900),
    "placard_rear": (712,  772,  1376, 900),
    "placard_caut": (1408, 772,  2032, 900),
}


def get_panel_uv_rect(name: str) -> tuple[float, float, float, float]:
    return CC.get_panel_uv_rect_from_px(PANEL_RECTS_PX, PANEL_ATLAS_W, PANEL_ATLAS_H, name)


# Spec §5.1: cam_seat = (0.20, 0.40, -0.56), model_y = -0.92 -> seat_model = (0.20, 1.32, -0.56)
# ck_gd = (0.0, 1.32 - 0.52, -0.56) = (0.0, 0.80, -0.56) -> CK_ORIGIN_BL = (0.0, 0.56, 0.80)
CK_ORIGIN_BL = Vector((0.0, 0.56, 0.80))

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


def _add_faceplate_with_cutouts(dst, w, h, key, circles=(), rects=(), thickness=0.003, mat_idx=0, xf_parent=None, base_z=0.0004):
    CC._add_faceplate_with_cutouts(
        dst, w, h, key, circles=circles, rects=rects, thickness=thickness,
        mat_idx=mat_idx, xf_parent=xf_parent, base_z=base_z, uv_rect_fn=get_panel_uv_rect,
    )


def _add_stepped_faceplate_with_cutouts(dst, w, h, key, subplates, circles=(), rects=(), thickness=0.003, mat_panel=0, mat_bevel=2, mat_steel=3, xf_parent=None, add_fasteners=True):
    CC._add_stepped_faceplate_with_cutouts(
        dst, w, h, key, subplates, circles=circles, rects=rects, thickness=thickness,
        mat_panel=mat_panel, mat_bevel=mat_bevel, mat_steel=mat_steel,
        xf_parent=xf_parent, add_fasteners=add_fasteners, uv_rect_fn=get_panel_uv_rect,
    )


# ---------------------------------------------------------------------------
# MAIN R22 PILOT COCKPIT BUILDER
# ---------------------------------------------------------------------------

def build_r22_cockpit(mats: dict, extra_struct_uv_jobs: list | None = None) -> dict:
    mat_struct = mats["struct"]
    mat_panels = mats["panels"]
    mat_dark = mats["dark"]
    mat_steel = mats["steel"]
    mat_chrome = mats["chrome"]
    mat_red = mats["red"]
    mat_yellow = mats["yellow"]
    mat_white = mats["white"]
    mat_brass = mats["brass"]
    mat_gglass = mats["gauge_glass"]
    mat_visor = mats["visor_smoke"]

    ck = H.make_empty("R22_PilotCockpit", loc=tuple(CK_ORIGIN_BL))

    anchors_spec = {
        "Front":    ((0.0,  0.24, -0.62), (-0.22, 0.0, 0.0)),
        "Pedestal": ((0.0, -0.06, -0.54), (-0.42, 0.0, 0.0)),
    }
    anchors = {}
    anchor_xfs = {}
    for k, (pos_ck, rot_gd) in anchors_spec.items():
        xf = gd_yxz_to_bl_mat4(pos_ck, rot_gd)
        rot_bl = gd_yxz_to_bl_rot(*rot_gd)
        anchors[k] = H.make_empty(f"R22_PanelAnchor_{k}", loc=tuple(gd_vec_to_bl(pos_ck)), rot=tuple(rot_bl), parent=ck)
        anchor_xfs[k] = xf

    struct_uv_jobs = []
    panel_objs = []

    # =========================================================================
    # 1. COCKPIT TUB, CARPET FLOOR, HEEL MATS, SILLS, OVERHEAD BOW & DOME
    # =========================================================================
    bm_tub = bmesh.new()
    pz = -0.62
    # Aviation carpet floor pan (z_bl = 0.50 -> y_ck = -0.30)
    _add_rbox_gd(bm_tub, 0.96, 0.036, 1.32, 0.008, pos_gd=(0.0, -0.31, pz + 0.52), mat_idx=2)
    # Ribbed rubber heel wear mats under pilot (+0.20) and student (-0.20) pedals
    for hx in (-0.20, 0.20):
        _add_rbox_gd(bm_tub, 0.24, 0.010, 0.34, 0.004, pos_gd=(hx, -0.288, pz + 0.14), mat_idx=1)
        for tk in range(4):
            _add_rbox_gd(bm_tub, 0.20, 0.004, 0.008, 0.0, pos_gd=(hx, -0.282, pz + 0.02 + tk * 0.075), mat_idx=4)
    # Forward footwell under-console enclosure & center console tunnel
    _add_rbox_gd(bm_tub, 0.72, 0.26, 0.05, 0.010, pos_gd=(0.0, -0.18, pz - 0.16), mat_idx=1)
    _add_rbox_gd(bm_tub, 0.22, 0.14, 0.58, 0.014, pos_gd=(0.0, -0.24, pz + 0.28), mat_idx=0)
    # Side door kick-trim sills, armrests & chrome latches
    for sd in (-1.0, 1.0):
        _add_rbox_gd(bm_tub, 0.050, 0.14, 0.96, 0.012, pos_gd=(sd * 0.48, -0.22, pz + 0.52), mat_idx=1)
        _add_rbox_gd(bm_tub, 0.052, 0.038, 0.34, 0.012, pos_gd=(sd * 0.48, 0.00, pz + 0.58), mat_idx=5)
        _add_rbox_gd(bm_tub, 0.018, 0.022, 0.08, 0.004, pos_gd=(sd * 0.47, 0.08, pz + 0.36), mat_idx=4)
    # Overhead cabin headliner trim bow & dome housing
    _add_rbox_gd(bm_tub, 0.72, 0.026, 0.18, 0.010, pos_gd=(0.0, 0.84, pz + 0.48), mat_idx=3)
    xf_df = gd_yxz_to_bl_mat4((0.0, 0.825, pz + 0.48))
    _add_cyl_gd(bm_tub, 0.030, 0.036, 0.020, 14, mat_idx=6, xf_parent=xf_df)
    _add_torus_gd(bm_tub, 0.029, 0.0025, 14, 6, pos_gd=(0.0, -0.010, 0.0), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=4, xf_parent=xf_df)
    # Braided avionics loom behind center console
    _add_tube_gd(bm_tub, [(0.0, -0.26, pz + 0.08), (0.04, -0.08, pz - 0.06), (0.04, 0.20, pz - 0.08)], 0.0065, 8, mat_idx=6)

    # mat slots: 0=charcoal, 1=vinyl, 2=carpet, 3=quilt, 4=steel, 5=tan, 6=dark
    tub_obj = _add_mesh_obj("R22_CockpitTub", bm_tub, mat=[mat_struct, mat_struct, mat_struct, mat_struct, mat_steel, mat_struct, mat_dark], parent=ck)
    struct_uv_jobs.extend([(tub_obj, 0, "charcoal"), (tub_obj, 1, "vinyl"), (tub_obj, 2, "carpet"), (tub_obj, 3, "quilt"), (tub_obj, 5, "tan")])

    bm_dlens = bmesh.new()
    _add_sphere_gd(bm_dlens, 0.024, 12, 8, pos_gd=(0.0, -0.010, 0.0), mat_idx=0)
    _add_mesh_obj("R22_DomeLens", bm_dlens, mat=mat_white, parent=ck, loc=tuple(gd_vec_to_bl((0.0, 0.825, pz + 0.48))))

    for tag, sd in (("L", -1.0), ("R", 1.0)):
        bm_vis = bmesh.new()
        _add_rbox_gd(bm_vis, 0.22, 0.068, 0.003, 0.001, mat_idx=0)
        _add_mesh_obj(f"R22_SunVisor_{tag}", bm_vis, mat=mat_visor, parent=ck,
                      loc=tuple(gd_vec_to_bl((sd * 0.20, 0.77, pz + 0.28))),
                      rot=tuple(gd_yxz_to_bl_rot(0.70, -sd * 0.12, 0.0)))

    # =========================================================================
    # 2. FRONT DASHBOARD (0.48m x 0.34m): 15 ANALOG DIALS + ANN STRIP + SWITCHES + KEY
    # =========================================================================
    front_gauges = [
        ("tach",  -0.178,  0.088, 0.032),
        ("asi",   -0.098,  0.088, 0.032),
        ("ai",    -0.018,  0.088, 0.034),
        ("galt",   0.062,  0.088, 0.032),
        ("map",   -0.178,  0.012, 0.031),
        ("vsi",   -0.098,  0.012, 0.031),
        ("clk",   -0.018,  0.012, 0.028),
        ("hobbs",  0.062,  0.012, 0.028),
        ("oilt",   0.138,  0.100, 0.021),
        ("oilp",   0.198,  0.100, 0.021),
        ("cht",    0.138,  0.048, 0.021),
        ("cat",    0.198,  0.048, 0.021),
        ("fuelm",  0.138, -0.004, 0.021),
        ("fuela",  0.198, -0.004, 0.021),
        ("amm",    0.168, -0.056, 0.021),
    ]
    front_circles = [(gx, gy, gr * 0.98) for _, gx, gy, gr in front_gauges]
    front_rects = [(0.0, 0.146, 0.432, 0.022)]
    front_subplates = [
        (-0.220,  0.160, 0.440, 0.028, 0.0045),
        (-0.224,  0.126, 0.324, 0.162, 0.0052),
        ( 0.106,  0.126, 0.118, 0.214, 0.0052),
        (-0.224, -0.088, 0.448, 0.066, 0.0048),
    ]

    bm_front = bmesh.new()
    bm_front_gl = bmesh.new()
    xf_f = anchor_xfs["Front"]
    # mat slots: 0=panels, 1=struct(charcoal), 2=struct(vinyl), 3=dark, 4=steel, 5=yellow, 6=red
    _add_stepped_faceplate_with_cutouts(
        bm_front, 0.48, 0.34, "front", front_subplates,
        circles=front_circles, rects=front_rects, thickness=0.003,
        mat_panel=0, mat_bevel=3, mat_steel=4, xf_parent=xf_f,
    )
    # Console instrument housing & contoured stitched glare shield
    _add_rbox_gd(bm_front, 0.51, 0.37, 0.14, 0.016, pos_gd=(0.0, 0.0, -0.074), mat_idx=1, xf_parent=xf_f)
    gs_w, gs_d, gs_y = 0.53, 0.19, 0.34 * 0.5 + 0.020
    xf_gs = xf_f @ gd_yxz_to_bl_mat4((0.0, gs_y, 0.018))
    _add_rbox_gd(bm_front, 0.51, 0.018, 0.055, 0.004, pos_gd=(0.0, 0.34 * 0.5 + 0.010, -0.012), mat_idx=2, xf_parent=xf_f)
    _add_rbox_gd(bm_front, gs_w, 0.026, gs_d, 0.012, pos_gd=(0.0, 0.0, 0.0), rot_gd=(0.06, 0.0, 0.0), mat_idx=2, xf_parent=xf_gs)
    _add_cyl_gd(bm_front, 0.010, 0.010, gs_w - 0.02, 12, pos_gd=(0.0, -0.003, gs_d * 0.47), rot_gd=(0.0, 0.0, math.pi * 0.5), mat_idx=2, xf_parent=xf_gs)

    # Wet compass + limitations placard on glare shield
    xf_ki = xf_f @ gd_yxz_to_bl_mat4((0.17, 0.34 * 0.5 + 0.044, 0.036))
    _add_cyl_gd(bm_front, 0.022, 0.024, 0.030, 14, pos_gd=(0, -0.008, 0), mat_idx=3, xf_parent=xf_ki)
    _add_sphere_gd(bm_front, 0.018, 12, 8, pos_gd=(0, 0.006, 0), mat_idx=3, xf_parent=xf_ki)
    xf_pl = xf_f @ gd_yxz_to_bl_mat4((-0.11, 0.34 * 0.5 + 0.032, 0.075), (-0.55, 0, 0))
    _add_faceplate_with_cutouts(bm_front, 0.16, 0.034, "placard_lim", thickness=0.003, mat_idx=0, xf_parent=xf_pl)

    # 15 Gauge Bezels + Recessed Glass
    for gid, gx, gy, gr in front_gauges:
        _add_gauge_bezel_gd(bm_front, bm_front_gl, gx, gy, gr, gid, xf_f, mat_dark=3, mat_steel=4, z_off=0.0052)

    # Annunciator strip surround bezel
    _add_rbox_gd(bm_front, 0.440, 0.003, 0.005, 0.0005, pos_gd=(0.0, 0.146 + 0.013, 0.0070), mat_idx=3, xf_parent=xf_f)
    _add_rbox_gd(bm_front, 0.440, 0.003, 0.005, 0.0005, pos_gd=(0.0, 0.146 - 0.013, 0.0070), mat_idx=3, xf_parent=xf_f)

    # 9 Interactive Toggle Switches (clutch guarded + 8 switches)
    sw_specs = [
        ("clutch", -0.200, True,  mat_red),
        ("batt",   -0.156, False, mat_yellow),
        ("alt",    -0.112, False, mat_yellow),
        ("avion",  -0.068, False, mat_white),
        ("gov",    -0.024, False, mat_white),
        ("strobe",  0.020, False, mat_red),
        ("nav",     0.064, False, mat_white),
        ("ldg",     0.108, False, mat_white),
        ("dome",    0.152, False, mat_white),
    ]
    for cid, sx, grd, tmat in sw_specs:
        _add_toggle_hardware(bm_front, (sx, -0.118, 0.0055), 0.76, grd, xf_f, 3, 4, 5, 6, include_lever_static=False)
        _create_toggle_lever_obj(f"R22_Sw_{cid}", (sx, -0.118, 0.0055), 0.76, tmat, anchors["Front"], mat_steel)
        if grd:
            _create_guard_obj(f"R22_Guard_{cid}", (sx, -0.118, 0.0055), 0.76, mat_red, anchors["Front"])

    # Rotating Ignition Key Barrel (R22_KeyBarrel) at (+0.204, -0.114)
    _add_cyl_gd(bm_front, 0.015, 0.016, 0.004, 16, pos_gd=(0.204, -0.114, 0.0068), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=3, xf_parent=xf_f)
    _add_cyl_gd(bm_front, 0.012, 0.013, 0.008, 6,  pos_gd=(0.204, -0.114, 0.0096), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=4, xf_parent=xf_f)

    bm_key = bmesh.new()
    _add_rbox_gd(bm_key, 0.009, 0.026, 0.0045, 0.0015, pos_gd=(0.0, 0.003, 0.008), mat_idx=0)
    _add_torus_gd(bm_key, 0.0065, 0.0012, 12, 6, pos_gd=(0.0, -0.013, 0.012), mat_idx=1)
    _add_rbox_gd(bm_key, 0.012, 0.020, 0.0025, 0.001, pos_gd=(0.0, -0.026, 0.013), mat_idx=2)
    _add_mesh_obj("R22_KeyBarrel", bm_key, mat=[mat_brass, mat_chrome, mat_red], parent=anchors["Front"], loc=tuple(gd_vec_to_bl((0.204, -0.114, 0.014))))

    front_obj = _add_mesh_obj("R22_FrontDashboard", bm_front, mat=[mat_panels, mat_struct, mat_struct, mat_dark, mat_steel, mat_yellow, mat_red], parent=ck)
    _add_mesh_obj("R22_GaugeGlass_Front", bm_front_gl, mat=mat_gglass, parent=ck)
    struct_uv_jobs.extend([(front_obj, 1, "charcoal"), (front_obj, 2, "vinyl")])
    panel_objs.append(front_obj)

    for child in list(anchors["Front"].children):
        m_local = xf_f @ Matrix.Translation(child.location) @ child.rotation_euler.to_matrix().to_4x4()
        child.parent = ck
        child.location = m_local.translation
        child.rotation_euler = m_local.to_euler('XYZ')

    # =========================================================================
    # 3. GARMIN AVIONICS PEDESTAL (0.24m x 0.34m) + PULL KNOBS / FUEL VALVE / ROTOR BRAKE
    # =========================================================================
    ped_rects = [
        (0.0,  0.128, 0.172, 0.036),  # GTR 225
        (0.0,  0.076, 0.172, 0.030),  # GTX 335
        (0.0,  0.032, 0.172, 0.022),  # GMA 350H
        (0.0, -0.028, 0.172, 0.056),  # GTN 650Xi
    ]
    ped_subplates = [
        (-0.106,  0.156, 0.212, 0.220, 0.0045),
        (-0.106, -0.074, 0.212, 0.088, 0.0045),
    ]
    bm_ped = bmesh.new()
    bm_ped_gl = bmesh.new()
    xf_p = anchor_xfs["Pedestal"]
    _add_stepped_faceplate_with_cutouts(
        bm_ped, 0.24, 0.34, "pedestal", ped_subplates,
        circles=[], rects=ped_rects, thickness=0.003,
        mat_panel=0, mat_bevel=2, mat_steel=3, xf_parent=xf_p,
    )
    _add_rbox_gd(bm_ped, 0.26, 0.36, 0.15, 0.014, pos_gd=(0.0, 0.0, -0.078), mat_idx=1, xf_parent=xf_p)
    # 3D Avionics Bezels + Knobs + Glass
    for (_, cy, rw, rh) in ped_rects:
        _add_mfd_bezel_gd(bm_ped, bm_ped_gl, 0.0, cy, rw, rh, xf_p, mat_dark=2, mat_steel=3, mat_pip=3, z_off=0.0045, osb_per_side=0, bottom_softkeys=0, corner_knobs=False, dual_knobs=False)
    for ky in (0.128, 0.076, -0.028):
        _add_rotary_static(bm_ped, (-0.092, ky, 0.006), 0.007, 0.1, False, False, xf_p, 2, 3, 4)
        _add_rotary_static(bm_ped, ( 0.092, ky, 0.006), 0.007, -0.2, False, False, xf_p, 2, 3, 4)

    # Collar sockets for MixKnob, CarbKnob, FuelValve, RotorBrakeT
    for kx, ky in ((-0.062, -0.102), (0.062, -0.102), (-0.062, -0.146), (0.062, -0.146)):
        _add_cyl_gd(bm_ped, 0.011, 0.012, 0.006, 14, pos_gd=(kx, ky, 0.0070), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=3, xf_parent=xf_p)

    # Animated Pedestal Controls (parented to anchors["Pedestal"] then reparented to ck)
    # R22_MixKnob (red vernier pull)
    bm_mix = bmesh.new()
    _add_cyl_gd(bm_mix, 0.0042, 0.0042, 0.036, 10, pos_gd=(0, 0, -0.012), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=0)
    _add_cyl_gd(bm_mix, 0.013, 0.014, 0.014, 14, pos_gd=(0, 0, 0.008), rot_gd=(math.pi * 0.5, 0, 0), bevel=0.002, mat_idx=1)
    _add_mesh_obj("R22_MixKnob", bm_mix, mat=[mat_chrome, mat_red], parent=anchors["Pedestal"], loc=tuple(gd_vec_to_bl((-0.062, -0.102, 0.014))))

    # R22_CarbKnob (knurled pull)
    bm_carb = bmesh.new()
    _add_cyl_gd(bm_carb, 0.0042, 0.0042, 0.036, 10, pos_gd=(0, 0, -0.012), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=0)
    _add_cyl_gd(bm_carb, 0.013, 0.014, 0.014, 14, pos_gd=(0, 0, 0.008), rot_gd=(math.pi * 0.5, 0, 0), bevel=0.002, mat_idx=1)
    _add_mesh_obj("R22_CarbKnob", bm_carb, mat=[mat_chrome, mat_dark], parent=anchors["Pedestal"], loc=tuple(gd_vec_to_bl((0.062, -0.102, 0.014))))

    # R22_FuelValve (rotating red lever)
    bm_fv = bmesh.new()
    _add_cyl_gd(bm_fv, 0.006, 0.006, 0.012, 12, pos_gd=(0, 0, 0.004), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=0)
    _add_rbox_gd(bm_fv, 0.012, 0.038, 0.011, 0.003, pos_gd=(0, 0.012, 0.009), mat_idx=1)
    _add_mesh_obj("R22_FuelValve", bm_fv, mat=[mat_chrome, mat_red], parent=anchors["Pedestal"], loc=tuple(gd_vec_to_bl((-0.062, -0.146, 0.012))))

    # R22_RotorBrakeT (red T-handle pull)
    bm_rb = bmesh.new()
    _add_cyl_gd(bm_rb, 0.0044, 0.0044, 0.042, 10, pos_gd=(0, 0, -0.014), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=0)
    _add_rbox_gd(bm_rb, 0.042, 0.012, 0.012, 0.003, pos_gd=(0, 0, 0.009), mat_idx=1)
    _add_mesh_obj("R22_RotorBrakeT", bm_rb, mat=[mat_chrome, mat_red], parent=anchors["Pedestal"], loc=tuple(gd_vec_to_bl((0.062, -0.146, 0.014))))

    ped_obj = _add_mesh_obj("R22_Pedestal", bm_ped, mat=[mat_panels, mat_struct, mat_dark, mat_steel, mat_white], parent=ck)
    _add_mesh_obj("R22_GaugeGlass_Ped", bm_ped_gl, mat=mat_gglass, parent=ck)
    struct_uv_jobs.append((ped_obj, 1, "charcoal"))
    panel_objs.append(ped_obj)

    for child in list(anchors["Pedestal"].children):
        m_local = xf_p @ Matrix.Translation(child.location) @ child.rotation_euler.to_matrix().to_4x4()
        child.parent = ck
        child.location = m_local.translation
        child.rotation_euler = m_local.to_euler('XYZ')

    # =========================================================================
    # 4. ROBINSON T-BAR TEETERING CYCLIC, DUAL COLLECTIVES + TWIST GRIP, PEDALS
    # =========================================================================
    # R22_CyclicPivot at ck-rel (0.0, -0.22, -0.20) -> Blender (0.0, 0.76, 0.58)
    bm_cyc = bmesh.new()
    _add_cyl_gd(bm_cyc, 0.028, 0.048, 0.08, 14, pos_gd=(0.0, 0.022, 0.0), mat_idx=0)
    _add_torus_gd(bm_cyc, 0.048, 0.0035, 16, 6, pos_gd=(0.0, 0.002, 0.0), mat_idx=1)
    _add_cyl_gd(bm_cyc, 0.016, 0.020, 0.34, 12, pos_gd=(0.0, 0.19, 0.0), mat_idx=2)
    # Robinson Y/T-bar cross-arm + center teetering pivot collar
    _add_cyl_gd(bm_cyc, 0.013, 0.013, 0.40, 10, pos_gd=(0.01, 0.36, 0.0), rot_gd=(0.0, 0.0, math.pi * 0.5), mat_idx=2)
    _add_cyl_gd(bm_cyc, 0.020, 0.020, 0.040, 12, pos_gd=(0.0, 0.36, 0.0), mat_idx=1)
    for gx in (-0.18, 0.20):
        _add_cyl_gd(bm_cyc, 0.018, 0.016, 0.10, 14, pos_gd=(gx, 0.41, 0.0), mat_idx=2)
        for rk in range(4):
            _add_torus_gd(bm_cyc, 0.0175, 0.0018, 14, 5, pos_gd=(gx, 0.378 + rk * 0.020, 0.0), mat_idx=1)
        _add_sphere_gd(bm_cyc, 0.018, 10, 6, pos_gd=(gx, 0.460, 0.0), mat_idx=2)
        _add_cyl_gd(bm_cyc, 0.0055, 0.0055, 0.010, 10, pos_gd=(gx + 0.009, 0.452, -0.014), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=3)
        _add_cyl_gd(bm_cyc, 0.0065, 0.0050, 0.010, 8, pos_gd=(gx - 0.005, 0.470, 0.005), mat_idx=1)
    cyc_obj = _add_mesh_obj("R22_CyclicPivot", bm_cyc, mat=[mat_struct, mat_chrome, mat_dark, mat_red], parent=ck, loc=tuple(gd_vec_to_bl((0.0, -0.22, -0.20))))
    struct_uv_jobs.append((cyc_obj, 0, "vinyl"))

    # Dual Collective Levers (R22_CollectivePivot) + Pilot Twist Grip (R22_TwistGripPivot)
    # Pilot right seat is +0.20 -> pilot left-hand collective is at x = -0.02; student left-hand collective at x = -0.38
    bm_col = bmesh.new()
    _add_cyl_gd(bm_col, 0.014, 0.014, 0.38, 10, pos_gd=(-0.18, 0.0, 0.0), rot_gd=(0.0, 0.0, math.pi * 0.5), mat_idx=0)
    for cx in (0.0, -0.36):
        _add_cyl_gd(bm_col, 0.026, 0.032, 0.04, 12, pos_gd=(cx, -0.010, 0.0), mat_idx=0)
        _add_cyl_gd(bm_col, 0.012, 0.015, 0.36, 12, pos_gd=(cx, 0.0, -0.18), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=1)
        _add_cyl_gd(bm_col, 0.019, 0.019, 0.018, 12, pos_gd=(cx, 0.0, -0.32), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=2)
    # Static grip on student left collective
    _add_cyl_gd(bm_col, 0.019, 0.019, 0.10, 14, pos_gd=(-0.36, 0.0, -0.39), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=1)
    col_obj = _add_mesh_obj("R22_CollectivePivot", bm_col, mat=[mat_struct, mat_dark, mat_chrome], parent=ck, loc=tuple(gd_vec_to_bl((-0.02, -0.18, 0.04))))
    struct_uv_jobs.append((col_obj, 0, "vinyl"))

    bm_grip = bmesh.new()
    _add_cyl_gd(bm_grip, 0.020, 0.020, 0.10, 16, rot_gd=(math.pi * 0.5, 0, 0), mat_idx=0)
    for k in range(4):
        _add_torus_gd(bm_grip, 0.0205, 0.0022, 16, 4, pos_gd=(0.0, 0.0, -0.038 + k * 0.024), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=0)
    _add_rbox_gd(bm_grip, 0.046, 0.038, 0.052, 0.008, pos_gd=(0.0, 0.018, -0.068), mat_idx=0)
    _add_cyl_gd(bm_grip, 0.0045, 0.0045, 0.014, 8, pos_gd=(0.013, 0.038, -0.066), mat_idx=1)
    _add_sphere_gd(bm_grip, 0.0055, 8, 6, pos_gd=(-0.012, 0.038, -0.068), mat_idx=2)
    _add_mesh_obj("R22_TwistGripPivot", bm_grip, mat=[mat_dark, mat_chrome, mat_red], parent=col_obj, loc=tuple(gd_vec_to_bl((0.0, 0.0, -0.39))))

    # Dual Anti-Torque Pedals at both pilot (+0.20±0.09) and student (-0.20±0.09) stations
    for tag, xs_pair in (("L", (0.11, -0.29)), ("R", (0.29, -0.11))):
        bm_ped_p = bmesh.new()
        for px_rel in xs_pair:
            dx = px_rel - xs_pair[0]
            _add_rbox_gd(bm_ped_p, 0.072, 0.105, 0.018, 0.005, pos_gd=(dx, 0.0, 0.0), mat_idx=0)
            for tk in range(4):
                _add_rbox_gd(bm_ped_p, 0.058, 0.010, 0.004, 0.001, pos_gd=(dx, -0.032 + tk * 0.021, 0.010), mat_idx=1)
            _add_cyl_gd(bm_ped_p, 0.009, 0.009, 0.11, 8, pos_gd=(dx, -0.05, 0.025), mat_idx=1)
        _add_mesh_obj(f"R22_Pedal_{tag}", bm_ped_p, mat=[mat_dark, mat_steel], parent=ck,
                      loc=tuple(gd_vec_to_bl((xs_pair[0], -0.22, -0.58))),
                      rot=tuple(gd_yxz_to_bl_rot(-0.46, 0.0, 0.0)))

    # =========================================================================
    # 5. TWO TAN LEATHER/VINYL STITCHED CHAIRS & AFT PARTITION
    #    (NEVER use "seat" or "bulkhead" in mesh names!)
    # =========================================================================
    for tag, cx in (("Pilot", 0.20), ("Student", -0.20)):
        bm_ch = bmesh.new()
        xf_ch = gd_yxz_to_bl_mat4((cx, -0.24, 0.14))
        _add_rbox_gd(bm_ch, 0.36, 0.07, 0.36, 0.020, pos_gd=(0.0, 0.06, 0.0), mat_idx=0, xf_parent=xf_ch)
        _add_rbox_gd(bm_ch, 0.35, 0.48, 0.08, 0.022, pos_gd=(0.0, 0.32, 0.16), rot_gd=(-0.14, 0.0, 0.0), mat_idx=0, xf_parent=xf_ch)
        _add_rbox_gd(bm_ch, 0.22, 0.16, 0.07, 0.018, pos_gd=(0.0, 0.62, 0.21), rot_gd=(-0.08, 0.0, 0.0), mat_idx=0, xf_parent=xf_ch)
        for sd in (-1.0, 1.0):
            _add_rbox_gd(bm_ch, 0.045, 0.055, 0.34, 0.014, pos_gd=(sd * 0.16, 0.09, 0.0), mat_idx=0, xf_parent=xf_ch)
            _add_rbox_gd(bm_ch, 0.045, 0.42, 0.08, 0.014, pos_gd=(sd * 0.16, 0.30, 0.14), rot_gd=(-0.14, 0.0, 0.0), mat_idx=0, xf_parent=xf_ch)
        # Stitching ribs & 4-point harness straps
        for sy in (-0.08, 0.08, 0.24):
            _add_rbox_gd(bm_ch, 0.28, 0.005, 0.010, 0.0, pos_gd=(0.0, 0.22 + sy * 0.6, 0.115), mat_idx=1, xf_parent=xf_ch)
        for sd in (-1.0, 1.0):
            _add_tube_gd(bm_ch, [(sd * 0.08, 0.56, 0.18), (sd * 0.04, 0.12, -0.10)], 0.011, 6, mat_idx=1, xf_parent=xf_ch)
        _add_cyl_gd(bm_ch, 0.032, 0.032, 0.014, 14, pos_gd=(0.0, 0.12, -0.12), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=2, xf_parent=xf_ch)
        _add_cyl_gd(bm_ch, 0.014, 0.014, 0.016, 10, pos_gd=(0.0, 0.12, -0.122), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=3, xf_parent=xf_ch)
        ch_obj = _add_mesh_obj(f"R22_Chair_{tag}", bm_ch, mat=[mat_struct, mat_dark, mat_chrome, mat_red], parent=ck)
        struct_uv_jobs.append((ch_obj, 0, "tan"))

    # Aft Partition (at ck-rel z = +0.62 -> y_bl = -0.06, inside cab_stations)
    bm_part = bmesh.new()
    bh_z = 0.62
    _add_rbox_gd(bm_part, 0.96, 0.58, 0.06, 0.016, pos_gd=(0.0, 0.00, bh_z), mat_idx=1)
    _add_rbox_gd(bm_part, 0.84, 0.56, 0.06, 0.016, pos_gd=(0.0, 0.56, bh_z), mat_idx=2)
    _add_rbox_gd(bm_part, 0.22, 1.06, 0.14, 0.020, pos_gd=(0.0, 0.28, bh_z - 0.05), mat_idx=3)
    # Halon extinguisher (starboard aft)
    _add_cyl_gd(bm_part, 0.044, 0.044, 0.26, 14, pos_gd=(0.30, 0.18, bh_z - 0.05), mat_idx=5)
    _add_cyl_gd(bm_part, 0.014, 0.018, 0.05, 10, pos_gd=(0.30, 0.33, bh_z - 0.05), mat_idx=6)
    # David Clark aviation headset (port upper)
    for hx in (-0.34, -0.24):
        _add_cyl_gd(bm_part, 0.036, 0.038, 0.030, 12, pos_gd=(hx, 0.54, bh_z - 0.05), rot_gd=(0, 0, math.pi * 0.5), mat_idx=4)
    _add_tube_gd(bm_part, [(-0.34, 0.58, bh_z - 0.05), (-0.29, 0.66, bh_z - 0.05), (-0.24, 0.58, bh_z - 0.05)], 0.007, 6, mat_idx=6)
    # CB bank & placard on partition
    xf_cb = gd_yxz_to_bl_mat4((0.0, 0.42, bh_z - 0.125), (0.0, math.pi, 0.0))
    _add_faceplate_with_cutouts(bm_part, 0.22, 0.10, "cb_bank", thickness=0.004, mat_idx=0, xf_parent=xf_cb)
    _add_azs_grid_static(bm_part, 0.0, -0.01, 5, 2, 0.032, 0.034, xf_cb, 6, 7, 4, z_off=0.004)
    xf_rp = gd_yxz_to_bl_mat4((0.0, 0.68, bh_z - 0.125), (0.0, math.pi, 0.0))
    _add_faceplate_with_cutouts(bm_part, 0.22, 0.042, "placard_rear", thickness=0.004, mat_idx=0, xf_parent=xf_rp)

    part_obj = _add_mesh_obj("R22_Partition", bm_part, mat=[mat_panels, mat_struct, mat_struct, mat_struct, mat_dark, mat_red, mat_steel, mat_white], parent=ck)
    struct_uv_jobs.extend([(part_obj, 1, "vinyl"), (part_obj, 2, "quilt"), (part_obj, 3, "charcoal")])
    panel_objs.append(part_obj)

    # =========================================================================
    # 6. NON-OVERLAPPING UV PACKING FOR ALL R22_CockpitStruct MESHES
    # =========================================================================
    if extra_struct_uv_jobs:
        struct_uv_jobs.extend(extra_struct_uv_jobs)
    by_region = {}
    for obj, mat_idx, rkey in struct_uv_jobs:
        by_region.setdefault(rkey, []).append((obj, mat_idx))

    struct_objs = []
    seen_objs = set()
    for rkey, items in by_region.items():
        base_rect = STRUCT_REGIONS[rkey]
        rects = W.allocate_grid_rects(base_rect, len(items), margin=0.008)
        for (obj, mat_idx), rect in zip(items, rects):
            W.pack_islands_into_rect(
                obj, rect[0], rect[1], rect[2], rect[3],
                angle_limit_deg=66.0, island_margin=0.015,
                face_filter=lambda f, mi=mat_idx: f.material_index == mi,
            )
            if obj.name not in seen_objs:
                seen_objs.add(obj.name)
                struct_objs.append(obj)

    return {
        "cockpit_root": ck,
        "struct_objs": struct_objs,
        "panel_objs": panel_objs,
    }
