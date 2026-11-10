#!/usr/bin/env python3
"""Scrape the Van Gogh Museum online collection into a local dataset.

Pulls two slices of https://www.vangoghmuseum.nl/en/collection:
  * everything currently on view (what a visitor can actually point a camera at)
  * every painting (look-alike distractors, and coverage for rotating displays)

For each object it stores metadata, the museum's writeup and a reference image
(fetched from the museum's IIIF server at a fixed width).

Output (default: data/vgm/):
  collection.json      list of objects
  images/<objectNumber>.jpg

Standard library only. Requests are rate limited; re-running skips files that
already exist, so it is safe to resume.

Usage:
  python3 tools/scrape_vgm.py [--out data/vgm] [--width 900] [--workers 4]
"""

import argparse
import html
import http.client
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

BASE = "https://www.vangoghmuseum.nl"
SEARCH = BASE + "/en/collection/search"
PAGE_SIZE = 24
USER_AGENT = "MuseumCompanionPrototype/0.1 (personal research prototype)"
REQUEST_DELAY_S = 0.25


def fetch(url, accept="text/html", retries=5, cache_path=None):
    """GET with retries. If cache_path is given, reuse/stash the body on disk so reruns resume."""
    if cache_path and os.path.exists(cache_path):
        with open(cache_path, "rb") as f:
            return f.read()
    last_error = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": accept})
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = resp.read()
            time.sleep(REQUEST_DELAY_S)
            if cache_path:
                with open(cache_path, "wb") as f:
                    f.write(data)
            return data
        # socket.timeout is not a TimeoutError on Python 3.9, so catch OSError broadly.
        except (urllib.error.URLError, OSError, http.client.HTTPException) as e:
            last_error = e
            time.sleep(2.0 * (attempt + 1))
    raise RuntimeError(f"failed to fetch {url}: {last_error}")


def clean(fragment):
    text = re.sub(r"<br\s*/?>", "\n", fragment)
    text = re.sub(r"</p>\s*<p[^>]*>", "\n\n", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = html.unescape(text)
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def search_all(query, cache_dir):
    """Return [(objectNumber, iiifId)] for every result of a collection search."""
    results, start = [], 0
    while True:
        url = f"{SEARCH}?q=&{query}&from={start}" if query else f"{SEARCH}?from={start}"
        cache = os.path.join(cache_dir, "search-" + re.sub(r"[^A-Za-z0-9]+", "_", f"{query}_{start}") + ".json")
        page = json.loads(fetch(url, accept="application/json", cache_path=cache))
        block = page["resultsHtml"]
        # One <a class="collection-art-object-wrapper" href="/en/collection/<id>"> per result,
        # followed by its IIIF image sources.
        chunks = re.split(r'(?=<a class="collection-art-object-wrapper")', block)
        for chunk in chunks:
            m = re.match(r'<a class="collection-art-object-wrapper" href="/en/collection/([^"]+)"', chunk)
            if not m:
                continue
            iiif = re.search(r"iiif\.micr\.io/([A-Za-z0-9]+)/", chunk)
            results.append((m.group(1), iiif.group(1) if iiif else None))
        start += PAGE_SIZE
        print(f"  {query or 'all'}: {len(results)}/{page['totalResults']}", file=sys.stderr)
        if not page.get("hasMoreResults") or start >= page["totalResults"]:
            break
    return results


def parse_object(object_number, page):
    def first(pattern):
        m = re.search(pattern, page, re.S)
        return clean(m.group(1)) if m else None

    obj = {
        "objectNumber": object_number,
        "url": f"{BASE}/en/collection/{object_number}",
        "title": first(r'<h1 class="art-object-page-content-title[^"]*">(.*?)</h1>'),
        "creatorInfo": first(r'<p class="art-object-page-content-creator-info">(.*?)</p>'),
        "details": first(r'<p class="art-object-page-content-details">(.*?)</p>'),
        "credit": first(r'<p class="art-object-page-content-credit">(.*?)</p>'),
        "onView": 'class="art-object-page-content-on-view"' in page,
        "writeup": first(r'<div class="markdown">(.*?)</div>'),
    }
    data_start = page.find("Object data")
    if data_start >= 0:
        fields = {}
        for dt, dd in re.findall(r"<dt[^>]*>(.*?)</dt>\s*<dd[^>]*>(.*?)</dd>", page[data_start:data_start + 20000], re.S):
            fields[clean(dt)] = clean(dd)
        obj["objectData"] = fields
        obj["artist"] = fields.get("artist")
    return obj


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/vgm")
    ap.add_argument("--width", type=int, default=900, help="reference image width in px")
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()

    img_dir = os.path.join(args.out, "images")
    cache_dir = os.path.join(args.out, "cache")
    os.makedirs(img_dir, exist_ok=True)
    os.makedirs(cache_dir, exist_ok=True)

    print("Searching collection…", file=sys.stderr)
    on_view = search_all("OnView=true", cache_dir)
    paintings = search_all("Type=painting", cache_dir)

    index = {}
    for number, iiif in on_view:
        index[number] = {"iiif": iiif, "sets": {"onView"}}
    for number, iiif in paintings:
        entry = index.setdefault(number, {"iiif": iiif, "sets": set()})
        entry["sets"].add("painting")
        entry["iiif"] = entry["iiif"] or iiif
    print(f"{len(index)} unique objects ({len(on_view)} on view, {len(paintings)} paintings)", file=sys.stderr)

    def work(number):
        meta = index[number]
        page = fetch(f"{BASE}/en/collection/{number}", cache_path=os.path.join(cache_dir, f"object-{number}.html"))
        obj = parse_object(number, page.decode("utf-8", "replace"))
        obj["iiif"] = meta["iiif"]
        obj["isPainting"] = "painting" in meta["sets"]
        obj["inOnViewSearch"] = "onView" in meta["sets"]
        if meta["iiif"]:
            path = os.path.join(img_dir, f"{number}.jpg")
            if not os.path.exists(path):
                url = f"https://iiif.micr.io/{meta['iiif']}/full/{args.width},/0/default.jpg"
                with open(path, "wb") as f:
                    f.write(fetch(url, accept="image/jpeg"))
            obj["image"] = f"images/{number}.jpg"
        return obj

    objects, failures = [], []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(work, n): n for n in index}
        for i, fut in enumerate(as_completed(futures), 1):
            try:
                objects.append(fut.result())
            except Exception as e:  # keep going; report at the end
                failures.append((futures[fut], str(e)))
            if i % 25 == 0:
                print(f"  objects {i}/{len(index)}", file=sys.stderr)

    objects.sort(key=lambda o: o["objectNumber"])
    with open(os.path.join(args.out, "collection.json"), "w") as f:
        json.dump(objects, f, ensure_ascii=False, indent=1)

    with_writeup = sum(1 for o in objects if o.get("writeup"))
    print(f"Saved {len(objects)} objects ({with_writeup} with writeups) to {args.out}", file=sys.stderr)
    if failures:
        print(f"{len(failures)} failures:", file=sys.stderr)
        for n, e in failures[:20]:
            print(f"  {n}: {e}", file=sys.stderr)


if __name__ == "__main__":
    main()
