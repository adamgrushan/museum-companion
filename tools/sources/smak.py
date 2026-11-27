#!/usr/bin/env python3
"""S.M.A.K. (Stedelijk Museum voor Actuele Kunst, Ghent): its collection pages on smak.be.

Source: the museum's Craft CMS site. The artworks sitemaps (https://smak.be/en/sitemaps-1-section-artworks-3-
sitemap-p1.xml ... p5, ~2,265 pages) list every artwork page /en/artworks/<slug>-<number>. Each page gives
the title, artist, a Dutch caption block (date, medium, dimensions, acquisition), the collection number and
the photo (served by the site's image CDN, amplify-cdn.glue.be, as an 800 px rendition; the CDN's robots.txt
allows everything). smak.be's robots.txt only disallows /cpresources/; one request a second.
(resolver.smak.be, the old collection link, has a broken TLS certificate; not used.)

Selection: the site doesn't say what is on view: every artwork with a photo, paintings and sculpture first
(all fit under 3,000).

Rights: contemporary art; the site says "All rights reserved", so every work goes to restricted.json with
the museum's web image in images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/smak.py
"""

import html
import re

from common import Downloader, creator_line, details_line
from sitepages import page, text

MUSEUM_ID = "stedelijk-museum-voor-actuele-kunst"
SITE = "https://smak.be"
SITEMAP = SITE + "/en/sitemaps-1-section-artworks-3-sitemap-p{}.xml"
PAINTING = ("olieverf", "acryl", "doek", "tempera", "verf op", "schilderij")
SCULPTURE = ("brons", "marmer", "hout", "staal", "sculptuur", "beeld", "installatie", "object", "keramiek")


def urls(d):
    found, n = [], 1
    while n < 50:
        try:
            body = page(d, SITEMAP.format(n), f"sitemap-{n:02d}")
        except Exception:
            break
        locs = re.findall(r"<loc>(https://smak\.be/en/artworks/[^<]+)</loc>", body)
        if not locs:
            break
        found += [u for u in locs if u not in found]
        n += 1
    return found


def with_units(line):
    """'h. 84 x b. 59 cm' -> 'h. 84 cm x b. 59 cm'. The app reads only numbers followed by a unit, the first two
    as height and width."""
    return re.sub(r"(?<![\d.,])(\d+(?:[.,]\d+)?)(?=\s*x\s*(?:[a-zø]+\.?\s*)?\d[^;]*?\b(cm|mm|m)\b)", r"\1 \2", line,
                  flags=re.I)


def parse(url, body):
    head = re.search(r'<h1 class="t-alpha[^"]*">(.*?)</h1>\s*<span class="h1[^"]*">(.*?)</span>', body, re.S)
    title = text(head.group(1)) if head else None
    artist = re.sub(r"\s+", " ", text(head.group(2)) or "").strip() or None if head else None
    image = re.search(r'<a href="(https://amplify-cdn\.glue\.be/[^"]+volumes%2Fcollection[^"]+)" target="_blank" class="cursor-zoom">', body)
    block = re.search(r'<div class="text-2xl md:text-5-5xl leading-very-tight">(.*?)</div>', body, re.S)
    lines = [l.strip() for l in (text(block.group(1)) or "").split("\n") if l.strip()] if block else []
    date = lines[0] if lines and re.search(r"\d{4}", lines[0]) and len(lines[0]) < 30 else None
    number = re.search(r"Collectionnumber :\s*([^<\n]+)", body)
    number = number.group(1).strip() if number else None
    return " ".join(lines).lower(), {
        "id": f"S.M.A.K. {number}" if number else "smak-" + url.rsplit("/", 1)[1],
        "title": title or "Zonder titel",
        "artist": artist,
        "creatorInfo": creator_line(artist, date),
        "details": details_line(*(with_units(l) for l in (lines[1:] if date else lines))),
        "url": url,
        "imageURL": html.unescape(image.group(1)) if image else None,
    }


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    pages = urls(d)
    print(f"{MUSEUM_ID}: {len(pages)} artwork pages")
    records = []
    for n, url in enumerate(pages, 1):
        try:
            body = page(d, url, "work-" + url.rsplit("/", 1)[1])
        except Exception as error:
            print(f"  {url}: {error}")
            continue
        caption, rec = parse(url, body)
        if rec["imageURL"]:
            records.append((0 if any(w in caption for w in PAINTING + SCULPTURE) else 1, rec))
        if n % 200 == 0:
            print(f"  {n}/{len(pages)} pages, {len(records)} with photos")
    records.sort(key=lambda p: p[0])
    restricted, seen = [], set()
    for _, rec in records[:3000]:
        if rec["id"] in seen:
            rec["id"] = f"{rec['id']} ({rec['url'].rsplit('/', 1)[1]})"
        seen.add(rec["id"])
        restricted.append({**{k: v for k, v in rec.items() if v}, "_downloadURL": rec["imageURL"]})
    d.finish([], restricted, {
        "source": "smak.be artwork pages (listed in the site's artworks sitemaps)",
        "endpoint": SITEMAP.format(1),
        "selection": "every artwork with a photo (the site doesn't say what is on view), paintings and sculpture first",
        "imageLicense": "all rights reserved (as the site says): internal use only",
        "terms": SITE + "/en/privacy",
    })


if __name__ == "__main__":
    run()
