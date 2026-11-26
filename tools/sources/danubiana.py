#!/usr/bin/env python3
"""Danubiana Meulensteen Art Museum (Bratislava): the collection pages on new.danubiana.sk.

Source: the museum's Drupal site. The collections page (/en/collections) lists every work in its online
collection (~130) with a link to its page /en/collections/<slug>; each page gives "Artist (country) -- Title,
year" as its heading, the collection it belongs to (e.g. "Holland Art"), medium and dimensions, and the photo
(the site's "front-collect" image style). robots.txt asks for "Crawl-delay: 10", so every request (pages and
images) is 10 s apart.

Selection: every work in the online collection with a photo (the site doesn't say what is on view).

Rights: modern and contemporary art, no licence stated, so every work goes to restricted.json with the site's
image in images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/danubiana.py
"""

import html
import re

from common import Downloader, creator_line, details_line
from sitepages import page, text

MUSEUM_ID = "danubiana-meulensteen-art-museum"
SITE = "https://new.danubiana.sk"


def parse(url, body):
    image = re.search(r'field-name-field-image.*?<img[^>]+src="([^"]+)"', body, re.S)
    if not image:
        return None
    heading = text((re.search(r"<h1>(.*?)</h1>", body, re.S) or [None, ""])[1]) or ""
    subtitles = [text(s) for s in re.findall(r'<span class="subtitle">(.*?)</span>', body, re.S)]
    who, _, what = heading.partition(" -- ")
    if not what:
        who, what = (subtitles[0] if subtitles else None), heading
    m = re.match(r"(.*),\s*((?:c\.\s*)?\d{4}(?:\s*[–-]\s*\d{2,4})?)$", what)
    title, date = (m.group(1), m.group(2)) if m else (what, None)
    artist = re.sub(r"\s*\([A-Z]{1,4}\)$", "", who or "").strip() or None
    medium = re.search(r'field-name-field-technika.*?<div class="field-item[^"]*">(.*?)</div>', body, re.S)
    collection = subtitles[1] if len(subtitles) > 1 else None
    image = html.unescape(image.group(1))
    return {
        "id": "danubiana-" + url.rstrip("/").rsplit("/", 1)[1],
        "title": title or "Untitled",
        "artist": artist,
        "creatorInfo": creator_line(who.strip() if who else None, date),
        "details": details_line(text(medium.group(1)) if medium else None, collection),
        "url": url,
        "imageURL": image,
        "_downloadURL": image,
    }


def run():
    d = Downloader(MUSEUM_ID, delay=10.0, workers=1)  # robots.txt: Crawl-delay 10
    listing = page(d, SITE + "/en/collections", "collections")
    slugs = sorted(set(re.findall(r'href="/en/collections/([^"/?#]+)"', listing)))
    print(f"{MUSEUM_ID}: {len(slugs)} works listed", flush=True)
    restricted = []
    for n, slug in enumerate(slugs, 1):
        url = f"{SITE}/en/collections/{slug}"
        try:
            record = parse(url, page(d, url, "work-" + slug))
        except Exception as error:
            print(f"  {slug}: {error}", flush=True)
            continue
        if record:
            restricted.append(record)
        if n % 25 == 0:
            print(f"  pages {n}/{len(slugs)}", flush=True)
    d.finish([], restricted, {
        "source": "new.danubiana.sk collection pages (/en/collections)",
        "endpoint": SITE + "/en/collections",
        "selection": "every work in the online collection with a photo (the site doesn't say what is on view)",
        "imageLicense": "no licence stated: internal use only",
        "terms": SITE,
    })


if __name__ == "__main__":
    run()
