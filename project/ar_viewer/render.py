"""Software rasteriser + AR compositing: depth-tested occlusion, lighting estimate, contact shadow."""
import cv2
import numpy as np


def rasterize(V_cam, F, face_colors, K, h, w, light_dir_cam):
    """Z-buffered flat-shaded rasterisation. Returns (color HxWx3 float, depth HxW (inf = empty), normal-shade)."""
    zbuf = np.full((h, w), np.inf, np.float32)
    color = np.zeros((h, w, 3), np.float32)
    fx, fy, cx, cy = K[0, 0], K[1, 1], K[0, 2], K[1, 2]
    for f, col in zip(F, face_colors):
        P = V_cam[f]
        if (P[:, 2] <= 0.05).any():
            continue
        n = np.cross(P[1] - P[0], P[2] - P[0])
        if np.linalg.norm(n) < 1e-12:
            continue
        n /= np.linalg.norm(n)
        if n @ P[0] > 0:            # orient towards the camera (z-buffer resolves hidden faces)
            n = -n
        lam = max(0.0, float(n @ -light_dir_cam))
        uv = np.stack([fx * P[:, 0] / P[:, 2] + cx, fy * P[:, 1] / P[:, 2] + cy], 1)
        x0, y0 = np.floor(uv.min(0)).astype(int)
        x1, y1 = np.ceil(uv.max(0)).astype(int)
        x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, w - 1), min(y1, h - 1)
        if x0 > x1 or y0 > y1:
            continue
        ys, xs = np.mgrid[y0:y1 + 1, x0:x1 + 1]
        (ax, ay), (bx, by), (qx, qy) = uv
        den = (by - qy) * (ax - qx) + (qx - bx) * (ay - qy)
        if abs(den) < 1e-9:
            continue
        l0 = ((by - qy) * (xs - qx) + (qx - bx) * (ys - qy)) / den
        l1 = ((qy - ay) * (xs - qx) + (ax - qx) * (ys - qy)) / den
        l2 = 1 - l0 - l1
        inside = (l0 >= 0) & (l1 >= 0) & (l2 >= 0)
        if not inside.any():
            continue
        z = 1.0 / (l0 / P[0, 2] + l1 / P[1, 2] + l2 / P[2, 2])   # perspective-correct depth
        sub = zbuf[y0:y1 + 1, x0:x1 + 1]
        upd = inside & (z < sub)
        sub[upd] = z[upd]
        color[y0:y1 + 1, x0:x1 + 1][upd] = np.asarray(col, np.float32) * (0.35 + 0.65 * lam)
    return color, zbuf


def estimate_lighting(img_bgr, dyn_mask=None, ref_luma=0.45):
    """Global lighting estimate from the static background: intensity gain + grey-world colour cast."""
    f = img_bgr.astype(np.float32) / 255.0
    sel = np.ones(f.shape[:2], bool) if dyn_mask is None else dyn_mask == 0
    mean = f[sel].mean(0) + 1e-6                       # B, G, R
    luma = float(mean @ np.array([0.114, 0.587, 0.299]))
    gain = np.clip(luma / ref_luma, 0.15, 1.6)
    cast = np.clip(mean / mean.mean(), 0.7, 1.3)
    return gain, cast


def fill_depth(depth):
    d = depth.copy()
    holes = d < 0.05
    if holes.any():
        med = cv2.medianBlur(d.astype(np.float32), 5)
        d[holes] = med[holes]
    return d


def composite(img_bgr, real_depth, obj_color, obj_z, gain=1.0, cast=(1, 1, 1),
              occlusion=True, tol=0.02, shadow=None, feather=True):
    """Blend the rendered object into the frame.

    occlusion: hide object pixels that lie behind the real surface (sensor or estimated depth).
    Pixels with no real depth count as 'far' (object visible).
    """
    out = img_bgr.astype(np.float32)
    if shadow is not None:
        out *= (1.0 - 0.45 * shadow[..., None])
    vis = np.isfinite(obj_z)
    if occlusion and real_depth is not None:
        rd = np.where(real_depth > 0.05, real_depth, np.inf)
        vis &= obj_z < rd + tol
    alpha = vis.astype(np.float32)
    if feather:   # soften the 1-px aliasing at occlusion / silhouette boundaries
        alpha = cv2.GaussianBlur(alpha, (3, 3), 0.8) * (cv2.dilate(vis.astype(np.uint8), np.ones((3, 3))) > 0)
    obj = np.clip(obj_color * gain * np.asarray(cast, np.float32), 0, 255)
    out = out * (1 - alpha[..., None]) + obj * alpha[..., None]
    return out.clip(0, 255).astype(np.uint8), vis


def contact_shadow(V_obj_world, T_cw, R_wo, p_wo, K, h, w):
    """Soft blob shadow: object footprint projected straight down onto its supporting plane."""
    Vl = (V_obj_world - p_wo) @ R_wo                 # object-local coordinates (z = up)
    r = 1.15 * np.max(np.linalg.norm(Vl[:, :2], axis=1))
    ang = np.linspace(0, 2 * np.pi, 48, endpoint=False)
    ring = np.stack([r * np.cos(ang), r * np.sin(ang), np.full_like(ang, 0.002)], 1)
    Pw = ring @ R_wo.T + p_wo
    Pc = Pw @ T_cw[:3, :3].T + T_cw[:3, 3]
    if (Pc[:, 2] <= 0.05).any():
        return None
    uv = np.stack([K[0, 0] * Pc[:, 0] / Pc[:, 2] + K[0, 2], K[1, 1] * Pc[:, 1] / Pc[:, 2] + K[1, 2]], 1)
    m = np.zeros((h, w), np.float32)
    cv2.fillPoly(m, [uv.astype(np.int32)], 1.0)
    k = max(3, int(0.25 * (uv.max(0) - uv.min(0)).max()) | 1)
    return cv2.GaussianBlur(m, (k, k), 0)
