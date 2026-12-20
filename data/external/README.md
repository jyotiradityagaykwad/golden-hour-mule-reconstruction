# External Public Benchmark Directory & License Compliance

Raw third-party CSV files are **git-ignored** (`data/external/*.csv`) so this repository never redistributes external datasets directly. **Do NOT include raw `data/external/*.csv` files in any Zenodo or GitHub upload bundle.** Download them locally from their official/public mirrors:

1. **PaySim** (`PS_20174392719_1491204439457_log.csv`)
   - **Citation:** Lopez-Rojas, Elmir, and Axelsson (2016), *Proc. 28th EMSS*.
   - **License:** **CC BY-SA 4.0** — attribution required; adapted dataset redistributions must remain under CC BY-SA 4.0.
   - **Evaluated slice checksum (first `500,000` rows, `38,466,216` bytes):** SHA-256 prefix `bd148fe2a90f6be3` (`233` fraud rows, `0.047%` prevalence, 20 hourly steps `1–20`).

2. **IBM Transactions for Anti-Money Laundering (`HI-Small_Trans.csv`)**
   - **Citation:** Altman et al. (2023), *NeurIPS 36 Datasets and Benchmarks Track*, `doi:10.52202/075280-1300`.
   - **License:** **CDLA-Sharing-1.0** — preserve upstream notice and share-alike terms if redistributing the data itself.
   - **Evaluated slice checksum (first `500,000` rows, `48,363,862` bytes):** SHA-256 prefix `fc50a35561cdd662` (`193` laundering rows, `0.039%` prevalence, 481 unique timestamps spanning `2022-09-01 00:00` to `2022-09-06 19:16 UTC` after chronological sorting; whole-timestamp split places `00:00–00:27 UTC` in train, `00:28–01:55 UTC` in val, and `01:56 Sep 1 – 19:16 Sep 6` in test).

## Reproducing External Results

```bash
python -m src.external_eval --dataset paysim --path data/external/PS_20174392719_1491204439457_log_sample.csv --max-rows 500000 --out outputs/external/paysim_results.json
python -m src.external_eval --dataset ibm_aml --path data/external/HI-Small_Trans_sample.csv --max-rows 500000 --out outputs/external/ibm_aml_results.json
python src/plot_external.py
```
