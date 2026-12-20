# Model Card & Data Card — Golden-Hour Mule Reconstruction (v2)

**Author / Maintainer:** Jyotiraditya Gaykwad (ORCID: [`0009-0004-2679-378X`](https://orcid.org/0009-0004-2679-378X)) — Cyber Shadow Matrix (MSME-Registered), Faizpur, Maharashtra, India (`jyotiradityagaykwad@gmail.com`)  
**Licenses:** Code: MIT (`LICENSE`) | Synthetic Data: CC BY 4.0 (`DATA_LICENSE.md`)

---

## Data Card (Synthetic Benchmark)
- **Origin:** 100% synthetically generated via `src/generate_data.py` and `src/eval_v2.py` (`numpy.random.default_rng`). Zero real bank, customer, telecom, or police records.
- **Standard World (`seeds 42–46`):** 6 banks, 24 days (`Days 1–15` train, `16–18` val, `19–24` test), `1,140` accounts per seed, `110` fraud cases across 5 Indian APP/mule typologies (`digital_arrest`, `task_scam`, `mule_smurfing`, `wrong_transfer_trap`, `qr_diversion`), overlapping ages/amounts, busy merchants, freelancers, event pools, and benign dormant wake-ups.
- **Disjoint Synthetic Shifted-OOD World (`seeds 1042–1046`):** New population (`IND_`-prefixed disjoint IDs), skewed bank distribution, higher freelancer ratio, slower dwell times (`30–90 min`), `6–9` micro-splits, mandatory cover spends, `50%` aged user relays. *Same simulator family — NOT an external third-party dataset.*
- **External Public Validation (500k-row slices, strict whole-timestamp-boundary splits):**
  - **PaySim (CC BY-SA 4.0, SHA-256 `bd148fe2a90f6be3`):** `233` fraud rows (`0.047%`), 20 hourly steps (`1–15` train, `16–17` val, `18–20` test).
  - **IBM AML `HI-Small` (CDLA-Sharing-1.0, SHA-256 `fc50a35561cdd662`):** `193` laundering rows (`0.039%`), 481 unique timestamps (`2022-09-01 00:00–00:27 UTC` train, `00:28–01:55` val, `01:56 Sep 1 – 19:16 Sep 6` test).
  - Raw CSVs are git-ignored and **must not** be uploaded to Zenodo/GitHub; aggregate results live in `outputs/external/` (`paysim_results.json`, `ibm_aml_results.json`).

## Model Card (`HGB_Full` & `RF_Full` + Innocent-Sink Guard)
- **Intended Use:** Research benchmarking, defensive education, and offline simulation of multi-hop instant-payment risk scoring + tamper-evident DFIR export.
- **Out-of-Scope / Prohibited Use:** Direct autonomous blocking of live customer bank accounts without institutional calibration, human-in-the-loop review, legal authorization, appeal workflows, and external validation.
- **Known Limitations:**
  - Primary training/policy evidence is synthetic; production transfer is unproven.
  - External evaluation yields strong ranking gains for `RF_Full` on PaySim (`0.8271` ROC-AUC, `13.12×` prevalence PR-AUC lift), and mixed results on the 500k IBM AML prefix (`0.7929` ROC-AUC vs. `0.4538` flat, but lower PR-AUC `0.0086` vs. `0.0205` flat) due to only 27 minutes / 15 positive laundering rows in training.
  - Weakest unseen typologies under 5-seed LOTO are `wrong_transfer_trap` (mean PR-AUC `0.602 ± 0.171`) and `task_scam` (Recall@0.5 `0.511 ± 0.055`).
  - Innocent-Sink Guard shows low fraud-adjacent precision (`0.162–0.292`; `0.024` low-history OOD) and measurable **mule leakage into review mode (`15.9%–39.6%`)**.
  - Local Shapley attributions describe model sensitivity, **not** proof of guilt or statistical causality.
  - SHA-256 hash chaining provides **tamper detection only**, not digital signatures or standalone statutory certification under Section 63 BSA, 2023.
