"""Import text content (spec: Content → Sources and licensing).

    python -m tools.import_text history --from 02-04 --days 30

History: Wikimedia's "On this day" feed (selected events and births) plus the
linked article's summary, ranked toward science, art, inventions and births.
Each day is saved as data/history/MM-DD.json with per-record attribution
(CC BY-SA 4.0). Quotes and words are curated by hand in data/*.json and only
checked here (`python -m tools.import_text check`).
"""
from __future__ import annotations

import argparse
import json
import re
import time
import urllib.error
import urllib.request
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HISTORY_DIR = ROOT / "data" / "history"
FEED = "https://en.wikipedia.org/api/rest_v1/feed/onthisday/{kind}/{mm}/{dd}"
USER_AGENT = "card-pack-builder/0.1 (python urllib)"
KEEP_PER_DAY = 8

# Category -> regexes matched on word starts in lower-cased text. Records keep the
# matching category names; config.json's history.favor / history.avoid rank them.
CATEGORIES = {
    "science": [r"scien(?!ce fiction)", r"physic", r"chemi", r"astronom", r"telescope", r"planet",
                r"comet", r"moon\b", r"biolog", r"medic", r"vaccin", r"discover", r"theory",
                r"mathemat", r"laborator", r"spacecraft", r"orbit", r"satellite", r"fossil",
                r"species", r"geolog", r"botan", r"zoolog", r"naturalist", r"nobel prize in (physics|chemistry|physiology)"],
    "art": [r"paint", r"artist", r"sculpt", r"novel", r"poet", r"poem", r"compos", r"symphon",
            r"opera\b", r"museum", r"premiere", r"ballet", r"author", r"writer", r"playwright",
            r"dramatist", r"architect", r"librar", r"published", r"engrav", r"illustrat",
            r"photograph", r"pianist", r"violinist", r"conductor"],
    "invention": [r"invent", r"patent", r"first (flight|powered|successful|public|commercial|demonstrat)",
                  r"telegraph", r"telephone", r"radio\b", r"television", r"computer", r"railway",
                  r"steam", r"electric", r"camera", r"engineer", r"aircraft"],
    "war": [r"wars?\b", r"battle", r"invasion", r"invad", r"army", r"troops", r"military", r"bomb",
            r"siege", r"rebel", r"coup", r"massacre", r"genocide", r"terror", r"attack", r"shot\b",
            r"kill", r"execut", r"general\b", r"soldier", r"junta", r"weapon", r"nuclear test"],
    "disaster": [r"earthquake", r"disaster", r"crash", r"sank", r"fire\b", r"flood", r"explo",
                 r"hurricane", r"famine", r"plague", r"hijack", r"derail", r"collision", r"erupt"],
    "death": [r"died", r"death", r"dies\b", r"assassinat", r"murder", r"suicide", r"stolen",
              r"robbery", r"heist", r"disappear", r"kidnap", r"arrest"],
}
FAVORED = ("science", "art", "invention")
AVOIDED = ("war", "disaster", "death")
# Births worth a card: historical figures in these fields.
BIRTH_FIELDS = re.compile(
    r"\b(painter|artist|sculptor|engraver|printmaker|illustrator|photographer|architect|"
    r"novelist|poet|author|writer|playwright|dramatist|composer|pianist|violinist|conductor|"
    r"physicist|chemist|astronomer|mathematician|biologist|botanist|zoologist|naturalist|"
    r"geologist|physician|inventor|engineer|explorer|philosopher|scientist|geneticist|"
    r"lexicographer|cartographer|historian)\b")
BIRTH_EXCLUDE = re.compile(r"\b(politician|general|footballer|businessman|king|queen|prince|"
                           r"princess|monarch|soldier|officer|boxer|wrestler|cricketer)\b")
BIRTH_MAX_YEAR = 1935
# Pages that are places or organizations make poor headings; people are a last resort.
NOT_PLACE = re.compile(r"\b(capital|city|town|country|river|state|municipality|region|province|"
                       r"village|island|organi[sz]ation|intergovernmental|agency|county)\b", re.I)
PERSON = re.compile(r"\(\d{3,4}[–-]\d{2,4}\)|\(born |\b(born|died)\b")


CACHE: Path | None = None


def fetch_json(url: str, tries: int = 6) -> dict:
    if CACHE:
        cached = CACHE / re.sub(r"[^a-z0-9]+", "_", url.split("onthisday/")[-1]).strip("_")
        if cached.exists():
            return json.loads(cached.read_text())
    data = _fetch(url, tries)
    if CACHE:
        CACHE.mkdir(parents=True, exist_ok=True)
        cached.write_text(json.dumps(data))
    time.sleep(1.5)
    return data


def _fetch(url: str, tries: int) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or attempt == tries - 1:
                raise
            time.sleep(int(e.headers.get("retry-after") or 15) + 2)
    raise RuntimeError("unreachable")


def first_sentences(text: str, n: int) -> str:
    parts = re.split(r"(?<=[a-z0-9\)\]”\"])[.!?](?=\s+[A-Z“\"])", text.strip())
    out = []
    for p in parts[:n]:
        p = p.strip()
        if p and p[-1] not in ".!?":
            p += "."
        out.append(p)
    return " ".join(out)


def categories(text: str) -> list[str]:
    low = text.lower()
    return [k for k, pats in CATEGORIES.items() if any(re.search(rf"\b{p}", low) for p in pats)]


def page_title(page: dict) -> str:
    return page.get("normalizedtitle") or page["titles"]["normalized"]


def subject_page(pages: list[dict], text: str) -> dict:
    """The page the event is about: named in the text, not a place or organization,
    preferably not a person (people are better as births)."""
    named = [p for p in pages if re.sub(r"\s*\([^)]*\)$", "", page_title(p)) in text
             and not NOT_PLACE.search(p.get("description") or "")]
    for p in named:
        if not PERSON.search(p.get("description") or ""):
            return p
    if named:
        return named[0]
    others = [p for p in pages if not NOT_PLACE.search(p.get("description") or "")]
    return (others or pages)[0]


def clean_extract(text: str) -> str:
    """Drop parentheticals (life dates, alternate names) from an article summary."""
    while True:  # innermost first, so nested parentheses go too
        cleaned = re.sub(r"\s*\([^()]*\)", "", text)
        if cleaned == text:
            break
        text = cleaned
    return re.sub(r"\s+([,.;:])", r"\1", text).strip()


def record(kind: str, mm: int, dd: int, ev: dict, retrieved: str) -> dict | None:
    pages = ev.get("pages") or []
    if not pages or "year" not in ev:
        return None
    text = ev["text"].strip()
    year = int(ev["year"])
    if kind == "births":
        # Births feed text looks like "Name, French painter and author (died 1890)".
        who = re.sub(r"\s*\((?:d\.|died)[^)]*\)\s*$", "", text)
        name, _, desc = who.partition(", ")
        if year > BIRTH_MAX_YEAR or not BIRTH_FIELDS.search(desc) or BIRTH_EXCLUDE.search(desc):
            return None
        page = pages[0]
        heading = name
        body = first_sentences(clean_extract(page.get("extract", "")), 2) or (desc[:1].upper() + desc[1:] + ".")
        cats = sorted(set(categories(desc)) - set(AVOIDED))  # a general's birth isn't a war
    else:
        page = subject_page(pages, text)
        heading = re.sub(r"\s*\([^)]*\)$", "", page_title(page))
        body = text if text[-1] in ".!?\"”'" else text + "."
        context = first_sentences(clean_extract(page.get("extract", "")), 1)
        if len(context) >= 40 and context.lower()[:30] not in body.lower():
            body = f"{body} {context}"
        cats = categories(text + " " + context)
    body = re.sub(r"\s*\((?:pictured|illustrated|depicted|shown|replica pictured)[^)]*\)", "", body)
    if body.count("(") != body.count(")"):  # a malformed summary; skip it
        return None
    title = page_title(page)
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:40]
    return {
        "id": f"{mm:02d}-{dd:02d}-{year}-{slug}",
        "month": mm, "day": dd, "year": year,
        "kind": "birth" if kind == "births" else "event",
        "heading": heading, "text": body,
        "categories": cats,
        "source": "Wikipedia",
        "url": page["content_urls"]["desktop"]["page"],
        "license": "CC BY-SA 4.0",
        "attribution": f"Wikipedia contributors, “{title}” and “On this day”",
        "shortened": True,
        "retrieved": retrieved,
    }


def rank(rec: dict, favor=FAVORED, avoid=AVOIDED) -> float:
    """Higher is better. Used here to choose what to keep, and by the pack builder."""
    cats = set(rec["categories"])
    score = 2.0 * len(cats & set(favor)) - 3.0 * len(cats & set(avoid))
    if rec["kind"] == "birth" and "birth" in favor:
        score += 0.5
    n = len(rec["text"])
    if n > 320:
        score -= (n - 320) / 40
    return score


def import_day(mm: int, dd: int, retrieved: str) -> list[dict]:
    recs = []
    for kind in ("selected", "births"):
        data = fetch_json(FEED.format(kind=kind, mm=f"{mm:02d}", dd=f"{dd:02d}"))
        for ev in data.get(kind, []):
            r = record(kind, mm, dd, ev, retrieved)
            if r and len(r["text"]) >= 60:
                recs.append(r)
    seen, out = set(), []
    for r in sorted(recs, key=lambda r: (-rank(r), r["year"])):
        if r["id"] not in seen:
            seen.add(r["id"])
            out.append(r)
    births = [r for r in out if r["kind"] == "birth"][: KEEP_PER_DAY // 2]
    events = [r for r in out if r["kind"] == "event"][: KEEP_PER_DAY - len(births)]
    return sorted(births + events, key=lambda r: (-rank(r), r["year"]))


def check(complete: bool = False) -> None:
    """Check the quote and word files and every saved history day."""
    quotes = json.loads((ROOT / "data" / "quotes.json").read_text())
    words = json.loads((ROOT / "data" / "words.json").read_text())
    for kind, items, req in (("quote", quotes, ("id", "text", "author", "work", "year", "license", "source_url")),
                             ("word", words, ("id", "word", "pronunciation", "pos", "definition", "example"))):
        ids = [i["id"] for i in items]
        assert len(ids) == len(set(ids)), f"duplicate {kind} ids"
        for i in items:
            missing = [k for k in req if not i.get(k)]
            assert not missing, f"{kind} {i.get('id')}: missing {missing}"
    days = sorted(HISTORY_DIR.glob("*.json"))
    events = 0
    for f in days:
        recs = json.loads(f.read_text())
        assert isinstance(recs, list) and recs, f"{f.name}: no events"
        mm, dd = map(int, f.stem.split("-"))
        date(2024, mm, dd)  # a real day (2024 has Feb 29)
        ids = [r.get("id") for r in recs]
        assert len(ids) == len(set(ids)), f"{f.name}: duplicate ids"
        for r in recs:
            missing = [k for k in ("id", "year", "kind", "heading", "text", "url", "license", "attribution")
                       if not r.get(k)]
            assert not missing, f"history {r.get('id')}: missing {missing}"
            assert r["id"].startswith(f.stem + "-"), f"{r['id']} filed under {f.name}"
            assert (r.get("month"), r.get("day")) == (mm, dd), f"{r['id']}: month/day don't match {f.name}"
            assert isinstance(r["year"], int) and r["year"] != 0 and r["year"] <= date.today().year, \
                f"{r['id']}: year {r['year']}"  # negative years are BCE
            assert r["kind"] in ("event", "birth"), f"{r['id']}: kind {r['kind']!r}"
            cats = r.get("categories")
            assert isinstance(cats, list) and set(cats) <= set(CATEGORIES), f"{r['id']}: categories {cats!r}"
            assert r["url"].startswith("https://"), f"{r['id']}: url"
        events += len(recs)
    missing_days = 366 - len(days)
    if complete and missing_days:
        raise SystemExit(f"history is missing {missing_days} of 366 days")
    print(f"{len(quotes)} quotes, {len(words)} words, {events} history events over {len(days)} of 366 days OK")


def letters(text: str) -> str:
    return re.sub(r"[^a-z]", "", text.lower().replace("’", "'"))


def verify_quotes(cache: Path | None) -> None:
    """Check every quote word-for-word (letters only) against its Project Gutenberg text."""
    quotes = json.loads((ROOT / "data" / "quotes.json").read_text())
    texts: dict[int, str] = {}
    bad = []
    for q in quotes:
        pid = q["gutenberg_id"]
        if pid not in texts:
            f = cache / f"{pid}.txt" if cache else None
            if f and f.exists():
                raw = f.read_bytes()
            else:
                url = f"https://www.gutenberg.org/cache/epub/{pid}/pg{pid}.txt"
                with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": USER_AGENT}), timeout=60) as r:
                    raw = r.read()
                if f:
                    f.parent.mkdir(parents=True, exist_ok=True)
                    f.write_bytes(raw)
                time.sleep(1)
            texts[pid] = letters(raw.decode("utf-8", "replace"))
        if letters(q["text"]) not in texts[pid]:
            bad.append(q["id"])
    print(f"{len(quotes) - len(bad)} of {len(quotes)} quotes match their source text")
    if bad:
        raise SystemExit("not found in source: " + ", ".join(bad))


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    h = sub.add_parser("history")
    h.add_argument("--from", dest="start", required=True, help="MM-DD")
    h.add_argument("--days", type=int, default=30)
    h.add_argument("--force", action="store_true", help="re-import days already saved")
    h.add_argument("--cache", type=Path, help="keep raw feed responses here")
    c = sub.add_parser("check")
    c.add_argument("--complete", action="store_true", help="also require all 366 history days")
    vq = sub.add_parser("verify-quotes")
    vq.add_argument("--cache", type=Path, help="keep downloaded texts here")
    args = ap.parse_args()
    if args.cmd == "check":
        return check(args.complete)
    if args.cmd == "verify-quotes":
        return verify_quotes(args.cache)
    global CACHE
    CACHE = args.cache
    HISTORY_DIR.mkdir(parents=True, exist_ok=True)
    mm, dd = map(int, args.start.split("-"))
    d = date(2024, mm, dd)  # leap year, so 02-29 exists
    retrieved = date.today().isoformat()
    for _ in range(args.days):
        out = HISTORY_DIR / f"{d.month:02d}-{d.day:02d}.json"
        if args.force or not out.exists():
            recs = import_day(d.month, d.day, retrieved)
            tmp = out.with_suffix(".tmp")  # whole files only, even if the import is stopped
            tmp.write_text(json.dumps(recs, indent=1, ensure_ascii=False) + "\n")
            tmp.replace(out)
            print(out.name, len(recs))
        d += timedelta(days=1)
        if d.year > 2024:
            d = date(2024, 1, 1)


if __name__ == "__main__":
    main()
