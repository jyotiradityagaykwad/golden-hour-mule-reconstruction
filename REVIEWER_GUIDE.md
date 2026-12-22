# Outside Reviewer Quick-Verification Guide (10 Minutes)

Thank you for reviewing **Golden-Hour Mule Reconstruction (`v3.3.0`)**. This guide helps ML researchers, fraud investigators, and DFIR practitioners inspect claims honestly in under 10 minutes.

> **Scope Reminder:** Primary results are synthetic (`outputs/v2/` archived baseline; `outputs/v2_5/` hardened 10-seed benchmark). No confidential bank/UPI customer data are included. The Zenodo preprint (`10.5281/zenodo.25459198`) is **non-peer-reviewed**.

## 1. Automated Verification (~20 seconds)
```bash
pip install -r requirements.txt
python -m unittest discover -s tests -v    # Expect 21/21 passing (leakage, RFC 6962 + index binding, Ed25519 forgery, IBM AML NaT guard, EXT_* traffic)
python scripts/ci_smoke.py                 # ~5s end-to-end hardened pipeline + Ed25519 smoke test
```

## 2. Cryptographic Forgery Checks (~5 seconds)
```bash
# Should exit 0 (valid: true) with pinned external key
python -m src.merkle_signer --verify-packet outputs/v2_3/v3_signed_merkle_packet.json \
  --trusted-pubkey-file outputs/v2_3/demo_trusted_pubkey.hex

# Should exit 2 (ERROR: --trusted-pubkey required) when key is omitted
python -m src.merkle_signer --verify-packet outputs/v2_3/v3_signed_merkle_packet.json
```

## 3. High-Value Questions for Outside Reviewers
**For Fraud / Bank Operations / I4C Practitioners:**
1. Are the simulator parameter ranges in `PARAMETER_PROVENANCE.md` (especially hop dwell `25s–4m` fast vs. `1–4h` slow, cover-spend merchant rates, and `15–180 min` complaint lags) realistic for Indian APP/UPI mule cases?
2. Is the 3-role policy (`HOLD_RELAY_MULE`, `STAY_OPEN_TARGETED_LIEN`, `PASS_NORMAL`) operationally workable alongside existing lien/unfreeze appeal workflows?

**For ML / Security Researchers:**
1. Do you spot any remaining feature or split leakage inside `src/features.py` or `src/eval_v2_5.py`?
2. Are the `outputs/v2_5/summary_v2_5.md` metrics (4-way ablation, no-cashout-edge retrain, fair same-timing `RuleHeuristic` vs. `HGB_Full` policy table) clear and fairly framed?
3. Are there any attacks remaining against `src/merkle_signer.py` (assuming trusted out-of-band key distribution)?

## 4. Reporting Issues
Please open a GitHub issue on `jyotiradityagaykwad/golden-hour-mule-reconstruction` or email `jyotiradityagaykwad@gmail.com`. All valid flaws found in code audits or human review are documented openly and fixed with regression tests (see `v2.4.0`, `v2.5.0`, and `v3.2.0` release tags).
