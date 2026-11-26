#!/usr/bin/env python3
"""Chester Beatty (Dublin): records from its Online Collections, viewer.cbl.ie (a Goobi viewer).

Source: the viewer's public IIIF API (no token or login; robots.txt disallows only search, PDF, OAI and
login paths): the collection list /viewer/api/v1/collections/DC/ and each collection's manifests, then each
record's IIIF manifest /viewer/api/v1/records/<PI>/manifest/ (title, object number, maker, date, material,
dimensions, description, and a representative "thumbnail" image with its IIIF service). Images: that
representative image from the IIIF service at 1,200 px. One request a second.

Selection: the viewer has no display status. This takes every record in its 27 collections (manuscripts,
albums, single paintings, prints, papyri; 4,597 records in November 2026), each represented by the
record's representative image (for a manuscript, the page the museum chose). Not known to be on view.

Rights: manifests say "Copyright: Chester Beatty Library", so every image goes to restricted.json for
internal use only (see common.py).

Usage: python3 tools/sources/cbl.py
"""

import json
import os
import re
import sys

from common import Downloader, clean, creator_line, details_line

API = "https://viewer.cbl.ie/viewer/api/v1"
MUSEUM = "chester-beatty-library"


def meta(manifest):
    out = {}
    for m in manifest.get("metadata") or []:
        label, value = m.get("label"), m.get("value")
        if isinstance(value, list):
            value = "; ".join(str(v.get("@value") if isinstance(v, dict) else v) for v in value)
        if isinstance(label, str) and value and label not in out:
            out[label] = str(value)
    return out


def main():
    d = Downloader(MUSEUM, delay=1.0, workers=1)
    d.max_side = 1200
    top = d.json(f"{API}/collections/DC/", cache_name="collections.json")
    manifests = []
    for member in top["members"]:
        name = member["@id"].rstrip("/").rsplit("/", 1)[-1]
        sub = d.json(member["@id"], cache_name=f"collection-{name}.json")
        manifests += [(m["@id"], member.get("label")) for m in sub.get("members") or [] if m.get("@type") == "sc:Manifest"]
    chosen = list(dict.fromkeys(manifests))
    print(f"{MUSEUM}: {len(chosen)} records", flush=True)
    restricted = []
    for n, (url, collection) in enumerate(chosen, 1):
        pi = url.rstrip("/").split("/")[-2]
        try:
            man = d.json(url, cache_name=f"manifests/{pi}.json")
        except Exception as error:
            print(f"  {pi}: {error}", file=sys.stderr)
            continue
        if n % 200 == 0:
            print(f"  {n}/{len(chosen)}", flush=True)
        thumb = man.get("thumbnail") or {}
        if isinstance(thumb, list):
            thumb = thumb[0] if thumb else {}
        service = (thumb.get("service") or {}).get("@id")
        if not service:
            continue
        image = service.rstrip("/") + "/full/!1200,1200/0/default.jpg"
        m = meta(man)
        maker = m.get("Artist and production place") or m.get("Creator")
        if maker in ("Unknown", None):
            maker = None
        label = man.get("label")
        title = m.get("Title") or (label if isinstance(label, str) else None) or pi
        restricted.append({
            "id": m.get("Object no") or pi,
            "title": title,
            "artist": maker,
            "creatorInfo": creator_line(maker, m.get("Production date")),
            "details": details_line(m.get("Object name"), m.get("Material"), m.get("Dimensions"), collection),
            "url": f"https://viewer.cbl.ie/viewer/object/{pi}/1/",
            "imageURL": image,
            "writeup": clean(m.get("Description")),
            "_downloadURL": image,
        })
    d.finish([], restricted, {
        "source": "viewer.cbl.ie (Chester Beatty Online Collections, Goobi viewer IIIF API)",
        "endpoint": f"{API}/collections/DC/",
        "selection": (f"no display status: all {len(chosen)} online records across all collections, each with its "
                      "representative image; not known to be on view"),
        "imageLicense": "© Chester Beatty Library: all restricted (internal use only)",
        "terms": "https://chesterbeatty.ie/",
    })


if __name__ == "__main__":
    sys.exit(main())
