#!/usr/bin/env python3
"""MUSAC, Museo de Arte Contemporáneo de Castilla y León (León): its collection's artist/work lists.

Source: musac.es. The collection section (#coleccion/artistas/) loads its list from AJAX/idioma0/listadoArtistas.asp,
posted one initial letter at a time ({letra: "A"}, the page's own jQuery .load call); each list row gives the artist,
the works' titles and years, and a photo per work (FOTOS/OBRAS/..., ~800 px). The work pages themselves don't load
outside the page script, so the records come from these lists. robots.txt disallows /admin/, /asp/, /cms/, /data/,
/file/, /img/, /pdf/ and /lab987/..., none of which we use; one request a second.

Selection: the site doesn't say what is on view: every listed collection work with a photo (all fit under 3,000).

Rights: contemporary art; no licence is stated, so every work goes to restricted.json with the museum's web image
in images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/musac.py
"""

import html
import os
import re
import string
import urllib.parse
import urllib.request

from common import USER_AGENT, Downloader, creator_line
from sitepages import text

MUSEUM_ID = "museo-de-arte-contemporaneo-de-castilla-y-leon"
SITE = "https://musac.es"
LIST = SITE + "/AJAX/idioma0/listadoArtistas.asp"


def letter_page(d, letter):
    path = os.path.join(d.cache, "pages", f"letra-{letter if letter != '$' else 'otros'}.html")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return f.read()
    d._pace()
    request = urllib.request.Request(LIST, data=urllib.parse.urlencode({"letra": letter}).encode(), method="POST",
                                     headers={"User-Agent": USER_AGENT, "Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(request, timeout=60) as response:
        body = response.read().decode("utf-8", "replace")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(body)
    return body


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    restricted, seen = [], set()
    for letter in list(string.ascii_uppercase) + ["$"]:
        body = letter_page(d, letter)
        for row in re.split(r'<div class="fila">', body)[1:]:
            artist_m = re.search(r'<div class="columna artista">\s*<a [^>]*>(.*?)</a>', row, re.S)
            name = text(artist_m.group(1)) if artist_m else None
            if name and "," in name:  # "Abad, Antoni" -> "Antoni Abad"
                last, first = [p.strip() for p in name.split(",", 1)]
                name = f"{first} {last}".strip()
            works = re.findall(r'<a href="#coleccion/obra/([^"]+)"[^>]*><img [^>]*src="([^"]+)"\s*/?></a>\s*'
                               r'<a href="#coleccion/obra/\1"[^>]*>(.*?)</a>\s*(?:\(([^)]*)\))?', row, re.S)
            for slug, src, title, year in works:
                if slug in seen:
                    continue
                seen.add(slug)
                url = SITE + "/" + urllib.parse.quote(html.unescape(src).lstrip("/"), safe="/,()")
                restricted.append({
                    "id": "musac-" + slug,
                    "title": text(title) or "Sin título",
                    "artist": name,
                    "creatorInfo": creator_line(name, year or None),
                    "url": f"{SITE}/#coleccion/obra/{slug}",
                    "imageURL": url,
                    "_downloadURL": url,
                })
    print(f"{MUSEUM_ID}: {len(restricted)} works with photos")
    d.finish([], restricted[:3000], {
        "source": "musac.es collection lists (AJAX/idioma0/listadoArtistas.asp, one initial letter at a time)",
        "endpoint": LIST,
        "selection": "every listed collection work with a photo (the site doesn't say what is on view)",
        "imageLicense": "no licence stated: internal use only",
        "terms": SITE + "/",
    })


if __name__ == "__main__":
    run()
