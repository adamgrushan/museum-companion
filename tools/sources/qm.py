#!/usr/bin/env python3
"""Qatar Museums (Museum of Islamic Art, Mathaf): works from collections.qm.org.qa.

Source: the collection site's search pages, https://collections.qm.org.qa/en/objects?museum=<slug>
&filterOnDisplay=true (no token or login; robots.txt only disallows user-account pages). The pages are
server-rendered by Nuxt, and their __NUXT_DATA__ block holds the result records (title, artist, date,
materials, techniques, summary, image renditions). The site's backend API isn't reachable from outside,
so the pages are read: the server renders only a first page, but with as many records as
pageSize asks for, so one page per museum (a few MB) holds them all. Images come from the museums' Azure blob store
(the 2,048 px rendition, shrunk to 1,200 px).

Selection: the site's "on display" filter. A museum with fewer than 100 works marked on display (Mathaf
has about 20) also gets its other collection records with images, to at most 3,000; onView is set only
for those marked on display.

Rights: the site gives a credit line but no licence, so every image goes to restricted.json for internal
use only (see common.py).

Usage: python3 tools/sources/qm.py [museum-id ...]
"""

import json
import os
import re
import sys

from common import Downloader, clean, creator_line, details_line

SITE = "https://collections.qm.org.qa"
MUSEUMS = {
    "museum-of-islamic-art": "museum-of-islamic-art",
    "mathaf": "mathaf-arab-museum-of-modern-art",
}
CAP = 3000
PAGE = 500
MIN_ON_VIEW = 100


def resolve(data):
    """Resolve Nuxt's devalue-style payload (a flat array with index references) into plain values."""
    cache = {}

    def r(i):
        if i in cache:
            return cache[i]
        v = data[i]
        if isinstance(v, list):
            if v and isinstance(v[0], str) and v[0] in ("ShallowReactive", "Reactive", "Ref", "ShallowRef"):
                out = r(v[1])
            elif v and isinstance(v[0], str) and v[0] in ("EmptyRef", "EmptyShallowRef", "Map", "Set", "Date"):
                out = None
            else:
                out = []
                cache[i] = out
                out.extend(r(x) if isinstance(x, int) else x for x in v)
        elif isinstance(v, dict):
            out = {}
            cache[i] = out
            for k, x in v.items():
                out[k] = r(x) if isinstance(x, int) else x
        else:
            out = v
        cache[i] = out
        return out

    return r(0)


def search(d, slug, on_display, size):
    """One results page holding everything: the site renders only page 1 on the server (later pages load
    by infinite scroll in the browser), but honours pageSize."""
    name = f"search-{slug}-{'on' if on_display else 'all'}-{size}.json"
    path = os.path.join(d.cache, name)
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    url = f"{SITE}/en/objects?museum={slug}&filterOnDisplay={'true' if on_display else 'false'}&pageSize={size}"
    body = d.get(url, headers={"Accept": "text/html"}).decode("utf-8", "replace")
    m = re.search(r'<script type="application/json"[^>]*id="__NUXT_DATA__"[^>]*>(.*?)</script>', body, re.S)
    found = resolve(json.loads(m.group(1)))["data"]["objects-search"]
    out = {"count": found["count"], "results": found["results"]}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)
    return out


def records(d, slug, on_display, limit):
    data = search(d, slug, on_display, PAGE)
    if data["count"] > len(data["results"]) and len(data["results"]) < limit:
        data = search(d, slug, on_display, min(data["count"], limit))
    print(f"  {slug} {'on display' if on_display else 'all'}: {data['count']}, got {len(data['results'])}", flush=True)
    return data["results"]


def labels(items):
    return ", ".join((i.get("labelEN") or i.get("label") or "").strip() for i in items or [] if i) or None


def record(r, on_view):
    images = (r.get("objectImages") or {}).get("original") or []
    if not images:
        return None, None
    image = max(images, key=lambda i: i.get("width") or 0)
    title = (r.get("titleEN") or r.get("title") or r.get("objectNameEN") or "Untitled").strip()
    artist = (r.get("artistEN") or r.get("artist") or "").strip() or None
    date = (r.get("displayDate") or "").strip() or None
    place = ", ".join(x for x in ((r.get("site") or {}).get("labelEN"), (r.get("locationCountry") or {}).get("labelEN")) if x)
    return image["url"], {
        "id": r["objectNumber"],
        "title": title,
        "artist": artist,
        "creatorInfo": creator_line(artist, date),
        "details": details_line(r.get("objectNameEN"), labels(r.get("materials")), labels(r.get("techniques")), place),
        "url": f"{SITE}/en/objects/{r['slug']}/" if r.get("slug") else None,
        "imageURL": image["url"],
        "onView": True if on_view else None,
        "writeup": clean(r.get("summaryEN")),
    }


def run(museum_id):
    slug = MUSEUMS[museum_id]
    d = Downloader(museum_id, delay=1.0, workers=2)
    d.max_side = 1200
    shown = records(d, slug, True, CAP)
    chosen = [(r, True) for r in shown]
    if len(shown) < MIN_ON_VIEW:
        seen = {r["objectNumber"] for r in shown}
        chosen += [(r, False) for r in records(d, slug, False, CAP + len(shown)) if r["objectNumber"] not in seen]
        selection = (f"the site's 'on display' filter marks only {len(shown)} works, so the museum's other collection "
                     f"records with images were added (to at most {CAP}); onView only for those on display")
    else:
        selection = "works the site marks on display (filterOnDisplay=true) for this museum, with an image"
    restricted = []
    for r, on_view in chosen:
        url, out = record(r, on_view)
        if url and len(restricted) < CAP:
            restricted.append({**out, "_downloadURL": url})
    d.finish([], restricted, {
        "source": "collections.qm.org.qa (Qatar Museums' collection site: search pages, __NUXT_DATA__)",
        "endpoint": f"{SITE}/en/objects?museum={slug}&filterOnDisplay=true",
        "selection": selection,
        "imageLicense": "no licence given (credit line only): all restricted (internal use only)",
        "terms": f"{SITE}/en/",
    })


if __name__ == "__main__":
    for museum_id in sys.argv[1:] or list(MUSEUMS):
        run(museum_id)
