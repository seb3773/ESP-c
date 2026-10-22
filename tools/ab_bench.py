#!/usr/bin/env python3
"""Alternating A/B benchmark with CPU-time measurement.

Usage: ab_bench.py <binA> <binB> [rounds]

Both binaries are run alternately on the same large input. The primary metric
is the child user CPU time (resource.RUSAGE_CHILDREN delta), which is far less
sensitive to scheduler/other-process noise than wall-clock time. Rounds are
alternated and pinned to one core to cancel CPU drift.
"""
import os
import resource
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)

BENCH_IN = "/tmp/esp_large_bench.bin"
BENCH_OUT = "/tmp/esp_large_ab.esp"
PIN = ["taskset", "-c", "0"] if os.path.exists("/usr/bin/taskset") else []


def encode(binary):
    r0 = resource.getrusage(resource.RUSAGE_CHILDREN)
    t0 = time.perf_counter()
    p = subprocess.run(
        PIN + [binary, "/M0", BENCH_OUT, BENCH_IN],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    wall = time.perf_counter() - t0
    r1 = resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu = (r1.ru_utime - r0.ru_utime) + (r1.ru_stime - r0.ru_stime)
    if p.returncode != 0:
        raise SystemExit("%s failed: %s" % (binary, p.stderr.decode()))
    return cpu, wall


def mean(xs):
    return sum(xs) / float(len(xs))


def stdev(xs):
    if len(xs) < 2:
        return 0.0
    m = mean(xs)
    return (sum((x - m) ** 2 for x in xs) / float(len(xs) - 1)) ** 0.5


def main():
    if len(sys.argv) < 3:
        raise SystemExit("usage: ab_bench.py <binA> <binB> [rounds]")
    a, b = sys.argv[1], sys.argv[2]
    rounds = int(sys.argv[3]) if len(sys.argv) > 3 else 6
    if not os.path.isfile(BENCH_IN):
        raise SystemExit("missing %s (run bench_encode.py first)" % BENCH_IN)

    encode(a)
    encode(b)

    ca, cb, wa, wb = [], [], [], []
    for i in range(rounds):
        if i % 2 == 0:
            x = encode(a)
            ca.append(x[0])
            wa.append(x[1])
            x = encode(b)
            cb.append(x[0])
            wb.append(x[1])
        else:
            x = encode(b)
            cb.append(x[0])
            wb.append(x[1])
            x = encode(a)
            ca.append(x[0])
            wa.append(x[1])
        print(
            "round%d  cpuA=%.4f cpuB=%.4f | wallA=%.4f wallB=%.4f"
            % (i + 1, ca[-1], cb[-1], wa[-1], wb[-1])
        )

    ma, mb = mean(ca), mean(cb)
    print("CPU  A %s: mean %.4f stdev %.4f" % (a, ma, stdev(ca)))
    print("CPU  B %s: mean %.4f stdev %.4f" % (b, mb, stdev(cb)))
    print("delta CPU A-B = %+.4f s (%.2f%%)" % (ma - mb, 100.0 * (ma - mb) / mb))
    print("delta WALL A-B = %+.4f s (%.2f%%)" % (mean(wa) - mean(wb), 100.0 * (mean(wa) - mean(wb)) / mean(wb)))


if __name__ == "__main__":
    main()
