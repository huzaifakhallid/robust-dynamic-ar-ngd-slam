| Sequence | Runs | Crashes | ATE RMSE (cm) | RPE RMSE (cm/frame) | Tracking (ms/frame) | Paper ATE (cm) |
|---|---|---|---|---|---|---|
| bonn/balloon | 5 | 1 | 2.95 ± 0.12 | 4.07 ± 0.08 | 27.6 ± 0.3 | n/r |
| bonn/balloon2 | 5 | 1 | 2.57 ± 0.05 | 3.38 ± 0.04 | 32.4 ± 2.0 | n/r |
| bonn/crowd | 5 | 1 | 2.11 ± 0.31 | 2.18 ± 0.10 | 28.5 ± 0.4 | 2.4 |
| bonn/crowd2 | 5 | 0 | 2.13 ± 0.03 | 2.82 ± 0.08 | 31.6 ± 2.2 | 2.5 |
| bonn/moving_nonobstructing_box | 5 | 0 | 2.98 ± 1.16 | 4.20 ± 0.31 | 22.3 ± 1.8 | 1.6 |
| bonn/moving_nonobstructing_box2 | 5 | 0 | 3.12 ± 0.09 | 6.77 ± 0.03 | 24.2 ± 1.7 | 3.6 |
| bonn/person_tracking | 5 | 0 | 4.81 ± 0.28 | 7.58 ± 0.04 | 28.4 ± 1.9 | 4.6 |
| bonn/person_tracking2 | 5 | 1 | 6.41 ± 0.67 | 6.35 ± 0.17 | 28.1 ± 2.1 | 6.2 |
| bonn/placing_nonobstructing_box | 5 | 0 | 2.02 ± 0.10 | 2.35 ± 0.06 | 21.7 ± 1.1 | n/r |
| fr3/walking_halfsphere | 5 | 0 | 2.53 ± 0.10 | 1.28 ± 0.03 | 31.4 ± 0.4 | 2.4 |
| fr3/walking_rpy | 5 | 0 | 4.86 ± 2.14 | 2.62 ± 0.55 | 30.1 ± 0.2 | 3.4 |
| fr3/walking_static | 5 | 0 | 0.72 ± 0.02 | 0.53 ± 0.02 | 25.5 ± 0.2 | 0.7 |
| fr3/walking_xyz | 5 | 0 | 1.55 ± 0.03 | 1.12 ± 0.02 | 30.0 ± 1.4 | 1.5 |

65 runs, 4 crashes. Mean ± std over successful runs. n/r = not reported in the NGD-SLAM paper. ATE after SE(3) alignment (evo).