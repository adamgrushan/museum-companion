#!/usr/bin/env python3
"""Museum of Modern and Contemporary Art Rijeka (MMSU, Muzej moderne i suvremene umjetnosti): the works shown on
its collection pages.

Source: mmsu.hr (WordPress). The museum's online catalogue (zbirka.mmsu.hr) doesn't answer, so this reads the
collection pages linked from https://mmsu.hr/zbirke/ (painting, sculpture, drawing, prints, photography and the
named artists' collections; posters and film/video are left out). Each page has a gallery of the collection's
works with a caption "Artist, Title, Year." and the full-size photo; we download WordPress's 1,024 px "large"
rendition (computed from the photo's size), or the original shrunk to 1,200 px when that rendition is missing.
robots.txt allows everything; one request a second.

Selection: the site doesn't say what is on view: the works the museum shows on its collection pages,
paintings and sculpture first.

Rights: modern and contemporary art; no licence is stated, so every work goes to restricted.json with the
museum's web image in images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/mmsu.py
"""

import hashlib
import html
import re

from common import Downloader, creator_line, details_line
from sitepages import page, text

MUSEUM_ID = "museum-of-modern-and-contemporary-art"
SITE = "https://mmsu.hr"
COLLECTIONS = [  # (slug, label), in priority order
    ("zbirka-slikarstva", "Zbirka slikarstva (painting)"),
    ("zbirka-skulptura", "Zbirka skulptura (sculpture)"),
    ("zbirka-crteza", "Zbirka crteža (drawing)"),
    ("zbirka-grafike", "Zbirka grafike (prints)"),
    ("zbirka-fotografije", "Zbirka fotografije (photography)"),
    ("zbirka-romolo-venucci", "Zbirka Romolo Venucci"),
    ("zbirka-slavko-grcko", "Zbirka Slavko Grčko"),
    ("zbirka-bozidar-rasica", "Zbirka Božidar Rašica"),
    ("zbirka-mirko-ilic", "Zbirka Mirko Ilić"),
]


class MMSUDownloader(Downloader):
    """Falls back to the original photo when WordPress's "large" rendition isn't there."""

    fallback = {}

    def image(self, url, object_number, folder="images"):
        path = super().image(url, object_number, folder)
        if path is None and url in self.fallback:
            path = super().image(self.fallback[url], object_number, folder)
        return path


def large(url, width, height):
    """WordPress's "large" rendition (fits 1,024 x 1,024) of an uploaded image, or None if the image is small."""
    if max(width, height) <= 1024:
        return None
    ratio = min(1024 / width, 1024 / height)
    w, h = int(round(width * ratio)), int(round(height * ratio))
    stem, ext = url.rsplit(".", 1)
    return f"{stem}-{w}x{h}.{ext}"


def run():
    d = MMSUDownloader(MUSEUM_ID, delay=1.0, workers=1)
    d.max_side = 1200
    restricted, seen = [], set()
    for slug, label in COLLECTIONS:
        body = page(d, f"{SITE}/zbirke/{slug}/", slug)
        items = re.findall(r'width="(\d+)"\s+height="(\d+)"\s+src="([^"]+)"\s+data-caption="[^"]*"[^>]*>\s*<a[^>]*>\s*'
                           r'<p class="bottom-gallery__title">(.*?)</p>', body, re.S)
        print(f"  {slug}: {len(items)} works")
        for width, height, full, caption in items:
            caption = re.sub(r"\s+", " ", html.unescape(text(caption) or "").replace("\x9e", "")).strip().rstrip(".")
            if not caption or full in seen:
                continue
            seen.add(full)
            parts = [p.strip() for p in caption.split(", ")]
            date = parts.pop() if len(parts) > 2 and re.search(r"\d{4}", parts[-1]) else None
            artist = parts.pop(0) if len(parts) > 1 else None
            title = ", ".join(parts) or "Bez naslova"
            url = large(full, int(width), int(height)) or full
            if url != full:
                d.fallback[url] = full
            restricted.append({
                "id": "mmsu-" + hashlib.sha1(full.encode()).hexdigest()[:10],
                "title": title,
                "artist": artist,
                "creatorInfo": creator_line(artist, date),
                "details": label,
                "url": f"{SITE}/zbirke/{slug}/",
                "imageURL": full,
                "_downloadURL": url,
            })
    print(f"{MUSEUM_ID}: {len(restricted)} works on the collection pages")
    d.finish([], restricted, {
        "source": "mmsu.hr collection pages (/zbirke/<collection>/ galleries); the online catalogue zbirka.mmsu.hr "
                  "doesn't answer",
        "endpoint": SITE + "/zbirke/",
        "selection": "the works the museum shows on its collection pages (the site doesn't say what is on view), "
                     "paintings and sculpture first",
        "imageLicense": "no licence stated: internal use only",
        "terms": SITE + "/",
    })


if __name__ == "__main__":
    run()
