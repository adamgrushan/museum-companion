#!/usr/bin/env python3
"""Whitney Museum of American Art: paintings, sculpture and installations that are on view.

Metadata: the Whitney's open-access repository (https://github.com/whitneymuseum/open-access,
artworks.csv, CC0). It has no on-view column, so each candidate's own page on whitney.org
(/collection/works/<id>, an allowed path; no query-string URLs) is fetched: the page says
"On view: Floor N" or "Not on view", carries the writeup (JSON-LD description) and the image
(og:image, the museum's web image). Pages are cached in cache/pages.jsonl so a rerun resumes.

Everything is in copyright, so every on-view work goes to restricted.json and its image to
images-restricted/ (internal use only, see common.py). Images are served at 2,048 px only, so they
are shrunk to 1,200 px on the long edge with sips (macOS) after download.

Stops at once on a 403/429 or a Cloudflare challenge; it does not work around them.

Usage: python3 tools/sources/whitney.py
"""

import csv
import html
import json
import os
import re
import subprocess
import sys

from common import Downloader, clean, creator_line, details_line, file_name

MUSEUM_ID = "whitney-museum-of-american-art"
CSV_URL = "https://raw.githubusercontent.com/whitneymuseum/open-access/main/artworks.csv"
CLASSES = ("Paintings", "Sculpture", "Installations")  # in this order
PAGE = "https://whitney.org/collection/works/{}"
csv.field_size_limit(sys.maxsize)


def parse_page(text):
    if "Just a moment" in text[:5000] or "cf-challenge" in text[:20000]:
        raise SystemExit("Cloudflare challenge page: stopping")
    status = re.search(r"(Not on view|On view[^<]*)", text[text.find("artwork-details"):] if "artwork-details" in text else text)
    status = " ".join(status.group(1).split()) if status else None
    image = re.search(r'<meta property="og:image" content="([^"]+)"', text)
    writeup = None
    ld = re.search(r'<script type="application/ld\+json">(.*?)</script>', text, re.S)
    if ld:
        try:
            writeup = json.loads(ld.group(1)).get("description")
        except ValueError:
            pass
    return {"status": status, "image": image.group(1) if image else None,
            "writeup": clean(html.unescape(writeup)) if writeup else None}


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    path = os.path.join(d.cache, "artworks.csv")
    if not os.path.exists(path):
        print("  downloading artworks.csv")
        with open(path, "wb") as f:
            f.write(d.get(CSV_URL))
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    candidates = sorted((r for r in rows if r["classification"] in CLASSES),
                        key=lambda r: CLASSES.index(r["classification"]))
    print(f"{MUSEUM_ID}: {len(rows)} works in the CSV, {len(candidates)} candidates to check")

    cache_path = os.path.join(d.cache, "pages.jsonl")
    pages = {}
    if os.path.exists(cache_path):
        with open(cache_path, encoding="utf-8") as f:
            for line in f:
                rec = json.loads(line)
                pages[rec["id"]] = rec
    with open(cache_path, "a", encoding="utf-8") as log:
        for n, r in enumerate(candidates, 1):
            if r["id"] in pages:
                continue
            try:
                body = d.get(PAGE.format(r["id"]), retries=1).decode("utf-8", "replace")
            except Exception as error:
                if "404" in str(error) or "410" in str(error):
                    rec = {"id": r["id"], "status": None, "image": None, "writeup": None}
                else:
                    raise SystemExit(f"stopping at work {r['id']}: {error}")
            else:
                rec = {"id": r["id"], **parse_page(body)}
            pages[r["id"]] = rec
            log.write(json.dumps(rec, ensure_ascii=False) + "\n")
            log.flush()
            if n % 100 == 0:
                on = sum(1 for p in pages.values() if (p["status"] or "").startswith("On view"))
                print(f"  checked {n}/{len(candidates)}, {on} on view", flush=True)

    restricted = []
    for r in candidates:
        p = pages.get(r["id"]) or {}
        if not (p.get("status") or "").startswith("On view") or not p.get("image"):
            continue
        artist = r.get("artists") or None
        restricted.append({
            "id": r["accession_number"],
            "title": r.get("title") or None,
            "artist": artist,
            "creatorInfo": creator_line(artist, r.get("display_date")),
            "details": details_line(r.get("medium"), (r.get("dimensions") or "").replace("\n", "; ")),
            "url": PAGE.format(r["id"]),
            "imageURL": p["image"],
            "_downloadURL": p["image"],
            "writeup": p.get("writeup"),
            "classification": r["classification"],
            "gallery": p["status"].replace("On view:", "").strip() or None,
            "onView": True,
        })
    d.finish([], restricted, {
        "source": "Whitney open access (GitHub) + whitney.org work pages", "endpoint": CSV_URL,
        "selection": "artworks.csv rows classified Paintings, Sculpture or Installations (4,495 candidates), "
                     "kept when the work's whitney.org page says 'On view' and has an image; works on view "
                     "in other classifications (prints, drawings, photographs, film) were not checked",
        "dataLicense": "CC0 (metadata)", "imageLicense": "in copyright: internal use only",
        "terms": "https://whitney.org/terms-of-use",
    })
    folder = os.path.join(d.dir, "images-restricted")
    for name in os.listdir(folder):
        if name.endswith(".jpg"):
            subprocess.run(["sips", "-Z", "1200", os.path.join(folder, name)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


if __name__ == "__main__":
    run()
