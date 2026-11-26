#!/usr/bin/env python3
"""Castello di Rivoli Museo d'Arte Contemporanea: the collection works on castellodirivoli.org.

Source: the museum's WordPress site, whose collection pages (/collezioni/, /opera/<slug>/) come from the public
WordPress REST API https://www.castellodirivoli.org/wp-json/wp/v2/opera (no key or login; ~940 works). Each work
has the artist link, "<title>, <year>", medium, dimensions and credit lines, a classification (pittura, quadro,
scultura, installazione, fotografia, video, ...) and a featured image; with _embed we get its renditions and take
"large" (1,024 px) or the next size up. robots.txt only disallows /tag/; one request a second.

Selection: the site doesn't say what is on view: every collection work with an image, paintings and sculpture
first, then installations, photography, drawings, and video/sound/performance works last (all fit under 3,000).

Rights: contemporary art; no licence is stated, so every work goes to restricted.json with the museum's web
image in images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/rivoli.py
"""

import html
import re

from common import Downloader, creator_line, details_line, query_url
from sitepages import text

MUSEUM_ID = "museo-d-arte-contemporanea-del-castello-di-rivoli"
SITE = "https://www.castellodirivoli.org"
API = SITE + "/wp-json/wp/v2/opera"
ORDER = {"pittura": 0, "quadro": 0, "scultura": 0, "installazione": 1, "tecnica mista": 1, "tessuto": 1, "tappeto": 1,
         "fotografia": 2, "disegno": 2, "video": 3, "performance": 4, "audio": 5, "opera sonora": 5}


def image_url(item):
    media = ((item.get("_embedded") or {}).get("wp:featuredmedia") or [{}])[0] or {}
    sizes = (media.get("media_details") or {}).get("sizes") or {}
    for name in ("large", "1536x1536", "medium_large", "full"):
        if sizes.get(name, {}).get("source_url"):
            return sizes[name]["source_url"]
    if media.get("source_url"):
        return media["source_url"]
    img = re.search(r'<img[^>]+src="([^"]+)"', (item.get("content") or {}).get("rendered") or "")
    return html.unescape(img.group(1)) if img else None


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    d.max_side = 1200
    classes = {t["id"]: t["name"] for t in d.json(query_url(SITE + "/wp-json/wp/v2/classificazione",
                                                            {"per_page": 100, "_fields": "id,name"}), "classificazione.json")}
    items, page = [], 1
    while True:
        batch = d.json(query_url(API, {"per_page": 100, "page": page, "_embed": "wp:featuredmedia"}), f"opera-{page:03d}.json")
        items += batch
        if len(batch) < 100:
            break
        page += 1
    print(f"{MUSEUM_ID}: {len(items)} works")
    records = []
    for item in items:
        url = image_url(item)
        if not url:
            continue
        body = (item.get("content") or {}).get("rendered") or ""
        artists = re.findall(r'data-type="mst-linkto-artist">.*?</div>', body, re.S)
        names = [text(a) for a in re.findall(r"<a [^>]*>(.*?)</a>", " ".join(artists), re.S)]
        artist = ", ".join(n for n in names if n) or None
        paras = [text(p) for p in re.findall(r'<p class="wp-block-paragraph">(.*?)</p>', body, re.S)]
        paras = [re.sub(r"\s+", " ", p) for p in paras if p]
        title = html.unescape(item["title"]["rendered"])
        date = None
        if paras and paras[0].startswith(title[:10]):
            m = re.search(r",\s*([^,]*\d{4}[^,]*)$", paras[0])
            date = m.group(1).strip() if m else None
            paras = paras[1:]
        kinds = [classes.get(c, "") for c in item.get("classificazione") or []]
        rank = min([ORDER.get(k, 2) for k in kinds] or [2])
        records.append((rank, {
            "id": f"rivoli-{item['id']}",
            "title": title or "Senza titolo",
            "artist": artist,
            "creatorInfo": creator_line(artist, date),
            "details": details_line(", ".join(kinds), *paras[:5]),
            "url": item.get("link") or f"{SITE}/opera/{item['slug']}/",
            "imageURL": url,
            "_downloadURL": url,
        }))
    records.sort(key=lambda p: p[0])
    restricted = [r for _, r in records][:3000]
    d.finish([], restricted, {
        "source": "castellodirivoli.org (the site's WordPress REST API, wp/v2/opera)",
        "endpoint": API,
        "selection": "every collection work with an image (the site doesn't say what is on view): paintings and sculpture "
                     "first, then installations, photography and drawings, video and sound works last",
        "imageLicense": "no licence stated: internal use only",
        "terms": SITE + "/",
    })


if __name__ == "__main__":
    run()
