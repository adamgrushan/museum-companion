#!/usr/bin/env python3
"""Gallery of Matica Srpska (Novi Sad): the collection pages on galerijamaticesrpske.rs.

Source: the museum's WordPress site. Every collection work has a page /kolekcija/<slug>/ listed in the
site's sitemap (artworks-sitemap.xml, ~450 pages; the artwork type isn't in the site's REST API). Each page
gives the title, author, year, material and technique, dimensions, the collection within the gallery's
holdings, the permanent-display section the work hangs in ("U stalnoj postavci") when it is on display, the
GMSU inventory number, and the photo (we take the 1,024 px rendition, or the full image when there is
none). robots.txt allows everything; one request a second.

Selection: every collection page with a photo (all fit under 3,000); works the page places in the permanent
display are marked onView and come first.

Rights: no open licence is stated (the site offers 720 px downloads for education and sells high-resolution
photos), so every work goes to restricted.json with the site's image in images-restricted/ for internal use
only (see common.py). Labels are Serbian (Latin script).

Usage: python3 tools/sources/maticasrpska.py
"""

import html
import re

from common import Downloader, creator_line, details_line
from sitepages import page, text

MUSEUM_ID = "he-gallery-of-matica-srpska"
SITE = "https://www.galerijamaticesrpske.rs"
SITEMAP = SITE + "/artworks-sitemap.xml"


def field(body, name):
    m = re.search(r'item-name">\s*%s\s*</span>\s*<span class="sad__additional-info-item-value">(.*?)</span>'
                  % re.escape(name), body, re.S)
    return text(m.group(1)) if m else None


def parse(url, body):
    m = re.search(r'<div class="sad__img-box">\s*<img([^>]+)>', body, re.S)
    if not m:
        return None
    tag = m.group(1)
    src = re.search(r'\ssrc="([^"]+)"', tag)
    sizes = re.findall(r'(https?://[^\s",]+)\s+(\d+)w', html.unescape(re.search(r'srcset="([^"]*)"', tag).group(1))) \
        if 'srcset="' in tag else []
    image = next((u for u, w in sizes if int(w) == 1024), None) or (html.unescape(src.group(1)) if src else None)
    if not image:
        return None
    title = text((re.search(r'<h2 class="sad__title[^"]*">(.*?)</h2>', body, re.S) or [None, ""])[1])
    artist, year = field(body, "Autor"), field(body, "Godina")
    display, number = field(body, "U stalnoj postavci"), field(body, "GMSU broj")
    return {
        "id": f"GMSU {number}" if number else "gms-" + url.rstrip("/").rsplit("/", 1)[1],
        "title": title or "Bez naziva",
        "artist": artist,
        "creatorInfo": creator_line(artist, year.rstrip(".") if year else None),
        "details": details_line(field(body, "Materijal i tehnika"), field(body, "Dimenzije"),
                                f"zbirka: {field(body, 'Zbirka u okviru fonda GMS')}" if field(body, "Zbirka u okviru fonda GMS") else None,
                                f"stalna postavka: {display}" if display else None),
        "url": url,
        "imageURL": image,
        "onView": True if display else None,
        "_downloadURL": image,
    }


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    urls = sorted(set(re.findall(r"<loc>\s*(https?://www\.galerijamaticesrpske\.rs/kolekcija/[^<\s]+)\s*</loc>",
                                 page(d, SITEMAP, "artworks-sitemap"))))
    print(f"{MUSEUM_ID}: {len(urls)} collection pages", flush=True)
    records = []
    for n, url in enumerate(urls, 1):
        url = url.replace("http://", "https://")
        try:
            record = parse(url, page(d, url, "work-" + url.rstrip("/").rsplit("/", 1)[1]))
        except Exception as error:
            print(f"  {url}: {error}", flush=True)
            continue
        if record:
            records.append(record)
        if n % 100 == 0:
            print(f"  pages {n}/{len(urls)}", flush=True)
    painting = ("ulje", "tempera", "akvarel", "platn", "dasci", "bronza", "gips", "mermer", "drvo")
    records.sort(key=lambda r: (0 if r.get("onView") else 1,
                                0 if any(w in (r.get("details") or "").lower() for w in painting) else 1))
    seen, restricted = set(), []
    for record in records:
        if record["id"] in seen:
            record["id"] += " (" + record["url"].rstrip("/").rsplit("/", 1)[1] + ")"
        seen.add(record["id"])
        restricted.append(record)
    d.finish([], restricted, {
        "source": "galerijamaticesrpske.rs collection pages (listed in the site's artworks-sitemap.xml)",
        "endpoint": SITEMAP,
        "selection": "every collection page with a photo; works the page places in the permanent display "
                     "('U stalnoj postavci') are onView and come first",
        "imageLicense": "no open licence stated: internal use only",
        "terms": SITE + "/lat/fototeka/",
    })


if __name__ == "__main__":
    run()
