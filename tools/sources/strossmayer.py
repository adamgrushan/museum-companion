#!/usr/bin/env python3
"""Strossmayer Gallery of Old Masters (HAZU, Zagreb): its online catalogue ("Katalog", sgallery.hazu.hr).

Source: the gallery's WordPress site. Every catalogue entry has a page /slike-katalog/sg-<n>/ listed in the site's
sitemap (wp-sitemap-posts-slike-katalog-1.xml, ~140 paintings; the REST API has the entries but not their
fields). Each page gives the title, artist (or attribution), technique, dimensions, provenance, the collection
with the inventory number (SG-<n>), and the photo (full size, shrunk to 1,200 px here). robots.txt only
disallows /wp-admin/; one request a second.

Selection: every catalogue entry with a photo. The gallery's building is closed to visitors since the 2020
earthquake (the site says so), so nothing is marked on view.

Rights: old master paintings, but no licence is stated for the photographs, so every work goes to
restricted.json with the site's image in images-restricted/ for internal use only (see common.py). Labels are
Croatian.

Usage: python3 tools/sources/strossmayer.py
"""

import html
import re

from common import Downloader, creator_line, details_line
from sitepages import page, text

MUSEUM_ID = "strossmayer-gallery-of-old-masters"
SITE = "https://sgallery.hazu.hr"
SITEMAP = SITE + "/wp-sitemap-posts-slike-katalog-1.xml"


def span(body, number):
    m = re.search(r'<span id="span-%d-\d+" class="ct-span"\s*>(.*?)</span>' % number, body, re.S)
    return text(m.group(1)).rstrip(",").strip() if m and text(m.group(1)) else None


def parse(url, body):
    m = re.search(r'class="oxy-lightbox_inner" data-src="([^"]+)"', body) or \
        re.search(r'<img id="image-7-\d+"[^>]*src="([^"]+)"', body)
    if not m:
        return None
    image = html.unescape(m.group(1))
    title, artist, title2 = span(body, 10), span(body, 17), span(body, 24)
    collection = span(body, 92)
    number = re.search(r"inv\.\s*br\.\s*(\S+)", collection or "")
    date = None
    if title2 and title and title2.startswith(title) and title2 != title:
        date = title2[len(title):].strip(" ,") or None
    return {
        "id": number.group(1) if number else "sg-" + url.rstrip("/").rsplit("/", 1)[1],
        "title": title or title2 or "Bez naslova",
        "artist": artist,
        "creatorInfo": creator_line(artist, date),
        "details": details_line(span(body, 103), span(body, 105), collection),
        "provenance": span(body, 89),
        "url": url,
        "imageURL": image,
        "_downloadURL": image,
    }


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    d.max_side = 1200
    urls = sorted(set(re.findall(r"<loc>\s*(https://sgallery\.hazu\.hr/slike-katalog/[^<\s]+)\s*</loc>",
                                 page(d, SITEMAP, "katalog-sitemap"))))
    print(f"{MUSEUM_ID}: {len(urls)} catalogue pages", flush=True)
    restricted, seen = [], set()
    for n, url in enumerate(urls, 1):
        try:
            record = parse(url, page(d, url, "work-" + url.rstrip("/").rsplit("/", 1)[1]))
        except Exception as error:
            print(f"  {url}: {error}", flush=True)
            continue
        if record:
            if record["id"] in seen:
                record["id"] += " (" + url.rstrip("/").rsplit("/", 1)[1] + ")"
            seen.add(record["id"])
            restricted.append(record)
        if n % 50 == 0:
            print(f"  pages {n}/{len(urls)}", flush=True)
    d.finish([], restricted, {
        "source": "sgallery.hazu.hr catalogue pages (listed in the site's wp-sitemap-posts-slike-katalog-1.xml)",
        "endpoint": SITEMAP,
        "selection": "every catalogue entry with a photo (the gallery is closed to visitors since the 2020 earthquake; "
                     "nothing marked on view)",
        "imageLicense": "no licence stated for the photographs: internal use only",
        "terms": SITE,
    })


if __name__ == "__main__":
    run()
