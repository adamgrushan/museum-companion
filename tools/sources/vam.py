#!/usr/bin/env python3
"""Victoria and Albert Museum (South Kensington): works on display, from the V&A Collections API v2 (no key).

API: https://api.vam.ac.uk/v2/objects/search with on_display_at=southken (records whose current location is a
display location at the South Kensington site), images_exist=1, data_profile=full (one request returns the full
records, including gallery labels). Images come through the V&A's IIIF server (framemark.vam.ac.uk), requested at
!1100,1100 (long edge up to 1,100 px).

Selection: priority to paintings, miniatures, drawings and prints, then sculpture (statues, busts, reliefs,
figures), then a round-robin across the other object types on display (the 100 most common), so the rest is a
varied, visually distinctive mix rather than 3,000 vases; at most 3,000 works in all.

Rights: the API gives no per-work image licence; the V&A's images are (c) V&A / the lenders and the artists, so
every work goes to restricted.json with the IIIF image in images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/vam.py
"""

import sys

from common import Downloader, clean, creator_line, details_line, query_url

MUSEUM_ID = "victoria-and-albert-museum"
API = "https://api.vam.ac.uk/v2/objects/search"
CAP = 3000
PAGE = 100
TIER_ONE = ["Oil painting", "Painting", "Watercolour", "Miniature", "Pastel", "Drawing", "Print", "Panel painting",
            "Icon", "Tapestry", "Poster", "Photograph"]
TIER_TWO = ["Sculpture", "Statue", "Statuette", "Bust", "Relief", "Head", "Figure group", "Group", "Figure", "Mask",
            "Effigy", "Sculpture group", "Roundel", "Plaque"]
BASE = {"on_display_at": "southken", "images_exist": 1, "data_profile": "full", "page_size": PAGE}


def pull(d, tag, want, extra):
    """Records (on display at South Kensington) matching extra, up to want."""
    rows, page = [], 1
    while len(rows) < want:
        data = d.json(query_url(API, {**BASE, **extra, "page": page}), cache_name=f"{tag}-{page:03d}.json")
        rows += data["records"]
        if page >= data["info"]["pages"] or not data["records"]:
            break
        page += 1
    return rows[:want]


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    chosen, seen = [], set()

    def add(rows):
        for r in rows:
            loc = r.get("_currentLocation") or {}
            if r["systemNumber"] in seen or len(chosen) >= CAP or not (loc.get("onDisplay") and loc.get("site") == "VA"):
                continue
            if not r.get("_primaryImageId"):
                continue
            seen.add(r["systemNumber"])
            chosen.append(r)

    for t in TIER_ONE + TIER_TWO:
        add(pull(d, "t-" + t.replace(" ", "_"), CAP, {"kw_object_type": t}))
        print(f"  {t}: {len(chosen)} so far")
    # the other object types, most common first, taken round-robin
    first = d.json(query_url(API, {"on_display_at": "southken", "images_exist": 1, "page_size": 1, "cluster_size": 100}),
                   cache_name="clusters.json")
    skip = set(TIER_ONE + TIER_TWO) | {"Fragment"}
    types = [t["value"] for t in first["clusters"]["object_type"]["terms"] if t["value"] not in skip and t["count"] >= 20]
    print(f"{len(types)} other object types")
    quota = 1
    columns = {}
    while len(chosen) < CAP and quota <= 40:
        before = len(chosen)
        for t in types:
            if len(chosen) >= CAP:
                break
            columns.setdefault(t, [])
            if len(columns[t]) < quota * 2:  # fetch lazily, 2 pages' worth at most per type kept in cache
                columns[t] = pull(d, "o-" + t.replace(" ", "_").replace("/", "_"), PAGE * 3, {"kw_object_type": t})
            add(columns[t][(quota - 1) * 3:quota * 3])
        quota += 1
        if len(chosen) == before and quota > 35:
            break
    print(f"{MUSEUM_ID}: {len(chosen)} works chosen")

    restricted = []
    for r in chosen:
        sid = r["systemNumber"]
        maker = (r.get("_primaryMaker") or {}).get("name") or None
        titles = r.get("titles") or []
        title = r.get("_primaryTitle") or (titles[0]["title"] if titles else None) or r.get("objectType")
        dims = "; ".join(f'{x["dimension"].lower()} {x["value"]} {x["unit"]}' for x in r.get("dimensions") or []
                         if x.get("value") and x.get("unit")) or None
        labels = [clean(x.get("text")) for x in r.get("galleryLabels") or []]
        label = "\n\n".join(x for x in labels if x) or None
        url = f"https://collections.vam.ac.uk/item/{sid}/"
        image = f'https://framemark.vam.ac.uk/collections/{r["_primaryImageId"]}/full/!1100,1100/0/default.jpg'
        restricted.append({
            "id": r["accessionNumber"] or sid,
            "title": (title or "").strip(),
            "artist": maker,
            "creatorInfo": creator_line(maker, r.get("_primaryDate")),
            "details": details_line(clean(r.get("materialsAndTechniques")), dims or clean(r.get("dimensionsNote"))),
            "url": url,
            "imageURL": image,
            "onView": True,
            "galleryText": label,
            "writeup": clean(r.get("summaryDescription")) or clean(r.get("briefDescription")),
            "_downloadURL": image,
        })
    # accession numbers can repeat between objects: make the ID unique
    counts = {}
    for rec in restricted:
        counts[rec["id"]] = counts.get(rec["id"], 0) + 1
    for rec, r in zip(restricted, chosen):
        if counts[rec["id"]] > 1:
            rec["id"] = f'{rec["id"]} ({r["systemNumber"]})'
    d.finish([], restricted, {
        "source": "V&A Collections API v2", "endpoint": API,
        "selection": ("works on display at V&A South Kensington (on_display_at=southken, with an image), at most 3,000: "
                      "paintings, miniatures, drawings, prints, posters, photographs and tapestries first, then sculpture "
                      "(statues, busts, reliefs, figures), then a round-robin across the other most common object types"),
        "imageLicense": "(c) V&A / lenders / artists; the API gives no open licence per work: internal use only",
        "terms": "https://www.vam.ac.uk/info/va-websites-terms-conditions",
    })


if __name__ == "__main__":
    sys.exit(run())
