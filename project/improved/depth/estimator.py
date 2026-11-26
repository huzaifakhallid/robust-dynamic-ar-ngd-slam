"""Monocular depth with Depth Anything V2-Small (Yang et al., NeurIPS 2024) on OpenVINO.

Depth Anything V2 predicts *relative inverse depth* (disparity up to unknown scale and
shift). To get metric depth we fit `1/depth = a * pred + b` against a few known depths:
sensor depth (for evaluation) or the sparse SLAM map points (in the monocular system).

The ONNX export is from https://huggingface.co/onnx-community/depth-anything-v2-small
(Apache-2.0, same weights as depth-anything/Depth-Anything-V2-Small).
"""
from pathlib import Path

import cv2
import numpy as np
import openvino as ov

MEAN = np.array([0.485, 0.456, 0.406], np.float32)
STD = np.array([0.229, 0.224, 0.225], np.float32)
MODELS = Path(__file__).resolve().parents[1] / "models"


def input_shape_for(height, aspect=4 / 3):
    """Network input (h, w): both multiples of the ViT patch size 14, close to the image aspect."""
    h = int(round(height / 14)) * 14
    w = int(round(h * aspect / 14)) * 14
    return h, w


class DepthAnythingV2:
    """Relative inverse-depth predictor.

    device    : "GPU" (Intel iGPU), "CPU" or "AUTO"
    height    : network input height in pixels (518 = training resolution; smaller = faster)
    precision : "fp32", or "fp16" (GPU default inference precision), or "int8" (quantized model)
    """

    def __init__(self, device="GPU", height=364, precision="fp16", aspect=4 / 3, model_path=None):
        self.h, self.w = input_shape_for(height, aspect)
        if model_path is None:
            name = "depth_anything_v2_small_int8.onnx" if precision == "int8" else "depth_anything_v2_small_fp32.onnx"
            model_path = MODELS / name
        core = ov.Core()
        model = core.read_model(str(model_path))
        model.reshape({model.inputs[0].any_name: [1, 3, self.h, self.w]})  # static shape = faster
        cfg = {}
        if precision in ("fp32", "fp16"):
            cfg["INFERENCE_PRECISION_HINT"] = "f32" if precision == "fp32" else "f16"
        cfg["PERFORMANCE_HINT"] = "LATENCY"
        self.compiled = core.compile_model(model, device, cfg)
        self.request = self.compiled.create_infer_request()
        self.device, self.precision = device, precision

    def preprocess(self, bgr):
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
        rgb = cv2.resize(rgb, (self.w, self.h), interpolation=cv2.INTER_CUBIC)
        x = (rgb - MEAN) / STD
        return x.transpose(2, 0, 1)[None].astype(np.float32)

    def __call__(self, bgr):
        """Return relative inverse depth (H x W, float32, larger = closer) at the image size."""
        out = self.request.infer({0: self.preprocess(bgr)})
        disp = next(iter(out.values()))[0]
        if disp.ndim == 3:
            disp = disp[0]
        return cv2.resize(disp.astype(np.float32), (bgr.shape[1], bgr.shape[0]), interpolation=cv2.INTER_LINEAR)


def fit_inverse_depth(pred, depth, mask=None, robust_iters=3):
    """Least-squares (a, b) with 1/depth ~= a * pred + b on valid pixels, with simple outlier trimming."""
    valid = (depth > 0) if mask is None else (mask & (depth > 0))
    p = pred[valid].astype(np.float64)
    q = 1.0 / depth[valid].astype(np.float64)
    keep = np.ones_like(p, bool)
    a, b = 1.0, 0.0
    for _ in range(robust_iters):
        A = np.stack([p[keep], np.ones(keep.sum())], 1)
        (a, b), *_ = np.linalg.lstsq(A, q[keep], rcond=None)
        r = np.abs(a * p + b - q)
        keep = r <= np.percentile(r, 90) if keep.sum() > 20 else keep
    return a, b


def to_metric(pred, a, b, min_depth=0.1, max_depth=20.0):
    inv = a * pred + b
    depth = np.zeros_like(pred, np.float32)
    ok = inv > 1.0 / max_depth
    depth[ok] = np.clip(1.0 / inv[ok], min_depth, max_depth)
    return depth
