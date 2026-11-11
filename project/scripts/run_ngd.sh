#!/usr/bin/env bash
# Run the NGD-SLAM baseline (RGB-D) on any TUM-format folder and compute ATE + RPE.
#
# Usage (inside WSL, or from PowerShell:  wsl -d Ubuntu-22.04 -u cv -- bash <this> ...):
#   run_ngd.sh <data_dir> <run_name> [yaml] [assoc_file]
#     data_dir   : folder relative to project/data (e.g. tum/rgbd_dataset_freiburg3_walking_xyz
#                  or stress/rgbd_dataset_freiburg3_walking_xyz__blur_2)
#     run_name   : results go to project/results/<run_name>/
#     yaml       : camera settings (default: NGD-SLAM's TUM3.yaml)
#     assoc_file : default <data_dir>/associations.txt (created if missing)
# Env: NGD=<repo> selects the build (baseline default), NGD_VIEWER=1 to show the viewer (default off), RUN_ID to tag repeated runs.
set -uo pipefail
PROJ="/mnt/c/Users/huzaifakhallid/Desktop/Computer Vision/project"
NGD=${NGD:-/home/cv/ngd/NGD-SLAM}   # override with NGD=/home/cv/ngd/NGD-SLAM-improved
DATA="$PROJ/data/$1"
OUT="$PROJ/results/$2${RUN_ID:+/run_$RUN_ID}"
YAML=${3:-$NGD/Examples/RGB-D/TUM3.yaml}
ASSOC=${4:-$DATA/associations.txt}

# Ground truth: from the stress manifest if present, else the folder's own groundtruth.txt
if [ -f "$DATA/manifest.json" ]; then
  GT="$DATA/$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['groundtruth'])" "$DATA/manifest.json")"
else
  GT="$DATA/groundtruth.txt"
fi
if [ ! -f "$ASSOC" ]; then
  python3 "$PROJ/eval/associate.py" "$DATA" --out "$ASSOC"
fi

mkdir -p "$OUT"
cd "$NGD"                       # NGD-SLAM loads ./Thirdparty/YOLO relative to cwd
export NGD_VIEWER=${NGD_VIEWER:-0}
rm -f CameraTrajectory.txt KeyFrameTrajectory.txt
START=$(date +%s.%N)
./Examples/RGB-D/rgbd_tum Vocabulary/ORBvoc.txt "$YAML" "$DATA" "$ASSOC" > "$OUT/run.log" 2>&1
STATUS=$?
END=$(date +%s.%N)
echo "exit_status $STATUS" >> "$OUT/run.log"
echo "wall_time_s $(echo "$END - $START" | bc)" >> "$OUT/run.log"
grep -E "median tracking time|mean tracking time" "$OUT/run.log"

if [ $STATUS -ne 0 ] || [ ! -s CameraTrajectory.txt ]; then
  echo "RESULT $2 FAILED (exit $STATUS, no trajectory)"; exit 1
fi
cp CameraTrajectory.txt "$OUT/"
[ -f KeyFrameTrajectory.txt ] && cp KeyFrameTrajectory.txt "$OUT/"

cd "$OUT"
rm -f ate.zip rpe.zip
evo_ape tum "$GT" CameraTrajectory.txt --align --save_results ate.zip > ate.txt
evo_rpe tum "$GT" CameraTrajectory.txt --align --delta 1 --delta_unit f --save_results rpe.zip > rpe.txt
# fraction of frames that got a pose (tracking-loss indicator)
N_EST=$(grep -vc '^#' CameraTrajectory.txt); N_IN=$(grep -vc '^#' "$ASSOC")
ATE=$(awk '/rmse/{print $2}' ate.txt); RPE=$(awk '/rmse/{print $2}' rpe.txt)
echo "RESULT $2 ate_rmse_m=$ATE rpe_rmse_m=$RPE tracked=$N_EST/$N_IN"
