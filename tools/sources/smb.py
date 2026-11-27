#!/usr/bin/env python3
"""Staatliche Museen zu Berlin (SMB): collection objects with images, from search.smb.museum.

Source: the first-party JSON endpoint the SMB collection site's own search page calls
(https://search.smb.museum/api/objects/search-expert, no token or login; robots.txt allows everything)
for the lists, and each object's page https://search.smb.museum/en/object/obj-<id> (server-rendered, the data is
in its __NUXT_DATA__ block) for inventory number, text, dimensions and the image licence. (recherche.smb.museum
redirects to search.smb.museum.)

SMB publishes no display status (no on-view / location field; the site's status and exhibitions filters match
nothing), so "on view" can't be told: each museum gets all of its collection's objects with images, paintings
and sculpture first, and onView is left out. Destroyed works (war losses with an image) are dropped.

Museums (museum ID -> SMB org_unit and, for the Nationalgalerie, the record's `collection` text):
  gemaldegalerie-berlin   Gemäldegalerie (all)
  alte-nationalgalerie, neue-nationalgalerie, hamburger-bahnhof   Nationalgalerie, split by `collection`
  bode-museum             Skulpturensammlung und Museum für Byzantinische Kunst
  altes-museum            Antikensammlung (Pergamon Museum is closed, so the Altes Museum gets it)
  museum-of-asian-art     Museum für Asiatische Kunst
Skipped: pergamon-museum and museum-of-islamic-art-berlin (closed building), kupferstichkabinett-berlin (works on
paper, only shown in short rotating shows), berggruen-museum and scharf-gerstenberg-collection (records of the
Nationalgalerie don't say which of its sites they belong to).

Images: SMB's "extra_large" rendition (about 1,000-1,200 px). Marked Public Domain Mark / CC0: artworks.json;
anything else: restricted.json with the same image in images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/smb.py [museum-id ...]
"""

import html
import json
import os
import re
import sys
import urllib.parse

from common import Downloader, clean, creator_line, details_line

SITE = "https://search.smb.museum"
API = SITE + "/api/objects/search-expert"
PAGE = 300  # the API's maximum
SELECTION = ("SMB publishes no display status: collection objects with images, not known to be on view "
             "({detail}; all of them, paintings and sculpture first; destroyed works left out)")
MUSEUMS = {
    "gemaldegalerie-berlin": ("Gemäldegalerie", None, "all Gemäldegalerie objects with images"),
    "alte-nationalgalerie": ("Nationalgalerie", "Alte Nationalgalerie", "Nationalgalerie objects whose collection is the Alte Nationalgalerie"),
    "neue-nationalgalerie": ("Nationalgalerie", "Neue Nationalgalerie", "Nationalgalerie objects whose collection is the Neue Nationalgalerie"),
    "hamburger-bahnhof": ("Nationalgalerie", "Hamburger Bahnhof", "Nationalgalerie objects whose collection is the Hamburger Bahnhof"),
    "bode-museum": ("Skulpturensammlung und Museum für Byzantinische Kunst", None, "Skulpturensammlung und Museum für Byzantinische Kunst objects"),
    "altes-museum": ("Antikensammlung", None, "Antikensammlung objects (the Pergamon Museum is closed)"),
    "museum-of-asian-art": ("Museum für Asiatische Kunst", None, "Museum für Asiatische Kunst objects"),
}
SKIPPED = {
    "pergamon-museum": "closed for renovation (until about 2027)",
    "museum-of-islamic-art-berlin": "inside the closed Pergamon Museum building",
    "kupferstichkabinett-berlin": "works on paper, shown only in short rotating shows",
    "berggruen-museum": "Nationalgalerie records don't say which site they belong to",
    "scharf-gerstenberg-collection": "Nationalgalerie records don't say which site they belong to",
}
PAINTING = ("gemälde", "malerei", "tafelbild", "ölbild", "hängerolle", "querrolle", "rollbild", "bildnis", "altarbild",
            "triptychon", "fächerbild", "album")
SCULPTURE = ("skulptur", "plastik", "statue", "büste", "relief", "figur", "kopf", "statuette", "torso", "stele",
             "sarkophag", "bronze")
DRAWING = ("zeichnung", "aquarell", "pastell", "gouache")
OPEN = ("public domain", "cc0", "cc 0", "pdm")


def rank(kind):
    kind = (kind or "").lower()
    if any(w in kind for w in PAINTING) or any(w in kind for w in SCULPTURE):
        return 0
    return 1 if any(w in kind for w in DRAWING) else 2


def listing(d, org_unit):
    items, start = [], 0
    while True:
        query = urllib.parse.urlencode({"start": start, "limit": PAGE, "org_units": org_unit, "has_images": "true",
                                        "sort": "last_modified desc"})
        data = d.json(f"{API}?{query}", cache_name=f"list-{re.sub(r'[^A-Za-z]+', '_', org_unit)}-{start:06d}.json")
        items += data["artworks"]
        start += PAGE
        if start >= data["total"] or not data["artworks"]:
            return items


def resolve(data):
    """Resolve Nuxt's devalue-style payload (a flat array with index references) into plain values."""
    cache = {}

    def r(i):
        if i in cache:
            return cache[i]
        v = data[i]
        if isinstance(v, list):
            if v and isinstance(v[0], str) and v[0] in ("ShallowReactive", "Reactive", "Ref", "ShallowRef"):
                out = r(v[1])
            else:
                out = []
                cache[i] = out
                out.extend(r(x) if isinstance(x, int) else x for x in v)
        elif isinstance(v, dict):
            out = {}
            cache[i] = out
            for k, x in v.items():
                out[k] = r(x) if isinstance(x, int) else x
        else:
            out = v
        cache[i] = out
        return out

    return r(0)


def detail(d, object_id):
    """The object's record from its page, trimmed to what we use; cached."""
    name = f"obj/{object_id}.json"
    path = os.path.join(d.cache, name)
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    page = d.get(f"{SITE}/en/object/{object_id}", headers={"Accept": "text/html"}).decode("utf-8", "replace")
    m = re.search(r'<script type="application/json"[^>]*id="__NUXT_DATA__">(.*?)</script>', page, re.S)
    if not m:
        return None
    record = next(iter(resolve(json.loads(m.group(1)))["data"].values()), None)
    if not isinstance(record, dict) or not record.get("id"):
        return None
    keep = {k: record.get(k) for k in ("id", "ident", "title", "term", "html_text", "dating", "material_desc",
                                       "dimensions", "additionalTitles", "permalink", "actors", "images")}
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(keep, f, ensure_ascii=False)
    return keep


def lines(items):
    return [i.get("nameLine") for i in items or [] if isinstance(i, dict) and i.get("nameLine")]


def with_units(line):
    """'Höhe x Breite: 240 x 950 cm' -> 'Höhe x Breite: 240 cm x 950 cm'. The app reads only numbers followed by a
    unit, the first two as height and width, so without this it took the last number of two different lines."""
    return re.sub(r"\d+(?:[.,]\d+)?(?:\s*x\s*\d+(?:[.,]\d+)?)+\s*(cm|mm|m)\b",
                  lambda m: " x ".join(f"{n} {m.group(1)}" for n in re.findall(r"\d+(?:[.,]\d+)?", m.group(0))), line)


def texts(raw):
    """(English text, German text) from the description, which often holds German, a rule of underscores, then English."""
    text = clean(html.unescape(html.unescape(raw or "")).replace("<div>", "\n").replace("</div>", "\n"))
    text = html.unescape(text or "").strip()
    if not text:
        return None, None
    parts = [p.strip() for p in re.split(r"\n?_{8,}\n?", text) if p.strip()]
    if len(parts) >= 2:
        return parts[-1], parts[0]
    return None, text


def record(item, rec):
    english = [t for t in (i for i in rec.get("additionalTitles") or [] if i.get("labelKey") == "titleTypeTranslation")]
    title = (english[0]["nameLine"] if english else None) or rec.get("title") or item.get("titel") or rec.get("term") or "Untitled"
    artists = [a.get("searchLabel") or a.get("nameLine") for a in rec.get("actors") or []][:3]
    artist = ", ".join(a for a in artists if a) or None
    date = re.sub(r"^[^:]*:\s*", "", (lines(rec.get("dating")) or [""])[0]) or None
    english_text, german_text = texts(rec.get("html_text"))
    image = next((i for i in rec.get("images") or [] if i.get("xl_path") or i.get("l_path")), None)
    url = SITE + "/media" + (image.get("xl_path") or image["l_path"]) if image else None
    number = (rec.get("ident") or "").strip() or rec["id"]
    out = {
        "id": number,
        "title": html.unescape(title or "").strip(),
        "artist": artist,
        "creatorInfo": creator_line(artist, date),
        "details": details_line(rec.get("material_desc"), "; ".join(with_units(l) for l in lines(rec.get("dimensions")))),
        "url": f"{SITE}/en/object/{rec['id']}",
        "imageURL": url,
        "writeup": english_text,
        "writeupDutch": None if english_text else german_text,
    }
    licence = (image or {}).get("license") or ""
    return url, out, any(w in licence.lower() for w in OPEN)


def destroyed(rec):
    text = html.unescape(rec.get("html_text") or "").lower()
    return "vernichtet" in text or "destroyed in" in text or "kriegsverlust" in text


def run(ids):
    lists = {}
    for museum_id in ids:
        if museum_id in SKIPPED:
            print(f"{museum_id}: skipped ({SKIPPED[museum_id]})")
            continue
        org_unit, collection, detail_text = MUSEUMS[museum_id]
        d = Downloader(museum_id, delay=1.0, workers=1)
        if org_unit not in lists:
            lists[org_unit] = listing(d, org_unit)
        items = lists[org_unit]
        if collection:
            items = [i for i in items if (i.get("collection") or "").startswith(collection)]
        ranked = sorted(enumerate(items), key=lambda p: (rank(p[1].get("objekttyp")), p[0]))
        chosen = [i for _, i in ranked]
        print(f"{museum_id}: {len(items)} with images, taking {len(chosen)}")
        works, restricted, gone = [], [], 0
        for n, item in enumerate(chosen, 1):
            try:
                rec = detail(d, item["id"])
            except Exception as error:
                print(f"  {item['id']}: {error}", file=sys.stderr)
                continue
            if not rec or destroyed(rec):
                gone += rec is not None
                continue
            url, out, is_open = record(item, rec)
            if not url:
                continue
            if is_open:
                works.append((url, out))
            else:
                restricted.append({**out, "_downloadURL": url})
            if n % 200 == 0:
                print(f"  {n}/{len(chosen)} records")
        d.finish(works, restricted, {
            "source": "search.smb.museum (SMB's collection site: its search JSON and object pages)",
            "endpoint": API,
            "selection": SELECTION.format(detail=detail_text),
            "destroyedWorksLeftOut": gone,
            "imageLicense": "Public Domain Mark / CC0 in artworks.json; everything else restricted (internal use only)",
            "terms": "https://www.smb.museum/en/open-science/use/",
        })


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:] or list(MUSEUMS) + list(SKIPPED)))
