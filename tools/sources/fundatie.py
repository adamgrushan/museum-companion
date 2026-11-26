#!/usr/bin/env python3
"""Museum de Fundatie (Zwolle and Heino/Wijhe): "Ontdek de Fundatie Collectie" on collectie.museumdefundatie.nl.

Source: the museum's collection site (linked from museumdefundatie.nl/nl/de-fundatie-collectie). The list
https://collectie.museumdefundatie.nl/nl/ontdek-de-fundatie-collectie/<N> (N = 0, 1, ... ~111, 20 works a
page) links each work as object/?pagina=<N>&id=<i>, whose page gives the artist, title, a Dutch description on
many works, date, dimensions, technique, collection, the identification number and the photo
(/user/ldk/xml_<number>.jpg, ~800 px). The subdomain's robots.txt redirects to the main site's home page, so
there are no rules for it; museumdefundatie.nl's robots.txt only disallows Drupal admin paths. One request a
second.

Selection: the site doesn't say what is on view: every work in the online selection with a photo, paintings
and sculpture first (all fit under 3,000).

Rights: no licence is stated for the photos, so every work goes to restricted.json with the museum's web image
in images-restricted/ for internal use only (see common.py). The descriptions are Dutch (writeupDutch).

Usage: python3 tools/sources/fundatie.py
"""

import html
import os
import re
import sys

from common import Downloader, creator_line, details_line, file_name
from sitepages import page, text


class Fundatie(Downloader):
    """Some works' photo URLs (numbers with a suffix like .1, .2) redirect to a web page: the photo isn't
    there. common.py reads a web page as bot protection and waits; here it just means no photo."""

    def image(self, url, object_number, folder="images"):
        relative = os.path.join(folder, file_name(object_number) + ".jpg")
        path = os.path.join(self.dir, relative)
        if os.path.exists(path) and os.path.getsize(path) > 0:
            return relative
        try:
            data = self.get(url)
        except Exception as error:
            print(f"  image failed for {object_number}: {error}", file=sys.stderr)
            return None
        if data[:3] != b"\xff\xd8\xff":
            print(f"  no photo for {object_number} ({url})", file=sys.stderr)
            return None
        os.makedirs(os.path.join(self.dir, folder), exist_ok=True)
        with open(path + ".part", "wb") as f:
            f.write(data)
        os.replace(path + ".part", path)
        return relative

MUSEUM_ID = "museum-de-fundatie"
SITE = "https://collectie.museumdefundatie.nl"
LIST = SITE + "/nl/ontdek-de-fundatie-collectie/"
PAINTING = ("olieverf", "doek", "paneel", "acryl", "tempera", "schilderij")
SCULPTURE = ("brons", "beeld", "marmer", "hout", "steen", "keramiek", "sculptuur")


def listing(d):
    objects, n, last = [], 0, 0
    while n <= max(last, 0) and n < 500:
        body = page(d, f"{LIST}{n}?", f"list-{n:04d}")
        pages = [int(x) for x in re.findall(r"/ontdek-de-fundatie-collectie/(\d+)\?", body)]
        last = max(pages + [last])
        found = re.findall(r'href="(?:https?://collectie\.museumdefundatie\.nl)?/nl/ontdek-de-fundatie-collectie/object/\?pagina=(\d+)&(?:amp;)?id=(\d+)&', body)
        for p, i in found:
            if (p, i) not in objects:
                objects.append((p, i))
        if not found:
            break
        n += 1
    return objects


def parse(url, body):
    who = re.search(r'<h2 class="object-kunstenaar">(.*?)</h2>', body, re.S)
    name = re.search(r'<h3 class="object-naam">(.*?)</h3>', body, re.S)
    image = re.search(r'<img src="/imgsrc/\d+/\d+/(/user/ldk/[^"]+)"', body)
    fields = {text(k).rstrip(": "): v for k, v in re.findall(r"<li><label>(.*?)</label><span>(.*?)</span></li>", body, re.S)}
    get = lambda k: re.sub(r"\s*\n\s*", "; ", text(fields.get(k)) or "") or None
    artist = get("Vervaardiger") or (text(who.group(1)) if who else None)
    technique = get("Techniek")
    number = get("Identificatie")
    return " ".join(x or "" for x in (technique, get("Formaat"))).lower(), {
        "id": f"Fundatie {number}" if number else "fundatie-" + re.sub(r"\D+", "-", url.split("?", 1)[1]).strip("-"),
        "title": get("Titel") or (text(name.group(1)) if name else None) or "Zonder titel",
        "artist": artist,
        "creatorInfo": creator_line(artist, get("Vervaardigingsdatum")),
        "details": details_line(technique, get("Formaat"), get("Collectie")),
        "url": url,
        "imageURL": SITE + html.unescape(image.group(1)) if image else None,
        "writeupDutch": text(fields.get("Beschrijving")),
    }


def run():
    d = Fundatie(MUSEUM_ID, delay=1.0, workers=1)
    objects = listing(d)
    print(f"{MUSEUM_ID}: {len(objects)} works in the online selection")
    records = []
    for n, (p, i) in enumerate(objects, 1):
        url = f"{LIST}object/?pagina={p}&id={i}&"
        try:
            body = page(d, url, f"object-{p}-{i}")
        except Exception as error:
            print(f"  {url}: {error}")
            continue
        kind, rec = parse(url, body)
        if rec["imageURL"]:
            records.append((0 if any(w in kind for w in PAINTING + SCULPTURE) else 1, rec))
        if n % 200 == 0:
            print(f"  {n}/{len(objects)} object pages")
    records.sort(key=lambda r: r[0])
    restricted, seen = [], set()
    for _, rec in records[:3000]:
        if rec["id"] in seen:
            continue
        seen.add(rec["id"])
        restricted.append({**{k: v for k, v in rec.items() if v}, "_downloadURL": rec["imageURL"]})
    d.finish([], restricted, {
        "source": "collectie.museumdefundatie.nl 'Ontdek de Fundatie Collectie' (list and object pages)",
        "endpoint": LIST,
        "selection": "every work in the online selection with a photo (the site doesn't say what is on view), "
                     "paintings and sculpture first",
        "imageLicense": "no licence stated: internal use only",
        "terms": "https://museumdefundatie.nl/nl/bezoekvoorwaarden",
    })


if __name__ == "__main__":
    run()
