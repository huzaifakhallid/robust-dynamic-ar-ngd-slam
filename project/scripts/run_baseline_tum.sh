#!/usr/bin/env bash
# Run the NGD-SLAM baseline (RGB-D) on one TUM sequence and compute ATE with evo.
# Usage (inside WSL): bash run_baseline_tum.sh walking_xyz fr3_walk_xyz
# NGD-SLAM loads YOLO from ./Thirdparty/YOLO, so it must be run from its repo root.
set -euo pipefail
SEQ=${1:-walking_xyz}
ASSOC=${2:-fr3_walk_xyz}
NGD=/home/cv/ngd/NGD-SLAM
PROJ="/mnt/c/Users/huzaifakhallid/Desktop/Computer Vision/project"
DATA="$PROJ/data/tum/rgbd_dataset_freiburg3_$SEQ"
OUT="$PROJ/results/baseline/tum_$SEQ"
mkdir -p "$OUT"

cd "$NGD"
export NGD_VIEWER=${NGD_VIEWER:-0}   # headless by default for evaluation
rm -f CameraTrajectory.txt KeyFrameTrajectory.txt
START=$(date +%s.%N)
./Examples/RGB-D/rgbd_tum Vocabulary/ORBvoc.txt Examples/RGB-D/TUM3.yaml \
    "$DATA" "Examples/RGB-D/associations/$ASSOC.txt" 2>&1 | tee "$OUT/run.log"
END=$(date +%s.%N)
echo "wall_time_s $(echo "$END - $START" | bc)" | tee -a "$OUT/run.log"
cp CameraTrajectory.txt "$OUT/"
[ -f KeyFrameTrajectory.txt ] && cp KeyFrameTrajectory.txt "$OUT/"

cd "$OUT"
rm -f ate.zip
evo_ape tum "$DATA/groundtruth.txt" CameraTrajectory.txt --align --save_results ate.zip | tee ate.txt
