#!/usr/bin/env python3
"""Museum of Contemporary Art Chicago: its collection pages on mcachicago.org.

Source: the museum's WordPress site. The collection explorer https://mcachicago.org/art-artists/collection/
has an "On View" filter (?on-view=1, ~29 works, 20 a page: /page/N/?on-view=1). Each object page
/art-artists/collection/<slug>/ gives the title, date, artist, medium, dimensions, credit line and tags, and
the photos (collection.mcachicago.org/p<number>.jpg, up to ~1,600 px; we keep the first, shrunk to 1,200 px).
The page shows no object number, so ids are "mca-<slug>". robots.txt only disallows /wp/wp-admin/; one
request a second.

Selection: works the site marks On View (onView true), paintings and sculpture first.
(--all: every collection object with a photo, ~3,000 objects; not used by default.)

Rights: contemporary art; no licence is stated, so every work goes to restricted.json with the museum's web
image in images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/mcachicago.py [--all]
"""

import html
import re
import sys

from common import Downloader, creator_line, details_line
from sitepages import page, text

MUSEUM_ID = "museum-of-contemporary-art-chicago"
SITE = "https://mcachicago.org"
LIST = SITE + "/art-artists/collection/"
FIRST = ("painting", "sculpture")


def listing(d, on_view):
    query = "?on-view=1" if on_view else ""
    slugs, n = [], 1
    while n < 300:
        url = (LIST if n == 1 else f"{LIST}page/{n}/") + query
        body = page(d, url, f"list-{'onview' if on_view else 'all'}-{n:03d}")
        found = [s for s in re.findall(r'href="https://mcachicago\.org/art-artists/collection/([^"/?]+)/"', body)
                 if s != "page" and s not in slugs]
        total = re.search(r'js-result-total">(\d+)', body)
        slugs += list(dict.fromkeys(found))
        if not found or (total and len(slugs) >= int(total.group(1))):
            return slugs
        n += 1
    return slugs


def parse(slug, body):
    top = body.split('class="c-ph-collection-object__top', 1)[-1].split('c-ph-collection-object__media', 1)[0]
    title = re.search(r"<h1[^>]*>(.*?)</h1>", top, re.S)
    meta = [text(m) for m in re.findall(r'<p class="f-body-sm-light">(.*?)</p>', top, re.S)]
    date = next((m for m in meta if m and re.search(r"\d{4}", m) and "<a" not in m), None)
    artist = ", ".join(text(a) for a in re.findall(r'href="https://mcachicago\.org/art-artists/artists/[^"]+">(.*?)</a>', top, re.S)) or None
    fields = dict((text(k), text(v)) for k, v in re.findall(
        r'<dt class="o-description-title">(.*?)</dt>\s*<dd class="o-description[^"]*">(.*?)</dd>', body, re.S))
    slider = body.split('aria-label="Artwork Images"', 1)
    image = re.search(r'<img src="(https://collection\.mcachicago\.org/[^"]+\.jpg)"', slider[1]) if len(slider) > 1 else None
    tags = fields.get("Tags")
    return tags, {
        "id": f"mca-{slug}",
        "title": text(title.group(1)) if title else "Untitled",
        "artist": artist,
        "creatorInfo": creator_line(artist, date),
        "details": details_line(fields.get("Medium"), fields.get("Dimensions"), fields.get("Credit")),
        "url": f"{LIST}{slug}/",
        "imageURL": html.unescape(image.group(1)) if image else None,
    }


def run():
    everything = "--all" in sys.argv
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    d.max_side = 1200
    on_view = set(listing(d, True))
    slugs = listing(d, False) if everything else sorted(on_view)
    print(f"{MUSEUM_ID}: {len(on_view)} works on view; reading {len(slugs)} object pages")
    records = []
    for n, slug in enumerate(slugs, 1):
        try:
            body = page(d, f"{LIST}{slug}/", "object-" + slug)
        except Exception as error:
            print(f"  {slug}: {error}")
            continue
        tags, rec = parse(slug, body)
        if not rec["imageURL"]:
            continue
        rec["onView"] = slug in on_view or None
        low = (tags or "").lower()
        records.append((0 if rec["onView"] else 1, 0 if any(w in low for w in FIRST) else 1, rec))
        if n % 200 == 0:
            print(f"  {n}/{len(slugs)} object pages")
    records.sort(key=lambda p: p[:2])
    restricted = [{**{k: v for k, v in rec.items() if v is not None}, "_downloadURL": rec["imageURL"]}
                  for _, _, rec in records[:3000]]
    d.finish([], restricted, {
        "source": "mcachicago.org collection explorer (On View filter) and object pages",
        "endpoint": LIST + "?on-view=1",
        "selection": ("works marked On View, then every other collection object with a photo" if everything
                      else "works the site marks On View") + ", paintings and sculpture first",
        "imageLicense": "no licence stated (contemporary art): internal use only",
        "terms": SITE + "/terms-of-use/",
    })


if __name__ == "__main__":
    run()
