"""Build the Phase 0 test site for GitHub Pages.

    python -m tools.phase0_site --base-url https://invaderfry.github.io/frontispiece/ out/site

Writes:
  catalog.json            test packs A (3), B (3), 28, 42 and 63 cards
  test-64.json            isolated catalog with one 64-card pack (expected to be rejected)
  packs/<id>/fp-NNN.bmp   numbered test cards
  packs/<id>/frontispiece.json
  index.html              plain list of what is served
"""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from tools.render import bmp_encoder as enc

W, H = enc.WIDTH, enc.HEIGHT
SCHEMA_VERSION = 1

# (pack id, label, card count, catalog file)
TEST_PACKS = [
    ("p0-a3", "Phase 0 · pack A · 3 cards", 3, "catalog.json"),
    ("p0-b3", "Phase 0 · pack B · 3 cards (replaces A)", 3, "catalog.json"),
    ("p0-28", "Phase 0 · 28 cards (Light)", 28, "catalog.json"),
    ("p0-42", "Phase 0 · 42 cards (Standard)", 42, "catalog.json"),
    ("p0-63", "Phase 0 · 63 cards (limit)", 63, "catalog.json"),
    ("p0-64", "Phase 0 · 64 cards (should be rejected)", 64, "test-64.json"),
]

BAKEOFF = ("p0-dither", "Phase 0 · dithering bake-off · 40 cards", "catalog.json")


def test_card(pack_label: str, pack_id: str, n: int, total: int) -> Image.Image:
    """A numbered card: big number, pack name, and the four grays as bars."""
    img = Image.new("L", (W, H), 255)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W - 1, H - 1], outline=0, width=4)
    d.text((32, 32), "FRONTISPIECE · PHASE 0", fill=0, font_size=22)
    d.text((32, 70), pack_id.upper(), fill=0, font_size=30)
    d.text((W // 2, 300), f"{n}", fill=0, font_size=180, anchor="mm")
    d.text((W // 2, 420), f"of {total}", fill=0, font_size=40, anchor="mm")
    d.multiline_text((32, 480), pack_label, fill=0, font_size=20)
    for i, g in enumerate(enc.PALETTES[2]):
        x0 = 32 + i * 104
        d.rectangle([x0, 560, x0 + 96, 740], fill=g, outline=0, width=2)
        d.text((x0 + 48, 760), str(g), fill=0, font_size=18, anchor="mm")
    return img


def numbered_cards(label: str, pack_id: str, count: int):
    for n in range(1, count + 1):
        yield enc.encode_image(test_card(label, pack_id, n, count), 2), 2


def build_pack(site: Path, base_url: str, pack_id: str, label: str, card_data,
               built: str) -> dict:
    """card_data yields (bmp bytes, bit depth) in card order."""
    pack_dir = site / "packs" / pack_id
    pack_dir.mkdir(parents=True, exist_ok=True)
    cards = []
    for n, (data, depth) in enumerate(card_data, 1):
        name = f"fp-{n:03d}.bmp"
        enc.validate(data, depth)
        (pack_dir / name).write_bytes(data)
        cards.append({"file": name, "sha256": hashlib.sha256(data).hexdigest()})
    meta = {
        "schema_version": SCHEMA_VERSION,
        "pack_id": pack_id,
        "revision": 1,
        "built": built,
        "from": None,
        "to": None,
        "theme": "phase0-test",
        "card_count": len(cards),
        "cards": cards,
    }
    (pack_dir / "frontispiece.json").write_text(json.dumps(meta, indent=1) + "\n")
    return {
        "id": pack_id,
        "title": label,
        "author": f"{len(cards)} cards · built {built[:10]}",
        "description": "Phase 0 test pack. Installs into /.sleep/.",
        "base": f"{base_url}packs/{pack_id}/",
        # frontispiece.json last: the firmware swaps files in list order.
        "files": [c["file"] for c in cards] + ["frontispiece.json"],
    }


BAKEOFF_SHORT = {"none": "1-none", "atkinson": "2-atkinson",
                 "floyd-steinberg": "3-floyd", "mono": "4-mono"}


def write_bakeoff_folder(site: Path, rendered) -> None:
    """Named copies for browsing in order: bakeoff/01-2-atkinson.bmp etc., plus a zip.

    Unzipped into a visible SD folder, the file viewer lists each image's four
    methods side by side instead of the sleep screen's shuffle.
    """
    import zipfile
    folder = site / "bakeoff"
    folder.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(site / "bakeoff.zip", "w", zipfile.ZIP_DEFLATED) as zf:
        for n, method, data in rendered:
            name = f"{n:02d}-{BAKEOFF_SHORT[method]}.bmp"
            (folder / name).write_bytes(data)
            zf.writestr(f"frontispiece-bakeoff/{name}", data)


def build(site: Path, base_url: str, bakeoff: bool = True) -> None:
    if not base_url.endswith("/"):
        base_url += "/"
    built = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    catalogs: dict[str, list] = {}
    for pack_id, label, count, catalog in TEST_PACKS:
        catalogs.setdefault(catalog, []).append(
            build_pack(site, base_url, pack_id, label,
                       numbered_cards(label, pack_id, count), built))
    if bakeoff:
        from tools.bakeoff import cards as bakeoff_cards
        pack_id, label, catalog = BAKEOFF
        rendered = list(bakeoff_cards())
        catalogs[catalog].append(build_pack(
            site, base_url, pack_id, label,
            ((data, 1 if method == "mono" else 2) for _, method, data in rendered),
            built))
        write_bakeoff_folder(site, rendered)
    for name, items in catalogs.items():
        (site / name).write_text(json.dumps({"items": items}, separators=(",", ":")))
    rows = "".join(f"<li>{i['title']} — <a href='packs/{i['id']}/frontispiece.json'>metadata</a></li>"
                   for items in catalogs.values() for i in items)
    (site / "index.html").write_text(
        f"<!DOCTYPE html><meta charset=utf-8><title>Frontispiece</title>"
        f"<h1>Frontispiece · Phase 0</h1><p>Built {built}</p><ul>{rows}</ul>"
        f"<p><a href='bakeoff.zip'>Bake-off cards as a zip</a> (unzip to the SD card root)</p>")
    (site / ".nojekyll").write_text("")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--base-url", required=True)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    build(args.out, args.base_url)
    print(f"site written to {args.out}/")


if __name__ == "__main__":
    main()
