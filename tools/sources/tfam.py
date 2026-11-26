#!/usr/bin/env python3
"""Taipei Fine Arts Museum: its collection search (www.tfam.museum/Collection/CollectionList.aspx, English).

Source: the collection page fills its list from the site's own JSON endpoint, which the page calls with a POST
(https://www.tfam.museum/ashx/Collection.ashx?ddlLang=en-us, body {"JJMethod": "GetCollectionList", "MType":
<medium>, "pg_num": N, "pg_size": 100}; no key or login, ~6,100 works). Each row gives the museum's catalogue
number (分類號), English title, year, artist and medium; the page shows the image
https://www.tfam.museum/File/Collection/Image//<number>1.jpg (640 px; works without a photo have none).
robots.txt has no rules; one request a second.

Selection: the site doesn't say what is on view: every work listed in these media, in this order: oil
paintings, sculpture, ink paintings, mixed media, watercolours, ceramics, then calligraphy, sketches, prints,
photography, handicraft, design and caricature (a work whose image is missing stays in restricted.json without
an image). The image server is slow (~5 s an image, four at a time: ~2 s apart on average), so all ~6,100
take about 3.5 hours.

Rights: modern and contemporary Taiwanese art, no licence stated, so every work goes to restricted.json with
the museum's image in images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/tfam.py
"""

import json
import os
import urllib.request

from common import USER_AGENT, Downloader, creator_line, details_line

MUSEUM_ID = "taipei-fine-arts-museum"
SITE = "https://www.tfam.museum"
API = SITE + "/ashx/Collection.ashx?ddlLang=en-us"
MEDIA = ["Oil Painting", "Sculpture", "Ink Painting", "Mixed Media", "Watercolor", "Ceramics", "Calligraphy",
         "Sketch", "Print", "Photography", "Handicraft", "Design", "Caricature"]
PAGE = 100


def post(d, body, cache_name):
    path = os.path.join(d.cache, cache_name)
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    for attempt in range(4):
        d._pace()
        try:
            request = urllib.request.Request(API, data=json.dumps(body).encode(), headers={
                "User-Agent": USER_AGENT, "Accept": "application/json", "Content-Type": "application/json; charset=utf-8"})
            with urllib.request.urlopen(request, timeout=60) as response:
                data = json.loads(response.read())
            break
        except Exception as error:
            if attempt == 3:
                raise
            print(f"  retry {cache_name}: {error}", flush=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    return data


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=4)  # the server takes ~5 s per image; requests still start >= 1 s apart
    rows = {}
    for medium in MEDIA:
        number = 1
        while True:
            data = post(d, {"JJMethod": "GetCollectionList", "MType": medium, "pg_num": number, "pg_size": PAGE},
                        f"list-{medium.replace(' ', '_')}-{number:03d}.json")
            batch = data.get("Data") or []
            if number == 1:
                print(f"  {medium}: {batch[0]['Total'] if batch else 0} works", flush=True)
            for row in batch:
                rows.setdefault(row["分類號"], row)
            if len(batch) < PAGE:
                break
            number += 1
    print(f"{MUSEUM_ID}: {len(rows)} works listed", flush=True)
    restricted = []
    for number, row in rows.items():
        image = f"{SITE}/File/Collection/Image//{number}1.jpg"
        restricted.append({
            "id": number,
            "title": row.get("Title") or "Untitled",
            "artist": row.get("Artist"),
            "creatorInfo": creator_line(row.get("Artist"), row.get("年代")),
            "details": details_line(row.get("Type")),
            "url": f"{SITE}/Collection/CollectionDetail.aspx?ddlLang=en-us&CID={int(row['CID'])}",
            "imageURL": image,
            "_downloadURL": image,
        })
    d.finish([], restricted, {
        "source": "TFAM collection list (the JSON endpoint its collection page calls, /ashx/Collection.ashx); "
                  "images from /File/Collection/Image/",
        "endpoint": API,
        "selection": "the site doesn't say what is on view: every work listed, oil paintings, sculpture, ink paintings, "
                     "mixed media, watercolours, ceramics, then other media",
        "imageLicense": "no licence stated: internal use only",
        "terms": SITE,
    })


if __name__ == "__main__":
    run()
