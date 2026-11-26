#!/usr/bin/env python3
"""Museo Tamayo Arte Contemporáneo (Mexico City): its online collection on museotamayo.org.

Source: the museum's Webflow site. The collection list https://www.museotamayo.org/coleccion is paged
(?e1dd3215_page=N, ~24 works a page, ~32 pages) and links each work's page /coleccion/<slug>, which gives
the artist (with birth and death places and years), title and date, the Spanish translation of a foreign
title, technique and dimensions, the SIGROPAM inventory number, credit line and the photo (Webflow's
original upload, about 600-1,000 px). robots.txt is empty; we go at one request a second.

Selection: the site doesn't say what is on view: every work in the online collection with a photo,
paintings and sculpture first (all fit under 3,000).

Rights: each page says "© El artista o la fundación y/o herederos del artista" (Mexican copyright lasts
life + 100 years), so every work goes to restricted.json with the museum's web image in images-restricted/
for internal use only (see common.py).

Usage: python3 tools/sources/tamayo.py
"""

import html
import re

from common import Downloader, creator_line, details_line
from sitepages import page, meta, text

MUSEUM_ID = "museo-tamayo-arte-contemporaneo"
SITE = "https://www.museotamayo.org"
FIRST = ("pintura", "escultura")


def listing(d):
    items, n = {}, 1
    while True:
        body = page(d, f"{SITE}/coleccion?e1dd3215_page={n}", f"list-{n:03d}")
        for block in re.split(r'<div role="listitem" class="col-main-item', body)[1:]:
            slug = re.search(r'href="/coleccion/([^"]+)"', block)
            kind = re.search(r'fs-list-field="tec"[^>]*>(.*?)</div>', block)
            if slug:
                items.setdefault(slug.group(1), html.unescape(kind.group(1)).strip() if kind else "")
        total = re.search(r'w-page-count">\s*\d+\s*/\s*(\d+)', body)
        if not total or n >= int(total.group(1)):
            return items
        n += 1


def classes(body, name):
    return [text(x) for x in re.findall(r'<div class="%s[^"]*"[^>]*>(.*?)</div>' % name, body, re.S)]


def parse(slug, kind, body):
    main = body.split('class="col-ficha-info"', 1)[-1].split("EXPOSICIONES", 1)[0]
    img = re.search(r'<img src="([^"]+)"[^>]*class="col-main-img-item"', body)
    image = html.unescape(img.group(1)) if img else meta(body, "og:image")
    artist = (classes(main, "col-item-title") or [None])[0]
    dates = re.search(r'class="coll-author-dates w-clearfix">(.*?)</div></div></div>', main, re.S)
    years = re.findall(r'fecha-bio-incollection">(\d{3,4})<', dates.group(1)) if dates else []
    life = "–".join(years) if years else None
    tt = re.search(r'class="coll-title-year"><div class="w-embed">(.*?)</div>', main, re.S)
    title_line = text(tt.group(1)) if tt else None
    italic = re.search(r"<i>(.*?)</i>", tt.group(1), re.S) if tt else None
    title = text(italic.group(1)) if italic else title_line
    date = re.sub(r"^.*?,\s*", "", title_line[len(title or ""):]).strip(" ,") if title_line and title else None
    translation = re.search(r'class="coll-title-translation"><div class="w-embed">(.*?)</div>', main, re.S)
    translation = text(translation.group(1)) if translation else None
    tech = re.search(r'class="col-tecnica-texts w-richtext">(.*?)</div>', main, re.S)
    legal = re.search(r'class="col-tecnica-richtext archivo w-richtext">(.*?)</div>', main, re.S)
    legal_lines = (text(legal.group(1)) or "").split("\n") if legal else []
    number = next((re.sub(r"^SIGROPAM:?\s*", "", l).strip() for l in legal_lines if "SIGROPAM" in l), None)
    credit = next((l for l in legal_lines if "SIGROPAM" not in l and l.strip()), None)
    if not title:
        og = meta(body, "og:title") or ""
        title = og.split(" - ", 1)[-1] or None
    return {
        "id": f"SIGROPAM {number}" if number else f"tamayo-{slug}",
        "title": title or "Sin título",
        "artist": artist,
        "creatorInfo": creator_line(f"{artist} ({life})" if artist and life else artist, date or None),
        "details": details_line(kind, (text(tech.group(1)) or "").replace("\n", "; ") if tech else None,
                                f"[{translation.strip('[]')}]" if translation else None, credit),
        "url": f"{SITE}/coleccion/{slug}",
        "imageURL": image,
    }


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    d.max_side = 1200
    items = listing(d)
    print(f"{MUSEUM_ID}: {len(items)} works in the online collection")
    ordered = sorted(items.items(), key=lambda p: 0 if p[1].lower() in FIRST else 1)
    restricted, seen = [], set()
    for n, (slug, kind) in enumerate(ordered, 1):
        try:
            body = page(d, f"{SITE}/coleccion/{slug}", "work-" + slug)
        except Exception as error:
            print(f"  {slug}: {error}")
            continue
        rec = parse(slug, kind, body)
        if not rec["imageURL"]:
            continue
        if rec["id"] in seen:
            rec["id"] = f"{rec['id']} ({slug})"
        seen.add(rec["id"])
        restricted.append({**rec, "_downloadURL": rec["imageURL"]})
        if n % 100 == 0:
            print(f"  {n}/{len(ordered)} pages")
    d.finish([], restricted[:3000], {
        "source": "museotamayo.org collection pages (/coleccion list and /coleccion/<slug>)",
        "endpoint": SITE + "/coleccion",
        "selection": "every work in the online collection with a photo (the site doesn't say what is on view), "
                     "paintings and sculpture first",
        "imageLicense": "© the artist or heirs (as each page says): internal use only",
        "terms": SITE + "/coleccion",
    })


if __name__ == "__main__":
    run()
