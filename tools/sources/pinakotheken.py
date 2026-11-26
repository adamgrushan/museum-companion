#!/usr/bin/env python3
"""Bavarian State Painting Collections (Munich): works on display, from sammlung.pinakothek.de.

Source: the JSON search API the site's own pages call (https://www.sammlung.pinakothek.de/api/search?phrase=*),
which robots.txt allows (it is empty). Every record carries a "room" and "locationCode" when the work is on display.
The 'room' field also holds depots, so only gallery rooms (OG/EG/Saal/Flur/Eingangshalle...) count as on display.
Works the site withholds for copyright (imageAvailable = unavailable) have no image to download and are left out.
Each work on display gets one detail-page fetch for the larger image (1,200 px, the page's own web image), the
licence line, the German description and the dimensions.

Museums are assigned by where the work hangs (locationCode AP, NP, PdM, MB), not by which collection owns it, because
the app needs the works a visitor can see in the building. The Neue Pinakothek is closed for renovation, so its works
that are on view hang in other buildings and are listed under those.

Images: the site marks CC BY-SA 4.0 on the works it releases and gives no public-domain / CC0 mark, so by the rules
every work goes to restricted.json with the museum's web image, for internal use only (see common.py). A work whose
detail page says CC0 / public domain would go to artworks.json.

Usage: python3 tools/sources/pinakotheken.py
"""

import html
import re
import sys

from common import Downloader, clean, creator_line, details_line, query_url

BASE = "https://www.sammlung.pinakothek.de"
API = BASE + "/api/search"
PAGE = 200
MUSEUMS = {  # museum ID -> (locationCode on the site, name)
    "alte-pinakothek": ("AP", "Alte Pinakothek"),
    "neue-pinakothek": ("NP", "Neue Pinakothek"),
    "pinakothek-der-moderne": ("PdM", "Pinakothek der Moderne"),
    "museum-brandhorst": ("MB", "Museum Brandhorst"),
}
SELECTION = ("works in the sammlung.pinakothek.de search API with imageAvailable and a gallery room (not a depot, restoration studio or store), whose locationCode is "
             "'{code}' (the site's own 'Ausgestellt' / on-display location in the {name}); at most 3,000")
CAP = 3000


GALLERY = re.compile(r"(OG|EG|UG|Saal|Flur|Eingangshalle|Kabinett|Treppenhaus|Foyer)\b", re.I)


def on_view(item):
    """The site's 'room' also names depots, restoration studios and stores; only gallery rooms count as on display."""
    room = item.get("room") or ""
    return bool(GALLERY.match(room)) and not re.search(r"Depot|Restaur|Lager|Quarant|Staatl|Atelier|provisor", room)


def listing(lister):
    items, page = [], 1
    while True:
        data = lister.json(query_url(API, {"phrase": "*", "page": page, "perPage": PAGE}), cache_name=f"list-{page:04d}.json")
        items += data["items"]
        if page * PAGE >= data["search"]["totalCount"] or not data["items"]:
            return items
        page += 1


def field(text, label):
    m = re.search(r"label-header'>\s*" + re.escape(label) + r"\s*</div>(.*?)</div>", text, re.S)
    return clean(html.unescape(m.group(1))) if m else None


def detail(d, item):
    """(image URL, licence text, description, dimensions) from the artwork's detail page."""
    page = d.get(item["url"]).decode("utf-8", "replace")
    m = re.search(r'class="pswp-elememt"[^>]*?(https://cdn[^"]+)"', page) or re.search(r'<a href="(https://cdn[^"]+)" class="pswp-elememt"', page)
    image = m.group(1) if m else None
    lic = re.search(r'action--creativecommons"[^>]*href="([^"]+)"', page)
    licence = lic.group(1) if lic else None
    about = re.search(r"Über das Werk(.*?)(?:Folgende Kunstwerke|Related artworks|</section>)", page, re.S) or \
        re.search(r"About the work(.*?)(?:Folgende Kunstwerke|Related artworks|</section>)", page, re.S)
    text = None
    if about:
        text = re.sub(r"<[^>]+>", "\n", about.group(1))
        text = clean(html.unescape(text))
    return image, licence, text, field(page, "Maße des Objekts")


def run():
    lister = Downloader("alte-pinakothek", delay=1.0, workers=1)
    items = [i for i in listing(lister) if i.get("type") == "artwork"]
    print(f"{len(items)} records in the collection")
    for museum_id, (code, name) in MUSEUMS.items():
        mine = [i for i in items if i.get("locationCode") == code and on_view(i) and i.get("imageAvailable") == "available"][:CAP]
        print(f"{museum_id}: {len(mine)} on display with an image")
        if not mine:
            continue
        d = lister if museum_id == "alte-pinakothek" else Downloader(museum_id, delay=1.0, workers=1)
        works, restricted = [], []
        for n, item in enumerate(mine, 1):
            number = item["inventoryId"]
            image, licence, text, dims = cached_detail(d, item)
            artist = (item.get("artistInfo") or {}).get("fullName") or None
            rec = {"id": number, "title": html.unescape(item["title"]).strip(), "artist": artist,
                   "creatorInfo": creator_line(artist, item.get("date")),
                   "details": details_line(item.get("material"), dims),
                   "url": item["url"], "imageURL": image, "onView": True, "writeupDutch": text,
                   "galleryText": None}
            if not image:
                continue
            if licence and ("publicdomain" in licence or "/zero/" in licence):
                works.append((image, rec))
            else:
                restricted.append({**rec, "_downloadURL": image})
            if n % 200 == 0:
                print(f"  details {n}/{len(mine)}")
        d.finish(works, restricted, {
            "source": "sammlung.pinakothek.de search API and artwork pages (the site's own JSON / pages)", "endpoint": API,
            "selection": SELECTION.format(code=code, name=name),
            "imageLicense": "CC BY-SA 4.0 per the site, which is not public domain / CC0: internal use only",
            "terms": BASE + "/en/imprint",
        })
        shrink(d)


def shrink(d):
    """The site's large image is up to 3,000 px; the pack wants 1,000-1,200 px, and the signed URLs can't be resized
    server side, so scale anything bigger than 1,200 px down with sips (macOS)."""
    import os, subprocess
    for folder in ("images", "images-restricted"):
        top = os.path.join(d.dir, folder)
        for name in sorted(os.listdir(top)) if os.path.isdir(top) else []:
            path = os.path.join(top, name)
            if name.endswith(".jpg"):
                out = subprocess.run(["sips", "-g", "pixelWidth", "-g", "pixelHeight", path], capture_output=True, text=True).stdout
                sizes = [int(x) for x in re.findall(r"pixel\w+: (\d+)", out)]
                if sizes and max(sizes) > 1200:
                    subprocess.run(["sips", "-Z", "1200", path], capture_output=True)


def cached_detail(d, item):
    import json, os
    path = os.path.join(d.cache, "detail", f"{item['id']}.json")
    if os.path.exists(path):
        return tuple(json.load(open(path, encoding="utf-8")))
    result = detail(d, item)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump(result, open(path, "w", encoding="utf-8"), ensure_ascii=False)
    return result


if __name__ == "__main__":
    sys.exit(run())
