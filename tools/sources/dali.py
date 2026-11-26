#!/usr/bin/env python3
"""Dalí Theatre-Museum (Figueres): the Gala-Salvador Dalí Foundation's online collection.

Source: the foundation's public website pages (no token or login; robots.txt allows everything): the
online-collection list https://www.salvador-dali.org/en/artwork/collection/online-collection/?limit=30&offset=N,
the same server-rendered pages the site's "load more" button fetches. Each list item gives the work's page,
type (painting, drawing, sculpture, ...), title, catalogue number, date and image (the foundation's image
server on CloudFront; the "large" rendition, shrunk to 1,200 px). No per-work page is read. One request a
second.

Selection: the site has no display status, and its records don't say which of the foundation's three museums
(Figueres, Púbol, Portlligat) holds a work; the Theatre-Museum in Figueres shows most of the collection, so it
gets the online collection: paintings, sculpture and objects first, then the rest, at most 3,000. Not known to
be on view.

Rights: Dalí's works are in copyright (© Fundació Gala-Salvador Dalí), so every image goes to
restricted.json for internal use only (see common.py).

Usage: python3 tools/sources/dali.py
"""

import html
import json
import os
import re
import sys

from common import Downloader, creator_line, details_line

SITE = "https://www.salvador-dali.org"
LIST = SITE + "/en/artwork/collection/online-collection/?limit=30&offset={offset}"
MUSEUM = "dali-theatre-and-museum"
CAP = 3000
FIRST = ("painting", "sculpture", "object", "jewel", "installation")
TYPES = {"painting": "Painting", "drawing": "Drawing", "sculpture": "Sculpture", "graficaobra": "Print",
         "photography": "Photograph", "object": "Object"}


def text(fragment):
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", fragment or ""))).strip() or None


def listing(d):
    items, offset = [], 0
    while True:
        cache = os.path.join(d.cache, "list", f"{offset:06d}.json")
        if os.path.exists(cache):
            with open(cache, encoding="utf-8") as f:
                found, more = json.load(f)
        else:
            body = d.get(LIST.format(offset=offset)).decode("utf-8", "replace")
            found = []
            for block in re.split(r'<li class="grid-item ', body)[1:]:
                kind = re.match(r"coeli-([a-z]+)", block)
                page = re.search(r'<a href="(https://www\.salvador-dali\.org/en/heritageobject/[^"]+)"', block)
                image = re.search(r'<img[^>]*src="(https://[^"]+/full/)medium(/0/default\.jpg)"', block)
                if not page or not image:
                    continue
                found.append({
                    "kind": kind.group(1) if kind else None,
                    "url": page.group(1),
                    "image": image.group(1) + "large" + image.group(2),
                    "number": text((re.search(r'coeli-othernumbers-number">(.*?)</p>', block, re.S) or [None, ""])[1]),
                    "title": text((re.search(r'coeli-title">(.*?)</p>', block, re.S) or [None, ""])[1]),
                    "date": text((re.search(r'coeli-production-date">(.*?)</p>', block, re.S) or [None, ""])[1]),
                })
            more = "next-page" in body
            os.makedirs(os.path.dirname(cache), exist_ok=True)
            with open(cache, "w", encoding="utf-8") as f:
                json.dump([found, more], f, ensure_ascii=False)
        items += found
        if offset % 600 == 0:
            print(f"  offset {offset}: {len(items)} items", flush=True)
        if not found or not more:
            return items
        offset += 30


def main():
    d = Downloader(MUSEUM, delay=1.0, workers=1)
    d.max_side = 1200
    items = listing(d)
    seen, unique = set(), []
    for item in items:
        if item["url"] not in seen:
            seen.add(item["url"])
            unique.append(item)
    first = [i for i in unique if (i["kind"] or "") in FIRST]
    rest = [i for i in unique if i not in first]
    chosen = (first + rest)[:CAP]
    print(f"{MUSEUM}: {len(unique)} works with an image ({len(first)} paintings/sculpture/objects), taking {len(chosen)}",
          flush=True)
    restricted = []
    for item in chosen:
        number = (item["number"] or "").replace("Cat. Num.", "").strip()
        restricted.append({
            "id": number or item["url"].rstrip("/").rsplit("/", 1)[-1],
            "title": item["title"] or "Untitled",
            "artist": None,
            "creatorInfo": creator_line(None, item["date"]),
            "details": details_line(TYPES.get(item["kind"] or "", (item["kind"] or "").title() or None)),
            "url": item["url"],
            "imageURL": item["image"],
            "_downloadURL": item["image"],
        })
    d.finish([], restricted, {
        "source": "www.salvador-dali.org online collection (server-rendered list pages)",
        "endpoint": LIST.format(offset=0),
        "selection": ("the site has no display status and doesn't say which of the foundation's museums holds a work: "
                      "the foundation's online collection, paintings/sculpture/objects first, at most 3,000; "
                      "not known to be on view"),
        "imageLicense": "© Fundació Gala-Salvador Dalí: all restricted (internal use only)",
        "terms": SITE,
    })


if __name__ == "__main__":
    sys.exit(main())
