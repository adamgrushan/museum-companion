#!/usr/bin/env python3
"""Paris Musées (City of Paris museums): works from www.parismuseescollections.paris.fr.

One site holds all the museums. We read the public website pages (no API token): the search result
lists (/fr/recherche/type/oeuvre/ET/musee/...) and each work page. robots.txt asks for
"Crawl-delay: 10" for all robots, so every request (pages and images) is paced 10 s apart; run the
museums one after another, never in parallel.

Selection: the site's "Œuvres exposées" filter (oeuvre-expose/1) when the museum has works marked
that way. Petit Palais, Musée d'art moderne and Musée Bourdelle have none marked, so for them we take
every work with an image of type peinture, then sculpture, then dessin. With --cap N (for a quick
sample) they take at most N works instead, split about 40/30/30 between the three types.

At 10 s a request and two requests a new work (its page and its image), a museum of a few thousand
works takes a day or more.

Rights: a work page showing the CC0 licence link goes to artworks.json; every other work goes to
restricted.json with the site's web image (1,080 px long edge) for internal use only (see common.py).

Usage: python3 tools/sources/parismusees.py <museum-id> [--cap N]   (no cap by default)
"""

import html
import json
import os
import re
import sys
import urllib.parse

from common import Downloader, details_line

BASE = "https://www.parismuseescollections.paris.fr"
# museum id -> (facet label with id, has "œuvres exposées" marking)
MUSEUMS = {
    "petit-palais": ("petit palais, musée des beaux-arts de la ville de paris-20", False),
    "musee-d-art-moderne-de-paris": ("musée d’art moderne de paris-16", False),
    "musee-cognacq-jay": ("musée cognacq-jay, le goût du xviiie-14", True),
    "musee-de-la-vie-romantique": ("musée de la vie romantique-19", True),
    "musee-bourdelle": ("musée bourdelle-11", False),
    "musee-cernuschi": ("musée cernuschi, musée des arts de l’asie de la ville de paris-13", True),
}
FALLBACK_TYPES = [("peinture-330958", 0.4), ("sculpture-167947", 0.3), ("dessin-167983", 0.3)]
LIMIT = 300


def text(fragment):
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", fragment or ""))).strip()


def listing(d, path, name, want=None):
    """Work URLs (site paths) from a result list, up to want (all of them when want is None)."""
    urls, page = [], 1
    while want is None or len(urls) < want:
        url = f"{BASE}/fr/recherche/type/oeuvre/ET/musee/{path}?limit={LIMIT}&page={page}"
        body = d.get(url).decode("utf-8", "replace")
        found = re.findall(r'<article[^>]*node-oeuvre-search-result-mosaique-v2[^>]*about="([^"]+)"', body)
        if page == 1:
            count = re.findall(r"<span>([^<]+)</span>\s*résultats", body)
            print(f"  {name}: {count} results", flush=True)
        before = len(urls)
        for about in found:
            if about not in urls:
                urls.append(about)
        if len(found) < LIMIT or len(urls) == before:  # last page, or the site repeated a page
            break
        page += 1
    return urls if want is None else urls[:want]


def work(d, about):
    """Parsed work page, cached on disk."""
    cache = os.path.join(d.cache, "works", re.sub(r"[^A-Za-z0-9._-]+", "_", about.strip("/")) + ".json")
    if os.path.exists(cache):
        with open(cache, encoding="utf-8") as f:
            return json.load(f)
    page = d.get(BASE + about).decode("utf-8", "replace")
    page = re.sub(r"<script.*?</script>", "", page, flags=re.S)
    rec = {"about": about}
    m = re.search(r"<h1>(.*?)</h1>", page, re.S)
    rec["title"] = text(m.group(1)) if m else None
    m = re.search(r'field-name-field-oeuvre-num-inventaire.*?field-item even">(.*?)</div>', page, re.S)
    rec["inventory"] = text(m.group(1)) if m else None
    m = re.search(r'<div class="auteur-complet">(.*?)</div>', page, re.S)
    rec["authorFull"] = text(m.group(1)) if m else None
    m = re.search(r'<div class="auteur-complet"><a[^>]*>(.*?)</a>', page, re.S)
    rec["author"] = text(m.group(1)) if m else None
    m = re.search(r'field-name-field-date-production.*?field-item even">(.*?)</div></div>', page, re.S)
    rec["date"] = text(m.group(1)) if m else None
    m = re.search(r'field-name-field-materiaux-technique.*?field-item even">(.*?)</div>\s*</div>\s*</div>', page, re.S)
    rec["medium"] = text(m.group(1)).replace(" ,", ",") if m else None
    m = re.search(r"Dimensions - Oeuvre\s*:(.*?)(?:Dimensions - |Marques, inscriptions|Description iconographique|Nom du donateur|Institution)", page, re.S)
    if m:
        parts = re.findall(r"(Hauteur|Largeur|Profondeur|Diamètre|Longueur|Poids)\s*:\s*([\d.,]+\s*\w+)", text(m.group(1)))
        rec["dimensions"] = " x ".join(f"{k.lower()} {v}" for k, v in parts) or None
    else:
        rec["dimensions"] = None
    rec["cc0"] = bool(re.search(r'class="licence cc0"', page))
    m = re.search(r'data-fullscreen-img="([^"]+)"', page) or re.search(r'class="first-image"><span class="image"><img[^>]*src="([^"]+)"', page)
    rec["image"] = html.unescape(m.group(1)) if m else None
    os.makedirs(os.path.dirname(cache), exist_ok=True)
    with open(cache, "w", encoding="utf-8") as f:
        json.dump(rec, f, ensure_ascii=False)
    return rec


def run(museum_id, cap=None):
    label, marked = MUSEUMS[museum_id]
    d = Downloader(museum_id, delay=10.0, workers=1)  # robots.txt: Crawl-delay 10
    path = urllib.parse.quote(label)
    if marked:
        selected = [(u, True) for u in listing(d, path + "/oeuvre-expose/1", "on view")]
        selection = ("works the site marks 'Œuvres exposées' (filter oeuvre-expose/1) for this museum; "
                     "works without an image skipped; CC0 per work page licence link")
    elif cap is None:
        selected, seen = [], set()
        for t, _ in FALLBACK_TYPES:
            for u in listing(d, f"{path}/ET/types-objet/{t}/avec-image/1", t):
                if u not in seen:
                    seen.add(u)
                    selected.append((u, False))
        selection = ("no works marked on view for this museum; every work with an image of type peinture, then "
                     "sculpture, then dessin; CC0 per work page licence link")
    else:
        selected, seen = [], set()
        for t, share in FALLBACK_TYPES:
            for u in listing(d, f"{path}/ET/types-objet/{t}/avec-image/1", t, int(cap * share)):
                if u not in seen:
                    seen.add(u)
                    selected.append((u, False))
        for t, _ in FALLBACK_TYPES:  # pass unfilled share on
            if len(selected) >= cap:
                break
            for u in listing(d, f"{path}/ET/types-objet/{t}/avec-image/1", t, cap):
                if u not in seen and len(selected) < cap:
                    seen.add(u)
                    selected.append((u, False))
        selection = (f"no works marked on view for this museum; works with an image of type peinture / sculpture / "
                     f"dessin (about 40/30/30 split), capped at {cap}; CC0 per work page licence link")
    print(f"{museum_id}: {len(selected)} works selected", flush=True)
    works, restricted = [], []
    for n, (about, on_view) in enumerate(selected, 1):
        try:
            w = work(d, about)
        except Exception as error:
            if "403" in str(error) or "429" in str(error):
                print(f"STOPPING: {error}", file=sys.stderr)
                raise SystemExit(2)
            print(f"  page failed {about}: {error}", file=sys.stderr)
            continue
        if n % 50 == 0:
            print(f"  pages {n}/{len(selected)}", flush=True)
        if not w.get("image") or not w.get("inventory") or not w.get("title"):
            continue
        creator = w["authorFull"]
        if creator and w.get("date"):
            creator = f"{creator}, {w['date']}"
        rec = {
            "id": w["inventory"], "title": w["title"], "artist": w["author"],
            "creatorInfo": creator or w.get("date"),
            "details": details_line(w.get("medium"), w.get("dimensions")),
            "url": BASE + about, "imageURL": w["image"], "onView": on_view,
        }
        if w["cc0"]:
            works.append((w["image"], rec))
        else:
            restricted.append({**rec, "_downloadURL": w["image"]})
    d.finish(works, restricted, {
        "source": "parismuseescollections.paris.fr (public website pages)", "selection": selection,
        "imageLicense": "CC0 where the work page shows the CC0 link; otherwise in copyright / unknown: internal use only",
        "terms": f"{BASE}/robots.txt (Crawl-delay 10 obeyed)",
    })


if __name__ == "__main__":
    args = sys.argv[1:]
    cap = None
    if "--cap" in args:
        i = args.index("--cap")
        cap = int(args[i + 1])
        del args[i:i + 2]
    if len(args) != 1 or args[0] not in MUSEUMS:
        raise SystemExit("usage: parismusees.py <" + "|".join(MUSEUMS) + "> [--cap N]")
    run(args[0], cap)
