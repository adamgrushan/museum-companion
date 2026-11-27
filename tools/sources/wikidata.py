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
import os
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
       ?height ?heightUnit ?width ?widthUnit WHERE {{
  ?work p:P195 ?coll . ?coll ps:P195 wd:{qid} . FILTER NOT EXISTS {{ ?coll pq:P582 ?ended }}
  ?work wdt:P31 ?type . VALUES ?type {{ {types} }}
  ?work wdt:P18 ?image .
  OPTIONAL {{ ?work p:P217 ?invStatement . ?invStatement ps:P217 ?inv . ?invStatement pq:P195 wd:{qid} }}
  OPTIONAL {{ ?work wdt:P170 ?creatorItem . ?creatorItem rdfs:label ?creator FILTER(LANG(?creator) = "en") }}
  OPTIONAL {{ ?work wdt:P571 ?date }}
  OPTIONAL {{ ?work wdt:P186/rdfs:label ?mat FILTER(LANG(?mat) = "en") }}
  OPTIONAL {{ ?work p:P2048 ?hs . ?hs a wikibase:BestRank ; psv:P2048 [ wikibase:quantityAmount ?height ; wikibase:quantityUnit ?heightUnit ] }}
  OPTIONAL {{ ?work p:P2049 ?ws . ?ws a wikibase:BestRank ; psv:P2049 [ wikibase:quantityAmount ?width ; wikibase:quantityUnit ?widthUnit ] }}
  OPTIONAL {{ ?work rdfs:label ?title FILTER(LANG(?title) = "en") }}
}} GROUP BY ?work ?title ?image ?inv ?creator ?creatorItem ?date ?height ?heightUnit ?width ?widthUnit LIMIT {limit}"""


COMMONS_API = "https://commons.wikimedia.org/w/api.php"


# Centimeters per unit, by the unit's Wikidata item: sizes are given in millimeters, meters and
# inches as well as centimeters, and were once all taken as centimeters.
CM_PER_UNIT = {"Q174728": 1, "Q174789": 0.1, "Q11573": 100, "Q218593": 2.54, "Q3710": 30.48}


def in_cm(amount, unit):
    """A dimension in centimeters, or None for an unknown unit. Rows cached before units were asked
    for have none, and keep the old reading (centimeters); tools/sizes corrects those."""
    number = as_number(amount)
    if number is None:
        return None
    if unit is None:
        return number
    factor = CM_PER_UNIT.get(unit.rsplit("/", 1)[-1])
    return round(number * factor, 2) if factor else None


def as_number(text):
    """A dimension as a number, or None ("unknown value" comes back as a blank-node URL)."""
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


def thumbnail_urls(d, file_names, prefix="commons"):
    """{file name: URL of its 960 px thumbnail (or the original, if smaller)}, asked of the Commons
    API 50 files at a time, as Wikimedia recommends instead of building image URLs. Cached.
    Fewer than 50 when long file names would make the URL too long: Commons answers 414 (URI Too
    Long) above about 8,190 characters (the National Palace Museum's names did)."""
    urls = {}
    start = 0
    while start < len(file_names):
        count = min(50, len(file_names) - start)
        while True:
            chunk = file_names[start:start + count]
            url = COMMONS_API + "?" + urllib.parse.urlencode({
                "action": "query", "titles": "|".join("File:" + n for n in chunk), "prop": "imageinfo",
                "iiprop": "url", "iiurlwidth": 960, "format": "json", "formatversion": 2})
            if len(url) <= 8150 or count == 1:
                break
            count -= 1
        data = d.json(url, cache_name=f"{prefix}/{start:05d}-{len(chunk)}.json")
        start += count
        query = data.get("query", {})
        original = {n["to"]: n["from"] for n in query.get("normalized", [])}
        for page in query.get("pages", []):
            info = (page.get("imageinfo") or [{}])[0]
            title = original.get(page["title"], page["title"])
            if info:
                urls[title[len("File:"):]] = info.get("thumburl") or info.get("url")
    return urls


def ids_query(qid, types):
    """Just the IDs of the works the full query selects: light enough to run with no limit."""
    return f"""
SELECT DISTINCT ?work WHERE {{
  ?work p:P195 ?coll . ?coll ps:P195 wd:{qid} . FILTER NOT EXISTS {{ ?coll pq:P582 ?ended }}
  ?work wdt:P31 ?type . VALUES ?type {{ {types} }}
  ?work wdt:P18 ?image .
}}"""


def sparql(d, text, cache_name):
    url = SPARQL + "?" + urllib.parse.urlencode({"query": text, "format": "json"})
    return d.json(url, cache_name=cache_name, headers={"Accept": "application/sparql-results+json"})["results"]["bindings"]


def all_rows(d, qid, types):
    """Every work, without a row limit, fetching details only for works the earlier capped query
    (cached as wikidata.json) didn't return: list every work's ID, then ask for the new ones'
    details 150 at a time (one query for thousands of works can pass the query service's 60 s limit)."""
    path = os.path.join(d.cache, "wikidata.json")
    old = json.load(open(path, encoding="utf-8"))["results"]["bindings"] if os.path.exists(path) else []
    ids = [r["work"]["value"].rsplit("/", 1)[1] for r in sparql(d, ids_query(qid, types), "wikidata-ids.json")]
    # keep the earlier rows as they are, in order: their Commons lookups are cached by position
    have = {r["work"]["value"].rsplit("/", 1)[1] for r in old}
    new = [i for i in ids if i not in have]
    print(f"  {len(ids)} works on Wikidata; {len(have)} already downloaded, {len(new)} new", flush=True)
    rows = []
    for start in range(0, len(new), 150):
        batch = " ".join("wd:" + i for i in new[start:start + 150])
        text = query(qid, types, 100000).replace("WHERE {\n", "WHERE {\n  VALUES ?work { " + batch + " }\n", 1)
        rows += sparql(d, text, f"wikidata-more/{start:05d}.json")
    return old, rows


def run(museum_id, sculpture, limit, delay=1.0, workers=1, minimum=1):
    """Returns the number of works found; writes nothing when it's below minimum. limit=None takes
    every work, downloading only what the earlier capped run didn't get."""
    d = Downloader(museum_id, delay=delay, workers=workers)
    qid = museum_qid(museum_id)
    types = PAINTING + (" " + SCULPTURE if sculpture else "")
    if limit is None:
        rows, more = all_rows(d, qid, types)
    else:
        rows, more = sparql(d, query(qid, types, limit), "wikidata.json"), []
    works, seen = [], set()
    for row in rows + more:
        value = lambda k: row[k]["value"] if k in row else None  # noqa: E731
        work_qid = value("work").rsplit("/", 1)[1]
        if work_qid in seen:
            continue  # several inventory numbers or dates: keep the first
        seen.add(work_qid)
        object_number = value("inv") or work_qid  # the museum's inventory number when Wikidata has it
        file_name = urllib.parse.unquote(value("image").rsplit("/", 1)[1])
        year = (value("date") or "")[:4].lstrip("+") or None
        size = " × ".join(f"{number:g} cm" for number in (in_cm(value(k), value(k + "Unit")) for k in ("height", "width"))
                          if number is not None)
        artist = value("creator")
        works.append((
            file_name,  # replaced by the thumbnail URL below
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
    if len(works) < minimum:
        return len(works)
    # the works from the earlier run first, as then, so their Commons lookups come from the cache
    old_count = len({r["work"]["value"] for r in rows})
    thumbs = thumbnail_urls(d, [name for name, _ in works[:old_count]])
    thumbs.update(thumbnail_urls(d, [name for name, _ in works[old_count:]], prefix="commons-more"))
    works = [(thumbs[name], record) for name, record in works if thumbs.get(name)]
    d.finish(works, [], {
        "source": "Wikidata + Wikimedia Commons", "endpoint": SPARQL, "museumWikidata": qid,
        "selection": f"in the collection (P195, no end date), {'paintings and sculptures' if sculpture else 'paintings'} with an image (P18)"
                     f"{', every one (no limit)' if limit is None else ''}; not known to be on view",
        "imageLicense": "Wikimedia Commons free licences (mostly public domain; check each file page for attribution)",
        "dataLicense": "CC0 (Wikidata)",
    })
    return len(works)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("museum")
    parser.add_argument("--sculpture", action="store_true", help="include sculptures")
    parser.add_argument("--limit", type=int, default=3000)
    parser.add_argument("--all", action="store_true",
                        help="no limit: every work, downloading only what an earlier capped run didn't get")
    args = parser.parse_args()
    run(args.museum, args.sculpture, None if args.all else args.limit)
