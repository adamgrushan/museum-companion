#!/usr/bin/env python3
"""International Center of Photography: a sample of collection objects, from icp.org's archive pages.

icp.org/browse/archive/objects/<slug> has one page per collection object (title, photographer, date,
medium, dimensions, credit line, a web image), listed in the site's sitemap (robots.txt allows these
paths; /search/ is not touched). The pages don't mark what is on view, and every page says "Rights
Reserved", so every work goes to restricted.json with the museum's own 'displaysize' web image in
images-restricted/ (internal use only, see common.py). ICP's collection is photographs only.

Usage: python3 tools/sources/icp.py
"""

import html
import os
import re
import sys
import urllib.error

from common import Downloader, details_line, creator_line

MUSEUM_ID = "international-center-of-photography"
SITE = "https://www.icp.org"
CAP = 3000


def text(fragment):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", fragment or ""))).strip() or None


def sitemap_objects(d):
    urls = []
    index = d.get("{}/sitemap.xml".format(SITE)).decode()
    pages = re.findall(r"<loc>([^<]+)</loc>", index)
    for number, page in enumerate(pages, 1):
        path = os.path.join(d.cache, f"sitemap-{number:02d}.xml")
        if os.path.exists(path):
            body = open(path, encoding="utf-8").read()
        else:
            body = d.get(html.unescape(page)).decode()
            open(path, "w", encoding="utf-8").write(body)
        urls += [u for u in re.findall(r"<loc>([^<]+)</loc>", body) if "/browse/archive/objects/" in u]
    return list(dict.fromkeys(urls))


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    urls = sitemap_objects(d)
    step = max(1, len(urls) / (CAP * 1.08))  # a little over the cap, since some pages have no image
    sample = [urls[int(i * step)] for i in range(int(len(urls) / step))]
    print(f"{MUSEUM_ID}: {len(urls)} object pages in sitemap, sampling {len(sample)}")
    os.makedirs(os.path.join(d.cache, "objects"), exist_ok=True)
    restricted, seen = [], set()
    for number, url in enumerate(sample, 1):
        slug = url.rstrip("/").rsplit("/", 1)[-1]
        path = os.path.join(d.cache, "objects", re.sub(r"[^A-Za-z0-9._%-]", "_", slug)[:150] + ".html")
        if os.path.exists(path):
            page = open(path, encoding="utf-8").read()
        else:
            try:
                page = d.get(url).decode("utf-8", "replace")
            except urllib.error.HTTPError as error:
                if error.code in (403, 429):
                    raise SystemExit(f"stopping: HTTP {error.code} at {url}")
                continue
            open(path, "w", encoding="utf-8").write(page)
        if number % 100 == 0:
            print(f"  pages {number}/{len(sample)}")
        image = re.search(r'archive-page__header-media">\s*<img src="([^"]+)"', page)
        if not image or len(restricted) >= CAP:
            continue
        title = text((re.search(r"<h1[^>]*>(.*?)</h1>", page, re.S) or [None, ""])[1])
        artist = text((re.search(r'class="archive-page__title-link">(.*?)</a>', page, re.S) or [None, ""])[1])
        fields = {text(l): text(v) for l, v in re.findall(
            r'class="field__label">(.*?)</(?:label|div)>\s*<div class="field__item">(.*?)</div>', page, re.S)}
        accession = re.search(r"Accession No\.\s*([^<\n]+)", page)
        object_id = text(accession.group(1)) if accession else None
        if not object_id:
            object_id = "icp-" + re.sub(r"[^a-z0-9]+", "-", slug.lower())[:60].strip("-")
        if object_id in seen:
            continue
        seen.add(object_id)
        image_url = html.unescape(image.group(1))
        restricted.append({
            "id": object_id,
            "title": title,
            "artist": artist,
            "creatorInfo": creator_line(artist, fields.get("Date")),
            "details": details_line(fields.get("Print medium"), fields.get("Dimensions")),
            "url": url,
            "imageURL": image_url,
            "_downloadURL": image_url,
            "onView": False,
        })
    d.finish([], restricted, {
        "source": "icp.org archive object pages (Drupal; sitemap.xml)", "endpoint": SITE + "/browse/archive/objects/",
        "selection": f"Object pages with a web image, evenly sampled across the sitemap's {len(urls)} objects, capped at "
                     f"{CAP} (no on-view marker online; ICP's collection is photographs, no paintings or sculpture)",
        "imageLicense": "Rights Reserved on every page: internal use only",
        "terms": "https://www.icp.org/terms-of-use",
    })


if __name__ == "__main__":
    run()
