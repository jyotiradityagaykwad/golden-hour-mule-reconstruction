# DFIR Evidence Brief — `STD_0070`

- **Typology:** `digital_arrest`
- **Victim:** `USR_0850` | **Layer-1 Relay:** `DRM_0025`
- **Relay Mules:** `DRM_0000`, `DRM_0018`, `DRM_0025`, `DRM_0059`, `DRM_0117`
- **Innocent Sinks Identified:** `MRC_0092`
- **SHA-256 Chain Head:** `eb11b651d21444836d621d775f26018af631ba414cd17b8d87c0811aca4b761f`
- **Integrity Verified:** `True` | **1-Paisa Tamper Detected:** `True`

## Chronological Hop Timeline (UTC)

| # | UTC Time | Tx ID | Route (Banks) | Amount (INR) | Policy Action | Event Hash (prefix) |
| :---: | :--- | :--- | :--- | ---: | :--- | :--- |
| 1 | `2026-01-28T14:13:25Z` | `TX00500735` | `USR_0850` (BANK_A) -> `DRM_0025` (BANK_D) | 383,619.96 | **HOLD_RELAY_MULE** | `07d1b3705b5f...` |
| 2 | `2026-01-28T14:16:52Z` | `TX00500736` | `DRM_0025` (BANK_D) -> `MRC_0092` (BANK_B) | 73,655.03 | **STAY_OPEN_TARGETED_LIEN** | `ec47924a7b9f...` |
| 3 | `2026-01-28T14:20:34Z` | `TX00500737` | `DRM_0025` (BANK_D) -> `DRM_0000` (BANK_C) | 77,699.15 | **HOLD_RELAY_MULE** | `6a922f6e6e39...` |
| 4 | `2026-01-28T14:21:30Z` | `TX00500739` | `DRM_0025` (BANK_D) -> `DRM_0117` (BANK_F) | 66,537.53 | **HOLD_RELAY_MULE** | `b1d4236c6c3d...` |
| 5 | `2026-01-28T14:23:42Z` | `TX00500741` | `DRM_0025` (BANK_D) -> `DRM_0018` (BANK_A) | 73,281.52 | **HOLD_RELAY_MULE** | `b363523de2c2...` |
| 6 | `2026-01-28T14:25:44Z` | `TX00500743` | `DRM_0025` (BANK_D) -> `DRM_0059` (BANK_C) | 74,282.49 | **HOLD_RELAY_MULE** | `d8b6cc3e3f24...` |
| 7 | `2026-01-28T14:27:34Z` | `TX00500740` | `DRM_0117` (BANK_F) -> `EXT_0013` (BANK_D) | 63,210.65 | **HOLD_RELAY_MULE** | `c60a0b5d68fe...` |
| 8 | `2026-01-28T14:32:15Z` | `TX00500744` | `DRM_0059` (BANK_C) -> `EXT_0013` (BANK_D) | 70,568.36 | **HOLD_RELAY_MULE** | `78d5da46140e...` |
| 9 | `2026-01-28T14:35:00Z` | `TX00500738` | `DRM_0000` (BANK_C) -> `EXT_0013` (BANK_D) | 73,814.19 | **HOLD_RELAY_MULE** | `fc8003ffc068...` |
| 10 | `2026-01-28T14:38:16Z` | `TX00500742` | `DRM_0018` (BANK_A) -> `EXT_0013` (BANK_D) | 69,617.44 | **HOLD_RELAY_MULE** | `eb11b651d214...` |

## Top Plain-English Explainability Triggers (Shapley Attribution)

- **Flagged Transaction:** `TX00500741` | **Base Rate:** `0.0002` -> **Model Risk Score:** `0.9999`

| Rank | Reason Code | Feature Value | Shapley Contribution |
| :---: | :--- | ---: | ---: |
| 1 | Transfer amount magnitude (`log_amount`) | 11.2021 | +0.32939 |
| 2 | Receiver account age (`dst_age_days`) | 52.0000 | +0.28723 |
| 3 | Sender account age (`src_age_days`) | 65.0000 | +0.13020 |
| 4 | Sender dormant wake-up gap (`src_dormancy_gap_days`) | 0.0015 | +0.03637 |
| 5 | Receiver cumulative inflow history (`dst_total_in_hist_log`) | 1.6094 | +0.03491 |
| 6 | Receiver prior holding behavior (`dst_holding_time_prev_log`) | 13.9218 | +0.03307 |
