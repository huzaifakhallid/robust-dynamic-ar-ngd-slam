"""Report figures from saved runs (no SLAM is re-run).

Writes to docs/report/figures/:
  rpy_error_timeline.png      per-frame translation error on fr3/walking_rpy: baseline (survivor), v1, v2
  placing_error_timeline.png  per-frame translation error on bonn/placing_nonobstructing_box: baseline vs final
  crash_catastrophic_bars.png crashes and catastrophic runs per system (all 13 sequences x 5 runs)

Per-frame error = |p_est - p_gt| after SE(3) Umeyama alignment of the whole trajectory (same as ATE).
Usage: python eval/make_figures.py [final_system=improved_v3_1]
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "report" / "figures"
sys.path.insert(0, str(ROOT / "eval"))
from compare_systems import system_stats, CATASTROPHIC_M  # noqa: E402

C_BASE, C_V1, C_V2, C_FINAL = "#b23a48", "#e09f3e", "#3a7ca5", "#2e8b57"


def load(f):
    return np.array([[float(x) for x in l.split()] for l in open(f) if l.strip() and not l.startswith("#")])


def per_frame_error(traj, gt):
    est = load(traj)
    idx = np.searchsorted(gt[:, 0], est[:, 0]).clip(1, len(gt) - 1)
    idx = np.where(np.abs(gt[idx - 1, 0] - est[:, 0]) < np.abs(gt[idx, 0] - est[:, 0]), idx - 1, idx)
    ok = np.abs(gt[idx, 0] - est[:, 0]) < 0.02
    P, Q = est[ok, 1:4], gt[idx[ok], 1:4]
    mp, mq = P.mean(0), Q.mean(0)
    U, _, Vt = np.linalg.svd((Q - mq).T @ (P - mp))
    D = np.eye(3); D[2, 2] = np.sign(np.linalg.det(U @ Vt))
    R = U @ D @ Vt
    e = np.linalg.norm((R @ (P - mp).T).T + mq - Q, axis=1)
    frame = np.flatnonzero(ok)
    return frame, e


def runs(system, seq):
    return sorted((ROOT / "results" / system / "main" / seq).glob("run_*"))


def timeline(seq, data_dir, series, title, out, xlim=None, mark=None):
    gt = load(data_dir / "groundtruth.txt")
    fig, ax = plt.subplots(figsize=(8, 3.2), dpi=150)
    for system, label, color in series:
        first = True
        for r in runs(system, seq):
            t = r / "CameraTrajectory.txt"
            if not t.exists():
                continue
            f, e = per_frame_error(t, gt)
            ax.plot(f, e * 100, color=color, lw=1.0, alpha=0.75, label=label if first else None)
            first = False
    if mark:
        ax.axvspan(*mark[0], color="0.85", zorder=0)
        ax.text(np.mean(mark[0]), ax.get_ylim()[1] * 0.92, mark[1], ha="center", va="top", fontsize=8)
    ax.set_xlabel("frame"); ax.set_ylabel("translation error (cm)")
    ax.set_title(title, fontsize=10)
    if xlim:
        ax.set_xlim(*xlim)
    ax.grid(alpha=0.3); ax.legend(fontsize=8, loc="upper right")
    fig.tight_layout(); fig.savefig(out); plt.close(fig)


def bars(systems, labels, out):
    crashes, cats = [], []
    for s in systems:
        st = system_stats(s)
        n_crash = sum(sum(not r["ok"] for r in rs) for rs in st.values())
        n_cat = sum(sum(r["ok"] and r["ate"] is not None and r["ate"] > CATASTROPHIC_M for r in rs) for rs in st.values())
        crashes.append(n_crash); cats.append(n_cat)
    x = np.arange(len(systems))
    fig, ax = plt.subplots(figsize=(6.5, 3), dpi=150)
    ax.bar(x - 0.18, crashes, 0.36, label="crashed runs", color=C_BASE)
    ax.bar(x + 0.18, cats, 0.36, label="catastrophic runs (ATE > 10 cm)", color=C_V1)
    for i, (c, k) in enumerate(zip(crashes, cats)):
        ax.text(i - 0.18, c + 0.1, str(c), ha="center", fontsize=9)
        ax.text(i + 0.18, k + 0.1, str(k), ha="center", fontsize=9)
    ax.set_xticks(x, labels, fontsize=9); ax.set_ylabel("runs (of 65)")
    ax.set_title("Failures over 13 sequences x 5 runs", fontsize=10)
    ax.legend(fontsize=8); ax.grid(axis="y", alpha=0.3)
    fig.tight_layout(); fig.savefig(out); plt.close(fig)


def architecture(out):
    """Pipeline diagram: grey = NGD-SLAM baseline, green = our additions."""
    from matplotlib.patches import FancyBboxPatch
    fig, ax = plt.subplots(figsize=(10, 3.6), dpi=170)
    ax.set_xlim(0, 100); ax.set_ylim(-5, 36); ax.axis("off")
    G, N = ("#e6e6e6", "#666"), ("#d8f0df", "#2e8b57")

    def box(x, y, w, h, text, style, fs=7.2):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.2",
                                    fc=style[0], ec=style[1], lw=1.2))
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs)

    def arrow(x0, y0, x1, y1):
        ax.annotate("", xy=(x1, y1), xytext=(x0, y0), arrowprops=dict(arrowstyle="->", lw=1.0, color="#333"))

    box(0.5, 15, 9, 7, "RGB-D\nframe", G)
    box(13, 25, 20, 9, "Detector thread\nYOLO-fastest: person mask", G)
    box(13, 14, 20, 9, "Attached-object expansion\n(depth surfaces touching\na detected person)", N)
    box(13, 2, 20, 9, "Mask propagation\nFAST + LK + DBSCAN\n+ F8/F9 bounds fixes", G)
    box(39, 20, 22, 11, "Non-keyframe:\nLK optical flow + PnP-RANSAC\n+ F1-F4 guards", G)
    box(39, 4, 22, 13, "Keyframe / recovery:\nORB tracking, local map,\nloop closing (ORB-SLAM3)\n+ F5-F7 recovery, F11 NaN guard", G)
    box(66, 14, 12, 8, "camera pose\nper frame", G)
    box(82, 14, 17, 20, "AR layer\nplane anchor\njump absorber\nz-buffer render\ndepth occlusion\nlighting, shadow", N)
    arrow(9.5, 20, 13, 29); arrow(9.5, 18, 13, 18)
    arrow(23, 25, 23, 23); arrow(23, 14, 23, 11)
    arrow(33, 6, 39, 24); arrow(33, 6, 39, 10)
    arrow(61, 25, 66, 19); arrow(61, 10, 66, 17)
    ax.annotate("", xy=(55, 20), xytext=(55, 17), arrowprops=dict(arrowstyle="<->", lw=0.8, color="#2e8b57"))
    ax.text(56, 18.5, "F5: LK failure\n-> ORB", fontsize=6.2, color="#2e8b57", va="center")
    arrow(78, 18, 82, 22)
    # RGB + depth also go directly to the AR layer: route below all boxes
    ax.plot([5, 5, 90.5], [14.6, -2, -2], color="#999", lw=0.8)
    ax.annotate("", xy=(90.5, 13.6), xytext=(90.5, -2), arrowprops=dict(arrowstyle="->", lw=0.8, color="#999"))
    ax.text(48, -3.3, "RGB + depth (for occlusion and lighting)", fontsize=6.5, color="#777", ha="center")
    ax.add_patch(FancyBboxPatch((1, 30.5), 3, 2.2, boxstyle="round,pad=0.2", fc=G[0], ec=G[1]))
    ax.text(5, 31.6, "NGD-SLAM baseline", fontsize=6.8, va="center")
    ax.add_patch(FancyBboxPatch((1, 26.5), 3, 2.2, boxstyle="round,pad=0.2", fc=N[0], ec=N[1]))
    ax.text(5, 27.6, "added by us", fontsize=6.8, va="center")
    fig.tight_layout(); fig.savefig(out); plt.close(fig)


def main():
    final = sys.argv[1] if len(sys.argv) > 1 else "improved_v3_1"
    OUT.mkdir(parents=True, exist_ok=True)
    architecture(OUT / "architecture.png")
    rpy = "rgbd_dataset_freiburg3_walking_rpy"
    timeline(rpy, ROOT / "data" / "tum" / rpy,
             [("baseline", "baseline (1 of 5 runs survived)", C_BASE), ("improved_v1", "v1: crash fix only", C_V1),
              ("improved_v2", "v2: + pose hold + local recovery", C_V2)],
             "fr3/walking_rpy: error during and after the tracking loss (5 runs per system)",
             OUT / "rpy_error_timeline.png", mark=((155, 205), "tracking lost"))
    pl = "rgbd_bonn_placing_nonobstructing_box"
    timeline(pl, ROOT / "data" / "bonn" / pl,
             [("baseline", "baseline", C_BASE), (final, "final (attached-object masking)", C_FINAL)],
             "bonn/placing_nonobstructing_box: a carried box in front of the camera (5 runs per system)",
             OUT / "placing_error_timeline.png", mark=((240, 290), "box carried past camera"))
    bars(["baseline", "improved_v2", "improved_v3", final], ["baseline", "v2", "v3", "final (v3.2)" if final == "improved_v3_2" else final.replace("improved_", "")],
         OUT / "crash_catastrophic_bars.png")
    print("figures written to", OUT)


if __name__ == "__main__":
    main()
