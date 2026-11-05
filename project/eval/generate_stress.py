"""Stress-test generator: perturbed copies of TUM-format RGB-D sequences.

Each variant keeps the ground truth of the source sequence, so failures are
measured (ATE/RPE), not just observed. Only the RGB images are perturbed;
depth images and ground truth are referenced from the source sequence through
relative paths in the variant's associations.txt (no copies, saves disk).

Every perturbation is deterministic: frame i of a variant is generated with a
RNG seeded by (seed, variant name, i), so rerunning gives identical images.

Usage (from the project folder, Windows venv):
  .venv-win\\Scripts\\python eval\\generate_stress.py data\\tum\\rgbd_dataset_freiburg3_walking_xyz --list
  .venv-win\\Scripts\\python eval\\generate_stress.py data\\tum\\rgbd_dataset_freiburg3_walking_xyz --variants dark_2 blur_2
  .venv-win\\Scripts\\python eval\\generate_stress.py <seq> --variants core
  .venv-win\\Scripts\\python eval\\generate_stress.py <seq> --variants all --preview
"""
import argparse
import hashlib
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from associate import associate_sequence  # noqa: E402

FPS = 30.0  # TUM and Bonn are recorded at 30 Hz


# --------------------------------------------------------------------------- #
# Perturbations. Each takes a uint8 BGR image and returns a uint8 BGR image.  #
# `i` = frame index, `n` = number of frames, `rng` = per-frame seeded RNG.    #
# --------------------------------------------------------------------------- #
def _to_u8(x):
    return np.clip(np.rint(x), 0, 255).astype(np.uint8)


def p_gain(img, i, n, rng, gain):
    """Global exposure change (under- or over-exposure, with clipping)."""
    return _to_u8(img.astype(np.float32) * gain)


def p_lowlight(img, i, n, rng, gain, read_sigma, full_well=1000.0):
    """Low light: fewer photons -> shot noise (Poisson) + sensor read noise, then auto-gain back."""
    x = img.astype(np.float32) / 255.0 * gain                  # scene irradiance in [0, gain]
    photons = rng.poisson(x * full_well).astype(np.float32)   # shot noise
    x = photons / full_well
    x = x * 255.0 + rng.normal(0.0, read_sigma, img.shape)     # read noise (8-bit units)
    return _to_u8(x / gain)                                     # camera auto-gain amplifies noise


def p_flicker(img, i, n, rng, amp, hz):
    """Periodic illumination change (e.g. lights flickering / auto-exposure hunting)."""
    g = 1.0 + amp * np.sin(2 * np.pi * hz * i / FPS)
    return _to_u8(img.astype(np.float32) * g)


def p_light_switch(img, i, n, rng, level, ramp_frames=3):
    """Lights switched off halfway through the sequence (sudden global darkening)."""
    t0 = n // 2
    a = np.clip((i - t0) / ramp_frames, 0.0, 1.0)
    g = 1.0 - a * (1.0 - level)
    return _to_u8(img.astype(np.float32) * g)


def p_noise(img, i, n, rng, sigma):
    """Additive Gaussian sensor noise."""
    return _to_u8(img.astype(np.float32) + rng.normal(0.0, sigma, img.shape))


def p_blur(img, i, n, rng, length):
    """Linear motion blur with a random direction per frame (camera shake)."""
    k = np.zeros((length, length), np.float32)
    k[length // 2, :] = 1.0
    angle = rng.uniform(0, 180)
    rot = cv2.getRotationMatrix2D((length / 2 - 0.5, length / 2 - 0.5), angle, 1.0)
    k = cv2.warpAffine(k, rot, (length, length))
    k /= max(k.sum(), 1e-6)
    return cv2.filter2D(img, -1, k, borderType=cv2.BORDER_REFLECT)


def p_lowres(img, i, n, rng, factor):
    """Low-resolution sensor: downsample by `factor`, upsample back (intrinsics unchanged)."""
    h, w = img.shape[:2]
    small = cv2.resize(img, (w // factor, h // factor), interpolation=cv2.INTER_AREA)
    return cv2.resize(small, (w, h), interpolation=cv2.INTER_LINEAR)


def p_jpeg(img, i, n, rng, quality):
    """Heavy compression, as when streaming a phone camera over Wi-Fi."""
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, quality])
    return cv2.imdecode(buf, cv2.IMREAD_COLOR)


FUNCS = {
    "dark": p_gain, "bright": p_gain, "lowlight": p_lowlight, "flicker": p_flicker,
    "lightswitch": p_light_switch, "noise": p_noise, "blur": p_blur,
    "lowres": p_lowres, "jpeg": p_jpeg,
}

# name -> {level: params}. Level 1 = mild, 3 = severe.
LEVELS = {
    "dark":        {1: dict(gain=0.6), 2: dict(gain=0.35), 3: dict(gain=0.2)},
    "bright":      {1: dict(gain=1.5), 2: dict(gain=2.0), 3: dict(gain=3.0)},
    "lowlight":    {1: dict(gain=0.3, read_sigma=2.0), 2: dict(gain=0.15, read_sigma=3.0),
                    3: dict(gain=0.07, read_sigma=4.0)},
    "flicker":     {1: dict(amp=0.2, hz=0.5), 2: dict(amp=0.4, hz=1.0), 3: dict(amp=0.6, hz=2.0)},
    "lightswitch": {1: dict(level=0.6), 2: dict(level=0.35), 3: dict(level=0.15)},
    "noise":       {1: dict(sigma=8.0), 2: dict(sigma=16.0), 3: dict(sigma=30.0)},
    "blur":        {1: dict(length=7), 2: dict(length=15), 3: dict(length=25)},
    "lowres":      {1: dict(factor=2), 2: dict(factor=4), 3: dict(factor=8)},
    "jpeg":        {1: dict(quality=30), 2: dict(quality=12), 3: dict(quality=5)},
    # Frame dropping changes which frames are used, not the pixels (no images written).
    "framedrop":   {1: dict(stride=2), 2: dict(stride=3), 3: dict(stride=5)},
}

CORE = ["dark_2", "lowlight_2", "lightswitch_2", "noise_2", "blur_2", "lowres_2", "jpeg_2", "framedrop_2"]


def all_variants():
    return [f"{k}_{lv}" for k in LEVELS for lv in LEVELS[k]]


def parse_variant(v):
    kind, lv = v.rsplit("_", 1)
    return kind, int(lv), LEVELS[kind][int(lv)]


def frame_rng(seed, variant, i):
    h = hashlib.sha256(f"{seed}|{variant}|{i}".encode()).digest()
    return np.random.default_rng(int.from_bytes(h[:8], "little"))


def _work(job):
    src, dst, kind, params, variant, i, n, seed = job
    img = cv2.imread(src, cv2.IMREAD_COLOR)
    if img is None:
        raise FileNotFoundError(src)
    out = FUNCS[kind](img, i, n, frame_rng(seed, variant, i), **params)
    cv2.imwrite(dst, out, [cv2.IMWRITE_PNG_COMPRESSION, 1])
    return i


def make_variant(seq_dir, out_root, variant, seed=0, workers=None):
    seq_dir = Path(seq_dir).resolve()
    kind, level, params = parse_variant(variant)
    out_dir = Path(out_root).resolve() / f"{seq_dir.name}__{variant}"
    rows = associate_sequence(seq_dir)
    n = len(rows)
    # relative path from the variant folder back to the source sequence
    rel_src = Path(os.path.relpath(seq_dir, out_dir)).as_posix()

    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    if kind == "framedrop":
        keep = rows[:: params["stride"]]
        lines = [f"{a:.6f} {rel_src}/{r} {b:.6f} {rel_src}/{d}" for a, r, b, d in keep]
        n_written = 0
    else:
        (out_dir / "rgb").mkdir(exist_ok=True)
        jobs = []
        lines = []
        for i, (a, r, b, d) in enumerate(rows):
            dst_rel = f"rgb/{Path(r).name}"
            lines.append(f"{a:.6f} {dst_rel} {b:.6f} {rel_src}/{d}")
            dst = out_dir / dst_rel
            if not dst.exists():
                jobs.append((str(seq_dir / r), str(dst), kind, params, variant, i, n, seed))
        with ProcessPoolExecutor(max_workers=workers) as ex:
            list(ex.map(_work, jobs, chunksize=16))
        n_written = len(jobs)

    (out_dir / "associations.txt").write_text("\n".join(lines) + "\n", newline="\n")
    manifest = dict(
        source=str(seq_dir), variant=variant, perturbation=kind, level=level, params=params,
        seed=seed, frames=len(lines), images_written=n_written, applies_to="rgb only",
        groundtruth=f"{rel_src}/groundtruth.txt", doc=FUNCS[kind].__doc__ if kind in FUNCS else
        "Frame dropping: keep every `stride`-th associated frame (simulates low frame rate / fast motion).",
        seconds=round(time.time() - t0, 1),
    )
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2))
    return out_dir, manifest


def make_preview(seq_dir, variants, out_path, frame_idx=None, seed=0):
    """Contact sheet: the same frame under every variant (for the report / slides)."""
    rows = associate_sequence(seq_dir)
    n = len(rows)
    i = n // 2 + 5 if frame_idx is None else frame_idx
    img = cv2.imread(str(Path(seq_dir) / rows[i][1]), cv2.IMREAD_COLOR)
    tiles = [("original", img)]
    for v in variants:
        kind, _, params = parse_variant(v)
        if kind == "framedrop":
            continue
        tiles.append((v, FUNCS[kind](img, i, n, frame_rng(seed, v, i), **params)))
    th, tw = 240, 320
    cols = 6
    rows_n = -(-len(tiles) // cols)
    sheet = np.full((rows_n * (th + 24), cols * tw, 3), 255, np.uint8)
    for k, (name, t) in enumerate(tiles):
        r, c = divmod(k, cols)
        y, x = r * (th + 24), c * tw
        sheet[y:y + th, x:x + tw] = cv2.resize(t, (tw, th), interpolation=cv2.INTER_AREA)
        cv2.putText(sheet, name, (x + 6, y + th + 18), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 1, cv2.LINE_AA)
    cv2.imwrite(str(out_path), sheet)
    return out_path


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("seq_dir", help="TUM-format sequence folder (rgb.txt, depth.txt, groundtruth.txt)")
    ap.add_argument("--variants", nargs="+", default=["core"],
                    help="variant names like blur_2, or 'core' / 'all' / a kind name like 'blur' (all its levels)")
    ap.add_argument("--out", default=str(Path(__file__).resolve().parents[1] / "data" / "stress"))
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--list", action="store_true", help="list available variants and exit")
    ap.add_argument("--preview", action="store_true", help="only write a contact-sheet preview image")
    a = ap.parse_args()

    if a.list:
        for k, lv in LEVELS.items():
            print(f"{k:12s} " + "  ".join(f"{k}_{i}={p}" for i, p in lv.items()))
        print("\ncore =", " ".join(CORE))
        return

    variants = []
    for v in a.variants:
        if v == "core":
            variants += CORE
        elif v == "all":
            variants += all_variants()
        elif v in LEVELS:
            variants += [f"{v}_{i}" for i in LEVELS[v]]
        else:
            parse_variant(v)  # validates
            variants.append(v)
    variants = list(dict.fromkeys(variants))

    seq = Path(a.seq_dir)
    if a.preview:
        Path(a.out).mkdir(parents=True, exist_ok=True)
        p = make_preview(seq, variants, Path(a.out) / f"{seq.resolve().name}__preview.png", seed=a.seed)
        print(f"preview -> {p}")
        return

    for v in variants:
        out_dir, m = make_variant(seq, a.out, v, seed=a.seed, workers=a.workers)
        print(f"{v:15s} {m['frames']:5d} frames, {m['images_written']:5d} written, {m['seconds']:6.1f}s -> {out_dir}")


if __name__ == "__main__":
    main()
