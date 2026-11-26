#!/usr/bin/env python3
"""Es Baluard Museu d'Art Contemporani de Palma: its collection works on esbaluard.org.

Source: the museum's WordPress site; its collection pages (/artworks/, /obra/<id>/) come from the public WordPress
REST API https://esbaluard.org/wp-json/wp/v2/artwork (no key or login; ~710 works, ~575 with a photo). Each work
has the artist, years, technique ("work_features"), size, location/credit line, registration number, year of
incorporation, its art discipline (Pintura, Escultura, Fotografía, Vídeo, ...) and a featured image whose 1,024 px
rendition the API returns. robots.txt only disallows /wordpress/wp-admin/; one request a second.

Selection: the site doesn't say what is on view: every collection work with a photo, paintings and sculpture
first, video and audio last (all fit under 3,000).

Rights: modern and contemporary art; no licence is stated, so every work goes to restricted.json with the museum's
web image in images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/esbaluard.py
"""

import html

from common import Downloader, creator_line, details_line, query_url

MUSEUM_ID = "es-baluard"
SITE = "https://esbaluard.org"
API = SITE + "/wp-json/wp/v2/artwork"
ORDER = {"Pintura": 0, "Escultura": 0, "Cerámica": 1, "Instalación": 1, "Obra sobre papel": 2, "Arte gráfico": 2,
         "Fotografía": 2, "Libro de artista": 3, "Documento": 3, "Vídeo": 4, "Audio": 5}


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    d.max_side = 1200
    disciplines = {t["id"]: t["name"] for t in d.json(query_url(SITE + "/wp-json/wp/v2/art_discipline",
                                                                {"per_page": 100, "_fields": "id,name"}), "disciplines.json")}
    items, page = [], 1
    while True:
        batch = d.json(query_url(API, {"per_page": 100, "page": page,
                                       "_fields": "id,link,title,acf,art_discipline,thumbnail"}), f"artwork-{page:03d}.json")
        items += batch
        if len(batch) < 100:
            break
        page += 1
    print(f"{MUSEUM_ID}: {len(items)} works")
    records = []
    for item in items:
        url = (item.get("thumbnail") or {}).get("url")
        if not url:
            continue
        acf = item.get("acf") or {}
        kinds = [disciplines.get(k, "") for k in item.get("art_discipline") or []]
        artist = acf.get("author_name") or None
        number = acf.get("work_reg_num")
        records.append((min([ORDER.get(k, 2) for k in kinds] or [2]), {
            "id": f"Reg. {number}" if number else f"esbaluard-{item['id']}",
            "title": html.unescape(item["title"]["rendered"]) or "Sin título",
            "artist": artist,
            "creatorInfo": creator_line(artist, acf.get("work_years_interval") or None),
            "details": details_line(", ".join(kinds), acf.get("work_features"), acf.get("work_size"), acf.get("work_edition"),
                                    acf.get("work_duration"), acf.get("work_location")),
            "url": item.get("link") or f"{SITE}/obra/{item['id']}/",
            "imageURL": url,
            "_downloadURL": url,
        }))
    records.sort(key=lambda p: p[0])
    seen, restricted = set(), []
    for _, rec in records[:3000]:
        if rec["id"] in seen:
            rec["id"] += " (" + rec["url"].rstrip("/").rsplit("/", 1)[1] + ")"
        seen.add(rec["id"])
        restricted.append(rec)
    d.finish([], restricted, {
        "source": "esbaluard.org (the site's WordPress REST API, wp/v2/artwork)",
        "endpoint": API,
        "selection": "every collection work with a photo (the site doesn't say what is on view): paintings and sculpture "
                     "first, video and audio last",
        "imageLicense": "no licence stated: internal use only",
        "terms": SITE + "/",
    })


if __name__ == "__main__":
    run()
