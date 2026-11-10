"""Benchmark cloud vision LLMs (Gemini, Claude) on the same task list as the Foundation Models run.

Only runs the providers whose API key is set in the environment:
  GEMINI_API_KEY      → Gemini models via the Generative Language REST API
  ANTHROPIC_API_KEY   → Claude models via the Messages API

Measures wall-clock latency from this machine (network included, like the app would see) and
scores zero-shot identification the same way fm_tasks.py does.

Usage: python bench_cloud.py --gemini-model gemini-3-flash --claude-model claude-haiku-5-5 [--limit 40]
"""

import argparse
import base64
import json
import os
import statistics
import time
import urllib.request

from fm_tasks import load_meta, norm
import difflib

QUERIES = "queries"
PROMPT = ("Which artwork is shown in this museum photo? Reply with JSON only: "
          '{"title": "...", "artist": "..."} — use empty strings if you are not sure.')


def post(url, headers, body):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json", **headers})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read())


def ask_gemini(model, image_b64):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    body = {"contents": [{"parts": [{"text": PROMPT}, {"inline_data": {"mime_type": "image/jpeg", "data": image_b64}}]}],
            "generationConfig": {"responseMimeType": "application/json", "maxOutputTokens": 100}}
    data = post(url, {"x-goog-api-key": os.environ["GEMINI_API_KEY"]}, body)
    return data["candidates"][0]["content"]["parts"][0]["text"]


def ask_claude(model, image_b64):
    body = {"model": model, "max_tokens": 100, "messages": [{"role": "user", "content": [
        {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": image_b64}},
        {"type": "text", "text": PROMPT}]}]}
    data = post("https://api.anthropic.com/v1/messages",
                {"x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01"}, body)
    return data["content"][0]["text"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gemini-model")
    ap.add_argument("--claude-model")
    ap.add_argument("--limit", type=int, default=80)
    args = ap.parse_args()

    collection, queries = load_meta()
    tasks = json.load(open("results/fm_tasks.json"))[: args.limit]
    providers = []
    if args.gemini_model and os.environ.get("GEMINI_API_KEY"):
        providers.append(("gemini", args.gemini_model, ask_gemini))
    if args.claude_model and os.environ.get("ANTHROPIC_API_KEY"):
        providers.append(("claude", args.claude_model, ask_claude))
    if not providers:
        print("No provider to run: set GEMINI_API_KEY and/or ANTHROPIC_API_KEY and pass the model flags.")
        return

    summary = {}
    for name, model, ask in providers:
        times, correct, n_in = [], 0, 0
        for t in tasks:
            q = queries[t["file"]]
            with open(os.path.join(QUERIES, t["file"]), "rb") as f:
                b64 = base64.b64encode(f.read()).decode()
            start = time.perf_counter()
            try:
                text = ask(model, b64)
            except Exception as e:
                print(f"{name} {t['file']}: {e}")
                continue
            times.append((time.perf_counter() - start) * 1000)
            try:
                guess = norm(json.loads(text.strip().strip("`").removeprefix("json")).get("title"))
            except Exception:
                guess = norm(text)
            if q["inCatalog"]:
                n_in += 1
                truth = norm(collection[q["objectNumber"]]["title"])
                if guess and (guess == truth or difflib.SequenceMatcher(None, guess, truth).ratio() >= 0.8):
                    correct += 1
        times.sort()
        summary[f"{name}:{model}"] = {
            "in_catalog_accuracy": round(correct / max(n_in, 1), 3),
            "latency_ms_median": round(statistics.median(times)) if times else None,
            "latency_ms_p90": round(times[int(0.9 * (len(times) - 1))]) if times else None,
            "n": len(times),
        }
        print(name, model, summary[f"{name}:{model}"])
    json.dump(summary, open("results/cloud_summary.json", "w"), indent=1)


if __name__ == "__main__":
    main()
