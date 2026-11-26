#!/usr/bin/env python3
"""Smithsonian museums: works on view, from Smithsonian Open Access bulk metadata.

Source: the Open Access EDAN metadata dump on Amazon S3 (public, no key):
https://smithsonian-open-access.s3-us-west-2.amazonaws.com/metadata/edan/<unit>/index.txt lists 256
shard files of line-delimited JSON records (the same data as github.com/Smithsonian/OpenAccess). Images
come from the Smithsonian's image delivery service, ids.si.edu (1,200 px), one a second.

Selection: records the Smithsonian marks on view (indexedStructured.onPhysicalExhibit = "Yes"), with an
image, in the museum's building:
  national-museum-of-african-art   unit NMAfA, any record on view
  renwick-gallery                  unit SAAM, on view where an "On View" line names the Renwick Gallery
                                   (SAAM's craft and decorative arts branch). The Open Access data has none
                                   on view there, so it falls back to records of SAAM's "Renwick Gallery"
                                   department (its craft collection), not known to be on view.
The Open Access dump holds only CC0 records, so works in copyright are missing.

Rights: an image whose media record says usage "CC0" goes in artworks.json; every other image goes to
restricted.json for internal use only (see common.py).

Usage: python3 tools/sources/smithsonian.py [museum-id ...]
"""

import json
import os
import sys

from common import Downloader, creator_line, details_line

S3 = "https://smithsonian-open-access.s3-us-west-2.amazonaws.com/metadata/edan"
IDS = "https://ids.si.edu/ids/deliveryService?id={}&max=1200"
MUSEUMS = {
    "national-museum-of-african-art": ("nmafa", None, None),
    "renwick-gallery": ("saam", "renwick", "Renwick Gallery"),
}


def shards(d, unit):
    index = d.get(f"{S3}/{unit}/index.txt").decode().split()
    for n, url in enumerate(index, 1):
        path = os.path.join(d.cache, "shards", url.rsplit("/", 1)[-1])
        if not os.path.exists(path):
            body = d.get(url)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path + ".part", "wb") as f:
                f.write(body)
            os.replace(path + ".part", path)
        if n % 64 == 0:
            print(f"  shards {n}/{len(index)}", flush=True)
        with open(path, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    yield json.loads(line)


def freetext(c, key, label=None):
    return [x["content"] for x in c["freetext"].get(key) or [] if label is None or x.get("label") == label]


def run(museum_id, department_fallback=False):
    unit, building, department = MUSEUMS[museum_id]
    d = Downloader(museum_id, delay=1.0, workers=1)
    s3 = Downloader(museum_id, delay=0.05, workers=1)  # S3 isn't a museum server
    works, restricted = [], []
    for r in shards(s3, unit):
        c = r.get("content") or {}
        ix = c.get("indexedStructured") or {}
        on_view = freetext(c, "setName", "On View")
        if department_fallback:
            if department not in freetext(c, "setName", "Department"):
                continue
        elif "Yes" not in (ix.get("onPhysicalExhibit") or []):
            continue
        elif building and not any(building in v.lower() for v in on_view):
            continue
        dn = c.get("descriptiveNonRepeating") or {}
        media = [m for m in (dn.get("online_media") or {}).get("media") or [] if m.get("type") == "Images" and m.get("idsId")]
        if not media:
            continue
        number = (freetext(c, "identifier", "Object number") or [dn.get("record_ID")])[0]
        artist = ", ".join(freetext(c, "name"))[:200] or None
        date = ", ".join(freetext(c, "date")) or None
        notes = {}
        for x in c["freetext"].get("notes") or []:
            notes.setdefault(x.get("label"), x["content"])
        title = (dn.get("title") or {}).get("content") or "Untitled"
        out = {
            "id": number,
            "title": title,
            "artist": artist,
            "creatorInfo": creator_line(artist, date),
            "details": details_line(", ".join(freetext(c, "physicalDescription", "Medium")),
                                    ", ".join(freetext(c, "physicalDescription", "Dimensions"))),
            "url": dn.get("record_link") or dn.get("guid"),
            "imageURL": IDS.format(media[0]["idsId"]),
            "onView": None if department_fallback else True,
            "writeup": notes.get("Description") or notes.get("Summary"),
            "provenance": "\n".join(x["content"] for x in c["freetext"].get("notes") or [] if x.get("label") == "Provenance") or None,
            "galleryText": notes.get("Label Text"),
        }
        if (media[0].get("usage") or {}).get("access") == "CC0":
            works.append((out["imageURL"], out))
        else:
            restricted.append({**out, "_downloadURL": out["imageURL"]})
    if not works and not restricted and department and not department_fallback:
        print(f"{museum_id}: nothing on view; using the {department} department instead", flush=True)
        return run(museum_id, department_fallback=True)
    d.finish(works, restricted, {
        "source": "Smithsonian Open Access (EDAN metadata on S3) + ids.si.edu images",
        "endpoint": f"{S3}/{unit}/index.txt",
        "selection": (f"records of SAAM's {department} department with an image (the Open Access data marks none "
                      f"on view at the Renwick); not known to be on view" if department_fallback else
                      "records marked on view (onPhysicalExhibit = Yes) with an image"
                      + (f", whose On View location names the {building.title()} Gallery" if building else "")),
        "imageLicense": "CC0 (per media usage) in artworks.json; everything else restricted (internal use only)",
        "terms": "https://www.si.edu/openaccess",
    })


if __name__ == "__main__":
    for museum_id in sys.argv[1:] or list(MUSEUMS):
        run(museum_id)
