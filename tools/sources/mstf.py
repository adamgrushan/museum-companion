#!/usr/bin/env python3
"""Florina Museum of Modern Art (Μουσείο Σύγχρονης Τέχνης Φλώρινας, MSTF): its collection pages on mstf.gr.

Source: the museum's WordPress site. Every collection work has a page /syllogi/<slug>/ listed in the
site's sitemap (wp-sitemap-posts-artwork-1.xml, ~530 pages). Each page gives the Greek title, artist,
category (painting, sculpture, drawing, printmaking, photography, installation), a short line with the
inventory code ("Κωδ.: Π102"), technique, date and dimensions, and the photo (about 1,000 px).
robots.txt only disallows /wp-admin/; we go at one request a second.

Selection: the site doesn't say what is on view (the museum is temporarily closed for building works),
so this takes every collection page with a photo, paintings and sculpture first (all fit under 3,000).

Rights: modern Greek art; the site states no licence, so every work goes to restricted.json with the
museum's web image in images-restricted/ for internal use only (see common.py). Texts are Greek, so
the description line goes in writeupDutch ("the museum's language").

Usage: python3 tools/sources/mstf.py
"""

import html
import re

from common import Downloader, creator_line, details_line
from sitepages import page, meta, text

MUSEUM_ID = "florina-museum-of-modern-art"
SITE = "https://www.mstf.gr"
ORDER = {"Ζωγραφική": 0, "Γλυπτική": 0, "Σχέδιο": 1, "Χαρακτική": 1, "Φωτογραφία": 2, "Εγκατάσταση-Κατασκευή": 2}


def parse(slug, body):
    title = meta(body, "og:title")
    m = re.search(r'<h1 class="short">(.*?)</h1>', body, re.S)
    if m:
        title = text(m.group(1))
    artists = re.findall(r'href="[^"]*/artwork-artists/[^"]*" rel="tag">(.*?)</a>', body)
    artist = ", ".join(dict.fromkeys(html.unescape(a).strip() for a in artists)) or None
    category = re.search(r'\?artwork-category=[^"]*" rel="tag">(.*?)</a>', body)
    category = html.unescape(category.group(1)).strip() if category else None
    m = re.search(r'<div class="post-content">(.*?)</div>', body, re.S)
    line = text(m.group(1)) if m else meta(body, "og:description")
    code = re.search(r"Κωδ\.?\s*:?\s*([^\s,]+)", line or "")
    number = code.group(1).rstrip(".") if code else None
    rest = re.sub(r"^\s*Κωδ\.?\s*:?\s*[^\s,]+\s*", "", line or "").strip() or None
    year = re.search(r"\b(1[5-9]\d\d|20[0-2]\d)\b", rest or "")
    gallery = re.search(r'id="artwork-images".*?</ul>', body, re.S)
    images = re.findall(r'<a href="([^"]+\.(?:jpe?g|png))" class="magnific-gallery-image', gallery.group(0) if gallery else "", re.I)
    image = images[0] if images else meta(body, "og:image")
    if image and "LoginLogo" in image:
        image = None
    return {
        "id": number or f"mstf-{slug}",
        "title": title or "Χωρίς τίτλο",
        "artist": artist,
        "creatorInfo": creator_line(artist, year.group(1) if year else None),
        "details": details_line(category, rest),
        "url": f"{SITE}/syllogi/{slug}/",
        "imageURL": image,
        "_category": category,
    }


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    d.max_side = 1200
    sitemap = d.get(SITE + "/wp-sitemap-posts-artwork-1.xml").decode("utf-8")
    slugs = list(dict.fromkeys(re.findall(r"<loc>https://www\.mstf\.gr/syllogi/([^/<]+)/</loc>", sitemap)))
    print(f"{MUSEUM_ID}: {len(slugs)} collection pages")
    records = []
    for n, slug in enumerate(slugs, 1):
        try:
            body = page(d, f"{SITE}/syllogi/{slug}/", "syllogi-" + slug)
        except Exception as error:
            print(f"  {slug}: {error}")
            continue
        rec = parse(slug, body)
        if rec["imageURL"]:
            records.append(rec)
        if n % 100 == 0:
            print(f"  {n}/{len(slugs)} pages")
    records.sort(key=lambda r: ORDER.get(r["_category"], 3))
    seen, restricted = set(), []
    for rec in records:
        if rec["id"] in seen:  # two pages with the same code: keep the slug-based id for the second
            rec["id"] = f"{rec['id']}-{rec['url'].rstrip('/').rsplit('/', 1)[1]}"
        seen.add(rec["id"])
        rec.pop("_category")
        restricted.append({**rec, "_downloadURL": rec["imageURL"]})
    d.finish([], restricted[:3000], {
        "source": "mstf.gr collection pages (/syllogi/<slug>/, from the site's artwork sitemap)",
        "endpoint": SITE + "/wp-sitemap-posts-artwork-1.xml",
        "selection": "every collection page with a photo (the site doesn't say what is on view; the museum is "
                     "temporarily closed for works), paintings and sculpture first",
        "imageLicense": "no licence stated: in copyright, internal use only",
        "terms": SITE + "/",
    })


if __name__ == "__main__":
    run()
