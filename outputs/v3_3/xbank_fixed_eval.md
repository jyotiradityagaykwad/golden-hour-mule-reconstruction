# Fixed-Test-Set Cross-Bank Visibility Check (`v3.3.0`, Seeds `42–44`)

> **Controlled design:** `BANK_A`-visible test rows (`src_bank == BANK_A` or `dst_bank == BANK_A`) and test base rates are **100% identical** across all three conditions. Only non-`BANK_A` ecosystem edges are hidden (`0% / 30% / 50%`).

| Hidden Other-Bank History | `n_test` (Exact per Seed) | Test Base Rate % | PR-AUC [95% CI] | ROC-AUC [95% CI] |
| :--- | :---: | :---: | :---: | :---: |
| `hide_0pct_other_banks` | `[9127, 7773, 7253]` | `[1.3257, 0.476, 1.3374]` | 0.884 ± 0.025 [0.864, 0.912] | 0.997 ± 0.002 [0.995, 0.999] |
| `hide_30pct_other_banks` | `[9127, 7773, 7253]` | `[1.3257, 0.476, 1.3374]` | 0.834 ± 0.006 [0.828, 0.840] | 0.995 ± 0.002 [0.993, 0.997] |
| `hide_50pct_other_banks` | `[9127, 7773, 7253]` | `[1.3257, 0.476, 1.3374]` | 0.775 ± 0.020 [0.760, 0.798] | 0.994 ± 0.003 [0.992, 0.997] |
