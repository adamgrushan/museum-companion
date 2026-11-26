#!/usr/bin/env python3
"""SMK – Statens Museum for Kunst (National Gallery of Denmark): works on display, from the SMK
Open API (no key).

Images: public-domain works only (public_domain), from the museum's IIIF server; other works go to
restricted.json. Titles are Danish when there's no English one. API: https://open.smk.dk/

Usage: python3 tools/sources/smk.py
"""

from common import Downloader, creator_line, details_line, query_url

MUSEUM_ID = "statens-museum-for-kunst"
API = "https://api.smk.dk/api/v1/art/search/"


def title(row):
    titles = [t for t in row.get("titles") or [] if t.get("title")]
    for t in titles:
        if (t.get("language") or "").lower() in ("engelsk", "english", "en"):
            return t["title"]
    return titles[0]["title"] if titles else None


def run():
    d = Downloader(MUSEUM_ID, delay=0.2, workers=4)
    rows, offset = [], 0
    while True:
        data = d.json(query_url(API, {"keys": "*", "filters": "[on_display:true],[has_image:true]",
                                      "offset": offset, "rows": 100, "lang": "en"}),
                      cache_name=f"search-{offset:05d}.json")
        rows += data.get("items") or []
        offset += len(data.get("items") or [])
        if not data.get("items") or offset >= data.get("found", 0):
            break
    print(f"{MUSEUM_ID}: {len(rows)} works on display")
    works, restricted = [], []
    for row in rows:
        production = row.get("production") or []
        artist = production[0].get("creator") if production else None
        if artist and ", " in artist:  # "Surname, Forename" → "Forename Surname"
            surname, forename = artist.split(", ", 1)
            artist = f"{forename} {surname}"
        dates = row.get("production_date") or []
        dims = row.get("dimensions") or []
        size = " × ".join(f"{x.get('value')} {x.get('unit', '')}".strip() for x in dims[:3] if x.get("value"))
        rec = {
            "id": row["object_number"],
            "title": title(row),
            "artist": artist,
            "creatorInfo": creator_line(artist, dates[0].get("period") if dates else None),
            "details": details_line(", ".join(row.get("techniques") or []), size),
            "url": row.get("frontend_url"),
            "imageURL": row.get("image_native"),
            "onView": True,
        }
        if not rec["title"]:
            continue  # a pack needs a title
        iiif = row.get("image_iiif_id")
        if row.get("public_domain") and iiif:
            works.append((f"{iiif}/full/!1200,1200/0/default.jpg", rec))
        else:
            if iiif:  # in copyright: kept for internal use (common.py)
                rec["_downloadURL"] = f"{iiif}/full/!1200,1200/0/default.jpg"
            elif row.get("image_thumbnail"):
                rec["_downloadURL"] = row["image_thumbnail"]
            restricted.append(rec)
    d.finish(works, restricted, {
        "source": "SMK Open API", "endpoint": API, "selection": "on_display, has_image",
        "imageLicense": "Public domain (public_domain works only)", "terms": "https://open.smk.dk/en/",
    })


if __name__ == "__main__":
    run()
