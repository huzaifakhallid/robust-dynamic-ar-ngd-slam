"""Improvement 2 prototype: class-agnostic expansion of the dynamic mask to objects attached to a
detected mover (e.g. a box carried by a person).

Idea: split the depth image into smooth surfaces separated by depth discontinuities. A surface
that touches the detected (person) mask without a depth discontinuity moves with it (hands -> box),
so it is added to the mask. Background structure (floor, walls) also touches a person (feet), but is
rejected because it is large, and because it extends well behind the person.

This file is the reference implementation used to tune the parameters offline; the C++ version in
NGD-SLAM-improved (src/YOLO.cc) follows it line by line.
"""
from dataclasses import dataclass

import cv2
import numpy as np


@dataclass
class ExpandParams:
    edge_abs_m: float = 0.04       # neighbour depth jump that counts as a discontinuity ...
    edge_rel: float = 0.03         # ... or this fraction of the depth, whichever is larger
    touch_px: int = 40             # min. pixels of a surface touching the (dilated) seed mask
    max_area_frac: float = 0.25    # surfaces larger than this fraction of the image are background
    max_behind_m: float = 0.30     # surface median depth may be at most this far behind the mover
    min_area_px: int = 400         # ignore tiny fragments
    seed_dilate_px: int = 5


def depth_edges(depth, p: ExpandParams):
    """Boolean map of pixels next to a depth discontinuity or with invalid depth."""
    d = depth.astype(np.float32)
    invalid = d < 0.05
    thr = np.maximum(p.edge_abs_m, p.edge_rel * d)
    edge = np.zeros_like(invalid)
    for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1)):
        shifted = np.roll(np.roll(d, -dy, 0), -dx, 1)
        jump = (np.abs(d - shifted) > thr) | (shifted < 0.05)
        edge |= jump
        edge |= np.roll(np.roll(jump, dy, 0), dx, 1)   # mark both sides of the jump
    edge[0, :] = edge[-1, :] = edge[:, 0] = edge[:, -1] = True
    return edge | invalid


def expand_mask(mask, depth, p: ExpandParams = ExpandParams(), return_debug=False):
    """mask: uint8 {0,1} dynamic mask from the detector; depth: float metres. Returns expanded mask."""
    seed = mask > 0
    out = seed.copy()
    accepted = []
    if seed.sum() > 0:
        k = 2 * p.seed_dilate_px + 1
        seed_d = cv2.dilate(seed.astype(np.uint8), np.ones((k, k), np.uint8)) > 0
        seed_depth = np.median(depth[seed & (depth > 0.05)]) if (seed & (depth > 0.05)).any() else None
        # fill isolated invalid-depth pixels (sensor speckle) so they do not fragment surfaces
        filled = depth.copy()
        holes = filled < 0.05
        if holes.any():
            med = cv2.medianBlur(filled.astype(np.float32), 5)
            filled[holes] = med[holes]
        free = ~depth_edges(filled, p)
        n, labels, stats, _ = cv2.connectedComponentsWithStats(free.astype(np.uint8), connectivity=4)
        img_area = mask.shape[0] * mask.shape[1]
        touch = np.bincount(labels[seed_d].ravel(), minlength=n)
        # area a surface would ADD (outside the seed): the mover's own surface may be large
        added = np.bincount(labels[~seed].ravel(), minlength=n)
        for c in range(1, n):
            if touch[c] < p.touch_px or added[c] < p.min_area_px or added[c] > p.max_area_frac * img_area:
                continue
            comp = (labels == c) & ~seed
            if seed_depth is not None and np.median(filled[comp]) > seed_depth + p.max_behind_m:
                continue
            out |= comp
            accepted.append(c)
        # close the 1-2 px edge seams between the seed and accepted surfaces
        out = cv2.morphologyEx(out.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8)) > 0
    out = out.astype(np.uint8)
    if return_debug:
        return out, dict(n_accepted=len(accepted), added_px=int(out.sum() - seed.sum()))
    return out
