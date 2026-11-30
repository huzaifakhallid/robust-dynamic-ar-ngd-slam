| Sequence | Paper | baseline: crashes / ATE>10cm / mean±std (median) cm | improved_v2: crashes / ATE>10cm / mean±std (median) cm | improved_v3_2: crashes / ATE>10cm / mean±std (median) cm |
|---|---|---|---|---|
| bonn/balloon | n/r | 0 / 0 / 2.93 ± 0.11 (2.88) | 0 / 0 / 2.86 ± 0.19 (2.83) | 0 / 0 / 2.89 ± 0.17 (2.85) |
| bonn/balloon2 | n/r | 0 / 0 / 2.51 ± 0.10 (2.50) | 0 / 0 / 2.54 ± 0.11 (2.53) | 0 / 0 / 2.57 ± 0.04 (2.59) |
| bonn/crowd | 2.4 | 1 / 0 / 2.84 ± 0.32 (2.92) | 0 / 0 / 2.06 ± 0.12 (2.08) | 0 / 0 / 2.08 ± 0.19 (2.08) |
| bonn/crowd2 | 2.5 | 0 / 0 / 2.22 ± 0.13 (2.25) | 0 / 0 / 2.18 ± 0.14 (2.27) | 0 / 0 / 2.18 ± 0.14 (2.25) |
| bonn/moving_nonobstructing_box | 1.6 | 0 / 0 / 2.62 ± 0.74 (2.17) | 0 / 0 / 2.46 ± 0.67 (2.13) | 1 / 0 / 2.19 ± 0.30 (2.05) |
| bonn/moving_nonobstructing_box2 | 3.6 | 1 / 0 / 3.21 ± 0.17 (3.24) | 0 / 0 / 3.08 ± 0.07 (3.08) | 0 / 0 / 3.02 ± 0.16 (3.07) |
| bonn/person_tracking | 4.6 | 0 / 0 / 4.82 ± 0.32 (4.80) | 0 / 0 / 4.70 ± 0.18 (4.65) | 0 / 0 / 4.61 ± 0.30 (4.55) |
| bonn/person_tracking2 | 6.2 | 0 / 0 / 6.49 ± 1.36 (7.24) | 0 / 0 / 6.59 ± 1.35 (7.16) | 0 / 0 / 5.95 ± 0.88 (5.92) |
| bonn/placing_nonobstructing_box | n/r | 0 / 3 / 16.98 ± 11.81 (18.04) | 0 / 1 / 7.78 ± 10.20 (2.71) | 0 / 0 / 2.09 ± 0.22 (2.12) |
| fr3/walking_halfsphere | 2.4 | 0 / 0 / 2.43 ± 0.09 (2.48) | 0 / 0 / 2.55 ± 0.14 (2.50) | 1 / 0 / 2.59 ± 0.07 (2.60) |
| fr3/walking_rpy | 3.4 | 4 / 0 / 3.34 ± 0.00 (3.34) | 0 / 0 / 4.83 ± 1.58 (3.59) | 0 / 0 / 3.79 ± 0.63 (3.58) |
| fr3/walking_static | 0.7 | 0 / 0 / 0.75 ± 0.03 (0.76) | 0 / 0 / 0.71 ± 0.04 (0.69) | 0 / 0 / 0.72 ± 0.03 (0.73) |
| fr3/walking_xyz | 1.5 | 0 / 0 / 1.53 ± 0.03 (1.54) | 0 / 0 / 1.54 ± 0.07 (1.56) | 0 / 0 / 1.56 ± 0.04 (1.57) |
| **Total** | | **6 crashes, 3 catastrophic / 65 runs** | **0 crashes, 1 catastrophic / 65 runs** | **2 crashes, 0 catastrophic / 65 runs** |

Per-run ATE (cm), ✗ = crash:

- bonn/balloon — baseline: 2.9 / 2.8 / 2.9 / 3.1 / 3.0
- bonn/balloon — improved_v2: 2.8 / 2.9 / 2.7 / 3.2 / 2.6
- bonn/balloon — improved_v3_2: 2.8 / 2.8 / 2.9 / 3.2 / 2.7
- bonn/balloon2 — baseline: 2.5 / 2.7 / 2.4 / 2.5 / 2.5
- bonn/balloon2 — improved_v2: 2.7 / 2.5 / 2.5 / 2.6 / 2.4
- bonn/balloon2 — improved_v3_2: 2.6 / 2.5 / 2.5 / 2.6 / 2.6
- bonn/crowd — baseline: 2.8 / 3.0 / 3.2 / 2.3 / ✗
- bonn/crowd — improved_v2: 2.1 / 2.1 / 2.1 / 1.8 / 2.2
- bonn/crowd — improved_v3_2: 1.9 / 1.9 / 2.1 / 2.1 / 2.4
- bonn/crowd2 — baseline: 2.4 / 2.0 / 2.3 / 2.2 / 2.1
- bonn/crowd2 — improved_v2: 2.3 / 2.0 / 2.3 / 2.3 / 2.0
- bonn/crowd2 — improved_v3_2: 2.4 / 2.0 / 2.3 / 2.0 / 2.2
- bonn/moving_nonobstructing_box — baseline: 2.2 / 2.1 / 2.6 / 2.1 / 4.1
- bonn/moving_nonobstructing_box — improved_v2: 2.3 / 2.0 / 2.1 / 2.1 / 3.8
- bonn/moving_nonobstructing_box — improved_v3_2: 2.7 / 2.1 / 2.0 / 1.9 / ✗
- bonn/moving_nonobstructing_box2 — baseline: 2.9 / 3.4 / 3.2 / 3.2 / ✗
- bonn/moving_nonobstructing_box2 — improved_v2: 3.1 / 3.2 / 3.0 / 3.0 / 3.1
- bonn/moving_nonobstructing_box2 — improved_v3_2: 3.1 / 3.2 / 2.7 / 3.1 / 2.9
- bonn/person_tracking — baseline: 4.7 / 5.2 / 5.1 / 4.8 / 4.3
- bonn/person_tracking — improved_v2: 4.5 / 4.6 / 5.0 / 4.7 / 4.6
- bonn/person_tracking — improved_v3_2: 4.6 / 4.9 / 4.5 / 4.1 / 5.0
- bonn/person_tracking2 — baseline: 4.1 / 7.7 / 7.2 / 7.5 / 5.9
- bonn/person_tracking2 — improved_v2: 7.2 / 7.8 / 7.7 / 4.1 / 6.2
- bonn/person_tracking2 — improved_v3_2: 5.0 / 6.3 / 5.1 / 7.4 / 5.9
- bonn/placing_nonobstructing_box — baseline: 32.8 / 18.0 / 26.6 / 2.3 / 5.3
- bonn/placing_nonobstructing_box — improved_v2: 3.7 / 2.7 / 1.7 / 28.1 / 2.6
- bonn/placing_nonobstructing_box — improved_v3_2: 1.7 / 2.1 / 2.3 / 2.3 / 2.1
- fr3/walking_halfsphere — baseline: 2.5 / 2.4 / 2.3 / 2.5 / 2.5
- fr3/walking_halfsphere — improved_v2: 2.4 / 2.5 / 2.5 / 2.8 / 2.5
- fr3/walking_halfsphere — improved_v3_2: 2.6 / 2.7 / 2.5 / 2.6 / ✗
- fr3/walking_rpy — baseline: 3.3 / ✗ / ✗ / ✗ / ✗
- fr3/walking_rpy — improved_v2: 3.5 / 6.7 / 6.8 / 3.6 / 3.5
- fr3/walking_rpy — improved_v3_2: 3.1 / 3.6 / 3.9 / 3.5 / 4.9
- fr3/walking_static — baseline: 0.7 / 0.8 / 0.8 / 0.7 / 0.8
- fr3/walking_static — improved_v2: 0.8 / 0.7 / 0.7 / 0.7 / 0.7
- fr3/walking_static — improved_v3_2: 0.7 / 0.7 / 0.7 / 0.7 / 0.8
- fr3/walking_xyz — baseline: 1.5 / 1.5 / 1.6 / 1.5 / 1.6
- fr3/walking_xyz — improved_v2: 1.6 / 1.5 / 1.6 / 1.4 / 1.6
- fr3/walking_xyz — improved_v3_2: 1.5 / 1.6 / 1.6 / 1.6 / 1.5