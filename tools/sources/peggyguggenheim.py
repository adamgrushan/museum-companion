#!/usr/bin/env python3
"""Peggy Guggenheim Collection (Venice): the collection pages on guggenheim-venice.it.

Source: the museum's ProcessWire site. The works list https://www.guggenheim-venice.it/en/art/works/ is
paged (/en/art/works/pageN, 24 works a page, ~26 pages, ~614 works) and each card says "On view" or
"Not on View". Each work page /en/art/works/<slug>/ gives the artist, title and date, medium, dimensions,
credit line, accession number, collection and type, an English text on most works, a copy-caption with
the artist's life dates, and the photo (renditions up to 1,024 px; we take that one). robots.txt allows
everything; we go at one request a second.

Selection: works the site marks "On view" (onView true), paintings and sculpture first.

Rights: no open licence is stated; many photos carry a "©" artist-rights line, and the rest are the
museum's photographs. Every work goes to restricted.json with the museum's web image in images-restricted/
for internal use only (see common.py). (Works by artists who died before 1956 are public domain as works;
the photos' status under EU art. 14 isn't stated by the site.)

Usage: python3 tools/sources/peggyguggenheim.py [--all]   (--all: also works not on view)
"""

import html
import re
import sys

from common import Downloader, creator_line, details_line
from sitepages import page, text

MUSEUM_ID = "peggy-guggenheim-collection"
SITE = "https://www.guggenheim-venice.it"
LIST = SITE + "/en/art/works/"
FIRST = ("painting", "sculpture")


def listing(d):
    cards, n = {}, 1
    while True:
        url = LIST if n == 1 else f"{LIST}page{n}"
        body = page(d, url, f"list-{n:03d}")
        found = 0
        for block in re.split(r'<article class="ArtworkPreview', body)[1:]:
            slug = re.search(r'href="/en/art/works/([^"/]+)/"', block)
            status = re.search(r'ArtworkPreview-status">(.*?)</p>', block, re.S)
            if slug:
                found += 1
                on_view = bool(status) and re.sub(r"<[^>]+>|\s+", " ", status.group(1)).strip().lower() == "on view"
                cards.setdefault(slug.group(1), on_view)
        last = re.findall(r"href='/en/art/works/page(\d+)'", body)
        if not found or not last or n >= max(int(x) for x in last):
            return cards
        n += 1


def cell(body, label):
    m = re.search(r"<td>%s</td>\s*<td>(.*?)</td>" % re.escape(label), body, re.S)
    return text(m.group(1)) if m else None


def parse(slug, body):
    heading = re.search(r'class="Artwork-heading.*?</div>', body, re.S)
    head = heading.group(0) if heading else ""
    artist = re.search(r'class="Artwork-artist">(.*?)</p>', head, re.S)
    title = re.search(r'class="Artwork-title">(.*?)</h1>', head, re.S)
    date = re.search(r'class="Artwork-date">(.*?)</p>', head, re.S)
    artist, title, date = (text(m.group(1)) if m else None for m in (artist, title, date))
    bgset = re.search(r'class="Artwork-image[^"]*"[^>]*data-bgset="([^"]+)"', body)
    image = None
    if bgset:
        options = [o.strip().split(" ")[0] for o in html.unescape(bgset.group(1)).split(",") if o.strip()]
        image = next((o for o in options if ".1024x0." in o), None) or (options[-1] if options else None)
    if not image:
        ns = re.search(r'<figure class="Artwork-figure.*?<noscript><img src="([^"]+)"', body, re.S)
        image = html.unescape(ns.group(1)) if ns else None
    caption = re.search(r'data-clipboard-content[^>]*>(.*?)</div>', body, re.S)
    first = (text(caption.group(1)) or "").split("\n")[0].strip() if caption else ""
    life = first if artist and first.startswith(artist) and "(" in first else artist
    desc = re.search(r'class="Artwork-description[^"]*">(.*?)</div>', body, re.S)
    rights = re.search(r"<figcaption>(.*?)<a ", body, re.S)
    kind = cell(body, "Type")
    number = cell(body, "Accession")
    return kind, {
        "id": number or f"pgc-{slug}",
        "title": title or "Untitled",
        "artist": artist,
        "creatorInfo": creator_line(life, date),
        "details": details_line(cell(body, "Medium"), cell(body, "Dimensions"), kind, cell(body, "Credit line"),
                                text(rights.group(1)) if rights else None),
        "url": f"{LIST}{slug}/",
        "imageURL": SITE + image if image and image.startswith("/") else image,
        "writeup": text(desc.group(1)) if desc else None,
    }


def run():
    everything = "--all" in sys.argv
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    cards = listing(d)
    wanted = [s for s, on in cards.items() if on or everything]
    print(f"{MUSEUM_ID}: {len(cards)} works listed, {sum(cards.values())} on view")
    records = []
    for n, slug in enumerate(wanted, 1):
        try:
            body = page(d, f"{LIST}{slug}/", "work-" + slug)
        except Exception as error:
            print(f"  {slug}: {error}")
            continue
        kind, rec = parse(slug, body)
        if not rec["imageURL"]:
            continue
        rec["onView"] = cards[slug]
        records.append((0 if (kind or "").lower() in FIRST else 1, rec))
        if n % 100 == 0:
            print(f"  {n}/{len(wanted)} pages")
    records.sort(key=lambda p: p[0])
    restricted, seen = [], set()
    for _, rec in records[:3000]:
        if rec["id"] in seen:
            rec["id"] = f"{rec['id']} ({rec['url'].rstrip('/').rsplit('/', 1)[1]})"
        seen.add(rec["id"])
        restricted.append({**rec, "_downloadURL": rec["imageURL"]})
    d.finish([], restricted, {
        "source": "guggenheim-venice.it collection pages (/en/art/works/ list and work pages)",
        "endpoint": LIST,
        "selection": ("every work in the online collection with a photo" if everything else
                      "works the site marks 'On view'") + ", paintings and sculpture first",
        "imageLicense": "no open licence stated (many photos carry an artist-rights '©' line): internal use only",
        "terms": SITE + "/en/terms-and-conditions/",
    })


if __name__ == "__main__":
    run()
