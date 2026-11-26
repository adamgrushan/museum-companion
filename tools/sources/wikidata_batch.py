#!/usr/bin/env python3
"""Run wikidata.py over many museums: the Wikidata/Commons baseline for museums without a
dedicated downloader yet.

  python3 tools/sources/wikidata_batch.py                  every museum with a collection online, by rank
  python3 tools/sources/wikidata_batch.py --skip louvre-museum tate-modern

Skips museums that already have a download (data/sources/<id>/source.json) or a skip mark, and
museums with fewer than --min works on Wikidata (marked in data/sources/.wikidata-skipped.json so
they aren't queried again). One SPARQL query per museum, spaced out; on a rate limit it waits and
retries. Images come from Commons at about 2 a second, sent with a contact User-Agent as Wikimedia asks
(an anonymous run was throttled even at 1 a second).

A dedicated downloader run later for the same museum replaces this baseline (delete the museum's
folder first so stale baseline images don't linger).

Two runs can share the list, one from each end (--reverse): each claims a museum in
data/sources/.claims/ before starting it, so they never download the same one.
"""

import argparse
import json
import os
import sys
import time

import wikidata
from common import OUT_ROOT, REGISTRY

SKIPPED = os.path.join(OUT_ROOT, ".wikidata-skipped.json")
# Museum IDs a dedicated downloader has claimed (a JSON list). Add to it before starting one.
DEDICATED = os.path.join(OUT_ROOT, ".dedicated.json")
CLAIMS = os.path.join(OUT_ROOT, ".claims")


def claim(museum_id):
    """True if this run may download the museum: no other live run has claimed it."""
    os.makedirs(CLAIMS, exist_ok=True)
    path = os.path.join(CLAIMS, museum_id)
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        try:
            pid = int(open(path).read().strip() or 0)
            if pid > 0:
                os.kill(pid, 0)
                return False  # another run is on it
            raise ProcessLookupError
        except PermissionError:
            return False  # alive, owned by someone else
        except (ValueError, ProcessLookupError):
            fd = os.open(path, os.O_WRONLY | os.O_TRUNC)  # left by a run that's gone: take it over
    os.write(fd, str(os.getpid()).encode())
    os.close(fd)
    return True


def mark_skipped(museum_id, found):
    """Add to the skip list, re-reading it first: another run may have added to it."""
    skipped = json.load(open(SKIPPED)) if os.path.exists(SKIPPED) else {}
    skipped[museum_id] = found
    with open(SKIPPED + ".part", "w") as f:
        json.dump(skipped, f, indent=0)
    os.replace(SKIPPED + ".part", SKIPPED)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--min", type=int, default=20, help="fewest works worth a pack (default 20)")
    parser.add_argument("--skip", nargs="*", default=[], help="museum IDs another downloader is handling")
    parser.add_argument("--limit", type=int, default=3000)
    parser.add_argument("--delay", type=float, default=0.5, help="seconds between image requests (default 0.5)")
    parser.add_argument("--reverse", action="store_true", help="work up from the end of the list")
    args = parser.parse_args()

    with open(REGISTRY, encoding="utf-8") as f:
        museums = [m for m in json.load(f) if m["collectionOnline"]]
    skipped = json.load(open(SKIPPED)) if os.path.exists(SKIPPED) else {}
    todo = [m for m in museums if m["id"] not in args.skip and m["id"] not in skipped
            and not os.path.exists(os.path.join(OUT_ROOT, m["id"], "source.json"))]
    if args.reverse:
        todo.reverse()
    print(f"{len(todo)} museums to try", flush=True)
    for number, museum in enumerate(todo, 1):
        # Re-read before each museum: a dedicated downloader may have claimed it since the start.
        dedicated = json.load(open(DEDICATED)) if os.path.exists(DEDICATED) else []
        if museum["id"] in dedicated or os.path.exists(os.path.join(OUT_ROOT, museum["id"], "source.json")):
            print(f"[{number}/{len(todo)}] {museum['id']}: handled by a dedicated downloader", flush=True)
            continue
        skipped = json.load(open(SKIPPED)) if os.path.exists(SKIPPED) else {}
        if museum["id"] in skipped or not claim(museum["id"]):
            print(f"[{number}/{len(todo)}] {museum['id']}: done or taken by the other run", flush=True)
            continue
        found = None
        for attempt in range(4):
            try:
                found = wikidata.run(museum["id"], sculpture=True, limit=args.limit, delay=args.delay, workers=4,
                                     minimum=args.min)
                break
            except Exception as error:  # usually Wikidata's rate limit: wait it out
                print(f"  {museum['id']}: {error!s:.120} – waiting", file=sys.stderr, flush=True)
                time.sleep(75)
        if found is not None and found < args.min:
            mark_skipped(museum["id"], found)
            folder = os.path.join(OUT_ROOT, museum["id"])
            if not os.listdir(os.path.join(folder, "images")):  # nothing downloaded: no folder
                import shutil
                shutil.rmtree(folder)
        print(f"[{number}/{len(todo)}] {museum['id']}: {found} works", flush=True)
        time.sleep(5)  # space out the SPARQL queries


if __name__ == "__main__":
    main()
