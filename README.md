# Museum Companion

Point your iPhone at an artwork and hear about it in your headphones within a second or two.

```
camera frames ─▶ identify (step 3) ─▶ lock on ─▶ look up info ─▶ synthesize ─▶ speak
   (no shutter: the frame that locks on is the photo)      (4)          (5)          (6)
```

The prototype covers two Amsterdam museums (1,372 artworks):

- **Van Gogh Museum:** everything on view plus every painting (608), read from the museum's own writeups.
- **Rijksmuseum:** every painting on display (764), from its open data. Its texts are short and mostly Dutch, so each narration is written live by an on-device language model from the museum's texts plus Wikipedia and Wikidata. Before/after samples are in `docs/narration-samples.md`.

On recognition the app shows the artwork full screen and speaks. **Identify** brings the camera, with its timing overlay, back.

## Layout

| Path | What |
|---|---|
| `MuseumCompanion/` | The iOS app (SwiftUI, iOS 26+). Folders map to pipeline stages: `Camera/`, `Identification/`, `Narration/`. |
| `MuseumCompanion/Identification/ArtworkIdentifier.swift` | The protocol every identification method implements, so methods can be swapped and compared. |
| `MuseumCompanion/Identification/CoreMLEmbeddingIdentifier.swift` | The method the app runs: DINOv3-S embeddings in Core ML. fp16 on the Neural Engine, with a one-time self-test against the fp32 copy that falls back to the GPU. Matches the whole frame and the cropped painting, and keeps the more confident result. |
| `MuseumCompanion/Identification/PaintingCropper.swift` | Finds the painting's rectangle with Vision and straightens it. |
| `MuseumCompanion/Resources/Models/` | `dinov3_s_fp16` (Neural Engine) and `dinov3_s_fp32` (fallback), built by `research/identification/convert_coreml.py --models dinov3_s --both`. |
| `MuseumCompanion/Identification/FeaturePrintIdentifier.swift` | Baseline: Apple Vision feature prints + nearest neighbour (device only; doesn't work in the Simulator). |
| `MuseumCompanion/App/AppModel.swift` | `identifierChoice`: the one line that picks which method the app runs. |
| `MuseumCompanion/Narration/Narrator.swift` | Live narration with Kokoro-82M (voice `af_heart`) on device via [FluidAudio](https://github.com/FluidInference/FluidAudio) 0.18.3. Speaks sentence by sentence (the first, the title, starts at once; the next is generated while the current one plays). Falls back to the system voice until Kokoro is ready. |
| `MuseumCompanion/Narration/Storyteller.swift` | Decides what's said. Van Gogh: title, then the museum text. Rijksmuseum: title, artist and date at once, then the written narration, streamed sentence by sentence (years converted to spoken words, repeats dropped). |
| `MuseumCompanion/Narration/ArtworkInfoGatherer.swift` | Step 4, the lookup. The museum's bundled texts (gallery wall text, description, ownership history), plus web requests fired at once with a 5 s budget: the painting's Wikipedia article (English, else Dutch translated on device), Wikidata facts and summaries of the people and stories shown, and the artist's article. |
| `MuseumCompanion/Narration/NarrationWriter.swift` | Step 5, the swappable writer. `FoundationModelsWriter` uses Apple's on-device model with storytelling instructions based on the BCMA's [The Art of Writing for Exhibitions](https://museum.bc.ca/brain/the-art-of-writing-for-exhibitions/); by default it plans the story (big idea, opening, beats, ending) before writing. Implement `NarrationWriter` to try another model. |
| `MuseumCompanion/Narration/QuestionAnswerer.swift` | Follow-up questions typed on the artwork page. `FoundationModelsAnswerer` answers on device from the narration's sources; implement `QuestionAnswerer` (and return it from `AppModel.makeAnswerer()`) to use another model, e.g. Claude. |
| `MuseumCompanion/Narration/FollowUpChat.swift`, `UI/FollowUpViews.swift` | The conversation state, and the answers and question bar shown under the narration once it has been written. |
| `MuseumCompanion/App/IdentificationHistory.swift`, `UI/HistoryView.swift` | The History tab: every identification, timestamped and grouped by day, with the narration from that visit. Saved on device in Application Support/`history.json`. |
| `MuseumCompanion/Identification/RecognitionPipeline.swift` | Frame gating, lock-on (2 agreeing confident frames), the auto-captured photo, timings. |
| `MuseumCompanion/Resources/Collection/` | Bundled catalog (`collection.json` for both museums; Van Gogh reference images). Rijksmuseum images load from the museum's IIIF server. Generated; see below. |
| `MuseumCompanion/Resources/Index/` | Prebuilt identification index (fp16 + fp32) for all 1,372 artworks, built with `app_harness … build-index`. The app uses it for every artwork it covers, whatever else in the catalog changed, and embeds any it lacks from bundled images. The timing overlay's **recognizable** row shows the coverage, in orange when artworks are missing. |
| `tools/` | `scrape_vgm.py` and `scrape_rijks.py` (museum data → `data/`), `resolve_wikipedia.py` (Wikidata IDs, creators, English and Dutch Wikipedia links), `translate_descriptions.swift` (Dutch → English with Apple's Translation framework), `build_app_catalog.py` (→ app bundle). |
| `research/identification/` | Benchmark of identification methods. Results are written up in `docs/identification-evaluation.md`. |

## Run the app

1. Open `MuseumCompanion.xcodeproj` in Xcode 27.
2. Select the MuseumCompanion target → Signing & Capabilities → pick your team (change the bundle ID if needed).
3. Run on an iPhone. The first launch indexes the collection (a few seconds); after that it's cached.
4. Tap **Identify** and point at an artwork. The camera and identification run only until it's recognized (or you cancel), then stop until you tap Identify again.

The first launch also downloads the Kokoro voice (~180 MB, about a minute on Wi-Fi) into Application Support. Until it's ready, the timing overlay says "Apple voice (Kokoro loading…)" and narration uses the system voice.

**Known risk (iOS 27):** FluidAudio warns that Kokoro on iOS 27 has crashed inside Apple's BNNS library after ~1 hour of *continuous* synthesis on SME-class chips ([FluidAudio#889](https://github.com/FluidInference/FluidAudio/issues/889), closed, retest requested on 27.2 + v3, which this app uses). The app only synthesizes a few seconds per artwork, so exposure is far lower, but the crash can't be caught if it happens. Same-package alternative if it does: Phonon 31M (`PocketTtsSmallManager(model: .phonon31m)`).

In the Simulator there's no camera: use the photo button (top right) to identify a picture from the library (`xcrun simctl addmedia booted <photo>` adds one; `research/identification/queries/` has synthetic gallery shots). The Simulator has no Neural Engine and runs Core ML on the CPU, so expect ~250 ms per identification there, against ~15 ms on the M4's Neural Engine. The gauge button toggles the timing overlay: which model is active and which view won (crop or whole frame), inference time, time from first sighting to lock, and lock → first audio.

## Refresh the collection data

```bash
python3 tools/scrape_vgm.py --out data/vgm        # rate-limited; resumable
python3 tools/scrape_rijks.py --out data/rijks    # official open-data API; paintings on display; resumable
python3 tools/resolve_wikipedia.py --data data/rijks
swiftc -parse-as-library -O tools/translate_descriptions.swift -o /tmp/translate && /tmp/translate data/rijks/collection.json data/rijks/translations.json
python3 tools/build_app_catalog.py
# then, if artworks or their images changed, rebuild the bundled index (text-only changes don't need it):
REFS=research/identification/refs_all research/identification/bin/app_harness . <work dir> build-index
```

Only 550 of the 747 Dutch descriptions are translated so far; rerunning the translator picks up the rest. The writer gets the Dutch text for the others, and occasionally leaves Dutch words in.

Van Gogh Museum images and texts are © Van Gogh Museum, Amsterdam (Vincent van Gogh Foundation). Rijksmuseum metadata is open data and its images of these paintings are public domain. Both are used here for a personal prototype; check the museums' terms before distributing the app.

## Benchmark identification methods

```bash
cd research/identification
../.venv/bin/python make_queries.py              # synthetic visitor photos from the reference images
bin/detect_crops queries                         # Vision rectangle detection → queries/detected/
../.venv/bin/python bench_embeddings.py          # MobileCLIP2, DINOv2/v3 (whole frame, detected crop, oracle crop)
../.venv/bin/python combine_views.py             # best of whole frame + crop
bin/bench_featureprint queries ../../data/vgm results && ../.venv/bin/python score_featureprint.py
../.venv/bin/python fm_tasks.py build --ranked results/ranked_<best>_full.json && bin/bench_fm results/fm_tasks.json queries results/fm_results.json && ../.venv/bin/python fm_tasks.py score
../.venv/bin/python convert_coreml.py --models dinov3_s --both   # Core ML fp16 + fp32, parity and latency per compute unit
app_harness/build.sh && bin/app_harness ../.. <work dir>         # the app's own identification code on the Mac's Neural Engine
GEMINI_API_KEY=… ANTHROPIC_API_KEY=… ../.venv/bin/python bench_cloud.py --gemini-model … --claude-model …
bin/detect_crops queries_rijks                   # crops for the Rijksmuseum photos too
../.venv/bin/python bench_scale.py               # false matches as the index grows toward 1M works (needs the step below)
```

`bench_scale.py` needs other museums' art as distractors. From the repo root (the first command fetches the first 24 MB of the NGA's image list, a random sample; the second downloads ~10 KB thumbnails, resumable):

```bash
curl -r 0-23999999 -o data/distractors/nga/published_images_head.csv --create-dirs https://raw.githubusercontent.com/NationalGalleryOfArt/opendata/main/data/published_images.csv
python3 tools/fetch_distractors.py --count 30000
```

The other Swift tools build with `swiftc -parse-as-library -O <tool>.swift -o bin/<tool>`.

The Python environment is `research/.venv` (`uv venv --python 3.12 research/.venv && uv pip install --python research/.venv/bin/python torch torchvision open_clip_torch timm transformers pillow numpy coremltools`).
