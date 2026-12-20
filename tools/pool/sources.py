"""Museum open-access sources (spec: Art pipeline → Fetch).

Each search yields candidate records with a common shape; `image_url` is the
largest practical JPEG. Only public-domain / CC0 works are returned.

- artic: Art Institute of Chicago API + IIIF (public-domain flag).
- cleveland: Cleveland Museum of Art open access (CC0 flag).
- nga: National Gallery of Art open-data CSVs and primary open-access IIIF images.
- met: The Met, by object ID only (its search endpoint now sits behind bot
  protection; object lookups still work).
- loc: Library of Congress Geography and Map Division (maps). Its digitized maps are
  "free to use and reuse unless a Rights Advisory statement is present"; only items
  with no advisory, open access and a date of 1930 or earlier (US public domain) are
  kept, single images only (no multi-sheet sets).
"""
from __future__ import annotations

import csv
import http.client
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

USER_AGENT = "card-pack-builder/0.1 (python urllib)"
ARTIC_FIELDS = ["id", "title", "image_id", "is_public_domain", "artist_title", "date_display",
                "medium_display", "classification_title", "term_titles", "thumbnail"]


# What a museum refusing or dropping a request raises (HTTP 429/503, timeouts, resets, a
# truncated body). Anything else is a bug or a bad query, and should stop the build.
NETWORK_ERRORS = (OSError, http.client.HTTPException)


def get(url: str, data: bytes | None = None, tries: int = 4) -> bytes:
    headers = {"User-Agent": USER_AGENT}
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers)
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                return r.read()
        except Exception:
            if attempt == tries - 1:
                raise
            time.sleep(5 * (attempt + 1))
    raise RuntimeError("unreachable")


def artic(query: str, limit: int) -> list[dict]:
    body = {"q": query, "limit": limit * 2, "fields": ARTIC_FIELDS,
            "query": {"bool": {"must": [{"term": {"is_public_domain": True}}]}}}
    data = json.loads(get("https://api.artic.edu/api/v1/artworks/search", json.dumps(body).encode()))
    out = []
    for a in data["data"]:
        if not a.get("image_id") or not a.get("is_public_domain"):
            continue
        thumb = a.get("thumbnail") or {}
        out.append({
            "source": "artic", "source_id": str(a["id"]), "title": a["title"],
            "artist": a.get("artist_title") or "Unknown artist", "date": a.get("date_display") or "",
            "medium": a.get("medium_display") or "", "museum": "Art Institute of Chicago",
            "license": "CC0", "url": f"https://www.artic.edu/artworks/{a['id']}",
            "image_url": f"https://www.artic.edu/iiif/2/{a['image_id']}/full/1686,/0/default.jpg",
            "keywords": [a.get("classification_title") or ""] + (a.get("term_titles") or []),
            "source_size": [thumb.get("width"), thumb.get("height")],
            "alt": thumb.get("alt_text") or "",
        })
        if len(out) == limit:
            break
    return out


def cleveland(query: str, limit: int, types=("Print", "Drawing")) -> list[dict]:
    out = []
    for t in types:
        params = urllib.parse.urlencode({"q": query, "cc0": 1, "has_image": 1, "type": t, "limit": limit})
        data = json.loads(get(f"https://openaccess-api.clevelandart.org/api/artworks/?{params}"))
        for a in data["data"]:
            img = (a.get("images") or {}).get("print") or (a.get("images") or {}).get("web")
            if not img or a.get("share_license_status") != "CC0":
                continue
            creators = a.get("creators") or []
            out.append({
                "source": "cleveland", "source_id": str(a["id"]), "title": a["title"],
                "artist": creators[0]["description"].split(" (")[0] if creators else "Unknown artist",
                "date": a.get("creation_date") or "", "medium": a.get("technique") or "",
                "museum": "Cleveland Museum of Art", "license": "CC0", "url": a["url"],
                "image_url": img["url"],
                "keywords": [a.get("type") or "", a.get("technique") or "", a.get("department") or ""]
                + [c.get("description", "") if isinstance(c, dict) else str(c) for c in (a.get("culture") or [])],
                "source_size": [int(img.get("width") or 0), int(img.get("height") or 0)],
                "alt": a.get("description") or "",
            })
    return out[:limit]


def met(object_id: int) -> dict | None:
    a = json.loads(get(f"https://collectionapi.metmuseum.org/public/collection/v1/objects/{object_id}"))
    if not a.get("isPublicDomain") or not a.get("primaryImage"):
        return None
    return {
        "source": "met", "source_id": str(a["objectID"]), "title": a["title"],
        "artist": a.get("artistDisplayName") or "Unknown artist", "date": a.get("objectDate") or "",
        "medium": a.get("medium") or "", "museum": "The Met", "license": "CC0",
        "url": a["objectURL"], "image_url": a["primaryImage"],
        "keywords": [a.get("classification") or "", a.get("department") or "", a.get("culture") or ""]
        + [t["term"] for t in (a.get("tags") or [])],
        "source_size": [None, None], "alt": "",
    }


LOC_LAST_YEAR = 1930  # published before 1931: public domain in the US in 2026
LOC_PAUSE = 1.5       # seconds between loc.gov calls (it answers bursts with 503 or 429)


def loc_json(url: str) -> dict:
    time.sleep(LOC_PAUSE)
    return json.loads(get(url))


def person(name: str) -> str:
    """'Bachmann, John, active 1849-1885' → 'John Bachmann'; firms stay as they are."""
    name = re.sub(r",?\s*(active|approximately|ca\.|born|died|\d{3,4}).*$", "", name)
    name = re.sub(r"\s*\([^)]*\)", "", name).strip(" ,")
    name = re.sub(r"(\w{3,})\.$", r"\1", name)  # a closing full stop, not an initial's
    parts = [x.strip() for x in name.split(",")]
    if len(parts) == 2 and parts[1] and not re.search(r"&|\bco\b|company|survey|office|bureau", name, re.I):
        return f"{parts[1]} {parts[0]}"
    return name or "Unknown mapmaker"


def loc_year(value) -> int | None:
    m = re.search(r"\d{4}", str(value or ""))
    return int(m.group(0)) if m else None


def loc_title(title: str) -> str:
    """Drop a closing full stop or slash, and the brackets around a cataloguer's title."""
    title = re.sub(r"\s*[./:;]+$", "", title.strip())
    return title[1:-1] if title.startswith("[") and title.endswith("]") and title.count("[") == 1 else title


def loc(query: str, limit: int, known=frozenset()) -> list[dict]:
    """Up to `limit` maps for a search. IDs in `known` (already in the pool or skipped)
    count toward the limit, as with the other sources, but aren't looked up again."""
    params = urllib.parse.urlencode({"q": query, "fo": "json", "c": min(100, limit * 4),
                                     "fa": "online-format:image|partof:geography and map division"})
    data = loc_json(f"https://www.loc.gov/maps/?{params}")
    out, taken = [], 0
    for r in data.get("results", []):
        if taken == limit:
            break
        year = loc_year(r.get("date"))
        res = r.get("resources") or [{}]
        iiif = next((u.split("/full/")[0] for u in r.get("image_url", []) if "/image-services/iiif/" in u), None)
        if (r.get("access_restricted") or r.get("rights_advisory") or not year or year > LOC_LAST_YEAR
                or not iiif or len(res) != 1 or res[0].get("files", 1) != 1):
            continue
        source_id = r["url"].rstrip("/").rsplit("/", 1)[-1]
        if f"loc-{source_id}" in known:
            taken += 1
            continue
        item = loc_json(r["url"].rstrip("/") + "/?fo=json").get("item") or {}
        if item.get("rights_advisory") or item.get("access_advisory"):
            continue
        names = item.get("contributor_names") or []
        notes = [n for n in item.get("notes") or [] if len(n) < 200][:4]
        out.append({
            "source": "loc", "source_id": source_id,
            "title": loc_title(item.get("title") or r["title"]),
            "artist": person(names[0]) if names else "Unknown mapmaker",
            "date": str(item.get("date") or year), "medium": "; ".join(item.get("medium") or []) or "map",
            "museum": "Library of Congress", "license": "Public domain (no known restrictions)",
            "url": r["url"], "image_url": f"{iiif}/full/1686,/0/default.jpg",
            "keywords": ["map"] + (item.get("genre") or []) + (r.get("subject") or [])[:6],
            "source_size": [None, None], "alt": " ".join(notes),
        })
        taken += 1
    return out


def nga(directory: Path, query: str) -> list[dict]:
    """Join NGA open-data objects to primary open-access images in one pass per CSV.

    Match any whole title word. Keep the large catalog files outside the repository.
    """
    words = set(query.casefold().split())
    works = {}
    with (directory / "objects.csv").open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            if row["classification"] not in {"Print", "Drawing", "Painting"}:
                continue
            if row["accessioned"] != "1" or row["isvirtual"] != "0":
                continue
            if row["title"].casefold().endswith("[reverse]"):
                continue
            if words.intersection(re.findall(r"\w+", row["title"].casefold())):
                works[row["objectid"]] = row
    out = []
    with (directory / "published_images.csv").open(encoding="utf-8-sig", newline="") as f:
        for image in csv.DictReader(f):
            oid = image["depictstmsobjectid"]
            if oid not in works or image["viewtype"] != "primary" or image["openaccess"] != "1":
                continue
            if not re.fullmatch(r"https://api\.nga\.gov/iiif/[0-9a-f-]{36}", image["iiifurl"]):
                continue
            row = works.pop(oid)
            out.append({
                "source": "nga", "source_id": oid, "title": row["title"].strip(),
                "artist": row["attribution"].strip() or "Unknown artist", "date": row["displaydate"].strip(),
                "medium": row["medium"], "museum": "National Gallery of Art",
                "license": "Public domain",
                "url": f"https://www.nga.gov/collection/art-object-page.{oid}.html",
                "image_url": image["iiifurl"] + "/full/!1686,1686/0/default.jpg",
                "keywords": [row["classification"]], "alt": image.get("assistivetext", ""),
            })
    return out
