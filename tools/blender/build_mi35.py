"""Builds the reference-matched, weathered Mil Mi-35M Hind-E (.glb & .blend) in Blender 4.2 LTS.

Generates all pure-NumPy weathered PBR maps via `heli_weathered_tex.py`, builds the sculpted
Hind-E exterior (`mi35_exterior.py`) and modernized dark-charcoal/matte-black glass-MFD cockpit
(`mi35_cockpit.py`), runs safe Cycles AO baking onto non-overlapping UV maps, and exports
`native/models/mi35.glb` strictly within Forward+ real-time budgets.
"""

from __future__ import annotations

import math
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import bpy
import numpy as np

import heli_lib as H
import heli_weathered_tex as W
import mi35_cockpit as CK
import mi35_exterior as EXT


# ---------------------------------------------------------------------------
# PURE-NUMPY MI-35M TEXTURE GENERATION (ZERO PIL DEPENDENCY)
# ---------------------------------------------------------------------------

def _draw_circle_outline(arr: np.ndarray, cx: float, cy: float, r: float, thick: float, col: tuple[float, float, float]) -> None:
    h, w = arr.shape[:2]
    x0, x1 = max(0, int(cx - r - thick - 2)), min(w, int(cx + r + thick + 3))
    y0, y1 = max(0, int(cy - r - thick - 2)), min(h, int(cy + r + thick + 3))
    if x1 <= x0 or y1 <= y0:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1]
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    m = (d >= r - thick * 0.5) & (d <= r + thick * 0.5)
    arr[y0:y1, x0:x1, :3][m] = col


def _fill_circle(arr: np.ndarray, cx: float, cy: float, r: float, col: tuple[float, float, float]) -> None:
    h, w = arr.shape[:2]
    x0, x1 = max(0, int(cx - r - 2)), min(w, int(cx + r + 3))
    y0, y1 = max(0, int(cy - r - 2)), min(h, int(cy + r + 3))
    if x1 <= x0 or y1 <= y0:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1]
    m = (xx - cx) ** 2 + (yy - cy) ** 2 <= r * r
    arr[y0:y1, x0:x1, :3][m] = col


def _fill_rect(arr: np.ndarray, x0: int, y0: int, x1: int, y1: int, col: tuple[float, float, float]) -> None:
    h, w = arr.shape[:2]
    cx0, cx1 = max(0, int(x0)), min(w, int(x1))
    cy0, cy1 = max(0, int(y0)), min(h, int(y1))
    if cx1 > cx0 and cy1 > cy0:
        arr[cy0:cy1, cx0:cx1, :3] = col


def _stroke_rect(arr: np.ndarray, x0: int, y0: int, x1: int, y1: int, thick: int, col: tuple[float, float, float]) -> None:
    t = max(1, int(thick))
    _fill_rect(arr, x0, y0, x1, y0 + t, col)
    _fill_rect(arr, x0, y1 - t, x1, y1, col)
    _fill_rect(arr, x0, y0, x0 + t, y1, col)
    _fill_rect(arr, x1 - t, y0, x1, y1, col)


def _generate_cockpit_panel_atlas(tex_dir: str) -> tuple[str, str, str, str]:
    W_PX, H_PX = CK.PANEL_ATLAS_W, CK.PANEL_ATLAS_H
    # Dark charcoal structural frame base (#1e2228 -> (0.118, 0.133, 0.157)) — ZERO turquoise!
    charcoal_rgb = (30 / 255.0, 34 / 255.0, 40 / 255.0)
    charcoal_dark = (20 / 255.0, 23 / 255.0, 28 / 255.0)
    charcoal_light = (46 / 255.0, 52 / 255.0, 60 / 255.0)
    krinkle_rgb = (17 / 255.0, 20 / 255.0, 24 / 255.0)     # #111418 matte anodized-black
    well_rgb = (4 / 255.0, 5 / 255.0, 7 / 255.0)
    stencil_rgb = (234 / 255.0, 240 / 255.0, 244 / 255.0)
    stencil_dim = (178 / 255.0, 188 / 255.0, 198 / 255.0)
    amber_rgb = (0.94, 0.72, 0.18)
    nvg_grn_rgb = (0.24, 0.86, 0.48)

    alb, hmap, orm = W.make_painted_metal(
        H_PX, W_PX, base_rgb=charcoal_rgb, dark_rgb=charcoal_dark,
        rough=0.58, metal=0.18, chip_intensity=0.28, grime_intensity=0.14, seed=3541,
    )
    kr_alb, kr_h, kr_orm = W.make_anodized_krinkle(
        H_PX, W_PX, base_rgb=krinkle_rgb, rough=0.74, metal=0.10, grain_amp=0.024, wear_amount=0.14, seed=3542,
    )
    em = np.zeros((H_PX, W_PX, 3), dtype=np.float32)

    def make_mapper(rect_key: str, w_m: float, h_m: float):
        x0, y0, x1, y1 = CK.PANEL_RECTS_PX[rect_key]
        pw, ph = x1 - x0, y1 - y0
        cx, cy = (x0 + x1) * 0.5, (y0 + y1) * 0.5
        sx, sy = pw / w_m, ph / h_m

        def p2(xm: float, ym: float) -> tuple[float, float]:
            return (cx + xm * sx, cy - ym * sy)

        def m2px(xm: float, ym: float, wm: float, hm: float) -> tuple[int, int, int, int]:
            px, py = p2(xm, ym)
            return (int(px), int(py), int(px + wm * sx), int(py + hm * sy))

        return p2, m2px, sx, (x0, y0, x1, y1)

    def paint_krinkle_subplate(rect_px: tuple[int, int, int, int], title: str = "", title_h: float = 14.0) -> None:
        rx0, ry0, rx1, ry1 = rect_px
        sx0, sx1 = max(2, rx0), min(W_PX - 2, rx1)
        sy0, sy1 = max(2, ry0), min(H_PX - 2, ry1)
        # Contact AO shadow on charcoal housing
        _fill_rect(alb, sx0 - 6, sy0 - 6, sx1 + 6, sy1 + 6, (0.04, 0.05, 0.06))
        _fill_rect(alb, sx0 - 3, sy0 - 3, sx1 + 3, sy1 + 3, (0.02, 0.025, 0.03))
        alb[sy0:sy1, sx0:sx1] = kr_alb[sy0:sy1, sx0:sx1]
        hmap[sy0:sy1, sx0:sx1] = kr_h[sy0:sy1, sx0:sx1]
        orm[sy0:sy1, sx0:sx1] = kr_orm[sy0:sy1, sx0:sx1]
        _stroke_rect(alb, sx0, sy0, sx1, sy1, 2, (0.24, 0.27, 0.30))
        _stroke_rect(alb, sx0 + 2, sy0 + 2, sx1 - 2, sy1 - 2, 2, (0.04, 0.05, 0.06))
        # 4 corner slotted screws
        ins = min(14, (sx1 - sx0) // 10, (sy1 - sy0) // 10)
        for sx in (sx0 + ins, sx1 - ins):
            for sy in (sy0 + ins, sy1 - ins):
                _fill_circle(alb, sx, sy, 6.5, (0.04, 0.05, 0.06))
                _fill_circle(alb, sx, sy, 5.0, (0.50, 0.54, 0.58))
                _fill_rect(alb, sx - 4, sy - 1, sx + 4, sy + 1, (0.06, 0.07, 0.08))
                hmap[max(0, sy - 5):min(H_PX, sy + 5), max(0, sx - 5):min(W_PX, sx + 5)] = 0.78
        if title:
            tx = (sx0 + sx1) * 0.5
            ty = sy0 + title_h * 0.9 + 5
            tw = len(title) * title_h * 0.86 + 18
            _fill_rect(alb, int(tx - tw * 0.5), int(ty - title_h * 0.75), int(tx + tw * 0.5), int(ty + title_h * 0.75), charcoal_dark)
            _stroke_rect(alb, int(tx - tw * 0.5), int(ty - title_h * 0.75), int(tx + tw * 0.5), int(ty + title_h * 0.75), 2, charcoal_light)
            W.draw_vector_text(alb, title, tx, ty, title_h, color=stencil_rgb, em_img=em)

    def paint_switch_esc(p2, sx: float, xm: float, ym: float, label: str, top_t: str = "ВКЛ", bot_t: str = "ОТКЛ", guarded: bool = False, lbl_h: float = 12.0) -> None:
        cx, cy = p2(xm, ym)
        bw = (0.040 if guarded else 0.030) * sx
        bh = 0.044 * sx
        bx0, by0, bx1, by1 = int(cx - bw * 0.5), int(cy - bh * 0.5), int(cx + bw * 0.5), int(cy + bh * 0.5)
        _fill_rect(alb, bx0, by0, bx1, by1, (0.05, 0.06, 0.07))
        _stroke_rect(alb, bx0, by0, bx1, by1, 2, (0.85, 0.67, 0.14) if guarded else (0.34, 0.38, 0.42))
        if label:
            W.draw_vector_text(alb, label, cx, by0 - lbl_h * 0.8, lbl_h, color=stencil_rgb, em_img=em)
        if top_t:
            W.draw_vector_text(alb, top_t, cx, by0 + 9, 9.0, color=stencil_dim, em_img=em)
        if bot_t:
            W.draw_vector_text(alb, bot_t, cx, by1 - 9, 9.0, color=(0.56, 0.60, 0.64), em_img=em)

    def paint_ctrl_ring(p2, sx: float, xm: float, ym: float, rm: float, label: str, ring_col=(0.44, 0.49, 0.53), sz: float = 11.0) -> None:
        cx, cy = p2(xm, ym)
        rr = rm * sx
        _fill_circle(alb, cx, cy, rr * 1.18, (0.03, 0.04, 0.05))
        _draw_circle_outline(alb, cx, cy, rr, 3.0, ring_col)
        if label:
            W.draw_vector_text(alb, label, cx, cy - rr - sz * 0.85, sz, color=stencil_rgb, em_img=em)

    def paint_azs_pad(p2, sx: float, cx_m: float, cy_m: float, cols: int, rows: int, dx_m: float, dy_m: float, labels: list[str]) -> None:
        x0 = cx_m - (cols - 1) * dx_m * 0.5
        y0 = cy_m + (rows - 1) * dy_m * 0.5
        idx = 0
        for r in range(rows):
            for c in range(cols):
                px, py = p2(x0 + c * dx_m, y0 - r * dy_m)
                rr = 0.0085 * sx
                _fill_circle(alb, px, py, rr * 1.25, (0.03, 0.04, 0.05))
                _fill_circle(alb, px, py, rr, (0.14, 0.16, 0.18))
                _draw_circle_outline(alb, px, py, rr, 2.0, (0.64, 0.68, 0.72))
                if idx < len(labels) and labels[idx]:
                    W.draw_vector_text(alb, labels[idx], px, py + rr + 9, 9.0, color=stencil_dim, em_img=em)
                idx += 1

    # ---- A. FRONT DASHBOARD (0.72 x 0.41 m) ----
    p2, m2px, sx, f_rect = make_mapper("front", 0.72, 0.41)
    _stroke_rect(alb, f_rect[0] + 6, f_rect[1] + 6, f_rect[2] - 6, f_rect[3] - 6, 3, charcoal_light)
    paint_krinkle_subplate(m2px(-0.318, 0.190, 0.636, 0.034), "")
    paint_krinkle_subplate(m2px(-0.340, 0.150, 0.272, 0.320), "МФИ-Л · ПНК", title_h=14.0)
    paint_krinkle_subplate(m2px(-0.062, 0.150, 0.124, 0.320), "РЕЗЕРВ", title_h=13.0)
    paint_krinkle_subplate(m2px(0.068,  0.150, 0.272, 0.320), "МФИ-П · ДВИГ", title_h=14.0)
    W.draw_vector_text(alb, "МИ-35М · МФИ-10-6М", *p2(-0.204, -0.184), 14.0, color=stencil_rgb, em_img=em)
    W.draw_vector_text(alb, "ВК-2500 · ПРНК", *p2(0.204, -0.184), 14.0, color=stencil_rgb, em_img=em)
    for gx, gy, gr in ((0.0, 0.088, 0.035), (0.0, -0.002, 0.033), (0.0, -0.088, 0.033)):
        cx, cy = p2(gx, gy)
        rr = gr * sx
        _fill_rect(alb, int(cx - rr * 1.1), int(cy - rr * 1.1), int(cx + rr * 1.1), int(cy + rr * 1.1), (0.05, 0.06, 0.07))
        _fill_circle(alb, cx, cy, rr * 0.98, well_rgb)

    # ---- B. LEFT CONSOLE (0.24 x 0.90 m) ----
    p2, m2px, sx, _ = make_mapper("left", 0.24, 0.90)
    paint_krinkle_subplate(m2px(-0.112,  0.428, 0.088, 0.224), "", title_h=12.0)
    paint_krinkle_subplate(m2px(-0.018,  0.428, 0.130, 0.224), "ЗАПУСК АИ-9В", title_h=12.0)
    paint_krinkle_subplate(m2px(-0.112,  0.188, 0.080, 0.165), "", title_h=12.0)
    paint_krinkle_subplate(m2px(-0.024,  0.188, 0.136, 0.165), "Р-863 · АРК", title_h=12.0)
    paint_krinkle_subplate(m2px(-0.112,  0.008, 0.224, 0.185), "ТОПЛИВО · ПОЖАР", title_h=13.0)
    paint_krinkle_subplate(m2px(-0.112, -0.192, 0.124, 0.235), "АЗС · ПЗУ", title_h=12.0)
    paint_krinkle_subplate(m2px( 0.018, -0.192, 0.094, 0.235), "ЛЕВ / ПРАВ", title_h=12.0)

    paint_switch_esc(p2, sx, -0.068, 0.220, "СТРАВЛ", "ОТКР", "ЗАКР", True, 10.0)
    paint_ctrl_ring(p2, sx, 0.012, 0.336, 0.020, "АИ-9В", (0.20, 0.78, 0.38), 11.0)
    paint_ctrl_ring(p2, sx, 0.078, 0.336, 0.020, "СТОП", (0.85, 0.22, 0.18), 11.0)
    paint_ctrl_ring(p2, sx, 0.012, 0.276, 0.019, "ЛЕВ-ПРАВ", stencil_dim, 10.0)
    paint_ctrl_ring(p2, sx, 0.078, 0.276, 0.020, "ЗАПУСК", (0.20, 0.78, 0.38), 11.0)
    paint_ctrl_ring(p2, sx, 0.078, 0.226, 0.016, "ПРЕКР", (0.85, 0.22, 0.18), 10.0)
    paint_switch_esc(p2, sx, -0.072, 0.066, "БЕДСТВ", "ВКЛ", "ВЫКЛ", True, 10.0)
    paint_ctrl_ring(p2, sx, 0.010, 0.064, 0.019, "ГРОМК", stencil_dim, 10.0)
    paint_ctrl_ring(p2, sx, 0.076, 0.064, 0.019, "ЧАСТ", stencil_dim, 10.0)
    paint_switch_esc(p2, sx, -0.086, -0.105, "ОЧИСТ", "ВКЛ", "ОТКЛ", False, 10.0)
    paint_switch_esc(p2, sx, -0.043, -0.105, "РАСХОД", "ВКЛ", "ОТКЛ", False, 10.0)
    paint_switch_esc(p2, sx,  0.000, -0.105, "БАКИ", "ВКЛ", "ОТКЛ", False, 10.0)
    paint_switch_esc(p2, sx,  0.043, -0.105, "ПОЖ 1", "ОТКР", "ЗАКР", True, 10.0)
    paint_switch_esc(p2, sx,  0.086, -0.105, "ПОЖ 2", "ОТКР", "ЗАКР", True, 10.0)
    paint_azs_pad(p2, sx, -0.050, -0.295, 3, 4, 0.032, 0.042, ["АЗС1", "АЗС2", "ПЗУ", "ОБОГ", "НАС", "СРО", "АРК", "Р863", "КР1", "ТОПЛ", "ЗАП", "АИ9В"])
    W.draw_vector_text(alb, "АВТОМАТ", *p2(0.066, -0.232), 10.0, color=stencil_rgb, em_img=em)
    W.draw_vector_text(alb, "СТОП", *p2(0.066, -0.402), 11.0, color=(0.95, 0.45, 0.42), em_img=em)

    # ---- C. RIGHT CONSOLE (0.24 x 0.96 m) ----
    p2, m2px, sx, _ = make_mapper("right", 0.24, 0.96)
    paint_krinkle_subplate(m2px(-0.114,  0.460, 0.110, 0.215), "ПОСТ ТОК", title_h=11.0)
    paint_krinkle_subplate(m2px(-0.114,  0.235, 0.110, 0.215), "ПЕРЕМ ТОК", title_h=11.0)
    paint_krinkle_subplate(m2px( 0.004,  0.460, 0.110, 0.240), "ВР-24 НВ", title_h=11.0)
    paint_krinkle_subplate(m2px( 0.004,  0.210, 0.110, 0.190), "ПОДСВЕТ НВГ", title_h=11.0)
    paint_krinkle_subplate(m2px(-0.114,  0.010, 0.228, 0.310), "РАДИОНАВИГАЦИЯ", title_h=13.0)
    paint_krinkle_subplate(m2px(-0.114, -0.310, 0.228, 0.150), "СИГНАЛЬНЫЕ · АЗС", title_h=12.0)

    paint_switch_esc(p2, sx, -0.092, 0.295, "АКК", "ВКЛ", "ОТКЛ", False, 9.0)
    paint_switch_esc(p2, sx, -0.058, 0.295, "ВУ6А", "ВКЛ", "ОТКЛ", False, 9.0)
    paint_switch_esc(p2, sx, -0.024, 0.295, "АЭР", "ВКЛ", "ОТКЛ", False, 9.0)
    paint_ctrl_ring(p2, sx, -0.028, 0.162, 0.019, "ПРОВ", stencil_dim, 9.0)
    paint_switch_esc(p2, sx, -0.092, 0.070, "ГЕН1", "ВКЛ", "ОТКЛ", False, 9.0)
    paint_switch_esc(p2, sx, -0.058, 0.070, "ГЕН2", "ВКЛ", "ОТКЛ", False, 9.0)
    paint_switch_esc(p2, sx, -0.024, 0.070, "ПРЕОБ", "ВКЛ", "ОТКЛ", False, 9.0)
    paint_azs_pad(p2, sx, 0.058, 0.285, 4, 3, 0.022, 0.028, ["АЗС", "АЗС", "АЗС", "АЗС", "НВ", "ПВД", "ДИСС", "РАД", "ОСВ", "АНО", "ФАР", "МАЯК"])
    paint_switch_esc(p2, sx, 0.026, 0.125, "НВГ", "ВКЛ", "ОТКЛ", False, 9.5)
    paint_ctrl_ring(p2, sx, 0.080, 0.145, 0.015, "МФИ", stencil_dim, 9.0)
    paint_ctrl_ring(p2, sx, 0.080, 0.095, 0.015, "ПУЛЬТ", stencil_dim, 9.0)
    paint_switch_esc(p2, sx, -0.088, -0.100, "РВ", "ВКЛ", "ОТКЛ", False, 9.0)
    paint_switch_esc(p2, sx, -0.044, -0.100, "ДИСС", "ВКЛ", "ОТКЛ", False, 9.0)
    paint_switch_esc(p2, sx,  0.000, -0.100, "БЦВМ", "ВКЛ", "ОТКЛ", False, 9.0)
    paint_switch_esc(p2, sx,  0.044, -0.100, "ИКВ", "1", "2", False, 9.0)
    paint_switch_esc(p2, sx,  0.088, -0.100, "КУРС", "ВКЛ", "ОТКЛ", False, 9.0)
    paint_switch_esc(p2, sx, -0.088, -0.178, "АНО", "ВКЛ", "ОТКЛ", False, 9.5)
    paint_switch_esc(p2, sx, -0.044, -0.178, "МАЯК", "ВКЛ", "ОТКЛ", False, 9.5)
    paint_switch_esc(p2, sx,  0.000, -0.178, "ФАРА", "ВКЛ", "ОТКЛ", False, 9.5)
    paint_switch_esc(p2, sx,  0.044, -0.178, "ПРНК", "ВКЛ", "ОТКЛ", False, 9.5)
    paint_switch_esc(p2, sx,  0.088, -0.178, "СРО", "ВКЛ", "ОТКЛ", True, 9.5)
    W.draw_vector_text(alb, "АВТОПУСК", *p2(-0.058, -0.232), 10.0, color=stencil_rgb, em_img=em)
    paint_azs_pad(p2, sx, 0.076, -0.380, 2, 2, 0.028, 0.038, ["АЗС", "РАК", "ОГН", "ПИТ"])

    # ---- D. OVERHEAD CONSOLE (0.46 x 0.15 m) ----
    p2, m2px, sx, _ = make_mapper("overhead", 0.46, 0.15)
    paint_krinkle_subplate(m2px(-0.214, 0.058, 0.275, 0.116), "ВЕРХНИЙ ПУЛЬТ · ГИДРО", title_h=13.0)
    paint_krinkle_subplate(m2px( 0.066, 0.058, 0.066, 0.116), "АЗС", title_h=13.0)
    paint_krinkle_subplate(m2px( 0.138, 0.058, 0.076, 0.116), "ТОРМОЗ НВ", title_h=10.5)
    paint_switch_esc(p2, sx, -0.165, -0.008, "ГИДРО", "ВКЛ", "ОТКЛ", False, 12.0)
    paint_switch_esc(p2, sx, -0.105, -0.008, "ПВД", "ВКЛ", "ОТКЛ", False, 12.0)
    paint_switch_esc(p2, sx, -0.045, -0.008, "ОЧИСТ", "ВКЛ", "ОТКЛ", False, 12.0)
    paint_switch_esc(p2, sx,  0.015, -0.008, "ОБОГР", "ВКЛ", "ОТКЛ", False, 12.0)
    paint_azs_pad(p2, sx, 0.090, -0.006, 2, 2, 0.034, 0.036, ["ГИДР", "ПВД", "СТЕК", "НВГ"])
    W.draw_vector_text(alb, "РАСТОРМ", *p2(0.170, 0.040), 9.0, color=stencil_rgb, em_img=em)
    W.draw_vector_text(alb, "ТОРМОЗ", *p2(0.170, -0.054), 10.0, color=(0.95, 0.45, 0.42), em_img=em)

    # ---- E. LANDING GEAR SUBPANEL ----
    p2, m2px, sx, _ = make_mapper("gear", 0.16, 0.15)
    paint_krinkle_subplate(m2px(-0.072, 0.066, 0.144, 0.132), "ШАССИ", title_h=14.0)
    W.draw_vector_text(alb, "УБРАНО", *p2(-0.038, 0.048), 10.0, color=stencil_rgb, em_img=em)
    W.draw_vector_text(alb, "ВЫПУЩЕНО", *p2(-0.038, -0.034), 10.0, color=stencil_rgb, em_img=em)
    for lx, lbl in ((0.012, "НОС"), (0.036, "ЛЕВ"), (0.060, "ПР")):
        W.draw_vector_text(alb, lbl, *p2(lx, 0.042), 10.0, color=stencil_rgb, em_img=em)
    paint_switch_esc(p2, sx, 0.042, -0.032, "КРАН", "ОСНОВН", "ДУБЛИР", True, 11.0)

    # ---- F. CHEEK, PEDESTAL, QUADRANT, PLACARDS ----
    p2, m2px, _, _ = make_mapper("cheek", 0.115, 0.140)
    paint_krinkle_subplate(m2px(-0.048, 0.060, 0.096, 0.120), "ПКП · ИКВ", title_h=12.0)

    p2, m2px, sx, _ = make_mapper("pedestal", 0.14, 0.32)
    paint_krinkle_subplate(m2px(-0.056, 0.145, 0.112, 0.290), "САУ-В24", title_h=13.0)
    W.draw_vector_text(alb, "ВКЛ", *p2(-0.028, 0.070), 11.0, color=nvg_grn_rgb, em_img=em)
    W.draw_vector_text(alb, "ТРИММЕР", *p2(0.0, -0.045), 11.0, color=stencil_dim, em_img=em)
    paint_azs_pad(p2, sx, 0.0, -0.112, 3, 1, 0.026, 0.026, ["САУ1", "САУ2", "ТРИМ"])

    p2, m2px, _, _ = make_mapper("quadrant", 0.10, 0.15)
    paint_krinkle_subplate(m2px(-0.042, 0.066, 0.084, 0.132), "СТОП ДВИГ", title_h=11.0)
    W.draw_vector_text(alb, "ЛЕВ  ПРАВ", *p2(0.0, 0.046), 12.0, color=amber_rgb, em_img=em)
    W.draw_vector_text(alb, "СТОЯН ТОРМ", *p2(0.0, -0.048), 11.0, color=stencil_rgb, em_img=em)

    px0, py0, px1, _ = CK.PANEL_RECTS_PX["placard_lim"]
    paint_krinkle_subplate((px0 + 4, py0 + 4, px1 - 4, py0 + 128), "")
    W.draw_vector_text(alb, "МИ-35М · ВК-2500", (px0 + px1) * 0.5, py0 + 44, 18.0, color=amber_rgb, em_img=em)
    W.draw_vector_text(alb, "NVG · VNE 310 КМ/Ч", (px0 + px1) * 0.5, py0 + 88, 16.0, color=stencil_rgb, em_img=em)

    px0, py0, px1, _ = CK.PANEL_RECTS_PX["placard_rear"]
    paint_krinkle_subplate((px0 + 4, py0 + 4, px1 - 4, py0 + 128), "")
    W.draw_vector_text(alb, "МИ-35М · ЗАДНЯЯ СТЕНКА", (px0 + px1) * 0.5, py0 + 44, 16.0, color=stencil_rgb, em_img=em)
    W.draw_vector_text(alb, "АЗС · ОГНЕТУШИТЕЛЬ · БРЭО", (px0 + px1) * 0.5, py0 + 88, 14.0, color=stencil_dim, em_img=em)

    px0, py0, px1, py1 = CK.PANEL_RECTS_PX["placard_ej"]
    _fill_rect(alb, px0 + 4, py0 + 4, px1 - 4, py1 - 4, (0.76, 0.58, 0.09))
    _stroke_rect(alb, px0 + 4, py0 + 4, px1 - 4, py1 - 4, 4, (0.07, 0.08, 0.09))
    W.draw_vector_text(alb, "АВАРИЙНЫЙ СБРОС", (px0 + px1) * 0.5, (py0 + py1) * 0.5, 19.0, color=(0.05, 0.06, 0.07))

    os.makedirs(tex_dir, exist_ok=True)
    alb_p = W.write_png(os.path.join(tex_dir, "mi35_cockpit_panels_alb.png"), alb)
    h_s = W.downsample_mean(hmap, 2)
    nrm_p = W.write_png(os.path.join(tex_dir, "mi35_cockpit_panels_nrm.png"), W.height_to_normal(h_s, strength=2.4))
    orm_p = W.write_png(os.path.join(tex_dir, "mi35_cockpit_panels_orm.png"), W.downsample_mean(orm, 2))
    em_p = W.write_png(os.path.join(tex_dir, "mi35_cockpit_panels_em.png"), W.downsample_mean(em, 2))
    return alb_p, nrm_p, orm_p, em_p


def _generate_cockpit_struct_textures(tex_dir: str) -> tuple[str, str, str]:
    W_PX, H_PX = 2048, 1024
    alb = np.zeros((H_PX, W_PX, 3), dtype=np.float32)
    hmap = np.full((H_PX, W_PX), 0.50, dtype=np.float32)
    orm = np.ones((H_PX, W_PX, 3), dtype=np.float32)

    def reg_slice(key: str):
        u0, v0, u1, v1 = CK.STRUCT_REGIONS[key]
        x0, x1 = int(round(u0 * W_PX)), int(round(u1 * W_PX))
        y0, y1 = int(round((1.0 - v1) * H_PX)), int(round((1.0 - v0) * H_PX))
        return slice(y0, y1), slice(x0, x1), y1 - y0, x1 - x0

    # 0. Dark Matte Charcoal Structural Metal (#1e2228 — ZERO turquoise!)
    sy, sx, rh, rw = reg_slice("charcoal")
    a, hm, om = W.make_painted_metal(
        rh, rw, base_rgb=(30 / 255.0, 34 / 255.0, 40 / 255.0), dark_rgb=(20 / 255.0, 23 / 255.0, 28 / 255.0),
        rough=0.58, metal=0.20, chip_intensity=0.38, grime_intensity=0.16, seed=3551,
    )
    alb[sy, sx], hmap[sy, sx], orm[sy, sx] = a, hm, om

    # 1. Tactical Dark Bow Armor (#23272c)
    sy, sx, rh, rw = reg_slice("bow")
    a, hm, om = W.make_painted_metal(
        rh, rw, base_rgb=(35 / 255.0, 39 / 255.0, 44 / 255.0), dark_rgb=(22 / 255.0, 25 / 255.0, 29 / 255.0),
        rough=0.60, metal=0.22, chip_intensity=0.42, grime_intensity=0.14, seed=3552,
    )
    alb[sy, sx], hmap[sy, sx], orm[sy, sx] = a, hm, om

    # 2. Dark Padded Vinyl & Seat Leather
    sy, sx, rh, rw = reg_slice("vinyl")
    a, hm, om = W.make_painted_metal(
        rh, rw, base_rgb=(30 / 255.0, 33 / 255.0, 38 / 255.0), dark_rgb=(19 / 255.0, 21 / 255.0, 25 / 255.0),
        rough=0.70, metal=0.04, chip_intensity=0.0, grime_intensity=0.12, seed=3553,
    )
    alb[sy, sx], hmap[sy, sx], orm[sy, sx] = a, hm, om

    # 3. Dark Slate-Charcoal Quilted Acoustic Liner
    sy, sx, rh, rw = reg_slice("quilt")
    a, hm, om = W.make_quilted_liner(rh, rw, base_rgb=(0.18, 0.20, 0.22), diamond_freq=10, grime_intensity=0.18, seed=3554)
    alb[sy, sx], hmap[sy, sx], orm[sy, sx] = a, hm, om

    # 4. Boot-Scuffed Dark Diamond Treadplate Floor
    sy, sx, rh, rw = reg_slice("tread")
    a, hm, om = W.make_treadplate_grime(rh, rw, base_rgb=(0.17, 0.19, 0.21), dust_rgb=(0.34, 0.33, 0.30), lug_freq=22, scuff_intensity=0.46, dust_intensity=0.26, seed=3555)
    alb[sy, sx], hmap[sy, sx], orm[sy, sx] = a, hm, om

    return (
        W.write_png(os.path.join(tex_dir, "mi35_cockpit_struct_alb.png"), alb),
        W.write_png(os.path.join(tex_dir, "mi35_cockpit_struct_nrm.png"), W.height_to_normal(hmap, strength=2.2)),
        W.write_png(os.path.join(tex_dir, "mi35_cockpit_struct_orm.png"), orm),
    )


def generate_mi35_textures(tex_dir: str) -> dict:
    os.makedirs(tex_dir, exist_ok=True)

    # 1. Hull 2048x1024 (Russian Aerospace Forces dark charcoal / slate-olive tactical PBR)
    W_H, H_H = 2048, 1024
    charcoal_base = np.array([0.21, 0.23, 0.25], dtype=np.float32)   # tactical dark slate-charcoal
    charcoal_dark = np.array([0.16, 0.18, 0.195], dtype=np.float32)  # mottled tactical darker patch
    belly_grey = np.array([0.33, 0.36, 0.40], dtype=np.float32)      # pale grey tactical underside

    yy, xx = np.mgrid[0:H_H, 0:W_H]
    yn = yy / float(H_H)
    cn = W.fbm2d(H_H, W_H, base_freq=5, octaves=4, seed=3501)
    cm = np.clip((cn - 0.47) * 10.0, 0.0, 1.0)
    h_img = np.zeros((H_H, W_H, 3), dtype=np.float32)
    for c in range(3):
        h_img[:, :, c] = charcoal_base[c] * (1.0 - cm) + charcoal_dark[c] * cm

    belly_m = np.clip((yn - 0.68) / 0.05, 0.0, 1.0)
    belly_m = belly_m * belly_m * (3.0 - 2.0 * belly_m)
    for c in range(3):
        h_img[:, :, c] = h_img[:, :, c] * (1.0 - belly_m) + belly_grey[c] * belly_m

    h_hmap = np.full((H_H, W_H), 0.50, dtype=np.float32)
    h_orm = np.ones((H_H, W_H, 3), dtype=np.float32)
    W.apply_panel_seams_and_rivets(
        h_img, h_hmap, h_orm,
        [0.06, 0.14, 0.22, 0.30, 0.39, 0.48, 0.57, 0.66, 0.75, 0.83, 0.91],
        [0.09, 0.18, 0.27, 0.36, 0.46, 0.56, 0.66, 0.76, 0.86, 0.94],
        hatches=[(0.18, 0.62, 0.045, 0.05), (0.32, 0.22, 0.050, 0.055), (0.49, 0.58, 0.055, 0.05), (0.64, 0.20, 0.045, 0.05)],
        rough_base=0.52, metal_base=0.16, chip_strength=0.40, seed=3505,
    )
    W.apply_exhaust_soot(
        h_img, h_orm,
        [(0.36, 0.28, 0.16, 0.05, 0.075, 0.42), (0.36, 0.54, 0.16, 0.05, 0.075, 0.42)],
        seed=3511,
    )
    W.apply_belly_grime(h_img, h_orm, np.clip((yn - 0.74) / 0.18, 0.0, 1.0), dust_color=(0.42, 0.41, 0.37), intensity=0.22, seed=3512)

    hull_paths = (
        W.write_png(os.path.join(tex_dir, "mi35_hull_alb.png"), h_img),
        W.write_png(os.path.join(tex_dir, "mi35_hull_nrm.png"), W.height_to_normal(h_hmap, strength=2.4)),
        W.write_png(os.path.join(tex_dir, "mi35_hull_orm.png"), h_orm),
    )

    # 2. Trim 1024x1024 (tailboom, wings, stabilizer, canopy frames + crisp emblem quadrant)
    TW, TH = 1024, 1024
    tyy, _ = np.mgrid[0:TH, 0:TW]
    tyn = tyy / float(TH)
    t_cn = W.fbm2d(TH, TW, base_freq=5, octaves=4, seed=3508)
    t_cm = np.clip((t_cn - 0.48) * 10.0, 0.0, 1.0)
    t_img = np.zeros((TH, TW, 3), dtype=np.float32)
    for c in range(3):
        t_img[:, :, c] = charcoal_base[c] * (1.0 - t_cm) + charcoal_dark[c] * t_cm
    t_belly = np.clip((tyn - 0.62) / 0.04, 0.0, 1.0)
    for c in range(3):
        t_img[:, :, c] = t_img[:, :, c] * (1.0 - t_belly) + belly_grey[c] * t_belly

    t_hmap = np.full((TH, TW), 0.50, dtype=np.float32)
    t_orm = np.ones((TH, TW, 3), dtype=np.float32)
    W.apply_panel_seams_and_rivets(
        t_img, t_hmap, t_orm,
        [0.14, 0.30, 0.48, 0.66, 0.84], [0.16, 0.36, 0.58, 0.80],
        rough_base=0.52, metal_base=0.16, chip_strength=0.38, seed=3509,
    )

    # Emblem quadrant (top-right: v_bl in [0.52, 0.97] -> y_png in [30, 490])
    W.draw_red_star(t_img, 665, 180, 72)
    W.draw_vector_text(t_img, "54", 895, 180, 118.0, color=(0.92, 0.76, 0.16), outline_color=(0.11, 0.12, 0.14), aspect_x=0.72, stroke_frac=0.12)
    W.draw_vector_text(t_img, "RF-95591", 780, 420, 42.0, color=(0.82, 0.85, 0.88), outline_color=(0.10, 0.11, 0.13), aspect_x=0.68, stroke_frac=0.11)

    trim_paths = (
        W.write_png(os.path.join(tex_dir, "mi35_trim_alb.png"), t_img),
        W.write_png(os.path.join(tex_dir, "mi35_trim_nrm.png"), W.height_to_normal(t_hmap, strength=2.2)),
        W.write_png(os.path.join(tex_dir, "mi35_trim_orm.png"), t_orm),
    )

    # 3. Rotor 512x512 & Tire 256x256
    r_alb, r_h, r_orm = W.make_rotor_pbr(512, base_rgb=(0.16, 0.17, 0.19), le_rgb=(0.46, 0.48, 0.52), tip_rgb=(0.90, 0.90, 0.88), stripe_rgb=(0.84, 0.16, 0.11), seed=3516)
    rotor_paths = (
        W.write_png(os.path.join(tex_dir, "mi35_rotor_alb.png"), r_alb),
        W.write_png(os.path.join(tex_dir, "mi35_rotor_nrm.png"), W.height_to_normal(r_h, strength=2.0)),
        W.write_png(os.path.join(tex_dir, "mi35_rotor_orm.png"), r_orm),
    )

    tr_alb, tr_h, tr_orm = W.make_tire_pbr(256, base_rgb=(0.085, 0.085, 0.090), dust_rgb=(0.35, 0.33, 0.29), n_grooves=10, dust_intensity=0.24, seed=3517)
    tire_paths = (
        W.write_png(os.path.join(tex_dir, "mi35_tire_alb.png"), tr_alb),
        W.write_png(os.path.join(tex_dir, "mi35_tire_nrm.png"), W.height_to_normal(tr_h, strength=2.2)),
        W.write_png(os.path.join(tex_dir, "mi35_tire_orm.png"), tr_orm),
    )

    # 4. Cockpit Struct & Panels
    struct_paths = _generate_cockpit_struct_textures(tex_dir)
    panels_paths = _generate_cockpit_panel_atlas(tex_dir)

    return {
        "hull": hull_paths,
        "trim": trim_paths,
        "struct": struct_paths,
        "panels": panels_paths,
        "rotor": rotor_paths,
        "tire": tire_paths,
    }


def build(out_path: str, blend_path: str | None = None) -> None:
    H.reset_scene()
    repo_root = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
    tex_dir = os.path.join(repo_root, "tools", "blender", "textures", "mi35")
    tex = generate_mi35_textures(tex_dir)

    # <= 21 Materials total (strictly <= 22 budget, 31.39M raw texels <= 32.0M)
    mat_hull = H.make_pbr_mat("Mi35_Hull", *tex["hull"], cull_back=True, normal_strength=0.65)
    mat_trim = H.make_pbr_mat("Mi35_Trim", *tex["trim"], cull_back=True, normal_strength=0.55)
    mat_struct = H.make_pbr_mat("Mi35_CockpitStruct", *tex["struct"], cull_back=True, normal_strength=0.65)
    mat_panels = H.make_pbr_mat(
        "Mi35_CockpitPanels",
        albedo_path=tex["panels"][0],
        normal_path=tex["panels"][1],
        orm_path=tex["panels"][2],
        emission_path=tex["panels"][3],
        cull_back=True,
        normal_strength=0.60,
        emission_strength=0.0,
    )
    mat_rotor = H.make_pbr_mat("Mi35_Rotor", *tex["rotor"], cull_back=True, normal_strength=0.50)
    mat_tire = H.make_pbr_mat("Mi35_Tire", *tex["tire"], cull_back=True, normal_strength=0.70)

    mat_dark = H.make_mat("Mi35_DarkMetal", color=(0.11, 0.12, 0.14), roughness=0.52, metallic=0.42, cull_back=True)
    mat_steel = H.make_mat("Mi35_Steel", color=(0.64, 0.67, 0.70), roughness=0.24, metallic=0.88, cull_back=True)
    mat_soot = H.make_mat("Mi35_Soot", color=(0.12, 0.12, 0.13), roughness=0.88, metallic=0.12, cull_back=True)
    mat_flir = H.make_mat("Mi35_FLIRBody", color=(0.62, 0.65, 0.68), roughness=0.42, metallic=0.22, cull_back=True)
    mat_glass = H.make_mat("Mi35_Glass", color=(0.14, 0.22, 0.27), roughness=0.03, metallic=0.22, alpha=0.28, cull_back=True)
    mat_gglass = H.make_mat("Mi35_GaugeGlass", color=(0.76, 0.86, 0.88), roughness=0.04, metallic=0.12, coat=1.0, coat_rough=0.03, alpha=0.10, cull_back=True)
    mat_lens = H.make_mat("Mi35_Lens", color=(0.06, 0.15, 0.18), roughness=0.04, metallic=0.88, cull_back=True)
    mat_comb = H.make_mat("Mi35_SightCombiner", color=(0.24, 0.94, 0.50), roughness=0.02, metallic=0.12, alpha=0.12, cull_back=False)
    mat_ret = H.make_mat("Mi35_SightReticle", color=(0.26, 0.96, 0.50), roughness=0.20, metallic=0.0, emission=(0.26, 0.96, 0.50), emission_strength=2.8, cull_back=False)
    mat_red = H.make_mat("Mi35_RedAnod", color=(0.81, 0.14, 0.12), roughness=0.32, metallic=0.36, cull_back=True)
    mat_yellow = H.make_mat("Mi35_YellowAnod", color=(0.90, 0.70, 0.11), roughness=0.36, metallic=0.24, cull_back=True)
    mat_white = H.make_mat("Mi35_WhiteTip", color=(0.93, 0.95, 0.96), roughness=0.28, metallic=0.14, cull_back=True)
    mat_btn_g = H.make_mat("Mi35_BtnGreen", color=(0.14, 0.42, 0.22), roughness=0.22, metallic=0.08, emission=(0.24, 0.88, 0.48), emission_strength=0.15, cull_back=True)
    mat_btn_r = H.make_mat("Mi35_BtnRed", color=(0.45, 0.10, 0.08), roughness=0.22, metallic=0.08, emission=(1.0, 0.18, 0.10), emission_strength=0.15, cull_back=True)
    mat_visor = H.make_mat("Mi35_VisorSmoke", color=(0.08, 0.10, 0.13), roughness=0.05, metallic=0.12, alpha=0.46, cull_back=False)

    mats = {
        "hull": mat_hull,
        "trim": mat_trim,
        "struct": mat_struct,
        "panels": mat_panels,
        "rotor": mat_rotor,
        "tire": mat_tire,
        "dark": mat_dark,
        "steel": mat_steel,
        "soot": mat_soot,
        "flir": mat_flir,
        "glass": mat_glass,
        "gauge_glass": mat_gglass,
        "lens": mat_lens,
        "sight_combiner": mat_comb,
        "sight_reticle": mat_ret,
        "red": mat_red,
        "yellow": mat_yellow,
        "white": mat_white,
        "btn_green": mat_btn_g,
        "btn_red": mat_btn_r,
        "visor_smoke": mat_visor,
    }

    ext_res = EXT.build_mi35_exterior(mats)
    ck_res = CK.build_mi35_cockpit(mats, extra_struct_uv_jobs=ext_res["struct_uv_jobs"])

    H.triangulate_all()

    W.run_safe_ao_bake([
        {
            "name": "mi35_cockpit_struct",
            "objects": ck_res["struct_objs"],
            "material": mat_struct,
            "alb_path": tex["struct"][0],
            "orm_path": tex["struct"][2],
            "width": 1024,
            "height": 512,
            "margin_px": 6,
            "crevice_strength": 0.38,
        },
        {
            "name": "mi35_cockpit_panels",
            "objects": ck_res["panel_objs"],
            "material": mat_panels,
            "alb_path": tex["panels"][0],
            "orm_path": tex["panels"][2],
            "width": 1024,
            "height": 512,
            "margin_px": 6,
            "crevice_strength": 0.22,
        },
        {
            "name": "mi35_exterior_hull",
            "objects": ext_res["hull_objs"],
            "material": mat_hull,
            "alb_path": tex["hull"][0],
            "orm_path": tex["hull"][2],
            "width": 1024,
            "height": 512,
            "margin_px": 8,
            "crevice_strength": 0.35,
        },
    ], samples=36)

    mesh_objs = [o for o in bpy.data.objects if o.type == 'MESH']
    tris = sum(len(o.data.polygons) for o in mesh_objs)
    total_texels = sum(im.size[0] * im.size[1] for im in bpy.data.images if im.users > 0)
    print(f"[build_mi35] Triangles: {tris} | Mesh Objects: {len(mesh_objs)} | Materials: {len(bpy.data.materials)} | Embedded Texels: {total_texels:,}")

    if blend_path is None:
        blend_path = os.path.join(repo_root, "tools", "blender", "blend", "mi35.blend")
    H.save_blend(blend_path)
    H.export_glb(out_path)


if __name__ == "__main__":
    repo_root = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
    build(os.path.join(repo_root, "native", "models", "mi35.glb"))
