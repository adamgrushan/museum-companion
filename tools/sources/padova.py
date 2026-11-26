#!/usr/bin/env python3
"""Civic Museums of Padua (Musei Civici agli Eremitani): the works on padovamusei.it's collection pages.

Source: padovamusei.it (Drupal). Each museum has collection pages (Museo d'Arte Medievale e Moderna: paintings,
sculpture, ivories, ceramics, metalwork and arms, furniture, textiles, dress accessories; Museo Archeologico:
bronzes, Greek pottery, the Egyptian and Oriental collections, pre-Roman and Roman Padua) listing their works,
and each work has a page with title, type, author, date, technique, dimensions, inventory number, a description
and the photo (we take the "immagine_opera" rendition the page shows). robots.txt asks for Crawl-delay: 10, so
every request (pages and images) is 10 s apart.

Selection: the site doesn't say what is on view (works on the collection pages are a selection the museum
presents); paintings and sculpture first, then the other art collections, then archaeology.

Rights: no licence is stated, so every work goes to restricted.json with the museum's web image in
images-restricted/ for internal use only (see common.py). Descriptions are Italian, so they go in writeupDutch
("the museum's language").

Usage: python3 tools/sources/padova.py
"""

import html
import re
import sys

from common import Downloader, creator_line, details_line
from sitepages import page, text

MUSEUM_ID = "civic-museums-of-padua"
SITE = "https://padovamusei.it"
ART = "/it/musei/museo-arte-medievale-moderna/collezioni/"
ARCH = "/it/musei/museo-archeologico/collezioni/"
COLLECTIONS = [ART + c for c in ("dipinti", "scultura", "avori", "ceramiche", "metalli-armi", "mobili", "tessuti",
                                 "accessori-abbigliamento")] + \
              [ARCH + c for c in ("bronzetti", "ceramiche-greche-magnogreche", "collezione-egizia", "padova-preromana",
                                  "padova-romana")] + ["/it/musei/il-museo-archeologico/collezioni/collezione-orientale"]


def run():
    d = Downloader(MUSEUM_ID, delay=10.0, workers=1)
    restricted, seen = [], set()
    for path in COLLECTIONS:
        try:
            body = page(d, SITE + path, "list-" + path.rsplit("/", 1)[1])
        except Exception as error:
            print(f"  {path}: {error}", file=sys.stderr)
            continue
        links = list(dict.fromkeys(re.findall(r'<a href="(%s/[^"]+)" class="anteprima"' % re.escape(path), body)))
        print(f"  {path}: {len(links)} works", flush=True)
        for link in links:
            if link in seen:
                continue
            seen.add(link)
            try:
                work = page(d, SITE + link, "work-" + link.rsplit("/", 2)[-2] + "-" + link.rsplit("/", 1)[1])
            except Exception as error:
                print(f"  {link}: {error}", file=sys.stderr)
                continue
            img = re.search(r'<div id="banner">.*?<img src="([^"]+)"', work, re.S)
            if not img:
                continue
            facts = {text(k): text(v) for k, v in re.findall(
                r'<div class="label">(.*?)</div>\s*<div class="text">(.*?)</div>', work, re.S)}
            title = re.search(r"<h1>(.*?)</h1>\s*(?:<h3>(.*?)</h3>)?", work, re.S)
            desc = [text(x) for x in re.findall(r'<div class="field-item descrizione_[a-z]+">(.*?)</div>', work, re.S)]
            desc = "\n\n".join(re.sub(r"\s*\n\s*", " ", x) for x in desc if x) or None
            url = html.unescape(img.group(1))
            artist = facts.get("Autore")
            restricted.append({
                "id": f"Inv. {facts['Inventario']}" if facts.get("Inventario") else "padova-" + link.rsplit("/", 1)[1],
                "title": text(title.group(1)) if title else "Senza titolo",
                "artist": artist,
                "creatorInfo": creator_line(artist, facts.get("Cronologia")),
                "details": details_line(text(title.group(2)) if title and title.group(2) else None,
                                        facts.get("Materiale e Tecnica"),
                                        (facts.get("Dimensioni") or "").replace("\n", " ") or None),
                "url": SITE + link,
                "imageURL": url,
                "writeupDutch": desc,
                "_downloadURL": url,
            })
    seen_ids = set()
    for rec in restricted:
        if rec["id"] in seen_ids:
            rec["id"] += " (" + rec["url"].rsplit("/", 1)[1] + ")"
        seen_ids.add(rec["id"])
    print(f"{MUSEUM_ID}: {len(restricted)} works with a photo")
    d.finish([], restricted[:3000], {
        "source": "padovamusei.it collection pages (Museo d'Arte Medievale e Moderna and Museo Archeologico)",
        "endpoint": SITE + ART + "dipinti",
        "selection": "the works the museums present on their collection pages (the site doesn't say what is on view): "
                     "paintings and sculpture first, then the other art collections, then archaeology",
        "imageLicense": "no licence stated: internal use only",
        "terms": SITE + "/it",
    })


if __name__ == "__main__":
    run()
