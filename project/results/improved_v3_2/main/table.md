| Sequence | Runs | Crashes | ATE RMSE (cm) | RPE RMSE (cm/frame) | Tracking (ms/frame) | Paper ATE (cm) |
|---|---|---|---|---|---|---|
| bonn/balloon | 5 | 0 | 2.89 ± 0.17 | 4.12 ± 0.12 | 40.3 ± 13.5 | n/r |
| bonn/balloon2 | 5 | 0 | 2.57 ± 0.04 | 3.37 ± 0.04 | 39.8 ± 5.8 | n/r |
| bonn/crowd | 5 | 0 | 2.08 ± 0.19 | 2.16 ± 0.05 | 34.4 ± 3.6 | 2.4 |
| bonn/crowd2 | 5 | 0 | 2.18 ± 0.14 | 2.82 ± 0.11 | 34.5 ± 1.7 | 2.5 |
| bonn/moving_nonobstructing_box | 5 | 1 | 2.19 ± 0.30 | 3.98 ± 0.03 | 25.3 ± 2.3 | 1.6 |
| bonn/moving_nonobstructing_box2 | 5 | 0 | 3.02 ± 0.16 | 6.77 ± 0.03 | 27.6 ± 3.9 | 3.6 |
| bonn/person_tracking | 5 | 0 | 4.61 ± 0.30 | 7.57 ± 0.05 | 28.6 ± 1.6 | 4.6 |
| bonn/person_tracking2 | 5 | 0 | 5.95 ± 0.88 | 6.26 ± 0.06 | 30.0 ± 2.8 | 6.2 |
| bonn/placing_nonobstructing_box | 5 | 0 | 2.09 ± 0.22 | 2.48 ± 0.09 | 23.8 ± 1.4 | n/r |
| fr3/walking_halfsphere | 5 | 1 | 2.59 ± 0.07 | 1.27 ± 0.04 | 34.4 ± 3.4 | 2.4 |
| fr3/walking_rpy | 5 | 0 | 3.79 ± 0.63 | 2.61 ± 0.77 | 33.7 ± 2.3 | 3.4 |
| fr3/walking_static | 5 | 0 | 0.72 ± 0.03 | 0.52 ± 0.01 | 30.9 ± 4.9 | 0.7 |
| fr3/walking_xyz | 5 | 0 | 1.56 ± 0.04 | 1.13 ± 0.02 | 41.7 ± 17.0 | 1.5 |

65 runs, 2 crashes. Mean ± std over successful runs. n/r = not reported in the NGD-SLAM paper. ATE after SE(3) alignment (evo).