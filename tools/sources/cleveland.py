#!/usr/bin/env python3
"""The Cleveland Museum of Art: paintings on view, from its Open Access API (no key).

Images and data: CC0 for works marked share_license_status = CC0; copyrighted works go to
restricted.json without an image. The wall label text becomes galleryText.
API: https://openaccess-api.clevelandart.org/

Usage: python3 tools/sources/cleveland.py
"""

from common import Downloader, clean, creator_line, details_line, query_url

MUSEUM_ID = "cleveland-museum-of-art"
API = "https://openaccess-api.clevelandart.org/api/artworks/"


def run():
    d = Downloader(MUSEUM_ID, delay=0.2, workers=4)
    rows, skip = [], 0
    while True:
        data = d.json(query_url(API, {"currently_on_view": 1, "type": "Painting", "has_image": 1,
                                      "limit": 100, "skip": skip}), cache_name=f"search-{skip:05d}.json")
        rows += data["data"]
        skip += len(data["data"])
        if not data["data"] or skip >= data["info"]["total"]:
            break
    print(f"{MUSEUM_ID}: {len(rows)} paintings on view")
    works, restricted = [], []
    for row in rows:
        creators = row.get("creators") or []
        artist = creators[0].get("description", "").split(" (")[0] if creators else None
        provenance = "\n".join(p.get("description", "") for p in row.get("provenance") or [] if p.get("description"))
        images = row.get("images") or {}
        rec = {
            "id": row["accession_number"],
            "title": row.get("title"),
            "artist": artist or None,
            "creatorInfo": creator_line(artist, row.get("creation_date")),
            "details": details_line(row.get("technique"), row.get("measurements")),
            "url": row.get("url"),
            "imageURL": (images.get("print") or {}).get("url"),
            "galleryText": clean(row.get("wall_description")),
            "writeup": clean(row.get("description")),
            "provenance": clean(provenance),
            "onView": True,
        }
        web = (images.get("web") or {}).get("url")
        if row.get("share_license_status") == "CC0" and web:
            works.append((web, rec))
        else:
            restricted.append(rec)
    d.finish(works, restricted, {
        "source": "Cleveland Museum of Art Open Access API", "endpoint": API,
        "selection": "currently_on_view, type = Painting, has_image",
        "imageLicense": "CC0 (share_license_status = CC0 only)",
        "terms": "https://www.clevelandart.org/open-access",
    })


if __name__ == "__main__":
    run()
