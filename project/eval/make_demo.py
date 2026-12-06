"""Demo videos for the live presentation: baseline vs final, side by side, same renderer.

Both panes use run_1 of each system (fixed choice, not picked by result) and RAW SLAM poses (no jump absorber), so the
difference shown is the tracker's, not the AR filter's. The ATE of the shown runs is printed on the video.

  python eval/make_demo.py [final=improved_v3_2]
Writes results/demo/:
  placing_box_baseline_vs_final.mp4   carried box: baseline pose is dragged by the box
  walking_rpy_baseline_vs_final.mp4   fast rotation: baseline aborts at the tracking loss (no trajectory is saved)
  ar_occlusion_placing.mp4            naive overlay vs occlusion + lighting + shadow (final trajectory, default filter)
"""
import re
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ar_viewer.camera import load_frames, load_intrinsics, load_trajectory, match_poses  # noqa: E402
from ar_viewer.render import fill_depth  # noqa: E402
from ar_viewer.run_ar import build_anchor, read_depth, render_frame  # noqa: E402

OUT = ROOT / "results" / "demo"


def run_info(system, seq, run="run_1"):
    d = ROOT / "results" / system / "main" / seq / run
    log = (d / "run.log").read_text(errors="ignore")
    status = int(re.search(r"exit_status (\d+)", log).group(1))
    ate = None
    if (d / "ate.txt").exists():
        m = re.search(r"rmse\s+([0-9.]+)", (d / "ate.txt").read_text())
        ate = float(m.group(1)) * 100 if m else None
    frames = re.findall(r"Frame (\d+) end", log)
    err = ("cv::Exception: assertion failed in calcOpticalFlowPyrLK (empty point list)" if "lkpyramid" in log
           else "Sophus: NaN in Sim3Solver (loop closing)" if "NaN" in log else "")
    return dict(dir=d, status=status, ate=ate, last=int(frames[-1]) if frames else 0, err=err)


def label(img, lines, color=(255, 255, 255)):
    cv2.rectangle(img, (0, 0), (img.shape[1], 26 * len(lines) + 8), (0, 0, 0), -1)
    for i, t in enumerate(lines):
        cv2.putText(img, t, (8, 24 + 26 * i), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2, cv2.LINE_AA)
    return img


def side_by_side(seq_dir, yaml, seq, final, out, anchor_frame, anchor_px, frames=None):
    cam = load_intrinsics(yaml)
    fr = load_frames(seq_dir)
    t_img = np.array([f[0] for f in fr])
    panes = []
    for system, name in (("baseline", "BASELINE NGD-SLAM"), (final, "OURS (final)")):
        info = run_info(system, seq)
        traj = info["dir"] / "CameraTrajectory.txt"
        poses = None
        if traj.exists():
            poses = match_poses(t_img, *load_trajectory(traj))
            anchor = build_anchor(fr, poses, cam, anchor_frame, *anchor_px, 1.0)
        else:
            anchor = None
        panes.append((name, info, poses, anchor))
    lo, hi = frames or (0, len(fr))
    vw = cv2.VideoWriter(str(out), cv2.VideoWriter_fourcc(*"mp4v"), 30, (cam.width * 2, cam.height))
    for i in range(lo, hi):
        img = cv2.imread(str(fr[i][1]))
        depth = fill_depth(read_depth(fr[i][3]))
        tiles = []
        for name, info, poses, anchor in panes:
            head = f"{name}  run_1  " + (f"ATE {info['ate']:.1f} cm" if info["ate"] is not None else
                                          f"exit {info['status']}")
            if poses is None:  # crashed run: no trajectory was written
                if i <= info["last"]:
                    t = label(img.copy(), [head, f"f{i}  (no pose saved: process aborted at f{info['last']})"])
                else:
                    t = (img * 0.25).astype(np.uint8)
                    label(t, [head, f"CRASHED at frame {info['last']} (exit {info['status']})"], (80, 80, 255))
                    import textwrap
                    for n, line in enumerate(textwrap.wrap(info["err"], 44)):
                        cv2.putText(t, line, (8, cam.height // 2 + 26 * n), 0, 0.6, (200, 200, 255), 1, cv2.LINE_AA)
            else:
                t, _ = render_frame(img, depth, poses[i], anchor, cam)
                label(t, [head, f"f{i}  raw SLAM pose" + ("" if poses[i] is not None else "  (no pose)")])
            tiles.append(t)
        vw.write(np.hstack(tiles))
    vw.release()
    print("wrote", out)


def main():
    final = sys.argv[1] if len(sys.argv) > 1 else "improved_v3_2"
    OUT.mkdir(parents=True, exist_ok=True)
    pl = "rgbd_bonn_placing_nonobstructing_box"
    rpy = "rgbd_dataset_freiburg3_walking_rpy"
    bonn_yaml, tum_yaml = ROOT / "baseline/configs/Bonn.yaml", None
    side_by_side(ROOT / "data/bonn" / pl, bonn_yaml, pl, final, OUT / "placing_box_baseline_vs_final.mp4", 150, (470, 400),
                 frames=(150, 450))
    side_by_side(ROOT / "data/tum" / rpy, tum_yaml, rpy, final, OUT / "walking_rpy_baseline_vs_final.mp4", 0, (320, 384),
                 frames=(0, 400))
    traj = ROOT / "results" / final / "main" / pl / "run_1" / "CameraTrajectory.txt"
    subprocess.run([sys.executable, str(ROOT / "ar_viewer/run_ar.py"), "--seq", str(ROOT / "data/bonn" / pl),
                    "--traj", str(traj), "--yaml", str(bonn_yaml), "--anchor-frame", "150", "--anchor-px", "470", "400", "--frames", "150", "450",
                    "--compare", "--out", str(OUT / "ar_occlusion_placing.mp4")], check=True)


if __name__ == "__main__":
    main()
