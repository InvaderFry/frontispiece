"""Write Phase 0 test cards: python -m tools.phase0_samples [out_dir]

fp-001: four gray bars (checks the 4-gray palette renders correctly)
fp-002: horizontal gradient, Atkinson-dithered
fp-003: orientation card (top/bottom/left labels, 2 px border)
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from tools.render import bmp_encoder as enc
from tools.render.dither import dither

W, H = enc.WIDTH, enc.HEIGHT


def bars():
    img = np.zeros((H, W), dtype=np.uint8)
    for i, g in enumerate(enc.PALETTES[2]):
        img[i * H // 4:(i + 1) * H // 4] = g
    return img


def gradient():
    return np.tile(np.linspace(0, 255, W), (H, 1)).astype(np.uint8)


def orientation():
    img = Image.new("L", (W, H), 255)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W - 1, H - 1], outline=0, width=2)
    d.text((W // 2 - 20, 20), "TOP", fill=0, font_size=32)
    d.text((W // 2 - 50, H - 60), "BOTTOM", fill=0, font_size=32)
    d.text((16, H // 2), "LEFT", fill=0, font_size=32)
    return img


def main(out_dir="out/phase0"):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    cards = [enc.encode_image(bars(), 2),
             enc.encode_indices(dither(gradient(), "atkinson")[0], 2),
             enc.encode_image(orientation(), 2)]
    for n, data in enumerate(cards, 1):
        enc.validate(data, 2)
        (out / f"fp-{n:03d}.bmp").write_bytes(data)
    print(f"wrote {len(cards)} cards to {out}/")


if __name__ == "__main__":
    main(*sys.argv[1:])
