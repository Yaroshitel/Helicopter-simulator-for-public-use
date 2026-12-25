"""Generates 2K-4K Cyrillic cockpit panel & exterior PBR textures for the Mil Mi-24V Hind.

Executed externally via `<repo_root>/rl/.venv/Scripts/python.exe` (Python 3.12 + Pillow + NumPy)
so crisp TrueType Russian Cyrillic stencils (`arialbd.ttf` / `consolab.ttf`) are rasterized
without importing PIL inside Blender's bundled Python.
"""

from __future__ import annotations

import argparse
import math
import os
import sys
import numpy as np

Image = None
ImageDraw = None
ImageFont = None


def _ensure_pil() -> None:
    global Image, ImageDraw, ImageFont
    if Image is None:
        from PIL import Image as _Image, ImageDraw as _ImageDraw, ImageFont as _ImageFont
        Image = _Image
        ImageDraw = _ImageDraw
        ImageFont = _ImageFont


# ---------------------------------------------------------------------------
# COLOR PALETTE (Matched to DCS World Mi-24 reference frames & SPEC.md §5.4)
# ---------------------------------------------------------------------------
COL_TEAL_BASE = (43, 127, 124)      # #2b7f7c Soviet interior emerald-turquoise
COL_TEAL_DARK = (29, 87, 85)        # #1d5755 recessed / worn patina
COL_TEAL_LIGHT = (61, 154, 150)     # #3d9a96 highlight edge
COL_ALUM_CHIP = (155, 164, 168)     # #9ba4a8 bare aluminum wear
COL_KRINKLE_BASE = (24, 27, 31)     # #181b1f anodized matte-black krinkle
COL_KRINKLE_DARK = (16, 19, 22)     # #101316 recessed
COL_WELL = (5, 6, 8)                # #050608 dark recess
COL_STENCIL = (238, 243, 246)       # #eef3f6 crisp Cyrillic white
COL_STENCIL_DIM = (182, 195, 204)   # #b6c3cc secondary label
COL_AMBER = (245, 185, 48)
COL_RED = (218, 44, 34)
COL_GREEN = (48, 214, 102)
COL_YELLOW = (230, 182, 34)

# Cockpit structure atlas regions (normalized [u0, v0, u1, v1] in Blender UV space: v=0 bottom, v=1 top)
STRUCT_REGIONS = {
    "teal":   (0.00, 0.50, 0.50, 1.00),
    "bow":    (0.50, 0.50, 1.00, 1.00),
    "vinyl":  (0.00, 0.00, 0.34, 0.50),
    "quilt":  (0.34, 0.00, 0.67, 0.50),
    "tread":  (0.67, 0.00, 1.00, 0.50),
}

# Cockpit panel atlas (4096 x 2048) pixel rects (x0, y0, x1, y1) in top-left image coords
PANEL_ATLAS_W = 4096
PANEL_ATLAS_H = 2048
PANEL_RECTS_PX = {
    "front":    (16,   16,   1936, 1108),  # 1920 x 1092 (0.72 x 0.41 m @ ~2666 px/m)
    "left":     (1968, 16,   2544, 2032),  # 576  x 2016 (0.24 x 0.90 m @ ~2240 px/m)
    "right":    (2576, 16,   3152, 2032),  # 576  x 2016 (0.24 x 0.96 m @ ~2100 px/m)
    "overhead": (16,   1140, 1216, 1532),  # 1200 x 392  (0.46 x 0.15 m @ ~2600 px/m)
    "gear":     (1248, 1140, 1728, 1590),  # 480  x 450  (0.16 x 0.15 m @ 3000 px/m)
    "cheek":    (16,   1564, 496,  2032),  # 480  x 468
    "pedestal": (528,  1564, 1008, 2032),  # 480  x 468
    "quadrant": (1040, 1620, 1440, 2032),  # 400  x 412 (condition lever quadrant + pbrake)
    "placard_lim":  (1472, 1624, 1936, 1756),  # limitations placard
    "placard_rear": (1472, 1768, 1936, 1900),  # rear partition placard
    "placard_ej":   (1472, 1912, 1936, 2032),  # emergency jettison placard
    "swatches": (3184, 16,   4080, 2032),  # 896  x 2016 (gunner coaming, bezels, spare krinkle/teal)
}


def get_panel_uv_rect(name: str) -> tuple[float, float, float, float]:
    """Returns (u0, v0, u1, v1) in Blender UV space (bottom-left origin) for a panel atlas region."""
    x0, y0, x1, y1 = PANEL_RECTS_PX[name]
    u0 = x0 / float(PANEL_ATLAS_W)
    u1 = x1 / float(PANEL_ATLAS_W)
    v0 = 1.0 - (y1 / float(PANEL_ATLAS_H))
    v1 = 1.0 - (y0 / float(PANEL_ATLAS_H))
    return (u0, v0, u1, v1)


# ---------------------------------------------------------------------------
# FAST NUMPY NOISE & NORMAL UTILITIES
# ---------------------------------------------------------------------------

def fbm2d(h: int, w: int, base_freq: int = 8, octaves: int = 4, seed: int = 1) -> np.ndarray:
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), dtype=np.float32)
    amp = 0.5
    norm = 0.0
    yy, xx = np.mgrid[0:h, 0:w]
    for oct_i in range(octaves):
        freq_x = max(2, base_freq * (1 << oct_i))
        freq_y = max(2, int(round(freq_x * (h / float(w)))))
        grid = rng.uniform(0.0, 1.0, size=(freq_y, freq_x)).astype(np.float32)
        gx = (xx / float(w)) * freq_x
        gy = (yy / float(h)) * freq_y
        ix0 = np.floor(gx).astype(np.int32)
        iy0 = np.floor(gy).astype(np.int32)
        fx = gx - ix0
        fy = gy - iy0
        sx = fx * fx * (3.0 - 2.0 * fx)
        sy = fy * fy * (3.0 - 2.0 * fy)
        ix0m = ix0 % freq_x
        iy0m = iy0 % freq_y
        ix1m = (ix0 + 1) % freq_x
        iy1m = (iy0 + 1) % freq_y
        vx0 = grid[iy0m, ix0m] * (1.0 - sx) + grid[iy0m, ix1m] * sx
        vx1 = grid[iy1m, ix0m] * (1.0 - sx) + grid[iy1m, ix1m] * sx
        acc += (vx0 * (1.0 - sy) + vx1 * sy) * amp
        norm += amp
        amp *= 0.5
    return np.clip(acc / max(norm, 1e-6), 0.0, 1.0)


def height_to_normal(height: np.ndarray, strength: float = 2.0) -> np.ndarray:
    gx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * strength
    gy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * strength
    nx = -gx
    ny = gy
    nz = np.ones_like(height)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    out = np.empty((height.shape[0], height.shape[1], 3), dtype=np.uint8)
    out[:, :, 0] = np.clip((nx * inv * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    out[:, :, 1] = np.clip((ny * inv * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    out[:, :, 2] = np.clip((nz * inv * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    return out


def _load_font(size: int, mono: bool = False) -> ImageFont.FreeTypeFont:
    candidates = [
        r"C:\Windows\Fonts\consolab.ttf" if mono else r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\tahomabd.ttf",
        r"C:\Windows\Fonts\arial.ttf",
    ]
    for p in candidates:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size=max(8, int(size)))
            except Exception:
                pass
    return ImageFont.load_default()


class FontCache:
    def __init__(self) -> None:
        self._cache: dict[tuple[int, bool], ImageFont.FreeTypeFont] = {}

    def get(self, size: int, mono: bool = False) -> ImageFont.FreeTypeFont:
        key = (max(8, int(size)), mono)
        if key not in self._cache:
            self._cache[key] = _load_font(key[0], mono)
        return self._cache[key]


FONTS = FontCache()


def draw_centered_text(
    draw_alb: ImageDraw.ImageDraw,
    draw_em: ImageDraw.ImageDraw | None,
    xy: tuple[float, float],
    text: str,
    size: int,
    color: tuple[int, int, int] = COL_STENCIL,
    emissive: bool = True,
    mono: bool = False,
    anchor: str = "mm",
) -> None:
    if not text:
        return
    f = FONTS.get(size, mono)
    draw_alb.text(xy, text, font=f, fill=color, anchor=anchor)
    if emissive and draw_em is not None:
        # Emission mask: crisp white proportional to text brightness
        lum = max(color)
        ew = int(min(255, max(120, lum)))
        draw_em.text(xy, text, font=f, fill=(ew, ew, ew), anchor=anchor)


def draw_screw(
    draw_alb: ImageDraw.ImageDraw,
    h_arr: np.ndarray,
    orm_arr: np.ndarray,
    cx: float,
    cy: float,
    r: float,
    angle: float = 0.4,
) -> None:
    x0, y0, x1, y1 = int(cx - r), int(cy - r), int(cx + r), int(cy + r)
    draw_alb.ellipse((x0 - 2, y0 - 2, x1 + 2, y1 + 2), fill=(10, 12, 14))
    draw_alb.ellipse((x0, y0, x1, y1), fill=(138, 148, 156))
    dx = math.cos(angle) * r * 0.72
    dy = math.sin(angle) * r * 0.72
    draw_alb.line((cx - dx, cy - dy, cx + dx, cy + dy), fill=(18, 22, 26), width=max(2, int(r * 0.32)))
    # Height/ORM bump
    yy, xx = np.ogrid[max(0, y0 - 2):min(h_arr.shape[0], y1 + 3), max(0, x0 - 2):min(h_arr.shape[1], x1 + 3)]
    dist = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    mask = dist <= r
    sl = (slice(max(0, y0 - 2), min(h_arr.shape[0], y1 + 3)), slice(max(0, x0 - 2), min(h_arr.shape[1], x1 + 3)))
    h_arr[sl][mask] = 0.78
    orm_arr[sl][mask, 1] = 0.32
    orm_arr[sl][mask, 2] = 0.78


# ---------------------------------------------------------------------------
# 1. COCKPIT PANEL ATLAS (4096x2048 Alb + 2048x1024 Nrm/ORM/Em)
# ---------------------------------------------------------------------------

def generate_cockpit_panel_atlas(tex_dir: str) -> tuple[str, str, str, str]:
    _ensure_pil()
    W, H = PANEL_ATLAS_W, PANEL_ATLAS_H
    # Base weathered turquoise-teal metal across entire atlas
    n_macro = fbm2d(H // 4, W // 4, base_freq=10, octaves=4, seed=241)
    n_macro = np.array(Image.fromarray((n_macro * 255).astype(np.uint8)).resize((W, H), Image.BILINEAR), dtype=np.float32) / 255.0
    n_fine = fbm2d(H // 2, W // 2, base_freq=36, octaves=3, seed=242)
    n_fine = np.array(Image.fromarray((n_fine * 255).astype(np.uint8)).resize((W, H), Image.BILINEAR), dtype=np.float32) / 255.0

    alb = np.zeros((H, W, 3), dtype=np.float32)
    for c in range(3):
        alb[:, :, c] = COL_TEAL_BASE[c] * (0.86 + 0.22 * n_macro) + (COL_TEAL_DARK[c] - COL_TEAL_BASE[c]) * np.clip((n_macro - 0.55) * 1.4, 0, 1)
    alb += (n_fine[:, :, None] - 0.5) * 14.0

    hmap = np.full((H, W), 0.50, dtype=np.float32)
    hmap += (n_fine - 0.5) * 0.08
    orm = np.ones((H, W, 3), dtype=np.float32)
    orm[:, :, 0] = 0.96
    orm[:, :, 1] = np.clip(0.56 + (n_fine - 0.5) * 0.12, 0.25, 0.92)
    orm[:, :, 2] = 0.18

    img_alb = Image.fromarray(np.clip(alb, 0, 255).astype(np.uint8), mode="RGB")
    img_em = Image.new("RGB", (W, H), (0, 0, 0))
    draw_alb = ImageDraw.Draw(img_alb)
    draw_em = ImageDraw.Draw(img_em)

    # Coordinate mapper for a named panel rect (panel local meters -> atlas pixels)
    def make_mapper(rect_key: str, w_m: float, h_m: float):
        x0, y0, x1, y1 = PANEL_RECTS_PX[rect_key]
        pw = x1 - x0
        ph = y1 - y0
        cx = (x0 + x1) * 0.5
        cy = (y0 + y1) * 0.5
        sx = pw / w_m
        sy = ph / h_m

        def p2(xm: float, ym: float) -> tuple[float, float]:
            return (cx + xm * sx, cy - ym * sy)

        def m2px(xm: float, ym: float, wm: float, hm: float) -> tuple[int, int, int, int]:
            px, py = p2(xm, ym)
            return (int(px), int(py), int(px + wm * sx), int(py + hm * sy))

        return p2, m2px, sx, (x0, y0, x1, y1)

    def paint_krinkle_subplate(rect_px: tuple[int, int, int, int], title: str = "", corner_r: int = 8, title_sz: int = 20) -> None:
        rx0, ry0, rx1, ry1 = rect_px
        # Contact AO shadow on turquoise surrounding plate
        draw_alb.rounded_rectangle((rx0 - 8, ry0 - 8, rx1 + 8, ry1 + 8), radius=corner_r + 4, fill=(14, 48, 46))
        draw_alb.rounded_rectangle((rx0 - 4, ry0 - 4, rx1 + 4, ry1 + 4), radius=corner_r + 2, fill=(8, 22, 22))
        # Matte-black krinkle plate
        draw_alb.rounded_rectangle((rx0, ry0, rx1, ry1), radius=corner_r, fill=COL_KRINKLE_BASE)
        # Subtle worn silver-metal edge highlight
        draw_alb.rounded_rectangle((rx0, ry0, rx1, ry1), radius=corner_r, outline=(64, 72, 78), width=2)
        draw_alb.rounded_rectangle((rx0 + 2, ry0 + 2, rx1 - 2, ry1 - 2), radius=max(2, corner_r - 2), outline=(14, 16, 18), width=2)
        # Height / ORM masks in arrays
        sy0, sy1 = max(0, ry0), min(H, ry1)
        sx0, sx1 = max(0, rx0), min(W, rx1)
        hmap[sy0:sy1, sx0:sx1] = 0.56 + (n_fine[sy0:sy1, sx0:sx1] - 0.5) * 0.24
        orm[sy0:sy1, sx0:sx1, 1] = np.clip(0.72 + (n_fine[sy0:sy1, sx0:sx1] - 0.5) * 0.14, 0.50, 0.92)
        orm[sy0:sy1, sx0:sx1, 2] = 0.10
        # 4 corner slotted screws
        ins = min(14, (rx1 - rx0) // 10, (ry1 - ry0) // 10)
        for sx in (rx0 + ins, rx1 - ins):
            for sy in (ry0 + ins, ry1 - ins):
                draw_screw(draw_alb, hmap, orm, sx, sy, r=6, angle=(sx * 0.13 + sy * 0.07) % math.pi)
        if title:
            f = FONTS.get(title_sz)
            tb = draw_alb.textbbox((0, 0), title, font=f)
            tw = (tb[2] - tb[0]) + 20
            th = (tb[3] - tb[1]) + 8
            tx = (rx0 + rx1) * 0.5
            ty = ry0 + th * 0.5 + 5
            draw_alb.rectangle((tx - tw * 0.5, ty - th * 0.5, tx + tw * 0.5, ty + th * 0.5), fill=COL_TEAL_DARK, outline=COL_TEAL_LIGHT, width=2)
            draw_centered_text(draw_alb, draw_em, (tx, ty), title, title_sz, COL_STENCIL, emissive=True)

    def paint_switch_escutcheon(p2, sx: float, xm: float, ym: float, label: str, top_t: str = "ВКЛ", bot_t: str = "ОТКЛ", guarded: bool = False, lbl_sz: int = 16, tick_sz: int = 13) -> None:
        cx, cy = p2(xm, ym)
        bw = (0.042 if guarded else 0.032) * sx
        bh = 0.046 * sx
        bx0, by0, bx1, by1 = int(cx - bw * 0.5), int(cy - bh * 0.5), int(cx + bw * 0.5), int(cy + bh * 0.5)
        draw_alb.rectangle((bx0, by0, bx1, by1), fill=(15, 17, 20), outline=(216, 170, 36) if guarded else (88, 98, 108), width=2)
        if guarded:
            # Hazard corners
            cl = max(8, int(bw * 0.25))
            for px, py, dx, dy in [(bx0, by0, 1, 1), (bx1, by0, -1, 1), (bx0, by1, 1, -1), (bx1, by1, -1, -1)]:
                draw_alb.line((px, py, px + dx * cl, py), fill=COL_YELLOW, width=4)
                draw_alb.line((px, py, px, py + dy * cl), fill=COL_YELLOW, width=4)
        if label:
            draw_centered_text(draw_alb, draw_em, (cx, by0 - lbl_sz * 0.75), label, lbl_sz, COL_STENCIL, emissive=True)
        if top_t:
            draw_centered_text(draw_alb, draw_em, (cx, by0 + tick_sz * 0.75), top_t, tick_sz, COL_STENCIL_DIM, emissive=True)
        if bot_t:
            draw_centered_text(draw_alb, draw_em, (cx, by1 - tick_sz * 0.75), bot_t, tick_sz, (150, 162, 172), emissive=True)

    def paint_ctrl_ring(p2, sx: float, xm: float, ym: float, rm: float, label: str, ring_col=(110, 124, 134), sz: int = 16, lbl_dy: float = -1.0) -> None:
        cx, cy = p2(xm, ym)
        rr = rm * sx
        draw_alb.ellipse((cx - rr * 1.18, cy - rr * 1.18, cx + rr * 1.18, cy + rr * 1.18), fill=(10, 12, 15))
        draw_alb.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), outline=ring_col, width=3)
        if label:
            ly = (cy - rr - sz * 0.75) if lbl_dy < 0 else (cy + lbl_dy * sx)
            draw_centered_text(draw_alb, draw_em, (cx, ly), label, sz, COL_STENCIL, emissive=True)

    def paint_azs_pad(p2, sx: float, cx_m: float, cy_m: float, cols: int, rows: int, dx_m: float, dy_m: float, labels: list[str]) -> None:
        x0 = cx_m - (cols - 1) * dx_m * 0.5
        y0 = cy_m + (rows - 1) * dy_m * 0.5
        idx = 0
        for r in range(rows):
            for c in range(cols):
                px, py = p2(x0 + c * dx_m, y0 - r * dy_m)
                rr = 0.0085 * sx
                draw_alb.ellipse((px - rr * 1.25, py - rr * 1.25, px + rr * 1.25, py + rr * 1.25), fill=(8, 10, 12))
                draw_alb.ellipse((px - rr, py - rr, px + rr, py + rr), fill=(36, 40, 46), outline=(170, 180, 190), width=2)
                if idx < len(labels) and labels[idx]:
                    draw_centered_text(draw_alb, draw_em, (px, py + rr + 11), labels[idx], 13, COL_STENCIL_DIM, emissive=True)
                idx += 1

    # ---- A. FRONT DASHBOARD (0.72 x 0.41 m) ----
    p2, m2px, sx, f_rect = make_mapper("front", 0.72, 0.41)
    # Recessed border bevel on turquoise housing
    draw_alb.rectangle((f_rect[0] + 6, f_rect[1] + 6, f_rect[2] - 6, f_rect[3] - 6), outline=COL_TEAL_LIGHT, width=3)
    # Subplates matching Mi24Panels.Mi24FrontPanel
    r_ann = m2px(-0.318, 0.190, 0.636, 0.034)
    r_flt = m2px(-0.332, 0.152, 0.380, 0.340)
    r_eng = m2px(0.052, 0.152, 0.280, 0.340)
    paint_krinkle_subplate(r_ann, "", corner_r=6)
    paint_krinkle_subplate(r_flt, "ПИЛОТАЖНЫЕ", corner_r=10, title_sz=16)
    paint_krinkle_subplate(r_eng, "ДВИГАТЕЛИ", corner_r=10, title_sz=16)
    draw_centered_text(draw_alb, draw_em, p2(-0.138, -0.174), "МИ-24В · ПАНЕЛЬ ПРИБОРОВ", 20, COL_STENCIL, emissive=True)
    draw_centered_text(draw_alb, draw_em, p2(0.144, -0.174), "УШВ · ГИДРО · ТОПЛИВО", 20, COL_STENCIL, emissive=True)
    draw_centered_text(draw_alb, draw_em, p2(0.068, 0.020), "ШКАЛА", 15, COL_STENCIL, emissive=True)
    draw_centered_text(draw_alb, draw_em, p2(0.078, -0.095), "АВАР. ВЫПУСК", 11, COL_AMBER, emissive=True)
    draw_centered_text(draw_alb, draw_em, p2(0.078, -0.106), "ШАССИ", 11, COL_AMBER, emissive=True)

    # Dial mounting shadow rings & corner screw pads around all 12 front gauges
    front_dial_coords = [
        (-0.265, 0.088, 0.044, "УС-450"),
        (-0.138, 0.088, 0.054, "ПКП-72"),
        (-0.008, 0.088, 0.044, "ВД-10"),
        (0.118,  0.088, 0.043, "ИТЭ-1"),
        (0.244,  0.088, 0.042, "2УТ-6К"),
        (-0.265, -0.034, 0.042, "ВАР-30"),
        (-0.138, -0.034, 0.046, "УГР-4УК"),
        (-0.008, -0.034, 0.043, "ИТЭ-2"),
        (0.144,  -0.034, 0.039, "ГИДРО"),
        (0.256,  -0.034, 0.039, "ТОПЛИВО"),
        (-0.265, -0.140, 0.032, "РВ-5"),
        (0.256,  -0.140, 0.032, "УШВ"),
    ]
    for gx, gy, gr, gtitle in front_dial_coords:
        cx, cy = p2(gx, gy)
        rr = gr * sx
        draw_alb.rectangle((cx - rr * 1.10, cy - rr * 1.10, cx + rr * 1.10, cy + rr * 1.10), fill=(12, 14, 17), outline=(42, 48, 54), width=2)
        draw_alb.ellipse((cx - rr * 0.99, cy - rr * 0.99, cx + rr * 0.99, cy + rr * 0.99), fill=COL_WELL)

    # ---- B. LEFT CONSOLE (0.24 x 0.90 m) ----
    p2, m2px, sx, l_rect = make_mapper("left", 0.24, 0.90)
    paint_krinkle_subplate(m2px(-0.112, 0.428, 0.088, 0.224), "", title_sz=15)
    paint_krinkle_subplate(m2px(-0.018, 0.428, 0.130, 0.224), "ТУРБОАГРЕГАТ — ЗАПУСК ДВИГ.", title_sz=15)
    paint_krinkle_subplate(m2px(-0.112, 0.188, 0.080, 0.165), "", title_sz=15)
    paint_krinkle_subplate(m2px(-0.024, 0.188, 0.136, 0.165), "Р-863 · АРК", title_sz=16)
    paint_krinkle_subplate(m2px(-0.112, 0.008, 0.224, 0.185), "ТОПЛИВНАЯ СИСТЕМА", title_sz=17)
    paint_krinkle_subplate(m2px(-0.112, -0.192, 0.124, 0.235), "АЗС · ПЗУ", title_sz=16)
    paint_krinkle_subplate(m2px(0.018, -0.192, 0.094, 0.235), "ЛЕВ / ПРАВ", title_sz=16)

    draw_centered_text(draw_alb, draw_em, p2(-0.068, 0.264), "СТРАВЛИВАНИЕ", 12, COL_STENCIL, emissive=True)
    draw_centered_text(draw_alb, draw_em, p2(-0.068, 0.256), "ВОЗДУХА АИ-9В", 11, COL_STENCIL_DIM, emissive=True)
    paint_switch_escutcheon(p2, sx, -0.068, 0.220, "", "ОТКР", "ЗАКР", True, 12, 11)
    draw_centered_text(draw_alb, draw_em, p2(0.047, 0.402), "ВНИМАНИЕ! НЕ ПРОИЗВОДИ ЗАПУСК", 12, COL_AMBER, emissive=True)
    draw_centered_text(draw_alb, draw_em, p2(0.047, 0.394), "ДРУГОГО ДВИГАТЕЛЯ ДО ПОЛНОГО", 11, COL_STENCIL_DIM, emissive=True)
    draw_centered_text(draw_alb, draw_em, p2(0.047, 0.386), "ОТКЛЮЧЕНИЯ ПРЕДЫДУЩЕГО", 11, COL_STENCIL_DIM, emissive=True)

    paint_ctrl_ring(p2, sx, 0.012, 0.336, 0.020, "ЗАПУСК АИ-9В", (54, 200, 96), 14)
    paint_ctrl_ring(p2, sx, 0.078, 0.336, 0.020, "СТОП АИ-9В", (216, 56, 48), 14)
    paint_ctrl_ring(p2, sx, 0.012, 0.276, 0.019, "ЛЕВ — ПРАВ", COL_STENCIL_DIM, 14)
    draw_centered_text(draw_alb, draw_em, p2(0.012, 0.250), "ЛЕВ      ПРАВ", 13, COL_AMBER, emissive=True)
    paint_ctrl_ring(p2, sx, 0.078, 0.276, 0.020, "ЗАПУСК", (54, 200, 96), 14)
    paint_ctrl_ring(p2, sx, 0.078, 0.226, 0.016, "ПРЕКРАЩ ЗАПУСКА", (216, 56, 48), 12)

    draw_centered_text(draw_alb, draw_em, p2(-0.070, 0.118), "КД КП", 14, COL_STENCIL, emissive=True)
    paint_switch_escutcheon(p2, sx, -0.072, 0.066, "СТИРАН БЕДСТВ", "ВКЛ", "ВЫКЛ", True, 12, 11)
    draw_centered_text(draw_alb, draw_em, p2(0.002, 0.165), "НАСТР", 13, COL_STENCIL, emissive=True)
    draw_centered_text(draw_alb, draw_em, p2(0.045, 0.165), "КОНТРОЛЬ", 13, COL_STENCIL, emissive=True)
    draw_centered_text(draw_alb, draw_em, p2(0.088, 0.165), "АВАР", 13, COL_STENCIL, emissive=True)
    draw_centered_text(draw_alb, draw_em, p2(0.044, 0.147), "КГЦ", 13, COL_STENCIL_DIM, emissive=True)
    paint_ctrl_ring(p2, sx, 0.010, 0.064, 0.019, "ГРОМК", COL_STENCIL_DIM, 14)
    paint_ctrl_ring(p2, sx, 0.076, 0.064, 0.019, "ЧАСТ", COL_STENCIL_DIM, 14)

    draw_centered_text(draw_alb, draw_em, p2(-0.086, -0.052), "СРО", 13, COL_STENCIL_DIM, emissive=True)
    draw_centered_text(draw_alb, draw_em, p2(-0.043, -0.052), "РАСХОДНЫХ", 12, COL_STENCIL, emissive=True)
    draw_centered_text(draw_alb, draw_em, p2(0.000, -0.052), "НАСОСЫ БАКОВ", 12, COL_STENCIL, emissive=True)
    paint_switch_escutcheon(p2, sx, -0.086, -0.105, "СТЕКЛООЧИСТ", "ВКЛ", "ОТКЛ", False, 11, 11)
    paint_switch_escutcheon(p2, sx, -0.043, -0.105, "РАСХОДН", "ВКЛ", "ОТКЛ", False, 13, 11)
    paint_switch_escutcheon(p2, sx, 0.000, -0.105, "БАКИ 1-2", "ВКЛ", "ОТКЛ", False, 13, 11)
    paint_switch_escutcheon(p2, sx, 0.043, -0.105, "ПОЖАР 1", "ОТКР", "ЗАКР", True, 13, 11)
    paint_switch_escutcheon(p2, sx, 0.086, -0.105, "ПОЖАР 2", "ОТКР", "ЗАКР", True, 13, 11)

    paint_azs_pad(p2, sx, -0.050, -0.295, 3, 4, 0.032, 0.042, [
        "АЗС 1", "АЗС 2", "ПЗУ", "ОБОГР", "НАСОС", "СРО", "АРК", "Р-863", "КРАН", "ТОПЛ", "ЗАПУСК", "АИ-9В"
    ])
    draw_centered_text(draw_alb, draw_em, p2(0.066, -0.214), "ЛЕВ      ПРАВ", 16, COL_AMBER, emissive=True)
    draw_centered_text(draw_alb, draw_em, p2(0.066, -0.232), "АВТОМАТ", 12, COL_STENCIL, emissive=True)
    draw_centered_text(draw_alb, draw_em, p2(0.066, -0.315), "МАЛ ГАЗ", 12, COL_STENCIL_DIM, emissive=True)
    draw_centered_text(draw_alb, draw_em, p2(0.066, -0.402), "СТОП", 13, (255, 120, 112), emissive=True)

    # ---- C. RIGHT CONSOLE (0.24 x 0.96 m) ----
    p2, m2px, sx, r_rect = make_mapper("right", 0.24, 0.96)
    paint_krinkle_subplate(m2px(-0.114, 0.460, 0.110, 0.215), "ПОСТОЯННЫЙ ТОК", title_sz=14)
    paint_krinkle_subplate(m2px(-0.114, 0.235, 0.110, 0.215), "ПЕРЕМЕННЫЙ ТОК", title_sz=14)
    paint_krinkle_subplate(m2px(0.004, 0.460, 0.110, 0.240), "СЕКЦИИ ЛОПАСТЕЙ НВ", title_sz=13)
    paint_krinkle_subplate(m2px(0.004, 0.210, 0.110, 0.190), "КРАСНЫЙ ПОДСВЕТ", title_sz=13)
    paint_krinkle_subplate(m2px(-0.114, 0.010, 0.228, 0.310), "Р А Д И О Н А В И Г А Ц И Я", title_sz=17)
    paint_krinkle_subplate(m2px(-0.114, -0.310, 0.228, 0.150), "СИГНАЛЬНЫЕ РАКЕТЫ · АЗС", title_sz=15)

    draw_centered_text(draw_alb, draw_em, p2(-0.028, 0.348), "АМПЕРМЕТР", 11, COL_STENCIL_DIM, emissive=True)
    paint_switch_escutcheon(p2, sx, -0.092, 0.295, "АККУМ 1/2", "ВКЛ", "ОТКЛ", False, 11, 10)
    paint_switch_escutcheon(p2, sx, -0.058, 0.295, "ВУ-6А", "ВКЛ", "ОТКЛ", False, 11, 10)
    paint_switch_escutcheon(p2, sx, -0.024, 0.295, "АЭРОДР ПИТ", "ВКЛ", "ОТКЛ", False, 10, 10)

    paint_ctrl_ring(p2, sx, -0.028, 0.162, 0.019, "ПРОВЕРКА", COL_STENCIL_DIM, 12)
    paint_switch_escutcheon(p2, sx, -0.092, 0.070, "ГЕНЕР ЛЕВ", "ВКЛ", "ОТКЛ", False, 11, 10)
    paint_switch_escutcheon(p2, sx, -0.058, 0.070, "ГЕНЕР ПРАВ", "ВКЛ", "ОТКЛ", False, 11, 10)
    paint_switch_escutcheon(p2, sx, -0.024, 0.070, "ПРЕОБР", "ВКЛ", "ОТКЛ", False, 11, 10)

    paint_azs_pad(p2, sx, 0.058, 0.285, 4, 3, 0.022, 0.028, [
        "АЗС", "АЗС", "АЗС", "АЗС", "НВ", "ПВД", "ДИСС", "РАД", "ОСВ", "АНО", "ФАР", "МАЯК"
    ])
    draw_centered_text(draw_alb, draw_em, p2(0.058, 0.186), "ПРИБОРНОЙ ДОСКИ И ПУЛЬТОВ", 10, COL_STENCIL_DIM, emissive=True)
    paint_switch_escutcheon(p2, sx, 0.026, 0.125, "ПОДСВЕТ", "ВКЛ", "ОТКЛ", False, 11, 10)
    paint_ctrl_ring(p2, sx, 0.080, 0.145, 0.015, "ДОСКА", COL_STENCIL_DIM, 11)
    paint_ctrl_ring(p2, sx, 0.080, 0.095, 0.015, "ПУЛЬТЫ", COL_STENCIL_DIM, 11)
    draw_centered_text(draw_alb, draw_em, p2(0.032, 0.072), "РАЗГЕРМ КАБИНЫ", 10, COL_STENCIL_DIM, emissive=True)
    draw_centered_text(draw_alb, draw_em, p2(0.032, 0.032), "ФИЛЬТР", 10, COL_STENCIL_DIM, emissive=True)
    paint_ctrl_ring(p2, sx, 0.082, 0.048, 0.013, "ЗАДАТЧИК Т", COL_STENCIL_DIM, 10)

    paint_switch_escutcheon(p2, sx, -0.088, -0.100, "РАДИО ВЫСОТ", "ВКЛ", "ОТКЛ", False, 11, 10)
    paint_switch_escutcheon(p2, sx, -0.044, -0.100, "ДИСС", "ВКЛ", "ОТКЛ", False, 12, 10)
    paint_switch_escutcheon(p2, sx, 0.000, -0.100, "ДВС НА ДИ", "ВКЛ", "ОТКЛ", False, 11, 10)
    paint_switch_escutcheon(p2, sx, 0.044, -0.100, "ГИРОВЕРТ 1-2", "1", "2", False, 11, 10)
    paint_switch_escutcheon(p2, sx, 0.088, -0.100, "КУРС СИСТ", "ВКЛ", "ОТКЛ", False, 11, 10)

    paint_switch_escutcheon(p2, sx, -0.088, -0.178, "АНО", "ВКЛ", "ОТКЛ", False, 13, 10)
    paint_switch_escutcheon(p2, sx, -0.044, -0.178, "МАЯК", "ВКЛ", "ОТКЛ", False, 13, 10)
    paint_switch_escutcheon(p2, sx, 0.000, -0.178, "ФАРА", "ВКЛ", "ОТКЛ", False, 13, 10)
    paint_switch_escutcheon(p2, sx, 0.044, -0.178, "СИРЕНА ПИТ", "ВКЛ", "ОТКЛ", False, 11, 10)
    paint_switch_escutcheon(p2, sx, 0.088, -0.178, "СРО", "ВКЛ", "ОТКЛ", True, 13, 10)

    draw_centered_text(draw_alb, draw_em, p2(-0.058, -0.232), "АВТОПУСК", 13, COL_STENCIL, emissive=True)
    paint_ctrl_ring(p2, sx, -0.006, -0.258, 0.015, "ЗАПИСЬ", COL_STENCIL_DIM, 11)
    paint_ctrl_ring(p2, sx, 0.036, -0.258, 0.015, "ПОДСВЕТ", COL_STENCIL_DIM, 11)
    draw_centered_text(draw_alb, draw_em, p2(0.076, -0.256), "ПУСК", 13, COL_STENCIL_DIM, emissive=True)

    for k in range(4):
        fx = -0.078 + k * 0.034
        paint_ctrl_ring(p2, sx, fx, -0.355, 0.012, str(k + 1), (86, 98, 108), 13)
    draw_centered_text(draw_alb, draw_em, p2(-0.028, -0.388), "СИГНАЛЬНЫЕ РАКЕТЫ", 12, COL_STENCIL_DIM, emissive=True)
    paint_azs_pad(p2, sx, 0.076, -0.380, 2, 2, 0.028, 0.038, ["АЗС", "РАК", "ОГНИ", "ПИТ"])

    # ---- D. OVERHEAD CONSOLE (0.46 x 0.15 m) ----
    p2, m2px, sx, o_rect = make_mapper("overhead", 0.46, 0.15)
    paint_krinkle_subplate(m2px(-0.214, 0.058, 0.275, 0.116), "ВЕРХНИЙ ПУЛЬТ · ГИДРОСИСТЕМА", title_sz=16)
    paint_krinkle_subplate(m2px(0.066, 0.058, 0.066, 0.116), "АЗС", title_sz=16)
    paint_krinkle_subplate(m2px(0.138, 0.058, 0.076, 0.116), "ТОРМОЗ НВ", title_sz=16)
    paint_switch_escutcheon(p2, sx, -0.165, -0.008, "ГИДРО ОСН", "ВКЛ", "ОТКЛ", False, 16, 13)
    paint_switch_escutcheon(p2, sx, -0.105, -0.008, "ОБОГРЕВ ПВД", "ВКЛ", "ОТКЛ", False, 15, 13)
    paint_switch_escutcheon(p2, sx, -0.045, -0.008, "СТЕКЛООЧИСТ", "ВКЛ", "ОТКЛ", False, 14, 13)
    paint_switch_escutcheon(p2, sx, 0.015, -0.008, "ВЕНТИЛЯТОР", "ВКЛ", "ОТКЛ", False, 15, 13)
    paint_azs_pad(p2, sx, 0.090, -0.006, 2, 2, 0.034, 0.036, ["ГИДР", "ПВД", "СТЕК", "ВЕНТ"])
    draw_centered_text(draw_alb, draw_em, p2(0.170, 0.048), "РАСТОРМ", 15, COL_STENCIL, emissive=True)
    draw_centered_text(draw_alb, draw_em, p2(0.170, -0.054), "ТОРМОЗ", 15, (255, 128, 120), emissive=True)

    # ---- E. GEAR PANEL (0.16 x 0.15 m) ----
    p2, m2px, sx, g_rect = make_mapper("gear", 0.16, 0.15)
    paint_krinkle_subplate(m2px(-0.072, 0.066, 0.144, 0.132), "ШАССИ", title_sz=18)
    draw_centered_text(draw_alb, draw_em, p2(-0.038, 0.050), "УБРАНО", 16, COL_STENCIL, emissive=True)
    draw_centered_text(draw_alb, draw_em, p2(-0.038, -0.036), "ВЫПУЩЕНО", 15, COL_STENCIL, emissive=True)
    draw_centered_text(draw_alb, draw_em, p2(0.036, 0.046), "НОС ЛЕВ ПР", 13, COL_STENCIL_DIM, emissive=True)
    paint_switch_escutcheon(p2, sx, 0.042, -0.032, "КРАН", "ОСНОВН", "ДУБЛИР", True, 14, 12)

    # ---- F. CHEEK PANEL, CENTER PEDESTAL, CONDITION QUADRANT, PLACARDS ----
    # Cheek panel (0.105 x 0.130 m)
    p2, m2px, sx, c_rect = make_mapper("cheek", 0.115, 0.140)
    paint_krinkle_subplate(m2px(-0.048, 0.060, 0.096, 0.120), "ПКП ГИРОВЕРТ.", title_sz=14)
    draw_centered_text(draw_alb, draw_em, p2(-0.028, 0.014), "АРРЕТ", 13, COL_STENCIL, emissive=True)
    draw_centered_text(draw_alb, draw_em, p2(0.002, 0.014), "ПКП", 13, COL_STENCIL, emissive=True)
    draw_centered_text(draw_alb, draw_em, p2(0.032, 0.014), "КОНТР", 13, COL_STENCIL, emissive=True)
    draw_centered_text(draw_alb, draw_em, p2(-0.025, -0.048), "ОСНОВН", 12, COL_STENCIL_DIM, emissive=True)
    draw_centered_text(draw_alb, draw_em, p2(0.022, -0.048), "АВАР", 12, COL_STENCIL_DIM, emissive=True)

    # Pedestal (0.12 x 0.30 m)
    p2, m2px, sx, ped_rect = make_mapper("pedestal", 0.14, 0.32)
    paint_krinkle_subplate(m2px(-0.056, 0.145, 0.112, 0.290), "АВТОПИЛОТ", title_sz=16)
    draw_centered_text(draw_alb, draw_em, p2(-0.028, 0.070), "ВКЛ", 13, COL_GREEN, emissive=True)
    draw_centered_text(draw_alb, draw_em, p2(0.026, 0.070), "КОНТР", 13, COL_STENCIL_DIM, emissive=True)
    draw_centered_text(draw_alb, draw_em, p2(0.0, 0.032), "ГИДРО ОСН / ДУБЛ", 14, COL_STENCIL, emissive=True)
    draw_centered_text(draw_alb, draw_em, p2(0.0, -0.045), "ТРИММЕР", 14, COL_STENCIL_DIM, emissive=True)
    paint_azs_pad(p2, sx, 0.0, -0.112, 3, 1, 0.026, 0.026, ["АП-1", "АП-2", "ТРИМ"])

    # Condition lever quadrant + parking brake (0.10 x 0.15 m)
    p2, m2px, sx, q_rect = make_mapper("quadrant", 0.10, 0.15)
    paint_krinkle_subplate(m2px(-0.042, 0.066, 0.084, 0.132), "ОСТАНОВ ДВИГ", title_sz=13)
    draw_centered_text(draw_alb, draw_em, p2(0.0, 0.046), "ЛЕВ     ПРАВ", 16, COL_AMBER, emissive=True)
    draw_centered_text(draw_alb, draw_em, p2(0.0, -0.048), "СТОЯН ТОРМОЗ", 14, COL_STENCIL, emissive=True)

    # Placards & swatches
    px0, py0, px1, _ = PANEL_RECTS_PX["placard_lim"]
    paint_krinkle_subplate((px0 + 4, py0 + 4, px1 - 4, py0 + 128), "", corner_r=6)
    draw_centered_text(draw_alb, draw_em, ((px0 + px1) * 0.5, py0 + 44), "МИ-24В · ОГРАНИЧЕНИЯ", 22, COL_AMBER, emissive=True)
    draw_centered_text(draw_alb, draw_em, ((px0 + px1) * 0.5, py0 + 88), "VNE 335 КМ/Ч · НВ 95%", 20, COL_STENCIL, emissive=True)

    px0, py0, px1, _ = PANEL_RECTS_PX["placard_rear"]
    paint_krinkle_subplate((px0 + 4, py0 + 4, px1 - 4, py0 + 128), "", corner_r=6)
    draw_centered_text(draw_alb, draw_em, ((px0 + px1) * 0.5, py0 + 44), "МИ-24В · ЗАДНЯЯ СТЕНКА", 20, COL_STENCIL, emissive=True)
    draw_centered_text(draw_alb, draw_em, ((px0 + px1) * 0.5, py0 + 88), "АЗС · ОГНЕТУШИТЕЛЬ · БРЭО", 18, COL_STENCIL_DIM, emissive=True)

    px0, py0, px1, py1 = PANEL_RECTS_PX["placard_ej"]
    draw_alb.rectangle((px0 + 4, py0 + 4, px1 - 4, py1 - 4), fill=(195, 148, 24), outline=(18, 20, 22), width=4)
    draw_centered_text(draw_alb, None, ((px0 + px1) * 0.5, (py0 + py1) * 0.5), "АВАРИЙНЫЙ СБРОС", 24, (14, 16, 18), emissive=False)

    # Swatches region: matte-black krinkle swatch (top) & turquoise metal swatch (bottom)
    sx0, sy0, sx1, sy1 = PANEL_RECTS_PX["swatches"]
    paint_krinkle_subplate((sx0 + 10, sy0 + 10, sx1 - 10, (sy0 + sy1) // 2 - 10), "ПРИБОРНОЕ ОБОРУДОВАНИЕ", title_sz=24)
    # Gunner panel dials swatch inside swatches upper-mid
    for k in range(3):
        gx = sx0 + 160 + k * 250
        gy = sy0 + 420
        draw_alb.ellipse((gx - 85, gy - 85, gx + 85, gy + 85), fill=COL_WELL, outline=(130, 140, 148), width=4)
        for t in range(12):
            ang = t * math.tau / 12.0
            draw_alb.line((gx + math.cos(ang) * 62, gy + math.sin(ang) * 62, gx + math.cos(ang) * 78, gy + math.sin(ang) * 78), fill=COL_STENCIL, width=3)
        draw_alb.line((gx, gy, gx + 48, gy - 30), fill=COL_AMBER, width=5)

    # Save 4096x2048 Albedo, and 2048x1024 Normal/ORM/Emission Mask
    os.makedirs(tex_dir, exist_ok=True)
    alb_p = os.path.join(tex_dir, "mi24_cockpit_panels_alb.png")
    nrm_p = os.path.join(tex_dir, "mi24_cockpit_panels_nrm.png")
    orm_p = os.path.join(tex_dir, "mi24_cockpit_panels_orm.png")
    em_p = os.path.join(tex_dir, "mi24_cockpit_panels_em.png")

    img_alb.save(alb_p)

    # Downsample height & ORM to 2048x1024 for VRAM budget
    nw, nh = 2048, 1024
    h_small = hmap.reshape(nh, 2, nw, 2).mean(axis=(1, 3))
    nrm_arr = height_to_normal(h_small, strength=2.4)
    Image.fromarray(nrm_arr, mode="RGB").save(nrm_p)

    orm_small = orm.reshape(nh, 2, nw, 2, 3).mean(axis=(1, 3))
    Image.fromarray(np.clip(orm_small * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(orm_p)

    img_em.resize((nw, nh), Image.BILINEAR).save(em_p)
    return alb_p, nrm_p, orm_p, em_p


# ---------------------------------------------------------------------------
# 2. COCKPIT STRUCTURAL ATLAS (2048x1024 Alb/Nrm/ORM — Ready for Cycles AO)
# ---------------------------------------------------------------------------

def generate_cockpit_struct_textures(tex_dir: str) -> tuple[str, str, str]:
    _ensure_pil()
    W, H = 2048, 1024
    n1 = fbm2d(H, W, base_freq=18, octaves=4, seed=251)
    n2 = fbm2d(H, W, base_freq=52, octaves=3, seed=252)

    alb = np.zeros((H, W, 3), dtype=np.float32)
    hmap = np.full((H, W), 0.50, dtype=np.float32)
    orm = np.ones((H, W, 3), dtype=np.float32)

    # Helper to slice region in top-left image coords from Blender UV rect
    def reg_slice(key: str):
        u0, v0, u1, v1 = STRUCT_REGIONS[key]
        x0, x1 = int(round(u0 * W)), int(round(u1 * W))
        y0, y1 = int(round((1.0 - v1) * H)), int(round((1.0 - v0) * H))
        return slice(y0, y1), slice(x0, x1)

    # Region 0: Soviet Turquoise-Teal painted metal (#2b7f7c weathered + subtle chip flecks & hand-wear streaks)
    sy, sx = reg_slice("teal")
    n_t = n1[sy, sx]
    f_t = n2[sy, sx]
    for c in range(3):
        alb[sy, sx, c] = COL_TEAL_BASE[c] * (0.87 + 0.20 * n_t) + (COL_TEAL_DARK[c] - COL_TEAL_BASE[c]) * np.clip((n_t - 0.54) * 1.5, 0, 1)
    chip = np.clip((f_t - 0.73) * 8.5, 0, 1) * 0.52
    grime_t = np.clip((n_t - 0.60) * 1.8, 0, 1) * 0.18
    for c in range(3):
        alb[sy, sx, c] = alb[sy, sx, c] * (1.0 - grime_t) * (1 - chip) + COL_ALUM_CHIP[c] * chip
    hmap[sy, sx] = 0.50 + (f_t - 0.5) * 0.11 - chip * 0.08
    orm[sy, sx, 1] = np.clip(0.56 + (f_t - 0.5) * 0.12 + grime_t * 0.16 - chip * 0.26, 0.22, 0.90)
    orm[sy, sx, 2] = np.clip(0.18 + chip * 0.68, 0.0, 0.90)

    # Region 1: Olive-grey-green Canopy Bow (#565e50) + aluminum edge flecks
    sy, sx = reg_slice("bow")
    n_b = n1[sy, sx]
    f_b = n2[sy, sx]
    bow_col = (86, 94, 80)
    bow_dark = (52, 58, 47)
    for c in range(3):
        alb[sy, sx, c] = bow_col[c] * (0.86 + 0.22 * n_b) + (bow_dark[c] - bow_col[c]) * np.clip((n_b - 0.50) * 1.4, 0, 1)
    chip_b = np.clip((f_b - 0.72) * 8.5, 0, 1) * 0.56
    for c in range(3):
        alb[sy, sx, c] = alb[sy, sx, c] * (1 - chip_b) + COL_ALUM_CHIP[c] * chip_b
    hmap[sy, sx] = 0.50 + (f_b - 0.5) * 0.13 - chip_b * 0.08
    orm[sy, sx, 1] = np.clip(0.60 + (f_b - 0.5) * 0.12 - chip_b * 0.30, 0.22, 0.92)
    orm[sy, sx, 2] = np.clip(0.22 + chip_b * 0.66, 0.0, 0.90)

    # Region 2: Dark padded vinyl & combat seat leather (subtle armrest/coaming rub polish)
    sy, sx = reg_slice("vinyl")
    n_v = n1[sy, sx]
    f_v = n2[sy, sx]
    vin = (32, 35, 39)
    rub_v = np.clip((n_v - 0.56) * 2.2, 0, 1)
    for c in range(3):
        alb[sy, sx, c] = vin[c] * (0.80 + 0.34 * f_v + 0.14 * rub_v)
    hmap[sy, sx] = 0.50 + (f_v - 0.5) * 0.18
    orm[sy, sx, 1] = np.clip(0.68 + (n_v - 0.5) * 0.14 - rub_v * 0.18, 0.32, 0.92)
    orm[sy, sx, 2] = 0.04

    # Region 3: Quilted olive/grey-green acoustic cabin & cockpit liner (subtle lower-wall grime)
    sy, sx = reg_slice("quilt")
    qh = sy.stop - sy.start
    qw = sx.stop - sx.start
    yy, xx = np.mgrid[0:qh, 0:qw]
    u_q = (xx / float(qw)) * 10.0
    v_q = (yy / float(qh)) * 10.0
    d_q = np.abs(((u_q + v_q) % 1.0) - 0.5) + np.abs(((u_q - v_q) % 1.0) - 0.5)
    puff = np.clip(1.0 - d_q * 0.85, 0.0, 1.0)
    seam = (d_q > 0.86).astype(np.float32)
    q_grime = np.clip((n1[sy, sx] - 0.52) * 1.4, 0, 1) * 0.16
    q_base = (82, 92, 84)
    for c in range(3):
        alb[sy, sx, c] = (q_base[c] * (0.76 + 0.30 * puff) * (1.0 - 0.35 * seam) + (n2[sy, sx] - 0.5) * 10.0) * (1.0 - q_grime)
    hmap[sy, sx] = 0.35 + puff * 0.38 - seam * 0.20
    orm[sy, sx, 1] = np.clip(0.84 + q_grime * 0.3, 0.55, 0.96)
    orm[sy, sx, 2] = 0.03

    # Region 4: Diamond treadplate floor & armored steel (boot-scuffed lug wear + dusty recesses)
    sy, sx = reg_slice("tread")
    th = sy.stop - sy.start
    tw = sx.stop - sx.start
    yy, xx = np.mgrid[0:th, 0:tw]
    u_t = (xx / float(tw)) * 22.0
    v_t = (yy / float(th)) * 22.0
    fx = (u_t % 1.0) - 0.5
    fy = (v_t % 1.0) - 0.5
    cell = ((np.floor(u_t) + np.floor(v_t)) % 2) == 0
    rx = np.where(cell, fx + fy, fx - fy)
    ry = np.where(cell, -fx + fy, fx + fy)
    lug = ((np.abs(rx) < 0.26) & (np.abs(ry) < 0.09)).astype(np.float32)
    scuff = np.clip((n1[sy, sx] - 0.45) * 2.0, 0.0, 1.0)
    dust = np.clip((0.52 - n1[sy, sx]) * 2.0, 0.0, 1.0) * (1.0 - lug) * 0.28
    t_col = (52, 58, 62)
    dust_col = (98, 94, 84)
    for c in range(3):
        base_t = t_col[c] * (0.82 + 0.24 * n2[sy, sx]) + lug * (38.0 + 30.0 * scuff)
        alb[sy, sx, c] = base_t * (1.0 - dust) + dust_col[c] * dust
    hmap[sy, sx] = 0.44 + lug * 0.34 + (n2[sy, sx] - 0.5) * 0.06
    orm[sy, sx, 1] = np.clip(0.48 - lug * (0.14 + 0.12 * scuff) + dust * 0.45, 0.18, 0.94)
    orm[sy, sx, 2] = np.clip((0.54 + lug * (0.24 + 0.12 * scuff)) * (1.0 - dust), 0.10, 0.92)

    alb_p = os.path.join(tex_dir, "mi24_cockpit_struct_alb.png")
    nrm_p = os.path.join(tex_dir, "mi24_cockpit_struct_nrm.png")
    orm_p = os.path.join(tex_dir, "mi24_cockpit_struct_orm.png")
    Image.fromarray(np.clip(alb, 0, 255).astype(np.uint8), mode="RGB").save(alb_p)
    Image.fromarray(height_to_normal(hmap, strength=2.2), mode="RGB").save(nrm_p)
    Image.fromarray(np.clip(orm * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(orm_p)
    return alb_p, nrm_p, orm_p


# ---------------------------------------------------------------------------
# 3. EXTERIOR HULL (2048x1024) + TRIM (1024x1024) + ROTOR (512x512) + TIRE (256x256)
# ---------------------------------------------------------------------------

def _draw_red_star(draw: ImageDraw.ImageDraw, cx: float, cy: float, r_out: float) -> None:
    r_in = r_out * 0.382
    pts_w = []
    pts_r = []
    for i in range(10):
        ang = -math.pi * 0.5 + i * math.pi / 5.0
        rw = (r_out + 4) if (i % 2 == 0) else (r_in + 3)
        rr = r_out if (i % 2 == 0) else r_in
        pts_w.append((cx + math.cos(ang) * rw, cy + math.sin(ang) * rw))
        pts_r.append((cx + math.cos(ang) * rr, cy + math.sin(ang) * rr))
    draw.polygon(pts_w, fill=(242, 240, 234))
    draw.polygon(pts_r, fill=(196, 30, 26))


def _apply_rivets_and_seams(img: np.ndarray, hmap: np.ndarray, orm: np.ndarray, stations: list[float], stringers: list[float], seed: int) -> None:
    H, W = hmap.shape
    grain = fbm2d(H, W, base_freq=28, octaves=4, seed=seed + 3)
    streak = fbm2d(H, W, base_freq=14, octaves=3, seed=seed + 7)
    wear = fbm2d(H, W, base_freq=44, octaves=3, seed=seed + 13)
    sdir = 0.65 * np.roll(streak, 3, axis=1) + 0.35 * streak
    img += ((grain - 0.5) * 14.0 + (sdir - 0.5) * 12.0)[:, :, None]
    hmap += (grain - 0.5) * 0.06
    orm[:, :, 0] = np.clip(0.96 - (1.0 - grain) * 0.07, 0.68, 1.0)
    orm[:, :, 1] = np.clip(0.54 + (grain - 0.5) * 0.11, 0.2, 0.94)
    orm[:, :, 2] = 0.16

    us_px = sorted({int(u * W) for u in stations if 6 < int(u * W) < W - 6})
    vs_px = sorted({int(v * H) for v in stringers if 6 < int(v * H) < H - 6})
    for px in us_px:
        # Recessed panel seam + subtle adjacent grime feather & edge paint wear
        img[:, max(0, px - 2):px + 3, :] *= 0.93
        img[:, px:px + 2, :] *= 0.80
        hmap[:, px:px + 2] = 0.28
        orm[:, max(0, px - 2):px + 3, 0] *= 0.88
        orm[:, px:px + 2, 0] *= 0.72
        # Subtle chipped aluminum flecks along seam edge
        w_col = wear[:, px]
        chip_y = np.where(w_col > 0.69)[0]
        if chip_y.size > 0:
            img[chip_y, px + 2, :] = img[chip_y, px + 2, :] * 0.55 + np.array([156.0, 162.0, 164.0]) * 0.45
            orm[chip_y, px + 2, 1] = 0.32
            orm[chip_y, px + 2, 2] = 0.64
        # Double-row flush rivet dimples
        for dx, off in ((5, 0), (-5, 10)):
            if 2 < px + dx < W - 2:
                ry = np.arange(10 + off, H - 10, 20)
                img[ry, px + dx, :] *= 0.88
                hmap[ry, px + dx] = 0.66
                hmap[ry, px + dx - 1] = 0.42
                orm[ry, px + dx, 2] = 0.44
                orm[ry, px + dx, 1] = 0.34
    for py in vs_px:
        img[max(0, py - 2):py + 3, :, :] *= 0.93
        img[py:py + 2, :, :] *= 0.80
        hmap[py:py + 2, :] = 0.28
        orm[max(0, py - 2):py + 3, :, 0] *= 0.88
        orm[py:py + 2, :, 0] *= 0.72
        w_row = wear[py, :]
        chip_x = np.where(w_row > 0.70)[0]
        if chip_x.size > 0:
            img[py + 2, chip_x, :] = img[py + 2, chip_x, :] * 0.55 + np.array([156.0, 162.0, 164.0]) * 0.45
            orm[py + 2, chip_x, 1] = 0.32
            orm[py + 2, chip_x, 2] = 0.64
        for dy, off in ((5, 0), (-5, 11)):
            if 2 < py + dy < H - 2:
                rx = np.arange(10 + off, W - 10, 22)
                img[py + dy, rx, :] *= 0.88
                hmap[py + dy, rx] = 0.66
                hmap[py + dy - 1, rx] = 0.42
                orm[py + dy, rx, 2] = 0.44
                orm[py + dy, rx, 1] = 0.34


def generate_exterior_textures(tex_dir: str) -> dict[str, tuple[str, str, str]]:
    _ensure_pil()
    # 1. Hull 2048x1024 (UV layout: top half v in [0.5, 1.0] upper camo / bottom half v in [0.0, 0.5] lower camo -> sky blue belly)
    W, H = 2048, 1024
    green_dark = np.array([69.0, 87.0, 51.0], dtype=np.float32)     # #455733
    green_olive = np.array([117.0, 122.0, 69.0], dtype=np.float32)  # #757a45
    sky_blue = np.array([158.0, 191.0, 204.0], dtype=np.float32)    # #9ebfcc

    yy, xx = np.mgrid[0:H, 0:W]
    u = xx / float(W)
    yn = yy / float(H)  # 0 top, 1 bottom

    camo_n = fbm2d(H, W, base_freq=4, octaves=4, seed=2401)
    camo_w = fbm2d(H, W, base_freq=7, octaves=3, seed=2402)
    cmask = np.clip((camo_n * 0.72 + camo_w * 0.28 - 0.47) * 14.0, 0.0, 1.0)
    img = np.zeros((H, W, 3), dtype=np.float32)
    for c in range(3):
        img[:, :, c] = green_dark[c] * (1.0 - cmask) + green_olive[c] * cmask

    # Pale sky-blue belly mapped at bottom 30% of hull UV sheet (yn > 0.70)
    belly_m = np.clip((yn - 0.68) / 0.05, 0.0, 1.0)
    belly_m = belly_m * belly_m * (3.0 - 2.0 * belly_m)
    for c in range(3):
        img[:, :, c] = img[:, :, c] * (1.0 - belly_m) + sky_blue[c] * belly_m

    hmap = np.full((H, W), 0.50, dtype=np.float32)
    orm = np.ones((H, W, 3), dtype=np.float32)
    _apply_rivets_and_seams(
        img, hmap, orm,
        [0.06, 0.14, 0.22, 0.30, 0.39, 0.48, 0.57, 0.66, 0.75, 0.83, 0.91],
        [0.09, 0.18, 0.27, 0.36, 0.46, 0.56, 0.66, 0.76, 0.86, 0.94],
        seed=2405,
    )
    # Directional feathered exhaust soot plumes behind engine bays + dusty belly/wheel-well grime
    soot_turb = fbm2d(H, W, base_freq=18, octaves=3, seed=2411)
    for ey in (0.28, 0.54):
        du_s = np.where(u >= 0.36, (u - 0.36) / 0.16, (0.36 - u) / 0.05)
        soot = np.exp(-(du_s ** 2)) * np.exp(-((yn - ey) / 0.075) ** 2) * (0.30 + 0.18 * soot_turb)
        img *= (1.0 - soot[:, :, None])
        orm[:, :, 1] = np.clip(orm[:, :, 1] + soot * 0.72, 0.1, 0.96)
        orm[:, :, 2] *= (1.0 - soot * 0.6)
    dust_b = np.clip((yn - 0.74) / 0.18, 0.0, 1.0) * np.clip((soot_turb - 0.38) * 1.8, 0.0, 1.0) * 0.24
    dust_rgb = np.array([128.0, 124.0, 110.0], dtype=np.float32)
    for c in range(3):
        img[:, :, c] = img[:, :, c] * (1.0 - dust_b) + dust_rgb[c] * dust_b
    orm[:, :, 1] = np.clip(orm[:, :, 1] + dust_b * 0.65, 0.1, 0.96)

    hull_alb = os.path.join(tex_dir, "mi24_hull_alb.png")
    hull_nrm = os.path.join(tex_dir, "mi24_hull_nrm.png")
    hull_orm = os.path.join(tex_dir, "mi24_hull_orm.png")
    Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), mode="RGB").save(hull_alb)
    Image.fromarray(height_to_normal(hmap, strength=2.4), mode="RGB").save(hull_nrm)
    Image.fromarray(np.clip(orm * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(hull_orm)

    # 2. Trim 1024x1024 (tailboom + fin red star + bort + stub wings + ordnance)
    TW, TH = 1024, 1024
    tyy, txx = np.mgrid[0:TH, 0:TW]
    tyn = tyy / float(TH)
    tm_n = fbm2d(TH, TW, base_freq=4, octaves=4, seed=2408)
    tm_m = np.clip((tm_n - 0.48) * 14.0, 0.0, 1.0)
    t_img = np.zeros((TH, TW, 3), dtype=np.float32)
    for c in range(3):
        t_img[:, :, c] = green_dark[c] * (1.0 - tm_m) + green_olive[c] * tm_m
    # Bottom half sky-blue (yn > 0.62) for wing undersides and boom belly
    t_belly = np.clip((tyn - 0.62) / 0.04, 0.0, 1.0)
    for c in range(3):
        t_img[:, :, c] = t_img[:, :, c] * (1.0 - t_belly) + sky_blue[c] * t_belly
    t_hmap = np.full((TH, TW), 0.50, dtype=np.float32)
    t_orm = np.ones((TH, TW, 3), dtype=np.float32)
    _apply_rivets_and_seams(t_img, t_hmap, t_orm, [0.14, 0.30, 0.48, 0.66, 0.84], [0.16, 0.36, 0.58, 0.80], seed=2409)

    t_pil = Image.fromarray(np.clip(t_img, 0, 255).astype(np.uint8), mode="RGB")
    td = ImageDraw.Draw(t_pil)
    # Dedicated emblem rects in top-right quadrant (u in [0.54, 0.98], v_bl in [0.54, 0.98] -> y_pil in [20, 470])
    _draw_red_star(td, 680, 240, 88)
    f_bort = FONTS.get(110)
    td.text((890, 240), "24", font=f_bort, fill=(238, 200, 54), stroke_width=5, stroke_fill=(32, 36, 30), anchor="mm")

    trim_alb = os.path.join(tex_dir, "mi24_trim_alb.png")
    trim_nrm = os.path.join(tex_dir, "mi24_trim_nrm.png")
    trim_orm = os.path.join(tex_dir, "mi24_trim_orm.png")
    t_pil.save(trim_alb)
    Image.fromarray(height_to_normal(t_hmap, strength=2.2), mode="RGB").save(trim_nrm)
    Image.fromarray(np.clip(t_orm * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(trim_orm)

    # 3. Rotor 512x512 (blade olive-grey + weathered titanium leading edge + yellow/red tip stripes)
    RW = 512
    ryy, rxx = np.mgrid[0:RW, 0:RW]
    ru = rxx / float(RW)
    r_grain = fbm2d(RW, RW, base_freq=20, octaves=3, seed=2417)
    r_chip = fbm2d(RW, RW, base_freq=42, octaves=3, seed=2419)
    r_img = np.zeros((RW, RW, 3), dtype=np.float32)
    r_base = np.array([60.0, 66.0, 54.0], dtype=np.float32)
    for c in range(3):
        r_img[:, :, c] = r_base[c] + (r_grain - 0.5) * 16.0
    r_hmap = 0.48 + r_grain * 0.08
    r_orm = np.ones((RW, RW, 3), dtype=np.float32)
    r_orm[:, :, 0] = 0.96
    r_orm[:, :, 1] = np.clip(0.42 + (r_grain - 0.5) * 0.14, 0.22, 0.85)
    r_orm[:, :, 2] = 0.20
    # Titanium erosion leading edge (top/bottom v edge in blade wrap) + outer-span erosion chipping
    le = int(RW * 0.12)
    r_img[:le, :, :] = 112.0 + (r_grain[:le, :, None] - 0.5) * 14.0
    r_orm[:le, :, 2] = 0.72
    r_orm[:le, :, 1] = 0.30
    r_hmap[le, :] = 0.30
    erode = (ryy >= le) & (ryy < le + 18) & (ru > 0.52) & (r_chip > 0.58)
    r_img[erode] = 126.0
    r_orm[erode, 2] = 0.65
    r_orm[erode, 1] = 0.32
    # Tip stripes along U > 0.89 (slightly weathered)
    r_img[:, int(RW * 0.89):int(RW * 0.94), :] = np.array([228.0, 214.0, 58.0]) - (r_grain[:, int(RW * 0.89):int(RW * 0.94), None] * 14.0)
    r_img[:, int(RW * 0.94):, :] = np.array([196.0, 34.0, 28.0]) - (r_grain[:, int(RW * 0.94):, None] * 14.0)

    rot_alb = os.path.join(tex_dir, "mi24_rotor_alb.png")
    rot_nrm = os.path.join(tex_dir, "mi24_rotor_nrm.png")
    rot_orm = os.path.join(tex_dir, "mi24_rotor_orm.png")
    Image.fromarray(np.clip(r_img, 0, 255).astype(np.uint8), mode="RGB").save(rot_alb)
    Image.fromarray(height_to_normal(r_hmap, strength=2.0), mode="RGB").save(rot_nrm)
    Image.fromarray(np.clip(r_orm * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(rot_orm)

    # 4. Tire 256x256 (circumferential tread grooves)
    TW2 = 256
    t2_g = fbm2d(TW2, TW2, base_freq=22, octaves=3, seed=2418)
    t2_img = np.zeros((TW2, TW2, 3), dtype=np.float32) + 22.0 + (t2_g[:, :, None] - 0.5) * 8.0
    t2_h = np.full((TW2, TW2), 0.52, dtype=np.float32)
    t2_orm = np.ones((TW2, TW2, 3), dtype=np.float32)
    t2_orm[:, :, 1] = 0.88
    t2_orm[:, :, 2] = 0.02
    for gx in range(0, TW2, TW2 // 10):
        t2_img[:, gx:gx + 3, :] *= 0.6
        t2_h[:, gx:gx + 3] = 0.20

    tire_alb = os.path.join(tex_dir, "mi24_tire_alb.png")
    tire_nrm = os.path.join(tex_dir, "mi24_tire_nrm.png")
    tire_orm = os.path.join(tex_dir, "mi24_tire_orm.png")
    Image.fromarray(np.clip(t2_img, 0, 255).astype(np.uint8), mode="RGB").save(tire_alb)
    Image.fromarray(height_to_normal(t2_h, strength=2.2), mode="RGB").save(tire_nrm)
    Image.fromarray(np.clip(t2_orm * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(tire_orm)

    return {
        "hull": (hull_alb, hull_nrm, hull_orm),
        "trim": (trim_alb, trim_nrm, trim_orm),
        "rotor": (rot_alb, rot_nrm, rot_orm),
        "tire": (tire_alb, tire_nrm, tire_orm),
    }


def generate_all_textures(tex_dir: str) -> dict:
    os.makedirs(tex_dir, exist_ok=True)
    panels = generate_cockpit_panel_atlas(tex_dir)
    struct = generate_cockpit_struct_textures(tex_dir)
    ext = generate_exterior_textures(tex_dir)
    ext["panels"] = panels
    ext["struct"] = struct
    return ext


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate Mi-24V PBR textures with Cyrillic markings.")
    parser.add_argument("--out-dir", required=True, help="Output texture directory")
    args = parser.parse_args()
    res = generate_all_textures(args.out_dir)
    print(f"[mi24_textures] Generated {len(res)} texture sets in {args.out_dir}")
