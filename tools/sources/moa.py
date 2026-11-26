#!/usr/bin/env python3
"""MOA Museum of Art (Atami): its collection pages on moaart.or.jp.

Source: the museum's WordPress site, English version. The collection list https://www.moaart.or.jp/en/collections/
is paged (/page/N/, ~10 pages, ~240 works) and links each work's page /en/collections/<number>/, which gives the
English title, an English text, artist, period, materials and techniques, size, and the photos (the site's own
renditions, ~600 px wide; we keep the first). robots.txt only disallows /wp-admin/ and a temporary uploads
folder; one request a second.

Selection: the site doesn't say what is on view: every work in the online collection with a photo, paintings
(including scrolls, screens and prints) first (all fit under 3,000).

Rights: no licence is stated for the photos (most works are pre-modern Japanese art, some National Treasures),
so every work goes to restricted.json with the museum's web image in images-restricted/ for internal use only
(see common.py).

Usage: python3 tools/sources/moa.py
"""

import html
import re

from common import Downloader, creator_line, details_line
from sitepages import page, text

MUSEUM_ID = "moa-museum-of-art"
SITE = "https://www.moaart.or.jp"
LIST = SITE + "/en/collections/"
PAINTING = ("ink", "color on", "colour on", "paper", "silk", "scroll", "screen", "woodblock", "painting")


def listing(d):
    slugs, n = [], 1
    while n < 60:
        try:
            body = page(d, LIST if n == 1 else f"{LIST}page/{n}/", f"list-{n:03d}")
        except Exception:  # past the last page: 404
            return slugs
        new = [s for s in re.findall(r'href="https://www\.moaart\.or\.jp/en/collections/([0-9A-Za-z_-]+)/"', body)
               if s != "page" and s not in slugs]
        if not new:
            return slugs
        slugs += list(dict.fromkeys(new))
        n += 1
    return slugs


def parse(slug, body):
    article = body[body.find('<article id="article-collection">'):]
    title = re.search(r"<h1[^>]*>(.*?)</h1>", article, re.S)
    image = re.search(r'<noscript><img src="(https://www\.moaart\.or\.jp/wp-content/uploads/[^"]+)"', article)
    box = re.search(r'<div class="c-textbox is-wysiwyg[^"]*">(.*?)</div>', article, re.S)
    writeup = text(html.unescape(box.group(1))) if box else None  # the text is HTML-escaped twice
    rows = {text(k): text(v) for k, v in re.findall(r'<th scope="row"[^>]*>(.*?)</th>\s*<td[^>]*>(.*?)</td>', article, re.S)}
    artist = re.sub(r"^(By|Attributed to)\s+", "", rows.get("Artist") or "") or None
    return rows.get("Materials and Techniques") or "", {
        "id": f"moa-{slug}",
        "title": text(title.group(1)) if title else "Untitled",
        "artist": artist,
        "creatorInfo": creator_line(artist, rows.get("Period")),
        "details": details_line(rows.get("Materials and Techniques"), rows.get("Size"),
                                *(f"{k}: {v}" for k, v in rows.items()
                                  if k not in ("Artist", "Period", "Materials and Techniques", "Size") and v)),
        "url": f"{LIST}{slug}/",
        "imageURL": html.unescape(image.group(1)) if image else None,
        "writeup": writeup,
    }


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    slugs = listing(d)
    print(f"{MUSEUM_ID}: {len(slugs)} works in the online collection")
    records = []
    for slug in slugs:
        try:
            body = page(d, f"{LIST}{slug}/", "work-" + slug)
        except Exception as error:
            print(f"  {slug}: {error}")
            continue
        technique, rec = parse(slug, body)
        if rec["imageURL"]:
            records.append((0 if any(w in technique.lower() for w in PAINTING) else 1, rec))
    records.sort(key=lambda p: p[0])
    restricted = [{**{k: v for k, v in rec.items() if v}, "_downloadURL": rec["imageURL"]} for _, rec in records[:3000]]
    d.finish([], restricted, {
        "source": "moaart.or.jp collection pages, English version (/en/collections/ list and work pages)",
        "endpoint": LIST,
        "selection": "every work in the online collection with a photo (the site doesn't say what is on view), "
                     "paintings, scrolls, screens and prints first",
        "imageLicense": "no licence stated: internal use only",
        "terms": SITE + "/en/privacy-policy/",
    })


if __name__ == "__main__":
    run()
