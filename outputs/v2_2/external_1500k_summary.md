# Expanded External Benchmarks — 1.5M-Row Slices (Day 2 — v2.2.0)

> Strict two-phase timestamp-batched features (`< t`) + whole-timestamp-boundary 60/15/25 splits.  
> Raw third-party CSVs are git-ignored (`data/external/*.csv`); checksums below preserve provenance.

- **PaySim `1.5M`** (`PS_20174392719_1491204439457_log_1500k.csv`, `115,655,914` bytes, SHA-256 `d039978e31f352c3`, `CC BY-SA 4.0`):
  - Train: `900,591` rows / `498` pos (steps `1–42`); Val: `224,459` / `994` pos (`43–130`); Test: `374,950` / `116` pos (`131–143`, prev. `0.000309`).
- **IBM AML `HI-Small` `1.5M`** (`HI-Small_Trans_1500k.csv`, `142,723,416` bytes, SHA-256 `92e1f4c0280b8186`, `CDLA-Sharing-1.0`):
  - Train: `899,727` rows / `237` pos (`2022-09-01 00:00–17:35 UTC`, `17.58 h`); Val: `225,237` / `89` pos (`17:36–00:09 UTC`); Test: `375,036` / `559` pos (`2022-09-02 00:10` → `2022-09-09 17:14 UTC`, `7.71 days`, prev. `0.001491`).

## Results (`outputs/v2_2/*.json`)

| Dataset | Model | ROC-AUC | PR-AUC | Lift vs. Test Prev. | Rec @ 0.1% FPR | Rec @ 0.5% FPR |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **PaySim 1.5M** | `HGB_Flat` | 0.8334 | 0.0091 | 29.50× | 0.0000 | **0.2414** |
| **PaySim 1.5M** | `HGB_Full` | **0.8830** | 0.0479 | 154.69× | **0.1121** | 0.2155 |
| **PaySim 1.5M** | **`RF_Full`** | 0.8778 | **0.0631** | **203.80×** | **0.1121** | 0.2155 |
| **IBM AML 1.5M** | `HGB_Flat` | 0.7024 | **0.0149** | **10.03×** | **0.3059** | **0.4132** |
| **IBM AML 1.5M** | **`HGB_Full`** | **0.8857** | 0.0087 | 5.85× | 0.0179 | 0.0322 |
| **IBM AML 1.5M** | `RF_Full` | 0.8825 | 0.0081 | 5.43× | 0.0107 | 0.0304 |

## Key Honest Takeaways
1. **PaySim (`500k → 1.5M`):** Warm rolling graph-temporal history dramatically boosts PR-AUC — `RF_Full` jumps **18×** (`0.0035 → 0.0631`, **`203.8×`** test prevalence, **`6.9×`** flat) and `HGB_Full` jumps **40×** (`0.0012 → 0.0479`), raising Rec@0.1% FPR from `0.0%` (flat) to **`11.2%`**.
2. **IBM AML `HI-Small` (`500k → 1.5M`):** Global ranking jumps sharply (`ROC-AUC` **`0.7024 → 0.8857`** for `HGB_Full`, **`0.8825`** for `RF_Full`), **yet `HGB_Flat` retains higher PR-AUC (`0.0149` vs. `0.0087`) and top-0.1% recall (`30.6%` vs. `1.8%`)**. Multi-day AML layering cycles exceed our `1h / 24h` rapid-hop UPI windows, and train spans `17.58 h` against a `7.71-day` test window — demonstrating where short-window graph features help (rapid payment fraud) versus require longer multi-day windows (slow AML layering).
