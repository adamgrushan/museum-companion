#!/usr/bin/env python3
"""Mudam Luxembourg (Musée d'Art Moderne Grand-Duc Jean): its collection pages on mudam.com.

Source: the museum's Craft CMS site. https://www.mudam.com/explore/collection has a "Currently on display"
list (~14 works, mostly site-specific pieces in the building) and an artists A–Z linking ~470 artist pages
/collection/<artist>. Each artist page lists that artist's works in the collection: title, artist, date, a
French caption block (medium, dimensions, credit line, acquisition, ©), an English text on some, and the
photo (the "_huge" WebP rendition on the site's CloudFront, converted to JPEG and shrunk to 1,200 px).
robots.txt only disallows /cpresources/, /vendor/ and /cache/; one request a second.

Selection: the works "Currently on display" (onView true), then every other collection work with a photo,
paintings and sculpture first (all fit under 3,000). The site doesn't give inventory numbers, so ids are
"mudam-<image asset id>".

Rights: contemporary art; each caption carries a "©" line, so every work goes to restricted.json with the
museum's web image in images-restricted/ for internal use only (see common.py). The captions are French and
stay in details.

Usage: python3 tools/sources/mudam.py
"""

import html
import json
import os
import re
import subprocess

from common import Downloader, creator_line, details_line
from sitepages import page, text

MUSEUM_ID = "mudam"
SITE = "https://www.mudam.com"
LIST = SITE + "/explore/collection"
PAINTING = ("huile", "acrylique", "toile", "peinture", "tempera", "gouache")
SCULPTURE = ("bronze", "marbre", "bois", "acier", "sculpture", "installation", "pierre", "céramique", "métal")


class Mudam(Downloader):
    def image(self, url, object_number, folder="images"):
        relative = super().image(url, object_number, folder)
        if relative:  # the site only serves full-size WebP renditions: shrink the converted JPEG
            path = os.path.join(self.dir, relative)
            if os.path.getsize(path) > 500_000:
                subprocess.run(["sips", "-Z", "1200", path], capture_output=True)
        return relative


def norm(s):
    return re.sub(r"\W+", " ", (s or "").lower()).strip()


def on_display(body):
    seg = body[body.find("Currently on display"):]
    seg = seg[:seg.find("Artists A–Z")] if "Artists A–Z" in seg else seg[:200000]
    shown = set()
    for href, label in re.findall(r'<a class="grid__link" href="([^"]+)" aria-label="([^"]+)"', seg):
        shown.add((href.rstrip("/").rsplit("/", 1)[1], norm(html.unescape(label))))
    return shown


def artists(body):
    slugs = []
    for href in re.findall(r'href="https://www\.mudam\.com/collection/([^"/]+)"', body):
        if href not in slugs:
            slugs.append(href)
    return slugs


def works(slug, body):
    out = []
    for block in body.split('<div class="artist__related-item">')[1:]:
        block = block.split("</td>", 1)[0]
        lightbox = re.search(r"\$store\.lightbox\.open\((\{.*?\})\)", block)
        if not lightbox:
            continue
        info = json.loads(html.unescape(lightbox.group(1)))
        src = info.get("src") or ""
        if info.get("type") != "image" or not src:
            continue
        asset = re.search(r"/(\d+)/[^/]+$", src)
        tail = block.split("</figure>", 1)[-1]
        lines = [l for l in (text(re.sub(r"</?p>", "\n", tail)) or "").split("\n") if l.strip()]
        # lines: title, artist, date, then the caption lines (medium, dimensions, credit, acquisition, ©)
        title = lines[0] if lines else None
        artist = lines[1] if len(lines) > 1 else None
        date = lines[2] if len(lines) > 2 and re.search(r"\d{4}", lines[2]) else None
        caption = lines[3:] if date else lines[2:]
        out.append({
            "id": f"mudam-{asset.group(1)}" if asset else f"mudam-{slug}-{len(out) + 1}",
            "title": title or "Sans titre",
            "artist": artist,
            "creatorInfo": creator_line(artist, date),
            "details": details_line(*caption),
            "url": f"{SITE}/collection/{slug}",
            "imageURL": src,
            "_label": norm(" ".join(lines)),
        })
    writeup = re.search(r'<div class="module theText[^"]*"[^>]*>(.*?)</div>', body, re.S)
    if writeup and len(out) == 1:  # the page's text is about the artist's work in the collection
        out[0]["writeup"] = text(writeup.group(1))
    return out


def run():
    d = Mudam(MUSEUM_ID, delay=1.0, workers=1)
    index = page(d, LIST, "collection")
    shown = on_display(index)
    slugs = artists(index)
    print(f"{MUSEUM_ID}: {len(slugs)} artist pages, {len(shown)} works on display")
    records = []
    for n, slug in enumerate(slugs, 1):
        try:
            body = page(d, f"{SITE}/collection/{slug}", "artist-" + slug)
        except Exception as error:
            print(f"  {slug}: {error}")
            continue
        for rec in works(slug, body):
            label = rec.pop("_label")
            rec["onView"] = any(s == slug and (label[:40] in l or l.startswith(norm(rec["artist"]) + " " + norm(rec["title"])))
                                for s, l in shown) or None
            low = (rec["details"] or "").lower()
            rank = 0 if rec["onView"] else (1 if any(w in low for w in PAINTING + SCULPTURE) else 2)
            records.append((rank, rec))
        if n % 100 == 0:
            print(f"  {n}/{len(slugs)} artist pages, {len(records)} works")
    records.sort(key=lambda p: p[0])
    restricted, seen = [], set()
    for _, rec in records[:3000]:
        if rec["id"] in seen:
            continue
        seen.add(rec["id"])
        restricted.append({**{k: v for k, v in rec.items() if v is not None}, "_downloadURL": rec["imageURL"]})
    print(f"{MUSEUM_ID}: {sum(1 for r in restricted if r.get('onView'))} matched as on display")
    d.finish([], restricted, {
        "source": "mudam.com collection pages (/explore/collection and the artist pages /collection/<artist>)",
        "endpoint": LIST,
        "selection": "the works 'Currently on display' (onView), then every other collection work with a photo, "
                     "paintings and sculpture first",
        "imageLicense": "© the artists (as each caption says): internal use only",
        "terms": SITE + "/privacy-policy",
    })


if __name__ == "__main__":
    run()
