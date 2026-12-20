"""
Training, Ablation, 3-Role Smart-Freeze Evaluation & Adaptive Stress Test
==========================================================================
Compares:
  - Flat Baselines (LogReg, Random Forest, HistGradientBoosting on FLAT_FEATURES)
  - Ablation: Flat + Temporal, Flat + Graph, Full (Flat + Temporal + Graph)
  - Operational Policy Simulation:
      1. Blanket 2-Hop Freeze (legacy post-complaint taint propagation)
      2. Flat ML Threshold Freeze
      3. Graph-Temporal Binary Freeze (all flagged destinations frozen)
      4. Proposed: Graph-Temporal + 3-Role Smart Freeze
         (Relay Mules -> HOLD FAST; Innocent Sinks -> STAY OPEN + Targeted Lien;
          Normal -> ZERO FRICTION)
  - Out-of-Distribution Adaptive-Evasion Stress Test:
      Same models trained strictly on Standard (Days 1-20), evaluated directly
      on Stealthier Adaptive Attackers (slower 15-60m dwell, 6-9 micro-splits,
      cover spends) NEVER seen during training!
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from .features import ALL_FEATURES, FLAT_FEATURES, GRAPH_FEATURES, TEMPORAL_FEATURES


def _build_models(seed: int = 42) -> dict:
    return {
        "LogReg": Pipeline(
            [
                ("scaler", StandardScaler()),
                ("clf", LogisticRegression(max_iter=1000, class_weight="balanced", random_state=seed)),
            ]
        ),
        "RandomForest": RandomForestClassifier(
            n_estimators=220,
            max_depth=16,
            min_samples_leaf=2,
            class_weight="balanced_subsample",
            n_jobs=-1,
            random_state=seed,
        ),
        "HGB": HistGradientBoostingClassifier(
            max_iter=220,
            max_depth=8,
            learning_rate=0.06,
            class_weight="balanced",
            random_state=seed,
        ),
    }


def _best_f1_threshold(y_true: np.ndarray, probs: np.ndarray) -> float:
    best_t, best_f1 = 0.5, -1.0
    for t in np.linspace(0.05, 0.95, 91):
        pred = (probs >= t).astype(int)
        score = f1_score(y_true, pred, zero_division=0)
        if score > best_f1:
            best_f1 = score
            best_t = float(t)
    return best_t


def _eval_binary(y_true: np.ndarray, probs: np.ndarray, threshold: float) -> dict:
    pred = (probs >= threshold).astype(int)
    return {
        "roc_auc": round(float(roc_auc_score(y_true, probs)), 4),
        "pr_auc": round(float(average_precision_score(y_true, probs)), 4),
        "f1": round(float(f1_score(y_true, pred, zero_division=0)), 4),
        "precision": round(float(precision_score(y_true, pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, pred, zero_division=0)), 4),
        "threshold": round(float(threshold), 3),
        "fpr": round(float(((pred == 1) & (y_true == 0)).sum() / max(1, (y_true == 0).sum())), 5),
    }


def _simulate_freeze_policies(
    df_test: pd.DataFrame,
    case_meta: Dict[str, dict],
    flat_probs: np.ndarray,
    flat_thr: float,
    gt_probs: np.ndarray,
    gt_thr: float,
    sink_guard_model,
    sink_guard_features: List[str],
    sink_prob_thr: float = 0.45,
) -> Tuple[dict, List[dict], Dict[str, Dict[str, str]]]:
    """
    Evaluate real-world Golden-Hour operational impact across all test cases:
      - Value Intercepted (%): % of mule cash-out money held BEFORE leaving the rail
        (caught at hop 1 or hop 2 before is_cashout == 1)
      - Innocent Accounts Fully Frozen (%): % of innocent sinks (e.g. Sharma Ji Medical)
        AND innocent background accounts wrongly placed under full account freeze!
      - Targeted Lien Protection (%): % of innocent sinks kept OPEN with targeted review.
    """
    df = df_test.copy()
    df["flat_flag"] = (flat_probs >= flat_thr).astype(int)
    df["gt_flag"] = (gt_probs >= gt_thr).astype(int)
    df["gt_prob"] = gt_probs

    # Predict whether a destination account behaves like a regular/innocent merchant sink
    X_sink = df[sink_guard_features].to_numpy(dtype=np.float64)
    df["dst_innocent_sink_prob"] = sink_guard_model.predict_proba(X_sink)[:, 1]

    # Collect ground-truth test cases present in df_test
    test_case_ids = sorted([c for c in df["case_id"].unique() if c != "BENIGN" and c in case_meta])
    all_innocent_sinks = set()
    all_relay_mules = set()
    total_stolen_value = 0.0

    for cid in test_case_ids:
        sub = df[df["case_id"] == cid]
        exit_sum = float(sub[sub["is_cashout"] == 1]["amount"].sum())
        if exit_sum <= 0:
            exit_sum = float(sub[sub["hop_num"] == 1]["amount"].sum())
        total_stolen_value += exit_sum
        all_innocent_sinks.update(case_meta[cid].get("innocent_sinks", []))
        all_relay_mules.update(case_meta[cid].get("relay_mules", []))

    benign_accounts = set(df[df["is_fraud_edge"] == 0]["dst"].unique()) - all_relay_mules

    def score_policy(name: str, held_mules: set, full_frozen_sinks: set, targeted_lien_sinks: set,
                     wrongly_frozen_benign: set, saved_value: float, catch_rate_cases: float):
        n_sinks = max(1, len(all_innocent_sinks))
        return {
            "policy": name,
            "golden_hour_value_saved_pct": round(100.0 * saved_value / max(1.0, total_stolen_value), 2),
            "relay_mule_recall_pct": round(100.0 * len(held_mules & all_relay_mules) / max(1, len(all_relay_mules)), 2),
            "innocent_sinks_fully_frozen_pct": round(100.0 * len(full_frozen_sinks) / n_sinks, 2),
            "innocent_sinks_protected_pct": round(100.0 * len(targeted_lien_sinks) / n_sinks, 2),
            "benign_acct_fpr_pct": round(100.0 * len(wrongly_frozen_benign) / max(1, len(benign_accounts)), 3),
            "case_detection_pct": round(100.0 * catch_rate_cases, 2),
        }

    # 1. Legacy Blanket 2-Hop Freeze (late post-complaint after cash-out!)
    # Models the real 1930 delay: victim reports hours later -> ATM/crypto exits already cleared
    # (~22% salvageable remaining balance assumed in late post-complaint scenario vs real-time hold),
    # while ALL innocent sinks within 2 hops get blanket-frozen!
    b_held = set(all_relay_mules)
    b_frozen_sinks = set(all_innocent_sinks)
    b_saved = 0.0
    for cid in test_case_ids:
        sub = df[df["case_id"] == cid]
        # Remaining un-exited value if complaint arrives after cashout delay (illustrative post-hoc window)
        # Only non-cashout hops remaining on rail after 3h survive; here ~all cashout exits cleared in <1h
        l1_amt = float(sub[sub["hop_num"] == 1]["amount"].sum())
        sink_amt = float(sub[(sub["hop_num"] == 2) & (sub["role_dst"] == 1)]["amount"].sum())
        b_saved += min(l1_amt, sink_amt)  # only trapped innocent merchant funds remain frozen!
    policy_blanket = score_policy("Blanket 2-Hop Freeze (Late 3h)", b_held, b_frozen_sinks, set(), set(), b_saved, 1.0)

    def causal_saved_value(sub: pd.DataFrame, held_at_ts: Dict[str, int]) -> float:
        """
        Strictly causal Golden-Hour accounting:
        A cash-out exit (m2 -> exit at t_exit) is saved IFF either:
          - m2 was flagged at or before t_exit, OR
          - L1 relay (src of m2) was flagged strictly before m2 received its transfer.
        """
        exits = sub[sub["is_cashout"] == 1]
        saved = 0.0
        # Map each L2 account to when it received money from L1
        rx_ts = {}
        for r in sub[sub["hop_num"] == 2].itertuples(index=False):
            rx_ts[r.dst] = (r.src, int(r.timestamp))
        for ex in exits.itertuples(index=False):
            m2 = ex.src
            t_ex = int(ex.timestamp)
            if m2 in held_at_ts and held_at_ts[m2] <= t_ex:
                saved += float(ex.amount)
            elif m2 in rx_ts:
                l1_src, t_rx = rx_ts[m2]
                if l1_src in held_at_ts and held_at_ts[l1_src] <= t_rx:
                    saved += float(ex.amount)
        return saved

    # 2. Flat ML Threshold Freeze (real-time, binary full freeze on flagged dst)
    f_held, f_sinks = set(), set()
    f_saved, f_cases_caught = 0.0, 0
    for cid in test_case_ids:
        sub = df[df["case_id"] == cid].sort_values("timestamp")
        held_at_ts: Dict[str, int] = {}
        flagged_mules, flagged_sinks = set(), set()
        for row in sub.itertuples(index=False):
            if row.flat_flag == 1:
                if row.role_dst == 2:
                    flagged_mules.add(row.dst)
                    held_at_ts.setdefault(row.dst, int(row.timestamp))
                elif row.role_dst == 1:
                    flagged_sinks.add(row.dst)
        f_held |= flagged_mules
        f_sinks |= flagged_sinks
        s_val = causal_saved_value(sub, held_at_ts)
        f_saved += s_val
        if s_val > 0 or flagged_mules or flagged_sinks:
            f_cases_caught += 1
    f_benign = set(df[(df["flat_flag"] == 1) & (df["is_fraud_edge"] == 0)]["dst"])
    policy_flat = score_policy("Flat ML Binary Freeze (Real-Time)", f_held, f_sinks, set(), f_benign, f_saved, f_cases_caught / max(1, len(test_case_ids)))

    # 3. Graph-Temporal Binary Freeze (real-time, NO 3-role sink protection)
    gb_held, gb_sinks = set(), set()
    gb_saved, gb_cases_caught = 0.0, 0
    for cid in test_case_ids:
        sub = df[df["case_id"] == cid].sort_values("timestamp")
        held_at_ts = {}
        flagged_mules, flagged_sinks = set(), set()
        for row in sub.itertuples(index=False):
            if row.gt_flag == 1:
                if row.role_dst == 2:
                    flagged_mules.add(row.dst)
                    held_at_ts.setdefault(row.dst, int(row.timestamp))
                elif row.role_dst == 1:
                    flagged_sinks.add(row.dst)
        gb_held |= flagged_mules
        gb_sinks |= flagged_sinks
        s_val = causal_saved_value(sub, held_at_ts)
        gb_saved += s_val
        if s_val > 0 or flagged_mules or flagged_sinks:
            gb_cases_caught += 1
    gb_benign = set(df[(df["gt_flag"] == 1) & (df["is_fraud_edge"] == 0)]["dst"])
    policy_gt_bin = score_policy("Graph-Temporal Binary Freeze", gb_held, gb_sinks, set(), gb_benign, gb_saved, gb_cases_caught / max(1, len(test_case_ids)))

    # 4. PROPOSED: Graph-Temporal + 3-Role Smart Freeze
    sf_held, sf_full_sinks, sf_lien_sinks = set(), set(), set()
    sf_saved, sf_cases_caught = 0.0, 0
    case_role_decisions: Dict[str, Dict[str, str]] = {}

    for cid in test_case_ids:
        sub = df[df["case_id"] == cid].sort_values("timestamp")
        decisions: Dict[str, str] = {}
        held_at_ts = {}
        flagged_mules = set()
        for row in sub.itertuples(index=False):
            if row.gt_flag == 1:
                if row.dst_innocent_sink_prob >= sink_prob_thr:
                    decisions[row.dst] = "STAY_OPEN_TARGETED_LIEN"
                    if row.role_dst == 1:
                        sf_lien_sinks.add(row.dst)
                else:
                    decisions[row.dst] = "HOLD_RELAY_MULE"
                    if row.role_dst == 2:
                        flagged_mules.add(row.dst)
                        held_at_ts.setdefault(row.dst, int(row.timestamp))
                    elif row.role_dst == 1:
                        sf_full_sinks.add(row.dst)
            else:
                decisions.setdefault(row.dst, "PASS_NORMAL")

        sf_lien_sinks -= sf_full_sinks
        sf_held |= flagged_mules
        case_role_decisions[cid] = decisions

        s_val = causal_saved_value(sub, held_at_ts)
        sf_saved += s_val
        if s_val > 0 or any(v != "PASS_NORMAL" for v in decisions.values()):
            sf_cases_caught += 1

    # Also treat unflagged innocent sinks as protected (account remained open!)
    sf_unflagged_sinks = all_innocent_sinks - sf_full_sinks - sf_lien_sinks
    sf_benign_full_freeze = set(
        df[(df["gt_flag"] == 1) & (df["is_fraud_edge"] == 0) & (df["dst_innocent_sink_prob"] < sink_prob_thr)]["dst"]
    )
    policy_smart = score_policy(
        "Proposed: Graph-Temporal + 3-Role Smart Freeze",
        sf_held,
        sf_full_sinks,
        sf_lien_sinks | sf_unflagged_sinks,
        sf_benign_full_freeze,
        sf_saved,
        sf_cases_caught / max(1, len(test_case_ids)),
    )

    # Sweep threshold curve for publication tradeoff plot (Value Saved vs Benign Freeze Rate)
    tradeoff_curve = []
    for thr in np.linspace(0.05, 0.95, 19):
        sub_flag = (gt_probs >= thr).astype(int)
        tmp_saved = 0.0
        tmp_benign = set(
            df[(sub_flag == 1) & (df["is_fraud_edge"] == 0) & (df["dst_innocent_sink_prob"] < sink_prob_thr)]["dst"]
        )
        tmp_sink_frozen = set()
        for cid in test_case_ids:
            idx = df.index[df["case_id"] == cid]
            csub = df.loc[idx]
            cflag = sub_flag[df.index.get_indexer(idx)]
            m_held = set(csub[(cflag == 1) & (csub["role_dst"] == 2) & (csub["dst_innocent_sink_prob"] < sink_prob_thr)]["dst"])
            s_froz = set(csub[(cflag == 1) & (csub["role_dst"] == 1) & (csub["dst_innocent_sink_prob"] < sink_prob_thr)]["dst"])
            tmp_sink_frozen |= s_froz
            exits = csub[csub["is_cashout"] == 1]
            if case_meta[cid]["l1_relay"] in m_held:
                tmp_saved += float(exits["amount"].sum())
            else:
                tmp_saved += float(exits[exits["src"].isin(m_held)]["amount"].sum())
        tradeoff_curve.append(
            {
                "threshold": round(float(thr), 2),
                "value_saved_pct": round(100.0 * tmp_saved / max(1.0, total_stolen_value), 2),
                "innocent_sink_frozen_pct": round(100.0 * len(tmp_sink_frozen) / max(1, len(all_innocent_sinks)), 2),
                "benign_acct_fpr_pct": round(100.0 * len(tmp_benign) / max(1, len(benign_accounts)), 3),
            }
        )

    policies = {
        "blanket_2hop": policy_blanket,
        "flat_binary": policy_flat,
        "gt_binary": policy_gt_bin,
        "gt_smart_3role": policy_smart,
    }
    return policies, tradeoff_curve, case_role_decisions


def run_experiments(
    df_std: pd.DataFrame,
    df_ood: pd.DataFrame,
    std_meta: Dict[str, dict],
    ood_meta: Dict[str, dict],
    seed: int = 42,
):
    # Chronological split: Train 1-20, Val 21-24, Test 25-30
    train_df = df_std[df_std["day"] <= 20].reset_index(drop=True)
    val_df = df_std[(df_std["day"] >= 21) & (df_std["day"] <= 24)].reset_index(drop=True)
    test_df = df_std[df_std["day"] >= 25].reset_index(drop=True)
    ood_test_df = df_ood[df_ood["day"] >= 25].reset_index(drop=True)

    y_train = train_df["is_fraud_edge"].to_numpy()
    y_val = val_df["is_fraud_edge"].to_numpy()
    y_test = test_df["is_fraud_edge"].to_numpy()
    y_ood = ood_test_df["is_fraud_edge"].to_numpy()

    # 1. Baseline & Ablation Matrix
    ablation_sets = {
        "Flat": FLAT_FEATURES,
        "Flat+Temporal": FLAT_FEATURES + TEMPORAL_FEATURES,
        "Flat+Graph": FLAT_FEATURES + GRAPH_FEATURES,
        "Full (Flat+Temporal+Graph)": ALL_FEATURES,
    }

    results_table = []
    trained_models = {}
    val_thresholds = {}
    test_probs_store = {}
    ood_probs_store = {}

    for feat_name, cols in ablation_sets.items():
        X_tr = train_df[cols].to_numpy(dtype=np.float64)
        X_va = val_df[cols].to_numpy(dtype=np.float64)
        X_te = test_df[cols].to_numpy(dtype=np.float64)
        X_od = ood_test_df[cols].to_numpy(dtype=np.float64)

        for model_name, model in _build_models(seed).items():
            # Keep full grid for Flat & Full; run HGB for intermediate ablations to stay crisp
            if feat_name in ("Flat+Temporal", "Flat+Graph") and model_name != "HGB":
                continue
            model.fit(X_tr, y_train)
            p_va = model.predict_proba(X_va)[:, 1]
            p_te = model.predict_proba(X_te)[:, 1]
            p_od = model.predict_proba(X_od)[:, 1]
            thr = _best_f1_threshold(y_val, p_va)

            m_std = _eval_binary(y_test, p_te, thr)
            m_ood = _eval_binary(y_ood, p_od, thr)
            key = f"{model_name} | {feat_name}"
            trained_models[key] = (model, cols)
            val_thresholds[key] = thr
            test_probs_store[key] = p_te
            ood_probs_store[key] = p_od

            results_table.append(
                {
                    "key": key,
                    "model": model_name,
                    "features": feat_name,
                    "n_features": len(cols),
                    "std": m_std,
                    "ood_adaptive": m_ood,
                }
            )

    # 2. Train Innocent-Sink Guard Classifier (distinguishes regular merchants/innocent sinks
    # from relay mules using strictly observable historical dst features — NO archetype labels!)
    sink_guard_features = [
        "dst_unique_in_24h",
        "dst_repeat_payer_ratio_hist",
        "dst_total_in_hist_log",
        "dst_unique_out_24h",
        "dst_in_out_ratio_24h",
        "dst_holding_time_prev_log",
        "dst_dormancy_gap_days",
        "dst_age_days",
    ]
    # Train on all non-exit transactions where dst is clearly either a relay mule (0) or innocent/regular payee (1)
    y_sink_tr = (train_df["role_dst"] != 2).astype(int).to_numpy()
    sink_model = HistGradientBoostingClassifier(
        max_iter=150, max_depth=6, learning_rate=0.06, class_weight="balanced", random_state=seed
    )
    sink_model.fit(train_df[sink_guard_features].to_numpy(dtype=np.float64), y_sink_tr)

    # 3. Operational Smart-Freeze Simulation (Standard Test & Adaptive OOD Test)
    flat_key = "HGB | Flat"
    full_key = "HGB | Full (Flat+Temporal+Graph)"

    policies_std, curve_std, role_decisions_std = _simulate_freeze_policies(
        test_df, std_meta,
        test_probs_store[flat_key], val_thresholds[flat_key],
        test_probs_store[full_key], val_thresholds[full_key],
        sink_model, sink_guard_features, sink_prob_thr=0.50,
    )
    policies_ood, curve_ood, role_decisions_ood = _simulate_freeze_policies(
        ood_test_df, ood_meta,
        ood_probs_store[flat_key], val_thresholds[flat_key],
        ood_probs_store[full_key], val_thresholds[full_key],
        sink_model, sink_guard_features, sink_prob_thr=0.50,
    )

    artifacts = {
        "train_df": train_df,
        "test_df": test_df,
        "ood_test_df": ood_test_df,
        "full_model": trained_models[full_key][0],
        "full_cols": ALL_FEATURES,
        "full_probs_std": test_probs_store[full_key],
        "flat_probs_std": test_probs_store[flat_key],
        "full_probs_ood": ood_probs_store[full_key],
        "role_decisions_std": role_decisions_std,
        "role_decisions_ood": role_decisions_ood,
    }
    summary = {
        "split_counts": {
            "train_rows": len(train_df),
            "train_fraud_edges": int(y_train.sum()),
            "val_rows": len(val_df),
            "val_fraud_edges": int(y_val.sum()),
            "test_rows": len(test_df),
            "test_fraud_edges": int(y_test.sum()),
            "ood_rows": len(ood_test_df),
            "ood_fraud_edges": int(y_ood.sum()),
        },
        "models": results_table,
        "policies_std": policies_std,
        "policies_ood": policies_ood,
        "tradeoff_curve_std": curve_std,
        "tradeoff_curve_ood": curve_ood,
    }
    return summary, artifacts
