#!/usr/bin/env python3
"""MALBA, Museo de Arte Latinoamericano de Buenos Aires: its online collection (coleccion.malba.org.ar).

Source: the museum's CollectiveAccess (Pawtucket) catalogue, ~920 works. The works browse has an exhibition
facet; "En exhibición en Malba" (~195 works) is browsed 30 at a time (/Browse/works/facets/exhibicion_facet:...
then /Browse/works/key/<key>/view/image/.../s/<start>; robots.txt disallows /Browse/*/images/*, so we use the
"image" view, not "images"). Each work page /Detail/objects/<id> gives the title, date, artist (with birth place
and years), technique, dimensions, credit line, inventory number, a Spanish commentary on many works and the
photo (the catalogue's "xlarge" rendition). robots.txt allows these pages; one request a second.

Selection: works the catalogue marks "En exhibición en Malba" (onView true), paintings and sculpture first.
(Works shown at the separate Malba Puertos venue are left out.)

Rights: every page says "La obra reproducida está sujeta a Derechos de Propiedad Intelectual", so every work
goes to restricted.json with the museum's web image in images-restricted/ for internal use only (see
common.py). The commentaries are Spanish, so they go in writeupDutch ("the museum's language").

Usage: python3 tools/sources/malba.py
"""

import html
import re

from common import Downloader, creator_line, details_line
from sitepages import page, text

MUSEUM_ID = "museum-of-latin-american-art-of-buenos-aires"
SITE = "https://coleccion.malba.org.ar"
ON_VIEW = "/Browse/works/facets/exhibicion_facet%3A14%7C15%7C16%7C17%7C19%7C162%7C163%7C782/view/image"
PAINTING = ("óleo", "acrílico", "tempera", "témpera", "lienzo", "tela", "pintura", "esmalte")
SCULPTURE = ("bronce", "mármol", "madera", "escultura", "hierro", "acero", "objeto", "instalación")


def listing(d):
    first = page(d, SITE + ON_VIEW, "onview-000")
    ids = re.findall(r'href="/Detail/objects/(\d+)"', first)
    key = re.search(r"/Browse/works/key/([0-9a-f]+)/view/", first)
    total = re.search(r"startFrom < (\d+)", first)
    total = int(total.group(1)) if total else len(set(ids))
    start = 30
    while key and start < total:
        url = (f"{SITE}/Browse/works/key/{key.group(1)}/view/image/sort/Authors/direction/asc/_advanced/0/"
               f"dontSetFind/1/s/{start}")
        ids += re.findall(r'href="/Detail/objects/(\d+)"', page(d, url, f"onview-{start:03d}"))
        start += 30
    seen = []
    for i in ids:
        if i not in seen:
            seen.append(i)
    return seen, total


def item(body, label):
    m = re.search(r'item_label[^>]*>\s*%s\s*</div>\s*<div class="item_value">(.*?)</div>' % re.escape(label), body, re.S)
    return text(m.group(1).replace("</~root~>", "")) if m else None


def parse(oid, body):
    title = re.search(r'class="main_title[^"]*">(.*?)</p>', body, re.S)
    date = re.search(r'class="main_date[^"]*">(.*?)</p>', body, re.S)
    authors = re.search(r'class="main_author[^"]*">(.*?)</p>', body, re.S)
    artist = ", ".join(text(a) for a in re.findall(r"<a [^>]*>(.*?)</a>", authors.group(1), re.S)) if authors else None
    tag = re.search(r'class="tag_button">(.*?)</span>', body)
    artist_block = re.search(r"Artista\s*</span>.*?<div class=\"content_stack\">(.*?)</div>\s*</div>\s*</div>", body, re.S)
    born = None
    if artist_block:
        values = [text(v.replace("</~root~>", "")) for v in re.findall(r'class="item_value"><span>(.*?)</span>', artist_block.group(1), re.S)]
        born = values[1] if len(values) > 1 and re.search(r"\d{4}", values[1] or "") else None
    comment = re.search(r'Comentario sobre la obra\s*</span>.*?<div class="item_value">(.*?)</div>\s*</div>\s*</div>', body, re.S)
    image = re.search(r'src="(https://coleccion\.malba\.org\.ar/media/[^"]+_xlarge\.jpg)"', body) or \
        re.search(r'src="(https://coleccion\.malba\.org\.ar/media/[^"]+_large\.jpg)"', body)
    technique = item(body, "Técnica")
    number = item(body, "N° de inventario")
    return technique, {
        "id": number or f"malba-{oid}",
        "title": re.sub(r"\s*\n\s*", " ", item(body, "Título") or (text(title.group(1)) if title else None) or "Sin título"),
        "artist": artist,
        "creatorInfo": creator_line(f"{artist} ({born})" if artist and born else artist,
                                    item(body, "Año") or (text(date.group(1)) if date else None)),
        "details": details_line(technique, item(body, "Medidas"), item(body, "Línea de crédito")),
        "url": f"{SITE}/Detail/objects/{oid}",
        "imageURL": html.unescape(image.group(1)) if image else None,
        "onView": bool(tag) and text(tag.group(1)).startswith("En exhibición en Malba") and "Puertos" not in text(tag.group(1)),
        "writeupDutch": text(comment.group(1)) if comment else None,
    }


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    ids, total = listing(d)
    print(f"{MUSEUM_ID}: {len(ids)} of {total} works on view at Malba")
    records = []
    for oid in ids:
        try:
            body = page(d, f"{SITE}/Detail/objects/{oid}", f"object-{oid}")
        except Exception as error:
            print(f"  {oid}: {error}")
            continue
        technique, rec = parse(oid, body)
        if not rec["imageURL"]:
            continue
        rec["onView"] = True  # listed under the "En exhibición en Malba" facet
        low = (technique or "").lower()
        records.append((0 if any(w in low for w in PAINTING + SCULPTURE) else 1, rec))
    records.sort(key=lambda p: p[0])
    restricted, seen = [], set()
    for _, rec in records[:3000]:
        if rec["id"] in seen:
            rec["id"] = f"{rec['id']} ({rec['url'].rsplit('/', 1)[1]})"
        seen.add(rec["id"])
        restricted.append({**rec, "_downloadURL": rec["imageURL"]})
    d.finish([], restricted, {
        "source": "coleccion.malba.org.ar (CollectiveAccess/Pawtucket: works browse, exhibition facet, object pages)",
        "endpoint": SITE + ON_VIEW,
        "selection": "works the catalogue marks 'En exhibición en Malba', paintings and sculpture first",
        "imageLicense": "'sujeta a Derechos de Propiedad Intelectual' (as each page says): internal use only",
        "terms": "https://malba.org.ar/aviso-legal/",
    })


if __name__ == "__main__":
    run()
