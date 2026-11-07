#!/usr/bin/env bash
# Run the baseline on a clean sequence and all its generated stress variants.
# Usage (WSL): run_stress_batch.sh <system> <tum|bonn> <sequence_folder_name> [yaml]
#   e.g. run_stress_batch.sh baseline tum rgbd_dataset_freiburg3_walking_xyz
# Results: project/results/<system>/<sequence>[__variant]/ ; summary in results/<system>/stress_summary.txt
PROJ="/mnt/c/Users/huzaifakhallid/Desktop/Computer Vision/project"
SYS=$1; DS=$2; SEQ=$3; YAML=${4:-}
RUN="$PROJ/scripts/run_ngd.sh"
SUMMARY="$PROJ/results/$SYS/stress_summary.txt"
mkdir -p "$PROJ/results/$SYS"

bash "$RUN" "$DS/$SEQ" "$SYS/$SEQ" $YAML | grep RESULT | tee -a "$SUMMARY"
for d in "$PROJ/data/stress/${SEQ}__"*/; do
  v=$(basename "$d")
  bash "$RUN" "stress/$v" "$SYS/$v" $YAML | grep RESULT | tee -a "$SUMMARY"
done
echo "BATCH_DONE $SEQ"
