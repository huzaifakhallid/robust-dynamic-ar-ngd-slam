"""Contact sheet: NGD-SLAM's dynamic mask (red) vs the attached-object expansion (green).

Usage: python eval/visualize_expansion.py <seq dir> <mask dir> <out.jpg> <frame> [<frame> ...]
Mask dir holds the masks dumped by scripts/dump_masks.sh (<timestamp>.png).
Also prints the mask coverage over the whole sequence and the time per frame.
"""
import sys
import time
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from improved.masking.attached_objects import expand_mask  # noqa: E402


def overlay(im, m, col):
    o = im.copy()
    o[m > 0] = (0.45 * o[m > 0] + 0.55 * np.array(col)).astype(np.uint8)
    return o


def load(seq, mask_dir, row):
    im = cv2.imread(str(seq / row[1]))
    dep = cv2.imread(str(seq / row[3]), cv2.IMREAD_UNCHANGED).astype(np.float32) / 5000.0
    mp = mask_dir / f"{float(row[0]):.6f}.png"
    m = (cv2.imread(str(mp), 0) > 0).astype(np.uint8) if mp.exists() else np.zeros(dep.shape, np.uint8)
    return im, dep, m


def main():
    seq, mask_dir, out = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
    frames = [int(f) for f in sys.argv[4:]]
    rows = [l.split() for l in open(seq / "associations.txt") if l.strip()]
    tiles = []
    for i in frames:
        im, dep, m = load(seq, mask_dir, rows[i])
        e, dbg = expand_mask(m, dep, return_debug=True)
        a, b = overlay(im, m, (0, 0, 255)), overlay(im, e, (0, 255, 0))
        cv2.putText(a, f"f{i} NGD {m.mean() * 100:.0f}%", (8, 30), 0, 0.9, (0, 255, 255), 2)
        cv2.putText(b, f"expanded {e.mean() * 100:.0f}% (+{dbg['n_accepted']})", (8, 30), 0, 0.9, (0, 255, 255), 2)
        tiles.append(np.vstack([cv2.resize(a, (320, 240)), cv2.resize(b, (320, 240))]))
    per_row = 5
    while len(tiles) % per_row:
        tiles.append(np.zeros_like(tiles[0]))
    sheet = np.vstack([np.hstack(tiles[k:k + per_row]) for k in range(0, len(tiles), per_row)])
    cv2.imwrite(out, sheet, [cv2.IMWRITE_JPEG_QUALITY, 80])

    # whole-sequence statistics (every 3rd frame)
    base, exp, ts = [], [], []
    for row in rows[::3]:
        im, dep, m = load(seq, mask_dir, row)
        t = time.perf_counter()
        e = expand_mask(m, dep)
        ts.append(time.perf_counter() - t)
        base.append(m.mean()); exp.append(e.mean())
    base, exp = np.array(base), np.array(exp)
    print(f"{seq.name}: mean coverage NGD {base.mean() * 100:.1f}% -> expanded {exp.mean() * 100:.1f}%, "
          f"max added {np.max(exp - base) * 100:.1f}% of image, frames with >10% added: {np.mean(exp - base > 0.10) * 100:.1f}%, "
          f"{np.mean(ts) * 1000:.1f} ms/frame (python)")


if __name__ == "__main__":
    main()
