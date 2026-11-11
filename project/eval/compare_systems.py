"""Side-by-side comparison of two (or more) systems over the same sequences.

Reads results/<system>/main/<sequence>/run_<k>/ (same layout as summarize_runs.py) and writes
results/comparison_<A>_vs_<B>.md / .csv with per-sequence crashes, catastrophic runs (ATE > 10 cm),
mean +- std ATE, median ATE, and per-run values (so no run is hidden).

Usage: python eval/compare_systems.py baseline improved_v2 [more systems...]
"""
import csv
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from summarize_runs import ROOT, SHORT, run_stats, PAPER  # noqa: E402

CATASTROPHIC_M = 0.10


def system_stats(system):
    base = ROOT / "results" / system / "main"
    out = {}
    for seq_dir in sorted(p for p in base.iterdir() if p.is_dir()):
        runs = [run_stats(r) for r in sorted(seq_dir.glob("run_*"))]
        if runs:
            out[seq_dir.name] = runs
    return out


def cell(runs):
    ok = [r["ate"] for r in runs if r["ok"] and r["ate"] is not None]
    crashes = len(runs) - len([r for r in runs if r["ok"]])
    cat = sum(a > CATASTROPHIC_M for a in ok)
    return dict(n=len(runs), crashes=crashes, catastrophic=cat,
                mean=np.mean(ok) * 100 if ok else None, std=np.std(ok) * 100 if ok else None,
                median=np.median(ok) * 100 if ok else None,
                per_run=" / ".join(f"{a * 100:.1f}" for a in ok) + (" / ✗" * crashes))


def main():
    systems = sys.argv[1:] or ["baseline", "improved_v2"]
    stats = {s: system_stats(s) for s in systems}
    seqs = sorted(set.intersection(*(set(v) for v in stats.values())))
    md = ["| Sequence | Paper | " + " | ".join(f"{s}: crashes / ATE>10cm / mean±std (median) cm" for s in systems) + " |",
          "|---|---|" + "---|" * len(systems)]
    rows, totals = [], {s: [0, 0, 0] for s in systems}
    for q in seqs:
        cells = {s: cell(stats[s][q]) for s in systems}
        paper = PAPER.get(q)
        parts = []
        for s in systems:
            c = cells[s]
            totals[s][0] += c["n"]; totals[s][1] += c["crashes"]; totals[s][2] += c["catastrophic"]
            m = f"{c['mean']:.2f} ± {c['std']:.2f} ({c['median']:.2f})" if c["mean"] is not None else "-"
            parts.append(f"{c['crashes']} / {c['catastrophic']} / {m}")
            rows.append(dict(sequence=SHORT(q), system=s, **c))
        md.append(f"| {SHORT(q)} | {paper * 100:.1f} |" if paper else f"| {SHORT(q)} | n/r |")
        md[-1] += " " + " | ".join(parts) + " |"
    md.append("| **Total** | | " + " | ".join(f"**{t[1]} crashes, {t[2]} catastrophic / {t[0]} runs**" for t in totals.values()) + " |")
    md.append("\nPer-run ATE (cm), ✗ = crash:\n")
    md += [f"- {r['sequence']} — {r['system']}: {r['per_run']}" for r in rows]
    name = "comparison_" + "_vs_".join(systems)
    (ROOT / "results" / f"{name}.md").write_text("\n".join(md), encoding="utf-8")
    with open(ROOT / "results" / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    print("\n".join(md))


if __name__ == "__main__":
    main()
