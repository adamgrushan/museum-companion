#!/usr/bin/env python3
"""Museo de Arte Contemporáneo, Universidad de Chile (Santiago): the works pages on mac.uchile.cl.

Source: the museum's WordPress site. Every catalogued work has a page /obras/<slug>/ listed in the site's sitemap
(wp-sitemap-posts-obras-1.xml, ~300 pages; the "obras" type isn't in its REST API). Each page gives the
artist with birth and death places and years, the title, other titles, year, type (Tipología), technique,
dimensions, inventory number, photo credit, usually a Spanish essay from the MAC's catalogue raisonné, and the
photo (we take the largest rendition, up to ~1,000 px). robots.txt only disallows /wp-admin/; one request a
second.

Selection: every work page with a photo (the site doesn't say what is on view), paintings and sculpture
first; all fit under 3,000.

Rights: the photo credits read "© <artist>"; no open licence is stated, so every work goes to restricted.json
with the site's image in images-restricted/ for internal use only (see common.py). The essays are Spanish, so
they go in writeupDutch ("the museum's language").

Usage: python3 tools/sources/macchile.py
"""

import html
import re

from common import Downloader, creator_line, details_line
from sitepages import page, text

MUSEUM_ID = "santiago-museum-of-contemporary-art"
SITE = "https://mac.uchile.cl"
SITEMAP = SITE + "/wp-sitemap-posts-obras-1.xml"


def field(body, label):
    m = re.search(r"<strong>\s*%s\s*:?\s*</strong>(.*?)</p>" % re.escape(label), body, re.S)
    return text(m.group(1)) if m else None


def parse(url, body):
    m = re.search(r'<div class="post-thumbnail[^"]*">(.*?)</div>', body, re.S)
    if not m:
        return None
    tag = re.search(r"<img([^>]+)>", m.group(1))
    if not tag:
        return None
    sizes = re.findall(r"(https?://[^\s\",]+)\s+(\d+)w", html.unescape(tag.group(1)))
    src = re.search(r'\ssrc="([^"]+)"', tag.group(1))
    image = max(sizes, key=lambda s: int(s[1]))[0] if sizes else (html.unescape(src.group(1)) if src else None)
    if not image or not image.startswith("http") or "portada-coleccion" in image:  # no photo: the site's cover placeholder
        return None
    artist = text((re.search(r'<h2 class="title-single-artista[^"]*">(.*?)</h2>', body, re.S) or [None, ""])[1])
    life = text((re.search(r'<p class="nac-def[^"]*">(.*?)</p>', body, re.S) or [None, ""])[1])
    title = text((re.search(r'<h3 class="entry-title[^"]*">(.*?)</h3>', body, re.S) or [None, ""])[1])
    content = re.search(r'<div class="entry-content[^"]*">(.*?)</div>', body, re.S)
    essay = "\n\n".join(p.replace("\n", " ") for p in (text(x) for x in re.findall(r"<p[^>]*>(.*?)</p>", content.group(1), re.S))
                        if p) if content else None
    number, year = field(body, "Nº Inventario"), field(body, "Año")
    if artist and "," in artist:  # "Abarca, Agustín" -> "Agustín Abarca"
        last, first = artist.split(",", 1)
        artist = f"{first.strip()} {last.strip()}"
    return {
        "id": f"MAC {number}" if number else "mac-" + url.rstrip("/").rsplit("/", 1)[1],
        "title": title or "Sin título",
        "artist": artist,
        "creatorInfo": creator_line(f"{artist} ({life})" if artist and life else artist, year),
        "details": details_line(field(body, "Técnica"), field(body, "Dimensiones"), field(body, "Tipología"),
                                f"otros títulos: {field(body, 'Otros títulos')}" if field(body, "Otros títulos") else None,
                                field(body, "Crédito fotográfico")),
        "url": url,
        "imageURL": image,
        "writeupDutch": essay or None,
        "_downloadURL": image,
        "_type": (field(body, "Tipología") or "").lower(),
    }


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    urls = sorted(set(re.findall(r"<loc>\s*(https://mac\.uchile\.cl/obras/[^<\s]+)\s*</loc>", page(d, SITEMAP, "obras-sitemap"))))
    print(f"{MUSEUM_ID}: {len(urls)} work pages", flush=True)
    records = []
    for n, url in enumerate(urls, 1):
        try:
            record = parse(url, page(d, url, "work-" + url.rstrip("/").rsplit("/", 1)[1]))
        except Exception as error:
            print(f"  {url}: {error}", flush=True)
            continue
        if record:
            records.append(record)
        if n % 100 == 0:
            print(f"  pages {n}/{len(urls)}", flush=True)
    records.sort(key=lambda r: 0 if any(w in r["_type"] for w in ("pintura", "escultura")) else 1)
    seen, restricted = set(), []
    for record in records:
        record.pop("_type")
        if record["id"] in seen:
            record["id"] += " (" + record["url"].rstrip("/").rsplit("/", 1)[1] + ")"
        seen.add(record["id"])
        restricted.append(record)
    d.finish([], restricted, {
        "source": "mac.uchile.cl work pages (listed in the site's wp-sitemap-posts-obras-1.xml)",
        "endpoint": SITEMAP,
        "selection": "every work page with a photo (the site doesn't say what is on view), paintings and sculpture first",
        "imageLicense": "no open licence stated (photo credits '© <artist>'): internal use only",
        "terms": SITE,
    })


if __name__ == "__main__":
    run()
