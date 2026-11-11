# Dataset document

Project: dynamic-scene AR on edge devices, built on NGD-SLAM (Zhang, Bujanca, Luján, IROS 2025).
This document describes every sequence used for evaluation, where it comes from, how it was checked,
the stress-test subset we generated, and known issues of the data.

## 1. Summary

| | Sequences | RGB-D pairs | Duration | Size |
|---|---|---|---|---|
| TUM RGB-D, fr3 "walking" (dynamic) | 4 | 3,431 | 2.0 min | 2.2 GB |
| Bonn RGB-D Dynamic | 9 | 6,305 | 3.5 min | 3.4 GB |
| **Total (real data)** | **13** | **9,736** | **5.5 min** | **5.6 GB** |
| Stress-test subset (generated) | 8 variants of fr3/walking_xyz | 8 × 827 | — | RGB only, depth/GT shared |

All data is used for evaluation only. No model in the pipeline is trained on it (YOLO-fastest-xl and
Depth Anything V2-Small are used with their published weights).

## 2. Sources and citation

| Dataset | Reference | Where |
|---|---|---|
| TUM RGB-D | J. Sturm, N. Engelhard, F. Endres, W. Burgard, D. Cremers, "A Benchmark for the Evaluation of RGB-D SLAM Systems", IROS 2012 | https://cvg.cit.tum.de/data/datasets/rgbd-dataset |
| Bonn RGB-D Dynamic | E. Palazzolo, J. Behley, P. Lottes, P. Giguère, C. Stachniss, "ReFusion: 3D Reconstruction in Dynamic Environments for RGB-D Cameras Exploiting Residuals", IROS 2019 | https://www.ipb.uni-bonn.de/data/rgbd-dynamic-dataset/ |

Both datasets are used unmodified under the terms published on the pages above (academic use, with
citation). The stress-test images are derived from TUM and are not redistributed; they are regenerated
deterministically by `eval/generate_stress.py`.

**Why these sequences.** They are the standard benchmarks for dynamic RGB-D SLAM and the ones the
NGD-SLAM paper reports (Tables I–II), so the baseline can be compared with the published numbers.
We added three Bonn sequences the paper does not report (`balloon`, `balloon2`,
`placing_nonobstructing_box`) because they contain moving objects that are **not people**, which is
exactly the failure mode we expected from a person-only detector.

## 3. Format

- RGB: 640×480, 8-bit colour PNG, 30 Hz. Depth: 640×480, 16-bit PNG, value / 5000 = metres, 0 = no reading.
- Ground truth: `timestamp tx ty tz qx qy qz qw` (motion capture; TUM at 100 Hz, Bonn at the camera rate).
- RGB and depth are recorded with separate timestamps; we pair them with `eval/associate.py`
  (nearest timestamp, max. difference 20 ms, one-to-one), written to `associations.txt` per sequence.
- Camera intrinsics:

| | fx | fy | cx | cy | distortion | file |
|---|---|---|---|---|---|---|
| TUM fr3 | 535.4 | 539.2 | 320.1 | 247.6 | none (pre-rectified) | NGD-SLAM `Examples/RGB-D/TUM3.yaml` |
| Bonn | 542.82 | 542.58 | 315.59 | 237.76 | k1 0.0399, k2 −0.0993, p1 −0.0007, p2 −0.0001 | `baseline/configs/Bonn.yaml` (official calibration) |

### Preprocessing steps

1. **Download and extract** the published archives (`scripts/download_datasets.sh`); no image is modified.
2. **Association:** pair every RGB image with the closest depth image (≤ 20 ms apart, one-to-one;
   `eval/associate.py`). Index entries whose image is missing from the archive are skipped (§6).
3. **Integrity check** of every image and of the ground truth (`eval/verify_datasets.py`, §5).
4. **Depth conversion at run time:** 16-bit value / 5000 → metres; 0 = invalid. For the mask expansion
   and AR occlusion, isolated invalid pixels are filled with a 5×5 median (the stored data is unchanged).
5. **Monocular depth (Depth Anything V2):** RGB resized to 364×490 (multiple of 14), ImageNet
   normalisation; the relative inverse depth is aligned to metric depth with an affine fit
   (1/depth = a·pred + b) on 200 sparse points with sensor depth.
6. **Stress variants:** generated from the original RGB images (§7); depth and ground truth are shared.

No training, so no train/validation split, class balancing or label preprocessing is involved.

## 4. Inventory

Produced by `eval/verify_datasets.py` → `data/dataset_inventory.csv`.

| Dataset | Sequence | Pairs | GT poses | Duration (s) | What moves | Listed but missing* |
|---|---|---|---|---|---|---|
| TUM | walking_static | 717 | 2,483 | 24.9 | 2 people walking; camera almost still | 0 |
| TUM | walking_xyz | 827 | 2,884 | 28.9 | 2 people; camera translates along x/y/z | 0 |
| TUM | walking_halfsphere | 1,021 | 3,582 | 35.9 | 2 people; camera moves on a half sphere | 0 |
| TUM | walking_rpy | 866 | 3,062 | 30.7 | 2 people; camera **rotates fast** (roll/pitch/yaw) | 0 |
| Bonn | balloon | 438 | 441 | 14.7 | person throws a **balloon** | 2 |
| Bonn | balloon2 | 469 | 471 | 15.7 | person throws a **balloon** | 2 |
| Bonn | crowd | 927 | 933 | 31.1 | 3 people walking | 6 |
| Bonn | crowd2 | 895 | 900 | 30.0 | 3 people walking | 5 |
| Bonn | moving_nonobstructing_box | 778 | 781 | 26.0 | person pushes a **box** along the floor | 4 |
| Bonn | moving_nonobstructing_box2 | 931 | 937 | 31.4 | person pushes a **box** along the floor | 4 |
| Bonn | person_tracking | 580 | 583 | 19.4 | camera follows a walking person | 2 |
| Bonn | person_tracking2 | 567 | 570 | 19.0 | camera follows a walking person | 3 |
| Bonn | placing_nonobstructing_box | 720 | 723 | 24.1 | person **carries a large box** past the camera and puts it down | 3 |

\* Entries in `rgb.txt`/`depth.txt` whose image is not in the published archive (see §6).

## 5. Integrity check

`eval/verify_datasets.py` checks for every sequence that every listed image exists and decodes, that
ground truth is present, and that every associated pair points to real files. Result: **13/13
sequences OK, 9,736 RGB-D pairs, 0 unreadable images.**

## 6. Known issues of the data (and how we handle them)

1. **Bonn index files list a few images that the archives do not contain** (2–6 per sequence, column
   "Listed but missing"). They are skipped when building `associations.txt`; this removes < 1 % of frames.
2. **Bonn ground truth has glitches.** Consecutive ground-truth poses jump by up to 64 cm / 44° in one
   frame (e.g. `person_tracking2`; `crowd` up to 16 cm / 29°), which no hand-held camera can do.
   ATE after trajectory alignment is barely affected, but per-frame metrics are. We therefore compute
   the **AR registration metric (pixel error, jitter) on TUM only** (TUM ground truth never exceeds
   3.5 cm / 4.8° per frame and refers to the colour camera's optical centre).
3. **TUM ground truth starts a few frames after the images**; frames without ground truth are excluded
   from per-frame metrics (not counted as failures).
4. **Sensor depth has holes and noise at object boundaries** (dark speckle in every Bonn depth image,
   missing depth on glass/black surfaces). Our mask expansion fills isolated holes with a 5×5 median
   before using depth; AR occlusion uses the same filled depth.

## 7. Stress-test subset (generated)

Real dynamic datasets are recorded in good light with a good camera. A phone streaming over Wi-Fi in an
ordinary room is not. We therefore generate **controlled perturbations of real sequences**, keeping the
original depth and ground truth so the effect on accuracy is *measured*, not just observed.

Generator: `eval/generate_stress.py`. Only the RGB images are changed; depth and ground truth are
referenced from the source sequence. Every perturbation is deterministic (per-frame random seed derived
from SHA-256 of seed, variant name and frame index), so rerunning gives bit-identical images.

| Perturbation | What it simulates | Level 1 | Level 2 (core set) | Level 3 |
|---|---|---|---|---|
| dark | under-exposure | gain 0.6 | gain 0.35 | gain 0.2 |
| bright | over-exposure / clipping | gain 1.5 | 2.0 | 3.0 |
| lowlight | low light: Poisson shot noise + read noise, then auto-gain | 0.3 / σ2 | 0.15 / σ3 | 0.07 / σ4 |
| flicker | flickering light / exposure hunting | ±20 % @ 0.5 Hz | ±40 % @ 1 Hz | ±60 % @ 2 Hz |
| lightswitch | lights dimmed halfway through (3-frame ramp) | to 60 % | to 35 % | to 15 % |
| noise | Gaussian sensor noise | σ 8 | σ 16 | σ 30 |
| blur | camera-shake motion blur, random direction per frame | 7 px | 15 px | 25 px |
| lowres | low-resolution sensor (down- then up-sampled) | ÷2 | ÷4 | ÷8 |
| jpeg | heavy compression (Wi-Fi streaming) | q 30 | q 12 | q 5 |
| framedrop | dropped frames / low frame rate | every 2nd | every 3rd | every 5th |

The **core set** (level 2 of dark, lowlight, lightswitch, noise, blur, lowres, jpeg, framedrop) has been
generated for `fr3/walking_xyz` (`data/stress/`, contact sheet `..._preview.png`).

Baseline NGD-SLAM on the core set (single run each; clean sequence 1.59 cm):

| Variant | ATE (cm) | Change vs clean |
|---|---|---|
| blur_2 | 2.35 | **+48 %** |
| noise_2 | 1.79 | +13 % |
| lowlight_2 | 1.70 | +7 % |
| lowres_2 | 1.68 | +6 % |
| jpeg_2 | 1.51 | −5 % |
| lightswitch_2 | 1.50 | −5 % |
| framedrop_2 | 1.48 (276 frames) | −6 % |
| dark_2 | crashed (segmentation fault, exit 139) | — |

Changes within about ±7 % are at the level of run-to-run variation (walking_xyz: 1.53 ± 0.03 cm over 5
runs) and should not be read as effects. The dark_2 crash was one of the baseline's random segmentation
faults (see the report, failure analysis); it is not specific to darkness.

## 8. Naturally hard cases (used in the failure analysis)

| Sequence | Why it is hard | Baseline behaviour |
|---|---|---|
| fr3/walking_rpy | fast camera rotation → motion blur → tracking loss at frame ≈160 | crashed in 4/5 runs |
| bonn/placing_nonobstructing_box | large, textured box carried in front of the camera; only the person is detected | 3/5 runs catastrophic (18–33 cm) |
| bonn/balloon, balloon2 | thrown balloon is not a COCO "person"; never masked | ATE fine (balloon is small), masks miss it |
| bonn/moving_nonobstructing_box(2) | box pushed along the floor, not masked | ATE 2.6–3.2 cm |

## 9. Tuning vs. evaluation data (disclosure)

There is no separate training set. Parameters of our improvements were chosen as follows:

- Tracking-loss recovery thresholds (≥ 30 inliers for local recovery) and the AR jump-absorber limit
  (8 cm / 8° per frame) were set from first principles and from the TUM ground-truth motion statistics,
  not tuned for score.
- The attached-object mask expansion was **developed while looking at `placing_nonobstructing_box`**
  (frames 230–350) and then checked, unchanged, for over-masking on five other sequences (crowd,
  person_tracking, moving_nonobstructing_box, balloon, walking_xyz). Its result on
  `placing_nonobstructing_box` is therefore partly a tuning-set result; the other 12 sequences act as
  held-out checks that it does not harm normal scenes.

## 10. Ethical and legal considerations

- **People in the data.** All sequences show people (that is the point of dynamic SLAM). They were
  recorded and published by the dataset authors for research use. We use them only to evaluate camera
  tracking; we do not identify, track identities of, or derive any personal attributes from anyone.
- **Redistribution.** We do not redistribute the images. The submission links to the official
  download pages, and the stress-test images are regenerated locally by script.
- **Attribution.** Both datasets are cited as their authors request (§2), and all third-party code
  and model weights are listed with their licences in the README.
- **Own recordings.** Demo recordings on the S23 will only show group members who agree to appear;
  they are used for the live demo and are not published.
- **Use of the system.** The system estimates camera motion and masks moving objects. It does not
  recognise individuals. Masks are kept in memory and written to disk only when the debug option
  (`NGD_DUMP_MASKS`) is set.

## 11. Custom recordings

Planned: short Galaxy S23 recordings (RGB only, no ground truth) for the live demo and for qualitative
monocular-depth occlusion tests. Not yet recorded; this section will be updated.

## 12. Reproducing the data

```bash
# WSL / Linux, from the project folder
bash scripts/download_datasets.sh all            # parallel resumable download (scripts/pdownload.py)
# Windows venv
.venv-win\Scripts\python eval\verify_datasets.py  # integrity check -> data/dataset_inventory.csv
.venv-win\Scripts\python eval\generate_stress.py data\tum\rgbd_dataset_freiburg3_walking_xyz --variants core --preview
```
