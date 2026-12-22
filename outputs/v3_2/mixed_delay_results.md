# Mixed-Delay Training vs. Fast-Only Training (`v3.2.0`, Seeds `42–44`)

| Training Regime | Eval Dwell Regime | PR-AUC [95% CI] | ROC-AUC | Recall @ 0.1% FPR |
| :--- | :--- | :---: | :---: | :---: |
| `fast_only_trained` | `fast_25s_4m` | 0.962 ± 0.022 [0.937, 0.977] | 0.994 | 0.879 |
| `fast_only_trained` | `medium_10m_30m` | 0.528 ± 0.026 [0.499, 0.551] | 0.955 | 0.213 |
| `fast_only_trained` | `slow_1h_4h` | 0.430 ± 0.030 [0.406, 0.464] | 0.912 | 0.202 |
| `mixed_delay_trained` | `fast_25s_4m` | 0.907 ± 0.013 [0.896, 0.921] | 0.990 | 0.741 |
| `mixed_delay_trained` | `medium_10m_30m` | 0.893 ± 0.012 [0.881, 0.903] | 0.992 | 0.713 |
| `mixed_delay_trained` | `slow_1h_4h` | 0.872 ± 0.002 [0.870, 0.875] | 0.993 | 0.659 |
