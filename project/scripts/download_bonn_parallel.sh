#!/usr/bin/env bash
# Download several Bonn sequences at the same time (the server throttles each connection,
# so many files x many connections is much faster than one file at a time).
# Resumable: finished sequences are skipped; partial chunks (<file>.parts) are reused.
# Usage: bash scripts/download_bonn_parallel.sh [seq ...]   (default: the remaining project set)
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="${PY:-$ROOT/.venv-win/Scripts/python.exe}"; [ -x "$PY" ] || PY=python3
URL=https://www.ipb.uni-bonn.de/html/projects/rgbd_dynamic2019
SEQS=${*:-"moving_nonobstructing_box balloon2 crowd2 person_tracking2 moving_nonobstructing_box2 placing_nonobstructing_box"}
DEST="$ROOT/data/bonn"; mkdir -p "$DEST"; cd "$DEST"

one() {
  local s=$1 f="rgbd_bonn_$1.zip" chunk=4
  [ -d "rgbd_bonn_$s" ] && { echo "[skip] rgbd_bonn_$s"; return; }
  # keep the chunk size of an existing partial download so its chunks are reused
  [ -d "$f.parts" ] && [ "$(ls "$f.parts" | head -1)" ] && chunk=8
  echo "[get ] $f (chunk ${chunk} MB) $(date +%H:%M:%S)"
  for try in 1 2 3; do
    "$PY" "$ROOT/scripts/pdownload.py" "$URL/$f" "$f" --workers 8 --chunk-mb $chunk > "$f.log" 2>&1 && break
    sleep 20
  done
  unzip -q -o "$f" && rm -f "$f" "$f.log" && echo "[done] rgbd_bonn_$s $(date +%H:%M:%S)" || echo "[FAIL] $f"
}

for s in $SEQS; do one "$s" & done
wait
echo "DOWNLOADS_FINISHED [bonn] ($(date))"
