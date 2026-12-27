"""Builds the stepped tandem AH-64D Apache Longbow cockpit in Blender 4.2 LTS.

Aft raised Pilot station (anchored at CK_ORIGIN_BL = (0, 1.85, 2.13) matching
cam_seat = (0, 1.10, -1.85) with model_y = -1.55) + forward CPG station with
TEDAC optical relay housing, M-TADS cowl, and inter-cockpit blast shield.

Strict naming & material invariants:
  - ZERO visible meshes containing 'seat' or 'bulkhead' (HeliBase._tune_materials hides them)
  - Separate animated 3D nodes: AH64_CyclicPivot, AH64_CollectivePivot,
    AH64_TwistGripPivot, AH64_Pedal_L/R, AH64_CondLever_L/R, AH64_RotorBrakeLever,
    AH64_ParkBrakeLever, AH64_StartSelKnob, AH64_Sw_<id>, AH64_Guard_<id>,
    AH64_Btn_mapuS/X, AH64_Btn_mstart/mabort, AH64_DomeLens, AH64_SightReticle
  - 4 panel anchors matching ah64_panels.gd / ah64_cockpit.gd:
      AH64_PanelAnchor_Front, AH64_PanelAnchor_Left,
      AH64_PanelAnchor_Right, AH64_PanelAnchor_Overhead
"""

from __future__ import annotations

import math
import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

import cockpit_common as CC
import heli_lib as H
import heli_weathered_tex as W


# Blender cockpit origin matching Pilot cam_seat=(0, 1.10, -1.85), model_y=-1.55
# -> Godot seat_model=(0, 2.65, -1.85) -> Blender eye=(0, 1.85, 2.65); minus 0.52m = 2.13m
CK_ORIGIN_BL = Vector((0.0, 1.85, 2.13))

PANELS_W = 2048
PANELS_H = 1024

PANEL_RECTS_PX = {
    "front": (0, 0, 1280, 660),
    "oh":    (0, 680, 920, 1024),
    "left":  (1320, 0, 1590, 1024),
    "right": (1660, 0, 1930, 1024),
}

# Godot-local panel placement relative to AH64_PilotCockpit (rot in YXZ radians)
FRONT_POS_GD = (0.0, 0.145, -0.575)
FRONT_ROT_GD = (-0.22, 0.0, 0.0)
FRONT_W, FRONT_H = 0.66, 0.34

LEFT_POS_GD = (-0.405, -0.155, -0.165)
LEFT_ROT_GD = (-1.40, 0.0, 0.0)
LEFT_W, LEFT_H = 0.21, 0.80

RIGHT_POS_GD = (0.405, -0.155, -0.165)
RIGHT_ROT_GD = (-1.40, 0.0, 0.0)
RIGHT_W, RIGHT_H = 0.21, 0.80

OH_POS_GD = (0.0, 0.720, -0.255)
OH_ROT_GD = (0.76, 0.0, 0.0)
OH_W, OH_H = 0.36, 0.14


def get_panel_uv_rect(name: str) -> tuple[float, float, float, float]:
    return CC.get_panel_uv_rect_from_px(PANEL_RECTS_PX, PANELS_W, PANELS_H, name)


def _assign_interior_uv_rect(obj: bpy.types.Object, region: tuple[float, float, float, float]) -> None:
    if obj is None or obj.type != 'MESH' or len(obj.data.polygons) == 0:
        return
    W.pack_islands_into_rect(obj, region[0], region[1], region[2], region[3], angle_limit_deg=66.0, island_margin=0.015)


def _create_panel_anchor(name: str, pos_gd, rot_gd, parent: bpy.types.Object) -> bpy.types.Object:
    empty = bpy.data.objects.new(name, None)
    empty.empty_display_type = 'PLAIN_AXES'
    empty.empty_display_size = 0.05
    empty.location = CC.gd_vec_to_bl(pos_gd)
    empty.rotation_mode = 'XYZ'
    empty.rotation_euler = CC.gd_yxz_to_bl_rot(*rot_gd)
    bpy.context.collection.objects.link(empty)
    empty.parent = parent
    return empty


def _build_panel_quad(name: str, w: float, h: float, rect_key: str, mat, parent: bpy.types.Object) -> bpy.types.Object:
    bm = bmesh.new()
    hw, hh = w * 0.5, h * 0.5
    v0 = bm.verts.new(Vector((-hw, 0.0, -hh)))
    v1 = bm.verts.new(Vector(( hw, 0.0, -hh)))
    v2 = bm.verts.new(Vector(( hw, 0.0,  hh)))
    v3 = bm.verts.new(Vector((-hw, 0.0,  hh)))
    f = bm.faces.new((v0, v1, v2, v3))
    u0, v0_uv, u1, v1_uv = get_panel_uv_rect(rect_key)
    uv_layer = bm.loops.layers.uv.new("UVMap")
    uvs = [(u0, v0_uv), (u1, v0_uv), (u1, v1_uv), (u0, v1_uv)]
    for lp, uv in zip(f.loops, uvs):
        lp[uv_layer].uv = uv
    return CC._add_mesh_obj(name, bm, mat, parent=parent, smooth=False, split_angle=0.0)


def _add_square_pushbtn(dst_static, pos_gd, size_xy: tuple[float, float], mat_dark: int, mat_bevel: int, xf_parent: Matrix, bezel_only: bool = False) -> None:
    bw, bh = size_xy
    CC._add_rbox_gd(dst_static, bw + 0.004, bh + 0.004, 0.005, 0.001, pos_gd, (0, 0, 0), mat_dark, xf_parent)
    if not bezel_only:
        CC._add_rbox_gd(dst_static, bw, bh, 0.006, 0.001, (pos_gd[0], pos_gd[1], pos_gd[2] + 0.004), (0, 0, 0), mat_bevel, xf_parent)


def _add_rect_frame_gd(dst_static, cx: float, cy: float, w_in: float, h_in: float, border: float, depth: float, z_off: float, mat_idx: int, xf_parent: Matrix) -> None:
    """Adds a 4-rail hollow rectangular bezel frame leaving (w_in x h_in) open to SubViewport."""
    w_tot = w_in + 2.0 * border
    CC._add_rbox_gd(dst_static, w_tot, border, depth, 0.001, (cx, cy + (h_in + border) * 0.5, z_off), (0, 0, 0), mat_idx, xf_parent)
    CC._add_rbox_gd(dst_static, w_tot, border, depth, 0.001, (cx, cy - (h_in + border) * 0.5, z_off), (0, 0, 0), mat_idx, xf_parent)
    CC._add_rbox_gd(dst_static, border, h_in, depth, 0.001, (cx - (w_in + border) * 0.5, cy, z_off), (0, 0, 0), mat_idx, xf_parent)
    CC._add_rbox_gd(dst_static, border, h_in, depth, 0.001, (cx + (w_in + border) * 0.5, cy, z_off), (0, 0, 0), mat_idx, xf_parent)


def _create_pushbtn_cap(name: str, pos_gd, size_xy: tuple[float, float], cap_mat, parent: bpy.types.Object) -> bpy.types.Object:
    bm = bmesh.new()
    CC._add_rbox_gd(bm, size_xy[0], size_xy[1], 0.007, 0.001, (0, 0, 0.003), (0, 0, 0), 0, Matrix.Identity(4))
    return CC._add_mesh_obj(
        name, bm, cap_mat, parent=parent, smooth=True, split_angle=35.0,
        loc=CC.gd_vec_to_bl(pos_gd),
    )


def _build_armored_chair(name: str, pos_ck_gd, back_tilt: float, scale_xy: float, mat_interior, region_armor) -> bpy.types.Object:
    """Builds AH-64 Crashworthy Armored Seat (Kevlar/Boron side wings, sculpted cushion, 5-pt harness).
    Name NEVER contains 'seat' or 'bulkhead'."""
    bm = bmesh.new()
    s = scale_xy
    # Base energy-attenuating pedestal + rails
    CC._add_rbox_gd(bm, 0.34 * s, 0.08, 0.36 * s, 0.010, (0.0, 0.04, 0.0), (0, 0, 0), 0, Matrix.Identity(4))
    CC._add_rbox_gd(bm, 0.04, 0.42, 0.04, 0.006, (-0.12 * s, 0.24, 0.17 * s), (0, 0, 0), 0, Matrix.Identity(4))
    CC._add_rbox_gd(bm, 0.04, 0.42, 0.04, 0.006, ( 0.12 * s, 0.24, 0.17 * s), (0, 0, 0), 0, Matrix.Identity(4))
    # Armored bucket pan & lower thighs cushion
    CC._add_rbox_gd(bm, 0.42 * s, 0.08, 0.42 * s, 0.022, (0.0, 0.11, -0.02 * s), (-0.06, 0, 0), 0, Matrix.Identity(4))
    CC._add_rbox_gd(bm, 0.38 * s, 0.05, 0.36 * s, 0.018, (0.0, 0.15, -0.03 * s), (-0.05, 0, 0), 0, Matrix.Identity(4))
    # Armored backrest shell + headrest
    xf_back = CC.gd_yxz_to_bl_mat4((0.0, 0.38, 0.18 * s), (-back_tilt, 0, 0))
    CC._add_rbox_gd(bm, 0.40 * s, 0.56, 0.06, 0.018, (0.0, 0.0, 0.0), (0, 0, 0), 0, xf_back)
    CC._add_rbox_gd(bm, 0.34 * s, 0.44, 0.04, 0.014, (0.0, -0.02, -0.04), (0, 0, 0), 0, xf_back)
    CC._add_rbox_gd(bm, 0.24 * s, 0.18, 0.06, 0.018, (0.0, 0.34, 0.0), (0, 0, 0), 0, xf_back)
    # Iconic Apache side armor wings (hip & shoulder protection)
    for sd in (-1.0, 1.0):
        CC._add_rbox_gd(bm, 0.032, 0.26, 0.28 * s, 0.008, (sd * 0.225 * s, 0.21, 0.04 * s), (0.08, 0, 0), 0, Matrix.Identity(4))
        CC._add_rbox_gd(bm, 0.028, 0.34, 0.18 * s, 0.008, (sd * 0.210 * s, -0.04, -0.08), (0, sd * 0.08, 0), 0, xf_back)
        # Shoulder harness straps
        CC._add_rbox_gd(bm, 0.048, 0.32, 0.014, 0.003, (sd * 0.08 * s, 0.06, -0.062), (0, 0, 0), 0, xf_back)

    obj = CC._add_mesh_obj(
        name, bm, mat_interior, smooth=True, split_angle=35.0,
        loc=CC.gd_vec_to_bl(pos_ck_gd),
    )
    _assign_interior_uv_rect(obj, region_armor)
    return obj


def build_ah64_cockpit(mats: dict, interior_regions: dict) -> dict:
    """Builds the entire AH-64D Pilot + CPG cockpit in Blender and returns key objects."""
    cockpit = bpy.data.objects.new("AH64_PilotCockpit", None)
    cockpit.empty_display_type = 'PLAIN_AXES'
    cockpit.empty_display_size = 0.08
    cockpit.location = CK_ORIGIN_BL
    bpy.context.collection.objects.link(cockpit)

    mat_interior = mats["interior"]
    mat_panels = mats["panels"]
    mat_dark = mats["dark"]
    mat_steel = mats["steel"]
    mat_chrome = mats["chrome"]
    mat_red = mats["red"]
    mat_yellow = mats["yellow"]
    mat_green = mats["green"]
    mat_glass = mats["glass"]
    mat_dome_lens = mats["dome_lens"]
    mat_reticle = mats["reticle"]

    static_mats = [mat_dark, mat_steel, mat_chrome, mat_red, mat_yellow, mat_green, mat_panels]
    # mat index map for static mesh:
    M_DARK, M_STEEL, M_CHROME, M_RED, M_YELLOW, M_GREEN, M_PANELS = 0, 1, 2, 3, 4, 5, 6

    bm_static = bmesh.new()
    bm_glass = bmesh.new()
    bm_shell = bmesh.new()

    # =========================================================================
    # 1. FLOOR TREADPLATE DECKS + INTER-COCKPIT & AFT PARTITIONS (NO 'seat'/'bulkhead')
    # =========================================================================
    # Pilot floor treadplate (y_bl in [1.18, 2.62] -> z_ck in [-0.77, +0.67], z_bl=1.64 -> y_ck=-0.49)
    CC._add_rbox_gd(bm_shell, 0.98, 0.025, 1.38, 0.004, (0.0, -0.490, -0.05), (0, 0, 0), 0, Matrix.Identity(4))
    # Rudder pedal well recesses + footrest rails
    for sd in (-1.0, 1.0):
        CC._add_rbox_gd(bm_shell, 0.18, 0.025, 0.24, 0.004, (sd * 0.145, -0.478, -0.64), (0, 0, 0), 0, Matrix.Identity(4))
    # Left & Right Pilot Side Console Tubs tilted parallel to -1.40 rad console face (stays below faceplate!)
    for sd in (-1.0, 1.0):
        CC._add_rbox_gd(bm_shell, 0.215, 0.28, 0.84, 0.012, (sd * 0.405, -0.305, -0.165), (0.1708, 0, 0), 0, Matrix.Identity(4))
        # Console side kick trim & arm bolster (aft edge clear of subplates)
        CC._add_rbox_gd(bm_shell, 0.03, 0.06, 0.26, 0.010, (sd * 0.295, -0.220, +0.10), (0.1708, 0, 0), 0, Matrix.Identity(4))
    # Center-aft Pilot avionics tunnel behind stick
    CC._add_rbox_gd(bm_shell, 0.22, 0.14, 0.34, 0.010, (0.0, -0.42, -0.46), (0, 0, 0), 0, Matrix.Identity(4))
    # Instrument pedestal riser under Front panel
    CC._add_rbox_gd(bm_shell, 0.56, 0.48, 0.18, 0.014, (0.0, -0.14, -0.68), (-0.18, 0, 0), 0, Matrix.Identity(4))

    shell_obj = CC._add_mesh_obj("AH64_CockpitTubDetails", bm_shell, mat_interior, parent=cockpit, smooth=True, split_angle=35.0)
    _assign_interior_uv_rect(shell_obj, interior_regions["tread"])

    # Inter-cockpit Transparent Blast Shield / Partition (AH64_Partition_Mid, between Pilot & CPG)
    # y_bl = 2.66 -> z_ck = -0.81; bottom frame solid armor, top acrylic shield clear of Pilot windscreen
    bm_mid = bmesh.new()
    CC._add_rbox_gd(bm_mid, 0.94, 0.46, 0.06, 0.010, (0.0, -0.26, -0.82), (0, 0, 0), 0, Matrix.Identity(4))
    CC._add_rbox_gd(bm_mid, 0.72, 0.06, 0.05, 0.008, (0.0,  0.34, -0.82), (0, 0, 0), 0, Matrix.Identity(4))
    for sd in (-1.0, 1.0):
        CC._add_rbox_gd(bm_mid, 0.045, 0.42, 0.045, 0.006, (sd * 0.36, 0.16, -0.82), (0, 0, 0), 0, Matrix.Identity(4))
    mid_obj = CC._add_mesh_obj("AH64_Partition_Mid", bm_mid, mat_interior, parent=cockpit, smooth=True, split_angle=35.0)
    _assign_interior_uv_rect(mid_obj, interior_regions["armor"])
    # Acrylic blast glass inset in AH64_Partition_Mid
    CC._add_rbox_gd(bm_glass, 0.66, 0.32, 0.012, 0.0, (0.0, 0.15, -0.82), (0, 0, 0), 0, Matrix.Identity(4))

    # Aft Cockpit Partition behind Pilot (AH64_Partition_Aft at y_bl=1.23 -> z_ck=+0.62)
    bm_aft = bmesh.new()
    # Lower armored bulkhead (z_bl in [1.64, 2.26], inside hull sill half-width ~0.59m)
    CC._add_rbox_gd(bm_aft, 1.00, 0.62, 0.06, 0.012, (0.0, -0.18, +0.62), (0, 0, 0), 0, Matrix.Identity(4))
    # Upper tapered canopy bulkhead (z_bl in [2.23, 2.82], tapering from 0.96m to 0.68m inside canopy walls)
    bm_aft_up = bmesh.new()
    aft_pts = [
        (-0.48, 0.10, 0.59), ( 0.48, 0.10, 0.59), ( 0.48, 0.10, 0.65), (-0.48, 0.10, 0.65),
        (-0.34, 0.69, 0.59), ( 0.34, 0.69, 0.59), ( 0.34, 0.69, 0.65), (-0.34, 0.69, 0.65),
    ]
    avs = [bm_aft_up.verts.new(CC.gd_vec_to_bl(p)) for p in aft_pts]
    bm_aft_up.faces.new((avs[0], avs[3], avs[2], avs[1]))
    bm_aft_up.faces.new((avs[4], avs[5], avs[6], avs[7]))
    bm_aft_up.faces.new((avs[0], avs[1], avs[5], avs[4]))
    bm_aft_up.faces.new((avs[2], avs[3], avs[7], avs[6]))
    bm_aft_up.faces.new((avs[3], avs[0], avs[4], avs[7]))
    bm_aft_up.faces.new((avs[1], avs[2], avs[6], avs[5]))
    bmesh.ops.recalc_face_normals(bm_aft_up, faces=bm_aft_up.faces)
    bmesh.ops.bevel(bm_aft_up, geom=bm_aft_up.edges[:], offset=0.008, segments=2, affect='EDGES', clamp_overlap=True)
    CC._bm_merge(bm_aft, bm_aft_up, mat_idx=0)
    # Circuit-breaker shelf, avionics LRU ribs, Halon bottle & placard detail
    for k in range(3):
        CC._add_rbox_gd(bm_aft, 0.24, 0.16, 0.08, 0.008, (-0.28 + k * 0.28, -0.18, +0.56), (0, 0, 0), 0, Matrix.Identity(4))
    CC._add_cyl_gd(bm_aft, 0.055, 0.055, 0.34, 14, (0.36, 0.18, 0.55), (0, 0, 0), 0.008, 0, Matrix.Identity(4))
    aft_obj = CC._add_mesh_obj("AH64_Partition_Aft", bm_aft, mat_interior, parent=cockpit, smooth=True, split_angle=35.0)
    _assign_interior_uv_rect(aft_obj, interior_regions["armor"])

    # Armored Chairs (Pilot + CPG) - NEVER named 'seat'!
    pilot_chair = _build_armored_chair("AH64_Chair_Pilot", (0.0, -0.34, +0.06), back_tilt=0.18, scale_xy=1.0, mat_interior=mat_interior, region_armor=interior_regions["armor"])
    pilot_chair.parent = cockpit
    cpg_chair = _build_armored_chair("AH64_Chair_CPG", (0.0, -0.68, -1.62), back_tilt=0.20, scale_xy=0.92, mat_interior=mat_interior, region_armor=interior_regions["armor"])
    cpg_chair.parent = cockpit

    # =========================================================================
    # 2. FORWARD CPG STATION (visible down through front stepped canopy!)
    # =========================================================================
    bm_cpg = bmesh.new()
    # CPG floor deck (y_bl in [2.72, 4.65] -> z_ck in [-2.80, -0.87], z_bl=1.34 -> y_ck=-0.79)
    CC._add_rbox_gd(bm_cpg, 0.86, 0.025, 1.85, 0.004, (0.0, -0.79, -1.82), (0, 0, 0), 0, Matrix.Identity(4))
    # CPG side consoles (left & right)
    for sd in (-1.0, 1.0):
        CC._add_rbox_gd(bm_cpg, 0.18, 0.28, 0.90, 0.012, (sd * 0.35, -0.64, -1.96), (0, 0, 0), 0, Matrix.Identity(4))
    # Iconic CPG TEDAC Optical Relay Tube (ORT) + shrouded display housing + glare shield
    CC._add_rbox_gd(bm_cpg, 0.62, 0.36, 0.24, 0.018, (0.0, -0.44, -2.42), (-0.18, 0, 0), 0, Matrix.Identity(4))
    CC._add_rbox_gd(bm_cpg, 0.28, 0.22, 0.36, 0.020, (0.0, -0.32, -2.38), (0.12, 0, 0), 0, Matrix.Identity(4))
    CC._add_cyl_gd(bm_cpg, 0.075, 0.068, 0.18, 16, (0.0, -0.31, -2.18), (1.57, 0, 0), 0.006, 0, Matrix.Identity(4))
    # CPG side TEDAC grips
    for sd in (-1.0, 1.0):
        CC._add_rbox_gd(bm_cpg, 0.04, 0.14, 0.05, 0.008, (sd * 0.16, -0.36, -2.20), (0.2, 0, 0), 0, Matrix.Identity(4))
    cpg_obj = CC._add_mesh_obj("AH64_CPG_Station", bm_cpg, mat_interior, parent=cockpit, smooth=True, split_angle=35.0)
    _assign_interior_uv_rect(cpg_obj, interior_regions["tub"])

    # =========================================================================
    # 3. FRONT PILOT DASHBOARD (AH64_PanelAnchor_Front)
    # =========================================================================
    anc_front = _create_panel_anchor("AH64_PanelAnchor_Front", FRONT_POS_GD, FRONT_ROT_GD, cockpit)
    xf_front = CC.gd_yxz_to_bl_mat4(FRONT_POS_GD, FRONT_ROT_GD)

    # Dual square green-phosphor MPDs + EUFD + Annunciator + 3 standby dials
    mfd_rects = [
        (-0.200, -0.030, 0.146, 0.146),  # mMfdL
        ( 0.200, -0.030, 0.146, 0.146),  # mMfdR
        ( 0.000,  0.114, 0.220, 0.052),  # EUFD
        (-0.205,  0.114, 0.128, 0.038),  # mAnn
    ]
    standby_dials = [
        ( 0.000,  0.020, 0.036, "ai"),
        (-0.050, -0.068, 0.032, "asi"),
        ( 0.050, -0.068, 0.032, "alt"),
    ]
    subplates_front = [
        (-0.297,  0.064, 0.194, 0.188, 0.0050),
        ( 0.103,  0.064, 0.194, 0.188, 0.0050),
        (-0.123,  0.149, 0.246, 0.070, 0.0045),
        (-0.280,  0.142, 0.150, 0.056, 0.0045),
        ( 0.130,  0.142, 0.150, 0.056, 0.0045),
        (-0.092,  0.069, 0.184, 0.194, 0.0045),
    ]
    CC._add_stepped_faceplate_with_cutouts(
        bm_static, FRONT_W, FRONT_H, "front", subplates_front,
        circles=[(cx, cy, r) for cx, cy, r, _ in standby_dials],
        rects=mfd_rects,
        thickness=0.004,
        mat_panel=M_PANELS, mat_bevel=M_DARK, mat_steel=M_STEEL,
        xf_parent=xf_front, add_fasteners=True, uv_rect_fn=get_panel_uv_rect,
    )

    # 3D MFD bezels with 6 OSB buttons per side + bottom softkeys + corner BRT/VID knobs
    for cx, cy, bw, bh in mfd_rects[:2]:
        CC._add_mfd_bezel_gd(
            bm_static, bm_glass, cx, cy, bw, bh, xf_front,
            mat_dark=M_DARK, mat_steel=M_STEEL, mat_pip=M_CHROME,
            z_off=0.0055, osb_per_side=6, bottom_softkeys=6, corner_knobs=True,
        )

    # EUFD hollow bezel + protective glass + 4 EUFD rocker/detent switches
    _add_rect_frame_gd(bm_static, 0.0, 0.114, 0.220, 0.052, 0.007, 0.010, 0.006, M_DARK, xf_front)
    CC._add_rbox_gd(bm_glass, 0.220, 0.052, 0.002, 0.0, (0.0, 0.114, 0.005), (0, 0, 0), 0, xf_front)
    for sx in (-0.118, 0.118):
        for sy in (0.100, 0.128):
            CC._add_rbox_gd(bm_static, 0.011, 0.013, 0.008, 0.001, (sx, sy, 0.011), (0, 0, 0), M_STEEL, xf_front)

    # Annunciator & Master Caution/Warning hollow bezel
    _add_rect_frame_gd(bm_static, -0.205, 0.114, 0.128, 0.038, 0.006, 0.009, 0.006, M_DARK, xf_front)
    CC._add_rbox_gd(bm_glass, 0.128, 0.038, 0.002, 0.0, (-0.205, 0.114, 0.005), (0, 0, 0), 0, xf_front)

    # Fire Detection T-Handles + Arm/Disch switches on upper-right eyebrow
    for k, fx in enumerate((0.155, 0.205, 0.255)):
        CC._add_rbox_gd(bm_static, 0.038, 0.022, 0.014, 0.002, (fx, 0.124, 0.008), (0, 0, 0), M_RED, xf_front)
        CC._add_rbox_gd(bm_static, 0.028, 0.012, 0.012, 0.002, (fx, 0.124, 0.018), (0, 0, 0), M_YELLOW, xf_front)
        CC._add_rbox_gd(bm_static, 0.018, 0.014, 0.008, 0.001, (fx, 0.095, 0.008), (0, 0, 0), M_DARK, xf_front)

    # 3 Standby Gauge Bezels & Glass Lenses (ai, asi, alt)
    for cx, cy, r, gid in standby_dials:
        CC._add_gauge_bezel_gd(bm_static, bm_glass, cx, cy, r, gid, xf_front, mat_dark=M_DARK, mat_steel=M_STEEL, z_off=0.004)
    # Baro knob on Standby Altimeter & cage knob on Standby AI
    CC._add_cyl_gd(bm_static, 0.006, 0.006, 0.014, 12, (0.080, -0.096, 0.012), (1.57, 0, 0), 0.001, M_CHROME, xf_front)
    CC._add_cyl_gd(bm_static, 0.006, 0.006, 0.014, 12, (-0.030, -0.012, 0.012), (1.57, 0, 0), 0.001, M_CHROME, xf_front)

    # Anti-glare hood / Glare Shield sitting cleanly <= z_bl 2.47 (no windscreen intrusion!)
    CC._add_rbox_gd(bm_static, 0.70, 0.024, 0.22, 0.010, (0.0, 0.180, -0.065), (0.14, 0, 0), M_DARK, xf_front)
    # Side shrouds of glare shield
    for sd in (-1.0, 1.0):
        CC._add_rbox_gd(bm_static, 0.026, 0.34, 0.14, 0.008, (sd * 0.340, 0.0, -0.045), (0, 0, 0), M_DARK, xf_front)

    # Standby Magnetic Compass tucked neatly at top-right of glare shield lip (clear of center boresight)
    CC._add_rbox_gd(bm_static, 0.056, 0.044, 0.046, 0.008, (0.285, 0.205, -0.02), (0, 0, 0), M_DARK, xf_front)
    CC._add_rbox_gd(bm_glass, 0.036, 0.022, 0.006, 0.0, (0.285, 0.205, 0.004), (0, 0, 0), 0, xf_front)

    # NVG Glare-Shield Utility Floodlamp Cans (L/R)
    for tag, sd in (("L", -1.0), ("R", 1.0)):
        bm_lamp = bmesh.new()
        CC._add_cyl_gd(bm_lamp, 0.014, 0.018, 0.040, 12, (0, 0, 0), (0.85, 0, 0), 0.002, 0, Matrix.Identity(4))
        CC._add_mesh_obj(
            f"AH64_Lamp_Nvg_{tag}", bm_lamp, mat_dark, parent=anc_front,
            smooth=True, split_angle=35.0,
            loc=CC.gd_vec_to_bl((sd * 0.255, 0.182, 0.022)),
        )

    # IHADSS Optical Boresight Reticle / Combiner Unit above glare shield (compact, offset slightly left-high clear of center)
    comb_pos = (0.0, 0.245, 0.015)
    CC._add_rbox_gd(bm_static, 0.048, 0.026, 0.052, 0.005, (0.0, 0.212, -0.015), (0, 0, 0), M_DARK, xf_front)
    bm_comb = bmesh.new()
    CC._add_rbox_gd(bm_comb, 0.088, 0.068, 0.003, 0.001, (0, 0, 0), (0.45, 0, 0), 0, Matrix.Identity(4))
    CC._add_mesh_obj("AH64_SightCombiner", bm_comb, mat_glass, parent=anc_front, smooth=False, split_angle=0.0, loc=CC.gd_vec_to_bl(comb_pos))
    bm_ret = bmesh.new()
    rhw, rhh = 0.032, 0.026
    xf_ret = CC.gd_yxz_to_bl_mat4((0, 0, 0.001), (0.45, 0, 0))
    rv0 = bm_ret.verts.new(xf_ret @ CC.gd_vec_to_bl((-rhw, -rhh, 0.0)))
    rv1 = bm_ret.verts.new(xf_ret @ CC.gd_vec_to_bl(( rhw, -rhh, 0.0)))
    rv2 = bm_ret.verts.new(xf_ret @ CC.gd_vec_to_bl(( rhw,  rhh, 0.0)))
    rv3 = bm_ret.verts.new(xf_ret @ CC.gd_vec_to_bl((-rhw,  rhh, 0.0)))
    rf = bm_ret.faces.new((rv0, rv1, rv2, rv3))
    ruv = bm_ret.loops.layers.uv.new("UVMap")
    for lp, uv in zip(rf.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
        lp[ruv].uv = uv
    CC._add_mesh_obj("AH64_SightReticle", bm_ret, mat_reticle, parent=anc_front, smooth=False, split_angle=0.0, loc=CC.gd_vec_to_bl(comb_pos))

    # =========================================================================
    # 4. LEFT CONSOLE (AH64_PanelAnchor_Left) - Power, APU, Start, Fuel, Power Levers
    # =========================================================================
    anc_left = _create_panel_anchor("AH64_PanelAnchor_Left", LEFT_POS_GD, LEFT_ROT_GD, cockpit)
    xf_left = CC.gd_yxz_to_bl_mat4(LEFT_POS_GD, LEFT_ROT_GD)

    subplates_left = [
        (-0.095,  0.330, 0.190, 0.220, 0.0045),  # Power / Fuel / Serviceability subpanel
        (-0.095,  0.095, 0.190, 0.130, 0.0045),  # APU & Engine Start / Abort subpanel
        (-0.095, -0.065, 0.190, 0.240, 0.0045),  # Dual T700 Power Levers quadrant bay
        (-0.095, -0.315, 0.190, 0.060, 0.0045),  # Master Arm / Aft utility spacer
    ]
    CC._add_stepped_faceplate_with_cutouts(
        bm_static, LEFT_W, LEFT_H, "left", subplates_left,
        circles=(), rects=(), thickness=0.004,
        mat_panel=M_PANELS, mat_bevel=M_DARK, mat_steel=M_STEEL,
        xf_parent=xf_left, add_fasteners=True, uv_rect_fn=get_panel_uv_rect,
    )

    left_switches = [
        ("msvc", (-0.052,  0.275, 0.006), False, M_CHROME),
        ("mpL",  ( 0.048,  0.275, 0.006), False, M_CHROME),
        ("mfcL", (-0.052,  0.185, 0.006), True,  M_RED),
        ("mfcR", ( 0.048,  0.185, 0.006), True,  M_RED),
    ]
    for sw_id, lpos, guarded, tip_m in left_switches:
        CC._add_toggle_hardware(
            bm_static, lpos, 1.0, guarded, xf_left,
            mat_dark=M_DARK, mat_steel=M_STEEL, mat_yellow=M_YELLOW, mat_red=M_RED,
            include_lever_static=False,
        )
        CC._create_toggle_lever_obj(
            f"AH64_Sw_{sw_id}", lpos, 1.0,
            mat_red if tip_m == M_RED else mat_chrome,
            anc_left, mat_steel,
        )
        if guarded:
            CC._create_guard_obj(f"AH64_Guard_{sw_id}", lpos, 1.0, mat_red, anc_left)

    # APU Start/Stop & Engine Start/Abort illuminated push-buttons
    for bid, bpos, bmat in (
        ("mapuS",  (-0.052,  0.075, 0.005), mat_green),
        ("mapuX",  ( 0.048,  0.075, 0.005), mat_yellow),
        ("mstart", (-0.052, -0.025, 0.005), mat_green),
        ("mabort", ( 0.048, -0.025, 0.005), mat_red),
    ):
        _add_square_pushbtn(bm_static, bpos, (0.026, 0.020), M_DARK, M_STEEL, xf_left, bezel_only=True)
        _create_pushbtn_cap(f"AH64_Btn_{bid}", bpos, (0.024, 0.018), bmat, anc_left)

    # 3-position Engine Start Selector Rotary (OFF / ENG 1 / ENG 2)
    msel_pos = (0.0, 0.025, 0.005)
    CC._add_cyl_gd(bm_static, 0.018 * 1.15, 0.018 * 1.25, 0.003, 14, pos_gd=msel_pos, rot_gd=(math.pi * 0.5, 0, 0), mat_idx=M_STEEL, xf_parent=xf_left)
    bm_sel = bmesh.new()
    CC._add_cyl_gd(bm_sel, 0.014, 0.012, 0.016, 12, (0, 0, 0.008), (1.57, 0, 0), 0.002, 0, Matrix.Identity(4))
    CC._add_rbox_gd(bm_sel, 0.005, 0.028, 0.010, 0.001, (0, 0.003, 0.012), (0, 0, 0), 0, Matrix.Identity(4))
    CC._add_mesh_obj("AH64_StartSelKnob", bm_sel, mat_dark, parent=anc_left, smooth=True, split_angle=35.0, loc=CC.gd_vec_to_bl(msel_pos))

    # Dual Gated T700 Power Levers (mcondL, mcondR) with slotted quadrant tracks
    for side_tag, lx in (("L", -0.046), ("R", 0.046)):
        # Slotted quadrant track rails + OFF/IDLE/FLY detents
        CC._add_rbox_gd(bm_static, 0.032, 0.210, 0.022, 0.004, (lx, -0.185, 0.011), (0, 0, 0), M_DARK, xf_left)
        CC._add_rbox_gd(bm_static, 0.006, 0.190, 0.008, 0.001, (lx - 0.013, -0.185, 0.023), (0, 0, 0), M_YELLOW, xf_left)
        # Animated Power Lever pivot at panel center (-0.185)
        bm_cl = bmesh.new()
        CC._add_cyl_gd(bm_cl, 0.008, 0.008, 0.068, 12, (0, 0, 0.034), (1.57, 0, 0), 0.001, 0, Matrix.Identity(4))
        CC._add_rbox_gd(bm_cl, 0.032, 0.026, 0.022, 0.006, (0, 0, 0.068), (0, 0, 0), 0, Matrix.Identity(4))
        CC._add_mesh_obj(
            f"AH64_CondLever_{side_tag}", bm_cl, mat_dark, parent=anc_left,
            smooth=True, split_angle=35.0, loc=CC.gd_vec_to_bl((lx, -0.185, 0.014)),
        )

    # =========================================================================
    # 5. RIGHT CONSOLE (AH64_PanelAnchor_Right) - Electrics, Lighting, KU, Park Brake
    # =========================================================================
    anc_right = _create_panel_anchor("AH64_PanelAnchor_Right", RIGHT_POS_GD, RIGHT_ROT_GD, cockpit)
    xf_right = CC.gd_yxz_to_bl_mat4(RIGHT_POS_GD, RIGHT_ROT_GD)

    ku_rect = (0.0, -0.145, 0.145, 0.044)
    subplates_right = [
        (-0.095,  0.305, 0.190, 0.160, 0.0045),  # Electrical Bus (BATT, GEN L/R)
        (-0.095,  0.135, 0.190, 0.120, 0.0045),  # Exterior & NVG Lighting (BEACON, NAV, LDG, DOME)
        (-0.095, -0.060, 0.190, 0.250, 0.0045),  # KU (Keyboard Unit)
    ]
    CC._add_stepped_faceplate_with_cutouts(
        bm_static, RIGHT_W, RIGHT_H, "right", subplates_right,
        circles=(), rects=[ku_rect], thickness=0.004,
        mat_panel=M_PANELS, mat_bevel=M_DARK, mat_steel=M_STEEL,
        xf_parent=xf_right, add_fasteners=True, uv_rect_fn=get_panel_uv_rect,
    )
    # KU Display hollow bezel + glass + tactile keypad grid below display
    _add_rect_frame_gd(bm_static, 0.0, -0.145, 0.145, 0.044, 0.006, 0.009, 0.006, M_DARK, xf_right)
    CC._add_rbox_gd(bm_glass, 0.145, 0.044, 0.002, 0.0, (0.0, -0.145, 0.005), (0, 0, 0), 0, xf_right)
    for row in range(4):
        for col in range(6):
            kx = -0.062 + col * 0.025
            ky = -0.200 - row * 0.024
            CC._add_rbox_gd(bm_static, 0.016, 0.016, 0.006, 0.001, (kx, ky, 0.006), (0, 0, 0), M_DARK, xf_right)

    right_switches = [
        ("batt",    (-0.052,  0.260, 0.006), False),
        ("mgenL",   (-0.052,  0.185, 0.006), False),
        ("mgenR",   ( 0.048,  0.185, 0.006), False),
        ("mbeacon", (-0.052,  0.105, 0.006), False),
        ("nav",     ( 0.048,  0.105, 0.006), False),
        ("ldg",     (-0.052,  0.035, 0.006), False),
        ("dome",    ( 0.048,  0.035, 0.006), False),
    ]
    for sw_id, rpos, guarded in right_switches:
        CC._add_toggle_hardware(
            bm_static, rpos, 1.0, guarded, xf_right,
            mat_dark=M_DARK, mat_steel=M_STEEL, mat_yellow=M_YELLOW, mat_red=M_RED,
            include_lever_static=False,
        )
        CC._create_toggle_lever_obj(f"AH64_Sw_{sw_id}", rpos, 1.0, mat_chrome, anc_right, mat_steel)

    # Park Brake Pull-Handle (mpbrake) on forward-inboard bezel of right console (clear of switches)
    pbrk_pos = (-0.045, 0.345, 0.014)
    CC._add_rbox_gd(bm_static, 0.044, 0.044, 0.018, 0.003, pbrk_pos, (0, 0, 0), M_DARK, xf_right)
    bm_pbrk = bmesh.new()
    CC._add_cyl_gd(bm_pbrk, 0.007, 0.007, 0.036, 10, (0, 0, 0.018), (1.57, 0, 0), 0.001, 0, Matrix.Identity(4))
    CC._add_rbox_gd(bm_pbrk, 0.052, 0.016, 0.014, 0.004, (0, 0, 0.036), (0, 0, 0), 0, Matrix.Identity(4))
    CC._add_mesh_obj("AH64_ParkBrakeLever", bm_pbrk, mat_yellow, parent=anc_right, smooth=True, split_angle=35.0, loc=CC.gd_vec_to_bl(pbrk_pos))

    # =========================================================================
    # 6. OVERHEAD PANEL (AH64_PanelAnchor_Overhead) - Hydraulic Override, Rotor Brake, Dome Light
    # =========================================================================
    anc_oh = _create_panel_anchor("AH64_PanelAnchor_Overhead", OH_POS_GD, OH_ROT_GD, cockpit)
    xf_oh = CC.gd_yxz_to_bl_mat4(OH_POS_GD, OH_ROT_GD)
    # Structural overhead bridge housing holding panel cleanly under canopy roof
    CC._add_rbox_gd(bm_static, OH_W + 0.03, OH_H + 0.03, 0.046, 0.010, (0.0, 0.0, -0.025), (0, 0, 0), M_DARK, xf_oh)
    CC._add_stepped_faceplate_with_cutouts(
        bm_static, OH_W, OH_H, "oh",
        [(-0.1525, 0.055, 0.115, 0.110, 0.0045), (-0.0325, 0.055, 0.065, 0.110, 0.0045), (0.0375, 0.055, 0.115, 0.110, 0.0045)],
        circles=(), rects=(), thickness=0.004,
        mat_panel=M_PANELS, mat_bevel=M_DARK, mat_steel=M_STEEL,
        xf_parent=xf_oh, add_fasteners=True, uv_rect_fn=get_panel_uv_rect,
    )

    # Hydraulic Override toggle (mhyd) - guarded
    mhyd_pos = (-0.095, -0.006, 0.006)
    CC._add_toggle_hardware(bm_static, mhyd_pos, 1.0, True, xf_oh, mat_dark=M_DARK, mat_steel=M_STEEL, mat_yellow=M_YELLOW, mat_red=M_RED, include_lever_static=False)
    CC._create_toggle_lever_obj("AH64_Sw_mhyd", mhyd_pos, 1.0, mat_red, anc_oh, mat_steel)
    CC._create_guard_obj("AH64_Guard_mhyd", mhyd_pos, 1.0, mat_red, anc_oh)

    # NVG Dome Light Fixture (AH64_DomeLens)
    dome_pos = (0.0, 0.018, 0.008)
    CC._add_cyl_gd(bm_static, 0.024, 0.022, 0.012, 16, (0.0, 0.018, 0.006), (1.57, 0, 0), 0.002, M_DARK, xf_oh)
    bm_dome = bmesh.new()
    CC._add_sphere_gd(bm_dome, 0.018, 12, 8, pos_gd=(0, 0, 0), mat_idx=0)
    bmesh.ops.scale(bm_dome, vec=(1.0, 0.45, 1.0), verts=bm_dome.verts)
    CC._add_mesh_obj("AH64_DomeLens", bm_dome, mat_dome_lens, parent=anc_oh, smooth=True, split_angle=35.0, loc=CC.gd_vec_to_bl(dome_pos))

    # Rotor Brake Lever (rbrake) - yellow/black handle
    rbrk_pos = (0.095, 0.004, 0.006)
    CC._add_rbox_gd(bm_static, 0.036, 0.088, 0.014, 0.003, rbrk_pos, (0, 0, 0), M_DARK, xf_oh)
    bm_rb = bmesh.new()
    CC._add_cyl_gd(bm_rb, 0.007, 0.007, 0.068, 12, (0, 0, 0.034), (1.57, 0, 0), 0.001, 0, Matrix.Identity(4))
    CC._add_rbox_gd(bm_rb, 0.024, 0.030, 0.024, 0.006, (0, 0, 0.068), (0, 0, 0), 0, Matrix.Identity(4))
    CC._add_mesh_obj("AH64_RotorBrakeLever", bm_rb, mat_yellow, parent=anc_oh, smooth=True, split_angle=35.0, loc=CC.gd_vec_to_bl(rbrk_pos))

    # =========================================================================
    # 7. FLIGHT CONTROLS (Cyclic, Collective + Twist Grip, Anti-Torque Pedals)
    # =========================================================================
    # Cyclic stick between Pilot's knees (pivot at floor, grip well below front MFD bottom)
    bm_cyc = bmesh.new()
    CC._add_cyl_gd(bm_cyc, 0.034, 0.024, 0.055, 14, (0, 0.025, 0), (0, 0, 0), 0.004, 0, Matrix.Identity(4))  # rubber gaiter
    CC._add_tube_gd(bm_cyc, [(0.0, 0.04, 0.0), (0.0, 0.22, -0.02), (0.0, 0.34, +0.06)], 0.013, 12, 0)
    # Apache sculpted flight grip (trigger, trim hat, weapon action thumb switch)
    CC._add_cyl_gd(bm_cyc, 0.020, 0.018, 0.105, 12, (0.0, 0.39, 0.075), (-0.18, 0, 0), 0.004, 0, Matrix.Identity(4))
    CC._add_rbox_gd(bm_cyc, 0.044, 0.032, 0.042, 0.006, (0.0, 0.445, 0.080), (-0.22, 0, 0), 0, Matrix.Identity(4))
    CC._add_mesh_obj("AH64_CyclicPivot", bm_cyc, mat_dark, parent=cockpit, smooth=True, split_angle=35.0, loc=CC.gd_vec_to_bl((0.0, -0.45, -0.34)))

    # Collective Arm + Twist Throttle (left of Pilot thigh x=-0.225, safely clear of left console x=-0.30..-0.51)
    coll_piv = CC._add_mesh_obj(
        "AH64_CollectivePivot",
        bmesh.new(), mat_dark, parent=cockpit, smooth=True, split_angle=35.0,
        loc=CC.gd_vec_to_bl((-0.225, -0.43, -0.04)),
    )
    bm_coll = bmesh.new()
    CC._add_cyl_gd(bm_coll, 0.026, 0.026, 0.045, 12, (0, 0, 0), (0, 0, 1.57), 0.003, 0, Matrix.Identity(4))
    CC._add_tube_gd(bm_coll, [(0.0, 0.0, 0.0), (0.0, 0.16, -0.18), (0.0, 0.24, -0.30)], 0.013, 12, 0)
    bm_coll.to_mesh(coll_piv.data)
    bm_coll.free()
    coll_piv.data.update()

    # Collective head + twist throttle grip
    bm_tw = bmesh.new()
    CC._add_cyl_gd(bm_tw, 0.021, 0.019, 0.115, 12, (0, 0.025, -0.032), (1.05, 0, 0), 0.004, 0, Matrix.Identity(4))
    CC._add_rbox_gd(bm_tw, 0.050, 0.048, 0.044, 0.008, (0, 0.062, -0.088), (-0.42, 0, 0), 0, Matrix.Identity(4))
    CC._add_mesh_obj(
        "AH64_TwistGripPivot", bm_tw, mat_dark, parent=coll_piv, smooth=True, split_angle=35.0,
        loc=CC.gd_vec_to_bl((0.0, 0.24, -0.30)),
    )

    # Anti-Torque Pedals (L & R)
    for tag, sd in (("L", -1.0), ("R", 1.0)):
        bm_ped = bmesh.new()
        CC._add_rbox_gd(bm_ped, 0.095, 0.115, 0.018, 0.004, (0, 0.02, 0.0), (-0.25, 0, 0), 0, Matrix.Identity(4))
        CC._add_cyl_gd(bm_ped, 0.009, 0.009, 0.09, 10, (0, -0.02, -0.03), (0.4, 0, 0), 0.001, 0, Matrix.Identity(4))
        CC._add_mesh_obj(
            f"AH64_Pedal_{tag}", bm_ped, mat_steel, parent=cockpit, smooth=True, split_angle=35.0,
            loc=CC.gd_vec_to_bl((sd * 0.145, -0.40, -0.64)),
        )

    # Finalize merged static hardware + gauge/MFD glass meshes
    CC._add_mesh_obj("AH64_CockpitStatic", bm_static, static_mats, parent=cockpit, smooth=True, split_angle=35.0)
    CC._add_mesh_obj("AH64_GaugeGlass", bm_glass, mat_glass, parent=cockpit, smooth=False, split_angle=0.0)

    return {
        "cockpit": cockpit,
        "anc_front": anc_front,
        "anc_left": anc_left,
        "anc_right": anc_right,
        "anc_oh": anc_oh,
    }
