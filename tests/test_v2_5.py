"""Unit tests for v2.5.0 hardened simulator features."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.eval_v2_5 import generate_world_v25


class TestV25HardenedSimulator(unittest.TestCase):
    def test_cashout_accounts_have_legitimate_traffic(self):
        acc, tx, _ = generate_world_v25(seed=42, n_days=6, shifted_world=False, cashout_bg_traffic=True, harder_overlap=True)
        ext_ids = set(acc[acc["archetype"] == "cashout_exit"]["account_id"])
        benign_to_ext = int(((tx["dst"].isin(ext_ids)) & (tx["is_fraud_edge"] == 0)).sum())
        benign_from_ext = int(((tx["src"].isin(ext_ids)) & (tx["is_fraud_edge"] == 0)).sum())
        self.assertGreater(benign_to_ext, 50, "EXT_* accounts must receive legitimate background inflows in v2.5.0")
        self.assertGreater(benign_from_ext, 10, "EXT_* accounts should also send legitimate return/settlement payouts")

    def test_disjoint_hardened_ood_world(self):
        acc_std, _, meta_std = generate_world_v25(seed=42, n_days=6, shifted_world=False)
        acc_ood, _, meta_ood = generate_world_v25(seed=2042, n_days=6, shifted_world=True)
        self.assertEqual(len(set(acc_std["account_id"]) & set(acc_ood["account_id"])), 0)
        self.assertEqual(len(set(meta_std.keys()) & set(meta_ood.keys())), 0)


if __name__ == "__main__":
    unittest.main()
