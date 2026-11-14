#!/usr/bin/env python3
"""Dahesh Museum of Art (New York): the collection works shown on daheshmuseum.org.

The site is WordPress, but its /wp-json/ exposes only oEmbed (no collection route), so this reads
the public listing pages (search-the-collection/artists_<letter>/, plus the category pages) and
each work's "portfolio" page. robots.txt only disallows /wp-admin/.
The museum has no permanent galleries (it shows loans and online selections), so onView is not set.
The site states no open-access / public-domain licence for images, so every work goes to
restricted.json with its web image kept for internal use only.

Usage: python3 tools/sources/dahesh.py
"""

import html
import os
import re
import urllib.error
import urllib.request

from common import Downloader, USER_AGENT, clean, creator_line, details_line

MUSEUM_ID = "dahesh-museum-of-art"
BASE = "https://daheshmuseum.org/"
LETTER_PATHS = ["collection/search-the-collection/artists_{l}/", "collection/browse-the-collection/artists_{l}/"]
CATEGORY_PATHS = ["paintings/", "sculpture-work/", "collection/search-the-collection/works-on-paper/", "animals/",
                  "browse_mythology/", "genre-works/", "hunting/", "landscapes-2/", "orientalists/", "portraits/",
                  "religious/", "collection/recent-acquisitions-dma/"]
LINK = re.compile(r'href="(https://daheshmuseum\.org/portfolio/([^"/]+)/[^"]*)"')
POST_ID = re.compile(r'class="post_grid_module post-(\d+) ')


def page(d, url):
    """HTML of a page (cached), or None on 404."""
    name = "pages/" + re.sub(r"[^A-Za-z0-9]+", "_", url.replace(BASE, "")) + ".html"
    path = os.path.join(d.cache, name)
    if os.path.exists(path):
        return open(path, encoding="utf-8").read()
    try:
        text = d.get(url).decode("utf-8", "replace")
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return None
        raise
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return text


def listing(d, path):
    """Portfolio links from a listing and its /page/N/ continuation pages."""
    links, n = {}, 1
    while True:
        text = page(d, BASE + path + (f"page/{n}/" if n > 1 else ""))
        if text is None:
            break
        found = LINK.findall(text)
        if not found:
            break
        for url, slug in found:
            links.setdefault(slug, url)
        if f"/page/{n + 1}/" not in text:
            break
        n += 1
    return links


def parse(text, url):
    m = re.search(r'<div class="entry">(.*?)<div class="clearboth">', text, re.S)
    if not m:
        return None
    entry = m.group(1)
    first = re.search(r"<p>(.*?)</p>", entry, re.S)
    if not first:
        return None
    lines = [clean(x) for x in re.split(r"<br\s*/?>", first.group(1))]
    lines = [l for l in lines if l]
    if len(lines) < 2:
        return None
    head = re.search(r"<strong>(.*?)</strong>", first.group(1), re.S)
    artist = clean(head.group(1)).strip(" ,") if head else None
    title_m = re.search(r"<em>(.*?)</em>", first.group(1).split("<br", 1)[1] if "<br" in first.group(1) else "", re.S)
    title = clean(title_m.group(1)) if title_m else lines[1]
    date = None
    if len(lines) > 1:
        after = lines[1].split(title, 1)[-1].lstrip(", ").strip() if title in lines[1] else None
        date = after or None
    accession = next((l for l in reversed(lines[2:]) if re.fullmatch(r"[A-Za-z]*\.?\d{4}\.\d+[\w.\-/]*|\d{4}\.\d+[\w.\-/ ]*", l)), None)
    middle = [l for l in lines[2:] if l != accession]
    medium = middle[0] if middle else None
    # description: paragraphs after the caption paragraph
    rest = entry[first.end():]
    paras = [clean(p) for p in re.findall(r"<p>(.*?)</p>", rest, re.S)]
    writeup = "\n\n".join(p for p in paras if p) or None
    img = re.search(r'<img[^>]+src="(https://daheshmuseum\.org/wp-content/uploads/[^"]+)"', entry)
    return {"artist": artist, "title": title, "date": date, "medium": medium, "accession": accession,
            "writeup": writeup, "img": img.group(1) if img else None}


def best_image(d, url):
    """The un-resized upload when it exists (the page shows e.g. -300x207), else the page's own image."""
    full = re.sub(r"-\d+x\d+(\.\w+)$", r"\1", url)
    if full != url:
        d._pace()
        try:
            req = urllib.request.Request(full, method="HEAD", headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=60) as r:
                if r.status == 200 and r.headers.get("Content-Type", "").startswith("image/jpeg"):
                    return full
        except Exception:
            pass
    return url


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    links = {}
    for letter in "abcdefghijklmnopqrstuvwxyz":
        for tpl in LETTER_PATHS:
            found = listing(d, tpl.format(l=letter))
            if found:
                links.update({k: v for k, v in found.items() if k not in links})
                break
    for path in CATEGORY_PATHS:
        for slug, url in listing(d, path).items():
            links.setdefault(slug, url)
    print(f"{MUSEUM_ID}: {len(links)} work pages")
    restricted, seen = [], set()
    for number, (slug, url) in enumerate(sorted(links.items()), 1):
        text = page(d, url)
        rec = parse(text, url) if text else None
        if not rec or not rec["img"]:
            print(f"  skipped {slug}: no parsable record/image")
            continue
        pid = (re.search(r'class="post-(\d+) portfolio', text) or [None, slug])[1]
        work_id = rec["accession"] or f"dahesh-{pid}"
        if work_id in seen:
            work_id = f"{work_id}-{pid}"
        seen.add(work_id)
        canonical = url.split("/gallery/")[0] + "/"
        restricted.append({
            "id": work_id, "title": rec["title"], "artist": rec["artist"],
            "creatorInfo": creator_line(rec["artist"], rec["date"]),
            "details": details_line(rec["medium"]),
            "url": canonical, "imageURL": canonical, "writeup": rec["writeup"],
            "_downloadURL": best_image(d, rec["img"]),
        })
        if number % 100 == 0:
            print(f"  parsed {number}/{len(links)}")
    d.finish([], restricted, {
        "source": "Dahesh Museum of Art website (WordPress listing and work pages; /wp-json has no collection route)",
        "endpoint": BASE + "collection/search-the-collection/",
        "selection": "All collection works with an image published on daheshmuseum.org (artist A-Z listings and category pages). "
                     "The museum has no permanent galleries in New York (it shows works online and in loans), so onView is not set.",
        "imageLicense": "None stated by the museum; all images treated as in copyright and kept for internal use only",
        "terms": BASE,
    })


if __name__ == "__main__":
    run()
