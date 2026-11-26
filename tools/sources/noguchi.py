#!/usr/bin/env python3
"""The Noguchi Museum: works in the museum's own collection, from the Isamu Noguchi Catalogue Raisonne.

Source: catalogue.noguchi.org redirects to archive.noguchi.org, a CollectiveAccess "Pawtucket" site
(robots.txt allows it for general crawlers). The catalogue browse at /Browse/CR is a React app over a
JSON endpoint (/Browse/CR/getResult/1 and /Browse/CR/s/<offset>/key/<key>/getResult/1, 36 per page) that
lists the 1,524 catalogued works that have a record; each work has a page at /Detail/artwork/<id> with
title, date, medium, dimensions and "Current Collection". We select works whose Current Collection is
The Isamu Noguchi Foundation and Garden Museum (the Noguchi Museum itself) and that have an image. The
catalogue marks no works as on view. The catalogue says "All images (c) INFGM" and marks no public-domain
status, so every work goes to restricted.json with the catalogue's web image ("page" rendition, about
1,000-1,600 px) in images-restricted/ for internal use only (see common.py).
The site's terms (noguchi.org/terms-conditions) reserve copyright and allow downloads only for fair use
with permission; the site's "I agree" banner is a client-side notice that we do not click.

Usage: python3 tools/sources/noguchi.py
"""

import html
import json
import os
import re

from common import Downloader, clean, creator_line, details_line

MUSEUM_ID = "noguchi-museum"
SITE = "https://archive.noguchi.org"
AJAX = {"X-Requested-With": "XMLHttpRequest"}
OWN = re.compile(r"Noguchi Foundation and Garden Museum|Noguchi Museum", re.I)


def block_text(fragment):
    return html.unescape(clean(fragment) or "").strip()


def parse_detail(page):
    start = page.find('<div class="ca-object-viewer">')
    end = page.find("<footer", start)
    body = page[start:end] if start >= 0 else ""
    images = re.findall(r'<div class="img-wrapper contain"><img src="([^"]+)"', body)
    title = re.search(r'<h2 class="subheadline-l">(.*?)</h2>', body, re.S)
    date = re.search(r'<div class="subheadline text-gray">(.*?)</div>', body, re.S)
    ca = [block_text(x) for x in re.findall(r'<div class="ca-data">(.*?)</div>', body, re.S)]
    ca = [x for x in ca if x]
    after_date = body[date.end():] if date else body
    data_after = [block_text(x) for x in re.findall(r'<div class="ca-data">(.*?)</div>', after_date, re.S)]
    data_after = [x for x in data_after if x]
    collection = re.search(r"Current Collection</[^>]+>\s*(?:<[^>]+>\s*)*([^<]+)", body)
    return {
        "images": images,
        "title": block_text(title.group(1)) if title else None,
        "date": block_text(date.group(1)) if date else None,
        "medium": data_after[0] if data_after else None,
        "dimensions": data_after[1] if len(data_after) > 1 and re.search(r"\d", data_after[1]) else None,
        "collection": block_text(collection.group(1)) if collection else None,
    }


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    hits, key, offset = [], None, 0
    while True:
        if offset == 0:
            data = d.json(f"{SITE}/Browse/CR/getResult/1/useDefaultKey/1", cache_name="browse-000.json", headers=AJAX)
            key = data["key"]
        else:
            data = d.json(f"{SITE}/Browse/CR/s/{offset}/key/{key}/getResult/1", cache_name=f"browse-{offset:04d}.json", headers=AJAX)
        hits += data["hits"]
        offset += len(data["hits"])
        if not data["hits"] or offset >= data["size"]:
            break
    print(f"{MUSEUM_ID}: {len(hits)} catalogue works listed")
    restricted, other, no_image = [], 0, 0
    for n, hit in enumerate(hits, 1):
        if "<img" not in (hit.get("representation") or ""):
            no_image += 1
            continue
        path = os.path.join(d.cache, "detail", f"{hit['id']}.json")
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                info = json.load(f)
        else:
            try:
                info = parse_detail(d.get(f"{SITE}/Detail/artwork/{hit['id']}").decode("utf-8"))
            except Exception as error:
                print(f"  {hit['id']}: {error}")
                continue
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                json.dump(info, f, ensure_ascii=False)
        if n % 100 == 0:
            print(f"  details {n}/{len(hits)}")
        if not (info["collection"] and OWN.search(info["collection"])):
            other += 1
            continue
        fallback = re.search(r'src="([^"]+)"', hit["representation"]).group(1)
        url = info["images"][0] if info["images"] else fallback
        title = info["title"] or html.unescape(hit.get("label") or "").strip() or None
        restricted.append({
            "id": f"CR {hit['idno']}",
            "title": title,
            "artist": "Isamu Noguchi",
            "creatorInfo": creator_line("Isamu Noguchi", info["date"] or hit.get("date")),
            "details": details_line(info["medium"], info["dimensions"]),
            "url": f"{SITE}{hit['detailUrl']}",
            "imageURL": url,
            "_downloadURL": url,
        })
    print(f"  {no_image} without an image, {other} not in the museum's own collection")
    d.finish([], restricted, {
        "source": "Isamu Noguchi Catalogue Raisonne (catalogue.noguchi.org -> archive.noguchi.org, CollectiveAccess)",
        "endpoint": SITE + "/Browse/CR/getResult/1",
        "selection": "catalogue raisonne works with an image whose 'Current Collection' is The Isamu Noguchi Foundation and Garden Museum (the Noguchi Museum's own collection); the catalogue marks no works as on view",
        "imageLicense": "in copyright (All images (c) INFGM): internal use only",
        "terms": "https://www.noguchi.org/terms-conditions/",
    })


if __name__ == "__main__":
    run()
