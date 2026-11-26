#!/usr/bin/env python3
"""Japanese museums in SHŪZŌ, the Japanese Museum Collections Search of Art Platform Japan (the Agency
for Cultural Affairs' national art portal, artplatform.go.jp): collection works with images.

Source: the portal's public search pages, https://artplatform.go.jp/collections?museumIDs=<id>&hasImage=true
&from=N&limit=500 (no token or login; robots.txt only disallows sample and reading pages). They are
server-rendered by Nuxt, and their __NUXT_DATA__ block holds the result records: title, artist and medium
(Japanese and English), year, dimensions and image paths. Images come from api.artplatform.go.jp (the stored
original, which varies from about 300 to 1,500 px; shrunk to 1,200 px). One request a second.

Selection: SHŪZŌ has no display status, so each museum gets all its works with an image. Not known to be on
view. Titles and names are in English when
the museum gives English (machine translations aren't used); Japanese otherwise.

Museums (SHŪZŌ museum ID): tokyo-photographic-art-museum (M100139), national-museum-of-modern-art-kyoto
(M100250), museum-of-contemporary-art-tokyo (M100138), national-museum-of-art-osaka (M100271),
fukuoka-art-museum (M100343), mori-art-museum (M100163), tokyo-metropolitan-teien-art-museum (M100140).
Skipped: hakone-open-air-museum (M100091): SHŪZŌ has none of its works with an image.

Rights: no licence is given, so every image goes to restricted.json for internal use only (see common.py).

Usage: python3 tools/sources/shuzo.py [museum-id ...]
"""

import json
import os
import re
import sys

from common import Downloader, creator_line, details_line

SITE = "https://artplatform.go.jp"
MUSEUMS = {
    "tokyo-photographic-art-museum": "M100139",
    "national-museum-of-modern-art-kyoto": "M100250",
    "museum-of-contemporary-art-tokyo": "M100138",
    "national-museum-of-art-osaka": "M100271",
    "fukuoka-art-museum": "M100343",
    "mori-art-museum": "M100163",
    "tokyo-metropolitan-teien-art-museum": "M100140",
}
SKIPPED = {"hakone-open-air-museum": "SHŪZŌ has none of its works with an image"}
LIMIT = 500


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


def page(d, museum, start):
    path = os.path.join(d.cache, f"search-{start:06d}.json")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    url = f"{SITE}/collections?museumIDs={museum}&hasImage=true&from={start}&limit={LIMIT}"
    body = d.get(url, headers={"Accept": "text/html"}).decode("utf-8", "replace")
    m = re.search(r'<script type="application/json"[^>]*id="__NUXT_DATA__"[^>]*>(.*?)</script>', body, re.S)
    found = next(v for k, v in resolve(json.loads(m.group(1)))["data"].items() if k.startswith("work-index"))
    out = {"total": found["total"], "items": found["items"]}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)
    return out


def en(value):
    """English if the museum gave it, else Japanese (machine translations left out)."""
    if not isinstance(value, dict):
        return None
    return (value.get("en") or value.get("ja") or "").strip() or None


def run(museum_id):
    if museum_id in SKIPPED:
        print(f"{museum_id}: skipped ({SKIPPED[museum_id]})")
        return
    museum = MUSEUMS[museum_id]
    d = Downloader(museum_id, delay=1.0, workers=1)
    d.max_side = 1200
    items, start = [], 0
    while True:
        data = page(d, museum, start)
        items += data["items"]
        start += LIMIT
        if start >= data["total"] or not data["items"]:
            break
    items = [i for i in items if ((i.get("images") or {}).get("items") or [{}])[0].get("original")]
    print(f"{museum_id}: {len(items)} works with an image", flush=True)
    restricted = []
    for w in items:
        url = w["images"]["items"][0]["original"]
        artist = "; ".join(x for x in (en(a) for a in w.get("artistName") or []) if x) or None
        date = en(w.get("yearLabel"))
        title = en(w.get("title")) or "Untitled"
        restricted.append({
            "id": w["id"],
            "title": title,
            "artist": artist,
            "creatorInfo": creator_line(artist, date),
            "details": details_line(", ".join(x for x in (en(m) for m in w.get("medium") or []) if x),
                                    en(w.get("dimension"))),
            "url": f"{SITE}/collections/{w['id']}",
            "imageURL": url,
            "_downloadURL": url,
        })
    d.finish([], restricted, {
        "source": "SHŪZŌ (Art Platform Japan, artplatform.go.jp): search pages, __NUXT_DATA__",
        "endpoint": f"{SITE}/collections?museumIDs={museum}&hasImage=true",
        "selection": f"SHŪZŌ has no display status: works with an image, not known to be on view (all {len(items)})",
        "imageLicense": "no licence given: all restricted (internal use only)",
        "terms": f"{SITE}/en/",
    })


if __name__ == "__main__":
    for museum_id in sys.argv[1:] or list(MUSEUMS):
        run(museum_id)
