#!/usr/bin/env python3
"""Municipal Art Gallery of Thessaloniki (Δημοτική Πινακοθήκη Θεσσαλονίκης): its "Artworks" collection in the
Municipality of Thessaloniki's digital repository.

Source: https://repository.thessaloniki.gr/ is a DSpace 7 front end over the public DSpace REST API at
https://dspace.thessaloniki.gr/server/api (no key; robots.txt allows it). The "Artworks" collection
(89104ad6-d505-4733-adf3-8a2c190e6b13, ~515 items) is searched with /discover/search/objects?scope=<collection>;
each item's metadata gives title, creator, date, type, medium, size, identifiers, rights and current location, and
its THUMBNAIL bundle holds the only image the repository publishes (~200 px). One request a second.

Selection: every artwork in the collection with an image whose current location is the Municipal Art Gallery
(the site doesn't say what is on view). Images are small (~200 px), so matching will be weaker than usual.

Rights: items are marked CC BY-NC 4.0 (non-commercial), which isn't fully open, so every work goes to
restricted.json with the repository's image in images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/thessaloniki.py
"""

import sys

from common import Downloader, creator_line, details_line, query_url

MUSEUM_ID = "municipal-art-gallery-of-thessaloniki"
API = "https://dspace.thessaloniki.gr/server/api"
COLLECTION = "89104ad6-d505-4733-adf3-8a2c190e6b13"
SITE = "https://repository.thessaloniki.gr"


def first(meta, key):
    vals = meta.get(key) or []
    return vals[0]["value"] if vals else None


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    items, page = [], 0
    while True:
        data = d.json(query_url(API + "/discover/search/objects", {"scope": COLLECTION, "dsoType": "ITEM", "size": 100,
                                                                    "page": page}), f"search-{page:03d}.json")
        result = data["_embedded"]["searchResult"]
        items += [o["_embedded"]["indexableObject"] for o in result["_embedded"]["objects"]]
        if page + 1 >= result["page"]["totalPages"]:
            break
        page += 1
    print(f"{MUSEUM_ID}: {len(items)} artworks", flush=True)
    restricted = []
    for item in items:
        meta = item.get("metadata") or {}
        location = first(meta, "edm.CurrentLocation") or ""
        if location and "ΠΙΝΑΚΟΘΗΚΗ" not in location.upper():
            continue
        try:
            bundles = d.json(f"{API}/core/items/{item['uuid']}/bundles?embed=bitstreams", f"bundles/{item['uuid']}.json")
        except Exception as error:
            print(f"  {item['uuid']}: {error}", file=sys.stderr)
            continue
        url = None
        for bundle in sorted(bundles.get("_embedded", {}).get("bundles", []), key=lambda b: b["name"] != "ORIGINAL"):
            streams = bundle.get("_embedded", {}).get("bitstreams", {}).get("_embedded", {}).get("bitstreams", [])
            if streams:
                url = streams[0]["_links"]["content"]["href"]
                break
        if not url:
            continue
        artist = first(meta, "dc.creator")
        restricted.append({
            "id": first(meta, "dc.identifier.other") or first(meta, "dc.identifier") or item["uuid"],
            "title": first(meta, "dc.title") or item.get("name") or "Χωρίς τίτλο",
            "artist": artist,
            "creatorInfo": creator_line(artist, first(meta, "dcterms.created")),
            "details": details_line(first(meta, "dc.type"), first(meta, "dcterms.medium"),
                                    f"{first(meta, 'dcterms.extend')} cm" if first(meta, "dcterms.extend") else None),
            "url": f"{SITE}/en/items/{item['uuid']}",
            "imageURL": url,
            "_downloadURL": url,
        })
    seen = set()
    for rec in restricted:
        if rec["id"] in seen:
            rec["id"] += " (" + rec["url"].rsplit("/", 1)[1][:8] + ")"
        seen.add(rec["id"])
    d.finish([], restricted, {
        "source": "dspace.thessaloniki.gr REST API (the Municipality of Thessaloniki's repository, 'Artworks' collection)",
        "endpoint": API + "/discover/search/objects?scope=" + COLLECTION,
        "selection": "every artwork in the repository's Artworks collection located at the Municipal Art Gallery, with an "
                     "image (display status not given); images are ~200 px thumbnails, the only size published",
        "imageLicense": "CC BY-NC 4.0 (non-commercial): kept restricted, internal use only",
        "terms": SITE + "/en",
    })


if __name__ == "__main__":
    run()
