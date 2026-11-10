#!/usr/bin/env python3
"""Download public-domain artwork thumbnails to use as "other museums' art" in scale tests.

None of these works are in our catalogs. They stand in for the rest of a 1M-work global index,
so research/identification/bench_scale.py can measure how false matches grow with index size.

Source: the National Gallery of Art (Washington) open-data repo (CC0), via the NGA's IIIF server.
(The Art Institute of Chicago's image server answers scripts with a bot challenge, and the
Cleveland Museum of Art's and the Met's took 5-8 s per image, so the NGA is the only source.)

The list of images is published_images.csv. Only its first part is used (fetch it with
`curl -r 0-23999999`): its rows are in random uuid order, so that's a random sample, and the
whole file plus the NGA's object list is ~175 MB. Its `assistivetext` column describes each
image ("The image shows a painting of..."), which is used to tell paintings and sculpture from
works on paper. The NGA's open-access set is mostly prints, drawings and photographs, while a
museum's galleries are mostly paintings and objects, so those are downloaded first.

Output: data/distractors/candidates.json, data/distractors/nga/images/<id>.jpg.
Resumable: images already on disk are skipped.

Usage: python3 tools/fetch_distractors.py [--count 30000] [--size 224] [--workers 8]
"""

import argparse
import csv
import json
import os
import random
import re
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

USER_AGENT = "MuseumCompanionPrototype/0.1 (personal research prototype)"

KINDS = [  # first match in the image description wins
    ("painting", r"\bpainting|\bportrait painting|\bpainted\b"),
    ("sculpture", r"\bsculpture|\bstatue|\bstatuette|\bbust\b|\brelief\b|\bfigurine|\bbronze\b"),
    ("object", r"\bvase|\bvessel|\bjug\b|\bbowl\b|\bplate\b|\bchair\b|\btable\b|\bcabinet|\btextile|\btapestry|\bcoin\b|\bmedal\b"),
    ("photograph", r"\bphotograph"),
    ("print or drawing", r"\bdrawing|\bsketch|\bprint\b|\betching|\bengraving|\blithograph|\bwatercolor|\bwoodcut"),
]
GALLERY_KINDS = ("painting", "sculpture", "object")


def kind_of(text):
    first = text.split(".")[0].lower()
    for kind, pattern in KINDS:
        if re.search(pattern, first):
            return kind
    return "other"


def http_get(url, timeout=60):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


COLUMNS = ["uuid", "iiifurl", "iiifthumburl", "viewtype", "sequence", "width", "height", "maxpixels",
           "openaccess", "created", "modified", "depictstmsobjectid", "assistivetext"]
UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")


def candidates(path, count, size, rng):
    # Parsed line by line: the file may be byte ranges glued together, cut mid-row at each seam.
    # Rows broken at a seam, or with a line break inside the description, are skipped.
    seen, rows = set(), []
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            try:
                fields = next(csv.reader([line]))
            except (csv.Error, StopIteration):
                continue
            if len(fields) != len(COLUMNS) or not UUID.match(fields[0]):
                continue
            r = dict(zip(COLUMNS, fields))
            obj = r["depictstmsobjectid"]
            if r["viewtype"] == "primary" and r["openaccess"] == "1" and obj.isdigit() and obj not in seen:
                seen.add(obj)
                rows.append(r)
    items = [{"id": f"nga-{r['depictstmsobjectid']}", "url": f"{r['iiifurl']}/full/!{size},{size}/0/default.jpg",
              "kind": kind_of(r["assistivetext"] or ""), "title": (r["assistivetext"] or "")[:160]} for r in rows]
    rng.shuffle(items)
    items.sort(key=lambda d: d["kind"] not in GALLERY_KINDS)  # stable: gallery kinds first, each shuffled
    chosen = items[:count]
    mix = {}
    for d in chosen:
        mix[d["kind"]] = mix.get(d["kind"], 0) + 1
    print(f"NGA: {len(items)} open-access objects in the sample; chose {len(chosen)}: {mix}", flush=True)
    return chosen


def fetch(item, image_dir):
    path = os.path.join(image_dir, item["id"] + ".jpg")
    if os.path.exists(path) and os.path.getsize(path) > 1000:
        return True
    for attempt in range(3):
        try:
            blob = http_get(item["url"])
            if len(blob) < 1000 or blob[:2] != b"\xff\xd8":
                raise ValueError("not a JPEG")
            with open(path, "wb") as f:
                f.write(blob)
            return True
        except Exception:
            time.sleep(2 * (attempt + 1))
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/distractors")
    ap.add_argument("--count", type=int, default=30000)
    ap.add_argument("--size", type=int, default=224)
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()

    image_dir = os.path.join(args.out, "nga", "images")
    os.makedirs(image_dir, exist_ok=True)
    items = candidates(os.path.join(args.out, "nga", "published_images_head.csv"), args.count, args.size, random.Random(7))
    json.dump([{k: v for k, v in d.items() if k != "url"} for d in items], open(os.path.join(args.out, "candidates.json"), "w"))

    done, failed, start = 0, 0, time.time()
    with ThreadPoolExecutor(args.workers) as pool:
        # Submit in order so the gallery kinds arrive first.
        for fut in as_completed([pool.submit(fetch, it, image_dir) for it in items]):
            done += 1
            failed += not fut.result()
            if done % 500 == 0:
                print(f"  {done}/{len(items)} ({failed} failed, {done / (time.time() - start):.1f}/s)", flush=True)
    print(f"done: {done - failed} images, {failed} failed, {time.time() - start:.0f} s", flush=True)
    sys.exit(0 if done > failed else 1)


if __name__ == "__main__":
    main()
