#!/usr/bin/env python3
"""Royal Collections Gallery (Galería de las Colecciones Reales, Patrimonio Nacional, Madrid): its works of art.

Source: the gallery's website (a GNOSS semantic site whose pages are server-rendered with RDFa). The collection page
https://www.galeriadelascoleccionesreales.es/coleccion lists all the works it presents online (327), each linking
/obra-de-arte/<slug>/<uuid>; a work page gives title, author, date, type, classification, medium, dimensions,
inventory number, the curators' texts, and the photos on serviciosgcr...es (we take the 780 px "_780" rendition).
There is no robots.txt (the URL returns a page); one request a second.

Selection: the works the gallery presents in its online collection (the site doesn't mark them on view; the
gallery shows the royal collections in its permanent display), paintings and sculpture first.

Rights: Patrimonio Nacional states no open licence (conditions of use apply), so every work goes to
restricted.json with the gallery's web image in images-restricted/ for internal use only (see common.py). The
texts are Spanish, so they go in writeupDutch ("the museum's language").

Usage: python3 tools/sources/gcr.py
"""

import html
import re

from common import Downloader, creator_line, details_line
from sitepages import page, text

MUSEUM_ID = "royal-collections-gallery"
SITE = "https://www.galeriadelascoleccionesreales.es"
CIDOC = "http://www.cidoc-crm.org/cidoc-crm#"
FIRST = ("cuadro", "pintura", "escultura", "relieve", "busto", "estatua", "tapiz")


def props(body, name):
    """Values of one RDFa property for the page's main object (first occurrences, de-duplicated)."""
    vals = [text(v) for v in re.findall(r'property="[^"]*[#/]%s"[^>]*>(.*?)</(?:p|div|h1|span|a)>' % re.escape(name), body, re.S)]
    return list(dict.fromkeys(v for v in vals if v))


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    index = page(d, SITE + "/coleccion", "coleccion")
    links = list(dict.fromkeys(re.findall(r'href="https://www\.galeriadelascoleccionesreales\.es/(obra-de-arte/[^"/]+/[0-9a-f-]{36})"', index)))
    print(f"{MUSEUM_ID}: {len(links)} works in the online collection")
    records = []
    for link in links:
        try:
            body = page(d, f"{SITE}/{link}", link.replace("/", "-")[:150])
        except Exception as error:
            print(f"  {link}: {error}")
            continue
        main = body.split("<h1", 1)[-1]
        uuid = link.rsplit("/", 1)[1]
        img = re.search(r'data-src="(https://serviciosgcr\.galeriadelascoleccionesreales\.es/imagenes/Documentos/imgsem/[^"]+?)\.jpg"', main)
        if not img:
            continue
        url = img.group(1) + "_780.jpg"
        title = (props(main, "p131_E82_p102_has_title") or [None])[0]
        artist = (props(main, "p14_carried_out_by") or [None])[0]
        date = (props(main, "p82_at_some_time_within") or [None])[0]
        kind = props(main, "p2_has_type")
        classes = [c.rstrip(";") for c in props(main, "p137_exemplifies")]
        medium = props(main, "has_medium")
        dims = props(main, "p43_has_dimension")
        number = (props(main, "p48_has_preferred_identifier") or [None])[0]
        notes = main.split('id="no-contextmenu"', 1)[0]
        notes = [text(n) for n in re.findall(r'property="[^"]*p3_has_note"[^>]*>(.*?)</p>', notes, re.S)]
        rank = 0 if any(w in " ".join(kind + classes).lower() for w in FIRST) else 1
        records.append((rank, {
            "id": f"PN {number}" if number else f"gcr-{uuid}",
            "title": html.unescape(title or "Sin título"),
            "artist": artist,
            "creatorInfo": creator_line(artist, date),
            "details": details_line(", ".join(kind), ", ".join(c for c in classes[:3]), ", ".join(medium), "; ".join(dims)),
            "url": f"{SITE}/{link}",
            "imageURL": url,
            "writeupDutch": "\n\n".join(n for n in notes if n) or None,
            "_downloadURL": url,
        }))
    records.sort(key=lambda p: p[0])
    restricted = [r for _, r in records]
    d.finish([], restricted, {
        "source": "galeriadelascoleccionesreales.es (the collection page and each work's page)",
        "endpoint": SITE + "/coleccion",
        "selection": "every work the gallery presents in its online collection (327; the site doesn't mark display "
                     "status), paintings and sculpture first",
        "imageLicense": "no open licence (Patrimonio Nacional conditions of use): internal use only",
        "terms": SITE + "/condiciones-de-uso",
    })


if __name__ == "__main__":
    run()
