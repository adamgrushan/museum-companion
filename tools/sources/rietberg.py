#!/usr/bin/env python3
"""Museum Rietberg (Zurich): its online collection on rietberg.ch.

Source: the museum's Craft CMS site (data from its museumPlus database, rendered by rietberg.ch itself).
"Discover the Collection" https://rietberg.ch/en/collections/discover-the-collection (~44,000 entries, 24 a
page: /p<N>) filters by object type with ?vocabulary=<id>; each grid item gives the inventory number, title and
a 600 px photo, and links the object page /en/collections/<slug>, whose <dl> gives the additional (English)
title, artist/creator, place of manufacture, style/culture, date, object type, materials, techniques,
inventory number, dimensions and credit line. robots.txt sets Crawl-delay: 3 (only /cpresources/ is
disallowed); we wait 3 seconds between requests.

Selection: the site doesn't say what is on view: every object with a photo and an object page in these object
types, in this order: paintings, figures, masks, reliefs, stelae, shrines, architectural elements, vessels,
textiles, carpets, musical instruments, furniture, jewellery, weapons and containers. Their lists ran to ~740
pages (~17,800 entries) on 2026-11-26; some entries have no object page (an empty link), and those are skipped.
At the 3 s crawl delay a full run takes about a day (an object page and a photo per object).

Rights: no licence is stated for the photos, so every object goes to restricted.json with the museum's web
image in images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/rietberg.py
"""

import html
import re

from common import Downloader, creator_line, details_line
from sitepages import page, text

MUSEUM_ID = "museum-rietberg"
SITE = "https://rietberg.ch"
DISCOVER = SITE + "/en/collections/discover-the-collection"
# (object type, vocabulary id), in the order we take them
TYPES = (("paintings", 647701), ("Figur", 647604), ("Maske", 648520), ("Relief", 649193), ("Stele", 650043),
         ("Schrein", 720456), ("Architekturelement", 648348), ("Gefäss", 647683), ("Textil", 647900),
         ("Teppich", 649595), ("Musikinstrument", 648756), ("Möbel", 649390), ("Schmuck", 647641), ("Waffe", 648783),
         ("Behälter / Behältnis", 647733))


def listing(d):
    items, seen = [], set()
    for name, vid in TYPES:
        n = 1
        while True:
            url = (DISCOVER if n == 1 else f"{DISCOVER}/p{n}") + f"?vocabulary={vid}"
            body = page(d, url, f"list-{vid}-{n:04d}")
            # every grid entry, including those without an object page (href=""): a page of only those isn't the end
            entries = re.findall(r'<a href="([^"]*)" class="c-collection-index-item[^"]*">(.*?)</a>', body, re.S)
            for href, block in entries:
                if not href.startswith(SITE + "/en/collections/"):
                    continue
                img = re.search(r'<img [^>]*src="([^"]+)"', block)
                if href in seen or not img or "placeholder" in img.group(1):
                    continue
                seen.add(href)
                number = re.search(r"<h4>(.*?)</h4>", block, re.S)
                items.append((name, href, html.unescape(img.group(1)), text(number.group(1)) if number else None))
            last = re.findall(r"/discover-the-collection/p(\d+)\?vocabulary=%d" % vid, body)
            if not entries or not last or n >= max(int(x) for x in last):
                break
            n += 1
        print(f"  {name}: {len(items)} objects so far")
    return items


def parse(kind, url, image, number, body):
    dl = dict((text(k), re.sub(r"\s*\n\s*", " ", text(v) or "")) for k, v in
              re.findall(r"<dt>(.*?)</dt>\s*<dd>(.*?)</dd>", body, re.S))
    title = re.search(r"<h1[^>]*>(.*?)</h1>", body, re.S)
    artist = dl.get("Artist/Creator")
    if artist and artist.lower().startswith("urheber*in unbekannt"):
        artist = None
    place = ", ".join(x for x in (dl.get("Place of manufacture"), dl.get("Style/Culture")) if x) or None
    return {
        "id": dl.get("Inventory number") or number or "rietberg-" + url.rsplit("/", 1)[1],
        "title": dl.get("Additional titles") or (text(title.group(1)) if title else None) or "Untitled",
        "artist": artist,
        "creatorInfo": creator_line(artist or place, dl.get("Date")),
        "details": details_line(dl.get("Object type") or kind, place if artist else None,
                                dl.get("Physical description") or dl.get("Materials"), dl.get("Dimensions"),
                                dl.get("Credit line"),
                                f"Originaltitel: {text(title.group(1))}" if title and dl.get("Additional titles") else None),
        "url": url,
        "imageURL": image,
    }


def run():
    d = Downloader(MUSEUM_ID, delay=3.0, workers=1)
    items = listing(d)
    print(f"{MUSEUM_ID}: reading {len(items)} object pages")
    restricted, seen = [], set()
    for n, (kind, url, image, number) in enumerate(items, 1):
        try:
            body = page(d, url, "object-" + url.rsplit("/", 1)[1])
        except Exception as error:
            print(f"  {url}: {error}")
            continue
        rec = parse(kind, url, image, number, body)
        if rec["id"] in seen:
            rec["id"] = f"{rec['id']} ({url.rsplit('/', 1)[1]})"
        seen.add(rec["id"])
        restricted.append({**{k: v for k, v in rec.items() if v}, "_downloadURL": image})
        if n % 200 == 0:
            print(f"  {n}/{len(items)} object pages")
    d.finish([], restricted, {
        "source": "rietberg.ch Discover the Collection (object-type pages and object pages)",
        "endpoint": DISCOVER,
        "selection": "every object with a photo and an object page (the site doesn't say what is on view), by "
                     "object type: paintings, figures, masks, reliefs, stelae, shrines, architecture, vessels, "
                     "textiles, carpets, instruments, furniture, jewellery, weapons, containers",
        "imageLicense": "no licence stated: internal use only",
        "terms": SITE + "/en/imprint",
    })


if __name__ == "__main__":
    run()
