"""AR registration quality from SLAM trajectories, measured against ground truth.

A virtual object is anchored at frame k (8 corners of a 20 cm cube on the real surface at the image
centre, using the sensor depth). For each later frame t of an AR "session" (k .. k+L) the corners
are projected twice: with the SLAM relative pose T_t^-1 T_k and with the ground-truth relative pose.
Only relative poses are used, so no trajectory alignment is involved.

Metrics per session, then pooled:
  reg_px     : mean pixel distance between SLAM and GT projections (registration error)
  jitter_px  : RMS of the second temporal difference of that error vector (frame-to-frame shake that
               GT does not have; a slow drift contributes ~0)
  coverage   : fraction of session frames with a SLAM pose (crashes end coverage)

Only TUM is used: its ground truth is the pose of the colour camera's optical centre.

Usage: python eval/ar_registration.py [systems ...]   (system names under results/, optionally "+absorb" and/or "+smooth[:Hz]")
"""
import csv
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ar_viewer.camera import load_frames, load_intrinsics, load_trajectory, match_poses  # noqa: E402
from ar_viewer.smoothing import JumpAbsorber, OneEuroSE3  # noqa: E402

SEQS = ["rgbd_dataset_freiburg3_walking_static", "rgbd_dataset_freiburg3_walking_xyz",
        "rgbd_dataset_freiburg3_walking_halfsphere", "rgbd_dataset_freiburg3_walking_rpy"]
SESSION, STEP = 150, 75          # 5 s sessions, started every 2.5 s
CUBE = np.array([[x, y, z] for x in (-.1, .1) for y in (-.1, .1) for z in (0, .2)])


def anchors_for(frames, cam):
    """Anchor corners (camera frame of the anchor frame) for every session start."""
    out = {}
    for k in range(0, len(frames) - SESSION, STEP):
        d = cv2.imread(str(frames[k][3]), cv2.IMREAD_UNCHANGED).astype(np.float32) / 5000.0
        h, w = d.shape
        patch = d[h // 2 - 20:h // 2 + 20, w // 2 - 20:w // 2 + 20]
        z = np.median(patch[patch > 0.1]) if (patch > 0.1).any() else None
        if z is None:
            continue
        p = cam.backproject(w / 2, h / 2, z)
        out[k] = CUBE * np.array([1, 1, -1]) + p          # cube extends towards the camera
    return out


def project_session(poses, k, corners, cam):
    """(L, 8, 2) projected corners for frames k..k+L (NaN where no pose / behind camera)."""
    out = np.full((SESSION, len(corners), 2), np.nan)
    if poses[k] is None:
        return out
    Pw = corners @ poses[k][:3, :3].T + poses[k][:3, 3]
    for j in range(SESSION):
        T = poses[k + j]
        if T is None:
            continue
        Tcw = np.linalg.inv(T)
        Pc = Pw @ Tcw[:3, :3].T + Tcw[:3, 3]
        if (Pc[:, 2] > 0.1).all():
            out[j] = cam.project(Pc)
    return out


def apply_filters(poses, frames, filters):
    """filters: list like ["absorb", "smooth:12"] applied in order to the per-frame poses."""
    for flt in filters:
        name, _, arg = flt.partition(":")
        if name == "smooth":
            f = OneEuroSE3(min_cutoff=float(arg or 1.0), beta=0.5)
        elif name == "absorb":
            f = JumpAbsorber()
        else:
            raise SystemExit(f"unknown filter {flt}")
        poses = [f(p, fr[0]) for p, fr in zip(poses, frames)]
    return poses


def evaluate(system, seq, cam, gt_poses, frames, anchors, filters=()):
    rows = []
    for run in sorted((ROOT / "results" / system / "main" / seq).glob("run_*")):
        traj = run / "CameraTrajectory.txt"
        if not traj.exists():
            # crashed run: no saved trajectory at all -> zero coverage
            rows.append(dict(run=run.name, reg_px=np.nan, jitter_px=np.nan, coverage=0.0, p95_px=np.nan))
            continue
        tt, T = load_trajectory(traj)
        poses = match_poses(np.array([f[0] for f in frames]), tt, T)
        poses = apply_filters(poses, frames, filters)
        regs, jits, covs = [], [], []
        for k, corners in anchors.items():
            s = project_session(poses, k, corners, cam)
            g = project_session(gt_poses, k, corners, cam)
            e = s - g                                          # (L, 8, 2)
            valid = ~np.isnan(e).any(axis=(1, 2)) & ~np.isnan(g).any(axis=(1, 2))
            gt_ok = ~np.isnan(g).any(axis=(1, 2))
            if gt_ok.sum() == 0:            # no ground truth at the anchor frame: session not evaluable
                continue
            covs.append(valid.sum() / gt_ok.sum())
            if valid.sum() < 3:
                continue
            regs.append(np.linalg.norm(e[valid], axis=2).mean(1))
            ev = e.mean(1)                                     # mean corner error vector per frame
            dd = ev[2:] - 2 * ev[1:-1] + ev[:-2]
            ok = valid[2:] & valid[1:-1] & valid[:-2]
            if ok.any():
                jits.append(np.linalg.norm(dd[ok], axis=1))
        reg = np.concatenate(regs) if regs else np.array([np.nan])
        jit = np.concatenate(jits) if jits else np.array([np.nan])
        rows.append(dict(run=run.name, reg_px=float(np.mean(reg)), p95_px=float(np.percentile(reg, 95)),
                         jitter_px=float(np.sqrt(np.mean(jit ** 2))), coverage=float(np.mean(covs))))
    return rows


def main():
    systems = sys.argv[1:] or ["baseline", "improved_v3", "improved_v3+absorb"]
    cam = load_intrinsics(None)
    table, md = [], ["| Sequence | System | Registration error (px) | 95th pct (px) | Jitter (px) | Coverage |",
                     "|---|---|---|---|---|---|"]
    for seq in SEQS:
        frames = load_frames(ROOT / "data" / "tum" / seq)
        gt_t, gt_T = load_trajectory(ROOT / "data" / "tum" / seq / "groundtruth.txt")
        gt_poses = match_poses(np.array([f[0] for f in frames]), gt_t, gt_T, max_dt=0.01)
        anchors = anchors_for(frames, cam)
        for sysname in systems:
            # "<system>[+absorb][+smooth[:Hz]]": pose filters applied in the given order
            name, *filters = sysname.split("+")
            rows = evaluate(name, seq, cam, gt_poses, frames, anchors, filters)
            if not rows:
                continue
            agg = {k: np.nanmean([r[k] for r in rows]) for k in ("reg_px", "p95_px", "jitter_px", "coverage")}
            sd = {k: np.nanstd([r[k] for r in rows]) for k in ("reg_px", "jitter_px")}
            short = seq.replace("rgbd_dataset_freiburg3_", "fr3/")
            md.append(f"| {short} | {sysname} | {agg['reg_px']:.1f} ± {sd['reg_px']:.1f} | {agg['p95_px']:.1f} | "
                      f"{agg['jitter_px']:.2f} ± {sd['jitter_px']:.2f} | {agg['coverage'] * 100:.0f}% |")
            for r in rows:
                table.append(dict(sequence=short, system=sysname, **r))
    out = ROOT / "results" / "ar"
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "ar_registration.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(table[0]))
        w.writeheader(); w.writerows(table)
    md.append(f"\nMean ± std over runs. {SESSION}-frame AR sessions started every {STEP} frames; "
              "20 cm virtual cube anchored at the image centre; TUM ground truth (colour camera).")
    (out / "ar_registration.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
