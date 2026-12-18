"""Load and check config.json (spec: config.json).

A bad value stops the build with a clear message; the last published pack stays live.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NATIVE_LIMIT = 63  # 64 files per bundle, one is frontispiece.json

PRESETS = {
    "light": {"art": 12, "quote": 5, "word": 4, "history": 6, "calendar": 1},
    "standard": {"art": 21, "quote": 7, "word": 6, "history": 7, "calendar": 1},
    "heavy": {"art": 34, "quote": 14, "word": 7, "history": 7, "calendar": 1},
}
CARD_TYPES = ("art", "quote", "word", "history", "calendar")


class ConfigError(ValueError):
    pass


def load(path: Path | str = ROOT / "config.json") -> dict:
    import jsonschema

    path = Path(path)
    try:
        cfg = json.loads(path.read_text())
    except json.JSONDecodeError as e:
        raise ConfigError(f"{path.name} is not valid JSON: line {e.lineno}, column {e.colno}: {e.msg}")
    schema = json.loads((ROOT / "config.schema.json").read_text())
    errors = sorted(jsonschema.Draft202012Validator(schema).iter_errors(cfg), key=lambda e: list(e.path))
    if errors:
        lines = [f"  {'.'.join(map(str, e.path)) or '(top level)'}: {e.message}" for e in errors]
        raise ConfigError(f"{path.name} has {len(errors)} problem(s):\n" + "\n".join(lines))
    mix(cfg)  # raises on a bad pack size
    if cfg["install_mode"] == "phone":
        raise ConfigError("install_mode \"phone\" arrives in Phase 4; use \"native\" for now")
    return cfg


def mix(cfg: dict) -> dict[str, int]:
    """Card counts for the whole pack: the weekly mix × pack_weeks."""
    if cfg["preset"] == "custom":
        if "custom_mix_per_week" not in cfg:
            raise ConfigError("preset \"custom\" needs custom_mix_per_week")
        weekly = cfg["custom_mix_per_week"]
    else:
        weekly = PRESETS[cfg["preset"]]
    weeks = cfg["pack_weeks"]
    counts = {t: weekly[t] * weeks for t in CARD_TYPES}  # one calendar card per week
    total = sum(counts.values())
    if total < 1:
        raise ConfigError("the pack would have no cards")
    if cfg["install_mode"] == "native" and total > NATIVE_LIMIT:
        raise ConfigError(
            f"a {weeks}-week {cfg['preset']} pack has {total} cards; the reader catalog installs "
            f"at most {NATIVE_LIMIT}. Use a smaller preset or pack_weeks, or install_mode \"phone\".")
    return counts


def config_hash(cfg: dict) -> str:
    return hashlib.sha256(json.dumps(cfg, sort_keys=True).encode()).hexdigest()[:16]
