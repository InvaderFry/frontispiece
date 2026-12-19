import json

import pytest

from tools import config as cfgmod


def write(tmp_path, cfg):
    p = tmp_path / "config.json"
    p.write_text(json.dumps(cfg))
    return p


def test_repo_config_is_valid():
    """The owner's config.json loads (any valid preset or setting is fine)."""
    cfgmod.load()


def test_fixture_config_is_light(cfg):
    assert cfgmod.mix(cfg) == {"art": 12, "quote": 5, "word": 4, "history": 6, "calendar": 1}


@pytest.mark.parametrize("preset,weeks,total", [("light", 1, 28), ("standard", 1, 42), ("heavy", 1, 63),
                                                ("light", 2, 56)])
def test_preset_totals(cfg, preset, weeks, total):
    cfg.update(preset=preset, pack_weeks=weeks)
    assert sum(cfgmod.mix(cfg).values()) == total


@pytest.mark.parametrize("preset,weeks", [("light", 4), ("standard", 2), ("heavy", 2)])
def test_native_limit(cfg, preset, weeks):
    cfg.update(preset=preset, pack_weeks=weeks)
    with pytest.raises(cfgmod.ConfigError, match="at most 63"):
        cfgmod.mix(cfg)


def test_custom_mix(cfg):
    cfg.update(preset="custom", custom_mix_per_week={"art": 30, "quote": 10, "word": 10, "history": 12, "calendar": 1})
    assert sum(cfgmod.mix(cfg).values()) == 63
    cfg["custom_mix_per_week"]["art"] = 31
    with pytest.raises(cfgmod.ConfigError):
        cfgmod.mix(cfg)


def test_bad_value_names_the_field(tmp_path, cfg):
    cfg["display"]["theme"] = "sepia"
    with pytest.raises(cfgmod.ConfigError, match="display.theme"):
        cfgmod.load(write(tmp_path, cfg))


def test_bad_json(tmp_path):
    p = tmp_path / "config.json"
    p.write_text("{ nope")
    with pytest.raises(cfgmod.ConfigError, match="not valid JSON"):
        cfgmod.load(p)


def test_history_covers_every_day_and_validates():
    from tools import import_text
    import_text.check(complete=True)


def test_credits_cover_every_record():
    import json
    from tools import credits
    text = credits.build()
    for q in json.loads((credits.ROOT / "data" / "quotes.json").read_text()):
        assert f"Gutenberg #{q['gutenberg_id']}" in text
    assert text.count("\n| [") == len(json.loads((credits.ROOT / "pool" / "art.json").read_text()))
