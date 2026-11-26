#!/usr/bin/env python3
"""Macao Museum of Art (MAM, 澳門藝術博物館): its "Collection Online" on mam.gov.mo.

Source: the museum's website. /en/allCollection lists every work in the online collection (~360) with a link
to /en/collectiondetail/<n>, which gives the title, artist, MAM collection category (Historical Pictures,
Chinese Calligraphy and Paintings, Modern and Contemporary Art, Ceramics, Photography, ...), medium, period,
dimensions, museum number and the photo (/contentfiles/collectionArt/.../<n>/...Img.jpg, ~960 px).
robots.txt disallows /img/, /js/, /css/, /ajax/ and /fonts/ (site furniture, none of which we use) and allows
/en/; one request a second.

Selection: the site doesn't say what is on view: every work in the online collection with a photo,
paintings and sculpture first (all fit under 3,000).

Rights: no licence is stated (the museum asks for applications for image use), so every work goes to
restricted.json with the museum's web image in images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/macau.py
"""

import re

from common import Downloader, creator_line, details_line
from sitepages import page, text

MUSEUM_ID = "macau-museum-of-art"
SITE = "https://www.mam.gov.mo"
FIRST = ("historical pictures", "chinese calligraphy and paintings", "modern and contemporary art")


def facts(body):
    """Label -> value pairs from the detail table (<div class="col-4"><p>Label</p></div><div class="col-8"><p>value</p>)."""
    out = {}
    for label, value in re.findall(r'<div class="col-4"><p>(.*?)</p></div>\s*<div class="col-8"><p>(.*?)</p></div>', body, re.S):
        label, value = text(label), text(value)
        if label and value and label not in out:
            out[label] = value
    return out


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    index = page(d, SITE + "/en/allCollection", "allCollection")
    ids = list(dict.fromkeys(re.findall(r"/en/collectiondetail/(\d+)", index)))
    print(f"{MUSEUM_ID}: {len(ids)} works in the online collection")
    records = []
    for n in ids:
        try:
            body = page(d, f"{SITE}/en/collectiondetail/{n}", f"detail-{n}")
        except Exception as error:
            print(f"  {n}: {error}")
            continue
        img = re.search(r'src="(/contentfiles/collectionArt/[^"]+/images/[^"]+)"', body)
        if not img:
            continue
        f = facts(body)
        artist = f.get("Artist / Producer")
        category = f.get("Categories of MAM Collections")
        url = SITE + img.group(1)
        records.append(((category or "").lower() not in FIRST, {
            "id": f.get("Museum Number") or f"mam-{n}",
            "title": f.get("Title") or "Untitled",
            "artist": artist,
            "creatorInfo": creator_line(artist, f.get("Period")),
            "details": details_line(category, f.get("Medium / Materials"), f.get("Dimensions")),
            "url": f"{SITE}/en/collectiondetail/{n}",
            "imageURL": url,
            "_downloadURL": url,
        }))
    records.sort(key=lambda p: p[0])
    seen, restricted = set(), []
    for _, rec in records[:3000]:
        if rec["id"] in seen:
            rec["id"] += " (" + rec["url"].rsplit("/", 1)[1] + ")"
        seen.add(rec["id"])
        restricted.append(rec)
    d.finish([], restricted, {
        "source": "mam.gov.mo Collection Online (/en/allCollection and /en/collectiondetail/<n>)",
        "endpoint": SITE + "/en/allCollection",
        "selection": "every work in the online collection with a photo (the site doesn't say what is on view), "
                     "paintings first",
        "imageLicense": "no licence stated (image use by application): internal use only",
        "terms": SITE + "/en/",
    })


if __name__ == "__main__":
    run()
