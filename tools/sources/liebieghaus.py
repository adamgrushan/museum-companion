#!/usr/bin/env python3
"""Liebieghaus Skulpturensammlung (Frankfurt): the collection highlights on liebieghaus.de.

Source: liebieghaus.de (Drupal). The collection sections /de/antike, /de/mittelalter and
/de/renaissance-bis-klassizismus link the sculptures the museum presents online (/de/<section>/<slug>); each page
has the title and artist, a sidenote (attribution/date, material, size), a German text and photos (we take the
first photo's "artwork" rendition, shrunk to 1,200 px). robots.txt asks for Crawl-delay: 10, so every request is
10 s apart.

Selection: the highlight works the museum presents on its collection pages (the site doesn't mark display status;
these are the permanent collection's key works), all with photos.

Rights: no licence is stated (the site has a picture-credits page), so every work goes to restricted.json with the
museum's web image in images-restricted/ for internal use only (see common.py). Texts are German, so they go in
writeupDutch ("the museum's language").

Usage: python3 tools/sources/liebieghaus.py
"""

import html
import re

from common import Downloader, creator_line, details_line
from sitepages import page, text

MUSEUM_ID = "liebieghaus"
SITE = "https://liebieghaus.de"
SECTIONS = {"antike": "Antike", "mittelalter": "Mittelalter", "renaissance-bis-klassizismus": "Renaissance bis Klassizismus"}


def run():
    d = Downloader(MUSEUM_ID, delay=10.0, workers=1)
    d.max_side = 1200
    restricted, seen = [], set()
    for section, label in SECTIONS.items():
        body = page(d, f"{SITE}/de/{section}", "section-" + section)
        slugs = list(dict.fromkeys(re.findall(r'href="/de/%s/([a-z0-9-]+)"' % section, body)))
        print(f"  {section}: {len(slugs)} works", flush=True)
        for slug in slugs:
            if slug in seen:
                continue
            seen.add(slug)
            try:
                work = page(d, f"{SITE}/de/{section}/{slug}", f"{section}-{slug}")
            except Exception as error:
                print(f"  {slug}: {error}")
                continue
            img = re.search(r'data-src-set="(/sites/default/files/styles/artwork/public/[^" ]+)', work)
            if not img:
                continue
            title = re.search(r'<div class="lh-artwork__title-artwork">(.*?)</div>', work, re.S)
            artist = re.search(r'<div class="lh-artwork__title-artist">(.*?)</div>', work, re.S)
            note = re.search(r'<div class="lh-sidenote__body">(.*?)<dl class="lh-sharer"', work, re.S)
            note_lines = [l for l in (text(note.group(1)) or "").split("\n") if l.strip()] if note else []
            essay = re.search(r'<div class="lh-typography[^"]*">(.*?)</div>', work.split('lh-sidenote__body', 1)[-1], re.S)
            url = SITE + html.unescape(img.group(1))
            artist = text(artist.group(1)) if artist else None
            restricted.append({
                "id": f"liebieghaus-{slug}",
                "title": text(title.group(1)) if title else slug,
                "artist": artist,
                "creatorInfo": creator_line(artist, note_lines[0] if note_lines else None),
                "details": details_line(label, *note_lines[1:]),
                "url": f"{SITE}/de/{section}/{slug}",
                "imageURL": url,
                "writeupDutch": text(essay.group(1)) if essay else None,
                "_downloadURL": url,
            })
    print(f"{MUSEUM_ID}: {len(restricted)} works")
    d.finish([], restricted, {
        "source": "liebieghaus.de collection pages (Antike, Mittelalter, Renaissance bis Klassizismus)",
        "endpoint": SITE + "/de/antike",
        "selection": "the highlight sculptures the museum presents on its collection pages (display status not marked)",
        "imageLicense": "no licence stated: internal use only",
        "terms": SITE + "/de/bildnachweise",
    })


if __name__ == "__main__":
    run()
