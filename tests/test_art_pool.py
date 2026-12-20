"""Check the committed art and its cache without network or the owner's settings."""
import json

from PIL import Image

from tools.pool import build


def test_reviewed_pool_matches_records_and_cache():
    works = json.loads(build.ART_JSON.read_text())
    skip = json.loads(build.SKIP_JSON.read_text())
    ids = {w["id"] for w in works}
    assert len(ids) == len(works)
    assert ids.isdisjoint(skip["ids"])
    assert ids == {p.stem for p in build.ART_DIR.glob("*.png")}

    hashes = {}
    for work in works:
        key = work["id"]
        assert key == build.slug_id(work)
        assert all(work[k] for k in ("artist", "title", "museum", "license", "url", "image_url")), key
        assert build.tags_for(work, skip["wrong_themes"]) == (work["themes"], work["flags"]), key
        value = int(work["phash"], 16)
        # Use the same distance threshold as ingestion, including across sources.
        for other, previous in hashes.items():
            assert (value ^ previous).bit_count() > build.DUPLICATE_DISTANCE, (key, other)
        hashes[key] = value
        with Image.open(build.ART_DIR / f"{key}.png") as im:
            assert im.size == build.frame.regions(work["captions"])[work["layout"]], key
            im.verify()
