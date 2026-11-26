#!/usr/bin/env python3
"""MUSEUM MMK FÜR MODERNE KUNST (Frankfurt): its online collection (www.mmk.art/en/mmk_collection/collection).

Source: the collection site is a Nuxt app that reads the museum's public CMS JSON at
https://cms.mmk.art/mmk_collection/collection/ (no key or login; the address is in the site's public
config). It pages 50 objects at a time (page2/, page3/, ...; ~5,260 objects), each with title (de/en),
inventory number, artist, classification ("systematics": Malerei, Skulptur, Fotografie, ...), materials and
techniques, date and images (a 678 px rendition and the original). cms.mmk.art has no robots.txt (404);
www.mmk.art serves none either. One request a second.

Selection: the site doesn't say what is on view: every collection object with an image (4,950 of the 5,263
listed on 2026-11-26), paintings and sculpture first.

Rights: modern and contemporary art ("© VG Bild-Kunst" on most records); no open licence is stated, so every
work goes to restricted.json with the 678 px web image in images-restricted/ for internal use only (see
common.py).

Usage: python3 tools/sources/mmk.py
"""

import html
import socket

from common import Downloader, creator_line, details_line

# cms.mmk.art publishes an IPv6 address that doesn't answer; Python tries it first and only falls back to IPv4
# after ~75 seconds per request. Resolve that host to IPv4 only (this process only).
_getaddrinfo = socket.getaddrinfo


def _ipv4_for_mmk(host, *args, **kwargs):
    results = _getaddrinfo(host, *args, **kwargs)
    if host == "cms.mmk.art":
        results = [r for r in results if r[0] == socket.AF_INET] or results
    return results


socket.getaddrinfo = _ipv4_for_mmk

MUSEUM_ID = "museum-fur-moderne-kunst"
API = "https://cms.mmk.art/mmk_collection/collection/"
SITE = "https://www.mmk.art/en"
FIRST = ("malerei", "skulptur", "plastik", "objekt", "installation", "relief")


def en(field):
    if isinstance(field, dict):
        return field.get("en") or field.get("de")
    return field or None


def objects(d):
    out, url, n = [], API, 1
    while url and n < 500:
        data = d.json(url, f"page-{n:03d}.json")["collection"]
        out += data.get("objects") or []
        nxt = data.get("next_page")
        url = API + nxt if nxt else None
        n += 1
    return out


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    items = objects(d)
    print(f"{MUSEUM_ID}: {len(items)} objects")
    records = []
    for o in items:
        images = sorted(o.get("images") or [], key=lambda i: i.get("order") or 0)
        image = next(((i.get("image") or {}).get("src") for i in images if (i.get("image") or {}).get("src")), None)
        if not image:
            continue
        kind = o.get("systematics") or ""
        number = o.get("inventory_number")
        artist = html.unescape(o.get("artist") or "") or None
        rec = {
            "id": f"MMK {number}" if number else f"mmk-{o.get('path', '').strip('/').rsplit('/', 1)[-1]}",
            "title": html.unescape(en(o.get("title")) or "") or "Ohne Titel",
            "artist": artist,
            "creatorInfo": creator_line(artist, en(o.get("work_date_text"))),
            "details": details_line(kind, html.unescape(o.get("materials_techniques") or "") or None),
            "url": SITE + o["path"] if o.get("path") else None,
            "imageURL": image,
        }
        records.append((0 if kind.lower() in FIRST else 1, rec))
    records.sort(key=lambda p: p[0])
    restricted, seen = [], set()
    for _, rec in records:
        if rec["id"] in seen:
            continue
        seen.add(rec["id"])
        restricted.append({**{k: v for k, v in rec.items() if v}, "_downloadURL": rec["imageURL"]})
    d.finish([], restricted, {
        "source": "MMK online collection: the public CMS JSON behind www.mmk.art/en/mmk_collection/collection",
        "endpoint": API,
        "selection": "every collection object with an image (the site doesn't say what is on view), paintings and "
                     "sculpture first",
        "imageLicense": "no open licence (© VG Bild-Kunst on most records): internal use only",
        "terms": "https://www.mmk.art/de/impressum",
    })


if __name__ == "__main__":
    run()
