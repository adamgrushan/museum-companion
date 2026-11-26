#!/usr/bin/env python3
"""Irish Museum of Modern Art (Dublin): works on display, from imma.ie.

Source: the public website pages (no token or login; robots.txt disallows only shop and admin paths): the
collection list filtered to works on display, https://imma.ie/collection/?_sfm_artwork_on_display=1
&sf_paged=N (the site's own "On display" filter, 16 works a page), and each work's page (artist, title, year,
description, medium, dimensions, credit line, item number, image). Images: the full upload linked from the
page (shrunk to 1,200 px). One request a second.

Selection: the site's "On display" filter, with an image. onView is set.

Rights: the pages refer copyright questions to IMMA's collections team, so every image goes to
restricted.json for internal use only (see common.py).

Usage: python3 tools/sources/imma.py
"""

import html
import json
import os
import re
import sys

from common import Downloader, clean, creator_line, details_line

SITE = "https://imma.ie"
MUSEUM = "irish-museum-of-modern-art"


def text(fragment):
    fragment = re.sub(r"<br\s*/?>", "; ", fragment or "")
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", fragment))).strip(" ;") or None


def listing(d):
    urls, page = [], 1
    while True:
        cache = os.path.join(d.cache, "list", f"{page:03d}.json")
        if os.path.exists(cache):
            with open(cache) as f:
                found = json.load(f)
        else:
            body = d.get(f"{SITE}/collection/?_sfm_artwork_on_display=1&sf_paged={page}").decode("utf-8", "replace")
            found = list(dict.fromkeys(re.findall(r'href="(https://imma\.ie/collection/[a-z0-9-]+/)"', body)))
            os.makedirs(os.path.dirname(cache), exist_ok=True)
            with open(cache, "w") as f:
                json.dump(found, f)
        new = [u for u in found if u not in urls]
        urls += new
        if not new or page > 100:
            return urls
        page += 1


def work(d, url):
    cache = os.path.join(d.cache, "works", url.rstrip("/").rsplit("/", 1)[-1] + ".json")
    if os.path.exists(cache):
        with open(cache, encoding="utf-8") as f:
            return json.load(f)
    body = d.get(url).decode("utf-8", "replace")
    rec = {"url": url}
    m = re.search(r'<span class="artist-and-dob">(.*?)</span>', body, re.S)
    rec["artist"] = text(m.group(1)) if m else None
    m = re.search(r"<h2>(.*?)<span class=\"year\">(.*?)</span>", body, re.S)
    rec["title"] = text(m.group(1)).rstrip(",") if m else None
    rec["year"] = text(m.group(2)) if m else None
    m = re.search(r'<div id="artwork-content">(.*?)</div>', body, re.S)
    rec["text"] = clean(m.group(1)) if m else None
    rec["fields"] = {text(k): text(v) for k, v in re.findall(r"<tr>\s*<td>(.*?)</td>\s*<td>(.*?)</td>", body, re.S)}
    m = re.search(r"media=(https%3A%2F%2Fimma\.ie%2Fwp-content%2Fuploads%2F[^&\"]+)", body)
    rec["image"] = html.unescape(m.group(1)).replace("%3A", ":").replace("%2F", "/") if m else None
    rec["onView"] = ">On view<" in body or "On view:" in body
    os.makedirs(os.path.dirname(cache), exist_ok=True)
    with open(cache, "w", encoding="utf-8") as f:
        json.dump(rec, f, ensure_ascii=False)
    return rec


def main():
    d = Downloader(MUSEUM, delay=1.0, workers=1)
    d.max_side = 1200
    urls = listing(d)
    print(f"{MUSEUM}: {len(urls)} works on display", flush=True)
    restricted = []
    for url in urls:
        try:
            rec = work(d, url)
        except Exception as error:
            print(f"  {url}: {error}", file=sys.stderr)
            continue
        if not rec["image"] or not rec["title"]:
            continue
        f = rec["fields"]
        artist = re.sub(r",\s*\d{4}.*$", "", rec["artist"] or "").strip() or None
        restricted.append({
            "id": f.get("Item Number") or url.rstrip("/").rsplit("/", 1)[-1],
            "title": rec["title"],
            "artist": artist,
            "creatorInfo": creator_line(rec["artist"], rec["year"]),
            "details": details_line(f.get("Medium"), f.get("Dimensions")),
            "url": url,
            "imageURL": rec["image"],
            "onView": True,
            "writeup": rec["text"],
            "_downloadURL": rec["image"],
        })
    d.finish([], restricted, {
        "source": "imma.ie (collection list with the site's 'On display' filter, and work pages)",
        "endpoint": f"{SITE}/collection/?_sfm_artwork_on_display=1",
        "selection": "works the site's 'On display' filter returns, with an image",
        "imageLicense": "copyright enquiries go to IMMA: all restricted (internal use only)",
        "terms": SITE,
    })


if __name__ == "__main__":
    sys.exit(main())
