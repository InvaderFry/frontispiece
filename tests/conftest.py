import pytest

from tools import config as cfgmod
from tools import pack as P
from tools import publish


@pytest.fixture
def cfg():
    return cfgmod.load()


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
