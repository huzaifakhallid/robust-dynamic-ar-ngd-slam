"""Timestamp association for TUM-format RGB-D sequences (TUM and Bonn).

Re-implementation of the matching rule in the TUM RGB-D benchmark tool
`associate.py` (Sturm et al., IROS 2012): greedily pair each RGB stamp with the
closest depth stamp, closest pairs first, if they differ by < max_difference seconds.
"""
import bisect
from pathlib import Path


def read_file_list(path):
    """Read a TUM list file ('timestamp filename ...') -> {timestamp: [fields]}."""
    entries = {}
    for line in Path(path).read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.replace(",", " ").split()
        entries[float(parts[0])] = parts[1:]
    return entries


def associate(first, second, max_difference=0.02):
    """Return sorted [(t_first, t_second)] pairs, closest first, each stamp used at most once."""
    second_sorted = sorted(second)
    candidates = []
    for a in first:  # only compare stamps inside the time window
        i = bisect.bisect_left(second_sorted, a - max_difference)
        for b in second_sorted[i:]:
            if b >= a + max_difference:
                break
            candidates.append((abs(a - b), a, b))
    used_a, used_b, matches = set(), set(), []
    for _, a, b in sorted(candidates):
        if a not in used_a and b not in used_b:
            used_a.add(a)
            used_b.add(b)
            matches.append((a, b))
    return sorted(matches)


def associate_sequence(seq_dir, max_difference=0.02):
    """Associate rgb.txt with depth.txt of a sequence -> [(t_rgb, rgb_file, t_depth, depth_file)]."""
    seq_dir = Path(seq_dir)
    rgb = read_file_list(seq_dir / "rgb.txt")
    depth = read_file_list(seq_dir / "depth.txt")
    # Bonn archives list a few depth frames in depth.txt that are not in the archive: skip them.
    rgb = {t: v for t, v in rgb.items() if (seq_dir / v[0]).exists()}
    depth = {t: v for t, v in depth.items() if (seq_dir / v[0]).exists()}
    return [(a, rgb[a][0], b, depth[b][0]) for a, b in associate(rgb, depth, max_difference)]


def write_associations(rows, out_path):
    with open(out_path, "w", newline="\n") as f:
        for t_rgb, rgb_file, t_d, d_file in rows:
            f.write(f"{t_rgb:.6f} {rgb_file} {t_d:.6f} {d_file}\n")


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="Write associations.txt for a TUM-format sequence")
    ap.add_argument("seq_dir")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    rows = associate_sequence(a.seq_dir)
    out = a.out or str(Path(a.seq_dir) / "associations.txt")
    write_associations(rows, out)
    print(f"{len(rows)} associated frames -> {out}")
