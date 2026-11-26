#!/usr/bin/env python3
"""Sainsbury Centre (Sainsbury Museum and Art Centre, University of East Anglia, Norwich): works on display.

Source: the museum's WordPress site. Every collection object has a page /art-and-objects/<slug>/ listed in the
site's sitemaps (art-and-objects-sitemap.xml ... sitemap5.xml, ~4,100 pages). Each page says "On display" or
"Not on display" and gives title, artist/maker, date, object type, materials, measurements, accession number,
period, production place, credit and copyright lines, the "Life Story" text, and the photos (S3-hosted, ~700-1,000
px). The site's own on-display search uses query strings robots.txt disallows (/*?s=, /*aos=), so we read the
object pages (allowed) at one request a second and keep only their fields.

Selection: works the page marks "On display" (onView true), paintings and sculpture first, at most 3,000.

Rights: no open licence is stated (pages carry copyright lines for modern works), so every work goes to
restricted.json with the museum's web image in images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/sainsbury.py
"""

import json
import os
import re
import sys

from common import Downloader, creator_line, details_line
from sitepages import meta, text

MUSEUM_ID = "sainsbury-centre"
SITE = "https://sainsburymuseum.com"
SITEMAPS = ["art-and-objects-sitemap.xml"] + [f"art-and-objects-sitemap{n}.xml" for n in range(2, 6)]
FIRST = ("painting", "sculpture", "figure", "head", "mask", "relief", "bust", "statue")


def fields(body):
    facts = re.search(r'<div class="facts-and-figures">(.*?)</div>', body, re.S)
    out = {"onDisplay": None}
    if facts:
        status = re.search(r'font-weight:bold;">\s*(.*?)\s*</p>', facts.group(1), re.S)
        out["onDisplay"] = (text(status.group(1)) or "").lower() == "on display" if status else None
        for label, value in re.findall(r"<strong>\s*(.*?)\s*:?\s*</strong>(.*?)</p>", facts.group(1), re.S):
            out[text(label).rstrip(":").strip()] = text(value)
    img = re.search(r'<img[^>]+src="([^"]+)"[^>]+class="attachment-adlib_featured_uncropped', body)
    out["image"] = img.group(1) if img else meta(body, "og:image")
    story = re.search(r'<div class="main-single-object-content">(.*?)(?:Read More|Provenance|<div class="facts-and-figures")', body, re.S)
    story = text(re.sub(r"<(a|button)[^>]*>.*?</\1>", "", story.group(1), flags=re.S)) if story else None
    out["story"] = story[:4000] if story else None
    return out


def record(d, slug):
    path = os.path.join(d.cache, "obj", slug[:150] + ".json")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    body = d.get(f"{SITE}/art-and-objects/{slug}/").decode("utf-8", "replace")
    out = fields(body)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".part", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)
    os.replace(path + ".part", path)
    return out


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    slugs = []
    for name in SITEMAPS:
        xml = d.get(f"{SITE}/{name}").decode("utf-8")
        slugs += re.findall(r"<loc>https://sainsburymuseum\.com/art-and-objects/([^/<]+)/</loc>", xml)
    slugs = list(dict.fromkeys(slugs))
    print(f"{MUSEUM_ID}: {len(slugs)} object pages")
    shown = []
    for n, slug in enumerate(slugs, 1):
        try:
            rec = record(d, slug)
        except Exception as error:
            print(f"  {slug}: {error}", file=sys.stderr)
            continue
        if rec.get("onDisplay") and rec.get("image"):
            shown.append((slug, rec))
        if n % 250 == 0:
            print(f"  {n}/{len(slugs)} pages, {len(shown)} on display with a photo", flush=True)
    kind = lambda r: " ".join(filter(None, (r.get("Object Type"), r.get("Materials")))).lower()
    shown.sort(key=lambda p: 0 if any(w in kind(p[1]) for w in FIRST) else 1)
    restricted, seen = [], set()
    for slug, rec in shown[:3000]:
        number = rec.get("Accession Number") or f"sainsbury-{slug}"
        if number in seen:
            number = f"{number} ({slug})"
        seen.add(number)
        artist = rec.get("Artist/Maker")
        restricted.append({
            "id": number,
            "title": rec.get("Title/Description") or "Untitled",
            "artist": artist,
            "creatorInfo": creator_line(artist, rec.get("Born") or rec.get("Historic Period")),
            "details": details_line(rec.get("Object Type"), rec.get("Materials"), rec.get("Measurements"),
                                    rec.get("Production Place"), rec.get("Credit Line")),
            "url": f"{SITE}/art-and-objects/{slug}/",
            "imageURL": rec["image"],
            "onView": True,
            "writeup": rec.get("story"),
            "_downloadURL": rec["image"],
        })
    d.finish([], restricted, {
        "source": "sainsburymuseum.com object pages (/art-and-objects/<slug>/, from the site's sitemaps)",
        "endpoint": SITE + "/art-and-objects-sitemap.xml",
        "selection": "objects the page marks 'On display', with a photo; paintings and sculpture first",
        "imageLicense": "no open licence stated (copyright lines on modern works): internal use only",
        "terms": SITE + "/",
    })


if __name__ == "__main__":
    run()
