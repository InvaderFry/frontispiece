# Phase 0 test log

Target: CrossPoint 2.1.0 on the Xteink X4. Fill in the result column as you go.

## Setup (once)

1. In GitHub, set **Settings → Pages → Source** to **GitHub Actions**, then run the
   `deploy-site` workflow (Actions tab → deploy-site → Run workflow).
2. Check that `https://invaderfry.github.io/frontispiece/` lists the test packs.
3. Copy `frontispiece.crosspoint-plugin/` to the SD card as `/.crosspoint/plugins/frontispiece/` (or `/plugins/frontispiece/`)
   (folder contents: `manifest.json`, `device.json`, `README.md`).
4. Rename root `/sleep.bmp` if it exists. Leave `/sleep/` empty or absent. Photos stay in `/wallpaper/`.
5. Sleep screen setting: **Custom**.

Each test card shows its pack ID, its number (“7 of 28”) and the four grays as bars,
so you can tell which pack is installed and whether 4-gray rendering is right.

## Tests

| # | Test | How | Expected | Result |
| --- | --- | --- | --- | --- |
| 1 | Encoder | `python -m pytest -q` | All pass; 2-bit cards are 96,070 bytes | ✅ CI |
| 2 | Install 3 cards | Plugins → Frontispiece → Packs → *pack A* | `/.sleep/fp-001..003.bmp` + `frontispiece.json`; four distinct grays | ✅ Dec 18: installed; photo shows four distinct, smooth grays and sharp text. The card's 4 px black edge frame isn't visible in the photo: check whether the outer pixels sit under the bezel |
| 3 | Metadata hidden | Sleep/wake ~10 times | Only cards 1–3 of P0-A3 appear, never a blank/error | ✅ Dec 18: 2, 3, 1, 2 over 4 locks; metadata never shown; looks like a shuffled cycle |
| 4 | Replace pack | Install *pack B* | All three cards now say P0-B3 | |
| 5 | 28 cards | Install *28 cards* | Success | |
| 6 | Write order | Inspect `/.sleep/` timestamps (file-transfer mode) | `frontispiece.json` newest | |
| 7 | 42 and 63 | Install each | Success | |
| 8 | 64 boundary | Plugins → Frontispiece → *Phase 0: 64-card test* | Rejected or list fails to parse; `Packs` list unaffected | |
| 9 | Interrupted download | Start *63 cards*, turn Wi-Fi off / cancel midway | Previous pack still shows; leftover `.new` files ignored | |
| 10 | Reinstall after interrupt | Install *63 cards* again | Complete; checksums match `frontispiece.json` | |
| 11 | Dithering bake-off | Install *dithering bake-off · 40 cards*; each caption reads `NN · METHOD` (10 Met images × none, atkinson, floyd-steinberg, mono) | Pick the method that looks best on the screen; note any image where another wins | |
| 12 | 30 sleep/wake cycles | 28-card pack; note each card number | Shuffle, few early repeats | |
| 13 | Cost | Time an install of 28; battery % before/after | Recorded | |
| 14 | Smaller over larger | Install *28* after *63* | `fp-029..063` remain from the old pack (cleanup is the phone page's job) | |

Exit: a new pack installs from the X4 alone, no phone or computer.

## Notes from the 2.1.0 source (Dec 18, 2026)

- `download.dest_dir: ""` stays empty, so the bundle root is the SD root, and
  `subdir: ".sleep"` makes the target `/.sleep/` (`PluginCatalogActivity::downloadBundle`).
- Every file downloads to `<name>.new` first; swaps then run in list order, so the
  last-listed `frontispiece.json` is written last.
- `device.json` needs `browse.url`; without it the plugin opens its README instead of the catalog.
- The sleep screen picks from `/.sleep` and `/sleep` (`SleepActivity.cpp`); `/wallpaper/` is not read.

## Bake-off samples

`samples/bakeoff/` holds 10 CC0 images from The Met (`samples.json` has titles, IDs and
source URLs), stored as grayscale JPEGs at 1,600 px. Card order in the pack: image 1 with
none, atkinson, floyd-steinberg, mono; then image 2; and so on. Mono cards are 1-bit
(48,062 bytes), so the pack also tests mixed 1-bit/2-bit files in `/.sleep/`.

Known Phase 0 shortcuts: Pillow's built-in font with ASCII-only captions (real fonts come
with the card designs), center crop instead of a saliency crop, and a simple paper-margin
trim that misses toned paper (e.g. the Goya).
