#!/usr/bin/env python3
"""Long Museum (龙美术馆, Shanghai): the selected collection works on thelongmuseum.org.

Source: the museum's website. The collection section has four lists (/list-317.html traditional Chinese art,
/list-318.html "red classic" art, /list-319.html Chinese modern and contemporary art, /list-402.html foreign
modern and contemporary art; paged with ?curpage=N), ~70 works in all. Each work has an English page
/en/list-<n>/detail-<m>.html with title, artist, medium, size, date, an English text and the photo; the
Chinese list pages give the Chinese title. robots.txt only turns away YisouSpider; one request a second.

Selection: the site doesn't say what is on view: every work the museum presents online.

Rights: "© Long Museum All Rights Reserved": every work goes to restricted.json with the museum's web image
in images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/longmuseum.py
"""

import html
import re

from common import Downloader, creator_line, details_line
from sitepages import page, text

MUSEUM_ID = "long-museum"
SITE = "http://www.thelongmuseum.org"
LISTS = {"318": "Red classic art", "317": "Traditional Chinese art", "319": "Chinese modern and contemporary art",
         "402": "Foreign modern and contemporary art"}


def listing(d, number):
    """[(detail path, Chinese title)] for one list, all pages."""
    found, n = {}, 1
    while True:
        url = f"{SITE}/list-{number}.html" + (f"?curpage={n}&y=&z=" if n > 1 else "")
        body = page(d, url, f"list-{number}-{n:02d}")
        items = re.findall(r'<a href="(/list-%s/detail-\d+\.html)"[^>]*>.*?<p[^>]*>(.*?)</p>' % number, body, re.S)
        new = [(p, t) for p, t in items if p not in found]
        for p, t in new:
            found[p] = html.unescape(t).strip()
        pages = [int(x) for x in re.findall(r"curpage=(\d+)", body)]
        if not new or n >= max(pages or [1]):
            return list(found.items())
        n += 1


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    restricted = []
    for number, section in LISTS.items():
        for path, title_zh in listing(d, number):
            body = page(d, SITE + "/en" + path, "en-" + path.strip("/").replace("/", "-"))
            block = re.search(r'<div class="page-info-cp">(.*?)<div class="page-info-cp-prev-next">', body, re.S)
            if not block:
                continue
            block = block.group(1)
            img = re.search(r'<img src="(/Upload/[^"]+)"', block)
            title = re.search(r'<div class="page-info-cp-top-title">\s*<p>(.*?)</p>', block, re.S)
            artist = re.search(r"<font>(.*?)</font>", block, re.S)
            facts = re.search(r"<span>(.*?)</span>", block, re.S)
            essay = re.search(r'<div class="page-info-cp-content">(.*)', block, re.S)
            if not img:
                continue
            title = re.sub(r"\s+", " ", text(title.group(1)) or "") if title else None
            artist = re.sub(r"^Artist\s*[：:]\s*", "", text(artist.group(1)) or "") if artist else None
            facts = [l.strip() for l in (text(facts.group(1)) or "").split("\n") if l.strip()] if facts else []
            date = facts[-1] if facts and re.search(r"\d{3,4}", facts[-1]) else None
            rest = facts[:-1] if date else facts
            url = SITE + img.group(1)
            restricted.append({
                "id": "long-" + re.search(r"detail-(\d+)", path).group(1),
                "title": f"{title} ({title_zh})" if title and title_zh and title_zh != title else (title or title_zh),
                "artist": artist or None,
                "creatorInfo": creator_line(artist or None, date),
                "details": details_line(section, *rest),
                "url": SITE + "/en" + path,
                "imageURL": url,
                "writeup": text(essay.group(1)) if essay else None,
                "_downloadURL": url,
            })
    print(f"{MUSEUM_ID}: {len(restricted)} works with photos")
    d.finish([], restricted, {
        "source": "thelongmuseum.org collection pages (four lists, English work pages)",
        "endpoint": SITE + "/collection.html",
        "selection": "every work the museum presents online (the site doesn't say what is on view)",
        "imageLicense": "© Long Museum, all rights reserved: internal use only",
        "terms": SITE + "/en/",
    })


if __name__ == "__main__":
    run()
