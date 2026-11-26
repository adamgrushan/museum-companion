# Download status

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
