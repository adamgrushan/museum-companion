#!/usr/bin/env python3
"""Getty Villa: works on view, from the J. Paul Getty Museum's Linked Art collection data.

Source: the Getty's open collection API (no key; data.getty.edu has no robots.txt): its SPARQL endpoint
https://data.getty.edu/museum/collection/sparql lists the objects whose current location is a Getty Villa
gallery; each object's Linked Art JSON-LD (https://data.getty.edu/museum/collection/object/<uuid>) gives title,
accession number, maker, culture, date, materials, dimensions, description and rights. Images: the Getty's
IIIF image server (media.getty.edu, 1,200 px). One request a second.

Selection: objects whose current location (P55_has_current_location) is a place labelled "Getty Villa, ...",
i.e. on view in its galleries. onView is set, and the gallery name ends the details line.

Rights: the Getty marks its open images "No Copyright" (Open Content Program) and the metadata CC0; those go
in artworks.json. Anything else goes to restricted.json for internal use only (see common.py).

Usage: python3 tools/sources/getty.py
"""

import html
import json
import os
import re
import urllib.parse
import urllib.request

from common import USER_AGENT, Downloader, clean, creator_line, details_line

SPARQL = "https://data.getty.edu/museum/collection/sparql"
QUERY = """PREFIX crm: <http://www.cidoc-crm.org/cidoc-crm/>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
SELECT ?obj ?lab WHERE { ?obj crm:P55_has_current_location ?l . ?l rdfs:label ?lab .
  FILTER(CONTAINS(LCASE(STR(?lab)), "getty villa")) }"""
MUSEUM = "getty-villa"


def kinds(item):
    return [c.get("_label") for c in item.get("classified_as") or []]


def texts(record):
    out = {}
    for item in record.get("referred_to_by") or []:
        for kind in kinds(item):
            if kind and kind not in out and isinstance(item.get("content"), str):
                out[kind] = item["content"]
    return out


def main():
    d = Downloader(MUSEUM, delay=1.0, workers=1)
    path = os.path.join(d.cache, "sparql.json")
    if not os.path.exists(path):  # the query takes about 90 s, longer than common.py's 60 s timeout
        request = urllib.request.Request(SPARQL + "?" + urllib.parse.urlencode({"query": QUERY}),
                                         headers={"User-Agent": USER_AGENT, "Accept": "application/sparql-results+json"})
        with urllib.request.urlopen(request, timeout=300) as response:
            data = json.loads(response.read())
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)
    with open(path, encoding="utf-8") as f:
        rows = json.load(f)["results"]["bindings"]
    galleries = {}
    for row in rows:
        galleries.setdefault(row["obj"]["value"], row["lab"]["value"])
    print(f"{MUSEUM}: {len(galleries)} objects in Villa galleries", flush=True)
    works, restricted = [], []
    for n, (uri, gallery) in enumerate(sorted(galleries.items()), 1):
        try:
            rec = d.json(uri, cache_name=f"obj/{uri.rsplit('/', 1)[-1]}.json")
        except Exception as error:
            print(f"  {uri}: {error}")
            continue
        if n % 200 == 0:
            print(f"  {n}/{len(galleries)}", flush=True)
        reps = [r for r in rec.get("representation") or [] if "media.getty.edu/iiif/image/" in r.get("id", "")]
        if not reps:
            continue
        image = re.sub(r"/full/full/0/default\.jpg$", "/full/!1200,1200/0/default.jpg", reps[0]["id"])
        ids = {}
        for item in rec.get("identified_by") or []:
            for kind in kinds(item):
                ids.setdefault(kind, item.get("content"))
        t = texts(rec)
        production = rec.get("produced_by") or {}
        pt = texts(production)
        maker = pt.get("Artist/Maker (Producer) Description") or pt.get("Producer Description")
        if maker in (None, "Unknown"):
            maker = t.get("Culture")
        span = (production.get("timespan") or {}).get("identified_by") or [{}]
        date = span[0].get("content")
        description = clean(html.unescape(t.get("Description") or ""))
        out = {
            "id": ids.get("Accession Number") or uri.rsplit("/", 1)[-1],
            "title": ids.get("Preferred Title") or rec.get("_label"),
            "artist": maker,
            "creatorInfo": creator_line(maker, date),
            "details": details_line(t.get("Materials Description"), t.get("Dimensions Description"),
                                    gallery.replace("Getty Villa, ", "")),
            "url": next((s["id"] for s in rec.get("subject_of") or [] if "getty.edu/art/collection" in s.get("id", "")),
                        uri),
            "imageURL": image,
            "onView": True,
            "writeup": description,
        }
        if (t.get("Rights Statement") or "").strip().lower() == "no copyright":
            works.append((image, out))
        else:
            restricted.append({**out, "_downloadURL": image})
    d.finish(works, restricted, {
        "source": "Getty Museum collection Linked Art API (data.getty.edu: SPARQL + object JSON-LD) + IIIF images",
        "endpoint": SPARQL,
        "selection": "objects whose current location is a Getty Villa gallery (on view), with an image",
        "imageLicense": "'No Copyright' (Getty Open Content) in artworks.json; anything else restricted (internal use only)",
        "terms": "https://www.getty.edu/projects/open-content-program/",
    })


if __name__ == "__main__":
    main()
