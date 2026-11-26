#!/usr/bin/env python3
"""Museum für Kunst und Gewerbe Hamburg (MK&G): its online collection (www.mkg-hamburg.de/sammlung/online).

Source: the museum's Drupal site. The collection search https://www.mkg-hamburg.de/sammlung/online takes
filters in the URL (filter[object][0]=Mit Bild for objects with a photo, filter[collection][0]=<collection>),
a sort (chronologically_collection_asc, for stable paging) and start=<offset>, 24 objects a page, linking each
object page /sammlung/objekt/<slug>/<inventory number>/<id>. Each object page gives the maker, title, date,
a German text, object type, collection, inventory number, maker details, material, technique, dimensions,
marks, the image licence ("Public Domain", CC licences, or rights reserved) and the photo (the lightbox
rendition, ~1,000 px). robots.txt disallows /search/ and admin paths, not these; one request a second.

Selection: MK&G publishes no display status. Of its ~26,000 objects with photos (half of them photographs),
we take every object with a photo in the collections shown in its permanent galleries: design, musical
instruments, SWANA, fashion and textiles, European decorative arts and sculpture, and antiquities (about
3,560 objects in November 2026).

Rights: objects whose photo is marked "Public Domain" (or CC0 / CC BY / CC BY-SA) go to artworks.json with the
licence in details; the rest go to restricted.json with the museum's web image in images-restricted/ for
internal use only (see common.py). The texts are German, so they go in writeupDutch ("the museum's language").

Usage: python3 tools/sources/mkg.py
"""

import html
import re
import urllib.parse

from common import Downloader, creator_line, details_line
from sitepages import page, text

MUSEUM_ID = "museum-of-art-and-crafts-hamburg"
SITE = "https://www.mkg-hamburg.de"
SEARCH = SITE + "/sammlung/online"
COLLECTIONS = ("Kunstgewerbe und Design", "Musikinstrumente", "SWANA (Südwestasien Nordafrika)", "Mode und Textil",
               "Europäisches Kunsthandwerk und Skulptur", "Antike")
OPEN = ("public domain", "cc0", "cc by")


def search_url(collection, start):
    query = [("filter[object][0]", "Mit Bild"), ("filter[collection][0]", collection),
             ("sort", "chronologically_collection_asc"), ("start", str(start))]
    return SEARCH + "?" + urllib.parse.urlencode(query, quote_via=urllib.parse.quote)


def listing(d):
    found = []
    for collection in COLLECTIONS:
        start, total = 0, None
        while True:
            body = page(d, search_url(collection, start), f"search-{re.sub(r'[^A-Za-z]+', '', collection)[:20]}-{start:05d}")
            if total is None:
                m = re.search(r"([\d.]+) Ergebnisse", body)
                total = int(m.group(1).replace(".", "")) if m else 0
            links = [l for l in dict.fromkeys(re.findall(r'href="(/sammlung/objekt/[^"]+)"', body)) if l not in found]
            found += links
            start += 24
            if not links or start >= total:
                break
        print(f"  {collection}: {total} with photos; {len(found)} objects so far")
    return found


def fields(body):
    block = body.split("object-content__object-details", 1)[-1].split("object-content__", 1)[0]
    out = {}
    for item in block.split('<li class="list__item">')[1:]:
        label = re.search(r'<div class="field__label">(.*?)</div>', item, re.S)
        if not label:
            continue
        rest = item[label.end():]
        values = [text(v) for v in re.findall(r'<div class="field__item">(.*?)</div>', rest, re.S)]
        value = "; ".join(v.replace("\n", " ") for v in values if v) or text(rest)
        out.setdefault(text(label.group(1)), value)
    return out


def parse(path, body):
    creators = re.search(r'field--name-field-creators[^>]*>(.*?)</div>\s*</div>\s*</div>', body, re.S)
    makers = [text(m) for m in re.findall(r'<div class="field__item">(.*?)</div>', creators.group(1) + "</div>", re.S)] if creators else []
    makers = [" ".join(reversed(m.split(", "))) if m and m.count(", ") == 1 else m for m in makers]
    title = re.search(r'<h1 class="object-content__title[^>]*>(.*?)</h1>', body, re.S)
    dates = re.search(r'field--name-computed-creation-events[^>]*>(.*?)</ul>', body, re.S)
    date = "; ".join(re.sub(r"^Herstellung\s+", "", text(x) or "") for x in re.findall(r"<li[^>]*>(.*?)</li>", dates.group(1), re.S)) if dates else None
    desc = re.search(r'<div class="field field--name-field-description field--label-hidden">(.*?)</div>', body, re.S)
    image = re.search(r'<a href="(/sites/default/files/externals/[^"]+)" title="Open in lightbox"', body)
    licence = re.search(r'field--name-computed-licence-type[^>]*>\s*(?:<a [^>]*>)?(.*?)(?:</a>)?</div>', body, re.S)
    licence = text(licence.group(1)) if licence else None
    f = fields(body)
    number = (f.get("Inventarnummer") or "").split(";")[0].strip() or path.strip("/").split("/")[-2]
    artist = ", ".join(m for m in makers if m) or None
    return licence, {
        "id": number,
        "title": text(title.group(1)) if title else "Ohne Titel",
        "artist": artist,
        "creatorInfo": creator_line(artist, date),
        "details": details_line(f.get("Objektart"), f.get("Sammlung"), f.get("Material"), f.get("Technik"),
                                f.get("Maße"), f"Bild: {licence}" if licence else None),
        "url": SITE + path,
        "imageURL": SITE + html.unescape(image.group(1)) if image else None,
        "writeupDutch": text(desc.group(1)) if desc else None,
    }


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    d.max_side = 1200
    paths = listing(d)
    print(f"{MUSEUM_ID}: reading {len(paths)} object pages")
    works, restricted, seen = [], [], set()
    for n, path in enumerate(paths, 1):
        try:
            body = page(d, SITE + path, "object-" + path.strip("/").split("/")[-1])
        except Exception as error:
            print(f"  {path}: {error}")
            continue
        licence, rec = parse(path, body)
        if not rec["imageURL"]:
            continue
        if rec["id"] in seen:
            rec["id"] = f"{rec['id']} ({path.strip('/').split('/')[-1]})"
        seen.add(rec["id"])
        rec = {k: v for k, v in rec.items() if v}
        if licence and any(w in licence.lower() for w in OPEN) and "nc" not in re.split(r"[\s-]+", licence.lower()):
            works.append((rec["imageURL"], rec))
        else:
            restricted.append({**rec, "_downloadURL": rec["imageURL"]})
        if n % 200 == 0:
            print(f"  {n}/{len(paths)} object pages")
    d.finish(works, restricted, {
        "source": "mkg-hamburg.de Sammlung Online (search pages filtered by collection, and object pages)",
        "endpoint": SEARCH,
        "selection": "objects with a photo in the collections shown in the permanent galleries (design, musical "
                     "instruments, SWANA, fashion and textiles, European decorative arts and sculpture, antiquities), "
                     "all of them; MK&G publishes no display status",
        "imageLicense": "Public Domain / CC0 / CC BY(-SA) photos in artworks.json (licence in details); the rest "
                        "internal use only",
        "terms": SITE + "/nutzung",
    })


if __name__ == "__main__":
    run()
