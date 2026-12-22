# v2.5.0 Hardened Simulator & Fair Evaluation Summary (10 Seeds `42–51`)

> **Simulator Fixes vs. v2.0.0:** `EXT_*` cash-out accounts now receive realistic benign settlement traffic (mean `3989.5` benign inflows/seed; cash-out edges are `33.49%` of fraud edges). Hardened overlap adds `30%` slow layering (`1–4h` dwell), `50%` split cash-outs, and `35%` active user/student accounts in the mule pool.

## 1. Hardened Standard World — 4-Way Feature Ablation (10 Seeds, 95% Bootstrap CI)

| Model | PR-AUC [95% CI] | ROC-AUC [95% CI] | Recall @ 0.1% FPR [95% CI] |
| :--- | :---: | :---: | :---: |
| `RuleHeuristic` | 0.106 ± 0.025 [0.093, 0.122] | 0.923 ± 0.009 [0.918, 0.929] | 0.011 ± 0.008 [0.006, 0.016] |
| `HGB_Flat` | 0.256 ± 0.039 [0.233, 0.280] | 0.962 ± 0.004 [0.959, 0.964] | 0.074 ± 0.025 [0.059, 0.089] |
| `HGB_FlatTemp` | 0.824 ± 0.031 [0.806, 0.843] | 0.992 ± 0.003 [0.990, 0.994] | 0.641 ± 0.072 [0.605, 0.689] |
| `HGB_FlatGraph` | 0.729 ± 0.023 [0.717, 0.744] | 0.991 ± 0.003 [0.989, 0.992] | 0.428 ± 0.045 [0.404, 0.456] |
| `HGB_Full` | 0.879 ± 0.032 [0.860, 0.898] | 0.995 ± 0.002 [0.994, 0.996] | 0.697 ± 0.089 [0.645, 0.750] |
| `RF_Full` | 0.786 ± 0.036 [0.765, 0.807] | 0.994 ± 0.002 [0.993, 0.995] | 0.392 ± 0.099 [0.337, 0.456] |

## 2. Strict No-Cashout-Edge Retrain (`is_cashout == 1` dropped from Train, Val & Test)

| Model | PR-AUC [95% CI] | ROC-AUC [95% CI] | Recall @ 0.1% FPR [95% CI] |
| :--- | :---: | :---: | :---: |
| `HGB_Flat` | 0.233 ± 0.029 [0.216, 0.250] | 0.962 ± 0.005 [0.959, 0.964] | 0.123 ± 0.046 [0.096, 0.151] |
| `HGB_Full` | 0.759 ± 0.033 [0.740, 0.779] | 0.993 ± 0.003 [0.991, 0.994] | 0.523 ± 0.073 [0.482, 0.569] |
| `RF_Full` | 0.647 ± 0.053 [0.618, 0.680] | 0.993 ± 0.003 [0.991, 0.994] | 0.280 ± 0.057 [0.247, 0.313] |

## 3. Hardened Disjoint Synthetic OOD World (10 Seeds)

| Model | PR-AUC [95% CI] | ROC-AUC [95% CI] | Recall @ 0.1% FPR [95% CI] |
| :--- | :---: | :---: | :---: |
| `RuleHeuristic` | 0.060 ± 0.002 [0.059, 0.061] | 0.877 ± 0.007 [0.873, 0.881] | 0.001 ± 0.002 [0.000, 0.002] |
| `HGB_Flat` | 0.260 ± 0.030 [0.243, 0.277] | 0.958 ± 0.003 [0.956, 0.959] | 0.063 ± 0.024 [0.050, 0.078] |
| `HGB_Full` | 0.715 ± 0.047 [0.689, 0.746] | 0.985 ± 0.004 [0.983, 0.987] | 0.511 ± 0.071 [0.468, 0.555] |
| `RF_Full` | 0.667 ± 0.026 [0.654, 0.685] | 0.987 ± 0.002 [0.985, 0.988] | 0.396 ± 0.053 [0.363, 0.428] |

## 4. Fair Same-Timing Policy Comparison @ 0.1% Val FPR (vs. Delayed Blanket Reference)

| Policy | Value Saved % | Sinks Frozen % | Precision | False Alerts/Day | INR Wrongly Held/Day | Benign Acct FPR % | Median Delay (s) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| RuleHeuristic (Real-Time) | 6.86 ± 4.96% | 0.00% | 0.096 | 4.7 | ₹493,964 | 2.57% | 779s |
| HGB_Full Binary (Real-Time) | 80.42 ± 6.84% | 56.65% | 0.883 | 4.8 | ₹87,468 | 2.56% | 255s |
| HGB_Full Smart 3-Role (Real-Time) | 73.80 ± 8.29% | 0.45% | 0.883 | 3.9 | ₹67,364 | 2.03% | 255s |
| Blanket Freeze (Delayed `15 min`) | 90.93 ± 6.25% | 100.00% | — | — | — | — | `15 min` |
| Blanket Freeze (Delayed `30 min`) | 61.98 ± 10.18% | 100.00% | — | — | — | — | `30 min` |
| Blanket Freeze (Delayed `60 min`) | 43.73 ± 9.65% | 100.00% | — | — | — | — | `60 min` |
| Blanket Freeze (Delayed `180 min`) | 26.99 ± 4.49% | 100.00% | — | — | — | — | `180 min` |

## 5. Cross-Bank Blind-Silo Sensitivity (Seeds `42–44`, `HGB_Full`)

| Hidden Cross-Bank Edges | PR-AUC [95% CI] | ROC-AUC [95% CI] |
| :--- | :---: | :---: |
| `drop_0pct_xbank` | 0.867 ± 0.055 [0.828, 0.929] | 0.996 ± 0.002 [0.994, 0.998] |
| `drop_30pct_xbank` | 0.791 ± 0.034 [0.752, 0.813] | 0.992 ± 0.002 [0.990, 0.994] |
| `drop_50pct_xbank` | 0.701 ± 0.032 [0.667, 0.732] | 0.989 ± 0.001 [0.988, 0.990] |
