"""Library of Congress map source: rights, date and single-image filters, without the network."""
import json

import pytest

from tools.pool import sources

IIIF = "https://tile.loc.gov/image-services/iiif/service:gmd:x:{n}"


def result(n, date="1877", files=1, **kw):
    return {"url": f"https://www.loc.gov/item/{n}/", "title": f"Map {n}", "date": date,
            "access_restricted": False, "image_url": [f"{IIIF.format(n=n)}/full/pct:12.5/0/default.jpg"],
            "resources": [{"files": files}], "subject": ["boston"], **kw}


def test_loc_keeps_only_public_domain_single_maps(monkeypatch):
    search = {"results": [
        result(1),
        result(2, date="1950"),                   # too recent for US public domain
        result(3, files=4),                        # a multi-sheet set
        result(4, access_restricted=True),
        result(5),                                 # the item page carries a rights advisory
        result(6, date="1800-1899"),
    ]}
    items = {n: {"item": {"title": f"Map {n}.", "contributor_names": ["Bachmann, John, active 1849-1885"],
                          "date": "1877", "medium": ["col. map 47 x 64 cm."], "genre": ["Aerial views"],
                          "notes": ["Bird's-eye-view."]}} for n in (1, 6)}
    items[5] = {"item": {"title": "Map 5", "rights_advisory": ["Rights status not evaluated."]}}
    calls = []

    def fake(url):
        calls.append(url)
        if "/maps/?" in url:
            return search
        return items[int(url.split("/item/")[1].split("/")[0])]

    monkeypatch.setattr(sources, "loc_json", fake)
    out = sources.loc("bird's eye view", 5)
    assert [r["source_id"] for r in out] == ["1", "6"]
    r = out[0]
    assert r["title"] == "Map 1" and r["artist"] == "John Bachmann" and r["museum"] == "Library of Congress"
    assert r["image_url"] == IIIF.format(n=1) + "/full/1686,/0/default.jpg"
    assert r["keywords"][0] == "map"
    assert not any("/item/2/" in c or "/item/3/" in c or "/item/4/" in c for c in calls)  # filtered before lookup
    json.dumps(out)


def test_person_names():
    assert sources.person("Glover, E. S. (Eli Sheldon)") == "E. S. Glover"
    assert sources.person("Ruger, A. (Albert), 1829-1899") == "A. Ruger"
    assert sources.person("L. Prang & Co") == "L. Prang & Co"
    assert sources.person("United States. Coast Survey.") == "United States. Coast Survey"


def test_loc_titles():
    assert sources.loc_title("[Map of the Islamic world]") == "Map of the Islamic world"
    assert sources.loc_title("Plan of the city of Boston.") == "Plan of the city of Boston"
    assert sources.loc_title("[Chart] of the coast [and harbor]") == "[Chart] of the coast [and harbor]"


def test_loc_known_items_count_but_arent_looked_up(monkeypatch):
    lookups = []

    def fake(url):
        if "/maps/?" in url:
            return {"results": [result(1), result(7), result(8)]}
        lookups.append(url)
        return {"item": {"title": "x"}}
    monkeypatch.setattr(sources, "loc_json", fake)
    out = sources.loc("plan", 2, known={"loc-1"})
    assert [r["source_id"] for r in out] == ["7"] and len(lookups) == 1


def test_a_failed_search_is_skipped_not_fatal(tmp_path, monkeypatch, capsys):
    """A museum refusing one search (429, 503) skips that search; the run carries on."""
    import sys
    from tools.pool import build
    from tests.conftest import FIXTURE_CONFIG
    from tools import config as cfgmod

    pool_dir = tmp_path / "pool"
    pool_dir.mkdir()
    (pool_dir / "queries.json").write_text(json.dumps(
        {"artic": [{"q": "bad", "limit": 1}, {"q": "good", "limit": 1}], "cleveland": [], "loc": [], "met": []}))
    monkeypatch.setattr(build, "POOL", pool_dir)
    monkeypatch.setattr(build, "ART_DIR", pool_dir / "art")
    monkeypatch.setattr(build, "ART_JSON", pool_dir / "art.json")
    monkeypatch.setattr(build, "SKIP_JSON", pool_dir / "skip.json")
    cfg = cfgmod.load(FIXTURE_CONFIG)
    cfg["art"]["sources"] = ["artic"]
    monkeypatch.setattr(build.cfgmod, "load", lambda *a, **k: cfg)

    def artic(q, limit):
        if q == "bad":
            raise OSError("HTTP Error 429: Too Many Requests")
        return []
    monkeypatch.setattr(build.sources, "artic", artic)
    monkeypatch.setattr(sys, "argv", ["build"])
    build.main()
    out = capsys.readouterr().out
    assert "“bad”: failed" in out and "“good”: 0" in out and "added 0" in out


def _build_in(tmp_path, monkeypatch, queries, sources_on):
    """Point the pool build at an empty pool in tmp_path with these queries."""
    import sys
    from tools.pool import build
    from tests.conftest import FIXTURE_CONFIG
    from tools import config as cfgmod

    pool_dir = tmp_path / "pool"
    pool_dir.mkdir()
    (pool_dir / "queries.json").write_text(json.dumps(queries))
    for name, path in (("POOL", pool_dir), ("ART_DIR", pool_dir / "art"),
                       ("ART_JSON", pool_dir / "art.json"), ("SKIP_JSON", pool_dir / "skip.json")):
        monkeypatch.setattr(build, name, path)
    cfg = cfgmod.load(FIXTURE_CONFIG)
    cfg["art"]["sources"] = sources_on
    monkeypatch.setattr(build.cfgmod, "load", lambda *a, **k: cfg)
    monkeypatch.setattr(sys, "argv", ["build"])
    return build


def test_a_bad_query_fails_the_build(tmp_path, monkeypatch):
    """Only network failures are skipped: a query without its limit is a mistake to fix."""
    build = _build_in(tmp_path, monkeypatch, {"artic": [{"q": "no limit"}], "met": []}, ["artic"])
    monkeypatch.setattr(build.sources, "artic", lambda q, limit: [])
    with pytest.raises(KeyError):
        build.main()


def test_a_failed_met_lookup_is_skipped_not_fatal(tmp_path, monkeypatch, capsys):
    """A Met 429 skips that object; works found before it are still processed."""
    import urllib.error
    build = _build_in(tmp_path, monkeypatch,
                      {"artic": [{"q": "found", "limit": 1}], "met": [1, 2]}, ["artic", "met"])
    work = {"source": "artic", "source_id": "7", "title": "Bridge", "artist": "A", "medium": "etching",
            "keywords": ["etching"], "alt": "", "image_url": "x"}
    monkeypatch.setattr(build.sources, "artic", lambda q, limit: [work])

    def met(oid):
        if oid == 1:
            raise urllib.error.HTTPError("u", 429, "Too Many Requests", {}, None)
        return None
    monkeypatch.setattr(build.sources, "met", met)
    processed = []
    monkeypatch.setattr(build, "process", lambda rec, *a, **k: processed.append(rec["source_id"]))
    build.main()
    assert "met 1: failed" in capsys.readouterr().out and processed == ["7"]


def test_wrong_themes_stay_off():
    """A theme a review marked wrong (skip.json "wrong_themes") isn't tagged again, by the
    build or by --retag; other themes and the content flags are unaffected."""
    from tools.pool import build
    rec = {"source": "cleveland", "source_id": "1", "title": "Heron Maiden Beneath a Willow",
           "medium": "color woodblock print", "keywords": [], "alt": "a nude dancer near the sea"}
    assert build.tags_for(rec) == (["birds", "japanese-prints", "sea"], ["nudity"])
    wrong = {"cleveland-1": ["birds", "sea"], "cleveland-2": ["japanese-prints"]}
    assert build.tags_for(rec, wrong) == (["japanese-prints"], ["nudity"])


def test_unreadable_image_skips_but_render_bug_stops(tmp_path, monkeypatch, capsys):
    """A refused download or an unreadable file skips one work; an error while rendering
    (a bug in framing or dithering) stops the build instead of skipping every work."""
    import urllib.error
    build = _build_in(tmp_path, monkeypatch, {"artic": [{"q": "found", "limit": 3}], "met": []}, ["artic"])
    works = [{"source": "artic", "source_id": n, "title": f"Bridge {n}", "artist": "A", "medium": "etching",
              "keywords": ["etching"], "alt": "", "image_url": n} for n in ("1", "2", "3")]
    monkeypatch.setattr(build.sources, "artic", lambda q, limit: works)

    def get(url):
        if url == "1":
            raise urllib.error.HTTPError("u", 403, "Forbidden", {}, None)
        if url == "2":
            return b"not an image"
        return _png(1600, 1200)
    monkeypatch.setattr(build.sources, "get", get)

    def render(*a, **k):
        raise ZeroDivisionError("bug in render")
    monkeypatch.setattr(build, "render", render)
    with pytest.raises(ZeroDivisionError):
        build.main()
    out = capsys.readouterr().out
    assert "skip artic-1: HTTP Error 403" in out and "skip artic-2: cannot identify" in out


def test_a_cache_error_stops_the_build(tmp_path, monkeypatch):
    """A broken cache folder (here a file in its place) is a local fault, not a skipped work:
    the build stops rather than finishing clean with nothing added."""
    import sys
    build = _build_in(tmp_path, monkeypatch, {"artic": [{"q": "found", "limit": 1}], "met": []}, ["artic"])
    work = {"source": "artic", "source_id": "1", "title": "Bridge", "artist": "A", "medium": "etching",
            "keywords": ["etching"], "alt": "", "image_url": "1"}
    monkeypatch.setattr(build.sources, "artic", lambda q, limit: [work])
    monkeypatch.setattr(build.sources, "get", lambda url: _png(1600, 1200))
    cache = tmp_path / "cache"
    cache.write_text("not a folder")
    monkeypatch.setattr(sys, "argv", ["build", "--cache", str(cache)])
    with pytest.raises(OSError):
        build.main()


def _png(w: int, h: int) -> bytes:
    import io
    from PIL import Image
    buf = io.BytesIO()
    Image.new("L", (w, h), 128).save(buf, "PNG")
    return buf.getvalue()


def test_nga_matches_only_primary_open_access_flat_works(tmp_path):
    (tmp_path / "objects.csv").write_text(
        "objectid,title,attribution,displaydate,medium,classification,accessioned,isvirtual\n"
        "1,Snow at dawn,\"A\r\n\",1899,oil,Painting,1,0\n"
        "2,Winter,B,1900,ink,Drawing,1,0\n"
        "3,Winter,C,1901,bronze,Sculpture,1,0\n"
        "4,Office,D,1902,ink,Print,1,0\n"
        "5,Winter [reverse],D,1902,ink,Print,1,0\n")
    url = "https://api.nga.gov/iiif/02d6ebca-0992-4be5-9e1e-06749ec65449"
    (tmp_path / "published_images.csv").write_text(
        "depictstmsobjectid,viewtype,openaccess,iiifurl\n"
        f"1,detail,1,{url}\n2,primary,0,{url}\n3,primary,1,{url}\n4,primary,1,{url}\n5,primary,1,{url}\n")
    assert sources.nga(tmp_path, "snow winter ice") == []
    with (tmp_path / "published_images.csv").open("a") as f:
        f.write(f"1,primary,1,{url}\n")
    work, = sources.nga(tmp_path, "snow winter ice")
    assert work["source_id"] == "1" and work["artist"] == "A"
    assert work["image_url"] == url + "/full/!1686,1686/0/default.jpg"


@pytest.mark.parametrize("target,limit,expected", [(1, 2, 1), (3, 1, 1), (2, 3, 2)])
def test_pool_target_and_batch_limit(tmp_path, monkeypatch, target, limit, expected):
    import sys
    from PIL import Image
    build = _build_in(tmp_path, monkeypatch, {"artic": [{"q": "snow", "limit": 3}]}, ["artic"])
    build.cfgmod.load()["art"]["pool_target"] = target
    works = [dict(source="artic", source_id=i, title=str(i), artist="A", medium="ink",
                  keywords=["print"]) for i in range(3)]
    monkeypatch.setattr(build.sources, "artic", lambda *a: works)

    def process(r, *args):
        return dict(r, id=build.slug_id(r), phash="ff" * r["source_id"] or "00",
                    layout="portrait", mode="fit", score=1 if r["source_id"] else .2, themes=[]), Image.new("L", (2, 2))

    monkeypatch.setattr(build, "process", process)
    monkeypatch.setattr(sys, "argv", ["build", "--limit", str(limit)])
    build.main()
    assert len(json.loads(build.ART_JSON.read_text())) == expected
    assert not (build.ART_DIR / "artic-0.png").exists()
    build.cfgmod.load()["art"]["pool_target"] = 1
    monkeypatch.setattr(build.sources, "artic", lambda *a: pytest.fail("target already reached"))
    build.main()
    assert len(json.loads(build.ART_JSON.read_text())) == expected


def test_christmas_eve_does_not_flag_nudity():
    from tools.pool.build import tags_for
    work = dict(source="nga", source_id="1", medium="print")
    assert tags_for(dict(work, title="Christmas Eve")) == (["winter"], [])
    assert tags_for(dict(work, title="Adam and Eve"))[1] == ["nudity"]


def test_device_scorecard_joins_slots_to_metrics(tmp_path, capsys):
    import csv
    from tools.pool import scorecard
    record = {"pack_id": "2026-12-20", "revision": 1,
              "cards": [{"slot": 1, "type": "calendar"}, {"slot": 2, "type": "art", "id": "a"}]}
    work = dict(id="a", title="Snow, Ice", layout="wide", score=.8, contrast=.9, balance=.7, fill=.8)
    row, = scorecard.rows(record, {"a": work})
    assert row["slot"] == 2 and row["title"] == work["title"]
    path = tmp_path / "ratings.csv"
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=scorecard.FIELDS)
        writer.writeheader()
        writer.writerow(row)
        writer.writerow(dict(row, rating="Keep"))
    scorecard.summarize([path])
    output = capsys.readouterr().out
    assert "keep 1" in output and "drop 0" in output and "mean score 0.800" in output
