#!/usr/bin/env python3
"""The Broad (Los Angeles): works on view, from www.thebroad.org.

Source: the public website pages (no token or login; robots.txt allows /art/): the collection list
/art/on-view/browse?page=0,N (about 32 works a page, the whole collection of ~2,000) and each work's page
/art/<artist>/<work> (title, artist, date, medium, dimensions, accession number, copyright line, image, and an
"On View" marker). Images: the page's main image (WebP, about 1,000 px, converted to JPEG). One request a
second.

Selection: works whose page carries the "On View" marker, with an image. onView is set.

Rights: every work page carries a © line for the artist (contemporary art), so all images go to
restricted.json for internal use only (see common.py).

Usage: python3 tools/sources/broad.py
"""

import html
import json
import os
import re
import sys

from common import Downloader, creator_line, details_line

SITE = "https://www.thebroad.org"
MUSEUM = "the-broad"


def text(fragment):
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", fragment or ""))).strip() or None


def listing(d):
    paths, page = [], 0
    while True:
        cache = os.path.join(d.cache, "list", f"{page:03d}.json")
        if os.path.exists(cache):
            with open(cache) as f:
                found, last = json.load(f)
        else:
            body = d.get(f"{SITE}/art/on-view/browse?page=0%2C{page}").decode("utf-8", "replace")
            main = body.split('class="view-content', 1)[-1]
            found = re.findall(r'href="(/art/(?!artist/|exhibitions/|on-view/)[a-z0-9-]+/[a-z0-9-]+)"', main)
            found = list(dict.fromkeys(found))
            m = re.search(r'pager__item--last.*?href="\?page=0%2C(\d+)"', body, re.S)
            last = int(m.group(1)) if m else page
            os.makedirs(os.path.dirname(cache), exist_ok=True)
            with open(cache, "w") as f:
                json.dump([found, last], f)
        paths += [p for p in found if p not in paths]
        if page >= last or not found:
            return paths
        page += 1


def work(d, path):
    cache = os.path.join(d.cache, "works", path.strip("/").replace("/", "__") + ".json")
    if os.path.exists(cache):
        with open(cache, encoding="utf-8") as f:
            return json.load(f)
    body = d.get(SITE + path).decode("utf-8", "replace")
    node = body.split('<div class="art-pages-node">', 1)[-1].split("</article>", 1)[0]
    rec = {"path": path}
    m = re.search(r'<div class="art-pages-node__image">\s*<img[^>]*src="([^"]+)"', node)
    rec["image"] = SITE + html.unescape(m.group(1)) if m else None
    m = re.search(r'<div class="text-copyright[^"]*">(.*?)</div>', node, re.S)
    rec["copyright"] = text(m.group(1)) if m else None
    m = re.search(r"<h1[^>]*>(.*?)</h1>", node, re.S)
    rec["title"] = text(m.group(1)) if m else None
    m = re.search(r'art-pages-node__artist-name">(.*?)</div>', node, re.S)
    rec["artist"] = text(m.group(1)) if m else None
    rec["onView"] = bool(re.search(r'art-pages-node__meta-title">\s*On View\s*<', node))
    m = re.search(r'Accession Number:</div>\s*([^<]+)', node)
    rec["number"] = text(m.group(1)) if m else None
    rec["date"], rec["lines"] = None, []
    m = re.search(r'art-pages-node__meta-title">\s*((?:c\.\s*|ca\.\s*)?\d{4}[^<]*)</div>(.*)', node, re.S)
    if m:
        rec["date"] = text(m.group(1))
        rec["lines"] = [t for t in (text(x) for x in re.findall(r"<div>(.*?)</div>", m.group(2), re.S)) if t]
    os.makedirs(os.path.dirname(cache), exist_ok=True)
    with open(cache, "w", encoding="utf-8") as f:
        json.dump(rec, f, ensure_ascii=False)
    return rec


def main():
    d = Downloader(MUSEUM, delay=1.0, workers=1)
    paths = listing(d)
    print(f"{MUSEUM}: {len(paths)} works listed", flush=True)
    restricted, off_view = [], 0
    for n, path in enumerate(paths, 1):
        try:
            rec = work(d, path)
        except Exception as error:
            print(f"  {path}: {error}", file=sys.stderr)
            continue
        if n % 200 == 0:
            print(f"  {n}/{len(paths)}", flush=True)
        if not rec["onView"]:
            off_view += 1
            continue
        if not rec["image"] or not rec["title"]:
            continue
        restricted.append({
            "id": rec["number"] or path.rsplit("/", 1)[-1],
            "title": rec["title"],
            "artist": rec["artist"],
            "creatorInfo": creator_line(rec["artist"], rec["date"]),
            "details": details_line(*rec["lines"][:2]),
            "url": SITE + path,
            "imageURL": rec["image"],
            "onView": True,
            "_downloadURL": rec["image"],
        })
    print(f"{MUSEUM}: {len(restricted)} on view with an image ({off_view} not on view)", flush=True)
    d.finish([], restricted, {
        "source": "www.thebroad.org (collection list and work pages)",
        "endpoint": f"{SITE}/art/on-view/browse",
        "selection": "works whose page is marked 'On View', with an image",
        "imageLicense": "© the artists (shown on each page): all restricted (internal use only)",
        "terms": SITE,
    })


if __name__ == "__main__":
    main()
