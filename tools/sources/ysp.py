#!/usr/bin/env python3
"""Yorkshire Sculpture Park: the sculptures sited in the park ("Art Outdoors", ysp.org.uk).

Source: the site's sitemap (https://ysp.org.uk/sitemap.xml) lists one page per work under /art-outdoors/
(~100). Each page gives "Artist: Title" as its heading, a Details block (Artist(s), Year, Location in the
park), an English text, and a photo gallery whose first image is an uncropped 1,080 px view of the work
(when there is no gallery we take the page header's photo at its default ~550 px size, which keeps the
photo's proportions). robots.txt allows everything
but a few system folders; we go at one request a second.

Selection: every Art Outdoors page; these are the works placed in the park (YSP Collection and loans), so
a work whose page names a Location is marked onView.

Rights: modern and contemporary sculpture with no licence stated, so every work goes to restricted.json
with the site's photo in images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/ysp.py
"""

import html
import json
import re

from common import Downloader, creator_line, details_line
from sitepages import page, text

MUSEUM_ID = "yorkshire-sculpture-park"
SITE = "https://ysp.org.uk"
SITEMAP = SITE + "/sitemap.xml"


def detail(body, label):
    m = re.search(r">\s*%s\s*<.*?<(?:dd|div|p|span)[^>]*>(.*?)</" % re.escape(label), body, re.S)
    return text(m.group(1)) if m else None


def parse(url, body):
    body = re.sub(r"<script.*?</script>|<style.*?</style>|<svg.*?</svg>", "", body, flags=re.S)
    m = re.search(r'<h1 class="c-page-header__title[^>]*>(.*?)</h1>', body, re.S) or re.search(r"<title>(.*?)\|", body, re.S)
    heading = text(m.group(1)) if m else url.rsplit("/", 1)[1]
    artist = detail(body, "Artist(s)")
    title = heading
    if artist and heading.lower().startswith(artist.lower() + ":"):
        title = heading[len(artist) + 1:].strip()
    elif ":" in heading:
        artist = artist or heading.split(":", 1)[0].strip()
        title = heading.split(":", 1)[1].strip()
    year, location = detail(body, "Year"), detail(body, "Location")
    image = None
    m = re.search(r"<v-gallery-thumbs[^>]*items='([^']*)'", body)
    if m:
        try:
            items = json.loads(html.unescape(m.group(1)))
            image = next((i["imageUrl"] for i in items if i.get("type") == "image" and i.get("imageUrl")), None)
        except ValueError:
            pass
    if not image:
        header = re.search(r'<img\s+class="o-image__full"[^>]*>', body.split('id="page-content"')[0])
        if header:
            # its src keeps the photo's proportions; the srcset sizes are cropped to a wide banner
            m = re.search(r'\ssrc="([^"]+)"', header.group(0))
            image = html.unescape(m.group(1)) if m else None
    paragraphs = []
    m = re.search(r'id="page-content">(.*?)(?:>\s*Details\s*<|$)', body, re.S)
    if m:
        for p in re.findall(r"<p[^>]*>(.*?)</p>", m.group(1), re.S):
            p = text(p)
            if p:
                paragraphs.append(p.replace("\n", " "))
    credit = next((p for p in paragraphs if p.lower().startswith("courtesy")), None)
    writeup = "\n\n".join(p for p in paragraphs if p != credit) or None
    return {
        "id": "ysp-" + url.rstrip("/").rsplit("/", 1)[1],
        "title": title,
        "artist": artist,
        "creatorInfo": creator_line(artist, year),
        "details": details_line(f"Location: {location}" if location else None, credit),
        "url": url,
        "imageURL": image,
        "onView": True if location else None,
        "writeup": writeup,
        "_downloadURL": image,
    }


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    sitemap = page(d, SITEMAP, "sitemap")
    urls = sorted({u.rstrip("/") for u in re.findall(r"<loc>\s*(https://ysp\.org\.uk/art-outdoors/[^<\s]+)\s*</loc>", sitemap)
                   if not u.rstrip("/").endswith(("/finder", "/featured-collections"))})
    print(f"{MUSEUM_ID}: {len(urls)} Art Outdoors pages")
    restricted = []
    for n, url in enumerate(urls, 1):
        try:
            record = parse(url, page(d, url, "work-" + url.rsplit("/", 1)[1]))
        except Exception as error:
            print(f"  {url}: {error}")
            continue
        if record["imageURL"]:
            restricted.append(record)
        if n % 25 == 0:
            print(f"  pages {n}/{len(urls)}")
    d.finish([], restricted, {
        "source": "ysp.org.uk Art Outdoors pages (listed in the site's sitemap.xml)",
        "endpoint": SITEMAP,
        "selection": "every Art Outdoors page with a photo: the sculptures sited in the park (YSP Collection and "
                     "loans); onView where the page names a location in the park",
        "imageLicense": "no licence stated: internal use only",
        "terms": "https://ysp.org.uk/terms-and-conditions",
    })


if __name__ == "__main__":
    run()
