#!/usr/bin/env python3
"""Montgomery Museum of Fine Arts: the sculptures in its Caddell Sculpture Garden (on view outdoors).

Source: mmfa.org (WordPress). The museum's object database (collection.mmfa.org) is a kiosk behind a login whose
robots.txt only permits the root page, so we don't use it. The main site's "sculpture" post type
(wp-sitemap-posts-sculpture-1.xml, ~26 pages /sculpture/<slug>/) describes the sculptures installed in the
sculpture garden: title and year, artist, a text, and photos (we take the page's first 1,024 px image). robots.txt
asks for Crawl-delay: 10, so every request is 10 s apart.

Selection: the garden's sculptures, which are on view outdoors (onView true).

Rights: no licence stated (the site has a copyright and image-licensing page), so every work goes to
restricted.json with the museum's web image in images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/montgomery.py
"""

import re

from common import Downloader, creator_line
from sitepages import page, text

MUSEUM_ID = "montgomery-museum-of-fine-arts"
SITE = "https://mmfa.org"


def run():
    d = Downloader(MUSEUM_ID, delay=10.0, workers=1)
    sitemap = d.get(SITE + "/wp-sitemap-posts-sculpture-1.xml").decode("utf-8")
    slugs = list(dict.fromkeys(re.findall(r"<loc>https://mmfa\.org/sculpture/([^/<]+)/</loc>", sitemap)))
    print(f"{MUSEUM_ID}: {len(slugs)} sculpture pages")
    restricted = []
    for slug in slugs:
        try:
            body = page(d, f"{SITE}/sculpture/{slug}/", "sculpture-" + slug)
        except Exception as error:
            print(f"  {slug}: {error}")
            continue
        h1 = re.search(r"<h1[^>]*>(.*?)</h1>", body, re.S)
        h2 = re.search(r"</h1>.*?<h2[^>]*>(.*?)</h2>", body, re.S)
        para = re.search(r'elementor-widget-text-editor.*?<p>(.*?)</p>', body, re.S)
        after = body.split("</h1>", 1)[-1]
        img = re.search(r'<img[^>]+src="(https://mmfa\.org/wp-content/uploads/(?![^"]*logo)[^"]+)"[^>]*class="attachment-large', after)
        if not img or not h1:
            continue
        heading = text(h1.group(1))
        m = re.match(r"(.*?)\s*\(([^()]*\d{4}[^()]*)\)\s*$", heading)
        title, year = (m.group(1), m.group(2)) if m else (heading, None)
        artist = text(h2.group(1)) if h2 else None
        url = img.group(1)
        restricted.append({
            "id": "mmfa-" + slug,
            "title": title,
            "artist": artist,
            "creatorInfo": creator_line(artist, year),
            "details": "Caddell Sculpture Garden",
            "url": f"{SITE}/sculpture/{slug}/",
            "imageURL": url,
            "onView": True,
            "writeup": text(para.group(1)) if para else None,
            "_downloadURL": url,
        })
    d.finish([], restricted, {
        "source": "mmfa.org sculpture pages (the Caddell Sculpture Garden; from the site's sculpture sitemap)",
        "endpoint": SITE + "/wp-sitemap-posts-sculpture-1.xml",
        "selection": "the sculptures installed in the museum's sculpture garden (on view outdoors); the object database "
                     "is a login kiosk that robots.txt closes",
        "imageLicense": "no licence stated: internal use only",
        "terms": SITE + "/",
    })


if __name__ == "__main__":
    run()
