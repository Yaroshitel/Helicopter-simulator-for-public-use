"""Shared pure-NumPy weathering, PBR texture synthesis, PNG I/O, vector-SDF stencils,
and safe Cycles AO baking helpers for Blender 4.2 LTS (Mi-35M, Mi-8MTV-5, Mi-24V).

Zero PIL/Pillow dependency: executes natively inside Blender's bundled Python 3.11
as well as standard Python 3.12+ environments.
"""

from __future__ import annotations

import math
import os
import struct
import zlib
import numpy as np


# ---------------------------------------------------------------------------
# 1. PURE-PYTHON PNG WRITER & NOISE / NORMAL UTILITIES
# ---------------------------------------------------------------------------

def write_png(filepath: str, arr: np.ndarray) -> str:
    """Writes an (H, W, 3|4) float32 [0..1] or uint8 [0..255] image to PNG using zlib+struct."""
    abs_path = os.path.abspath(filepath)
    os.makedirs(os.path.dirname(abs_path), exist_ok=True)
    if arr.dtype != np.uint8:
        u8 = np.clip(np.rint(arr * 255.0), 0, 255).astype(np.uint8)
    else:
        u8 = np.ascontiguousarray(arr)
    if u8.ndim != 3 or u8.shape[2] not in (3, 4):
        raise ValueError(f"write_png expects (H, W, 3|4), got {u8.shape}")
    h, w, ch = u8.shape
    color_type = 2 if ch == 3 else 6  # 2=RGB, 6=RGBA

    # Prepend filter byte 0 (None) to each scanline
    raw = np.empty((h, w * ch + 1), dtype=np.uint8)
    raw[:, 0] = 0
    raw[:, 1:] = u8.reshape(h, w * ch)
    compressed = zlib.compress(raw.tobytes(), level=6)

    def _chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, color_type, 0, 0, 0)
    png_bytes = (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", compressed)
        + _chunk(b"IEND", b"")
    )
    with open(abs_path, "wb") as f:
        f.write(png_bytes)
    return abs_path


def fbm2d(h: int, w: int, base_freq: int = 8, octaves: int = 4, seed: int = 1, tile: bool = True) -> np.ndarray:
    """Fast tileable multi-octave value noise in [0, 1] using pure NumPy."""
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
        if tile:
            ix0m = ix0 % freq_x
            iy0m = iy0 % freq_y
            ix1m = (ix0 + 1) % freq_x
            iy1m = (iy0 + 1) % freq_y
        else:
            ix0m = np.clip(ix0, 0, freq_x - 1)
            iy0m = np.clip(iy0, 0, freq_y - 1)
            ix1m = np.clip(ix0 + 1, 0, freq_x - 1)
            iy1m = np.clip(iy0 + 1, 0, freq_y - 1)
        v00 = grid[iy0m, ix0m]
        v10 = grid[iy0m, ix1m]
        v01 = grid[iy1m, ix0m]
        v11 = grid[iy1m, ix1m]
        vx0 = v00 * (1.0 - sx) + v10 * sx
        vx1 = v01 * (1.0 - sx) + v11 * sx
        acc += (vx0 * (1.0 - sy) + vx1 * sy) * amp
        norm += amp
        amp *= 0.5
    return np.clip(acc / max(norm, 1e-6), 0.0, 1.0)


def height_to_normal(height: np.ndarray, strength: float = 2.0, rgba: bool = False) -> np.ndarray:
    """Converts a 2D height map [0..1] into a tangent-space normal map float32 [0..1]."""
    gx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * strength
    gy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * strength
    nx = -gx
    ny = gy
    nz = np.ones_like(height)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    ch = 4 if rgba else 3
    nrm = np.ones((height.shape[0], height.shape[1], ch), dtype=np.float32)
    nrm[:, :, 0] = nx * inv * 0.5 + 0.5
    nrm[:, :, 1] = ny * inv * 0.5 + 0.5
    nrm[:, :, 2] = nz * inv * 0.5 + 0.5
    return nrm


def downsample_mean(arr: np.ndarray, factor: int = 2) -> np.ndarray:
    """Box-downsamples (H, W, ...) array by an integer factor."""
    if factor <= 1:
        return arr
    h, w = arr.shape[:2]
    nh, nw = h // factor, w // factor
    if arr.ndim == 2:
        return arr[:nh * factor, :nw * factor].reshape(nh, factor, nw, factor).mean(axis=(1, 3))
    c = arr.shape[2]
    return arr[:nh * factor, :nw * factor, :c].reshape(nh, factor, nw, factor, c).mean(axis=(1, 3))


# ---------------------------------------------------------------------------
# 2. WEATHERING COMPOSITORS (SEAMS, RIVETS, CHIPPING, SOOT, GRIME)
# ---------------------------------------------------------------------------

def apply_panel_seams_and_rivets(
    img: np.ndarray,
    hmap: np.ndarray,
    orm: np.ndarray,
    stations: list[float],
    stringers: list[float],
    hatches: list[tuple[float, float, float, float]] = (),
    rough_base: float = 0.54,
    metal_base: float = 0.16,
    chip_strength: float = 0.45,
    chip_color: tuple[float, float, float] = (0.61, 0.64, 0.65),
    seam_darken: float = 0.22,
    rivet_step_px: int = 18,
    seed: int = 101,
) -> None:
    """Applies aerospace panel seams, double-row flush rivet dimples, edge wear, and hatches in-place."""
    h, w = hmap.shape
    rng = np.random.default_rng(seed)

    grain = fbm2d(h, w, base_freq=28, octaves=4, seed=seed + 3)
    streak = fbm2d(h, w, base_freq=14, octaves=3, seed=seed + 7)
    wear = fbm2d(h, w, base_freq=42, octaves=3, seed=seed + 13)
    sdir = 0.65 * np.roll(streak, 3, axis=1) + 0.35 * streak

    micro = (grain - 0.5) * 0.048 + (sdir - 0.5) * 0.036
    img[:, :, :3] = np.clip(img[:, :, :3] + micro[:, :, None], 0.0, 1.0)
    hmap += (grain - 0.5) * 0.055

    orm[:, :, 0] = np.clip(0.96 - (1.0 - grain) * 0.07, 0.65, 1.0)
    orm[:, :, 1] = np.clip(rough_base + (grain - 0.5) * 0.10 + (sdir - 0.5) * 0.06, 0.12, 0.96)
    orm[:, :, 2] = np.clip(metal_base, 0.0, 1.0)

    us_px = sorted({int(u * w) for u in stations if 6 < int(u * w) < w - 6})
    vs_px = sorted({int(v * h) for v in stringers if 6 < int(v * h) < h - 6})

    # Per-panel tonal & roughness variation
    u_bounds = [0] + us_px + [w]
    v_bounds = [0] + vs_px + [h]
    for vi in range(len(v_bounds) - 1):
        y0, y1 = v_bounds[vi], v_bounds[vi + 1]
        for ui in range(len(u_bounds) - 1):
            x0, x1 = u_bounds[ui], u_bounds[ui + 1]
            if (vi + ui) % 3 == 0 and (x1 - x0) > 24:
                continue
            tone = rng.uniform(0.955, 1.045)
            rj = rng.uniform(-0.03, 0.03)
            img[y0:y1, x0:x1, :3] = np.clip(img[y0:y1, x0:x1, :3] * tone, 0.0, 1.0)
            orm[y0:y1, x0:x1, 1] = np.clip(orm[y0:y1, x0:x1, 1] + rj, 0.12, 0.96)

    chip_arr = np.array(chip_color[:3], dtype=np.float32)

    for px in us_px:
        img[:, max(0, px - 2):px + 3, :3] *= (1.0 - seam_darken * 0.32)
        img[:, px:px + 2, :3] *= (1.0 - seam_darken)
        hmap[:, px:px + 2] = 0.24
        orm[:, max(0, px - 2):px + 3, 0] *= 0.88
        orm[:, px:px + 2, 0] *= 0.68
        orm[:, px:px + 2, 1] = np.clip(orm[:, px:px + 2, 1] + 0.14, 0.12, 0.96)

        if chip_strength > 0.01 and px + 2 < w:
            chip_y = np.where(wear[:, px] > 0.69)[0]
            if chip_y.size > 0:
                img[chip_y, px + 2, :3] = img[chip_y, px + 2, :3] * (1.0 - chip_strength) + chip_arr * chip_strength
                orm[chip_y, px + 2, 1] = 0.32
                orm[chip_y, px + 2, 2] = np.maximum(orm[chip_y, px + 2, 2], 0.62)

        for dx, off in ((5, 0), (-5, rivet_step_px // 2)):
            rx_p = px + dx
            if 2 < rx_p < w - 2:
                ry = np.arange(8 + off, h - 8, rivet_step_px)
                img[ry, rx_p, :3] *= 0.86
                hmap[ry, rx_p] = 0.66
                hmap[ry, rx_p - 1] = 0.41
                orm[ry, rx_p, 1] = 0.34
                orm[ry, rx_p, 2] = np.maximum(orm[ry, rx_p, 2], 0.44)

    for py in vs_px:
        img[max(0, py - 2):py + 3, :, :3] *= (1.0 - seam_darken * 0.32)
        img[py:py + 2, :, :3] *= (1.0 - seam_darken)
        hmap[py:py + 2, :] = 0.24
        orm[max(0, py - 2):py + 3, :, 0] *= 0.88
        orm[py:py + 2, :, 0] *= 0.68
        orm[py:py + 2, :, 1] = np.clip(orm[py:py + 2, :, 1] + 0.14, 0.12, 0.96)

        if chip_strength > 0.01 and py + 2 < h:
            chip_x = np.where(wear[py, :] > 0.70)[0]
            if chip_x.size > 0:
                img[py + 2, chip_x, :3] = img[py + 2, chip_x, :3] * (1.0 - chip_strength) + chip_arr * chip_strength
                orm[py + 2, chip_x, 1] = 0.32
                orm[py + 2, chip_x, 2] = np.maximum(orm[py + 2, chip_x, 2], 0.62)

        for dy, off in ((5, 0), (-5, rivet_step_px // 2)):
            ry_p = py + dy
            if 2 < ry_p < h - 2:
                rx = np.arange(8 + off, w - 8, rivet_step_px + 2)
                img[ry_p, rx, :3] *= 0.86
                hmap[ry_p, rx] = 0.66
                hmap[ry_p - 1, rx] = 0.41
                orm[ry_p, rx, 1] = 0.34
                orm[ry_p, rx, 2] = np.maximum(orm[ry_p, rx, 2], 0.44)

    for (hu, hv, hw, hh) in hatches:
        x0 = max(2, int(hu * w))
        y0 = max(2, int(hv * h))
        x1 = min(w - 2, x0 + max(16, int(hw * w)))
        y1 = min(h - 2, y0 + max(12, int(hh * h)))
        img[y0:y1, x0:x1, :3] = np.clip(img[y0:y1, x0:x1, :3] * rng.uniform(0.92, 1.05), 0.0, 1.0)
        for sl in (
            (slice(y0, y0 + 2), slice(x0, x1)),
            (slice(y1 - 2, y1), slice(x0, x1)),
            (slice(y0, y1), slice(x0, x0 + 2)),
            (slice(y0, y1), slice(x1 - 2, x1)),
        ):
            img[sl[0], sl[1], :3] *= 0.66
            hmap[sl[0], sl[1]] = 0.18
            orm[sl[0], sl[1], 0] *= 0.56
        if chip_strength > 0.01 and y0 > 3:
            img[y0 - 1, x0:x1:5, :3] = img[y0 - 1, x0:x1:5, :3] * 0.55 + chip_arr * 0.45
            orm[y0 - 1, x0:x1:5, 2] = np.maximum(orm[y0 - 1, x0:x1:5, 2], 0.55)


def apply_edge_chipping(
    img: np.ndarray,
    hmap: np.ndarray,
    orm: np.ndarray,
    mask: np.ndarray | None = None,
    chip_color: tuple[float, float, float] = (0.61, 0.64, 0.65),
    intensity: float = 0.52,
    threshold: float = 0.72,
    seed: int = 202,
) -> None:
    """Applies procedural bare-metal paint chipping onto Albedo, Height, and ORM maps."""
    h, w = hmap.shape
    hf = fbm2d(h, w, base_freq=48, octaves=3, seed=seed)
    chip = np.clip((hf - threshold) / max(1.0 - threshold, 0.05), 0.0, 1.0) * intensity
    if mask is not None:
        chip = chip * np.clip(mask, 0.0, 1.0)
    cc = np.array(chip_color[:3], dtype=np.float32)
    img[:, :, :3] = np.clip(img[:, :, :3] * (1.0 - chip[:, :, None]) + cc[None, None, :] * chip[:, :, None], 0.0, 1.0)
    hmap -= chip * 0.14
    orm[:, :, 1] = np.clip(orm[:, :, 1] - chip * 0.42, 0.18, 0.96)
    orm[:, :, 2] = np.clip(orm[:, :, 2] + chip * 0.95, 0.0, 0.92)


def apply_exhaust_soot(
    img: np.ndarray,
    orm: np.ndarray,
    plumes: list[tuple[float, float, float, float, float, float]],
    seed: int = 303,
) -> None:
    """Applies directional turbulent exhaust soot feathering.

    Each plume tuple is (u_center, y_norm_center, sigma_u_aft, sigma_u_fwd, sigma_v, strength).
    Here aft is +U (u >= u_center) by default, matching heli_lib hull UV orientation (tail at u=0..0.35 or u>=eu).
    """
    h, w = orm.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    u = xx / float(w)
    yn = yy / float(h)
    turb = fbm2d(h, w, base_freq=18, octaves=3, seed=seed)
    for (eu, ev, su_aft, su_fwd, sv, strength) in plumes:
        du = np.where(u >= eu, (u - eu) / max(su_aft, 1e-3), (eu - u) / max(su_fwd, 1e-3))
        soot = np.exp(-(du ** 2)) * np.exp(-((yn - ev) / max(sv, 1e-3)) ** 2) * strength * (0.68 + 0.48 * turb)
        soot = np.clip(soot, 0.0, 0.78)
        img[:, :, :3] *= (1.0 - soot[:, :, None])
        orm[:, :, 1] = np.clip(orm[:, :, 1] + soot * 0.75, 0.08, 0.98)
        orm[:, :, 2] = np.clip(orm[:, :, 2] * (1.0 - soot * 0.65), 0.0, 1.0)


def apply_belly_grime(
    img: np.ndarray,
    orm: np.ndarray,
    grime_mask: np.ndarray,
    dust_color: tuple[float, float, float] = (0.48, 0.46, 0.40),
    intensity: float = 0.25,
    seed: int = 404,
) -> None:
    """Adds mottled field dust/grime onto lower fuselage/wheel-well regions."""
    h, w = orm.shape[:2]
    n_dust = fbm2d(h, w, base_freq=16, octaves=3, seed=seed)
    dm = np.clip(grime_mask, 0.0, 1.0) * np.clip((n_dust - 0.36) * 1.8, 0.0, 1.0) * intensity
    dc = np.array(dust_color[:3], dtype=np.float32)
    img[:, :, :3] = np.clip(img[:, :, :3] * (1.0 - dm[:, :, None]) + dc[None, None, :] * dm[:, :, None], 0.0, 1.0)
    orm[:, :, 1] = np.clip(orm[:, :, 1] + dm * 0.65, 0.12, 0.98)
    orm[:, :, 2] = np.clip(orm[:, :, 2] * (1.0 - dm * 0.55), 0.0, 1.0)


# ---------------------------------------------------------------------------
# 3. REUSABLE MATERIAL SYNTHESIS (KRINKLE, PAINTED METAL, TREAD, QUILT, ROTOR, TIRE)
# ---------------------------------------------------------------------------

def make_anodized_krinkle(
    h: int,
    w: int,
    base_rgb: tuple[float, float, float] = (0.067, 0.078, 0.094),
    rough: float = 0.72,
    metal: float = 0.10,
    grain_amp: float = 0.032,
    wear_amount: float = 0.22,
    seed: int = 505,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Generates anodized matte-black/charcoal krinkle subpanel Albedo, Height, ORM float32 maps."""
    n_fine = fbm2d(h, w, base_freq=44, octaves=3, seed=seed)
    n_mac = fbm2d(h, w, base_freq=10, octaves=3, seed=seed + 1)
    alb = np.zeros((h, w, 3), dtype=np.float32)
    for c in range(3):
        alb[:, :, c] = np.clip(base_rgb[c] * (0.88 + 0.24 * n_mac) + (n_fine - 0.5) * grain_amp, 0.015, 1.0)
    hmap = 0.54 + (n_fine - 0.5) * 0.26
    orm = np.ones((h, w, 3), dtype=np.float32)
    orm[:, :, 0] = 0.95 - (1.0 - n_mac) * 0.06
    orm[:, :, 1] = np.clip(rough + (n_fine - 0.5) * 0.14, 0.45, 0.94)
    orm[:, :, 2] = metal
    if wear_amount > 0.01:
        apply_edge_chipping(alb, hmap, orm, chip_color=(0.48, 0.52, 0.55), intensity=wear_amount, threshold=0.76, seed=seed + 2)
    return alb, hmap, orm


def make_painted_metal(
    h: int,
    w: int,
    base_rgb: tuple[float, float, float] = (0.118, 0.133, 0.157),
    dark_rgb: tuple[float, float, float] | None = None,
    chip_rgb: tuple[float, float, float] = (0.58, 0.62, 0.64),
    rough: float = 0.58,
    metal: float = 0.20,
    chip_intensity: float = 0.45,
    grime_intensity: float = 0.18,
    seed: int = 555,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Generates weathered painted cockpit/structural metal with patina & aluminum chipping."""
    n1 = fbm2d(h, w, base_freq=18, octaves=4, seed=seed)
    n2 = fbm2d(h, w, base_freq=52, octaves=3, seed=seed + 1)
    if dark_rgb is None:
        dark_rgb = (base_rgb[0] * 0.68, base_rgb[1] * 0.68, base_rgb[2] * 0.68)
    alb = np.zeros((h, w, 3), dtype=np.float32)
    pat = np.clip((n1 - 0.52) * 1.5, 0.0, 1.0)
    for c in range(3):
        alb[:, :, c] = base_rgb[c] * (0.87 + 0.20 * n1) + (dark_rgb[c] - base_rgb[c]) * pat
    alb += (n2[:, :, None] - 0.5) * 0.045
    grime = np.clip((n1 - 0.58) * 1.8, 0.0, 1.0) * grime_intensity
    alb *= (1.0 - grime[:, :, None])
    hmap = 0.50 + (n2 - 0.5) * 0.12
    orm = np.ones((h, w, 3), dtype=np.float32)
    orm[:, :, 0] = 0.96 - grime * 0.18
    orm[:, :, 1] = np.clip(rough + (n2 - 0.5) * 0.12 + grime * 0.22, 0.20, 0.92)
    orm[:, :, 2] = metal
    if chip_intensity > 0.01:
        apply_edge_chipping(alb, hmap, orm, chip_color=chip_rgb, intensity=chip_intensity, threshold=0.73, seed=seed + 2)
    return np.clip(alb, 0.0, 1.0), hmap, orm


def make_treadplate_grime(
    h: int,
    w: int,
    base_rgb: tuple[float, float, float] = (0.20, 0.22, 0.24),
    dust_rgb: tuple[float, float, float] = (0.38, 0.37, 0.33),
    lug_freq: int = 22,
    scuff_intensity: float = 0.45,
    dust_intensity: float = 0.28,
    seed: int = 606,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Generates boot-scuffed diamond treadplate floor PBR with dusty lug recesses."""
    n1 = fbm2d(h, w, base_freq=14, octaves=4, seed=seed)
    n2 = fbm2d(h, w, base_freq=40, octaves=3, seed=seed + 1)
    yy, xx = np.mgrid[0:h, 0:w]
    ut = (xx / float(w)) * lug_freq
    vt = (yy / float(h)) * lug_freq
    fx = (ut % 1.0) - 0.5
    fy = (vt % 1.0) - 0.5
    cell = ((np.floor(ut) + np.floor(vt)) % 2) == 0
    rx = np.where(cell, fx + fy, fx - fy)
    ry = np.where(cell, -fx + fy, fx + fy)
    lug = ((np.abs(rx) < 0.26) & (np.abs(ry) < 0.09)).astype(np.float32)

    scuff = np.clip((n1 - 0.44) * 2.0, 0.0, 1.0) * scuff_intensity
    dust = np.clip((0.52 - n1) * 2.0, 0.0, 1.0) * (1.0 - lug) * dust_intensity

    alb = np.zeros((h, w, 3), dtype=np.float32)
    for c in range(3):
        bt = base_rgb[c] * (0.82 + 0.24 * n2) + lug * (0.14 + 0.20 * scuff)
        alb[:, :, c] = bt * (1.0 - dust) + dust_rgb[c] * dust
    hmap = 0.44 + lug * 0.34 + (n2 - 0.5) * 0.06
    orm = np.ones((h, w, 3), dtype=np.float32)
    orm[:, :, 0] = 0.94 - (1.0 - lug) * 0.12
    orm[:, :, 1] = np.clip(0.48 - lug * (0.14 + 0.18 * scuff) + dust * 0.45, 0.18, 0.94)
    orm[:, :, 2] = np.clip((0.54 + lug * (0.24 + 0.18 * scuff)) * (1.0 - dust), 0.10, 0.92)
    return np.clip(alb, 0.0, 1.0), hmap, orm


def make_quilted_liner(
    h: int,
    w: int,
    base_rgb: tuple[float, float, float] = (0.22, 0.25, 0.24),
    diamond_freq: int = 10,
    grime_intensity: float = 0.18,
    seed: int = 707,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Generates diamond-quilted acoustic cockpit/cabin liner with seam creases & grime."""
    n1 = fbm2d(h, w, base_freq=14, octaves=4, seed=seed)
    n2 = fbm2d(h, w, base_freq=42, octaves=3, seed=seed + 1)
    yy, xx = np.mgrid[0:h, 0:w]
    uq = (xx / float(w)) * diamond_freq
    vq = (yy / float(h)) * diamond_freq
    dq = np.abs(((uq + vq) % 1.0) - 0.5) + np.abs(((uq - vq) % 1.0) - 0.5)
    puff = np.clip(1.0 - dq * 0.85, 0.0, 1.0)
    seam = (dq > 0.86).astype(np.float32)
    grime = np.clip((n1 - 0.50) * 1.5, 0.0, 1.0) * grime_intensity

    alb = np.zeros((h, w, 3), dtype=np.float32)
    for c in range(3):
        alb[:, :, c] = (base_rgb[c] * (0.76 + 0.30 * puff) * (1.0 - 0.35 * seam) + (n2 - 0.5) * 0.04) * (1.0 - grime)
    hmap = 0.35 + puff * 0.38 - seam * 0.20
    orm = np.ones((h, w, 3), dtype=np.float32)
    orm[:, :, 0] = 0.96 - seam * 0.28 - grime * 0.15
    orm[:, :, 1] = np.clip(0.84 + grime * 0.25, 0.55, 0.96)
    orm[:, :, 2] = 0.03
    return np.clip(alb, 0.0, 1.0), hmap, orm


def make_rotor_pbr(
    size: int = 512,
    base_rgb: tuple[float, float, float] = (0.16, 0.17, 0.19),
    le_rgb: tuple[float, float, float] = (0.44, 0.46, 0.49),
    tip_rgb: tuple[float, float, float] = (0.88, 0.88, 0.84),
    stripe_rgb: tuple[float, float, float] = (0.82, 0.15, 0.11),
    seed: int = 808,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Generates composite/metal rotor blade PBR with titanium leading-edge erosion & tip stripes."""
    rw = size
    ryy, rxx = np.mgrid[0:rw, 0:rw]
    ru = rxx / float(rw)
    rg = fbm2d(rw, rw, base_freq=20, octaves=3, seed=seed)
    rc = fbm2d(rw, rw, base_freq=42, octaves=3, seed=seed + 1)

    alb = np.zeros((rw, rw, 3), dtype=np.float32)
    for c in range(3):
        alb[:, :, c] = base_rgb[c] + (rg - 0.5) * 0.06
    hmap = 0.48 + rg * 0.08
    orm = np.ones((rw, rw, 3), dtype=np.float32)
    orm[:, :, 0] = 0.96
    orm[:, :, 1] = np.clip(0.42 + (rg - 0.5) * 0.14, 0.22, 0.85)
    orm[:, :, 2] = 0.20

    le = int(rw * 0.12)
    for c in range(3):
        alb[:le, :, c] = le_rgb[c] + (rg[:le, :] - 0.5) * 0.055
    orm[:le, :, 2] = 0.72
    orm[:le, :, 1] = 0.30
    hmap[le, :] = 0.30

    erode = (ryy >= le) & (ryy < le + max(10, rw // 28)) & (ru > 0.50) & (rc > 0.58)
    for c in range(3):
        alb[:, :, c] = np.where(erode, le_rgb[c] * 1.08, alb[:, :, c])
    orm[erode, 2] = 0.65
    orm[erode, 1] = 0.32

    u0, u1 = int(rw * 0.89), int(rw * 0.94)
    for c in range(3):
        alb[:, u0:u1, c] = tip_rgb[c] - rg[:, u0:u1] * 0.055
        alb[:, u1:, c] = stripe_rgb[c] - rg[:, u1:] * 0.055
    return np.clip(alb, 0.0, 1.0), hmap, orm


def make_tire_pbr(
    size: int = 256,
    base_rgb: tuple[float, float, float] = (0.09, 0.09, 0.095),
    dust_rgb: tuple[float, float, float] = (0.34, 0.32, 0.28),
    n_grooves: int = 10,
    dust_intensity: float = 0.22,
    seed: int = 909,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Generates dusty treaded aircraft tire PBR."""
    tg = fbm2d(size, size, base_freq=22, octaves=3, seed=seed)
    td = fbm2d(size, size, base_freq=10, octaves=3, seed=seed + 1)
    alb = np.zeros((size, size, 3), dtype=np.float32)
    for c in range(3):
        alb[:, :, c] = base_rgb[c] + (tg - 0.5) * 0.035
    hmap = np.full((size, size), 0.52, dtype=np.float32)
    orm = np.ones((size, size, 3), dtype=np.float32)
    orm[:, :, 0] = 0.92
    orm[:, :, 1] = 0.88 + (tg - 0.5) * 0.06
    orm[:, :, 2] = 0.02

    step = max(8, size // max(4, n_grooves))
    gw = max(2, size // 80)
    for gx in range(0, size, step):
        alb[:, gx:gx + gw, :] *= 0.62
        hmap[:, gx:gx + gw] = 0.20
        orm[:, gx:gx + gw, 0] = 0.65

    dm = np.clip((td - 0.44) * 1.8, 0.0, 1.0) * dust_intensity
    for c in range(3):
        alb[:, :, c] = alb[:, :, c] * (1.0 - dm) + dust_rgb[c] * dm
    return np.clip(alb, 0.0, 1.0), hmap, orm


# ---------------------------------------------------------------------------
# 4. VECTOR-SDF STENCILS & EMBLEMS (NO PIL REQUIRED)
# ---------------------------------------------------------------------------

_GLYPHS: dict[str, list[list[tuple[float, float]]]] = {
    "0": [[(0.2, 0.08), (0.8, 0.08), (0.88, 0.22), (0.88, 0.78), (0.8, 0.92), (0.2, 0.92), (0.12, 0.78), (0.12, 0.22), (0.2, 0.08)]],
    "1": [[(0.28, 0.24), (0.55, 0.08), (0.55, 0.92)], [(0.24, 0.92), (0.84, 0.92)]],
    "2": [[(0.14, 0.24), (0.28, 0.08), (0.72, 0.08), (0.86, 0.22), (0.84, 0.42), (0.14, 0.92), (0.88, 0.92)]],
    "3": [[(0.16, 0.14), (0.34, 0.08), (0.74, 0.08), (0.86, 0.22), (0.84, 0.40), (0.64, 0.48), (0.42, 0.48)], [(0.64, 0.48), (0.86, 0.60), (0.86, 0.80), (0.72, 0.92), (0.28, 0.92), (0.14, 0.82)]],
    "4": [[(0.74, 0.92), (0.74, 0.08), (0.14, 0.64), (0.88, 0.64)]],
    "5": [[(0.84, 0.08), (0.20, 0.08), (0.16, 0.46), (0.68, 0.46), (0.86, 0.60), (0.86, 0.80), (0.70, 0.92), (0.24, 0.92), (0.14, 0.82)]],
    "6": [[(0.78, 0.12), (0.56, 0.08), (0.26, 0.14), (0.14, 0.36), (0.14, 0.80), (0.28, 0.92), (0.74, 0.92), (0.86, 0.78), (0.86, 0.58), (0.72, 0.46), (0.16, 0.46)]],
    "7": [[(0.12, 0.08), (0.88, 0.08), (0.62, 0.46), (0.42, 0.74), (0.34, 0.92)]],
    "8": [[(0.28, 0.48), (0.16, 0.36), (0.16, 0.18), (0.30, 0.08), (0.70, 0.08), (0.84, 0.18), (0.84, 0.36), (0.72, 0.48), (0.28, 0.48), (0.14, 0.60), (0.14, 0.80), (0.28, 0.92), (0.72, 0.92), (0.86, 0.80), (0.86, 0.60), (0.72, 0.48)]],
    "9": [[(0.84, 0.54), (0.26, 0.54), (0.14, 0.40), (0.14, 0.20), (0.28, 0.08), (0.72, 0.08), (0.86, 0.22), (0.86, 0.74), (0.70, 0.92), (0.28, 0.92)]],
    "-": [[(0.22, 0.50), (0.78, 0.50)]],
    ".": [[(0.45, 0.86), (0.55, 0.86), (0.55, 0.94), (0.45, 0.94)]],
    "·": [[(0.45, 0.46), (0.55, 0.46), (0.55, 0.54), (0.45, 0.54)]],
    "/": [[(0.18, 0.92), (0.82, 0.08)]],
    "%": [[(0.16, 0.90), (0.84, 0.10)], [(0.20, 0.14), (0.34, 0.14), (0.34, 0.28), (0.20, 0.28), (0.20, 0.14)], [(0.66, 0.72), (0.80, 0.72), (0.80, 0.86), (0.66, 0.86), (0.66, 0.72)]],
    "A": [[(0.12, 0.92), (0.50, 0.08), (0.88, 0.92)], [(0.26, 0.62), (0.74, 0.62)]],
    "B": [[(0.18, 0.92), (0.18, 0.08), (0.68, 0.08), (0.82, 0.20), (0.82, 0.36), (0.68, 0.48), (0.18, 0.48)], [(0.68, 0.48), (0.86, 0.60), (0.86, 0.80), (0.70, 0.92), (0.18, 0.92)]],
    "C": [[(0.84, 0.20), (0.68, 0.08), (0.30, 0.08), (0.14, 0.24), (0.14, 0.76), (0.30, 0.92), (0.68, 0.92), (0.84, 0.80)]],
    "D": [[(0.18, 0.92), (0.18, 0.08), (0.64, 0.08), (0.84, 0.24), (0.84, 0.76), (0.64, 0.92), (0.18, 0.92)]],
    "E": [[(0.82, 0.08), (0.18, 0.08), (0.18, 0.92), (0.84, 0.92)], [(0.18, 0.48), (0.70, 0.48)]],
    "F": [[(0.82, 0.08), (0.18, 0.08), (0.18, 0.92)], [(0.18, 0.48), (0.70, 0.48)]],
    "G": [[(0.84, 0.20), (0.68, 0.08), (0.30, 0.08), (0.14, 0.24), (0.14, 0.76), (0.30, 0.92), (0.72, 0.92), (0.86, 0.78), (0.86, 0.54), (0.54, 0.54)]],
    "H": [[(0.18, 0.08), (0.18, 0.92)], [(0.82, 0.08), (0.82, 0.92)], [(0.18, 0.48), (0.82, 0.48)]],
    "I": [[(0.32, 0.08), (0.68, 0.08)], [(0.50, 0.08), (0.50, 0.92)], [(0.32, 0.92), (0.68, 0.92)]],
    "K": [[(0.18, 0.08), (0.18, 0.92)], [(0.82, 0.08), (0.20, 0.52), (0.84, 0.92)]],
    "L": [[(0.20, 0.08), (0.20, 0.92), (0.84, 0.92)]],
    "M": [[(0.12, 0.92), (0.12, 0.08), (0.50, 0.56), (0.88, 0.08), (0.88, 0.92)]],
    "N": [[(0.16, 0.92), (0.16, 0.08), (0.84, 0.92), (0.84, 0.08)]],
    "O": [[(0.26, 0.08), (0.74, 0.08), (0.86, 0.24), (0.86, 0.76), (0.74, 0.92), (0.26, 0.92), (0.14, 0.76), (0.14, 0.24), (0.26, 0.08)]],
    "P": [[(0.18, 0.92), (0.18, 0.08), (0.70, 0.08), (0.84, 0.20), (0.84, 0.40), (0.70, 0.52), (0.18, 0.52)]],
    "R": [[(0.18, 0.92), (0.18, 0.08), (0.70, 0.08), (0.84, 0.20), (0.84, 0.38), (0.70, 0.50), (0.18, 0.50)], [(0.52, 0.50), (0.84, 0.92)]],
    "S": [[(0.82, 0.18), (0.68, 0.08), (0.30, 0.08), (0.16, 0.20), (0.16, 0.38), (0.84, 0.58), (0.84, 0.80), (0.68, 0.92), (0.28, 0.92), (0.14, 0.82)]],
    "T": [[(0.12, 0.08), (0.88, 0.08)], [(0.50, 0.08), (0.50, 0.92)]],
    "U": [[(0.16, 0.08), (0.16, 0.76), (0.30, 0.92), (0.70, 0.92), (0.84, 0.76), (0.84, 0.08)]],
    "V": [[(0.14, 0.08), (0.50, 0.92), (0.86, 0.08)]],
    "W": [[(0.10, 0.08), (0.28, 0.92), (0.50, 0.40), (0.72, 0.92), (0.90, 0.08)]],
    "X": [[(0.16, 0.08), (0.84, 0.92)], [(0.84, 0.08), (0.16, 0.92)]],
    "Y": [[(0.14, 0.08), (0.50, 0.52), (0.86, 0.08)], [(0.50, 0.52), (0.50, 0.92)]],
    "Z": [[(0.14, 0.08), (0.86, 0.08), (0.14, 0.92), (0.86, 0.92)]],
    # Cyrillic key glyphs
    "А": [[(0.12, 0.92), (0.50, 0.08), (0.88, 0.92)], [(0.26, 0.62), (0.74, 0.62)]],
    "Б": [[(0.80, 0.08), (0.18, 0.08), (0.18, 0.92), (0.72, 0.92), (0.84, 0.78), (0.84, 0.56), (0.72, 0.44), (0.18, 0.44)]],
    "В": [[(0.18, 0.92), (0.18, 0.08), (0.68, 0.08), (0.82, 0.20), (0.82, 0.36), (0.68, 0.48), (0.18, 0.48)], [(0.68, 0.48), (0.86, 0.60), (0.86, 0.80), (0.70, 0.92), (0.18, 0.92)]],
    "Г": [[(0.82, 0.08), (0.20, 0.08), (0.20, 0.92)]],
    "Д": [[(0.14, 0.92), (0.14, 0.78), (0.86, 0.78), (0.86, 0.92)], [(0.24, 0.78), (0.34, 0.08), (0.74, 0.08), (0.74, 0.78)]],
    "Е": [[(0.82, 0.08), (0.18, 0.08), (0.18, 0.92), (0.84, 0.92)], [(0.18, 0.48), (0.70, 0.48)]],
    "Ё": [[(0.82, 0.18), (0.18, 0.18), (0.18, 0.92), (0.84, 0.92)], [(0.18, 0.54), (0.70, 0.54)], [(0.32, 0.06), (0.38, 0.06)], [(0.62, 0.06), (0.68, 0.06)]],
    "Ж": [[(0.50, 0.08), (0.50, 0.92)], [(0.12, 0.08), (0.50, 0.50), (0.12, 0.92)], [(0.88, 0.08), (0.50, 0.50), (0.88, 0.92)], [(0.34, 0.50), (0.66, 0.50)]],
    "З": [[(0.16, 0.14), (0.34, 0.08), (0.74, 0.08), (0.86, 0.22), (0.84, 0.40), (0.64, 0.48), (0.42, 0.48)], [(0.64, 0.48), (0.86, 0.60), (0.86, 0.80), (0.72, 0.92), (0.28, 0.92), (0.14, 0.82)]],
    "И": [[(0.16, 0.08), (0.16, 0.92), (0.84, 0.08), (0.84, 0.92)]],
    "Й": [[(0.16, 0.16), (0.16, 0.92), (0.84, 0.16), (0.84, 0.92)], [(0.34, 0.05), (0.50, 0.10), (0.66, 0.05)]],
    "К": [[(0.18, 0.08), (0.18, 0.92)], [(0.82, 0.08), (0.20, 0.52), (0.84, 0.92)]],
    "Л": [[(0.14, 0.92), (0.32, 0.08), (0.82, 0.08), (0.82, 0.92)]],
    "М": [[(0.12, 0.92), (0.12, 0.08), (0.50, 0.56), (0.88, 0.08), (0.88, 0.92)]],
    "Н": [[(0.18, 0.08), (0.18, 0.92)], [(0.82, 0.08), (0.82, 0.92)], [(0.18, 0.48), (0.82, 0.48)]],
    "О": [[(0.26, 0.08), (0.74, 0.08), (0.86, 0.24), (0.86, 0.76), (0.74, 0.92), (0.26, 0.92), (0.14, 0.76), (0.14, 0.24), (0.26, 0.08)]],
    "П": [[(0.18, 0.92), (0.18, 0.08), (0.82, 0.08), (0.82, 0.92)]],
    "Р": [[(0.18, 0.92), (0.18, 0.08), (0.70, 0.08), (0.84, 0.20), (0.84, 0.40), (0.70, 0.52), (0.18, 0.52)]],
    "С": [[(0.84, 0.20), (0.68, 0.08), (0.30, 0.08), (0.14, 0.24), (0.14, 0.76), (0.30, 0.92), (0.68, 0.92), (0.84, 0.80)]],
    "Т": [[(0.12, 0.08), (0.88, 0.08)], [(0.50, 0.08), (0.50, 0.92)]],
    "У": [[(0.16, 0.08), (0.50, 0.54), (0.84, 0.08)], [(0.50, 0.54), (0.28, 0.92)]],
    "Ф": [[(0.50, 0.06), (0.50, 0.94)], [(0.26, 0.24), (0.74, 0.24), (0.86, 0.36), (0.86, 0.62), (0.74, 0.74), (0.26, 0.74), (0.14, 0.62), (0.14, 0.36), (0.26, 0.24)]],
    "Х": [[(0.16, 0.08), (0.84, 0.92)], [(0.84, 0.08), (0.16, 0.92)]],
    "Ц": [[(0.18, 0.08), (0.18, 0.82), (0.80, 0.82), (0.80, 0.08)], [(0.80, 0.82), (0.88, 0.94)]],
    "Ч": [[(0.18, 0.08), (0.18, 0.44), (0.34, 0.56), (0.82, 0.56)], [(0.82, 0.08), (0.82, 0.92)]],
    "Ш": [[(0.14, 0.08), (0.14, 0.90), (0.86, 0.90), (0.86, 0.08)], [(0.50, 0.08), (0.50, 0.90)]],
    "Щ": [[(0.14, 0.08), (0.14, 0.84), (0.82, 0.84), (0.82, 0.08)], [(0.48, 0.08), (0.48, 0.84)], [(0.82, 0.84), (0.90, 0.95)]],
    "Ъ": [[(0.12, 0.08), (0.36, 0.08), (0.36, 0.92), (0.74, 0.92), (0.86, 0.80), (0.86, 0.60), (0.74, 0.48), (0.36, 0.48)]],
    "Ы": [[(0.14, 0.08), (0.14, 0.92), (0.50, 0.92), (0.62, 0.80), (0.62, 0.60), (0.50, 0.48), (0.14, 0.48)], [(0.84, 0.08), (0.84, 0.92)]],
    "Ь": [[(0.20, 0.08), (0.20, 0.92), (0.70, 0.92), (0.84, 0.80), (0.84, 0.60), (0.70, 0.48), (0.20, 0.48)]],
    "Э": [[(0.18, 0.20), (0.34, 0.08), (0.68, 0.08), (0.84, 0.24), (0.84, 0.76), (0.68, 0.92), (0.34, 0.92), (0.18, 0.80)], [(0.34, 0.50), (0.84, 0.50)]],
    "Ю": [[(0.12, 0.08), (0.12, 0.92)], [(0.12, 0.50), (0.36, 0.50)], [(0.48, 0.08), (0.76, 0.08), (0.88, 0.24), (0.88, 0.76), (0.76, 0.92), (0.48, 0.92), (0.36, 0.76), (0.36, 0.24), (0.48, 0.08)]],
    "Я": [[(0.82, 0.92), (0.82, 0.08), (0.30, 0.08), (0.16, 0.20), (0.16, 0.40), (0.30, 0.52), (0.82, 0.52)], [(0.48, 0.52), (0.16, 0.92)]],
}


def draw_vector_text(
    img: np.ndarray,
    text: str,
    cx_px: float,
    cy_px: float,
    height_px: float,
    color: tuple[float, float, float] = (0.93, 0.95, 0.96),
    outline_color: tuple[float, float, float] | None = None,
    aspect_x: float = 0.72,
    stroke_frac: float = 0.11,
    anchor: str = "mm",
    flip_x: bool = False,
    flip_y: bool = False,
    em_img: np.ndarray | None = None,
    em_val: float = 0.95,
) -> None:
    """Renders crisp anti-aliased vector-SDF stencil text into pure-NumPy float32 images."""
    if not text:
        return
    h, w = img.shape[:2]
    chars = list(text.upper())
    gh = float(height_px)
    gw = gh * aspect_x
    gap = gh * 0.22
    n_ch = len(chars)
    total_w = n_ch * gw + max(0, n_ch - 1) * gap
    pad = int(math.ceil(gh * 0.35)) + 6

    if anchor == "lm":
        x_left = cx_px
    elif anchor == "rm":
        x_left = cx_px - total_w
    else:
        x_left = cx_px - total_w * 0.5
    y_top = cy_px - gh * 0.5

    dx0 = max(0, int(math.floor(x_left)) - pad)
    dy0 = max(0, int(math.floor(y_top)) - pad)
    dx1 = min(w, int(math.ceil(x_left + total_w)) + pad)
    dy1 = min(h, int(math.ceil(y_top + gh)) + pad)
    if dx1 <= dx0 or dy1 <= dy0:
        return

    yy, xx = np.mgrid[dy0:dy1, dx0:dx1]
    lx = xx.astype(np.float32)
    ly = yy.astype(np.float32)
    dist = np.full(lx.shape, 1e6, dtype=np.float32)

    draw_chars = list(reversed(chars)) if flip_x else chars
    for idx, ch in enumerate(draw_chars):
        strokes = _GLYPHS.get(ch)
        if not strokes:
            continue
        ox = x_left + idx * (gw + gap)
        oy = y_top
        for poly in strokes:
            pts = []
            for (gx, gy) in poly:
                ux = (1.0 - gx) if flip_x else gx
                uy = (1.0 - gy) if flip_y else gy
                pts.append((ox + ux * gw, oy + uy * gh))
            for k in range(len(pts) - 1):
                ax, ay = pts[k]
                bx, by = pts[k + 1]
                vx = (bx - ax) / max(aspect_x, 1e-4)
                vy = by - ay
                wx = (lx - ax) / max(aspect_x, 1e-4)
                wy = ly - ay
                seg_l2 = vx * vx + vy * vy + 1e-8
                t = np.clip((wx * vx + wy * vy) / seg_l2, 0.0, 1.0)
                dx_s = wx - t * vx
                dy_s = wy - t * vy
                dist = np.minimum(dist, np.sqrt(dx_s * dx_s + dy_s * dy_s))

    sr = max(1.0, gh * stroke_frac)
    if outline_color is not None:
        ow = max(1.2, sr * 0.65)
        oa = np.clip((sr + ow + 0.7 - dist) / 1.4, 0.0, 1.0)[:, :, None]
        img[dy0:dy1, dx0:dx1, :3] = (
            img[dy0:dy1, dx0:dx1, :3] * (1.0 - oa) + np.array(outline_color[:3], dtype=np.float32) * oa
        )
    fa = np.clip((sr + 0.7 - dist) / 1.4, 0.0, 1.0)[:, :, None]
    img[dy0:dy1, dx0:dx1, :3] = (
        img[dy0:dy1, dx0:dx1, :3] * (1.0 - fa) + np.array(color[:3], dtype=np.float32) * fa
    )
    if em_img is not None:
        em_img[dy0:dy1, dx0:dx1, :3] = np.maximum(em_img[dy0:dy1, dx0:dx1, :3], fa * em_val)


def draw_red_star(
    img: np.ndarray,
    cx_px: float,
    cy_px: float,
    radius_px: float,
    aspect_x: float = 1.0,
    flip_y: bool = False,
    border_rgb: tuple[float, float, float] = (0.95, 0.94, 0.91),
    fill_rgb: tuple[float, float, float] = (0.78, 0.12, 0.10),
) -> None:
    """Draws a crisp 5-pointed aviation red star with white/red outline in pure NumPy."""
    h, w = img.shape[:2]
    pad = int(radius_px * max(aspect_x, 1.0)) + 10
    x0 = max(0, int(cx_px) - pad)
    y0 = max(0, int(cy_px) - pad)
    x1 = min(w, int(cx_px) + pad)
    y1 = min(h, int(cy_px) + pad)
    if x1 <= x0 or y1 <= y0:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1]

    def _poly_mask(rad: float) -> np.ndarray:
        ir = rad * 0.382
        pts = []
        for i in range(10):
            ang = -math.pi * 0.5 + i * math.pi / 5.0
            r = rad if (i % 2 == 0) else ir
            pts.append((cx_px + r * aspect_x * math.cos(ang), cy_px + (-r if flip_y else r) * math.sin(ang)))
        inside = np.zeros(yy.shape, dtype=bool)
        n = len(pts)
        j = n - 1
        for i in range(n):
            xi, yi = pts[i]
            xj, yj = pts[j]
            inside ^= ((yi > yy) != (yj > yy)) & (xx < (xj - xi) * (yy - yi) / (yj - yi + 1e-9) + xi)
            j = i
        return inside

    m_out = _poly_mask(radius_px + max(2.5, radius_px * 0.14))
    m_mid = _poly_mask(radius_px + max(1.0, radius_px * 0.05))
    m_in = _poly_mask(radius_px)
    patch = img[y0:y1, x0:x1, :3]
    patch[m_out] = fill_rgb[:3]
    patch[m_mid] = border_rgb[:3]
    patch[m_in] = fill_rgb[:3]


# ---------------------------------------------------------------------------
# 5. SAFE BLENDER UV PACKING & CYCLES AO BAKING HELPERS
# ---------------------------------------------------------------------------

def allocate_grid_rects(
    base_rect: tuple[float, float, float, float],
    count: int,
    margin: float = 0.010,
) -> list[tuple[float, float, float, float]]:
    """Subdivides a base UV rect into `count` non-overlapping sub-rects with >= margin."""
    u0, v0, u1, v1 = base_rect
    cols = max(1, math.ceil(math.sqrt(count)))
    rows = max(1, math.ceil(count / float(cols)))
    cw = (u1 - u0) / float(cols)
    rh = (v1 - v0) / float(rows)
    mu = min(margin, cw * 0.15)
    mv = min(margin, rh * 0.15)
    out = []
    for idx in range(count):
        r = idx // cols
        c = idx % cols
        out.append((u0 + c * cw + mu, v0 + r * rh + mv, u0 + (c + 1) * cw - mu, v0 + (r + 1) * rh - mv))
    return out


def pack_islands_into_rect(
    obj,
    u0: float,
    v0: float,
    u1: float,
    v1: float,
    angle_limit_deg: float = 66.0,
    island_margin: float = 0.015,
    face_filter=None,
) -> None:
    """Smart-UV-projects selected faces of `obj` and maps them cleanly into [u0,u1]x[v0,v1]."""
    import bpy
    import bmesh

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
    sel_count = 0
    for f in bm.faces:
        flag = True if face_filter is None else bool(face_filter(f))
        f.select = flag
        if flag:
            sel_count += 1
    bmesh.update_edit_mesh(mesh)

    if sel_count == 0:
        bpy.ops.object.mode_set(mode='OBJECT')
        obj.select_set(False)
        return

    try:
        bpy.ops.uv.smart_project(
            angle_limit=math.radians(angle_limit_deg),
            island_margin=island_margin,
            correct_aspect=True,
        )
    except Exception:
        pass

    bm = bmesh.from_edit_mesh(mesh)
    uv_layer = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")
    min_u, min_v = 1e9, 1e9
    max_u, max_v = -1e9, -1e9
    for f in bm.faces:
        if not f.select:
            continue
        for lp in f.loops:
            uv = lp[uv_layer].uv
            min_u = min(min_u, uv.x)
            min_v = min(min_v, uv.y)
            max_u = max(max_u, uv.x)
            max_v = max(max_v, uv.y)

    du = max(max_u - min_u, 1e-5)
    dv = max(max_v - min_v, 1e-5)
    pad_u = (u1 - u0) * 0.025
    pad_v = (v1 - v0) * 0.025
    tu0, tu1 = u0 + pad_u, u1 - pad_u
    tv0, tv1 = v0 + pad_v, v1 - pad_v
    su = tu1 - tu0
    sv = tv1 - tv0

    for f in bm.faces:
        if not f.select:
            continue
        for lp in f.loops:
            uv = lp[uv_layer].uv
            lp[uv_layer].uv = (
                tu0 + ((uv.x - min_u) / du) * su,
                tv0 + ((uv.y - min_v) / dv) * sv,
            )

    bmesh.update_edit_mesh(mesh)
    bpy.ops.object.mode_set(mode='OBJECT')
    obj.select_set(False)


def check_uv_non_overlapping(obj, target_mat=None, grid_res: int = 256) -> tuple[bool, float, str]:
    """Verifies that UVs on `obj` (filtered to `target_mat` if set) lie in [0,1]^2 and do not overlap."""
    if obj is None or obj.type != 'MESH' or len(obj.data.polygons) == 0:
        return False, 1.0, "empty mesh"
    me = obj.data
    if not me.uv_layers:
        return False, 1.0, "no UV layer"
    uv_data = me.uv_layers.active.data
    mat_indices = None
    if target_mat is not None:
        mat_indices = {i for i, m in enumerate(me.materials) if m == target_mat}
        if not mat_indices:
            return True, 0.0, "no matching material faces"

    # Quick out-of-[0,1] tiled-UV check
    for poly in me.polygons:
        if mat_indices is not None and poly.material_index not in mat_indices:
            continue
        for li in poly.loop_indices:
            u, v = uv_data[li].uv
            if u < -0.01 or u > 1.01 or v < -0.01 or v > 1.01:
                return False, 1.0, f"tiled/out-of-bounds UV ({u:.2f}, {v:.2f})"

    # Bounding-box raster overlap check on grid_res x grid_res
    cov = np.zeros((grid_res, grid_res), dtype=np.int32)
    for poly in me.polygons:
        if mat_indices is not None and poly.material_index not in mat_indices:
            continue
        us = [uv_data[li].uv[0] for li in poly.loop_indices]
        vs = [uv_data[li].uv[1] for li in poly.loop_indices]
        x0 = max(0, int(math.floor(min(us) * (grid_res - 1))))
        x1 = min(grid_res - 1, int(math.ceil(max(us) * (grid_res - 1))))
        y0 = max(0, int(math.floor(min(vs) * (grid_res - 1))))
        y1 = min(grid_res - 1, int(math.ceil(max(vs) * (grid_res - 1))))
        if x1 > x0 and y1 > y0:
            cov[y0:y1, x0:x1] += 1

    occupied = int(np.count_nonzero(cov > 0))
    if occupied == 0:
        return True, 0.0, "zero area"
    overlapped = int(np.count_nonzero(cov > 2))
    ratio = overlapped / float(occupied)
    if ratio > 0.12:
        return False, ratio, f"UV overlap ratio {ratio:.2f} > 0.12"
    return True, ratio, "ok"


def _set_cycles_device(device_mode: str, samples: int = 24, distance: float = 0.85) -> str:
    import bpy

    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.025
    scene.cycles.use_denoising = True
    if hasattr(scene.cycles, "denoiser"):
        scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    if hasattr(scene.cycles, "denoising_use_gpu"):
        scene.cycles.denoising_use_gpu = False
    if hasattr(scene.cycles, "use_auto_tile"):
        scene.cycles.use_auto_tile = False

    scene.world = scene.world or bpy.data.worlds.new("BakeWorld")
    scene.world.light_settings.distance = distance
    scene.cycles.max_bounces = 1
    scene.cycles.diffuse_bounces = 1
    scene.cycles.glossy_bounces = 0

    if device_mode == 'CPU':
        scene.cycles.device = 'CPU'
        return 'CPU'

    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = device_mode
        prefs.get_devices()
        devs = [d for d in prefs.devices if d.type == device_mode]
        if devs:
            for d in prefs.devices:
                d.use = (d.type == device_mode)
            scene.cycles.device = 'GPU'
            return device_mode
    except Exception:
        pass
    scene.cycles.device = 'CPU'
    return 'CPU'


def _build_ao_proxy_mesh(name: str, objects: list, target_mat, bake_img):
    import bpy
    import bmesh

    bm_proxy = bmesh.new()
    uv_dst = bm_proxy.loops.layers.uv.new("UVMap")
    depsgraph = bpy.context.evaluated_depsgraph_get()

    for obj in objects:
        if obj is None or obj.type != 'MESH' or len(obj.data.polygons) == 0:
            continue
        mat_indices = {i for i, m in enumerate(obj.data.materials) if m == target_mat}
        if not mat_indices:
            continue
        eval_obj = obj.evaluated_get(depsgraph)
        bm_src = bmesh.new()
        bm_src.from_mesh(eval_obj.data)
        bmesh.ops.transform(bm_src, matrix=obj.matrix_world, verts=bm_src.verts)
        uv_src = bm_src.loops.layers.uv.get("UVMap")
        vmap = {}
        for f in bm_src.faces:
            if f.material_index not in mat_indices:
                continue
            f_verts = []
            for v in f.verts:
                nv = vmap.get(v)
                if nv is None:
                    nv = bm_proxy.verts.new(v.co)
                    vmap[v] = nv
                f_verts.append(nv)
            try:
                nf = bm_proxy.faces.new(f_verts)
                if uv_src is not None:
                    for lp_d, lp_s in zip(nf.loops, f.loops):
                        lp_d[uv_dst].uv = lp_s[uv_src].uv
            except ValueError:
                pass
        bm_src.free()

    bm_proxy.normal_update()
    proxy_mesh = bpy.data.meshes.new(f"__tmp_mesh_{name}")
    bm_proxy.to_mesh(proxy_mesh)
    bm_proxy.free()

    bake_mat = bpy.data.materials.new(f"__tmp_mat_{name}")
    bake_mat.use_nodes = True
    nt = bake_mat.node_tree
    tn = nt.nodes.new("ShaderNodeTexImage")
    tn.image = bake_img
    tn.select = True
    nt.nodes.active = tn
    proxy_mesh.materials.append(bake_mat)

    proxy_obj = bpy.data.objects.new(f"__tmp_obj_{name}", proxy_mesh)
    bpy.context.collection.objects.link(proxy_obj)
    return proxy_obj, bake_mat


def bake_ao_image(
    name: str,
    width: int,
    height: int,
    objects: list,
    target_mat,
    margin_px: int = 8,
    samples: int = 24,
    distance: float = 0.85,
    require_non_overlapping: bool = True,
) -> np.ndarray | None:
    """Safely bakes Cycles AO for `objects` matching `target_mat` via a single-pass proxy mesh."""
    import bpy

    valid_objs = [o for o in objects if o is not None and o.type == 'MESH' and len(o.data.polygons) > 0]
    if not valid_objs:
        return None

    if require_non_overlapping:
        safe_objs = []
        for o in valid_objs:
            ok, ratio, reason = check_uv_non_overlapping(o, target_mat=target_mat)
            if ok:
                safe_objs.append(o)
            else:
                print(f"[heli_weathered_tex] Skipping AO bake on {o.name} ({reason})")
        valid_objs = safe_objs
        if not valid_objs:
            return None

    img_name = f"__tmp_ao_{name}"
    old = bpy.data.images.get(img_name)
    if old is not None:
        bpy.data.images.remove(old)
    ao_img = bpy.data.images.new(img_name, width=width, height=height, alpha=False, float_buffer=False)
    ao_img.colorspace_settings.name = 'Non-Color'

    proxy_obj, bake_mat = _build_ao_proxy_mesh(name, valid_objs, target_mat, ao_img)
    if len(proxy_obj.data.polygons) == 0:
        bpy.data.objects.remove(proxy_obj, do_unlink=True)
        bpy.data.materials.remove(bake_mat)
        bpy.data.images.remove(ao_img)
        return None

    prev_hide = {}
    for o in valid_objs:
        prev_hide[o.name] = o.hide_render
        o.hide_render = True
    glass_hidden = []
    saved_occ_mats = []
    occ_clay = bpy.data.materials.new(f"__tmp_occ_{name}")
    occ_clay.use_nodes = True
    for o in bpy.data.objects:
        if o.type == 'MESH' and o != proxy_obj and not o.hide_render:
            ln = o.name.lower()
            if ("glass" in ln or "combiner" in ln or "visor" in ln) and ("frame" not in ln):
                o.hide_render = True
                glass_hidden.append(o)
            else:
                old_mats = list(o.data.materials)
                if old_mats:
                    saved_occ_mats.append((o, old_mats))
                    for si in range(len(old_mats)):
                        o.data.materials[si] = occ_clay

    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='DESELECT')
    proxy_obj.hide_render = False
    proxy_obj.select_set(True)
    bpy.context.view_layer.objects.active = proxy_obj

    ao_arr = None
    for mode in ('OPTIX', 'CUDA', 'CPU'):
        used = _set_cycles_device(mode, samples=samples, distance=distance)
        ao_img.pixels.foreach_set(np.zeros(width * height * 4, dtype=np.float32))
        try:
            bpy.ops.object.bake(
                type='AO',
                margin=margin_px,
                use_clear=True,
                use_selected_to_active=False,
            )
            buf = np.empty(width * height * 4, dtype=np.float32)
            ao_img.pixels.foreach_get(buf)
            rgba = buf.reshape((height, width, 4))
            cand = np.flipud(rgba[:, :, 0]).copy()
            if float(cand.max()) > 0.35 and float(cand.mean()) > 0.02:
                ao_arr = cand
                print(f"[heli_weathered_tex] Baked {name} AO ({width}x{height}) on {used} (min={cand.min():.2f}, mean={cand.mean():.2f}, max={cand.max():.2f})")
                break
        except Exception as ex:
            print(f"[heli_weathered_tex] {used} bake attempt failed for {name}: {ex}")

    for o, old_mats in saved_occ_mats:
        for si, m in enumerate(old_mats):
            o.data.materials[si] = m
    bpy.data.materials.remove(occ_clay)
    for o in valid_objs:
        o.hide_render = prev_hide[o.name]
    for o in glass_hidden:
        o.hide_render = False

    proxy_obj.select_set(False)
    pmesh = proxy_obj.data
    bpy.data.objects.remove(proxy_obj, do_unlink=True)
    bpy.data.meshes.remove(pmesh)
    bpy.data.materials.remove(bake_mat)
    bpy.data.images.remove(ao_img)
    return ao_arr


def composite_ao_into_maps(
    alb_path: str,
    orm_path: str,
    ao_arr: np.ndarray,
    crevice_strength: float = 0.35,
) -> None:
    """Composites baked AO array into ORM R-channel and subtly into Albedo crevices."""
    import bpy

    def _load_png_np(p: str, colorspace: str) -> np.ndarray:
        im = bpy.data.images.load(os.path.abspath(p), check_existing=False)
        im.colorspace_settings.name = colorspace
        w, h = im.size[0], im.size[1]
        buf = np.empty(w * h * 4, dtype=np.float32)
        im.pixels.foreach_get(buf)
        bpy.data.images.remove(im)
        return np.flipud(buf.reshape((h, w, 4))).copy()

    def _resize_bilinear(arr2d: np.ndarray, th: int, tw: int) -> np.ndarray:
        sh, sw = arr2d.shape
        if (sh, sw) == (th, tw):
            return arr2d
        yi = np.linspace(0, sh - 1, th)
        xi = np.linspace(0, sw - 1, tw)
        y0 = np.floor(yi).astype(np.int32)
        x0 = np.floor(xi).astype(np.int32)
        y1 = np.minimum(y0 + 1, sh - 1)
        x1 = np.minimum(x0 + 1, sw - 1)
        fy = (yi - y0)[:, None]
        fx = (xi - x0)[None, :]
        v00 = arr2d[y0[:, None], x0[None, :]]
        v10 = arr2d[y0[:, None], x1[None, :]]
        v01 = arr2d[y1[:, None], x0[None, :]]
        v11 = arr2d[y1[:, None], x1[None, :]]
        return (v00 * (1 - fx) + v10 * fx) * (1 - fy) + (v01 * (1 - fx) + v11 * fx) * fy

    unbaked = ao_arr < 0.01
    ao_clean = np.where(unbaked, 1.0, np.clip(np.power(np.clip(ao_arr, 0.0, 1.0), 1.10), 0.22, 1.0))

    orm = _load_png_np(orm_path, 'Non-Color')
    ao_orm = _resize_bilinear(ao_clean, orm.shape[0], orm.shape[1])
    orm[:, :, 0] = np.clip(orm[:, :, 0] * ao_orm, 0.0, 1.0)
    write_png(orm_path, orm)

    alb = _load_png_np(alb_path, 'sRGB')
    ao_alb = _resize_bilinear(ao_clean, alb.shape[0], alb.shape[1])
    crev = (1.0 - crevice_strength) + crevice_strength * ao_alb
    alb[:, :, :3] = np.clip(alb[:, :, :3] * crev[:, :, None], 0.0, 1.0)
    write_png(alb_path, alb)


def run_safe_ao_bake(jobs: list[dict], samples: int = 24, distance: float = 0.85) -> None:
    """Runs a list of AO bake jobs and reloads Blender image datablocks.

    Each job dict accepts:
      name, objects, material, alb_path, orm_path,
      width (opt=1024), height (opt=512), margin_px (opt=8),
      crevice_strength (opt=0.35), require_non_overlapping (opt=True)
    """
    import bpy

    for job in jobs:
        ao = bake_ao_image(
            name=job["name"],
            width=int(job.get("width", 1024)),
            height=int(job.get("height", 512)),
            objects=job["objects"],
            target_mat=job["material"],
            margin_px=int(job.get("margin_px", 8)),
            samples=samples,
            distance=distance,
            require_non_overlapping=bool(job.get("require_non_overlapping", True)),
        )
        if ao is not None:
            composite_ao_into_maps(
                alb_path=job["alb_path"],
                orm_path=job["orm_path"],
                ao_arr=ao,
                crevice_strength=float(job.get("crevice_strength", 0.35)),
            )

    for img in bpy.data.images:
        if img.filepath:
            try:
                img.reload()
            except Exception:
                pass
