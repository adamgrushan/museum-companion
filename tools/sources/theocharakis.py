#!/usr/bin/env python3
"""Theocharakis Foundation (Athens): the Spyros Papaloukas collection, listed on SearchCulture.gr and shown on
the foundation's own Papaloukas site, exhibition.thfdigital.gr.

Source: SearchCulture.gr (EKT's national aggregator) lists the foundation's one collection, "Συλλογή Σπύρου
Παπαλουκά" (2,567 items), as plain GET pages of 30 results:
  https://www.searchculture.gr/aggregator/portal/collections/theocharakis/search?page.page=N&resultsMode=GRID
      &sortResults=TITLE
each result giving the item id, Greek title, date, type (Έργο ζωγραφικής = painting, Ζωγραφικό σχέδιο /
Σκίτσο = drawing), creator and image licence. Each item links to its page on the foundation's site,
https://exhibition.thfdigital.gr/en/projects/<n>/ (English title, technique, dimensions, date and the photo,
/wp-content/uploads/extra_large/<file>.jpg, about 1,200 px, or large/ on a few pages). SearchCulture's search API needs a registered
key (not used) and its item /json and /xml links answer with an error page, so the HTML pages are used.
robots.txt allows everything on both sites; one request a second.

Selection: the foundation shows only temporary exhibitions (thf.gr), so nothing is known to be on view: every
item of the collection with a photo, the 539 paintings first, then the 2,028 drawings and sketches (2,567, under
the 3,000 cap).

Rights: SearchCulture gives every item's image as CC BY-SA 4.0, but the foundation's own site's terms of use
allow only private, educational or research use, and Papaloukas (died 1957) stays in copyright until the end
of 2027. Until the user decides, every work goes to restricted.json with the photo in images-restricted/ for
internal use only (see common.py); the licence SearchCulture states is kept in source.json.

Usage: python3 tools/sources/theocharakis.py
"""

import html
import re
import sys

from common import Downloader, creator_line, details_line
from sitepages import page, text

MUSEUM_ID = "theocharakis-foundation"
AGGREGATOR = "https://www.searchculture.gr"
LISTING = AGGREGATOR + "/aggregator/portal/collections/theocharakis/search?page.page={n}&resultsMode=GRID&sortResults=TITLE"
SITE = "https://exhibition.thfdigital.gr"
WORK = SITE + "/en/projects/{n}/"
PAINTING = "Έργο ζωγραφικής"


def cards(body):
    """The results on one SearchCulture listing page."""
    found = []
    for block in re.split(r'<div\s+class="col-xs-12 col-sm-6 col-md-4 col-lg-4 edm-entity-result">', body)[1:]:
        link = re.search(r'href="/aggregator/edm/theocharakis/([\w-]+)"', block)
        if not link:
            continue
        fields = dict((text(k), html.unescape(v).strip())
                      for k, v in re.findall(r"<dt>(.*?)</dt>\s*<dd[^>]*data-title=\"([^\"]*)\"", block, re.S))
        title = re.search(r'<h6[^>]*data-title="([^"]*)"', block)
        licence = re.search(r'<a class="btn btn-link rdf_view" href="([^"]*)"[^>]*>\s*([^<]+?)\s*</a>', block)
        found.append({
            "item": link.group(1),
            "titleGreek": html.unescape(title.group(1)).strip() if title else None,
            "date": fields.get("Χρονολόγηση"),
            "type": fields.get("Τύπος τεκμηρίου"),
            "creator": fields.get("Δημιουργός"),
            "licence": licence.group(2) if licence else None,
            "licenceURL": licence.group(1) if licence else None,
        })
    return found


def listing(d):
    items, seen, n, total = [], set(), 1, None
    while True:
        body = page(d, LISTING.format(n=n), f"list-{n:03d}")
        if total is None:
            m = re.search(r"var itemsNum = '(\d+)'", body)
            total = int(m.group(1)) if m else 0
            pages = int(re.search(r"var maxPages = '(\d+)'", body).group(1))
            print(f"{MUSEUM_ID}: {total} items on {pages} pages", flush=True)
        for card in cards(body):
            if card["item"] not in seen:
                seen.add(card["item"])
                items.append(card)
        if n >= pages:
            break
        n += 1
    if len(items) != total:
        print(f"  listed {len(items)} of {total} (paging order shifted?)", flush=True)
    return items


def work(body):
    fields = dict((text(k).rstrip(":"), text(v)) for k, v in re.findall(r"<th>(.*?)</th>\s*<td>(.*?)</td>", body, re.S))
    image = re.search(r'<img alt="" src="(https://exhibition\.thfdigital\.gr/wp-content/uploads/(?:extra_large|large)/[^"]+)"', body)
    artist = re.search(r'<h3>([^<]+)</h3>\s*<div class="item-details">', body)
    return fields, html.unescape(image.group(1)) if image else None, text(artist.group(1)) if artist else None


def run():
    d = Downloader(MUSEUM_ID, delay=1.0, workers=1)
    d.max_side = 1200
    items = listing(d)
    items.sort(key=lambda c: 0 if c["type"] == PAINTING else 1)  # stable: paintings first
    restricted, licences = [], {}
    for k, card in enumerate(items, 1):
        if k % 200 == 0:
            print(f"  {k}/{len(items)}", flush=True)
        number = card["item"].rsplit("-", 1)[1]
        url = WORK.format(n=number)
        try:
            fields, image, artist = work(page(d, url, f"work-{number}"))
        except Exception as error:
            print(f"  {url}: {error}", file=sys.stderr)
            continue
        if not image:
            continue
        licences[card["licence"]] = licences.get(card["licence"], 0) + 1
        artist = artist or (card["creator"] or "").split(",")[0].strip() or None
        date = fields.get("chronology") or card["date"]
        restricted.append({
            "id": f"THF {number}",
            "title": fields.get("title") or card["titleGreek"] or "Untitled",
            "artist": artist,
            "creatorInfo": creator_line(artist, date),
            "details": details_line(fields.get("technique"), fields.get("dimensions"),
                                    "painting" if card["type"] == PAINTING else "drawing",
                                    card["titleGreek"] and f"Greek title: {card['titleGreek']}"),
            "url": url,
            "imageURL": image,
            "_downloadURL": image,
        })
    print(f"{MUSEUM_ID}: licences stated on SearchCulture: {licences}", flush=True)
    d.finish([], restricted, {
        "source": "SearchCulture.gr collection listing (Συλλογή Σπύρου Παπαλουκά) and the foundation's "
                  "exhibition.thfdigital.gr work pages",
        "endpoint": LISTING.format(n=1),
        "selection": "nothing known to be on view (the foundation shows temporary exhibitions): every item of the "
                     "Papaloukas collection with a photo, paintings first, then drawings and sketches",
        "imageLicense": f"SearchCulture states {licences} for these images, but the foundation's site terms allow only "
                        "private, educational or research use and Papaloukas (d. 1957) is in copyright until the end "
                        "of 2027: kept restricted (internal use only) until the user decides",
        "terms": SITE + "/en/terms-of-use-2/",
    })


if __name__ == "__main__":
    run()
