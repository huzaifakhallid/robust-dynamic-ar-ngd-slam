"""Improvement 1 v2: better behaviour *while* tracking is lost (applied on top of tracking_loss_fix.py).

Failure analysis of v1 (walking_rpy): after a fast rotation ORB local-map tracking fails for
~40 frames (frames ~159-200). In RGB-D mode ORB-SLAM3 then only tries global relocalisation
(BoW database query), which keeps failing on the blurred frames, and the recorded pose is the
v1 constant-velocity extrapolation, which drifts up to ~22 cm.

  F6 (NGD_LOST_LOCAL, default 1): while RECENTLY_LOST, first try *local* recovery, i.e. matching
     against the current reference keyframe (TrackReferenceKeyFrame) and the last frame
     (TrackWithMotionModel), before global Relocalization(). A local recovery must then pass
     TrackLocalMap with >= 30 inliers (instead of ORB-SLAM3's >10 while lost) to limit false
     recoveries.
  F7 (NGD_LOST_HOLD, default 1): while lost, keep the last pose (zero-velocity hold) instead of
     extrapolating the last velocity. NGD_LOST_HOLD=0 restores the v1 constant-velocity guess.

Both switches are read at run time so ablations need no rebuild.
"""
import sys
from pathlib import Path

REPO = Path(sys.argv[1] if len(sys.argv) > 1 else "/home/cv/ngd/NGD-SLAM-improved")
TAG = "// [improved:lost-recovery-v2]"

EDITS = {
    "src/Tracking.cc": [
        # run-time switches
        ("namespace ORB_SLAM3\n{\n",
         f"""namespace ORB_SLAM3
{{

{TAG} run-time ablation switches (unset -> default)
static bool ImprovedFlag(const char* name, bool def)
{{
    const char* v = std::getenv(name);
    return v ? std::string(v) != "0" : def;
}}
static const bool gLostLocal = ImprovedFlag("NGD_LOST_LOCAL", true);
static const bool gLostHold  = ImprovedFlag("NGD_LOST_HOLD", true);
"""),
        # F7: pose seed on optical-flow failure
        ("            mCurrentFrame.SetPose(mVelocityLK * mLastFrameLK.GetPose());",
         f"""            {TAG} F7: hold last pose (default) or v1 constant-velocity guess
            mCurrentFrame.SetPose(gLostHold ? mLastFrameLK.GetPose() : mVelocityLK * mLastFrameLK.GetPose());"""),
        # F6: local recovery before global relocalisation
        ("""                        // Relocalization
                        bOK = Relocalization();""",
         f"""                        {TAG} F6: local recovery first, then global relocalisation
                        const Sophus::SE3f TcwHeld = mCurrentFrame.GetPose();
                        bOK = false;
                        mbLocalRecovery = false;
                        if(gLostLocal && mpReferenceKF)
                        {{
                            bOK = TrackReferenceKeyFrame();
                            if(!bOK) {{ mCurrentFrame.SetPose(TcwHeld); bOK = TrackWithMotionModel(); }}
                            mbLocalRecovery = bOK;
                        }}
                        if(!bOK) {{ mCurrentFrame.SetPose(TcwHeld); bOK = Relocalization(); }}
                        if(!bOK) mCurrentFrame.SetPose(TcwHeld);
                        if(bOK) std::cout << "[improved] recovered (" << (mbLocalRecovery ? "local" : "relocalisation") << ") at frame " << mCurrentFrame.mnId << std::endl;"""),
        # F6: stricter acceptance for local recoveries
        ("    if((mnMatchesInliers>10)&&(mState==RECENTLY_LOST))",
         f"""    if(mbLocalRecovery && mState==RECENTLY_LOST) {TAG} F6
    {{
        mbLocalRecovery = false;
        return mnMatchesInliers >= 30;
    }}

    if((mnMatchesInliers>10)&&(mState==RECENTLY_LOST))"""),
    ],
    "include/Tracking.h": [
        ("    bool mbNeedKF = false;",
         f"""    bool mbNeedKF = false;
    bool mbLocalRecovery = false; {TAG} F6"""),
    ],
}


def main():
    for rel, edits in EDITS.items():
        path = REPO / rel
        src = path.read_text()
        if TAG in src:
            print(f"{rel}: already patched, skipping")
            continue
        for old, new in edits:
            n = src.count(old)
            if n != 1:
                sys.exit(f"{rel}: expected 1 match, found {n}:\n{old}")
            src = src.replace(old, new)
        path.write_text(src)
        print(f"{rel}: {len(edits)} edit(s) applied")


if __name__ == "__main__":
    main()
