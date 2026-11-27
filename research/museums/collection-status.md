# Collection status of the top 1,000 art museums

*Built 2026-11-26 12:57 from what we'd already written down: the museum list (top-1000-art-museums.csv), the live catalog, each download's source.json, tools/sources/BLOCKED.md and STATUS.md, and the downloader agents' progress notes. No museum was checked again. The same table is in collection-status.csv.*

## Summary

- **547 museums are live**, with **313,764 works** in all. 162,362 of those works have images that aren't openly licensed (internal use only).
- **8 are still downloading.**
- **445 aren't collected.** 265 of them have no collection online at all.

### Groups

A museum can be in more than one group, so the counts add up to more than 1,000. For example, the Prado is in *Wikimedia* and *Blocked*: its own site blocks us, so its works come from Wikidata.

| Group | Museums | What it means |
|---|---:|---|
| Wikimedia | 379 | Works and images from Wikidata and Wikimedia Commons. |
| Museum's own site | 147 | The museum's (or its parent organisation's) website, API or open data, including catalogue software hosted for it (eMuseum, jmapps, Navigart, zetcom). |
| Shared catalogue | 21 | *Added.* A national or regional catalogue or aggregator covering many museums: Joconde/POP, Kunstindeks Danmark, SHŪZŌ (Japan), Lombardia Beni Culturali, museum-digital, LIMIS, SearchCulture.gr, Google Arts & Culture. |
| Not available | 307 | No collection online, nothing usable (no images, only highlights, under the 10-work minimum), or closed. |
| Blocked | 84 | Bot protection, robots.txt says no, or robots.txt turns away AI crawlers. Also includes live museums whose own site blocked us, so we used Wikidata instead. |
| Licensing | 8 | Copyright or licence terms kept works out, or left a rights question open. |
| Needs key or token | 12 | *Added.* An API key you'd register for, or a key or token embedded in the site's code. |
| Site down | 30 | *Added.* Not answering, timing out or under maintenance. About 12 are worth a retry. |
| Held or deferred | 21 | *Added.* Held for your decision, or doable but fiddly. |
| Still downloading | 8 | *Added.* Publishes automatically when it finishes. |

### Is what we pulled complete?

**Update, 2026-11-26 about 13:45:** you chose to lift the caps. The 8 Wikidata museums and 39 of the 40 capped website museums are re-downloading with no cap (the counts below are from before). The Center for Creative Photography (983) is held by your choice: about 60,000 prints, a ~3.6 GB pack, ~38 GB of disk and ~2 days. **Paused, 2026-11-26 18:50 EST:** you paused the work. 31 of the 47 finished (87,635 → 175,952 works) and 16 stopped part-way; the details and how to resume are in tools/sources/STATUS.md.

Judged only from what's recorded: each download's selection rule and the counts in the notes.

| Complete? | Live museums | What it means |
|---|---:|---|
| Yes | 106 | We have every work with an image the source offers: all works on view where the museum says what's on view, otherwise its whole online collection. |
| Capped | 48 | More works were available. We stopped at a limit (usually 3,000, lower for slow servers) or took a sample. |
| Partial | 393 | The source or our selection leaves part out: Wikidata's subset, paintings only, missing images, or only the highlights the museum puts online. |

By source:

| Source | Live museums | Works | Yes | Capped | Partial |
|---|---:|---:|---:|---:|---:|
| Wikimedia | 379 | 130,447 | 0 | 8 | 371 |
| Museum's own site | 147 | 142,696 | 95 | 31 | 21 |
| Shared catalogue | 21 | 40,621 | 11 | 9 | 1 |

### Why the Wikidata counts look low

Your hunch is right. None of the 379 museums we got from Wikidata can count as complete, because of how we collected them:

- **We took only paintings and sculptures.** Drawings, prints, photographs, decorative arts and everything else are left out.
- **Only works with a free image on Wikimedia Commons.** Commons can't host photos of art still in copyright, so most 20th- and 21st-century art is missing. Modern and contemporary museums get very few works.
- **Only works someone has entered on Wikidata.** Coverage depends on volunteers and varies a lot from museum to museum.
- **8 big museums hit our own 3,000-row limit on the Wikidata query:** the Hermitage, the Prado, the National Gallery, the Kunsthistorisches Museum, Nationalmuseum, the National Museum in Warsaw, the Royal Museum of Fine Arts Antwerp and the Smithsonian American Art Museum.

Every one of these museums has its own catalogue online (per the museum list), which we didn't download, and we never recorded how many works those catalogues hold. So the notes can't say how much is missing for each museum. Measuring that would mean counting each museum's own catalogue, a new check.

The most obvious cases, museums ranked in the top 150 with fewer than 200 works from Wikidata:

| Rank | Museum | Works |
|---:|---|---:|
| 2 | Vatican Museums | 69 |
| 18 | Tokyo National Museum | 71 |
| 22 | Museo Soumaya | 184 |
| 24 | Scottish National Gallery | 111 |
| 38 | National Museum of Western Art | 197 |
| 41 | Musée du quai Branly | 88 |
| 44 | Musée de l'Orangerie | 16 |
| 47 | The Huntington Library, Art Museum, and Botanical Gardens | 49 |
| 49 | Albertina | 84 |
| 51 | Tel Aviv Museum of Art | 79 |
| 58 | Palazzo Pitti | 50 |
| 61 | Israel Museum | 144 |
| 69 | Derby Museum and Art Gallery | 193 |
| 70 | National Art Museum of Azerbaijan | 48 |
| 72 | Glyptothek | 21 |
| 74 | Musée Marmottan Monet | 147 |
| 77 | Academy of Fine Arts Vienna | 97 |
| 80 | National Museum of Women in the Arts | 31 |
| 81 | Ca' d'Oro | 36 |
| 89 | Moderna Museet | 37 |
| 90 | Czartoryski Museum | 62 |
| 100 | Royal Academy of Fine Arts of San Fernando | 165 |
| 101 | Musée Jacquemart-André | 44 |
| 103 | Galleria dell'Accademia | 50 |
| 106 | Ca' Rezzonico | 156 |
| 112 | Galleria Borghese | 154 |
| 114 | Capitoline Museums | 160 |
| 117 | Calouste Gulbenkian Museum | 111 |
| 118 | Stedelijk Museum Amsterdam | 159 |
| 119 | Musée Picasso | 26 |
| 122 | Apsley House | 194 |
| 123 | Denver Art Museum | 131 |
| 124 | Leopold Museum | 97 |
| 130 | Musée Rodin | 36 |
| 131 | Salar Jung Museum | 46 |
| 132 | The Nelson-Atkins Museum of Art | 165 |
| 133 | Rubenshuis | 137 |
| 136 | San Francisco Museum of Modern Art | 22 |
| 144 | National Gallery of Slovenia | 136 |
| 150 | Montreal Museum of Fine Arts | 183 |

## All 1,000 museums

*Internal use* is how many of the works have images that aren't openly licensed.

| Rank | Museum | City | Status | Groups | Works | Internal use | Complete? | Notes |
|---:|---|---|---|---|---:|---:|---|---|
| 1 | Louvre Museum | Paris | Live | Museum's own site | 2,999 | 2,999 | Capped | paintings and sculpture on display in Paris, stopped at 3,000; listed via Wikidata's Louvre IDs |
| 2 | Vatican Museums | Vatican City | Live | Wikimedia | 69 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 3 | Metropolitan Museum of Art | New York City | Live | Museum's own site | 1,483 |  | Partial | paintings on view only; 164 images failed to download |
| 4 | Russian Museum | Saint Petersburg | Live | Wikimedia | 795 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 5 | Tate Modern | London | Live | Museum's own site | 396 | 396 | Yes | every work on view with an image |
| 6 | National Gallery of Art | Washington, D.C. | Live | Museum's own site | 1,373 | 255 | Partial | paintings in the public galleries only |
| 7 | Hermitage Museum | Saint Petersburg | Live | Wikimedia | 2,879 |  | Capped | our Wikidata query stopped at its 3,000-row limit (our setting, not Wikidata's); paintings and sculptures with a free image only |
| 8 | Musée d'Orsay | Paris | Live | Wikimedia; Blocked | 1,905 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded; the Orsay's site is behind Cloudflare, so it's from Wikidata (STATUS.md) |
| 9 | Victoria and Albert Museum | London | Live | Museum's own site | 3,000 | 3,000 | Capped | works on display at South Kensington, stopped at 3,000 |
| 10 | Museo del Prado | Madrid | Live | Wikimedia; Blocked | 2,409 |  | Capped | our Wikidata query stopped at its 3,000-row limit (our setting, not Wikidata's); paintings and sculptures with a free image only; its own site blocks us, so it's from Wikidata (BLOCKED.md) |
| 11 | Centre Georges Pompidou | Paris | Not live | Not available |  |  |  | closed until 2030; Wikidata has only 3 works with an image (the minimum is 20) |
| 12 | National Gallery | London | Live | Wikimedia | 2,666 |  | Capped | our Wikidata query stopped at its 3,000-row limit (our setting, not Wikidata's); paintings and sculptures with a free image only |
| 13 | Tretyakov Gallery | Moscow | Live | Wikimedia | 1,008 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 14 | Uffizi Gallery | Florence | Live | Wikimedia | 768 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 15 | Museum of Modern Art | New York City | Live | Museum's own site | 1,273 | 1,273 | Yes | every work on view with an image |
| 16 | M+ | Hong Kong | Live | Museum's own site | 1,464 | 1,464 | Capped | visual art with an image, first 1,500 (cap lowered for download time) |
| 17 | Rijksmuseum | Amsterdam | Live | Museum's own site | 764 |  | Partial | paintings in the galleries only (scrape_rijks.py); other works on view left out |
| 18 | Tokyo National Museum | Tokyo | Live | Wikimedia | 71 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 19 | Art Gallery of New South Wales | Sydney | Live | Wikimedia | 275 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 20 | Shanghai Museum | Shanghai | Live | Wikimedia | 445 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 21 | National Gallery of Victoria | Melbourne | Live | Wikimedia | 295 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 22 | Museo Soumaya | Mexico City | Live | Wikimedia | 184 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 23 | National Gallery Singapore | Singapore | Not live | Needs key or token |  |  |  | search key embedded in the page |
| 24 | Scottish National Gallery | Edinburgh | Live | Wikimedia; Blocked | 111 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded; its own site blocks us, so it's from Wikidata (BLOCKED.md) |
| 25 | Kunsthistorisches Museum | Vienna | Live | Wikimedia | 2,651 |  | Capped | our Wikidata query stopped at its 3,000-row limit (our setting, not Wikidata's); paintings and sculptures with a free image only |
| 26 | National Palace Museum | Taipei | Live | Wikimedia | 793 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 27 | National Museum in Kraków | Kraków | Live | Wikimedia | 1,790 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 28 | Van Gogh Museum | Amsterdam | Live | Museum's own site | 608 |  | Yes | everything on view, plus every painting (scrape_vgm.py) |
| 29 | Hong Kong Museum of Art | Hong Kong | Live | Museum's own site | 115 | 115 | Partial | records found by material keyword (oil, sculpture, acrylic, bronze); watercolour and ink left out |
| 30 | National Museum of Modern and Contemporary Art, South Korea | Seoul | Live | Museum's own site | 1,422 | 1,422 | Capped | everything marked on display, plus up to 300 per type; about 1,400 for download time |
| 31 | National Portrait Gallery | London | Live | Wikimedia; Blocked | 2,447 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded; its own site blocks us, so it's from Wikidata (BLOCKED.md) |
| 32 | Pushkin Museum of Fine Arts | Moscow | Live | Wikimedia | 396 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 33 | Museo Nacional Centro de Arte Reina Sofía | Madrid | Live | Museum's own site | 806 | 806 | Yes | every work on view with an image |
| 34 | National Museum in Warsaw | Warsaw | Live | Wikimedia | 2,985 |  | Capped | our Wikidata query stopped at its 3,000-row limit (our setting, not Wikidata's); paintings and sculptures with a free image only |
| 35 | Belvedere | Vienna | Not live | Blocked |  |  |  | bot protection: bot check |
| 36 | Petit Palais | Paris | Live | Museum's own site | 294 | 62 | Capped | nothing marked on view: a sample of 300 paintings, sculpture and drawings |
| 37 | Louvre Abu Dhabi | Abu Dhabi | Not live | Blocked |  |  |  | bot protection: Cloudflare; its API needs a token embedded in the site's code |
| 38 | National Museum of Western Art | Tokyo | Live | Wikimedia | 197 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 39 | Art Institute of Chicago | Chicago | Live | Museum's own site | 752 | 244 | Partial | paintings on view only |
| 40 | Guggenheim Museum Bilbao | Bilbao | Live | Museum's own site | 42 | 42 | Yes | every work on view with an image |
| 41 | Musée du quai Branly | Paris | Live | Wikimedia | 88 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 42 | Tate Britain | London | Live | Museum's own site | 702 | 702 | Yes | every work on view with an image |
| 43 | Louis Vuitton Foundation | Paris | Not live | Blocked |  |  |  | bot protection: Akamai "Access Denied" |
| 44 | Musée de l'Orangerie | Paris | Live | Wikimedia; Blocked | 16 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded; its own site and the Orsay's are behind Cloudflare, so it's from Wikidata (STATUS.md) |
| 45 | São Paulo Museum of Art | São Paulo | Live | Wikimedia | 280 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 46 | Kelvingrove Art Gallery and Museum | Glasgow City | Live | Wikimedia | 304 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 47 | The Huntington Library, Art Museum, and Botanical Gardens | San Marino | Live | Wikimedia | 49 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 48 | Museu Picasso | Barcelona | Live | Museum's own site | 2,995 | 2,995 | Capped | every work with an image, stopped at 3,000 |
| 49 | Albertina | Vienna | Live | Wikimedia | 84 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 50 | National Gallery of Ireland | Dublin City | Live | Wikimedia | 1,845 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 51 | Tel Aviv Museum of Art | Tel Aviv | Live | Wikimedia | 79 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 52 | Museum of Fine Arts Boston | Boston | Live | Wikimedia | 2,504 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 53 | İstanbul Modern | Istanbul | Not live | Not available |  |  |  | no collection online: highlights only |
| 54 | Thyssen-Bornemisza Museum | Madrid | Live | Museum's own site | 731 | 731 | Yes | every work on view with an image |
| 55 | National Museum of Art, Architecture and Design | Oslo | Live | Wikimedia | 2,647 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 56 | Ashmolean Museum | Oxford | Live | Wikimedia | 1,153 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 57 | Hong Kong Palace Museum | Hong Kong | Not live | Not available |  |  |  | no collection online: collection still being digitised, not yet online |
| 58 | Palazzo Pitti | Florence | Live | Wikimedia | 50 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 59 | Whitney Museum of American Art | New York City | Live | Museum's own site | 80 | 80 | Yes | every work on view with an image |
| 60 | Los Angeles County Museum of Art | Los Angeles | Live | Wikimedia | 903 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 61 | Israel Museum | Jerusalem | Live | Wikimedia | 144 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 62 | Museum of Fine Arts, Houston | Houston | Live | Wikimedia | 681 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 63 | Museu Nacional d'Art de Catalunya | Barcelona | Live | Wikimedia | 883 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 64 | Frederik Meijer Gardens & Sculpture Park | Michigan | Not live | Blocked |  |  |  | bot protection (403 to our User-Agent, even for robots.txt) |
| 65 | The Broad | Los Angeles | Live | Museum's own site | 86 | 86 | Yes | every work on view with an image |
| 66 | Palace of Fine arts | Cuauhtémoc | Not live | Not available |  |  |  | no collection online: no permanent collection (murals only) |
| 67 | Museum of Contemporary Art Australia | New South Wales | Live | Museum's own site | 47 | 47 | Yes | every work on view with an image |
| 68 | Pinacoteca de São Paulo | São Paulo | Live | Wikimedia | 295 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 69 | Derby Museum and Art Gallery | Derby | Live | Wikimedia | 193 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 70 | National Art Museum of Azerbaijan | Baku | Live | Wikimedia | 48 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 71 | Gemäldegalerie Berlin | Berlin | Live | Museum's own site | 1,431 |  | Yes | every work with a photo in its online collection (no display status) |
| 72 | Glyptothek | Munich | Live | Wikimedia | 21 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 73 | Nationalmuseum | Stockholm | Live | Wikimedia | 2,887 |  | Capped | our Wikidata query stopped at its 3,000-row limit (our setting, not Wikidata's); paintings and sculptures with a free image only |
| 74 | Musée Marmottan Monet | Paris | Live | Wikimedia | 147 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 75 | Pergamon Museum | Berlin | Not live | Not available |  |  |  | closed |
| 76 | Munch Museum | Oslo | Live | Wikimedia | 1,072 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 77 | Academy of Fine Arts Vienna | Vienna | Live | Wikimedia | 97 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 78 | Museum of Fine Arts, Budapest | Budapest | Live | Wikimedia | 757 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 79 | Solomon R. Guggenheim Museum | New York City | Live | Museum's own site | 92 | 92 | Yes | every work on view with an image |
| 80 | National Museum of Women in the Arts | Washington, D.C. | Live | Wikimedia | 31 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 81 | Ca' d'Oro | Venice | Live | Wikimedia | 36 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 82 | Hamburger Kunsthalle | Hamburg | Live | Wikimedia | 433 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 83 | J. Paul Getty Museum | Los Angeles | Live | Wikimedia | 492 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 84 | Royal Academy of Arts | London | Live | Wikimedia | 403 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 85 | Städel Museum | Frankfurt | Live | Wikimedia | 1,077 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 86 | Royal Museums of Fine Arts of Belgium | Brussels | Live | Wikimedia | 919 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 87 | Azerbaijan Carpet Museum | Baku | Live | Museum's own site | 617 | 617 | Yes | every work with a photo in its online collection (no display status) |
| 88 | Altes Museum | Berlin | Live | Museum's own site | 2,997 | 2,997 | Capped | SMB collection objects with images, stopped at 3,000 |
| 89 | Moderna Museet | Stockholm | Live | Wikimedia | 37 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 90 | Czartoryski Museum | Kraków | Live | Wikimedia | 62 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 91 | Frida Kahlo Museum | Mexico City | Not live | Not available |  |  |  | no collection online: only Google Arts & Culture |
| 92 | Kumu | Tallinn | Not live | Blocked |  |  |  | robots.txt says no: digikogu.ekm.ee disallows /static (every image); MuIS disallows /*/*; Wikidata has only 4 works with an image (the minimum is 20) |
| 93 | Bildmuseet | Umeå | Not live | Not available |  |  |  | no collection online: nothing found / highlights only / no permanent collection |
| 94 | Detroit Institute of Arts | Detroit | Live | Wikimedia | 2,211 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 95 | Hungarian National Gallery | Budapest | Live | Wikimedia | 571 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 96 | Isabella Stewart Gardner Museum | Boston | Live | Wikimedia | 338 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 97 | Turkish and Islamic Arts Museum | Fatih | Not live | Not available |  |  |  | no collection online: nothing found (only manuscripts catalogue planned on yek.gov.tr) |
| 98 | Groeningemuseum | Bruges | Live | Wikimedia | 714 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 99 | Wallace Collection | London | Live | Wikimedia | 654 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 100 | Royal Academy of Fine Arts of San Fernando | Madrid | Live | Wikimedia | 165 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 101 | Musée Jacquemart-André | Paris | Live | Wikimedia | 44 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 102 | Tehran Museum of Contemporary Art | Tehran | Live | Museum's own site | 462 | 462 | Yes | every work with a photo in its online collection (no display status) |
| 103 | Galleria dell'Accademia | Florence | Live | Wikimedia | 50 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 104 | Neue Nationalgalerie | Berlin | Live | Museum's own site | 2,250 | 1,703 | Yes | every work with a photo in its online collection (no display status) |
| 105 | Kunstmuseum Basel | Basel | Live | Wikimedia | 453 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 106 | Ca' Rezzonico | Venice | Live | Wikimedia | 156 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 107 | Museum of Islamic Art | Doha | Live | Museum's own site | 438 | 438 | Yes | every work on view with an image |
| 108 | Kiasma | Helsinki | Not live | Not available; Licensing |  |  |  | nothing to download: the Finnish National Gallery's open data has no images of its works; its works are in copyright, so the open data has no images (agent 1's notes) |
| 109 | MAK – Museum of Applied Arts | Vienna | Not live | Blocked |  |  |  | bot protection (Other firewalls and checks): Sucuri firewall; Wikidata has only 6 works with an image (the minimum is 20) |
| 110 | The Morgan Library & Museum | New York City | Not live | Blocked |  |  |  | bot protection: Cloudflare |
| 111 | Mauritshuis | The Hague | Live | Wikimedia | 855 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 112 | Galleria Borghese | Rome | Live | Wikimedia | 154 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 113 | Brooklyn Museum | New York City | Live | Wikimedia; Needs key or token | 900 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded; its API needs a key you'd register for; that would add works (BLOCKED.md) |
| 114 | Capitoline Museums | Rome | Live | Wikimedia | 160 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 115 | National Gallery Prague | Prague | Live | Wikimedia | 1,317 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 116 | Chester Beatty Library | Dublin | Live | Museum's own site | 3,000 | 3,000 | Capped | an even spread of 3,000 of its 4,597 online records |
| 117 | Calouste Gulbenkian Museum | Lisbon | Live | Wikimedia | 111 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 118 | Stedelijk Museum Amsterdam | Amsterdam | Live | Wikimedia | 159 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 119 | Musée Picasso | Paris | Live | Wikimedia | 26 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 120 | Dalí Theatre and Museum | Figueres | Live | Museum's own site | 1,241 | 1,241 | Yes | every work with a photo in its online collection (no display status) |
| 121 | Museum of Fine Arts Ghent (MSK) | Ghent | Live | Wikimedia | 1,289 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 122 | Apsley House | London | Live | Wikimedia | 194 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 123 | Denver Art Museum | Denver | Live | Wikimedia | 131 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 124 | Leopold Museum | Vienna | Live | Wikimedia | 97 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 125 | Baku Museum of Modern Art | Baku | Not live | Not available |  |  |  | no collection online: nothing found |
| 126 | Design Museum Holon | Holon | Not live | Not available |  |  |  | no collection online: nothing found (exhibition-led museum) |
| 127 | Palazzo Grassi | Venice | Not live | Not available |  |  |  | nothing to download: Pinault Collection publishes exhibition pages only |
| 128 | Art Museum of Estonia | Tallinn | Not live | Blocked |  |  |  | robots.txt says no: same; Wikidata has only 6 works with an image (the minimum is 20) |
| 129 | Tartu Art Museum | Tartu | Not live | Blocked |  |  |  | robots.txt says no: MuIS only |
| 130 | Musée Rodin | Paris | Live | Wikimedia | 36 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 131 | Salar Jung Museum | Hyderabad | Live | Wikimedia | 46 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 132 | The Nelson-Atkins Museum of Art | Kansas City | Live | Wikimedia | 165 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 133 | Rubenshuis | Antwerp | Live | Wikimedia | 137 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 134 | Odesa Fine Arts Museum | Odesa | Not live | Not available |  |  |  | no collection online: nothing found |
| 135 | Gemäldegalerie Alte Meister | Dresden | Not live | Blocked |  |  |  | bot protection (Other firewalls and checks): Dresden SKD; Wikidata has only 9 works with an image (the minimum is 20) |
| 136 | San Francisco Museum of Modern Art | San Francisco | Live | Wikimedia | 22 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 137 | Gallerie dell'Accademia | Venice | Live | Wikimedia | 357 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 138 | Minneapolis Institute of Art | Minneapolis | Live | Wikimedia | 1,357 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 139 | National Museum of Fine Arts, Argentina | Buenos Aires | Live | Wikimedia | 737 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 140 | Dulwich Picture Gallery | Dulwich | Live | Wikimedia | 648 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 141 | Walters Art Museum | Baltimore | Live | Wikimedia | 580 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 142 | Gothenburg Museum of Art | Gothenburg | Live | Wikimedia | 450 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 143 | Herzog Anton Ulrich Museum | Brunswick | Live | Wikimedia | 221 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 144 | National Gallery of Slovenia | Ljubljana | Live | Wikimedia | 136 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 145 | The Cloisters | New York City | Live | Museum's own site | 2,297 |  | Yes | every work on view with an image (35 images failed) |
| 146 | Irish Museum of Modern Art | Dublin | Live | Museum's own site | 102 | 102 | Yes | every work on view with an image |
| 147 | Art Museum of Georgia | Tbilisi | Not live | Not available |  |  |  | no collection online: nothing found |
| 148 | Philadelphia Museum of Art | Philadelphia | Live | Wikimedia | 1,072 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 149 | Pinacoteca di Brera | Milan | Live | Wikimedia | 214 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 150 | Montreal Museum of Fine Arts | Montreal | Live | Wikimedia | 183 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 151 | Slovak National Gallery | Bratislava | Live | Wikimedia | 2,441 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 152 | Baltimore Museum of Art | Baltimore | Live | Wikimedia | 117 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 153 | Sorolla Museum | Madrid | Live | Wikimedia | 55 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 154 | Niterói Contemporary Art Museum | Niterói | Not live | Not available |  |  |  | no collection online: nothing found |
| 155 | Museo dell'Opera del Duomo | Florence | Live | Wikimedia | 46 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 156 | Scrovegni Chapel | Padua | Not live | Not available |  |  |  | no collection online: Fresco cycle, no catalogue |
| 157 | MACBA Barcelona Museum of Contemporary Art | Barcelona | Not live | Held or deferred |  |  |  | held for your call: collection search only answers after JavaScript sets a cookie; Wikidata has only 5 works with an image (the minimum is 20) |
| 158 | Ny Carlsberg Glyptotek | Copenhagen | Live | Wikimedia | 116 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 159 | Musée d'art moderne de Paris | Paris | Live | Museum's own site | 299 | 297 | Capped | nothing marked on view: a sample of 300 paintings, sculpture and drawings |
| 160 | Bode Museum | Berlin | Live | Museum's own site | 2,145 | 1,380 | Yes | every work with a photo in its online collection (no display status) |
| 161 | Alte Nationalgalerie | Berlin | Live | Museum's own site | 1,970 | 151 | Yes | every work with a photo in its online collection (no display status) |
| 162 | Alte Pinakothek | Munich | Live | Museum's own site | 716 | 716 | Yes | every work on view with an image |
| 163 | Yale University Art Gallery | New Haven | Live | Wikimedia | 1,791 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 164 | Berlinische Galerie | Berlin | Live | Wikimedia | 246 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 165 | Pennsylvania Academy of the Fine Arts | Philadelphia | Live | Wikimedia | 124 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 166 | Norton Simon Museum | Pasadena | Live | Wikimedia | 248 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 167 | National Museum in Wrocław | Wrocław | Live | Wikimedia | 198 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 168 | Kunstmuseum Bern | Bern | Live | Wikimedia | 106 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 169 | Kimbell Art Museum | Fort Worth | Live | Wikimedia | 112 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 170 | National Museum of Art of Romania | Bucharest | Live | Wikimedia | 123 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 171 | Bilbao Fine Arts Museum | Bilbao | Live | Wikimedia | 112 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 172 | Chilean National Museum of Fine Arts | Santiago | Live | Wikimedia | 38 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 173 | National Art Gallery of Bulgaria | Sofia | Not live | Not available |  |  |  | no collection online: highlights only |
| 174 | Museum of Bad Art | Boston | Not live | Not available |  |  |  | nothing to download: works shown only in title-less sliders |
| 175 | Museum of Contemporary Art, Los Angeles | Los Angeles | Live | Museum's own site | 104 | 104 | Yes | every work on view with an image |
| 176 | Museum of Cycladic Art | Athens | Live | Museum's own site | 773 | 773 | Yes | every work with an image in that source |
| 177 | Kunstmuseum Liechtenstein | Vaduz | Not live | Held or deferred |  |  |  | held for your call: zetcom: the image server answers 403 to direct requests (hotlink protection); Wikidata has only 4 works with an image (the minimum is 20) |
| 178 | Moomin Museum | Tampere | Not live | Not available |  |  |  | no collection online: nothing found |
| 179 | Museum of Modern Art of Republika Srpska | Banja Luka | Not live | Not available |  |  |  | no collection online: nothing found |
| 180 | Museum of Far Eastern Antiquities | Stockholm | Not live | Site down |  |  |  | site down or not answering: resets the connection. Retry |
| 181 | Kunsthaus Graz | Graz | Not live | Not available |  |  |  | no collection online: no permanent collection |
| 182 | Islamic Arts Museum Malaysia | Kuala Lumpur | Not live | Not available |  |  |  | no collection online: nothing found (library OPAC only) |
| 183 | Birmingham Museum and Art Gallery | Birmingham | Not live | Blocked |  |  |  | robots.txt says no: its image system disallows everything; Wikidata has only 18 works with an image (the minimum is 20) |
| 184 | Cleveland Museum of Art | Cleveland | Live | Museum's own site | 428 |  | Partial | paintings on view only |
| 185 | Ateneum | Helsinki | Live | Museum's own site; Licensing | 284 |  | Partial | works on view, but 388 of them have no image in the open data (in copyright); 388 works on view have no image in the open data (in copyright) |
| 186 | Fundació Joan Miró | Barcelona | Not live | Blocked |  |  |  | bot protection (Cloudflare challenge); Wikidata has only 5 works with an image (the minimum is 20) |
| 187 | National Gallery of Australia | Canberra | Live | Wikimedia | 97 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 188 | Statens Museum for Kunst | Copenhagen | Live | Museum's own site | 911 | 508 | Yes | every work on view with an image |
| 189 | Manchester Art Gallery | Manchester | Live | Wikimedia | 1,062 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 190 | Buffalo AKG Art Museum | Buffalo | Live | Wikimedia | 210 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 191 | Kunsthalle Bremen | Berlin | Live | Wikimedia | 160 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 192 | Lady Lever Art Gallery | Wirral | Live | Wikimedia | 245 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 193 | Brücke Museum | Berlin | Live | Wikimedia | 34 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 194 | New Museum | New York City | Not live | Not available |  |  |  | no collection online: nothing found / highlights only / no permanent collection |
| 195 | Museum of Contemporary Art, Belgrade | New Belgrade | Not live | Not available |  |  |  | no collection online: highlights only |
| 196 | Parthenon | Nashville | Not live | Not available |  |  |  | no collection online: nothing found (small Cowan collection, ~63 paintings) |
| 197 | Racławice Panorama | Wrocław | Not live | Not available |  |  |  | no collection online: Single panorama painting |
| 198 | National Art Museum of China | Beijing | Not live | Site down |  |  |  | site down or not answering: namoc.org doesn't resolve from here; Wikidata has only 1 work with an image (the minimum is 20) |
| 199 | Millesgården | Stockholm (Lidingö) | Not live | Not available |  |  |  | no collection online: nothing found |
| 200 | Lviv National Museum | Lviv | Not live | Not available |  |  |  | nothing to download: only 15 objects on museum-digital, none usable; Wikidata has only 4 works with an image (the minimum is 20) |
| 201 | Nara National Museum | Nara | Not live | Needs key or token |  |  |  | needs a key or token: ColBase; Wikidata has only 5 works with an image (the minimum is 20) |
| 202 | Hirshhorn Museum and Sculpture Garden | Washington, D.C. | Live | Wikimedia | 51 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 203 | Guimet Museum | Paris | Live | Wikimedia | 64 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 204 | Fitzwilliam Museum | Cambridge | Live | Wikimedia | 1,249 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 205 | Cappella Sansevero | Naples | Not live | Not available |  |  |  | no collection online: nothing found (single chapel) |
| 206 | Kröller-Müller Museum | Otterlo | Live | Wikimedia | 409 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 207 | Museo di Capodimonte | Naples | Live | Wikimedia | 256 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 208 | Bargello National Museum | Florence | Live | Wikimedia | 20 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 209 | Museum Folkwang | Essen | Live | Wikimedia | 89 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 210 | Kunstmuseum Den Haag | The Hague | Live | Wikimedia | 354 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 211 | Museum of Fine Arts of Lyon | Lyon | Live | Wikimedia | 357 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 212 | The Phillips Collection | Washington, D.C. | Live | Wikimedia | 288 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 213 | Barnes Foundation | Merion Station | Live | Wikimedia | 509 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 214 | Lenbachhaus | Munich | Live | Wikimedia | 428 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 215 | Galleria Sabauda | Turin | Live | Wikimedia | 79 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 216 | National Gallery of Athens | Athens | Live | Wikimedia | 113 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 217 | Punta della Dogana | Venice | Not live | Not available |  |  |  | nothing to download: Pinault Collection publishes exhibition pages only |
| 218 | Neue Pinakothek | Munich | Not live | Not available |  |  |  | closed |
| 219 | Louisiana Museum of Modern Art | Humlebæk | Not live | Not available |  |  |  | nothing to download: Kunstindeks Danmark has no images; Wikidata has only 1 work with an image (the minimum is 20) |
| 220 | The Frick Collection | New York City | Live | Wikimedia; Blocked | 145 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded; robots.txt forbids image downloads, so it's from Wikidata (STATUS.md) |
| 221 | Smithsonian American Art Museum | Washington, D.C. | Live | Wikimedia | 2,675 |  | Capped | our Wikidata query stopped at its 3,000-row limit (our setting, not Wikidata's); paintings and sculptures with a free image only |
| 222 | Kunsthaus Zürich | Zurich | Live | Wikimedia | 1,098 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 223 | Art Gallery of Ontario | Toronto | Live | Wikimedia | 96 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 224 | National Gallery of Canada | Ottawa | Live | Wikimedia | 319 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 225 | Museum Boijmans Van Beuningen | Rotterdam | Live | Wikimedia | 1,512 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 226 | Art Gallery of South Australia | Adelaide | Live | Wikimedia | 215 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 227 | Germanisches Nationalmuseum | Nuremberg | Live | Wikimedia | 717 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 228 | Multimedia Art Museum, Moscow | Moscow | Not live | Site down |  |  |  | site down or not answering: goskatalog.ru and opendata.mkrf.ru time out |
| 229 | M. H. de Young Memorial Museum | San Francisco | Live | Wikimedia | 20 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 230 | Kyoto National Museum | Kyoto | Not live | Needs key or token |  |  |  | needs a key or token: ColBase API key embedded in its code; Wikidata has only 13 works with an image (the minimum is 20) |
| 231 | Louvre-Lens | Lens | Live | Museum's own site | 66 | 66 | Yes | paintings and sculpture on display (listed via Wikidata's Louvre IDs) |
| 232 | National Gallery of Modern Art | New Delhi | Live | Wikimedia | 27 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 233 | Carnegie Museum of Art | Pittsburgh | Live | Wikimedia | 145 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 234 | Museum der bildenden Künste | Leipzig | Live | Wikimedia | 213 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 235 | National Museum in Poznań | Poznań | Live | Wikimedia | 200 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 236 | Museo Nacional de Arte | Cuauhtémoc | Live | Wikimedia | 167 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 237 | Sursock Museum | Beirut | Not live | Not available |  |  |  | no collection online: highlights only |
| 238 | Berggruen Museum | Berlin | Not live | Not available |  |  |  | nothing to download: SMB's Nationalgalerie records don't say which site a work belongs to |
| 239 | Neue Galerie | New York City | Live | Wikimedia | 16 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 240 | Walker Art Center | Minneapolis | Not live | Site down |  |  |  | site down or not answering: every page redirects to itself; Wikidata has only 5 works with an image (the minimum is 20) |
| 241 | Singapore Art Museum | Bras Basah | Not live | Needs key or token |  |  |  | needs a key or token: Roots.sg API key and CSRF token from the page script |
| 242 | Sakıp Sabancı Museum | Istanbul | Live | Museum's own site | 1,352 | 1,352 | Yes | every work with a photo in its online collection (no display status) |
| 243 | Ankara Painting and Sculpture Museum | Altındağ | Not live | Not available |  |  |  | no collection online: nothing found |
| 244 | Mumok | Vienna | Not live | Blocked |  |  |  | bot protection (Other firewalls and checks): Sucuri firewall; Wikidata has only 2 works with an image (the minimum is 20) |
| 245 | Mikkel Museum | Tallinn | Not live | Blocked |  |  |  | robots.txt says no: same |
| 246 | Carpet Museum of Iran | Tehran | Not live | Not available |  |  |  | no collection online: nothing found |
| 247 | Indianapolis Museum of Art | Indianapolis | Live | Wikimedia | 852 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 248 | National Portrait Gallery | Washington, D.C. | Live | Wikimedia | 526 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 249 | Château de Montsoreau-Museum of Contemporary Art | Montsoreau | Not live | Not available |  |  |  | no collection online: nothing found |
| 250 | Peggy Guggenheim Collection | Venice | Live | Museum's own site | 200 | 200 | Yes | every work on view with an image |
| 251 | National Museum of African Art | Washington, D.C. | Live | Museum's own site; Licensing | 18 |  | Partial | works on view in Smithsonian Open Access, which holds only CC0 records; Smithsonian Open Access holds only CC0 records |
| 252 | National Museum Cardiff | Cardiff | Live | Wikimedia | 626 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 253 | Musée de Cluny | Paris | Live | Wikimedia | 23 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 254 | Dallas Museum of Art | Dallas | Live | Wikimedia | 417 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 255 | Freer Gallery of Art | Washington, D.C. | Live | Wikimedia | 153 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 256 | Museo Picasso Málaga | Málaga | Not live | Blocked |  |  |  | robots.txt turns away AI crawlers: everyone else allowed |
| 257 | Getty Villa | Los Angeles | Live | Museum's own site | 1,069 |  | Yes | every work on view with an image |
| 258 | MAXXI | Rome | Not live | Not available |  |  |  | no collection online: highlights only (Google Arts & Culture) |
| 259 | Garage Center for Contemporary Culture | Moscow | Live | Museum's own site | 432 | 432 | Yes | every work with a photo in its online collection (no display status) |
| 260 | The National Museum of Modern Art | Tokyo | Live | Wikimedia | 40 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 261 | Musée Fabre | Montpellier | Live | Wikimedia | 552 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 262 | Harvard Art Museums | Cambridge | Live | Wikimedia | 1,910 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 263 | Auckland Art Gallery | Auckland | Live | Wikimedia | 479 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 264 | National Gallery of Kosovo | Pristina | Not live | Not available |  |  |  | no collection online: nothing found |
| 265 | Staatsgalerie Stuttgart | Stuttgart | Live | Wikimedia | 235 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 266 | Wadsworth Atheneum Museum of Art | Hartford | Live | Wikimedia | 148 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 267 | Museum Mayer van den Bergh | Antwerp | Live | Wikimedia | 216 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 268 | Foundation E.G. Bührle Collection | Zurich | Live | Wikimedia | 157 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 269 | Artizon Museum | Tokyo | Live | Wikimedia | 90 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 270 | Honolulu Museum of Art | Honolulu | Live | Wikimedia | 107 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 271 | Listasavn Føroya | Tórshavn | Not live | Blocked |  |  |  | robots.txt says no: /upload/, where every image is, is disallowed |
| 272 | National Museum of Decorative Arts | Buenos Aires | Not live | Not available |  |  |  | no collection online: only Google Arts & Culture |
| 273 | Miho Museum | Kōka-shi | Not live | Not available |  |  |  | no collection online: nothing found |
| 274 | Mimara Museum | Zagreb | Not live | Not available |  |  |  | no collection online: nothing found |
| 275 | 21st Century Museum of Contemporary Art | Kanazawa | Live | Museum's own site | 884 | 884 | Capped | 1,500 of its 3,916 records read (cap for the slow server); 884 had a usable image |
| 276 | State Art Museum of Uzbekistan | Tashkent | Not live | Not available |  |  |  | no collection online: nothing found |
| 277 | American Folk Art Museum | New York City | Not live | Blocked |  |  |  | bot protection: 403 to our User-Agent; 30 s crawl delay |
| 278 | Albrecht Dürer's House | Nuremberg | Not live | Not available |  |  |  | no collection online: nothing found (house museum) |
| 279 | International Center of Photography | New York City | Live | Museum's own site | 2,969 | 2,969 | Capped | 3,000 sampled from the 54,808 objects in its sitemap |
| 280 | Albertinum | Dresden | Not live | Blocked |  |  |  | bot protection (Other firewalls and checks): Dresden SKD: proof-of-work page, and robots.txt turns away Anthropic's crawlers; Wikidata has only 1 work with an image (the minimum is 20) |
| 281 | Dalí Paris | Paris | Not live | Not available |  |  |  | no collection online: highlights only |
| 282 | Triennale di Milano | Milan | Live | Shared catalogue | 358 | 358 | Yes | every work with a photo in its online collection (no display status) |
| 283 | Seattle Art Museum | Seattle | Live | Wikimedia | 42 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 284 | Musée des Arts Décoratifs | Paris | Live | Wikimedia | 71 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 285 | Milwaukee Art Museum | Milwaukee | Live | Wikimedia | 113 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 286 | Museo Correr | Venice | Live | Wikimedia | 75 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 287 | Medici Chapels | Florence | Not live | Blocked |  |  |  | bot protection (Other firewalls and checks): catalogo.cultura.gov.it: proof-of-work page (Anubis); Wikidata has only 6 works with an image (the minimum is 20) |
| 288 | Toledo Museum of Art | Toledo | Live | Wikimedia | 310 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 289 | Galleria Nazionale d'Arte Moderna e Contemporanea di Roma | Rome | Live | Wikimedia | 96 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 290 | Walker Art Gallery | Liverpool | Live | Wikimedia | 1,512 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 291 | Latvian National Museum of Art | Riga | Live | Wikimedia | 47 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 292 | Rembrandt House Museum | Amsterdam | Live | Wikimedia | 24 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 293 | Galleria Nazionale d'Arte Antica | Rome | Live | Wikimedia | 143 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 294 | Museo dell'Opera Metropolitana del Duomo | Siena | Not live | Not available |  |  |  | no collection online: nothing found |
| 295 | Belarusian National Arts Museum | Minsk | Live | Wikimedia | 148 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 296 | Museum Ludwig | Cologne | Live | Wikimedia | 135 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 297 | Princeton Art Museum | Princeton | Live | Wikimedia | 850 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 298 | Staatliche Kunsthalle Karlsruhe | Karlsruhe | Live | Wikimedia | 1,276 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 299 | Courtauld Gallery | London | Live | Wikimedia | 378 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 300 | High Museum of Art | Atlanta | Live | Wikimedia | 154 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 301 | North Carolina Museum of Art | Raleigh | Live | Wikimedia | 115 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 302 | Salvador Dalí Museum | St. Petersburg | Not live | Site down |  |  |  | site down or not answering: collection archive times out |
| 303 | Ohara Museum of Art | Kurashiki | Live | Wikimedia | 48 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 304 | Hakone Open-Air Museum | Hakone | Not live | Not available |  |  |  | nothing to download: SHŪZŌ has none of its works with an image; Wikidata has only 1 work with an image (the minimum is 20) |
| 305 | Queens Museum | New York City | Not live | Not available |  |  |  | no collection online: nothing found (only World's Fair highlight records via MCNY project) |
| 306 | Rodin Museum | Philadelphia | Not live | Blocked |  |  |  | robots.txt turns away AI crawlers: the object pages are fine, but every image is on iiif.micr.io, which turns away AI crawlers |
| 307 | Museum of Latin American Art of Buenos Aires | Buenos Aires | Live | Museum's own site | 195 | 195 | Yes | every work on view with an image |
| 308 | Museum of Islamic Art | Berlin | Not live | Not available |  |  |  | closed |
| 309 | Mudam | Luxembourg | Live | Museum's own site | 945 | 945 | Yes | every work with a photo in its online collection (no display status) |
| 310 | National Art Gallery of Albania | Tirana | Not live | Not available |  |  |  | no collection online: nothing found |
| 311 | The Museum for Islamic Art | Jerusalem | Not live | Not available |  |  |  | no collection online: nothing found |
| 312 | Museum of Contemporary Art Skopje | Skopje | Not live | Not available |  |  |  | no collection online: nothing found |
| 313 | Croatian Museum of Contemporary Art | Zagreb | Not live | Not available |  |  |  | no collection online: nothing found |
| 314 | The Aga Khan Museum | Toronto | Live | Museum's own site | 717 | 717 | Yes | every work with a photo in its online collection (no display status) |
| 315 | Galerie Neue Meister | Dresden | Not live | Blocked |  |  |  | bot protection (Other firewalls and checks): Dresden SKD; Wikidata has only 7 works with an image (the minimum is 20) |
| 316 | Poltava Art Museum | Poltava | Not live | Not available |  |  |  | no collection online: nothing found |
| 317 | Oscar Niemeyer Museum | Curitiba | Not live | Held or deferred |  |  |  | deferred: doable but fiddly: Memória Paraná's catalogue is a JavaScript app; Wikidata has only 5 works with an image (the minimum is 20) |
| 318 | Prince Eugens Waldemarsudde | Stockholm | Live | Museum's own site | 197 | 197 | Yes | every work on view with an image |
| 319 | Bashkir State Art Museum (Nesterov Museum) | Ufa | Not live | Site down |  |  |  | site down or not answering: Goskatalog; Wikidata has only 9 works with an image (the minimum is 20) |
| 320 | Marrakech Museum | Marrakech | Not live | Not available |  |  |  | no collection online: nothing found |
| 321 | Asian Civilisations Museum | Singapore | Not live | Needs key or token |  |  |  | needs a key or token: Roots.sg |
| 322 | Tate Liverpool | Liverpool | Not live | Not available |  |  |  | closed |
| 323 | Virginia Museum of Fine Arts | Richmond | Live | Wikimedia | 171 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 324 | Pinakothek der Moderne | Munich | Live | Museum's own site | 13 | 13 | Partial | works on display, but the museum withholds most images |
| 325 | Palazzo Ducale Mantua | Mantua | Live | Wikimedia | 23 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 326 | Nantes Museum of Arts | Nantes | Live | Wikimedia | 214 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 327 | Condé Museum | Chantilly | Live | Wikimedia | 691 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 328 | Cincinnati Art Museum | Cincinnati | Live | Wikimedia | 342 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 329 | Hamburger Bahnhof | Berlin | Live | Museum's own site | 14 | 12 | Yes | the SMB records tagged Hamburger Bahnhof (only 14) |
| 330 | Centre Pompidou-Metz | Metz | Not live | Not available |  |  |  | no collection online: No permanent collection (shows loans from Centre Pompidou) |
| 331 | National Gallery of Armenia | Yerevan | Live | Wikimedia | 234 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 332 | Royal Museum of Fine Arts Antwerp | Antwerp | Live | Wikimedia | 2,135 |  | Capped | our Wikidata query stopped at its 3,000-row limit (our setting, not Wikidata's); paintings and sculptures with a free image only |
| 333 | Scottish National Gallery of Modern Art | Edinburgh | Not live | Blocked |  |  |  | bot protection (Cloudflare challenge); Wikidata has only 9 works with an image (the minimum is 20) |
| 334 | Museum Barberini | Potsdam | Live | Wikimedia | 75 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 335 | Gallery of Modern Art | Glasgow City | Not live | Held or deferred |  |  |  | held for your call: Glasgow Museums' site needs JavaScript-set session cookies; Art UK is behind Cloudflare |
| 336 | Scottish National Portrait Gallery | Edinburgh | Live | Wikimedia; Blocked | 24 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded; its own site blocks us, so it's from Wikidata (BLOCKED.md) |
| 337 | Centraal Museum | Utrecht | Live | Wikimedia | 1,018 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 338 | John and Mable Ringling Museum of Art | Sarasota | Live | Wikimedia | 70 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 339 | Clark Art Institute | Massachusetts | Live | Wikimedia | 473 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 340 | Liechtenstein Museum | Vienna | Live | Wikimedia | 186 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 341 | Museu de Belles Arts de València | Valencia | Live | Wikimedia | 165 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 342 | Lázaro Galdiano Museum | Madrid | Live | Wikimedia | 119 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 343 | Kunsthalle Mannheim | Mannheim | Live | Wikimedia | 50 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 344 | Museum Ordrupgaard | Copenhagen (Gentofte) | Live | Wikimedia | 78 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 345 | Hammer Museum | Los Angeles | Live | Wikimedia | 47 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 346 | Fondation Cartier pour l'art contemporain | Paris | Not live | Not available |  |  |  | no collection online: artist pages only |
| 347 | Sinebrychoff Art Museum | Helsinki | Live | Museum's own site; Licensing | 610 |  | Partial | works on view, but 45 of them have no image in the open data (in copyright); 45 works on view have no image in the open data (in copyright) |
| 348 | Museum of Modern Art in Warsaw | Warsaw | Not live | Blocked |  |  |  | robots.txt says no: every image is on an API host that disallows everything; Wikidata has only 1 work with an image (the minimum is 20) |
| 349 | PinchukArtCentre | Kyiv | Not live | Not available |  |  |  | no collection online: nothing found (exhibition-led, no public collection catalogue) |
| 350 | Museum of African Art | Belgrade | Not live | Not available |  |  |  | no collection online: nothing found |
| 351 | Tikotin Museum of Japanese Art | Haifa | Not live | Site down |  |  |  | site down or not answering: Keysoft portal times out |
| 352 | Reykjavik Art Museum | Reykjavík | Live | Museum's own site | 3,000 | 3,000 | Capped | 3,000 of the 8,515 works in its collection |
| 353 | Vietnam National Museum of Fine Arts | Hanoi | Not live | Not available |  |  |  | no collection online: nothing found (virtual tours / online exhibitions only) |
| 354 | Ariana Museum | Geneva | Not live | Held or deferred |  |  |  | held for your call: JavaScript and cookie redirect wall; the old Geneva database answers 503 |
| 355 | Asian Art Museum of San Francisco | San Francisco | Not live | Blocked |  |  |  | bot protection (403 to our User-Agent, even for robots.txt): eMuseum; robots.txt also asks for a 30 s crawl delay; Wikidata has only 5 works with an image (the minimum is 20) |
| 356 | Ivano-Frankivsk Regional Art Museum | Ivano-Frankivsk | Not live | Not available |  |  |  | no collection online: nothing found |
| 357 | National Gallery of Iceland | Reykjavík | Not live | Held or deferred |  |  |  | deferred: doable but fiddly: the work list loads only through the site's own zetcom proxy; Wikidata has only 1 work with an image (the minimum is 20) |
| 358 | Portland Art Museum | Portland | Live | Wikimedia | 58 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 359 | Benaki Museum | Athens | Live | Wikimedia | 49 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 360 | Beyeler Foundation | Riehen | Live | Wikimedia | 47 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 361 | Accademia Carrara | Bergamo | Live | Wikimedia | 101 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 362 | ARoS Aarhus Kunstmuseum | Aarhus | Live | Wikimedia | 51 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 363 | Wallraf–Richartz Museum | Cologne | Live | Wikimedia | 709 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 364 | Groninger Museum | Groningen | Live | Wikimedia | 939 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 365 | Museum of Contemporary Art, Chicago | Chicago | Live | Museum's own site | 24 | 24 | Yes | 24 of 29 works on view; the other 5 have no photo |
| 366 | Kenwood House | London | Live | Wikimedia | 235 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 367 | Galleria Doria Pamphilj | Rome | Live | Wikimedia | 45 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 368 | Saint Louis Art Museum | St. Louis | Live | Wikimedia | 463 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 369 | Renwick Gallery | Washington, D.C. | Live | Museum's own site; Licensing | 66 |  | Partial | Smithsonian Open Access (CC0 records only); none marked on view; Smithsonian Open Access holds only CC0 records |
| 370 | Frans Hals Museum | Haarlem | Live | Wikimedia | 359 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 371 | Palais des Beaux-Arts de Lille | Lille | Live | Wikimedia | 627 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 372 | Worcester Art Museum | Worcester | Live | Wikimedia | 232 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 373 | Crystal Bridges Museum of American Art | Bentonville | Live | Wikimedia | 201 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 374 | San Diego Museum of Art | San Diego | Live | Wikimedia | 381 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 375 | Van Abbemuseum | Eindhoven | Live | Wikimedia | 21 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 376 | Art Museum Riga Bourse | Riga | Not live | Not available |  |  |  | no collection online: Only Google Arts & Culture found |
| 377 | Malmö Art Museum | Malmö | Live | Wikimedia | 53 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 378 | Delaware Art Museum | Delaware | Live | Wikimedia | 35 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 379 | Norman Rockwell Museum | Stockbridge | Live | Wikimedia | 22 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 380 | Khanenko Museum | Kyiv | Not live | Not available |  |  |  | no collection online: nothing found |
| 381 | Kupferstichkabinett Berlin | Berlin | Not live | Not available |  |  |  | nothing to download: works on paper, shown only in short rotating shows |
| 382 | Fine Arts Museum Kharkiv | Kharkiv | Not live | Not available |  |  |  | no collection online: nothing found |
| 383 | Museum of Modern Art | Ljubljana | Live | Museum's own site | 807 | 807 | Yes | every work with a photo in its online collection (no display status) |
| 384 | MOCAK, Museum of Contemporary Art in Kraków | Kraków | Live | Museum's own site | 510 | 510 | Yes | every work with a photo in its online collection (no display status) |
| 385 | Fondation Maeght | Saint-Paul-de-Vence | Not live | Not available |  |  |  | nothing to download: no work records online; Wikidata has only 3 works with an image (the minimum is 20) |
| 386 | Museum of Modern Art, Rio de Janeiro | Rio de Janeiro | Not live | Not available |  |  |  | no collection online: nothing found |
| 387 | MOMus–Thessaloniki Museum of Photography | Thessaloniki | Not live | Held or deferred |  |  |  | deferred: doable but fiddly: an archive of scanned negatives, not a display collection |
| 388 | Villa Stuck | Munich | Live | Museum's own site | 33 | 1 | Yes | every work on view with an image |
| 389 | Caracas Museum of Fine Arts | Caracas | Not live | Not available |  |  |  | no collection online: nothing found |
| 390 | Government Museum and Art Gallery, Chandigarh | Chandigarh | Not live | Not available |  |  |  | no collection online: nothing found |
| 391 | Tokugawa Art Museum | Tokugawachō | Live | Museum's own site | 130 | 130 | Yes | every work with an image in that source |
| 392 | Botero Museum | Bogotá | Not live | Blocked |  |  |  | bot protection (Other firewalls and checks): Radware Bot Manager; Wikidata has only 16 works with an image (the minimum is 20) |
| 393 | Museum of Asian Art | Berlin | Live | Museum's own site | 3,000 | 2,636 | Capped | SMB collection objects with images, stopped at 3,000 |
| 394 | M. K. Čiurlionis National Art Museum | Kaunas | Live | Shared catalogue; Licensing | 3,000 | 2,998 | Capped | 3,000 of 5,637 works with images; photos are CC BY-NC though the works are public domain (your call) |
| 395 | National Gallery of Georgia | Tbilisi | Not live | Not available |  |  |  | no collection online: nothing found |
| 396 | Bröhan Museum | Berlin | Live | Shared catalogue | 28 | 28 | Partial | 28 works via Google Arts & Culture; its own catalogue on DDB needs a key |
| 397 | National Museum of Fine Arts | Chișinău | Not live | Not available |  |  |  | no collection online: nothing found |
| 398 | State Museum of Oriental Art | Moscow | Not live | Site down |  |  |  | site down or not answering: Goskatalog; Wikidata has only 3 works with an image (the minimum is 20) |
| 399 | Magritte Museum | Brussels | Live | Museum's own site | 141 | 141 | Yes | every work with a photo in its online collection (no display status) |
| 400 | National Museum of Modern Art, Kyoto | Kyoto | Live | Shared catalogue | 3,000 | 3,000 | Capped | 3,000 of 8,890 works with images |
| 401 | Whitechapel Gallery | London | Not live | Not available |  |  |  | no collection online: No permanent collection |
| 402 | Museo del Novecento | Milan | Live | Shared catalogue | 1,195 | 1,195 | Yes | every work with a photo in its online collection (no display status) |
| 403 | Musée national des beaux-arts du Québec | Quebec City | Live | Wikimedia | 90 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 404 | Musée Toulouse-Lautrec | Albi | Live | Wikimedia | 117 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 405 | National Museum of Ancient Art | Lisbon | Live | Wikimedia | 433 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 406 | Musée des Augustins | Toulouse | Live | Wikimedia | 510 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 407 | Musée Granet | Aix-en-Provence | Live | Wikimedia | 218 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 408 | Museum of Grenoble | Grenoble | Live | Wikimedia | 401 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 409 | Museo de Bellas Artes de Sevilla | Seville | Live | Wikimedia | 121 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 410 | National Art Museum of Ukraine | Kyiv | Not live | Not available |  |  |  | no collection online: nothing found |
| 411 | Bristol City Museum & Art Gallery | Bristol | Live | Wikimedia | 719 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 412 | Stedelijk Museum voor Actuele Kunst | Ghent | Live | Museum's own site | 2,264 | 2,264 | Yes | every work with a photo in its online collection (no display status) |
| 413 | Augustiner Museum | Freiburg im Breisgau | Live | Wikimedia | 412 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 414 | National Museum of Fine Arts of Cuba | Havana | Live | Wikimedia | 212 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 415 | Columbus Museum of Art | Columbus | Live | Wikimedia | 102 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 416 | Tokyo Fuji Art Museum | Hachiōji-shi | Live | Wikimedia | 57 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 417 | Lillehammer Art Museum | Lillehammer | Live | Wikimedia | 125 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 418 | Leighton House | London | Live | Wikimedia | 104 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 419 | Museum Kunstpalast | Pempelfort | Live | Wikimedia | 105 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 420 | Museum Wiesbaden | Wiesbaden | Live | Wikimedia | 37 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 421 | Pinacoteca del Castello Sforzesco | Milan | Live | Wikimedia | 88 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 422 | Borys Voznytskyi Lviv National Art Gallery | Lviv | Live | Wikimedia | 94 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 423 | Museum of Art in Łódź | Old Polesie in Łódź | Live | Wikimedia | 78 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 424 | Timken Museum of Art | San Diego | Live | Wikimedia | 44 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 425 | National Museum of Visual Arts | Montevideo | Live | Wikimedia | 29 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 426 | Amon Carter Museum of American Art | Fort Worth | Live | Wikimedia | 42 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 427 | Feodosia National Gallery I. K. Aivazovsky | Feodosiia | Not live | Not available |  |  |  | no collection online: nothing found |
| 428 | Norton Museum of Art | Florida | Not live | Blocked |  |  |  | bot protection (403 to our User-Agent, even for robots.txt): CloudFront "Request blocked"; Wikidata has only 16 works with an image (the minimum is 20) |
| 429 | Hecht Museum | Haifa | Not live | Not available |  |  |  | no collection online: nothing found |
| 430 | Bangkok Art and Culture Centre | Wang Mai | Not live | Not available |  |  |  | no collection online: nothing found |
| 431 | Buenos Aires Museum of Modern Art | Buenos Aires | Not live | Blocked |  |  |  | robots.txt says no: disallows everything |
| 432 | Europos Parkas | Vilnius | Not live | Not available |  |  |  | no collection online: nothing found |
| 433 | Weisman Art Museum | Minneapolis | Not live | Blocked |  |  |  | bot protection (Cloudflare challenge): eMuseum; Wikidata has only 1 work with an image (the minimum is 20) |
| 434 | Museum of Contemporary Art Tokyo | Miyoshi | Live | Shared catalogue | 2,995 | 2,995 | Capped | 3,000 of 7,219 works with images |
| 435 | São Paulo Museum of Modern Art | São Paulo | Not live | Not available |  |  |  | nothing to download: no work pages online |
| 436 | Museum Tinguely | Basel | Live | Museum's own site | 165 | 165 | Yes | every work with a photo in its online collection (no display status) |
| 437 | Marc Chagall Museum | Vitebsk | Not live | Not available |  |  |  | no collection online: nothing found |
| 438 | IFAN Museum of African Arts | Dakar | Not live | Not available |  |  |  | no collection online: nothing found |
| 439 | Rothko Chapel | Houston | Not live | Not available |  |  |  | no collection online: no collection |
| 440 | Hyōgo Prefectural Museum of Art | Wakinohama Kaigandōri | Live | Museum's own site | 1,500 | 1,500 | Capped | 1,500 of 12,232 works with images |
| 441 | Museo de Málaga | Málaga | Not live | Site down |  |  |  | site down or not answering: CER.ES answers 429 Too Many Requests to every request. Retry; Wikidata has only 9 works with an image (the minimum is 20) |
| 442 | Museum für Moderne Kunst | Frankfurt | Live | Museum's own site | 3,000 | 3,000 | Capped | 3,000 of the 5,263 objects listed |
| 443 | Manggha | Kraków | Not live | Not available |  |  |  | no collection online: nothing found |
| 444 | Basel Museum of Ancient Art and Ludwig Collection | Basel | Not live | Held or deferred |  |  |  | held for your call: zetcom, same |
| 445 | Astrup Fearnley Museum of Modern Art | Oslo | Live | Museum's own site | 475 | 475 | Yes | every work with a photo in its online collection (no display status) |
| 446 | MOA Museum of Art | Atami | Live | Museum's own site | 235 | 235 | Yes | every work with a photo in its online collection (no display status) |
| 447 | Moritzburg | Halle (Saale) | Live | Shared catalogue | 2,999 | 1,593 | Capped | 3,000 of 3,270 works with images |
| 448 | Ternopil Regional Art Museum | Ternopil | Not live | Not available |  |  |  | no collection online: nothing found |
| 449 | A. Kasteyev State Museum of Arts | Almaty | Not live | Not available |  |  |  | no collection online: nothing found |
| 450 | Cat Cabinet | Amsterdam | Live | Museum's own site | 142 | 142 | Yes | every work with a photo in its online collection (no display status) |
| 451 | Nikanor Onatsky Regional Art Museum in Sumy | Sumy | Not live | Not available |  |  |  | no collection online: nothing found |
| 452 | Museum of Art and Crafts Hamburg | Hamburg | Live | Museum's own site | 2,937 |  | Capped | objects from the gallery collections, up to 3,000 (2,937) |
| 453 | Arthur M. Sackler Gallery | Washington, D.C. | Live | Wikimedia | 23 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 454 | Gallery of Modern Art | Brisbane | Not live | Blocked |  |  |  | bot protection (Cloudflare challenge): same site as Queensland Art Gallery |
| 455 | Museum of Art and History Geneva | Geneva | Live | Wikimedia | 176 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 456 | Gallerie d'Italia – Milano | Milan | Live | Wikimedia | 155 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 457 | Musée Bourdelle | Quartier Necker | Live | Museum's own site | 283 | 7 | Capped | nothing marked on view: a sample of 300 paintings, sculpture and drawings |
| 458 | LaM (Lille Métropole musée d'art moderne, d'art contemporain et d'art brut) | Villeneuve-d'Ascq | Not live | Held or deferred |  |  |  | held for your call: the first page of each list loads, every later page answers 403, and there's no sitemap. lam.py is written and tested; Wikidata has only 8 works with an image (the minimum is 20) |
| 459 | Teylers Museum | Haarlem | Live | Wikimedia | 128 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 460 | Scuola Grande di San Rocco | Venice | Live | Wikimedia | 30 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 461 | National Museum of Cambodia | Phnom Penh | Not live | Not available |  |  |  | no collection online: nothing found |
| 462 | Tokyo Photographic Art Museum | Tokyo | Live | Shared catalogue | 3,000 | 3,000 | Capped | 3,000 of 14,150 works with images |
| 463 | Tate St Ives | St Ives | Live | Museum's own site | 28 | 28 | Yes | every work on view with an image |
| 464 | Kunstmuseum Stuttgart | Stuttgart | Live | Wikimedia | 61 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 465 | Museum Rietberg | Zurich | Live | Museum's own site | 2,737 | 2,737 | Capped | quotas per object type, 2,737 in all |
| 466 | Brancacci Chapel | Florence | Not live | Not available |  |  |  | nothing to download: a fresco cycle; no online collection; Wikidata has only 1 work with an image (the minimum is 20) |
| 467 | Yale Center for British Art | New Haven | Live | Wikimedia | 2,012 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 468 | Bowes Museum | Barnard Castle | Live | Wikimedia | 1,001 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 469 | Museum de Fundatie | Zwolle | Live | Museum's own site | 2,215 | 2,215 | Yes | 2,215 of 2,221 works (6 photo links lead nowhere) |
| 470 | National Portrait Gallery | Canberra | Live | Museum's own site | 99 | 99 | Yes | 99 of the 122 portraits on display; the rest have no photo |
| 471 | Radishchev Art Museum | Saratov | Live | Wikimedia | 257 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 472 | Sanssouci Picture Gallery | Potsdam | Live | Wikimedia | 39 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 473 | National Art Gallery | Caracas | Not live | Not available |  |  |  | no collection online: nothing found |
| 474 | Fukuoka Art Museum | Fukuoka | Live | Shared catalogue | 3,000 | 3,000 | Capped | 3,000 of 4,288 works with images |
| 475 | South African National Gallery | Cape Town | Not live | Not available |  |  |  | no collection online: nothing found |
| 476 | Lithuanian National Museum of Art | Vilnius | Live | Wikimedia | 25 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 477 | MUŻA | Valletta | Live | Wikimedia | 27 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 478 | National Museum of Art, Osaka | Osaka | Live | Shared catalogue | 3,000 | 3,000 | Capped | 3,000 of 4,422 works with images |
| 479 | Miyazaki Prefectural Art Museum | Miyazaki | Not live | Site down |  |  |  | site down or not answering: its archive shows a "service suspended" notice |
| 480 | Poster Museum at Wilanów | Warsaw | Live | Museum's own site | 690 | 569 | Yes | every work with a photo in its online collection (no display status) |
| 481 | Jordan National Gallery of Fine Arts | Amman | Not live | Blocked |  |  |  | bot protection (Other firewalls and checks): Mod_Security answers 406, even for robots.txt; Wikidata has only 1 work with an image (the minimum is 20) |
| 482 | King's Gallery | London | Not live | Blocked |  |  |  | bot protection (Cloudflare challenge): even robots.txt |
| 483 | Modern Art Museum of Fort Worth | Fort Worth | Not live | Not available |  |  |  | nothing to download: its eMuseum shows "Image Not Available" |
| 484 | Korean Art Gallery | Pyongyang | Not live | Not available |  |  |  | no collection online: nothing found |
| 485 | Mathaf | Doha | Live | Museum's own site | 350 | 350 | Yes | the 20 works marked on display, then the rest of the collection with images |
| 486 | National Art Gallery | Bangkok | Not live | Not available |  |  |  | no collection online: nothing found |
| 487 | Contemporary Art Museum of Caracas | Caracas | Not live | Site down |  |  |  | site down or not answering: fmn.gob.ve doesn't resolve; Wikidata has only 4 works with an image (the minimum is 20) |
| 488 | Henie-Onstad Art Centre | Oslo (Bærum) | Not live | Not available |  |  |  | no collection online: highlights only |
| 489 | Museum of Art, Architecture and Technology | Lisbon | Not live | Not available |  |  |  | no collection online: nothing found |
| 490 | Zeitz Museum of Contemporary Art Africa | Cape Town | Not live | Not available |  |  |  | no collection online: nothing found |
| 491 | Museum of Islamic Art | Ghazni | Not live | Not available |  |  |  | no collection online: nothing found |
| 492 | Kunstmuseum Bonn | Bonn | Live | Museum's own site | 49 | 49 | Yes | every work with a photo in its online collection (no display status) |
| 493 | Mori Art Museum | Tokyo | Live | Shared catalogue | 394 | 394 | Yes | every work with an image in that source |
| 494 | Chichu Art Museum | Naoshima | Not live | Not available |  |  |  | no collection online: nothing found |
| 495 | EMMA – Espoo Museum of Modern Art | Espoo | Not live | Blocked |  |  |  | bot protection (Cloudflare challenge): Finna API (api.finna.fi); Wikidata has only 2 works with an image (the minimum is 20) |
| 496 | Baksı Museum | Bayburt | Not live | Not available |  |  |  | no collection online: nothing found |
| 497 | Fabergé Museum | Baden-Baden | Not live | Not available |  |  |  | no collection online: nothing found |
| 498 | National Museum of Medieval Art | Korçë | Not live | Not available |  |  |  | no collection online: nothing found |
| 499 | Tokyo Metropolitan Teien Art Museum | Shirokanedai | Live | Shared catalogue | 182 | 182 | Yes | every work with an image in that source |
| 500 | Fundació Miró Mallorca | Palma | Not live | Not available |  |  |  | no collection online: nothing found |
| 501 | Schwarzenberg Palace | Hradčany | Not live | Site down |  |  |  | site down or not answering: National Gallery Prague: collection "temporarily out of service". Retry; Wikidata has only 2 works with an image (the minimum is 20) |
| 502 | Hiroshima City Museum of Contemporary Art | Hiroshima | In progress | Still downloading |  |  | In progress | jmapps.py queue, about a day in all |
| 503 | Haifa Museum of Art | Haifa | Not live | Site down |  |  |  | site down or not answering: Keysoft portal times out |
| 504 | Near East Art Museum | Yerevan | Not live | Not available |  |  |  | no collection online: nothing found |
| 505 | Museum of San Marco | Florence | Live | Wikimedia | 68 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 506 | Musée des Beaux-Arts de Rouen | Rouen | Live | Wikimedia | 205 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 507 | Musée des beaux-arts de Marseille | Marseille | Live | Wikimedia | 163 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 508 | National Museum of Sculpture | Valladolid | Live | Wikimedia | 50 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 509 | Yorkshire Sculpture Park | Wakefield | Live | Museum's own site | 97 | 97 | Yes | every work with a photo in its online collection (no display status) |
| 510 | Villa Carlotta | Tremezzina | Not live | Not available |  |  |  | nothing to download: about 9 work pages; Wikidata has only 10 works with an image (the minimum is 20) |
| 511 | Inhotim | Brumadinho | Not live | Not available |  |  |  | no collection online: nothing found |
| 512 | Museum Brandhorst | Munich | Not live | Not available |  |  |  | the site withholds every image |
| 513 | Bonnefanten Museum | Maastricht | Live | Wikimedia | 539 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 514 | Skagens Museum | Skagen | Live | Wikimedia | 249 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 515 | Museum of Contemporary Art of Rome | Rome | Not live | Not available |  |  |  | no collection online: no catalogue found |
| 516 | Legion of Honor | San Francisco | Live | Wikimedia | 20 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 517 | Museum of Arts and Design | New York City | Not live | Blocked |  |  |  | bot protection (Cloudflare challenge) |
| 518 | Museu Nacional de Belas Artes | Rio de Janeiro | Not live | Not available |  |  |  | no collection online: nothing found |
| 519 | Museo Poldi Pezzoli | Milan | Live | Wikimedia | 96 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 520 | Castelvecchio Museum | Verona | Live | Wikimedia | 196 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 521 | Musée de la Vie romantique | Paris | Live | Museum's own site | 143 | 11 | Yes | every work on view with an image |
| 522 | musée Marc-Chagall | Nice | Not live | Not available |  |  |  | nothing to download: Joconde has no images of its works |
| 523 | Zentrum Paul Klee | Bern | Live | Museum's own site | 3,000 | 3,000 | Capped | the 87 works exhibited, then the rest of the catalogue, stopped at 3,000 |
| 524 | Tarot Garden | Capalbio | Not live | Not available |  |  |  | no collection online: nothing found |
| 525 | Museum of Old and New Art | Hobart | Not live | Not available |  |  |  | no collection online: no online collection found |
| 526 | Sprengel Museum | Hanover | Live | Wikimedia | 52 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 527 | Hunterian Museum and Art Gallery | Glasgow City | Live | Wikimedia | 465 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 528 | Biblioteca Museu Víctor Balaguer | Vilanova i la Geltrú | Not live | Not available |  |  |  | no collection online: nothing found |
| 529 | Singer Laren | Laren | Live | Wikimedia | 32 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 530 | Burrell Collection | Glasgow City | Live | Wikimedia | 219 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 531 | Birmingham Museum of Art | Birmingham | Live | Wikimedia | 177 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 532 | Von der Heydt Museum | Wuppertal | Live | Wikimedia | 101 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 533 | Museum collection Am Römerholz | Winterthur | Live | Wikimedia | 84 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 534 | Hugh Lane Gallery | Dublin | Live | Wikimedia | 54 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 535 | Hiroshima Museum of Art | Motomachi | Live | Wikimedia | 31 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 536 | National Museum of Fine Arts of Algiers | Algiers | Live | Wikimedia | 31 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 537 | Joslyn Art Museum | Nebraska | Live | Wikimedia | 41 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 538 | Rubin Museum of Art | New York City | Live | Wikimedia | 64 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 539 | Yokohama Museum of Art | Yokohama | Live | Museum's own site | 2,990 | 2,990 | Capped | works with large images, stopped at 3,000 |
| 540 | Villa Vauban | Luxembourg | Live | Wikimedia | 25 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 541 | Museum of Romanticism | Madrid | Live | Wikimedia | 47 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 542 | Crocker Art Museum | Sacramento | Live | Wikimedia | 38 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 543 | New Orleans Museum of Art | New Orleans | Live | Wikimedia | 38 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 544 | Mohamed Mahmoud Khalil Museum | Giza Governorate | Not live | Not available |  |  |  | no collection online: nothing found |
| 545 | David Collection | Copenhagen | Live | Wikimedia | 25 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 546 | Johannesburg Art Gallery | Johannesburg | Not live | Not available |  |  |  | no collection online: Google Arts & Culture only |
| 547 | Nezu Museum | Minami-Aoyama | Not live | Not available |  |  |  | no collection online: highlights only |
| 548 | Berardo Collection Museum | Lisbon | Not live | Not available |  |  |  | no collection online: nothing found |
| 549 | Тhe Gallery of Matica srpska | Novi Sad | Live | Museum's own site | 448 | 448 | Yes | every work with a photo in its online collection (no display status) |
| 550 | MOMus–Museum of Modern Art–Costakis Collection | Thessaloniki | Not live | Site down |  |  |  | site down or not answering: greekstatemuseum.com refuses connections; Wikidata has only 18 works with an image (the minimum is 20) |
| 551 | Teshima Art Museum | Tonoshō-chō | Not live | Not available |  |  |  | no collection online: nothing found |
| 552 | National Gallery for Foreign Art | Sofia | Live | Museum's own site | 44 | 44 | Partial | the selected works on two collection pages |
| 553 | MOMus–Museum of Contemporary Art–Macedonian Museum of Contemporary Art and State Museum of Contemporary Art Collections | Thessaloniki | Not live | Not available |  |  |  | no collection online: nothing found |
| 554 | Winnipeg Art Gallery | Winnipeg | Not live | Blocked |  |  |  | bot protection (Cloudflare challenge): robots.txt also turns away ClaudeBot; Wikidata has only 9 works with an image (the minimum is 20) |
| 555 | Ōta Memorial Museum of Art | Jingūmae | Not live | Not available |  |  |  | no collection online: highlights only |
| 556 | Okinawa Prefectural Museum & Art Museum | Naha | Not live | Site down |  |  |  | site down or not answering: collection search "Under Maintenance". Retry; Wikidata has only 1 work with an image (the minimum is 20) |
| 557 | Akron Art Museum | Ohio | Live | Museum's own site | 2,999 | 2,999 | Capped | 4,030 works found through highlights and title searches, stopped at 3,000 |
| 558 | Felix Nussbaum Haus | Osnabrück | Not live | Not available |  |  |  | nothing to download: no online catalogue; Wikidata has only 6 works with an image (the minimum is 20) |
| 559 | Zachęta | Warsaw | Not live | Blocked |  |  |  | robots.txt turns away AI crawlers |
| 560 | Peasants' War Panorama Museum | Bad Frankenhausen | Not live | Not available |  |  |  | no collection online: nothing found |
| 561 | Santiago Museum of Contemporary Art | Santiago | Live | Museum's own site | 227 | 227 | Yes | 227 of about 294 work pages; the rest have no photo |
| 562 | Bogotá Museum of Modern Art | Bogotá | Live | Museum's own site | 1,074 | 1,074 | Partial | 1,075 of 1,831 works: 756 images are missing on the museum's image host |
| 563 | Pavillon Le Corbusier | Zurich | Not live | Not available |  |  |  | no collection online: nothing found |
| 564 | Schaulager | Münchenstein | Not live | Not available |  |  |  | no collection online: no public database (research access) |
| 565 | Fondation Pierre Gianadda | Martigny | Not live | Not available |  |  |  | no collection online: nothing found |
| 566 | Art Gallery of Alberta | Edmonton | Not live | Not available |  |  |  | no collection online: AGA has no own catalogue (alberta.emuseum.com is the AFA collection) |
| 567 | Osaka City Museum of Fine Arts | Osaka | Not live | Needs key or token |  |  |  | needs a key or token: lists load through a POST carrying the page's CSRF token; Wikidata has only 5 works with an image (the minimum is 20) |
| 568 | Georgian Museum of Fine Arts | Tbilisi | Not live | Not available |  |  |  | no collection online: nothing found |
| 569 | Museum of Fine Arts of Nancy | Nancy | Live | Wikimedia | 176 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 570 | Andy Warhol Museum | Pittsburgh | Not live | Blocked |  |  |  | robots.txt says no: NetX portal allows only Googlebot and Bingbot |
| 571 | Galleria nazionale di Parma | Parma | Live | Wikimedia | 102 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 572 | Unterlinden Museum | Colmar | Live | Wikimedia | 165 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 573 | Musée des Beaux-Arts de Bordeaux | Bordeaux | Live | Wikimedia | 325 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 574 | Dayton Art Institute | Dayton | Live | Wikimedia | 131 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 575 | Herbert Art Gallery and Museum | Coventry | Live | Wikimedia | 132 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 576 | Designmuseum Denmark | Copenhagen | Live | Shared catalogue | 2,998 | 2,998 | Capped | 3,000 of 10,000 works with images |
| 577 | Strasbourg Museum of Modern and Contemporary Art | Strasbourg | Live | Wikimedia | 209 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 578 | Kunsten Museum of Modern Art Aalborg | Aalborg | Live | Wikimedia | 44 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 579 | Santa Maria della Scala | Siena | Not live | Not available |  |  |  | no collection online: nothing found |
| 580 | Trade Fair Palace | Holešovice | Not live | Site down |  |  |  | site down or not answering: National Gallery Prague. Retry; Wikidata has only 3 works with an image (the minimum is 20) |
| 581 | Murano Glass Museum | Venice | Not live | Held or deferred |  |  |  | deferred: doable but fiddly: MUVE's catalogue is an ASP.NET OPAC driven by postbacks |
| 582 | Queensland Art Gallery | Brisbane | Not live | Blocked |  |  |  | bot protection (Cloudflare challenge): collection.qagoma.qld.gov.au; Wikidata has only 16 works with an image (the minimum is 20) |
| 583 | New Taipei City Yingge Ceramics Museum | New Taipei | Live | Museum's own site | 2,990 | 2,990 | Capped | 3,000 of about 3,700 works |
| 584 | Picasso Museum | Antibes | Live | Shared catalogue | 230 | 230 | Yes | every work with an image in that source |
| 585 | Eugène-Delacroix National Museum | Paris | Live | Wikimedia | 40 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 586 | Botin Centre | Santander | Not live | Not available |  |  |  | no collection online: nothing found |
| 587 | Pinacoteca Nazionale di Bologna | Bologna | Live | Wikimedia | 141 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 588 | Musée Matisse | Cimiez | Not live | Not available |  |  |  | nothing to download: about 13 key works on one page; Wikidata has only 13 works with an image (the minimum is 20) |
| 589 | Art Gallery of Western Australia | Perth | Not live | Blocked |  |  |  | robots.txt turns away AI crawlers: its collection site (Vernon Collections Online); Wikidata has only 4 works with an image (the minimum is 20) |
| 590 | Maison européenne de la photographie | Paris | Not live | Not available |  |  |  | no collection online: nothing found |
| 591 | Bratislava City Gallery | Bratislava | Live | Wikimedia | 23 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 592 | York Art Gallery | York | Live | Wikimedia | 692 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 593 | Moravian Gallery in Brno | Brno | Live | Wikimedia | 76 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 594 | Staatliches Museum Schwerin | Schwerin | Live | Wikimedia | 148 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 595 | Barber Institute of Fine Arts | Birmingham | Live | Wikimedia | 149 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 596 | Institut Valencià d'Art Modern | Valencia | Live | Wikimedia | 40 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 597 | Pomeranian State Museum | Greifswald | Live | Wikimedia | 62 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 598 | Musée d'Art et d'Histoire | Neuchâtel | Live | Wikimedia | 21 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 599 | Lima Art Museum | Lima | Live | Wikimedia | 51 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 600 | Blanton Museum of Art | Texas | Live | Wikimedia | 41 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 601 | Museum of the Imperial Collections | Chiyoda | Live | Wikimedia | 32 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 602 | Museo Nacional de San Carlos | Cuauhtémoc | Not live | Not available |  |  |  | no collection online: nothing found |
| 603 | Meadows Museum | Texas | Live | Wikimedia | 24 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 604 | Lentos Art Museum | Linz | Not live | Blocked |  |  |  | robots.txt says no: sammlung.lentos.at disallows everything; Wikidata has only 11 works with an image (the minimum is 20) |
| 605 | The Newark Museum of Art | Newark | Not live | Site down |  |  |  | site not responding |
| 606 | Fine Arts Museum of Asturias | Uviéu | Live | Wikimedia | 20 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 607 | National Taiwan Museum of Fine Arts | Taichung | Not live | Held or deferred |  |  |  | deferred: doable but fiddly: collections.culture.tw: paging needs ASP.NET postbacks with antiforgery cookies; Wikidata has only 4 works with an image (the minimum is 20) |
| 608 | Suntory Museum of Art | Akasaka | Not live | Blocked |  |  |  | bot protection (Other firewalls and checks): Akamai "Access Denied", even for robots.txt; Wikidata has only 11 works with an image (the minimum is 20) |
| 609 | Fukuoka Prefectural Museum of Art | Tenjin | Live | Museum's own site | 1,500 | 1,500 | Capped | 1,500 of 5,719 works with images |
| 610 | Aomori Museum of Art | Aomori | Not live | Not available |  |  |  | no collection online: nothing found |
| 611 | Danubiana, Meulensteen Art Museum | Hamuliakovo | Live | Museum's own site | 133 | 133 | Yes | every work with a photo in its online collection (no display status) |
| 612 | Strossmayer Gallery of Old Masters | Zagreb | Live | Museum's own site | 140 | 140 | Yes | every work with a photo in its online collection (no display status) |
| 613 | Sternberg Palace | Hradčany | Not live | Site down |  |  |  | site down or not answering: National Gallery Prague. Retry; Wikidata has only 3 works with an image (the minimum is 20) |
| 614 | Abgineh Museum of Tehran | Tehran | Not live | Not available |  |  |  | no collection online: nothing found |
| 615 | Onufri Iconographic Museum | Berat | Not live | Not available |  |  |  | no collection online: nothing found |
| 616 | Moderna Museet Malmö | Malmö | Not live | Not available |  |  |  | nothing to download: Moderna Museet's shared collection doesn't say which works are in Malmö |
| 617 | Heard Museum | Phoenix | Not live | Not available |  |  |  | no collection online: nothing found |
| 618 | Lucas Museum of Narrative Art | Los Angeles | Live | Museum's own site | 53 | 53 | Yes | every work with a photo in its online collection (no display status) |
| 619 | Ricardo Brennand Institute | Recife | Not live | Not available |  |  |  | no collection online: nothing found |
| 620 | Tàpies Museum | Barcelona | Not live | Blocked |  |  |  | bot protection (403 to our User-Agent, even for robots.txt) |
| 621 | MdAO - Art Museum | Avellino | Not live | Not available |  |  |  | no collection online: nothing found |
| 622 | Museum of Contemporary Art of the University of São Paulo | São Paulo | Not live | Site down |  |  |  | site down or not answering: acervo.mac.usp.br times out. Retry; Wikidata has only 4 works with an image (the minimum is 20) |
| 623 | National Museum of Contemporary Art | Athens | Not live | Blocked |  |  |  | bot protection (403 to our User-Agent, even for robots.txt): collection.emst.gr |
| 624 | National Gallery of North Macedonia | Skopje | Not live | Not available |  |  |  | no collection online: nothing found |
| 625 | Collection de l'art brut | Lausanne | Live | Museum's own site | 1,775 | 1,775 | Yes | every work with a photo in its online collection (no display status) |
| 626 | Neue Staatsgalerie | Stuttgart | Live | Museum's own site | 94 | 93 | Yes | 94 of 112 works on display; 18 have no image |
| 627 | Museo de Arte Moderno | Miguel Hidalgo | Not live | Not available |  |  |  | no collection online: nothing found |
| 628 | Kunsthalle Bielefeld | Bielefeld | Not live | Blocked |  |  |  | robots.txt turns away AI crawlers: disallows its image folder for AI crawlers; Wikidata has only 11 works with an image (the minimum is 20) |
| 629 | Kitakyushu Municipal Museum of Art | Tobata-ku | Live | Museum's own site | 339 | 339 | Yes | every work with an image in that source |
| 630 | Kyoto Municipal Museum of Art | Kyoto | Not live | Not available |  |  |  | no collection online: nothing found |
| 631 | Hiroshima Prefectural Art Museum | Hiroshima | Not live | Not available |  |  |  | nothing to download: collection page "in preparation"; Wikidata has only 16 works with an image (the minimum is 20) |
| 632 | The Living Art Museum | Reykjavík | Not live | Held or deferred |  |  |  | deferred: doable but fiddly: Sarpur is a JavaScript app with no server-rendered records |
| 633 | Museo d'Arte Antica | Milan | Live | Shared catalogue | 1,843 | 1,843 | Yes | every work with a photo in its online collection (no display status) |
| 634 | Padiglione d'Arte Contemporanea | Milan | Not live | Not available |  |  |  | no collection online: nothing found |
| 635 | Nagoya City Art Museum | Sakae 2-chōme | Live | Museum's own site | 915 | 915 | Yes | every work with an image in that source |
| 636 | Kumamoto Prefectural Museum of Art | Kumamoto | Live | Museum's own site | 1,500 | 1,500 | Capped | 1,500 of 1,683 works with images |
| 637 | Suan Pakkad Palace | Bangkok | Not live | Not available |  |  |  | no collection online: nothing found |
| 638 | Bronx Museum of the Arts | New York City | Live | Museum's own site | 34 | 34 | Partial | only 34 of its ~1,800 works are online |
| 639 | Museum of Photography | Berlin | Not live | Not available |  |  |  | nothing to download: rotating exhibitions from ~40,000 objects, no display status |
| 640 | KunstHausWien | Vienna | Not live | Not available |  |  |  | no collection online: nothing found |
| 641 | Museo Nacional de Bellas Artes de Asunción | Asunción | Not live | Not available |  |  |  | no collection online: nothing found |
| 642 | Istanbul Painting and Sculpture Museum | Istanbul | Not live | Not available |  |  |  | no collection online: nothing found |
| 643 | MoCA Taipei | Taipei | Not live | Not available |  |  |  | no collection online: no permanent collection |
| 644 | Municipal Art Gallery of Thessaloniki | Thessaloniki | Live | Museum's own site | 386 | 386 | Yes | every artwork in the city repository (~200 px thumbnails only) |
| 645 | National Art Gallery, Pakistan | Islamabad | Not live | Not available |  |  |  | no collection online: nothing found |
| 646 | Sukiennice Museum | Kraków | Live | Museum's own site; Held or deferred | 150 | 2 | Yes | every work on view with an image; live, but taken from the collection app's public API while the app shows a bot check; your call whether that counts as getting around it (BLOCKED.md) |
| 647 | Mitsui Memorial Museum | Nihonbashi-Muromachi | Live | Museum's own site | 311 | 311 | Yes | every work with an image in that source |
| 648 | Museum of Italian Art | Lima | Not live | Not available |  |  |  | no collection online: nothing found |
| 649 | Contemporary Arts Museum Houston | Houston | Not live | Not available |  |  |  | no collection online: no permanent collection |
| 650 | Schloss Rohrau | Rohrau | Not live | Not available |  |  |  | no collection online: nothing found |
| 651 | Franz Mayer Museum | Cuauhtémoc | Not live | Not available |  |  |  | nothing to download: the listed site is a library of books and documents; Wikidata has only 4 works with an image (the minimum is 20) |
| 652 | Modern Art Museum of Yerevan | Yerevan | Not live | Not available |  |  |  | no collection online: nothing found |
| 653 | State museum of applied arts of Uzbekistan | Tashkent | Not live | Not available |  |  |  | no collection online: nothing found |
| 654 | National Museum of Modern and Contemporary Art, Seoul | Sogyeok-dong | Not live | Not available |  |  |  | nothing to download: the same museum as MMCA, South Korea, which is live |
| 655 | Museum of Modern and Contemporary Art of Trento and Rovereto | Rovereto | Not live | Not available |  |  |  | nothing to download: the listed site is a documents archive; Wikidata has only 9 works with an image (the minimum is 20) |
| 656 | Escher Museum | The Hague | Not live | Not available |  |  |  | no collection online: highlights only |
| 657 | Palazzo Altemps | Rome | Not live | Blocked |  |  |  | bot protection (Other firewalls and checks): catalogo.cultura.gov.it: proof-of-work page (Anubis); Wikidata has only 3 works with an image (the minimum is 20) |
| 658 | Thiel Gallery | Stockholm | Live | Wikimedia | 106 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 659 | Musée Cognacq-Jay | Paris | Live | Museum's own site | 274 | 22 | Yes | every work on view with an image |
| 660 | Hirschsprung Collection | Copenhagen | Live | Wikimedia | 133 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 661 | Palazzo Colonna | Rome | Not live | Blocked |  |  |  | robots.txt says no: bildindex.de; Wikidata has only 16 works with an image (the minimum is 20) |
| 662 | Galleria d'arte moderna di Milano | Milan | Live | Wikimedia | 110 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 663 | Museum Ingres Bourdelle | Montauban | Live | Wikimedia | 103 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 664 | Brigham Young University Museum of Art | Provo | Live | Wikimedia | 50 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 665 | Museo de Arte de Ponce | Ponce | Live | Wikimedia | 129 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 666 | Musée des Beaux-Arts de Strasbourg | Strasbourg | Live | Wikimedia | 454 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 667 | Palazzo Schifanoia | Ferrara | Not live | Not available |  |  |  | no collection online: nothing found |
| 668 | Chrysler Museum of Art | Norfolk | Live | Wikimedia | 68 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 669 | Musée Cantini | Marseille | Not live | Not available |  |  |  | nothing to download: Marseille's collection site has none of its works; Wikidata has only 19 works with an image (the minimum is 20) |
| 670 | Museum of Oriental Art | Turin | Not live | Blocked |  |  |  | robots.txt turns away AI crawlers: its own site; its works are also in the Torino Musei catalogue, which needs a token (see above); Wikidata has only 19 works with an image (the minimum is 20) |
| 671 | Pinacoteca Ambrosiana | Milan | Live | Wikimedia | 40 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 672 | Contemporary Arts Museum of Lyon | Lyon | Live | Museum's own site | 1,186 | 1,186 | Yes | every work with an image in that source |
| 673 | East Slovak Gallery | Košice | Live | Wikimedia | 393 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 674 | National Portrait Gallery of Sweden | Strängnäs | Live | Wikimedia | 1,599 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 675 | Museum De Lakenhal | Leiden | Live | Wikimedia | 172 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 676 | Rijksmuseum Twenthe | Enschede | Live | Wikimedia | 564 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 677 | Leeds Art Gallery | Leeds | Live | Wikimedia | 373 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 678 | Leicester Museum & Art Gallery | Leicester | Live | Wikimedia | 294 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 679 | Suermondt-Ludwig-Museum | Aachen | Live | Wikimedia | 71 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 680 | Hepworth Wakefield | Wakefield | Live | Wikimedia | 99 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 681 | Mildred Lane Kemper Art Museum | St. Louis | Live | Wikimedia | 21 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 682 | Watts Gallery | Compton | Live | Wikimedia | 228 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 683 | Pola Museum of Art | Hakone | Live | Wikimedia | 98 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 684 | Lindenau museum | Altenburg | Live | Wikimedia | 40 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 685 | Kunstsammlung Nordrhein-Westfalen | Düsseldorf | Live | Wikimedia | 32 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 686 | Carmen Thyssen Museum | Málaga | Live | Wikimedia | 149 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 687 | Museum of John Paul II Collection | Warsaw | Not live | Not available |  |  |  | no collection online: nothing found |
| 688 | Allen Memorial Art Museum | Ohio | Live | Wikimedia | 47 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 689 | Dahesh Museum of Art | New York City | Live | Museum's own site | 303 | 303 | Yes | every work with a photo in its online collection (no display status) |
| 690 | El Paso Museum of Art | El Paso | Live | Wikimedia | 86 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 691 | Museum of Montserrat | Monistrol de Montserrat | Live | Wikimedia | 50 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 692 | Museum Frieder Burda | Baden-Baden | Not live | Not available |  |  |  | no collection online: nothing found |
| 693 | Kiev National Picture Gallery | Kyiv | Not live | Not available |  |  |  | no collection online: nothing found |
| 694 | Morohashi Museum of Modern Art | Kitashiobara | Not live | Not available |  |  |  | no collection online: highlights tables only |
| 695 | Amos Rex | Helsinki | Live | Wikimedia | 38 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 696 | National Museum in Szczecin | Szczecin | Live | Wikimedia | 47 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 697 | Byzantine Museum of Antivouniotissa | Corfu | Not live | Not available |  |  |  | no collection online: nothing found |
| 698 | Nordnorsk Kunstmuseum | Tromsø | Live | Wikimedia | 22 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 699 | Henry Art Gallery | Seattle | Not live | Held or deferred |  |  |  | held for your call: zetcom, same; Wikidata has only 9 works with an image (the minimum is 20) |
| 700 | Taipei Fine Arts Museum | Taipei | Live | Museum's own site | 2,000 | 2,000 | Capped | 2,000 of about 6,100 works (slow image server) |
| 701 | AMALITA Collection | Buenos Aires | Not live | Blocked |  |  |  | robots.txt says no: robots.txt answers HTTP 500. The robots.txt standard (RFC 9309) says to treat that as "disallow everything"; Wikidata has only 8 works with an image (the minimum is 20) |
| 702 | Carré d'art | Nîmes | Live | Museum's own site | 521 | 521 | Yes | every work with an image in that source |
| 703 | Chinati Foundation | Marfa | Not live | Not available |  |  |  | no collection online: artist pages only |
| 704 | Centro Atlántico de Arte Moderno | Las Palmas de Gran Canaria | Not live | Not available |  |  |  | no collection online: nothing found |
| 705 | Nagasaki Prefectural Art Museum | Nagasaki | In progress | Still downloading |  |  | In progress | jmapps.py queue, about a day in all |
| 706 | Odesa Museum of Western and Eastern Art | Odesa | Not live | Not available |  |  |  | no collection online: nothing found |
| 707 | Egon-Schiele-Museum | Tulln an der Donau | Not live | Not available |  |  |  | no collection online: nothing found |
| 708 | Museum der Moderne Salzburg | Salzburg | In progress | Still downloading |  |  | In progress | emuseum_html.py is downloading images (1,200 of 1,587 at last log) |
| 709 | Serralves Museum of Contemporary Art | Porto | Not live | Blocked |  |  |  | robots.txt says no: the collection list comes from a host whose robots.txt disallows everything; Wikidata has only 1 work with an image (the minimum is 20) |
| 710 | The Negev Museum of Art | Beersheba | Not live | Not available |  |  |  | no collection online: nothing found |
| 711 | Castillo de San José | Arrecife | Not live | Not available |  |  |  | no collection online: nothing found |
| 712 | Liebieghaus | Frankfurt | Live | Museum's own site | 62 | 62 | Partial | only the ~65 highlight sculptures on its collection pages |
| 713 | Taganrog Museum of Art | Taganrog | Not live | Site down |  |  |  | site down or not answering: Goskatalog; Wikidata has only 12 works with an image (the minimum is 20) |
| 714 | Museo de Arte Contemporáneo de Castilla y León | León | Live | Museum's own site | 835 | 835 | Yes | every work with a photo in its online collection (no display status) |
| 715 | International Centre of Graphic Arts | Ljubljana | Not live | Not available |  |  |  | no collection online: nothing found |
| 716 | Averoff Gallery | Metsovo | Not live | Not available |  |  |  | no collection online: nothing found |
| 717 | Mobile Museum of Art | Alabama | Not live | Not available |  |  |  | no collection online: nothing found |
| 718 | Museum of Applied Arts | Belgrade | Not live | Not available |  |  |  | no collection online: nothing found |
| 719 | Ho Chi Minh City Museum of Fine Arts | Ho Chi Minh City | Not live | Not available |  |  |  | no collection online: nothing found |
| 720 | Nike Art Gallery | Abuja | Not live | Not available |  |  |  | no collection online: nothing found |
| 721 | Hunt Museum | Limerick | Not live | Blocked |  |  |  | bot protection (Cloudflare challenge) |
| 722 | Aboa Vetus Ars Nova | Turku | Not live | Not available |  |  |  | no collection online: nothing found |
| 723 | Idemitsu Museum of Arts | Marunouchi | Not live | Not available |  |  |  | no collection online: nothing found |
| 724 | Artium Museum | Vitoria-Gasteiz | Not live | Not available |  |  |  | no collection online: nothing found |
| 725 | Medellín Museum of Modern Art | Medellín | Live | Museum's own site | 2,322 | 2,322 | Yes | every work with a photo (about 3,000 work pages; 2,322 with photos) |
| 726 | MAMCO | Geneva | Live | Museum's own site | 1,477 | 1,477 | Capped | 1,500 of about 3,970 works (robots.txt crawl delay) |
| 727 | Adachi Museum of Art | Yasugi | Not live | Not available |  |  |  | no collection online: artist pages only |
| 728 | Iwate Museum of Art | Morioka | Not live | Site down |  |  |  | site down or not answering: times out (maybe blocked outside Japan); Wikidata has only 1 work with an image (the minimum is 20) |
| 729 | Abegg foundation | Riggisberg | Not live | Blocked |  |  |  | robots.txt says no: only Googlebot allowed; Wikidata has only 3 works with an image (the minimum is 20) |
| 730 | Sammlung Goetz | Munich | Live | Museum's own site | 1,017 | 1,017 | Yes | every work with a photo in its online collection (no display status) |
| 731 | Museum Yamato Bunkakan | Nara | Not live | Not available |  |  |  | nothing to download: only a PDF list; Wikidata has only 3 works with an image (the minimum is 20) |
| 732 | Mitsubishi Ichigokan Museum | Marunouchi | Live | Museum's own site | 797 | 797 | Yes | every work with an image in that source |
| 733 | Toyota Municipal Museum of Art | Toyota | Live | Museum's own site | 864 | 864 | Yes | every work with a photo in its online collection (no display status) |
| 734 | Aberdeen Art Gallery | Aberdeen City | Not live | Site down |  |  |  | site down or not answering: eMuseum doesn't answer. Retry; Wikidata has only 5 works with an image (the minimum is 20) |
| 735 | Kansong Art Museum | Seoul | Not live | Not available |  |  |  | no collection online: nothing found |
| 736 | Boris Georgiev City Art Gallery | Varna | Not live | Not available |  |  |  | no collection online: nothing found |
| 737 | Ho-Am Art Museum | Yongin | Not live | Not available |  |  |  | no collection online: nothing found |
| 738 | Museum of Asian art of Corfu | Corfu | Not live | Not available |  |  |  | no collection online: selected objects by theme only |
| 739 | Art & History Museum | Brussels | Not live | Held or deferred |  |  |  | deferred: doable but fiddly: Carmentis, the old stateful eMuseumPlus app; Wikidata has only 2 works with an image (the minimum is 20) |
| 740 | Sara Hildén Art Museum | Tampere | Not live | Not available |  |  |  | no collection online: no online catalogue found |
| 741 | Museum of Modern and Contemporary Art in Nusantara | Jakarta | Not live | Not available |  |  |  | no collection online: no collection pages linked from site |
| 742 | National Museum of Decorative Arts | Madrid | Not live | Site down |  |  |  | site down or not answering: CER.ES. Retry; Wikidata has only 4 works with an image (the minimum is 20) |
| 743 | Fine Art and Ceramic Museum | West Jakarta | Not live | Not available |  |  |  | no collection online: nothing found |
| 744 | Daejeon Museum of Art | Daejeon | Not live | Not available |  |  |  | no collection online: nothing found |
| 745 | Ilmin Museum of Art | Sejong-daero | Not live | Not available |  |  |  | no collection online: nothing found |
| 746 | Museo de Arte Moderno y Contemporáneo de Santander y Cantabria | Santander | Not live | Not available |  |  |  | nothing to download: artist pages without work images; Wikidata has only 2 works with an image (the minimum is 20) |
| 747 | Hoki Museum | Chiba | Not live | Not available |  |  |  | no collection online: exhibitions only |
| 748 | Juan Manuel Blanes Museum | Montevideo | Not live | Not available |  |  |  | no collection online: nothing found |
| 749 | Power Station of Art | Shanghai | Not live | Not available |  |  |  | no collection online: nothing found / Google Arts only |
| 750 | Bauhaus Museum, Weimar | Weimar | Not live | Blocked |  |  |  | robots.txt says no: images: robots.txt allows only Google |
| 751 | Noguchi Museum | New York City | Live | Museum's own site; Licensing | 462 | 462 | Yes | every work with a photo in its online collection (no display status); its terms reserve copyright and ask for written permission to download (STATUS.md) |
| 752 | Museum Kunst der Westküste | Alkersum | Not live | Held or deferred |  |  |  | held for your call: zetcom, same; Wikidata has only 11 works with an image (the minimum is 20) |
| 753 | Studio Museum in Harlem | New York City | Live | Museum's own site | 1,897 | 1,897 | Yes | every work with a photo in its online collection (no display status) |
| 754 | Fine Arts Zanabazar Museum | Ulaanbaatar | Not live | Not available |  |  |  | no collection online: nothing found |
| 755 | Musée des Beaux-Arts de Dijon | Dijon | Live | Wikimedia | 467 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 756 | West Bund Museum | Shanghai | Not live | Not available |  |  |  | no collection online: nothing found |
| 757 | Musée Gustave Moreau | Paris | Live | Shared catalogue | 2,991 | 2,991 | Capped | 3,000 of 7,349 works with images |
| 758 | musée d'art moderne et d'art contemporain de Nice | Nice | Live | Museum's own site | 948 | 948 | Yes | every work with an image in that source |
| 759 | Musée Nissim de Camondo | Paris | Not live | Blocked |  |  |  | robots.txt says no: collections.madparis.fr disallows everything; Wikidata has only 8 works with an image (the minimum is 20) |
| 760 | Gallen-Kallela Museum | Espoo | Live | Wikimedia | 35 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 761 | Eli and Edythe Broad Art Museum | East Lansing | Not live | Blocked |  |  |  | bot protection: Imperva Incapsula challenge on every URL, robots.txt included (agent 6) |
| 762 | Turku Art Museum | Turku | Not live | Not available |  |  |  | no collection online: nothing found |
| 763 | M HKA - Museum van Hedendaagse Kunst Antwerpen | Antwerp | Not live | Held or deferred |  |  |  | deferred: doable but fiddly: Axiell portal needs a POSTed search session |
| 764 | Pio Monte della Misericordia | Naples | Not live | Not available |  |  |  | no collection online: only ~9 works listed |
| 765 | Turin Civic Gallery of Modern and Contemporary Art | Turin | Not live | Needs key or token |  |  |  | needs a key or token: same; Wikidata has only 16 works with an image (the minimum is 20) |
| 766 | National Museum of Modern Art | Zagreb | Live | Wikimedia | 24 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 767 | MuMa Museum of modern art André Malraux | Le Havre | Live | Wikimedia | 122 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 768 | Museo Civico d'Arte Antica | Turin | Not live | Needs key or token |  |  |  | needs a key or token: Torino Musei catalogue pages through an encrypted token in the page script; Wikidata has only 15 works with an image (the minimum is 20) |
| 769 | Memorial Art Gallery | Rochester | Live | Wikimedia | 40 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 770 | Galleria Estense | Modena | Live | Wikimedia | 74 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 771 | Musée Cernuschi | Paris | Not live | Not available |  |  |  | nothing to download: Paris Musées shows only 5 of its displayed works with images |
| 772 | musée d'Art contemporain du Val-de-Marne | Vitry-sur-Seine | Live | Museum's own site | 1,551 | 1,551 | Yes | every work with an image in that source |
| 773 | Pinacoteca Giovanni e Marella Agnelli | Turin | Not live | Blocked |  |  |  | bot protection (403 to our User-Agent, even for robots.txt); Wikidata has only 13 works with an image (the minimum is 20) |
| 774 | Galleria Nazionale delle Marche | Urbino | Live | Wikimedia | 52 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 775 | Montgomery Museum of Fine Arts | Alabama | Live | Museum's own site | 26 | 26 | Yes | every work on view with an image |
| 776 | Casa Buonarroti | Florence | Live | Wikimedia | 20 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 777 | WAM Museum of Contemporary Art | Turku | Not live | Not available |  |  |  | no collection online: nothing found |
| 778 | HAM Helsinki Art Museum | Helsinki | Live | Wikimedia | 39 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 779 | Musée des Beaux-Arts de Rennes | Rennes | Live | Wikimedia | 197 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 780 | Galleria Spada | Rome | Not live | Not available |  |  |  | no collection online: nothing found |
| 781 | Museum Catharijneconvent | Utrecht | Live | Wikimedia | 211 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 782 | Museum of Decorative Arts in Prague | Prague | Live | Museum's own site | 3,000 | 3,000 | Capped | 3,000 of about 7,600 records |
| 783 | M Leuven | Leuven | Live | Wikimedia | 264 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 784 | New Britain Museum of American Art | New Britain | Live | Wikimedia | 294 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 785 | Westphalian State Museum of Art and Cultural History | Münster | Live | Wikimedia | 217 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 786 | Gallery Oldham | Oldham | Live | Wikimedia | 183 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 787 | Museum Bredius | The Hague | Live | Wikimedia | 80 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 788 | Phoenix Art Museum | Phoenix | Live | Wikimedia | 78 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 789 | Trondheim  art museum | Trondheim | Live | Wikimedia | 127 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 790 | Museum Georg Schäfer | Schweinfurt | Live | Wikimedia | 78 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 791 | Menil Collection | Houston | Not live | Blocked |  |  |  | bot protection (Cloudflare challenge); Wikidata has only 6 works with an image (the minimum is 20) |
| 792 | Kunsthalle Kiel | Kiel | Live | Wikimedia | 36 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 793 | Kunstmuseum Solothurn | Solothurn | Live | Wikimedia | 20 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 794 | Museo Provincial de Bellas Artes | Granada | Live | Wikimedia | 34 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 795 | Philbrook Museum of Art | Tulsa | Live | Wikimedia | 30 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 796 | Eskenazi Museum of Art | Indiana | Not live | Not available |  |  |  | nothing to download: 907 of the 914 works on view show a placeholder instead of a photo; Wikidata has only 15 works with an image (the minimum is 20) |
| 797 | August Kestner Museum | Hanover | Live | Shared catalogue | 1,477 | 1,477 | Yes | every work with an image in that source |
| 798 | The Museum of Art, Kōchi | Kōchi-shi | Live | Museum's own site | 717 | 717 | Yes | every work with an image in that source |
| 799 | Des Moines Art Center | Des Moines | Not live | Blocked |  |  |  | bot protection (Cloudflare challenge): eMuseum; Wikidata has only 14 works with an image (the minimum is 20) |
| 800 | Gallery Prince Willem V | The Hague | Not live | Blocked |  |  |  | bot protection (Cloudflare challenge): Mauritshuis site; Wikidata has only 3 works with an image (the minimum is 20) |
| 801 | Shimane Art Museum | Matsue | Live | Museum's own site | 1,500 | 1,500 | Capped | 1,500 of 3,900 works with images |
| 802 | Lehmbruck Museum | Duisburg | Not live | Not available |  |  |  | no collection online: no online database found |
| 803 | Osthaus-Museum Hagen | Hagen | Not live | Site down |  |  |  | site down or not answering: times out. Retry; Wikidata has only 12 works with an image (the minimum is 20) |
| 804 | Tampere Art Museum | Tampere | Not live | Blocked |  |  |  | bot protection (Cloudflare challenge): Finna API; Wikidata has only 15 works with an image (the minimum is 20) |
| 805 | El Museo del Barrio | New York City | Not live | Not available |  |  |  | no collection online: nothing found |
| 806 | Museum of Contemporary Art Helga de Alvear | Cáceres | Not live | Blocked |  |  |  | bot protection (403 to our User-Agent, even for robots.txt) |
| 807 | Artipelag | Stockholm (Värmdö) | Not live | Not available |  |  |  | no collection online: no database found |
| 808 | Itsuō Art Museum | Ikeda | Not live | Not available |  |  |  | no collection online: category pages, no database |
| 809 | Yamagata Museum of Art | Yamagata | Not live | Not available |  |  |  | no collection online: no database found |
| 810 | Polish Sculpture Centre | Gmina Orońsko | Not live | Not available |  |  |  | no collection online: nothing found |
| 811 | Museum of Modern Art, Kamakura & Hayama | Hayama | Live | Museum's own site | 2,935 | 2,935 | Yes | every record with an image (about 2,985) |
| 812 | Dia Beacon | New York | Not live | Blocked |  |  |  | bot protection (Cloudflare challenge) |
| 813 | Ara Sargsyan and Hakob Kojoyan house museum | Yerevan | Not live | Not available |  |  |  | no collection online: nothing found |
| 814 | Tainan Art Museum | Tainan | Not live | Held or deferred |  |  |  | deferred: doable but fiddly: same portal |
| 815 | Sompo Museum of Art | Nishi-Shinjuku | Live | Museum's own site | 409 | 409 | Yes | every work with an image in that source |
| 816 | Isfahan Museum of Contemporary Art | Isfahan | Not live | Not available |  |  |  | no collection online: nothing found |
| 817 | Rwesero Art Museum | Nyanza | Not live | Not available |  |  |  | no collection online: nothing found |
| 818 | Belvedere 21 | Vienna | Not live | Blocked |  |  |  | bot protection: bot check |
| 819 | Neues Museum Weimar | Weimar | Not live | Blocked |  |  |  | robots.txt says no: same; Wikidata has only 4 works with an image (the minimum is 20) |
| 820 | Elgiz Museum of Contemporary Art | Istanbul | Not live | Not available |  |  |  | no collection online: nothing found |
| 821 | Gardiner Museum | Ontario | In progress | Still downloading |  |  | In progress | emuseum.py is downloading its images |
| 822 | Museum of Contemporary Art Metelkova | Ljubljana | Live | Museum's own site | 193 | 193 | Yes | every work with a photo in its online collection (no display status) |
| 823 | International Museum of the Baroque | Puebla | Not live | Not available |  |  |  | no collection online: nothing found |
| 824 | Gotoh Museum | Kaminoge | Not live | Not available |  |  |  | no collection online: highlights only |
| 825 | Moco Museum | Amsterdam | Not live | Not available |  |  |  | no collection online: nothing found |
| 826 | Szolnok gallery | Szolnok | Not live | Not available |  |  |  | no collection online: nothing found |
| 827 | Institute of Contemporary Art, Boston | Boston | Live | Museum's own site | 322 | 322 | Yes | every work with a photo in its online collection (no display status) |
| 828 | Nordic Watercolour Museum | Tjörn | Not live | Not available |  |  |  | no collection online: no permanent display |
| 829 | Basil & Elise Goulandris Foundation Museum, Athens | Athens | Not live | Blocked |  |  |  | bot protection (403 to our User-Agent, even for robots.txt) |
| 830 | mudac - Cantonal Museum of Design and Contemporary Applied Arts | Lausanne | Not live | Not available |  |  |  | no collection online: collection descriptions only |
| 831 | Yamatane Museum of Art | Hiroo | Not live | Not available |  |  |  | no collection online: highlights only (12 works) |
| 832 | Ishikawa Prefectural Museum of Art | Kanazawa | Not live | Site down |  |  |  | site down or not answering: collection search under maintenance. Retry; Wikidata has only 1 work with an image (the minimum is 20) |
| 833 | Ōtsuka Museum of Art | Naruto | Not live | Not available |  |  |  | no collection online: no collection search found |
| 834 | Paula Modersohn-Becker Museum | Berlin | Not live | Not available |  |  |  | no collection online: no database found |
| 835 | The Mondriaan House | Amersfoort | Not live | Not available |  |  |  | no collection online: partial Axiell, unclear size |
| 836 | Galicia Contemporary Art Center | Santiago de Compostela | Not live | Not available |  |  |  | nothing to download: the works list is text only |
| 837 | North Miami Museum of Contemporary Art | North Miami | Not live | Not available |  |  |  | no collection online: only ~39 works listed |
| 838 | Pretoria Art Museum | Pretoria | Not live | Not available |  |  |  | no collection online: nothing found |
| 839 | Es Baluard | Palma | Live | Museum's own site | 574 | 574 | Yes | every work with a photo in its online collection (no display status) |
| 840 | Museum of Arts and Crafts | Zagreb | Not live | Not available |  |  |  | no collection online: collection-level pages only |
| 841 | Affandi Museum | Yogyakarta | Not live | Not available |  |  |  | no collection online: nothing found |
| 842 | Ludwig Forum für Internationale Kunst | Aachen | Not live | Not available |  |  |  | no collection online: nothing found |
| 843 | Art Gallery of Nova Scotia | Halifax | Not live | Held or deferred |  |  |  | deferred: doable but fiddly: portal works only through ASP.NET postbacks; Wikidata has only 8 works with an image (the minimum is 20) |
| 844 | Institute of Russian Realist Art | Moscow | Not live | Not available |  |  |  | no collection online: nothing found |
| 845 | Kaliningrad Oblast Museum of Fine Arts | Kaliningrad | Not live | Site down |  |  |  | site down or not answering: Goskatalog; Wikidata has only 3 works with an image (the minimum is 20) |
| 846 | Erarta | Saint Petersburg | Live | Museum's own site | 349 | 349 | Yes | every work with a photo in its online collection (no display status) |
| 847 | Okayama Prefectural Museum of Art | Okayama | In progress | Still downloading |  |  | In progress | jmapps.py queue, about a day in all |
| 848 | Cygnaeus Gallery | Helsinki | Not live | Not available |  |  |  | no collection online: not confirmed; ~200 works, not in Finnish National Gallery |
| 849 | Horim Museum | Sillim-dong | Not live | Not available |  |  |  | no collection online: nothing found |
| 850 | Leeum, Samsung Museum of Art | Seoul | Not live | Not available |  |  |  | no collection online: nothing found |
| 851 | Fukushima Prefectural Museum of Art | Fukushima | Not live | Blocked |  |  |  | bot protection (403 to our User-Agent, even for robots.txt); Wikidata has only 2 works with an image (the minimum is 20) |
| 852 | Meiji Memorial Picture Gallery | Kasumigaoka | Not live | Not available |  |  |  | no collection online: no catalogue found |
| 853 | Massachusetts Museum of Contemporary Art | Massachusetts | Not live | Not available |  |  |  | no collection online: no collection database |
| 854 | Royal Collections Gallery | Madrid | Live | Museum's own site | 321 | 321 | Yes | every work with a photo in its online collection (no display status) |
| 855 | Bahia Museum of Art | Salvador | Not live | Not available |  |  |  | no collection online: nothing found |
| 856 | Latvian Museum of Decorative Arts and Design | Riga | Not live | Not available |  |  |  | no collection online: collection descriptions only |
| 857 | Japan Ukiyo-e Museum | Matsumoto | Not live | Not available |  |  |  | no collection online: nothing found |
| 858 | Jesús Soto Museum of Modern Art | Ciudad Bolívar | Not live | Not available |  |  |  | no collection online: room descriptions only |
| 859 | Photo Elysée | Lausanne | Not live | Not available |  |  |  | no collection online: nothing found |
| 860 | Museo de Arte Contemporáneo de Monterrey | Monterrey | Not live | Not available |  |  |  | no collection online: exhibitions only |
| 861 | Museum Küppersmühle | Duisburg | Not live | Not available |  |  |  | no collection online: no database found |
| 862 | State Art Museum of Adjara | Batumi | Not live | Not available |  |  |  | no collection online: nothing found |
| 863 | Museum of Asian Art | Kuala Lumpur | Not live | Not available |  |  |  | no collection online: nothing found |
| 864 | Seattle Asian Art Museum | Seattle | Not live | Blocked |  |  |  | bot protection (Cloudflare challenge): Seattle Art Museum's eMuseum |
| 865 | Nasher Sculpture Center | Dallas | Not live | Blocked |  |  |  | robots.txt says no: the collection is a script app under a disallowed path; Wikidata has only 2 works with an image (the minimum is 20) |
| 866 | National Museum of Ceramics and Sumptuary Arts González Martí | Valencia | Not live | Site down |  |  |  | site down or not answering: CER.ES. Retry; Wikidata has only 1 work with an image (the minimum is 20) |
| 867 | Neues Museum Nürnberg | Nuremberg | Not live | Not available |  |  |  | no collection online: nothing found |
| 868 | Museum Ostwall | Dortmund | Not live | Not available |  |  |  | no collection online: nothing found |
| 869 | Theocharakis Foundation | Athens | Live | Shared catalogue; Licensing | 2,567 | 2,567 | Yes | every work with a photo in its online collection (no display status); rights unclear: SearchCulture says CC BY-SA, the foundation's terms allow only private or research use, and Papaloukas is in copyright until the end of 2027 (your call) |
| 870 | Contemporary Art Museum of Estonia | Tallinn | Not live | Not available |  |  |  | no collection online: nothing found |
| 871 | Mohammed VI Museum of Modern and Contemporary Art | Rabat | Not live | Not available |  |  |  | no collection online: nothing found |
| 872 | Hillwood Estate, Museum & Gardens | Washington, D.C. | Not live | Blocked |  |  |  | robots.txt turns away AI crawlers: also sets ai-train=no; Wikidata has only 8 works with an image (the minimum is 20) |
| 873 | Museum of Antioquia | Medellín | Not live | Not available |  |  |  | no collection online: nothing found |
| 874 | V. V. Vereshchagin Mykolaiv Art Museum | Mykolaiv | Not live | Not available |  |  |  | no collection online: nothing found |
| 875 | Museum of Modern Egyptian Art | Cairo | Not live | Not available |  |  |  | no collection online: nothing found |
| 876 | Mordovian Erzia Museum of Visual Arts | Saransk | Not live | Site down |  |  |  | site down or not answering: Goskatalog; Wikidata has only 1 work with an image (the minimum is 20) |
| 877 | National Museum Soares dos Reis | Porto | Live | Wikimedia | 90 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 878 | Museum Kampa | Prague | Not live | Not available |  |  |  | no collection online: no searchable database found |
| 879 | Musée Réattu | Arles | Live | Wikimedia | 24 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 880 | Cobra Museum | Amstelveen | Not live | Not available |  |  |  | no collection online: nothing found |
| 881 | Pérez Art Museum Miami | Florida | Not live | Blocked |  |  |  | bot protection (Cloudflare challenge) |
| 882 | Musée des Arts décoratifs de Strasbourg | Strasbourg | Not live | Blocked |  |  |  | robots.txt says no: disallows everything; Wikidata has only 2 works with an image (the minimum is 20) |
| 883 | Civic Museums of Padua | Padua | Not live | Blocked |  |  |  | the image server started answering with a web page instead of images (bot protection?); padova.py stopped mid-download; Wikidata has only 15 works with an image (the minimum is 20) |
| 884 | Sergei Parajanov Museum | Yerevan | Not live | Not available |  |  |  | no collection online: nothing found |
| 885 | Musée des Beaux-Arts de Caen | Caen | Live | Wikimedia | 88 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 886 | National Gallery of Umbria | Perugia | Live | Wikimedia | 52 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 887 | Matisse Museum | Le Cateau-Cambrésis | Live | Shared catalogue | 401 | 401 | Yes | every work with an image in that source |
| 888 | Musée des Beaux-Arts de Tours | Tours | Live | Wikimedia | 114 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 889 | Museo d'arte contemporanea del castello di Rivoli | Rivoli | Live | Museum's own site | 845 | 845 | Yes | every work with a photo in its online collection (no display status) |
| 890 | CAPC musée d'art contemporain de Bordeaux | Bordeaux | Not live | Not available |  |  |  | no collection online: nothing found |
| 891 | Skissernas Museum – Museum of Artistic Process and Public Art | Lund | Not live | Needs key or token |  |  |  | needs a key or token: works load through a per-page security code (WordPress nonce) |
| 892 | Musée Bonnat-Helleu | Bayonne | Live | Wikimedia | 98 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 893 | Musée Fesch | Ajaccio | Live | Wikimedia | 136 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 894 | Herbert F. Johnson Museum of Art | Ithaca | Live | Wikimedia | 56 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 895 | Pera Museum | Istanbul | Live | Wikimedia | 60 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 896 | Bornholm Art Museum | Bornholm | Live | Shared catalogue | 2,067 | 2,067 | Yes | every work with an image in that source |
| 897 | Abteiberg Museum | Mönchengladbach | Not live | Not available |  |  |  | nothing to download: no collection database; Wikidata has only 2 works with an image (the minimum is 20) |
| 898 | Duomo di Milano Museum | Milan | Not live | Not available |  |  |  | nothing to download: no online collection; Wikidata has only 1 work with an image (the minimum is 20) |
| 899 | musée des années trente | Boulogne-Billancourt | Live | Museum's own site | 2,399 | 1,611 | Yes | every work with a photo in its online collection (no display status) |
| 900 | Grand Rapids Art Museum | Michigan | Not live | Not available |  |  |  | no collection online: highlights only |
| 901 | Musée des Beaux-Arts de Quimper | Quimper | Live | Wikimedia | 170 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 902 | Croatian Museum of Naïve Art | Zagreb | Not live | Not available |  |  |  | no collection online: nothing found |
| 903 | Musée des Beaux-Arts Jules Chéret | Nice | Live | Wikimedia | 23 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 904 | Wolverhampton Art Gallery | Wolverhampton | Live | Wikimedia | 452 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 905 | Musée d'art contemporain de Montréal | Montreal | Not live | Blocked |  |  |  | bot protection (Cloudflare challenge) |
| 906 | Palazzo Zevallos Stigliano | Naples | Not live | Not available |  |  |  | no collection online: nothing found |
| 907 | Musée d'Ennery | Paris | Not live | Not available |  |  |  | nothing to download: not in Joconde; no other online collection |
| 908 | Guildhall Art Gallery | London | Live | Wikimedia | 577 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 909 | Mu.ZEE - Kunstmuseum aan Zee | Ostend | Live | Wikimedia | 142 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 910 | Brandywine Museum of Art | Chadds Ford Township | Not live | Blocked |  |  |  | bot protection (Cloudflare challenge): eMuseum; Wikidata has only 5 works with an image (the minimum is 20) |
| 911 | Museum van Bommel van Dam | Venlo | Live | Museum's own site | 3,000 | 3,000 | Capped | paintings and sculpture, then drawings, stopped at 3,000 |
| 912 | Kettle's Yard | Cambridge | Not live | Blocked |  |  |  | bot protection (Cloudflare challenge): Art UK. Its own site's TLS certificate doesn't match its host name; Wikidata has only 3 works with an image (the minimum is 20) |
| 913 | Middlesbrough Institute of Modern Art | Middlesbrough | Live | Wikimedia | 38 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 914 | Sainsbury Centre | Norwich | Live | Museum's own site | 470 | 470 | Yes | every work on view with an image |
| 915 | Yekaterinburg Museum of Fine Arts | Yekaterinburg | Live | Wikimedia | 142 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 916 | Gemäldegalerie Alte Meister | Kassel | Live | Wikimedia | 103 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 917 | William Morris Gallery | Walthamstow | Live | Wikimedia | 61 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 918 | Smith College Museum of Art | Northampton | Live | Wikimedia | 42 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 919 | McManus Gallery | Dundee City | Live | Wikimedia | 27 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 920 | Drammens Museum | Drammen | Not live | Needs key or token |  |  |  | needs a key or token: DigitaltMuseum API: free key you could register for; Wikidata has only 13 works with an image (the minimum is 20) |
| 921 | São Paulo Museum of Sacred Art | São Paulo | Live | Wikimedia | 43 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 922 | Chabot Museum | Rotterdam | Live | Wikimedia | 42 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 923 | The Museum of Fine Arts, Gifu | Gifu | Live | Wikimedia | 27 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 924 | Mead Art Museum | Amherst | Live | Wikimedia | 25 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 925 | University of Michigan Museum of Art | Michigan | Live | Wikimedia | 25 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 926 | Hokkaido Museum of Modern Art | Sapporo | Live | Wikimedia | 24 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 927 | Cau Ferrat Museum | Sitges | Not live | Not available |  |  |  | no collection online: highlights only |
| 928 | Scharf-Gerstenberg Collection | Berlin | Not live | Not available |  |  |  | nothing to download: SMB's Nationalgalerie records don't say which site a work belongs to |
| 929 | Haggin Museum | Stockton | Not live | Blocked |  |  |  | robots.txt turns away AI crawlers: also sets Content-Signal ai-train=no; Wikidata has only 19 works with an image (the minimum is 20) |
| 930 | Schnütgen Museum | Cologne | Live | Wikimedia | 30 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 931 | Shizuoka Prefectural Museum of Art | Shizuoka | In progress | Still downloading |  |  | In progress | jmapps.py queue, about a day in all |
| 932 | Samara Art Museum | Samara | Live | Wikimedia | 28 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 933 | Anchers Hus | Skagen | Live | Wikimedia | 27 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 934 | Portland Museum of Art | Portland | Live | Wikimedia | 28 |  | Partial | Wikidata only: paintings and sculptures with a free Commons image. The museum's own catalogue wasn't downloaded, and its size isn't recorded |
| 935 | Kagoshima City Museum of Art | Kagoshima | Live | Museum's own site | 19 | 19 | Partial | the main works the museum shows online (small photos) |
| 936 | Gallery of Aslamazyan sisters | Gyumri | Not live | Not available |  |  |  | no collection online: nothing found |
| 937 | Aguascalientes Museum | Aguascalientes City | Not live | Not available |  |  |  | no collection online: nothing found |
| 938 | Setagaya Art Museum | Tokyo | Not live | Not available |  |  |  | nothing to download: about 12 highlight works |
| 939 | Cummer Museum of Art and Gardens | Florida | Not live | Not available |  |  |  | nothing to download: collection overview pages only; Wikidata has only 12 works with an image (the minimum is 20) |
| 940 | Kalmar konstmuseum | Kalmar | Not live | Needs key or token |  |  |  | needs a key or token: DigitaltMuseum API |
| 941 | Museo de la Secretaría de Hacienda y Crédito Público | Cuauhtémoc | Not live | Not available |  |  |  | no collection online: nothing found |
| 942 | Masaki Art Museum | Tadaoka | Not live | Not available |  |  |  | no collection online: highlights only |
| 943 | Yuki Museum of Art | Osaka | Not live | Not available |  |  |  | no collection online: nothing found |
| 944 | Tanabe Art Museum | Matsue | Not live | Not available |  |  |  | no collection online: nothing found |
| 945 | Wajima Museum of Urushi Art | Wajima | Not live | Not available |  |  |  | no collection online: nothing found |
| 946 | The Museum of Modern Art, Gunma | Takasaki | Not live | Not available |  |  |  | no collection online: nothing found |
| 947 | Nomura Art Museum | Kyoto | Not live | Not available |  |  |  | no collection online: nothing found |
| 948 | Chiba Prefectural Museum of Art | Chūōkō | Live | Museum's own site | 100 | 100 | Partial | the 100 selected works the museum shows online |
| 949 | Miyagi Museum of Art | Sendai | In progress | Still downloading |  |  | In progress | jmapps.py queue, about a day in all |
| 950 | Akita Museum of Art | Akita | Not live | Not available |  |  |  | no collection online: nothing found |
| 951 | Japon Louvre Sculpture Museum | Tsu | Not live | Not available |  |  |  | no collection online: nothing found |
| 952 | Towada Art Center | Towada | Not live | Not available |  |  |  | no collection online: nothing found |
| 953 | Kunstsilo | Kristiansand | Not live | Not available |  |  |  | no collection online: highlights only |
| 954 | Vejen Art Museum | Vejen | Live | Shared catalogue | 2,896 | 2,896 | Yes | every work with an image in that source |
| 955 | Museum of Modern and Contemporary Art | Rijeka | Live | Museum's own site | 121 | 121 | Partial | the works shown on its collection pages |
| 956 | Macau Museum of Art | Macau | Live | Museum's own site | 356 | 356 | Yes | every work with a photo in its online collection (no display status) |
| 957 | Georgia O'Keeffe Museum | Santa Fe | In progress | Still downloading |  |  | In progress | okeeffe.py is scanning the museum's Linked Art files, then images (agent 6) |
| 958 | Akureyri Art Museum | Akureyri | Not live | Not available |  |  |  | no collection online: nothing found |
| 959 | Museo Torres García | Montevideo | Not live | Not available |  |  |  | no collection online: nothing found |
| 960 | Can Framis Museum | El Parc i la Llacuna del Poblenou | Not live | Not available |  |  |  | no collection online: highlights only |
| 961 | Museo Colonial | Santiago | Not live | Not available |  |  |  | no collection online: nothing found |
| 962 | Nagi Museum of Contemporary Art | Nagi | Not live | Not available |  |  |  | no collection online: nothing found |
| 963 | Museo Dolores Olmedo | Xochimilco | Not live | Not available |  |  |  | no collection online: nothing found |
| 964 | Sumida Hokusai Museum | Kamezawa | Not live | Not available |  |  |  | no collection online: nothing found |
| 965 | Kunstmuseum Wolfsburg | Wolfsburg | Live | Museum's own site | 214 | 214 | Partial | 214 of 276 works: 62 images answer 404 |
| 966 | Museum of Art Fort Lauderdale | Fort Lauderdale | Live | Museum's own site | 2,989 | 2,989 | Capped | stopped at 3,000 |
| 967 | Sharjah Art Museum | Sharjah | Not live | Not available |  |  |  | no collection online: nothing found |
| 968 | European Museum of Modern Art | Barcelona | Not live | Not available |  |  |  | no collection online: nothing found |
| 969 | Museum & Art Gallery of the Northern Territory | Darwin | Not live | Not available |  |  |  | no collection online: nothing found |
| 970 | Zambaccian Museum | Bucharest | Not live | Not available |  |  |  | no collection online: nothing found |
| 971 | Long Museum | Shanghai | Live | Museum's own site | 53 | 53 | Partial | the works the museum shows online |
| 972 | Kunsthalle Rostock | Rostock | Not live | Not available |  |  |  | nothing to download: only 9 works with images |
| 973 | Otto-Dix-Haus | Gera | Not live | Not available |  |  |  | no collection online: nothing found |
| 974 | National Gallery of Modern Art | Lagos | Not live | Not available |  |  |  | no collection online: nothing found |
| 975 | Kirpilä Art Collection | Helsinki | Not live | Not available |  |  |  | no collection online: nothing found |
| 976 | Musée Jenisch | Vevey | Not live | Held or deferred |  |  |  | held for your call: zetcom, same; Wikidata has only 6 works with an image (the minimum is 20) |
| 977 | Jacques Marchais Museum of Tibetan Art | New York City | Not live | Not available |  |  |  | no collection online: nothing found |
| 978 | Fundación NMAC | Vejer de la Frontera | Not live | Not available |  |  |  | no collection online: nothing found |
| 979 | Musée de la sculpture en plein air | Paris | Not live | Not available |  |  |  | no collection online: nothing found |
| 980 | Storm King Art Center | New York | Not live | Blocked |  |  |  | bot protection (Other firewalls and checks): reCAPTCHA; Wikidata has only 1 work with an image (the minimum is 20) |
| 981 | Tochigi Prefectural Museum of Fine Arts | Utsunomiya | Live | Museum's own site | 93 | 93 | Partial | the works the museum shows online |
| 982 | Bahruz Kangarli Museum | Nakhchivan | Not live | Not available |  |  |  | no collection online: nothing found |
| 983 | John P. Schaefer Center for Creative Photography | Tucson | Live | Museum's own site; Held or deferred | 3,000 | 3,000 | Capped | up to 15 prints per photographer, 3,000 in all; Held (your call, 2026-11-26): the uncapped rerun isn't started. Without the cap it's about 60,000 prints, a ~3.6 GB pack, ~38 GB of disk (full-size images) and ~2 days; paging past 1,000 prints per photographer is untested. ccp.py is already edited for it |
| 984 | Aargau house of art | Aarau | Live | Museum's own site | 969 | 927 | Yes | every work with a photo in its online collection (no display status) |
| 985 | Museo de Escultura al Aire Libre de Alcalá de Henares | Alcalá de Henares | Not live | Not available |  |  |  | no collection online: nothing found |
| 986 | Museum of Colonial Art | Bogotá | Not live | Site down |  |  |  | site down or not answering: national portal doesn't resolve; Wikidata has only 9 works with an image (the minimum is 20) |
| 987 | Istanbul Contemporary Art Museum | Istanbul | Not live | Not available |  |  |  | no collection online: nothing found |
| 988 | Museum of Contemporary Art Shanghai | Shanghai | Not live | Not available |  |  |  | no collection online: nothing found |
| 989 | Okura Museum of Art | Toranomon | Not live | Not available |  |  |  | no collection online: nothing found |
| 990 | National Art Gallery | Kuala Lumpur | Not live | Not available |  |  |  | no collection online: nothing found |
| 991 | Museo Tamayo Arte Contemporáneo | Miguel Hidalgo | Live | Museum's own site | 783 | 783 | Yes | every work with a photo in its online collection (no display status) |
| 992 | Centro de Arte Contemporáneo de Málaga | Málaga | Not live | Not available |  |  |  | no collection online: nothing found |
| 993 | Florina Museum of Modern Art | Florina | Live | Museum's own site | 531 | 531 | Yes | every work with a photo in its online collection (no display status) |
| 994 | Museo Municipal de Bellas Artes de Santa Cruz de Tenerife | Santa Cruz de Tenerife | Not live | Not available |  |  |  | no collection online: nothing found |
| 995 | Museum Geelvinck-Hinlopen | Amsterdam | Not live | Not available |  |  |  | no collection online: nothing found |
| 996 | Stieglitz Museum of Applied Arts | Saint Petersburg | Not live | Site down |  |  |  | site down or not answering: Goskatalog |
| 997 | Museum of Russian Art | New Jersey | Not live | Blocked |  |  |  | bot protection (403 to our User-Agent, even for robots.txt): eMuseum |
| 998 | Alicante Museum of Contemporary Art | Alicante | Not live | Held or deferred |  |  |  | deferred: doable but fiddly: search is behind Cloudflare; collection pages time out |
| 999 | Beelden aan Zee | The Hague | Not live | Not available |  |  |  | no collection online: highlights only |
| 1000 | Ian Potter Centre | Melbourne | Not live | Blocked |  |  |  | bot protection (403 to our User-Agent, even for robots.txt) |
