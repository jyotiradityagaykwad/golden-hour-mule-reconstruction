"""
Ed25519-Signed Merkle Tree & Selective-Disclosure Forensic Verifier (v2.3.0)
============================================================================
Upgrades Paper #1's plain SHA-256 hash chain with:
  1. Domain-separated SHA-256 Merkle Tree (RFC 6962-style 0x00 leaf / 0x01 node
     prefixes to prevent second-preimage leaf-vs-node confusion attacks).
  2. Ed25519 asymmetric digital signature over the canonical Merkle root + UTC
     timestamp + schema version (binds the root to a verifiable signer key).
  3. Selective-disclosure inclusion proofs: prove ONE flagged transaction belongs
     to the signed batch WITHOUT revealing any other innocent customer records
     (aligns with data-minimization goals under India's DPDP Act, 2023).

IMPORTANT HONEST SCOPE NOTE:
  Provides cryptographic origin authentication, tamper-evidence, and single-record
  selective disclosure. Does NOT by itself provide an external trusted timestamp
  (RFC-3161 TSA / public-ledger anchor) or standalone statutory court certification.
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


def build_merkle_levels(leaves: List[dict]) -> List[List[bytes]]:
    if not leaves:
        raise ValueError("Cannot build a Merkle tree from zero leaves.")
    levels: List[List[bytes]] = [[hash_leaf(item) for item in leaves]]
    while len(levels[-1]) > 1:
        cur = levels[-1]
        if len(cur) % 2 == 1:
            cur = cur + [cur[-1]]  # standard odd-leaf duplication
        nxt = [hash_internal(cur[i], cur[i + 1]) for i in range(0, len(cur), 2)]
        levels.append(nxt)
    return levels


def compute_merkle_root(leaves: List[dict]) -> str:
    return build_merkle_levels(leaves)[-1][0].hex()


def build_inclusion_proof(leaves: List[dict], index: int) -> List[Dict[str, str]]:
    """Return sibling-hash audit path proving `leaves[index]` lies under the Merkle root."""
    if not (0 <= index < len(leaves)):
        raise IndexError(f"Leaf index {index} out of range (0..{len(leaves) - 1}).")
    levels = build_merkle_levels(leaves)
    proof: List[Dict[str, str]] = []
    idx = index
    for level in levels[:-1]:
        padded = level + ([level[-1]] if len(level) % 2 == 1 else [])
        if idx % 2 == 0:
            proof.append({"position": "right", "hash": padded[idx + 1].hex()})
        else:
            proof.append({"position": "left", "hash": padded[idx - 1].hex()})
        idx //= 2
    return proof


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


def _signing_statement(merkle_root_hex: str, n_records: int, issued_utc: str, schema: str = "GHMR-MERKLE-ED25519-V1") -> bytes:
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
    """Sign a transaction batch's Merkle root with Ed25519 and export 1 selective-disclosure proof."""
    if private_key is None:
        private_key = Ed25519PrivateKey.generate()
    pub_hex = private_key.public_key().public_bytes_raw().hex()
    ts_utc = issued_utc or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    root_hex = compute_merkle_root(leaves)
    stmt = _signing_statement(root_hex, len(leaves), ts_utc)
    sig_hex = private_key.sign(stmt).hex()
    proof = build_inclusion_proof(leaves, target_index)
    return {
        "schema": "GHMR-MERKLE-ED25519-V1",
        "signer_label": signer_label,
        "signer_ed25519_pubkey_hex": pub_hex,
        "issued_utc": ts_utc,
        "batch_n_records": len(leaves),
        "merkle_root_sha256": root_hex,
        "root_signature_ed25519_hex": sig_hex,
        "disclosed_record_index": target_index,
        "disclosed_record": leaves[target_index],
        "inclusion_proof": proof,
        "undisclosed_records_count": len(leaves) - 1,
        "scope_note": (
            "Cryptographic origin authentication + selective-disclosure inclusion proof. "
            "Does not include an external RFC-3161 trusted timestamp or standalone legal court certification."
        ),
    }


def verify_signed_packet(packet: dict) -> Dict[str, object]:
    """Independently verify both Ed25519 root signature AND selective-disclosure inclusion proof."""
    try:
        pub = Ed25519PublicKey.from_public_bytes(bytes.fromhex(packet["signer_ed25519_pubkey_hex"]))
        sig = bytes.fromhex(packet["root_signature_ed25519_hex"])
        stmt = _signing_statement(
            packet["merkle_root_sha256"],
            packet["batch_n_records"],
            packet["issued_utc"],
            packet.get("schema", "GHMR-MERKLE-ED25519-V1"),
        )
        sig_ok = True
        try:
            pub.verify(sig, stmt)
        except InvalidSignature:
            sig_ok = False

        inc_ok = verify_inclusion_proof(
            packet["disclosed_record"],
            packet["inclusion_proof"],
            packet["merkle_root_sha256"],
        )
        return {
            "valid": bool(sig_ok and inc_ok),
            "signature_valid": sig_ok,
            "inclusion_proof_valid": inc_ok,
            "batch_n_records": int(packet["batch_n_records"]),
            "proof_steps": len(packet["inclusion_proof"]),
            "undisclosed_records_count": int(packet["batch_n_records"]) - 1,
        }
    except (KeyError, ValueError, TypeError) as exc:
        return {"valid": False, "signature_valid": False, "inclusion_proof_valid": False, "error": str(exc)}


def generate_v3_demo_artifact(out_dir: Path = Path("outputs/v2_3")) -> Tuple[Path, Path]:
    """Generate a reproducible v3 signed Merkle selective-disclosure DFIR artifact from seed 42."""
    from .eval_v2 import generate_world

    _, tx_df, _ = generate_world(seed=42, n_days=6, shifted_world=False)
    batch_df = tx_df.sort_values(["timestamp", "tx_id"]).head(256).reset_index(drop=True)
    # Pick first flagged fraud hop in the batch if present, else index 100
    fraud_idxs = batch_df.index[batch_df["is_fraud_edge"] == 1].tolist()
    target_idx = int(fraud_idxs[0]) if fraud_idxs else 100

    leaves: List[dict] = []
    for row in batch_df.itertuples(index=False):
        leaves.append(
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
        )

    # Deterministic benchmark-only Ed25519 key (NEVER for live production!)
    demo_seed = hashlib.sha256(b"GHMR-V2.3-BENCHMARK-DEMO-SIGNER-KEY").digest()
    demo_priv = Ed25519PrivateKey.from_private_bytes(demo_seed)
    packet = sign_batch_merkle(
        leaves,
        target_index=target_idx,
        private_key=demo_priv,
        signer_label="ghmr-v2.3-synthetic-demo-key (NOT production)",
        issued_utc="2026-12-22T00:00:00Z",
    )
    ok_res = verify_signed_packet(packet)

    # Run automated 1-paisa tamper test
    tampered = json.loads(json.dumps(packet))
    tampered["disclosed_record"]["amount_inr"] = round(float(tampered["disclosed_record"]["amount_inr"]) + 0.01, 2)
    tamper_res = verify_signed_packet(tampered)

    # Run wrong-key signature test
    wrong_key = Ed25519PrivateKey.generate().public_key().public_bytes_raw().hex()
    wrong_pkt = json.loads(json.dumps(packet))
    wrong_pkt["signer_ed25519_pubkey_hex"] = wrong_key
    wrong_res = verify_signed_packet(wrong_pkt)

    out_dir.mkdir(parents=True, exist_ok=True)
    pkt_path = out_dir / "v3_signed_merkle_packet.json"
    brief_path = out_dir / "v3_signed_merkle_brief.md"
    pkt_path.write_text(json.dumps(packet, indent=2), encoding="utf-8")

    rec = packet["disclosed_record"]
    md = "\n".join(
        [
            "# DFIR Signed Merkle Selective-Disclosure Brief (v2.3.0 — Generated Directly from v2/v3 Pipeline)",
            "",
            "> **Note:** Replaces reliance on the archived v1 single-seed brief (`STD_0015_case_brief.md`) for upcoming v3.0.0 submissions.  ",
            "> **Signer Key Warning:** Uses a deterministic **benchmark demo Ed25519 key** (public key only stored here; never use in production).  ",
            "> **Legal Scope:** Cryptographic origin authentication + selective-disclosure tamper-evidence. Does **not** include an external RFC-3161 trusted timestamp or standalone legal court certification.",
            "",
            "## Summary",
            f"- **Batch size:** `{packet['batch_n_records']}` synthetic transactions (seed `42`, first 256 chronological rows)",
            f"- **Disclosed transaction:** `{rec['tx_id']}` (`{rec['src']}` → `{rec['dst']}`, `Rs {rec['amount_inr']:.2f}`, `ts={rec['timestamp']}`)",
            f"- **Undisclosed records kept private:** **`{packet['undisclosed_records_count']}`** (DPDP data-minimization alignment)",
            f"- **Inclusion proof size:** **`{len(packet['inclusion_proof'])}` SHA-256 sibling hashes** (`O(log N)`)",
            f"- **Merkle root (SHA-256):** `{packet['merkle_root_sha256']}`",
            f"- **Ed25519 public key:** `{packet['signer_ed25519_pubkey_hex']}`",
            "",
            "## Automated Verification & Tamper Tests",
            f"- **Original packet:** `valid = {ok_res['valid']}` (`signature_valid={ok_res['signature_valid']}`, `inclusion_proof_valid={ok_res['inclusion_proof_valid']}`)",
            f"- **1-paisa (`+Rs 0.01`) amount edit:** `valid = {tamper_res['valid']}` (`inclusion_proof_valid={tamper_res['inclusion_proof_valid']}` — CAUGHT)",
            f"- **Substituted Ed25519 public key:** `valid = {wrong_res['valid']}` (`signature_valid={wrong_res['signature_valid']}` — CAUGHT)",
            "",
            "## Offline CLI Verification",
            "```bash",
            f"python -m src.merkle_signer --verify-packet {pkt_path.as_posix()}",
            "```",
            "",
        ]
    )
    brief_path.write_text(md, encoding="utf-8")
    return pkt_path, brief_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Ed25519 Signed Merkle Selective-Disclosure DFIR tool.")
    parser.add_argument("--generate-demo", action="store_true", help="Generate v3 synthetic signed Merkle brief & packet.")
    parser.add_argument("--verify-packet", type=Path, help="Independently verify a signed Merkle packet JSON offline.")
    args = parser.parse_args()

    if args.generate_demo:
        pkt_p, brief_p = generate_v3_demo_artifact()
        print(f"Generated {pkt_p} and {brief_p}")
        return 0
    if args.verify_packet:
        pkt = json.loads(args.verify_packet.read_text(encoding="utf-8"))
        res = verify_signed_packet(pkt)
        print(json.dumps(res, indent=2))
        return 0 if res.get("valid") else 2

    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
