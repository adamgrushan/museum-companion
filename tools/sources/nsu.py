#!/usr/bin/env python3
"""NSU Art Museum Fort Lauderdale (Museum of Art Fort Lauderdale): its Collections Online (MINISIS M2A).

Source: https://collection.nsuartmuseum.org/, the museum's own collection search. Its sitemap (Siteindex.xml
-> Site1.xml) lists every object record (9,746 distinct ids on 2026-11-26) as
mwebcgi/mweb.exe?request=record&id=<n>&type=101; each record page gives the artist and life dates, title, date,
medium, dimensions, credit line and accession number, exhibitions, a copyright line and the image
(/MWEBimages/<accession>/<accession>webL.jpg). robots.txt has no rules; we go at one request a second and keep
only the record's fields (the pages are ~130 KB of WordPress).

Selection: the site doesn't say what is on view: every collection object with an image and a title (9,499 of
the 9,746 records on 2026-11-26), paintings and sculpture first. Every record page has to be read to know its
medium and image, so a full run reads them all.

Rights: the site says images may be protected by copyright and gives per-work copyright lines; nothing is
marked public domain, so every work goes to restricted.json with the museum's web image in images-restricted/
for internal use only (see common.py).

Usage: python3 tools/sources/nsu.py
"""

import html
import json
import os
import re
import sys

from common import Downloader, creator_line, details_line
from sitepages import text

MUSEUM_ID = "museum-of-art-fort-lauderdale"
SITE = "https://collection.nsuartmuseum.org"
PAINTING = ("oil", "acrylic", "tempera", "gouache on canvas", "on canvas", "on panel", "on board", "encaustic", "enamel on")
SCULPTURE = ("bronze", "marble", "wood", "stone", "steel", "ceramic", "terracotta", "plaster", "resin", "glass", "aluminum",
             "fiberglass", "iron", "carved", "cast")
PAPER = ("watercolor", "drawing", "pastel", "charcoal", "graphite", "ink", "pencil", "crayon", "gouache")


def fields(body):
    out = {}
    img = re.search(r"<img id='image1' src='([^']*)'", body)
    out["image"] = img.group(1) if img and img.group(1).strip() else None
    data = body.split('class="mweb-detail-data"', 1)[-1]
    containers = re.findall(r'<div class="mweb-detail-container"[^>]*>(.*?)</div>', data, re.S)
    artist = re.search(r'<p class="mw-h3">(.*?)</p>\s*<span class="mw-text">(.*?)</span>', data, re.S)
    out["artist"] = text(artist.group(1)) if artist else None
    out["life"] = text(artist.group(2)) if artist else None
    title = re.search(r'<p class="mw-title">(.*?)</p>', data, re.S)
    if title:
        parts = re.findall(r'<span style="font-style:italic">(.*?)</span>', title.group(1), re.S)
        out["title"] = text(re.sub(r"<script.*?</script>", "", parts[0], flags=re.S)) if parts else None
        dates = [d for d in re.findall(r'var a = "([^"]*)"', title.group(1)) if d]
        out["date"] = html.unescape(dates[-1]) if dates else None
    texts = [text(re.sub(r"<script.*?</script>", "", c, flags=re.S)) for c in containers]
    texts = [t for t in texts if t]
    # after artist and title: medium, then (dimensions are in their own div), then credit + accession number
    medium = re.search(r'<div class="mweb-detail-container">\s*<p class="mw-text">(.*?)(?:<span|</p>)', data, re.S)
    out["medium"] = text(medium.group(1)) if medium else None
    dims = re.search(r'<div id="dimensionsDiv"[^>]*>(.*?)</div>', data, re.S)
    out["dimensions"] = "; ".join(filter(None, (text(p) for p in re.findall(r'<p class=.?sliceVal.?>(.*?)</p>', dims.group(1), re.S)))) or None if dims else None
    credit = re.search(r'<p class="mw-text">([^<]*?)<br />\s*([^<]+?)</p>', data, re.S)
    out["credit"] = html.unescape(credit.group(1)).strip() if credit else None
    out["number"] = html.unescape(credit.group(2)).strip() if credit else None
    desc = re.search(r'<div id="descriptionDiv"[^>]*>(.*?)</div>', data, re.S)
    out["description"] = text(desc.group(1)) if desc else None
    copyright_line = re.search(r'<p class="padBtmTen">(.*?)</p>', body, re.S)
    out["copyright"] = text(re.sub(r"<script.*?</script>", "", copyright_line.group(1), flags=re.S)) if copyright_line else None
    return out


def metric_after(dims):
    """'Object: 25 in x 25 in x 2.25 cm (63.5 cm x 63.5 cm x .886 in)' -> 'Object: 25 in x 25 in x 0.886 in (63.5 cm x
    63.5 cm x 2.25 cm)'. The app reads the first two measurements in cm, mm or m as height and width, so a side entered
    in cm (with its inches in the brackets) mustn't come before the others, and ".953 cm" must be "0.953 cm"."""
    if not dims:
        return dims
    dims = re.sub(r"(?<![\d.])\.(\d)", r"0.\1", dims)

    def swap(m):
        left, right = re.split(r"\s+x\s+", m.group(1)), re.split(r"\s+x\s+", m.group(2))
        if len(left) != len(right):
            return m.group(0)
        pairs = [(b, a) if re.search(r"\b(cm|mm|m)$", a) else (a, b) for a, b in zip(left, right)]
        return " x ".join(a for a, _ in pairs) + " (" + " x ".join(b for _, b in pairs) + ")"

    return re.sub(r"(\d[^;()]*?)\s*\(([^()]*)\)", swap, dims)


def record(d, rid):
    path = os.path.join(d.cache, "rec", f"{rid}.json")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    body = d.get(f"{SITE}/mwebcgi/mweb.exe?request=record&id={rid}&type=101").decode("utf-8", "replace")
    if re.search(r"just a moment|cf-chl|challenge-platform|attention required", body[:20000], re.I):
        raise SystemExit("NSU: Cloudflare challenge page; stopped (rerun later to resume)")
    out = fields(body)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".part", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)
    os.replace(path + ".part", path)
    return out


def rank(rec):
    medium = (rec.get("medium") or "").lower()
    if any(w in medium for w in PAINTING) or any(w in medium for w in SCULPTURE):
        return 0
    return 1 if any(w in medium for w in PAPER) else 2


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    sitemap = d.get(SITE + "/Site1.xml").decode("utf-8")
    ids = list(dict.fromkeys(re.findall(r"request=record&amp;id=(\d+)&amp;type=101", sitemap)))
    print(f"{MUSEUM_ID}: {len(ids)} records in the sitemap")
    records = []
    for n, rid in enumerate(ids, 1):
        try:
            rec = record(d, rid)
        except SystemExit:
            raise
        except Exception as error:
            print(f"  {rid}: {error}", file=sys.stderr)
            continue
        if rec.get("image") and rec.get("title"):
            records.append((rid, rec))
        if n % 500 == 0:
            print(f"  {n}/{len(ids)} records, {len(records)} with images", flush=True)
    records.sort(key=lambda p: rank(p[1]))
    restricted, seen = [], set()
    for rid, rec in records:
        number = rec.get("number") or f"nsu-{rid}"
        if number in seen:
            number = f"{number} ({rid})"
        seen.add(number)
        artist = rec.get("artist")
        url = SITE + rec["image"]
        restricted.append({
            "id": number,
            "title": rec["title"],
            "artist": artist,
            "creatorInfo": creator_line(f"{artist} ({rec['life']})" if artist and rec.get("life") else artist,
                                        None if rec.get("date") == "n.d." else rec.get("date")),
            "details": details_line(rec.get("medium"), metric_after(rec.get("dimensions")), rec.get("credit")),
            "url": f"{SITE}/mwebcgi/mweb.exe?request=record&id={rid}&type=101",
            "imageURL": url,
            "writeup": rec.get("description"),
            "_downloadURL": url,
        })
    d.finish([], restricted, {
        "source": "collection.nsuartmuseum.org (the museum's MINISIS Collections Online: record pages from its sitemap)",
        "endpoint": SITE + "/Site1.xml",
        "selection": "the site doesn't say what is on view: every collection object with an image, paintings and "
                     "sculpture first",
        "imageLicense": "may be in copyright (per-work copyright lines): internal use only",
        "terms": "https://nsuartmuseum.org/collection-2/rights-reproductions/",
    })


if __name__ == "__main__":
    run()
