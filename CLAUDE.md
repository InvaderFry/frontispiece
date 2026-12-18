# Frontispiece: notes for Claude sessions

Lock-screen card packs for the Xteink X4 (480×800, 4 grays) on CrossPoint 2.1.0.
The plan is `docs/SPEC.md`; Phase 0 device results are in `docs/PHASE0.md`. Read both
before starting a phase. Owner: InvaderFry. Push straight to `main` (no PRs) unless asked.

## Where things stand (Dec 18, 2026)

- **Phase 0 is done.** Confirmed on the device: bundles install into `/.sleep/`
  (`dest_dir: ""`, `subdir: ".sleep"`), 2-bit BMPs render four clean grays, 63 cards
  install, a 64-file item makes the whole list fail ("failed to parse feed"), a
  cancelled install keeps the old pack, `frontispiece.json` is never shown.
- **Decisions after Phase 0:** Floyd–Steinberg dithering by default; Light (28 cards)
  weekly; wide works rotated 90° to fill the screen; `/.sleep/` stays hidden, so each
  card prints its number in the footer and a Pages gallery shows every pack.
- **Next: Phase 1** (MVP). Its checklist is under "Phases, setup and risks" in the spec.

## Layout today

- `tools/render/bmp_encoder.py`: native 1/2-bit BMP writer and `validate()`. Keep it.
- `tools/render/dither.py`: none / atkinson / floyd-steinberg / mono (pure Python loop,
  about 0.7 s per card; fine for 28–63 cards, speed up if the pool build needs it).
- `tools/render/frame.py`: center crop, upright fit, paper-margin trim (misses toned paper).
- `tools/phase0_site.py`, `tools/phase0_samples.py`, `tools/bakeoff.py`, `samples/bakeoff/`:
  Phase 0 only. Replace them with the real pipeline and site in Phase 1, then delete.
- `frontispiece.crosspoint-plugin/`: manifest, `device.json`, README. `device.json` still
  lists the Phase 0 test catalogs; Phase 1 replaces them with current/previous packs.
- `.github/workflows/deploy-site.yml`: tests, builds the site, deploys with the official
  Pages actions. Concurrency group `frontispiece-state` (share it with new workflows).

## Commands

```bash
pip install -r requirements.txt
python -m pytest -q
python -m tools.phase0_site --base-url https://invaderfry.github.io/frontispiece/ out/site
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
- The session proxy blocks some GitHub API paths (enabling Pages failed); ask the owner
  to change repository settings.
