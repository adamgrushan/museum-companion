# Search publishing

Builds the Search tab's data from every published museum pack and uploads it to the public R2
bucket as static files. `docs/search.md` is the contract: file formats, the `search.sqlite` schema,
and how artists, years, popularity and browse rows are worked out. This folder implements it.

```bash
python3 tools/search/export_pageviews.py             # → build/search/pageviews.json, the page views works are ranked by
python3 tools/search/build_search.py                 # → build/cloud/v1/search/<version>/, index.json, images
python3 -m http.server -d build/cloud 8000           # test with the app: -SearchIndexURL http://localhost:8000/v1/search/index.json
python3 tools/search/publish_search.py --dry-run     # what would be uploaded
python3 tools/search/publish_search.py               # upload: new images, the version's files, index.json last
```

Run it after museums are built and published (`tools/packs/`): it indexes the packs that
`build/cloud/v1/catalog.json` lists and `tools/packs/publish_r2.py` has uploaded (its record,
`build/cloud/.uploaded.json`, has the pack with the catalog's SHA-256). A pack built but not
uploaded yet is left out with a warning, since phones don't have that museum yet.

## build_search.py

1. **Reads the packs.** For every museum with a published pack in the catalog, reads the staged copy
   `build/packs/<museum-id>/<version>/pack/` (`artworks.json`, `manifest.json`, `images/`).
   A duplicated artwork ID keeps the first; a work whose image is missing is skipped and counted.
   Each work's year made comes from `creatorInfo` (artists' life dates, such as the Art Institute
   of Chicago's "Andy Warhol, American, 1928–1987", are left out and counted per museum) and its
   medium (photography, sculpture, prints and drawings, or none) from `details`, per the spec.
   Each image's SHA-1 gives its published name, `images/<museum-id>/<first 20 hex digits>.jpg`,
   and the image is **hard-linked** there in `build/cloud/v1/images/` (no copies; same bytes, same
   name, so an unchanged image is never uploaded twice). Longer texts go to a temporary SQLite
   file rather than memory.
2. **Artists.** `artistWikidataID` when there is one; otherwise the `artist` text is normalised
   (life dates in parentheses dropped, "Last, First" turned round, "Unknown"/"Anonymous"/… mean no
   artist) and matched, case- and accent-insensitively, to a QID artist's English label or to a
   spelling another work uses with a QID, or to the QID artist the page views name it an alias of
   (unless its works are dated outside that artist's life); failing that, the artist is
   `n:<folded name>`. A year
   read from a range that is exactly the artist's Wikidata birth and death years is then dropped.
3. **Lookups**, sequential and cached:
   - Wikidata `wbgetentities` (50 IDs a call) for artists: English label, birth and death years
     (P569/P570, year precision or better), portrait file (P18), movements (P135), English
     Wikipedia title, number of Wikipedia sitelinks.
   - Wikidata SPARQL (250 QIDs a query) for works: Wikipedia article count and movements (P135).
   - Wikidata labels of the movements that could get a browse row.
   - Commons `imageinfo` (50 files a call, `iiurlwidth=400`) for portraits: thumbnail URL, file
     page, and a credit line from `extmetadata` Artist (HTML removed) and LicenseShortName.
   - English Wikipedia `extracts` (20 titles a call, intro, plain text, 3 sentences, redirects
     followed) for bios.
4. **Ranks.** Popularity per the spec: artworks by English Wikipedia page views (0.7 the work's
   own article, 0.3 its artist's) from `build/search/pageviews.json`, ties broken by the older
   sitelink-and-museum "reach" score, then ID; artists by Wikipedia sitelinks and work count.
   Artworks and artists are numbered 1 = most popular (ties on ID, so builds are reproducible);
   each artist's 5 most popular (one per Wikidata ID or article) and 5 latest works; then the
   browse rows: Most Popular, Famous Artists, movements, centuries, mediums, museum highlights
   (at most 2 works per artist and 3 per museum in each, except a museum's own highlights; one
   work per Wikidata ID or Wikipedia article; none titled only with an object number or QID). A
   century row leaves out round-hundred years (Wikidata's century- and millennium-precision dates,
   "1900", "2000") and years after the artist died or before they turned 10; the century and medium
   rows put works no earlier row shows first.
5. **Writes** `search.sqlite` (exactly the spec's schema, FTS `rebuild`, `VACUUM`, integrity
   checks), archives it as `search.aar` (`aa archive -a lzfse`; the only entry is
   `search.sqlite`), extracts that again and compares SHA-256; then `browse.json`,
   `details/<n>.json` (FNV-1a shards, ~200 works each), all into a new folder
   `build/cloud/v1/search/<version>/`, and finally replaces `build/cloud/v1/search/index.json`.
   Also writes `build/search/images.json` (what `publish_search.py` uploads) and keeps the
   database itself at `build/search/search.sqlite` for poking at with `sqlite3`.

It ends with a summary: counts, coverage (years, portraits, bios, movements), the years left out as
artists' life dates per museum, works per century (and how many of them a century row can show)
and per medium across the whole index, lookups, top works and artists, the browse rows (with their
IDs) and file sizes.

Options:

- `--museums a,b,c`: only these (for testing). The build still goes to `build/cloud`, so the app
  can be tested against it, but it's marked **partial** and `publish_search.py` refuses it.
- `--offline`: cached lookups only, no network.
- `--allow-incomplete`: write the build even if it's incomplete (see below); it's marked so.
- `ARTROOM_ROOT=<checkout>` (environment, also read by `publish_search.py`): read `build/` and
  `data/` from another checkout, to run these tools from a git worktree against the main
  checkout's packs and caches.
- `--include-unpublished`: also index packs the catalog lists that aren't uploaded yet (to try
  a new museum locally); marked partial.
- `--out DIR`: the local bucket copy, default `build/cloud`; `images.json` and `search.sqlite` go
  in a `search` folder beside it, so `build/search` by default.
- `--catalog PATH`: another catalog (its `.uploaded.json` is looked for two folders up).
- `--pageviews PATH`: the page views to rank by, default `pageviews.json` in that same `search`
  folder. The build stops if it's missing or malformed.

**Page views.** `export_pageviews.py` reads a ranking CSV from the page-view preview
(`build/ranking-preview/ranking_w0.7.csv` by default; `build/ranking-preview/NOTES.md` covers
fetching) and writes `build/search/pageviews.json`: QID artist → views, name-only artist → the QID
artist the preview matched it to (`aliases`), artwork ID → views of its own article and artwork ID
→ that article's title, over 60 days, with estimates for what the preview didn't fetch (counted in
`estimated`). It sends no requests. Rerun it after the preview is refreshed, then rebuild.

**Failures.** Each request is retried with backoff on HTTP 429, 5xx, timeouts and network errors
(honouring Retry-After and Wikidata's `maxlag`). A request that still fails leaves its batch out.
Three such failures in a row mean the network or a server is down, and stop the run; so does any
other HTTP 4xx (for example 403: the server refuses us, and asking again won't help). A SPARQL
query that times out (or gets HTTP 500/502/504) is split in halves at once, down to 25 works,
instead of being retried; other SPARQL errors aren't split. Whatever was fetched stays cached.

**Incomplete builds.** If any batch was left out, any lookup isn't cached in an `--offline` run,
or a pack or image couldn't be read, the build prints its summary and what's missing, writes
nothing (`index.json` and `images.json` stay as they were) and exits 1. Run it again to fill the
gaps (only what's missing is asked for), or pass `--allow-incomplete`.

`build/search/images.json` records the images and how the build was made:

```
{"formatVersion": 1, "version": "<version>", "builtAt": "…", "museums": ["<museum id>", …],
 "partial": false, "partialReasons": [], "offline": false, "incomplete": {},
 "pageviews": {"file": "build/search/pageviews.json", "exportedAt": "…", "artists": n, "aliases": n, "artworks": n},
 "images": {"<artwork id>": {"path": "build/packs/…/images/x.jpg", "key": "images/<museum-id>/<hash>.jpg", "size": n}}}
```

Image keys are relative to `v1/`; the version lets `publish_search.py` check it matches
`index.json`. `partial` is true when the museums indexed aren't exactly the published catalog's
(`--museums`, unpublished packs left out or included, or a catalog `publish_r2.py` hasn't
uploaded yet), with the reasons; `incomplete` counts what an `--allow-incomplete` build went
without. `index.json` itself keeps to the spec.

Each build is a new version folder; old ones stay (a phone may be partway through downloading
one). Delete old local version folders by hand once a newer one is published.

### Caches

Every lookup is stored in `data/search/cache.sqlite` (table `lookups`, keyed by kind and ID:
`entity` per artist QID, `work` per artwork QID, `label` per movement QID, `file` per Commons file
name, `extract` per Wikipedia title, `sha1` per image path, size and modification time). Each
batch is committed before the next request, so an interrupted run loses at most one batch and a
rerun only asks for what's missing. Answers don't expire: to refresh a kind, delete its rows
(`sqlite3 data/search/cache.sqlite "DELETE FROM lookups WHERE kind='extract'"`) or the whole file.

Requests are sequential with a generic User-Agent, at most one a second to Commons, Wikipedia and
the SPARQL endpoint (they answer faster clients without contact details with HTTP 429).

### Timings

Measured on 4 museums (Van Gogh Museum, Rijksmuseum, Whitney, MoMA; 2,725 works, 945 artists):
121 s with an empty cache (33 requests), 0.3 s once cached. The full catalog (~113,000 works,
~9,900 Wikidata artists, ~71,500 Wikidata works, ~7 GB of images) needs about 200 entity calls,
~290 SPARQL queries, ~120–150 Commons calls and ~300–350 Wikipedia calls: roughly 40–60 minutes the
first time, a minute or two afterwards (mostly re-reading packs; image hashes are cached). With
the network down it stops after three failed requests, about 6 minutes of retrying.

## publish_search.py

Uploads to the bucket `museum-companion-data` over R2's S3 API (`r2.py`). First it checks:

- **The build.** A partial or incomplete build (see `images.json` above; also one made by an
  older `build_search.py` that doesn't say) is refused unless `--allow-partial`.
- **The live version.** It reads the live `v1/search/index.json` and refuses to replace a newer
  version (that would roll phones back) unless `--force`.

Then, in this order, so no published file ever points at one that isn't there yet:

1. images from `build/search/images.json` not uploaded before, 16 at a time (at most 32 queued);
   successes are recorded in `build/search/.uploaded-images.json`, saved every 5 seconds and
   whenever the run stops;
2. the version's `search.aar`, `browse.json` and `details/*.json` (recorded in
   `build/search/.uploaded-search.json`);
3. `search/index.json`, then a HEAD request to check it.

Keys are under `v1/`. Cache-Control is `public, max-age=31536000, immutable` for everything except
`index.json` (`public, max-age=300`). The upload records keep one entry per bucket and R2
account, so publishing with `--bucket other` uploads everything there.

A failure stops the run before the next step, so `index.json` is never uploaded after a failed
file. An error that retrying can't fix (HTTP 4xx other than 429: a wrong key or bucket, a skewed
clock) stops new uploads at once; so do 10 failures. Ctrl-C cancels what's queued, lets the
uploads in progress end (they give up at their next retry), records what finished and exits.
Running it again carries on. `--dry-run` prints the checks, the counts, bytes and first few keys
of each step and whether credentials are usable, sends nothing, and exits 1 if a real run would
refuse the build.

### One-time R2 key setup

1. Cloudflare dashboard → R2 → **Manage API tokens** → **Create API token**.
2. Permission **Object Read & Write**, limited to the bucket **museum-companion-data**.
3. Save the values, readable only by you:

   ```bash
   mkdir -p ~/.config/museum-companion
   cat > ~/.config/museum-companion/r2-data.env <<'EOF'
   R2_ACCOUNT_ID=<account id>
   R2_ACCESS_KEY_ID=<access key id>
   R2_SECRET_ACCESS_KEY=<secret access key>
   EOF
   chmod 600 ~/.config/museum-companion/r2-data.env
   ```

`r2.py` refuses the file unless its mode is 600 (and it's yours). The three variables can also be
set in the environment instead. `python3 tools/search/r2.py --self-test` checks the request signer
against AWS's published example without any network access.
