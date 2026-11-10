"""Build the Foundation Models task list and score its results.

  python fm_tasks.py build --ranked results/ranked_<model>_full.json   → results/fm_tasks.json
  python fm_tasks.py score                                              → prints + results/fm_summary.json
"""

import difflib
import json
import os
import random
import re
import statistics
import sys

DATA = "../../data/vgm"
QUERIES = "queries"
OUT = "results"


def load_meta():
    collection = {o["objectNumber"]: o for o in json.load(open(os.path.join(DATA, "collection.json")))}
    manifest = json.load(open(os.path.join(QUERIES, "manifest.json")))
    return collection, {q["file"]: q for q in manifest["queries"]}


def build(ranked_path, per_level=20, negatives=20, seed=3):
    collection, queries = load_meta()
    ranked = {r["file"]: r for r in json.load(open(ranked_path))}
    rng = random.Random(seed)
    files = []
    for level in ("easy", "medium", "hard"):
        pool = [f for f, q in queries.items() if q["inCatalog"] and q["level"] == level]
        files += rng.sample(pool, min(per_level, len(pool)))
    neg_pool = [f for f, q in queries.items() if not q["inCatalog"]]
    files += rng.sample(neg_pool, min(negatives, len(neg_pool)))
    tasks = [{
        "file": f,
        "candidates": [{"id": cid, "title": collection[cid]["title"], "creatorInfo": collection[cid].get("creatorInfo")}
                       for cid in ranked[f]["top5"]],
    } for f in files]
    json.dump(tasks, open(os.path.join(OUT, "fm_tasks.json"), "w"), indent=1)
    print(f"{len(tasks)} tasks → {OUT}/fm_tasks.json")


def norm(s):
    return re.sub(r"[^a-z0-9 ]", "", (s or "").lower().replace("‘", "").replace("’", "")).strip()


def score():
    collection, queries = load_meta()
    rows = json.load(open(os.path.join(OUT, "fm_results.json")))
    stats = {}
    for r in rows:
        q = queries[r["file"]]
        group = q["level"] if q["inCatalog"] else "out_of_catalog"
        s = stats.setdefault(group, {"n": 0, "zs_correct": 0, "zs_answered": 0, "rr_correct": 0, "zs_ms": [], "rr_ms": []})
        s["n"] += 1
        truth = norm(collection[q["objectNumber"]]["title"])
        guess = norm(r.get("zeroshot_title"))
        if guess:
            s["zs_answered"] += 1
        if q["inCatalog"] and guess and (guess == truth or difflib.SequenceMatcher(None, guess, truth).ratio() >= 0.8):
            s["zs_correct"] += 1
        pick = r.get("rerank_pick")
        if (q["inCatalog"] and pick == q["objectNumber"]) or (not q["inCatalog"] and pick == ""):
            s["rr_correct"] += 1
        if "zeroshot_ms" in r:
            s["zs_ms"].append(r["zeroshot_ms"])
        if "rerank_ms" in r:
            s["rr_ms"].append(r["rerank_ms"])

    summary = {}
    for group, s in stats.items():
        summary[group] = {
            "n": s["n"],
            "zeroshot_accuracy": round(s["zs_correct"] / s["n"], 3),
            "zeroshot_answered": round(s["zs_answered"] / s["n"], 3),
            "rerank_accuracy": round(s["rr_correct"] / s["n"], 3),
            "zeroshot_ms_median": round(statistics.median(s["zs_ms"])) if s["zs_ms"] else None,
            "rerank_ms_median": round(statistics.median(s["rr_ms"])) if s["rr_ms"] else None,
        }
        print(group, summary[group])
    all_ms = [m for s in stats.values() for m in s["zs_ms"] + s["rr_ms"]]
    if all_ms:
        all_ms.sort()
        summary["latency_ms"] = {"median": round(statistics.median(all_ms)), "p90": round(all_ms[int(0.9 * (len(all_ms) - 1))])}
        print("latency", summary["latency_ms"])
    json.dump(summary, open(os.path.join(OUT, "fm_summary.json"), "w"), indent=1)


if __name__ == "__main__":
    if sys.argv[1] == "build":
        build(sys.argv[sys.argv.index("--ranked") + 1])
    else:
        score()
