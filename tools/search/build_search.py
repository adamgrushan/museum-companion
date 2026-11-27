#!/usr/bin/env python3
"""Build the cloud search index and browse rows for every published artwork (docs/search.md).

  python3 tools/search/build_search.py                                  every published museum in the catalog
  python3 tools/search/build_search.py --museums rijksmuseum,van-gogh-museum   only these (testing; partial)
  python3 tools/search/build_search.py --offline                        cached lookups only

Reads every pack build/cloud/v1/catalog.json lists that tools/packs/publish_r2.py has uploaded
(build/cloud/.uploaded.json), from its staged copy build/packs/<museum-id>/<version>/pack/
(artworks.json, manifest.json, images/), and the museum ranks in research/museums/museums.json.
Looks the works and artists up on Wikidata, Wikimedia Commons and English Wikipedia; every lookup
is cached in data/search/cache.sqlite, so a rerun (or a run after a crash) only asks for what it
doesn't have yet. A batch that still fails after its retries is left out; three such failures in
a row, or an HTTP 4xx other than 429, stop the run. If anything was left out (or isn't cached with
--offline, or a pack is unreadable), nothing is written and it exits 1, unless --allow-incomplete.
Then writes:

  build/cloud/v1/search/<version>/search.aar          search.sqlite in an LZFSE Apple Archive
  build/cloud/v1/search/<version>/browse.json         the browse rows
  build/cloud/v1/search/<version>/details/<n>.json    artworks' longer texts, by FNV-1a of the ID
  build/cloud/v1/search/index.json                    points at the new version (written last)
  build/cloud/v1/images/<museum-id>/<hash>.jpg        hard links to the packs' 512 px images
  build/search/images.json                            the images publish_search.py uploads, and how
                                                      the build was made (museums, partial, incomplete)
  build/search/search.sqlite                          the database itself, for local testing
(build/search/ is beside --out: with --out X/cloud, they go to X/search/.) Works are ranked by
English Wikipedia page views, read from build/search/pageviews.json (--pageviews), which
tools/search/export_pageviews.py writes; the build stops without it. A --museums build, or
one with packs left out or unpublished ones included, is marked partial in images.json, and
publish_search.py refuses partial and incomplete builds unless --allow-partial.

Nothing is uploaded: test locally (python3 -m http.server -d build/cloud 8000), then publish with
tools/search/publish_search.py. See tools/search/README.md.
"""

from __future__ import annotations

import argparse
import collections
import datetime
import gzip
import hashlib
import html
import http.client
import json
import math
import os
import re
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

# The checkout whose build/ and data/ folders hold the packs and caches; ARTROOM_ROOT points a copy of
# these tools elsewhere (a git worktree) at the main checkout's.
ROOT = os.environ.get("ARTROOM_ROOT") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_OUT = os.path.join(ROOT, "build", "cloud")
DEFAULT_CATALOG = os.path.join(DEFAULT_OUT, "v1", "catalog.json")
PACKS = os.path.join(ROOT, "build", "packs")
RANKS = os.path.join(ROOT, "research", "museums", "museums.json")
CACHE_PATH = os.path.join(ROOT, "data", "search", "cache.sqlite")

def work_dir_for(out):
    """Where images.json and search.sqlite go: build/search beside the default build/cloud."""
    return os.path.join(os.path.dirname(os.path.abspath(out)), "search")

USER_AGENT = "MuseumCompanion/0.1 (search index builder; personal research project)"
WIKIDATA_API = "https://www.wikidata.org/w/api.php"
WIKIDATA_SPARQL = "https://query.wikidata.org/sparql"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
WIKIPEDIA_API = "https://en.wikipedia.org/w/api.php"

FORMAT_VERSION = 1
WORKS_PER_SHARD = 200
UNKNOWN_MUSEUM_RANK = 1000
PAGEVIEWS_FORMAT_VERSION = 2
PAGEVIEW_WEIGHT = 0.7       # the work's own page views' share of popularity; its artist's get the rest
ALIAS_YEARS_AFTER_DEATH = 50  # a name-only artist dated later than this after the alias's death isn't them
SPARQL_BATCH = 250          # work QIDs per SPARQL query (a GET URL of about 4 KB)
SPARQL_MIN_SPLIT = 25       # a slow query bigger than this is split in halves instead of retried
ENTITY_BATCH = 50           # wbgetentities' limit
COMMONS_BATCH = 50          # imageinfo titles per call
EXTRACT_BATCH = 20          # TextExtracts' limit for intro extracts
MAX_URL = 7000              # keep GET URLs well under the servers' limits
# Seconds between requests (they're sequential anyway): Commons and Wikipedia answer a quicker
# pace with HTTP 429 to clients without contact details in their User-Agent.
INTERVALS = {WIKIDATA_API: 0.2, WIKIDATA_SPARQL: 1.0, COMMONS_API: 1.0, WIKIPEDIA_API: 1.0}

# Browse rows (docs/search.md, "Browse rows").
POPULAR_ROW = 25
ARTIST_ROW = 20
MOVEMENT_ROWS, MOVEMENT_ROW, MOVEMENT_MIN_WORKS = 8, 20, 20
CENTURY_ROW, CENTURY_MIN_WORKS = 20, 20
MEDIUM_ROW, MEDIUM_MIN_WORKS = 20, 20
MUSEUM_ROWS, MUSEUM_ROW, MUSEUM_MIN_WORKS = 4, 20, 50
PER_ARTIST = 2
PER_MUSEUM = 3              # in every artwork row but a museum's own highlights
# Century rows by year made, in this order: (id, title, first year, last year or None).
CENTURIES = (("century-1000", "Medieval Art", 1000, 1399), ("century-1400", "The Renaissance", 1400, 1599),
             ("century-1600", "17th Century", 1600, 1699), ("century-1700", "18th Century", 1700, 1799),
             ("century-1800", "19th Century", 1800, 1899), ("century-1900", "20th Century", 1900, 1999),
             ("century-2000", "21st Century", 2000, None))
# Medium rows, in this order: (id, title, medium_of() value).
MEDIUMS = (("medium-sculpture", "Sculpture", "sculpture"), ("medium-photography", "Photography", "photography"),
           ("medium-prints-drawings", "Prints & Drawings", "prints-drawings"))

# Lengths beyond which text is cut (with "…"): far above real values, they only stop junk.
TITLE_LIMIT, NAME_LIMIT, SHORT_LIMIT, LONG_LIMIT, BIO_LIMIT = 1000, 200, 4000, 30000, 1500

QID = re.compile(r"^Q[1-9][0-9]{0,11}$")
# Wikidata's "anonymous" and "unknown" items: an artwork attributed to them has no artist.
UNKNOWN_ARTIST_QIDS = {"Q4233718", "Q24238356"}
# Sitelinks that aren't Wikipedias, though their site IDs end in "wiki".
NON_WIKIPEDIA_SITES = {
    "commonswiki", "specieswiki", "metawiki", "mediawikiwiki", "wikidatawiki", "sourceswiki",
    "outreachwiki", "wikimaniawiki", "foundationwiki", "incubatorwiki", "wikifunctionswiki",
    "testwiki", "test2wiki", "testwikidatawiki", "nostalgiawiki", "tenwiki", "advisorywiki",
}

SCHEMA = """
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
-- version, builtAt, artworkCount, artistCount

CREATE TABLE museums (id TEXT PRIMARY KEY, name TEXT NOT NULL) WITHOUT ROWID;

-- rank: 1 = most popular. Rows go in rank order, so full-text matches come back in popularity
-- order by rowid and the query can stop after the first page.
CREATE TABLE artworks (
    rank INTEGER PRIMARY KEY,
    id TEXT NOT NULL,                 -- "<museum-id>/<object number>", as Artwork.id
    title TEXT NOT NULL,
    artist TEXT,                      -- display name, null when none
    artist_rank INTEGER,              -- artists.rank, null when none
    museum_id TEXT NOT NULL,
    year INTEGER,                     -- year made, when known
    image TEXT NOT NULL,              -- "<museum-id>/<hash>"
    height_cm REAL,                   -- its size, when known (View at scale)
    width_cm REAL
);
CREATE UNIQUE INDEX artworks_id ON artworks (id);
CREATE VIRTUAL TABLE artworks_fts USING fts5(
    title, artist, content='artworks', content_rowid='rank',
    tokenize='unicode61 remove_diacritics 2', prefix='2 3', detail='column'
);

CREATE TABLE artists (
    rank INTEGER PRIMARY KEY,         -- 1 = most popular
    id TEXT NOT NULL,                 -- Wikidata QID, or "n:<folded name>"
    name TEXT NOT NULL,
    born INTEGER,
    died INTEGER,
    bio TEXT,                         -- up to 3 sentences from English Wikipedia, plain text
    bio_url TEXT,                     -- the article
    portrait TEXT,                    -- 400 px Commons thumbnail URL
    portrait_credit TEXT,             -- e.g. "Photo: Jane Doe, CC BY-SA 4.0"
    portrait_page TEXT,               -- the Commons file page
    work_count INTEGER NOT NULL,
    popular TEXT NOT NULL,            -- up to 5 artworks.rank, comma-separated, most popular first
    recent TEXT NOT NULL              -- up to 5 artworks.rank with a year, latest made first
);
CREATE UNIQUE INDEX artists_id ON artists (id);
CREATE VIRTUAL TABLE artists_fts USING fts5(
    name, content='artists', content_rowid='rank',
    tokenize='unicode61 remove_diacritics 2', prefix='2 3', detail='column'
);
"""


class BuildError(Exception):
    pass


def log(message=""):
    print(message, flush=True)


def relative(path):
    return os.path.relpath(path, ROOT) if path.startswith(ROOT + os.sep) else path


def human_size(size):
    for unit in ("bytes", "KB", "MB", "GB"):
        if size < 1000 or unit == "GB":
            return f"{size} bytes" if unit == "bytes" else f"{size:.1f} {unit}"
        size /= 1000
    return str(size)


def dumps(value):
    """Compact UTF-8 JSON, as every published file is written."""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def write_bytes_atomically(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    handle, temporary = tempfile.mkstemp(prefix=".tmp-", dir=os.path.dirname(path))
    try:
        with os.fdopen(handle, "wb") as f:
            f.write(data)
        os.chmod(temporary, 0o644)
        os.replace(temporary, path)
    except BaseException:
        if os.path.exists(temporary):
            os.remove(temporary)
        raise


def sha256_of(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


# MARK: - Details shards

def fnv1a32(data: bytes) -> int:
    """32-bit FNV-1a: the details shard of an artwork is fnv1a32(id as UTF-8) % shardCount."""
    value = 2166136261
    for byte in data:
        value = ((value ^ byte) * 16777619) & 0xFFFFFFFF
    return value


def check_fnv():
    for text, expected in (("", 2166136261), ("a", 0xE40C292C), ("foobar", 0xBF9CF968)):
        if fnv1a32(text.encode("utf-8")) != expected:
            raise BuildError(f"FNV-1a self-test failed for {text!r}")


# MARK: - Text

CONTROL = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\x7f​  ﻿]")
TAG = re.compile(r"</?[A-Za-z][^<>]{0,1000}>")
HIDDEN = re.compile(r"<(\w+)\b[^<>]*display\s*:\s*none[^<>]*>.*?</\1\s*>", re.S | re.I)


def clip(text, limit):
    if len(text) <= limit:
        return text
    cut = text[:limit - 1]
    space = cut.rfind(" ")
    if space > limit * 0.8:
        cut = cut[:space]
    return cut.rstrip(" ,;:") + "…"


def one_line(value, limit):
    """A string field as one tidy line (HTML tags and entities resolved, whitespace collapsed), or None."""
    if not isinstance(value, str):
        return None
    text = value
    if "<" in text:
        text = TAG.sub(" ", HIDDEN.sub(" ", text))
    if "&" in text:
        text = html.unescape(text)
    text = " ".join(CONTROL.sub(" ", text).split())
    return clip(text, limit) if text else None


def paragraphs(value, limit):
    """A longer text: line breaks kept (at most one blank line in a row), spaces collapsed, or None."""
    if not isinstance(value, str):
        return None
    text = CONTROL.sub(" ", value.replace("\r\n", "\n").replace("\r", "\n"))
    text = "\n".join(" ".join(line.split()) for line in text.split("\n"))
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return clip(text, limit) if text else None


def web_url(value):
    text = one_line(value, SHORT_LIMIT)
    return text if text and re.match(r"^https?://\S+$", text) else None


def image_url(value):
    """A museum's image link. A few have spaces in the file name ("…/VR 39.184.18 Ptg. 1 Ret.jpg"):
    percent-encoded, as the app's URL parsing does with the same link in a pack."""
    return web_url(value.strip().replace(" ", "%20") if isinstance(value, str) else None)


def fold(text):
    """Case- and accent-insensitive form of a name: how artist names are compared."""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = text.casefold().replace("’", "'").replace("‘", "'").replace("`", "'")
    return " ".join(text.split())


# MARK: - Artists' names

# Text in parentheses with a digit or a comma: life dates ("(1853 - 1890)", "(active 1650s)") and
# asides that would break the "Last, First" rule ("(Emile Antoine Bourdelle, dit)").
LIFE_DATES = re.compile(r"\s*\([^()]*[0-9,][^()]*\)")
# A name part that says there's no known artist (matched on the folded part, so any case/accents).
UNKNOWN_PART = re.compile(
    r"^(?:unknown|unidentified|anonym|anonim|anon\b|unbekannt|onbekend|inconnu|ignoto|desconocid|"
    r"okand|tuntematon|nieznan|ukendt|ismeretlen|neznam|sconosciut|not known|artist unknown|"
    r"maker unknown|unattributed|unrecorded|no artist|none$|n/a$|various$|[-?.\s]*$)")
PARTICLES = {"van", "von", "de", "der", "den", "du", "da", "di", "del", "della", "des", "le", "la",
             "ter", "ten", "te", "'t", "op", "zu", "dos", "das", "do", "dei", "degli"}
HONORIFICS = ("sir ", "dame ", "lady ", "lord ")


def is_unknown(part):
    return bool(UNKNOWN_PART.match(fold(part)))


SUFFIXES = {"jr", "jr.", "sr", "sr.", "ii", "iii", "iv", "the elder", "the younger"}


def turn_round(last, first):
    """Whether "last, first" is one person's name written surname first (and not two names, or a
    name and a suffix such as "Jr.")."""
    last_words, first_words = last.split(), first.split()
    if fold(first) in SUFFIXES:
        return False
    return (len(last_words) == 1 or len(first_words) == 1 or last_words[0].lower() in PARTICLES
            or first.lower().startswith(HONORIFICS))


def normalise_artist(raw):
    """(display name, needs a QID) for a pack's artist text, or None when it names no artist.

    Life dates in parentheses dropped, "Last, First" turned round, whitespace collapsed. Parts that
    say "unknown" are dropped ("Andreas Achenbach, Unbekannter Künstler"); when the first part
    does ("Unknown artist, Britain", "Unbekannt, Peter Paul Rubens"), the rest only counts if it
    turns out to be a known (QID) artist."""
    name = one_line(raw, 400)
    if not name:
        return None
    name = LIFE_DATES.sub("", name)
    parts = [part.strip() for part in name.split(",")]
    parts = [part for part in parts if part]
    if not parts:
        return None
    known = [part for part in parts if not is_unknown(part)]
    if not known:
        return None
    if len(known) == 2 and turn_round(known[0], known[1]):
        name = known[1] + " " + known[0]
    else:
        name = ", ".join(known)
    name = clip(" ".join(name.split()), NAME_LIMIT)
    if not re.search(r"\w", fold(name)):
        return None
    return name, is_unknown(parts[0])


# MARK: - Year made

YEAR = re.compile(r"(?<![0-9])([0-9]{4})(?![0-9])")
BCE = re.compile(r"\bB\.?\s?C\.?(?:E\.?)?(?![A-Za-z])|\bv\.\s?Chr|\bav\.?\s?J\.?-?C")
# A year range, "1928–1987", "1928-87", "c. 1617–c. 1691": its two years.
YEAR_RANGE = re.compile(r"(?<![0-9])([0-9]{4})\s*[-–—]\s*(?:c(?:a)?\.\s*|circa\s+)?([0-9]{4}|[0-9]{2})(?![0-9])")
# A part of creatorInfo that's only a year or a year range ("1866", "1928–1987", "c. 1617–1691/92").
BARE_YEARS = re.compile(r"^(?:c(?:a)?\.\s*|circa\s+)?[0-9]{4}"
                        r"(?:\s*[-–—]\s*(?:c(?:a)?\.\s*|circa\s+)?(?:[0-9]{4}|[0-9]{2})(?:/[0-9]{1,4})?)?$")
# Words that introduce an artist's life dates, not the work's: "born 1959", "died Paris, 1944",
# "active France, 1881–1973" (English, German, French, Spanish, Italian, Dutch).
LIFE_WORD = re.compile(
    r"^(?:born|died|active|worked|flourished|fl\.|geboren|gestorben|geb\.|gest\.|tätig|né|née|mort|morte|actif|"
    r"nacid[oa]|muert[oa]|activ[oa]|nat[oa]|mort[oa]|attiv[oa]|overleden|werkzaam|actief)(?![\w])"
    r"|^[bd]\.\s*(?:c(?:a)?\.\s*|circa\s+)?[0-9]{4}", re.I)
BIRTH_DEATH = re.compile(r"^(?:born|died|geboren|gestorben|geb\.|gest\.|né|née|mort|morte|nacid[oa]|muert[oa]|nat[oa]|"
                         r"mort[oa]|overleden)(?![\w])|^[bd]\.\s*(?:c(?:a)?\.\s*|circa\s+)?[0-9]{4}", re.I)
# Nationalities, as museums put them between an artist's name and life dates ("Andy Warhol,
# American, 1928–1987"), and countries ("…, France, active Mexico, 1890–1950"). Compared folded.
NATIONALITIES = frozenset("""
afghan albanian algerian american andorran angolan argentine argentinian armenian australian austrian azerbaijani
bahamian bangladeshi barbadian belarusian belgian beninese bolivian bosnian brazilian british bulgarian burkinabe burmese
cambodian cameroonian canadian chilean chinese colombian congolese croatian cuban cypriot czech czechoslovak danish
dominican dutch ecuadorian egyptian english eritrean estonian ethiopian filipino finnish flemish french georgian german
ghanaian greek guatemalan haitian honduran hungarian icelandic indian indonesian iranian iraqi irish israeli italian
ivorian jamaican japanese jordanian kazakh kenyan korean kosovan kuwaiti latvian lebanese liberian libyan lithuanian
luxembourgish macedonian malagasy malaysian malian maltese mexican moldovan mongolian montenegrin moroccan mozambican
namibian nepalese netherlandish nicaraguan nigerian norwegian pakistani palestinian panamanian paraguayan persian
peruvian polish portuguese romanian russian rwandan salvadoran saudi scottish senegalese serbian singaporean slovak
slovenian somali soviet spanish sudanese surinamese swedish swiss syrian taiwanese tanzanian thai tibetan togolese
trinidadian tunisian turkish ugandan ukrainian uruguayan uzbek venezuelan vietnamese welsh yemeni yugoslav zambian
zimbabwean""".split()) | {"costa rican", "new zealander", "puerto rican", "sierra leonean", "south african", "sri lankan"}
COUNTRIES = frozenset("""
afghanistan albania algeria argentina armenia australia austria belgium bolivia brazil bulgaria canada chile china
colombia croatia cuba czechia denmark ecuador egypt england estonia ethiopia finland france georgia germany ghana greece
guatemala haiti hungary iceland india indonesia iran iraq ireland israel italy jamaica japan korea latvia lebanon
lithuania luxembourg mexico morocco netherlands nigeria norway pakistan peru philippines poland portugal romania russia
scotland senegal serbia slovakia slovenia spain sweden switzerland syria taiwan thailand turkey ukraine usa venezuela
vietnam wales""".split()) | {"czech republic", "great britain", "new zealand", "south africa", "united kingdom",
                              "united states"}
# A creatorInfo whose name part names a workshop, school, follower… or no one: a year range after
# it is when the work was made, not anyone's life ("Workshop of Rogier van der Weyden,
# Netherlandish, 1460–1470"). Compared folded.
NOT_ONE_PERSON = re.compile(
    r"\b(?:workshop|studio|atelier|werkstatt|werkplaats|taller|bottega|circle|kreis|cercle|entourage|omgeving|"
    r"cerchia|circulo|school|schule|ecole|escuela|scuola|follower|followers|nachfolger|suiveur|navolger|seguidor|"
    r"seguace|manner|style|stil|after|nach|d'apres|naar|copy|kopie|copie|imitator|nachahmer|imitateur)\b")
LIFE_SPAN_MIN = 20  # a shorter year range is a work's dates ("John Smith, American, 1959–61"), not a life


def life_dates(text):
    """Whether the years in creatorInfo's last comma-separated part (parentheses already dropped)
    are the artist's life dates rather than when the work was made:
      "Peter Doig, Scottish, born 1959", "Arshile Gorky, American, born Ottoman Empire c.1904–1948"
          (the part starts with born/died/active…);
      "Andy Warhol, American, 1928–1987", "Pablo Picasso, Spanish, active France, 1881–1973"
          (between the name and a year range only nationalities and born/died/active… parts, and
          countries when there's such a part too);
      "Vasily Kandinsky, Born Moscow, 1866; died Neuilly-sur-Seine, France, 1944"
          (the same, with a single year when one of those parts says born or died).
    A range counts only when it spans at least LIFE_SPAN_MIN years and the name part is one
    person's (not "Workshop of…", "Follower of…", "Unknown").
    Made dates: "Vivian Cherry, American, 1955" (one year, no born/died), "Serra, Richard,
    1994–2005", "A. P. C., Switzerland, ca. 1770–75" (a country alone is where it was made),
    "John Smith, American, 1959–61" (too short for a life), "Anonymous, Flemish, 1520–1530"."""
    parts = [part.strip() for part in re.split(r"[,;]", text)]
    parts = [part for part in parts if part]
    last = text.split(",")[-1].strip()
    if not parts or not last:
        return False
    if LIFE_WORD.match(last):
        return True
    middle = parts[1:-1]
    if not middle or not BARE_YEARS.match(parts[-1]):
        return False
    life_word = any(LIFE_WORD.match(part) for part in middle)
    for part in middle:
        folded = fold(part)
        if not (folded in NATIONALITIES or LIFE_WORD.match(part) or BARE_YEARS.match(part)
                or (life_word and folded in COUNTRIES)):
            return False
    if any(BIRTH_DEATH.match(part) for part in middle):
        return True
    span = YEAR_RANGE.search(parts[-1])
    if not span or is_unknown(parts[0]) or NOT_ONE_PERSON.search(fold(parts[0])):
        return False
    first, second = int(span.group(1)), span.group(2)
    second = int(second) if len(second) == 4 else int(span.group(1)[:2] + second)
    return second - first >= LIFE_SPAN_MIN


def year_made(creator_info, current_year):
    """(year made, span, dropped) per docs/search.md "Year made": the first year 1000…now in the
    last comma-separated part of creatorInfo, parentheses dropped, unless those are the artist's
    life dates (then `dropped` is True). `span` is (first, second) when the year was read from a
    range, so a caller can compare it with the artist's own birth and death years. Line breaks
    count as commas ("Andy Warhol\nAmerican, 1928–1987")."""
    if isinstance(creator_info, str):
        creator_info = re.sub(r"\s*[\r\n]+\s*", ", ", creator_info.strip())
    text = one_line(creator_info, SHORT_LIMIT)
    if not text:
        return None, None, False
    text = re.sub(r"\([^()]*\)", " ", text)
    last = text.split(",")[-1]
    if BCE.search(last):
        return None, None, False
    for match in YEAR.finditer(last):
        year = int(match.group(1))
        if 1000 <= year <= current_year:
            if life_dates(text):
                return None, None, True
            span = YEAR_RANGE.match(last, match.start())
            if span:
                second = span.group(2)
                second = int(second) if len(second) == 4 else int(span.group(1)[:2] + second)
                return year, (year, second), False
            return year, None, False
    return None, None, False


def drop_life_spans(works, dropped_years):
    """Years read from a range that is exactly the work's artist's Wikidata birth and death
    years ("Andy Warhol, 1928–1987") aren't when the work was made: the work gets no year."""
    for work in works:
        artist = work.artist
        if work.year_span and artist and artist.qid and work.year_span == (artist.born, artist.died):
            work.year, work.year_span = None, None
            dropped_years[work.museum_id] += 1


ROUND_YEARS_DROPPED = "round-hundred years after the artist died or before they turned 10 (left out)"
BARE_DATES_DROPPED = "round-hundred years also left out of the artwork page (creatorInfo only an artist and that year)"


def is_bare_year(creator_info, year):
    """Whether creatorInfo's last comma-separated part (line breaks as commas, parentheses dropped,
    as in year_made) is only `year`: "Michelangelo, 1600", the way Wikidata-based packs write every
    date, rather than the museum's own wording ("Hans Memling, ca. 1500")."""
    if year is None or not isinstance(creator_info, str):
        return False
    text = re.sub(r"\s*[\r\n]+\s*", ", ", creator_info.strip())
    text = re.sub(r"\([^()]*\)", " ", text)
    return text.split(",")[-1].strip() == str(year)


def drop_impossible_round_years(works, counts):
    """A round hundred is how Wikidata-based packs give a date known only to the century or
    millennium ("Michelangelo, 1600" for The Deposition, "Gustave Courbet, 1900" for A Burial at
    Ornans). Per the work's artist's Wikidata dates (P569, P570), the work gets no year when the
    round hundred is before they turned 10, or after they died and is a bare year. A museum's own
    wording after the artist's death stays: it's the museum's estimate for a work made from their
    design ("Hans Memling, ca. 1500", a glass roundel), as other posthumous dates already are.
    Round hundreds inside the artist's life stay too (Vrubel's The Swan Princess is from 1900).

    Returns the IDs of the works whose dropped year was bare: their creatorInfo says nothing but
    that year, so the artwork page leaves it out as well (drop_bare_dates_from_details)."""
    bare_ids = set()
    for work in works:
        artist = work.artist
        year = work.year
        if year is None or year % 100 or not artist:
            continue
        bare = work.year_bare
        if ((artist.born is not None and year < artist.born + 10)
                or (bare and artist.died is not None and year > artist.died)):
            work.year, work.year_span = None, None
            counts[ROUND_YEARS_DROPPED] += 1
            if bare:
                bare_ids.add(work.id)
    if bare_ids:
        counts[BARE_DATES_DROPPED] = len(bare_ids)
    return bare_ids


def drop_bare_dates_from_details(details_db, artwork_ids):
    """The artwork page shows creatorInfo's date ahead of the year, so a creatorInfo that's only
    the artist and a year drop_impossible_round_years hid ("Michelangelo, 1600") is left out of the
    work's details: the page then shows the artist (from the summary) and no date."""
    for artwork_id in sorted(artwork_ids):
        row = details_db.execute("SELECT json FROM details WHERE id = ?", (artwork_id,)).fetchone()
        if not row:
            continue
        details = json.loads(row[0])
        if details.pop("creatorInfo", None) is not None:
            details_db.execute("UPDATE details SET json = ? WHERE id = ?", (dumps(details), artwork_id))
    details_db.commit()


# MARK: - Medium (docs/search.md "Browse rows")
#
# A work's medium, for the medium rows, from its details text (medium and size), compared
# folded (case and accents ignored), in the languages the packs use: English, German, French,
# Spanish, Italian and Dutch. Measurements are dropped first ("Höhe: … nach Foto gemessen" is
# no photograph). Paintings are never classified, even when they mention graphite or screenprint;
# otherwise photography wins over sculpture, which wins over prints and drawings. Some terms count
# only in the first item of the materials list ("rope and photographs" is no photograph, "bois,
# bronze, marbre" no sculpture), and books and reproductions aren't photographs.

PHOTOGRAPHY, SCULPTURE, PRINTS_DRAWINGS = "photography", "sculpture", "prints-drawings"


def _terms(*patterns):
    return re.compile("|".join(patterns))


# Labels of measurements ("Höhe x Breite: 75 x 61 cm", "Image (paper): …", "height 99 cm") and
# numbers with units or "x": a part of the details is cut where the first one starts.
_SIZE_LABELS = (r"height|width|depth|diameter|length|weight|thickness|overall|image|sheet|paper|mount|mat|frame|framed|"
                r"unframed|support|plate|sight|dimensions?|object|displayed|composition|each|other|base|pedestal|socle|"
                r"sockel|hohe|breite|tiefe|lange|durchmesser|gewicht|starke|wandungsstarke|objektmass|bildmass|blattmass|"
                r"rahmenmass|plattenmass|tafelmass|lichtes mass|hauteur|largeur|profondeur|diametre|longueur|poids|"
                r"epaisseur|alto|ancho|altura|anchura|profundidad|diametro|altezza|larghezza|hoogte|breedte|diepte")
MEASUREMENT = re.compile(
    r"[0-9][0-9.,/ ]*(?:\s*(?:cm|mm|m|in|inch|inches|ft|kg|g|oz|lb)\b|\s*[x×]\s*[0-9])"
    rf"|\b(?:{_SIZE_LABELS})\b(?:\s*[x×/]\s*(?:{_SIZE_LABELS})\b)*\s*(?:\([^()]*\)\s*)?[:0-9]")

# Painting media and supports: oil, acrylic, tempera (…) and canvas, in every language used.
PAINTING_TERMS = _terms(
    r"\boils?\b(?![ -]?(?:based|pastels?|sticks?|crayons?|bars?))",
    r"(?<!on )(?<!to )\bacrylics?\b(?!\s*(?:gouache|sheets?|glass|box(?:es)?|vitrines?|cases?|plates?|panels?|plexi\w*|"
    r"resin|polyurethane|rods?|blocks?|cubes?|bases?|frames?|mounts?|discs?|domes?|lens\w*|spheres?|tubes?|beads?|mirrors?))",
    r"tempera(?!t)", r"\bdistemper", r"\bencausti", r"\benkausti", r"\bsynthetic polymer paint", r"\balkyd",
    r"\bfrescoe?s?\b", r"\bfresque", r"\baffresc", r"\bfresko", r"\bmural\b", r"\bwall painting", r"\bgold ground",
    r"\bfond d'or", r"goldgrund(?!ierung)",
    r"\bol\b", r"\bolfarbe", r"\bolmalerei", r"\bacryl\b", r"\bacrylfarbe", r"\bleimfarbe",   # German (Öl folded)
    r"\bhuile\b", r"\bacrylique", r"\bdetrempe", r"\boleo\b", r"\bolio\b", r"\bacrilic", r"\bolieverf",
    r"\bcanvas", r"\bleinwand", r"\btoile\b", r"\btela\b", r"\bdoek\b", r"\bon (?:primed |unprimed |raw )?linen\b",
    r"\bauf leinen\b", r"\bsur lin\b")
# A panel is a painting's support, unless the details name a photograph, sculpture or print
# ("bronze relief panel", "inkjet print mounted on aluminum panel").
PANEL_TERMS = _terms(r"\bpanel\b", r"\bpaneel\b")

# "Photograph", "Photo-print", "Fotografie": these count only in the first item of the materials
# ("rope and photographs", "steel wire, panel, 2 drawings and 8 photos" are installations) and never
# in a book or a reproduction. Not "photo transfer", "photo etching", "photocopies"…
PHOTO_WORDS = _terms(
    r"\bphotograph", r"\bfotogra(?!bado)", r"\bfoto\b",
    r"\bphoto(?!gravure|[- ]?(?:litho|mechan|engrav|etch|cop|stat|chromo|silk ?screen|screen|transfer|offset))")
# Photogravure is photography on its own ("Photogravure", Stieglitz's "The Steerage"), a print in a
# book or a reproduction ("Illustrated book with eight photogravures", "heliogravures after
# woodcuts") or with another printmaking process ("Photogravure with silkscreened text").
PHOTOGRAVURE = _terms(r"\bphotogravure", r"\bheliogravure", r"\bheliograbado", r"\bhuecograbado", r"\bfotograbado")
# Books, reproductions and prints after other works.
BOOK_OR_REPRODUCTION = _terms(
    r"\bbooks?\b", r"\bbuch\b", r"\blivres?\b", r"\blibros?\b", r"\billustrated\b", r"\bbinding\b", r"\bvolume\b",
    r"\bpublished\b", r"\breproduction", r"\breproduktion", r"\breproducci", r"\briproduzion",
    r"\b(?:after|of|nach|d'apres)\s+(?:\w+\s+)?(?:woodcuts?|engravings?|etchings?|paintings?|drawings?|works)\b")
# Photographic processes count anywhere in the details, but in a book or a reproduction only in
# its first clause (up to the first ";" or full stop).
PHOTO_PROCESSES = _terms(
    r"\bgelatin", r"\bsilbergelatine", r"\bzilvergelatine", r"\bsilver print", r"\bsilver gelatin", r"\bgelatino-argent",
    r"\btirage argentique", r"\balbumen", r"\balbumin", r"\bchromogenic", r"\bc-prints?\b", r"\bc prints?\b",
    r"\btype[- ]c\b", r"\bdye[- ](?:transfer|coupler|destruction|imbibition)", r"\bsilver dye bleach", r"\bcibachrome",
    r"\bilfochrome", r"\bdaguerreotyp", r"\bambrotyp", r"\btintyp", r"\bferrotyp", r"\bcyanotyp", r"\bsalted paper",
    r"\bsalt prints?\b", r"\bplatinum prints?\b", r"\bpalladium prints?\b", r"\bplatinum/palladium",
    r"\bplatinum and palladium", r"\bplatinotyp", r"\bcarbon prints?\b", r"\bgum bichromate", r"\bcollodion",
    r"\bglass[- ]plate negative", r"\blantern slide", r"\bpolaroid", r"\binkjet", r"\bpigment prints?\b",
    r"\blambda prints?\b", r"\blightjet", r"\bwoodburytyp")
# Where the materials list is split into items ("black and white" is one item).
LIST_SEPARATORS = re.compile(r"[,;+&]| and | und | et | y | e | en ")
BLACK_AND_WHITE = re.compile(r"\b(?:black[- ]and[- ]white|noir et blanc|schwarz[- ]?wei(?:ss|ß)|blanco y negro|"
                             r"bianco e nero|zwart[- ]wit)\b")

# Sculpture words count whatever the materials ("Porcelain, hand-built and carved")…
SCULPTURE_WORDS = _terms(
    r"\bsculpt", r"\bstatue", r"\bskulptur", r"\bbildhauer", r"\bescultur", r"\bscultur", r"\bbeeldhouw",
    r"\brundplastik", r"\bvollplastik", r"\bkleinplastik", r"\bbiscuit\b", r"\bbisque\b",
    r"\bcarved", r"\bcarving", r"\bgeschnitzt", r"\bsculpte", r"\btallad", r"\bintagliat", r"\bgesneden",
    r"\bronde[- ]bosse", r"\bbas[- ]relief", r"\bhaut[- ]relief", r"\bhigh relief", r"\blow relief",
    # techniques: "Lost-wax casting and patinated", "Cast; 125 x 105 cm", "Steel, welding", "Modelling"
    r"^cast(?:ed|ing)?\b", r"\bhollow[- ]cast", r"\bbody cast", r"\blost[- ]wax", r"\bcire perdue", r"\bcera perdida",
    r"\bwachsausschmelz", r"\bwelded\b", r"\bwelding\b", r"\bgeschwei(?:ss|ß)t", r"\bsoude\b", r"\bsoldad[oa]\b",
    r"\bsoldadura", r"\bmodell?(?:ing|ed)\b(?! paste)",
    # painted (polychrome) wood or stone: "Lindenholz mit ursprünglicher Fassung", "wood, polychromy"
    r"holz\b.*\b(?:gefasst|fassung|polychrom)", r"\b(?:gefasst|fassung\w*|polychrom\w*)\b.*holz\b",
    r"\bpolychrom\w* (?:wood|oak|limewood|walnut|stone|limestone)",
    r"\b(?:wood|oak|limewood|walnut|stone|limestone)\b,? (?:with )?polychrom")
# …sculpture materials in the first item of the list, or later when the first item isn't a
# decorative-arts material: "bois (matériau), bronze, marbre, dorure" is a commode with gilt-bronze
# mounts and a marble top, "porcelaine, bronze, dorure" a mounted vase, "champlevé enamel, bronze" a
# brooch, "aquarelle, gouache, ivoire, bronze" a portrait miniature in its frame.
DECORATIVE_FIRST = _terms(
    r"\bbois\b", r"\bporcelain", r"\bporzellan", r"\bporcellana", r"\bporcelana", r"\bceladon", r"\bceramique",
    r"\bceramics?\b", r"\bkeramik", r"\bfa[iy]ence", r"\benamel", r"\bemail\b", r"\bemaille", r"\bsmalto",
    r"\besmalte", r"\bchampleve", r"\bcloisonne", r"\bfluorite",
    r"\baquarelle", r"\bgouache", r"\bwatercolou?r")
SCULPTURE_MATERIALS = _terms(
    r"\bbronzes?\b(?!\s*(?:powder|paint|pigment|leaf|mounts?))", r"\bbronzeguss", r"\bbronce\b", r"\bbronzo\b",
    r"\bbrons\b",
    r"\bmarbles?\b", r"\bmarmor\b", r"\bmarbre\b", r"\bmarmol\b", r"\bmarmo\b", r"\bmarmer\b",
    r"\bterra[- ]?cott?a\b", r"\bterrakotta", r"\bterre cuite", r"\bbarro cocido",
    r"\bplaster\b", r"\bgips\b", r"\bgipsabguss", r"\bgipsform", r"\bplatre\b", r"\byeso\b",
    r"\balabast", r"\balbatre", r"\balbast\b",
    r"\blimestone", r"\bsandstone", r"\bgranite?\b", r"\bbasalt", r"\bandesite", r"\bporphyry", r"\btravertin",
    r"\bschist", r"\bsteatite", r"\bsoapstone", r"\bslate\b(?![- ]painted)", r"\bkalkstein", r"\bsandstein",
    r"\bkalksandstein", r"\bschiefer", r"\bcalcaire", r"\bpiedra caliza",
    r"(?<!to )(?<!on )(?<!from )(?<!onto )(?<!or )\bstone\b", r"(?<!auf )(?<!mit )\bstein\b", r"\bcast stone",
    r"\bstucco\b", r"\bstuck\b(?!\s+(?:to|onto|on|down|together)\b)", r"\bstuc\b", r"\bestuco\b")

PRINT_TERMS = _terms(
    r"\betchings?\b", r"\bengravings?\b", r"\blithograph", r"\blithotint", r"\bwoodcut", r"\bwood[- ]engraving",
    r"\blinocut", r"\blinoleum cut", r"\bscreen ?prints?\b", r"\bscreenprinting", r"\bsilk ?screen", r"\bserigraph",
    r"\bphotogravure", r"\bheliogravure", r"\bheliograbado", r"\bhuecograbado", r"\bfotograbado",
    r"\baquatint", r"\bdry ?point", r"\bmezzotint", r"\bmonotype", r"\bmonoprint", r"\bintaglio", r"\bwoodblock",
    r"\bwood block print", r"\bcollotype", r"\bletterpress", r"\bpochoir", r"\bsoft[- ]ground", r"\bsugar[- ]lift",
    r"\bphoto-?litho", r"\bphotomechanical", r"\bchromolitho", r"\bprints?\b", r"\bprinting ink",
    r"\bprinted (?:in|on|with|from)\b", r"\bburin\b", r"\boffset\b",
    r"radierung", r"kupferstich", r"stahlstich", r"holzstich", r"holzschnitt", r"linolschnitt", r"lithographie",
    r"lithografie", r"siebdruck", r"serigrafie", r"serigraphie", r"aquatinta", r"kaltnadel", r"schabkunst",
    r"mezzotinto", r"druck",
    r"\beau-forte", r"\beau forte", r"\bgravure", r"\bpointe seche", r"\baquatinte", r"\bmaniere noire", r"\bestampe",
    r"\blinogravure", r"\btaille-douce",
    r"\baguafuerte", r"\bgrabado", r"\blitografia", r"\bxilografia", r"\bserigrafia", r"\baguatinta", r"\bpunta seca",
    r"\bestampa\b", r"\bacquaforte", r"\bincisione", r"\bacquatinta", r"\bpuntasecca", r"\bbulino",
    r"\bets\b", r"\bhoutsnede", r"\bzeefdruk", r"\bdroge naald", r"\bprent\b")

# Drawing media count on paper, or when no other support (silk, ivory, metal, wood…) is named.
DRAWING_TERMS = _terms(
    r"\bgraphite", r"\bpencils?\b", r"\bcharcoal", r"\bchalks?\b", r"\bcrayons?\b", r"\bconte\b", r"\bpastels?\b",
    r"\bpens?\b", r"\bwash\b", r"\bwatercolou?rs?\b", r"\bgouache", r"\bbody ?colou?r", r"\bbistre", r"\bsepia\b",
    r"\bsilverpoint", r"\bmetalpoint", r"\bleadpoint", r"\bmarkers?\b", r"\bfelt[- ]tip", r"\bballpoint",
    r"\bdrawings?\b", r"\bsketch",
    r"bleistift", r"\bgraphit\b", r"kohle\b", r"kohlezeichnung", r"kreide\b", r"\brotel", r"\bfeder\b", r"aquarell",
    r"deckfarbe", r"pastell", r"zeichnung", r"silberstift", r"farbstift", r"buntstift", r"wasserfarbe",
    r"\bmine de plomb", r"\bfusain", r"\bcraie\b", r"\bsanguine", r"\bpierre noire", r"\bplume\b", r"\blavis\b",
    r"\baquarelle", r"\bdessin\b",
    r"\blapiz\b", r"\bgrafito", r"\bcarboncill", r"\btiza\b", r"\bsanguina", r"\bpluma\b", r"\baguada", r"\bacuarela",
    r"\bdibujo", r"\bmatita", r"\bgrafite", r"\bcarboncino", r"\bsanguigna", r"\bpenna\b", r"\bacquerell",
    r"\bacquarell", r"\bguazzo", r"\bpastello", r"\bdisegno",
    r"\bpotlood", r"\bgrafiet", r"\bhoutskool", r"\bkrijt\b", r"\baquarel\b", r"\btekening")
# Ink is a drawing medium too, but not printing ink, or ink and colours on silk or in scrolls and
# albums (East Asian painting).
INK_TERMS = _terms(r"\binks?\b", r"\bencre\b", r"\btinta\b", r"\binchiostro", r"\binkt\b", r"\btusche\b", r"\btinte\b")
NOT_DRAWING_INK = _terms(
    r"\bprint(?:ing|er'?s)? ink", r"\bsilkscreen ink", r"\bscreenprint(?:ing)? ink", r"druckfarbe", r"\bencre d'imprimerie",
    r"\bcolou?rs?\b", r"\bfarben?\b", r"\bcouleurs?\b", r"\bcolori\b", r"\bcolores\b", r"\bkleur",
    r"\bsilk\b", r"\bseide\b", r"\bsoie\b", r"\bseta\b", r"\bseda\b", r"scroll", r"\balbum\b", r"hangerolle", r"querrolle",
    r"\brouleau", r"\bfan\b", r"facher")
PAPER_TERMS = _terms(
    r"\bpapers?\b", r"papier", r"\bpapel\b", r"\bcarta\b", r"\bvellum", r"\bvelin\b", r"\bparchment", r"\bpergament",
    r"\bcardboard", r"\bpaperboard", r"\bcarton\b", r"karton\b", r"\bbristol", r"\blaid\b", r"\bwove\b")
OTHER_SUPPORTS = _terms(
    r"\bsilk\b", r"\bseide\b", r"\bsoie\b", r"\bseta\b", r"\bivory\b", r"elfenbein", r"\bivoire", r"\bavorio",
    r"\bmarfil", r"\bcopper\b", r"kupfer\b", r"\bcuivre", r"\bmetal\b", r"\bglass\b", r"\bglas\b", r"\bverre\b",
    r"\bporcelain", r"porzellan", r"\bporcelaine", r"\bwood\b", r"\bholz\b", r"\bbois\b", r"\bcotton\b", r"baumwolle",
    r"\bfabric\b", r"\btextile", r"\bcloth\b", r"\bcalico", r"\bburlap", r"\bmuslin", r"\bfelt\b(?![- ]tip)",
    r"\bwool\b", r"\bjute\b", r"\bwall\b", r"\bplaster\b", r"\bstone\b", r"\blehm\b")


def medium_text(details):
    """The details folded, without measurements: each part (split at ';' and line breaks) up to
    its first size."""
    parts = []
    for part in re.split(r"[;\r\n]+", details or ""):
        part = fold(part)
        match = MEASUREMENT.search(part)
        part = (part[:match.start()] if match else part).strip(" ,.:(")
        if part:
            parts.append(part)
    return "; ".join(parts)


def first_item(text):
    """The first item of a materials list: "hand-coloured black and white photograph" of
    "hand-coloured black and white photograph, mounted on card"; "rope" of "rope and photographs"."""
    return LIST_SEPARATORS.split(BLACK_AND_WHITE.sub("bw", text), 1)[0]


def is_photograph(text):
    if BOOK_OR_REPRODUCTION.search(text):
        # a book of photographs ("Book with ten gelatin silver prints tipped in…"), not one with a
        # photograph on its cover or with reproductions of photographs
        return bool(PHOTO_PROCESSES.search(re.split(r";|\.\s", text, 1)[0]))
    if PHOTO_PROCESSES.search(text):
        return True
    if PHOTO_WORDS.search(first_item(text)):
        return True
    # photogravure on its own, not with another printmaking process (letterpress text is fine)
    rest = re.sub(r"\bletterpress\w*|\bprint(?:s|ed|ing)?\b|\bdruck\b", " ", PHOTOGRAVURE.sub(" ", text))
    return bool(PHOTOGRAVURE.search(text)) and not PRINT_TERMS.search(rest)


def is_sculpture(text):
    if SCULPTURE_WORDS.search(text):
        return True
    first = first_item(text)
    return bool(SCULPTURE_MATERIALS.search(first)
                or (SCULPTURE_MATERIALS.search(text) and not DECORATIVE_FIRST.search(first)))


def medium_of(details):
    """PHOTOGRAPHY, SCULPTURE, PRINTS_DRAWINGS or None (a painting, or unclassifiable)."""
    text = medium_text(details)
    if not text:
        return None
    wall_painting = (re.search(r"\bplaster\b", text) and re.search(r"\bpaint\b", text)
                     and not re.search(r"\bcast", text))  # "plaster, paint": a fresco fragment
    if PAINTING_TERMS.search(text) or wall_painting:
        return None
    if is_photograph(text):
        return PHOTOGRAPHY
    if is_sculpture(text):
        return SCULPTURE
    if PRINT_TERMS.search(text):
        return PRINTS_DRAWINGS
    if PANEL_TERMS.search(text):
        return None
    drawing = DRAWING_TERMS.search(text) or (INK_TERMS.search(text) and not NOT_DRAWING_INK.search(text))
    if (drawing and not re.search(r"manuscri|manuskript", text)
            and (PAPER_TERMS.search(text) or not OTHER_SUPPORTS.search(text))):
        return PRINTS_DRAWINGS
    return None


# MARK: - Cache

class Cache:
    """Every lookup, keyed by kind and ID, in one SQLite file. Committed after each batch."""

    def __init__(self, path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("CREATE TABLE IF NOT EXISTS lookups (kind TEXT NOT NULL, key TEXT NOT NULL, "
                        "value TEXT NOT NULL, fetched TEXT NOT NULL, PRIMARY KEY (kind, key)) WITHOUT ROWID")
        self.db.commit()

    def get_many(self, kind, keys):
        found = {}
        keys = list(keys)
        for start in range(0, len(keys), 500):
            chunk = keys[start:start + 500]
            marks = ",".join("?" * len(chunk))
            for key, value in self.db.execute(
                    f"SELECT key, value FROM lookups WHERE kind = ? AND key IN ({marks})", [kind] + chunk):
                found[key] = json.loads(value)
        return found

    def put_many(self, kind, values):
        if not values:
            return
        now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.db.executemany("INSERT OR REPLACE INTO lookups (kind, key, value, fetched) VALUES (?, ?, ?, ?)",
                            [(kind, key, dumps(value), now) for key, value in values.items()])
        self.db.commit()

    def close(self):
        self.db.close()


# MARK: - HTTP

class LookupFailed(Exception):
    """A request that got no usable answer: its batch is left out (and the build is incomplete)."""

    def __init__(self, message, slow=False):
        super().__init__(message)
        self.slow = slow  # a timeout or HTTP 500/502/504: a smaller SPARQL query may still succeed


class LookupsStopped(BuildError):
    """The lookups can't go on: a server refuses the requests (HTTP 4xx), or several in a row failed."""


RETRY_STATUSES = (429, 500, 502, 503, 504)  # retried with backoff; any other HTTP error stops the lookups
SLOW_STATUSES = (500, 502, 504)              # what WDQS answers a query that ran too long
GIVE_UP_IN_A_ROW = 3                         # requests in a row that fail before the whole run stops


def is_timeout(error):
    if isinstance(error, urllib.error.URLError) and not isinstance(error, urllib.error.HTTPError):
        error = error.reason
    return isinstance(error, (socket.timeout, TimeoutError))


class Http:
    """Sequential GETs with a generic User-Agent, gzip, and retries with backoff on 429/5xx/timeouts.

    A request that still fails after its retries leaves its batch out; GIVE_UP_IN_A_ROW of those in
    a row (the network or a server is down) stop the run, and so does any other HTTP 4xx (the server
    refuses us: asking again won't help). Either way what was fetched so far stays cached."""

    def __init__(self, offline):
        self.offline = offline
        self.requests = 0
        self.bytes = 0
        self.failures = 0
        self.in_a_row = 0
        self._last = 0.0

    def get_json(self, url, params, accept="application/json", attempts=7, timeout=90, split_slow=False):
        """The decoded JSON answer. With `split_slow`, a timeout or HTTP 500/502/504 raises
        LookupFailed(slow=True) at once, unretried, so the caller can ask for less instead."""
        if self.offline:
            raise LookupFailed("offline")
        host = urllib.parse.urlsplit(url).netloc
        full = url + "?" + urllib.parse.urlencode(params)
        delay = 2.0
        for attempt in range(1, attempts + 1):
            wait = INTERVALS.get(url, 1.0) - (time.monotonic() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()
            problem, retry_after, slow = None, None, False
            try:
                request = urllib.request.Request(full, headers={
                    "User-Agent": USER_AGENT, "Accept": accept, "Accept-Encoding": "gzip"})
                with urllib.request.urlopen(request, timeout=timeout) as response:
                    data = response.read()
                    if response.headers.get("Content-Encoding") == "gzip":
                        data = gzip.decompress(data)
                self.requests += 1
                self.bytes += len(data)
                value = json.loads(data)
                error = value.get("error") if isinstance(value, dict) else None
                if isinstance(error, dict) and error.get("code") == "maxlag":
                    problem, retry_after = "maxlag", 5.0
                elif isinstance(error, dict):
                    self._gave_up(f"{host}: {error.get('code')}: {one_line(error.get('info'), 300)}")
                else:
                    self.in_a_row = 0
                    return value
            except urllib.error.HTTPError as error:
                if error.code not in RETRY_STATUSES:
                    self.failures += 1
                    raise LookupsStopped(
                        f"{host} answered HTTP {error.code} ({error.reason}): it refuses these requests, so "
                        f"the lookups stopped there. Lookups so far are cached; fix the cause and run again.") from error
                problem, slow = f"HTTP {error.code}", error.code in SLOW_STATUSES
                header = error.headers.get("Retry-After") if error.headers else None
                if header and header.strip().isdigit():
                    retry_after = float(header.strip())
            except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError,
                    http.client.HTTPException, ValueError, EOFError, OSError) as error:
                problem, slow = f"{type(error).__name__}: {error}", is_timeout(error)
            if slow and split_slow:
                raise LookupFailed(f"{host}: {problem}", slow=True)
            if attempt == attempts:
                break
            pause = min(max(retry_after or 0, delay), 120)
            log(f"    {problem}; retrying in {pause:.0f} s ({attempt}/{attempts - 1})")
            time.sleep(pause)
            delay = min(delay * 2, 120)
        self._gave_up(f"{host}: gave up after {attempts} attempts ({problem})", slow)

    def _gave_up(self, message, slow=False):
        self.failures += 1
        self.in_a_row += 1
        if self.in_a_row >= GIVE_UP_IN_A_ROW:
            raise LookupsStopped(
                f"{self.in_a_row} requests in a row failed, the last {message}. The network or the server "
                f"seems to be down or failing, so the lookups stopped. Lookups so far are cached: run again later "
                f"to carry on.")
        raise LookupFailed(message, slow=slow)


def batches(items, size, url_cost=None, max_url=MAX_URL):
    """Lists of at most `size` items whose summed URL cost stays under `max_url`."""
    batch, cost = [], 0
    for item in items:
        item_cost = url_cost(item) if url_cost else 0
        if batch and (len(batch) == size or cost + item_cost > max_url):
            yield batch
            batch, cost = [], 0
        batch.append(item)
        cost += item_cost
    if batch:
        yield batch


def quoted_length(text):
    return len(urllib.parse.quote(text, safe="")) + 3  # and the "|" between titles, encoded


class Lookups:
    """Wikidata, Commons and Wikipedia lookups, each answer cached by ID before the next batch."""

    KINDS = {"entity": "Wikidata artists", "work": "Wikidata works", "label": "Wikidata movement labels",
             "file": "Commons portraits", "extract": "Wikipedia bios"}

    def __init__(self, cache, http):
        self.cache, self.http = cache, http
        self.stats = collections.Counter()

    def _cached(self, kind, keys):
        keys = sorted(set(keys))
        found = self.cache.get_many(kind, keys)
        missing = [key for key in keys if key not in found]
        self.stats[f"{kind} cached"] += len(found)
        if missing and self.http.offline:
            self.stats[f"{kind} not in cache (offline)"] += len(missing)
            return found, []
        return found, missing

    def incomplete(self):
        """{problem: number of IDs} for the lookups this build went without."""
        problems = {}
        for kind, label in self.KINDS.items():
            if self.stats[f"{kind} failed"]:
                problems[f"{label}: lookups failed"] = self.stats[f"{kind} failed"]
            if self.stats[f"{kind} not in cache (offline)"]:
                problems[f"{label}: not in the cache (offline)"] = self.stats[f"{kind} not in cache (offline)"]
        return problems

    @staticmethod
    def _progress(label, done, batch, total, started):
        """Logs about every tenth of the way."""
        step = max(1, total // 10)
        if done == total or done // step != (done - batch) // step:
            log(f"    {label}: {done}/{total} ({time.monotonic() - started:.0f} s)")

    # Artists: wbgetentities, 50 per call.

    def entities(self, qids):
        found, missing = self._cached("entity", qids)
        if missing:
            log(f"  Wikidata entities: {len(missing)} to fetch ({len(found)} cached)")
        started, done = time.monotonic(), 0
        for batch in batches(missing, ENTITY_BATCH):
            try:
                response = self.http.get_json(WIKIDATA_API, {
                    "action": "wbgetentities", "ids": "|".join(batch), "props": "labels|claims|sitelinks",
                    "languages": "en|mul", "format": "json", "maxlag": "5"})
            except LookupFailed as error:
                log(f"    wbgetentities failed for {len(batch)} IDs: {error}")
                self.stats["entity failed"] += len(batch)
                continue
            fetched = {}
            for key, entity in (response.get("entities") or {}).items():
                if not isinstance(entity, dict):
                    continue
                if "missing" in entity:
                    fetched[entity.get("id", key)] = {"missing": True}
                    continue
                summary = summarise_entity(entity)
                fetched[key] = summary
                fetched[summary["id"]] = summary
                source = (entity.get("redirects") or {}).get("from")
                if source:
                    fetched[source] = summary
            values = {qid: fetched.get(qid, {"missing": True}) for qid in batch}
            self.cache.put_many("entity", values)
            found.update(values)
            self.stats["entity fetched"] += len(batch)
            done += len(batch)
            self._progress("entities", done, len(batch), len(missing), started)
        return found

    def labels(self, qids):
        """English (else multilingual) labels, e.g. of movements."""
        found, missing = self._cached("label", qids)
        for batch in batches(missing, ENTITY_BATCH):
            try:
                response = self.http.get_json(WIKIDATA_API, {
                    "action": "wbgetentities", "ids": "|".join(batch), "props": "labels",
                    "languages": "en|mul", "format": "json", "maxlag": "5"})
            except LookupFailed as error:
                log(f"    labels failed for {len(batch)} IDs: {error}")
                self.stats["label failed"] += len(batch)
                continue
            values = {}
            for key, entity in (response.get("entities") or {}).items():
                if isinstance(entity, dict) and "missing" not in entity:
                    values[key] = {"label": entity_label(entity)}
                    source = (entity.get("redirects") or {}).get("from")
                    if source:
                        values[source] = values[key]
            values = {qid: values.get(qid, {}) for qid in batch}
            self.cache.put_many("label", values)
            found.update(values)
        return {qid: value.get("label") for qid, value in found.items() if value.get("label")}

    # Works: Wikipedia sitelinks and movements through SPARQL, a few hundred per query.

    WORK_QUERY = """SELECT ?item (COUNT(DISTINCT ?article) AS ?wikipedias) (SAMPLE(?links) AS ?sitelinks)
  (GROUP_CONCAT(DISTINCT STRAFTER(STR(?movement), "/entity/"); separator=" ") AS ?movements) WHERE {
  VALUES ?item { %s }
  OPTIONAL { ?item wikibase:sitelinks ?links . }
  OPTIONAL { ?article schema:about ?item . FILTER(CONTAINS(STR(?article), ".wikipedia.org/")) }
  OPTIONAL { ?item wdt:P135 ?movement . }
} GROUP BY ?item"""

    def works(self, qids):
        found, missing = self._cached("work", qids)
        if missing:
            log(f"  Wikidata works (SPARQL): {len(missing)} to fetch ({len(found)} cached)")
        started, done = time.monotonic(), 0
        pending = list(batches(missing, SPARQL_BATCH))
        while pending:
            batch = pending.pop(0)
            query = self.WORK_QUERY % " ".join("wd:" + qid for qid in batch)
            splittable = len(batch) > SPARQL_MIN_SPLIT
            try:
                response = self.http.get_json(WIKIDATA_SPARQL, {"query": query, "format": "json"},
                                              accept="application/sparql-results+json", attempts=4, timeout=70,
                                              split_slow=splittable)
            except LookupFailed as error:
                if error.slow and splittable:  # a query that ran too long may succeed in halves
                    half = len(batch) // 2
                    log(f"    SPARQL too slow for {len(batch)} works ({error}); trying halves")
                    pending[:0] = [batch[:half], batch[half:]]
                else:
                    log(f"    SPARQL failed for {len(batch)} works: {error}")
                    self.stats["work failed"] += len(batch)
                continue
            values = {qid: {"wp": 0, "sl": 0, "m": []} for qid in batch}
            for row in response.get("results", {}).get("bindings", []):
                qid = row.get("item", {}).get("value", "").rsplit("/", 1)[-1]
                if qid not in values:
                    continue
                movements = [m for m in row.get("movements", {}).get("value", "").split() if QID.match(m)]
                values[qid] = {"wp": _int(row.get("wikipedias", {}).get("value")),
                               "sl": _int(row.get("sitelinks", {}).get("value")),
                               "m": sorted(set(movements), key=lambda m: int(m[1:]))}
            self.cache.put_many("work", values)
            found.update(values)
            self.stats["work fetched"] += len(batch)
            done += len(batch)
            self._progress("works", done, len(batch), len(missing), started)
        return found

    # Portraits: Commons imageinfo, 50 files per call, 400 px thumbnails.

    def files(self, names):
        found, missing = self._cached("file", names)
        if missing:
            log(f"  Commons files: {len(missing)} to fetch ({len(found)} cached)")
        started, done = time.monotonic(), 0
        for batch in batches(missing, COMMONS_BATCH, lambda name: quoted_length("File:" + name)):
            params = {"action": "query", "format": "json", "formatversion": "2", "prop": "imageinfo",
                      "iiprop": "url|extmetadata", "iiurlwidth": "400",
                      "iiextmetadatafilter": "Artist|LicenseShortName", "iiextmetadatalanguage": "en",
                      "titles": "|".join("File:" + name for name in batch)}
            try:
                query = self._query_all(COMMONS_API, params)
            except LookupFailed as error:
                log(f"    Commons failed for {len(batch)} files: {error}")
                self.stats["file failed"] += len(batch)
                continue
            values = {}
            for name in batch:
                page = query["pages"].get(query["resolve"]("File:" + name))
                info = ((page or {}).get("imageinfo") or [None])[0]
                if not isinstance(info, dict) or not info.get("thumburl"):
                    values[name] = {"missing": True}
                    continue
                metadata = info.get("extmetadata") or {}
                values[name] = {
                    "thumb": strip_tracking(info["thumburl"]),
                    "page": info.get("descriptionurl"),
                    "artist": one_line((metadata.get("Artist") or {}).get("value"), 150),
                    "license": one_line((metadata.get("LicenseShortName") or {}).get("value"), 80),
                }
            self.cache.put_many("file", values)
            found.update(values)
            self.stats["file fetched"] += len(batch)
            done += len(batch)
            self._progress("files", done, len(batch), len(missing), started)
        return found

    # Bios: English Wikipedia intro extracts, 20 titles per call, redirects followed.

    def extracts(self, titles):
        found, missing = self._cached("extract", titles)
        if missing:
            log(f"  Wikipedia extracts: {len(missing)} to fetch ({len(found)} cached)")
        started, done = time.monotonic(), 0
        for batch in batches(missing, EXTRACT_BATCH, quoted_length):
            params = {"action": "query", "format": "json", "formatversion": "2", "prop": "extracts",
                      "exintro": "1", "explaintext": "1", "exsentences": "3", "exlimit": str(EXTRACT_BATCH),
                      "redirects": "1", "titles": "|".join(batch)}
            try:
                query = self._query_all(WIKIPEDIA_API, params)
            except LookupFailed as error:
                log(f"    Wikipedia failed for {len(batch)} titles: {error}")
                self.stats["extract failed"] += len(batch)
                continue
            values = {}
            for title in batch:
                page = query["pages"].get(query["resolve"](title))
                if not page or page.get("missing") or page.get("invalid"):
                    values[title] = {"missing": True}
                    continue
                values[title] = {"title": page.get("title", title), "extract": page.get("extract") or ""}
            self.cache.put_many("extract", values)
            found.update(values)
            self.stats["extract fetched"] += len(batch)
            done += len(batch)
            self._progress("extracts", done, len(batch), len(missing), started)
        return found

    def _query_all(self, api, params):
        """A MediaWiki action=query with its continuations: pages by title, and a function from a
        requested title to the page's title (after normalisation and redirects)."""
        pages, aliases, extra = {}, {}, {}
        for _ in range(20):
            response = self.http.get_json(api, dict(params, **extra))
            query = response.get("query") or {}
            for key in ("normalized", "redirects", "converted"):
                for entry in query.get(key) or []:
                    if isinstance(entry, dict) and "from" in entry and "to" in entry:
                        aliases[entry["from"]] = entry["to"]
            for page in query.get("pages") or []:
                if isinstance(page, dict) and "title" in page:
                    merged = pages.setdefault(page["title"], {})
                    for field, value in page.items():
                        if value or field not in merged:
                            merged[field] = value
            if "continue" not in response:
                break
            extra = {k: v for k, v in response["continue"].items()}

        def resolve(title):
            for _ in range(5):
                if title not in aliases:
                    break
                title = aliases[title]
            return title
        return {"pages": pages, "resolve": resolve}


def _int(value):
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        return 0


def entity_label(entity):
    labels = entity.get("labels") or {}
    for language in ("en", "mul"):
        value = (labels.get(language) or {}).get("value")
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def best_values(claims, prop):
    """A property's values, preferred rank first, deprecated and value-less statements left out."""
    statements = [s for s in (claims.get(prop) or []) if isinstance(s, dict) and s.get("rank") != "deprecated"]
    statements.sort(key=lambda s: 0 if s.get("rank") == "preferred" else 1)
    values = []
    for statement in statements:
        snak = statement.get("mainsnak") or {}
        if snak.get("snaktype") == "value" and "datavalue" in snak:
            values.append(snak["datavalue"].get("value"))
    return values


def claim_year(claims, prop):
    for value in best_values(claims, prop):
        if not isinstance(value, dict) or not isinstance(value.get("time"), str):
            continue
        if _int(value.get("precision")) < 9:  # decade, century or vaguer
            continue
        match = re.match(r"^([+-]?)([0-9]+)-", value["time"])
        if match and match.group(1) != "-" and int(match.group(2)) > 0:
            return int(match.group(2))
    return None


def summarise_entity(entity):
    claims = entity.get("claims") or {}
    sitelinks = entity.get("sitelinks") or {}
    images = [v for v in best_values(claims, "P18") if isinstance(v, str) and v.strip()]
    movements = []
    for value in best_values(claims, "P135"):
        qid = value.get("id") if isinstance(value, dict) else None
        if isinstance(qid, str) and QID.match(qid) and qid not in movements:
            movements.append(qid)
    summary = {
        "id": entity.get("id"),
        "label": entity_label(entity),
        "born": claim_year(claims, "P569"),
        "died": claim_year(claims, "P570"),
        "image": images[0].strip() if images else None,
        "movements": movements,
        "enwiki": (sitelinks.get("enwiki") or {}).get("title"),
        "wikipedias": sum(1 for site in sitelinks if site.endswith("wiki") and site not in NON_WIKIPEDIA_SITES),
    }
    return {key: value for key, value in summary.items() if value not in (None, [])}


def strip_tracking(url):
    parts = urllib.parse.urlsplit(url)
    query = [(k, v) for k, v in urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
             if not k.startswith("utm_")]
    return urllib.parse.urlunsplit(parts._replace(query=urllib.parse.urlencode(query)))


def wikipedia_url(title):
    return "https://en.wikipedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_"), safe="_()',!:-.~*/")


def clean_bio(extract):
    """Plain text from TextExtracts, with the residue of removed pronunciation spans tidied away:
    "Oscar-Claude Monet (UK: , US: ; French: [klod mɔnɛ]; 14 November 1840 – …)" keeps the dates only."""
    text = " ".join(CONTROL.sub(" ", extract or "").split())

    def tidy(match):
        inner = match.group(1)
        if ":" not in inner and "[" not in inner and "listen" not in inner.lower():
            return match.group(0)
        kept = [part.strip() for part in inner.split(";")]
        kept = [part for part in kept
                if part and "[" not in part
                and not re.fullmatch(r"(?:[A-Z][\w .'-]*:\s*,?\s*)+", part)
                and not re.search(r"(?i)\blisten\b|\bpronounced\b|\bpronunciation\b", part)]
        return "(" + "; ".join(kept) + ")" if kept else ""

    text = re.sub(r"\(([^()]*)\)", tidy, text)
    text = re.sub(r"\s+([,.;])", r"\1", text)
    text = " ".join(text.split())
    return clip(text, BIO_LIMIT) if text else None


def portrait_credit(file_info):
    artist, license_name = file_info.get("artist"), file_info.get("license")
    if artist and license_name:
        return f"Photo: {artist}, {license_name}"
    if artist or license_name:
        return f"Photo: {artist or license_name}"
    return None


# MARK: - Model

class Work:
    __slots__ = ("id", "museum_id", "title", "raw_artist", "artist_qid", "qid", "year", "year_span", "year_bare",
                 "medium", "on_view", "english", "image", "artist", "popularity", "rank", "movement", "sitelinks",
                 "reach", "views", "article", "height_cm", "width_cm")

    def __init__(self, **fields):
        for name in self.__slots__:
            setattr(self, name, fields.get(name))


class Artist:
    __slots__ = ("id", "name", "qid", "born", "died", "wikipedias", "image", "movements", "enwiki", "works",
                 "popularity", "rank", "portrait", "credit", "page", "bio", "bio_url")

    def __init__(self, **fields):
        for name in self.__slots__:
            setattr(self, name, fields.get(name))
        self.works = []


# MARK: - Sizes (docs/search.md "Sizes")

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sizes"))
from build_corrections import read_size  # noqa: E402  (the app's reader, TombstoneLabel.readDetails)

# Corrected sizes by artwork ID (tools/sizes; the bucket's v1/sizes.json), read in main().
SIZE_CORRECTIONS = {}


def size_possible(size):
    """Not a garbled line ("4e+07 cm × 106800 cm" reads as 0.7 × 10,680 cm): at least 1 cm a side, at
    most 150 m, and no thinner than 1:150 (the longest handscrolls are about 1:50)."""
    return min(size) >= 1 and max(size) <= 15000 and max(size) / min(size) <= 150


def load_size_corrections(out):
    path = os.path.join(out, "v1", "sizes.json")
    try:
        with open(path, encoding="utf-8") as f:
            sizes = json.load(f).get("sizes") or {}
    except (OSError, ValueError):
        log(f"  warning: no size corrections at {relative(path)}; sizes come from the packs' details only")
        return
    SIZE_CORRECTIONS.update({key: tuple(value) for key, value in sizes.items() if len(value) == 2})


# MARK: - Reading the packs

CATALOG_KEY = "v1/catalog.json"


def uploaded_record_for(catalog_path):
    """build/cloud/.uploaded.json beside build/cloud/v1/catalog.json: what tools/packs/publish_r2.py
    has uploaded (SHA-256 per key)."""
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(catalog_path))), ".uploaded.json")


def describe(ids, limit=8):
    ids = sorted(ids)
    return ", ".join(ids[:limit]) + (f" and {len(ids) - limit} more" if len(ids) > limit else "")


def load_catalog(path, only, include_unpublished=False):
    """(museums to index, reasons the build isn't exactly the live catalog's packs).

    The spec indexes the *live* catalog: a pack counts as published when publish_r2.py's record
    (build/cloud/.uploaded.json) has its pack.aar with the catalog's SHA-256. Packs built but not
    uploaded yet are left out (phones don't have those museums), unless `include_unpublished`."""
    try:
        with open(path, "rb") as f:
            data = f.read()
        catalog = json.loads(data)
        if not isinstance(catalog, dict):
            raise ValueError("not an object")
    except (OSError, ValueError) as error:
        raise BuildError(f"can't read the catalog {relative(path)}: {error}")
    museums = []
    for museum in catalog.get("museums") or []:
        pack = museum.get("pack") if isinstance(museum, dict) else None
        if not isinstance(pack, dict) or not isinstance(museum.get("id"), str) or not isinstance(pack.get("version"), str):
            continue
        museums.append(museum)
    museums.sort(key=lambda m: m["id"])
    if not museums:
        raise BuildError("the catalog lists no packs")

    reasons = []
    record_path = uploaded_record_for(path)
    try:
        with open(record_path, encoding="utf-8") as f:
            uploaded = json.load(f)
        if not isinstance(uploaded, dict):
            raise ValueError("not an object")
    except (OSError, ValueError) as error:
        if not include_unpublished:
            raise BuildError(f"can't tell which packs are published: {relative(record_path)} (tools/packs/publish_r2.py's "
                             f"record) is unreadable ({error}). Pass --include-unpublished to index them all anyway")
        uploaded = None
        reasons.append(f"which packs are published is unknown ({relative(record_path)}: {error})")
    if uploaded is not None and uploaded.get(CATALOG_KEY) != hashlib.sha256(data).hexdigest():
        reasons.append(f"{relative(path)} has changes tools/packs/publish_r2.py hasn't uploaded yet")

    def is_live(museum):
        if uploaded is None:
            return False
        url, sha256 = museum["pack"].get("url"), museum["pack"].get("sha256")
        if isinstance(url, str) and re.match(r"^[a-z][a-z0-9+.-]*:", url):
            return True  # an absolute URL: hosted elsewhere, as publish_r2.py treats it
        return isinstance(url, str) and isinstance(sha256, str) and uploaded.get("v1/" + url) == sha256

    live = {m["id"] for m in museums if is_live(m)}
    if only:
        unknown = sorted(set(only) - {m["id"] for m in museums})
        if unknown:
            raise BuildError(f"not in the catalog with a pack: {', '.join(unknown)}")
        museums = [m for m in museums if m["id"] in only]
    unpublished = [m["id"] for m in museums if m["id"] not in live]
    if unpublished and include_unpublished:
        reasons.append(f"includes {len(unpublished)} pack(s) not published yet: {describe(unpublished)}")
    elif unpublished:
        if only:
            raise BuildError(f"not published yet: {describe(unpublished)}. Publish with tools/packs/publish_r2.py "
                             f"first, or pass --include-unpublished")
        log(f"warning: leaving out {len(unpublished)} pack(s) the bucket doesn't have yet: {describe(unpublished)} "
            f"(run tools/packs/publish_r2.py, then build again)")
        reasons.append(f"left out {len(unpublished)} pack(s) not published yet: {describe(unpublished)}")
        museums = [m for m in museums if m["id"] in live]
    if only and {m["id"] for m in museums} != live:
        reasons.append(f"--museums: {len(museums)} of the {len(live)} published museums")
    if not museums:
        raise BuildError("the catalog lists no published packs (pass --include-unpublished to index them anyway)")
    return museums, reasons


def load_ranks(path):
    try:
        with open(path, encoding="utf-8") as f:
            entries = json.load(f)
    except (OSError, ValueError) as error:
        log(f"warning: no museum ranks ({error}); every museum counts as rank {UNKNOWN_MUSEUM_RANK}")
        return {}
    ranks = {}
    for entry in entries if isinstance(entries, list) else []:
        if isinstance(entry, dict) and isinstance(entry.get("id"), str) and isinstance(entry.get("rank"), int):
            ranks[entry["id"]] = min(max(entry["rank"], 1), UNKNOWN_MUSEUM_RANK)
    return ranks


PageViews = collections.namedtuple("PageViews", "artists aliases artworks articles exported_at")


def load_pageviews(path):
    """tools/search/export_pageviews.py's file: artist ID → views, name-only artist ID → QID,
    artwork ID → views and artwork ID → the article they're of."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        raise BuildError(f"no page views at {relative(path)}: run tools/search/export_pageviews.py "
                         "(docs/search.md \"Popularity\"), or pass --pageviews")
    except (OSError, ValueError) as error:
        raise BuildError(f"can't read the page views at {relative(path)}: {error}")
    if not isinstance(data, dict) or data.get("formatVersion") != PAGEVIEWS_FORMAT_VERSION:
        raise BuildError(f"{relative(path)} isn't page views in format {PAGEVIEWS_FORMAT_VERSION}: "
                         "run tools/search/export_pageviews.py again")

    def entries(key, valid, what, required=True):
        value = data.get(key)
        if not isinstance(value, dict) or (required and not value):
            raise BuildError(f"{relative(path)} has no {key}")
        bad = [k for k, v in value.items() if not valid(k, v)]
        if bad:
            raise BuildError(f"{relative(path)}: {len(bad)} {key} without {what} ({describe(bad)})")
        return value

    def views(_, v):
        return isinstance(v, int) and not isinstance(v, bool) and v >= 0

    artists = entries("artists", views, "a whole number of views")
    aliases = entries("aliases", lambda k, v: k.startswith("n:") and isinstance(v, str) and bool(QID.match(v)),
                      "an n: ID and a QID", required=False)
    artworks = entries("artworks", views, "a whole number of views")
    articles = entries("articles", lambda k, v: k in artworks and isinstance(v, str) and bool(v.strip()),
                       "views and an article title")
    return PageViews(artists, aliases, artworks, articles, data.get("exportedAt"))


MUSEUMS_SKIPPED = "museums skipped (pack unreadable)"
IMAGES_MISSING = "images missing (work skipped)"


def safe_relative_path(path):
    return (isinstance(path, str) and path and not path.startswith(("/", "~")) and "\\" not in path
            and "\0" not in path and all(part not in ("", ".", "..") for part in path.split("/")))


def read_packs(museums, out, cache, details_db, current_year, counts, dropped_years):
    """Every artwork of every pack (first of a duplicated ID wins), with its image hashed and
    hard-linked into <out>/v1/images/. Longer texts go to `details_db`, not memory. Years that
    turned out to be artists' life dates are counted per museum in `dropped_years`."""
    works, images, read = [], {}, []
    images_dir = os.path.join(out, "v1", "images")
    for museum in museums:
        museum_id, version = museum["id"], museum["pack"]["version"]
        pack_dir = os.path.join(PACKS, museum_id, version, "pack")
        try:
            with open(os.path.join(pack_dir, "artworks.json"), encoding="utf-8") as f:
                records = json.load(f)
            if not isinstance(records, list):
                raise ValueError("not a list")
        except (OSError, ValueError) as error:
            log(f"  warning: skipping {museum_id}: can't read {relative(pack_dir)}/artworks.json ({error})")
            counts[MUSEUMS_SKIPPED] += 1
            continue
        try:
            with open(os.path.join(pack_dir, "manifest.json"), encoding="utf-8") as f:
                manifest = json.load(f)
            if manifest.get("version") != version or (manifest.get("museum") or {}).get("id") != museum_id:
                log(f"  warning: {relative(pack_dir)}/manifest.json is for {(manifest.get('museum') or {}).get('id')} "
                    f"{manifest.get('version')}, the catalog says {museum_id} {version}")
                counts["manifests not matching the catalog"] += 1
        except (OSError, ValueError, AttributeError) as error:
            log(f"  warning: {museum_id}: can't read manifest.json ({error})")
            counts["manifests unreadable"] += 1

        # Hash the images (cached by path, size and modification time), then link them.
        candidates = []
        seen = set()
        for record in records:
            if not isinstance(record, dict):
                counts["records not objects"] += 1
                continue
            object_number = record.get("id")
            if not isinstance(object_number, str) or not object_number.strip():
                counts["records without an ID"] += 1
                continue
            artwork_id = f"{museum_id}/{object_number}"
            if artwork_id in seen:
                counts["duplicate IDs (first kept)"] += 1
                continue
            seen.add(artwork_id)
            image = record.get("image")
            path = os.path.join(pack_dir, image) if safe_relative_path(image) else None
            try:
                stat = os.stat(path) if path else None
            except OSError:
                stat = None
            if not stat or not os.path.isfile(path) or stat.st_size == 0:
                counts[IMAGES_MISSING] += 1
                continue
            candidates.append((artwork_id, record, path, stat))
        keys = {path: f"{relative(path)}|{stat.st_size}|{stat.st_mtime_ns}" for _, _, path, stat in candidates}
        hashes = cache.get_many("sha1", keys.values())
        new_hashes = {}
        for path, key in keys.items():
            if key not in hashes:
                digest = hashlib.sha1()
                with open(path, "rb") as f:
                    for chunk in iter(lambda: f.read(1 << 20), b""):
                        digest.update(chunk)
                new_hashes[key] = digest.hexdigest()[:20]
        cache.put_many("sha1", new_hashes)
        hashes.update(new_hashes)

        rows = []
        for artwork_id, record, path, stat in candidates:
            image_hash = hashes[keys[path]]
            image_key = f"{museum_id}/{image_hash}"
            link_image(path, os.path.join(images_dir, museum_id, image_hash + ".jpg"), stat, counts)
            images[artwork_id] = {"path": relative(path), "key": f"images/{image_key}.jpg", "size": stat.st_size}

            artist_qid = record.get("artistWikidataID")
            qid = record.get("wikidataID")
            writeup = paragraphs(record.get("writeup"), LONG_LIMIT)
            gallery_text = paragraphs(record.get("galleryText"), LONG_LIMIT)
            on_view = record.get("onView")
            creator_info = one_line(record.get("creatorInfo"), SHORT_LIMIT)
            details_text = paragraphs(record.get("details"), SHORT_LIMIT)
            year, year_span, life_years = year_made(record.get("creatorInfo"), current_year)
            size = SIZE_CORRECTIONS.get(artwork_id) or read_size(record.get("details"))[1]
            if size and not size_possible(size):
                counts["sizes left out as impossible"] += 1
                size = None
            if life_years:
                dropped_years[museum_id] += 1
            work = Work(
                id=artwork_id, museum_id=museum_id,
                title=one_line(record.get("title"), TITLE_LIMIT) or "Untitled",
                raw_artist=record.get("artist") if isinstance(record.get("artist"), str) else None,
                artist_qid=artist_qid if isinstance(artist_qid, str) and QID.match(artist_qid) else None,
                qid=qid if isinstance(qid, str) and QID.match(qid) else None,
                year=year, year_span=year_span, year_bare=is_bare_year(record.get("creatorInfo"), year),
                medium=medium_of(details_text),
                on_view=on_view if isinstance(on_view, bool) else True,  # as the app reads packs
                english=bool(writeup or gallery_text), image=image_key,
                height_cm=round(size[0], 2) if size else None, width_cm=round(size[1], 2) if size else None)
            if size:
                counts["works with a size"] += 1
            works.append(work)
            details = {"creatorInfo": creator_info, "details": details_text,
                       "description": writeup or gallery_text, "url": web_url(record.get("url")),
                       "imageURL": image_url(record.get("imageURL")), "wikidataID": work.qid}
            details = {key: value for key, value in details.items() if value is not None}
            rows.append((artwork_id, fnv1a32(artwork_id.encode("utf-8")), dumps(details)))
        details_db.executemany("INSERT INTO details (id, hash, json) VALUES (?, ?, ?)", rows)
        details_db.commit()
        counts["museums read"] += 1
        read.append(museum_id)
    return works, images, read


def link_image(source, destination, stat, counts):
    """Hard-links a pack image to its published path (`<hash>.jpg`: same name, same bytes)."""
    try:
        existing = os.stat(destination)
    except FileNotFoundError:
        existing = None
    if existing is not None:
        if (existing.st_ino, existing.st_dev) == (stat.st_ino, stat.st_dev) or existing.st_size == stat.st_size:
            counts["images already linked"] += 1
            return
        os.remove(destination)
    os.makedirs(os.path.dirname(destination), exist_ok=True)
    try:
        os.link(source, destination)
        counts["images linked"] += 1
    except OSError:
        shutil.copyfile(source, destination)  # another volume: a copy is the closest thing
        counts["images copied (couldn't hard-link)"] += 1


# MARK: - Artists

def resolve_artists(works, entities, counts, aliases=None):
    """Gives every work its Artist (or None), per docs/search.md "Artists". `aliases` (n: ID → QID,
    from the page views) merges a name-only artist into the QID artist it was matched to, unless
    its works are dated outside that artist's life."""
    def canonical(qid):
        entity = entities.get(qid) or {}
        target = entity.get("id")
        return target if isinstance(target, str) and QID.match(target) else qid

    parsed = {}
    for work in works:
        if work.raw_artist is not None and work.raw_artist not in parsed:
            parsed[work.raw_artist] = normalise_artist(work.raw_artist)

    # Names that mean a QID: the English labels of the QID artists, and other works' spellings.
    by_label, by_spelling = collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter)
    qid_works = collections.Counter()
    spellings = collections.defaultdict(collections.Counter)
    for work in works:
        if work.artist_qid:
            qid = canonical(work.artist_qid)
            qid_works[qid] += 1
            name = parsed.get(work.raw_artist) if work.raw_artist is not None else None
            if name:
                by_spelling[fold(name[0])][qid] += 1
                spellings[qid][name[0]] += 1
    for qid in qid_works:
        label = (entities.get(qid) or {}).get("label")
        if label:
            by_label[fold(label)][qid] += qid_works[qid]

    def known(counter):
        """The QIDs with Wikidata details (an offline build hasn't looked every QID up)."""
        return [qid for qid in counter if (entities.get(qid) or {}).get("label")]

    def pick(counter):
        return min(known(counter) or counter, key=lambda qid: (-counter[qid], int(qid[1:])))

    def spelling_claims(folded):
        """Whether a spelling decides a name's artist ahead of a page-view alias: not when only
        QIDs without Wikidata details use it (three works spelled "Jean François Millet" with an
        unknown namesake's QID mustn't take the Louvre's and Art Institute's from Jean-François
        Millet, whom the alias names)."""
        return folded in by_spelling and bool(known(by_spelling[folded]))

    # Aliases apply to names neither a label nor a known artist's spelling claims (and not after
    # "Unknown,"), and only when no such work is dated before the artist was born or long after
    # they died (a 1925 photo studio "Rembrand").
    alias_years = collections.defaultdict(list)
    for work in works:
        if (aliases and not work.artist_qid and work.raw_artist is not None and parsed.get(work.raw_artist)
                and not parsed[work.raw_artist][1]):
            folded = fold(parsed[work.raw_artist][0])
            key = "n:" + clip(folded, NAME_LIMIT)
            if key in aliases and folded not in by_label and not spelling_claims(folded) and work.year is not None:
                alias_years[key].append(work.year)
    usable_aliases = {}
    for key, target in (aliases or {}).items():
        qid = canonical(target)
        entity = entities.get(qid)
        if not entity or qid in UNKNOWN_ARTIST_QIDS:
            counts["page-view aliases unused (artist not looked up)"] += 1
            continue
        born, died = entity.get("born"), entity.get("died")
        if any((born is not None and year < born) or (died is not None and year > died + ALIAS_YEARS_AFTER_DEATH)
               for year in alias_years[key]):
            counts["page-view aliases rejected (works dated outside the artist's life)"] += 1
            continue
        usable_aliases[key] = qid

    artists = {}
    for work in works:
        qid, name = None, None
        if work.artist_qid:
            qid = canonical(work.artist_qid)
        elif work.raw_artist is not None and parsed.get(work.raw_artist):
            name, needs_qid = parsed[work.raw_artist]
            folded = fold(name)
            alias = None if needs_qid else usable_aliases.get("n:" + clip(folded, NAME_LIMIT))
            if folded in by_label:
                qid = pick(by_label[folded])
                counts["works given a QID artist by label"] += 1
            elif folded in by_spelling and (spelling_claims(folded) or not alias):
                qid = pick(by_spelling[folded])
                counts["works given a QID artist by spelling"] += 1
            elif needs_qid:
                name = None
            elif alias:
                qid = alias
                counts["works given a QID artist by page-view alias"] += 1
        if qid:
            entity = entities.get(qid) or {}
            label = entity.get("label")
            display = label or (spellings[qid].most_common(1)[0][0] if spellings[qid] else name)
            if qid in UNKNOWN_ARTIST_QIDS or not display or is_unknown(display):
                work.artist = None
                continue
            artist = artists.get(qid)
            if artist is None:
                artist = artists[qid] = Artist(
                    id=qid, qid=qid, name=clip(display, NAME_LIMIT), born=entity.get("born"),
                    died=entity.get("died"), wikipedias=entity.get("wikipedias", 0), image=entity.get("image"),
                    movements=entity.get("movements") or [], enwiki=entity.get("enwiki"))
            work.artist = artist
        elif name:
            key = "n:" + clip(fold(name), NAME_LIMIT)
            artist = artists.get(key)
            if artist is None:
                artist = artists[key] = Artist(id=key, name=None, wikipedias=0, movements=[])
                artist.name = collections.Counter()  # the most common spelling wins, below
            artist.name[name] += 1
            work.artist = artist
        else:
            work.artist = None
    for artist in artists.values():
        if isinstance(artist.name, collections.Counter):
            artist.name = min(artist.name, key=lambda n: (-artist.name[n], n))
    for work in works:
        if work.artist:
            work.artist.works.append(work)
    return artists


# MARK: - Popularity, rows

def rank_everything(works, artists, work_stats, museum_ranks, pageviews):
    """Popularity, per docs/search.md "Popularity": page views first, then reach to break ties."""
    artist_views, work_views = pageviews.artists, pageviews.artworks
    top_artist = math.log10(1 + max(artist_views.values(), default=0)) or 1.0
    top_work = math.log10(1 + max(work_views.values(), default=0)) or 1.0
    for work in works:
        stats = work_stats.get(work.qid) if work.qid else None
        work.sitelinks = (stats or {}).get("wp", 0)
        artist_links = work.artist.wikipedias if work.artist else 0
        museum_rank = museum_ranks.get(work.museum_id, UNKNOWN_MUSEUM_RANK)
        reach = (4.0 * math.log1p(work.sitelinks) + 1.5 * math.log1p(artist_links)
                 + 1.0 * (1 - (museum_rank - 1) / 999)
                 + (0.3 if work.english else 0) + (0.2 if work.on_view else 0))
        work.reach = round(reach, 9)
        work.views = work_views.get(work.id, 0)
        work.article = pageviews.articles.get(work.id)
        artist_score = math.log10(1 + artist_views.get(work.artist.id, 0)) / top_artist if work.artist else 0.0
        work_score = math.log10(1 + work.views) / top_work
        work.popularity = round(PAGEVIEW_WEIGHT * work_score + (1 - PAGEVIEW_WEIGHT) * artist_score, 9)
        own = (stats or {}).get("m") or []
        work.movement = own[0] if own else (work.artist.movements[0] if work.artist and work.artist.movements else None)
    works.sort(key=lambda w: (-w.popularity, -w.reach, w.id))
    for rank, work in enumerate(works, 1):
        work.rank = rank
    ordered = sorted(artists.values(), key=lambda a: (
        -round(1.5 * math.log1p(a.wikipedias or 0) + math.log1p(len(a.works)) / 4, 9), a.id))
    for rank, artist in enumerate(ordered, 1):
        artist.rank = rank
        artist.popularity = 1.5 * math.log1p(artist.wikipedias or 0) + math.log1p(len(artist.works)) / 4
        artist.works.sort(key=lambda w: w.rank)
    return ordered


def is_placeholder_title(work):
    """A title that's only the work's object number or a Wikidata ID ("5120", "Q125973464")."""
    title = work.title.strip()
    return bool(QID.match(title)) or title == work.id.split("/", 1)[-1].strip()


def pick_works(candidates, limit, per_museum=PER_MUSEUM):
    """Up to `limit` works in the given order, at most 2 per artist and `per_museum` per museum
    (None: no limit), one per Wikidata ID and one per Wikipedia article (a series' versions share
    one), none titled only with an object number or QID."""
    chosen, per_artist, from_museum, seen = [], collections.Counter(), collections.Counter(), set()
    for work in candidates:
        if (work.qid and work.qid in seen) or (work.article and ("article", work.article) in seen):
            continue
        if is_placeholder_title(work):
            continue
        if work.artist and per_artist[work.artist.id] >= PER_ARTIST:
            continue
        if per_museum is not None and from_museum[work.museum_id] >= per_museum:
            continue
        chosen.append(work)
        if work.artist:
            per_artist[work.artist.id] += 1
        from_museum[work.museum_id] += 1
        if work.qid:
            seen.add(work.qid)
        if work.article:
            seen.add(("article", work.article))
        if len(chosen) == limit:
            break
    return chosen


def distinct_works(works, limit):
    """The first `limit` works, skipping a repeat of an earlier one's Wikidata ID or Wikipedia
    article (versions of one series); when there aren't enough, the skipped ones fill the rest."""
    first, repeats, seen = [], [], set()
    for work in works:
        keys = {k for k in (work.qid, work.article and ("article", work.article)) if k}
        (repeats if keys & seen else first).append(work)
        seen |= keys
        if len(first) == limit:
            return first
    return first + repeats[:limit - len(first)]


def artwork_summary(work, museum_names):
    summary = {"id": work.id, "title": work.title}
    if work.artist:
        summary["artist"] = work.artist.name
        summary["artistID"] = work.artist.id
    summary["museumID"] = work.museum_id
    summary["museumName"] = museum_names[work.museum_id]
    if work.year is not None:
        summary["year"] = work.year
    summary["image"] = work.image
    return summary


def artist_summary(artist):
    summary = {"id": artist.id, "name": artist.name}
    if artist.born is not None:
        summary["born"] = artist.born
    if artist.died is not None:
        summary["died"] = artist.died
    if artist.portrait:
        summary["portraitURL"] = artist.portrait
    summary["workCount"] = len(artist.works)
    return summary


def movement_candidates(works):
    totals, counts = collections.Counter(), collections.Counter()
    for work in works:
        if work.movement:
            totals[work.movement] += work.popularity
            counts[work.movement] += 1
    eligible = [m for m in totals if counts[m] >= MOVEMENT_MIN_WORKS]
    return sorted(eligible, key=lambda m: (-round(totals[m], 9), int(m[1:])))


def century_of(year):
    """The CENTURIES row a year made falls in, or None (before 1000, or no year)."""
    if year is None:
        return None
    for row_id, _, first, last in CENTURIES:
        if first <= year and (last is None or year <= last):
            return row_id
    return None


def century_row_of(work):
    """The century row a work can be in: its year's, unless the year is a round hundred (Wikidata
    gives a date known only to the century or millennium as one: "1900" for a work of the 19th
    century, "2000" for one of the 2nd millennium) or, per its artist's Wikidata dates, after the
    artist died or before they turned 10."""
    year = work.year
    if year is None or year % 100 == 0:
        return None
    artist = work.artist
    if artist and ((artist.died is not None and year > artist.died)
                   or (artist.born is not None and year < artist.born + 10)):
        return None
    return century_of(year)


def browse_rows(works, ordered_artists, movement_order, movement_labels, museums, museum_ranks, museum_names):
    """docs/search.md "Browse rows". `works` are in rank order, so every row's candidates are too."""
    shown_ids, shown_qids, shown_articles = set(), set(), set()

    def artwork_row(row_id, title, candidates, limit, per_museum=PER_MUSEUM, unseen_first=False):
        if unseen_first:  # works no earlier row shows come first, then the rest, each in rank order
            seen = [w for w in candidates if w.id in shown_ids or (w.qid and w.qid in shown_qids)
                    or (w.article and w.article in shown_articles)]
            seen_ids = {w.id for w in seen}
            candidates = [w for w in candidates if w.id not in seen_ids] + seen
        chosen = pick_works(candidates, limit, per_museum)
        shown_ids.update(w.id for w in chosen)
        shown_qids.update(w.qid for w in chosen if w.qid)
        shown_articles.update(w.article for w in chosen if w.article)
        return {"id": row_id, "title": title, "kind": "artworks",
                "artworks": [artwork_summary(w, museum_names) for w in chosen]}

    rows = [artwork_row("popular", "Most Popular", works, POPULAR_ROW)]
    famous = [a for a in ordered_artists if a.portrait][:ARTIST_ROW]
    rows.append({"id": "artists", "title": "Famous Artists", "kind": "artists",
                 "artists": [artist_summary(a) for a in famous]})

    by_movement = collections.defaultdict(list)
    for work in works:
        if work.movement:
            by_movement[work.movement].append(work)
    added = 0
    for movement in movement_order:
        label = movement_labels.get(movement)
        if not label:
            continue
        rows.append(artwork_row(f"movement-{movement}", label[:1].upper() + label[1:], by_movement[movement], MOVEMENT_ROW))
        added += 1
        if added == MOVEMENT_ROWS:
            break

    by_century = collections.defaultdict(list)
    for work in works:
        century = century_row_of(work)
        if century:
            by_century[century].append(work)
    for row_id, title, _, _ in CENTURIES:
        if len(by_century[row_id]) >= CENTURY_MIN_WORKS:
            rows.append(artwork_row(row_id, title, by_century[row_id], CENTURY_ROW, unseen_first=True))

    by_medium = collections.defaultdict(list)
    for work in works:
        if work.medium:
            by_medium[work.medium].append(work)
    for row_id, title, medium in MEDIUMS:
        if len(by_medium[medium]) >= MEDIUM_MIN_WORKS:
            rows.append(artwork_row(row_id, title, by_medium[medium], MEDIUM_ROW, unseen_first=True))

    by_museum = collections.defaultdict(list)
    for work in works:
        by_museum[work.museum_id].append(work)
    eligible = [m for m in museums if len(by_museum[m["id"]]) >= MUSEUM_MIN_WORKS]
    eligible.sort(key=lambda m: (museum_ranks.get(m["id"], UNKNOWN_MUSEUM_RANK), m["id"]))
    for museum in eligible[:MUSEUM_ROWS]:
        name = museum_names[museum["id"]]
        title = f"Highlights of {name}" if name.startswith("The ") else f"Highlights of the {name}"
        rows.append(artwork_row(f"museum-{museum['id']}", title, by_museum[museum["id"]], MUSEUM_ROW, per_museum=None))
    return {"rows": [row for row in rows if row[row["kind"]]]}  # a row with nothing in it is left out


# MARK: - Writing

def write_database(path, version, built_at, works, ordered_artists, museum_names):
    if os.path.exists(path):
        os.remove(path)
    db = sqlite3.connect(path)
    db.execute("PRAGMA journal_mode=OFF")
    db.execute("PRAGMA synchronous=OFF")
    db.executescript(SCHEMA)
    db.executemany("INSERT INTO meta (key, value) VALUES (?, ?)", [
        ("version", version), ("builtAt", built_at), ("artworkCount", str(len(works))),
        ("artistCount", str(len(ordered_artists)))])
    used = sorted({w.museum_id for w in works})
    db.executemany("INSERT INTO museums (id, name) VALUES (?, ?)", [(m, museum_names[m]) for m in used])
    db.executemany(
        "INSERT INTO artworks (rank, id, title, artist, artist_rank, museum_id, year, image, height_cm, width_cm) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        ((w.rank, w.id, w.title, w.artist.name if w.artist else None, w.artist.rank if w.artist else None,
          w.museum_id, w.year, w.image, w.height_cm, w.width_cm) for w in works))
    rows = []
    for artist in ordered_artists:
        popular = ",".join(str(w.rank) for w in distinct_works(artist.works, 5))
        dated = sorted((w for w in artist.works if w.year is not None), key=lambda w: (-w.year, w.rank))
        recent = ",".join(str(w.rank) for w in dated[:5])
        rows.append((artist.rank, artist.id, artist.name, artist.born, artist.died, artist.bio, artist.bio_url,
                     artist.portrait, artist.credit, artist.page, len(artist.works), popular, recent))
    db.executemany("INSERT INTO artists (rank, id, name, born, died, bio, bio_url, portrait, portrait_credit, "
                   "portrait_page, work_count, popular, recent) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows)
    db.commit()
    db.execute("INSERT INTO artworks_fts(artworks_fts) VALUES('rebuild')")
    db.execute("INSERT INTO artists_fts(artists_fts) VALUES('rebuild')")
    db.commit()
    for table in ("artworks_fts", "artists_fts"):
        problem = db.execute(f"INSERT INTO {table}({table}) VALUES('integrity-check')").fetchall()
        if problem:
            raise BuildError(f"{table} integrity check: {problem}")
    db.commit()
    db.execute("VACUUM")
    check = db.execute("PRAGMA integrity_check").fetchone()[0]
    db.close()
    if check != "ok":
        raise BuildError(f"search.sqlite integrity check: {check}")
    os.chmod(path, 0o644)


def archive_database(database, aar, scratch):
    """search.aar: an LZFSE Apple Archive whose only entry is search.sqlite, extracted again and
    compared byte for byte so it's known to round-trip."""
    folder = tempfile.mkdtemp(prefix="archive-", dir=scratch)
    try:
        inside = os.path.join(folder, "search.sqlite")
        try:
            os.link(database, inside)
        except OSError:
            shutil.copyfile(database, inside)
        # Owner, times, flags, xattrs and ACLs left out (the same database gives the same archive);
        # the folder's own entry ("") too, so search.sqlite is the only entry.
        result = subprocess.run(["aa", "archive", "-d", folder, "-o", aar, "-a", "lzfse",
                                 "-exclude-field", "uid,gid,flg,mtm,btm,ctm,xat,acl", "-exclude-regex", "^$"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        if result.returncode != 0:
            raise BuildError(f"aa archive failed: {result.stderr.strip()}")
        os.chmod(aar, 0o644)
    finally:
        shutil.rmtree(folder, ignore_errors=True)

    listed = subprocess.run(["aa", "list", "-i", aar, "-list-format", "json"], capture_output=True, text=True)
    if listed.returncode != 0:
        raise BuildError(f"aa list failed: {listed.stderr.strip()}")
    entries = json.loads(listed.stdout)
    if [(e.get("TYP"), e.get("PAT")) for e in entries] != [("F", "search.sqlite")]:
        raise BuildError(f"search.aar should hold just search.sqlite, holds {entries}")
    extracted = tempfile.mkdtemp(prefix="extract-", dir=scratch)
    try:
        result = subprocess.run(["aa", "extract", "-d", extracted, "-i", aar],
                                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        if result.returncode != 0:
            raise BuildError(f"aa extract failed: {result.stderr.strip()}")
        names = sorted(os.listdir(extracted))
        if names != ["search.sqlite"]:
            raise BuildError(f"search.aar extracts to {names}")
        if sha256_of(os.path.join(extracted, "search.sqlite")) != sha256_of(database):
            raise BuildError("search.sqlite differs after extracting search.aar")
    finally:
        shutil.rmtree(extracted, ignore_errors=True)


def write_details(details_db, folder, shard_count):
    """details/<n>.json for n in 0..shard_count-1 (empty shards too), IDs in order within each."""
    os.makedirs(folder, exist_ok=True)
    total = 0

    def flush(shard, parts):
        nonlocal total
        data = ("{" + ",".join(parts) + "}").encode("utf-8")
        with open(os.path.join(folder, f"{shard}.json"), "wb") as f:
            f.write(data)
        os.chmod(os.path.join(folder, f"{shard}.json"), 0o644)
        total += len(data)

    current, parts = 0, []
    for shard, artwork_id, value in details_db.execute(
            "SELECT hash % ?, id, json FROM details ORDER BY 1, 2", (shard_count,)):
        while shard > current:
            flush(current, parts)
            current, parts = current + 1, []
        parts.append(dumps(artwork_id) + ":" + value)
    while current < shard_count:
        flush(current, parts)
        current, parts = current + 1, []
    return total


# MARK: - Main

def build(args):
    started = time.monotonic()
    timings = []

    def phase(name, since):
        timings.append((name, time.monotonic() - since))
        return time.monotonic()

    check_fnv()
    out = os.path.abspath(args.out)
    work_dir = work_dir_for(out)
    now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
    version = now.strftime("%Y%m%d-%H%M%S")
    built_at = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    search_dir = os.path.join(out, "v1", "search")
    while os.path.exists(os.path.join(search_dir, version)):
        time.sleep(1)
        now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
        version, built_at = now.strftime("%Y%m%d-%H%M%S"), now.strftime("%Y-%m-%dT%H:%M:%SZ")

    only = [m.strip() for m in args.museums.split(",") if m.strip()] if args.museums else None
    museums, partial = load_catalog(args.catalog, only, args.include_unpublished)
    museum_ranks = load_ranks(RANKS)
    load_size_corrections(out)
    pageviews_path = os.path.abspath(args.pageviews) if args.pageviews else os.path.join(work_dir, "pageviews.json")
    pageviews = load_pageviews(pageviews_path)
    museum_names = {m["id"]: one_line(m.get("name"), NAME_LIMIT) or m["id"] for m in museums}
    log(f"Search index {version}: {len(museums)} museum(s) from {relative(args.catalog)}"
        + (" (offline: cached lookups only)" if args.offline else ""))
    for reason in partial:
        log(f"  partial build: {reason}")
    log(f"  page views: {len(pageviews.artists)} artists, {len(pageviews.aliases)} aliases, "
        f"{len(pageviews.artworks)} artworks from {relative(pageviews_path)}"
        + (f" (exported {pageviews.exported_at})" if pageviews.exported_at else ""))

    os.makedirs(work_dir, exist_ok=True)
    scratch = tempfile.mkdtemp(prefix=f".build-{version}-", dir=work_dir)
    cache = Cache(CACHE_PATH)
    http = Http(args.offline)
    lookups = Lookups(cache, http)
    counts = collections.Counter()
    dropped_years = collections.Counter()  # museum ID → years that were artists' life dates
    index = None
    try:
        details_db = sqlite3.connect(os.path.join(scratch, "details.sqlite"))
        details_db.execute("PRAGMA journal_mode=OFF")
        details_db.execute("CREATE TABLE details (id TEXT PRIMARY KEY, hash INTEGER NOT NULL, json TEXT NOT NULL)")

        log("Reading packs…")
        since = time.monotonic()
        works, images, read = read_packs(museums, out, cache, details_db, now.year, counts, dropped_years)
        if not works:
            raise BuildError("no artworks with images in the selected packs")
        log(f"  {len(works)} artworks from {counts['museums read']} museum(s)")
        since = phase("read packs, hash and link images", since)

        log("Looking up artists…")
        artist_qids = sorted({w.artist_qid for w in works if w.artist_qid})
        entities = lookups.entities(artist_qids)
        # Redirect targets are looked up too, so a merged item still gets its details.
        targets = sorted({e["id"] for e in entities.values() if e.get("id") and e["id"] not in entities})
        if targets:
            entities.update(lookups.entities(targets))
        artists = resolve_artists(works, entities, counts, pageviews.aliases)
        drop_life_spans(works, dropped_years)
        drop_bare_dates_from_details(details_db, drop_impossible_round_years(works, counts))
        since = phase("Wikidata: artists", since)

        log("Looking up works…")
        work_stats = lookups.works(sorted({w.qid for w in works if w.qid}))
        since = phase("Wikidata: works (SPARQL)", since)

        ordered_artists = rank_everything(works, artists, work_stats, museum_ranks, pageviews)
        movement_order = movement_candidates(works)
        movement_labels = lookups.labels(movement_order)
        since = phase("ranks and movement labels", since)

        log("Looking up portraits and bios…")
        files = lookups.files(sorted({a.image for a in ordered_artists if a.image}))
        for artist in ordered_artists:
            info = files.get(artist.image) if artist.image else None
            if info and not info.get("missing") and info.get("thumb"):
                artist.portrait, artist.page, artist.credit = info["thumb"], info.get("page"), portrait_credit(info)
        since = phase("Commons: portraits", since)
        extracts = lookups.extracts(sorted({a.enwiki for a in ordered_artists if a.enwiki}))
        for artist in ordered_artists:
            entry = extracts.get(artist.enwiki) if artist.enwiki else None
            if entry and not entry.get("missing"):
                artist.bio = clean_bio(entry.get("extract"))
                if artist.bio:
                    artist.bio_url = wikipedia_url(entry.get("title") or artist.enwiki)
        since = phase("Wikipedia: bios", since)
        browse = browse_rows(works, ordered_artists, movement_order, movement_labels, museums,
                             museum_ranks, museum_names)

        # A build that went without some lookups or works isn't written unless asked for: a rerun
        # fills the gaps from where this one stopped (everything fetched is cached).
        incomplete = lookups.incomplete()
        for key in (MUSEUMS_SKIPPED, IMAGES_MISSING):
            if counts[key]:
                incomplete[key] = counts[key]
        if incomplete and not args.allow_incomplete:
            summary(version, out, work_dir, works, ordered_artists, browse, None, None, None, counts, lookups,
                    http, museum_names, timings, time.monotonic() - started, partial, incomplete, dropped_years)
            hints = []
            if any(key.endswith("(offline)") for key in incomplete):
                hints.append("run it without --offline to look up what isn't cached")
            if any(key.endswith("lookups failed") for key in incomplete):
                hints.append("run it again to retry the failed lookups (the rest are cached)")
            if counts[MUSEUMS_SKIPPED] or counts[IMAGES_MISSING]:
                hints.append("check the packs named in the warnings above")
            raise BuildError(
                "the build is incomplete, so nothing was written (index.json and images.json are unchanged):\n  "
                + "\n  ".join(f"{key}: {value}" for key, value in incomplete.items())
                + "\nTo finish it, " + "; ".join(hints) + ". Or pass --allow-incomplete to write it anyway "
                "(publish_search.py then refuses it unless --allow-partial).")

        log("Writing…")
        temporary = tempfile.mkdtemp(prefix=f".{version}-", dir=_ensure(search_dir))
        try:
            database = os.path.join(scratch, "search.sqlite")
            write_database(database, version, built_at, works, ordered_artists, museum_names)
            aar = os.path.join(temporary, "search.aar")
            archive_database(database, aar, scratch)
            browse_bytes = dumps(browse).encode("utf-8")
            with open(os.path.join(temporary, "browse.json"), "wb") as f:
                f.write(browse_bytes)
            os.chmod(os.path.join(temporary, "browse.json"), 0o644)
            shard_count = math.ceil(len(works) / WORKS_PER_SHARD)
            details_size = write_details(details_db, os.path.join(temporary, "details"), shard_count)
            for folder, subfolders, _ in os.walk(temporary):
                os.chmod(folder, 0o755)
            os.rename(temporary, os.path.join(search_dir, version))
        except BaseException:
            shutil.rmtree(temporary, ignore_errors=True)
            raise
        details_db.close()
        aar = os.path.join(search_dir, version, "search.aar")
        index = {
            "formatVersion": FORMAT_VERSION, "version": version, "builtAt": built_at,
            "artworkCount": len(works), "artistCount": len(ordered_artists),
            "search": {"url": f"{version}/search.aar", "size": os.path.getsize(aar), "sha256": sha256_of(aar),
                       "databaseSize": os.path.getsize(database)},
            "browse": {"url": f"{version}/browse.json"},
            "details": {"url": f"{version}/details/{{shard}}.json", "shardCount": shard_count},
            "images": "../images/",
        }
        # How the build was made, so publish_search.py can refuse a partial or incomplete one
        # (index.json keeps to the spec's fields).
        listing = {"formatVersion": 1, "version": version, "builtAt": built_at, "museums": sorted(read),
                   "partial": bool(partial), "partialReasons": partial, "offline": bool(args.offline),
                   "incomplete": incomplete,
                   "pageviews": {"file": relative(pageviews_path), "exportedAt": pageviews.exported_at,
                                 "artists": len(pageviews.artists), "aliases": len(pageviews.aliases),
                                 "artworks": len(pageviews.artworks)},
                   "images": dict(sorted(images.items()))}
        write_bytes_atomically(os.path.join(work_dir, "images.json"), dumps(listing).encode("utf-8"))
        os.replace(database, os.path.join(work_dir, "search.sqlite"))
        write_bytes_atomically(os.path.join(search_dir, "index.json"), dumps(index).encode("utf-8"))
        phase("write database, archive, rows, details", since)
    finally:
        cache.close()
        shutil.rmtree(scratch, ignore_errors=True)

    summary(version, out, work_dir, works, ordered_artists, browse, index, browse_bytes, details_size, counts,
            lookups, http, museum_names, timings, time.monotonic() - started, partial, incomplete, dropped_years)


def _ensure(folder):
    os.makedirs(folder, exist_ok=True)
    return folder


def summary(version, out, work_dir, works, artists, browse, index, browse_bytes, details_size, counts, lookups,
            http, museum_names, timings, elapsed, partial, incomplete, dropped_years):
    """The build's report; `index` is None when nothing was written."""
    def share(part, whole):
        return f"{part}/{whole} ({100 * part / whole:.0f}%)" if whole else "0/0"

    qid_artists = [a for a in artists if a.qid]
    log()
    log(f"{'Built' if index else 'Not written:'} search {version} in {elapsed:.0f} s")
    log(f"  artworks {len(works)}, artists {len(artists)} ({len(qid_artists)} with a Wikidata ID), "
        f"museums {len({w.museum_id for w in works})}")
    for key in sorted(counts):
        log(f"  {key}: {counts[key]}")
    log(f"  works with an artist: {share(sum(1 for w in works if w.artist), len(works))}")
    log(f"  works with a year: {share(sum(1 for w in works if w.year is not None), len(works))}; "
        f"years left out as artists' life dates: {sum(dropped_years.values())}"
        + (" (" + ", ".join(f"{m} {n}" for m, n in sorted(dropped_years.items(), key=lambda kv: (-kv[1], kv[0])))
           + ")" if dropped_years else ""))
    per_century = collections.Counter(century_of(w.year) for w in works)
    log("  works per century: " + ", ".join(f"{title} {per_century[row_id]}" for row_id, title, _, _ in CENTURIES)
        + f", before 1000 or no year {per_century[None]}")
    for_rows = collections.Counter(century_row_of(w) for w in works)
    log("  of which a century row can show (not a round hundred, nor after the artist died or before they turned 10): "
        + ", ".join(f"{title} {for_rows[row_id]}" for row_id, title, _, _ in CENTURIES))
    per_medium = collections.Counter(w.medium for w in works)
    log("  works per medium: " + ", ".join(f"{title} {per_medium[medium]}" for _, title, medium in MEDIUMS)
        + f", none (paintings, unclassified) {per_medium[None]}")
    log(f"  works with a Wikidata ID: {share(sum(1 for w in works if w.qid), len(works))}, "
        f"with a Wikipedia article: {share(sum(1 for w in works if w.sitelinks), len(works))}")
    log(f"  works with page views of their own: {share(sum(1 for w in works if w.views), len(works))}, "
        f"with any page-view score (theirs or their artist's): {share(sum(1 for w in works if w.popularity > 0), len(works))}")
    log(f"  works with a movement: {share(sum(1 for w in works if w.movement), len(works))}")
    log(f"  artists with a portrait: {share(sum(1 for a in artists if a.portrait), len(artists))}; "
        f"with a bio: {share(sum(1 for a in artists if a.bio), len(artists))}; "
        f"with life dates: {share(sum(1 for a in artists if a.born or a.died), len(artists))}")
    log(f"  lookups: {http.requests} requests, {human_size(http.bytes)} received, {http.failures} failed; "
        + ", ".join(f"{k} {v}" for k, v in sorted(lookups.stats.items())))
    log("  top works:")
    for work in works[:10]:
        log(f"    {work.rank:>3}. {work.title[:60]} — {work.artist.name if work.artist else '(no artist)'}, "
            f"{museum_names[work.museum_id]} ({work.popularity:.3f}; {work.views} views, {work.sitelinks} Wikipedias)")
    log("  top artists:")
    for artist in artists[:10]:
        log(f"    {artist.rank:>3}. {artist.name} [{artist.id}] — {len(artist.works)} works, "
            f"{artist.wikipedias or 0} Wikipedias ({artist.popularity:.2f})")
    log("  browse rows:")
    for row in browse["rows"]:
        log(f"    {row['title']} [{row['id']}] ({len(row.get('artworks') or row.get('artists') or [])})")
    if index:
        version_dir = os.path.join(out, "v1", "search", version)
        log("  files:")
        log(f"    {relative(os.path.join(version_dir, 'search.aar'))}: {human_size(index['search']['size'])} "
            f"(search.sqlite {human_size(index['search']['databaseSize'])})")
        log(f"    {relative(os.path.join(version_dir, 'browse.json'))}: {human_size(len(browse_bytes))}")
        log(f"    {relative(os.path.join(version_dir, 'details'))}/: {index['details']['shardCount']} shards, "
            f"{human_size(details_size)}")
        log(f"    {relative(os.path.join(out, 'v1', 'search', 'index.json'))}, "
            f"{relative(os.path.join(work_dir, 'images.json'))}, {relative(os.path.join(work_dir, 'search.sqlite'))}")
    log("  time: " + ", ".join(f"{name} {seconds:.1f} s" for name, seconds in timings))
    if index and incomplete:
        log("INCOMPLETE build (--allow-incomplete): " + "; ".join(f"{k}: {v}" for k, v in incomplete.items())
            + ". publish_search.py refuses it unless --allow-partial.")
    if index and partial:
        log("PARTIAL build: " + "; ".join(partial) + ". publish_search.py refuses it unless --allow-partial.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--museums", help="comma-separated museum IDs to include (default: every published pack "
                        "in the catalog); the build is marked partial, so it isn't published by mistake")
    parser.add_argument("--offline", action="store_true", help="use only cached lookups; no network")
    parser.add_argument("--allow-incomplete", action="store_true", help="write the build even when lookups "
                        "failed or weren't cached, or packs were unreadable (it's marked incomplete)")
    parser.add_argument("--include-unpublished", action="store_true", help="also index packs the catalog lists "
                        "that tools/packs/publish_r2.py hasn't uploaded yet (the build is marked partial)")
    parser.add_argument("--out", default=DEFAULT_OUT, help="the local copy of the bucket (default build/cloud)")
    parser.add_argument("--catalog", default=DEFAULT_CATALOG, help="the catalog listing the packs "
                        "(default build/cloud/v1/catalog.json)")
    parser.add_argument("--pageviews", help="the page views to rank by, from tools/search/export_pageviews.py "
                        "(default build/search/pageviews.json, beside --out)")
    args = parser.parse_args()
    try:
        build(args)
    except BuildError as error:
        sys.exit(f"error: {error}")
    except KeyboardInterrupt:
        sys.exit("interrupted: lookups so far are cached; run again to carry on")


if __name__ == "__main__":
    main()
