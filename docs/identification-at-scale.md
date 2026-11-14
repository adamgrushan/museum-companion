# Does identification still work with ~1M works in the index?

*Museum Companion. Measured 2026-11-10 on an M4 Mac. Same model as the app (DINOv3-S), same synthetic visitor photos as [identification-evaluation.md](identification-evaluation.md), and the app's two views: the whole frame and the detected painting crop, keeping the stronger match. Script: `research/identification/bench_scale.py`. Results: `research/identification/results/scale.json`.*

Context: [scaling-plan.md](scaling-plan.md) asks whether each phone should search only the museums nearby (~1K works each) or one global index of ~1M works.

## The short version

- **Up to 6,315 works (measured), known works are still named correctly:** 92.6% → 92.1%, and nothing is named wrongly.
- **But the share of works *not* in the catalog that still get a name doubles,** from 1.4% to 2.9%. It passes the app's 2% limit from about 3,000 works. A slightly different rule brings it back to 1.9% at a cost of under 1 point.
- **At 1M works (estimated), about 1 in 4 works the app names today would go unnamed.** With the rule re-tuned to the same limits (≤ 2% of unknown works named, ≤ 0.25% of known works misnamed), **72%** of known works are named correctly, against **94%** for a museum-sized index. The right painting still comes first 93% of the time. What fails is the app's required lead over the runner-up: with a million works, something close is almost always there.
- **The false names come from other versions of the same picture, not from chance lookalikes.** The only false name at 6,315 works was in all three photos of a Rijksmuseum self-portrait by Tischbein. Each was named as an NGA chalk drawing that appears to show the same sitter, pose and wig. It's most likely a study for, or another version of, the same portrait. A real global index holds thousands of such pairs: other versions of a painting, copies, prints from the same plate, casts.
- **For the plan:** keep each museum's fingerprints on the phone, for the museums nearby. A global search works as a fallback. It needs the visitor's location, or a stricter rule, to avoid naming the wrong copy.

## Measured: our two museums plus other art

The index starts as the app's catalog: the Van Gogh Museum and the Rijksmuseum, 1,304 works. Then random sets of other art are added. The photos are the same 1,146 as in the original evaluation: 936 show works in the catalog and 210 show 70 held-out works that aren't in it. Each size up to 3,000 works is averaged over 20 random draws, 5,004 over 6, and 6,315 uses all the extra art.

| Works in the index | Named correctly | Named wrongly | Unknown works given a name | Best match is right (no rule) | Best re-tuned rule: named correctly |
|---|---|---|---|---|---|
| **1,304** (the two museums) | **92.6%** | 0% | **1.4%** | 99.5% | 94.1% (score ≥ 0.81, lead ≥ 0.07) |
| 2,004 | 92.6% | 0% | 1.7% | 99.3% | 93.8% |
| 3,004 | 92.4% | 0% | 2.2% | 99.3% | 93.0% (0.765 / 0.09) |
| 5,004 | 92.2% | 0% | 2.6% | 99.2% | 92.8% |
| **6,315** | **92.1%** | 0% | **2.9%** | 99.1% | 92.7% (0.765 / 0.09) |

The first three columns use the app's rule: score ≥ 0.82 and a lead ≥ 0.08 over the runner-up. The last column uses the rule that names the most known works while keeping unknown works named to ≤ 2% and wrong names to ≤ 0.25%.

**Where the false names come from.** Prints and drawings matter. With only the extra paintings, sculpture and objects (1,337 works), the share of unknown works named stayed at 1.4% up to 2,641 works. It rose once works on paper were added. That fits the catalog: the Van Gogh Museum holds many prints and drawings, among them Van Gogh's own Japanese prints, and those look like other museums' prints.

## Estimated: 100K to 1M works

The extra art stops at 5,011 works, so larger sizes are modelled:
- For each photo, the scores of its closest extra artworks follow a curve that falls off with the score.
- That curve's top end is fitted, and the best two scores among n artworks are drawn from it.
- The tail is required to be bounded, because similarity can't exceed 1. Without that, a fifth of the fits allowed impossible scores and overstated high scores 2–6×.

**Checking the model.** Fitted on a tenth and a fifth of the extra art, it predicted the measured full-size result:

| Fitted on | Named correctly | Named wrongly | Unknown works given a name |
|---|---|---|---|
| 501 works | 90.5% | 0.12% | 2.7% |
| 1,002 works | 90.8% | 0.03% | 2.2% |
| *Measured* | *92.1%* | *0%* | *2.9%* |

It predicts slightly too few correct names and slightly too many wrong ones, and about the right share of unknown works named (up to 0.7 points low). That's after extrapolating 6–12×. Reaching 1M means extrapolating 160×, so treat the figures below as a range, not a number.

| Works in the index | App's rule: named correctly | Named wrongly | Unknown given a name | Best match is right | Re-tuned: named correctly |
|---|---|---|---|---|---|
| 1,304 (measured) | 92.6% | 0% | 1.4% | 99.5% | 94.1% |
| 100,000 | 86.7% | 0.14% | 2.8% | 97.7% | 85.7% (0.845 / 0.075) |
| 300,000 | 83.1% | 0.35% | 3.1% | 95.8% | 78.5% (0.815 / 0.095) |
| **1,000,000** | **78.5%** | **0.41%** | 2.7% | 92.9% | **72.0%** (0.80 / 0.105) |

**The range depends on what the extra art is.** Fitted on the first 1,337 extra works alone (paintings, sculpture and objects), the 1M estimate is 73% with the app's rule and 69% re-tuned. Taking both: **at 1M, roughly 69–79% of known works named correctly, against 93–94% for a museum-sized index.**

## Why the real numbers are probably worse

- **Other versions of the same work are under-represented.** A random sample from one museum rarely contains them, yet one turned up (Tischbein). A global index of the 1,000 most popular museums would contain every version of the *Sunflowers*, every impression of popular prints, and studios' copies. With those, the app either stays quiet (no lead) or names the wrong copy.
- **The photos are synthetic, made from the same image as the reference.** That's why matches to the right work score high. Real photos score lower against the right work, which brings the other art closer.
- **The extra art comes from one museum,** the National Gallery of Art in Washington. It's a random sample of its open-access images: paintings, sculpture and objects first (about 1,200), then mostly works on paper. The Art Institute of Chicago's image server blocks scripts, and Cleveland's and the Met's were too slow.

In the app's favour, it needs two agreeing frames before speaking. That filters out some one-off false names, but not consistent ones: the Tischbein drawing won in all three photos.

## What was run

- **Extra art:** 5,011 public-domain NGA thumbnails at 224 px. They're a random sample from the first 7.5 MB of the NGA's image list, which held 5,221 works; 210 failed to download. The network was very slow (16–60 KB/s), which capped the sample well below the planned ~30K. `tools/fetch_distractors.py` resumes, and a longer `curl` of the list would give a bigger sample (see the README).
- **Check against the app:** with no extra art, this Python pipeline gives 92.6% named correctly, 0% wrongly and 1.4% of unknown works named. That's in line with the app's own calibration (`CoreMLEmbeddingIdentifier`: "1.1%" of unknown Rijksmuseum works).
- **Rijksmuseum photo crops** came from Vision's rectangle detector (`bin/detect_crops queries_rijks`). The app's "centred band" fallback for paintings that run off the frame isn't in it.
