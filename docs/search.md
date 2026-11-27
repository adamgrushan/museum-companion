# Search: every artwork, artist and museum in the cloud

The app's Search tab searches and browses everything published to Cloudflare, not only the museums
downloaded to the phone (downloading a museum is for identifying its works with the camera).

There is no search server. Publishing writes static files to the public R2 bucket, and the phone
searches its own copy of a SQLite full-text index, so search is instant, works offline, and costs
nothing to run. Only an artwork's longer texts and the images are fetched as they're needed.

```
museum packs (build/packs, as published)          Wikidata · Commons · Wikipedia
            │                                                │
            └──────────── tools/search/build_search.py ──────┘
                                    │
                 build/cloud/v1/search/… and build/search/images.json
                                    │
                    tools/search/publish_search.py (S3 API)
                                    ▼
              R2 bucket museum-companion-data, public at r2.dev
                                    │
     app: index.json → browse.json (rows, at once) → search.aar (in the background) → SQLite FTS5
```

## Published files

All under `https://pub-55fc0026df1747d89703fd0c2a0f5f33.r2.dev/v1/` (the local copy is `build/cloud/v1/`).

| Key | What | Cache-Control |
|---|---|---|
| `search/index.json` | Points at the current version's files. Uploaded last. | `public, max-age=300` |
| `search/<version>/search.aar` | `search.sqlite`, the full-text index, in an LZFSE Apple Archive (`aa archive -a lzfse`, as packs are) | `public, max-age=31536000, immutable` |
| `search/<version>/browse.json` | The browse rows, complete, so they show before the index has downloaded | same |
| `search/<version>/details/<shard>.json` | Artworks' longer texts, a few hundred per file | same |
| `images/<museum-id>/<hash>.jpg` | One image per artwork: the 512 px JPEG from its pack, unchanged. `<hash>` is the first 20 hex digits of its SHA-1, so an unchanged image is never uploaded twice. Shared by every version. | same |

`<version>` is the build's UTC time, `YYYYMMDD-HHMMSS`. A version's files never change; a rebuild
gets a new folder. The previous version stays so a phone partway through a download can finish it.

### index.json

```json
{
  "formatVersion": 1,
  "version": "20261125-190000",
  "builtAt": "2026-11-25T19:00:00Z",
  "artworkCount": 109733,
  "artistCount": 20412,
  "search": { "url": "20261125-190000/search.aar", "size": 12345678, "sha256": "…", "databaseSize": 34567890 },
  "browse": { "url": "20261125-190000/browse.json" },
  "details": { "url": "20261125-190000/details/{shard}.json", "shardCount": 550 },
  "images": "../images/"
}
```

URLs are relative to `index.json`. An app that doesn't know a `formatVersion` ignores the file.

### browse.json

```json
{ "rows": [
  { "id": "popular", "title": "Most Popular", "kind": "artworks", "artworks": [ArtworkSummary, …] },
  { "id": "artists", "title": "Famous Artists", "kind": "artists", "artists": [ArtistSummary, …] }
] }
```

```
ArtworkSummary = { "id", "title", "artist"?, "artistID"?, "museumID", "museumName", "year"?, "image" }
ArtistSummary  = { "id", "name", "born"?, "died"?, "portraitURL"?, "workCount" }
```

`image` is `<museum-id>/<hash>`: the image is `index.json`'s `images` + `image` + `.jpg`. Absent
values are left out, not null.

### details/<shard>.json

```json
{ "rijksmuseum/SK-C-5": { "creatorInfo": "Rembrandt van Rijn, 1642", "details": "oil on canvas, …",
                          "description": "…", "url": "https://…", "imageURL": "https://…",
                          "wikidataID": "Q219831" } }
```

`imageURL` is the museum's own image of the work, as in its pack (`imageURL` in artworks.json, with
any spaces percent-encoded): larger than the search image, for the app's full-screen viewer to zoom
into. It comes in the museum's own form, such as a Wikimedia Commons file page or a IIIF image URL;
the app turns it into an image URL of the size it wants (`MuseumImageURL`). A few museums give a web
page showing the image instead.

An artwork's shard is the 32-bit FNV-1a hash of its ID's UTF-8 bytes (offset basis 2166136261,
prime 16777619), modulo `shardCount`. `shardCount` is the artwork count divided by 200, rounded up.
Absent values are left out.

## search.sqlite

```sql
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
    height_cm REAL,                   -- its size, when known ("Sizes"); null in indexes before 2026-11-27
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
```

The indexes are filled with `INSERT INTO artworks_fts(artworks_fts) VALUES('rebuild')` (and the same
for artists) once the rows are in, then the file is `VACUUM`ed. FTS5 is part of iOS's own SQLite.

### Searching (in the app)

The text is split into words (letters and digits). Each becomes a quoted prefix term (`"mon"*`) and
all must match: `artworks_fts MATCH '"night"* "watch"*' ORDER BY rowid LIMIT 30`, and artists the
same way, `LIMIT 5`. Museums are matched over the catalog already on the phone.

## Data

### Which artworks

Every artwork in every pack listed in the live catalog (`build/cloud/v1/catalog.json`), read from
the staged pack at `build/packs/<museum-id>/<pack version>/pack/artworks.json`, images alongside.

### Artists

- An artwork's artist is its `artistWikidataID` when it has one: the artist's ID is the QID (`Q5593`).
- Otherwise the `artist` text is normalised: life dates in parentheses dropped, "Last, First" turned
  round to "First Last" when there's exactly one comma, whitespace collapsed. If that name (compared
  case- and accent-insensitively) is the English label of a QID artist, or a spelling some other
  artwork uses with a QID, the artwork gets that QID (when several share it, the one with the most
  such works, but a QID with Wikidata details first: an offline build may not have looked every QID
  up). Failing that, or when only QIDs without Wikidata details use that spelling, a name the page
  views list as an
  alias of a QID artist (`n:leonard de vinci` → Leonardo da Vinci, Q762; see "Popularity") gets
  that QID, unless one of the name's works is dated before that artist was born or more than 50
  years after they died (a 1925 photo studio "Rembrand" isn't Rembrandt). Otherwise the artist's ID
  is `n:` plus the folded name (`n:weegee`).
- No artist at all: empty, "Unknown", "Anonymous", "Unidentified …", "Unknown artist" and the like.
- Display name: the Wikidata English label for QID artists, else the normalised name.
- From Wikidata (QID artists): label, birth and death years (P569, P570), portrait (P18), English
  Wikipedia title, number of Wikipedia sitelinks, movement (P135).
- Portrait: the P18 file's 400 px thumbnail from the Commons API (`iiurlwidth=400`), with a credit
  line from its `extmetadata` (`Artist`, HTML removed, and `LicenseShortName`) and its file page.
- Bio: the first three sentences of the English Wikipedia article's intro, plain text
  (`prop=extracts&exintro&explaintext&exsentences=3`), with the article's URL. Wikipedia text is
  CC BY-SA 4.0: the app shows "From Wikipedia" with a link under it.

### Year made

Parsed from `creatorInfo` ("artist, date"): line breaks count as commas, text in parentheses is
dropped, the last comma-separated part is taken, and its first year between 1000 and the current year
is used ("c. 1650" → 1650, "1959–61" → 1959, "c. 1665 - c. 1669" → 1665). Anything else (centuries,
BCE, no date) has no year.

Some museums put the artist's life dates there instead (the Art Institute of Chicago: "Andy Warhol,
American, 1928–1987"). Those aren't the year made, so the work has no year when:

- the last part starts with born, died, active, worked, flourished or fl., or with b. or d. and a
  year (or geboren, gestorben, geb., gest., tätig, né, née, mort, actif, nacido, muerto, activo, nato,
  morto, attivo, overleden, werkzaam, actief): "Peter Doig, Scottish, born 1959";
- or the last part is only a year or a year range, and every part between the name (the first part)
  and it, splitting at semicolons too, is a nationality ("American", "Flemish"), a year, a part
  starting with one of those words, or a country when such a part is there too; and the last part is a
  range, or one of the parts starts with born or died (or b., d., geboren, gestorben, né, mort,
  nacido, muerto, nato, morto, overleden): "Pablo Picasso, Spanish, active France, 1881–1973",
  "Vasily Kandinsky, Born Moscow, 1866; died Neuilly-sur-Seine, France, 1944". A range without such
  a born or died part counts only when it spans at least 20 years and the name part is one person's,
  not unknown or anonymous or a workshop, studio, circle, school, follower, "manner of", "style of",
  "after", copy or imitator (and their German, French, Spanish, Italian and Dutch words). These stay:
  "John Smith, American, 1959–61" (too short for a life), "Anonymous, Flemish, 1520–1530",
  "Workshop of Rogier van der Weyden, Netherlandish, 1460–1470", a single year after a nationality
  ("Vivian Cherry, American, 1955") and a country alone, where the work was made ("A. P. C.,
  Switzerland, ca. 1770–75");
- or the year comes from a range that is exactly the work's artist's Wikidata birth and death years
  (P569, P570; a two-digit second year is in the first one's century, "1928–87" → 1987).

Packs built from Wikidata give a date known only to the century or millennium as a round hundred,
written as a bare year ("Michelangelo, 1600" for *The Deposition*). So a round hundred isn't the
year made either, and the work has no year, when, per its artist's Wikidata dates (P569, P570):

- it's before the artist turned 10 (any wording: "Yosa Buson, 1700s", born 1716);
- or it's after the artist died and creatorInfo's last part is only that year. A museum's own
  wording after the artist's death stays, as other posthumous dates do: it's the museum's estimate
  for a work made from their design ("Hans Memling, ca. 1500", a glass roundel; Memling died 1494).

A round hundred inside the artist's life stays (Vrubel's *The Swan Princess*, 1900), though the
century rows still leave it out (see "Browse rows"). Without a year, a work shows none on cards, in
search results or on its artist's page. When its creatorInfo was only the artist and that year, the
creatorInfo is also left out of its details, since the artwork page shows creatorInfo's date ahead
of the year: the page then shows the artist and no date. The packs themselves keep the date, so
downloaded museums' pages, History and narration can still use it.

About 79% of works get a year.

### Sizes

A work's height and width in centimeters, for View at scale: its corrected size in the bucket's
`v1/sizes.json` (tools/sizes) when it has one, otherwise read from its `details` the way the app reads
them (`TombstoneLabel.readDetails`, mirrored by `tools/sizes/build_corrections.py`'s `read_size`,
including its rule that a side over 20 m is millimeters). Null when neither gives one, or when the
size can't be right: under 1 cm a side, over 150 m, or thinner than 1:150 (a garbled line). The app reads
the columns only when the index has them, so an index built before them still works, without sizes.

### Popularity

There is no popularity data in the packs. Works are ranked by how much people read about them and
their artists on English Wikipedia: page views over 60 days, log-scaled.

```
work score   = log10(1 + views of the work's own article) / log10(1 + the most any work has)
artist score = log10(1 + views of the artist's article)   / log10(1 + the most any artist has)
popularity   = 0.7 · work score + 0.3 · artist score
```

A work without an English article of its own has a work score of 0, so only its artist orders it
(about 97% of works); one whose artist has no English article is ordered by its own views alone.
An article about a series (Water Lilies, Sunflowers) gives every work in it the series' views. 0.7
was picked from 0.5, 0.7 and 0.85: lower lets an artist's minor works crowd out other artists'
famous ones, higher lets a month's spike in one article lead the list.

Ties (most of an artist's works without an article) break on reach, then artwork ID, so builds are
reproducible. Reach is how well known a work and its artist are on Wikipedia, plus the museum's
rank among the world's art museums (`research/museums/museums.json`, 1 = most visited):

```
reach = 4.0 · ln(1 + work's Wikipedia sitelinks)
      + 1.5 · ln(1 + artist's Wikipedia sitelinks)
      + 1.0 · (1 − (museum rank − 1) / 999)          (rank 1000 when unknown)
      + 0.3 if the museum has an English text for it (writeup or galleryText)
      + 0.2 if it's on view
```

A work's sitelinks come from Wikidata (`wikibase:sitelinks` through SPARQL, in batches of QIDs);
works without a QID count 0.

The page views come from `build/search/pageviews.json`, which `tools/search/export_pageviews.py`
writes from the page-view ranking preview in `build/ranking-preview/` (git-ignored; its NOTES.md
says how the views were fetched and how to fetch more). The build only reads the file, never
fetches, and stops without it (`--pageviews` picks another file). It has:

- `artists`: QID artist → views. A name-only artist the preview matched to a QID artist's article
  is in `aliases` (`"n:leonard de vinci": "Q762"`) instead; "Artists" above says when the build
  merges it into that artist, so the Louvre's Mona Lisa is Leonardo da Vinci's and gets his views.
  A name-only artist that isn't merged gets no artist views.
- `artworks`: artwork ID → views of its own article, and `articles`: artwork ID → that article's
  title. The article was found through the work's Wikidata sitelink, its series, or a title search;
  a series article (Water Lilies, The Scream) gives all its versions the same views, so browse rows
  and an artist's top works show one version per article (below and "Browse rows").

Values the preview didn't fetch are estimates: the median views of fetched artists with as many
Wikipedias, or fetched articles with as many sitelinks. A work the file doesn't list (a museum
added later, say) still gets its artist's views.

Artist popularity doesn't use page views yet: `1.5 · ln(1 + Wikipedia sitelinks) + ln(1 + number of
works in the cloud) / 4`.

An artist's top works (`artists.popular`) are their 5 most popular, skipping a work whose Wikidata
ID or article an earlier one has; the skipped ones fill in, in rank order, when the artist has
fewer than 5 others.

### Browse rows

In this order, each skipping works without an image, and works whose title is only their object
number or a Wikidata ID ("5120", "Q125973464"; they're still searchable). Every artwork row takes
works in popularity order, at most 2 per artist and at most 3 per museum (except a museum's own
highlights, which have no museum limit). Within a row, works with the same Wikidata ID appear once
(some museums photograph one object twice), and so do works with the same Wikipedia article (the
versions of a series, which tie on page views).

1. **Most Popular** (`popular`): the 25 most popular works.
2. **Famous Artists** (`artists`): the 20 most popular artists that have a portrait (kind `artists`).
3. **Movements** (`movement-<QID>`): a work's movement is its own P135, else its artist's first P135.
   The 8 movements with the highest summed popularity over their works (at least 20 works each) get a
   row of their 20 most popular works, titled with the movement's English label, capitalised.
4. **Centuries**, by year made, in this order: "Medieval Art" (1000–1399, `century-1000`), "The
   Renaissance" (1400–1599, `century-1400`), "17th Century" (`century-1600`), "18th Century"
   (`century-1700`), "19th Century" (`century-1800`), "20th Century" (`century-1900`) and "21st
   Century" (2000 on, `century-2000`), each with 20 works. A work counts for a century unless its
   year is a round hundred (1500, 1900, 2000: Wikidata-based packs give a date known only to the
   century or millennium that way, "1900" for a work of the 19th century, "2000" for one of the 2nd
   millennium) or, when its artist has Wikidata life dates, falls after the artist died or before
   they turned 10. A century with fewer than 20 such works has no row.
5. **Mediums**, in this order: "Sculpture" (`medium-sculpture`), "Photography" (`medium-photography`)
   and "Prints & Drawings" (`medium-prints-drawings`), each with 20 works of that medium (below). A
   medium with fewer than 20 works has no row.

   The century and medium rows show the works no earlier row on the page shows first, in popularity
   order, and only then the others (a work counts as shown when its ID, its Wikidata ID or its
   Wikipedia article is in an earlier row), so they don't repeat Most Popular and the movements.
6. **Museums** (`museum-<museum id>`): the 4 highest-ranked museums with at least 50 works get
   "Highlights of the <name>" (or "Highlights of <name>" when the name starts with "The") with their
   20 most popular works.

A row that ends up with no works is left out. The century and medium rows are kind `artworks`, like
the movement and museum rows.

#### Medium

A work's medium comes from its `details` (medium and size), compared case- and accent-insensitively,
with terms in English, German, French, Spanish, Italian and Dutch (the packs use the first three; the
full lists are in `tools/search/build_search.py`). Sizes are cut off first: each part of the text
(split at semicolons and line breaks) ends where its first measurement starts, a number with a unit
or "x", or a label such as Height, Image, Sheet, Base, Höhe, Bildmaß, hauteur followed by a colon or
a number (so "Bronze; Länge: … nach Foto gemessen" isn't a photograph).

- **Paintings are never in a medium row**, even when they also mention graphite or a screenprint
  ("Acrylic, screenprint, and graphite pencil on canvas"): oil (not oil pastel, oilstick or oil-based
  ink), acrylic (the paint, not acrylic sheet or acrylic gouache), tempera, distemper, encaustic,
  synthetic polymer paint, fresco, mural, wall painting, gold ground, canvas, or on linen (Öl, Acryl,
  Leinwand, huile, toile, óleo, olio, tela, olieverf, doek…). So is plaster with paint that isn't a
  cast ("plaster, paint": fresco fragments).
Some terms count only in the **first item** of the materials list: the text up to the first comma,
semicolon, "+", "&", or "and" (und, et, y, e, en), with "black and white" kept as one item.

- **Photography**: gelatin silver, silver print, albumen, chromogenic, C-print, dye transfer and dye
  destruction, daguerreotype, ambrotype, tintype, cyanotype, salted paper, platinum and palladium
  prints, carbon print, collodion, glass-plate negative, Polaroid, inkjet and pigment prints,
  woodburytype (Silbergelatine, gélatino-argentique…) anywhere in the text; photograph, photo or
  Fotografie in the first item ("rope and photographs" and "steel wire, panel, 2 drawings and 8
  photos" are installations; "photo transfer", "photo etching", "photo silkscreen", "photo-chromo
  lithography" and photocopies don't count); photogravure (heliogravure) when no other printmaking
  process is named ("Photogravure with silkscreened text" is a print; letterpress text is fine). A
  book or a reproduction (book, illustrated, binding, volume, published, reproduction, or "after" or
  "of" woodcuts, engravings, etchings, paintings, drawings or works) is a photograph only when a
  photographic process is in its first clause, up to the first semicolon or full stop ("Book with ten
  gelatin silver prints tipped in…", not "Book with one gravure and etching by Dalí…; … covers each
  with a gelatin silver print" or "Illustrated book with eight photogravures").
- **Sculpture**: sculpture, statue, carved, bas-relief, ronde-bosse, biscuit (bisque) porcelain,
  painted (polychrome) wood or stone, and techniques: lost-wax, welded or welding, modelled or
  modelling (not modelling paste), hollow-cast, body cast, or "cast" at the start of the details
  ("Cast; 125 × 105 cm", "Casted") (Skulptur, Rundplastik, geschnitzt, Lindenholz mit Fassung,
  sculpté, cire perdue…), anywhere in the text. Sculpture materials, bronze (not bronze powder, paint
  or mounts), marble, terracotta, plaster, alabaster, stucco (not English "stuck to"), stone (not "on",
  "to", "from" or "or" stone, as in a lithograph's "on zinc (or stone)"), limestone, sandstone,
  granite, basalt, schist, slate (not "slate-painted"), (Marmor, Gips, Kalkstein, marbre, plâtre,
  terre cuite…), count in the first item, and later ones only when the first item isn't a
  decorative-arts material: bois, porcelain, céladon, ceramic, faience, enamel (émail), champlevé,
  cloisonné, fluorite, watercolour or gouache. So "Bois (matériau), Bronze, Marbre, Dorure" (a commode
  with gilt-bronze mounts), "Porcelaine, Bronze, Dorure" (a mounted vase), "Champlevé enamel, bronze"
  (a brooch) and "Aquarelle, Gouache, Ivoire, Bronze" (a portrait miniature) aren't sculpture, while
  "Biscuit porcelain on an alabaster base" and "terre cuite émaillée" are. Wood, ivory, ceramics and
  metals other than bronze don't count on their own.
- **Prints & Drawings**: etching, engraving, lithograph, woodcut, linocut, screenprint, silkscreen
  (silk screen), aquatint, drypoint, mezzotint, monotype, collotype, letterpress, photogravure that
  isn't a photograph (above), print (Radierung, Kupferstich, Holzschnitt, Farbdruck, eau-forte,
  gravure…); and drawing media on paper, or with no other support named (not silk, ivory, metal,
  glass, wood, cloth or a panel): graphite, pencil, charcoal, chalk, crayon, pastel, pen, ink, wash,
  watercolour, gouache, marker (Bleistift, Kohle, Kreide, Feder, Tusche, Aquarell, Deckfarben, fusain,
  sanguine, pierre noire, plume, lavis…). Ink doesn't count as printing ink, with colours, on silk,
  or in a scroll or album (East Asian painting); manuscripts don't count.
- When more than one matches, Photography wins over Sculpture, which wins over Prints & Drawings. A
  panel alone means a painting. Anything else (ceramics, metalwork, textiles, a bare "paper", jewelry
  described only as "Engraved", no details) is in no medium row.

## Publishing

```bash
python3 tools/search/build_search.py        # → build/cloud/v1/search/<version>/ and build/search/images.json
python3 tools/search/publish_search.py      # new images, then the version's files, then index.json
```

Run them after museums are published. Lookups on Wikidata, Commons and Wikipedia are cached in
`data/search/`, so rebuilds are quick. Uploads use the R2 S3 API with a key for the public bucket
in `~/.config/museum-companion/r2-data.env` (`R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`,
`R2_SECRET_ACCESS_KEY`, mode 600). R2's free tier covers the writes (1M a month) and has no
download charges.

To test without uploading, serve `build/cloud` locally (`python3 -m http.server -d build/cloud 8000`)
and launch the app with `-SearchIndexURL http://localhost:8000/v1/search/index.json`.
