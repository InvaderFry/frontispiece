# Frontispiece: CrossPoint lock-screen plugin spec

Dec 18, 2026 · @Zach · updated at the start of Phase 1

## Overview

Frontispiece turns the Xteink X4’s lock screen into a rotating almanac: public-domain art, quotes, everyday words and history cards, refreshed with one short Wi-Fi sync per pack. It is a pure CrossPoint SD-card plugin targeting CrossPoint 2.1.0, with no firmware changes. A free GitHub Action does all the work; the reader only downloads finished BMPs and shows them.

**Goals**

- A new, good-looking card on every lock, with few repeats.
- Mostly offline: Wi-Fi once per pack (1 week by default).
- No art repeated across packs until the eligible pool runs out (one exception: a holiday pack that has used up its unseen theme works may reuse a few old ones to keep its label).
- Everything adjustable through one `config.json` in the repo.
- Never touch wallpapers that Frontispiece didn’t install.

**Non-goals**

- Timed rotation, a live clock, or button actions. These need firmware changes (Phase 5, optional).
- Weather and “last book” cards.
- Tracking which cards you personally saw. Frontispiece guarantees no repeats across packs, not per lock.
- Sharing with other users. Built personal-first, shareable later.

**Decisions**

| Topic | Decision |
| --- | --- |
| Delivery | Pure plugin on official CrossPoint; no fork |
| Target | CrossPoint 2.1.0 on the Xteink X4 classic (480×800, ESP32-C3); confirmed installed on the device; compatibility table kept for later versions |
| Pack length | Setting: 1 week, 2 weeks or 1 month (4 weeks); default 1 week |
| Pack size | Presets: Light 28, Standard 42, Heavy 63 cards per week (63 is the native install limit); default Light, changeable in config.json |
| Schedule | Draft Thursday 5:37 pm, review Friday–Saturday, publish Saturday 5:37 pm Central; backup runs Friday and Sunday mornings; a Cloudflare cron trigger in Phase 2 |
| Hosting | GitHub Pages via the official Pages deploy actions |
| Sync | On-reader catalog for the pack; phone page for preview, fallback install and cleanup |
| Stale pack | Keep showing the last pack if a sync is missed |
| Art pool | Start with 50–100 curated images, grow to 500, then 2,000; auto-approved with an optional veto page |
| Image format | Native 2-bit BMP (4 grays), 96 KB each, written by a custom encoder |
| Content filters | Nudity and violence allowed by default; two flags hide them |
| History | One event per card with two sentences of context; favors science, art, inventions and births |
| Quotes | Cited, public-domain sources; modern quotes off by default, available as a setting |
| Words | Everyday good words with pronunciation, definition, example, optional etymology |
| Look | Light background by default; dark mode flag; art caption as a thin bottom band |
| Dithering | Floyd–Steinberg by default (Phase 0 bake-off), per-artwork override |
| Wide art | Rotated 90° to fill the screen; upright fit available as a setting |
| Finding a card | Card number in every footer plus a web gallery of all packs; `/.sleep/` stays hidden |
| Root `sleep.bmp` | Removed once by hand (it overrides the rotation) |
| Repo | Public GitHub repo, settings edited as JSON on github.com |
| Name | Frontispiece (`frontispiece`) |

## Platform constraints

CrossPoint plugins can’t run code on the reader, so every decision is made before the files reach the SD card. The target is CrossPoint 2.1.0, where SD-card plugins ship in a stable release. “Status” says how each fact is known: read in docs or source, or still to be proven on the device in Phase 0.

| Area | CrossPoint 2.1.0 behavior | Effect on Frontispiece | Status |
| --- | --- | --- | --- |
| Code | `plugin.js` runs in the browser; `device.json` is declarative only | All logic lives in the GitHub Action | Docs |
| Bundle installs | Files go into `dest_dir` + `subdir`; `subdir` defaults to the item’s `{id}`, and an empty `subdir` is rejected | Use `dest_dir: ""` + `subdir: ".sleep"` (the only native configuration); resolves to `/.sleep/` | Source (confirmed Dec 18); device test |
| Bundle size | The catalog parser (FreeInk SDK `JsonListParser.cpp`) marks a bundle malformed past 64 files | Native packs capped at 63 cards + `frontispiece.json`; larger packs only via the phone page. A 64-file item makes the whole list fail (“failed to parse feed”), not just that item | Confirmed on the device Dec 18 (63 installs, 64 fails) |
| Allowed paths | `dest_dir` is checked against protected paths (credential storage, unsafe paths); an explicit `"/"` in `device.json` is rejected even though the config override accepts it | Keep `dest_dir` empty; `.sleep` passes the checks | Reviewer’s source read; device test |
| Staging | Bundle files download as `.new` and are swapped in list order; a failure during the swap can leave old and new files mixed | Per-card checksums detect a mixed pack; full reinstall always possible; `frontispiece.json` listed last is written last | Source (confirmed Dec 18) |
| Version tracking | Compares against an installed plugin’s `manifest.json` | Doesn’t cover `/.sleep/`; pack metadata file instead | Source |
| Sleep image choice | Root `/sleep.bmp` wins when valid; otherwise images from `/sleep/` and `/.sleep/` together, in a full-cycle LCG shuffle (every card once per cycle, then reseeded); folders, hidden and non-image files skipped | Remove root `sleep.bmp`; keep `/sleep/` empty or absent; `frontispiece.json` and `.new` files are ignored; card types are assigned to `fp-NNN` slots in a seeded random order, never a regular pattern, because the LCG’s low bits repeat | Source (confirmed Dec 18); device test passed |
| Image formats | Native 1-bit and 2-bit BMPs, fast path for screen-sized 4-gray palettes | 2-bit, 480×800, palette 0/85/170/255 | Reviewer’s source read; device test |
| Redirects | `api.relay` doesn’t follow redirects, response ≤ 64 KB; catalog downloads allow up to 5 | Serve from GitHub Pages | Docs |
| Catalog responses | Browse ≤ 1 MB, details ≤ 24 KB, 30 s timeout | Keep `catalog.json` tiny | Docs |
| Events | `sleep.enter` can join Wi-Fi on every sleep | Not used (mostly-offline goal) | Docs |
| Timers, drawing | No timer wake; plugins can’t draw | No timed rotation or live clock | Docs |
| Clock | Rough clock in flash, corrected by SNTP on each Wi-Fi join | Cards print dates, never times | Docs |
| Hardware | ESP32-C3, about 380 KB RAM, no PSRAM | Small BMPs, nothing computed on device | Docs |

Sources: [Plugin Hub contract](https://github.com/crosspoint-reader/crosspoint-plugin-hub/blob/main/PLUGIN_HUB_CONTRACT.md), [PluginCatalogActivity.cpp (2.1.0)](https://github.com/crosspoint-reader/crosspoint-reader/blob/2.1.0/src/activities/plugins/PluginCatalogActivity.cpp), [SleepActivity.cpp (2.1.0)](https://github.com/crosspoint-reader/crosspoint-reader/blob/2.1.0/src/activities/boot_sleep/SleepActivity.cpp), [Bitmap.cpp (2.1.0)](https://github.com/crosspoint-reader/crosspoint-reader/blob/2.1.0/lib/GfxRenderer/Bitmap.cpp), [plugin-events.md](https://github.com/crosspoint-reader/crosspoint-reader/blob/develop/docs/plugin-events.md), [limits and gotchas](https://github.com/FrediBach/crosspoint-plugin-docs/blob/main/docs/07-limits-and-gotchas.md), [FreeInk SDK JsonListParser.cpp](https://github.com/Free-Ink/freeink-sdk/blob/f588436f25c226d4d9e9de53ab042d1871a885ac/libs/network/CatalogList/src/JsonListParser.cpp#L126-L134).

## Architecture

*Diagram: The reader only downloads; GitHub does all the work (Frontispiece architecture · 6 parts, one weekly sync)*

A draft pack builds Thursday evening and publishes Saturday through the official GitHub Pages deploy actions. One sync on the reader installs it; the phone page is only for previews, the fallback install and cleanup.

## Content

Each pack holds five card types. The reader shuffles through the pack, so the card counts set the mix. Size the pack to how often you lock the device: cards beyond that are generated but never seen.

**Card mix per week (presets)**

| Card | Light (default) | Standard | Heavy |
| --- | --- | --- | --- |
| Art | 12 | 21 | 34 |
| Quote | 5 | 7 | 14 |
| Word | 4 | 6 | 7 |
| History | 6 | 7 | 7 |
| Calendar | 1 | 1 | 1 |
| **Total** | **28** | **42** | **63** |
| Fits about | 4 locks a day | 6 locks a day | 9 locks a day |
| Download | 2.7 MB | 4.0 MB | 6.0 MB |

A pack installed from the reader holds at most **63 cards**, because the catalog parser accepts 64 files per bundle and `frontispiece.json` takes one (confirmed on the device). Card types are spread over the `fp-NNN` slots in a seeded random order. `pack_weeks` multiplies the weekly counts, so the build validates the total before rendering:

| Preset | 1 week | 2 weeks | 1 month (4 weeks) |
| --- | --- | --- | --- |
| Light | 28 ✓ | 56 ✓ | 112: phone install only |
| Standard | 42 ✓ | 84: phone install only | 168: phone install only |
| Heavy | 63 ✓ | 126: phone install only | 252: phone install only |

Packs over 63 cards fail validation unless `install_mode` is `phone`, which installs through the phone page in Phase 4. Splitting one pack into several catalog items is not planned: it would mean several manual installs per sync. At Light, 12 art cards a week, 2,000 images last about 167 weeks; at Standard, about 95 weeks. A `custom` preset takes your own counts.

**Card types**

- **Art.** Full-screen image with a thin caption band: title, artist, year, museum. Wide works (maps, landscapes, architecture) are rotated 90° to fill the screen sideways, with the caption running along the long edge; turn the reader to view them.
- **Quote.** Quote text, author, and the cited work and year. Up to about 220 characters.
- **Word.** An everyday word, its pronunciation, part of speech, a plain definition, a natural example sentence, and an optional one-line etymology.
- **History.** One event, headed with its date and year (“DECEMBER 17 · 1903”), a short title, and two sentences of context. Weighted to science, art, inventions and births.
- **Calendar.** The week’s dates, this pack’s theme, when it was built, and when the next sync is due.

No card says “today” or “of the day”, because the order is shuffled. Dates are printed explicitly.

**Themed packs**

A theme biases the art draw (and optionally quotes) toward a tag. A rotation theme never breaks the no-repeat rule: if the pool runs short of unseen art in a theme, general art fills the gap. During its configured dates, a holiday theme (winter, macabre, spring botanical) may reuse its own works at least 6 weeks old, only as many as it needs for its label (a quarter of the art; decided Dec 20, 2026).

- **Auto mode (default):** one themed pack every 4 packs, rotating through `themes.rotation`.
- **Holiday overrides:** fixed date ranges always win, e.g. late October (macabre engravings), December (winter scenes), spring (botanical plates).
- **Starter themes:** Woodcuts, Maps & Charts, Botanical Plates, Japanese Woodblock Prints, Birds, Astronomy, Architecture, Ships & Sea.
- **Manual:** set `themes.force` to a theme name for the next pack.

**Only Frontispiece in `/.sleep/`**

`/.sleep/` holds only Frontispiece cards; your own wallpapers stay in `/wallpaper/` and aren’t part of the rotation. As a safeguard, Frontispiece still only writes and deletes files named `fp-*.bmp`, so anything else that ends up in `/.sleep/` is left alone and simply joins the shuffle.

**Sources and licensing**

| Card | Source | Stored as | License handling |
| --- | --- | --- | --- |
| Art | Art Institute of Chicago and Cleveland Museum of Art searches, The Met by object ID (its search API now sits behind bot protection), Library of Congress maps, Project Gutenberg illustrations, National Gallery of Art open data | `pool/art/*.png` (dithered art regions) + `pool/art.json` | Public domain or CC0 only; license field per image |
| Quotes | Public-domain authors and editions, cross-checked against Wikiquote sourced entries | `data/quotes.json` | Public domain only by default; `modern_ratio` setting available, default 0 |
| Words | Curated everyday-word list; MVP definitions and examples are written for Frontispiece (CC0), Wiktionary for the full import | `data/words.json` (about 1,500 words) | CC0 for original records; CC BY-SA, attributed per record, for imported ones |
| History | Wikimedia “On this day” feed plus the linked article’s summary, all 366 days fetched once | `data/history/MM-DD.json` | CC BY-SA, attributed per record |

Every imported record keeps its source URL, author, work, year, license, attribution, whether it was shortened, and the retrieval date. The build generates `CREDITS.md` and a credits page on GitHub Pages from those fields. This is a reasonable approach, not legal advice.

## Art pipeline

The pool is judged by how each image looks after dithering on the X4, not by the museum scan. A separate `build-pool` workflow grows it in stages: 50–100 hand-picked images for the MVP, then 500, then 2,000.

**Steps (per candidate)**

1. **Fetch.** Query the museum APIs for public-domain works in suitable media (etching, engraving, woodcut, lithograph, drawing, botanical plate, map, woodblock print). Keep the museum ID, title, artist, date, medium, tags, license and image URL.
2. **Screen.** Skip scans under 1,200 px on the long side, and records tagged as fragments, bindings, labels or object photos.
3. **Frame.** Portrait works: saliency crop to the art region (480×744 with a caption, 480×800 without). Wide works: rotate 90° and fit the 800×424 landscape region (800×480 without a caption); a light trim or saliency crop is allowed, never a crop of the subject. `art.wide_layout: "fit"` keeps the older upright-with-margins layout.
4. **Dither.** Grayscale, then dither to 4 levels and write a native 2-bit BMP (see Card design).
5. **Score the dithered result.** Starting weights, tuned in Phase 2 against what looks good on the device:

   | Metric | Weight |
   | --- | --- |
   | Contrast after conversion | 25% |
   | Subject visibility after framing | 20% |
   | Detail kept after dithering | 20% |
   | Fit to framing (portrait, or landscape for rotated wide works) | 15% |
   | Balance of light and dark | 10% |
   | Distinct from the rest of the pool | 10% |
6. **De-duplicate.** A perceptual hash (pHash) drops near-identical works supplied by more than one museum.
7. **Tag.** `nudity` and `violence` flags from museum keywords plus a small keyword list; theme tags from medium and subject.
8. **Approve.** Added to `pool/art.json` as approved unless it falls below `art.min_score`.

**Dithering bake-off (Phase 0)**

Render 10 sample images four ways and compare them on the device: 4-gray without dithering, 4-gray Atkinson, 4-gray Floyd–Steinberg, and high-contrast 1-bit. The winner becomes the default; the setting stays available. **Result (Dec 18): Floyd–Steinberg.** Atkinson was close on most images; no dithering lost pale works almost entirely.

**No-repeat selection**

- Inventory and history are separate files: `pool/art.json` (what exists), `state/art_usage.json` (when each ID was published), `pool/veto.json` (never show).
- `pool/art.json` keeps each work’s source URL, crop box and render settings. The stored BMPs are a cache that can be regenerated, so a new dither or caption layout doesn’t mean re-curating.
- Selection order for each pack, stopping when the art count is filled:
  1. Eligible, never-used art matching the pack’s theme.
  2. Eligible, never-used general art.
  3. Eligible art used before, least recently first.

  Within the unseen choices in each step, count the unseen works by artist and the packs
  needed to use all unseen art at the current mix (round up). Give priority to artists with
  more works left than packs, so ordinary packs gradually use large series. Within each priority
  group, save works tagged with any holiday theme or a theme due in the next 12 packs for last.
  In step 3 a themed pack takes its own theme’s works first once they are 6 weeks old.
  A themed pack first takes its label quota from its theme, over the two-per-artist cap if needed.
  A holiday pack may fill that quota with 6-week-old theme works even while unseen general works remain.
- “Eligible” always means passing the filters and not vetoed. Filters are never loosened to fill a pack, and no artwork appears twice in one pack. If there still isn’t enough, validation fails and the last pack stays live.
- New images added to the pool count as never-used, so a growing pool and the no-repeat rule don’t conflict.
- **Reproducible drafts.** `state/draft.json` records the selected art, quote, word and history IDs, the config hash, renderer version and source commit. Saturday’s publish renders exactly those IDs; only vetoed items are swapped. Python dependencies are pinned and fonts are committed, so a rerun gives byte-identical cards. Each record also snapshots its render settings, and a published one each card’s sha256; a rebuild that would change a published card needs a new revision.
- Usage is recorded only after a verified publish (see Repo layout).

**Veto page (optional)**

- A static page on GitHub Pages shows the draft pack as a contact sheet from Thursday evening, plus the whole pool with theme and flag filters.
- Two actions per image: **Replace in this pack** and **Never show again**. Both open a prefilled GitHub edit link, so no token is stored anywhere.
- If you don’t open it, the draft publishes Saturday as built.
- The filters rely on museum tagging, so occasional misses are expected; a veto removes them for good.

## Card design and rendering

Cards are drawn by a Python renderer (Pillow) in the Action at 480×800 portrait, then saved as 2-bit BMPs. Every card shares one grid so the rotation feels like one publication.

**Type**

| Role | Font | Size (px) | Why |
| --- | --- | --- | --- |
| Quote text, word, headings | EB Garamond | 30–46, shrinks to fit | Classic book look, fits the frontispiece idea |
| Body: definitions, history entries | Literata | 22–24 | Designed for e-reader screens, reads well dithered |
| Small labels: captions, dates, footer | Literata Medium | 16–18 | Medium weight survives 2-bit rendering better than Regular at small sizes |

Both fonts are under the SIL Open Font License and are committed to the repo.

**Grid and rules**

- 32 px outer margin; 24 px baseline rhythm.
- Header strip on text cards: card type and date in small caps (e.g. “WORD · DEC 21”).
- Footer: a small Frontispiece mark, the pack dates and the card number, 16 px (e.g. “DEC 20–26 · 12”). The number is the card’s `fp-NNN` slot, so a card seen on the lock screen can be found in the gallery.
- No hairlines thinner than 2 px and no light-gray text: 2-bit e-ink turns both to noise.
- Text fits by shrinking in steps down to the minimum size; if it still doesn’t fit, the item is skipped and the next one is used.

**Art cards**

Each layout renders into its own region, so the caption never covers the art and nothing is cropped twice.

| Layout | Art or text region |
| --- | --- |
| Portrait art, caption on | 480×744 art + 56 px caption band |
| Portrait art, caption off | 480×800 |
| Wide art, rotated (default) | Composed as 800×480 landscape (800×424 art + 56 px caption band), then rotated 90° counter-clockwise into the 480×800 card, so the art’s top edge sits on the screen’s left |
| Wide art, `wide_layout: "fit"` | Upright, fitted inside 416 px width with margins, larger caption area below |
| Text cards | 416 px wide (32 px margins) |

Caption: title in italic (one line, truncated with an ellipsis), then artist, year and museum.

**Light and dark**

- `display.theme: "light"` (default): white background, black text.
- `display.theme: "dark"`: black background, white text. Art images keep their own tones; only the caption band inverts.

**Mockups to produce first**

Before wiring the Action, render one of each card type in both themes and view them on the device. That checks font sizes, dithering and the BMP format.

**BMP encoder**

Pillow can’t write 2-bit BMPs: it saves palette images as 8-bit. So `tools/render/bmp_encoder.py` writes the file directly.

- 480×800, uncompressed, 2 bits per pixel, 4-entry palette at grays 0, 85, 170 and 255.
- Rows padded to 4-byte boundaries; bottom-up row order.
- Exactly 96,000 bytes of pixel data plus headers (about 96 KB).
- Unit tests read the header fields back and decode the pixels with an independent reader, comparing against the source image.
- A 1-bit path (48 KB) is kept for the `display.bit_depth: 1` setting.
- Every card is validated before publishing; a file that fails is rebuilt or the pack isn’t published.

## config.json

All settings live in `config.json` at the repo root. Edit it on github.com; the next draft picks up the change. A JSON schema (`config.schema.json`) checks it, and a bad value stops the build with a clear message while the last published pack stays live.

```json
{
  "timezone": "America/Chicago",
  "pack_weeks": 1,
  "install_mode": "native",

  "preset": "light",
  "custom_mix_per_week": { "art": 12, "quote": 5, "word": 4, "history": 6, "calendar": 1 },

  "display": { "theme": "light", "bit_depth": 2, "dither": "floyd-steinberg", "art_captions": true },

  "filters": { "no_nudity": false, "no_violence": false },

  "art": {
    "pool_target": 2000,
    "min_score": 0.55,
    "allow_wide": true,
    "wide_layout": "rotate",
    "wide_rotation": "ccw",
    "sources": ["artic", "met", "cleveland", "loc", "nga"]
  },

  "quotes": { "modern_ratio": 0, "max_chars": 220 },

  "words": { "etymology": true },

  "history": {
    "favor": ["science", "art", "invention", "birth"],
    "avoid": ["war", "disaster", "death"]
  },

  "themes": {
    "mode": "auto",
    "every_n_packs": 4,
    "rotation": ["woodcuts", "maps", "botanical", "japanese-prints", "birds", "astronomy", "architecture", "sea"],
    "holidays": [
      { "name": "botanical", "from": "04-15", "to": "04-30" },
      { "name": "macabre", "from": "10-20", "to": "10-31" },
      { "name": "winter", "from": "12-01", "to": "12-31" }
    ],
    "force": null
  }
}
```

| Setting | Values | Default |
| --- | --- | --- |
| `pack_weeks` | 1, 2 or 4 | 1 |
| `install_mode` | `native` (reader catalog, ≤ 63 cards per pack), `phone` (phone page, Phase 4) | `native` |
| `preset` | `light` (28), `standard` (42), `heavy` (63), `custom` | `light` |
| `custom_mix_per_week.*` | Whole numbers; used only with `custom`; pack total checked against `install_mode` | 12 / 5 / 4 / 6 / 1 |
| `display.theme` | `light`, `dark` | `light` |
| `display.bit_depth` | 1, 2 | 2 |
| `display.dither` | `none`, `atkinson`, `floyd-steinberg`, `mono`; `pool/art.json` can override per artwork | `floyd-steinberg` (Phase 0 bake-off, Dec 18) |
| `filters.no_nudity`, `filters.no_violence` | true, false | false (allowed) |
| `art.wide_layout` | `rotate` (sideways, fills the screen), `fit` (upright with margins) | `rotate` |
| `art.wide_rotation` | `ccw` (art’s top on the screen’s left), `cw` | `ccw` |
| `art.pool_target` | Maximum pool size for new imports | 2,000 |
| `quotes.modern_ratio` | 0 to 0.5 | 0 |
| `history.avoid` | Category words; matching entries rank lower, not removed | war, disaster, death |
| `themes.mode` | `auto`, `off`, `manual` | `auto` |
| `themes.force` | A theme name or `null`; applies to the next pack once (set `null` and back to repeat it) | `null` |

The draft and publish times are not in `config.json`: GitHub reads schedules only from the workflow files, so they live in `draft-pack.yml` and `publish-pack.yml`.

The history setting is separate from the art filters: `history.avoid` lowers the rank of entries, while `filters.no_violence` applies to art only.

## Repo layout, build and publishing

One public repo, `frontispiece`, with a single `main` branch. The site is built in the workflow and deployed with GitHub’s official Pages actions. A commit to a Pages branch made with the workflow’s `GITHUB_TOKEN` doesn’t trigger a Pages build, so the plan avoids that route ([GitHub Docs](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site)).

```text
frontispiece/
├── config.json                 # your settings
├── config.schema.json
├── .github/workflows/
│   ├── draft-pack.yml          # Thursday: build the draft
│   ├── publish-pack.yml        # Saturday: apply vetoes, deploy, verify
│   └── build-pool.yml          # manual + monthly: grow the art pool
├── tools/
│   ├── render/                 # card renderer + bmp_encoder.py
│   ├── pool/                   # museum fetch, frame, dither, score, pHash
│   ├── import_text.py          # one-time quotes/words/history import
│   └── site.py                 # assembles the Pages site
├── tests/                      # encoder, selection, schema, site checks
├── fonts/                      # EB Garamond, Literata (OFL)
├── data/
│   ├── quotes.json
│   ├── words.json
│   └── history/01-01.json … 12-31.json
├── pool/
│   ├── art.json                # inventory + metadata
│   ├── veto.json               # never show
│   └── art/*.png               # dithered art regions (a cache)
├── state/
│   ├── art_usage.json          # publish dates per art ID
│   ├── text_usage.json         # same for quotes and words
│   ├── draft.json              # the upcoming pack
│   └── packs.json              # published packs
├── review/                     # veto page source
├── CREDITS.md                  # generated
└── frontispiece.crosspoint-plugin/
    ├── manifest.json
    ├── device.json
    ├── plugin.js
    └── README.md
```

**Pipeline**

1. **Draft (Thursday 5:37 pm Central; backup Friday 9:17 am).** Validate `config.json` (including the 63-card native limit), select cards, render, validate every BMP, write `state/draft.json` and a contact sheet. The current site is redeployed with the draft preview added.
2. **Review (Friday–Saturday, optional).** Vetoes edit `pool/veto.json`.
3. **Publish (Saturday 5:37 pm Central; backup Sunday 9:17 am).** Render exactly the IDs in `state/draft.json`, swapping only vetoed items, then deploy with `actions/configure-pages`, `actions/upload-pages-artifact` and `actions/deploy-pages`.
4. **Verify.** Fetch the live `catalog.json`, `frontispiece.json` and one card, and compare checksums with what was built.
5. **Record.** Commit `state/art_usage.json`, `state/text_usage.json` and `state/packs.json`.
6. **Reconcile on every run**, before building anything:

   | Live pack | Recorded in `state/packs.json` | Action |
   | --- | --- | --- |
   | Missing | Missing | Publish normally |
   | Present | Present | Skip (nothing to do) |
   | Present | Missing | Repair the usage history from the live pack’s IDs, then stop |
   | Different from the record | Present | Stop and report; a change needs a new revision |
   | Verification failed | Unknown | Retry verification; if it still fails, redeploy the last known-good site |

All three workflows (`draft-pack`, `publish-pack`, `build-pool`) share one concurrency group, so only one can change state at a time.

Schedules use GitHub’s time-zone-aware cron, so daylight saving is handled automatically:

```yaml
on:
  schedule:
    - cron: '37 17 * * 4'   # publish-pack.yml uses '37 17 * * 6'
      timezone: 'America/Chicago'
    - cron: '17 9 * * 5'    # backup; publish-pack.yml uses '17 9 * * 0'
      timezone: 'America/Chicago'
  workflow_dispatch:
```

GitHub's scheduled runs are often late, most of all at the top of the hour, and are sometimes skipped. The times sit off the hour, and each workflow has a next-morning backup run: a repeat draft finds the draft already made, and a repeat publish finds the pack already published, so both do nothing. A late or skipped run costs little, since the pack only starts on Sunday; on a Sunday, publish only ever targets the pack starting that day. Phase 2 adds a Cloudflare cron trigger as the main clock.

GitHub disables scheduled workflows in a public repo after 60 days without activity. The weekly state commit is expected to count but isn’t guaranteed to, so: every workflow has a manual run button, the phone and review pages show the last successful publish date with a warning when a pack is more than 9 days overdue, and the README explains how to re-enable a paused schedule.

**Files on the reader**

- Cards install as `/.sleep/fp-001.bmp`, `fp-002.bmp` and so on, overwritten by each pack.
- `/.sleep/frontispiece.json` describes the installed pack: `pack_id`, `revision`, dates, `card_count`, theme, `schema_version`, and a SHA-256 per card. It’s listed last in the bundle, so it should be written last (Phase 0 checks the order).
- The sleep screen ignores `frontispiece.json` and leftover `.new` files.
- Cleanup only removes `fp-*.bmp` files above the current `card_count`.

**What GitHub Pages serves**

| Path | Contents |
| --- | --- |
| `/catalog.json` | On-device catalog: the last four packs, newest first |
| `/packs/<pack-id>/fp-NNN.bmp` | Card files (packs in the catalog only) |
| `/packs/<pack-id>/frontispiece.json` | Pack metadata, installed with the cards |
| `/draft/` | Draft contact sheet (Thursday to Saturday) |
| `/review/` | Veto page and pool previews |
| `/credits/` | Attribution for every card source |
| `/gallery/` | Every published pack, newest first, kept permanently |
| `/gallery/<pack-id>/` | Numbered PNG previews of that pack’s cards (matching the footer number), each art card linked to its museum page |

The repo stays around 250 MB at 2,000 images, and the site under 400 MB, inside GitHub’s free limits. Gallery previews are small PNGs (about 30 KB each, roughly 45 MB a year at Light), and are rebuilt from `state/packs.json` and the pinned renderer, so the site is regenerated in full on each deploy without storing old BMPs.

## Plugin files

The plugin folder is small: a manifest, an on-device catalog, and a phone page. It holds no secrets, so it’s safe in a public repo.

**manifest.json** (follows the Plugin Hub contract)

```json
{
  "name": "frontispiece",
  "title": "Frontispiece",
  "description": "Rotating art, quotes, words and history for your lock screen.",
  "author": "InvaderFry",
  "version": "0.1.0",
  "compatibility": {
    "firmware_family": ["crosspoint"],
    "plugin_api_min": 1,
    "requires": ["catalog.bundle_install"]
  },
  "files": ["manifest.json", "device.json", "plugin.js", "README.md"]
}
```

**device.json** (on-reader catalog)

- Appears under Home → Plugins → Frontispiece.
- `browse.url` points to `https://invaderfry.github.io/frontispiece/catalog.json`.
- The catalog lists up to four items, the current pack and the three before it, e.g. **Dec 20–26 · Winter · 28 cards** and **Dec 13–19 · earlier pack**. Installing an earlier pack is the rollback. A pack with fewer cards than the current one is listed too; its description says which newer cards stay in the rotation.
- Each item is a bundle of up to 63 `fp-NNN.bmp` files, with `frontispiece.json` listed last.
- Download block, the only native configuration (an empty `subdir` is rejected, and `dest_dir: "/"` fails manifest validation):

  ```json
  { "download": { "dest_dir": "", "bundle": { "base": "base", "files": "files", "subdir": ".sleep" } } }
  ```
- No “installed” badge is promised on the reader: the built-in version tracking only reads plugin manifests. The item names carry the dates instead.

**plugin.js** (phone or PC page, while the reader is in file-transfer mode)

- **Status:** reads `/.sleep/frontispiece.json` and compares its `pack_id` and revision with the live catalog: “Up to date” or “New pack available”. This is cheap and runs every time.
- **Verify installation (optional button):** reads each `fp-*.bmp` back from the reader and checks it against the SHA-256 in `frontispiece.json`. This is the only reliable way to catch a mixed pack, since old and new cards share names and sizes. Offers a full reinstall if any card fails.
- **Preview:** the installed pack and the draft as thumbnails, loaded from GitHub Pages.
- **Install now:** a fallback that downloads the pack with `api.fetchToSd`; also the route for packs over 63 cards (`install_mode: "phone"`).
- **Clean up:** deletes `fp-*.bmp` slots above the current `card_count`, and offers to remove a root `sleep.bmp`. Both ask first, and nothing else is ever deleted.
- **Links:** the veto page, `config.json` on github.com, and the museum page for each art card.
- MVP scope: Status and reinstall only. Verify, cleanup and phone install come in Phase 3–4.

**Not used**

- `sleep.enter` events (would join Wi-Fi on every lock).
- `token.json` (nothing needs a login).

## Phases, setup and risks

Nothing large gets built until Phase 0 proves that a pack installs into `/.sleep/` from the reader and rotates. Each phase has an exit test.

**Phase 0 — Proof of concept** ✅ *Completed Dec 18, 2026; results in [PHASE0.md](PHASE0.md).* Exit test met: packs install from the X4 alone. Not run (optional): write-order timestamps, 30-lock log, install time and battery, rollback.

CrossPoint 2.1.0 is confirmed on the device. Tests, in order:

| Test | Expected result | Priority |
| --- | --- | --- |
| Encoder: 1-bit and 2-bit BMPs pass header and pixel tests | Valid files, 96 KB for 2-bit | Critical |
| Install 3 cards + `frontispiece.json` through the catalog | Files land directly in `/.sleep/`; 4-gray rendering correct | Critical |
| Rotate with metadata present | `frontispiece.json` never shown | Critical |
| Replace the 3-card pack with another | All three replaced | Critical |
| Install 28 cards + metadata | Success | Critical |
| Check write order | `frontispiece.json` written last | High |
| Install 42 and 63 cards + metadata | Success (63 is the boundary) | High |
| Install 64 cards + metadata, in an isolated test catalog | Rejected; confirms the 64-file limit | High |
| Interrupt a download | Previous pack still usable | High |
| Full reinstall after an interrupted install | Consistent pack, checksums match | High |
| Dithering bake-off, 10 images, 4 methods | Pick the default | High |
| 30 sleep/wake cycles on the 28-card pack | Shuffle behaves as expected, few early repeats | High |
| Install time and battery % before and after | Practical cost recorded | Medium |
| Install the previous pack | Rollback works | Medium |
| Install a smaller pack over a larger one | Leftover slots identified | Medium |

Exit: a new pack installs from the X4 alone, no phone or computer.

**Phase 1 — Working MVP**

- [x] Light 28-card weekly pack (preset changeable), light theme, basic `config.json`.
- [x] Real card designs with EB Garamond and Literata (replacing the Phase 0 test font); card number in every footer.
- [x] Card types spread over `fp-NNN` slots in a seeded random order (the firmware shuffle repeats low-bit patterns).
- [x] Gallery on GitHub Pages: every published pack as numbered PNG previews with museum links.
- [x] Replace the Phase 0 test packs and the 64-card test list in `device.json` with the real current/previous catalog; bump the plugin version (0.1.0).
- [x] Draft and publish workflows with Pages deploy, verify, reconcile and a shared concurrency group.
- [x] Current and previous packs in the catalog; reliable reinstall; phone page Status only (on-device check pending).
- [x] Wide art rotated 90° to fill the screen (`art.wide_layout: "rotate"`); still to check on the device which rotation direction reads best.
- [x] About a month of content, enough to judge the experience (Dec 18: 72 works, 43 quotes, 42 words, history Dec 19 – Feb 3, themes: winter holiday plus tags for the rotation):

  | Content | MVP | Eventual target |
  | --- | --- | --- |
  | Artwork | 50–100 | 2,000 |
  | Quotes | 30–50 | 500+ |
  | Words | 30–50 | 1,500 |
  | History | Next 30 days | All 366 days |
  | Themes | 1–2 | 8+ |

Exit: used as the real lock screen for two weeks. Build notes and the device checklist: [PHASE1.md](PHASE1.md).

**Phase 2 — Content automation**

- [x] *(Dec 19: done, deployed from `worker/` and tested with a real dispatch; triggers paused Dec 23, GitHub's schedules run alone; see [PHASE2.md](PHASE2.md).)* Cloudflare cron trigger as the main clock: a small Worker with Cron Triggers (Thursday and Saturday evenings, plus the backup mornings) calls GitHub's `workflow_dispatch` API for `draft-pack` and `publish-pack`. Dispatch runs start within seconds and aren't subject to the 60-day pause. The Worker holds a fine-grained GitHub token limited to this repo with Actions: write, stored as a Worker secret (renew it before it expires). The GitHub schedules stay as a backup; every run is idempotent, so a double trigger does nothing. The Worker can also read `status.json` and flag an overdue pack.

- [ ] Museum fetch, scoring, pHash de-duplication, least-recently-used selection. *(Dec 20: fetch, dHash and selection in use. X4 scorecards available, calibration pending.)*
- [x] *(Dec 19: all 366 history days, 857 checked quotes (Dec 20), 1,500 original CC0 words, `CREDITS.md` generated; see [PHASE2.md](PHASE2.md).)* Full text imports (all 366 history days, about 1,500 words, 500+ quotes) with validation and per-record attribution; `CREDITS.md`.
- [x] *(Dec 19: rotation, `themes.force`, holidays for winter, macabre and spring botanical; labels need a quarter of the art; simulated 60 weeks all labelled; see [PHASE2.md](PHASE2.md).)* Themes and holiday overrides.
- [x] Grow the pool to 500, then 2,000. *(Dec 20: 2,000 reviewed works, including 333 from the National Gallery of Art. The build stops at `art.pool_target`.)*

**Phase 3 — Companion pages**

- [ ] Phone page: status, preview, fallback install, cleanup.
- [ ] Draft review and veto page.

**Phase 4 — Options**

- [ ] Dark mode, 2- and 4-week packs, presets and custom mix.
- [ ] Optional: publish to Plugin Hub for other users.

**Phase 5 — Firmware (optional, separate project)**

Timed rotation, quiet hours, charging-only refresh, a live clock, a favorite button. Only considered after a month of daily use shows they’re missed.

**Later ideas, not scheduled:** favorites collection (built on the gallery), QR code linking to the museum page, a monthly stats page (packs, artists, pool remaining).

**Possible later, decided against for now (Dec 19, 2026): a fresh card on every lock.** CrossPoint 2.1.0 plugins can declare a `sleep.enter` event handler with a `download` action ([plugin-events.md](https://github.com/crosspoint-reader/crosspoint-reader/blob/2.1.0/docs/plugin-events.md)): on each sleep the reader joins a saved Wi-Fi network (battery at least 20%), downloads one file of up to 1 MB to a fixed path, and shows it on that same sleep. Pointed at `/sleep.bmp` and a Worker URL that serves a different card from the current pack each time, it would remove the weekly install. Costs: a Wi-Fi join and popup (about 10 s) on every sleep and the battery that takes; with no Wi-Fi the last downloaded card repeats, because root `/sleep.bmp` overrides the `/.sleep/` rotation; and it gives up the mostly-offline design. It could only ever be an optional mode next to the weekly pack. Weekly packs still can't install themselves: the catalog installs only when the owner picks a pack.

**One-time setup on your side**

- [ ] Create the public `frontispiece` repo (I’ll provide the files).
- [ ] Set Pages to deploy from GitHub Actions.
- [ ] Copy the plugin folder to `/plugins/frontispiece/` on the SD card.
- [ ] Delete or rename root `sleep.bmp`; keep your original photo in `/wallpaper/`.
- [ ] Set the sleep screen to Custom, and keep other wallpapers out of /.sleep/ and /sleep/ (the firmware rotates both). Your photos stay in `/wallpaper/`.

**Failure handling**

| Failure | Behavior |
| --- | --- |
| Wi-Fi drops during download | Old pack keeps working; reinstall from the catalog |
| Swap fails partway (old and new files mixed) | Phone page’s Verify finds checksum mismatches; full reinstall fixes it |
| GitHub Pages down | Old pack keeps working |
| Invalid `config.json` or a pack over 63 cards in native mode | Build stops; last live pack stays |
| Not enough eligible art | Validation fails without loosening filters; last pack stays |
| Museum API down | Build uses the existing pool |
| Corrupt BMP | Caught by validation; pack not published |
| SD card full | Install fails; old pack keeps working |
| Smaller pack replaces a larger one | Phone page cleans up extra `fp-*` slots |
| Deploy succeeds, state commit fails | Next run sees a live pack with no record and repairs the history |
| Workflow runs twice | Concurrency group queues it; reconcile then skips |
| Schedule paused after 60 days | Overdue warning on the phone page; manual run; re-enable steps in README |
| Firmware update | Re-run the Phase 0 checks; record results in a compatibility table |

**Open questions**

- None at the moment.

**Answered (Dec 18, 2026)**

- Wallpaper folder: the owner’s photos live in `/wallpaper/`, which the firmware doesn’t rotate, so nothing needs renaming. `/sleep/` (no dot) doesn’t exist yet; Frontispiece may create it if a later design needs it, but it stays empty for now because the firmware rotates it together with `/.sleep/`.
- GitHub username: `InvaderFry`. Repo `InvaderFry/frontispiece`; Pages at `https://invaderfry.github.io/frontispiece/`.
- Lock frequency: unknown, so start on Light (28 cards) and adjust after two weeks of use.
- 64-file limit: confirmed on the device (63 cards install; 64 makes the list fail to parse).
- Rotation: no repeats within a cycle, as designed; see Platform constraints for the slot-order rule.
- Finding a card later: keep `/.sleep/` hidden; print the card number in the footer and publish a gallery of every pack on GitHub Pages (Phase 1). A visible `/sleep/` would only show the current pack, while the gallery keeps history and museum links.
- Dithering: Floyd–Steinberg default (owner preferred it; Atkinson close on most images).
- Wide works: rotate them sideways to fill the screen rather than shrinking them upright (decided after the Phase 0 bake-off preview, where upright wide works used about half the screen). Built in Phase 1.

## Review response (for re-review)

The first review of this spec (rated 8.2/10) was checked against the CrossPoint 2.1.0 source where possible, and most of it was adopted. Two claims were confirmed directly: bundle `subdir` defaults to `{id}` in `PluginCatalogActivity.cpp`, and GitHub’s docs state that `GITHUB_TOKEN` commits don’t trigger Pages builds. Other source-level claims (shuffled cycle, `.new` staging, native 2-bit fast path) are marked “Reviewer’s source read” in Platform constraints and are Phase 0 device tests.

| # | Review item | Outcome | Where |
| --- | --- | --- | --- |
| 1 | Target CrossPoint 2.1.0 | Adopted; 2.1.0 confirmed on the device | Overview, Platform constraints |
| 2 | Bundle destination subfolder | Adopted; `subdir: ".sleep"` (the alternative was dropped after the second review) | Plugin files, Phase 0 |
| 3 | Pages deployment | Adopted; official deploy actions, single `main` branch | Repo layout |
| 4 | Native 2-bit BMP encoder | Adopted, with tests | Card design |
| 5 | Version tracking | Adopted; `frontispiece.json` + descriptive item names, no badge promised | Plugin files |
| 6 | No-repeat algorithm | Adopted; usage history, least-recently-used, seeded, usage recorded only after verified publish, pHash | Art pipeline |
| 7 | Pack size presets | Adopted; default Light (28) until lock frequency is known | Content, config.json |
| 8 | Art quality control | Adopted; scoring on dithered output, bake-off, wide art rotated sideways (owner decision, Dec 18) | Art pipeline |
| 9 | Draft and publish window | Adopted; Thursday draft, Saturday publish. “Report incorrect metadata” declined (veto covers it); favorites deferred | Art pipeline, Repo layout |
| 10 | Failure recovery | Adopted; cleanup limited to `fp-*.bmp` | Phases, setup and risks |
| 11 | Modern quotes and attribution | Adopted with a change: default 0, setting kept because the owner wants the option; per-record attribution and `CREDITS.md` | Content |
| 12 | History and word cards | Adopted; one event with context; etymology optional | Content |
| — | Personal wallpaper collection | Declined: the owner keeps wallpapers in a separate folder and wants `/.sleep/` for Frontispiece only | Content |
| — | Features list (QR, stats, favorites) | Deferred to “Later ideas”; literary excerpts and second-language words not planned | Phases |
| — | Revised roadmap | Adopted as Phases 0–5 | Phases, setup and risks |

**Second review (rated 9.1/10)**

Verified independently: GitHub’s docs confirm time-zone-aware `schedule` (IANA names) and the 60-day pause for public repos. The FreeInk SDK file couldn’t be opened from here, so the 64-file limit is treated as real and settled by a Phase 0 boundary test.

| # | Review item | Outcome | Where |
| --- | --- | --- | --- |
| 1 | 64-file bundle limit | Adopted; native packs ≤ 63 cards + metadata, validated before rendering | Platform constraints, Content, config.json |
| 2 | Heavy = 63; larger packs via the phone page | Adopted; `install_mode: "phone"` for packs over 63 (Phase 4) | Content, config.json |
| 3 | Remove the empty-`subdir` alternative; note `dest_dir: "/"` | Adopted | Plugin files, Phase 0 |
| 4 | Per-card checksums; metadata last | Adopted; Verify is an optional button, not run on every page load | Repo layout, Plugin files |
| 5 | Reconcile a live pack with missing history | Adopted as a reconcile table run before every build | Repo layout |
| 6 | Serialize state-changing workflows | Adopted; one concurrency group | Repo layout |
| 7 | 63/64 boundary tests in Phase 0 | Adopted, plus write order and 30 sleep/wake cycles | Phases |
| 8 | Time-zone-aware cron | Adopted (verified) | Repo layout |
| 9 | Schedules in YAML, not `config.json` | Adopted | config.json |
| 10 | Rule for too little eligible art | Adopted; never-used themed, never-used general, then least recently used; filters never loosened | Art pipeline |
| 11 | Render captioned art at 480×744 | Adopted, with a region table | Card design, Art pipeline |
| 12 | Reproducible drafts | Adopted; draft records IDs, config hash, renderer version, source commit; dependencies pinned | Art pipeline |
| 13 | Small MVP content | Adopted (one month of content) | Phases |
| 14 | 60-day rule likely but not guaranteed | Adopted; overdue warning, manual run, re-enable steps | Repo layout |
| — | `/sleep/` and `/.sleep/` rotate together | Adopted; setup keeps `/sleep/` empty or absent | Platform constraints, setup |

**For the Phase 0 review:** encoder tests, the boundary results (63 vs 64), write order, the dithering choice, and the 30-cycle rotation log.
