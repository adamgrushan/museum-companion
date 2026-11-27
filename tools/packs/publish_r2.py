#!/usr/bin/env python3
"""Upload the local copy of the bucket (build/cloud) to Cloudflare R2.

  python3 tools/packs/publish_r2.py [--bucket museum-companion-data] [--dry-run]

Uploads every new or changed file with wrangler: the pack files first, v1/catalog.json last, so
the catalog never lists a pack that isn't there yet. Stops at the first failure; run it again to
carry on. What was uploaded is remembered (SHA-256 per key) in build/cloud/.uploaded.json, so
unchanged files are skipped. --dry-run prints the commands instead of running them.

Needs Node.js (npx) and a wrangler login with access to the bucket: see tools/packs/README.md.
"""

import argparse
import contextlib
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

import catalog

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CATALOG_KEY = "v1/catalog.json"
# Corrected sizes the app applies over the downloads' own (tools/sizes/build_corrections.py).
SIZES_KEY = "v1/sizes.json"
PACK_KEY = re.compile(r"^v1/museums/([a-z0-9-]+)/(\d{8}-\d{6})/(pack\.aar|manifest\.json|fingerprints\.f16)$")
CONTENT_TYPES = {"pack.aar": "application/octet-stream", "manifest.json": "application/json",
                 "fingerprints.f16": "application/octet-stream"}
# Pack files never change (a rebuild gets a new version folder), so caches may keep them for good.
PACK_CACHE = "public, max-age=31536000, immutable"
# The catalog is the one file that's replaced: phones see a new museum within five minutes.
CATALOG_CACHE = "public, max-age=300"
# wrangler uploads each object in a single request, which is limited to roughly 300 MB. Bigger files
# (museums of ~5,000 works or more) go up through R2's S3-compatible API instead (tools/search/r2.py,
# single PUTs of up to 5 GB), with the key in ~/.config/museum-companion/r2-data.env.
WRANGLER_LIMIT = 300 * 1000 * 1000


class PublishError(Exception):
    pass


def sha256_of(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def scan(root):
    """{key: path} for the files to publish. Hidden files and folders (.uploaded.json, locks,
    half-built versions) are never published; anything else unexpected is reported and skipped."""
    files, skipped = {}, []
    for folder, subfolders, names in os.walk(root):
        subfolders[:] = sorted(name for name in subfolders if not name.startswith("."))
        for name in sorted(names):
            if name.startswith("."):
                continue
            path = os.path.join(folder, name)
            key = os.path.relpath(path, root).replace(os.sep, "/")
            if key in (CATALOG_KEY, SIZES_KEY) or PACK_KEY.match(key):
                files[key] = path
            else:
                skipped.append(key)
    if skipped:
        print(f"Not published (not part of the bucket layout): {', '.join(skipped[:10])}"
              + (f" and {len(skipped) - 10} more" if len(skipped) > 10 else ""))
    return files


def load_uploaded(path):
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        uploaded = json.load(f)
    if not isinstance(uploaded, dict):
        raise PublishError(f"{path} should map keys to SHA-256 hashes")
    return uploaded


def save_uploaded(path, uploaded):
    handle, temporary = tempfile.mkstemp(prefix=".uploaded-", dir=os.path.dirname(path))
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as f:
            json.dump(dict(sorted(uploaded.items())), f, indent=1)
            f.write("\n")
        os.replace(temporary, path)
    except BaseException:
        with contextlib.suppress(FileNotFoundError):
            os.remove(temporary)
        raise


def check_catalog(root, files, hashes, uploaded):
    """Every pack the catalog lists must be in the bucket once the pack files are up: here, or
    uploaded before, with the size and SHA-256 the catalog gives."""
    cloud_catalog = catalog.load(os.path.join(root, CATALOG_KEY))
    problems = []
    for museum in cloud_catalog["museums"]:
        pack = museum.get("pack")
        if not pack:
            continue
        if re.match(r"^[a-z][a-z0-9+.-]*:", pack["url"]):
            continue  # an absolute URL: hosted somewhere else
        key = "v1/" + pack["url"]
        if key in files:
            size = os.path.getsize(files[key])
            if size != pack["size"] or hashes[key] != pack["sha256"]:
                problems.append(f"{museum['id']}: {key} is {size} bytes with SHA-256 {hashes[key][:12]}…, "
                                f"the catalog says {pack['size']} bytes, {pack['sha256'][:12]}…")
        elif uploaded.get(key) != pack["sha256"]:
            problems.append(f"{museum['id']}: {key} isn't in build/cloud and wasn't uploaded with that SHA-256")
    if problems:
        raise PublishError("the catalog lists packs that wouldn't be in the bucket, so nothing was uploaded:\n  "
                           + "\n  ".join(problems))
    return cloud_catalog


def content_settings(key):
    """(content type, cache control) for a key."""
    if key in (CATALOG_KEY, SIZES_KEY):
        return "application/json", CATALOG_CACHE
    return CONTENT_TYPES[PACK_KEY.match(key).group(3)], PACK_CACHE


def put_s3(bucket, key, path, size):
    """Uploads one file through R2's S3-compatible API and checks the bucket then has it at that size."""
    sys.path.insert(0, os.path.join(ROOT, "tools", "search"))
    import r2
    if not os.path.exists(r2.CREDENTIALS_FILE):
        raise PublishError(f"{key} is too big for wrangler and {r2.CREDENTIALS_FILE} is missing "
                           f"(see tools/search/README.md for the S3 API key)")
    client = r2.R2Client(r2.load_credentials(), bucket, timeout=3600, attempts=3)
    content_type, cache = content_settings(key)
    try:
        client.put_file(key, path, content_type, cache)
        head = client.head_object(key)
    except r2.R2Error as error:
        raise PublishError(f"uploading {key} failed ({error}); nothing after it was uploaded. Run this again: "
                           f"finished files are skipped.") from error
    if not head or int(head.get("content-length", -1)) != size:
        raise PublishError(f"{key} uploaded, but the bucket doesn't report its full size ({size} bytes)")


def put_command(bucket, key, path):
    content_type, cache = content_settings(key)
    return ["npx", "--yes", "wrangler@4", "r2", "object", "put", f"{bucket}/{key}", "--file", path,
            "--content-type", content_type, "--cache-control", cache, "--remote"]


def current_versions(cloud_catalog):
    """(museum id, pack version) of every pack the catalog lists."""
    return {(m["id"], m["pack"]["version"]) for m in cloud_catalog["museums"] if m.get("pack")}


def old_versions(root, cloud_catalog):
    """Pack version folders here that the catalog no longer points at (replaced or removed)."""
    current = current_versions(cloud_catalog)
    museums_dir = os.path.join(root, "v1", "museums")
    old = []
    for museum_id in sorted(os.listdir(museums_dir)) if os.path.isdir(museums_dir) else []:
        folder = os.path.join(museums_dir, museum_id)
        if museum_id.startswith(".") or not os.path.isdir(folder):
            continue
        for version in sorted(os.listdir(folder)):
            if not version.startswith(".") and (museum_id, version) not in current:
                old.append(f"v1/museums/{museum_id}/{version}")
    return old


def shown(path):
    """A path as short as it can be shown: relative to the current folder when it's inside it."""
    relative = os.path.relpath(path)
    return path if relative.startswith("..") else relative


def publish(root, bucket, dry_run):
    uploaded_path = os.path.join(root, ".uploaded.json")
    files = scan(root)
    if CATALOG_KEY not in files:
        raise PublishError(f"{os.path.join(root, CATALOG_KEY)} is missing: build a pack first (build_pack.py)")
    uploaded = load_uploaded(uploaded_path)
    hashes = {key: sha256_of(path) for key, path in files.items()}
    cloud_catalog = check_catalog(root, files, hashes, uploaded)
    current = current_versions(cloud_catalog)

    plan = []
    for key in sorted(k for k in files if k not in (CATALOG_KEY, SIZES_KEY)):
        if uploaded.get(key) == hashes[key]:
            continue
        if key in uploaded:
            # Caches keep pack files for a year, so a changed file would reach phones mixed with the old one.
            raise PublishError(f"{key} changed since it was uploaded. Pack files never change: build a new "
                               f"version instead (or, if it never reached anyone, remove the key from {uploaded_path}).")
        museum_id, version, _ = PACK_KEY.match(key).groups()
        if (museum_id, version) not in current:
            continue  # replaced before it was ever published: no phone will ask for it
        plan.append(key)
    if SIZES_KEY in files and uploaded.get(SIZES_KEY) != hashes[SIZES_KEY]:
        plan.append(SIZES_KEY)  # replaced like the catalog: phones fetch it again when it changes
    if uploaded.get(CATALOG_KEY) != hashes[CATALOG_KEY]:
        plan.append(CATALOG_KEY)  # last: everything it lists is up by then

    if not plan:
        print(f"Nothing to upload: the bucket already has everything in {shown(root)}.")
    elif not os.path.exists(uploaded_path):
        # The catalog is the master copy of the museum list: one made in an emptied build/cloud
        # would replace the live list with just the museums built since.
        print(f"First publish from {shown(root)}: its catalog ({len(cloud_catalog['museums'])} museums) replaces the "
              f"bucket's. If the bucket already lists museums this one lacks, download its catalog into "
              f"{shown(os.path.join(root, CATALOG_KEY))} first and rebuild (tools/packs/README.md).\n")
    if plan and not dry_run and not shutil.which("npx"):
        raise PublishError("npx isn't installed. Install Node.js (e.g. brew install node), then run npx wrangler login.")
    for number, key in enumerate(plan, 1):
        path = files[key]
        size = os.path.getsize(path)
        big = size > WRANGLER_LIMIT
        command = put_command(bucket, key, path)
        print(f"[{number}/{len(plan)}] {key} ({catalog.human_size(size)})")
        if big:
            print("  too big for wrangler: uploading with R2's S3-compatible API (tools/search/r2.py)")
        else:
            print("  " + " ".join(_quoted(part) for part in command))
        if dry_run:
            continue
        if big:
            put_s3(bucket, key, path, size)
        elif subprocess.run(command).returncode != 0:
            raise PublishError(f"uploading {key} failed; nothing after it was uploaded. Fix the problem and run "
                               f"this again: finished files are skipped.")
        uploaded[key] = hashes[key]
        save_uploaded(uploaded_path, uploaded)

    if plan:
        print("Dry run: nothing was uploaded." if dry_run else f"Uploaded {len(plan)} file(s) to {bucket}.")
    old = old_versions(root, cloud_catalog)
    if old:
        print("\nPack versions the catalog no longer lists. Keep published ones for a week after their "
              "replacement is published (phones may be mid-download), then delete them:")
        for folder in old:
            published = [f"{folder}/{name}" for name in ("pack.aar", "manifest.json", "fingerprints.f16")
                         if f"{folder}/{name}" in uploaded]
            for key in published:
                print(f"  npx wrangler@4 r2 object delete {bucket}/{key} --remote")
            print(f"  rm -r {_quoted(shown(os.path.join(root, folder)))}"
                  + ("" if published else "    # never published"))


def _quoted(part):
    return part if re.match(r"^[A-Za-z0-9@%+=:,./_-]+$", part) else "'" + part.replace("'", "'\\''") + "'"


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--bucket", default="museum-companion-data")
    parser.add_argument("--dry-run", action="store_true", help="print the uploads without running them")
    parser.add_argument("--root", default=os.path.join(ROOT, "build", "cloud"),
                        help="local copy of the bucket (default: build/cloud)")
    args = parser.parse_args()
    try:
        publish(os.path.abspath(args.root), args.bucket, args.dry_run)
    except (PublishError, catalog.CatalogError) as error:
        sys.exit(f"error: {error}")


if __name__ == "__main__":
    main()
