"""Visualise the dynamic masks NGD-SLAM used, next to per-frame tracking error.

Inputs: a TUM-format sequence, a folder of dumped masks (<timestamp>.png, from the
NGD_DUMP_MASKS instrumentation patch), and the estimated trajectory.
Outputs (in --out):
  overlay.mp4        RGB with the mask in red, frame index and per-frame error
  contact_sheet.png  12 evenly spaced overlay frames (for the report)
  timeline.png       mask coverage (% of image) and per-frame position error over time
  per_frame.csv      timestamp, mask_coverage, position_error_m

Usage:
  python eval/visualize_masks.py data/bonn/rgbd_bonn_balloon results/baseline/bonn_balloon/masks \
      results/baseline/bonn_balloon/run_masks/CameraTrajectory.txt --out results/baseline/bonn_balloon/mask_viz
"""
import argparse
import csv
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from associate import associate, associate_sequence, read_file_list  # noqa: E402

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402


def load_traj(path):
    d = read_file_list(path)
    return {t: np.array([float(v) for v in vals[:3]]) for t, vals in d.items()}


def umeyama_se3(src, dst):
    """Rigid (rotation + translation) alignment of src onto dst, least squares (Umeyama 1991)."""
    mu_s, mu_d = src.mean(0), dst.mean(0)
    cov = (dst - mu_d).T @ (src - mu_s) / len(src)
    u, _, vt = np.linalg.svd(cov)
    s = np.eye(3)
    if np.linalg.det(u) * np.linalg.det(vt) < 0:
        s[2, 2] = -1
    r = u @ s @ vt
    return r, mu_d - r @ mu_s


def per_frame_errors(gt_path, est_path, max_diff=0.02):
    gt, est = load_traj(gt_path), load_traj(est_path)
    pairs = associate(est, gt, max_diff)
    p_est = np.array([est[a] for a, _ in pairs])
    p_gt = np.array([gt[b] for _, b in pairs])
    r, t = umeyama_se3(p_est, p_gt)
    err = np.linalg.norm((p_est @ r.T + t) - p_gt, axis=1)
    return {a: e for (a, _), e in zip(pairs, err)}


def overlay(img, mask, text_lines):
    out = img.copy()
    m = mask > 0
    red = np.zeros_like(img)
    red[..., 2] = 255
    out[m] = cv2.addWeighted(img, 0.45, red, 0.55, 0)[m]
    cnts, _ = cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(out, cnts, -1, (0, 0, 255), 2)
    for k, s in enumerate(text_lines):
        y = 24 + 24 * k
        cv2.putText(out, s, (8, y), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 0, 0), 4, cv2.LINE_AA)
        cv2.putText(out, s, (8, y), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 255, 255), 1, cv2.LINE_AA)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("seq_dir")
    ap.add_argument("mask_dir")
    ap.add_argument("trajectory")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    seq, mdir, out = Path(a.seq_dir), Path(a.mask_dir), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rows = associate_sequence(seq)
    masks = {float(p.stem): p for p in mdir.glob("*.png")}
    errs = per_frame_errors(seq / "groundtruth.txt", a.trajectory)

    def nearest(d, t, tol=0.005):
        if not d:
            return None
        k = min(d, key=lambda x: abs(x - t))
        return k if abs(k - t) < tol else None

    records, frames = [], []
    writer = None
    for i, (t, rgb_rel, _, _) in enumerate(rows):
        img = cv2.imread(str(seq / rgb_rel))
        mk = nearest(masks, t)
        mask = cv2.imread(str(masks[mk]), cv2.IMREAD_GRAYSCALE) if mk is not None else np.zeros(img.shape[:2], np.uint8)
        cov = float((mask > 0).mean())
        ek = nearest(errs, t)
        e = errs[ek] if ek is not None else float("nan")
        records.append((t, cov, e))
        vis = overlay(img, mask, [f"frame {i}", f"mask {100 * cov:.1f}%", f"pos. error {100 * e:.1f} cm"])
        frames.append(vis)
        if writer is None:
            writer = cv2.VideoWriter(str(out / "overlay.mp4"), cv2.VideoWriter_fourcc(*"mp4v"), 15,
                                     (vis.shape[1], vis.shape[0]))
        writer.write(vis)
    writer.release()

    with open(out / "per_frame.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["timestamp", "mask_coverage", "position_error_m"])
        w.writerows(records)

    # contact sheet: 12 evenly spaced frames
    idx = np.linspace(0, len(frames) - 1, 12).astype(int)
    th, tw = 240, 320
    sheet = np.full((3 * th, 4 * tw, 3), 255, np.uint8)
    for k, j in enumerate(idx):
        r, c = divmod(k, 4)
        sheet[r * th:(r + 1) * th, c * tw:(c + 1) * tw] = cv2.resize(frames[j], (tw, th), interpolation=cv2.INTER_AREA)
    cv2.imwrite(str(out / "contact_sheet.png"), sheet)

    # timeline
    t0 = records[0][0]
    ts = np.array([r[0] - t0 for r in records])
    cov = np.array([r[1] for r in records]) * 100
    err = np.array([r[2] for r in records]) * 100
    fig, ax1 = plt.subplots(figsize=(10, 3.6))
    ax1.fill_between(ts, cov, color="#d9534f", alpha=0.35, label="dynamic mask (% of image)")
    ax1.set_xlabel("time (s)")
    ax1.set_ylabel("mask coverage (%)")
    ax2 = ax1.twinx()
    ax2.plot(ts, err, color="#1f4e79", lw=1.4, label="position error (cm)")
    ax2.set_ylabel("position error after alignment (cm)")
    h1, l1 = ax1.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax1.legend(h1 + h2, l1 + l2, loc="upper left", frameon=False)
    ax1.set_title(seq.name)
    fig.tight_layout()
    fig.savefig(out / "timeline.png", dpi=150)

    print(f"frames {len(records)}, frames with any mask: {(cov > 0).sum()}, "
          f"mean coverage {cov.mean():.1f}%, mean error {np.nanmean(err):.2f} cm, "
          f"max error {np.nanmax(err):.2f} cm at t={ts[np.nanargmax(err)]:.1f}s")
    print(f"outputs -> {out}")


if __name__ == "__main__":
    main()
