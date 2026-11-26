#!/usr/bin/env python3
"""Museum van Bommel van Dam (Venlo): its online collection ("digitaal depot") on vanbommelvandam.nl.

Source: the museum's website (Craft CMS over its Adlib database). The collection search has object-type facets
whose result lists are plain pages (/collectie/zoeken/object-schilderij/, then /p2/, /p3/ ... via the page's
"next page" link); each work has a page /collectie/<number>-<slug>/ with title, artist, object name, material,
year, dimensions, sub-collection, object number and acquisition, and the photo on imgix (we take the 1,600 px
rendition the page links and shrink it to 1,200 px). robots.txt only disallows /cpresources/; one request a
second.

Selection: the site doesn't say what is on view: every work with a photo among the paintings (~1,550),
sculpture (~170) and drawings (~3,030; the site's facet counts on 2026-11-26), in that order.

Rights: the site says images of collection items may not be used without permission ("Beelden van collectie
items mogen niet zonder toestemming gebruikt worden"), so every work goes to restricted.json with the
museum's web image in images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/vbvd.py
"""

import html
import json
import os
import re
import sys
import urllib.error

from common import Downloader, creator_line, details_line
from sitepages import page, text

MUSEUM_ID = "museum-van-bommel-van-dam"
SITE = "https://www.vanbommelvandam.nl"
FACETS = ["object-schilderij", "object-schilderij (drieluik)", "object-schilderij (tweeluik)", "object-sculptuur",
          "object-tekening"]


def facet_links(d, facet):
    links, url, n = [], f"{SITE}/collectie/zoeken/{facet}", 1
    while url:
        try:
            body = page(d, url, f"list-{facet}-{n:03d}")
        except urllib.error.HTTPError as error:
            if error.code != 404:
                raise
            print(f"  {facet}: page {n} answers 404; keeping the {len(links)} works listed before it")
            break
        before = len(links)
        for link in re.findall(r'href="https://www\.vanbommelvandam\.nl/collectie/([^"?/]+)/?"', body):
            if link != "zoeken" and not re.fullmatch(r"p\d+", link) and link not in links:
                links.append(link)
        nxt = re.search(r'href="([^"]+)" class="bottom-0 sr-only" id="nextPageLink"', body)
        # a page with nothing new is past the end of the list, whatever its "next page" link says
        url, n = (html.unescape(nxt.group(1)) if nxt and len(links) > before else None), n + 1
    return links


def detail(d, slug):
    path = os.path.join(d.cache, "obj", slug[:150] + ".json")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    body = d.get(f"{SITE}/collectie/{slug}/").decode("utf-8", "replace")
    specs = {text(k): text(v) for k, v in re.findall(r"<dt>(.*?)</dt>\s*<dd[^>]*>(.*?)</dd>", body, re.S)}
    title = re.search(r'<h2 class="text-2xl[^"]*">(.*?)</h2>', body, re.S)
    artists = re.search(r">\s*Kunstenaar\s*<(.*?)Specificaties", body, re.S)
    artist_names = [text(a) for a in re.findall(r"<a[^>]*>(.*?)</a>", artists.group(1), re.S)] if artists else []
    images = re.findall(r'(https://img-vbvd\.imgix\.net/images/adlib/[^"?]+\?[^" ]*fit=clip[^" ]*w=1600[^" ]*)', body)
    out = {"specs": specs, "title": text(title.group(1)) if title else None,
           "artists": [re.sub(r"\s+", " ", a) for a in artist_names if a],
           "image": html.unescape(images[0]) if images else None}
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".part", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)
    os.replace(path + ".part", path)
    return out


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    d.max_side = 1200
    restricted, seen = [], set()
    for facet in FACETS:
        links = facet_links(d, facet)
        print(f"  {facet}: {len(links)} works", flush=True)
        for slug in links:
            if slug in seen:
                continue
            seen.add(slug)
            try:
                rec = detail(d, slug)
            except Exception as error:
                print(f"  {slug}: {error}", file=sys.stderr)
                continue
            if not rec.get("image"):
                continue
            s = rec["specs"]
            artist = ", ".join(rec["artists"]) or None
            restricted.append({
                "id": s.get("Objectnummer") or f"vbvd-{slug}",
                "title": rec.get("title") or "Zonder titel",
                "artist": artist,
                "creatorInfo": creator_line(artist, s.get("Jaar")),
                "details": details_line(s.get("Objectnaam"), s.get("Materiaal"), s.get("Afmetingen"), s.get("Collectie")),
                "url": f"{SITE}/collectie/{slug}/",
                "imageURL": rec["image"],
                "_downloadURL": rec["image"],
            })
            if len(restricted) % 200 == 0:
                print(f"  {len(restricted)} works so far", flush=True)
    print(f"{MUSEUM_ID}: {len(restricted)} works with a photo")
    d.finish([], restricted, {
        "source": "vanbommelvandam.nl collection pages (object-type facet lists and /collectie/<slug>/ pages)",
        "endpoint": SITE + "/collectie/",
        "selection": "the site doesn't say what is on view: every painting, sculpture and drawing with a photo, in "
                     "that order",
        "imageLicense": "images may not be used without permission (site notice): internal use only",
        "terms": SITE + "/",
    })


if __name__ == "__main__":
    run()
