"""Interactive demo: baseline vs our system, AR rendered live from the recorded evaluation runs,
plus an optional live-camera occlusion mode (phone over Wi-Fi or a webcam) using monocular depth.

  python ar_viewer/demo_app.py [--final improved_v3_2] [--phone http://<phone-ip>:8080/video | --camera 0]

Scenarios (M = menu):
  1  LIVE carried box: baseline and our tracker both run now in WSL; AR is drawn on each tracker's live pose
  2  LIVE fast rotation (TUM walking_rpy): the baseline usually aborts at the tracking loss (4 of 5 evaluation runs)
  3  RECORDED carried box (run_1 of the evaluation, pose error vs ground truth shown)
  4  RECORDED fast rotation (run_1)
  5  AR rendering (same pose): naive overlay vs occlusion + lighting + shadow
  6  Phone camera: static phone/webcam, Depth Anything V2-S depth, depth-tested occlusion (needs --phone or --camera)

Keys: SPACE pause | , . step (paused) | O occlusion | L lighting | S shadow | J jump absorber | R restart | Q quit
Live trackers are non-deterministic (as in the evaluation), so a live run may differ from the recorded one.
Live mode: click to place the object, C recalibrate the empty scene, + - assumed object distance, V depth view.

Replays use run_1 of each system (a fixed choice) and its raw SLAM poses; the pose error shown is the distance to
ground truth after aligning the whole trajectory (as in ATE). Live mode has no tracking: the camera must stay still.
"""
import argparse
import re
import sys
import threading
import time
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ar_viewer.camera import Intrinsics, load_frames, load_intrinsics, load_trajectory, match_poses  # noqa: E402
from ar_viewer.render import composite, contact_shadow, estimate_lighting, fill_depth, rasterize  # noqa: E402
from ar_viewer.run_ar import build_anchor, read_depth, render_frame  # noqa: E402
from ar_viewer.scene import demo_object  # noqa: E402
from ar_viewer.smoothing import JumpAbsorber  # noqa: E402

WIN = "Robust dynamic-scene AR - demo"
PW, PH = 640, 480          # pane size
BAR = 78                   # bottom status bar height
KEY_LEFT, KEY_RIGHT = 2424832, 2555904


# ----------------------------------------------------------------------------------------------- helpers
def run_info(system, seq, run="run_1"):
    d = ROOT / "results" / system / "main" / seq / run
    log = (d / "run.log").read_text(errors="ignore")
    status = int(re.search(r"exit_status (\d+)", log).group(1))
    ate = None
    if (d / "ate.txt").exists():
        m = re.search(r"rmse\s+([0-9.]+)", (d / "ate.txt").read_text())
        ate = float(m.group(1)) * 100 if m else None
    fr = re.findall(r"Frame (\d+) end", log)
    err = ("OpenCV assertion in calcOpticalFlowPyrLK (empty point list)" if "lkpyramid" in log
           else "NaN in Sim3Solver (loop closing)" if "NaN" in log else "")
    return dict(dir=d, status=status, ate=ate, last=int(fr[-1]) if fr else 0, err=err)


def load_txt(p):
    return np.array([[float(x) for x in l.split()] for l in open(p) if l.strip() and not l.startswith("#")])


def frame_errors(traj, gt_path, frame_times):
    """Per image frame: |p_est - p_gt| in cm after SE(3) Umeyama alignment of the whole trajectory."""
    est, gt = load_txt(traj), load_txt(gt_path)
    j = np.searchsorted(gt[:, 0], est[:, 0]).clip(1, len(gt) - 1)
    j = np.where(np.abs(gt[j - 1, 0] - est[:, 0]) < np.abs(gt[j, 0] - est[:, 0]), j - 1, j)
    ok = np.abs(gt[j, 0] - est[:, 0]) < 0.02
    P, Q = est[ok, 1:4], gt[j[ok], 1:4]
    mp, mq = P.mean(0), Q.mean(0)
    U, _, Vt = np.linalg.svd((Q - mq).T @ (P - mp))
    D = np.eye(3); D[2, 2] = np.sign(np.linalg.det(U @ Vt))
    e = np.linalg.norm((U @ D @ Vt @ (P - mp).T).T + mq - Q, axis=1) * 100
    te = est[ok, 0]
    out = {}
    for i, t in enumerate(frame_times):
        k = np.searchsorted(te, t).clip(1, len(te) - 1)
        k = k - 1 if abs(te[k - 1] - t) < abs(te[k] - t) else k
        if abs(te[k] - t) < 0.02:
            out[i] = e[k]
    return out


def header(img, lines, color=(255, 255, 255)):
    cv2.rectangle(img, (0, 0), (img.shape[1], 24 * len(lines) + 8), (0, 0, 0), -1)
    for i, t in enumerate(lines):
        cv2.putText(img, t, (8, 22 + 24 * i), cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 1 + (i == 0), cv2.LINE_AA)
    return img


def fit(img):
    return img if img.shape[:2] == (PH, PW) else cv2.resize(img, (PW, PH))


# ----------------------------------------------------------------------------------------------- replays
class Replay:
    """Two panes over one recorded sequence. kind='systems': baseline vs final; kind='render': naive vs full."""

    def __init__(self, title, data_rel, seq, yaml, final, anchor_frame, anchor_px, frames, kind="systems"):
        self.title, self.kind = title, kind
        self.cam = load_intrinsics(yaml)
        self.fr = load_frames(ROOT / "data" / data_rel)
        self.lo, self.hi = frames
        self.i = self.lo
        t_img = np.array([f[0] for f in self.fr])
        gt = ROOT / "data" / data_rel / "groundtruth.txt"
        systems = [("baseline", "BASELINE NGD-SLAM"), (final, "OURS (final)")] if kind == "systems" else [(final, "OURS")]
        self.panes = []
        for system, name in systems:
            info = run_info(system, seq)
            traj = info["dir"] / "CameraTrajectory.txt"
            p = dict(name=name, info=info, raw=None)
            if traj.exists():
                raw = match_poses(t_img, *load_trajectory(traj))
                ab = JumpAbsorber()
                p.update(raw=raw, absorbed=[ab(x, f[0]) for x, f in zip(raw, self.fr)],
                         anchor=build_anchor(self.fr, raw, self.cam, anchor_frame, *anchor_px, 1.0),
                         err=frame_errors(traj, gt, t_img))
            self.panes.append(p)

    def step(self, d=1):
        self.i = self.lo + (self.i - self.lo + d) % (self.hi - self.lo)

    def render(self, t):
        i = self.i
        img = cv2.imread(str(self.fr[i][1]))
        depth = fill_depth(read_depth(self.fr[i][3]))
        tiles = []
        if self.kind == "render":
            p = self.panes[0]
            pose = (p["absorbed"] if t["absorb"] else p["raw"])[i]
            naive, _ = render_frame(img, depth, pose, p["anchor"], self.cam, occlusion=False, lighting=False, shadow=False)
            full, _ = render_frame(img, depth, pose, p["anchor"], self.cam, occlusion=t["occ"], lighting=t["light"],
                                   shadow=t["shadow"])
            on = [k for k, v in (("occlusion", t["occ"]), ("lighting", t["light"]), ("shadow", t["shadow"])) if v]
            return [header(naive, ["NAIVE OVERLAY", f"frame {i}"]),
                    header(full, ["OURS: " + (" + ".join(on) if on else "all effects off"), f"frame {i}"])]
        for p in self.panes:
            info = p["info"]
            head = f"{p['name']}   run_1   " + (f"ATE {info['ate']:.1f} cm" if info["ate"] is not None
                                                  else f"exit code {info['status']}")
            if p["raw"] is None:          # crashed: the process aborted and wrote no trajectory
                if i <= info["last"]:
                    tile = header(img.copy(), [head, f"frame {i}   (no pose saved: this run aborts at frame {info['last']})"])
                else:
                    tile = (img * 0.25).astype(np.uint8)
                    header(tile, [head, f"CRASHED at frame {info['last']}"], (90, 90, 255))
                    import textwrap
                    for n, line in enumerate(textwrap.wrap("terminate called: " + info["err"], 44)):
                        cv2.putText(tile, line, (10, PH // 2 + 26 * n), 0, 0.6, (200, 200, 255), 1, cv2.LINE_AA)
            else:
                pose = (p["absorbed"] if t["absorb"] else p["raw"])[i]
                tile, _ = render_frame(img, depth, pose, p["anchor"], self.cam, occlusion=t["occ"], lighting=t["light"],
                                       shadow=t["shadow"])
                e = p["err"].get(i)
                col = (255, 255, 255) if e is None or e < 5 else (80, 200, 255) if e < 10 else (90, 90, 255)
                header(tile, [head, f"frame {i}   pose error now: " + (f"{e:.1f} cm" if e is not None else "no pose")],
                       col)
            tiles.append(tile)
        return tiles


# ----------------------------------------------------------------------------------------------- live camera
class Grabber(threading.Thread):
    """Keeps only the newest frame, so the display never lags behind a slow network stream."""

    def __init__(self, src):
        super().__init__(daemon=True)
        self.cap = cv2.VideoCapture(src)
        # a video file (e.g. a clip recorded on the phone beforehand) is played at 30 fps in a loop
        self.is_file = isinstance(src, str) and not src.lower().startswith(("http", "rtsp"))
        self.frame, self.ok = None, self.cap.isOpened()
        self.start()

    def run(self):
        while self.ok:
            ok, f = self.cap.read()
            if not ok:
                if self.is_file:
                    self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                time.sleep(0.05)
                continue
            self.frame = f
            if self.is_file:
                time.sleep(1 / 30)


class Live:
    """Static camera + monocular depth. The empty scene is calibrated once; afterwards each frame's relative depth is
    rescaled to that reference (robust median over the static background), so people in front hide the object."""

    title = "Live camera: monocular depth occlusion (camera must stay still)"

    def __init__(self, src, hfov=66.0, dist=1.5, pitch=10.0):
        from improved.depth.estimator import DepthAnythingV2
        self.grab = Grabber(src)
        self.dist, self.hfov, self.pitch = dist, hfov, pitch
        self.cam = Intrinsics(fx=PW / 2 / np.tan(np.radians(hfov) / 2), fy=PW / 2 / np.tan(np.radians(hfov) / 2),
                              cx=PW / 2, cy=PH / 2, width=PW, height=PH)
        for dev in ("GPU", "CPU"):
            try:
                self.net = DepthAnythingV2(device=dev, height=266, precision="fp16" if dev == "GPU" else "fp32")
                self.dev = dev
                break
            except Exception as ex:  # no iGPU plugin -> CPU
                print("depth on", dev, "failed:", ex)
        self.px = (PW // 2, int(PH * 0.78))
        self.ref = self.anchor = None
        self.view_depth = False
        self.ms = 0.0

    def frame(self):
        f = self.grab.frame
        return None if f is None else fit(f)

    def calibrate(self):
        acc = []
        for _ in range(5):
            f = self.frame()
            if f is not None:
                acc.append(self.net(f))
            time.sleep(0.05)
        if not acc:
            return
        self.ref = np.median(acc, 0)
        self.place(*self.px)

    def place(self, u, v):
        self.px = (u, v)
        if self.ref is None:
            return
        # Monocular depth is only known up to scale and shift, so a plane fitted to it is tilted. Instead the object
        # stands upright for a camera pitched down by `pitch` degrees ([ ] keys), at the assumed distance `dist`.
        th = np.radians(self.pitch)
        up = np.array([0.0, -np.cos(th), -np.sin(th)])
        x = np.array([1.0, 0.0, 0.0])
        R = np.stack([x, np.cross(up, x), up], 1)
        p = self.cam.backproject(u, v, self.dist)
        V, F, C = demo_object(1.0)
        self.anchor = dict(p_w=p, R_wo=R, V_w=V @ R.T + p, F=F, colors=C)
        # static camera: the rendered object and its shadow are the same in every frame, so draw them once
        a = self.anchor
        light = -(R[:, 2]) + 0.4 * R[:, 0]
        light /= np.linalg.norm(light)
        self.obj = rasterize(a["V_w"], F, C, self.cam.K, PH, PW, light)
        self.shadow = contact_shadow(a["V_w"], np.eye(4), R, p, self.cam.K, PH, PW)

    def metric(self, disp):
        """Pseudo-metric depth: inverse of disparity, scaled so the anchor pixel of the reference is `dist` metres."""
        u, v = self.px
        k = self.dist * np.median(self.ref[max(0, v - 4):v + 5, max(0, u - 4):u + 5])
        return np.where(disp > 1e-6, k / np.maximum(disp, 1e-6), 0).astype(np.float32)

    def step(self, d=1):
        pass

    def render(self, t):
        img = self.frame()
        if img is None:
            blank = np.zeros((PH, PW, 3), np.uint8)
            msg = ["waiting for camera stream...", "phone: IP Webcam app -> Start server; same Wi-Fi"]
            return [header(blank.copy(), msg), header(blank, msg)]
        if self.ref is None:
            self.calibrate()
        if self.ref is None or self.anchor is None:
            return [header(img.copy(), ["calibrating..."]), header(img.copy(), ["calibrating..."])]
        t0 = time.perf_counter()
        disp = self.net(img)
        # align this frame's scale to the empty-scene reference using only pixels that still look like it
        # (people in front change their pixels a lot and are left out after the first pass)
        r = np.log(np.maximum(self.ref, 1e-6) / np.maximum(disp, 1e-6))[::4, ::4]
        m = np.median(r)
        for _ in range(2):
            m = np.median(r[np.abs(r - m) < 0.08])
        s = float(np.exp(m))
        depth = self.metric(disp * s)
        self.ms = 0.8 * self.ms + 0.2 * (time.perf_counter() - t0) * 1000 if self.ms else (time.perf_counter() - t0) * 1000
        col, z = self.obj
        gain, cast = estimate_lighting(img) if t["light"] else (1.0, (1, 1, 1))
        sh = self.shadow if t["shadow"] else None
        if sh is not None and t["occ"]:
            sh = sh * ((depth <= 0.05) | (depth > self.anchor["p_w"][2] - 0.15))
        full, _ = composite(img, depth if t["occ"] else None, col, z, gain, cast, occlusion=t["occ"], shadow=sh)
        if self.view_depth:
            left = cv2.applyColorMap(cv2.normalize(-np.log(np.maximum(depth, 0.05)), None, 0, 255,
                                                   cv2.NORM_MINMAX).astype(np.uint8), cv2.COLORMAP_TURBO)
            lt = "DEPTH ANYTHING V2-S (near = red)"
        else:
            left, _ = composite(img, None, col, z, occlusion=False)
            lt = "NAIVE OVERLAY"
        info = f"depth {self.dev} {self.ms:.0f} ms   object ~{self.dist:.1f} m (+/-)   tilt {self.pitch:.0f} deg ([ ])"
        return [header(left, [lt, info]), header(full, ["OURS: occlusion from estimated depth", "click to place, C = recalibrate"])]


# ----------------------------------------------------------------------------------------------- live SLAM
WSL_PROJ = "/mnt/c/Users/huzaifakhallid/Desktop/Computer Vision/project"
STATE = {-1: "NOT READY", 0: "NO IMAGES", 1: "INITIALISING", 2: "TRACKING", 3: "LOST (recovering)", 4: "LOST", 5: "TRACKING"}


class Tracker(threading.Thread):
    """One NGD-SLAM build running now in WSL; reads its live pose stream (scripts/stream_ngd.sh)."""

    def __init__(self, build, data_rel, yaml_wsl, frame_times):
        super().__init__(daemon=True)
        import subprocess
        from collections import deque
        cmd = ["wsl", "-d", "Ubuntu-22.04", "-u", "cv", "--", "bash", f"{WSL_PROJ}/scripts/stream_ngd.sh", build, data_rel]
        if yaml_wsl:
            cmd.append(yaml_wsl)
        self.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1,
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self.ft = frame_times
        self.poses = {}               # frame index -> raw Twc
        self.latest = None            # (frame index, state)
        self.exit = None
        self.err = ""
        self.log = deque(maxlen=3)
        self.t0 = time.time()
        self.start()

    def run(self):
        from scipy.spatial.transform import Rotation
        for line in self.proc.stdout:
            line = line.rstrip()
            if line.startswith("POSE "):
                v = line.split()
                t, st = float(v[1]), int(v[2])
                k = int(np.argmin(np.abs(self.ft - t)))
                T = np.eye(4)
                T[:3, :3] = Rotation.from_quat([float(x) for x in v[6:10]]).as_matrix()
                T[:3, 3] = [float(x) for x in v[3:6]]
                self.poses[k] = T
                self.latest = (k, st)
            elif line.startswith("EXIT "):
                self.exit = int(line.split()[1])
            else:
                if "terminate called" in line or "what()" in line or "[crash]" in line or "Assertion" in line:
                    self.err = (self.err + " " + line.strip())[-160:]
                if line.strip() and not line.startswith("Average processing") and not line.startswith("Frame "):
                    self.log.append(line.strip()[:80])

    def stop(self):
        try:
            self.proc.kill()
        except Exception:
            pass


def kill_live_trackers():
    import subprocess
    subprocess.run(["wsl", "-d", "Ubuntu-22.04", "-u", "cv", "--", "pkill", "-f", "Examples/RGB-D/rgbd_tum"],
                   capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


class LiveSLAM:
    """Runs the baseline and our build NOW, side by side, and renders AR on each tracker's live pose."""

    def __init__(self, title, data_rel, yaml, anchor_frame, anchor_px):
        self.title, self.data_rel = title, data_rel
        self.cam = load_intrinsics(yaml)
        self.yaml_wsl = f"{WSL_PROJ}/{Path(yaml).relative_to(ROOT).as_posix()}" if yaml else None
        self.fr = load_frames(ROOT / "data" / data_rel)
        self.ft = np.array([f[0] for f in self.fr])
        self.anchor_frame, self.anchor_px = anchor_frame, anchor_px
        self.trk = []
        self.restart()

    def restart(self):
        for t in self.trk:
            t.stop()
        kill_live_trackers()
        self.trk = [Tracker(b, self.data_rel, self.yaml_wsl, self.ft) for b in ("baseline", "improved")]
        self.names = ["BASELINE NGD-SLAM (running now)", "OURS v3.2 (running now)"]
        self.anchor = [None, None]
        self.absorbers = [JumpAbsorber(), JumpAbsorber()]
        self.abs_pose = [None, None]
        self.last_k = [-1, -1]
        self.cache = [None, None]      # (key, tile): redraw only when the tracker produced a new frame

    def stop(self):
        for t in self.trk:
            t.stop()
        kill_live_trackers()

    def step(self, d=1):
        pass

    def render(self, t):
        tiles = []
        for j, trk in enumerate(self.trk):
            name = self.names[j]
            el = time.time() - trk.t0
            if trk.latest is None:
                blank = np.full((PH, PW, 3), 30, np.uint8)
                msg = ["starting tracker in WSL...", f"{el:.0f} s"] + list(trk.log)[-2:]
                if trk.exit is not None:
                    msg = [f"tracker exited with code {trk.exit} before the first frame"] + list(trk.log)
                tiles.append(header(blank, [name] + msg))
                continue
            k, st = trk.latest
            key = (k, st, trk.exit, self.anchor[j] is not None, t["absorb"], t["occ"], t["light"], t["shadow"])
            if self.cache[j] is not None and self.cache[j][0] == key:
                tiles.append(self.cache[j][1])
                continue
            img = cv2.imread(str(self.fr[k][1]))
            if trk.exit not in (None, 0):          # crashed: freeze on the last frame it processed
                tile = (img * 0.3).astype(np.uint8)
                header(tile, [name, f"CRASHED after frame {k}  (exit code {trk.exit})"], (90, 90, 255))
                import textwrap
                for n, line in enumerate(textwrap.wrap(trk.err or {139: "Segmentation fault (signal 11): invalid memory access",
                                                                134: "Aborted (signal 6)"}.get(trk.exit, "process terminated"), 46)[:5]):
                    cv2.putText(tile, line, (10, PH // 2 + 26 * n), 0, 0.58, (200, 200, 255), 1, cv2.LINE_AA)
                self.cache[j] = (key, tile)
                tiles.append(tile)
                continue
            T = trk.poses.get(k)
            if self.anchor[j] is None and k >= self.anchor_frame and T is not None:
                poses = [trk.poses.get(i) for i in range(len(self.fr))]
                self.anchor[j] = build_anchor(self.fr, poses, self.cam, k, *self.anchor_px, 1.0)
            if k != self.last_k[j] and T is not None:   # feed the jump absorber every new pose in order
                for i in range(self.last_k[j] + 1, k + 1):
                    if i in trk.poses:
                        self.abs_pose[j] = self.absorbers[j](trk.poses[i], self.ft[i])
                self.last_k[j] = k
            pose = self.abs_pose[j] if t["absorb"] else T
            depth = fill_depth(read_depth(self.fr[k][3]))
            if self.anchor[j] is not None:
                tile, _ = render_frame(img, depth, pose, self.anchor[j], self.cam, occlusion=t["occ"],
                                       lighting=t["light"], shadow=t["shadow"])
            else:
                tile = img.copy()
            done = "   FINISHED" if trk.exit == 0 else ""
            col = (255, 255, 255) if st in (2, 5) else (80, 200, 255)
            sub = (f"frame {k}/{len(self.fr)}   {STATE.get(st, st)}{done}" if self.anchor[j] is not None
                   else f"frame {k}   {STATE.get(st, st)}   (object appears at frame {self.anchor_frame})")
            tile = header(tile, [name, sub], col)
            self.cache[j] = (key, tile)
            tiles.append(tile)
        return tiles


# ----------------------------------------------------------------------------------------------- menu
class Menu:
    title = "Robust dynamic-scene AR on a CPU  |  NGD-SLAM failure analysis and repair"

    def __init__(self, has_phone):
        self.has_phone = has_phone

    def step(self, d=1):
        pass

    def render(self, t):
        img = np.full((PH, 2 * PW, 3), (53, 42, 27), np.uint8)
        put = lambda s, y, sz=0.7, c=(255, 255, 255), th=1, x=60: cv2.putText(img, s, (x, y), 0, sz, c, th, cv2.LINE_AA)
        put("Robust Dynamic-Scene AR on CPU-only Hardware", 70, 1.1, (255, 255, 255), 2)
        put("baseline NGD-SLAM vs our improved system, with depth-tested AR", 108, 0.65, (62, 159, 224))
        items = [("LIVE: both trackers run now", None),
                 ("1", "Carried box (Bonn placing_nonobstructing_box)"),
                 ("2", "Fast rotation + blur (TUM walking_rpy)"),
                 ("RECORDED evaluation runs (run_1, with pose error vs ground truth)", None),
                 ("3", "Carried box"), ("4", "Fast rotation"),
                 ("AR rendering", None),
                 ("5", "Naive overlay vs occlusion + lighting + shadow"),
                 ("6", "Phone camera live: monocular depth occlusion" + ("" if self.has_phone else "  (start with --phone URL)"))]
        y = 160
        for k, v in items:
            if v is None:
                put(k, y, 0.62, (150, 190, 210), 1); y += 34
            else:
                cv2.circle(img, (78, y - 7), 14, (62, 159, 224), -1)
                put(k, y, 0.6, (27, 42, 53), 2, x=71)
                put(v, y, 0.62, (235, 240, 242), 1, x=105); y += 36
        return [img]


# ----------------------------------------------------------------------------------------------- app
def status_bar(title, t, fps, paused):
    bar = np.full((BAR, 2 * PW, 3), (53, 42, 27), np.uint8)
    onoff = lambda k: "ON" if t[k] else "off"
    cv2.putText(bar, title, (10, 24), 0, 0.62, (255, 255, 255), 2, cv2.LINE_AA)
    s = (f"[O] occlusion {onoff('occ')}   [L] lighting {onoff('light')}   [S] shadow {onoff('shadow')}   "
         f"[J] jump absorber {onoff('absorb')}   {fps:4.1f} fps" + ("   PAUSED" if paused else ""))
    cv2.putText(bar, s, (10, 48), 0, 0.5, (220, 230, 235), 1, cv2.LINE_AA)
    cv2.putText(bar, "[M] menu  [1-2] live SLAM  [3-4] recorded runs  [5] AR rendering  [6] phone   "
                     "[SPACE] pause  [,][.] step  [R] restart  [Q] quit", (10, 70), 0, 0.45, (160, 190, 210), 1, cv2.LINE_AA)
    return bar


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--final", default="improved_v3_2")
    ap.add_argument("--phone", default=None, help="MJPEG URL, e.g. http://192.168.1.20:8080/video (IP Webcam app)")
    ap.add_argument("--camera", type=int, default=None, help="local webcam index instead of a phone")
    ap.add_argument("--hfov", type=float, default=66.0, help="live camera horizontal field of view (deg)")
    ap.add_argument("--pitch", type=float, default=10.0, help="live camera downward tilt (deg)")
    ap.add_argument("--start", type=int, default=0, help="0 = menu")
    a = ap.parse_args()

    bonn = ROOT / "baseline" / "configs" / "Bonn.yaml"
    pl, rpy = "rgbd_bonn_placing_nonobstructing_box", "rgbd_dataset_freiburg3_walking_rpy"
    src = a.phone if a.phone else a.camera
    makers = {
        0: lambda: Menu(src is not None),
        1: lambda: LiveSLAM("1  LIVE: carried box - both trackers running now (Bonn placing_nonobstructing_box)",
                            f"bonn/{pl}", bonn, 150, (470, 400)),
        2: lambda: LiveSLAM("2  LIVE: fast rotation - both trackers running now (TUM walking_rpy)",
                            f"tum/{rpy}", None, 0, (320, 384)),
        3: lambda: Replay("3  RECORDED: carried box, baseline vs ours (run_1 of the evaluation)", f"bonn/{pl}", pl,
                          bonn, a.final, 150, (470, 400), (150, 450)),
        4: lambda: Replay("4  RECORDED: fast rotation, baseline vs ours (run_1 of the evaluation)", f"tum/{rpy}", rpy,
                          None, a.final, 0, (320, 384), (0, 420)),
        5: lambda: Replay("5  AR rendering on our pose: naive vs occlusion + lighting + shadow", f"bonn/{pl}", pl, bonn,
                          a.final, 150, (470, 400), (150, 450), kind="render"),
    }
    if src is not None:
        makers[6] = lambda: Live(src, a.hfov, pitch=a.pitch)
    cache = {}

    def get(k):
        if k in (1, 2):                      # live trackers: always a fresh run, only one live scenario at a time
            for kk in (1, 2):
                if kk in cache:
                    cache.pop(kk).stop()
            cache[k] = makers[k]()
        elif k not in cache:
            print("loading scenario", k, "...")
            cache[k] = makers[k]()
        return cache[k]

    t = dict(occ=True, light=True, shadow=True, absorb=False)
    cur, paused, fps, last = a.start, False, 0.0, time.perf_counter()
    cv2.namedWindow(WIN, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(WIN, 2 * PW, PH + BAR)
    sc = get(cur)

    def on_mouse(ev, x, y, *_):
        if ev == cv2.EVENT_LBUTTONDOWN and isinstance(sc, Live) and y < PH:
            sc.place(x % PW, y)
    cv2.setMouseCallback(WIN, on_mouse)

    try:
        while True:
            tiles = sc.render(t)
            top = tiles[0] if len(tiles) == 1 else np.hstack([fit(x) for x in tiles])
            frame = np.vstack([top, status_bar(sc.title, t, fps, paused)])
            cv2.imshow(WIN, frame)
            now = time.perf_counter()
            fps = 0.8 * fps + 0.2 / max(now - last, 1e-3) if fps else 1 / max(now - last, 1e-3)
            last = now
            k = cv2.waitKeyEx(30 if (paused or isinstance(sc, (LiveSLAM, Menu))) else 1)
            if not paused:
                sc.step(1)
            if k == -1:
                if cv2.getWindowProperty(WIN, cv2.WND_PROP_VISIBLE) < 1:
                    break
                continue
            c = chr(k & 0xFF).lower() if k < 256 else ""
            if c in ("q", "\x1b"):
                break
            if c and c in "0123456m":
                n = 0 if c == "m" else int(c)
                if n in makers:
                    if isinstance(sc, LiveSLAM) and n not in (1, 2):
                        sc.stop(); cache.pop(cur, None)
                    cur, sc, paused = n, get(n), False
                    if isinstance(sc, Replay):
                        sc.i = sc.lo
            elif c == " ":
                paused = not paused
            elif c in (",", ".") or k in (KEY_LEFT, KEY_RIGHT):
                paused = True
                sc.step(-1 if (c == "," or k == KEY_LEFT) else 1)
            elif c == "o":
                t["occ"] = not t["occ"]
            elif c == "l":
                t["light"] = not t["light"]
            elif c == "s":
                t["shadow"] = not t["shadow"]
            elif c == "j":
                t["absorb"] = not t["absorb"]
            elif c == "r":
                if isinstance(sc, Replay):
                    sc.i = sc.lo
                elif isinstance(sc, LiveSLAM):
                    sc.restart()
            elif isinstance(sc, Live):
                if c == "c":
                    sc.ref = None
                elif c in ("+", "="):
                    sc.dist += 0.25; sc.place(*sc.px)
                elif c == "-":
                    sc.dist = max(0.5, sc.dist - 0.25); sc.place(*sc.px)
                elif c in ("[", "]"):
                    sc.pitch += 5 if c == "]" else -5; sc.place(*sc.px)
                elif c == "v":
                    sc.view_depth = not sc.view_depth
    finally:
        for v in cache.values():
            if isinstance(v, LiveSLAM):
                v.stop()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
