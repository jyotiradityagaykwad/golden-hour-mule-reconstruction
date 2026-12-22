# Simulator Parameter Provenance (`golden-hour-mule-reconstruction` — v2.5.0)

This document maps every key parameter in `src/generate_data.py` and `src/calibration.py` to either a **publicly sourced reference** or an explicit **`[ASSUMPTION / SYNTHETIC GUESS]`** label. Real bank/NPCI transaction-level fraud distributions are confidential and unavailable; readers should treat all unverified operational parameters below as engineering assumptions for benchmark stress-testing, **not** empirical facts about live UPI traffic.

## 1. Publicly Grounded Macro Reference Parameters (`src/calibration.py`)

| Parameter | Value Used | Status | Source / Notes |
| :--- | :--- | :--- | :--- |
| Implied mean UPI ticket size | `₹1,260.66` (modeled) vs. `₹1,257.36` (reference) | **Public macro check** | NPCI Apr–Nov 2026 monthly volume/value aggregates (`src/calibration.py`). Macro average only — does not validate per-account tails. |
| P2M transaction share | `61.9%` | **Public macro check** | NPCI P2M vs. P2P aggregate share in calibration audit (`outputs/v2_1/calibration_audit.json`). |
| Diurnal shape (overnight vs. evening) | `4.9%` overnight / `27.5%` evening | **`[CALIBRATED ASSUMPTION]`** | Qualitative peak/trough diurnal curve; exact hourly weights are modeled approximations. |
| Golden-Hour reporting delay | `p25=25.3m, p50=51.5m, p90=198.7m` | **`[ASSUMPTION / SYNTHETIC GUESS]`** | Right-skewed lognormal modeling delayed victim awareness and `1930`/CFCFRMS reporting lag; exact quantiles are NOT published by MHA/I4C. |

## 2. Ecosystem & Account Population (`src/generate_data.py`)

| Parameter | Value (`v2.0` / `v2.5` std) | Status | Notes |
| :--- | :--- | :--- | :--- |
| Number of banks (`BANKS`) | `6` (`BANK_A`–`BANK_F`) | **`[ASSUMPTION / SYNTHETIC GUESS]`** | Small multi-bank graph simulating cross-bank silo visibility loss. Real UPI has 500+ live banks. |
| Account archetypes & sizes | `560` users, `180` students, `100` merchants, `80` freelancers, `130` dormant pool, `35` organizers, `55` exits | **`[ASSUMPTION / SYNTHETIC GUESS]`** | Scaled for CPU-only reproducible multi-seed runs. |
| Merchant micro-UPI ticket size | `lognormal(5.15, 0.85)`, capped `₹18,000` | **`[ASSUMPTION / SYNTHETIC GUESS]`** | Median `~₹172` approximating everyday kirana/retail payments. |
| Normal P2P large transfers | `14%` uniform `₹15k–₹220k` | **`[ASSUMPTION / SYNTHETIC GUESS]`** | Forces amount overlap between benign rent/family transfers and fraud edges. |
| `EXT_*` background traffic (`cashout_bg_traffic=True`) | `2N–4N` benign settlement inflows/day + `35%` return payouts | **`[ASSUMPTION / SYNTHETIC GUESS]`** | Added in `v2.5.0` to eliminate the `v2.0` shortcut where cash-out exits had zero legitimate traffic. |
| Dormant pool baseline noise | `18` dormant accounts/day receive legitimate P2P/merchant activity | **`[ASSUMPTION / SYNTHETIC GUESS]`** | Prevents trivial dormancy-only separation. |

## 3. Fraud Typology & Timing Parameters (`src/generate_data.py`)

| Parameter | Value | Status | Notes |
| :--- | :--- | :--- | :--- |
| 5 APP/mule typologies | `digital_arrest`, `task_scam`, `mule_smurfing`, `wrong_transfer_trap`, `qr_diversion` | **Qualitative typology** | Reflects common patterns in public RBI/I4C advisories; exact branch counts and amounts are synthetic. |
| Standard hop delay | `25s–240s` | **`[ASSUMPTION / SYNTHETIC GUESS]`** | Models automated/rapid Golden-Hour layering. |
| Adaptive-OOD hop delay | `30m–90m` (`1800–5400s`) | **`[ASSUMPTION / SYNTHETIC GUESS]`** | Stress-test for slower dwell evasion. |
| Hardened `v2.5.0` slow layering | `30%` of cases dwell `1h–4h` (`3600–14400s`) | **`[ASSUMPTION / SYNTHETIC GUESS]`** | Overlaps benign salary/freelance split delays. |
| Hardened `v2.5.0` split cash-outs | `50%` scatter L3 exits across distinct `EXT_*` accounts | **`[ASSUMPTION / SYNTHETIC GUESS]`** | Breaks single-exit concentration assumptions. |
| Hardened `v2.5.0` normal-account mule mix | `35%` of standard cases draw relays from active users/students | **`[ASSUMPTION / SYNTHETIC GUESS]`** | Prevents relying purely on dormant-pool account profiles. |
| Cover-spend merchant noise | `55%` (`std`), `70%` (`slow`), `100%` (`OOD`) pay innocent merchant | **`[ASSUMPTION / SYNTHETIC GUESS]`** | Creates the innocent-sink dilemma evaluated by the 3-role Smart-Freeze framework. |
| Complaint delay curve `D` | `{15, 30, 60, 180}` min | **`[ASSUMPTION / SYNTHETIC GUESS]`** | Parametric sensitivity grid showing retention decay as reporting lags. |

## 4. What Would Replace These Guesses in Production
1. Live bank/NPCI consortium sandbox data (with DPDP/RBI governance approval) to calibrate real fraud prevalence, hop-delay CDFs, and false-alert budgets.
2. Independent review of typology realism and hold/lien latency by bank fraud operations and I4C/cyber-cell investigators.
