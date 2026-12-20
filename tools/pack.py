"""Choose and render packs (spec: Content, Art pipeline → No-repeat selection).

A pack is described by a record (state/draft.json, entries of state/packs.json):

    {"pack_id": "2026-12-20", "revision": 1, "start": "2026-12-20", "end": "2026-12-26",
     "theme": "winter", "forced": null, "built": "2026-12-17", "config_hash": ...,
     "renderer_version": ..., "source_commit": ..., "cards": [{"slot": 1, "type": "art", "id": ...}, ...]}

The record holds IDs plus the render settings in force when it was drafted
("render"), so a later config.json edit never changes a pack already drafted or
published. A staged or published record also carries each card's sha256: the site
build checks every rebuild against it (renderer or art-cache changes would show up
there), and a pack whose cards must change gets a new revision.
"""
from __future__ import annotations

import hashlib
import json
import random
import re
import subprocess
from collections import Counter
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
THEME_HORIZON = 12       # packs ahead whose themes keep their unseen works in reserve
THEME_REUSE_WEEKS = 6    # a themed pack reuses its theme's works first once this old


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


def covering(d: date, published: list[dict]) -> dict | None:
    """The published pack whose dates include `d` (a two-week pack covers two Sundays)."""
    return next((p for p in published if p["start"] <= d.isoformat() <= p["end"]), None)


def in_range(d: date, start: str, end: str) -> bool:
    key = d.strftime("%m-%d")
    return start <= key <= end if start <= end else (key >= start or key <= end)


def last_force(published: list[dict]) -> str | None:
    """The themes.force value the newest pack has already dealt with."""
    if not published:
        return None
    p = published[-1]
    return p.get("force_seen", p.get("forced"))


def force_seen(cfg: dict, published: list[dict], forced: str | None) -> str | None:
    """What to record as dealt with: the force once applied, until the setting changes.
    A force a holiday pre-empted stays pending for the next pack."""
    force = cfg["themes"].get("force")
    if not force:
        return None
    return force if forced else last_force(published)


def choose_theme(cfg: dict, start: date, published: list[dict]) -> tuple[str | None, str | None]:
    """Return (theme, forced). Holidays win, then themes.force (once per new value), then
    auto rotation. Setting force to null and back forces the same theme again."""
    t = cfg["themes"]
    if t["mode"] == "off":
        return None, None
    for h in t.get("holidays", []):
        if in_range(start, h["from"], h["to"]):
            return h["name"], None
    force = t.get("force")
    if force and force != last_force(published):
        return force, force
    if t["mode"] == "auto" and t.get("rotation"):
        n = t.get("every_n_packs", 4)
        k = len([p for p in published if p["pack_id"] < start.isoformat()]) + 1
        if k % n == 0:
            return t["rotation"][(k // n - 1) % len(t["rotation"])], None
    return None, None


def upcoming_themes(cfg: dict, start: date, published: list[dict], horizon: int = THEME_HORIZON) -> set[str]:
    """Themes of the next `horizon` packs after the one starting on `start`, assuming each
    is published in turn (themes.force counts as dealt with)."""
    step = timedelta(days=7 * cfg["pack_weeks"])
    future = list(published)
    themes = set()
    for i in range(1, horizon + 1):
        future.append({"pack_id": (start + step * (i - 1)).isoformat(), "force_seen": cfg["themes"].get("force")})
        theme, _ = choose_theme(cfg, start + step * i, future)
        if theme:
            themes.add(theme)
    return themes


def draft_marker(draft: dict | None) -> dict | None:
    """Identifies a draft's preview in status.json, so a backup run can tell whether it went live."""
    if not draft:
        return None
    # The whole record (cards, render settings, theme, build date) plus today's renderer:
    # anything that changes how the preview looks changes the marker.
    blob = json.dumps({"draft": draft, "renderer": C.RENDERER_VERSION}, sort_keys=True)
    return {"pack_id": draft["pack_id"], "cards": hashlib.sha256(blob.encode()).hexdigest()[:16]}


def reserved_themes(cfg: dict, start: date, published: list[dict]) -> set[str]:
    """Themes whose unseen works ordinary packs leave for last: those of the next
    THEME_HORIZON packs, and every holiday theme all year. A holiday comes back to back
    (four December packs), and a pool too big to cycle within a year would otherwise
    give its works to ordinary packs long before the 8-pack horizon reaches it."""
    themes = upcoming_themes(cfg, start, published)
    if cfg["themes"]["mode"] != "off":
        themes |= {h["name"] for h in cfg["themes"].get("holidays", [])}
    return themes


def is_holiday(cfg: dict, theme: str | None, start: date) -> bool:
    """A rotation or forced theme can share a name with a holiday."""
    return any(h["name"] == theme and in_range(start, h["from"], h["to"])
               for h in cfg["themes"].get("holidays", []))


def label_quota(n_art: int) -> int:
    """Theme works a pack of n_art works needs for its label: a quarter, and at least three."""
    return max(3, (n_art + 3) // 4)


def theme_label(theme: str | None, art: list[str]) -> str | None:
    """A pack is labelled with its theme only if at least a quarter of its art (and at
    least three works) carries it."""
    if not theme:
        return None
    n = sum(theme in art_pool()[a].get("themes", []) for a in art)
    return theme if n >= label_quota(len(art)) else None


def themed_quota(candidates: list[str], usage: dict, theme: str | None, pack_id: str, n: int,
                 holiday: bool = False) -> list[str]:
    """The theme's works a themed pack may take before anything else, so the artist cap
    can't push it under its label quota: never-used ones, and once fewer than n never-used
    works remain, as many used ones (last used THEME_REUSE_WEEKS ago or more) as the pack is
    short of never-used works, so the quota never adds a repeat the pack could have done
    without. A holiday pack (winter, macabre, spring botanical: the point of the themes) may
    also reuse as many as it needs to reach its label quota. Candidate order is kept."""
    if not theme:
        return []
    cutoff = (date.fromisoformat(pack_id) - timedelta(weeks=THEME_REUSE_WEEKS)).isoformat()
    shortfall = n - sum(1 for i in candidates if not last_used(usage, i))
    pool = art_pool()
    quota = label_quota(n)
    if holiday and n >= quota:
        # Don't spend early repeats if even all eligible works can't earn the label.
        dates = [last_used(usage, i) for i in candidates if theme in pool[i].get("themes", [])]
        if sum(not d or d <= cutoff for d in dates) >= quota:
            shortfall = max(shortfall, quota - dates.count(""))
    out = []
    for i in candidates:
        if theme not in pool[i].get("themes", []):
            continue
        if not last_used(usage, i):
            out.append(i)
        elif shortfall > 0 and last_used(usage, i) <= cutoff:
            out.append(i)
            shortfall -= 1
    return out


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


def art_candidates(cfg: dict, pack_id: str, theme: str | None, usage: dict,
                   reserve: set[str] = frozenset()) -> list[str]:
    """Never-used works first: themed, then general. Within each, spread large
    series first and use the theme reserve to break ties. Then works
    used before, least recently first, except that a themed pack takes its theme's works
    first once they are THEME_REUSE_WEEKS old, and reserved works again come last."""
    pool = eligible_art(cfg)
    rng = seeded(pack_id, "art")
    ids = [r["id"] for r in pool]
    rng.shuffle(ids)
    tags = {r["id"]: set(r.get("themes", [])) for r in pool}
    # A large series reserved until the end of a cycle can leave a whole pack
    # by one artist. Spread those series while there are still alternatives.
    artists = {r["id"]: r["artist"] for r in pool}
    remaining = Counter(artists[i] for i in ids if not last_used(usage, i))
    per_pack = max(1, cfgmod.mix(cfg)["art"])
    packs_left = (sum(remaining.values()) + per_pack - 1) // per_pack
    cutoff = (date.fromisoformat(pack_id) - timedelta(weeks=THEME_REUSE_WEEKS)).isoformat()

    def key(i):
        last = last_used(usage, i)
        themed = bool(theme) and theme in tags[i]
        if not last:
            spread = remaining[artists[i]] > packs_left
            return (0, not themed, not spread, bool(tags[i] & reserve))
        return (1, not (themed and last <= cutoff), bool(tags[i] & reserve), last)
    return sorted(ids, key=key)


def pick_art(ids: list[str], usage: dict, n: int, artists: Counter, exclude=frozenset()) -> list[str]:
    """Up to n works from `ids` (already in preference order). Never-used works always
    come before used ones; within each, at most MAX_PER_ARTIST per artist if possible."""
    if n <= 0:
        return []
    tiers = ([i for i in ids if last_used(usage, i) == ""], [i for i in ids if last_used(usage, i) != ""])
    out: list[str] = []
    for tier in tiers:
        for capped in (True, False):
            for art_id in tier:
                if len(out) == n:
                    return out
                if art_id in out or art_id in exclude:
                    continue
                artist = art_pool()[art_id]["artist"]
                if capped and artists[artist] >= MAX_PER_ARTIST:
                    continue
                artists[artist] += 1
                out.append(art_id)
    return out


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


def history_mix_ok(rec: dict, others: list[dict], max_births: int) -> bool:
    """One history card per day, and births at most half (rounded up) of them."""
    if any(o["id"][:5] == rec["id"][:5] for o in others):
        return False
    return rec["kind"] != "birth" or sum(o["kind"] == "birth" for o in others) < max_births


def probe_context(start: date, end: date, theme: str | None, s: dict) -> C.Context:
    """Slot 63 (the widest footer number) for checking that text fits."""
    return C.Context(start, end, 63, theme=s["display"], pack_theme=theme)


def fits(card_type: str, rec: dict, ctx: C.Context, s: dict) -> bool:
    try:
        render_one(card_type, rec, ctx, s)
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
    s = render_settings(cfg)
    art_usage = read_json(STATE / "art_usage.json", {})
    text_usage = read_json(STATE / "text_usage.json", {})
    probe = probe_context(start, end, theme, s)
    chosen: list[tuple[str, str]] = []

    reserve = reserved_themes(cfg, start, published) - {theme}
    candidates = art_candidates(cfg, pack_id, theme, art_usage, reserve)
    artists: Counter = Counter()
    quota = themed_quota(candidates, art_usage, theme, pack_id, counts["art"], is_holiday(cfg, theme, start))
    art = pick_art(quota, art_usage, min(label_quota(counts["art"]), counts["art"]), artists)
    art += pick_art(candidates, art_usage, counts["art"] - len(art), artists, exclude=set(art))
    chosen += [("art", i) for i in art]
    label = theme_label(theme, art)

    for kind in ("quote", "word"):
        n = 0
        for item_id in text_candidates(kind, cfg, pack_id, theme, text_usage.get(kind, {})):
            if n == counts[kind]:
                break
            if fits(kind, item(kind, item_id), probe, s):
                chosen.append((kind, item_id))
                n += 1
    hist: list[dict] = []
    max_births = (counts["history"] + 1) // 2  # keep events and births mixed
    for item_id in history_candidates(cfg, start, 7 * weeks, text_usage.get("history", {})):
        if len(hist) == counts["history"]:
            break
        rec = history_item(item_id)
        if history_mix_ok(rec, hist, max_births) and fits("history", rec, probe, s):
            hist.append(rec)
    chosen += [("history", r["id"]) for r in hist]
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
        "theme": label, "forced": forced, "force_seen": force_seen(cfg, published, forced),
        **({"theme_dropped": theme} if theme and not label else {}),
        "built": today.isoformat(),
        "render": s,
        "config_hash": cfgmod.config_hash(cfg),
        "renderer_version": C.RENDERER_VERSION,
        "source_commit": source_commit(),
        "cards": [{"slot": n, "type": t, "id": i} for n, (t, i) in enumerate(chosen, 1)],
    }


def apply_vetoes(record: dict, cfg: dict) -> tuple[dict, list[str]]:
    """Swap vetoed or missing items for the next candidates; nothing else changes except
    the theme label, which is checked again against the art the pack ends up with.
    Replacements follow the same rules as selection: unused art first (themed first, works
    kept for an upcoming theme last) and the artist spread, text that fits, one history
    card per day and the births limit."""
    veto = vetoed()
    pack_id = record["pack_id"]
    start, end = date.fromisoformat(record["start"]), date.fromisoformat(record["end"])
    s = settings(record, cfg)
    theme = record.get("theme") or record.get("theme_dropped")  # the theme it was drafted for
    probe = probe_context(start, end, theme, s)
    earlier = [p for p in read_json(STATE / "packs.json", []) if p["pack_id"] < pack_id]
    reserve = None  # worked out only if an art card needs replacing
    art_usage = read_json(STATE / "art_usage.json", {})
    text_usage = read_json(STATE / "text_usage.json", {})
    weeks = (end - start).days // 7 + 1

    def gone(c: dict) -> bool:
        if c["type"] == "calendar":
            return False
        try:
            item(c["type"], c["id"])
        except KeyError:
            return True
        return c["id"] in veto

    pending = [c for c in record["cards"] if gone(c)]
    swapped = []
    for c in pending:
        kept = [k for k in record["cards"] if k["type"] == c["type"] and not any(k is p for p in pending)]
        in_pack = {k["id"] for k in kept} | {p["id"] for p in pending}
        if c["type"] == "art":
            artists = Counter(art_pool()[k["id"]]["artist"] for k in kept)
            if reserve is None:
                reserve = reserved_themes(cfg, start, earlier) - {theme}
            ids = [i for i in art_candidates(cfg, pack_id, theme, art_usage, reserve) if i not in veto]
            repl = None
            # As in select: a pack short of its label quota takes a theme work first, over
            # the artist cap if it must, so a veto doesn't cost the label needlessly.
            n_art = sum(k["type"] == "art" for k in record["cards"])
            if theme and sum(theme in art_pool()[k["id"]].get("themes", []) for k in kept) < label_quota(n_art):
                quota = themed_quota(ids, art_usage, theme, pack_id, n_art, is_holiday(cfg, theme, start))
                repl = next(iter(pick_art(quota, art_usage, 1, artists, exclude=in_pack)), None)
            if repl is None:
                repl = next(iter(pick_art(ids, art_usage, 1, artists, exclude=in_pack)), None)
        elif c["type"] == "history":
            others = [history_item(k["id"]) for k in kept]
            max_births = (sum(k["type"] == "history" for k in record["cards"]) + 1) // 2
            repl = next((i for i in history_candidates(cfg, start, 7 * weeks, text_usage.get("history", {}))
                         if i not in in_pack and i not in veto
                         and history_mix_ok(history_item(i), others, max_births)
                         and fits("history", history_item(i), probe, s)), None)
        else:
            repl = next((i for i in text_candidates(c["type"], cfg, pack_id, theme,
                                                    text_usage.get(c["type"], {}))
                         if i not in in_pack and i not in veto and fits(c["type"], item(c["type"], i), probe, s)),
                        None)
        if repl is None:
            raise PackError(f"no replacement for vetoed {c['type']} {c['id']}")
        swapped.append(f"{c['type']} {c['id']} → {repl}")
        c["id"] = repl
        c.pop("sha256", None)
        pending = [p for p in pending if p is not c]
    if swapped and theme:
        label = theme_label(theme, [c["id"] for c in record["cards"] if c["type"] == "art"])
        if label != record.get("theme"):
            swapped.append(f"theme label {record.get('theme') or 'none'} → {label or 'none'} "
                           "(a quarter of the art must have the theme)")
        record["theme"] = label
        record.pop("theme_dropped", None)
        if not label:
            record["theme_dropped"] = theme
    return record, swapped


# ---------------------------------------------------------------- rendering

def render_settings(cfg: dict) -> dict:
    """The config.json values that change how cards look, snapshotted into each record."""
    return {
        "display": cfg["display"]["theme"], "bit_depth": cfg["display"]["bit_depth"],
        "captions": cfg["display"]["art_captions"], "wide_layout": cfg["art"]["wide_layout"],
        "wide_rotation": cfg["art"]["wide_rotation"], "etymology": cfg["words"].get("etymology", True),
    }


def settings(record: dict, cfg: dict) -> dict:
    """The record's render settings; config.json fills in only what an older record lacks."""
    s = render_settings(cfg)
    if record.get("display"):  # records before "render" kept only the display theme
        s["display"] = record["display"]
    s.update(record.get("render") or {})
    return s


def context(record: dict, slot: int, cfg: dict) -> C.Context:
    start, end = date.fromisoformat(record["start"]), date.fromisoformat(record["end"])
    s = settings(record, cfg)
    return C.Context(start, end, slot, theme=s["display"],
                     pack_theme=record.get("theme"), built=date.fromisoformat(record["built"]),
                     next_due=end, wide_rotation=s["wide_rotation"],
                     wide_layout=s["wide_layout"], captions=s["captions"])


def render_one(card_type: str, rec: dict, ctx: C.Context, s: dict):
    opts = {"etymology": s["etymology"]} if card_type == "word" else {}
    return C.render({"type": card_type, "item": rec}, ctx, **opts)


def render_pack(record: dict, cfg: dict):
    """Yield (card, grayscale image, bmp bytes) in slot order. Every BMP is validated."""
    s = settings(record, cfg)
    for c in record["cards"]:
        img = render_one(c["type"], item(c["type"], c["id"]), context(record, c["slot"], cfg), s)
        data = enc.encode_image(img, s["bit_depth"])
        enc.validate(data, s["bit_depth"])
        yield c, img, data


def seal(record: dict, cfg: dict) -> dict:
    """Pin the record's render settings and each card's sha256 (done when staging)."""
    record["render"] = settings(record, cfg)
    record.pop("display", None)
    for c, _, data in render_pack(record, cfg):
        c["sha256"] = hashlib.sha256(data).hexdigest()
    return record


def changed_cards(record: dict, cfg: dict) -> tuple[list[tuple[dict, bytes]], list[int]]:
    """Render a record; return (card, bmp) pairs and the slots whose bytes differ from
    the sha256 recorded at publish time (records without checksums never differ)."""
    out, changed = [], []
    for c, _, data in render_pack(record, cfg):
        out.append((c, data))
        if c.get("sha256") and c["sha256"] != hashlib.sha256(data).hexdigest():
            changed.append(c["slot"])
    return out, changed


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
