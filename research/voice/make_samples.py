"""Render the same narration with several free voices so they can be compared by ear.

The text is exactly what the app speaks for an artwork (title, creator line, writeup), built the
same way as Narrator.script(for:). Output: research/voice/samples/<voice>.m4a

Usage: ../.venv/bin/python make_samples.py [--artwork s0031V1962] [--engines apple kokoro]
"""

import argparse
import json
import os
import subprocess
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "samples")


def narration(artwork):
    """Title, then the museum's description (artist/date line only when there's no description)."""
    return ".\n".join([artwork["title"], artwork.get("writeup") or artwork.get("creatorInfo") or ""])


def to_m4a(wav, name):
    path = os.path.join(OUT, f"{name}.m4a")
    subprocess.run(["afconvert", "-f", "m4af", "-d", "aac", wav, path], check=True)
    return path


def apple(text, voices=("Samantha",)):
    for voice in voices:
        with tempfile.NamedTemporaryFile(suffix=".aiff") as aiff:
            subprocess.run(["say", "-v", voice, "-o", aiff.name, text], check=True)
            print("wrote", to_m4a(aiff.name, f"apple-{voice.lower()}"))


def kokoro(text, voices=("af_heart", "af_bella", "am_michael", "bf_emma", "bm_george")):
    import numpy as np
    import soundfile as sf
    from kokoro import KPipeline

    pipelines = {}
    for voice in voices:
        lang = voice[0]  # 'a' = American English, 'b' = British English
        pipeline = pipelines.setdefault(lang, KPipeline(lang_code=lang, repo_id="hexgrad/Kokoro-82M"))
        audio = np.concatenate([chunk.audio.numpy() for chunk in pipeline(text, voice=voice, speed=1.0)])
        with tempfile.NamedTemporaryFile(suffix=".wav") as wav:
            sf.write(wav.name, audio, 24000)
            print("wrote", to_m4a(wav.name, f"kokoro-{voice}"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--artwork", default="s0031V1962")  # Sunflowers
    ap.add_argument("--engines", nargs="+", default=["apple", "kokoro"])
    args = ap.parse_args()

    collection = json.load(open(os.path.join(ROOT, "MuseumCompanion/Resources/Collection/collection.json")))
    artwork = next(a for a in collection if a["id"] == args.artwork)
    text = narration(artwork)
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "script.txt"), "w") as f:
        f.write(text)
    for engine in args.engines:
        {"apple": apple, "kokoro": kokoro}[engine](text)


if __name__ == "__main__":
    main()
