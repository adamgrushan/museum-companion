#!/usr/bin/env python3
"""Museo de Arte Moderno de Medellín (MAMM): its "Colección Digital MAMM".

Source: elmamm.org (WordPress; its REST API needs a login, so we don't use it). The site's obra sitemaps
(obra-sitemap.xml ... obra-sitemap4.xml, ~3,000 pages /coleccion-mamm/obra/<slug>/) list the digital collection;
each page gives the artist, title, date, technique, dimensions, inventory number, year and kind of acquisition,
and the photo (the full upload, ~1,000-1,300 px, shrunk to 1,200 px). robots.txt only disallows /cms/wp-admin/;
one request a second; we keep only each page's fields.

Selection: the site doesn't say what is on view: works with a photo, paintings and sculpture first, at most 3,000.

Rights: modern and contemporary Colombian art; no licence is stated, so every work goes to restricted.json with the
museum's web image in images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/mamm.py
"""

import json
import os
import re
import sys

from common import Downloader, creator_line, details_line
from sitepages import text

MUSEUM_ID = "medellin-museum-of-modern-art"
SITE = "https://www.elmamm.org"
PAINT = ("óleo", "oleo", "acrílico", "acrilico", "temple", "sobre lienzo", "sobre tela", "sobre madera")
SOLID = ("bronce", "madera", "hierro", "acero", "mármol", "cerámica", "escultura", "resina", "piedra", "instalación")


def fields(body):
    title = re.search(r"<h1>(.*?)</h1>", body, re.S)
    img = re.search(r'<img[^>]+class="slider-gallery-(?:thumb|full)"\s+src="([^"]+)"', body)
    caption = re.search(r'<div class="data-gallery">\s*<p>(.*?)<strong>', body, re.S)
    date = re.search(r'<div class="date">\s*<p>(.*?)</p>', body, re.S)
    data = re.search(r'<section class="collection-work-data">(.*?)</section>', body, re.S)
    rows = {text(k).rstrip(":"): text(v) for k, v in re.findall(r"<strong>(.*?)</strong>(.*?)</p>", data.group(1), re.S)} if data else {}
    return {"title": text(title.group(1)) if title else None,
            "artist": (text(caption.group(1)) or "").strip(" ,") or None if caption else None,
            "date": text(date.group(1)) if date else None,
            "image": img.group(1) if img else None, "rows": rows}


def record(d, slug):
    path = os.path.join(d.cache, "obra", slug[:150] + ".json")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    body = d.get(f"{SITE}/coleccion-mamm/obra/{slug}/").decode("utf-8", "replace")
    out = fields(body)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".part", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)
    os.replace(path + ".part", path)
    return out


def rank(rec):
    t = (rec["rows"].get("Técnica") or "").lower()
    return 0 if any(w in t for w in PAINT + SOLID) else 1


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    d.max_side = 1200
    slugs = []
    for name in ("obra-sitemap.xml", "obra-sitemap2.xml", "obra-sitemap3.xml", "obra-sitemap4.xml", "obra-sitemap5.xml"):
        try:
            xml = d.get(f"{SITE}/{name}").decode("utf-8")
        except Exception:
            break
        slugs += re.findall(r"<loc>https://www\.elmamm\.org/coleccion-mamm/obra/([^/<]+)/</loc>", xml)
    slugs = list(dict.fromkeys(slugs))
    print(f"{MUSEUM_ID}: {len(slugs)} work pages", flush=True)
    records = []
    for n, slug in enumerate(slugs, 1):
        try:
            rec = record(d, slug)
        except Exception as error:
            print(f"  {slug}: {error}", file=sys.stderr)
            continue
        if rec.get("image"):
            records.append((slug, rec))
        if n % 250 == 0:
            print(f"  {n}/{len(slugs)} pages", flush=True)
    records.sort(key=lambda p: rank(p[1]))
    restricted, seen = [], set()
    for slug, rec in records[:3000]:
        r = rec["rows"]
        number = r.get("N° inventario")
        number = f"Inv. {number}" if number else f"mamm-{slug}"
        if number in seen:
            number = f"{number} ({slug})"
        seen.add(number)
        restricted.append({
            "id": number,
            "title": rec.get("title") or "Sin título",
            "artist": rec.get("artist"),
            "creatorInfo": creator_line(rec.get("artist"), rec.get("date")),
            "details": details_line(r.get("Técnica"), r.get("Dimensiones"), r.get("Tipo de adquisición")),
            "url": f"{SITE}/coleccion-mamm/obra/{slug}/",
            "imageURL": rec["image"],
            "_downloadURL": rec["image"],
        })
    d.finish([], restricted, {
        "source": "elmamm.org Colección Digital MAMM (work pages from the site's obra sitemaps)",
        "endpoint": SITE + "/obra-sitemap.xml",
        "selection": "the site doesn't say what is on view: works with a photo, paintings and sculpture first, at most 3,000",
        "imageLicense": "no licence stated: internal use only",
        "terms": SITE + "/",
    })


if __name__ == "__main__":
    run()
