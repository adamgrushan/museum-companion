#!/usr/bin/env python3
"""Fetch every pack work's height and width from Wikidata, with their units, in centimeters.

Reads the Wikidata IDs in build/pack-sources/*/artworks.json, asks the query service for each
work's P2048 (height) and P2049 (width) statements with their units, 300 works per query, and
writes build/sizes/wikidata-sizes.json: {"Q123": [height_cm, width_cm], ...}. Every query's answer
is cached in build/sizes/wikidata/, so a run that stops can carry on where it left off.

    python3 tools/sizes/fetch_wikidata_sizes.py [--sources build/pack-sources] [--out build/sizes]
"""
import argparse, hashlib, json, os, sys, time, urllib.error, urllib.parse, urllib.request

SPARQL = "https://query.wikidata.org/sparql"
USER_AGENT = "ArtroomSizes/0.1 (museum app data build) python-urllib"
BATCH = 300
ENTITY = "http://www.wikidata.org/entity/"
# Centimeters per unit, by the unit's Wikidata item.
UNITS = {"Q174728": 1, "Q174789": 0.1, "Q11573": 100, "Q218593": 2.54, "Q3710": 30.48, "Q848856": 0.1 * 0.001}
QUERY = """SELECT ?work ?prop ?amount ?unit ?rank WHERE {{
  VALUES ?work {{ {ids} }}
  VALUES (?prop ?p ?psv) {{ ("h" p:P2048 psv:P2048) ("w" p:P2049 psv:P2049) }}
  ?work ?p ?statement .
  ?statement ?psv ?value ; wikibase:rank ?rank .
  ?value wikibase:quantityAmount ?amount ; wikibase:quantityUnit ?unit .
  FILTER(?rank != wikibase:DeprecatedRank)
}}"""


def qids(sources):
    found = set()
    for museum in sorted(os.listdir(sources)):
        path = os.path.join(sources, museum, "artworks.json")
        if not os.path.exists(path):
            continue
        data = json.load(open(path, encoding="utf-8"))
        for work in data["artworks"] if isinstance(data, dict) else data:
            qid = work.get("wikidataID")
            if qid and qid.startswith("Q") and qid[1:].isdigit():
                found.add(qid)
    return sorted(found, key=lambda q: int(q[1:]))


def ask(ids, cache):
    """The query service's rows for these works, from the cache when already asked."""
    key = hashlib.sha1(" ".join(ids).encode()).hexdigest()[:16]
    path = os.path.join(cache, key + ".json")
    if os.path.exists(path):
        return json.load(open(path, encoding="utf-8")), False
    text = QUERY.format(ids=" ".join("wd:" + q for q in ids))
    body = urllib.parse.urlencode({"query": text}).encode()
    for attempt in range(6):
        request = urllib.request.Request(SPARQL, data=body, headers={
            "User-Agent": USER_AGENT, "Accept": "application/sparql-results+json",
            "Content-Type": "application/x-www-form-urlencoded"})
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                rows = json.load(response)["results"]["bindings"]
            with open(path, "w", encoding="utf-8") as f:
                json.dump(rows, f)
            return rows, True
        except urllib.error.HTTPError as error:
            wait = int(error.headers.get("Retry-After") or 0) or 10 * (attempt + 1)
            print(f"  HTTP {error.code}; waiting {wait} s", flush=True)
            time.sleep(wait)
        except (urllib.error.URLError, TimeoutError) as error:
            print(f"  {error}; retrying", flush=True)
            time.sleep(10 * (attempt + 1))
    raise SystemExit("The query service kept failing; run again to carry on.")


def size_in_cm(rows):
    """{qid: [h, w]} from the rows: a preferred statement over a normal one; known units only."""
    best = {}
    for row in rows:
        qid = row["work"]["value"].removeprefix(ENTITY)
        prop = row["prop"]["value"]
        unit = row["unit"]["value"].removeprefix(ENTITY)
        factor = UNITS.get(unit)
        if factor is None:
            continue
        value = float(row["amount"]["value"]) * factor
        preferred = row["rank"]["value"].endswith("PreferredRank")
        current = best.get((qid, prop))
        if value > 0 and (current is None or (preferred and not current[1])):
            best[(qid, prop)] = (value, preferred)
    sizes = {}
    for (qid, prop), (value, _) in best.items():
        sizes.setdefault(qid, [None, None])[0 if prop == "h" else 1] = round(value, 2)
    return {qid: hw for qid, hw in sizes.items() if None not in hw}


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--sources", default="build/pack-sources")
    parser.add_argument("--out", default="build/sizes")
    args = parser.parse_args()
    cache = os.path.join(args.out, "wikidata")
    os.makedirs(cache, exist_ok=True)
    ids = qids(args.sources)
    print(f"{len(ids)} works with a Wikidata ID; {len(ids) // BATCH + 1} queries", flush=True)
    rows = []
    for index, start in enumerate(range(0, len(ids), BATCH)):
        batch_rows, asked = ask(ids[start:start + BATCH], cache)
        rows += batch_rows
        if asked:
            time.sleep(1)
        if index % 50 == 0:
            print(f"  {start + len(ids[start:start + BATCH])} / {len(ids)}", flush=True)
    sizes = size_in_cm(rows)
    path = os.path.join(args.out, "wikidata-sizes.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(sizes, f, separators=(",", ":"), sort_keys=True)
    print(f"{len(sizes)} works with a height and width in a known unit → {path}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
