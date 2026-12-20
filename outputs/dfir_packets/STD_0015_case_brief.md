# DFIR Evidence Brief — `STD_0015`

- **Typology:** `digital_arrest`
- **Victim:** `USR_0214` | **Layer-1 Relay:** `DRM_0147`
- **Relay Mules:** `DRM_0141`, `DRM_0142`, `DRM_0147`, `DRM_0149`
- **Innocent Sinks Identified:** `MRC_0055`
- **SHA-256 Chain Head:** `b74fc5927cce768922a33ea8c14005b03824b6cdb69ca0c33f0bde89ad2e2f09`
- **Integrity Verified:** `True` | **1-Paisa Tamper Detected:** `True`

## Chronological Hop Timeline (UTC)

| # | UTC Time | Tx ID | Route (Banks) | Amount (INR) | Policy Action | Event Hash (prefix) |
| :---: | :--- | :--- | :--- | ---: | :--- | :--- |
| 1 | `2026-01-29T13:07:36Z` | `TX00500154` | `USR_0214` (BANK_E) -> `DRM_0147` (BANK_F) | 51,363.55 | **PASS_NORMAL** | `7d042435fa07...` |
| 2 | `2026-01-29T13:08:50Z` | `TX00500155` | `DRM_0147` (BANK_F) -> `MRC_0055` (BANK_D) | 12,327.25 | **STAY_OPEN_TARGETED_LIEN** | `406ed8b70fdb...` |
| 3 | `2026-01-29T13:09:54Z` | `TX00500156` | `DRM_0147` (BANK_F) -> `DRM_0141` (BANK_C) | 11,734.01 | **HOLD_RELAY_MULE** | `e55a13cea3cb...` |
| 4 | `2026-01-29T13:13:05Z` | `TX00500158` | `DRM_0147` (BANK_F) -> `DRM_0149` (BANK_B) | 11,476.73 | **HOLD_RELAY_MULE** | `fbdb4f271664...` |
| 5 | `2026-01-29T13:15:54Z` | `TX00500160` | `DRM_0147` (BANK_F) -> `DRM_0142` (BANK_D) | 12,747.41 | **HOLD_RELAY_MULE** | `5b48b7be5636...` |
| 6 | `2026-01-29T13:19:04Z` | `TX00500159` | `DRM_0149` (BANK_B) -> `EXT_0063` (BANK_A) | 10,902.90 | **HOLD_RELAY_MULE** | `c4be76ee15ec...` |
| 7 | `2026-01-29T13:21:00Z` | `TX00500157` | `DRM_0141` (BANK_C) -> `EXT_0063` (BANK_A) | 11,147.31 | **HOLD_RELAY_MULE** | `b68f91bf61ee...` |
| 8 | `2026-01-29T13:28:51Z` | `TX00500161` | `DRM_0142` (BANK_D) -> `EXT_0063` (BANK_A) | 12,110.04 | **HOLD_RELAY_MULE** | `b74fc5927cce...` |

## Top Plain-English Explainability Triggers (Shapley Attribution)

- **Flagged Transaction:** `TX00500160` | **Base Rate:** `0.0028` -> **Model Risk Score:** `0.9995`

| Rank | Reason Code | Feature Value | Shapley Contribution |
| :---: | :--- | ---: | ---: |
| 1 | Transfer amount magnitude (`log_amount`) | 9.4532 | +0.39367 |
| 2 | Receiver incoming fan-in (24h) (`dst_unique_in_24h`) | 1.0000 | +0.13704 |
| 3 | 1-hour pass-through ratio (`src_in_out_ratio_1h`) | 0.9401 | +0.08542 |
| 4 | Short sender holding time (rapid relay) (`src_holding_time_log`) | 6.2126 | +0.08537 |
| 5 | Receiver dormant wake-up gap (`dst_dormancy_gap_days`) | 8.9063 | +0.08215 |
| 6 | 10-minute outgoing burst count (`src_tx_out_10m`) | 3.0000 | +0.06287 |
