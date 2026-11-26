#!/usr/bin/env python3
"""French museums whose online collection runs on Navigart (Videomuseum's collection platform,
www.navigart.fr/<museum>): one script for all of them.

Source: Navigart's public JSON API, the one each museum's Navigart site calls in the browser,
https://api.navigart.fr/<vault>/artworks?size=200&from=N (no token or login; api.navigart.fr's robots.txt
disallows only its documentation pages). Records hold title, authors, date, domain, description, materials,
dimensions, inventory number, copyright line and image files. Images: images.navigart.fr/1000/<file> (about
1,000 px; images.navigart.fr has no robots.txt). One request a second.

Selection: Navigart has no display status, so each museum gets its works with an image, paintings and
sculpture first (by domain), at most 3,000. Not known to be on view. Text is French (writeupDutch).

Museums (vault): contemporary-arts-museum-of-lyon (8, MAC Lyon), musee-d-art-contemporain-du-val-de-marne (29,
MAC VAL), musee-d-art-moderne-et-d-art-contemporain-de-nice (12, MAMAC Nice), carre-d-art (50, Carré d'art
Nîmes).

Rights: records carry a © line (artists' rights), so every image goes to restricted.json for internal use only
(see common.py).

Usage: python3 tools/sources/navigart.py [museum-id ...]
"""

import re
import sys

from common import Downloader, clean, creator_line, details_line

API = "https://api.navigart.fr/{vault}/artworks?size=200&from={start}"
IMAGES = "https://images.navigart.fr/1000/{file}"
MUSEUMS = {
    "contemporary-arts-museum-of-lyon": (8, "mac-lyon"),
    "musee-d-art-contemporain-du-val-de-marne": (29, "macval"),
    "musee-d-art-moderne-et-d-art-contemporain-de-nice": (12, "mamac"),
    "carre-d-art": (50, "carredart"),
}
CAP = 3000
FIRST = ("peinture", "sculpture", "installation")


def run(museum_id):
    vault, site = MUSEUMS[museum_id]
    d = Downloader(museum_id, delay=1.0, workers=1)
    records, start = [], 0
    while True:
        data = d.json(API.format(vault=vault, start=start), cache_name=f"artworks-{start:06d}.json")
        records += data["results"]
        start += 200
        if start >= data["totalCount"] or not data["results"]:
            break
    with_image = []
    for r in records:
        art = ((r.get("_source") or {}).get("ua") or {}).get("artwork") or {}
        medias = [m for m in art.get("medias") or [] if m.get("type") == "image" and m.get("file_name")]
        if medias:
            with_image.append((art, medias[0]))
    first = [x for x in with_image if any(w in (x[0].get("domain") or "").lower() for w in FIRST)]
    rest = [x for x in with_image if x not in first]
    chosen = (first + rest)[:CAP]
    print(f"{museum_id}: {len(records)} works, {len(with_image)} with an image, taking {len(chosen)}", flush=True)
    restricted = []
    for art, media in chosen:
        url = IMAGES.format(file=media["file_name"])
        artist = (art.get("authors_notice") or "").strip() or None
        restricted.append({
            "id": art.get("inventory") or art["_id"],
            "title": art.get("title_notice") or art.get("title_list") or "Sans titre",
            "artist": artist,
            "creatorInfo": creator_line(artist, art.get("date_creation")),
            "details": details_line(art.get("domain_denomination"), (art.get("mst") or "").replace("\n", ", "),
                                    art.get("dimensions")),
            "url": f"https://www.navigart.fr/{site}/artworks/{art.get('slug') or art['_id']}",
            "imageURL": url,
            "writeupDutch": clean(re.sub(r"\n+", "\n", art.get("description") or "")),
            "_downloadURL": url,
        })
    d.finish([], restricted, {
        "source": f"Navigart API (api.navigart.fr/{vault}), the data behind www.navigart.fr/{site}",
        "endpoint": API.format(vault=vault, start=0),
        "selection": (f"Navigart has no display status: works with an image, paintings/sculpture/installations first "
                      f"({len(first)}), at most {CAP} (of {len(with_image)}); not known to be on view"),
        "imageLicense": "© lines per record (artists' rights): all restricted (internal use only)",
        "terms": f"https://www.navigart.fr/{site}/",
    })


if __name__ == "__main__":
    for museum_id in sys.argv[1:] or list(MUSEUMS):
        run(museum_id)
