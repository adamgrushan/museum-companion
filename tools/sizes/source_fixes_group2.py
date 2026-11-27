#!/usr/bin/env python3
"""Size fixes for one group of museum downloads, from data already on disk: writes
build/sizes/source-fixes/<museum-id>.json, {"<museum-id>/<object id>": [height_cm, width_cm]}, holding only
the works whose size as the app reads `details` (build_corrections.read_size) should change.

- museo-d-arte-antica, museo-del-novecento (tools/sources/lombardia.py): the catalogue gives width × height, or
  width × depth × height. Recomputed from the cached record pages with lombardia.height_first, except where the
  work's own image is clearly the other way round (the record isn't in that order).
- The rest: single works whose museum data has a unit typo (mm entered as cm, "14 m" for 14 cm), or whose text
  the app reads as a size over 8 m that it isn't. Each was checked by hand against the record and its image
  (FIXES below). Works that are really that large (installations, outdoor sculpture, the Met's Buddha mural) are left as they are.

    python3 tools/sizes/source_fixes_group2.py [--sources build/pack-sources] [--raw data/sources]
                                               [--out build/sizes/source-fixes]
"""
import argparse, json, os, sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "sources"))
from build_corrections import close, read_size  # noqa: E402
from common import details_line  # noqa: E402
from lombardia import height_first  # noqa: E402

LOMBARDIA = ("museo-d-arte-antica", "museo-del-novecento")
# Lombardia records in another order that the rule would get wrong, with no way to tell the true size:
# "888 cm x 143 cm ; 700 cm ; 350 cm (altezza fino all'imposta compresa)".
LOMBARDIA_UNCLEAR = {"B0310-00016"}

# (height, width) in cm, by museum and object number.
FIXES = {
    # museumdigital.py: "m" for cm at the source.
    "august-kestner-museum": {"WM XXI 60": (29.99, 14), "1894.19": (6, 29.64)},
    # kid.py: millimeters entered as centimeters at the source (the artist's other prints are in mm; the
    # images' proportions match).
    "bornholm-art-museum": {"350x97": (69.5, 99.5), "350x98": (69.5, 95), "350x96": (48.5, 74), "350x95": (48, 38.5),
                            "350x102": (32, 44), "350x94": (24.5, 30)},
    "vejen-art-museum": {
        "02697": (80.5, 58.8), "02726 b": (51.5, 51.5), "00587": (37.2, 24.1), "02561 1": (9.2, 14.8),
        "02620 a": (24.6, 34.5), "02620 b": (19.4, 27.5), "02620 c": (22.3, 29.7), "02620 d": (23.4, 32.2),
        "02620 e": (24.7, 33.6), "02620 f": (32, 38.6), "02620 g": (17.4, 25.8),
        "01517 55": (19, 29.3), "01517 64": (20.2, 25), "01517 65": (23.6, 38.5),
        "01141 007": (35.2, 23.7), "01141 014": (28.5, 20.7), "01141 189": (16.5, 13.4), "01101": (43.2, 36.7)},
    # upm.py: "m" for cm at the source.
    "museum-of-decorative-arts-in-prague": {"CZE:UPM.93691": (220, 42), "CZE:UPM.84637_4": (21, 30)},
    # limis.py: a year ("2023 m.") read as meters; "100,5 m" for cm; a watercolor's "397 cm" for 39.7.
    "m-k-ciurlionis-national-art-museum": {"ČDM Npt 1207": (18, 10), "ČDM Mt 5493": (121, 100.5),
                                           "ČDM Mt 649": (52, 39.7)},
    # reykjavik.py: "186 m" for cm; mm (or a lost decimal point) entered as cm.
    "reykjavik-art-museum": {"LR 90746": (186, 70), "LR 96948": (49.9, 28.3), "LR 106587": (105.5, 65),
                             "LR 106577": (29.8, 23.8), "LR 91090": (87.8, 61.7)},
    # navigart.py: a 76 × 112 cm BFK Rives sheet entered as "1116 x 76 cm".
    "musee-d-art-contemporain-du-val-de-marne": {"2021-2467": (111.6, 76)},
    # Read over 8 m from the wrong numbers (a room size, a rope's length, the each/overall order): the work's own size.
    "kunstmuseum-wolfsburg": {"Inv. 1997/03": (134, 96), "Inv. 1993/08": (95, 338)},
    "mudam": {"mudam-484663": (90, 5475), "mudam-484263": (33, 4620)},
    "national-gallery-of-art": {"2005.87.1": (853.4, 1981.2), "1994.39.1": (304.8, 411.48)},
    "21st-century-museum-of-contemporary-art": {"jmapps-118": (144, 561)},
    "aargau-house-of-art": {"aargau-das-gemeinsame-ziel-vorbeiziehender-formen": (360, 260)},
    "m": {"2016.306": (43.6, 29.6)},
    "the-cloisters": {"25.120.177": (32.7, 25.7)},
    "museo-d-arte-contemporanea-del-castello-di-rivoli": {"rivoli-119515": (150, 1650)},
    "museum-of-modern-art": {"666.1959.a-c": (200, 1276)},
}


def works_of(sources, museum):
    data = json.load(open(os.path.join(sources, museum, "artworks.json"), encoding="utf-8"))
    return data["artworks"] if isinstance(data, dict) else data


def shape(path):
    """"tall" or "wide" when an image is clearly one or the other, else None."""
    try:
        width, height = Image.open(path).size
    except Exception:
        return None
    return "tall" if height > 1.25 * width else "wide" if width > 1.25 * height else None


def shape_of(size):
    return None if not size else "tall" if size[0] > 1.25 * size[1] else "wide" if size[1] > 1.25 * size[0] else None


def lombardia(sources, raw, museum):
    fixes, kept = {}, 0
    for work in works_of(sources, museum):
        with open(os.path.join(raw, museum, "cache", "works", work["id"] + ".json"), encoding="utf-8") as f:
            r = json.load(f)
        _, now = read_size(work.get("details"))
        _, new = read_size(details_line(r.get("Tipologia"), r.get("Materia e tecnica"), height_first(r.get("Misure"))))
        if not new or close(new, now) or work["id"] in LOMBARDIA_UNCLEAR:
            continue
        image = shape(os.path.join(sources, museum, work["image"])) if work.get("image") else None
        if image and shape_of(new) not in (None, image):
            kept += 1  # the image disagrees: this record isn't in the catalogue's usual order
            continue
        fixes[work["id"]] = new
    return fixes, kept


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--sources", default="build/pack-sources")
    parser.add_argument("--raw", default="data/sources")
    parser.add_argument("--out", default="build/sizes/source-fixes")
    args = parser.parse_args()
    os.makedirs(args.out, exist_ok=True)
    for museum in sorted(set(FIXES) | set(LOMBARDIA)):
        kept = 0
        if museum in LOMBARDIA:
            fixes, kept = lombardia(args.sources, args.raw, museum)
        else:
            fixes = FIXES[museum]
        current = {w["id"]: read_size(w.get("details"))[1] for w in works_of(args.sources, museum)}
        out, examples = {}, []
        for object_id, new in fixes.items():
            if object_id not in current:
                print(f"  {museum}/{object_id}: not in the download", file=sys.stderr)
                continue
            if close(new, current[object_id]):
                continue
            out[f"{museum}/{object_id}"] = [round(new[0], 2), round(new[1], 2)]
            if len(examples) < 2:
                examples.append(f"{object_id}: {current[object_id]} → {tuple(out[f'{museum}/{object_id}'])}")
        path = os.path.join(args.out, museum + ".json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=1, sort_keys=True)
            f.write("\n")
        note = f", {kept} left as they are (their image disagrees)" if kept else ""
        print(f"{museum}: {len(out)} fixes{note}; e.g. {'; '.join(examples)}")


if __name__ == "__main__":
    sys.exit(main())
