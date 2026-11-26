#!/usr/bin/env python3
"""National Gallery for Foreign Art (Sofia): the foreign-art collection pages of the National Gallery of Bulgaria.

Source: the former National Gallery for Foreign Art is now the foreign-art collections of the National
Gallery (nationalgallery.bg, shown at Kvadrat 500). The site publishes no searchable catalogue; its
collection pages show selected works as a gallery: "European Art, 15th-20th Centuries"
(/collections/european-art/) and "Art from Asia, Africa and America" (/collections/asia-africa-america/),
~90 works. Each gallery item gives "Artist (life dates), country <br> Title, date", medium and dimensions,
and the photo (we take the 1,024 px rendition). The site's REST API needs a login, so we read the pages;
robots.txt only disallows /wp-admin/; one request a second.

Selection: every work on those two pages (the site doesn't say what is on view).

Rights: no open licence is stated, so every work goes to restricted.json with the site's image in
images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/ngbg.py
"""

import hashlib
import html
import re

from common import Downloader, creator_line, details_line
from sitepages import page, text

MUSEUM_ID = "national-gallery-for-foreign-art"
PAGES = ["https://nationalgallery.bg/collections/european-art/",
         "https://nationalgallery.bg/collections/asia-africa-america/"]


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    restricted = []
    for url in PAGES:
        body = page(d, url, url.rstrip("/").rsplit("/", 1)[1])
        items = []
        for chunk in body.split('<li class="gallery-item">')[1:]:
            chunk = chunk.split("</li>")[0]
            full = re.search(r'<a [^>]*href="([^"]+)"', chunk)
            image = re.search(r'<img [^>]*src="([^"]+)"', chunk)
            caption = re.search(r'<span class="title">(.*?)</span>', chunk, re.S)
            desc = re.search(r'<span class="desc">(.*?)</span>', chunk, re.S)
            if image and caption:
                items.append(((full or image).group(1), image.group(1), caption.group(1), desc.group(1) if desc else ""))
        print(f"{MUSEUM_ID}: {len(items)} works on {url}", flush=True)
        for full, image, caption, desc in items:
            parts = [text(p) for p in re.split(r"<br\s*/?>", caption) if text(p)]
            desc_lines = (text(desc) or "").split("\n")
            origin = None
            if len(parts) > 1 and "(" not in parts[0]:  # "Female Figure, <br> Bambara Tribe, Mali"
                who, what, origin = None, parts[0].rstrip(", "), parts[1]
            elif len(parts) > 1:
                who, what = parts[0], parts[1]
            elif re.search(r"\((?:act\.|b\.|ca\.|\?|\d)", parts[0]) and len(desc_lines) > 1:
                who, what = parts[0], desc_lines.pop(0)  # artist in the caption, title on the first desc line
            else:
                who, what = None, parts[0]
            desc = "\n".join(desc_lines)
            artist, country = who, origin
            if who and re.search(r"\),\s*[^()]+$", who):
                artist, country = who.rsplit("),", 1)
                artist, country = artist + ")", country.strip()
            m = re.match(r"(.*?),\s*((?:ca\.\s*|c\.\s*)?\d{3,4}(?:[\d\s–-]*)?s?)$", what or "")
            title, date = (m.group(1), m.group(2)) if m else (what, None)
            image = html.unescape(image)
            name = re.sub(r"\s*\([^)]*\)", "", artist or "").strip() or None
            restricted.append({
                "id": "ngbg-" + hashlib.sha1(html.unescape(full).encode()).hexdigest()[:10],
                "title": title or "Untitled",
                "artist": name,
                "creatorInfo": creator_line(artist, date),
                "details": details_line((text(desc) or "").replace("\n", ", "), country),
                "url": url,
                "imageURL": image,
                "_downloadURL": image,
            })
    d.finish([], restricted, {
        "source": "nationalgallery.bg collection pages for foreign art (European Art; Art from Asia, Africa and America)",
        "endpoint": " ".join(PAGES),
        "selection": "every work shown on the two foreign-art collection pages (selected works; the site doesn't say "
                     "what is on view)",
        "imageLicense": "no open licence stated: internal use only",
        "terms": "https://nationalgallery.bg/terms-of-use/",
    })


if __name__ == "__main__":
    run()
