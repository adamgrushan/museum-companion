#!/usr/bin/env python3
"""The Museum of Modern Art: works on view, from MoMA's open-data repository on GitHub.

Data: https://github.com/MuseumofModernArt/collection (Artworks.csv, CC0; the OnView column names
the gallery a work is in). MoMA publishes no rights status per work and most of its collection is in
copyright, so every work goes to restricted.json, and its 1,024 px web image is downloaded to
images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/moma.py
"""

import csv
import os
import sys

from common import Downloader, creator_line, details_line

MUSEUM_ID = "museum-of-modern-art"
CSV_URL = "https://media.githubusercontent.com/media/MuseumofModernArt/collection/main/Artworks.csv"
csv.field_size_limit(sys.maxsize)


def run():
    d = Downloader(MUSEUM_ID, delay=0.5)
    path = os.path.join(d.cache, "Artworks.csv")
    if not os.path.exists(path):
        print("  downloading Artworks.csv")
        with open(path, "wb") as f:
            f.write(d.get(CSV_URL))
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = [r for r in csv.DictReader(f) if (r.get("OnView") or "").strip()]
    print(f"{MUSEUM_ID}: {len(rows)} works on view")
    restricted = []
    for r in rows:
        artist = r.get("Artist") or None
        restricted.append({
            "id": r["AccessionNumber"],
            "title": r.get("Title") or None,
            "artist": artist,
            "creatorInfo": creator_line(artist, r.get("Date")),
            "details": details_line(r.get("Medium"), r.get("Dimensions")),
            "url": r.get("URL") or None,
            "imageURL": r.get("ImageURL") or None,
            "_downloadURL": r.get("ImageURL") or None,
            "classification": r.get("Classification") or None,
            "gallery": r["OnView"].strip(),
            "onView": True,
        })
    d.finish([], restricted, {
        "source": "MoMA open data (GitHub)", "endpoint": CSV_URL, "selection": "OnView set (any classification)",
        "dataLicense": "CC0", "imageLicense": "in copyright / unknown: internal use only",
        "terms": "https://www.moma.org/about/about-this-site/terms",
    })


if __name__ == "__main__":
    run()
