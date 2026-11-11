#!/usr/bin/env bash
# Instrumentation patch for the NGD-SLAM baseline (does not change its behaviour):
# if env NGD_DUMP_MASKS=<dir> is set, save the dynamic mask actually used for tracking
# each frame (after YOLO + mask propagation) as <dir>/<timestamp>.png (0 = static, 255 = dynamic).
set -euo pipefail
NGD=/home/cv/ngd/NGD-SLAM
F=$NGD/src/Tracking.cc
if grep -q NGD_DUMP_MASKS "$F"; then echo "already patched"; else
  python3 - "$F" <<'EOF'
import sys
p = sys.argv[1]
s = open(p).read()
anchor = "    if(mFrameNum > 1) PredictCurrentMask();\n"
assert s.count(anchor) == 1, "anchor not found exactly once"
dump = anchor + (
    "    // project patch: dump the dynamic mask used for this frame (NGD_DUMP_MASKS=<dir>)\n"
    "    if(const char* dumpDir = std::getenv(\"NGD_DUMP_MASKS\"))\n"
    "    {\n"
    "        char fn[1024];\n"
    "        std::snprintf(fn, sizeof(fn), \"%s/%.6f.png\", dumpDir, timestamp);\n"
    "        cv::imwrite(fn, mImMask * 255);\n"
    "    }\n")
s = s.replace(anchor, dump)
if "#include <cstdlib>" not in s:
    s = "#include <cstdlib>\n#include <cstdio>\n" + s
open(p, "w").write(s)
print("patched", p)
EOF
fi
cd "$NGD/build" && make -j4 2>&1 | grep -E "error|Error|Built target ORB_SLAM3|Built target rgbd_tum" || true
