# Frontispiece

A rotating almanac for the Xteink X4 lock screen: public-domain art, quotes, everyday words and history cards, refreshed with one short Wi-Fi sync per pack.

It is a pure [CrossPoint](https://github.com/crosspoint-reader/crosspoint-reader) 2.1.0 SD-card plugin. A GitHub Action builds each pack; the reader only downloads finished 2-bit BMPs into `/.sleep/` and shows them.

- **Spec:** [docs/SPEC.md](docs/SPEC.md)
- **Status:** Phase 1 (working MVP) built Dec 18, 2026; now in device testing ([docs/PHASE1.md](docs/PHASE1.md)). Phase 0 results: [docs/PHASE0.md](docs/PHASE0.md).
- **Site:** https://invaderfry.github.io/frontispiece/ · [gallery](https://invaderfry.github.io/frontispiece/gallery/) · [draft](https://invaderfry.github.io/frontispiece/draft/)

## Install on the reader

Copy the four files in `frontispiece.crosspoint-plugin/` to `/.crosspoint/plugins/frontispiece/` on the SD card. Remove any root `/sleep.bmp`, set the sleep screen to Custom, then open Home → Plugins → Frontispiece and install the current pack. Cards land in the hidden `/.sleep/` folder; each footer shows the card's number, so you can find it in the gallery.

## Settings

Edit [`config.json`](config.json) on github.com (checked by `config.schema.json`); the next draft picks it up. To keep something out, add its ID (shown under each card in the gallery and the draft preview) to [`pool/veto.json`](pool/veto.json).

## Schedule

`draft-pack` runs Thursday 5:37 pm Central, `publish-pack` Saturday 5:37 pm Central, each with a backup run the next morning that does nothing if the first one worked. Both have a **Run workflow** button in the Actions tab. GitHub pauses scheduled workflows in a public repo after 60 days without activity; if the site shows an overdue warning, open Actions, pick the workflow and choose **Enable workflow**, then run it.

## Development

```bash
pip install -r requirements.txt
python -m pytest -q
python -m tools.publish draft                      # choose next week's cards → state/draft.json
python -m tools.site --base-url https://invaderfry.github.io/frontispiece/ out/site
```

More commands in [docs/PHASE1.md](docs/PHASE1.md).
