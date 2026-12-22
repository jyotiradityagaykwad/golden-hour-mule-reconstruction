"""
v2.5.0 Hardened Simulator & Fair Evaluation Suite
=================================================
Directly addresses automated AI-assisted code-audit items #4, #5, #6, #7 (partial), #10, #11, #12, #13:
  - Gives EXT_* cash-out accounts realistic legitimate background traffic.
  - Adds harder overlap (slow 1-4h layering, split cash-outs, active users in mule pool).
  - Evaluates a strict NO-CASHOUT-EDGE retrain (drops is_cashout==1 from train, val & test).
  - Runs 4-way feature ablation: Flat, Flat+Temporal, Flat+Graph, Full (all 30 features).
  - Fair same-timing policy comparison @ 0.1% val FPR:
      * Delayed Blanket Freeze (15/30/60/180 min)
      * Real-Time RuleHeuristic Freeze (same real-time moment & FPR budget)
      * Real-Time Binary ML Freeze (no Sink Guard)
      * Real-Time Smart 3-Role Freeze (with Innocent-Sink Guard)
  - Reports operational cost metrics: precision, false alerts/day, INR wrongly held/day.
  - Runs 10 independent seeds (42..51) with bounded percentile bootstrap 95% CIs.
  - Targeted cross-bank blind-silo sensitivity sweep (0%, 30%, 50% cross-bank history hidden).

Note: Keeps outputs/v2/ (archived Zenodo v1) completely untouched for honest comparison.
"""

from __future__ import annotations

from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.metrics import average_precision_score, precision_score, recall_score, roc_auc_score

from .eval_v2 import (
    _rule_baseline_score,
    _strictly_temporal_saved,
    _timestamp_retention_blanket,
    bootstrap_ci95,
    threshold_at_target_fpr,
)
from .features import ALL_FEATURES, FLAT_FEATURES, GRAPH_FEATURES, TEMPORAL_FEATURES, extract_temporal_edge_features
from .generate_data import (
    BANKS,
    SimConfig,
    _generate_background_traffic,
    _inject_fraud_cases,
    build_accounts,
)

FLAT_PLUS_TEMP = FLAT_FEATURES + TEMPORAL_FEATURES
FLAT_PLUS_GRAPH = FLAT_FEATURES + GRAPH_FEATURES


def generate_world_v25(
    seed: int,
    n_days: int = 24,
    shifted_world: bool = False,
    cashout_bg_traffic: bool = True,
    harder_overlap: bool = True,
) -> Tuple[pd.DataFrame, pd.DataFrame, Dict[str, dict]]:
    """Build hardened standalone synthetic banking world (v2.5.0)."""
    rng = np.random.default_rng(seed)
    if shifted_world:
        cfg = SimConfig(
            seed=seed,
            n_days=n_days,
            n_normal_users=620,
            n_students=240,
            n_merchants=110,
            n_freelancers=130,
            n_dormant_pool=150,
            n_clean_organizers=50,
            n_cashout_sinks=65,
        )
    else:
        cfg = SimConfig(
            seed=seed,
            n_days=n_days,
            n_normal_users=560,
            n_students=180,
            n_merchants=100,
            n_freelancers=80,
            n_dormant_pool=130,
            n_clean_organizers=35,
            n_cashout_sinks=55,
        )

    accounts = build_accounts(cfg, rng)
    if shifted_world:
        weights = np.array([0.30, 0.22, 0.18, 0.12, 0.10, 0.08])
        accounts["bank_id"] = rng.choice(BANKS, size=len(accounts), p=weights)
        accounts["account_id"] = "IND_" + accounts["account_id"]

    bg_txs, _ = _generate_background_traffic(
        accounts, cfg, rng, cashout_bg_traffic=cashout_bg_traffic
    )
    n_cases = 110 if not shifted_world else 50
    day_lo = 2 if not shifted_world else 4
    fraud_txs, meta = _inject_fraud_cases(
        accounts,
        cfg,
        rng,
        n_cases=n_cases,
        day_range=(day_lo, n_days),
        adaptive_stealth=shifted_world,
        start_tx_idx=700000 + seed * 1000,
        case_prefix="OODW25" if shifted_world else f"S25_{seed}",
        harder_overlap=harder_overlap,
    )
    df_tx = pd.DataFrame(bg_txs + fraud_txs).sort_values("timestamp").reset_index(drop=True)
    return accounts, df_tx, meta


def _operational_policy_metrics(
    df_test: pd.DataFrame,
    case_meta: Dict[str, dict],
    probs: np.ndarray,
    thr: float,
    sink_probs: np.ndarray | None = None,
    sink_thr: float = 0.50,
    n_test_days: float = 6.0,
) -> dict:
    """
    Evaluate a real-time policy fairly at fixed validation FPR.
    If sink_probs is None, runs Binary freeze (no Sink Guard).
    Computes precision, false alerts/day, and INR wrongly held/day.
    """
    flag = (probs >= thr).astype(int)
    y_true = df_test["is_fraud_edge"].to_numpy()
    prec = float(precision_score(y_true, flag, zero_division=0))
    rec = float(recall_score(y_true, flag, zero_division=0))

    false_mask = (flag == 1) & (y_true == 0)
    if sink_probs is not None:
        # Under 3-role Smart Freeze, high-sink_prob alerts route to targeted lien/review, NOT full account freeze
        full_freeze_false_mask = false_mask & (sink_probs < sink_thr)
    else:
        full_freeze_false_mask = false_mask

    false_alerts_per_day = float(full_freeze_false_mask.sum()) / max(1.0, n_test_days)
    inr_wrongly_held_per_day = float(df_test.loc[full_freeze_false_mask, "amount"].sum()) / max(1.0, n_test_days)

    test_cases = sorted([c for c in df_test["case_id"].unique() if c != "BENIGN" and c in case_meta])
    total_exit = 0.0
    saved = 0.0
    all_sinks = set()
    frozen_sinks = set()
    delays_s: List[float] = []

    df_work = df_test.copy()
    df_work["pred_flag"] = flag
    df_work["sink_prob"] = sink_probs if sink_probs is not None else np.zeros(len(df_test), dtype=np.float64)

    for cid in test_cases:
        sub = df_work[df_work["case_id"] == cid].sort_values("timestamp")
        h1 = sub[sub["hop_num"] == 1]
        t0 = int(h1["timestamp"].min()) if len(h1) else int(sub["timestamp"].min())
        exits = sub[sub["is_cashout"] == 1]
        total_exit += float(exits["amount"].sum())
        all_sinks.update(case_meta[cid].get("innocent_sinks", []))

        held = {}
        first_det = None
        for row in sub.itertuples(index=False):
            if row.pred_flag == 1:
                if first_det is None:
                    first_det = int(row.timestamp)
                apply_freeze = (sink_probs is None) or (row.sink_prob < sink_thr)
                if apply_freeze:
                    if row.role_dst == 2:
                        held.setdefault(row.dst, int(row.timestamp))
                    elif row.role_dst == 1:
                        frozen_sinks.add(row.dst)
        if first_det is not None:
            delays_s.append(first_det - t0)
        saved += _strictly_temporal_saved(sub, held)

    benign_accts = set(df_work[df_work["is_fraud_edge"] == 0]["dst"].unique())
    benign_flagged = set(df_work.loc[full_freeze_false_mask, "dst"].unique())

    return {
        "precision": prec,
        "recall": rec,
        "false_alerts_per_day": false_alerts_per_day,
        "inr_wrongly_held_per_day": inr_wrongly_held_per_day,
        "value_saved_pct": 100.0 * saved / max(1.0, total_exit),
        "sinks_frozen_pct": 100.0 * len(frozen_sinks) / max(1, len(all_sinks)),
        "benign_acct_fpr_pct": 100.0 * len(benign_flagged) / max(1, len(benign_accts)),
        "median_detect_delay_s": float(np.median(delays_s)) if delays_s else -1.0,
    }


def _pack_metric_dict(runs: List[dict]) -> dict:
    out = {}
    for k in runs[0].keys():
        vals = [float(r[k]) for r in runs if float(r[k]) >= 0.0] if k == "median_detect_delay_s" else [float(r[k]) for r in runs]
        if not vals:
            out[k] = {"mean": -1.0, "std": 0.0, "ci95_lo": -1.0, "ci95_hi": -1.0}
        elif k.endswith("_pct"):
            out[k] = bootstrap_ci95(vals, bounds=(0.0, 100.0))
        elif k in ("precision", "recall"):
            out[k] = bootstrap_ci95(vals, bounds=(0.0, 1.0))
        else:
            out[k] = bootstrap_ci95(vals, bounds=(0.0, None))
    return out


def _cross_bank_blind_sensitivity(seeds: Tuple[int, ...] = (42, 43, 44)) -> dict:
    """
    Simulate partial blind-silo visibility by randomly hiding cross-bank
    transactions from the feature extractor history (train/val/test still evaluated
    on the surviving visible graph).
    """
    out = {}
    for drop_frac in (0.0, 0.30, 0.50):
        pr_list, roc_list = [], []
        for seed in seeds:
            acc, tx, _ = generate_world_v25(seed=seed, n_days=24, shifted_world=False)
            if drop_frac > 0.0:
                rng = np.random.default_rng(seed + int(drop_frac * 1000))
                xbank_idx = tx.index[tx["cross_bank"] == 1].to_numpy()
                drop_n = int(len(xbank_idx) * drop_frac)
                drop_ids = set(rng.choice(xbank_idx, size=drop_n, replace=False).tolist())
                tx = tx.drop(index=drop_ids).reset_index(drop=True)
            feat = extract_temporal_edge_features(tx, acc)
            tr = feat[feat["day"] <= 15]
            te = feat[feat["day"] >= 19]
            mdl = HistGradientBoostingClassifier(
                max_iter=150, max_depth=7, learning_rate=0.06, class_weight="balanced", random_state=seed
            )
            mdl.fit(tr[ALL_FEATURES].to_numpy(np.float64), tr["is_fraud_edge"].to_numpy())
            p = mdl.predict_proba(te[ALL_FEATURES].to_numpy(np.float64))[:, 1]
            yt = te["is_fraud_edge"].to_numpy()
            pr_list.append(float(average_precision_score(yt, p)))
            roc_list.append(float(roc_auc_score(yt, p)))
        out[f"drop_{int(drop_frac * 100)}pct_xbank"] = {
            "pr_auc": bootstrap_ci95(pr_list, bounds=(0.0, 1.0)),
            "roc_auc": bootstrap_ci95(roc_list, bounds=(0.0, 1.0)),
        }
    return out


def run_v25_suite(seeds: Tuple[int, ...] = tuple(range(42, 52))) -> dict:
    ablation_sets = {
        "Flat": FLAT_FEATURES,
        "Flat+Temporal": FLAT_PLUS_TEMP,
        "Flat+Graph": FLAT_PLUS_GRAPH,
        "Full": ALL_FEATURES,
    }
    SINK_FEATURES = [
        "dst_unique_in_24h",
        "dst_repeat_payer_ratio_hist",
        "dst_total_in_hist_log",
        "dst_unique_out_24h",
        "dst_in_out_ratio_24h",
        "dst_holding_time_prev_log",
        "dst_dormancy_gap_days",
        "dst_age_days",
    ]

    std_models = {k: {"pr_auc": [], "roc_auc": [], "rec_fpr01": []} for k in ("RuleHeuristic", "HGB_Flat", "HGB_FlatTemp", "HGB_FlatGraph", "HGB_Full", "RF_Full")}
    nocash_models = {k: {"pr_auc": [], "roc_auc": [], "rec_fpr01": []} for k in ("HGB_Flat", "HGB_Full", "RF_Full")}
    ood_models = {k: {"pr_auc": [], "roc_auc": [], "rec_fpr01": []} for k in ("RuleHeuristic", "HGB_Flat", "HGB_Full", "RF_Full")}

    policy_runs = {"RuleHeuristic_RT": [], "HGB_Full_Binary_RT": [], "HGB_Full_Smart_RT": []}
    blanket_runs: Dict[int, List[float]] = {15: [], 30: [], 60: [], 180: []}
    ext_benign_tx_counts: List[int] = []
    cashout_edge_shares: List[float] = []

    for i, seed in enumerate(seeds):
        print(f"  [v2.5 Seed {i+1}/{len(seeds)}] seed={seed}...")
        acc, tx, meta = generate_world_v25(seed=seed, n_days=24, shifted_world=False)
        ext_ids = set(acc[acc["archetype"] == "cashout_exit"]["account_id"])
        ext_benign_tx_counts.append(int(((tx["dst"].isin(ext_ids)) & (tx["is_fraud_edge"] == 0)).sum()))
        cashout_edge_shares.append(float((tx["is_cashout"] == 1).sum() / max(1, (tx["is_fraud_edge"] == 1).sum())))

        feat = extract_temporal_edge_features(tx, acc)
        tr = feat[feat["day"] <= 15].reset_index(drop=True)
        va = feat[(feat["day"] >= 16) & (feat["day"] <= 18)].reset_index(drop=True)
        te = feat[feat["day"] >= 19].reset_index(drop=True)
        y_tr, y_va, y_te = tr["is_fraud_edge"].to_numpy(), va["is_fraud_edge"].to_numpy(), te["is_fraud_edge"].to_numpy()

        # OOD hardened world
        acc_ood, tx_ood, _ = generate_world_v25(seed=seed + 2000, n_days=14, shifted_world=True)
        feat_ood = extract_temporal_edge_features(tx_ood, acc_ood)
        od = feat_ood[feat_ood["day"] >= 5].reset_index(drop=True)
        y_od = od["is_fraud_edge"].to_numpy()

        # 4-way HGB ablation + RF_Full
        probs_va, probs_te, probs_od = {}, {}, {}
        map_key = {"Flat": "HGB_Flat", "Flat+Temporal": "HGB_FlatTemp", "Flat+Graph": "HGB_FlatGraph", "Full": "HGB_Full"}
        for ab_name, cols in ablation_sets.items():
            k = map_key[ab_name]
            m = HistGradientBoostingClassifier(
                max_iter=150, max_depth=7, learning_rate=0.06, class_weight="balanced", random_state=seed
            )
            m.fit(tr[cols].to_numpy(np.float64), y_tr)
            probs_va[k] = m.predict_proba(va[cols].to_numpy(np.float64))[:, 1]
            probs_te[k] = m.predict_proba(te[cols].to_numpy(np.float64))[:, 1]
            if k in ("HGB_Flat", "HGB_Full"):
                probs_od[k] = m.predict_proba(od[cols].to_numpy(np.float64))[:, 1]

        rf = RandomForestClassifier(
            n_estimators=120, max_depth=14, min_samples_leaf=2, class_weight="balanced_subsample", n_jobs=-1, random_state=seed
        )
        rf.fit(tr[ALL_FEATURES].to_numpy(np.float64), y_tr)
        probs_va["RF_Full"] = rf.predict_proba(va[ALL_FEATURES].to_numpy(np.float64))[:, 1]
        probs_te["RF_Full"] = rf.predict_proba(te[ALL_FEATURES].to_numpy(np.float64))[:, 1]
        probs_od["RF_Full"] = rf.predict_proba(od[ALL_FEATURES].to_numpy(np.float64))[:, 1]

        probs_va["RuleHeuristic"] = _rule_baseline_score(va)
        probs_te["RuleHeuristic"] = _rule_baseline_score(te)
        probs_od["RuleHeuristic"] = _rule_baseline_score(od)

        for k in std_models:
            std_models[k]["pr_auc"].append(float(average_precision_score(y_te, probs_te[k])))
            std_models[k]["roc_auc"].append(float(roc_auc_score(y_te, probs_te[k])))
            thr01 = threshold_at_target_fpr(y_va, probs_va[k], 0.001)
            std_models[k]["rec_fpr01"].append(float(recall_score(y_te, (probs_te[k] >= thr01).astype(int), zero_division=0)))

        for k in ood_models:
            ood_models[k]["pr_auc"].append(float(average_precision_score(y_od, probs_od[k])))
            ood_models[k]["roc_auc"].append(float(roc_auc_score(y_od, probs_od[k])))
            thr01 = threshold_at_target_fpr(y_va, probs_va[k], 0.001)
            ood_models[k]["rec_fpr01"].append(float(recall_score(y_od, (probs_od[k] >= thr01).astype(int), zero_division=0)))

        # Strict NO-CASHOUT-EDGE retrain (drops is_cashout == 1 from train, val AND test!)
        tr_nc = tr[tr["is_cashout"] == 0].reset_index(drop=True)
        va_nc = va[va["is_cashout"] == 0].reset_index(drop=True)
        te_nc = te[te["is_cashout"] == 0].reset_index(drop=True)
        for k, cls, cols in (
            ("HGB_Flat", HistGradientBoostingClassifier(max_iter=150, max_depth=7, learning_rate=0.06, class_weight="balanced", random_state=seed), FLAT_FEATURES),
            ("HGB_Full", HistGradientBoostingClassifier(max_iter=150, max_depth=7, learning_rate=0.06, class_weight="balanced", random_state=seed), ALL_FEATURES),
            ("RF_Full", RandomForestClassifier(n_estimators=120, max_depth=14, min_samples_leaf=2, class_weight="balanced_subsample", n_jobs=-1, random_state=seed), ALL_FEATURES),
        ):
            cls.fit(tr_nc[cols].to_numpy(np.float64), tr_nc["is_fraud_edge"].to_numpy())
            pva = cls.predict_proba(va_nc[cols].to_numpy(np.float64))[:, 1]
            pte = cls.predict_proba(te_nc[cols].to_numpy(np.float64))[:, 1]
            yt_nc = te_nc["is_fraud_edge"].to_numpy()
            nocash_models[k]["pr_auc"].append(float(average_precision_score(yt_nc, pte)))
            nocash_models[k]["roc_auc"].append(float(roc_auc_score(yt_nc, pte)))
            thr_nc = threshold_at_target_fpr(va_nc["is_fraud_edge"].to_numpy(), pva, 0.001)
            nocash_models[k]["rec_fpr01"].append(float(recall_score(yt_nc, (pte >= thr_nc).astype(int), zero_division=0)))

        # Sink Guard + Fair Same-Timing Policies @ 0.1% val FPR
        sink_mdl = HistGradientBoostingClassifier(
            max_iter=140, max_depth=6, learning_rate=0.06, class_weight="balanced", random_state=seed
        )
        sink_mdl.fit(tr[SINK_FEATURES].to_numpy(np.float64), (tr["role_dst"] != 2).astype(int).to_numpy())
        sp_te = sink_mdl.predict_proba(te[SINK_FEATURES].to_numpy(np.float64))[:, 1]

        thr_rule = threshold_at_target_fpr(y_va, probs_va["RuleHeuristic"], 0.001)
        thr_hgb = threshold_at_target_fpr(y_va, probs_va["HGB_Full"], 0.001)
        policy_runs["RuleHeuristic_RT"].append(_operational_policy_metrics(te, meta, probs_te["RuleHeuristic"], thr_rule, None, n_test_days=6.0))
        policy_runs["HGB_Full_Binary_RT"].append(_operational_policy_metrics(te, meta, probs_te["HGB_Full"], thr_hgb, None, n_test_days=6.0))
        policy_runs["HGB_Full_Smart_RT"].append(_operational_policy_metrics(te, meta, probs_te["HGB_Full"], thr_hgb, sp_te, sink_thr=0.50, n_test_days=6.0))

        for d_min in (15, 30, 60, 180):
            blanket_runs[d_min].append(_timestamp_retention_blanket(te, meta, d_min * 60)["value_saved_pct"])

    print("  [v2.5 Sensitivity] Running cross-bank blind-silo check (seeds 42..44)...")
    xbank_sens = _cross_bank_blind_sensitivity(seeds=(42, 43, 44))

    def pack_models(d):
        return {k: {m: bootstrap_ci95(v, bounds=(0.0, 1.0)) for m, v in metrics.items()} for k, metrics in d.items()}

    return {
        "version": "v2.5.0",
        "n_seeds": len(seeds),
        "seeds": list(seeds),
        "simulator_changes": [
            "cashout_bg_traffic=True (EXT_* accounts receive benign settlement inflows & payouts)",
            "harder_overlap=True (30% slow 1-4h layering, 50% split cash-outs, 35% active users/students in mule pool)",
            "No-cashout-edge retrain drops is_cashout==1 from train, val, and test",
        ],
        "diagnostics": {
            "mean_ext_benign_inflows_per_seed": round(float(np.mean(ext_benign_tx_counts)), 1),
            "mean_cashout_share_of_fraud_edges_pct": round(100.0 * float(np.mean(cashout_edge_shares)), 2),
        },
        "hardened_std_4way_ablation": pack_models(std_models),
        "no_cashout_edge_retrain": pack_models(nocash_models),
        "hardened_ood": pack_models(ood_models),
        "fair_policy_comparison_at_fpr01": {k: _pack_metric_dict(v) for k, v in policy_runs.items()},
        "delayed_blanket_retention_pct": {str(d): bootstrap_ci95(v, bounds=(0.0, 100.0)) for d, v in blanket_runs.items()},
        "cross_bank_blind_silo_sensitivity": xbank_sens,
    }
