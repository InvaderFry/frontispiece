# Frontispiece: notes for Claude sessions

Lock-screen card packs for the Xteink X4 (480×800, 4 grays) on CrossPoint 2.1.0.
The plan is `docs/SPEC.md`; Phase 0 device results are in `docs/PHASE0.md`. Read both
before starting a phase. Owner: InvaderFry. Push straight to `main` (no PRs) unless asked.

## Where things stand (Dec 20, 2026)

- **Phase 0 is done** (device results in `docs/PHASE0.md`): bundles install into `/.sleep/`,
  2-bit BMPs show four grays, 63 cards install, 64 files break the whole list.
- **Phase 1 is built** and in device testing; notes and the owner's checklist are in
  `docs/PHASE1.md`. Exit: two weeks as the real lock screen.
- **Phase 2 started early** (Dec 19), limited to work that can't change a published pack:
  Cloudflare clock in `worker/` (**cron triggers removed Dec 23** at the owner's request; GitHub's schedules run alone, see `docs/PHASE2.md` "Paused"; deployed Dec 19, token verified with a real dispatch;
  its URL reports `"token"` and `last_dispatch`, cached 10 minutes), art pool 72 → 226 → 540 → 641 → 803 → 897 → 1,176 → 1,350 → 1,433 → 1,471 → 1,528 → 1,559 → 1,742 → 2,000 (target reached) with Library of Congress maps, Project Gutenberg illustrations and National Gallery of Art works (contact-sheet reviewed, steps in `docs/PHASE2.md` "Tools for adding art"; `build --retag` reapplies theme tags, less `skip.json`'s per-work `wrong_themes`; holiday works are reserved all year),
  history for all 366 days (`import-history` workflow), quotes 857 (each checked against Gutenberg; 318 added Dec 20, first repeat Apr 2029) and words 1,500 (Dec 19), `CREDITS.md`. Fresh-card-per-lock over Wi-Fi
  is noted in SPEC as a possible later mode; the owner decided against it for now. Preset is Standard (42) from Dec 27. Spring botanical holiday (Apr 15–30) added Dec 19.
  Four outside reviews' fixes are listed in `docs/PHASE2.md` (Review response, Second, Third and Fourth review).
  Holiday packs may reuse 6-week-old theme works to keep their label; rotation themes never repeat early.
  Notes in `docs/PHASE2.md`; its progress table lists what is still open.

## Layout today

- `config.json` + `config.schema.json`, loaded by `tools/config.py` (presets, 63-card limit).
- `tools/render/`: `bmp_encoder.py` (keep), `dither.py`, `frame.py` (layout choice, crop or
  fit, paper trim), `fonts.py` (committed fonts in `fonts/`, wrapping, smart quotes),
  `cards.py` (the five card types; bump `RENDERER_VERSION` when output changes).
- `tools/pack.py`: selection (no-repeat, themes, seeded slot order), vetoes, rendering.
  Records pin render settings (`render`) and, once staged, each card's `sha256`; the site build
  refuses to change a published current pack (publish with revise instead).
- Tests use `tests/fixtures/config.json`, never the owner's `config.json`.
- `tools/publish.py`: draft / stage / verify / record / reconcile. `tools/site.py`: Pages site.
- `tools/pool/`: museum sources, `build.py`, `contact_sheet.py` (review sheets of new works); `pool/art.json`, `pool/art/*.png` (dithered
  regions, a cache), `pool/queries.json`, `pool/skip.json`, `pool/veto.json`.
- `tools/import_text.py`: Wikipedia history import, quote checks against Gutenberg.
- `tools/simulate.py`: drafts a pack a week against a temporary copy of `state/` (labels, first repeat).
- `tools/credits.py`: writes `CREDITS.md` from the records; rerun after editing quotes or words.
- `data/`: quotes, words, `history/MM-DD.json`. `state/`: usage, `draft.json`, `packs.json`.
- `worker/`: Cloudflare Worker that dispatches draft/publish on Chicago time (`node --test worker/index.test.mjs`).
- Workflows: `draft-pack`, `publish-pack`, `deploy-site` share the `frontispiece-state`
  concurrency group; `build-pool` and `import-history` use `frontispiece-content`. All check out
  `main`. Usage is recorded only after a verified deploy. Pages artifacts are kept 90 days:
  a failed publish redeploys the saved live site (`.github/scripts/save-live-site.sh` picks the
  artifact whose status, catalog and manifest match the live site, not by run conclusion).
- Reconcile repairs a lost state commit only if `manifest_problems` finds the live pack whole.
- The catalog lists the last four packs (`site.CATALOG_PACKS`).
  An earlier pack with fewer cards than the current one is listed too (owner's choice, Dec 27);
  bundles can't delete files, so its description names the leftover slots. Themed packs are labelled only if a quarter of the art matches.

## Commands

```bash
pip install -r requirements.txt
python -m pytest -q
python -m tools.publish draft
python -m tools.simulate --weeks 80
python -m tools.site --base-url https://invaderfry.github.io/frontispiece/ out/site
```

## Firmware facts worth remembering (CrossPoint 2.1.0 source)

- `device.json` needs `browse.url`, or the plugin opens only its README.
- Plugins can live in `/.crosspoint/plugins/`, `/plugins/` or `/.plugins/`; the owner's is
  in `/.crosspoint/plugins/frontispiece/`. Changing `device.json` means the owner re-copies it.
- Sleep images come from `/.sleep/` and `/sleep/` together (root `/sleep.bmp` overrides).
  The order is a full-cycle LCG (`x → 5x + c mod 2^k`): every card once per cycle; tiny
  packs count in order; low bits repeat, so spread card types over slots randomly.
- The reader's file viewer hides dot-folders. Pillow's default font is ASCII-only.
- GitHub Pages sometimes returns a 503; the reader doesn't retry, the owner just reinstalls.
- The Met's search API is behind bot protection since Oct 2026; object lookups by ID work.
- loc.gov answers bursts with 503s (`sources.loc` waits 1.5 s between calls). LoC maps are kept only
  with no rights advisory, dated 1930 or earlier, single image.
- Wikimedia rate-limits this session's proxy (429s, about one history day a minute);
  `import_text` waits and honors Retry-After. Bulk imports belong in the `import-history` workflow.
- Art Institute searches return objects (coins, vessels); `build.py` keeps flat works only.
  Review new works on a contact sheet and add bad ones to `pool/skip.json`.
- The session proxy blocks some GitHub API paths (enabling Pages failed); ask the owner
  to change repository settings.
