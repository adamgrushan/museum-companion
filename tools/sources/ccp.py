#!/usr/bin/env python3
"""Center for Creative Photography (CCP, University of Arizona): fine-art photographs from its online gallery.

Source: CCP's "Online Gallery" (https://cspace.arts.arizona.edu/) is CollectionSpace's public browser. It reads
the public CollectionSpace gateway https://ccp.collectionspace.org/gateway/ccp (no key or login): an
Elasticsearch search endpoint (es/_search, POST) for the records and cspace-services/media/<csid>/blob/
derivatives/Medium/content for the images (~1,000 px). The gateway's robots.txt has no rules; we go at one
request a second.

Selection: CCP is a photography archive with no display status, so "on view" can't be told. We take every
imaged print credited to a named photographer (not "anonymous", "unknown" or "unidentified"), the photographers
with the most prints first: on 2026-11-26 the gateway had 61,210 imaged prints and 745 named photographers.
Each photographer's prints are read 1,000 a request (from/size; the largest, John Gutmann, has ~4,800, inside
Elasticsearch's 10,000-hit window). The Medium images come ~2.8 s apart and are ~0.6 MB each, so a full run
takes about two days and ~38 GB of disk.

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
PAGE = 1000  # prints per search request
ARTISTS = 2000  # photographers to list (746 on 2026-11-26, "Anonymous" included)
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
    aggs = post(d, {"query": {"bool": {"filter": base_filter()}}, "size": 0, "track_total_hits": True,
                    "aggs": {"p": {"terms": {"field": PERSON, "size": ARTISTS, "order": {"_count": "desc"}}}}},
                "artists-all.json")
    terms = aggs["aggregations"]["p"]
    if terms.get("sum_other_doc_count"):
        print(f"  {terms['sum_other_doc_count']} credits belong to photographers beyond the first {ARTISTS}: "
              f"raise ARTISTS to include them", file=sys.stderr)
    artists = [(b["key"], b["doc_count"]) for b in terms["buckets"]
               if not b["key"].lower().startswith(("anonymous", "unknown", "unidentified"))]
    total = aggs["hits"]["total"]
    print(f"{MUSEUM_ID}: {total.get('value') if isinstance(total, dict) else total} imaged prints, "
          f"{len(artists)} photographers", flush=True)
    restricted, seen = [], set()
    for n, (name, count) in enumerate(artists, 1):
        safe = re.sub(r"[^A-Za-z0-9]+", "_", name)[:60]
        mine, start, number = set(), 0, 1
        while start < count:
            data = post(d, {"query": {"bool": {"filter": base_filter() + [{"term": {PERSON: name}}]}},
                            "from": start, "size": PAGE, "_source": FIELDS}, f"prints/{n:04d}-{safe}-{number:02d}.json")
            hits = data["hits"]["hits"]
            ids = {h["_source"].get("ecm:name") for h in hits}
            if not hits or ids <= mine:  # nothing more, or the same page again
                if hits:
                    print(f"  {name}: page {number} repeats earlier results; keeping {len(mine)} of {count}",
                          file=sys.stderr)
                break
            mine |= ids
            for hit in hits:
                rec = record(hit["_source"])
                if rec["imageURL"] and rec["id"] not in seen:
                    seen.add(rec["id"])
                    restricted.append({**rec, "_downloadURL": rec["imageURL"]})
            start += len(hits)
            number += 1
        if n % 50 == 0:
            print(f"  {n} photographers, {len(restricted)} prints", flush=True)
    d.finish([], restricted, {
        "source": "CCP's CollectionSpace public gateway (the Online Gallery's Elasticsearch search and media)",
        "endpoint": SEARCH,
        "selection": "CCP publishes no display status: every imaged print credited to a named photographer, the "
                     "photographers with the most prints first",
        "imageLicense": "© CCP / the photographers' estates: internal use only",
        "terms": "https://ccp.arizona.edu/copyright/",
    })


if __name__ == "__main__":
    sys.exit(run())
