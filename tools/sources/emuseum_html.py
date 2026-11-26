#!/usr/bin/env python3
"""Museums on Gallery Systems' eMuseum whose JSON export is switched off and whose robots.txt asks for
"Crawl-delay: 30": selected eMuseum collections (highlights, works on view), read from the list pages.

Source: the public eMuseum pages (no token or login; robots.txt disallows only /assets/, filter panels,
reports and logins): a collection's grid view, /collections/<id>/<slug>/objects/images?page=N (20 works a
page: title, people, date and the primary image's media id). No per-object page is read. Images: eMuseum's
media dispatcher, /internal/media/dispatcher/<media id>/full. Every request waits the 30 seconds robots.txt
asks for, so a few hundred works take a few hours.

Selection: the museum's own selections, since the whole collections are far too large at 30 s a request:
  museum-der-moderne-salzburg      "Highlights der Sammlungen" and "Gemeinfreie Kunstwerke" (public-domain works)
Not known to be on view. Each museum runs as its own process (they're different servers), one at a time per
server. Skipped: modern-art-museum-of-fort-worth (collection.themodern.org shows "Image Not Available" for its
works), museum-of-russian-art (collection.tmora.org answers 403), aberdeen-art-gallery
(emuseum.aberdeencity.gov.uk doesn't answer), moderna-museet-malmo (sis.modernamuseet.se is Moderna Museet's
shared collection with no Malmö display information).

Rights: works in the museum's public-domain collection ("Gemeinfreie Kunstwerke") go in artworks.json;
everything else goes to restricted.json for internal use only (see common.py).

Usage: python3 tools/sources/emuseum_html.py [museum-id ...]
"""

import html
import json
import os
import re
import sys

from common import Downloader, creator_line

MUSEUMS = {  # museum id -> (site, [(collection path, open licence?)])
    "museum-der-moderne-salzburg": ("https://emuseum.mdmsalzburg.at", [
        ("/collections/39955/highlights-der-sammlungen", False),
        ("/collections/46833/gemeinfreie-kunstwerke", True),
    ]),
}
DELAY = 30.0


def text(fragment):
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", fragment or ""))).strip() or None


def collection(d, site, path):
    items, page = [], 1
    name = re.sub(r"[^a-z0-9]+", "-", path.lower()).strip("-")
    while True:
        cache = os.path.join(d.cache, "list", f"{name}-{page:03d}.json")
        if os.path.exists(cache):
            with open(cache, encoding="utf-8") as f:
                found, pages = json.load(f)
        else:
            body = d.get(f"{site}{path}/objects/images?page={page}").decode("utf-8", "replace")
            found = []
            for block in re.split(r'<div data-emuseum-id="', body)[1:]:
                m = re.search(r'href="(/objects/(\d+)/[^"?]*)', block)
                media = re.search(r'/internal/media/dispatcher/(\d+)/', block)
                if not m or not media:
                    continue
                found.append({
                    "path": m.group(1), "id": m.group(2), "media": media.group(1),
                    "title": text((re.search(r'<div class="title text-wrap">(.*?)</div>', block, re.S) or [None, ""])[1]),
                    "people": text((re.search(r'class="(?:people|primaryMaker) text-wrap[^"]*">(.*?)</(?:div|span)>', block, re.S) or [None, ""])[1]),
                    "date": text((re.search(r'<div class="displayDate text-wrap">(.*?)</div>', block, re.S) or [None, ""])[1]),
                })
            m = re.search(r'<span class="max-pages">/\s*(\d+)</span>', body)
            pages = int(m.group(1)) if m else page
            os.makedirs(os.path.dirname(cache), exist_ok=True)
            with open(cache, "w", encoding="utf-8") as f:
                json.dump([found, pages], f, ensure_ascii=False)
        items += found
        if page >= pages or not found:
            return items
        page += 1


def run(museum_id):
    site, collections = MUSEUMS[museum_id]
    d = Downloader(museum_id, delay=DELAY, workers=1)  # robots.txt: Crawl-delay 30
    d.max_side = 1200
    works, restricted, seen = [], [], set()
    for path, is_open in collections:
        items = collection(d, site, path)
        print(f"  {path}: {len(items)} works with an image", flush=True)
        for item in items:
            if item["id"] in seen:
                continue
            seen.add(item["id"])
            url = f"{site}/internal/media/dispatcher/{item['media']}/full"
            out = {
                "id": f"emuseum-{item['id']}",
                "title": item["title"] or "Ohne Titel",
                "artist": item["people"],
                "creatorInfo": creator_line(item["people"], item["date"]),
                "url": site + item["path"],
                "imageURL": url,
            }
            if is_open:
                works.append((url, out))
            else:
                restricted.append({**out, "_downloadURL": url})
    d.finish(works, restricted, {
        "source": f"{site} (eMuseum collection list pages; Crawl-delay 30 obeyed)",
        "endpoint": site + collections[0][0],
        "selection": "the museum's own selections: " + ", ".join(p.rsplit("/", 1)[-1] for p, _ in collections)
                     + "; not known to be on view",
        "imageLicense": "the museum's public-domain collection in artworks.json; everything else restricted (internal use only)",
        "terms": site,
    })


if __name__ == "__main__":
    for museum_id in sys.argv[1:] or list(MUSEUMS):
        run(museum_id)
