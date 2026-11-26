#!/usr/bin/env python3
"""Akron Art Museum: its online collection (akronartmuseum.org/collection/).

Source: the museum's WordPress site renders the collection from its Qi collections system. There is no
browse-all list or sitemap of objects: the collection pages are reached through a word search over titles and
artists (/collection/?fulltext=<word>&page_num=N, 24 works a page) and the "Collection Highlights" lists
(/collection/?highlight=<name>). Each result card gives the artist, title, medium, the object page
(/collection/?object=<id>) and the image file on akron.qi-cms.com (/media-live/_thumb/collection/<file>; the
full image is the same file under /_source/, up to ~2,300 px, shrunk to 1,200 px here). robots.txt asks for
"Crawl-delay: 10", so site pages are fetched 10 s apart (cards only, no object pages: they would take ~20 h);
the image host has no robots.txt and gets one request a second.

Selection: the site doesn't say what is on view. We gather the highlight lists and the results for 40 common
title words ("untitled", "the", "of", ...) and take every work they reach that has an image, paintings and
sculpture first (by medium). The first five words reached 4,030 works; how many the other 35 add is only known
once they are searched (each word's result pages are read in full, 10 s apart).

Rights: modern and contemporary art with no licence stated, so every work goes to restricted.json with the
museum's image in images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/akron.py
"""

import html
import re
import urllib.error
import urllib.parse

from common import Downloader, details_line
from sitepages import page, text

MUSEUM_ID = "akron-art-museum"
SITE = "https://akronartmuseum.org"
HIGHLIGHTS = ["Top Favorites", "Abstraction", "Recent Acquisitions"]
WORDS = ["untitled", "the", "of", "a", "and", "in", "on", "with", "no", "to", "for", "from", "at", "series", "portrait",
         "landscape", "study", "figure", "woman", "man", "head", "composition", "light", "red", "blue", "black", "white",
         "house", "city", "street", "girl", "boy", "night", "day", "self", "new", "life", "green", "yellow", "two"]
PAINTING = ("oil", "acrylic", "tempera", "canvas", "panel", "enamel on", "encaustic", "gouache on board")
SCULPTURE = ("bronze", "steel", "marble", "wood", "aluminum", "iron", "stone", "ceramic", "glass", "plaster", "resin",
             "fiberglass", "terracotta", "porcelain", "stoneware", "installation", "neon", "brass", "copper")


def cards(body):
    out = []
    for block in body.split('<div class="objects col-md-4')[1:]:
        obj = re.search(r'href="/collection/\?object=(\d+)"', block)
        img = re.search(r'data-src="([^"]+/media-live/_thumb/[^"]+)"', block)
        if not obj or not img:
            continue
        artist = re.search(r'<a href="/collection/\?artist=\d+">(.*?)</a>', block, re.S)
        title = re.search(r'<em>\s*<a [^>]*>(.*?)</a>', block, re.S)
        medium = re.search(r'<p class="mb-0">(.*?)</p>', block, re.S)
        out.append({"object": obj.group(1), "thumb": html.unescape(img.group(1)),
                    "artist": text(artist.group(1)) if artist else None,
                    "title": text(title.group(1)) if title else None,
                    "medium": text(medium.group(1)) if medium else None})
    return out


def search(d, param, value, found):
    number = 1
    while True:
        query = urllib.parse.urlencode({param: value, **({"page_num": number} if number > 1 else {})})
        body = page(d, f"{SITE}/collection/?{query}", f"{param}-{value}-{number:03d}")
        new = [c for c in cards(body) if c["object"] not in found]
        for c in new:
            found[c["object"]] = c
        total = re.search(r"Total Pages:\s*(\d+)\s*\|\s*Total Objects:\s*(\d+)", body)
        if number == 1:
            print(f"  {param}={value}: {total.group(2) if total else 0} objects; {len(found)} gathered", flush=True)
        if not total or number >= int(total.group(1)):
            break
        number += 1


def rank(card):
    medium = (card.get("medium") or "").lower()
    if any(w in medium for w in PAINTING):
        return 0
    if any(w in medium for w in SCULPTURE):
        return 1
    return 2


class ImageHost(Downloader):
    """The image host answers a missing file with its login page (HTML): treat that as a missing image
    rather than as bot protection (which common.Downloader.image backs off from and eventually stops on)."""

    def get(self, url, headers=None, retries=6):
        data = super().get(url, headers=headers, retries=retries)
        if "/media-live/" in url and re.match(rb"\s*(<!doctype|<html)", data[:200], re.I):
            raise urllib.error.HTTPError(url, 404, "no such image (the host answered with its login page)", None, None)
        return data


def run():
    site = Downloader(MUSEUM_ID, delay=10.0, workers=1)  # robots.txt: Crawl-delay 10
    d = ImageHost(MUSEUM_ID, delay=1.0, workers=1)  # the image host
    d.max_side = 1200
    found = {}
    for name in HIGHLIGHTS:
        search(site, "highlight", name, found)
    for word in WORDS:
        search(site, "fulltext", word, found)
    works = sorted(found.values(), key=lambda c: (rank(c), int(c["object"])))
    print(f"{MUSEUM_ID}: {len(works)} works gathered", flush=True)
    restricted = []
    for c in works:
        image = c["thumb"].replace("/_thumb/", "/_source/")
        restricted.append({
            "id": f"akron-{c['object']}",
            "title": c["title"] or "Untitled",
            "artist": c["artist"],
            "creatorInfo": c["artist"],
            "details": details_line(c["medium"]),
            "url": f"{SITE}/collection/?object={c['object']}",
            "imageURL": image,
            "_downloadURL": image,
        })
    d.finish([], restricted, {
        "source": "akronartmuseum.org online collection (search-result cards; images from akron.qi-cms.com)",
        "endpoint": SITE + "/collection/",
        "selection": "the site doesn't say what is on view and has no browse-all list: every work with an image in "
                     "the Collection Highlights lists and the results of 40 common title words, paintings and "
                     "sculpture first (by medium)",
        "imageLicense": "no licence stated: internal use only",
        "terms": SITE + "/terms-of-use/",
    })


if __name__ == "__main__":
    run()
