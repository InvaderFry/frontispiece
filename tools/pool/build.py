"""Grow the art pool (spec: Art pipeline).

    python -m tools.pool.build [--cache DIR] [--limit N]   # add new works from pool/queries.json
    python -m tools.pool.build --rerender [--cache DIR]    # redo every cached image
    python -m tools.pool.build --retag                     # theme tags and flags again
                                                           # (less skip.json's "wrong_themes")

For each candidate: screen, trim the paper, choose portrait or rotated-wide
layout, crop (slid toward detail) or fit whole, stretch contrast, dither, score,
tag, and de-duplicate with a perceptual hash. The dithered art region is saved
as pool/art/<id>.png (4 grays) and its record goes into pool/art.json. The
PNGs are a cache: the record keeps the image URL and crop box, so --rerender
rebuilds them after a change to dithering or layout.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
from datetime import date
from pathlib import Path

import numpy as np
from PIL import Image

from tools import config as cfgmod
from tools.pool import sources
from tools.render import dither as dith
from tools.render import frame

ROOT = cfgmod.ROOT
POOL = ROOT / "pool"
ART_DIR = POOL / "art"
ART_JSON = POOL / "art.json"
SKIP_JSON = POOL / "skip.json"
MIN_LONG_SIDE = 1000
DUPLICATE_DISTANCE = 6
Image.MAX_IMAGE_PIXELS = 400_000_000

REJECT = re.compile(r"\b(fragment|binding|book ?cover|label|textile sample|photograph of|verso|"
                    r"wallpaper|playing card|bookplate|trade card|ticket)\b", re.I)
# The Art Institute's search returns every kind of object; only flat works read as a card.
ARTIC_FLAT = re.compile(r"print|etching|engraving|woodcut|lithograph|drawing|painting|oil on|"
                        r"watercolor|gouache|pastel|chalk|graphite|\bink\b|aquatint|mezzotint|"
                        r"drypoint|screen|reproduction|\bpaper\b", re.I)
THEMES = {
    "winter": r"\bsnow|winter|\bice\b|skat|sleigh|frost|christmas|yule|blizzard",
    "botanical": r"botan|flower|\bplant|\brose|lily|lilies|tulip|fruit|\bleaf|leaves|blossom|iris|peony|chrysanthemum",
    "japanese-prints": r"woodblock print|ukiyo|\bjapan|hokusai|hiroshige|utagawa|kuniyoshi|hasui",
    "maps": r"\bmap\b|\bmaps\b|\bchart\b|atlas|plan of|\bplan de|\bpianta\b|\bcarte\b|\bkaart|\bkarte\b|"
            r"bird.s.eye view|\bgrundriss",
    # Lookaheads drop the misses seen in review: bird's-eye views, building-site cranes,
    # Eagle Wharf, hawk moths, "Swallow it", and "owl" inside bowl or howl.
    "birds": r"\bbirds?\b(?![’']s.eye)|\bowls?\b|heron|(?<!great |a big )\bcranes?\b(?!-like)|eagle(?! wharf)|"
             r"sparrow|\bhawks?\b(?! moth)|parrot|swallows?\b(?! it)|goose|geese|duck|rooster|cock\b|pheasant|"
             r"peacock|peahen|egret|stork|magpie|finch|pigeon|\bdoves?\b|woodpecker|kingfisher|\bwren|\bswans?\b|night.?jar|"
             r"\bgulls?\b|falcon|\bkites?\b|pelican|ostrich|flamingo|cuckoo|bunting|warbler|\bjay\b|\bcrows?\b|\braven",
    "woodcuts": r"woodcut",
    "astronomy": r"\bmoon|\bstars?\b|comet|eclipse|astronom|planet(?!\))|celestial|\bsun\b|\bnight\b(?! ?(?:scenes|life))",
    "architecture": r"cathedral|church|temple|palace|bridge|\bview of|architect|ruins|basilica|piazza|tower",
    "sea": r"\bships?\b|\bsea\b|harbou?r|\bboats?\b|coast|\bwaves?\b|sail|shore|ocean|fishing",
    "macabre": r"skelet|death|devil|witch|ghost|demon|skull|macabre|grave",
}
FLAGS = {
    "nudity": r"\bnude|naked|bather|bathing|venus|adam and eve|(?<!christmas )\beve\b|nymph",
    "violence": r"battle|\bwar\b|massacre|martyr|murder|execution|crucifi|slaughter|beheading|disasters of war|combat",
}


def slug_id(rec: dict) -> str:
    return f"{rec['source']}-{rec['source_id']}"


def load_json(path: Path, default):
    return json.loads(path.read_text()) if path.exists() else default


class Skip(Exception):
    """One work can't be had this time: its download failed or its file won't decode.
    Anything else (a cache or disk error, a rendering bug) stops the build."""


def download(url: str, cache: Path | None) -> bytes:
    if cache:
        f = cache / (hashlib.sha1(url.encode()).hexdigest() + ".img")
        if f.exists():
            return f.read_bytes()
    try:
        data = sources.get(url)
    except sources.NETWORK_ERRORS as e:
        raise Skip(e) from e
    if cache:
        cache.mkdir(parents=True, exist_ok=True)
        f.write_bytes(data)
    return data


def dhash(img: Image.Image) -> str:
    """64-bit difference hash: near-identical prints from two museums match."""
    g = np.asarray(img.convert("L").resize((9, 8), Image.LANCZOS), dtype=np.int16)
    bits = (g[:, 1:] > g[:, :-1]).ravel()
    return f"{int(''.join('1' if b else '0' for b in bits), 2):016x}"


def hamming(a: str, b: str) -> int:
    return (int(a, 16) ^ int(b, 16)).bit_count()


def is_flat(rec: dict) -> bool:
    """Prints, drawings and paintings; not vessels, coins, sculpture or textiles."""
    if rec["source"] != "artic":
        return True  # Cleveland is searched by type, LoC only for maps; Met works by hand
    return bool(ARTIC_FLAT.search((rec.get("keywords") or [""])[0]))


# Subjects that museum descriptions mention in passing (a crane on a building site, a dove
# in an Annunciation, "topographical" landscapes): matched on the title, medium and
# keywords only, never the description.
SUBJECT_THEMES = {"birds", "maps"}


def tags_for(rec: dict, wrong: dict | None = None) -> tuple[list[str], list[str]]:
    """Theme tags and content flags. `wrong` maps a work's id to themes a review found it
    doesn't show (skip.json's "wrong_themes"): its description named them in passing."""
    short = " ".join([rec["title"], rec["medium"]] + rec.get("keywords", []))
    text = short + " " + rec.get("alt", "")
    dropped = set((wrong or {}).get(slug_id(rec), []))
    themes = sorted(k for k, pat in THEMES.items() if k not in dropped
                    and re.search(pat, short if k in SUBJECT_THEMES else text, re.I))
    flags = sorted(k for k, pat in FLAGS.items() if re.search(pat, text, re.I))
    return themes, flags


def score(toned: Image.Image, indices: np.ndarray, fill: float) -> dict:
    g = np.asarray(toned, dtype=np.float64)
    contrast = min(1.0, g.std() / 64)
    levels = np.array([0, 85, 170, 255])[indices]
    balance = max(0.0, 1 - abs(levels.mean() - 160) / 160)
    total = 0.4 * contrast + 0.3 * balance + 0.3 * fill
    return {"score": round(total, 3), "contrast": round(contrast, 3),
            "balance": round(balance, 3), "fill": round(fill, 3)}


def render(rec: dict, img: Image.Image, cfg: dict) -> tuple[dict, Image.Image]:
    """Frame, tone and dither one work; returns updated render fields and the 4-gray image."""
    captions = cfg["display"]["art_captions"]
    if "box" in rec:  # rerender with the recorded crop
        box, layout, mode = tuple(rec["box"]), rec["layout"], rec["mode"]
        sub = img.crop(box)
        region_img, _ = frame.frame(sub, layout, mode, captions, box=(0, 0, sub.width, sub.height))
    else:
        trim = frame.trim_paper(img)
        sub = img.crop(trim)
        layout, mode = frame.choose_layout(sub.size, captions, cfg["art"]["allow_wide"])
        region_img, crop = frame.frame(sub, layout, mode, captions)
        box = (trim[0] + crop[0], trim[1] + crop[1], trim[0] + crop[2], trim[1] + crop[3])
    toned = frame.tone(region_img)
    method = rec.get("dither") or cfg["display"]["dither"]
    indices, _ = dith.dither(toned, method)
    out = Image.fromarray(np.array([0, 85, 170, 255], dtype=np.uint8)[indices], "L")
    fill = frame.fill(sub.width / sub.height, frame.regions(captions)[layout])
    fields = {"layout": layout, "mode": mode, "box": list(map(int, box)), "dither": method,
              "captions": captions, **score(toned, indices, fill)}
    return fields, out


def process(rec: dict, cfg: dict, cache: Path | None,
            wrong: dict | None = None) -> tuple[dict, Image.Image] | None:
    data = download(rec["image_url"], cache)
    try:  # decoding from memory: an OSError here is a bad file, not the disk
        img = Image.open(io.BytesIO(data))
        img.load()
    except (OSError, Image.DecompressionBombError) as e:
        raise Skip(e) from e
    if max(img.size) < MIN_LONG_SIDE:
        print(f"  skip {slug_id(rec)}: {img.size} too small")
        return None
    fields, out = render(rec, img.convert("L"), cfg)
    themes, flags = tags_for(rec, wrong)
    rec = {**rec, **fields, "id": slug_id(rec), "size": list(img.size), "themes": themes,
           "flags": flags, "phash": dhash(img)}
    rec.pop("source_size", None)
    return rec, out


def save(pool: list[dict]) -> None:
    pool.sort(key=lambda r: r["id"])
    ART_JSON.write_text(json.dumps(pool, indent=1, ensure_ascii=False) + "\n")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, help="keep downloaded images here")
    ap.add_argument("--rerender", action="store_true")
    ap.add_argument("--retag", action="store_true", help="recompute theme tags and flags from each record")
    ap.add_argument("--limit", type=int, help="stop after this many new works")
    ap.add_argument("--nga", type=Path, help="search only NGA open data in this directory")
    ap.add_argument("--query", help="NGA title words, e.g. 'snow winter skating'")
    args = ap.parse_args()
    if args.limit is not None and args.limit < 1:
        ap.error("--limit must be positive")
    if bool(args.nga) != bool(args.query) or (args.nga and (args.retag or args.rerender)):
        ap.error("use --nga and --query together for a new batch")
    cfg = cfgmod.load()
    ART_DIR.mkdir(parents=True, exist_ok=True)
    pool = load_json(ART_JSON, [])
    skip_file = load_json(SKIP_JSON, {})
    wrong = skip_file.get("wrong_themes", {})

    if args.retag:
        for rec in pool:
            themes, flags = tags_for(rec, wrong)
            if (themes, flags) != (rec.get("themes"), rec.get("flags")):
                print(f"{rec['id']}: themes {rec.get('themes')} → {themes}, flags {rec.get('flags')} → {flags}")
            rec["themes"], rec["flags"] = themes, flags
        return save(pool)

    if args.rerender:
        for i, rec in enumerate(pool):
            img = Image.open(io.BytesIO(download(rec["image_url"], args.cache))).convert("L")
            fields, out = render(rec, img, cfg)
            rec.update(fields)
            out.save(ART_DIR / f"{rec['id']}.png", optimize=True)
            print(f"{i + 1}/{len(pool)} {rec['id']} {rec['layout']}/{rec['mode']} {rec['score']}")
        return save(pool)

    remaining = cfg["art"].get("pool_target", 2000) - len(pool)
    if remaining <= 0:
        print(f"pool target reached ({len(pool)} works)")
        return
    limit = min(remaining, args.limit) if args.limit else remaining
    skip = set(skip_file.get("ids", []))
    have = {r["id"] for r in pool}
    titles = {(r["title"].lower(), r["artist"].lower()) for r in pool}
    queries = load_json(POOL / "queries.json", {})
    enabled = cfg["art"].get("sources", ["artic", "cleveland", "loc", "met"])
    candidates = []
    if args.nga:
        if "nga" not in enabled:
            ap.error("enable nga in art.sources")
        candidates = sources.nga(args.nga, args.query)
        enabled = []
    for source in ("artic", "cleveland", "loc"):
        if source not in enabled:
            continue
        for q in queries.get(source, []):
            try:
                if source == "loc":  # slow per-item lookups: skip works already decided
                    found = sources.loc(q["q"], q["limit"], known=have | skip)
                else:
                    found = getattr(sources, source)(q["q"], q["limit"])
            except sources.NETWORK_ERRORS as e:  # a museum refusing one search mustn't sink the run
                print(f"{source} “{q['q']}”: failed ({e}); skipped this time")
                continue
            print(f"{source} “{q['q']}”: {len(found)}")
            candidates += found
    if "met" in enabled:
        for oid in queries.get("met", []):
            try:
                r = sources.met(oid)
            except sources.NETWORK_ERRORS as e:
                print(f"met {oid}: failed ({e}); skipped this time")
                continue
            if r:
                candidates.append(r)
    added = 0
    retrieved = date.today().isoformat()
    for rec in candidates:
        rid = slug_id(rec)
        key = (rec["title"].lower(), rec["artist"].lower())
        if rid in have or rid in skip or key in titles:
            continue
        if REJECT.search(rec["title"] + " " + rec["medium"]):
            print(f"  skip {rid}: rejected by title/medium")
            continue
        if not is_flat(rec):
            print(f"  skip {rid}: not a flat work ({rec['keywords'][0]})")
            continue
        try:
            result = process({**rec, "retrieved": retrieved}, cfg, args.cache, wrong)
        # A download refused or cut off, or a file Pillow can't read or won't open (too many
        # pixels), skips one work. Cache, disk and rendering errors stop the build.
        except Skip as e:
            print(f"  skip {rid}: {e}")
            continue
        if not result:
            continue
        rec, out = result
        if rec["score"] < cfg["art"].get("min_score", 0):
            print(f"  skip {rid}: score {rec['score']} below art.min_score")
            continue
        dup = next((p for p in pool if hamming(p["phash"], rec["phash"]) <= DUPLICATE_DISTANCE), None)
        if dup:
            print(f"  skip {rid}: looks like {dup['id']}")
            continue
        out.save(ART_DIR / f"{rid}.png", optimize=True)
        pool.append(rec)
        have.add(rid)
        titles.add(key)
        added += 1
        print(f"+ {rid} {rec['layout']}/{rec['mode']} score {rec['score']} {rec['themes']} {rec['title'][:60]}")
        save(pool)
        if added >= limit:
            break
    save(pool)
    print(f"added {added}; pool has {len(pool)} works")


if __name__ == "__main__":
    main()
