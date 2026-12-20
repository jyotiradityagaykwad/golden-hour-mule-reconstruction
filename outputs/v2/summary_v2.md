# Revision v2 Results Summary (5 Seeds `42–46`, Mean ± Std, Bounded Bootstrap 95% CI)

> **CI Method:** Percentile bootstrap 95% CI (2,000 resamples, seed=42, bounded)  
> **OOD Scope:** Disjoint synthetic shifted-OOD world (same simulator family; NOT external third-party data)

## 1. Standard Test — Fixed Validation-FPR Apples-to-Apples Comparison

| Model | PR-AUC | ROC-AUC | Recall @ 0.1% FPR | Recall @ 0.5% FPR | Recall @ 1.0% FPR |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `RuleHeuristic` | 0.150 ± 0.006 | 0.944 ± 0.005 | 0.021 ± 0.014 | 0.121 ± 0.025 | 0.180 ± 0.015 |
| `LogReg_Flat` | 0.087 ± 0.008 | 0.941 ± 0.003 | 0.004 ± 0.003 | 0.010 ± 0.005 | 0.014 ± 0.006 |
| `RF_Flat` | 0.213 ± 0.036 | 0.963 ± 0.005 | 0.053 ± 0.032 | 0.170 ± 0.018 | 0.283 ± 0.033 |
| `HGB_Flat` | 0.272 ± 0.049 | 0.967 ± 0.005 | 0.086 ± 0.048 | 0.245 ± 0.051 | 0.357 ± 0.064 |
| `RF_Full` | 0.913 ± 0.013 | 0.999 ± 0.001 | 0.626 ± 0.089 | 0.968 ± 0.028 | 0.993 ± 0.004 |
| `HGB_Full` | 0.957 ± 0.014 | 0.997 ± 0.004 | 0.843 ± 0.056 | 0.962 ± 0.027 | 0.987 ± 0.013 |

## 2. Disjoint Synthetic Shifted-OOD World (New Seed, Disjoint IDs, Skewed Banks, Stealth Fraud)

| Model | PR-AUC | ROC-AUC | Recall @ 0.1% FPR | Recall @ 0.5% FPR | Recall @ 1.0% FPR |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `RuleHeuristic` | 0.072 ± 0.003 | 0.883 ± 0.007 | 0.000 ± 0.001 | 0.007 ± 0.005 | 0.015 ± 0.007 |
| `HGB_Flat` | 0.224 ± 0.026 | 0.934 ± 0.013 | 0.075 ± 0.023 | 0.211 ± 0.045 | 0.276 ± 0.049 |
| `RF_Full` | 0.660 ± 0.020 | 0.967 ± 0.009 | 0.298 ± 0.048 | 0.792 ± 0.023 | 0.887 ± 0.018 |
| `HGB_Full` | 0.661 ± 0.022 | 0.936 ± 0.028 | 0.403 ± 0.014 | 0.705 ± 0.021 | 0.823 ± 0.034 |

## 3. Paired Per-Seed Improvement Deltas (Bootstrap 95% CI)

| Setting | Comparison | Mean Δ ± Std | 95% Bootstrap CI |
| :--- | :--- | :---: | :---: |
| Standard | `HGB_Full_minus_HGB_Flat_pr_auc` | +0.6846 ± 0.0449 | [+0.6499, +0.7194] |
| Standard | `HGB_Full_minus_HGB_Flat_rec_fpr01` | +0.7568 ± 0.0589 | [+0.7113, +0.7983] |
| Standard | `HGB_Full_minus_RuleHeuristic_pr_auc` | +0.8068 ± 0.0150 | [+0.7941, +0.8172] |
| Standard | `RF_Full_minus_HGB_Flat_pr_auc` | +0.6409 ± 0.0454 | [+0.6059, +0.6759] |
| Synthetic OOD | `HGB_Full_minus_HGB_Flat_pr_auc` | +0.4371 ± 0.0393 | [+0.4017, +0.4645] |
| Synthetic OOD | `RF_Full_minus_HGB_Flat_pr_auc` | +0.4360 ± 0.0341 | [+0.4092, +0.4626] |
| Synthetic OOD | `HGB_Full_minus_RuleHeuristic_pr_auc` | +0.5892 ± 0.0229 | [+0.5713, +0.6057] |
| Synthetic OOD | `RF_Full_minus_HGB_Full_rec_fpr05` | +0.0865 ± 0.0176 | [+0.0716, +0.0990] |

## 4. 5-Seed Leave-One-Fraud-Type-Out (LOTO) — Unseen Typology Generalization (`HGB_Full`)

| Held-Out Unseen Typology | Mean Fraud Edges | ROC-AUC | PR-AUC (95% CI) | Recall @ 0.5 | Recall @ 0.8 |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `digital_arrest` | 62.2 | 0.999 ± 0.001 | 0.880 ± 0.082 [0.806, 0.925] | 0.870 ± 0.086 | 0.844 ± 0.104 |
| `task_scam` | 61.2 | 0.983 ± 0.016 | 0.617 ± 0.099 [0.543, 0.694] | 0.511 ± 0.055 | 0.465 ± 0.085 |
| `mule_smurfing` | 53.4 | 0.999 ± 0.001 | 0.838 ± 0.047 [0.804, 0.877] | 0.883 ± 0.045 | 0.764 ± 0.048 |
| `wrong_transfer_trap` | 43.2 | 0.998 ± 0.002 | 0.602 ± 0.171 [0.445, 0.717] | 0.613 ± 0.104 | 0.559 ± 0.071 |
| `qr_diversion` | 69.4 | 0.958 ± 0.046 | 0.654 ± 0.029 [0.630, 0.675] | 0.617 ± 0.050 | 0.524 ± 0.049 |

## 5. Timestamp-Only Blanket-Freeze Retention by Complaint Delay

| Complaint Delay | Value Still On-Rail (%) [95% CI] | Innocent Sinks Frozen (%) |
| :--- | :---: | :---: |
| 15 min | 81.09 ± 5.21% [77.11, 85.08] | 100.00% |
| 30 min | 38.61 ± 7.51% [32.92, 44.30] | 100.00% |
| 60 min | 14.68 ± 1.67% [13.47, 16.02] | 100.00% |
| 180 min | 0.00 ± 0.00% [0.00, 0.00] | 100.00% |

## 6. Policy Outcomes @ 0.1% Validation FPR (5-Seed Mean ± Std [95% CI])

| Setting | Binary Saved % | Smart Saved % | Binary Sinks Frozen % | Smart Sinks Frozen % | Case Detect % | Case Intercept % | Median Delay (s) [95% CI] |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Standard | 98.29 ± 1.85% | 95.11 ± 2.54% [93.16, 97.06] | 83.36 ± 6.88% | 0.00 ± 0.00% | 100.00 ± 0.00% | 99.23 ± 1.72% | 54s [14, 105] |
| Synthetic OOD | 74.76 ± 2.18% | 74.76 ± 2.18% [73.07, 76.47] | 0.00 ± 0.00% | 0.00 ± 0.00% | 94.78 ± 3.29% | 73.98 ± 4.75% | 109s [0, 234] |

## 7. Standalone Innocent-Sink Guard Audit (5 Seeds Across 3 Slices)

| Setting | Slice | Valid Seeds | PR-AUC | Brier | Innocent Recall | Innocent Precision | Mule Leak Rate |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| Standard | `overall` | 5 | 1.000 ± 0.001 | 0.005 ± 0.001 | 0.996 ± 0.000 | 0.998 ± 0.001 | 0.159 ± 0.038 |
| Standard | `fraud_adjacent_only` | 5 | 0.829 ± 0.164 | 0.129 ± 0.035 | 1.000 ± 0.000 | 0.292 ± 0.062 | 0.159 ± 0.038 |
| Standard | `low_history_le5_inflows` | 0 | — | — | — | — | — |
| Synthetic OOD | `overall` | 5 | 0.999 ± 0.001 | 0.013 ± 0.001 | 0.990 ± 0.001 | 0.994 ± 0.000 | 0.396 ± 0.037 |
| Synthetic OOD | `fraud_adjacent_only` | 5 | 0.622 ± 0.179 | 0.287 ± 0.038 | 1.000 ± 0.000 | 0.162 ± 0.014 | 0.396 ± 0.037 |
| Synthetic OOD | `low_history_le5_inflows` | 3 | 0.634 ± 0.395 | 0.176 ± 0.053 | 1.000 ± 0.000 | 0.024 ± 0.019 | 0.261 ± 0.046 |

## 8. Innocent-Sink Guard Threshold Sensitivity (Standard Test, 5 Seeds)

| `sink_prob_thr` | Smart Value Saved (%) | Innocent Sinks Frozen (%) | Benign Acct Full-Freeze FPR (%) |
| :---: | :---: | :---: | :---: |
| 0.2 | 93.34 ± 2.67% | 0.00 ± 0.00% | 1.63 ± 0.44% |
| 0.35 | 94.44 ± 3.08% | 0.00 ± 0.00% | 1.65 ± 0.46% |
| 0.5 | 95.11 ± 2.54% | 0.00 ± 0.00% | 1.65 ± 0.46% |
| 0.65 | 96.41 ± 1.63% | 0.00 ± 0.00% | 1.65 ± 0.46% |
| 0.8 | 97.02 ± 2.25% | 0.00 ± 0.00% | 1.65 ± 0.46% |
