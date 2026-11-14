# Download status

*As of 2026-11-14 16:20 CET. All downloads are **paused**: no download is running. Data is in `data/sources/<museum-id>/` (local) and the private bucket `museum-companion-sources` (complete museums only).*

## Published to the public bucket (`museum-companion-data`)

The live catalog lists all 1,000 museums. Eight have a pack, 5,194 works in all; the rest show as "Coming soon".

| Museum | Works | Pack | In-copyright images in the pack |
|---|---|---|---|
| Museum of Modern Art | 1,273 | 56.4 MB | yes, all 1,273. Every on-view work that has an image; 235 have none in MoMA's data |
| National Gallery of Art | 1,118 | 66.3 MB | no |
| Rijksmuseum | 764 | 41.9 MB | no |
| Van Gogh Museum | 608 | 36.4 MB | yes, © Van Gogh Museum (published by the packs session) |
| Art Institute of Chicago | 508 | 28.5 MB | no |
| Cleveland Museum of Art | 428 | 26.6 MB | no |
| Statens Museum for Kunst | 403 | 22.5 MB | no |
| Solomon R. Guggenheim Museum | 92 | 7.2 MB | yes, all 92 |

On 2026-11-14 the user chose to publish complete museums, including in-copyright images, while the app is unreleased. The bucket is world-readable to anyone with its URL, so **check rights before the app ships**. Packs with in-copyright works are built with `make_pack_source.py`.

## Paused: incomplete, not published

Each command resumes where it stopped: finished requests are cached, and existing images are skipped.

| Museum | Where it stopped | Resume with (from `tools/sources/`) |
|---|---|---|
| Metropolitan Museum of Art | 1,980 of 2,198 on-view painting records fetched; images not started (the 66 images are from a first run that the Met blocked) | `python3 met.py metropolitan-museum-of-art`. 1 request/s: the Met's bot protection blocked a faster run. |
| The Met Cloisters | not started (queued after the Met) | `python3 met.py the-cloisters` |
| The Frick Collection | 54 of 145 images (paintings and sculptures from Wikidata/Commons; the Frick's own site forbids image downloads in robots.txt) | `python3 wikidata.py the-frick-collection --sculpture`. If Wikidata answers 429, wait a minute between tries. |
| Neue Galerie | not started; it has no collection online, and Wikidata lists 16 works | `python3 wikidata.py neue-galerie --sculpture` |
| Whitney Museum of American Art | script written (`whitney.py`); only its first files were fetched | `python3 whitney.py` (checks each work's page for "On view") |
| Dahesh Museum of Art | 104 images saved (in copyright); the museum has no permanent galleries | `python3 dahesh.py` |
| International Center of Photography | script written (`icp.py`); 341 pages cached, no images yet | `python3 icp.py` |
| Morgan Library & Museum, American Folk Art Museum | not started: stopped while working out how to read their sites; no script | needs a script |
| Studio Museum in Harlem, Bronx Museum, Noguchi Museum, Newark Museum of Art | not started; no script | needs a script |

## Not downloadable as things stand

- **Brooklyn Museum:** its API needs a free key you'd register for.
- **Museum of Arts and Design:** behind a Cloudflare bot check.
- **Rubin Museum of Art:** closed its galleries in October 2024.
- **The Frick's own site:** robots.txt disallows its images, which is why the Frick comes from Wikidata/Commons instead.

## Gaps in finished museums

AIC, NGA and SMK were downloaded before in-copyright images were allowed, so their packs have only the open works. Records without images:
- AIC: 249
- NGA: 267
- SMK: 508

Adding them needs a small change to each script (set `_downloadURL`), then a rerun and a rebuild.
