#!/usr/bin/env python3
"""Center for Creative Photography (CCP, University of Arizona): fine-art photographs from its online gallery.

Source: CCP's "Online Gallery" (https://cspace.arts.arizona.edu/) is CollectionSpace's public browser. It reads
the public CollectionSpace gateway https://ccp.collectionspace.org/gateway/ccp (no key or login): an
Elasticsearch search endpoint (es/_search, POST) for the records and cspace-services/media/<csid>/blob/
derivatives/Medium/content for the images (~1,000 px). The gateway's robots.txt has no rules; we go at one
request a second.

Selection: CCP is a photography archive of ~60,000 imaged prints with no display status, so "on view"
can't be told. We take objects with images across photographers: the photographers with the most prints
first, at most PER_ARTIST prints each, until 3,000 (so the collection's main names are all represented).

Rights: the records say "© Center for Creative Photography..." or the photographer's estate: every work
goes to restricted.json with CCP's web image in images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/ccp.py
"""

import json
import os
import re
import sys
import urllib.request

from common import USER_AGENT, Downloader, creator_line, details_line

MUSEUM_ID = "john-p-schaefer-center-for-creative-photography"
GATEWAY = "https://ccp.collectionspace.org/gateway/ccp"
SEARCH = GATEWAY + "/es/_search"
BROWSER = "https://cspace.arts.arizona.edu/"
PERSON = "collectionobjects_common:objectProductionPersonGroupList.objectProductionPerson.displayName"
CAP, PER_ARTIST, ARTISTS = 3000, 15, 400
FIELDS = ["collectionspace_denorm:title", "collectionobjects_common:objectNumber", "ecm:name",
          "collectionobjects_common:objectProductionPersonGroupList", "collectionobjects_common:objectProductionDateGroupList",
          "collectionspace_denorm:mediaCsid", "collectionspace_denorm:materialGroupList",
          "collectionobjects_common:materialTechniqueDescription", "collectionobjects_common:measuredPartGroupList",
          "collectionobjects_common:rightsGroupList", "collectionobjects_common:briefDescriptions",
          "collectionspace_denorm:objectNameList", "collectionobjects_common:publishToList"]


def post(d, body, cache_name):
    path = os.path.join(d.cache, cache_name)
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    d._pace()
    request = urllib.request.Request(SEARCH, data=json.dumps(body).encode(), method="POST",
                                     headers={"User-Agent": USER_AGENT, "Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=90) as response:
        data = json.load(response)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    return data


def base_filter():
    return [{"term": {"ecm:primaryType": "CollectionObject"}}, {"term": {"collectionspace_denorm:hasMedia": True}}]


def display(ref):
    m = re.search(r"'(.*)'$", ref or "")
    return m.group(1) if m else ref


def natural(name):
    """'Weston, Edward Henry' -> 'Edward Henry Weston' (organisations and odd forms are left alone)."""
    if name and name.count(",") == 1 and "(" not in name:
        last, first = [p.strip() for p in name.split(",")]
        return f"{first} {last}".strip()
    return name


def record(src):
    people = [natural(display(p.get("objectProductionPerson"))) for p in src.get("collectionobjects_common:objectProductionPersonGroupList") or []
              if p.get("objectProductionPerson")]
    artist = ", ".join(dict.fromkeys(p for p in people if p)) or None
    dates = src.get("collectionobjects_common:objectProductionDateGroupList") or []
    date = dates[0].get("dateDisplayDate") if dates else None
    technique = src.get("collectionobjects_common:materialTechniqueDescription")
    materials = ", ".join(m.get("material") for m in src.get("collectionspace_denorm:materialGroupList") or [] if m.get("material"))
    parts = src.get("collectionobjects_common:measuredPartGroupList") or []
    size = next((p.get("dimensionSummary") for p in parts if p.get("measuredPart", "").startswith("image")), None) \
        or (parts[0].get("dimensionSummary") if parts else None)
    media = src.get("collectionspace_denorm:mediaCsid") or []
    url = f"{GATEWAY}/cspace-services/media/{media[0]}/blob/derivatives/Medium/content" if media else None
    number = src.get("collectionobjects_common:objectNumber") or src["ecm:name"]
    return {
        "id": number,
        "title": src.get("collectionspace_denorm:title") or "Untitled",
        "artist": artist,
        "creatorInfo": creator_line(artist, date),
        "details": details_line(technique or materials, size),
        "url": f"{BROWSER}#/detail/{src['ecm:name']}",
        "imageURL": url,
    }


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    aggs = post(d, {"query": {"bool": {"filter": base_filter()}}, "size": 0,
                    "aggs": {"p": {"terms": {"field": PERSON, "size": ARTISTS, "order": {"_count": "desc"}}}}},
                "artists.json")
    artists = [(b["key"], b["doc_count"]) for b in aggs["aggregations"]["p"]["buckets"]
               if not b["key"].lower().startswith(("anonymous", "unknown", "unidentified"))]
    print(f"{MUSEUM_ID}: {len(artists)} photographers with imaged prints")
    restricted, seen = [], set()
    for n, (name, count) in enumerate(artists, 1):
        if len(restricted) >= CAP:
            break
        safe = re.sub(r"[^A-Za-z0-9]+", "_", name)[:60]
        data = post(d, {"query": {"bool": {"filter": base_filter() + [{"term": {PERSON: name}}]}},
                        "size": PER_ARTIST, "_source": FIELDS}, f"artist/{n:04d}-{safe}.json")
        for hit in data["hits"]["hits"]:
            rec = record(hit["_source"])
            if rec["imageURL"] and rec["id"] not in seen and len(restricted) < CAP:
                seen.add(rec["id"])
                restricted.append({**rec, "_downloadURL": rec["imageURL"]})
        if n % 50 == 0:
            print(f"  {n} photographers, {len(restricted)} prints")
    d.finish([], restricted, {
        "source": "CCP's CollectionSpace public gateway (the Online Gallery's Elasticsearch search and media)",
        "endpoint": SEARCH,
        "selection": f"CCP publishes no display status: imaged prints across photographers, those with the most "
                     f"prints first, at most {PER_ARTIST} each, 3,000 in all",
        "imageLicense": "© CCP / the photographers' estates: internal use only",
        "terms": "https://ccp.arizona.edu/copyright/",
    })


if __name__ == "__main__":
    sys.exit(run())
