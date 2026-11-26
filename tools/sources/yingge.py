#!/usr/bin/env python3
"""New Taipei City Yingge Ceramics Museum: its digital collection search (digital.ceramics.ntpc.gov.tw).

Source: the museum's "Digital Museum of Taiwan Ceramics" site (English pages under /en-us/). Its collection
search lists every work 12 a page at /en-us/Searcher/2_1.htm?<page> (plain GET pages, ~310 pages, ~3,700 works);
each card gives the title, accession number, author, dimensions, the work page (/en-us/Searcher/3_<accession>.htm)
and the photo, served by the Ministry of Culture's image server (collections.culture.tw/ShowGalImage.aspx, the
same 640 px image the work page shows). Neither host has a robots.txt (the image host redirects it to its
home page); one request a second.

Selection: the site doesn't say what is on view: every work in the list with a photo, in the list's order.

Rights: modern and contemporary ceramics, no licence stated, so every work goes to restricted.json with the
site's image in images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/yingge.py
"""

import html
import re

from common import Downloader, details_line
from sitepages import page, text

MUSEUM_ID = "new-taipei-city-yingge-ceramics-museum"
SITE = "https://digital.ceramics.ntpc.gov.tw"
LIST = SITE + "/en-us/Searcher/2_1.htm?{}"


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=3)  # the image server takes ~2-3 s per image; requests still start >= 1 s apart
    cards, number, last = {}, 1, None
    while True:
        body = page(d, LIST.format(number), f"list-{number:04d}")
        if last is None:
            pages = [int(n) for n in re.findall(r"2_1\.htm\?(\d+)", body)]
            last = max(pages) if pages else 1
            print(f"{MUSEUM_ID}: {last} list pages", flush=True)
        for href, image, title, info in re.findall(
                r'<a href="(3_[^"]+\.htm)"[^>]*>\s*<div class="ruexb"\s*>\s*<div class="ruexpc"><img src="([^"]+)"'
                r'.*?<div class="ruexth1">(.*?)</div>\s*<div class="ruextxt">(.*?)</div>', body, re.S):
            lines = [l.strip() for l in re.split(r"<br\s*/?>", info) if l.strip()]
            accession = text(lines[0]) if lines else href[2:-4]
            fields = dict((k.strip(), v.strip()) for k, v in (l.split(":", 1) for l in map(text, lines[1:]) if l and ":" in l))
            if accession not in cards:
                cards[accession] = {"href": href, "image": html.unescape(image), "title": text(title),
                                    "author": fields.get("Author"), "size": fields.get("Dimensions")}
        if number >= last:
            break
        number += 1
        if number % 50 == 0:
            print(f"  list page {number}/{last}: {len(cards)} works", flush=True)
    restricted = []
    for accession, c in cards.items():
        restricted.append({
            "id": accession,
            "title": c["title"] or "Untitled",
            "artist": c["author"],
            "creatorInfo": c["author"],
            "details": details_line(c["size"]),
            "url": f"{SITE}/en-us/Searcher/{c['href']}",
            "imageURL": c["image"],
            "_downloadURL": c["image"],
        })
    d.finish([], restricted, {
        "source": "digital.ceramics.ntpc.gov.tw collection search list pages (English); images from collections.culture.tw",
        "endpoint": SITE + "/en-us/Searcher/1.htm",
        "selection": "every work in the collection search with a photo, in the site's order (it doesn't say what is on "
                     "view)",
        "imageLicense": "no licence stated: internal use only",
        "terms": SITE,
    })


if __name__ == "__main__":
    run()
