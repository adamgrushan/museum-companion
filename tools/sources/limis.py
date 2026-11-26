#!/usr/bin/env python3
"""Lithuanian museums on LIMIS (www.limis.lt, Lietuvos integrali muziejų informacinė sistema, the national
museum information system): paintings and sculpture with public images.

Source: the public JSON API that the www.limis.lt web app calls in the browser (no key, token or login;
robots.txt only turns away Yandex and slows SemrushBot):
  https://www.limis.lt/api/valuables/search?query={"museum":<id>,"exhibitType":<type>}&pageNo=N&pageSize=200
      (title, authors, date, Lithuanian description, thumbnail id and whether it is public)
  https://www.limis.lt/api/valuables/<id>?language=lt
      (inventory number, type, collection, materials, techniques, measurements, and each image's files and
       licence)
Images: https://www.limis.lt/api/media/image/<valuable id>/<file id>/false, the "high quality" file (about
1,400 px; shrunk to 1,200). One request a second.

Selection: LIMIS doesn't say what is on view, so each museum gets all its works with a public image of the
painting and sculpture types; not known to be on view.
  m-k-ciurlionis-national-art-museum  Nacionalinis M. K. Čiurlionio dailės muziejus, Kaunas (LIMIS museum
                                      805209, ~68,000 objects, most of them historical photographs): M. K.
                                      Čiurlionis's own works first, then the other paintings and the sculpture
                                      mixed in proportion to their numbers (types paveikslas, tapyba, paveikslų
                                      ciklas, skulptūra, skulptūrinė grupė).

Rights: each image carries a licence. Those LIMIS groups as unrestricted (CC0, PD, CC BY, CC BY-SA) go in
artworks.json; the rest (mostly CC BY-NC, also InC, NoC-NC) go to restricted.json for internal use only
(see common.py). Texts are Lithuanian, so they go in writeupDutch ("the museum's language").

Usage: python3 tools/sources/limis.py [museum-id ...]
"""

import json
import sys

from common import Downloader, clean, creator_line, details_line, query_url

API = "https://www.limis.lt/api"
SITE = "https://www.limis.lt"
PAINTING = {693134: "paveikslas", 693110: "tapyba", 693218: "paveikslų ciklas"}
SCULPTURE = {692970: "skulptūra", 693048: "skulptūrinė grupė"}
MUSEUMS = {
    "m-k-ciurlionis-national-art-museum": (805209, "Mikalojus Konstantinas Čiurlionis"),
}
OPEN = "NAUDOJIMO_TEISES_NERIBOJIMAS"  # LIMIS's "unrestricted use" group: CC0, PD, CC BY, CC BY-SA
PAGE = 200


def listing(d, museum, kind):
    items, page = [], 0
    while True:
        query = json.dumps({"museum": museum, "exhibitType": kind}, separators=(",", ":"))
        data = d.json(query_url(f"{API}/valuables/search", {"query": query, "pageNo": page, "pageSize": PAGE,
                                                             "language": "lt"}),
                      cache_name=f"list-{museum}-{kind}-{page:04d}.json")
        if page == 0:
            print(f"  type {kind}: {data['numFound']}", flush=True)
        items += data.get("list") or []
        page += 1
        if not data.get("list") or page * PAGE >= data["numFound"]:
            return items


def mix(first, second):
    """Both lists in one, each item placed in proportion to its list's length."""
    total = len(first) + len(second)
    keyed = [((i + 0.5) / len(first), 0, x) for i, x in enumerate(first)] + \
            [((i + 0.5) / len(second), 1, x) for i, x in enumerate(second)]
    return [x for _, _, x in sorted(keyed, key=lambda k: (k[0], k[1]))] if total else []


def image_file(record):
    for obj in record.get("digitalObjectDataList") or []:
        media = obj.get("media") or {}
        if obj.get("type") != "IMAGE":
            continue
        for quality in ("highQualityImage", "lowQualityImage", "highestQualityImage"):
            if (media.get(quality) or {}).get("id"):
                return media[quality]["id"], obj.get("licence") or {}
    return None, {}


def run(museum_id):
    museum, namesake = MUSEUMS[museum_id]
    d = Downloader(museum_id, delay=1.0, workers=1)
    d.max_side = 1200
    seen, paintings, sculpture = set(), [], []
    for kinds, bucket in ((PAINTING, paintings), (SCULPTURE, sculpture)):
        for kind in kinds:
            for item in listing(d, museum, kind):
                if item.get("thumbnailId") and item.get("thumbnailAccessibility") == "PUBLIC" \
                        and item["id"] not in seen:
                    seen.add(item["id"])
                    bucket.append(item)
    own = [x for x in paintings + sculpture if namesake in (x.get("authorsStrs") or [])]
    paintings = [x for x in paintings if x not in own]
    sculpture = [x for x in sculpture if x not in own]
    chosen = own + mix(paintings, sculpture)
    total = len(own) + len(paintings) + len(sculpture)
    print(f"{museum_id}: {total} works with public images ({len(own)} by {namesake}, {len(paintings)} other "
          f"paintings, {len(sculpture)} sculpture), taking {len(chosen)}", flush=True)
    works, restricted = [], []
    for n, item in enumerate(chosen, 1):
        if n % 200 == 0:
            print(f"  {n}/{len(chosen)}", flush=True)
        try:
            rec = d.json(f"{API}/valuables/{item['id']}?language=lt", cache_name=f"obj/{item['id']}.json")
        except Exception as error:
            print(f"  {item['id']}: {error}", file=sys.stderr)
            continue
        file_id, licence = image_file(rec)
        if not file_id or rec.get("digitalObjectAccessibility") not in (None, "PUBLIC"):
            continue
        url = f"{API}/media/image/{rec['id']}/{file_id}/false"
        authors = [a["title"] for a in rec.get("authors") or [] if a.get("title")]
        artist = ", ".join(authors[:3]) or None
        materials = ", ".join(m["title"] for m in rec.get("materials") or [] if m.get("title"))
        techniques = ", ".join(t["title"] for t in rec.get("techniques") or [] if t.get("title"))
        out = {
            "id": (rec.get("inventoryNo") or rec.get("primaryAccountingNo") or "").strip() or f"limis-{rec['id']}",
            "title": rec.get("title") or item.get("mainTitle") or "Be pavadinimo",
            "artist": artist,
            "creatorInfo": creator_line(artist, rec.get("creationDateStr")),
            "details": details_line((rec.get("type") or {}).get("title"), techniques, materials,
                                    ", ".join(rec.get("measurements") or []), rec.get("set")),
            "url": f"{SITE}/valuables/e/{museum}/{rec['id']}",
            "imageURL": url,
            "writeupDutch": clean(rec.get("publicityInformation")),
        }
        if licence.get("licenceType") == OPEN:
            works.append((url, out))
        else:
            restricted.append({**out, "_downloadURL": url})
    d.finish(works, restricted, {
        "source": "LIMIS public JSON API (www.limis.lt/api/valuables/search, /api/valuables/<id>)",
        "endpoint": f"{API}/valuables/search?query={{\"museum\":{museum}}}",
        "selection": (f"LIMIS has no display status: works with a public image of the painting and sculpture types "
                      f"({', '.join(list(PAINTING.values()) + list(SCULPTURE.values()))}), {namesake}'s own works "
                      f"first, then paintings and sculpture mixed in proportion, all {total}; "
                      f"not known to be on view"),
        "imageLicense": "per image: CC0 / PD / CC BY / CC BY-SA in artworks.json; everything else (mostly CC BY-NC) "
                        "restricted (internal use only)",
        "terms": SITE,
    })


if __name__ == "__main__":
    for museum_id in sys.argv[1:] or list(MUSEUMS):
        run(museum_id)
