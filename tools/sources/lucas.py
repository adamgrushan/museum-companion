#!/usr/bin/env python3
"""Lucas Museum of Narrative Art (Los Angeles): the artwork pages on lucasmuseum.org.

Source: the museum's site lists its published artwork pages in a sitemap (sitemap_artworks.xml, ~50 pages,
/art-and-artists/artworks/<id>). Each page's Details panel gives the artist, title, date, classification,
medium, dimensions and copyright line, followed by an English text; the photo is the page's object image
(1,000 px rendition). robots.txt allows everything; one request a second.

Selection: every artwork page with a photo (the site doesn't say which are on view).

Rights: mostly modern and contemporary works ("©<artist>" lines), no licence stated, so every work goes to
restricted.json with the site's image in images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/lucas.py
"""

import html
import re

from common import Downloader, creator_line, details_line
from sitepages import page

MUSEUM_ID = "lucas-museum-of-narrative-art"
SITE = "https://lucasmuseum.org"
SITEMAP = SITE + "/sitemap_artworks.xml"
LABELS = ("Classification", "Medium", "Dimensions", "Copyright", "Credit Line", "Object Number", "Accession Number")


def parse(url, body):
    m = re.search(r"data-ObjectDetail-background.*?url\('([^']+)'\)", body, re.S)
    if not m:
        return None
    image = html.unescape(m.group(1))
    start = body.find("data-ObjectDetail-background")
    segment = re.sub(r"<svg.*?</svg>|<script.*?</script>|<style.*?</style>", "", body[start:start + 60000], flags=re.S)
    parts = [html.unescape(p).strip() for p in re.split(r"<[^>]+>", segment)]
    parts = [re.sub(r"\s+", " ", p) for p in parts if p.strip()]
    if "Details" not in parts:
        return None
    parts = parts[parts.index("Details") + 1:]
    if parts and parts[0] == "Expand":
        parts = parts[1:]
    head = []
    while parts and parts[0] not in LABELS:
        head.append(parts.pop(0))
    fields, last = {}, None
    while parts:
        p = parts.pop(0)
        if p in LABELS:
            last = p
            fields[p] = ""
        elif last and not fields[last]:
            fields[last] = p
        elif p in ("Copy Link", "Link Copied"):
            break
    text_parts = []
    for p in parts:
        if p in ("Sign Up for Our Newsletter", "Sign up"):
            break
        if p not in ("Copy Link", "Link Copied", "Facebook", "X", "Threads"):
            text_parts.append(p)
    artist = head[0] if len(head) >= 3 else None
    title = head[1] if len(head) >= 3 else (head[0] if head else None)
    date = head[2] if len(head) >= 3 else (head[1] if len(head) == 2 else None)
    number = re.search(r"/LMmd?([\d.]+\d)", image)
    return {
        "id": "lucas-" + url.rstrip("/").rsplit("/", 1)[1],
        "title": title or "Untitled",
        "artist": artist,
        "creatorInfo": creator_line(artist, date),
        "details": details_line(fields.get("Medium"), fields.get("Dimensions"), fields.get("Classification"),
                                fields.get("Copyright")),
        "url": url,
        "imageURL": image,
        "writeup": " ".join(text_parts) or None,
        "_downloadURL": image,
    }


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    urls = sorted(set(re.findall(r"<loc>\s*(https://lucasmuseum\.org/art-and-artists/artworks/[^<\s]+)\s*</loc>",
                                 page(d, SITEMAP, "artworks-sitemap"))))
    print(f"{MUSEUM_ID}: {len(urls)} artwork pages", flush=True)
    restricted = []
    for url in urls:
        try:
            record = parse(url, page(d, url, "work-" + url.rstrip("/").rsplit("/", 1)[1]))
        except Exception as error:
            print(f"  {url}: {error}", flush=True)
            continue
        if record:
            restricted.append(record)
    d.finish([], restricted, {
        "source": "lucasmuseum.org artwork pages (listed in the site's sitemap_artworks.xml)",
        "endpoint": SITEMAP,
        "selection": "every artwork page with a photo (the site doesn't say which are on view)",
        "imageLicense": "no licence stated: internal use only",
        "terms": SITE,
    })


if __name__ == "__main__":
    run()
