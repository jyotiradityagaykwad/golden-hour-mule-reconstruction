# Model Card & Data Card — Golden-Hour Mule Reconstruction (`v3.3.0`)

**Author / Maintainer:** Jyotiraditya Gaykwad (ORCID: [`0009-0004-2679-378X`](https://orcid.org/0009-0004-2679-378X)) — Cyber Shadow Matrix (MSME-Registered), Faizpur, Maharashtra, India (`jyotiradityagaykwad@gmail.com`)  
**Licenses:** Code: MIT (`LICENSE`) | Synthetic Data & Preprint: CC BY 4.0 (`DATA_LICENSE.md`)  
**Archive:** Zenodo concept DOI [`10.5281/zenodo.25459198`](https://doi.org/10.5281/zenodo.25459198) *(non-peer-reviewed preprint)*

---

## Data Card (Synthetic + External Public Benchmarks)
- **Primary Synthetic Benchmark (`v2.5.0` Hardened, 10 Seeds `42–51`, `outputs/v2_5/`):**
  - Generated deterministically via `src/generate_data.py` and `src/eval_v2_5.py`. Zero real bank, customer, telecom, or police records.
  - 6 banks, 24 days (`Days 1–15` train, `16–18` val, `19–24` test), `1,140` accounts/seed, `110` fraud cases across 5 Indian APP/mule typologies (`digital_arrest`, `task_scam`, `mule_smurfing`, `wrong_transfer_trap`, `qr_diversion`).
  - **Shortcut hardening (`v2.5.0`):** `EXT_*` exit accounts receive mean `3,989.5` benign settlement inflows/seed, plus `30%` slow `1–4h` layering, `50%` split cash-outs, and `35%` active users/students in the mule pool. See `PARAMETER_PROVENANCE.md` for sourced macro numbers vs. synthetic assumptions.
- **Disjoint Synthetic Shifted-OOD World (`seeds 2042–2051`):** Separate `IND_`-prefixed population, skewed bank mix, more freelancers, `30–90 min` dwell, `6–9` micro-splits, mandatory cover spends, `50%` aged user relays. *Same simulator family — NOT external third-party data.*
- **Archived `v2.0.0` Baseline (`outputs/v2/`, 5 Seeds `42–46`):** Retained unchanged for Zenodo v1 provenance; superseded because `EXT_*` accounts had zero benign traffic.
- **External Public Validation (Git-ignored CSVs, verified by `scripts/download_external.py --verify`):**
  - **PaySim (`CC BY-SA 4.0`):** `500k` (`bd148fe2a90f6be3`) and `1.5M` (`d039978e31f352c3`) strict whole-timestamp-boundary slices.
  - **IBM AML `HI-Small` (`CDLA-Sharing-1.0`):** `500k` (`fc50a35561cdd662`) and `1.5M` (`92e1f4c0280b8186`) strict whole-timestamp-boundary slices.
  - Raw CSVs are **never** redistributed in GitHub or Zenodo bundles.

## Model Card (`HGB_Full`, `RF_Full`, `MLP_Full`, `ExtraTrees_Full` + Innocent-Sink Guard)
- **Intended Use:** Research benchmarking, defensive education, and offline simulation of multi-hop instant-payment risk scoring + tamper-evident selective-disclosure DFIR export.
- **Out-of-Scope / Prohibited Use:** Direct autonomous blocking of live customer accounts without institutional bank calibration, human-in-the-loop review, legal authorization, appeal workflows, and external validation.
- **Key Verified Metrics (`v2.5.0`–`v3.2.0`):**
  - Hardened 10-seed `HGB_Full`: PR-AUC **`0.879 ± 0.032 [0.860, 0.898]`** (`Rec@0.1% = 0.697`), dropping honestly to **`0.759 ± 0.033`** when cash-out edges are removed from train, val, and test.
  - Fair same-timing @ `0.1%` val FPR: Smart 3-Role saves **`73.80 ± 8.29%`** exit value (`0.45%` sinks frozen, alert-level prec `0.883`, full-freeze `3.9` FA/day, `₹67,364`/day wrongly held) vs. Real-Time Rule (`6.86%`, `₹493,964`/day) and Binary ML (`80.42%`, `56.65%` sinks frozen). Note: a `15 min` delayed blanket retains higher gross exit value (`90.93%`) while freezing **`100.0%`** of innocent sinks.
  - Mixed-delay training (`v3.2.0`, seeds `42–44`): lifts `10–30m` dwell PR-AUC `0.528 → 0.893` and `1–4h` dwell PR-AUC `0.430 → 0.872`.
  - PaySim `1.5M`: `RF_Full` PR-AUC `0.0631` (`203.8×` prevalence lift); IBM AML `1.5M`: `HGB_Full` ROC-AUC `0.8857`, while `HGB_Flat` keeps higher PR-AUC (`0.0149` vs. `0.0087`) due to multi-day AML layering vs. `1h/24h` windows.
- **Known Limitations & Security Boundaries:**
  - Primary experiments remain synthetic; XGBoost/LightGBM, temporal GNNs, full multi-GB external datasets, AMLSim, and independent human peer review remain future work.
  - Metric note: `precision` in `fair_policy_comparison_at_fpr01` is **alert-level** (`flag == 1`), whereas `false_alerts_per_day`, `benign_acct_fpr_pct`, and `inr_wrongly_held_per_day` reflect **full-freeze** decisions (excluding review-mode liens).
  - Cryptographic scope (`src/merkle_signer.py`): Ed25519 signature verification requires an externally pinned public key, true RFC 6962 Section 2.1 splitting, and strict audit-path/index binding (`disclosed_record_index` vs. `batch_n_records`). Demo artifacts use ephemeral OS-CSPRNG keys (private key discarded). Does **not** include RFC-3161 trusted timestamping, HSM custody, or standalone statutory certification under Section 63 BSA, 2023.
  - Code scaffolding, refactoring, and automated code audits used AI-assisted tooling (**not** independent human peer review).
