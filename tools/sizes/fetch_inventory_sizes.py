#!/usr/bin/env python3
"""Find sizes on Wikidata for pack works that have neither a size nor a Wikidata ID, by inventory number.

For each museum in build/pack-sources with such works (no Wikidata ID, and `details` without two
measurements), its collections on Wikidata are the museum's item (research/museums/museums.json),
any collection that a quarter or more of the works located at the museum (P276) belong to, and any
collection that is part of the museum (P361). Their works' inventory numbers (P217, the statement
qualified with that collection, or with none) are listed, a part at a time for large collections,
or, for collections far larger than the few works a museum needs, looked up number by number.
A pack work's object ID is matched to an inventory number exactly, then ignoring case and
separators ("SK-A-2344" = "SK A 2344"), then without a leading "Inv."/"Cat.", and only when the
number belongs to that one work on each side. The matched items' heights and widths (P2048, P2049,
with units; tools/sizes/fetch_wikidata_sizes.py's query) are converted to centimeters.

Each size is then checked against the museum's own record. Many works counted as having no size do
give one in a form the app can't read ("Höhe x Breite: 93,5 x 140,5 cm", "H. 22.5, l. 14"): a
Wikidata size unlike it is dropped, and so is every match from a collection whose sizes mostly
aren't like the museum's (another numbering that happens to share numbers). A work with no such
size keeps its match only when its title shares a word with one of the item's labels.

Writes build/sizes/inventory-sizes.json, {"<museum-id>/<object id>": [height_cm, width_cm]}, less any
size with a side under 1 cm or over 2000 cm, and build/sizes/inventory-matches.json: for each museum,
its collections and counts, and for each work, the item and number it was matched to, by which
rule, how it was checked, and why it was dropped, if it was. Every answer is cached in build/sizes/inventory/,
so a run that stops carries on where it left off. One query a second at most, never in parallel.

    python3 tools/sizes/fetch_inventory_sizes.py [--sources build/pack-sources] [--out build/sizes] [--museum ID ...]
"""
import argparse, collections, hashlib, json, os, re, sys, time, unicodedata, urllib.error, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetch_wikidata_sizes import QUERY as SIZE_QUERY, SPARQL, USER_AGENT, size_in_cm  # noqa: E402

ENTITY = "http://www.wikidata.org/entity/"
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MUSEUMS = os.path.join(ROOT, "research", "museums", "museums.json")
MEASUREMENT = re.compile(r"(\d+(?:[.,]\d+)?)\s*(cm|mm|m)\b")  # as tools/sizes/build_corrections.py reads `details`

_last_query = [0.0]


def sparql(text, cache, name):
    """The query service's rows for this query, from the cache when already asked. One query a second
    at most, never in parallel; waits and retries on 429 and 5xx."""
    key = hashlib.sha1(text.encode()).hexdigest()[:16]
    path = os.path.join(cache, f"{name}-{key}.json")
    if os.path.exists(path):
        return json.load(open(path, encoding="utf-8"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    body = urllib.parse.urlencode({"query": text}).encode()
    for attempt in range(8):
        wait = _last_query[0] + 1.0 - time.time()
        if wait > 0:
            time.sleep(wait)
        request = urllib.request.Request(SPARQL, data=body, headers={
            "User-Agent": USER_AGENT, "Accept": "application/sparql-results+json",
            "Content-Type": "application/x-www-form-urlencoded"})
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                rows = json.load(response)["results"]["bindings"]
            _last_query[0] = time.time()
            with open(path + ".part", "w", encoding="utf-8") as f:
                json.dump(rows, f)
            os.replace(path + ".part", path)
            return rows
        except urllib.error.HTTPError as error:
            _last_query[0] = time.time()
            if error.code not in (429, 500, 502, 503, 504):
                raise SystemExit(f"HTTP {error.code} for {name}:\n{error.read()[:600].decode(errors='replace')}")
            wait = int(error.headers.get("Retry-After") or 0) or 10 * (attempt + 1)
            print(f"    HTTP {error.code}; waiting {wait} s", flush=True)
            time.sleep(wait)
        except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
            _last_query[0] = time.time()
            print(f"    {error}; retrying", flush=True)
            time.sleep(10 * (attempt + 1))
    raise SystemExit("The query service kept failing; run again to carry on.")


def value(row, key):
    return row[key]["value"].removeprefix(ENTITY) if key in row else None


def has_size(details):
    """Whether `details` already gives two measurements the app can read."""
    return len(MEASUREMENT.findall(details or "")) >= 2


def pack_works(sources):
    """{museum ID: (every work, the works to fill)}: works to fill have no size and no Wikidata ID."""
    museums = {}
    for museum in sorted(os.listdir(sources)):
        path = os.path.join(sources, museum, "artworks.json")
        if not os.path.exists(path):
            continue
        data = json.load(open(path, encoding="utf-8"))
        works = data["artworks"] if isinstance(data, dict) else data
        todo = [w for w in works if not w.get("wikidataID") and not has_size(w.get("details"))]
        if todo:
            museums[museum] = (works, todo)
    return museums


def count_query(collection):
    return f"SELECT (COUNT(DISTINCT ?work) AS ?n) WHERE {{ ?work wdt:P195 wd:{collection} . ?work wdt:P217 ?inventory . }}"


def parts_query(museum_qid):
    return f"""SELECT ?coll (COUNT(DISTINCT ?work) AS ?n) WHERE {{
  ?coll wdt:P361 wd:{museum_qid} . ?work wdt:P195 ?coll . ?work wdt:P217 ?inventory .
}} GROUP BY ?coll"""


def located_query(museum_qid):
    return f"""SELECT ?coll (COUNT(DISTINCT ?work) AS ?n) WHERE {{
  ?work wdt:P276 wd:{museum_qid} . ?work wdt:P195 ?coll . ?work wdt:P217 ?inventory .
}} GROUP BY ?coll"""


SEPARATORS = re.compile(r"[\s.\-_/:,;·]+")
PREFIX = re.compile(r"^(?:(?:inv(?:entory)?|cat|reg|no|nr)\b|n°)\.?\s*(?:(?:no|nr)\b\.?\s*)?", re.IGNORECASE)


def spaced(text):
    """Case, and any run of spaces, dots, dashes and the like, ignored: "SK-A-2344" = "sk a 2344"."""
    return SEPARATORS.sub(" ", unicodedata.normalize("NFKC", text).casefold()).strip()


def squeezed(text):
    """Separators ignored altogether ("SKA2344" = "SK-A-2344"), but only between groups that keep
    their digits apart: "2000.1.12" and "2000.11.2" stay different."""
    text = spaced(text)
    return "".join(c for c in text if c.isalnum()) + "|" + " ".join(re.findall(r"\d+", text))


def unprefixed(text):
    """A leading "Inv.", "Cat.", "Reg.", "No." dropped: "Inv. GG 59" = "GG 59"."""
    stripped = PREFIX.sub("", unicodedata.normalize("NFKC", text).strip())
    return squeezed(stripped) if stripped and stripped != text.strip() else None


# From strict to loose; a work is matched at the first rule where its number is found at all.
RULES = [("exact", lambda t: unicodedata.normalize("NFKC", t).strip()), ("spaced", spaced), ("squeezed", squeezed)]


def match(works, todo, inventory, known_qids):
    """{object ID: (qid, rule)} for the works to fill whose number is found, once, among the
    collection's inventory numbers ({qid: [number, ...]}), and belongs to no other pack work.
    A number found but shared (two pack works, or two Wikidata items) is left unmatched rather
    than matched more loosely."""
    pack_keys = [collections.defaultdict(set) for _ in RULES]
    wiki_keys = [collections.defaultdict(set) for _ in RULES]
    for work in works:
        for index, (_, rule) in enumerate(RULES):
            pack_keys[index][rule(work["id"])].add(work["id"])
    for qid, numbers in inventory.items():
        for number in numbers:
            for index, (_, rule) in enumerate(RULES):
                wiki_keys[index][rule(number)].add(qid)
    # "Inv. 100" for "100" too, when the museum's numbers carry a prefix Wikidata leaves out (or the other way round)
    pack_bare, wiki_bare = collections.defaultdict(set), collections.defaultdict(set)
    for work in works:
        key = unprefixed(work["id"])
        pack_bare[key or squeezed(work["id"])].add(work["id"])
    for qid, numbers in inventory.items():
        for number in numbers:
            key = unprefixed(number)
            wiki_bare[key or squeezed(number)].add(qid)

    found, ambiguous = {}, 0
    for work in todo:
        object_id = work["id"]
        steps = [(name, pack_keys[i][rule(object_id)], wiki_keys[i][rule(object_id)]) for i, (name, rule) in enumerate(RULES)]
        bare = unprefixed(object_id) or squeezed(object_id)
        steps.append(("unprefixed", pack_bare[bare], wiki_bare[bare]))
        for name, pack_set, wiki_set in steps:
            if not wiki_set:
                continue
            if len(pack_set) == 1 and len(wiki_set) == 1:
                qid = next(iter(wiki_set))
                if qid not in known_qids:
                    found[object_id] = (qid, name)
            else:
                ambiguous += 1
            break
    # one Wikidata item for two works (found by different rules): neither
    by_qid = collections.Counter(qid for qid, _ in found.values())
    doubled = {object_id for object_id, (qid, _) in found.items() if by_qid[qid] > 1}
    return {k: v for k, v in found.items() if k not in doubled}, ambiguous + len(doubled)


PAGE = 20000  # inventory numbers per listing query, well inside the 60 s limit
LOOKUP = 400  # inventory numbers per lookup query
INVENTORY = """SELECT ?work ?inv ?qual WHERE {{
  ?work wdt:P195 wd:{collection} .{part}
  ?work p:P217 ?st . ?st ps:P217 ?inv ; wikibase:rank ?rank . FILTER(?rank != wikibase:DeprecatedRank)
  OPTIONAL {{ ?st pq:P195 ?qual }}
}}"""
LOOKUP_QUERY = """SELECT ?work ?inv ?qual WHERE {{
  VALUES ?inv {{ {numbers} }}
  ?st ps:P217 ?inv . ?work p:P217 ?st . ?st wikibase:rank ?rank . FILTER(?rank != wikibase:DeprecatedRank)
  ?work wdt:P195 ?coll . VALUES ?coll {{ {collections} }}
  OPTIONAL {{ ?st pq:P195 ?qual }}
}}"""


def listed(collection, size, cache):
    """Every (work, inventory number, the number's collection qualifier) in a collection, in parts
    split by the last digits of the work's QID when there are too many for one query."""
    digits = 0
    while size > PAGE * 10 ** digits:
        digits += 1
    if digits == 0:
        return sparql(INVENTORY.format(collection=collection, part=""), cache, f"list-{collection}")
    rows = []
    for ending in range(10 ** digits):
        suffix = str(ending).zfill(digits)
        part = f'\n  FILTER(STRENDS(STR(?work), "{suffix}"))'
        rows += sparql(INVENTORY.format(collection=collection, part=part), cache, f"list-{collection}-{suffix}")
    return rows


def variants(object_id):
    """The ways Wikidata might write a museum's number, for looking it up as written."""
    text = unicodedata.normalize("NFKC", object_id).strip()
    words = [w for w in SEPARATORS.split(text) if w]
    found = {text, text.upper(), " ".join(words), "-".join(words), ".".join(words), "".join(words)}
    bare = PREFIX.sub("", text)
    if bare and bare != text:
        found |= {bare, " ".join(w for w in SEPARATORS.split(bare) if w)}
    return sorted(v for v in found if v)


def looked_up(object_ids, collections_, cache):
    """(work, inventory number, qualifier) rows for these numbers, as written in a few ways, in
    these collections: for collections too large to list for the few works a museum needs."""
    numbers = sorted({v for object_id in object_ids for v in variants(object_id)})
    rows = []
    for start in range(0, len(numbers), LOOKUP):
        chunk = numbers[start:start + LOOKUP]
        text = LOOKUP_QUERY.format(numbers=" ".join(json.dumps(n, ensure_ascii=False) for n in chunk),
                                   collections=" ".join("wd:" + c for c in collections_))
        rows += sparql(text, cache, f"lookup-{start:06d}")
    return rows


def inventory_numbers(rows, collections_):
    """{qid: [inventory number, ...]}: numbers qualified with one of the museum's collections, or
    with none; a number qualified with another collection belongs to that one."""
    numbers = collections.defaultdict(set)
    for row in rows:
        qual = value(row, "qual")
        if qual is None or qual in collections_:
            numbers[value(row, "work")].add(row["inv"]["value"])
    return {qid: sorted(found) for qid, found in numbers.items()}


def sizes_of(qids, cache):
    """{qid: [h, w]} in cm, 300 works a query, as tools/sizes/fetch_wikidata_sizes.py asks."""
    qids = sorted(set(qids), key=lambda q: int(q[1:]))
    rows = []
    for start in range(0, len(qids), 300):
        batch = qids[start:start + 300]
        rows += sparql(SIZE_QUERY.format(ids=" ".join("wd:" + q for q in batch)), cache, f"sizes-{start:06d}")
    return size_in_cm(rows)


NUMBER = r"\d+(?:[.,]\d+)?(?:\s+\d+/\d+)?|\d+/\d+"
PAIRS = [re.compile(rf"({NUMBER})\s*(?:cm|mm|in\.?|\"|″)?\s*[x×X]\s*({NUMBER})"),  # "93,5 x 140,5", "30 5/16 x 55 1/2 in."
         re.compile(rf"\bH\.?\s*({NUMBER})\s*,\s*l\.?\s*({NUMBER})")]  # "H. 22.5, l. 14"


def as_number(text):
    whole, _, fraction = text.replace(",", ".").partition(" ")
    if "/" in whole:
        whole, fraction = "0", whole
    top, _, bottom = fraction.partition("/")
    return float(whole) + (float(top) / float(bottom) if fraction and float(bottom or 0) else 0)


def pairs_in(details):
    """The pairs of numbers in `details` that read like a size the app can't parse ("93,5 x 140,5 cm",
    "H. 22.5, l. 14", "102.4×73.7"): the museum's own measurements, to check Wikidata's against."""
    return [(as_number(a), as_number(b)) for pattern in PAIRS for a, b in pattern.findall(details or "")]


def agrees(size, pairs):
    """Whether a size in cm is one of these pairs, in cm, mm, m or inches, either way round, within
    15% (a frame, a support, rounding); a size ten times too big (mm taken for cm) is not."""
    def near(x, y):
        return abs(x - y) <= max(1.5, 0.15 * y)
    h, w = size
    return any((near(a * f, h) and near(b * f, w)) or (near(a * f, w) and near(b * f, h))
               for a, b in pairs for f in (1, 0.1, 100, 2.54))


LABELS = """SELECT ?work ?label WHERE {{
  VALUES ?work {{ {ids} }}
  {{ ?work rdfs:label ?label }} UNION {{ ?work skos:altLabel ?label }}
}}"""


def labels_of(qids, cache):
    """{qid: [label, ...]} in every language, with the aliases."""
    qids = sorted(set(qids), key=lambda q: int(q[1:]))
    labels = collections.defaultdict(list)
    for start in range(0, len(qids), 300):
        text = LABELS.format(ids=" ".join("wd:" + q for q in qids[start:start + 300]))
        for row in sparql(text, cache, f"labels-{start:06d}"):
            labels[value(row, "work")].append(row["label"]["value"])
    return labels


def words(text):
    """A title's words of four letters or more, without accents or case."""
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().casefold()
    return {w for w in re.findall(r"[a-z0-9]+", text) if len(w) >= 4}


def same_title(title, labels):
    """Whether a pack title shares a word with any of the item's labels (or is one of them)."""
    if any(spaced(title) == spaced(label) for label in labels):
        return True
    return bool(words(title) & set().union(*(words(label) for label in labels))) if labels else False


def collections_of(museum_qid, cache):
    """{collection QID: works in it with an inventory number} for a museum: the museum itself, any
    collection that at least a quarter of the works located at the museum (P276) belong to, such as
    the Bavarian State Painting Collections for the Alte Pinakothek (loans from elsewhere don't
    count), and any collection that is part of the museum (P361), such as a Louvre department."""
    found = {}
    size = int(sparql(count_query(museum_qid), cache, "count")[0]["n"]["value"])
    if size:
        found[museum_qid] = size
    located = {value(r, "coll"): int(r["n"]["value"]) for r in sparql(located_query(museum_qid), cache, "located")}
    total = sum(located.values())
    for collection, count in sorted(located.items()):
        if collection != museum_qid and re.fullmatch(r"Q\d+", collection) and count >= 5 and count >= total / 4:
            found[collection] = int(sparql(count_query(collection), cache, f"count-{collection}")[0]["n"]["value"])
    # the museum's departments, when each is a collection of its own (the Louvre's)
    for row in sparql(parts_query(museum_qid), cache, "parts"):
        found.setdefault(value(row, "coll"), int(row["n"]["value"]))
    return found


def fill(museum_qid, works, todo, cache):
    """({object ID: [h, w]}, {object ID: how it was found, or why dropped}, a summary) for one
    museum's works to fill; ({}, {}, None) when Wikidata has no collection of the museum's."""
    found = {c: n for c, n in collections_of(museum_qid, cache).items() if n}
    if not found:
        return {}, {}, None
    total = sum(found.values())
    if total > PAGE and total > 20 * len(todo):
        mode = "lookup"
        tagged = [("lookup", row) for row in looked_up([w["id"] for w in todo], sorted(found), cache)]
    else:
        mode = "list"
        tagged = [(c, row) for c, size in sorted(found.items()) for row in listed(c, size, cache)]
    inventory = inventory_numbers([row for _, row in tagged], set(found) | {museum_qid})
    in_collections = collections.defaultdict(set)
    for collection, row in tagged:
        in_collections[value(row, "work")].add(collection)
    matched, ambiguous = match(works, todo, inventory, {w["wikidataID"] for w in works if w.get("wikidataID")})
    measured = sizes_of([qid for qid, _ in matched.values()], cache) if matched else {}

    # Where the museum's details hold a size the app can't read, Wikidata's should be the same.
    # A collection whose matches mostly aren't was matched by numbers from another numbering
    # (the Bode-Museum's sculptures against the Gemäldegalerie's paintings): none of it counts.
    # A single work whose size isn't is dropped too (Wikidata's mm taken as cm, say).
    by_id = {w["id"]: w for w in todo}
    records, checks = {}, collections.defaultdict(collections.Counter)
    for object_id, (qid, rule) in sorted(matched.items()):
        if qid in measured:
            group = museum_qid if museum_qid in in_collections[qid] else min(in_collections[qid])
            pairs = pairs_in(by_id[object_id].get("details"))
            verdict = ("agrees" if agrees(measured[qid], pairs) else "disagrees") if pairs else "unchecked"
            checks[group][verdict] += 1
            records[object_id] = {"wikidata": qid, "inventory": inventory[qid], "rule": rule, "collection": group,
                                  "details": verdict, "size": measured[qid]}
    bad_groups = {g for g, c in checks.items() if c["agrees"] + c["disagrees"] >= 5 and c["agrees"] < c["disagrees"]}
    # Works whose details give no size to check against: the title instead, in any language
    # (Sainsbury Centre loans "L.06" matched other works' numbers).
    unchecked = [r["wikidata"] for r in records.values() if r["details"] == "unchecked" and r["collection"] not in bad_groups]
    labels = labels_of(unchecked, cache) if unchecked else {}
    sizes = {}
    for object_id, record in records.items():
        if record["collection"] in bad_groups:
            record["dropped"] = "collection disagrees with the museum's sizes"
        elif record["details"] == "disagrees":
            record["dropped"] = "disagrees with the museum's size"
        elif record["details"] == "unchecked" and not same_title(by_id[object_id].get("title") or "", labels.get(record["wikidata"], [])):
            record["title"] = "differs"
            record["dropped"] = "title unlike Wikidata's labels"
        else:
            if record["details"] == "unchecked":
                record["title"] = "agrees"
            sizes[object_id] = record["size"]
    summary = {"collections": found, "mode": mode, "todo": len(todo), "numbered": len(inventory),
               "matched": len(matched), "ambiguous": ambiguous, "sized": len(sizes),
               "dropped": dict(collections.Counter(r["dropped"] for r in records.values() if "dropped" in r))}
    return sizes, records, summary


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--sources", default="build/pack-sources")
    parser.add_argument("--out", default="build/sizes")
    parser.add_argument("--museum", action="append", help="only these museums (for a test)")
    args = parser.parse_args()
    registry = {m["id"]: m["wikidata"] for m in json.load(open(MUSEUMS, encoding="utf-8"))}
    museums = pack_works(args.sources)
    if args.museum:
        museums = {m: museums[m] for m in args.museum}
    print(f"{sum(len(t) for _, t in museums.values())} works to fill in {len(museums)} museums", flush=True)

    sizes, matches, report, no_collection = {}, {}, {}, []
    for museum, (works, todo) in sorted(museums.items(), key=lambda item: -len(item[1][1])):
        cache = os.path.join(args.out, "inventory", museum)
        found, records, summary = fill(registry[museum], works, todo, cache) if registry.get(museum) else ({}, {}, None)
        if summary is None:
            no_collection.append(museum)
            print(f"{museum}: no collection with inventory numbers on Wikidata", flush=True)
            continue
        sizes.update({f"{museum}/{k}": v for k, v in found.items()})
        matches.update({f"{museum}/{k}": v for k, v in records.items()})
        report[museum] = summary
        print(f"{museum}: {len(todo)} to fill; {summary['mode']} {summary['collections']}; {summary['numbered']} numbered "
              f"items; {summary['matched']} matched ({summary['ambiguous']} ambiguous), {summary['sized']} with a size"
              + "".join(f"; {n} dropped, {why}" for why, n in summary["dropped"].items()), flush=True)

    # sanity check: a side under 1 cm or over 20 m is a slip in the data, not a painting
    dropped = {key: hw for key, hw in sizes.items() if min(hw) < 1 or max(hw) > 2000}
    for key in dropped:
        del sizes[key]
        matches[key]["dropped"] = "a side under 1 cm or over 2000 cm"
    path = os.path.join(args.out, "inventory-sizes.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(sizes, f, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    with open(os.path.join(args.out, "inventory-matches.json"), "w", encoding="utf-8") as f:
        json.dump({"museums": report, "noCollection": no_collection, "matches": matches},
                  f, ensure_ascii=False, indent=1, sort_keys=True)

    by_museum = collections.Counter(key.split("/", 1)[0] for key in sizes)
    print(f"\n{len(museums)} museums: {len(report)} with a collection on Wikidata ({len(by_museum)} with sizes found), "
          f"{len(no_collection)} without", flush=True)
    for reason, count in sorted(collections.Counter(m["dropped"] for m in matches.values() if "dropped" in m).items()):
        print(f"dropped, {reason}: {count}", flush=True)
    for key, hw in sorted(dropped.items()):
        print(f"  {key} {hw}", flush=True)
    for museum, count in by_museum.most_common(15):
        print(f"  {museum}: {count}", flush=True)
    print(f"{len(sizes)} works with a size by inventory number → {path}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
