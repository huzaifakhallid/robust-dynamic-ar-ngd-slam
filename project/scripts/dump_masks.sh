#!/usr/bin/env bash
# Dump the per-frame dynamic masks NGD-SLAM uses (instrumentation patch NGD_DUMP_MASKS).
# Usage (WSL): dump_masks.sh <data_dir rel to project/data> <out_dir rel to project/results> [yaml]
# Env: NGD=<repo> (default baseline build)
PROJ="/mnt/c/Users/huzaifakhallid/Desktop/Computer Vision/project"
OUT="$PROJ/results/$2"
mkdir -p "$OUT/masks"
NGD_DUMP_MASKS="$OUT/masks" bash "$PROJ/scripts/run_ngd.sh" "$1" "$2/run" "${3:-}" | grep RESULT
echo "masks: $(ls "$OUT/masks" | wc -l)"
