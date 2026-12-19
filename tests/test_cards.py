from datetime import date

import numpy as np
import pytest

from tools import pack as P
from tools.render import bmp_encoder as enc
from tools.render import cards as C
from tools.render import fonts as F


def ctx(**kw):
    return C.Context(date(2026, 12, 20), date(2026, 12, 26), 12, built=date(2026, 12, 17),
                     next_due=date(2026, 12, 26), pack_theme="winter", **kw)


def first(d):
    return next(iter(d.values()))


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_every_card_type_renders(theme):
    art = P.art_pool()
    samples = [
        ("art", next(r for r in art.values() if r["layout"] == "portrait")),
        ("art", next(r for r in art.values() if r["layout"] == "wide")),
        ("quote", first(P.quotes())),
        ("word", first(P.words())),
        ("history", P.history_day(12, 20)[0]),
        ("calendar", {"week_start": date(2026, 12, 20)}),
    ]
    for t, rec in samples:
        img = C.render({"type": t, "item": rec}, ctx(theme=theme))
        assert img.size == (480, 800)
        enc.validate(enc.encode_image(img, 2), 2)


def test_wide_art_is_rotated_ccw():
    rec = next(r for r in P.art_pool().values() if r["layout"] == "wide")
    img = np.asarray(C.render({"type": "art", "item": rec}, ctx()))
    # The caption band sits along the right edge after a counter-clockwise turn.
    band = img[:, -C.CAPTION_H:]
    art = img[:, : 480 - C.CAPTION_H]
    assert (band == 255).mean() > 0.85
    assert (art == 255).mean() < 0.9


def test_text_that_cannot_fit_raises():
    rec = {"text": "word " * 400, "author": "A", "work": "B", "year": 1900}
    with pytest.raises(C.DoesNotFit):
        C.render({"type": "quote", "item": rec}, ctx())


def test_every_quote_and_word_fits():
    for q in P.quotes().values():
        C.render({"type": "quote", "item": q}, ctx())
    for w in P.words().values():
        C.render({"type": "word", "item": w}, ctx())


def test_date_ranges():
    assert C.short_range(date(2026, 12, 20), date(2026, 12, 26)) == "DEC 20–26"
    assert C.short_range(date(2026, 12, 27), date(2027, 1, 2)) == "DEC 27–JAN 2"


def test_caption_title_drops_series_and_alternates():
    t = 'Mishima: Morning Mist (Mishima, asagiri), from the series "Fifty-three Stations", also known as X'
    assert C.caption_title(t) == "Mishima: Morning Mist"


def test_smart_quotes():
    assert F.smarten('He said "it\'s fine."') == "He said “it’s fine.”"


def test_bce_years_print_as_bc():
    from tools.render import cards as C
    assert C.year_label(-3102) == "3102 BC"
    assert C.year_label(1903) == "1903"
