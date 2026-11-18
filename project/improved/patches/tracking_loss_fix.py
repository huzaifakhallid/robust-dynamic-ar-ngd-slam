"""Improvement 1: robust recovery from optical-flow tracking loss in NGD-SLAM.

Applied to the separate improved copy (~/ngd/NGD-SLAM-improved), never to the baseline.
Each edit is an exact-string replacement; the script fails loudly if the upstream code differs.

Fixes (failure analysis: baseline walking_rpy aborted 4/5 runs, exit 134, OpenCV
calcOpticalFlowPyrLK assertion on an empty point set after tracking loss; 2 random segfaults):
  F1 SearchByOpticalFlow: return 0 when the last frame has no usable map points
     (instead of calling calcOpticalFlowPyrLK with an empty vector -> abort).
  F2 SearchByOpticalFlow: drop LK points that land outside the image before reading the mask.
  F3 PredictCurrentMask:  same bounds check before reading the depth image.
  F4 ComputePixelPotential: the original bounds test was overwritten (potential=-1 then =0)
     and read pixels outside the image; counters were uninitialised. Return early instead.
  F5 GrabImageRGBD: the bool returned by TrackWithOpticalFlow() was ignored. On failure, seed
     the frame with the constant-velocity prediction and force the ORB/keyframe path, so
     ORB-SLAM3's TrackReferenceKeyFrame / relocalisation / new-map logic can recover.
"""
import sys
from pathlib import Path

REPO = Path(sys.argv[1] if len(sys.argv) > 1 else "/home/cv/ngd/NGD-SLAM-improved")
TAG = "// [improved:tracking-loss-fix]"

EDITS = {
    "src/ORBmatcher.cc": [
        # F1
        ("""        if (LastImg.channels() > 1)
            cv::cvtColor(LastImg, LastImg, cv::COLOR_BGR2GRAY);
""",
         f"""        if (lastKeyPoints.empty() || LastImg.empty() || CurrImg.empty()) {TAG} F1
        {{
            CurrentFrame.N = 0;
            return 0;
        }}

        if (LastImg.channels() > 1)
            cv::cvtColor(LastImg, LastImg, cv::COLOR_BGR2GRAY);
"""),
        # F2
        ("""            if (status[i] && imMask.at<uchar>(currKeyPoints[i].y, currKeyPoints[i].x) == 0)""",
         f"""            const cv::Point2f& p = currKeyPoints[i]; {TAG} F2
            if (!status[i] || p.x < 0 || p.y < 0 || p.x >= imMask.cols - 1 || p.y >= imMask.rows - 1)
                continue;
            if (imMask.at<uchar>(cvRound(p.y), cvRound(p.x)) == 0)"""),
    ],
    "src/Tracking.cc": [
        # F3
        # out-of-image points get depth 0, which the existing `depth >= 0.05` test discards
        ("""                float depth = mImDepth2.at<float>(currDynaPoints[j].y, currDynaPoints[j].x);""",
         f"""                const cv::Point2f& p = currDynaPoints[j]; {TAG} F3
                const bool inside = p.x >= 0 && p.y >= 0 && p.x < mImDepth2.cols - 1 && p.y < mImDepth2.rows - 1;
                float depth = inside ? mImDepth2.at<float>(cvRound(p.y), cvRound(p.x)) : 0.f;"""),
        # F4
        ("""            potential = -1;
        }
    }
    potential = 0;

    int centerIntensity = (int)imGray.at<uchar>(pixel.y, pixel.x);
    int isBrighter, isDarker;""",
         f"""            potential = -1;
            return; {TAG} F4
        }}
    }}
    potential = 0;

    int centerIntensity = (int)imGray.at<uchar>(pixel.y, pixel.x);
    int isBrighter = 0, isDarker = 0;"""),
        # F5
        ("""        TrackWithOpticalFlow();
    }

    if(!RGBDInitialized) mbNeedKF = true;
    else if(RGBDInitialized) mbNeedKF = NeedNewKeyFrame();
""",
         f"""        bLKFailed = !TrackWithOpticalFlow();
        if(bLKFailed) {TAG} F5
        {{
            mnLKFailures++;
            std::cout << "[improved] optical-flow tracking failed -> forcing ORB tracking (" << mnLKFailures << ")" << std::endl;
            mCurrentFrame.SetPose(mVelocityLK * mLastFrameLK.GetPose());
        }}
    }}

    if(!RGBDInitialized) mbNeedKF = true;
    else if(bLKFailed) mbNeedKF = true;
    else if(RGBDInitialized) mbNeedKF = NeedNewKeyFrame();
"""),
        ("""    // Static Tracking
    if(mbStartOpticalFlow)""",
         f"""    bool bLKFailed = false; {TAG} F5
    // Static Tracking
    if(mbStartOpticalFlow)"""),
    ],
    "include/Tracking.h": [
        ("""    bool mbNeedKF = false;""",
         f"""    bool mbNeedKF = false;
    int mnLKFailures = 0; {TAG} F5"""),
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
