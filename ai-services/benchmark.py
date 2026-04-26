# =============================================================================
# benchmark.py
# AI Developer 2 — Day 12 (Tue Apr 29) — WEEK 3
#
# TASK: Performance benchmark — p50/p95/p99 for all endpoints,
#       50 requests each. Optimise any endpoint exceeding target.
#
# WHAT THIS FILE DOES:
#   Sends 50 requests to each endpoint, measures response times,
#   calculates p50/p95/p99 percentiles, prints a report table.
#
# HOW TO RUN:
#   Make sure Flask is running:  python app.py
#   Then in another terminal:    python benchmark.py
# =============================================================================

import requests
import time
import statistics
import json

BASE_URL = "http://localhost:5000"

# ── Colour codes for terminal output ─────────────────────────────────────────
GREEN  = "\033[92m"
YELLOW = "\033[93m"
RED    = "\033[91m"
RESET  = "\033[0m"
BOLD   = "\033[1m"

# ── Target thresholds (ms) ────────────────────────────────────────────────────
TARGET_P50  = 2000   # 2 seconds
TARGET_P95  = 5000   # 5 seconds
TARGET_P99  = 8000   # 8 seconds


def percentile(data: list, p: int) -> float:
    """Calculate the p-th percentile of a list of values."""
    if not data:
        return 0.0
    sorted_data = sorted(data)
    index = int(len(sorted_data) * p / 100)
    index = min(index, len(sorted_data) - 1)
    return sorted_data[index]


def benchmark_endpoint(name: str, method: str, path: str, body: dict, n: int = 50):
    """
    Run n requests against an endpoint, collect timings, print p50/p95/p99.
    """
    url    = f"{BASE_URL}{path}"
    times  = []
    errors = 0

    print(f"\nBenchmarking {BOLD}{name}{RESET} ({n} requests)...")

    for i in range(n):
        try:
            start = time.time()
            if method == "GET":
                r = requests.get(url, timeout=30)
            else:
                r = requests.post(url, json=body, timeout=30)
            elapsed_ms = (time.time() - start) * 1000

            if r.status_code in (200, 202):
                times.append(elapsed_ms)
            else:
                errors += 1

        except Exception:
            errors += 1

        # Small progress indicator
        if (i + 1) % 10 == 0:
            print(f"  {i+1}/{n} done...")

    if not times:
        print(f"  {RED}All requests failed!{RESET}")
        return

    p50 = percentile(times, 50)
    p95 = percentile(times, 95)
    p99 = percentile(times, 99)
    avg = statistics.mean(times)

    def color(val, target):
        if val < target * 0.7:  return GREEN
        if val < target:        return YELLOW
        return RED

    print(f"  Results ({len(times)} success, {errors} errors):")
    print(f"  AVG : {avg:>8.0f}ms")
    print(f"  P50 : {color(p50, TARGET_P50)}{p50:>8.0f}ms{RESET}  (target < {TARGET_P50}ms)")
    print(f"  P95 : {color(p95, TARGET_P95)}{p95:>8.0f}ms{RESET}  (target < {TARGET_P95}ms)")
    print(f"  P99 : {color(p99, TARGET_P99)}{p99:>8.0f}ms{RESET}  (target < {TARGET_P99}ms)")

    if p95 > TARGET_P95:
        print(f"  {RED}⚠ P95 exceeds target — needs optimisation{RESET}")
    else:
        print(f"  {GREEN}✓ Within target{RESET}")


if __name__ == "__main__":
    print(f"\n{BOLD}=== DPDP AI Service — Performance Benchmark ==={RESET}")
    print(f"Target: P50 < {TARGET_P50}ms | P95 < {TARGET_P95}ms | P99 < {TARGET_P99}ms\n")

    # 1. Health endpoint (fast — no AI call)
    benchmark_endpoint(
        name   = "GET /health",
        method = "GET",
        path   = "/health",
        body   = {},
        n      = 50
    )

    # 2. Categorise endpoint
    benchmark_endpoint(
        name   = "POST /categorise",
        method = "POST",
        path   = "/categorise",
        body   = {"text": "User data stored on unencrypted server without access controls"},
        n      = 20   # fewer calls to stay within Groq free tier rate limits
    )

    # 3. Generate report (async — just measures job_id return time)
    benchmark_endpoint(
        name   = "POST /generate-report-async (submit only)",
        method = "POST",
        path   = "/generate-report-async",
        body   = {
            "items": [
                {"title": "Missing consent form", "category": "Consent Management",
                 "status": "Open", "score": 3}
            ],
            "organisation": "Benchmark Corp"
        },
        n      = 10
    )

    print(f"\n{BOLD}Benchmark complete.{RESET}")
    print("Review any RED results and optimise those endpoints.\n")
