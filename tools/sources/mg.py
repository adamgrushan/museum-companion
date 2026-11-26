#!/usr/bin/env python3
"""Moderna galerija Ljubljana (MG+) and the Museum of Contemporary Art Metelkova (+MSUM): works from their
shared online collection, zbirke.mg-lj.si.

Source: the public website pages (no token or login; the site has no robots.txt): the five collection
lists /si/zbirke/?collectiontype=N&page=P (30 works a page) and each work's page /artwork/?id=N (artist,
title, year, dimensions, materials, techniques, type, inventory number, collection). Images: the largest
rendition the site links, /thumbs/<hash>/640x480/<hash>.jpg. One request a second.

Selection: the site has no display status, so this takes every work with an image, split by the work's
collection: the "2000+" collection (contemporary art since 2000, shown at MSUM Metelkova) goes to
museum-of-contemporary-art-metelkova; the painting, sculpture, photography and drawings & prints collections
go to museum-of-modern-art-ljubljana (Moderna galerija). Not known to be on view.

Rights: no licence is given, so every image goes to restricted.json for internal use only (see common.py).

Usage: python3 tools/sources/mg.py
"""

import html
import json
import os
import re
import sys

from common import Downloader, creator_line, details_line

SITE = "https://zbirke.mg-lj.si"
TYPES = (2, 3, 11, 12, 13)
MG, MSUM = "museum-of-modern-art-ljubljana", "museum-of-contemporary-art-metelkova"


def text(fragment):
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", fragment or ""))).strip() or None


def listing(d, kind):
    ids, page = [], 0
    while True:
        path = os.path.join(d.cache, "list", f"{kind}-{page:03d}.json")
        if os.path.exists(path):
            with open(path) as f:
                found = json.load(f)
        else:
            body = d.get(f"{SITE}/si/zbirke/?collectiontype={kind}&page={page}").decode("utf-8", "replace")
            found = re.findall(r'href="/artwork/\?id=(\d+)"><div[^>]*><img src="/thumbs/([0-9a-f]+)/', body)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as f:
                json.dump(found, f)
        ids += [tuple(x) for x in found]
        if len(found) < 30:
            return ids
        page += 1


def artwork(d, art_id):
    path = os.path.join(d.cache, "art", f"{art_id}.json")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    body = d.get(f"{SITE}/artwork/?id={art_id}").decode("utf-8", "replace")
    m = re.search(r'<table width="100%" id="artworkmetadata">(.*?)</table>', body, re.S)
    fields = {}
    for th, td in re.findall(r"<th[^>]*>(.*?)</th><td>(.*?)</td>", m.group(1) if m else "", re.S):
        fields[text(th).rstrip(":").strip()] = text(td)
    m = re.search(r'href="(/thumbs/[0-9a-f]+/640x480/[0-9a-f]+\.jpg)"', body)
    out = {"fields": fields, "image": SITE + m.group(1) if m else None}
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)
    return out


def main():
    d = {MG: Downloader(MG, delay=1.0, workers=1), MSUM: Downloader(MSUM, delay=1.0, workers=1)}
    fetch = d[MG]  # one pacer for the site
    restricted = {MG: [], MSUM: []}
    seen = set()
    for kind in TYPES:
        items = listing(fetch, kind)
        print(f"collection type {kind}: {len(items)} works", flush=True)
        for art_id, _ in items:
            if art_id in seen:
                continue
            seen.add(art_id)
            try:
                rec = artwork(fetch, art_id)
            except Exception as error:
                print(f"  {art_id}: {error}", file=sys.stderr)
                continue
            f = rec["fields"]
            if not rec["image"]:
                continue
            collection = f.get("Zbirka") or ""
            museum = MSUM if "2000" in collection else MG
            artist = f.get("Umetnik(i)")
            out = {
                "id": f.get("Inventarna številka") or f"mg-{art_id}",
                "title": f.get("Naslov") or "Brez naslova",
                "artist": artist,
                "creatorInfo": creator_line(artist, f.get("Leto nastanka")),
                "details": details_line(f.get("Tip dela"), ", ".join(x for x in (f.get("Materiali"), f.get("Tehnike")) if x),
                                        (f.get("Mere") or "").rstrip(", ") or None),
                "url": f"{SITE}/artwork/?id={art_id}",
                "imageURL": rec["image"],
                "_downloadURL": rec["image"],
            }
            restricted[museum].append(out)
    for museum, detail in ((MG, "the painting, sculpture, photography and drawings & prints collections"),
                           (MSUM, "the 2000+ collection")):
        d[museum].finish([], restricted[museum], {
            "source": "zbirke.mg-lj.si (MG+MSUM online collection: collection lists and work pages)",
            "endpoint": f"{SITE}/si/zbirke/",
            "selection": f"no display status: every work with an image in {detail}; not known to be on view",
            "imageLicense": "no licence given: all restricted (internal use only); 640 px renditions",
            "terms": SITE,
        })


if __name__ == "__main__":
    main()
