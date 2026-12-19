"""Card renderer (spec: Card design and rendering).

Every card is drawn at 480×800 in grayscale, then snapped to the 4-gray
palette by the BMP encoder. Art regions arrive pre-dithered from the pool
(exact palette grays); text is antialiased and snaps to the nearest gray.

    render(card, ctx) -> PIL image, mode L, 480×800

`card` is {"type": ..., "item": record}; `ctx` is a Context for the pack.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from PIL import Image, ImageDraw

from . import fonts as F
from .frame import CAPTION_H

W, H = 480, 800
M = 32  # outer margin
TEXT_W = W - 2 * M
FOOTER_BASE = H - 30  # footer baseline
FOOTER_RULE = H - 58
HEADER_BASE = 58
RENDERER_VERSION = "1.1"  # 1.1: BCE years print as "44 BC" (history and quote cards)
MONTHS = ["JANUARY", "FEBRUARY", "MARCH", "APRIL", "MAY", "JUNE", "JULY", "AUGUST",
          "SEPTEMBER", "OCTOBER", "NOVEMBER", "DECEMBER"]
POOL_ART = Path(__file__).resolve().parent.parent.parent / "pool" / "art"


@dataclass(frozen=True)
class Context:
    start: date
    end: date
    slot: int
    theme: str = "light"  # display theme
    pack_theme: str | None = None  # e.g. "winter"
    built: date | None = None
    next_due: date | None = None
    wide_rotation: str = "ccw"
    wide_layout: str = "rotate"
    captions: bool = True
    art_dir: Path = POOL_ART

    @property
    def fg(self) -> int:
        return 0 if self.theme == "light" else 255

    @property
    def bg(self) -> int:
        return 255 if self.theme == "light" else 0


def short_range(a: date, b: date) -> str:
    """DEC 20–26, or DEC 27–JAN 2 across months."""
    if a.month == b.month:
        return f"{MONTHS[a.month - 1][:3]} {a.day}–{b.day}"
    return f"{MONTHS[a.month - 1][:3]} {a.day}–{MONTHS[b.month - 1][:3]} {b.day}"


def long_range(a: date, b: date) -> str:
    am, bm = MONTHS[a.month - 1].title(), MONTHS[b.month - 1].title()
    if a.year != b.year:
        return f"{am} {a.day}, {a.year} – {bm} {b.day}, {b.year}"
    if a.month == b.month:
        return f"{am} {a.day}–{b.day}, {a.year}"
    return f"{am} {a.day} – {bm} {b.day}, {a.year}"


def theme_name(slug: str | None) -> str | None:
    return slug.replace("-", " ").title() if slug else None


def canvas(ctx: Context) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("L", (W, H), ctx.bg)
    return img, ImageDraw.Draw(img)


def header(d: ImageDraw.ImageDraw, ctx: Context, left: str, right: str = "") -> None:
    f = F.font("label", 17)
    F.draw_tracked(d, (M, HEADER_BASE), left, f, ctx.fg, tracking=2.2)
    if right:
        F.draw_tracked(d, (W - M, HEADER_BASE), right, f, ctx.fg, tracking=2.2, anchor="rs")
    d.rectangle([M, HEADER_BASE + 14, W - M, HEADER_BASE + 15], fill=ctx.fg)


def footer(d: ImageDraw.ImageDraw, ctx: Context) -> None:
    d.rectangle([M, FOOTER_RULE, W - M, FOOTER_RULE + 1], fill=ctx.fg)
    mark = F.font("display", 24)
    d.text((M, FOOTER_BASE + 2), "❧", font=mark, fill=ctx.fg, anchor="ls")
    F.draw_tracked(d, (M + 30, FOOTER_BASE), "FRONTISPIECE", F.font("label", 15), ctx.fg, tracking=2)
    F.draw_tracked(d, (W - M, FOOTER_BASE), f"{short_range(ctx.start, ctx.end)} · {ctx.slot}",
                   F.font("label", 16), ctx.fg, tracking=1.2, anchor="rs")


def draw_lines(d, x, y, lines, f, lh, fill, align="left", max_w=TEXT_W) -> float:
    """Draw lines with top at y (first baseline at y + ascent). Returns y after the block."""
    asc = f.getmetrics()[0]
    for i, line in enumerate(lines):
        bx = x
        if align == "center":
            bx = x + (max_w - f.getlength(line)) / 2
        d.text((bx, y + asc + i * lh), line, font=f, fill=fill, anchor="ls")
    return y + lh * len(lines)


class DoesNotFit(ValueError):
    """The item's text doesn't fit at the minimum size; the builder picks another."""


def need(result):
    if result is None:
        raise DoesNotFit
    return result


# ---------------------------------------------------------------- art

def caption_title(title: str) -> str:
    t = re.sub(r"\s*\([^)]*\)", "", title)
    t = re.split(r",? from (?:the )?(?:series|album|book)\b|, also known as\b", t, maxsplit=1)[0]
    return t.strip(" ,.;\"") or title


def caption_band(rec: dict, ctx: Context, size: tuple[int, int]) -> Image.Image:
    """The thin band under the art: italic title and number, then artist · date · museum."""
    bw, bh = size
    band = Image.new("L", size, ctx.bg)
    d = ImageDraw.Draw(band)
    pad = 16
    ref = f"{short_range(ctx.start, ctx.end)} · {ctx.slot}"
    f_ref = F.font("label", 15)
    ref_w = F.width(ref, f_ref, 1.2)
    F.draw_tracked(d, (bw - pad, 24), ref, f_ref, ctx.fg, tracking=1.2, anchor="rs")
    f_title = F.font("label-italic", 17)
    title = F.ellipsize(F.supported(caption_title(rec["title"]), "label-italic"), f_title, bw - 2 * pad - ref_w - 14)
    d.text((pad, 24), title, font=f_title, fill=ctx.fg, anchor="ls")
    f_meta = F.font("label", 15)
    meta = " · ".join(x for x in (rec.get("artist"), rec.get("date"), rec.get("museum")) if x)
    d.text((pad, 46), F.ellipsize(F.supported(meta, "label"), f_meta, bw - 2 * pad), font=f_meta,
           fill=ctx.fg, anchor="ls")
    return band


def art_card(rec: dict, ctx: Context) -> Image.Image:
    art = Image.open(ctx.art_dir / f"{rec['id']}.png").convert("L")
    if rec["layout"] == "wide" and ctx.wide_layout == "fit":
        # Upright with margins: the landscape region scaled to the text width.
        img = Image.new("L", (W, H), ctx.bg)
        small = art.resize((TEXT_W, round(art.height * TEXT_W / art.width)), Image.NEAREST)
        top = (H - CAPTION_H - small.height) // 2
        img.paste(small, (M, top))
        if ctx.captions:
            img.paste(caption_band(rec, ctx, (W, CAPTION_H)), (0, H - CAPTION_H))
        return img
    if rec["layout"] == "wide":
        land = Image.new("L", (H, W), ctx.bg)  # 800×480 landscape
        land.paste(art, (0, 0))
        if ctx.captions:
            land.paste(caption_band(rec, ctx, (H, CAPTION_H)), (0, W - CAPTION_H))
        # ccw: the art's top edge sits on the screen's left
        return land.rotate(90 if ctx.wide_rotation == "ccw" else -90, expand=True)
    img = Image.new("L", (W, H), ctx.bg)
    img.paste(art, (0, 0))
    if ctx.captions:
        img.paste(caption_band(rec, ctx, (W, CAPTION_H)), (0, H - CAPTION_H))
    return img


# ---------------------------------------------------------------- quote

def quote_card(rec: dict, ctx: Context) -> Image.Image:
    img, d = canvas(ctx)
    header(d, ctx, "QUOTATION")
    top, bottom = HEADER_BASE + 60, FOOTER_RULE - 40
    attrib_h = 76
    body = need(F.fit(rec["text"], "display", range(44, 27, -2), TEXT_W, bottom - top - attrib_h, 1.22))
    f, lines, lh = body
    block_h = lh * len(lines) + attrib_h
    y = top + max(0, (bottom - top - block_h) * 0.42)
    d.text((M - 4, y + 8), "“", font=F.font("display", 96), fill=ctx.fg, anchor="ls")
    y = draw_lines(d, M, y + 18, lines, f, lh, ctx.fg)
    y += 22
    d.rectangle([M, y, M + 40, y + 1], fill=ctx.fg)
    who = F.supported(rec["author"], "label")
    d.text((M, y + 34), F.ellipsize(who, F.font("label", 20), TEXT_W), font=F.font("label", 20), fill=ctx.fg, anchor="ls")
    work = F.supported(f"{rec['work']}, {year_label(rec['year'])}", "body-italic")
    d.text((M, y + 60), F.ellipsize(work, F.font("body-italic", 18), TEXT_W), font=F.font("body-italic", 18),
           fill=ctx.fg, anchor="ls")
    footer(d, ctx)
    return img


# ---------------------------------------------------------------- word

def word_card(rec: dict, ctx: Context, etymology: bool = True) -> Image.Image:
    """Word, pronunciation and part of speech, then definition, example and origin,
    as one block placed a little above the middle of the card."""
    img, d = canvas(ctx)
    header(d, ctx, "A GOOD WORD")
    top, bottom = HEADER_BASE + 40, FOOTER_RULE - 28
    f, lines, _ = need(F.fit(rec["word"], "display-medium", range(68, 39, -4), TEXT_W, 90, 1.0))
    asc = f.getmetrics()[0]
    head_h = asc + 22 + 50 + 26
    ety = rec.get("etymology") if etymology else None
    ety_fit = F.fit(ety, "body", (18, 17, 16), TEXT_W, 96, 1.3) if ety else None
    ety_h = (26 + 24 + ety_fit[2] * len(ety_fit[1])) if ety_fit else 0
    space = bottom - top - head_h - ety_h
    df = need(F.fit(rec["definition"], "body", (26, 25, 24, 23, 22), TEXT_W, space * 0.5, 1.32))
    def_h = df[2] * len(df[1]) + 22
    ex = need(F.fit(f"“{rec['example']}”", "body-italic", (22, 21, 20), TEXT_W, space - def_h, 1.34))
    total = head_h + def_h + ex[2] * len(ex[1]) + ety_h
    y = top + max(0, (bottom - top - total) * 0.4)

    d.text((M, y + asc), lines[0], font=f, fill=ctx.fg, anchor="ls")
    y += asc + 22
    pf = F.font("body-italic", 22)
    d.text((M, y + 18), F.supported(rec["pronunciation"], "body-italic"), font=pf, fill=ctx.fg, anchor="ls")
    F.draw_tracked(d, (W - M, y + 18), rec["pos"].upper(), F.font("label", 15), ctx.fg, tracking=2, anchor="rs")
    y += 50
    d.rectangle([M, y, W - M, y + 1], fill=ctx.fg)
    y += 26
    y = draw_lines(d, M, y, df[1], df[0], df[2], ctx.fg) + 22
    y = draw_lines(d, M, y, ex[1], ex[0], ex[2], ctx.fg)
    if ety_fit:
        y += 26
        F.draw_tracked(d, (M, y + 14), "ORIGIN", F.font("label", 14), ctx.fg, tracking=2)
        draw_lines(d, M, y + 24, ety_fit[1], ety_fit[0], ety_fit[2], ctx.fg)
    footer(d, ctx)
    return img


# ---------------------------------------------------------------- history

def year_label(year: int) -> str:
    """Wikipedia writes BCE years as negative numbers; a card says "3102 BC"."""
    return f"{-year} BC" if year < 0 else str(year)


def history_card(rec: dict, ctx: Context) -> Image.Image:
    img, d = canvas(ctx)
    header(d, ctx, "BORN" if rec["kind"] == "birth" else "ON THIS DATE")
    y = HEADER_BASE + 62
    datef = F.font("label-bold", 22)
    F.draw_tracked(d, (M, y), f"{MONTHS[rec['month'] - 1]} {rec['day']} · {year_label(rec['year'])}", datef, ctx.fg, tracking=2.4)
    y += 30
    bottom = FOOTER_RULE - 32
    hf = need(F.fit(rec["heading"], "display-medium", range(46, 29, -2), TEXT_W, 170, 1.12))
    y = draw_lines(d, M, y, hf[1], hf[0], hf[2], ctx.fg) + 18
    d.rectangle([M, y, M + 40, y + 1], fill=ctx.fg)
    y += 24
    bf = need(F.fit(rec["text"], "body", (24, 23, 22, 21, 20), TEXT_W, bottom - y - 30, 1.38))
    y = draw_lines(d, M, y, bf[1], bf[0], bf[2], ctx.fg)
    src = F.font("label-italic", 14)
    d.text((M, bottom + 4), F.ellipsize(f"From Wikipedia, CC BY-SA", src, TEXT_W), font=src, fill=ctx.fg, anchor="ls")
    footer(d, ctx)
    return img


# ---------------------------------------------------------------- calendar

def calendar_card(rec: dict, ctx: Context) -> Image.Image:
    """rec: {"week_start": date} — one card per week of the pack."""
    img, d = canvas(ctx)
    start = rec["week_start"]
    end = start + timedelta(days=6)
    header(d, ctx, "THE WEEK", str(start.year) if start.year == end.year else f"{start.year}–{end.year}")
    y = HEADER_BASE + 44
    title = need(F.fit(long_range(start, end).rsplit(",", 1)[0], "display-medium", range(44, 31, -2), TEXT_W, 110, 1.1))
    y = draw_lines(d, M, y, title[1], title[0], title[2], ctx.fg) + 20
    dayf, numf = F.font("label", 17), F.font("display", 34)
    row = 50
    for i in range(7):
        day = start + timedelta(days=i)
        by = y + 34 + i * row
        F.draw_tracked(d, (M, by), day.strftime("%A").upper(), dayf, ctx.fg, tracking=2.2)
        d.text((W - M, by + 2), f"{MONTHS[day.month - 1][:3].title()} {day.day}", font=numf, fill=ctx.fg, anchor="rs")
        if i < 6:
            d.rectangle([M, by + 15, W - M, by + 15], fill=170 if ctx.theme == "light" else 85)
    y += 34 + 7 * row - 10
    d.rectangle([M, y, W - M, y + 1], fill=ctx.fg)
    lines = []
    if ctx.pack_theme:
        lines.append(f"This pack’s theme: {theme_name(ctx.pack_theme)}")
    if ctx.built:
        lines.append(f"Built {ctx.built.strftime('%b')} {ctx.built.day}, {ctx.built.year}")
    if ctx.next_due:
        lines.append(f"Next pack: {ctx.next_due.strftime('%A, %b')} {ctx.next_due.day}")
    bf = F.font("body", 21)
    for i, line in enumerate(lines):
        d.text((M, y + 40 + i * 32), line, font=bf, fill=ctx.fg, anchor="ls")
    footer(d, ctx)
    return img


RENDERERS = {"art": art_card, "quote": quote_card, "word": word_card, "history": history_card,
             "calendar": calendar_card}


def render(card: dict, ctx: Context, **opts) -> Image.Image:
    fn = RENDERERS[card["type"]]
    img = fn(card["item"], ctx, **opts) if opts and card["type"] == "word" else fn(card["item"], ctx)
    assert img.size == (W, H), img.size
    return img
