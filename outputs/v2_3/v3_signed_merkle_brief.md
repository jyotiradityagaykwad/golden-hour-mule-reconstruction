# DFIR RFC 6962 Ed25519 Signed Merkle Brief (v3.2.0)

> **Security Fixes (v2.4.0 → v3.2.0):** Verifier **requires an external pinned Ed25519 public key**, tree construction follows **true RFC 6962 Section 2.1** (`[a,b,c] != [a,b,c,c]`), and the demo packet is signed with a **fresh OS-CSPRNG ephemeral key** whose private key is discarded in memory (no hardcoded seed string in source code).  
> **Production Note:** Pass `--private-key-file /path/outside/repo.key` (32 raw bytes) when signing with a real operator key kept outside version control.  
> **Legal Scope:** Cryptographic origin auth + selective-disclosure tamper-evidence. Does **not** include an external RFC-3161 trusted timestamp or standalone legal court certification.

## Summary
- **Batch size:** `256` synthetic transactions (seed `42`, first 256 chronological rows)
- **Disclosed transaction:** `TX00000975` (`USR_0206` → `MRC_0090`, `Rs 132.88`, `ts=1767252388`)
- **Undisclosed records kept private:** **`255`** (DPDP data-minimization alignment)
- **Inclusion proof size:** **`8` SHA-256 sibling hashes** (`O(log N)`)
- **RFC 6962 Merkle root (SHA-256):** `96168eb910c2f51a3ab137c977ebd034ccbc445a6596048c1a495c50817d570b`
- **Pinned trusted Ed25519 public key (`demo_trusted_pubkey.hex`):** `425d535a591b190b1b2c5d2fc717f20d1b3a91bbe49aacef98e203c362beb05c`

## Automated Forgery & Tamper Tests
- **Original packet (pinned key):** `valid = True`
- **1-paisa (`+Rs 0.01`) amount edit:** `valid = False` (`inclusion_proof_valid=False` — CAUGHT)
- **Full attacker re-sign (`+Rs 50,000` with new key):** `valid = False` (`signature_valid=False` — CAUGHT)

## Offline CLI Verification (Requires External Trusted Public Key)
```bash
python -m src.merkle_signer --verify-packet outputs/v2_3/v3_signed_merkle_packet.json --trusted-pubkey-file outputs/v2_3/demo_trusted_pubkey.hex
```
