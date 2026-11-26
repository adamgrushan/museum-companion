#!/usr/bin/env python3
"""The Art Institute of Chicago: paintings on view, from its public API (no key).

Images: public-domain works only (is_public_domain), CC0, from the museum's IIIF server at 843 px,
the size the museum recommends. Descriptions are CC BY 4.0 (attribution: Art Institute of Chicago).
API: https://api.artic.edu/docs/

Usage: python3 tools/sources/aic.py
"""

from common import USER_AGENT, Downloader, clean, details_line, query_url

MUSEUM_ID = "art-institute-of-chicago"
API = "https://api.artic.edu/api/v1/artworks/search"
FIELDS = ("id,title,main_reference_number,artist_title,artist_display,date_display,medium_display,dimensions,"
          "image_id,is_public_domain,description,short_description,provenance_text,gallery_title,is_on_view,"
          "artwork_type_title")
# The museum asks API users to identify themselves with this header.
HEADERS = {"AIC-User-Agent": USER_AGENT}


def run():
    d = Downloader(MUSEUM_ID, delay=0.2, workers=4)
    d.image_headers = HEADERS  # the IIIF server refuses requests without it
    rows, page = [], 1
    while True:
        data = d.json(query_url(API, {
            "query[bool][must][][term][is_on_view]": "true",
            "query[bool][must][][term][artwork_type_title.keyword]": "Painting",
            "fields": FIELDS, "limit": 100, "page": page}), cache_name=f"search-{page:04d}.json", headers=HEADERS)
        rows += data["data"]
        if page >= data["pagination"]["total_pages"]:
            break
        page += 1
    print(f"{MUSEUM_ID}: {len(rows)} paintings on view")
    iiif = data.get("config", {}).get("iiif_url", "https://www.artic.edu/iiif/2")
    works, restricted = [], []
    for row in rows:
        rec = {
            "id": row["main_reference_number"],
            "title": row.get("title"),
            "artist": row.get("artist_title"),
            "creatorInfo": (row.get("artist_display") or "").replace("\n", ", ") or None,
            "details": details_line(row.get("medium_display"), row.get("dimensions")),
            "url": f"https://www.artic.edu/artworks/{row['id']}",
            "writeup": clean(row.get("description")) or clean(row.get("short_description")),
            "provenance": clean(row.get("provenance_text")),
            "onView": True,
        }
        if row.get("image_id"):
            rec["imageURL"] = f"{iiif}/{row['image_id']}/full/1686,/0/default.jpg"
        if row.get("is_public_domain") and row.get("image_id"):
            works.append((f"{iiif}/{row['image_id']}/full/843,/0/default.jpg", rec))
        else:
            if row.get("image_id"):  # in copyright: kept for internal use (common.py)
                rec["_downloadURL"] = f"{iiif}/{row['image_id']}/full/843,/0/default.jpg"
            restricted.append(rec)
    d.finish(works, restricted, {
        "source": "Art Institute of Chicago API", "endpoint": API,
        "selection": "is_on_view and artwork_type_title = Painting",
        "imageLicense": "CC0 (public-domain works only)", "textLicense": "descriptions CC BY 4.0",
        "terms": "https://www.artic.edu/terms",
    })


if __name__ == "__main__":
    run()
