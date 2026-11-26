#!/usr/bin/env python3
"""Japanese museums whose collection database runs on jmapps.ne.jp (Waseda System Development's
"I.B.MUSEUM SaaS"): one script for all of them, since every site shares the same pages.

Source: the public website pages, no token or login (jmapps.ne.jp has no robots.txt, so nothing is
disallowed): the result list https://jmapps.ne.jp/<site>/list.html?attach_img=1 (only records with an
image, 100 a page) and each record's page det.html?data_id=N (title, artist, date, materials, size,
number, description in a <table>). The site serves a record's large image (pict.html?pict_size=l,
about 1,600 px) only to the browser session that has just opened that record's page, so each image is
fetched right after its page, one at a time, with the session cookie the site sets (what a browser
does); images are shrunk to 1,200 px.

Selection: jmapps publishes no display status, so each museum gets every collection record with an image,
in list order (database order, which often groups works by type). Library records (books with an ISBN)
and records without a title are left out. onView is never set. The server takes about 3.5 seconds per
record, page plus image, so a large museum takes hours (Hyōgo's 12,000 records about half a day).

Rights: a record whose image the site marks CC0 / public domain / CC BY / CC BY-SA (its cc_license code,
e.g. "ccbysa", which the 21st Century Museum uses for many photographs) goes in artworks.json; everything
else (no licence, or NC / ND) goes in restricted.json with the site's image for internal use only (see
common.py). Some sites overlay a "copy guard" on images. A rerun reuses images already downloaded under the
other classification.

Text: Japanese descriptions go in writeupDutch (the museum's language); English ones (some sites have
bilingual fields) in writeup. Titles: the English title when the site gives one, else the Japanese.

Usage: python3 tools/sources/jmapps.py [museum-id ...] [--cap N]
  default: every museum, in rank order, with all its records; --cap N takes an even spread of N records
  per museum instead (a quick sample)
"""

import argparse
import html
import http.cookiejar
import json
import os
import re
import sys
import urllib.request

from common import Downloader, creator_line, details_line, file_name

BASE = "https://jmapps.ne.jp"
# museum id -> jmapps site, in rank order
MUSEUMS = {
    "21st-century-museum-of-contemporary-art": "kanazawa21_2",
    "tokugawa-art-museum": "tokugawa",
    "hyogo-prefectural-museum-of-art": "hpma",
    "fukuoka-prefectural-museum-of-art": "fma",
    "kitakyushu-municipal-museum-of-art": "kmma",
    "nagoya-city-art-museum": "ncam",
    "kumamoto-prefectural-museum-of-art": "kumabi",
    "mitsui-memorial-museum": "mitsui_museum",
    "mitsubishi-ichigokan-museum": "mimt",
    "the-museum-of-art-kochi": "moak",
    "shimane-art-museum": "shimane_art_museum",
    "sompo-museum-of-art": "sompo",
    "okayama-prefectural-museum-of-art": "okayamakenbi",
    "shizuoka-prefectural-museum-of-art": "spmoa",
    "miyagi-museum-of-art": "mygkb",
    "hiroshima-city-museum-of-contemporary-art": "hmoca_jp",
}

# Field labels (normalised: spaces, slashes and brackets dropped, lower case) -> what they hold.
LABELS = {
    "title_en": ("title", "資料名英語", "資料名英文", "作品名英語", "作品名英文", "英文タイトル"),
    "artist": ("artist", "作家artist", "作家", "作家名", "作者", "制作者", "制作者製造元", "作者作品名", "作家情報", "著者名"),
    "artist_en": ("作家名英語", "作者英語", "作者名英語", "作家情報名英語", "制作者製造元名英語"),
    "date": ("year", "制作年", "制作年西暦", "制作年代", "年代", "作成年月日", "制作年date", "制作年西暦和", "時代"),
    "date_en": ("date", "時代英語"),
    "material": ("materialtechnique", "素材技法", "技法材質", "材質技法", "品質材質", "形質", "材質形状", "技法",
                 "medium", "technique", "technicmaterial", "材質"),
    "size": ("sizeduration", "寸法", "法量", "サイズcm", "寸法sizecm", "寸法メモ", "寸法size", "寸法dimensionscm", "sizecm"),
    "number": ("作品番号accessionnumber", "資料番号", "収蔵品番号collectionnumber", "収蔵no.", "資料id", "collectionno.",
               "作品番号", "収蔵品番号", "登録番号", "accessionnumber"),
    "type": ("分類", "中分類", "小分類", "objecttype", "classification", "コレクション分類", "分野"),
    "text_ja": ("作品解説", "解説"),
    "text_en": ("description",),
    "copyright": ("copyrightnotice", "著作権表示", "クレジット"),
    "book": ("isbn", "書名"),
}
LOOKUP = {label: key for key, labels in LABELS.items() for label in labels}


def norm(label):
    return re.sub(r"[\s　/／()（）・:：&;]+|amp", "", html.unescape(label)).lower()


def text(fragment):
    fragment = re.sub(r"<br\s*/?>", "\n", fragment or "", flags=re.I)
    fragment = html.unescape(re.sub(r"<[^>]+>", "", fragment))
    fragment = re.sub(r"[ \t　]+", " ", fragment)
    return re.sub(r"\n\s*\n+", "\n\n", fragment).strip() or None


def listing(d, site):
    """data_ids of every record with an image, in list order (cached per page)."""
    ids, page = [], 1
    while True:
        cache = os.path.join(d.cache, "list", f"{page:04d}.json")
        if os.path.exists(cache):
            with open(cache) as f:
                found, pages = json.load(f)
        else:
            body = d.get(f"{BASE}/{site}/list.html?keywords=&attach_img=1&list_count=100&page={page}"
                         ).decode("utf-8", "replace")
            found = re.findall(r'href="\./det\.html\?data_id=(\d+)"', body)
            found = list(dict.fromkeys(found))
            m = re.search(r'id="nowPage">\d+<span>/</span>(\d+)', body)
            pages = int(m.group(1)) if m else page
            os.makedirs(os.path.dirname(cache), exist_ok=True)
            with open(cache, "w") as f:
                json.dump([found, pages], f)
        ids += [i for i in found if i not in ids]
        if page >= pages or not found:
            return ids
        page += 1


def parse(page):
    rec = {"fields": {}}
    m = re.search(r"<h1><strong>(.*?)</strong></h1>", page, re.S)
    rec["title"] = text(m.group(1)) if m else None
    m = re.search(r'<div class="bg-tbl"><table>(.*?)</table>', page, re.S)
    for th, td in re.findall(r"<th>(.*?)</th><td[^>]*>(.*?)</td>", m.group(1) if m else "", re.S):
        key = LOOKUP.get(norm(th))
        if key and key not in rec["fields"] and text(td):
            rec["fields"][key] = text(td)
    picts = re.findall(r"pict_array\.push\(\{(.*?)\}\);", page, re.S)
    rec["images"] = []
    for p in picts:
        item = dict(re.findall(r"'(\w+)' : '([^']*)'", p))
        if item.get("pict_data_type", "image") == "image" and item.get("file_url"):
            rec["images"].append({k: item.get(k) for k in ("data_id", "file_url", "cc_license", "rights_statements",
                                                           "credit_title")})
    return rec


def open_licence(cc_license, rights):
    """The site's cc_license codes look like 'ccbysa', 'ccbyncnd', 'cc0', 'pdm'."""
    code = re.sub(r"[^a-z0-9]", "", (cc_license or "").lower())
    if code.startswith("ccby"):
        return "nc" not in code[4:] and "nd" not in code[4:]
    if code in ("cc0", "pdm", "publicdomain") or any(w in (rights or "").lower() for w in ("public domain", "cc0")):
        return True
    return False


def spread(ids, cap):
    """Every id, or with --cap an even spread of cap of them across the list."""
    if cap is None or len(ids) <= cap:
        return ids
    step = len(ids) / cap
    return [ids[int(i * step)] for i in range(cap)]


def run(museum_id, cap):
    site = MUSEUMS[museum_id]
    d = Downloader(museum_id, delay=1.0, workers=1)
    d.max_side = 1200
    ids = listing(d, site)
    chosen = spread(ids, cap)
    print(f"{museum_id}: {len(ids)} records with images, taking {len(chosen)}", flush=True)
    works, restricted, books, untitled = [], [], 0, 0
    for n, data_id in enumerate(chosen, 1):
        cache = os.path.join(d.cache, "det", f"{data_id}.json")
        fresh = False
        if os.path.exists(cache):
            with open(cache, encoding="utf-8") as f:
                rec = json.load(f)
        else:
            try:
                page = d.get(f"{BASE}/{site}/det.html?data_id={data_id}").decode("utf-8", "replace")
            except Exception as error:
                print(f"  {data_id}: {error}", file=sys.stderr)
                continue
            rec, fresh = parse(page), True
            os.makedirs(os.path.dirname(cache), exist_ok=True)
            with open(cache, "w", encoding="utf-8") as f:
                json.dump(rec, f, ensure_ascii=False)
        if n % 100 == 0:
            print(f"  {n}/{len(chosen)}", flush=True)
        f = rec["fields"]
        if "book" in f:
            books += 1
            continue
        if not rec["images"]:
            continue
        if not (rec["title"] or f.get("title_en")):
            untitled += 1
            continue
        image = rec["images"][0]
        image_url = f"{BASE}/{site}/" + image["file_url"].lstrip("./")
        number = f.get("number") or f"jmapps-{data_id}"
        artist = f.get("artist_en") or f.get("artist")
        if f.get("artist_en") and f.get("artist") and f["artist"] not in f["artist_en"]:
            artist = f"{f['artist']} ({f['artist_en']})"
        date = f.get("date_en") or f.get("date")
        out = {
            "id": number,
            "title": f.get("title_en") or rec["title"],
            "artist": artist,
            "creatorInfo": creator_line(artist, date),
            "details": details_line(f.get("material"), f.get("size"), f.get("type")),
            "url": f"{BASE}/{site}/det.html?data_id={data_id}",
            "imageURL": image_url,
            "writeup": f.get("text_en"),
            "writeupDutch": f.get("text_ja"),
        }
        is_open = open_licence(image.get("cc_license"), image.get("rights_statements"))
        folder = "images" if is_open else "images-restricted"
        other = os.path.join(d.dir, "images-restricted" if is_open else "images", file_name(number) + ".jpg")
        target = os.path.join(d.dir, folder, file_name(number) + ".jpg")
        if os.path.exists(other) and not os.path.exists(target):  # classified differently on an earlier run
            os.makedirs(os.path.dirname(target), exist_ok=True)
            os.link(other, target)
        # The image is served only right after its record's page: open the page again if it came from the cache.
        if not os.path.exists(os.path.join(d.dir, folder, file_name(number) + ".jpg")):
            if not fresh:
                try:
                    d.get(f"{BASE}/{site}/det.html?data_id={data_id}")
                except Exception as error:
                    print(f"  {data_id}: {error}", file=sys.stderr)
                    continue
            d.image(image_url, number, folder=folder)
        if is_open:
            works.append((image_url, out))
        else:
            restricted.append({**out, "_downloadURL": image_url})
    d.finish(works, restricted, {
        "source": f"jmapps.ne.jp/{site} (the museum's collection database on jmapps: list and record pages)",
        "endpoint": f"{BASE}/{site}/list.html?attach_img=1",
        "selection": ("jmapps publishes no display status: collection records with an image, not known to be on view"
                      + (f" (an even spread of {len(chosen)} across the museum's {len(ids)})" if len(ids) > len(chosen)
                         else f" (all {len(ids)})") + (f"; {books} library records left out" if books else "")
                      + (f"; {untitled} records without a title left out" if untitled else "")),
        "imageLicense": "CC0 / public domain / CC BY(-SA) marked on the record in artworks.json; everything else "
                        "restricted (internal use only)",
        "terms": f"{BASE}/{site}/",
    })


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("museums", nargs="*")
    parser.add_argument("--cap", type=int, default=None, help="an even spread of N records per museum (default: all)")
    args = parser.parse_args()
    # A cookie jar, as a browser has: the site authorises each image for the session that opened its page.
    urllib.request.install_opener(urllib.request.build_opener(
        urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())))
    for museum_id in args.museums or list(MUSEUMS):
        run(museum_id, args.cap)


if __name__ == "__main__":
    main()
