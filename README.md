# Frontispiece

A rotating almanac for the Xteink X4 lock screen: public-domain art, quotes, everyday words and history cards, refreshed with one short Wi-Fi sync per pack.

It is a pure [CrossPoint](https://github.com/crosspoint-reader/crosspoint-reader) 2.1.0 SD-card plugin. A GitHub Action builds each pack; the reader only downloads finished 2-bit BMPs into `/.sleep/` and shows them.

- **Spec:** [docs/SPEC.md](docs/SPEC.md)
- **Status:** Phase 0 complete (Dec 18, 2026; see [docs/PHASE0.md](docs/PHASE0.md)). Next: Phase 1, the working MVP.
- **Site:** https://invaderfry.github.io/frontispiece/

## Install on the reader

Copy the three files in `frontispiece.crosspoint-plugin/` to `/.crosspoint/plugins/frontispiece/` on the SD card (or `/plugins/frontispiece/`). Remove any root `/sleep.bmp`, set the sleep screen to Custom, then open Home → Plugins → Frontispiece and install a pack. Cards land in the hidden `/.sleep/` folder.

## Development

```bash
pip install -r requirements.txt
python -m pytest -q
python -m tools.phase0_samples   # writes 3 test cards to out/phase0/
python -m tools.phase0_site --base-url https://invaderfry.github.io/frontispiece/ out/site
```

Phase 0 device tests: [docs/PHASE0.md](docs/PHASE0.md).
