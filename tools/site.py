"""Assemble the GitHub Pages site (spec: Repo layout → What GitHub Pages serves).

    python -m tools.site --base-url https://invaderfry.github.io/frontispiece/ out/site [--staged state/staged.json]

The site is rebuilt in full on every deploy from state/packs.json (published
packs), an optional staged pack (being published right now) and
state/draft.json (preview only). Old BMPs are never stored: packs are re-rendered
from the recorded IDs and render settings, and the catalog packs are checked
against the sha256 recorded at publish time. If the current pack would change, the
build stops (publish a new revision); if an earlier pack would, it leaves the
catalog rather than offering different cards under its old revision.

  catalog.json                 reader catalog: current pack and up to three earlier ones
  status.json                  current pack ID and revision, for the phone page
  packs/<id>/fp-NNN.bmp        cards of the packs in the catalog
  packs/<id>/frontispiece.json pack metadata, installed last
  gallery/                     every published pack, newest first
  gallery/<id>/NN.png          numbered previews (the footer number)
  draft/                       draft contact sheet until it is published
  credits/                     attribution for every card shown
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from tools import config as cfgmod
from tools import pack as P
from tools.render.cards import long_range, short_range, theme_name

SCHEMA_VERSION = 2
OVERDUE_DAYS = 9
CATALOG_PACKS = 4  # the current pack and the three before it
PREVIEW_SCALE = 0.5


def esc(s) -> str:
    return html.escape(str(s), quote=True)


def published_packs(staged: dict | None) -> list[dict]:
    packs = P.read_json(P.STATE / "packs.json", [])
    if staged:
        packs = [p for p in packs if p["pack_id"] != staged["pack_id"]] + [staged]
    return sorted(packs, key=lambda p: p["pack_id"])


def pack_label(p: dict, previous: bool = False) -> str:
    a, b = date.fromisoformat(p["start"]), date.fromisoformat(p["end"])
    rng = short_range(a, b).title().replace("–", "–")
    if previous:
        return f"{rng} · earlier pack"
    parts = [rng] + ([theme_name(p["theme"])] if p.get("theme") else []) + [f"{len(p['cards'])} cards"]
    return " · ".join(parts)


def metadata(p: dict, card_files: list[dict], cfg: dict) -> dict:
    return {
        "schema_version": SCHEMA_VERSION,
        "pack_id": p["pack_id"], "revision": p["revision"],
        "from": p["start"], "to": p["end"], "theme": p.get("theme"),
        "built": p["built"], "card_count": len(card_files),
        "renderer_version": p["renderer_version"], "config_hash": p["config_hash"],
        "render": P.settings(p, cfg),
        "cards": card_files,
    }


def write_pack(site: Path, base_url: str, p: dict, cfg: dict, previous: bool,
               leftover_from: int = 0, current_count: int = 0) -> dict | None:
    """Cards + frontispiece.json for one pack; returns its catalog item, or None when the
    previous pack can no longer be rebuilt as published."""
    try:
        rendered, changed = P.changed_cards(p, cfg)
    except KeyError as e:
        if not previous:
            raise
        print(f"warning: pack {p['pack_id']} uses {e}, no longer in the pool; leaving it out of the catalog")
        return None
    if changed:
        what = (f"pack {p['pack_id']} r{p['revision']} would change on cards {', '.join(map(str, changed))} "
                "(renderer or art cache differs from when it was published)")
        if previous:
            print(f"warning: {what}; leaving it out of the catalog")
            return None
        raise P.PackError(f"{what}. Run publish-pack with revise to publish it as revision "
                          f"{p['revision'] + 1}, or undo the change.")
    d = site / "packs" / p["pack_id"]
    d.mkdir(parents=True, exist_ok=True)
    files = []
    for c, data in rendered:
        name = f"fp-{c['slot']:03d}.bmp"
        (d / name).write_bytes(data)
        files.append({"file": name, "sha256": hashlib.sha256(data).hexdigest(), "type": c["type"], "id": c["id"]})
    if len(files) > cfgmod.NATIVE_LIMIT:
        raise P.PackError(f"{p['pack_id']} has {len(files)} cards; the catalog allows {cfgmod.NATIVE_LIMIT}")
    (d / "frontispiece.json").write_text(json.dumps(metadata(p, files, cfg), indent=1) + "\n")
    a, b = date.fromisoformat(p["start"]), date.fromisoformat(p["end"])
    return {
        "id": p["pack_id"],
        "title": pack_label(p, previous),
        "author": f"{len(files)} cards · built {p['built']}" + (f" · rev {p['revision']}" if p["revision"] > 1 else ""),
        "description": (f"{long_range(a, b)}. Installing replaces the Frontispiece cards in /.sleep/."
                        + (" Reinstall this to roll back." if previous else "")
                        # Bundles only add and replace files, so a smaller pack leaves the higher slots.
                        + (f" The current pack has {current_count} cards, so fp-{len(files) + 1:03d} to"
                           f" fp-{current_count:03d} stay in the rotation unless you delete them from /.sleep/."
                           if current_count > len(files) else "")
                        + (f" An earlier pack had {leftover_from} cards: if you installed it, delete fp-{len(files) + 1:03d}"
                           f" to fp-{leftover_from:03d} from /.sleep/ on a computer, or they stay in the rotation."
                           if leftover_from > len(files) else "")),
        "base": f"{base_url}packs/{p['pack_id']}/",
        # frontispiece.json last: the firmware swaps files in list order.
        "files": [f["file"] for f in files] + ["frontispiece.json"],
    }


PAGE = """<!DOCTYPE html><html lang=en><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>{title}</title>
<style>
body{{font:16px/1.5 Georgia,serif;margin:0 auto;max-width:1100px;padding:16px;color:#111;background:#fafaf7}}
a{{color:#111}} h1{{font-weight:normal;margin:.2em 0}} .muted{{color:#555}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,1fr));gap:16px}}
.grid figure{{margin:0}} .grid img{{width:100%;border:1px solid #ccc;background:#fff;image-rendering:auto}}
figcaption{{font-size:13px;line-height:1.3}} code.id{{font-size:11px;color:#555;user-select:all}} .warn{{background:#fff3cd;padding:8px 12px;border:1px solid #e0c060}}
nav a{{margin-right:1em}} li{{margin:.3em 0}}
</style>
<nav><a href="{root}">Frontispiece</a><a href="{root}gallery/">Gallery</a><a href="{root}credits/">Credits</a></nav>
{body}</html>
"""


def page(path: Path, title: str, body: str, root: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(PAGE.format(title=esc(title), body=body, root=root))


def card_link(card: dict) -> str | None:
    rec = P.item(card["type"], card["id"])
    return rec.get("url") or rec.get("source_url")


def write_previews(d: Path, p: dict, cfg: dict) -> list[str]:
    """NN.png previews plus figure HTML for each card. A card whose item has left the
    pool since (old gallery packs only) is listed without a preview."""
    from PIL import Image

    from tools.render.bmp_encoder import quantize_to_indices

    d.mkdir(parents=True, exist_ok=True)
    figs = []
    for c in p["cards"]:
        try:
            rec = P.item(c["type"], c["id"])
        except KeyError:
            figs.append(f"<figure><figcaption><b>{c['slot']}</b> · {esc(c['type'])} {esc(c['id'])} "
                        f"(no longer in the pool)</figcaption></figure>")
            continue
        img = P.render_one(c["type"], rec, P.context(p, c["slot"], cfg), P.settings(p, cfg))
        gray = Image.fromarray((quantize_to_indices(img, 2) * 85).astype("uint8"), "L")
        small = gray.resize((round(480 * PREVIEW_SCALE), round(800 * PREVIEW_SCALE)), Image.LANCZOS)
        name = f"{c['slot']:02d}.png"
        small.quantize(colors=16).save(d / name, optimize=True)
        label = esc(P.card_title(c))
        link = card_link(c)
        cap = (f"<b>{c['slot']}</b> · {esc(c['type'])}: " + (f"<a href='{esc(link)}'>{label}</a>" if link else label)
               + (f"<br><code class=id>{esc(c['id'])}</code>" if c["type"] != "calendar" else ""))
        figs.append(f"<figure><a href='{name}'><img src='{name}' alt='Card {c['slot']}' loading=lazy></a>"
                    f"<figcaption>{cap}</figcaption></figure>")
    return figs


def credits_rows(packs: list[dict]) -> list[str]:
    seen, rows = set(), []
    for p in reversed(packs):
        for c in p["cards"]:
            if c["type"] == "calendar" or (c["type"], c["id"]) in seen:
                continue
            seen.add((c["type"], c["id"]))
            try:
                rec = P.item(c["type"], c["id"])
            except KeyError:
                continue
            link = card_link(c)
            if c["type"] == "art":
                text = f"{rec['title']}, {rec['artist']}, {rec['date']}. {rec['museum']}, {rec['license']}."
            elif c["type"] == "quote":
                text = f"{rec['author']}, {rec['work']} ({rec['year']}). Public domain."
            elif c["type"] == "word":
                text = f"“{rec['word']}”: {rec['source']}, {rec['license']}."
            else:
                text = f"{rec['heading']} ({rec['year']}): {rec['attribution']}, {rec['license']}, shortened."
            rows.append(f"<li>{esc(text)}" + (f" <a href='{esc(link)}'>Source</a>" if link else "") + "</li>")
    return rows


def build(site: Path, base_url: str, staged: dict | None = None, now: datetime | None = None,
          cfg: dict | None = None) -> dict:
    if not base_url.endswith("/"):
        base_url += "/"
    cfg = cfg or cfgmod.load()
    now = now or datetime.now(timezone.utc)
    site.mkdir(parents=True, exist_ok=True)
    (site / ".nojekyll").write_text("")
    packs = published_packs(staged)
    items = []
    shown_packs = packs[-CATALOG_PACKS:][::-1]  # newest first
    if shown_packs:
        cur = len(shown_packs[0]["cards"])
        leftover = max((len(p["cards"]) for p in shown_packs[1:]), default=0)
        items.append(write_pack(site, base_url, shown_packs[0], cfg, previous=False, leftover_from=leftover))
        for p in shown_packs[1:]:
            if prev := write_pack(site, base_url, p, cfg, previous=True, current_count=cur):
                items.append(prev)
    (site / "catalog.json").write_text(json.dumps({"items": items}, separators=(",", ":"), ensure_ascii=False))
    current = packs[-1] if packs else None
    draft = P.read_json(P.STATE / "draft.json", None)
    status = {
        "built": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "current": {k: current[k] for k in ("pack_id", "revision", "start", "end", "theme")} if current else None,
        "last_published": current.get("published") if current else None,
        "gallery": f"{base_url}gallery/",
        "draft": P.draft_marker(draft if draft and draft["pack_id"] not in {p["pack_id"] for p in packs} else None),
    }
    (site / "status.json").write_text(json.dumps(status, indent=1))

    # Gallery: every published pack, newest first.
    rows = []
    for p in reversed(packs):
        figs = write_previews(site / "gallery" / p["pack_id"], p, cfg)
        title = pack_label(p)
        page(site / "gallery" / p["pack_id"] / "index.html", f"Frontispiece · {title}",
             f"<h1>{esc(title)}</h1><p class=muted>Revision {p['revision']} · built {esc(p['built'])}. "
             f"The number on each card is its footer number.</p><div class=grid>{''.join(figs)}</div>", "../../")
        rows.append(f"<li><a href='{p['pack_id']}/'>{esc(title)}</a></li>")
    page(site / "gallery" / "index.html", "Frontispiece · Gallery",
         "<h1>Gallery</h1>" + (f"<ul>{''.join(rows)}</ul>" if rows else "<p>No packs published yet.</p>"), "../")

    # Draft preview, until that pack is published.
    draft_note = ""
    shown = list(packs)
    if draft and draft["pack_id"] not in {p["pack_id"] for p in packs}:
        shown.append(draft)
        figs = write_previews(site / "draft", draft, cfg)
        page(site / "draft" / "index.html", "Frontispiece · Draft",
             f"<h1>Draft: {esc(pack_label(draft))}</h1><p class=muted>Publishes Saturday evening as shown. "
             f"To keep a card out, add the ID under it to <code>pool/veto.json</code>.</p><div class=grid>{''.join(figs)}</div>", "../")
        draft_note = f"<p>Draft for next week: <a href='draft/'>{esc(pack_label(draft))}</a></p>"

    page(site / "credits" / "index.html", "Frontispiece · Credits",
         "<h1>Credits</h1><p>Art: public-domain and CC0 works from the museums and library named. History: Wikipedia, "
         "CC BY-SA 4.0, shortened. Quotes: public-domain works. Fonts: EB Garamond and Literata, SIL Open Font "
         f"License.</p><ul>{''.join(credits_rows(shown))}</ul>", "../")

    # The page is static, so the overdue check also runs in the visitor's browser: a
    # paused schedule means no rebuild, and a build-time check alone would never fire.
    warn = ""
    if current:
        last = date.fromisoformat((current.get("published") or current["built"])[:10])
        hidden = "" if (now.date() - last).days > OVERDUE_DAYS else " hidden"
        warn = (f"<p class=warn id=overdue data-last='{last}'{hidden}>Last publish {esc(last)}, over {OVERDUE_DAYS} "
                "days ago: the weekly publish may be paused. Run publish-pack from the Actions tab (scheduled "
                "workflows stop after 60 days without activity).</p>"
                "<script>(()=>{const w=document.getElementById('overdue');"
                f"if((Date.now()-Date.parse(w.dataset.last))/864e5>{OVERDUE_DAYS + 1})w.hidden=false}})()</script>")
    cur = (f"<p>Current pack: <a href='gallery/{current['pack_id']}/'>{esc(pack_label(current))}</a>, "
           f"revision {current['revision']}.</p>") if current else "<p>No pack published yet.</p>"
    page(site / "index.html", "Frontispiece",
         f"<h1>Frontispiece</h1>{warn}{cur}{draft_note}<p class=muted>Install on the reader: Plugins → "
         f"Frontispiece. Site built {esc(status['built'])}.</p>", "")
    return {"items": items, "status": status}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--staged", type=Path, help="a pack being published, not yet in state/packs.json")
    args = ap.parse_args()
    staged = json.loads(args.staged.read_text()) if args.staged and args.staged.exists() else None
    try:
        result = build(args.out, args.base_url, staged)
    except P.PackError as e:
        raise SystemExit(f"pack error: {e}")
    print(f"site written to {args.out}/ ({len(result['items'])} catalog items)")


if __name__ == "__main__":
    main()
