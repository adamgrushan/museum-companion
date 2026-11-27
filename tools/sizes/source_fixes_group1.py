#!/usr/bin/env python3
"""Size fixes for the museums of smb.py, cbl.py, smak.py, louvre.py, nsu.py and vam.py, from data already on disk.

Each work's details line is rebuilt from the download's cached raw data (data/sources/<museum-id>/cache) with the
fixed source script's own functions, and read the way the app reads it (build_corrections.read_size, the app's
TombstoneLabel.readDetails). A work is written when that size differs from what the app shows today (which also turns a side
over 20 m into millimeters, so genuinely long scrolls and installations get their real size back). When the fixed
script reads a flat work differently (SMB's sheet, picture, mount or photo plate sizes: FLAT), two checks use its
image, which is on disk too (a photo of an object says little about its shape, so objects get neither):
  - when the new size is the image turned a quarter (height and width swapped against the image's shape, within
    20%), height and width are swapped: SMB gives a photo plate's format ("13 x 18 cm") whichever way it's held;
  - when today's size fits the image's shape and the new one doesn't, the work is left alone.
And any new size under 3 m that is more than 5 times off the image's shape, either way round, is left out: the photo
doesn't show what was measured (a coin's diameter x thickness, a plate's height x diameter seen from above, a base).
A few works whose museum record has a typo are set by hand in OVERRIDES, with the reason (None: unknowable, left out).

Writes {"<museum-id>/<object id>": [height_cm, width_cm]} per museum to build/sizes/source-fixes/<museum-id>.json.
Run from the main checkout (where build/ and data/ are):

    python3 <worktree>/tools/sizes/source_fixes_group1.py [museum-id ...]
"""
import argparse, collections, glob, json, math, os, re, struct, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sources"))
import louvre, nsu, smak, smb, vam  # noqa: E402  (the fixed source scripts; importing them fetches nothing)
from common import clean, details_line  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_corrections import read_size  # noqa: E402  (the app's reader)

ASKED = ["museum-of-asian-art", "neue-nationalgalerie", "chester-beatty-library", "stedelijk-museum-voor-actuele-kunst",
         "louvre-museum", "museum-of-art-fort-lauderdale", "victoria-and-albert-museum"]
EXTRA = ["gemaldegalerie-berlin", "alte-nationalgalerie", "hamburger-bahnhof", "bode-museum", "altes-museum",
         "louvre-lens"]
MEASUREMENT = re.compile(r"(\d+(?:[.,]\d+)?)\s*(cm|mm|m)\b")
FLAT = re.compile(r"Plattengröße|Blattmaß|Bildmaß|Lichtmaß|Passepartout|aufgeschlagen|Bildfläche|Bildformat|Kartonformat")

# Museum records with a typo or a layout the scripts can't know; [height, width] in cm.
SPREAD = [49.0, 50.0]  # two fold pages of 24.5 x 50 cm, one above the other, as the photos show them
OVERRIDES = {
    "museum-of-asian-art": {"II 650 121r-122r": ([47.0, 52.0], "two fold pages; this record gives the page as 52 x 23.5 cm")},
    "alte-nationalgalerie": {"A II 214": ([112.0, 131.5], "'112 x 1315 cm': the photo is 112 x 131.5")},
    "altes-museum": {"Misc. 6322, 215": (None, "a spoon handle 'von 2702 cm x 11,6 cm': unknowable")},
    "louvre-museum": {"RF 1551": ([29.0, 33.0], "the record says 29 m x 33 m; it's a wax model in a showcase: cm")},
    "museum-of-art-fort-lauderdale": {
        "ARC2019.15": ([28.58, 21.91], "a book: 11.25 in x 8625 in is 8.625 in"),
        "2021.31.463": ([35.56, 27.94], "an RC print: 14 m x 11 in is 14 in"),
        "2021.31.955": ([20.32, 25.4], "an RC print: 8 m x 10 in is 8 in"),
        "91.32.66": ([35.08, 30.48], "a ceramic plaque measured lying flat (thickness first); its face, as photographed"),
        "91.32.35": ([31.75, 29.85], "a ceramic plaque measured lying flat (thickness first); its face, as photographed"),
        "91.32.31": ([20.32, 20.0], "a ceramic plaque measured lying flat (thickness first); its face, as photographed"),
        "PG2012.1.85": ([59.37, 45.72], "Object: 23.375 in x 18 cm is 18 in (the sight size agrees)"),
        "2013.4": ([81.28, 66.04], "its Object size: the framed size's '32.25 cm' is inches, and the photo is unframed"),
        "C80.101": (None, "'.25 in x 8 in' for a tall carved figure: the height is a typo, and unknowable"),
    },
    "stedelijk-museum-voor-actuele-kunst": {"S.M.A.K. 1048": ([600.0, 2700.0], "an airship: width 27 m, diameter 6 m")},
    "victoria-and-albert-museum": {
        "377-1888": ([34.29, 45.09], "the panel is 13.5 x 17.75 in; the frame's '642 cm' is 642 mm"),
        "A.46-1914": ([32.5, 33.0], "two parts: the first height (2.5 cm, with width 36) is its base"),
    },
}


def read(details):
    """The size the app reads, before its rule that a side over 20 m is millimeters."""
    size = read_size(details)[0]
    return list(size) if size else None


def shown(details):
    """The size the app shows today: with its rule that a side over 20 m is millimeters."""
    size = read_size(details)[1]
    return list(size) if size else None


def jpeg_size(path):
    """(width, height) from a JPEG's header."""
    try:
        with open(path, "rb") as f:
            data = f.read(400000)
    except OSError:
        return None
    i = 2
    while i < len(data) - 9:
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            height, width = struct.unpack(">HH", data[i + 5:i + 9])
            return width, height
        if marker == 0xD8 or 0xD0 <= marker <= 0xD7 or marker == 0x01:
            i += 2
            continue
        i += 2 + struct.unpack(">H", data[i + 2:i + 4])[0]
    return None


def fit(size, image):
    """'match', 'swapped' or 'no' for a size against the image's shape (within 20%), or None."""
    if not size or not image:
        return None
    ratio, image_ratio = size[0] / size[1], image[1] / image[0]
    if abs(math.log(ratio / image_ratio)) < 0.2:
        return "match"
    return "swapped" if abs(math.log(1 / ratio / image_ratio)) < 0.2 else "no"


class Rebuild:
    """Each museum's details line, rebuilt from its cached raw data with the fixed script."""

    def __init__(self, data):
        self.data, self.vam = data, None

    def __call__(self, museum, work):
        cache = os.path.join(self.data, museum, "cache")
        url = work.get("url") or ""
        if museum in smb.MUSEUMS:
            path = os.path.join(cache, "obj", url.rsplit("/", 1)[1] + ".json")
            return (smb.record({}, json.load(open(path, encoding="utf-8")))[1]["details"] or "") if os.path.exists(path) else None
        if museum == "stedelijk-museum-voor-actuele-kunst":
            name = re.sub(r"[^A-Za-z0-9._-]+", "_", "work-" + url.rsplit("/", 1)[1])[:180]
            path = os.path.join(cache, "pages", name + ".html")
            return (smak.parse(url, open(path, encoding="utf-8").read())[1]["details"] or "") if os.path.exists(path) else None
        if museum in louvre.IDS:
            ark = url.rsplit("/cl", 1)[1]
            path = os.path.join(self.data, "louvre-museum", "cache", "objects", ark + ".json")  # one cache for both
            record = louvre.record(json.load(open(path, encoding="utf-8")), {"ark": ark, "sculpture": False}) if os.path.exists(path) else None
            return None if record is None else record["details"] or ""
        if museum == nsu.MUSEUM_ID:
            path = os.path.join(cache, "rec", re.search(r"[?&]id=(\d+)", url).group(1) + ".json")
            if not os.path.exists(path):
                return None
            rec = json.load(open(path, encoding="utf-8"))
            return details_line(rec.get("medium"), nsu.metric_after(rec.get("dimensions")), rec.get("credit")) or ""
        if museum == vam.MUSEUM_ID:
            if self.vam is None:
                self.vam = {}
                for path in glob.glob(os.path.join(cache, "*.json")):
                    for r in json.load(open(path, encoding="utf-8")).get("records") or []:
                        self.vam[r["systemNumber"]] = r
            r = self.vam.get(url.rstrip("/").rsplit("/", 1)[1])
            return None if r is None else details_line(clean(r.get("materialsAndTechniques")),
                                                       vam.dimensions(r) or clean(r.get("dimensionsNote"))) or ""
        return work.get("details")  # chester-beatty-library: cbl.py writes the museum's dimensions as they are


def fixes(museum, sources, rebuild, counts, examples):
    folder = os.path.join(sources, museum)
    data = json.load(open(os.path.join(folder, "artworks.json"), encoding="utf-8"))
    out = {}
    for work in data["artworks"] if isinstance(data, dict) else data:
        old = shown(work.get("details"))
        override, image = OVERRIDES.get(museum, {}).get(work["id"]), None
        if override:
            new, why = override
        elif museum == "museum-of-asian-art" and re.match(r"II 650 \d+[rv]-\d+[rv]$", work["id"]):
            new, why, override = SPREAD, "spread", True
        else:
            details = rebuild(museum, work)
            if details is None:
                counts["no cached record"] += 1
                continue
            new, why = read(details), "rebuilt"
            image = jpeg_size(os.path.join(folder, work.get("image") or ""))
            first = MEASUREMENT.search(details)
            label = details[:first.start()].rsplit(";", 1)[-1] if first else ""
            if new != read(work.get("details")) and FLAT.search(label):  # a flat work the fixed script reads differently
                if fit(new, image) == "swapped":
                    new, why = [new[1], new[0]], "turned to the image"
                if fit(old, image) == "match" and fit(new, image) != "match":
                    counts["kept: today's size fits the image, the new one doesn't"] += 1
                    continue
        if not new:
            continue
        new = [round(n, 2) for n in new]
        if old and all(abs(a - b) <= 0.01 for a, b in zip(old, new)):
            continue
        if not override and image and max(new) < 300 and min(
                abs(math.log(new[0] / new[1] * image[0] / image[1])),
                abs(math.log(new[1] / new[0] * image[0] / image[1]))) > math.log(5):
            counts["left out: over 5 times off the image's shape"] += 1
            continue
        out[f"{museum}/{work['id']}"] = new
        kind = ("new size" if not old else "over 8 m before" if max(old) > 800 or max(read(work.get("details"))) > 800
                else "changed")
        counts[kind] += 1
        counts[why] += 1
        if len(examples[kind]) < 3:
            examples[kind].append(f"{work['id']}: {old and [round(n, 2) for n in old]} -> {new}")
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("museums", nargs="*", default=ASKED + EXTRA)
    parser.add_argument("--sources", default="build/pack-sources")
    parser.add_argument("--data", default="data/sources")
    parser.add_argument("--out", default="build/sizes")
    args = parser.parse_args()
    rebuild = Rebuild(args.data)
    for museum in args.museums:
        if not os.path.exists(os.path.join(args.sources, museum, "artworks.json")):
            print(f"{museum}: no pack source")
            continue
        counts, examples = collections.Counter(), collections.defaultdict(list)
        out = fixes(museum, args.sources, rebuild, counts, examples)
        folder = os.path.join(args.out, "source-fixes")
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, museum + ".json"), "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=1, sort_keys=True)
            f.write("\n")
        print(f"{museum}: {len(out)} fixes -> {os.path.join(folder, museum + '.json')}  {dict(counts)}")
        for kind, lines in examples.items():
            print(f"  {kind}: " + "; ".join(lines))


if __name__ == "__main__":
    main()
