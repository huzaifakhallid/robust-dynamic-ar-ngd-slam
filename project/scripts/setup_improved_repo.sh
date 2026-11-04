#!/usr/bin/env bash
# One-time: freeze the baseline (original NGD-SLAM + instrumentation only) and create a
# separate working copy for the improved system, so the two never share a binary.
#   ~/ngd/NGD-SLAM           baseline  (upstream a93a14c + instrumentation patches)
#   ~/ngd/NGD-SLAM-improved  improved  (baseline + our fixes, built separately)
set -euo pipefail
PROJ="/mnt/c/Users/huzaifakhallid/Desktop/Computer Vision/project"
B=/home/cv/ngd/NGD-SLAM
I=/home/cv/ngd/NGD-SLAM-improved

cd "$B"
git config user.name "cv-project" && git config user.email "cv-project@localhost"
if [ -n "$(git status --porcelain -- src include Examples build.sh)" ]; then
  git add src/Tracking.cc Examples/RGB-D/rgbd_tum.cc build.sh
  git commit -q -m "Baseline instrumentation: NGD_VIEWER=0 headless switch, NGD_DUMP_MASKS mask dump, build -j4"
fi
git tag -f baseline-instrumented >/dev/null
mkdir -p "$PROJ/baseline/patches"
git diff a93a14c baseline-instrumented -- src include Examples build.sh > "$PROJ/baseline/patches/baseline_instrumentation.patch"
echo "baseline frozen at $(git rev-parse --short HEAD); patch saved"

if [ ! -d "$I" ]; then
  rsync -a --exclude build "$B/" "$I/"
  cd "$I" && git checkout -q -b improved
fi
echo "improved copy at $I (branch $(cd "$I" && git branch --show-current))"
