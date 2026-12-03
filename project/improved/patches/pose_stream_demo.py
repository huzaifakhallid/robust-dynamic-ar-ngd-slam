"""Demo instrumentation (applied to BOTH the baseline and the improved build; does not change tracking).

With NGD_POSE_STREAM=1, Examples/RGB-D/rgbd_tum prints every camera pose as soon as it is computed:
  POSE <timestamp> <tracking_state> tx ty tz qx qy qz qw        (Twc, camera-to-world)
so the demo app (ar_viewer/demo_app.py, live-SLAM scenarios) can render AR on the live tracker output.
Usage: python3 pose_stream_demo.py <repo>
"""
import sys
from pathlib import Path

f = Path(sys.argv[1]) / "Examples" / "RGB-D" / "rgbd_tum.cc"
s = f.read_text()
if "NGD_POSE_STREAM" in s:
    print("already applied:", f)
    sys.exit(0)
inc = "#include<System.h>\n"
assert inc in s
s = s.replace(inc, inc + "#include <cstdlib>\n#include <cstdio>\n"
              "// [demo] NGD_POSE_STREAM=1 prints each pose (Twc) as it is computed; no effect on tracking\n"
              "static const bool gPoseStream = std::getenv(\"NGD_POSE_STREAM\") != nullptr;\n", 1)
call = "        SLAM.TrackRGBD(imRGB,imD,tframe);\n"
assert s.count(call) == 1
s = s.replace(call, """        Sophus::SE3f TcwDemo = SLAM.TrackRGBD(imRGB,imD,tframe);
        if(gPoseStream)
        {
            const Sophus::SE3f Twc = TcwDemo.inverse();
            const Eigen::Vector3f t = Twc.translation();
            const Eigen::Quaternionf q = Twc.unit_quaternion();
            std::printf("POSE %.6f %d %.6f %.6f %.6f %.6f %.6f %.6f %.6f\\n", tframe, SLAM.GetTrackingState(),
                        t.x(), t.y(), t.z(), q.x(), q.y(), q.z(), q.w());
            std::fflush(stdout);
        }
""")
f.write_text(s)
print("patched", f)
