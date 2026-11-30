# Cloud data: layout and formats (v1)

*How museum data is stored in the cloud and downloaded by the app. This is the contract between the data tools (`tools/packs/`), the app (`MuseumCompanion/Museums/`) and whoever produces museum data. Plan: [scaling-plan.md](scaling-plan.md).*

**Where it lives:** a Cloudflare R2 bucket, `museum-companion-data`, readable by anyone with the link. For development that link is the bucket's `r2.dev` address, `https://pub-55fc0026df1747d89703fd0c2a0f5f33.r2.dev`, which Cloudflare rate-limits. Before real users, put a custom domain in front of it. The bucket can't be listed, so a file is only reachable by someone who knows its path.

**The app knows one URL: the catalog.** Everything else is found from there, so moving to another host means uploading the same files and changing that one URL.

## Bucket layout

```
v1/catalog.json                                     the museum list (the only file ever replaced)
v1/museums/<museum-id>/<pack-version>/pack.aar      one museum's download
v1/museums/<museum-id>/<pack-version>/manifest.json the pack's manifest, readable without downloading it
v1/museums/<museum-id>/<pack-version>/fingerprints.f16  the pack's fingerprints (for a future global search)
v1/hires/<museum-id>/manifest.json                  the museum's high-res images (see High-res images)
v1/hires/<museum-id>/<hash>.jpg                     one work's high-res image, for the viewer and View at scale
```

Rules:
- **Pack files never change.** A new build gets a new `<pack-version>` folder, so a half-finished download can always resume, and caches never serve a stale pack.
- **Upload the pack first, the catalog last.** Then the catalog never points at a file that isn't there yet.
- **Caching:** `Cache-Control: public, max-age=31536000, immutable` on pack files, and `public, max-age=300` on `catalog.json`.
- **Old versions:** keep the previous version of each pack for a week after publishing a new one (people may be mid-download), then delete it.

`v1` is the format version. A breaking change to any format below goes under `v2/`, and the app reads the folder it understands.

## Identifiers

- **Museum ID:** a lowercase slug, `[a-z0-9-]+`, e.g. `rijksmuseum`, `van-gogh-museum`, `louvre`. It never changes once the museum's pack is published; before that, an ID made from the museum list can still change with it (`tools/packs/README.md`, "The museum list").
- **Object number:** the museum's own ID for a work (`SK-C-5`). It only has to be unique within its museum.
- **In the app,** an artwork's ID is `<museum-id>/<object-number>` (`rijksmuseum/SK-C-5`), so two museums can use the same object number.
- **Pack version:** a UTC timestamp, `YYYYMMDD-HHMMSS`. Versions are only compared for equality: any difference from the installed one means "update available".

## catalog.json

```json
{
  "formatVersion": 1,
  "generatedAt": "2026-11-14T10:15:00Z",
  "museums": [
    {
      "id": "rijksmuseum",
      "name": "Rijksmuseum",
      "city": "Amsterdam",
      "country": "Netherlands",
      "countryCode": "NL",
      "latitude": 52.36,
      "longitude": 4.8852,
      "website": "https://www.rijksmuseum.nl/en",
      "pack": {
        "formatVersion": 1,
        "version": "20261114-101500",
        "url": "museums/rijksmuseum/20261114-101500/pack.aar",
        "size": 41234567,
        "sha256": "9f2c…",
        "artworkCount": 764,
        "fingerprintModel": "dinov3_s-v1",
        "builtAt": "2026-11-14T10:15:00Z"
      }
    },
    { "id": "louvre", "name": "Louvre", "city": "Paris", "country": "France", "countryCode": "FR", "pack": null }
  ]
}
```

| Field | Required | Meaning |
|---|---|---|
| `formatVersion` | yes | `1`. |
| `museums[].id`, `name` | yes | See Identifiers. |
| `city`, `country`, `countryCode` (ISO 3166-1 alpha-2), `latitude`, `longitude`, `website` | no | Shown in the museum list and used to sort and search it. |
| `pack` | no | `null` or missing: the museum is listed but can't be downloaded yet ("Coming soon"). |
| `pack.url` | yes | Relative to `catalog.json`'s own URL, like a link on a web page, or absolute. |
| `pack.size`, `pack.sha256` | yes | Of `pack.aar`, in bytes and lowercase hex. The app checks both before installing. |
| `pack.fingerprintModel` | yes | Must equal the app's model ID, or the app offers no download ("Needs a newer app version"). |
| `pack.formatVersion` | yes | The pack format below, `1`. |
| `pack.artworkCount`, `pack.builtAt` | yes | Shown to the visitor. |

## pack.aar

An [Apple Archive](https://developer.apple.com/documentation/applearchive) compressed with LZFSE: `aa archive -d <pack dir> -o pack.aar -a lzfse`. iOS extracts it natively. The pack folder holds:

```
manifest.json
artworks.json
fingerprints.f16
images/<file>.jpg
```

Paths inside a pack are relative, with no `..`, no absolute paths and no links. The app refuses a pack that breaks this.

### manifest.json

```json
{
  "formatVersion": 1,
  "museum": { "id": "rijksmuseum", "name": "Rijksmuseum", "city": "Amsterdam", "country": "Netherlands", "countryCode": "NL", "website": "https://www.rijksmuseum.nl/en" },
  "version": "20261114-101500",
  "builtAt": "2026-11-14T10:15:00Z",
  "artworkCount": 764,
  "fingerprints": { "model": "dinov3_s-v1", "dimension": 768, "count": 764, "encoding": "float16-le", "file": "fingerprints.f16" }
}
```

### artworks.json

An array with one object per artwork, in the same order as the fingerprint rows.

| Field | Required | Meaning |
|---|---|---|
| `id` | yes | Object number, unique within the museum. |
| `title` | yes | |
| `image` | yes | Path inside the pack, e.g. `images/SK-C-5.jpg`. JPEG, long edge 512 px. |
| `artist`, `creatorInfo`, `details` | no | Artist name; "artist, date" line; medium and size. |
| `url` | no | The work's page on the museum's website. |
| `imageURL` | no | A larger remote image, for future use. |
| `onView` | no | Default `true`. |
| `writeup` | no | The museum's own English description. |
| `writeupDutch` | no | A description in the museum's language when there's no English one. The field name is historical. |
| `galleryText`, `provenance` | no | The wall text and the ownership history, in English. |
| `wikipediaTitle`, `artistWikipediaTitle`, `dutchWikipediaTitle`, `artistDutchWikipediaTitle`, `wikidataID`, `artistWikidataID` | no | Links resolved ahead of time, for live web lookups. |
| `narration` | no | **The narration written ahead of time.** The app speaks the title and artist, then this text, with no live writing. Without it, the app writes a narration live, as it does today. |
| `sources` | no | **Source material gathered ahead of time**: `[{ "name": "Wikipedia: The Night Watch", "kind": "work", "text": "…" }]`, where `kind` is one of `record`, `work`, `subject` or `artist`. When present, the app uses these instead of live web requests, for live narration and for follow-up questions. |

### fingerprints.f16

`count × dimension` little-endian IEEE 754 half-precision floats, one L2-normalised row per artwork, in `artworks.json` order: 768 × 2 = 1,536 bytes per artwork.
- **How they're made:** from each pack image, using the app's own Core ML model and image preparation (the whole image, letterboxed to a square). `research/identification/app_harness`'s `fingerprint-pack` mode does this.
- **Model ID:** `dinov3_s-v1`. Changing the model, or how images are prepared, means a new model ID and rebuilding every pack.

## On the phone

1. **Catalog:** fetched at launch and when the Museums list is pulled down. It's cached, so the list still shows offline.
2. **Download:** choosing a museum downloads `pack.aar` in a background download, so it continues if the visitor leaves the app.
3. **Check:** the size and SHA-256 are verified, the archive is extracted to a temporary folder and the files are validated.
4. **Install:** the folder is moved into `Application Support/Museums/<museum-id>/`, excluded from iCloud backup since it can be downloaded again. An older version is replaced only once the new one is complete.
5. **Identify:** the identification index is every installed museum's fingerprints. Nothing is computed on the phone.
6. **Remove:** a museum can be deleted from the Museums tab. History entries keep their title and narration.

## High-res images

A larger copy of a work's image than its pack's 512 px one, for the full-screen viewer and View at scale to zoom into, hosted here so it doesn't depend on the museum's own server. Optional: a work without one falls back to the museum's image (`imageURL`), then to the pack's.

```
v1/hires/<museum-id>/manifest.json   the museum's high-res images, by artwork ID
v1/hires/<museum-id>/<hash>.jpg      one work's high-res image
```

- **Keyed by artwork ID** (`<museum-id>/<object number>`, as `Artwork.id`), which never changes and which packs, Search and saved works all carry. Object numbers can hold spaces, slashes and any script, so the file is named by a hash of the ID: `<hash>` is the first 20 hex digits of the SHA-1 of the UTF-8 bytes of the full artwork ID (`rijksmuseum/SK-C-5`). The app never computes it; it reads the file name from the manifest.
- **Image:** JPEG, long edge up to 4,096 px, never upscaled, the same picture (crop and orientation) as the pack's image.
- **Manifest:** lists only images that exist, so the app never asks for one that isn't there (r2.dev is rate-limited). `file` is the image's name beside the manifest (a plain name, no slashes), `w` and `h` are in pixels, and `bytes` is the file's size.

  ```json
  { "version": 1, "images": { "rijksmuseum/SK-C-5": { "file": "3f2a9c0b5d4e8f1a7b6c.jpg", "w": 4096, "h": 3424, "bytes": 2483312 } } }
  ```
- **Order:** upload a museum's images first, then its manifest, so the manifest never lists a file that isn't there yet.
- **Caching:** `public, max-age=300` on `manifest.json`, which grows as images are added. An image can be replaced with a better copy under the same name, so don't mark images immutable.

On the phone (`HiResImages`):
- The full-screen viewer shows the page's image at once, then the high-res image if the manifest lists the work, else the museum's own, keeping the zoom and the spot in view as the sharper image lands.
- An artwork's page loads the high-res image as soon as it opens and fades it in over the work, so the viewer and View at scale open with it already in hand. View at scale fades it in over the work in front of you: the one work, or on a wall the one you've stopped at, one at a time. A work that goes off screen lets its high-res image go.
- A museum's manifest is fetched once and kept for a day, in `Caches/HiResImages/manifests/`. A museum with none (404) is remembered as having none for a day as well. So a newly uploaded image reaches phones within a day.
- Downloaded images are kept in `Caches/HiResImages/<museum-id>/`, up to 500 MB, the least recently viewed going first. A kept file whose size differs from the manifest's `bytes` is downloaded again.
- History entries saved before museum packs carry a bare object number rather than an artwork ID, and get no high-res image.
- The images are found beside the catalog (`hires/` next to `catalog.json`), so `-MuseumCatalogURL http://localhost:8000/v1/catalog.json` tests a local copy of them too.

## Building and publishing

See `tools/packs/README.md`. In short:

```bash
python3 tools/packs/make_sources.py                  # existing museums' data → build/pack-sources/<id>/
python3 tools/packs/build_pack.py build/pack-sources/rijksmuseum   # → build/cloud/v1/… and the catalog entry
python3 -m http.server 8000 --directory build/cloud   # test locally: run the app with -MuseumCatalogURL http://localhost:8000/v1/catalog.json
python3 tools/packs/publish_r2.py                     # upload new files to R2, the catalog last
```

## Producing museum data

What the tools need for each museum, so data from any source can be packed:

```
<source dir>/museum.json      {"id", "name", "city", "country", "countryCode", "latitude", "longitude", "website"}
<source dir>/artworks.json    the artworks.json fields above; "image" is a path relative to <source dir>, any size
<source dir>/images/…         the images
```

The full list of museums, including ones without data yet, goes to `python3 tools/packs/catalog.py add-museums <museums.json>`, a JSON array of `museum.json` objects; `tools/packs/import_museum_list.py` makes it from `research/museums/top-1000-art-museums.csv`. Those appear in the app as "Coming soon" until their pack is built.

`research/museums/museums.json` (made by `tools/sources/make_registry.py`) is the same list with the same IDs, because it uses `import_museum_list.py` to make them. It adds coordinates from Wikidata, and each museum's rank, Wikidata ID and collection-online answer. `add-museums` accepts it as is and ignores the extra fields.

## Raw sources (private bucket)

Downloaded collection data lives in a second bucket, **`museum-companion-sources`**, which has no public URL. Only the account can read it, with wrangler or an R2 API key. That keeps full-size images, cached API responses and in-copyright records out of the public bucket, which publishes everything in it. Only built packs go public.

```
registry/museums.json                    research/museums/museums.json
museums/<museum-id>/museum.json          a pack source (above), ready for build_pack.py
museums/<museum-id>/artworks.json
museums/<museum-id>/images/<file>.jpg    openly licensed images, long edge ~850–1,200 px
museums/<museum-id>/restricted.json      works without an openly licensed image
museums/<museum-id>/images-restricted/<file>.jpg   their in-copyright images: internal use only (fingerprinting, testing)
museums/<museum-id>/source.json          API, selection, licence, terms, download time, counts
museums/<museum-id>/cache.tar.gz         the raw API responses
```

Unlike packs, these files are replaced in place when a museum is downloaded again: it's working data, and nothing caches it. The downloaders are in `tools/sources/` and write `data/sources/<museum-id>/` locally. `tools/sources/sync_r2.py` uploads new and changed files. See `tools/sources/README.md`.
