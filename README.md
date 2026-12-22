# Golden-Hour Mule Reconstruction (`paper1_upi_mule` — Revision v2)

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25459199.svg)](https://doi.org/10.5281/zenodo.25459199)
[![ORCID](https://img.shields.io/badge/ORCID-0009--0004--2679--378X-green.svg)](https://orcid.org/0009-0004-2679-378X)
[![License: MIT](https://img.shields.io/badge/Code-MIT-blue.svg)](LICENSE)
[![Data: CC BY 4.0](https://img.shields.io/badge/Data-CC%20BY%204.0-lightgrey.svg)](DATA_LICENSE.md)

**Author:** Jyotiraditya Gaykwad ([ORCID: `0009-0004-2679-378X`](https://orcid.org/0009-0004-2679-378X)) — Cyber Shadow Matrix (MSME-Registered), Faizpur, Maharashtra, India (`jyotiradityagaykwad@gmail.com`)  
**Preprint & Archive (Zenodo, non-peer-reviewed):** [`https://doi.org/10.5281/zenodo.25459199`](https://doi.org/10.5281/zenodo.25459199) *(all versions: `10.5281/zenodo.25459198`)*  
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

# 1. Formal unit & forgery tests (19/19: leakage isolation, exit masking, disjoint OOD, SHA-256 tamper, calibration, latency, RFC 6962 Ed25519 forgery, hardened simulator)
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

## Active Development Roadmap (`v2.1.0` → `v3.0.0` IEEE Upgrade)

- **Day 1 (`v2.1.0` — done):** Macro-calibrated NPCI/MHA/I4C diurnal, ticket-size, and Golden-Hour reporting-delay module (`src/calibration.py`, `tests/test_calibration.py`, `outputs/v2_1/calibration_audit.json`).
- **Day 2 (`v2.2.0` — done):** Expanded **3,000,000-row** external validation (`1.5M` PaySim + `1.5M` IBM AML `HI-Small`) + CPU inference/export latency benchmark (`src/latency_bench.py`, `tests/test_latency.py`, `outputs/v2_2/`).
- **Day 3 (`v2.3.0` — done):** Ed25519-signed Merkle Tree + selective-disclosure single-record inclusion proofs + regenerated v3 DFIR brief (`src/merkle_signer.py`, `tests/test_merkle_signer.py`, `outputs/v2_3/`).
- **Day 4 (`v2.4.0` — done):** Security & doc hardening from external review: required out-of-band trusted Ed25519 public key in verifier, true RFC 6962 Section 2.1 Merkle tree (zero duplicate-leaf padding), forgery regression tests, and synced README test counts (`17/17`).
- **Day 5 (`v2.5.0` — done):** Simulator hardening (`EXT_*` benign settlement traffic, `30%` slow `1–4h` layering, `50%` split cash-outs, `35%` active users in mule pool), 10-seed 4-way feature ablation (`Flat` / `Flat+Temp` / `Flat+Graph` / `Full`), strict no-cashout-edge retrain, fair same-timing real-time `RuleHeuristic` policy, precision / false-alerts-per-day / ₹-wrongly-held metrics, cross-bank blind-silo sweep, and `PARAMETER_PROVENANCE.md` (`outputs/v2_5/`).
- **Day 6 (`v2.6.0` — done):** Offline Streamlit live replay dashboard (`app.py`), external CSV SHA-256 checksum verifier (`scripts/download_external.py`), and end-to-end hardened CI smoke benchmark (`scripts/ci_smoke.py` wired into `.github/workflows/ci.yml`).
- **Day 7 (`v3.0.0` → `v3.1.0` — done):** Expanded IEEEtran conference manuscript (`paper/main.tex`, `16` verified references, embedded `fig7` + `fig9`–`fig11`, `v2.5.0` 10-seed tables, `v3.1.0` ExtraTrees/MLP baselines + prevalence & hop-delay sensitivity sweeps in `outputs/v3_1/`, `CITATION.cff`, `REVIEWER_GUIDE.md`). Ready for Overleaf compile, new Zenodo version (`10.5281/zenodo.25459198`), and outside peer review.

---

## Key Verified Results (Revision v2 — Strict Timestamp Batching, 5 Seeds)

- **Standard Test (`outputs/v2/summary_v2.md`):**
  - `RuleHeuristic`: PR-AUC `0.150 ± 0.006` | Recall @ 0.1% FPR = `2.1%`
  - `HGB_Flat` (single-row): PR-AUC `0.272 ± 0.049` | Recall @ 0.1% FPR = `8.6%`
  - `RF_Full` (rolling graph-temporal): PR-AUC `0.913 ± 0.013` | Recall @ 0.1% FPR = `62.6%`
  - **`HGB_Full` (rolling graph-temporal):** PR-AUC **`0.957 ± 0.014`** | Recall @ 0.1% FPR = **`84.3%`** (paired Δ vs. `HGB_Flat`: `+0.6846 [+0.6499, +0.7194]`)
- **Disjoint Synthetic Shifted-OOD World (same simulator family, zero shared IDs/rows):**
  - `RuleHeuristic`: PR-AUC `0.072 ± 0.003` | `HGB_Flat`: `0.224 ± 0.026`
  - `RF_Full`: PR-AUC `0.660 ± 0.020` (Recall @ 0.5% FPR = **`79.2%`**)
  - **`HGB_Full`:** PR-AUC **`0.661 ± 0.022`** (Recall @ 0.1% FPR = **`40.3%`**)
- **Timestamp-Only Blanket Retention:** `81.09%` (`15 min`) → `38.61%` (`30 min`) → `14.68%` (`60 min`) → **`0.00%` (`180 min`)** while freezing `100%` of innocent sinks.
- **Smart Freeze @ 0.1% Validation FPR:** `95.11 ± 2.54%` intercepted (Std, median `54s [14, 105]`, benign full-freeze FPR `1.65 ± 0.46%`); `74.76 ± 2.18%` intercepted (OOD, median `109s [0, 234]`).
- **Innocent-Sink Guard Audit (5 Seeds, Honest Trade-Off):** Fraud-adjacent innocent precision = `0.292 ± 0.062` (Std) / `0.162 ± 0.014` (OOD) with **mule leak rate `15.9 ± 3.8%` (Std) / `39.6 ± 3.7%` (OOD)** routed to review mode (`STAY_OPEN_TARGETED_LIEN`). Low-history OOD (`3/5` dual-class seeds): prec `0.024 ± 0.019`, mule leak `26.1 ± 4.6%`.
- **5-Seed LOTO PR-AUC:** `digital_arrest` `0.880 ± 0.082` • `mule_smurfing` `0.838 ± 0.047` • `qr_diversion` `0.654 ± 0.029` • `task_scam` `0.617 ± 0.099` (lowest Recall@0.5 `0.511`) • `wrong_transfer_trap` `0.602 ± 0.171` (lowest mean PR-AUC).

---

## Repository Structure

```text
paper1_upi_mule/
├── run_v2.py                  # Primary Revision v2 suite (5 seeds, OOD, 5-seed LOTO, sink-guard audit)
├── src/                       # Core modules (generate_data, features, eval_v2, external_eval, plot_external, explain, forensic_export, plots)
├── tests/                     # Formal unit & forgery tests (19/19 passing via unittest / GitHub Actions CI)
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
