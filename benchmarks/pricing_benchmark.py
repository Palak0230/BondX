"""
BondX High-Throughput Pricing Engine Benchmark Suite.

Compares the simple Reference scalar loop against the Optimized vectorized NumPy
pricing engine across 100, 1,000, 10,000, and 50,000 bonds, recording latency
percentiles, throughput, memory consumption, and numerical parity.
"""

import json
import os
import platform
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import psutil

# Allow running from repository root or benchmarks/ directory
BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.engine.vectorized_pricer import price_batch_optimized, price_batch_reference  # noqa: E402


WORKLOAD_SIZES = [100, 1000, 10000, 50000]


def generate_synthetic_workload(count: int) -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    conventions = ["ACT/ACT_ICMA", "30/360_US", "ACT/365F", "ACT/360", "30E/360"]
    freqs = [1, 2, 4, 12]
    for i in range(count):
        freq = freqs[i % len(freqs)]
        records.append(
            {
                "isin": f"BENCH-{i:06d}",
                "face_value": 100.0 if i % 3 else 1000.0,
                "redemption_value": 100.0 if i % 3 else 1000.0,
                "issue_date": "2026-01-15",
                "settlement_date": "2026-12-05",
                "maturity_date": f"{2028 + (i % 15)}-01-15",
                "coupon_rate": 0.03 + (i % 8) * 0.005,
                "coupon_frequency": freq,
                "coupon_type": "FIXED",
                "market_yield": 0.035 + (i % 10) * 0.004,
                "day_count_convention": conventions[i % len(conventions)],
                "business_day_convention": "MODIFIED_FOLLOWING",
                "payment_calendar": "US_GOVT",
                "amortization_type": "BULLET",
            }
        )
    return records


def measure_mode(records: List[Dict[str, Any]], mode: str) -> Dict[str, Any]:
    fn = price_batch_optimized if mode == "optimized" else price_batch_reference
    proc = psutil.Process(os.getpid())
    rss_before = proc.memory_info().rss / (1024 * 1024)

    t0 = time.perf_counter()
    results = fn(records)
    total_ms = (time.perf_counter() - t0) * 1000.0
    rss_after = proc.memory_info().rss / (1024 * 1024)

    # Measure micro-batch / single-bond latency distribution on a 100-bond sample
    sample_latencies: List[float] = []
    for rec in records[: min(100, len(records))]:
        s0 = time.perf_counter()
        fn([rec])
        sample_latencies.append((time.perf_counter() - s0) * 1000.0)
    sample_latencies.sort()

    p50 = statistics.median(sample_latencies)
    p95 = sample_latencies[min(len(sample_latencies) - 1, int(0.95 * len(sample_latencies)))]
    p99 = sample_latencies[min(len(sample_latencies) - 1, int(0.99 * len(sample_latencies)))]
    throughput = len(records) / max(1e-9, total_ms / 1000.0)

    return {
        "mode": mode,
        "workload_size": len(records),
        "total_time_ms": round(total_ms, 3),
        "throughput_bonds_per_sec": round(throughput, 2),
        "p50_single_ms": round(p50, 4),
        "p95_single_ms": round(p95, 4),
        "p99_single_ms": round(p99, 4),
        "rss_mb": round(rss_after, 2),
        "rss_delta_mb": round(max(0.0, rss_after - rss_before), 2),
        "results": results,
    }


def main() -> None:
    env_info = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "python_version": platform.python_version(),
        "platform": platform.platform(),
        "processor": platform.processor(),
        "cpu_count_logical": os.cpu_count() or 1,
        "ram_total_gb": round(psutil.virtual_memory().total / (1024**3), 2),
    }

    print("=== BondX Pricing Engine Benchmark ===")
    print(json.dumps(env_info, indent=2))
    print()

    report_rows: List[Dict[str, Any]] = []

    for size in WORKLOAD_SIZES:
        records = generate_synthetic_workload(size)
        ref_metrics = measure_mode(records, "reference")
        opt_metrics = measure_mode(records, "optimized")

        # Verify numerical parity between reference and optimized engine
        max_abs_diff = 0.0
        for r_item, o_item in zip(ref_metrics["results"], opt_metrics["results"]):
            assert r_item.status == "SUCCESS" and o_item.status == "SUCCESS"
            diff = abs(float(r_item.dirty_price) - float(o_item.dirty_price))
            if diff > max_abs_diff:
                max_abs_diff = diff

        speedup = ref_metrics["total_time_ms"] / max(1e-9, opt_metrics["total_time_ms"])

        for m in (ref_metrics, opt_metrics):
            row = {k: v for k, v in m.items() if k != "results"}
            row["max_abs_price_diff"] = max_abs_diff
            row["speedup_vs_ref"] = round(speedup, 2) if m["mode"] == "optimized" else 1.0
            report_rows.append(row)

        print(
            f"Workload={size:6d} | Ref={ref_metrics['total_time_ms']:9.2f} ms ({ref_metrics['throughput_bonds_per_sec']:9.1f}/s) "
            f"| Opt={opt_metrics['total_time_ms']:8.2f} ms ({opt_metrics['throughput_bonds_per_sec']:9.1f}/s) "
            f"| Speedup={speedup:5.2f}x | MaxDiff={max_abs_diff:.2e}"
        )

    out_dir = Path(__file__).resolve().parent / "results"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "latest_benchmark.json"
    out_path.write_text(
        json.dumps({"environment": env_info, "runs": report_rows}, indent=2),
        encoding="utf-8",
    )
    print(f"\nSaved benchmark report to {out_path}")


if __name__ == "__main__":
    main()
