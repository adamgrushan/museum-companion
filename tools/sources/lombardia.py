#!/usr/bin/env python3
"""Milan museums in Lombardia Beni Culturali (the Lombardy Region's catalogue of cultural heritage,
lombardiabeniculturali.it): works with images.

Source: the public website pages (no token or login; robots.txt only disallows some archive views): each
conservation institute's work list /opere-arte/istituti/<id>/?current=N (20 works a page, each with its
image) and each work's record page /opere-arte/schede/<code>/ (author, date, type, materials, size,
description, historical notes). Images: the catalogue's large rendition (assets/immagini/liv1/..., about
1,280 px, shrunk to 1,200 px). One request a second.

Selection: the catalogue has no display status, so each museum gets every catalogued work with an image held
by its institute(s); not known to be on view:
  museo-del-novecento   institutes 2739 (Museo del Novecento) and 2274 (Area Musei d'Arte Moderna e
                        Contemporanea. Museo del Novecento, the civic modern art holdings it shows)
  triennale-di-milano   institute 1487 (La Triennale di Milano. Triennale Design Museum)
  museo-d-arte-antica   institutes 1085 (Raccolte Artistiche del Castello Sforzesco. Museo d'Arte Antica) and
                        11 (Raccolte Artistiche del Castello Sforzesco)
At most 3,000 each. Descriptions are Italian (writeupDutch, the museum's language).

Rights: the site gives no licence for its photographs (it sends requests to the holding institutions), so
every image goes to restricted.json for internal use only (see common.py).

Usage: python3 tools/sources/lombardia.py [museum-id ...]
"""

import html
import json
import os
import re
import sys

from common import Downloader, creator_line, details_line

SITE = "https://www.lombardiabeniculturali.it"
MUSEUMS = {
    "museo-del-novecento": [2739, 2274],
    "triennale-di-milano": [1487],
    "museo-d-arte-antica": [1085, 11],
}
CAP = 3000


def text(fragment):
    fragment = re.sub(r"<br\s*/?>", "\n", fragment or "")
    return html.unescape(re.sub(r"[ \t]+", " ", re.sub(r"<[^>]+>", "", fragment))).strip() or None


def height_first(size):
    """The catalogue's Misure as height × width (× depth), the order the app reads: the site gives width × height,
    or width × depth × height ("47 cm x 63 cm" is a work 63 cm high, as its image shows)."""
    m = re.match(r"([\d.,]+ (?:cm|mm)) x ([\d.,]+ (?:cm|mm))(?: x ([\d.,]+ (?:cm|mm)))?(?![\d.,]| x)", size or "")
    if not m:
        return size
    width, second, height = m.groups()
    return (f"{height} x {width} x {second}" if height else f"{second} x {width}") + size[m.end():]


def listing(d, institute):
    works, page = [], 1
    while True:
        path = os.path.join(d.cache, "list", f"{institute}-{page:04d}.json")
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                found, total = json.load(f)
        else:
            body = d.get(f"{SITE}/opere-arte/istituti/{institute}/?current={page}").decode("utf-8", "replace")
            found = re.findall(r"<a href='/opere-arte/schede/([^/']+)/[^']*'><img class='img-responsive' src='([^']+)'", body)
            m = re.search(r"Trovati <span class='num'>([0-9.]+)</span>", body)
            total = int(m.group(1).replace(".", "")) if m else 0
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                json.dump([found, total], f)
        works += [tuple(x) for x in found]
        if page == 1:
            print(f"  institute {institute}: {total} works", flush=True)
        if not found or page * 20 >= total:
            return works
        page += 1


def record(d, code):
    path = os.path.join(d.cache, "works", code + ".json")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    body = d.get(f"{SITE}/opere-arte/schede/{code}/").decode("utf-8", "replace")
    m = re.search(r'id="record-img"><img[^>]*alt="([^"]*)"', body) or re.search(r"<h2>(.*?)</h2>", body, re.S)
    out = {"title": text(m.group(1)) if m else None}
    for label, value in re.findall(r"<p><strong>([^<]+?)</strong>:?\s*:?(.*?)</p>", body, re.S):
        out[text(label).rstrip(":").strip()] = text(value.lstrip(":"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)
    return out


def run(museum_id):
    d = Downloader(museum_id, delay=1.0, workers=1)
    d.max_side = 1200
    works, seen = [], set()
    for institute in MUSEUMS[museum_id]:
        for code, image in listing(d, institute):
            if code not in seen:
                seen.add(code)
                works.append((code, image))
    works = works[:CAP]
    print(f"{museum_id}: {len(works)} works with an image", flush=True)
    restricted = []
    for n, (code, image) in enumerate(works, 1):
        try:
            r = record(d, code)
        except Exception as error:
            print(f"  {code}: {error}", file=sys.stderr)
            continue
        if n % 200 == 0:
            print(f"  {n}/{len(works)}", flush=True)
        url = image.replace("/assets/immagini/liv2/", "/assets/immagini/liv1/")
        artist = r.get("Autore")
        if artist:
            artist = re.sub(r"\s*\(.*$", "", artist).strip() or artist
        title = r.get("title") or r.get("Identificazione") or "Senza titolo"
        restricted.append({
            "id": code,
            "title": title,
            "artist": artist,
            "creatorInfo": creator_line(r.get("Autore"), r.get("Cronologia")),
            "details": details_line(r.get("Tipologia"), r.get("Materia e tecnica"), height_first(r.get("Misure"))),
            "url": f"{SITE}/opere-arte/schede/{code}/",
            "imageURL": url,
            "writeupDutch": "\n\n".join(x for x in (r.get("Descrizione"), r.get("Notizie storico-critiche")) if x) or None,
            "_downloadURL": url,
        })
    d.finish([], restricted, {
        "source": "Lombardia Beni Culturali (lombardiabeniculturali.it): institute work lists and record pages",
        "endpoint": f"{SITE}/opere-arte/istituti/" + ",".join(str(i) for i in MUSEUMS[museum_id]) + "/",
        "selection": (f"the catalogue has no display status: every catalogued work with an image held by institute(s) "
                      f"{', '.join(str(i) for i in MUSEUMS[museum_id])}; not known to be on view"),
        "imageLicense": "no licence given (the site refers requests to the holding institutions): all restricted "
                        "(internal use only)",
        "terms": f"{SITE}/note-legali/",
    })


if __name__ == "__main__":
    for museum_id in sys.argv[1:] or list(MUSEUMS):
        run(museum_id)
