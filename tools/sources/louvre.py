#!/usr/bin/env python3
"""Musée du Louvre (Paris) and Louvre-Lens: paintings and sculpture on display.

The Louvre's search pages sit behind a bot check, so the works are listed from Wikidata: every item
with P9394 (Louvre Museum ARK ID) that is a painting (Q3305213) or sculpture (Q860861). Each object's
JSON (https://collections.louvre.fr/ark:/53355/cl<id>.json, allowed by robots.txt) is fetched, cached
under cache/, and sorted by its location:
  louvre-museum: "room" is set and currentLocation starts with a Paris wing (Denon, Richelieu, Sully,
                 Pyramide, ...), i.e. the work is on display in Paris; every such work, paintings
                 first, then sculpture.
  louvre-lens:   currentLocation starts with "Louvre-Lens"; every such work.
Works on loan elsewhere, in storage ("non exposé") or without an image are left out. The Louvre's
photographs are credited RMN-GP / Musée du Louvre, so every work goes to restricted.json with its
web image (the site's "large" rendition) in images-restricted/ for internal use only (see common.py).
Only the .json object URLs and Wikidata are requested, never the HTML or search pages. A 429 or bot
challenge stops the run.

Usage: python3 tools/sources/louvre.py
"""

import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

from common import Downloader, USER_AGENT, clean, creator_line, details_line

IDS = {"louvre-museum": "louvre-museum", "louvre-lens": "louvre-lens"}
SPARQL = "https://query.wikidata.org/sparql"
QUERY = """SELECT ?ark ?label ?type WHERE {
  VALUES ?type { wd:Q3305213 wd:Q860861 }
  ?item wdt:P9394 ?ark; wdt:P31 ?type.
  OPTIONAL { ?item rdfs:label ?label FILTER(lang(?label) = "en") } }"""
OBJECT = "https://collections.louvre.fr/ark:/53355/cl{}"
PARIS = re.compile(r"^(Denon|Richelieu|Sully|Pyramide|Carrousel|Napol)", re.I)


class Louvre(Downloader):
    def get(self, url, headers=None, retries=5):
        last = None
        for attempt in range(retries):
            self._pace()
            try:
                request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **(headers or {})})
                with urllib.request.urlopen(request, timeout=60) as response:
                    body = response.read()
                if b"I am not a robot" in body[:6000]:
                    raise SystemExit(f"bot challenge at {url}: stopping")
                return body
            except urllib.error.HTTPError as error:
                if error.code == 429:
                    raise SystemExit(f"HTTP 429 at {url}: stopping")
                if error.code in (403, 404, 410):
                    raise
                last = error
            except SystemExit:
                raise
            except Exception as error:
                last = error
            import time
            time.sleep(2.0 * (attempt + 1))
        raise RuntimeError(f"{url}: {last}")


def wikidata(d):
    path = os.path.join(d.cache, "wikidata.json")
    if os.path.exists(path):
        return json.load(open(path, encoding="utf-8"))
    import time
    url = SPARQL + "?" + urllib.parse.urlencode({"query": QUERY, "format": "json"})
    for attempt in range(6):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(request, timeout=180) as r:
                rows = json.load(r)["results"]["bindings"]
            break
        except urllib.error.HTTPError as error:
            if error.code != 429:
                raise
            print("  Wikidata 429, waiting 75 s")
            time.sleep(75)
    else:
        raise SystemExit("Wikidata kept returning 429")
    works = {}
    for r in rows:
        ark = r["ark"]["value"]
        entry = works.setdefault(ark, {"ark": ark, "label": None, "sculpture": False})
        if r.get("label"):
            entry["label"] = r["label"]["value"]
        if r["type"]["value"].endswith("Q860861"):
            entry["sculpture"] = True
    out = sorted(works.values(), key=lambda w: (w["sculpture"], w["ark"]))
    json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False)
    return out


def where(j):
    loc = (j.get("currentLocation") or "").strip()
    if loc.startswith("Louvre-Lens"):
        return "louvre-lens"
    if j.get("room") and PARIS.match(loc):
        return "louvre-museum"
    return None


def dimensions(j):
    """The work's dimensions (not its frame's or base's), height first and width or length second, as the app reads
    the first two as height and width. The JSON doesn't keep that order ("Epaisseur" first, two "Hauteur"s, ...)."""
    dims = [x for x in j.get("dimension") or [] if x.get("displayDimension") and "accessoire" not in x.get("type", "")]
    order, seen = [], set()
    for x in dims:
        kind = x.get("type")
        order.append({"Hauteur": 0, "Largeur": 1, "Longueur": 1}.get(kind, 2) if kind not in seen else 3)
        seen.add(kind)
    return [x for _, x in sorted(zip(order, dims), key=lambda p: p[0])]


def record(j, w):
    numbers = j.get("objectNumber") or []
    main = next((n["value"] for n in numbers if n.get("type") == "Numéro principal"), None) or (numbers[0]["value"] if numbers else None)
    if not main:
        return None
    img = next((i["urlImage"] for i in j.get("image") or [] if i.get("urlImage")), None)
    if not img:
        return None
    creators = j.get("creator") or []
    person = next((c for c in creators if c.get("dates") or c.get("wikidata")), creators[0] if creators else None)
    artist = re.sub(r"\s*\(.*$", "", person["label"]).strip() if person else None
    dates = (j.get("dateCreated") or [{}])[0].get("text")
    dims = "; ".join(x["displayDimension"] for x in dimensions(j))
    desc = clean(j.get("description"))
    return {
        "id": main, "title": w.get("label") or j.get("title") or None, "artist": artist or None,
        "creatorInfo": creator_line(artist, dates),
        "details": details_line(j.get("materialsAndTechniques"), dims),
        "url": j.get("url") or OBJECT.format(w["ark"]), "imageURL": img, "_downloadURL": img,
        "onView": True, "writeupDutch": desc,
        "room": j.get("room") or j.get("currentLocation"),
        "sculpture": w["sculpture"],
    }


def run():
    only = sys.argv[1:]  # optionally restrict to one museum id
    paris = Louvre("louvre-museum", delay=1.0, workers=1)
    lens = Louvre("louvre-lens", delay=1.0, workers=1)
    items = wikidata(paris)
    print(f"{len(items)} Louvre paintings and sculptures on Wikidata")
    got = {"louvre-museum": [], "louvre-lens": []}
    for n, w in enumerate(items, 1):
        name = f"objects/{w['ark']}.json"
        try:
            j = paris.json(OBJECT.format(w["ark"]) + ".json", cache_name=name)
        except urllib.error.HTTPError as error:
            print(f"  {w['ark']}: HTTP {error.code}")
            continue
        which = where(j)
        if which:
            r = record(j, w)
            if r:
                got[which].append(r)
        if n % 500 == 0:
            print(f"  {n}/{len(items)}: Paris {len(got['louvre-museum'])}, Lens {len(got['louvre-lens'])}", flush=True)
    for d, mid, rule in ((paris, "louvre-museum", "works whose collections.louvre.fr record has a room and a Paris wing location (Denon/Richelieu/Sully), i.e. on display in Paris"),
                         (lens, "louvre-lens", "works whose currentLocation starts with 'Louvre-Lens'")):
        if only and mid not in only:
            continue
        recs = got[mid]
        recs.sort(key=lambda r: (r["sculpture"], r["id"]))  # paintings first
        recs = [{k: v for k, v in r.items() if k != "sculpture"} for r in recs]
        d.finish([], recs, {
            "source": "collections.louvre.fr object JSON, listed via Wikidata P9394",
            "endpoint": "https://collections.louvre.fr/ark:/53355/cl<ARK>.json",
            "selection": f"Wikidata items with P9394 that are paintings (Q3305213) or sculpture (Q860861); {rule}; "
                         "every such work, paintings first, then sculpture; must have an image",
            "dataLicense": "Louvre collections terms", "imageLicense": "RMN-GP / Musée du Louvre: in copyright, internal use only",
            "terms": "https://collections.louvre.fr/en/page/cgu",
        })


if __name__ == "__main__":
    run()
