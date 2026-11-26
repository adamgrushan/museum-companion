#!/usr/bin/env python3
"""National Museum of Modern and Contemporary Art, Korea: works on display, then paintings and sculpture.

Source: mmca.go.kr's collection search (https://www.mmca.go.kr/eng/collections/collectionsList.do).
Its page loads results from /collections/AjaxCollectionsList.do, a JSON endpoint the page itself calls
(allowed by robots.txt). We take, in order: (1) every work with an image under the "Artworks on display"
filter (searchWrkStatGb=WST200); (2) up to 300 further works with an image from each of the Painting, Korean painting and Sculpture
categories (the first 300 the site lists). Each work's English detail page gives medium, dimensions,
accession number and description. The museum marks no open licence ("protected by copyright"), so every
work goes to restricted.json; the image is the site's 1,920 px "detA" rendition shrunk to 1,200 px, kept
in images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/mmca.py
"""

import io
import json
import os
import re
import sys
import urllib.parse
import urllib.request

from PIL import Image

from common import Downloader, clean, creator_line, details_line, file_name

MUSEUM_ID = "national-museum-of-modern-and-contemporary-art-south-korea"
LIST_URL = "https://www.mmca.go.kr/collections/AjaxCollectionsList.do"
DETAIL_URL = "https://www.mmca.go.kr/eng/collections/collectionsDetailPage.do"
CAP = 3000
QUOTA = 300  # new works taken from each category after the on-display ones
MAX_EDGE = 1200
FIELDS = [("WFDPA", "Painting"), ("WFDKO", "Korean painting"), ("WFDSC", "Sculpture")]


def list_pages(d, label, params, limit=CAP):
    """All list rows for a search, page by page (10 per page), cached."""
    rows, page = [], 1
    while True:
        query = {"pageIndex": page, "language": "English", "searchWrkSvcimgYn": "Y", **params}
        data = d.json(LIST_URL + "?" + urllib.parse.urlencode(query), cache_name=f"list-{label}-{page:04d}.json")
        rows += data["collectionsList"]
        if page >= data["paginationInfo"]["totalPageCount"] or not data["collectionsList"] or len(rows) >= limit:
            return rows
        page += 1


def detail(d, row):
    cache = os.path.join(d.cache, "detail", f"{row['museumId']}-{row['wrkinfoSeqno']}.json")
    if os.path.exists(cache):
        return json.load(open(cache, encoding="utf-8"))
    os.makedirs(os.path.dirname(cache), exist_ok=True)
    body = urllib.parse.urlencode({"museumId": row["museumId"], "wrkinfoSeqno": row["wrkinfoSeqno"],
                                   "artistnm": row["artistnm"], "wrkMngNo": row["wrkMngNo"]}).encode()
    html = None
    for attempt in range(3):
        d._pace()
        try:
            request = urllib.request.Request(DETAIL_URL, data=body, headers={"User-Agent": "MuseumCompanionPrototype/0.1 (personal research prototype)"})
            html = urllib.request.urlopen(request, timeout=60).read().decode("utf-8", "replace")
            break
        except Exception as error:
            print(f"  detail retry {row['wrkMngNo']}: {error}", file=sys.stderr)
    info = {}
    if html:
        text = re.sub(r"<script.*?</script>|<style.*?</style>", "", html, flags=re.S)
        for label in ("Medium", "Dimensions \\(cm\\)", "Classification", "Accession", "Exhibition", "Date"):
            m = re.search(r"<dt[^>]*>\s*" + label + r"\s*</dt>\s*<dd[^>]*>(.*?)</dd>", text, re.S)
            if m:
                info[label.replace("\\", "")] = clean(m.group(1))
        paras = re.findall(r"<p[^>]*>(.*?)</p>", text, re.S)
        long = [clean(p) for p in paras if p and len(clean(p) or "") > 120 and "protected by copyright" not in p]
        info["description"] = "\n\n".join(long[:3]) or None
    json.dump(info, open(cache, "w", encoding="utf-8"), ensure_ascii=False)
    return info


def fetch_image(d, row, acc):
    relative = os.path.join("images-restricted", file_name(acc) + ".jpg")
    path = os.path.join(d.dir, relative)
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return relative
    for url in (row.get("imageQuaDetA"), row.get("imageQuaDetB")):
        if not url:
            continue
        try:
            data = d.get(url)
            img = Image.open(io.BytesIO(data)).convert("RGB")
        except Exception as error:
            print(f"  image failed {acc}: {error}", file=sys.stderr)
            continue
        if max(img.size) > MAX_EDGE:
            img.thumbnail((MAX_EDGE, MAX_EDGE), Image.LANCZOS)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        img.save(path + ".part", "JPEG", quality=88)
        os.replace(path + ".part", path)
        return relative
    return None


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    picked = {}  # work number -> (row, on view)
    for row in list_pages(d, "onview", {"searchWrkStatGb": "WST200"}):
        if row.get("wrkSvcimgYn") == "Y" and row.get("imageQuaDetA"):
            picked.setdefault(row["wrkMngNo"], (row, True))
    on_view = len(picked)
    print(f"{MUSEUM_ID}: {on_view} on-display works with images", flush=True)
    for code, name in FIELDS:
        added = 0
        for row in list_pages(d, code, {"searchWrkFieldGb": code}, limit=QUOTA + 100):
            if len(picked) >= CAP or added >= QUOTA:
                break
            if row.get("wrkSvcimgYn") == "Y" and row.get("imageQuaDetA") and row["wrkMngNo"] not in picked:
                picked[row["wrkMngNo"]] = (row, False)
                added += 1
        print(f"  after {name}: {len(picked)} works", flush=True)

    restricted = []
    for count, (acc, (row, view)) in enumerate(picked.items(), 1):
        info = detail(d, row)
        image = fetch_image(d, row, acc)
        if not image:
            continue
        if count % 100 == 0:
            print(f"  works {count}/{len(picked)}", flush=True)
        artist = row.get("artistnmEng") or row.get("artistnm")
        date = row.get("wrkProdTermRangeTextEng") or row.get("wrkProdTermEn")
        on_display = view or (info.get("Exhibition") or "").lower().startswith("on view")
        restricted.append({
            "id": acc,
            "title": row.get("wrkNmEng") or row.get("wrkNm"),
            "artist": artist,
            "creatorInfo": creator_line(artist, date),
            "details": details_line(info.get("Medium"), (info.get("Dimensions (cm)") or "") + " cm" if info.get("Dimensions (cm)") else None),
            "url": f"https://www.mmca.go.kr/eng/collections/collectionsList.do",
            "image": image,
            "writeup": info.get("description"),
            "onView": True if on_display else None,
        })
    d.finish([], restricted, {
        "source": "mmca.go.kr collection search (AjaxCollectionsList.do and English detail pages)", "endpoint": LIST_URL,
        "selection": "all works with images under the site's 'Artworks on display' filter (searchWrkStatGb=WST200); "
                     "then up to 300 more works with images from each of Painting, Korean painting and Sculpture (download time limits the total to about 1,400). "
                     f"Images: the site's detA rendition, resized to {MAX_EDGE} px",
        "imageLicense": "in copyright / unknown: internal use only",
        "terms": "https://www.mmca.go.kr/eng/pr/copyright.do",
    })


if __name__ == "__main__":
    run()
