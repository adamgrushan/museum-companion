#!/usr/bin/env python3
"""Turn the scraped datasets into the catalog bundled with the app.

Writes MuseumCompanion/Resources/Collection/collection.json covering both museums.

- Van Gogh Museum (data/vgm): bundles one reference image per artwork (<objectNumber>.jpg,
  long edge 512 px) that the result card shows.
- Rijksmuseum (data/rijks): no bundled images (the card loads them from the museum's IIIF
  server); 512 px copies go to data/rijks/refs512/ for building the identification index
  offline (research/identification/app_harness build-index), which is bundled instead.

Usage: python3 tools/build_app_catalog.py [--size 512]
"""

import argparse
import json
import os
import re
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def resize(src, dst, size):
    if not os.path.exists(dst):
        subprocess.run(["sips", "-Z", str(size), "-s", "formatOptions", "80", src, "--out", dst],
                       check=True, stdout=subprocess.DEVNULL)


def van_gogh(data, out, size):
    entries = []
    for obj in json.load(open(os.path.join(data, "collection.json"))):
        src = os.path.join(data, obj.get("image") or "")
        if not obj.get("image") or not os.path.exists(src) or not obj.get("title"):
            continue
        resize(src, os.path.join(out, f"{obj['objectNumber']}.jpg"), size)
        entries.append({
            "id": obj["objectNumber"], "museum": "vgm", "title": obj["title"],
            "artist": obj.get("artist"), "creatorInfo": obj.get("creatorInfo"), "details": obj.get("details"),
            "writeup": obj.get("writeup"), "writeupDutch": None, "url": obj["url"], "imageURL": None,
            "onView": bool(obj.get("onView")), "wikipediaTitle": None, "artistWikipediaTitle": None,
        })
    return entries


def rijksmuseum(data, size):
    translations_path = os.path.join(data, "translations.json")
    translations = json.load(open(translations_path)) if os.path.exists(translations_path) else {}
    links_path = os.path.join(data, "wikipedia.json")
    links = json.load(open(links_path)) if os.path.exists(links_path) else {"paintings": {}, "artists": {}}
    refs = os.path.join(data, "refs512")
    os.makedirs(refs, exist_ok=True)
    entries = []
    for obj in json.load(open(os.path.join(data, "collection.json"))):
        src = os.path.join(data, obj.get("image") or "")
        if not obj.get("image") or not os.path.exists(src) or not obj.get("title"):
            continue
        resize(src, os.path.join(refs, f"{obj['objectNumber']}.jpg"), size)
        artist = obj["creators"][0] if obj.get("creators") else None
        creator_info = ", ".join(p for p in [artist, obj.get("date")] if p)
        details = ", ".join(p for p in [obj.get("materials"), obj.get("dimensions")] if p)
        painting = links["paintings"].get(obj["objectNumber"], {})
        # The museum's own creator links first, else Wikidata's; prefer one with a Wikipedia article.
        artist_qids = obj.get("creatorWikidata") or painting.get("creators", [])
        artist_qid = next((q for q in artist_qids if links["artists"].get(q)), artist_qids[0] if artist_qids else None)
        artist_links = links["artists"].get(artist_qid) or {}
        entries.append({
            "id": obj["objectNumber"], "museum": "rijks", "title": obj["title"],
            "artist": artist, "creatorInfo": creator_info or None, "details": details or None,
            # English: the museum's own if any (none so far), else the machine translation of the Dutch.
            "writeup": obj.get("descriptionEN") or translations.get(obj["objectNumber"]),
            "writeupDutch": obj.get("descriptionNL"), "url": obj["url"],
            "imageURL": f"https://iiif.micr.io/{obj['iiif']}/full/400,/0/default.jpg",
            "onView": True, "wikipediaTitle": painting.get("enwiki"),
            "artistWikipediaTitle": artist_links.get("enwiki"),
            "galleryText": obj.get("galleryTextEN"),
            "provenance": readable_provenance(obj.get("provenanceEN")),
            "wikidataID": painting.get("qid"),
            "artistWikidataID": artist_qid,
            "dutchWikipediaTitle": painting.get("nlwiki"),
            "artistDutchWikipediaTitle": artist_links.get("nlwiki"),
        })
    return entries


def readable_provenance(text):
    """Drop the archive citations ({...}) and quoted old-Dutch archive passages from a provenance."""
    if not text:
        return None
    text = re.sub(r"\{[^}]*\}", "", text)
    text = re.sub(r":\s*'[^']*'", "", text)
    text = re.sub(r"\s+", " ", text).replace(" ;", ";").replace(" .", ".").strip(" ;")
    return text or None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vgm", default=os.path.join(ROOT, "data/vgm"))
    ap.add_argument("--rijks", default=os.path.join(ROOT, "data/rijks"))
    ap.add_argument("--out", default=os.path.join(ROOT, "MuseumCompanion/Resources/Collection"))
    ap.add_argument("--size", type=int, default=512)
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    vgm = van_gogh(args.vgm, args.out, args.size)
    rijks = rijksmuseum(args.rijks, args.size) if os.path.exists(os.path.join(args.rijks, "collection.json")) else []
    catalog = vgm + rijks
    with open(os.path.join(args.out, "collection.json"), "w") as f:
        json.dump(catalog, f, ensure_ascii=False, indent=1)
    print(f"{len(vgm)} Van Gogh Museum + {len(rijks)} Rijksmuseum artworks → {args.out}/collection.json")
    if rijks:
        print(f"  Rijksmuseum: {sum(bool(a['writeup']) for a in rijks)} with an English description (translated), "
              f"{sum(bool(a['writeupDutch']) for a in rijks)} Dutch, {sum(bool(a['wikipediaTitle']) for a in rijks)} with "
              f"their own Wikipedia article, {sum(bool(a['artistWikipediaTitle']) for a in rijks)} with an artist article")


if __name__ == "__main__":
    main()
