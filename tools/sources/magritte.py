#!/usr/bin/env python3
"""Magritte Museum (Brussels): René Magritte's works in the online catalogue of the Royal Museums of Fine Arts
of Belgium (fine-arts-museum.be), which runs the Magritte Museum.

Source: the RMFAB site's catalogue (French version; the English one has no catalogue). The artist page
https://fine-arts-museum.be/fr/la-collection/artist/magritte-rene lists his works, ~20 a page (?page=N), each
linking /fr/la-collection/<slug>. Each work page gives the title, date, inventory number, technique, signature,
dimensions, provenance, the © line, the photo credit and the photo (the catalogue's "-l" rendition). There is
no robots.txt (404); one request a second.

Selection: every Magritte work in the RMFAB online catalogue with a photo, paintings first. The site doesn't say
which are on view; the Magritte Museum shows the RMFAB's Magritte collection, so these are its works. (Other
RMFAB works are covered by the royal-museums-of-fine-arts-of-belgium download.)

Rights: Magritte (d. 1967) is in copyright ("© Ch. Herscovici ... c/o SABAM Belgium"), so every work goes to
restricted.json with the museum's web image in images-restricted/ for internal use only (see common.py).
The texts are French and stay in details.

Usage: python3 tools/sources/magritte.py
"""

import html
import re

from common import Downloader, creator_line, details_line
from sitepages import page, text

MUSEUM_ID = "magritte-museum"
SITE = "https://fine-arts-museum.be"
ARTIST = SITE + "/fr/la-collection/artist/magritte-rene"
PAINTING = ("huile", "gouache", "toile", "peinture", "tempera")


def listing(d):
    slugs, n = [], 1
    while n < 100:
        body = page(d, ARTIST if n == 1 else f"{ARTIST}?page={n}", f"list-{n:03d}")
        new = [s for s in re.findall(r'href="/fr/la-collection/([^"/?]+)\?artist=magritte-rene(?:&amp;page=\d+)?"', body) if s not in slugs]
        if not new:
            return slugs
        slugs += list(dict.fromkeys(new))
        n += 1
    return slugs


def parse(slug, body):
    head = re.search(r'<span class="author">(.*?)</span>(.*?)</h2>\s*<p class="inv">(.*?)</p>', body, re.S)
    artist = text(head.group(1)) if head else None
    title = text(head.group(2)).strip('"') if head else None
    inv = text(head.group(3)) if head else ""
    parts = [x.strip() for x in (inv or "").split("—")]
    number = next((re.sub(r"^Inv\.\s*", "", x) for x in parts if x.startswith("Inv")), None)
    date = next((x for x in parts if x and not x.startswith("Inv")), "")
    image = re.search(r'<div class="artwork">\s*<div class="image"><img src="([^"]+)"', body)
    credit = re.search(r'<p class="copyright">(.*?)</p>', body, re.S)
    desc = re.search(r'<div class="artwork-description">.*?<ul[^>]*>(.*?)</ul>', body, re.S)
    lines = [text(li) for li in re.findall(r"<li>(.*?)</li>", desc.group(1), re.S)] if desc else []
    life = re.search(r'<div class="artists">.*?<span class="muted">(.*?)</span>', body, re.S)
    return (lines[0] if lines else ""), {
        "id": f"Inv. {number}" if number else f"rmfab-{slug}",
        "title": title or "Sans titre",
        "artist": artist,
        "creatorInfo": creator_line(f"{artist} ({text(life.group(1))})" if artist and life else artist, date.strip() or None),
        "details": details_line(*lines, f"Photo : {text(credit.group(1))}" if credit else None),
        "url": f"{SITE}/fr/la-collection/{slug}",
        "imageURL": SITE + html.unescape(image.group(1)) if image else None,
    }


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    slugs = listing(d)
    print(f"{MUSEUM_ID}: {len(slugs)} Magritte works in the RMFAB catalogue")
    records = []
    for slug in slugs:
        try:
            body = page(d, f"{SITE}/fr/la-collection/{slug}", "work-" + slug)
        except Exception as error:
            print(f"  {slug}: {error}")
            continue
        technique, rec = parse(slug, body)
        if rec["imageURL"]:
            records.append((0 if any(w in technique.lower() for w in PAINTING) else 1, rec))
    records.sort(key=lambda p: p[0])
    restricted, seen = [], set()
    for _, rec in records:
        if rec["id"] in seen:
            rec["id"] = f"{rec['id']} ({rec['url'].rsplit('/', 1)[1]})"
        seen.add(rec["id"])
        restricted.append({**rec, "_downloadURL": rec["imageURL"]})
    d.finish([], restricted, {
        "source": "fine-arts-museum.be online catalogue (RMFAB), René Magritte's artist page and work pages",
        "endpoint": ARTIST,
        "selection": "every René Magritte work in the RMFAB online catalogue with a photo (the site doesn't say "
                     "which are on view in the Magritte Museum), paintings first",
        "imageLicense": "© Ch. Herscovici / SABAM (as each page says): internal use only",
        "terms": SITE + "/fr/la-recherche/le-musee-numerique",
    })


if __name__ == "__main__":
    run()
