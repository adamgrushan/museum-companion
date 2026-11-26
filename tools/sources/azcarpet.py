#!/usr/bin/env python3
"""Azerbaijan National Carpet Museum (Baku): the online collection, from the museum site's API.

Source: the JSON API the museum's website (azcarpetmuseum.az, a JavaScript app) calls,
https://azcarpet.culture.az/api/site (no token or login; robots.txt allows everything), in English (lang
header): /collections (with their categories) -> /subcategories?category_id=N -> /carpets?subcategory_id=N
&page=P (10 a page; name, a description holding place, date, material, technique, dimensions and inventory
number, and images from /storage/). One request a second.

Selection: the site has no display status; this is every object in its online collection (about 670 carpets,
carpet products, textiles, jewellery, metalwork and ceramics), not known to be on view.

Rights: no licence is given, so every image goes to restricted.json for internal use only (see common.py).

Usage: python3 tools/sources/azcarpet.py
"""

import re
import sys

from common import Downloader, creator_line, details_line

API = "https://azcarpet.culture.az/api/site"
MUSEUM = "azerbaijan-carpet-museum"
HEADERS = {"lang": "en"}


def fields(description):
    out = {}
    for line in re.split(r"\r?\n+", description or ""):
        m = re.match(r"\s*([^:]{2,40}):\s*(.+)", line)
        if m:
            out[m.group(1).strip().lower()] = m.group(2).strip()
        m = re.match(r"\s*Inv\.?\s*No\.?\s*(.+)", line, re.I)
        if m:
            out["inventory"] = m.group(1).strip()
    return out


def main():
    d = Downloader(MUSEUM, delay=1.0, workers=1)
    collections = d.json(f"{API}/collections?type=site", cache_name="collections.json", headers=HEADERS)["data"]
    items, seen = [], set()
    for collection in collections:
        for category in collection.get("categories") or []:
            subs = d.json(f"{API}/subcategories?category_id={category['id']}&type=site",
                          cache_name=f"sub-{category['id']}.json", headers=HEADERS)["data"]["data"]
            for sub in subs:
                page = 1
                while True:
                    data = d.json(f"{API}/carpets?subcategory_id={sub['id']}&page={page}&type=site",
                                  cache_name=f"carpets-{sub['id']}-{page:03d}.json", headers=HEADERS)["data"]
                    for item in data["data"]:
                        if item["id"] not in seen:
                            seen.add(item["id"])
                            items.append((collection["name"], sub.get("name_en") or sub.get("name"), item))
                    if page >= data["last_page"]:
                        break
                    page += 1
    print(f"{MUSEUM}: {len(items)} objects", flush=True)
    restricted = []
    for collection, sub, item in items:
        images = [i.get("full_url") for i in item.get("images") or [] if i.get("full_url")]
        if not images:
            continue
        f = fields(item.get("description"))
        place = f.get("place of production")
        date = f.get("date of production") or f.get("date")
        restricted.append({
            "id": f.get("inventory") or f"azcarpet-{item['id']}",
            "title": item.get("name") or sub,
            "artist": place,
            "creatorInfo": creator_line(place, date),
            "details": details_line(f"{collection} / {sub}" if sub and sub != collection else collection,
                                    f.get("material"), f.get("technique"), f.get("dimension") or f.get("dimensions")),
            "url": f"https://azcarpetmuseum.az/en/carpet-detail/{item['id']}",
            "imageURL": images[0],
            "_downloadURL": images[0],
        })
    d.max_side = 1200
    d.finish([], restricted, {
        "source": "azcarpet.culture.az/api/site (the JSON API behind azcarpetmuseum.az)",
        "endpoint": f"{API}/carpets",
        "selection": "the site has no display status: every object in the online collection with an image; not known to be on view",
        "imageLicense": "no licence given: all restricted (internal use only)",
        "terms": "https://azcarpetmuseum.az/",
    })


if __name__ == "__main__":
    sys.exit(main())
