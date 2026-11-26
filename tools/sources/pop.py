#!/usr/bin/env python3
"""French museums in Joconde (the national catalogue of the Musées de France, published on POP,
pop.culture.gouv.fr): collection works with images.

Source: the Ministry of Culture's Joconde open data, the full export
https://ministere-culture.s3.sbg.io.cloud.ovh.net/POP/joconde.csv (linked from data.gouv.fr, about 1.2 GB,
pipe-separated; read once as a stream and filtered to these museums' Museofile codes). The export says
whether a record has an image but not which file, so each record with an image gets one request to its
public POP notice page (https://pop.culture.gouv.fr/notice/joconde/<ref>, one a second; pop.culture.gouv.fr's
robots.txt is empty, while api.pop.culture.gouv.fr's disallows everything, so the API isn't used), whose
server-rendered data lists the image paths ("IMG") and the photo credit ("COPY"). Images come from POP's
asset store on OVH object storage (about 1,000 px).

Selection: Joconde has no display status, so each museum gets its works with an image, paintings and
sculpture first, then an even spread across the rest, at most 3,000. onView is never set.

Museums: picasso-museum (Antibes, M0867), musee-gustave-moreau (Paris, M5041), matisse-museum (Le
Cateau-Cambrésis, M0627). Skipped: musee-marc-chagall (Nice, M5029) and the Musée Matisse in Nice (M0884):
Joconde has no images of their works; musee-d-ennery isn't in Joconde.

Rights: the photo credit ("COPY") is almost always "© <museum / RMN-GP / ...>", so those go to
restricted.json for internal use only (see common.py); a credit naming Licence Ouverte / Etalab / CC0 /
CC BY goes in artworks.json.

Usage: python3 tools/sources/pop.py [museum-id ...]
"""

import csv
import io
import json
import os
import re
import sys
import urllib.request

from common import OUT_ROOT, USER_AGENT, Downloader, creator_line, details_line

CSV_URL = "https://ministere-culture.s3.sbg.io.cloud.ovh.net/POP/joconde.csv"
NOTICE = "https://pop.culture.gouv.fr/notice/joconde/{}"
ASSETS = "https://popcorn-prd-perf-assets.s3.gra.io.cloud.ovh.net/"
MUSEUMS = {
    "picasso-museum": "M0867",
    "musee-gustave-moreau": "M5041",
    "matisse-museum": "M0627",
}
SKIPPED = {
    "musee-marc-chagall": "Joconde has no images of its works",
    "musee-d-ennery": "not in Joconde",
}
CAP = 3000
FIRST = ("peinture", "sculpture")
OPEN = ("licence ouverte", "etalab", "cc0", "cc by", "domaine public")


def subset(code):
    """The museum's Joconde rows, from the cache or by streaming the national export once for all museums."""
    path = os.path.join(OUT_ROOT, next(m for m, c in MUSEUMS.items() if c == code), "cache", "joconde.json")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    print("  streaming the Joconde export (about 1.2 GB) ...", flush=True)
    csv.field_size_limit(10**9)
    wanted = {c: [] for c in MUSEUMS.values()}
    request = urllib.request.Request(CSV_URL, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=120) as response:
        reader = csv.reader(io.TextIOWrapper(response, encoding="utf-8", errors="replace", newline=""),
                            delimiter="|", quotechar='"')
        header = next(reader)
        museum = header.index("Code_Museofile")
        for row in reader:
            if len(row) == len(header) and row[museum] in wanted:
                wanted[row[museum]].append(dict(zip(header, row)))
    for museum_id, c in MUSEUMS.items():
        out = os.path.join(OUT_ROOT, museum_id, "cache", "joconde.json")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out + ".part", "w", encoding="utf-8") as f:
            json.dump(wanted[c], f, ensure_ascii=False)
        os.replace(out + ".part", out)
    return wanted[code]


def notice(d, ref):
    """IMG paths and COPY credit from the POP notice page (cached)."""
    path = os.path.join(d.cache, "notices", ref + ".json")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    page = d.get(NOTICE.format(ref), headers={"Accept": "text/html"}).decode("utf-8", "replace")
    page = page.replace('\\"', '"')
    m = re.search(r'"IMG":\[(.*?)\]', page)
    images = re.findall(r'"([^"]+)"', m.group(1)) if m else []
    m = re.search(r'"COPY":"(.*?)"', page)
    out = {"images": images, "copy": m.group(1).strip() if m else None}
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)
    return out


def spread(items, n):
    if n <= 0:
        return []
    if len(items) <= n:
        return items
    step = len(items) / n
    return [items[int(i * step)] for i in range(n)]


def artist(text):
    names = [re.sub(r"\s*\(.*?\)\s*", " ", a).strip() for a in (text or "").split(";") if a.strip()]
    return "; ".join(n for n in names if n)[:200] or None


def run(museum_id):
    if museum_id in SKIPPED:
        print(f"{museum_id}: skipped ({SKIPPED[museum_id]})")
        return
    code = MUSEUMS[museum_id]
    d = Downloader(museum_id, delay=1.0, workers=1)
    d.max_side = 1200
    rows = [r for r in subset(code) if r.get("Presence_image") == "oui"]
    first = [r for r in rows if r["Domaine"].split(";")[0].strip() in FIRST]
    refs = {r["Reference"] for r in first}
    rest = [r for r in rows if r["Reference"] not in refs]
    chosen = first[:CAP] + spread(rest, CAP - len(first[:CAP]))
    print(f"{museum_id}: {len(rows)} works with an image ({len(first)} paintings/sculpture), taking {len(chosen)}",
          flush=True)
    works, restricted = [], []
    for n, r in enumerate(chosen, 1):
        try:
            info = notice(d, r["Reference"])
        except Exception as error:
            print(f"  {r['Reference']}: {error}", file=sys.stderr)
            continue
        if n % 100 == 0:
            print(f"  notices {n}/{len(chosen)}", flush=True)
        if not info["images"]:
            continue
        url = ASSETS + info["images"][0]
        who = artist(r.get("Auteur"))
        date = r.get("Millesime_de_creation") or r.get("Periode_de_creation") or None
        title = r.get("Titre") or r.get("Appellation") or r.get("Denomination") or "Sans titre"
        out = {
            "id": r.get("Numero_inventaire") or r["Reference"],
            "title": title.split(";")[0].strip(),
            "artist": who,
            "creatorInfo": creator_line(who, date),
            "details": details_line(r.get("Denomination", "").replace(";", ", "),
                                    r.get("Materiaux_techniques", "").replace(";", ", "), r.get("Mesures")),
            "url": NOTICE.format(r["Reference"]),
            "imageURL": url,
            "writeupDutch": r.get("Description") or None,
            "provenance": r.get("Historique") or None,
        }
        credit = (info.get("copy") or "").lower()
        if any(w in credit for w in OPEN) and not re.search(r"\bnc\b|-nc|\bnd\b|-nd", credit):
            works.append((url, out))
        else:
            restricted.append({**out, "_downloadURL": url})
    d.delay = 0.3  # images come from OVH object storage, not the POP site
    d.finish(works, restricted, {
        "source": "Joconde open data (ministere-culture S3 export) + POP notice pages for image paths",
        "endpoint": CSV_URL,
        "selection": (f"Joconde has no display status: works with an image in the museum's Joconde records "
                      f"(Museofile {code}), paintings and sculpture first ({len(first)}), then an even spread of the "
                      f"rest, at most {CAP} (of {len(rows)}); not known to be on view"),
        "imageLicense": "photo credit per POP notice: © museum / RMN etc. restricted (internal use only); "
                        "Licence Ouverte / CC0 / CC BY in artworks.json",
        "terms": "https://pop.culture.gouv.fr/",
    })


if __name__ == "__main__":
    for museum_id in sys.argv[1:] or list(MUSEUMS):
        run(museum_id)
