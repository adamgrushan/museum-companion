#!/usr/bin/env python3
"""Kunstmuseum Bonn: its online collection ("Sammlung online") on kunstmuseum-bonn.de.

Source: the museum's WordPress site. The artworks sitemap https://www.kunstmuseum-bonn.de/de/kmb_artwork-sitemap.xml
lists every artwork page (/de/sammlung/sammlung-online/kunstwerke/<slug>/, ~50), each giving the artist,
title with year, a German text, object type, material and technique, dimensions, inventory number,
department and the photo (the full upload, shrunk to 1,200 px). robots.txt allows everything; one request a
second.

Selection: the site doesn't say what is on view: every artwork of the online collection with a photo,
paintings and sculpture first.

Rights: no licence is stated (mostly 20th-century art, some in copyright), so every work goes to
restricted.json with the museum's web image in images-restricted/ for internal use only (see common.py). The
texts are German, so they go in writeupDutch ("the museum's language").

Usage: python3 tools/sources/kunstmuseumbonn.py
"""

import html
import re

from common import Downloader, creator_line, details_line
from sitepages import page, text

MUSEUM_ID = "kunstmuseum-bonn"
SITEMAP = "https://www.kunstmuseum-bonn.de/de/kmb_artwork-sitemap.xml"
FIRST = ("malerei", "skulptur", "plastik", "objekt", "installation")


def parse(url, body):
    author = re.search(r'<h2 class="post-author">(.*?)</h2>', body, re.S)
    title = re.search(r'<h4 class="post-title">(.*?)</h4>', body, re.S)
    title = text(title.group(1)) if title else None
    date = None
    if title:
        m = re.match(r"(.*),\s*([^,]*\d{4}[^,]*)$", title)
        if m:
            title, date = m.group(1), m.group(2)
    info = dict((text(k), text(v)) for k, v in re.findall(r"<h5>([^<]*)</h5>\s*<p>(.*?)</p>", body, re.S))
    image = re.search(r'<div class="swiper-slide">\s*<div class="img-wrapper">\s*<img [^>]*src="([^"]+)"', body)
    writeup = re.search(r'<div class="post-body">(.*?)</div>', body, re.S)
    artist = text(author.group(1)) if author else None
    number = info.get("Inventarnummer")
    return info.get("Objektart") or "", {
        "id": f"Inv. {number}" if number else "bonn-" + url.rstrip("/").rsplit("/", 1)[1],
        "title": title or "Ohne Titel",
        "artist": artist,
        "creatorInfo": creator_line(artist, date),
        "details": details_line(info.get("Objektart"), info.get("Material und Technik"), info.get("Maße"),
                                info.get("Abteilung")),
        "url": url,
        "imageURL": html.unescape(image.group(1)) if image else None,
        "writeupDutch": text(writeup.group(1)) if writeup else None,
    }


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    d.max_side = 1200
    urls = re.findall(r"<loc>([^<]+)</loc>", page(d, SITEMAP, "sitemap"))
    print(f"{MUSEUM_ID}: {len(urls)} artwork pages")
    records = []
    for url in urls:
        try:
            body = page(d, url, "work-" + url.rstrip("/").rsplit("/", 1)[1])
        except Exception as error:
            print(f"  {url}: {error}")
            continue
        kind, rec = parse(url, body)
        if rec["imageURL"]:
            records.append((0 if kind.lower() in FIRST else 1, rec))
    records.sort(key=lambda r: r[0])
    restricted = [{**{k: v for k, v in rec.items() if v}, "_downloadURL": rec["imageURL"]} for _, rec in records]
    d.finish([], restricted, {
        "source": "kunstmuseum-bonn.de Sammlung online (artwork pages listed in the kmb_artwork sitemap)",
        "endpoint": SITEMAP,
        "selection": "every artwork of the online collection with a photo (the site doesn't say what is on view), "
                     "paintings and sculpture first",
        "imageLicense": "no licence stated: internal use only",
        "terms": "https://www.kunstmuseum-bonn.de/de/impressum/",
    })


if __name__ == "__main__":
    run()
