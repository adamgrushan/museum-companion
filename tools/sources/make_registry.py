#!/usr/bin/env python3
"""Make the museum registry: research/museums/museums.json.

Reads research/museums/top-1000-art-museums.csv and gives every museum the fields the pack
catalog needs (docs/cloud-data.md): a permanent museum ID, city, country, ISO country code,
coordinates and website. Coordinates and country codes come from Wikidata. The registry also keeps
the collection-online answer from the CSV, so the downloaders and `catalog.py add-museums` work
from one list.

Museum IDs and country names/codes come from tools/packs/import_museum_list.py, the one place
that decides them (and pins the IDs of published museums), so the two lists always agree. This
adds what that list lacks: coordinates from Wikidata, rank, Wikidata ID and the collection answer.

Usage: python3 tools/sources/make_registry.py [--csv …] [--out research/museums/museums.json]
"""

import argparse
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools", "packs"))
import import_museum_list as museum_list  # noqa: E402  (tools/packs: museum IDs and country codes)
CSV = os.path.join(ROOT, "research", "museums", "top-1000-art-museums.csv")
OUT = os.path.join(ROOT, "research", "museums", "museums.json")
# Wikimedia's policy asks automated clients for contact details; the user chose this address (2026-11-23).
USER_AGENT = "MuseumCompanion/0.1 (personal research project; adamjgrushan@gmail.com) python-urllib"


def sparql(query):
    data = urllib.parse.urlencode({"query": query}).encode()
    for attempt in range(5):
        try:
            request = urllib.request.Request("https://query.wikidata.org/sparql", data=data, headers={
                "User-Agent": USER_AGENT, "Accept": "application/sparql-results+json"})
            with urllib.request.urlopen(request, timeout=120) as response:
                return json.loads(response.read(), strict=False)["results"]["bindings"]
        except Exception as error:  # Wikidata is busy now and then: back off and retry
            print(f"  retrying Wikidata ({error})", file=sys.stderr)
            time.sleep(5 * (attempt + 1))
    raise RuntimeError("Wikidata query failed")


def wikidata_facts(qids):
    """{qid: {"latitude", "longitude", "countryCode"}}"""
    facts = {}
    for start in range(0, len(qids), 200):
        values = " ".join(f"wd:{q}" for q in qids[start:start + 200])
        rows = sparql(f"""SELECT ?m (SAMPLE(?coord) AS ?c) (SAMPLE(?iso) AS ?cc) WHERE {{
            VALUES ?m {{ {values} }}
            OPTIONAL {{ ?m wdt:P625 ?coord }}
            OPTIONAL {{ ?m wdt:P17/wdt:P297 ?iso }}
        }} GROUP BY ?m""")
        for row in rows:
            qid = row["m"]["value"].rsplit("/", 1)[1]
            entry = {}
            point = re.match(r"Point\(([-\d.eE]+) ([-\d.eE]+)\)", row.get("c", {}).get("value", ""))
            if point:
                entry["longitude"], entry["latitude"] = round(float(point[1]), 5), round(float(point[2]), 5)
            if row.get("cc"):
                entry["countryCode"] = row["cc"]["value"]
            facts[qid] = entry
    return facts


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--csv", default=CSV)
    parser.add_argument("--out", default=OUT)
    args = parser.parse_args()

    rows = museum_list.read_list(args.csv)
    listed = {m["id"]: m for m in museum_list.convert(rows)[0]}
    ids, _ = museum_list.museum_ids(rows)
    facts = wikidata_facts([row["Wikidata"].strip() for _, row in rows])
    museums = []
    for _, row in rows:
        qid = row["Wikidata"].strip()
        entry = dict(listed[ids[qid]])  # id, name, city, country, countryCode, website
        fact = facts.get(qid, {})
        entry.update({k: fact[k] for k in ("latitude", "longitude") if k in fact})
        entry.setdefault("countryCode", fact.get("countryCode"))  # the list's own code wins
        entry.update({
            "rank": int(row["Rank"]),
            "wikidata": qid,
            "collectionOnline": row["Collection online"] == "Yes",
            "collectionSource": row["Where"],
            "collectionURL": row["Collection URL"],
        })
        museums.append({k: v for k, v in entry.items() if v is not None})

    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(museums, f, ensure_ascii=False, indent=1)
        f.write("\n")
    missing = sum(1 for m in museums if "latitude" not in m)
    print(f"{len(museums)} museums → {os.path.relpath(args.out)} "
          f"({sum(m['collectionOnline'] for m in museums)} with a collection online; {missing} without coordinates)")


if __name__ == "__main__":
    main()
