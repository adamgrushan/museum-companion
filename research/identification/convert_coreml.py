"""Convert image encoders to Core ML and time them on this Mac's Neural Engine.

The M4's Neural Engine is in the same class as recent iPhones' (A17 Pro/A18 Pro), so these
numbers are a reasonable proxy for on-phone latency, far closer than PyTorch-on-MPS timings.

The .mlpackage files are app-ready: the input is an RGB image (so Vision can feed camera
pixel buffers straight in, handling resize/crop/orientation), normalisation is baked in,
and the output is an L2-normalised embedding.

Usage: python convert_coreml.py --models mobileclip2_s0 dinov2_s ...
"""

import argparse
import json
import os
import statistics
import time

import coremltools as ct
import numpy as np
import torch
from PIL import Image

OUT = "coreml"


class Encoder(torch.nn.Module):
    """Image in [0, 1] → normalised embedding, with the model's own mean/std folded in."""

    def __init__(self, key):
        super().__init__()
        if key.startswith(("mobileclip", "siglip", "clip")):
            import open_clip
            name, tag = {
                "mobileclip2_s0": ("MobileCLIP2-S0", "dfndr2b"),
                "mobileclip2_s2": ("MobileCLIP2-S2", "dfndr2b"),
                "siglip2_b16": ("ViT-B-16-SigLIP2-256", "webli"),
                "clip_b32": ("ViT-B-32", "openai"),
            }[key]
            model, _, pre = open_clip.create_model_and_transforms(name, pretrained=tag)
            self.net = model.visual.eval()
            try:  # MobileCLIP's FastViT blocks fold their train-time branches for inference
                from timm.utils.model import reparameterize_model
                self.net = reparameterize_model(self.net)
            except Exception:
                pass
            size = pre.transforms[0].size
            self.size = size if isinstance(size, int) else size[0]
            norm = next(t for t in pre.transforms if type(t).__name__ == "Normalize")
            mean, std = norm.mean, norm.std
            self.kind = "clip"
        else:
            import timm
            name = {"dinov2_s": "vit_small_patch14_dinov2.lvd142m", "dinov3_s": "vit_small_patch16_dinov3.lvd1689m"}[key]
            self.size = 224
            self.net = timm.create_model(name, pretrained=True, num_classes=0, img_size=self.size).eval()
            cfg = timm.data.resolve_data_config({}, model=self.net)
            mean, std = cfg["mean"], cfg["std"]
            self.kind = "dino"
        self.register_buffer("mean", torch.tensor(mean, dtype=torch.float32).view(1, 3, 1, 1))
        self.register_buffer("std", torch.tensor(std, dtype=torch.float32).view(1, 3, 1, 1))

    def forward(self, image):
        x = (image - self.mean) / self.std
        if self.kind == "clip":
            feats = self.net(x)
        else:
            tokens = self.net.forward_features(x)
            n = getattr(self.net, "num_prefix_tokens", 1)
            feats = torch.cat([tokens[:, 0], tokens[:, n:].mean(dim=1)], dim=-1)
        # Raw features out: the app L2-normalises in fp32. Doing it in the model overflows fp16
        # (sum of squares > 65504) on the CPU path and returns NaN.
        return feats


def fp32_until_layer_norm(count):
    """fp16 everywhere except the ops before the `count`-th layer_norm, which stay fp32.

    fp32 ops can't run on the Neural Engine, so this pins the start of the network to the
    CPU/GPU deterministically. Relies on the fp16 pass visiting ops in program order.
    """
    seen = {"layer_norms": 0}

    def selector(op):  # True = cast to fp16
        if op.op_type == "layer_norm":
            seen["layer_norms"] += 1
        return seen["layer_norms"] >= count

    return ct.transform.FP16ComputePrecision(op_selector=selector)


# How to build each model's "fp16" (Neural Engine) variant.
#
# DINOv3: in plain fp16 the Neural Engine returns silently wrong embeddings (cosine ~0.7 vs PyTorch)
# and the CPU returns NaN. Bisecting showed the error starts in block 0's attention (with rotary
# position encoding) and later blocks amplify it. Keeping just that attention in fp32 (everything
# before the 2nd layer_norm) makes it exact on Neural Engine, GPU and CPU, at 2.4 ms on the M4.
FP16_RECIPES = {
    "dinov3_s": lambda: fp32_until_layer_norm(2),
}


def convert(enc, precision=ct.precision.FLOAT16):
    example = torch.rand(1, 3, enc.size, enc.size)
    kwargs = dict(
        inputs=[ct.ImageType(name="image", shape=example.shape, scale=1 / 255.0, color_layout=ct.colorlayout.RGB)],
        outputs=[ct.TensorType(name="embedding", dtype=np.float32)],
        compute_precision=precision() if callable(precision) else precision,
        minimum_deployment_target=ct.target.iOS18,
    )
    try:
        # torch.export is coremltools' preferred path for recent PyTorch versions.
        with torch.no_grad():
            exported = torch.export.export(enc, (example,)).run_decompositions({})
        return ct.convert(exported, **kwargs)
    except Exception as e:
        print(f"   torch.export path failed ({str(e)[:160]}); trying TorchScript", flush=True)
        with torch.no_grad():
            traced = torch.jit.trace(enc, example)
        return ct.convert(traced, **kwargs)


def time_model(mlmodel, image, runs=60):
    x = {"image": image}
    for _ in range(10):
        mlmodel.predict(x)
    times = []
    for _ in range(runs):
        t = time.perf_counter()
        mlmodel.predict(x)
        times.append((time.perf_counter() - t) * 1000)
    return round(statistics.median(times), 2)


COMPUTE_UNITS = [
    ("all", ct.ComputeUnit.ALL),
    ("ane", ct.ComputeUnit.CPU_AND_NE),
    ("gpu", ct.ComputeUnit.CPU_AND_GPU),
    ("cpu", ct.ComputeUnit.CPU_ONLY),
]


def measure(enc, path, probe, ref):
    """Parity with PyTorch (cosine; NaN = broken) and latency on each compute-unit setting."""
    r = {"input": enc.size,
         "size_mb": round(sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(path) for f in fs) / 1e6, 1)}
    for label, units in COMPUTE_UNITS:
        model = ct.models.MLModel(path, compute_units=units)
        got = np.asarray(model.predict({"image": probe})["embedding"]).ravel()
        r[f"parity_{label}"] = round(float(np.dot(ref, got) / (np.linalg.norm(ref) * np.linalg.norm(got))), 5)
        r[f"{label}_ms"] = time_model(model, probe)
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", default=["mobileclip2_s0", "mobileclip2_s2", "dinov2_s"])
    ap.add_argument("--both", action="store_true",
                    help="save <key>_fp16 (Neural Engine) and <key>_fp32 (fallback) side by side")
    args = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    os.makedirs("results", exist_ok=True)

    path_json = os.path.join("results", "coreml_latency.json")
    results = json.load(open(path_json)) if os.path.exists(path_json) else {}
    for key in args.models:
        print(f"== {key}", flush=True)
        enc = Encoder(key).eval()
        probe = Image.fromarray((np.random.rand(enc.size, enc.size, 3) * 255).astype(np.uint8))
        tensor = torch.from_numpy(np.asarray(probe, dtype=np.float32) / 255.0).permute(2, 0, 1)[None]
        with torch.no_grad():
            ref = enc(tensor).numpy().ravel()

        fp16 = FP16_RECIPES.get(key, ct.precision.FLOAT16)
        if args.both:
            for suffix, precision in (("fp16", fp16), ("fp32", ct.precision.FLOAT32)):
                path = os.path.join(OUT, f"{key}_{suffix}.mlpackage")
                convert(enc, precision).save(path)
                results[f"{key}_{suffix}"] = r = measure(enc, path, probe, ref)
                print(f"   {suffix}: {r}", flush=True)
        else:
            # fp16 is what the Neural Engine runs. Some models (DINOv3) overflow fp16 on Core ML's CPU
            # path and return NaN, and Core ML can fall back to the CPU on a device, so then ship fp32.
            path = os.path.join(OUT, f"{key}.mlpackage")
            for precision in (fp16, ct.precision.FLOAT32):
                convert(enc, precision).save(path)
                r = measure(enc, path, probe, ref)
                r["precision"] = "fp32" if precision == ct.precision.FLOAT32 else "fp16"
                if np.isfinite(r["parity_cpu"]) and r["parity_cpu"] > 0.99:
                    break
                print(f"   fp16 breaks on CPU (parity {r['parity_cpu']}); using fp32", flush=True)
            results[key] = r
            print(f"   {r}", flush=True)
        json.dump(results, open(path_json, "w"), indent=1)


if __name__ == "__main__":
    main()
