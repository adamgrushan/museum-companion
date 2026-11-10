# Step 3: how should the app identify the artwork?

*Museum Companion, prototype scoped to the Van Gogh Museum. Measured 2026-11-10 on an M4 Mac (its Neural Engine is in the same class as an A18 Pro iPhone's).*

## The short version

| Method | Right artwork, top-1 (whole frame → with painting crop) | Hard photos | Safe "not ours" rejection¹ | Time per frame | Runs offline | Verdict |
|---|---|---|---|---|---|---|
| **DINOv3-S embeddings, on device (Core ML)** | **97.2% → 99.8%** | **99.5%** | **95.5%** correct, 0% wrong | **~15 ms** in-app, whole frame + crop | Yes | **Chosen, implemented** |
| MobileCLIP2-S0 embeddings, on device | 91.1% → 99.0% | 96.9% | 70.5% | ~1 ms | Yes | Fast, but weaker at "not ours"; licence looks research-only ⚠ |
| DINOv2-S embeddings, on device | 89.8% → 99.0% | 97.4% | 67.4% | ~3 ms | Yes | Solid Apache-2.0 fallback |
| Apple Vision feature print | 78.3% → 91.7%² | 66.1% | 31–37% | ~5 ms | Yes | Weakest; doesn't run in the Simulator |
| Apple Foundation Models (on-device LLM, vision) | **1 of 60** zero-shot | 0 of 20 | rejects 3 of 20 | **0.6–2.4 s** (Mac); 2.6–3.8 s reported on iPhone | Yes | Doesn't know these works; too slow |
| Gemini / Claude (cloud vision LLM) | not measured (no API key) | — | — | ~1–2 s incl. network (published) | No | Better as the open-web fallback tier |
| ARKit reference-image detection | not measured | — | — | real-time | Yes | Caps out at ~100 images per session |

¹ Share of in-collection photos the app would speak about correctly, at the confidence threshold where only 2% of photos of *other* artworks get through. This is what matters in a museum: staying quiet beats confidently naming the wrong painting.
² With the painting cut out using its known corners (best case); feature prints have no "detected crop" run.

**Decision (2026-11-10): option B plus the crop step, now in the app.** Identify on device with **DINOv3-S**:

- **Find the painting.** Vision finds the painting's rectangle and straightens it.
- **Match two views.** The app embeds both the crop and the whole frame, and keeps the more confident match.
- **Run fast, verify once.** It runs in fp16 on the Neural Engine. A one-time self-test against an fp32 copy falls back to the GPU if fp16 disagrees on that device.
- **Wait for agreement.** Two agreeing frames are required before speaking.
- **LLMs come after identification.** Apple's or a cloud model writes and speaks the narration, and later serves as the low-confidence/open-web fallback tier. This fits the tiered plan: device → own cloud index (same embeddings, server-side) → open web.

See [In-app verification](#in-app-verification-on-the-macs-neural-engine) for the shipped configuration's numbers.

## What was tested

**Collection.** The museum's online collection was scraped: everything on view (237 objects) plus every painting (520), giving 632 objects, 609 with images and 621 with the museum's writeups. 40 on-view works were *held out* of the reference index, so photos of them test the "this isn't one of ours" case with deliberately similar-looking negatives (other Van Goghs).

**Photos.** 696 synthetic visitor photos (3 per on-view work) at 720×1280, the shape of the app's camera feed. Each painting is framed, hung on a coloured wall, shot off-axis (up to ±32° at "hard"), with varnish glare, a visitor's head in the way, blur, colour casts, noise and JPEG compression. Easy/medium/hard each make up a third. Every method saw exactly the same photos. See `research/identification/queries/` for examples.

**Crop modes.**
- *whole frame*: the centre square of the camera frame, which is what the app does today.
- *detected crop*: Vision's `DetectRectanglesRequest` finds the painting and `CIPerspectiveCorrection` straightens it. It found a rectangle in 93% of photos, in 5 ms.
- *best of both*: per photo, whichever of the two gives the more confident match.

## Results: on-device embedding models

Top-1 accuracy on photos of in-collection works:

| Model | Whole frame | Detected crop | Best of both | Hard, best of both | Known oracle crop |
|---|---|---|---|---|---|
| **DINOv3-S/16** | 97.2% | 95.7% | **99.8%** | **99.5%** | 100% |
| MobileCLIP2-S2 | 93.6% | 93.4% | 99.3% | 97.9% | 99.7% |
| MobileCLIP2-S0 | 91.1% | 93.4% | 99.0% | 96.9% | 99.8% |
| DINOv2-S/14 | 89.8% | 93.1% | 99.0% | 97.4% | 99.7% |
| Vision feature print | 78.3% | — | — | — | 91.7% |

Open set: speaking only above a threshold that lets 2% of other artworks through.

| Model | Whole frame | Detected crop | Best of both |
|---|---|---|---|
| **DINOv3-S/16** | 74.1% | 87.3% | **95.5%** |
| MobileCLIP2-S0 | 36.8% | 68.9% | 70.5% |
| DINOv2-S/14 | 34.2% | 65.5% | 67.4% |
| MobileCLIP2-S2 | 38.4% | 62.2% | 62.3% |
| Vision feature print | 31.1% | — | — |

No method spoke a *wrong* in-collection title above its threshold (0.0% for all embedding models).

**Speed and size as Core ML** (single image, after warm-up, M4). The match column is the cosine similarity against PyTorch on real images; anything below about 0.99 means wrong embeddings.

| Model | Variant | Size | Neural Engine | GPU | CPU |
|---|---|---|---|---|---|
| MobileCLIP2-S0 | fp16 | 23 MB | 1.0 ms · match 0.988 | n/a | 7 ms |
| DINOv2-S | fp16 | 44 MB | 3.1 ms · match 0.9999 | n/a | 7.6 ms |
| DINOv3-S | plain fp16 | 44 MB | 2.2 ms · **match 0.69–0.76 (wrong)** | 8 ms · 1.0 | **NaN** |
| **DINOv3-S** | **fp16, block-0 attention in fp32** (shipped) | 46 MB | **2.4–2.7 ms · match 0.99995** | 7.7 ms · 1.0 | 6.8 ms · 0.9999 |
| DINOv3-S | fp32 (shipped as fallback) | 87 MB | n/a (runs on CPU) | 6.8–7.3 ms · 1.0 | 11 ms · 1.0 |

**The DINOv3 fp16 problem, and the fix.** Plain fp16 DINOv3 gives *silently wrong* embeddings on the Neural Engine, and NaN on the CPU.

- **Not a fallback problem.** `MLComputePlan` shows 466 of 470 operations running on the Neural Engine itself.
- **Not a layer-norm problem either.** The network's activations do reach about 1,700. But rescaling the layer norms changed nothing.
- **Where it starts.** Bisecting showed the error begins in the first transformer block's attention, where rotary position encoding is applied, and later blocks amplify it: match 0.9925 after one block, 0.84 after three, 0.72 for the full model.
- **The fix.** The converter now keeps just those ops (everything before the second layer norm) in fp32. fp32 ops can't run on the Neural Engine, so Core ML deterministically places those 40 ops on the CPU and the other 430 on the Neural Engine. The result is exact on all three compute units, at 2.4–2.7 ms.
- **Implemented in** `FP16_RECIPES` in `research/identification/convert_coreml.py`.

At about 3 ms per embedding on the Neural Engine, two embeddings per frame plus the crop is about 15 ms. The live loop is bounded by the camera's frame rate, not the model.

## In-app verification on the Mac's Neural Engine

`research/identification/app_harness` compiles the app's own identification code (`CoreMLEmbeddingIdentifier`, `PaintingCropper`, `EmbeddingIndex`, the catalog) into a Mac command-line tool. It runs all 696 photos through `identify()` exactly as the app does, against the bundled catalog minus the 40 held-out works.

| | Shipped config (fp16, Neural Engine) | Forced fallback (known-bad fp16 swapped in) |
|---|---|---|
| Self-test (fp16 vs fp32 cosine) | 0.99995 → fp16 on the Neural Engine | 0.695 → **fp32 on the GPU** |
| Op placement | 430 Neural Engine, 40 CPU | 468 GPU |
| Top-1 (easy / medium / hard) | 99.8% (100 / 100 / 99.5) | 99.8% (100 / 100 / 99.5) |
| At the app's threshold (0.81) | 96.9% spoken correctly, **0% wrong**, 1.7% of other works accepted | same |
| The painting crop won | 82% of photos | 82% |
| `identify()` per frame (whole frame + crop + search) | **14.9 ms** median, 16.6 ms p90 | 44 ms median |
| First-launch prepare (load, self-test, index 568 works) | 4.2 s | 10 s |

In the iOS Simulator, which has no Neural Engine and runs everything on the CPU, the same build passes its self-test (0.99994). It recognises the dark, small *Potato Eaters* photo that the whole-frame-only version missed, via the crop (0.900 vs 0.534), and starts speaking 219 ms after lock.

**On an iPhone 16 Pro (A18 Pro, iOS 27.2):** the self-test passes on the Neural Engine (0.99996), and first-launch indexing takes ~4 s. *Sunflowers* and *The Potato Eaters* are recognised live.

### Field fix: paintings that run off the edge of the frame

On the phone, a landscape *Potato Eaters* filling the full width of a portrait frame never locked. The top match was right (0.72) but stayed under the 0.81 threshold for 153 frames.

- **Why the crop didn't help.** The rectangle detector needs all four corners, so the crop step found nothing. The whole-frame view's centre square was mostly bezel and keyboard.
- **What the painting alone scores.** 0.90, so the threshold wasn't the problem.

Fallbacks tried on that photo:

| Fallback | Score |
|---|---|
| Padding the frame and retrying the rectangle detector | 0.54 |
| Attention saliency | 0.63 |
| Union of objectness-saliency boxes (they box the people *in* the painting) | 0.61 |
| **Centred landscape band** (full width × ¾ height) | **0.88** |

`PaintingCropper` now uses the band when no complete rectangle is found. On the benchmark, known works named correctly at the threshold went from 96.9% to 97.2%, with still 0% wrong names and 1.7% of other works accepted. Time per frame went from 14.9 to 15.5 ms.

## Results: Apple Foundation Models (iOS/macOS 27)

iOS 27 adds image input to Foundation Models: `LanguageModelCapabilities.vision`, plus `Attachment` from a `CGImage` or `CVPixelBuffer`. The on-device model on this Mac reports vision as available.

80 of the same photos were tested: 20 each of easy, medium and hard, plus 20 of works not in the collection. Each photo got a fresh session and a guided-generation answer.

| Mode | Easy | Medium | Hard | Not-in-collection rejected | Median latency (warm, M4) |
|---|---|---|---|---|---|
| **Zero-shot**: "Which artwork is this?" | 1 / 20 | 0 / 20 | 0 / 20 | n/a | ~800 ms |
| **Pick from DINOv3's top 5**, or "none" | 10 / 20 | 4 / 20 | 7 / 20 | 3 / 20 | ~560 ms |
| *DINOv3 alone, whole frame, for comparison* | *100%* | *98%* | *94%* | *calibrated threshold* | *~10 ms* |

- **Zero-shot, it doesn't know these works.** Most answers are generic placeholders: "Untitled", "Unknown", "A Landscape", "Portrait of a man" for *Self-Portrait with Glass*, "The Fisherman" for a Cao Cao moon print. It does sometimes invent a confident wrong title. Its first answer for *The Potato Eaters*, one of Van Gogh's most famous paintings, was "The Game of Cards – Giovanni Bartoloni" (2.4 s, cold).
- **As a verifier on top of retrieval, it makes things worse.** It picks the right candidate far less often than DINOv3's own top choice, and almost never says "none" for a work that isn't in the collection.
- **Latency.** About 0.6–0.9 s per image prompt on this M4 once warm, and 2.4 s cold. The only published iPhone figure is 2.6–3.8 s per image prompt (iPhone 16e, iOS 27 beta). Either way it's an order of magnitude more than embeddings, before saying a word.
- **Where it does fit:** writing the spoken narration once the artwork is known. That's a text task with the museum's writeup as context, on device and free.

Private Cloud Compute (`PrivateCloudComputeLanguageModel`) also reports vision. It failed from a command-line tool (`ModelManagerError 1046`), most likely because it needs the app entitlement Apple grants by application. It also needs a network connection, which makes it a cloud option with Apple's privacy model rather than an on-device one.

## Cloud vision LLMs (Gemini, Claude): not measured

There was no API key in this environment. `research/identification/bench_cloud.py` runs the same 80 photos against Gemini and/or Claude once `GEMINI_API_KEY` / `ANTHROPIC_API_KEY` is set. From published figures (research notes, Nov 2026):

- **Latency.** Text time-to-first-token is about 0.7–1.0 s for Haiku-class and Flash-class models with reasoning off. Image upload and a museum's mobile network come on top. Realistically that uses most of the 1–2 s budget *before* any narration.
- **Cost.** About $0.08–0.35 per 1,000 images on Gemini Flash-Lite / Claude Haiku 5.5 input pricing. Cheap.
- **Accuracy on specific, less-famous works is unproven.** Published studies show vision LLMs naming famous paintings reasonably well and inventing attributions for obscure ones. Most of this collection is drawings, prints and lesser-known canvases.
- **Best role:** the open-web tier when on-device and cloud-index retrieval aren't confident, ideally given the retrieved shortlist as context; or writing the narration once the artwork is known.

## Caveats

- **The photos are synthetic.** Real galleries add glass reflections, spotlights, crowds and phone-specific colour processing. The next step should be about 50 real photos per method from a visit. Photos taken of the paintings on a laptop screen also work in a pinch, via the app's photo button.
- **The Simulator can't evaluate Vision feature prints**: they come out near-identical for every image there. Core ML models run correctly on the Simulator's CPU.
- **Licences ⚠ need checking before shipping.**
  - MobileCLIP2's weights appear to be research-only.
  - DINOv3 allows commercial use with a "Built with DINOv3" attribution.
  - DINOv2 is Apache-2.0.
  - The museum's images and texts are © Van Gogh Museum.
- **The iPhone is still untested.** Latency and Neural Engine placement come from the M4. A different Neural Engine generation could place ops differently. The self-test guards against that, and the timing overlay shows which model and view won, live.
- **App size is 162 MB.** The two models are 130 MB and the reference images 35 MB. Download the fp32 fallback on demand if size matters, once the iPhone confirms fp16 passes.

## Adding the Rijksmuseum (764 paintings on display)

The catalogue grew to 1,372 artworks. The identification index is now built on the Mac and bundled: 4.2 MB per model, with vectors stored as raw floats. Rijksmuseum reference images don't need to ship with the app. A second synthetic test set covers 150 Rijksmuseum paintings, 30 of them held out as "not in the collection". The app's own code was run on the M4's Neural Engine against the combined index.

| Test photos | Top-1 | Rule | Named correctly | Wrong names | Unknown paintings accepted |
|---|---|---|---|---|---|
| Van Gogh Museum | 99.7% | score ≥ 0.81 (old) | 97.2% | 0% | 1.7% |
| Rijksmuseum | 98.9% | score ≥ 0.81 (old) | 95.0% | 0.3% | **14.4%** |
| Van Gogh Museum | | **score ≥ 0.82 and lead ≥ 0.08 (new)** | 95.7% | 0% | 0.8% |
| Rijksmuseum | | **score ≥ 0.82 and lead ≥ 0.08 (new)** | 89.2% | 0% | 1.1% |

- **Why the old rule broke.** Golden Age portraits and landscapes resemble each other, so a painting missing from the index often scored above 0.81 against a similar one.
- **The fix.** Also require a clear lead over the runner-up. An unknown painting tends to resemble several paintings about equally; a true match stands out.
- **The cost.** The new rule declines more single photos. Live, the camera keeps trying, so a decline usually means holding still a moment longer, not a miss.
- **Speed.** `identify()` stays at about 16 ms per frame.

### Strong matches with a copy in the collection

A painting whose copy is also in the collection can never lead by 0.08. A clean photo of the Night Watch scores 0.930, and *Copy of The Night Watch* scores 0.881. Comparing reference images can't single these pairs out: the Night Watch and its copy are 0.906 alike, about as alike as different works in a series (the *January* and *December* zodiac panels are 0.912). So the rule gets a second tier instead: **a score of 0.90 or more needs only a 0.04 lead.** The strongest unknown painting in either test set scores 0.878.

| Test photos | Rule | Named correctly | Wrong names | Unknown paintings accepted |
|---|---|---|---|---|
| Van Gogh Museum | lead ≥ 0.08, or score ≥ 0.90 and lead ≥ 0.04 | 96.5% (was 95.7%) | 0% | 0.8% |
| Rijksmuseum | lead ≥ 0.08, or score ≥ 0.90 and lead ≥ 0.04 | 92.2% (was 89.2%) | 0% | 1.1% |

## Reproduce

See the "Benchmark identification methods" section of the README. Raw results are in `research/identification/results/`.
