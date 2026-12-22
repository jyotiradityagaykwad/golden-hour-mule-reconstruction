# v3.1.0 Additional Baselines & Sensitivity Suite (Seeds `42–44`)

## 1. Model Family Comparison on Hardened `v2.5.0` World
| Model | PR-AUC [95% CI] | ROC-AUC | Recall @ 0.1% FPR |
| :--- | :---: | :---: | :---: |
| `HGB_Full` | 0.867 ± 0.055 [0.828, 0.929] | 0.996 | 0.671 |
| `RF_Full` | 0.778 ± 0.027 [0.748, 0.799] | 0.995 | 0.406 |
| `ExtraTrees_Full` | 0.871 ± 0.014 [0.859, 0.887] | 0.996 | 0.668 |
| `MLP_Full` | 0.877 ± 0.024 [0.850, 0.895] | 0.996 | 0.749 |

## 2. Fraud Prevalence Sensitivity (`HGB_Full`, 24-day World)
| Fraud Cases | Test Base Rate (%) | PR-AUC [95% CI] | ROC-AUC |
| :--- | :---: | :---: | :---: |
| `cases_50` | 0.493% | 0.932 ± 0.031 [0.897, 0.954] | 0.999 |
| `cases_110` | 0.985% | 0.955 ± 0.042 [0.908, 0.989] | 0.993 |
| `cases_200` | 2.104% | 0.984 ± 0.009 [0.975, 0.992] | 0.999 |

## 3. Hop-Delay Shift Sensitivity (Trained on Fast `25s–4m`, Evaluated on Shifted Dwell)
| Eval Hop-Delay Regime | PR-AUC [95% CI] | ROC-AUC |
| :--- | :---: | :---: |
| `fast_25s_4m` | 0.962 ± 0.022 [0.937, 0.977] | 0.994 |
| `medium_10m_30m` | 0.528 ± 0.026 [0.499, 0.551] | 0.955 |
| `slow_1h_4h` | 0.430 ± 0.030 [0.406, 0.464] | 0.912 |
