# Download status

## Paused on 2026-11-26 at 18:50 EST

**The user paused all download and publish work.** Nothing is running: the 8 downloads, their queues, and the publish loop were stopped. Rerunning a download picks up where it stopped, because API responses are cached and images already on disk are skipped. The sections after this one date from 2026-11-23 and are out of date.

**What was running:** lifting the caps on 47 museums whose earlier downloads stopped at about 3,000 works or fewer. That's the 8 museums from Wikidata and 39 museum-site downloads. The Center for Creative Photography is the 40th and is held by the user's choice. The background is in `research/museums/collection-status.md`.

### Finished and published (31)

| Museum | Before | Now |
|---|---:|---:|
| Tokyo Photographic Art Museum | 3,000 | 14,150 |
| Designmuseum Denmark | 2,998 | 10,000 (Kunstindeks Danmark returns at most 10,000 of its 15,033) |
| Museum of Art Fort Lauderdale | 2,989 | 9,499 |
| Altes Museum | 2,997 | 9,095 |
| National Museum of Modern Art, Kyoto | 3,000 | 8,890 (published after the pause, 18:53) |
| Reykjavik Art Museum | 3,000 | 8,492 |
| Museum of Decorative Arts in Prague | 3,000 | 7,570 |
| Musée Gustave Moreau | 2,991 | 7,325 |
| Nationalmuseum (Wikidata) | 2,887 | 7,006 |
| National Museum in Warsaw (Wikidata) | 2,985 | 6,416 |
| Taipei Fine Arts Museum | 2,000 | 6,134 |
| Yokohama Museum of Art | 2,990 | 5,658 |
| M. K. Čiurlionis National Art Museum | 3,000 | 5,637 |
| Smithsonian American Art Museum (Wikidata) | 2,675 | 5,243 |
| Museum für Moderne Kunst | 3,000 | 4,950 |
| Akron Art Museum | 2,999 | 4,761 |
| Museum van Bommel van Dam | 3,000 | 4,712 |
| Chester Beatty Library | 3,000 | 4,597 |
| Museum of Asian Art | 3,000 | 4,493 |
| National Gallery (Wikidata) | 2,666 | 3,990 |
| Museo del Prado (Wikidata) | 2,409 | 3,979 |
| Louvre | 2,999 | 3,965 |
| Zentrum Paul Klee | 3,000 | 3,887 |
| New Taipei City Yingge Ceramics Museum | 2,990 | 3,737 |
| Museu Picasso | 2,995 | 3,612 |
| Hermitage Museum (Wikidata) | 2,879 | 3,438 |
| Moritzburg | 2,999 | 3,269 |
| Museum of Art and Crafts Hamburg | 2,937 | 3,261 |
| Kunsthistorisches Museum (Wikidata) | 2,651 | 3,196 |
| M+ | 1,464 | 2,674 |
| Royal Museum of Fine Arts Antwerp (Wikidata) | 2,135 | 2,316 |

In all, these 31 museums went from 87,635 works to 175,952.

### Stopped part-way (16 museums)

Their packs still hold the earlier, capped download.

| Run (from `tools/sources`) | Museums | Where it stopped |
|---|---|---|
| `vam.py` | Victoria and Albert Museum | 37,888 works chosen; 21,317 of their images downloaded |
| `icp.py` | International Center of Photography | Listing works: page 20,100 of 54,808. Images not started. About a day left |
| `mmca.py` | MMCA, South Korea | Work 2,800 of 5,974 |
| `rietberg.py` | Museum Rietberg | Object page 7,600 of 14,841 |
| `mamco.py` | MAMCO | 3,380 of 3,853 images |
| `shuzo.py museum-of-contemporary-art-tokyo national-museum-of-art-osaka fukuoka-art-museum` | MOCA Tokyo, then Osaka and Fukuoka Art Museum | MOCA Tokyo: 4,357 of 7,219 images. The other two not started. Tokyo Photographic and Kyoto, from the same run, are done |
| `parismusees.py musee-d-art-moderne-de-paris`, then `musee-bourdelle`, then `petit-palais` (one run each) | Musée d'art moderne de Paris, Musée Bourdelle, Petit Palais | MAM Paris: listing page 2,000 of 4,604. The other two not started |
| `jmapps.py` (no arguments: all 16 of its museums, uncapped) | 21st Century Museum of Contemporary Art, Hyōgo, Fukuoka Prefectural, Kumamoto, Shimane and 11 more | 21st Century: 2,300 of 3,916. The rest not started. It includes Miyagi, which so far has 1,500 of its 18,678 records |

**Held:** `ccp.py` (Center for Creative Photography). Uncapped, it's about 60,000 prints, a ~3.6 GB pack, ~38 GB of disk and ~2 days.

### To resume

1. Run each download above from `tools/sources`, logging to `data/sources/logs/<script>.log`, for example `python3 -u vam.py >> ../../data/sources/logs/vam.log 2>&1`. They can run side by side. The queue and publish-loop scripts used on 2026-11-26 lived in a temporary folder and may be gone.
2. Publish what's finished with `python3 tools/sources/publish_complete.py`. It skips a museum whose download hasn't finished (files newer than its `source.json`), so the stopped museums keep their current packs until their run completes.
3. Rebuild and publish Search (`tools/search/README.md`), offline, as on 2026-11-26.

**Search was rebuilt and published after the pause** as version 20261127-001144: all 554 published museums, 413,356 works (up from 402 museums and 171,629 works). It was built offline, with no new Wikidata or Wikipedia lookups. Page views cover only the works ranked before. The user chose to rate the rest equally on popularity, so they rank by their artist's page views where those were fetched, then by the older sitelink-and-museum score.

The upload to the private bucket that the pause cut short (8,323 of Tokyo Photographic's raw images, and 1 or 2 files each for 4 other museums) was finished after the pause.

**Disk:** 34 GB free when paused, down from 81 GB earlier that day. About 6–8 GB of it is old pack versions in `build/packs` and `build/cloud/v1/museums`, which are safe to delete. The 41 GB of images already in R2 can go too, if space runs short: see "Freeing disk space" in [README.md](README.md). The remaining downloads need roughly 20–25 GB.

## As of 2026-11-23

*As of 2026-11-23 22:20 CET. Downloads are running. Finished museums are published with `python3 tools/sources/publish_complete.py`: the pack goes to the public bucket and the raw data to the private one.*

## Published (public bucket `museum-companion-data`)

The catalog lists all 1,000 museums. 29 have a pack, 19,008 works in all; the rest show as "Coming soon". On 2026-11-14 the user chose to publish in-copyright images while the app is unreleased, so most packs contain them. **Check rights before the app ships.**

| Museum | Works | Source |
|---|---|---|
| Museu Picasso | 2,995 | museum website |
| International Center of Photography | 2,969 | museum website (sample of its archive; no display status) |
| Studio Museum in Harlem | 1,897 | museum website (whole online collection; no display status) |
| M+ | 1,464 | M+ open data (GitHub) + website |
| National Gallery of Art | 1,373 | NGA open data |
| Museum of Modern Art | 1,273 | MoMA open data |
| Statens Museum for Kunst | 911 | SMK Open API |
| Rijksmuseum | 764 | Rijksmuseum open data |
| Art Institute of Chicago | 752 | AIC API |
| Alte Pinakothek | 716 | Pinakotheken search API |
| Tate Britain | 702 | Tate artwork API |
| Van Gogh Museum | 608 | museum website |
| Noguchi Museum | 462 | Noguchi catalogue raisonné. Its terms reserve copyright and ask for written permission to download. |
| Cleveland Museum of Art | 428 | Cleveland Open Access API |
| Tate Modern | 396 | Tate artwork API |
| Dahesh Museum of Art | 303 | museum website (no permanent galleries) |
| Musée Cognacq-Jay | 274 | Paris Musées website |
| The Frick Collection | 145 | Wikidata + Commons (the Frick's robots.txt forbids image downloads) |
| Hong Kong Museum of Art | 115 | LCSD collection portal |
| Solomon R. Guggenheim Museum | 92 | museum website API |
| Whitney Museum of American Art | 80 | Whitney open data + website |
| Metropolitan Museum of Art | 71 | Met API. **Incomplete: being rerun.** The Met's image server blocked part of the first run. |
| Vatican Museums | 69 | Wikidata + Commons |
| Guggenheim Museum Bilbao | 42 | museum website |
| Bronx Museum of the Arts | 34 | museum website (only 34 works online) |
| Tate St Ives | 28 | Tate artwork API |
| Musée de l'Orangerie | 16 | Wikidata + Commons (its own site and the Orsay's are behind Cloudflare) |
| Neue Galerie | 16 | Wikidata + Commons (no collection online) |
| Pinakothek der Moderne | 13 | Pinakotheken API (the museum withholds most images) |

## Running

| What | Script | Notes |
|---|---|---|
| The Met, then The Met Cloisters | `met.py` | 1.5 s per request: the Met's bot protection blocks faster runs. |
| Louvre and Louvre-Lens | `louvre.py` | Wikidata's Louvre IDs (P9394) → the Louvre's per-object JSON, filtered to works on display. The Louvre's search pages are behind a bot check. |
| Paris Musées (Petit Palais, MAM Paris, Bourdelle, Cernuschi, Vie romantique) | `parismusees.py` | Cognacq-Jay is done. |
| MMCA Korea, National Gallery Singapore | `mmca.py`, `ngs.py` | M+ and Hong Kong Museum of Art are done. |
| Berlin State Museums | `smb.py` | SMB publishes no display status, so this takes collection objects with images. Skipped: the Pergamon and Museum of Islamic Art (closed building) and the Kupferstichkabinett (works on paper). |
| V&A, National Portrait Gallery, National Galleries Scotland | agent writing `vam.py` etc. | |
| Prado, Reina Sofía, Thyssen | agent writing `prado.py` etc. | |
| Wikidata layer: every other museum with ≥ 20 works on Wikidata, by rank | `wikidata_batch.py` | About 390 museums, ~140,000 works, at ~2 images/s, so ~20 hours. It skips museums in `data/sources/.dedicated.json`. Selection: in the collection, not known to be on view. |

## Can't be downloaded as things stand

| Museum | Why |
|---|---|
| Morgan Library & Museum | Cloudflare bot check (12 works on Wikidata: too few) |
| American Folk Art Museum | 403 for our User-Agent, 30 s crawl delay (6 on Wikidata) |
| Belvedere, Belvedere 21 | bot check on sammlung.belvedere.at |
| Fondation Louis Vuitton | Akamai "Access Denied" |
| Louvre Abu Dhabi | Cloudflare. Its collection API needs an access token embedded in the site's code; using it would get around their access control. |
| Dresden State Art Collections | proof-of-work bot check, and robots.txt turns away Anthropic's crawlers. The Wikidata layer covers its museums instead. |
| Museum of Arts and Design | Cloudflare |
| Brooklyn Museum | its API needs a key you'd register for |
| Newark Museum of Art | site not responding |
| Museum Brandhorst | the site withholds every image |
| Closed | Rubin Museum (since 2024), Neue Pinakothek, Tate Liverpool, Pergamon Museum, Centre Pompidou (until 2030) |

## Notes

- **User-Agent:** `MuseumCompanion/0.1 (personal research project; adamjgrushan@gmail.com)`. Wikimedia throttled the anonymous one, even at one request a second. The user chose this address on 2026-11-23.
- **Wikidata's query service** was on an emergency limit of one query a minute during an outage; `wikidata_batch.py` waits and retries.
- **`pinakotheken.py` needs Python 3.12 or later:** the site requires TLS 1.3, which the system Python's LibreSSL lacks. A uv-installed `python3.12` works.
- **A rerun resumes.** API responses are cached, and existing images are skipped.
- **The publisher holds back incomplete downloads.** `publish_complete.py` skips a museum that's downloading again or whose image downloads mostly failed.
