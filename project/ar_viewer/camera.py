"""Camera intrinsics, trajectories and frame lists for the AR layer."""
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

TUM3_INTRINSICS = dict(fx=535.4, fy=539.2, cx=320.1, cy=247.6)   # NGD-SLAM Examples/RGB-D/TUM3.yaml


@dataclass
class Intrinsics:
    fx: float
    fy: float
    cx: float
    cy: float
    width: int = 640
    height: int = 480

    @property
    def K(self):
        return np.array([[self.fx, 0, self.cx], [0, self.fy, self.cy], [0, 0, 1]], float)

    def project(self, P):
        """P: (N,3) camera-frame points -> (N,2) pixels."""
        return np.stack([self.fx * P[:, 0] / P[:, 2] + self.cx, self.fy * P[:, 1] / P[:, 2] + self.cy], 1)

    def backproject(self, u, v, z):
        return np.array([(u - self.cx) * z / self.fx, (v - self.cy) * z / self.fy, z], float)


def load_intrinsics(yaml_path=None):
    if yaml_path is None:
        return Intrinsics(**TUM3_INTRINSICS)
    txt = Path(yaml_path).read_text()
    get = lambda k: float(re.search(rf"^Camera1?\.{k}:\s*([-0-9.eE+]+)", txt, re.M).group(1))
    return Intrinsics(get("fx"), get("fy"), get("cx"), get("cy"), int(get("width")), int(get("height")))


def load_trajectory(path):
    """TUM format (timestamp tx ty tz qx qy qz qw), camera-to-world. Returns times (N,), T_wc (N,4,4)."""
    rows = np.array([[float(x) for x in l.split()] for l in open(path) if l.strip() and not l.startswith("#")])
    T = np.tile(np.eye(4), (len(rows), 1, 1))
    T[:, :3, :3] = Rotation.from_quat(rows[:, 4:8]).as_matrix()
    T[:, :3, 3] = rows[:, 1:4]
    return rows[:, 0], T


def load_frames(seq_dir):
    """associations.txt rows: (t_rgb, rgb_path, t_depth, depth_path) with absolute paths."""
    seq_dir = Path(seq_dir)
    out = []
    for l in open(seq_dir / "associations.txt"):
        p = l.split()
        if len(p) >= 4:
            out.append((float(p[0]), seq_dir / p[1], float(p[2]), seq_dir / p[3]))
    return out


def match_poses(frame_times, traj_times, T_wc, max_dt=0.02):
    """Pose for every frame (None where the trajectory has no pose within max_dt)."""
    idx = np.searchsorted(traj_times, frame_times).clip(1, len(traj_times) - 1)
    idx = np.where(np.abs(traj_times[idx - 1] - frame_times) < np.abs(traj_times[idx] - frame_times), idx - 1, idx)
    ok = np.abs(traj_times[idx] - frame_times) <= max_dt
    return [T_wc[i] if o else None for i, o in zip(idx, ok)]
