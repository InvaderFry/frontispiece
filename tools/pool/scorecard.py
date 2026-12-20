"""Export an X4 review sheet for a published pack, or summarize completed sheets."""
import argparse
import csv
import sys
from pathlib import Path
from statistics import mean

from tools import pack

METRICS = ("score", "contrast", "balance", "fill")
FIELDS = ("pack_id", "revision", "slot", "title", "rating", "notes", "id", "layout", *METRICS)


def rows(record, pool):
    for card in sorted(record["cards"], key=lambda c: c["slot"]):
        if card["type"] == "art":
            work = pool[card["id"]]
            yield {"pack_id": record["pack_id"], "revision": record["revision"], "slot": card["slot"],
                   **{k: work[k] for k in ("title", "id", "layout", *METRICS)}}


def summarize(paths):
    groups = {"keep": [], "drop": []}
    for path in paths:
        with path.open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                rating = row["rating"].lower().strip()
                if not rating:
                    continue
                if rating not in groups:
                    raise ValueError(f"{path}, slot {row['slot']}: expected keep, drop or blank")
                groups[rating].append(row)
    for rating, group in groups.items():
        print(rating, len(group))
        if group:
            for metric in METRICS:
                print(f"  mean {metric} {mean(float(r[metric]) for r in group):.3f}")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--pack", help="published pack ID (default latest)")
    mode.add_argument("--summary", type=Path, nargs="+", help="filled CSV files")
    args = ap.parse_args()
    if args.summary:
        return summarize(args.summary)
    records = pack.read_json(pack.STATE / "packs.json", [])
    record = next((p for p in reversed(records) if not args.pack or p["pack_id"] == args.pack), None)
    if not record:
        ap.error("no matching published pack")
    writer = csv.DictWriter(sys.stdout, fieldnames=FIELDS)
    writer.writeheader()
    writer.writerows(rows(record, pack.art_pool()))


if __name__ == "__main__":
    main()
