"""Build the report PDF: fill report_template.html from the result files, then print with Edge.

Every number in a table comes from results/ (no hand-typed results), so the PDF cannot drift from the
measurements. Hand-written discussion that depends on final numbers lives in docs/report/parts/*.html.

Usage: python docs/report/build_report.py [final_system=improved_v3_2]
Output: docs/report/report.html, docs/report/report.pdf
"""
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "eval"))
from compare_systems import system_stats, CATASTROPHIC_M  # noqa: E402
from summarize_runs import PAPER, SHORT  # noqa: E402

EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"


def md_table_to_html(md, caption):
    lines = [l for l in md.splitlines() if l.startswith("|")]
    head = [c.strip() for c in lines[0].strip("|").split("|")]
    rows = [[c.strip() for c in l.strip("|").split("|")] for l in lines[2:]]
    bold = lambda c: re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", c)
    h = "<table><tr>" + "".join(f"<th>{bold(c)}</th>" for c in head) + "</tr>"
    for r in rows:
        h += "<tr>" + "".join(f"<td{' class=l' if i == 0 else ''}>{bold(c)}</td>" for i, c in enumerate(r)) + "</tr>"
    return h + f"</table><div class='cap'>{caption}</div>"


def stats(system):
    st = system_stats(system)
    out = {}
    for seq, runs in st.items():
        ok = [r["ate"] for r in runs if r["ok"] and r["ate"] is not None]
        out[seq] = dict(n=len(runs), crash=len(runs) - len([r for r in runs if r["ok"]]),
                        cat=sum(a > CATASTROPHIC_M for a in ok),
                        mean=np.mean(ok) * 100 if ok else None, std=np.std(ok) * 100 if ok else None,
                        runs=ok)
    return out


def fmt(c):
    if c["mean"] is None:
        return "&ndash;"
    return f"{c['mean']:.2f} &plusmn; {c['std']:.2f}" if len(c["runs"]) > 1 else f"{c['mean']:.2f}"


def main_table(systems, labels):
    S = {s: stats(s) for s in systems}
    seqs = sorted(set.intersection(*(set(v) for v in S.values())))
    h = "<table class=main><tr><th class=l rowspan=2>Sequence</th><th rowspan=2>Paper</th>"
    h += "".join(f"<th colspan=2>{l}</th>" for l in labels) + "</tr><tr>"
    h += "<th>ATE (cm)</th><th>crash / cat.</th>" * len(systems) + "</tr>"
    tot = {s: [0, 0, 0] for s in systems}
    for q in seqs:
        p = PAPER.get(q)
        h += f"<tr><td class=l>{SHORT(q)}</td><td>{p * 100:.1f}</td>" if p else f"<tr><td class=l>{SHORT(q)}</td><td>n/r</td>"
        for s in systems:
            c = S[s][q]
            tot[s][0] += c["n"]; tot[s][1] += c["crash"]; tot[s][2] += c["cat"]
            cls = " class=bad" if (c["crash"] or c["cat"]) else ""
            h += f"<td>{fmt(c)}</td><td{cls}>{c['crash']} / {c['cat']}</td>"
        h += "</tr>"
    h += "<tr><td class=l><b>Total</b></td><td></td>" + "".join(
        f"<td></td><td><b>{t[1]} / {t[2]}</b> of {t[0]}</td>" for t in tot.values()) + "</tr></table>"
    h += ("<div class='cap'>Table 3. ATE RMSE (cm, mean &plusmn; std over successful runs) and number of crashed / "
          "catastrophic (ATE &gt; 10&nbsp;cm) runs out of 5, for every sequence. Paper = NGD-SLAM [1]; n/r = not reported. "
          "Every individual run is listed in <code>results/comparison_*.md</code>.</div>")
    return h, S, tot


def ablation_table():
    rows = [("baseline", "Baseline NGD-SLAM"), ("improved_v1", "v1: F1&ndash;F5 (crash fix)"),
            ("ablation_hold_only", "v1 + F7 pose hold"), ("ablation_local_only", "v1 + F6 local recovery"),
            ("improved_v2", "v2: v1 + F6 + F7")]
    seq = "rgbd_dataset_freiburg3_walking_rpy"
    h = "<table><tr><th class=l>Configuration</th><th>Crashes</th><th>ATE per run (cm)</th><th>Mean</th><th>Worst</th></tr>"
    for s, label in rows:
        c = stats(s)[seq]
        per = " / ".join(f"{a * 100:.1f}" for a in c["runs"]) + (" / &#10007;" * c["crash"])
        worst = f"{max(c['runs']) * 100:.1f}" if c["runs"] else "&ndash;"
        h += f"<tr><td class=l>{label}</td><td>{c['crash']} / {c['n']}</td><td>{per}</td><td>{fmt(c)}</td><td>{worst}</td></tr>"
    return h + ("</table><div class='cap'>Table 4. Ablation of the tracking-loss recovery on <i>walking_rpy</i> "
                "(5 runs each, &#10007; = crash). All configurations other than the baseline are the improved build "
                "with run-time switches.</div>")


def stress_table():
    f = ROOT / "results" / "baseline" / "stress_summary.txt"
    vals = {}
    for l in f.read_text().splitlines():
        m = re.search(r"walking_xyz(?:__(\w+))? (?:ate_rmse_m=([0-9.]+)|FAILED)", l)
        if m:
            vals[m.group(1) or "clean"] = float(m.group(2)) * 100 if m.group(2) else None
    clean = vals.pop("clean")
    h = "<table><tr><th class=l>Variant (severity 2)</th><th>ATE (cm)</th><th>vs clean</th></tr>"
    h += f"<tr><td class=l>clean</td><td>{clean:.2f}</td><td>&ndash;</td></tr>"
    for k, v in sorted(vals.items(), key=lambda kv: -(kv[1] or 99)):
        h += (f"<tr><td class=l>{k}</td><td>{v:.2f}</td><td>{(v / clean - 1) * 100:+.0f}&nbsp;%</td></tr>" if v is not None
              else f"<tr><td class=l>{k}</td><td colspan=2>crashed (segmentation fault)</td></tr>")
    return h + ("</table><div class='cap'>Table 2. Baseline on the stress-test core set of <i>walking_xyz</i> (one run each). "
                "Run-to-run variation of the clean sequence is &plusmn;2&nbsp;% (1.53 &plusmn; 0.03&nbsp;cm over 5 runs).</div>")


def part(name, default=""):
    p = HERE / "parts" / f"{name}.html"
    return p.read_text(encoding="utf-8").strip() if p.exists() else default


def main():
    final = sys.argv[1] if len(sys.argv) > 1 else "improved_v3_2"
    s = (HERE / "report_template.html").read_text(encoding="utf-8")
    base_md = (ROOT / "results" / "baseline" / "main" / "table.md").read_text(encoding="utf-8")
    table, S, tot = main_table(["baseline", "improved_v2", final], ["Baseline", "v2 (recovery)", "Final"])
    pl, rpy = "rgbd_bonn_placing_nonobstructing_box", "rgbd_dataset_freiburg3_walking_rpy"
    fill = {
        "AUTHORS": part("authors", "[Group member names and roll numbers]"),
        "BASELINE_TABLE": md_table_to_html(base_md, "Table 1. Baseline reproduction: 13 sequences &times; 5 runs (mean &plusmn; std "
                                           "over successful runs). Tracking times were measured with the laptop on battery "
                                           "and are not representative (see &sect;7)."),
        "STRESS_TABLE": stress_table(),
        "MAIN_TABLE": table,
        "MAIN_DISCUSSION": part("main_discussion", "<p>[discussion of the final results]</p>"),
        "ABLATION_TABLE": ablation_table(),
        "AR_TABLE": md_table_to_html((ROOT / "results" / "ar" / "ar_registration.md").read_text(encoding="utf-8"),
                                     "Table 5. AR registration on TUM (pixels; mean &plusmn; std over runs). "
                                     "+absorb = jump absorber; +smooth:Hz = One-Euro filter with that minimum cut-off."),
        "DEPTH_SECTION": part("depth_section"),
        "TIMING_NOTE": part("timing_note", "with the laptop running on battery and are therefore indicative only"),
        "BASE_CRASH": str(tot["baseline"][1]), "FINAL_CRASH": str(tot[final][1]),
        "BASE_CAT": str(tot["baseline"][2]), "FINAL_CAT": str(tot[final][2]),
        "BASE_PLACING": f"{S['baseline'][pl]['mean']:.1f}", "FINAL_PLACING": f"{S[final][pl]['mean']:.1f}",
        "FINAL_RPY": f"{S[final][rpy]['mean']:.2f}",
    }
    for k, v in fill.items():
        s = s.replace("{{" + k + "}}", v)
    left = re.findall(r"\{\{(\w+)\}\}", s)
    if left:
        print("WARNING: unfilled placeholders:", left)
    html = HERE / "report.html"
    html.write_text(s, encoding="utf-8")
    pdf = HERE / "report.pdf"
    subprocess.run([EDGE, "--headless", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={pdf}",
                    html.as_uri()], check=True, capture_output=True, timeout=120)
    print("wrote", pdf, f"({pdf.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
