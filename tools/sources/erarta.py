#!/usr/bin/env python3
"""Erarta Museum of Contemporary Art (St Petersburg): its online collection on erarta.com.

Source: the museum's website (1C-Bitrix). The English sitemap's works section (sitemap-iblock-60.xml) lists every
work page /en/museum/collection/works/detail/<inventory>/ (~355, the same set the paged collection list shows);
each gives the artist, title, art form, medium, year and size, and the photo (/upload/iblock/..., shrunk to
1,200 px). robots.txt disallows /bitrix/, */index.php and paging parameters (PAGEN), none of which we use; one
request a second.

Selection: the site doesn't say what is on view: every work in the online collection with a photo, paintings and
sculpture first (all fit under 3,000).

Rights: "© Erarta. All rights reserved.", so every work goes to restricted.json with the museum's web image in
images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/erarta.py
"""

import html
import re

from common import Downloader, creator_line, details_line
from sitepages import page, text

MUSEUM_ID = "erarta"
SITE = "https://www.erarta.com"
FIRST = ("painting", "sculpture")


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    d.max_side = 1200
    sitemap = d.get(SITE + "/en/sitemap-iblock-60.xml").decode("utf-8")
    numbers = list(dict.fromkeys(re.findall(r"/en/museum/collection/works/detail/([^/<]+)/", sitemap)))
    print(f"{MUSEUM_ID}: {len(numbers)} work pages")
    records = []
    for number in numbers:
        try:
            body = page(d, f"{SITE}/en/museum/collection/works/detail/{number}/", "work-" + number)
        except Exception as error:
            print(f"  {number}: {error}")
            continue
        img = re.search(r'<a class="inspect-link" href="(/upload/[^"]+)"', body)
        if not img:
            continue
        artist = re.search(r'<a class="item-main__author"[^>]*>(.*?)</a>', body, re.S)
        title = re.search(r'<h1 class="item-main__title[^"]*">(.*?)</h1>', body, re.S)
        info = {text(k).rstrip(":"): text(v) for k, v in re.findall(
            r'<div class="item-main__info-title">(.*?)</div>\s*<div class="item-main__info-text">(.*?)</div>', body, re.S)}
        artist = text(artist.group(1)) if artist else None
        url = SITE + html.unescape(img.group(1))
        records.append(((info.get("art form") or "").lower() not in FIRST, {
            "id": number,
            "title": text(title.group(1)) if title else "Untitled",
            "artist": artist,
            "creatorInfo": creator_line(artist, info.get("year")),
            "details": details_line(info.get("art form"), info.get("medium"), f"{info['size']} cm" if info.get("size") else None),
            "url": f"{SITE}/en/museum/collection/works/detail/{number}/",
            "imageURL": url,
            "_downloadURL": url,
        }))
    records.sort(key=lambda p: p[0])
    restricted = [r for _, r in records]
    d.finish([], restricted, {
        "source": "erarta.com work pages (from the English sitemap's collection works section)",
        "endpoint": SITE + "/en/sitemap-iblock-60.xml",
        "selection": "every work in the online collection with a photo (the site doesn't say what is on view), "
                     "paintings and sculpture first",
        "imageLicense": "© Erarta, all rights reserved: internal use only",
        "terms": SITE + "/en/",
    })


if __name__ == "__main__":
    run()
