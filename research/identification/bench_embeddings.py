"""Benchmark image-embedding models for artwork identification (nearest neighbour over the catalog).

For each model: embed every reference image, embed every synthetic visitor photo, rank the
catalog by cosine similarity and report
  * recall@1 / recall@5 on in-catalog queries, per difficulty
  * open-set behaviour: at the score threshold that lets only 2% of out-of-catalog
    queries through, how often we'd speak the right artwork vs. a wrong one
  * single-image latency on this Mac (MPS), and model size

Each query is tried two ways:
  full    the whole camera frame (what the app does today)
  oracle  the painting cut out and perspective-corrected using its known corners,
          i.e. the best case for a "find the painting rectangle first" step

Usage: python bench_embeddings.py --models mobileclip2_s0 dinov2_s ... [--queries queries]
"""

import argparse
import json
import os
import statistics
import time

import numpy as np
import torch
from PIL import Image

DEVICE = "mps" if torch.backends.mps.is_available() else "cpu"


def load_model(key):
    """Returns (embed_fn(list[PIL]) -> np.ndarray[n, d] L2-normalised, input_size, n_params)."""
    if key.startswith(("mobileclip", "siglip", "clip")):
        import open_clip
        name, tag = {
            "mobileclip2_s0": ("MobileCLIP2-S0", "dfndr2b"),
            "mobileclip2_s2": ("MobileCLIP2-S2", "dfndr2b"),
            "mobileclip2_b": ("MobileCLIP2-B", "dfndr2b"),
            "siglip2_b16": ("ViT-B-16-SigLIP2-256", "webli"),
            "clip_b32": ("ViT-B-32", "openai"),
        }[key]
        model, _, preprocess = open_clip.create_model_and_transforms(name, pretrained=tag)
        model = model.to(DEVICE).eval()
        encoder = model.visual
        size = preprocess.transforms[0].size
        size = size if isinstance(size, int) else size[0]

        def embed(images):
            batch = torch.stack([preprocess(im) for im in images]).to(DEVICE)
            with torch.no_grad():
                feats = model.encode_image(batch)
            return torch.nn.functional.normalize(feats.float(), dim=-1).cpu().numpy()

        return embed, size, sum(p.numel() for p in encoder.parameters())

    import timm
    name = {
        "dinov2_s": "vit_small_patch14_dinov2.lvd142m",
        "dinov2_b": "vit_base_patch14_dinov2.lvd142m",
        "dinov3_s": "vit_small_patch16_dinov3.lvd1689m",
        "dinov3_b": "vit_base_patch16_dinov3.lvd1689m",
    }[key]
    size = 224
    model = timm.create_model(name, pretrained=True, num_classes=0, img_size=size).to(DEVICE).eval()
    cfg = timm.data.resolve_data_config({}, model=model)
    mean = torch.tensor(cfg["mean"]).view(3, 1, 1)
    std = torch.tensor(cfg["std"]).view(3, 1, 1)

    def to_tensor(im):
        im = im.resize((size, size), Image.BICUBIC)
        t = torch.from_numpy(np.asarray(im, dtype=np.float32) / 255.0).permute(2, 0, 1)
        return (t - mean) / std

    def embed(images):
        batch = torch.stack([to_tensor(im) for im in images]).to(DEVICE)
        with torch.no_grad():
            tokens = model.forward_features(batch)
        n_prefix = getattr(model, "num_prefix_tokens", 1)
        cls = tokens[:, 0]
        patch_mean = tokens[:, n_prefix:].mean(dim=1)
        feats = torch.cat([cls, patch_mean], dim=-1)  # CLS + mean patch: stronger for instance retrieval
        return torch.nn.functional.normalize(feats.float(), dim=-1).cpu().numpy()

    return embed, size, sum(p.numel() for p in model.parameters())


def pad_square(im, fill=(124, 116, 104)):
    """Letterbox to a square so the whole painting survives the model's center crop."""
    w, h = im.size
    side = max(w, h)
    out = Image.new("RGB", (side, side), fill)
    out.paste(im, ((side - w) // 2, (side - h) // 2))
    return out


def center_square(im):
    w, h = im.size
    side = min(w, h)
    left, top = (w - side) // 2, (h - side) // 2
    return im.crop((left, top, left + side, top + side))


def rectify(im, quad, long_side=512):
    """Perspective-correct the painting from its four corners (TL, TR, BR, BL)."""
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = quad
    w = max(np.hypot(x1 - x0, y1 - y0), np.hypot(x2 - x3, y2 - y3))
    h = max(np.hypot(x3 - x0, y3 - y0), np.hypot(x2 - x1, y2 - y1))
    s = long_side / max(w, h)
    ow, oh = max(8, int(w * s)), max(8, int(h * s))
    src = np.array(quad, dtype=np.float64)
    dst = np.array([(0, 0), (ow, 0), (ow, oh), (0, oh)], dtype=np.float64)
    a = []
    for (x, y), (u, v) in zip(dst, src):
        a.append([x, y, 1, 0, 0, 0, -u * x, -u * y])
        a.append([0, 0, 0, x, y, 1, -v * x, -v * y])
    coeffs = np.linalg.solve(np.array(a), src.reshape(8))
    return im.transform((ow, oh), Image.PERSPECTIVE, coeffs.tolist(), Image.BICUBIC)


def evaluate(sims, query_meta, index_ids, far_target=0.02):
    order = np.argsort(-sims, axis=1)
    top1 = sims[np.arange(len(sims)), order[:, 0]]
    top2 = sims[np.arange(len(sims)), order[:, 1]]
    truth = [q["objectNumber"] for q in query_meta]
    in_cat = np.array([q["inCatalog"] for q in query_meta])
    correct1 = np.array([index_ids[order[i, 0]] == truth[i] for i in range(len(truth))])
    correct5 = np.array([truth[i] in {index_ids[j] for j in order[i, :5]} for i in range(len(truth))])

    out = {"overall": {"r1": float(correct1[in_cat].mean()), "r5": float(correct5[in_cat].mean())}}
    for level in ("easy", "medium", "hard"):
        m = in_cat & np.array([q["level"] == level for q in query_meta])
        out[level] = {"r1": float(correct1[m].mean()), "r5": float(correct5[m].mean())}

    # Open set: pick the threshold that lets only `far_target` of out-of-catalog queries through.
    neg_scores = np.sort(top1[~in_cat])[::-1]
    k = max(0, int(np.floor(far_target * len(neg_scores))))
    threshold = float(neg_scores[k]) + 1e-6 if len(neg_scores) else 0.0
    accepted = top1 >= threshold
    out["open_set"] = {
        "threshold": threshold,
        "out_of_catalog_accepted": float(accepted[~in_cat].mean()) if (~in_cat).any() else None,
        "in_catalog_spoken_correct": float((accepted & correct1)[in_cat].mean()),
        "in_catalog_spoken_wrong": float((accepted & ~correct1)[in_cat].mean()),
    }
    out["_ranked"] = [
        {"file": q["file"], "top5": [index_ids[j] for j in order[i, :5]], "scores": [round(float(sims[i, j]), 4) for j in order[i, :5]],
         "margin": round(float(top1[i] - top2[i]), 4)}
        for i, q in enumerate(query_meta)
    ]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", default=["mobileclip2_s0", "mobileclip2_s2", "dinov2_s", "dinov3_s", "siglip2_b16", "clip_b32"])
    ap.add_argument("--queries", default="queries")
    ap.add_argument("--data", default="../../data/vgm")
    ap.add_argument("--out", default="results")
    ap.add_argument("--batch", type=int, default=32)
    ap.add_argument("--modes", nargs="*", help="subset of full/oracle/detected (default: all)")
    args = ap.parse_args()

    manifest = json.load(open(os.path.join(args.queries, "manifest.json")))
    index, queries = manifest["index"], manifest["queries"]
    index_ids = [o["objectNumber"] for o in index]
    os.makedirs(args.out, exist_ok=True)

    ref_images = [pad_square(Image.open(os.path.join(args.data, o["image"])).convert("RGB")) for o in index]
    raw_queries = [Image.open(os.path.join(args.queries, q["file"])).convert("RGB") for q in queries]
    query_sets = {
        "full": [center_square(im) for im in raw_queries],
        "oracle": [pad_square(rectify(im, q["paintingQuad"])) for im, q in zip(raw_queries, queries)],
    }
    # Crops from Vision's rectangle detector (detect_crops.swift): the realistic version of "oracle".
    detected_dir = os.path.join(args.queries, "detected")
    if os.path.isdir(detected_dir):
        query_sets["detected"] = [pad_square(Image.open(os.path.join(detected_dir, q["file"])).convert("RGB")) for q in queries]
    if args.modes:
        query_sets = {k: v for k, v in query_sets.items() if k in args.modes}

    summary = {}
    for key in args.models:
        print(f"== {key}", flush=True)
        try:
            embed, size, n_params = load_model(key)
        except Exception as e:  # e.g. gated weights
            print(f"   skipped: {e}")
            summary[key] = {"error": str(e)[:300]}
            continue

        def embed_all(images):
            return np.concatenate([embed(images[i:i + args.batch]) for i in range(0, len(images), args.batch)])

        refs = embed_all(ref_images)
        result = {"params_m": round(n_params / 1e6, 1), "input": size, "dim": int(refs.shape[1])}

        # Single-image latency (batch 1, warm) on this Mac.
        for _ in range(5):
            embed([query_sets["full"][0]])
        if DEVICE == "mps":
            torch.mps.synchronize()
        times = []
        for im in query_sets["full"][:40]:
            t = time.perf_counter()
            embed([im])
            if DEVICE == "mps":
                torch.mps.synchronize()
            times.append((time.perf_counter() - t) * 1000)
        result["mac_latency_ms_median"] = round(statistics.median(times), 1)

        for mode, images in query_sets.items():
            q = embed_all(images)
            ev = evaluate(q @ refs.T, queries, index_ids)
            json.dump(ev.pop("_ranked"), open(os.path.join(args.out, f"ranked_{key}_{mode}.json"), "w"))
            result[mode] = ev
            print(f"   {mode:8s} R@1 {ev['overall']['r1']:.3f}  hard {ev['hard']['r1']:.3f}  "
                  f"open-set correct {ev['open_set']['in_catalog_spoken_correct']:.3f} wrong {ev['open_set']['in_catalog_spoken_wrong']:.3f}", flush=True)
        summary[key] = {**summary.get(key, {}), **result}
        del embed
        if DEVICE == "mps":
            torch.mps.empty_cache()

    path = os.path.join(args.out, "embeddings_summary.json")
    previous = json.load(open(path)) if os.path.exists(path) else {}
    for key, result in summary.items():  # merge per model so a partial rerun keeps other modes
        previous[key] = {**previous.get(key, {}), **result}
    json.dump(previous, open(path, "w"), indent=1)
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
