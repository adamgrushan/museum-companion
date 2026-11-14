#!/usr/bin/env python3
"""Upload downloaded collection data (data/sources/) to the private R2 bucket museum-companion-sources.

  python3 tools/sources/sync_r2.py art-institute-of-chicago national-gallery-of-art
  python3 tools/sources/sync_r2.py --all          every museum whose download finished (has source.json)
  python3 tools/sources/sync_r2.py --all --dry-run

Bucket layout (private: no public URL; see docs/cloud-data.md, "Raw sources"):

  registry/museums.json                        research/museums/museums.json
  museums/<museum-id>/museum.json              the pack source, as in data/sources/<museum-id>/
  museums/<museum-id>/artworks.json
  museums/<museum-id>/restricted.json
  museums/<museum-id>/source.json
  museums/<museum-id>/images/<file>.jpg
  museums/<museum-id>/images-restricted/<file>.jpg   in-copyright images: internal use only
  museums/<museum-id>/cache.tar.gz             the raw API responses, in one archive

Only new or changed files are uploaded: what's up is remembered by SHA-256 in
data/sources/.uploaded.json. Files are replaced in place (this is working data, not published packs).

Two ways to upload:
- R2's S3-compatible API, when credentials are set: much faster (many parallel uploads in one
  process). Put R2_ACCOUNT_ID, R2_ACCESS_KEY_ID and R2_SECRET_ACCESS_KEY in the environment or in
  ~/.config/museum-companion/r2.env (KEY=value lines). Create the key in the Cloudflare dashboard:
  R2 → Manage API tokens → Create API token, "Object Read & Write", limited to this bucket.
- Otherwise wrangler (npx wrangler@4 r2 object put), one process per file, about 2 s each, run
  several at once. Needs `npx wrangler@4 login`.
"""

import argparse
import datetime
import gzip
import hashlib
import hmac
import io
import json
import os
import subprocess
import sys
import tarfile
import threading
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SOURCES = os.path.join(ROOT, "data", "sources")
REGISTRY = os.path.join(ROOT, "research", "museums", "museums.json")
STATE = os.path.join(SOURCES, ".uploaded.json")
BUCKET = "museum-companion-sources"
CREDENTIALS_FILE = os.path.expanduser("~/.config/museum-companion/r2.env")
TOP_FILES = ("museum.json", "artworks.json", "restricted.json", "source.json")
CONTENT_TYPES = {".json": "application/json", ".jpg": "image/jpeg", ".gz": "application/gzip"}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def cache_archive(folder):
    """The museum's cache/ folder as a .tar.gz, byte-identical when the files are, so an unchanged
    cache isn't uploaded again."""
    buffer = io.BytesIO()
    with gzip.GzipFile(fileobj=buffer, mode="wb", mtime=0) as gz, tarfile.open(fileobj=gz, mode="w") as tar:
        for base, dirs, files in os.walk(folder):
            dirs.sort()
            for name in sorted(files):
                path = os.path.join(base, name)
                info = tarfile.TarInfo(os.path.relpath(path, folder))
                info.size, info.mtime, info.mode = os.path.getsize(path), 0, 0o644
                with open(path, "rb") as f:
                    tar.addfile(info, f)
    return buffer.getvalue()


def plan_museum(museum_id):
    """[(key, path or bytes)] for one museum's folder."""
    folder = os.path.join(SOURCES, museum_id)
    items = []
    for name in TOP_FILES:
        path = os.path.join(folder, name)
        if os.path.exists(path):
            items.append((f"museums/{museum_id}/{name}", path))
    for sub in ("images", "images-restricted"):  # images-restricted: in copyright, internal use only
        images = os.path.join(folder, sub)
        for name in sorted(os.listdir(images)) if os.path.isdir(images) else []:
            if name.endswith(".jpg"):
                items.append((f"museums/{museum_id}/{sub}/{name}", os.path.join(images, name)))
    if os.path.isdir(os.path.join(folder, "cache")):
        items.append((f"museums/{museum_id}/cache.tar.gz", cache_archive(os.path.join(folder, "cache"))))
    return items


def content(item):
    return item if isinstance(item, bytes) else open(item, "rb").read()


def content_type(key):
    return CONTENT_TYPES.get(os.path.splitext(key)[1], "application/octet-stream")


# MARK: Uploaders

def credentials():
    values = dict(os.environ)
    if os.path.exists(CREDENTIALS_FILE):
        with open(CREDENTIALS_FILE) as f:
            for line in f:
                if "=" in line and not line.lstrip().startswith("#"):
                    key, value = line.strip().split("=", 1)
                    values.setdefault(key.strip(), value.strip().strip('"'))
    needed = ("R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY")
    return {k: values[k] for k in needed} if all(values.get(k) for k in needed) else None


class S3Uploader:
    """PUT via R2's S3-compatible API, signed with AWS Signature Version 4 (no extra packages)."""
    workers = 16

    def __init__(self, creds, bucket):
        self.creds, self.bucket = creds, bucket
        self.host = f"{creds['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com"

    def put(self, key, data, ctype):
        now = datetime.datetime.now(datetime.timezone.utc)
        amz_date, day = now.strftime("%Y%m%dT%H%M%SZ"), now.strftime("%Y%m%d")
        payload = sha256(data)
        uri = "/" + self.bucket + "/" + urllib.parse.quote(key, safe="/-_.~")
        headers = {"content-type": ctype, "host": self.host, "x-amz-content-sha256": payload, "x-amz-date": amz_date}
        signed = ";".join(sorted(headers))
        canonical = "\n".join(["PUT", uri, "", "".join(f"{k}:{headers[k]}\n" for k in sorted(headers)), signed, payload])
        scope = f"{day}/auto/s3/aws4_request"
        to_sign = "\n".join(["AWS4-HMAC-SHA256", amz_date, scope, sha256(canonical.encode())])
        key_bytes = ("AWS4" + self.creds["R2_SECRET_ACCESS_KEY"]).encode()
        for part in (day, "auto", "s3", "aws4_request"):
            key_bytes = hmac.new(key_bytes, part.encode(), hashlib.sha256).digest()
        signature = hmac.new(key_bytes, to_sign.encode(), hashlib.sha256).hexdigest()
        headers["Authorization"] = (f"AWS4-HMAC-SHA256 Credential={self.creds['R2_ACCESS_KEY_ID']}/{scope}, "
                                    f"SignedHeaders={signed}, Signature={signature}")
        request = urllib.request.Request(f"https://{self.host}{uri}", data=data, method="PUT", headers=headers)
        with urllib.request.urlopen(request, timeout=300) as response:
            response.read()


class WranglerUploader:
    workers = 8

    def __init__(self, bucket):
        self.bucket = bucket

    def put(self, key, data, ctype):
        with_file = None
        try:
            import tempfile
            handle, with_file = tempfile.mkstemp(prefix=".upload-", dir=SOURCES)
            with os.fdopen(handle, "wb") as f:
                f.write(data)
            result = subprocess.run(["npx", "--yes", "wrangler@4", "r2", "object", "put", f"{self.bucket}/{key}",
                                     "--file", with_file, "--content-type", ctype, "--remote"],
                                    capture_output=True, text=True, timeout=600)
            if result.returncode != 0:
                raise RuntimeError((result.stderr or result.stdout).strip().splitlines()[-1:])
        finally:
            if with_file and os.path.exists(with_file):
                os.remove(with_file)


# MARK: Main

def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("museums", nargs="*", help="museum IDs (folders in data/sources)")
    parser.add_argument("--all", action="store_true", help="every museum whose download finished")
    parser.add_argument("--bucket", default=BUCKET)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    museums = args.museums
    if args.all:
        museums = sorted(m for m in os.listdir(SOURCES) if os.path.exists(os.path.join(SOURCES, m, "source.json")))
    if not museums:
        parser.error("name museums, or use --all")
    missing = [m for m in museums if not os.path.exists(os.path.join(SOURCES, m, "source.json"))]
    if missing:
        sys.exit(f"no finished download (source.json) for: {', '.join(missing)}")

    state = json.load(open(STATE)) if os.path.exists(STATE) else {}
    items = [("registry/museums.json", REGISTRY)]
    for museum_id in museums:
        items += plan_museum(museum_id)
    todo = []
    for key, item in items:
        data = content(item)
        digest = sha256(data)
        if state.get(key) != digest:
            todo.append((key, item, digest))
    size = sum(len(content(item)) for _, item, _ in todo)
    print(f"{len(museums)} museums: {len(items)} files, {len(todo)} new or changed ({size / 1e6:.0f} MB)")
    if args.dry_run or not todo:
        return

    creds = credentials()
    uploader = S3Uploader(creds, args.bucket) if creds else WranglerUploader(args.bucket)
    print(f"uploading with {'the S3 API' if creds else 'wrangler'} to {args.bucket}, {uploader.workers} at a time")
    lock, failures = threading.Lock(), []

    def upload(entry):
        key, item, digest = entry
        uploader.put(key, content(item), content_type(key))
        return key, digest

    def save():
        with open(STATE + ".part", "w") as f:
            json.dump(dict(sorted(state.items())), f, indent=0)
        os.replace(STATE + ".part", STATE)

    with ThreadPoolExecutor(uploader.workers) as pool:
        futures = {pool.submit(upload, entry): entry[0] for entry in todo}
        for number, future in enumerate(as_completed(futures), 1):
            try:
                key, digest = future.result()
                with lock:
                    state[key] = digest
            except Exception as error:
                failures.append(f"{futures[future]}: {error}")
            if number % 100 == 0 or number == len(todo):
                with lock:
                    save()
                print(f"  {number}/{len(todo)}", flush=True)
    save()
    if failures:
        print(f"{len(failures)} failed (run again to retry):\n  " + "\n  ".join(failures[:20]))
        sys.exit(1)
    print("done")


if __name__ == "__main__":
    main()
