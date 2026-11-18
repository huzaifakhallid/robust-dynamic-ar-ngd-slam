#!/usr/bin/env bash
# Improvement 1 v2 + ablations on one sequence (default walking_rpy), N repeats each.
# Usage (WSL): run_lost_ablation.sh [repeats=5] [sequence_filter=walking_rpy]
#   improved_v2          NGD_LOST_LOCAL=1 NGD_LOST_HOLD=1   (full v2)
#   ablation_hold_only   NGD_LOST_LOCAL=0 NGD_LOST_HOLD=1
#   ablation_local_only  NGD_LOST_LOCAL=1 NGD_LOST_HOLD=0
# improved_v1 (F1-F5 only) results come from the v1 build and are not re-run here.
S="/mnt/c/Users/huzaifakhallid/Desktop/Computer Vision/project/scripts/run_all_baseline.sh"
REPS=${1:-5}
export NGD=/home/cv/ngd/NGD-SLAM-improved
export ONLY=${2:-walking_rpy}
NGD_LOST_LOCAL=1 NGD_LOST_HOLD=1 bash "$S" "$REPS" improved_v2         | grep RESULT
NGD_LOST_LOCAL=0 NGD_LOST_HOLD=1 bash "$S" "$REPS" ablation_hold_only  | grep RESULT
NGD_LOST_LOCAL=1 NGD_LOST_HOLD=0 bash "$S" "$REPS" ablation_local_only | grep RESULT
echo ABLATION_DONE
