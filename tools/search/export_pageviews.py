#!/usr/bin/env python3
"""Turn the page-view ranking preview into the page views build_search.py ranks with (docs/search.md).

  python3 tools/search/export_pageviews.py
  python3 tools/search/export_pageviews.py --from build/ranking-preview/ranking_w0.7.csv --out build/search/pageviews.json

Reads a ranking CSV that build/ranking-preview/scripts/score.py wrote (any weight: the views are the
same in all three) and writes build/search/pageviews.json:

  {
    "formatVersion": 2,
    "source": "English Wikipedia page views over 60 days",
    "exportedAt": "2026-11-26T05:00:00Z",
    "artists": {"Q5582": 368023, "Q762": 318632, ...},                artist ID → views
    "aliases": {"n:leonard de vinci": "Q762", ...},                   name-only artist → the QID artist it is
    "artworks": {"museum-of-modern-art/472.1941": 161362, ...},       artwork ID → its article's views
    "articles": {"museum-of-modern-art/472.1941": "The Starry Night", ...},  artwork ID → that article
    "estimated": {"artists": 7140, "artworks": 2814}                  how many of those are estimates
  }

Artists without an English article and artworks without one of their own are left out (they score
0). An artist the preview matched by name ("Léonard de Vinci", no QID) is an alias, not an artist
with views: build_search.py decides whether to merge it into the QID artist. Several artworks can
share an article (a series); build_search.py shows one of them per browse row. Estimated values are
the preview's: the median of fetched ones with as many Wikipedias (artists) or sitelinks
(articles). Nothing is fetched here.
"""

import argparse
import csv
import datetime
import json
import os
import re
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_FROM = os.path.join(ROOT, "build", "ranking-preview", "ranking_w0.7.csv")
DEFAULT_OUT = os.path.join(ROOT, "build", "search", "pageviews.json")
FORMAT_VERSION = 2
QID = re.compile(r"^Q[1-9][0-9]{0,11}$")


def views_of(text):
    try:
        value = int(text)
    except (TypeError, ValueError):
        return None
    return value if value >= 0 else None


def export(source):
    artists, aliases, artworks, articles = {}, {}, {}, {}
    estimated_artists, estimated_artworks = set(), set()
    conflicts = 0
    rows = 0
    with open(source, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            rows += 1
            artist_id, artwork_id = row.get("artist_id") or "", row.get("artwork_id") or ""
            if not artwork_id:
                raise SystemExit(f"error: a row of {source} has no artwork_id")
            artist_views = views_of(row.get("artist_views"))
            via = row.get("artist_views_via") or ""
            if artist_id.startswith("n:") and QID.match(via):
                if aliases.setdefault(artist_id, via) != via:
                    conflicts += 1
                artist_id = via  # the views are the QID artist's
            if artist_id and row.get("artist_article") and artist_views:
                if artists.setdefault(artist_id, artist_views) != artist_views:
                    conflicts += 1
                if row.get("artist_views_estimated") == "1":
                    estimated_artists.add(artist_id)
            work_views = views_of(row.get("work_views"))
            if row.get("work_article") and work_views is not None:
                # Kept at 0 views too: the article still tells a series' versions apart in rows.
                artworks[artwork_id] = work_views
                articles[artwork_id] = row["work_article"]
                if row.get("work_views_estimated") == "1":
                    estimated_artworks.add(artwork_id)
    if not rows:
        raise SystemExit(f"error: {source} has no rows")
    if conflicts:
        raise SystemExit(f"error: {conflicts} rows give an artist different views or a different alias "
                         "from its other rows")
    return {
        "formatVersion": FORMAT_VERSION,
        "source": "English Wikipedia page views over 60 days",
        "exportedAt": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "artists": dict(sorted(artists.items())),
        "aliases": dict(sorted(aliases.items())),
        "artworks": dict(sorted(artworks.items())),
        "articles": dict(sorted(articles.items())),
        "estimated": {"artists": len(estimated_artists & artists.keys()),
                      "artworks": len(estimated_artworks & artworks.keys())},
    }, rows


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--from", dest="source", default=DEFAULT_FROM,
                        help="a ranking CSV from score.py (default build/ranking-preview/ranking_w0.7.csv)")
    parser.add_argument("--out", default=DEFAULT_OUT, help="where to write (default build/search/pageviews.json)")
    args = parser.parse_args()
    try:
        data, rows = export(args.source)
    except OSError as error:
        sys.exit(f"error: {error}")
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    handle, temporary = tempfile.mkstemp(prefix=".tmp-", dir=os.path.dirname(os.path.abspath(args.out)))
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        os.replace(temporary, args.out)
    except BaseException:
        if os.path.exists(temporary):
            os.remove(temporary)
        raise
    print(f"{len(data['artists'])} artists ({data['estimated']['artists']} estimated), {len(data['aliases'])} "
          f"aliases, {len(data['artworks'])} artworks ({data['estimated']['artworks']} estimated) with "
          f"{len(set(data['articles'].values()))} articles, from {rows} rows → {os.path.relpath(args.out)}")


if __name__ == "__main__":
    main()
