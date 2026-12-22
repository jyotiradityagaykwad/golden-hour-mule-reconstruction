"""
Strictly Temporal, Leakage-Controlled Feature Engineering
=========================================================
Separates three feature groups for clean ablation experiments:
  1. FLAT_FEATURES     : single-transaction attributes (what a blind silo sees)
  2. TEMPORAL_FEATURES : node dwell time, dormancy wake-up, pass-through velocity
  3. GRAPH_FEATURES    : multi-bank fan-out/fan-in, unseen counterparties, repeat-
                         payer merchant regularity, and 2-hop upstream inflow

Important methodological safeguard:
  - `channel == "CRYPTO_ATM_EXIT"` is treated ONLY as a ground-truth cash-out
    outcome marker for Golden-Hour evaluation. It is masked from model features
    so no classifier can cheat on channel labels.
  - Account ground-truth `archetype` / `is_merchant_like` are NEVER used as
    model features. Merchant regularity is inferred strictly from history.
"""

from __future__ import annotations

from collections import defaultdict, deque
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd

FLAT_FEATURES = [
    "log_amount",
    "hour_sin",
    "hour_cos",
    "is_night",
    "cross_bank",
    "is_merchant_channel",
    "src_age_days",
    "dst_age_days",
]

TEMPORAL_FEATURES = [
    "src_holding_time_log",
    "src_dormancy_gap_days",
    "src_in_out_ratio_1h",
    "src_in_out_ratio_24h",
    "src_tx_out_10m",
    "src_tx_out_1h",
    "src_amt_vs_avg_in_ratio",
    "dst_holding_time_prev_log",
    "dst_in_out_ratio_24h",
    "dst_dormancy_gap_days",
]

GRAPH_FEATURES = [
    "edge_seen_before",
    "edge_prior_count_log",
    "src_unseen_out_ratio_1h",
    "src_unique_out_1h",
    "src_unique_out_24h",
    "src_cross_bank_out_ratio_1h",
    "src_2hop_in_amt_ratio_1h",
    "src_upstream_unique_senders_1h",
    "dst_unique_in_24h",
    "dst_repeat_payer_ratio_hist",
    "dst_total_in_hist_log",
    "dst_unique_out_24h",
]

ALL_FEATURES = FLAT_FEATURES + TEMPORAL_FEATURES + GRAPH_FEATURES


def extract_temporal_edge_features(df_tx: pd.DataFrame, df_accounts: pd.DataFrame) -> pd.DataFrame:
    """
    Single-pass chronological feature extraction over timestamp-batched transactions.
    Every feature at timestamp t uses ONLY transactions with timestamps strictly < t
    (plus attributes of the single transaction being scored), so equal-timestamp
    sibling transactions never leak into one another regardless of tx_id ordering.
    """
    df = df_tx.sort_values(["timestamp", "tx_id"]).reset_index(drop=True)
    age_map: Dict[str, int] = dict(zip(df_accounts["account_id"], df_accounts["account_age_days"]))

    # Per-node rolling state from strictly earlier timestamps (< t)
    last_in_ts: Dict[str, int] = {}
    last_any_ts: Dict[str, int] = {}
    hist_in_count: Dict[str, int] = defaultdict(int)
    hist_in_sum: Dict[str, float] = defaultdict(float)
    hist_in_senders: Dict[str, set] = defaultdict(set)
    hist_repeat_in: Dict[str, int] = defaultdict(int)
    edge_count: Dict[Tuple[str, str], int] = defaultdict(int)

    # Rolling deques of (ts, counterparty, amount, cross_bank)
    in_1h: Dict[str, deque] = defaultdict(deque)
    in_24h: Dict[str, deque] = defaultdict(deque)
    out_10m: Dict[str, deque] = defaultdict(deque)
    out_1h: Dict[str, deque] = defaultdict(deque)
    out_24h: Dict[str, deque] = defaultdict(deque)

    # 2-hop upstream cache: for each node, recent (ts, src, amt, xbank) from already-paid senders
    upstream_in_1h: Dict[str, deque] = defaultdict(deque)

    def prune(q: deque, cutoff: int):
        while q and q[0][0] < cutoff:
            q.popleft()

    records: List[dict] = []
    rows = list(df.itertuples(index=False))
    n_rows = len(rows)
    idx = 0

    while idx < n_rows:
        ts = int(rows[idx].timestamp)
        end = idx + 1
        while end < n_rows and int(rows[end].timestamp) == ts:
            end += 1
        batch = rows[idx:end]
        idx = end

        # Time-of-day features are identical across the timestamp batch
        hour = (ts % 86400) / 3600.0
        hour_sin = float(np.sin(2.0 * np.pi * hour / 24.0))
        hour_cos = float(np.cos(2.0 * np.pi * hour / 24.0))
        is_night = int(hour < 6 or hour >= 22)

        # Prune sliding windows once per unique node in this timestamp batch
        pruned_src = set()
        pruned_dst = set()
        for row in batch:
            src = row.src
            dst = row.dst
            if src not in pruned_src:
                pruned_src.add(src)
                prune(in_1h[src], ts - 3600)
                prune(in_24h[src], ts - 86400)
                prune(out_10m[src], ts - 600)
                prune(out_1h[src], ts - 3600)
                prune(out_24h[src], ts - 86400)
                prune(upstream_in_1h[src], ts - 3600)
            if dst not in pruned_dst:
                pruned_dst.add(dst)
                prune(in_24h[dst], ts - 86400)
                prune(out_24h[dst], ts - 86400)

        # PHASE 1: Compute features for ALL rows at timestamp ts from strictly < ts state
        for row in batch:
            src = row.src
            dst = row.dst
            amt = float(row.amount)
            xbank = int(row.cross_bank)

            # Mask cash-out channel label so models cannot cheat on ground truth
            is_mrc_ch = int(row.channel == "UPI_MERCHANT")

            # Temporal features (strictly < ts state)
            src_hold = float(ts - last_in_ts[src]) if src in last_in_ts else 86400.0 * 7
            dst_hold = float(ts - last_in_ts[dst]) if dst in last_in_ts else 86400.0 * 7
            src_gap = float(ts - last_any_ts[src]) / 86400.0 if src in last_any_ts else 30.0
            dst_gap = float(ts - last_any_ts[dst]) / 86400.0 if dst in last_any_ts else 30.0

            src_in_amt_1h = sum(x[2] for x in in_1h[src])
            src_out_amt_1h = sum(x[2] for x in out_1h[src]) + amt
            src_in_amt_24h = sum(x[2] for x in in_24h[src])
            src_out_amt_24h = sum(x[2] for x in out_24h[src]) + amt
            src_in_out_1h = src_out_amt_1h / (src_in_amt_1h + 1.0)
            src_in_out_24h = src_out_amt_24h / (src_in_amt_24h + 1.0)

            dst_in_amt_24h = sum(x[2] for x in in_24h[dst]) + amt
            dst_out_amt_24h = sum(x[2] for x in out_24h[dst])
            dst_in_out_24h = dst_out_amt_24h / (dst_in_amt_24h + 1.0)

            src_avg_in = hist_in_sum[src] / hist_in_count[src] if hist_in_count[src] > 0 else 1000.0
            src_amt_vs_avg = amt / (src_avg_in + 100.0)

            # Graph features
            prior_ec = edge_count[(src, dst)]
            seen_before = int(prior_ec > 0)

            out_1h_list = list(out_1h[src])
            uniq_out_1h = len({x[1] for x in out_1h_list} | {dst})
            # Uses strictly < t committed edge_count (<=1 counts first-ever prior edge as unseen)
            unseen_out_1h = sum(1 for x in out_1h_list if edge_count[(src, x[1])] <= 1) + (0 if seen_before else 1)
            unseen_out_ratio_1h = unseen_out_1h / (len(out_1h_list) + 1.0)
            uniq_out_24h = len({x[1] for x in out_24h[src]} | {dst})
            xbank_out_ratio_1h = (sum(x[3] for x in out_1h_list) + xbank) / (len(out_1h_list) + 1.0)

            # 2-hop upstream inflow signal
            up_list = list(upstream_in_1h[src])
            up_amt_1h = sum(x[2] for x in up_list)
            up_ratio_1h = up_amt_1h / (src_in_amt_1h + 1.0)
            up_senders_1h = len({x[1] for x in up_list})

            # Dst merchant regularity features
            dst_uniq_in_24h = len({x[1] for x in in_24h[dst]} | {src})
            dst_total_in_hist = hist_in_count[dst]
            dst_repeat_ratio = (hist_repeat_in[dst] / dst_total_in_hist) if dst_total_in_hist > 0 else 0.0
            dst_uniq_out_24h = len({x[1] for x in out_24h[dst]})

            records.append(
                {
                    "tx_id": row.tx_id,
                    "timestamp": ts,
                    "day": int(row.day),
                    "src": src,
                    "dst": dst,
                    "src_bank": row.src_bank,
                    "dst_bank": row.dst_bank,
                    "amount": amt,
                    "scenario": row.scenario,
                    "case_id": row.case_id,
                    "role_src": int(row.role_src),
                    "role_dst": int(row.role_dst),
                    "is_fraud_edge": int(row.is_fraud_edge),
                    "hop_num": int(row.hop_num),
                    "is_cashout": int(row.is_cashout),
                    # FLAT
                    "log_amount": float(np.log1p(amt)),
                    "hour_sin": hour_sin,
                    "hour_cos": hour_cos,
                    "is_night": is_night,
                    "cross_bank": xbank,
                    "is_merchant_channel": is_mrc_ch,
                    "src_age_days": float(age_map.get(src, 30)),
                    "dst_age_days": float(age_map.get(dst, 30)),
                    # TEMPORAL
                    "src_holding_time_log": float(np.log1p(max(0.0, src_hold))),
                    "src_dormancy_gap_days": float(min(60.0, src_gap)),
                    "src_in_out_ratio_1h": float(min(10.0, src_in_out_1h)),
                    "src_in_out_ratio_24h": float(min(10.0, src_in_out_24h)),
                    "src_tx_out_10m": float(len(out_10m[src])),
                    "src_tx_out_1h": float(len(out_1h[src])),
                    "src_amt_vs_avg_in_ratio": float(min(50.0, src_amt_vs_avg)),
                    "dst_holding_time_prev_log": float(np.log1p(max(0.0, dst_hold))),
                    "dst_in_out_ratio_24h": float(min(10.0, dst_in_out_24h)),
                    "dst_dormancy_gap_days": float(min(60.0, dst_gap)),
                    # GRAPH
                    "edge_seen_before": float(seen_before),
                    "edge_prior_count_log": float(np.log1p(prior_ec)),
                    "src_unseen_out_ratio_1h": float(unseen_out_ratio_1h),
                    "src_unique_out_1h": float(uniq_out_1h),
                    "src_unique_out_24h": float(uniq_out_24h),
                    "src_cross_bank_out_ratio_1h": float(xbank_out_ratio_1h),
                    "src_2hop_in_amt_ratio_1h": float(min(5.0, up_ratio_1h)),
                    "src_upstream_unique_senders_1h": float(up_senders_1h),
                    "dst_unique_in_24h": float(dst_uniq_in_24h),
                    "dst_repeat_payer_ratio_hist": float(dst_repeat_ratio),
                    "dst_total_in_hist_log": float(np.log1p(dst_total_in_hist)),
                    "dst_unique_out_24h": float(dst_uniq_out_24h),
                }
            )

        # PHASE 2: Snapshot prior-1h inflow flag strictly from < ts state, then commit batch
        recently_paid_srcs = {s for s in pruned_src if len(in_1h[s]) > 0}
        for row in batch:
            src = row.src
            dst = row.dst
            amt = float(row.amount)
            xbank = int(row.cross_bank)

            if src in hist_in_senders[dst]:
                hist_repeat_in[dst] += 1
            hist_in_senders[dst].add(src)
            hist_in_count[dst] += 1
            hist_in_sum[dst] += amt
            edge_count[(src, dst)] += 1

            last_in_ts[dst] = ts
            last_any_ts[src] = ts
            last_any_ts[dst] = ts

            in_1h[dst].append((ts, src, amt, xbank))
            in_24h[dst].append((ts, src, amt, xbank))
            out_10m[src].append((ts, dst, amt, xbank))
            out_1h[src].append((ts, dst, amt, xbank))
            out_24h[src].append((ts, dst, amt, xbank))
            if src in recently_paid_srcs:
                upstream_in_1h[dst].append((ts, src, amt, xbank))

    return pd.DataFrame(records)


# Backward-compatible alias for legacy scripts
extract_causal_edge_features = extract_temporal_edge_features
