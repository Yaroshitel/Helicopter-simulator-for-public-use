"""Builds the Robinson R44 Raven II 4-seat leather cabin & classic 16-dial analog + Garmin cockpit.

Coordinates:
  - CK_ORIGIN_BL = (0.0, 0.55, 1.13) -> Godot model (0.0, 1.13, -0.55)
  - All visible chairs/bulkheads are named R44_Chair_* / R44_Partition (never 'seat' or 'bulkhead'!)
  - Stepped Delaunay-CDT faceplates for R44_FrontDashboard (16 dials + ann) and R44_Pedestal (Garmin stack)
  - Robinson T-bar R44_CyclicPivot, R44_CollectivePivot, R44_TwistGripPivot, R44_Pedal_L/R
"""

from __future__ import annotations

import math
import bmesh
import bpy
from mathutils import Matrix, Vector

import cockpit_common as CC
import heli_lib as H
import heli_weathered_tex as W


# ---------------------------------------------------------------------------
# ATLAS & COORDINATE CONSTANTS
# ---------------------------------------------------------------------------

STRUCT_REGIONS = {
    "charcoal": (0.00, 0.50, 0.34, 1.00),
    "vinyl":    (0.34, 0.50, 0.67, 1.00),
    "leather":  (0.67, 0.50, 1.00, 1.00),
    "carpet":   (0.00, 0.00, 0.34, 0.50),
    "liner":    (0.34, 0.00, 0.67, 0.50),
    "hardware": (0.67, 0.00, 1.00, 0.50),
}

PANEL_ATLAS_W = 2048
PANEL_ATLAS_H = 1024
PANEL_RECTS_PX = {
    "front":        (16,   16,  1136, 604),   # 1120 x 588 (0.80 x 0.42 m @ 1400 px/m)
    "pedestal":     (1168, 16,  1588, 576),   # 420  x 560 (0.30 x 0.40 m @ 1400 px/m)
    "console_cb":   (1620, 16,  2032, 340),   # 412  x 324 (center console CB bank)
    "aft_cb":       (1620, 360, 2032, 576),   # 412  x 216 (aft partition CB bank)
    "placard_lim":  (16,   636, 516,  748),   # 500  x 112 (R44 limitations)
    "placard_lowg": (548,  636, 1048, 748),   # 500  x 112 (CAUTION: LOW-G)
    "placard_rear": (1080, 636, 1580, 748),   # 500  x 112 (Baggage max 50 lb)
    "swatches":     (16,   776, 2032, 1008),  # 2016 x 232 (krinkle / bezel spares)
}

# Godot model origin for R44_PilotCockpit: seat_model = (0.33, 1.65, -0.55) -> (0, 1.65-0.52, -0.55)
CK_ORIGIN_BL = Vector((0.0, 0.55, 1.13))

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
_add_toggle_hardware = CC._add_toggle_hardware
_create_toggle_lever_obj = CC._create_toggle_lever_obj
_create_guard_obj = CC._create_guard_obj
_add_azs_grid_static = CC._add_azs_grid_static


def get_panel_uv_rect(name: str) -> tuple[float, float, float, float]:
    return CC.get_panel_uv_rect_from_px(PANEL_RECTS_PX, PANEL_ATLAS_W, PANEL_ATLAS_H, name)


# 16 Classic Analog Front Panel Gauges (exact match to r44.gd & R44Panels.front_gauges())
FRONT_GAUGES = [
    ("tach",  -0.300,  0.085, 0.046),
    ("asi",   -0.190,  0.085, 0.046),
    ("ai",    -0.080,  0.085, 0.046),
    ("galt",   0.030,  0.085, 0.046),
    ("map",   -0.300, -0.030, 0.046),
    ("vsi",   -0.190, -0.030, 0.046),
    ("dg",    -0.080, -0.030, 0.046),
    ("clk",    0.030, -0.030, 0.046),
    ("oilt",   0.145,  0.095, 0.027),
    ("oilp",   0.215,  0.095, 0.027),
    ("cht",    0.285,  0.095, 0.027),
    ("cat",    0.355,  0.095, 0.027),
    ("fuelm",  0.145,  0.025, 0.027),
    ("fuela",  0.215,  0.025, 0.027),
    ("amm",    0.285,  0.025, 0.027),
    ("hobbs",  0.355,  0.025, 0.027),
]

FRONT_SWX = [
    ("clutch", -0.345),
    ("batt",   -0.250),
    ("alt",    -0.190),
    ("avion",  -0.130),
    ("gov",    -0.070),
    ("strobe", -0.010),
    ("nav",     0.050),
    ("ldg",     0.110),
    ("dome",    0.170),
]

# Garmin pedestal stack row definitions matching R44Pedestal (/560)
PEDESTAL_ROWS = [
    (49.0 / 560.0,  70.0 / 560.0),   # COM/NAV GTR 225
    (124.0 / 560.0, 60.0 / 560.0),   # XPDR GTX 335
    (187.0 / 560.0, 46.0 / 560.0),   # AUDIO GMA 350H
    (280.0 / 560.0, 120.0 / 560.0),  # GPS GTN 650Xi
]


def _add_dual_knob_gd(dst: bmesh.types.BMesh, pos_gd, r: float, xf_parent: Matrix, mat_dark: int, mat_steel: int) -> None:
    xf_k = xf_parent @ gd_yxz_to_bl_mat4(pos_gd)
    _add_cyl_gd(dst, r * 1.06, r * 1.12, 0.003, 14, pos_gd=(0, 0, 0.0015), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=mat_steel, xf_parent=xf_k)
    _add_cyl_gd(dst, r * 0.96, r * 1.00, 0.010, 14, pos_gd=(0, 0, 0.0065), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=mat_dark, xf_parent=xf_k)
    _add_torus_gd(dst, r * 0.92, r * 0.08, 14, 6, pos_gd=(0, 0, 0.0118), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=mat_steel, xf_parent=xf_k)
    _add_cyl_gd(dst, r * 0.56, r * 0.62, 0.010, 12, pos_gd=(0, 0, 0.0158), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=mat_dark, xf_parent=xf_k)
    _add_cyl_gd(dst, r * 0.44, r * 0.44, 0.002, 12, pos_gd=(0, 0, 0.0212), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=mat_steel, xf_parent=xf_k)


def _build_stitched_chair(
    name: str,
    pos_ck_gd: tuple[float, float, float],
    width: float,
    mat_struct,
    mat_dark,
    mat_steel,
    mat_red,
    parent,
    struct_uv_jobs: list,
) -> bpy.types.Object:
    """Builds a sculpted R44 stitched saddle-leather chair with bolsters, headrest & 4-point harness."""
    bm = bmesh.new()
    # mat slots: 0=struct(leather), 1=struct(charcoal), 2=struct(vinyl), 3=dark, 4=steel, 5=red
    w = width
    # Base pedestal frame
    _add_rbox_gd(bm, w * 0.96, 0.11, 0.42, 0.010, pos_gd=(0.0, 0.055, 0.0), mat_idx=1)
    # Seat cushion & raised side bolsters
    _add_rbox_gd(bm, w * 0.92, 0.095, 0.42, 0.028, pos_gd=(0.0, 0.155, -0.02), mat_idx=0)
    for sd in (-1.0, 1.0):
        _add_rbox_gd(bm, 0.065, 0.070, 0.40, 0.022, pos_gd=(sd * (w * 0.42), 0.185, -0.02), mat_idx=0)

    # Reclined backrest, bolsters, stitching ribs, & headrest
    xf_bk = gd_yxz_to_bl_mat4((0.0, 0.47, 0.21), (-0.12, 0.0, 0.0))
    _add_rbox_gd(bm, w * 0.90, 0.56, 0.095, 0.026, pos_gd=(0.0, 0.0, 0.0), mat_idx=0, xf_parent=xf_bk)
    for sd in (-1.0, 1.0):
        _add_rbox_gd(bm, 0.065, 0.52, 0.105, 0.022, pos_gd=(sd * (w * 0.41), 0.0, -0.018), mat_idx=0, xf_parent=xf_bk)
    for yy in (-0.14, 0.05, 0.19):
        _add_rbox_gd(bm, w * 0.74, 0.008, 0.010, 0.002, pos_gd=(0.0, yy, -0.048), mat_idx=3, xf_parent=xf_bk)
    _add_rbox_gd(bm, w * 0.60, 0.16, 0.075, 0.024, pos_gd=(0.0, 0.36, -0.008), mat_idx=0, xf_parent=xf_bk)

    # 4-point shoulder & lap harness webbing + central quick-release buckle
    for sd in (-1.0, 1.0):
        _add_tube_gd(bm, [(sd * 0.10, 0.75, 0.17), (sd * 0.045, 0.26, -0.05)], 0.015, 6, mat_idx=2)
        _add_rbox_gd(bm, 0.038, 0.020, 0.007, 0.001, pos_gd=(sd * 0.075, 0.53, 0.065), mat_idx=4)
        _add_tube_gd(bm, [(sd * 0.19, 0.20, 0.08), (sd * 0.035, 0.24, -0.07)], 0.015, 6, mat_idx=2)
    _add_cyl_gd(bm, 0.038, 0.038, 0.014, 14, pos_gd=(0.0, 0.25, -0.072), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=4)
    _add_cyl_gd(bm, 0.016, 0.016, 0.017, 12, pos_gd=(0.0, 0.25, -0.074), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=5)

    obj = _add_mesh_obj(
        name, bm,
        mat=[mat_struct, mat_struct, mat_struct, mat_dark, mat_steel, mat_red],
        parent=parent,
        loc=tuple(gd_vec_to_bl(pos_ck_gd)),
    )
    struct_uv_jobs.extend([(obj, 0, "leather"), (obj, 1, "charcoal"), (obj, 2, "vinyl")])
    return obj


def _lightmap_pack_rect(obj, u0: float, v0: float, u1: float, v1: float, face_filter=None, box_div: int = 36, margin_div: float = 0.45) -> None:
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
    sel = 0
    for f in bm.faces:
        flag = True if face_filter is None else bool(face_filter(f))
        f.select = flag
        if flag:
            sel += 1
    bmesh.update_edit_mesh(mesh)
    if sel == 0:
        bpy.ops.object.mode_set(mode='OBJECT')
        obj.select_set(False)
        return
    bpy.ops.uv.lightmap_pack(
        PREF_CONTEXT='SEL_FACES',
        PREF_PACK_IN_ONE=True,
        PREF_NEW_UVLAYER=False,
        PREF_BOX_DIV=box_div,
        PREF_MARGIN_DIV=margin_div,
    )
    bm = bmesh.from_edit_mesh(mesh)
    uv_layer = bm.loops.layers.uv.active
    pad_u = (u1 - u0) * 0.025
    pad_v = (v1 - v0) * 0.025
    tu0, tu1 = u0 + pad_u, u1 - pad_u
    tv0, tv1 = v0 + pad_v, v1 - pad_v
    su, sv = tu1 - tu0, tv1 - tv0
    for f in bm.faces:
        if not f.select:
            continue
        for lp in f.loops:
            uv = lp[uv_layer].uv
            lp[uv_layer].uv = (tu0 + uv.x * su, tv0 + uv.y * sv)
    bmesh.update_edit_mesh(mesh)
    bpy.ops.object.mode_set(mode='OBJECT')
    obj.select_set(False)


# ---------------------------------------------------------------------------
# MAIN R44 COCKPIT BUILDER
# ---------------------------------------------------------------------------

def build_r44_cockpit(mats: dict, extra_struct_uv_jobs: list | None = None) -> dict:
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
    mat_dome_lens = mats["dome_lens"]
    mat_lamp_g = mats["lamp_green"]
    mat_lamp_a = mats["lamp_amber"]
    mat_visor = mats["visor"]

    ck = H.make_empty("R44_PilotCockpit", loc=tuple(CK_ORIGIN_BL))

    # Anchors (+Z facing pilot eye)
    anchors_spec = {
        "Front":    ((0.0,  0.07, -0.87), (-0.27, 0.0, 0.0)),
        "Pedestal": ((0.0, -0.33, -0.81), (-0.50, 0.0, 0.0)),
    }
    anchors = {}
    anchor_xfs = {}
    for k, (pos_ck, rot_gd) in anchors_spec.items():
        xf = gd_yxz_to_bl_mat4(pos_ck, rot_gd)
        rot_bl = gd_yxz_to_bl_rot(*rot_gd)
        anchors[k] = H.make_empty(f"R44_PanelAnchor_{k}", loc=tuple(gd_vec_to_bl(pos_ck)), rot=tuple(rot_bl), parent=ck)
        anchor_xfs[k] = xf

    struct_uv_jobs = []
    panel_objs = []

    # =========================================================================
    # 1. CABIN FLOOR CARPET, HEEL MATS, SILLS, CONSOLE TUNNEL & HEADLINER
    # =========================================================================
    bm_tub = bmesh.new()
    # mat slots: 0=struct(carpet), 1=struct(vinyl), 2=struct(charcoal), 3=struct(liner), 4=dark, 5=steel, 6=chrome, 7=panels
    # Woven aviation carpet floor (y_gd = 0.56 -> ck y = -0.57, spanning z_bl in [-0.14, 1.95])
    _add_rbox_gd(bm_tub, 1.10, 0.036, 1.98, 0.008, pos_gd=(0.0, -0.572, -0.36), mat_idx=0)
    # Ribbed rubber heel mats + brushed wear strips under pilot & copilot pedals
    for sx in (-0.33, 0.33):
        _add_rbox_gd(bm_tub, 0.34, 0.012, 0.48, 0.005, pos_gd=(sx, -0.548, -0.71), mat_idx=4)
        for k in range(4):
            _add_rbox_gd(bm_tub, 0.28, 0.004, 0.010, 0.0, pos_gd=(sx, -0.540, -0.87 + k * 0.09), mat_idx=5)

    # Door kick sills, leather armrests, map pockets, and interior chrome latches
    for sd in (-1.0, 1.0):
        _add_rbox_gd(bm_tub, 0.048, 0.14, 1.12, 0.014, pos_gd=(sd * 0.58, -0.43, -0.22), mat_idx=1)
        _add_rbox_gd(bm_tub, 0.055, 0.042, 0.42, 0.014, pos_gd=(sd * 0.57, -0.18, -0.06), mat_idx=1)
        _add_rbox_gd(bm_tub, 0.020, 0.024, 0.10, 0.005, pos_gd=(sd * 0.57, -0.09, -0.36), mat_idx=6)
        _add_rbox_gd(bm_tub, 0.014, 0.13, 0.26, 0.004, pos_gd=(sd * 0.56, -0.39, -0.38), mat_idx=4)

    # Central console housing & Klixon circuit-breaker bank between front seats
    _add_rbox_gd(bm_tub, 0.28, 0.26, 0.44, 0.020, pos_gd=(0.0, -0.44, -0.54), mat_idx=2)
    _add_rbox_gd(bm_tub, 0.30, 0.34, 0.50, 0.024, pos_gd=(0.0, -0.38, -0.12), mat_idx=2)
    xf_cb_c = gd_yxz_to_bl_mat4((0.0, -0.206, -0.20), (math.pi * 0.5, 0.0, 0.0))
    CC._add_faceplate_with_cutouts(bm_tub, 0.24, 0.19, get_panel_uv_rect("console_cb"), thickness=0.003, mat_idx=7, xf_parent=xf_cb_c)
    _add_azs_grid_static(bm_tub, 0.0, -0.008, 6, 2, 0.036, 0.044, xf_cb_c, 5, 4, 4, z_off=0.002)

    # Overhead cabin headliner bow, dome fixture bezel, eyeball vents, braided windscreen loom
    _add_rbox_gd(bm_tub, 0.90, 0.026, 0.20, 0.010, pos_gd=(0.0, 0.74, -0.14), mat_idx=3)
    _add_rbox_gd(bm_tub, 0.78, 0.028, 0.68, 0.012, pos_gd=(0.0, 0.75, 0.22), mat_idx=3)
    # Dome fixture housing at (0, 0.72, -0.14)
    _add_rbox_gd(bm_tub, 0.11, 0.020, 0.075, 0.007, pos_gd=(0.0, 0.72, -0.14), mat_idx=4)
    _add_torus_gd(bm_tub, 0.022, 0.0025, 16, 6, pos_gd=(0.0, 0.708, -0.14), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=6)
    for sd in (-1.0, 1.0):
        # Eyeball vents
        xf_ev = gd_yxz_to_bl_mat4((sd * 0.32, 0.72, -0.14), (0.85, -sd * 0.25, 0.0))
        _add_torus_gd(bm_tub, 0.022, 0.0035, 16, 6, pos_gd=(0, 0, 0.002), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=6, xf_parent=xf_ev)
        _add_sphere_gd(bm_tub, 0.018, 12, 8, pos_gd=(0, 0, 0.001), mat_idx=4, xf_parent=xf_ev)
        # Sun visor hinge rods & knuckles
        _add_cyl_gd(bm_tub, 0.0038, 0.0038, 0.32, 8, pos_gd=(sd * 0.27, 0.72, -0.40), rot_gd=(0, 0, math.pi * 0.5), mat_idx=6)
    # Braided avionics loom along windscreen center post
    _add_tube_gd(bm_tub, [(0.012, 0.72, -0.34), (0.012, 0.62, -0.56), (0.012, 0.44, -0.78), (0.012, 0.22, -0.94)], 0.0058, 8, mat_idx=4)

    # Static copilot pedals (left seat x=-0.24, -0.43)
    for px in (-0.24, -0.43):
        xf_cp = gd_yxz_to_bl_mat4((px, -0.47, -0.95), (-0.50, 0.0, 0.0))
        _add_rbox_gd(bm_tub, 0.086, 0.132, 0.020, 0.006, mat_idx=4, xf_parent=xf_cp)
        for tk in range(4):
            _add_rbox_gd(bm_tub, 0.070, 0.011, 0.005, 0.001, pos_gd=(0.0, -0.040 + tk * 0.027, 0.011), mat_idx=5, xf_parent=xf_cp)
        _add_cyl_gd(bm_tub, 0.011, 0.011, 0.13, 8, pos_gd=(px, -0.53, -0.92), mat_idx=5)

    tub_obj = _add_mesh_obj(
        "R44_CockpitTub", bm_tub,
        mat=[mat_struct, mat_struct, mat_struct, mat_struct, mat_dark, mat_steel, mat_chrome, mat_panels],
        parent=ck,
    )
    struct_uv_jobs.extend([(tub_obj, 0, "carpet"), (tub_obj, 1, "vinyl"), (tub_obj, 2, "charcoal"), (tub_obj, 3, "liner")])
    panel_objs.append(tub_obj)

    # Dome lens (separately controlled emission in R44Cockpit)
    bm_dl = bmesh.new()
    _add_sphere_gd(bm_dl, 0.019, 12, 8, pos_gd=(0.0, 0.708, -0.14), mat_idx=0)
    _add_mesh_obj("R44_DomeLens", bm_dl, mat=mat_dome_lens, parent=ck)

    # Smoked sun visors
    for tag, sd in (("L", -1.0), ("R", 1.0)):
        bm_v = bmesh.new()
        _add_rbox_gd(bm_v, 0.28, 0.088, 0.003, 0.001, mat_idx=0)
        _add_mesh_obj(f"R44_SunVisor_{tag}", bm_v, mat=mat_visor, parent=ck, loc=tuple(gd_vec_to_bl((sd * 0.27, 0.68, -0.43))), rot=tuple(gd_yxz_to_bl_rot(0.70, -sd * 0.10, 0.0)))

    # =========================================================================
    # 2. FRONT DASHBOARD (16-DIAL CDT FACEPLATE + BEZELS + SWITCHES + KEY)
    # =========================================================================
    xf_f = anchor_xfs["Front"]
    front_circles = [(gx, gy, gr * 0.98) for _, gx, gy, gr in FRONT_GAUGES]
    front_rects = [(0.0, 0.180, 0.770, 0.030)]
    front_subplates = [
        (-0.388,  0.200, 0.776, 0.040, 0.0045),  # top annunciator bar
        (-0.365,  0.150, 0.455, 0.238, 0.0055),  # flight instruments
        ( 0.102,  0.150, 0.292, 0.175, 0.0050),  # engine & fuel
        (-0.388, -0.095, 0.776, 0.105, 0.0050),  # electrical, lights & ignition
    ]

    bm_front = bmesh.new()
    bm_front_gl = bmesh.new()
    # mat slots: 0=panels, 1=struct(charcoal), 2=struct(vinyl), 3=dark, 4=steel, 5=chrome, 6=yellow, 7=red, 8=white
    CC._add_stepped_faceplate_with_cutouts(
        bm_front, 0.80, 0.42, get_panel_uv_rect("front"), front_subplates,
        circles=front_circles, rects=front_rects, thickness=0.003,
        mat_panel=0, mat_bevel=3, mat_steel=4, xf_parent=xf_f,
    )
    # Structural panel housing behind faceplate
    _add_rbox_gd(bm_front, 0.85, 0.46, 0.18, 0.022, pos_gd=(0.0, 0.0, -0.092), mat_idx=1, xf_parent=xf_f)

    # 16 recessed 3D gauge bezels + corner screws + setting knobs + glass discs
    for gid, gx, gy, gr in FRONT_GAUGES:
        _add_gauge_bezel_gd(bm_front, bm_front_gl, gx, gy, gr, gid, xf_f, mat_dark=3, mat_steel=4, z_off=0.0055)

    # Top annunciator strip bezel
    _add_rbox_gd(bm_front, 0.782, 0.004, 0.006, 0.0005, pos_gd=(0.0, 0.197, 0.0075), mat_idx=3, xf_parent=xf_f)
    _add_rbox_gd(bm_front, 0.782, 0.004, 0.006, 0.0005, pos_gd=(0.0, 0.163, 0.0075), mat_idx=3, xf_parent=xf_f)

    # Contoured stitched vinyl glare shield + defroster slots + post-light cans
    gs_w, gs_d, gs_y = 0.88, 0.24, 0.232
    xf_gs = xf_f @ gd_yxz_to_bl_mat4((0.0, gs_y, 0.024))
    _add_rbox_gd(bm_front, 0.84, 0.020, 0.070, 0.005, pos_gd=(0.0, 0.220, -0.014), mat_idx=2, xf_parent=xf_f)
    _add_rbox_gd(bm_front, gs_w, 0.032, gs_d, 0.014, pos_gd=(0.0, 0.0, 0.0), rot_gd=(0.08, 0.0, 0.0), mat_idx=2, xf_parent=xf_gs)
    _add_cyl_gd(bm_front, 0.012, 0.012, gs_w - 0.03, 14, pos_gd=(0.0, -0.004, gs_d * 0.47), rot_gd=(0.0, 0.0, math.pi * 0.5), mat_idx=2, xf_parent=xf_gs)
    for i in range(3):
        vx = (-0.28 + i * 0.28) * gs_w
        _add_rbox_gd(bm_front, 0.11, 0.004, 0.026, 0.001, pos_gd=(vx, 0.016, -gs_d * 0.14), mat_idx=3, xf_parent=xf_gs)
        for s in range(4):
            _add_rbox_gd(bm_front, 0.095, 0.005, 0.003, 0.0, pos_gd=(vx, 0.017, -gs_d * 0.14 - 0.0075 + s * 0.005), mat_idx=3, xf_parent=xf_gs)
    for sx in (-gs_w * 0.30, gs_w * 0.30):
        xf_lg = xf_gs @ gd_yxz_to_bl_mat4((sx, -0.022, gs_d * 0.38))
        _add_cyl_gd(bm_front, 0.009, 0.011, 0.026, 12, rot_gd=(0.55, 0, 0), mat_idx=3, xf_parent=xf_lg)
        _add_torus_gd(bm_front, 0.0095, 0.0014, 12, 6, pos_gd=(0.0, -0.006, -0.008), rot_gd=(0.55, 0, 0), mat_idx=5, xf_parent=xf_lg)

    # Whiskey magnetic standby compass on glare shield + 2 limitations/low-G placards
    xf_ki = xf_f @ gd_yxz_to_bl_mat4((0.0, gs_y + 0.036, 0.025))
    _add_rbox_gd(bm_front, 0.044, 0.008, 0.034, 0.002, pos_gd=(0.0, -0.032, 0.0), mat_idx=3, xf_parent=xf_ki)
    _add_cyl_gd(bm_front, 0.0065, 0.008, 0.024, 10, pos_gd=(0.0, -0.018, 0.0), mat_idx=4, xf_parent=xf_ki)
    _add_rbox_gd(bm_front, 0.066, 0.050, 0.048, 0.010, pos_gd=(0.0, 0.010, 0.0), mat_idx=3, xf_parent=xf_ki)
    _add_rbox_gd(bm_front, 0.044, 0.026, 0.004, 0.001, pos_gd=(0.0, 0.012, 0.023), mat_idx=4, xf_parent=xf_ki)
    _add_rbox_gd(bm_front, 0.038, 0.020, 0.003, 0.0, pos_gd=(0.0, 0.012, 0.0255), mat_idx=8, xf_parent=xf_ki)
    _add_rbox_gd(bm_front, 0.0022, 0.022, 0.0035, 0.0, pos_gd=(0.0, 0.012, 0.0272), mat_idx=7, xf_parent=xf_ki)

    xf_pl1 = xf_f @ gd_yxz_to_bl_mat4((-0.24, gs_y + 0.014, 0.095), (-0.55, 0, 0))
    CC._add_faceplate_with_cutouts(bm_front, 0.18, 0.034, get_panel_uv_rect("placard_lim"), thickness=0.003, mat_idx=0, xf_parent=xf_pl1)
    xf_pl2 = xf_f @ gd_yxz_to_bl_mat4((0.24, gs_y + 0.014, 0.095), (-0.55, 0, 0))
    CC._add_faceplate_with_cutouts(bm_front, 0.16, 0.034, get_panel_uv_rect("placard_lowg"), thickness=0.003, mat_idx=0, xf_parent=xf_pl2)

    # 9 toggle switch bases, hex nuts, clutch guard walls & jewel LED collars
    for cid, sx in FRONT_SWX:
        is_clutch = (cid == "clutch")
        pos_sw = (sx, -0.145, 0.0050)
        _add_toggle_hardware(bm_front, pos_sw, 0.96, is_clutch, xf_f, 3, 4, 6, 7, include_lever_static=False)
        # LED collar
        _add_cyl_gd(bm_front, 0.0040, 0.0044, 0.0030, 10, pos_gd=(sx, -0.127, 0.0068), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=5, xf_parent=xf_f)
        # Animated lever + guard + LED
        tip_m = mat_red if is_clutch else (mat_yellow if cid in ("batt", "alt") else mat_white)
        _create_toggle_lever_obj(f"R44_Sw_{cid}", pos_sw, 0.96, tip_m, anchors["Front"], mat_chrome)
        if is_clutch:
            _create_guard_obj(f"R44_Guard_{cid}", pos_sw, 0.96, mat_red, anchors["Front"])
        bm_led = bmesh.new()
        _add_sphere_gd(bm_led, 0.0030, 8, 6, mat_idx=0)
        _add_mesh_obj(f"R44_SwLed_{cid}", bm_led, mat=(mat_lamp_a if is_clutch else mat_lamp_g), parent=anchors["Front"], loc=tuple(gd_vec_to_bl((sx, -0.127, 0.0085))))

    # Ignition key barrel housing (static) + animated R44_KeyBarrel
    xf_key = xf_f @ gd_yxz_to_bl_mat4((0.27, -0.14, 0.0055))
    _add_cyl_gd(bm_front, 0.021, 0.022, 0.005, 18, pos_gd=(0, 0, 0.002), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=3, xf_parent=xf_key)
    _add_cyl_gd(bm_front, 0.017, 0.018, 0.010, 6, pos_gd=(0, 0, 0.006), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=5, xf_parent=xf_key)
    _add_cyl_gd(bm_front, 0.012, 0.012, 0.012, 14, pos_gd=(0, 0, 0.008), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=4, xf_parent=xf_key)

    bm_kb = bmesh.new()
    _add_rbox_gd(bm_kb, 0.012, 0.036, 0.006, 0.002, pos_gd=(0.0, 0.004, 0.010), mat_idx=0)
    _add_torus_gd(bm_kb, 0.009, 0.0015, 14, 6, pos_gd=(0.0, -0.018, 0.014), mat_idx=1)
    _add_rbox_gd(bm_kb, 0.016, 0.028, 0.003, 0.001, pos_gd=(0.0, -0.036, 0.015), mat_idx=2)
    _add_mesh_obj("R44_KeyBarrel", bm_kb, mat=[mat_brass, mat_chrome, mat_red], parent=anchors["Front"], loc=tuple(gd_vec_to_bl((0.27, -0.14, 0.0175))))

    front_obj = _add_mesh_obj(
        "R44_FrontDashboard", bm_front,
        mat=[mat_panels, mat_struct, mat_struct, mat_dark, mat_steel, mat_chrome, mat_yellow, mat_red, mat_white],
        parent=ck,
    )
    _add_mesh_obj("R44_GaugeGlass_Front", bm_front_gl, mat=mat_gglass, parent=ck)
    struct_uv_jobs.extend([(front_obj, 1, "charcoal"), (front_obj, 2, "vinyl")])
    panel_objs.append(front_obj)

    # =========================================================================
    # 3. GARMIN AVIONICS PEDESTAL + MIXTURE, CARB HEAT, FUEL VALVE & ROTOR BRAKE
    # =========================================================================
    xf_p = anchor_xfs["Pedestal"]
    ped_w, ped_h = 0.30, 0.40
    uw = ped_w * 0.93
    ped_rects = []
    for yn, hn in PEDESTAL_ROWS:
        cy = (0.5 - yn) * ped_h
        uh = hn * ped_h
        ped_rects.append((0.0, cy, uw - 0.008, uh - 0.008))

    bm_ped = bmesh.new()
    bm_ped_gl = bmesh.new()
    ped_subplates = [
        (-0.142,  0.192, 0.284, 0.246, 0.0045),  # Garmin avionics bay
        (-0.142, -0.062, 0.284, 0.130, 0.0050),  # Mixture / Carb / Fuel / Rotor brake lower plate
    ]
    CC._add_stepped_faceplate_with_cutouts(
        bm_ped, ped_w, ped_h, get_panel_uv_rect("pedestal"), ped_subplates,
        rects=ped_rects, thickness=0.003,
        mat_panel=0, mat_bevel=2, mat_steel=3, xf_parent=xf_p,
    )
    _add_rbox_gd(bm_ped, 0.325, 0.425, 0.26, 0.018, pos_gd=(0.0, 0.0, -0.134), mat_idx=1, xf_parent=xf_p)

    # 3D machined Garmin unit bezels, dual-concentric knobs, tactile buttons & glass
    for idx, (yn, hn) in enumerate(PEDESTAL_ROWS):
        cy = (0.5 - yn) * ped_h
        uh = hn * ped_h
        t, d = 0.0038, 0.0065
        zc = 0.0050 + d * 0.5
        _add_rbox_gd(bm_ped, uw + t * 2, t, d, 0.0005, pos_gd=(0.0, cy + uh * 0.5, zc), mat_idx=2, xf_parent=xf_p)
        _add_rbox_gd(bm_ped, uw + t * 2, t, d, 0.0005, pos_gd=(0.0, cy - uh * 0.5, zc), mat_idx=2, xf_parent=xf_p)
        _add_rbox_gd(bm_ped, t, uh, d, 0.0005, pos_gd=(-uw * 0.5, cy, zc), mat_idx=2, xf_parent=xf_p)
        _add_rbox_gd(bm_ped, t, uh, d, 0.0005, pos_gd=( uw * 0.5, cy, zc), mat_idx=2, xf_parent=xf_p)
        _add_dual_knob_gd(bm_ped, (uw * 0.425, cy, 0.0050), max(0.0068, min(0.0102, uh * 0.18)), xf_p, mat_dark=2, mat_steel=3)
        if idx in (0, 3):
            _add_cyl_gd(bm_ped, 0.0052, 0.0058, 0.010, 12, pos_gd=(-uw * 0.435, cy - uh * 0.05, 0.0095), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=2, xf_parent=xf_p)
            _add_cyl_gd(bm_ped, 0.0036, 0.0036, 0.002, 12, pos_gd=(-uw * 0.435, cy - uh * 0.05, 0.0150), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=4, xf_parent=xf_p)
        nbtn = 5 if idx == 3 else 4
        by = cy - uh * 0.50
        for b in range(nbtn):
            f = float(b) / max(1.0, float(nbtn - 1))
            bx = -uw * 0.30 + f * (uw * 0.54)
            _add_rbox_gd(bm_ped, 0.011, 0.0044, 0.0055, 0.0008, pos_gd=(bx, by, 0.0050 + d + 0.0018), mat_idx=2, xf_parent=xf_p)
            _add_rbox_gd(bm_ped, 0.007, 0.0016, 0.0018, 0.0, pos_gd=(bx, by, 0.0050 + d + 0.0048), mat_idx=6, xf_parent=xf_p)
        _add_rbox_gd(bm_ped_gl, uw - 0.010, uh - 0.010, 0.0015, 0.0, pos_gd=(0.0, cy, 0.0050), mat_idx=0, xf_parent=xf_p)

    # Panel bushings & lock nuts for Mixture, Carb Heat, Fuel Valve & Rotor Brake
    for kx, ky in ((-0.08, -0.10), (0.08, -0.10), (-0.08, -0.165), (0.08, -0.165)):
        _add_cyl_gd(bm_ped, 0.012, 0.013, 0.006, 6, pos_gd=(kx, ky, 0.0070), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=4, xf_parent=xf_p)
        _add_cyl_gd(bm_ped, 0.0045, 0.0045, 0.036, 10, pos_gd=(kx, ky, 0.0050), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=4, xf_parent=xf_p)

    # Animated knobs/levers on Pedestal anchor
    def _make_vernier_knob(name: str, pos_gd, knob_mat) -> bpy.types.Object:
        bm_k = bmesh.new()
        _add_cyl_gd(bm_k, 0.0042, 0.0042, 0.044, 10, pos_gd=(0, 0, -0.010), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=0)
        _add_cyl_gd(bm_k, 0.0155, 0.0135, 0.018, 16, pos_gd=(0, 0, 0.008), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=1)
        _add_torus_gd(bm_k, 0.0155, 0.0018, 16, 6, pos_gd=(0, 0, 0.014), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=1)
        _add_cyl_gd(bm_k, 0.0062, 0.0062, 0.005, 12, pos_gd=(0, 0, 0.018), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=0)
        return _add_mesh_obj(name, bm_k, mat=[mat_chrome, knob_mat], parent=anchors["Pedestal"], loc=tuple(gd_vec_to_bl(pos_gd)))

    _make_vernier_knob("R44_MixKnob",  (-0.08, -0.10, 0.014), mat_red)
    _make_vernier_knob("R44_CarbKnob", ( 0.08, -0.10, 0.014), mat_dark)

    bm_fv = bmesh.new()
    _add_cyl_gd(bm_fv, 0.007, 0.007, 0.014, 12, pos_gd=(0, 0, 0.004), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=0)
    _add_rbox_gd(bm_fv, 0.016, 0.052, 0.014, 0.004, pos_gd=(0, 0.018, 0.008), mat_idx=1)
    _add_mesh_obj("R44_FuelValve", bm_fv, mat=[mat_chrome, mat_red], parent=anchors["Pedestal"], loc=tuple(gd_vec_to_bl((-0.08, -0.165, 0.010))))

    bm_rb = bmesh.new()
    _add_cyl_gd(bm_rb, 0.0055, 0.0055, 0.038, 10, pos_gd=(0, 0, 0.012), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=0)
    _add_rbox_gd(bm_rb, 0.056, 0.016, 0.016, 0.005, pos_gd=(0, 0, 0.032), mat_idx=1)
    for sx in (-0.018, 0.018):
        _add_torus_gd(bm_rb, 0.008, 0.0014, 12, 6, pos_gd=(sx, 0, 0.032), rot_gd=(0, math.pi * 0.5, 0), mat_idx=0)
    _add_mesh_obj("R44_RotorBrakeT", bm_rb, mat=[mat_chrome, mat_red], parent=anchors["Pedestal"], loc=tuple(gd_vec_to_bl((0.08, -0.165, 0.014))))

    ped_obj = _add_mesh_obj(
        "R44_Pedestal", bm_ped,
        mat=[mat_panels, mat_struct, mat_dark, mat_steel, mat_chrome, mat_red, mat_white],
        parent=ck,
    )
    _add_mesh_obj("R44_GaugeGlass_Ped", bm_ped_gl, mat=mat_gglass, parent=ck)
    struct_uv_jobs.append((ped_obj, 1, "charcoal"))
    panel_objs.append(ped_obj)

    # =========================================================================
    # 4. ROBINSON T-BAR CYCLIC, COLLECTIVE + TWIST GRIP & ANTI-TORQUE PEDALS
    # =========================================================================
    # Cyclic pivot at ck-local (0.0, -0.53, -0.43) -> model (0.0, 0.60, -0.98)
    bm_cyc = bmesh.new()
    _add_cyl_gd(bm_cyc, 0.032, 0.062, 0.11, 14, pos_gd=(0.0, 0.035, 0.0), mat_idx=0)
    for k in range(3):
        _add_torus_gd(bm_cyc, 0.044 - k * 0.006, 0.005, 16, 6, pos_gd=(0.0, 0.02 + k * 0.026, 0.0), mat_idx=1)
    _add_torus_gd(bm_cyc, 0.062, 0.004, 16, 6, pos_gd=(0.0, 0.005, 0.0), mat_idx=2)
    _add_cyl_gd(bm_cyc, 0.022, 0.028, 0.44, 12, pos_gd=(0.0, 0.22, 0.0), mat_idx=1)
    # Teetering horizontal T-bar cross-arm + central collar
    _add_cyl_gd(bm_cyc, 0.018, 0.018, 0.62, 12, pos_gd=(0.03, 0.44, 0.0), rot_gd=(0, 0, math.pi * 0.5), mat_idx=1)
    _add_cyl_gd(bm_cyc, 0.026, 0.026, 0.05, 14, pos_gd=(0.0, 0.44, 0.0), mat_idx=2)
    for gx in (-0.27, 0.33):
        _add_cyl_gd(bm_cyc, 0.022, 0.024, 0.13, 16, pos_gd=(gx, 0.50, 0.0), mat_idx=3)
        for k in range(5):
            _add_torus_gd(bm_cyc, 0.0235, 0.0022, 16, 5, pos_gd=(gx, 0.455 + k * 0.021, 0.0), mat_idx=1)
        _add_sphere_gd(bm_cyc, 0.024, 10, 6, pos_gd=(gx, 0.565, 0.0), mat_idx=3)
        _add_cyl_gd(bm_cyc, 0.0075, 0.0075, 0.013, 10, pos_gd=(gx + 0.012, 0.555, -0.020), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=4)
        _add_cyl_gd(bm_cyc, 0.0065, 0.0085, 0.014, 8, pos_gd=(gx - 0.006, 0.572, 0.008), mat_idx=1)
    cyc_obj = _add_mesh_obj(
        "R44_CyclicPivot", bm_cyc,
        mat=[mat_struct, mat_dark, mat_chrome, mat_dark, mat_red],
        parent=ck, loc=tuple(gd_vec_to_bl((0.0, -0.53, -0.43))),
    )
    struct_uv_jobs.append((cyc_obj, 0, "vinyl"))

    # Collective pivot at ck-local (0.08, -0.47, +0.37) -> model (0.08, 0.66, -0.18)
    bm_col = bmesh.new()
    _add_cyl_gd(bm_col, 0.028, 0.034, 0.045, 12, pos_gd=(0.0, -0.010, 0.0), mat_idx=0)
    _add_cyl_gd(bm_col, 0.018, 0.022, 0.60, 12, pos_gd=(0.0, 0.0, -0.30), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=1)
    _add_cyl_gd(bm_col, 0.026, 0.026, 0.024, 14, pos_gd=(0.0, 0.0, -0.54), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=2)
    col_obj = _add_mesh_obj(
        "R44_CollectivePivot", bm_col,
        mat=[mat_struct, mat_dark, mat_chrome],
        parent=ck, loc=tuple(gd_vec_to_bl((0.08, -0.47, 0.37))),
    )
    struct_uv_jobs.append((col_obj, 0, "vinyl"))

    bm_grip = bmesh.new()
    _add_cyl_gd(bm_grip, 0.027, 0.027, 0.13, 18, rot_gd=(math.pi * 0.5, 0, 0), mat_idx=0)
    for k in range(5):
        _add_torus_gd(bm_grip, 0.0275, 0.003, 18, 4, pos_gd=(0.0, 0.0, -0.05 + k * 0.025), rot_gd=(math.pi * 0.5, 0, 0), mat_idx=0)
    _add_rbox_gd(bm_grip, 0.054, 0.044, 0.056, 0.010, pos_gd=(0.0, 0.020, -0.082), mat_idx=0)
    _add_cyl_gd(bm_grip, 0.004, 0.004, 0.018, 8, pos_gd=(0.016, 0.042, -0.078), mat_idx=1)
    _add_sphere_gd(bm_grip, 0.0055, 8, 6, pos_gd=(-0.014, 0.042, -0.080), mat_idx=2)
    _add_rbox_gd(bm_grip, 0.012, 0.020, 0.13, 0.002, pos_gd=(0.0, 0.026, 0.0), mat_idx=2)
    _add_mesh_obj("R44_TwistGripPivot", bm_grip, mat=[mat_dark, mat_chrome, mat_red], parent=col_obj, loc=tuple(gd_vec_to_bl((0.0, 0.0, -0.62))))

    # Pilot anti-torque pedals (right seat x=+0.24, +0.43)
    for tag, px in (("L", 0.24), ("R", 0.43)):
        bm_pedl = bmesh.new()
        _add_rbox_gd(bm_pedl, 0.088, 0.135, 0.022, 0.007, mat_idx=0)
        for tk in range(4):
            _add_rbox_gd(bm_pedl, 0.072, 0.012, 0.006, 0.001, pos_gd=(0.0, -0.042 + tk * 0.028, 0.012), mat_idx=1)
        _add_cyl_gd(bm_pedl, 0.011, 0.011, 0.13, 8, pos_gd=(0.0, -0.06, 0.03), mat_idx=1)
        _add_mesh_obj(
            f"R44_Pedal_{tag}", bm_pedl, mat=[mat_dark, mat_steel],
            parent=ck, loc=tuple(gd_vec_to_bl((px, -0.47, -0.95))), rot=tuple(gd_yxz_to_bl_rot(-0.50, 0.0, 0.0)),
        )

    # =========================================================================
    # 5. 4 STITCHED LEATHER CHAIRS + SEALED AFT FIREWALL & MAST TUNNEL
    # =========================================================================
    # Front chairs: ck z = -0.07 (y_bl = 0.62), Rear chairs: ck z = +0.46 (y_bl = 0.09)
    _build_stitched_chair("R44_Chair_Pilot",   ( 0.33, -0.55, -0.07), 0.45, mat_struct, mat_dark, mat_steel, mat_red, ck, struct_uv_jobs)
    _build_stitched_chair("R44_Chair_Copilot", (-0.33, -0.55, -0.07), 0.45, mat_struct, mat_dark, mat_steel, mat_red, ck, struct_uv_jobs)
    _build_stitched_chair("R44_Chair_RearL",   (-0.27, -0.55,  0.46), 0.38, mat_struct, mat_dark, mat_steel, mat_red, ck, struct_uv_jobs)
    _build_stitched_chair("R44_Chair_RearR",   ( 0.27, -0.55,  0.46), 0.38, mat_struct, mat_dark, mat_steel, mat_red, ck, struct_uv_jobs)

    # Sealed aft firewall partition at y_bl = -0.18 (ck z = +0.73), central mast tunnel, Halon, headset, first aid, CBs & placard
    bm_part = bmesh.new()
    # mat slots: 0=panels, 1=struct(vinyl), 2=struct(liner), 3=struct(charcoal), 4=dark, 5=red, 6=white, 7=steel
    bh_z = 0.72
    _add_rbox_gd(bm_part, 0.94, 0.56, 0.06, 0.018, pos_gd=(0.0, -0.28, bh_z), mat_idx=1)
    _add_rbox_gd(bm_part, 0.88, 0.66, 0.06, 0.018, pos_gd=(0.0,  0.33, bh_z), mat_idx=2)
    _add_rbox_gd(bm_part, 0.68, 0.16, 0.06, 0.018, pos_gd=(0.0,  0.69, bh_z - 0.01), mat_idx=2)
    # Central rotor-mast structural housing tunnel between rear seats
    _add_rbox_gd(bm_part, 0.22, 1.24, 0.24, 0.024, pos_gd=(0.0, 0.08, bh_z - 0.10), mat_idx=3)

    face_z = bh_z - 0.042
    # Halon fire extinguisher (port lower wall)
    _add_cyl_gd(bm_part, 0.048, 0.048, 0.26, 14, pos_gd=(-0.34, -0.06, face_z - 0.036), mat_idx=5)
    _add_cyl_gd(bm_part, 0.016, 0.020, 0.05, 10, pos_gd=(-0.34,  0.09, face_z - 0.036), mat_idx=4)
    _add_rbox_gd(bm_part, 0.105, 0.018, 0.020, 0.002, pos_gd=(-0.34, -0.02, face_z - 0.010), mat_idx=4)
    # David Clark headset hanging on starboard aft peg
    _add_torus_gd(bm_part, 0.075, 0.008, 16, 6, pos_gd=(0.34, 0.44, face_z - 0.025), rot_gd=(0.15, 0, 0), mat_idx=4)
    for sx in (-0.072, 0.072):
        _add_cyl_gd(bm_part, 0.034, 0.038, 0.042, 12, pos_gd=(0.34 + sx, 0.37, face_z - 0.028), rot_gd=(0, 0, math.pi * 0.5), mat_idx=5)
    # First-aid kit (starboard lower wall)
    _add_rbox_gd(bm_part, 0.18, 0.12, 0.052, 0.008, pos_gd=(0.34, -0.08, face_z - 0.026), mat_idx=6)
    _add_rbox_gd(bm_part, 0.044, 0.014, 0.004, 0.0, pos_gd=(0.34, -0.08, face_z - 0.053), mat_idx=5)
    _add_rbox_gd(bm_part, 0.014, 0.044, 0.004, 0.0, pos_gd=(0.34, -0.08, face_z - 0.053), mat_idx=5)
    # Aft CB bank & baggage placard on central mast tunnel front face
    xf_acb = gd_yxz_to_bl_mat4((0.0, 0.32, bh_z - 0.222), (0.0, math.pi, 0.0))
    CC._add_faceplate_with_cutouts(bm_part, 0.17, 0.11, get_panel_uv_rect("aft_cb"), thickness=0.003, mat_idx=0, xf_parent=xf_acb)
    _add_azs_grid_static(bm_part, 0.0, -0.006, 4, 2, 0.034, 0.038, xf_acb, 7, 6, 4, z_off=0.002)
    xf_rpl = gd_yxz_to_bl_mat4((0.0, 0.50, bh_z - 0.222), (0.0, math.pi, 0.0))
    CC._add_faceplate_with_cutouts(bm_part, 0.19, 0.036, get_panel_uv_rect("placard_rear"), thickness=0.003, mat_idx=0, xf_parent=xf_rpl)

    part_obj = _add_mesh_obj(
        "R44_Partition", bm_part,
        mat=[mat_panels, mat_struct, mat_struct, mat_struct, mat_dark, mat_red, mat_white, mat_steel],
        parent=ck,
    )
    struct_uv_jobs.extend([(part_obj, 1, "vinyl"), (part_obj, 2, "liner"), (part_obj, 3, "charcoal")])
    panel_objs.append(part_obj)

    # =========================================================================
    # 6. NON-OVERLAPPING UV PACKING FOR ALL R44_CockpitStruct MESHES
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
            _lightmap_pack_rect(
                obj, rect[0], rect[1], rect[2], rect[3],
                face_filter=lambda f, mi=mat_idx: f.material_index == mi,
                box_div=36, margin_div=0.45,
            )
            if obj.name not in seen_objs:
                seen_objs.add(obj.name)
                struct_objs.append(obj)

    return {
        "cockpit_root": ck,
        "struct_objs": struct_objs,
        "panel_objs": panel_objs,
    }
