# Museums we can't download

*Final update of 2026-11-26, about 08:30, after all four website-downloader agents finished. Their detailed notes are in data/sources/logs/website-downloaders*.md (git-ignored).*

Of the 735 museums in research/museums/top-1000-art-museums.csv that have a collection online, **531 are live** and 204 aren't. This file accounts for all 204:

| | Museums |
|---|---|
| [Bot protection](#bot-protection-43) | 43 |
| [Site down or not answering](#site-down-or-not-answering-29) | 29 |
| [robots.txt says no](#robotstxt-says-no-19) | 19 |
| [Key or token needed](#key-or-token-needed-10) | 10 |
| [Held for your call](#held-for-your-call-9) | 9 |
| [robots.txt turns away AI crawlers](#robotstxt-turns-away-ai-crawlers-8) | 8 |
| [Deferred: doable but fiddly](#deferred-doable-but-fiddly-11) | 11 |
| [Tried on 2026-11-26](#tried-on-2026-11-26-7) (6 now live) | 7 |
| [Blocked earlier](#blocked-earlier-dedicated-downloaders-2026-11-14-to-11-24) and [closed](#closed-5) | 14 |
| [Nothing to download](#nothing-to-download-36) | 36 |
| [Still downloading](#still-downloading-19) | 19 |

The blocked ones (first seven rows) total 129. Most of them have fewer than 20 works with a free image on Wikidata, so the Wikidata fallback doesn't cover them either. The rules we follow: obey robots.txt, and never get around bot protection, CAPTCHAs, logins, or keys and tokens embedded in a site's code.

Numbers in brackets are the museum's rank in the CSV.

## Decisions for you

- **Register for an API key?** DigitaltMuseum (the Scandinavian museums' portal) and Brooklyn Museum have free keys you'd register for. DigitaltMuseum would unlock Drammens Museum and Kalmar konstmuseum, and maybe more. Brooklyn is already live from Wikidata; its key would add more works.
- **zetcom image servers (5 museums) and cookie walls (3 museums).** Downloading from these would mean imitating a browser to get past a block. My recommendation: leave them.
- **LaM, Lille.** Only the first page of each list loads; every later page answers 403. Listing works another way would get around that. My recommendation: leave it.
- **AI-crawler opt-outs (8 museums).** These museums' robots.txt names ClaudeBot or anthropic-ai. My recommendation: respect it.
- **Retry later.** About 12 sites look temporarily down (marked "retry" below).
- **Sukiennice (646) is live, but check how we got it.** Agent 1 found the National Museum in Kraków's collection app (zbiory.mnk.pl) serving a bot-check page. The bottom agent later downloaded 150 works from the separate public API the app uses (api-zbiory.mnk.pl), which has no bot check and no robots.txt. If you'd rather count that as getting around the check, we take it down.
- **Center for Creative Photography (983): held by your choice on 2026-11-26.** It's live with 3,000 prints. When you lifted the caps on the other 47 capped museums, you held this one. Without the cap it's about 60,000 prints, a ~3.6 GB pack, ~38 GB of disk (its images aren't shrunk) and about two days of downloading. Nobody has checked that its search pages past the first 1,000 prints per photographer. ccp.py is already edited for the uncapped run; start it with `python3 -u ccp.py` from tools/sources.

## Bot protection (43)

**Cloudflare challenge (20)**

| Museum | Notes |
|---|---|
| EMMA – Espoo Museum of Modern Art (495) | Finna API (api.finna.fi) |
| Tampere Art Museum (804) | Finna API |
| Weisman Art Museum (433) | eMuseum |
| Des Moines Art Center (799) | eMuseum |
| Brandywine Museum of Art (910) | eMuseum |
| Seattle Asian Art Museum (864) | Seattle Art Museum's eMuseum |
| Kettle's Yard (912) | Art UK. Its own site's TLS certificate doesn't match its host name. |
| Fundació Joan Miró (186) | |
| Scottish National Gallery of Modern Art (333) | |
| Museum of Arts and Design (517) | |
| Winnipeg Art Gallery (554) | robots.txt also turns away ClaudeBot |
| Queensland Art Gallery (582) | collection.qagoma.qld.gov.au |
| Gallery of Modern Art, Brisbane (454) | same site as Queensland Art Gallery |
| King's Gallery, Royal Collection Trust (482) | even robots.txt |
| Musée d'art contemporain de Montréal (905) | |
| Pérez Art Museum Miami (881) | |
| Dia Beacon (812) | |
| Gallery Prince Willem V (800) | Mauritshuis site |
| Menil Collection (791) | |
| Hunt Museum (721) | |

**Other firewalls and checks (12)**

| Museum | Notes |
|---|---|
| MAK Vienna (109) | Sucuri firewall |
| mumok (244) | Sucuri firewall |
| Botero Museum (392) | Radware Bot Manager |
| Jordan National Gallery of Fine Arts (481) | Mod_Security answers 406, even for robots.txt |
| Suntory Museum of Art (608) | Akamai "Access Denied", even for robots.txt |
| Storm King Art Center (980) | reCAPTCHA |
| Medici Chapels (287) | catalogo.cultura.gov.it: proof-of-work page (Anubis) |
| Palazzo Altemps (657) | catalogo.cultura.gov.it: proof-of-work page (Anubis) |
| Albertinum (280) | Dresden SKD: proof-of-work page, and robots.txt turns away Anthropic's crawlers |
| Galerie Neue Meister (315) | Dresden SKD |
| Gemäldegalerie Alte Meister (135) | Dresden SKD |
| Eli and Edythe Broad Art Museum, MSU (761) | Imperva Incapsula challenge on every URL, robots.txt included (2026-11-26) |

**403 to our User-Agent, even for robots.txt (11)**

| Museum | Notes |
|---|---|
| Frederik Meijer Gardens & Sculpture Park (64) | |
| Asian Art Museum of San Francisco (355) | eMuseum; robots.txt also asks for a 30 s crawl delay |
| Norton Museum of Art (428) | CloudFront "Request blocked" |
| Tàpies Museum (620) | |
| National Museum of Contemporary Art, Athens (623) | collection.emst.gr |
| Ian Potter Centre, NGV (1000) | |
| Fukushima Prefectural Museum of Art (851) | |
| Basil & Elise Goulandris Foundation (829) | |
| Museum of Contemporary Art Helga de Alvear (806) | |
| Pinacoteca Agnelli (773) | |
| Museum of Russian Art (997) | eMuseum |

## Site down or not answering (29)

| Museum | Notes |
|---|---|
| Multimedia Art Museum Moscow (228) | goskatalog.ru and opendata.mkrf.ru time out |
| Bashkir State Art Museum (319) | Goskatalog |
| State Museum of Oriental Art (398) | Goskatalog |
| Taganrog Museum of Art (713) | Goskatalog |
| Kaliningrad Museum of Fine Arts (845) | Goskatalog |
| Mordovian Erzia Museum (876) | Goskatalog |
| Stieglitz Museum (996) | Goskatalog |
| Schwarzenberg Palace (501) | National Gallery Prague: collection "temporarily out of service". **Retry.** |
| Trade Fair Palace (580) | National Gallery Prague. **Retry.** |
| Sternberg Palace (613) | National Gallery Prague. **Retry.** |
| Museo de Málaga (441) | CER.ES answers 429 Too Many Requests to every request. **Retry.** |
| National Museum of Ceramics (866) | CER.ES. **Retry.** |
| National Museum of Decorative Arts (742) | CER.ES. **Retry.** |
| Tikotin Museum (351) | Keysoft portal times out |
| Haifa Museum of Art (503) | Keysoft portal times out |
| Aberdeen Art Gallery (734) | eMuseum doesn't answer. **Retry.** |
| Museum of Colonial Art, Bogotá (986) | national portal doesn't resolve |
| Contemporary Art Museum of Caracas (487) | fmn.gob.ve doesn't resolve |
| Museum of Far Eastern Antiquities (180) | resets the connection. **Retry.** |
| National Art Museum of China (198) | namoc.org doesn't resolve from here |
| Walker Art Center (240) | every page redirects to itself |
| Salvador Dalí Museum, St. Petersburg (302) | collection archive times out |
| Osthaus Museum Hagen (803) | times out. **Retry.** |
| Iwate Museum of Art (728) | times out (maybe blocked outside Japan) |
| MOMus–Museum of Modern Art–Costakis Collection (550) | greekstatemuseum.com refuses connections |
| Miyazaki Prefectural Art Museum (479) | its archive shows a "service suspended" notice |
| Okinawa Prefectural Museum & Art Museum (556) | collection search "Under Maintenance". **Retry.** |
| Ishikawa Prefectural Museum of Art (832) | collection search under maintenance. **Retry.** |
| MAC USP, São Paulo (622) | acervo.mac.usp.br times out. **Retry.** |

## robots.txt says no (19)

| Museum | Notes |
|---|---|
| Kumu (92) | digikogu.ekm.ee disallows /static (every image); MuIS disallows /*/* |
| Art Museum of Estonia (128) | same |
| Mikkel Museum (245) | same |
| Tartu Art Museum (129) | MuIS only |
| Palazzo Colonna (661) | bildindex.de |
| Birmingham Museum and Art Gallery (183) | its image system disallows everything |
| Bauhaus Museum Weimar (750) | images: robots.txt allows only Google |
| Neues Museum Weimar (819) | same |
| Museum of Modern Art in Warsaw (348) | every image is on an API host that disallows everything |
| Listasavn Føroya (271) | /upload/, where every image is, is disallowed |
| Andy Warhol Museum (570) | NetX portal allows only Googlebot and Bingbot |
| Musée des Arts décoratifs de Strasbourg (882) | disallows everything |
| Musée Nissim de Camondo (759) | collections.madparis.fr disallows everything |
| Abegg Foundation (729) | only Googlebot allowed |
| Nasher Sculpture Center (865) | the collection is a script app under a disallowed path |
| Museo Moderno, Buenos Aires (431) | disallows everything |
| Lentos Art Museum (604) | sammlung.lentos.at disallows everything |
| Serralves (709) | the collection list comes from a host whose robots.txt disallows everything |
| Colección AMALITA, Buenos Aires (701) | robots.txt answers HTTP 500. The robots.txt standard (RFC 9309) says to treat that as "disallow everything". |

## Key or token needed (10)

| Museum | Notes |
|---|---|
| Kyoto National Museum (230) | ColBase API key embedded in its code |
| Nara National Museum (201) | ColBase |
| Singapore Art Museum (241) | Roots.sg API key and CSRF token from the page script |
| Asian Civilisations Museum (321) | Roots.sg |
| Osaka City Museum of Fine Arts (567) | lists load through a POST carrying the page's CSRF token |
| Drammens Museum (920) | **DigitaltMuseum API: free key you could register for** |
| Kalmar konstmuseum (940) | **DigitaltMuseum API** |
| Palazzo Madama, Turin (768) | Torino Musei catalogue pages through an encrypted token in the page script |
| GAM Torino (765) | same |
| Skissernas Museum, Lund (891) | works load through a per-page security code (WordPress nonce) |

## Held for your call (9)

| Museum | Notes |
|---|---|
| Kunstmuseum Liechtenstein (177) | zetcom: the image server answers 403 to direct requests (hotlink protection) |
| Antikenmuseum Basel (444) | zetcom, same |
| Museum Kunst der Westküste (752) | zetcom, same |
| Musée Jenisch Vevey (976) | zetcom, same |
| Henry Art Gallery (699) | zetcom, same |
| MACBA (157) | collection search only answers after JavaScript sets a cookie |
| Gallery of Modern Art, Glasgow (335) | Glasgow Museums' site needs JavaScript-set session cookies; Art UK is behind Cloudflare |
| Ariana Museum (354) | JavaScript and cookie redirect wall; the old Geneva database answers 503 |
| LaM, Lille (458) | the first page of each list loads, every later page answers 403, and there's no sitemap. lam.py is written and tested. |

## robots.txt turns away AI crawlers (8)

These name ClaudeBot or anthropic-ai (and usually GPTBot and others) in robots.txt. Winnipeg Art Gallery and the three Dresden museums do too; they're listed under bot protection.

| Museum | Notes |
|---|---|
| Museo Picasso Málaga (256) | everyone else allowed |
| Zachęta (559) | |
| Haggin Museum (929) | also sets Content-Signal ai-train=no |
| Hillwood Estate, Museum & Gardens (872) | also sets ai-train=no |
| Rodin Museum, Philadelphia (306) | the object pages are fine, but every image is on iiif.micr.io, which turns away AI crawlers |
| Art Gallery of Western Australia (589) | its collection site (Vernon Collections Online) |
| Kunsthalle Bielefeld (628) | disallows its image folder for AI crawlers |
| MAO Turin (670) | its own site; its works are also in the Torino Musei catalogue, which needs a token (see above) |

## Deferred: doable but fiddly (11)

| Museum | Notes |
|---|---|
| M HKA Antwerp (763) | Axiell portal needs a POSTed search session |
| Art Gallery of Nova Scotia (843) | portal works only through ASP.NET postbacks |
| National Taiwan Museum of Fine Arts (607) | collections.culture.tw: paging needs ASP.NET postbacks with antiforgery cookies |
| Tainan Art Museum (814) | same portal |
| Murano Glass Museum (581) | MUVE's catalogue is an ASP.NET OPAC driven by postbacks |
| Art & History Museum, Brussels (739) | Carmentis, the old stateful eMuseumPlus app |
| National Gallery of Iceland (357) | the work list loads only through the site's own zetcom proxy |
| Living Art Museum, Reykjavík (632) | Sarpur is a JavaScript app with no server-rendered records |
| Oscar Niemeyer Museum (317) | Memória Paraná's catalogue is a JavaScript app |
| MACA Alicante (998) | search is behind Cloudflare; collection pages time out |
| MOMus Museum of Photography, Thessaloniki (387) | an archive of scanned negatives, not a display collection |

## Tried on 2026-11-26 (7)

Each earlier agent had left these to another. Two more agents tried them on 2026-11-26: six are live and one is blocked.

| Museum | Result |
|---|---|
| M. K. Čiurlionis National Art Museum (394) | live from LIMIS, the national portal (3,000; an uncapped rerun to 5,637 is running). Photos are CC BY-NC: your call |
| Bröhan Museum (396) | live with 28 works from Google Arts & Culture. Its DDB catalogue needs a key and its page shows a proof-of-work check |
| Collection de l'art brut (625) | live with 1,775 works from artbrut.ch. Its museris.lausanne.ch catalogue is postback-only (deferred) |
| Carré d'art, Nîmes (702) | live with 521 works from Navigart |
| Eli and Edythe Broad Art Museum, MSU (761) | **blocked:** bot protection (listed above) |
| Theocharakis Foundation (869) | live with 2,567 works from SearchCulture.gr and the foundation's site. Rights are unclear: your call |
| Georgia O'Keeffe Museum (957) | live with 1,888 works: the site's public object files (/data/object/<id>.json, linked from each object page), read by id because no list links them. Your call whether that's fine |

## Blocked earlier (dedicated downloaders, 2026-11-14 to 11-24)

| Museum | Why |
|---|---|
| National Gallery Singapore (23) | search key embedded in the page |
| Belvedere (35), Belvedere 21 (818) | bot check |
| Louvre Abu Dhabi (37) | Cloudflare, and the API needs a token embedded in the site's code |
| Fondation Louis Vuitton (43) | Akamai "Access Denied" |
| Morgan Library & Museum (110) | Cloudflare; too few on Wikidata |
| American Folk Art Museum (277) | 403 for our User-Agent, 30 s crawl delay; too few on Wikidata |
| Museum Brandhorst (512) | the site withholds every image |
| Newark Museum of Art (605) | site not responding |

These are live from Wikidata although their own sites block us: Prado, National Portrait Gallery, the Scottish National Galleries, and Brooklyn Museum (API key needed for more).

## Closed (5)

Centre Pompidou (11, until 2030), Pergamon Museum (75), Neue Pinakothek (218), Museum of Islamic Art, Berlin (308), Tate Liverpool (322).

## Nothing to download (36)

No object-level collection online, no images of the works, or too few to publish (the minimum is 10).

| Museum | Why |
|---|---|
| Kiasma (108) | the Finnish National Gallery's open data has no images of its works |
| Palazzo Grassi (127), Punta della Dogana (217) | Pinault Collection publishes exhibition pages only |
| Museum of Bad Art (174) | works shown only in title-less sliders |
| Lviv National Museum (200) | only 15 objects on museum-digital, none usable |
| Louisiana Museum of Modern Art (219) | Kunstindeks Danmark has no images |
| Berggruen Museum (238), Scharf-Gerstenberg Collection (928) | SMB's Nationalgalerie records don't say which site a work belongs to |
| Hakone Open-Air Museum (304) | SHŪZŌ has none of its works with an image |
| Kupferstichkabinett Berlin (381) | works on paper, shown only in short rotating shows |
| Fondation Maeght (385) | no work records online |
| MAM São Paulo (435) | no work pages online |
| Brancacci Chapel (466) | a fresco cycle; no online collection |
| Modern Art Museum of Fort Worth (483) | its eMuseum shows "Image Not Available" |
| Villa Carlotta (510) | about 9 work pages |
| Musée Marc Chagall (522) | Joconde has no images of its works |
| Felix Nussbaum Haus (558) | no online catalogue |
| Musée Matisse, Nice (588) | about 13 key works on one page |
| Moderna Museet Malmö (616) | Moderna Museet's shared collection doesn't say which works are in Malmö |
| Hiroshima Prefectural Art Museum (631) | collection page "in preparation" |
| Museum of Photography, Berlin (639) | rotating exhibitions from ~40,000 objects, no display status |
| Franz Mayer Museum (651) | the listed site is a library of books and documents |
| MMCA Seoul (654) | the same museum as MMCA, South Korea, which is live |
| MART Trento e Rovereto (655) | the listed site is a documents archive |
| Musée Cantini (669) | Marseille's collection site has none of its works |
| Museum Yamato Bunkakan (731) | only a PDF list |
| MAS Santander (746) | artist pages without work images |
| Musée Cernuschi (771) | Paris Musées shows only 5 of its displayed works with images |
| Eskenazi Museum of Art (796) | 907 of the 914 works on view show a placeholder instead of a photo |
| Galicia Contemporary Art Center (836) | the works list is text only |
| Museum Abteiberg (897) | no collection database |
| Duomo di Milano Museum (898) | no online collection |
| Musée d'Ennery (907) | not in Joconde; no other online collection |
| Setagaya Art Museum (938) | about 12 highlight works |
| Cummer Museum (939) | collection overview pages only |
| Kunsthalle Rostock (972) | only 9 works with images |

## Still downloading (19)

These publish automatically when they finish (every 30 minutes, by the publish loop in the session's scratchpad).

- **jmapps (Japanese museums), about a day:** Hiroshima City Museum of Contemporary Art (502), Nagasaki Prefectural (705), Mitsubishi Ichigokan (732), Museum of Art, Kōchi (798), Shimane (801), Sompo (815), Okayama Prefectural (847), Shizuoka Prefectural (931), Miyagi (949)
- **Lombardia Beni Culturali:** Museo d'Arte Antica, Milan (633)
- **museum-digital:** Moritzburg (447), August Kestner Museum (797)
- **eMuseum:** Museum of Cycladic Art (176), Gardiner Museum (821), Museum der Moderne Salzburg (708)
- **Own sites:** MAMCO (726), Civic Museums of Padua (883), Sammlung Goetz (730), Museum van Bommel van Dam (911). Goetz and Van Bommel van Dam crashed overnight and were fixed and restarted at about 08:20.
