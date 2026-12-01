#!/usr/bin/env bash
# Measure SpecTrace on this machine (run on the target laptop, e.g. WSL2).
# Prints machine info, test result, evaluation table and per-check latency.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=${PY:-python3}
echo "== machine"; uname -srm; $PY --version
(grep -m1 "model name" /proc/cpuinfo 2>/dev/null || sysctl -n machdep.cpu.brand_string 2>/dev/null || true)
(free -h 2>/dev/null | head -2 || true)
echo "== tests"; $PY -m pytest -q
echo "== evaluation"; $PY -m spectrace eval --write docs/eval/bench-$(hostname)-$(date +%Y%m%d).md
echo "== latency"
$PY - <<'PY'
import os, resource, statistics, subprocess, sys, time
from spectrace.report import check
spec, sub = "fixtures/spec_rtu.pdf", "fixtures/submittal_A.pdf"
check(spec, sub)  # warm-up
warm = [check(spec, sub)["elapsed_ms"] for _ in range(20)]
cold = []
for _ in range(5):
    t = time.perf_counter()
    subprocess.run([sys.executable, "-m", "spectrace", "check", spec, sub], check=True, capture_output=True)
    cold.append((time.perf_counter() - t) * 1000)
rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
print(f"warm check (in process, 20 runs): median {statistics.median(warm):.0f} ms, max {max(warm):.0f} ms")
print(f"cold CLI run (new process, 5 runs): median {statistics.median(cold):.0f} ms")
print(f"peak RSS of benchmark process: {rss:.0f} MB")
PY
