"""Contact sheets for reviewing new art: python -m tools.pool.contact_sheet OUT_DIR [--since REF]

Works in pool/art.json that aren't in REF's (default HEAD) go on numbered sheets of 6 x 3
thumbnails, each labelled with its number, id, themes, flags and title; OUT_DIR/index.json maps
numbers to ids. Review each sheet, then add bad works to pool/skip.json ("ids") and wrong theme
tags to its "wrong_themes", remove dropped works from pool/art.json and pool/art/, and run
`python -m tools.pool.build --retag`.
"""
import argparse
import json
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw

from tools.pool.build import ART_DIR, ART_JSON

COLS, ROWS, TW, TH, LH = 6, 3, 240, 372, 34


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--since", default="HEAD", help="git ref whose pool counts as already reviewed")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    old = {w["id"] for w in json.loads(subprocess.check_output(["git", "show", f"{args.since}:pool/art.json"]))}
    new = [w for w in json.loads(ART_JSON.read_text()) if w["id"] not in old]
    index = {}
    per = COLS * ROWS
    for p in range(0, len(new), per):
        sheet = Image.new("L", (COLS * TW, ROWS * (TH + LH)), 255)
        d = ImageDraw.Draw(sheet)
        for i, w in enumerate(new[p:p + per]):
            n = p + i
            index[n] = w["id"]
            im = Image.open(ART_DIR / f"{w['id']}.png")
            im.thumbnail((TW - 6, TH - 6))
            x, y = (i % COLS) * TW, (i // COLS) * (TH + LH)
            sheet.paste(im, (x + 3, y + 3))
            d.text((x + 4, y + TH), f"{n} {w['id']}", fill=0)
            d.text((x + 4, y + TH + 12), (",".join(w["themes"]) + " " + ",".join(w["flags"]))[:40], fill=0)
            d.text((x + 4, y + TH + 22), w["title"].encode("ascii", "replace").decode()[:38], fill=80)
        sheet.save(args.out / f"sheet{p // per:02d}.png")
    (args.out / "index.json").write_text(json.dumps(index, indent=0))
    print(f"{len(new)} new works on {-(-len(new) // per)} sheets in {args.out}")


if __name__ == "__main__":
    main()
