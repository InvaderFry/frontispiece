"""Fit artwork into a card region (spec: Card design → Art cards).

Portrait-ish works are center-cropped to fill the region; wide works (aspect
wider than WIDE_ASPECT) are fitted inside side margins on a white field.
A saliency crop replaces the center crop in Phase 2.
"""
from __future__ import annotations

from PIL import Image, ImageOps

WIDE_ASPECT = 0.9  # width / height above this counts as wide
MARGIN = 32


def is_wide(img: Image.Image) -> bool:
    return img.width / img.height > WIDE_ASPECT


def crop_fill(img: Image.Image, size: tuple[int, int]) -> Image.Image:
    return ImageOps.fit(img.convert("L"), size, Image.LANCZOS, centering=(0.5, 0.5))


def fit_inside(img: Image.Image, size: tuple[int, int], bg: int = 255) -> Image.Image:
    w, h = size
    inner = (w - 2 * MARGIN, h - 2 * MARGIN)
    art = ImageOps.contain(img.convert("L"), inner, Image.LANCZOS)
    canvas = Image.new("L", size, bg)
    canvas.paste(art, ((w - art.width) // 2, (h - art.height) // 2))
    return canvas


def trim_paper(img: Image.Image, tolerance: int = 28, pad: float = 0.02) -> Image.Image:
    """Crop the blank paper around a print or drawing.

    The paper tone is the median of the outer 2% border; anything differing by
    more than `tolerance` counts as content. A light 2% pad is kept around the
    content. Returns the image unchanged if the content box is tiny.
    """
    import numpy as np

    g = np.asarray(img.convert("L"), dtype=np.int16)
    h, w = g.shape
    b = max(2, int(min(h, w) * 0.02))
    border = np.concatenate([g[:b].ravel(), g[-b:].ravel(), g[:, :b].ravel(), g[:, -b:].ravel()])
    paper = int(np.median(border))
    mask = np.abs(g - paper) > tolerance
    # Ignore specks: a row/column needs at least 1% content pixels.
    rows = np.where(mask.mean(axis=1) > 0.01)[0]
    cols = np.where(mask.mean(axis=0) > 0.01)[0]
    if rows.size == 0 or cols.size == 0:
        return img
    y0, y1, x0, x1 = rows[0], rows[-1] + 1, cols[0], cols[-1] + 1
    if (y1 - y0) * (x1 - x0) < 0.1 * h * w:
        return img
    py, px = int(h * pad), int(w * pad)
    return img.crop((max(0, x0 - px), max(0, y0 - py), min(w, x1 + px), min(h, y1 + py)))
