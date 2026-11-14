#!/usr/bin/env python3
"""Turn the scraped museum datasets into pack sources for build_pack.py.

Writes build/pack-sources/<museum-id>/{museum.json, artworks.json, images/} for each museum,
in the layout of docs/cloud-data.md ("Producing museum data"):

- van-gogh-museum, from data/vgm (tools/scrape_vgm.py): everything on view plus every painting.
  The museum's own text is also the narration, spoken as is, as the app always did for this museum.
- rijksmuseum, from data/rijks (tools/scrape_rijks.py, resolve_wikipedia.py and
  translate_descriptions.swift): the paintings on display. No narration: the app writes one live
  from the museum's texts, Wikipedia and Wikidata. imageURL is the museum's IIIF image.

Works without a title or an image are left out. Images are hard links to the scraped originals
(nothing is copied); build_pack.py resizes them to 512 px.

Usage: python3 tools/packs/make_sources.py [--vgm data/vgm] [--rijks data/rijks] [--out build/pack-sources]
"""

import argparse
import json
import os
import re
import shutil
import sys

from build_pack import safe_image_names

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

VAN_GOGH_MUSEUM = {
    "id": "van-gogh-museum", "name": "Van Gogh Museum", "city": "Amsterdam", "country": "Netherlands",
    "countryCode": "NL", "latitude": 52.3584, "longitude": 4.8811, "website": "https://www.vangoghmuseum.nl/en",
}
RIJKSMUSEUM = {
    "id": "rijksmuseum", "name": "Rijksmuseum", "city": "Amsterdam", "country": "Netherlands",
    "countryCode": "NL", "latitude": 52.3600, "longitude": 4.8852, "website": "https://www.rijksmuseum.nl/en",
}


def load_json(path, default=None):
    if default is not None and not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def usable(obj, data):
    """The image file a scraped record points at, or None if the work can't be packed."""
    if not obj.get("image") or not obj.get("title"):
        return None
    path = os.path.join(data, obj["image"])
    return path if os.path.isfile(path) else None


def van_gogh(data):
    """[(image path, artworks.json record)] for the Van Gogh Museum."""
    works = []
    for obj in load_json(os.path.join(data, "collection.json")):
        image = usable(obj, data)
        if not image:
            continue
        works.append((image, {
            "id": obj["objectNumber"], "title": obj["title"],
            "artist": obj.get("artist"), "creatorInfo": obj.get("creatorInfo"), "details": obj.get("details"),
            "url": obj["url"], "onView": bool(obj.get("onView")),
            "writeup": obj.get("writeup"),
            # What the app has always said for this museum after the title: the museum's own text.
            # The few works without one get a narration written live instead.
            "narration": obj.get("writeup"),
        }))
    return works


def rijksmuseum(data):
    """[(image path, artworks.json record)] for the Rijksmuseum."""
    translations = load_json(os.path.join(data, "translations.json"), {})
    links = load_json(os.path.join(data, "wikipedia.json"), {"paintings": {}, "artists": {}})
    works = []
    for obj in load_json(os.path.join(data, "collection.json")):
        image = usable(obj, data)
        if not image:
            continue
        artist = obj["creators"][0] if obj.get("creators") else None
        creator_info = ", ".join(p for p in [artist, obj.get("date")] if p)
        details = ", ".join(p for p in [obj.get("materials"), obj.get("dimensions")] if p)
        painting = links["paintings"].get(obj["objectNumber"], {})
        # The museum's own creator links first, else Wikidata's; prefer one with a Wikipedia article.
        artist_qids = obj.get("creatorWikidata") or painting.get("creators", [])
        artist_qid = next((q for q in artist_qids if links["artists"].get(q)), artist_qids[0] if artist_qids else None)
        artist_links = links["artists"].get(artist_qid) or {}
        works.append((image, {
            "id": obj["objectNumber"], "title": obj["title"],
            "artist": artist, "creatorInfo": creator_info or None, "details": details or None,
            "url": obj["url"],
            "imageURL": f"https://iiif.micr.io/{obj['iiif']}/full/400,/0/default.jpg" if obj.get("iiif") else None,
            "onView": True,
            # English: the museum's own if any (none so far), else the machine translation of the Dutch.
            "writeup": obj.get("descriptionEN") or translations.get(obj["objectNumber"]),
            "writeupDutch": obj.get("descriptionNL"),
            "galleryText": obj.get("galleryTextEN"),
            "provenance": readable_provenance(obj.get("provenanceEN")),
            "wikipediaTitle": painting.get("enwiki"),
            "artistWikipediaTitle": artist_links.get("enwiki"),
            "dutchWikipediaTitle": painting.get("nlwiki"),
            "artistDutchWikipediaTitle": artist_links.get("nlwiki"),
            "wikidataID": painting.get("qid"),
            "artistWikidataID": artist_qid,
        }))
    return works


def readable_provenance(text):
    """Drop the archive citations ({...}) and quoted old-Dutch archive passages from a provenance."""
    if not text:
        return None
    text = re.sub(r"\{[^}]*\}", "", text)
    text = re.sub(r":\s*'[^']*'", "", text)
    text = re.sub(r"\s+", " ", text).replace(" ;", ";").replace(" .", ".").strip(" ;")
    return text or None


def link_or_copy(source, destination):
    try:
        os.link(source, destination)
    except OSError:  # another volume, or a file system without hard links
        shutil.copy2(source, destination)


def write_source(out, museum, works):
    """Replaces <out>/<museum id>/ with museum.json, artworks.json and images/ (hard links)."""
    final = os.path.join(out, museum["id"])
    staging = os.path.join(out, f".{museum['id']}.tmp")
    shutil.rmtree(staging, ignore_errors=True)
    os.makedirs(os.path.join(staging, "images"))
    records = []
    names = safe_image_names([record["id"] for _, record in works], extension="")
    for (image, record), stem in zip(works, names):
        name = stem + (os.path.splitext(image)[1].lower() or ".jpg")
        link_or_copy(image, os.path.join(staging, "images", name))
        record = dict(record, image=f"images/{name}")
        records.append({key: value for key, value in record.items() if value is not None and value != ""})
    for name, value in (("museum.json", museum), ("artworks.json", records)):
        with open(os.path.join(staging, name), "w", encoding="utf-8") as f:
            json.dump(value, f, ensure_ascii=False, indent=1)
            f.write("\n")
    old = os.path.join(out, f".{museum['id']}.old")
    shutil.rmtree(old, ignore_errors=True)
    if os.path.exists(final):
        os.rename(final, old)
    os.rename(staging, final)
    shutil.rmtree(old, ignore_errors=True)
    return records


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--vgm", default=os.path.join(ROOT, "data/vgm"))
    ap.add_argument("--rijks", default=os.path.join(ROOT, "data/rijks"))
    ap.add_argument("--out", default=os.path.join(ROOT, "build/pack-sources"))
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    written = []
    for museum, data, collect in ((VAN_GOGH_MUSEUM, args.vgm, van_gogh), (RIJKSMUSEUM, args.rijks, rijksmuseum)):
        if not os.path.exists(os.path.join(data, "collection.json")):
            print(f"{museum['name']}: no {os.path.join(data, 'collection.json')}, skipped", file=sys.stderr)
            continue
        records = write_source(args.out, museum, collect(data))
        written.append((museum, records))
        print(f"{museum['name']}: {len(records)} artworks → {os.path.join(args.out, museum['id'])}/")
        if museum is RIJKSMUSEUM:
            print(f"  {sum('writeup' in r for r in records)} with an English description (translated), "
                  f"{sum('writeupDutch' in r for r in records)} Dutch, {sum('wikipediaTitle' in r for r in records)} with "
                  f"their own Wikipedia article, {sum('artistWikipediaTitle' in r for r in records)} with an artist article")
        else:
            print(f"  {sum('narration' in r for r in records)} with the museum's text as their narration")
    if not written:
        sys.exit("error: no museum data found (run tools/scrape_vgm.py and tools/scrape_rijks.py first)")
    print("Next, for each museum:")
    for museum, _ in written:
        print(f"  python3 tools/packs/build_pack.py {os.path.relpath(os.path.join(args.out, museum['id']))}")


if __name__ == "__main__":
    main()
