"""Committed fonts (fonts/, SIL OFL) and text helpers for the card renderer."""
from __future__ import annotations

import re
import unicodedata
from functools import lru_cache
from pathlib import Path

from PIL import ImageDraw, ImageFont

FONT_DIR = Path(__file__).resolve().parent.parent.parent / "fonts"

FACES = {
    "display": "EBGaramond-Regular.ttf",
    "display-medium": "EBGaramond-Medium.ttf",
    "display-bold": "EBGaramond-SemiBold.ttf",
    "display-italic": "EBGaramond-Italic.ttf",
    "body": "Literata-Regular.ttf",
    "body-italic": "Literata-Italic.ttf",
    "label": "Literata-Medium.ttf",
    "label-bold": "Literata-SemiBold.ttf",
    "label-italic": "Literata-MediumItalic.ttf",
}


@lru_cache(maxsize=None)
def font(face: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_DIR / FACES[face]), size)


@lru_cache(maxsize=None)
def _cmap(face: str) -> frozenset[int]:
    from fontTools.ttLib import TTFont
    return frozenset(TTFont(FONT_DIR / FACES[face]).getBestCmap())


def supported(text: str, face: str) -> str:
    """Drop characters the face can't draw (accents are kept if the base letter exists)."""
    cmap = _cmap(face)
    out = []
    for ch in text:
        if ord(ch) in cmap or ch in "\n ":
            out.append(ch)
            continue
        base = unicodedata.normalize("NFKD", ch)[:1]
        if base and ord(base) in cmap:
            out.append(base)
    return "".join(out)


def smarten(text: str) -> str:
    """Curly quotes and apostrophes for straight ones."""
    text = re.sub(r'(^|[\s(\[—–-])"', r"\1“", text)
    text = text.replace('"', "”")
    text = re.sub(r"(^|[\s(\[—–-])'", r"\1‘", text)
    return text.replace("'", "’")


def width(text: str, f: ImageFont.FreeTypeFont, tracking: float = 0) -> float:
    return f.getlength(text) + tracking * max(0, len(text) - 1)


def draw_tracked(d: ImageDraw.ImageDraw, xy: tuple[float, float], text: str,
                 f: ImageFont.FreeTypeFont, fill: int, tracking: float = 0, anchor: str = "ls") -> float:
    """Draw letter-spaced text (for small caps labels). Returns the drawn width.

    anchor: 'ls' left baseline, 'rs' right baseline, 'ms' centered baseline.
    """
    w = width(text, f, tracking)
    x, y = xy
    if anchor[0] == "r":
        x -= w
    elif anchor[0] == "m":
        x -= w / 2
    if not tracking:
        d.text((x, y), text, font=f, fill=fill, anchor="ls")
        return w
    for ch in text:
        d.text((x, y), ch, font=f, fill=fill, anchor="ls")
        x += f.getlength(ch) + tracking
    return w


def wrap(text: str, f: ImageFont.FreeTypeFont, max_w: float) -> list[str] | None:
    """Greedy word wrap; explicit newlines start new lines. None if a word can't fit."""
    lines: list[str] = []
    for para in text.split("\n"):
        line = ""
        for word in para.split():
            trial = f"{line} {word}" if line else word
            if f.getlength(trial) <= max_w:
                line = trial
            elif not line or f.getlength(word) > max_w:
                return None
            else:
                lines.append(line)
                line = word
        lines.append(line)
    return lines


def fit(text: str, face: str, sizes, max_w: float, max_h: float, leading: float = 1.25):
    """Largest size from `sizes` (descending) whose wrapped text fits the box.

    Returns (font, lines, line_height) or None when even the smallest size fails.
    """
    text = supported(smarten(text), face)
    for size in sizes:
        f = font(face, size)
        lines = wrap(text, f, max_w)
        if lines is None:
            continue
        lh = round(size * leading)
        if lh * len(lines) <= max_h:
            return f, lines, lh
    return None


def ellipsize(text: str, f: ImageFont.FreeTypeFont, max_w: float) -> str:
    if f.getlength(text) <= max_w:
        return text
    while text and f.getlength(text + "…") > max_w:
        text = text[:-1]
    return text.rstrip(" ,;:·–—") + "…"
