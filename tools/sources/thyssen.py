#!/usr/bin/env python3
"""Museo Nacional Thyssen-Bornemisza: works on display, from museothyssen.org (English work pages).

Source: the sitemap (sitemap.xml?page=1..6) lists every work page, /en/collection/artists/<artist>/<work>. The site's
search (/buscador) is disallowed by robots.txt and isn't used. Each work page carries a "Room N" link when the work is
on display, so only pages with a room are kept (works in storage or on loan have none). Fields come from the page HTML
and its schema.org VisualArtwork JSON-LD; the curatorial text becomes writeup (English).

Images: the site doesn't mark any work as public domain / CC0 (many show (c) lines), so every work goes to
restricted.json with the museum's own web image (its full_resolution rendition, downloaded and resized to 1,200 px on
the long edge) in images-restricted/, for internal use only (see common.py). robots.txt disallows
/sites/default/files/images/obras/, which isn't where these images live (/sites/default/files/styles/.../imagen/obras/).

Usage: python3 tools/sources/thyssen.py
"""

import html
import json
import os
import re
import subprocess

from common import Downloader, clean, creator_line, details_line

MUSEUM_ID = "thyssen-bornemisza-museum"
SITE = "https://www.museothyssen.org"
CAP = 3000


def text_cached(d, url, name):
    path = os.path.join(d.cache, name)
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return f.read()
    body = d.get(url).decode("utf-8", "replace")
    with open(path, "w", encoding="utf-8") as f:
        f.write(body)
    return body


def strip(fragment):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", fragment or ""))).strip()


def parse(page, url):
    room = re.search(r">\s*(Room\s+[^<\s][^<]*?)\s*<", page)
    if not room:
        return None
    ld = None
    for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', page, re.S):
        try:
            data = json.loads(m.group(1))
        except ValueError:
            continue
        if data.get("@type") == "VisualArtwork":
            ld = data
    if not ld:
        return None
    title = strip((re.search(r"<h1[^>]*>(.*?)</h1>", page, re.S) or [None, ld.get("name")])[1]) or ld.get("name")
    artist = strip((re.search(r'id="rs_artwork_artist"[^>]*>(.*?)</a>', page, re.S) or [None, ""])[1])
    date = strip((re.search(r'field--FechasThyssen[^>]*>(.*?)</div>', page, re.S) or [None, ""])[1])
    inv = re.search(r"Inv\. no\.\s*<div[^>]*>(.*?)</div>\s*(?:\(\s*<div[^>]*>(.*?)</div>)?", page, re.S)
    number = strip(inv.group(2) or inv.group(1)) if inv else ld.get("identifier")
    # "Oil on masonite. <div>41.3 x 60.7 cm</div>"
    block = re.search(r'<div>\s*([^<]*?)\s*<div class="field--string u-display-inline">([^<]*cm[^<]*)</div>', page)
    medium = strip(block.group(1)).rstrip(".") if block else details_line(ld.get("artMedium"), ld.get("artworkSurface"))
    dimensions = strip(block.group(2)) if block else None
    image = re.search(r'data-href="([^"]*full_resolution[^"]*)"', page)
    image = image.group(1) if image else ld.get("image")
    creator = ld.get("creator") or []
    artist = artist or (creator[0].get("name") if creator else "")
    return {
        "id": number,
        "title": title,
        "artist": artist or None,
        "creatorInfo": creator_line(artist, date),
        "details": details_line(medium, dimensions),
        "url": url,
        "imageURL": image,
        "writeup": clean(ld.get("description")),
        "onView": True,
        "_downloadURL": image,
        "_room": room.group(1),
    }


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    urls = []
    for page in range(1, 7):
        xml = text_cached(d, f"{SITE}/sitemap.xml?page={page}", f"sitemap-{page}.xml")
        urls += re.findall(r"<loc>([^<]*)</loc>", xml)
    urls = sorted({u for u in urls if re.match(r"https://www\.museothyssen\.org/en/collection/artists/[^/]+/[^/]+$", u)})
    print(f"{MUSEUM_ID}: {len(urls)} work pages in the sitemap")
    restricted, off = [], 0
    for number, url in enumerate(urls, 1):
        name = "work-" + re.sub(r"[^A-Za-z0-9_-]+", "_", url.split("/artists/")[1]) + ".html"
        try:
            page = text_cached(d, url, name)
        except Exception as error:
            print(f"  {url}: {error}")
            continue
        rec = parse(page, url)
        if rec and rec["id"] and rec["_downloadURL"]:
            rec.pop("_room")
            restricted.append(rec)
        else:
            off += 1
        if number % 100 == 0:
            print(f"  pages {number}/{len(urls)}: {len(restricted)} on display")
    print(f"{MUSEUM_ID}: {len(restricted)} on display with an image, {off} pages skipped (no room or image)")
    restricted = restricted[:CAP]
    d.finish([], restricted, {
        "source": "museothyssen.org work pages, listed by the site's sitemap",
        "endpoint": SITE + "/sitemap.xml",
        "selection": "work pages /en/collection/artists/<artist>/<work> from the sitemap that show a 'Room N' location "
                     "(the site's marker for works on display) and have an image; at most 3,000",
        "imageLicense": "none marked as public domain / CC0: all in-copyright, kept for internal use only",
        "terms": SITE + "/en/use-images",
    })
    # Downloaded images are the 3,000 px originals: shrink to 1,200 px on the long edge.
    folder = os.path.join(d.dir, "images-restricted")
    for name in sorted(os.listdir(folder)):
        if name.endswith(".jpg"):
            subprocess.run(["sips", "-Z", "1200", os.path.join(folder, name)], capture_output=True)


if __name__ == "__main__":
    run()
