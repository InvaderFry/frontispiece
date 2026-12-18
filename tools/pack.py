"""Choose and render packs (spec: Content, Art pipeline → No-repeat selection).

A pack is described by a record (state/draft.json, entries of state/packs.json):

    {"pack_id": "2026-12-20", "revision": 1, "start": "2026-12-20", "end": "2026-12-26",
     "theme": "winter", "forced": null, "built": "2026-12-17", "config_hash": ...,
     "renderer_version": ..., "source_commit": ..., "cards": [{"slot": 1, "type": "art", "id": ...}, ...]}

The record holds only IDs; `render_pack` turns it into images with the pinned
fonts and the pool's cached art, so any pack can be rebuilt byte-for-byte.
"""
from __future__ import annotations

import hashlib
import json
import random
import re
import subprocess
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

from tools import config as cfgmod
from tools.import_text import rank as history_rank
from tools.render import bmp_encoder as enc
from tools.render import cards as C

ROOT = cfgmod.ROOT
STATE = ROOT / "state"
DATA = ROOT / "data"
POOL = ROOT / "pool"
MAX_PER_ARTIST = 2


class PackError(ValueError):
    """The pack can't be built as configured (the last published pack stays live)."""


# ---------------------------------------------------------------- files

def read_json(path: Path, default):
    return json.loads(path.read_text()) if path.exists() else default


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False, default=str) + "\n")


@lru_cache(maxsize=None)
def art_pool() -> dict[str, dict]:
    return {r["id"]: r for r in read_json(POOL / "art.json", [])}


@lru_cache(maxsize=None)
def quotes() -> dict[str, dict]:
    return {r["id"]: r for r in read_json(DATA / "quotes.json", [])}


@lru_cache(maxsize=None)
def words() -> dict[str, dict]:
    return {r["id"]: r for r in read_json(DATA / "words.json", [])}


@lru_cache(maxsize=None)
def history_day(mm: int, dd: int) -> tuple[dict, ...]:
    return tuple(read_json(DATA / "history" / f"{mm:02d}-{dd:02d}.json", []))


def history_item(item_id: str) -> dict:
    mm, dd = int(item_id[:2]), int(item_id[3:5])
    for r in history_day(mm, dd):
        if r["id"] == item_id:
            return r
    raise KeyError(item_id)


def vetoed() -> set[str]:
    return set(read_json(POOL / "veto.json", {}).get("ids", []))


def item(card_type: str, item_id: str) -> dict:
    if card_type == "art":
        return art_pool()[item_id]
    if card_type == "quote":
        return quotes()[item_id]
    if card_type == "word":
        return words()[item_id]
    if card_type == "history":
        return history_item(item_id)
    if card_type == "calendar":
        return {"week_start": date.fromisoformat(item_id.removeprefix("week-"))}
    raise KeyError(card_type)


def source_commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True,
                              text=True, check=True).stdout.strip()
    except Exception:
        return "unknown"


# ---------------------------------------------------------------- dates and themes

def next_pack_start(today: date) -> date:
    """The Sunday after `today` (a Thursday draft and Saturday publish both give the coming Sunday)."""
    return today + timedelta(days=(6 - today.weekday()) % 7 or 7)


def in_range(d: date, start: str, end: str) -> bool:
    key = d.strftime("%m-%d")
    return start <= key <= end if start <= end else (key >= start or key <= end)


def choose_theme(cfg: dict, start: date, published: list[dict]) -> tuple[str | None, str | None]:
    """Return (theme, forced). Holidays win, then themes.force (once), then auto rotation."""
    t = cfg["themes"]
    if t["mode"] == "off":
        return None, None
    for h in t.get("holidays", []):
        if in_range(start, h["from"], h["to"]):
            return h["name"], None
    force = t.get("force")
    already = published[-1].get("forced") if published else None
    if force and force != already:
        return force, force
    if t["mode"] == "auto" and t.get("rotation"):
        n = t.get("every_n_packs", 4)
        k = len([p for p in published if p["pack_id"] < start.isoformat()]) + 1
        if k % n == 0:
            return t["rotation"][(k // n - 1) % len(t["rotation"])], None
    return None, None


# ---------------------------------------------------------------- selection

def seeded(pack_id: str, salt: str) -> random.Random:
    return random.Random(int(hashlib.sha256(f"{pack_id}:{salt}".encode()).hexdigest(), 16))


def last_used(usage: dict[str, list[str]], item_id: str) -> str:
    return max(usage.get(item_id, []), default="")


def lru_order(ids: list[str], usage: dict, rng: random.Random, prefer=lambda i: False) -> list[str]:
    """Never used (preferred first), then least recently used; ties broken by the seeded shuffle."""
    ids = list(ids)
    rng.shuffle(ids)
    return sorted(ids, key=lambda i: (last_used(usage, i) != "", last_used(usage, i), not prefer(i)))


def eligible_art(cfg: dict) -> list[dict]:
    veto = vetoed()
    out = []
    for r in art_pool().values():
        if r["id"] in veto:
            continue
        if cfg["filters"]["no_nudity"] and "nudity" in r.get("flags", []):
            continue
        if cfg["filters"]["no_violence"] and "violence" in r.get("flags", []):
            continue
        if r["layout"] == "wide" and not cfg["art"]["allow_wide"]:
            continue
        if r.get("score", 1) < cfg["art"].get("min_score", 0):
            continue
        out.append(r)
    return out


def art_candidates(cfg: dict, pack_id: str, theme: str | None, usage: dict) -> list[str]:
    """Never-used themed, never-used general, then used before, least recently first."""
    pool = eligible_art(cfg)
    rng = seeded(pack_id, "art")
    ids = [r["id"] for r in pool]
    themed = {r["id"] for r in pool if theme and theme in r.get("themes", [])}
    return lru_order(ids, usage, rng, prefer=lambda i: i in themed)


def text_candidates(kind: str, cfg: dict, pack_id: str, theme: str | None, usage: dict) -> list[str]:
    veto = vetoed()
    if kind == "quote":
        recs = [q for q in quotes().values()
                if len(q["text"]) <= cfg["quotes"].get("max_chars", 220)
                and (cfg["quotes"].get("modern_ratio", 0) > 0 or not q.get("modern"))]
    else:
        recs = list(words().values())
    recs = [r for r in recs if r["id"] not in veto]
    tagged = {r["id"] for r in recs if theme and theme in r.get("tags", [])}
    return lru_order([r["id"] for r in recs], usage, seeded(pack_id, kind), prefer=lambda i: i in tagged)


def history_candidates(cfg: dict, start: date, days: int, usage: dict) -> list[str]:
    """Best unused event for each day of the pack, best days first (one card per day)."""
    favor = cfg["history"].get("favor", [])
    avoid = cfg["history"].get("avoid", [])
    veto = vetoed()
    per_day = []
    for i in range(days):
        d = start + timedelta(days=i)
        recs = [r for r in history_day(d.month, d.day) if r["id"] not in veto]
        if not recs:
            continue
        recs.sort(key=lambda r: (last_used(usage, r["id"]), -history_rank(r, favor, avoid), r["year"]))
        per_day.append(recs)
    per_day.sort(key=lambda recs: -history_rank(recs[0], favor, avoid))
    # First choices for every day, then second choices (used only if a first one doesn't fit).
    out = []
    for depth in range(max((len(r) for r in per_day), default=0)):
        out += [recs[depth]["id"] for recs in per_day if depth < len(recs)]
    return out


def fits(card_type: str, rec: dict, ctx: C.Context, cfg: dict) -> bool:
    try:
        render_one(card_type, rec, ctx, cfg)
        return True
    except C.DoesNotFit:
        return False


def select(cfg: dict, start: date, published: list[dict], today: date) -> dict:
    """Build a draft record for the pack starting on `start`."""
    counts = cfgmod.mix(cfg)
    weeks = cfg["pack_weeks"]
    end = start + timedelta(days=7 * weeks - 1)
    pack_id = start.isoformat()
    theme, forced = choose_theme(cfg, start, published)
    art_usage = read_json(STATE / "art_usage.json", {})
    text_usage = read_json(STATE / "text_usage.json", {})
    probe = C.Context(start, end, 63, theme=cfg["display"]["theme"], pack_theme=theme)
    chosen: list[tuple[str, str]] = []

    artists: dict[str, int] = {}
    for art_id in art_candidates(cfg, pack_id, theme, art_usage):
        if sum(t == "art" for t, _ in chosen) == counts["art"]:
            break
        artist = art_pool()[art_id]["artist"]
        if artists.get(artist, 0) >= MAX_PER_ARTIST:
            continue
        artists[artist] = artists.get(artist, 0) + 1
        chosen.append(("art", art_id))
    if sum(t == "art" for t, _ in chosen) < counts["art"]:  # relax only the artist spread
        rest = [i for i in art_candidates(cfg, pack_id, theme, art_usage) if ("art", i) not in chosen]
        chosen += [("art", i) for i in rest[: counts["art"] - sum(t == "art" for t, _ in chosen)]]

    for kind in ("quote", "word"):
        n = 0
        for item_id in text_candidates(kind, cfg, pack_id, theme, text_usage.get(kind, {})):
            if n == counts[kind]:
                break
            if fits(kind, item(kind, item_id), probe, cfg):
                chosen.append((kind, item_id))
                n += 1
    n = births = 0
    max_births = (counts["history"] + 1) // 2  # keep events and births mixed
    for item_id in history_candidates(cfg, start, 7 * weeks, text_usage.get("history", {})):
        if n == counts["history"]:
            break
        day = item_id[:5]
        rec = history_item(item_id)
        if any(t == "history" and i[:5] == day for t, i in chosen):
            continue
        if rec["kind"] == "birth" and births >= max_births:
            continue
        if fits("history", rec, probe, cfg):
            chosen.append(("history", item_id))
            n += 1
            births += rec["kind"] == "birth"
    for w in range(min(counts["calendar"], weeks)):
        chosen.append(("calendar", f"week-{(start + timedelta(days=7 * w)).isoformat()}"))

    have = {t: sum(ct == t for ct, _ in chosen) for t in counts}
    short = {t: (have[t], counts[t]) for t in counts if have[t] < counts[t]}
    if short:
        detail = ", ".join(f"{t}: {h} of {n}" for t, (h, n) in short.items())
        raise PackError(f"not enough eligible content for {pack_id} ({detail}); filters are never loosened")

    # Card types go to fp-NNN slots in a seeded random order: the firmware's
    # shuffle repeats low-bit patterns, so a regular layout would clump types.
    seeded(pack_id, "slots").shuffle(chosen)
    return {
        "pack_id": pack_id, "revision": 1,
        "start": start.isoformat(), "end": end.isoformat(),
        "theme": theme, "forced": forced, "built": today.isoformat(),
        "display": cfg["display"]["theme"],
        "config_hash": cfgmod.config_hash(cfg),
        "renderer_version": C.RENDERER_VERSION,
        "source_commit": source_commit(),
        "cards": [{"slot": n, "type": t, "id": i} for n, (t, i) in enumerate(chosen, 1)],
    }


def apply_vetoes(record: dict, cfg: dict) -> tuple[dict, list[str]]:
    """Swap vetoed or missing items for the next candidates; nothing else changes."""
    veto = vetoed()
    pack_id = record["pack_id"]
    start = date.fromisoformat(record["start"])
    in_pack = {(c["type"], c["id"]) for c in record["cards"]}
    art_usage = read_json(STATE / "art_usage.json", {})
    text_usage = read_json(STATE / "text_usage.json", {})
    swapped = []
    weeks = (date.fromisoformat(record["end"]) - start).days // 7 + 1
    for c in record["cards"]:
        if c["type"] == "calendar":
            continue
        try:
            item(c["type"], c["id"])
            gone = c["id"] in veto
        except KeyError:
            gone = True
        if not gone:
            continue
        if c["type"] == "art":
            pool = art_candidates(cfg, pack_id, record.get("theme"), art_usage)
        elif c["type"] == "history":
            pool = history_candidates(cfg, start, 7 * weeks, text_usage.get("history", {}))
        else:
            pool = text_candidates(c["type"], cfg, pack_id, record.get("theme"), text_usage.get(c["type"], {}))
        repl = next((i for i in pool if (c["type"], i) not in in_pack and i not in veto), None)
        if repl is None:
            raise PackError(f"no replacement for vetoed {c['type']} {c['id']}")
        swapped.append(f"{c['type']} {c['id']} → {repl}")
        in_pack.add((c["type"], repl))
        c["id"] = repl
    return record, swapped


# ---------------------------------------------------------------- rendering

def context(record: dict, slot: int, cfg: dict) -> C.Context:
    start, end = date.fromisoformat(record["start"]), date.fromisoformat(record["end"])
    return C.Context(start, end, slot, theme=record.get("display", cfg["display"]["theme"]),
                     pack_theme=record.get("theme"), built=date.fromisoformat(record["built"]),
                     next_due=end, wide_rotation=cfg["art"]["wide_rotation"],
                     wide_layout=cfg["art"]["wide_layout"], captions=cfg["display"]["art_captions"])


def render_one(card_type: str, rec: dict, ctx: C.Context, cfg: dict):
    opts = {"etymology": cfg["words"].get("etymology", True)} if card_type == "word" else {}
    return C.render({"type": card_type, "item": rec}, ctx, **opts)


def render_pack(record: dict, cfg: dict):
    """Yield (card, grayscale image, bmp bytes) in slot order. Every BMP is validated."""
    for c in record["cards"]:
        img = render_one(c["type"], item(c["type"], c["id"]), context(record, c["slot"], cfg), cfg)
        data = enc.encode_image(img, cfg["display"]["bit_depth"])
        enc.validate(data, cfg["display"]["bit_depth"])
        yield c, img, data


def card_title(card: dict) -> str:
    """A short label for gallery and credits pages."""
    rec = item(card["type"], card["id"])
    if card["type"] == "art":
        return f"{C.caption_title(rec['title'])}, {rec['artist']}"
    if card["type"] == "quote":
        return f"{rec['author']}, {rec['work']}"
    if card["type"] == "word":
        return rec["word"]
    if card["type"] == "history":
        return f"{rec['heading']} ({rec['year']})"
    return "The week"


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
