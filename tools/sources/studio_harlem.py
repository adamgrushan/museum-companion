#!/usr/bin/env python3
"""The Studio Museum in Harlem: the online permanent collection, from studiomuseum.org artwork pages.

Source: https://www.studiomuseum.org/collection/artworks lists the collection ("nearly 9,000 works, an
early stage of sharing the collection online"); the site's sitemap.xml lists each per-artwork page
(/artworks/<slug>, 2,115 of them; robots.txt allows everything). Each page embeds its data as Next.js JSON
(__NEXT_DATA__). The site marks no works as on view, so we take every online work that has an image.
The site marks no public-domain status, so all go to restricted.json with the museum's imgix web image
(requested at 1,200 px max) in images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/studio_harlem.py
"""

import html
import json
import os
import re

from common import Downloader, clean, creator_line, details_line

MUSEUM_ID = "studio-museum-in-harlem"
SITE = "https://www.studiomuseum.org"


def next_data(page):
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', page, re.S)
    return json.loads(m.group(1)) if m else None


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    sitemap = d.get(SITE + "/sitemap.xml").decode("utf-8")
    slugs = list(dict.fromkeys(re.findall(r"<loc>https://www\.studiomuseum\.org/artworks/([^<]+)</loc>", sitemap)))
    print(f"{MUSEUM_ID}: {len(slugs)} artwork pages in the sitemap")
    restricted, no_image = [], 0
    for n, slug in enumerate(slugs, 1):
        path = os.path.join(d.cache, "artworks", slug + ".json")
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                a = json.load(f)
        else:
            try:
                data = next_data(d.get(f"{SITE}/artworks/{slug}").decode("utf-8"))
            except Exception as error:
                print(f"  {slug}: {error}")
                continue
            a = ((data or {}).get("props") or {}).get("pageProps", {}).get("artwork")
            if not a:
                continue
            a.pop("data", None)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                json.dump(a, f, ensure_ascii=False)
        if n % 200 == 0:
            print(f"  pages {n}/{len(slugs)}")
        media = [m for m in (a.get("artworkMedia") or []) if m.get("kind") == "image" and m.get("url")]
        if not media:
            no_image += 1
            continue
        image = media[0]["url"].split("?")[0]
        artists = a.get("artists") or []
        artist = ", ".join(x["title"] for x in artists) or None
        label = clean(a.get("artworkNetxExtendedLabelHtml") or "")
        accession = a.get("artworkNetxAccessionNumber") or f"studio-{a['slug']}"
        restricted.append({
            "id": accession,
            "title": html.unescape(a.get("title") or "").strip() or None,
            "artist": artist,
            "creatorInfo": creator_line(artist, a.get("artworkNetxDate")),
            "details": details_line(a.get("artworkNetxMedium"), a.get("artworkNetxDimensions")),
            "url": f"{SITE}/artworks/{a['slug']}",
            "imageURL": image,
            "_downloadURL": image + "?w=1200&h=1200&fit=max&fm=jpg&q=85",
            "writeup": label,
        })
    print(f"  {no_image} pages without an image")
    d.finish([], restricted, {
        "source": "studiomuseum.org collection pages (Next.js page data)", "endpoint": SITE + "/sitemap.xml",
        "selection": "every per-artwork page in the site's sitemap (/artworks/<slug>) that has an image; the site marks no works as on view, so this is the whole online collection (2,115 works, under the 3,000 cap)",
        "imageLicense": "in copyright / unknown: internal use only",
        "terms": "https://www.studiomuseum.org/terms-of-use",
    })


if __name__ == "__main__":
    run()
