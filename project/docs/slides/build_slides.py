"""Build the presentation (.pptx) from the result files, like docs/report/build_report.py.

Usage: python docs/slides/build_slides.py [final_system=improved_v3_2]
Output: docs/slides/presentation.pptx (speaker notes included)
"""
import csv
import re
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FIG = ROOT / "docs" / "report" / "figures"
sys.path.insert(0, str(ROOT / "docs" / "report"))
sys.path.insert(0, str(ROOT / "eval"))
from build_report import stats  # noqa: E402
from summarize_runs import PAPER  # noqa: E402

# palette: dark slate dominant, baseline red, ours green, amber highlight
INK = RGBColor(0x1B, 0x2A, 0x35)
SLATE = RGBColor(0x4A, 0x5A, 0x66)
MUTED = RGBColor(0x6B, 0x77, 0x80)
PALE = RGBColor(0xEE, 0xF2, 0xF4)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
RED = RGBColor(0xB2, 0x3A, 0x48)
GREEN = RGBColor(0x2E, 0x8B, 0x57)
AMBER = RGBColor(0xE0, 0x9F, 0x3E)
HEAD, BODY = "Cambria", "Calibri"
W, H = 13.333, 7.5


def text(slide, x, y, w, h, paras, size=16, color=INK, font=BODY, bold=False, align=PP_ALIGN.LEFT,
         anchor=MSO_ANCHOR.TOP, name=None, space=6):
    """paras: str | list of str | list of list of (text, {opts}) runs. A str starting with '• ' becomes a bullet."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        tb.name = name
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    if isinstance(paras, str):
        paras = [paras]
    for i, p in enumerate(paras):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.alignment = align
        para.space_after = Pt(space)
        runs = p if isinstance(p, list) else [(p, {})]
        if isinstance(p, str) and p.startswith("• "):
            runs = [(p[2:], {})]
            _bullet(para)
        for t, o in runs:
            r = para.add_run()
            r.text = t
            f = r.font
            f.name = o.get("font", font)
            f.size = Pt(o.get("size", size))
            f.bold = o.get("bold", bold)
            f.italic = o.get("italic", False)
            f.color.rgb = o.get("color", color)
    return tb


def _bullet(para):
    from pptx.oxml.ns import qn
    pPr = para._p.get_or_add_pPr()
    pPr.set("marL", str(Inches(0.28)))
    pPr.set("indent", str(-Inches(0.28)))
    bu = pPr.makeelement(qn("a:buChar"), {"char": "•"})
    pPr.append(bu)


def rect(slide, x, y, w, h, fill, shape=MSO_SHAPE.ROUNDED_RECTANGLE, name=None, line=None):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    s.fill.solid()
    s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line
        s.line.width = Pt(1)
    s.shadow.inherit = False
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = 0.06
    if name:
        s.name = name
    return s


def picture(slide, path, x, y, w, h, name=None):
    """Fit inside the box, keep aspect ratio, centre."""
    from PIL import Image
    iw, ih = Image.open(path).size
    s = min(w / iw, h / ih)
    pw, ph = iw * s, ih * s
    p = slide.shapes.add_picture(str(path), Inches(x + (w - pw) / 2), Inches(y + (h - ph) / 2), Inches(pw), Inches(ph))
    if name:
        p.name = name
    return p


def badge(slide, x, y, label, fill):
    """The deck's motif: a small numbered/lettered circle."""
    c = rect(slide, x, y, 0.5, 0.5, fill, MSO_SHAPE.OVAL)
    tf = c.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = label
    r.font.size, r.font.bold, r.font.name, r.font.color.rgb = Pt(16), True, BODY, WHITE
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    return c


def title(slide, t, sub=None):
    text(slide, 0.6, 0.4, W - 1.2, 0.8, t, size=36, font=HEAD, bold=True, name="Title")
    if sub:
        text(slide, 0.6, 1.2, W - 1.2, 0.45, sub, size=18, color=MUTED, name="Subtitle")


def footer(slide, n, dark=False):
    c = MUTED if not dark else RGBColor(0xA9, 0xB4, 0xBC)
    text(slide, 0.6, 7.0, 8, 0.3, "Robust dynamic-scene AR on CPU  |  NGD-SLAM failure analysis and repair", size=10, color=c)
    text(slide, W - 1.4, 7.0, 0.8, 0.3, str(n), size=10, color=c, align=PP_ALIGN.RIGHT)


def bg(slide, color):
    f = slide.background.fill
    f.solid()
    f.fore_color.rgb = color


def stat(slide, x, y, w, big, label, color, big_size=48, label_size=14, label_color=SLATE):
    text(slide, x, y, w, 0.85, big, size=big_size, bold=True, color=color, font=HEAD)
    text(slide, x, y + 0.9, w, 0.75, label, size=label_size, color=label_color)


def style_chart(chart, colors, legend=True, val_title=None):
    chart.font.size = Pt(12)
    chart.font.name = BODY
    chart.font.color.rgb = SLATE
    chart.has_legend = legend
    if legend:
        chart.legend.position = XL_LEGEND_POSITION.TOP
        chart.legend.include_in_layout = False
        chart.legend.font.size = Pt(12)
    va = chart.value_axis
    va.has_major_gridlines = True
    va.major_gridlines.format.line.color.rgb = RGBColor(0xDD, 0xE2, 0xE6)
    va.format.line.fill.background()
    va.tick_labels.font.size = Pt(11)
    if val_title:
        va.has_title = True
        va.axis_title.text_frame.text = val_title
        va.axis_title.text_frame.paragraphs[0].runs[0].font.size = Pt(11)
        va.axis_title.text_frame.paragraphs[0].runs[0].font.bold = False
    ca = chart.category_axis
    ca.tick_labels.font.size = Pt(11)
    ca.format.line.color.rgb = RGBColor(0xBB, 0xC2, 0xC8)
    for s, c in zip(chart.plots[0].series, colors):
        s.format.fill.solid()
        s.format.fill.fore_color.rgb = c
    pl = chart.plots[0]
    pl.has_data_labels = True
    pl.data_labels.font.size = Pt(11)
    pl.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
    pl.gap_width = 60


def ar_means(sys_name):
    f = ROOT / "results" / "ar" / "ar_registration.csv"
    d = defaultdict(list)
    for r in csv.DictReader(open(f, encoding="utf-8")):
        if r["system"] == sys_name:
            d[r["sequence"]].append((float(r["reg_px"]), float(r["jitter_px"])))
    return {k: np.mean(v, axis=0) for k, v in d.items()}


def stress():
    vals = {}
    for l in (ROOT / "results" / "baseline" / "stress_summary.txt").read_text().splitlines():
        m = re.search(r"walking_xyz(?:__(\w+))? (?:ate_rmse_m=([0-9.]+)|FAILED)", l)
        if m:
            vals[m.group(1) or "clean"] = float(m.group(2)) * 100 if m.group(2) else None
    return vals


def main():
    final = sys.argv[1] if len(sys.argv) > 1 else "improved_v3_2"
    S = {s: stats(s) for s in ["baseline", "improved_v2", "improved_v3", final]}
    tot = {s: [sum(c[k] for c in S[s].values()) for k in ("n", "crash", "cat")] for s in S}
    pl, rpy = "rgbd_bonn_placing_nonobstructing_box", "rgbd_dataset_freiburg3_walking_rpy"
    b_pl, f_pl = S["baseline"][pl], S[final][pl]
    paper_seqs = [q for q in S["baseline"] if PAPER.get(q)]
    within = sum(abs(S["baseline"][q]["mean"] - PAPER[q] * 100) <= 0.5 for q in paper_seqs)
    worst_delta = max(S[final][q]["mean"] - S["baseline"][q]["mean"] for q in S["baseline"] if q not in (pl, rpy))
    ar_sys = final if ar_means(final) else "improved_v2"
    AR, ARabs = ar_means(ar_sys), ar_means(ar_sys + "+absorb")

    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(W), Inches(H)
    blank = prs.slide_layouts[6]
    n = 0

    def new(dark=False):
        nonlocal n
        n += 1
        s = prs.slides.add_slide(blank)
        bg(s, INK if dark else WHITE)
        if n > 1:
            footer(s, n, dark)
        return s

    # 1 title -------------------------------------------------------------------------------------------
    s = new(dark=True)
    text(s, 0.9, 1.3, 11.5, 1.8, "Robust Dynamic-Scene AR on CPU-only Hardware", size=44, font=HEAD, bold=True, color=WHITE)
    text(s, 0.9, 3.2, 11.5, 0.8, "Failure analysis and repair of NGD-SLAM", size=26, color=AMBER, font=HEAD)
    authors = (ROOT / "docs" / "report" / "parts" / "authors.txt")
    text(s, 0.9, 4.4, 11.5, 0.5, authors.read_text(encoding="utf-8").strip() if authors.exists()
         else "[Group member names and roll numbers]", size=18, color=WHITE)
    text(s, 0.9, 4.95, 11.5, 0.5, "Computer Vision, Fall 2026  |  Department of AI & Data Science, FAST NUCES", size=16,
         color=RGBColor(0xA9, 0xB4, 0xBC))
    s.notes_slide.notes_text_frame.text = (
        "We took a recent CPU-only dynamic SLAM system, NGD-SLAM, measured where it breaks, fixed the causes, and built "
        "an AR layer on top. Everything we show is measured over 65 runs per system.")

    # 2 problem -----------------------------------------------------------------------------------------
    s = new()
    title(s, "AR breaks when the scene moves", "A virtual object must stay fixed to the world while people walk and carry things")
    text(s, 0.6, 1.95, 5.2, 4.6, [
        "• AR needs the camera pose in every frame, plus depth for occlusion",
        "• Classical SLAM assumes a static world: moving people drag the pose",
        "• GPU methods (DynaSLAM, Pi3MOS-SLAM) are robust but need a desktop GPU",
        "• Our target is a laptop with an integrated GPU, as on edge devices",
        [("Goal: ", {"bold": True}), ("a pose that never crashes and never jumps, on a CPU", {})],
    ], size=18, space=12)
    picture(s, FIG / "placing_box_failure_frames.jpg", 6.2, 1.95, 6.5, 4.4, "FailureFrames")
    text(s, 6.2, 6.4, 6.5, 0.4, "Bonn placing_nonobstructing_box: a person carries a box past the camera",
         size=11, color=MUTED, align=PP_ALIGN.CENTER)
    s.notes_slide.notes_text_frame.text = (
        "The project brief asks for AR in real scenes on edge hardware. The hard part is the pose: moving objects "
        "corrupt it. Methods that handle this well use Mask R-CNN or 3D priors on a desktop GPU. We have none, so we "
        "chose a CPU method, NGD-SLAM, instead of the originally planned Pi3MOS-SLAM.")

    # 3 baseline ----------------------------------------------------------------------------------------
    s = new()
    title(s, "Baseline: NGD-SLAM, dynamic SLAM without a GPU", "Zhang, Bujanca, Luján, IROS 2025  |  built on ORB-SLAM3, RGB-D input")
    picture(s, FIG / "architecture.png", 0.6, 1.85, 12.1, 3.5, "Architecture")
    cols = [("Detect", "YOLO-fastest in its own thread masks people (box + depth band)"),
            ("Propagate", "FAST + optical flow + DBSCAN carry the mask to every frame"),
            ("Track", "Optical flow + PnP on normal frames, ORB on keyframes")]
    for i, (h_, b_) in enumerate(cols):
        x = 0.6 + i * 4.1
        badge(s, x, 5.55, str(i + 1), SLATE)
        text(s, x + 0.65, 5.5, 3.3, 0.4, h_, size=18, bold=True)
        text(s, x + 0.65, 5.9, 3.3, 0.9, b_, size=14, color=SLATE)
    s.notes_slide.notes_text_frame.text = (
        "Grey boxes are the original system, green boxes are what we added. The trick that makes NGD-SLAM real-time "
        "is that the detector is off the critical path: the mask is propagated between detections.")

    # 4 reproduction ------------------------------------------------------------------------------------
    s = new()
    title(s, "Reproduction matches the published accuracy", "13 sequences (4 TUM + 9 Bonn), 5 runs each, ATE RMSE after alignment")
    cd = CategoryChartData()
    short = lambda q: q.replace("rgbd_dataset_freiburg3_walking_", "w_").replace("rgbd_bonn_", "") \
        .replace("moving_nonobstructing_box", "mov_box").replace("person_tracking", "person")
    cd.categories = [short(q) for q in paper_seqs]
    cd.add_series("Paper", [round(PAPER[q] * 100, 1) for q in paper_seqs])
    cd.add_series("Ours (mean of 5)", [round(S["baseline"][q]["mean"], 1) for q in paper_seqs])
    ch = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.6), Inches(1.85), Inches(8.6), Inches(4.9), cd).chart
    style_chart(ch, [RGBColor(0xA9, 0xB4, 0xBC), SLATE], val_title="ATE (cm)")
    ch.plots[0].data_labels.number_format = "0.0"
    ch.plots[0].data_labels.number_format_is_linked = False
    ch.plots[0].data_labels.font.size = Pt(9)
    stat(s, 9.7, 2.0, 3.0, f"{within} of {len(paper_seqs)}", "sequences within 0.5 cm of the paper", GREEN)
    stat(s, 9.7, 3.75, 3.0, "65", "runs, all logged with per-run ATE / RPE", INK)
    stat(s, 9.7, 5.5, 3.0, "+3", "extra sequences the paper does not report (balloon x2, placing box)", AMBER)
    s.notes_slide.notes_text_frame.text = (
        "The exception is moving_nonobstructing_box, raised by one 4 cm run; the median is 2.2 cm. So accuracy is "
        "reproduced. But reporting a single number per sequence hides what happens run to run.")

    # 5 failures ----------------------------------------------------------------------------------------
    s = new()
    title(s, "Failure analysis: accurate, but not dependable", "Looking at every run instead of the average")
    rpy_b = S["baseline"][rpy]
    cards = [
        (RED, f"{rpy_b['crash']} of 5", "runs abort on walking_rpy",
         "Fast rotation + blur lose tracking at frame 160. Next frame: optical flow is called on an empty point list "
         "and OpenCV aborts. The failure flag is ignored, so recovery never runs."),
        (AMBER, f"{tot['baseline'][1] - rpy_b['crash']} more", "random crashes elsewhere",
         "Code review found unchecked pixel reads, an empty-vector median, and a divide-by-zero (NaN) in "
         "ORB-SLAM3's loop closing."),
        (RED, f"{sum(a > 10 for a in np.array(b_pl['runs']) * 100)} of 5",
         "runs fail on the carried box",
         "ATE 18-33 cm. Only the class 'person' is masked; the box the person carries is tracked as background "
         "and drags the pose 10-40 cm per frame."),
    ]
    for i, (c, big, lab, body) in enumerate(cards):
        x = 0.6 + i * 4.1
        rect(s, x, 1.95, 3.8, 3.85, PALE, name=f"FailureCard{i + 1}")
        text(s, x + 0.3, 2.15, 3.2, 0.85, big, size=44, bold=True, color=c, font=HEAD)
        text(s, x + 0.3, 3.05, 3.2, 0.5, lab, size=17, bold=True)
        text(s, x + 0.3, 3.7, 3.2, 2.0, body, size=14, color=SLATE)
    text(s, 0.6, 6.1, 12.1, 0.5, [[("In total: ", {"bold": True}),
                                   (f"{tot['baseline'][1]} of 65 runs crashed and {tot['baseline'][2]} were catastrophic "
                                    "(ATE > 10 cm). For AR, one crash or a 30 cm jump outweighs millimetres of accuracy.",
                                    {})]], size=16)
    s.notes_slide.notes_text_frame.text = (
        f"In total {tot['baseline'][1]} of 65 baseline runs crashed and {tot['baseline'][2]} were catastrophic "
        "(ATE above 10 cm). For AR a crash or a 30 cm jump is far worse than a few millimetres of extra error.")

    # 6 stress ------------------------------------------------------------------------------------------
    s = new()
    title(s, "Stress tests: motion blur is the weak spot", "Deterministic perturbations of walking_xyz, severity 2, ATE change vs the clean run")
    v = stress()
    clean = v.pop("clean")
    items = sorted([(k, x) for k, x in v.items() if x is not None], key=lambda kv: -kv[1])
    cd = CategoryChartData()
    cd.categories = [k.replace("_2", "") for k, _ in items]
    cd.add_series("ATE change (%)", [round((x / clean - 1) * 100) for _, x in items])
    ch = s.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(0.6), Inches(1.85), Inches(7.4), Inches(4.9), cd).chart
    style_chart(ch, [SLATE], legend=False)
    ch.plots[0].data_labels.number_format = '+0"%";-0"%"'
    ch.plots[0].data_labels.number_format_is_linked = False
    ch.category_axis.reverse_order = True
    ch.value_axis.tick_labels.font.size = Pt(10)
    pt = ch.plots[0].series[0].points[0]
    pt.format.fill.solid()
    pt.format.fill.fore_color.rgb = RED
    text(s, 8.5, 2.0, 4.2, 4.6, [
        [("Blur +48 %: ", {"bold": True, "color": RED}), ("FAST, optical flow and ORB all need sharp corners. "
                                                         "Blur is also what triggers the walking_rpy crash.", {})],
        [("Everything else is noise: ", {"bold": True}), ("low light, JPEG, light switch, 3x fewer frames stay "
                                                         "within run-to-run spread (about 2-7 %).", {})],
        [("Dark variant crashed ", {"bold": True}), ("(segmentation fault), which we trace to the memory errors, "
                                                     "not to darkness.", {})],
    ], size=16, space=16)
    s.notes_slide.notes_text_frame.text = (
        "We wrote a generator that changes only the RGB images and keeps depth and ground truth, so any change is "
        "caused by the perturbation. One run per variant; clean variation is 2 percent.")

    # 7 fix 1 -------------------------------------------------------------------------------------------
    s = new()
    title(s, "Fix 1: survive a tracking loss instead of crashing", "F1-F7, each switchable at run time for ablation")
    steps = [("F1-F5", "Guard the empty-list call and honour the failure flag, so ORB-SLAM3's recovery actually runs"),
             ("F6", "Try local recovery first, accept it only with 30+ inliers (ORB-SLAM3 accepts 10)"),
             ("F7", "While lost, hold the last pose instead of extrapolating a fast spin")]
    for i, (k, b_) in enumerate(steps):
        y = 2.0 + i * 1.45
        badge(s, 0.6, y, str(i + 1), GREEN)
        text(s, 1.3, y - 0.05, 3.9, 0.4, k, size=17, bold=True)
        text(s, 1.3, y + 0.35, 3.9, 1.0, b_, size=14, color=SLATE)
    picture(s, FIG / "rpy_error_timeline.png", 5.5, 1.85, 7.2, 2.9, "RpyTimeline")
    ab = {k: stats(k)[rpy] for k in ["improved_v1", "ablation_hold_only", "ablation_local_only", "improved_v2"]}
    rows = [("crash fix only", ab["improved_v1"]), ("+ hold only", ab["ablation_hold_only"]),
            ("+ local only", ab["ablation_local_only"]), ("+ both (v2)", ab["improved_v2"])]
    tbl = s.shapes.add_table(len(rows) + 1, 3, Inches(5.9), Inches(4.85), Inches(6.4), Inches(1.9)).table
    for j, h_ in enumerate(["walking_rpy, 5 runs", "crashes", "worst ATE"]):
        tbl.cell(0, j).text = h_
    for i, (lab, c) in enumerate(rows, 1):
        tbl.cell(i, 0).text = lab
        tbl.cell(i, 1).text = f"{c['crash']} / 5"
        tbl.cell(i, 2).text = f"{max(c['runs']) * 100:.1f} cm"
    for i in range(len(rows) + 1):
        for j in range(3):
            cell = tbl.cell(i, j)
            cell.fill.solid()
            cell.fill.fore_color.rgb = INK if i == 0 else (PALE if i % 2 else WHITE)
            for p in cell.text_frame.paragraphs:
                p.alignment = PP_ALIGN.LEFT if j == 0 else PP_ALIGN.CENTER
                for r in p.runs:
                    r.font.size, r.font.name = Pt(13), BODY
                    r.font.color.rgb = WHITE if i == 0 else INK
                    r.font.bold = i == 0 or i == len(rows)
            cell.margin_top = cell.margin_bottom = Inches(0.03)
    s.notes_slide.notes_text_frame.text = (
        "Crash fix alone never crashes but drifts up to 1.5 m while lost. Each half of F6/F7 alone still had one "
        "catastrophic run (35 cm and 30 cm); together none.")

    # 8 fix 2 -------------------------------------------------------------------------------------------
    s = new()
    title(s, "Fix 2: also mask what the person is holding", "Class-agnostic, from depth only; runs in the detector thread")
    picture(s, FIG / "expansion_placing_box.jpg", 0.6, 1.85, 7.2, 4.95, "ExpansionFigure")
    text(s, 8.2, 1.95, 4.5, 0.5, "Add a depth surface to the mask if it:", size=17, bold=True)
    rules = [("touches the person", "40+ boundary pixels with no depth step"),
             ("is object-sized", "adds 400 px to 25 % of the image, so floor and walls are rejected"),
             ("is not behind", "median depth at most 0.30 m behind the person")]
    for i, (a, b_) in enumerate(rules):
        y = 2.65 + i * 1.15
        badge(s, 8.2, y, chr(65 + i), GREEN)
        text(s, 8.9, y - 0.05, 3.8, 0.4, a, size=16, bold=True)
        text(s, 8.9, y + 0.33, 3.8, 0.7, b_, size=14, color=SLATE)
    text(s, 8.2, 6.15, 4.5, 0.6, "Red = original person mask, green = ours. No leaks on the other 12 sequences.",
         size=12, color=MUTED)
    s.notes_slide.notes_text_frame.text = (
        "We did not add more detector classes: that cannot cover arbitrary objects and costs detector time. "
        "Prototyped in Python, ported line by line to C++. Limitation: an object pushed along the floor is connected "
        "to the floor and is not added. Tuning disclosure: developed on placing_box.")

    # 9 fix 3 -------------------------------------------------------------------------------------------
    s = new()
    title(s, "Fix 3: hunting the rare crashes", "Bigger masks made latent memory errors visible; we traced them one by one")
    flow = [("v3", "4 segfaults in 65 runs after the mask fix", RED),
            ("F8, F9", "Code review: empty cluster indexed, unchecked depth read", AMBER),
            ("F10", "Crash reporter prints a backtrace from inside the run", SLATE),
            ("F11", "Backtrace pointed to a divide-by-zero in Sim3Solver: guard it", GREEN)]
    for i, (k, b_, c) in enumerate(flow):
        x = 0.6 + i * 3.1
        rect(s, x, 2.3, 2.8, 2.5, PALE, name=f"Step{i + 1}")
        badge(s, x + 0.25, 2.5, str(i + 1), c)
        text(s, x + 0.25, 3.15, 2.3, 0.45, k, size=20, bold=True, font=HEAD)
        text(s, x + 0.25, 3.7, 2.3, 1.4, b_, size=14, color=SLATE)
        if i < len(flow) - 1:
            a = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x + 2.83), Inches(3.6), Inches(0.24), Inches(0.3))
            a.fill.solid(); a.fill.fore_color.rgb = MUTED; a.line.fill.background()
    text(s, 0.6, 5.3, 12.1, 0.9, [[("Lesson: ", {"bold": True}),
                                   ("rare crashes need many runs to see and a crash reporter to explain; a debugger "
                                    "run of 10 attempts never reproduced them.", {})]], size=16)
    s.notes_slide.notes_text_frame.text = (
        "The same NaN abort happened once in the baseline too (moving_box2), so F11 fixes an original bug, not one "
        "we introduced.")

    # 10 results ----------------------------------------------------------------------------------------
    s = new()
    title(s, "Result: far fewer failures, accuracy kept", "Same 13 sequences x 5 runs for every version")
    sysl = [("baseline", "Baseline"), ("improved_v2", "v2"), ("improved_v3", "v3"), (final, "Final")]
    cd = CategoryChartData()
    cd.categories = [l for _, l in sysl]
    cd.add_series("Crashed runs", [tot[k][1] for k, _ in sysl])
    cd.add_series("Catastrophic runs (ATE > 10 cm)", [tot[k][2] for k, _ in sysl])
    ch = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.6), Inches(1.85), Inches(6.6), Inches(4.9), cd).chart
    style_chart(ch, [RED, AMBER], val_title="runs out of 65")
    fc, fk = tot[final][1], tot[final][2]
    stat(s, 7.8, 1.95, 4.9, f"{tot['baseline'][1]} → {fc}", "crashed runs out of 65", GREEN if fc == 0 else AMBER)
    stat(s, 7.8, 3.55, 4.9, f"{tot['baseline'][2]} → {fk}", "catastrophic runs (ATE > 10 cm)", GREEN)
    stat(s, 7.8, 5.15, 4.9, f"+{worst_delta:.2f} cm", "largest increase in mean ATE on the 11 other sequences", INK)
    s.notes_slide.notes_text_frame.text = (
        "v2 is the recovery fix, v3 adds the attached-object mask, Final adds the memory and NaN fixes. "
        "The remaining crashes share one new backtrace (keyframe bookkeeping, likely a freed temporary map point); "
        "we report it as open rather than claim crash-free. Per-run numbers are in the report.")

    # 11 placing box ------------------------------------------------------------------------------------
    s = new()
    title(s, f"Carried box: {b_pl['mean']:.1f} cm → {f_pl['mean']:.1f} cm ATE",
          "Per-frame error of all 5 runs, baseline vs final")
    picture(s, FIG / "placing_error_timeline.png", 0.6, 1.85, 8.4, 4.9, "PlacingTimeline")
    stat(s, 9.4, 2.0, 3.3, f"{b_pl['mean']:.1f} ± {b_pl['std']:.1f}", "baseline ATE (cm)", RED, big_size=40)
    stat(s, 9.4, 3.7, 3.3, f"{f_pl['mean']:.1f} ± {f_pl['std']:.1f}", "final ATE (cm)", GREEN, big_size=40)
    text(s, 9.4, 5.4, 3.3, 1.3, "One wrong jump while the box passes shifts the whole rest of the trajectory.",
         size=14, color=SLATE)
    s.notes_slide.notes_text_frame.text = (
        "Baseline runs agree until frame 245; the bad ones then jump 10-40 cm while the true camera moves under "
        "half a centimetre per frame. Final shows only a short spike.")

    # 12 AR layer ---------------------------------------------------------------------------------------
    s = new()
    title(s, "AR layer: occlusion, lighting and a steady object", "Python renderer on the SLAM pose; registration measured against ground truth")
    picture(s, FIG / "ar_occlusion_stills.jpg", 0.6, 1.85, 7.4, 4.3, "ARStills")
    text(s, 0.6, 6.2, 7.4, 0.4, "Left: naive overlay. Right: depth-tested occlusion, lighting and contact shadow.",
         size=11, color=MUTED, align=PP_ALIGN.CENTER)
    st, xyz = AR.get("fr3/walking_static"), AR.get("fr3/walking_xyz")
    rj, rja = AR.get("fr3/walking_rpy"), ARabs.get("fr3/walking_rpy")
    stat(s, 8.5, 1.95, 4.2, f"{st[0]:.1f}-{xyz[0]:.1f} px", "registration error on normal TUM sequences", GREEN,
         big_size=36)
    stat(s, 8.5, 3.5, 4.2, f"{rj[1]:.0f} → {rja[1]:.0f} px", "jitter on walking_rpy with the jump absorber",
         INK, big_size=36)
    text(s, 8.5, 5.05, 4.2, 1.6, [[("Negative result: ", {"bold": True, "color": RED}),
                                   ("One-Euro smoothing only added lag (xyz 4.0 → 14.4 px at 1 Hz), so it is "
                                    "off by default.", {})]], size=14, color=SLATE)
    s.notes_slide.notes_text_frame.text = (
        "A 20 cm cube is anchored at the image centre and projected with the SLAM pose and with ground truth. "
        "Bonn is excluded because its ground truth itself jumps up to 64 cm per frame. The renderer takes about "
        "118 ms per frame, so it is an offline tool, not a real-time renderer.")

    # 13 demo -------------------------------------------------------------------------------------------
    s = new(dark=True)
    text(s, 0.9, 0.9, 11.5, 0.9, "Demo: our working AR app", size=36, font=HEAD, bold=True, color=WHITE)
    demos = [("1", "Live: both trackers running now", "fast rotation: the original aborts at frame 160, ours recovers"),
             ("2", "Live: carried box", "the original is dragged by the box or crashes; the object stays put with ours"),
             ("3", "AR occlusion, lighting, shadow", "toggle each effect while it plays"),
             ("4", "Live phone camera (S23)", "monocular depth on the laptop GPU: walk in front of the object")]
    for i, (k, a, b_) in enumerate(demos):
        y = 2.1 + i * 1.05
        badge(s, 0.9, y, k, AMBER)
        text(s, 1.6, y - 0.05, 10.5, 0.45, a, size=22, bold=True, color=WHITE)
        text(s, 1.6, y + 0.45, 10.5, 0.45, b_, size=16, color=RGBColor(0xC9, 0xD2, 0xD8))
    text(s, 0.9, 6.35, 11.5, 0.4, "Interactive app: python ar_viewer/demo_app.py  |  both SLAM builds run live on this laptop's CPU; recorded runs as backup",
         size=14, color=RGBColor(0xA9, 0xB4, 0xBC))
    s.notes_slide.notes_text_frame.text = (
        "Switch to the demo app (keys 1-4). Scenarios 1-3 replay the evaluation runs with the AR rendered live; "
        "scenario 4 is the phone camera with Depth Anything depth. The camera must stay still there: no depth sensor, "
        "so no tracking. See docs/demo_script.md.")

    # 14 limitations ------------------------------------------------------------------------------------
    s = new()
    title(s, "Limitations and what we learned")
    left = ["• One crash type remains (2 of 65 runs): a freed map point in keyframe bookkeeping, cause not confirmed",
            "• Objects must touch a detected person: a box pushed on the floor or a balloon is not masked",
            "• Expansion was developed on the sequence it fixes; other 12 only show it does no harm",
            "• Still needs a depth sensor: monocular depth (Depth Anything V2-S) costs ~0.3 s per frame here",
            "• Python AR renderer is offline-speed (~118 ms/frame)"]
    right = ["• Averages hide failures: report every run, crashes and outliers",
             "• Most failures were engineering bugs, not missing models",
             "• A small geometric rule fixed what a bigger detector would not",
             "• Smoothing is not free: lag can cost more than jitter"]
    rect(s, 0.6, 1.5, 5.9, 4.9, PALE, name="LimitsCard")
    rect(s, 6.85, 1.5, 5.9, 4.9, PALE, name="LessonsCard")
    text(s, 0.9, 1.7, 5.3, 0.5, "Limitations", size=20, bold=True, color=RED, font=HEAD)
    text(s, 7.15, 1.7, 5.3, 0.5, "Insights", size=20, bold=True, color=GREEN, font=HEAD)
    text(s, 0.9, 2.4, 5.3, 3.9, left, size=15, space=10, color=INK)
    text(s, 7.15, 2.4, 5.3, 3.9, right, size=17, space=14, color=INK)
    s.notes_slide.notes_text_frame.text = (
        "The walking_rpy ATE of the improved system is higher than the baseline's one surviving run because it now "
        "includes the hard 40 frames the baseline never reports.")

    # 15 conclusion -------------------------------------------------------------------------------------
    s = new(dark=True)
    text(s, 0.9, 0.9, 11.5, 0.9, "Conclusion", size=36, font=HEAD, bold=True, color=WHITE)
    concl = [f"NGD-SLAM is accurate on a CPU, but {tot['baseline'][1]} of 65 runs crashed and "
             f"{tot['baseline'][2]} failed badly",
             f"Root-cause fixes: {fc} crashes, {fk} catastrophic runs, same accuracy elsewhere",
             "An AR layer with occlusion and lighting, evaluated in pixels against ground truth"]
    for i, c in enumerate(concl):
        y = 2.2 + i * 1.05
        badge(s, 0.9, y, str(i + 1), GREEN)
        text(s, 1.6, y + 0.05, 10.8, 0.9, c, size=20, color=WHITE)
    text(s, 0.9, 5.5, 11.5, 0.4, "Future work", size=18, bold=True, color=AMBER)
    text(s, 0.9, 5.95, 11.5, 0.8, "Motion segmentation for objects that move on their own  |  tracking on monocular depth "
         "for phones  |  GPU renderer for live AR", size=15, color=RGBColor(0xC9, 0xD2, 0xD8))
    s.notes_slide.notes_text_frame.text = "Thank you. Code, data links and every run's log are in the submission."

    out = HERE / "presentation.pptx"
    prs.save(out)
    print("wrote", out, "slides:", n, "| final:", final, "| AR system:", ar_sys)


if __name__ == "__main__":
    main()
