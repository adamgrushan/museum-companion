#!/usr/bin/env python3
"""Hong Kong Museum of Art: paintings and sculpture with images, from the LCSD Museums Collection Search Portal.

Source: https://mcms.lcsd.gov.hk/Search/search/lcsdMuseum (the public portal; the server has no
robots.txt). The portal has no "on display" flag, so we search its Hong Kong Museum of Art records
that have images (section MA, "Only Record(s) with Images") by material keyword, in priority order:
oil, sculpture, acrylic, bronze, keeping the first 700 distinct works (the portal serves each detail view
slowly, 10-20 s, so the cap is lower than 3,000; watercolour and Chinese ink paintings were left out). Each work's detail view carries its image inline (a full-size JPEG), which
we shrink to about 1,200 px. The portal states no public-domain status, so every work goes to
restricted.json with its image in images-restricted/ for internal use only (see common.py).
Portal copyright notice: reproduction needs LCSD's written authorisation; the user decided on
2026-11-14 that internal-use downloads of in-copyright images are fine.

Usage: python3 tools/sources/hkma.py [--cached-only]
"""

import base64
import http.cookiejar
import io
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

from PIL import Image

from common import USER_AGENT, Downloader, clean, creator_line, details_line, file_name

MUSEUM_ID = "hong-kong-museum-of-art"
BASE = "https://mcms.lcsd.gov.hk/Search/search/"
PORTAL = BASE + "lcsdMuseum"
QUERIES = ["oil", "sculpture", "acrylic", "bronze"]
CAP = 700
PER_PAGE = 80
DELAY = 1.0
CACHED_ONLY = "--cached-only" in sys.argv  # finish with the details already downloaded (the portal slowed to minutes per request)
MAX_EDGE = 1200

CRITERIA = {"form.formAction": "", "form.mode": "default", "form.editRecord": "", "form.showHighlight": "false",
            "form.lang_code": "EN", "form.object_prod_date_criteria_real": "", "form.section_code": "MA",
            "form.public_search_type": "IMG", "form.search_criteria": "", "form.object_name": "",
            "form.prod_person_name": "", "form.object_prod_place": "", "form.object_prod_date_criteria": "",
            "form.era_code.start": "AD", "form.era_year.start": "", "form.era_code.end": "AD",
            "form.era_year.end": ""}
TABLE = {"form.selectedTable": "result", "form.result.recordType": "LIST",
         "form.result.sortingColumn": "museum_no", "form.result.sortingAsc": "true"}


class Portal:
    def __init__(self):
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.opener.addheaders = [("User-Agent", USER_AGENT)]
        self.last = 0.0
        self.opener.open(BASE + "enquire", timeout=60).read()

    def post(self, action, data, retries=4):
        last = None
        for attempt in range(retries):
            wait = self.last + DELAY - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            self.last = time.monotonic()
            try:
                body = urllib.parse.urlencode(data).encode()
                return self.opener.open(BASE + action, body, timeout=90).read().decode("utf-8", "replace")
            except Exception as error:
                last = error
                if "403" in str(error) or "429" in str(error):
                    raise SystemExit(f"blocked by the portal ({error}); stopping")
                time.sleep(3 * (attempt + 1))
        raise RuntimeError(f"{action}: {last}")


def list_rows(html):
    """[(sys id, public-access ref, title, artist, period, material, museum no)] from a result page."""
    rows = []
    for m in re.finditer(r"<tr class = '(?:odd|even)'[^>]*redirectTo\('(\d+)','','([^']*)'\)(.*?)</tr>", html, re.S):
        texts = [clean(re.sub(r"<[^>]+>", "", c)) for c in re.findall(r"<td[^>]*>(.*?)</td>", m.group(3), re.S)]
        if len(texts) >= 8:
            rows.append((m.group(1), m.group(2), texts[2], texts[3], texts[4], texts[5], texts[7]))
    return rows


def parse_detail(html):
    image = re.search(r"data:image/jpeg;base64,([A-Za-z0-9+/=]+)", html)
    fields = {}
    for label, value in re.findall(r'<div class="cnt-label">([^<]+)</div>\s*</div>\s*<div class="col-8">\s*'
                                   r'<div class="cnt-label-div public_access_value"><div class="cnt-label">(.*?)</div></div>',
                                   html, re.S):
        fields[label.strip()] = value
    return fields, image.group(1) if image else None


def save_image(b64, path):
    img = Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGB")
    if max(img.size) > MAX_EDGE:
        img.thumbnail((MAX_EDGE, MAX_EDGE), Image.LANCZOS)
    img.save(path + ".part", "JPEG", quality=88)
    os.replace(path + ".part", path)


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    portal = None if CACHED_ONLY else Portal()
    os.makedirs(os.path.join(d.cache, "detail"), exist_ok=True)
    os.makedirs(os.path.join(d.dir, "images-restricted"), exist_ok=True)

    # 1. Search by material keyword, page through, collect up to CAP distinct works.
    picked = {}  # museum number -> (sys id, ref, title, artist, period, material, query)
    for query in QUERIES:
        if len(picked) >= CAP:
            break
        cache = os.path.join(d.cache, "search-" + re.sub(r"\W+", "_", query) + ".json")
        if os.path.exists(cache):
            rows = [tuple(r) for r in json.load(open(cache, encoding="utf-8"))]
        else:
            if portal is None:
                continue
            criteria = {**CRITERIA, "form.material": query}
            html = portal.post("enquire!searchRecords", criteria)
            total = int(re.search(r"of (\d+) results", html).group(1)) if "results" in html else 0
            print(f"  '{query}': {total} results", flush=True)
            page_one = portal.post("enquire!changeRecordPerPage", {
                **criteria, **TABLE, "form.formAction": "changeRecordPerPage", "form.result.page": "1",
                "form.result.recordPerPage": str(PER_PAGE), "form.result_recordPerPageBottom": str(PER_PAGE)})
            rows = list_rows(page_one)
            pages = -(-min(total, CAP) // PER_PAGE)
            for page in range(2, pages + 1):
                html = portal.post("enquire!changePage", {
                    **criteria, **TABLE, "form.formAction": "changePage", "form.result.page": str(page),
                    "form.result.recordPerPage": str(PER_PAGE)})
                rows += list_rows(html)
            json.dump(rows, open(cache, "w", encoding="utf-8"), ensure_ascii=False)
        for r in rows:
            if r[6] and r[6] not in picked and len(picked) < CAP:
                picked[r[6]] = (*r[:6], query)
        print(f"  after '{query}': {len(picked)} works selected", flush=True)

    # 2. Detail view per work: metadata plus the inline full-size image.
    restricted = []
    for count, (acc, (sys_id, ref, title, artist, period, material, query)) in enumerate(picked.items(), 1):
        cache = os.path.join(d.cache, "detail", file_name(acc) + ".json")
        image_rel = os.path.join("images-restricted", file_name(acc) + ".jpg")
        image_path = os.path.join(d.dir, image_rel)
        if os.path.exists(cache) and os.path.exists(image_path):
            fields = json.load(open(cache, encoding="utf-8"))
        elif CACHED_ONLY:
            continue
        else:
            criteria = {**CRITERIA, "form.material": query, "form.editRecord": f"{ref};{sys_id}"}
            html = portal.post("enquire!viewDetail", criteria)
            fields, b64 = parse_detail(html)
            if not b64:
                print(f"  no image for {acc}", file=sys.stderr)
                continue
            try:
                save_image(b64, image_path)
            except Exception as error:
                print(f"  bad image for {acc}: {error}", file=sys.stderr)
                continue
            json.dump(fields, open(cache, "w", encoding="utf-8"), ensure_ascii=False)
        if count % 100 == 0:
            print(f"  details {count}/{len(picked)}", flush=True)
        brief = [ln.strip() for ln in (fields.get("Brief Description") or "").split("\n") if ln.strip()]
        dims = next((ln for ln in brief if re.search(r"\d\s*(x|×)\s*\d", ln) and "cm" in ln), None)
        date = fields.get("Object Production Date") or period
        artist_name = fields.get("Production Person") or artist
        restricted.append({
            "id": acc,
            "title": fields.get("Object Name") or title,
            "artist": artist_name,
            "creatorInfo": creator_line(artist_name, date),
            "details": details_line(fields.get("Material") or material, dims),
            "url": PORTAL,
            "image": image_rel,
        })
    d.finish([], restricted, {
        "source": "LCSD Museums Collection Search Portal (Hong Kong Museum of Art records)", "endpoint": PORTAL,
        "selection": "no on-display flag exists; Hong Kong Museum of Art records with images found by material "
                     "keyword in this order: oil, sculpture, acrylic, bronze (watercolour and ink paintings omitted; detail views take 10-20 s each); first "
                     f"{CAP} distinct works; the portal then slowed to minutes per detail view, so the run was cut short and only works whose detail view had downloaded (oil paintings, first in the order) are included. Images are the portal's detail-view JPEG, resized to {MAX_EDGE} px",
        "imageLicense": "in copyright / unknown: internal use only",
        "terms": "https://mcms.lcsd.gov.hk/Search/search/importantNotice",
    })


if __name__ == "__main__":
    run()
