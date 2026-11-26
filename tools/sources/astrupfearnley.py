#!/usr/bin/env python3
"""Astrup Fearnley Museet (Oslo): its artworks on afmuseet.no.

Source: the museum's WordPress site. Its "kunstverk" pages are the "artwork" post type, which the public
WordPress REST API serves at https://www.afmuseet.no/wp-json/wp/v2/artwork (no key or login; ~480 works),
with the artist and year as terms, technique, dimensions and photo credit as meta fields, and the featured
image (we take the "large" rendition, ~1,024 px). robots.txt allows everything; one request a second.

Selection: the site doesn't say what is on view: every artwork with a photo, paintings and sculpture first
(all fit under 3,000). Ids are the inventory number in the photo's file name (AF-01660) when there is one,
else "afm-<post id>".

Rights: contemporary art; no licence is stated, so every work goes to restricted.json with the museum's web
image in images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/astrupfearnley.py
"""

import html
import re

from common import Downloader, creator_line, details_line, query_url

MUSEUM_ID = "astrup-fearnley-museum-of-modern-art"
API = "https://www.afmuseet.no/wp-json/wp/v2/artwork"
PAINTING = ("olje", "akryl", "lerret", "maleri", "tempera")
SCULPTURE = ("skulptur", "bronse", "marmor", "tre", "stål", "installasjon", "objekt", "keramikk")


def items(d):
    out, page = [], 1
    while page < 100:
        batch = d.json(query_url(API, {"per_page": 100, "page": page, "_embed": "wp:featuredmedia,wp:term"}),
                       f"artwork-{page:03d}.json")
        out += batch
        if len(batch) < 100:
            return out
        page += 1
    return out


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    works = items(d)
    print(f"{MUSEUM_ID}: {len(works)} artworks")
    records = []
    for w in works:
        media = ((w.get("_embedded") or {}).get("wp:featuredmedia") or [{}])[0]
        sizes = (media.get("media_details") or {}).get("sizes") or {}
        image = next((sizes[s]["source_url"] for s in ("large", "1536x1536", "medium_large", "full") if s in sizes),
                     media.get("source_url"))
        if not image:
            continue
        terms = {}
        for group in (w.get("_embedded") or {}).get("wp:term") or []:
            for t in group:
                terms.setdefault(t.get("taxonomy"), []).append(html.unescape(t.get("name") or ""))
        meta = w.get("meta") or {}
        year = ", ".join(terms.get("artwork-year", [])) or None
        artist = ", ".join(terms.get("artist", [])) or None
        title = html.unescape(w["title"]["rendered"])
        if year and title.endswith(", " + year):
            title = title[: -len(year) - 2]
        number = re.search(r"/(AF-\d+)", image) or re.search(r"/(AF-\d+)", media.get("source_url") or "")
        technique = meta.get("afm_artwork_technique") or None
        low = (technique or "").lower()
        records.append((0 if any(x in low for x in PAINTING + SCULPTURE) else 1, {
            "id": number.group(1) if number else f"afm-{w['id']}",
            "title": title or "Uten tittel",
            "artist": artist,
            "creatorInfo": creator_line(artist, year),
            "details": details_line(technique, meta.get("afm_artwork_dimensions"),
                                    ", ".join(terms.get("artwork-category", [])) or None,
                                    meta.get("afm_artwork_copyright")),
            "url": w.get("link"),
            "imageURL": image,
        }))
    records.sort(key=lambda p: p[0])
    restricted, seen = [], set()
    for _, rec in records[:3000]:
        if rec["id"] in seen:
            rec["id"] = f"{rec['id']} ({rec['url'].rstrip('/').rsplit('/', 1)[1]})"
        seen.add(rec["id"])
        restricted.append({**{k: v for k, v in rec.items() if v}, "_downloadURL": rec["imageURL"]})
    d.finish([], restricted, {
        "source": "afmuseet.no artworks (the site's WordPress REST API, wp/v2/artwork)",
        "endpoint": API,
        "selection": "every artwork with a photo (the site doesn't say what is on view), paintings and sculpture first",
        "imageLicense": "no licence stated (contemporary art): internal use only",
        "terms": "https://www.afmuseet.no/personvern/",
    })


if __name__ == "__main__":
    run()
