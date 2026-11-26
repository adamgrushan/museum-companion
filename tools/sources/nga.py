#!/usr/bin/env python3
"""The National Gallery of Art, Washington: paintings on view, from its open-data CSVs on GitHub.

On view = the object's location is a public gallery (locations.csv publicaccess = 1, a room set).
Images: open-access images only (published_images.csv openaccess = 1, CC0), from the museum's
IIIF server. Data: https://github.com/NationalGalleryOfArt/opendata (CC0).

Usage: python3 tools/sources/nga.py
"""

import csv
import io
import os
import sys

from common import Downloader, details_line

MUSEUM_ID = "national-gallery-of-art"
RAW = "https://raw.githubusercontent.com/NationalGalleryOfArt/opendata/main/data/"
csv.field_size_limit(sys.maxsize)


def table(d, name):
    path = os.path.join(d.cache, name)
    if not os.path.exists(path):
        print(f"  downloading {name}")
        data = d.get(RAW + name)
        with open(path, "wb") as f:
            f.write(data)
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def run():
    d = Downloader(MUSEUM_ID, delay=0.15, workers=4)
    galleries = {row["locationid"] for row in table(d, "locations.csv") if row["publicaccess"] == "1" and row["room"]}
    objects = [o for o in table(d, "objects.csv")
               if o["classification"] == "Painting" and o["locationid"] in galleries and o["isvirtual"] != "1"]
    print(f"{MUSEUM_ID}: {len(objects)} paintings on view")
    images = {}
    for row in table(d, "published_images.csv"):
        if row["viewtype"] == "primary" and row["depictstmsobjectid"] not in images:
            images[row["depictstmsobjectid"]] = row
    works, restricted = [], []
    for o in objects:
        rec = {
            "id": o["accessionnum"],
            "title": o["title"],
            "artist": o["attribution"] or None,
            "creatorInfo": ", ".join(p for p in (o["attribution"], o["displaydate"]) if p) or None,
            "details": details_line(o["medium"], o["dimensions"]),
            "url": f"https://www.nga.gov/collection/art-object-page.{o['objectid']}.html",
            "provenance": o["provenancetext"] or None,
            "wikidataID": o.get("wikidataid") or None,
            "onView": True,
        }
        image = images.get(o["objectid"])
        if image:
            rec["imageURL"] = f"{image['iiifurl']}/full/!3000,3000/0/default.jpg"
        if image and image["openaccess"] == "1":
            works.append((f"{image['iiifurl']}/full/!1200,1200/0/default.jpg", rec))
        else:
            if image:  # not open access: kept for internal use (common.py)
                rec["_downloadURL"] = f"{image['iiifurl']}/full/!1200,1200/0/default.jpg"
            restricted.append(rec)
    d.finish(works, restricted, {
        "source": "National Gallery of Art open data (GitHub)", "endpoint": RAW,
        "selection": "classification = Painting, location in a public gallery",
        "imageLicense": "CC0 (openaccess images only)", "terms": "https://www.nga.gov/open-access-images.html",
    })


if __name__ == "__main__":
    run()
