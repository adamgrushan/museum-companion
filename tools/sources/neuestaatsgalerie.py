#!/usr/bin/env python3
"""Neue Staatsgalerie (Stuttgart): works on display from the modern and contemporary collections.

Source: the Staatsgalerie Stuttgart's digital collection on www.staatsgalerie.de (Drupal; records and images
come from the BSZ "digitaler Katalog"). The collection search /de/search/collection takes facet filters as
query parameters, 12 results a page (?start=N): we filter on location "ausgestellt" (on display) and, one at
a time, on the collection areas shown in the Neue Staatsgalerie (the Stirling building, which holds the
20th- and 21st-century collections): "Kunst 1900-1980", "Zeitgenössische Kunst" and "Zeitbasierte Kunst"
(~110 works; the Alte Staatsgalerie shows the older collections). Each work page /de/sammlung-digital/<slug>
gives the title, inventory number, medium, artist with life dates, date, technique, material, dimensions,
copyright note, rights status of the image (e.g. "Public Domain Mark 1.0") and often a German description.
Images: the search results' catalogue image (expo.bsz-bw.de/sgs/digitaler-katalog/image?id=...&width=960;
that host has no robots.txt). robots.txt disallows only the root /search/ paths and admin pages; one request
a second.

Selection: works the site lists as on display ("ausgestellt") in those three collection areas, onView true.

Rights: a work whose image carries the Public Domain Mark or a CC0 / CC BY licence goes to artworks.json;
everything else to restricted.json with the catalogue image in images-restricted/ for internal use only (see
common.py). Descriptions are German, so they go in writeupDutch ("the museum's language").

Usage: python3 tools/sources/neuestaatsgalerie.py
"""

import html
import re
import urllib.parse

from common import Downloader, creator_line, details_line
from sitepages import page, text

MUSEUM_ID = "neue-staatsgalerie"
SITE = "https://www.staatsgalerie.de"
AREAS = ["Kunst 1900-1980", "Zeitgenössische Kunst", "Zeitbasierte Kunst"]
OPEN = ("public domain mark", "cc0", "creativecommons.org/publicdomain", "cc by 4.0", "creativecommons.org/licenses/by/")


def search(d, area):
    found, start = {}, 0
    while True:
        query = urllib.parse.urlencode([("filter[location][0]", "ausgestellt"), ("filter[collection_area][0]", area)]
                                       + ([("start", start)] if start else []))
        body = html.unescape(page(d, f"{SITE}/de/search/collection?{query}", f"search-{area}-{start:04d}"))
        if start == 0:
            m = re.search(r"([\d.]+)\s*(?:Ergebnisse|Treffer)", body)
            print(f"  {area}: {m.group(1) if m else '?'} on display", flush=True)
        items = re.findall(r'<a href="(/de/sammlung-digital/[^"?]+)" class="search-teaser__wrapper-link.*?</a>', body, re.S)
        new = 0
        for href in items:
            block = body[body.find(f'<a href="{href}" class="search-teaser'):]
            block = block[:block.find("</a>")]
            img = re.search(r'src="(https://expo\.bsz-bw\.de/[^"]+)"', block)
            if href not in found:
                found[href] = img.group(1) if img else None
                new += 1
        if not new or f"start={start + 12}" not in body:
            break
        start += 12
    return found


def value(body, label):
    m = re.search(r'metadata-item-label[^>]*>\s*%s\s*</span>\s*<span class="object-content__metadata-item-value">(.*?)</span>\s*</div>'
                  % re.escape(label), body, re.S)
    if not m:
        return None
    items = re.findall(r'<li class="list__item">(.*?)</li>', m.group(1), re.S)
    return ", ".join(t for t in (text(i) for i in items) if t) if items else text(m.group(1))


def parse(url, body, image):
    body = html.unescape(body)
    title = value(body, "Titel")
    person = re.search(r'<div class="person-information">(.*?)</div></li>', body, re.S)
    artist, life = None, None
    if person:
        artist = text((re.search(r'person-information__title[^>]*>(.*?)</span>', person.group(1), re.S) or [None, ""])[1])
        born = re.search(r'person-information__birth.*?<time datetime="(\d{4})', person.group(1), re.S)
        died = re.search(r'person-information__death.*?<time datetime="(\d{4})', person.group(1), re.S)
        if born or died:
            life = f"{born.group(1) if born else ''}–{died.group(1) if died else ''}"
    rights = text((re.search(r'field--name-field-legal-status.*?</a></div>', body, re.S) or [""])[0]) or ""
    rights_link = (re.search(r'field--name-field-legal-status.*?<a href="([^"]+)"', body, re.S) or [None, ""])[1]
    description = re.search(r'Beschreibung</[^>]+>(.*?)(?:Mehr lesen|Metadaten)', body, re.S)
    number = value(body, "Inventarnummer")
    size = value(body, "Maße")
    if size:
        size = re.sub(r"Typ,?\s*", "", size.replace("\n", " "))
    return {
        "id": f"Inv. {number}" if number else "sgs-" + url.rsplit("/", 1)[1],
        "title": title or "Ohne Titel",
        "artist": artist,
        "creatorInfo": creator_line(f"{artist} ({life})" if artist and life else artist, value(body, "Datierung")),
        "details": details_line(value(body, "Technik"), value(body, "Material"), value(body, "Medium"),
                                value(body, "Sammlungsbereich"), value(body, "Hinweis")),
        "url": url,
        "imageURL": image,
        "onView": True,
        "writeupDutch": text(description.group(1)) if description else None,
        "_open": any(w in (rights + " " + rights_link).lower() for w in OPEN),
        "_rights": rights,
    }


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    found = {}
    for area in AREAS:
        for href, image in search(d, area).items():
            found.setdefault(href, image)
    print(f"{MUSEUM_ID}: {len(found)} works on display in {', '.join(AREAS)}", flush=True)
    works, restricted = [], []
    for href, image in found.items():
        if not image:
            continue
        url = SITE + href
        try:
            record = parse(url, page(d, url, "work-" + href.rsplit("/", 1)[1]), image)
        except Exception as error:
            print(f"  {href}: {error}", flush=True)
            continue
        is_open = record.pop("_open")
        record.pop("_rights")
        if is_open:
            works.append((image, record))
        else:
            restricted.append({**record, "_downloadURL": image})
    d.finish(works, restricted, {
        "source": "Staatsgalerie Stuttgart digital collection (www.staatsgalerie.de/de/sammlung-digital), "
                  "search filtered to works on display; images from expo.bsz-bw.de",
        "endpoint": SITE + "/de/search/collection",
        "selection": "works the site lists as on display ('ausgestellt') in the collection areas shown in the Neue "
                     "Staatsgalerie building: " + ", ".join(AREAS) + "; onView true",
        "imageLicense": "Public Domain Mark / CC licences per work in artworks.json; the rest restricted (internal use only)",
        "terms": SITE + "/de/impressum",
    })


if __name__ == "__main__":
    run()
