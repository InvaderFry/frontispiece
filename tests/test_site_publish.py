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
    result = site.build(out, BASE, staged, cfg=cfg)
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
    assert items[1]["title"] == "Dec 20–26 · earlier pack"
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
    site.build(tmp_path / "s", BASE, cfg=cfg)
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


def test_config_edits_dont_change_published_packs(cfg, state, tmp_path):
    publish_week(cfg, state, tmp_path / "a", "2026-12-19")
    before = (tmp_path / "a/packs/2026-12-20/frontispiece.json").read_text()
    cfg["display"]["art_captions"] = False
    cfg["art"]["wide_rotation"] = "cw"
    site.build(tmp_path / "b", BASE, cfg=cfg)
    after = json.loads((tmp_path / "b/packs/2026-12-20/frontispiece.json").read_text())
    assert [c["sha256"] for c in after["cards"]] == [c["sha256"] for c in json.loads(before)["cards"]]


def test_rebuild_that_changes_cards_needs_a_revision(cfg, state, tmp_path):
    publish_week(cfg, state, tmp_path / "a", "2026-12-19")
    publish_week(cfg, state, tmp_path / "b", "2026-12-26")
    packs = json.loads((state / "packs.json").read_text())
    for p in packs:  # as if the renderer or art cache changed after both were published
        p["cards"][0]["sha256"] = "0" * 64
    (state / "packs.json").write_text(json.dumps(packs))
    with pytest.raises(P.PackError, match="revise"):
        site.build(tmp_path / "c", BASE, cfg=cfg)
    # A revision of the current pack fixes it; the previous pack leaves the catalog.
    publish_week(cfg, state, tmp_path / "d", "2026-12-26", revise=True)
    items = json.loads((tmp_path / "d/catalog.json").read_text())["items"]
    assert [i["id"] for i in items] == ["2026-12-27"]
    assert json.loads((tmp_path / "d/packs/2026-12-27/frontispiece.json").read_text())["revision"] == 2


def test_repair_then_rebuild(cfg, state, tmp_path, monkeypatch):
    """Deploy worked, state commit lost: reconcile repairs it and the site still builds."""
    out = tmp_path / "site"
    publish_week(cfg, state, out, "2026-12-19")
    published_at = json.loads((state / "packs.json").read_text())[0]["published"]
    (state / "packs.json").unlink()
    monkeypatch.setattr(publish, "fetch", FakeSite(out))
    assert publish.cmd_reconcile(args(base_url=BASE), cfg) == 0
    repaired = json.loads((state / "packs.json").read_text())[0]
    assert repaired["published"] == published_at
    assert repaired["render"] == P.render_settings(cfg)
    site.build(tmp_path / "rebuilt", BASE, cfg=cfg)
    for name in ("catalog.json", "packs/2026-12-20/frontispiece.json", "packs/2026-12-20/fp-014.bmp"):
        assert (tmp_path / "rebuilt" / name).read_bytes() == (out / name).read_bytes()
    # Without a usable status.json the time is null, and the site still builds.
    (out / "status.json").unlink()
    (state / "packs.json").unlink()
    assert publish.cmd_reconcile(args(base_url=BASE), cfg) == 0
    assert json.loads((state / "packs.json").read_text())[0]["published"] is None
    site.build(tmp_path / "rebuilt2", BASE, cfg=cfg)


def test_two_week_packs_dont_overlap(cfg, state, tmp_path):
    cfg["pack_weeks"] = 2
    publish_week(cfg, state, tmp_path / "a", "2026-12-19")  # Dec 20 – Jan 2
    # The next Thursday and Saturday: Dec 27 is still covered.
    assert publish.cmd_draft(args(today="2026-12-24"), cfg) == publish.EXIT_NOTHING_TO_DO
    assert publish.cmd_stage(args(today="2026-12-26"), cfg) == publish.EXIT_NOTHING_TO_DO
    assert publish.cmd_stage(args(today="2026-12-27"), cfg) == publish.EXIT_NOTHING_TO_DO  # Sunday backup
    assert publish.cmd_draft(args(today="2026-12-31"), cfg) == 0
    assert json.loads(publish.DRAFT.read_text())["start"] == "2027-01-03"


def test_gallery_shows_ids_and_draft_credits(cfg, state, tmp_path):
    assert publish.cmd_draft(args(today="2026-12-17"), cfg) == 0
    site.build(tmp_path / "s", BASE, cfg=cfg)
    draft = json.loads(publish.DRAFT.read_text())
    html = (tmp_path / "s/draft/index.html").read_text()
    credits = (tmp_path / "s/credits/index.html").read_text()
    for c in draft["cards"]:
        if c["type"] != "calendar":
            assert f"<code class=id>{c['id']}</code>" in html
    art = P.item("art", next(c["id"] for c in draft["cards"] if c["type"] == "art"))
    assert site.esc(art["title"]) in credits


def test_overdue_warning_is_checked_in_the_browser(cfg, state, tmp_path):
    from datetime import datetime, timezone
    publish_week(cfg, state, tmp_path / "a", "2026-12-19")
    page = (tmp_path / "a/index.html").read_text()
    assert "id=overdue" in page and " hidden>" in page and "Date.now()" in page
    site.build(tmp_path / "b", BASE, now=datetime(2027, 1, 20, tzinfo=timezone.utc), cfg=cfg)
    assert " hidden>" not in (tmp_path / "b/index.html").read_text()


def test_smaller_previous_pack_warns_about_leftovers(cfg, state, tmp_path):
    """Bundles only add and replace files: a 28-card pack over a 42-card one leaves 14."""
    publish_week(cfg, state, tmp_path / "a", "2026-12-19")  # Light, 28
    cfg["preset"] = "standard"
    out = tmp_path / "b"
    publish_week(cfg, state, out, "2026-12-26")  # Standard, 42
    items = json.loads((out / "catalog.json").read_text())["items"]
    assert [i["id"] for i in items] == ["2026-12-27", "2026-12-20"]
    assert len(items[0]["files"]) == 43 and "delete" not in items[0]["description"]
    assert "fp-029 to fp-042 stay in the rotation" in items[1]["description"]

    cfg["preset"] = "light"
    out = tmp_path / "c"
    publish_week(cfg, state, out, "2027-01-02")  # back to 28 after 42
    items = json.loads((out / "catalog.json").read_text())["items"]
    assert [i["id"] for i in items] == ["2027-01-03", "2026-12-27", "2026-12-20"]
    assert "delete fp-029 to fp-042" in items[0]["description"]
    assert "rotation" not in items[1]["description"]


def test_catalog_keeps_four_packs(cfg, state, tmp_path):
    for i, today in enumerate(("2026-12-19", "2026-12-26", "2027-01-02", "2027-01-09", "2027-01-16")):
        publish_week(cfg, state, tmp_path / str(i), today)
    out = tmp_path / "4"
    items = json.loads((out / "catalog.json").read_text())["items"]
    assert [i["id"] for i in items] == ["2027-01-17", "2027-01-10", "2027-01-03", "2026-12-27"]
    assert not (out / "packs/2026-12-20").exists() and (out / "gallery/2026-12-20").exists()


def test_reconcile_checks_checksums(cfg, state, tmp_path, monkeypatch):
    out = tmp_path / "site"
    publish_week(cfg, state, out, "2026-12-19")
    monkeypatch.setattr(publish, "fetch", FakeSite(out))
    r = args(base_url=BASE)
    packs = json.loads((state / "packs.json").read_text())
    packs[0]["cards"][3]["sha256"] = "0" * 64
    (state / "packs.json").write_text(json.dumps(packs))
    assert publish.cmd_reconcile(r, cfg) == 1


def test_lost_revision_commit_is_repaired(cfg, state, tmp_path, monkeypatch, capsys):
    publish_week(cfg, state, tmp_path / "a", "2026-12-19")
    r1 = (state / "packs.json").read_text()
    out = tmp_path / "b"
    publish_week(cfg, state, out, "2026-12-19", revise=True)
    r2 = json.loads((state / "packs.json").read_text())
    (state / "packs.json").write_text(r1)  # r2 deployed, its state commit lost
    monkeypatch.setattr(publish, "fetch", FakeSite(out))
    r = args(base_url=BASE)

    # A damaged live card: don't trust the revision.
    card = out / "packs/2026-12-20/fp-005.bmp"
    good = card.read_bytes()
    card.write_bytes(good[:-1] + b"x")
    assert publish.cmd_reconcile(r, cfg) == 1
    card.write_bytes(good)

    assert publish.cmd_reconcile(r, cfg) == 0
    assert "action=repaired" in capsys.readouterr().out
    fixed = json.loads((state / "packs.json").read_text())
    assert fixed[0]["revision"] == 2 and fixed[0]["cards"] == r2[0]["cards"]
    assert fixed[0]["theme"] == r2[0]["theme"]
    assert publish.cmd_reconcile(r, cfg) == 0  # now in sync


def test_backup_draft_run_deploys_a_missing_preview(cfg, state, tmp_path, monkeypatch, capsys):
    r = args(base_url=BASE)
    old = tmp_path / "old"
    site.build(old, BASE, cfg=cfg)  # the live site before Thursday
    assert publish.cmd_draft(args(today="2026-12-17"), cfg) == 0
    monkeypatch.setattr(publish, "fetch", FakeSite(old))  # Thursday's deploy failed
    publish.cmd_preview(r, cfg)
    assert "deploy=true" in capsys.readouterr().out
    new = tmp_path / "new"
    site.build(new, BASE, cfg=cfg)
    monkeypatch.setattr(publish, "fetch", FakeSite(new))
    publish.cmd_preview(r, cfg)
    assert "deploy=false" in capsys.readouterr().out


def lost_revision(cfg, state, tmp_path):
    """r2 deployed and verified, its state commit lost; returns the live site dir."""
    publish_week(cfg, state, tmp_path / "a", "2026-12-19")
    r1 = (state / "packs.json").read_text()
    out = tmp_path / "b"
    publish_week(cfg, state, out, "2026-12-19", revise=True)
    (state / "packs.json").write_text(r1)
    return out


def edit_manifest(out: Path, change) -> None:
    f = out / "packs/2026-12-20/frontispiece.json"
    meta = json.loads(f.read_text())
    change(meta)
    f.write_text(json.dumps(meta))


def test_lost_revision_with_an_incomplete_manifest_isnt_repaired(cfg, state, tmp_path, monkeypatch, capsys):
    out = lost_revision(cfg, state, tmp_path)
    monkeypatch.setattr(publish, "fetch", FakeSite(out))
    r = args(base_url=BASE)
    good = (out / "packs/2026-12-20/frontispiece.json").read_text()

    edit_manifest(out, lambda m: m["cards"].pop())  # declares 28, lists 27
    assert publish.cmd_reconcile(r, cfg) == 1
    assert "declares 28 cards but lists 27" in capsys.readouterr().err

    def short(m):  # consistent with itself, but a card fewer than the record
        m["cards"].pop()
        m["card_count"] = 27
    (out / "packs/2026-12-20/frontispiece.json").write_text(good)
    edit_manifest(out, short)
    assert publish.cmd_reconcile(r, cfg) == 1
    assert "27 cards where the record has 28" in capsys.readouterr().err

    def swapped(m):  # two slots exchanged
        m["cards"][0]["file"], m["cards"][1]["file"] = m["cards"][1]["file"], m["cards"][0]["file"]
    (out / "packs/2026-12-20/frontispiece.json").write_text(good)
    edit_manifest(out, swapped)
    assert publish.cmd_reconcile(r, cfg) == 1

    (out / "packs/2026-12-20/frontispiece.json").write_text(good)
    assert publish.cmd_reconcile(r, cfg) == 0  # whole again: repaired
    assert json.loads((state / "packs.json").read_text())[0]["revision"] == 2


def test_unrecorded_live_pack_is_checked_before_repair(cfg, state, tmp_path, monkeypatch, capsys):
    out = tmp_path / "site"
    publish_week(cfg, state, out, "2026-12-19")
    (state / "packs.json").unlink()
    monkeypatch.setattr(publish, "fetch", FakeSite(out))
    card = out / "packs/2026-12-20/fp-007.bmp"
    card.write_bytes(card.read_bytes()[:-1] + b"x")
    assert publish.cmd_reconcile(args(base_url=BASE), cfg) == 1
    assert "fp-007.bmp is missing or differs" in capsys.readouterr().err
    assert not (state / "packs.json").exists()

    catalog = json.loads((out / "catalog.json").read_text())
    catalog["items"][0]["files"].remove("fp-003.bmp")
    (out / "catalog.json").write_text(json.dumps(catalog))
    assert any("catalog lists other files" in p
               for p in publish.manifest_problems(BASE, publish.live_pack(BASE)))


def test_rollback_copy_must_match_the_live_site(cfg, state, tmp_path, monkeypatch):
    """The saved artifact for a rollback is chosen by content, not by run conclusion."""
    r1 = tmp_path / "r1"
    publish_week(cfg, state, r1, "2026-12-19")
    r2 = tmp_path / "r2"
    publish_week(cfg, state, r2, "2026-12-19", revise=True)  # live; its run may read "failed"
    monkeypatch.setattr(publish, "fetch", FakeSite(r2))
    assert publish.cmd_matches_live(args(base_url=BASE, site=r1), cfg) == 1
    assert publish.cmd_matches_live(args(base_url=BASE, site=r2), cfg) == 0
    assert publish.cmd_matches_live(args(base_url=BASE, site=tmp_path / "none"), cfg) == 1


def test_draft_marker_follows_render_settings(cfg, state):
    assert publish.cmd_draft(args(today="2026-12-17"), cfg) == 0
    draft = json.loads(publish.DRAFT.read_text())
    before = P.draft_marker(draft)
    draft["render"]["etymology"] = not draft["render"]["etymology"]  # same cards, other look
    assert P.draft_marker(draft) != before
