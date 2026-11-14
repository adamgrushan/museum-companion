#!/usr/bin/env python3
"""Turn the museum list (research/museums/top-1000-art-museums.csv) into museums.json for the catalog.

  python3 tools/packs/import_museum_list.py research/museums/top-1000-art-museums.csv build/museums.json
  python3 tools/packs/catalog.py add-museums build/museums.json

Writes a JSON array of museum.json objects (docs/cloud-data.md, "Producing museum data"): id, name,
city, country, countryCode and website. The list has no coordinates. Museums appear in the app as
"Coming soon" until their pack is built.

Museum IDs are slugs of the name: lowercase ASCII (accents stripped with Unicode NFKD; other
letters without an ASCII form are dropped), anything else becomes "-", runs collapsed and trimmed.
In list order (by rank), a slug already taken gets "-<city slug>", and if that's taken too,
"-<wikidata id>": the most visited museum keeps the plain name ("museum-of-modern-art" is MoMA).

An ID is part of every artwork's ID on visitors' phones once the museum's pack is published, so it
must never change after that. Until then an ID can change with the list (a renamed museum, or a new
one ranked above it with the same name). PUBLISHED pins the IDs of museums whose packs are
published, by Wikidata ID: add a museum there when its first pack is published.
"""

import argparse
import csv
import json
import os
import re
import sys
import unicodedata

import catalog

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Wikidata ID → museum ID, for every museum with a published pack. These never change.
PUBLISHED = {
    "Q190804": "rijksmuseum",
    "Q224124": "van-gogh-museum",
}

# The list's country names that aren't the name used for the country's other museums.
COUNTRY_NAMES = {
    "People's Republic of China": "China",
    "Wales": "United Kingdom",
}

# ISO 3166-1 alpha-2 codes for the list's countries (after COUNTRY_NAMES). Kosovo has no ISO code;
# XK is the code in common use (CLDR, the EU). A country missing here is listed without a code.
COUNTRY_CODES = {
    "Afghanistan": "AF", "Albania": "AL", "Algeria": "DZ", "Argentina": "AR", "Armenia": "AM",
    "Australia": "AU", "Austria": "AT", "Azerbaijan": "AZ", "Belarus": "BY", "Belgium": "BE",
    "Bosnia and Herzegovina": "BA", "Brazil": "BR", "Bulgaria": "BG", "Cambodia": "KH", "Canada": "CA",
    "Chile": "CL", "China": "CN", "Colombia": "CO", "Croatia": "HR", "Cuba": "CU", "Czech Republic": "CZ",
    "Denmark": "DK", "Egypt": "EG", "Estonia": "EE", "Faroe Islands": "FO", "Finland": "FI", "France": "FR",
    "Georgia": "GE", "Germany": "DE", "Greece": "GR", "Hungary": "HU", "Iceland": "IS", "India": "IN",
    "Indonesia": "ID", "Iran": "IR", "Ireland": "IE", "Israel": "IL", "Italy": "IT", "Japan": "JP",
    "Jordan": "JO", "Kazakhstan": "KZ", "Kosovo": "XK", "Latvia": "LV", "Lebanon": "LB",
    "Liechtenstein": "LI", "Lithuania": "LT", "Luxembourg": "LU", "Malaysia": "MY", "Malta": "MT",
    "Mexico": "MX", "Moldova": "MD", "Mongolia": "MN", "Morocco": "MA", "Netherlands": "NL",
    "New Zealand": "NZ", "Nigeria": "NG", "North Korea": "KP", "North Macedonia": "MK", "Norway": "NO",
    "Pakistan": "PK", "Paraguay": "PY", "Peru": "PE", "Poland": "PL", "Portugal": "PT", "Puerto Rico": "PR",
    "Qatar": "QA", "Romania": "RO", "Russia": "RU", "Rwanda": "RW", "Senegal": "SN", "Serbia": "RS",
    "Singapore": "SG", "Slovakia": "SK", "Slovenia": "SI", "South Africa": "ZA", "South Korea": "KR",
    "Spain": "ES", "Sweden": "SE", "Switzerland": "CH", "Taiwan": "TW", "Thailand": "TH", "Turkey": "TR",
    "Ukraine": "UA", "United Arab Emirates": "AE", "United Kingdom": "GB", "United States": "US",
    "Uruguay": "UY", "Uzbekistan": "UZ", "Vatican City": "VA", "Venezuela": "VE", "Vietnam": "VN",
}

COLUMNS = ("Rank", "Museum", "City", "Country", "Website", "Wikidata")
WIKIDATA_ID = re.compile(r"^Q[1-9][0-9]*$")


def slug(text):
    """"Musée d'Orsay" → "musee-d-orsay"."""
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")


def web_address(text):
    """The website if it's an http(s) address, else None (the app only opens web links)."""
    text = text.strip()
    return text if re.match(r"^https?://[^/\s]+", text, re.IGNORECASE) else None


def read_list(path):
    """The CSV's rows in rank order, checked: [(row number, row)]."""
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        missing = [column for column in COLUMNS if column not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"{path} has no column {', '.join(missing)} (columns: {reader.fieldnames})")
        # Every value trimmed; a short row's missing cells are empty.
        rows = [(line, {column: (value or "").strip() for column, value in row.items() if column})
                for line, row in enumerate(reader, start=2)]
    problems = []
    for line, row in rows:
        if not row["Museum"]:
            problems.append(f"line {line}: no museum name")
        if not WIKIDATA_ID.match(row["Wikidata"]):
            problems.append(f"line {line} ({row['Museum']}): Wikidata {row['Wikidata']!r} isn't a Wikidata ID")
        if not row["Rank"].isdigit():
            problems.append(f"line {line} ({row['Museum']}): rank {row['Rank']!r} isn't a number")
    wikidata = [row["Wikidata"] for _, row in rows]
    problems += [f"Wikidata {q} is listed twice" for q in sorted({q for q in wikidata if wikidata.count(q) > 1})]
    if problems:
        raise ValueError(f"{path} has {len(problems)} problem(s):\n  " + "\n  ".join(problems[:20]))
    return sorted(rows, key=lambda item: int(item[1]["Rank"]))


def museum_ids(rows):
    """{Wikidata ID: museum ID} for the rows, in rank order, and notes on IDs that aren't just the name."""
    ids, notes = dict(PUBLISHED), []
    taken = set(PUBLISHED.values())
    for _, row in rows:
        q, name = row["Wikidata"], row["Museum"]
        base, city = slug(name), slug(row["City"])
        if q in PUBLISHED:
            if base != PUBLISHED[q]:
                notes.append(f"{name}: keeps its published ID {PUBLISHED[q]}")
            continue
        if not base:
            museum_id = q.lower()  # no ASCII letters in the name at all
            notes.append(f"{name}: {museum_id}, its Wikidata ID (the name has no ASCII letters)")
        else:
            candidates = [base] + ([f"{base}-{city}"] if city else [])
            museum_id = next((c for c in candidates if c not in taken), f"{candidates[-1]}-{q.lower()}")
            if museum_id != base:
                notes.append(f"{name} ({row['City']}): {museum_id}, since {base} is taken")
        if museum_id in taken:
            raise ValueError(f"{name}: can't make an unused ID (tried up to {museum_id})")
        dropped = [ch for ch in unicodedata.normalize("NFKD", name)
                   if ord(ch) > 127 and not unicodedata.combining(ch) and ch.isalnum()]
        if dropped:
            notes.append(f"{name}: {museum_id} (no ASCII form for {''.join(dropped)}, left out)")
        ids[q] = museum_id
        taken.add(museum_id)
    return ids, notes


def convert(rows):
    ids, notes = museum_ids(rows)
    museums = []
    for _, row in rows:
        country = COUNTRY_NAMES.get(row["Country"], row["Country"])
        museum = {
            "id": ids[row["Wikidata"]],
            "name": row["Museum"],
            "city": row["City"] or None,
            "country": country or None,
            "countryCode": COUNTRY_CODES.get(country),
            "website": web_address(row["Website"]),
        }
        if country and country not in COUNTRY_CODES:
            notes.append(f"{museum['name']}: no country code for {country}")
        # The same checks the catalog makes, so add-museums takes the file as it is.
        museum, _ = catalog.clean_museum({key: value for key, value in museum.items() if value is not None},
                                         where=museum["name"])
        museums.append(museum)
    return museums, notes


def check_published(museums, catalog_path):
    """Museums with a pack in the catalog that the list doesn't name: they'd stay listed, and the
    list's copy would be added beside them under another ID."""
    if not os.path.exists(catalog_path):
        return []
    produced = {museum["id"] for museum in museums}
    return [m["id"] for m in catalog.load(catalog_path)["museums"] if m.get("pack") and m["id"] not in produced]


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("csv", help="the museum list, e.g. research/museums/top-1000-art-museums.csv")
    parser.add_argument("output", help="the museums.json to write, e.g. build/museums.json")
    parser.add_argument("--catalog", default=catalog.DEFAULT_CATALOG,
                        help="the catalog whose packs must keep their museums' IDs (default: build/cloud/v1/catalog.json)")
    args = parser.parse_args()
    try:
        rows = read_list(args.csv)
        museums, notes = convert(rows)
        unnamed = check_published(museums, args.catalog)
    except (OSError, ValueError, catalog.CatalogError) as error:
        sys.exit(f"error: {error}")
    if unnamed:
        sys.exit(f"error: these museums have a pack in {args.catalog} but the list doesn't give their ID: "
                 f"{', '.join(unnamed)}. Add their Wikidata IDs to PUBLISHED in {os.path.basename(__file__)}.")

    os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(museums, f, ensure_ascii=False, indent=1)
        f.write("\n")
    for note in notes:
        print(f"note: {note}")
    coded = sum(1 for museum in museums if "countryCode" in museum)
    print(f"{len(museums)} museums ({coded} with a country code, {sum('website' in m for m in museums)} with a website)"
          f" → {args.output}")
    print(f"Next: python3 tools/packs/catalog.py add-museums {args.output}")


if __name__ == "__main__":
    main()
