"""Combine whole-frame and detected-crop rankings: per photo, trust whichever view is more confident."""
import json
import numpy as np

manifest = {q["file"]: q for q in json.load(open("queries/manifest.json"))["queries"]}
out = {}
for model in ["dinov3_s", "mobileclip2_s0", "mobileclip2_s2", "dinov2_s"]:
    full = {r["file"]: r for r in json.load(open(f"results/ranked_{model}_full.json"))}
    det = {r["file"]: r for r in json.load(open(f"results/ranked_{model}_detected.json"))}
    files = list(manifest)
    best = [full[f] if full[f]["scores"][0] >= det[f]["scores"][0] else det[f] for f in files]
    top1 = np.array([b["scores"][0] for b in best])
    in_cat = np.array([manifest[f]["inCatalog"] for f in files])
    correct = np.array([b["top5"][0] == manifest[f]["objectNumber"] for b, f in zip(best, files)])
    hard = np.array([manifest[f]["level"] == "hard" for f in files])
    neg = np.sort(top1[~in_cat])[::-1]
    thr = neg[int(0.02 * len(neg))] + 1e-6
    acc = top1 >= thr
    out[model] = {"r1": float(correct[in_cat].mean()), "r1_hard": float(correct[in_cat & hard].mean()),
                  "threshold": float(thr), "in_catalog_spoken_correct": float((acc & correct)[in_cat].mean()),
                  "in_catalog_spoken_wrong": float((acc & ~correct)[in_cat].mean())}
    print(f"{model:15s} R@1 {out[model]['r1']:.3f} hard {out[model]['r1_hard']:.3f} | at 2% FAR: correct {out[model]['in_catalog_spoken_correct']:.3f} wrong {out[model]['in_catalog_spoken_wrong']:.3f} (thr {thr:.3f})")
json.dump(out, open("results/combined_views.json", "w"), indent=1)
