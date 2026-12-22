"""Unit & forgery regression tests for RFC 6962 Ed25519 Merkle Signer (v2.4.0)."""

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


class TestMerkleSignerRFC6962(unittest.TestCase):
    def _sample_leaves(self, n: int):
        return [{"tx_id": f"T{i}", "amount_inr": round(100.0 + i * 13.5, 2), "src": f"A{i}", "dst": f"B{i}"} for i in range(n)]

    def test_single_even_and_odd_trees(self):
        for n in (1, 2, 3, 5, 6, 7, 8, 9, 17):
            leaves = self._sample_leaves(n)
            root = compute_merkle_root(leaves)
            for idx in (0, n // 2, n - 1):
                proof = build_inclusion_proof(leaves, idx)
                self.assertTrue(verify_inclusion_proof(leaves[idx], proof, root))

    def test_rfc6962_no_duplicate_leaf_collision(self):
        """[a, b, c] and [a, b, c, c] MUST produce distinct RFC 6962 Merkle roots."""
        abc = self._sample_leaves(3)
        abcc = abc + [copy.deepcopy(abc[-1])]
        self.assertNotEqual(compute_merkle_root(abc), compute_merkle_root(abcc))

    def test_domain_separation_prevents_leaf_node_confusion(self):
        obj = {"tx_id": "X", "amount_inr": 10.0}
        lh = hash_leaf(obj)
        ih = hash_internal(lh, lh)
        self.assertNotEqual(lh, ih)

    def test_signed_packet_requires_external_trusted_key_and_blocks_resign_forgery(self):
        bank_priv = Ed25519PrivateKey.generate()
        bank_pub_hex = bank_priv.public_key().public_bytes_raw().hex()

        leaves = self._sample_leaves(16)
        pkt = sign_batch_merkle(leaves, target_index=7, private_key=bank_priv)
        self.assertEqual(pkt["undisclosed_records_count"], 15)
        self.assertEqual(len(pkt["inclusion_proof"]), 4)
        self.assertTrue(verify_signed_packet(pkt, trusted_pubkey_hex=bank_pub_hex)["valid"])

        # 1. Missing external trusted key -> REJECTED
        self.assertFalse(verify_signed_packet(pkt, trusted_pubkey_hex="")["valid"])

        # 2. Attacker alters amount AND re-signs whole batch with attacker's own key -> REJECTED!
        attacker_priv = Ed25519PrivateKey.generate()
        forged_leaves = copy.deepcopy(leaves)
        forged_leaves[7]["amount_inr"] += 99999.00
        forged_pkt = sign_batch_merkle(forged_leaves, target_index=7, private_key=attacker_priv)
        res_forgery = verify_signed_packet(forged_pkt, trusted_pubkey_hex=bank_pub_hex)
        self.assertFalse(res_forgery["valid"])
        self.assertFalse(res_forgery["signature_valid"])
        self.assertFalse(res_forgery["key_matches_claim"])

        # 3. One-paisa edit on disclosed record -> CAUGHT by inclusion proof
        bad_amt = copy.deepcopy(pkt)
        bad_amt["disclosed_record"]["amount_inr"] += 0.01
        r_amt = verify_signed_packet(bad_amt, trusted_pubkey_hex=bank_pub_hex)
        self.assertFalse(r_amt["valid"])
        self.assertFalse(r_amt["inclusion_proof_valid"])

        # 4. Wrong batch_n_records -> CAUGHT by signature check
        bad_n = copy.deepcopy(pkt)
        bad_n["batch_n_records"] = 17
        r_n = verify_signed_packet(bad_n, trusted_pubkey_hex=bank_pub_hex)
        self.assertFalse(r_n["valid"])
        self.assertFalse(r_n["signature_valid"])

        # 5. Corrupted sibling hash in proof -> CAUGHT by inclusion proof
        bad_sib = copy.deepcopy(pkt)
        s = bad_sib["inclusion_proof"][0]["hash"]
        bad_sib["inclusion_proof"][0]["hash"] = ("0" if s[0] != "0" else "1") + s[1:]
        self.assertFalse(verify_signed_packet(bad_sib, trusted_pubkey_hex=bank_pub_hex)["valid"])


if __name__ == "__main__":
    unittest.main()
