# Museum packs: build, test, publish

The app ships with no museums. Each museum is a **pack** the visitor downloads on the Museums tab: its artworks, a 512 px image of each, and their identification fingerprints, in one archive. These tools make the packs, keep the museum list (the **catalog**) and upload both to a Cloudflare R2 bucket. The formats are in [docs/cloud-data.md](../../docs/cloud-data.md).

```
scraped data (data/vgm, data/rijks) ─ make_sources.py ─▶ build/pack-sources/<museum-id>/     ◀─ or any museum's data, delivered in this layout
build/pack-sources/<museum-id>/      ─ build_pack.py ──▶ build/packs/<museum-id>/<version>/  the staged pack (the benchmark runs against it)
                                                      └▶ build/cloud/v1/…                    the bucket, locally: catalog + pack files
build/cloud/                         ─ publish_r2.py ──▶ R2 bucket museum-companion-data      pack files first, the catalog last
```

Needs macOS with Xcode (`swiftc`, `sips`, `aa`) and Python 3. Publishing also needs Node.js for `npx` (`brew install node`).

## 1. Make the pack sources

```bash
python3 tools/packs/make_sources.py
```

Writes `build/pack-sources/van-gogh-museum/` (608 works) and `build/pack-sources/rijksmuseum/` (764) from the scraped data, with the same works and texts the app bundled until now. The images are hard links to the scraped files, so nothing is copied. Van Gogh Museum works get the museum's own text as their narration, spoken as is. Rijksmuseum works get none, so the app writes one live. To refresh the scraped data first, see "Refresh the collection data" in the [README](../../README.md).

## 2. Build the packs

```bash
python3 tools/packs/build_pack.py build/pack-sources/van-gogh-museum
python3 tools/packs/build_pack.py build/pack-sources/rijksmuseum
python3 tools/packs/catalog.py show
```

For each museum, `build_pack.py`:
1. Checks the source and stops if anything is wrong: the museum ID, duplicate object numbers, missing titles or images, and wrong field types (one wrong type would make the phone reject the whole pack). Fields the pack format doesn't have are left out, with a note.
2. Stages the pack in `build/packs/<museum-id>/<version>/pack/`, with images resized to 512 px JPEGs.
3. Computes `fingerprints.f16` with the app's own model and image preparation (`research/identification/bin/app_harness fingerprint-pack`, rebuilt first when the app's sources changed).
4. Archives the pack, extracts it again to check every file, and writes `pack.aar`, `manifest.json` and `fingerprints.f16` to `build/cloud/v1/museums/<museum-id>/<version>/`.
5. Points the museum's entry in `build/cloud/v1/catalog.json` at the new pack.

The two current museums come to about 36 MB (Van Gogh Museum) and 42 MB (Rijksmuseum).

**Versions:** every build gets a new version, the UTC time it started (`20261114-101500`); `--version` sets one. Pack files never change once built, because phones and caches keep them, so to update a museum, build it again. The catalog then points at the new version, and the app offers the update.

**The catalog** (`tools/packs/catalog.py`):

```bash
python3 tools/packs/catalog.py add-museums museums.json   # add or update museums from a JSON array; their packs are kept
python3 tools/packs/catalog.py show                       # every museum, its pack version and size
python3 tools/packs/catalog.py remove-pack <museum-id>    # back to "Coming soon"; the files stay in the bucket until you delete them
```

`add-museums` takes the fields each museum has and keeps the ones it doesn't, so a list without coordinates doesn't erase them. A museum with a pack keeps its details, which come from its source's `museum.json` with every build: the list only fills in what it lacks. The catalog file is only rewritten when something changed, since a new file means every phone downloads the list again.

**The museum list:** the catalog lists every museum the app knows about, most of them without a pack yet ("Coming soon"). It comes from `research/museums/top-1000-art-museums.csv`:

```bash
python3 tools/packs/import_museum_list.py research/museums/top-1000-art-museums.csv build/museums.json
python3 tools/packs/catalog.py add-museums build/museums.json
```

`import_museum_list.py` writes one `museum.json` object per row: name, city, country, its ISO country code and website (the list has no coordinates). Each museum's ID is its name as a slug, the way `Musée d'Orsay` becomes `musee-d-orsay`: lowercase ASCII with accents stripped, anything else turned into `-`. When two museums would share an ID, the higher-ranked one keeps it and the other gets its city added (`museum-of-modern-art` is MoMA, `museum-of-modern-art-ljubljana` the one in Ljubljana), then its Wikidata ID if that's still taken. It prints a note for every ID that isn't just the name.

IDs of museums without a pack can still change when the list does: a renamed museum, or a new one ranked above another with the same name. **Once a museum's pack is published its ID is fixed for good**, because it's part of every artwork ID in visitors' history. `PUBLISHED` in `import_museum_list.py` pins those IDs by Wikidata ID (`rijksmuseum`, `van-gogh-museum`); add a museum there when you publish its first pack. The script stops if the catalog has a pack for a museum whose ID the list doesn't produce.

## 3. Test locally

Serve the local copy of the bucket and point the app at it:

```bash
python3 -m http.server 8000 --directory build/cloud
```

In Xcode, Product → Scheme → Edit Scheme… → Run → Arguments, add `-MuseumCatalogURL http://localhost:8000/v1/catalog.json` to "Arguments Passed On Launch". The app reads it as a user default instead of the bucket's URL. Untick it to go back to the real catalog.
- **Simulator:** `localhost` is the Mac, so this works as is.
- **iPhone:** use the Mac's name on the same Wi-Fi instead, e.g. `-MuseumCatalogURL http://my-mac.local:8000/v1/catalog.json`. The first time, iOS may ask to let the app find devices on the local network; allow it.
- These are plain-http addresses, and App Transport Security allows them without any exception in the app's Info.plist: it never applies to `localhost`, IP addresses or `.local` names (checked on iOS 27). Any other plain-http address is refused.

Then open the Museums tab, download a museum and identify a few of its works. The server's log shows each request.

## 4. Publish

```bash
python3 tools/packs/publish_r2.py --dry-run   # what would be uploaded, and the exact commands
python3 tools/packs/publish_r2.py
```

`publish_r2.py` uploads every new or changed file under `build/cloud` with wrangler (`npx --yes wrangler@4 r2 object put … --remote`):
- **Pack files first, `v1/catalog.json` last,** so the catalog never lists a pack that isn't there yet. Before uploading anything it checks that every pack the catalog lists will be in the bucket, with the size and SHA-256 the catalog gives.
- **Caching:** pack files go up with `Cache-Control: public, max-age=31536000, immutable`, the catalog with `public, max-age=300`, so phones see changes within five minutes.
- **Only what's new:** uploaded files are remembered by SHA-256 in `build/cloud/.uploaded.json` and skipped next time. Versions replaced before they were ever published aren't uploaded.
- **Stops at the first failure.** Run it again to carry on from there.
- **Refuses to replace a published pack file.** Build a new version instead.

Afterwards it lists versions the catalog no longer points at, with the commands that delete them. Keep each for a week after its replacement is published, since phones may still be downloading it, then delete it.

**Keep `build/cloud`.** It isn't in git, and its `v1/catalog.json` is the master copy of the museum list: publishing a catalog built from an empty folder would replace the live list. If the folder is lost, download the live catalog into it before building or publishing (`curl -o build/cloud/v1/catalog.json https://pub-….r2.dev/v1/catalog.json`).

Check a published file's headers with `curl -sI https://pub-….r2.dev/v1/catalog.json`.

## One-time setup: Cloudflare R2

1. **Account:** sign up at [dash.cloudflare.com](https://dash.cloudflare.com) and enable R2 (R2 Object Storage in the sidebar). It has a free tier and charges nothing for downloads, but asks for a payment method; check the current pricing there.
2. **Log in from this Mac:** `npx wrangler@4 login` (opens the browser). For scripts or CI, set `CLOUDFLARE_API_TOKEN` (an API token with R2 edit rights) and `CLOUDFLARE_ACCOUNT_ID` instead.
3. **Create the bucket:** `npx wrangler@4 r2 bucket create museum-companion-data`
4. **Make it readable by the app:** `npx wrangler@4 r2 bucket dev-url enable museum-companion-data`. This prints the bucket's public address, `https://pub-….r2.dev`.
5. **Point the app at it:** set `CloudConfig.defaultCatalogURL` in `MuseumCompanion/Museums/CloudCatalog.swift` to that address + `/v1/catalog.json`.
6. **Publish** (step 4 above), then open `https://pub-….r2.dev/v1/catalog.json` in a browser.

**Before real users,** connect a custom domain to the bucket (in the dashboard, the bucket's Settings → Custom Domains; the domain's DNS must be on Cloudflare) and change `defaultCatalogURL` to it. The `r2.dev` address is rate-limited and meant for development. Moving is easy: the app only knows the catalog's URL, and pack URLs are relative to it.

**Rights:** a public bucket distributes everything in it. The Van Gogh Museum's images and texts are © Van Gogh Museum, Amsterdam (Vincent van Gogh Foundation); check each museum's terms before publishing its pack.

## Adding museums

For the data-collection work. Deliver each museum as a source folder in the layout of [docs/cloud-data.md](../../docs/cloud-data.md), "Producing museum data":

```
<museum-id>/museum.json     {"id", "name", "city", "country", "countryCode", "latitude", "longitude", "website"}
<museum-id>/artworks.json   one object per work, with the pack's artworks.json fields; "image" is a path inside the folder
<museum-id>/images/…        any size and format sips reads; build_pack.py makes the 512 px JPEGs
```

- **Museum ID:** a lowercase slug (`[a-z0-9-]+`) that never changes. It's part of every artwork's ID, including in visitors' saved history.
- **Object numbers** (`id`) must be unique within the museum.
- **`narration` and `sources`** are optional. Works with a `narration` are spoken as is. Works without one get a narration written live on the phone, from `sources` when present, otherwise from the web.

Then run `build_pack.py` on the folder; it says exactly what's wrong if anything is. Use the museum's ID from the catalog (`catalog.py show`), which `import_museum_list.py` made from the museum list, so the pack replaces its "Coming soon" entry rather than adding the museum twice. The full museum list, including museums without data yet, goes in as one JSON array of `museum.json` objects: `python3 tools/packs/catalog.py add-museums museums.json` (see "The museum list" above).

## Files

| Path | What |
|---|---|
| `make_sources.py` | Scraped Van Gogh Museum and Rijksmuseum data → pack sources. |
| `build_pack.py` | A pack source → a checked, fingerprinted, archived pack in `build/cloud`, added to the catalog. |
| `catalog.py` | The catalog: `add-museums`, `show`, `remove-pack`. Also imported by the other tools. |
| `import_museum_list.py` | The museum list (`research/museums/top-1000-art-museums.csv`) → `museums.json` for `add-museums`, with each museum's ID. |
| `publish_r2.py` | `build/cloud` → the R2 bucket. |
| `build/pack-sources/`, `build/packs/`, `build/cloud/` | Their output. Not in git. |
