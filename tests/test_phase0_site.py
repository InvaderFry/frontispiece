import hashlib
import json

from tools import phase0_site
from tools.render import bmp_encoder as enc

BASE = "https://invaderfry.github.io/frontispiece/"


def test_site(tmp_path, monkeypatch):
    monkeypatch.setattr(phase0_site, "TEST_PACKS", [
        ("p0-a3", "A", 3, "catalog.json"), ("p0-64", "64", 64, "test-64.json")])
    phase0_site.build(tmp_path, BASE, bakeoff=False)
    cat = json.loads((tmp_path / "catalog.json").read_text())
    item = cat["items"][0]
    assert item["base"] == BASE + "packs/p0-a3/"
    assert item["files"] == ["fp-001.bmp", "fp-002.bmp", "fp-003.bmp", "frontispiece.json"]
    meta = json.loads((tmp_path / "packs/p0-a3/frontispiece.json").read_text())
    assert meta["card_count"] == 3
    for c in meta["cards"]:
        data = (tmp_path / "packs/p0-a3" / c["file"]).read_bytes()
        enc.validate(data, 2)
        assert hashlib.sha256(data).hexdigest() == c["sha256"]
    big = json.loads((tmp_path / "test-64.json").read_text())["items"][0]
    assert len(big["files"]) == 65


def test_plugin_files():
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent / "frontispiece.crosspoint-plugin"
    manifest = json.loads((root / "manifest.json").read_text())
    device = json.loads((root / "device.json").read_text())
    assert manifest["name"] == root.name.split(".")[0]
    for f in manifest["files"]:
        assert (root / f).exists(), f
    # Without browse.url the firmware shows only the README (PluginLocations.h).
    assert device["browse"]["url"].startswith("https://")
    assert device["download"]["dest_dir"] == ""
    assert device["download"]["bundle"]["subdir"] == ".sleep"
    assert len(json.dumps(device)) < 8 * 1024  # firmware MAX_MANIFEST_SIZE


def test_bakeoff_cards():
    from tools.bakeoff import cards
    seen = list(cards())
    assert len(seen) == 40
    for _, method, data in seen[:4]:
        enc.validate(data, 1 if method == "mono" else 2)


def test_bakeoff_folder(tmp_path):
    import zipfile
    phase0_site.write_bakeoff_folder(tmp_path, [(1, "none", b"a"), (1, "floyd-steinberg", b"b")])
    names = zipfile.ZipFile(tmp_path / "bakeoff.zip").namelist()
    assert names == ["frontispiece-bakeoff/01-1-none.bmp", "frontispiece-bakeoff/01-3-floyd.bmp"]
