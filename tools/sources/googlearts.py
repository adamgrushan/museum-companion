#!/usr/bin/env python3
"""Museums whose only reachable online collection is their Google Arts & Culture partner page: the assets
those pages show without scripts.

Source: artsandculture.google.com, which the museum's own site links as one of its online collections.
robots.txt allows everything but /api/ and /incognito/, so only server-rendered pages are read: the partner
page (/partner/<slug>), its collection page (/explore/collections/<slug>?c=assets) and the partner's stories
(/story/<id>) give asset links; each asset page (/asset/<slug>/<id>) gives the details list (title, creator,
date, dimensions, type, medium, rights), the museum's English text and the image (lh3.googleusercontent.com,
=s1200, 1,200 px; its /robots.txt answers 400, which RFC 9309 treats as no restrictions). The rest of a partner's assets load only through /api/, which robots.txt disallows, so they
are left out. One request a second.

Selection: Google Arts & Culture doesn't say what is on view: every asset of the partner the pages above link,
except photos about the museum's own history.
  brohan-museum  Bröhan Museum, Berlin (partner broehan-museum: 56 assets, of which the pages show 33; its
                 listed collection, the Deutsche Digitale Bibliothek, answers with an Anubis proof-of-work
                 page, and its API needs a registered key; Europeana answers with a Cloudflare challenge;
                 Bildindex's robots.txt disallows everyone but Googlebot)

Rights: "© <museum>, Photo: ..." on every asset, so every work goes to restricted.json with the image in
images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/googlearts.py [museum-id ...]
"""

import html
import json
import re
import sys

from common import Downloader, clean, creator_line, details_line
from sitepages import page, text

SITE = "https://artsandculture.google.com"
MUSEUMS = {
    # museum id: (partner slug, asset ids to leave out and why)
    "brohan-museum": ("broehan-museum", {
        "1wGnaAvHom5vZA": "photo of the private museum in Dahlem, 1971",
        "_QGQl-kGvKKrVQ": "photo of the private museum in Dahlem, 1971",
        "CwEp_MjcKYfGVw": "photo of the museum building, 2015",
        "agGhM9voJQAt0Q": "photo of the move to Charlottenburg, 1983",
        "fwGwIrsow1XfgQ": "photo of the founder, Karl H. Bröhan",
    }),
}


def asset_links(body):
    return {m.group(2): f"{SITE}/asset/{m.group(1)}/{m.group(2)}"
            for m in re.finditer(r'/asset/([^"\\?&/]+)/([\w-]+)', body)}


def parse(url, body):
    details = {text(k).rstrip(":"): html.unescape(clean(v) or "").strip() or None
               for k, v in re.findall(r'<li class="XD0Pkb"><span class="PUhAff">(.*?)</span>(.*?)</li>', body, re.S)}
    ld = re.search(r'<script type="application/ld\+json"[^>]*>(.*?)</script>', body, re.S)
    ld = json.loads(ld.group(1))[0] if ld else {}
    image = (ld.get("image") or {}).get("contentUrl") or ld.get("thumbnailUrl")
    writeup = re.search(r'<section class="WDSAyb QwmCXd"><div>(.*?)</div></section>', body, re.S)
    creator = details.get("Creator")
    if creator:  # "Hector Guimard, Hector Guimard, Paris": the same name twice, then the maker's place
        names = []
        for part in [p.strip() for p in creator.split(",")]:
            if part and part not in names:
                names.append(part)
        creator = ", ".join(names)
    asset = url.rstrip("/").rsplit("/", 1)[1]
    return {
        "id": f"GAC {asset}",
        "title": details.get("Title") or html.unescape(ld.get("name") or "Untitled"),
        "artist": creator,
        "creatorInfo": creator_line(creator, details.get("Date Created") or details.get("Date")),
        "details": details_line(details.get("Type"), details.get("Medium"), details.get("Physical Dimensions"),
                                details.get("Rights")),
        "url": ld.get("url") or url,
        "imageURL": image,
        "writeup": html.unescape(clean(writeup.group(1)) or "") or None if writeup else ld.get("description"),
        "_downloadURL": image,
    }


def run(museum_id):
    slug, skip = MUSEUMS[museum_id]
    d = Downloader(museum_id, delay=1.0, workers=1)
    partner = page(d, f"{SITE}/partner/{slug}", "partner")
    assets = asset_links(partner)
    assets.update(asset_links(page(d, f"{SITE}/explore/collections/{slug}?c=assets", "collection")))
    for story in sorted(set(re.findall(r'/story/([\w-]+)', partner))):
        assets.update(asset_links(page(d, f"{SITE}/story/{story}", f"story-{story}")))
    total = re.search(r'\["viewAllCollectionButtonLabel","View all (\d+)"\]', partner)
    print(f"{museum_id}: {len(assets)} asset links on the partner, collection and story pages "
          f"(the partner has {total.group(1) if total else '?'})", flush=True)
    restricted = []
    for asset, url in sorted(assets.items()):
        if asset in skip:
            continue
        try:
            body = page(d, url, f"asset-{asset}")
        except Exception as error:
            print(f"  {url}: {error}", file=sys.stderr)
            continue
        if f'href="/partner/{slug}"' not in body:  # an asset of another partner
            continue
        record = parse(url, body)
        if record["imageURL"]:
            restricted.append(record)
    d.finish([], restricted, {
        "source": f"Google Arts & Culture partner {slug}: asset pages linked from its partner, collection and "
                  f"story pages (server-rendered only; /api/ is disallowed by robots.txt)",
        "endpoint": f"{SITE}/partner/{slug}",
        "selection": "every asset those pages link, except photos about the museum's own history; not known to be "
                     "on view",
        "imageLicense": "© the museum (stated on every asset): internal use only",
        "terms": "https://policies.google.com/terms",
    })


if __name__ == "__main__":
    for museum_id in sys.argv[1:] or list(MUSEUMS):
        run(museum_id)
