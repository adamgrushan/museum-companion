#!/usr/bin/env python3
"""Yokohama Museum of Art: its collection search (inventory.yokohama.art.museum, English pages under /eng/).

Source: the search's own HTML pages, no key or login. The list view
/eng/?at=s/search&s_v=1&s_c[]=<field>&mode=list (40 works a page) filtered to "works whose large image can be
viewed" (s_v=1, ~5,700 works) gives each work's page /eng/<id>; the work page gives the English and Japanese
titles, artist with birth and death years, date, technique, dimensions, donor, category, inventory number,
often a curator's English commentary, and the large image (art_images/<n>/<id>l.jpg, shrunk to 1,200 px
here). The site has no robots.txt (404); one request a second.

Selection: the site doesn't say what is on view. Every work with a large image in these fields, in this order:
Nihonga, oil and other paintings (Japanese, foreign, unknown), sculpture, watercolours and drawings, prints,
crafts, then photography.

Rights: the site's terms say large images are shown only for works out of copyright or with the rights
holder's permission, but state no open licence, so every work goes to restricted.json with the large image
in images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/yokohama.py
"""

import html
import os
import re

from common import Downloader, creator_line, details_line
from sitepages import page, text

MUSEUM_ID = "yokohama-museum-of-art"
SITE = "https://inventory.yokohama.art.museum"
LIST = SITE + "/eng/index.php?at=s/search&s_word=&s_v=1&s_c%5B%5D={field}&mode=list&page={page}"
# search field codes, in the order we take them
FIELDS = [("5", "Nihonga"), ("8", "oil and other paintings, Japanese artists"),
          ("7", "oil and other paintings, foreign artists"), ("99", "oil and other paintings, unknown artists"),
          ("16", "sculpture, Japanese artists"), ("15", "sculpture, foreign artists"),
          ("4", "watercolours and drawings, Japanese artists"), ("3", "watercolours and drawings, foreign artists"),
          ("14", "prints, Japanese artists"), ("13", "prints, foreign artists"),
          ("2", "crafts, Japanese artists"), ("1", "crafts, foreign artists"),
          ("12", "photography, Japanese"), ("11", "photography, foreign"), ("10", "photography, unknown")]


def listing(d, field):
    ids, number = [], 1
    while True:
        body = page(d, LIST.format(field=field, page=number), f"list-{field}-{number:03d}")
        found = re.findall(r'<ul id="(\d+)">', body)
        if number == 1:
            m = re.search(r'class="count">([^<]*)<', body)
            print(f"  field {field}: {m.group(1).strip() if m else 'no results'}", flush=True)
        new = [i for i in found if i not in ids]
        ids += new
        if not new or not re.search(r'page=%d"' % (number + 1), body):
            break
        number += 1
    return ids


def dd(body, label):
    m = re.search(r"<dt[^>]*>\s*%s\s*</dt>\s*<dd[^>]*>(.*?)</dd>" % re.escape(label), body, re.S)
    value = text(m.group(1).replace("&nbsp;", " ")) if m else None
    return None if value in ("-", "－", "n.d.") else value


def work(d, work_id):
    url = f"{SITE}/eng/{work_id}"
    body = page(d, url, f"work-{work_id}")
    m = re.search(r'<div id="_viewer"[^>]*>\s*<img src="([^"]+)"', body) or \
        re.search(r'<div class="imgArea" id="_views">.*?<img src="([^"]+)"', body, re.S)
    if not m:
        return None
    image = html.unescape(m.group(1))
    title = text((re.search(r"<h1>(.*?)</h1>", body, re.S) or [None, ""])[1].replace("&nbsp;", " "))
    title_jp = text((re.search(r'<h2 class="fontJp">(.*?)</h2>', body, re.S) or [None, ""])[1])
    artist_block = re.search(r'<dd class="author">(.*?)</dd>', body, re.S)
    artist = None
    if artist_block:
        names = [n for n in (text(artist_block.group(1)) or "").split("\n") if n.strip()]
        artist = names[0].strip() if names else None
    born, died = dd(body, "Birth Year"), dd(body, "Death Year")
    life = f"{born or ''}–{died or ''}" if born or died else None
    date = dd(body, "Date")
    comment = re.search(r'<div class="comment">(.*?)</div>', body, re.S)
    number = dd(body, "Inventory Number")
    return {
        "id": number or f"yokohama-{work_id}",
        "title": title or title_jp or "Untitled",
        "artist": artist,
        "creatorInfo": creator_line(f"{artist} ({life})" if artist and life else artist, date),
        "details": details_line(dd(body, "Technique, Material, Format"), dd(body, "Dimension"), dd(body, "Category"),
                                f"Japanese title: {title_jp}" if title_jp and title_jp.strip() != (title or "").strip() else None,
                                f"gift of {dd(body, 'Donor name')}" if dd(body, "Donor name") else None),
        "url": url,
        "imageURL": image,
        "writeup": text(comment.group(1)) if comment else None,
        "_downloadURL": image,
    }


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    d.max_side = 1200
    selected = []
    for field, label in FIELDS:
        for work_id in listing(d, field):
            if work_id not in selected:
                selected.append(work_id)
    print(f"{MUSEUM_ID}: {len(selected)} works selected", flush=True)
    restricted, seen = [], set()
    for n, work_id in enumerate(selected, 1):
        try:
            record = work(d, work_id)
        except Exception as error:
            print(f"  work {work_id}: {error}", flush=True)
            continue
        if record:
            if record["id"] in seen:
                record["id"] += f" ({work_id})"
            seen.add(record["id"])
            restricted.append(record)
        if n % 200 == 0:
            print(f"  work pages {n}/{len(selected)}", flush=True)
    d.finish([], restricted, {
        "source": "Yokohama Museum of Art collection search (inventory.yokohama.art.museum/eng/), list and work pages",
        "endpoint": SITE + "/eng/",
        "selection": "every work whose large image the site shows (s_v=1); the site doesn't say what is on view. By "
                     "field: Nihonga, paintings, sculpture, watercolours and drawings, prints, crafts, photography",
        "imageLicense": "no open licence (large images shown for works out of copyright or with permission): internal use only",
        "terms": SITE + "/eng/siteterms.html",
    })


if __name__ == "__main__":
    run()
