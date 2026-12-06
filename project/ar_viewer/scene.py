"""Anchoring a virtual object on a real surface, and simple procedural meshes."""
import numpy as np


def fit_plane_ransac(points, iters=300, thresh=0.015, seed=0):
    """points (N,3) -> (normal, d, inlier_mask) for plane n.x + d = 0."""
    rng = np.random.default_rng(seed)
    best = (None, None, np.zeros(len(points), bool))
    for _ in range(iters):
        a, b, c = points[rng.choice(len(points), 3, replace=False)]
        n = np.cross(b - a, c - a)
        if np.linalg.norm(n) < 1e-9:
            continue
        n /= np.linalg.norm(n)
        d = -n @ a
        inl = np.abs(points @ n + d) < thresh
        if inl.sum() > best[2].sum():
            best = (n, d, inl)
    n, d, inl = best
    # least-squares refinement on the inliers
    P = points[inl]
    c = P.mean(0)
    n = np.linalg.svd(P - c)[2][-1]
    return n, -n @ c, np.abs(points @ n - n @ c) < thresh


def anchor_on_surface(depth, K, u, v, win=60, stride=3):
    """Place an anchor where the ray through pixel (u, v) meets the dominant plane around it.

    Returns (p_cam (3,), R_cam_obj (3,3)) with the object's +z axis along the surface normal
    (pointing towards the camera side), or raises if there is no usable surface.
    """
    fx, fy, cx, cy = K[0, 0], K[1, 1], K[0, 2], K[1, 2]
    h, w = depth.shape
    ys, xs = np.mgrid[max(0, v - win):min(h, v + win):stride, max(0, u - win):min(w, u + win):stride]
    z = depth[ys, xs]
    ok = (z > 0.1) & (z < 6.0)
    if ok.sum() < 50:
        raise ValueError("not enough valid depth around the anchor pixel")
    P = np.stack([(xs[ok] - cx) * z[ok] / fx, (ys[ok] - cy) * z[ok] / fy, z[ok]], 1)
    n, d, inl = fit_plane_ransac(P)
    if n @ (-P[inl].mean(0)) < 0:      # normal towards the camera
        n, d = -n, -d
    ray = np.array([(u - cx) / fx, (v - cy) / fy, 1.0])
    t = -d / (n @ ray)
    p = ray * t
    # object frame: z = surface normal, x = projection of the camera x axis onto the plane
    x = np.array([1.0, 0, 0]) - n * n[0]
    x /= np.linalg.norm(x)
    y = np.cross(n, x)
    return p, np.stack([x, y, n], 1), inl.mean()


def cube(size=0.2):
    s = size / 2
    V = np.array([[x, y, z] for z in (0, size) for y in (-s, s) for x in (-s, s)], float)
    # 12 triangles, outward winding
    F = np.array([[0, 2, 1], [1, 2, 3], [4, 5, 6], [5, 7, 6], [0, 1, 4], [1, 5, 4],
                  [2, 6, 3], [3, 6, 7], [0, 4, 2], [2, 4, 6], [1, 3, 5], [3, 7, 5]])
    return V, F


def icosphere(radius=0.1, subdiv=2, center=(0, 0, 0)):
    t = (1 + 5 ** 0.5) / 2
    V = [[-1, t, 0], [1, t, 0], [-1, -t, 0], [1, -t, 0], [0, -1, t], [0, 1, t],
         [0, -1, -t], [0, 1, -t], [t, 0, -1], [t, 0, 1], [-t, 0, -1], [-t, 0, 1]]
    F = [[0, 11, 5], [0, 5, 1], [0, 1, 7], [0, 7, 10], [0, 10, 11], [1, 5, 9], [5, 11, 4], [11, 10, 2],
         [10, 7, 6], [7, 1, 8], [3, 9, 4], [3, 4, 2], [3, 2, 6], [3, 6, 8], [3, 8, 9], [4, 9, 5],
         [2, 4, 11], [6, 2, 10], [8, 6, 7], [9, 8, 1]]
    V = [np.array(v, float) / np.linalg.norm(v) for v in V]
    for _ in range(subdiv):
        cache, F2 = {}, []

        def mid(a, b):
            k = (min(a, b), max(a, b))
            if k not in cache:
                m = V[a] + V[b]
                V.append(m / np.linalg.norm(m))
                cache[k] = len(V) - 1
            return cache[k]
        for a, b, c in F:
            ab, bc, ca = mid(a, b), mid(b, c), mid(c, a)
            F2 += [[a, ab, ca], [b, bc, ab], [c, ca, bc], [ab, bc, ca]]
        F = F2
    return np.array(V) * radius + np.array(center), np.array(F)


def demo_object(scale=1.0):
    """A cube with a sphere on top (shows shading, occlusion and perspective clearly)."""
    Vc, Fc = cube(0.16 * scale)
    Vs, Fs = icosphere(0.07 * scale, 2, center=(0, 0, 0.16 * scale + 0.07 * scale))
    colors = np.vstack([np.tile([60, 140, 235], (len(Fc), 1)), np.tile([60, 200, 90], (len(Fs), 1))])  # BGR albedo
    return np.vstack([Vc, Vs]), np.vstack([Fc, Fs + len(Vc)]), colors
