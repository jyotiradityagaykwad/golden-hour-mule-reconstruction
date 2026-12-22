"""Unit tests for Ed25519-Signed Merkle Tree & Selective-Disclosure Proofs (v2.3.0)."""

from __future__ import annotations

import copy
import sys
import unittest
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.merkle_signer import (
    build_inclusion_proof,
    compute_merkle_root,
    hash_internal,
    hash_leaf,
    sign_batch_merkle,
    verify_inclusion_proof,
    verify_signed_packet,
)


class TestMerkleSigner(unittest.TestCase):
    def _sample_leaves(self, n: int):
        return [{"tx_id": f"T{i}", "amount_inr": round(100.0 + i * 13.5, 2), "src": f"A{i}", "dst": f"B{i}"} for i in range(n)]

    def test_single_even_and_odd_trees(self):
        for n in (1, 2, 3, 5, 8, 17):
            leaves = self._sample_leaves(n)
            root = compute_merkle_root(leaves)
            for idx in (0, n // 2, n - 1):
                proof = build_inclusion_proof(leaves, idx)
                self.assertTrue(verify_inclusion_proof(leaves[idx], proof, root))

    def test_domain_separation_prevents_leaf_node_confusion(self):
        obj = {"tx_id": "X", "amount_inr": 10.0}
        lh = hash_leaf(obj)
        ih = hash_internal(lh, lh)
        self.assertNotEqual(lh, ih)

    def test_signed_packet_verification_and_tamper_detection(self):
        leaves = self._sample_leaves(16)
        pkt = sign_batch_merkle(leaves, target_index=7)
        self.assertEqual(pkt["undisclosed_records_count"], 15)
        self.assertEqual(len(pkt["inclusion_proof"]), 4)  # log2(16)
        self.assertTrue(verify_signed_packet(pkt)["valid"])

        # 1. One-paisa edit on disclosed record -> caught by inclusion proof
        bad_amt = copy.deepcopy(pkt)
        bad_amt["disclosed_record"]["amount_inr"] += 0.01
        r1 = verify_signed_packet(bad_amt)
        self.assertFalse(r1["valid"])
        self.assertFalse(r1["inclusion_proof_valid"])

        # 2. Wrong Ed25519 signer public key -> caught by signature check
        bad_key = copy.deepcopy(pkt)
        bad_key["signer_ed25519_pubkey_hex"] = Ed25519PrivateKey.generate().public_key().public_bytes_raw().hex()
        r2 = verify_signed_packet(bad_key)
        self.assertFalse(r2["valid"])
        self.assertFalse(r2["signature_valid"])

        # 3. Corrupted sibling hash in proof -> caught by inclusion proof
        bad_sib = copy.deepcopy(pkt)
        s = bad_sib["inclusion_proof"][0]["hash"]
        bad_sib["inclusion_proof"][0]["hash"] = ("0" if s[0] != "0" else "1") + s[1:]
        self.assertFalse(verify_signed_packet(bad_sib)["valid"])


if __name__ == "__main__":
    unittest.main()
