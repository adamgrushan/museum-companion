#!/usr/bin/env python3
"""Free disk space: delete downloaded images that are safely in the private R2 bucket.

  python3 tools/sources/prune_local.py                     dry run: what would go, and why the rest stays
  python3 tools/sources/prune_local.py --delete
  python3 tools/sources/prune_local.py --delete <museum-id> ...    only these museums
  python3 tools/sources/prune_local.py --exclude <museum-id> ...   keep these too

Deletes data/sources/<id>/images/ and images-restricted/ (nothing else) of each museum that is:
- idle: not in EXCLUDE below or --exclude, no downloader running or queued for it (python3 -u
  <script>.py <museum-id> ..., and jobs listed by a running queue.sh; a run without museum IDs counts
  for every museum its script names), and nothing in cache/ or images*/ changed more than 10 minutes
  after source.json (as publish_complete.py checks)
- published from this download: .published.json holds source.json's downloadedAt
- uploaded: every file in images*/ is in .uploaded.json with the SHA-256 it has here (sync_r2.py),
  and HEAD in the bucket museum-companion-sources gives 3 random ones the same size as here
A museum that fails a check is kept whole, with the reason printed.

Each pruned museum is recorded in data/sources/.pruned.json (time, files, bytes, folders), and
publish_complete.py won't build it until `python3 tools/sources/restore_r2.py <id>` puts them back.
make_pack_source.py hard-links images into build/pack-sources/<id>/, so a file's space only comes
back when it has no other link: the summary says how much that is.
"""

import argparse
import ast
import datetime
import hashlib
import json
import os
import random
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

from restore_r2 import FOLDERS, load_pruned, r2, save_pruned, sha256_file, uploaded_images
from sync_r2 import BUCKET, CREDENTIALS_FILE, ROOT, SOURCES

HERE = os.path.dirname(os.path.abspath(__file__))
PUBLISHED = os.path.join(SOURCES, ".published.json")
SPOT_CHECKS = 3
HASH_WORKERS = 8

# Downloads running or queued on 2026-11-26 (the process checks below find later ones).
EXCLUDE = {
    # wikidata.py --sculpture --all queue
    "royal-museum-of-fine-arts-antwerp", "kunsthistorisches-museum", "hermitage-museum", "national-gallery",
    "museo-del-prado", "smithsonian-american-art-museum", "national-museum-in-warsaw", "nationalmuseum",
    "louvre-museum", "victoria-and-albert-museum", "m", "national-museum-of-modern-and-contemporary-art-south-korea",
    "petit-palais", "musee-d-art-moderne-de-paris", "musee-bourdelle", "museu-picasso", "altes-museum",
    "museum-of-asian-art", "chester-beatty-library", "international-center-of-photography",
    "museum-of-art-and-crafts-hamburg",
    "national-museum-of-modern-art-kyoto", "museum-of-contemporary-art-tokyo", "tokyo-photographic-art-museum",
    "fukuoka-art-museum", "national-museum-of-art-osaka", "m-k-ciurlionis-national-art-museum", "moritzburg",
    "designmuseum-denmark", "musee-gustave-moreau",
    "reykjavik-art-museum", "museum-fur-moderne-kunst", "museum-rietberg", "zentrum-paul-klee",
    "yokohama-museum-of-art", "akron-art-museum", "new-taipei-city-yingge-ceramics-museum", "taipei-fine-arts-museum",
    "mamco", "museum-of-decorative-arts-in-prague", "museum-van-bommel-van-dam", "museum-of-art-fort-lauderdale",
    "john-p-schaefer-center-for-creative-photography", "georgia-o-keeffe-museum", "gardiner-museum",
    "museum-der-moderne-salzburg",  # emuseum_html.py
}
# Every museum these scripts handle stays: a queued run without arguments rewrites them all.
EXCLUDE_SCRIPTS = ("jmapps.py",)


# MARK: Which museums are busy

def script_museums(script, known):
    """The museum IDs a downloader script names: its MUSEUMS table when it has one, else every known
    museum ID that appears in its source as a string."""
    path = os.path.join(HERE, script)
    if not os.path.exists(path):
        return set()
    with open(path, encoding="utf-8") as f:
        text = f.read()
    for node in ast.parse(text).body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "MUSEUMS" for t in node.targets):
            try:
                return set(ast.literal_eval(node.value))
            except ValueError:
                break
    return {m for m in known if re.search(r"[\"']" + re.escape(m) + r"[\"']", text)}


def jobs():
    """[(script, arguments)] for downloaders running now and jobs on a running queue.sh's list."""
    found = []
    result = subprocess.run(["pgrep", "-fl", "--", r"-u [a-z_]+\.py"], capture_output=True, text=True)
    for line in result.stdout.splitlines():
        words = line.split()
        if "-u" in words:
            at = words.index("-u")
            found.append((words[at + 1], words[at + 2:]))
    result = subprocess.run(["pgrep", "-fl", r"queue[.]sh"], capture_output=True, text=True)
    for line in result.stdout.splitlines():
        job = None  # queue.sh <pid to wait for> "<script> <arguments>" ...: the words after the pid
        for word in line.split()[1:]:
            if re.fullmatch(r"[a-z_0-9]+\.py", word):
                job = (word, [])
                found.append(job)
            elif job:
                job[1].append(word)
    return found


def busy_museums(known):
    """Museum IDs a running or queued download may write to. Exits when it can't tell for a job."""
    busy, unclear = set(), []
    for script, arguments in jobs():
        named = {word for word in arguments if word in known}
        if named:
            busy |= named
            continue
        handled = script_museums(os.path.basename(script), known)
        if not handled and not any(re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)+", word) for word in arguments):
            unclear.append(" ".join([script] + arguments))
        busy |= handled
    if unclear:
        sys.exit("can't tell which museums these downloads write to, so nothing was pruned: "
                 + "; ".join(sorted(set(unclear))) + " (wait for them, or pass their museums with --exclude "
                 "and add the script to EXCLUDE_SCRIPTS)")
    return busy


def changed_after_download(folder, source_path):
    """True when a file in cache/ or images*/ is newer than source.json + 10 minutes (as publish_complete.py)."""
    finished = os.path.getmtime(source_path) + 600  # some downloaders resize images right after
    for sub in ("cache",) + FOLDERS:
        for base, _, files in os.walk(os.path.join(folder, sub)):
            for name in files:
                if os.path.getmtime(os.path.join(base, name)) > finished:
                    return True
    return False


# MARK: Checks

def check(museum_id, recorded, client):
    """(files, bytes, bytes freed on disk, folders) when the museum's images can go, else a reason (str)."""
    folder = os.path.join(SOURCES, museum_id)
    files, inodes = [], {}
    for sub in FOLDERS:
        directory = os.path.join(folder, sub)
        if not os.path.isdir(directory):
            continue
        for entry in os.scandir(directory):
            if not entry.is_file(follow_symlinks=False):
                return f"{sub}/{entry.name} isn't a plain file"
            info = entry.stat(follow_symlinks=False)
            files.append((sub, entry.name, entry.path, info.st_size))
            node = inodes.setdefault((info.st_dev, info.st_ino), [info.st_nlink, info.st_size, 0])
            node[2] += 1
    if not files:
        return "no images here"
    missing = [f"{sub}/{name}" for sub, name, _, _ in files if name not in recorded.get(sub, {})]
    if missing:
        return f"{len(missing)} of {len(files)} files not in .uploaded.json (e.g. {missing[0]})"
    with ThreadPoolExecutor(HASH_WORKERS) as pool:
        digests = list(pool.map(lambda file: sha256_file(file[2]), files))
    differ = [f"{sub}/{name}" for (sub, name, _, _), digest in zip(files, digests) if digest != recorded[sub][name]]
    if differ:
        return f"{len(differ)} of {len(files)} files differ from what was uploaded (e.g. {differ[0]})"
    for sub, name, _, size in random.sample(files, min(SPOT_CHECKS, len(files))):
        key = f"museums/{museum_id}/{sub}/{name}"
        try:
            head = client.head_object(key)
        except r2.R2Error as error:
            return f"HEAD {key} failed: {error}"
        if head is None:
            return f"{key} isn't in the bucket"
        if int(head.get("content-length", -1)) != size:
            return f"{key} is {head.get('content-length')} bytes in the bucket, {size} here"
    freed = sum(size for links, size, here in inodes.values() if here >= links)
    folders = sorted({sub for sub, _, _, _ in files})
    return len(files), sum(size for _, _, _, size in files), freed, folders


def delete(museum_id, folders):
    """Each folder is renamed away first, so it's either whole or gone, then removed."""
    folder = os.path.join(SOURCES, museum_id)
    for sub in folders:
        doomed = os.path.join(folder, ".pruning-" + sub)
        if os.path.exists(doomed):  # left by a run that was stopped
            shutil.rmtree(doomed)
        os.rename(os.path.join(folder, sub), doomed)
        shutil.rmtree(doomed)


# MARK: Main

def gb(size):
    return f"{size / 1e9:.1f} GB"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("museums", nargs="*", help="only these museum IDs (default: every museum)")
    parser.add_argument("--delete", action="store_true", help="delete (default: a dry run)")
    parser.add_argument("--exclude", nargs="+", default=[], metavar="MUSEUM", help="museum IDs to keep as well")
    args = parser.parse_args()

    known = {m for m in os.listdir(SOURCES) if os.path.isdir(os.path.join(SOURCES, m)) and not m.startswith(".")}
    museums = args.museums or sorted(known)
    unknown = [m for m in museums if m not in known]
    if unknown:
        sys.exit(f"not in data/sources: {', '.join(unknown)}")
    excluded = EXCLUDE | set(args.exclude)
    for script in EXCLUDE_SCRIPTS:
        excluded |= script_museums(script, known)
    busy = busy_museums(known)
    with open(PUBLISHED, encoding="utf-8") as f:
        published = json.load(f)
    pruned = load_pruned()
    recorded = uploaded_images()
    try:
        client = r2.R2Client(r2.load_credentials(CREDENTIALS_FILE), BUCKET, timeout=60, attempts=3)
    except r2.R2Error as error:
        sys.exit(f"error: {error}")

    done, kept, already = [], {}, 0  # kept: {reason: [museum IDs]}

    def keep(museum_id, reason, detail=None):
        kept.setdefault(reason, []).append(museum_id)
        if detail:
            print(f"keep {museum_id}: {detail}", flush=True)

    for museum_id in museums:
        folder = os.path.join(SOURCES, museum_id)
        source_path = os.path.join(folder, "source.json")
        if not any(os.path.isdir(d) and os.listdir(d) for d in (os.path.join(folder, sub) for sub in FOLDERS)):
            already += museum_id in pruned
            continue  # no images here: nothing to free
        if museum_id in excluded:
            keep(museum_id, "excluded (download running or queued)")
            continue
        if museum_id in busy:
            keep(museum_id, "a downloader is running or queued for it")
            continue
        if not os.path.exists(source_path):
            keep(museum_id, "download not finished (no source.json)")
            continue
        with open(source_path, encoding="utf-8") as f:
            stamp = json.load(f).get("downloadedAt")
        if museum_id not in published:
            keep(museum_id, "not published")
            continue
        if published[museum_id] != stamp:
            keep(museum_id, "a newer download isn't published yet",
                 f"published {published[museum_id]}, downloaded {stamp}")
            continue
        if changed_after_download(folder, source_path):
            keep(museum_id, "files changed after source.json (downloading again?)")
            continue
        result = check(museum_id, recorded.get(museum_id, {}), client)
        if isinstance(result, str):
            keep(museum_id, "failed a check (see above)", result)
            continue
        files, size, freed, folders = result
        if args.delete:
            if museum_id in busy_museums(known):  # a queued download may have started meanwhile
                keep(museum_id, "a downloader started for it")
                continue
            pruned = load_pruned()
            pruned[museum_id] = {"prunedAt": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                                 "files": files, "bytes": size, "folders": folders}
            save_pruned(pruned)  # first: publish_complete.py must know before the folders go
            delete(museum_id, folders)
        done.append((museum_id, files, size, freed))
        print(f"{'pruned' if args.delete else 'would prune'} {museum_id}: {files} files, {size / 1e6:.0f} MB"
              + (f", {freed / 1e6:.0f} MB of it freed on disk" if freed < size else ""), flush=True)

    files, size, freed = (sum(row[i] for row in done) for i in (1, 2, 3))
    print(f"\n{'Pruned' if args.delete else 'Would prune'} {len(done)} museums: {files} files, {gb(size)}; "
          f"{gb(freed)} freed on disk, {gb(size - freed)} still hard-linked elsewhere (build/pack-sources)")
    if already:
        print(f"{already} museums were pruned before")
    if kept:
        print(f"Kept {sum(len(ids) for ids in kept.values())} museums with images:")
        for reason, ids in sorted(kept.items(), key=lambda item: -len(item[1])):
            print(f"  {len(ids)} {reason}: {', '.join(ids)}")
    if not args.delete:
        print("Dry run: nothing was deleted. Run with --delete to prune.")


if __name__ == "__main__":
    main()
