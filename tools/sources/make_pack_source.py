#!/usr/bin/env python3
"""Make a pack source that also includes a museum's in-copyright works.

  python3 tools/sources/make_pack_source.py solomon-r-guggenheim-museum
  python3 tools/packs/build_pack.py build/pack-sources/solomon-r-guggenheim-museum

data/sources/<museum-id>/artworks.json holds only openly licensed works, so build_pack.py on that
folder makes a pack that can be published anywhere. This writes build/pack-sources/<museum-id>/
with those works plus every work in restricted.json that has an image (images-restricted/), so the
pack covers everything downloaded. Images are hard links, so nothing is copied.

On 2026-11-14 the user chose to publish such packs to the public bucket while the app is
unreleased. Packs made this way contain in-copyright images: check rights before the app ships.

Usage: python3 tools/sources/make_pack_source.py <museum-id> [...]
"""

import json
import os
import shutil
import sys

from common import OUT_ROOT, PACK_FIELDS, ROOT

PACK_SOURCES = os.path.join(ROOT, "build", "pack-sources")


def make(museum_id):
    source = os.path.join(OUT_ROOT, museum_id)
    with open(os.path.join(source, "museum.json"), encoding="utf-8") as f:
        museum = json.load(f)
    with open(os.path.join(source, "artworks.json"), encoding="utf-8") as f:
        works = json.load(f)
    restricted_path = os.path.join(source, "restricted.json")
    restricted = []
    if os.path.exists(restricted_path):
        with open(restricted_path, encoding="utf-8") as f:
            restricted = [r for r in json.load(f) if r.get("image") and r.get("title")]
    out = os.path.join(PACK_SOURCES, museum_id)
    if os.path.exists(out):
        shutil.rmtree(out)
    os.makedirs(out)
    # macOS file names ignore case, so "Inv. 287" and "inv. 287" share one image file, holding whichever
    # work's image downloaded first. Neither record can be trusted with it: leave both out.
    owners = {}
    for record in works + restricted:
        owners.setdefault(record["image"].lower(), set()).add(record["id"])
    clashing = {path for path, ids in owners.items() if len(ids) > 1}
    records, seen, used = [], set(), set()
    for record in works + restricted:
        if record["image"].lower() in clashing:
            continue
        if record["id"] in seen or record["image"] in used:
            continue  # a work listed twice
        seen.add(record["id"])
        used.add(record["image"])
        src = os.path.join(source, record["image"])
        if not os.path.isfile(src) or os.path.getsize(src) < 5000:
            continue  # missing, or too small to be a photo of the work (Commons once sent a 960×1 strip)
        dst = os.path.join(out, record["image"])
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        os.link(src, dst)
        records.append({k: record[k] for k in PACK_FIELDS if record.get(k) not in (None, "", [])})
    with open(os.path.join(out, "museum.json"), "w", encoding="utf-8") as f:
        json.dump(museum, f, ensure_ascii=False, indent=1)
    with open(os.path.join(out, "artworks.json"), "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=1)
    restricted_ids = {r["id"] for r in restricted}
    in_copyright = sum(1 for r in records if r["id"] in restricted_ids)
    print(f"{museum_id}: {len(records)} works ({len(records) - in_copyright} open, {in_copyright} in copyright) "
          f"→ {os.path.relpath(out, ROOT)}"
          + (f"; left out {sum(len(owners[p]) for p in clashing)} works whose image files clash" if clashing else ""))


if __name__ == "__main__":
    for museum_id in sys.argv[1:]:
        make(museum_id)
