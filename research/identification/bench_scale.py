"""How identification holds up as the reference index grows from our two museums toward 1M works.

The app's catalog today is the Van Gogh Museum plus the Rijksmuseum (1,304 works). This adds
other art to the index ("distractors": public-domain National Gallery of Art works, none of them
in our catalogs) and measures, on the same synthetic visitor photos as bench_embeddings.py:
  * known works named correctly, and named wrongly
  * photos of works that aren't in the catalog that still get a name
under the app's acceptance rule (best score >= 0.82 and a lead of >= 0.08 over the runner-up),
and under the best rule re-tuned for each index size.

Measured: random subsets of the distractor pool, up to the whole pool.
Modelled beyond the pool: for each photo, the scores of the top 1% of distractors are fitted with
a generalised Pareto tail (probability-weighted moments), and the best two scores among n
distractors are simulated from it. The model is checked by fitting it on a small subset of the
pool and predicting what the whole pool measures.

Identification mirrors the app: DINOv3-S on the whole-frame centre square and on the detected
painting crop, keeping whichever view's best match is stronger. (The app also needs two agreeing
frames before speaking; like bench_embeddings.py, this scores single frames.)

Usage: ../.venv/bin/python bench_scale.py [--distractors ../../data/distractors]
"""

import argparse
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image

MUSEUMS = [("queries", "../../data/vgm"), ("queries_rijks", "../../data/rijks")]
APP_RULE = (0.82, 0.08)          # CoreMLEmbeddingIdentifier: minScore, minMargin
MAX_UNKNOWN_NAMED = 0.02         # re-tuned rule: at most 2% of unknown works get a name...
MAX_KNOWN_WRONG = 0.0025         # ...and at most 0.25% of known works get the wrong name
CACHE = "results/scale_cache"
VIEWS = ("full", "crop")


# MARK: Embeddings

class LazyEmbedder:
    def __init__(self):
        self.fn = None

    def __call__(self, images):
        if self.fn is None:
            from bench_embeddings import load_model
            self.fn, _, _ = load_model("dinov3_s")
        return self.fn(images)


def embed_cached(embed, name, keys, make_image, batch=64):
    """Embeddings for `keys`, cached on disk by key so a growing pool only embeds what's new."""
    path = os.path.join(CACHE, name + ".npz")
    have = {}
    if os.path.exists(path):
        saved = np.load(path)
        have = dict(zip(saved["ids"].tolist(), saved["vecs"]))
    missing = [k for k in keys if k not in have]
    if missing:
        print(f"embedding {len(missing)} for {name}", flush=True)
        start = time.time()
        with ThreadPoolExecutor(8) as pool:
            for i in range(0, len(missing), batch):
                chunk = missing[i:i + batch]
                for key, vec in zip(chunk, embed(list(pool.map(make_image, chunk)))):
                    have[key] = vec
                if (i // batch) % 40 == 39:
                    print(f"  {i + len(chunk)}/{len(missing)} ({(i + len(chunk)) / (time.time() - start):.0f}/s)", flush=True)
        ids = list(have)
        np.savez(path, ids=np.array(ids), vecs=np.stack([have[k] for k in ids]).astype(np.float32))
    return np.stack([have[k] for k in keys]).astype(np.float32)


def load_everything(distractor_dir):
    from bench_embeddings import center_square, pad_square
    embed = LazyEmbedder()
    rgb = lambda path: Image.open(path).convert("RGB")
    catalog_ids, catalog, queries, views = [], [], [], {v: [] for v in VIEWS}
    for qdir, data in MUSEUMS:
        m = json.load(open(os.path.join(qdir, "manifest.json")))
        images = {o["objectNumber"]: os.path.join(data, o["image"]) for o in m["index"]}
        ids = list(images)
        catalog_ids += ids
        catalog.append(embed_cached(embed, f"refs_{qdir}", ids, lambda k, images=images: pad_square(rgb(images[k]))))
        files = [q["file"] for q in m["queries"]]
        queries += [{**q, "museum": qdir} for q in m["queries"]]
        views["full"].append(embed_cached(embed, f"full_{qdir}", files, lambda f, d=qdir: center_square(rgb(os.path.join(d, f)))))
        views["crop"].append(embed_cached(embed, f"crop_{qdir}", files, lambda f, d=qdir: pad_square(rgb(os.path.join(d, "detected", f)))))

    meta = {d["id"]: d for d in json.load(open(os.path.join(distractor_dir, "candidates.json")))}
    image_dir = os.path.join(distractor_dir, "nga", "images")
    on_disk = sorted(f[:-4] for f in os.listdir(image_dir) if f.endswith(".jpg") and os.path.getsize(os.path.join(image_dir, f)) > 1000)
    pool_ids = [i for i in on_disk if i in meta]
    pool = embed_cached(embed, "distractors", pool_ids, lambda k: pad_square(rgb(os.path.join(image_dir, k + ".jpg"))))
    return catalog_ids, np.concatenate(catalog), queries, {v: np.concatenate(x) for v, x in views.items()}, pool_ids, pool, meta


# MARK: Outcomes

def top2(scores):
    """Best and second-best value along the last axis."""
    part = np.partition(scores, scores.shape[-1] - 2, axis=-1)[..., -2:]
    return part.max(-1), part.min(-1)


def combine(cat, pool_top):
    """Per view: catalog top-2 + distractor top-2 → the app's top score, lead, and correctness.

    cat[v] = (c1, c2, ok) over photos; pool_top[v] = (p1, p2), shaped (reps, photos).
    The app keeps whichever view's best match is stronger.
    """
    out = {}
    for v in VIEWS:
        c1, c2, ok = cat[v]
        p1, p2 = pool_top[v]
        catalog_wins = c1 >= p1
        best = np.maximum(c1, p1)
        second = np.where(catalog_wins, np.maximum(c2, p1), np.maximum(c1, p2))
        out[v] = (best, second, ok & catalog_wins)
    use_full = out["full"][0] >= out["crop"][0]
    pick = lambda i: np.where(use_full, out["full"][i], out["crop"][i])
    return pick(0), pick(1), pick(2)


def rates(best, second, correct, known, rule):
    min_score, min_margin = rule
    spoken = (best >= min_score) & (best - second >= min_margin)
    return {
        "top1": float(correct[:, known].mean()),
        "known_correct": float((spoken & correct)[:, known].mean()),
        "known_wrong": float((spoken & ~correct)[:, known].mean()),
        "unknown_named": float(spoken[:, ~known].mean()),
    }


def retune(best, second, correct, known):
    """The rule that names the most known works within the false-name limits."""
    winner = None
    lead = best - second
    for min_score in np.arange(0.50, 0.995, 0.005):
        above = best >= min_score
        for min_margin in np.arange(0.0, 0.255, 0.005):
            spoken = above & (lead >= min_margin)
            unknown = spoken[:, ~known].mean()
            wrong = (spoken & ~correct)[:, known].mean()
            if unknown <= MAX_UNKNOWN_NAMED and wrong <= MAX_KNOWN_WRONG:
                right = (spoken & correct)[:, known].mean()
                if winner is None or right > winner[0]:
                    winner = (right, round(float(min_score), 3), round(float(min_margin), 3))
    if winner is None:
        return {"rule": None, "known_correct": 0.0}
    return {"rule": [winner[1], winner[2]], **rates(best, second, correct, known, winner[1:])}


# MARK: Tail model

def fit_tails(scores, frac=0.01, k_min=30):
    """Per photo, a generalised Pareto fit to the top `frac` of its distractor scores.

    Hosking & Wallis (1987) probability-weighted moments: robust with few exceedances.
    F(y) = 1 - (1 - k y / a)^(1/k) for y = score - u >= 0; k > 0 means a bounded tail.
    """
    n = scores.shape[1]
    K = max(k_min, int(round(frac * n)))
    top = np.sort(np.partition(scores, n - K - 1, axis=1)[:, -(K + 1):], axis=1)  # ascending, K+1 values
    u = top[:, 0]
    y = top[:, 1:] - u[:, None]
    p = (np.arange(1, K + 1) - 0.35) / K
    a0 = y.mean(1)
    a1 = (y * (1 - p)).mean(1)
    denom = np.maximum(a0 - 2 * a1, 1e-9)
    k = a0 / denom - 2
    # Cosine similarity is bounded, so the tail is too (k >= 0). With ~30 exceedances, a fifth of
    # the free fits came out unbounded, and those overstated P(best distractor >= 0.8) 2-6x against
    # the measured pool. Clamped, the model still overstates it ~1.5-2x: a pessimistic estimate.
    # With k fixed, the PWM scale is a = a0 * (1 + k).
    k_clamped = np.maximum(k, 0)
    a = np.where(k < 0, a0 * (1 + k_clamped), 2 * a0 * a1 / denom)
    return {"u": u, "k": k_clamped, "a": a, "p_u": K / n}


def sample_tail_top2(tail, n, reps, rng):
    """Best two of n distractor scores per photo, drawn from the fitted tails."""
    u, k, a = tail["u"], tail["k"], tail["a"]
    count = rng.binomial(n, tail["p_u"], size=(reps, len(u)))  # distractors above u
    v1, v2 = rng.random((2, reps, len(u)))
    with np.errstate(divide="ignore", invalid="ignore"):
        e1 = 1 - v1 ** (1 / np.maximum(count, 1))
        e2 = e1 + (1 - e1) * (1 - v2 ** (1 / np.maximum(count - 1, 1)))

        def score(e):
            small_k = np.abs(k) < 1e-6
            y = np.where(small_k, -a * np.log(e), a / np.where(small_k, 1, k) * (1 - e ** k))
            return np.minimum(u + y, 1.0)

        s1 = np.where(count >= 1, score(e1), u)
        s2 = np.where(count >= 2, score(e2), u)
    return s1, s2


# MARK: Main

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--distractors", default="../../data/distractors")
    ap.add_argument("--out", default="results/scale.json")
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()
    os.makedirs(CACHE, exist_ok=True)
    rng = np.random.default_rng(args.seed)

    catalog_ids, catalog, queries, views, pool_ids, pool, meta = load_everything(args.distractors)
    known = np.array([q["inCatalog"] for q in queries])
    truth = np.array([q["objectNumber"] for q in queries])
    catalog_ids = np.array(catalog_ids)
    M = len(pool_ids)
    print(f"catalog {len(catalog_ids)} works · photos {known.sum()} known + {(~known).sum()} unknown · distractor pool {M}", flush=True)

    cat, pool_scores = {}, {}
    for v in VIEWS:
        s = views[v] @ catalog.T
        order = np.argsort(-s, axis=1)[:, :2]
        cat[v] = (s[np.arange(len(s)), order[:, 0]], s[np.arange(len(s)), order[:, 1]], catalog_ids[order[:, 0]] == truth)
        pool_scores[v] = views[v] @ pool.T

    results = {"catalog_size": len(catalog_ids), "pool_size": M, "photos_known": int(known.sum()),
               "photos_unknown": int((~known).sum()), "app_rule": APP_RULE, "measured": [], "modelled": [], "validation": []}

    def record(bucket, total, best, second, correct, extra=None):
        row = {"index_size": int(total), "app_rule": rates(best, second, correct, known, APP_RULE),
               "retuned": retune(best, second, correct, known), **(extra or {})}
        results[bucket].append(row)
        a, r = row["app_rule"], row["retuned"]
        print(f"  {bucket:10s} {total:>9,}  app: right {a['known_correct']:.3f} wrong {a['known_wrong']:.4f} "
              f"unknown named {a['unknown_named']:.3f} | top-1 {a['top1']:.3f} | retuned {r.get('rule')}: right {r['known_correct']:.3f}", flush=True)
        return row

    # Measured: the catalog plus random subsets of the pool.
    empty = {v: (np.full((1, len(queries)), -1.0), np.full((1, len(queries)), -1.0)) for v in VIEWS}
    record("measured", len(catalog_ids), *combine(cat, empty))
    sizes = [n for n in (700, 1700, 3700, 8700, 18700) if n < M] + [M]
    for n in sizes:
        reps = 20 if n <= 4000 else (6 if n < M else 1)
        tops = {v: [] for v in VIEWS}
        for _ in range(reps):
            subset = np.sort(rng.choice(M, n, replace=False))
            for v in VIEWS:
                tops[v].append(top2(pool_scores[v][:, subset]))
        pool_top = {v: (np.stack([t[0] for t in tops[v]]), np.stack([t[1] for t in tops[v]])) for v in VIEWS}
        record("measured", len(catalog_ids) + n, *combine(cat, pool_top))

    # Validation: fit tails on a tenth and a fifth of the pool, predict the measured whole-pool numbers.
    for fit_size in (M // 10, M // 5):
        if fit_size < 500:
            continue
        subset = np.sort(rng.choice(M, fit_size, replace=False))
        tails = {v: fit_tails(pool_scores[v][:, subset]) for v in VIEWS}
        pool_top = {v: sample_tail_top2(tails[v], M, 20, rng) for v in VIEWS}
        record("validation", len(catalog_ids) + M, *combine(cat, pool_top), {"fitted_on": fit_size})

    # Modelled: fit on the whole pool, extrapolate.
    tails = {v: fit_tails(pool_scores[v]) for v in VIEWS}
    for total in (M + len(catalog_ids), 100_000, 300_000, 1_000_000):
        n = total - len(catalog_ids)
        pool_top = {v: sample_tail_top2(tails[v], n, 20, rng) for v in VIEWS}
        record("modelled", total, *combine(cat, pool_top))

    # Which distractors win at the whole-pool size, under the app's rule.
    winners = {}
    for v in VIEWS:
        c1 = cat[v][0]
        p_idx = pool_scores[v].argmax(1)
        p1 = pool_scores[v][np.arange(len(queries)), p_idx]
        for qi in np.where(p1 > c1)[0]:
            winners.setdefault(int(qi), []).append((float(p1[qi]), pool_ids[p_idx[qi]], v))
    full_best, full_second, full_correct = combine(cat, {v: tuple(x[None] for x in top2(pool_scores[v])) for v in VIEWS})
    spoken = (full_best[0] >= APP_RULE[0]) & (full_best[0] - full_second[0] >= APP_RULE[1])
    offenders = []
    for qi, cands in winners.items():
        score, pid, view = max(cands)
        if spoken[qi] and not full_correct[0, qi] and abs(score - full_best[0, qi]) < 1e-6:
            q = queries[qi]
            offenders.append({"photo": q["file"], "known": bool(q["inCatalog"]), "truth": q["objectNumber"], "score": round(score, 3),
                              "distractor": pid, "distractor_title": meta[pid].get("title"), "distractor_kind": meta[pid].get("kind")})
    results["whole_pool_false_names"] = sorted(offenders, key=lambda o: -o["score"])
    print(f"whole pool: {len(offenders)} photos named as a distractor under the app rule", flush=True)

    json.dump(results, open(args.out, "w"), indent=1)
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
