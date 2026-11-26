"""Shared helpers for the collection downloaders in tools/sources/.

Every downloader writes one museum's data to data/sources/<museum-id>/ in the pack-source layout
of docs/cloud-data.md ("Producing museum data"), so tools/packs/build_pack.py can pack it as is:

  museum.json      the museum, from research/museums/museums.json
  artworks.json    one record per work that has an openly licensed image, pack fields only
  images/          those images (long edge ~1,000–1,200 px; build_pack.py makes the 512 px copies)
  restricted.json  works that match but whose image isn't openly licensed; "image" points into
                   images-restricted/ when the museum's own web image was downloaded
  images-restricted/  those in-copyright images: FOR INTERNAL USE ONLY (fingerprinting, testing)
  source.json      where the data came from, its licence, when, and the counts
  cache/           raw API responses, so a rerun only fetches what's new

Rights: artworks.json and images/ hold only openly licensed images (public domain / CC0), so a pack
built from them can be published. In-copyright images are kept apart in images-restricted/ and
listed only in restricted.json: on 2026-11-14 the user chose to download them for internal use
(fingerprinting and testing) only. A pack containing them must not be published without the
museum's permission (docs/scaling-plan.md, "Rights").
"""

import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REGISTRY = os.path.join(ROOT, "research", "museums", "museums.json")
OUT_ROOT = os.path.join(ROOT, "data", "sources")
# Wikimedia's policy asks automated clients for contact details; the user chose this address (2026-11-23).
USER_AGENT = "MuseumCompanion/0.1 (personal research project; adamjgrushan@gmail.com) python-urllib"
MUSEUM_FIELDS = ("id", "name", "city", "country", "countryCode", "latitude", "longitude", "website")
PACK_FIELDS = ("id", "title", "image", "artist", "creatorInfo", "details", "url", "imageURL", "onView",
               "writeup", "writeupDutch", "galleryText", "provenance", "wikidataID", "artistWikidataID")


def museum(museum_id):
    with open(REGISTRY, encoding="utf-8") as f:
        for entry in json.load(f):
            if entry["id"] == museum_id:
                return {k: entry[k] for k in MUSEUM_FIELDS if entry.get(k) not in (None, "")}
    raise SystemExit(f"{museum_id} isn't in {os.path.relpath(REGISTRY)}")


def clean(text):
    """Plain text from an HTML-ish field, or None when empty."""
    if not text:
        return None
    text = re.sub(r"<br\s*/?>|</p>", "\n", text, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"[ \t]+", " ", text.replace("&nbsp;", " ").replace("&amp;", "&"))
    text = re.sub(r"\n\s*\n+", "\n\n", text).strip()
    return text or None


def file_name(object_number):
    """A safe, readable image file name for an object number. Characters outside ASCII are dropped,
    which could make two numbers collide ("Ж-2779" and "Б-2779" both give "-2779"), so those
    names get a short hash of the original."""
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", object_number).strip("._") or "object"
    if not object_number.isascii():
        name += "-" + hashlib.sha1(object_number.encode()).hexdigest()[:8]
    return name


class Downloader:
    """One museum's download: cached HTTP, polite pacing, image downloads, and the output files."""

    def __init__(self, museum_id, delay=0.15, workers=4):
        self.museum = museum(museum_id)
        self.dir = os.path.join(OUT_ROOT, museum_id)
        self.cache = os.path.join(self.dir, "cache")
        self.images = os.path.join(self.dir, "images")
        os.makedirs(self.cache, exist_ok=True)
        os.makedirs(self.images, exist_ok=True)
        self.delay, self.workers = delay, workers
        self.image_headers = {}  # extra headers a museum's image server asks for
        self.max_side = None  # shrink downloaded JPEGs to this many pixels on the long edge (sips)
        self._lock, self._last = threading.Lock(), 0.0

    def _pace(self):
        with self._lock:
            wait = self._last + self.delay - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()

    def get(self, url, headers=None, retries=6):
        # Some museums' image paths have spaces or non-ASCII characters: percent-encode them
        # (characters that are already escaped stay as they are).
        url = urllib.parse.quote(url, safe=":/?#[]@!$&'()*+,;=%~")
        last = None
        for attempt in range(retries):
            self._pace()
            wait = 2.0 * (attempt + 1)
            try:
                request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **(headers or {})})
                with urllib.request.urlopen(request, timeout=60) as response:
                    return response.read()
            except urllib.error.HTTPError as error:
                if error.code in (403, 404, 410):
                    raise
                last = error
                if error.code in (429, 503):  # told to slow down: wait as long as asked, or a while
                    retry_after = error.headers.get("Retry-After", "")
                    wait = float(retry_after) if retry_after.isdigit() else 30.0 * (attempt + 1)
                    with self._lock:  # hold every worker back, not just this one
                        self._last = time.monotonic() + wait
            except Exception as error:  # network hiccups: back off and retry
                last = error
            time.sleep(wait)
        raise RuntimeError(f"{url}: {last}")

    def json(self, url, cache_name=None, headers=None):
        """A JSON response, cached on disk under cache_name when given."""
        path = os.path.join(self.cache, cache_name) if cache_name else None
        if path and os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        body = self.get(url, headers={"Accept": "application/json", **(headers or {})})
        data = json.loads(body)
        if path:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
        return data

    def image(self, url, object_number, folder="images"):
        """Download one image; returns its path relative to the museum folder, or None."""
        os.makedirs(os.path.join(self.dir, folder), exist_ok=True)
        relative = os.path.join(folder, file_name(object_number) + ".jpg")
        path = os.path.join(self.dir, relative)
        if os.path.exists(path) and os.path.getsize(path) > 0:
            return relative
        for attempt in range(3):
            try:
                data = self.get(url, headers=self.image_headers)
            except Exception as error:
                print(f"  image failed for {object_number}: {error}", file=sys.stderr)
                return None
            if not re.match(rb"\s*(<!doctype|<html)", data[:200], re.I):
                break
            # A web page instead of the image: usually the server's bot protection. Back off, and
            # give up on the whole download if it keeps happening rather than keep knocking.
            with self._lock:
                self._blocked = getattr(self, "_blocked", 0) + 1
                blocked = self._blocked
            if blocked > 20:
                raise SystemExit(f"{self.museum['id']}: the image server keeps answering with a web page "
                                 f"(bot protection?); stopped. Rerun later to resume.")
            print(f"  got a web page instead of the image for {object_number}; waiting", file=sys.stderr)
            with self._lock:
                self._last = time.monotonic() + 120
            time.sleep(120)
        else:
            return None
        if len(data) < 1000:
            print(f"  not an image for {object_number} ({url})", file=sys.stderr)
            return None
        if data[:3] != b"\xff\xd8\xff":
            # PNG, GIF, TIFF or WebP (common on Wikimedia Commons): convert to JPEG with sips (macOS).
            if not (data[:8] == b"\x89PNG\r\n\x1a\n" or data[:4] in (b"GIF8", b"II*\x00", b"MM\x00*")
                    or (data[:4] == b"RIFF" and data[8:12] == b"WEBP")):
                print(f"  not an image for {object_number} ({url})", file=sys.stderr)
                return None
            with open(path + ".src", "wb") as f:
                f.write(data)
            result = subprocess.run(["sips", "-s", "format", "jpeg", path + ".src", "--out", path + ".part"],
                                    capture_output=True)
            os.remove(path + ".src")
            if result.returncode != 0 or not os.path.exists(path + ".part"):
                print(f"  couldn't convert the image for {object_number}", file=sys.stderr)
                return None
            os.replace(path + ".part", path)
            return relative
        with open(path + ".part", "wb") as f:
            f.write(data)
        if self.max_side:  # a source that only serves full-size originals: shrink to save space
            subprocess.run(["sips", "-Z", str(self.max_side), path + ".part"], capture_output=True)
        os.replace(path + ".part", path)
        return relative

    def finish(self, works, restricted, source):
        """works: [(image URL, pack record)] with openly licensed images; restricted: records of
        in-copyright works, where "_downloadURL" (if set) is the museum's web image to keep for
        internal use. Downloads the images, then writes the output files."""
        print(f"{self.museum['id']}: {len(works)} works with open images, {len(restricted)} without")
        restricted = self._restricted_images(restricted)
        seen, unique = set(), []
        for url, record in works:
            if record["id"] not in seen:
                seen.add(record["id"])
                unique.append((url, record))

        def fetch(item):
            url, record = item
            path = self.image(url, record["id"])
            return {**record, "image": path} if path else None

        done = []
        with ThreadPoolExecutor(self.workers) as pool:
            for number, record in enumerate(pool.map(fetch, unique), 1):
                if record:
                    done.append(record)
                if number % 200 == 0:
                    print(f"  images {number}/{len(unique)}")
        artworks = [{k: r[k] for k in PACK_FIELDS if r.get(k) not in (None, "", [])} for r in done]
        self._write("museum.json", self.museum)
        self._write("artworks.json", artworks)
        self._write("restricted.json", restricted)
        restricted_images = sum(1 for r in restricted if r.get("image"))
        self._write("source.json", {**source, "museumID": self.museum["id"],
                                    "downloadedAt": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                                    "artworkCount": len(artworks), "restrictedCount": len(restricted),
                                    "restrictedImageCount": restricted_images,
                                    "restrictedImageUse": "internal only (fingerprinting, testing); not for publication without permission",
                                    "imageFailures": len(unique) - len(artworks)})
        print(f"{self.museum['id']}: wrote {len(artworks)} artworks and {restricted_images} internal-use images "
              f"to {os.path.relpath(self.dir, ROOT)}")

    def _restricted_images(self, restricted):
        """Download the in-copyright images into images-restricted/ (internal use only)."""
        def fetch(record):
            url = record.pop("_downloadURL", None)
            if url:
                path = self.image(url, record["id"], folder="images-restricted")
                if path:
                    record["image"] = path
            return record
        seen, unique = set(), []
        for record in restricted:  # some sources list a work twice: keep the first
            if record["id"] not in seen:
                seen.add(record["id"])
                unique.append(record)
        restricted = unique
        wanted = sum(1 for r in restricted if r.get("_downloadURL"))
        if wanted:
            print(f"  {wanted} internal-use images (in copyright)")
        with ThreadPoolExecutor(self.workers) as pool:
            return list(pool.map(fetch, restricted))

    def _write(self, name, data):
        path = os.path.join(self.dir, name)
        with open(path + ".part", "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
            f.write("\n")
        os.replace(path + ".part", path)


def creator_line(artist, date):
    return ", ".join(part for part in (artist, date) if part) or None


def details_line(*parts):
    return "; ".join(p.strip() for p in parts if p and p.strip()) or None


def query_url(base, params):
    return base + "?" + urllib.parse.urlencode(params, safe="[]:,*")
