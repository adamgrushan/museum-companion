# Collection downloads

**Current progress, and which downloads are paused: [STATUS.md](STATUS.md).**

Downloaders that fetch museums' collection data into **pack sources** for `tools/packs/build_pack.py`. The museum list is `research/museums/museums.json`. Its candidate list and method are in `research/museums/README.md`.

```
research/museums/top-1000-art-museums.csv ─ make_registry.py ─▶ research/museums/museums.json   IDs, coordinates, country codes
museum APIs / open data                  ─ <source>.py ───────▶ data/sources/<museum-id>/       a pack source, ready for build_pack.py
```

## Output

`data/sources/<museum-id>/` (not in git):

| File | What |
|---|---|
| `museum.json` | The museum, from the registry. |
| `artworks.json` | Works with an **openly licensed image** (public domain / CC0), with pack fields only. |
| `images/` | Their images, long edge about 850–1,200 px. `build_pack.py` makes the 512 px copies. |
| `restricted.json` | Works that match the selection, but whose image isn't openly licensed. `image` points into `images-restricted/` when the museum's web image was downloaded. |
| `images-restricted/` | Those in-copyright images. **For internal use only**: fingerprinting and testing. |
| `source.json` | API, selection, licence, terms, download time, counts. |
| `cache/` | Raw API responses. A rerun only fetches what's new. |

**Selection:** works on view, following the Rijksmuseum precedent (`tools/scrape_rijks.py`). Mostly paintings, because the camera identifies flat works best. For museums whose API has no "on view" flag, the selection will have to be chosen per source.

**Rights:** `artworks.json` and `images/` hold only openly licensed images, so a pack built from them can be published. On 2026-11-14 the user chose to also download in-copyright images for internal use: fingerprinting and testing. Those are kept apart in `images-restricted/` and listed only in `restricted.json`, so they can't reach a pack by accident. Publishing them needs the museum's permission (`docs/scaling-plan.md`, "Open decisions"). Many museums' site terms forbid copying their images, which is the risk the user accepted for internal use. Text licences vary: AIC descriptions are CC BY 4.0, and Met, Cleveland, NGA and MoMA data are CC0. Each `source.json` records its licence and terms.

**Website scrapers** (museums without an API) obey `robots.txt`, wait at least 1 s between requests, and stop at bot protection rather than work around it.

## Downloaders

| Script | Museum IDs | Source | Selection |
|---|---|---|---|
| `met.py` | `metropolitan-museum-of-art`, `the-cloisters` | Met Collection API v1.1, at 1 request/s: its bot protection blocked a faster run | paintings on view; all of The Met Cloisters on view |
| `aic.py` | `art-institute-of-chicago` | AIC API (+ IIIF, needs the `AIC-User-Agent` header) | paintings on view |
| `cleveland.py` | `cleveland-museum-of-art` | Cleveland Open Access API | paintings on view |
| `smk.py` | `statens-museum-for-kunst` | SMK Open API | everything on display with an image |
| `nga.py` | `national-gallery-of-art` | NGA open-data CSVs on GitHub | paintings in public galleries |
| `moma.py` | `museum-of-modern-art` | MoMA open data on GitHub (CC0), and its 1,024 px web images | everything with a gallery in `OnView`. All in `restricted`: MoMA gives no per-work rights |

`rijksmuseum` and `van-gogh-museum` come from `tools/scrape_rijks.py` and `tools/scrape_vgm.py` via `tools/packs/make_sources.py`.

```bash
python3 tools/sources/make_registry.py      # after editing the CSV; existing IDs are kept
cd tools/sources && python3 met.py && python3 aic.py && python3 cleveland.py && python3 smk.py && python3 nga.py
python3 tools/packs/build_pack.py data/sources/art-institute-of-chicago
```

## Upload to R2

Downloads go to the **private** bucket `museum-companion-sources`, never the public one. The layout is in `docs/cloud-data.md`, under "Raw sources".

```bash
python3 tools/sources/sync_r2.py --all --dry-run   # what would be uploaded
python3 tools/sources/sync_r2.py --all             # every museum whose download finished (has source.json)
```

- **Only new or changed files are uploaded.** What's up is remembered by SHA-256 in `data/sources/.uploaded.json`.
- **Wrangler by default.** With `npx wrangler@4 login` it takes about 2 s per file, 8 at a time: fine for a few thousand images, too slow for hundreds of thousands.
- **The S3 API when an R2 key is set.** It runs 16 uploads at a time in one process. Create the key in the Cloudflare dashboard (R2 → Manage API tokens → Create API token, Object Read & Write, this bucket only). Then put `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID` and `R2_SECRET_ACCESS_KEY` in `~/.config/museum-companion/r2.env` (`KEY=value` lines) or the environment. The script never prints them.

## Freeing disk space

Once a museum is published and uploaded, its images on this Mac are only needed to rebuild its pack. They can be deleted and pulled back from the private bucket later.

```bash
python3 tools/sources/prune_local.py            # dry run: which museums pass the checks, and the space it would free
python3 tools/sources/prune_local.py --delete   # delete their images/ and images-restricted/
python3 tools/sources/restore_r2.py <museum-id> # pull a museum's images back from R2 (or --all)
```

- **What it checks first:** every file's SHA-256 against `.uploaded.json`, plus a spot check of the bucket. It also skips museums with a running or queued download, or a download not published yet. Pruned museums are listed in `data/sources/.pruned.json`, and `publish_complete.py` skips them until they're restored.
- **Delete `build/pack-sources/<museum-id>/` as well,** or almost no space comes back. `make_pack_source.py` hard-links every image there, so each image is one file with two names. That folder is staging for the pack builder and is rebuilt on every publish, so deleting it loses nothing.
- **Not done yet.** On 2026-11-26 the dry run found 466 museums that pass the checks, about 41 GB. The user chose to keep the files for now and delete them later if disk space runs short.

`common.py` holds the shared parts: a cached, paced HTTP client, image downloads with validation, and the output files. A new source is one script that builds the records and calls `Downloader.finish`.

## The other ~725 museums

The 735 museums with a collection online fall into three groups. Each needs different work.

1. **Open APIs with no key.** These are the downloaders above. The next candidates are Getty, Yale, Minneapolis and the Nationalmuseum (Sweden).
2. **APIs that need a free key**, which you'd sign up for: Smithsonian Open Access (SAAM, National Portrait Gallery, Freer, Hirshhorn, Renwick and others), Harvard Art Museums, the Brooklyn Museum, Paris Musées (the City of Paris museums), Europeana (many European museums at once) and DigitaltMuseum (Norway and Sweden).
3. **Websites only:** most of the rest. Each needs its own scraper, and its terms and `robots.txt` have to be checked first. This is the long tail.

Few sources outside group 1 say what's on view. Without that, a museum's selection has to come from another rule, such as its painting highlights or works with images, or from the museum itself.
