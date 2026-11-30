"""v3.2 / F11: NaN guard in ORB-SLAM3's Sim3Solver (loop-closing thread).

Crash (exit 134, seen once in the baseline: bonn/moving_nonobstructing_box2 run 4, and once in v3.1:
the same sequence, run 3): LoopClosing::DetectCommonRegionsFromBoW -> Sim3Solver::iterate ->
ComputeSim3 converts the best quaternion to angle-axis with vec = 2*ang*vec/vec.norm(). For a
(near-)zero rotation or a degenerate 3-point sample, vec.norm() == 0 -> 0/0 = NaN -> Sophus::SO3::exp
aborts ("SO3::exp failed! omega: -nan ...").

Fix: if the norm is zero or not finite, the rotation of that hypothesis is the identity (angle 0); the
hypothesis is then scored normally by CheckInliers(). Upstream code, not introduced by our changes.
"""
import sys
from pathlib import Path

REPO = Path(sys.argv[1] if len(sys.argv) > 1 else "/home/cv/ngd/NGD-SLAM-improved")
TAG = "// [improved:robustness-v3.2] F11"

OLD = """    vec = 2*ang*vec/vec.norm(); //Angle-axis representation. quaternion angle is the half
    mR12i = Sophus::SO3f::exp(vec).matrix();"""
NEW = f"""    const float vnorm = vec.norm(); {TAG}
    if(!std::isfinite(vnorm) || !std::isfinite(ang) || vnorm < 1e-8f)
        mR12i.setIdentity();      // zero / undefined rotation: avoid 0/0 -> NaN -> Sophus abort
    else
    {{
        vec = 2*ang*vec/vnorm; //Angle-axis representation. quaternion angle is the half
        mR12i = Sophus::SO3f::exp(vec).matrix();
    }}"""


def main():
    path = REPO / "src" / "Sim3Solver.cc"
    src = path.read_text()
    if TAG in src:
        print("src/Sim3Solver.cc: already patched, skipping")
        return
    if src.count(OLD) != 1:
        sys.exit(f"src/Sim3Solver.cc: expected 1 match, found {src.count(OLD)}")
    src = src.replace(OLD, NEW)
    if "#include <cmath>" not in src:
        src = src.replace('#include "Sim3Solver.h"', '#include "Sim3Solver.h"\n#include <cmath>', 1)
    path.write_text(src)
    print("src/Sim3Solver.cc: F11 applied")


if __name__ == "__main__":
    main()
