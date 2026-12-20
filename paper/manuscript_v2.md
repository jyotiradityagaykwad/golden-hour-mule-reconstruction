# Golden-Hour Mule Reconstruction: A Leakage-Controlled Rolling Graph-Temporal Benchmark and Explainable Smart-Freeze Framework for Instant-Payment Fraud

**Author:** Jyotiraditya Gaykwad (ORCID: [`0009-0004-2679-378X`](https://orcid.org/0009-0004-2679-378X))  
**Affiliation:** Cyber Shadow Matrix (MSME-Registered), Faizpur, Maharashtra, India  
**Email:** jyotiradityagaykwad@gmail.com  
**Code & Data Licenses:** Code — MIT (`LICENSE`); Synthetic Benchmark — CC BY 4.0 (`DATA_LICENSE.md`)

---

## Abstract

Instant-payment ecosystems such as India's Unified Payments Interface (UPI) settle retail transfers across competing banks within seconds. Modern Authorized Push Payment (APP) scams—including fake law-enforcement "digital arrest" extortion, escalating task scams, mule-ring smurfing, reverse-transfer traps, and lookalike QR diversions—exploit this settlement speed: victims authenticate the initial transfer using legitimate devices and valid PINs, after which funds rapidly fan out across dormant or rented mule accounts and occasionally touch innocent merchants. Single-bank, row-level classifiers miss cross-bank layering, while delayed blanket chain freezes allow cash-outs to clear and lock legitimate downstream accounts.

We present **Golden-Hour Mule Reconstruction (v2)**, a **leakage-controlled, strictly temporal synthetic benchmark** and explainable triage framework designed for workshop- and conference-grade evaluation without exposing real customer data. The framework integrates: (i) multi-bank synthetic ecosystems with overlapping account ages, overlapping transaction amounts, and hard innocent lookalikes (busy merchants, salary bursts, freelancers, event pools); (ii) **timestamp-batched rolling temporal and multi-hop graph features** reading strictly from timestamps `< t` so equal-timestamp sibling transactions never leak into one another; (iii) **3-role Smart-Freeze triage** (`HOLD_RELAY_MULE`, `STAY_OPEN_TARGETED_LIEN`, `PASS_NORMAL`) audited independently across overall, fraud-adjacent, and low-history slices; (iv) principled timestamp-only complaint-delay retention curves across `15–180 min`; and (v) local Monte-Carlo interventional Shapley reason codes bundled inside a **SHA-256 hash-chained UTC DFIR packet** aligned with cryptographic-integrity practices relevant to Section 63 of India's Bharatiya Sakshya Adhiniyam (BSA), 2023.

Across **5 independent random seeds (`42–46`)** evaluated at **fixed validation-FPR operating points**, a legacy rule-based banking heuristic attains PR-AUC `0.150 ± 0.006` (`2.1%` recall @ `0.1%` FPR) and `HGB_Flat` attains `0.272 ± 0.049` (`8.6%` recall @ `0.1%` FPR). Rolling graph-temporal models achieve **`0.957 ± 0.014` PR-AUC** (`84.3%` recall @ `0.1%` FPR; paired Δ vs. `HGB_Flat`: **`+0.6846 [+0.6499, +0.7194]`**) for `HGB_Full` and **`0.913 ± 0.013`** for `RF_Full`. On a **disjoint synthetic shifted-OOD world** (new seed, disjoint account IDs, skewed bank mix, more freelancers, and stealthier 30–90 min smurfed attacks — same simulator family, not external third-party data), performance drops honestly to `0.661 ± 0.022` (`HGB_Full`) and `0.660 ± 0.020` (`RF_Full`) — still roughly `3×` higher PR-AUC than `HGB_Flat` (`0.224 ± 0.026`). Five-seed Leave-One-Fraud-Type-Out (LOTO) testing confirms strongest unseen transfer on `digital_arrest` (`0.880 ± 0.082` PR-AUC) and `mule_smurfing` (`0.838 ± 0.047`), while exposing `wrong_transfer_trap` (`0.602 ± 0.171`) and `task_scam` (`0.617 ± 0.099`) as the hardest unseen typologies. Timestamp-only blanket retention drops from `81.09% [77.11, 85.08]` (`15 min`) to `0.00%` (`180 min`), whereas real-time Smart Freeze (@ `0.1%` validation FPR) intercepts `95.11 ± 2.54% [93.16, 97.06]` (Standard, median `54s [14, 105]`) and `74.76 ± 2.18% [73.07, 76.47]` (Synthetic OOD, median `109s [0, 234]`). Our 5-seed standalone Innocent-Sink Guard audit shows that low innocent-sink freeze rates trade off against measurable **mule leakage into review mode (`15.9 ± 3.8%` Std; `39.6 ± 3.7%` OOD)**. Under strict whole-timestamp-boundary external evaluation (500k-row slices), PaySim favors `RF_Full` (`0.8271` ROC-AUC, `13.12×` prevalence PR-AUC lift vs. `4.80×` flat), while IBM AML `HI-Small` (only 27 minutes / 15 positives in train) yields mixed results (`RF_Full` `0.7929` ROC-AUC vs. `0.4538` flat, but lower PR-AUC `0.0086` vs. `0.0205` flat).

**Index Terms—** Authorized Push Payment (APP) fraud, digital forensics, explainable AI, instant payments, money-mule detection, SHA-256 hash chain, synthetic benchmark, UPI.

---

## I. Introduction

Instant account-to-account payment rails prioritize low friction and near-zero settlement latency. In **Authorized Push Payment (APP) fraud**, attackers bypass credential-based authentication defenses by coercing or deceiving the victim into initiating the payment voluntarily. Within seconds or minutes, Layer-1 relay accounts disperse stolen funds across multiple banks and exits (ATM cash-out or peer-to-peer asset rails), frequently intersecting legitimate merchants and accidental third-party recipients along the way.

Three structural challenges persist in both operational ecosystems and published research:

1. **Institutional Silo Blindness:** Individual banks observe only single edges, motivating cross-bank intelligence efforts such as the Reserve Bank of India's **MuleHunter.AI** and **Digital Payments Intelligence Platform (DPIP)** [6], [7].
2. **Collateral Damage from Late Blanket Freezes:** Post-complaint reporting occurs minutes to hours after settlement. Freezing every downstream node within two hops traps legitimate merchants and students even when most exit hops have already cleared.
3. **Explainability and Evidentiary Integrity:** Operational freezes and subsequent investigations demand interpretable reasons and verifiable records. In India, **Section 63 of the Bharatiya Sakshya Adhiniyam (BSA), 2023** elevates cryptographic hash values (e.g., SHA-256) in electronic-record admissibility certificates [8], while privacy statutes such as the **Digital Personal Data Protection (DPDP) Act, 2023** restrict public release of real customer ledgers.

This paper builds a **reproducible, leakage-controlled, strictly temporal synthetic benchmark**—explicitly *not* claiming statistical causality or direct live-bank accuracy—to evaluate multi-hop detection, Smart-Freeze collateral trade-offs, unseen-typology generalization, local explainability, and hash-chained forensic export in one CPU-only open-source pipeline.

---

## II. Related Work

Privacy laws preclude open distribution of live bank transaction graphs, making calibrated synthetic simulation an established methodology in financial-crime research. **PaySim** (Lopez-Rojas et al., 2016) pioneered mobile-money fraud simulation derived from aggregated logs [1]. **Altman et al. (2023)** introduced realistic multi-bank synthetic anti-money laundering (AML) datasets at NeurIPS to support graph-based modeling across cross-institutional typologies [2]. In cryptocurrency forensics, **Weber et al. (2019)** released the Elliptic dataset showing that graph neighborhood signals substantially complement flat tree/linear baselines under class imbalance [3].

For model interpretability, **SHAP** (Lundberg and Lee, 2017) unified local additive attributions grounded in cooperative **Shapley values** (1953) [4], [5]. However, existing benchmarks typically evaluate isolated single-row classification or post-hoc binary AML detection without jointly reporting: (i) multi-seed fixed-FPR comparisons against rule heuristics, (ii) unseen-typology LOTO generalization, (iii) standalone Innocent-Sink Guard calibration and mule-leakage audits, (iv) timestamp-only post-complaint retention curves, and (v) Section 63-aligned SHA-256 hash-chained DFIR exports.

---

## III. Methodology & Threat Model

### A. Strictly Temporal, Timestamp-Batched Leakage-Controlled Design

Transactions are ordered chronologically by `(timestamp, tx_id)` and processed in **exact timestamp batches**. For every transaction $e_t = (u \to v)$ occurring at timestamp $t$, all rolling window features (10 min, 1 h, 24 h, historical counts) are queried strictly from state committed at **earlier timestamps `< t`** (plus attributes of $e_t$ itself). State updates for all transactions sharing timestamp $t$—including a pre-commit snapshot of each sender's prior-1h inflow flag used for 2-hop upstream propagation—execute only **after** the entire batch has been scored. This eliminates equal-timestamp sibling leakage and guarantees permutation invariance to `tx_id` ordering within timestamp $t$. Ground-truth account archetypes (`merchant`, `dormant_pool`, etc.) and exit-channel labels (`CRYPTO_ATM_EXIT`) are **masked from model inputs** so classifiers cannot exploit label shortcuts. We explicitly avoid calling this pipeline "causal" in the statistical sense because no counterfactual identification strategy or randomized intervention is performed.

### B. Multi-Bank Synthetic Worlds & Anti-Shortcut Hardening

- **Standard World (`5 seeds: 42–46`):** 6 banks, 24-day window (`Days 1–15` Train, `16–18` Validation, `19–24` Test), `1,140` accounts per seed (including high-volume merchants, freelancers, event-pooling organizers, occasional dormant normal wake-ups, and aged rented mules mixed from `15–2,200` days), `110` fraud cases spanning 5 typologies (`digital_arrest`, `task_scam`, `mule_smurfing`, `wrong_transfer_trap`, `qr_diversion`). Background P2P includes a `14%` heavy tail (`₹15,000–₹220,000`) overlapping directly with fraud amounts.
- **Disjoint Synthetic Shifted-OOD World (`seed + 1000`):** Zero reused background rows or account IDs (`IND_`-prefixed disjoint population), skewed 6-bank weights (`[0.30, 0.22, 0.18, 0.12, 0.10, 0.08]`), altered merchant/freelancer ratios (`110` merchants, `130` freelancers), slower dwell times (`30–90 min`), `6–9` micro-splits, mandatory cover merchant spends, and `50%` regular aged user accounts mixed into relay pools.

### C. Feature Families & Operational Evaluation

We compare a transparent **RuleHeuristic** baseline (weighted amount, holding time, pass-through ratio, fan-out, and new-edge score) and ML models (`LogisticRegression`, `RandomForest`, `HistGradientBoostingClassifier`) using:
- **Flat (8 features):** `log_amount`, cyclic hour (`sin/cos`), `is_night`, `cross_bank`, `is_merchant_channel`, `src_age_days`, `dst_age_days`.
- **Full (30 features):** Flat + `10` rolling temporal features (sender/receiver holding times, dormancy gap, pass-through ratios, 10m/1h burst counts, amount vs. mean inflow) + `12` graph features (edge familiarity, unseen-payee fan-out, cross-bank fan-out ratio, 2-hop upstream inflow ratio, destination repeat-payer regularity).

All models are compared apples-to-apples via **PR-AUC** (threshold-free) and **Recall at fixed validation FPR budgets (`0.1%`, `0.5%`, `1.0%`)**. Operational policy metrics track: (i) **strictly temporal cash-out interception** (an exit clears unless the `L2` relay is held at or before exit, or `L1` is held at or before `L2` receipt), (ii) **case-level detection and interception delay**, and (iii) **principled timestamp-only blanket-freeze retention** across complaint delays $D \in \{15, 30, 60, 180\}$ minutes (fraction of exits with $t_{\text{exit}} > t_0 + D$). External public datasets are partitioned strictly at **whole-timestamp boundaries** (`split_by_timestamp_boundaries`) so zero timestamps appear in more than one split.

---

## IV. Experimental Results (Revision v2 — Strict Timestamp Batching)

### A. Multi-Seed Detection & Disjoint Synthetic OOD Shift

*Table I — Standard Test (5 Seeds, Mean ± Std, Fixed Validation FPR; `outputs/v2/metrics_v2.json`).*

| Model | PR-AUC | ROC-AUC | Recall @ 0.1% FPR | Recall @ 0.5% FPR | Recall @ 1.0% FPR |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `RuleHeuristic` | 0.150 ± 0.006 | 0.944 ± 0.005 | 0.021 ± 0.014 | 0.121 ± 0.025 | 0.180 ± 0.015 |
| `LogReg_Flat` | 0.087 ± 0.008 | 0.941 ± 0.003 | 0.004 ± 0.003 | 0.010 ± 0.005 | 0.014 ± 0.006 |
| `RF_Flat` | 0.213 ± 0.036 | 0.963 ± 0.005 | 0.053 ± 0.032 | 0.170 ± 0.018 | 0.283 ± 0.033 |
| `HGB_Flat` | 0.272 ± 0.049 | 0.967 ± 0.005 | 0.086 ± 0.048 | 0.245 ± 0.051 | 0.357 ± 0.064 |
| `RF_Full` | 0.913 ± 0.013 | 0.999 ± 0.001 | 0.626 ± 0.089 | 0.968 ± 0.028 | 0.993 ± 0.004 |
| **`HGB_Full`** | **0.957 ± 0.014** | **0.997 ± 0.004** | **0.843 ± 0.056** | **0.962 ± 0.027** | **0.987 ± 0.013** |

*Table II — Disjoint Synthetic Shifted-OOD World (5 Seeds, Mean ± Std).*

| Model | PR-AUC | ROC-AUC | Recall @ 0.1% FPR | Recall @ 0.5% FPR | Recall @ 1.0% FPR |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `RuleHeuristic` | 0.072 ± 0.003 | 0.883 ± 0.007 | 0.000 ± 0.001 | 0.007 ± 0.005 | 0.015 ± 0.007 |
| `HGB_Flat` | 0.224 ± 0.026 | 0.934 ± 0.013 | 0.075 ± 0.023 | 0.211 ± 0.045 | 0.276 ± 0.049 |
| `RF_Full` | 0.660 ± 0.020 | **0.967 ± 0.009** | 0.298 ± 0.048 | **0.792 ± 0.023** | **0.887 ± 0.018** |
| **`HGB_Full`** | **0.661 ± 0.022** | 0.936 ± 0.028 | **0.403 ± 0.014** | 0.705 ± 0.021 | 0.823 ± 0.034 |

Single-row baselines and legacy velocity rules degrade sharply under realistic overlap, whereas rolling graph-temporal features retain strong ranking both in-distribution and under full population/bank/stealth shift. Notably, `RF_Full` achieves higher recall than `HGB_Full` at moderate FPR budgets (`0.5%–1.0%`) in the shifted world.

### B. 5-Seed Leave-One-Fraud-Type-Out (LOTO) Generalization

Holding out each typology entirely from training across **all 5 seeds (`42–46`)** (`HGB_Full`; Fig. 7):

| Held-Out Unseen Typology | Mean Fraud Edges | ROC-AUC | PR-AUC [95% CI] | Recall @ 0.5 | Recall @ 0.8 |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `digital_arrest` | 62.2 | 0.999 ± 0.001 | **0.880 ± 0.082** [0.806, 0.925] | 0.870 ± 0.086 | 0.844 ± 0.104 |
| `mule_smurfing` | 53.4 | 0.999 ± 0.001 | **0.838 ± 0.047** [0.804, 0.877] | 0.883 ± 0.045 | 0.764 ± 0.048 |
| `qr_diversion` | 69.4 | 0.958 ± 0.046 | 0.654 ± 0.029 [0.630, 0.675] | 0.617 ± 0.050 | 0.524 ± 0.049 |
| `task_scam` | 61.2 | 0.983 ± 0.016 | 0.617 ± 0.099 [0.543, 0.694] | **0.511 ± 0.055** | **0.465 ± 0.085** |
| `wrong_transfer_trap` | 43.2 | 0.998 ± 0.002 | **0.602 ± 0.171** [0.445, 0.717] | 0.613 ± 0.104 | 0.559 ± 0.071 |

`wrong_transfer_trap` (lowest mean PR-AUC, widest variance) and `task_scam` (lowest recall @ 0.5 and 0.8) exhibit the weakest unseen transfer, illustrating why typology diversity matters during training.

**Paired Per-Seed Improvement Deltas (2,000-resample bootstrap 95% CI):**
- Standard `HGB_Full − HGB_Flat` PR-AUC: **`+0.6846 ± 0.0449 [+0.6499, +0.7194]`** (Recall @ 0.1% FPR: **`+0.7568 ± 0.0589 [+0.7113, +0.7983]`**)
- Standard `HGB_Full − RuleHeuristic` PR-AUC: **`+0.8068 ± 0.0150 [+0.7941, +0.8172]`**
- Standard `RF_Full − HGB_Flat` PR-AUC: **`+0.6409 ± 0.0454 [+0.6059, +0.6759]`**
- Synthetic OOD `HGB_Full − HGB_Flat` PR-AUC: **`+0.4371 ± 0.0393 [+0.4017, +0.4645]`**
- Synthetic OOD `RF_Full − HGB_Flat` PR-AUC: **`+0.4360 ± 0.0341 [+0.4092, +0.4626]`**
- Synthetic OOD `HGB_Full − RuleHeuristic` PR-AUC: **`+0.5892 ± 0.0229 [+0.5713, +0.6057]`**
- Synthetic OOD `RF_Full − HGB_Full` Recall @ 0.5% FPR: **`+0.0865 ± 0.0176 [+0.0716, +0.0990]`**

### C. Delay-Retention Curve, Case Metrics & 5-Seed Innocent-Sink Guard Audit

*Timestamp-only post-complaint blanket retention (`Fig. 6`, 5 seeds, bounded 95% CI):* `81.09 ± 5.21% [77.11, 85.08]` (`15 min`), `38.61 ± 7.51% [32.92, 44.30]` (`30 min`), `14.68 ± 1.67% [13.47, 16.02]` (`60 min`), and **`0.00 ± 0.00%`** (`180 min`)—freezing `100%` of downstream innocent sinks at every delay.

By contrast, real-time **`HGB_Full` + 3-Role Smart Freeze @ `0.1%` validation FPR** achieves:
- **Standard Test:** `95.11 ± 2.54% [93.16, 97.06]` value intercepted (vs. `98.29 ± 1.85%` binary freeze), `0.00 ± 0.00%` innocent sinks fully frozen (vs. `83.36 ± 6.88%` binary), `100.00%` case detection, `99.23 ± 1.72%` pre-exit case interception, median detection delay **`54 s [14, 105]`**, benign account full-freeze FPR `1.65 ± 0.46%`.
- **Disjoint Synthetic OOD World:** `74.76 ± 2.18% [73.07, 76.47]` value intercepted, `94.78 ± 3.29%` case detection, `73.98 ± 4.75%` pre-exit case interception, median detection delay **`109 s [0, 234]`**.

**5-Seed Standalone Innocent-Sink Guard Audit (`sink_prob_thr = 0.50`, 3 slices):**
- **Standard `overall` (`5/5` seeds):** PR-AUC `1.000 ± 0.001`, Brier `0.005 ± 0.001`, innocent recall `0.996 ± 0.000`, innocent precision `0.998 ± 0.001`, mule leak rate `0.159 ± 0.038`.
- **Standard `fraud_adjacent_only` (`5/5` seeds):** PR-AUC `0.829 ± 0.164`, Brier `0.129 ± 0.035`, innocent recall `1.000`, **innocent precision `0.292 ± 0.062`**, **mule leak rate `15.9 ± 3.8%`**.
- **Standard `low_history_le5_inflows`:** `0/5` dual-class seeds (insufficient low-history positives).
- **Synthetic OOD `overall` (`5/5` seeds):** PR-AUC `0.999 ± 0.001`, Brier `0.013 ± 0.001`, innocent recall `0.990 ± 0.001`, innocent precision `0.994 ± 0.000`, mule leak rate `0.396 ± 0.037`.
- **Synthetic OOD `fraud_adjacent_only` (`5/5` seeds):** PR-AUC `0.622 ± 0.179`, Brier `0.287 ± 0.038`, innocent recall `1.000`, **innocent precision `0.162 ± 0.014`**, **mule leak rate `39.6 ± 3.7%`**.
- **Synthetic OOD `low_history_le5_inflows` (`3/5` dual-class seeds):** PR-AUC `0.634 ± 0.395`, Brier `0.176 ± 0.053`, innocent precision **`0.024 ± 0.019`**, **mule leak rate `26.1 ± 4.6%`**.

Thus, the `0.00%` innocent-sink freeze result is **not** a free lunch: it reflects a conservative operating point that routes `15.9%–39.6%` of relay-mule transfers into review mode (`STAY_OPEN_TARGETED_LIEN`). Raising `sink_prob_thr` (`0.20 → 0.80`) increases Smart Value Saved from `93.34 ± 2.67%` to `97.02 ± 2.25%`.

### D. External Public Benchmark Validation (Strict Whole-Timestamp Boundaries)

To test transfer beyond our simulator family, we evaluate the **timestamp-batched `extract_temporal_edge_features` pipeline** on deterministic **500,000-row slices** split strictly at **whole-timestamp boundaries** (zero timestamp overlap across train/val/test; `outputs/external/`):

- **PaySim (CC BY-SA 4.0; `PS_20174392719_1491204439457_log_sample.csv`, SHA-256 `bd148fe2a90f6be3`):** `233` fraud rows across `20` hourly steps (`train`: steps `1–15`, `305,720` rows / `187` pos; `val`: steps `16–17`, `85,832` rows / `17` pos; `test`: steps `18–20`, `108,448` rows / `29` pos; test prevalence `0.000267`).
- **IBM AML `HI-Small` (CDLA-Sharing-1.0; `HI-Small_Trans_sample.csv`, SHA-256 `fc50a35561cdd662`):** `193` laundering rows across `481` unique timestamps (`train`: `2022-09-01 00:00–00:27 UTC`, `305,397` rows / `15` pos; `val`: `00:28–01:55 UTC`, `69,694` rows / `21` pos; `test`: `2022-09-01 01:56 UTC`–`2022-09-06 19:16 UTC`, `124,909` rows / `157` pos; test prevalence `0.001257`).

| Dataset | Model | ROC-AUC | PR-AUC | Lift vs. Test Prev. | Rec @ 0.1% FPR | Rec @ 0.5% FPR |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **PaySim** (500k) | `HGB_Flat` | 0.6291 | 0.0013 | 4.80× | 0.0000 | **0.2069** |
| **PaySim** (500k) | `HGB_Full` | 0.8006 | 0.0012 | 4.35× | **0.1034** | **0.2069** |
| **PaySim** (500k) | **`RF_Full`** | **0.8271** | **0.0035** | **13.12×** | 0.0345 | 0.0345 |
| **IBM AML** (500k) | `HGB_Flat` | 0.4538 | **0.0205** | **16.32×** | **0.0573** | 0.0573 |
| **IBM AML** (500k) | `HGB_Full` | 0.4520 | 0.0018 | 1.40× | 0.0127 | 0.0127 |
| **IBM AML** (500k) | **`RF_Full`** | **0.7929** | 0.0086 | 6.81× | 0.0000 | **0.0828** |

**Honest Interpretation (Why Strict Batching Changed the External Story):** Removing equal-timestamp sibling leakage and enforcing whole-timestamp split boundaries produced a much more informative—and less uniformly rosy—external result (Fig. 8):
1. **PaySim:** Even when tens of thousands of simultaneous events per hourly step are strictly isolated from one another, `RF_Full` improves ROC-AUC from `0.6291` to `0.8271` and PR-AUC from `0.0013` (`4.80×`) to `0.0035` (`13.12×`), while `HGB_Full` improves ROC-AUC to `0.8006` and Rec@0.1% FPR from `0.0000` to `0.1034`.
2. **IBM AML `HI-Small`:** Whole-timestamp splitting exposes how skewed the 500k CSV prefix is—training covers only **27 minutes** (`15` positive laundering rows) evaluated against a **5.7-day** test window (`157` positives). Here `RF_Full` delivers strongly superior overall ranking (`0.7929` ROC-AUC vs. `0.4538` flat and `0.4520` `HGB_Full`) and higher Recall@0.5% FPR (`0.0828` vs. `0.0573`), whereas `HGB_Flat` attains higher PR-AUC (`0.0205` vs. `0.0086`) driven by a small cluster of top-ranked positives despite sub-random global ROC-AUC (`0.4538`).
3. **Dataset Adaptation Limits:** External evaluation omits PaySim's balance-delta columns, assigns a neutral constant `account_age_days=180` (unavailable in both public schemas), and loses within-hour temporal ordering in PaySim due to 1-hour step quantization. Full multi-GB evaluation on complete multi-day datasets remains essential follow-on work.

### E. Explainability & SHA-256 Forensic Packet (Supplementary v1 Illustration)

As a **supplementary illustration from the archived v1 single-seed pipeline** (`outputs/dfir_packets/STD_0015_case_brief.md`; *not* regenerated by the v2 5-seed batch run), local Monte-Carlo interventional Shapley explanations (`70` permutations, `120` benign background rows) attribute high risk (`0.0028 → 0.9995`) on hop-2 transfer `TX00500160` (`DRM_0147 → DRM_0142`, `₹12,747.41`) to `log_amount` (`+0.3937`), `dst_unique_in_24h` (`+0.1370`), `src_in_out_ratio_1h` (`+0.0854`), `src_holding_time_log` (`+0.0854`), and `dst_dormancy_gap_days` (`+0.0822`), while routing innocent merchant `MRC_0055` to `STAY_OPEN_TARGETED_LIEN`. The sequential SHA-256 hash chain verifies cleanly (`valid = True`) and flags a `₹0.01` (`1 paisa`) post-export edit (`tamper_test_detected = True`).

---

## V. Legal, Operational & Scientific Limitations

1. **Synthetic vs. External Data Boundary:** No claim is made that synthetic interception (`95.11%`) transfers directly to live NPCI/UPI traffic. External validation (Section IV-D) yields strong ranking gains for `RF_Full` on PaySim (`0.8271` ROC-AUC, `13.12×` prevalence lift) and mixed metrics on the 500k IBM AML prefix (`0.7929` ROC-AUC vs. `0.4538` flat, but lower PR-AUC `0.0086` vs. `0.0205`), reflecting extreme sparsity, PaySim hourly quantization, IBM AML's 27-minute training window, and omitted balance/age attributes.
2. **Low-History Innocent Accounts & Mule Leakage:** The Innocent-Sink Guard exhibits low precision (`0.024–0.292`) on fraud-adjacent transfers and notable mule leakage (`15.9%–39.6%`), requiring human-in-the-loop review and calibrated targeted-lien caps in practice.
3. **Legal Admissibility & Forensic Scope:** Computing a sequential SHA-256 hash chain provides **technical tamper detection**, not a cryptographic digital signature (e.g., PKI/Ed25519), trusted timestamping authority proof, or standalone legal chain-of-custody certification under Section 63 BSA [8] or applicable criminal-procedure rules.
4. **Centralized Switch & Bank Deployment Limits:** Cross-bank graph visibility assumes an authorized shared intelligence utility (conceptually aligned with RBI's DPIP/IDPIC direction [7]). Live bank deployment additionally requires sub-50 ms streaming latency SLOs, governance for wrongful holds, appeal/unfreeze workflows for affected customers, and privacy-preserving federated computation across institutions.
5. **External Validity Note:** The shifted-OOD evaluation uses a **disjoint synthetic world** generated by the same simulator family (zero shared account IDs or rows), **not** an independent third-party public or banking dataset.
6. **Statistical Uncertainty Interpretation:** Reported 95% confidence intervals use bounded percentile bootstrap resampling (`2,000` resamples, `seed=42`) across the `5` random simulation seeds. They quantify **across-seed simulator variability** (not real-world population sampling uncertainty).
7. **AI-Assistance Disclosure:** Code scaffolding, figure scripts, and manuscript drafting utilized AI-assisted tools; all quantitative results are generated deterministically from the released Python scripts (`run_v2.py`, `src/external_eval.py`, `src/plot_external.py`).

---

## VI. Conclusion

**Golden-Hour Mule Reconstruction (v2)** provides an open-source, leakage-controlled, timestamp-batched multi-seed benchmark demonstrating that rolling graph-temporal features dramatically outperform legacy velocity heuristics and flat single-row ML—both in-distribution (`0.957` vs. `0.272` PR-AUC) and across a disjoint synthetic shifted-OOD world (`0.661` vs. `0.224`). Pairing real-time triage with explicit Innocent-Sink Guard auditing, timestamp-only complaint-delay curves, strict timestamp-boundary external testing, Shapley reason codes, and SHA-256 hash-chained DFIR briefs exposes the real trade-offs—including mule leakage and external dataset limitations—required to move toward trustworthy instant-payment fraud defense.

---

## References

1. E. A. Lopez-Rojas, A. Elmir, and S. Axelsson, "PaySim: A financial mobile money simulator for fraud detection," in *Proc. 28th European Modeling and Simulation Symposium (EMSS)*, Larnaca, Cyprus, 2016.
2. E. Altman, J. Blanuša, L. von Niederhäusern, B. Egressy, A. Anghel, and K. Atasu, "Realistic synthetic financial transactions for anti-money laundering models," in *Advances in Neural Information Processing Systems (NeurIPS), Datasets and Benchmarks Track*, vol. 36, 2023, doi: `10.52202/075280-1300` (arXiv:2306.16424).
3. M. Weber, G. Domeniconi, J. Chen, D. K. I. Weidele, C. Bellei, T. Robinson, and C. E. Leiserson, "Anti-money laundering in Bitcoin: Experimenting with graph convolutional networks for financial forensics," *KDD '19 Workshop on Anomaly Detection in Finance*, 2019, arXiv:1908.02591.
4. S. M. Lundberg and S.-I. Lee, "A unified approach to interpreting model predictions," in *Advances in Neural Information Processing Systems (NeurIPS)*, vol. 30, 2017.
5. L. S. Shapley, "A value for n-person games," in *Contributions to the Theory of Games*, vol. 2, Princeton University Press, 1953, pp. 307–317.
6. Reserve Bank of India (RBI), *Statement on Developmental and Regulatory Policies*, December 6, 2024 (introducing *MuleHunter.AI*, developed by the Reserve Bank Innovation Hub, RBIH). Available: https://www.rbi.org.in and https://rbihub.in.
7. Reserve Bank of India (RBI), *Statement on Developmental and Regulatory Policies*, June 7, 2024 (announcing the *Digital Payments Intelligence Platform*, DPIP); operationalized via the Indian Digital Payment Intelligence Corporation (IDPIC, Section 8 entity, incorporated October 16, 2025). Available: https://www.rbi.org.in and https://www.pib.gov.in.
8. Government of India, *The Bharatiya Sakshya Adhiniyam, 2023 (No. 47 of 2023)*, Section 63 (Admissibility of electronic records and cryptographic hash value schedule), 2023.
9. Government of India, *The Digital Personal Data Protection Act, 2023 (No. 22 of 2023)*, 2023.
