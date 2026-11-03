#!/usr/bin/env bash
# Baseline (NGD-SLAM, RGB-D) on every TUM and Bonn sequence, N repeats each.
# Repeat-major order: one full pass over all sequences, then the next pass.
# Usage (WSL): run_all_baseline.sh [repeats=5] [system_name=baseline]
# Output: results/<system>/main/<sequence>/run_<k>/ and results/<system>/main/summary.txt
PROJ="/mnt/c/Users/huzaifakhallid/Desktop/Computer Vision/project"
NGD=${NGD:-/home/cv/ngd/NGD-SLAM}; export NGD
REPS=${1:-5}
SYS=${2:-baseline}
ONLY=${ONLY:-}   # optional substring filter on sequence names, e.g. ONLY=walking_rpy
SUMMARY="$PROJ/results/$SYS/main/summary.txt"
mkdir -p "$(dirname "$SUMMARY")"

TUM_YAML=$NGD/Examples/RGB-D/TUM3.yaml
BONN_YAML="$PROJ/baseline/configs/Bonn.yaml"

for k in $(seq 1 "$REPS"); do
  for d in "$PROJ"/data/tum/rgbd_dataset_*/ "$PROJ"/data/bonn/rgbd_bonn_*/; do
    seq=$(basename "$d")
    [ -n "$ONLY" ] && [[ "$seq" != *$ONLY* ]] && continue
    case "$d" in */tum/*) ds=tum; yaml=$TUM_YAML ;; *) ds=bonn; yaml=$BONN_YAML ;; esac
    # resume support: skip runs that already finished (successfully or with a crash)
    if grep -q "^exit_status" "$PROJ/results/$SYS/main/$seq/run_$k/run.log" 2>/dev/null; then
      echo "rep=$k skip $seq (already done)"; continue
    fi
    line=$(RUN_ID=$k bash "$PROJ/scripts/run_ngd.sh" "$ds/$seq" "$SYS/main/$seq" "$yaml" | grep RESULT)
    [ -z "$line" ] && line="RESULT $SYS/main/$seq FAILED (no output)"
    echo "rep=$k $line" | tee -a "$SUMMARY"
  done
done
echo "ALL_BASELINE_DONE"
