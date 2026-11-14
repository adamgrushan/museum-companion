#!/usr/bin/env python3
"""Any museum: its paintings (and optionally sculptures) as listed on Wikidata, with their images
from Wikimedia Commons. A fallback for museums whose own site can't be used.

  python3 tools/sources/wikidata.py the-frick-collection
  python3 tools/sources/wikidata.py neue-galerie --sculpture

Selection: works whose current collection (P195, without an end date) is the museum and that have
an image (P18). Wikidata doesn't say what's on view, so source.json says "in the collection", not
"on view". Images: Commons hosts only freely licensed files (mostly public-domain photographs of
public-domain paintings; photos of 3D works can be CC BY-SA and need attribution), so they go in
artworks.json. Each record's imageURL is the Commons file page, for attribution.

Wikidata and Commons are queried gently (one SPARQL query, then ~1 image a second).

Usage: python3 tools/sources/wikidata.py <museum-id> [--sculpture] [--limit 3000]
"""

import argparse
import json
import sys
import urllib.parse

from common import REGISTRY, Downloader, creator_line, details_line

SPARQL = "https://query.wikidata.org/sparql"
PAINTING, SCULPTURE = "wd:Q3305213", "wd:Q860861"


def museum_qid(museum_id):
    with open(REGISTRY, encoding="utf-8") as f:
        for entry in json.load(f):
            if entry["id"] == museum_id:
                return entry["wikidata"]
    raise SystemExit(f"{museum_id} isn't in the registry")


def query(qid, types, limit):
    return f"""
SELECT ?work ?title ?image ?inv ?creator ?creatorItem ?date (GROUP_CONCAT(DISTINCT ?mat; separator=", ") AS ?materials)
       ?height ?width WHERE {{
  ?work p:P195 ?coll . ?coll ps:P195 wd:{qid} . FILTER NOT EXISTS {{ ?coll pq:P582 ?ended }}
  ?work wdt:P31 ?type . VALUES ?type {{ {types} }}
  ?work wdt:P18 ?image .
  OPTIONAL {{ ?work p:P217 ?invStatement . ?invStatement ps:P217 ?inv . ?invStatement pq:P195 wd:{qid} }}
  OPTIONAL {{ ?work wdt:P170 ?creatorItem . ?creatorItem rdfs:label ?creator FILTER(LANG(?creator) = "en") }}
  OPTIONAL {{ ?work wdt:P571 ?date }}
  OPTIONAL {{ ?work wdt:P186/rdfs:label ?mat FILTER(LANG(?mat) = "en") }}
  OPTIONAL {{ ?work wdt:P2048 ?height }} OPTIONAL {{ ?work wdt:P2049 ?width }}
  OPTIONAL {{ ?work rdfs:label ?title FILTER(LANG(?title) = "en") }}
}} GROUP BY ?work ?title ?image ?inv ?creator ?creatorItem ?date ?height ?width LIMIT {limit}"""


def run(museum_id, sculpture, limit):
    d = Downloader(museum_id, delay=1.0, workers=1)
    qid = museum_qid(museum_id)
    types = PAINTING + (" " + SCULPTURE if sculpture else "")
    url = SPARQL + "?" + urllib.parse.urlencode({"query": query(qid, types, limit), "format": "json"})
    rows = d.json(url, cache_name="wikidata.json", headers={"Accept": "application/sparql-results+json"})
    rows = rows["results"]["bindings"]
    works, seen = [], set()
    for row in rows:
        value = lambda k: row[k]["value"] if k in row else None  # noqa: E731
        work_qid = value("work").rsplit("/", 1)[1]
        if work_qid in seen:
            continue  # several inventory numbers or dates: keep the first
        seen.add(work_qid)
        object_number = value("inv") or work_qid  # the museum's inventory number when Wikidata has it
        file_name = urllib.parse.unquote(value("image").rsplit("/", 1)[1])
        year = (value("date") or "")[:4].lstrip("+") or None
        size = " × ".join(f"{float(value(k)):g} cm" for k in ("height", "width") if value(k))
        artist = value("creator")
        works.append((
            f"https://commons.wikimedia.org/wiki/Special:FilePath/{urllib.parse.quote(file_name)}?width=1200",
            {
                "id": object_number,
                "title": value("title") or object_number,
                "artist": artist,
                "creatorInfo": creator_line(artist, year),
                "details": details_line(value("materials"), size),
                "imageURL": f"https://commons.wikimedia.org/wiki/File:{urllib.parse.quote(file_name)}",
                "wikidataID": work_qid,
                "artistWikidataID": value("creatorItem").rsplit("/", 1)[1] if value("creatorItem") else None,
            }))
    print(f"{museum_id}: {len(works)} works with an image on Wikidata")
    d.finish(works, [], {
        "source": "Wikidata + Wikimedia Commons", "endpoint": SPARQL, "museumWikidata": qid,
        "selection": f"in the collection (P195, no end date), {'paintings and sculptures' if sculpture else 'paintings'} with an image (P18); not known to be on view",
        "imageLicense": "Wikimedia Commons free licences (mostly public domain; check each file page for attribution)",
        "dataLicense": "CC0 (Wikidata)",
    })


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("museum")
    parser.add_argument("--sculpture", action="store_true", help="include sculptures")
    parser.add_argument("--limit", type=int, default=3000)
    args = parser.parse_args()
    run(args.museum, args.sculpture, args.limit)
