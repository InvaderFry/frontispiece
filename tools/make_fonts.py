"""Make the static font instances committed in fonts/ (run once, by hand).

    pip install fonttools==4.61.1
    python -m tools.make_fonts SRC_DIR

SRC_DIR holds the variable fonts from github.com/google/fonts (ofl/ebgaramond,
ofl/literata), with each family's OFL.txt saved as OFL-EBGaramond.txt and
OFL-Literata.txt. Static instances keep rendering independent of FreeType's
variable-font support and make cards byte-reproducible.
"""
from __future__ import annotations

import sys
from pathlib import Path

# output name -> (source file, axis values)
INSTANCES = {
    "EBGaramond-Regular.ttf": ("EBGaramond[wght].ttf", {"wght": 400}),
    "EBGaramond-Medium.ttf": ("EBGaramond[wght].ttf", {"wght": 500}),
    "EBGaramond-SemiBold.ttf": ("EBGaramond[wght].ttf", {"wght": 600}),
    "EBGaramond-Italic.ttf": ("EBGaramond-Italic[wght].ttf", {"wght": 400}),
    "Literata-Regular.ttf": ("Literata[opsz,wght].ttf", {"opsz": 12, "wght": 400}),
    "Literata-Italic.ttf": ("Literata-Italic[opsz,wght].ttf", {"opsz": 12, "wght": 400}),
    "Literata-Medium.ttf": ("Literata[opsz,wght].ttf", {"opsz": 10, "wght": 500}),
    "Literata-SemiBold.ttf": ("Literata[opsz,wght].ttf", {"opsz": 10, "wght": 600}),
    "Literata-MediumItalic.ttf": ("Literata-Italic[opsz,wght].ttf", {"opsz": 10, "wght": 500}),
}


def main() -> None:
    from fontTools.ttLib import TTFont
    from fontTools.varLib.instancer import instantiateVariableFont

    src = Path(sys.argv[1])
    out = Path(__file__).resolve().parent.parent / "fonts"
    out.mkdir(exist_ok=True)
    for family in ("EBGaramond", "Literata"):
        (out / f"OFL-{family}.txt").write_bytes((src / f"OFL-{family}.txt").read_bytes())
    for name, (source, axes) in INSTANCES.items():
        try:
            font = instantiateVariableFont(TTFont(src / source), axes, updateFontNames=True)
        except ValueError:  # no named instance at this optical size
            font = instantiateVariableFont(TTFont(src / source), axes)
        font.save(out / name)
        print(name)


if __name__ == "__main__":
    main()
