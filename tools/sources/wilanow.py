#!/usr/bin/env python3
"""Poster Museum at Wilanów (Muzeum Plakatu w Wilanowie, a branch of the National Museum in Warsaw): its posters
in MNW's digital collections (cyfrowe.mnw.art.pl, "Zbiory Cyfrowe").

Source: the digital collections site is an Angular app over MNW's public collection API
https://cyfrowe-api.mnw.art.pl/api/ (no key or login; the address is in the app's public config). Search
api/search/Object/page/<n>?filter[department][]=97316&maxPerPage=100 lists the department "MUZEUM PLAKATU W
WILANOWIE - Oddział MNW" (~690 posters) with title, authors, dates, types, techniques and image path; the
object record api/object/<id> adds dimensions, the copyright status and credit line. Images come from
cyfrowe-cdn.mnw.art.pl (the app's "multimedia_big" rendition, 1,024 px). cyfrowe.mnw.pl's robots.txt sets
Crawl-delay: 20 for the site; the API and CDN hosts have no robots.txt. We go at one request a second there.

Selection: the site doesn't say what is on view (the museum shows posters in changing exhibitions): every
poster of the department with an image (all fit under 3,000).

Rights: posters whose record says "DOMENA PUBLICZNA" go to artworks.json; the rest ("PRAWA AUTORSKIE W MOCY"
etc.) go to restricted.json with the museum's web image in images-restricted/ for internal use only (see
common.py).

Usage: python3 tools/sources/wilanow.py
"""

import re

from common import Downloader, creator_line, details_line

MUSEUM_ID = "poster-museum-at-wilanow"
API = "https://cyfrowe-api.mnw.art.pl/api/"
CDN = "https://cyfrowe-cdn.mnw.art.pl/upload/cache/multimedia_big/"
SITE = "https://cyfrowe.mnw.art.pl/pl/katalog/"
DEPARTMENT = 97316


def items(d):
    out, n = [], 1
    while n < 100:
        data = d.json(f"{API}search/Object/page/{n}?filter%5Bdepartment%5D%5B%5D={DEPARTMENT}&maxPerPage=100",
                      f"search-{n:03d}.json")["data"]
        out += data.get("items") or []
        if n >= data["paginatorDetails"]["totalPagesCount"]:
            return out
        n += 1
    return out


def person(name):
    """'Drewinski, Lex (1951- )' -> ('Lex Drewinski', '1951-')"""
    m = re.match(r"(.*?)\s*\(([^)]*)\)\s*$", name or "")
    base, life = (m.group(1), m.group(2).strip()) if m else (name, None)
    if base and base.count(",") == 1:
        last, first = [x.strip() for x in base.split(",")]
        base = f"{first} {last}"
    return base, life


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    posters = items(d)
    print(f"{MUSEUM_ID}: {len(posters)} posters")
    works, restricted = [], []
    for n, item in enumerate(posters, 1):
        image = item.get("image") or {}
        if not image.get("filePath") or image.get("extension") not in ("jpg", "png"):
            continue
        rec_full = d.json(f"{API}object/{item['id']}?extractDepartments=1", f"object-{item['id']}.json")["data"]
        authors = [a for a in item.get("authors") or [] if a.get("role") in ("autor", "projektant", None)] or \
            (item.get("authors") or [])[:1]
        names = [person(a.get("name")) for a in authors if a.get("name") and a.get("name") != "nieznany"]
        artist = ", ".join(n for n, _ in names) or None
        lives = ", ".join(f"{n} ({l})" if l else n for n, l in names) or None
        date = ", ".join(x.get("name") for x in item.get("createDates") or [] if x.get("name")) or None
        techniques = ", ".join(x.get("name") for x in item.get("techniques") or [] if x.get("name")) or None
        rights = [c.get("name") for c in rec_full.get("copyrights") or [] if c.get("name")]
        url = CDN + image["filePath"] + ("" if image["filePath"].lower().endswith("." + image["extension"]) else "." + image["extension"])
        rec = {
            "id": item.get("inventoryNumber") or rec_full.get("inventoryNumber") or f"MNW {item['id']}",
            "title": item.get("title") or "Bez tytułu",
            "artist": artist,
            "creatorInfo": creator_line(lives, date),
            "details": details_line("plakat", techniques, rec_full.get("dimensionText"), rec_full.get("creditLine"),
                                    "; ".join(rights) or None),
            "url": f"{SITE}{item['id']}",
            "imageURL": url,
        }
        rec = {k: v for k, v in rec.items() if v}
        if any("DOMENA PUBLICZNA" in r.upper() for r in rights):
            works.append((url, rec))
        else:
            restricted.append({**rec, "_downloadURL": url})
        if n % 200 == 0:
            print(f"  {n}/{len(posters)} records")
    d.finish(works, restricted, {
        "source": "MNW digital collections API (cyfrowe-api.mnw.art.pl), department MUZEUM PLAKATU W WILANOWIE",
        "endpoint": f"{API}search/Object/page/1?filter[department][]={DEPARTMENT}",
        "selection": "every poster of the Poster Museum department with an image (no display status published)",
        "imageLicense": "'DOMENA PUBLICZNA' records in artworks.json; the rest (copyright in force) internal use only",
        "terms": "https://cyfrowe.mnw.art.pl/pl/strona-glowna",
    })


if __name__ == "__main__":
    run()
