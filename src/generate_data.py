"""
Synthetic Multi-Bank Instant-Payment (UPI-Style) Benchmark Generator
====================================================================
Privacy-preserving, deterministic synthetic dataset modeling:
  - 6 competing banks (multi-bank blind-silo realism)
  - 1,800 realistic accounts (salaried users, students, busy kirana/medical
    merchants, freelancers, event-pooling organizers, dormant accounts)
  - 5 real-world Indian APP/mule fraud typologies:
      1. Digital Arrest / High-Value Liquidation Fan-Out
      2. Task-Scam Escalation & Aggregation Sweep
      3. Mule-Ring Smurfing / Multi-Bank Layering
      4. Wrong-Transfer Reverse-Mule Trap (hits innocent user at L1/L2)
      5. Lookalike Merchant QR Diversion (instant sweep vs real shop retention)
  - Hard innocent lookalikes (busy shops, wedding/hostel pools, salary bursts)
  - Separate Adaptive-Evasion OOD test set (slower dwell times, smaller splits,
    and fake cover-traffic spends never seen during training)

All timestamps are UTC Unix epoch seconds across a 30-day window (Days 1-30).
Split:
  - Train: Days 1-20
  - Val:   Days 21-24
  - Test:  Days 25-30 (standard distribution)
  - OOD:   Separate 6-day adaptive-evasion scenario (Days 25-30 copy + stealth attacks)

Disclaimer: 100% synthetic data calibrated to qualitative public typologies
(RBI/NPCI/I4C). Contains zero real customer data.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd

BANKS = ["BANK_A", "BANK_B", "BANK_C", "BANK_D", "BANK_E", "BANK_F"]
DAY_SEC = 86400
BASE_EPOCH = 1767225600  # 2026-01-01 00:00:00 UTC


@dataclass
class SimConfig:
    seed: int = 42
    n_days: int = 30
    n_normal_users: int = 950
    n_students: int = 280
    n_merchants: int = 160       # Hard innocent lookalikes (high fan-in)
    n_freelancers: int = 110     # Irregular large inflows + splits
    n_dormant_pool: int = 180    # Eligible to be activated as rented mules
    n_clean_organizers: int = 40 # Hostel/wedding pool hard negatives
    n_cashout_sinks: int = 80    # ATM / Crypto P2P / cross-rail exits


def _uid(prefix: str, i: int) -> str:
    return f"{prefix}_{i:04d}"


def build_accounts(cfg: SimConfig, rng: np.random.Generator) -> pd.DataFrame:
    rows = []

    def add_group(n, prefix, archetype, age_range, balance_range, dormant_prob=0.0):
        for i in range(n):
            age_days = int(rng.integers(age_range[0], age_range[1]))
            rows.append(
                {
                    "account_id": _uid(prefix, i),
                    "bank_id": str(rng.choice(BANKS)),
                    "archetype": archetype,
                    "account_age_days": age_days,
                    "avg_daily_in_tx": (
                        float(rng.uniform(22, 85)) if archetype == "merchant"
                        else float(rng.uniform(0.3, 2.2)) if archetype in ("user", "student")
                        else float(rng.uniform(0.8, 3.5)) if archetype in ("freelancer", "organizer")
                        else float(rng.uniform(0.0, 0.25))
                    ),
                    "typical_balance": float(rng.uniform(balance_range[0], balance_range[1])),
                    "is_dormant_init": int(rng.random() < dormant_prob),
                    "is_merchant_like": int(archetype == "merchant"),
                }
            )

    add_group(cfg.n_normal_users, "USR", "user", (20, 2600), (15000, 350000), dormant_prob=0.10)
    add_group(cfg.n_students, "STU", "student", (15, 900), (1000, 40000), dormant_prob=0.18)
    add_group(cfg.n_merchants, "MRC", "merchant", (25, 2200), (30000, 450000), dormant_prob=0.02)
    add_group(cfg.n_freelancers, "FRL", "freelancer", (30, 1800), (20000, 300000), dormant_prob=0.05)
    # Realistic rented mule pool: mix of new accounts (25%) AND aged accounts (75%)!
    add_group(cfg.n_dormant_pool, "DRM", "dormant_pool", (15, 2200), (500, 180000), dormant_prob=0.60)
    add_group(cfg.n_clean_organizers, "ORG", "organizer", (60, 1800), (10000, 220000), dormant_prob=0.0)
    add_group(cfg.n_cashout_sinks, "EXT", "cashout_exit", (20, 2200), (0, 120000), dormant_prob=0.0)

    return pd.DataFrame(rows)


def _generate_background_traffic(
    accounts: pd.DataFrame,
    cfg: SimConfig,
    rng: np.random.Generator,
    cashout_bg_traffic: bool = False,
) -> Tuple[List[dict], set]:
    txs: List[dict] = []
    users = accounts[accounts["archetype"] == "user"]["account_id"].to_numpy()
    students = accounts[accounts["archetype"] == "student"]["account_id"].to_numpy()
    merchants = accounts[accounts["archetype"] == "merchant"]["account_id"].to_numpy()
    freelancers = accounts[accounts["archetype"] == "freelancer"]["account_id"].to_numpy()
    organizers = accounts[accounts["archetype"] == "organizer"]["account_id"].to_numpy()
    cashouts = accounts[accounts["archetype"] == "cashout_exit"]["account_id"].to_numpy()
    bank_map = dict(zip(accounts["account_id"], accounts["bank_id"]))
    all_payers = np.concatenate([users, students, freelancers, organizers])

    # Pre-assign regular social circles + favorite merchants per user for realistic repeat edges
    fav_merchants = {a: rng.choice(merchants, size=min(8, len(merchants)), replace=False) for a in all_payers}
    friends = {a: rng.choice(all_payers, size=6, replace=False) for a in all_payers}
    regular_edges = set()

    tx_counter = 0

    def emit(src, dst, amount, ts, channel="UPI_P2P", scenario="benign", case_id="BENIGN",
             role_src=0, role_dst=0, is_fraud_edge=0, hop_num=0, is_cashout=0):
        nonlocal tx_counter
        if src == dst:
            return
        tx_counter += 1
        txs.append(
            {
                "tx_id": f"TX{tx_counter:08d}",
                "timestamp": int(ts),
                "day": int((ts - BASE_EPOCH) // DAY_SEC) + 1,
                "src": src,
                "dst": dst,
                "src_bank": bank_map[src],
                "dst_bank": bank_map[dst],
                "cross_bank": int(bank_map[src] != bank_map[dst]),
                "amount": round(float(max(10.0, amount)), 2),
                "channel": channel,
                "scenario": scenario,
                "case_id": case_id,
                "role_src": role_src,  # 0=normal, 1=innocent_sink, 2=relay_mule
                "role_dst": role_dst,
                "is_fraud_edge": is_fraud_edge,
                "hop_num": hop_num,
                "is_cashout": is_cashout,
            }
        )

    for day in range(cfg.n_days):
        day_start = BASE_EPOCH + day * DAY_SEC
        day_of_month = (day % 30) + 1

        # 1. Busy merchant micro-UPI payments (hard negative: high fan-in!)
        n_mrc_tx = int(rng.integers(2600, 3100))
        for _ in range(n_mrc_tx):
            payer = str(rng.choice(all_payers))
            if rng.random() < 0.72:
                dst = str(rng.choice(fav_merchants[payer]))
            else:
                dst = str(rng.choice(merchants))
            regular_edges.add((payer, dst))
            hour = int(rng.choice(range(7, 23)))
            ts = day_start + hour * 3600 + int(rng.integers(0, 3600))
            amt = float(rng.lognormal(mean=5.15, sigma=0.85))  # median ~₹172
            amt = min(amt, 18000.0)
            emit(payer, dst, amt, ts, channel="UPI_MERCHANT")

        # 2. Normal P2P transfers (friends/family/rent/business — overlaps fraud amounts!)
        n_p2p = int(rng.integers(900, 1100))
        for _ in range(n_p2p):
            src = str(rng.choice(all_payers))
            dst = str(rng.choice(friends[src])) if rng.random() < 0.72 else str(rng.choice(all_payers))
            ts = day_start + int(rng.integers(7 * 3600, 23 * 3600))
            if rng.random() < 0.14:
                # Realistic large family/rent/vehicle/medical P2P transfer
                amt = float(rng.uniform(15000, 220000))
            else:
                amt = float(rng.lognormal(mean=7.1, sigma=1.15))
                amt = min(amt, 85000.0)
            emit(src, dst, amt, ts, channel="UPI_P2P")

        # 2b. Legitimate occasional dormant-pool activity (so dormant_pool ID/history isn't trivially 100% fraud!)
        dormant_accs = accounts[accounts["archetype"] == "dormant_pool"]["account_id"].to_numpy()
        for d_acc in rng.choice(dormant_accs, size=min(18, len(dormant_accs)), replace=False):
            d_acc = str(d_acc)
            t_d = day_start + int(rng.integers(9 * 3600, 22 * 3600))
            amt_d = float(rng.uniform(250, 28000))
            emit(str(rng.choice(all_payers)), d_acc, amt_d, t_d, channel="UPI_P2P", scenario="benign_dormant_rx")
            if rng.random() < 0.55:
                emit(d_acc, str(rng.choice(merchants)), amt_d * float(rng.uniform(0.2, 0.9)),
                     t_d + int(rng.integers(120, 7200)), channel="UPI_MERCHANT", scenario="benign_dormant_spend")

        # 3. Salary-day / Rent-day bursts (Days 1-5 -> hard negative velocity spikes!)
        if day_of_month <= 5:
            for u in rng.choice(users, size=int(len(users) * 0.25), replace=False):
                u = str(u)
                ts_in = day_start + int(rng.integers(9 * 3600, 14 * 3600))
                src_emp = str(rng.choice(organizers))
                sal = float(rng.uniform(28000, 185000))
                emit(src_emp, u, sal, ts_in, channel="IMPS_SALARY", scenario="benign_salary")
                # Rapid rent/bill split within 60s-180min (hard negative!)
                for k in range(int(rng.integers(2, 5))):
                    delay = int(rng.integers(60, 10800))
                    dst = str(rng.choice(all_payers)) if (k == 0 or rng.random() < 0.45) else str(rng.choice(merchants))
                    part = sal * float(rng.uniform(0.10, 0.32))
                    emit(u, dst, part, ts_in + delay, channel="UPI_P2P", scenario="benign_salary_split")

        # 4. Hostel / Wedding / Event pooling (hard negative: rapid multi-in -> multi-out!)
        n_pools = int(rng.integers(4, 7))
        for p in range(n_pools):
            org = str(rng.choice(organizers))
            contributors = rng.choice(np.concatenate([users, students]), size=int(rng.integers(5, 11)), replace=False)
            t_pool = day_start + int(rng.integers(10 * 3600, 19 * 3600))
            total = 0.0
            for c in contributors:
                a = float(rng.uniform(1500, 14500))
                total += a
                emit(str(c), org, a, t_pool + int(rng.integers(0, 1800)), channel="UPI_P2P", scenario="benign_pool")
            vendors = rng.choice(np.concatenate([merchants, users[:40]]), size=int(rng.integers(2, 5)), replace=False)
            for v in vendors:
                emit(org, str(v), total / len(vendors) * float(rng.uniform(0.85, 1.0)),
                     t_pool + int(rng.integers(120, 4800)), channel="UPI_P2P", scenario="benign_pool_payout")

        # 5. Freelancer irregular large inflow + rapid vendor/subcontractor splits (hard negative!)
        for f_acc in rng.choice(freelancers, size=18, replace=False):
            f_acc = str(f_acc)
            t_in = day_start + int(rng.integers(11 * 3600, 17 * 3600))
            inflow = float(rng.uniform(25000, 190000))
            emit(str(rng.choice(organizers)), f_acc, inflow, t_in, channel="UPI_P2P", scenario="benign_freelance")
            for v in rng.choice(np.concatenate([merchants, freelancers[:30]]), size=3, replace=False):
                emit(f_acc, str(v), inflow * float(rng.uniform(0.15, 0.30)),
                     t_in + int(rng.integers(60, 2400)), channel="UPI_P2P", scenario="benign_freelance_split")

        # 6. Legitimate settlement / wallet-topup / exchange-ramp traffic for EXT_* accounts (v2.5.0)
        # Eliminates the zero-history shortcut where EXT_* exits had zero benign traffic.
        if cashout_bg_traffic and len(cashouts) > 0:
            n_ext_tx = int(rng.integers(max(40, len(cashouts) * 2), max(60, len(cashouts) * 4)))
            for _ in range(n_ext_tx):
                src = str(rng.choice(np.concatenate([all_payers, merchants[:25]])))
                ext_acc = str(rng.choice(cashouts))
                t_ext = day_start + int(rng.integers(0, DAY_SEC))
                if rng.random() < 0.25:
                    amt_ext = float(rng.uniform(12000, 120000))
                else:
                    amt_ext = float(rng.lognormal(mean=7.4, sigma=1.1))
                    amt_ext = min(amt_ext, 95000.0)
                emit(src, ext_acc, amt_ext, t_ext, channel="UPI_P2P", scenario="benign_settlement_in")
                # Occasional legitimate return/withdrawal settlement back to normal ecosystem
                if rng.random() < 0.35:
                    dst_ret = str(rng.choice(np.concatenate([users[:120], freelancers[:40], merchants[:30]])))
                    emit(ext_acc, dst_ret, amt_ext * float(rng.uniform(0.3, 0.95)),
                         t_ext + int(rng.integers(300, 14400)), channel="UPI_P2P", scenario="benign_settlement_out")

    return txs, regular_edges


def _inject_fraud_cases(
    accounts: pd.DataFrame,
    cfg: SimConfig,
    rng: np.random.Generator,
    n_cases: int,
    day_range: Tuple[int, int],
    adaptive_stealth: bool = False,
    start_tx_idx: int = 900000,
    case_prefix: str = "CASE",
    harder_overlap: bool = False,
) -> Tuple[List[dict], Dict[str, dict]]:
    """
    Inject 5 realistic Indian APP / mule typologies.
    Returns (transactions, case_metadata).
    """
    users = accounts[accounts["archetype"] == "user"]["account_id"].to_numpy()
    students = accounts[accounts["archetype"] == "student"]["account_id"].to_numpy()
    merchants = accounts[accounts["archetype"] == "merchant"]["account_id"].to_numpy()
    mules_pool = accounts[accounts["archetype"] == "dormant_pool"]["account_id"].to_numpy()
    cashouts = accounts[accounts["archetype"] == "cashout_exit"]["account_id"].to_numpy()
    bank_map = dict(zip(accounts["account_id"], accounts["bank_id"]))

    typologies = [
        "digital_arrest",
        "task_scam",
        "mule_smurfing",
        "wrong_transfer_trap",
        "qr_diversion",
    ]
    txs: List[dict] = []
    case_meta: Dict[str, dict] = {}
    tx_counter = start_tx_idx

    def emit(src, dst, amount, ts, channel, scenario, case_id, role_src, role_dst, hop_num, is_cashout=0):
        nonlocal tx_counter
        tx_counter += 1
        txs.append(
            {
                "tx_id": f"TX{tx_counter:08d}",
                "timestamp": int(ts),
                "day": int((ts - BASE_EPOCH) // DAY_SEC) + 1,
                "src": src,
                "dst": dst,
                "src_bank": bank_map[src],
                "dst_bank": bank_map[dst],
                "cross_bank": int(bank_map[src] != bank_map[dst]),
                "amount": round(float(max(50.0, amount)), 2),
                "channel": channel,
                "scenario": scenario,
                "case_id": case_id,
                "role_src": role_src,
                "role_dst": role_dst,
                "is_fraud_edge": 1,
                "hop_num": hop_num,
                "is_cashout": is_cashout,
            }
        )

    for i in range(n_cases):
        typo = typologies[i % len(typologies)]
        cid = f"{case_prefix}_{i:04d}"
        day = int(rng.integers(day_range[0], day_range[1] + 1))
        t0 = BASE_EPOCH + (day - 1) * DAY_SEC + int(rng.integers(9 * 3600, 20 * 3600))

        # Adaptive stealth attackers delay splits, smurf smaller chunks, and mix cover spends
        slow_layering = harder_overlap and (rng.random() < 0.30)
        if adaptive_stealth:
            hop_delay = lambda: int(rng.integers(1800, 5400))  # 30-90 min slower dwell
            fanout_k = int(rng.integers(6, 10))
            cover_spend = True
        elif slow_layering:
            # v2.5.0 slow-layering evasion: 1-4 hour dwell times overlapping benign salary/freelance splits
            hop_delay = lambda: int(rng.integers(3600, 14400))
            fanout_k = int(rng.integers(3, 7))
            cover_spend = rng.random() < 0.70
        else:
            hop_delay = lambda: int(rng.integers(25, 240))     # 25s-4min fast Golden-Hour layering
            fanout_k = int(rng.integers(3, 6))
            cover_spend = rng.random() < 0.55

        # Pick distinct mule relays & optional innocent merchant sink
        # Mix regular user accounts into mule pool on adaptive attacks (and 30% of hardened std cases)
        n_relays_needed = 1 + fanout_k + 2
        if (adaptive_stealth and rng.random() < 0.50) or (harder_overlap and rng.random() < 0.35):
            candidate_mules = np.concatenate([mules_pool, users[:120], freelancers_or_students := accounts[accounts["archetype"] == "student"]["account_id"].to_numpy()[:40]])
        else:
            candidate_mules = mules_pool
        chosen_mules = [str(m) for m in rng.choice(candidate_mules, size=n_relays_needed, replace=False)]
        innocent_shop = str(rng.choice(merchants))
        victim = str(rng.choice(users if typo != "task_scam" else students))
        l1 = chosen_mules[0]
        l2_list = chosen_mules[1 : 1 + fanout_k]
        l3_exit = str(rng.choice(cashouts))

        def pick_exit() -> str:
            # v2.5.0 split cash-outs across multiple exits when harder_overlap is enabled
            if harder_overlap and rng.random() < 0.50:
                return str(rng.choice(cashouts))
            return l3_exit

        innocent_sinks = []
        relay_mules = [l1]

        if typo == "digital_arrest":
            amt = float(rng.uniform(45000, 240000))
            emit(victim, l1, amt, t0, "UPI_P2P", typo, cid, 0, 2, 1)
            cur_t = t0
            per_hop = amt * 0.96 / (fanout_k + (1 if cover_spend else 0))
            if cover_spend:
                # Realistic Sharma Ji Medical payment mixed into layering!
                cur_t += hop_delay()
                emit(l1, innocent_shop, per_hop, cur_t, "UPI_MERCHANT", typo, cid, 2, 1, 2)
                innocent_sinks.append(innocent_shop)
            for m2 in l2_list:
                cur_t += hop_delay()
                jitter = float(rng.uniform(0.88, 1.06))
                emit(l1, m2, per_hop * jitter, cur_t, "UPI_P2P", typo, cid, 2, 2, 2)
                relay_mules.append(m2)
                # Cash-out hop (ATM / Crypto P2P)
                c_t = cur_t + (int(rng.integers(1200, 4200)) if adaptive_stealth else int(rng.integers(180, 900)))
                emit(m2, pick_exit(), per_hop * jitter * 0.95, c_t, "CRYPTO_ATM_EXIT", typo, cid, 2, 2, 3, is_cashout=1)

        elif typo == "task_scam":
            # Escalating micro-deposits -> big trap -> sweep out
            deposits = [float(rng.uniform(1000, 3000)), float(rng.uniform(8000, 18000)), float(rng.uniform(35000, 95000))]
            cur_t = t0
            total = 0.0
            for d in deposits:
                emit(victim, l1, d, cur_t, "UPI_P2P", typo, cid, 0, 2, 1)
                total += d
                cur_t += int(rng.integers(240, 1800))
            if cover_spend:
                emit(l1, innocent_shop, total * 0.12, cur_t + hop_delay(), "UPI_MERCHANT", typo, cid, 2, 1, 2)
                innocent_sinks.append(innocent_shop)
                total *= 0.88
            for m2 in l2_list[:4]:
                cur_t += hop_delay()
                part = total / min(4, len(l2_list))
                emit(l1, m2, part, cur_t, "UPI_P2P", typo, cid, 2, 2, 2)
                relay_mules.append(m2)
                emit(m2, pick_exit(), part * 0.94, cur_t + int(rng.integers(240, 1500)), "CRYPTO_ATM_EXIT", typo, cid, 2, 2, 3, is_cashout=1)

        elif typo == "mule_smurfing":
            # Multiple victims feed 1 hub -> rapid multi-bank fan-out
            v_list = [str(v) for v in rng.choice(users, size=3, replace=False)]
            total = 0.0
            cur_t = t0
            for v in v_list:
                a = float(rng.uniform(18000, 62000))
                emit(v, l1, a, cur_t, "UPI_P2P", typo, cid, 0, 2, 1)
                total += a
                cur_t += int(rng.integers(60, 420))
            if cover_spend:
                emit(l1, innocent_shop, total * 0.10, cur_t + hop_delay(), "UPI_MERCHANT", typo, cid, 2, 1, 2)
                innocent_sinks.append(innocent_shop)
                total *= 0.90
            part = total / len(l2_list)
            for m2 in l2_list:
                cur_t += hop_delay()
                emit(l1, m2, part * float(rng.uniform(0.90, 1.08)), cur_t, "UPI_P2P", typo, cid, 2, 2, 2)
                relay_mules.append(m2)
                emit(m2, pick_exit(), part * 0.92, cur_t + int(rng.integers(200, 1200)), "CRYPTO_ATM_EXIT", typo, cid, 2, 2, 3, is_cashout=1)

        elif typo == "wrong_transfer_trap":
            # Innocent normal user receives unsolicited transfer and forwards it to mule!
            amt = float(rng.uniform(8000, 35000))
            innocent_mid = str(rng.choice(users))
            if innocent_mid == victim:
                innocent_mid = str(rng.choice(students))
            emit(victim, l1, amt, t0, "UPI_P2P", typo, cid, 0, 2, 1)
            t1 = t0 + hop_delay()
            emit(l1, innocent_mid, amt * 0.48, t1, "UPI_P2P", typo, cid, 2, 1, 2)
            innocent_sinks.append(innocent_mid)
            # Remainder goes to active mules
            rem = amt * 0.52
            for m2 in l2_list[:3]:
                t1 += hop_delay()
                emit(l1, m2, rem / 3, t1, "UPI_P2P", typo, cid, 2, 2, 2)
                relay_mules.append(m2)
                emit(m2, pick_exit(), (rem / 3) * 0.95, t1 + int(rng.integers(220, 1400)), "CRYPTO_ATM_EXIT", typo, cid, 2, 2, 3, is_cashout=1)

        else:  # qr_diversion
            # Lookalike QR receives many victim pings -> sweeps out immediately (unlike real shop!)
            v_list = [str(v) for v in rng.choice(np.concatenate([users, students]), size=int(rng.integers(5, 9)), replace=False)]
            cur_t = t0
            total = 0.0
            for v in v_list:
                a = float(rng.uniform(1500, 9500))
                emit(v, l1, a, cur_t, "UPI_MERCHANT", typo, cid, 0, 2, 1)
                total += a
                cur_t += int(rng.integers(45, 360))
            if cover_spend:
                emit(l1, innocent_shop, total * 0.14, cur_t + hop_delay(), "UPI_MERCHANT", typo, cid, 2, 1, 2)
                innocent_sinks.append(innocent_shop)
                total *= 0.86
            for m2 in l2_list[:3]:
                cur_t += hop_delay()
                emit(l1, m2, total / 3, cur_t, "UPI_P2P", typo, cid, 2, 2, 2)
                relay_mules.append(m2)
                emit(m2, pick_exit(), (total / 3) * 0.96, cur_t + int(rng.integers(180, 900)), "CRYPTO_ATM_EXIT", typo, cid, 2, 2, 3, is_cashout=1)

        case_meta[cid] = {
            "typology": typo,
            "day": day,
            "start_ts": t0,
            "adaptive_stealth": int(adaptive_stealth),
            "victim": victim,
            "l1_relay": l1,
            "relay_mules": sorted(set(relay_mules)),
            "innocent_sinks": sorted(set(innocent_sinks)),
        }

    return txs, case_meta


def generate_benchmark(out_dir: Path, cfg: SimConfig | None = None) -> dict:
    cfg = cfg or SimConfig()
    rng = np.random.default_rng(cfg.seed)
    out_dir.mkdir(parents=True, exist_ok=True)

    accounts = build_accounts(cfg, rng)
    bg_txs, _ = _generate_background_traffic(accounts, cfg, rng)

    # Standard fraud cases across Days 1-30
    std_fraud_txs, std_meta = _inject_fraud_cases(
        accounts, cfg, rng, n_cases=160, day_range=(2, cfg.n_days),
        adaptive_stealth=False, start_tx_idx=500000, case_prefix="STD",
    )

    # Separate Adaptive-Evasion OOD cases (Days 25-30 ONLY, stealthier behavior!)
    ood_fraud_txs, ood_meta = _inject_fraud_cases(
        accounts, cfg, rng, n_cases=45, day_range=(25, cfg.n_days),
        adaptive_stealth=True, start_tx_idx=800000, case_prefix="OOD",
    )

    df_std = pd.DataFrame(bg_txs + std_fraud_txs).sort_values("timestamp").reset_index(drop=True)
    # OOD dataset swaps in stealth fraud on Days 25-30 while keeping identical benign background
    df_bg_only = pd.DataFrame(bg_txs)
    df_ood = pd.concat(
        [df_bg_only[df_bg_only["day"] < 25], pd.DataFrame(bg_txs)[pd.DataFrame(bg_txs)["day"] >= 25], pd.DataFrame(ood_fraud_txs)],
        ignore_index=True,
    ).sort_values("timestamp").reset_index(drop=True)

    accounts.to_csv(out_dir / "accounts.csv", index=False)
    df_std.to_csv(out_dir / "transactions_std.csv", index=False)
    df_ood.to_csv(out_dir / "transactions_ood.csv", index=False)
    with open(out_dir / "case_meta_std.json", "w", encoding="utf-8") as f:
        json.dump(std_meta, f, indent=2)
    with open(out_dir / "case_meta_ood.json", "w", encoding="utf-8") as f:
        json.dump(ood_meta, f, indent=2)

    summary = {
        "n_accounts": len(accounts),
        "n_tx_std": len(df_std),
        "n_fraud_edges_std": int(df_std["is_fraud_edge"].sum()),
        "fraud_edge_rate_std": round(float(df_std["is_fraud_edge"].mean()), 5),
        "n_cases_std": len(std_meta),
        "n_tx_ood": len(df_ood),
        "n_cases_ood": len(ood_meta),
    }
    with open(out_dir / "dataset_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    return summary


if __name__ == "__main__":
    out = Path(__file__).resolve().parent.parent / "data"
    info = generate_benchmark(out)
    print("Generated benchmark:", json.dumps(info, indent=2))
