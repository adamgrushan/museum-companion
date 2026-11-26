#!/usr/bin/env python3
"""Museum Tinguely (Basel): its online collection on tinguely.ch.

Source: the museum's Magnolia site. The collection page
https://www.tinguely.ch/de/tinguely-sammlung-restaurierung/sammlung.html lists every work of the online
collection (~165) with a link "?period=&material=&detail=<uuid>"; that URL renders the work's details: artist,
title, subtitle, year, material/technique, dimensions, inventory number, catalogue raisonné number, credit line,
a German text, and the photo (/dam/jcr:<uuid>/image.jpg, full size; shrunk to 1,200 px). robots.txt disallows
only "/.*" (Magnolia's special URLs, except /.imaging/) and /meta; one request a second.

Selection: the site doesn't say what is on view: every work of the online collection with a photo, sculptures
and reliefs first (all fit under 3,000).

Rights: the page says the museum holds no copyright in Tinguely's or the other artists' works (Tinguely d. 1991),
so every work goes to restricted.json with the museum's web image in images-restricted/ for internal use only
(see common.py). The texts are German, so they go in writeupDutch ("the museum's language").

Usage: python3 tools/sources/tinguely.py
"""

import html
import re

from common import Downloader, creator_line, details_line
from sitepages import page, text

MUSEUM_ID = "museum-tinguely"
SITE = "https://www.tinguely.ch"
LIST = SITE + "/de/tinguely-sammlung-restaurierung/sammlung.html"
FIRST = ("skulptur", "relief", "plastik", "maschine", "méta", "meta")


def listing(d):
    body = page(d, LIST, "collection")
    return list(dict.fromkeys(re.findall(r'sammlung\.html\?period=&amp;material=&amp;detail=([0-9a-f-]{36})', body)
                              or re.findall(r'sammlung\.html\?period=&material=&detail=([0-9a-f-]{36})', body)))


def parse(uuid, body):
    block = body[body.find('class="contententry collectionDetail row"'):]
    block = block[:block.find('<br class="clear"/>')]
    image = re.search(r'<img src="(/dam/[^"]+)"', block)
    info = block.split('class="collectionDetailInformation', 1)[-1]
    tag = lambda t: (text(m.group(1)) if (m := re.search(r"<%s>(.*?)</%s>" % (t, t), info, re.S)) else None)
    artist, title, subtitle, year = tag("h3"), tag("h4"), tag("h5"), tag("h6")
    rest = re.split(r"</h6>|</h5>|</h4>", info)[-1]
    lines = [l.strip() for l in (text(rest) or "").split("\n") if l.strip()]
    fields = {}
    prose = []
    for line in lines:
        m = re.match(r"(Material/Technik|Masse \(HxBxT\)|Masse|Inventarnummer|Werkverzeichnis|Creditline):\s*(.*)", line)
        if m:
            fields[m.group(1)] = m.group(2).strip()
        elif not line.startswith("&gt;") and line not in (">>", "<<"):
            prose.append(line)
    number = fields.get("Inventarnummer")
    return " ".join(x or "" for x in (subtitle, fields.get("Material/Technik"))).lower(), {
        "id": f"Inv. {number}" if number else f"tinguely-{uuid}",
        "title": title or "Ohne Titel",
        "artist": artist,
        "creatorInfo": creator_line(artist, year),
        "details": details_line(subtitle, fields.get("Material/Technik"),
                                fields.get("Masse (HxBxT)") or fields.get("Masse"),
                                f"Werkverzeichnis: {fields['Werkverzeichnis']}" if fields.get("Werkverzeichnis") else None,
                                fields.get("Creditline")),
        "url": f"{LIST}?period=&material=&detail={uuid}",
        "imageURL": SITE + html.unescape(image.group(1)) if image else None,
        "writeupDutch": "\n".join(prose) or None,
    }


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    d.max_side = 1200
    uuids = listing(d)
    print(f"{MUSEUM_ID}: {len(uuids)} works in the online collection")
    records = []
    for uuid in uuids:
        try:
            body = page(d, f"{LIST}?period=&material=&detail={uuid}", "work-" + uuid)
        except Exception as error:
            print(f"  {uuid}: {error}")
            continue
        kind, rec = parse(uuid, body)
        if rec["imageURL"]:
            records.append((0 if any(w in kind for w in FIRST) else 1, rec))
    records.sort(key=lambda p: p[0])
    restricted, seen = [], set()
    for _, rec in records[:3000]:
        if rec["id"] in seen:
            rec["id"] = f"{rec['id']} ({rec['url'][-8:]})"
        seen.add(rec["id"])
        restricted.append({**{k: v for k, v in rec.items() if v}, "_downloadURL": rec["imageURL"]})
    d.finish([], restricted, {
        "source": "tinguely.ch online collection (sammlung.html list and its ?detail=<uuid> views)",
        "endpoint": LIST,
        "selection": "every work of the online collection with a photo (the site doesn't say what is on view), "
                     "sculptures and reliefs first",
        "imageLicense": "the museum holds no copyright in the works (as the page says): internal use only",
        "terms": SITE + "/de/impressum.html",
    })


if __name__ == "__main__":
    run()
