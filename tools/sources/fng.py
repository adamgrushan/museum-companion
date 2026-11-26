#!/usr/bin/env python3
"""Finnish National Gallery (Ateneum, Sinebrychoff Art Museum, Kiasma): works on view, from the FNG's
open data dump.

Source: https://kokoelma.kansallisgalleria.fi/api/v1/objects, the documented full dump of every public
object (gzipped JSON, about 90,000 records; "Authentication is not required", per the API docs at
/api/swagger). It is fetched once into data/sources/ateneum/cache/ and shared by the three museums.
Images come from the same site (/media-assets/1/jpg/1000/<id>.jpg); its robots.txt asks for
"Crawl-delay: 5", so they're fetched one every 5 seconds.

Selection: works in an exhibition that is running today at the museum (the record's exhibitions with the
museum as location, started, and with no end date or one in the future: Ateneum's collection exhibition
"A Question of Time", Sinebrychoff's House Museum and collection hang, Kiasma's collection exhibition and
the current temporary shows), with an image. onView is set.

Rights: the API docs say every image it publishes is CC0, and each media record says "CC0": artworks.json.
The dump withholds images of works in copyright, so those (and all of Kiasma's) can't be included.

Usage: python3 tools/sources/fng.py [museum-id ...]
"""

import datetime
import gzip
import json
import os
import sys

from common import OUT_ROOT, Downloader, creator_line, details_line

SITE = "https://kokoelma.kansallisgalleria.fi"
DUMP = os.path.join(OUT_ROOT, "ateneum", "cache", "objects.json.gz")
MUSEUMS = {
    "ateneum": "Ateneumin taidemuseo",
    "sinebrychoff-art-museum": "Sinebrychoffin taidemuseo",
    "kiasma": "Nykytaiteen museo Kiasma",
}


def load(d):
    if not os.path.exists(DUMP):
        body = d.get(f"{SITE}/api/v1/objects", headers={"Accept-Encoding": "gzip"})
        os.makedirs(os.path.dirname(DUMP), exist_ok=True)
        with open(DUMP + ".part", "wb") as f:
            f.write(body)
        os.replace(DUMP + ".part", DUMP)
    with open(DUMP, "rb") as f:
        data = f.read()
    return json.loads(gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data)


def lang(value, *order):
    if isinstance(value, dict):
        for key in order or ("en", "fi", "sv"):
            if (value.get(key) or "").strip():
                return value[key].strip()
    return None


def showing(record, location, today):
    for e in record.get("exhibitions") or []:
        if location in (e.get("location") or "") and (e.get("startDate") or "0") <= today <= (e.get("endDate") or "9999"):
            return e.get("title")
    return None


def artist_name(record):
    names = []
    for p in record.get("people") or []:
        if ((p.get("role") or {}).get("en") or "").lower() in ("artist", "", "maker", "designer"):
            name = " ".join(x for x in (p.get("firstName"), p.get("familyName")) if x)
            if name and name.lower() not in ("tekijä ei tiedossa", "okänd", "unknown", "tuntematon"):
                names.append(name)
    return ", ".join(names[:3]) or None


def run(museum_id, objects, today):
    location = MUSEUMS[museum_id]
    d = Downloader(museum_id, delay=5.0, workers=1)  # robots.txt: Crawl-delay 5
    works, without_image = [], 0
    for r in objects:
        exhibition = showing(r, location, today)
        if not exhibition:
            continue
        media = [m for m in r.get("multimedia") or [] if (m.get("jpg") or {}).get("1000")]
        if not media:
            without_image += 1
            continue
        m = media[0]
        artist = artist_name(r)
        years = [y for y in (r.get("yearFrom"), r.get("yearTo")) if y]
        date = "–".join(dict.fromkeys(str(y) for y in years)) or None
        dims = []
        for dim in r.get("dimensions") or []:
            values = [str(v) for v in dim.get("measurements") or [] if v]
            if values:
                dims.append(" x ".join(values) + " " + (dim.get("unit") or ""))
        title = lang(r.get("title")) or "Untitled"
        url = SITE + m["jpg"]["1000"]
        works.append((url, {
            "id": r.get("inventoryNumber") or str(r["objectId"]),
            "title": title,
            "artist": artist,
            "creatorInfo": creator_line(artist, date),
            "details": details_line(", ".join(x for x in (lang(v) for v in r.get("materials") or []) if x),
                                    "; ".join(dims).strip()),
            "url": f"{SITE}/en/object/{r['objectId']}",
            "imageURL": url,
            "onView": True,
            "writeup": lang(r.get("description"), "en"),
            "writeupDutch": None if lang(r.get("description"), "en") else lang(r.get("description"), "fi", "sv"),
        }))
    print(f"{museum_id}: {len(works)} on view with an image, {without_image} on view without one", flush=True)
    d.finish(works, [], {
        "source": "Finnish National Gallery open data: full object dump (kokoelma.kansallisgalleria.fi/api/v1/objects)",
        "endpoint": f"{SITE}/api/v1/objects",
        "selection": (f"works in an exhibition running on {today} at the museum (exhibition location '{location}'), "
                      f"with an image; {without_image} works on view have no image in the open data (in copyright)"),
        "imageLicense": "CC0 (FNG open data: every published image is CC0)",
        "terms": f"{SITE}/api/swagger",
    })


if __name__ == "__main__":
    today = datetime.date.today().isoformat()
    objects = load(Downloader("ateneum", delay=5.0))
    for museum_id in sys.argv[1:] or list(MUSEUMS):
        run(museum_id, objects, today)
