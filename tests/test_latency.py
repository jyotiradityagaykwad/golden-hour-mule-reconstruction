"""Unit tests for the Day 2 (v2.2.0) CPU latency benchmark module."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.latency_bench import run_latency_benchmark


class TestLatencyBenchmark(unittest.TestCase):
    def test_latency_benchmark_structure_and_bounds(self):
        res = run_latency_benchmark(n_rows=600, single_iters=15, batch_iters=4, batch_size=64, seed=42)
        self.assertEqual(res["version"], "v2.2.0")
        for key in ("feature_extraction", "sha256_hash_chain_export"):
            s = res[key]
            self.assertGreater(s["throughput_tx_per_sec"], 0.0)
            self.assertLessEqual(s["p50_ms_per_tx"], s["p95_ms_per_tx"])
            self.assertLessEqual(s["p95_ms_per_tx"], s["p99_ms_per_tx"])
        for mdl in ("HGB_Full", "RF_Full_single_thread"):
            self.assertIn("inline_batch1", res["models"][mdl])
            self.assertGreater(res["models"][mdl]["inline_batch1"]["throughput_tx_per_sec"], 0.0)


if __name__ == "__main__":
    unittest.main()
