"""Draft, publish, verify and reconcile packs (spec: Repo layout → Pipeline).

    python -m tools.publish reconcile --base-url URL   # before every run
    python -m tools.publish draft                      # Thursday: write state/draft.json
    python -m tools.publish stage [--revise]           # Saturday: draft + vetoes → state/staged.json
    python -m tools.publish verify --base-url URL --site out/site
    python -m tools.publish record                     # after a verified deploy
    python -m tools.publish preview --base-url URL     # is the draft's preview live?
    python -m tools.publish matches-live --base-url URL --site DIR  # is DIR the live site?

Usage history (state/art_usage.json, state/text_usage.json) and state/packs.json
change only in `record` (after verification) or in a reconcile repair.
Each command prints `action=...` lines for $GITHUB_OUTPUT.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from tools import config as cfgmod
from tools import pack as P

STAGED = P.STATE / "staged.json"
DRAFT = P.STATE / "draft.json"
PACKS = P.STATE / "packs.json"
EXIT_NOTHING_TO_DO = 3


def output(**kv) -> None:
    for k, v in kv.items():
        print(f"{k}={v}")
        if os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a") as fh:
                fh.write(f"{k}={v}\n")


def local_today(cfg: dict) -> date:
    return datetime.now(ZoneInfo(cfg["timezone"])).date()


def fetch(url: str, tries: int = 1, wait: float = 20) -> bytes | None:
    """GET with a cache-busting query; None on 404."""
    sep = "&" if "?" in url else "?"
    for attempt in range(tries):
        try:
            req = urllib.request.Request(f"{url}{sep}t={time.time_ns()}", headers={"Cache-Control": "no-cache"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if attempt == tries - 1:
                raise
        except urllib.error.URLError:
            if attempt == tries - 1:
                raise
        time.sleep(wait)
    return None


def record_usage(p: dict) -> None:
    art = P.read_json(P.STATE / "art_usage.json", {})
    text = P.read_json(P.STATE / "text_usage.json", {})
    for c in p["cards"]:
        if c["type"] == "calendar":
            continue
        book = art if c["type"] == "art" else text.setdefault(c["type"], {})
        dates = book.setdefault(c["id"], [])
        if p["start"] not in dates:
            dates.append(p["start"])
            dates.sort()
    P.write_json(P.STATE / "art_usage.json", dict(sorted(art.items())))
    P.write_json(P.STATE / "text_usage.json", {k: dict(sorted(v.items())) for k, v in sorted(text.items())})


def add_pack(p: dict) -> None:
    packs = [x for x in P.read_json(PACKS, []) if x["pack_id"] != p["pack_id"]] + [p]
    P.write_json(PACKS, sorted(packs, key=lambda x: x["pack_id"]))


# ---------------------------------------------------------------- commands

def cmd_draft(args, cfg) -> int:
    today = date.fromisoformat(args.today) if args.today else local_today(cfg)
    start = P.next_pack_start(today)
    published = P.read_json(PACKS, [])
    cover = P.covering(start, published)
    if cover:
        output(action="skip", pack_id=start.isoformat())
        print(f"{start} is in published pack {cover['pack_id']} (through {cover['end']}); nothing to draft")
        return EXIT_NOTHING_TO_DO
    existing = P.read_json(DRAFT, None)
    if existing and existing["pack_id"] == start.isoformat() and not args.force:
        output(action="skip", pack_id=start.isoformat())
        print(f"{start} is already drafted (use --force to redraft)")
        return EXIT_NOTHING_TO_DO
    record = P.select(cfg, start, published, today)
    P.write_json(DRAFT, record)
    output(action="drafted", pack_id=record["pack_id"])
    for c in record["cards"]:
        print(f"  {c['slot']:2d} {c['type']:8s} {c['id']}")
    return 0


def cmd_stage(args, cfg) -> int:
    """Pick what to publish: the unpublished draft if it hasn't ended, else a fresh draft for
    the coming Sunday. With --revise, the newest published pack gets a new revision."""
    today = date.fromisoformat(args.today) if args.today else local_today(cfg)
    published = P.read_json(PACKS, [])
    done = {p["pack_id"] for p in published}
    draft = P.read_json(DRAFT, None)
    if args.revise:
        if not published:
            print("nothing published to revise")
            return EXIT_NOTHING_TO_DO
        # A revision picks up today's renderer, art cache and render settings.
        target = json.loads(json.dumps({k: v for k, v in published[-1].items() if k not in ("published", "display")}))
        target["revision"] += 1
        target["source_commit"] = P.source_commit()
        target["renderer_version"] = P.C.RENDERER_VERSION
        target["config_hash"] = cfgmod.config_hash(cfg)
        target["render"] = P.render_settings(cfg)
    elif draft and draft["pack_id"] not in done and date.fromisoformat(draft["end"]) >= today:
        target = draft
    else:
        # On a Sunday (the backup run) the only pack to publish is the one starting today;
        # next week's waits for its own Saturday.
        start = today if today.weekday() == 6 else P.next_pack_start(today)
        cover = P.covering(start, published)
        if cover:
            output(action="skip", pack_id=start.isoformat())
            print(f"{start} is in published pack {cover['pack_id']} (through {cover['end']}); "
                  "use --revise to change it")
            return EXIT_NOTHING_TO_DO
        print("no current draft; drafting now")
        target = P.select(cfg, start, published, today)
    target, swapped = P.apply_vetoes(target, cfg)
    for line in swapped:
        print(f"  veto: {line}")
    P.seal(target, cfg)  # pins render settings and card checksums for every later rebuild
    target["published"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    P.write_json(STAGED, target)
    output(action="staged", pack_id=target["pack_id"], revision=target["revision"])
    return 0


def cmd_verify(args, cfg) -> int:
    """Compare the live catalog, the current pack's metadata and one card with what was built."""
    base = args.base_url.rstrip("/") + "/"
    built_catalog = json.loads((args.site / "catalog.json").read_text())
    if not built_catalog["items"]:
        print("empty catalog; nothing to verify")
        return 0
    pack_id = built_catalog["items"][0]["id"]
    checks = ["catalog.json", f"packs/{pack_id}/frontispiece.json"]
    meta = json.loads((args.site / checks[1]).read_text())
    checks.append(f"packs/{pack_id}/{meta['cards'][len(meta['cards']) // 2]['file']}")
    for attempt in range(args.tries):
        bad = []
        for path in checks:
            try:
                live = fetch(base + path)
            except Exception as e:  # noqa: BLE001 - any network error is a failed check
                live = None
                print(f"  {path}: {e}")
            if live != (args.site / path).read_bytes():
                bad.append(path)
        if not bad:
            print(f"verified {pack_id}: " + ", ".join(checks))
            output(verified="true")
            return 0
        print(f"attempt {attempt + 1}: mismatch in {', '.join(bad)}")
        time.sleep(args.wait)
    output(verified="false")
    return 1


def cmd_record(args, cfg) -> int:
    staged = P.read_json(STAGED, None)
    if not staged:
        print("nothing staged")
        return EXIT_NOTHING_TO_DO
    add_pack(staged)
    record_usage(staged)
    draft = P.read_json(DRAFT, None)
    if draft and draft["pack_id"] <= staged["pack_id"]:
        DRAFT.unlink()
    STAGED.unlink()
    output(action="recorded", pack_id=staged["pack_id"], revision=staged["revision"])
    return 0


def live_pack(base: str) -> dict | None:
    """The live current pack's metadata, or None (missing, or a Phase 0 test pack)."""
    raw = fetch(base + "catalog.json", tries=3)
    if not raw:
        return None
    items = json.loads(raw).get("items") or []
    if not items:
        return None
    meta_raw = fetch(f"{base}packs/{items[0]['id']}/frontispiece.json", tries=3)
    if not meta_raw:
        return None
    meta = json.loads(meta_raw)
    if meta.get("schema_version", 1) < 2:
        return None
    meta["_catalog_files"] = items[0].get("files")  # for manifest_problems; not part of the manifest
    return meta


def live_published(base: str, meta: dict) -> str | None:
    """The live site's publish time for this pack (status.json), or None."""
    try:
        raw = fetch(base + "status.json", tries=3)
        status = json.loads(raw) if raw else {}
    except Exception:  # noqa: BLE001 - a missing time is fine; the record is what matters
        return None
    cur = status.get("current") or {}
    if (cur.get("pack_id"), cur.get("revision")) != (meta["pack_id"], meta["revision"]):
        return None
    return status.get("last_published")


def repaired_record(meta: dict, published: str | None) -> dict:
    rec = {
        "pack_id": meta["pack_id"], "revision": meta["revision"],
        "start": meta["from"], "end": meta["to"], "theme": meta.get("theme"), "forced": None,
        "built": meta["built"], "config_hash": meta["config_hash"],
        "renderer_version": meta["renderer_version"], "source_commit": "unknown (repaired from the live pack)",
        "published": published,
        "cards": [{"slot": int(c["file"][3:6]), "type": c["type"], "id": c["id"], "sha256": c["sha256"]}
                  for c in meta["cards"]],
    }
    if meta.get("render"):
        rec["render"] = meta["render"]
    return rec


def live_file_mismatches(base: str, meta: dict) -> list[str]:
    """Live card files whose sha256 isn't the one in the live manifest."""
    bad = []
    for c in meta["cards"]:
        data = fetch(f"{base}packs/{meta['pack_id']}/{c['file']}", tries=3)
        if data is None or hashlib.sha256(data).hexdigest() != c["sha256"]:
            bad.append(c["file"])
    return bad


def manifest_problems(base: str, meta: dict, expected_cards: int | None = None) -> list[str]:
    """Why a live pack can't be trusted as a whole pack (empty when it can): its declared
    count, slots fp-001 to fp-NNN in order, the catalog's file list, the expected card
    count, and every card file against its sha256. Both repair paths use this."""
    cards = meta.get("cards") or []
    probs = []
    if not cards:
        probs.append("the manifest lists no cards")
    if meta.get("card_count") != len(cards):
        probs.append(f"the manifest declares {meta.get('card_count')} cards but lists {len(cards)}")
    if expected_cards is not None and len(cards) != expected_cards:
        probs.append(f"{len(cards)} cards where the record has {expected_cards}")
    if any(not all(c.get(k) for k in ("file", "sha256", "type", "id")) for c in cards):
        probs.append("a card entry lacks its file, sha256, type or id")
        return probs
    files = [c["file"] for c in cards]
    if files != [f"fp-{n:03d}.bmp" for n in range(1, len(cards) + 1)]:
        probs.append("the cards aren't fp-001 to fp-%03d, each once and in order" % len(cards))
    if meta.get("_catalog_files") != files + ["frontispiece.json"]:
        probs.append("the catalog lists other files than the manifest")
    if not probs:
        probs += [f"{f} is missing or differs from its sha256" for f in live_file_mismatches(base, meta)]
    return probs


def cmd_matches_live(args, cfg) -> int:
    """Exit 0 if a saved site is the one live now: same status.json (it carries the build
    time), catalog.json and current pack manifest. publish-pack's rollback uses this to
    pick the saved artifact; a run's conclusion doesn't say what is live."""
    base = args.base_url.rstrip("/") + "/"
    paths = ["status.json", "catalog.json"]
    try:
        items = json.loads((args.site / "catalog.json").read_text()).get("items") or []
    except (OSError, ValueError):
        print(f"{args.site} has no readable catalog.json")
        return 1
    if items:
        paths.append(f"packs/{items[0]['id']}/frontispiece.json")
    for path in paths:
        local = args.site / path
        live = fetch(base + path, tries=3)
        if live is None or not local.is_file() or local.read_bytes() != live:
            print(f"{args.site}: {path} differs from the live site")
            return 1
    print(f"{args.site} is the live site ({', '.join(paths)} match)")
    return 0


def revised_record(rec: dict, meta: dict, published: str | None) -> dict:
    """The recorded pack moved on to the live revision (theme, force and history kept)."""
    live = repaired_record(meta, published)
    out = {**rec, **{k: live[k] for k in ("revision", "built", "config_hash", "renderer_version",
                                           "published", "cards")}}
    out["source_commit"] = live["source_commit"]
    if "render" in live:
        out["render"] = live["render"]
    return out


def cmd_reconcile(args, cfg) -> int:
    base = args.base_url.rstrip("/") + "/"
    meta = live_pack(base)
    packs = P.read_json(PACKS, [])
    if meta is None:
        output(action="ok", live="none")
        print("no Frontispiece pack live yet" + (" (records exist; the next deploy restores it)" if packs else ""))
        return 0
    rec = next((p for p in packs if p["pack_id"] == meta["pack_id"]), None)
    if rec is None:
        probs = manifest_problems(base, meta)
        if probs:
            output(action="stop", live=meta["pack_id"])
            print(f"live pack {meta['pack_id']} isn't recorded and isn't whole ({'; '.join(probs)}); "
                  "not repairing", file=sys.stderr)
            return 1
        r = repaired_record(meta, live_published(base, meta))
        add_pack(r)
        record_usage(r)
        output(action="repaired", live=meta["pack_id"])
        print(f"live pack {meta['pack_id']} wasn't recorded; usage history repaired from it")
        return 0
    if meta["revision"] == rec["revision"] + 1 and rec is packs[-1]:
        # A revision deployed and verified, but its state commit was lost. Repair only if
        # the revision is whole: as many cards as the record, every one matching.
        probs = manifest_problems(base, meta, expected_cards=len(rec["cards"]))
        if probs:
            output(action="stop", live=meta["pack_id"])
            print(f"live pack {meta['pack_id']} r{meta['revision']} isn't recorded and isn't whole "
                  f"({'; '.join(probs)}); not repairing", file=sys.stderr)
            return 1
        r = revised_record(rec, meta, live_published(base, meta))
        add_pack(r)
        record_usage(r)
        output(action="repaired", live=meta["pack_id"])
        print(f"live pack {meta['pack_id']} r{meta['revision']} wasn't recorded (r{rec['revision']} was); "
              "record and usage repaired from it")
        return 0
    live_ids = [(int(c["file"][3:6]), c["type"], c["id"]) for c in meta["cards"]]
    rec_ids = [(c["slot"], c["type"], c["id"]) for c in rec["cards"]]
    if rec["revision"] != meta["revision"] or live_ids != rec_ids:
        output(action="stop", live=meta["pack_id"])
        print(f"live pack {meta['pack_id']} r{meta['revision']} differs from the record "
              f"r{rec['revision']}; a change needs a new revision (publish with revise)", file=sys.stderr)
        return 1
    rec_sha = {c["slot"]: c.get("sha256") for c in rec["cards"]}
    differ = [str(slot) for slot, _, _ in live_ids
              if rec_sha.get(slot) and next(c["sha256"] for c in meta["cards"]
                                            if int(c["file"][3:6]) == slot) != rec_sha[slot]]
    if differ:
        output(action="stop", live=meta["pack_id"])
        print(f"live pack {meta['pack_id']} r{meta['revision']} has other checksums than the record on "
              f"cards {', '.join(differ)}", file=sys.stderr)
        return 1
    if rec is not packs[-1]:
        output(action="stop", live=meta["pack_id"])
        print(f"live pack {meta['pack_id']} is older than the newest record {packs[-1]['pack_id']}", file=sys.stderr)
        return 1
    output(action="ok", live=meta["pack_id"])
    print(f"live pack {meta['pack_id']} r{meta['revision']} matches the record")
    return 0


def cmd_preview(args, cfg) -> int:
    """deploy=true when there is an unpublished draft whose preview isn't live yet
    (Thursday's deploy failed, say), so the Friday backup deploys it."""
    draft = P.read_json(DRAFT, None)
    published = {p["pack_id"] for p in P.read_json(PACKS, [])}
    if not draft or draft["pack_id"] in published:
        output(deploy="false")
        return 0
    raw = fetch(args.base_url.rstrip("/") + "/status.json", tries=3)
    live = (json.loads(raw) if raw else {}).get("draft")
    need = live != P.draft_marker(draft)
    output(deploy=str(need).lower())
    print(f"draft {draft['pack_id']} preview " + ("isn't live; deploying it" if need else "is live"))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("draft", "stage"):
        s = sub.add_parser(name)
        s.add_argument("--today", help="YYYY-MM-DD (default: today in config.json's time zone)")
        if name == "draft":
            s.add_argument("--force", action="store_true", help="redraft even if a draft exists")
        if name == "stage":
            s.add_argument("--revise", action="store_true", help="republish an already published pack")
    v = sub.add_parser("verify")
    v.add_argument("--base-url", required=True)
    v.add_argument("--site", type=lambda s: __import__("pathlib").Path(s), required=True)
    v.add_argument("--tries", type=int, default=6)
    v.add_argument("--wait", type=float, default=30)
    sub.add_parser("record")
    r = sub.add_parser("reconcile")
    r.add_argument("--base-url", required=True)
    pv = sub.add_parser("preview")
    pv.add_argument("--base-url", required=True)
    ml = sub.add_parser("matches-live")
    ml.add_argument("--base-url", required=True)
    ml.add_argument("--site", type=lambda s: __import__("pathlib").Path(s), required=True)
    args = ap.parse_args()
    try:
        cfg = cfgmod.load()
    except cfgmod.ConfigError as e:
        print(f"config error: {e}", file=sys.stderr)
        return 2
    try:
        return globals()[f"cmd_{args.cmd.replace('-', '_')}"](args, cfg)
    except P.PackError as e:
        print(f"pack error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
