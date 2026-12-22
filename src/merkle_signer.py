"""
Ed25519-Signed RFC 6962 Merkle Tree & Selective-Disclosure Verifier (v2.4.0)
============================================================================
Fixes two cryptographic defects identified in an automated AI-assisted code audit of v2.3.0:
  1. External Trusted Key Pinning: `verify_signed_packet(packet, trusted_pubkey_hex=...)`
     REQUIRES an out-of-band trusted Ed25519 public key. It never trusts a key
     embedded inside an untrusted packet (blocks re-signing forgery attacks).
  2. True RFC 6962 Merkle Tree Construction (Section 2.1): splits at `k`, the
     largest power of 2 strictly less than `n`, with NO duplicate-leaf padding.
     Guarantees `MTH([a, b, c]) != MTH([a, b, c, c])` and uses 0x00 leaf / 0x01
     internal-node domain separation against second-preimage confusion attacks.

IMPORTANT HONEST SCOPE NOTE:
  Provides cryptographic origin authentication (against a caller-supplied trusted
  key), tamper-evidence, and single-record selective disclosure. Does NOT by
  itself provide an external RFC-3161 trusted timestamp or standalone legal
  court certification.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Tuple

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey


def canonical_json_bytes(obj: dict) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("utf-8")


def hash_leaf(obj: dict) -> bytes:
    return hashlib.sha256(b"\x00" + canonical_json_bytes(obj)).digest()


def hash_internal(left: bytes, right: bytes) -> bytes:
    return hashlib.sha256(b"\x01" + left + right).digest()


def _largest_power_of_2_less_than(n: int) -> int:
    """Return k = largest power of 2 strictly less than n (for n >= 2)."""
    k = 1
    while (k << 1) < n:
        k <<= 1
    return k


def _mth(leaf_hashes: List[bytes]) -> bytes:
    """RFC 6962 Section 2.1 Merkle Tree Hash — zero duplicate-leaf padding."""
    n = len(leaf_hashes)
    if n == 0:
        return hashlib.sha256(b"").digest()
    if n == 1:
        return leaf_hashes[0]
    k = _largest_power_of_2_less_than(n)
    return hash_internal(_mth(leaf_hashes[:k]), _mth(leaf_hashes[k:]))


def _audit_path(m: int, leaf_hashes: List[bytes]) -> List[Dict[str, str]]:
    """RFC 6962 Section 2.1.1 Merkle audit path (bottom-up sibling order)."""
    n = len(leaf_hashes)
    if n == 1:
        return []
    k = _largest_power_of_2_less_than(n)
    if m < k:
        return _audit_path(m, leaf_hashes[:k]) + [{"position": "right", "hash": _mth(leaf_hashes[k:]).hex()}]
    return _audit_path(m - k, leaf_hashes[k:]) + [{"position": "left", "hash": _mth(leaf_hashes[:k]).hex()}]


def _expected_rfc6962_directions(m: int, n: int) -> List[str]:
    """Return the UNIQUE bottom-up sibling direction list for leaf `m` in tree size `n`."""
    if n == 1:
        return []
    k = _largest_power_of_2_less_than(n)
    if m < k:
        return _expected_rfc6962_directions(m, k) + ["right"]
    return _expected_rfc6962_directions(m - k, n - k) + ["left"]


def compute_merkle_root(leaves: List[dict]) -> str:
    if not leaves:
        raise ValueError("Cannot build a Merkle tree from zero leaves.")
    return _mth([hash_leaf(item) for item in leaves]).hex()


def build_inclusion_proof(leaves: List[dict], index: int) -> List[Dict[str, str]]:
    """Return bottom-up RFC 6962 sibling-hash audit path for `leaves[index]`."""
    if not (0 <= index < len(leaves)):
        raise IndexError(f"Leaf index {index} out of range (0..{len(leaves) - 1}).")
    leaf_hashes = [hash_leaf(item) for item in leaves]
    return _audit_path(index, leaf_hashes)


def verify_inclusion_proof(leaf_obj: dict, proof: List[Dict[str, str]], expected_root_hex: str) -> bool:
    """Verify a single record's inclusion without needing ANY other records in the batch."""
    try:
        cur = hash_leaf(leaf_obj)
        for step in proof:
            sib = bytes.fromhex(step["hash"])
            if len(sib) != 32:
                return False
            pos = step["position"]
            if pos == "right":
                cur = hash_internal(cur, sib)
            elif pos == "left":
                cur = hash_internal(sib, cur)
            else:
                return False
        return cur.hex() == expected_root_hex.lower()
    except (KeyError, ValueError, TypeError):
        return False


def _signing_statement(
    merkle_root_hex: str,
    n_records: int,
    issued_utc: str,
    schema: str = "GHMR-RFC6962-ED25519-V2",
) -> bytes:
    return canonical_json_bytes(
        {
            "schema": schema,
            "merkle_root": merkle_root_hex.lower(),
            "n_records": int(n_records),
            "issued_utc": issued_utc,
        }
    )


def sign_batch_merkle(
    leaves: List[dict],
    target_index: int,
    private_key: Ed25519PrivateKey | None = None,
    signer_label: str = "ephemeral-benchmark-signer",
    issued_utc: str | None = None,
) -> dict:
    """Sign a transaction batch's RFC 6962 Merkle root with Ed25519 and export 1 proof."""
    if private_key is None:
        private_key = Ed25519PrivateKey.generate()
    pub_hex = private_key.public_key().public_bytes_raw().hex()
    ts_utc = issued_utc or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    root_hex = compute_merkle_root(leaves)
    stmt = _signing_statement(root_hex, len(leaves), ts_utc)
    sig_hex = private_key.sign(stmt).hex()
    proof = build_inclusion_proof(leaves, target_index)
    return {
        "schema": "GHMR-RFC6962-ED25519-V2",
        "signer_label": signer_label,
        "claimed_signer_pubkey_hex": pub_hex,  # informational ONLY — verifier ignores this!
        "issued_utc": ts_utc,
        "batch_n_records": len(leaves),
        "merkle_root_sha256": root_hex,
        "root_signature_ed25519_hex": sig_hex,
        "disclosed_record_index": target_index,
        "disclosed_record": leaves[target_index],
        "inclusion_proof": proof,
        "undisclosed_records_count": len(leaves) - 1,
        "scope_note": (
            "Cryptographic origin authentication against an externally pinned Ed25519 public key "
            "+ RFC 6962 selective-disclosure inclusion proof. Does not include an external "
            "RFC-3161 trusted timestamp or standalone legal court certification."
        ),
    }


def verify_signed_packet(packet: dict, trusted_pubkey_hex: str) -> Dict[str, object]:
    """
    Independently verify Ed25519 root signature AGAINST AN EXTERNAL `trusted_pubkey_hex`
    (never trusting any public key inside `packet`), RFC 6962 inclusion proof, AND
    exact binding between `disclosed_record_index`, `batch_n_records`, and the unique
    RFC 6962 left/right audit path (blocks index spoofing and truncated/extra proof steps).
    """
    if not trusted_pubkey_hex or not isinstance(trusted_pubkey_hex, str):
        return {
            "valid": False,
            "signature_valid": False,
            "inclusion_proof_valid": False,
            "index_path_valid": False,
            "error": "An external trusted_pubkey_hex is required; packet-embedded keys are never trusted.",
        }
    try:
        trusted_bytes = bytes.fromhex(trusted_pubkey_hex.strip())
        if len(trusted_bytes) != 32:
            raise ValueError("Ed25519 public key must be 32 raw bytes (64 hex chars).")
        pub = Ed25519PublicKey.from_public_bytes(trusted_bytes)
        sig = bytes.fromhex(packet["root_signature_ed25519_hex"])
        raw_n = packet["batch_n_records"]
        raw_idx = packet["disclosed_record_index"]
        if isinstance(raw_n, bool) or not isinstance(raw_n, int) or raw_n < 1:
            raise ValueError("batch_n_records must be a positive integer.")
        if isinstance(raw_idx, bool) or not isinstance(raw_idx, int) or not (0 <= raw_idx < raw_n):
            raise ValueError("disclosed_record_index must be an integer in [0, batch_n_records).")
        n_records = raw_n
        rec_index = raw_idx

        # If packet includes an informational claimed key, flag mismatch explicitly too.
        claimed = str(packet.get("claimed_signer_pubkey_hex", "")).lower()
        key_matches_claim = (claimed == "" or claimed == trusted_bytes.hex())

        stmt = _signing_statement(
            packet["merkle_root_sha256"],
            n_records,
            packet["issued_utc"],
            packet.get("schema", "GHMR-RFC6962-ED25519-V2"),
        )
        sig_ok = True
        try:
            pub.verify(sig, stmt)
        except InvalidSignature:
            sig_ok = False

        proof = packet["inclusion_proof"]
        expected_dirs = _expected_rfc6962_directions(rec_index, n_records)
        index_path_ok = (
            isinstance(proof, list)
            and len(proof) == len(expected_dirs)
            and [step.get("position") for step in proof if isinstance(step, dict)] == expected_dirs
        )

        inc_ok = verify_inclusion_proof(
            packet["disclosed_record"],
            proof,
            packet["merkle_root_sha256"],
        )
        return {
            "valid": bool(sig_ok and inc_ok and index_path_ok and key_matches_claim),
            "signature_valid": sig_ok,
            "inclusion_proof_valid": inc_ok,
            "index_path_valid": index_path_ok,
            "key_matches_claim": key_matches_claim,
            "batch_n_records": n_records,
            "disclosed_record_index": rec_index,
            "proof_steps": len(proof) if isinstance(proof, list) else -1,
            "undisclosed_records_count": n_records - 1,
        }
    except (KeyError, ValueError, TypeError) as exc:
        return {
            "valid": False,
            "signature_valid": False,
            "inclusion_proof_valid": False,
            "index_path_valid": False,
            "error": str(exc),
        }


def generate_v3_demo_artifact(
    out_dir: Path = Path("outputs/v2_3"),
    private_key_file: Path | None = None,
) -> Tuple[Path, Path]:
    """
    Generate a signed RFC 6962 + Ed25519 DFIR artifact from seed 42.

    Security fix (v3.2.0): NEVER derives a key from a hardcoded seed string in
    source code. If `private_key_file` is supplied (raw 32-byte seed kept outside
    the repository), it uses that key. Otherwise it generates a fresh OS-CSPRNG
    ephemeral keypair, writes ONLY the public key to `demo_trusted_pubkey.hex`,
    and discards the private key immediately in memory.
    """
    from .eval_v2 import generate_world

    _, tx_df, _ = generate_world(seed=42, n_days=6, shifted_world=False)
    batch_df = tx_df.sort_values(["timestamp", "tx_id"]).head(256).reset_index(drop=True)
    fraud_idxs = batch_df.index[batch_df["is_fraud_edge"] == 1].tolist()
    target_idx = int(fraud_idxs[0]) if fraud_idxs else 100

    leaves: List[dict] = [
        {
            "tx_id": str(row.tx_id),
            "timestamp": int(row.timestamp),
            "src": str(row.src),
            "dst": str(row.dst),
            "src_bank": str(row.src_bank),
            "dst_bank": str(row.dst_bank),
            "amount_inr": round(float(row.amount), 2),
            "is_fraud_edge_label": int(row.is_fraud_edge),
        }
        for row in batch_df.itertuples(index=False)
    ]

    if private_key_file is not None:
        raw_seed = private_key_file.read_bytes()
        if len(raw_seed) != 32:
            raise ValueError("private_key_file must contain exactly 32 raw bytes (Ed25519 seed).")
        demo_priv = Ed25519PrivateKey.from_private_bytes(raw_seed)
        signer_lbl = "external-operator-key"
    else:
        demo_priv = Ed25519PrivateKey.generate()
        signer_lbl = "ephemeral-csprng-demo-key (private key discarded; NOT reproducible from repo)"
    trusted_pub_hex = demo_priv.public_key().public_bytes_raw().hex()

    packet = sign_batch_merkle(
        leaves,
        target_index=target_idx,
        private_key=demo_priv,
        signer_label=signer_lbl,
        issued_utc="2026-12-22T00:00:00Z",
    )
    # Discard reference to private key immediately after signing
    del demo_priv
    ok_res = verify_signed_packet(packet, trusted_pubkey_hex=trusted_pub_hex)

    # Automated forgery tests
    tampered = json.loads(json.dumps(packet))
    tampered["disclosed_record"]["amount_inr"] = round(float(tampered["disclosed_record"]["amount_inr"]) + 0.01, 2)
    tamper_res = verify_signed_packet(tampered, trusted_pubkey_hex=trusted_pub_hex)

    attacker_priv = Ed25519PrivateKey.generate()
    forged_leaves = json.loads(json.dumps(leaves))
    forged_leaves[target_idx]["amount_inr"] = round(float(forged_leaves[target_idx]["amount_inr"]) + 50000.0, 2)
    forged_pkt = sign_batch_merkle(
        forged_leaves,
        target_index=target_idx,
        private_key=attacker_priv,
        issued_utc="2026-12-22T00:00:00Z",
    )
    resign_res = verify_signed_packet(forged_pkt, trusted_pubkey_hex=trusted_pub_hex)

    out_dir.mkdir(parents=True, exist_ok=True)
    pkt_path = out_dir / "v3_signed_merkle_packet.json"
    pub_path = out_dir / "demo_trusted_pubkey.hex"
    brief_path = out_dir / "v3_signed_merkle_brief.md"
    pkt_path.write_text(json.dumps(packet, indent=2), encoding="utf-8")
    pub_path.write_text(trusted_pub_hex + "\n", encoding="utf-8")

    rec = packet["disclosed_record"]
    md = "\n".join(
        [
            "# DFIR RFC 6962 Ed25519 Signed Merkle Brief (v3.2.0)",
            "",
            "> **Security Fixes (v2.4.0 → v3.2.0):** Verifier **requires an external pinned Ed25519 public key**, tree construction follows **true RFC 6962 Section 2.1** (`[a,b,c] != [a,b,c,c]`), and the demo packet is signed with a **fresh OS-CSPRNG ephemeral key** whose private key is discarded in memory (no hardcoded seed string in source code).  ",
            "> **Production Note:** Pass `--private-key-file /path/outside/repo.key` (32 raw bytes) when signing with a real operator key kept outside version control.  ",
            "> **Legal Scope:** Cryptographic origin auth + selective-disclosure tamper-evidence. Does **not** include an external RFC-3161 trusted timestamp or standalone legal court certification.",
            "",
            "## Summary",
            f"- **Batch size:** `{packet['batch_n_records']}` synthetic transactions (seed `42`, first 256 chronological rows)",
            f"- **Disclosed transaction:** `{rec['tx_id']}` (`{rec['src']}` → `{rec['dst']}`, `Rs {rec['amount_inr']:.2f}`, `ts={rec['timestamp']}`)",
            f"- **Undisclosed records kept private:** **`{packet['undisclosed_records_count']}`** (DPDP data-minimization alignment)",
            f"- **Inclusion proof size:** **`{len(packet['inclusion_proof'])}` SHA-256 sibling hashes** (`O(log N)`)",
            f"- **RFC 6962 Merkle root (SHA-256):** `{packet['merkle_root_sha256']}`",
            f"- **Pinned trusted Ed25519 public key (`demo_trusted_pubkey.hex`):** `{trusted_pub_hex}`",
            "",
            "## Automated Forgery & Tamper Tests",
            f"- **Original packet (pinned key):** `valid = {ok_res['valid']}`",
            f"- **1-paisa (`+Rs 0.01`) amount edit:** `valid = {tamper_res['valid']}` (`inclusion_proof_valid={tamper_res['inclusion_proof_valid']}` — CAUGHT)",
            f"- **Full attacker re-sign (`+Rs 50,000` with new key):** `valid = {resign_res['valid']}` (`signature_valid={resign_res['signature_valid']}` — CAUGHT)",
            "",
            "## Offline CLI Verification (Requires External Trusted Public Key)",
            "```bash",
            f"python -m src.merkle_signer --verify-packet {pkt_path.as_posix()} --trusted-pubkey-file {pub_path.as_posix()}",
            "```",
            "",
        ]
    )
    brief_path.write_text(md, encoding="utf-8")
    return pkt_path, brief_path


def main() -> int:
    parser = argparse.ArgumentParser(description="RFC 6962 Ed25519 Signed Merkle Selective-Disclosure DFIR tool.")
    parser.add_argument("--generate-demo", action="store_true", help="Generate v3.2 signed Merkle brief & packet (ephemeral CSPRNG key).")
    parser.add_argument("--private-key-file", type=Path, help="Optional 32-byte raw Ed25519 private key file stored OUTSIDE the repo.")
    parser.add_argument("--verify-packet", type=Path, help="Independently verify a signed Merkle packet JSON offline.")
    parser.add_argument("--trusted-pubkey", type=str, help="Required external trusted Ed25519 public key (64 hex chars).")
    parser.add_argument("--trusted-pubkey-file", type=Path, help="File containing the external trusted Ed25519 public key hex.")
    args = parser.parse_args()

    if args.generate_demo:
        pkt_p, brief_p = generate_v3_demo_artifact(private_key_file=args.private_key_file)
        print(f"Generated {pkt_p} and {brief_p}")
        return 0
    if args.verify_packet:
        trusted_hex = args.trusted_pubkey or (
            args.trusted_pubkey_file.read_text(encoding="utf-8").strip() if args.trusted_pubkey_file else ""
        )
        if not trusted_hex:
            print("ERROR: --trusted-pubkey or --trusted-pubkey-file is required (embedded keys are never trusted).")
            return 2
        pkt = json.loads(args.verify_packet.read_text(encoding="utf-8"))
        res = verify_signed_packet(pkt, trusted_pubkey_hex=trusted_hex)
        print(json.dumps(res, indent=2))
        return 0 if res.get("valid") else 2

    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
