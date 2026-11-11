"""Integrity check for the downloaded TUM / Bonn sequences.

For each sequence: rgb.txt / depth.txt entries vs files on disk, every image decodes,
ground truth present, number of associated RGB-D pairs, duration, disk size.
Writes data/dataset_inventory.csv (used in the dataset document).

Usage: python eval/verify_datasets.py
"""
import csv
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "eval"))
from associate import associate_sequence, read_file_list  # noqa: E402


def check(seq):
    rgb, depth = read_file_list(seq / "rgb.txt"), read_file_list(seq / "depth.txt")
    files = [seq / v[0] for v in rgb.values()] + [seq / v[0] for v in depth.values()]
    missing = [f for f in files if not f.exists()]
    with ThreadPoolExecutor(8) as ex:
        bad = [f for f, ok in zip(files, ex.map(lambda f: f.exists() and cv2.imread(str(f), cv2.IMREAD_UNCHANGED) is not None, files)) if not ok]
    gt = read_file_list(seq / "groundtruth.txt") if (seq / "groundtruth.txt").exists() else {}
    pairs = associate_sequence(seq)
    size = sum(f.stat().st_size for f in seq.rglob("*") if f.is_file())
    # "listed_not_in_archive": entries in rgb.txt/depth.txt whose file the published archive does
    # not contain (a property of the Bonn archives). They are excluded from the associations, so
    # they are reported but do not fail the check. Unreadable existing files do fail it.
    unreadable = len(bad) - len(missing)
    return dict(dataset=seq.parent.name, sequence=seq.name, rgb=len(rgb), depth=len(depth),
                pairs=len(pairs), gt_poses=len(gt),
                duration_s=round(max(rgb) - min(rgb), 1) if rgb else 0,
                listed_not_in_archive=len(missing), unreadable=unreadable, size_mb=round(size / 2**20),
                ok=unreadable == 0 and len(gt) > 0 and len(pairs) > 0
                and all((seq / p[1]).exists() and (seq / p[3]).exists() for p in pairs))


def main():
    seqs = sorted(p for d in ("tum", "bonn") for p in (ROOT / "data" / d).iterdir()
                  if p.is_dir() and (p / "rgb.txt").exists())
    rows = []
    for s in seqs:
        r = check(s)
        rows.append(r)
        print(f"{'OK ' if r['ok'] else 'BAD'} {r['sequence']:45s} pairs {r['pairs']:5d}  gt {r['gt_poses']:5d}  "
              f"{r['duration_s']:6.1f}s  listed-not-in-archive {r['listed_not_in_archive']}  "
              f"unreadable {r['unreadable']}  {r['size_mb']} MB")
    with open(ROOT / "data" / "dataset_inventory.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"\n{sum(r['ok'] for r in rows)}/{len(rows)} sequences OK, "
          f"{sum(r['pairs'] for r in rows)} RGB-D pairs, {sum(r['size_mb'] for r in rows) / 1024:.1f} GB")


if __name__ == "__main__":
    main()
