#!/usr/bin/env python3
"""Sakıp Sabancı Museum (Istanbul): its collections on digitalssm.org (OCLC CONTENTdm).

Source: CONTENTdm's public web-services API on the museum's digital collections site (no token or login;
robots.txt asks for "Crawl-delay: 1" and disallows only the search pages):
https://digitalssm.org/digital/bl/dmwebservices/index.php?q=dmQuery/<collection>/... (records with the
fields asked for, 1,024 a page) and dmGetCompoundObjectInfo for multi-page objects (to find the first page's
image). Images: the site's IIIF image server (/digital/iiif/<collection>/<pointer>/full/1200,/0/default.jpg).

Selection: the site has no display status; this is every record in the museum's art collections: paintings
(Resim), the arts of the book and calligraphy (Kitap Sanatları ve Hat), furniture and decorative arts, and
archaeology (about 1,400). Not known to be on view. Titles are bilingual (Turkish / English) as the museum
gives them.

Rights: every record says "© Sabancı Üniversitesi Sakıp Sabancı Müzesi. Tüm hakları saklıdır" (all rights
reserved), so every image goes to restricted.json for internal use only (see common.py).

Usage: python3 tools/sources/sabanci.py
"""

import sys

from common import Downloader, creator_line, details_line

SITE = "https://digitalssm.org"
WS = SITE + "/digital/bl/dmwebservices/index.php?q="
MUSEUM = "sakp-sabanc-museum"
# collection alias -> (artist, date, measurements, materials, inventory number, description) field nicknames
COLLECTIONS = {
    "ResimKlksyn": ("typeb", "dateco", "date", "materi", "idnumb", "descra"),
    "Kitapvehat": ("commis", "date", "measur", "materi", "identi", "descri"),
    "p21044coll1": ("relati", "datecr", "date", "identi", "idnumb", "descra"),
    "p21044coll3": ("relati", "datecr", "date", "identi", "idnumb", "descra"),
}


def text(value):
    if isinstance(value, dict) or value is None:
        return None
    return str(value).strip() or None


def main():
    d = Downloader(MUSEUM, delay=1.0, workers=1)
    d.max_side = 1200
    restricted = []
    for alias, (artist_f, date_f, size_f, mat_f, id_f, desc_f) in COLLECTIONS.items():
        fields = "!".join(["title", artist_f, date_f, size_f, mat_f, id_f, desc_f] + (["sanat"] if alias == "Kitapvehat" else []))
        records, start = [], 1
        while True:
            data = d.json(f"{WS}dmQuery/{alias}/0/{fields}/title/1024/{start}/0/0/0/0/json",
                          cache_name=f"query-{alias}-{start:05d}.json")
            records += data["records"]
            start += 1024
            if start > int(data["pager"]["total"]):
                break
        print(f"  {alias}: {len(records)} records", flush=True)
        for r in records:
            pointer = r["pointer"]
            if r.get("filetype") == "cpd":
                try:
                    info = d.json(f"{WS}dmGetCompoundObjectInfo/{alias}/{pointer}/json",
                                  cache_name=f"cpd/{alias}-{pointer}.json")
                except Exception as error:
                    print(f"  {alias}/{pointer}: {error}", file=sys.stderr)
                    continue
                pages = info.get("page") or (info.get("node") or {}).get("page") or []
                if isinstance(pages, dict):
                    pages = [pages]
                if not pages:
                    continue
                pointer = pages[0].get("pageptr")
            url = f"{SITE}/digital/iiif/{alias}/{pointer}/full/1200,/0/default.jpg"
            artist = text(r.get(artist_f)) or text(r.get("sanat"))
            restricted.append({
                "id": text(r.get(id_f)) or f"{alias}-{r['pointer']}",
                "title": text(r.get("title")) or "Untitled",
                "artist": artist,
                "creatorInfo": creator_line(artist, text(r.get(date_f))),
                "details": details_line(text(r.get(mat_f)), text(r.get(size_f))),
                "url": f"{SITE}/digital/collection/{alias}/id/{r['pointer']}",
                "imageURL": url,
                "writeupDutch": text(r.get(desc_f)),
                "_downloadURL": url,
            })
    d.finish([], restricted, {
        "source": "digitalssm.org (CONTENTdm web services + IIIF images)",
        "endpoint": f"{WS}dmQuery",
        "selection": "the site has no display status: every record in the paintings, book arts & calligraphy, "
                     "furniture & decorative arts and archaeology collections; not known to be on view",
        "imageLicense": "© Sabancı Üniversitesi Sakıp Sabancı Müzesi, all rights reserved: restricted (internal use only)",
        "terms": SITE,
    })


if __name__ == "__main__":
    sys.exit(main())
