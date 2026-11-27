#!/usr/bin/env python3
"""Build the size corrections the app applies over the museum downloads (build/cloud/v1/sizes.json).

For each work in build/pack-sources, its size as the app reads it today (from `details`, with the
app's rule that a side over 20 m is millimeters) is compared with, in this order:
  1. a fix from the museum's own data (build/sizes/source-fixes/<museum-id>.json, where a source
     script read units wrong),
  2. its Wikidata size found by inventory number (build/sizes/inventory-sizes.json,
     tools/sizes/fetch_inventory_sizes.py), for a work with no size,
  3. its Wikidata size by Wikidata ID (build/sizes/wikidata-sizes.json, tools/sizes/fetch_wikidata_sizes.py),
     for a work with no size, or, when the museum's download was built from Wikidata (whose sizes were
     all read as centimeters), when the two differ by twice or more and the new one isn't a miniature;
     a museum's own size gives way to Wikidata's only when it's impossible and Wikidata's isn't.
Only sizes that differ from what the app shows today are written, keyed by artwork ID
("<museum-id>/<object number>"). Prints what changed, with examples.

    python3 tools/sizes/build_corrections.py [--sources build/pack-sources] [--sizes build/sizes]
                                             [--out build/cloud/v1/sizes.json]
"""
import argparse, collections, datetime, json, os, re, sys

# The app's reader (TombstoneLabel.readDetails): the first group of measurements ("197 × 80 cm",
# "60 x 45 x 3 cm", "H144×W561cm"), its unit applying to every number without one, else the first
# two measurements with units.
LABEL = re.compile(r"(?i)\b(?:height|width|depth|length|thickness|diameter|hoogte|breedte|diepte|hauteur|largeur|profondeur|höhe|breite|tiefe|højde|bredde|dybde|altezza|larghezza|profondità|h|w|d|b|t|l|p|ø|φ)\s*[:.]?\s*(?=\d)")
THOUSANDS = re.compile(r"(\d)['’](\d{3})\b")  # "1'150 cm"
GROUP = re.compile(r"(\d+(?:[.,]\d+)?)\s*(cm|mm|m)?\s*[x×X]\s*(\d+(?:[.,]\d+)?)\s*(cm|mm|m)?"
                   r"(?:\s*[x×X]\s*(\d+(?:[.,]\d+)?)\s*(cm|mm|m)?)?\b")
MEASUREMENT = re.compile(r"(\d+(?:[.,]\d+)?)\s*(cm|mm|m)\b")


def centimeters(value, unit):
    number = float(value.replace(",", "."))
    return number / 10 if unit == "mm" else number * 100 if unit == "m" else number


def read_size(details):
    """(height, width) in cm as the app reads `details`, before and after its 20 m rule."""
    text = LABEL.sub("", THOUSANDS.sub(r"\1\2", details or ""))
    numbers = []
    group = next((g for g in GROUP.finditer(text) if g.group(6) or g.group(4) or g.group(2)), None)
    unit = group and (group.group(6) or group.group(4) or group.group(2))
    if unit:
        first = group.group(2) or group.group(4) or unit
        second = group.group(4) or group.group(6) or unit
        numbers = [centimeters(group.group(1), first), centimeters(group.group(3), second)]
    else:
        numbers = [centimeters(v, u) for v, u in MEASUREMENT.findall(text)[:2]]
    if len(numbers) != 2 or min(numbers) <= 0:
        return None, None
    raw = tuple(numbers)
    shown = tuple(n / 10 for n in raw) if max(raw) > 2000 else raw
    return raw, shown


def plausible(size):
    """A size a painting or object could have: no side under 3 cm or over 8 m."""
    return size is not None and min(size) >= 3 and max(size) <= 800


def possible(size):
    """A size anything on a museum's list could have, if huge (Racławice Panorama: 15 x 114 m). Wikidata
    has a few values in the wrong unit itself (The Phillips Collection's small paintings in mm, 7.3e18 cm)."""
    return size is not None and min(size) >= 2 and max(size) <= 15000


def close(a, b):
    return a is not None and b is not None and all(abs(x - y) <= 0.5 for x, y in zip(a, b))


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--sources", default="build/pack-sources")
    parser.add_argument("--sizes", default="build/sizes")
    parser.add_argument("--out", default="build/cloud/v1/sizes.json")
    args = parser.parse_args()
    wikidata = json.load(open(os.path.join(args.sizes, "wikidata-sizes.json"), encoding="utf-8"))
    inventory_path = os.path.join(args.sizes, "inventory-sizes.json")
    inventory = json.load(open(inventory_path, encoding="utf-8")) if os.path.exists(inventory_path) else {}
    source_fixes = {}
    fixes_folder = os.path.join(args.sizes, "source-fixes")
    if os.path.isdir(fixes_folder):
        for name in sorted(os.listdir(fixes_folder)):
            if name.endswith(".json"):
                source_fixes.update(json.load(open(os.path.join(fixes_folder, name), encoding="utf-8")))

    corrections, counts, examples = {}, collections.Counter(), collections.defaultdict(list)
    still_huge = collections.Counter()
    for museum in sorted(os.listdir(args.sources)):
        path = os.path.join(args.sources, museum, "artworks.json")
        if not os.path.exists(path):
            continue
        info_path = os.path.join(args.sources, museum, "museum.json")
        museum_id = json.load(open(info_path, encoding="utf-8")).get("id", museum) if os.path.exists(info_path) else museum
        data = json.load(open(path, encoding="utf-8"))
        works = data["artworks"] if isinstance(data, dict) else data
        from_wikidata = any((w.get("imageURL") or "").startswith("https://commons.wikimedia.org/wiki/File:") for w in works[:5])
        for work in works:
            raw, shown = read_size(work.get("details"))
            key = f"{museum_id}/{work['id']}"
            known = wikidata.get(work.get("wikidataID") or "")
            known = tuple(known) if known and possible(known) else None
            new, why = None, None
            if key in source_fixes:
                new, why = tuple(source_fixes[key]), "source"
            elif shown is None and key in inventory:
                new, why = tuple(inventory[key]), "inventory"
            elif known:
                ratio = max(max(raw) / max(known), max(known) / max(raw)) if shown else None
                if shown is None:
                    new, why = known, "added"
                elif from_wikidata and ratio >= 2 and (max(known) > max(shown) or min(known) >= 10):
                    # A unit read wrong (mm, m, inches as cm), not one of several statements
                    # (canvas, frame) picked differently. Never down to a miniature: whole museums'
                    # paintings are in Wikidata in mm that are really cm (Art Gallery of South
                    # Australia, The Phillips Collection), and a few true miniatures stay too big.
                    new, why = known, "unit"
                elif not from_wikidata and not plausible(shown) and plausible(known):
                    # The museum's own size is usually right; Wikidata replaces it only when it can't be.
                    new, why = known, "disagreed"
            if new and not close(new, shown):
                corrections[key] = [round(new[0], 2), round(new[1], 2)]
                counts[why] += 1
                if len(examples[why]) < 6:
                    examples[why].append((museum_id, work.get("title", "")[:38], shown, new))
            final = new or shown
            if final and max(final) > 800:
                still_huge[museum_id] += 1

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    document = {"formatVersion": 1, "generatedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
                "sizes": corrections}
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(document, f, separators=(",", ":"), sort_keys=True)
    print(f"{len(corrections)} corrections → {args.out} ({os.path.getsize(args.out) / 1e6:.1f} MB)")
    labels = {"unit": "fixed (Wikidata museum, unit read wrong)", "added": "added (no size before)",
              "disagreed": "replaced (museum's own size implausible, Wikidata's plausible)",
              "source": "fixed from the museum's own data (source script read units wrong)",
              "inventory": "added by inventory number (no size, no Wikidata ID before)"}
    for why, label in labels.items():
        print(f"  {counts[why]:6d} {label}")
        for museum_id, title, old, new in examples[why]:
            print(f"           {museum_id}: {title} — {old} → {new}")
    print(f"Still over 8 m after corrections: {sum(still_huge.values())} works; most in {still_huge.most_common(5)}")


if __name__ == "__main__":
    sys.exit(main())
