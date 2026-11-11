#!/usr/bin/env bash
# Downloads the TUM and Bonn dynamic sequences used in the project.
# Resumable: rerun at any time; finished sequences are skipped, partial files resume.
# Usage: bash scripts/download_datasets.sh   (from the project folder)
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="${PY:-$ROOT/.venv-win/Scripts/python.exe}"; [ -x "$PY" ] || PY=python3
TUM_URL=https://cvg.cit.tum.de/rgbd/dataset/freiburg3
BONN_URL=https://www.ipb.uni-bonn.de/html/projects/rgbd_dynamic2019

# Order = priority (most needed first)
TUM_SEQS="walking_static walking_halfsphere walking_rpy"
BONN_SEQS="balloon crowd person_tracking moving_nonobstructing_box balloon2 crowd2 person_tracking2 moving_nonobstructing_box2 placing_nonobstructing_box"

fetch() {  # url  archive  extracted_dir  dest_dir
  local url=$1 file=$2 dir=$3 dest=$4
  mkdir -p "$dest"; cd "$dest"
  if [ -d "$dir" ]; then echo "[skip] $dir already present"; return 0; fi
  echo "[get ] $file  ($(date +%H:%M:%S))"
  # Parallel chunked download: the servers are slow per connection, fast in aggregate.
  for try in 1 2 3; do
    "$PY" "$ROOT/scripts/pdownload.py" "$url" "$file" --workers 16 && break
    echo "  retry $try for $file"; sleep 20
  done
  case "$file" in
    *.tgz) tar -xzf "$file" ;;
    *.zip) unzip -q -o "$file" ;;
  esac && rm -f "$file" && echo "[done] $dir  ($(date +%H:%M:%S))" || echo "[FAIL] $file"
}

# Optional argument: "tum" or "bonn" to fetch only one dataset.
# The TUM server is much slower than Bonn, so run them in parallel:
#   bash download_datasets.sh bonn &  bash download_datasets.sh tum &
WHICH=${1:-all}
if [ "$WHICH" = all ] || [ "$WHICH" = tum ]; then
  for s in $TUM_SEQS; do
    fetch "$TUM_URL/rgbd_dataset_freiburg3_$s.tgz" "rgbd_dataset_freiburg3_$s.tgz" \
          "rgbd_dataset_freiburg3_$s" "$ROOT/data/tum"
  done
fi
if [ "$WHICH" = all ] || [ "$WHICH" = bonn ]; then
  for s in $BONN_SEQS; do
    fetch "$BONN_URL/rgbd_bonn_$s.zip" "rgbd_bonn_$s.zip" "rgbd_bonn_$s" "$ROOT/data/bonn"
  done
fi
echo "DOWNLOADS_FINISHED [$WHICH] ($(date))"
