#!/usr/bin/env python3
"""Pre-resolve Rijksmuseum paintings and their artists to Wikidata and Wikipedia (English and Dutch).

At recognition time the app fetches Wikipedia and Wikidata directly. Resolving *which* items and
articles ahead of time (instead of searching live) saves round trips and avoids picking the wrong
article.

  paintings: Wikidata items in the Rijksmuseum collection (P195 = Q190804), keyed by inventory
             number (P217), with their English and Dutch Wikipedia sitelinks and creators (P170)
  artists:   the creator QIDs (from the Rijksmuseum records, else Wikidata) → Wikipedia titles

Output: data/rijks/wikipedia.json
  {"paintings": {objectNumber: {qid, enwiki?, nlwiki?, creators: [qid]}},
   "artists": {qid: {enwiki?, nlwiki?}}}

Usage: python3 tools/resolve_wikipedia.py [--data data/rijks]
"""

import argparse
import json
import os
import urllib.parse
import urllib.request

SPARQL = "https://query.wikidata.org/sparql"
USER_AGENT = "MuseumCompanionPrototype/0.1 (personal research prototype)"

PAINTINGS = """
SELECT ?item ?inventory ?article ?nlarticle ?creator WHERE {
  ?item p:P217 ?statement .
  ?statement ps:P217 ?inventory ; pq:P195 wd:Q190804 .
  OPTIONAL { ?article schema:about ?item ; schema:isPartOf <https://en.wikipedia.org/> . }
  OPTIONAL { ?nlarticle schema:about ?item ; schema:isPartOf <https://nl.wikipedia.org/> . }
  OPTIONAL { ?item wdt:P170 ?creator . FILTER(STRSTARTS(STR(?creator), "http://www.wikidata.org/entity/Q")) }
}
"""

ARTISTS = """
SELECT ?item ?article ?nlarticle WHERE {
  VALUES ?item { %s }
  OPTIONAL { ?article schema:about ?item ; schema:isPartOf <https://en.wikipedia.org/> . }
  OPTIONAL { ?nlarticle schema:about ?item ; schema:isPartOf <https://nl.wikipedia.org/> . }
}
"""


def query(sparql):
    body = urllib.parse.urlencode({"query": sparql, "format": "json"}).encode()
    req = urllib.request.Request(SPARQL, data=body, headers={
        "User-Agent": USER_AGENT, "Accept": "application/sparql-results+json",
        "Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(req, timeout=180) as resp:
        return json.loads(resp.read())["results"]["bindings"]


def title(article_url):
    return urllib.parse.unquote(article_url.rsplit("/wiki/", 1)[-1]).replace("_", " ")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/rijks")
    args = ap.parse_args()

    paintings = {}
    for row in query(PAINTINGS):
        number = row["inventory"]["value"]
        entry = paintings.setdefault(number, {"qid": row["item"]["value"].rsplit("/", 1)[-1], "creators": []})
        if "article" in row:
            entry["enwiki"] = title(row["article"]["value"])
        if "nlarticle" in row:
            entry["nlwiki"] = title(row["nlarticle"]["value"])
        if "creator" in row:
            qid = row["creator"]["value"].rsplit("/", 1)[-1]
            if qid not in entry["creators"]:
                entry["creators"].append(qid)
    print(f"{len(paintings)} Rijksmuseum objects on Wikidata, {sum('enwiki' in p for p in paintings.values())} with an English "
          f"Wikipedia article, {sum('nlwiki' in p for p in paintings.values())} with a Dutch one")

    collection = json.load(open(os.path.join(args.data, "collection.json")))
    qids = sorted({q for o in collection
                   for q in (o.get("creatorWikidata") or paintings.get(o["objectNumber"], {}).get("creators", []))})
    artists = {}
    for i in range(0, len(qids), 300):
        values = " ".join(f"wd:{q}" for q in qids[i:i + 300])
        for row in query(ARTISTS % values):
            links = artists.setdefault(row["item"]["value"].rsplit("/", 1)[-1], {})
            if "article" in row:
                links["enwiki"] = title(row["article"]["value"])
            if "nlarticle" in row:
                links["nlwiki"] = title(row["nlarticle"]["value"])
    print(f"of {len(qids)} artists: {sum('enwiki' in a for a in artists.values())} have an English Wikipedia article, "
          f"{sum('nlwiki' in a for a in artists.values())} a Dutch one")

    in_app = [o for o in collection if o["objectNumber"] in paintings]
    with_article = [o for o in in_app if "enwiki" in paintings[o["objectNumber"]]]
    print(f"of the {len(collection)} scraped paintings: {len(in_app)} on Wikidata, {len(with_article)} with their own English article")

    with open(os.path.join(args.data, "wikipedia.json"), "w") as f:
        json.dump({"paintings": paintings, "artists": artists}, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
