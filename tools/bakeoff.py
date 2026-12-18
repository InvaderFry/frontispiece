"""Phase 0 dithering bake-off: each sample image rendered with each method.

Cards are 480x800: art region on top, caption band naming the method so the
same artwork can be compared across methods on the device.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from tools.render import bmp_encoder as enc
from tools.render.dither import METHODS, dither
from tools.render.frame import crop_fill, fit_inside, is_wide, trim_paper

SAMPLES = Path(__file__).resolve().parent.parent / "samples" / "bakeoff"
CAPTION = 56          # portrait caption band
WIDE_CAPTION = 120    # larger caption area for wide works


def ascii_text(text: str) -> str:
    """The Phase 0 cards use Pillow's built-in font, which is ASCII-only."""
    import unicodedata
    text = text.replace("—", "-").replace("–", "-").replace("’", "'").replace("“", '"').replace("”", '"')
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()


def _caption(d: ImageDraw.ImageDraw, top: int, n: int, method: str, s: dict) -> None:
    d.rectangle([0, top, enc.WIDTH, enc.HEIGHT], fill=255)
    d.rectangle([0, top, enc.WIDTH, top + 1], fill=0)
    title = ascii_text(s["title"])
    title = title if len(title) <= 44 else title[:41] + "..."
    d.text((16, top + 8), f"{n:02d} · {method.upper()}", fill=0, font_size=18)
    d.text((16, top + 30), ascii_text(f"{title} - {s['artist']}, {s['date']}")[:58], fill=0, font_size=16)


def card(n: int, s: dict, method: str) -> bytes:
    src = trim_paper(Image.open(SAMPLES / s["file"]))
    wide = is_wide(src)
    band = WIDE_CAPTION if wide else CAPTION
    region = (enc.WIDTH, enc.HEIGHT - band)
    art = fit_inside(src, region) if wide else crop_fill(src, region)
    art_idx, depth = dither(art, method)
    levels = np.array(enc.PALETTES[depth], dtype=np.uint8)
    full = Image.new("L", (enc.WIDTH, enc.HEIGHT), 255)
    full.paste(Image.fromarray(levels[art_idx]), (0, 0))
    d = ImageDraw.Draw(full)
    _caption(d, region[1], n, method, s)
    # Caption is pure black/white, so a plain snap keeps the art's dither intact.
    return enc.encode_image(full, depth)


def cards():
    samples = json.loads((SAMPLES / "samples.json").read_text())
    for n, s in enumerate(samples, 1):
        for method in METHODS:
            yield n, method, card(n, s, method)
