#!/usr/bin/env python3
"""Tochigi Prefectural Museum of Fine Arts (栃木県立美術館): the collection highlights on its website.

Source: www.art.pref.tochigi.lg.jp/collection/ (static pages). The title index /collection/title/index.html
lists the ~90 works the museum presents online; each work page /collection/title/<nnnn>.html gives the
Japanese title with English, Chinese and Korean versions, the artist (with a romanised name), date, medium
and size, a one-line comment in four languages, a Japanese essay, and the photo (images/<nnnn>.jpg).
robots.txt only disallows /testsite/; one request a second.

Selection: the site doesn't say what is on view: every work presented online (all have a photo).

Rights: no licence is stated for the photos, so every work goes to restricted.json with the museum's web
image in images-restricted/ for internal use only (see common.py). The English one-line comment goes in
writeup; the Japanese essay in writeupDutch ("the museum's language").

Usage: python3 tools/sources/tochigi.py
"""

import re

from common import Downloader, creator_line, details_line
from sitepages import page, text

MUSEUM_ID = "tochigi-prefectural-museum-of-fine-arts"
BASE = "https://www.art.pref.tochigi.lg.jp/collection/title/"


def editable(body, name):
    m = re.search(r'InstanceBeginEditable name="%s" -->(.*?)<!-- InstanceEndEditable' % name, body, re.S)
    return m.group(1) if m else None


def lines(fragment):
    return [l.strip() for l in (text(fragment) or "").split("\n") if l.strip()]


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    index = page(d, BASE + "index.html", "title-index")
    rows = re.findall(r'<td[^>]*><a href="(\d+)\.html">[^<]*</a></td>\s*<td[^>]*>[^<]*</td>\s*<td[^>]*>[^<]*</td>\s*<td[^>]*>([^<]*)</td>', index)
    numbers = list(dict.fromkeys(re.findall(r'href="(\d+)\.html"', index)))
    kinds = dict(rows)
    print(f"{MUSEUM_ID}: {len(numbers)} works online")
    order = {"油彩画等": 0, "日本画": 0, "彫刻・立体": 0}
    numbers.sort(key=lambda n: order.get(text(kinds.get(n)) or "", 1))
    restricted = []
    for number in numbers:
        try:
            body = page(d, f"{BASE}{number}.html", "work-" + number)
        except Exception as error:
            print(f"  {number}: {error}")
            continue
        img = re.search(r'<img src="(images/[^"]+)"', editable(body, "image") or "")
        if not img:
            continue
        title_ja = text(editable(body, "title_main"))
        title_sub = lines(editable(body, "title_sub"))
        artist_ja = text(editable(body, "name_main"))
        artist_sub = lines(editable(body, "name_sub"))
        etc = lines(editable(body, "etc"))
        comment_sub = lines(editable(body, "comment_sub"))
        essay = text(editable(body, "text"))
        title = title_sub[0] if title_sub and title_sub[0].isascii() else title_ja
        artist_en = artist_sub[0] if artist_sub and artist_sub[0].isascii() else None
        if artist_en and "," in artist_en:  # "WILSON, Richard" -> "Richard Wilson"
            last, first = [p.strip() for p in artist_en.split(",", 1)]
            artist_en = f"{first} {last.title() if last.isupper() else last}"
        artist = artist_en or artist_ja
        if artist_en and artist_ja:
            artist = f"{artist_en} ({artist_ja})"
        date = etc[0] if etc else None
        url = BASE + img.group(1)
        restricted.append({
            "id": f"tochigi-{number}",
            "title": f"{title} ({title_ja})" if title_ja and title != title_ja else title,
            "artist": artist,
            "creatorInfo": creator_line(artist, date),
            "details": details_line(text(kinds.get(number)), *etc[1:]),
            "url": f"{BASE}{number}.html",
            "imageURL": url,
            "writeup": comment_sub[0] if comment_sub and comment_sub[0].isascii() else None,
            "writeupDutch": essay,
            "_downloadURL": url,
        })
    d.finish([], restricted, {
        "source": "art.pref.tochigi.lg.jp collection pages (/collection/title/)",
        "endpoint": BASE + "index.html",
        "selection": "every work the museum presents online (the site doesn't say what is on view)",
        "imageLicense": "no licence stated: internal use only",
        "terms": "https://www.art.pref.tochigi.lg.jp/terms/index.html",
    })


if __name__ == "__main__":
    run()
