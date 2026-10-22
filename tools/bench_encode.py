#!/usr/bin/env python3
"""Time Method 0 encoding on a large synthetic input (target >2s).

Bit-exact checks stay on the original corpus. This script only measures speed.
"""
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)

ESP = "./esp"
BENCH_IN = "/tmp/esp_large_bench.bin"
BENCH_OUT = "/tmp/esp_large_bench.esp"
MIN_SECONDS = 2.0
RUNS = 3


def ensure_bench_input():
    if os.path.isfile(BENCH_IN) and os.path.getsize(BENCH_IN) >= 4 * 1024 * 1024:
        return os.path.getsize(BENCH_IN)

    parts = [
        ("corpus/biased.bin", 40),
        ("corpus/records.bin", 8),
        ("corpus/zeros.bin", 8),
        ("corpus/pattern.bin", 4),
        ("corpus/random.bin", 4),
        ("corpus/mixed.bin", 8),
        ("corpus/image24.raw", 4),
    ]
    total = 0
    with open(BENCH_IN, "wb") as out:
        for path, reps in parts:
            with open(path, "rb") as f:
                blob = f.read()
            for _ in range(reps):
                out.write(blob)
                total += len(blob)
    return total


def encode_once():
    t0 = time.perf_counter()
    p = subprocess.run(
        [ESP, "/M0", BENCH_OUT, BENCH_IN],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    dt = time.perf_counter() - t0
    if p.returncode != 0:
        raise SystemExit("encode failed: %s" % p.stderr.decode())
    return dt


def mean(xs):
    return sum(xs) / float(len(xs))


def stdev(xs):
    if len(xs) < 2:
        return 0.0
    m = mean(xs)
    return (sum((x - m) ** 2 for x in xs) / float(len(xs) - 1)) ** 0.5


def main():
    label = sys.argv[1] if len(sys.argv) > 1 else "run"
    if not os.path.isfile(ESP):
        raise SystemExit("missing ./esp")

    size = ensure_bench_input()
    print("=== BENCH %s ===" % label)
    print("input %s  size %d bytes (%.2f MiB)" % (BENCH_IN, size, size / 1048576.0))

    warmup = encode_once()
    print("warmup %.4f" % warmup)

    times = []
    for i in range(RUNS):
        dt = encode_once()
        times.append(dt)
        print("run%d  %.4f" % (i + 1, dt))

    m = mean(times)
    s = stdev(times)
    print("mean  %.4f" % m)
    print("stdev %.4f" % s)
    print("best  %.4f" % min(times))
    if m < MIN_SECONDS:
        print("WARN mean below %.1fs — increase input size" % MIN_SECONDS)
    print("=== END BENCH %s ===" % label)


if __name__ == "__main__":
    main()
