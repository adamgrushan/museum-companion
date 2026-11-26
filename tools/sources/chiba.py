#!/usr/bin/env python3
"""Chiba Prefectural Museum of Art (千葉県立美術館): "100 Selected Works from the Collection".

Source: the museum's collection page (chiba-muse.or.jp/ART/collection/) links its 100-works site
https://collection100.chibi-archive.jp/ (robots.txt: allow all). Each work has an English page
/en/collection/<1-100>/ with the category, artist and life dates, title, date, medium, size, an English essay
and the photo (/im_small/<n>_1.jpg, ~600 px, the largest the site serves); the Japanese title comes from the
photo's alt text. One request a second.

Selection: the site doesn't say what is on view: the museum's 100 selected works, paintings and sculpture first.

Rights: no licence is stated, so every work goes to restricted.json with the museum's web image in
images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/chiba.py
"""

import re

from common import Downloader, creator_line, details_line
from sitepages import page, text

MUSEUM_ID = "chiba-prefectural-museum-of-art"
SITE = "https://collection100.chibi-archive.jp"
FIRST = ("japanese-style painting", "western-style painting", "sculpture", "oil painting")


def japanese_title(alt):
    """'《{木華開耶姫|このはなさくやひめ}》 1' -> '木華開耶姫' (ruby readings dropped)."""
    m = re.search(r"《(.*?)》", alt or "")
    if not m:
        return None
    return re.sub(r"\{([^|}]*)\|[^}]*\}", r"\1", m.group(1)) or None


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    records = []
    for n in range(1, 101):
        try:
            body = page(d, f"{SITE}/en/collection/{n}/", f"en-{n:03d}")
        except Exception as error:
            print(f"  {n}: {error}")
            continue
        main = body.split("<main", 1)[-1]
        category = re.search(r'<p class="text-sm text-gray-500 mb-2">(.*?)</p>', main)
        artist = re.search(r'<p class="-mt-6 text-lg text-gray-700">(.*?)</p>\s*(?:<p class="mt-2 text-xs">(.*?)</p>)?', main)
        title = re.search(r"<h1[^>]*>(.*?)</h1>(.*?)<p class=\"mt-4", main, re.S)
        facts = re.findall(r'<p class="mt-2 text-xs">(.*?)</p>', title.group(2)) if title else []
        essay = re.search(r'whitespace-pre-line">(.*?)</div>', main, re.S)
        img = re.search(r'<img src="(/im_small/[^"]+)" alt="([^"]*)"', body)
        if not img or not title:
            continue
        cat = text(category.group(1)) if category else None
        name = text(artist.group(1)) if artist else None
        life = text(artist.group(2)) if artist and artist.group(2) else None
        title_en = text(title.group(1))
        title_ja = japanese_title(img.group(2))
        url = SITE + img.group(1)
        records.append(((cat or "").lower() not in FIRST, {
            "id": f"chiba100-{n:03d}",
            "title": f"{title_en} ({title_ja})" if title_ja and title_ja != title_en else title_en,
            "artist": name,
            "creatorInfo": creator_line(f"{name} ({life})" if name and life else name, text(facts[0]) if facts else None),
            "details": details_line(cat, *[text(f) for f in facts[1:]]),
            "url": f"{SITE}/en/collection/{n}/",
            "imageURL": url,
            "writeup": text(essay.group(1)) if essay else None,
            "_downloadURL": url,
        }))
    records.sort(key=lambda p: p[0])
    restricted = [r for _, r in records]
    print(f"{MUSEUM_ID}: {len(restricted)} works")
    d.finish([], restricted, {
        "source": "collection100.chibi-archive.jp (the museum's 100 Selected Works site, English pages)",
        "endpoint": SITE + "/en/collection/",
        "selection": "the museum's 100 selected collection works (the site doesn't say what is on view)",
        "imageLicense": "no licence stated: internal use only",
        "terms": "https://www.chiba-muse.or.jp/ART/",
    })


if __name__ == "__main__":
    run()
