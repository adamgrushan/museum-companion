"""Synthesize "visitor photos" of on-view artworks from the museum's reference images.

Each reference image is framed, hung on a wall, photographed off-axis, lit badly,
partly occluded, blurred and JPEG-compressed, at three difficulty levels. The output is
a 720x1280 portrait frame, the same shape the app's camera feed produces.

Also writes the oracle crop (where the painting lies in the frame), so the benchmark
can show how much a "find the painting first" step would help.

Holds out a random set of on-view artworks from the reference index: queries of those
are "not in the catalog", which is how false identifications get measured.

Usage: python make_queries.py --data ../../data/vgm --out queries
"""

import argparse
import json
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

W, H = 720, 1280
LEVELS = {
    #          painting width share, max yaw/pitch deg, blur radius, glare p, occlusion p, overflow p
    "easy":   dict(scale=(0.70, 0.90), tilt=6,  blur=(0.0, 0.6), glare=0.10, occl=0.00, overflow=0.0),
    "medium": dict(scale=(0.50, 0.80), tilt=18, blur=(0.3, 1.4), glare=0.35, occl=0.20, overflow=0.10),
    "hard":   dict(scale=(0.35, 0.95), tilt=32, blur=(0.8, 2.6), glare=0.60, occl=0.45, overflow=0.30),
}
WALLS = [(44, 48, 52), (58, 66, 60), (232, 230, 224), (120, 32, 38), (26, 34, 52), (190, 182, 168)]
FRAMES = [None, (176, 141, 64), (40, 28, 20), (210, 205, 195), (20, 20, 20)]


def perspective_coeffs(src, dst):
    """Coefficients for PIL's PERSPECTIVE transform mapping dst quad → src quad."""
    matrix = []
    for (x, y), (u, v) in zip(dst, src):
        matrix.append([x, y, 1, 0, 0, 0, -u * x, -u * y])
        matrix.append([0, 0, 0, x, y, 1, -v * x, -v * y])
    a = np.array(matrix, dtype=np.float64)
    b = np.array(src, dtype=np.float64).reshape(8)
    return np.linalg.solve(a, b).tolist()


def project_quad(w, h, yaw, pitch, roll, cx, cy):
    """Corners of a w×h plane rotated in 3D and projected with a ~phone-camera focal length."""
    f = 1.1 * H  # roughly the main camera's field of view in portrait
    corners = np.array([[-w / 2, -h / 2, 0], [w / 2, -h / 2, 0], [w / 2, h / 2, 0], [-w / 2, h / 2, 0]])
    ry, rx, rz = map(math.radians, (yaw, pitch, roll))
    rot_y = np.array([[math.cos(ry), 0, math.sin(ry)], [0, 1, 0], [-math.sin(ry), 0, math.cos(ry)]])
    rot_x = np.array([[1, 0, 0], [0, math.cos(rx), -math.sin(rx)], [0, math.sin(rx), math.cos(rx)]])
    rot_z = np.array([[math.cos(rz), -math.sin(rz), 0], [math.sin(rz), math.cos(rz), 0], [0, 0, 1]])
    pts = corners @ (rot_z @ rot_x @ rot_y).T
    pts[:, 2] += f
    return [(cx + f * x / z, cy + f * y / z) for x, y, z in pts]


def render(ref, level, rng):
    p = LEVELS[level]
    # Wall with a soft lighting gradient.
    wall = np.array(rng.choice(WALLS), dtype=np.float32)
    yy = np.linspace(0, 1, H)[:, None, None]
    light = 1.0 + rng.uniform(-0.25, 0.15) * (yy - 0.3)
    canvas = np.clip(np.ones((H, W, 3), np.float32) * wall * light + rng.normal(0, 3, (H, W, 3)), 0, 255)
    img = Image.fromarray(canvas.astype(np.uint8))

    # Frame the painting.
    frame_color = rng.choice(FRAMES)
    pw, ph = ref.size
    if frame_color:
        border = int(max(pw, ph) * rng.uniform(0.03, 0.08))
        framed = Image.new("RGB", (pw + 2 * border, ph + 2 * border), frame_color)
        framed.paste(ref, (border, border))
        ImageDraw.Draw(framed).rectangle([border - 3, border - 3, pw + border + 2, ph + border + 2], outline=(0, 0, 0), width=3)
    else:
        border, framed = 0, ref

    # Size and position in the photo.
    scale = rng.uniform(*p["scale"])
    if rng.random() < p["overflow"]:
        scale = rng.uniform(1.0, 1.35)  # standing close to a big canvas: edges cut off
    target_w = W * scale
    target_h = target_w * framed.size[1] / framed.size[0]
    if target_h > H * 0.95 and scale <= 1.0:
        target_h = H * 0.95 * min(1.0, scale / 0.6)
        target_w = target_h * framed.size[0] / framed.size[1]
    cx = W / 2 + rng.uniform(-0.08, 0.08) * W
    cy = H / 2 + rng.uniform(-0.10, 0.10) * H
    yaw = rng.uniform(-p["tilt"], p["tilt"])
    pitch = rng.uniform(-p["tilt"] / 2, p["tilt"] / 2)
    roll = rng.uniform(-4, 4)
    quad = project_quad(target_w, target_h, yaw, pitch, roll, cx, cy)

    fw, fh = framed.size
    coeffs = perspective_coeffs([(0, 0), (fw, 0), (fw, fh), (0, fh)], quad)
    warped = framed.transform((W, H), Image.PERSPECTIVE, coeffs, Image.BICUBIC)
    mask = Image.new("L", (fw, fh), 255).transform((W, H), Image.PERSPECTIVE, coeffs, Image.BICUBIC)
    img.paste(warped, (0, 0), mask)

    # Painting-only quad (inside the frame) for the oracle crop.
    inner = [(border, border), (border + pw, border), (border + pw, border + ph), (border, border + ph)]
    sx, sy = target_w / fw, target_h / fh
    inner_quad = project_quad(pw * sx, ph * sy, yaw, pitch, roll, cx + (border + pw / 2 - fw / 2) * sx, cy + (border + ph / 2 - fh / 2) * sy)
    del inner

    # Varnish glare.
    if rng.random() < p["glare"]:
        glare = Image.new("L", (W, H), 0)
        gx, gy = rng.uniform(0.2, 0.8) * W, rng.uniform(0.2, 0.8) * H
        r = rng.uniform(0.08, 0.25) * W
        ImageDraw.Draw(glare).ellipse([gx - r, gy - r * 0.6, gx + r, gy + r * 0.6], fill=int(rng.uniform(70, 170)))
        glare = glare.filter(ImageFilter.GaussianBlur(r * 0.4))
        img = Image.composite(Image.new("RGB", (W, H), (255, 252, 240)), img, glare)

    # Another visitor's head/shoulders in the way.
    if rng.random() < p["occl"]:
        d = ImageDraw.Draw(img)
        hx = rng.uniform(0.1, 0.9) * W
        hr = rng.uniform(0.10, 0.18) * W
        top = H - rng.uniform(0.15, 0.35) * H
        shade = tuple(int(c) for c in rng.choice([(15, 15, 18), (60, 45, 40), (90, 90, 95)]))
        d.ellipse([hx - hr, top - hr, hx + hr, top + hr], fill=shade)
        d.rectangle([hx - 2.6 * hr, top + hr * 0.6, hx + 2.6 * hr, H], fill=shade)

    # Exposure, white balance, saturation.
    img = ImageEnhance.Brightness(img).enhance(rng.uniform(0.65, 1.15))
    img = ImageEnhance.Contrast(img).enhance(rng.uniform(0.75, 1.1))
    img = ImageEnhance.Color(img).enhance(rng.uniform(0.8, 1.15))
    arr = np.asarray(img).astype(np.float32)
    warmth = rng.uniform(-0.06, 0.12)
    arr[..., 0] *= 1 + warmth
    arr[..., 2] *= 1 - warmth
    arr += rng.normal(0, rng.uniform(1.5, 5.0), arr.shape)
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))

    img = img.filter(ImageFilter.GaussianBlur(rng.uniform(*p["blur"])))
    return img, inner_quad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="../../data/vgm")
    ap.add_argument("--out", default="queries")
    ap.add_argument("--holdout", type=int, default=40, help="on-view artworks removed from the index (negatives)")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--all-on-view", action="store_true", help="treat every artwork as on view (e.g. the Rijksmuseum set)")
    ap.add_argument("--sample", type=int, default=0, help="only use this many on-view artworks (0 = all)")
    args = ap.parse_args()

    rng = random.Random(args.seed)
    np_rng = np.random.default_rng(args.seed)

    class R:  # one RNG interface for both stdlib and numpy calls
        random = rng.random
        uniform = rng.uniform
        choice = rng.choice
        normal = np_rng.normal

    collection = json.load(open(os.path.join(args.data, "collection.json")))
    with_image = [o for o in collection if o.get("image") and os.path.exists(os.path.join(args.data, o["image"]))]
    on_view = [o for o in with_image if args.all_on_view or o.get("onView") or o.get("inOnViewSearch")]
    rng.shuffle(on_view)
    if args.sample:
        on_view = on_view[: args.sample]
    holdout = {o["objectNumber"] for o in on_view[: args.holdout]}

    from bench_embeddings import rectify  # same perspective correction the embedding benchmark uses

    os.makedirs(os.path.join(args.out, "oracle"), exist_ok=True)
    queries = []
    for obj in on_view:
        ref = Image.open(os.path.join(args.data, obj["image"])).convert("RGB")
        for level in LEVELS:
            img, quad = render(ref, level, R)
            name = f"{obj['objectNumber']}_{level}.jpg"
            img.save(os.path.join(args.out, name), quality=rng.randint(62, 88))
            rectify(img, quad).save(os.path.join(args.out, "oracle", name), quality=92)
            queries.append({
                "file": name,
                "objectNumber": obj["objectNumber"],
                "level": level,
                "inCatalog": obj["objectNumber"] not in holdout,
                "paintingQuad": [[round(x, 1), round(y, 1)] for x, y in quad],
            })

    index = [{"objectNumber": o["objectNumber"], "image": o["image"], "title": o.get("title")}
             for o in with_image if o["objectNumber"] not in holdout]
    json.dump({"queries": queries, "index": index, "holdout": sorted(holdout)},
              open(os.path.join(args.out, "manifest.json"), "w"), indent=1)
    print(f"{len(queries)} queries ({sum(not q['inCatalog'] for q in queries)} out-of-catalog), index of {len(index)} artworks")


if __name__ == "__main__":
    main()
