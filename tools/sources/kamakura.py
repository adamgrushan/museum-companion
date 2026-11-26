#!/usr/bin/env python3
"""The Museum of Modern Art, Kamakura & Hayama (神奈川県立近代美術館): its online collection (musetheque).

Source: the museum's collection database at https://www01.musetheque.jp/webmuseum/ (linked from
moma.pref.kanagawa.jp; no robots.txt). Its search form is a plain GET (/webmuseum/list?...&imginfo=on lists the
~3,000 records that have an image, 500 a page); each record has an English page
/webmuseum_en/detail?cls=<class>&pkey=<n> with artist, life dates, title, year, material/technique, size,
number and category, and its photo at /webmuseum/rest/media/L?cls=medmd&pkey=<m> (~1,000 px). One request a second.

Selection: the site doesn't say what is on view: every record with an image (about 3,000, the cap).

Rights: "All rights reserved", so every work goes to restricted.json with the museum's web image in
images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/kamakura.py
"""

import html
import json
import os
import re
import sys

from common import Downloader, creator_line, details_line, query_url
from sitepages import page, text

MUSEUM_ID = "museum-of-modern-art-kamakura-hayama"
BASE = "https://www01.musetheque.jp"
CAP = 3000


def listing(d):
    keys, pn = [], 1
    while True:
        url = query_url(BASE + "/webmuseum/list", [("secIdx", 0), ("cls", "top"), ("pn", pn), ("chkCls", "attkn"),
                                                    ("chkCls", "atdata"), ("imginfo", "on"), ("dispnum", 500),
                                                    ("ANDOR", 0), ("c1_f", ""), ("c1_a", 0), ("c1_l", 1)])
        body = page(d, url, f"list-{pn:03d}")
        found = re.findall(r'href="/webmuseum/detail\?cls=([a-z]+)&amp;pkey=(\d+)"', body)
        new = [k for k in dict.fromkeys(found) if k not in keys]
        keys += new
        if not new or len(keys) >= CAP:
            return keys[:CAP]
        pn += 1


def detail(d, cls, pkey):
    path = os.path.join(d.cache, "rec", f"{cls}-{pkey}.json")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    body = d.get(f"{BASE}/webmuseum_en/detail?cls={cls}&pkey={pkey}").decode("utf-8", "replace")
    rows = {text(k): text(v) for k, v in re.findall(r'<th scope="col">(.*?)</th>\s*<td>(.*?)</td>', body, re.S)}
    media = re.search(r"rest/media/L\?cls=medmd&amp;pkey=(\d+)", body)
    out = {"rows": rows, "media": media.group(1) if media else None}
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".part", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)
    os.replace(path + ".part", path)
    return out


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    keys = listing(d)
    print(f"{MUSEUM_ID}: {len(keys)} records with images", flush=True)
    restricted, seen = [], set()
    for n, (cls, pkey) in enumerate(keys, 1):
        try:
            rec = detail(d, cls, pkey)
        except Exception as error:
            print(f"  {cls} {pkey}: {error}", file=sys.stderr)
            continue
        if not rec.get("media"):
            continue
        r = rec["rows"]
        artist = r.get("Artist name")
        if artist and "," in artist:  # "Aoyama, Yoshio" -> "Yoshio Aoyama"
            last, first = [p.strip() for p in artist.split(",", 1)]
            artist = f"{first} {last}"
        life = r.get("Years of birth and death")
        number = r.get("No.") or f"{cls}-{pkey}"
        if number in seen:
            number = f"{number} ({pkey})"
        seen.add(number)
        url = f"{BASE}/webmuseum/rest/media/L?cls=medmd&pkey={rec['media']}"
        restricted.append({
            "id": number,
            "title": r.get("Title") or "Untitled",
            "artist": artist,
            "creatorInfo": creator_line(f"{artist} ({life})" if artist and life else artist, r.get("Year made")),
            "details": details_line(r.get("Material / Technique"), f"{r['Size']} cm" if r.get("Size") else None,
                                    r.get("Category")),
            "url": f"{BASE}/webmuseum_en/detail?cls={cls}&pkey={pkey}",
            "imageURL": url,
            "_downloadURL": url,
        })
        if n % 250 == 0:
            print(f"  {n}/{len(keys)} records", flush=True)
    d.finish([], restricted, {
        "source": "www01.musetheque.jp/webmuseum (the museum's collection database: GET search list, English record pages)",
        "endpoint": BASE + "/webmuseum/list",
        "selection": "every record with an image (the site doesn't say what is on view), up to 3,000",
        "imageLicense": "all rights reserved: internal use only",
        "terms": "https://www.moma.pref.kanagawa.jp/",
    })


if __name__ == "__main__":
    run()
