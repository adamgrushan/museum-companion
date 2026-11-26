#!/usr/bin/env python3
"""LaM, Lille Métropole Musée d'art moderne, d'art contemporain et d'art brut: its online collection on musee-lam.fr.

Source: the museum's Drupal site. The online collection https://www.musee-lam.fr/fr/la-collection-en-ligne
(~9,000 works, data and images from the museum's Navigart catalogue) takes one facet in the URL
(?f[0]=domain_k:<domain>) and pages with &page=N (18 a page). Each work page /fr/<slug> gives the artist,
title, date, domain and technique, dimensions, acquisition, inventory number, copyright status ("Domaine
public" or the rights holder), the photo credit, former owners, inscriptions and bibliography, and the photo
(images.navigart.fr, 1,000 px). robots.txt disallows the collection only for GPTBot, and for everyone only
URLs with a third facet (f[2]); we use one. One request a second.

Selection: the site doesn't say what is on view: works with a photo, paintings, sculpture, 3D works, textiles
and objects first (~2,000), then drawings (most of the art brut collection) up to 3,000.

Rights: works the site marks "Domaine public" go to artworks.json (photo credit in details), as with other
museums whose pages mark public-domain works; everything else goes to restricted.json with the museum's web
image in images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/lam.py
"""

import html
import re
import urllib.parse

from common import Downloader, creator_line, details_line
from sitepages import page, text

MUSEUM_ID = "lam-lille-metropole-musee-d-art-moderne-d-art-contemporain-et-d-art-brut"
SITE = "https://www.musee-lam.fr"
LIST = SITE + "/fr/la-collection-en-ligne"
DOMAINS = ("Peinture", "Sculpture", "Oeuvre en 3 dimensions", "Oeuvre textile", "Objet", "Objet/Design", "Dessin")
CAP = 3000


def listing(d):
    slugs = []
    for domain in DOMAINS:
        n = 0
        while len(slugs) < CAP:
            url = f"{LIST}?f%5B0%5D=domain_k%3A{urllib.parse.quote(domain)}&page={n}"
            body = page(d, url, f"list-{re.sub(r'[^A-Za-z0-9]+', '', domain)}-{n:04d}")
            rows = re.findall(r'<div class="ctsearch-result-item views-row">\s*<a href="/fr/([^"]+)"', body)
            new = [r for r in rows if r not in slugs]
            slugs += new[:CAP - len(slugs)]
            if not rows:
                break
            n += 1
        print(f"  {domain}: {len(slugs)} works so far")
    return slugs


def cls(body, name):
    m = re.search(r'<div class="%s">(.*?)</div>' % re.escape(name), body, re.S)
    return re.sub(r"\s*\n\s*", "; ", text(m.group(1)) or "") or None if m else None


def parse(slug, body):
    image = re.search(r'<div id="modal-full-img">.*?<img src="(https://images\.navigart\.fr/[^"]+)"', body, re.S)
    credit = cls(body, "modal-picture-copyright")
    artist = cls(body, "modal-author")
    if artist:  # "Louis VIVIN" -> "Louis Vivin"
        artist = re.sub(r"\b([A-ZÀ-Ý][A-ZÀ-Ý'’-]{2,})\b", lambda m: m.group(1).capitalize(), artist)
    status = cls(body, "modal-copyright")
    number = cls(body, "modal-inventory")
    return status, {
        "id": number or f"lam-{slug}",
        "title": cls(body, "modal-title") or "Sans titre",
        "artist": artist,
        "creatorInfo": creator_line(artist, cls(body, "modal-creation-year")),
        "details": details_line(cls(body, "modal-domain"), cls(body, "modal-dimensions"),
                                cls(body, "modal-acquisition-details"), status, credit),
        "url": f"{SITE}/fr/{slug}",
        "imageURL": html.unescape(image.group(1)) if image else None,
    }


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    slugs = listing(d)
    print(f"{MUSEUM_ID}: reading {len(slugs)} work pages")
    works, restricted, seen = [], [], set()
    for n, slug in enumerate(slugs, 1):
        try:
            body = page(d, f"{SITE}/fr/{slug}", "work-" + slug)
        except Exception as error:
            print(f"  {slug}: {error}")
            continue
        status, rec = parse(slug, body)
        if not rec["imageURL"]:
            continue
        if rec["id"] in seen:
            rec["id"] = f"{rec['id']} ({slug})"
        seen.add(rec["id"])
        rec = {k: v for k, v in rec.items() if v}
        if status and status.lower().startswith("domaine public"):
            works.append((rec["imageURL"], rec))
        else:
            restricted.append({**rec, "_downloadURL": rec["imageURL"]})
        if n % 200 == 0:
            print(f"  {n}/{len(slugs)} work pages")
    d.finish(works, restricted, {
        "source": "musee-lam.fr online collection (domain facet pages and work pages; images from Navigart)",
        "endpoint": LIST,
        "selection": "works with a photo (the site doesn't say what is on view): paintings, sculpture, 3D works, "
                     "textiles and objects first, then drawings, up to 3,000",
        "imageLicense": "works marked 'Domaine public' in artworks.json (photo credit in details); the rest "
                        "internal use only",
        "terms": SITE + "/fr/mentions-legales",
    })


if __name__ == "__main__":
    run()
