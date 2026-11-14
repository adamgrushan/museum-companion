# Scaling plan: ~1,000 museums, ~1M works

*Drafted 2026-11-10. The target is the world's ~1,000 most popular museums with about 1,000 works on display each.*

The idea: **everything a visit needs is prepared ahead of time on our servers**, and the phone downloads it per museum. The open web is only used live when a visitor asks a follow-up question.

## Where each piece of data lives

| Data | Lives in | Made when | Used for | Status |
|---|---|---|---|---|
| **Fingerprints** (DINOv3-S, 768 numbers per work) | All ~1M on our server. Each museum's ~1K in that museum's download. | When a museum is added | Identifying on every camera frame, on the phone. The server search is the fallback (loans, unknown museum). | Proposed, now measured ([identification-at-scale.md](identification-at-scale.md)): at 1M works, roughly 69–79% of known works are named, against 93–94% for one museum. |
| **Images** | Our cloud: object storage behind a CDN | When a museum is added | Thumbnails in the app; fingerprinting again when the model changes | Agreed |
| **Source material**: the museum's record, wall text, description and provenance, plus Wikipedia and Wikidata | Our cloud database, copied into the museum's download | When a museum is added; refreshed on a schedule | Writing the narration; grounding follow-up answers, offline | Agreed |
| **Narration** (the spoken summary) | Our cloud database, copied into the museum's download | **Written ahead of time**, when a museum is added | Spoken as soon as the work is identified | Agreed |
| **Follow-up answers** | Not stored (popular ones may be cached per work) | When the visitor asks | Answering from the stored sources first, then the open web | Agreed |

**A museum's download** comes to roughly 5–6 MB for 1,000 works:
- fingerprints, about 1.5 MB in fp16
- records and sources, about 3 MB (going by today's `collection.json`)
- narrations, about 1–2 MB per language

## A visit

1. **Before or on arrival,** the app downloads the packs for every museum nearby. On Museumplein, that's the Van Gogh Museum, the Rijksmuseum and the Stedelijk. After that, it works offline.
2. **Identify** on the phone (~15 ms per frame).
3. **Speak the stored narration** straight away. Nothing is researched or written live, and nothing needs the network.
4. **Follow-up question:**
   - The on-device model answers from the stored sources.
   - If those don't cover it, the question goes to our server, where a cloud model searches the web.
   - The visitor asked, so a couple of seconds is fine here.

## Adding a museum (on our servers)

1. **Collection:** records, images, wall texts and what's on view, from the museum's open-data API or website (`tools/scrape_*.py` today).
2. **Images:** store them and compute fingerprints.
3. **Sources:** link each work to Wikipedia and Wikidata (`tools/resolve_wikipedia.py` today) and gather the texts.
4. **Write the narration** from all the sources, with no time limit, then check it against the sources.
5. **Build the pack:** fingerprints, records, sources and narrations. Version it by model and date.
6. **Re-run when needed:** when works rotate or arrive on loan, when sources change, or when the writing instructions or the model improve. Only changed works need rewriting.

## Why write narrations ahead of time

Writing live on the phone today (`docs/narration-samples.md`) has costs that pre-writing removes:

| Live today | Written ahead |
|---|---|
| First written sentence ~13 s after recognition on a Mac (an iPhone is slower). The spoken intro has to fill the gap. | Ready instantly |
| Web requests get 5 s, and sometimes miss it. The windmill painting lost its translated Wikipedia article this way. | No time limit; every source is used |
| Varies from run to run, and sometimes invents small details or ties facts together when no source does. | Written once, checked against the sources and spot-checked by a person. Every visitor hears the checked version. |
| Limited to Apple's on-device model | Any model, including larger cloud models |
| Needs the network inside the museum | Works offline |

Today's live writer stays as the **fallback** for works without a stored narration yet, such as a new loan.

**Tradeoffs:**
- **Variety:** the app rotates opening styles so that consecutive stops start differently. Storing 2–3 versions per work keeps that.
- **Each variant multiplies the writing:** languages, lengths, a children's version. Total narrations = works × languages × variants.
- **Cost:** writing is a one-time batch job per narration, and is repeated only for works that change.

## Open decisions

- **Which model writes the narrations.** Compare candidates on the same paintings as `docs/narration-samples.md`.
- **Languages at launch.** Either write each language ahead of time, or write in English and translate on the phone.
- **Text or audio in the pack.** Recorded audio would come to roughly 700 MB per museum per language (1,000 works × ~1.5 min). Shipping text and speaking it on the phone (Kokoro, as today) keeps packs small. Streaming recorded audio from a CDN is the alternative, but it needs the network.
- **Fingerprints on the phone: per museum or global.** The measurement ([identification-at-scale.md](identification-at-scale.md)) favours per museum:
  - Searching the museums nearby keeps the app naming ~93% of known works.
  - A 1M global index would name roughly 69–79%, and other versions of the same work (studies, copies, prints from the same plate) can get the wrong copy named.
  - A global search still fits as the fallback, if it uses the visitor's location or a stricter rule.
- **Rights.** Many museums' images and texts are copyrighted (the Van Gogh Museum's are). Storing them and distributing narrations based on them across 1,000 museums needs each museum's permission or an open licence. The Rijksmuseum, the Met, the Art Institute of Chicago and the National Gallery of Art publish CC0 data, but many don't.
