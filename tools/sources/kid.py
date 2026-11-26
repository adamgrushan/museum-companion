#!/usr/bin/env python3
"""Danish museums in Kunstindeks Danmark (KID, the Agency for Culture and Palaces' national art and
museum catalogue, samlinger.slks.dk): collection objects with images.

Source: the catalogue site's own open JSON API (no token or login; the site has no robots.txt):
https://samlinger.slks.dk/api/es_artworks?museum=<name>&hasReproductions=true (Hydra JSON-LD, 50 records
a page: the most it serves). Records hold title, creators, dates, object names, materials, techniques, dimensions, image paths
and image licences. Images are the catalogue's web images (/upload/..., only about 300-600 px on the long
edge: the largest the site serves).

Selection: KID has an "on display" field, but it's empty for these museums, so each museum gets its
collection objects with images, at most 3,000: paintings and sculpture first (object names like Maleri,
Skulptur, Statuette, Relief, Buste), then an even spread across the rest. onView is never set. The search pages only through its first 10,000
results, so for Designmuseum Danmark (15,000 with images) the choice is made from those.

Museums: vejen-art-museum (Vejen Kunstmuseum), designmuseum-denmark (Designmuseum Danmark),
bornholm-art-museum (Bornholms Kunstmuseum).
louisiana-museum-of-modern-art is in KID but has no images there, so it's skipped.

Rights: an image whose licence is Public Domain / CC0 / CC BY / CC BY-SA goes in artworks.json; anything
else (mostly no licence given) goes to restricted.json for internal use only (see common.py).

Usage: python3 tools/sources/kid.py [museum-id ...]
"""

import json
import os
import sys
import urllib.parse

from common import Downloader, creator_line, details_line

SITE = "https://samlinger.slks.dk"
API = SITE + "/api/es_artworks"
MUSEUMS = {
    "vejen-art-museum": "Vejen Kunstmuseum",
    "designmuseum-denmark": "Designmuseum Danmark",
    "bornholm-art-museum": "Bornholms Kunstmuseum",
}
SKIPPED = {"louisiana-museum-of-modern-art": "KID has no images for Louisiana"}
CAP = 3000
WINDOW = 10000  # the search can't page past its first 10,000 results
PAGE = 50  # the API returns a broken page above 50
FIRST = ("maleri", "skulptur", "statuette", "relief", "buste", "figur", "portræt", "akvarel", "pastel")


def listing(d, museum):
    """Every record with images (the API's totalItems is sometimes wrong on page 1, so page until a short page)."""
    items, page, total = [], 1, 0
    while True:
        query = urllib.parse.urlencode({"museum": museum, "hasReproductions": "true", "lang": "da",
                                        "itemsPerPage": PAGE, "page": page})
        data = d.json(f"{API}?{query}", cache_name=f"list-{page:04d}.json", headers={"Accept": "application/ld+json"})
        total = max(total, data["hydra:totalItems"])
        items += data["hydra:member"]
        if len(data["hydra:member"]) < PAGE or (page + 1) * PAGE > WINDOW:
            print(f"  {museum}: {total} records with images, listed {len(items)}", flush=True)
            return items
        page += 1


def spread(items, n):
    if n <= 0:
        return []
    if len(items) <= n:
        return items
    step = len(items) / n
    return [items[int(i * step)] for i in range(n)]


def dimensions(r):
    out = []
    for part, kind, value, unit in zip(r.get("dimensionPart") or [], r.get("dimensionType") or [],
                                       r.get("dimensionValue") or [], r.get("dimensionUnit") or []):
        if value:
            unit = {"centimeter": "cm", "millimeter": "mm"}.get(unit, unit)
            out.append(f"{(part + ' ') if part and part != 'Samlet' else ''}{kind} {value} {unit}".strip())
    return ", ".join(out[:4]) or None


def run(museum_id):
    if museum_id in SKIPPED:
        print(f"{museum_id}: skipped ({SKIPPED[museum_id]})")
        return
    museum = MUSEUMS[museum_id]
    d = Downloader(museum_id, delay=1.0, workers=1)
    items = [r for r in listing(d, museum) if r.get("reproductions")]
    first = [r for r in items if any(any(w in (o or "").lower() for w in FIRST) for o in r.get("objectNames") or [])]
    first_ids = {r["id"] for r in first}
    rest = [r for r in items if r["id"] not in first_ids]
    chosen = first[:CAP] + spread(rest, CAP - len(first[:CAP]))
    print(f"{museum_id}: {len(items)} with images ({len(first)} paintings/sculpture), taking {len(chosen)}", flush=True)
    works, restricted = [], []
    for r in chosen:
        url = SITE + r["reproductions"][0]
        artist = "; ".join(r.get("creatorsNames") or []) or None
        start, end = r.get("productionStartString"), r.get("productionEndString")
        date = start if not end or end == start else f"{start}–{end}"
        materials = ", ".join(x for x in (r.get("materialPosition") or []) + (r.get("materialNotes") or []) if x)
        techniques = ", ".join(x for x in r.get("techniqueNotes") or [] if x)
        out = {
            "id": r.get("inventoryNumber") or r["id"],
            "title": r.get("title") or ", ".join(r.get("objectNames") or []) or "Uden titel",
            "artist": artist,
            "creatorInfo": creator_line(artist, date),
            "details": details_line(", ".join(r.get("objectNames") or []), materials, techniques, dimensions(r)),
            "url": f"{SITE}/samlinger/{r['id']}",
            "imageURL": url,
        }
        licence = " ".join(x for x in r.get("reproductionLicences") or [] if x).lower()
        is_open = (("public domain" in licence or "cc0" in licence or "cc by" in licence)
                   and "nc" not in licence.replace("cc by", "") and "nd" not in licence.replace("cc by", ""))
        if is_open:
            works.append((url, out))
        else:
            restricted.append({**out, "_downloadURL": url})
    d.finish(works, restricted, {
        "source": "Kunstindeks Danmark (samlinger.slks.dk) open JSON API",
        "endpoint": f"{API}?museum={urllib.parse.quote(museum)}&hasReproductions=true",
        "selection": (f"KID gives no display status for this museum: collection objects with images, not known to be "
                      f"on view; paintings and sculpture first ({len(first)}), then an even spread of the rest, "
                      f"at most {CAP} (of {len(items)})"),
        "imageLicense": "Public Domain / CC0 / CC BY(-SA) per record in artworks.json; everything else restricted "
                        "(internal use only)",
        "imageSize": "the catalogue's web images, about 300-600 px",
        "terms": SITE,
    })


if __name__ == "__main__":
    for museum_id in sys.argv[1:] or list(MUSEUMS):
        run(museum_id)
