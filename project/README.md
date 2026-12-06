# Robust dynamic-scene AR on edge hardware, built on NGD-SLAM

Course project, Computer Vision (Fall 2026), FAST NUCES, Department of AI & Data Science.

We reproduce **NGD-SLAM** (Zhang, Bujanca, Luján, *"NGD-SLAM: Towards Real-Time Dynamic SLAM without
GPU"*, IROS 2025), a CPU-only dynamic RGB-D SLAM system. We analyse where it fails, fix the two
failure modes that matter most for AR, and add an AR layer on top that renders virtual objects with
depth-tested occlusion, lighting adaptation and jitter control.

**Baseline and improved code are kept separate.** The baseline is upstream NGD-SLAM plus instrumentation
only. The improved system is a separate build with our patches. Every result in `results/` says which
build produced it.

## Contents

| Folder | What is in it |
|---|---|
| `baseline/` | Baseline configuration (`configs/Bonn.yaml`) and the instrumentation patch applied to upstream NGD-SLAM (headless switch, mask dump); no algorithmic change |
| `improved/patches/` | Our changes to NGD-SLAM as patch scripts (one per step) and full diffs (`improved_v3_2_full.patch` = final system) |
| `improved/masking/` | Python reference implementation of the attached-object mask expansion (Improvement 2) |
| `improved/depth/` | Depth Anything V2-Small wrapper (OpenVINO, Intel GPU/CPU) with scale alignment |
| `improved/models/` | Depth Anything V2-Small ONNX weights (fp32, int8) |
| `ar_viewer/` | AR layer: anchoring, rasteriser, occlusion, lighting, contact shadow, pose filters, video renderer |
| `eval/` | Association, dataset verification, stress-test generator, run summaries, comparisons, AR registration metric, visualisations |
| `scripts/` | Environment setup (WSL), dataset download, SLAM batch runners |
| `data/` | Datasets (not committed; see `docs/dataset.md` to download) |
| `results/` | All measured results: per-run logs, trajectories, ATE/RPE, tables, figures |
| `docs/` | Dataset document; report and slides |

## System overview

```
RGB-D frame ─► NGD-SLAM (improved) ───────────────────────────► camera pose per frame
               ├─ YOLO-fastest person mask (asynchronous thread)
               ├─ + attached-object mask expansion        [Improvement 2]
               ├─ LK optical-flow tracking / ORB keyframes
               └─ + tracking-loss recovery & memory fixes [Improvement 1]
                                                               │
RGB + depth ─────────────────────────────────────────► AR layer (ar_viewer/)
                                                         anchor on a real plane, jump absorber,
                                                         z-buffer render, depth-tested occlusion,
                                                         lighting estimate, contact shadow
```

### Improvement 1: surviving tracking loss (`improved/patches/tracking_loss_fix.py`, `lost_recovery_v2.py`)

The baseline aborts when optical-flow tracking is lost: an empty point list reaches OpenCV's
`calcOpticalFlowPyrLK`, and the failure flag of `TrackWithOpticalFlow()` is ignored.

- **F1–F4:** empty-input guard and bounds checks (four out-of-image reads).
- **F5:** force ORB tracking on optical-flow failure.
- **F6:** while lost, try local recovery against the reference keyframe before global relocalisation (≥ 30 inliers).
- **F7:** hold the last pose while lost instead of extrapolating.
- **F8–F9:** two more memory-safety bugs in NGD's mask propagation (v3.1).
- **F10:** crash reporter that prints a backtrace (`rgbd_tum.cc`); it located the last abort.
- **F11:** NaN guard in ORB-SLAM3's `Sim3Solver::ComputeSim3` (divide by a zero rotation vector; v3.2, `sim3_nan_fix_v3_2.py`). The final system is tag `improved-v3.2`.

### Improvement 2: class-agnostic attached-object masking (`improved/patches/attached_objects_v3.py`)

NGD-SLAM only masks the COCO class "person". In `placing_nonobstructing_box`, a person carries a
large textured box in front of the camera, so the tracker follows the box and the pose jumps 10–40 cm
per frame. We split the depth image into surfaces at depth discontinuities and add every surface that
touches a detected person and is object-sized (400 px to 25 % of the image, at most 0.30 m behind
the person) to the mask. This works for any class, and it runs in the asynchronous detector thread.

### AR layer (`ar_viewer/`)

- **Anchoring:** the virtual object is placed on a RANSAC plane fitted to the depth around a chosen pixel.
- **Occlusion:** per-pixel z-test against the (hole-filled) sensor depth.
- **Lighting:** a global estimate (background luminance gain plus grey-world colour cast).
- **Contact shadow:** a soft blob shadow under the object.
- **Jump absorber:** hides physically impossible pose jumps and eases out the correction. It is on by default. One-Euro smoothing is available but off by default, because it only added lag in our measurements.

## Results

<!-- RESULTS-START: filled from results/comparison_*.md and results/ar/ar_registration.md -->
13 sequences x 5 runs per system (TUM fr3 walking x4, Bonn RGB-D Dynamic x9). ATE RMSE in cm, mean ± std over completed runs.
Every run is listed in `results/comparison_baseline_vs_improved_v2_vs_improved_v3_2.md`.

| | Baseline NGD-SLAM | v2 (recovery) | **Final (v3.2)** |
|---|---|---|---|
| Crashed runs (of 65) | 6 | 0 | **2** |
| Catastrophic runs (ATE > 10 cm) | 3 | 1 | **0** |
| fr3/walking_rpy (fast rotation) | 3.34 (4 of 5 runs crashed) | 4.83 ± 1.58 | **3.79 ± 0.63** (5 of 5 complete) |
| bonn/placing_nonobstructing_box (carried box) | 16.98 ± 11.81 | 7.78 ± 10.20 | **2.09 ± 0.22** |
| Other 11 sequences | — | — | mean ATE within −0.75 / +0.16 cm of baseline |

- Reproduction: on the 10 sequences reported in the NGD-SLAM paper, our baseline mean ATE is within 0.5 cm of the published value on 9.
- Stress test (baseline, `walking_xyz`): motion blur +48 % ATE, noise +13 %, the other perturbations within run-to-run spread.
- The 2 remaining crashes share one backtrace (`Tracking::NeedNewKeyFrame` → `KeyFrame::TrackedMapPoints` → `MapPoint::Observations`, a freed map point); the root cause is not confirmed (report §8.1).
- AR registration (TUM, pixels): 1.1–7.5 px on the normal sequences; on `walking_rpy` the jump absorber lowers jitter from 35.4 to 22.3 px. One-Euro smoothing only added lag and is off by default.

Full analysis: `docs/report/report.pdf`.
<!-- RESULTS-END -->

## Setup

Tested on Windows 11 + WSL2 Ubuntu 22.04, Intel i5-1235U, 16 GB RAM, no NVIDIA GPU.

```powershell
# 1. WSL + Ubuntu 22.04 (admin PowerShell), then reboot
wsl --install -d Ubuntu-22.04
# 2. Build Pangolin v0.8, baseline NGD-SLAM (~/ngd/NGD-SLAM) and evo inside Ubuntu
wsl -d Ubuntu-22.04 -u root -- bash scripts/setup_ubuntu.sh
# 3. Freeze the baseline and create the separate improved copy (~/ngd/NGD-SLAM-improved)
wsl -d Ubuntu-22.04 -u cv -- bash scripts/setup_improved_repo.sh
# 4. Apply our changes to the improved copy and build it (make -j2; -j4 runs out of memory with 7 GB WSL RAM)
wsl -d Ubuntu-22.04 -u cv -- bash -c "cd ~/ngd/NGD-SLAM-improved && git apply /mnt/c/.../project/improved/patches/improved_v3_2_full.patch && cd build && cmake .. -DCMAKE_BUILD_TYPE=Release && make -j2"
# 5. Windows Python environment
py -3.12 -m venv .venv-win; .venv-win\Scripts\pip install -r requirements-win.txt
# 6. Data
wsl -d Ubuntu-22.04 -u cv -- bash scripts/download_datasets.sh all
.venv-win\Scripts\python eval\verify_datasets.py
```

Run WSL scripts from PowerShell, not Git Bash. Git Bash rewrites `/mnt/c/...` paths.

## Running

```powershell
# One sequence (baseline build by default; NGD=<repo> selects the build)
wsl -d Ubuntu-22.04 -u cv -- bash scripts/run_ngd.sh bonn/rgbd_bonn_balloon my_run "<project>/baseline/configs/Bonn.yaml"
# All 13 sequences x 5 repeats (resumable)
wsl -d Ubuntu-22.04 -u cv -- bash scripts/run_all_baseline.sh 5 baseline
wsl -d Ubuntu-22.04 -u cv -- env NGD=/home/cv/ngd/NGD-SLAM-improved bash scripts/run_all_baseline.sh 5 improved_v3_2
# Ablations (run-time switches of the improved build, default 1): NGD_LOST_LOCAL, NGD_LOST_HOLD, NGD_EXPAND
wsl -d Ubuntu-22.04 -u cv -- bash scripts/run_lost_ablation.sh 5 walking_rpy
# Tables
.venv-win\Scripts\python eval\summarize_runs.py improved_v3_2
.venv-win\Scripts\python eval\compare_systems.py baseline improved_v2 improved_v3_2
.venv-win\Scripts\python eval\ar_registration.py baseline improved_v3_2 improved_v3_2+absorb
# AR video (side by side: naive overlay vs full pipeline)
.venv-win\Scripts\python ar_viewer\run_ar.py --seq data\bonn\rgbd_bonn_placing_nonobstructing_box --traj results\improved_v3_2\main\rgbd_bonn_placing_nonobstructing_box\run_1\CameraTrajectory.txt --yaml baseline\configs\Bonn.yaml --anchor-frame 150 --anchor-px 470 400 --compare --out results\ar\placing_box.mp4
# Interactive demo app: menu, LIVE runs of both trackers (keys 1-2), recorded runs (3-4), AR effects (5), phone camera (6)
# (needs both builds patched with improved/patches/pose_stream_demo.py, which only prints poses; see docs/demo_script.md)
.venv-win\Scripts\python ar_viewer\demo_app.py [--phone http://<phone-ip>:8080/video | --camera 0]
# Demo videos: baseline vs final side by side (run_1 of each system, raw SLAM poses) -> results\demo\
.venv-win\Scripts\python eval\make_demo.py improved_v3_2
# Report PDF and slides (every number is read from results\)
.venv-win\Scripts\python docs\report\build_report.py improved_v3_2
.venv-win\Scripts\python docs\slides\build_slides.py improved_v3_2
```

### Expected outputs

- `results/<system>/main/<sequence>/run_<k>/`: `CameraTrajectory.txt`, `ate.txt`, `rpe.txt`, `run.log` (ends with `exit_status`). A crashed run has only `run.log`.
- `results/comparison_baseline_vs_improved_v2_vs_improved_v3_2.md`: every run of every sequence, with crashes and catastrophic runs (ATE > 10 cm) marked.
- `results/ar/ar_registration.md`: AR registration error and jitter in pixels.
- Failure-case comparisons in `results/demo/`:
  - `placing_box_baseline_vs_final.mp4`: the baseline pose is dragged by the carried box and the virtual object slides away; the final system keeps it in place.
  - `walking_rpy_baseline_vs_final.mp4`: the baseline aborts at frame 161 (OpenCV assertion); the final system keeps tracking.
  - `ar_occlusion_placing.mp4`: naive overlay vs occlusion, lighting and shadow.

## Third-party code, models and data

| Component | Use | Licence |
|---|---|---|
| [NGD-SLAM](https://github.com/yuhaozhang7/NGD-SLAM) (Zhang et al., IROS 2025) | base system, modified by our patches | GPL-3.0 |
| [ORB-SLAM3](https://github.com/UZ-SLAMLab/ORB_SLAM3) (Campos et al., T-RO 2021) | contained in NGD-SLAM | GPL-3.0 |
| [Yolo-Fastest](https://github.com/dog-qiuqiu/Yolo-Fastest) (yolo-fastest-xl) | person detector shipped with NGD-SLAM | see repository |
| [Depth Anything V2](https://github.com/DepthAnything/Depth-Anything-V2) Small (Yang et al., NeurIPS 2024) | monocular depth (ONNX weights) | Apache-2.0 (Small model) |
| [Pangolin](https://github.com/stevenlovegrove/Pangolin) v0.8 | NGD-SLAM viewer dependency | MIT |
| [evo](https://github.com/MichaelGrupp/evo) | ATE / RPE | GPL-3.0 |
| OpenCV, NumPy, SciPy, OpenVINO | libraries | Apache-2.0 / BSD |
| One-Euro filter (Casiez et al., CHI 2012) | optional pose smoothing (own implementation) | — |
| TUM RGB-D (Sturm et al., IROS 2012), Bonn RGB-D Dynamic (Palazzolo et al., IROS 2019) | evaluation data | see `docs/dataset.md` |

Because our improved system modifies GPL-3.0 code, the patches in `improved/patches/` are distributed under GPL-3.0.
