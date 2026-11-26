#!/usr/bin/env python3
"""Toyota Municipal Museum of Art (豊田市美術館): the collection works on its website.

Source: www.museum.toyota.aichi.jp (WordPress; robots.txt only disallows /wp-admin/). The collection list
"search by artist" (/collection/?category=1&ja=<kana row>) links every artist page /collection/<slug>; an artist
page lists that artist's works in the collection, each with title, date, medium and size, often an audio-guide
text, and a photo (~500 px; works whose image isn't cleared show "not_available.jpg" and are left out). One
request a second.

Selection: the site's "works on display" filter (category=5) lists nothing as plain HTML, so display status can't
be told: every collection work with a photo, at most 3,000.

Rights: "© Toyota municipal museum of art, all rights reserved", so every work goes to restricted.json with the
museum's web image in images-restricted/ for internal use only (see common.py). Texts are Japanese, so they go in
writeupDutch ("the museum's language").

Usage: python3 tools/sources/toyota.py
"""

import html
import re

from common import Downloader, creator_line, details_line
from sitepages import page, text

MUSEUM_ID = "toyota-municipal-museum-of-art"
SITE = "https://www.museum.toyota.aichi.jp"
KANA = "あかさたなはまやらわ"


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    slugs = []
    for i, kana in enumerate(KANA):
        body = page(d, f"{SITE}/collection/?category=1&ja={kana}", f"list-{i:02d}")
        for slug in re.findall(r'<a href="/collection/([a-z0-9-]+)/?">\s*<div class="inner-texts', body):
            if slug not in slugs:
                slugs.append(slug)
    print(f"{MUSEUM_ID}: {len(slugs)} artist pages", flush=True)
    restricted, seen = [], set()
    for slug in slugs:
        try:
            body = page(d, f"{SITE}/collection/{slug}", "artist-" + slug)
        except Exception as error:
            print(f"  {slug}: {error}")
            continue
        name = re.search(r'<div class="inner-texts mb30 author-name">\s*<h2[^>]*>(.*?)<span', body, re.S)
        life = re.search(r'author-name">.*?<p>\[(.*?)\]</p>', body, re.S)
        artist = text(name.group(1)) if name else None
        life = re.sub(r"\s+", "", life.group(1)) if life else None
        for wid, block in re.findall(r'<div class="large-16 small-12 cell border_lb " id="(\d+)">(.*?)<div class="large-12 small-12 mb50">', body, re.S):
            img = re.search(r'<img[^>]+src="([^"]+/wp-content/uploads/[^"]+)"', block)
            if not img or "not_available" in img.group(1) or wid in seen:
                continue
            seen.add(wid)
            title = re.search(r'<p class="inner-title-medium[^"]*">(.*?)<span[^>]*>\s*\[(.*?)\]\s*</span>', block, re.S)
            spec = re.search(r'<ul class="light font-s">(.*?)</ul>', block, re.S)
            note = re.search(r'<p class="audio_text[^"]*"><span>(.*?)</span>', block, re.S)
            spec_lines = [l for l in (text(spec.group(1)) or "").split("\n") if l.strip()] if spec else []
            url = html.unescape(img.group(1))
            restricted.append({
                "id": f"toyota-{wid}",
                "title": text(re.sub(r"<([^a-zA-Z/!][^>]*)>", r"《\1》", title.group(1))) if title else "無題",
                "artist": artist,
                "creatorInfo": creator_line(f"{artist} ({life})" if artist and life else artist,
                                            text(title.group(2)) if title else None),
                "details": details_line(*spec_lines),
                "url": f"{SITE}/collection/{slug}#{wid}",
                "imageURL": url,
                "writeupDutch": re.sub(r"\s+", " ", text(note.group(1)) or "") or None if note else None,
                "_downloadURL": url,
            })
    print(f"{MUSEUM_ID}: {len(restricted)} works with photos")
    d.finish([], restricted[:3000], {
        "source": "museum.toyota.aichi.jp collection pages (artist index and artist pages)",
        "endpoint": SITE + "/collection/?category=1",
        "selection": "every collection work with a cleared photo (display status isn't available as plain HTML), at most 3,000",
        "imageLicense": "all rights reserved: internal use only",
        "terms": SITE + "/",
    })


if __name__ == "__main__":
    run()
