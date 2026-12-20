"""Simulate weekly packs: python -m tools.simulate [--weeks 60] [--start 2026-12-27]

Drafts a pack a week from the start date with the owner's config.json, recording usage as a
verified publish would, against a temporary copy of state/ (the real state is never touched).
Prints each themed pack's label and how many of its art works carry the theme, and any artist
over the preferred cap, then the first pack that reuses a work. Run it after adding art or changing selection.
"""
import argparse
import shutil
import tempfile
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

from tools import config as cfgmod
from tools import pack as P
from tools import publish as pub


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--weeks", type=int, default=60)
    ap.add_argument("--start", type=date.fromisoformat, default=date(2026, 12, 27))
    args = ap.parse_args()
    original = P.STATE, pub.PACKS, P.source_commit
    with tempfile.TemporaryDirectory() as directory:
        tmp = Path(directory) / "state"
        shutil.copytree(P.STATE, tmp)
        try:
            P.STATE, pub.PACKS = tmp, tmp / "packs.json"
            P.source_commit = lambda: "simulation"
            simulate(args.start, args.weeks)
        finally:
            P.STATE, pub.PACKS, P.source_commit = original


def simulate(start: date, weeks: int) -> None:
    cfg = cfgmod.load()
    pool = P.art_pool()
    first_repeat = None
    text_repeat: dict[str, str] = {}
    for _ in range(weeks):
        rec = P.select(cfg, start, P.read_json(pub.PACKS, []), start - timedelta(days=1))
        usage = P.read_json(P.STATE / "art_usage.json", {})
        art = [c["id"] for c in rec["cards"] if c["type"] == "art"]
        if not first_repeat and any(P.last_used(usage, i) for i in art):
            first_repeat = rec["pack_id"]
        text_usage = P.read_json(P.STATE / "text_usage.json", {})
        for kind in ("quote", "word"):
            ids = [c["id"] for c in rec["cards"] if c["type"] == kind]
            if kind not in text_repeat and any(P.last_used(text_usage.get(kind, {}), i) for i in ids):
                text_repeat[kind] = rec["pack_id"]
        theme = rec["theme"] or rec.get("theme_dropped")
        if theme:
            n = sum(theme in pool[i]["themes"] for i in art)
            print(rec["pack_id"], "label" if rec["theme"] else "DROPPED", theme, f"{n}/{len(art)}")
        for artist, count in Counter(pool[i]["artist"] for i in art).most_common():
            if count > P.MAX_PER_ARTIST:
                print(rec["pack_id"], "artist over cap", artist, f"{count}/{len(art)}")
        pub.record_usage(rec)
        pub.add_pack(rec)
        start += timedelta(days=7)
    print("first art repeat:", first_repeat or f"none in {weeks} weeks")
    for kind in ("quote", "word"):
        print(f"first {kind} repeat:", text_repeat.get(kind) or f"none in {weeks} weeks")


if __name__ == "__main__":
    main()
