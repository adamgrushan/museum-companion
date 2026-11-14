#!/usr/bin/env python3
"""The museum list the app downloads: build/cloud/v1/catalog.json (format in docs/cloud-data.md).

  python3 tools/packs/catalog.py add-museums museums.json   # add or update museums; their packs are kept
  python3 tools/packs/catalog.py show                       # id, name, pack version and size
  python3 tools/packs/catalog.py remove-pack <museum-id>    # listed again as "Coming soon"

`--catalog PATH` (before the command) works on another file, default build/cloud/v1/catalog.json.
build_pack.py adds each pack it builds through this module; publish_r2.py uploads the file.

museums.json is a JSON array of museum.json objects: {"id", "name", "city", "country",
"countryCode", "latitude", "longitude", "website"}. Only "id" and "name" are required. A listed
museum takes the fields given and keeps the rest; one with a pack keeps its details (they come from
its museum.json with each build) and only gets the fields it lacks. tools/packs/import_museum_list.py
makes the file from the museum list.
"""

import argparse
import contextlib
import copy
import datetime
import fcntl
import json
import os
import re
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_CATALOG = os.path.join(ROOT, "build", "cloud", "v1", "catalog.json")

# The catalog and pack format (the bucket's v1/ folder). Must match PackFormat.version in the app.
FORMAT_VERSION = 1

MUSEUM_ID = re.compile(r"^[a-z0-9-]+$")
COUNTRY_CODE = re.compile(r"^[A-Z]{2}$")
PACK_VERSION = re.compile(r"^\d{8}-\d{6}$")
SHA256_HEX = re.compile(r"^[0-9a-f]{64}$")
# The app decodes dates with JSONDecoder's .iso8601 strategy, which rejects fractional seconds.
ISO_UTC = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")

# Fields in the order they're written. The app ignores any others, but there's no point
# shipping them to every phone, so they're dropped.
MUSEUM_FIELDS = ("id", "name", "city", "country", "countryCode", "latitude", "longitude", "website")
PACK_FIELDS = ("formatVersion", "version", "url", "size", "sha256", "artworkCount", "fingerprintModel", "builtAt")


class CatalogError(Exception):
    pass


def utc_timestamp(moment=None):
    """ISO 8601 in UTC with a Z and whole seconds, e.g. "2026-11-14T10:15:00Z"."""
    moment = moment or datetime.datetime.now(datetime.timezone.utc)
    return moment.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def clean_museum(obj, where="museum"):
    """A museum.json object checked and reduced to the catalog's fields.

    Returns (museum, ignored field names). Raises CatalogError listing every problem.
    """
    if not isinstance(obj, dict):
        raise CatalogError(f"{where}: expected an object, got {type(obj).__name__}")
    problems = []
    museum_id = obj.get("id")
    if not isinstance(museum_id, str) or not MUSEUM_ID.match(museum_id):
        problems.append(f"id {museum_id!r} must be a lowercase slug ([a-z0-9-]+)")
    else:
        where = f"{where} {museum_id}"
    if not isinstance(obj.get("name"), str) or not obj["name"].strip():
        problems.append("name is missing")
    for key in ("city", "country", "countryCode", "website"):
        if obj.get(key) is not None and not isinstance(obj[key], str):
            problems.append(f"{key} must be a string")
    if isinstance(obj.get("countryCode"), str) and not COUNTRY_CODE.match(obj["countryCode"]):
        problems.append(f"countryCode {obj['countryCode']!r} must be ISO 3166-1 alpha-2, e.g. \"NL\"")
    for key, limit in (("latitude", 90), ("longitude", 180)):
        value = obj.get(key)
        if value is not None and (not _is_number(value) or not -limit <= value <= limit):
            problems.append(f"{key} {value!r} must be a number between -{limit} and {limit}")
    if problems:
        raise CatalogError(f"{where}: " + "; ".join(problems))
    museum = {}
    for key in MUSEUM_FIELDS:
        value = obj.get(key)
        if isinstance(value, str):
            value = value.strip()
        if value is not None and value != "":
            museum[key] = value
    ignored = sorted(key for key in obj if key not in MUSEUM_FIELDS and key != "pack")
    return museum, ignored


def clean_pack(pack, where="pack"):
    """A catalog pack entry checked and in field order. Raises CatalogError listing every problem."""
    if not isinstance(pack, dict):
        raise CatalogError(f"{where}: expected an object, got {type(pack).__name__}")
    problems = []
    checks = {
        "formatVersion": lambda v: isinstance(v, int) and not isinstance(v, bool) and v >= 1,
        "version": lambda v: isinstance(v, str) and PACK_VERSION.match(v),
        "url": lambda v: isinstance(v, str) and v != "",
        "size": lambda v: isinstance(v, int) and not isinstance(v, bool) and v > 0,
        "sha256": lambda v: isinstance(v, str) and SHA256_HEX.match(v),
        "artworkCount": lambda v: isinstance(v, int) and not isinstance(v, bool) and v >= 0,
        "fingerprintModel": lambda v: isinstance(v, str) and v != "",
        "builtAt": lambda v: isinstance(v, str) and ISO_UTC.match(v),
    }
    for key, valid in checks.items():
        if key not in pack:
            problems.append(f"{key} is missing")
        elif not valid(pack[key]):
            problems.append(f"{key} {pack[key]!r} is invalid")
    if problems:
        raise CatalogError(f"{where}: " + "; ".join(problems))
    return {key: pack[key] for key in PACK_FIELDS}


def empty_catalog():
    return {"formatVersion": FORMAT_VERSION, "generatedAt": None, "museums": []}


def load(path=DEFAULT_CATALOG):
    """The catalog at `path`, or an empty one if there's no file yet."""
    if not os.path.exists(path):
        return empty_catalog()
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except ValueError as error:
        raise CatalogError(f"{path} isn't valid JSON: {error}")
    if not isinstance(data, dict) or data.get("formatVersion") != FORMAT_VERSION:
        raise CatalogError(f"{path}: expected a catalog with formatVersion {FORMAT_VERSION}")
    if not isinstance(data.get("museums"), list):
        raise CatalogError(f"{path}: museums must be an array")
    museums, seen = [], set()
    for position, obj in enumerate(data["museums"]):
        museum, _ = clean_museum(obj, where=f"{path}: museums[{position}]")
        if museum["id"] in seen:
            raise CatalogError(f"{path}: museum {museum['id']} is listed twice")
        seen.add(museum["id"])
        if obj.get("pack") is not None:
            museum["pack"] = clean_pack(obj["pack"], where=f"{path}: {museum['id']} pack")
        museums.append(museum)
    return {"formatVersion": FORMAT_VERSION, "generatedAt": data.get("generatedAt"), "museums": museums}


def save(catalog, path=DEFAULT_CATALOG):
    """Writes the catalog atomically (a reader never sees half a file), museums sorted by id."""
    museums = []
    for museum in sorted(catalog["museums"], key=lambda m: m["id"]):
        entry = {key: museum[key] for key in MUSEUM_FIELDS if museum.get(key) is not None}
        # "pack": null marks a museum as listed but not downloadable yet ("Coming soon").
        entry["pack"] = clean_pack(museum["pack"], where=f"{museum['id']} pack") if museum.get("pack") else None
        museums.append(entry)
    catalog["museums"] = museums
    catalog["generatedAt"] = utc_timestamp()
    document = {"formatVersion": FORMAT_VERSION, "generatedAt": catalog["generatedAt"], "museums": museums}
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, exist_ok=True)
    handle, temporary = tempfile.mkstemp(prefix=".catalog-", suffix=".json", dir=directory)
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as f:
            json.dump(document, f, ensure_ascii=False, indent=1)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.chmod(temporary, 0o644)
        os.replace(temporary, path)
    except BaseException:
        with contextlib.suppress(FileNotFoundError):
            os.remove(temporary)
        raise


@contextlib.contextmanager
def editing(path=DEFAULT_CATALOG):
    """Load, change and save the catalog, holding a lock so parallel builds don't lose each other's packs.
    It's only written when something changed: a new file means a new upload and ETag, and every
    phone downloading the list again.

        with catalog.editing(path) as c:
            catalog.upsert_museum(c, museum, pack=entry)
    """
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, exist_ok=True)
    with open(os.path.join(directory, "." + os.path.basename(path) + ".lock"), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            catalog = load(path)
            before = copy.deepcopy(catalog)
            yield catalog
            if catalog != before or not os.path.exists(path):
                save(catalog, path)
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


def find(catalog, museum_id):
    return next((m for m in catalog["museums"] if m["id"] == museum_id), None)


_KEEP = object()


def upsert_museum(catalog, museum, pack=_KEEP, overwrite=True):
    """Adds the museum, or updates a listed one: the fields `museum` has replace the listed ones
    (without `overwrite`, they only fill in fields it lacks), and fields `museum` doesn't have are
    kept, so a list without coordinates doesn't erase them. Its pack is kept unless `pack` is given
    (a pack entry, or None for "Coming soon"). Returns "added", "updated" or "unchanged"."""
    museum, _ = clean_museum(museum)
    existing = find(catalog, museum["id"])
    if pack is _KEEP:
        pack = existing.get("pack") if existing else None
    if pack is not None:
        pack = clean_pack(pack, where=f"{museum['id']} pack")
    if existing is None:
        museum["pack"] = pack
        catalog["museums"].append(museum)
        return "added"
    before = dict(existing, pack=existing.get("pack"))
    merged = dict(before)
    for key, value in museum.items():
        if overwrite or key not in merged:
            merged[key] = value
    merged["pack"] = pack
    if merged == before:
        return "unchanged"
    catalog["museums"][catalog["museums"].index(existing)] = merged
    return "updated"


def remove_pack(catalog, museum_id):
    """Lists the museum as "Coming soon" again. Returns the pack entry it had (or None)."""
    museum = find(catalog, museum_id)
    if museum is None:
        raise CatalogError(f"{museum_id} isn't in the catalog")
    pack = museum.get("pack")
    museum["pack"] = None
    return pack


def human_size(size):
    for unit in ("bytes", "KB", "MB", "GB"):
        if size < 1000 or unit == "GB":
            return f"{size} {unit}" if unit == "bytes" else f"{size:.1f} {unit}"
        size /= 1000


def add_museums_command(args):
    try:
        with open(args.museums, encoding="utf-8") as f:
            objects = json.load(f)
    except (OSError, ValueError) as error:
        raise CatalogError(f"can't read {args.museums}: {error}")
    if not isinstance(objects, list):
        raise CatalogError(f"{args.museums}: expected a JSON array of museum.json objects")
    museums, problems, ignored, seen = [], [], {}, set()
    for position, obj in enumerate(objects):
        museum_id = obj.get("id") if isinstance(obj, dict) else None
        if isinstance(museum_id, str):
            if museum_id in seen:
                problems.append(f"[{position}]: {museum_id} is listed twice")
            seen.add(museum_id)
        try:
            museum, unknown = clean_museum(obj, where=f"[{position}]")
        except CatalogError as error:
            problems.append(str(error))
            continue
        for key in unknown:
            ignored[key] = ignored.get(key, 0) + 1
        museums.append(museum)
    if problems:
        shown = problems[:20] + ([f"… and {len(problems) - 20} more"] if len(problems) > 20 else [])
        raise CatalogError(f"{args.museums} has problems, nothing was changed:\n  " + "\n  ".join(shown))
    with editing(args.catalog) as catalog:
        outcomes, kept = [], []
        for museum in museums:
            existing = find(catalog, museum["id"])
            # A museum with a pack keeps its own details, from its pack source's museum.json (every
            # build_pack.py run writes them): the list only fills in what they lack.
            has_pack = bool(existing and existing.get("pack"))
            if has_pack:
                kept.append(museum["id"])
            outcomes.append(upsert_museum(catalog, museum, overwrite=not has_pack))
        with_packs = sum(1 for m in catalog["museums"] if m.get("pack"))
        total = len(catalog["museums"])
    print(f"{outcomes.count('added')} added, {outcomes.count('updated')} updated, {outcomes.count('unchanged')} "
          f"unchanged → {args.catalog} ({total} museums, {with_packs} with a pack)")
    if kept:
        print(f"Kept the details of the museums with a pack (from their museum.json): {', '.join(kept)}")
    if ignored:
        print("Ignored fields the catalog doesn't use: " + ", ".join(f"{k} ({n})" for k, n in sorted(ignored.items())))


def show_command(args):
    catalog = load(args.catalog)
    museums = sorted(catalog["museums"], key=lambda m: m["id"])
    if not museums:
        print(f"{args.catalog}: no museums yet")
        return
    rows = [("id", "name", "pack", "size", "artworks")]
    for museum in museums:
        pack = museum.get("pack")
        if pack:
            rows.append((museum["id"], museum["name"], pack["version"], human_size(pack["size"]), str(pack["artworkCount"])))
        else:
            rows.append((museum["id"], museum["name"], "coming soon", "", ""))
    widths = [max(len(row[column]) for row in rows) for column in range(len(rows[0]))]
    for row in rows:
        print("  ".join(value.ljust(width) for value, width in zip(row, widths)).rstrip())
    with_packs = sum(1 for m in museums if m.get("pack"))
    print(f"\n{len(museums)} museums, {with_packs} with a pack. Generated {catalog.get('generatedAt') or 'never'}.")


def remove_pack_command(args):
    with editing(args.catalog) as catalog:
        pack = remove_pack(catalog, args.museum_id)
    if pack:
        print(f"{args.museum_id} is \"Coming soon\" again (was {pack['version']}). Its files stay in the bucket "
              f"until you delete them: v1/{os.path.dirname(pack['url'])}/")
    else:
        print(f"{args.museum_id} had no pack.")


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--catalog", default=DEFAULT_CATALOG, help="catalog file (default: build/cloud/v1/catalog.json)")
    commands = parser.add_subparsers(dest="command", required=True)
    add = commands.add_parser("add-museums", help="add or update museums from a JSON array of museum.json objects")
    add.add_argument("museums")
    add.set_defaults(run=add_museums_command)
    show = commands.add_parser("show", help="list the museums and their packs")
    show.set_defaults(run=show_command)
    remove = commands.add_parser("remove-pack", help="list a museum as \"Coming soon\" again")
    remove.add_argument("museum_id")
    remove.set_defaults(run=remove_pack_command)
    args = parser.parse_args()
    try:
        args.run(args)
    except CatalogError as error:
        sys.exit(f"error: {error}")


if __name__ == "__main__":
    main()
