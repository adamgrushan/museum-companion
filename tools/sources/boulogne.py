#!/usr/bin/env python3
"""Musée des Années 30 (Boulogne-Billancourt): its works on the city museums' collection site.

Source: https://musees.boulognebillancourt.com/ (the "digital collections" site of Boulogne-Billancourt's museums;
robots.txt allows everything). Its collection pages are a Vue app reading the site's own JSON API, no key or
login: /api/v2/notices/search (lists, filtered by the site's collection codes) and /api/v2/notices/<id> (one
record: inventory number, title, author with life dates, date, domain, museum, context note, photo credits, and
image renditions; we take "large", ~720 px). One request a second.

Selection: the site doesn't say what is on view. The Musée des Années 30's collections in this order: painting,
sculpture, decorative arts, objects, graphic arts, then the Jacques-Émile Ruhlmann archive; records whose museum
is the Musée des Années 30 and that have a photo, at most 3,000. (The Landowski and Belmondo museums on the same
site are not in our museum list.)

Rights: records whose photo credit says "Domaine public" go to artworks.json; the rest (e.g. "© Adagp") to
restricted.json with the site's image in images-restricted/ for internal use only (see common.py). The context
notes are French, so they go in writeupDutch ("the museum's language").

Usage: python3 tools/sources/boulogne.py
"""

import sys

from common import Downloader, creator_line, details_line, query_url

MUSEUM_ID = "musee-des-annees-trente"
SITE = "https://musees.boulognebillancourt.com"
API = SITE + "/api/v2/notices"
COLLECTIONS = ["peinture", "sculpture", "section-arts-decoratifs", "objet", "art-graphique", "fonds-jacques-emile-ruhlmann"]
MUSEUM_NAME = "Musée des Années 30"
CAP = 3000
LD = {"Accept": "application/ld+json"}


def listing(d, code):
    out, page = [], 1
    while True:
        data = d.json(query_url(API + "/search", {"query": "", "page": page, "items_per_page": 30, "onlineFilter": "online",
                                                   "noticeCollectionsFilter[]": code}),
                      f"list/{code}-{page:03d}.json", headers=LD)
        members = data.get("hydra:member") or []
        out += members
        if not members or len(out) >= data.get("hydra:totalItems", 0):
            return out
        page += 1


def fields(notice):
    """{code: [content, ...]} from the record's zones (nested author fields included)."""
    out = {}

    def walk(field, prefix=""):
        if field.get("content"):
            out.setdefault(prefix + field.get("code"), []).append(field["content"])
        for child in field.get("children") or []:
            walk(child, "Auteur." if field.get("code") == "PersonneChamp" else prefix)

    for zone in notice.get("zones") or []:
        for occur in zone.get("occurZones") or []:
            for field in occur.get("fields") or []:
                walk(field)
    return out


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    works, restricted, seen = [], [], set()
    for code in COLLECTIONS:
        members = listing(d, code)
        print(f"  {code}: {len(members)} records", flush=True)
        for member in members:
            if len(works) + len(restricted) >= CAP:
                break
            nid = member["id"]
            if nid in seen or not (member.get("images") or {}).get("large"):
                continue
            seen.add(nid)
            try:
                notice = d.json(f"{API}/{nid}", f"notice/{nid}.json", headers=LD)
            except Exception as error:
                print(f"  {nid}: {error}", file=sys.stderr)
                continue
            f = fields(notice)
            if MUSEUM_NAME not in (f.get("Institution") or []):
                continue
            image = (notice.get("images") or {}).get("large") or notice.get("mainImageLargeUrl")
            if not image:
                continue
            first, last = (f.get("Auteur.Prenom") or [None])[0], (f.get("Auteur.Nom") or [None])[0]
            artist = " ".join(p for p in (first, last) if p) or (f.get("PersonneChamp") or [None])[0]
            born, died = (f.get("Auteur.DateNaissance") or [None])[0], (f.get("Auteur.DateDeces") or [None])[0]
            life = f"{born or ''}–{died or ''}" if born or died else None
            notes = f.get("Notes") or []
            context = next((n for n in notes if "Photo" not in n and "©" not in n and "Domaine public" not in n), None)
            title = " - ".join(dict.fromkeys(f.get("DesignationDuBien") or [])) or (member.get("titles") or {}).get("title")
            number = (f.get("NumeroInventaire") or [None])[0] or nid
            record = {
                "id": number,
                "title": title or "Sans titre",
                "artist": artist,
                "creatorInfo": creator_line(f"{artist} ({life})" if artist and life else artist,
                                            (f.get("EpoqueDatation") or [None])[0]),
                "details": details_line(", ".join(f.get("Domaine") or []), (f.get("FonctionRole") or [None])[0]),
                "url": member.get("url") or f"{SITE}/fr/notice/{notice.get('slug')}",
                "imageURL": image,
                "writeupDutch": context,
            }
            if any("domaine public" in n.lower() for n in notes):
                works.append((image, record))
            else:
                restricted.append({**record, "_downloadURL": image})
    print(f"{MUSEUM_ID}: {len(works)} public domain, {len(restricted)} restricted")
    d.finish(works, restricted, {
        "source": "musees.boulognebillancourt.com (the collection site's JSON API: /api/v2/notices/search and /api/v2/notices/<id>)",
        "endpoint": API,
        "selection": "the site doesn't say what is on view: the Musée des Années 30's painting, sculpture, decorative "
                     "arts, objects, graphic arts and Ruhlmann archive records with a photo, in that order, at most 3,000",
        "imageLicense": "photo credit 'Domaine public' in artworks.json; the rest (e.g. © Adagp) restricted, internal use only",
        "terms": SITE + "/fr/mentions-legales",
    })


if __name__ == "__main__":
    run()
