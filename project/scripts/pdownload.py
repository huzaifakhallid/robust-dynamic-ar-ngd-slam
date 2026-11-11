"""Parallel, resumable HTTP downloader (stdlib only).

The TUM and Bonn dataset servers are slow per connection but fast in aggregate,
so the file is split into small chunks fetched by several worker threads.
Finished chunks are kept on disk, so an interrupted download resumes.

Usage: python pdownload.py URL OUTPUT_FILE [--workers 8] [--chunk-mb 8]
"""
import argparse
import os
import queue
import sys
import threading
import time
import urllib.request

UA = {"User-Agent": "dataset-downloader/1.0"}


def content_length(url, attempts=30):
    """HEAD request for the file size, retried through network outages."""
    for k in range(attempts):
        try:
            req = urllib.request.Request(url, method="HEAD", headers=UA)
            with urllib.request.urlopen(req, timeout=60) as r:
                return int(r.headers["Content-Length"])
        except Exception:
            if k == attempts - 1:
                raise
            time.sleep(min(10 * (k + 1), 60))


def fetch_chunk(url, start, end, path, timeout=30):
    """Download bytes [start, end] into path. Raises on failure or short read."""
    expected = end - start + 1
    req = urllib.request.Request(url, headers={**UA, "Range": f"bytes={start}-{end}"})
    tmp = path + ".tmp"
    with urllib.request.urlopen(req, timeout=timeout) as r, open(tmp, "wb") as f:
        if r.status != 206:
            raise RuntimeError(f"server ignored Range (HTTP {r.status})")
        while True:
            buf = r.read(1 << 16)
            if not buf:
                break
            f.write(buf)
    if os.path.getsize(tmp) != expected:
        raise RuntimeError("short read")
    os.replace(tmp, path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("output")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--chunk-mb", type=int, default=8)
    a = ap.parse_args()

    size = content_length(a.url)
    chunk = a.chunk_mb << 20
    parts_dir = a.output + ".parts"
    os.makedirs(parts_dir, exist_ok=True)
    ranges = [(i, s, min(s + chunk, size) - 1) for i, s in enumerate(range(0, size, chunk))]

    def part_path(i):
        return os.path.join(parts_dir, f"{i:05d}")

    todo = queue.Queue()
    for i, s, e in ranges:
        p = part_path(i)
        if not (os.path.exists(p) and os.path.getsize(p) == e - s + 1):
            todo.put((i, s, e, 0))

    done_bytes = [sum(os.path.getsize(part_path(i)) for i, _, _ in ranges if os.path.exists(part_path(i)))]
    lock = threading.Lock()
    failed = []

    def worker():
        while True:
            try:
                i, s, e, tries = todo.get_nowait()
            except queue.Empty:
                return
            try:
                fetch_chunk(a.url, s, e, part_path(i))
                with lock:
                    done_bytes[0] += e - s + 1
            except Exception as ex:  # slow/broken connection or network outage: back off, requeue
                if tries < 40:
                    time.sleep(min(5 * (tries + 1), 60))
                    todo.put((i, s, e, tries + 1))
                else:
                    failed.append((i, str(ex)))

    threads = [threading.Thread(target=worker, daemon=True) for _ in range(a.workers)]
    t0 = time.time()
    start_bytes = done_bytes[0]
    for t in threads:
        t.start()
    while any(t.is_alive() for t in threads):
        time.sleep(10)
        rate = (done_bytes[0] - start_bytes) / max(time.time() - t0, 1e-6)
        print(f"  {os.path.basename(a.output)}: {done_bytes[0] / 2**20:.0f}/{size / 2**20:.0f} MB "
              f"({rate / 2**20:.2f} MB/s)", flush=True)
    if failed:
        sys.exit(f"FAILED chunks: {failed[:5]}")

    with open(a.output + ".tmp", "wb") as out:
        for i, _, _ in ranges:
            with open(part_path(i), "rb") as f:
                out.write(f.read())
    if os.path.getsize(a.output + ".tmp") != size:
        sys.exit("assembled file has wrong size")
    os.replace(a.output + ".tmp", a.output)
    for i, _, _ in ranges:
        os.remove(part_path(i))
    os.rmdir(parts_dir)
    print(f"  OK {a.output} ({size / 2**20:.0f} MB in {time.time() - t0:.0f}s)")


if __name__ == "__main__":
    main()
