# Golden-Hour Mule Reconstruction (`paper1_upi_mule` — `v3.3.2`)

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25459198.svg)](https://doi.org/10.5281/zenodo.25459198)
[![ORCID](https://img.shields.io/badge/ORCID-0009--0004--2679--378X-green.svg)](https://orcid.org/0009-0004-2679-378X)
[![License: MIT](https://img.shields.io/badge/Code-MIT-blue.svg)](LICENSE)
[![Data: CC BY 4.0](https://img.shields.io/badge/Data-CC%20BY%204.0-lightgrey.svg)](DATA_LICENSE.md)

**Author:** Jyotiraditya Gaykwad ([ORCID: `0009-0004-2679-378X`](https://orcid.org/0009-0004-2679-378X)) — Cyber Shadow Matrix (MSME-Registered), Faizpur, Maharashtra, India (`jyotiradityagaykwad@gmail.com`)  
**Preprint & Archive (Zenodo, non-peer-reviewed):** [`https://doi.org/10.5281/zenodo.25459198`](https://doi.org/10.5281/zenodo.25459198) *(concept DOI — always resolves to latest; `v3.3.2`: `10.5281/zenodo.25532989`, `v1`: `10.5281/zenodo.25459199`)*  
**Licenses:** Code — **MIT** (`LICENSE`) • Preprint & Synthetic Data — **CC BY 4.0** (`DATA_LICENSE.md`)

A reproducible, leakage-controlled, **strictly temporal (timestamp-batched)** synthetic benchmark and evaluation suite for multi-hop instant-payment (UPI-style) fraud detection, 3-role Smart-Freeze triage, local Monte-Carlo Shapley explainability, and SHA-256 hash-chained DFIR evidence exports.

> **Important Scope & Zenodo Notice:** Primary policy/ablation experiments use **synthetic data** (`run_v2.py`), and external transfer is additionally evaluated on **500,000-row slices** of two public benchmarks (**PaySim** `CC BY-SA 4.0` and **IBM AML `HI-Small`** `CDLA-Sharing-1.0`) using strict **whole-timestamp-boundary splits** (`src/external_eval.py`). The shifted-OOD evaluation uses a **separate synthetic world** (same simulator family, disjoint IDs/params). SHA-256 hash chaining provides **technical tamper detection**, not cryptographic signing, trusted timestamps, or standalone legal certification.  
> **Do NOT upload raw `data/external/*.csv` files to Zenodo or public bundles** — they are third-party datasets governed by their own licenses (see `DATA_LICENSE.md` and `data/external/README.md`).

---

## One-Command Reproducibility (Clean Environment)

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate   |   Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt

# 1. Formal unit & forgery tests (21/21: leakage isolation, exit masking, disjoint OOD, SHA-256 tamper, calibration, latency, RFC 6962 Ed25519 forgery + index-path binding, IBM AML NaT guard, hardened simulator)
python -m unittest discover -s tests -v

# 2. Short end-to-end CI smoke benchmark (~5s on CPU)
python scripts/ci_smoke.py

# 3. Primary Revision v2 benchmark (5 seeds + shifted synthetic OOD + 5-seed LOTO + sink-guard audit)
python run_v2.py

# 4. Hardened v2.5.0 benchmark (10 seeds, EXT_* benign traffic, slow layering, no-cashout retrain, 4-way ablation, fair RT rule policy)
python run_v2_5.py

# 5. External public benchmarks + checksum verification (once CSV slices are placed in data/external/ — see data/external/README.md)
python scripts/download_external.py --verify
python -m src.external_eval --dataset paysim --path data/external/PS_20174392719_1491204439457_log_sample.csv --max-rows 500000 --out outputs/external/paysim_results.json
python -m src.external_eval --dataset ibm_aml --path data/external/HI-Small_Trans_sample.csv --max-rows 500000 --out outputs/external/ibm_aml_results.json
python src/plot_external.py

# 6. Offline Streamlit live replay dashboard (optional; requires streamlit)
streamlit run app.py
```

---

## Active Development Roadmap (`v2.1.0` → `v3.2.0`)

- **Day 1 (`v2.1.0` — done):** Macro-calibrated NPCI/MHA/I4C diurnal, ticket-size, and Golden-Hour reporting-delay module (`src/calibration.py`, `tests/test_calibration.py`, `outputs/v2_1/calibration_audit.json`).
- **Day 2 (`v2.2.0` — done):** Expanded **3,000,000-row** external validation (`1.5M` PaySim + `1.5M` IBM AML `HI-Small`) + CPU inference/export latency benchmark (`src/latency_bench.py`, `tests/test_latency.py`, `outputs/v2_2/`).
- **Day 3 (`v2.3.0` — done):** Ed25519-signed Merkle Tree + selective-disclosure single-record inclusion proofs + regenerated v3 DFIR brief (`src/merkle_signer.py`, `tests/test_merkle_signer.py`, `outputs/v2_3/`).
- **Day 4 (`v2.4.0` — done):** Security & doc hardening from an automated AI-assisted code audit: required out-of-band trusted Ed25519 public key in verifier, true RFC 6962 Section 2.1 Merkle tree (zero duplicate-leaf padding), forgery regression tests, and synced README test counts (`17/17`).
- **Day 5 (`v2.5.0` — done):** Simulator hardening (`EXT_*` benign settlement traffic, `30%` slow `1–4h` layering, `50%` split cash-outs, `35%` active users in mule pool), 10-seed 4-way feature ablation (`Flat` / `Flat+Temp` / `Flat+Graph` / `Full`), strict no-cashout-edge retrain, fair same-timing real-time `RuleHeuristic` policy, precision / false-alerts-per-day / ₹-wrongly-held metrics, cross-bank blind-silo sweep, and `PARAMETER_PROVENANCE.md` (`outputs/v2_5/`).
- **Day 6 (`v2.6.0` — done):** Offline Streamlit live replay dashboard (`app.py`), external CSV SHA-256 checksum verifier (`scripts/download_external.py`), and end-to-end hardened CI smoke benchmark (`scripts/ci_smoke.py` wired into `.github/workflows/ci.yml`).
- **Day 7 (`v3.0.0` → `v3.2.0` — done):** Expanded IEEEtran conference manuscript (`paper/main.tex`, `16` verified references, `fig7` + `fig9`–`fig11`), `MLP`/`ExtraTrees` baselines + prevalence & hop-delay sweeps (`outputs/v3_1/`), **mixed-delay training experiment** (`outputs/v3_2/`), **OS-CSPRNG ephemeral demo key** (no reproducible seed in repo), `CITATION.cff`, and `REVIEWER_GUIDE.md`. Ready for Overleaf compile, new Zenodo version (`10.5281/zenodo.25459198`), and **independent human review**.

---

## Headline Verified Results — Hardened `v2.5.0` Suite (10 Seeds `42–51`)

> **Use these hardened numbers as the primary benchmark.** The earlier `v2.0.0` suite (kept below under *Archived Baseline*) gave cash-out `EXT_*` accounts zero legitimate traffic and is superseded.

- **Hardened 4-Way Feature Ablation (`outputs/v2_5/summary_v2_5.md`, 10 seeds, 95% bootstrap CI):**
  - `RuleHeuristic`: PR-AUC `0.106 ± 0.025` | Recall @ 0.1% FPR = `0.011`
  - `HGB_Flat`: PR-AUC `0.256 ± 0.039` | Recall @ 0.1% FPR = `0.074`
  - `HGB_FlatGraph`: PR-AUC `0.729 ± 0.023` | Recall @ 0.1% FPR = `0.428`
  - `HGB_FlatTemp`: PR-AUC `0.824 ± 0.031` | Recall @ 0.1% FPR = `0.641`
  - `RF_Full`: PR-AUC `0.786 ± 0.036` | Recall @ 0.1% FPR = `0.392`
  - **`HGB_Full`:** PR-AUC **`0.879 ± 0.032 [0.860, 0.898]`** | ROC-AUC `0.995` | Recall @ 0.1% FPR = **`0.697`**
- **Strict No-Cashout-Edge Retrain** (`is_cashout == 1` dropped from train, val & test): **`HGB_Full` `0.759 ± 0.033`** vs. `RF_Full` `0.647 ± 0.053` vs. `HGB_Flat` `0.233 ± 0.029`.
- **Hardened Disjoint Synthetic OOD (10 seeds):** **`HGB_Full` `0.715 ± 0.047`** (`Rec@0.1% = 0.511`) vs. `RF_Full` `0.667 ± 0.026` vs. `HGB_Flat` `0.260 ± 0.030` vs. `RuleHeuristic` `0.060 ± 0.002`.
- **Fair Same-Timing Policies @ 0.1% Val FPR vs. Delayed Blanket Reference:**
  - `RuleHeuristic (Real-Time)`: **`6.86 ± 4.96%`** value saved | `0.00%` sinks frozen | prec `0.096` | `4.7` FA/day | **`₹493,964`/day** wrongly held
  - `HGB_Full Binary (Real-Time)`: **`80.42 ± 6.84%`** value saved | `56.65%` sinks frozen | prec `0.883` | `4.8` FA/day | `₹87,468`/day
  - **`HGB_Full Smart 3-Role (Real-Time)`:** **`73.80 ± 8.29%`** value saved (`-6.62 pp` value-saved trade-off vs. Binary) | **`0.45%`** sinks frozen | **`0.883`** prec | **`3.9`** FA/day | **`₹67,364`/day** wrongly held
  - **Delayed Blanket Trade-Off (Openly Reported):** Under `30%` slow layering, a `15 min` blanket freeze retains **`90.93 ± 6.25%`** gross exit value — **higher than Smart 3-Role's `73.80%`** — at the cost of freezing **`100.00%` of innocent sinks**. At `30/60/180 min`, blanket retention drops to `61.98% / 43.73% / 26.99%` while still freezing `100.00%` of innocent sinks.
- **Cross-Bank Blind-Silo Sensitivity (fixed-test-set check, `outputs/v3_3/`, seeds `42–44`):** Holding `BANK_A`-visible test rows strictly identical (`[9127, 7773, 7253]`), hiding `0% / 30% / 50%` of *other banks'* history drops `HGB_Full` PR-AUC from **`0.884 → 0.834 → 0.775`** (original all-edge drop check in `outputs/v2_5/`: `0.867 → 0.791 → 0.701`).
- **Additional Baselines (`outputs/v3_1/`, seeds `42–44`):** `MLP_Full (64–32)` `0.877 ± 0.024` (`Rec@0.1% = 0.749`) • `ExtraTrees_Full` `0.871 ± 0.014` (`0.668`) • `HGB_Full` `0.867 ± 0.055` (`0.671`) • `RF_Full` `0.778 ± 0.027` (`0.406`).
- **Mixed-Delay Training Fix (`outputs/v3_2/`, seeds `42–44`):** Fast-only training collapses on slower dwell (`0.962 → 0.528 → 0.430` across `fast / 10–30m / 1–4h`); training on balanced mixed delays restores **`0.907 / 0.893 / 0.872`** PR-AUC (`Rec@0.1%`: `0.741 / 0.713 / 0.659`, **`+0.442`** PR-AUC on `1–4h` slow fraud).

### Archived `v2.0.0` Baseline (Superseded — Zero `EXT_*` Benign Traffic)

- `outputs/v2/summary_v2.md` (5 seeds `42–46`): `HGB_Full` PR-AUC `0.957 ± 0.014` (Std), `0.661 ± 0.022` (OOD), Smart Freeze `95.11 ± 2.54%` (Std) / `74.76 ± 2.18%` (OOD). Retained unchanged for Zenodo v1 provenance.
- **5-Seed LOTO PR-AUC (`v2.0.0`):** `digital_arrest` `0.880 ± 0.082` • `mule_smurfing` `0.838 ± 0.047` • `qr_diversion` `0.654 ± 0.029` • `task_scam` `0.617 ± 0.099` • `wrong_transfer_trap` `0.602 ± 0.171`.
- **Innocent-Sink Guard Audit (`v2.0.0`, Fraud-Adjacent):** prec `0.292 ± 0.062` / mule leak `15.9 ± 3.8%` (Std); prec `0.162 ± 0.014` / mule leak `39.6 ± 3.7%` (OOD); low-history OOD (`3/5` dual-class seeds): prec `0.024 ± 0.019`, mule leak `26.1 ± 4.6%`.

---

## Repository Structure

```text
paper1_upi_mule/
├── run_v2.py                  # Primary Revision v2 suite (5 seeds, OOD, 5-seed LOTO, sink-guard audit)
├── src/                       # Core modules (generate_data, features, eval_v2, external_eval, plot_external, explain, forensic_export, plots)
├── tests/                     # Formal unit & forgery tests (21/21 passing via unittest / GitHub Actions CI)
├── scripts/                   # External checksum verifier (download_external.py) & CI smoke benchmark (ci_smoke.py)
├── app.py                     # Offline Streamlit replay dashboard & live RFC 6962 forgery verifier
├── CITATION.cff               # GitHub citation metadata (ORCID + Zenodo concept DOI)
├── REVIEWER_GUIDE.md          # 10-minute independent verification guide for outside reviewers
├── PARAMETER_PROVENANCE.md    # Source vs. assumption audit for every simulator parameter
├── .github/workflows/ci.yml   # Automated CI test workflow
├── data/external/README.md    # Provenance, checksums & license compliance for PaySim / IBM AML
├── outputs/v2/                # Verified Revision v2 JSON, summary Markdown & figures (fig6–fig8)
├── outputs/external/          # Verified PaySim & IBM AML JSON benchmark results
├── outputs/dfir_packets/      # Supplementary v1 single-seed DFIR case-brief illustrations
├── paper/
│   ├── main.tex               # IEEEtran conference LaTeX manuscript (submission draft)
│   ├── manuscript_v2.md       # Clean Revision v2 Markdown manuscript
│   └── MODEL_AND_DATA_CARD.md # Formal Model Card & Data Card
├── LICENSE                    # MIT code license
├── DATA_LICENSE.md            # CC BY 4.0 synthetic data license + third-party non-redistribution notice
└── requirements.txt           # Pinned Python 3.11 dependencies
```

- **External Public Benchmark Results (500k-row slices, strict whole-timestamp-boundary splits, `outputs/external/`):**
  - **PaySim** (`CC BY-SA 4.0`, 20 hourly steps, `233` fraud rows, test prev. `0.000267`): `HGB_Flat` ROC `0.6291` / PR `0.0013` (`4.80×`) → **`RF_Full` ROC `0.8271` / PR `0.0035` (`13.12×`)**; `HGB_Full` ROC `0.8006` / Rec@0.1% FPR `10.34%`.
  - **IBM AML `HI-Small`** (`CDLA-Sharing-1.0`, `193` laundering rows, test prev. `0.001257`): Train spans only **27 min** (`2022-09-01 00:00–00:27 UTC`, `15` pos) vs. **5.7 days** in test (`157` pos). `RF_Full` strongly improves global ranking (**ROC `0.7929`** vs. `0.4538` flat / `0.4520` `HGB_Full`) and Rec@0.5% FPR (`8.28%` vs. `5.73%`), while `HGB_Flat` attains higher PR-AUC (`0.0205` vs. `0.0086`) from a small top-ranked cluster despite sub-random overall ROC-AUC.
