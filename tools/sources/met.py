#!/usr/bin/env python3
"""The Metropolitan Museum of Art and The Met Cloisters, from the Met Collection API (no key).

  metropolitan-museum-of-art   paintings on view (any department except The Cloisters)
  the-cloisters                everything on view at The Met Cloisters (department 7)

Images: public-domain works only (isPublicDomain), CC0 under the Met's Open Access policy; other
works have no image in the API and go to restricted.json. API: https://metmuseum.github.io/
(the v1 search was retired on 2026-10-01; v1.1 is paginated).

Usage: python3 tools/sources/met.py [metropolitan-museum-of-art|the-cloisters ...]
"""

import sys

from common import Downloader, creator_line, details_line, query_url

API = "https://collectionapi.metmuseum.org/public/collection"
MIRROR = "https://storage.googleapis.com/gcs-public-data--met"
CLOISTERS_DEPARTMENT = 7
SELECTIONS = {
    "metropolitan-museum-of-art": {"isOnView": "true", "hasImages": "true", "medium": "Paintings", "q": "*"},
    "the-cloisters": {"isOnView": "true", "hasImages": "true", "departmentId": CLOISTERS_DEPARTMENT, "q": "*"},
}
ALIASES = {"cloisters": "the-cloisters"}  # its ID before it followed tools/packs/import_museum_list.py


def object_ids(d, museum_id):
    ids, offset, limit = [], 0, 500
    while True:
        page = d.json(query_url(f"{API}/v1.1/search", {**SELECTIONS[museum_id], "offset": offset, "limit": limit}),
                      cache_name=f"search-{offset:06d}.json")
        batch = page.get("objectIDs") or []
        ids += batch
        offset += len(batch)
        if not batch or offset >= page.get("total", 0):
            return ids


def record(obj):
    artist = obj.get("artistDisplayName") or None
    return {
        "id": obj["accessionNumber"],
        "title": obj.get("title") or obj.get("objectName"),
        "artist": artist,
        "creatorInfo": creator_line(artist, obj.get("objectDate")),
        "details": details_line(obj.get("medium"), obj.get("dimensions")),
        "url": obj.get("objectURL"),
        "imageURL": obj.get("primaryImage") or None,
        "wikidataID": (obj.get("objectWikidata_URL") or "").rsplit("/", 1)[-1] or None,
        "artistWikidataID": (obj.get("artistWikidata_URL") or "").rsplit("/", 1)[-1] or None,
        "onView": True,
    }


def run(museum_id):
    # The Met's bot protection blocks this machine after a burst (it did at ~10 requests/s, despite
    # the documented 80/s limit), so go slowly. Cached records aren't fetched again.
    d = Downloader(museum_id, delay=1.5, workers=1)
    ids = object_ids(d, museum_id)
    print(f"{museum_id}: {len(ids)} objects match")
    works, restricted = [], []
    for number, object_id in enumerate(ids, 1):
        try:
            obj = d.json(f"{API}/v1/objects/{object_id}", cache_name=f"objects/{object_id}.json")
        except Exception as error:
            print(f"  object {object_id}: {error}", file=sys.stderr)
            continue
        if museum_id == "metropolitan-museum-of-art" and obj.get("department") == "The Cloisters":
            continue
        rec = record(obj)
        if obj.get("isPublicDomain") and (obj.get("primaryImageSmall") or obj.get("primaryImage")):
            # images.metmuseum.org now answers this machine with a bot-check page, so the images come
            # from the Met's Open Access mirror in Google Cloud's public datasets (full size; shrunk).
            works.append((f"{MIRROR}/{object_id}/0.jpg", rec))
        else:
            restricted.append(rec)
        if number % 250 == 0:
            print(f"  records {number}/{len(ids)}")
    d.delay, d.workers, d.max_side = 0.25, 4, 1200  # the mirror is a CDN, not the Met's servers
    d.finish(works, restricted, {
        "source": "Met Collection API; images from the Met Open Access mirror (Google Cloud public datasets)",
        "endpoint": API, "imageMirror": MIRROR, "selection": SELECTIONS[museum_id],
        "imageLicense": "CC0 (Met Open Access, public-domain works only)",
        "terms": "https://www.metmuseum.org/policies/terms-and-conditions",
    })


if __name__ == "__main__":
    for museum_id in sys.argv[1:] or list(SELECTIONS):
        run(ALIASES.get(museum_id, museum_id))
