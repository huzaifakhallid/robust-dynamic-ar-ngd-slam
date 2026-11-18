| Sequence | Paper | baseline: crashes / ATE>10cm / mean±std (median) cm | improved_v2: crashes / ATE>10cm / mean±std (median) cm |
|---|---|---|---|
| bonn/balloon | n/r | 0 / 0 / 2.93 ± 0.11 (2.88) | 0 / 0 / 2.86 ± 0.19 (2.83) |
| bonn/balloon2 | n/r | 0 / 0 / 2.51 ± 0.10 (2.50) | 0 / 0 / 2.54 ± 0.11 (2.53) |
| bonn/crowd | 2.4 | 1 / 0 / 2.84 ± 0.32 (2.92) | 0 / 0 / 2.06 ± 0.12 (2.08) |
| bonn/crowd2 | 2.5 | 0 / 0 / 2.22 ± 0.13 (2.25) | 0 / 0 / 2.18 ± 0.14 (2.27) |
| bonn/moving_nonobstructing_box | 1.6 | 0 / 0 / 2.62 ± 0.74 (2.17) | 0 / 0 / 2.46 ± 0.67 (2.13) |
| bonn/moving_nonobstructing_box2 | 3.6 | 1 / 0 / 3.21 ± 0.17 (3.24) | 0 / 0 / 3.08 ± 0.07 (3.08) |
| bonn/person_tracking | 4.6 | 0 / 0 / 4.82 ± 0.32 (4.80) | 0 / 0 / 4.70 ± 0.18 (4.65) |
| bonn/person_tracking2 | 6.2 | 0 / 0 / 6.49 ± 1.36 (7.24) | 0 / 0 / 6.59 ± 1.35 (7.16) |
| bonn/placing_nonobstructing_box | n/r | 0 / 3 / 16.98 ± 11.81 (18.04) | 0 / 1 / 7.78 ± 10.20 (2.71) |
| fr3/walking_halfsphere | 2.4 | 0 / 0 / 2.43 ± 0.09 (2.48) | 0 / 0 / 2.55 ± 0.14 (2.50) |
| fr3/walking_rpy | 3.4 | 4 / 0 / 3.34 ± 0.00 (3.34) | 0 / 0 / 4.83 ± 1.58 (3.59) |
| fr3/walking_static | 0.7 | 0 / 0 / 0.75 ± 0.03 (0.76) | 0 / 0 / 0.71 ± 0.04 (0.69) |
| fr3/walking_xyz | 1.5 | 0 / 0 / 1.53 ± 0.03 (1.54) | 0 / 0 / 1.54 ± 0.07 (1.56) |
| **Total** | | **6 crashes, 3 catastrophic / 65 runs** | **0 crashes, 1 catastrophic / 65 runs** |

Per-run ATE (cm), ✗ = crash:

- bonn/balloon — baseline: 2.9 / 2.8 / 2.9 / 3.1 / 3.0
- bonn/balloon — improved_v2: 2.8 / 2.9 / 2.7 / 3.2 / 2.6
- bonn/balloon2 — baseline: 2.5 / 2.7 / 2.4 / 2.5 / 2.5
- bonn/balloon2 — improved_v2: 2.7 / 2.5 / 2.5 / 2.6 / 2.4
- bonn/crowd — baseline: 2.8 / 3.0 / 3.2 / 2.3 / ✗
- bonn/crowd — improved_v2: 2.1 / 2.1 / 2.1 / 1.8 / 2.2
- bonn/crowd2 — baseline: 2.4 / 2.0 / 2.3 / 2.2 / 2.1
- bonn/crowd2 — improved_v2: 2.3 / 2.0 / 2.3 / 2.3 / 2.0
- bonn/moving_nonobstructing_box — baseline: 2.2 / 2.1 / 2.6 / 2.1 / 4.1
- bonn/moving_nonobstructing_box — improved_v2: 2.3 / 2.0 / 2.1 / 2.1 / 3.8
- bonn/moving_nonobstructing_box2 — baseline: 2.9 / 3.4 / 3.2 / 3.2 / ✗
- bonn/moving_nonobstructing_box2 — improved_v2: 3.1 / 3.2 / 3.0 / 3.0 / 3.1
- bonn/person_tracking — baseline: 4.7 / 5.2 / 5.1 / 4.8 / 4.3
- bonn/person_tracking — improved_v2: 4.5 / 4.6 / 5.0 / 4.7 / 4.6
- bonn/person_tracking2 — baseline: 4.1 / 7.7 / 7.2 / 7.5 / 5.9
- bonn/person_tracking2 — improved_v2: 7.2 / 7.8 / 7.7 / 4.1 / 6.2
- bonn/placing_nonobstructing_box — baseline: 32.8 / 18.0 / 26.6 / 2.3 / 5.3
- bonn/placing_nonobstructing_box — improved_v2: 3.7 / 2.7 / 1.7 / 28.1 / 2.6
- fr3/walking_halfsphere — baseline: 2.5 / 2.4 / 2.3 / 2.5 / 2.5
- fr3/walking_halfsphere — improved_v2: 2.4 / 2.5 / 2.5 / 2.8 / 2.5
- fr3/walking_rpy — baseline: 3.3 / ✗ / ✗ / ✗ / ✗
- fr3/walking_rpy — improved_v2: 3.5 / 6.7 / 6.8 / 3.6 / 3.5
- fr3/walking_static — baseline: 0.7 / 0.8 / 0.8 / 0.7 / 0.8
- fr3/walking_static — improved_v2: 0.8 / 0.7 / 0.7 / 0.7 / 0.7
- fr3/walking_xyz — baseline: 1.5 / 1.5 / 1.6 / 1.5 / 1.6
- fr3/walking_xyz — improved_v2: 1.6 / 1.5 / 1.6 / 1.4 / 1.6