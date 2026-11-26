#!/usr/bin/env python3
"""Georgia O'Keeffe Museum (Santa Fe): Access O'Keeffe, the museum's digital catalogue raisonné and collection
site (access-ok.okeeffemuseum.org).

Source: every object page /object/<id>/ links a static Linked Art JSON-LD file ("View as JSON-LD"),
https://access-ok.okeeffemuseum.org/data/object/<id>.json: title, artist, title-and-date caption, medium and
dimensions, holding institution, credit line, accession number, description, provenance, copyright caption
and the IIIF images. The site has no sitemap (404), and its lists are drawn by JavaScript from an Elasticsearch
index whose username and password are written into the page (not used), so the object files are read by
their numeric id: 1 to 12,000, then on until 1,000 ids in a row are missing (most ids exist only up to
~11,100; a missing id costs one 404). Images: the museum's IIIF server (Cantaloupe),
https://iiif.okeeffemuseum.org/image/iiif/2/<image>/full/!1200,1200/0/default.jpg. robots.txt on
access-ok.okeeffemuseum.org has no rules (Cloudflare's content-signal comments only, no signal set); the IIIF
host has none (404). One request a second, about four hours for the scan.

Selection: the catalogue raisonné also lists works held elsewhere, so only objects whose holding institution
is the Georgia O'Keeffe Museum are taken; of those, artworks with an image (paintings and sculpture first,
then drawings, watercolours, pastels and prints, then photographs), at most 3,000. Belongings (household
items, clothing, tools, books, rocks and bones from "Artist's Belongings") are left out. The site doesn't say
what is on view.

Rights: records carry a copyright caption ("© Georgia O'Keeffe Museum", "© Todd Webb Archive", ...; object
pages link rightsstatements.org InC), so every work goes to restricted.json with the IIIF image in
images-restricted/ for internal use only (see common.py), unless its copyright caption marks it public domain
or CC0.

Usage: python3 tools/sources/okeeffe.py
"""

import json
import os
import re
import urllib.error

from common import Downloader, creator_line, details_line

MUSEUM_ID = "georgia-o-keeffe-museum"
SITE = "https://access-ok.okeeffemuseum.org"
DATA = SITE + "/data/object/{id}.json"
IIIF = "{base}/full/!1200,1200/0/default.jpg"
HOLDER = "Georgia O'Keeffe Museum"
SCAN_TO, GAP = 12000, 1000
CAP = 3000
OPEN = re.compile(r"public domain|no known copyright|creativecommons\.org/(publicdomain|licenses/by(-sa)?/)|\bCC0\b", re.I)
OTHER_ART = {"works on paper", "sketchbooks", "photographs"}  # art types without "(visual works)"


def label(entry):
    kinds = entry.get("classified_as") or []
    return (kinds[0].get("_label") or kinds[0].get("label") or "") if kinds else ""


def first(values):
    return values[0] if values else None


def parse(number, obj):
    refs, ids = {}, {}
    for r in obj.get("referred_to_by") or []:
        content = r.get("content")
        if isinstance(content, list):
            content = "\n".join(str(c) for c in content)
        if isinstance(content, str) and content.strip():
            refs.setdefault(label(r), content.strip())
    for i in obj.get("identified_by") or []:
        if isinstance(i.get("content"), str) and i["content"].strip():
            ids.setdefault(label(i), i["content"].strip())
    images = []
    for rep in obj.get("representation") or []:
        for shown in rep.get("digitally_shown_by") or []:
            for via in shown.get("digitally_available_via") or []:
                for point in via.get("access_point") or []:
                    if point.get("id"):
                        images.append(point["id"].rstrip("/"))
    kinds = [(k.get("label") or k.get("_label") or "").lower() for k in obj.get("classified_as") or []]
    title = ids.get("preferred term") or "Untitled"
    caption = refs.get("Caption - Title and Date") or ""
    date = caption[len(title):].lstrip(" ,") if caption.startswith(title) else None
    makers = [m.get("_label") for m in (obj.get("produced_by") or {}).get("carried_out_by") or [] if m.get("_label")]
    artist = refs.get("Caption - Artist(s)") or ", ".join(makers) or None
    return {
        "number": number,
        "holder": refs.get("Caption - Holding Institution"),
        "kinds": kinds,
        "copyright": refs.get("Caption - Copyright"),
        "image": first(images),
        "record": {
            "id": ids.get("accession number") or f"gokm-{number}",
            "title": title,
            "artist": artist,
            "creatorInfo": creator_line(artist, date or None),
            "details": details_line(refs.get("Caption - Medium and Dimensions"), refs.get("credit line")),
            "url": f"{SITE}/object/{number}/",
            "writeup": refs.get("description statement"),
            "provenance": refs.get("provenance_narrative"),
        },
    }


def rank(kinds):
    """0 paintings and sculpture, 1 drawings and other works on paper, 2 photographs, None for belongings.
    Works carry Getty AAT types qualified as art ("oil paintings (visual works)", "watercolors (paintings)",
    "casts (sculpture)"); belongings carry plain ones ("painting equipment", "drawing instruments", "clothing")."""
    art = [k for k in kinds if re.search(r"\((visual works|paintings|sculpture)\)$", k) or k in OTHER_ART]
    if not art:
        return None
    if any(re.match(r"(\w+ )?(paintings|sculpture|casts|watercolors)\b", k) for k in art):
        return 0
    if all(k == "photographs" for k in art):
        return 2
    return 1


def scan(d):
    """Every object file, by id; missing ids are remembered so a rerun doesn't ask again."""
    missing_path = os.path.join(d.cache, "missing.txt")
    missing = set()
    if os.path.exists(missing_path):
        with open(missing_path) as f:
            missing = {int(line) for line in f if line.strip()}
    objects, number, last_found = [], 0, 0
    with open(missing_path, "a") as log:
        while number < SCAN_TO or number - last_found < GAP:
            number += 1
            if number in missing:
                continue
            try:
                obj = d.json(DATA.format(id=number), cache_name=f"objects/{number:06d}.json")
            except urllib.error.HTTPError as error:
                if error.code in (404, 410):
                    log.write(f"{number}\n")
                    log.flush()
                    continue
                if error.code == 403:  # turned away (bot protection?): stop rather than keep knocking
                    raise SystemExit(f"{MUSEUM_ID}: id {number} answered 403; stopped. Rerun later to resume.")
                print(f"  {number}: {error}", flush=True)
                continue
            except Exception as error:
                print(f"  {number}: {error}", flush=True)
                continue
            objects.append(parse(number, obj))
            last_found = number
            if len(objects) % 500 == 0:
                print(f"  {len(objects)} objects (id {number})", flush=True)
    print(f"{MUSEUM_ID}: {len(objects)} object files, ids 1–{last_found}", flush=True)
    return objects


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    d.max_side = 1200
    objects = scan(d)
    held = [o for o in objects if o["holder"] == HOLDER]
    art = [o for o in held if o["image"] and rank(o["kinds"]) is not None]
    art.sort(key=lambda o: (rank(o["kinds"]), o["number"]))
    chosen = art[:CAP]
    print(f"{MUSEUM_ID}: {len(held)} held by the museum, {len(art)} artworks with an image, taking {len(chosen)}",
          flush=True)
    works, restricted, seen = [], [], set()
    for o in chosen:
        record = dict(o["record"])
        if record["id"] in seen:  # two files with one accession number: keep both apart
            record["id"] = f"{record['id']}-{o['number']}"
        seen.add(record["id"])
        url = IIIF.format(base=o["image"])
        record["imageURL"] = url
        record = {k: v for k, v in record.items() if v not in (None, "")}
        if o["copyright"] and OPEN.search(o["copyright"]):
            works.append((url, record))
        else:
            restricted.append({**record, "_downloadURL": url})
    d.finish(works, restricted, {
        "source": "Access O'Keeffe object files (static Linked Art JSON-LD, /data/object/<id>.json, read by id)",
        "endpoint": DATA.format(id="<id>"),
        "selection": (f"objects held by the Georgia O'Keeffe Museum with an image, paintings and sculpture first, then "
                      f"works on paper, then photographs; belongings left out; not known to be on view "
                      f"({len(chosen)} of {len(art)})"),
        "imageLicense": "copyright captions (© Georgia O'Keeffe Museum and others; InC): restricted (internal use only) "
                        "unless marked public domain or CC0",
        "terms": "https://www.okeeffemuseum.org/rights-and-reproductions/",
    })


if __name__ == "__main__":
    run()
