"""Evaluate Depth Anything V2-Small (OpenVINO) against RGB-D sensor depth, and benchmark speed.

Accuracy (on every --stride-th associated frame of each sequence):
  dense  : scale/shift fitted on all valid sensor pixels (standard affine-invariant protocol;
           upper bound on what alignment can achieve)
  sparse : scale/shift fitted on only --sparse random valid pixels (mimics the monocular
           system, where only sparse SLAM map points have known depth)
Metrics: AbsRel, RMSE (m), delta<1.25, on sensor pixels with 0.1 m < depth < 10 m.

Speed (--bench): mean/median latency per device x input height x precision.

Usage:
  python eval/eval_depth.py accuracy data/tum/rgbd_dataset_freiburg3_walking_xyz --device GPU --height 364
  python eval/eval_depth.py bench --devices CPU GPU --heights 518 364 266 196 --precisions fp16 fp32 int8
"""
import argparse
import csv
import json
import sys
import time
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "eval"))
from associate import associate_sequence  # noqa: E402
from improved.depth import DepthAnythingV2, fit_inverse_depth, to_metric  # noqa: E402

DEPTH_FACTOR = 5000.0  # TUM and Bonn


def metrics(pred, gt, valid):
    p, g = pred[valid], gt[valid]
    ok = p > 0
    p, g = p[ok], g[ok]
    ratio = np.maximum(p / g, g / p)
    return dict(absrel=float(np.mean(np.abs(p - g) / g)),
                rmse=float(np.sqrt(np.mean((p - g) ** 2))),
                delta1=float(np.mean(ratio < 1.25)))


def accuracy(a):
    net = DepthAnythingV2(a.device, a.height, a.precision)
    rng = np.random.default_rng(0)
    rows = []
    for seq in a.seqs:
        seq = Path(seq)
        frames = associate_sequence(seq)[:: a.stride]
        for k, (t, rgb_rel, _, d_rel) in enumerate(frames):
            img = cv2.imread(str(seq / rgb_rel))
            gt = cv2.imread(str(seq / d_rel), cv2.IMREAD_UNCHANGED).astype(np.float32) / DEPTH_FACTOR
            valid = (gt > 0.1) & (gt < 10.0)
            t0 = time.perf_counter()
            disp = net(img)
            ms = (time.perf_counter() - t0) * 1000
            ad, bd = fit_inverse_depth(disp, gt, valid)
            dense = metrics(to_metric(disp, ad, bd), gt, valid)
            ys, xs = np.nonzero(valid)
            pick = rng.choice(len(ys), size=min(a.sparse, len(ys)), replace=False)
            sm = np.zeros_like(valid)
            sm[ys[pick], xs[pick]] = True
            as_, bs = fit_inverse_depth(disp, gt, sm)
            sparse = metrics(to_metric(disp, as_, bs), gt, valid)
            rows.append(dict(seq=seq.name, t=t, ms=ms,
                             **{f"dense_{k2}": v for k2, v in dense.items()},
                             **{f"sparse_{k2}": v for k2, v in sparse.items()}))
            if k == len(frames) // 2 and a.vis:
                save_vis(img, gt, to_metric(disp, as_, bs), Path(a.vis) / f"{seq.name}_depth_vis.png")
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    summ = {}
    for seq in sorted({r["seq"] for r in rows}):
        rs = [r for r in rows if r["seq"] == seq]
        summ[seq] = {k: float(np.mean([r[k] for r in rs])) for k in rows[0] if k not in ("seq", "t")}
        summ[seq]["frames"] = len(rs)
    print(json.dumps(dict(config=dict(device=a.device, height=a.height, precision=a.precision,
                                      input=[net.h, net.w], sparse_points=a.sparse), results=summ), indent=1))
    Path(str(out).replace(".csv", "_summary.json")).write_text(json.dumps(summ, indent=1))


def save_vis(img, gt, pred, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    vmax = np.percentile(gt[gt > 0], 98)

    def cm(d):
        x = np.clip(d / vmax, 0, 1)
        c = cv2.applyColorMap((255 * (1 - x)).astype(np.uint8), cv2.COLORMAP_TURBO)
        c[d <= 0] = 0
        return c

    err = np.zeros_like(gt)
    v = (gt > 0) & (pred > 0)
    err[v] = np.abs(pred[v] - gt[v]) / gt[v]
    e = cv2.applyColorMap((255 * np.clip(err / 0.3, 0, 1)).astype(np.uint8), cv2.COLORMAP_INFERNO)
    e[~v] = 0
    tiles = [img, cm(gt), cm(pred), e]
    names = ["RGB", "sensor depth", "DA-V2-S (sparse-aligned)", "rel. error (0-30%)"]
    for t, n in zip(tiles, names):
        cv2.putText(t, n, (8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2, cv2.LINE_AA)
    cv2.imwrite(str(path), np.hstack(tiles))


def bench(a):
    img = np.random.default_rng(0).integers(0, 255, (480, 640, 3), np.uint8)
    res = []
    for dev in a.devices:
        for prec in a.precisions:
            for h in a.heights:
                try:
                    net = DepthAnythingV2(dev, h, prec)
                except Exception as ex:  # e.g. unsupported combination
                    print(f"{dev} {prec} {h}: skipped ({ex})")
                    continue
                for _ in range(5):
                    net(img)
                ts = []
                for _ in range(a.iters):
                    t0 = time.perf_counter()
                    net(img)
                    ts.append((time.perf_counter() - t0) * 1000)
                r = dict(device=dev, precision=prec, height=h, input=f"{net.h}x{net.w}",
                         mean_ms=float(np.mean(ts)), median_ms=float(np.median(ts)), fps=1000 / float(np.median(ts)))
                res.append(r)
                print(f"{dev:4s} {prec:5s} in={r['input']:8s} median {r['median_ms']:7.1f} ms  ({r['fps']:5.1f} FPS)")
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=1))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("accuracy")
    p.add_argument("seqs", nargs="+")
    p.add_argument("--device", default="GPU")
    p.add_argument("--height", type=int, default=364)
    p.add_argument("--precision", default="fp16")
    p.add_argument("--stride", type=int, default=10)
    p.add_argument("--sparse", type=int, default=200)
    p.add_argument("--out", default=str(ROOT / "results" / "depth" / "accuracy.csv"))
    p.add_argument("--vis", default=str(ROOT / "results" / "depth" / "vis"))
    b = sub.add_parser("bench")
    b.add_argument("--devices", nargs="+", default=["CPU", "GPU"])
    b.add_argument("--heights", nargs="+", type=int, default=[518, 364, 266, 196])
    b.add_argument("--precisions", nargs="+", default=["fp16", "fp32", "int8"])
    b.add_argument("--iters", type=int, default=30)
    b.add_argument("--out", default=str(ROOT / "results" / "depth" / "bench.json"))
    a = ap.parse_args()
    accuracy(a) if a.cmd == "accuracy" else bench(a)


if __name__ == "__main__":
    main()
