"""Aggregate repeated SLAM runs into a results table (mean +- std over successful runs).

Reads results/<system>/main/<sequence>/run_<k>/{ate.txt, rpe.txt, run.log}.
Writes results/<system>/main/table.csv and table.md, with the values reported in the
NGD-SLAM paper (Zhang et al., IROS 2025, Tables I-II, ATE RMSE in m) for comparison.

Usage: python eval/summarize_runs.py [system=baseline]
"""
import csv
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]

# NGD-SLAM paper, ATE RMSE (m). None = sequence not reported in the paper.
PAPER = {
    "rgbd_dataset_freiburg3_walking_xyz": 0.015, "rgbd_dataset_freiburg3_walking_rpy": 0.034,
    "rgbd_dataset_freiburg3_walking_halfsphere": 0.024, "rgbd_dataset_freiburg3_walking_static": 0.007,
    "rgbd_bonn_crowd": 0.024, "rgbd_bonn_crowd2": 0.025,
    "rgbd_bonn_moving_nonobstructing_box": 0.016, "rgbd_bonn_moving_nonobstructing_box2": 0.036,
    "rgbd_bonn_person_tracking": 0.046, "rgbd_bonn_person_tracking2": 0.062,
    "rgbd_bonn_balloon": None, "rgbd_bonn_balloon2": None, "rgbd_bonn_placing_nonobstructing_box": None,
}

SHORT = lambda s: s.replace("rgbd_dataset_freiburg3_", "fr3/").replace("rgbd_bonn_", "bonn/")


def rmse(path):
    if not path.exists():
        return None
    m = re.search(r"rmse\s+([0-9.eE+-]+)", path.read_text())
    return float(m.group(1)) if m else None


def run_stats(run_dir):
    log = (run_dir / "run.log").read_text(errors="ignore") if (run_dir / "run.log").exists() else ""
    status = re.search(r"exit_status (\d+)", log)
    mean_t = re.search(r"mean tracking time: ([0-9.]+)", log)
    traj = run_dir / "CameraTrajectory.txt"
    ok = status is not None and status.group(1) == "0" and traj.exists()
    return dict(ok=ok, exit=int(status.group(1)) if status else None,
                ate=rmse(run_dir / "ate.txt") if ok else None,
                rpe=rmse(run_dir / "rpe.txt") if ok else None,
                track_ms=float(mean_t.group(1)) * 1000 if (ok and mean_t) else None,
                poses=sum(1 for l in traj.read_text().splitlines() if l and not l.startswith("#")) if ok else 0)


def fmt(vals, scale=100, nd=2):
    v = [x for x in vals if x is not None]
    if not v:
        return "-"
    return f"{np.mean(v) * scale:.{nd}f} ± {np.std(v) * scale:.{nd}f}" if len(v) > 1 else f"{v[0] * scale:.{nd}f}"


def main():
    system = sys.argv[1] if len(sys.argv) > 1 else "baseline"
    base = ROOT / "results" / system / "main"
    rows = []
    for seq_dir in sorted(p for p in base.iterdir() if p.is_dir()):
        runs = [run_stats(r) for r in sorted(seq_dir.glob("run_*"))]
        if not runs:
            continue
        ok = [r for r in runs if r["ok"]]
        paper = PAPER.get(seq_dir.name)
        rows.append(dict(
            sequence=SHORT(seq_dir.name), runs=len(runs), crashes=len(runs) - len(ok),
            ate_cm=fmt([r["ate"] for r in ok]), rpe_cm=fmt([r["rpe"] for r in ok]),
            track_ms=fmt([r["track_ms"] / 1000 for r in ok if r["track_ms"]], scale=1000, nd=1),
            paper_ate_cm=f"{paper * 100:.1f}" if paper is not None else "n/r",
            ate_mean=np.mean([r["ate"] for r in ok]) if ok else None,
        ))
    with open(base / "table.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=[k for k in rows[0] if k != "ate_mean"], extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    md = ["| Sequence | Runs | Crashes | ATE RMSE (cm) | RPE RMSE (cm/frame) | Tracking (ms/frame) | Paper ATE (cm) |",
          "|---|---|---|---|---|---|---|"]
    md += [f"| {r['sequence']} | {r['runs']} | {r['crashes']} | {r['ate_cm']} | {r['rpe_cm']} | {r['track_ms']} | {r['paper_ate_cm']} |"
           for r in rows]
    total_runs, total_crash = sum(r["runs"] for r in rows), sum(r["crashes"] for r in rows)
    md.append(f"\n{total_runs} runs, {total_crash} crashes. Mean ± std over successful runs. "
              "n/r = not reported in the NGD-SLAM paper. ATE after SE(3) alignment (evo).")
    (base / "table.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
