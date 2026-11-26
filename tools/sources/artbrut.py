#!/usr/bin/env python3
"""Collection de l'Art Brut (Lausanne): the works shown on the museum's own site, artbrut.ch.

Source: artbrut.ch is a Nuxt site over a Strapi CMS; every page carries its data in the page itself (the
__NUXT_DATA__ script). The authors index, https://artbrut.ch/fr/autrices-et-auteurs?page=N (7 pages of 50, 304
authors of the Art Brut and Neuve Invention collections), lists each author with the works of the collection
the site shows (title, date, dimensions, technique, photo); /fr/expositions gives the current exhibitions and
the works each one features. Images: the original photo files on the site's public Cloudflare R2 bucket
(pub-a8420c841ac849e2aa33359345e8c7e9.r2.dev, ~500–1,500 px). Plain GET pages, no token or login; artbrut.ch's
robots.txt allows everything and the R2 host has none (404). One request a second.

Not used: the City of Lausanne's catalogue museris.lausanne.ch (listed as the collection) is an ASP.NET frameset
whose only list of works is a POSTed search form (SGCM/search/newSearch.aspx -> newSearch_result.aspx);
its records have stable GET URLs (SGCM/getPDFFiche.aspx?id=N, PDF with a ~200 px thumbnail) but no GET list
of them. Deferred with the other postback catalogues.

Selection: works the current exhibitions on /fr/expositions feature are marked onView (the permanent
exhibition's page shows 14 of the ~700 works on display); then every other work of the authors' pages,
paintings and sculpture first, at most 3,000. Text is French (writeupDutch, "the museum's language").

Rights: no licence is given (photos credited "Photo: Collection de l'Art Brut, Lausanne" or the city's
digitisation studio; many authors are 20th-century), so every work goes to restricted.json with the site's
image in images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/artbrut.py
"""

import datetime
import json
import re

from common import Downloader, creator_line, details_line
from sitepages import page

MUSEUM_ID = "collection-de-l-art-brut"
SITE = "https://artbrut.ch"
AUTHORS = SITE + "/fr/autrices-et-auteurs"
EXHIBITIONS = SITE + "/fr/expositions"
CAP = 3000
FIRST = ("peinture", "huile", "acrylique", "gouache", "sculpt", "assemblage", "bois", "pierre", "ciment",
         "terre", "plâtre", "textile", "broderie", "coquillage")


def nuxt_data(body):
    """The page's __NUXT_DATA__ payload (devalue's flat array), unflattened into plain values."""
    m = re.search(r'<script[^>]*id="__NUXT_DATA__"[^>]*>(.*?)</script>', body, re.S)
    data = json.loads(m.group(1))
    cache = {}

    def value(i):
        if not isinstance(i, int) or i < 0:
            return None
        if i in cache:
            return cache[i]
        v = data[i]
        if isinstance(v, list):
            if v and isinstance(v[0], str) and v[0] in ("Reactive", "ShallowReactive", "Ref", "ShallowRef"):
                out = value(v[1])
            elif v and isinstance(v[0], str) and v[0] in ("EmptyRef", "EmptyShallowRef", "null", "undefined"):
                out = None
            elif v and isinstance(v[0], str) and v[0] in ("Date", "BigInt", "RegExp"):
                out = v[1]
            elif v and isinstance(v[0], str) and v[0] == "Set":
                out = [value(x) for x in v[1:]]
            elif v and isinstance(v[0], str) and v[0] == "Map":
                out = {str(value(v[k])): value(v[k + 1]) for k in range(1, len(v) - 1, 2)}
            else:
                out = []
                cache[i] = out
                out.extend(value(x) for x in v)
                return out
        elif isinstance(v, dict):
            out = {}
            cache[i] = out
            for k, x in v.items():
                out[k] = value(x)
            return out
        else:
            out = v
        cache[i] = out
        return out

    return value(0)


def rich_text(blocks):
    """Plain text from Strapi's rich-text blocks (or a plain string)."""
    if not blocks:
        return None
    if isinstance(blocks, str):
        return blocks.strip() or None
    paragraphs = []
    for block in blocks:
        if isinstance(block, dict):
            parts = []
            for child in block.get("children") or []:
                if isinstance(child, dict):
                    parts.append(child.get("text") or rich_text(child.get("children")) or "")
            paragraphs.append("".join(parts).strip())
    return "\n\n".join(p for p in paragraphs if p) or None


def is_work(resource):
    medium = resource.get("medium")
    slug = medium.get("slug") if isinstance(medium, dict) else None
    if slug:
        return slug == "oeuvres"
    return bool(re.match(r"(Oeuvres|Œuvres|Works)\b", resource.get("name") or ""))


def image_of(resource):
    for media in resource.get("medias") or []:
        if isinstance(media, dict) and (media.get("mime") or "").startswith("image/") and media.get("url"):
            return media
    return None


def person(name):
    """'Robillard, André' -> 'André Robillard'; names without a comma stay as they are."""
    if name and name.count(",") == 1:
        last, first = (p.strip() for p in name.split(","))
        return f"{first} {last}".strip()
    return name


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    d.max_side = 1200

    # Current exhibitions and the works they feature (onView).
    on_view, featured = set(), []
    exhibitions = nuxt_data(page(d, EXHIBITIONS, "expositions"))["data"]
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
    for key, block in exhibitions.items():
        if not key.startswith("expot-cards-current"):
            continue
        for event in (block or {}).get("data") or []:
            if not (event.get("start") or "") <= now <= (event.get("end") or "9999"):
                continue
            works = [r for r in event.get("resources") or [] if is_work(r) and image_of(r)]
            print(f"  current: {event.get('name')} ({len(works)} featured works)", flush=True)
            for r in works:
                on_view.add(r["documentId"])
                featured.append((r, (r.get("artists") or [None])[0] or {}))

    # Every author with the works the site shows.
    authors, number, pages = [], 1, 1
    while number <= pages:
        url = AUTHORS + (f"?page={number}" if number > 1 else "")
        block = nuxt_data(page(d, url, f"authors-{number:02d}"))["data"]["artists-fr"]
        authors += block["data"]
        pages = block["meta"]["pagination"]["pageCount"]
        if number == 1:
            print(f"{MUSEUM_ID}: {block['meta']['pagination']['total']} authors on {pages} pages", flush=True)
        number += 1

    # A featured work's author is taken from the authors index when it's there (an exhibition's copy of the
    # link can be thinner). The artist record's "Last, First" name is preferred over a work's own author
    # field, which is sometimes cut short ("Sir, Marguerite" for Marguerite Sirvins).
    owner = {r["documentId"]: a for a in authors for r in a.get("artworks") or [] if isinstance(r, dict)}
    seen, candidates = set(), []
    for resource, artist in featured + [(r, a) for a in authors for r in a.get("artworks") or []]:
        if not isinstance(resource, dict) or not is_work(resource) or resource["documentId"] in seen:
            continue
        media = image_of(resource)
        if not media:
            continue
        seen.add(resource["documentId"])
        artist = owner.get(resource["documentId"]) or artist
        name = (artist.get("name") or "").strip() if artist else ""
        own = person((resource.get("author") or "").strip()) or None
        author = person(name) if "," in name else (own or name or None)
        title = (resource.get("title") or "").strip() or "sans titre"
        technique = (resource.get("technics") or "").strip() or None
        slug = artist.get("slug") if artist else None
        candidates.append({
            "id": "artbrut-" + resource["documentId"],
            "title": title,
            "artist": author,
            "creatorInfo": creator_line(author, (resource.get("date") or "").strip() or None),
            "details": details_line(technique, resource.get("format")),
            "url": f"{AUTHORS}/{slug}" if slug else EXHIBITIONS,
            "imageURL": media["url"],
            "onView": True if resource["documentId"] in on_view else None,
            "writeupDutch": rich_text(resource.get("description")),
            "_downloadURL": media["url"],
        })

    def rank(record):
        if record["onView"]:
            return 0
        text = (record.get("details") or "").lower()
        return 1 if any(word in text for word in FIRST) else 2

    candidates.sort(key=rank)
    chosen = candidates[:CAP]
    print(f"{MUSEUM_ID}: {len(candidates)} works with a photo ({sum(1 for r in chosen if r['onView'])} on view), "
          f"taking {len(chosen)}", flush=True)
    restricted = [{k: v for k, v in r.items() if v not in (None, "")} for r in chosen]
    d.finish([], restricted, {
        "source": "artbrut.ch (the museum's site: authors index pages and current exhibitions, data embedded in "
                  "each page); museris.lausanne.ch not used (its only list is a POSTed search)",
        "endpoint": AUTHORS,
        "selection": f"works featured by the current exhibitions on /fr/expositions marked onView "
                     f"({len(on_view)}), then every other work shown on the {len(authors)} authors' pages, "
                     f"paintings and sculpture first",
        "imageLicense": "no licence given: all restricted (internal use only)",
        "terms": SITE + "/fr/protection-des-donnees",
    })


if __name__ == "__main__":
    run()
