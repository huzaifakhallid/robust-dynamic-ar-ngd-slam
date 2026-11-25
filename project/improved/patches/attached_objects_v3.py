"""Improvement 2 (v3): class-agnostic expansion of the dynamic mask to objects attached to a
detected person (e.g. a carried box). C++ port of improved/masking/attached_objects.py.

Failure analysis (bonn/placing_nonobstructing_box): NGD-SLAM masks only COCO "person"; its mask
is limited to the person box (+30 px) and +-0.33 m around the person depth. A large textured box
carried in front of the camera (frames ~240-290) is only partly masked, ORB/LK features on it
are treated as static, and the pose jumps 10-40 cm/frame while the true camera is nearly still.
Baseline: 3/5 runs catastrophic (ATE 18-33 cm).

Method: depth image -> surfaces separated by depth discontinuities (4/8-neighbour jump >
max(4 cm, 3 % of depth); isolated invalid pixels filled by a 5x5 median). A surface is added to
the mask if it touches the dilated person mask (>= 40 px), adds 400 px .. 25 % of the image
outside the person mask, and its median depth is at most 0.30 m behind the person.

Applied in the YOLO thread (asynchronous, off the tracking critical path), before NGD's dilation;
NGD's own mask propagation carries the expanded region to the following frames.
Run-time switch NGD_EXPAND (default 1; 0 = original NGD mask) for the ablation.
"""
import sys
from pathlib import Path

REPO = Path(sys.argv[1] if len(sys.argv) > 1 else "/home/cv/ngd/NGD-SLAM-improved")
TAG = "// [improved:attached-objects-v3]"

FUNC = r'''
TAG
static const bool gExpandAttached = []{ const char* v = std::getenv("NGD_EXPAND"); return v ? std::string(v) != "0" : true; }();

static float MedianOf(std::vector<float>& v)
{
    const size_t n = v.size() / 2;
    std::nth_element(v.begin(), v.begin() + n, v.end());
    return v[n];
}

static cv::Mat ExpandAttachedObjects(const cv::Mat& seedMask, const cv::Mat& depthIn)
{
    const float edgeAbs = 0.04f, edgeRel = 0.03f, maxAreaFrac = 0.25f, maxBehind = 0.30f;
    const int touchPx = 40, minAreaPx = 400, seedDilate = 5;

    cv::Mat seed = seedMask > 0;                                   // 0/255
    if (cv::countNonZero(seed) == 0) return seedMask.clone();

    cv::Mat depth;
    depthIn.convertTo(depth, CV_32F);
    cv::Mat med;
    cv::medianBlur(depth, med, 5);
    med.copyTo(depth, depth < 0.05f);                              // fill sensor speckle

    const int R = depth.rows, C = depth.cols;
    cv::Mat edge = cv::Mat::zeros(R, C, CV_8U);
    const int off[4][2] = {{0, 1}, {1, 0}, {1, 1}, {1, -1}};
    for (int y = 0; y < R; ++y)
    {
        const float* dr = depth.ptr<float>(y);
        for (int x = 0; x < C; ++x)
        {
            const float d = dr[x];
            if (d < 0.05f) { edge.at<uchar>(y, x) = 1; continue; }
            const float thr = std::max(edgeAbs, edgeRel * d);
            for (const auto& o : off)
            {
                const int ny = y + o[0], nx = x + o[1];
                if (ny < 0 || ny >= R || nx < 0 || nx >= C) continue;
                const float q = depth.at<float>(ny, nx);
                if (q < 0.05f || std::fabs(d - q) > thr) { edge.at<uchar>(y, x) = 1; edge.at<uchar>(ny, nx) = 1; }
            }
        }
    }
    edge.row(0).setTo(1); edge.row(R - 1).setTo(1); edge.col(0).setTo(1); edge.col(C - 1).setTo(1);

    cv::Mat labels, stats, centroids;
    const int n = cv::connectedComponentsWithStats(edge == 0, labels, stats, centroids, 4, CV_32S);

    cv::Mat seedD;
    cv::dilate(seed, seedD, cv::getStructuringElement(cv::MORPH_RECT, cv::Size(2 * seedDilate + 1, 2 * seedDilate + 1)));

    std::vector<int> touch(n, 0), added(n, 0);
    std::vector<float> seedDepths;
    for (int y = 0; y < R; ++y)
        for (int x = 0; x < C; ++x)
        {
            const int l = labels.at<int>(y, x);
            if (seedD.at<uchar>(y, x)) touch[l]++;
            if (seed.at<uchar>(y, x)) { const float d = depthIn.at<float>(y, x); if (d >= 0.05f) seedDepths.push_back(d); }
            else added[l]++;
        }
    if (seedDepths.empty()) return seedMask.clone();
    const float seedDepth = MedianOf(seedDepths);

    std::vector<char> cand(n, 0);
    const int maxAdded = static_cast<int>(maxAreaFrac * R * C);
    for (int l = 1; l < n; ++l)
        cand[l] = touch[l] >= touchPx && added[l] >= minAreaPx && added[l] <= maxAdded;

    std::vector<std::vector<float>> compDepths(n);
    for (int y = 0; y < R; ++y)
        for (int x = 0; x < C; ++x)
        {
            const int l = labels.at<int>(y, x);
            if (cand[l] && !seed.at<uchar>(y, x)) compDepths[l].push_back(depth.at<float>(y, x));
        }

    cv::Mat out = seed.clone();
    std::vector<char> accept(n, 0);
    for (int l = 1; l < n; ++l)
        if (cand[l] && !compDepths[l].empty() && MedianOf(compDepths[l]) <= seedDepth + maxBehind) accept[l] = 1;
    for (int y = 0; y < R; ++y)
        for (int x = 0; x < C; ++x)
            if (accept[labels.at<int>(y, x)]) out.at<uchar>(y, x) = 255;

    cv::morphologyEx(out, out, cv::MORPH_CLOSE, cv::getStructuringElement(cv::MORPH_RECT, cv::Size(7, 7)));
    cv::Mat binary = out > 0, result;
    binary.convertTo(result, CV_8U, 1.0 / 255.0);                  // back to NGD's 0/1 mask
    return result;
}
'''.replace("TAG", TAG)

EDITS = {
    "src/YOLO.cc": [
        ('#include "YOLO.h"\n\nnamespace ORB_SLAM3\n{\n',
         '#include "YOLO.h"\n#include <algorithm>\n#include <cmath>\n#include <cstdlib>\n\nnamespace ORB_SLAM3\n{\n' + FUNC),
        ("		int dilationSize = 3;",
         f"		if (gExpandAttached) globalMask = ExpandAttachedObjects(globalMask, imDepth); {TAG}\n\n		int dilationSize = 3;"),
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
