#!/usr/bin/env python3
"""Download a museum's images back from the private R2 bucket after prune_local.py deleted them.

  python3 tools/sources/restore_r2.py musee-cognacq-jay [...]
  python3 tools/sources/restore_r2.py --all          every museum in data/sources/.pruned.json

Fills data/sources/<id>/images/ and images-restricted/ from museums/<id>/images*/<file> in the bucket
museum-companion-sources: the keys sync_r2.py recorded in data/sources/.uploaded.json, each checked
against the SHA-256 recorded there. Files already here with the right hash are skipped, so a run that
failed part way can simply be run again. A missing folder is filled as a hidden .restoring-<folder>/
and renamed into place once complete, so images/ is never half there. Restored files get
source.json's modification time: they belong to that finished download (publish_complete.py and
prune_local.py take newer files for a download that's running again).

Once every file is back, the museum leaves .pruned.json and publish_complete.py builds it again.
Needs the S3 API key in ~/.config/museum-companion/r2.env (mode 600; see sync_r2.py).
"""

import argparse
import datetime
import hashlib
import json
import os
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed

from sync_r2 import BUCKET, CREDENTIALS_FILE, ROOT, SOURCES, STATE as UPLOADED

sys.path.insert(0, os.path.join(ROOT, "tools", "search"))
import r2  # noqa: E402

PRUNED = os.path.join(SOURCES, ".pruned.json")
FOLDERS = ("images", "images-restricted")
WORKERS = 16


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_pruned():
    if not os.path.exists(PRUNED):
        return {}
    with open(PRUNED, encoding="utf-8") as f:
        return json.load(f)


def save_pruned(pruned):
    handle, temporary = tempfile.mkstemp(prefix=".pruned-", dir=SOURCES)
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as f:
            json.dump(dict(sorted(pruned.items())), f, indent=1)
            f.write("\n")
        os.chmod(temporary, 0o644)
        os.replace(temporary, PRUNED)
    except BaseException:
        if os.path.exists(temporary):
            os.remove(temporary)
        raise


def uploaded_images():
    """{museum id: {folder: {file name: SHA-256}}} for the images sync_r2.py uploaded."""
    with open(UPLOADED, encoding="utf-8") as f:
        uploaded = json.load(f)
    images = {}
    for key, digest in uploaded.items():
        parts = key.split("/")
        if len(parts) == 4 and parts[0] == "museums" and parts[2] in FOLDERS:
            images.setdefault(parts[1], {}).setdefault(parts[2], {})[parts[3]] = digest
    return images


def restore(client, museum_id, wanted):
    """Puts back every file in `wanted` ({folder: {name: SHA-256}}); True when all are here and correct."""
    folder = os.path.join(SOURCES, museum_id)
    source_path = os.path.join(folder, "source.json")
    stamp = os.path.getmtime(source_path) if os.path.exists(source_path) else None
    places, jobs, present = {}, [], 0
    for sub, files in sorted(wanted.items()):
        target = os.path.join(folder, sub)
        place = target if os.path.isdir(target) else os.path.join(folder, ".restoring-" + sub)
        os.makedirs(place, exist_ok=True)
        places[sub] = place
        for name in os.listdir(place):
            if name.startswith(".restore-"):  # left by a run that was stopped
                os.remove(os.path.join(place, name))
        for name, digest in sorted(files.items()):
            path = os.path.join(place, name)
            if os.path.isfile(path) and sha256_file(path) == digest:
                present += 1
            else:
                jobs.append((f"museums/{museum_id}/{sub}/{name}", path, digest))

    def fetch(job):
        key, path, digest = job
        data = client.get_object(key)
        if data is None:
            raise RuntimeError("not in the bucket")
        if hashlib.sha256(data).hexdigest() != digest:
            raise RuntimeError("SHA-256 differs from .uploaded.json")
        handle, temporary = tempfile.mkstemp(prefix=".restore-", dir=os.path.dirname(path))
        try:
            with os.fdopen(handle, "wb") as f:
                f.write(data)
            os.chmod(temporary, 0o644)
            if stamp:
                os.utime(temporary, (stamp, stamp))
            os.replace(temporary, path)
        except BaseException:
            if os.path.exists(temporary):
                os.remove(temporary)
            raise
        return len(data)

    total = sum(len(files) for files in wanted.values())
    print(f"{museum_id}: {total} files, {present} already here, {len(jobs)} to download", flush=True)
    failures, size = [], 0
    with ThreadPoolExecutor(WORKERS) as pool:
        futures = {pool.submit(fetch, job): job[0] for job in jobs}
        for number, future in enumerate(as_completed(futures), 1):
            try:
                size += future.result()
            except Exception as error:
                failures.append(f"{futures[future]}: {error}")
            if number % 500 == 0:
                print(f"  {number}/{len(jobs)}", flush=True)
    if failures:
        print(f"  {len(failures)} failed (run again to retry):\n    " + "\n    ".join(failures[:20]))
        return False
    for sub, place in places.items():
        target = os.path.join(folder, sub)
        if place != target:
            os.rename(place, target)
    print(f"  restored {len(jobs)} files ({size / 1e6:.0f} MB); all {total} match their SHA-256")
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("museums", nargs="*", help="museum IDs (folders in data/sources)")
    parser.add_argument("--all", action="store_true", help="every museum in data/sources/.pruned.json")
    args = parser.parse_args()

    museums = sorted(load_pruned()) if args.all else args.museums
    if not museums:
        parser.error("name museums, or use --all")
    images = uploaded_images()
    unknown = [m for m in museums if m not in images]
    if unknown:
        sys.exit(f"no uploaded images recorded in {os.path.relpath(UPLOADED, ROOT)} for: {', '.join(unknown)}")
    try:
        client = r2.R2Client(r2.load_credentials(CREDENTIALS_FILE), BUCKET)
    except r2.R2Error as error:
        sys.exit(f"error: {error}")

    failed = []
    started = datetime.datetime.now()
    for museum_id in museums:
        if not restore(client, museum_id, images[museum_id]):
            failed.append(museum_id)
            continue
        pruned = load_pruned()
        entry = pruned.pop(museum_id, None)
        if entry is not None:
            restored = sum(len(files) for files in images[museum_id].values())
            if entry.get("files") not in (None, restored):
                print(f"  note: {entry['files']} files were pruned, {restored} are recorded as uploaded")
            save_pruned(pruned)
    seconds = (datetime.datetime.now() - started).total_seconds()
    print(f"restored {len(museums) - len(failed)} of {len(museums)} museums in {seconds:.0f} s")
    if failed:
        sys.exit(f"not complete (run again): {', '.join(failed)}")


if __name__ == "__main__":
    main()
