"""Fit artwork into a card's art region (spec: Art pipeline → Frame, Card design → Art cards).

Regions, with the caption band on:
  portrait  480×744 (card is 480×800 with a 56 px caption band)
  wide      800×424, composed landscape and rotated 90° into the card

Each work goes to whichever region it fills better. If cropping to that region
keeps at least CROP_MIN_FILL of the image, it is cropped, with the window slid
toward the detailed part of the image; otherwise it is fitted whole on white
paper, so the subject is never cut.
"""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageFilter, ImageOps

CAPTION_H = 56
PORTRAIT = (480, 800 - CAPTION_H)
WIDE = (800, 480 - CAPTION_H)
PORTRAIT_FULL = (480, 800)
WIDE_FULL = (800, 480)
CROP_MIN_FILL = 0.86
FIT_PAD = 16


def regions(captions: bool) -> dict[str, tuple[int, int]]:
    return {"portrait": PORTRAIT if captions else PORTRAIT_FULL,
            "wide": WIDE if captions else WIDE_FULL}


def fill(aspect: float, region: tuple[int, int]) -> float:
    """Fraction of the image kept by a crop (or of the region used by a fit)."""
    r = region[0] / region[1]
    return min(aspect / r, r / aspect)


def choose_layout(size: tuple[int, int], captions: bool = True, allow_wide: bool = True) -> tuple[str, str]:
    """Return (layout, mode): layout 'portrait' or 'wide', mode 'crop' or 'fit'."""
    aspect = size[0] / size[1]
    regs = regions(captions)
    options = ["portrait", "wide"] if allow_wide else ["portrait"]
    layout = max(options, key=lambda k: fill(aspect, regs[k]))
    mode = "crop" if fill(aspect, regs[layout]) >= CROP_MIN_FILL else "fit"
    return layout, mode


def detail_crop_box(img: Image.Image, region: tuple[int, int], center_weight: float = 0.6) -> tuple[int, int, int, int]:
    """Crop box with the region's aspect, slid along the long axis toward detail.

    Detail is edge energy on a small copy; the score mixes it with a preference
    for the center, so plain images still get a centered crop.
    """
    w, h = img.size
    r = region[0] / region[1]
    if w / h > r:  # too wide: choose x
        cw, ch = round(h * r), h
    else:
        cw, ch = w, round(w / r)
    small_w = 200
    scale = small_w / w
    small = img.convert("L").resize((small_w, max(1, round(h * scale))), Image.BILINEAR)
    edges = np.asarray(small.filter(ImageFilter.FIND_EDGES), dtype=np.float64)
    axis_profile = edges.sum(axis=0) if cw < w else edges.sum(axis=1)
    span = w - cw if cw < w else h - ch
    if span <= 0:
        return (0, 0, w, h)
    n = len(axis_profile)
    win = max(1, round((cw if cw < w else ch) * scale))
    csum = np.concatenate([[0], np.cumsum(axis_profile)])
    starts = np.arange(0, max(1, n - win + 1))
    energy = csum[starts + win] - csum[starts]
    energy = energy / (energy.max() or 1)
    center = 1 - np.abs(starts - (n - win) / 2) / max(1, (n - win) / 2)
    best = starts[np.argmax((1 - center_weight) * energy + center_weight * center)]
    offset = min(span, round(best / scale))
    return (offset, 0, offset + cw, h) if cw < w else (0, offset, w, offset + ch)


def frame(img: Image.Image, layout: str, mode: str, captions: bool = True,
          box: tuple[int, int, int, int] | None = None) -> tuple[Image.Image, tuple[int, int, int, int]]:
    """Grayscale art sized to the region, plus the crop box used (source pixels)."""
    region = regions(captions)[layout]
    gray = img.convert("L")
    if mode == "crop":
        box = box or detail_crop_box(gray, region)
        return gray.crop(box).resize(region, Image.LANCZOS), box
    box = box or (0, 0, gray.width, gray.height)
    art = ImageOps.contain(gray.crop(box), (region[0] - 2 * FIT_PAD, region[1] - 2 * FIT_PAD), Image.LANCZOS)
    canvas = Image.new("L", region, 255)
    canvas.paste(art, ((region[0] - art.width) // 2, (region[1] - art.height) // 2))
    return canvas, box


def tone(img: Image.Image, cutoff: float = 0.5) -> Image.Image:
    """Stretch contrast before dithering, so pale prints keep their lines."""
    return ImageOps.autocontrast(img.convert("L"), cutoff=cutoff)


def trim_paper(img: Image.Image, tolerance: int = 28, pad: float = 0.02) -> tuple[int, int, int, int]:
    """Box around the content of a print or drawing, without the blank paper.

    The paper tone is the median of the outer 2% border; anything differing by
    more than `tolerance` counts as content. A light 2% pad is kept around the
    content. Returns the full image box if the content box is tiny.
    """
    g = np.asarray(img.convert("L"), dtype=np.int16)
    h, w = g.shape
    full = (0, 0, w, h)
    b = max(2, int(min(h, w) * 0.02))
    border = np.concatenate([g[:b].ravel(), g[-b:].ravel(), g[:, :b].ravel(), g[:, -b:].ravel()])
    paper = int(np.median(border))
    mask = np.abs(g - paper) > tolerance
    rows = np.where(mask.mean(axis=1) > 0.01)[0]  # ignore specks
    cols = np.where(mask.mean(axis=0) > 0.01)[0]
    if rows.size == 0 or cols.size == 0:
        return full
    y0, y1, x0, x1 = rows[0], rows[-1] + 1, cols[0], cols[-1] + 1
    if (y1 - y0) * (x1 - x0) < 0.1 * h * w:
        return full
    py, px = int(h * pad), int(w * pad)
    return (int(max(0, x0 - px)), int(max(0, y0 - py)), int(min(w, x1 + px)), int(min(h, y1 + py)))
