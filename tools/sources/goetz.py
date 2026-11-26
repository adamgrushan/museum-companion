#!/usr/bin/env python3
"""Sammlung Goetz (Munich): its "Sammlung Online".

Source: https://online.sammlung-goetz.de/ (TYPO3; robots.txt only disallows /typo3/). The English sitemap's works
section (sitemap-type/works/..., ~1,030 pages /en/work/<slug>/) lists the works online; each page gives title,
artist, year, edition, material/technique, dimensions, length, category (painting, sculpture, photography, media
art, ...), sub-collection, a text, and the photo (the page's og:image, a TYPO3 rendition). One request a second.

Selection: the collection is shown in changing exhibitions and the site doesn't say what is on view: every work
online with a photo, paintings, sculpture and installations first, media art last (all fit under 3,000).

Rights: contemporary art; no licence is stated, so every work goes to restricted.json with the collection's web
image in images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/goetz.py
"""

import hashlib
import re

from common import Downloader, creator_line, details_line
from sitepages import page, meta, text

MUSEUM_ID = "sammlung-goetz"
SITE = "https://online.sammlung-goetz.de"
ORDER = {"painting": 0, "sculpture": 0, "installation": 0, "object": 0, "drawing": 1, "work on paper": 1,
         "photography": 2, "media art": 3}


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    d.max_side = 1200
    slugs = []
    for path in ("/en/sitemap-type/works/sitemap.xml", "/en/sitemap-type/works/page/1/sitemap.xml",
                 "/en/sitemap-type/works/page/2/sitemap.xml"):
        try:
            xml = d.get(SITE + path).decode("utf-8")
        except Exception:
            continue
        slugs += re.findall(r"<loc>https://online\.sammlung-goetz\.de/en/work/([^/<]+)/</loc>", xml)
    slugs = list(dict.fromkeys(slugs))
    print(f"{MUSEUM_ID}: {len(slugs)} work pages", flush=True)
    records = []
    for slug in slugs:
        try:
            body = page(d, f"{SITE}/en/work/{slug}/", "work-" + slug)
        except Exception as error:
            print(f"  {slug}: {error}")
            continue
        image = meta(body, "og:image")
        if not image or "_processed_" not in image:
            continue
        title = re.search(r'<h1 id="artwork">(.*?)</h1>', body, re.S)
        artists = [text(a) for a in re.findall(r'<p class="art-works__artist">(.*?)</p>', body, re.S)]
        info = {}
        for label, value in re.findall(r'<span class="art-works__info-title">(.*?)</span>(.*?)</li>', body, re.S):
            vals = [text(v) for v in re.findall(r'<span class="art-works__info-info">(.*?)</span>', value, re.S)]
            info[text(label)] = ", ".join(v for v in vals if v)
        essay = re.search(r'class="textmedia section media-section".*?<div class="text-wrapper">(.*?)</div>', body, re.S)
        category = info.get("Category") or ""
        artist = ", ".join(a for a in artists if a) or None
        records.append((ORDER.get(category.lower(), 2), {
            # some slugs are whole sentences, too long for a file name: shorten, keeping them unique
            "id": "goetz-" + (slug if len(slug) <= 100 else slug[:90] + "-" + hashlib.md5(slug.encode()).hexdigest()[:8]),
            "title": text(title.group(1)) if title else "Untitled",
            "artist": artist,
            "creatorInfo": creator_line(artist, info.get("Year")),
            "details": details_line(category or None, info.get("Material/Technique"), info.get("Dimensions"),
                                    info.get("Length"), info.get("Edition")),
            "url": f"{SITE}/en/work/{slug}/",
            "imageURL": image,
            "writeup": text(essay.group(1)) if essay else meta(body, "og:description"),
            "_downloadURL": image,
        }))
    records.sort(key=lambda p: p[0])
    restricted = [r for _, r in records][:3000]
    d.finish([], restricted, {
        "source": "online.sammlung-goetz.de work pages (from the English sitemap's works section)",
        "endpoint": SITE + "/en/sitemap-type/works/sitemap.xml",
        "selection": "every work online with a photo (shown in changing exhibitions; the site doesn't say what is on "
                     "view): paintings, sculpture and installations first, media art last",
        "imageLicense": "no licence stated: internal use only",
        "terms": SITE + "/en/",
    })


if __name__ == "__main__":
    run()
