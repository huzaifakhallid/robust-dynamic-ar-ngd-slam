"""Pose smoothing for jitter-free rendering: One-Euro filter (Casiez et al., CHI 2012) on SE(3).

Translation: One-Euro per axis. Rotation: the same adaptive cut-off drives a slerp towards the new
rotation. Low cut-off when the camera is slow (removes jitter), higher when fast (limits lag).
"""
import numpy as np
from scipy.spatial.transform import Rotation, Slerp


def _alpha(cutoff, dt):
    tau = 1.0 / (2 * np.pi * cutoff)
    return 1.0 / (1.0 + tau / dt)


class OneEuroSE3:
    def __init__(self, min_cutoff=1.0, beta=0.5, d_cutoff=1.0, rot_beta=0.5):
        self.min_cutoff, self.beta, self.d_cutoff, self.rot_beta = min_cutoff, beta, d_cutoff, rot_beta
        self.reset()

    def reset(self):
        self.t_prev = self.x = self.dx = self.R = None
        self.w = 0.0

    def __call__(self, T, t):
        """T: 4x4 camera-to-world pose (or None = no pose, keeps the last output), t: seconds."""
        if T is None:
            return None if self.x is None else self._out()
        p, R = T[:3, 3], Rotation.from_matrix(T[:3, :3])
        if self.x is None:
            self.x, self.dx, self.R, self.t_prev = p.copy(), np.zeros(3), R, t
            return T.copy()
        dt = max(t - self.t_prev, 1e-3)
        self.t_prev = t
        # translation
        dx = (p - self.x) / dt
        self.dx = self.dx + _alpha(self.d_cutoff, dt) * (dx - self.dx)
        cutoff = self.min_cutoff + self.beta * np.linalg.norm(self.dx)
        self.x = self.x + _alpha(cutoff, dt) * (p - self.x)
        # rotation (angular speed in rad/s drives the cut-off)
        dR = (self.R.inv() * R).magnitude() / dt
        self.w = self.w + _alpha(self.d_cutoff, dt) * (dR - self.w)
        a = _alpha(self.min_cutoff + self.rot_beta * self.w, dt)
        self.R = Slerp([0, 1], Rotation.concatenate([self.R, R]))([a])[0]
        return self._out()

    def _out(self):
        T = np.eye(4)
        T[:3, :3] = self.R.as_matrix()
        T[:3, 3] = self.x
        return T


class JumpAbsorber:
    """Hide physically impossible pose jumps (tracking recovery / relocalisation snaps).

    If the SLAM pose moves more than max_trans or max_rot_deg between consecutive frames (TUM
    ground truth never exceeds 3.5 cm / 4.8 deg per frame at 30 Hz), the rendered pose is held and
    the jump is absorbed into a world-frame correction C (output = C * raw). C then decays to
    identity by `decay` per frame, so the virtual content eases to the new pose instead of snapping.
    Normal motion passes through unchanged (no lag), unlike low-pass smoothing.
    """

    def __init__(self, max_trans=0.08, max_rot_deg=8.0, decay=0.8):
        self.max_trans, self.max_rot, self.decay = max_trans, np.radians(max_rot_deg), decay
        self.prev_raw = self.out = None
        self.C = np.eye(4)
        self.n_jumps = 0

    def __call__(self, T, t=None):
        if T is None:
            return None if self.out is None else self.out.copy()
        if self.prev_raw is None:
            self.prev_raw, self.out = T.copy(), T.copy()
            return T.copy()
        d = np.linalg.inv(self.prev_raw) @ T
        jump = (np.linalg.norm(d[:3, 3]) > self.max_trans or
                Rotation.from_matrix(d[:3, :3]).magnitude() > self.max_rot)
        if jump:
            self.C = self.out @ np.linalg.inv(T)     # keep the rendered pose where it was
            self.n_jumps += 1
        else:
            rc = Rotation.from_matrix(self.C[:3, :3])
            rc = Slerp([0, 1], Rotation.concatenate([Rotation.identity(), rc]))([self.decay])[0]
            C = np.eye(4)
            C[:3, :3] = rc.as_matrix()
            C[:3, 3] = self.C[:3, 3] * self.decay
            self.C = C
        self.prev_raw = T.copy()
        self.out = self.C @ T
        return self.out.copy()
