# Phase 1: working MVP

Started Dec 18, 2026. The plan is the Phase 1 checklist in [SPEC.md](SPEC.md); this page
records how it was built and what to check on the device.

## What runs

| When | Workflow | What it does |
| --- | --- | --- |
| Thursday 5:37 pm Central (backup Friday 9:17 am) | `draft-pack` | Reconcile, choose next week's cards, commit `state/draft.json`, deploy the site with the preview at `/draft/` |
| Saturday 5:37 pm Central (backup Sunday 9:17 am) | `publish-pack` | Reconcile, render the draft with vetoes swapped, deploy, verify the live catalog, metadata and one card, then commit usage and `state/packs.json`. If verification fails, the previous site is redeployed and nothing is recorded |
| Push to `main` | `deploy-site` | Reconcile (record a live pack whose state commit was lost, or stop if the live pack differs), then rebuild the site from committed state |
| Manual | `build-pool` | Add works from `pool/queries.json`, or rerender every cached image |

All four share the `frontispiece-state` concurrency group. `publish-pack` has a **revise**
checkbox to republish the current pack as a new revision (after a veto, say).
The backup runs do nothing when the main run worked. A manual publish on a Sunday only
publishes the pack starting that day; on other days it publishes the coming Sunday's pack.

## Commands

```bash
python -m tools.publish draft                 # write state/draft.json for the coming Sunday
python -m tools.publish stage [--revise]      # draft + vetoes → state/staged.json
python -m tools.site --base-url URL out/site [--staged state/staged.json]
python -m tools.publish verify --base-url URL --site out/site
python -m tools.publish record                # after a verified deploy
python -m tools.publish reconcile --base-url URL
python -m tools.pool.build [--rerender] [--cache DIR]
python -m tools.import_text history --from 02-04 --days 30 [--cache DIR]
python -m tools.import_text verify-quotes     # every quote against its Gutenberg text
```

## Content at the start

- **Art:** 72 works (Art Institute of Chicago, Cleveland Museum of Art, 8 Met works from the
  bake-off). 86 were fetched; 14 that wouldn't read on e-ink (near-blank sketches, textile
  patterns, very dark paintings) are listed in `pool/skip.json`. 17 carry the winter tag.
- **Quotes:** 43, each checked word-for-word against a Project Gutenberg edition
  (`verify-quotes`). Three candidates were dropped because no edition could be matched.
- **Words:** 42, with definitions and examples written for Frontispiece (CC0).
- **History:** Wikipedia "On this day" (selected events plus births of artists, writers,
  scientists and inventors born before 1936), 8 per day, Dec 19 to Mar 4 (Feb 4 onward added
  Dec 19). The Feb 28 pack needs Mar 6, so extend it by Thursday Feb 25 with
  `import_text history --from 03-05 --days 30` (Phase 2 imports all 366 days).
  The 72 works last six packs without a repeat (through Jan 24); grow the pool with
  `build-pool` before then, or from Jan 31 every art card is a repeat.

## How it differs from the spec

- The pool caches each work's dithered art region as a 4-gray PNG (`pool/art/<id>.png`),
  not a BMP: it's the cache the spec describes, smaller, and the gallery reads it directly.
  `pool/art.json` keeps the image URL and crop box, so `--rerender` rebuilds them.
- The Met's search endpoint moved behind bot protection (Oct 2026), so searches use the
  Art Institute of Chicago and Cleveland; Met works are added by object ID.
- Works that would lose more than 14% to a crop are fitted whole on white paper instead
  (wide works still rotate). The crop window slides toward the detailed part of the image.
- `display.bit_depth: 1` and `install_mode: "phone"` are refused by the schema / loader
  for now (Phase 4).
- `themes.force` applies once per value: each pack records the force it has dealt with
  (`force_seen`), so the workflows never have to edit `config.json`. To force the same theme
  again later, set it to `null` for one pack, then back. A holiday doesn't use it up.
- A pack's render settings (display theme, bit depth, captions, wide layout and rotation,
  etymology) are snapshotted when it is drafted, so a `config.json` edit applies from the next
  draft and never changes a drafted or published pack. Staging also records each card's
  sha256. Every site build checks the current and previous packs against those: if a renderer
  or art-cache change (`build-pool --rerender`) would alter the current pack, the build stops
  until **publish-pack** runs with **revise**; an altered previous pack leaves the catalog
  (no rollback that week) rather than being offered under its old revision.
- Two-week packs: a draft or publish is skipped while the coming Sunday is inside a published
  pack.
- The phone page (`plugin.js`) reads `/.sleep/frontispiece.json` through the reader's
  `/download` endpoint and the live `status.json` through `api.relay`. It hasn't run on the
  device yet; if `/download` refuses the dot folder, it says so instead of failing.

## On your side

1. Re-copy `frontispiece.crosspoint-plugin/` to `/.crosspoint/plugins/frontispiece/`
   (`device.json` changed and `plugin.js` is new).
2. Empty `/.sleep/` once on a computer: it still holds Phase 0 test cards, and a 28-card
   pack only replaces `fp-001`–`fp-028`.
3. *Done Dec 18: the first pack (Dec 20–26) was published by hand.* Otherwise packs publish on Saturdays, or run
   **publish-pack** from the Actions tab sooner. The draft is visible at `/draft/` once
   `deploy-site` has run.
4. Install it: Plugins → Frontispiece → **Dec 20–26 · Winter · 28 cards**.

## Device checks

| # | Check | Result |
| --- | --- | --- |
| 1 | Install the current pack from the reader | |
| 2 | Text cards: sizes readable, no light-gray noise, footer number visible | ✅ Dec 19: fine so far |
| 3 | Wide art: rotated counter-clockwise (art's top on the left) reads well when the reader is turned; try `art.wide_rotation: "cw"` if not | ✅ Dec 19: ccw reads fine |
| 4 | Captions sit clear of the bezel | ✅ Dec 19: looks clear |
| 5 | Phone page (file-transfer mode): shows installed vs live pack | |
| 6 | Card number on a lock screen matches the gallery | |
| 7 | Next Saturday: new pack appears with the old one listed as "previous pack" | |
| 8 | Two weeks as the real lock screen (Phase 1 exit) | |
