#!/usr/bin/env python3
"""MOCAK, Museum of Contemporary Art in Kraków: its collection pages on mocak.pl.

Source: the museum's site. The collection's artists (https://mocak.pl/artysci-kolekcja) are listed through a
letter search that only answers form POSTs with a token, so instead we start from the first artist on that
page and follow each artist page's "Następny artysta" (next artist) link until it loops. Each artist page
/<artist> lists that artist's works in the collection with title, technique, dimensions, year and photo (the
"large" rendition on the site's CloudFront), linking each work's page /artist/<id>/<slug>, which adds a Polish
text on the work; we read those too. robots.txt allows everything; one request a second.

Selection: the site doesn't say what is on view: every collection work with a photo, paintings and sculpture
first, capped at 3,000. Ids are "mocak-<artist id>-<work slug>" (the site's work URLs).

Rights: contemporary art; the site says "Wszystkie prawa zastrzeżone" (all rights reserved), so every work
goes to restricted.json with the museum's web image in images-restricted/ for internal use only (see
common.py). The texts are Polish, so they go in writeupDutch ("the museum's language").

Usage: python3 tools/sources/mocak.py
"""

import html
import re

from common import Downloader, creator_line, details_line
from sitepages import page, text

MUSEUM_ID = "mocak-museum-of-contemporary-art-in-krakow"
SITE = "https://mocak.pl"
START = SITE + "/artysci-kolekcja"
PAINTING = ("olej", "akryl", "płótn", "malarstwo", "tempera", "gwasz")
SCULPTURE = ("rzeźba", "brąz", "drewno", "metal", "obiekt", "instalacja", "ceramika", "kamień", "stal")


def main_part(body):
    i = body.find('<main id="content">')
    return body[i:body.find("</main>", i)] if i >= 0 else ""


def artists(d):
    first = re.findall(r'<a class="full_name" href="/([^"#]+)"', page(d, START, "artists-start"))
    slugs, slug = [], first[0] if first else None
    while slug and slug not in slugs and len(slugs) < 5000:
        slugs.append(slug)
        body = page(d, f"{SITE}/{slug}", "artist-" + slug)
        nxt = re.search(r'<a class="next_page" href="/([^"#]+)"', body)
        slug = nxt.group(1) if nxt else None
    return slugs


def works(slug, body):
    main = main_part(body)
    name = re.search(r"<h1>(.*?)</h1>", main, re.S)
    artist = re.sub(r"\s+", " ", text(name.group(1)) or "").strip() if name else None
    born = re.search(r'class="cbox"><p[^>]*>\s*\((.*?)\)\s*</p>', main, re.S)
    out = []
    for block in main.split('<div class="item">')[1:]:
        link = re.search(r'<a href="/artist/(\d+)/([^"]+)"><img [^>]*src="([^"]+)"', block)
        if not link:
            continue
        title = re.search(r"<h3>(.*?)</h3>", block, re.S)
        fields = {k: text(v) for k, v in re.findall(r'<div class="(technique|measurement|year)">\s*<span>[^<]*</span>(.*?)</div>', block, re.S)}
        out.append({
            "id": f"mocak-{link.group(1)}-{link.group(2)}",
            "title": text(title.group(1)) if title else "Bez tytułu",
            "artist": artist,
            "creatorInfo": creator_line(f"{artist} ({text(born.group(1))})" if artist and born else artist, fields.get("year")),
            "details": details_line(fields.get("technique"), fields.get("measurement")),
            "url": f"{SITE}/artist/{link.group(1)}/{link.group(2)}",
            "imageURL": html.unescape(link.group(3)),
        })
    return out


def writeup(body):
    main = main_part(body)
    after = re.split(r'<div class="year">.*?</div>', main, 1, re.S)
    return text(after[1]) if len(after) > 1 else None


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    slugs = artists(d)
    print(f"{MUSEUM_ID}: {len(slugs)} artists")
    records = []
    for slug in slugs:
        for rec in works(slug, page(d, f"{SITE}/{slug}", "artist-" + slug)):
            low = (rec["details"] or "").lower()
            records.append((0 if any(w in low for w in PAINTING + SCULPTURE) else 1, rec))
    records.sort(key=lambda p: p[0])
    print(f"{MUSEUM_ID}: {len(records)} works with photos")
    restricted, seen = [], set()
    for n, (_, rec) in enumerate(records[:3000], 1):
        if rec["id"] in seen:
            continue
        seen.add(rec["id"])
        try:
            rec["writeupDutch"] = writeup(page(d, rec["url"], "work-" + rec["id"]))
        except Exception as error:
            print(f"  {rec['url']}: {error}")
        restricted.append({**{k: v for k, v in rec.items() if v}, "_downloadURL": rec["imageURL"]})
        if n % 200 == 0:
            print(f"  {n} work pages")
    d.finish([], restricted, {
        "source": "mocak.pl collection pages (artist pages followed by their 'next artist' links, and work pages)",
        "endpoint": START,
        "selection": "every collection work with a photo (the site doesn't say what is on view), paintings and "
                     "sculpture first, up to 3,000",
        "imageLicense": "all rights reserved (as the site says): internal use only",
        "terms": SITE + "/polityka-prywatnosci",
    })


if __name__ == "__main__":
    run()
