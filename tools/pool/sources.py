"""Museum open-access sources (spec: Art pipeline → Fetch).

Each search yields candidate records with a common shape; `image_url` is the
largest practical JPEG. Only public-domain / CC0 works are returned.

- artic: Art Institute of Chicago API + IIIF (public-domain flag).
- cleveland: Cleveland Museum of Art open access (CC0 flag).
- met: The Met, by object ID only (its search endpoint now sits behind bot
  protection; object lookups still work).
"""
from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request

USER_AGENT = "card-pack-builder/0.1 (python urllib)"
ARTIC_FIELDS = ["id", "title", "image_id", "is_public_domain", "artist_title", "date_display",
                "medium_display", "classification_title", "term_titles", "thumbnail"]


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
