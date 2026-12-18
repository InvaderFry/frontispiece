from pathlib import Path

import pytest

from tools import config as cfgmod
from tools import pack as P
from tools import publish


FIXTURE_CONFIG = Path(__file__).parent / "fixtures" / "config.json"


@pytest.fixture
def cfg():
    """A pinned copy of config.json (Light, one week), so the owner can change the real
    one without breaking the tests that every workflow runs first."""
    return cfgmod.load(FIXTURE_CONFIG)


@pytest.fixture
def state(tmp_path, monkeypatch):
    """An empty state/ folder: nothing published, no usage, no draft."""
    d = tmp_path / "state"
    d.mkdir()
    monkeypatch.setattr(P, "STATE", d)
    monkeypatch.setattr(publish, "STAGED", d / "staged.json")
    monkeypatch.setattr(publish, "DRAFT", d / "draft.json")
    monkeypatch.setattr(publish, "PACKS", d / "packs.json")
    return d
