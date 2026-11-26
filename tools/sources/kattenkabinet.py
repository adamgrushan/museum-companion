#!/usr/bin/env python3
"""KattenKabinet / Cat Cabinet (Amsterdam): its collection posts on kattenkabinet.nl.

Source: the museum's WordPress site. Collection works are posts in the sub-categories of "Collection"
(paintings, statues, posters, prints, drawings, photography, ...; ~150 posts), which the public WordPress
REST API serves (https://kattenkabinet.nl/en/wp-json/wp/v2/posts?categories=..., no key or login). Each post
has the inventory number and artist in its title, a short caption (artist, title, date, dimensions, often the
room it hangs in, type) and the photo in its content (full size; the featured image is often a thumbnail).
robots.txt only disallows /wp-admin/; one request a second.

Selection: every collection post with a photo, paintings and statues first (all fit under 3,000). The room
names in the captions (e.g. "Muziekkamer") are kept in details; onView isn't set.

Rights: no licence is stated, so every work goes to restricted.json with the museum's web image in
images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/kattenkabinet.py
"""

import html
import re

from common import Downloader, details_line, query_url
from sitepages import text

MUSEUM_ID = "cat-cabinet"
API = "https://kattenkabinet.nl/en/wp-json/wp/v2/"
FIRST = ("paintings", "statues")


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    d.max_side = 1200
    cats = d.json(query_url(API + "categories", {"per_page": 100}), "categories.json")
    parent = next(c["id"] for c in cats if c["slug"] == "collection")
    sub = {c["id"]: c["slug"] for c in cats if c["parent"] == parent}
    posts, page = [], 1
    while page < 50:
        batch = d.json(query_url(API + "posts", {"categories": ",".join(map(str, sub)), "per_page": 100,
                                                 "page": page, "_embed": "wp:featuredmedia"}), f"posts-{page:02d}.json")
        posts += batch
        if len(batch) < 100:
            break
        page += 1
    print(f"{MUSEUM_ID}: {len(posts)} collection posts")
    records = []
    for p in posts:
        content = p["content"]["rendered"]
        img = re.search(r'<img[^>]+src="(https://kattenkabinet\.nl/wp-content/uploads/[^"]+)"', content)
        media = ((p.get("_embedded") or {}).get("wp:featuredmedia") or [{}])[0]
        image = html.unescape(img.group(1)) if img else media.get("source_url")
        if not image:
            continue
        image = re.sub(r"-\d+x\d+(\.\w+)$", r"\1", image)  # a WordPress size rendition: take the original
        title = html.unescape(p["title"]["rendered"])
        number = re.match(r"([A-Z]{1,2}[ -]?\d{3,4})\b", title)
        lines = [l.strip(" ,") for l in (text(content) or "").split("\n") if l.strip(" ,")]
        kinds = [sub[c] for c in p.get("categories", []) if c in sub]
        # The post title is "<number> <artist> - <title>" or "<artist> – <title>"; captions either start with
        # the artist and title lines, or with the title followed by date and technique.
        bare = title[number.end():].strip() if number else title
        halves = [x.strip(" ‘’'\"") for x in re.split(r"\s+[–-]\s*", bare, 1)]
        post_artist, post_name = (halves[0], halves[1]) if len(halves) == 2 else (None, bare)
        norm = lambda x: re.sub(r"\W+", "", (x or "").lower())
        if len(lines) > 1 and (not post_artist or norm(lines[0]).startswith(norm(post_artist)[:6])):
            artist, name, lines = lines[0], lines[1], lines[2:]
        else:
            artist, name = post_artist, post_name
            lines = [l for l in lines if norm(l).strip() and not norm(post_name).startswith(norm(l)[:10])]
        records.append((0 if any(k in FIRST for k in kinds) else 1, {
            "id": number.group(1).replace("-", " ") if number else f"kk-{p['id']}",
            "title": name.strip("‘’'\" ") or title,
            "artist": artist,
            "creatorInfo": artist,
            "details": details_line(*lines, ", ".join(kinds) or None),
            "url": p.get("link"),
            "imageURL": image,
        }))
    records.sort(key=lambda r: r[0])
    restricted, seen = [], set()
    for _, rec in records[:3000]:
        if rec["id"] in seen:
            rec["id"] = f"{rec['id']} ({rec['url'].rstrip('/').rsplit('/', 1)[1]})"
        seen.add(rec["id"])
        restricted.append({**{k: v for k, v in rec.items() if v}, "_downloadURL": rec["imageURL"]})
    d.finish([], restricted, {
        "source": "kattenkabinet.nl collection posts (the site's WordPress REST API, Collection sub-categories)",
        "endpoint": API + "posts",
        "selection": "every collection post with a photo (the site doesn't say what is on view), paintings and "
                     "statues first",
        "imageLicense": "no licence stated: internal use only",
        "terms": "https://kattenkabinet.nl/en/",
    })


if __name__ == "__main__":
    run()
