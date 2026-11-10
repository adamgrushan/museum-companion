#!/usr/bin/env python3
"""Scrape the Rijksmuseum's paintings into a local dataset, via its official open-data APIs.

Uses https://data.rijksmuseum.nl (no API key; the website's search pages are disallowed by
robots.txt). The Search API has no "on display" filter, so this:
  1. lists every painting with an image (Search API, ~4,900),
  2. fetches each painting's Linked Art record (one request each, cached on disk),
  3. keeps the ones whose current location is a gallery (or all of them with --all),
  4. downloads their images from the museum's IIIF server.

Output (default: data/rijks/): collection.json, images/<objectNumber>.jpg, cache/

Usage: python3 tools/scrape_rijks.py [--out data/rijks] [--width 900] [--workers 6] [--all]
"""

import argparse
import collections
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import http.client
from concurrent.futures import ThreadPoolExecutor, as_completed

SEARCH = "https://data.rijksmuseum.nl/search/collection"
USER_AGENT = "MuseumCompanionPrototype/0.1 (personal research prototype)"
DELAY_S = 0.1

# Getty AAT ids used in Rijksmuseum Linked Art records.
AAT_OBJECT_NUMBER = "300312355"
AAT_PREFERRED = "300404670"
AAT_DESCRIPTION = "300435452"
AAT_MATERIALS = "300435429"
AAT_DIMENSIONS = "300435430"
AAT_PROVENANCE = "300444174"
AAT_GALLERY_TEXT = "300048722"  # the label text written for the gallery wall
AAT_ATTRIBUTION = "300435417"   # e.g. "Hendrick Avercamp (signed by artist)"
LANG_EN = "300388277"
LANG_NL = "300388256"


def fetch(url, accept="application/ld+json", cache_path=None, retries=5):
    if cache_path and os.path.exists(cache_path):
        with open(cache_path, "rb") as f:
            return f.read()
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": accept})
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = resp.read()
            time.sleep(DELAY_S)
            if cache_path:
                with open(cache_path, "wb") as f:
                    f.write(data)
            return data
        except (urllib.error.URLError, OSError, http.client.HTTPException) as e:
            last = e
            time.sleep(2.0 * (attempt + 1))
    raise RuntimeError(f"failed to fetch {url}: {last}")


def search_ids(query, cache_dir):
    """Every Linked Art id matching a Search API query, following pageToken links."""
    ids, url, page = [], f"{SEARCH}?{query}", 0
    while url:
        data = json.loads(fetch(url, accept="application/json", cache_path=os.path.join(cache_dir, f"search-{page:04d}.json")))
        ids += [item["id"] for item in data.get("orderedItems", [])]
        total = data.get("partOf", {}).get("totalItems")
        print(f"  search: {len(ids)}/{total}", file=sys.stderr)
        url = (data.get("next") or {}).get("id")
        page += 1
    return ids


def aat(node):
    return {c.get("id", "").rsplit("/", 1)[-1] for c in node.get("classified_as", [])}


def langs(node):
    return {l.get("id", "").rsplit("/", 1)[-1] for l in node.get("language", [])}


def text(nodes, classification, lang):
    for n in nodes:
        if classification in aat(n) and lang in langs(n) and n.get("content"):
            return n["content"].strip()
    return None


def attribution(production):
    """The maker as the museum words it, for records that only assign the artist indirectly
    (e.g. "workshop of Jean Baptiste Vanmour", "Hendrick Avercamp (signed by artist)")."""
    candidates = [r for r in production.get("referred_to_by", []) if LANG_EN in langs(r)]
    candidates += [r for part in production.get("part", []) for r in part.get("referred_to_by", [])
                   if AAT_ATTRIBUTION in aat(r) and LANG_EN in langs(r)]
    for node in candidates:
        name = re.sub(r"\s*\([^)]*\)", "", node.get("content") or "").strip()
        if name and name.lower() != "anonymous":
            return name
    return None


def gallery_text(record, lang):
    """The museum's wall text for the object, in the given language."""
    for subject in record.get("subject_of", []):
        if lang not in langs(subject):
            continue
        for part in subject.get("part", []):
            if AAT_GALLERY_TEXT in aat(part) and part.get("content"):
                return part["content"].strip()
    return None


def parse(record):
    identified = record.get("identified_by", [])
    number = next((i.get("content") for i in identified if i.get("type") == "Identifier" and AAT_OBJECT_NUMBER in aat(i) and i.get("content")), None)
    names = [i for i in identified if i.get("type") == "Name"]
    title_en = next((n.get("content") for n in names if AAT_PREFERRED in aat(n) and LANG_EN in langs(n) and n.get("content")), None)
    title_nl = next((n.get("content") for n in names if AAT_PREFERRED in aat(n) and LANG_NL in langs(n) and n.get("content")), None)

    production = record.get("produced_by", {})
    creators, creator_qids = [], []
    for part in production.get("part", []) or [production]:
        for actor in part.get("carried_out_by", []):
            notations = [n if isinstance(n, dict) else {"@value": n} for n in actor.get("notation", [])]
            label = next((n.get("@value") for n in notations if n.get("@language") == "en"), None) \
                or next((n.get("@value") for n in notations if n.get("@value")), None)
            if label:
                creators.append(label)
            for eq in actor.get("equivalent", []):
                m = re.search(r"wikidata\.org/entity/(Q\d+)", eq.get("id", ""))
                if m:
                    creator_qids.append(m.group(1))
    if not creators and (name := attribution(production)):
        creators.append(name)
    timespan = production.get("timespan") or {}
    if isinstance(timespan, list):  # some records list several spans
        timespan = next((t for t in timespan if isinstance(t, dict)), {})
    spans = timespan.get("identified_by", [])
    date = next((n.get("content") for n in spans if LANG_EN in langs(n) and n.get("content")), None) \
        or next((n.get("content") for n in spans if n.get("content")), None)

    texts = record.get("referred_to_by", [])
    location = record.get("current_location") or {}
    location_code = next((i.get("content") for i in location.get("identified_by", []) if i.get("type") == "Identifier" and i.get("content")), None)
    location_name = next((i.get("content") for i in location.get("identified_by", []) if i.get("type") == "Name" and LANG_EN in langs(i) and i.get("content")), None)

    iiif, web = None, None
    for subject in record.get("subject_of", []):
        for carrier in subject.get("digitally_carried_by", []):
            for point in carrier.get("access_point", []):
                m = re.search(r"iiif\.micr\.io/([A-Za-z0-9]+)/", point.get("id", ""))
                if m and not iiif:
                    iiif = m.group(1)
                elif "rijksmuseum.nl" in point.get("id", "") and not web:
                    web = point["id"]

    return {
        "objectNumber": number,
        "id": record.get("id"),
        "title": title_en or title_nl,
        "titleNL": title_nl,
        "creators": list(dict.fromkeys(creators)),
        "creatorWikidata": list(dict.fromkeys(creator_qids)),
        "date": date,
        "materials": text(texts, AAT_MATERIALS, LANG_EN),
        "dimensions": text(texts, AAT_DIMENSIONS, LANG_EN),
        "descriptionEN": text(texts, AAT_DESCRIPTION, LANG_EN),
        "descriptionNL": text(texts, AAT_DESCRIPTION, LANG_NL),
        "provenanceEN": text(texts, AAT_PROVENANCE, LANG_EN),
        "galleryTextEN": gallery_text(record, LANG_EN),
        "galleryTextNL": gallery_text(record, LANG_NL),
        "locationCode": location_code,
        "locationName": location_name,
        "iiif": iiif,
        "url": web or (f"https://www.rijksmuseum.nl/en/collection/object/{number}" if number else None),
    }


def on_display(obj):
    # Gallery codes look like "HG-2.31" (main building, floor 2, room 31).
    return bool(obj.get("locationCode")) and obj["locationCode"].startswith("HG-")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/rijks")
    ap.add_argument("--width", type=int, default=900)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--all", action="store_true", help="keep paintings that aren't on display too")
    args = ap.parse_args()

    cache = os.path.join(args.out, "cache")
    images = os.path.join(args.out, "images")
    os.makedirs(cache, exist_ok=True)
    os.makedirs(images, exist_ok=True)

    ids = search_ids("type=painting&imageAvailable=true", cache)
    print(f"{len(ids)} paintings with images", file=sys.stderr)

    def record(lod_id):
        key = lod_id.rsplit("/", 1)[-1]
        return parse(json.loads(fetch(lod_id, cache_path=os.path.join(cache, f"object-{key}.json"))))

    objects, failures = [], []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(record, i): i for i in ids}
        for n, fut in enumerate(as_completed(futures), 1):
            try:
                objects.append(fut.result())
            except Exception as e:
                failures.append((futures[fut], str(e)))
            if n % 250 == 0:
                print(f"  records {n}/{len(ids)}", file=sys.stderr)

    prefixes = collections.Counter((o.get("locationCode") or "none").split("-")[0].split(".")[0] for o in objects)
    print(f"location prefixes: {prefixes.most_common(12)}", file=sys.stderr)

    keep = [o for o in objects if o.get("objectNumber") and o.get("iiif") and (args.all or on_display(o))]
    print(f"keeping {len(keep)} ({'all' if args.all else 'on display'})", file=sys.stderr)

    def image(obj):
        path = os.path.join(images, f"{obj['objectNumber']}.jpg")
        if not os.path.exists(path):
            data = fetch(f"https://iiif.micr.io/{obj['iiif']}/full/{args.width},/0/default.jpg", accept="image/jpeg")
            with open(path, "wb") as f:
                f.write(data)
        obj["image"] = f"images/{obj['objectNumber']}.jpg"
        return obj

    done = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for n, fut in enumerate(as_completed([pool.submit(image, o) for o in keep]), 1):
            try:
                done.append(fut.result())
            except Exception as e:
                failures.append(("image", str(e)))
            if n % 100 == 0:
                print(f"  images {n}/{len(keep)}", file=sys.stderr)

    done.sort(key=lambda o: o["objectNumber"])
    with open(os.path.join(args.out, "collection.json"), "w") as f:
        json.dump(done, f, ensure_ascii=False, indent=1)
    with_en = sum(bool(o["descriptionEN"]) for o in done)
    with_nl = sum(bool(o["descriptionNL"]) for o in done)
    print(f"Saved {len(done)} paintings ({with_en} with an English description, {with_nl} Dutch) to {args.out}", file=sys.stderr)
    if failures:
        print(f"{len(failures)} failures, e.g. {failures[:3]}", file=sys.stderr)


if __name__ == "__main__":
    main()
