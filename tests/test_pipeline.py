"""
Formal Unit Tests for Paper #1 (`paper1_upi_mule`)
===================================================
Verifies the core scientific & forensic guarantees:
  1. Zero future leakage: appending/modifying future transactions cannot change
     any extracted feature of an earlier transaction.
  2. Exit-channel masking: CRYPTO_ATM_EXIT produces identical features to UPI_P2P.
  3. Disjoint synthetic OOD world: zero shared account IDs with standard world.
  4. SHA-256 hash-chain integrity: valid chain passes; 1-paisa edit is caught.
  5. Bootstrap CI bounds: percentages stay within [0, 100] and delays >= 0.
  6. Same-timestamp batch isolation: simultaneous transactions do not leak into
     one another and remain invariant to tx_id order.
  7. External adapter & timestamp-boundary split: zero timestamp overlap across
     train/val/test splits.
"""

from __future__ import annotations

import copy
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.eval_v2 import bootstrap_ci95, generate_world
from src.features import ALL_FEATURES, extract_temporal_edge_features
from src.forensic_export import build_hash_chain, verify_hash_chain


class TestLeakageAndIntegrity(unittest.TestCase):
    def _tiny_world(self):
        accounts = pd.DataFrame(
            [
                {"account_id": "A", "bank_id": "BANK_A", "archetype": "user", "account_age_days": 300},
                {"account_id": "B", "bank_id": "BANK_B", "archetype": "user", "account_age_days": 200},
                {"account_id": "C", "bank_id": "BANK_C", "archetype": "merchant", "account_age_days": 500},
            ]
        )
        txs = pd.DataFrame(
            [
                {
                    "tx_id": "T1", "timestamp": 1000, "day": 1, "src": "A", "dst": "B",
                    "src_bank": "BANK_A", "dst_bank": "BANK_B", "cross_bank": 1,
                    "amount": 5000.0, "channel": "UPI_P2P", "scenario": "benign",
                    "case_id": "BENIGN", "role_src": 0, "role_dst": 0,
                    "is_fraud_edge": 0, "hop_num": 0, "is_cashout": 0,
                },
                {
                    "tx_id": "T2", "timestamp": 1050, "day": 1, "src": "B", "dst": "C",
                    "src_bank": "BANK_B", "dst_bank": "BANK_C", "cross_bank": 1,
                    "amount": 4800.0, "channel": "UPI_P2P", "scenario": "benign",
                    "case_id": "BENIGN", "role_src": 0, "role_dst": 0,
                    "is_fraud_edge": 0, "hop_num": 0, "is_cashout": 0,
                },
            ]
        )
        return accounts, txs

    def test_no_future_leakage(self):
        accounts, txs = self._tiny_world()
        f1 = extract_temporal_edge_features(txs, accounts)

        future = pd.DataFrame(
            [
                {
                    "tx_id": "T3", "timestamp": 1100, "day": 1, "src": "B", "dst": "A",
                    "src_bank": "BANK_B", "dst_bank": "BANK_A", "cross_bank": 1,
                    "amount": 999999.0, "channel": "UPI_P2P", "scenario": "digital_arrest",
                    "case_id": "X1", "role_src": 2, "role_dst": 2,
                    "is_fraud_edge": 1, "hop_num": 2, "is_cashout": 0,
                }
            ]
        )
        f2 = extract_temporal_edge_features(pd.concat([txs, future], ignore_index=True), accounts)
        np.testing.assert_allclose(
            f1[ALL_FEATURES].to_numpy(float),
            f2.iloc[:2][ALL_FEATURES].to_numpy(float),
            atol=1e-12,
        )

    def test_same_timestamp_batch_no_leakage(self):
        accounts, _ = self._tiny_world()
        sim_txs = pd.DataFrame(
            [
                {
                    "tx_id": "T1", "timestamp": 1000, "day": 1, "src": "A", "dst": "B",
                    "src_bank": "BANK_A", "dst_bank": "BANK_B", "cross_bank": 1,
                    "amount": 5000.0, "channel": "UPI_P2P", "scenario": "benign",
                    "case_id": "BENIGN", "role_src": 0, "role_dst": 0,
                    "is_fraud_edge": 0, "hop_num": 0, "is_cashout": 0,
                },
                {
                    "tx_id": "T2", "timestamp": 1000, "day": 1, "src": "B", "dst": "C",
                    "src_bank": "BANK_B", "dst_bank": "BANK_C", "cross_bank": 1,
                    "amount": 4800.0, "channel": "UPI_P2P", "scenario": "benign",
                    "case_id": "BENIGN", "role_src": 0, "role_dst": 0,
                    "is_fraud_edge": 0, "hop_num": 0, "is_cashout": 0,
                },
            ]
        )
        # Adding a third transaction at t=1100 should see BOTH t=1000 events as history,
        # while the two t=1000 events must NOT see each other.
        next_tx = pd.DataFrame(
            [
                {
                    "tx_id": "T3", "timestamp": 1100, "day": 1, "src": "B", "dst": "C",
                    "src_bank": "BANK_B", "dst_bank": "BANK_C", "cross_bank": 1,
                    "amount": 1200.0, "channel": "UPI_P2P", "scenario": "benign",
                    "case_id": "BENIGN", "role_src": 0, "role_dst": 0,
                    "is_fraud_edge": 0, "hop_num": 0, "is_cashout": 0,
                }
            ]
        )
        f_ab = extract_temporal_edge_features(pd.concat([sim_txs, next_tx], ignore_index=True), accounts)

        # Swap tx_id order within timestamp 1000
        sim_rev = sim_txs.copy()
        sim_rev["tx_id"] = ["T2", "T1"]
        f_ba = extract_temporal_edge_features(pd.concat([sim_rev, next_tx], ignore_index=True), accounts)

        # T1 (A->B) and T2 (B->C) must match exactly regardless of tx_id ordering
        row_bc_1 = f_ab[(f_ab["timestamp"] == 1000) & (f_ab["src"] == "B")][ALL_FEATURES].to_numpy(float)
        row_bc_2 = f_ba[(f_ba["timestamp"] == 1000) & (f_ba["src"] == "B")][ALL_FEATURES].to_numpy(float)
        np.testing.assert_allclose(row_bc_1, row_bc_2, atol=1e-12)

        # B->C at t=1000 must see default "no prior inflow" holding time (7d), NOT 0s from A->B
        expected_default_hold = float(np.log1p(86400.0 * 7))
        self.assertAlmostEqual(float(f_ab.loc[f_ab["src"] == "B"].iloc[0]["src_holding_time_log"]), expected_default_hold, places=9)
        self.assertEqual(float(f_ab.loc[f_ab["src"] == "B"].iloc[0]["src_tx_out_1h"]), 0.0)

        # At t=1100, B->C MUST see the committed t=1000 batch (holding time = 100s, edge seen before = 1)
        row_t3 = f_ab[f_ab["tx_id"] == "T3"].iloc[0]
        self.assertAlmostEqual(float(row_t3["src_holding_time_log"]), float(np.log1p(100.0)), places=9)
        self.assertEqual(float(row_t3["edge_seen_before"]), 1.0)
        # Also verify T3's 2-hop signal did NOT treat B as "already paid" during t=1000 batch commit
        self.assertEqual(float(f_ab.loc[f_ab["tx_id"] == "T3"].iloc[0]["src_upstream_unique_senders_1h"]), 0.0)

    def test_exit_channel_masked(self):
        accounts, txs = self._tiny_world()
        txs_exit = txs.copy()
        txs_exit.loc[1, "channel"] = "CRYPTO_ATM_EXIT"
        txs_exit.loc[1, "is_cashout"] = 1
        f_p2p = extract_temporal_edge_features(txs, accounts)
        f_exit = extract_temporal_edge_features(txs_exit, accounts)
        np.testing.assert_allclose(
            f_p2p[ALL_FEATURES].to_numpy(float),
            f_exit[ALL_FEATURES].to_numpy(float),
            atol=1e-12,
        )

    def test_disjoint_synthetic_ood_world(self):
        acc_std, _, meta_std = generate_world(seed=42, n_days=6, shifted_world=False)
        acc_ood, _, meta_ood = generate_world(seed=1042, n_days=6, shifted_world=True)
        self.assertEqual(len(set(acc_std["account_id"]) & set(acc_ood["account_id"])), 0)
        self.assertEqual(len(set(meta_std.keys()) & set(meta_ood.keys())), 0)

    def test_hash_chain_detects_one_paisa_tamper(self):
        events = [
            {"tx_id": "T1", "amount_inr": 50000.00, "src": "A", "dst": "B"},
            {"tx_id": "T2", "amount_inr": 25000.00, "src": "B", "dst": "C"},
        ]
        chain, head = build_hash_chain(events)
        self.assertTrue(verify_hash_chain(chain, expected_head=head)["valid"])

        tampered = copy.deepcopy(chain)
        tampered[1]["event"]["amount_inr"] = 25000.01
        res = verify_hash_chain(tampered, expected_head=head)
        self.assertFalse(res["valid"])
        self.assertEqual(res["failed_seq"], 2)

    def test_bootstrap_ci_bounds(self):
        pct_stat = bootstrap_ci95([100.0, 100.0, 96.0, 99.0, 100.0], bounds=(0.0, 100.0))
        self.assertGreaterEqual(pct_stat["ci95_lo"], 0.0)
        self.assertLessEqual(pct_stat["ci95_hi"], 100.0)

        delay_stat = bootstrap_ci95([30.0, 45.0, 60.0, 400.0, 50.0], bounds=(0.0, None))
        self.assertGreaterEqual(delay_stat["ci95_lo"], 0.0)

    def test_external_split_timestamp_disjoint(self):
        from src.external_eval import split_by_timestamp_boundaries

        # 50 rows with repeated timestamps across potential 60%/75% row boundaries
        rows = [{"timestamp": (i // 5) * 3600, "is_fraud_edge": 0} for i in range(50)]
        df = pd.DataFrame(rows)
        tr, va, te = split_by_timestamp_boundaries(df, train_frac=0.60, val_frac=0.15)
        s_tr, s_va, s_te = set(tr["timestamp"]), set(va["timestamp"]), set(te["timestamp"])
        self.assertEqual(len(s_tr & s_va), 0)
        self.assertEqual(len(s_va & s_te), 0)
        self.assertEqual(len(s_tr & s_te), 0)
        self.assertLess(max(s_tr), min(s_va))
        self.assertLess(max(s_va), min(s_te))
        self.assertEqual(len(tr) + len(va) + len(te), len(df))

    def test_external_adapters_paysim_and_ibm_aml(self):
        import tempfile
        from src.external_eval import evaluate_external, load_ibm_aml, load_paysim

        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            # PaySim fixture (enough rows for train/val/test to hold both classes)
            ps_rows = []
            for i in range(40):
                ps_rows.append(
                    f"{i+1},{'TRANSFER' if i % 4 == 0 else 'PAYMENT'},{1000+i*100},C{i},{'M' if i % 2 else 'C'}{i+100},{1 if i % 5 == 0 else 0}"
                )
            ps_path = tdir / "paysim_mini.csv"
            ps_path.write_text("step,type,amount,nameOrig,nameDest,isFraud\n" + "\n".join(ps_rows) + "\n", encoding="utf-8")
            acc_p, tx_p = load_paysim(ps_path, max_rows=None)
            res_p = evaluate_external(acc_p, tx_p)
            self.assertIn("HGB_Full", res_p["models"])
            self.assertIn("pr_auc", res_p["models"]["HGB_Full"])
            self.assertEqual(res_p["split"]["method"], "chronological_timestamp_boundary")

            # IBM AML fixture (monotonically increasing dates/hours)
            ibm_rows = []
            for i in range(40):
                day = 1 + (i // 24)
                hour = i % 24
                ibm_rows.append(
                    f"2023/01/{day:02d} {hour:02d}:00,10,A{i},20,B{i},{500+i*50},USD,{500+i*50},USD,ACH,{1 if i % 5 == 0 else 0}"
                )
            ibm_path = tdir / "ibm_mini.csv"
            ibm_path.write_text(
                "Timestamp,From Bank,Account,To Bank,Account.1,Amount Received,Receiving Currency,Amount Paid,Payment Currency,Payment Format,Is Laundering\n"
                + "\n".join(ibm_rows) + "\n",
                encoding="utf-8",
            )
            acc_i, tx_i = load_ibm_aml(ibm_path, max_rows=None)
            res_i = evaluate_external(acc_i, tx_i)
            self.assertIn("RF_Full", res_i["models"])
            self.assertIn("roc_auc", res_i["models"]["RF_Full"])
            self.assertEqual(res_i["split"]["method"], "chronological_timestamp_boundary")

    def test_ibm_aml_rejects_malformed_timestamp(self):
        import tempfile
        from src.external_eval import load_ibm_aml

        with tempfile.TemporaryDirectory() as tmp:
            bad_csv = Path(tmp) / "bad_ibm.csv"
            bad_csv.write_text(
                "Timestamp,From Bank,Account,To Bank,Account.1,Amount Received,Receiving Currency,Amount Paid,Payment Currency,Payment Format,Is Laundering\n"
                "NOT_A_DATE,10,A1,20,B1,500,USD,500,USD,ACH,0\n",
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                load_ibm_aml(bad_csv, max_rows=None)


if __name__ == "__main__":
    unittest.main()
