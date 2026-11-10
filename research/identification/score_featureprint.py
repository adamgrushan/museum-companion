"""Score bench_featureprint.swift output with the same metrics as bench_embeddings.py."""

import glob
import json
import os
import re

import numpy as np

from bench_embeddings import evaluate

QUERIES = "queries"
OUT = "results"

manifest = json.load(open(os.path.join(QUERIES, "manifest.json")))
by_file = {q["file"]: q for q in manifest["queries"]}
summary_path = os.path.join(OUT, "embeddings_summary.json")
summary = json.load(open(summary_path)) if os.path.exists(summary_path) else {}

for path in sorted(glob.glob(os.path.join(OUT, "featureprint_*_*.json"))):
    m = re.match(r"featureprint_(\w+?)_(full|oracle)\.json", os.path.basename(path))
    if not m:
        continue
    label, mode = m.groups()
    data = json.load(open(path))
    sims = np.array(data["sims"], dtype=np.float32)
    meta = [by_file[f] for f in data["files"]]
    ev = evaluate(sims, meta, data["index"])
    json.dump(ev.pop("_ranked"), open(os.path.join(OUT, f"ranked_featureprint_{label}_{mode}.json"), "w"))
    key = f"featureprint_{label}"
    entry = summary.setdefault(key, {"params_m": None, "dim": data["dim"], "input": None})
    entry[mode] = ev
    if mode == "full":
        entry["mac_latency_ms_median"] = round(data["latency_ms_median"], 1)
    print(f"{key:24s} {mode:6s} R@1 {ev['overall']['r1']:.3f} hard {ev['hard']['r1']:.3f} "
          f"open-set correct {ev['open_set']['in_catalog_spoken_correct']:.3f} wrong {ev['open_set']['in_catalog_spoken_wrong']:.3f}")

json.dump(summary, open(summary_path, "w"), indent=1)
