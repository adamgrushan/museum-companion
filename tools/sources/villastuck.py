#!/usr/bin/env python3
"""Museum Villa Stuck (Munich): its online collection ("Sammlung Online") on villastuck.de.

Source: the museum's TYPO3 site. The list https://www.villastuck.de/sammlung-online/liste (~300 works, 30 a
page; each page links the next with its own cHash, so we follow the links) links each work's page
/sammlung-online/detail/<slug>-<number>. Each work page gives the artist, title and date, object type,
material, dimensions, signature, "Ausgestellt" (the room where it is shown, when it is on display), inventory
number, credit line, the photo (TYPO3's processed rendition, ~1,000-1,500 px), the photographer and the
photo's licence. robots.txt is empty; one request a second.

Selection: works with an "Ausgestellt" room (onView true; the villa's historic rooms; "Nein" means not on
display), paintings and sculpture first. (--all: every work in the online collection with a photo.)

Rights: photos the site marks public carry "CC BY-SA 4.0" with the photographer's credit: those go to
artworks.json (licence and credit in details). Photos marked not public go to restricted.json with the web
image in images-restricted/ for internal use only (see common.py).

Usage: python3 tools/sources/villastuck.py [--all]
"""

import html
import re
import sys

from common import Downloader, creator_line, details_line
from sitepages import page, text

MUSEUM_ID = "villa-stuck"
SITE = "https://www.villastuck.de"
LIST = SITE + "/sammlung-online/liste?rs=1&cHash=fe67f22297c12f828dee7c4e74dfd4dd"
FIRST = ("gemälde", "skulptur", "plastik", "relief")


def listing(d):
    queue, done, slugs = [LIST], set(), []
    while queue and len(done) < 100:
        url = queue.pop(0)
        if url in done:
            continue
        done.add(url)
        body = page(d, url, f"list-{len(done):03d}")
        for slug in re.findall(r'href="/sammlung-online/detail/([^"?]+)"', body):
            if slug not in slugs:
                slugs.append(slug)
        for link in re.findall(r'href="(/sammlung-online/liste\?tx_so_displayso%5Bpage%5D=\d+&amp;cHash=[0-9a-f]+)"', body):
            link = SITE + html.unescape(link)
            if link not in done and link not in queue:
                queue.append(link)
    return slugs


def specs(body):
    aside = body[body.find('<template id="so-detail-aside">'):body.find("</template>")]
    return {text(k): re.sub(r"\s*\n\s*", " ", text(re.sub(r"</li>", "; ", v)) or "").strip("; ") for k, v in re.findall(
        r'<dt class="mms_spec_header">(.*?)</dt>\s*<dd class="mms_spec_value">(.*?)</dd>', aside, re.S)}


def parse(slug, body):
    f = specs(body)
    img = re.search(r'<figure class="mms_single-mainimage"[^>]*><img class="([^"]*)"\s+src="([^"]+)"\s+data-original-src="([^"]+)"', body)
    heading = re.search(r'<h1 class="mms_title">(.*?)</h1>', body, re.S)
    parts = [p.strip(" ,\n\t") for p in re.split(r"<br\s*/?>", heading.group(1))] if heading else []
    title = text(parts[0]).rstrip(",") if parts else None
    artist = ", ".join(text(a) for a in re.findall(r"<a [^>]*>(.*?)</a>", heading.group(1), re.S)) if heading else None
    date = text(parts[-1]) if len(parts) > 2 else None
    photo = re.search(r'mms_imgcopyright__autor">(.*?)</div>', body, re.S)
    licence = re.search(r'class="cc_licence"[^>]*>.*?</i>\s*(.*?)<span', body, re.S)
    is_public = bool(img) and "ispublic" in img.group(1).split()
    image = SITE + html.unescape(img.group(3)) if img else None
    number = f.get("Inventarnummer")
    return f.get("Objektart"), is_public, {
        "id": number or f"stuck-{slug}",
        "title": title or "Ohne Titel",
        "artist": artist or None,
        "creatorInfo": creator_line(artist or None, date),
        "details": details_line(f.get("Objektart"), f.get("Material"), f.get("Maße"), f.get("Signatur / Beschriftung"),
                                f.get("Creditline"), f"Raum: {f['Ausgestellt']}" if f.get("Ausgestellt") and f["Ausgestellt"].lower() != "nein" else None,
                                text(photo.group(1)) if photo else None,
                                f"Lizenz: {text(licence.group(1))}" if licence and is_public else None),
        "url": f"{SITE}/sammlung-online/detail/{slug}",
        "imageURL": image,
        "onView": True if f.get("Ausgestellt") and f["Ausgestellt"].lower() != "nein" else None,
    }


def run():
    everything = "--all" in sys.argv
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    slugs = listing(d)
    print(f"{MUSEUM_ID}: {len(slugs)} works in the online collection")
    rows = []
    for slug in slugs:
        try:
            body = page(d, f"{SITE}/sammlung-online/detail/{slug}", "work-" + slug)
        except Exception as error:
            print(f"  {slug}: {error}")
            continue
        kind, is_public, rec = parse(slug, body)
        if not rec["imageURL"] or not (rec["onView"] or everything):
            continue
        rows.append((0 if (kind or "").lower() in FIRST else 1, is_public, rec))
    rows.sort(key=lambda p: p[0])
    print(f"{MUSEUM_ID}: {sum(1 for r in rows if r[2]['onView'])} on display with photos")
    works, restricted, seen = [], [], set()
    for _, is_public, rec in rows[:3000]:
        if rec["id"] in seen:
            rec["id"] = f"{rec['id']} ({rec['url'].rsplit('/', 1)[1]})"
        seen.add(rec["id"])
        rec = {k: v for k, v in rec.items() if v is not None}
        if is_public:
            works.append((rec["imageURL"], rec))
        else:
            restricted.append({**rec, "_downloadURL": rec["imageURL"]})
    d.finish(works, restricted, {
        "source": "villastuck.de Sammlung Online (TYPO3 list and work pages)",
        "endpoint": LIST,
        "selection": ("every work in the online collection with a photo" if everything else
                      "works with an 'Ausgestellt' room (on display in the villa)") + ", paintings and sculpture first",
        "imageLicense": "CC BY-SA 4.0 for photos the site marks public (artworks.json, credit in details); the rest "
                        "internal use only",
        "terms": SITE + "/impressum",
    })


if __name__ == "__main__":
    run()
