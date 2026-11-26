#!/usr/bin/env python3
"""Aargauer Kunsthaus (Aarau): its online catalogue ("Katalog online") on aargauerkunsthaus.ch.

Source: the museum's WordPress site. Every catalogue work has a page /werk/<slug>/ listed in the site's
sitemap (wp-sitemap-posts-sammlung-1.xml, ~970 pages). Each page gives the artist, title and date, technique
and dimensions, credit line, a copyright line ("Copyright: gemeinfrei" for public-domain works), the
photo credit, the genre (Malerei, Plastik/Skulptur, Arbeit auf Papier, ...), often a German essay on the work,
and the photo (the site's 1,200 px rendition). robots.txt only disallows /wp-admin/; one request a second.

Selection: the site doesn't say what is on view: every catalogue work with a photo, paintings and sculpture
first (all fit under 3,000). The site shows no inventory numbers, so ids are "aargau-<slug>".

Rights: works marked "Copyright: gemeinfrei" (public domain) go to artworks.json; everything else to
restricted.json with the museum's web image in images-restricted/ for internal use only (see common.py).
The essays are German, so they go in writeupDutch ("the museum's language").

Usage: python3 tools/sources/aargau.py
"""

import html
import re

from common import Downloader, creator_line, details_line
from sitepages import page, meta, text

MUSEUM_ID = "aargau-house-of-art"
SITE = "https://aargauerkunsthaus.ch"
FIRST = ("malerei", "plastik-skulptur", "relief")
SECOND = ("arbeit-auf-papier", "collage-decollage", "druckgrafik")


def parse(slug, body):
    legend = re.search(r'<div class="sammlung_legend">(.*?)</div>\s*</div>', body, re.S)
    legend = legend.group(1) if legend else ""
    head, _, small = legend.partition('<div class="small_type">')
    italic = re.search(r"<i>(.*?)</i>", head, re.S)
    title = text(italic.group(1)) if italic else None
    artist = text(head.split("<i>", 1)[0]).rstrip(", ") if italic else None
    date = text(head.split("</i>", 1)[1]).strip(" ,") if italic else None
    small_lines = [l for l in (text(small) or "").split("\n") if l.strip()]
    copyright_line = next((l for l in small_lines if l.lower().startswith("copyright")), "")
    credit = [l for l in small_lines if not re.match(r"(copyright|fotocredit)", l, re.I)]
    image = re.search(r'class="sammlung_image".*?data-src="([^"]+)"', body, re.S)
    image = image.group(1) if image else meta(body, "og:image")
    essay = re.search(r'<div class="werkbeschrieb[^"]*"[^>]*>(.*?)</div> <!-- End Werkbeschrieb', body, re.S)
    if not essay:
        essay = re.search(r'<div class="werkbeschrieb[^"]*"[^>]*>(.*?)</div>', body, re.S)
    genres = re.findall(r"\?filter=gattung_([a-z0-9-]+)\"", body.split('class="related_sammlung"', 1)[0])
    if not title:
        title = (meta(body, "og:title") or "").replace("Aargauer Kunsthaus | ", "") or None
    return {
        "id": f"aargau-{slug}",
        "title": html.unescape(title or "Ohne Titel"),
        "artist": artist or None,
        "creatorInfo": creator_line(artist or None, date or None),
        "details": details_line(*credit),
        "url": f"{SITE}/werk/{slug}/",
        "imageURL": image,
        "writeupDutch": text(essay.group(1)) if essay else None,
        "_open": "gemeinfrei" in copyright_line.lower(),
        "_genre": genres[0] if genres else "",
    }


def rank(rec):
    return 0 if rec["_genre"] in FIRST else 1 if rec["_genre"] in SECOND else 2


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    sitemap = d.get(SITE + "/wp-sitemap-posts-sammlung-1.xml").decode("utf-8")
    slugs = list(dict.fromkeys(re.findall(r"<loc>https://aargauerkunsthaus\.ch/werk/([^/<]+)/</loc>", sitemap)))
    print(f"{MUSEUM_ID}: {len(slugs)} catalogue pages")
    records = []
    for n, slug in enumerate(slugs, 1):
        try:
            body = page(d, f"{SITE}/werk/{slug}/", "werk-" + slug)
        except Exception as error:
            print(f"  {slug}: {error}")
            continue
        rec = parse(slug, body)
        if rec["imageURL"]:
            records.append(rec)
        if n % 100 == 0:
            print(f"  {n}/{len(slugs)} pages")
    records.sort(key=rank)
    works, restricted = [], []
    for rec in records[:3000]:
        is_open = rec.pop("_open")
        rec.pop("_genre")
        if is_open:
            works.append((rec["imageURL"], rec))
        else:
            restricted.append({**rec, "_downloadURL": rec["imageURL"]})
    d.finish(works, restricted, {
        "source": "aargauerkunsthaus.ch online catalogue pages (/werk/<slug>/, from the site's sitemap)",
        "endpoint": SITE + "/wp-sitemap-posts-sammlung-1.xml",
        "selection": "every work in the online catalogue with a photo (the site doesn't say what is on view), "
                     "paintings and sculpture first",
        "imageLicense": "works marked 'Copyright: gemeinfrei' (public domain) in artworks.json; the rest restricted "
                        "(internal use only)",
        "terms": SITE + "/de/ausstellungen/katalog-online/",
    })


if __name__ == "__main__":
    run()
