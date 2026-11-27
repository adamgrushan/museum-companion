#!/usr/bin/env python3
"""Upload the search index that build_search.py made to the public R2 bucket (docs/search.md).

  python3 tools/search/publish_search.py --dry-run     what would be uploaded, nothing sent
  python3 tools/search/publish_search.py               upload

First it checks the build: a partial build (--museums, packs left out, unpublished packs
included) or an incomplete one (lookups failed or missing) is refused unless --allow-partial.
Then it reads the live v1/search/index.json and refuses to replace a newer version unless --force.
Then, in this order, so a phone never sees a file that points at something not yet uploaded:
  1. the images (build/search/images.json) not uploaded before, 16 at a time; successes are
     recorded in build/search/.uploaded-images.json (saved every few seconds and whenever the run
     stops), so an interrupted run carries on
  2. the version's files: search/<version>/search.aar, browse.json, details/<n>.json
     (recorded in build/search/.uploaded-search.json)
  3. search/index.json, last, then read back with HEAD to check it
The records are kept per bucket (and R2 account), so publishing to another bucket uploads everything.

Keys are under v1/ (v1/search/…, v1/images/…). Every file but index.json is immutable:
"public, max-age=31536000, immutable"; index.json is "public, max-age=300". A failure stops the
run before the next step (an error retrying can't fix, such as a wrong key, stops it at once);
Ctrl-C cancels what's queued and records what finished. Run it again to carry on.

Credentials: R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY in the environment or in
~/.config/museum-companion/r2-data.env (mode 600). See tools/search/README.md.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import os
import re
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r2  # noqa: E402

# The checkout whose build/ holds the index (ARTROOM_ROOT: another checkout's, from a git worktree).
ROOT = os.environ.get("ARTROOM_ROOT") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_OUT = os.path.join(ROOT, "build", "cloud")
IMAGES_FILE, IMAGES_STATE, SEARCH_STATE = "images.json", ".uploaded-images.json", ".uploaded-search.json"
BUCKET = "museum-companion-data"
PREFIX = "v1/"
INDEX_KEY = PREFIX + "search/index.json"
IMMUTABLE = "public, max-age=31536000, immutable"
INDEX_CACHE = "public, max-age=300"
CONTENT_TYPES = {".json": "application/json", ".aar": "application/octet-stream", ".jpg": "image/jpeg"}
VERSION = re.compile(r"^[0-9]{8}-[0-9]{6}$")
WORKERS = 16
QUEUED = 2 * WORKERS   # uploads submitted at once: Ctrl-C or a fatal error leaves little to cancel
MAX_FAILURES = 10      # failed uploads after which no more are started
SAVE_EVERY = 5.0       # seconds between saves of the upload record
SHOW = 5


class PublishError(Exception):
    pass


def log(message=""):
    print(message, flush=True)


def human_size(size):
    for unit in ("bytes", "KB", "MB", "GB"):
        if size < 1000 or unit == "GB":
            return f"{size} bytes" if unit == "bytes" else f"{size:.1f} {unit}"
        size /= 1000
    return str(size)


def relative(path):
    return os.path.relpath(path, ROOT) if path.startswith(ROOT + os.sep) else path


def sha256_of(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_json(path, default=None):
    if not os.path.exists(path):
        if default is not None:
            return default
        raise PublishError(f"{relative(path)} is missing: run tools/search/build_search.py first")
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except ValueError as error:
        raise PublishError(f"{relative(path)} isn't valid JSON: {error}")


def content_type(key):
    return CONTENT_TYPES.get(os.path.splitext(key)[1], "application/octet-stream")


# MARK: - Upload records

def load_state(path, bucket, account):
    """(the whole record, the {key: sha256 or size} uploaded to `bucket`). The record keeps one entry
    per bucket, with its R2 account, so publishing elsewhere never skips what only one bucket has.
    `account` is None in a dry run without credentials: the bucket's entry is used as it is."""
    record = load_json(path, {})
    if not isinstance(record, dict) or (record and (record.get("formatVersion") != 1
                                                    or not isinstance(record.get("buckets"), dict))):
        raise PublishError(f"{relative(path)} isn't an upload record this script knows; move it away to start over")
    record["formatVersion"] = 1
    buckets = record.setdefault("buckets", {})
    entry = buckets.get(bucket)
    if isinstance(entry, dict) and account and entry.get("account") != account:
        log(f"warning: {relative(path)} records bucket {bucket} of another R2 account; starting afresh")
        entry = None
    if not isinstance(entry, dict) or not isinstance(entry.get("objects"), dict):
        entry = buckets[bucket] = {"account": account, "objects": {}}
    if account:
        entry["account"] = account
    return record, entry["objects"]


def save_state(path, record):
    # Sorted as written, not in place: the upload keeps adding to the same `objects` dict, so
    # replacing it here would leave every later success out of the record.
    handle, temporary = tempfile.mkstemp(prefix=".tmp-", dir=os.path.dirname(path))
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as f:
            json.dump(record, f, indent=0, sort_keys=True)
        os.replace(temporary, path)
    except BaseException:
        if os.path.exists(temporary):
            os.remove(temporary)
        raise


# MARK: - The plan

def work_dir_for(out):
    """build/search beside the default build/cloud (as build_search.py has it)."""
    return os.path.join(os.path.dirname(os.path.abspath(out)), "search")


def build_problems(listing):
    """Why the build in images.json shouldn't go live: partial or incomplete (build_search.py)."""
    if not isinstance(listing.get("partial"), bool) or not isinstance(listing.get("incomplete"), dict):
        return ["images.json doesn't say whether the build is complete (an older build_search.py made it): "
                "rebuild"]
    problems = []
    if listing["partial"]:
        reasons = [r for r in listing.get("partialReasons") or [] if isinstance(r, str)] or ["no reason recorded"]
        problems.append("partial build: " + "; ".join(reasons))
    if listing["incomplete"]:
        problems.append("incomplete build: " + "; ".join(f"{k}: {v}" for k, v in listing["incomplete"].items()))
    return problems


def plan(out):
    """(version, images.json, images, version files, index file), the last three lists of
    (key, path, size, sha256 or None)."""
    search_dir = os.path.join(out, "v1", "search")
    index_path = os.path.join(search_dir, "index.json")
    index = load_json(index_path)
    if index.get("formatVersion") != 1 or not isinstance(index.get("version"), str) \
            or not VERSION.match(index["version"]):
        raise PublishError(f"{relative(index_path)} isn't a formatVersion 1 search index")
    version = index["version"]
    version_dir = os.path.join(search_dir, version)

    # The version's files, checked against index.json.
    aar = os.path.join(version_dir, "search.aar")
    if not os.path.exists(aar):
        raise PublishError(f"{relative(aar)} is missing")
    if os.path.getsize(aar) != index["search"]["size"] or sha256_of(aar) != index["search"]["sha256"]:
        raise PublishError(f"{relative(aar)} doesn't match index.json's size and SHA-256")
    files = [aar, os.path.join(version_dir, "browse.json")]
    shard_count = index["details"]["shardCount"]
    files += [os.path.join(version_dir, "details", f"{n}.json") for n in range(shard_count)]
    missing = [relative(p) for p in files if not os.path.exists(p)]
    if missing:
        raise PublishError(f"version {version} is incomplete: {', '.join(missing[:5])}")
    extra = sorted(set(os.listdir(os.path.join(version_dir, "details"))) - {f"{n}.json" for n in range(shard_count)})
    if extra:
        raise PublishError(f"unexpected files in {relative(version_dir)}/details: {', '.join(extra[:5])}")
    version_files = []
    for path in files:
        key = PREFIX + os.path.relpath(path, os.path.join(out, "v1")).replace(os.sep, "/")
        version_files.append((key, path, os.path.getsize(path), sha256_of(path)))

    # The images: every one the version's artworks use, from the build's images.json.
    images_file = os.path.join(work_dir_for(out), IMAGES_FILE)
    listing = load_json(images_file)
    if listing.get("version") != version:
        raise PublishError(f"{relative(images_file)} is for version {listing.get('version')}, index.json for "
                           f"{version}: rebuild with build_search.py")
    images = {}
    for artwork_id, entry in (listing.get("images") or {}).items():
        key, path, size = PREFIX + entry["key"], os.path.join(ROOT, entry["path"]), entry["size"]
        if key in images:
            continue
        try:
            actual = os.path.getsize(path)
        except OSError:
            raise PublishError(f"{entry['path']} (the image of {artwork_id}) is missing: rebuild with build_search.py")
        if actual != size:
            raise PublishError(f"{entry['path']} is {actual} bytes, images.json says {size}: rebuild")
        images[key] = (key, path, size, None)
    if len(listing.get("images") or {}) != index.get("artworkCount"):
        raise PublishError(f"images.json lists {len(listing.get('images') or {})} artworks, "
                           f"index.json {index.get('artworkCount')}")
    index_file = [(INDEX_KEY, index_path, os.path.getsize(index_path), sha256_of(index_path))]
    return version, listing, sorted(images.values()), version_files, index_file


def check_live(client, version, force):
    """Refuses to replace a newer live index.json (publishing an older build would roll phones back)."""
    data = client.get_object(INDEX_KEY)
    if data is None:
        log("Live search index: none yet.")
        return
    try:
        live = json.loads(data)
        live_version = live.get("version") if isinstance(live, dict) else None
    except ValueError:
        live_version = None
    if not isinstance(live_version, str) or not VERSION.match(live_version):
        if not force:
            raise PublishError(f"the live {INDEX_KEY} doesn't name a version; pass --force to replace it")
        log(f"warning: the live {INDEX_KEY} doesn't name a version; replacing it (--force)")
    elif live_version > version:
        if not force:
            raise PublishError(f"the live search index is version {live_version}, newer than this build "
                               f"({version}); publishing it would roll phones back. Build again, or pass --force.")
        log(f"warning: replacing the live search index {live_version} with the older {version} (--force)")
    elif live_version == version:
        log(f"Live search index: {live_version}, this build; uploading whatever is missing.")
    else:
        log(f"Live search index: {live_version}, to be replaced by {version}.")


# MARK: - Uploading

def upload_all(client, items, cache_control, objects, save, label):
    """Uploads `items`, WORKERS at a time with at most QUEUED submitted, recording each success in
    `objects` (`save` writes them every SAVE_EVERY seconds and whenever this returns or raises).
    Stops starting uploads after an error that retrying can't fix, or MAX_FAILURES failures. On
    Ctrl-C (or any exception) cancels what's queued, makes the uploads in progress give up at their
    next retry, records the finished ones, and re-raises. Returns (failures, number not attempted)."""
    failures, fatal = [], []
    pending = {}
    queue = iter(items)
    started = last_save = last_log = time.monotonic()
    sent = done = 0

    def upload(item):
        key, path, _, _ = item
        client.put_file(key, path, content_type(key), cache_control)

    def collect(finished):
        nonlocal sent, done
        for future in finished:
            key, _, size, digest = pending.pop(future)
            if future.cancelled():
                continue
            done += 1
            error = future.exception()
            if error is None:
                objects[key] = digest or size
                sent += size
            else:
                failures.append(f"{key}: {error}")
                if not getattr(error, "retryable", True):
                    fatal.append(error)
                    for other in pending:  # those not started yet; the ones running finish
                        other.cancel()

    pool = concurrent.futures.ThreadPoolExecutor(WORKERS)
    try:
        while True:
            while not fatal and len(failures) < MAX_FAILURES and len(pending) < QUEUED:
                item = next(queue, None)
                if item is None:
                    break
                pending[pool.submit(upload, item)] = item
            if not pending:
                break
            finished, _ = concurrent.futures.wait(list(pending), return_when=concurrent.futures.FIRST_COMPLETED)
            collect(finished)
            now = time.monotonic()
            if now - last_save >= SAVE_EVERY:
                save()
                last_save = now
            if now - last_log >= 10:
                log(f"  {label}: {done}/{len(items)}, {human_size(sent)} ({now - started:.0f} s)")
                last_log = now
    except BaseException:
        client.stop.set()
        pool.shutdown(wait=True, cancel_futures=True)
        collect([future for future in list(pending) if future.done()])
        raise
    finally:
        pool.shutdown(wait=True)
        save()
    log(f"  {label}: {done}/{len(items)}, {human_size(sent)} ({time.monotonic() - started:.0f} s)")
    return failures, len(items) - done


def publish(args):
    out = os.path.abspath(args.out)
    version, listing, images, version_files, index_file = plan(out)
    problems = build_problems(listing)
    credentials, account, credentials_problem = None, None, None
    try:
        credentials = r2.load_credentials()
        account = credentials["R2_ACCOUNT_ID"]
    except r2.R2Error as error:
        if not args.dry_run:
            raise
        credentials_problem = error
    images_state_path = os.path.join(work_dir_for(out), IMAGES_STATE)
    search_state_path = os.path.join(work_dir_for(out), SEARCH_STATE)
    image_record, image_state = load_state(images_state_path, args.bucket, account)
    search_record, search_state = load_state(search_state_path, args.bucket, account)
    new_images = [item for item in images if item[0] not in image_state]
    new_files = [item for item in version_files if search_state.get(item[0]) != item[3]]

    museums = listing.get("museums")
    log(f"Search index {version} → bucket {args.bucket}"
        + (f" ({len(museums)} museums, {listing.get('builtAt')})" if isinstance(museums, list) else ""))
    for label, todo, total, cache_control in (
            ("images", new_images, len(images), IMMUTABLE),
            ("version files", new_files, len(version_files), IMMUTABLE),
            ("index", index_file, 1, INDEX_CACHE)):
        size = sum(item[2] for item in todo)
        log(f"  {label}: {len(todo)} of {total} to upload, {human_size(size)} — Cache-Control: {cache_control}")
        for key, path, item_size, _ in todo[:SHOW]:
            log(f"    {key}  ({content_type(key)}, {human_size(item_size)}, from {relative(path)})")
        if len(todo) > SHOW:
            log(f"    … and {len(todo) - SHOW} more")

    refusal = None
    if problems and args.allow_partial:
        for problem in problems:
            log(f"warning: {problem} (publishing it anyway: --allow-partial)")
    elif problems:
        refusal = PublishError("this build shouldn't go live, so nothing is uploaded:\n  " + "\n  ".join(problems)
                               + "\nBuild the whole published catalog (python3 tools/search/build_search.py), "
                               "or pass --allow-partial to publish it anyway.")

    if args.dry_run:
        log("Credentials: found." if credentials else f"Credentials: not usable yet — {credentials_problem}")
        log(f"A real run first reads the live {INDEX_KEY} and refuses to replace a newer version (--force).")
        log("Dry run: nothing was uploaded.")
        if refusal:
            raise refusal
        return
    if refusal:
        raise refusal

    client = r2.R2Client(credentials, args.bucket)
    check_live(client, version, args.force)
    for label, todo, record, objects, path in (
            ("images", new_images, image_record, image_state, images_state_path),
            ("version files", new_files, search_record, search_state, search_state_path)):
        if not todo:
            continue
        failures, not_attempted = upload_all(client, todo, IMMUTABLE, objects,
                                             lambda record=record, path=path: save_state(path, record), label)
        if failures:
            raise PublishError(
                f"{len(failures)} of the {label} failed" + (f" and {not_attempted} weren't tried" if not_attempted else "")
                + f"; nothing after them was uploaded (index.json is unchanged). Run again to carry on:\n  "
                + "\n  ".join(failures[:20]))
    key, path, size, digest = index_file[0]
    client.put_file(key, path, content_type(key), INDEX_CACHE)
    head = client.head_object(key)
    if not head or int(head.get("content-length", -1)) != size:
        raise PublishError(f"{key} was uploaded but HEAD reports {head}")
    search_state[key] = digest
    save_state(search_state_path, search_record)
    log(f"Published search {version}: index.json is live (phones see it within 5 minutes).")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true", help="print what would be uploaded; send nothing")
    parser.add_argument("--out", default=DEFAULT_OUT, help="the local copy of the bucket (default build/cloud; "
                        "images.json and the upload records are in build/search beside it)")
    parser.add_argument("--bucket", default=BUCKET)
    parser.add_argument("--allow-partial", action="store_true", help="publish a partial or incomplete build "
                        "(a --museums or --allow-incomplete build, or one missing unpublished packs)")
    parser.add_argument("--force", action="store_true", help="replace the live index.json even if it's newer")
    args = parser.parse_args()
    try:
        publish(args)
    except (PublishError, r2.R2Error) as error:
        sys.exit(f"error: {error}")
    except KeyboardInterrupt:
        sys.exit("interrupted: finished uploads are recorded; run again to carry on")


if __name__ == "__main__":
    main()
