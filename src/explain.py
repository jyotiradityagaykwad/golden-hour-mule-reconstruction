"""
Local Shapley-Style Additive Reason-Code Explainer
===================================================
Produces deterministic, plain-English feature attributions for any flagged
transfer without requiring external third-party explainer packages.

Method:
  Monte-Carlo interventional Shapley approximation (Shapley, 1953) over the
  trained model's probability output using a stratified benign background set
  sampled from the training split. Every contribution sums approximately to
  (f(x) - E[f(background)]).
"""

from __future__ import annotations

from typing import Dict, List, Tuple

import numpy as np
import pandas as pd

HUMAN_LABELS: Dict[str, str] = {
    "log_amount": "Transfer amount magnitude",
    "hour_sin": "Time-of-day pattern",
    "hour_cos": "Time-of-day pattern",
    "is_night": "Late-night transfer window",
    "cross_bank": "Cross-bank hop",
    "is_merchant_channel": "Merchant payment channel",
    "src_age_days": "Sender account age",
    "dst_age_days": "Receiver account age",
    "src_holding_time_log": "Short sender holding time (rapid relay)",
    "src_dormancy_gap_days": "Sender dormant wake-up gap",
    "src_in_out_ratio_1h": "1-hour pass-through ratio",
    "src_in_out_ratio_24h": "24-hour pass-through ratio",
    "src_tx_out_10m": "10-minute outgoing burst count",
    "src_tx_out_1h": "1-hour outgoing burst count",
    "src_amt_vs_avg_in_ratio": "Amount spike vs historical average inflow",
    "dst_holding_time_prev_log": "Receiver prior holding behavior",
    "dst_in_out_ratio_24h": "Receiver 24-hour sweep-out ratio",
    "dst_dormancy_gap_days": "Receiver dormant wake-up gap",
    "edge_seen_before": "New / unseen sender–receiver relationship",
    "edge_prior_count_log": "Limited prior pairwise history",
    "src_unseen_out_ratio_1h": "Unseen-payee fan-out ratio (1h)",
    "src_unique_out_1h": "Unique outgoing payees (1h)",
    "src_unique_out_24h": "Unique outgoing payees (24h)",
    "src_cross_bank_out_ratio_1h": "Cross-bank fan-out ratio (1h)",
    "src_2hop_in_amt_ratio_1h": "2-hop upstream layering inflow (1h)",
    "src_upstream_unique_senders_1h": "Upstream distinct senders (1h)",
    "dst_unique_in_24h": "Receiver incoming fan-in (24h)",
    "dst_repeat_payer_ratio_hist": "Receiver repeat-customer regularity",
    "dst_total_in_hist_log": "Receiver cumulative inflow history",
    "dst_unique_out_24h": "Receiver outgoing fan-out (24h)",
}


def explain_instance_shapley(
    model,
    x_row: np.ndarray,
    background: np.ndarray,
    feature_names: List[str],
    n_samples: int = 80,
    seed: int = 42,
    class_idx: int = 1,
) -> Tuple[float, float, List[dict]]:
    """
    Estimate local interventional Shapley values for a single row.
    Returns (base_value, pred_value, sorted_attributions).
    """
    rng = np.random.default_rng(seed)
    n_feat = len(feature_names)
    base_probs = model.predict_proba(background)[:, class_idx]
    base_val = float(np.mean(base_probs))
    pred_val = float(model.predict_proba(x_row.reshape(1, -1))[:, class_idx][0])

    contrib = np.zeros(n_feat, dtype=np.float64)
    # Sample balanced antithetic permutations against random background rows
    for _ in range(n_samples):
        bg_row = background[int(rng.integers(0, len(background)))]
        perm = rng.permutation(n_feat)
        cur = bg_row.copy()
        batch = np.empty((n_feat + 1, n_feat), dtype=np.float64)
        batch[0] = cur
        for k, feat_i in enumerate(perm):
            cur = cur.copy()
            cur[feat_i] = x_row[feat_i]
            batch[k + 1] = cur
        probs = model.predict_proba(batch)[:, class_idx]
        diffs = np.diff(probs)
        for k, feat_i in enumerate(perm):
            contrib[feat_i] += diffs[k]

    contrib /= float(n_samples)
    items = []
    for i, fname in enumerate(feature_names):
        items.append(
            {
                "feature": fname,
                "label": HUMAN_LABELS.get(fname, fname),
                "value": round(float(x_row[i]), 4),
                "shapley_contribution": round(float(contrib[i]), 5),
            }
        )
    items.sort(key=lambda d: abs(d["shapley_contribution"]), reverse=True)
    return base_val, pred_val, items
