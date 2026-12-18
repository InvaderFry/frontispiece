"""Grayscale-to-palette dithering.

Methods: none, atkinson, floyd-steinberg (4 grays; the Phase 0 bake-off picked
floyd-steinberg) and mono (1-bit Atkinson, kept for the later 1-bit option).
Each returns palette indices ready for bmp_encoder.encode_indices.
"""
from __future__ import annotations

import numpy as np
from PIL import Image

from .bmp_encoder import PALETTES

# (dy, dx, weight)
_KERNELS = {
    "atkinson": [(0, 1, 1 / 8), (0, 2, 1 / 8), (1, -1, 1 / 8), (1, 0, 1 / 8),
                 (1, 1, 1 / 8), (2, 0, 1 / 8)],
    "floyd-steinberg": [(0, 1, 7 / 16), (1, -1, 3 / 16), (1, 0, 5 / 16), (1, 1, 1 / 16)],
}

METHODS = ("none", "atkinson", "floyd-steinberg", "mono")


def _error_diffuse(gray: np.ndarray, levels: np.ndarray, kernel) -> np.ndarray:
    h, w = gray.shape
    buf = gray.astype(np.float32).copy()
    out = np.zeros((h, w), dtype=np.uint8)
    for y in range(h):
        row = buf[y]
        for x in range(w):
            old = row[x]
            idx = int(np.abs(levels - old).argmin())
            out[y, x] = idx
            err = old - levels[idx]
            if err:
                for dy, dx, wt in kernel:
                    yy, xx = y + dy, x + dx
                    if yy < h and 0 <= xx < w:
                        buf[yy, xx] += err * wt
    return out


def dither(img: Image.Image | np.ndarray, method: str = "atkinson") -> tuple[np.ndarray, int]:
    """Return (indices, bit_depth) for the chosen method."""
    if method not in METHODS:
        raise ValueError(f"unknown dither method {method!r}; choose from {METHODS}")
    gray = np.asarray(img.convert("L") if isinstance(img, Image.Image) else img)
    bit_depth = 1 if method == "mono" else 2
    levels = np.array(PALETTES[bit_depth], dtype=np.float32)
    if method == "none":
        return np.abs(gray[..., None].astype(np.float32) - levels).argmin(-1).astype(np.uint8), 2
    kernel = _KERNELS["atkinson" if method == "mono" else method]
    return _error_diffuse(gray, levels, kernel), bit_depth
