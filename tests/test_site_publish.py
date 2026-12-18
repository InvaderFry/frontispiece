import hashlib
import json
from datetime import date
from pathlib import Path

import pytest

from tools import pack as P
from tools import publish, site

BASE = "https://example.test/fp/"


def args(**kw):
    return type("Args", (), {"today": None, "revise": False, "force": False, **kw})


def publish_week(cfg, state, out: Path, today: str, **kw) -> dict:
    assert publish.cmd_stage(args(today=today, **kw), cfg) == 0
    staged = json.loads(publish.STAGED.read_text())
    result = site.build(out, BASE, staged)
    assert publish.cmd_record(args(), cfg) == 0
    return result


def test_publish_cycle(cfg, state, tmp_path):
    out = tmp_path / "site"
    publish_week(cfg, state, out, "2026-12-19")
    catalog = json.loads((out / "catalog.json").read_text())
    item = catalog["items"][0]
    assert item["id"] == "2026-12-20" and item["title"] == "Dec 20–26 · Winter · 28 cards"
    assert item["files"][-1] == "frontispiece.json"  # written last by the firmware
    assert len(item["files"]) <= 64
    meta = json.loads((out / "packs/2026-12-20/frontispiece.json").read_text())
    for c in meta["cards"]:
        data = (out / "packs/2026-12-20" / c["file"]).read_bytes()
        assert hashlib.sha256(data).hexdigest() == c["sha256"]
    assert (out / "gallery/2026-12-20/12.png").exists()
    assert json.loads((out / "status.json").read_text())["current"]["pack_id"] == "2026-12-20"
    usage = json.loads((state / "art_usage.json").read_text())
    assert len(usage) == 12 and all(v == ["2026-12-20"] for v in usage.values())

    # Running again the same week does nothing.
    assert publish.cmd_stage(args(today="2026-12-19"), cfg) == publish.EXIT_NOTHING_TO_DO

    # Next week: current and previous pack, no art repeated.
    out2 = tmp_path / "site2"
    publish_week(cfg, state, out2, "2026-12-26")
    items = json.loads((out2 / "catalog.json").read_text())["items"]
    assert [i["id"] for i in items] == ["2026-12-27", "2026-12-20"]
    assert items[1]["title"] == "Dec 20–26 · previous pack"
    packs = json.loads((state / "packs.json").read_text())
    arts = [{c["id"] for c in p["cards"] if c["type"] == "art"} for p in packs]
    assert not arts[0] & arts[1]


def test_revise_bumps_the_revision(cfg, state, tmp_path):
    publish_week(cfg, state, tmp_path / "a", "2026-12-19")
    publish_week(cfg, state, tmp_path / "b", "2026-12-19", revise=True)
    packs = json.loads((state / "packs.json").read_text())
    assert [(p["pack_id"], p["revision"]) for p in packs] == [("2026-12-20", 2)]


def test_draft_shows_in_preview(cfg, state, tmp_path):
    assert publish.cmd_draft(args(today="2026-12-17"), cfg) == 0
    # The Friday backup run leaves Thursday's draft alone; --force redrafts.
    assert publish.cmd_draft(args(today="2026-12-18"), cfg) == publish.EXIT_NOTHING_TO_DO
    assert publish.cmd_draft(args(today="2026-12-18", force=True), cfg) == 0
    site.build(tmp_path / "s", BASE)
    assert (tmp_path / "s/draft/index.html").exists()
    assert json.loads((tmp_path / "s/catalog.json").read_text())["items"] == []


class FakeSite:
    """Serves files from a built site directory in place of GitHub Pages."""

    def __init__(self, root: Path | None):
        self.root = root

    def __call__(self, url, tries=1, wait=0):
        if self.root is None:
            return None
        f = self.root / url.removeprefix(BASE)
        return f.read_bytes() if f.exists() else None


def test_reconcile(cfg, state, tmp_path, monkeypatch):
    r = args(base_url=BASE)
    monkeypatch.setattr(publish, "fetch", FakeSite(None))
    assert publish.cmd_reconcile(r, cfg) == 0  # nothing live, nothing recorded

    out = tmp_path / "site"
    publish_week(cfg, state, out, "2026-12-19")
    monkeypatch.setattr(publish, "fetch", FakeSite(out))
    assert publish.cmd_reconcile(r, cfg) == 0  # in sync

    # Deploy succeeded but the state commit was lost: repair from the live pack.
    recorded = json.loads((state / "packs.json").read_text())
    (state / "packs.json").unlink()
    (state / "art_usage.json").unlink()
    assert publish.cmd_reconcile(r, cfg) == 0
    repaired = json.loads((state / "packs.json").read_text())
    assert repaired[0]["cards"] == recorded[0]["cards"]
    assert len(json.loads((state / "art_usage.json").read_text())) == 12

    # The live pack differs from the record: stop.
    repaired[0]["revision"] = 5
    (state / "packs.json").write_text(json.dumps(repaired))
    assert publish.cmd_reconcile(r, cfg) == 1


def test_verify_compares_with_the_build(cfg, state, tmp_path, monkeypatch):
    out = tmp_path / "site"
    publish_week(cfg, state, out, "2026-12-19")
    monkeypatch.setattr(publish, "fetch", FakeSite(out))
    v = args(base_url=BASE, site=out, tries=1, wait=0)
    assert publish.cmd_verify(v, cfg) == 0
    monkeypatch.setattr(publish, "fetch", FakeSite(None))
    assert publish.cmd_verify(v, cfg) == 1


def test_phase0_live_pack_counts_as_missing(monkeypatch):
    def fake(url, tries=1, wait=0):
        if url.endswith("catalog.json"):
            return json.dumps({"items": [{"id": "p0-a3"}]}).encode()
        return json.dumps({"schema_version": 1, "pack_id": "p0-a3"}).encode()
    monkeypatch.setattr(publish, "fetch", fake)
    assert publish.live_pack(BASE) is None


def test_sunday_backup_publishes_this_weeks_pack(cfg, state, tmp_path):
    """Thursday's draft and Saturday's publish were both skipped: Sunday's run still
    publishes the pack that starts that day."""
    publish_week(cfg, state, tmp_path / "s", "2026-12-20")
    packs = json.loads((state / "packs.json").read_text())
    assert packs[-1]["pack_id"] == "2026-12-20"
    # A second Sunday run finds it published.
    assert publish.cmd_stage(args(today="2026-12-20"), cfg) == publish.EXIT_NOTHING_TO_DO
