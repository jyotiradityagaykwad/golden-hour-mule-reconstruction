# CPU Latency Benchmark (Day 2 — v2.2.0)

> **Environment:** Python `3.11.9`, `12` logical CPUs (`Windows-10-10.0.26300-SP0`)  
> **Scope:** Python/scikit-learn CPU prototype latency only; not a production switch SLA.

| Stage | Batch | p50 (ms/tx) | p95 (ms/tx) | p99 (ms/tx) | Throughput (tx/s) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Feature Extraction (strict `< t` batch) | 8000 | 0.0537 | 0.1633 | 0.1730 | 10761.5 |
| `HGB_Full` (inline) | 1 | 8.0294 | 18.1742 | 41.2632 | 97.7 |
| `HGB_Full` (micro-batch) | 256 | 0.0509 | 0.2445 | 1.3522 | 8277.5 |
| `RF_Full` (inline, 1 thread) | 1 | 4.9859 | 7.8427 | 8.8886 | 195.3 |
| `RF_Full` (micro-batch, 1 thread) | 256 | 0.0354 | 0.0591 | 0.0630 | 25902.8 |
| SHA-256 Hash-Chain Export | 500 | 0.0065 | 0.0075 | 0.0076 | 166099.7 |
