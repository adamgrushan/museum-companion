#!/usr/bin/env python3
"""Pack and publish every finished download that's new or changed since it was last published.

  python3 tools/sources/publish_complete.py --dry-run
  python3 tools/sources/publish_complete.py

For each data/sources/<museum-id>/ with a source.json (the download finished):
  1. make_pack_source.py: open works plus in-copyright works with images
  2. tools/packs/build_pack.py: the pack, into build/cloud and the catalog
Then tools/packs/publish_r2.py (packs first, the catalog last) and sync_r2.py (the raw data to the
private bucket). What was published is remembered in data/sources/.published.json (each museum's
source.json downloadedAt), so unchanged museums aren't rebuilt.

Museums with fewer than --min works that have an image are skipped (default 10).

On 2026-11-14 the user chose to publish complete museums, in-copyright images included, while the
app is unreleased: check rights before it ships (tools/sources/STATUS.md).
"""

import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SOURCES = os.path.join(ROOT, "data", "sources")
STATE = os.path.join(SOURCES, ".published.json")
PRUNED = os.path.join(SOURCES, ".pruned.json")  # museums whose images prune_local.py deleted (they're in R2)


def imaged(folder):
    count = 0
    for name in ("artworks.json", "restricted.json"):
        path = os.path.join(folder, name)
        if os.path.exists(path):
            count += sum(1 for r in json.load(open(path, encoding="utf-8")) if r.get("image"))
    return count


def in_progress(folder, source_path):
    """True when files changed after source.json was written: a download that's running again (or
    was stopped) after an earlier finish, whose source.json is stale."""
    finished = os.path.getmtime(source_path) + 600  # some downloaders resize images right after
    for sub in ("cache", "images", "images-restricted"):
        for base, _, files in os.walk(os.path.join(folder, sub)):
            for name in files:
                if os.path.getmtime(os.path.join(base, name)) > finished:
                    return True
    return False


def pruned_away(folder, entry):
    """True when prune_local.py deleted the museum's images (entry: its record in .pruned.json, or None
    when that file can't be read) and restore_r2.py hasn't put them back."""
    if not isinstance(entry, dict):  # unknown: a museum without any image folder may have been pruned
        return not any(os.path.isdir(os.path.join(folder, sub)) for sub in ("images", "images-restricted"))
    return any(not os.path.isdir(os.path.join(folder, sub)) for sub in entry.get("folders") or ["images"])


def run(command):
    print("  $ " + " ".join(command), flush=True)
    result = subprocess.run(command, cwd=ROOT)
    if result.returncode != 0:
        raise SystemExit(f"failed: {' '.join(command)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--min", type=int, default=10)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    state = json.load(open(STATE)) if os.path.exists(STATE) else {}
    try:
        pruned = json.load(open(PRUNED)) if os.path.exists(PRUNED) else {}
    except (OSError, ValueError) as error:
        pruned = None
        print(f"can't read {PRUNED} ({error}): museums without image folders are skipped", file=sys.stderr)
    if not isinstance(pruned, dict):
        pruned = None
    todo, skipped = [], []
    for museum_id in sorted(os.listdir(SOURCES)):
        folder = os.path.join(SOURCES, museum_id)
        source_path = os.path.join(folder, "source.json")
        if not os.path.exists(source_path):
            continue
        source = json.load(open(source_path))
        stamp = source["downloadedAt"]
        if state.get(museum_id) == stamp:
            continue
        if (pruned is None or museum_id in pruned) and pruned_away(folder, (pruned or {}).get(museum_id)):
            skipped.append((museum_id, stamp, f"images pruned to R2: run restore_r2.py {museum_id} first"))
            continue
        if in_progress(folder, source_path):
            skipped.append((museum_id, stamp, "downloading again"))
            continue
        failures = source.get("imageFailures") or 0
        if failures > max(10, 0.1 * (source.get("artworkCount", 0) + failures)):
            # most likely the image server blocked the run part way: rerun the download first
            skipped.append((museum_id, stamp, f"{failures} image downloads failed"))
            continue
        count = imaged(folder)
        (todo if count >= args.min else skipped).append((museum_id, stamp, count))
    print(f"{len(todo)} museums to publish: " + ", ".join(f"{m} ({n})" for m, _, n in todo))
    if skipped:
        print("skipped: " + ", ".join(f"{m} ({n if isinstance(n, str) else f'{n} works with images'})"
                                      for m, _, n in skipped))
    if args.dry_run or not todo:
        return
    built = []
    for museum_id, stamp, _ in todo:
        try:
            run([sys.executable, os.path.join(HERE, "make_pack_source.py"), museum_id])
            run([sys.executable, os.path.join(ROOT, "tools", "packs", "build_pack.py"),
                 os.path.join(ROOT, "build", "pack-sources", museum_id)])
            built.append((museum_id, stamp))
        except SystemExit as error:
            print(f"  {museum_id}: {error}", file=sys.stderr)
    if not built:
        raise SystemExit("nothing built")
    run([sys.executable, os.path.join(ROOT, "tools", "packs", "publish_r2.py")])
    for museum_id, stamp in built:
        state[museum_id] = stamp
    with open(STATE, "w") as f:
        json.dump(dict(sorted(state.items())), f, indent=0)
    run([sys.executable, os.path.join(HERE, "sync_r2.py")] + [m for m, _ in built])
    print(f"published {len(built)} museums")


if __name__ == "__main__":
    main()
