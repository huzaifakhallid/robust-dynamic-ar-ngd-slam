"""Offline AR overlay: render a virtual object into an RGB-D sequence using a SLAM trajectory.

Pipeline per frame: SLAM pose (optionally One-Euro smoothed) -> rasterise the anchored object ->
estimate global lighting from the static background -> contact shadow -> depth-tested occlusion
against the real depth (sensor or estimated) -> composite.

Usage:
  python ar_viewer/run_ar.py --seq data/bonn/rgbd_bonn_placing_nonobstructing_box \
      --traj results/improved_v3/main/rgbd_bonn_placing_nonobstructing_box/run_1/CameraTrajectory.txt \
      --yaml baseline/configs/Bonn.yaml --anchor-frame 0 --anchor-px 330 400 \
      --out results/ar/placing_box.mp4 [--compare] [--pose-filter absorb smooth:12] [--masks <dir>] [--depth-source sensor|none]
--compare writes a side-by-side video: left without occlusion/lighting, right full pipeline.
"""
import argparse
import sys
import time
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ar_viewer.camera import load_frames, load_intrinsics, load_trajectory, match_poses  # noqa: E402
from ar_viewer.render import composite, contact_shadow, estimate_lighting, fill_depth, rasterize  # noqa: E402
from ar_viewer.scene import anchor_on_surface, demo_object  # noqa: E402
from ar_viewer.smoothing import JumpAbsorber, OneEuroSE3  # noqa: E402


def read_depth(path, factor=5000.0):
    return cv2.imread(str(path), cv2.IMREAD_UNCHANGED).astype(np.float32) / factor


def build_anchor(frames, poses, cam, k, u, v, scale):
    T_wc = poses[k]
    if T_wc is None:
        raise SystemExit(f"no SLAM pose at anchor frame {k}")
    p_cam, R_co, inlier_frac = anchor_on_surface(fill_depth(read_depth(frames[k][3])), cam.K, u, v)
    p_w = T_wc[:3, :3] @ p_cam + T_wc[:3, 3]
    R_wo = T_wc[:3, :3] @ R_co
    V, F, colors = demo_object(scale)
    V_w = V @ R_wo.T + p_w
    print(f"anchor at frame {k} pixel ({u},{v}): {np.linalg.norm(p_cam):.2f} m from camera, "
          f"plane inliers {inlier_frac * 100:.0f}%")
    return dict(p_w=p_w, R_wo=R_wo, V_w=V_w, F=F, colors=colors)


def render_frame(img, depth, T_wc, anchor, cam, mask=None, occlusion=True, lighting=True, shadow=True):
    if T_wc is None:
        return img.copy(), None
    T_cw = np.linalg.inv(T_wc)
    V_c = anchor["V_w"] @ T_cw[:3, :3].T + T_cw[:3, 3]
    light_c = T_cw[:3, :3] @ (-(anchor["R_wo"][:, 2]) + 0.4 * anchor["R_wo"][:, 0])
    light_c /= np.linalg.norm(light_c)
    col, z = rasterize(V_c, anchor["F"], anchor["colors"], cam.K, img.shape[0], img.shape[1], light_c)
    gain, cast = estimate_lighting(img, mask) if lighting else (1.0, (1, 1, 1))
    sh = contact_shadow(anchor["V_w"], T_cw, anchor["R_wo"], anchor["p_w"], cam.K, img.shape[0], img.shape[1]) if shadow else None
    if sh is not None and occlusion and depth is not None:
        # the shadow lies on the supporting surface: hide it where something real is in front of it
        Pw = anchor["p_w"]
        zc = (T_cw[:3, :3] @ Pw + T_cw[:3, 3])[2]
        sh = sh * ((depth <= 0.05) | (depth > zc - 0.15))
    out, vis = composite(img, depth if occlusion else None, col, z, gain, cast, occlusion=occlusion, shadow=sh)
    return out, dict(drawn=int(np.isfinite(z).sum()), visible=int(vis.sum()), gain=gain)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seq", required=True)
    ap.add_argument("--traj", required=True)
    ap.add_argument("--yaml", default=None)
    ap.add_argument("--masks", default=None, help="dumped dynamic masks (<timestamp>.png), used for lighting")
    ap.add_argument("--anchor-frame", type=int, default=0)
    ap.add_argument("--anchor-px", type=int, nargs=2, default=None)
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--frames", type=int, nargs=2, default=None)
    ap.add_argument("--pose-filter", nargs="*", default=["absorb"],
                    help="pose filters in order: absorb (jump absorber, default) and/or smooth[:Hz] (One-Euro); none = raw")
    ap.add_argument("--depth-source", choices=["sensor", "none"], default="sensor")
    ap.add_argument("--compare", action="store_true")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    cam = load_intrinsics(a.yaml)
    frames = load_frames(a.seq)
    tt, T = load_trajectory(a.traj)
    poses = match_poses(np.array([f[0] for f in frames]), tt, T)
    for flt in a.pose_filter:
        if flt == "none":
            continue
        name, _, arg = flt.partition(":")
        f = JumpAbsorber() if name == "absorb" else OneEuroSE3(min_cutoff=float(arg or 1.0))
        poses = [f(p, fr[0]) for p, fr in zip(poses, frames)]
        if name == "absorb":
            print(f"jump absorber: {f.n_jumps} pose jumps absorbed")
    u, v = a.anchor_px or (cam.width // 2, int(cam.height * 0.8))
    anchor = build_anchor(frames, poses, cam, a.anchor_frame, u, v, a.scale)

    lo, hi = a.frames or (0, len(frames))
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    W = cam.width * (2 if a.compare else 1)
    vw = cv2.VideoWriter(a.out, cv2.VideoWriter_fourcc(*"mp4v"), 30, (W, cam.height))
    ts = []
    for i in range(lo, hi):
        t_rgb, rgb_p, _, d_p = frames[i]
        img = cv2.imread(str(rgb_p))
        depth = fill_depth(read_depth(d_p)) if a.depth_source == "sensor" else None
        mask = None
        if a.masks:
            mp = Path(a.masks) / f"{t_rgb:.6f}.png"
            mask = cv2.imread(str(mp), 0) if mp.exists() else None
        t0 = time.perf_counter()
        full, info = render_frame(img, depth, poses[i], anchor, cam, mask)
        ts.append(time.perf_counter() - t0)
        cv2.putText(full, f"f{i} occlusion+lighting+shadow [{'+'.join(a.pose_filter)}]", (8, 22), 0, 0.55, (255, 255, 255), 2)
        if a.compare:
            naive, _ = render_frame(img, depth, poses[i], anchor, cam, occlusion=False, lighting=False, shadow=False)
            cv2.putText(naive, f"f{i} naive overlay", (8, 22), 0, 0.55, (255, 255, 255), 2)
            full = np.hstack([naive, full])
        vw.write(full)
    vw.release()
    print(f"wrote {a.out} ({hi - lo} frames), render {np.mean(ts) * 1000:.1f} ms/frame (python, CPU)")


if __name__ == "__main__":
    main()
