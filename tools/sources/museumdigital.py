#!/usr/bin/env python3
"""Museums on museum-digital (the German museums' shared online collection platform, with regional
instances): collection objects with images.

Source: museum-digital's open JSON interface, no key (robots.txt allows /json/objects and /json/object):
  https://<instance>/json/objects?s=institution:<id>  or  ?s=collection:<id>   (24 records a page, startwert=offset)
  https://<instance>/json/object/<id>                  (type, description, materials, dimensions, events,
                                                         image files with their rights)
Images: the stored original (about 800-1,000 px), https://<instance>/data/<subset>/<folder>/<file>.

Selection: museum-digital has no display status, so each museum gets collection objects with images, at most
3,000, not known to be on view:
  moritzburg             Kunstmuseum Moritzburg Halle (st.museum-digital.de, institution 17): its painting,
                         sculpture, applied art & design, photography and graphics collections, in that
                         order (the Einar Schleef estate on long-term loan, ~7,000 drawings and papers, left out)
  august-kestner-museum  Museum August Kestner, Hanover (nds.museum-digital.de, institution 46): everything
Skipped: lviv-national-museum (lviv.ua.museum-digital.org has only 15 of its objects).

Rights: an image marked CC0 / Public Domain / CC BY / CC BY-SA goes in artworks.json; anything else
(RR-F, CC BY-NC-SA, ...) goes to restricted.json for internal use only (see common.py).

Usage: python3 tools/sources/museumdigital.py [museum-id ...]
"""

import os
import re
import sys

from common import Downloader, clean, creator_line, details_line

MUSEUMS = {
    "moritzburg": ("https://st.museum-digital.de", "san", ["collection:53", "collection:55", "collection:57",
                                                            "collection:56", "collection:54"]),
    "august-kestner-museum": ("https://nds.museum-digital.de", "nds", ["institution:46"]),
}
SKIPPED = {"lviv-national-museum": "only 15 of its objects are on lviv.ua.museum-digital.org"}
CAP = 3000
PAGE = 24  # fixed by the server


def listing(d, host, search):
    items, start = [], 0
    while True:
        name = f"list-{search.replace(':', '-')}-{start:06d}.json"
        page = d.json(f"{host}/json/objects?s={search}&startwert={start}", cache_name=name)
        if start == 0:
            print(f"  {search}: {page[0]['total'] if page else 0}", flush=True)
        items += page
        start += PAGE
        if not page or start >= page[0]["total"]:
            return items


def is_open(rights):
    rights = (rights or "").lower().replace(" ", "")
    if "nc" in rights.split("-") or "-nc" in rights or "-nd" in rights or rights.startswith("rr"):
        return False
    return rights.startswith(("cc0", "ccby", "pd", "publicdomain"))


def people(event):
    found = event.get("people")
    found = found if isinstance(found, list) else [found] if found else []
    return [p.get("people_name") or p.get("displayname") for p in found if isinstance(p, dict)]


def run(museum_id):
    if museum_id in SKIPPED:
        print(f"{museum_id}: skipped ({SKIPPED[museum_id]})")
        return
    host, subset, searches = MUSEUMS[museum_id]
    d = Downloader(museum_id, delay=1.0, workers=1)
    chosen, seen = [], set()
    for search in searches:
        for item in listing(d, host, search):
            if item.get("image") and item["objekt_id"] not in seen:
                seen.add(item["objekt_id"])
                chosen.append(item)
    total = len(chosen)
    chosen = chosen[:CAP]
    print(f"{museum_id}: {total} objects with images, taking {len(chosen)}", flush=True)
    works, restricted = [], []
    for n, item in enumerate(chosen, 1):
        try:
            rec = d.json(f"{host}/json/object/{item['objekt_id']}", cache_name=f"obj/{item['objekt_id']}.json")
        except Exception as error:
            print(f"  {item['objekt_id']}: {error}", file=sys.stderr)
            continue
        if n % 200 == 0:
            print(f"  {n}/{len(chosen)}", flush=True)
        images = [i for i in rec.get("object_images") or [] if i.get("type") == "image" and i.get("filename_loc")]
        if not images:
            continue
        image = next((i for i in images if i.get("is_main") == "j"), images[0])
        url = f"{host}/data/{subset}/{image['folder']}/{image['filename_loc']}"
        makers, dates = [], []
        for event in rec.get("object_events") or []:
            if event.get("event_type") in (1, 2, 5, 6, 7) or (event.get("event_type_name") or "").startswith(
                    ("Hergestellt", "Gemalt", "Gezeichnet", "Entworfen", "Geschaffen", "Fotografiert", "Druck")):
                makers += [p for p in people(event) if p and p not in makers]
                time = (event.get("time") or {}).get("time_name")
                if time and time not in dates:
                    dates.append(time)
        artist = ", ".join(makers[:3]) or None
        date = ", ".join(dates[:2]) or None
        out = {
            "id": (rec.get("object_inventory_number") or "").strip() or f"md-{rec['object_id']}",
            "title": rec.get("object_name") or "Ohne Titel",
            "artist": artist,
            "creatorInfo": creator_line(artist, date),
            "details": details_line(rec.get("object_type"), rec.get("object_material_technique"),
                                    rec.get("object_dimensions")),
            "url": f"{host}/object/{rec['object_id']}",
            "imageURL": url,
            "writeupDutch": clean(re.sub(r"\r\n?", "\n", rec.get("object_description") or "")),
        }
        if is_open(image.get("rights")):
            works.append((url, out))
        else:
            restricted.append({**out, "_downloadURL": url})
    d.finish(works, restricted, {
        "source": f"museum-digital JSON ({host}/json/objects, /json/object)",
        "endpoint": f"{host}/json/objects?s={searches[0]}",
        "selection": (f"museum-digital has no display status: collection objects with images ({', '.join(searches)}), "
                      f"in that order, at most {CAP} (of {total}); not known to be on view"),
        "imageLicense": "CC0 / PD / CC BY / CC BY-SA per image in artworks.json; everything else restricted "
                        "(internal use only)",
        "terms": host,
    })


if __name__ == "__main__":
    for museum_id in sys.argv[1:] or list(MUSEUMS):
        run(museum_id)
