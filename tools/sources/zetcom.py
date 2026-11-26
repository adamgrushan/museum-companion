#!/usr/bin/env python3
"""Museums whose collection site is zetcom's "Collections Online" for MuseumPlus (<name>.zetcom.net, or the
museum's own domain): one
script for all of them, since every site shares the same layout.

Source: each site's own public search backend, the Solr core the site's search page queries,
https://<site>.zetcom.net/solr/published/select?q=*:*&fq=type:Object (no token or login; the sites have no
robots.txt). Records hold title, people, date, materials and techniques, inventory number, display status
(status_en_s) and image paths; images are https://<site>.zetcom.net/<img_s> (the "large" rendition, shrunk to
1,200 px). One request a second. kunstmuseum_liechtenstein.zetcom.net has an underscore in its host name,
which Python's TLS check rejects although the certificate is valid (curl accepts it), so that site would be
fetched with curl; it is held back, though: its images answer 403 to a plain request (hotlink protection), and getting
around that isn't done. The image servers of the Antikenmuseum Basel, the Museum Kunst der Westküste and
the Musée Jenisch do the same, so they are held back too; only Prince Eugens Waldemarsudde serves its images
to a plain request.

Selection: works the site marks "On display" when it uses the status (Prince Eugens Waldemarsudde does);
otherwise all collection objects with an image, at most 3,000 (an even spread when there are more). onView
is set only from the status.

Rights: the sites give no licence, so every image goes to restricted.json for internal use only (see
common.py).

Usage: python3 tools/sources/zetcom.py [museum-id ...]
"""

import subprocess
import sys
import time
import urllib.parse

from common import USER_AGENT, Downloader, creator_line, details_line

MUSEUMS = {  # museum id -> (site, language for texts)
    "prince-eugens-waldemarsudde": ("https://collection-pew.zetcom.net", "sv"),
}
# Held back: their images answer 403 to a plain request (hotlink protection); getting around that isn't
# done, so these wait for the user's decision.
HELD = {"kunstmuseum-liechtenstein": ("https://kunstmuseum_liechtenstein.zetcom.net", "de"),
        "basel-museum-of-ancient-art-and-ludwig-collection": ("https://antikenmuseumbasel.zetcom.net", "de"),
        "museum-kunst-der-westkuste": ("https://mkdw.zetcom.net", "de"),
        "musee-jenisch": ("https://collection.museejenisch.ch", "fr")}
CAP = 3000
ROWS = 500


class CurlDownloader(Downloader):
    """Downloader whose requests go through curl (for a host name Python's TLS check rejects)."""

    def get(self, url, headers=None, retries=6):
        url = urllib.parse.quote(url, safe=":/?#[]@!$&'()*+,;=%~")
        last = None
        for attempt in range(retries):
            self._pace()
            command = ["curl", "-sS", "--fail", "-m", "60", "-A", USER_AGENT]
            for key, value in (headers or {}).items():
                command += ["-H", f"{key}: {value}"]
            result = subprocess.run(command + [url], capture_output=True)
            if result.returncode == 0:
                return result.stdout
            last = result.stderr.decode(errors="replace").strip()
            if "404" in last or "403" in last:
                raise RuntimeError(f"{url}: {last}")
            time.sleep(2.0 * (attempt + 1))
        raise RuntimeError(f"{url}: {last}")


def search(d, site, status_filter):
    docs, start = [], 0
    while True:
        params = [("q", "*:*"), ("fq", "type:Object"), ("wt", "json"), ("rows", ROWS), ("start", start),
                  ("sort", "id asc")]
        if status_filter:
            params.append(("fq", 'status_en_s:("On display")'))
        url = f"{site}/solr/published/select?" + urllib.parse.urlencode(params)
        name = f"solr-{'on' if status_filter else 'all'}-{start:06d}.json"
        data = d.json(url, cache_name=name)["response"]
        if start == 0:
            print(f"  {site}: {data['numFound']} objects{' on display' if status_filter else ''}", flush=True)
        docs += data["docs"]
        start += ROWS
        if start >= data["numFound"] or not data["docs"]:
            return docs


def text(doc, field, lang):
    for key in (f"{field}_en_s", f"{field}_{lang}_s", f"{field}_s"):
        if doc.get(key):
            return doc[key]
    for key in (f"{field}_en_ss", f"{field}_{lang}_ss", f"{field}_ss"):
        if doc.get(key):
            return ", ".join(doc[key])
    return None


def spread(items, n):
    if len(items) <= n:
        return items
    step = len(items) / n
    return [items[int(i * step)] for i in range(n)]


def run(museum_id):
    if museum_id in HELD:
        print(f"{museum_id}: held (its image server refuses plain requests)")
        return
    site, lang = MUSEUMS[museum_id]
    cls = CurlDownloader if "_" in urllib.parse.urlsplit(site).netloc else Downloader
    d = cls(museum_id, delay=1.0, workers=1)
    d.max_side = 1200
    shown = [doc for doc in search(d, site, True) if doc.get("img_s")]
    if shown:
        chosen, on_view = shown, True
        selection = "objects the site marks 'On display' (status_en_s), with an image"
    else:
        every = [doc for doc in search(d, site, False) if doc.get("img_s")]
        chosen, on_view = spread(every, CAP), False
        selection = (f"the site gives no display status: collection objects with an image, not known to be on view "
                     f"({len(chosen)} of {len(every)}{', an even spread' if len(every) > CAP else ''})")
    print(f"{museum_id}: taking {len(chosen)}", flush=True)
    restricted = []
    for doc in chosen:
        url = f"{site}/{doc['img_s']}"
        people = doc.get("person_en_ss") or doc.get(f"person_{lang}_ss") or doc.get("author_ss") or []
        artist = "; ".join(people[:3]) or None
        date = text(doc, "date", lang)
        restricted.append({
            "id": doc.get("number_s") or f"zetcom-{doc['oid']}",
            "title": text(doc, "title", lang) or "Untitled",
            "artist": artist,
            "creatorInfo": creator_line(artist, date),
            "details": details_line(text(doc, "material_tech", lang)),
            "url": f"{site}/{lang}/collection/item/{doc['oid']}/",
            "imageURL": url,
            "onView": True if on_view else None,
            "_downloadURL": url,
        })
    d.finish([], restricted, {
        "source": f"{site} (zetcom Collections Online: the site's Solr search backend)",
        "endpoint": f"{site}/solr/published/select?q=*:*&fq=type:Object",
        "selection": selection,
        "imageLicense": "no licence given: all restricted (internal use only)",
        "terms": site,
    })


if __name__ == "__main__":
    for museum_id in sys.argv[1:] or list(MUSEUMS):
        run(museum_id)
