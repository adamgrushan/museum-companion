# Top 1,000 art museums: is the collection online?

*Compiled 2026-11-14. Nothing was downloaded from any collection database; this only records whether one exists.*

## Files

- `top-1000-art-museums.csv`: the list.
- `excluded-candidates.csv`: museums left out because they aren't strictly art museums, and why.

## Columns

| Column | Meaning |
|---|---|
| Rank | See "How the list was ranked" below. |
| Collection online | **Yes** if the public can look up the museum's works one by one online, with a page per artwork covering most of the collection or at least several hundred works. The catalogue can be on the museum's own website or a national or regional catalogue that includes the museum, such as Art UK, Joconde/POP (France), Goskatalog (Russia), Finna (Finland), DigitaltMuseum (Norway/Sweden), Kunstindeks Danmark, MuIS (Estonia), CER.ES (Spain), ColBase (Japan) or Museums of India. **No** if there are only a few highlight pages, the collection is only on Google Arts & Culture, the venue has no permanent collection, or nothing was found. |
| Where | Where the catalogue lives: the museum's own website or the name of the national catalogue. |
| Collection URL | Starting point for that catalogue. |
| Note | For a No, the reason, e.g. "no permanent collection" or "highlights only". |
| How checked | **Wikidata / website scan** (555, all Yes): artworks in Wikidata link to the museum's catalogue pages, Wikidata lists a catalogue URL, or a scan of the museum's website found a searchable collection. **web check** (156): a page or search result confirmed it. **hand-checked** (37) and **national catalogue rule** (8): set by hand, e.g. Russian state and municipal museums are all in Goskatalog. **best judgment (not confirmed)** (244): two rounds of web checks couldn't confirm these, usually because the museum's site blocked automated access or search turned up nothing. Treat them as provisional. Most are No (218 of the 265 Nos), and most rank below 250. |
| Annual visitors | From The Art Newspaper's 2024/25 survey where available, otherwise Wikidata. Blank if unknown. |
| Wikidata | The museum's Wikidata ID. |

## What counts as "strictly an art museum"

The list keeps museums whose main purpose is art: fine and decorative art, Asian and Islamic art, classical sculpture, modern and contemporary art.

It leaves out:
- encyclopedic, history and archaeology museums (British Museum, National Museum of Korea, Museo Egizio)
- palaces, castles and country houses (Versailles, the Forbidden City, Schönbrunn)
- exhibition halls with no permanent collection (Serpentine, CaixaForum, Kunsthalle Zürich)
- libraries, churches, and umbrella organisations whose museums are listed individually

Some calls are judgement calls. Where a palace is visited mainly for its art it stays in (Uffizi, Palazzo Pitti, Palazzo Ducale Mantua). All exclusions are in `excluded-candidates.csv`.

## How the list was ranked

No official "top 1,000 art museums" list exists.
- **Ranks 1–68:** art museums in The Art Newspaper's annual visitor survey, ordered by visitors.
- **Ranks 69–1,000:** ordered by a notability score that combines how many Wikipedia language editions cover the museum with its visitor numbers where Wikidata has them.

The top few hundred are solid. Past roughly rank 600, ordering is approximate and the cut-off at 1,000 is somewhat arbitrary, so a few well-known museums sit just outside it.

## Caveats

- A "Yes" sometimes rests on a national catalogue that covers only part of a collection, often paintings only. That is enough to know a source exists, not that it is complete.
- Rights vary: many collections that are online are not openly licensed. Which ones publish open data or an API is a separate question.
- Some museums are temporarily closed, e.g. the Centre Pompidou is shut for renovation until 2030.
