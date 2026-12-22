# DFIR Signed Merkle Selective-Disclosure Brief (v2.3.0 — Generated Directly from v2/v3 Pipeline)

> **Note:** Replaces reliance on the archived v1 single-seed brief (`STD_0015_case_brief.md`) for upcoming v3.0.0 submissions.  
> **Signer Key Warning:** Uses a deterministic **benchmark demo Ed25519 key** (public key only stored here; never use in production).  
> **Legal Scope:** Cryptographic origin authentication + selective-disclosure tamper-evidence. Does **not** include an external RFC-3161 trusted timestamp or standalone legal court certification.

## Summary
- **Batch size:** `256` synthetic transactions (seed `42`, first 256 chronological rows)
- **Disclosed transaction:** `TX00000975` (`USR_0206` → `MRC_0090`, `Rs 132.88`, `ts=1767252388`)
- **Undisclosed records kept private:** **`255`** (DPDP data-minimization alignment)
- **Inclusion proof size:** **`8` SHA-256 sibling hashes** (`O(log N)`)
- **Merkle root (SHA-256):** `96168eb910c2f51a3ab137c977ebd034ccbc445a6596048c1a495c50817d570b`
- **Ed25519 public key:** `2e07df7d19701ef6812aef84ae0c831991b04bef150793022b9ea1e73648202f`

## Automated Verification & Tamper Tests
- **Original packet:** `valid = True` (`signature_valid=True`, `inclusion_proof_valid=True`)
- **1-paisa (`+Rs 0.01`) amount edit:** `valid = False` (`inclusion_proof_valid=False` — CAUGHT)
- **Substituted Ed25519 public key:** `valid = False` (`signature_valid=False` — CAUGHT)

## Offline CLI Verification
```bash
python -m src.merkle_signer --verify-packet outputs/v2_3/v3_signed_merkle_packet.json
```
