#!/usr/bin/env python3
"""Kagoshima City Museum of Art (鹿児島市立美術館): the main collection works on its English collection page.

Source: https://www.city.kagoshima.lg.jp/artmuseum/collection-english.html (the city's site; robots.txt only
disallows /kojisotatsu/). One page lists the museum's main collection works (local artists, the Sakurajima
collection, Western art) with artist and life dates, English title, date, medium, size, an English note and a
small photo (/artmuseum/images/..., 200-460 px: the largest the site has). One request a second.

Selection: the site doesn't say what is on view: the main collection works the museum presents online.

Rights: the Japanese pages say unauthorised copying of the images is prohibited, so every work goes to
restricted.json with the museum's web image in images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/kagoshima.py
"""

import re

from common import Downloader, creator_line, details_line
from sitepages import page, text

MUSEUM_ID = "kagoshima-city-museum-of-art"
SITE = "https://www.city.kagoshima.lg.jp"
URL = SITE + "/artmuseum/collection-english.html"


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    body = page(d, URL, "collection-english")
    main = body.split('id="tmp_contents"', 1)[-1]
    restricted, section, group, artist = [], None, None, None
    # walk the headings: h1 = section, h2 = medium group, h3 = artist, h4 = title, date; then <p>s until the next heading
    for m in re.finditer(r"<h([1-4])>(.*?)</h\1>(.*?)(?=<h[1-4]>|$)", main, re.S):
        level, heading, rest = int(m.group(1)), text(m.group(2)), m.group(3)
        if level == 1:
            section = re.sub(r"\s+", " ", heading or "").strip()
        elif level == 2:
            group = heading
        elif level == 3:
            artist = heading
        elif level == 4:
            title_m = re.search(r"<strong>(.*?)</strong>\s*,?\s*(.*)", m.group(2), re.S)
            title = text(title_m.group(1)) if title_m else heading
            date = text(title_m.group(2)) if title_m else None
            img = re.search(r'<img[^>]+src="(/artmuseum/images/[^"]+)"', rest)
            paras = [text(p) for p in re.findall(r"<p>(.*?)</p>", rest, re.S)]
            paras = [p for p in paras if p and p != "\xa0"]
            note = next((p for p in paras if len(p) > 120), None)
            facts = [p for p in paras if p is not note and len(p) <= 120]
            if not img:
                continue
            url = SITE + img.group(1)
            name = re.sub(r"[（(].*", "", artist or "").strip()
            life = re.search(r"[（(](.*?)[）)]", artist or "")
            restricted.append({
                "id": "kagoshima-" + re.sub(r"\W+", "-", img.group(1).rsplit("/", 1)[1].rsplit(".", 1)[0]),
                "title": title,
                "artist": name or None,
                "creatorInfo": creator_line(f"{name} ({life.group(1).replace('～', '–')})" if life else name, date),
                "details": details_line(section, group, *facts),
                "url": URL,
                "imageURL": url,
                "writeup": note,
                "_downloadURL": url,
            })
    print(f"{MUSEUM_ID}: {len(restricted)} works")
    d.finish([], restricted, {
        "source": "city.kagoshima.lg.jp/artmuseum/collection-english.html (the museum's main collection page)",
        "endpoint": URL,
        "selection": "the main collection works the museum presents online (the site doesn't say what is on view)",
        "imageLicense": "unauthorised copying prohibited (Japanese pages): internal use only",
        "terms": SITE + "/artmuseum/sitepolicy.html",
    })


if __name__ == "__main__":
    run()
