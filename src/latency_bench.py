"""
CPU Inference & Forensic-Export Latency Benchmark (Day 2 — v2.2.0)
==================================================================
Measures realistic single-event and micro-batch CPU latency (p50/p95/p99 ms)
and throughput (tx/sec) for:
  1. Strict timestamp-batched feature extraction (`extract_temporal_edge_features`)
  2. `HGB_Full` scoring (batch=1 inline vs. batch=256 micro-batch)
  3. `RF_Full` scoring (batch=1 inline vs. batch=256 micro-batch)
  4. Sequential SHA-256 hash-chain append (`build_hash_chain`)

NOTE: Measures Python/scikit-learn reference-prototype latency on local CPU —
NOT production C++/ONNX/JVM payment-switch SLA guarantees.
"""

from __future__ import annotations

import json
import os
import platform
import sys
import time
from pathlib import Path
from typing import Dict, List

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier

from .features import ALL_FEATURES, extract_temporal_edge_features
from .forensic_export import build_hash_chain


def _pct_summary(latencies_ms: List[float], batch_size: int = 1) -> Dict[str, float]:
    arr = np.asarray(latencies_ms, dtype=np.float64)
    per_tx_ms = arr / float(batch_size)
    total_s = float(arr.sum()) / 1000.0
    total_tx = len(arr) * batch_size
    return {
        "runs": len(arr),
        "batch_size": batch_size,
        "p50_ms_per_tx": round(float(np.percentile(per_tx_ms, 50)), 4),
        "p95_ms_per_tx": round(float(np.percentile(per_tx_ms, 95)), 4),
        "p99_ms_per_tx": round(float(np.percentile(per_tx_ms, 99)), 4),
        "mean_ms_per_tx": round(float(per_tx_ms.mean()), 4),
        "throughput_tx_per_sec": round(float(total_tx / max(total_s, 1e-9)), 1),
    }


def _build_synthetic_slice(n_rows: int, seed: int = 42):
    rng = np.random.default_rng(seed)
    n_acc = 400
    acc_ids = [f"A{i:04d}" for i in range(n_acc)]
    accounts = pd.DataFrame(
        {
            "account_id": acc_ids,
            "bank_id": [f"BANK_{chr(65 + (i % 6))}" for i in range(n_acc)],
            "archetype": "user",
            "account_age_days": rng.integers(15, 2200, size=n_acc),
        }
    )
    ts = np.sort(rng.integers(0, 86400 * 3, size=n_rows))
    src = rng.choice(acc_ids, size=n_rows)
    dst = rng.choice(acc_ids, size=n_rows)
    tx = pd.DataFrame(
        {
            "tx_id": [f"T{i:07d}" for i in range(n_rows)],
            "timestamp": ts,
            "day": (ts // 86400) + 1,
            "src": src,
            "dst": dst,
            "src_bank": "BANK_A",
            "dst_bank": "BANK_B",
            "cross_bank": rng.integers(0, 2, size=n_rows),
            "amount": np.round(rng.lognormal(6.5, 1.0, size=n_rows), 2),
            "channel": rng.choice(["UPI_P2P", "UPI_MERCHANT"], size=n_rows),
            "scenario": "benign",
            "case_id": "BENCH",
            "role_src": 0,
            "role_dst": 0,
            "is_fraud_edge": (rng.random(n_rows) < 0.02).astype(int),
            "hop_num": 0,
            "is_cashout": 0,
        }
    )
    return accounts, tx


def run_latency_benchmark(
    n_rows: int = 8000,
    single_iters: int = 200,
    batch_iters: int = 40,
    batch_size: int = 256,
    seed: int = 42,
) -> dict:
    accounts, tx = _build_synthetic_slice(n_rows=n_rows, seed=seed)

    # 1. Measure feature extraction (amortized per transaction across 3 runs)
    feat_lat_ms: List[float] = []
    feat_df = None
    for _ in range(3):
        t0 = time.perf_counter_ns()
        feat_df = extract_temporal_edge_features(tx, accounts)
        t1 = time.perf_counter_ns()
        feat_lat_ms.append((t1 - t0) / 1e6)
    assert feat_df is not None

    X = feat_df[ALL_FEATURES].to_numpy(np.float64)
    y = feat_df["is_fraud_edge"].to_numpy(np.int64)

    # 2. Fit reference models matching eval_v2 hyperparameters
    hgb = HistGradientBoostingClassifier(
        max_iter=180, max_depth=7, learning_rate=0.06, class_weight="balanced", random_state=seed
    )
    rf = RandomForestClassifier(
        n_estimators=160, max_depth=14, min_samples_leaf=2, class_weight="balanced_subsample", n_jobs=1, random_state=seed
    )
    hgb.fit(X, y)
    rf.fit(X, y)

    def bench_model(mdl) -> Dict[str, dict]:
        # Warmup
        _ = mdl.predict_proba(X[:batch_size])
        single_ms: List[float] = []
        for i in range(single_iters):
            row = X[i % len(X) : (i % len(X)) + 1]
            t0 = time.perf_counter_ns()
            _ = mdl.predict_proba(row)
            t1 = time.perf_counter_ns()
            single_ms.append((t1 - t0) / 1e6)

        batch_ms: List[float] = []
        for i in range(batch_iters):
            start = (i * 37) % max(1, len(X) - batch_size)
            chunk = X[start : start + batch_size]
            t0 = time.perf_counter_ns()
            _ = mdl.predict_proba(chunk)
            t1 = time.perf_counter_ns()
            batch_ms.append((t1 - t0) / 1e6)

        return {
            "inline_batch1": _pct_summary(single_ms, batch_size=1),
            f"microbatch_{batch_size}": _pct_summary(batch_ms, batch_size=batch_size),
        }

    # 3. Hash-chain forensic packet append latency
    events = [{"tx_id": f"TX{i}", "amount_inr": 1250.50, "src": "A0001", "dst": "A0002"} for i in range(500)]
    hash_ms: List[float] = []
    for _ in range(5):
        t0 = time.perf_counter_ns()
        _chain, _head = build_hash_chain(events)
        t1 = time.perf_counter_ns()
        hash_ms.append((t1 - t0) / 1e6)

    return {
        "version": "v2.2.0",
        "disclaimer": "Python/scikit-learn CPU prototype latency only; not a production switch SLA.",
        "environment": {
            "python": sys.version.split()[0],
            "platform": platform.platform(),
            "processor": platform.processor() or "unknown",
            "logical_cpus": os.cpu_count(),
        },
        "feature_extraction": _pct_summary(feat_lat_ms, batch_size=n_rows),
        "models": {
            "HGB_Full": bench_model(hgb),
            "RF_Full_single_thread": bench_model(rf),
        },
        "sha256_hash_chain_export": _pct_summary(hash_ms, batch_size=len(events)),
    }


def main() -> None:
    os.environ.setdefault("LOKY_MAX_CPU_COUNT", str(os.cpu_count() or 1))
    res = run_latency_benchmark()
    out_dir = Path("outputs/v2_2")
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "latency_bench.json").write_text(json.dumps(res, indent=2), encoding="utf-8")

    fe = res["feature_extraction"]
    h1 = res["models"]["HGB_Full"]["inline_batch1"]
    hb = res["models"]["HGB_Full"]["microbatch_256"]
    r1 = res["models"]["RF_Full_single_thread"]["inline_batch1"]
    rb = res["models"]["RF_Full_single_thread"]["microbatch_256"]
    hc = res["sha256_hash_chain_export"]

    md = "\n".join(
        [
            "# CPU Latency Benchmark (Day 2 — v2.2.0)",
            "",
            f"> **Environment:** Python `{res['environment']['python']}`, `{res['environment']['logical_cpus']}` logical CPUs (`{res['environment']['platform']}`)  ",
            f"> **Scope:** {res['disclaimer']}",
            "",
            "| Stage | Batch | p50 (ms/tx) | p95 (ms/tx) | p99 (ms/tx) | Throughput (tx/s) |",
            "| :--- | :---: | :---: | :---: | :---: | :---: |",
            f"| Feature Extraction (strict `< t` batch) | {fe['batch_size']} | {fe['p50_ms_per_tx']:.4f} | {fe['p95_ms_per_tx']:.4f} | {fe['p99_ms_per_tx']:.4f} | {fe['throughput_tx_per_sec']:.1f} |",
            f"| `HGB_Full` (inline) | 1 | {h1['p50_ms_per_tx']:.4f} | {h1['p95_ms_per_tx']:.4f} | {h1['p99_ms_per_tx']:.4f} | {h1['throughput_tx_per_sec']:.1f} |",
            f"| `HGB_Full` (micro-batch) | 256 | {hb['p50_ms_per_tx']:.4f} | {hb['p95_ms_per_tx']:.4f} | {hb['p99_ms_per_tx']:.4f} | {hb['throughput_tx_per_sec']:.1f} |",
            f"| `RF_Full` (inline, 1 thread) | 1 | {r1['p50_ms_per_tx']:.4f} | {r1['p95_ms_per_tx']:.4f} | {r1['p99_ms_per_tx']:.4f} | {r1['throughput_tx_per_sec']:.1f} |",
            f"| `RF_Full` (micro-batch, 1 thread) | 256 | {rb['p50_ms_per_tx']:.4f} | {rb['p95_ms_per_tx']:.4f} | {rb['p99_ms_per_tx']:.4f} | {rb['throughput_tx_per_sec']:.1f} |",
            f"| SHA-256 Hash-Chain Export | {hc['batch_size']} | {hc['p50_ms_per_tx']:.4f} | {hc['p95_ms_per_tx']:.4f} | {hc['p99_ms_per_tx']:.4f} | {hc['throughput_tx_per_sec']:.1f} |",
            "",
        ]
    )
    (out_dir / "latency_summary.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
