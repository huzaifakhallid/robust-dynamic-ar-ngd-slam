| Sequence | Runs | Crashes | ATE RMSE (cm) | RPE RMSE (cm/frame) | Tracking (ms/frame) | Paper ATE (cm) |
|---|---|---|---|---|---|---|
| bonn/balloon | 5 | 0 | 2.93 ± 0.11 | 4.10 ± 0.07 | 34.0 ± 6.7 | n/r |
| bonn/balloon2 | 5 | 0 | 2.51 ± 0.10 | 3.36 ± 0.03 | 36.6 ± 7.6 | n/r |
| bonn/crowd | 5 | 1 | 2.84 ± 0.32 | 2.42 ± 0.10 | 34.3 ± 8.2 | 2.4 |
| bonn/crowd2 | 5 | 0 | 2.22 ± 0.13 | 2.76 ± 0.06 | 35.8 ± 7.4 | 2.5 |
| bonn/moving_nonobstructing_box | 5 | 0 | 2.62 ± 0.74 | 4.14 ± 0.25 | 27.4 ± 4.7 | 1.6 |
| bonn/moving_nonobstructing_box2 | 5 | 1 | 3.21 ± 0.17 | 6.78 ± 0.04 | 30.2 ± 6.1 | 3.6 |
| bonn/person_tracking | 5 | 0 | 4.82 ± 0.32 | 7.55 ± 0.04 | 37.6 ± 12.7 | 4.6 |
| bonn/person_tracking2 | 5 | 0 | 6.49 ± 1.36 | 6.29 ± 0.04 | 38.4 ± 14.0 | 6.2 |
| bonn/placing_nonobstructing_box | 5 | 0 | 16.98 ± 11.81 | 3.15 ± 0.40 | 28.4 ± 6.8 | n/r |
| fr3/walking_halfsphere | 5 | 0 | 2.43 ± 0.09 | 1.27 ± 0.02 | 39.0 ± 7.2 | 2.4 |
| fr3/walking_rpy | 5 | 4 | 3.34 | 1.89 | 34.4 | 3.4 |
| fr3/walking_static | 5 | 0 | 0.75 ± 0.03 | 0.53 ± 0.02 | 40.1 ± 11.8 | 0.7 |
| fr3/walking_xyz | 5 | 0 | 1.53 ± 0.03 | 1.12 ± 0.02 | 42.8 ± 12.9 | 1.5 |

65 runs, 6 crashes. Mean ± std over successful runs. n/r = not reported in the NGD-SLAM paper. ATE after SE(3) alignment (evo).