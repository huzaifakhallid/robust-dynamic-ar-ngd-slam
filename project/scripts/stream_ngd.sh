#!/usr/bin/env bash
# Run one NGD-SLAM build live and stream its poses to stdout (used by ar_viewer/demo_app.py, live-SLAM scenarios).
#   stream_ngd.sh <baseline|improved> <data_dir relative to project/data> [yaml]
# Output: the tracker's own log lines, "POSE <t> <state> tx ty tz qx qy qz qw" per frame, and "EXIT <code>" at the end.
PROJ="/mnt/c/Users/huzaifakhallid/Desktop/Computer Vision/project"
case "$1" in
  baseline) NGD=/home/cv/ngd/NGD-SLAM ;;
  improved) NGD=/home/cv/ngd/NGD-SLAM-improved; export NGD_EXPAND=1 NGD_LOST_LOCAL=1 NGD_LOST_HOLD=1 ;;
  *) echo "usage: $0 baseline|improved <data_dir> [yaml]"; exit 2 ;;
esac
DATA="$PROJ/data/$2"
YAML=${3:-$NGD/Examples/RGB-D/TUM3.yaml}
cd "$NGD" || exit 2
export NGD_VIEWER=0 NGD_POSE_STREAM=1
stdbuf -oL -eL ./Examples/RGB-D/rgbd_tum Vocabulary/ORBvoc.txt "$YAML" "$DATA" "$DATA/associations.txt" 2>&1
echo "EXIT $?"
