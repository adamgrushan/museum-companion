#!/usr/bin/env python3
"""Museum of Contemporary Art, Los Angeles: works on view, from www.moca.org.

Source: the public website pages (no token or login; robots.txt allows everything): the artist list on
/collection (about 1,500 artists), each artist's page /artists/<slug> (its works), and each work's page
/artworks/<slug>, whose server-rendered data carries title, date, medium, dimensions, accession number, the
image (Sanity CDN) and an "onView" flag with the location. The collection list's paging and "On View" filter
work only in the browser (the server always renders the first 25 works), so every artist and work page is
read (about 9,400 requests at one a second, a few hours). Images: the page's og:image at 1,200 px.

Selection: works whose page data says onView, with an image. onView is set.

Rights: contemporary art in copyright, so every image goes to restricted.json for internal use only (see
common.py).

Usage: python3 tools/sources/moca.py
"""

import html
import json
import os
import re
import sys

from common import Downloader, creator_line, details_line

SITE = "https://www.moca.org"
MUSEUM = "museum-of-contemporary-art-los-angeles"


def text(fragment):
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", fragment or ""))).strip() or None


def listing(d):
    """Artwork paths, from the artist pages: the collection list's own paging works only in the browser (the
    server always renders its first page), but every artist page lists that artist's works."""
    cache = os.path.join(d.cache, "artists.json")
    if os.path.exists(cache):
        with open(cache) as f:
            artists = json.load(f)
    else:
        body = d.get(f"{SITE}/collection").decode("utf-8", "replace")
        artists = sorted(set(re.findall(r'href="/collection\?artist=([a-z0-9-]+)"', body)))
        with open(cache, "w") as f:
            json.dump(artists, f)
    print(f"  {len(artists)} artists", flush=True)
    paths = []
    for n, artist in enumerate(artists, 1):
        path = os.path.join(d.cache, "artists", artist + ".json")
        if os.path.exists(path):
            with open(path) as f:
                found = json.load(f)
        else:
            try:
                body = d.get(f"{SITE}/artists/{artist}").decode("utf-8", "replace")
            except Exception as error:
                print(f"  artist {artist}: {error}", file=sys.stderr)
                continue
            found = list(dict.fromkeys(re.findall(r'href="(/artworks/[^"]+)"', body)))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as f:
                json.dump(found, f)
        paths += [p for p in found if p not in paths]
        if n % 200 == 0:
            print(f"  artists {n}/{len(artists)}: {len(paths)} works", flush=True)
    return paths


def field(body, name):
    m = re.search(r'\\"' + name + r'\\":\\"((?:[^"\\]|\\\\.)*)\\"', body)
    if not m:
        return None
    try:
        return json.loads('"' + m.group(1) + '"')
    except ValueError:
        return m.group(1)


def work(d, path):
    cache = os.path.join(d.cache, "works", path.rsplit("/", 1)[-1][:150] + ".json")
    if os.path.exists(cache):
        with open(cache, encoding="utf-8") as f:
            return json.load(f)
    body = d.get(SITE + path).decode("utf-8", "replace")
    rec = {"path": path}
    m = re.search(r"<h1[^>]*>(.*?)</h1>", body, re.S)
    rec["h1"] = text(m.group(1)) if m else None
    m = re.search(r'og:image" content="([^"]+)"', body)
    rec["image"] = m.group(1) if m else None
    m = re.search(r'\\"onView\\":(true|false|null),\\"location\\":(null|\{[^}]*\}|\\"[^"\\]*\\")', body)
    rec["onView"] = bool(m and m.group(1) == "true")
    rec["location"] = text(m.group(2)) if m and m.group(2) != "null" else None
    m = re.search(r'.{0,40}\\"onView\\".{0,200}', body)
    rec["onViewRaw"] = m.group(0) if m else None  # kept to check the flag's format
    for name in ("medium", "dimensions", "accessionNumber", "creditLine"):
        rec[name] = field(body, name)
    m = re.search(r'<a[^>]*href="/artists/[^"]+"[^>]*>(.*?)</a>', body, re.S)
    rec["artist"] = text(m.group(1)) if m else None
    os.makedirs(os.path.dirname(cache), exist_ok=True)
    with open(cache, "w", encoding="utf-8") as f:
        json.dump(rec, f, ensure_ascii=False)
    return rec


def main():
    d = Downloader(MUSEUM, delay=1.0, workers=1)
    d.max_side = 1200
    paths = listing(d)
    print(f"{MUSEUM}: {len(paths)} works listed", flush=True)
    restricted = []
    for n, path in enumerate(paths, 1):
        try:
            rec = work(d, path)
        except Exception as error:
            print(f"  {path}: {error}", file=sys.stderr)
            continue
        if n % 250 == 0:
            print(f"  {n}/{len(paths)} ({len(restricted)} on view)", flush=True)
        if not rec["onView"] or not rec["image"] or not rec["h1"]:
            continue
        title, _, date = rec["h1"].rpartition(" , ")
        title, date = (title, date) if title else (rec["h1"], None)
        image = rec["image"].split("?")[0] + "?w=1200&fit=max"
        restricted.append({
            "id": rec["accessionNumber"] or path.rsplit("/", 1)[-1],
            "title": title.strip(),
            "artist": rec["artist"],
            "creatorInfo": creator_line(rec["artist"], date),
            "details": details_line(rec["medium"], rec["dimensions"]),
            "url": SITE + path,
            "imageURL": image,
            "onView": True,
            "_downloadURL": image,
        })
    d.finish([], restricted, {
        "source": "www.moca.org (collection list and artwork pages)",
        "endpoint": f"{SITE}/collection",
        "selection": "works whose page data marks them on view (onView), with an image",
        "imageLicense": "contemporary art in copyright: all restricted (internal use only)",
        "terms": SITE,
    })


if __name__ == "__main__":
    sys.exit(main())
