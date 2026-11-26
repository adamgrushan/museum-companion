#!/usr/bin/env python3
"""National Portrait Gallery (Canberra): the portraits on display, from portrait.gov.au.

Source: the museum's site. The portraits list https://www.portrait.gov.au/portraits.php with l=in ("on
display") and show=all lists every portrait on display (~120) on one page, each with the sitter/title, date,
artist, medium (in a comment), "On display: Gallery <n>", dimensions and © line (in the overlay caption),
the accession number in its link /portraits/<number>/<slug>, and a 1,000 px photo (/files/.../i<n>-wd.jpg).
robots.txt sets Crawl-delay: 15 and disallows /collection, /portraitbrowser/, /gallery/ and others, but not
portraits.php, /portraits/ or /files/; we wait 15 seconds between requests, and need no work pages.

Selection: the portraits on display (onView true).

Rights: "© National Portrait Gallery of Australia" or the artist; no open licence, so every portrait goes to
restricted.json with the museum's web image in images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/npgcanberra.py
"""

import html
import re

from common import Downloader, creator_line, details_line
from sitepages import page, text

MUSEUM_ID = "national-portrait-gallery-canberra"
SITE = "https://www.portrait.gov.au"
ALL = (SITE + "/portraits.php?direction=1&advanced=no&show=all&display=images&query=&querymode=&sa=all&l=in"
       "&sort=acquired&ey=&sy=&by=-1&m=&i=yes&s=&ss=&g=&e=&sagsy=&sagey=&ae=&agn=&aagsy=&aagey=&p=-1&pt=&d=-1"
       "&ay=&f=-1&cp=&cu=&r=&ch=&sc=")


def run():
    d = Downloader(MUSEUM_ID, delay=15.0, workers=1)
    body = page(d, ALL, "on-display-all")
    blocks = re.findall(r'(<a href="/portraits/([^"/]+)/([^"/]+)" class="portrait".*?</a>\s*<!--(.*?)-->)', body, re.S)
    print(f"{MUSEUM_ID}: {len(blocks)} portraits on display")
    restricted, seen = [], set()
    for block, number, slug, overlay in blocks:
        img = re.search(r'srcset="([^" ]+-wd\.jpg)', block) or re.search(r'<img src="([^"]+)"', block)
        if not img:
            continue
        artist = re.search(r"<h4>(.*?)</h4>", block, re.S)
        h3 = re.search(r"<h3>(.*?)</h3>", block, re.S)
        date = re.search(r'<div class="reduceddate">(.*?)</div>', h3.group(1), re.S) if h3 else None
        title = text(re.sub(r'<div class="reduceddate">.*?</div>', "", h3.group(1), flags=re.S)) if h3 else None
        medium = re.search(r"<!--(.*?)-->", block, re.S)
        room = re.search(r"On display:\s*([^<]+)", block)
        lines = [l.strip() for l in (text(re.sub(r"<div class=detail>.*", "", overlay, flags=re.S)) or "").split("\n") if l.strip()]
        extra = [l for l in lines[2:] if not l.startswith("Full details")]
        artist = text(artist.group(1)) if artist else None
        if number in seen:
            continue
        seen.add(number)
        rec = {
            "id": number,
            "title": title or "Untitled",
            "artist": artist,
            "creatorInfo": creator_line(artist, text(date.group(1)) if date else None),
            "details": details_line(text(medium.group(1)) if medium else None, *extra,
                                    f"On display: {room.group(1).strip()}" if room else None),
            "url": f"{SITE}/portraits/{number}/{slug}/",
            "imageURL": SITE + html.unescape(img.group(1)),
            "onView": True,
        }
        restricted.append({**{k: v for k, v in rec.items() if v}, "_downloadURL": rec["imageURL"]})
    d.finish([], restricted, {
        "source": "portrait.gov.au portraits list, 'on display' filter (portraits.php?l=in&show=all)",
        "endpoint": ALL,
        "selection": "the portraits on display (onView)",
        "imageLicense": "© National Portrait Gallery of Australia or the artist: internal use only",
        "terms": SITE + "/content/copyright",
    })


if __name__ == "__main__":
    run()
