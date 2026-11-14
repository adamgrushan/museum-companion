#!/usr/bin/env python3
"""Build one museum's pack from its source folder and add it to the local copy of the bucket.

  python3 tools/packs/build_pack.py build/pack-sources/rijksmuseum [--version YYYYMMDD-HHMMSS] [--out build/cloud]

1. Checks the source: <dir>/museum.json, artworks.json and the images they name
   (docs/cloud-data.md, "Producing museum data"; make_sources.py writes them for the scraped museums).
2. Stages the pack in build/packs/<id>/<version>/pack/: 512 px JPEGs, artworks.json, manifest.json.
3. Computes fingerprints.f16 with the app's own model and image preparation:
   research/identification/bin/app_harness fingerprint-pack, rebuilt first when its sources changed.
4. Archives the pack (pack.aar), extracts it again to check it, and writes
   <out>/v1/museums/<id>/<version>/{pack.aar, manifest.json, fingerprints.f16}.
5. Adds the museum and its new pack to <out>/v1/catalog.json.

Nothing is uploaded. Test locally, then publish with publish_r2.py (see README.md).
The staged pack stays in build/packs/: the identification benchmark (app_harness) runs against it.
"""

import argparse
import concurrent.futures
import contextlib
import datetime
import fcntl
import hashlib
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile

import catalog

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HARNESS = os.path.join(ROOT, "research", "identification", "bin", "app_harness")
HARNESS_BUILD = os.path.join(ROOT, "research", "identification", "app_harness", "build.sh")

# Must match PackFormat in MuseumCompanion/Museums/PackFormat.swift. The harness checks the
# staged manifest against the app's values before it fingerprints anything.
FINGERPRINT_MODEL = "dinov3_s-v1"
FINGERPRINT_DIMENSION = 768
FINGERPRINT_ENCODING = "float16-le"
FINGERPRINT_FILE = "fingerprints.f16"
IMAGE_SIZE = 512
JPEG_QUALITY = 80

# artworks.json fields (PackArtwork in the app), in the order they're written. Everything but
# id, title and image is optional; the app fails to decode the whole pack on a wrong type,
# so types are checked here rather than discovered on a visitor's phone.
STRING_FIELDS = (
    "artist", "creatorInfo", "details", "url", "imageURL", "writeup", "writeupDutch", "galleryText",
    "provenance", "wikipediaTitle", "artistWikipediaTitle", "dutchWikipediaTitle",
    "artistDutchWikipediaTitle", "wikidataID", "artistWikidataID", "narration",
)
FIELD_ORDER = ("id", "title", "image", "artist", "creatorInfo", "details", "url", "imageURL", "onView",
               "writeup", "writeupDutch", "galleryText", "provenance", "wikipediaTitle", "artistWikipediaTitle",
               "dutchWikipediaTitle", "artistDutchWikipediaTitle", "wikidataID", "artistWikidataID",
               "narration", "sources")
SOURCE_KINDS = ("record", "work", "subject", "artist")
# The museum fields a pack's manifest carries (PackMuseumInfo); the catalog also has the location.
MANIFEST_MUSEUM_FIELDS = ("id", "name", "city", "country", "countryCode", "website")


class BuildError(Exception):
    pass


def log(message=""):
    print(message, flush=True)


def relative(path):
    return os.path.relpath(path, os.getcwd()) if path.startswith(ROOT) else path


# MARK: Source

def safe_image_names(object_numbers, extension=".jpg"):
    """A file name per object number: characters outside [A-Za-z0-9._-] become "_", and names that
    would collide (also when only their case differs, as on macOS's file system) get "-2", "-3", …"""
    names, taken = [], set()
    for number in object_numbers:
        stem = re.sub(r"[^A-Za-z0-9._-]", "_", number)[:100] or "_"
        if stem.startswith("."):
            stem = "_" + stem  # no hidden files
        name, suffix = stem + extension, 2
        while name.lower() in taken:
            name, suffix = f"{stem}-{suffix}{extension}", suffix + 1
        taken.add(name.lower())
        names.append(name)
    return names


def _source_path_is_safe(path):
    parts = path.split("/")
    return bool(path) and not path.startswith(("/", "~")) and "\\" not in path and "\0" not in path \
        and ".." not in parts and "" not in parts


def check_record(record, position, source_dir):
    """(clean record, unknown field names, problems) for one artworks.json entry."""
    where = f"artworks[{position}]"
    if not isinstance(record, dict):
        return None, [], [f"{where}: expected an object"]
    problems = []
    object_number = record.get("id")
    if not isinstance(object_number, str) or not object_number.strip() or object_number != object_number.strip():
        problems.append(f"{where}: id {object_number!r} must be a non-empty object number without surrounding spaces")
    else:
        where = f"{object_number}"
    if not isinstance(record.get("title"), str) or not record["title"].strip():
        problems.append(f"{where}: title must be a non-empty string")
    image = record.get("image")
    if not isinstance(image, str) or not _source_path_is_safe(image):
        problems.append(f"{where}: image {image!r} must be a path inside the source folder")
    elif not os.path.isfile(os.path.join(source_dir, image)):
        problems.append(f"{where}: image {image} doesn't exist")
    for key in STRING_FIELDS:
        if record.get(key) is not None and not isinstance(record[key], str):
            problems.append(f"{where}: {key} must be a string")
    if record.get("onView") is not None and not isinstance(record["onView"], bool):
        problems.append(f"{where}: onView must be true or false")
    sources = record.get("sources")
    if sources is not None:
        if not isinstance(sources, list):
            problems.append(f"{where}: sources must be an array")
        else:
            for index, source in enumerate(sources):
                if not (isinstance(source, dict) and isinstance(source.get("name"), str)
                        and source.get("kind") in SOURCE_KINDS and isinstance(source.get("text"), str)):
                    problems.append(f"{where}: sources[{index}] must be {{name, kind ({'/'.join(SOURCE_KINDS)}), text}}")
    if problems:
        return None, [], problems

    clean = {"id": object_number, "title": record["title"].strip(), "image": image}
    for key in STRING_FIELDS:
        # Empty texts count as missing: the app would otherwise treat "" as a text it has.
        if isinstance(record.get(key), str) and record[key].strip():
            clean[key] = record[key].strip()
    if record.get("onView") is not None:
        clean["onView"] = record["onView"]
    if sources:
        clean["sources"] = [{"name": s["name"], "kind": s["kind"], "text": s["text"]} for s in sources if s["text"].strip()]
        if not clean["sources"]:
            del clean["sources"]
    unknown = [key for key in record if key not in FIELD_ORDER]
    return {key: clean[key] for key in FIELD_ORDER if key in clean}, unknown, []


def load_source(source_dir):
    """(museum, records) from a source folder, or BuildError listing what's wrong with it."""
    def read(name):
        path = os.path.join(source_dir, name)
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            raise BuildError(f"{relative(path)} is missing (see docs/cloud-data.md, \"Producing museum data\")")
        except ValueError as error:
            raise BuildError(f"{relative(path)} isn't valid JSON: {error}")

    try:
        museum, ignored_museum_fields = catalog.clean_museum(read("museum.json"), where="museum.json")
    except catalog.CatalogError as error:
        raise BuildError(str(error))
    records = read("artworks.json")
    if not isinstance(records, list) or not records:
        raise BuildError("artworks.json must be a non-empty array")

    clean, problems, unknown, first_seen = [], [], {}, {}
    for position, record in enumerate(records):
        object_number = record.get("id") if isinstance(record, dict) else None
        if isinstance(object_number, str):
            if object_number in first_seen:
                problems.append(f"{object_number}: object number used twice "
                                f"(artworks[{first_seen[object_number]}] and [{position}])")
            first_seen.setdefault(object_number, position)
        result, unknown_fields, record_problems = check_record(record, position, source_dir)
        problems += record_problems
        for key in unknown_fields:
            unknown[key] = unknown.get(key, 0) + 1
        if result:
            clean.append(result)
    if problems:
        shown = problems[:25] + ([f"… and {len(problems) - 25} more"] if len(problems) > 25 else [])
        raise BuildError(f"{relative(source_dir)} has {len(problems)} problem(s):\n  " + "\n  ".join(shown))
    if ignored_museum_fields:
        log(f"note: museum.json fields not used in packs: {', '.join(ignored_museum_fields)}")
    if unknown:
        log("note: artworks.json fields not in the pack format, left out: "
            + ", ".join(f"{key} ({count})" for key, count in sorted(unknown.items())))
    return museum, clean


# MARK: Staging

def resize_images(jobs):
    """Resizes (source, destination) pairs to 512 px JPEGs with sips, in parallel."""
    def resize(job):
        source, destination = job
        result = subprocess.run(
            ["sips", "-Z", str(IMAGE_SIZE), "-s", "format", "jpeg", "-s", "formatOptions", str(JPEG_QUALITY),
             source, "--out", destination],
            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        if result.returncode != 0 or not os.path.isfile(destination) or os.path.getsize(destination) == 0:
            raise BuildError(f"sips couldn't convert {relative(source)}: {result.stderr.strip() or 'no output'}")
        os.chmod(destination, 0o644)

    done = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=os.cpu_count() or 4) as pool:
        futures = [pool.submit(resize, job) for job in jobs]
        try:
            for future in concurrent.futures.as_completed(futures):
                future.result()
                done += 1
                if done % 250 == 0 or done == len(jobs):
                    log(f"  images: {done}/{len(jobs)}")
        except BaseException:
            for future in futures:
                future.cancel()
            raise


def write_json(path, value):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False, indent=1)
        f.write("\n")
    os.chmod(path, 0o644)


def stage_pack(source_dir, museum, records, pack_dir, version, built_at):
    """Writes images/, artworks.json and manifest.json into pack_dir. Returns the expected file list."""
    if os.path.exists(pack_dir):
        shutil.rmtree(pack_dir)
    os.makedirs(os.path.join(pack_dir, "images"))
    names = safe_image_names([r["id"] for r in records])
    jobs, artworks = [], []
    for record, name in zip(records, names):
        jobs.append((os.path.join(source_dir, record["image"]), os.path.join(pack_dir, "images", name)))
        artworks.append(dict(record, image=f"images/{name}"))
    resize_images(jobs)
    write_json(os.path.join(pack_dir, "artworks.json"), artworks)
    write_json(os.path.join(pack_dir, "manifest.json"), {
        "formatVersion": catalog.FORMAT_VERSION,
        "museum": {key: museum[key] for key in MANIFEST_MUSEUM_FIELDS if key in museum},
        "version": version,
        "builtAt": built_at,
        "artworkCount": len(records),
        "fingerprints": {"model": FINGERPRINT_MODEL, "dimension": FINGERPRINT_DIMENSION, "count": len(records),
                         "encoding": FINGERPRINT_ENCODING, "file": FINGERPRINT_FILE},
    })
    return sorted(["manifest.json", "artworks.json", FINGERPRINT_FILE] + [f"images/{name}" for name in names])


# MARK: Fingerprints

@contextlib.contextmanager
def file_lock(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


def harness_binary():
    """research/identification/bin/app_harness, (re)built if it's missing or older than what it compiles."""
    with file_lock(os.path.join(ROOT, "build", "packs", ".harness.lock")):
        listed = subprocess.run(["/bin/sh", HARNESS_BUILD, "--list-sources"], capture_output=True, text=True)
        if listed.returncode != 0:
            raise BuildError(f"{relative(HARNESS_BUILD)} --list-sources failed: {listed.stderr.strip()}")
        sources = [line for line in listed.stdout.splitlines() if line.strip()] + [HARNESS_BUILD]
        missing = [path for path in sources if not os.path.exists(path)]
        if missing:
            raise BuildError("the app harness can't be built, these sources are missing: "
                             + ", ".join(relative(path) for path in missing))
        newest = max(os.path.getmtime(path) for path in sources)
        if os.path.exists(HARNESS) and os.path.getmtime(HARNESS) >= newest:
            return HARNESS
        log(f"Building the app harness ({relative(HARNESS_BUILD)}) …")
        if subprocess.run(["/bin/sh", HARNESS_BUILD]).returncode != 0:
            raise BuildError("building the app harness failed (see the compiler output above)")
        return HARNESS


def compute_fingerprints(pack_dir, work_dir):
    """Runs the app harness's fingerprint-pack mode, which writes pack_dir/fingerprints.f16."""
    binary = harness_binary()
    log("Fingerprinting with the app's model …")
    try:
        result = subprocess.run([binary, ROOT, work_dir, "fingerprint-pack", pack_dir])
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)  # the compiled model (~90 MB) and caches
    if result.returncode != 0:
        raise BuildError(f"app_harness fingerprint-pack failed (exit {result.returncode})")


def check_fingerprints(path, count):
    """The file is count × 768 float16 values, each row finite and L2-normalised."""
    if not os.path.isfile(path):
        raise BuildError(f"the harness didn't write {relative(path)}")
    expected = count * FINGERPRINT_DIMENSION * 2
    size = os.path.getsize(path)
    if size != expected:
        raise BuildError(f"{relative(path)} is {size} bytes, expected {count} × {FINGERPRINT_DIMENSION} × 2 = {expected}")
    with open(path, "rb") as f:
        data = f.read()
    row = struct.Struct(f"<{FINGERPRINT_DIMENSION}e")
    bad = []
    lowest = math.inf
    for index in range(count):
        values = row.unpack_from(data, index * row.size)
        norm = math.sqrt(math.fsum(v * v for v in values))
        lowest = min(lowest, norm)
        # float16 rounding moves a unit row's norm by about 0.001; anything further is a bad row.
        if not math.isfinite(norm) or abs(norm - 1) > 0.01:
            bad.append(index)
    if bad:
        raise BuildError(f"{relative(path)}: {len(bad)} row(s) aren't unit vectors, e.g. rows {bad[:5]}")
    return lowest


# MARK: Archive

def tree(directory):
    """Every file under `directory` as a relative path, refusing anything but plain files and folders."""
    files = []
    for folder, subfolders, names in os.walk(directory):
        for name in subfolders + names:
            path = os.path.join(folder, name)
            relative_path = os.path.relpath(path, directory)
            if os.path.islink(path):
                raise BuildError(f"{relative_path} is a link; packs hold only plain files")
            if name in names:
                if not os.path.isfile(path):
                    raise BuildError(f"{relative_path} isn't a plain file")
                files.append(relative_path)
    return sorted(files)


def sha256_of(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def check_staged(pack_dir, expected):
    """The staged folder holds exactly the pack's files, each a single plain file (no hard links,
    which the archive would record as links)."""
    for folder, _, names in os.walk(pack_dir):
        if ".DS_Store" in names:  # Finder leaves these when the folder is opened
            os.remove(os.path.join(folder, ".DS_Store"))
    actual = tree(pack_dir)
    if actual != expected:
        extra, missing = sorted(set(actual) - set(expected)), sorted(set(expected) - set(actual))
        raise BuildError(f"{relative(pack_dir)} doesn't hold exactly the pack's files "
                         f"(unexpected: {extra[:5]}, missing: {missing[:5]})")
    for name in actual:
        path = os.path.join(pack_dir, name)
        if os.stat(path).st_nlink != 1:
            raise BuildError(f"{name} is hard-linked; packs must hold independent files")
        os.chmod(path, 0o644)
    for folder, subfolders, _ in os.walk(pack_dir):
        os.chmod(folder, 0o755)


def archive(pack_dir, aar):
    """pack.aar: LZFSE-compressed Apple Archive. Owner, group, flags, timestamps, extended attributes
    and ACLs are left out, so the archive depends only on the files (the same files always give
    the same bytes) and says nothing about who built it. Kept: type, path, permissions and data.
    The pack folder's own entry (an empty path) is left out too, so every entry's path is a
    plain relative one (`PackPath.isSafe` in the app); extracting creates the folders anyway."""
    result = subprocess.run(["aa", "archive", "-d", pack_dir, "-o", aar, "-a", "lzfse",
                             "-exclude-field", "uid,gid,flg,mtm,btm,ctm,xat,acl", "-exclude-regex", "^$"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    if result.returncode != 0:
        raise BuildError(f"aa archive failed: {result.stderr.strip()}")
    os.chmod(aar, 0o644)


def check_archive(aar, pack_dir, expected, scratch):
    """Lists and extracts the archive as the app will, and compares every file with the staged pack."""
    listed = subprocess.run(["aa", "list", "-i", aar, "-list-format", "json"], capture_output=True, text=True)
    if listed.returncode != 0:
        raise BuildError(f"aa list failed: {listed.stderr.strip()}")
    for entry in json.loads(listed.stdout):
        path = entry.get("PAT", "")
        if entry.get("TYP") not in ("D", "F") or "LNK" in entry or "HLC" in entry:
            raise BuildError(f"pack.aar entry {path!r} isn't a plain file or folder: {entry}")
        if not _source_path_is_safe(path):
            raise BuildError(f"pack.aar entry {path!r} isn't a safe relative path")
    extracted = tempfile.mkdtemp(prefix="extract-", dir=scratch)
    try:
        result = subprocess.run(["aa", "extract", "-d", extracted, "-i", aar],
                                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        if result.returncode != 0:
            raise BuildError(f"aa extract failed: {result.stderr.strip()}")
        files = tree(extracted)
        if files != expected:
            raise BuildError(f"pack.aar extracts to {len(files)} files, expected {len(expected)}: "
                             f"{sorted(set(files) ^ set(expected))[:5]}")
        for name in files:
            if sha256_of(os.path.join(extracted, name)) != sha256_of(os.path.join(pack_dir, name)):
                raise BuildError(f"{name} differs after extracting pack.aar")
    finally:
        shutil.rmtree(extracted, ignore_errors=True)


# MARK: Main

def parse_version(text):
    if not catalog.PACK_VERSION.match(text):
        raise argparse.ArgumentTypeError("expected a UTC timestamp YYYYMMDD-HHMMSS, e.g. 20261114-101500")
    try:
        datetime.datetime.strptime(text, "%Y%m%d-%H%M%S")
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text} isn't a real date and time")
    return text


def build(source_dir, version, out, built):
    source_dir = os.path.abspath(source_dir)
    out = os.path.abspath(out)
    built_at = catalog.utc_timestamp(built)
    museum, records = load_source(source_dir)
    museum_id = museum["id"]
    log(f"{museum['name']} ({museum_id}): {len(records)} artworks, pack version {version}")

    # Pack files never change once published (caches keep them for a year): a rebuild needs a new version.
    destination = os.path.join(out, "v1", "museums", museum_id, version)
    if os.path.exists(destination):
        raise BuildError(f"{relative(destination)} already exists. Pack files never change once built; "
                         f"build a new version (the default --version is the current time).")

    build_dir = os.path.join(ROOT, "build", "packs", museum_id, version)
    pack_dir = os.path.join(build_dir, "pack")
    expected = stage_pack(source_dir, museum, records, pack_dir, version, built_at)
    log(f"Staged {relative(pack_dir)}")

    fingerprints = os.path.join(pack_dir, FINGERPRINT_FILE)
    compute_fingerprints(pack_dir, os.path.join(build_dir, "harness-work"))
    lowest_norm = check_fingerprints(fingerprints, len(records))
    log(f"Fingerprints: {len(records)} × {FINGERPRINT_DIMENSION} float16, lowest row norm {lowest_norm:.4f}")

    check_staged(pack_dir, expected)
    museum_dir = os.path.dirname(destination)
    os.makedirs(museum_dir, exist_ok=True)
    temporary = tempfile.mkdtemp(prefix=f".{version}-", dir=museum_dir)
    try:
        aar = os.path.join(temporary, "pack.aar")
        archive(pack_dir, aar)
        check_archive(aar, pack_dir, expected, scratch=build_dir)
        size, sha256 = os.path.getsize(aar), sha256_of(aar)
        for name in ("manifest.json", FINGERPRINT_FILE):
            shutil.copyfile(os.path.join(pack_dir, name), os.path.join(temporary, name))
            os.chmod(os.path.join(temporary, name), 0o644)
        os.chmod(temporary, 0o755)
        os.rename(temporary, destination)
    except BaseException:
        shutil.rmtree(temporary, ignore_errors=True)
        raise

    catalog_path = os.path.join(out, "v1", "catalog.json")
    entry = {
        "formatVersion": catalog.FORMAT_VERSION, "version": version,
        "url": f"museums/{museum_id}/{version}/pack.aar", "size": size, "sha256": sha256,
        "artworkCount": len(records), "fingerprintModel": FINGERPRINT_MODEL, "builtAt": built_at,
    }
    with catalog.editing(catalog_path) as cloud_catalog:
        previous = (catalog.find(cloud_catalog, museum_id) or {}).get("pack")
        catalog.upsert_museum(cloud_catalog, museum, pack=entry)
        listed = len(cloud_catalog["museums"])

    log()
    log(f"{museum['name']}: {len(records)} artworks, pack {catalog.human_size(size)} ({size} bytes)")
    log(f"  sha256 {sha256}")
    log(f"  {relative(destination)}/")
    log(f"  {relative(catalog_path)}: {listed} museum(s)"
        + (f"; replaces {previous['version']}" if previous else ""))
    log("Next: test it locally, then python3 tools/packs/publish_r2.py (tools/packs/README.md).")


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("source", help="a pack source folder, e.g. build/pack-sources/rijksmuseum")
    parser.add_argument("--version", type=parse_version,
                        help="pack version, a UTC timestamp YYYYMMDD-HHMMSS (default: now)")
    parser.add_argument("--out", default=os.path.join(ROOT, "build", "cloud"),
                        help="local copy of the bucket (default: build/cloud)")
    args = parser.parse_args()
    built = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
    try:
        build(args.source, args.version or built.strftime("%Y%m%d-%H%M%S"), args.out, built)
    except (BuildError, catalog.CatalogError) as error:
        sys.exit(f"error: {error}")


if __name__ == "__main__":
    main()
